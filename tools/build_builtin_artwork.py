"""Convert bundled artwork sources into 1-bit PBM assets."""

from pathlib import Path

from PIL import Image, ImageOps

from firmware.artwork import ARTWORK_HEIGHT, ARTWORK_WIDTH


TILES = (
    ("camping", "Camping", 0, 1),
    ("paris", "Paris", 0, 2),
    ("rome", "Rome", 1, 0),
    ("london", "London", 1, 1),
    ("tokyo", "Tokyo", 1, 2),
)

SINGLE_ARTWORKS = (
    ("tropical", "Tropical beach", "tropical-source.png"),
    ("roadtrip", "Road trip", "roadtrip-source.png"),
    ("malmo", "Malmö, Sweden", "malmo-source.png"),
    ("nyc", "New York City", "nyc-source.png"),
    ("skiing", "Skiing", "skiing-source.png"),
    ("hiking", "Hiking", "hiking-source.png"),
    ("cruise", "Cruise", "cruise-source.png"),
    ("bicycling", "Bicycle touring", "bicycling-source.png"),
    ("amusement", "Amusement park", "amusement-source.png"),
    ("yosemite", "Yosemite", "yosemite-source.png"),
    ("yellowstone", "Yellowstone", "yellowstone-source.png"),
    ("grand-canyon", "Grand Canyon", "grand-canyon-source.png"),
    ("acadia", "Acadia", "acadia-source.png"),
    ("zion", "Zion", "zion-source.png"),
)


def to_pbm(image, stretch=False, trim=False):
    image = image.convert("L")
    if trim:
        bounds = ImageOps.invert(image).getbbox()
        if bounds:
            image = image.crop(bounds)
    target = (ARTWORK_WIDTH - 8, ARTWORK_HEIGHT - 8)
    image = image.resize(target) if stretch else ImageOps.contain(image, target)
    canvas = Image.new("L", (ARTWORK_WIDTH, ARTWORK_HEIGHT), 255)
    canvas.paste(image, ((ARTWORK_WIDTH - image.width) // 2, (ARTWORK_HEIGHT - image.height) // 2))
    threshold = canvas.point(lambda value: 0 if value < 180 else 255, mode="1")
    row_bytes = (ARTWORK_WIDTH + 7) // 8
    payload = bytearray(row_bytes * ARTWORK_HEIGHT)
    for y in range(ARTWORK_HEIGHT):
        for x in range(ARTWORK_WIDTH):
            if threshold.getpixel((x, y)) == 0:
                payload[y * row_bytes + x // 8] |= 1 << (7 - x % 8)
    return b"P4\n203 128\n" + bytes(payload)


def build(source, output_dir):
    atlas = Image.open(source)
    tile_width = atlas.width // 3
    tile_height = atlas.height // 2
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for identifier, label, row, column in TILES:
        tile = atlas.crop((column * tile_width, row * tile_height, (column + 1) * tile_width, (row + 1) * tile_height))
        (output_dir / (identifier + ".pbm")).write_bytes(to_pbm(tile))
        manifest.append({"id": identifier, "label": label})
    for identifier, label, source_name in SINGLE_ARTWORKS:
        image = Image.open(source.parent / source_name)
        is_tropical = identifier == "tropical"
        (output_dir / (identifier + ".pbm")).write_bytes(
            to_pbm(image, stretch=is_tropical, trim=is_tropical)
        )
        manifest.append({"id": identifier, "label": label})
    (output_dir / "manifest.json").write_text(__import__("json").dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    build(root / "assets" / "artwork" / "source-atlas.png", root / "assets" / "artwork")
