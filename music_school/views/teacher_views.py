from __future__ import annotations

from music_school.helpers import e
from music_school.views.layout import render_page


def _spec_option_label(item: dict) -> str:
    mode = "Группа" if item.get("education_mode") == "group" else "Индивидуально"
    extra = f" · {item['group_name']}" if item.get("group_name") else ""
    return f"{item['student_name']} · {item['subject_name']} · {mode}{extra}"


def teacher_dashboard(user: dict, flash: str, csrf_token: str, stats: dict) -> str:
    specializations = "".join(
        f"""
        <article class="spec-card">
            <span class="subject-dot" style="background:{e(item['subject_color'])}"></span>
            <div class="spec-card-copy">
                <h3>{e(item["subject_name"])}</h3>
                <p>{e(item["student_name"])}</p>
                <div class="chip-row">
                    <span class="tag">{'Групповое' if item.get('education_mode') == 'group' else 'Индивидуальное'}</span>
                    {f'<span class="tag tag-soft">{e(item["group_name"])}</span>' if item.get("group_name") else ""}
                </div>
            </div>
        </article>
        """
        for item in stats["specializations"]
    )
    content = f"""
    <section class="cards-grid">
        <article class="metric-card">
            <span>Активные ученики</span>
            <strong>{stats["active_students"]}</strong>
        </article>
        <article class="metric-card">
            <span>Средний балл</span>
            <strong>{stats["average_grade"]}</strong>
        </article>
        <article class="metric-card">
            <span>Предстоящие задания</span>
            <strong>{stats["upcoming_homework"]}</strong>
        </article>
    </section>
    <section class="split-grid split-grid-wide">
        <div class="panel">
            <div class="panel-header">
                <h2>Что можно сделать здесь</h2>
                <p>В этом кабинете вы ведете оценки, отмечаете пропуски и назначаете задания без сложных настроек.</p>
            </div>
            <div class="info-list">
                <div class="info-row"><strong>Журнал</strong><span>Ставьте оценки от 1 до 5, отметку «Н» и двойные оценки вроде 5/4.</span></div>
                <div class="info-row"><strong>Домашние задания</strong><span>Назначайте задание на дату, редактируйте его и сразу ставьте оценку.</span></div>
                <div class="info-row"><strong>Привязки</strong><span>Ученик может быть у вас по специальности и одновременно по общему предмету.</span></div>
            </div>
        </div>
        <div class="panel">
            <div class="panel-header">
                <h2>Мои дисциплины и группы</h2>
                <p>Список всех активных связей «преподаватель - ученик - предмет».</p>
            </div>
            <div class="spec-grid">{specializations}</div>
        </div>
    </section>
    """
    return render_page(
        "Кабинет преподавателя",
        content,
        user=user,
        flash=flash,
        page_class="teacher-page",
        body_data={"csrf_token": csrf_token, "subtitle": "Журнал, оценки, посещаемость и домашние задания"},
    )


def journal_view(user: dict, flash: str, csrf_token: str, specializations: list[dict], initial_month: str) -> str:
    options = "".join(
        f'<option value="{item["id"]}">{e(_spec_option_label(item))}</option>' for item in specializations
    )
    first_id = specializations[0]["id"] if specializations else ""
    content = f"""
    <section class="panel">
        <div class="panel-header">
            <h2>Электронный журнал</h2>
            <p>Выберите ученика и предмет. Таблица загрузится без перезагрузки страницы.</p>
        </div>
        <div class="toolbar toolbar-grid">
            <label>Ученик и предмет
                <select id="journal-specialization">
                    {options}
                </select>
            </label>
            <label>Месяц
                <input id="journal-month" type="month" value="{e(initial_month)}">
            </label>
            <div class="toolbar-actions">
                <button class="ghost-button" type="button" data-shift-month="-1">Предыдущий месяц</button>
                <button class="ghost-button" type="button" data-current-month>Текущий месяц</button>
                <button class="ghost-button" type="button" data-shift-month="1">Следующий месяц</button>
            </div>
        </div>
        <div class="helper-strip">
            <span>Подсказка: допустимы оценки 1-5, «Н» и формат 5/4.</span>
            <span>Если на дату есть домашнее задание, ячейка будет подсвечена.</span>
        </div>
        <div id="journal-root" class="journal-root"></div>
    </section>
    """
    return render_page(
        "Журнал",
        content,
        user=user,
        flash=flash,
        page_class="teacher-journal-page",
        body_data={
            "csrf_token": csrf_token,
            "subtitle": "Оценки и посещаемость по месяцам",
            "specializationId": first_id,
            "month": initial_month,
            "specializations": specializations,
        },
    )


