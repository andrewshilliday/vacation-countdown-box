# Firmware

This directory contains the portable application rules and the MicroPython boundaries for the CrowPanel ESP32-S3.

The current display-only path consists of `crowpanel_epaper.py`, `bitmap_font.py`, and `device_demo.py`. It has been exercised against the assembled 5.79-inch panel in black-and-white landscape mode. The demo does not initialize or energize the mechanical display.

The integrated entry point now constructs the verified CrowPanel display, MCP23017 bus, Wi-Fi recovery service, New York time provider, and cooperative motion boundary. Automatic motion remains disabled until the device-side calibration workflow has verified all three drums. Generate device assets with `tools/build_bitmap_fonts.py` and `tools/build_builtin_artwork.py`; TTF files are not parsed on the ESP32.
