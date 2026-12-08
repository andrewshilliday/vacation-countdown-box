# Development plan

## Completed prototype work

- Portable countdown, lifecycle and validation rules.
- Atomic configuration persistence and shared HTTP/MQTT mutation path.
- Mobile-oriented configuration and Settings UI.
- Shared black-and-white E Ink renderer and desktop bitmap simulator.
- Barlow Condensed and IBM Plex Mono bitmap-font pipeline.
- Built-in and uploaded PBM artwork.
- Wi-Fi reconnect/recovery AP and New York time-service boundary.
- MCP23017 expander, full-step motor control, Hall homing and calibration UI.
- Desktop tests for application, storage, rendering, Wi-Fi, MQTT, motion and
  fault-recovery behavior.

## Current hardware validation checklist

1. Copy the generated firmware assets, including `assets/recovery/`, bitmap
   fonts and artwork, to the device filesystem.
2. Verify the panel rendering and recovery screen on the assembled CrowPanel.
3. Verify one motor/Hall channel from Settings, including homing, full-step
   speed, Hall transition and calibration recording.
4. Calibrate all three drums and confirm arbitrary installed character order.
5. Run the integrated countdown through scheduled, active and completed states.
6. Verify Wi-Fi restart, failed-credential AP recovery, time loss and return
   to valid-time operation.

Automatic motion is enabled in the commissioned `firmware/main.py` build after
the persisted calibration has been verified.

## After the first ready prototype

- Expand Home Assistant discovery and lifecycle/event coverage.
- Measure memory and timing while HTTP, MQTT, E Ink and motor services run
  together.
- Add additional timezone support if the project is generalized for open
  source use.
- Keep signed local-network application updates available for maintenance; use
  USB for full firmware-image replacement.

Grayscale E Ink, cloud services, live flight data, multiple vacations, history,
authentication, configuration import/export and persistent manual modes are
not part of this prototype.
