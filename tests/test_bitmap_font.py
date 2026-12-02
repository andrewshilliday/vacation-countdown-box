from pathlib import Path

from firmware.bitmap_font import BitmapFont


def test_generated_bitmap_font_has_expected_glyphs_and_metrics():
    path = Path(__file__).parents[1] / "assets" / "fonts" / "bitmap" / "barlow-bold-53.vfont"
    font = BitmapFont(str(path))
    assert font.size == 53
    assert font.measure("PARIS") > 100
    assert font.measure("PARIS") < 300
    assert font.measure("?") > 0
    assert ord("ö") in font.glyphs
