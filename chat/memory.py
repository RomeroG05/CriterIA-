"""Memoria de la conversación: qué parte del historial cabe en la ventana del modelo y cómo se resume lo antiguo.

Cada llamada al modelo recibe los turnos más recientes en orden cronológico, tantos como quepan en su
presupuesto de tokens. Lo que no cabe se condensa en un resumen breve que se calcula de forma progresiva
(el resumen de los primeros turnos se reutiliza al añadir los siguientes) y se guarda en la caché.
"""
import hashlib
import logging
import math
import re
from dataclasses import dataclass, field

import ollama
from django.conf import settings
from django.core.cache import cache

from . import prompts

log = logging.getLogger(__name__)

# Medido con el modelo local (Qwen, contando con `prompt_eval_count` de Ollama): entre 3,8 y 4,6 caracteres por
# token en español, inglés, portugués y Markdown. 3,5 sobrestima un poco, así el historial nunca desborda.
CHARS_PER_TOKEN = 3.5
MESSAGE_OVERHEAD = 6  # marcas de rol y separadores de la plantilla de chat
MIN_TURN_CHARS = 240
SUMMARY_TTL = 60 * 60 * 6
CITATION_RE = re.compile(r"\s*\[(\d{1,2})\]")


@dataclass
class Turn:
    role: str
    content: str
    citations: list = field(default_factory=list)  # fuentes de una respuesta, para poder traducirla tal cual
    status: str = ""  # "answer", "social"… (vacío en el historial que envía un invitado antiguo)


@dataclass
class Context:
    """Lo que el modelo sabe de la conversación: un resumen de lo antiguo y los turnos recientes."""

    summary: str = ""
    turns: list[Turn] = field(default_factory=list)

    def __bool__(self) -> bool:
        return bool(self.summary or self.turns)

    def messages(self) -> list[dict]:
        """Los turnos recientes como mensajes de chat, en orden cronológico."""
        return [{"role": t.role, "content": t.content} for t in self.turns]

    def system(self, base: str) -> str:
        """Instrucciones del sistema con el resumen de lo antiguo al final (un solo mensaje de sistema:
        la plantilla de chat del modelo solo admite uno, al principio)."""
        return f"{base}\n\n{prompts.SUMMARY_NOTE.format(summary=self.summary)}" if self.summary else base

    def transcript(self) -> str:
        """La conversación como texto plano, para el clasificador."""
        lines = [f"(earlier) {self.summary}"] if self.summary else []
        return "\n".join(lines + [f"{t.role}: {t.content}" for t in self.turns])


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / CHARS_PER_TOKEN) + MESSAGE_OVERHEAD


def compact(turn: Turn, assistant_chars: int) -> Turn:
    """Turno listo para el modelo: sin marcas [n] (las fuentes de la nueva consulta se numeran de nuevo) y,
    si es una respuesta larga, recortada en un límite de frase: basta para resolver «eso» o «el segundo punto»."""
    text = CITATION_RE.sub("", turn.content).strip()
    limit = assistant_chars if turn.role == "assistant" else assistant_chars * 2
    if len(text) > limit:
        cut = text[:limit]
        end = max(cut.rfind(". "), cut.rfind("\n"))
        text = (cut[: end + 1] if end > limit * 0.6 else cut).rstrip() + " …"
    return Turn(turn.role, text, turn.citations, turn.status)


def _key(turns: list[Turn]) -> str:
    digest = hashlib.sha1("\x1e".join(f"{t.role}\x1f{t.content}" for t in turns).encode()).hexdigest()
    return f"criteria:summary:{digest}"


SUMMARY_OUTPUT = 220
SUMMARY_MARGIN = 128


