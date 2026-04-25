from __future__ import annotations

from datetime import date

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import FormView, RedirectView, TemplateView

from . import services
from .forms import (
    HomeworkCreateForm,
    HomeworkGradeForm,
    HomeworkUpdateForm,
    InviteForm,
    LoginForm,
    PlanAssignmentForm,
    RegisterForm,
    StudyPlanForm,
)
from .mixins import PortalPageMixin, RoleRequiredMixin
from .models import Homework, Specialization, User
from .utils import current_month_key, month_matrix, month_title, today_iso


class RootRedirectView(RedirectView):
    permanent = False

    def get_redirect_url(self, *args, **kwargs):
        if not self.request.user.is_authenticated:
            return reverse_lazy("login")
        if self.request.user.role == User.ROLE_ADMIN:
            return reverse_lazy("admin_dashboard")
        if self.request.user.role == User.ROLE_TEACHER:
            return reverse_lazy("teacher_dashboard")
        return reverse_lazy("student_dashboard")


class LoginPageView(PortalPageMixin, FormView):
    template_name = "school_portal/auth/login.html"
    form_class = LoginForm
    page_title = "Вход"
    page_class = "guest-page"
    success_url = reverse_lazy("root")

    def form_valid(self, form):
        user = authenticate(
            self.request,
            username=form.cleaned_data["email"],
            password=form.cleaned_data["password"],
        )
        if not user:
            messages.error(self.request, "Неверный email или пароль.")
            return self.form_invalid(form)
        login(self.request, user)
        messages.success(self.request, f"Добро пожаловать, {user.full_name}.")
        return super().form_valid(form)


class RegisterPageView(PortalPageMixin, FormView):
    template_name = "school_portal/auth/register.html"
    form_class = RegisterForm
    page_title = "Регистрация"
    page_class = "guest-page"
    success_url = reverse_lazy("login")

    def form_valid(self, form):
        invite = services.get_invite_by_code(form.cleaned_data["invite_code"])
        if not invite or invite.is_used:
            messages.error(self.request, "Инвайт-код не найден или уже использован.")
            return self.form_invalid(form)
        if services.get_user_by_email(form.cleaned_data["email"]):
            messages.error(self.request, "Пользователь с таким email уже существует.")
            return self.form_invalid(form)
        services.create_user_from_invite(
            full_name=form.cleaned_data["full_name"],
            email=form.cleaned_data["email"],
            password=form.cleaned_data["password"],
            invite=invite,
        )
        messages.success(self.request, "Аккаунт создан. Теперь можно войти.")
        return super().form_valid(form)


class LogoutView(View):
    def post(self, request, *args, **kwargs):
        logout(request)
        messages.success(request, "Вы вышли из системы.")
        return redirect("login")


class AdminDashboardView(RoleRequiredMixin, PortalPageMixin, TemplateView):
    allowed_roles = (User.ROLE_ADMIN,)
    template_name = "school_portal/admin/dashboard.html"
    page_title = "Панель администратора"
    page_subtitle = "Управление доступом, привязками и учебной структурой"
    page_class = "admin-page"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["metrics"] = services.admin_metrics()
        return context


class AdminUsersView(RoleRequiredMixin, PortalPageMixin, TemplateView):
    allowed_roles = (User.ROLE_ADMIN,)
    template_name = "school_portal/admin/users.html"
    page_title = "Пользователи"
    page_subtitle = "Аккаунты, роли и текущие связи в системе"
    page_class = "admin-page"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["users"] = services.list_users()
        return context


class AdminDeleteUserView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_ADMIN,)

    def post(self, request, *args, **kwargs):
        ok, error = services.delete_user(int(request.POST.get("user_id", "0")), request.user.id)
        if not ok:
            messages.error(
                request,
                "Нельзя удалить текущего администратора." if error == "self_delete" else "Пользователь не найден.",
            )
        else:
            messages.success(request, "Пользователь и связанные учебные данные удалены.")
        return redirect("admin_users")


class AdminInvitesView(RoleRequiredMixin, PortalPageMixin, TemplateView):
    allowed_roles = (User.ROLE_ADMIN,)
    template_name = "school_portal/admin/invites.html"
    page_title = "Инвайты"
    page_subtitle = "Выдача доступа и первичных привязок"
    page_class = "admin-page"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "invites": services.list_invites(),
                "plans": services.list_study_plans(),
                "teachers": services.list_teachers(),
                "subjects": services.list_subjects(),
                "form": InviteForm(),
            }
        )
        return context


