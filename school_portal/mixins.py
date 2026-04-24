from __future__ import annotations

import json

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.http import HttpResponseForbidden
from django.middleware.csrf import get_token


class PortalPageMixin:
    page_title = ""
    page_subtitle = ""
    page_class = ""

    def get_page_state(self) -> dict:
        return {}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        page_state = {"csrf_token": get_token(self.request), **self.get_page_state()}
        context.update(
            {
                "page_title": self.page_title,
                "page_subtitle": self.page_subtitle,
                "page_class": self.page_class,
                "state_json": json.dumps(page_state, ensure_ascii=False),
            }
        )
        return context


class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    allowed_roles: tuple[str, ...] = tuple()
    login_url = "login"

    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.role in self.allowed_roles

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            return HttpResponseForbidden("Недостаточно прав.")
        return super().handle_no_permission()
