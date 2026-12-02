"""Small calendar helpers that do not require CPython's datetime module."""


def parse_date(value):
    parts = value.split("-")
    if len(parts) != 3:
        raise ValueError("date must use YYYY-MM-DD")
    year, month, day = [int(part) for part in parts]
    if year < 2000 or year > 2099:
        raise ValueError("year must be between 2000 and 2099")
    if month < 1 or month > 12:
        raise ValueError("month must be between 1 and 12")
    limit = days_in_month(year, month)
    if day < 1 or day > limit:
        raise ValueError("invalid day")
    return year, month, day


def parse_time(value):
    parts = value.split(":")
    if len(parts) != 2:
        raise ValueError("time must use HH:MM")
    hour, minute = [int(part) for part in parts]
    if hour < 0 or hour > 23 or minute < 0 or minute > 59:
        raise ValueError("invalid time")
    return hour, minute


def days_in_month(year, month):
    if month == 2:
        return 29 if is_leap_year(year) else 28
    return 30 if month in (4, 6, 9, 11) else 31


def is_leap_year(year):
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def date_to_ordinal(date_value):
    year, month, day = date_value
    total = 0
    for current_year in range(1, year):
        total += 366 if is_leap_year(current_year) else 365
    for current_month in range(1, month):
        total += days_in_month(year, current_month)
    return total + day


def add_days(date_value, count):
    ordinal = date_to_ordinal(date_value) + count
    year = 1
    while True:
        year_length = 366 if is_leap_year(year) else 365
        if ordinal <= year_length:
            break
        ordinal -= year_length
        year += 1
    month = 1
    while ordinal > days_in_month(year, month):
        ordinal -= days_in_month(year, month)
        month += 1
    return year, month, ordinal


def date_difference(later, earlier):
    return date_to_ordinal(later) - date_to_ordinal(earlier)
