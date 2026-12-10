"""Resumen del corpus para la interfaz: cuántos documentos hay, cuándo se actualizó y por qué categorías explorarlo."""
from .models import Document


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
