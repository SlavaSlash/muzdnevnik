from __future__ import annotations

import secrets
from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import mean

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q

from .models import (
    Homework,
    InviteCode,
    JournalEntry,
    QuarterlyGrade,
    Specialization,
    StudyPlan,
    StudyPlanAssignmentTemplate,
    StudyPlanSubject,
    Subject,
)
from .utils import NUMERIC_MARKS, current_month_key, numeric_values_from_entries, split_mark_value, validate_mark_value


User = get_user_model()

ACADEMIC_QUARTERS = [
    ("I", [9, 10, 11]),
    ("II", [12]),
    ("III", [1, 2, 3]),
    ("IV", [4, 5]),
]


def build_day_groups(entries: list[dict]) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for entry in entries:
        grouped[entry["lesson_date"]].append(entry)
    return grouped


def format_day_entries(entries: list[dict]) -> str:
    ordered = sorted(entries, key=lambda item: (item["slot"], item["id"]))
    return "/".join(entry["mark"] for entry in ordered)


def quarter_for_month(month: int) -> str | None:
    for quarter, months in ACADEMIC_QUARTERS:
        if month in months:
            return quarter
    return None


def academic_year_for_month(month_key: str) -> int:
    year, month = map(int, month_key.split("-"))
    return year if month >= 9 else year - 1


def get_user_by_email(email: str):
    try:
        return User.objects.select_related("study_plan").get(email=email.lower().strip())
    except User.DoesNotExist:
        return None


def get_invite_by_code(code: str):
    try:
        return InviteCode.objects.select_related("study_plan", "teacher", "subject").get(code=code.strip())
    except InviteCode.DoesNotExist:
        return None


def list_teachers():
    return User.objects.filter(role=User.ROLE_TEACHER).order_by("full_name")


def list_subjects():
    return Subject.objects.order_by("name")


def list_study_plans():
    return StudyPlan.objects.order_by("title")


def list_plan_assignment_templates():
    return StudyPlanAssignmentTemplate.objects.select_related("study_plan", "teacher", "subject").order_by(
        "study_plan__title", "education_mode", "subject__name", "group_name"
    )


def list_invites():
    return InviteCode.objects.select_related("study_plan", "teacher", "subject").order_by("-created_at")


def create_study_plan(title: str, description: str) -> StudyPlan:
    return StudyPlan.objects.create(title=title.strip(), description=description.strip())


def create_invite(
    *,
    role: str,
    study_plan: StudyPlan | None,
    teacher=None,
    subject=None,
    specialization_title: str = "",
    note: str = "",
) -> InviteCode:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    token = "".join(secrets.choice(alphabet) for _ in range(10))
    prefix = "TEA" if role == User.ROLE_TEACHER else "STU"
    code = f"{prefix}-{token}"
    return InviteCode.objects.create(
        code=code,
        role=role,
        study_plan=study_plan,
        teacher=teacher,
        subject=subject,
        specialization_title=specialization_title.strip(),
        note=note.strip(),
    )


def create_plan_assignment_template(
    *,
    study_plan: StudyPlan,
    teacher,
    subject: Subject,
    title: str,
    education_mode: str,
    group_name: str,
    weekly_hours: float,
) -> StudyPlanAssignmentTemplate:
    return StudyPlanAssignmentTemplate.objects.create(
        study_plan=study_plan,
        teacher=teacher,
        subject=subject,
        title=(title or subject.name).strip(),
        education_mode=education_mode,
        group_name=group_name.strip(),
        weekly_hours=weekly_hours,
    )


def delete_plan_assignment_template(template_id: int) -> bool:
    deleted, _ = StudyPlanAssignmentTemplate.objects.filter(id=template_id).delete()
    return bool(deleted)


def attach_student_from_invite_primary(student, invite: InviteCode) -> None:
    if not invite.teacher_id or not invite.subject_id:
        return
    title = invite.specialization_title.strip() or f"{invite.subject.name} · индивидуально"
    Specialization.objects.get_or_create(
        teacher=invite.teacher,
        student=student,
        subject=invite.subject,
        group_name="",
        defaults={
            "title": title,
            "education_mode": StudyPlanAssignmentTemplate.MODE_INDIVIDUAL,
            "weekly_hours": 1,
        },
    )


