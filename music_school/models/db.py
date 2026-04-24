from __future__ import annotations

import os
import sqlite3
from datetime import date, timedelta

from music_school.helpers import current_month_key, password_hash


DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "music_school.sqlite3")


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database() -> None:
    connection = get_connection()
    connection.execute("PRAGMA foreign_keys = ON")
    cursor = connection.cursor()
    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS study_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            color TEXT NOT NULL DEFAULT '#2f80ed'
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            avatar TEXT NOT NULL DEFAULT '',
            study_plan_id INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(study_plan_id) REFERENCES study_plans(id)
        );

        CREATE TABLE IF NOT EXISTS invite_codes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            role TEXT NOT NULL,
            study_plan_id INTEGER,
            note TEXT NOT NULL DEFAULT '',
            is_used INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(study_plan_id) REFERENCES study_plans(id)
        );

        CREATE TABLE IF NOT EXISTS study_plan_subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            study_plan_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            FOREIGN KEY(study_plan_id) REFERENCES study_plans(id),
            FOREIGN KEY(subject_id) REFERENCES subjects(id),
            UNIQUE(study_plan_id, subject_id)
        );

        CREATE TABLE IF NOT EXISTS specializations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            FOREIGN KEY(teacher_id) REFERENCES users(id),
            FOREIGN KEY(student_id) REFERENCES users(id),
            FOREIGN KEY(subject_id) REFERENCES subjects(id),
            UNIQUE(teacher_id, student_id, subject_id)
        );

        CREATE TABLE IF NOT EXISTS homework (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            specialization_id INTEGER NOT NULL,
            due_date TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            student_done INTEGER NOT NULL DEFAULT 0,
            teacher_grade TEXT NOT NULL DEFAULT '',
            FOREIGN KEY(specialization_id) REFERENCES specializations(id)
        );
        """
    )
    ensure_invite_columns(connection)
    ensure_specialization_columns(connection)
    create_plan_assignment_templates_table(connection)
    migrate_journal_entries(connection)
    seed_if_needed(connection)
    bootstrap_plan_templates_from_existing_data(connection)
    bootstrap_student_invites_from_templates(connection)
    reconcile_homework_grade_entries(connection)
    connection.commit()
    connection.close()


def ensure_invite_columns(connection: sqlite3.Connection) -> None:
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(invite_codes)").fetchall()}
    if "teacher_id" not in columns:
        connection.execute("ALTER TABLE invite_codes ADD COLUMN teacher_id INTEGER")
    if "subject_id" not in columns:
        connection.execute("ALTER TABLE invite_codes ADD COLUMN subject_id INTEGER")
    if "specialization_title" not in columns:
        connection.execute("ALTER TABLE invite_codes ADD COLUMN specialization_title TEXT NOT NULL DEFAULT ''")


def ensure_specialization_columns(connection: sqlite3.Connection) -> None:
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(specializations)").fetchall()}
    if "education_mode" not in columns:
        connection.execute("ALTER TABLE specializations ADD COLUMN education_mode TEXT NOT NULL DEFAULT 'individual'")
    if "group_name" not in columns:
        connection.execute("ALTER TABLE specializations ADD COLUMN group_name TEXT NOT NULL DEFAULT ''")
    if "weekly_hours" not in columns:
        connection.execute("ALTER TABLE specializations ADD COLUMN weekly_hours REAL NOT NULL DEFAULT 1")


def create_plan_assignment_templates_table(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS study_plan_assignment_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            study_plan_id INTEGER NOT NULL,
            teacher_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            education_mode TEXT NOT NULL DEFAULT 'group',
            group_name TEXT NOT NULL DEFAULT '',
            weekly_hours REAL NOT NULL DEFAULT 1,
            FOREIGN KEY(study_plan_id) REFERENCES study_plans(id),
            FOREIGN KEY(teacher_id) REFERENCES users(id),
            FOREIGN KEY(subject_id) REFERENCES subjects(id)
        );
        """
    )


