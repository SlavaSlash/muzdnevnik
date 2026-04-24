from __future__ import annotations

import secrets
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import mean

from music_school.helpers import current_month_key
from music_school.models.db import get_connection


VALID_MARKS = {"1", "2", "3", "4", "5", "Н"}
NUMERIC_MARKS = {"1", "2", "3", "4", "5"}


def row_to_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row else None


def split_mark_value(raw_value: str) -> list[str]:
    value = raw_value.strip().upper()
    if not value:
        return []
    return [token.strip() for token in value.split("/") if token.strip()]


def validate_mark_value(raw_value: str, allow_double: bool = True) -> tuple[bool, str]:
    tokens = split_mark_value(raw_value)
    if not tokens:
        return True, ""
    if len(tokens) > (2 if allow_double else 1):
        return False, "too_many"
    if any(token not in VALID_MARKS for token in tokens):
        return False, "invalid"
    if "Н" in tokens and len(tokens) > 1:
        return False, "absence_mix"
    return True, ""


def numeric_values_from_entries(entries: list[dict]) -> list[int]:
    return [int(entry["mark"]) for entry in entries if entry["mark"] in NUMERIC_MARKS]


def format_day_entries(entries: list[dict]) -> str:
    ordered = sorted(entries, key=lambda item: (item["slot"], item["id"]))
    return "/".join(entry["mark"] for entry in ordered)


def build_day_groups(entries: list[dict]) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for entry in entries:
        grouped[entry["lesson_date"]].append(entry)
    return grouped


def normalize_day_slots(connection: sqlite3.Connection, specialization_id: int, lesson_date: str) -> None:
    rows = connection.execute(
        """
        SELECT id, source_type
        FROM journal_entries
        WHERE specialization_id = ? AND lesson_date = ?
        ORDER BY CASE WHEN source_type = 'journal' THEN 0 ELSE 1 END, slot, id
        """,
        (specialization_id, lesson_date),
    ).fetchall()
    for index, row in enumerate(rows, start=1):
        connection.execute("UPDATE journal_entries SET slot = ? WHERE id = ?", (index, row["id"]))


def sync_homework_journal_entry(connection: sqlite3.Connection, homework_id: int) -> None:
    homework = connection.execute(
        """
        SELECT id, specialization_id, due_date, teacher_grade
        FROM homework
        WHERE id = ?
        """,
        (homework_id,),
    ).fetchone()
    if not homework:
        return

    previous_entry = connection.execute(
        """
        SELECT specialization_id, lesson_date
        FROM journal_entries
        WHERE homework_id = ?
        """,
        (homework_id,),
    ).fetchone()
    if previous_entry:
        connection.execute("DELETE FROM journal_entries WHERE homework_id = ?", (homework_id,))
        normalize_day_slots(connection, previous_entry["specialization_id"], previous_entry["lesson_date"])

    grade = (homework["teacher_grade"] or "").strip()
    if not grade:
        return

    slot_row = connection.execute(
        """
        SELECT COUNT(*) AS amount
        FROM journal_entries
        WHERE specialization_id = ? AND lesson_date = ?
        """,
        (homework["specialization_id"], homework["due_date"]),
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
        (
            homework["specialization_id"],
            homework["due_date"],
            slot_row["amount"] + 1,
            grade,
            homework_id,
        ),
    )
    normalize_day_slots(connection, homework["specialization_id"], homework["due_date"])


def get_user_by_id(user_id: int | None) -> dict | None:
    if not user_id:
        return None
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return row_to_dict(row)


def get_user_by_email(email: str) -> dict | None:
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM users WHERE email = ?", (email.lower(),)).fetchone()
    return row_to_dict(row)


def get_invite_by_code(code: str) -> dict | None:
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM invite_codes WHERE code = ?", (code.strip(),)).fetchone()
    return row_to_dict(row)


def list_teachers() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, full_name, email
            FROM users
            WHERE role = 'teacher'
            ORDER BY full_name
            """
        ).fetchall()
    return [dict(row) for row in rows]


def list_subjects() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, name, color
            FROM subjects
            ORDER BY name
            """
        ).fetchall()
    return [dict(row) for row in rows]


