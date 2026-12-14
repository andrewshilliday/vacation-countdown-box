# Hardware specification, wiring, and verification boundaries

This document records the documented hardware and wiring reference. It does
not claim that every physical connection, power condition, Hall channel,
display timing, or calibration value has been commissioned. Current observed
results and unresolved items are tracked in
[`commissioning-status.md`](commissioning-status.md).

## Hardware inventory

| Component | Quantity | Notes |
|---|---:|---|
| Elecrow CrowPanel ESP32-S3 5.79-inch E-Paper HMI | 1 | Sole controller; native 792 × 272 landscape, monochrome |
| WatangTech MCP23017 I/O expander module | 1 | I²C, 16 GPIO |
| 5 V 28BYJ-48 stepper motors | 3 | 1:1 external motor/drum gearing; current working value is 2,048 full motor steps per Hall cycle |
| ULN2003 driver modules | 3 | Four inputs per motor |
| A3144 digital Hall sensors | 3 | One per mechanism; active-low open-collector output |
| Magnets | 3 | One detectable reference per drum |
| Regulated 5 V supply/distribution | 1 | Powers the motor drivers and Hall sensors |
| XL-USBHUB CH334 4-port USB 2.0 external hub | 1 | Provides shared USB data and 5 V power connections |
| Custom 12-position split-flap drums | 3 | 50 × 94.5 mm bezel opening per digit; character order is configured per drum |

The E Ink panel is integrated into the CrowPanel and is driven by the board's
internal connections; no external display wiring is required.

## CrowPanel GPIO header

The 2×10 header on the received 5.79-inch CrowPanel is labeled as follows,
with the left and right values representing the two columns:

| Left column | Right column |
|---|---|
| IO8 | IO3 |
| IO14 | IO9 |
| IO16 | IO15 |
| IO18 | IO17 |
| IO20 | IO19 |
| IO38 | IO21 |
| 3V3 | GND |
| 3V3 | GND |
| 3V3 | GND |
| 3V3 | GND |

This is the physical header layout used by the project.

## Documented ESP/MCP23017 wiring

The MCP23017 uses the following connections:

| Signal | CrowPanel | MCP23017 |
|---|---|---|
| I²C SDA | IO9 | SDA |
| I²C SCL | IO15 | SCL |
| Logic power | 3V3 | VCC |
| Ground | GND | GND |

A0, A1 and A2 are currently pulled high, so the confirmed I²C address is
`0x27`. The expander reset and interrupt pins are not used by the firmware and
remain unconnected.

The connected prototype has reported a running MicroPython application and a
working HTTP service. That observation is consistent with the ESP32-S3,
MicroPython runtime, and I²C path being usable, but it is not a substitute for
continuity, voltage, Hall-signal, or under-load verification.

## Complete wiring reference

Use this fixed channel map for all three mechanisms. Continuity-check each
connection before energizing a motor.

| Signal | MCP23017 pin | Destination |
|---|---|---|
| I²C SDA | SDA | CrowPanel IO9 |
| I²C SCL | SCL | CrowPanel IO15 |
| Hundreds coils | GPA0, GPA1, GPA2, GPA3 | ULN2003 #1 IN1, IN2, IN3, IN4 |
| Tens coils | GPA4, GPA5, GPA6, GPA7 | ULN2003 #2 IN1, IN2, IN3, IN4 |
| Ones coils | GPB0, GPB1, GPB2, GPB3 | ULN2003 #3 IN1, IN2, IN3, IN4 |
| Hundreds Hall output | GPB4 | Hundreds Hall sensor OUT |
| Tens Hall output | GPB5 | Tens Hall sensor OUT |
| Ones Hall output | GPB6 | Ones Hall sensor OUT |
| Spare input | GPB7 | Leave unconnected |

### CrowPanel to MCP23017

| CrowPanel | MCP23017 | Purpose |
|---|---|---|
| IO9 | SDA | I²C data |
| IO15 | SCL | I²C clock |
| 3V3 | VCC | MCP23017 logic supply |
| GND | GND | Common logic ground |

The MCP23017 address straps A0, A1 and A2 are pulled high, giving address
`0x27`. RESET and INTA/INTB remain unconnected; the current firmware does not
use those pins.

### MCP23017 to ULN2003 driver modules

Use one ULN2003 module per motor. The motor plugs into the module's keyed
five-wire motor socket; do not connect the five motor wires directly to the
MCP23017.

| Motor | ULN2003 IN1 | ULN2003 IN2 | ULN2003 IN3 | ULN2003 IN4 |
|---|---|---|---|---|
| Hundreds | GPA0 | GPA1 | GPA2 | GPA3 |
| Tens | GPA4 | GPA5 | GPA6 | GPA7 |
| Ones | GPB0 | GPB1 | GPB2 | GPB3 |

For each ULN2003 module:

- Connect its motor supply input to regulated **5 V**.
- Connect its GND to the common ground.
- Connect IN1–IN4 exactly as shown above.
- Connect the motor only to the module's motor socket.
- If the particular module exposes a ULN2003 COM/flyback terminal, connect it
  to the motor supply positive as specified by that module. Do not assume a
  terminal exists if the board does not label one.

The MCP23017's 3.3 V GPIO output must be accepted by the ULN2003 input stage;
do not add a 5 V pull-up to any MCP23017 GPIO.

### Hall sensor connections

