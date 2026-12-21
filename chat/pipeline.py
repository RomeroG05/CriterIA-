"""Flujo de CriterIA: idioma -> intención -> búsqueda en PDF -> ¿evidencia suficiente? -> respuesta o limitación.

La charla (saludos informales, agradecimientos, risas, cumplidos y chistes) no busca en los PDF: se responde
con personalidad y sin afirmar hechos. Cada llamada al modelo recibe la conversación reciente que cabe en su
presupuesto de tokens, y un resumen de lo anterior (chat/memory.py).
"""
import json
import logging
import re
import threading
import time
import unicodedata
from collections import Counter
from collections.abc import Generator, Iterator
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor

import ollama
from django.conf import settings

from corpus import articles, catalog, countries, directory, retrieval
from corpus.models import Chunk, Document

from . import budget, memory, prompts, texts
from . import language as lang_module
from .memory import Turn
from .models import Message

log = logging.getLogger(__name__)

CITATION_RE = re.compile(r"\[(\d{1,2})\]")
_REFUSAL = re.compile(
    r"\b(fuentes?|documentos?|textos?|corpus|sources?|documents?|texts?|fontes?)\b[^.\n]{0,80}\b(no|not|não|nao)\b[^.\n]{0,25}"
    r"(contien|mencion|inclu|abord|proporcion|cubr|defin|describ|explic|trat|habl|refier|identific|especific|indic|establec|determin"
    r"|contain|mention|includ|address|provid|cover|explain|discuss|talk|refer|identif|specif|rank|indicat|establish|determin"
    r"|cont[eê]m|forne|descrev|fala|trata)"
    r"|\bno (se encuentra|se encontr[oó]|hay|existe)\b[^.\n]{0,30}(informaci[oó]n|evidencia|datos|menci[oó]n|referencia)"
    r"|\b(there is )?no (information|evidence|mention)\b"
    # «No se menciona ningún caso relacionado con…»: niega que exista lo preguntado sin decir qué fuente lo dice.
    r"|\bno se (mencion|describ|registr|document|recog|inclu|abord|cit|report)\w*\s+(ning[uú]n|ninguna|nada)\b"
    r"|\bno (hay|existe|consta)\s+(ning[uú]n|ninguna)\s+(caso|referencia|menci[oó]n|registro|dato|informaci[oó]n)"
    r"|\b(does|do) not (mention|describe|include|document|report) any\b|\bno (case|record|reference) (of|to|about|related)\b"
    r"|\bn[aã]o (se )?(menciona|descreve|registra|h[aá]|existe)\w*\s+(nenhum|nenhuma)\b"
    r"|\bnão (há|existe|foi encontrad[ao]|se encontra)\b[^.\n]{0,30}(informa|evid[eê]ncia|men[cç])"
    r"|\b(no|not|não)\s+(es|está|is|are|son|é|são)\s+(mencionad|mentioned|abordad|addressed|cubiert|covered)"
    # «El informe no define ni menciona el concepto…»: sea cual sea el sujeto (informe, guía…), negar que se defina
    # el concepto preguntado es una negativa. Con «la ley no establece…» no basta: así se corrigen premisas falsas.
    r"|(\bno|\bnot|n't|\bnão)\s+(defin|mencion|describ|abord|explic|mention|address|explain|descrev)\w*"
    r"(\s+(ni|nor|nem)\s+\w+)?\s+(el |la |the |o |a )?(concepto|t[eé]rmino|noci[oó]n|concept|term|notion|conceito|termo)\b"
    # «La información disponible se centra exclusivamente en…»: dice qué hay en lugar de responder.
    r"|\b(informaci[oó]n|evidencia|textos?|fuentes?|documentos?|materiales?|informa[cç][aã]o|fontes|textos|information"
    r"|evidence|sources|documents|texts)\s+(disponibles?|dispon[ií]ve(l|is)|available)\b[^.\n]{0,40}"
    r"\b(se (centran?|limitan?|refieren?)|solo|sólo|[uú]nicamente|exclusivamente|apenas|only|focus|limited)"
    # «The documents focus exclusively on the Statute…»: lo mismo, con las fuentes como sujeto.
    r"|\b(fuentes|documentos|textos|sources|documents|texts|fontes)\b[^.\n]{0,20}\b(se (centran|limitan|concentran)|focus(es)?"
    r"|are limited|focam|se concentram|limitam-se)\s+(exclusivamente|[uú]nicamente|solo|sólo|solely|exclusively|only|apenas)\b"
    # «They only describe the Argentine law…» al abrir la respuesta: el sujeto implícito son las fuentes.
    r"|^(they|elas|eles)\s+(only|solely|apenas)\s+(describe|mention|cover|address|discuss|descrevem|mencionam|tratam)\b"
    r"|^(s[oó]lo|[uú]nicamente)\s+(describen|mencionan|tratan|abordan)\b",
    re.I,
)
_GAPS_HEADING = re.compile(
    r"#{1,4} \s*(?:%s)\s*$" % "|".join(re.escape(h[3]) for h in prompts._HEADINGS["C"].values()), re.I | re.M
)
_CITATION_ONLY = re.compile(r"(?m)^[\s*>-]*(?:\[\d+\][\s.,;]*)+$")  # una línea que solo tiene marcas [n]
_GREETING = re.compile(r"^(hola|holi|buenas|buenos dias|buenas tardes|buenas noches|saludos|hello|hi|hey|good (morning|afternoon|evening)|ola|oi|bom dia|boa tarde|boa noite)\b[\s!.,]*(.{0,20})$")
_FAREWELL = re.compile(r"^(adios|chao|chau|hasta (luego|pronto)|nos vemos|bye|goodbye|see you|tchau|ate (logo|breve|mais)|eso es todo|that'?s all|e isso|gracias,? (adios|hasta)|thanks,? bye|obrigad[oa],? tchau)\b")
_WORD_LANGUAGE = (
    ("pt", re.compile(r"^(ola|oi|bom dia|boa tarde|boa noite|tchau|ate (logo|breve|mais)|obrigad[oa])\b")),
    ("es", re.compile(r"^(hola|holi|buenas|buenos dias|saludos|adios|chao|chau|hasta|nos vemos|gracias)\b")),
    ("en", re.compile(r"^(hello|hi|hey|good (morning|afternoon|evening)|bye|goodbye|see you|thanks)\b")),
)
S = Message.Status

# Pedidos de idioma, también informales: «tradúcelo», «ahora en inglés», «pásalo a portugués», «inglés porfa»,
# «y en portugués?», «answer in Spanish», «agora em português». Se comparan sin tildes ni mayúsculas.
_LANGUAGE_NAMES = {
    "es": r"espanol|espaniol|espanhol|castellano|spanish",
    "en": r"ingles|ingle|inglish|english|englis",
    "pt": r"portugues|portuges|portuguese|portugese",
}
_TARGET_LANGUAGE = tuple(
    (code, re.compile(rf"\b(?:en|al|a|in|into|to|em|para|pro|pal)\s+(?:el\s+|o\s+)?(?:{names})\b"))
    for code, names in _LANGUAGE_NAMES.items()
)
_LANGUAGE_NAME_WORD = re.compile("|".join(_LANGUAGE_NAMES.values()))
_BARE_LANGUAGE = tuple((code, re.compile(rf"\b(?:{names})\b")) for code, names in _LANGUAGE_NAMES.items())
_LANGUAGE_VERB = re.compile(
    r"\b(tradu\w*|translat\w*|respond\w*|contest\w*|answer\w*|reply|repit\w*|repet\w*|repeat\w*|dime\w*|dilo|di|say|tell"
    r"|explica\w*|explain\w*|escrib\w*|escrev\w*|write|ahora|now|agora|puedes|podrias|can you|could you|pode|poderia"
    r"|version|versao|hazlo|faz|fala|habla\w*|speak|quiero|quisiera|quero|want|need|necesito|preciso|pas[ae]\w*|pon\w*"
    r"|dame|give|cambi\w*|change|switch|mud\w*|coloc\w*|lee\w*|read|cuent\w*|manda\w*|send)\b"
)
# Muletillas que no cambian el pedido: «inglés porfa», «ok, en portugués», «y ahora en español».
_FILLER = re.compile(r"\b(y|and|e|pls|plis|please|porfa|porfavor|por favor|pf|ok|okay|vale|bueno|ahora|now|agora|mejor"
                     r"|better|melhor|tambien|also|tambem|ya|then|entonces|entao|lo|la|it|isso|eso)\b")
# «Tradúcelo» sin idioma: el verbo indica a qué idioma.
_TRANSLATE_ONLY = (
    ("en", re.compile(r"\btranslat\w*")),
    ("pt", re.compile(r"\btraduz\b|\btraduza\w*|\btraduzir\w*")),
    ("es", re.compile(r"\btraduc\w*|\btraduzc\w*")),
)
# Presupuesto máximo de tokens del historial en cada llamada. La ventana es de OLLAMA_NUM_CTX: en la respuesta
# también van las instrucciones (~700), seis fragmentos de los PDF (~2100 estimados) y la salida, así que
# chat/budget.py rebaja el del historial a lo que de verdad cabe (lo que no, se resume).
ROUTER_BUDGET = 1200
ANSWER_BUDGET = 1800
SOCIAL_BUDGET = 2000
# Tono de cada respuesta, para la mascota del frontend (metadato opcional del evento final).
_SOCIAL_TONE = {"joke": "joke", "laugh": "playful", "thanks": "warm", "compliment": "warm", "greeting": "warm"}
_TONE = {S.ANSWER: "neutral", S.GREETING: "warm", S.FAREWELL: "warm", S.ABOUT: "warm", S.SOCIAL: "playful",
         S.AMBIGUOUS: "curious", S.OUT_OF_DOMAIN: "apologetic", S.NO_EVIDENCE: "apologetic"}

