"""Portable packed 1-bit framebuffer and E Ink refresh boundary."""

from firmware.artwork import pbm_pixels
from firmware.display import DISPLAY_HEIGHT, DISPLAY_WIDTH, visible_display_model

try:
    import ubinascii as _binascii
except ImportError:  # pragma: no cover
    import binascii as _binascii
import struct as _struct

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

    def pbm(self, data, x, y):
        """Draw a small generic P1/P4 PBM without desktop image libraries."""
        header, offset = _pbm_header(data)
        width, height = int(header[1]), int(header[2])
        if header[0] == b"P1":
            values = b"".join(data[offset:].split())
            for row in range(height):
                for column in range(width):
                    self.pixel(x + column, y + row, values[row * width + column] == 49)
            return
        row_bytes = (width + 7) // 8
        payload = data[offset:]
        for row in range(height):
            for column in range(width):
                byte = payload[row * row_bytes + column // 8]
                self.pixel(x + column, y + row, bool(byte & (1 << (7 - column % 8))))


def _pbm_header(data):
    tokens = []
    index = 0
    while index < len(data) and len(tokens) < 3:
        while index < len(data) and data[index] in b" \t\r\n":
            index += 1
        if index < len(data) and data[index:index + 1] == b"#":
            end = data.find(b"\n", index)
            index = len(data) if end < 0 else end + 1
            continue
        start = index
        while index < len(data) and data[index] not in b" \t\r\n":
            index += 1
        tokens.append(data[start:index])
    if len(tokens) != 3 or tokens[0] not in (b"P1", b"P4"):
        raise ValueError("invalid recovery PBM")
    if index < len(data) and data[index:index + 2] == b"\r\n":
        index += 2
    elif index < len(data) and data[index] in b" \t\r\n":
        index += 1
    return tokens, index


class EinkRenderer:
    """Render using injected bitmap fonts and a verified panel adapter.

    ``font.draw(framebuffer, text, x, baseline, black)`` is the only font
    contract. This keeps TTF parsing out of MicroPython and lets the eventual
    Barlow/Plex bitmap conversion be tested independently.
    """

    def __init__(self, panel, primary_font, data_font, artwork_store=None, recovery_dir=None):
        self.panel = panel
        self.primary_font = primary_font
        self.data_font = data_font
        self.artwork_store = artwork_store
        self.recovery_dir = recovery_dir
        self._last_model = None
        self._last_frame = None

    def pbm(self):
        """Return the last rendered framebuffer as a P4 PBM bitmap."""
        if self._last_frame is None:
            return None
        row_bytes = (DISPLAY_WIDTH + 7) // 8
        output = bytearray()
        for offset in range(0, len(self._last_frame), row_bytes):
            for value in self._last_frame[offset:offset + row_bytes]:
                output.append(value)
        return b"P4\n%d %d\n" % (DISPLAY_WIDTH, DISPLAY_HEIGHT) + bytes(output)

    def png(self):
        """Return the last rendered one-bit framebuffer as a PNG."""
        if self._last_frame is None:
            return None
        row_bytes = (DISPLAY_WIDTH + 7) // 8
        raw = bytearray()
        for offset in range(0, len(self._last_frame), row_bytes):
            raw.append(0)
            for value in self._last_frame[offset:offset + row_bytes]:
                # Framebuffer 1-bits represent black; PNG grayscale 1-bits
                # represent white, so invert polarity without reversing order.
                raw.append(value ^ 0xFF)
        compressed = bytearray(b"\x78\x01")
        remaining = bytes(raw)
        while remaining:
            block = remaining[:65535]
            remaining = remaining[len(block):]
            final = 1 if not remaining else 0
            compressed.append(final)
            compressed.extend(_struct.pack("<HH", len(block), 0xFFFF - len(block)))
            compressed.extend(block)
        adler_a = 1
        adler_b = 0
        for value in raw:
            adler_a = (adler_a + value) % 65521
            adler_b = (adler_b + adler_a) % 65521
        compressed.extend(_struct.pack(">I", (adler_b << 16) | adler_a))

        def chunk(kind, data):
            checksum = _binascii.crc32(kind + data) & 0xFFFFFFFF
            return _struct.pack(">I", len(data)) + kind + data + _struct.pack(">I", checksum)

        header = _struct.pack(">IIBBBBB", DISPLAY_WIDTH, DISPLAY_HEIGHT, 1, 0, 0, 0, 0)
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", bytes(compressed)) + chunk(b"IEND", b"")

    def _text(self, framebuffer, font, text, x, baseline, black=True, width=None, role=None):
        if text:
            text = str(text)
            if role is not None and isinstance(font, dict):
                font = font.get(role, font.get("default"))
            if width is not None and hasattr(font, "fit"):
                font, text = font.fit(text, width)
            font.draw(framebuffer, text, x, baseline, black)

    def _centered_text(self, framebuffer, font, text, x, baseline, width, black=True, role=None):
        if not text:
            return
        if role is not None and isinstance(font, dict):
            font = font.get(role, font.get("default"))
        if hasattr(font, "fit"):
            font, text = font.fit(str(text), width)
        text_width = font.measure(text) if hasattr(font, "measure") else 0
        font.draw(framebuffer, text, x + max(0, (width - text_width) // 2), baseline, black)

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
        if model.get("state") == "wifi_setup":
            return self._render_recovery(framebuffer, model, content)
        if model.get("state") in ("unplanned", "completed"):
            return self._render_trip_prompt(framebuffer, model, content)
        framebuffer.rect(0, 0, model["width"], 44, True)
        self._text(framebuffer, self.primary_font, content["branding"], 66, 30, False, 504, "branding")
        self._text(framebuffer, self.data_font, content.get("device_ip") or content["status"], 570, 29, False, 202, "status")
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
        self._last_frame = bytes(framebuffer.data)
        self._last_model = visible_model
        return True

    def _render_trip_prompt(self, framebuffer, model, content):
        # Center the static invitation artwork in the gap to the right of the
        # headline and below the header, rather than using the scheduled-trip
        # artwork slot in the upper-right corner.
        artwork_x = 535
        artwork_y = 94
        framebuffer.rect(0, 0, model["width"], 44, True)
        self._text(framebuffer, self.primary_font, content["branding"], 66, 30, False, 504, "branding")
        self._text(framebuffer, self.data_font, "TIME TO PLAN", 570, 29, False, 202, "status")
        self._text(framebuffer, self.primary_font, "READY FOR YOUR", 24, 115, True, 500, "destination")
        self._text(framebuffer, self.primary_font, "NEXT ADVENTURE", 24, 175, True, 500, "destination")
        self._text(framebuffer, self.data_font, "PLAN YOUR NEXT TRIP AT", 24, 210, True, 450, "label")
        self._text(framebuffer, self.data_font, content["setup_url"], 24, 242, True, 500, "value")
        artwork = content.get("artwork")
        qr_data = self._load_recovery("plan.pbm") if content.get("trip_prompt_mode") == "qr" else None
        artwork_data = self.artwork_store.load_for(artwork) if artwork and self.artwork_store and not qr_data else None
        if qr_data:
            # The bundled version-3 QR is 111x111 and fits the 203x128 prompt region.
            framebuffer.pbm(qr_data, artwork_x + 46, artwork_y + 8)
        elif artwork_data:
            framebuffer.artwork(artwork_data, artwork_x, artwork_y)
        else:
            framebuffer.rect(artwork_x + 40, artwork_y + 51, 120, 78, True)
            framebuffer.rect(artwork_x + 65, artwork_y + 37, 70, 14, True)
            framebuffer.rect(artwork_x + 55, artwork_y + 65, 90, 6, False)
            framebuffer.line(artwork_x + 60, artwork_y + 129, 16, True)
            framebuffer.line(artwork_x + 140, artwork_y + 129, 16, True)
        self.panel.update(bytes(framebuffer.data))
        self._last_frame = bytes(framebuffer.data)
        self._last_model = visible_display_model(model)
        return True

    def _load_recovery(self, name):
        if not self.recovery_dir or not name:
            return None
        try:
            with open(self.recovery_dir + "/" + name, "rb") as handle:
                return handle.read()
        except OSError:
            return None

    def _render_recovery(self, framebuffer, model, content):
        recovery = content["recovery"]
        framebuffer.rect(0, 0, model["width"], 44, True)
        self._text(framebuffer, self.primary_font, content["branding"], 66, 30, False, 504, "branding")
        self._text(framebuffer, self.data_font, content["status"], 570, 29, False, 202, "status")
        if recovery["ap_enabled"]:
            self._text(framebuffer, self.data_font, "CONNECT TO WI-FI", 24, 78, True, 390, "label")
            self._text(framebuffer, self.primary_font, recovery["ssid"], 24, 116, True, 390, "subtitle")
            self._text(framebuffer, self.data_font, "OPEN SETTINGS", 24, 153, True, 390, "label")
            self._text(framebuffer, self.data_font, recovery["url"], 24, 184, True, 390, "value")
            self._text(framebuffer, self.data_font, "Use the QR codes or enter the address above.", 24, 216, True, 390, "value")
            wifi = self._load_recovery(recovery["wifi_qr"])
            url = self._load_recovery(recovery["url_qr"])
            if wifi:
                framebuffer.pbm(wifi, 460, 55)
            if url:
                framebuffer.pbm(url, 620, 55)
            self._centered_text(framebuffer, self.data_font, "WI-FI", 460, 215, 148, True, "label")
            self._centered_text(framebuffer, self.data_font, "SETTINGS", 620, 215, 148, True, "label")
        else:
            if recovery.get("startup_ip"):
                self._text(framebuffer, self.data_font, "DEVICE IP", 24, 104, True, 390, "label")
                self._text(framebuffer, self.data_font, recovery["startup_ip"], 24, 145, True, 390, "value")
            else:
                self._text(framebuffer, self.data_font, recovery["message"], 24, 104, True, 390, "label")
                self._text(framebuffer, self.data_font, recovery["detail"], 24, 145, True, 390, "value")
        self.panel.update(bytes(framebuffer.data))
        self._last_frame = bytes(framebuffer.data)
        self._last_model = visible_display_model(model)
        return True
