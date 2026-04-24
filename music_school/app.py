from __future__ import annotations

from wsgiref.simple_server import make_server

from music_school.controllers import admin_controller, auth_controller, student_controller, teacher_controller
from music_school.framework import Request, Response, Router, static_response
from music_school.helpers import APP_ROOT
from music_school.models import repositories
from music_school.models.db import initialize_database
from music_school.security import commit_session, ensure_session, pop_flash


router = Router()
router.add("GET", "/", auth_controller.root)
router.add("GET", "/login", auth_controller.login_page)
router.add("POST", "/login", auth_controller.login_submit)
router.add("GET", "/register", auth_controller.register_page)
router.add("POST", "/register", auth_controller.register_submit)
router.add("POST", "/logout", auth_controller.logout_submit)

router.add("GET", "/admin/dashboard", admin_controller.dashboard)
router.add("GET", "/admin/users", admin_controller.users)
router.add("POST", "/admin/users/delete", admin_controller.delete_user)
router.add("GET", "/admin/invites", admin_controller.invites)
router.add("POST", "/admin/invites/create", admin_controller.create_invite)
router.add("GET", "/admin/plans", admin_controller.plans)
router.add("POST", "/admin/plans/create", admin_controller.create_plan)
router.add("POST", "/admin/plans/assignments/create", admin_controller.create_plan_assignment)
router.add("POST", "/admin/plans/assignments/delete", admin_controller.delete_plan_assignment)

router.add("GET", "/teacher/dashboard", teacher_controller.dashboard)
router.add("GET", "/teacher/journal", teacher_controller.journal)
router.add("GET", "/api/teacher/journal", teacher_controller.journal_data)
router.add("POST", "/api/teacher/journal/update", teacher_controller.journal_update)
router.add("GET", "/teacher/homework", teacher_controller.homework)
router.add("POST", "/teacher/homework/create", teacher_controller.create_homework)
router.add("POST", "/teacher/homework/update", teacher_controller.update_homework)
router.add("POST", "/teacher/homework/delete", teacher_controller.delete_homework)
router.add("POST", "/teacher/homework/grade", teacher_controller.grade_homework)

router.add("GET", "/student/dashboard", student_controller.dashboard)
router.add("GET", "/student/diary", student_controller.diary)
router.add("GET", "/api/student/diary", student_controller.diary_data)
router.add("POST", "/api/student/homework/toggle", student_controller.toggle_homework)


def application(environ, start_response):
    request = Request(environ)
    session_id, _ = ensure_session(request)
    request.user = repositories.get_user_by_id(request.session.get("user_id"))
    static = static_response(APP_ROOT, request.path)
    if static:
        response = static
    else:
        handler = router.match(request.method, request.path)
        if not handler:
            response = Response.html("<h1>404</h1><p>Страница не найдена.</p>", status="404 Not Found")
        else:
            response = handler(request)
        content_type = next(
            (value for name, value in response.headers if name.lower() == "content-type"),
            "",
        )
        if response.status.startswith("200") and "text/html" in content_type:
            pop_flash(request)
    response = commit_session(response, session_id)
    start_response(response.status, response.headers)
    return [response.body]


def run() -> None:
    initialize_database()
    with make_server("0.0.0.0", 8000, application) as server:
        print("Music school app is running at http://0.0.0.0:8000")
        server.serve_forever()
