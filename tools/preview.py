"""Generate a dependency-free browser preview of the Classic Departures layout."""

import html
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from firmware.display import DATA_FONT, DISPLAY_HEIGHT, DISPLAY_WIDTH, PRIMARY_FONT, compose_display


def _escape(value):
    return html.escape("" if value is None else str(value))


def _text(value, x, y, size, family, weight="400", anchor="start", class_name=""):
    return (
        '<text class="%s" x="%s" y="%s" font-family="%s" font-size="%s" '
        'font-weight="%s" text-anchor="%s">%s</text>'
        % (class_name, x, y, family, size, weight, anchor, _escape(value))
    )


def svg_preview(model):
    """Render one display model as an SVG with native panel dimensions."""
    content = model["content"]
    transport = content["transportation"]
    mode = transport["mode"]
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="792" height="272" viewBox="0 0 792 272" role="img">',
        "<style>",
        ".label{letter-spacing:2px}.muted{fill:#555}.rule{stroke:#777;stroke-width:1}",
        "</style>",
        '<rect width="792" height="272" fill="white"/>',
        '<rect width="792" height="44" fill="black"/>',
        _text(content["branding"], 20, 29, 21, PRIMARY_FONT, "700", class_name="header"),
        _text(content["status"], 772, 28, 14, DATA_FONT, "400", "end", "header"),
    ]
    svg.append(_text(content["destination_label"], 20, 72, 12, DATA_FONT, "400", class_name="label muted"))
    svg.append(_text(content["destination"], 20, 119, 43, PRIMARY_FONT, "700"))
    svg.append(_text(content["subtitle"], 20, 148, 17, PRIMARY_FONT, "400", class_name="muted"))

    # A neutral artwork placeholder keeps the preview useful without inventing
    # a destination icon pack or claiming that artwork conversion is complete.
    svg.extend([
        '<rect x="590" y="69" width="164" height="98" fill="#f1f1f1" stroke="#777"/>',
        _text("ARTWORK", 672, 124, 14, DATA_FONT, "400", "middle", "muted"),
        '<line x1="20" y1="191" x2="772" y2="191" class="rule"/>',
    ])

    if content["date"]:
        svg.extend([
            _text("DEPARTURE DATE", 20, 218, 12, DATA_FONT, "400", class_name="label muted"),
            _text(content["date"], 20, 248, 23, DATA_FONT, "700"),
            _text("LOCAL TIME", 291, 218, 12, DATA_FONT, "400", class_name="label muted"),
            _text(content["time"], 291, 248, 23, DATA_FONT, "700"),
        ])
        if mode == "flight":
            svg.extend([
                _text("ROUTE", 474, 218, 12, DATA_FONT, "400", class_name="label muted"),
                _text(transport["route"], 474, 248, 19, DATA_FONT, "700"),
                _text("FLIGHT", 646, 218, 12, DATA_FONT, "400", class_name="label muted"),
                _text(transport["flight_number"], 646, 248, 18, DATA_FONT, "700"),
            ])
        elif mode == "custom":
            svg.extend([
                _text(transport["heading"], 474, 218, 12, DATA_FONT, "400", class_name="label muted"),
                _text(transport["text"], 474, 248, 19, DATA_FONT, "700"),
            ])
    else:
        svg.append(_text("WHERE TO NEXT?", 396, 232, 26, PRIMARY_FONT, "700", "middle"))
    svg.append("</svg>")
    return "".join(svg)


def _scenarios():
    flight = {
        "destination": "Rome",
        "subtitle": "Italy",
        "departure_date": "2027-06-18",
        "departure_time": "16:30",
        "duration_days": 7,
        "transportation": {"mode": "flight", "origin": "PHL", "destination": "FCO", "flight_number": "AA 718"},
    }
    custom = dict(flight, transportation={"mode": "custom", "heading": "TRAIN", "text": "Roma Termini"})
    none = dict(flight, transportation={"mode": "none"})
    active = dict(flight, active_characters=["special_1", "special_2", "special_3"])
    return (
        ("Scheduled flight — 007", compose_display("scheduled", flight, "007")),
        ("Scheduled custom — 020", compose_display("scheduled", custom, "020")),
        ("Scheduled without transport — 120", compose_display("scheduled", none, "120")),
        ("Active vacation", compose_display("active", active)),
        ("Unplanned", compose_display("unplanned")),
    )


def build_preview_html():
    cards = []
    for title, model in _scenarios():
        cards.append('<section><h2>%s</h2>%s</section>' % (_escape(title), svg_preview(model)))
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vacation Countdown Preview</title>
<style>
@font-face{font-family:'Barlow Condensed';src:url('../assets/fonts/BarlowCondensed-Regular.ttf') format('truetype');font-weight:400;font-style:normal;font-display:swap}
@font-face{font-family:'Barlow Condensed';src:url('../assets/fonts/BarlowCondensed-Bold.ttf') format('truetype');font-weight:700;font-style:normal;font-display:swap}
@font-face{font-family:'IBM Plex Mono';src:url('../assets/fonts/IBMPlexMono-Regular.ttf') format('truetype');font-weight:400;font-style:normal;font-display:swap}
@font-face{font-family:'IBM Plex Mono';src:url('../assets/fonts/IBMPlexMono-Bold.ttf') format('truetype');font-weight:700;font-style:normal;font-display:swap}
body{margin:2rem;background:#e8e8e8;color:#202020;font-family:system-ui,sans-serif}
main{max-width:1100px;margin:auto}h1{font-weight:500}section{margin:2rem 0}
section svg{display:block;width:min(100%%,792px);height:auto;background:#fff;box-shadow:0 3px 12px #0003}
section h2{font-size:1rem;font-weight:500;margin:.5rem 0}
text.header{fill:white}.label{fill:#555}.muted{fill:#555}
</style></head><body><main><h1>Vacation Countdown — Classic Departures</h1>
<p>Desktop preview only. It uses the approved 792 × 272 geometry and black-and-white palette.</p>
%s
</main></body></html>""" % "\n".join(cards)


def main():
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("simulator/preview.html")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(build_preview_html(), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