_REFERS_BACK = re.compile(r"\b(anterior|previa|previo|previous|last|ultima|ultimo|eso|esto|esa|that|this|it|isso|isto|essa|respuesta|answer|resposta|lo|la)\b")
_SEGMENT = re.compile(r"(?<=[?!.:])\s+|\n+")


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower().strip())
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lstrip("¡¿ ")


def _client() -> ollama.Client:
    return ollama.Client(host=settings.OLLAMA_HOST, timeout=settings.OLLAMA_TIMEOUT)


def _ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


# Hilos para clasificar mientras se busca en los PDF (la búsqueda corre en el hilo de la petición).
_ROUTER_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="router")
# La lectura con historial de un seguimiento la lanza route(), que ya corre en _ROUTER_POOL: si usara el mismo pool,
# cuatro seguimientos a la vez ocuparían todos los hilos esperando tareas que nunca empiezan.
_CONTEXT_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="router-context")


class Cancelled(Exception):
    """La clasificación dejó de hacer falta (la búsqueda encontró evidencia fuerte)."""


def _collect(stream, cancel: threading.Event) -> str:
    """Junta una respuesta en streaming; si `cancel` se activa, cierra la conexión y Ollama deja de generar."""
    parts = []
    try:
        for chunk in stream:
            if cancel.is_set():
                raise Cancelled
            parts.append(chunk["message"]["content"])
    finally:
        if hasattr(stream, "close"):
            stream.close()
    return "".join(parts)


def _classify(text: str, context: memory.Context | None = None, cancel: threading.Event | None = None,
              intent_only: bool = False) -> tuple[str, str, str]:
    """Pregunta al modelo la intención. Si la respuesta no es válida, se trata como consulta normal.
    Con `cancel`, la llamada va en streaming para poder abandonarla a mitad. Con `intent_only` no reescribe:
    devuelve el texto tal cual como consulta."""
    user = f"Conversation:\n{context.transcript() if context else '(none)'}\n\nMessage: {text}"
    messages = [{"role": "system", "content": prompts.ROUTER_SYSTEM}, {"role": "user", "content": user}]
    request = {
        "model": settings.OLLAMA_CHAT_MODEL,
        "think": False,
        "format": prompts.ROUTER_INTENT_SCHEMA if intent_only else prompts.ROUTER_SCHEMA,
        "keep_alive": settings.OLLAMA_KEEP_ALIVE,
        "options": {"temperature": 0, "num_ctx": settings.OLLAMA_NUM_CTX,
                    "num_predict": budget.fit_output(messages, 150, "clasificador")},
        "messages": messages,
    }
    try:
        if cancel is None:
            content = _client().chat(**request)["message"]["content"]
        else:
            content = _collect(_client().chat(stream=True, **request), cancel)
        data = json.loads(content)
        if intent_only:
            return data["intent"], text, ""
        return data["intent"], data["standalone_query"].strip() or text, data.get("spanish_query", "").strip()
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError) as exc:
        log.warning("Clasificador inválido: %s", exc)
        return "consulta", text, ""


# Preguntas explícitas sobre el asistente, que no dependen del tema de la conversación.
_ABOUT_ASSISTANT = re.compile(
    r"^(quien eres|que eres|quien sos|que sos|que puedes hacer|que sabes hacer|como funcionas|para que sirves|presentate"
    r"|who are you|what are you|what can you do|how do you work|what do you do|introduce yourself"
    r"|quem e voce|quem es tu|o que voce (pode fazer|faz|e)|como voce funciona|para que (voce )?serve)\b"
)


_NAMES_ASSISTANT = re.compile(r"\b(criteria|asistente|assistant|assistente|chatbot|bot|eres|sos|are you|voce e|tu es)\b")


def route(text: str, history: list[Turn], language: str = "es", cancel: threading.Event | None = None) -> tuple[str, str, str]:
    """Decide la intención y, si hay conversación previa, reescribe el seguimiento.

    El historial hace cambiar de opinión a un modelo pequeño, y sin él un seguimiento parece ambiguo.
    Por eso se clasifica de las dos formas y basta una lectura de «consulta»: equivocarse hacia ese
    lado es seguro, porque la búsqueda en los PDF sigue filtrando lo que no tiene evidencia.
    Dentro de una conversación, una pregunta con «tú» («¿qué es lo más importante que deberías saber?»)
    sigue el tema; solo «¿quién eres?» y similares hablan del asistente. Si ninguna lectura es consulta y
    alguna es charla, gana la charla: es una reacción social, no una pregunta que buscar.
    """
    explicit = _ABOUT_ASSISTANT.match(_plain(text)) or _NAMES_ASSISTANT.search(_plain(text))

    def contextual_reading():
        return _classify(text, memory.window(history, ROUTER_BUDGET, language, assistant_chars=700), cancel=cancel)

    # En un seguimiento, las dos lecturas no dependen una de otra: van a la vez, y la que no tiene historial solo
    # da la intención (la reescritura sale de la otra). Si el mensaje nombra al asistente, la lectura sin historial
    # puede bastar: va primero y la otra solo si hace falta.
    contextual_future = _CONTEXT_POOL.submit(contextual_reading) if history and not explicit else None
    intent, query, spanish = _classify(text, cancel=cancel, intent_only=bool(history))
    if not history:
        # «¿Qué es lo más importante que debería saber de la Constitución?» no es una pregunta sobre el asistente.
        return ("consulta" if intent == "sobre_asistente" and not explicit else intent), query, spanish
    if intent == "sobre_asistente" and explicit:
        return intent, query, spanish
    contextual, rewritten, spanish = contextual_future.result() if contextual_future else contextual_reading()
    if "consulta" in (intent, contextual):
        return "consulta", rewritten, spanish
    if "charla" in (intent, contextual):
        return "charla", rewritten, spanish
    if "sobre_asistente" in (intent, contextual):
        # El modelo no lo leyó como seguimiento: se busca también con la última pregunta para no perder el tema.
        topic = next((t.content for t in reversed(history) if t.role == "user"), "")
        return "consulta", f"{rewritten} ({topic})" if topic and topic not in rewritten else rewritten, spanish
    return contextual, rewritten, spanish


def _final(status: str, content: str, language: str, mode: str, citations=None, tone: str | None = None, suggestions=None) -> dict:
    if suggestions is None:
        suggestions = texts.suggestions(mode, language, citations or []) if status == S.ANSWER else []
    return {
        "type": "final",
        "status": status,
        "content": content,
        "language": language,
        "mode": mode,
        "citations": citations or [],
        "suggestions": suggestions,
        "model": settings.OLLAMA_CHAT_MODEL if citations or status == S.SOCIAL else "",
        "tone": tone or _TONE.get(status, "neutral"),
    }


def numbered_sources(hits) -> list[tuple]:
    """Las fuentes tal como las ve el modelo: número, título, página, texto, artículo, tipo, país y organismo."""
    return [(i, h.title, h.page, h.text, h.section, h.kind, h.country, h.publisher) for i, h in enumerate(hits, start=1)]


def _source_dict(number: int, hit: retrieval.Hit) -> dict:
    return {
        "number": number,
        "chunk_id": hit.chunk_id,
        "title": hit.title,
        "page": hit.page,
        "section": hit.section,
        "similarity": round(hit.similarity, 3),
        "quote": hit.text[:320],
        **catalog.source_meta(hit.document_id, hit.kind, hit.country, hit.publisher),
    }


