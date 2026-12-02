# Software Design Description

This document describes the current prototype architecture and the remaining hardware validation work. Requirements take precedence.

## Architecture

```mermaid
flowchart TD
  Web[Browser / HTTP API] --> App[Application controller]
  HA[Home Assistant / MQTT] <--> MQ[MQTT adapter]
  MQ <--> App
  App --> Rules[Pure countdown and lifecycle rules]
  App --> Store[Local persistent storage]
  App --> Motor[Split-flap controller]
  App --> Render[Monochrome template renderer]
  Net[Wi-Fi / time service] --> App
  Motor --> IO[MCP23017 / stepper / Hall adapter]
  Render --> EPD[Panel driver]
  App --> Update[Local OTA service]
```

One authoritative application controller owns desired state and applies validated commands. HTTP and MQTT are adapters, not separate applications. The hardware layer reports actual commanded/homed state and faults; no optical character feedback is available. Use an injected clock for portable tests. Separate desired target from last successfully reached target, including per-drum unknown/fault states.

## Proposed modules

| Module under firmware/ | Responsibility |
|---|---|
| `main.py`, `runtime.py` | Boot scaffold and cooperative service orchestration |
| `app.py` | Application state, command validation, reconciliation |
| `countdown.py` | Pure lifecycle and local-calendar countdown rules |
| `config.py`, `storage.py` | Schema, validation, versioned persistence |
| `splitflap.py` | Forward homing, target mapping, motion scheduling |
| `mcp23017.py`, `stepper.py` | Hardware I/O abstraction, coil phase patterns |
| `epaper.py`, `render.py` | Panel driver and predefined template |
| `networking.py`, `time_service.py` | STA/AP recovery, NTP and local time |
| `webserver.py` | HTTP/static assets/API |
| `application.py` | Shared validated mutation, persistence and state notifications |
| `mqtt_service.py` | MQTT transport, discovery, state and command routing |
| `update.py` | Staged, validated application update and recovery |

Names are suggestions. Avoid CPython-only libraries in firmware. Evaluate MicroPython native capabilities before choosing dependencies. Use cooperative scheduling (e.g. `asyncio` if suitable), bounded I/O and a single motion owner. The current `runtime.py` scaffold uses injected, non-blocking `poll()`/`start()`/`render()` adapters and does not assume `asyncio` is available. Do not use independent threads writing the same expander registers. See [processing-budget.md](processing-budget.md) for CPU, framebuffer and heap guidance.

The current library boundary is recorded in [micropython-libraries.md](micropython-libraries.md): use native `framebuf`, `machine`, and `network` primitives behind adapters, and wrap `umqtt.simple` without making the portable application depend on it. The final panel driver and time synchronization adapter remain hardware- and timezone-dependent.

## State and lifecycle

System readiness and vacation state are separate. On boot, load configuration, initialize hardware with coils off, attempt Wi-Fi and valid time; when ready, collectively home and render current target. If Wi-Fi or valid time is unavailable, enter recovery; do not advance the countdown. Stored credentials initiate station connection after restart; transient failures retry cooperatively, and repeated failed attempts expose the setup AP so credentials can be corrected. Once ready again, reconcile directly to the current target, never replay each missed day. Startup homing is mandatory; whether to perform it before time readiness is a commissioning/design question. Component faults are orthogonal to network readiness; E Ink and remaining mechanisms should continue when practical.

| Vacation state | Entry condition (valid time required) | Target |
|---|---|---|
| Unplanned | No configured vacation | blank, blank, blank |
| Scheduled | now < departure | padded three-digit calendar countdown |
| Active | departure <= now < end | configured static special-character IDs |
| Completed | now >= end | same presentation as unplanned |

End is local departure date plus duration calendar days at departure local time, converted consistently to an instant. For scheduled state, compute difference of local dates, plus one when current local time is earlier than departure local time. Example: one day before departure, 16:29 vs 16:30 → 002 vs 001. Do not use fixed 86400-second intervals across DST. The prototype supports `America/New_York` only; the platform time provider owns UTC synchronization and New York DST conversion. No default duration. Use current valid time for state; not a decrementing persistent counter.

