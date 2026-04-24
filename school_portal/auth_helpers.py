from __future__ import annotations

from functools import wraps

from django.contrib import messages
from django.http import HttpRequest, HttpResponse, HttpResponseForbidden
from django.shortcuts import redirect

from .models import User


def get_current_user(request: HttpRequest) -> User | None:
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return None
    return user


def login_user(request: HttpRequest, user: User) -> None:
    request.user = user


def logout_user(request: HttpRequest) -> None:
    request.user = None


def require_auth(view_func):
    @wraps(view_func)
    def wrapped(request: HttpRequest, *args, **kwargs) -> HttpResponse:
        user = get_current_user(request)
        if not user:
            messages.warning(request, "Сначала войдите в систему.")
            return redirect("login")
        request.music_user = user
        return view_func(request, *args, **kwargs)

    return wrapped


def require_role(*roles: str):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request: HttpRequest, *args, **kwargs) -> HttpResponse:
            user = get_current_user(request)
            if not user:
                messages.warning(request, "Сначала войдите в систему.")
                return redirect("login")
            if user.role not in roles:
                return HttpResponseForbidden("Недостаточно прав.")
            request.music_user = user
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator


def role_label(role: str) -> str:
    return {
        "admin": "Администратор",
        "teacher": "Преподаватель",
        "student": "Ученик",
    }.get(role, "Гость")


def navigation_for_role(role: str) -> list[tuple[str, str]]:
    if role == "admin":
        return [
            ("admin_dashboard", "Обзор"),
            ("admin_users", "Пользователи"),
            ("admin_invites", "Инвайты"),
            ("admin_plans", "Учебные планы"),
        ]
    if role == "teacher":
        return [
            ("teacher_dashboard", "Обзор"),
            ("teacher_journal", "Журнал"),
            ("teacher_homework", "Домашние задания"),
        ]
    if role == "student":
        return [
            ("student_dashboard", "Обзор"),
            ("student_diary", "Дневник"),
        ]
    return []