def attach_student_from_plan_templates(student, study_plan: StudyPlan | None) -> bool:
    if not study_plan:
        return False
    templates = list(study_plan.assignment_templates.select_related("teacher", "subject"))
    if not templates:
        return False
    for item in templates:
        Specialization.objects.get_or_create(
            teacher=item.teacher,
            student=student,
            subject=item.subject,
            group_name=item.group_name,
            defaults={
                "title": item.title,
                "education_mode": item.education_mode,
                "weekly_hours": item.weekly_hours,
            },
        )
    return True


def attach_student_to_plan_subjects(student, study_plan: StudyPlan | None) -> None:
    if not study_plan:
        return
    for link in StudyPlanSubject.objects.select_related("subject").filter(study_plan=study_plan):
        teacher = (
            User.objects.filter(role=User.ROLE_TEACHER)
            .annotate(link_count=Count("teacher_specializations"))
            .order_by("-link_count", "id")
            .first()
        )
        if not teacher:
            continue
        Specialization.objects.get_or_create(
            teacher=teacher,
            student=student,
            subject=link.subject,
            group_name="",
            defaults={
                "title": f"{link.subject.name} · индивидуально",
                "education_mode": StudyPlanAssignmentTemplate.MODE_INDIVIDUAL,
                "weekly_hours": 1,
            },
        )


@transaction.atomic
def create_user_from_invite(*, full_name: str, email: str, password: str, invite: InviteCode):
    user = User(
        username=email.lower().strip(),
        email=email.lower().strip(),
        full_name=full_name.strip(),
        role=invite.role,
        study_plan=invite.study_plan,
        is_staff=invite.role == User.ROLE_ADMIN,
        is_superuser=False,
    )
    user.set_password(password)
    user.save()
    if invite.role == User.ROLE_STUDENT:
        attach_student_from_invite_primary(user, invite)
        attached = attach_student_from_plan_templates(user, invite.study_plan)
        if not attached:
            attach_student_to_plan_subjects(user, invite.study_plan)
    invite.is_used = True
    invite.save(update_fields=["is_used"])
    return user


def list_users():
    users = (
        User.objects.select_related("study_plan")
        .annotate(
            student_links=Count("student_specializations", distinct=True),
            teacher_links=Count("teacher_specializations", distinct=True),
        )
        .order_by("role", "full_name")
    )
    return [
        {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "plan_title": user.study_plan.title if user.study_plan else "",
            "student_links": user.student_links,
            "teacher_links": user.teacher_links,
        }
        for user in users
    ]


@transaction.atomic
def delete_user(user_id: int, current_admin_id: int) -> tuple[bool, str]:
    if user_id == current_admin_id:
        return False, "self_delete"
    target = User.objects.filter(id=user_id).first()
    if not target:
        return False, "not_found"

    specialization_ids = list(
        Specialization.objects.filter(Q(teacher_id=user_id) | Q(student_id=user_id)).values_list("id", flat=True)
    )
    if specialization_ids:
        JournalEntry.objects.filter(specialization_id__in=specialization_ids).delete()
        Homework.objects.filter(specialization_id__in=specialization_ids).delete()
        Specialization.objects.filter(id__in=specialization_ids).delete()

    if target.role == User.ROLE_TEACHER:
        StudyPlanAssignmentTemplate.objects.filter(teacher=target).delete()
        InviteCode.objects.filter(teacher=target, is_used=False).delete()
        InviteCode.objects.filter(teacher=target, is_used=True).update(teacher=None)

    target.delete()
    return True, ""


def teacher_specializations(teacher_id: int) -> list[dict]:
    rows = (
        Specialization.objects.select_related("student", "subject")
        .filter(teacher_id=teacher_id)
        .order_by("student__full_name", "subject__name", "group_name")
    )
    return [
        {
            "id": row.id,
            "teacher_id": row.teacher_id,
            "student_id": row.student_id,
            "subject_id": row.subject_id,
            "title": row.title,
            "education_mode": row.education_mode,
            "group_name": row.group_name,
            "weekly_hours": row.weekly_hours,
            "program_notes": row.program_notes,
            "student_name": row.student.full_name,
            "subject_name": row.subject.name,
            "subject_color": row.subject.color,
        }
        for row in rows
    ]


def student_specializations(student_id: int) -> list[dict]:
    rows = (
        Specialization.objects.select_related("teacher", "subject")
        .filter(student_id=student_id)
        .order_by("subject__name", "group_name")
    )
    return [
        {
            "id": row.id,
            "teacher_id": row.teacher_id,
            "student_id": row.student_id,
            "subject_id": row.subject_id,
            "title": row.title,
            "education_mode": row.education_mode,
            "group_name": row.group_name,
            "weekly_hours": row.weekly_hours,
            "teacher_name": row.teacher.full_name,
            "subject_name": row.subject.name,
            "subject_color": row.subject.color,
        }
        for row in rows
    ]