## Data model (proposed, not a final API)

```json
{
  "schema_version": 1,
  "vacation": {
    "destination": "Rome",
    "subtitle": "Italy",
    "departure_date": "2027-06-18",
    "departure_time": "19:45",
    "duration_days": 7,
    "transportation": {"mode": "flight", "origin": "PHL", "destination": "FCO", "flight_number": "AA 718"},
    "artwork": {"kind": "builtin", "id": "colosseum"},
    "status_override": null,
    "active_characters": ["special_1", "special_2", "special_3"]
  },
  "device": {
    "hostname": "vacation-countdown",
    "timezone": "America/New_York",
    "animation": {"style": "staggered", "stagger_ms": 200}
  }
}
```

`vacation: null` means explicitly unplanned. Custom mode uses `heading` and `text` in transportation. None has only `mode`. Example date, icons, special-character IDs, timezone and stagger delay are illustrative; not actual vacation or confirmed calibration. Store separate calibration for each drum: an ordered 16 opaque character list (0–9, blank, special_1–5), optional user-facing labels for those IDs, measured steps/rev, a Hall home reference, and a measured `character_positions` table containing each flap's absolute step position relative to home. The order is configurable, but validation always requires every digit, blank, and five special-character slots. Keep homing and calibration distinct: homing finds the Hall reference; calibration records which character is visible at each position. Until the motors are available, use clearly named placeholder constants and fake hardware tests; do not invent measured values. The default motion implementation is staggered with a configurable 200 ms start delay. Persist credentials separately and never return them in public API/MQTT state. Store artwork as bounded local binary assets; do not put large blobs in routine state. Use staged/validated writes and a recoverable last valid configuration; verify filesystem rename semantics on target. Only save when changed; do not write per motor step.

## Motion strategy

Use Hall activation edge in forward direction. If active on entry, move until inactive, then seek active. Measure steps/rev by counting between successive activation edges in a maintenance action, potentially averaging if needed for non-integer geared ratio (not Hall threshold characterization). The current nominal estimate is 2,048 half-steps per drum revolution: 4,096 nominal half-steps at the 28BYJ-48 output shaft divided by the external 32:16 gear speed increase. Treat this as a starting default and replace it with the measured value. Keep character order per mechanism and record measured absolute positions relative to home. During calibration, the first recorded character may seed nominal positions at 1/16-revolution intervals; each position can then be fine-tuned independently. Normal target lookup uses the saved character position table, not a presumed regular spacing. Use a bounded reference search and fail safely. Do not report physical glyph verification; commanded position is inferred from open-loop steps and Hall reference. Check whether guaranteed full rotation plus homing requires extra travel; confirm desired mechanical sound and wear. Use monotonic scheduling to stagger starts, and maintain a shared output shadow for both expander ports; sample Hall state reliably at step cadence. Avoid blocking E Ink operations while timing-critical moves occur. Coils off at rest. Test simultaneous current draw before enabling concurrent motion.

During maintenance, the action temporarily owns hardware; regular desired target may update, and completion restores the latest automatic presentation. No persistent maintenance mode. All homing commands are collective; per-drum mapping/offsets and character tests are still independent. If a motion start or poll fails, treat the open-loop physical position as unknown, release hardware through the motion adapter's failure path, and requeue a collective home/reconcile request. The current prototype tracks this at the request level; per-drum last-successful positions and known/unknown flags remain a hardware-phase refinement. No automatic replay of old commands. Report faults, not false successful positions.

## E Ink and preview

