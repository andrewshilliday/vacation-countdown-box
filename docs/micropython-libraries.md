# MicroPython library boundary

The firmware keeps application rules portable and isolates board-specific
MicroPython APIs behind small adapters.

## Runtime libraries

- `machine.Pin`, `machine.I2C` and `machine.SPI` provide GPIO, MCP23017 and
  CrowPanel panel access.
- `framebuf` provides the native packed one-bit framebuffer when available.
- `network.WLAN` provides station connection and the recovery access point.
- `ntptime` supplies network time synchronization; `firmware/ny_time.py`
  applies the supported `America/New_York` local-time rules.
- `umqtt.simple` is isolated behind `mqtt_transport.py`; the runtime polls it
  cooperatively.
- `utime`/`time` provide monotonic scheduling through the runtime adapter.

## Deliberate constraints

The ESP32 does not parse TTF files, use Pillow, OpenCV or LVGL, or download a
timezone database. Fonts are pre-generated bitmap assets and artwork is
bounded one-bit PBM. QR codes for Wi-Fi recovery are generated on the desktop
and copied as static PBM assets; the device does not need a QR library.

The poll-based runtime is intentionally used instead of threads or
`uasyncio`. Network servicing, HTTP parsing, MQTT servicing, motor stepping and
E Ink updates must remain bounded and owned by their respective adapters.