def _summarize(previous: str, turns: list[Turn], language: str) -> str:
    """Resumen breve del resumen anterior más los turnos nuevos. Sin conexión, una lista de las preguntas.

    Si los turnos nuevos no caben en la ventana del modelo, se resumen solo los más recientes que caben (y se
    avisa): la alternativa sería que Ollama recortara en silencio el principio, con las instrucciones."""
    system = prompts.SUMMARY_SYSTEM.format(language=prompts.LANGUAGE_NAME[language])
    room = settings.OLLAMA_NUM_CTX - estimate_tokens(system) - estimate_tokens(previous) - SUMMARY_OUTPUT - SUMMARY_MARGIN - 20
    kept, used = [], 0
    for turn in reversed(turns):
        cost = estimate_tokens(turn.content)
        if kept and used + cost > room:
            log.warning("Resumen: %d turnos antiguos no caben en num_ctx=%d y se omiten", len(turns) - len(kept), settings.OLLAMA_NUM_CTX)
            break
        kept.append(turn)
        used += cost
    dialogue = "\n".join(f"{t.role}: {t.content}" for t in reversed(kept))
    try:
        response = ollama.Client(host=settings.OLLAMA_HOST, timeout=settings.OLLAMA_TIMEOUT).chat(
            model=settings.OLLAMA_CHAT_MODEL,
            think=False,
            keep_alive=settings.OLLAMA_KEEP_ALIVE,
            options={"temperature": 0, "num_ctx": settings.OLLAMA_NUM_CTX, "num_predict": SUMMARY_OUTPUT},
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": f"Previous summary:\n{previous or '(none)'}\n\nNew turns:\n{dialogue}"},
            ],
        )
        summary = response["message"]["content"].strip()
        if summary:
            return summary
    except Exception:
        log.warning("No se pudo resumir la conversación; se usa un resumen extractivo", exc_info=True)
    asked = "; ".join(t.content[:90] for t in turns if t.role == "user")
    return " ".join(part for part in (previous, f"The user also asked: {asked}." if asked else "") if part)


def summarize(turns: list[Turn], language: str) -> str:
    """Resumen progresivo: parte del resumen guardado más largo de un prefijo de `turns` y añade el resto."""
    if not turns:
        return ""
    cached = cache.get(_key(turns))
    if cached is not None:
        return cached
    start, previous = 0, ""
    for end in range(len(turns) - 1, 0, -1):
        found = cache.get(_key(turns[:end]))
        if found is not None:
            start, previous = end, found
            break
    summary = _summarize(previous, turns[start:], language)
    cache.set(_key(turns), summary, SUMMARY_TTL)
    return summary


def summary_tokens(summary: str) -> int:
    """Lo que el resumen ocupa en el prompt: va dentro del sistema, con su encabezado (Context.system)."""
    return estimate_tokens(f"\n\n{prompts.SUMMARY_NOTE.format(summary=summary)}") if summary else 0


def fit_turn(turn: Turn, budget: int) -> Turn:
    """El turno recortado (en un límite de frase) para que no pase de `budget` tokens; nunca por debajo de
    MIN_TURN_CHARS, lo justo para resolver «eso» o «el caso anterior»."""
    chars = max(MIN_TURN_CHARS, int((budget - MESSAGE_OVERHEAD) * CHARS_PER_TOKEN) - 2)
    return compact(turn, chars if turn.role == "assistant" else chars // 2)


def window(history: list[Turn], budget: int, language: str, assistant_chars: int = 900) -> Context:
    """Los turnos más recientes que caben en `budget` tokens; lo anterior, resumido.

    Siempre entra al menos el último turno, recortado hasta caber. El resumen se cuenta dentro del presupuesto:
    si no cabe junto a los turnos, el turno reciente más antiguo pasa al resumen y, si solo queda uno, se recorta.
    Así el prompt nunca supera la ventana del modelo (Ollama recortaría en silencio las instrucciones del sistema).
    """
    compacted = [compact(t, assistant_chars) for t in history if t.content.strip()]
    kept: list[Turn] = []
    used = 0
    for turn in reversed(compacted):
        cost = estimate_tokens(turn.content)
        if kept and used + cost > budget:
            break
        if not kept and cost > budget:
            turn = fit_turn(turn, budget)
            cost = estimate_tokens(turn.content)
        kept.append(turn)
        used += cost
    kept.reverse()
    older = compacted[: len(compacted) - len(kept)]
    if not older:
        return Context("", kept)
    summary = summarize(older, language)
    while len(kept) > 1 and used + summary_tokens(summary) > budget:
        moved = kept.pop(0)  # pasa al resumen: nada de la conversación se pierde sin más
        used -= estimate_tokens(moved.content)
        older.append(moved)
        summary = summarize(older, language)
    if kept and used + summary_tokens(summary) > budget:
        kept = [fit_turn(kept[0], budget - summary_tokens(summary))]
    return Context(summary, kept)
