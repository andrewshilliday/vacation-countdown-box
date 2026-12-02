# MicroPython processing and memory budget

The prototype workload is comfortably within the expected class of an
ESP32-S3. The countdown arithmetic, validation, MQTT messages and local web
configuration are small compared with the available CPU. The important risks
are blocking I/O and peak heap use, not the calendar calculations.

## Deliberate limits

- The device renderer should use packed 1-bit pixels. A native 792 × 272
  framebuffer is 26,928 bytes before panel-driver buffers.
- Barlow Condensed and IBM Plex Mono are preview/design fonts. The device must
  use bounded bitmap/font data compiled for the selected renderer; it should
  not parse TTF files at runtime.
- E Ink refreshes happen only when the visible display model changes. A web
  page visit must not trigger a refresh.
- Countdown evaluation can run once per fast service iteration, but the display
  and motors should only be scheduled when their inputs change. The prototype
  runtime uses a 5 ms cooperative loop so a motor adapter can meet an initial
  8 ms step interval without requiring threads. Wi-Fi and MQTT housekeeping is
  independently throttled to about 100 ms and must remain non-blocking. The
  motor adapter must schedule steps from elapsed time; it must not assume that
  one physical step occurs on every runtime iteration.
- E Ink rendering is scheduled before motion polling. A panel update may block,
  so it must never interrupt an already-active motor sequence. Rendering is
  also skipped when only the mechanical countdown changes.
- HTTP request bodies, JSON commands, artwork and log messages must be bounded.
  Do not build unbounded strings or retain request history.
- One motion owner controls the expander output shadow. Motor polling must be
  cooperative so Wi-Fi, MQTT and fault handling continue during movement.

## What must be measured on the board

Do not assume exact free RAM, flash layout or PSRAM until the CrowPanel
revision is confirmed. The runtime exposes optional `gc.mem_free()` and
`gc.mem_alloc()` diagnostics through `firmware.resource_budget`. Capture those
values after boot, after the web server starts, after MQTT connects and before
an E Ink refresh. Also measure the driver's additional framebuffers and the
largest rendered asset.

If memory becomes tight, the first reductions should be eliminating duplicate
framebuffers, streaming web responses, reducing retained JSON, and using
smaller bitmap fonts. CPU optimization is unlikely to be the first constraint.

## Pre-hardware conclusion

No processing limitation currently blocks the prototype. The proposed
cooperative runtime is intentionally small and keeps board-specific drivers
out of the portable core. Hardware bring-up still has to verify panel-driver
buffer requirements, motor timing while networking is active, and the actual
power/reset behavior.