def list_plan_assignment_templates() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                study_plan_assignment_templates.*,
                study_plans.title AS plan_title,
                subjects.name AS subject_name,
                users.full_name AS teacher_name
            FROM study_plan_assignment_templates
            JOIN study_plans ON study_plans.id = study_plan_assignment_templates.study_plan_id
            JOIN subjects ON subjects.id = study_plan_assignment_templates.subject_id
            JOIN users ON users.id = study_plan_assignment_templates.teacher_id
            ORDER BY study_plans.title, study_plan_assignment_templates.education_mode, subjects.name
            """
        ).fetchall()
    return [dict(row) for row in rows]


def create_plan_assignment_template(
    study_plan_id: int,
    teacher_id: int,
    subject_id: int,
    title: str,
    education_mode: str,
    group_name: str,
    weekly_hours: str,
) -> None:
    with get_connection() as connection:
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
                study_plan_id,
                teacher_id,
                subject_id,
                title.strip(),
                education_mode,
                group_name.strip(),
                float(weekly_hours or 1),
            ),
        )
        connection.commit()


def delete_plan_assignment_template(template_id: int) -> bool:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id FROM study_plan_assignment_templates WHERE id = ?",
            (template_id,),
        ).fetchone()
        if not row:
            return False
        connection.execute("DELETE FROM study_plan_assignment_templates WHERE id = ?", (template_id,))
        connection.commit()
    return True


def resolve_teacher_for_subject(connection: sqlite3.Connection, subject_id: int) -> dict | None:
    row = connection.execute(
        """
        SELECT
            users.id,
            users.full_name
        FROM users
        LEFT JOIN specializations
            ON specializations.teacher_id = users.id
           AND specializations.subject_id = ?
        WHERE users.role = 'teacher'
        GROUP BY users.id, users.full_name
        ORDER BY COUNT(specializations.id) DESC, users.id ASC
        LIMIT 1
        """,
        (subject_id,),
    ).fetchone()
    return dict(row) if row else None


def attach_student_to_plan_subjects(connection: sqlite3.Connection, student_id: int, study_plan_id: int | None) -> None:
    if not study_plan_id:
        return
    subject_rows = connection.execute(
        """
        SELECT subjects.id, subjects.name
        FROM study_plan_subjects
        JOIN subjects ON subjects.id = study_plan_subjects.subject_id
        WHERE study_plan_subjects.study_plan_id = ?
        ORDER BY subjects.name
        """,
        (study_plan_id,),
    ).fetchall()
    for subject in subject_rows:
        teacher = resolve_teacher_for_subject(connection, subject["id"])
        if not teacher:
            continue
        connection.execute(
            """
            INSERT OR IGNORE INTO specializations(
                teacher_id,
                student_id,
                subject_id,
                title,
                education_mode,
                group_name,
                weekly_hours
            )
            VALUES (?, ?, ?, ?, 'individual', '', 1)
            """,
            (
                teacher["id"],
                student_id,
                subject["id"],
                f"Автоматическая привязка: {subject['name']}",
            ),
        )


def attach_student_from_invite_primary(connection: sqlite3.Connection, student_id: int, invite: dict) -> None:
    teacher_id = invite.get("teacher_id")
    subject_id = invite.get("subject_id")
    if not teacher_id or not subject_id:
        return
    title = (invite.get("specialization_title") or "").strip() or "Индивидуальная специальность"
    connection.execute(
        """
        INSERT OR IGNORE INTO specializations(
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
        (
            teacher_id,
            student_id,
            subject_id,
            title,
            "individual",
            "",
            1,
        ),
    )