def create_journal_entries_table(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            specialization_id INTEGER NOT NULL,
            lesson_date TEXT NOT NULL,
            slot INTEGER NOT NULL DEFAULT 1,
            mark TEXT NOT NULL,
            entry_type TEXT NOT NULL DEFAULT 'grade',
            source_type TEXT NOT NULL DEFAULT 'journal',
            homework_id INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(specialization_id) REFERENCES specializations(id),
            FOREIGN KEY(homework_id) REFERENCES homework(id),
            UNIQUE(specialization_id, lesson_date, slot)
        );

        CREATE UNIQUE INDEX IF NOT EXISTS idx_journal_entries_homework
        ON journal_entries(homework_id)
        WHERE homework_id IS NOT NULL;
        """
    )


def migrate_journal_entries(connection: sqlite3.Connection) -> None:
    table_exists = connection.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table' AND name = 'journal_entries'
        """
    ).fetchone()
    if not table_exists:
        create_journal_entries_table(connection)
        return

    columns = {row["name"] for row in connection.execute("PRAGMA table_info(journal_entries)").fetchall()}
    if {"slot", "source_type", "homework_id"}.issubset(columns):
        create_journal_entries_table(connection)
        return

    connection.execute("ALTER TABLE journal_entries RENAME TO journal_entries_legacy")
    create_journal_entries_table(connection)
    legacy_rows = connection.execute(
        """
        SELECT specialization_id, lesson_date, mark, entry_type, created_at
        FROM journal_entries_legacy
        ORDER BY lesson_date, id
        """
    ).fetchall()
    for row in legacy_rows:
        connection.execute(
            """
            INSERT INTO journal_entries(
                specialization_id,
                lesson_date,
                slot,
                mark,
                entry_type,
                source_type,
                homework_id,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["specialization_id"],
                row["lesson_date"],
                1,
                row["mark"],
                row["entry_type"],
                "journal",
                None,
                row["created_at"],
            ),
        )
    connection.execute("DROP TABLE journal_entries_legacy")


def bootstrap_plan_templates_from_existing_data(connection: sqlite3.Connection) -> None:
    amount = connection.execute(
        "SELECT COUNT(*) AS amount FROM study_plan_assignment_templates"
    ).fetchone()["amount"]
    if amount:
        return

    rows = connection.execute(
        """
        SELECT DISTINCT
            students.study_plan_id AS study_plan_id,
            specializations.teacher_id,
            specializations.subject_id,
            subjects.name AS subject_name
        FROM specializations
        JOIN users AS students ON students.id = specializations.student_id
        JOIN subjects ON subjects.id = specializations.subject_id
        WHERE students.study_plan_id IS NOT NULL
        ORDER BY students.study_plan_id, subjects.name
        """
    ).fetchall()
    for row in rows:
        subject_name = row["subject_name"].lower()
        if any(word in subject_name for word in ("сольфеджио", "хор", "ансамб", "общее")):
            education_mode = "group"
            group_name = row["subject_name"]
            title = f"{row['subject_name']} · общая группа"
            weekly_hours = 1
        else:
            education_mode = "individual"
            group_name = ""
            title = f"{row['subject_name']} · индивидуально"
            weekly_hours = 2
        connection.execute(
            """
            INSERT INTO study_plan_assignment_templates(
                study_plan_id,
                teacher_id,
                subject_id,
                title,
                education_mode,
                group_name,
                weekly_hours
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["study_plan_id"],
                row["teacher_id"],
                row["subject_id"],
                title,
                education_mode,
                group_name,
                weekly_hours,
            ),
        )


def bootstrap_student_invites_from_templates(connection: sqlite3.Connection) -> None:
    rows = connection.execute(
        """
        SELECT id, study_plan_id
        FROM invite_codes
        WHERE role = 'student' AND teacher_id IS NULL AND subject_id IS NULL
        """
    ).fetchall()
    for invite in rows:
        template = connection.execute(
            """
            SELECT teacher_id, subject_id, title
            FROM study_plan_assignment_templates
            WHERE study_plan_id = ? AND education_mode = 'individual'
            ORDER BY id
            LIMIT 1
            """,
            (invite["study_plan_id"],),
        ).fetchone()
        if not template:
            continue
        connection.execute(
            """
            UPDATE invite_codes
            SET teacher_id = ?, subject_id = ?, specialization_title = ?
            WHERE id = ?
            """,
            (template["teacher_id"], template["subject_id"], template["title"], invite["id"]),
        )


