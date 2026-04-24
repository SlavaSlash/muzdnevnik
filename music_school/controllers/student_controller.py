from __future__ import annotations

from music_school.framework import Request, Response
from music_school.helpers import today_iso
from music_school.models import repositories
from music_school.security import check_csrf, require_role
from music_school.views.student_views import diary_view, student_dashboard


@require_role("student")
def dashboard(request: Request) -> Response:
    return Response.html(
        student_dashboard(
            request.user,
            request.session.get("flash", ""),
            request.session["csrf_token"],
            repositories.student_dashboard_data(request.user["id"]),
        )
    )


@require_role("student")
def diary(request: Request) -> Response:
    specs = repositories.student_specializations(request.user["id"])
    return Response.html(
        diary_view(
            request.user,
            request.session.get("flash", ""),
            request.session["csrf_token"],
            specs,
        )
    )


@require_role("student")
def diary_data(request: Request) -> Response:
    specialization_id = int(request.query_value("specialization_id", "0"))
    if not repositories.get_specialization_for_student(specialization_id, request.user["id"]):
        return Response.json({"error": "forbidden"}, status="403 Forbidden")
    payload = repositories.homework_by_week(
        request.user["id"],
        specialization_id,
        request.query_value("week", today_iso()),
    )
    month_days = []
    for day, item in payload["month_days"].items():
        month_days.append(
            {
                "date": day,
                "mark": item["display_mark"],
                "has_homework": bool(item.get("homework")),
            }
        )
    month_days.sort(key=lambda item: item["date"])
    return Response.json(
        {
            "week_start": payload["week_start"],
            "week_end": payload["week_end"],
            "items": payload["items"],
            "month": payload["month"],
            "month_average": payload["month_average"],
            "month_days": month_days,
            "specialization": payload["specialization"],
        }
    )


@require_role("student")
def toggle_homework(request: Request) -> Response:
    request.read_body()
    if not check_csrf(request):
        return Response.json({"error": "csrf"}, status="400 Bad Request")
    ok = repositories.toggle_homework_done(int(request.input("homework_id", "0")), request.user["id"])
    if not ok:
        return Response.json({"error": "forbidden"}, status="403 Forbidden")
    return Response.json({"ok": True})
