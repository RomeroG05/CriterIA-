"""Consultas que piden un artículo concreto de una norma («¿Qué dice el artículo 14 de la Constitución?»).

La búsqueda semántica no sabe de números: puede traer el artículo 41 para una pregunta sobre el 14, y no puede
saber que el artículo 300 no existe. Como cada fragmento guarda el artículo en que cae, aquí se resuelve de forma
exacta: se buscan los fragmentos de ese artículo en la norma nombrada, y si no hay ninguno se sabe con certeza que
el corpus no lo contiene.
"""
import re
import unicodedata
from dataclasses import dataclass

from .models import Chunk, Document

_ARTICLE = re.compile(r"\bart(?:[ií]culo|igo|icle|s?\.)\s*(?:n[º°.]?\s*)?(\d{1,3})(?!\s*[.,]?\d)", re.I)
_LAW_NUMBER = re.compile(r"\b(?:ley|law|lei|decreto)\s*(?:n(?:[º°]|[uú]mero|o\.?)?\s*)?(\d{1,2})\.?(\d{3})\b", re.I)
# Documentos que se nombran sin número. Cada patrón se busca en la pregunta sin tildes y en minúsculas; deben nombrar
# el documento, no su tema: «datos personales» es un tema, «la ley de datos personales» es la Ley 25.326.
_NAMED = (
    (r"\bconstitu(cion|tion|icao)\b", {"kind": Document.Kind.CONSTITUTION}),
    (r"\bestatuto del periodista", {"title__icontains": "Estatuto del Periodista"}),
    (r"\b(ley|law|lei) (de )?(la )?propiedad intelectual", {"title__icontains": "Propiedad Intelectual"}),
    (r"\b(ley|law|lei) (de )?(proteccion de )?(los )?datos personales", {"title__icontains": "Ley 25.326"}),
    (r"\b(ley|law|lei) (de )?(servicios de )?comunicacion audiovisual|\bley de medios", {"title__icontains": "Comunicación Audiovisual"}),
    (r"\bargentina digital\b", {"title__icontains": "Argentina Digital"}),
    (r"\bdisposicion 2/2023|\bdisposicion (n[o°º.]? ?)?2 de 2023", {"title__icontains": "Disposición 2/2023"}),
    (r"\bresolucion 161", {"title__icontains": "Resolución 161/2023"}),
    (r"\bnormas argentinas de ejercicio", {"title__icontains": "Normas argentinas de ejercicio"}),
    (r"\bchequeado\b", {"publisher__icontains": "Chequeado"}),
    (r"\btodo ?jujuy\b", {"publisher__icontains": "Todo Jujuy"}),
    (r"\bguia (de adepa|para el uso de la (ia|inteligencia artificial))", {"title__icontains": "Guía para el uso de la IA"}),
    (r"\binforme (de adepa|inteligencia artificial y medios)", {"title__icontains": "medios argentinos 2026"}),
)
_QUOTED = re.compile(r"«([^«»]{6,200})»")
MAX_CHUNKS = 3


@dataclass
class Request:
    article: int
    documents: list[Document]


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def _lookups(text: str) -> list[dict]:
    filters = [{"title__icontains": f"{a}.{b}"} for a, b in _LAW_NUMBER.findall(text)]
    for quoted in (q.strip() for q in _QUOTED.findall(text)):  # sugerencias y categorías citan el valor exacto
        filters += [{"title__iexact": quoted}, {"country__iexact": quoted}, {"media__iexact": quoted}]
        filters += [{"kind": value} for value, label in Document.Kind.choices if label.lower() == quoted.lower()]
    plain = _plain(text)
    return filters + [lookup for pattern, lookup in _NAMED if re.search(pattern, plain)]


def named_documents(text: str) -> list[Document]:
    """Documentos del corpus que la pregunta nombra: por número de ley o por su nombre («el Estatuto del Periodista»,
    «la política de Chequeado»). La búsqueda semántica puede dejarlos fuera de los primeros fragmentos cuando la
    pregunta habla de otro tema (p. ej. «¿por qué la Ley 25.326 prohíbe usar IA?» trae el informe sobre IA)."""
    documents: list[Document] = []
    for lookup in _lookups(text):
        documents += [d for d in Document.objects.filter(status=Document.Status.READY, **lookup) if d not in documents]
    return documents


def requested(text: str) -> Request | None:
    """Artículo y norma que pide la pregunta, o None si no pide un artículo de una norma del corpus concreta."""
    article = _ARTICLE.search(text)
    if not article or not _lookups(text):
        return None  # «el artículo 5» sin decir de qué norma: lo resuelve la búsqueda normal
    return Request(int(article[1]), named_documents(text))


def unknown_laws(text: str, hits) -> list[str]:
    """Leyes que la pregunta nombra por número y que no son un documento del corpus ni aparecen en los fragmentos
    recuperados («Ley 27.999»). Responder sobre ellas sería inventar."""
    missing = []
    for a, b in _LAW_NUMBER.findall(text):
        number = f"{a}.{b}"
        mentioned = any(number in hit.text or f"{a}{b}" in hit.text for hit in hits)
        if not mentioned and not Document.objects.filter(title__icontains=number).exists():
            missing.append(f"Ley {number}")
    return missing


def section_numbers(label: str) -> set[int]:
    """«Art. 14» → {14}; «Arts. 3–5» → {3, 4, 5}; «Arts. 166, 1, 2» → {166, 1, 2}.
    Los artículos de un anexo («Art. 166 · Anexo I, Arts. 1–3») no son los de la norma: «artículo 2 de la ley» no
    debe traer el artículo 2 del estatuto anexo."""
    numbers: set[int] = set()
    main = " · ".join(part for part in label.split(" · ") if not part.startswith("Anexo"))
    for first, last in re.findall(r"(\d+)(?:\s*[–-]\s*(\d+))?", main):
        start, end = int(first), int(last or first)
        numbers.update(range(start, end + 1) if end - start < 400 else (start, end))
    return numbers


def chunks_for(request: Request) -> list[Chunk]:
    """Fragmentos del artículo pedido en las normas nombradas; vacío si el corpus no tiene ese artículo."""
    found: list[Chunk] = []
    for document in request.documents:
        candidates = Chunk.objects.filter(document=document).exclude(section="").only("id", "section", "order")
        found += [c for c in candidates if request.article in section_numbers(c.section)]
    found.sort(key=lambda c: (len(section_numbers(c.section)), c.order))  # primero el que es solo ese artículo
    return found[:MAX_CHUNKS]
