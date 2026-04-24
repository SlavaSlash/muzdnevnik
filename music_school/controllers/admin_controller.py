from __future__ import annotations

from music_school.framework import Request, Response
from music_school.models import repositories
from music_school.security import check_csrf, require_role, set_flash
from music_school.views.admin_views import (
    admin_dashboard,
    invites_view,
    plans_view,
    users_view,
)


@require_role("admin")
def dashboard(request: Request) -> Response:
    return Response.html(
        admin_dashboard(
            request.user,
            request.session.get("flash", ""),
            request.session["csrf_token"],
            repositories.admin_metrics(),
        )
    )


@require_role("admin")
def users(request: Request) -> Response:
    return Response.html(
        users_view(
            request.user,
            request.session.get("flash", ""),
            request.session["csrf_token"],
            repositories.list_users(),
        )
    )


@require_role("admin")
def delete_user(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.html("<h1>400</h1><p>CSRF token is invalid.</p>", status="400 Bad Request")
    ok, error = repositories.delete_user(int(request.input("user_id", "0")), request.user["id"])
    if not ok:
        if error == "self_delete":
            set_flash(request, "Нельзя удалить текущего администратора.")
        else:
            set_flash(request, "Пользователь не найден.")
        return Response.redirect("/admin/users")
    set_flash(request, "Пользователь и связанные учебные данные удалены.")
    return Response.redirect("/admin/users")


@require_role("admin")
def invites(request: Request) -> Response:
    return Response.html(
        invites_view(
            request.user,
            request.session.get("flash", ""),
            request.session["csrf_token"],
            repositories.list_invites(),
            repositories.list_study_plans(),
            repositories.list_teachers(),
            repositories.list_subjects(),
        )
    )


@require_role("admin")
def create_invite(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.html("<h1>400</h1><p>CSRF token is invalid.</p>", status="400 Bad Request")

    role = request.input("role")
    study_plan_id = request.input("study_plan_id")
    teacher_id = request.input("teacher_id")
    subject_id = request.input("subject_id")
    specialization_title = request.input("specialization_title")

    code = repositories.create_invite(
        role=role,
        study_plan_id=int(study_plan_id) if study_plan_id else None,
        note=request.input("note"),
        teacher_id=int(teacher_id) if teacher_id else None,
        subject_id=int(subject_id) if subject_id else None,
        specialization_title=specialization_title,
    )
    set_flash(request, f"Создан новый код: {code}")
    return Response.redirect("/admin/invites")


@require_role("admin")
def plans(request: Request) -> Response:
    return Response.html(
        plans_view(
            request.user,
            request.session.get("flash", ""),
            request.session["csrf_token"],
            repositories.list_study_plans(),
            repositories.list_plan_assignment_templates(),
            repositories.list_teachers(),
            repositories.list_subjects(),
        )
    )


@require_role("admin")
def create_plan(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.html("<h1>400</h1><p>CSRF token is invalid.</p>", status="400 Bad Request")
    repositories.create_study_plan(request.input("title"), request.input("description"))
    set_flash(request, "Учебный план создан.")
    return Response.redirect("/admin/plans")


@require_role("admin")
def create_plan_assignment(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.html("<h1>400</h1><p>CSRF token is invalid.</p>", status="400 Bad Request")

    repositories.create_plan_assignment_template(
        study_plan_id=int(request.input("study_plan_id", "0")),
        teacher_id=int(request.input("teacher_id", "0")),
        subject_id=int(request.input("subject_id", "0")),
        title=request.input("title"),
        education_mode=request.input("education_mode", "group"),
        group_name=request.input("group_name"),
        weekly_hours=request.input("weekly_hours", "1"),
    )
    set_flash(request, "Шаблон привязки добавлен в учебный план.")
    return Response.redirect("/admin/plans")


@require_role("admin")
def delete_plan_assignment(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.html("<h1>400</h1><p>CSRF token is invalid.</p>", status="400 Bad Request")

    ok = repositories.delete_plan_assignment_template(int(request.input("template_id", "0")))
    if ok:
        set_flash(request, "Шаблон привязки удален.")
    else:
        set_flash(request, "Шаблон привязки не найден.")
    return Response.redirect("/admin/plans")
