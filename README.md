# Music School Flow

Django-версия портала музыкальной школы с ролями `admin`, `teacher`, `student`, регистрацией по инвайтам, электронным журналом, домашними заданиями и системой учебных привязок.

## Что уже переведено на Django

- полноценные Django-модели и миграции;
- собственная модель пользователя с ролями;
- стандартная аутентификация Django;
- class-based views и Django forms;
- шаблоны кабинетов администратора, преподавателя и ученика;
- AJAX-эндпоинты для журнала и дневника;
- админка Django для доменных сущностей;
- сидирование демо-данных через management command.

## Запуск

Установите зависимости:

```bash
pip install -r requirements.txt
```

Примените миграции:

```bash
python manage.py migrate
```

Подготовьте демо-данные:

```bash
python manage.py seed_demo_data
```

Запустите проект:

```bash
python app.py
```

Или напрямую через Django:

```bash
python manage.py runserver 0.0.0.0:8000
```

Открыть локально:

```text
http://127.0.0.1:8000
```

Открыть по локальной сети:

```text
http://<ваш-ip>:8000
```

## Демо-аккаунты

- `admin@school.local` / `admin123`
- `teacher@school.local` / `teacher123`
- `student@school.local` / `student123`

## Полезные команды

```bash
python manage.py check
python manage.py createsuperuser
python manage.py seed_demo_data
```

## Примечание по legacy-коду

Старый пакет `music_school/` пока сохранен в репозитории как fallback и источник старой логики, но основной точкой входа и основным приложением теперь является Django-проект `django_music_school` + `school_portal`.
