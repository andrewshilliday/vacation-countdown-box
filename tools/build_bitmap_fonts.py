"""Convert the approved TTF fonts into bounded MicroPython bitmap assets.

The generated binary format is intentionally simple: one file contains one
font size and the printable ASCII glyphs. The device never parses TTF files.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


MAGIC = b"VCF2"
# Keep the normal ASCII set, then add the accented Latin characters most likely
# to appear in destinations and subtitles. This avoids silently drawing '?' for
# names such as Malmö while keeping the bitmap files small.
CHARACTERS = tuple(range(32, 127)) + tuple(ord(character) for character in (
    "àáâäãåæçèéêëìíîïñòóôöõøùúûüýÿ"
    "ÀÁÂÄÃÅÆÇÈÉÊËÌÍÎÏÑÒÓÔÖÕØÙÚÛÜÝ"
)) + (0x00B7, 0x2013, 0x2014, 0x2026)


def signed_byte(value):
    if not -128 <= value <= 127:
        raise ValueError("font offset is outside the bitmap format")
    return value & 0xFF


def glyph_record(font, code):
    character = chr(code)
    left, top, right, bottom = font.getbbox(character, anchor="ls")
    width = max(0, right - left)
    height = max(0, bottom - top)
    advance = round(font.getlength(character))
    if advance > 255:
        raise ValueError("font advance is outside the bitmap format")
    row_bytes = (width + 7) // 8
    pixels = bytearray(row_bytes * height)
    if width and height:
        image = Image.new("1", (width, height), 0)
        draw = ImageDraw.Draw(image)
        draw.text((-left, -top), character, font=font, fill=1, anchor="ls")
        for y in range(height):
            for x in range(width):
                if image.getpixel((x, y)):
                    pixels[y * row_bytes + x // 8] |= 1 << (7 - x % 8)
    return code.to_bytes(2, "little") + bytes((width, height, signed_byte(left), signed_byte(top), advance)) + bytes(pixels)


def build_font(source, size, output):
    font = ImageFont.truetype(str(source), size)
    records = [glyph_record(font, code) for code in CHARACTERS]
    line_height = font.getbbox("Ag", anchor="ls")[3] - font.getbbox("Ag", anchor="ls")[1]
    if line_height > 255:
        raise ValueError("font line height is outside the bitmap format")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(MAGIC + bytes((size, line_height)) + len(records).to_bytes(2, "little") + b"".join(records))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root
    specs = {
        "barlow-bold": ("BarlowCondensed-Bold.ttf", (72, 68, 64, 60, 56, 53, 48, 43, 40, 36, 32, 28, 26, 24, 23, 20, 17, 15, 14, 13, 12)),
        "barlow-regular": ("BarlowCondensed-Regular.ttf", (26, 23, 20, 17, 15, 14, 13, 12)),
        "plex-bold": ("IBMPlexMono-Bold.ttf", (26, 19, 18, 17, 16, 14, 13, 12, 11, 10)),
        "plex-regular": ("IBMPlexMono-Regular.ttf", (17, 16, 15, 14, 13, 12, 10)),
    }
    for family, (filename, sizes) in specs.items():
        source = root / "assets" / "fonts" / filename
        for size in sizes:
            build_font(source, size, root / "assets" / "fonts" / "bitmap" / f"{family}-{size}.vfont")


if __name__ == "__main__":
    main()