def admin_metrics() -> dict:
    user_rows = list_users()
    journal = list(
        JournalEntry.objects.filter(entry_type=JournalEntry.ENTRY_GRADE, mark__in=NUMERIC_MARKS).values_list(
            "mark", flat=True
        )
    )
    attendance_entries = list(
        JournalEntry.objects.filter(lesson_date__year=date.today().year).values(
            "lesson_date", "specialization_id", "entry_type"
        )
    )
    month_map: dict[str, dict[str, int]] = defaultdict(lambda: {"lessons": 0, "absences": 0})
    seen_lessons: set[tuple[str, int]] = set()
    for item in attendance_entries:
        lesson_date = item["lesson_date"]
        month = lesson_date.strftime("%m")
        key = (lesson_date.isoformat(), item["specialization_id"])
        if key not in seen_lessons:
            seen_lessons.add(key)
            month_map[month]["lessons"] += 1
        if item["entry_type"] == JournalEntry.ENTRY_ABSENCE:
            month_map[month]["absences"] += 1
    attendance_series = []
    for month, payload in sorted(month_map.items()):
        lessons = payload["lessons"] or 1
        attendance_series.append({"month": month, "rate": round(100 - (payload["absences"] / lessons) * 100, 1)})
    return {
        "students": sum(1 for item in user_rows if item["role"] == User.ROLE_STUDENT),
        "teachers": sum(1 for item in user_rows if item["role"] == User.ROLE_TEACHER),
        "average_grade": round(mean(int(item) for item in journal), 2) if journal else 0,
        "attendance_series": attendance_series,
    }


def journal_by_month(specialization_id: int, month_key: str | None = None) -> dict:
    month_key = month_key or current_month_key()
    start_date = date.fromisoformat(f"{month_key}-01")
    next_month = date(
        start_date.year + (1 if start_date.month == 12 else 0),
        1 if start_date.month == 12 else start_date.month + 1,
        1,
    )
    spec = Specialization.objects.select_related("student", "teacher", "subject").filter(id=specialization_id).first()
    entries = list(
        JournalEntry.objects.filter(
            specialization_id=specialization_id,
            lesson_date__gte=start_date,
            lesson_date__lt=next_month,
        )
        .order_by("lesson_date", "slot", "id")
        .values("id", "lesson_date", "slot", "mark", "entry_type", "source_type", "homework_id")
    )
    homework_rows = list(
        Homework.objects.filter(
            specialization_id=specialization_id,
            due_date__gte=start_date,
            due_date__lt=next_month,
        )
        .order_by("due_date", "id")
        .values("id", "due_date", "title", "teacher_grade", "student_done")
    )
    entry_dicts = [{**item, "lesson_date": item["lesson_date"].isoformat()} for item in entries]
    grouped_entries = build_day_groups(entry_dicts)
    homework_map: dict[str, list[dict]] = defaultdict(list)
    for row in homework_rows:
        homework_map[row["due_date"].isoformat()].append({**row, "due_date": row["due_date"].isoformat()})
    grades = numeric_values_from_entries(entry_dicts)
    day_map: dict[str, dict] = {}
    for lesson_date, day_entries in grouped_entries.items():
        day_map[lesson_date] = {
            "display_mark": format_day_entries(day_entries),
            "entries": day_entries,
            "homework": homework_map.get(lesson_date, []),
        }
    for lesson_date, homework_items in homework_map.items():
        day_map.setdefault(lesson_date, {"display_mark": "", "entries": [], "homework": homework_items})
    lesson_count = sum(1 for item in entry_dicts if item["mark"] in NUMERIC_MARKS)
    return {
        "specialization": {
            "id": spec.id,
            "student_name": spec.student.full_name,
            "teacher_name": spec.teacher.full_name,
            "subject_name": spec.subject.name,
            "subject_color": spec.subject.color,
            "group_name": spec.group_name,
            "education_mode": spec.education_mode,
            "weekly_hours": spec.weekly_hours,
            "program_notes": spec.program_notes,
        }
        if spec
        else {},
        "month": month_key,
        "entries": entry_dicts,
        "days": day_map,
        "average": round(mean(grades), 2) if grades else 0,
        "lesson_count": lesson_count,
        "absences": sum(
            1 for item in grouped_entries.values() if any(entry["entry_type"] == JournalEntry.ENTRY_ABSENCE for entry in item)
        ),
    }


