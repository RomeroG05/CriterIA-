"""Errores de la API con un mismo formato: `{"error": ...}` y el estado HTTP que corresponde.

- 400: el cuerpo no es JSON válido o le falta un dato.
- 401: hace falta iniciar sesión (las llamadas de la interfaz, en lugar de redirigir al acceso).
- 403: el token CSRF falta o no es válido.
- 404: el recurso no existe o no es del usuario.
- 429 / 5xx: límites y fallos del servidor o de la IA local.

Las páginas HTML conservan las respuestas normales de Django (redirección al acceso, página 404).
"""
import json
from functools import wraps

from django.http import JsonResponse
from django.views import defaults


def json_error(error: str, status: int) -> JsonResponse:
    return JsonResponse({"error": error}, status=status)


def parse_json(request) -> dict | None:
    """Cuerpo JSON de la petición como diccionario, o None si no lo es."""
    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def api_login_required(view):
    """Como login_required, pero responde 401 en JSON: la interfaz lo muestra, no sigue una redirección."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return json_error("auth", 401)
        return view(request, *args, **kwargs)

    return wrapper


def _wants_json(request) -> bool:
    """Las llamadas de la interfaz: todo /api/ y cualquier POST (renombrar, eliminar, generar…)."""
    return request.path.startswith("/api/") or request.method == "POST"


def bad_request(request, exception=None):
    return json_error("bad_request", 400) if _wants_json(request) else defaults.bad_request(request, exception)


def permission_denied(request, exception=None):
    return json_error("forbidden", 403) if _wants_json(request) else defaults.permission_denied(request, exception)


def not_found(request, exception=None):
    return json_error("not_found", 404) if _wants_json(request) else defaults.page_not_found(request, exception)


def server_error(request):
    return json_error("server", 500) if _wants_json(request) else defaults.server_error(request)


def csrf_failure(request, reason=""):
    """CSRF inválido: en la API, JSON (la interfaz pide recargar); en formularios, la página de Django."""
    if _wants_json(request) and not request.path.startswith(("/cuenta/", "/i18n/")):
        return json_error("csrf", 403)
    from django.views.csrf import csrf_failure as default

    return default(request, reason=reason)
