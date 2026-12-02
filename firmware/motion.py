"""Forward-only mechanical planning and a small fake drum for desktop tests."""

DEFAULT_STAGGER_MS = 200
DEFAULT_HOMING_LIMIT_STEPS = 8192
DEFAULT_MOTOR_STEP_INTERVAL_MS = 8
# Nominal 28BYJ-48 half-step output (4096), divided by the external
# 32-tooth motor gear / 16-tooth drum gear speed increase (2:1).
DEFAULT_STEPS_PER_REVOLUTION = 2048


def default_calibration():
    """Return intentionally unmeasured calibration placeholders."""
    return {
        "character_order": [str(value) for value in range(10)] + ["blank", "special_1", "special_2", "special_3", "special_4", "special_5"],
        "reference_character": "blank",
        "signed_offset_steps": 0,
        "steps_per_revolution": DEFAULT_STEPS_PER_REVOLUTION,
        "homing_limit_steps": DEFAULT_HOMING_LIMIT_STEPS,
        "step_interval_ms": DEFAULT_MOTOR_STEP_INTERVAL_MS,
        "character_positions": {character: None for character in [str(value) for value in range(10)] + ["blank", "special_1", "special_2", "special_3", "special_4", "special_5"]},
        "character_labels": {character: character for character in [str(value) for value in range(10)] + ["blank", "special_1", "special_2", "special_3", "special_4", "special_5"]},
    }


def target_index(calibration, character):
    try:
        return calibration["character_order"].index(character)
    except ValueError:
        raise ValueError("character is not present in drum order")


def target_steps(calibration, character):
    revolution = calibration.get("steps_per_revolution")
    if not isinstance(revolution, int) or revolution <= 0:
        raise ValueError("steps_per_revolution must be measured before motion")
    positions = calibration.get("character_positions") or {}
    measured_position = positions.get(character)
    if isinstance(measured_position, int) and not isinstance(measured_position, bool):
        return measured_position % revolution
    index = target_index(calibration, character)
    reference = calibration.get("reference_character", "blank")
    reference_index = target_index(calibration, reference)
    offset = calibration.get("signed_offset_steps", 0)
    relative_index = index - reference_index
    return int(round((relative_index * revolution) / 16.0 + offset)) % revolution


def seed_character_positions(calibration, anchor_character, anchor_position):
    """Populate nominal positions at 1/16 revolution intervals from an anchor."""
    revolution = calibration.get("steps_per_revolution")
    if not isinstance(revolution, int) or revolution <= 0:
        raise ValueError("steps_per_revolution must be measured before seeding positions")
    anchor_index = target_index(calibration, anchor_character)
    positions = {}
    for index, character in enumerate(calibration["character_order"]):
        relative_index = index - anchor_index
        positions[character] = int(round(anchor_position + (relative_index * revolution) / 16.0)) % revolution
    calibration["character_positions"] = positions
    calibration["reference_character"] = anchor_character
    calibration["signed_offset_steps"] = 0
    return calibration


def home_drum(drum, calibration):
    limit = calibration.get("homing_limit_steps", DEFAULT_HOMING_LIMIT_STEPS)
    steps = 0
    try:
        # Homing must observe a complete active -> inactive -> active
        # sequence. Checking only the final active level would accept a
        # sensor that is electrically stuck active.
        if drum.hall_active():
            while drum.hall_active() and steps < limit:
                drum.step_forward()
                steps += 1
            if drum.hall_active():
                raise RuntimeError("Hall reference did not release within homing limit")
        while not drum.hall_active() and steps < limit:
            drum.step_forward()
            steps += 1
        if not drum.hall_active():
            raise RuntimeError("Hall reference not found within homing limit")
        return steps
    finally:
        drum.release()


def reconcile_targets(current, desired):
    """Return whether a collective home/restore operation is required."""
    current = tuple(current) if current is not None else None
    desired = tuple(desired)
    return {"changed": current != desired, "home_all": current != desired, "target": desired}


class FakeDrum:
    def __init__(self, steps_per_revolution=160, reference_step=0, active_width=1):
        self.steps_per_revolution = steps_per_revolution
        self.reference_step = reference_step % steps_per_revolution
        self.active_width = active_width
        self.position = 0
        self.steps_taken = 0
        self.released = False

    def hall_active(self):
        distance = (self.position - self.reference_step) % self.steps_per_revolution
        return distance < self.active_width

    def step_forward(self):
        self.position = (self.position + 1) % self.steps_per_revolution
        self.steps_taken += 1
        self.released = False

    def release(self):
        self.released = True
