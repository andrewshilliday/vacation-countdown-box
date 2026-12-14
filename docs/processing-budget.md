# MicroPython processing and memory budget

The prototype workload is suitable for the ESP32-S3. The important constraints
are peak heap use and blocking I/O, not countdown arithmetic.

## Fixed budgets and scheduling

- A packed 792 × 272 one-bit framebuffer uses 26,928 bytes before driver
  buffers.
- Bitmap fonts are pre-generated; TTF files are not loaded on the device.
- E Ink refreshes occur only when visible content changes or a manual refresh
  is requested.
- The runtime loop sleeps at 1 ms while motion is active and 50 ms while idle.
  Motor stepping is scheduled from elapsed time with a 5 ms default step
  interval; it is not tied to one step per loop.
- Wi-Fi, HTTP and MQTT housekeeping is independently throttled to about
  100 ms; handlers must remain bounded so they do not materially delay motor
  polling.
- E Ink rendering occurs before starting a new automatic move and display
  changes are deferred while an active movement sequence is running.
- Request bodies, JSON commands, artwork and diagnostic messages are bounded.
- Persistent runtime diagnostics are capped at 8 KiB. Boot count is persisted
  once per boot; log writes are throttled to reduce flash wear during repeated
  faults. Heap values are exposed through the state diagnostics endpoint when
  the platform provides `gc.mem_free()` and `gc.mem_alloc()`.

## Board measurements

During hardware bring-up, record `gc.mem_free()` and `gc.mem_alloc()` after
boot, after the HTTP server starts, after MQTT connects and before an E Ink
refresh. Measure the panel driver's additional buffers and the largest
rendered asset.

If memory becomes tight, remove duplicate framebuffers, stream HTTP responses,
reduce retained JSON, reduce bitmap-font sizes, and avoid polling diagnostics
more often than needed before optimizing CPU work.

## Conclusion

No known memory limit blocks the prototype. Hardware testing must still verify
panel-driver buffers, motor timing while networking is active, heap headroom
after MQTT and E Ink initialization, and the actual power/reset behavior; long
HTTP responses remain a timing-sensitive area.