def related_specializations_for_anchor(anchor: Specialization):
    query = Specialization.objects.select_related("student", "subject").filter(
        teacher_id=anchor.teacher_id,
        subject_id=anchor.subject_id,
    )
    if anchor.group_name:
        query = query.filter(group_name=anchor.group_name)
    else:
        query = query.filter(group_name="")
    return query.order_by("student__full_name")


def journal_sheet_by_month(anchor_specialization_id: int, month_key: str | None = None) -> dict:
    month_key = month_key or current_month_key()
    start_date = date.fromisoformat(f"{month_key}-01")
    next_month = date(
        start_date.year + (1 if start_date.month == 12 else 0),
        1 if start_date.month == 12 else start_date.month + 1,
        1,
    )
    anchor = Specialization.objects.select_related("teacher", "subject").filter(id=anchor_specialization_id).first()
    if not anchor:
        return {"rows": [], "days": []}

    rows = []
    for spec in related_specializations_for_anchor(anchor):
        month_payload = journal_by_month(spec.id, month_key)
        day_lookup = month_payload["days"]
        marks = []
        for day in range(1, (next_month - start_date).days + 1):
            lesson_date = f"{month_key}-{day:02d}"
            cell = day_lookup.get(lesson_date, {})
            marks.append({"date": lesson_date, "day": day, "mark": cell.get("display_mark", "")})
        rows.append(
            {
                "specialization_id": spec.id,
                "student_name": spec.student.full_name,
                "weekly_hours": spec.weekly_hours,
                "program_notes": spec.program_notes,
                "lessons_count": month_payload["lesson_count"],
                "average": month_payload["average"],
                "marks": marks,
            }
        )

    return {
        "meta": {
            "teacher_name": anchor.teacher.full_name,
            "subject_name": anchor.subject.name,
            "group_name": anchor.group_name,
            "month": month_key,
        },
        "days": list(range(1, (next_month - start_date).days + 1)),
        "rows": rows,
    }


def student_sheet_by_month(student_id: int, month_key: str | None = None) -> dict:
    month_key = month_key or current_month_key()
    start_date = date.fromisoformat(f"{month_key}-01")
    next_month = date(
        start_date.year + (1 if start_date.month == 12 else 0),
        1 if start_date.month == 12 else start_date.month + 1,
        1,
    )
    specs = (
        Specialization.objects.select_related("subject", "teacher")
        .filter(student_id=student_id)
        .order_by("subject__name", "group_name", "id")
    )
    rows = []
    for spec in specs:
        month_payload = journal_by_month(spec.id, month_key)
        day_lookup = month_payload["days"]
        marks = []
        for day in range(1, (next_month - start_date).days + 1):
            lesson_date = f"{month_key}-{day:02d}"
            cell = day_lookup.get(lesson_date, {})
            marks.append({"date": lesson_date, "day": day, "mark": cell.get("display_mark", "")})
        rows.append(
            {
                "specialization_id": spec.id,
                "subject_name": spec.subject.name,
                "teacher_name": spec.teacher.full_name,
                "group_name": spec.group_name,
                "education_mode": spec.education_mode,
                "lessons_count": month_payload["lesson_count"],
                "average": month_payload["average"],
                "marks": marks,
            }
        )
    return {
        "meta": {"month": month_key},
        "days": list(range(1, (next_month - start_date).days + 1)),
        "rows": rows,
    }


