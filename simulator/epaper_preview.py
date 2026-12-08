"""Desktop PNG adapter for the authoritative E Ink renderer."""

from io import BytesIO

from PIL import Image

from firmware.bitmap_font import FontFamily
from firmware.epaper import EinkRenderer


class _CapturePanel:
    def __init__(self):
        self.data = None

    def update(self, data):
        self.data = bytes(data)


def _renderer(panel, artwork_store=None):
    return EinkRenderer(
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
        artwork_store=artwork_store,
        recovery_dir="assets/recovery",
    )


def render_png(model, artwork_store=None):
    """Render a display model to the same pixels sent to the E Ink adapter."""
    panel = _CapturePanel()
    _renderer(panel, artwork_store).render(model)
    if panel.data is None:
        raise RuntimeError("renderer did not produce a frame")

    image = Image.new("L", (model["width"], model["height"]), 255)
    row_bytes = (model["width"] + 7) // 8
    for y in range(model["height"]):
        for x in range(model["width"]):
            byte = panel.data[y * row_bytes + x // 8]
            image.putpixel((x, y), 0 if byte & (1 << (7 - x % 8)) else 255)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
