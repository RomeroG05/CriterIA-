"""Países que una pregunta puede nombrar, con sus formas en español, inglés y portugués.

Lo usan la compuerta de evidencia (una pregunta sobre México con fragmentos solo argentinos no tiene respuesta) y la
resolución de documentos nombrados (si hay dos constituciones, «la Constitución de Ecuador» elige una). La lista fija
reúne las variantes (adjetivos, otros idiomas); los países de los documentos del corpus se añaden solos, así que un
PDF de un país nuevo no exige tocar código: como mucho, añadir aquí sus variantes para reconocer «hondureño».
"""
import re
import unicodedata

from . import directory

# Raíces sin tildes; la primera de cada grupo es su nombre. Se buscan al comienzo de palabra.
_KNOWN = (
    ("argentin",), ("mexic",), ("brasil", "brazil"), ("ecuador", "ecuatori", "equator", "equatori"), ("chile",), ("colombia",),
    ("peru",), ("uruguay", "uruguai"), ("paraguay", "paraguai"), ("bolivia",), ("venezuel",), ("cuba",),
    ("espana", "spain", "espanha"), ("estados unidos", "united states", "eeuu", "ee uu", "estadounidense"),
    ("reino unido", "united kingdom", "britan", "british"), ("francia", "france"), ("alemania", "germany", "alemanha"),
    ("italia", "italy"), ("china",), ("japon", "japan", "japao"), ("canada",), ("australia",), ("europ",),
)


def fold(text: str) -> str:
    """Minúsculas y sin tildes: «Constitución» → «constitucion»."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def _matches(stems, folded: str) -> bool:
    return any(re.search(rf"\b{re.escape(stem)}", folded) for stem in stems)


def groups() -> tuple[tuple[str, ...], ...]:
    """Grupos de raíces: los conocidos y, después, cada país del corpus que no esté entre ellos."""
    extra = []
    for name in sorted({fold(entry.country).strip() for entry in directory.entries() if entry.country.strip()}):
        if not any(_matches(stems, name) for stems in _KNOWN) and (name,) not in extra:
            extra.append((name,))
    return _KNOWN + tuple(extra)


def named_in(text: str, available=None) -> list[str]:
    """Nombres (primera raíz de su grupo) de los países que el texto menciona, en el orden de la lista."""
    folded = fold(text)
    return [stems[0] for stems in (available or groups()) if _matches(stems, folded)]


def of(country: str, available=None) -> str | None:
    """Nombre del grupo al que pertenece el país de un documento («Argentina» → «argentin»)."""
    names = named_in(country, available) if country else []
    return names[0] if names else None
