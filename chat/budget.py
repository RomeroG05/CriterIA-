"""Que cada llamada al modelo de chat quepa en su ventana (OLLAMA_NUM_CTX).

Si el prompt y la salida no caben, Ollama recorta en silencio el principio del prompt, que es justo donde van las
instrucciones del sistema. Aquí se comprueba antes de llamar, con la estimación conservadora de chat/memory.py
(sobrestima los tokens), y cualquier ajuste queda en el log y en las métricas de la consulta.
"""
import logging
from dataclasses import dataclass, field

from django.conf import settings

from . import memory, prompts

log = logging.getLogger(__name__)

MARGIN = 128  # plantilla de chat y error de la estimación
MIN_SOURCES = 4  # nunca se responde con menos fuentes de las que llegaron si caben estas
MIN_HISTORY = 300  # sitio para al menos el último turno recortado (chat/memory.py)
MIN_OUTPUT = 200


def num_ctx() -> int:
    return settings.OLLAMA_NUM_CTX


def messages_tokens(messages: list[dict]) -> int:
    return sum(memory.estimate_tokens(m["content"]) for m in messages)


def fit_output(messages: list[dict], num_predict: int, where: str) -> int:
    """Salida máxima que cabe junto a `messages`. Avisa si hubo que reducirla o si ni así cabe el prompt."""
    room = num_ctx() - messages_tokens(messages) - MARGIN
    if room >= num_predict:
        return num_predict
    if room >= MIN_OUTPUT:
        log.warning("%s: salida reducida de %d a %d tokens para caber en num_ctx=%d", where, num_predict, room, num_ctx())
        return room
    log.error("%s: el prompt (~%d tokens) no cabe en num_ctx=%d; Ollama recortará su inicio. Sube OLLAMA_NUM_CTX.",
              where, messages_tokens(messages), num_ctx())
    return MIN_OUTPUT


@dataclass
class AnswerPlan:
    hits: list
    num_predict: int
    history_budget: int
    prompt_tokens: int = 0  # estimación final, con el historial
    adjustments: list[str] = field(default_factory=list)

    def report(self) -> dict:
        return {"num_ctx": num_ctx(), "prompt_tokens_est": self.prompt_tokens, "num_predict": self.num_predict,
                "history_budget": self.history_budget, "sources": len(self.hits), "adjustments": self.adjustments}


def plan_answer(mode: str, language: str, question: str, hits: list, has_history: bool, wanted_output: int,
                wanted_history: int, voice: bool = False, style: str | None = None) -> AnswerPlan:
    """Reparte la ventana de la respuesta: instrucciones y fuentes primero, luego la salida, luego el historial.

    Si no cabe todo, primero se acorta la salida (hasta 600 tokens, o la pedida si es menor) y después se quitan
    las fuentes más débiles (hasta MIN_SOURCES). El historial que no entra no se pierde: se resume."""
    system = memory.estimate_tokens(prompts.answer_system(mode, language, voice, style))

    def fixed(selected) -> int:
        numbered = [(i, h.title, h.page, h.text, h.section, h.kind, h.country) for i, h in enumerate(selected, start=1)]
        return system + memory.estimate_tokens(prompts.answer_user(question, numbered, language, style))

    hits, output = list(hits), wanted_output
    floor = min(wanted_output, 600)
    need_history = MIN_HISTORY if has_history else 0
    adjustments = []
    while fixed(hits) + output + need_history + MARGIN > num_ctx():
        room = num_ctx() - fixed(hits) - need_history - MARGIN
        if output > floor:
            output = max(floor, room)
            adjustments.append(f"salida {wanted_output}->{output}")
        elif len(hits) > MIN_SOURCES:
            hits = hits[:-1]
            adjustments.append(f"fuentes ->{len(hits)}")
        else:
            break
    history = max(0, min(wanted_history, num_ctx() - fixed(hits) - output - MARGIN)) if has_history else 0
    plan = AnswerPlan(hits, output, history, fixed(hits), adjustments)
    if adjustments:
        log.warning("Respuesta ajustada para caber en num_ctx=%d: %s", num_ctx(), ", ".join(adjustments))
    return plan


def finish_answer_plan(plan: AnswerPlan, messages: list[dict]) -> None:
    """Anota el tamaño final (con historial y resumen) y avisa si, aun así, no cabe."""
    plan.prompt_tokens = messages_tokens(messages)
    if plan.prompt_tokens + plan.num_predict + MARGIN > num_ctx():
        plan.adjustments.append("no cabe")
        log.error("La respuesta no cabe en num_ctx=%d (prompt ~%d + salida %d). Sube OLLAMA_NUM_CTX.",
                  num_ctx(), plan.prompt_tokens, plan.num_predict)
