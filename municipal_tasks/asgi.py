"""ASGI config for municipal_tasks."""

import os

from django.core.asgi import get_asgi_application


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "municipal_tasks.settings")

application = get_asgi_application()

