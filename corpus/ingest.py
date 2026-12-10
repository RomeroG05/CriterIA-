"""Convierte un PDF en fragmentos con página, rectángulos para resaltar y embedding."""
import logging
import re
import subprocess
import unicodedata
from collections import Counter
from dataclasses import dataclass

import pymupdf
from django.conf import settings
from django.utils import timezone

from criteria import mongo

from . import retrieval, sections
from .embeddings import embed_texts
from .models import Chunk, Document

log = logging.getLogger(__name__)

FLAGS = pymupdf.TEXTFLAGS_WORDS | pymupdf.TEXT_DEHYPHENATE
MIN_PAGE_WORDS = 15
MIN_CHUNK_WORDS = 12
MARGIN = 0.09  # fracción superior e inferior donde viven encabezados y pies de página
_ACCENTS = {"´": "́", "`": "̀", "¨": "̈", "˜": "̃"}
_ACCENT_RE = re.compile(r"([´`¨˜])([a-zA-Zı])")  # acentos sueltos típicos de PDFs de LaTeX
_LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st", "\u2028": " ", "\u2029": " "})
_HYPHENS = ("-", "\u00ad", "\u2010")
_JUNK_TITLE = re.compile(r"microsoft word|\.docx?$|^documento\d*$|^untitled|^sin t[ií]tulo|_", re.I)


class IngestError(Exception):
    pass


@dataclass
class Word:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    line: tuple[int, int]


@dataclass
class Piece:
    page: int
    text: str
    bboxes: list[list[float]]


Rect = tuple[float, float, float, float]


@dataclass
class Table:
    rect: Rect
    header: list[str]
    rows: list[tuple[list[str], Rect]]  # celdas y rectángulo de cada fila


_LEADERS = re.compile(r"\.{5,}")  # puntos guía de un índice: no es una tabla de datos
MAX_HEADER_CHARS = 60  # un encabezado es corto; una fila de datos que sigue de la página anterior, no
MIN_TABLE_WORDS = 4


def _inside(word: Word, rect: Rect) -> bool:
    x, y = (word.x0 + word.x1) / 2, (word.y0 + word.y1) / 2
    return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]


def cell_text(words: list[Word], rect: Rect | None) -> str:
    """Texto de una celda armado con las palabras de la página que caen dentro, en su orden de lectura
    (el texto que PyMuPDF da por celda desordena la puntuación: «Prensa en\\n.\\ngeneral»)."""
    if rect is None:
        return ""
    return " ".join(w.text for w in join_hyphenated([w for w in words if _inside(w, rect)]) if w.text)


def row_text(header: list[str], cells: list[str]) -> str:
    """«Tipo de Medio: Radio; Marco Regulatorio: Ley 26.522»: cada celda con su columna, para que la fila se
    entienda sola cuando se recupera (leída de corrido, una tabla mezcla las columnas)."""
    cells = [cell.rstrip(" .;") for cell in cells]  # el punto final de una celda chocaría con «;» y con «. »
    if header:
        return "; ".join(f"{name}: {cell}" if name else cell for name, cell in zip(header, cells) if cell)
    return " | ".join(cell for cell in cells if cell)


