from __future__ import annotations

import json

from music_school.helpers import e


def render_page(
    title: str,
    content: str,
    user: dict | None = None,
    flash: str = "",
    page_class: str = "",
    body_data: dict | None = None,
) -> str:
    user_role = user["role"] if user else "guest"

    if user_role == "admin":
        links = [
            ("/admin/dashboard", "Обзор"),
            ("/admin/users", "Пользователи"),
            ("/admin/invites", "Инвайты"),
            ("/admin/plans", "Учебные планы"),
        ]
        role_label = "Администратор"
    elif user_role == "teacher":
        links = [
            ("/teacher/dashboard", "Обзор"),
            ("/teacher/journal", "Журнал"),
            ("/teacher/homework", "Домашние задания"),
        ]
        role_label = "Преподаватель"
    elif user_role == "student":
        links = [
            ("/student/dashboard", "Обзор"),
            ("/student/diary", "Дневник"),
        ]
        role_label = "Ученик"
    else:
        links = []
        role_label = "Гость"

    sidebar = ""
    if user:
        nav_items = "".join(
            f'<a class="sidebar-link" data-nav-link href="{e(path)}"><span>{e(label)}</span></a>'
            for path, label in links
        )
        sidebar = f"""
        <aside class="sidebar">
            <div class="sidebar-top">
                <a class="brand" href="/">
                    <span class="brand-mark">MS</span>
                    <span class="brand-copy">
                        <strong>Music School</strong>
                        <small>Учебный процесс и дневник</small>
                    </span>
                </a>
                <div class="sidebar-section">
                    <div class="sidebar-caption">Навигация</div>
                    <nav class="sidebar-nav">{nav_items}</nav>
                </div>
            </div>
            <div class="sidebar-bottom">
                <div class="sidebar-user">
                    <div class="sidebar-name">{e(user["full_name"])}</div>
                    <div class="sidebar-role">{e(role_label)}</div>
                </div>
                <form method="post" action="/logout">
                    <input type="hidden" name="csrf_token" value="{e(body_data.get('csrf_token', '') if body_data else '')}">
                    <button class="ghost-button full-width" type="submit">Выйти</button>
                </form>
            </div>
        </aside>
        """

    topbar = ""
    if user:
        subtitle = body_data.get("subtitle", "") if body_data else ""
        topbar = f"""
        <header class="topbar">
            <div class="topbar-copy">
                <h1>{e(title)}</h1>
                <p>{e(subtitle)}</p>
            </div>
            <div class="topbar-meta">
                <span class="topbar-chip">{e(role_label)}</span>
                <span class="topbar-chip topbar-chip-strong">{e(user["full_name"])}</span>
            </div>
        </header>
        """

    flash_html = (
        f'<div class="flash" data-flash><span>{e(flash)}</span><button type="button" class="flash-close" data-flash-close>Закрыть</button></div>'
        if flash
        else ""
    )
    body_attr = f" data-page='{e(page_class)}' data-state='{e(json.dumps(body_data or {}, ensure_ascii=False))}'"
    app_shell_class = "app-shell" if user else "guest-shell"
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{e(title)}</title>
    <link rel="stylesheet" href="/static/style.css">
</head>
<body class="{e(page_class)}"{body_attr}>
    <div class="{app_shell_class}">
        {sidebar}
        <main class="main-content">
            <div class="content-shell">
                {topbar}
                {flash_html}
                {content}
            </div>
        </main>
    </div>
    <script src="/static/app.js"></script>
</body>
</html>"""
