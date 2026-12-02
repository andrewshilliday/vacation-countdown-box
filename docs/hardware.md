# Hardware inventory and provisional wiring

## Agreed inventory

| Component | Quantity | Notes |
|---|---:|---|
| Elecrow CrowPanel ESP32-S3 5.79-inch E-Paper HMI | 1 | Sole controller; native 792 × 272 landscape, monochrome; exact revision to verify |
| WatangTech MCP23017 I/O expander module | 1 | I²C, 16 GPIO |
| 5 V 28BYJ-48 stepper motors | 3 | Verify motor labels and actual gearbox ratio |
| ULN2003 driver modules | 3 | Four inputs per motor |
| A3144 digital Hall sensors | 3 | One per mechanism; open-collector output, verify exact sensor/module pinout |
| Magnets | 3 | One detectable reference per drum |
| Regulated 5 V supply/distribution | 1 | Sizing and board power input to confirm |
| Custom 16-position split-flap drums | 3 | 50 × 94.5 mm bezel opening per digit; physical sticker order TBD |

E Ink board is CrowPanel, not a separate Waveshare module despite earlier conceptual notes. Verify exact product/revision and active area before mechanical commitments. Previous estimate of active area 139 × 47.74 mm is provisional.

## Earlier proposed pin mapping — NOT verified, do not wire blindly

| Signal | Proposed pin | Destination |
|---|---|---|
| I²C SDA | CrowPanel IO8 | MCP23017 SDA |
| I²C SCL | CrowPanel IO9 | MCP23017 SCL |
| Hundreds coils | GPA0–GPA3 | ULN2003 #1 IN1–IN4 |
| Tens coils | GPA4–GPA7 | ULN2003 #2 IN1–IN4 |
| Ones coils | GPB0–GPB3 | ULN2003 #3 IN1–IN4 |
| Hundreds Hall | GPB4 | A3144 OUT |
| Tens Hall | GPB5 | A3144 OUT |
| Ones Hall | GPB6 | A3144 OUT |
| Spare | GPB7 | Unused |

Expander power at 3.3 V, motor/ULN2003 power at regulated 5 V, Hall VCC at 5 V, common ground. Prior proposal uses MCP23017 internal pull-ups for open-collector Hall outputs, to 3.3 V, with no external resistor. Verify that exact A3144 devices/modules have no onboard pull-up to 5 V and that expander pull-ups are adequate with wire length and motor noise; external 3.3 V pull-ups may be necessary. Never feed 5 V logic into the ESP32/MCP23017 powered at 3.3 V. Verify I²C pull-ups also reference 3.3 V, expander reset/address strap and address (0x20 is common but not assumed). Verify ULN2003 module input thresholds with 3.3 V signaling, flyback diode COM wiring, and power ground. Do not connect independent USB and 5 V sources in a way that backfeeds either; follow board power documentation.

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
3. Test I²C scan and register outputs with drivers/motors initially disconnected. Confirm MCP23017 reset defaults/coil-off behavior. Verify each Hall sensor independently with magnet, using temporary serial diagnostics only. No threshold calibration.
4. Test one unloaded mechanism forward-only at safe speed, confirm Hall edge and measure revolution step count. Confirm physical 16-position sequence and per-drum offsets. Then test loaded mechanism and all three staggered/simultaneous with supply monitoring.
5. Verify actual E Ink pin mapping, black-white refresh and busy timeout, then four-level grayscale only if supported by verified panel driver. Determine refresh timing and display orientation.
6. Verify USB recovery before OTA work. Record actual pin mappings, measurements and hardware test outcomes in this document as confirmed.

## Not yet known

Exact board revision; free I²C GPIOs; safe flashing process and firmware image; display controller/driver and grayscale LUT; motor step mode and revolution counts; installed sticker sequences; Hall magnet geometry; supply sizing and noise; enclosure service access. None of these have been measured as part of this starter repository.