def read_tables(page: pymupdf.Page, words: list[Word], previous: Table | None) -> list[Table]:
    """Tablas de datos de la página. Si una sigue de la página anterior sin repetir el encabezado (su primera fila
    son datos largos), hereda el encabezado de la anterior con el mismo número de columnas. Si no, el encabezado es
    la primera fila (con la primera celda vacía cuando esa columna rotula las filas). Una fila sin primera celda
    (o la primera fila incompleta de una continuación) sigue a la fila de arriba y se rotula con su nombre."""
    found = []
    for table in page.find_tables().tables:
        rows = [[cell_text(words, cell) for cell in row.cells] for row in table.rows]
        names = [cell_text(words, cell) for cell in table.header.cells] if table.header.external else []
        # las líneas dobles crean columnas fantasma, vacías en toda la tabla: se descartan
        filled = [j for j in range(table.col_count) if any(row[j] for row in rows) or (names and names[j])]
        rows, names = [[row[j] for j in filled] for row in rows], [names[j] for j in filled] if names else []
        boxes = [tuple(row.bbox) for row in table.rows]
        if len(filled) < 2 or len(rows) < 2 or any(_LEADERS.search(cell) for row in rows for cell in row):
            continue
        if names and all(names):  # un encabezado «externo» con huecos suele ser texto suelto sobre la tabla
            header = names
        elif all(rows[0]) and all(len(cell) <= MAX_HEADER_CHARS for cell in rows[0]):
            header, rows, boxes = rows[0], rows[1:], boxes[1:]
        elif previous and len(previous.header) == len(rows[0]):
            header = previous.header
        elif all(rows[0][1:]) and all(len(cell) <= MAX_HEADER_CHARS for cell in rows[0]):  # 1.ª columna de rótulos
            header, rows, boxes = rows[0], rows[1:], boxes[1:]
        else:
            header = []
        continues = bool(header) and header is getattr(previous, "header", None)
        label = previous.rows[-1][0][0].split(" (sigue)")[0] if continues and previous.rows else ""
        for i, cells in enumerate(rows):
            if label and (not cells[0] or (i == 0 and continues and not all(cells))):
                cells[0] = " ".join(filter(None, [label, "(sigue)", cells[0]]))
            elif cells[0]:
                label = cells[0]
        found.append(Table(tuple(table.bbox), header, list(zip(rows, boxes))))
        previous = found[-1] if header else previous
    return found


def table_pieces(page: int, tables: list[Table], width: float, height: float) -> list[Piece]:
    """Filas de las tablas agrupadas hasta CHUNK_WORDS palabras, cada una con el rectángulo que la resalta.
    Una fila más larga que eso se parte, y cada parte repite la primera celda para saber de qué fila es."""
    pieces = []
    size = settings.CHUNK_WORDS
    for table in tables:
        texts: list[str] = []
        boxes: list[list[float]] = []

        def flush():
            if texts and sum(len(t.split()) for t in texts) >= MIN_TABLE_WORDS:
                pieces.append(Piece(page, ". ".join(texts), list(boxes)))
            texts.clear()
            boxes.clear()

        for cells, (x0, y0, x1, y1) in table.rows:
            text = row_text(table.header, cells)
            if not text:
                continue
            box = [round(x0 / width, 4), round(y0 / height, 4), round(x1 / width, 4), round(y1 / height, 4)]
            if sum(len(t.split()) for t in texts) + len(text.split()) > size:
                flush()
            words = text.split()
            if len(words) <= size:
                texts.append(text)
                boxes.append(box)
                continue
            label = row_text(table.header[:1], cells[:1])
            step = size - settings.CHUNK_OVERLAP
            for start in range(0, len(words), step):
                part = " ".join(words[start:start + size])
                texts.append(part if start == 0 or not label else f"{label} (sigue): {part}")
                boxes.append(box)
                flush()
                if start + size >= len(words):
                    break
        flush()
    return pieces


def _in_reading_order(flow: list[Piece], rows: list[Piece]) -> list[Piece]:
    """Cada fragmento de tabla va antes del primer fragmento de texto que empieza más abajo en la página: así
    hereda el artículo o anexo en que está la tabla (sections.assign sigue el orden de los fragmentos)."""
    merged = list(flow)
    for piece in reversed(rows):
        top = piece.bboxes[0][1]
        merged.insert(next((i for i, p in enumerate(merged) if p in flow and p.bboxes and p.bboxes[0][1] > top), len(merged)), piece)
    return merged


def _outside(words: list[Word], tables: list[Table]) -> list[Word]:
    """Las palabras de las tablas salen del texto corrido: ya van fila a fila en table_pieces."""
    return [w for w in words if not any(_inside(w, table.rect) for table in tables)]


def fix_word(word: str) -> str:
    def compose(match):
        base = "i" if match[2] == "ı" else match[2]
        return base + _ACCENTS[match[1]]

    return unicodedata.normalize("NFC", _ACCENT_RE.sub(compose, word.translate(_LIGATURES)))