def attach_student_from_plan_templates(connection: sqlite3.Connection, student_id: int, study_plan_id: int | None) -> bool:
    if not study_plan_id:
        return False
    rows = connection.execute(
        """
        SELECT *
        FROM study_plan_assignment_templates
        WHERE study_plan_id = ?
        ORDER BY education_mode, subject_id, id
        """,
        (study_plan_id,),
    ).fetchall()
    if not rows:
        return False
    for row in rows:
        item = dict(row)
        connection.execute(
            """
            INSERT OR IGNORE INTO specializations(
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
            (
                item["teacher_id"],
                student_id,
                item["subject_id"],
                item["title"],
                item["education_mode"],
                item["group_name"],
                item["weekly_hours"],
            ),
        )
    return True


def create_user_from_invite(full_name: str, email: str, password_hash: str, invite: dict) -> int:
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO users(full_name, email, password_hash, role, study_plan_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            (full_name, email.lower(), password_hash, invite["role"], invite["study_plan_id"]),
        )
        user_id = cursor.lastrowid
        if invite["role"] == "student":
            attach_student_from_invite_primary(connection, user_id, invite)
            attached = attach_student_from_plan_templates(connection, user_id, invite["study_plan_id"])
            if not attached:
                attach_student_to_plan_subjects(connection, user_id, invite["study_plan_id"])
        connection.execute("UPDATE invite_codes SET is_used = 1 WHERE id = ?", (invite["id"],))
        connection.commit()
    return user_id


def list_users() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                users.*,
                study_plans.title AS plan_title,
                COUNT(DISTINCT student_specs.id) AS student_links,
                COUNT(DISTINCT teacher_specs.id) AS teacher_links
            FROM users
            LEFT JOIN study_plans ON study_plans.id = users.study_plan_id
            LEFT JOIN specializations AS student_specs ON student_specs.student_id = users.id
            LEFT JOIN specializations AS teacher_specs ON teacher_specs.teacher_id = users.id
            GROUP BY users.id, study_plans.title
            ORDER BY users.role, users.full_name
            """
        ).fetchall()
    return [dict(row) for row in rows]


def delete_user(user_id: int, current_admin_id: int) -> tuple[bool, str]:
    if user_id == current_admin_id:
        return False, "self_delete"
    with get_connection() as connection:
        target = connection.execute("SELECT id, role FROM users WHERE id = ?", (user_id,)).fetchone()
        if not target:
            return False, "not_found"

        specialization_rows = connection.execute(
            """
            SELECT id
            FROM specializations
            WHERE teacher_id = ? OR student_id = ?
            """,
            (user_id, user_id),
        ).fetchall()
        specialization_ids = [row["id"] for row in specialization_rows]
        if specialization_ids:
            placeholders = ", ".join("?" for _ in specialization_ids)
            connection.execute(
                f"DELETE FROM journal_entries WHERE specialization_id IN ({placeholders})",
                specialization_ids,
            )
            connection.execute(
                f"DELETE FROM homework WHERE specialization_id IN ({placeholders})",
                specialization_ids,
            )
            connection.execute(
                f"DELETE FROM specializations WHERE id IN ({placeholders})",
                specialization_ids,
            )

        if target["role"] == "teacher":
            connection.execute(
                "DELETE FROM study_plan_assignment_templates WHERE teacher_id = ?",
                (user_id,),
            )
            connection.execute(
                "DELETE FROM invite_codes WHERE teacher_id = ? AND is_used = 0",
                (user_id,),
            )
            connection.execute(
                """
                UPDATE invite_codes
                SET teacher_id = NULL
                WHERE teacher_id = ? AND is_used = 1
                """,
                (user_id,),
            )

        connection.execute("DELETE FROM users WHERE id = ?", (user_id,))
        connection.commit()
    return True, ""


def list_invites() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                invite_codes.*,
                study_plans.title AS plan_title,
                users.full_name AS teacher_name,
                subjects.name AS subject_name
            FROM invite_codes
            LEFT JOIN study_plans ON study_plans.id = invite_codes.study_plan_id
            LEFT JOIN users ON users.id = invite_codes.teacher_id
            LEFT JOIN subjects ON subjects.id = invite_codes.subject_id
            ORDER BY invite_codes.created_at DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def list_study_plans() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute("SELECT * FROM study_plans ORDER BY title").fetchall()
    return [dict(row) for row in rows]


