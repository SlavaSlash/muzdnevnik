from __future__ import annotations

from django.apps import AppConfig


class SchoolPortalConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "school_portal"
    verbose_name = "Музыкальная школа"

    def ready(self):
        from . import signals  # noqa: F401
