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
PICTOGRAPH_ID = "pictograph"
CHARACTER_IDS = tuple(str(value) for value in range(10)) + ("blank", PICTOGRAPH_ID)
DEFAULT_CHARACTER_ORDER = ("0", "9", "8", "7", "6", "5", "4", "3", "2", "1", "blank", PICTOGRAPH_ID)
TRANSPORT_MODES = ("flight", "custom", "none")
DEFAULT_HOSTNAME = "vacation-countdown"
ARTWORK_WIDTH = 203
ARTWORK_HEIGHT = 128


def parse_manual_target(value):
    """Parse a three-character target: digits, space for blank, * for pictograph."""
    if not isinstance(value, str) or len(value) != 3:
        raise ValidationError("target must contain exactly three characters")
    target = []
    for character in value:
        if character.isdigit():
            target.append(character)
        elif character == " ":
            target.append("blank")
        elif character == "*":
            target.append(PICTOGRAPH_ID)
        else:
            raise ValidationError("target may contain digits, spaces, and * only")
    return tuple(target)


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


def _hostname(value):
    value = _text(value, "hostname", 32, True) or DEFAULT_HOSTNAME
    valid = all(
        ("a" <= character <= "z")
        or ("A" <= character <= "Z")
        or ("0" <= character <= "9")
        or character == "-"
        for character in value
    )
    if not valid or value[0] == "-" or value[-1] == "-":
        raise ValidationError("hostname must contain letters, digits, and internal hyphens")
    return value


def _airport(value, name):
    value = _text(value, name, 3)
    valid_characters = value is not None and all(
        ("A" <= character <= "Z") or ("0" <= character <= "9")
        for character in value
    )
    if value is not None and (len(value) != 3 or not valid_characters or value.upper() != value):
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

    return {
        "destination": destination,
        "subtitle": _text(value.get("subtitle"), "subtitle", MAX_SUBTITLE_LENGTH),
        "departure_date": value["departure_date"],
        "departure_time": value["departure_time"],
        "duration_days": duration,
        "transportation": normalized_transport,
        "artwork": _artwork(value.get("artwork")),
        "status_override": _text(value.get("status_override"), "status_override", MAX_STATUS_LENGTH),
    }


def validate_settings(value):
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ValidationError("settings must be an object")
    timezone = value.get("timezone", "America/New_York")
    hostname = _hostname(value.get("hostname", DEFAULT_HOSTNAME))
    if timezone != "America/New_York":
        raise ValidationError("only America/New_York is supported")
    animation = value.get("animation") or {}
    style = animation.get("style", "staggered")
    if style not in ("sequential", "staggered", "simultaneous"):
        raise ValidationError("unsupported animation style")
    delay = animation.get("stagger_ms", 200)
    if isinstance(delay, bool) or not isinstance(delay, int) or delay < 0 or delay > 10000:
        raise ValidationError("stagger_ms must be between 0 and 10000")
    time_format = value.get("time_format", "24h")
    if time_format not in ("12h", "24h"):
        raise ValidationError("time_format must be 12h or 24h")
    home_before_update = value.get("home_before_update", True)
    if not isinstance(home_before_update, bool):
        raise ValidationError("home_before_update must be true or false")
    home_on_startup = value.get("home_on_startup", True)
    if not isinstance(home_on_startup, bool):
        raise ValidationError("home_on_startup must be true or false")
    return {
        "timezone": timezone,
        "hostname": hostname,
        "time_format": time_format,
        "home_before_update": home_before_update,
        "home_on_startup": home_on_startup,
        "animation": {"style": style, "stagger_ms": delay},
    }
