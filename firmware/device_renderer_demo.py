"""Run the shared application display renderer on the CrowPanel.

This is still a hardware demo: the vacation model is representative and no
network, motor, Hall or expander code is initialized. Unlike ``device_demo``,
this script exercises ``EinkRenderer`` and ``compose_display`` directly.
"""

from firmware.bitmap_font import FontFamily
from firmware.crowpanel_epaper import CrowPanelEpaper
from firmware.display import compose_display
from firmware.epaper import EinkRenderer


def main():
    panel = CrowPanelEpaper()
    renderer = EinkRenderer(
        panel,
        {
            "branding": FontFamily("/bitmap", "barlow-bold", (23, 20, 17, 15, 14, 13, 12)),
            "destination": FontFamily("/bitmap", "barlow-bold", (72, 68, 64, 60, 56, 53, 48, 43, 40, 36, 32, 28, 24)),
            "subtitle": FontFamily("/bitmap", "barlow-regular", (26, 23, 20, 17, 15, 14, 13, 12)),
        },
        {
            "status": FontFamily("/bitmap", "plex-regular", (17, 14, 13, 12, 10)),
            "label": FontFamily("/bitmap", "plex-regular", (16, 15, 14, 13, 12, 10)),
            "value": FontFamily("/bitmap", "plex-bold", (26, 19, 18, 17, 16, 14, 13, 12, 11, 10)),
        },
    )
    model = compose_display(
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
    renderer.render(model)
    print("DEVICE_SHARED_RENDERER_DONE")


main()
