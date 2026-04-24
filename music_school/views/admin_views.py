from __future__ import annotations

from music_school.helpers import e
from music_school.views.layout import render_page


def admin_dashboard(user: dict, flash: str, csrf_token: str, metrics: dict) -> str:
    cards = f"""
    <section class="cards-grid">
        <article class="metric-card">
            <span>Ученики</span>
            <strong>{metrics["students"]}</strong>
        </article>
        <article class="metric-card">
            <span>Преподаватели</span>
            <strong>{metrics["teachers"]}</strong>
        </article>
        <article class="metric-card">
            <span>Средний балл</span>
            <strong>{metrics["average_grade"]}</strong>
        </article>
    </section>
    """
    content = f"""
    {cards}
    <section class="split-grid split-grid-wide">
        <div class="panel">
            <div class="panel-header">
                <h2>Как устроена система</h2>
                <p>Администратор управляет доступом, учебными планами и шаблонами привязок для новых учеников.</p>
            </div>
            <div class="info-list">
                <div class="info-row"><strong>Инвайты</strong><span>Открывают доступ и могут сразу назначить основную специальность.</span></div>
                <div class="info-row"><strong>Планы</strong><span>Добавляют общие дисциплины: сольфеджио, хор, ансамбль и другие.</span></div>
                <div class="info-row"><strong>Пользователи</strong><span>Админ может просматривать связи и удалять лишние аккаунты.</span></div>
            </div>
        </div>
        <section class="panel">
            <div class="panel-header">
                <h2>Посещаемость за год</h2>
                <p>Процент присутствия по всем занятиям в системе.</p>
            </div>
            <div class="chart-bars">
                {"".join(
                    f'<div class="chart-bar"><span>{e(item["month"])}</span><div><i style="height:{item["rate"]}%"></i></div><strong>{item["rate"]}%</strong></div>'
                    for item in metrics["attendance_series"]
                )}
            </div>
        </section>
    </section>
    """
    return render_page(
        "Панель администратора",
        content,
        user=user,
        flash=flash,
        page_class="admin-page",
        body_data={"csrf_token": csrf_token, "subtitle": "Управление доступом, привязками и учебной структурой"},
    )


def users_view(user: dict, flash: str, csrf_token: str, users: list[dict]) -> str:
    rows = "".join(
        f"""
        <tr>
            <td>{e(item["full_name"])}</td>
            <td>{e(item["email"])}</td>
            <td><span class="tag">{e(item["role"])}</span></td>
            <td>{e(item.get("plan_title") or "Без плана")}</td>
            <td>{item["student_links"] if item["role"] == "student" else item["teacher_links"]}</td>
            <td>
                {
                    f'''
                    <form method="post" action="/admin/users/delete" class="inline-form" data-confirm="Удалить пользователя и связанные учебные данные?">
                        <input type="hidden" name="csrf_token" value="{e(csrf_token)}">
                        <input type="hidden" name="user_id" value="{item["id"]}">
                        <button class="ghost-button" type="submit">Удалить</button>
                    </form>
                    '''
                    if item["id"] != user["id"]
                    else '<span class="muted-line">Текущий аккаунт</span>'
                }
            </td>
        </tr>
        """
        for item in users
    )

    content = f"""
    <section class="panel">
        <div class="panel-header">
            <h2>Пользователи</h2>
            <p>Поиск работает прямо на странице, без отдельной загрузки и лишних переходов.</p>
        </div>
        <div class="toolbar">
            <label class="search-field">
                <span>Быстрый поиск</span>
                <input type="search" placeholder="Имя, email или роль" data-filter-input data-filter-target="tbody tr">
            </label>
        </div>
        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        <th>ФИО</th>
                        <th>Email</th>
                        <th>Роль</th>
                        <th>План</th>
                        <th>Связи</th>
                        <th>Действие</th>
                    </tr>
                </thead>
                <tbody>{rows}</tbody>
            </table>
        </div>
    </section>
    """
    return render_page(
        "Пользователи",
        content,
        user=user,
        flash=flash,
        page_class="admin-page",
        body_data={"csrf_token": csrf_token, "subtitle": "Аккаунты, роли и текущие связи в системе"},
    )


