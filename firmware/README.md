# Firmware

The portable application and the cooperative MicroPython runtime live here.
`crowpanel_epaper.py`, `bitmap_font.py` and `device_demo.py` are the verified
display-only hardware path. The demo intentionally does not initialize or
energize the mechanical display. Generate updated device font assets with
`tools/build_bitmap_fonts.py`; TTF files are never parsed on the ESP32.

The complete autonomous entry point still requires the motor, Hall sensor,
MCP23017 and Wi-Fi adapters to be integrated and verified. See
`docs/architecture.md`, `docs/hardware.md` and `docs/processing-budget.md`.
