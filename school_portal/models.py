from __future__ import annotations

from django.contrib.auth.models import AbstractUser
from django.db import models


class StudyPlan(models.Model):
    title = models.CharField("Название", max_length=255)
    description = models.TextField("Описание")
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        ordering = ["title"]
        verbose_name = "Учебный план"
        verbose_name_plural = "Учебные планы"

    def __str__(self) -> str:
        return self.title


class Subject(models.Model):
    name = models.CharField("Название", max_length=255, unique=True)
    color = models.CharField("Цвет", max_length=32, default="#2f80ed")
    is_group = models.BooleanField("Групповой предмет", default=False)
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Предмет"
        verbose_name_plural = "Предметы"

    def __str__(self) -> str:
        return self.name


class User(AbstractUser):
    ROLE_ADMIN = "admin"
    ROLE_TEACHER = "teacher"
    ROLE_STUDENT = "student"
    ROLE_CHOICES = [
        (ROLE_ADMIN, "Администратор"),
        (ROLE_TEACHER, "Преподаватель"),
        (ROLE_STUDENT, "Ученик"),
    ]

    email = models.EmailField("Email", unique=True)
    full_name = models.CharField("ФИО", max_length=255)
    role = models.CharField("Роль", max_length=32, choices=ROLE_CHOICES, default=ROLE_STUDENT)
    avatar = models.CharField("Фото", max_length=255, blank=True, default="")
    study_plan = models.ForeignKey(
        StudyPlan,
        verbose_name="Учебный план",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="users",
    )

    class Meta:
        ordering = ["full_name", "email"]
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.lower().strip()
        if not self.username and self.email:
            self.username = self.email
        if not self.full_name and self.username:
            self.full_name = self.username
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.full_name or self.email


class InviteCode(models.Model):
    code = models.CharField("Код", max_length=255, unique=True)
    role = models.CharField("Роль", max_length=32, choices=User.ROLE_CHOICES)
    study_plan = models.ForeignKey(
        StudyPlan,
        verbose_name="Учебный план",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invites",
    )
    note = models.TextField("Комментарий", blank=True, default="")
    is_used = models.BooleanField("Использован", default=False)
    teacher = models.ForeignKey(
        User,
        verbose_name="Основной преподаватель",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invite_teacher_links",
        limit_choices_to={"role": User.ROLE_TEACHER},
    )
    subject = models.ForeignKey(
        Subject,
        verbose_name="Основной предмет",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invites",
    )
    specialization_title = models.CharField("Название специальности", max_length=255, blank=True, default="")
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Инвайт-код"
        verbose_name_plural = "Инвайт-коды"

    def __str__(self) -> str:
        return self.code


class StudyPlanSubject(models.Model):
    study_plan = models.ForeignKey(StudyPlan, on_delete=models.CASCADE, related_name="plan_subjects")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="study_plan_links")

    class Meta:
        unique_together = ("study_plan", "subject")
        verbose_name = "Предмет плана"
        verbose_name_plural = "Предметы планов"


class StudyPlanAssignmentTemplate(models.Model):
    MODE_GROUP = "group"
    MODE_INDIVIDUAL = "individual"
    MODE_CHOICES = [
        (MODE_GROUP, "Групповой"),
        (MODE_INDIVIDUAL, "Индивидуальный"),
    ]

    study_plan = models.ForeignKey(
        StudyPlan,
        verbose_name="Учебный план",
        on_delete=models.CASCADE,
        related_name="assignment_templates",
    )
    teacher = models.ForeignKey(
        User,
        verbose_name="Преподаватель",
        on_delete=models.CASCADE,
        related_name="plan_assignment_templates",
        limit_choices_to={"role": User.ROLE_TEACHER},
    )
    subject = models.ForeignKey(Subject, verbose_name="Предмет", on_delete=models.CASCADE, related_name="assignment_templates")
    title = models.CharField("Название", max_length=255)
    education_mode = models.CharField("Формат обучения", max_length=32, choices=MODE_CHOICES, default=MODE_GROUP)
    group_name = models.CharField("Название группы", max_length=255, blank=True, default="")
    weekly_hours = models.FloatField("Часов в неделю", default=1)
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        ordering = ["study_plan__title", "education_mode", "subject__name"]
        verbose_name = "Шаблон привязки плана"
        verbose_name_plural = "Шаблоны привязок планов"

    def __str__(self) -> str:
        return f"{self.study_plan} · {self.title}"


