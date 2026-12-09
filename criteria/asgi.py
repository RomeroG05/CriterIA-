"""
ASGI config for criteria project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.1/howto/deployment/asgi/
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'criteria.settings')

application = get_asgi_application()

# Precarga de modelos, MongoDB e índice en segundo plano (OLLAMA_WARMUP). runserver también pasa por aquí.
from chat import warmup  # noqa: E402

warmup.start()
