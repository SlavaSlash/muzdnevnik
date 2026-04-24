from __future__ import annotations

from music_school.helpers import e, today_iso
from music_school.views.layout import render_page


def _subject_caption(item: dict) -> str:
    mode = "Групповой предмет" if item.get("education_mode") == "group" else "Индивидуальный предмет"
    if item.get("group_name"):
        return f"{mode} · {item['group_name']}"
    return mode


def student_dashboard(user: dict, flash: str, csrf_token: str, stats: dict) -> str:
    progress_bars = "".join(
        f"""
        <div class="progress-row">
            <span>{e(item["subject"])}</span>
            <div class="progress-track"><i style="width:{min(max(item['average'] * 20, 8), 100)}%; background:{e(item['color'])}"></i></div>
            <strong>{item["average"]}</strong>
        </div>
        """
        for item in stats["progress"]
    )
    subject_cards = "".join(
        f"""
        <article class="spec-card">
            <span class="subject-dot" style="background:{e(item['subject_color'])}"></span>
            <div class="spec-card-copy">
                <h3>{e(item["subject_name"])}</h3>
                <p>{e(item["teacher_name"])}</p>
                <span class="muted-line">{e(_subject_caption(item))}</span>
            </div>
        </article>
        """
        for item in stats["specializations"]
    )
    content = f"""
    <section class="cards-grid">
        <article class="metric-card">
            <span>Ожидают выполнения</span>
            <strong>{stats["pending_homework"]}</strong>
        </article>
        <article class="metric-card">
            <span>Выполнено</span>
            <strong>{stats["done_homework"]}</strong>
        </article>
        <article class="metric-card">
            <span>Предметов</span>
            <strong>{len(stats["specializations"])}</strong>
        </article>
    </section>
    <section class="split-grid split-grid-wide">
        <div class="panel">
            <div class="panel-header">
                <h2>Мой прогресс</h2>
                <p>Средний балл по предметам считается автоматически по журналу преподавателей.</p>
            </div>
            <div class="progress-block">{progress_bars or '<div class="empty-state">Пока нет оценок для расчета прогресса.</div>'}</div>
        </div>
        <div class="panel">
            <div class="panel-header">
                <h2>Мои предметы</h2>
                <p>Здесь показаны все действующие дисциплины, включая индивидуальные и групповые.</p>
            </div>
            <div class="spec-grid">{subject_cards}</div>
        </div>
    </section>
    """
    return render_page(
        "Личный кабинет ученика",
        content,
        user=user,
        flash=flash,
        page_class="student-page",
        body_data={"csrf_token": csrf_token, "subtitle": "Дневник, домашние задания, оценки и прогресс"},
    )


def diary_view(user: dict, flash: str, csrf_token: str, specializations: list[dict]) -> str:
    options = "".join(
        f'<option value="{item["id"]}">{e(item["subject_name"])} · {e(item["teacher_name"])} · {e(_subject_caption(item))}</option>'
        for item in specializations
    )
    first_id = specializations[0]["id"] if specializations else ""
    today = today_iso()
    content = f"""
    <section class="panel">
        <div class="panel-header">
            <h2>Дневник заданий</h2>
            <p>Выберите предмет и неделю. Здесь показываются задания, отметка о выполнении и связанные оценки.</p>
        </div>
        <div class="toolbar toolbar-grid">
            <label>Предмет
                <select id="diary-specialization">
                    {options}
                </select>
            </label>
            <label>Дата внутри недели
                <input id="diary-week" type="date" value="{today}">
            </label>
            <div class="toolbar-actions">
                <button class="ghost-button" type="button" data-shift-week="-7">Предыдущая неделя</button>
                <button class="ghost-button" type="button" data-current-week>Текущая неделя</button>
                <button class="ghost-button" type="button" data-shift-week="7">Следующая неделя</button>
            </div>
        </div>
        <div class="helper-strip">
            <span>Если преподаватель поставил оценку за домашнее задание, она появится здесь автоматически.</span>
            <span>Кнопкой можно отметить, что задание выполнено.</span>
        </div>
        <div id="diary-root" class="diary-root"></div>
    </section>
    """
    return render_page(
        "Дневник",
        content,
        user=user,
        flash=flash,
        page_class="student-diary-page",
        body_data={
            "csrf_token": csrf_token,
            "subtitle": "Актуальные задания по неделям",
            "specializationId": first_id,
            "week": today,
            "specializations": specializations,
        },
    )
