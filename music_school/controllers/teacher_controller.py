from __future__ import annotations

from music_school.framework import Request, Response
from music_school.helpers import current_month_key, month_matrix, month_title
from music_school.models import repositories
from music_school.security import check_csrf, require_role, set_flash
from music_school.views.teacher_views import homework_view, journal_view, teacher_dashboard


@require_role("teacher")
def dashboard(request: Request) -> Response:
    return Response.html(
        teacher_dashboard(
            request.user,
            request.session.get("flash", ""),
            request.session["csrf_token"],
            repositories.teacher_dashboard_data(request.user["id"]),
        )
    )


@require_role("teacher")
def journal(request: Request) -> Response:
    specs = repositories.teacher_specializations(request.user["id"])
    return Response.html(
        journal_view(
            request.user,
            request.session.get("flash", ""),
            request.session["csrf_token"],
            specs,
            current_month_key(),
        )
    )


@require_role("teacher")
def journal_data(request: Request) -> Response:
    specialization_id = int(request.query_value("specialization_id", "0"))
    if not repositories.get_specialization_for_teacher(specialization_id, request.user["id"]):
        return Response.json({"error": "forbidden"}, status="403 Forbidden")
    month_key = request.query_value("month", current_month_key())
    payload = repositories.journal_by_month(specialization_id, month_key)
    days = []
    for day in month_matrix(month_key):
        lesson_date = f"{month_key}-{day:02d}"
        day_payload = payload["days"].get(lesson_date, {})
        days.append(
            {
                "date": lesson_date,
                "day": day,
                "mark": day_payload.get("display_mark", ""),
                "has_homework": bool(day_payload.get("homework")),
                "entry_count": len(day_payload.get("entries", [])),
            }
        )
    return Response.json(
        {
            "specialization": payload["specialization"],
            "month_title": month_title(month_key),
            "average": payload["average"],
            "absences": payload["absences"],
            "days": days,
        }
    )


@require_role("teacher")
def journal_update(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.json({"error": "csrf"}, status="400 Bad Request")
    specialization_id = int(request.input("specialization_id", "0"))
    if not repositories.get_specialization_for_teacher(specialization_id, request.user["id"]):
        return Response.json({"error": "forbidden"}, status="403 Forbidden")
    ok, error = repositories.set_day_marks(
        specialization_id,
        request.input("lesson_date"),
        request.input("mark"),
    )
    if not ok:
        return Response.json({"error": error}, status="422 Unprocessable Entity")
    return Response.json({"ok": True})


@require_role("teacher")
def homework(request: Request) -> Response:
    specs = repositories.teacher_specializations(request.user["id"])
    tasks = repositories.list_homework_for_teacher(request.user["id"])
    return Response.html(
        homework_view(
            request.user,
            request.session.get("flash", ""),
            request.session["csrf_token"],
            specs,
            tasks,
        )
    )


@require_role("teacher")
def create_homework(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.html("<h1>400</h1><p>CSRF token is invalid.</p>", status="400 Bad Request")
    specialization_id = int(request.input("specialization_id", "0"))
    if not repositories.get_specialization_for_teacher(specialization_id, request.user["id"]):
        return Response.html("<h1>403</h1><p>Недостаточно прав.</p>", status="403 Forbidden")
    repositories.create_homework(
        specialization_id=specialization_id,
        due_date=request.input("due_date"),
        title=request.input("title"),
        description=request.input("description"),
    )
    set_flash(request, "Домашнее задание назначено.")
    return Response.redirect("/teacher/homework")


@require_role("teacher")
def update_homework(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.html("<h1>400</h1><p>CSRF token is invalid.</p>", status="400 Bad Request")
    ok, error = repositories.update_homework(
        homework_id=int(request.input("homework_id", "0")),
        teacher_id=request.user["id"],
        specialization_id=int(request.input("specialization_id", "0")),
        due_date=request.input("due_date"),
        title=request.input("title"),
        description=request.input("description"),
    )
    if not ok:
        if error == "forbidden":
            return Response.html("<h1>403</h1><p>Недостаточно прав.</p>", status="403 Forbidden")
        set_flash(request, "Не удалось обновить домашнее задание.")
        return Response.redirect("/teacher/homework")
    set_flash(request, "Домашнее задание обновлено.")
    return Response.redirect("/teacher/homework")


@require_role("teacher")
def delete_homework(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.html("<h1>400</h1><p>CSRF token is invalid.</p>", status="400 Bad Request")
    ok, error = repositories.delete_homework(
        homework_id=int(request.input("homework_id", "0")),
        teacher_id=request.user["id"],
    )
    if not ok:
        if error == "forbidden":
            return Response.html("<h1>403</h1><p>Недостаточно прав.</p>", status="403 Forbidden")
        set_flash(request, "Не удалось удалить домашнее задание.")
        return Response.redirect("/teacher/homework")
    set_flash(request, "Домашнее задание удалено.")
    return Response.redirect("/teacher/homework")


@require_role("teacher")
def grade_homework(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.html("<h1>400</h1><p>CSRF token is invalid.</p>", status="400 Bad Request")
    ok, error = repositories.grade_homework(
        int(request.input("homework_id", "0")),
        request.user["id"],
        request.input("grade"),
    )
    if not ok:
        if error == "forbidden":
            return Response.html("<h1>403</h1><p>Недостаточно прав.</p>", status="403 Forbidden")
        set_flash(request, "Оценка должна быть числом от 1 до 5.")
        return Response.redirect("/teacher/homework")
    set_flash(request, "Оценка за домашнее задание синхронизирована с журналом.")
    return Response.redirect("/teacher/homework")
