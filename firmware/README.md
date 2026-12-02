# Firmware

This directory contains the portable application rules and the MicroPython boundaries for the CrowPanel ESP32-S3.

The current display-only path consists of `crowpanel_epaper.py`, `bitmap_font.py`, and `device_demo.py`. It has been exercised against the assembled 5.79-inch panel in black-and-white landscape mode. The demo does not initialize or energize the mechanical display.

The autonomous entry point remains intentionally incomplete until the motor, Hall sensor, MCP23017, Wi-Fi, and time adapters are integrated and verified. Generate device assets with `tools/build_bitmap_fonts.py` and `tools/build_builtin_artwork.py`; TTF files are not parsed on the ESP32.