# Países: si la pregunta nombra uno y ningún fragmento lo menciona, esos fragmentos no pueden responderla, y un
# modelo pequeño tiende a atribuirle leyes de otro país. El país de cada fragmento sale también de los metadatos de
# su documento (las leyes no siempre repiten el nombre del país), y la lista de países incluye los del corpus
# (corpus/countries.py): agregar PDF de otro país no exige tocar esto.
DEEP_TOP_K = 40  # cuántos fragmentos se revisan para hallar el país o la sigla que no salió entre los primeros
_ACRONYM = re.compile(r"\b[A-ZÁÉÍÓÚÑ]{2,7}\b")
_COMMON_CAPS = {"IA", "AI", "TV", "PDF", "ONG", "NGO", "OK", "APA", "URL", "LLM", "EEUU", "UU", "EE"}
_CAPS_RUN = re.compile(r"\b[A-ZÁÉÍÓÚÑ]{2,}(?:\s+[A-ZÁÉÍÓÚÑ]{2,})+\b")
# Preguntas que ponen fuentes en relación: necesitan fragmentos de más de un documento.
_COMPARE = re.compile(
    r"\b(compar\w*|coincid\w*|diferenc\w*|difier\w*|semejanz\w*|contrast\w*|ambos|ambas|versus|frente a|"
    r"otr[oa]s? (manual|gu[ií]a|documento|norma|ley|pol[ií]tica)\w*|differ\w*|both|in common|em comum|diferen\w*)\b",
    re.I,
)
MAX_PER_DOCUMENT = 3  # en una comparación, ningún documento ocupa más de la mitad de las fuentes
# Referencias a documentos de respuestas anteriores: «el otro manual que mencionaste», «la ley anterior», «ambos».
_BACK_REFERENCE = re.compile(
    r"\b(que (me )?(mencionaste|citaste|nombraste|dijiste)|you (mentioned|cited|quoted)|que (voce )?(mencionou|citou)"
    r"|(el|la|los|las) (otr[oa]s?|anterior(es)?|mism[oa]s?) (manual|guia|documento|norma|ley|politica|fuente|texto)s?"
    r"|(ese|esa|esos|esas|aquel|aquella) (manual|guia|documento|norma|ley|politica|fuente|texto)s?"
    r"|(the|that) (other|previous|same) (manual|guide|document|law|policy|source|text)s?"
    r"|(o|a|os|as) (outr[oa]s?|anterior(es)?|mesm[oa]s?) (manual|guia|documento|norma|lei|politica|fonte|texto)s?"
    r"|ambos (documentos|textos|manuales)|las dos (leyes|normas|guias|fuentes)|both (documents|laws|guides|sources))\b"
)
_GENERIC_LAW = re.compile(r"\b(la ley|las leyes|la norma(tiva)?|la legislaci[oó]n|the law|the laws|a lei|as leis|a legisla[cç][aã]o)\b", re.I)
_LEGAL_KINDS = {Document.Kind.CONSTITUTION.label, Document.Kind.LAW.label, Document.Kind.REGULATION.label}


_fold = countries.fold


def _described(hit, aliases: dict[str, str]) -> str:
    """Lo que un fragmento dice de sí: su documento (título, país y otros nombres, como la sigla «LOC») y su texto."""
    return f"{hit.title} {hit.country} {aliases.get(hit.document_id, '')} {hit.text}"


def _aliases() -> dict[str, str]:
    return {str(entry.pk): " ".join(entry.aliases) for entry in directory.entries() if entry.aliases}


def missing_entity(question: str, hits) -> str | None:
    """Devuelve el país o la sigla que la pregunta nombra y que no aparece en ningún fragmento."""
    aliases = _aliases()
    sources = " ".join(_described(h, aliases) for h in hits)
    available = countries.groups()
    covered = set(countries.named_in(sources, available))
    for name in countries.named_in(question, available):
        if name not in covered:
            return name
    words = question.split()
    if sum(w.isupper() for w in words) * 2 < len(words):  # en un texto escrito en mayúsculas no hay siglas fiables
        shouted = {word for run in _CAPS_RUN.findall(question) for word in run.split()}
        for acronym in _ACRONYM.findall(question):
            if acronym not in _COMMON_CAPS and acronym not in shouted and acronym not in sources:
                return acronym
    return None


def mentions(entity: str, hit) -> bool:
    """Si el fragmento nombra el país (con cualquiera de sus formas) o la sigla que devolvió missing_entity."""
    described = _described(hit, _aliases())
    available = countries.groups()
    if not any(stems[0] == entity for stems in available):
        return entity in described
    return entity in countries.named_in(described, available)


def cover_documents(hits, queries, named, compare: bool, timings: dict) -> list:
    """Asegura que las fuentes incluyan lo que la pregunta pide relacionar.

    Los documentos nombrados («la Ley 25.326», «la política de Chequeado») van primero: si la búsqueda general no
    trajo ninguno de sus fragmentos, se buscan dentro de ese documento. En una comparación («compara…», «¿en qué
    coinciden…?»), ningún documento ocupa más de MAX_PER_DOCUMENT fuentes y el resto se completa con otros
    documentos que sean evidencia por sí mismos (RAG_MIN_SIMILARITY)."""
    lead = []
    if len(named) > 2:  # una categoría («documentos de tipo «ley»»): los mejores fragmentos entre todos ellos
        lead = retrieval.search(queries, timings=timings, documents={str(d.pk) for d in named})
    for document in named if len(named) <= 2 else ():
        document_id = str(document.pk)
        lead += [h for h in hits if h.document_id == document_id][:2] or retrieval.search(
            queries, top_k=2, timings=timings, documents={document_id})
    chosen = {h.chunk_id for h in lead}
    rest = [h for h in hits if h.chunk_id not in chosen]
    if compare:
        pool = rest + [h for h in retrieval.search(queries, top_k=DEEP_TOP_K, timings=timings)
                       if h.similarity >= settings.RAG_MIN_SIMILARITY]
        per_document, rest = Counter(h.document_id for h in lead), []
        for hit in pool:
            if hit.chunk_id in chosen or per_document[hit.document_id] >= MAX_PER_DOCUMENT:
                continue
            chosen.add(hit.chunk_id)
            per_document[hit.document_id] += 1
            rest.append(hit)
    return (lead + rest)[:max(len(hits), settings.RAG_TOP_K)]


def referenced_documents(text: str, history, compare: bool) -> tuple[list[Document], list[str]]:
    """Documentos citados en las respuestas anteriores a los que la pregunta se refiere sin nombrarlos («compara esa
    postura con el otro manual que mencionaste»), y los fragmentos que se citaron de ellos: esa es la «postura».
    Se toman de la respuesta más reciente; si hay que comparar y ahí solo hay uno, también de las anteriores. Sin
    esto la pregunta reescrita no se parece a ningún fragmento."""
    if not history or not _BACK_REFERENCE.search(_fold(text)):
        return [], []
    titles: list[str] = []
    chunks: list[str] = []
    for turn in reversed(history):
        if turn.role != "assistant" or not turn.citations:
            continue
        cited_numbers = {int(n) for n in memory.CITATION_RE.findall(turn.content)}
        cited = [c for c in turn.citations if c["number"] in cited_numbers or not cited_numbers]
        titles += [c["title"] for c in cited if c["title"] not in titles]
        chunks += [c["chunk_id"] for c in cited if c.get("chunk_id") and c["chunk_id"] not in chunks]
        if len(titles) >= (2 if compare else 1):
            break
    documents = {d.title: d for d in Document.objects.filter(status=Document.Status.READY, title__in=titles)}
    return [documents[t] for t in titles if t in documents][:3], chunks


def referenced_hits(documents: list[Document], chunk_ids: list[str], queries, timings: dict) -> list:
    """Fuentes de una pregunta que señala documentos ya citados: lo que se citó de cada uno y lo más parecido a la
    pregunta dentro de ellos, alternando documentos para que todos lleguen al modelo."""
    ids = {str(d.pk) for d in documents}
    cited = retrieval.hits_for(list(Chunk.objects.filter(id__in=chunk_ids, document_id__in=[d.pk for d in documents])), queries)
    pool = cited + retrieval.search(queries, timings=timings, documents=ids)
    by_document: dict[str, list] = {str(d.pk): [] for d in documents}
    seen = set()
    for hit in pool:
        if hit.chunk_id not in seen and hit.document_id in by_document:
            seen.add(hit.chunk_id)
            by_document[hit.document_id].append(hit)
    hits = []
    for round_ in range(settings.RAG_TOP_K):
        hits += [group[round_] for group in by_document.values() if round_ < len(group)]
    return hits[:settings.RAG_TOP_K]


def assumed_law(question: str, language: str, hits, used: set[int]) -> str | None:
    """«¿Qué dice la ley sobre…?» sin nombrar la norma: antes de la respuesta dice qué norma del corpus se tomó por
    «la ley» y, si entre las fuentes hay otras normas que también podrían serlo, las ofrece como otras lecturas."""
    if not _GENERIC_LAW.search(question):
        return None
    titles = list(dict.fromkeys(hits[n - 1].title for n in sorted(used) if hits[n - 1].kind in _LEGAL_KINDS))
    if not titles:
        return None
    documents = texts.AND[language].join(f"«{t}»" for t in titles[:2])
    others = list(dict.fromkeys(h.title for h in hits if h.kind in _LEGAL_KINDS and h.title not in titles))[:2]
    if others:
        return texts.LAW_READINGS[language].format(documents=documents, others=texts.OR[language].join(f"«{t}»" for t in others))
    return texts.ASSUMED_LAW[language].format(documents=documents)


def looks_like_refusal(answer: str) -> bool:
    """El modelo a veces explica que no hay información en lugar de usar NO_EVIDENCE.
    Se revisa el comienzo del contenido sin títulos (si la primera sección está vacía, la negativa suele estar en la
    segunda) y sin la sección «Vacíos de evidencia» del modo dilema, donde esas frases son legítimas."""
    parts = [part for part in re.split(r"(?m)^(?=#{1,4} )", answer) if part.strip()]
    if parts and parts[0].lstrip().startswith("#") and not re.sub(r"^#{1,4} [^\n]*", "", parts[0].strip()).strip():
        return True  # la primera sección («Definición», «Dilema»…) vacía: no hay respuesta, diga lo que diga después
    kept = [part for part in parts if not _GAPS_HEADING.match(part)]
    body = re.sub(r"(?m)^#{1,4} [^\n]*$", "", "".join(kept)).strip()
    return bool(_REFUSAL.search(body[:400]))


