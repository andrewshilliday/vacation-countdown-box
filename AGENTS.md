# Vacation Countdown — agent instructions

## Project context

This repository contains an implemented MicroPython prototype for the
CrowPanel ESP32-S3 vacation countdown appliance. It is no longer a
documentation-only checkout. The product baseline is in
[`docs/requirements.md`](docs/requirements.md); implementation boundaries are
in [`docs/architecture.md`](docs/architecture.md); wiring and electrical
constraints are in [`docs/hardware.md`](docs/hardware.md); display behavior is
in [`docs/display-design.md`](docs/display-design.md); and current build and
commissioning evidence is in [`docs/development-plan.md`](docs/development-plan.md)
and [`docs/commissioning-status.md`](docs/commissioning-status.md).

## Source of truth

Before implementation, read `docs/requirements.md`, `docs/architecture.md`,
`docs/hardware.md`, `docs/display-design.md`, and `docs/development-plan.md`.
Requirements define user-visible behavior. Architecture and hardware
documents describe the current implementation and documented wiring; verified
observations and unresolved commissioning items are recorded separately in
`docs/commissioning-status.md`. Do not quietly resolve open decisions. If a
user decision changes requirements, update the requirements, implementation,
and tests together.

## Engineering rules

- Target MicroPython on the CrowPanel ESP32-S3, not desktop CPython. Keep pure
  application logic portable and isolate hardware, network, and platform code.
  Use desktop simulation and pytest where appropriate.
- Keep this a simple single-vacation appliance: no queue, history,
  authentication, freeform layout editor, manual countdown suspension, factory
  reset, or configuration import/export.
- The mechanical display has three 12-position drums: `0`–`9`, `blank`, and
  `pictograph`. Use forward-only motion, Hall activation-edge references,
  per-drum calibration, signed offsets, bounded homing, and released coils at
  rest. Do not assume sticker meanings or installed character order.
- Startup homing and automatic pre-update homing follow the persisted settings
  and requirements. Do not bypass an unknown physical position. Staggered
  animation is the default.
- Maintain the Classic Departures template and `NEXT DEPARTURE` branding.
  Keep the display black-and-white until physical grayscale verification is an
  explicit product decision.
- Maintain one authoritative application state and validation path for web and
  MQTT. Home Assistant is optional for normal operation; valid Wi-Fi and time
  are required for normal countdown operation.
- Keep network servicing cooperative during motor moves. Bound hardware
  operations, isolate and report faults, persist safely, and use serial logs
  rather than a web log viewer.
- Do not invent pin assignments, panel waveforms, gear ratios, power limits,
  calibration values, or hardware test results. Treat documented wiring and
  observed commissioning evidence as separate claims.
- Keep production credentials, Wi-Fi credentials, OTA keys, MQTT credentials,
  and personal trip data out of Git. Use ignored local files for secrets.
- No deployment, firmware installation, reset, flash erase, or actuation without
  explicit user approval. Before hardware work, explain scope, verify the
  target port and wiring, and distinguish simulation from physical verification.
- Keep OTA local-network only. Validate signed packages, preserve device
  configuration, and do not execute arbitrary uploaded Python as an update
  mechanism.
- Add tests alongside code changes. Keep changes small and document known
  limitations in the appropriate status or plan document.

## Validation and deployment workflow

- Before device work, syntax-check any new Python or MicroPython diagnostic
  script, run the relevant desktop tests, and validate command arguments before
  connecting to hardware. Prefer temporary multi-line scripts over fragile
  shell or Python one-liners.
- Use read-only HTTP health checks where possible; avoid REPL commands that can
  interrupt the long-running device runtime during health verification.
- USB is the recovery and full firmware service path. The signed local-network
  application package is an additional prototype path and must not overwrite
  configuration, calibration, artwork, or credentials.
- After deployment, verify HTTP state, Wi-Fi/time readiness, MQTT status when
  configured, motion fault state, and serial diagnostics. Record physical
  results in `docs/commissioning-status.md`; do not infer them from desktop
  tests.

## Session expectations

At the start of a task, inspect the current documentation and working tree,
identify conflicts or blockers, and state the relevant scope. Do not silently
turn an unverified hardware proposal into a verified fact. Do not deploy or
actuate merely because a device is connected.
