from __future__ import annotations

from django.core.management.base import BaseCommand

from school_portal.services import seed_demo_data


class Command(BaseCommand):
    help = "Создает или обновляет демонстрационные данные для Django-версии проекта."

    def handle(self, *args, **options):
        seed_demo_data(force=True)
        self.stdout.write(self.style.SUCCESS("Демо-данные подготовлены."))