def with_framework(answer: str, language: str, hits, used: set[int]) -> str:
    """Añade al dilema el marco de referencia: los documentos citados con su tipo, organismo, país y artículos.
    Sale de los metadatos del corpus, no del modelo: uno de 4B a veces omite qué norma o país enmarca la tensión,
    y aquí no puede equivocarse ni inventarlo. Va antes de «Vacíos de evidencia», que cierra el dilema."""
    documents: dict[str, dict] = {}
    for number in sorted(used):
        hit = hits[number - 1]
        doc = documents.setdefault(hit.title, {"kind": hit.kind, "publisher": hit.publisher, "country": hit.country,
                                               "sections": [], "numbers": []})
        if hit.section and hit.section not in doc["sections"]:
            doc["sections"].append(hit.section)
        doc["numbers"].append(number)
    lines = []
    for title, doc in documents.items():
        kind = texts.DOCUMENT_KIND.get(doc["kind"], {}).get(language, doc["kind"].lower())
        details = [kind, doc["publisher"], doc["country"], ", ".join(doc["sections"])]
        detail = ", ".join(d for d in details if d)
        lines.append(f"- {title}{f' ({detail})' if detail else ''} {''.join(f'[{n}]' for n in doc['numbers'])}")
    if not lines:
        return answer
    section = f"### {texts.FRAMEWORK_HEADING[language]}\n" + "\n".join(lines) + "\n\n"
    gaps = _GAPS_HEADING.search(answer)
    if gaps:
        return answer[:gaps.start()] + section + answer[gaps.start():]
    return f"{answer.rstrip()}\n\n{section.rstrip()}"


def drop_refusals(answer: str) -> str:
    """Quita las frases que dicen «las fuentes no contienen…» y no citan nada, junto con los títulos que
    quedan vacíos. Se usa cuando el resto de la respuesta sí está fundamentado en varias fuentes."""
    lines = []
    for line in answer.splitlines():
        sentences = re.split(r"(?<=[.!?])\s+", line)
        kept = [s for s in sentences if CITATION_RE.search(s) or not _REFUSAL.search(s)]
        line = " ".join(kept)
        if line.strip() or not lines or lines[-1].strip():
            lines.append(line if line.strip() else "")
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"(?m)^#{1,4} [^\n]*\n\s*(?=^#{1,4} |\Z)", "", cleaned)  # títulos sin contenido
    cleaned = re.sub(r"(?m)^\s*(?:[-*]|\d+[.)])\s*$\n?", "", cleaned)  # viñetas vacías
    return cleaned.strip()


def validate_answer(text: str, available: int) -> tuple[str, set[int]]:
    """Elimina citas a fuentes inexistentes y las que no acompañan a ninguna afirmación (una línea con solo «[5]»),
    y devuelve el texto junto con las citas válidas."""
    text = _CITATION_ONLY.sub("", text)
    used = {int(n) for n in CITATION_RE.findall(text) if 1 <= int(n) <= available}

    def keep(match):
        return match[0] if int(match[1]) in used else ""

    return CITATION_RE.sub(keep, text).strip(), used


def answer_tokens(voice: bool, style: str | None) -> int:
    """Salida máxima de una respuesta fundamentada. Es un tope de seguridad: la extensión la marcan los formatos
    (número de puntos y frases; un dilema ronda los 320 tokens), porque un corte a mitad de frase se nota. A ~48
    tokens/s en la GPU, 500 tokens son ~10,5 s: aun en el peor caso la respuesta termina antes de 15 s (criterio 7.2).
    «detail» lo pide el usuario a propósito y puede pasar de ese límite."""
    return 320 if voice else {"brief": 350, "detail": 1400}.get(style, 500)


def llm_stats(chunk) -> dict:
    """Lo que Ollama mide al terminar: tokens leídos y escritos y cuánto tardó cada fase (llega en nanosegundos).
    El prefill crece con el prompt (fuentes, historial); el decode, con la longitud de la respuesta."""
    def ms(key: str) -> int:
        return round((chunk.get(key) or 0) / 1e6)
    decode_ms, output = ms("eval_duration"), chunk.get("eval_count") or 0
    return {"prompt_tokens": chunk.get("prompt_eval_count") or 0, "prefill_ms": ms("prompt_eval_duration"),
            "output_tokens": output, "decode_ms": decode_ms, "load_ms": ms("load_duration"),
            "tokens_per_s": round(output / (decode_ms / 1000), 1) if decode_ms else 0.0}


def stream_answer(mode: str, language: str, question: str, hits, voice: bool = False, style: str | None = None,
                  context: memory.Context | None = None, plan: budget.AnswerPlan | None = None,
                  stats: dict | None = None) -> Iterator[str]:
    """Redacta con la conversación reciente delante, en orden cronológico, para que entienda «eso» o «el
    segundo punto». Las respuestas anteriores llegan recortadas y sin marcas [n], y la regla 8 del sistema
    impide copiarlas: todo sale de las fuentes nuevas. En modo voz la respuesta es corta y conversacional."""
    context = context or memory.Context()
    numbered = numbered_sources(hits)
    messages = [
        {"role": "system", "content": context.system(prompts.answer_system(mode, language, voice, style))},
        *context.messages(),
        {"role": "user", "content": prompts.answer_user(question, numbered, language, style)},
    ]
    if plan is not None:
        budget.finish_answer_plan(plan, messages)
        num_predict = plan.num_predict
    else:
        num_predict = budget.fit_output(messages, answer_tokens(voice, style), "respuesta")
    stream = _client().chat(
        model=settings.OLLAMA_CHAT_MODEL,
        think=False,
        stream=True,
        keep_alive=settings.OLLAMA_KEEP_ALIVE,
        # Semilla fija: la misma pregunta con las mismas fuentes recibe siempre la misma respuesta.
        options={"temperature": 0.2, "seed": 42, "num_ctx": settings.OLLAMA_NUM_CTX, "num_predict": num_predict},
        messages=messages,
    )
    for chunk in stream:
        if chunk["message"]["content"]:
            yield chunk["message"]["content"]
        if chunk.get("done") and stats is not None:
            stats.update(llm_stats(chunk))


def stream_social(text: str, language: str, context: memory.Context, cue: str | None, voice: bool = False) -> Iterator[str]:
    """Charla con personalidad: temperatura alta y sin semilla, para que los chistes y las respuestas varíen."""
    messages = [
        {"role": "system", "content": context.system(prompts.social_system(language, cue, voice))},
        *context.messages(),
        {"role": "user", "content": text},
    ]
    stream = _client().chat(
        model=settings.OLLAMA_CHAT_MODEL,
        think=False,
        stream=True,
        keep_alive=settings.OLLAMA_KEEP_ALIVE,
        options={"temperature": 0.7, "top_p": 0.9, "repeat_penalty": 1.1, "num_ctx": settings.OLLAMA_NUM_CTX,
                 "num_predict": budget.fit_output(messages, 90 if voice else 160, "charla")},
        messages=messages,
    )
    for chunk in stream:
        if chunk["message"]["content"]:
            yield chunk["message"]["content"]


# Mensajes sociales que no hace falta clasificar: un chiste pedido, risas, gracias, cumplidos o un saludo
# informal. Se comparan sin tildes. Solo cuentan si el mensaje no trae además una pregunta con tema propio.
_SOCIAL_CUES = (
    # Pedidos de chiste, no preguntas sobre el humor («¿es ético hacer chistes sobre víctimas?» es una consulta).
    ("joke", re.compile(
        r"\b(cuentame|cuenta|dime|echate|echame|hazme|tienes|sabes|quiero|tell|know|got|want|conta|me conta|sabe|tem|quero)\b"
        r"[\w\s]{0,14}\b(chistes?|jokes?|piadas?)\b"
        r"|\b(otro|another|outra|un|a|uma|one more|mais uma)\s+(chiste|joke|piada)\b|^(chiste|joke|piada)s?\b"
        r"|^(j[aeiou]j\w*|h[ae]h\w*|kkk\w*|lol)[\s,!]+(otro|otra|another( one)?|one more|outra|mais uma)\b"
        r"|\b(hazme reir|make me laugh|me faz rir|algo gracioso|something funny|algo engracado)\b")),
    ("thanks", re.compile(r"\b(gracias|muchas gracias|mil gracias|te agradezco|thanks|thank you|thx|ty|cheers|obrigad[oa]|valeu|vlw)\b")),
    ("compliment", re.compile(
        r"(eres (genial|lo maximo|un crack|una crack|increible|muy (bueno|buena|listo|lista|tierno|tierna|gracioso|graciosa))"
        r"|que (lindo|linda|tierno|tierna|crack|bacan|chevere)|buen trabajo|excelente trabajo|me encantas|te quiero|sos (genial|un crack)"
        r"|good (job|bot)|you('re| are) (great|awesome|amazing|cute|the best|funny)|love you|well done"
        r"|voce e (demais|incrivel|fofo|fofa|o melhor)|bom trabalho|mandou bem|amei)")),
    ("laugh", re.compile(r"\b(j[aeiou]j[aeiou]\w*|h[ae]h[ae]\w*|lol|lmao|rofl|kkk+\w*|rsrs\w*|xd)\b|😂|🤣")),
    ("greeting", re.compile(
        r"^(que onda|q onda|que tal|q tal|que hubo|quiubo|wenas?|que hay|como (estas|andas|va|vas)|todo bien|que cuentas|que pex"
        r"|what'?s up|wassup|sup|hey there|how are you|how'?s it going|howdy|e ai|eai|fala|salve|tudo bem|tudo bom|beleza|como vai)\b")),
)
_SOCIAL_FILLER = re.compile(
    r"\b(y|and|e|ok|okay|vale|bueno|oye|hey|ey|che|wey|guey|pana|bro|dude|man|cara|mano|amigo|amiga|crack|parce|muy|so|very"
    r"|muito|mucho|much|tan|really|realmente|que|q|me|you|tu|vos|voce|vc|te|a|el|la|un|uno|una|lo|it|this|that|eso|isso|esto"
    r"|isto|otro|otra|another|outro|outra|mas|more|mais|uno|one|um|uma|por|favor|porfa|please|pls|pfv|plis|ahora|now|agora"
    r"|cuentame|cuenta|dime|tell|say|di|conta|conte|me conta|sabes|know|sabe|algun|alguno|any|some|algum|alguma|de|del|do|da|of"
    r"|sobre|about|on|en|in|em|con|with|com|para|for|eres|sos|are|is|es|e|todo|all|tudo|bien|good|bem|todos|everyone|everybody"
    r"|jaja\w*|jeje\w*|haha\w*|kkk\w*|lol|xd|!+|\?+)\b")


