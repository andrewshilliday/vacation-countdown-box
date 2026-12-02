"""Small, board-independent resource calculations for the firmware budget."""

DISPLAY_WIDTH = 792
DISPLAY_HEIGHT = 272


def framebuffer_bytes(width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT):
    """Return bytes for a packed one-bit framebuffer, rounded per scanline."""
    bytes_per_row = (width + 7) // 8
    return bytes_per_row * height


def memory_snapshot():
    """Return optional MicroPython heap diagnostics without requiring ``gc``."""
    try:
        import gc
    except ImportError:  # pragma: no cover - defensive for unusual ports
        return {"free": None, "allocated": None}
    collect = getattr(gc, "collect", None)
    if collect is not None:
        collect()
    return {
        "free": gc.mem_free() if hasattr(gc, "mem_free") else None,
        "allocated": gc.mem_alloc() if hasattr(gc, "mem_alloc") else None,
    }
