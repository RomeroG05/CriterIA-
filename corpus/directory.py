"""Ficha en memoria de los documentos listos: título, tipo, país, año y otros nombres.

Reconocer en una pregunta los documentos y países que nombra no debe costar una consulta a la base de datos por
pregunta. Como el índice de búsqueda (retrieval.get_index), la ficha se rehace solo cuando cambia la versión del
corpus, que se lee como mucho cada RAG_INDEX_CHECK_SECONDS; guardar o borrar un documento sube esa versión.
"""
import threading
import time
from dataclasses import dataclass

from django.conf import settings

from criteria import mongo

from .models import Document


@dataclass(frozen=True)
class Entry:
    pk: object
    title: str
    kind: str
    country: str
    media: str
    year: int | None
    aliases: tuple[str, ...]


_lock = threading.Lock()
_cached: tuple[int, list[Entry]] | None = None  # (versión del corpus, fichas)
_checked_at = 0.0


def invalidate() -> None:
    """Olvida la ficha de este proceso: la siguiente consulta la rehace."""
    global _cached, _checked_at
    with _lock:
        _cached, _checked_at = None, 0.0


def entries() -> list[Entry]:
    global _cached, _checked_at
    with _lock:
        now = time.monotonic()
        if _cached is not None and now - _checked_at < settings.RAG_INDEX_CHECK_SECONDS:
            return _cached[1]
        version = mongo.corpus_version()
        _checked_at = now
        if _cached is None or _cached[0] != version:
            rows = Document.objects.filter(status=Document.Status.READY).values_list(
                "pk", "title", "kind", "country", "media", "year", "aliases")
            _cached = (version, [Entry(pk, title, kind, country, media, year, split_aliases(aliases))
                                 for pk, title, kind, country, media, year, aliases in rows])
        return _cached[1]


def split_aliases(raw: str) -> tuple[str, ...]:
    """«ley de medios | ley 26.522» → («ley de medios», «ley 26.522»)."""
    return tuple(alias.strip() for alias in (raw or "").split("|") if alias.strip())
