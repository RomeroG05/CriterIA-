"""Búsqueda híbrida sobre los PDF: semántica (embeddings) + léxica (BM25), fusionadas con RRF."""
import math
import re
import threading
import time
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np
from django.conf import settings

from criteria import mongo

from .embeddings import embed_queries
from .models import Chunk

CANDIDATES = 30
RRF_K = 60
MAX_PER_PAGE = 2
K1, B = 1.5, 0.75
STOPWORDS = set(
    """a al algo como con contra cual cuando de del desde donde e el ella ellas ellos en entre era es esa ese eso esta
    este esto fue ha hay la las le les lo los mas me mi muy no nos o para pero por que quien se sea segun ser si sin
    sobre son su sus tambien te tiene un una uno unos y ya
    an and are as at be been but by can do does for from had has have how if in into is it its of on or should that the
    their them they this to was were what when where which who why will with would you your
    ao aos as com da das de dela do dos e ela em entre esta foi ha isso mais mas na nas nao no nos num numa o os ou para
    pela pelo por qual quando que se sem ser seu sua sobre tem um uma uns voce""".split()
)


def tokenize(text: str) -> list[str]:
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    return [t for t in re.findall(r"[a-z0-9]{3,}", plain) if t not in STOPWORDS]


@dataclass
class Hit:
    chunk_id: str  # ObjectId en texto: viaja tal cual en el JSON de la API
    document_id: str
    page: int
    title: str
    text: str
    similarity: float
    section: str = ""  # «Art. 14»; vacío en documentos sin articulado
    kind: str = ""  # tipo de documento legible: «Ley», «Guía»…
    country: str = ""
    publisher: str = ""  # organismo que emite el documento, para situarlo en el marco de referencia


class _Index:
    def __init__(self, rows):
        self.ids = [row[0] for row in rows]  # ObjectId de cada fragmento, en el orden de la matriz
        self.documents = np.array([str(row[3]) for row in rows])  # documento de cada fragmento, para acotar la búsqueda
        self.matrix = np.vstack([np.frombuffer(row[1], dtype=np.float32) for row in rows])
        tokens = [tokenize(row[2]) for row in rows]
        self.lengths = np.array([len(t) for t in tokens], dtype=np.float32)
        self.average = float(self.lengths.mean()) or 1.0
        postings = defaultdict(list)
        for position, doc_tokens in enumerate(tokens):
            for term, freq in Counter(doc_tokens).items():
                postings[term].append((position, freq))
        self.postings = {
            term: (np.array([p for p, _ in items]), np.array([f for _, f in items], dtype=np.float32))
            for term, items in postings.items()
        }

    def bm25(self, query: str) -> np.ndarray:
        scores = np.zeros(len(self.ids), dtype=np.float32)
        total = len(self.ids)
        for term in set(tokenize(query)):
            if term not in self.postings:
                continue
            positions, freqs = self.postings[term]
            idf = math.log(1 + (total - len(positions) + 0.5) / (len(positions) + 0.5))
            norm = K1 * (1 - B + B * self.lengths[positions] / self.average)
            scores[positions] += idf * freqs * (K1 + 1) / (freqs + norm)
        return scores


_lock = threading.Lock()
_cached: tuple[int, _Index | None] | None = None  # (versión del corpus, índice)
_checked_at = 0.0


def invalidate() -> None:
    """Olvida el índice de este proceso (tras indexar aquí mismo, o en los tests)."""
    global _cached, _checked_at
    with _lock:
        _cached, _checked_at = None, 0.0


def get_index() -> _Index | None:
    """Índice en memoria. Se reconstruye solo cuando cambia la versión del corpus (corpus_state, que suben la
    indexación y el borrado de documentos); esa versión se lee como mucho cada RAG_INDEX_CHECK_SECONDS, así una
    búsqueda normal no toca la base de datos hasta traer los fragmentos ganadores."""
    global _cached, _checked_at
    with _lock:
        now = time.monotonic()
        if _cached is not None and now - _checked_at < settings.RAG_INDEX_CHECK_SECONDS:
            return _cached[1]
        version = mongo.corpus_version()
        _checked_at = now
        if _cached is None or _cached[0] != version:
            rows = list(Chunk.objects.values_list("id", "embedding", "text", "document_id"))
            _cached = (version, _Index(rows) if rows else None)
        return _cached[1]