def create_study_plan(title: str, description: str) -> None:
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO study_plans(title, description) VALUES (?, ?)",
            (title.strip(), description.strip()),
        )
        connection.commit()


def create_invite(
    role: str,
    study_plan_id: int | None,
    note: str,
    teacher_id: int | None = None,
    subject_id: int | None = None,
    specialization_title: str = "",
) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    token = "".join(secrets.choice(alphabet) for _ in range(10))
    code = f"{role[:3].upper()}-{token}"
    with get_connection() as connection:
        connection.execute(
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
            (
                code,
                role,
                study_plan_id,
                note.strip(),
                teacher_id,
                subject_id,
                specialization_title.strip(),
            ),
        )
        connection.commit()
    return code


def admin_metrics() -> dict:
    users = list_users()
    with get_connection() as connection:
        journal = connection.execute(
            """
            SELECT mark
            FROM journal_entries
            WHERE entry_type = 'grade' AND mark IN ('1', '2', '3', '4', '5')
            """
        ).fetchall()
        attendance = connection.execute(
            """
            SELECT
                strftime('%m', lesson_date) AS month,
                SUM(CASE WHEN entry_type = 'absence' THEN 1 ELSE 0 END) AS absences,
                COUNT(DISTINCT specialization_id || ':' || lesson_date) AS lessons
            FROM journal_entries
            WHERE strftime('%Y', lesson_date) = strftime('%Y', 'now')
            GROUP BY strftime('%m', lesson_date)
            ORDER BY month
            """
        ).fetchall()
    average = round(mean([int(item["mark"]) for item in journal]), 2) if journal else 0
    attendance_series = []
    for item in attendance:
        lessons = item["lessons"] or 1
        attendance_series.append(
            {"month": item["month"], "rate": round(100 - (item["absences"] / lessons) * 100, 1)}
        )
    return {
        "students": sum(1 for user in users if user["role"] == "student"),
        "teachers": sum(1 for user in users if user["role"] == "teacher"),
        "average_grade": average,
        "attendance_series": attendance_series,
    }


def teacher_specializations(teacher_id: int) -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                specializations.*,
                students.full_name AS student_name,
                subjects.name AS subject_name,
                subjects.color AS subject_color
            FROM specializations
            JOIN users AS students ON students.id = specializations.student_id
            JOIN subjects ON subjects.id = specializations.subject_id
            WHERE specializations.teacher_id = ?
            ORDER BY students.full_name, subjects.name
            """,
            (teacher_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def student_specializations(student_id: int) -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                specializations.*,
                teachers.full_name AS teacher_name,
                subjects.name AS subject_name,
                subjects.color AS subject_color
            FROM specializations
            JOIN users AS teachers ON teachers.id = specializations.teacher_id
            JOIN subjects ON subjects.id = specializations.subject_id
            WHERE specializations.student_id = ?
            ORDER BY subjects.name
            """,
            (student_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_specialization_for_teacher(specialization_id: int, teacher_id: int) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT *
            FROM specializations
            WHERE id = ? AND teacher_id = ?
            """,
            (specialization_id, teacher_id),
        ).fetchone()
    return row_to_dict(row)


def get_specialization_for_student(specialization_id: int, student_id: int) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT *
            FROM specializations
            WHERE id = ? AND student_id = ?
            """,
            (specialization_id, student_id),
        ).fetchone()
    return row_to_dict(row)