def homework_view(user: dict, flash: str, csrf_token: str, specializations: list[dict], tasks: list[dict]) -> str:
    options = "".join(
        f'<option value="{item["id"]}">{e(_spec_option_label(item))}</option>' for item in specializations
    )
    cards = "".join(
        f"""
        <article class="homework-card" data-filter-item="{e((item['student_name'] + ' ' + item['subject_name'] + ' ' + item['title']).lower())}">
            <div class="homework-head">
                <div class="chip-row">
                    <span class="tag">{e(item["subject_name"])}</span>
                    <span class="tag tag-soft">{e(item["student_name"])}</span>
                </div>
                <span>{e(item["due_date"])}</span>
            </div>
            <h3>{e(item["title"])}</h3>
            <p>{e(item["description"])}</p>
            <div class="homework-foot">
                <span>{'Выполнено учеником' if item.get('student_done') else 'Ожидает выполнения'}</span>
                <form method="post" action="/teacher/homework/grade" class="inline-form compact-form">
                    <input type="hidden" name="csrf_token" value="{e(csrf_token)}">
                    <input type="hidden" name="homework_id" value="{item["id"]}">
                    <input name="grade" value="{e(item['teacher_grade'])}" maxlength="1" placeholder="1-5" inputmode="numeric">
                    <button class="ghost-button" type="submit">Оценить</button>
                </form>
            </div>
            <form method="post" action="/teacher/homework/update" class="stack-form form-section">
                <input type="hidden" name="csrf_token" value="{e(csrf_token)}">
                <input type="hidden" name="homework_id" value="{item["id"]}">
                <label>Связка
                    <select name="specialization_id">{options.replace(f'value="{item["specialization_id"]}"', f'value="{item["specialization_id"]}" selected')}</select>
                </label>
                <label>Дата
                    <input name="due_date" type="date" value="{e(item["due_date"])}" required>
                </label>
                <label>Заголовок
                    <input name="title" type="text" value="{e(item["title"])}" required>
                </label>
                <label>Описание
                    <textarea name="description" rows="4" required>{e(item["description"])}</textarea>
                </label>
                <button class="primary-button" type="submit">Сохранить изменения</button>
            </form>
            <form method="post" action="/teacher/homework/delete" data-confirm="Удалить это домашнее задание?">
                <input type="hidden" name="csrf_token" value="{e(csrf_token)}">
                <input type="hidden" name="homework_id" value="{item["id"]}">
                <button class="danger-button" type="submit">Удалить задание</button>
            </form>
        </article>
        """
        for item in tasks
    )
    content = f"""
    <section class="split-grid split-grid-wide">
        <div class="panel">
            <div class="panel-header">
                <h2>Новое домашнее задание</h2>
                <p>Задание сразу появится в дневнике ученика, а оценка за него будет синхронизироваться с журналом.</p>
            </div>
            <form method="post" action="/teacher/homework/create" class="stack-form">
                <input type="hidden" name="csrf_token" value="{e(csrf_token)}">
                <label>Связка
                    <select name="specialization_id">{options}</select>
                </label>
                <label>Дата
                    <input name="due_date" type="date" required>
                </label>
                <label>Краткое название
                    <input name="title" type="text" placeholder="Гамма соль мажор" required>
                </label>
                <label>Что нужно сделать
                    <textarea name="description" rows="5" placeholder="Опишите задание простыми словами" required></textarea>
                </label>
                <button class="primary-button full-width" type="submit">Назначить задание</button>
            </form>
        </div>
        <div class="panel">
            <div class="panel-header">
                <h2>Актуальные задания</h2>
                <p>Можно быстро найти задание по ученику, предмету или названию и сразу отредактировать его.</p>
            </div>
            <div class="toolbar">
                <label class="search-field">
                    <span>Поиск по заданиям</span>
                    <input type="search" placeholder="Начните вводить имя ученика или название" data-filter-input data-filter-target=".homework-card">
                </label>
            </div>
            <div class="homework-list">{cards or '<div class="empty-state">Пока нет назначенных домашних заданий.</div>'}</div>
        </div>
    </section>
    """
    return render_page(
        "Домашние задания",
        content,
        user=user,
        flash=flash,
        page_class="teacher-homework-page",
        body_data={"csrf_token": csrf_token, "subtitle": "Задания, редактирование и контроль выполнения"},
    )
