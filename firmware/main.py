"""MicroPython entry-point scaffold.

The exact CrowPanel adapters are intentionally not wired here yet.  Once the
board revision, pins, panel driver and motor wiring are verified, this module
will construct those adapters and call ``FirmwareRuntime.run_forever``.
"""

from firmware.runtime import FirmwareRuntime


def create_runtime():
    """Return the board runtime after platform adapters are implemented.

    Keeping this explicit prevents an accidental flash from energizing motors
    or guessing at unverified GPIO assignments.
    """
    raise RuntimeError("CrowPanel platform adapters are not wired yet")


def main():
    runtime = create_runtime()
    runtime.run_forever()


if __name__ == "__main__":
    main()