| Sensor | VCC | GND | OUT |
|---|---|---|---|
| Hundreds Hall | 5 V | Common ground | GPB4 |
| Tens Hall | 5 V | Common ground | GPB5 |
| Ones Hall | 5 V | Common ground | GPB6 |

The firmware expects an active-low, open-collector Hall output. The MCP23017
input pull-ups raise the signal to 3.3 V; when the magnet activates the sensor,
the output should pull the GPIO low. If an external pull-up is needed, it must
go to **3.3 V**, never 5 V.

The physical leg order of an A3144-style bare sensor depends on the exact
package orientation and marking. Identify VCC, GND and OUT from the sensor's
actual datasheet/marking; do not infer the order from the wire colors or from a
different sensor batch. A Hall sensor/module powered from 5 V must still have
an open-collector output pulled up only to 3.3 V at GPB4/5/6.

### Power and ground rules

- The ESP32/MCP23017 logic rail is **3.3 V**.
- The ULN2003 motor rail is regulated **5 V**.
- All ESP, MCP23017, ULN2003 and Hall-sensor grounds must be common.
- Do not feed 5 V into the CrowPanel 3V3 header or MCP23017 VCC.
- Do not power the motor coils from the ESP32 or MCP23017.
- Avoid connecting independent USB and 5 V sources in a way that backfeeds
  either supply; use the CrowPanel's documented power input.
- Verify the 5 V rail does not droop when a motor starts and keep motor wiring
  separate from sensitive I²C wiring where practical.

Distribute the regulated 5 V supply as two shared rails:

| Rail | Branches |
|---|---|
| **5 V positive** | CH334 external-power input, ULN2003 #1 motor supply, ULN2003 #2 motor supply, ULN2003 #3 motor supply, and Hall sensor VCC |
| **GND** | CH334 ground, all three ULN2003 grounds, all three Hall sensor grounds, MCP23017 GND, and CrowPanel GND |

Run each motor-driver power branch directly from the 5 V positive and GND
rails. Do not route motor current through the CrowPanel, MCP23017, I²C wiring,
or a USB data cable. The common ground is required for the MCP23017 output
signals and Hall sensor inputs to have a valid reference.

### USB hub power and data wiring

The XL-USBHUB CH334 is the shared USB connection point for the laptop and
CrowPanel. Use it as follows:

| Connection | Hub connection | Purpose |
|---|---|---|
| Laptop | Hub upstream USB host port | Serial data and firmware access |
| Regulated 5 V supply | Hub external-power input | Powers the hub and downstream USB ports |
| CrowPanel USB-C | Hub downstream USB port | ESP power and USB serial/data |

The CH334 power switch must be set to its external-power position when the
5 V supply is connected. The laptop remains the USB host; the external 5 V
input supplies the hub and its downstream ports.

The motor-driver 5 V rail is a separate branch from the regulated 5 V supply:
connect the supply to the ULN2003 motor-driver power terminals, not through a
USB data cable or an unverified hub port. Keep the supply ground, hub ground,
CrowPanel ground, MCP23017 ground, ULN2003 grounds and Hall-sensor grounds
common.

Do not connect multiple independent 5 V sources to the same USB or power rail.
Before using the hub in the enclosure, verify the external-power switch
position, output voltage, connector polarity and total current capacity. The
hub provides convenient power and data distribution; it is not a substitute
for a dedicated motor power branch.

IO9 and IO15 are assigned to the external I²C expander. The remaining
CrowPanel header GPIOs are not used by the external mechanism wiring. The
integrated E Ink panel uses the board's internal connections.

## Hardware references

- [Elecrow CrowPanel 5.79-inch product](https://www.elecrow.com/crowpanel-esp32-5-79-e-paper-hmi-display-with-272-792-resolution-black-white-color-driven-by-spi-interface.html)
- [Elecrow 5.79-inch wiki](https://media-cdn.elecrow.com/wiki/CrowPanel_ESP32_E-paper_5.79-inch_HMI_Display.html)
- [Expander listing used](https://www.amazon.com/dp/B0FBGCC822)
- [Hall sensor listing used](https://www.amazon.com/dp/B0CHDSD62C)

The project is configured for the CrowPanel's black-and-white landscape
display path. Physical orientation, refresh timing, and busy behavior remain
commissioning checks. Grayscale operation is not part of the current
configuration.

## Current evidence boundary

The device has successfully returned a healthy application state after a
manual reboot, including valid Wi-Fi/time, connected MQTT, idle available
motion, and no current application fault. Historical serial logs include
Hall-reference and display/runtime faults. Until the checks below are repeated
under controlled conditions, do not describe the motor channels or panel as
fully verified.

## Verification checklist

Before normal operation:

1. Confirm the 5 V supply remains stable while all three motors run and that
   the logic rail remains 3.3 V.
2. Verify each Hall sensor reads high when released and low when the magnet is
   present.
3. Measure the Hall-to-Hall step count for each drum. Use the measured value
   in Settings; 2,048 is the current working value for the installed motors.
4. Home each drum, then record all 12 visible characters in its calibration
   table.
5. Confirm the E Ink panel remains correctly oriented and performs the
   black-and-white refresh without a busy timeout.
6. Confirm USB recovery and retain the USB connection as the service path.

The current build does not use grayscale E Ink, a battery-backed clock, or
external display wiring. Mechanical character order and positions are stored
per drum in Settings. Record the result of each physical check in
[`commissioning-status.md`](commissioning-status.md).
