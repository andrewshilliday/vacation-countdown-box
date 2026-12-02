# Software Design Description — initial proposal

This is a design starting point for Codex review, not a validated implementation. Requirements take precedence.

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
| `main.py` | Boot and service orchestration (future entry point) |
| `app.py` | Application state, command validation, reconciliation |
| `countdown.py` | Pure lifecycle and local-calendar countdown rules |
| `config.py`, `storage.py` | Schema, validation, versioned persistence |
| `splitflap.py` | Forward homing, target mapping, motion scheduling |
| `mcp23017.py`, `stepper.py` | Hardware I/O abstraction, coil phase patterns |
| `epaper.py`, `render.py` | Panel driver and predefined template |
| `networking.py`, `time_service.py` | STA/AP recovery, NTP and local time |
| `webserver.py` | HTTP/static assets/API |
| `mqtt_service.py` | MQTT transport, discovery, state and command routing |
| `update.py` | Staged, validated application update and recovery |

Names are suggestions. Avoid CPython-only libraries in firmware. Evaluate MicroPython native capabilities before choosing dependencies. Use cooperative scheduling (e.g. `asyncio` if suitable), bounded I/O and a single motion owner. Do not use independent threads writing the same expander registers.

## State and lifecycle

System readiness and vacation state are separate. On boot, load configuration, initialize hardware with coils off, attempt Wi-Fi and valid time; when ready, collectively home and render current target. If Wi-Fi or valid time is unavailable, enter recovery; do not advance the countdown. Reconnect/retry automatically. Once ready again, reconcile directly to the current target, never replay each missed day. Startup homing is mandatory; whether to perform it before time readiness is a commissioning/design question. Component faults are orthogonal to network readiness; E Ink and remaining mechanisms should continue when practical.

| Vacation state | Entry condition (valid time required) | Target |
|---|---|---|
| Unplanned | No configured vacation | blank, blank, blank |
| Scheduled | now < departure | padded three-digit calendar countdown |
| Active | departure <= now < end | configured static special-character IDs |
| Completed | now >= end | same presentation as unplanned |

End is local departure date plus duration calendar days at departure local time, converted consistently to an instant. For scheduled state, compute difference of local dates, plus one when current local time is earlier than departure local time. Example: one day before departure, 16:29 vs 16:30 → 002 vs 001. Do not use fixed 86400-second intervals across DST. Propose a supported timezone list or compact transition rules, not a fixed UTC offset; confirm MicroPython-compatible approach and resolve ambiguous/nonexistent local times (suggest reject ambiguous departure input or define policy explicitly). No default duration. Use current valid time for state; not a decrementing persistent counter.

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

`vacation: null` means explicitly unplanned. Custom mode uses `heading` and `text` in transportation. None has only `mode`. Example date, icons, special-character IDs, timezone and stagger delay are illustrative; not actual vacation or confirmed calibration. Store separate calibration for each drum: ordered 16 opaque character IDs (0–9, blank, special_1–5), reference ID, signed step offset, measured steps/rev, speed parameters. Persist credentials separately and never return them in public API/MQTT state. Store artwork as bounded local binary assets; do not put large blobs in routine state. Use staged/validated writes and a recoverable last valid configuration; verify filesystem rename semantics on target. Only save when changed; do not write per motor step.

## Motion strategy

Use Hall activation edge in forward direction. If active on entry, move until inactive, then seek active. Measure steps/rev by counting between successive activation edges in a maintenance action, potentially averaging if needed for non-integer geared ratio (not Hall threshold characterization). Keep signed alignment offset and character order per mechanism. Calculate absolute target step position from reference + signed offset + index × measured steps/rev / 16, rounding only target position and normalizing forward modulo revolution. Use a bounded reference search and fail safely. Do not report physical glyph verification; commanded position is inferred from open-loop steps and Hall reference. Check whether guaranteed full rotation plus homing requires extra travel; confirm desired mechanical sound and wear. Use monotonic scheduling to stagger starts, and maintain a shared output shadow for both expander ports; sample Hall state reliably at step cadence. Avoid blocking E Ink operations while timing-critical moves occur. Coils off at rest. Test simultaneous current draw before enabling concurrent motion.

