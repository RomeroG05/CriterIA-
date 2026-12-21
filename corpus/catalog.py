"""Resumen del corpus para la interfaz: cuántos documentos hay, cuándo se actualizó y por qué categorías explorarlo."""
from .models import Document

KIND_CODE = {label: value for value, label in Document.Kind.choices}  # «Ley» → «ley»: el color de cada tipo en la interfaz


def source_meta(document_id: str, kind_label: str, country: str, publisher: str) -> dict:
    """Lo que la interfaz muestra para situar una fuente: su documento, tipo (texto y código), país y organismo."""
    return {"document": document_id, "kind": kind_label, "kind_code": KIND_CODE.get(kind_label, ""), "country": country,
            "publisher": publisher}


def sources_by_title() -> dict[str, dict]:
    """Metadatos de cada documento por título: las citas guardadas copian el título, no el tipo ni el país."""
    documents = Document.objects.only("id", "title", "kind", "country", "publisher")
    return {d.title: source_meta(str(d.id), d.get_kind_display() if d.kind else "", d.country, d.publisher) for d in documents}


def summary() -> dict:
    """Documentos listos, fecha de la última indexación (ISO) y valores de país, tipo de documento y tipo de medio."""
    documents = list(Document.objects.filter(status=Document.Status.READY).only("country", "kind", "media", "indexed_at", "created_at"))
    updated = max((d.indexed_at or d.created_at for d in documents), default=None)
    kinds = {d.kind for d in documents}
    return {
        "documents": len(documents),
        "updated": updated.date().isoformat() if updated else "",
        "categories": {
            "countries": sorted({d.country for d in documents if d.country}),
            "kinds": [label for value, label in Document.Kind.choices if value in kinds],
            "media": sorted({d.media for d in documents if d.media}),
        },
    }
