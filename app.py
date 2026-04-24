from __future__ import annotations

import os
import sys

from django.core.management import execute_from_command_line


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "django_music_school.settings")
    if len(sys.argv) == 1:
        sys.argv = ["app.py", "runserver", "0.0.0.0:8000"]
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
