"""WSGI config for compatibility with classic Django deployments."""

import os

from django.core.wsgi import get_wsgi_application


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "municipal_tasks.settings")

application = get_wsgi_application()

