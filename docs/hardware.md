# Hardware inventory and provisional wiring

## Agreed inventory

| Component | Quantity | Notes |
|---|---:|---|
| Elecrow CrowPanel ESP32-S3 5.79-inch E-Paper HMI | 1 | Sole controller; native 792 × 272 landscape, monochrome; exact revision to verify |
| WatangTech MCP23017 I/O expander module | 1 | I²C, 16 GPIO |
| 5 V 28BYJ-48 stepper motors | 3 | 1:1 external motor/drum gearing; provisional current value is 2,048 full motor steps per Hall cycle on the first drum |
| ULN2003 driver modules | 3 | Four inputs per motor |
| A3144 digital Hall sensors | 3 | One per mechanism; open-collector output, verify exact sensor/module pinout |
| Magnets | 3 | One detectable reference per drum |
| Regulated 5 V supply/distribution | 1 | Sizing and board power input to confirm |
| Custom 12-position split-flap drums | 3 | 50 × 94.5 mm bezel opening per digit; physical sticker order TBD |

E Ink board is CrowPanel, not a separate Waveshare module despite earlier conceptual notes. Verify exact product/revision and active area before mechanical commitments. Previous estimate of active area 139 × 47.74 mm is provisional.

## Observed GPIO header mapping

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

This confirms the physical header layout. It does not by itself verify the
electrical behavior of each GPIO during boot or the final I²C assignment.

## Confirmed ESP/MCP23017 wiring

The first bring-up test used the CrowPanel USB connection for power and
serial access. With motors, ULN2003 boards and Hall sensors disconnected, the
MCP23017 responded successfully on the following connections:

| Signal | CrowPanel | MCP23017 |
|---|---|---|
| I²C SDA | IO9 | SDA |
| I²C SCL | IO15 | SCL |
| Logic power | 3V3 | VCC |
| Ground | GND | GND |

A0, A1 and A2 are currently pulled high, so the confirmed I²C address is
`0x27`. The device returned the MCP23017 reset defaults (`IODIRA = 0xff`,
`IODIRB = 0xff`), confirming that both ports start as inputs. The expander
reset and interrupt pins were not connected during this test.

The ESP32-S3, MicroPython runtime, I²C bus and expander response have now
been verified. This does not verify motor-driver input thresholds, Hall
sensor wiring, or the proposed expander assignments below.

## Complete wiring reference

This is the software-assigned channel map used by the firmware. The GPIO
assignments are fixed; physical wiring should still be continuity-checked
before each motor is energized.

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
`0x27`. Connect RESET and INTA/INTB only if the module-specific design later
requires them; the current firmware does not use those pins.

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
| Hundreds Hall | Sensor-rated supply | Common ground | GPB4 |
| Tens Hall | Sensor-rated supply | Common ground | GPB5 |
| Ones Hall | Sensor-rated supply | Common ground | GPB6 |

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

IO8/IO9 must be checked against exact board schematic and E Ink, buttons, SD or other onboard peripheral use. Do not assume general-purpose ESP32-S3 pinout matches CrowPanel. Pin conflicts are a blocking issue. Panel SPI and busy/reset/DC/CS pins must be taken from the correct board revision and driver; none are finalized here.

## References for technical verification

- [Elecrow CrowPanel 5.79-inch product](https://www.elecrow.com/crowpanel-esp32-5-79-e-paper-hmi-display-with-272-792-resolution-black-white-color-driven-by-spi-interface.html)
- [Elecrow 5.79-inch wiki](https://media-cdn.elecrow.com/wiki/CrowPanel_ESP32_E-paper_5.79-inch_HMI_Display.html)
- [Expander listing used](https://www.amazon.com/dp/B0FBGCC822)
- [Hall sensor listing used](https://www.amazon.com/dp/B0CHDSD62C)

Links are prior project references, not freshly verified in this packaging step. Elecrow advertises black/white. Prior research suggests a GDEY0579T93 / dual SSD1683 panel may support four gray levels; exact installed panel and waveform not confirmed. Waveshare/Good Display equivalent drivers may inform implementation, but don't blindly apply waveforms. Obtain actual model markings and verify safe driver operation.

## Hardware bring-up gates

1. Confirm exact board revision and schematic, available pins, flash/PSRAM, power input and USB access. Back up factory firmware if appropriate before flashing; obtain user approval before any flash or reset. Verify correct MicroPython build and boot path.
2. With power disconnected check actual modules, polarity, pinout, common ground and rail isolation. Confirm supply current budget for all three steppers plus display and ESP32; measure peak and voltage droop. Add appropriate decoupling/bulk capacitance based on measured behavior. Confirm 3.3 V I²C and Hall logic. No final power rating yet.
3. **I²C scan and MCP23017 register response are confirmed:** the expander responds at `0x27` on IO9/IO15 with drivers, motors and Hall sensors disconnected, and both ports report their input reset defaults. The first A3144-style Hall sensor has also been electrically verified on GPB4: the input reads high with no magnet and switches low when the magnet is held near the marked face. The installed sensor/magnet geometry has now been confirmed active with the magnet stationary near the mounted sensor. Continue with edge/step-count measurement; no threshold calibration yet.
4. **Initial one-motor forward test completed qualitatively:** one unloaded mechanism moved during 32-half-step and 256-half-step tests, with the coils released after each test. A five-drum-revolution test using the two-coil full-step sequence also completed smoothly, with no abnormal behavior reported. The prior mechanical configuration measured matching Hall activation edges 2,049 full motor steps apart. On the current 1:1 configuration, the corrected forward-direction diagnostic measured a 2,048-step Hall cycle. These are measured Hall-to-Hall cycles, not yet proven drum-revolution counts or calibrated 12-position maps; repeat for the other drums after they are wired.
5. Verify actual E Ink pin mapping, black-white refresh and busy timeout, then four-level grayscale only if supported by verified panel driver. Determine refresh timing and display orientation. **Black-and-white refresh and landscape orientation have now been verified on the assembled 5.79-inch panel.** The initial test used the dual-SSD1683 MicroPython driver and produced a correctly oriented 792 × 272 diagnostic pattern. Grayscale remains unverified.
6. Verify USB recovery before OTA work. Record actual pin mappings, measurements and hardware test outcomes in this document as confirmed.

## Not yet known

The current mechanism uses 1:1 external motor/drum gearing. The current provisional value is 2,048 full motor steps per Hall cycle on the first drum; the earlier 2,049-step measurement came from the prior mechanical configuration. Treat the current value as a starting default, verify the other drums separately, and fine-tune each 12-position map through Settings. Exact board revision; grayscale LUT; installed sticker sequences; per-drum Hall geometry; supply sizing and noise; enclosure service access remain open. The ESP32-S3, 8 MB flash/PSRAM, MicroPython runtime, I²C candidate pins, display controller/pin map, black-and-white refresh, and display orientation have now been verified on the received board.
