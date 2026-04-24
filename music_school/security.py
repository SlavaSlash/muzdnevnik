from __future__ import annotations

import secrets
from functools import wraps
from typing import Callable

from music_school.framework import Request, Response


SESSIONS: dict[str, dict] = {}


def ensure_session(request: Request) -> tuple[str, dict]:
    session_id = request.cookies.get("sid")
    if not session_id or session_id not in SESSIONS:
        session_id = secrets.token_hex(16)
        SESSIONS[session_id] = {"csrf_token": secrets.token_hex(16), "flash": ""}
    request.session = SESSIONS[session_id]
    return session_id, request.session


def commit_session(response: Response, session_id: str) -> Response:
    response.headers.append(
        (
            "Set-Cookie",
            f"sid={session_id}; Path=/; HttpOnly; SameSite=Lax",
        )
    )
    return response


def set_flash(request: Request, message: str) -> None:
    request.session["flash"] = message


def pop_flash(request: Request) -> str:
    message = request.session.get("flash", "")
    request.session["flash"] = ""
    return message


def csrf_token(request: Request) -> str:
    return request.session["csrf_token"]


def check_csrf(request: Request) -> bool:
    token = request.input("csrf_token") or request.environ.get("HTTP_X_CSRF_TOKEN", "")
    return token and token == request.session.get("csrf_token")


def login_user(request: Request, user: dict) -> None:
    request.session["user_id"] = user["id"]


def logout_user(request: Request) -> None:
    request.session.pop("user_id", None)


def require_auth(handler: Callable[[Request], Response]) -> Callable[[Request], Response]:
    @wraps(handler)
    def wrapped(request: Request) -> Response:
        if not request.user:
            set_flash(request, "Сначала войдите в систему.")
            return Response.redirect("/login")
        return handler(request)

    return wrapped


def require_role(*roles: str) -> Callable[[Callable[[Request], Response]], Callable[[Request], Response]]:
    def decorator(handler: Callable[[Request], Response]) -> Callable[[Request], Response]:
        @wraps(handler)
        def wrapped(request: Request) -> Response:
            if not request.user:
                set_flash(request, "Сначала войдите в систему.")
                return Response.redirect("/login")
            if request.user["role"] not in roles:
                return Response.html("<h1>403</h1><p>Недостаточно прав.</p>", status="403 Forbidden")
            return handler(request)

        return wrapped

    return decorator