class AdminCreateInviteView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_ADMIN,)

    def post(self, request, *args, **kwargs):
        form = InviteForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Не удалось создать инвайт. Проверьте форму.")
            return redirect("admin_invites")
        invite = services.create_invite(
            role=form.cleaned_data["role"],
            study_plan=form.cleaned_data["study_plan"],
            teacher=form.cleaned_data["teacher"],
            subject=form.cleaned_data["subject"],
            specialization_title=form.cleaned_data["specialization_title"],
            note=form.cleaned_data["note"],
        )
        messages.success(request, f"Создан новый код: {invite.code}")
        return redirect("admin_invites")


class AdminPlansView(RoleRequiredMixin, PortalPageMixin, TemplateView):
    allowed_roles = (User.ROLE_ADMIN,)
    template_name = "school_portal/admin/plans.html"
    page_title = "Учебные планы"
    page_subtitle = "Планы и шаблоны распределения по предметам"
    page_class = "admin-page"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "plans": services.list_study_plans(),
                "templates": services.list_plan_assignment_templates(),
                "teachers": services.list_teachers(),
                "subjects": services.list_subjects(),
                "plan_form": StudyPlanForm(),
                "assignment_form": PlanAssignmentForm(),
            }
        )
        return context


class AdminCreatePlanView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_ADMIN,)

    def post(self, request, *args, **kwargs):
        form = StudyPlanForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Не удалось создать учебный план.")
            return redirect("admin_plans")
        services.create_study_plan(form.cleaned_data["title"], form.cleaned_data["description"])
        messages.success(request, "Учебный план создан.")
        return redirect("admin_plans")


class AdminCreatePlanAssignmentView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_ADMIN,)

    def post(self, request, *args, **kwargs):
        form = PlanAssignmentForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Не удалось добавить шаблон привязки.")
            return redirect("admin_plans")
        services.create_plan_assignment_template(**form.cleaned_data)
        messages.success(request, "Шаблон привязки добавлен в учебный план.")
        return redirect("admin_plans")


class AdminDeletePlanAssignmentView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_ADMIN,)

    def post(self, request, *args, **kwargs):
        ok = services.delete_plan_assignment_template(int(request.POST.get("template_id", "0")))
        messages.success(request, "Шаблон привязки удален." if ok else "Шаблон привязки не найден.")
        return redirect("admin_plans")


class TeacherDashboardView(RoleRequiredMixin, PortalPageMixin, TemplateView):
    allowed_roles = (User.ROLE_TEACHER,)
    template_name = "school_portal/teacher/dashboard.html"
    page_title = "Кабинет преподавателя"
    page_subtitle = "Журнал, оценки, посещаемость и домашние задания"
    page_class = "teacher-page"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["stats"] = services.teacher_dashboard_data(self.request.user.id)
        return context


class TeacherJournalView(RoleRequiredMixin, PortalPageMixin, TemplateView):
    allowed_roles = (User.ROLE_TEACHER,)
    template_name = "school_portal/teacher/journal.html"
    page_title = "Журнал"
    page_subtitle = "Оценки, бумажная сетка, четверти и программа ученика"
    page_class = "teacher-journal-page"

    def get_page_state(self) -> dict:
        return {"month": current_month_key()}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["specializations"] = services.teacher_specializations(self.request.user.id)
        context["initial_month"] = current_month_key()
        return context


class TeacherJournalDataView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_TEACHER,)

    def get(self, request, *args, **kwargs):
        specialization_id = int(request.GET.get("specialization_id", "0"))
        if not Specialization.objects.filter(id=specialization_id, teacher=request.user).exists():
            return JsonResponse({"error": "forbidden"}, status=403)
        month_key = request.GET.get("month", current_month_key())
        payload = services.journal_by_month(specialization_id, month_key)
        days = []
        for day in month_matrix(month_key):
            lesson_date = f"{month_key}-{day:02d}"
            day_payload = payload["days"].get(lesson_date, {})
            days.append(
                {
                    "date": lesson_date,
                    "day": day,
                    "mark": day_payload.get("display_mark", ""),
                    "has_homework": bool(day_payload.get("homework")),
                    "entry_count": len(day_payload.get("entries", [])),
                }
            )
        return JsonResponse(
            {
                "specialization": payload["specialization"],
                "month_title": month_title(month_key),
                "average": payload["average"],
                "lesson_count": payload["lesson_count"],
                "absences": payload["absences"],
                "days": days,
                "sheet": services.journal_sheet_by_month(specialization_id, month_key),
                "quarters": services.quarter_summary_by_anchor(specialization_id, month_key),
            },
            json_dumps_params={"ensure_ascii": False},
        )