def reconcile_homework_grade_entries(connection: sqlite3.Connection) -> None:
    homework_rows = connection.execute(
        """
        SELECT id, specialization_id, due_date, teacher_grade
        FROM homework
        ORDER BY specialization_id, due_date, id
        """
    ).fetchall()
    for homework in homework_rows:
        homework_id = homework["id"]
        specialization_id = homework["specialization_id"]
        due_date = homework["due_date"]
        grade = (homework["teacher_grade"] or "").strip()

        if not grade:
            connection.execute("DELETE FROM journal_entries WHERE homework_id = ?", (homework_id,))
            continue

        existing = connection.execute(
            """
            SELECT id
            FROM journal_entries
            WHERE homework_id = ?
            """,
            (homework_id,),
        ).fetchone()

        if existing:
            connection.execute(
                """
                UPDATE journal_entries
                SET specialization_id = ?,
                    lesson_date = ?,
                    mark = ?,
                    entry_type = 'grade',
                    source_type = 'homework'
                WHERE homework_id = ?
                """,
                (specialization_id, due_date, grade, homework_id),
            )
        else:
            slot_row = connection.execute(
                """
                SELECT COUNT(*) AS amount
                FROM journal_entries
                WHERE specialization_id = ? AND lesson_date = ?
                """,
                (specialization_id, due_date),
            ).fetchone()
            connection.execute(
                """
                INSERT INTO journal_entries(
                    specialization_id,
                    lesson_date,
                    slot,
                    mark,
                    entry_type,
                    source_type,
                    homework_id
                )
                VALUES (?, ?, ?, ?, 'grade', 'homework', ?)
                """,
                (specialization_id, due_date, slot_row["amount"] + 1, grade, homework_id),
            )

        rows = connection.execute(
            """
            SELECT id
            FROM journal_entries
            WHERE specialization_id = ? AND lesson_date = ?
            ORDER BY CASE WHEN source_type = 'journal' THEN 0 ELSE 1 END, slot, id
            """,
            (specialization_id, due_date),
        ).fetchall()
        for index, row in enumerate(rows, start=1):
            connection.execute("UPDATE journal_entries SET slot = ? WHERE id = ?", (index, row["id"]))


