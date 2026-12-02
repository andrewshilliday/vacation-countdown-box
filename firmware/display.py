"""Display model shared by the future device renderer and browser preview."""

DISPLAY_WIDTH = 792
DISPLAY_HEIGHT = 272
DISPLAY_PALETTE = ("black", "white")
PRIMARY_FONT = "Barlow Condensed"
DATA_FONT = "IBM Plex Mono"

MONTH_NAMES = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")

# x, y, width, height in native panel pixels. These are content bounds, not
# font metrics; the final renderer must still measure each selected font.
LAYOUT_REGIONS = {
    "header": (0, 0, 792, 44),
    "destination": (20, 55, 531, 126),
    "artwork": (570, 54, 203, 128),
    "divider": (20, 191, 753, 1),
    "date": (20, 201, 257, 58),
    "time": (291, 201, 169, 58),
    "route": (474, 201, 158, 58),
    "flight": (646, 201, 127, 58),
    "custom": (474, 201, 299, 58),
    "none_date": (20, 201, 439, 58),
    "none_time": (474, 201, 299, 58),
}

MAX_DISPLAY_TEXT = {
    "destination": 20,
    "subtitle": 24,
    "status": 24,
    "route": 7,
    "flight_number": 10,
    "custom_heading": 12,
    "custom_text": 22,
}


class DisplayValidationError(ValueError):
    pass


def _bounded(value, field):
    if value is None:
        return None
    if len(value) > MAX_DISPLAY_TEXT[field]:
        raise DisplayValidationError(field + " does not fit its display region")
    return value


def _format_date(value):
    parts = value.split("-")
    month = int(parts[1])
    return parts[2] + " " + MONTH_NAMES[month - 1] + " " + parts[0]


def _status(state, vacation, countdown):
    if state in ("unplanned", "completed"):
        return "TIME TO PLAN"
    override = vacation.get("status_override")
    if override:
        return _bounded(override, "status")
    if state == "active":
        return "BON VOYAGE"
    if countdown is not None and int(countdown) <= 1:
        return "PREPARE FOR BOARDING"
    if countdown is not None and int(countdown) <= 7:
        return "DEPARTURE SOON"
    return "ON SCHEDULE"


def _transport_content(transportation):
    mode = transportation.get("mode", "none")
    if mode == "flight":
        origin = transportation.get("origin")
        destination = transportation.get("destination")
        route = origin + "–" + destination if origin and destination else None
        return {
            "mode": mode,
            "route": _bounded(route, "route"),
            "flight_number": _bounded(transportation.get("flight_number"), "flight_number"),
        }
    if mode == "custom":
        return {
            "mode": mode,
            "heading": _bounded(transportation.get("heading"), "custom_heading"),
            "text": _bounded(transportation.get("text"), "custom_text"),
        }
    return {"mode": "none"}


def display_model(state, vacation=None, countdown=None):
    """Return renderer-neutral content; no panel or desktop graphics dependency."""
    vacation = vacation or {}
    transportation = vacation.get("transportation") or {"mode": "none"}
    model = {
        "width": DISPLAY_WIDTH,
        "height": DISPLAY_HEIGHT,
        "palette": DISPLAY_PALETTE,
        "primary_font": PRIMARY_FONT,
        "data_font": DATA_FONT,
        "branding": "NEXT DEPARTURE",
        "state": state,
        "countdown": countdown,
        "destination": vacation.get("destination"),
        "subtitle": vacation.get("subtitle"),
        "departure_date": vacation.get("departure_date"),
        "departure_time": vacation.get("departure_time"),
        "transportation": transportation,
        "status_override": vacation.get("status_override"),
    }
    model["layout"] = dict(LAYOUT_REGIONS)
    return model


def compose_display(state, vacation=None, countdown=None):
    """Build deterministic content for the device renderer and browser preview."""
    vacation = vacation or {}
    transportation = vacation.get("transportation") or {"mode": "none"}
    content = {
        "branding": "NEXT DEPARTURE",
        "status": _status(state, vacation, countdown),
        "destination_label": "DESTINATION" if vacation.get("destination") else None,
        "destination": _bounded(vacation.get("destination"), "destination"),
        "subtitle": _bounded(vacation.get("subtitle"), "subtitle"),
        "artwork": vacation.get("artwork"),
        "date": _format_date(vacation["departure_date"]) if vacation.get("departure_date") else None,
        "time": vacation.get("departure_time"),
        "transportation": _transport_content(transportation),
    }
    model = display_model(state, vacation, countdown)
    model["content"] = content
    return model


def preview_changed(previous, current):
    """Return whether a visible display update is required."""
    return previous != current
