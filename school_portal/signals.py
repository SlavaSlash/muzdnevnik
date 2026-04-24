from __future__ import annotations

from django.db.models.signals import post_migrate
from django.dispatch import receiver


@receiver(post_migrate)
def ensure_demo_seed(sender, **kwargs):
    if sender.name != "school_portal":
        return
    from .services import seed_demo_data

    seed_demo_data()
