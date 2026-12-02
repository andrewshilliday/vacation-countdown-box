# Vacation Countdown — agent instructions

## Source of truth
Read `docs/requirements.md`, `docs/architecture.md`, `docs/hardware.md`, `docs/display-design.md`, and `docs/development-plan.md` before implementation. Requirements are the agreed product baseline; architecture and unverified hardware details are proposals. Do not quietly resolve open decisions. If a later user decision changes requirements, update the documents and tests together.

## Engineering rules
- Target MicroPython on the CrowPanel ESP32-S3, not desktop CPython. Keep pure application logic portable and isolate hardware, network and platform-specific code. Use desktop simulation and pytest where appropriate.
- Keep this a simple single-vacation appliance; no queue, history, authentication, freeform layout editor, manual countdown suspension, factory reset, or configuration import/export.
- Mechanical display: three 16-position drums, forward-only movement, Hall activation edge reference, per-drum reference and signed offset. Home all three at startup and on every automatic target change; staggered by default. Do not assume sticker meanings or the actual installed order.
- Maintain the Classic Departures template and NEXT DEPARTURE branding; grayscale only after physical verification; black-and-white fallback mandatory.
- One authoritative application state and validation path for web and MQTT. No Home Assistant dependency for normal operation. Require connected Wi-Fi and valid time for normal countdown operation.
- Avoid blocking network servicing during long motor moves. Bound homing travel, release motor coils after movement, isolate failures, persist configuration safely, and use serial logs rather than a web log viewer.
- Do not invent pin assignments, panel waveforms, gear ratios, power limits, or hardware test results. Verify against the exact hardware before energizing. No production credentials or personal trip data in Git.
- No deployment, flash erase, firmware installation, reset of hardware or actuation without explicit user approval. Before a hardware operation, explain its scope and verify the target port and wiring. Do not automatically run destructive commands or upload OTA packages.
- Keep OTA local-network only, validate packages and preserve configuration. Do not execute arbitrary uploaded Python as an update mechanism without a reviewed design.
- Add tests alongside changes; run relevant desktop tests and clearly distinguish simulation from actual hardware verification. Keep changes small and document known limitations.

## First session
Review the documentation, identify conflicts and blockers, and propose Phase 1 scope. Do not start implementing until the user approves the review. The initial checkout is intentionally documentation-first, not working device firmware.