class Specialization(models.Model):
    teacher = models.ForeignKey(
        User,
        verbose_name="Преподаватель",
        on_delete=models.CASCADE,
        related_name="teacher_specializations",
        limit_choices_to={"role": User.ROLE_TEACHER},
    )
    student = models.ForeignKey(
        User,
        verbose_name="Ученик",
        on_delete=models.CASCADE,
        related_name="student_specializations",
        limit_choices_to={"role": User.ROLE_STUDENT},
    )
    subject = models.ForeignKey(Subject, verbose_name="Предмет", on_delete=models.CASCADE, related_name="specializations")
    title = models.CharField("Название связи", max_length=255)
    education_mode = models.CharField(
        "Формат обучения",
        max_length=32,
        choices=StudyPlanAssignmentTemplate.MODE_CHOICES,
        default=StudyPlanAssignmentTemplate.MODE_INDIVIDUAL,
    )
    group_name = models.CharField("Название группы", max_length=255, blank=True, default="")
    weekly_hours = models.FloatField("Часов в неделю", default=1)
    program_notes = models.TextField("Программа ученика", blank=True, default="")
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        unique_together = ("teacher", "student", "subject", "group_name")
        ordering = ["student__full_name", "subject__name", "group_name"]
        verbose_name = "Учебная привязка"
        verbose_name_plural = "Учебные привязки"

    def __str__(self) -> str:
        suffix = f" · {self.group_name}" if self.group_name else ""
        return f"{self.student.full_name} · {self.subject.name}{suffix}"


class Homework(models.Model):
    specialization = models.ForeignKey(
        Specialization,
        verbose_name="Привязка",
        on_delete=models.CASCADE,
        related_name="homework_items",
    )
    due_date = models.DateField("Дата")
    title = models.CharField("Название", max_length=255)
    description = models.TextField("Описание")
    student_done = models.BooleanField("Выполнено учеником", default=False)
    teacher_grade = models.CharField("Оценка преподавателя", max_length=8, blank=True, default="")
    created_at = models.DateTimeField("Создано", auto_now_add=True)

    class Meta:
        ordering = ["-due_date", "-id"]
        verbose_name = "Домашнее задание"
        verbose_name_plural = "Домашние задания"

    def __str__(self) -> str:
        return f"{self.title} ({self.due_date})"


class JournalEntry(models.Model):
    ENTRY_GRADE = "grade"
    ENTRY_ABSENCE = "absence"
    ENTRY_TYPE_CHOICES = [
        (ENTRY_GRADE, "Оценка"),
        (ENTRY_ABSENCE, "Пропуск"),
    ]

    SOURCE_JOURNAL = "journal"
    SOURCE_HOMEWORK = "homework"
    SOURCE_CHOICES = [
        (SOURCE_JOURNAL, "Журнал"),
        (SOURCE_HOMEWORK, "Домашнее задание"),
    ]

    specialization = models.ForeignKey(
        Specialization,
        verbose_name="Привязка",
        on_delete=models.CASCADE,
        related_name="journal_entries",
    )
    lesson_date = models.DateField("Дата занятия")
    slot = models.PositiveIntegerField("Позиция", default=1)
    mark = models.CharField("Оценка", max_length=8)
    entry_type = models.CharField("Тип записи", max_length=32, choices=ENTRY_TYPE_CHOICES, default=ENTRY_GRADE)
    source_type = models.CharField("Источник", max_length=32, choices=SOURCE_CHOICES, default=SOURCE_JOURNAL)
    homework = models.ForeignKey(
        Homework,
        verbose_name="Домашнее задание",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="journal_entries",
    )
    created_at = models.DateTimeField("Создано", auto_now_add=True)

    class Meta:
        ordering = ["lesson_date", "slot", "id"]
        unique_together = ("specialization", "lesson_date", "slot")
        verbose_name = "Запись журнала"
        verbose_name_plural = "Записи журнала"

    def __str__(self) -> str:
        return f"{self.specialization} · {self.lesson_date} · {self.mark}"


class QuarterlyGrade(models.Model):
    QUARTER_CHOICES = [
        ("I", "I"),
        ("II", "II"),
        ("III", "III"),
        ("IV", "IV"),
        ("Y", "Год"),
    ]

    specialization = models.ForeignKey(
        Specialization,
        verbose_name="Привязка",
        on_delete=models.CASCADE,
        related_name="quarterly_grades",
    )
    academic_year = models.PositiveIntegerField("Учебный год")
    quarter = models.CharField("Четверть", max_length=4, choices=QUARTER_CHOICES)
    grade = models.CharField("Оценка", max_length=8, blank=True, default="")
    created_at = models.DateTimeField("Создано", auto_now_add=True)

    class Meta:
        ordering = ["academic_year", "quarter", "id"]
        unique_together = ("specialization", "academic_year", "quarter")
        verbose_name = "Оценка за четверть"
        verbose_name_plural = "Оценки за четверть"

    def __str__(self) -> str:
        return f"{self.specialization} · {self.quarter} · {self.grade}"
