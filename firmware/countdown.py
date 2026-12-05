"""Pure local-time vacation lifecycle and mechanical target rules."""

from firmware.config import MAX_COUNTDOWN_DAYS, PICTOGRAPH_ID, validate_vacation
from firmware.date_math import date_difference, parse_date, parse_time, add_days

UNPLANNED = "unplanned"
SCHEDULED = "scheduled"
ACTIVE = "active"
COMPLETED = "completed"


def _date_time(value):
    if isinstance(value, dict):
        return parse_date(value["date"]), parse_time(value["time"])
    return parse_date(value[0]), parse_time(value[1])


def _compare(left, right):
    return (left[0] > right[0]) - (left[0] < right[0]) or (left[1] > right[1]) - (left[1] < right[1])


def lifecycle(vacation, now):
    vacation = validate_vacation(vacation)
    if vacation is None:
        return UNPLANNED
    now_date, now_time = _date_time(now)
    departure_date = parse_date(vacation["departure_date"])
    departure_time = parse_time(vacation["departure_time"])
    end_date = add_days(departure_date, vacation["duration_days"])
    departure = (departure_date, departure_time)
    end = (end_date, departure_time)
    current = (now_date, now_time)
    if _compare(current, departure) < 0:
        return SCHEDULED
    if _compare(current, end) < 0:
        return ACTIVE
    return COMPLETED


def days_until_departure(vacation, now):
    vacation = validate_vacation(vacation)
    if vacation is None:
        return None
    now_date, now_time = _date_time(now)
    departure_date = parse_date(vacation["departure_date"])
    departure_time = parse_time(vacation["departure_time"])
    days = date_difference(departure_date, now_date)
    if now_time < departure_time:
        days += 1
    return days


def target_for(vacation, now):
    return evaluate(vacation, now)["target"]


def evaluate(vacation, now):
    """Return one consistent lifecycle snapshot for the application controller.

    ``now`` is a local wall-clock value supplied by the time service. Timezone
    conversion is intentionally outside this pure module.
    """
    vacation = validate_vacation(vacation)
    if vacation is None:
        return {
            "state": UNPLANNED,
            "days_until_departure": None,
            "target": ("blank", "blank", "blank"),
        }

    state = lifecycle(vacation, now)
    if state in (UNPLANNED, COMPLETED):
        target = ("blank", "blank", "blank")
        days = None
    elif state == ACTIVE:
        target = (PICTOGRAPH_ID, PICTOGRAPH_ID, PICTOGRAPH_ID)
        days = None
    else:
        days = days_until_departure(vacation, now)
        if days is None or days < 0 or days > MAX_COUNTDOWN_DAYS:
            raise ValueError("countdown is outside the supported display range")
        target = tuple(str(days).zfill(3))
    return {"state": state, "days_until_departure": days, "target": target}
