from __future__ import annotations

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Homework, InviteCode, JournalEntry, Specialization, StudyPlan, StudyPlanAssignmentTemplate, StudyPlanSubject, Subject, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("email", "full_name", "role", "study_plan", "is_staff", "is_active")
    list_filter = ("role", "is_staff", "is_active", "study_plan")
    search_fields = ("email", "full_name", "username")
    ordering = ("email",)
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Личные данные", {"fields": ("email", "full_name", "role", "avatar", "study_plan")}),
        ("Права", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Даты", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "username", "full_name", "role", "password1", "password2", "is_staff", "is_active"),
            },
        ),
    )


@admin.register(StudyPlan)
class StudyPlanAdmin(admin.ModelAdmin):
    list_display = ("title", "created_at")
    search_fields = ("title",)


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "is_group", "color")
    list_filter = ("is_group",)
    search_fields = ("name",)


@admin.register(InviteCode)
class InviteCodeAdmin(admin.ModelAdmin):
    list_display = ("code", "role", "study_plan", "teacher", "subject", "is_used", "created_at")
    list_filter = ("role", "is_used", "study_plan")
    search_fields = ("code", "note", "specialization_title")


@admin.register(StudyPlanAssignmentTemplate)
class StudyPlanAssignmentTemplateAdmin(admin.ModelAdmin):
    list_display = ("study_plan", "subject", "teacher", "education_mode", "group_name", "weekly_hours")
    list_filter = ("education_mode", "study_plan")
    search_fields = ("title", "group_name", "subject__name", "teacher__full_name")


@admin.register(Specialization)
class SpecializationAdmin(admin.ModelAdmin):
    list_display = ("student", "subject", "teacher", "education_mode", "group_name", "weekly_hours")
    list_filter = ("education_mode", "subject")
    search_fields = ("student__full_name", "teacher__full_name", "subject__name", "title")


@admin.register(Homework)
class HomeworkAdmin(admin.ModelAdmin):
    list_display = ("title", "specialization", "due_date", "student_done", "teacher_grade")
    list_filter = ("student_done", "due_date")
    search_fields = ("title", "description", "specialization__student__full_name")


@admin.register(JournalEntry)
class JournalEntryAdmin(admin.ModelAdmin):
    list_display = ("specialization", "lesson_date", "slot", "mark", "entry_type", "source_type")
    list_filter = ("entry_type", "source_type", "lesson_date")
    search_fields = ("specialization__student__full_name", "specialization__subject__name", "mark")


admin.site.register(StudyPlanSubject)
