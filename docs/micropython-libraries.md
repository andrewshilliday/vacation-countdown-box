# MicroPython library choices

The firmware keeps application rules portable and puts MicroPython-specific
dependencies behind small adapters. This is appropriate for the prototype:
the device uses the platform libraries where they reduce code and memory, but
the desktop simulator does not need to install them.

## Selected libraries

- `framebuf` is used when available for the native 1-bit framebuffer. The
  renderer keeps its existing wrapper so desktop tests and custom bitmap fonts
  continue to work. `MONO_HLSB` matches the PBM row-byte convention used by
  uploaded artwork.
- `machine.SPI`, `machine.Pin`, and (if needed by the final board driver)
  `machine.I2C` are the intended hardware primitives. Chip-select and other
  control pins remain explicit in the panel/expander adapters.
- `network.WLAN` is used by the existing Wi-Fi adapter. Credentials and
  recovery-AP behavior remain application policy rather than being spread
  through the web or MQTT layers.
- `umqtt.simple` is wrapped by `UmqttTransport`. The application calls the
  transport's small interface, and the runtime polls `check_msg()` so MQTT
  servicing stays cooperative. Reconnect and availability behavior remains in
  the application/runtime boundary rather than depending on a particular
  client implementation.

## Deferred or intentionally avoided

- `uasyncio` is not required yet. The current poll-based runtime is smaller and
  easier to exercise on the desktop; it can be introduced if real hardware
  timing or multiple network services make it worthwhile.
- `ntptime` is not wired in yet. The prototype will synchronize the RTC in UTC,
  then apply the explicitly supported `America/New_York` rules in the platform
  time adapter. A downloaded IANA timezone database is a future open-source
  enhancement, not a prototype dependency.
- Pillow, OpenCV, LVGL, and desktop E Ink libraries are not firmware
  dependencies. Artwork is converted to bounded 1-bit PBM before upload, and
  the final SSD1683 panel driver will be board-specific.

The exact CrowPanel board revision, pin mapping, dual-controller waveform and
orientation must still be verified before selecting or energizing a concrete
panel driver.
