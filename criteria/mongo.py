"""Acceso directo a MongoDB para lo que no es un modelo de Django: caché, caché de embeddings y estado del corpus.

Usa el MongoClient de la conexión de Django (uno por proceso, con su pool), así nunca se reconecta por petición
y, en los tests, todo va a la base de datos de prueba. También ofrece `in_background` para escrituras que no
hacen falta para responder al usuario.
"""
import logging
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.db import connections

log = logging.getLogger(__name__)

CACHE = "cache"
EMBEDDING_CACHE = "embedding_cache"
CORPUS_STATE = "corpus_state"

_writer = ThreadPoolExecutor(max_workers=2, thread_name_prefix="mongo-write")


def collection(name: str):
    """Colección de la base de datos de Django (la de prueba durante los tests)."""
    return connections["default"].get_collection(name)


def _run(fn, args, kwargs):
    try:
        fn(*args, **kwargs)
    except Exception:
        log.exception("Falló una escritura en segundo plano (%s)", getattr(fn, "__name__", fn))
    finally:
        connections.close_all()  # el hilo no es una petición: devuelve su conexión de Django


def in_background(fn, *args, **kwargs) -> None:
    """Ejecuta una escritura sin bloquear la respuesta. Con BACKGROUND_WRITES=false (tests) se hace en el acto."""
    if settings.BACKGROUND_WRITES:
        _writer.submit(_run, fn, args, kwargs)
    else:
        fn(*args, **kwargs)


def corpus_version() -> int:
    """Versión del corpus: cambia cada vez que se indexa o se borra un documento."""
    state = collection(CORPUS_STATE).find_one({"_id": "chunks"}, {"version": 1})
    return state["version"] if state else 0


def bump_corpus_version() -> None:
    collection(CORPUS_STATE).update_one({"_id": "chunks"}, {"$inc": {"version": 1}}, upsert=True)


def ensure_indexes() -> None:
    """Índices de las colecciones auxiliares. Idempotente: lo llama una migración.

    En `cache` y `embedding_cache` la clave (el hash de la consulta) es el `_id`, que ya tiene índice único."""
    from pymongo import ASCENDING
    from pymongo.errors import OperationFailure

    collection(CACHE).create_index([("expires_at", ASCENDING)], name="cache_ttl", expireAfterSeconds=0)
    ttl = settings.EMBED_CACHE_TTL_DAYS * 86400
    try:
        collection(EMBEDDING_CACHE).create_index([("created_at", ASCENDING)], name="embedding_ttl", expireAfterSeconds=ttl)
    except OperationFailure:  # ya existía con otro TTL: se ajusta sin recrearlo
        database = connections["default"].database
        database.command("collMod", EMBEDDING_CACHE, index={"name": "embedding_ttl", "expireAfterSeconds": ttl})
