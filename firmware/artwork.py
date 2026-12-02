"""Bounded 1-bit artwork format used by the E Ink renderer.

The browser converts an uploaded image to PBM before sending it. PBM is small,
simple to validate, and can be decoded on MicroPython without Pillow or other
desktop image libraries.
"""

ARTWORK_WIDTH = 203
ARTWORK_HEIGHT = 128
MAX_ARTWORK_BYTES = 32768

BUILTIN_ARTWORKS = (
    {"id": "tropical", "label": "Tropical beach"},
    {"id": "camping", "label": "Camping"},
    {"id": "roadtrip", "label": "Road trip"},
    {"id": "malmo", "label": "Malmö, Sweden"},
    {"id": "nyc", "label": "New York City"},
    {"id": "skiing", "label": "Skiing"},
    {"id": "hiking", "label": "Hiking"},
    {"id": "cruise", "label": "Cruise"},
    {"id": "bicycling", "label": "Bicycle touring"},
    {"id": "amusement", "label": "Amusement park"},
    {"id": "yosemite", "label": "Yosemite"},
    {"id": "yellowstone", "label": "Yellowstone"},
    {"id": "grand-canyon", "label": "Grand Canyon"},
    {"id": "acadia", "label": "Acadia"},
    {"id": "zion", "label": "Zion"},
    {"id": "paris", "label": "Paris"},
    {"id": "rome", "label": "Rome"},
    {"id": "london", "label": "London"},
    {"id": "tokyo", "label": "Tokyo"},
)
_BUILTIN_IDS = frozenset(item["id"] for item in BUILTIN_ARTWORKS)


class ArtworkError(ValueError):
    pass


class ArtworkStore:
    """Store one bounded uploaded image separately from routine configuration."""

    def __init__(self, path, builtin_dir=None):
        self.path = path
        self.builtin_dir = builtin_dir

    def save(self, data):
        descriptor = validate_pbm(data)
        temporary = self.path + ".tmp"
        with open(temporary, "wb") as handle:
            handle.write(bytes(data))
        try:
            import os
            if hasattr(os, "replace"):
                os.replace(temporary, self.path)
            else:
                try:
                    os.remove(self.path)
                except OSError:
                    pass
                os.rename(temporary, self.path)
        except OSError as error:
            raise ArtworkError("artwork could not be saved: " + str(error))
        return descriptor

    def load(self):
        return self._load_path(self.path)

    def load_for(self, artwork):
        if isinstance(artwork, dict) and artwork.get("kind") == "builtin":
            identifier = artwork.get("id")
            if self.builtin_dir is None or identifier not in _BUILTIN_IDS:
                return None
            return self._load_path(self.builtin_dir + "/" + identifier + ".pbm")
        return self.load()

    def _load_path(self, path):
        try:
            with open(path, "rb") as handle:
                data = handle.read()
        except OSError:
            return None
        validate_pbm(data)
        return data

    def descriptor(self):
        data = self.load()
        return validate_pbm(data) if data is not None else None


def _tokens(data, limit=3):
    """Read the ASCII PBM header while preserving the binary payload boundary."""
    tokens = []
    index = 0
    length = len(data)
    while index < length and len(tokens) < limit:
        while index < length and data[index] in b" \t\r\n":
            index += 1
        if index < length and data[index:index + 1] == b"#":
            end = data.find(b"\n", index)
            index = length if end < 0 else end + 1
            continue
        start = index
        while index < length and data[index] not in b" \t\r\n":
            index += 1
        if start == index:
            break
        tokens.append(data[start:index])
    return tokens, index


def _payload_offset(data, index):
    if data[index:index + 2] == b"\r\n":
        return index + 2
    if data[index:index + 1] in (b" ", b"\t", b"\r", b"\n"):
        return index + 1
    return index


def validate_pbm(data):
    """Validate an ASCII (P1) or binary (P4) PBM at the artwork dimensions."""
    if not isinstance(data, (bytes, bytearray)):
        raise ArtworkError("artwork must be bytes")
    data = bytes(data)
    if len(data) > MAX_ARTWORK_BYTES:
        raise ArtworkError("artwork is too large")
    header, payload_start = _tokens(data)
    payload_start = _payload_offset(data, payload_start)
    if len(header) < 3 or header[0] not in (b"P1", b"P4"):
        raise ArtworkError("artwork must be PBM P1 or P4")
    try:
        width = int(header[1])
        height = int(header[2])
    except ValueError:
        raise ArtworkError("artwork dimensions are invalid")
    if (width, height) != (ARTWORK_WIDTH, ARTWORK_HEIGHT):
        raise ArtworkError("artwork must be 203 by 128 pixels")
    if header[0] == b"P4":
        expected = ((width + 7) // 8) * height
        payload = data[payload_start:]
        if len(payload) != expected:
            raise ArtworkError("binary artwork payload has the wrong size")
    else:
        values = b"".join(data[payload_start:].split())
        if len(values) != width * height or any(value not in b"01" for value in values):
            raise ArtworkError("ASCII artwork must contain one bit per pixel")
    return {"kind": "uploaded", "format": "pbm", "width": width, "height": height}


def pbm_pixels(data):
    """Return rows of booleans where True is a black pixel."""
    validate_pbm(data)
    header, payload_start = _tokens(data)
    payload_start = _payload_offset(data, payload_start)
    width, height = ARTWORK_WIDTH, ARTWORK_HEIGHT
    rows = []
    if header[0] == b"P1":
        values = b"".join(data[payload_start:].split())
        for y in range(height):
            rows.append([value == 49 for value in values[y * width:(y + 1) * width]])
        return rows
    row_bytes = (width + 7) // 8
    payload = data[payload_start:]
    for y in range(height):
        row = []
        for byte in payload[y * row_bytes:(y + 1) * row_bytes]:
            row.extend(bool(byte & (1 << (7 - bit))) for bit in range(8))
        rows.append(row[:width])
    return rows


def pbm_to_svg(data):
    """Create a bounded SVG preview without requiring a desktop image library."""
    rows = pbm_pixels(data)
    paths = []
    for y, row in enumerate(rows):
        start = None
        for x in range(ARTWORK_WIDTH + 1):
            black = x < ARTWORK_WIDTH and row[x]
            if black and start is None:
                start = x
            elif not black and start is not None:
                paths.append("M%d %dh%dv1h-%dz" % (start, y, x - start, x - start))
                start = None
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="203" height="128" '
        'viewBox="0 0 203 128"><rect width="203" height="128" fill="white">'
        '</rect><path fill="black" d="%s"/></svg>' % "".join(paths)
    ).encode("utf-8")