def quarter_summary_by_anchor(anchor_specialization_id: int, month_key: str | None = None) -> dict:
    month_key = month_key or current_month_key()
    academic_year = academic_year_for_month(month_key)
    anchor = Specialization.objects.select_related("teacher", "subject").filter(id=anchor_specialization_id).first()
    if not anchor:
        return {"rows": []}

    period_start = date(academic_year, 9, 1)
    period_end = date(academic_year + 1, 6, 1)
    rows = []
    for spec in related_specializations_for_anchor(anchor):
        manual_map = {
            item.quarter: item.grade
            for item in QuarterlyGrade.objects.filter(specialization=spec, academic_year=academic_year)
        }
        entries = list(
            JournalEntry.objects.filter(
                specialization=spec,
                lesson_date__gte=period_start,
                lesson_date__lt=period_end,
                mark__in=NUMERIC_MARKS,
            )
            .order_by("lesson_date", "slot")
            .values("lesson_date", "mark")
        )
        quarter_marks: dict[str, list[int]] = defaultdict(list)
        for entry in entries:
            quarter = quarter_for_month(entry["lesson_date"].month)
            if quarter:
                quarter_marks[quarter].append(int(entry["mark"]))

        quarter_values = {
            quarter: round(mean(values), 2) if values else ""
            for quarter, values in ((name, quarter_marks.get(name, [])) for name, _months in ACADEMIC_QUARTERS)
        }

        merged_q1 = manual_map.get("I", quarter_values["I"])
        merged_q2 = manual_map.get("II", quarter_values["II"])
        merged_q3 = manual_map.get("III", quarter_values["III"])
        merged_q4 = manual_map.get("IV", quarter_values["IV"])
        year_grade = manual_map.get("Y", "")

        averaged_values: list[float] = []
        for value in (merged_q1, merged_q2, merged_q3, merged_q4):
            if value in ("", None, "-"):
                continue
            try:
                averaged_values.append(float(value))
            except (TypeError, ValueError):
                continue

        all_values = [value for values in quarter_marks.values() for value in values]
        rows.append(
            {
                "specialization_id": spec.id,
                "student_name": spec.student.full_name,
                "quarter_1": merged_q1,
                "quarter_2": merged_q2,
                "quarter_3": merged_q3,
                "quarter_4": merged_q4,
                "year_grade": year_grade,
                "year_average": round(mean(averaged_values), 2)
                if averaged_values
                else (round(mean(all_values), 2) if all_values else ""),
            }
        )

    return {
        "meta": {
            "teacher_name": anchor.teacher.full_name,
            "subject_name": anchor.subject.name,
            "group_name": anchor.group_name,
            "academic_year": f"{academic_year}/{academic_year + 1}",
        },
        "rows": rows,
    }


def normalize_day_slots(specialization_id: int, lesson_date: date) -> None:
    rows = list(
        JournalEntry.objects.filter(specialization_id=specialization_id, lesson_date=lesson_date).values(
            "id", "source_type", "slot"
        )
    )
    rows.sort(key=lambda item: (0 if item["source_type"] == JournalEntry.SOURCE_JOURNAL else 1, item["slot"], item["id"]))
    for index, row in enumerate(rows, start=1):
        JournalEntry.objects.filter(id=row["id"]).update(slot=index)


def sync_homework_journal_entry(homework_id: int) -> None:
    homework = Homework.objects.filter(id=homework_id).first()
    if not homework:
        return

    previous_entry = JournalEntry.objects.filter(homework_id=homework_id).first()
    if previous_entry:
        previous_spec_id = previous_entry.specialization_id
        previous_date = previous_entry.lesson_date
        JournalEntry.objects.filter(homework_id=homework_id).delete()
        normalize_day_slots(previous_spec_id, previous_date)

    grade = (homework.teacher_grade or "").strip()
    if not grade:
        return

    slot = (
        JournalEntry.objects.filter(specialization_id=homework.specialization_id, lesson_date=homework.due_date).count()
        + 1
    )
    JournalEntry.objects.create(
        specialization_id=homework.specialization_id,
        lesson_date=homework.due_date,
        slot=slot,
        mark=grade,
        entry_type=JournalEntry.ENTRY_GRADE,
        source_type=JournalEntry.SOURCE_HOMEWORK,
        homework=homework,
    )
    normalize_day_slots(homework.specialization_id, homework.due_date)


@transaction.atomic
def set_day_marks(specialization_id: int, lesson_date: str, raw_value: str) -> tuple[bool, str]:
    is_valid, error = validate_mark_value(raw_value)
    if not is_valid:
        return False, error
    tokens = split_mark_value(raw_value)
    lesson_day = date.fromisoformat(lesson_date)
    homework_rows = list(Homework.objects.filter(specialization_id=specialization_id, due_date=lesson_day).order_by("id"))
    existing_entries = list(
        JournalEntry.objects.filter(specialization_id=specialization_id, lesson_date=lesson_day).order_by("slot", "id")
    )

    homework = homework_rows[0] if homework_rows else None
    had_homework_entry = any(row.source_type == JournalEntry.SOURCE_HOMEWORK for row in existing_entries)
    journal_entry_count = sum(1 for row in existing_entries if row.source_type == JournalEntry.SOURCE_JOURNAL)

    if homework:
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

    JournalEntry.objects.filter(specialization_id=specialization_id, lesson_date=lesson_day).delete()
    slot = 1
    for token in journal_tokens:
        JournalEntry.objects.create(
            specialization_id=specialization_id,
            lesson_date=lesson_day,
            slot=slot,
            mark=token,
            entry_type=JournalEntry.ENTRY_ABSENCE if token == "Н" else JournalEntry.ENTRY_GRADE,
            source_type=JournalEntry.SOURCE_JOURNAL,
        )
        slot += 1

    if homework and homework_token:
        JournalEntry.objects.create(
            specialization_id=specialization_id,
            lesson_date=lesson_day,
            slot=slot,
            mark=homework_token,
            entry_type=JournalEntry.ENTRY_GRADE,
            source_type=JournalEntry.SOURCE_HOMEWORK,
            homework=homework,
        )
        homework.teacher_grade = homework_token
        homework.save(update_fields=["teacher_grade"])
    elif homework:
        homework.teacher_grade = ""
        homework.save(update_fields=["teacher_grade"])

    return True, ""


