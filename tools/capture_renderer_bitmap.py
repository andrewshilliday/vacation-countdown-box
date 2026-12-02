"""Capture the shared device renderer output as a viewable PNG."""

from pathlib import Path
import sys

from PIL import Image

from firmware.bitmap_font import FontFamily
from firmware.display import compose_display
from firmware.epaper import EinkRenderer


class CapturePanel:
    def __init__(self):
        self.data = None

    def update(self, data):
        self.data = bytes(data)


def main(output):
    panel = CapturePanel()
    renderer = EinkRenderer(
        panel,
        {
            "branding": FontFamily("assets/fonts/bitmap", "barlow-bold", (23, 20, 17, 15, 14, 13, 12)),
            "destination": FontFamily("assets/fonts/bitmap", "barlow-bold", (72, 68, 64, 60, 56, 53, 48, 43, 40, 36, 32, 28, 24)),
            "subtitle": FontFamily("assets/fonts/bitmap", "barlow-regular", (26, 23, 20, 17, 15, 14, 13, 12)),
        },
        {
            "status": FontFamily("assets/fonts/bitmap", "plex-regular", (17, 14, 13, 12, 10)),
            "label": FontFamily("assets/fonts/bitmap", "plex-regular", (16, 15, 14, 13, 12, 10)),
            "value": FontFamily("assets/fonts/bitmap", "plex-bold", (26, 19, 18, 17, 16, 14, 13, 12, 11, 10)),
        },
    )
    renderer.render(
        compose_display(
            "scheduled",
            {
                "destination": "PARIS",
                "subtitle": "A WEEKEND IN FRANCE",
                "departure_date": "2026-12-05",
                "departure_time": "20:19",
                "transportation": {
                    "mode": "flight",
                    "origin": "JFK",
                    "destination": "CDG",
                    "flight_number": "AF 011",
                },
            },
            countdown=4,
        )
    )
    if panel.data is None:
        raise RuntimeError("renderer did not produce a frame")
    image = Image.new("L", (792, 272), 255)
    for y in range(272):
        for x in range(792):
            byte = panel.data[y * 99 + x // 8]
            image.putpixel((x, y), 0 if byte & (1 << (7 - x % 8)) else 255)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output)
    print(output)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/private/tmp/vacation-countdown-render.png")
