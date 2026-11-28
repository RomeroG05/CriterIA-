"""Detección automática de idioma limitada a español, inglés y portugués."""
import re
import unicodedata

from lingua import Language, LanguageDetectorBuilder

_CODES = {Language.SPANISH: "es", Language.ENGLISH: "en", Language.PORTUGUESE: "pt"}
_detector = LanguageDetectorBuilder.from_languages(*_CODES).with_minimum_relative_distance(0.05).build()
LANGUAGE_LABEL = {"es": "Español", "en": "English", "pt": "Português"}

# En frases cortas el detector confunde español y portugués; estas marcas solo existen en uno de ellos.
# «nh» y «lh» no cuentan al inicio de palabra («inhumano», «anhelo», «alhaja» son españolas).
_PT_MARKS = re.compile(r"ção\b|ções\b|ão\b|ões\b|[ãõêô]|(?<!\b[aei])nh|(?<!\ba)lh|\b(é|não|você|vocês|um|uma|em|ao|aos|à|às|com|isso|isto|também|pelo|pela)\b", re.I)
_ES_MARKS = re.compile(r"[¿¡ñ]|ción\b|ciones\b|\b(el|la|las|lo|los|del|una|es|y|eso|esto|con|qué|cómo|cuál|cuáles|también|usted|pero|hay|muy)\b", re.I)


# Jerga, abreviaturas y muletillas exclusivas de cada idioma: en mensajes cortos e informales («sup bro»,
# «top, curti», «no cacho») el detector estadístico no tiene de dónde agarrarse y estas palabras sí deciden.
# Se comparan sin tildes. No incluyen palabras que existen en otro idioma («yo», «cara», «vale», «tío», «mano», «pq»).
_INFORMAL = {
    "es": re.compile(
        r"\b(que onda|q onda|bacan\w*|chever\w*|cacho|cachai|pana|neta|wey|guey|porfa|porfis|xfa|x fa|crack|chido|chida|chamba"
        r"|dale|che|boludo|pibe|jaja\w*|jeje\w*|jiji\w*|q es|q tal|ke|xq|nomas|osea|o sea|guay|mola"
        r"|bkn|wena|wenas|mijo|parcero|parce|chimba|vaina|pucha|chuta)\b"),
    "en": re.compile(
        r"\b(wanna|gonna|gotta|lol|lmao|lowkey|highkey|ngl|tbh|sup|dude|gimme|kinda|sorta|thx|ty|dope|u|ur|ya know|yall"
        r"|y'?all|ain'?t|innit|haha\w*|hehe\w*|omg|btw|idk|imo|fr|no worries|hit me up|what'?s up|wassup)\b"),
    "pt": re.compile(
        r"\b(beleza|blz|valeu|vlw|tá ligado|ta ligado|bora|kkk\w*|curti\w*|massa|saquei|fala serio|pfv|vc|vcs|tmj|tô|to perdido"
        r"|tipo assim|mano do ceu|nossa|eita|oxe|uai|bah|que legal|legalzao|show de bola|e ai|eai|sussa|de boa|top demais)\b"),
}


def _fold(text: str) -> str:
    """Minúsculas sin tildes, salvo «tá» y «tô», que distinguen el portugués."""
    keep = {"á": "\x01", "ô": "\x02"}
    marked = "".join(keep.get(c, c) for c in text.lower())
    plain = "".join(c for c in unicodedata.normalize("NFKD", marked) if not unicodedata.combining(c))
    return plain.replace("\x01", "á").replace("\x02", "ô")


def informal(text: str) -> str | None:
    """Idioma que delatan la jerga o las abreviaturas del mensaje, si solo un idioma las tiene."""
    folded = _fold(text)
    counts = {code: len(pattern.findall(folded)) for code, pattern in _INFORMAL.items()}
    best = max(counts, key=counts.get)
    ranked = sorted(counts.values(), reverse=True)
    return best if ranked[0] > ranked[1] else None


def _settle_spanish_portuguese(text: str, guess: str) -> str:
    portuguese, spanish = len(_PT_MARKS.findall(text)), len(_ES_MARKS.findall(text))
    if guess == "es" and portuguese > spanish:
        return "pt"
    if guess == "pt" and spanish > portuguese:
        return "es"
    return guess


def dominant(text: str) -> str:
    """Idioma con mayor confianza, aunque la diferencia sea pequeña (útil en textos mezclados)."""
    return _CODES[_detector.compute_language_confidence_values(text)[0].language]


def detect(text: str, fallback: str = "es") -> str:
    """Devuelve el idioma; en textos muy cortos o dudosos mantiene el de la conversación.

    En mensajes informales cortos (hasta seis palabras) mandan la jerga y las abreviaturas propias de un idioma;
    en los largos, el detector estadístico, que ya tiene contexto suficiente.
    """
    words = len(text.split())
    slang = informal(text) if words <= 6 else None
    if slang:
        return slang
    if words < 2 and len(text) < 12:
        return fallback
    guess = _CODES.get(_detector.detect_language_of(text), fallback)
    if guess == "en" and words <= 6:
        # «ok y eso pq»: en frases cortas el detector se deja llevar por un «ok»; las marcas exclusivas deciden.
        portuguese, spanish = len(_PT_MARKS.findall(text)), len(_ES_MARKS.findall(text))
        if portuguese != spanish:
            return "pt" if portuguese > spanish else "es"
    return _settle_spanish_portuguese(text, guess) if guess in ("es", "pt") else guess
