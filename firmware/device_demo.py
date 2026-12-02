"""First CrowPanel-only hardware demo.

This file is deliberately self-contained so it can be copied to the board
alongside ``crowpanel_epaper.py`` and ``bitmap_font.py`` without requiring
desktop-only modules. It exercises the verified E Ink path and leaves the
mechanical display alone.

The bitmap assets are generated from the approved Barlow Condensed and IBM
Plex Mono TTF files by ``tools/build_bitmap_fonts.py``.
"""

from crowpanel_epaper import CrowPanelEpaper
from bitmap_font import BitmapFont


def render_demo(panel):
    """Render a representative planned vacation on the panel."""
    # Use the portable renderer convention here: set bits are black. The
    # CrowPanel adapter converts that representation to its verified
    # 1=white/0=black panel RAM convention at update time.
    panel.fill(0)

    branding = BitmapFont("/bitmap/barlow-bold-23.vfont")
    destination = BitmapFont("/bitmap/barlow-bold-53.vfont")
    subtitle = BitmapFont("/bitmap/barlow-regular-20.vfont")
    data = BitmapFont("/bitmap/plex-bold-26.vfont")
    label = BitmapFont("/bitmap/plex-regular-13.vfont")
    status = BitmapFont("/bitmap/plex-regular-17.vfont")

    # Header: white text on black.
    panel.fill_rect(0, 0, 792, 44, 1)
    branding.draw(panel, "NEXT DEPARTURE", 66, 30, False)
    status.draw(panel, "ON SCHEDULE", 610, 30, False)

    # Main destination and supporting information.
    label.draw(panel, "DESTINATION", 20, 73, True)
    destination.draw(panel, "PARIS", 16, 139, True)
    subtitle.draw(panel, "A WEEKEND IN FRANCE", 20, 170, True)

    # Artwork placeholder region: a simple suitcase silhouette, not a claim
    # that user artwork has been uploaded yet.
    panel.rect(590, 76, 120, 70, 1)
    panel.rect(620, 62, 60, 18, 1)
    panel.fill_rect(610, 96, 80, 24, 0)

    panel.hline(20, 191, 753, 1)
    label.draw(panel, "DEPARTURE DATE", 20, 215, True)
    label.draw(panel, "LOCAL TIME", 291, 215, True)
    label.draw(panel, "ROUTE", 474, 215, True)
    label.draw(panel, "FLIGHT", 646, 215, True)
    data.draw(panel, "05 DEC 2026", 20, 248, True)
    data.draw(panel, "20:19", 291, 248, True)
    data.draw(panel, "JFK - CDG", 474, 248, True)
    data.draw(panel, "AF 011", 646, 248, True)
    panel.force_full_refresh()


def main():
    panel = CrowPanelEpaper()
    render_demo(panel)
    print("DEVICE_EINK_DEMO_DONE")


main()
