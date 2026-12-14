"""Bounded serial/device diagnostics with low-rate persistent logging."""

try:
    import utime as _time
except ImportError:  # pragma: no cover - desktop test fallback
    import time as _time

import os


LOG_PATH = "/runtime.log"
BOOT_COUNT_PATH = "/boot_count"
MAX_BYTES = 8192
MIN_PERSIST_INTERVAL_MS = 1000

_boot_count = None
_boot_started_ms = None
_last_write_ms = None


def _ticks_ms():
    ticks = getattr(_time, "ticks_ms", None)
    if ticks is not None:
        return ticks()
    return int(_time.monotonic() * 1000)


def _ticks_diff(current, previous):
    difference = getattr(_time, "ticks_diff", None)
    if difference is not None:
        return difference(current, previous)
    return current - previous


def _replace(source, target):
    if hasattr(os, "replace"):
        os.replace(source, target)
        return
    try:
        os.remove(target)
    except OSError:
        pass
    os.rename(source, target)


def start_boot():
    """Record one boot and return its diagnostic identity."""
    global _boot_count, _boot_started_ms, _last_write_ms
    try:
        with open(BOOT_COUNT_PATH, "r") as handle:
            previous = int(handle.read().strip() or "0")
    except (OSError, TypeError, ValueError):
        previous = 0
    _boot_count = previous + 1
    _boot_started_ms = _ticks_ms()
    _last_write_ms = None
    temporary = BOOT_COUNT_PATH + ".tmp"
    try:
        with open(temporary, "w") as handle:
            handle.write(str(_boot_count))
        _replace(temporary, BOOT_COUNT_PATH)
    except OSError:
        pass
    return status()


def status():
    """Return bounded runtime identity and uptime diagnostics."""
    uptime = None
    if _boot_started_ms is not None:
        uptime = max(0, _ticks_diff(_ticks_ms(), _boot_started_ms))
    return {"boot_count": _boot_count, "uptime_ms": uptime}


def _format_line(message):
    details = status()
    return "[boot=%s uptime_ms=%s] %s\n" % (
        details["boot_count"] if details["boot_count"] is not None else "?",
        details["uptime_ms"] if details["uptime_ms"] is not None else "?",
        str(message),
    )


def write(message):
    """Persist a bounded diagnostic line, throttled to reduce flash wear."""
    global _last_write_ms
    now = _ticks_ms()
    if _last_write_ms is not None and _ticks_diff(now, _last_write_ms) < MIN_PERSIST_INTERVAL_MS:
        return False
    line = _format_line(message)
    try:
        try:
            with open(LOG_PATH, "r") as handle:
                existing = handle.read()
        except OSError:
            existing = ""
        with open(LOG_PATH, "w") as handle:
            handle.write((existing + line)[-MAX_BYTES:])
        _last_write_ms = now
        return True
    except OSError:
        return False