def join_hyphenated(words: list[Word]) -> list[Word]:
    """Une palabras cortadas al final de línea («AU-» + «TORIDAD»). La segunda queda vacía
    pero conserva su posición, para que el resaltado siga cubriendo ambas líneas."""
    for first, second in zip(words, words[1:]):
        text, nxt = first.text, second.text
        if len(text) > 2 and text[-1] in _HYPHENS and text[-2].isalpha() and nxt[:1].isalpha() and first.line != second.line:
            if nxt[0].islower() or (text[-2].isupper() and nxt[0].isupper()):
                first.text, second.text = text[:-1] + nxt, ""
    return words


def pick_title(metadata_title: str, first_page: str, filename: str) -> str:
    """El título de los metadatos del PDF suele ser basura («Microsoft Word - Documento2»).
    Solo se usa si parece real y coincide con el texto de la primera página."""
    words = re.findall(r"\w{4,}", metadata_title.lower())
    page = first_page.lower()
    if metadata_title and not _JUNK_TITLE.search(metadata_title) and words and sum(w in page for w in words) >= len(words) / 2:
        return metadata_title
    base = repair_filename(re.split(r"[\\/]", filename)[-1])  # la ruta puede venir con \ (Windows) o con /
    name = re.sub(r"^\d+[\s_-]+", "", base.removesuffix(".pdf"))
    name = re.sub(r"[_-]+", " ", name).strip()
    return name[:1].upper() + name[1:]


def repair_filename(name: str) -> str:
    """Nombres de archivo con tildes que salieron de un ZIP como «periodi╠üstico»: los bytes UTF-8 se leyeron como
    cp437. Se deshace esa lectura; un nombre correcto («periodístico») no supera la ida y vuelta y queda igual."""
    try:
        name = name.encode("cp437").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    return unicodedata.normalize("NFC", name)


def ocr_languages() -> str:
    """Idiomas de OCR instalados entre los que usa el proyecto (spa, por, eng)."""
    try:
        output = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    installed = set(output.split())
    return "+".join(code for code in ("spa", "por", "eng") if code in installed)


def _read_words(page: pymupdf.Page, languages: str) -> list[Word]:
    raw = page.get_text("words", flags=FLAGS)
    if len(raw) < MIN_PAGE_WORDS and languages and page.get_images():
        textpage = page.get_textpage_ocr(language=languages, dpi=200, full=True)
        recognized = page.get_text("words", textpage=textpage, flags=FLAGS)
        if len(recognized) > 2 * len(raw) + 10:  # solo si la página era realmente una imagen
            raw = recognized
    return [Word(w[0], w[1], w[2], w[3], fix_word(w[4]), (w[5], w[6])) for w in raw]


def _lines(words: list[Word]) -> dict[tuple[int, int], list[Word]]:
    grouped: dict[tuple[int, int], list[Word]] = {}
    for word in words:
        grouped.setdefault(word.line, []).append(word)
    return grouped


def _margin_key(line: list[Word]) -> str:
    return re.sub(r"[\d\W_]+", " ", " ".join(w.text for w in line)).strip().lower()


def strip_repeated_margins(pages: list[tuple[list[Word], float]]) -> list[list[Word]]:
    """Quita encabezados y pies que se repiten, además de los números de página."""

    def in_margin(line, height):
        return max(w.y1 for w in line) < MARGIN * height or min(w.y0 for w in line) > (1 - MARGIN) * height

    counts: Counter[str] = Counter()
    for words, height in pages:
        counts.update({_margin_key(l) for l in _lines(words).values() if in_margin(l, height)})
    limit = max(3, int(0.3 * len(pages)))
    repeated = {key for key, seen in counts.items() if seen >= limit} | {""}

    cleaned = []
    for words, height in pages:
        kept: list[Word] = []
        for line in _lines(words).values():
            if not (in_margin(line, height) and _margin_key(line) in repeated):
                kept.extend(line)
        cleaned.append(kept)
    return cleaned


def split_words(words: list[Word], size: int, overlap: int) -> list[list[Word]]:
    """Ventana deslizante que intenta cortar en un final de oración."""
    chunks, start, total = [], 0, len(words)
    while start < total:
        end = min(start + size, total)
        if end < total:
            for candidate in range(end, max(start + size - 40, start + 1), -1):
                if words[candidate - 1].text.endswith((".", "?", "!", ":", ";")):
                    end = candidate
                    break
        chunks.append(words[start:end])
        if end >= total:
            break
        start = max(end - overlap, start + 1)
    return chunks