def journal_by_month(specialization_id: int, month_key: str | None = None) -> dict:
    month_key = month_key or current_month_key()
    start_date = date.fromisoformat(f"{month_key}-01")
    if start_date.month == 12:
        next_month = date(start_date.year + 1, 1, 1)
    else:
        next_month = date(start_date.year, start_date.month + 1, 1)
    with get_connection() as connection:
        spec_row = connection.execute(
            """
            SELECT
                specializations.id,
                students.full_name AS student_name,
                teachers.full_name AS teacher_name,
                subjects.name AS subject_name,
                subjects.color AS subject_color
            FROM specializations
            JOIN users AS students ON students.id = specializations.student_id
            JOIN users AS teachers ON teachers.id = specializations.teacher_id
            JOIN subjects ON subjects.id = specializations.subject_id
            WHERE specializations.id = ?
            """,
            (specialization_id,),
        ).fetchone()
        entries = connection.execute(
            """
            SELECT lesson_date, slot, mark, entry_type, source_type, homework_id, id
            FROM journal_entries
            WHERE specialization_id = ?
              AND lesson_date >= ?
              AND lesson_date < ?
            ORDER BY lesson_date, slot, id
            """,
            (specialization_id, start_date.isoformat(), next_month.isoformat()),
        ).fetchall()
        homework_rows = connection.execute(
            """
            SELECT id, due_date, title, teacher_grade, student_done
            FROM homework
            WHERE specialization_id = ?
              AND due_date >= ?
              AND due_date < ?
            ORDER BY due_date, id
            """,
            (specialization_id, start_date.isoformat(), next_month.isoformat()),
        ).fetchall()
    entry_dicts = [dict(item) for item in entries]
    grouped_entries = build_day_groups(entry_dicts)
    homework_map: dict[str, list[dict]] = defaultdict(list)
    for row in homework_rows:
        homework_map[row["due_date"]].append(dict(row))
    grades = numeric_values_from_entries(entry_dicts)
    day_map: dict[str, dict] = {}
    for lesson_date, day_entries in grouped_entries.items():
        day_map[lesson_date] = {
            "display_mark": format_day_entries(day_entries),
            "entries": day_entries,
            "homework": homework_map.get(lesson_date, []),
        }
    for lesson_date, homework_items in homework_map.items():
        day_map.setdefault(
            lesson_date,
            {
                "display_mark": "",
                "entries": [],
                "homework": homework_items,
            },
        )
    return {
        "specialization": dict(spec_row) if spec_row else {},
        "month": month_key,
        "entries": entry_dicts,
        "days": day_map,
        "average": round(mean(grades), 2) if grades else 0,
        "absences": sum(1 for item in grouped_entries.values() if any(entry["entry_type"] == "absence" for entry in item)),
    }