def seed_if_needed(connection: sqlite3.Connection) -> None:
    cursor = connection.execute("SELECT COUNT(*) AS amount FROM users")
    if cursor.fetchone()["amount"]:
        return

    cursor = connection.cursor()
    cursor.execute(
        "INSERT INTO study_plans(title, description) VALUES (?, ?)",
        (
            "Фортепиано. Базовый трек",
            "Индивидуальная специальность плюс общие предметы: сольфеджио, хор и ансамбль.",
        ),
    )
    plan_id = cursor.lastrowid

    subjects = [
        ("Фортепиано", "#2f80ed"),
        ("Сольфеджио", "#56ccf2"),
        ("Хор", "#7c3aed"),
        ("Ансамбль", "#10b981"),
        ("Общее фортепиано", "#f59e0b"),
    ]
    subject_ids: dict[str, int] = {}
    for name, color in subjects:
        cursor.execute("INSERT INTO subjects(name, color) VALUES (?, ?)", (name, color))
        subject_ids[name] = cursor.lastrowid
        cursor.execute(
            "INSERT OR IGNORE INTO study_plan_subjects(study_plan_id, subject_id) VALUES (?, ?)",
            (plan_id, cursor.lastrowid),
        )

    users = [
        ("Администратор школы", "admin@school.local", "admin123", "admin", None),
        ("Марина Власова", "teacher@school.local", "teacher123", "teacher", None),
        ("Илья Смирнов", "student@school.local", "student123", "student", plan_id),
    ]
    user_ids: dict[str, int] = {}
    for full_name, email, password, role, linked_plan in users:
        cursor.execute(
            """
            INSERT INTO users(full_name, email, password_hash, role, study_plan_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            (full_name, email, password_hash(password), role, linked_plan),
        )
        user_ids[email] = cursor.lastrowid

    cursor.executemany(
        """
        INSERT INTO study_plan_assignment_templates(
            study_plan_id,
            teacher_id,
            subject_id,
            title,
            education_mode,
            group_name,
            weekly_hours
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                plan_id,
                user_ids["teacher@school.local"],
                subject_ids["Сольфеджио"],
                "Сольфеджио · общая группа",
                "group",
                "Сольфеджио. Младшая группа",
                2,
            ),
            (
                plan_id,
                user_ids["teacher@school.local"],
                subject_ids["Хор"],
                "Хор · концертный состав",
                "group",
                "Концертный хор",
                1,
            ),
            (
                plan_id,
                user_ids["teacher@school.local"],
                subject_ids["Ансамбль"],
                "Ансамбль · группа А",
                "group",
                "Ансамбль А",
                1,
            ),
        ],
    )

    cursor.executemany(
        """
        INSERT INTO invite_codes(
            code,
            role,
            study_plan_id,
            note,
            teacher_id,
            subject_id,
            specialization_title
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            ("TEACHER-2026-MUSIC", "teacher", None, "Для новых преподавателей", None, None, ""),
            (
                "STUDENT-PIANO-2026",
                "student",
                plan_id,
                "Индивидуальное фортепиано + общие предметы по плану",
                user_ids["teacher@school.local"],
                subject_ids["Фортепиано"],
                "Фортепиано · индивидуальная специальность",
            ),
        ],
    )

    specializations = [
        (
            user_ids["teacher@school.local"],
            user_ids["student@school.local"],
            subject_ids["Фортепиано"],
            "Фортепиано · индивидуальная специальность",
            "individual",
            "",
            2,
        ),
        (
            user_ids["teacher@school.local"],
            user_ids["student@school.local"],
            subject_ids["Сольфеджио"],
            "Сольфеджио · общая группа",
            "group",
            "Сольфеджио. Младшая группа",
            2,
        ),
        (
            user_ids["teacher@school.local"],
            user_ids["student@school.local"],
            subject_ids["Ансамбль"],
            "Ансамбль · группа А",
            "group",
            "Ансамбль А",
            1,
        ),
    ]
    specialization_ids: list[int] = []
    for teacher_id, student_id, subject_id, title, mode, group_name, weekly_hours in specializations:
        cursor.execute(
            """
            INSERT INTO specializations(
                teacher_id,
                student_id,
                subject_id,
                title,
                education_mode,
                group_name,
                weekly_hours
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (teacher_id, student_id, subject_id, title, mode, group_name, weekly_hours),
        )
        specialization_ids.append(cursor.lastrowid)

    homework_rows = [
        (
            specialization_ids[0],
            (date.today() - timedelta(days=3)).isoformat(),
            "Этюд Черни",
            "Отработать ровность шестнадцатых и контроль кисти в темпе 76.",
            1,
            "5",
        ),
        (
            specialization_ids[0],
            (date.today() + timedelta(days=2)).isoformat(),
            "Пьеса Кабалевского",
            "Разобрать первую страницу, отметить аппликатуру и сыграть под метроном.",
            0,
            "",
        ),
        (
            specialization_ids[1],
            (date.today() + timedelta(days=4)).isoformat(),
            "Интервалы на слух",
            "Повторить чистые и большие интервалы, заполнить карточку-схему.",
            0,
            "",
        ),
    ]
    homework_ids: list[int] = []
    for homework_row in homework_rows:
        cursor.execute(
            """
            INSERT INTO homework(specialization_id, due_date, title, description, student_done, teacher_grade)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            homework_row,
        )
        homework_ids.append(cursor.lastrowid)

    month_key = current_month_key()
    first_day = date.fromisoformat(f"{month_key}-01")
    journal_rows = [
        (specialization_ids[0], (first_day + timedelta(days=1)).isoformat(), 1, "5", "grade", "journal", None),
        (specialization_ids[0], (first_day + timedelta(days=1)).isoformat(), 2, "4", "grade", "journal", None),
        (specialization_ids[0], (first_day + timedelta(days=8)).isoformat(), 1, "5", "grade", "journal", None),
        (specialization_ids[0], (first_day + timedelta(days=15)).isoformat(), 1, "Н", "absence", "journal", None),
        (specialization_ids[0], homework_rows[0][1], 1, "4", "grade", "journal", None),
        (specialization_ids[0], homework_rows[0][1], 2, "5", "grade", "homework", homework_ids[0]),
        (specialization_ids[1], (first_day + timedelta(days=2)).isoformat(), 1, "5", "grade", "journal", None),
        (specialization_ids[1], (first_day + timedelta(days=9)).isoformat(), 1, "4", "grade", "journal", None),
        (specialization_ids[1], (first_day + timedelta(days=16)).isoformat(), 1, "5", "grade", "journal", None),
        (specialization_ids[2], (first_day + timedelta(days=20)).isoformat(), 1, "5", "grade", "journal", None),
    ]
    cursor.executemany(
        """
        INSERT INTO journal_entries(
            specialization_id,
            lesson_date,
            slot,
            mark,
            entry_type,
            source_type,
            homework_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        journal_rows,
    )
