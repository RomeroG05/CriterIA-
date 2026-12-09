"""
WSGI config for criteria project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.1/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'criteria.settings')

application = get_wsgi_application()

# Precarga de modelos, MongoDB e índice en segundo plano (OLLAMA_WARMUP). runserver también pasa por aquí.
from chat import warmup  # noqa: E402

warmup.start()
