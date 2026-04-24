from __future__ import annotations

from music_school.helpers import e
from music_school.views.layout import render_page


def login_view(flash: str, csrf_token: str) -> str:
    content = f"""
    <section class="auth-hero">
        <div class="auth-card auth-card-large">
            <span class="eyebrow">Музыкальная школа</span>
            <h1>Понятная цифровая среда для журнала, оценок и домашних заданий</h1>
            <p>
                В системе есть отдельные кабинеты для администратора, преподавателя и ученика.
                Учебные связи, журнал, задания и дневник уже встроены в один общий процесс.
            </p>
            <div class="auth-feature-list">
                <div class="mini-stat">
                    <strong>1</strong>
                    <span>Вход для всех ролей в одном месте</span>
                </div>
                <div class="mini-stat">
                    <strong>2</strong>
                    <span>Индивидуальные и групповые предметы в одной системе</span>
                </div>
                <div class="mini-stat">
                    <strong>3</strong>
                    <span>Журнал и дневник синхронизируются автоматически</span>
                </div>
            </div>
            <div class="demo-box">
                <div><strong>Администратор:</strong> admin@school.local / admin123</div>
                <div><strong>Преподаватель:</strong> teacher@school.local / teacher123</div>
                <div><strong>Ученик:</strong> student@school.local / student123</div>
            </div>
        </div>
        <div class="auth-card">
            <h2>Вход в систему</h2>
            <p class="panel-note">Введите email и пароль. После входа система сама откроет нужный кабинет.</p>
            <form method="post" action="/login" class="stack-form">
                <input type="hidden" name="csrf_token" value="{e(csrf_token)}">
                <label>Email
                    <input name="email" type="email" placeholder="teacher@school.local" autocomplete="username" required>
                </label>
                <label>Пароль
                    <input name="password" type="password" placeholder="Введите пароль" autocomplete="current-password" required>
                </label>
                <button class="primary-button full-width" type="submit">Войти</button>
            </form>
            <p class="muted-line auth-link-row">Нет аккаунта? <a href="/register">Зарегистрироваться по инвайт-коду</a></p>
        </div>
    </section>
    """
    return render_page("Вход", content, flash=flash, page_class="guest-page")


def register_view(flash: str, csrf_token: str) -> str:
    content = f"""
    <section class="auth-hero">
        <div class="auth-card auth-card-large">
            <span class="eyebrow">Регистрация по приглашению</span>
            <h1>Доступ в систему выдает школа, чтобы роли и привязки создались автоматически</h1>
            <p>
                Инвайт определяет роль пользователя. Для ученика он может сразу задать основную специальность,
                а общие и групповые предметы добавятся из учебного плана.
            </p>
            <div class="auth-feature-list">
                <div class="mini-stat">
                    <strong>Роль</strong>
                    <span>Назначается заранее, вручную выбирать не нужно</span>
                </div>
                <div class="mini-stat">
                    <strong>План</strong>
                    <span>Групповые предметы подтягиваются автоматически</span>
                </div>
                <div class="mini-stat">
                    <strong>Связи</strong>
                    <span>После регистрации ученик сразу появляется у нужных преподавателей</span>
                </div>
            </div>
        </div>
        <div class="auth-card">
            <h2>Создание аккаунта</h2>
            <p class="panel-note">Подготовьте инвайт-код и заполните данные без сокращений.</p>
            <form method="post" action="/register" class="stack-form">
                <input type="hidden" name="csrf_token" value="{e(csrf_token)}">
                <label>ФИО
                    <input name="full_name" type="text" placeholder="Иван Петров" autocomplete="name" required>
                </label>
                <label>Email
                    <input name="email" type="email" placeholder="student@example.com" autocomplete="email" required>
                </label>
                <label>Пароль
                    <input name="password" type="password" placeholder="Придумайте пароль" autocomplete="new-password" required>
                </label>
                <label>Инвайт-код
                    <input name="invite_code" type="text" placeholder="STU-ABCDEFGH" required>
                </label>
                <button class="primary-button full-width" type="submit">Создать аккаунт</button>
            </form>
            <p class="muted-line auth-link-row"><a href="/login">Вернуться ко входу</a></p>
        </div>
    </section>
    """
    return render_page("Регистрация", content, flash=flash, page_class="guest-page")
