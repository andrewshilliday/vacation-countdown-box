"""Cooperative forward-only motion adapter for the three MCP23017 drums."""

try:
    import utime as _time
except ImportError:  # pragma: no cover - desktop tests inject a clock
    import time as _time

from firmware.motion import DEFAULT_MOTOR_STEP_INTERVAL_MS, target_steps


FORWARD_FULL_STEP_SEQUENCE = (0x09, 0x0C, 0x06, 0x03)
REVERSE_FULL_STEP_SEQUENCE = tuple(reversed(FORWARD_FULL_STEP_SEQUENCE))


def _ticks_ms():
    return _time.ticks_ms() if hasattr(_time, "ticks_ms") else int(_time.monotonic() * 1000)


def _elapsed(now, then):
    if hasattr(_time, "ticks_diff"):
        return _time.ticks_diff(now, then)
    return now - then


class MCP23017Motion:
    """Drive three four-coil motors without blocking the runtime loop.

    The adapter starts disabled by default. The integrated calibration UI must
    explicitly enable motion after the wiring and per-drum calibration have
    been verified.
    """

    CHANNELS = (
        {"name": "hundreds", "port": "A", "start_bit": 0, "hall_bit": 4},
        {"name": "tens", "port": "A", "start_bit": 4, "hall_bit": 5},
        {"name": "ones", "port": "B", "start_bit": 0, "hall_bit": 6},
    )

    def __init__(self, expander, calibration, enabled=False, clock=None):
        self.expander = expander
        self.calibration = calibration
        self.enabled = bool(enabled)
        self.clock = clock or _ticks_ms
        self._active = False
        self._channels = []
        self._fault = None
        self._maintenance_active = False
        self._maintenance_channel = None
        self._maintenance_queue = []
        self._maintenance_next_start = None
        self._maintenance_delay_ms = 0
        self._maintenance_batches = []
        self._maintenance_channels = []
        self._maintenance_active_drums = []
        self._maintenance_drum = None
        self._manual_positions = [None, None, None]
        self._manual_desired = [None, None, None]
        self._phases = [0, 0, 0]
        self._configure_pins()

    @property
    def available(self):
        return self.enabled and self._fault is None

    @property
    def maintenance_active(self):
        return self._maintenance_active

    def maintenance_status(self, drum):
        return {
            "current_position": self._manual_positions[drum],
            "homed": self._manual_positions[drum] is not None,
            "active": drum in self._maintenance_active_drums,
            "active_drum": self._maintenance_drum,
        }

    @property
    def operation_state(self):
        if self._fault is not None:
            return "fault"
        if self._maintenance_active:
            if self._maintenance_channels and any(channel["phase_name"] in ("leave", "seek") for channel in self._maintenance_channels):
                return "homing"
            return "maintenance"
        if self._active:
            if any(channel["phase_name"] in ("leave", "seek") for channel in self._channels):
                return "homing"
            return "moving"
        return "idle"

    def enable(self):
        self.enabled = True

    def disable(self):
        self.enabled = False
        self._release_all()

    def clear_calibration_positions(self, drum, characters):
        for character in characters:
            self.calibration["drum_%d" % drum]["character_positions"][character] = None
        self._manual_positions[drum] = None
        self._manual_desired[drum] = None

    def queue_manual(self, drum, action, value=None):
        """Queue one nonblocking maintenance operation for a single drum."""
        if self._active or self._maintenance_active:
            raise RuntimeError("motion is already active")
        self._maintenance_queue = []
        self._maintenance_next_start = None
        self._maintenance_delay_ms = 0
        self._start_manual(drum, action, value)

    def queue_home_all(self):
        """Home all drums sequentially without energizing more than one motor."""
        if self._active or self._maintenance_active:
            raise RuntimeError("motion is already active")
        self._maintenance_queue = [(drum, "home", None) for drum in (1, 2)]
        self._maintenance_next_start = None
        self._maintenance_delay_ms = 0
        self._start_manual(0, "home")

    def queue_position_test(self, drums, delay_ms=1000, animation=None):
        """Sweep selected drums together through recorded positions."""
        if self._active or self._maintenance_active:
            raise RuntimeError("motion is already active")
        if not drums:
            raise ValueError("select at least one drum")
        delay_ms = int(delay_ms)
        if delay_ms < 0 or delay_ms > 60000:
            raise ValueError("delay must be between 0 and 60000 milliseconds")
        selected = sorted(set(int(drum) for drum in drums))
        if any(drum < 0 or drum >= len(self.CHANNELS) for drum in selected):
            raise ValueError("invalid drum")
        batches = []
        for drum in selected:
            if self._manual_positions[drum] is None:
                raise ValueError("home each selected drum before running the position test")
        orders = [self.calibration["drum_%d" % drum].get("character_order", ()) for drum in selected]
        if any(len(order) != len(orders[0]) for order in orders):
            raise ValueError("selected drums must have matching character counts")
        for position_index in range(len(orders[0])):
            batch = []
            for selected_index, drum in enumerate(selected):
                calibration = self.calibration["drum_%d" % drum]
                positions = calibration.get("character_positions", {})
                character = orders[selected_index][position_index]
                if not isinstance(positions.get(character), int):
                    raise ValueError("calibrate every character before running the position test")
                batch.append((drum, "go", character))
            batches.append(batch)
        self._maintenance_batches = batches
        self._maintenance_queue = []
        self._maintenance_next_start = None
        self._maintenance_delay_ms = delay_ms
        self._start_manual_batch(batches.pop(0), 0)

    def queue_target(self, target, rehome=False, animation=None):
        """Move all drums to a calibrated target, optionally homing first."""
        if self._active or self._maintenance_active:
            raise RuntimeError("motion is already active")
        if len(target) != len(self.CHANNELS):
            raise ValueError("target must contain three characters")
        for drum, character in enumerate(target):
            calibration = self.calibration["drum_%d" % drum]
            if character not in calibration.get("character_positions", {}):
                raise ValueError("target contains an invalid character")
            if not rehome and self._manual_positions[drum] is None:
                raise ValueError("home all drums first or select rehome first")
            if not isinstance(calibration["character_positions"].get(character), int):
                raise ValueError("calibrate every target character before moving")
        animation = animation or {"style": "sequential", "stagger_ms": 200}
        style = animation.get("style", "sequential")
        stagger_ms = int(animation.get("stagger_ms", 200)) if style == "staggered" else 0
        batches = []
        if rehome:
            home_items = [(drum, "home", None) for drum in range(3)]
            batches.extend([[(item[0], item[1], item[2])] for item in home_items] if style == "sequential" else [home_items])
        target_items = [(drum, "go", target[drum]) for drum in range(3)]
        batches.extend([[(item[0], item[1], item[2])] for item in target_items] if style == "sequential" else [target_items])
        self._maintenance_batches = batches
        self._maintenance_queue = []
        self._maintenance_next_start = None
        self._maintenance_delay_ms = 0
        self._start_manual_batch(batches.pop(0), stagger_ms)

    def _start_manual_batch(self, batch, stagger_ms=0):
        self._maintenance_channels = []
        self._maintenance_active_drums = [item[0] for item in batch]
        now_ms = self.clock()
        for index, (drum, action, value) in enumerate(batch):
            self._start_manual(drum, action, value)
            channel = self._maintenance_channel
            channel["next_start"] = now_ms + index * stagger_ms
            self._maintenance_channels.append(channel)
        self._maintenance_channel = None
        self._maintenance_active = True

    def _start_manual(self, drum, action, value=None):
        if drum < 0 or drum >= len(self.CHANNELS):
            raise ValueError("invalid drum")
        calibration = self.calibration["drum_%d" % drum]
        revolution = calibration.get("steps_per_revolution")
        if not isinstance(revolution, int) or revolution <= 0:
            raise ValueError("enter measured steps per revolution first")
        channel = dict(self.CHANNELS[drum])
        hall = self._hall_active(channel)
        channel.update(
            {
                "calibration": calibration,
                "phase": self._phases[drum],
                "steps": 0,
                "limit": calibration.get("homing_limit_steps", revolution * 4),
                "interval": calibration.get("step_interval_ms", DEFAULT_MOTOR_STEP_INTERVAL_MS),
                "last_step": None,
                "previous_hall": hall,
                "phase_name": "leave" if hall else "seek",
                "manual_action": action,
                "manual_remaining": 0,
                "manual_target": None,
                "manual_desired": None,
                "drum": drum,
            }
        )
        if action == "home":
            pass
        elif action in ("step", "advance_half_flap", "advance_flap"):
            current = self._manual_positions[drum]
            if current is None:
                raise ValueError("home this drum before manual movement")
            if action == "step":
                steps = int(value or 1)
                desired = (self._manual_desired[drum] if self._manual_desired[drum] is not None else current) + steps
            else:
                divisor = 24 if action == "advance_half_flap" else 12
                desired = (self._manual_desired[drum] if self._manual_desired[drum] is not None else current) + revolution / divisor
                steps = (int(round(desired)) - current) % revolution
            if steps <= 0 or steps > 1000:
                raise ValueError("manual step count must be between 1 and 1000")
            channel["phase_name"] = "manual_step"
            channel["manual_remaining"] = steps
            channel["manual_target"] = int(round(desired)) % revolution
            channel["manual_desired"] = desired % revolution
        elif action == "go":
            target = calibration.get("character_positions", {}).get(value)
            current = self._manual_positions[drum]
            if not isinstance(target, int) or current is None:
                raise ValueError("home the drum and calibrate that character first")
            channel["phase_name"] = "manual_step"
            channel["manual_target"] = target
            channel["manual_desired"] = target
            channel["manual_remaining"] = (target - current) % revolution
        else:
            raise ValueError("unsupported maintenance action")
        self._maintenance_channel = channel
        self._maintenance_active = True
        self._maintenance_drum = drum
        self._maintenance_active_drums = [drum]

    def _poll_manual(self, channel, now_ms):
        if now_ms < channel.get("next_start", now_ms):
            return False
        if channel["last_step"] is not None and _elapsed(now_ms, channel["last_step"]) < channel["interval"]:
            return False
        if channel["phase_name"] in ("leave", "seek"):
            self._step(channel)
            current_hall = self._hall_active(channel)
            if channel["phase_name"] == "leave" and not current_hall:
                channel["phase_name"] = "seek"
            elif channel["phase_name"] == "seek" and current_hall and not channel["previous_hall"]:
                channel["phase_name"] = "manual_done"
                self._manual_positions[channel["drum"]] = 0
                self._manual_desired[channel["drum"]] = 0
            channel["previous_hall"] = current_hall
            channel["last_step"] = now_ms
            if channel["steps"] >= channel["limit"] and channel["phase_name"] != "manual_done":
                raise RuntimeError(channel["name"] + " Hall reference not found within homing limit")
            return channel["phase_name"] == "manual_done"
        if channel["manual_remaining"] <= 0:
            if channel["manual_target"] is not None:
                self._manual_positions[channel["drum"]] = channel["manual_target"]
                self._manual_desired[channel["drum"]] = channel["manual_desired"]
            return True
        self._step(channel)
        channel["last_step"] = now_ms
        channel["manual_remaining"] -= 1
        if channel["manual_remaining"] == 0:
            self._manual_positions[channel["drum"]] = channel["manual_target"]
            self._manual_desired[channel["drum"]] = channel["manual_desired"]
            return True
        return False

    def _configure_pins(self):
        output_masks = {"A": 0, "B": 0}
        pullup_masks = {"A": 0, "B": 0}
        for channel in self.CHANNELS:
            output_masks[channel["port"]] |= 0x0F << channel["start_bit"]
            pullup_masks["B"] |= 1 << channel["hall_bit"]
        self.expander.configure("A", output_masks["A"], pullup_masks["A"])
        self.expander.configure("B", output_masks["B"], pullup_masks["B"])
        self._release_all()

    def _release_all(self):
        self.expander.write_port("A", 0)
        self.expander.write_port("B", 0)

    def _hall_active(self, channel):
        return not bool(self.expander.read_port("B") & (1 << channel["hall_bit"]))

    def _step(self, channel):
        sequence = REVERSE_FULL_STEP_SEQUENCE if channel["calibration"].get("reverse_direction", False) else FORWARD_FULL_STEP_SEQUENCE
        phase = sequence[channel["phase"]]
        value = phase << channel["start_bit"]
        self.expander.set_mask(channel["port"], 0x0F << channel["start_bit"], value)
        channel["phase"] = (channel["phase"] + 1) % len(FORWARD_FULL_STEP_SEQUENCE)
        self._phases[channel["drum"]] = channel["phase"]
        channel["steps"] += 1

    def _start_channel(self, index, target, home=True):
        config = self.CHANNELS[index]
        calibration = self.calibration["drum_%d" % index]
        revolution = calibration.get("steps_per_revolution")
        if not isinstance(revolution, int) or revolution <= 0:
            raise ValueError("drum_%d requires measured steps_per_revolution" % index)
        channel = dict(config)
        channel.update(
            {
                "calibration": calibration,
                "phase": self._phases[index],
                "steps": 0,
                "limit": calibration.get("homing_limit_steps", revolution * 4),
                "interval": calibration.get("step_interval_ms", DEFAULT_MOTOR_STEP_INTERVAL_MS),
                "last_step": None,
                "previous_hall": self._hall_active(channel),
                "phase_name": "leave" if self._hall_active(channel) else "seek",
                "target": target,
                "target_steps": None,
                "next_start": None,
                "drum": index,
            }
        )
        if not home:
            current = self._manual_positions[index]
            if current is None:
                raise RuntimeError("all drums must be homed before a direct update")
            target_position = target_steps(calibration, target)
            channel["phase_name"] = "target"
            channel["target_steps"] = (target_position - current) % revolution
        self._channels.append(channel)

    def start(self, request, now_ms=None):
        if not self.available:
            raise RuntimeError("motor adapter is disabled")
        if self._active:
            raise RuntimeError("motor request already active")
        target = tuple(request.get("target", ()))
        if len(target) != len(self.CHANNELS):
            raise ValueError("motion target must contain three characters")
        now_ms = self.clock() if now_ms is None else now_ms
        home_all = request.get("home_all", True)
        if not home_all and any(position is None for position in self._manual_positions):
            raise RuntimeError("all drums must be homed before a direct update")
        self._channels = []
        for index, character in enumerate(target):
            self._start_channel(index, character, home_all)
            self._channels[-1]["next_start"] = now_ms + index * request.get("animation", {}).get("stagger_ms", 0)
        self._active = True

    def _poll_channel(self, channel, now_ms):
        if now_ms < channel["next_start"]:
            return False
        if channel["last_step"] is not None and _elapsed(now_ms, channel["last_step"]) < channel["interval"]:
            return False
        if channel["phase_name"] in ("leave", "seek"):
            self._step(channel)
            current_hall = self._hall_active(channel)
            if channel["phase_name"] == "leave" and not current_hall:
                channel["phase_name"] = "seek"
            elif channel["phase_name"] == "seek" and current_hall and not channel["previous_hall"]:
                channel["phase_name"] = "target"
                channel["steps"] = 0
                # Automatic homing establishes the same reference position
                # used by the maintenance UI for subsequent manual targets.
                self._manual_positions[channel["drum"]] = 0
                self._manual_desired[channel["drum"]] = 0
                channel["target_steps"] = target_steps(channel["calibration"], channel["target"])
            channel["previous_hall"] = current_hall
            channel["last_step"] = now_ms
            if channel["steps"] >= channel["limit"]:
                raise RuntimeError(channel["name"] + " Hall reference not found within homing limit")
            return False
        if channel["target_steps"] == 0:
            return True
        self._step(channel)
        channel["last_step"] = now_ms
        channel["target_steps"] -= 1
        complete = channel["target_steps"] <= 0
        if complete:
            position = channel["calibration"].get("character_positions", {}).get(channel["target"])
            if isinstance(position, int):
                self._manual_positions[channel["drum"]] = position
                self._manual_desired[channel["drum"]] = position
        return complete

    def poll(self, now_ms=None):
        if self._maintenance_active:
            now_ms = self.clock() if now_ms is None else now_ms
            try:
                if self._maintenance_channels:
                    complete = True
                    for channel in self._maintenance_channels:
                        if not self._poll_manual(channel, now_ms):
                            complete = False
                    if complete:
                        self._maintenance_channels = []
                        self._release_all()
                        if self._maintenance_batches:
                            self._maintenance_next_start = now_ms + self._maintenance_delay_ms
                        else:
                            self._maintenance_active = False
                            self._maintenance_channel = None
                            self._maintenance_drum = None
                            self._maintenance_active_drums = []
                    return not self._maintenance_active
                if self._maintenance_batches:
                    if self._maintenance_next_start is not None and now_ms < self._maintenance_next_start:
                        return False
                    next_batch = self._maintenance_batches.pop(0)
                    self._maintenance_next_start = None
                    self._start_manual_batch(next_batch, 0)
                    return False
                if self._maintenance_channel is None:
                    if self._maintenance_queue and (
                        self._maintenance_next_start is None or now_ms >= self._maintenance_next_start
                    ):
                        next_drum, next_action, next_value = self._maintenance_queue.pop(0)
                        self._start_manual(next_drum, next_action, next_value)
                        return False
                    if self._maintenance_queue:
                        return False
                    self._maintenance_active = False
                    self._maintenance_next_start = None
                    self._maintenance_active_drums = []
                    return True
                complete = self._poll_manual(self._maintenance_channel, now_ms)
                if complete:
                    self._maintenance_active = False
                    self._maintenance_channel = None
                    self._maintenance_drum = None
                    self._maintenance_active_drums = []
                    self._release_all()
                    if self._maintenance_queue:
                        self._maintenance_next_start = now_ms + self._maintenance_delay_ms
                        self._maintenance_active = True
                        return False
                return complete
            except Exception as error:
                self._fault = str(error)
                self._maintenance_active = False
                self._maintenance_channel = None
                self._maintenance_queue = []
                self._maintenance_next_start = None
                self._maintenance_drum = None
                self._maintenance_active_drums = []
                self._release_all()
                raise
        if not self._active:
            return True
        now_ms = self.clock() if now_ms is None else now_ms
        try:
            complete = True
            for channel in self._channels:
                if not self._poll_channel(channel, now_ms):
                    complete = False
            if complete:
                self._active = False
                self._release_all()
            return complete
        except Exception as error:
            self._fault = str(error)
            self._active = False
            self._release_all()
            raise

