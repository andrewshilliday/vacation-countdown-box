"""Portable packed 1-bit framebuffer and E Ink refresh boundary."""

from firmware.artwork import pbm_pixels
from firmware.display import DISPLAY_HEIGHT, DISPLAY_WIDTH, visible_display_model

try:
    import framebuf as _framebuf
except ImportError:  # pragma: no cover - MicroPython supplies this module
    _framebuf = None


class FrameBuffer:
    def __init__(self, width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT):
        self.width = width
        self.height = height
        self.row_bytes = (width + 7) // 8
        self.data = bytearray(self.row_bytes * height)
        self._native = None
        if _framebuf is not None:
            self._native = _framebuf.FrameBuffer(
                self.data, width, height, _framebuf.MONO_HLSB
            )

    def clear(self, white=True):
        if self._native is not None:
            self._native.fill(0 if white else 1)
        else:
            self.data[:] = bytes([0 if white else 255]) * len(self.data)

    def pixel(self, x, y, black=True):
        if self._native is not None:
            self._native.pixel(x, y, 1 if black else 0)
            return
        if not (0 <= x < self.width and 0 <= y < self.height):
            return
        index = y * self.row_bytes + x // 8
        mask = 1 << (7 - (x % 8))
        if black:
            self.data[index] |= mask
        else:
            self.data[index] &= ~mask

    def rect(self, x, y, width, height, black=True):
        if self._native is not None:
            for row in range(y, y + height):
                self._native.hline(x, row, width, 1 if black else 0)
            return
        for row in range(y, y + height):
            for column in range(x, x + width):
                self.pixel(column, row, black)

    def line(self, x, y, width, black=True):
        if self._native is not None:
            self._native.hline(x, y, width, 1 if black else 0)
        else:
            self.rect(x, y, width, 1, black)

    def artwork(self, data, x, y):
        for row, pixels in enumerate(pbm_pixels(data)):
            for column, black in enumerate(pixels):
                self.pixel(x + column, y + row, black)


class EinkRenderer:
    """Render using injected bitmap fonts and a verified panel adapter.

    ``font.draw(framebuffer, text, x, baseline, black)`` is the only font
    contract. This keeps TTF parsing out of MicroPython and lets the eventual
    Barlow/Plex bitmap conversion be tested independently.
    """

    def __init__(self, panel, primary_font, data_font, artwork_store=None):
        self.panel = panel
        self.primary_font = primary_font
        self.data_font = data_font
        self.artwork_store = artwork_store
        self._last_model = None

    def _text(self, framebuffer, font, text, x, baseline, black=True, width=None, role=None):
        if text:
            text = str(text)
            if role is not None and isinstance(font, dict):
                font = font.get(role, font.get("default"))
            if width is not None and hasattr(font, "fit"):
                font, text = font.fit(text, width)
            font.draw(framebuffer, text, x, baseline, black)

    def force_refresh(self):
        """Invalidate the cached visible model for a diagnostic refresh."""
        self._last_model = None

    def render(self, model):
        visible_model = visible_display_model(model)
        if visible_model == self._last_model:
            return False
        framebuffer = FrameBuffer(model["width"], model["height"])
        framebuffer.clear()
        content = model["content"]
        framebuffer.rect(0, 0, model["width"], 44, True)
        self._text(framebuffer, self.primary_font, content["branding"], 66, 30, False, 504, "branding")
        self._text(framebuffer, self.data_font, content["status"], 570, 29, False, 202, "status")
        self._text(framebuffer, self.data_font, content["destination_label"], 20, 73, True, 531, "label")
        self._text(framebuffer, self.primary_font, content["destination"], 20, 139, True, 531, "destination")
        self._text(framebuffer, self.primary_font, content["subtitle"], 20, 170, True, 531, "subtitle")
        if content.get("artwork") and self.artwork_store:
            if hasattr(self.artwork_store, "load_for"):
                artwork_data = self.artwork_store.load_for(content["artwork"])
            else:
                artwork_data = self.artwork_store.load()
            if artwork_data:
                framebuffer.artwork(artwork_data, 570, 54)
        framebuffer.line(20, 191, 753, True)
        self._text(framebuffer, self.data_font, "DEPARTURE DATE", 20, 215, True, 257, "label")
        self._text(framebuffer, self.data_font, "TIME", 275, 215, True, 169, "label")
        self._text(framebuffer, self.data_font, content["date"], 20, 248, True, 257, "value")
        self._text(framebuffer, self.data_font, content["time"], 275, 248, True, 169, "value")
        transport = content.get("transportation") or {}
        if transport.get("mode") == "flight":
            self._text(framebuffer, self.data_font, "ROUTE", 450, 215, True, 180, "label")
            self._text(framebuffer, self.data_font, "FLIGHT", 646, 215, True, 127, "label")
            self._text(framebuffer, self.data_font, transport.get("route"), 450, 248, True, 180, "value")
            self._text(framebuffer, self.data_font, transport.get("flight_number"), 646, 248, True, 127, "value")
        elif transport.get("mode") == "custom":
            self._text(framebuffer, self.data_font, transport.get("heading"), 474, 215, True, 299, "label")
            self._text(framebuffer, self.data_font, transport.get("text"), 474, 248, True, 299, "value")
        else:
            self._text(framebuffer, self.data_font, "ROUTE", 474, 215, True, 299, "label")
        self.panel.update(bytes(framebuffer.data))
        self._last_model = visible_model
        return True