Use the approved fixed layout and common display model. The prototype now has a device-side 1-bit framebuffer/rendering boundary with injected bitmap-font adapters for Barlow Condensed and IBM Plex Mono, plus built-in or bounded uploaded artwork. The browser preview should use the same display model and palette. A browser-only renderer cannot meet autonomous lifecycle updates. Measure text against the selected font, choose the largest fitting candidate size and use an ellipsis at the smallest size when necessary. Native 1 bpp: 26,928 bytes before driver buffers. Uploaded artwork is converted to a 203 × 128 PBM bitmap before storage; the browser and MicroPython renderer share that bounded format. Compare only visible display content for automatic refresh decisions, so mechanical countdown changes do not refresh E Ink. Defer grayscale. Verify panel refresh, dual-controller mapping and orientation physically. Do not refresh merely because a web page is visited. Use EPD busy timeout and basic fault reporting.

## Web and MQTT contracts (draft)

HTTP endpoints (proposed): `GET /api/state`, `GET /api/vacation`, `PUT /api/vacation` (atomic), `DELETE /api/vacation`, `GET/PUT /api/settings`, `GET/PUT /api/calibration`, `GET /api/preview`, `POST /api/artwork`, `POST /api/actions/<action>`, `POST /api/update` (conditional). HTTP and MQTT configuration commands must use the shared application coordinator so validation, persistence and state notifications cannot diverge. Do not expose Wi-Fi or broker passwords on reads; write-only configuration. Validate lengths, types, allowed IDs and content size; no arbitrary file paths. Return validation errors and job/status IDs for long actions. Web static assets packaged locally, not CDNs. Recovery AP serves network setup.

MQTT prefix `vacation-countdown/`; the prototype adapter currently implements the core topics below:

| Topic suffix | Direction | Semantics |
|---|---|---|
| `state` | publish | retained JSON snapshot from the authoritative controller |
| `availability` | publish | retained `online`/`offline` status |
| `command/vacation` | subscribe | atomic whole-vacation JSON update |
| `command/settings` | subscribe | validated settings JSON update |
| `command/action/<name>` | subscribe | supported action request |
| `result` | publish | command success or validation error |
| `command/<field>` | subscribe | validated edits; define how incomplete required fields are staged |
| `command/artwork` | subscribe | bounded PBM artwork transfer; richer HA artwork controls remain deferred |
| `event/<name>` | publish | non-retained lifecycle/animation/fault events |
| `result` | publish | command result, correlation ID if applicable |

Use stable HA unique IDs and discovery topics under `homeassistant/`; group under one device. The prototype exposes countdown, lifecycle state, destination and a refresh button. Add binary_sensor, text, select, number and date/time entities only after validating the current HA MQTT API and the device configuration UI. Required fields saved together through web and full JSON MQTT command; individual HA edits must not accidentally activate half-configured trips. Expose calibration/maintenance, artwork and app configuration programmatically, not secrets. Retained commands, reconnect behavior and duplicate delivery require explicit handling (avoid relying on a client feature before verifying it). Broker loss doesn't block operation. No log history or manual mode entities.

## OTA and security

Local network only, no app authentication by user decision. Anyone able to access the device may change configuration and potentially update code; don't port-forward it. OTA should be deliberately initiated, validate a manifest and sizes/hashes, stage updates, preserve data and have a known-good recovery route; hashes alone do not authenticate a malicious local uploader. Propose reviewed package allowlist/signature or other integrity strategy and discuss trust model before implementing. Do not promise full firmware OTA without confirming flash partition scheme and bootloader. USB is recovery. Never log secrets.

## Desktop simulation

Use fake clock, fake Hall sensors and stepper/drum positions, fake panel framebuffer, in-memory config and MQTT fake. Model Hall active window in simulation only; real hardware uses edge, not field calibration. Simulator UI can be served on desktop with the same display model. Test lifecycle boundaries, motion and faults without hardware. Desktop tests exercise the runtime's narrow adapter boundary; board-specific motor, Hall, expander, Wi-Fi, and time adapters remain intentionally absent.

## Deferred decisions and assumptions

Exact mechanical wiring, motor characteristics/current draw/step timing, installed mapping, and final device timezone/DST behavior remain unverified. The assembled 5.79-inch panel's black-and-white landscape display path is verified; prototype defaults are staggered motion, editable calibration constants, black-and-white rendering, bounded text validation, and Home Assistant integration through the same authoritative application state as the local interface.
