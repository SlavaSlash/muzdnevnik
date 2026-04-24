from __future__ import annotations

from django import forms

from .models import Homework, InviteCode, Specialization, StudyPlan, StudyPlanAssignmentTemplate, User


class LoginForm(forms.Form):
    email = forms.EmailField(label="Email")
    password = forms.CharField(label="Пароль", widget=forms.PasswordInput)


class RegisterForm(forms.Form):
    full_name = forms.CharField(label="ФИО", max_length=255)
    email = forms.EmailField(label="Email")
    password = forms.CharField(label="Пароль", widget=forms.PasswordInput)
    invite_code = forms.CharField(label="Инвайт-код", max_length=255)


class InviteForm(forms.ModelForm):
    class Meta:
        model = InviteCode
        fields = ["role", "study_plan", "teacher", "subject", "specialization_title", "note"]
        widgets = {
            "note": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["teacher"].queryset = User.objects.filter(role=User.ROLE_TEACHER).order_by("full_name")


class StudyPlanForm(forms.ModelForm):
    class Meta:
        model = StudyPlan
        fields = ["title", "description"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
        }


class PlanAssignmentForm(forms.ModelForm):
    class Meta:
        model = StudyPlanAssignmentTemplate
        fields = [
            "study_plan",
            "teacher",
            "subject",
            "title",
            "education_mode",
            "group_name",
            "weekly_hours",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["teacher"].queryset = User.objects.filter(role=User.ROLE_TEACHER).order_by("full_name")


class HomeworkCreateForm(forms.ModelForm):
    class Meta:
        model = Homework
        fields = ["specialization", "due_date", "title", "description"]
        widgets = {
            "due_date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 5}),
        }

    def __init__(self, *args, teacher=None, **kwargs):
        super().__init__(*args, **kwargs)
        if teacher is not None:
            self.fields["specialization"].queryset = (
                Specialization.objects.filter(teacher=teacher)
                .select_related("student", "subject")
                .order_by("student__full_name", "subject__name", "group_name")
            )


class HomeworkUpdateForm(HomeworkCreateForm):
    pass


class HomeworkGradeForm(forms.Form):
    grade = forms.CharField(label="Оценка", required=False, max_length=8)
