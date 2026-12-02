"""Small MicroPython reader for generated ``.vfont`` bitmap files."""


MAGIC = b"VCF2"


def _signed(value):
    return value - 256 if value > 127 else value


class BitmapFont:
    def __init__(self, path):
        with open(path, "rb") as handle:
            data = handle.read()
        if data[:4] != MAGIC:
            raise ValueError("invalid bitmap font")
        self.size = data[4]
        self.line_height = data[5]
        count = data[6] | (data[7] << 8)
        self.glyphs = {}
        index = 8
        for _ in range(count):
            code = data[index] | (data[index + 1] << 8)
            width, height = data[index + 2:index + 4]
            x_offset = _signed(data[index + 4])
            y_offset = _signed(data[index + 5])
            advance = data[index + 6]
            index += 7
            row_bytes = (width + 7) // 8
            length = row_bytes * height
            self.glyphs[code] = (width, height, x_offset, y_offset, advance, data[index:index + length])
            index += length

    def measure(self, text):
        width = 0
        for character in str(text):
            glyph = self.glyphs.get(ord(character)) or self.glyphs.get(ord("?"))
            if glyph:
                width += glyph[4]
        return width

    def draw(self, target, text, x, baseline, black=True):
        cursor = x
        for character in str(text):
            glyph = self.glyphs.get(ord(character)) or self.glyphs.get(ord("?"))
            if glyph is None:
                continue
            width, height, x_offset, y_offset, advance, pixels = glyph
            row_bytes = (width + 7) // 8
            for row in range(height):
                for column in range(width):
                    if pixels[row * row_bytes + column // 8] & (1 << (7 - column % 8)):
                        target.pixel(cursor + x_offset + column, baseline + y_offset + row, black)
            cursor += advance


class FontFamily:
    def __init__(self, directory, prefix, sizes):
        self.directory = directory
        self.prefix = prefix
        self.sizes = tuple(sizes)
        self._cache = {}

    def at_size(self, size):
        if size not in self._cache:
            self._cache[size] = BitmapFont(self.directory + "/" + self.prefix + "-" + str(size) + ".vfont")
        return self._cache[size]

    def fit(self, text, width):
        for size in self.sizes:
            font = self.at_size(size)
            if font.measure(text) <= width:
                return font, text
        smallest = self.at_size(self.sizes[-1])
        for end in range(len(str(text)) - 1, 0, -1):
            candidate = str(text)[:end].rstrip() + "..."
            if smallest.measure(candidate) <= width:
                return smallest, candidate
        return smallest, "..."
