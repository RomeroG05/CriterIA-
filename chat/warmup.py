"""Precarga al arrancar el servidor: modelo de chat, modelo de embeddings, conexión a MongoDB, índice de búsqueda y
modelo de transcripción de voz.

Así la primera pregunta no paga la carga de los modelos (varios segundos) ni la construcción del índice. El modelo
de chat se carga con el mismo num_ctx que usan las consultas: si fuera otro, Ollama lo recargaría en la primera.
Con keep_alive=-1 (OLLAMA_KEEP_ALIVE) quedan en memoria hasta que se pare Ollama.
"""
import logging
import threading
import time

import ollama
from django.conf import settings

log = logging.getLogger(__name__)
_started = False
_lock = threading.Lock()


def _step(name: str, fn, report: dict) -> None:
    started = time.perf_counter()
    try:
        fn()
        report[name] = round((time.perf_counter() - started) * 1000)
    except Exception as exc:  # sin Ollama o sin MongoDB el servidor arranca igual; la consulta lo dirá
        report[name] = f"error: {exc}"
        log.warning("Precarga de %s falló: %s", name, exc)


def warm_up() -> dict:
    """Carga todo y devuelve cuánto tardó cada paso (ms) o el error."""
    from corpus import embeddings, retrieval

    from . import speech

    client = ollama.Client(host=settings.OLLAMA_HOST, timeout=settings.OLLAMA_TIMEOUT)
    report: dict = {}
    # Cargar los pesos no basta: la primera inferencia real inicializa además los kernels de la GPU (medido: ~6 s
    # extra en la primera pregunta). Un prefill corto con un token de salida paga ese coste aquí.
    _step("chat_model", lambda: client.generate(
        model=settings.OLLAMA_CHAT_MODEL, prompt="Precarga del modelo. " * 120, keep_alive=settings.OLLAMA_KEEP_ALIVE,
        think=False, options={"num_ctx": settings.OLLAMA_NUM_CTX, "num_predict": 1}), report)
    _step("embed_model", embeddings.warm_up, report)
    _step("search_index", retrieval.get_index, report)
    _step("whisper", speech.warm_up, report)
    report["embed_device"] = embeddings.device()
    log.info("Precarga terminada: %s", report)
    return report


def _run() -> None:
    from django.db import connections

    try:
        warm_up()
    finally:
        connections.close_all()


def start() -> None:
    """Precarga en segundo plano (una vez por proceso): el servidor atiende mientras tanto."""
    global _started
    with _lock:
        if _started or not settings.OLLAMA_WARMUP:
            return
        _started = True
    threading.Thread(target=_run, name="warmup", daemon=True).start()
