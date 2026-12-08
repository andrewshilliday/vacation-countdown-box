# Firmware

This directory contains the portable application rules and the MicroPython boundaries for the CrowPanel ESP32-S3.

The device display path consists of `crowpanel_epaper.py`, `epaper.py`, `bitmap_font.py`, and the integrated `main.py` entry point. It targets the assembled 5.79-inch panel in black-and-white landscape mode. The commissioned `main.py` build enables automatic mechanical motion and uses persisted calibration and homing settings.

The integrated entry point constructs the CrowPanel display, MCP23017 bus, Wi-Fi recovery service, New York time provider, HTTP settings service and cooperative motion boundary. Automatic motion is enabled on the commissioned device and uses the persisted calibration. Generate device assets with `tools/build_bitmap_fonts.py`, `tools/build_builtin_artwork.py` and `tools/build_recovery_qr.py`; TTF files are not parsed on the ESP32.

The local HTTP service also provides a bounded diagnostics log download and an
HMAC-signed local-network application-package upload. Packages contain base64
file entries at safe relative paths and require a reboot; do not expose the
device outside the trusted local network.