@transaction.atomic
def set_program_notes(specialization_id: int, teacher_id: int, notes: str) -> tuple[bool, str]:
    specialization = Specialization.objects.filter(id=specialization_id, teacher_id=teacher_id).first()
    if not specialization:
        return False, "forbidden"
    specialization.program_notes = notes.strip()
    specialization.save(update_fields=["program_notes"])
    return True, specialization.program_notes


@transaction.atomic
def set_quarter_grade(*, specialization_id: int, teacher_id: int, month_key: str, quarter: str, grade: str) -> tuple[bool, str]:
    specialization = Specialization.objects.filter(id=specialization_id, teacher_id=teacher_id).first()
    if not specialization:
        return False, "forbidden"
    if quarter not in {"I", "II", "III", "IV", "Y"}:
        return False, "invalid"
    normalized = grade.strip().upper()
    is_valid, error = validate_mark_value(normalized, allow_double=False)
    if not is_valid:
        return False, error
    if normalized and normalized not in NUMERIC_MARKS:
        return False, "invalid"
    academic_year = academic_year_for_month(month_key)
    QuarterlyGrade.objects.update_or_create(
        specialization=specialization,
        academic_year=academic_year,
        quarter=quarter,
        defaults={"grade": normalized},
    )
    return True, normalized


def teacher_dashboard_data(teacher_id: int) -> dict:
    specs = teacher_specializations(teacher_id)
    if not specs:
        return {"specializations": [], "active_students": 0, "average_grade": 0, "upcoming_homework": 0}
    grades = list(
        JournalEntry.objects.filter(
            specialization__teacher_id=teacher_id,
            entry_type=JournalEntry.ENTRY_GRADE,
            mark__in=NUMERIC_MARKS,
        ).values_list("mark", flat=True)
    )
    upcoming = Homework.objects.filter(specialization__teacher_id=teacher_id, due_date__gte=date.today()).count()
    return {
        "specializations": specs,
        "active_students": len({spec["student_id"] for spec in specs}),
        "average_grade": round(mean(int(item) for item in grades), 2) if grades else 0,
        "upcoming_homework": upcoming,
    }


def list_homework_for_teacher(teacher_id: int) -> list[dict]:
    rows = Homework.objects.select_related("specialization__student", "specialization__subject").filter(
        specialization__teacher_id=teacher_id
    ).order_by("-due_date", "-id")
    return [
        {
            "id": row.id,
            "specialization_id": row.specialization_id,
            "due_date": row.due_date.isoformat(),
            "title": row.title,
            "description": row.description,
            "student_done": row.student_done,
            "teacher_grade": row.teacher_grade,
            "student_name": row.specialization.student.full_name,
            "subject_name": row.specialization.subject.name,
            "subject_color": row.specialization.subject.color,
        }
        for row in rows
    ]


def create_homework(*, specialization: Specialization, due_date: str, title: str, description: str) -> Homework:
    return Homework.objects.create(
        specialization=specialization,
        due_date=date.fromisoformat(due_date),
        title=title.strip(),
        description=description.strip(),
    )


@transaction.atomic
def update_homework(
    *, homework: Homework, specialization: Specialization, due_date: str, title: str, description: str
) -> Homework:
    homework.specialization = specialization
    homework.due_date = date.fromisoformat(due_date)
    homework.title = title.strip()
    homework.description = description.strip()
    homework.save()
    sync_homework_journal_entry(homework.id)
    return homework


@transaction.atomic
def delete_homework(homework: Homework) -> None:
    specialization_id = homework.specialization_id
    lesson_date = homework.due_date
    JournalEntry.objects.filter(homework=homework).delete()
    normalize_day_slots(specialization_id, lesson_date)
    homework.delete()