_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]+ ?")
# El modelo local (Qwen) a veces cuela una palabra en chino o japonés; en es/en/pt nunca es correcta.
_FOREIGN_SCRIPT = re.compile("[\u3040-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uAC00-\uD7AF\uF900-\uFAFF]+")


def clean_text(text: str) -> str:
    """Quita lo que el modelo no debía escribir: escrituras de otros idiomas y espacios dobles que dejan."""
    return re.sub(r"[ \t]{2,}", " ", _FOREIGN_SCRIPT.sub(" ", text)).replace(" ,", ",").replace(" .", ".")


def social_cue(text: str) -> str | None:
    """Qué tipo de mensaje social es, o None si trae una pregunta o un tema propio que buscar."""
    folded = _fold(text)
    for cue, pattern in _SOCIAL_CUES:
        if not pattern.search(folded):
            continue
        if cue == "joke":
            return cue  # un chiste sobre lo que sea sigue siendo charla, no una consulta a los PDF
        rest = _SOCIAL_FILLER.sub(" ", re.sub(r"[^\w\s]", " ", pattern.sub(" ", folded)))
        return cue if len(rest.split()) <= 2 else None
    return None


def in_language(answer: str, language: str) -> bool:
    plain = re.sub(r"[#*_>`-]+", " ", CITATION_RE.sub("", answer))
    if len(plain.split()) < 6:  # demasiado corto para juzgar
        return True
    return lang_module.dominant(plain) == language


def cite_answer(answer: str, hits) -> str:
    """Segunda pasada para un borrador redactado con las fuentes pero sin marcas [n]: añade las marcas y borra
    lo que ninguna fuente respalda. Sin citas válidas tras esta pasada, la respuesta se descarta igualmente."""
    numbered = numbered_sources(hits)
    messages = [
        {"role": "system", "content": prompts.CITE_SYSTEM.format(sentinel=prompts.NO_EVIDENCE)},
        {"role": "user", "content": prompts.cite_user(answer, numbered)},
    ]
    response = _client().chat(
        model=settings.OLLAMA_CHAT_MODEL,
        think=False,
        keep_alive=settings.OLLAMA_KEEP_ALIVE,
        options={"temperature": 0, "seed": 42, "num_ctx": settings.OLLAMA_NUM_CTX,
                 "num_predict": budget.fit_output(messages, 1400, "citas")},
        messages=messages,
    )
    return response["message"]["content"]


def translate_answer(answer: str, language: str) -> str:
    messages = [
        {"role": "system", "content": prompts.TRANSLATE_SYSTEM.format(language=prompts.LANGUAGE_NAME[language])},
        {"role": "user", "content": answer},
    ]
    response = _client().chat(
        model=settings.OLLAMA_CHAT_MODEL,
        think=False,
        keep_alive=settings.OLLAMA_KEEP_ALIVE,
        options={"temperature": 0, "num_ctx": settings.OLLAMA_NUM_CTX,
                 "num_predict": budget.fit_output(messages, 1400, "traducción")},
        messages=messages,
    )
    return response["message"]["content"]


def _language_in_segment(folded: str) -> str | None:
    """Idioma pedido en un fragmento del mensaje, o None si el fragmento no es un pedido de idioma."""
    words = re.sub(r"[^\w\s]", " ", folded).split()
    core = _FILLER.sub(" ", " ".join(words)).split()
    found = next((code for code, pattern in _TARGET_LANGUAGE if pattern.search(folded)), None)
    if not found and len(core) <= 2:  # «inglés», «english please», «y portugués?»
        found = next((code for code, pattern in _BARE_LANGUAGE if pattern.search(folded)), None)
    if found and (_LANGUAGE_VERB.search(folded) or len(core) <= 3 or any(p.search(folded) for _, p in _STYLE_PATTERNS)):
        return found
    if not found and len(words) <= 6:  # «tradúcelo», «translate it», «traduz isso»
        return next((code for code, pattern in _TRANSLATE_ONLY if pattern.search(folded)), None)
    return None


def language_request(text: str) -> tuple[str | None, str]:
    """Detecta si el mensaje pide un idioma de respuesta y separa la pregunta que trae, si trae una.

    Devuelve (idioma pedido o None, pregunta incluida o "" si se refiere a la respuesta anterior).
    """
    segments = [part.strip() for part in _SEGMENT.split(text.strip()) if part.strip()]
    target, rest = None, []
    for segment in segments:
        folded = _fold(segment)
        found = _language_in_segment(folded)
        if found:
            target = found
            # Una sola frase larga sin referencia a lo anterior: la pregunta va junto al pedido de idioma.
            if len(segments) == 1 and len(folded.split()) > 10 and not _REFERS_BACK.search(folded):
                pattern = dict(_TARGET_LANGUAGE)[found]
                rest.append(pattern.sub(" ", folded).strip())
            continue
        rest.append(segment)
    if not target:
        return None, ""
    question = " ".join(rest).strip()
    return target, question if len(question.split()) >= 3 else ""


# Instrucciones informales sobre la respuesta: «solo lo más importante», «resúmelo», «más simple»,
# «dame un ejemplo», «más detalle», «en lista». Se comparan sin tildes ni mayúsculas.
_STYLE_PATTERNS = (
    ("brief", re.compile(
        r"\b(lo (mas|realmente) (importante|relevante|esencial|basico)|lo principal|lo esencial|lo clave|lo fundamental"
        r"|resum\w*|mas cort\w*|mas breve|brevemente|breve|en pocas palabras|en una (frase|linea|oracion)|en corto|sintetiz\w*"
        r"|in short|summar\w*|shorter|briefly|key points?|main points?|most important|tl ?dr|in a nutshell|in one sentence"
        r"|o (mais )?importante|o principal|o essencial|mais curto|em poucas palavras|em uma frase)\b")),
    ("simple", re.compile(
        r"\b(mas (simple|sencill\w*|facil|claro)|en palabras (simples|sencillas)|de forma (simple|sencilla)|sencillito"
        r"|no (lo )?entiendo|no entendi|como si tuviera|para (un|una) (nino|nina|principiante)|simpler|simple words"
        r"|plain (words|language)|explain like|eli5|i don.?t understand|mais simples|mais facil|nao entendi|nao entendo"
        r"|palavras simples)\b")),
    ("detail", re.compile(
        r"\b(mas detalle\w*|con detalle|en detalle|ampli(a|alo|ar|ame)|profundiz\w*|desarrolla\w*|explica(lo|me)? mas"
        r"|mas a fondo|more detail\w*|in detail|expand\w*|elaborate|go deeper|mais detalhes|em detalhes|aprofund\w*"
        r"|explique mais)\b")),
    ("examples", re.compile(r"\b(un ejemplo|ejemplos|ejemplific\w*|an example|examples|for example|um exemplo|exemplos)\b")),
    ("list", re.compile(r"\b(en (una )?lista|en (vinetas|puntos)|enumera\w*|punto por punto|as a list|bullet\w*|in points"
                        r"|em (lista|topicos))\b")),
)
# Palabras que no aportan tema: si al quitarlas no queda casi nada, la instrucción es sobre la respuesta anterior.
_STYLE_FILLER = re.compile(
    r"\b(no|si|yes|solo|solamente|nomas|just|only|apenas|pero|but|mas|more|y|and|e|ok|okay|vale|bueno|ahora|now|agora"
    r"|por|favor|porfa|pls|please|plis|dime\w*|dame|da|give|tell|me|puedes|podrias|can|could|you|pode|poderia|quiero"
    r"|want|quero|necesito|need|hazlo|haz|make|do|faz|explica\w*|explain\w*|explique|cuenta\w*|di|dilo|say|eso|esto"
    r"|it|that|this|isso|isto|lo|la|el|los|las|le|un|una|unos|a|an|the|o|os|um|uma|de|del|do|da|of|sobre|about|acerca"
    r"|respuesta|answer|resposta|anterior|previous|otra|vez|again|de nuevo|en|in|em|con|with|com|para|for|que|what|cual"
    r"|is|es|son|are|e|forma|manera|way|mucho|much|muy|very|realmente|really|algo|something|tema|topic"
    r"|deja\w*|deixa\w*|leave|keep|show|muestra\w*|mostra\w*|part|parts|parte|partes|thing|things|cosa|cosas|coisa|coisas"
    r"|bit|poco|pouco|point|points|punto|puntos|ponto|pontos|nada|nothing|todo|all|tudo)\b"
)


