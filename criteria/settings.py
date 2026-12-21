"""Configuración de CriterIA. Los valores del entorno se leen de `.env`."""
import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


# Apagado salvo que el .env lo active: con DEBUG, cualquier error muestra la traza, las rutas y la configuración.
DEBUG = _bool("DJANGO_DEBUG", False)
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("Define DJANGO_SECRET_KEY cuando DJANGO_DEBUG=false.")
    SECRET_KEY = "solo-desarrollo-no-usar-en-produccion"
ALLOWED_HOSTS = _list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")
# Orígenes desde los que se aceptan formularios y llamadas a la API cuando el sitio se publica con otro dominio
# (p. ej. https://criteria.example.org o un túnel de ngrok). Con esquema: «https://dominio».
CSRF_TRUSTED_ORIGINS = _list("DJANGO_CSRF_TRUSTED_ORIGINS")

# --- HTTPS ---
# Solo cuando el sitio se sirve por HTTPS: la evaluación local va por http y estas opciones la romperían.
HTTPS = _bool("DJANGO_HTTPS", False)
if HTTPS:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "3600"))
# Detrás de un proxy que termina el HTTPS (nginx, un balanceador): Django sabe que la petición original era segura
# por esta cabecera. Solo si el proxy la fija siempre; si no, un cliente podría falsearla.
if _bool("DJANGO_BEHIND_HTTPS_PROXY", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Cabecera con la IP del cliente cuando hay un proxy delante (p. ej. HTTP_X_FORWARDED_FOR). Vacía: se usa la
# dirección de la conexión, que detrás de un proxy es la del proxy para todos (chat/views.py, client_ip).
TRUSTED_PROXY_HEADER = os.getenv("TRUSTED_PROXY_HEADER", "").strip().upper().replace("-", "_")

INSTALLED_APPS = [
    # Las apps de Django con modelos propios usan ObjectId como clave primaria (criteria/apps.py).
    "criteria.apps.MongoAdminConfig",
    "criteria.apps.MongoAuthConfig",
    "criteria.apps.MongoContentTypesConfig",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "corpus",
    "chat",
    "frontend",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Sirve /static/ (lo que deja collectstatic en STATIC_ROOT) también con DEBUG=false, sin un servidor web delante.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "criteria.urls"
WSGI_APPLICATION = "criteria.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --- Base de datos: MongoDB ---
# Un solo MongoClient por proceso: django_mongodb_backend lo crea en la primera consulta y lo comparten todas las
# peticiones e hilos (su propio pool de conexiones). Las colecciones auxiliares (caché, caché de embeddings,
# estado del corpus) usan ese mismo cliente (criteria/mongo.py).
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://127.0.0.1:27017/?directConnection=true")
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "criteria")
DATABASES = {
    "default": {
        "ENGINE": "django_mongodb_backend",
        "HOST": MONGODB_URI,
        "NAME": MONGODB_DB_NAME,
        "OPTIONS": {"serverSelectionTimeoutMS": int(os.getenv("MONGODB_TIMEOUT_MS", "5000")), "appname": "criteria"},
    }
}
DATABASE_ROUTERS = ["django_mongodb_backend.routers.MongoRouter"]
# Migraciones de admin, auth y contenttypes regeneradas para ObjectId (las de Django usan enteros).
MIGRATION_MODULES = {
    "admin": "mongo_migrations.admin",
    "auth": "mongo_migrations.auth",
    "contenttypes": "mongo_migrations.contenttypes",
}

# Caché de Django (resúmenes de la conversación, límites de uso) en la colección `cache`, compartida por todos los
# procesos y con caducidad por índice TTL.
CACHES = {"default": {"BACKEND": "criteria.cache.MongoCache", "LOCATION": "cache"}}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "accounts:login"
CSRF_FAILURE_VIEW = "chat.api.csrf_failure"
LOGIN_REDIRECT_URL = "chat:home"
LOGOUT_REDIRECT_URL = "chat:home"

LANGUAGE_CODE = "es"
LANGUAGES = [("es", "Español"), ("en", "English"), ("pt", "Português")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "America/Guayaquil"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = Path(os.getenv("DJANGO_STATIC_ROOT", BASE_DIR / "staticfiles"))  # destino de collectstatic
# Comprimidos (gzip/brotli) sin renombrar: los recursos de Vite ya llevan su huella en el nombre.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}


def _hashed_asset(path: str, url: str) -> bool:
    """Recursos de Vite con huella en el nombre (dist/assets/main-CKq9MbA6.js): no cambian nunca, caché de un año."""
    return "/dist/assets/" in url


WHITENOISE_IMMUTABLE_FILE_TEST = _hashed_asset
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "media/"
DEFAULT_AUTO_FIELD = "django_mongodb_backend.fields.ObjectIdAutoField"

# --- Interfaz React (Vite) ---
# Vacío: se sirven los recursos compilados de static/dist (npm run build).
# Con el servidor de Vite en marcha (npm run dev), VITE_DEV_SERVER=http://localhost:5173 activa la recarga en caliente.
VITE_DEV_SERVER = os.getenv("VITE_DEV_SERVER", "").rstrip("/")
VITE_MANIFEST = BASE_DIR / "static" / "dist" / ".vite" / "manifest.json"

# --- Identidad del asistente ---
PRODUCT_NAME = "CriterIA"
ASSISTANT_NAME = "CriterIA"

# --- IA local ---
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_CHAT_MODEL = os.getenv("OLLAMA_CHAT_MODEL", "qwen3.5:4b")
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "bge-m3")
# Ventana de contexto de TODAS las llamadas al modelo de chat. Debe ser la misma en todas: si cambia entre
# llamadas, Ollama recarga el modelo. Cada llamada comprueba que su prompt y su salida caben (chat/budget.py).
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
# Segundos sin respuesta de Ollama antes de abandonar una llamada (en streaming cuenta entre fragmentos).
# Incluye la primera carga del modelo en la GPU, que puede tardar.
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "180"))


