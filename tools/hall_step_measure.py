"""Measure one complete Hall cycle while advancing the first drum.

This diagnostic deliberately does not assume whether the sensor is active or
released when it starts.  It records the first observed edge, then stops when
that same edge is observed again.  The result is therefore one complete
mechanical cycle from matching Hall edges.

Run on the device with mpremote. It drives one motor through the MCP23017 and
always releases the coils before exiting. Set ``MOTOR_ARGS`` and ``HALL_ARGS``
in the same mpremote session to select another mapping, for example::

    mpremote connect PORT exec "MOTOR_ARGS=('B', 0); HALL_ARGS=6" run hall_step_measure.py
"""

import machine
import time


I2C_ADDRESS = 0x27
SDA_PIN = 9
SCL_PIN = 15
HALL_BIT = 4  # MCP23017 GPB4
MOTOR_PORT = "A"
MOTOR_START_BIT = 0
GPIOA = 0x12
IODIRA = 0x00
GPIOB = 0x13
IODIRB = 0x01
GPPUB = 0x0D
MAX_STEPS = 6000
STEP_DELAY_MS = 5

try:
    MOTOR_PORT, MOTOR_START_BIT = MOTOR_ARGS
except NameError:
    pass

try:
    HALL_BIT = HALL_ARGS
except NameError:
    pass

if MOTOR_PORT not in ("A", "B") or MOTOR_START_BIT not in (0, 4):
    raise ValueError("MOTOR_ARGS must be ('A' or 'B', 0 or 4)")
if HALL_BIT < 0 or HALL_BIT > 7:
    raise ValueError("HALL_ARGS must be an MCP23017 port-B bit from 0 to 7")

MOTOR_GPIO = GPIOA if MOTOR_PORT == "A" else GPIOB
MOTOR_IODIR = IODIRA if MOTOR_PORT == "A" else IODIRB
MOTOR_MASK = 0x0F << MOTOR_START_BIT
HALL_MASK = 1 << HALL_BIT

# Two-coil full-step sequence in the confirmed forward drum direction.
FULL_STEP_SEQUENCE = (0x09, 0x0C, 0x06, 0x03)

i2c = machine.I2C(
    0,
    scl=machine.Pin(SCL_PIN),
    sda=machine.Pin(SDA_PIN),
    freq=400_000,
)


def hall_state():
    value = i2c.readfrom_mem(I2C_ADDRESS, GPIOB, 1)[0]
    return (value >> HALL_BIT) & 1


def release_coils():
    i2c.writeto_mem(I2C_ADDRESS, MOTOR_GPIO, b"\x00")


# Configure four motor outputs and the active-low Hall input.
motor_iodir = 0xFF & ~MOTOR_MASK
if MOTOR_PORT == "B":
    motor_iodir |= HALL_MASK
i2c.writeto_mem(I2C_ADDRESS, MOTOR_IODIR, bytes((motor_iodir,)))
if MOTOR_PORT == "A":
    i2c.writeto_mem(I2C_ADDRESS, IODIRB, b"\xff")
i2c.writeto_mem(I2C_ADDRESS, GPPUB, bytes((HALL_MASK,)))
release_coils()

start_state = hall_state()
last_state = start_state
first_edge = None
first_edge_step = None
cycle_steps = None

print("Hall step measurement started on GPB", HALL_BIT, "with motor", MOTOR_PORT + str(MOTOR_START_BIT), "; active=0, released=1")
print("Initial state:", "ACTIVE" if start_state == 0 else "RELEASED")
print("Advancing first motor with full steps; maximum steps:", MAX_STEPS)

try:
    for step in range(1, MAX_STEPS + 1):
        pattern = FULL_STEP_SEQUENCE[(step - 1) % 4] << MOTOR_START_BIT
        i2c.writeto_mem(I2C_ADDRESS, MOTOR_GPIO, bytes((pattern,)))
        time.sleep_ms(STEP_DELAY_MS)
        current_state = hall_state()

        if current_state != last_state:
            edge = "ACTIVATED" if current_state == 0 else "RELEASED"
            print(edge, "at step", step)

            if first_edge is None:
                first_edge = (last_state, current_state)
                first_edge_step = step
                print("Measuring from this edge to the next matching edge")
            elif (last_state, current_state) == first_edge:
                cycle_steps = step - first_edge_step
                print("Matching edge at step", step)
                print("Complete Hall cycle steps:", cycle_steps)
                break

            last_state = current_state

    if cycle_steps is None:
        print("No complete matching-edge cycle observed within", MAX_STEPS, "steps")
finally:
    release_coils()
    print("Motor coils released")
