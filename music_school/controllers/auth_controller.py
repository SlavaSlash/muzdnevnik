from __future__ import annotations

from music_school.framework import Request, Response
from music_school.helpers import password_hash, verify_password
from music_school.models import repositories
from music_school.security import check_csrf, login_user, logout_user, require_auth, set_flash
from music_school.views.auth_views import login_view, register_view


def root(request: Request) -> Response:
    if not request.user:
        return Response.redirect("/login")
    role = request.user["role"]
    if role == "admin":
        return Response.redirect("/admin/dashboard")
    if role == "teacher":
        return Response.redirect("/teacher/dashboard")
    return Response.redirect("/student/dashboard")


def login_page(request: Request) -> Response:
    return Response.html(login_view(request.session.get("flash", ""), request.session["csrf_token"]))


def login_submit(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.html("<h1>400</h1><p>CSRF token is invalid.</p>", status="400 Bad Request")
    user = repositories.get_user_by_email(request.input("email"))
    if not user or not verify_password(request.input("password"), user["password_hash"]):
        set_flash(request, "Неверный email или пароль.")
        return Response.redirect("/login")
    login_user(request, user)
    set_flash(request, f"Добро пожаловать, {user['full_name']}.")
    return Response.redirect("/")


def register_page(request: Request) -> Response:
    return Response.html(register_view(request.session.get("flash", ""), request.session["csrf_token"]))


def register_submit(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.html("<h1>400</h1><p>CSRF token is invalid.</p>", status="400 Bad Request")
    invite = repositories.get_invite_by_code(request.input("invite_code"))
    if not invite or invite["is_used"]:
        set_flash(request, "Инвайт-код не найден или уже использован.")
        return Response.redirect("/register")
    if repositories.get_user_by_email(request.input("email")):
        set_flash(request, "Пользователь с таким email уже существует.")
        return Response.redirect("/register")
    repositories.create_user_from_invite(
        full_name=request.input("full_name"),
        email=request.input("email"),
        password_hash=password_hash(request.input("password")),
        invite=invite,
    )
    set_flash(request, "Аккаунт создан. Теперь можно войти.")
    return Response.redirect("/login")


@require_auth
def logout_submit(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.html("<h1>400</h1><p>CSRF token is invalid.</p>", status="400 Bad Request")
    logout_user(request)
    set_flash(request, "Вы вышли из системы.")
    return Response.redirect("/login")
