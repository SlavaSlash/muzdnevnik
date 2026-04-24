from __future__ import annotations

import calendar
import hashlib
import html
import os
from datetime import date, datetime, timedelta


APP_ROOT = os.path.dirname(__file__)


def e(value: object) -> str:
    return html.escape(str(value), quote=True)


def password_hash(password: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        b"music-school-salt",
        120_000,
    ).hex()


def verify_password(password: str, hashed: str) -> bool:
    return password_hash(password) == hashed


def month_matrix(month_key: str) -> list[int]:
    current = datetime.strptime(month_key, "%Y-%m")
    _, days = calendar.monthrange(current.year, current.month)
    return list(range(1, days + 1))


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


def week_dates(anchor: str) -> list[date]:
    base = datetime.strptime(anchor, "%Y-%m-%d").date()
    monday = base - timedelta(days=base.weekday())
    return [monday + timedelta(days=offset) for offset in range(7)]


def today_iso() -> str:
    return date.today().isoformat()


def current_month_key() -> str:
    return date.today().strftime("%Y-%m")
