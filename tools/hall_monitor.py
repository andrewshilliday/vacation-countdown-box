"""MicroPython diagnostic for the first drum's Hall sensor.

Run on the device with mpremote.  The monitor does not drive any motor
outputs; it only configures MCP23017 GPB4 as a pulled-up input and reports
active-low state changes.
"""

import machine
import time


I2C_ADDRESS = 0x27
SDA_PIN = 9
SCL_PIN = 15
HALL_BIT = 4  # MCP23017 GPB4
i2c = machine.I2C(
    0,
    scl=machine.Pin(SCL_PIN),
    sda=machine.Pin(SDA_PIN),
    freq=400_000,
)

# Port B: all inputs, with only GPB4's internal pull-up enabled.
i2c.writeto_mem(I2C_ADDRESS, 0x01, bytes((0xFF,)))
i2c.writeto_mem(I2C_ADDRESS, 0x0D, bytes((1 << HALL_BIT,)))


def hall_state():
    value = i2c.readfrom_mem(I2C_ADDRESS, 0x13, 1)[0]
    return (value >> HALL_BIT) & 1


last = hall_state()
print("Hall monitor started on GPB4; active=0, released=1")
print("Initial state:", "ACTIVE" if last == 0 else "RELEASED")

try:
    while True:
        current = hall_state()
        if current != last:
            if current == 0:
                print("ACTIVATED")
            else:
                print("RELEASED")
            last = current
        time.sleep_ms(25)
except KeyboardInterrupt:
    print("Hall monitor stopped")