def invites_view(
    user: dict,
    flash: str,
    csrf_token: str,
    invites: list[dict],
    plans: list[dict],
    teachers: list[dict],
    subjects: list[dict],
) -> str:
    rows = "".join(
        f"""
        <tr>
            <td>{e(item["code"])}</td>
            <td>{e(item["role"])}</td>
            <td>{e(item.get("plan_title") or "Без плана")}</td>
            <td>{e(item.get("teacher_name") or "-")}</td>
            <td>{e(item.get("subject_name") or "-")}</td>
            <td>{e(item.get("specialization_title") or "-")}</td>
            <td>{e(item["note"])}</td>
            <td>{"Да" if item["is_used"] else "Нет"}</td>
        </tr>
        """
        for item in invites
    )

    plan_options = "".join(f'<option value="{item["id"]}">{e(item["title"])}</option>' for item in plans)
    teacher_options = "".join(
        f'<option value="{item["id"]}">{e(item["full_name"])}</option>' for item in teachers
    )
    subject_options = "".join(
        f'<option value="{item["id"]}">{e(item["name"])}</option>' for item in subjects
    )

    content = f"""
    <section class="split-grid split-grid-wide">
        <div class="panel">
            <div class="panel-header">
                <h2>Создать инвайт</h2>
                <p>Для ученика можно сразу указать основного преподавателя и специальность. Групповые предметы добавятся по плану.</p>
            </div>
            <form method="post" action="/admin/invites/create" class="stack-form" data-role-form>
                <input type="hidden" name="csrf_token" value="{e(csrf_token)}">
                <label>Роль
                    <select name="role" data-role-select>
                        <option value="teacher">Преподаватель</option>
                        <option value="student">Ученик</option>
                    </select>
                </label>
                <label>Учебный план
                    <select name="study_plan_id">
                        <option value="">Без привязки</option>
                        {plan_options}
                    </select>
                </label>
                <div data-student-fields>
                    <label>Основной преподаватель
                        <select name="teacher_id">
                            <option value="">Не назначать</option>
                            {teacher_options}
                        </select>
                    </label>
                    <label>Основной предмет
                        <select name="subject_id">
                            <option value="">Не назначать</option>
                            {subject_options}
                        </select>
                    </label>
                    <label>Название индивидуальной специальности
                        <input name="specialization_title" type="text" placeholder="Например, Специальность: фортепиано">
                    </label>
                </div>
                <label>Комментарий
                    <textarea name="note" rows="4" placeholder="Например, набор 2026 года"></textarea>
                </label>
                <button class="primary-button full-width" type="submit">Сгенерировать код</button>
            </form>
        </div>
        <div class="panel">
            <div class="panel-header">
                <h2>Активные инвайты</h2>
                <p>Таблица помогает быстро проверить, какие коды уже выданы и к чему они привязывают пользователя.</p>
            </div>
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>Код</th>
                            <th>Роль</th>
                            <th>План</th>
                            <th>Преподаватель</th>
                            <th>Предмет</th>
                            <th>Специальность</th>
                            <th>Комментарий</th>
                            <th>Использован</th>
                        </tr>
                    </thead>
                    <tbody>{rows}</tbody>
                </table>
            </div>
        </div>
    </section>
    """
    return render_page(
        "Инвайты",
        content,
        user=user,
        flash=flash,
        page_class="admin-page",
        body_data={"csrf_token": csrf_token, "subtitle": "Выдача доступа и первичных привязок"},
    )