# «El segundo punto», «el último caso», «the first point», «o terceiro ponto»: señalan una parte concreta de la
# respuesta anterior. Con una instrucción de formato, el mensaje es una pregunta nueva sobre esa parte.
_ORDINAL_REFERENCE = re.compile(
    r"\b(primer|primero|primera|segundo|segunda|tercer|tercero|tercera|cuarto|cuarta|ultimo|ultima|first|second|third|fourth|last"
    r"|primeiro|terceiro|quarto)\s+(punto|caso|parrafo|ejemplo|principio|alternativa|point|case|paragraph|example|principle|option"
    r"|ponto|exemplo|paragrafo|principio|alternativa)\b")


def style_request(text: str) -> tuple[str | None, str]:
    """Detecta una instrucción sobre cómo responder. Devuelve (estilo o None, pregunta nueva o "").

    «No, solo lo más importante» se refiere a la respuesta anterior (sin pregunta nueva); en cambio
    «lo más importante de la ley de datos personales» trae su propio tema y se responde como pregunta.
    """
    folded = _fold(text)
    for style, pattern in _STYLE_PATTERNS:
        if pattern.search(folded):
            remainder = _STYLE_FILLER.sub(" ", re.sub(r"[^\w\s]", " ", pattern.sub(" ", folded)))
            words = [w for w in remainder.split() if not _LANGUAGE_NAME_WORD.fullmatch(w)]
            return style, text.strip() if len(words) >= 2 or _ORDINAL_REFERENCE.search(folded) else ""
    return None, ""


def _previous_question(history: list[Turn]) -> tuple[str, list[Turn], str | None] | None:
    """Última pregunta real, el contexto que la precedía y la instrucción de formato más reciente.

    Los pedidos anteriores («ahora en español», «solo lo más importante») no son preguntas: se sigue hacia
    atrás hasta la que los originó. La última instrucción de formato se hereda, así «solo lo más importante»
    seguido de «ponlo en inglés» da lo más importante, en inglés.
    """
    inherited = None
    for index in range(len(history) - 1, -1, -1):
        if history[index].role != "user":
            continue
        target, embedded = language_request(history[index].content)
        style, styled = style_request(history[index].content)
        inherited = inherited or style
        if not target and not style:
            return history[index].content, history[:index], inherited
        if embedded or styled:
            return embedded or styled, history[:index], inherited
    return None


# Palabras típicas para distinguir español de portugués en instrucciones cortas, donde el detector duda.
_ES_MARKS = re.compile(r"\b(lo|el|los|las|del|dejame|dame|ahora|quiero|puedes|podrias|eso|esto|pero|muy|mas|y|solo|hazlo|ponlo|dilo|dime|explicalo|porfa|que)\b")
_PT_MARKS = re.compile(r"\b(o|os|as|do|da|dos|das|me deixa|deixa|so|agora|quero|pode|poderia|voce|isso|isto|mas e|muito|mais|nao|faz|coloca|fala|me diz|explica isso)\b")


def _instruction_language(text: str, fallback: str) -> str:
    """Idioma de una instrucción. El inglés se detecta bien; entre español y portugués, en mensajes cortos,
    deciden las palabras típicas de cada uno y, si empatan, el idioma de la conversación."""
    words = text.split()
    if len(words) < 3:
        return fallback
    detected = lang_module.detect(text, fallback)
    if detected not in ("es", "pt") or len(words) >= 8:
        return detected
    folded = _fold(text)
    spanish, portuguese = len(_ES_MARKS.findall(folded)), len(_PT_MARKS.findall(folded))
    if spanish != portuguese:
        return "es" if spanish > portuguese else "pt"
    return fallback if fallback in ("es", "pt") else detected


def _translate_previous(answer: Turn, language: str, mode: str) -> dict | None:
    """Traduce la última respuesta conservando sus marcas [n]; None si la traducción no es fiable."""
    numbers = {c["number"] for c in answer.citations}
    try:
        translated, used = validate_answer(translate_answer(answer.content, language), max(numbers))
    except Exception:
        log.exception("No se pudo traducir la respuesta anterior")
        return None
    used &= numbers
    if not used or not in_language(translated, language) or prompts.NO_EVIDENCE in translated:
        log.info("Traducción descartada: se vuelve a responder la pregunta")
        return None
    return _final(S.ANSWER, translated, language, mode, [c for c in answer.citations if c["number"] in used])


def _translate_social(answer: Turn, language: str, mode: str) -> dict | None:
    """Traduce la última respuesta de charla (un chiste, un saludo); None si no queda en el idioma pedido."""
    try:
        translated = translate_answer(answer.content, language).strip()
    except Exception:
        log.exception("No se pudo traducir la charla anterior")
        return None
    if not translated or not in_language(translated, language):
        return None
    return _final(S.SOCIAL, translated, language, mode)


def _social_reply(text: str, language: str, mode: str, history: list[Turn], cue: str | None, voice: bool) -> Iterator[dict]:
    """Responde a la charla en streaming, con la conversación reciente delante para seguir el hilo de la broma."""
    yield {"type": "status", "stage": "writing"}
    context = memory.window(history, SOCIAL_BUDGET, language, assistant_chars=500)
    collected = ""
    for token in stream_social(text, language, context, cue, voice=voice):
        collected += token
        yield {"type": "token", "text": token}
    reply = clean_text(_EMOJI.sub("", collected)).strip()  # la mascota ya pone la emoción; la voz no lee emojis
    if not reply:
        yield _final(S.GREETING, texts.RESPONSES["greeting"][language], language, mode)
        return
    if not in_language(reply, language):
        yield {"type": "status", "stage": "translating"}
        translated = translate_answer(reply, language).strip()
        if translated and in_language(translated, language):
            reply = translated
    yield _final(S.SOCIAL, reply, language, mode, tone=_SOCIAL_TONE.get(cue or "", "playful"))


def _timed_route(text: str, history: list[Turn], language: str, cancel: threading.Event) -> tuple[str, str, str, int]:
    if cancel.is_set():  # la búsqueda ya decidió antes de que este hilo empezara: no se llama al modelo
        raise Cancelled
    started = time.perf_counter()
    intent, query, spanish = route(text, history, language, cancel=cancel)
    return intent, query, spanish, _ms(started)


@dataclass
class _Consulta:
    """Estado de una consulta mientras pasa por las etapas de run(): cada etapa lee lo que dejaron las anteriores y
    agrega lo suyo. Las etapas son generadores que emiten eventos y devuelven True si ya respondieron (`yield from`
    entrega ese valor)."""
    text: str
    mode: str
    history: list[Turn]
    voice: bool
    timings: dict
    target: str | None = None  # idioma pedido («ahora en inglés»)
    style: str | None = None  # instrucción de formato («solo lo más importante»)
    language: str = "es"  # idioma de la respuesta
    question_language: str = "es"
    plain: str = ""  # la pregunta sin tildes ni signos, para los patrones
    greeting: bool = False
    intent: str = "consulta"
    query: str = ""  # la pregunta reescrita por el clasificador (o la original)
    searched: list[str] = field(default_factory=list)  # con qué se buscó mientras el modelo clasificaba
    queries: list[str] = field(default_factory=list)  # con qué se busca la evidencia
    hits: list | None = None
    exact: bool = False  # las fuentes son el artículo pedido
    named: list[Document] = field(default_factory=list)
    referenced: list[Document] = field(default_factory=list)  # documentos citados antes a los que se refiere
    cited_before: list[str] = field(default_factory=list)
    compare: bool = False
    named_ids: set[str] = field(default_factory=set)


def _final_for(q: _Consulta, status: str, content: str, citations=None, tone: str | None = None, suggestions=None) -> dict:
    return _final(status, content, q.language, q.mode, citations, tone, suggestions)


def _language_event(language: str) -> dict:
    return {"type": "language", "language": language, "label": lang_module.LANGUAGE_LABEL[language]}


