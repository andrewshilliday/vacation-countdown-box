"""Capture the shared device renderer output as a viewable PNG."""

import json
import sys
from pathlib import Path
from urllib.request import urlopen

from firmware.display import compose_display
from simulator.epaper_preview import render_png


def _demo_model():
    return compose_display(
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


def _api_model(api_url):
    with urlopen(api_url.rstrip("/") + "/api/display") as response:
        return json.loads(response.read().decode("utf-8"))["display"]


def main(output, api_url=None):
    model = _api_model(api_url) if api_url else _demo_model()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(render_png(model))
    print(output)


if __name__ == "__main__":
    main(
        sys.argv[1] if len(sys.argv) > 1 else "/private/tmp/vacation-countdown-render.png",
        sys.argv[2] if len(sys.argv) > 2 else None,
    )