def _bboxes(words: list[Word], width: float, height: float) -> list[list[float]]:
    boxes = []
    for line in _lines(words).values():
        boxes.append(
            [
                round(min(w.x0 for w in line) / width, 4),
                round(min(w.y0 for w in line) / height, 4),
                round(max(w.x1 for w in line) / width, 4),
                round(max(w.y1 for w in line) / height, 4),
            ]
        )
    return boxes


def extract_pieces(path: str) -> tuple[list[Piece], int, str, int]:
    """Devuelve (fragmentos, páginas, título propuesto, páginas sin texto)."""
    languages = ocr_languages()
    pieces: list[Piece] = []
    with pymupdf.open(path) as pdf:
        sizes = [(page.rect.width, page.rect.height) for page in pdf]
        pages = [(_read_words(page, languages), page.rect.height) for page in pdf]
        tables: list[list[Table]] = []
        previous = None
        for page, (words, _) in zip(pdf, pages):
            tables.append(read_tables(page, words, previous))
            previous = next((t for t in reversed(tables[-1]) if t.header), None)  # una tabla sigue solo en la página siguiente
        cleaned = [join_hyphenated(_outside(words, tables[i])) for i, words in enumerate(strip_repeated_margins(pages))]
        first_page = " ".join(w.text for w in pages[0][0]) if pages else ""
        blank = sum(len(words) < MIN_PAGE_WORDS and not tables[i] for i, words in enumerate(cleaned))
        for number, words in enumerate(cleaned, start=1):
            width, height = sizes[number - 1]
            flow = [Piece(number, " ".join(w.text for w in part if w.text), _bboxes(part, width, height))
                    for part in split_words(words, settings.CHUNK_WORDS, settings.CHUNK_OVERLAP) if len(part) >= MIN_CHUNK_WORDS]
            pieces += _in_reading_order(flow, table_pieces(number, tables[number - 1], width, height))
        title = pick_title((pdf.metadata or {}).get("title", "").strip(), first_page, path)
        return pieces, pdf.page_count, title, blank


def index_document(document: Document) -> int:
    """Indexa el documento y devuelve el número de fragmentos.

    Sin transacciones (MongoDB standalone no las tiene): primero se insertan los fragmentos nuevos y después se
    borran los anteriores, así nunca queda el documento sin fragmentos. La búsqueda no ve el cambio hasta que sube
    la versión del corpus, al final."""
    Document.objects.filter(pk=document.pk).update(status=Document.Status.PROCESSING, error="")
    try:
        pieces, pages, auto_title, blank = extract_pieces(document.file.path)
        if not pieces:
            raise IngestError(
                "No se pudo extraer texto. Si es un PDF escaneado instala OCR en español y portugués: "
                "sudo dnf install tesseract-langpack-spa tesseract-langpack-por"
            )
        if blank:
            log.warning("%s: %d de %d páginas sin texto legible.", document.file.name, blank, pages)
        title = document.title or auto_title
        vectors = embed_texts([f"{title}\n{piece.text}" for piece in pieces])
        labels = sections.assign([piece.text for piece in pieces])
        previous = list(document.chunks.values_list("id", flat=True))
        Chunk.objects.bulk_create(
            [
                Chunk(
                    document=document,
                    page=piece.page,
                    order=order,
                    text=piece.text,
                    section=labels[order],
                    bboxes=piece.bboxes,
                    embedding=vectors[order].tobytes(),
                )
                for order, piece in enumerate(pieces)
            ],
            batch_size=200,
        )
        Chunk.objects.filter(id__in=previous).delete()
        Document.objects.filter(pk=document.pk).update(
            title=title, pages=pages, status=Document.Status.READY, error="", indexed_at=timezone.now()
        )
        mongo.bump_corpus_version()
        retrieval.invalidate()  # este proceso ve el cambio en la siguiente búsqueda, sin esperar al intervalo
    except Exception as exc:
        Document.objects.filter(pk=document.pk).update(status=Document.Status.ERROR, error=str(exc)[:1000])
        raise
    document.refresh_from_db()
    return len(pieces)
