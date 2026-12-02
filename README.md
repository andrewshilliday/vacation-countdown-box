# Vacation Countdown

Vacation Countdown is a local-network appliance inspired by Solari airport departure boards. Three 16-position split-flap drums show the remaining days, while a 792 × 272 E Ink panel presents the next trip in the Classic Departures style.

## Project status

The portable application logic, desktop simulator, bitmap renderer, settings UI, artwork catalog, and desktop test suite are usable. The assembled 5.79-inch panel has been tested in black-and-white landscape mode with the expected orientation.

The motors, Hall sensors, MCP23017 expander, and device Wi-Fi/time adapters are not integrated yet. `firmware/main.py` intentionally stops until those platform adapters are supplied. The simulator is useful for developing the application and display behavior, but it is not a substitute for mechanical hardware testing.

## Quick start

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The tests run on the desktop and do not flash, reset, or actuate hardware. Runtime files created by the simulator are ignored by Git.

## Run the simulator

```sh
python simulator/server.py
```

Then open:

| URL | Purpose |
|---|---|
| `http://127.0.0.1:8000/` | Configure the single vacation |
| `http://127.0.0.1:8000/clock` | View the simulated front face |
| `http://127.0.0.1:8000/settings` | Device settings, Wi-Fi, simulator time, and calibration |

`/maintenance` remains as a simulator compatibility alias for `/settings`.
For a static preview, run `python tools/preview.py`; it writes the ignored `simulator/preview.html` file.

## VS Code

The Run and Debug configuration `Run simulator dashboard` starts the local server. Available tasks include running tests, generating the display preview, and listing serial ports. None flashes firmware or energizes a motor.

## Device assets

The ESP32 cannot parse desktop TTF files at runtime. Regenerate bundled assets after changing source fonts or artwork:

```sh
python tools/build_bitmap_fonts.py
python tools/build_builtin_artwork.py
```

The device renderer uses Barlow Condensed for primary display text and IBM Plex Mono for flight and numeric information. Source artwork is retained so bounded device assets can be regenerated.

## Repository layout

- `firmware/` — portable application logic and MicroPython hardware boundaries
- `simulator/` — local HTTP simulator and E Ink preview endpoint
- `web/` — simulator pages and styles
- `assets/` — fonts and source artwork
- `docs/` — requirements, architecture, hardware notes, and display design
- `tests/` — desktop tests for application behavior and adapters
- `tools/` — preview and device-asset generation scripts

## Known limitations and next work

- Wire and verify one motor, Hall sensor, and expander channel before enabling the mechanical runtime; measure actual steps per drum revolution and per-character positions through Settings calibration.
- Add and verify the ESP32 Wi-Fi, time-sync, MCP23017, and stepper adapters.
- Complete physical movement, homing, fault-recovery, and long-running tests.
- Expand MQTT/Home Assistant discovery and command coverage after the core appliance works reliably.
- OTA, grayscale E Ink, and cloud integrations are intentionally deferred.

Read [docs/requirements.md](docs/requirements.md) for the product baseline, [docs/architecture.md](docs/architecture.md) for implementation boundaries, and [docs/hardware.md](docs/hardware.md) before connecting or powering hardware.

## Safety

Do not energize motors or flash firmware until the exact wiring and target port have been checked. Keep real Wi-Fi credentials and personal trip data out of Git. Review `git status` before committing.
