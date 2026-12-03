"""Measure one complete Hall cycle while advancing the first drum.

This diagnostic deliberately does not assume whether the sensor is active or
released when it starts.  It records the first observed edge, then stops when
that same edge is observed again.  The result is therefore one complete
mechanical cycle from matching Hall edges.

Run on the device with mpremote.  It drives only the first motor through the
MCP23017 and always releases the coils before exiting.
"""

import machine
import time


I2C_ADDRESS = 0x27
SDA_PIN = 9
SCL_PIN = 15
HALL_BIT = 4  # MCP23017 GPB4
GPIOA = 0x12
IODIRA = 0x00
GPIOB = 0x13
IODIRB = 0x01
GPPUB = 0x0D
MAX_STEPS = 6000
STEP_DELAY_MS = 5

# Two-coil full-step sequence for the first ULN2003 channel.
FULL_STEP_SEQUENCE = (0x03, 0x06, 0x0C, 0x09)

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
    i2c.writeto_mem(I2C_ADDRESS, GPIOA, b"\x00")


# Configure the first motor output and the active-low Hall input.
i2c.writeto_mem(I2C_ADDRESS, IODIRA, b"\x00")
i2c.writeto_mem(I2C_ADDRESS, IODIRB, b"\xff")
i2c.writeto_mem(I2C_ADDRESS, GPPUB, bytes((1 << HALL_BIT,)))
release_coils()

start_state = hall_state()
last_state = start_state
first_edge = None
first_edge_step = None
cycle_steps = None

print("Hall step measurement started on GPB4; active=0, released=1")
print("Initial state:", "ACTIVE" if start_state == 0 else "RELEASED")
print("Advancing first motor with full steps; maximum steps:", MAX_STEPS)

try:
    for step in range(1, MAX_STEPS + 1):
        i2c.writeto_mem(I2C_ADDRESS, GPIOA, bytes((FULL_STEP_SEQUENCE[(step - 1) % 4],)))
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
