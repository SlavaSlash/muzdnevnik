from __future__ import annotations


def portal_context(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {
            "music_user": None,
            "role_label": "Гость",
            "navigation": [],
        }

    role_label = {
        "admin": "Администратор",
        "teacher": "Преподаватель",
        "student": "Ученик",
    }.get(user.role, "Пользователь")

    if user.role == "admin":
        navigation = [
            ("admin_dashboard", "Обзор"),
            ("admin_users", "Пользователи"),
            ("admin_invites", "Инвайты"),
            ("admin_plans", "Учебные планы"),
        ]
    elif user.role == "teacher":
        navigation = [
            ("teacher_dashboard", "Обзор"),
            ("teacher_journal", "Журнал"),
            ("teacher_homework", "Домашние задания"),
        ]
    elif user.role == "student":
        navigation = [
            ("student_dashboard", "Обзор"),
            ("student_diary", "Дневник"),
        ]
    else:
        navigation = []

    return {
        "music_user": user,
        "role_label": role_label,
        "navigation": navigation,
    }
