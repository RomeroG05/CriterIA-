"""Consultas que piden un artículo concreto de una norma («¿Qué dice el artículo 14 de la Constitución?»).

La búsqueda semántica no sabe de números: puede traer el artículo 41 para una pregunta sobre el 14, y no puede
saber que el artículo 300 no existe. Como cada fragmento guarda el artículo en que cae, aquí se resuelve de forma
exacta: se buscan los fragmentos de ese artículo en la norma nombrada, y si no hay ninguno se sabe con certeza que
el corpus no lo contiene.
"""
import re
from dataclasses import dataclass

from . import countries, directory
from .countries import fold
from .models import Chunk, Document

_ARTICLE = re.compile(r"\bart(?:[ií]culo|igo|icle|s?\.)\s*(?:n[º°.]?\s*)?(\d{1,3})(?!\s*[.,]?\d)", re.I)
# «Ley 25.326», «ley 25326», «Ley 1341 de 2009», «Ley N° 19.628», «Decreto 100/2020»: el número (con o sin puntos de
# miles, desde tres cifras) y, si lo dice, el año. Sirve para cualquier país: se compara con los títulos del corpus.
_LAW_NUMBER = re.compile(
    r"\b(?:ley|law|lei|decreto)\s*(?:n(?:[º°]|[uú]mero|o\.?)?\s*)?(\d{1,3}(?:\.\d{3})+|\d{3,6})(?:\s*(?:de|del|of|/)\s*(\d{4}))?\b",
    re.I)
_CONSTITUTION = re.compile(r"\bconstitu(cion|tion|icao)\b")
_QUOTED = re.compile(r"«([^«»]{6,200})»")
# Para comparar otros nombres con la pregunta: sin tildes, sin artículos ni preposiciones, «law»/«lei» como «ley» y
# sin la marca de número («n.º 2» → «2»). Así «la ley de la propiedad intelectual» coincide con «ley de propiedad
# intelectual» sin enumerar cada variante en el CSV.
_FILLER = {"de", "del", "la", "las", "el", "los", "lo", "of", "the", "da", "das", "do", "dos"}
_SAME_WORD = {"law": "ley", "lei": "ley"}
_NUMBER_MARK = re.compile(r"\b(?:n[o°]?|nro|numero|number|num)\.?\s*(?=\d)")
MAX_CHUNKS = 3


@dataclass
class Request:
    article: int
    documents: list[Document]


@dataclass
class Named:
    """Documentos que la pregunta nombra. `choices`: un mismo nombre corresponde a documentos de varios países
    («la Constitución» con dos constituciones) y la pregunta no dice cuál; hay que preguntarlo, no elegir."""
    mentioned: bool  # nombra algún documento, aunque el corpus no lo tenga («Ley 27.999»)
    documents: list[Document]
    choices: list[Document]


def _words(text: str) -> str:
    words = re.findall(r"[a-z0-9]+", _NUMBER_MARK.sub("", fold(text)))
    return " ".join(_SAME_WORD.get(w, w) for w in words if w not in _FILLER)


def _digits(number: str) -> str:
    return number.replace(".", "")


def _law_numbers(text: str) -> list[tuple[str, str, str]]:
    """(número tal como se escribió, solo cifras, año o «»)."""
    return [(number, _digits(number), year) for number, year in _LAW_NUMBER.findall(text)]


def _groups(text: str) -> list[tuple[list[directory.Entry], bool]]:
    """Un grupo por cada forma en que la pregunta nombra documentos, con los del corpus que le corresponden.
    El booleano dice si el grupo es exacto (un valor entre comillas de una categoría): no hay nada que desambiguar."""
    entries = directory.entries()
    found: list[tuple[list[directory.Entry], bool]] = []
    for _, digits, year in _law_numbers(text):
        same = [e for e in entries if digits in {d for _, d, _ in _law_numbers(e.title)}]
        dated = [e for e in same if year and (e.year == int(year) or year in e.title)]
        found.append((dated or same, False))
    for quoted in (q.strip().lower() for q in _QUOTED.findall(text)):  # sugerencias y categorías citan el valor exacto
        kinds = {value for value, label in Document.Kind.choices if label.lower() == quoted}
        found.append(([e for e in entries if quoted in {e.title.lower(), e.country.lower(), e.media.lower()} or e.kind in kinds], True))
    if _CONSTITUTION.search(fold(text)):
        found.append(([e for e in entries if e.kind == Document.Kind.CONSTITUTION], False))
    words = f" {_words(text)} "
    by_alias: dict[str, list[directory.Entry]] = {}
    for entry in entries:
        for alias in {_words(a) for a in entry.aliases} - {""}:
            if f" {alias} " in words:
                by_alias.setdefault(alias, []).append(entry)
    found += [(group, False) for group in by_alias.values()]
    return found


def resolve(text: str) -> Named:
    """Documentos del corpus que la pregunta nombra: por número de ley, por un valor de categoría entre comillas o por
    alguno de sus nombres (`Document.aliases`: «el Estatuto del Periodista», «la política de Chequeado»). La búsqueda
    semántica puede dejarlos fuera de los primeros fragmentos cuando la pregunta habla de otro tema (p. ej. «¿por qué
    la Ley 25.326 prohíbe usar IA?» trae el informe sobre IA). Si un nombre corresponde a documentos de varios
    países, se queda con los del país que la pregunta menciona; si no menciona ninguno, son opciones a preguntar."""
    groups = _groups(text)
    if not groups:
        return Named(False, [], [])
    available = countries.groups()
    asked = set(countries.named_in(text, available))
    chosen: list[directory.Entry] = []
    choices: list[directory.Entry] = []
    for group, exact in groups:
        if not exact and len({countries.of(e.country, available) for e in group}) > 1:
            narrowed = [e for e in group if countries.of(e.country, available) in asked]
            if not narrowed:
                choices += [e for e in group if e not in choices]
                continue
            group = narrowed
        chosen += [e for e in group if e not in chosen]
    ids = [e.pk for e in chosen + choices]
    documents = {d.pk: d for d in Document.objects.filter(pk__in=ids)} if ids else {}
    return Named(True, [documents[e.pk] for e in chosen if e.pk in documents],
                 [documents[e.pk] for e in choices if e not in chosen and e.pk in documents])


def named_documents(text: str) -> list[Document]:
    return resolve(text).documents


def document_choices(text: str) -> list[Document]:
    """Documentos entre los que hay que elegir porque la pregunta los nombra igual y no dice de qué país."""
    return resolve(text).choices


def requested(text: str) -> Request | None:
    """Artículo y norma que pide la pregunta, o None si no pide un artículo de una norma del corpus concreta."""
    article = _ARTICLE.search(text)
    if not article:
        return None
    named = resolve(text)
    if not named.mentioned:
        return None  # «el artículo 5» sin decir de qué norma: lo resuelve la búsqueda normal
    return Request(int(article[1]), named.documents)


def unknown_laws(text: str, hits) -> list[str]:
    """Leyes que la pregunta nombra por número y que no son un documento del corpus ni aparecen en los fragmentos
    recuperados («Ley 27.999»). Responder sobre ellas sería inventar."""
    missing = []
    numbers = _law_numbers(text)
    in_corpus = {d for entry in directory.entries() for _, d, _ in _law_numbers(entry.title)} if numbers else set()
    for written, digits, _ in numbers:
        forms = {digits, f"{int(digits):,}".replace(",", ".")}  # «25326» y «25.326»
        mentioned = any(form in hit.text for hit in hits for form in forms)
        if not mentioned and digits not in in_corpus:
            missing.append(f"Ley {written}")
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
