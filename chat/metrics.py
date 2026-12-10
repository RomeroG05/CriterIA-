"""Tiempos de cada consulta al chat, por etapa.

Claves de `timings` (milisegundos, ausentes si la etapa no ocurrió):
  classify_ms      clasificador (LLM); en la primera pregunta corre en paralelo con la búsqueda
  classify_wait_ms lo que la respuesta esperó de verdad al clasificador después de buscar
  embedding_ms     vector de la pregunta (0-2 ms si sale de la caché)
  search_ms        índice en memoria + lectura de los fragmentos ganadores en MongoDB
  translate_ms     traducción de la respuesta, si salió en otro idioma
  first_token_ms   desde que llega la petición hasta el primer fragmento de texto (TTFT)
  total_ms         petición completa (es Message.latency_ms)
Además: classifier ("parallel", "skipped", "sequential" o "none"), contadores de la caché de embeddings y
`context` (reparto de la ventana del modelo, chat/budget.py).

Cada consulta deja una línea JSON en el logger `criteria.metrics` y un documento en `pipeline_metrics`.
"""
import json
import logging
import time

from criteria import mongo

from .models import PipelineMetric

log = logging.getLogger("criteria.metrics")


class Stopwatch:
    def __init__(self):
        self.started = time.perf_counter()

    def ms(self) -> int:
        return round((time.perf_counter() - self.started) * 1000)


def _save(**fields) -> None:
    PipelineMetric.objects.create(**fields)


def record(timings: dict, *, status: str, mode: str, language: str, authenticated: bool, model_name: str = "",
           message_id=None, hits: int = 0, best_similarity: float | None = None, pk=None) -> None:
    """Log estructurado inmediato y documento en MongoDB en segundo plano (no retrasa la respuesta)."""
    log.info(json.dumps({"event": "chat_timings", "status": status, "mode": mode, "language": language,
                         "authenticated": authenticated, "message_id": str(message_id) if message_id else None,
                         "hits": hits, "best_similarity": best_similarity, **timings}, ensure_ascii=False, default=str))
    mongo.in_background(
        _save, message_id=message_id, authenticated=authenticated, status=status, mode=mode, language=language,
        model_name=model_name, timings=timings, total_ms=timings.get("total_ms", 0), hits=hits,
        best_similarity=best_similarity, **({"pk": pk} if pk else {}),
    )
