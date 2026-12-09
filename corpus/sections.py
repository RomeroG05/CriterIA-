"""Artículo en que cae cada fragmento, para citar «Art. 14» además de la página.

Solo cuentan los encabezados («ARTÍCULO 14.-», «Art. 2º)–», «ARTICULO 5° —», «Artículo 51 El autor…»,
«NOTA artículo 40 La realización…»), no las menciones dentro del texto («el art. 2 y otorga…», «Art. 11;»).
Un fragmento que empieza a mitad de un artículo hereda el último encabezado de los fragmentos anteriores.
Los anexos («ANEXO I Recomendaciones…») abren su propia sección: lo que sigue no es el último artículo de la norma,
y si el anexo tiene articulado propio se nombra con él («Anexo I, Art. 3»).
"""
import re

_CAPITAL = r"(?=\(?[A-ZÁÉÍÓÚÑ¿“\"])"
_HEADINGS = (
    # Cualquier forma seguida de guion: «14.-», «2º)–», «5° —».
    re.compile(r"\b(?:ART[IÍ]CULO|Art[ií]culo|ART\.|Art\.)\s*(\d{1,3})(?:\s*(?:[º°]|bis\b|ter\b))?\s*[.)]?\s*[-–—]"),
    # Con ordinal y el texto del artículo a continuación: «Artículo 1º A los efectos», «Art. 3° (Archivos…)».
    re.compile(r"\b(?:ART[IÍ]CULO|Art[ií]culo|ART\.|Art\.)\s*(\d{1,3})\s*[º°]\s+" + _CAPITAL),
    # Palabra completa con mayúscula inicial y el texto a continuación: «Artículo 51 El autor».
    re.compile(r"\b(?:ART[IÍ]CULO|Art[ií]culo)\s+(\d{1,3})\s+" + _CAPITAL),
    # Notas al articulado: «NOTA artículo 40 La realización…».
    re.compile(r"\bNOTA\s+art[ií]culo\s+(\d{1,3})\s+" + _CAPITAL, re.I),
)

# Encabezado de anexo: «…Oficial) ANEXO I Recomendaciones», «…Fernández. ANEXO I ARTICULO 1°», «#JGM ANEXO II».
# No lo son las menciones «que como ANEXO I (DI-2023…)» ni «del ANEXO de la Resolución»: van tras una palabra en
# minúscula, seguidas de un paréntesis o sin número.
_ANNEX = re.compile(r"\bANEXO\s+([IVX]{1,4}|\d{1,2})\b(?!\s*\()")
_AFTER_WORD = re.compile(r"[a-záéíóúñü]\s*$")


def headings(text: str) -> list[tuple[int, int]]:
    """(posición, número) de cada encabezado de artículo, en orden de aparición."""
    found: dict[int, int] = {}
    for pattern in _HEADINGS:
        for match in pattern.finditer(text):
            found.setdefault(match.start(), int(match[1]))
    return sorted(found.items())


def label(numbers: list[int]) -> str:
    distinct = [n for i, n in enumerate(numbers) if i == 0 or n != numbers[i - 1]]
    if not distinct:
        return ""
    if len(distinct) == 1:
        return f"Art. {distinct[0]}"
    if distinct == sorted(distinct):
        return f"Arts. {distinct[0]}–{distinct[-1]}"
    return "Arts. " + ", ".join(map(str, distinct[:3]))  # la numeración vuelve a empezar (otra norma en el PDF)


def annexes(text: str) -> list[tuple[int, str]]:
    """(posición, «Anexo I») de cada encabezado de anexo."""
    return [(m.start(), f"Anexo {m[1]}") for m in _ANNEX.finditer(text)
            if not _AFTER_WORD.search(text[max(0, m.start() - 30):m.start()])]


def _describe(segments: list[tuple[str | None, list[int]]]) -> str:
    parts = []
    for annex, numbers in segments:
        articles = label(numbers)
        if annex:
            parts.append(f"{annex}, {articles}" if articles else annex)
        elif articles:
            parts.append(articles)
    return " · ".join(parts)


def assign(texts: list[str]) -> list[str]:
    """Sección de cada fragmento de un documento, en el orden del documento."""
    annex: str | None = None
    article: int | None = None
    sections = []
    for text in texts:
        marks = sorted(headings(text) + annexes(text))
        opens = bool(marks) and marks[0][0] <= len(text) - len(text.lstrip())
        # Si no empieza con un encabezado, el fragmento sigue donde quedó el anterior (anexo y artículo).
        inherited = [] if article is None or opens else [article]
        segments = [] if opens and isinstance(marks[0][1], str) else [(annex, inherited)]
        for _, mark in marks:
            if isinstance(mark, str):
                segments.append((mark, []))
                annex, article = mark, None
            else:
                segments[-1][1].append(mark)
                article = mark
        sections.append(_describe(segments))
    return sections