def set_day_marks(specialization_id: int, lesson_date: str, raw_value: str) -> tuple[bool, str]:
    is_valid, error = validate_mark_value(raw_value)
    if not is_valid:
        return False, error
    tokens = split_mark_value(raw_value)
    with get_connection() as connection:
        homework_rows = connection.execute(
            """
            SELECT id, teacher_grade
            FROM homework
            WHERE specialization_id = ? AND due_date = ?
            ORDER BY id
            """,
            (specialization_id, lesson_date),
        ).fetchall()
        existing_entries = connection.execute(
            """
            SELECT id, source_type, homework_id
            FROM journal_entries
            WHERE specialization_id = ? AND lesson_date = ?
            ORDER BY slot, id
            """,
            (specialization_id, lesson_date),
        ).fetchall()

        homework_row = dict(homework_rows[0]) if homework_rows else None
        had_homework_entry = any(row["source_type"] == "homework" for row in existing_entries)
        journal_entry_count = sum(1 for row in existing_entries if row["source_type"] == "journal")

        if homework_row:
            if len(tokens) > 2:
                return False, "too_many"
            if len(tokens) == 2:
                journal_tokens = [tokens[0]]
                homework_token = tokens[1]
            elif len(tokens) == 1 and had_homework_entry and journal_entry_count == 0:
                journal_tokens = []
                homework_token = tokens[0]
            elif len(tokens) == 1:
                journal_tokens = [tokens[0]]
                homework_token = ""
            else:
                journal_tokens = []
                homework_token = ""
        else:
            journal_tokens = tokens
            homework_token = ""

        if homework_token and homework_token not in NUMERIC_MARKS:
            return False, "homework_grade"
        if any(token == "Н" for token in journal_tokens) and len(journal_tokens) > 1:
            return False, "absence_mix"

        connection.execute(
            "DELETE FROM journal_entries WHERE specialization_id = ? AND lesson_date = ?",
            (specialization_id, lesson_date),
        )

        slot = 1
        for token in journal_tokens:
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
                VALUES (?, ?, ?, ?, ?, 'journal', NULL)
                """,
                (
                    specialization_id,
                    lesson_date,
                    slot,
                    token,
                    "absence" if token == "Н" else "grade",
                ),
            )
            slot += 1

        if homework_row and homework_token:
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
                (specialization_id, lesson_date, slot, homework_token, homework_row["id"]),
            )
            connection.execute(
                "UPDATE homework SET teacher_grade = ? WHERE id = ?",
                (homework_token, homework_row["id"]),
            )
        elif homework_row:
            connection.execute("UPDATE homework SET teacher_grade = '' WHERE id = ?", (homework_row["id"],))

        connection.commit()
    return True, ""


def teacher_dashboard_data(teacher_id: int) -> dict:
    specs = teacher_specializations(teacher_id)
    if not specs:
        return {"specializations": [], "active_students": 0, "average_grade": 0, "upcoming_homework": 0}
    grades: list[int] = []
    upcoming = 0
    with get_connection() as connection:
        for spec in specs:
            rows = connection.execute(
                """
                SELECT mark
                FROM journal_entries
                WHERE specialization_id = ? AND entry_type = 'grade' AND mark IN ('1', '2', '3', '4', '5')
                """,
                (spec["id"],),
            ).fetchall()
            grades.extend(int(row["mark"]) for row in rows)
            count = connection.execute(
                """
                SELECT COUNT(*) AS amount
                FROM homework
                WHERE specialization_id = ? AND due_date >= date('now')
                """,
                (spec["id"],),
            ).fetchone()
            upcoming += count["amount"]
    return {
        "specializations": specs,
        "active_students": len({spec["student_id"] for spec in specs}),
        "average_grade": round(mean(grades), 2) if grades else 0,
        "upcoming_homework": upcoming,
    }


def list_homework_for_teacher(teacher_id: int) -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                homework.*,
                students.full_name AS student_name,
                subjects.name AS subject_name,
                subjects.color AS subject_color,
                specializations.teacher_id
            FROM homework
            JOIN specializations ON specializations.id = homework.specialization_id
            JOIN users AS students ON students.id = specializations.student_id
            JOIN subjects ON subjects.id = specializations.subject_id
            WHERE specializations.teacher_id = ?
            ORDER BY homework.due_date DESC, homework.id DESC
            """,
            (teacher_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def create_homework(specialization_id: int, due_date: str, title: str, description: str) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO homework(specialization_id, due_date, title, description)
            VALUES (?, ?, ?, ?)
            """,
            (specialization_id, due_date, title.strip(), description.strip()),
        )
        connection.commit()


def update_homework(
    homework_id: int,
    teacher_id: int,
    specialization_id: int,
    due_date: str,
    title: str,
    description: str,
) -> tuple[bool, str]:
    with get_connection() as connection:
        current = connection.execute(
            """
            SELECT homework.id
            FROM homework
            JOIN specializations ON specializations.id = homework.specialization_id
            WHERE homework.id = ? AND specializations.teacher_id = ?
            """,
            (homework_id, teacher_id),
        ).fetchone()
        if not current:
            return False, "forbidden"

        target_spec = connection.execute(
            """
            SELECT id
            FROM specializations
            WHERE id = ? AND teacher_id = ?
            """,
            (specialization_id, teacher_id),
        ).fetchone()
        if not target_spec:
            return False, "forbidden"

        connection.execute(
            """
            UPDATE homework
            SET specialization_id = ?, due_date = ?, title = ?, description = ?
            WHERE id = ?
            """,
            (specialization_id, due_date, title.strip(), description.strip(), homework_id),
        )
        sync_homework_journal_entry(connection, homework_id)
        connection.commit()
    return True, ""


def delete_homework(homework_id: int, teacher_id: int) -> tuple[bool, str]:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                homework.id,
                homework.specialization_id,
                homework.due_date
            FROM homework
            JOIN specializations ON specializations.id = homework.specialization_id
            WHERE homework.id = ? AND specializations.teacher_id = ?
            """,
            (homework_id, teacher_id),
        ).fetchone()
        if not row:
            return False, "forbidden"

        connection.execute("DELETE FROM journal_entries WHERE homework_id = ?", (homework_id,))
        normalize_day_slots(connection, row["specialization_id"], row["due_date"])
        connection.execute("DELETE FROM homework WHERE id = ?", (homework_id,))
        connection.commit()
    return True, ""