def _keep_alive(value: str) -> int | str:
    value = value.strip()
    return int(value) if value.lstrip("-").isdigit() else value  # -1: siempre cargado; "30m": media hora


# Cuánto tiempo deja Ollama cada modelo en memoria tras usarlo. -1 = indefinidamente (sin coste de carga).
OLLAMA_KEEP_ALIVE = _keep_alive(os.getenv("OLLAMA_KEEP_ALIVE", "-1"))
# Precarga de ambos modelos al arrancar el servidor (chat/warmup.py).
OLLAMA_WARMUP = _bool("OLLAMA_WARMUP", True)
# Dónde corre el modelo de embeddings: cpu, gpu o auto (gpu solo si la VRAM total alcanza el umbral).
# Chat (qwen3.5:4b, ~3,3 GB) + embeddings (bge-m3, ~1,2 GB) + caché KV y búferes (~0,7-1 GB con 4096 de contexto)
# necesitan unos 6 GB libres; por eso el umbral por defecto es 8 GB (el escritorio y otras apps también usan VRAM).
OLLAMA_EMBED_DEVICE = os.getenv("OLLAMA_EMBED_DEVICE", "auto").strip().lower()
OLLAMA_EMBED_GPU_MIN_VRAM_MB = int(os.getenv("OLLAMA_EMBED_GPU_MIN_VRAM_MB", "8192"))
# Caché de embeddings de preguntas: en memoria (LRU) y en MongoDB (colección embedding_cache, con TTL).
EMBED_CACHE_SIZE = int(os.getenv("EMBED_CACHE_SIZE", "1024"))
EMBED_CACHE_TTL_DAYS = int(os.getenv("EMBED_CACHE_TTL_DAYS", "30"))

# --- Límite de uso ---
# Consultas al chat por cada 10 minutos: por usuario registrado y por IP para invitados. El de invitados deja pasar
# la batería completa de una evaluación (≈25 consultas) aunque varias personas compartan la IP de una red.
CHAT_RATE_USER = int(os.getenv("CHAT_RATE_USER", "200"))
CHAT_RATE_GUEST = int(os.getenv("CHAT_RATE_GUEST", "80"))

# --- Corpus y búsqueda ---
CORPUS_DIR = BASE_DIR / "corpus_pdfs"
CHUNK_WORDS = 180
CHUNK_OVERLAP = 40
RAG_TOP_K = 6
RAG_MIN_SIMILARITY = float(os.getenv("RAG_MIN_SIMILARITY", "0.50"))
RAG_KEEP_SIMILARITY = RAG_MIN_SIMILARITY - 0.08  # fragmentos más débiles no llegan al modelo
RAG_STRONG_SIMILARITY = RAG_MIN_SIMILARITY + 0.05  # evidencia que prevalece sobre el clasificador
# Cada cuántos segundos, como mucho, se comprueba si el corpus cambió (un documento en corpus_state).
RAG_INDEX_CHECK_SECONDS = float(os.getenv("RAG_INDEX_CHECK_SECONDS", "5"))

# Escrituras que no hacen falta para responder (métricas, idioma detectado) se hacen en segundo plano.
# En los tests van en el acto, para que sean deterministas.
TESTING = sys.argv[1:2] == ["test"]
BACKGROUND_WRITES = _bool("BACKGROUND_WRITES", not TESTING)

# El log de cada consulta no incluye el texto de la pregunta salvo que se active (útil al depurar en local).
LOG_QUERY_TEXT = _bool("LOG_QUERY_TEXT", False)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "loggers": {
        # Una línea JSON por consulta con el tiempo de cada etapa (chat/metrics.py).
        "criteria.metrics": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "chat": {"handlers": ["console"], "level": "INFO"},
        "corpus": {"handlers": ["console"], "level": "INFO"},
    },
}


# --- Lectura en voz alta local (Piper): una voz por idioma, en voices/ ---
PIPER_VOICES_DIR = BASE_DIR / "voices"
PIPER_VOICES = {
    "es": os.getenv("PIPER_VOICE_ES", "es_MX-claude-high"),
    "en": os.getenv("PIPER_VOICE_EN", "en_US-lessac-medium"),
    "pt": os.getenv("PIPER_VOICE_PT", "pt_BR-faber-medium"),
}

# --- Voz local ---
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
# auto: GPU NVIDIA si hay una y están cuBLAS 12 y cuDNN 9 (ver chat/speech.py); si no, CPU. cpu o cuda lo fuerzan.
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "auto").strip().lower()
