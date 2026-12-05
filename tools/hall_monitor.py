"""MicroPython diagnostic for a Hall sensor.

Run on the device with mpremote. The monitor does not drive motor outputs;
it reports active-low state changes from either an MCP23017 port-B input or a
direct ESP32 GPIO input.

The default monitors MCP23017 GPB4.  To select another input without editing
the file, set ``HALL_ARGS`` in the same mpremote session before running it::

    mpremote connect PORT exec "HALL_ARGS=('mcp23017', 5)" run hall_monitor.py

The first value can also be ``'gpio'`` for a direct ESP32 GPIO input.
"""

import machine
import time

# Configure these constants before uploading the diagnostic.  ``mpremote run``
# does not pass trailing words as Python script arguments; it treats them as
# additional mpremote commands.  The confirmed hardware uses MCP23017 GPB4.
SOURCE = "mcp23017"
INPUT_NUMBER = 4

try:
    # ``mpremote exec`` and ``run`` share the device session namespace.
    SOURCE, INPUT_NUMBER = HALL_ARGS
except NameError:
    pass


I2C_ADDRESS = 0x27
SDA_PIN = 9
SCL_PIN = 15
GPIOB = 0x13
GPPUB = 0x0D

if SOURCE == "gpio":
    # Hall sensors are expected to be active-low open-collector outputs.
    hall_input = machine.Pin(INPUT_NUMBER, machine.Pin.IN, machine.Pin.PULL_UP)

    def hall_state():
        return hall_input.value()

else:
    i2c = machine.I2C(
        0,
        scl=machine.Pin(SCL_PIN),
        sda=machine.Pin(SDA_PIN),
        freq=400_000,
    )

    # Port B: all inputs, with only the selected bit's internal pull-up enabled.
    i2c.writeto_mem(I2C_ADDRESS, 0x01, b"\xff")
    i2c.writeto_mem(I2C_ADDRESS, GPPUB, bytes((1 << INPUT_NUMBER,)))

    def hall_state():
        value = i2c.readfrom_mem(I2C_ADDRESS, GPIOB, 1)[0]
        return (value >> INPUT_NUMBER) & 1


last = hall_state()
print("Hall monitor started on", SOURCE, INPUT_NUMBER, "; active=0, released=1")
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