def plans_view(
    user: dict,
    flash: str,
    csrf_token: str,
    plans: list[dict],
    templates: list[dict],
    teachers: list[dict],
    subjects: list[dict],
) -> str:
    plan_cards = "".join(
        f"""
        <article class="plan-card">
            <h3>{e(item["title"])}</h3>
            <p>{e(item["description"])}</p>
        </article>
        """
        for item in plans
    )

    plan_options = "".join(f'<option value="{item["id"]}">{e(item["title"])}</option>' for item in plans)
    teacher_options = "".join(
        f'<option value="{item["id"]}">{e(item["full_name"])}</option>' for item in teachers
    )
    subject_options = "".join(
        f'<option value="{item["id"]}">{e(item["name"])}</option>' for item in subjects
    )
    template_rows = "".join(
        f"""
        <tr>
            <td>{e(item["plan_title"])}</td>
            <td>{e(item["teacher_name"])}</td>
            <td>{e(item["subject_name"])}</td>
            <td>{e(item.get("title") or item["subject_name"])}</td>
            <td>{e("Групповой" if item["education_mode"] == "group" else "Индивидуальный")}</td>
            <td>{e(item.get("group_name") or "-")}</td>
            <td>{e(item.get("weekly_hours") or "-")}</td>
            <td>
                <form method="post" action="/admin/plans/assignments/delete" class="inline-form" data-confirm="Удалить шаблон привязки?">
                    <input type="hidden" name="csrf_token" value="{e(csrf_token)}">
                    <input type="hidden" name="template_id" value="{item["id"]}">
                    <button class="ghost-button" type="submit">Удалить</button>
                </form>
            </td>
        </tr>
        """
        for item in templates
    )

    content = f"""
    <section class="split-grid split-grid-wide">
        <div class="panel">
            <div class="panel-header">
                <h2>Создать учебный план</h2>
                <p>План описывает, какие предметы обычно получает ученик после регистрации.</p>
            </div>
            <form method="post" action="/admin/plans/create" class="stack-form">
                <input type="hidden" name="csrf_token" value="{e(csrf_token)}">
                <label>Название
                    <input name="title" type="text" placeholder="Фортепиано, базовая траектория" required>
                </label>
                <label>Описание
                    <textarea name="description" rows="5" placeholder="Кратко опишите направление, состав дисциплин и особенности" required></textarea>
                </label>
                <button class="primary-button full-width" type="submit">Создать план</button>
            </form>
        </div>
        <div class="panel">
            <div class="panel-header">
                <h2>Действующие планы</h2>
                <p>Используются при генерации инвайтов и автоматическом назначении общих предметов.</p>
            </div>
            <div class="plan-grid">{plan_cards or '<div class="empty-state">Пока нет учебных планов.</div>'}</div>
        </div>
    </section>
    <section class="split-grid split-grid-wide">
        <div class="panel">
            <div class="panel-header">
                <h2>Шаблон привязки плана</h2>
                <p>Добавьте сюда преподавателя и предмет, которые должны автоматически назначаться ученикам этого плана.</p>
            </div>
            <form method="post" action="/admin/plans/assignments/create" class="stack-form">
                <input type="hidden" name="csrf_token" value="{e(csrf_token)}">
                <label>Учебный план
                    <select name="study_plan_id" required>{plan_options}</select>
                </label>
                <label>Преподаватель
                    <select name="teacher_id" required>{teacher_options}</select>
                </label>
                <label>Предмет
                    <select name="subject_id" required>{subject_options}</select>
                </label>
                <label>Название в журнале
                    <input name="title" type="text" placeholder="Например, Ансамбль младшая группа">
                </label>
                <label>Формат обучения
                    <select name="education_mode">
                        <option value="group">Групповой</option>
                        <option value="individual">Индивидуальный</option>
                    </select>
                </label>
                <label>Название группы
                    <input name="group_name" type="text" placeholder="Например, 1 класс, группа А">
                </label>
                <label>Часов в неделю
                    <input name="weekly_hours" type="number" min="0.5" step="0.5" value="1">
                </label>
                <button class="primary-button full-width" type="submit">Добавить шаблон</button>
            </form>
        </div>
        <div class="panel">
            <div class="panel-header">
                <h2>Шаблоны привязок</h2>
                <p>Это основа автоматического распределения по общим и групповым предметам.</p>
            </div>
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>План</th>
                            <th>Преподаватель</th>
                            <th>Предмет</th>
                            <th>Название</th>
                            <th>Формат</th>
                            <th>Группа</th>
                            <th>Часов</th>
                            <th>Действие</th>
                        </tr>
                    </thead>
                    <tbody>{template_rows}</tbody>
                </table>
            </div>
        </div>
    </section>
    """
    return render_page(
        "Учебные планы",
        content,
        user=user,
        flash=flash,
        page_class="admin-page",
        body_data={"csrf_token": csrf_token, "subtitle": "Планы и шаблоны распределения по предметам"},
    )
