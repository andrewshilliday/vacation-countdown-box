"""Cooperative forward-only motion adapter for the three MCP23017 drums."""

try:
    import utime as _time
except ImportError:  # pragma: no cover - desktop tests inject a clock
    import time as _time

from firmware.motion import target_steps


FORWARD_FULL_STEP_SEQUENCE = (0x09, 0x0C, 0x06, 0x03)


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
        self._configure_pins()

    @property
    def available(self):
        return self.enabled and self._fault is None

    def enable(self):
        self.enabled = True

    def disable(self):
        self.enabled = False
        self._release_all()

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
        phase = FORWARD_FULL_STEP_SEQUENCE[channel["phase"]]
        value = phase << channel["start_bit"]
        self.expander.set_mask(channel["port"], 0x0F << channel["start_bit"], value)
        channel["phase"] = (channel["phase"] + 1) % len(FORWARD_FULL_STEP_SEQUENCE)
        channel["steps"] += 1

    def _start_channel(self, index, target):
        config = self.CHANNELS[index]
        calibration = self.calibration["drum_%d" % index]
        revolution = calibration.get("steps_per_revolution")
        if not isinstance(revolution, int) or revolution <= 0:
            raise ValueError("drum_%d requires measured steps_per_revolution" % index)
        channel = dict(config)
        channel.update(
            {
                "calibration": calibration,
                "phase": 0,
                "steps": 0,
                "limit": calibration.get("homing_limit_steps", revolution * 4),
                "interval": calibration.get("step_interval_ms", 8),
                "last_step": None,
                "previous_hall": self._hall_active(channel),
                "phase_name": "leave" if self._hall_active(channel) else "seek",
                "target": target,
                "target_steps": None,
                "next_start": None,
            }
        )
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
        self._channels = []
        for index, character in enumerate(target):
            self._start_channel(index, character)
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
        return channel["target_steps"] <= 0

    def poll(self, now_ms=None):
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