def _instructions(q: _Consulta, fallback_language: str) -> Generator[dict, None, bool]:
    """«Ahora en inglés», «tradúcelo», «solo lo más importante»: traduce la respuesta anterior o decide a qué
    pregunta se aplica la instrucción. Fija el idioma de la respuesta."""
    q.target, embedded = language_request(q.text)
    q.style, styled = style_request(q.text)
    asked_in = _instruction_language(q.text, fallback_language)
    last = q.history[-1] if q.history and q.history[-1].role == "assistant" else None
    if q.target and not q.style and not embedded and last and (last.citations or last.status == S.SOCIAL):
        # «Ahora en inglés» / «tradúcelo»: se traduce la última respuesta tal cual. Una respuesta fundamentada
        # conserva sus mismas citas y fuentes; una charla (un chiste) se traduce como texto. Si la traducción no
        # es fiable, se sigue con el camino normal (volver a responder la pregunta).
        yield _language_event(q.target)
        yield {"type": "status", "stage": "translating"}
        if last.citations:
            translated = _translate_previous(last, q.target, q.mode)
        elif last.status == S.SOCIAL:
            translated = _translate_social(last, q.target, q.mode)
        else:
            translated = None
        if translated:
            yield translated
            return True
    if q.target or q.style:
        # «Tradúcelo», «ahora en inglés», «solo lo más importante», «más simple»…: se aplica a la pregunta
        # incluida o, si no hay, a la anterior. Se vuelve a buscar en los PDF: la respuesta conserva fuentes y citas.
        new_question = embedded or styled
        if new_question:
            q.text = new_question
        else:
            previous = _previous_question(q.history)
            if previous is None:
                reply = q.target or asked_in
                yield _language_event(reply)
                yield _final(S.AMBIGUOUS, texts.RESPONSES["ambiguous"][reply], reply, q.mode, suggestions=texts.clarify(reply))
                return True
            q.text, q.history, inherited = previous
            q.style = q.style or inherited
    q.question_language = lang_module.detect(q.text, fallback_language)
    # Sin idioma pedido, se responde en el idioma en que se dio la instrucción.
    q.language = q.target or (asked_in if q.style else q.question_language)
    q.plain = _plain(q.text)
    if not q.target and len(q.plain.split()) <= 3:  # en saludos cortos la palabra indica el idioma mejor que el detector
        q.language = next((code for code, pattern in _WORD_LANGUAGE if pattern.match(q.plain)), q.language)
    yield _language_event(q.language)
    return False


def _courtesy(q: _Consulta) -> Generator[dict, None, bool]:
    """Despedidas y el saludo inicial: textos fijos, sin modelo."""
    short = len(q.plain.split()) <= 6
    if short and _FAREWELL.match(q.plain):
        yield _final_for(q, S.FAREWELL, texts.RESPONSES["farewell"][q.language])
        return True
    q.greeting = short and bool(_GREETING.match(q.plain))
    if q.greeting and not q.history:  # la presentación fija, al empezar
        yield _final_for(q, S.GREETING, texts.RESPONSES["greeting"][q.language])
        return True
    return False


def _route_and_search(q: _Consulta) -> Generator[dict, None, bool]:
    """Charla evidente, o búsqueda en paralelo con el clasificador de intención. Deja `intent`, `query`, `queries`
    y, si la búsqueda en paralelo sirve, `hits`."""
    cue = None if (q.target or q.style) else social_cue(q.text) or ("greeting" if q.greeting else None)
    if cue:  # charla evidente: no hace falta clasificar ni buscar en los PDF
        yield from _social_reply(q.text, q.language, q.mode, q.history, cue, q.voice)
        return True
    yield {"type": "status", "stage": "analyzing"}
    # Se busca mientras el modelo clasifica. Si los PDF ya dan evidencia fuerte (que de todos modos prevalece
    # sobre el clasificador), este se cancela. Un seguimiento se busca también junto a la pregunta anterior,
    # que es de lo que habla («¿y en qué casos no hace falta?»), en lugar de esperar a que el modelo lo reescriba.
    previous = next((t.content for t in reversed(q.history) if t.role == "user"), "")
    q.searched = [q.text, f"{previous} {q.text}"] if previous else [q.text]
    cancel = threading.Event()
    future = _ROUTER_POOL.submit(_timed_route, q.text, q.history, q.language, cancel)
    spanish = ""
    try:
        yield {"type": "status", "stage": "searching"}
        q.hits = retrieval.search(q.searched, timings=q.timings)
        strong = retrieval.best_similarity(q.hits) >= settings.RAG_STRONG_SIMILARITY
        # Solo en español: en otro idioma el clasificador aporta la traducción con la que se busca. Y nunca
        # si la pregunta es explícitamente sobre el asistente («¿qué puedes hacer?»).
        if strong and q.question_language == "es" and not _ABOUT_ASSISTANT.match(q.plain):
            q.intent, q.query = "consulta", q.text
            future.cancel()  # si aún no empezó, ni siquiera arranca
            q.timings["classifier"] = "skipped"
            q.queries = q.searched
        else:
            waited = time.perf_counter()
            q.intent, q.query, spanish, classify_ms = future.result()
            q.timings.update(classify_ms=classify_ms, classify_wait_ms=_ms(waited), classifier="parallel")
            q.queries = [q.query if q.history else q.text]  # solo los seguimientos necesitan reescritura
            if q.history:
                q.hits = None  # la búsqueda se repite con la pregunta reescrita
    finally:
        cancel.set()
    if q.question_language != "es":
        # Los PDF están en español: se busca también con la traducción. El clasificador a veces la deja en
        # standalone_query y no en spanish_query; buscar solo con el original pierde el artículo que responde.
        for extra in (q.query, spanish):
            if extra and extra.lower() not in {query.lower() for query in q.queries}:
                q.queries.append(extra)
    if q.intent == "sobre_asistente":
        yield _final_for(q, S.ABOUT, texts.RESPONSES["about"][q.language])
        return True
    if q.intent == "charla":
        yield from _social_reply(q.text, q.language, q.mode, q.history, None, q.voice)
        return True
    if q.hits is None or q.queries != q.searched:
        if q.hits is None:
            yield {"type": "status", "stage": "searching"}
        q.hits = retrieval.search(q.queries, timings=q.timings)  # el vector de la pregunta original sale de la caché
    return False


def _named_documents(q: _Consulta) -> Generator[dict, None, bool]:
    """Leyes, artículos y documentos que la pregunta nombra o a los que se refiere: se resuelven con certeza (sin
    el modelo) y sus fragmentos pasan al frente de las fuentes."""
    asked_text = " ".join(q.queries)
    # Una ley o un artículo que el corpus no tiene: se sabe con certeza, sin preguntarle al modelo.
    unknown = articles.unknown_laws(asked_text, q.hits)
    if unknown:
        log.info("Sin evidencia: la pregunta nombra %s y no está en el corpus", unknown)
        yield _final_for(q, S.NO_EVIDENCE, texts.RESPONSES["missing_law"][q.language].format(law=unknown[0]))
        return True
    # «La Constitución» con dos constituciones de países distintos en el corpus, y la pregunta no dice cuál: se
    # pregunta en lugar de elegir una (criterio de gestión de la ambigüedad).
    choices = articles.document_choices(asked_text)
    if choices:
        log.info("Ambigua: la pregunta puede referirse a %s", [d.title for d in choices])
        options = texts.OR[q.language].join(f"«{d.title}»" for d in choices)
        yield _final_for(q, S.AMBIGUOUS, texts.RESPONSES["which_document"][q.language].format(documents=options),
                         suggestions=texts.document_options(asked_text, choices, q.mode))
        return True
    asked = articles.requested(asked_text)
    if asked is not None and asked.documents:
        found = retrieval.hits_for(articles.chunks_for(asked), q.queries)
        if not found:
            log.info("Sin evidencia: el artículo %d no está en %s", asked.article, [d.title for d in asked.documents])
            content = texts.RESPONSES["missing_article"][q.language].format(
                article=asked.article, document=" / ".join(d.title for d in asked.documents))
            yield _final_for(q, S.NO_EVIDENCE, content)
            return True
        # El artículo pedido va primero; la búsqueda semántica completa el contexto.
        ids = {hit.chunk_id for hit in found}
        q.hits = (found + [hit for hit in q.hits if hit.chunk_id not in ids])[:max(len(q.hits), settings.RAG_TOP_K)]
        q.exact = True
        q.timings["article"] = asked.article
    named = articles.named_documents(asked_text)
    q.compare = bool(_COMPARE.search(q.text))
    q.referenced, q.cited_before = ([], []) if (named or q.exact) else referenced_documents(q.text, q.history, q.compare)
    q.named = named or q.referenced
    if q.referenced:  # solo esos documentos: son los que la pregunta pide relacionar
        q.hits = referenced_hits(q.referenced, q.cited_before, q.queries, q.timings)
        q.timings["documents"] = len({hit.document_id for hit in q.hits})
    elif (q.named and not q.exact) or q.compare:
        q.hits = cover_documents(q.hits, q.queries, [] if q.exact else q.named, q.compare, q.timings)
        q.timings["documents"] = len({hit.document_id for hit in q.hits})
    # Solo los que la pregunta nombra: una respuesta que cita un documento al que se llegó por referencia no
    # corrige ninguna premisa, y si dice «no hay información» es una negativa.
    q.named_ids = {str(document.pk) for document in q.named if document not in q.referenced}
    return False


