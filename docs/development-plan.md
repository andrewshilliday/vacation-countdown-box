# Development and commissioning plan

## Completed prototype work

- Portable countdown, lifecycle, validation, and New York time rules.
- Atomic configuration persistence and shared HTTP/MQTT mutation path.
- Mobile-oriented configuration and Settings UI.
- Shared black-and-white E Ink renderer and desktop bitmap simulator.
- Barlow Condensed and IBM Plex Mono bitmap-font pipeline.
- Built-in and uploaded PBM artwork.
- Wi-Fi reconnect/recovery AP and New York time-service boundary.
- MCP23017 expander, full-step motor control, Hall homing, and calibration UI.
- Desktop tests for application, storage, rendering, Wi-Fi, MQTT, motion, and
  fault-recovery behavior.

## Current software and device status

Last observed 2026-12-14:

- The current firmware and generated assets were copied to the connected
  CrowPanel over USB without replacing configuration, Wi-Fi/MQTT credentials,
  artwork upload, calibration, or time state.
- After a manual reboot, the device HTTP API returned successfully. The device
  reported valid Wi-Fi and network time, a connected MQTT service, available
  idle motion, no current application fault, and no configured vacation.
- Desktop validation remains green: 121 tests passed.
- Workspace hardening was rolled out through a scoped signed OTA package:
  bounded/timestamped
  diagnostics with boot count, uptime, and optional heap values; throttled log
  persistence; and a simplified Settings page with one motor-save path.
- Post-reboot HTTP verification reported boot count, uptime, heap, healthy
  network/time/MQTT state, idle available motion, and no current fault.
- Desktop validation after that hardening remains green: 123 tests passed.
- A full generated application package containing all firmware and assets was
  larger than the device updater's 512 KiB package limit. Keep USB as the
  service path for full rollouts, or build a deliberately scoped OTA package
  containing only changed files.

## Remaining hardware validation checklist

1. Verify the panel rendering and recovery screen on the assembled CrowPanel.
2. Verify one motor/Hall channel from Settings, including homing, full-step
   speed, Hall transition, and calibration recording.
3. Calibrate all three drums and confirm arbitrary installed character order.
4. Run the integrated countdown through scheduled, active, and completed
   states.
5. Verify Wi-Fi restart, failed-credential AP recovery, time loss, and return
   to valid-time operation.

Automatic motion is enabled in the current `firmware/main.py` build. Do not
describe the build as fully commissioned until the persisted calibration,
power rails, panel timing, and all three Hall channels have been verified.

Historical serial logs include Hall-reference failures and display/runtime
faults. A later manual reboot produced a healthy HTTP state response, but that
does not by itself close the physical commissioning items.

## After the first ready prototype

- Expand Home Assistant discovery and lifecycle/event coverage.
- Measure memory and timing while HTTP, MQTT, E Ink, and motor services run
  together.
- Add additional timezone support if the project is generalized for open
  source use.
- Keep signed local-network application updates available for maintenance; use
  USB for full firmware-image replacement.

Grayscale E Ink, cloud services, live flight data, multiple vacations, history,
authentication, configuration import/export, and persistent manual modes are
not part of this prototype.
