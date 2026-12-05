"""Measure Hall-cycle step repeatability at several motor speeds.

This diagnostic accepts either initial Hall state.  At each configured speed,
it waits for one edge and then measures two complete cycles by counting until
that same edge is seen again.  It is intended for the first connected drum.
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
MAX_STEPS_PER_SPEED = 8000
CYCLES_PER_SPEED = 2
STEP_DELAYS_MS = (10, 5, 2)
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
    i2c.writeto_mem(I2C_ADDRESS, GPIOA, b"\x00")


def measure_speed(delay_ms):
    last_state = hall_state()
    first_edge = None
    previous_edge_step = None
    cycles = []
    step = 0

    print("Speed", delay_ms, "ms; starting state", "ACTIVE" if last_state == 0 else "RELEASED")

    while step < MAX_STEPS_PER_SPEED and len(cycles) < CYCLES_PER_SPEED:
        step += 1
        i2c.writeto_mem(I2C_ADDRESS, GPIOA, bytes((FULL_STEP_SEQUENCE[(step - 1) % 4],)))
        time.sleep_ms(delay_ms)
        current_state = hall_state()

        if current_state != last_state:
            edge = (last_state, current_state)
            print("  ", "ACTIVATED" if current_state == 0 else "RELEASED", "at step", step)
            if first_edge is None:
                first_edge = edge
                previous_edge_step = step
            elif edge == first_edge:
                cycle_steps = step - previous_edge_step
                cycles.append(cycle_steps)
                previous_edge_step = step
                print("  cycle", len(cycles), "=", cycle_steps, "steps")
            last_state = current_state

    return cycles


i2c.writeto_mem(I2C_ADDRESS, IODIRA, b"\x00")
i2c.writeto_mem(I2C_ADDRESS, IODIRB, b"\xff")
i2c.writeto_mem(I2C_ADDRESS, GPPUB, bytes((1 << HALL_BIT,)))
release_coils()

print("Hall speed sweep started on GPB4; active=0, released=1")
try:
    for delay_ms in STEP_DELAYS_MS:
        cycles = measure_speed(delay_ms)
        print("Speed", delay_ms, "ms results:", cycles)
        if len(cycles) != CYCLES_PER_SPEED:
            print("  WARNING: incomplete measurement at this speed")
finally:
    release_coils()
    print("Motor coils released")