def _evidence_gates(q: _Consulta) -> Generator[dict, None, bool]:
    """Sin evidencia suficiente, fuera de dominio, ambigua o con un país o sigla que las fuentes no mencionan:
    se responde con un texto fijo en lugar de llamar al modelo."""
    best = retrieval.best_similarity(q.hits)
    q.timings.update(hits=len(q.hits), best_similarity=round(best, 3))
    # El texto de la pregunta solo va al log si se pide (LOG_QUERY_TEXT): del invitado no se guarda nada suyo.
    shown = repr(q.query[:80]) if settings.LOG_QUERY_TEXT else f"<{len(q.query)} caracteres>"
    log.info("intent=%s best=%.3f hits=%d query=%s", q.intent, best, len(q.hits), shown)

    # Una coincidencia fuerte en los PDF prevalece sobre un clasificador pequeño que puede equivocarse.
    if best < settings.RAG_STRONG_SIMILARITY and not q.exact:
        if q.intent == "fuera_de_dominio":
            yield _final_for(q, S.OUT_OF_DOMAIN, texts.RESPONSES["out_of_domain"][q.language])
            return True
        if q.intent == "ambigua":
            yield _final_for(q, S.AMBIGUOUS, texts.RESPONSES["ambiguous"][q.language], suggestions=texts.clarify(q.language))
            return True
    # Si la pregunta señala documentos ya citados, la evidencia son esos documentos: basta que sus fragmentos
    # puedan llegar al modelo (RAG_KEEP_SIMILARITY), y el modelo todavía puede responder que no alcanzan.
    if best < (settings.RAG_KEEP_SIMILARITY if q.referenced else settings.RAG_MIN_SIMILARITY) and not q.exact:
        yield _final_for(q, S.NO_EVIDENCE, texts.RESPONSES["no_evidence"][q.language])
        return True

    missing = missing_entity(q.text, q.hits)
    if missing:
        # Con varios documentos sobre el mismo tema, el fragmento que nombra el país o la sigla puede quedar por
        # debajo de los primeros: se busca más hondo antes de concluir que el corpus no lo trata. Solo cuenta si
        # ese fragmento es evidencia por sí mismo (RAG_MIN_SIMILARITY): una mención de paso no responde la pregunta.
        deeper = [h for h in retrieval.search(q.queries, top_k=DEEP_TOP_K, timings=q.timings)
                  if h.similarity >= settings.RAG_MIN_SIMILARITY and mentions(missing, h)]
        if deeper:
            ids = {hit.chunk_id for hit in deeper}
            q.hits = (deeper + [hit for hit in q.hits if hit.chunk_id not in ids])[:max(len(q.hits), settings.RAG_TOP_K)]
            q.timings["deep_search"] = missing
            missing = missing_entity(q.text, q.hits)
    if missing:
        log.info("Sin evidencia: la pregunta nombra %r y ningún fragmento lo menciona", missing)
        yield _final_for(q, S.NO_EVIDENCE, texts.RESPONSES["no_evidence"][q.language])
        return True
    return False


def _stream_draft(q: _Consulta, wording: str, plan) -> Generator[dict, None, str]:
    """Redacta en streaming. Retiene el comienzo mientras pueda ser la marca NO_EVIDENCE, que no debe verse.
    Devuelve el texto completo."""
    started = time.perf_counter()
    context = memory.window(q.history, plan.history_budget, q.language)
    if q.history:
        q.timings["history_ms"] = _ms(started)  # incluye el resumen de lo antiguo si no estaba en caché
    collected, released = "", False
    hold = len(prompts.NO_EVIDENCE) + 2
    q.timings["llm"] = {}
    for token in stream_answer(q.mode, q.language, wording, q.hits, voice=q.voice, style=q.style, context=context,
                               plan=plan, stats=q.timings["llm"]):
        collected += token
        if not released:
            if len(collected.lstrip()) < hold and prompts.NO_EVIDENCE.startswith(collected.lstrip()[:len(prompts.NO_EVIDENCE)]):
                continue
            released = True
            token = collected
        yield {"type": "token", "text": token}
    return collected


def _checked_answer(q: _Consulta, collected: str) -> tuple[str, set[int]]:
    """Valida las citas del borrador: quita una negativa inicial si igual responde con varias fuentes y pide las
    marcas [n] en una segunda pasada si respondió sin ellas."""
    answer, used = validate_answer(clean_text(collected), len(q.hits))

    def corrects_premise(used: set[int]) -> bool:
        # «No existe ninguna prohibición en la Ley 25.326…», citando esa ley: corrige la premisa de la pregunta
        # sobre un documento que nombra. Aunque suene a negativa, es la respuesta.
        return any(q.hits[n - 1].document_id in q.named_ids for n in used)

    if (prompts.NO_EVIDENCE not in answer and len(used) >= 2 and not corrects_premise(used)
            and looks_like_refusal(answer)):
        # Abre diciendo «las fuentes no contienen…» pero luego responde con varias citas (pasa sobre todo al
        # redactar en otro idioma): se quita esa frase en lugar de descartar una respuesta fundamentada.
        answer, used = validate_answer(drop_refusals(answer), len(q.hits))
    if not used and answer and prompts.NO_EVIDENCE not in answer and not looks_like_refusal(answer):
        # Respondió con las fuentes pero sin marcas [n]: antes se descartaba una respuesta fundamentada y el
        # usuario veía «no hay información» justo después de leerla. Se piden las citas en una segunda pasada.
        started = time.perf_counter()
        answer, used = validate_answer(clean_text(cite_answer(answer, q.hits)), len(q.hits))
        q.timings["cite_ms"] = _ms(started)
        log.info("Respuesta sin citas reparada: %d fuentes citadas", len(used))
    if prompts.NO_EVIDENCE in answer or not used or (looks_like_refusal(answer) and not corrects_premise(used)):
        return "", set()
    return answer, used


def _answer(q: _Consulta) -> Generator[dict, None, bool]:
    """Fuentes, redacción en streaming, validación de citas, idioma y la respuesta final."""
    # El modelo lee la pregunta con las palabras del usuario. La reescritura solo hace falta en un seguimiento;
    # en la primera pregunta, a veces el clasificador la traduce al español, y con la pregunta y las fuentes en
    # español una respuesta en portugués deriva al español («Explicación», «prensa»).
    wording = q.query if q.history else q.text
    if q.referenced:  # el modelo recibe la referencia resuelta, no «el otro manual»
        wording += "\n\n" + prompts.REFERENCED_DOCUMENTS.format(documents="; ".join(d.title for d in q.referenced))
        if q.compare and len(q.referenced) > 1:
            wording += prompts.COMPARE_DOCUMENTS
    plan = budget.plan_answer(q.mode, q.language, wording, q.hits, bool(q.history), answer_tokens(q.voice, q.style),
                              ANSWER_BUDGET, voice=q.voice, style=q.style)
    q.hits = plan.hits
    sources = [_source_dict(i, h) for i, h in enumerate(q.hits, start=1)]
    yield {"type": "sources", "citations": sources}
    yield {"type": "status", "stage": "writing"}

    collected = yield from _stream_draft(q, wording, plan)
    q.timings["context"] = plan.report()
    answer, used = _checked_answer(q, collected)
    if not used:
        yield _final_for(q, S.NO_EVIDENCE, texts.RESPONSES["no_evidence"][q.language])
        return True
    if not in_language(answer, q.language):  # se responde siempre en el idioma de la pregunta
        yield {"type": "status", "stage": "translating"}
        started = time.perf_counter()
        translated, translated_used = validate_answer(translate_answer(answer, q.language), len(q.hits))
        q.timings["translate_ms"] = _ms(started)
        if translated_used and in_language(translated, q.language):
            answer, used = translated, translated_used
        else:
            log.warning("No se pudo traducir la respuesta a %s", q.language)
    if q.mode == "C" and not q.voice:  # en voz se leería una lista de títulos; el visor de fuentes ya la muestra
        answer = with_framework(answer, q.language, q.hits, used)
    assumption = None if (q.history or q.named or q.voice) else assumed_law(q.text, q.language, q.hits, used)
    if q.referenced:
        assumption = texts.REFERENCED[q.language].format(
            documents=texts.AND[q.language].join(f"«{d.title}»" for d in q.referenced))
    if assumption:
        answer = f"*{assumption}*\n\n{answer}"
    yield _final_for(q, S.ANSWER, answer, [s for s in sources if s["number"] in used])
    return True


def run(text: str, mode: str, history: list[Turn], fallback_language: str, voice: bool = False,
        timings: dict | None = None) -> Iterator[dict]:
    """Genera eventos `language`, `status`, `sources`, `token` y un `final` (o `error`). `voice` pide la versión hablada.

    `history` es la conversación anterior en orden cronológico; cada llamada al modelo toma de ella lo que cabe
    en su presupuesto de tokens (chat/memory.py). `timings` recibe el tiempo de cada etapa (chat/metrics.py).

    Etapas, en orden; cualquiera puede terminar el turno con una respuesta: instrucciones de idioma y formato →
    cortesía → clasificación y búsqueda → documentos nombrados → compuertas de evidencia → respuesta.
    """
    q = _Consulta(text, mode, history, voice, {} if timings is None else timings)
    if (yield from _instructions(q, fallback_language)) or (yield from _courtesy(q)):
        return
    try:
        for stage in (_route_and_search, _named_documents, _evidence_gates, _answer):
            if (yield from stage(q)):
                return
    except Exception:
        log.exception("Fallo al procesar la consulta")
        yield {"type": "error", "content": texts.RESPONSES["error"][q.language], "language": q.language}