def _ranks(scores: np.ndarray, only_positive: bool = False) -> dict[int, int]:
    order = np.argsort(-scores)[:CANDIDATES]
    if only_positive:
        order = order[scores[order] > 0]
    return {int(position): rank for rank, position in enumerate(order)}


def search(query: str | list[str], top_k: int | None = None, timings: dict | None = None,
           documents: set[str] | None = None) -> list[Hit]:
    """Devuelve fragmentos ordenados por relevancia, con su similitud semántica real.

    Acepta varias formulaciones (p. ej. la pregunta original y su traducción al español). Si se pasa `timings`,
    suma ahí embedding_ms (vector de la pregunta, con caché) y search_ms (índice y lectura de los fragmentos).
    Con `documents` (ids en texto) solo se buscan los fragmentos de esos documentos."""
    timings = {} if timings is None else timings
    queries = [query] if isinstance(query, str) else [q for q in query if q.strip()]
    started = time.perf_counter()
    index = get_index()
    if index is None:
        timings["search_ms"] = timings.get("search_ms", 0) + _ms(started)
        return []
    top_k = top_k or settings.RAG_TOP_K
    embedding_started = time.perf_counter()
    vectors = embed_queries(queries, timings)
    embedding_ms = _ms(embedding_started)
    timings["embedding_ms"] = timings.get("embedding_ms", 0) + embedding_ms
    dense = (index.matrix @ vectors.T).max(axis=1)
    lexical = np.max([index.bm25(q) for q in queries], axis=0)
    if documents is not None:  # fuera de esos documentos nada supera el umbral ni puntúa en BM25
        outside = ~np.isin(index.documents, list(documents))
        dense, lexical = np.where(outside, -1.0, dense), np.where(outside, 0.0, lexical)
    fused: dict[int, float] = defaultdict(float)
    for ranks in (_ranks(dense), _ranks(lexical, only_positive=True)):
        for position, rank in ranks.items():
            fused[position] += 1 / (RRF_K + rank)

    ordered = sorted(fused, key=fused.get, reverse=True)
    ordered = [p for p in ordered if dense[p] >= settings.RAG_KEEP_SIMILARITY]
    chunks = Chunk.objects.select_related("document").in_bulk([index.ids[p] for p in ordered])

    hits: list[Hit] = []
    per_page: Counter = Counter()
    for position in ordered:
        chunk = chunks.get(index.ids[position])
        if chunk is None or per_page[(chunk.document_id, chunk.page)] >= MAX_PER_PAGE:
            continue
        per_page[(chunk.document_id, chunk.page)] += 1
        document = chunk.document
        hits.append(
            Hit(str(chunk.id), str(chunk.document_id), chunk.page, document.title, chunk.text, float(dense[position]),
                section=chunk.section, kind=document.get_kind_display() if document.kind else "", country=document.country, publisher=document.publisher)
        )
        if len(hits) == top_k:
            break
    timings["search_ms"] = timings.get("search_ms", 0) + _ms(started) - embedding_ms
    return hits


def hits_for(chunks: list[Chunk], query: str | list[str]) -> list[Hit]:
    """Fragmentos elegidos por otra vía (p. ej. el artículo que nombra la pregunta), como Hit con su similitud real."""
    index = get_index()
    if index is None or not chunks:
        return []
    queries = [query] if isinstance(query, str) else [q for q in query if q.strip()]
    vectors = embed_queries(queries)  # ya calculados por search(): salen de la caché
    positions = {chunk_id: position for position, chunk_id in enumerate(index.ids)}
    loaded = Chunk.objects.select_related("document").in_bulk([c.id for c in chunks])
    hits = []
    for chunk in chunks:
        full, position = loaded.get(chunk.id), positions.get(chunk.id)
        if full is None or position is None:
            continue
        document = full.document
        hits.append(Hit(str(full.id), str(full.document_id), full.page, document.title, full.text,
                        float((index.matrix[position] @ vectors.T).max()), section=full.section,
                        kind=document.get_kind_display() if document.kind else "", country=document.country, publisher=document.publisher))
    return hits


def _ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


def best_similarity(hits: list[Hit]) -> float:
    return max((hit.similarity for hit in hits), default=0.0)