def grade_homework(homework_id: int, teacher_id: int, grade: str) -> tuple[bool, str]:
    normalized = grade.strip().upper()
    is_valid, error = validate_mark_value(normalized, allow_double=False)
    if not is_valid:
        return False, error
    if normalized and normalized not in NUMERIC_MARKS:
        return False, "homework_grade"

    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                homework.id,
                homework.specialization_id,
                homework.due_date
            FROM homework
            JOIN specializations ON specializations.id = homework.specialization_id
            WHERE homework.id = ? AND specializations.teacher_id = ?
            """,
            (homework_id, teacher_id),
        ).fetchone()
        if not row:
            return False, "forbidden"

        connection.execute("UPDATE homework SET teacher_grade = ? WHERE id = ?", (normalized, homework_id))
        sync_homework_journal_entry(connection, homework_id)
        connection.commit()
    return True, ""


def student_dashboard_data(student_id: int) -> dict:
    specs = student_specializations(student_id)
    with get_connection() as connection:
        homeworks = connection.execute(
            """
            SELECT homework.*
            FROM homework
            JOIN specializations ON specializations.id = homework.specialization_id
            WHERE specializations.student_id = ?
            ORDER BY due_date ASC
            """,
            (student_id,),
        ).fetchall()
    progress = []
    for spec in specs:
        journal = journal_by_month(spec["id"])
        progress.append(
            {
                "subject": spec["subject_name"],
                "average": journal["average"],
                "color": spec["subject_color"],
            }
        )
    return {
        "specializations": specs,
        "progress": progress,
        "pending_homework": sum(1 for task in homeworks if not task["student_done"]),
        "done_homework": sum(1 for task in homeworks if task["student_done"]),
    }


def homework_by_week(student_id: int, specialization_id: int, anchor_date: str) -> dict:
    selected = datetime.strptime(anchor_date, "%Y-%m-%d").date()
    week_start = selected - timedelta(days=selected.weekday())
    week_end = week_start + timedelta(days=7)
    month_key = selected.strftime("%Y-%m")
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                homework.*,
                subjects.name AS subject_name,
                subjects.color AS subject_color,
                teachers.full_name AS teacher_name
            FROM homework
            JOIN specializations ON specializations.id = homework.specialization_id
            JOIN subjects ON subjects.id = specializations.subject_id
            JOIN users AS teachers ON teachers.id = specializations.teacher_id
            WHERE specializations.student_id = ?
              AND homework.specialization_id = ?
              AND homework.due_date >= ?
              AND homework.due_date < ?
            ORDER BY homework.due_date ASC, homework.id ASC
            """,
            (student_id, specialization_id, week_start.isoformat(), week_end.isoformat()),
        ).fetchall()
    month_payload = journal_by_month(specialization_id, month_key)
    items = []
    for row in rows:
        item = dict(row)
        day_data = month_payload["days"].get(item["due_date"], {})
        item["day_mark"] = day_data.get("display_mark", "")
        items.append(item)
    return {
        "week_start": week_start.isoformat(),
        "week_end": (week_end - timedelta(days=1)).isoformat(),
        "items": items,
        "month": month_key,
        "month_average": month_payload["average"],
        "month_days": month_payload["days"],
        "specialization": month_payload["specialization"],
    }


def toggle_homework_done(homework_id: int, student_id: int) -> bool:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT homework.id, homework.student_done
            FROM homework
            JOIN specializations ON specializations.id = homework.specialization_id
            WHERE homework.id = ? AND specializations.student_id = ?
            """,
            (homework_id, student_id),
        ).fetchone()
        if not row:
            return False
        next_value = 0 if row["student_done"] else 1
        connection.execute("UPDATE homework SET student_done = ? WHERE id = ?", (next_value, homework_id))
        connection.commit()
    return True