class TeacherJournalUpdateView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_TEACHER,)

    def post(self, request, *args, **kwargs):
        specialization_id = int(request.POST.get("specialization_id", "0"))
        if not Specialization.objects.filter(id=specialization_id, teacher=request.user).exists():
            return JsonResponse({"error": "forbidden"}, status=403)
        ok, error = services.set_day_marks(
            specialization_id=specialization_id,
            lesson_date=request.POST.get("lesson_date", ""),
            raw_value=request.POST.get("mark", ""),
        )
        if not ok:
            return JsonResponse({"error": error}, status=422)
        return JsonResponse({"ok": True})


class TeacherProgramUpdateView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_TEACHER,)

    def post(self, request, *args, **kwargs):
        specialization_id = int(request.POST.get("specialization_id", "0"))
        ok, value = services.set_program_notes(
            specialization_id=specialization_id,
            teacher_id=request.user.id,
            notes=request.POST.get("program_notes", ""),
        )
        if not ok:
            return JsonResponse({"error": value}, status=403)
        return JsonResponse({"ok": True, "program_notes": value}, json_dumps_params={"ensure_ascii": False})


class TeacherQuarterUpdateView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_TEACHER,)

    def post(self, request, *args, **kwargs):
        ok, value = services.set_quarter_grade(
            specialization_id=int(request.POST.get("specialization_id", "0")),
            teacher_id=request.user.id,
            month_key=request.POST.get("month", current_month_key()),
            quarter=request.POST.get("quarter", ""),
            grade=request.POST.get("grade", ""),
        )
        if not ok:
            return JsonResponse({"error": value}, status=422)
        return JsonResponse({"ok": True, "grade": value}, json_dumps_params={"ensure_ascii": False})


class TeacherHomeworkView(RoleRequiredMixin, PortalPageMixin, TemplateView):
    allowed_roles = (User.ROLE_TEACHER,)
    template_name = "school_portal/teacher/homework.html"
    page_title = "Домашние задания"
    page_subtitle = "Задания, редактирование и контроль выполнения"
    page_class = "teacher-homework-page"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["specializations"] = services.teacher_specializations(self.request.user.id)
        context["tasks"] = services.list_homework_for_teacher(self.request.user.id)
        context["create_form"] = HomeworkCreateForm(teacher=self.request.user)
        context["grade_form"] = HomeworkGradeForm()
        return context


class TeacherCreateHomeworkView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_TEACHER,)

    def post(self, request, *args, **kwargs):
        form = HomeworkCreateForm(request.POST, teacher=request.user)
        if not form.is_valid():
            messages.error(request, "Не удалось назначить домашнее задание.")
            return redirect("teacher_homework")
        specialization = form.cleaned_data["specialization"]
        if specialization.teacher_id != request.user.id:
            messages.error(request, "Недостаточно прав.")
            return redirect("teacher_homework")
        services.create_homework(
            specialization=specialization,
            due_date=form.cleaned_data["due_date"].isoformat(),
            title=form.cleaned_data["title"],
            description=form.cleaned_data["description"],
        )
        messages.success(request, "Домашнее задание назначено.")
        return redirect("teacher_homework")


class TeacherUpdateHomeworkView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_TEACHER,)

    def post(self, request, *args, **kwargs):
        homework = get_object_or_404(Homework.objects.select_related("specialization"), id=request.POST.get("homework_id", "0"))
        if homework.specialization.teacher_id != request.user.id:
            messages.error(request, "Недостаточно прав.")
            return redirect("teacher_homework")
        form = HomeworkUpdateForm(request.POST, teacher=request.user)
        if not form.is_valid():
            messages.error(request, "Не удалось обновить домашнее задание.")
            return redirect("teacher_homework")
        specialization = form.cleaned_data["specialization"]
        if specialization.teacher_id != request.user.id:
            messages.error(request, "Недостаточно прав.")
            return redirect("teacher_homework")
        services.update_homework(
            homework=homework,
            specialization=specialization,
            due_date=form.cleaned_data["due_date"].isoformat(),
            title=form.cleaned_data["title"],
            description=form.cleaned_data["description"],
        )
        messages.success(request, "Домашнее задание обновлено.")
        return redirect("teacher_homework")


