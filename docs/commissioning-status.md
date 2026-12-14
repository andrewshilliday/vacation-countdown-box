# Commissioning status

**Last observed:** 2026-12-14
**Scope:** evidence from the connected prototype, not a substitute for the
hardware verification checklist in [`hardware.md`](hardware.md).

## Current observed state

After a manual reboot, the device's local HTTP API returned successfully and
reported:

- Wi-Fi connected with valid network time.
- MQTT connected and running.
- Motion available and idle, with no current application fault.
- No vacation configured; the authoritative application state was `unplanned`.
- The diagnostics endpoint was reachable.

The current observation confirms application reachability and basic service
readiness. It does not prove correct physical flap alignment, Hall sensing,
power stability, E Ink waveform timing, or complete calibration.

## Workspace hardening and OTA rollout

The workspace now includes bounded persistent diagnostics with boot count,
uptime, throttled log writes, and optional heap measurements in the state API.
The Settings page was simplified to show a compact device summary while
keeping required clock, network, motion, and calibration controls. These
changes passed 123 desktop tests and a browser JavaScript syntax check.

The corrected scoped OTA package was accepted as signed by the device and
included the root `main.py` entrypoint, the runtime diagnostics, HTTP service,
and Settings page. After the API restart, the device returned HTTP 200 and
reported boot count 1, live uptime, approximately 7.9 MiB free heap, valid
Wi-Fi/time, connected MQTT, idle available motion, and no current fault.

## Deployment evidence

- The current firmware modules, web pages, bitmap fonts, artwork, recovery
  assets, and root entrypoint were copied over the verified USB service path.
- Device configuration, credentials, uploaded artwork, calibration, and time
  state were preserved during that rollout.
- The later OTA rollout preserved the same device state and did not include
  configuration, credentials, calibration, artwork, or time files.
- Desktop tests passed: 123 tests.
- The full generated asset package exceeded the device updater's 512 KiB limit;
  full rollouts should use USB or a deliberately scoped signed package.

## Open commissioning items

- Verify the 5 V motor rail and 3.3 V logic rail under motor load.
- Verify each Hall sensor's released and active readings.
- Resolve and retest historical Hall-reference failures reported for motor
  channels.
- Verify the E Ink panel orientation, refresh timing, and recovery display on
  the assembled hardware.
- Measure and record steps per Hall cycle and record all 12 character positions
  for every drum.
- Exercise the scheduled, active, and completed lifecycle with a test
  vacation, then verify Wi-Fi/time recovery behavior.

## Evidence handling

Serial logs are bounded and may contain historical faults. Treat the current
HTTP state and a fresh physical test as separate evidence; a clean application
state does not erase an earlier hardware fault. Do not mark an item complete
without recording the test conditions and result here.
