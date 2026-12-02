"""Validation and normalization for the single-vacation configuration."""

from firmware.date_math import parse_date, parse_time

MAX_COUNTDOWN_DAYS = 999
# Input-safety limits, not display-fit limits. The renderer measures text
# against its actual font and selects a size or applies an ellipsis.
MAX_DESTINATION_LENGTH = 80
MAX_SUBTITLE_LENGTH = 80
MAX_STATUS_LENGTH = 80
MAX_CUSTOM_HEADING_LENGTH = 32
MAX_CUSTOM_TEXT_LENGTH = 80
MAX_FLIGHT_NUMBER_LENGTH = 24
SPECIAL_CHARACTER_IDS = ("special_1", "special_2", "special_3", "special_4", "special_5")
CHARACTER_IDS = tuple(str(value) for value in range(10)) + ("blank",) + SPECIAL_CHARACTER_IDS
TRANSPORT_MODES = ("flight", "custom", "none")
ARTWORK_WIDTH = 203
ARTWORK_HEIGHT = 128


class ValidationError(ValueError):
    pass


def _text(value, name, maximum, required=False):
    if value is None:
        if required:
            raise ValidationError(name + " is required")
        return None
    if not isinstance(value, str):
        raise ValidationError(name + " must be text")
    value = value.strip()
    if required and not value:
        raise ValidationError(name + " is required")
    if len(value) > maximum:
        raise ValidationError(name + " is too long")
    return value or None


def _airport(value, name):
    value = _text(value, name, 3)
    if value is not None and (len(value) != 3 or not value.isalnum() or value.upper() != value):
        raise ValidationError(name + " must be three uppercase letters or digits")
    return value


def _artwork(value):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValidationError("artwork must be an object or null")
    kind = value.get("kind")
    if kind == "builtin":
        identifier = value.get("id")
        if not isinstance(identifier, str) or not identifier or len(identifier) > 32:
            raise ValidationError("artwork id is invalid")
        return {"kind": "builtin", "id": identifier}
    if kind == "uploaded":
        if value.get("format") != "pbm" or value.get("width") != ARTWORK_WIDTH or value.get("height") != ARTWORK_HEIGHT:
            raise ValidationError("uploaded artwork must be a 203 by 128 PBM")
        return {"kind": "uploaded", "format": "pbm", "width": ARTWORK_WIDTH, "height": ARTWORK_HEIGHT}
    raise ValidationError("unsupported artwork kind")


def validate_vacation(value):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValidationError("vacation must be an object or null")

    destination = _text(value.get("destination"), "destination", MAX_DESTINATION_LENGTH, True)
    try:
        parse_date(value.get("departure_date", ""))
        parse_time(value.get("departure_time", ""))
    except (TypeError, ValueError) as error:
        raise ValidationError(str(error))

    duration = value.get("duration_days")
    if isinstance(duration, bool) or not isinstance(duration, int) or duration <= 0:
        raise ValidationError("duration_days must be a positive integer")
    if duration > MAX_COUNTDOWN_DAYS:
        raise ValidationError("duration_days is too large")

    transportation = value.get("transportation") or {"mode": "none"}
    if not isinstance(transportation, dict):
        raise ValidationError("transportation must be an object")
    mode = transportation.get("mode", "none")
    if mode not in TRANSPORT_MODES:
        raise ValidationError("unsupported transportation mode")

    normalized_transport = {"mode": mode}
    if mode == "flight":
        normalized_transport["origin"] = _airport(transportation.get("origin"), "origin")
        normalized_transport["destination"] = _airport(transportation.get("destination"), "destination airport")
        normalized_transport["flight_number"] = _text(
            transportation.get("flight_number"), "flight_number", MAX_FLIGHT_NUMBER_LENGTH
        )
    elif mode == "custom":
        normalized_transport["heading"] = _text(
            transportation.get("heading"), "custom heading", MAX_CUSTOM_HEADING_LENGTH
        )
        normalized_transport["text"] = _text(
            transportation.get("text"), "custom text", MAX_CUSTOM_TEXT_LENGTH
        )

    active = value.get("active_characters", list(SPECIAL_CHARACTER_IDS[:3]))
    if not isinstance(active, list) or len(active) != 3 or any(item not in SPECIAL_CHARACTER_IDS for item in active):
        raise ValidationError("active_characters must contain three special-character IDs")

    return {
        "destination": destination,
        "subtitle": _text(value.get("subtitle"), "subtitle", MAX_SUBTITLE_LENGTH),
        "departure_date": value["departure_date"],
        "departure_time": value["departure_time"],
        "duration_days": duration,
        "transportation": normalized_transport,
        "artwork": _artwork(value.get("artwork")),
        "status_override": _text(value.get("status_override"), "status_override", MAX_STATUS_LENGTH),
        "active_characters": list(active),
    }


def validate_settings(value):
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ValidationError("settings must be an object")
    timezone = value.get("timezone", "America/New_York")
    if timezone != "America/New_York":
        raise ValidationError("only America/New_York is supported")
    animation = value.get("animation") or {}
    style = animation.get("style", "sequential")
    if style not in ("sequential", "staggered", "simultaneous"):
        raise ValidationError("unsupported animation style")
    delay = animation.get("stagger_ms", 200)
    if isinstance(delay, bool) or not isinstance(delay, int) or delay < 0 or delay > 10000:
        raise ValidationError("stagger_ms must be between 0 and 10000")
    time_format = value.get("time_format", "24h")
    if time_format not in ("12h", "24h"):
        raise ValidationError("time_format must be 12h or 24h")
    return {"timezone": timezone, "time_format": time_format, "animation": {"style": style, "stagger_ms": delay}}
