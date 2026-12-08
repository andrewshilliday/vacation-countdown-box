"""Bounded serial/device diagnostic log."""

LOG_PATH = "/runtime.log"
MAX_BYTES = 8192


def write(message):
    line = str(message) + "\n"
    try:
        try:
            with open(LOG_PATH, "r") as handle:
                existing = handle.read()
        except OSError:
            existing = ""
        with open(LOG_PATH, "w") as handle:
            handle.write((existing + line)[-MAX_BYTES:])
    except Exception:
        pass