During maintenance, the action temporarily owns hardware; regular desired target may update, and completion restores the latest automatic presentation. No persistent maintenance mode. All homing commands are collective; per-drum mapping/offsets and character tests are still independent. No automatic replay of old commands. Report faults, not false successful positions.

## E Ink and preview

Use the approved fixed layout and common display model. Prefer device-side rendering of final pixels with bundled bitmap fonts and icon assets, or a hybrid where the browser preprocesses uploaded artwork and the device renders all dynamic text/status. A browser-only renderer cannot meet autonomous lifecycle updates. Evaluate MicroPython framebuffer operations and RAM on real board, supported fonts, text fit, and exact palette mapping. Serve final raster preview or a shared deterministic renderer for preview fidelity. Native 1 bpp: 26,928 bytes; 2 bpp: 53,856 bytes (before any driver buffers/planes). Verify panel refresh, dual controller mapping and grayscale waveforms physically. Do not refresh merely because a web page is visited. Use EPD busy timeout and basic fault reporting.

## Web and MQTT contracts (draft)

HTTP endpoints (proposed): `GET /api/state`, `GET /api/vacation`, `PUT /api/vacation` (atomic), `DELETE /api/vacation`, `GET/PUT /api/settings`, `GET/PUT /api/calibration`, `GET /api/preview`, `POST /api/artwork`, `POST /api/actions/<action>`, `POST /api/update` (conditional). Do not expose Wi-Fi or broker passwords on reads; write-only configuration. Validate lengths, types, allowed IDs and content size; no arbitrary file paths. Return validation errors and job/status IDs for long actions. Web static assets packaged locally, not CDNs. Recovery AP serves network setup.

MQTT prefix `vacation-countdown/`; proposed topics:

| Topic suffix | Direction | Semantics |
|---|---|---|
| `availability` | publish | retained online/offline, LWT |
| `state` | publish | retained authoritative application snapshot |
| `state/<field>` | publish | field values for HA discovery as needed |
| `command/vacation` | subscribe | whole vacation JSON, atomic |
| `command/<field>` | subscribe | validated edits; define how incomplete required fields are staged |
| `command/action/<name>` | subscribe | non-retained action request; reject/avoid stale replay |
| `command/artwork` | subscribe | bounded programmatic artwork transfer; contract TBD |
| `event/<name>` | publish | non-retained lifecycle/animation/fault events |
| `result` | publish | command result, correlation ID if applicable |

Use stable HA unique IDs and discovery topics under `homeassistant/`; group under one device. Discover appropriate sensor, binary_sensor, text, select, number, button and date/time entities where supported by the current HA MQTT API. Validate capability details before implementation. Required fields saved together through web and full JSON MQTT command; individual HA edits must not accidentally activate half-configured trips. Expose calibration/maintenance, artwork and app configuration programmatically, not secrets. Retained commands, reconnect behavior and duplicate delivery require explicit handling (avoid relying on a client feature before verifying it). Broker loss doesn't block operation. No log history or manual mode entities.

## OTA and security

Local network only, no app authentication by user decision. Anyone able to access the device may change configuration and potentially update code; don't port-forward it. OTA should be deliberately initiated, validate a manifest and sizes/hashes, stage updates, preserve data and have a known-good recovery route; hashes alone do not authenticate a malicious local uploader. Propose reviewed package allowlist/signature or other integrity strategy and discuss trust model before implementing. Do not promise full firmware OTA without confirming flash partition scheme and bootloader. USB is recovery. Never log secrets.

## Desktop simulation

Use fake clock, fake Hall sensors and stepper/drum positions, fake panel framebuffer, in-memory config and MQTT fake. Model Hall active window in simulation only; real hardware uses edge, not field calibration. Simulator UI can be served on desktop with same display model. Test lifecycle boundaries, motion and faults without hardware. No simulation implementation included in this starter; first build pure tests and narrow adapters.

## Open decisions to review first

Exact board revision/pins, MicroPython boot and EPD driver feasibility; actual gear ratio/current draw/step timing; mapping and full rotation policy; timezone/DST policy and >999-day validation; active symbol defaults and exact no-trip copy; recovery presentation; MQTT individual edit staging; OTA trust and package strategy. See hardware and requirements. No hardware results have been claimed.
