from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta


VALID_MARKS = {"1", "2", "3", "4", "5", "Н"}
NUMERIC_MARKS = {"1", "2", "3", "4", "5"}


def split_mark_value(raw_value: str) -> list[str]:
    value = raw_value.strip().upper()
    if not value:
        return []
    return [token.strip() for token in value.split("/") if token.strip()]


def validate_mark_value(raw_value: str, allow_double: bool = True) -> tuple[bool, str]:
    tokens = split_mark_value(raw_value)
    if not tokens:
        return True, ""
    if len(tokens) > (2 if allow_double else 1):
        return False, "too_many"
    if any(token not in VALID_MARKS for token in tokens):
        return False, "invalid"
    if "Н" in tokens and len(tokens) > 1:
        return False, "absence_mix"
    return True, ""


def numeric_values_from_entries(entries: list[dict]) -> list[int]:
    return [int(entry["mark"]) for entry in entries if entry["mark"] in NUMERIC_MARKS]


def month_matrix(month_key: str) -> list[int]:
    current = datetime.strptime(month_key, "%Y-%m")
    _, days = calendar.monthrange(current.year, current.month)
    return list(range(1, days + 1))


def current_month_key() -> str:
    return date.today().strftime("%Y-%m")


def current_week_key() -> str:
    return date.today().isoformat()


def today_iso() -> str:
    return date.today().isoformat()


def month_title(month_key: str) -> str:
    current = datetime.strptime(month_key, "%Y-%m")
    months = [
        "января",
        "февраля",
        "марта",
        "апреля",
        "мая",
        "июня",
        "июля",
        "августа",
        "сентября",
        "октября",
        "ноября",
        "декабря",
    ]
    return f"{months[current.month - 1]} {current.year}"


def week_bounds(anchor: str) -> tuple[date, date]:
    selected = datetime.strptime(anchor, "%Y-%m-%d").date()
    week_start = selected - timedelta(days=selected.weekday())
    return week_start, week_start + timedelta(days=7)
