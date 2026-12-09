"""Embeddings locales con Ollama (bge-m3).

Dónde corren se decide con OLLAMA_EMBED_DEVICE (cpu, gpu o auto; ver settings). Las preguntas pasan por una caché
de dos niveles: un LRU en memoria del proceso y la colección `embedding_cache` de MongoDB (compartida por los
procesos, con TTL). La indexación de PDF no usa la caché: cada fragmento se calcula una sola vez.
"""
import hashlib
import logging
import re
import shutil
import subprocess
import threading
import unicodedata
from collections import OrderedDict
from datetime import datetime, timezone
from functools import lru_cache

import numpy as np
import ollama
from bson.binary import Binary
from django.conf import settings

from criteria import mongo

log = logging.getLogger(__name__)

BATCH = 32


@lru_cache(maxsize=1)
def total_vram_mb() -> int | None:
    """VRAM total de la GPU NVIDIA más grande, o None si no hay (o no se puede consultar)."""
    if not shutil.which("nvidia-smi"):
        return None
    try:
        output = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5, check=True,
        ).stdout
        return max(int(line) for line in output.split() if line.strip().isdigit())
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


@lru_cache(maxsize=1)
def device() -> str:
    """'cpu' o 'gpu'. En auto, la GPU solo si su VRAM total alcanza OLLAMA_EMBED_GPU_MIN_VRAM_MB: así el modelo de
    chat nunca pierde capas de GPU por culpa del de embeddings."""
    choice = settings.OLLAMA_EMBED_DEVICE
    if choice not in {"cpu", "gpu"}:
        vram = total_vram_mb()
        choice = "gpu" if vram and vram >= settings.OLLAMA_EMBED_GPU_MIN_VRAM_MB else "cpu"
        log.info("Embeddings en %s (auto: VRAM %s MB, umbral %s MB)", choice.upper(), vram or "desconocida",
                 settings.OLLAMA_EMBED_GPU_MIN_VRAM_MB)
    return choice


def _options() -> dict:
    return {"num_gpu": 0} if device() == "cpu" else {}  # sin num_gpu, Ollama carga en GPU todo lo que quepa


def _client() -> ollama.Client:
    return ollama.Client(host=settings.OLLAMA_HOST, timeout=settings.OLLAMA_TIMEOUT)


def _normalize(matrix: np.ndarray) -> np.ndarray:
    return matrix / np.clip(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-9, None)


def embed_texts(texts: list[str]) -> np.ndarray:
    """Vectores normalizados (float32), uno por texto, sin caché."""
    client = _client()
    vectors = []
    for start in range(0, len(texts), BATCH):
        response = client.embed(
            model=settings.OLLAMA_EMBED_MODEL,
            input=texts[start : start + BATCH],
            options=_options(),
            keep_alive=settings.OLLAMA_KEEP_ALIVE,
        )
        vectors.extend(response["embeddings"])
    return _normalize(np.asarray(vectors, dtype=np.float32))


# ---------- Caché de preguntas ----------

_SPACES = re.compile(r"\s+")
_memory: OrderedDict[str, np.ndarray] = OrderedDict()
_memory_lock = threading.Lock()


def cache_key(text: str) -> str:
    """Hash del texto normalizado (Unicode NFC y espacios colapsados) y del modelo que lo calcula.
    Las mayúsculas se conservan: bge-m3 las distingue y cambiarlas alteraría el vector."""
    normalized = _SPACES.sub(" ", unicodedata.normalize("NFC", text)).strip()
    return hashlib.sha256(f"{settings.OLLAMA_EMBED_MODEL}\x1f{normalized}".encode()).hexdigest()


def _remember(key: str, vector: np.ndarray) -> None:
    with _memory_lock:
        _memory[key] = vector
        _memory.move_to_end(key)
        while len(_memory) > settings.EMBED_CACHE_SIZE:
            _memory.popitem(last=False)


def _store(rows: list[tuple[str, np.ndarray]]) -> None:
    now = datetime.now(timezone.utc)
    collection = mongo.collection(mongo.EMBEDDING_CACHE)
    for key, vector in rows:
        collection.update_one(
            {"_id": key},
            {"$setOnInsert": {"model": settings.OLLAMA_EMBED_MODEL, "dims": int(vector.shape[0]),
                              "vector": Binary(vector.astype(np.float32).tobytes()), "created_at": now}},
            upsert=True,
        )


def embed_queries(texts: list[str], stats: dict | None = None) -> np.ndarray:
    """Como embed_texts, pero con caché. `stats` recibe cuántos vectores salieron de cada nivel."""
    keys = [cache_key(t) for t in texts]
    found: dict[str, np.ndarray] = {}
    with _memory_lock:
        for key in keys:
            if key in _memory:
                _memory.move_to_end(key)
                found[key] = _memory[key]
    memory_hits = len(found)

    pending = [k for k in dict.fromkeys(keys) if k not in found]
    if pending:
        try:
            for row in mongo.collection(mongo.EMBEDDING_CACHE).find({"_id": {"$in": pending}, "model": settings.OLLAMA_EMBED_MODEL}):
                vector = np.frombuffer(row["vector"], dtype=np.float32)
                found[row["_id"]] = vector
                _remember(row["_id"], vector)
        except Exception:  # sin MongoDB la búsqueda sigue funcionando: solo se pierde la caché
            log.warning("No se pudo leer la caché de embeddings", exc_info=True)
    stored_hits = len(found) - memory_hits

    missing = list(dict.fromkeys(k for k in keys if k not in found))
    if missing:
        text_for = dict(zip(keys, texts))
        vectors = embed_texts([text_for[k] for k in missing])
        computed = list(zip(missing, vectors))
        for key, vector in computed:
            found[key] = vector
            _remember(key, vector)
        mongo.in_background(_store, computed)

    if stats is not None:
        stats.update(embedding_cache_memory=memory_hits, embedding_cache_mongo=stored_hits, embedding_computed=len(missing))
    return np.vstack([found[k] for k in keys])


def warm_up() -> None:
    """Carga el modelo de embeddings en memoria (con el mismo dispositivo que usarán las consultas)."""
    embed_texts(["precarga"])