@transaction.atomic
def grade_homework(*, homework: Homework, grade: str) -> tuple[bool, str]:
    normalized = grade.strip().upper()
    is_valid, error = validate_mark_value(normalized, allow_double=False)
    if not is_valid:
        return False, error
    if normalized and normalized not in NUMERIC_MARKS:
        return False, "homework_grade"
    homework.teacher_grade = normalized
    homework.save(update_fields=["teacher_grade"])
    sync_homework_journal_entry(homework.id)
    return True, ""


def student_dashboard_data(student_id: int) -> dict:
    specs = student_specializations(student_id)
    homeworks = Homework.objects.filter(specialization__student_id=student_id)
    progress = []
    for spec in specs:
        journal = journal_by_month(spec["id"])
        progress.append({"subject": spec["subject_name"], "average": journal["average"], "color": spec["subject_color"]})
    return {
        "specializations": specs,
        "progress": progress,
        "pending_homework": sum(1 for item in homeworks if not item.student_done),
        "done_homework": sum(1 for item in homeworks if item.student_done),
    }


def homework_by_week(student_id: int, specialization_id: int, anchor_date: str) -> dict:
    selected = datetime.strptime(anchor_date, "%Y-%m-%d").date()
    week_start = selected - timedelta(days=selected.weekday())
    week_end = week_start + timedelta(days=7)
    month_key = selected.strftime("%Y-%m")
    rows = Homework.objects.select_related("specialization__subject", "specialization__teacher").filter(
        specialization__student_id=student_id,
        specialization_id=specialization_id,
        due_date__gte=week_start,
        due_date__lt=week_end,
    ).order_by("due_date", "id")
    month_payload = journal_by_month(specialization_id, month_key)
    items = []
    for row in rows:
        item = {
            "id": row.id,
            "due_date": row.due_date.isoformat(),
            "title": row.title,
            "description": row.description,
            "student_done": row.student_done,
            "teacher_grade": row.teacher_grade,
            "subject_name": row.specialization.subject.name,
            "subject_color": row.specialization.subject.color,
            "teacher_name": row.specialization.teacher.full_name,
        }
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


def homework_by_month(student_id: int, specialization_id: int, month_key: str) -> dict:
    start_date = date.fromisoformat(f"{month_key}-01")
    next_month = date(
        start_date.year + (1 if start_date.month == 12 else 0),
        1 if start_date.month == 12 else start_date.month + 1,
        1,
    )
    rows = Homework.objects.select_related("specialization__subject", "specialization__teacher").filter(
        specialization__student_id=student_id,
        specialization_id=specialization_id,
        due_date__gte=start_date,
        due_date__lt=next_month,
    ).order_by("due_date", "id")
    month_payload = journal_by_month(specialization_id, month_key)
    items = []
    for row in rows:
        item = {
            "id": row.id,
            "due_date": row.due_date.isoformat(),
            "title": row.title,
            "description": row.description,
            "student_done": row.student_done,
            "teacher_grade": row.teacher_grade,
            "subject_name": row.specialization.subject.name,
            "subject_color": row.specialization.subject.color,
            "teacher_name": row.specialization.teacher.full_name,
        }
        day_data = month_payload["days"].get(item["due_date"], {})
        item["day_mark"] = day_data.get("display_mark", "")
        items.append(item)
    return {
        "week_start": start_date.isoformat(),
        "week_end": (next_month - timedelta(days=1)).isoformat(),
        "items": items,
        "month": month_key,
        "month_average": month_payload["average"],
        "month_days": month_payload["days"],
        "specialization": month_payload["specialization"],
    }


def toggle_homework_done(*, homework: Homework) -> bool:
    homework.student_done = not homework.student_done
    homework.save(update_fields=["student_done"])
    return True


