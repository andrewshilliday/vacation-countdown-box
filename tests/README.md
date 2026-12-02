# Tests

Run the desktop suite with `python -m pytest -q`.

The tests cover portable configuration and countdown rules, atomic updates, motion planning and recovery behavior, artwork/font boundaries, display rendering, Wi-Fi, MQTT, and simulator-facing contracts. They use fakes and do not prove that the physical motors, Hall sensors, expander, or E Ink panel are wired correctly.