class TeacherDeleteHomeworkView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_TEACHER,)

    def post(self, request, *args, **kwargs):
        homework = get_object_or_404(Homework.objects.select_related("specialization"), id=request.POST.get("homework_id", "0"))
        if homework.specialization.teacher_id != request.user.id:
            messages.error(request, "Недостаточно прав.")
            return redirect("teacher_homework")
        services.delete_homework(homework)
        messages.success(request, "Домашнее задание удалено.")
        return redirect("teacher_homework")


class TeacherGradeHomeworkView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_TEACHER,)

    def post(self, request, *args, **kwargs):
        homework = get_object_or_404(Homework.objects.select_related("specialization"), id=request.POST.get("homework_id", "0"))
        if homework.specialization.teacher_id != request.user.id:
            messages.error(request, "Недостаточно прав.")
            return redirect("teacher_homework")
        form = HomeworkGradeForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Оценка должна быть числом от 1 до 5.")
            return redirect("teacher_homework")
        ok, _error = services.grade_homework(homework=homework, grade=form.cleaned_data["grade"])
        if not ok:
            messages.error(request, "Оценка должна быть числом от 1 до 5.")
        else:
            messages.success(request, "Оценка за домашнее задание синхронизирована с журналом.")
        return redirect("teacher_homework")


class StudentDashboardView(RoleRequiredMixin, PortalPageMixin, TemplateView):
    allowed_roles = (User.ROLE_STUDENT,)
    template_name = "school_portal/student/dashboard.html"
    page_title = "Личный кабинет ученика"
    page_subtitle = "Дневник, домашние задания, оценки и прогресс"
    page_class = "student-page"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["stats"] = services.student_dashboard_data(self.request.user.id)
        return context


class StudentDiaryView(RoleRequiredMixin, PortalPageMixin, TemplateView):
    allowed_roles = (User.ROLE_STUDENT,)
    template_name = "school_portal/student/diary.html"
    page_title = "Дневник"
    page_subtitle = "Актуальные задания по неделям"
    page_class = "student-diary-page"

    def get_page_state(self) -> dict:
        return {"month": current_month_key()}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["specializations"] = services.student_specializations(self.request.user.id)
        context["initial_month"] = current_month_key()
        return context


class StudentDiaryDataView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_STUDENT,)

    def get(self, request, *args, **kwargs):
        specialization_id = int(request.GET.get("specialization_id", "0"))
        if not Specialization.objects.filter(id=specialization_id, student=request.user).exists():
            return JsonResponse({"error": "forbidden"}, status=403)
        month_key = request.GET.get("month")
        if month_key:
            payload = services.homework_by_month(request.user.id, specialization_id, month_key)
        else:
            payload = services.homework_by_week(request.user.id, specialization_id, request.GET.get("week", today_iso()))
        # Render a fully "lined" month for the student, including empty days.
        # `payload["month_days"]` is sparse (only days with marks/homework), so expand it here.
        month_key = payload["month"]
        start_date = date.fromisoformat(f"{month_key}-01")
        next_month = date(
            start_date.year + (1 if start_date.month == 12 else 0),
            1 if start_date.month == 12 else start_date.month + 1,
            1,
        )
        month_days = []
        day_lookup = payload.get("month_days") or {}
        for day in range(1, (next_month - start_date).days + 1):
            day_iso = f"{month_key}-{day:02d}"
            day_data = day_lookup.get(day_iso, {}) or {}
            month_days.append(
                {
                    "date": day_iso,
                    "day": day,
                    "mark": day_data.get("display_mark", ""),
                    "has_homework": bool(day_data.get("homework")),
                }
            )
        return JsonResponse(
            {
                "week_start": payload["week_start"],
                "week_end": payload["week_end"],
                "items": payload["items"],
                "month": payload["month"],
                "month_average": payload["month_average"],
                "month_days": month_days,
                "specialization": payload["specialization"],
                "sheet": services.student_sheet_by_month(request.user.id, payload["month"]),
            },
            json_dumps_params={"ensure_ascii": False},
        )


class StudentToggleHomeworkView(RoleRequiredMixin, View):
    allowed_roles = (User.ROLE_STUDENT,)

    def post(self, request, *args, **kwargs):
        homework = get_object_or_404(Homework.objects.select_related("specialization"), id=request.POST.get("homework_id", "0"))
        if homework.specialization.student_id != request.user.id:
            return JsonResponse({"error": "forbidden"}, status=403)
        services.toggle_homework_done(homework=homework)
        return JsonResponse({"ok": True})
