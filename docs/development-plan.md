# Development plan

## Phase 0 — review and feasibility (start here)

Codex reviews all documents, flags inconsistencies, confirms product scope and proposes implementation. Verify actual CrowPanel model/pin availability, MicroPython build, board recovery and E Ink driver paths; verify the wiring proposal. No deployment or actuator operation without approval. Exit: user agrees initial scope and unresolved hardware risks are recorded.

## Phase 1 — desktop core and prototype abstractions

Implement portable configuration validation and countdown/lifecycle rules; fake clock and motor/Hall adapters; test target mapping, wrap, forward-only homing, already-active sensor, bounded timeout and failure isolation, sequential animation and target reconciliation. Use editable placeholder calibration constants until the motors arrive. Implement the black-and-white display model with Barlow Condensed and IBM Plex Mono as the selected fonts, plus a transport-neutral MQTT/Home Assistant adapter with basic discovery and state/command routing. Test no-vacation, clear, leading zeros, departure exact boundary, duration exact boundary, leap dates, configured timezone behavior, missing required fields, 999-day horizon handling and unchanged targets. Exit: desktop tests pass and prototype assumptions are documented.

## Pre-hardware runtime checkpoint

The portable countdown core now has a cooperative MicroPython runtime scaffold,
an explicit non-deployable `main.py`, adapter-boundary tests and a documented
resource budget. This is still desktop-verified only: no CrowPanel pins,
panel driver, motor driver or flash procedure has been validated.

## Phase 2 — mechanical hardware bring-up

Verify MCP23017 I²C and safe power wiring. With approval, flash/test one mechanism, measure revolution and offsets. Extend to all three, verify repeatability and sound, stagger delay and concurrent power draw. Implement collective homing and commissioning operations. Exit: all 16 positions reachable reliably, restart and fault tests pass, no unbounded movement; record verified hardware data.

## Phase 3 — display renderer and panel driver

Develop fixed layout and deterministic preview, built-in/uploaded artwork, palette conversion, text fitting and diagnostic patterns. The portable packed framebuffer and E Ink refresh boundary are now scaffolded; conversion of the selected TTFs to device bitmap assets and the verified panel adapter remain. Test flight/custom/none and lifecycle examples. Bring up black/white first; grayscale is out of scope. Exit: native resolution, no clipping, approved appearance on physical display, no browser required for automatic changes.

## Phase 4 — networking, persistence and web

Implement Wi-Fi setup/recovery AP, NTP/timezone, configuration persistence, local web pages and validated API. The cooperative Wi-Fi service and simulator setup path are now scaffolded; the ESP32 WLAN/AP adapter remains board-build dependent. Keep UI responsive during motion. Test restart, interrupted writes, invalid time, loss/restoration of Wi-Fi, no cloud, save operation and lifecycle without active browser. Exit: usable standalone appliance.

## Phase 5 — Home Assistant expansion

The prototype already includes the transport-neutral adapter, basic discovery, availability, state publication and vacation/settings/action routing. After hardware bring-up, add broker configuration/reconnect behavior, richer events, full configuration and maintenance commands, artwork transfer and command results. Test retained/stale actions, broker interruption, atomic vacation update and web/MQTT consistency. Exit: one HA device with agreed controls; standalone operation unaffected by broker outage.

## Phase 6 — application OTA and integration

Review update security and recovery with user, stage validated application files preserving configuration; test interrupted upload/installation with USB recovery available. Evaluate full firmware OTA separately. Exercise integrated acceptance cases; test power-cycle homing, long-term operation, motor failures, E Ink failure and network setup. Exit: requirements traceability and verified results documented; no features beyond approved scope.

## Acceptance test checklist (initial)

| Scenario | Expected result |
|---|---|
| First boot, no credentials | Setup AP, no unreliable countdown |
| Valid Wi-Fi/time, no trip | Three blank characters, planning invitation in approved style |
| Trip 7 days away at departure time | 007, accurate date/time and artwork |
| Day tick | All three home and animate, including unchanged digits |
| E Ink-only edit | No motor motion if target unchanged |
| Departure instant | Static chosen special characters, BON VOYAGE-style status |
| During trip | No daily mechanical shuffle or refresh |
| Duration ends | Blanks and planning message |
| Power cycle | All three home, current target restored once valid time |
| Wi-Fi/time lost | Recovery, no unreliable countdown; reconcile after valid time |
| Broker lost | Local countdown proceeds if Wi-Fi/time valid |
| Hall already active | Leave active window, seek next activation |
| Missing Hall | Bounded failure, coils off and fault reported |
| Maintenance test | Restore latest automatic target after action |
| Custom transport | Combined route/flight region |
| None transport | Date/time use available bottom width |
| OTA, if supported | Config/artwork/calibration preserved; recoverable failure |

Record real hardware results separately from desktop simulation; none have been performed for this scaffold.
