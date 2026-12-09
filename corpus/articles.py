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
# Normas que se nombran sin número. Cada clave se busca en la pregunta sin tildes y en minúsculas.
_NAMED = {
    "constitu": {"kind": Document.Kind.CONSTITUTION},
    "estatuto del periodista": {"title__icontains": "Estatuto del Periodista"},
    "propiedad intelectual": {"title__icontains": "Propiedad Intelectual"},
    "datos personales": {"title__icontains": "Datos Personales"},
    "comunicacion audiovisual": {"title__icontains": "Comunicación Audiovisual"},
    "medios audiovisuales": {"title__icontains": "Comunicación Audiovisual"},
}
MAX_CHUNKS = 3


@dataclass
class Request:
    article: int
    documents: list[Document]


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def requested(text: str) -> Request | None:
    """Artículo y norma que pide la pregunta, o None si no pide un artículo de una norma del corpus concreta."""
    article = _ARTICLE.search(text)
    if not article:
        return None
    filters = [{"title__icontains": f"{a}.{b}"} for a, b in _LAW_NUMBER.findall(text)]
    plain = _plain(text)
    filters += [lookup for key, lookup in _NAMED.items() if key in plain]
    if not filters:
        return None  # «el artículo 5» sin decir de qué norma: lo resuelve la búsqueda normal
    documents = []
    for lookup in filters:
        documents += [d for d in Document.objects.filter(status=Document.Status.READY, **lookup) if d not in documents]
    return Request(int(article[1]), documents)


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
