from firmware.mcp23017 import MCP23017
from firmware.mcp23017_motion import MCP23017Motion
from firmware.motion import default_calibration


class FakeI2C:
    def __init__(self):
        self.registers = {}
        self.writes = []

    def readfrom_mem(self, address, register, length):
        assert length == 1
        return bytes((self.registers.get((address, register), 0xFF),))

    def writeto_mem(self, address, register, data):
        self.registers[(address, register)] = data[0]
        self.writes.append((address, register, data[0]))


def test_expander_configures_outputs_and_hall_pullups():
    i2c = FakeI2C()
    expander = MCP23017(i2c)
    motion = MCP23017Motion(expander, {"drum_%d" % index: default_calibration() for index in range(3)})

    assert motion.available is False
    assert i2c.registers[(0x27, expander.IODIRA)] == 0x00
    assert i2c.registers[(0x27, expander.IODIRB)] == 0xF0
    assert i2c.registers[(0x27, expander.GPPUB)] == 0x70


def test_enabled_motion_uses_forward_sequence_on_all_channels():
    i2c = FakeI2C()
    expander = MCP23017(i2c)
    calibration = {"drum_%d" % index: default_calibration() for index in range(3)}
    motion = MCP23017Motion(expander, calibration, enabled=True, clock=lambda: 0)

    motion.start({"target": ("blank", "blank", "blank"), "animation": {"stagger_ms": 0}}, 0)
    motion.poll(0)

    assert expander._output_shadow["A"] == 0x99
    assert expander._output_shadow["B"] == 0x09


def test_manual_steps_preserve_coil_phase_between_released_moves():
    i2c = FakeI2C()
    expander = MCP23017(i2c)
    calibration = {"drum_%d" % index: default_calibration() for index in range(3)}
    motion = MCP23017Motion(expander, calibration, clock=lambda: 0)
    motion._manual_positions[0] = 0
    motion._manual_desired[0] = 0

    motion.queue_manual(0, "step", 1)
    motion.poll(0)
    phase_after_first_move = motion._phases[0]

    motion.queue_manual(0, "step", 1)
    assert motion._maintenance_channel["phase"] == phase_after_first_move


def test_manual_half_flap_rounding_does_not_drift_against_full_flap():
    i2c = FakeI2C()
    expander = MCP23017(i2c)
    calibration = {"drum_%d" % index: default_calibration() for index in range(3)}
    motion = MCP23017Motion(expander, calibration, clock=lambda: 0)
    motion._manual_positions[0] = 0
    motion._manual_desired[0] = 0

    motion.queue_manual(0, "advance_half_flap")
    assert motion._maintenance_channel["manual_remaining"] == 85
    for now in range(0, 200, 2):
        motion.poll(now)
        if not motion.maintenance_active:
            break

    motion.queue_manual(0, "advance_half_flap")
    assert motion._maintenance_channel["manual_remaining"] == 86

