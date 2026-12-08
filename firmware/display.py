"""Display model shared by the device renderer and browser simulator."""

DISPLAY_WIDTH = 792
DISPLAY_HEIGHT = 272
DISPLAY_PALETTE = ("black", "white")
PRIMARY_FONT = "Barlow Condensed"
DATA_FONT = "IBM Plex Mono"
RECOVERY_AP_SSID = "vacation-countdown-setup"
RECOVERY_AP_URL = "http://192.168.4.1/settings"

MONTH_NAMES = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")

# x, y, width, height in native panel pixels. These are content bounds, not
# font metrics; the final renderer must still measure each selected font.
LAYOUT_REGIONS = {
    "header": (0, 0, 792, 44),
    "destination": (20, 55, 531, 126),
    "artwork": (570, 54, 203, 128),
    "trip_prompt_artwork": (535, 94, 203, 128),
    "divider": (20, 191, 753, 1),
    "date": (20, 201, 257, 58),
    "time": (275, 201, 169, 58),
    "route": (450, 201, 180, 58),
    "flight": (646, 201, 127, 58),
    "custom": (474, 201, 299, 58),
    "none_date": (20, 201, 439, 58),
    "none_time": (474, 201, 299, 58),
}

# Candidate sizes are ordered largest to smallest. The eventual MicroPython
# renderer will provide matching pre-generated bitmap-font variants; the
# browser preview measures the embedded TTFs directly.
TEXT_FIT_PROFILES = {
    "destination": (531, (72, 68, 64, 60, 56, 53, 48, 43, 40, 36, 32, 28, 24)),
    "subtitle": (531, (26, 23, 20, 17, 15, 13, 12)),
    "status": (202, (14, 12, 10)),
    "route": (158, (19, 17, 15, 13, 11)),
    "flight_number": (127, (18, 16, 14, 12, 10)),
    "custom_heading": (299, (19, 17, 15, 13, 11)),
    "custom_text": (299, (19, 17, 15, 13, 11)),
}


class DisplayValidationError(ValueError):
    pass


def fit_text(value, field, measure):
    """Choose the largest candidate size whose measured text fits."""
    if value is None:
        return {"text": None, "size": None, "truncated": False}
    if field not in TEXT_FIT_PROFILES:
        raise DisplayValidationError("unknown text fitting field: " + field)
    width, sizes = TEXT_FIT_PROFILES[field]
    for size in sizes:
        if measure(value, size) <= width:
            return {"text": value, "size": size, "truncated": False}
    for end in range(len(value) - 1, 0, -1):
        candidate = value[:end].rstrip() + "…"
        if measure(candidate, sizes[-1]) <= width:
            return {"text": candidate, "size": sizes[-1], "truncated": True}
    return {"text": "…", "size": sizes[-1], "truncated": True}


def _text(value):
    # Fitting is deferred to the renderer, which owns the font metrics.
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
        return _text(override)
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
        route = origin + " – " + destination if origin and destination else None
        return {
            "mode": mode,
            "route": _text(route),
            "flight_number": _text(transportation.get("flight_number")),
        }
    if mode == "custom":
        return {
            "mode": mode,
            "heading": _text(transportation.get("heading")),
            "text": _text(transportation.get("text")),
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


def _format_time(value, time_format):
    if not value or time_format == "24h":
        return value
    hour, minute = (int(part) for part in value.split(":"))
    suffix = "AM" if hour < 12 else "PM"
    hour = hour % 12 or 12
    return "%d:%02d %s" % (hour, minute, suffix)


def compose_display(state, vacation=None, countdown=None, settings=None):
    """Build deterministic content for the device renderer and browser preview."""
    vacation = {} if state in ("unplanned", "completed") else (vacation or {})
    settings = settings or {}
    time_format = settings.get("time_format", "24h")
    hostname = settings.get("hostname", "vacation-countdown")
    transportation = vacation.get("transportation") or {"mode": "none"}
    content = {
        "branding": "NEXT DEPARTURE",
        "status": _status(state, vacation, countdown),
        "destination_label": "DESTINATION" if vacation.get("destination") else None,
        "destination": _text(vacation.get("destination")),
        "subtitle": _text(vacation.get("subtitle")),
        "artwork": vacation.get("artwork") or ({"kind": "builtin", "id": "tropical"} if state in ("unplanned", "completed") else None),
        "date": _format_date(vacation["departure_date"]) if vacation.get("departure_date") else None,
        "time": _format_time(vacation.get("departure_time"), time_format),
        "transportation": _transport_content(transportation),
        "setup_url": "http://" + hostname + ".local/",
    }
    model = display_model(state, vacation, countdown)
    model["content"] = content
    return model


def compose_recovery_display(
    ap_enabled,
    ssid=RECOVERY_AP_SSID,
    url=RECOVERY_AP_URL,
    wifi_state="connecting",
    time_error=None,
    startup_ip=None,
):
    """Build the transient E Ink screen used while Wi-Fi time is unavailable."""
    ssid = ssid or RECOVERY_AP_SSID
    url = url or RECOVERY_AP_URL
    model = display_model("wifi_setup")
    if ap_enabled:
        status = "WIFI SETUP"
        message = "CONNECT TO WI-FI"
        detail = "OPEN SETTINGS TO CONFIGURE NETWORK"
    elif wifi_state == "connected":
        status = "TIME SYNC ERROR" if time_error else "SYNCING TIME"
        message = "WAITING FOR NETWORK TIME"
        detail = "CHECK INTERNET ACCESS" if time_error else "THIS MAY TAKE A MOMENT"
    else:
        status = "CONNECTING"
        message = "WAITING FOR WI-FI"
        detail = "SETUP NETWORK WILL APPEAR IF NEEDED"
    model["content"] = {
        "branding": "NEXT DEPARTURE",
        "status": status,
        "recovery": {
            "ap_enabled": bool(ap_enabled),
            "ssid": ssid,
            "url": url,
            "wifi_qr": "wifi.pbm" if ap_enabled else None,
            "url_qr": "url.pbm" if ap_enabled else None,
            "startup_ip": startup_ip,
            "message": message,
            "detail": detail,
        },
    }
    return model


def visible_display_model(model):
    """Return only the fields that can affect E Ink pixels.

    Countdown is deliberately excluded because it belongs to the mechanical
    drums and is not drawn in the Classic Departures E Ink layout.
    """
    return {
        "width": model["width"],
        "height": model["height"],
        "palette": model.get("palette"),
        "content": model.get("content"),
    }


def preview_changed(previous, current):
    """Return whether a visible display update is required."""
    return visible_display_model(previous) != visible_display_model(current)