@transaction.atomic
def seed_demo_data(force: bool = False) -> None:
    if User.objects.exists() and not force:
        return

    if force:
        JournalEntry.objects.all().delete()
        Homework.objects.all().delete()
        Specialization.objects.all().delete()
        StudyPlanAssignmentTemplate.objects.all().delete()
        StudyPlanSubject.objects.all().delete()
        InviteCode.objects.all().delete()
        Subject.objects.all().delete()
        User.objects.all().delete()
        StudyPlan.objects.all().delete()

    piano = Subject.objects.create(name="Фортепиано", color="#2f6fed", is_group=False)
    solfege = Subject.objects.create(name="Сольфеджио", color="#1f9d63", is_group=True)
    choir = Subject.objects.create(name="Хор", color="#c58c18", is_group=True)
    ensemble = Subject.objects.create(name="Ансамбль", color="#c64d64", is_group=True)
    common_piano = Subject.objects.create(name="Общее фортепиано", color="#6a4cff", is_group=True)

    plan = StudyPlan.objects.create(
        title="Фортепиано · базовая траектория",
        description="Индивидуальная специальность плюс общие и групповые дисциплины.",
    )

    User.objects.create_user(
        username="admin@school.local",
        email="admin@school.local",
        password="admin123",
        full_name="Администратор школы",
        role=User.ROLE_ADMIN,
        is_staff=True,
        is_superuser=True,
    )
    teacher = User.objects.create_user(
        username="teacher@school.local",
        email="teacher@school.local",
        password="teacher123",
        full_name="Ирина Смирнова",
        role=User.ROLE_TEACHER,
        is_staff=True,
    )
    student = User.objects.create_user(
        username="student@school.local",
        email="student@school.local",
        password="student123",
        full_name="Алексей Иванов",
        role=User.ROLE_STUDENT,
        study_plan=plan,
    )

    StudyPlanAssignmentTemplate.objects.create(
        study_plan=plan,
        teacher=teacher,
        subject=solfege,
        title="Сольфеджио · общая группа",
        education_mode=StudyPlanAssignmentTemplate.MODE_GROUP,
        group_name="Сольфеджио",
        weekly_hours=1,
    )
    StudyPlanAssignmentTemplate.objects.create(
        study_plan=plan,
        teacher=teacher,
        subject=choir,
        title="Хор · общая группа",
        education_mode=StudyPlanAssignmentTemplate.MODE_GROUP,
        group_name="Хор",
        weekly_hours=1,
    )
    StudyPlanAssignmentTemplate.objects.create(
        study_plan=plan,
        teacher=teacher,
        subject=ensemble,
        title="Ансамбль · младшая группа",
        education_mode=StudyPlanAssignmentTemplate.MODE_GROUP,
        group_name="Ансамбль A",
        weekly_hours=1,
    )
    StudyPlanAssignmentTemplate.objects.create(
        study_plan=plan,
        teacher=teacher,
        subject=common_piano,
        title="Общее фортепиано · группа",
        education_mode=StudyPlanAssignmentTemplate.MODE_GROUP,
        group_name="Общее фортепиано",
        weekly_hours=1,
    )

    piano_spec = Specialization.objects.create(
        teacher=teacher,
        student=student,
        subject=piano,
        title="Специальность: фортепиано",
        education_mode=StudyPlanAssignmentTemplate.MODE_INDIVIDUAL,
        weekly_hours=2,
        program_notes="Бах — Менуэт\nЧерни — Этюд №1\nЧайковский — Болезнь куклы",
    )
    solfege_spec = Specialization.objects.create(
        teacher=teacher,
        student=student,
        subject=solfege,
        title="Сольфеджио · общая группа",
        education_mode=StudyPlanAssignmentTemplate.MODE_GROUP,
        group_name="Сольфеджио",
        weekly_hours=1,
        program_notes="Интервалы, диктанты, чтение с листа",
    )

    hw1 = Homework.objects.create(
        specialization=piano_spec,
        due_date=date.today(),
        title="Гамма до мажор",
        description="Сыграть двумя руками в ровном темпе.",
        student_done=False,
        teacher_grade="5",
    )
    Homework.objects.create(
        specialization=solfege_spec,
        due_date=date.today() + timedelta(days=1),
        title="Интервалы",
        description="Повторить большие и малые терции.",
        student_done=True,
    )

    for lesson_day, mark in ((5, "5"), (12, "4"), (19, "5/4")):
        set_day_marks(piano_spec.id, date.today().replace(day=lesson_day).isoformat(), mark)

    JournalEntry.objects.create(
        specialization=solfege_spec,
        lesson_date=date.today().replace(day=8),
        slot=1,
        mark="5",
        entry_type=JournalEntry.ENTRY_GRADE,
        source_type=JournalEntry.SOURCE_JOURNAL,
    )
    sync_homework_journal_entry(hw1.id)

    InviteCode.objects.create(
        code="STU-PIANO-2026",
        role=User.ROLE_STUDENT,
        study_plan=plan,
        teacher=teacher,
        subject=piano,
        specialization_title="Специальность: фортепиано",
        note="Демо-код для ученика",
    )
    InviteCode.objects.create(
        code="TEA-MUSIC-2026",
        role=User.ROLE_TEACHER,
        note="Демо-код для преподавателя",
    )
