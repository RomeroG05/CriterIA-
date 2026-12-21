import csv
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand

from corpus.ingest import index_document, repair_filename
from corpus.models import Document, file_sha256

FIELDS = ("title", "kind", "country", "media", "authors", "year", "publisher", "url", "doi")
# Campos que el CSV puede vaciar: si la columna existe, su valor manda aunque esté en blanco (quitar un nombre).
CLEARABLE = ("aliases",)


class Command(BaseCommand):
    help = "Indexa los PDF de una carpeta (por defecto corpus_pdfs/). Lee metadata.csv si existe."

    def add_arguments(self, parser):
        parser.add_argument("folder", nargs="?", default=str(settings.CORPUS_DIR))
        parser.add_argument("--reindex", action="store_true", help="Reprocesa también los PDF ya indexados.")

    def _metadata(self, folder: Path) -> dict[str, dict]:
        path = folder / "metadata.csv"
        if not path.exists():
            return {}
        with path.open(encoding="utf-8-sig", newline="") as handle:
            return {repair_filename(row["filename"].strip()): row for row in csv.DictReader(handle)}

    def handle(self, *args, folder, reindex, **options):
        folder = Path(folder)
        metadata = self._metadata(folder)
        pdfs = sorted(p for p in folder.iterdir() if p.suffix.lower() == ".pdf")
        if not pdfs:
            self.stdout.write(self.style.WARNING(f"No hay PDF en {folder}"))
            return
        failed = 0
        first_copy: dict[str, str] = {}  # huella → primer archivo con ese contenido en esta carpeta
        for path in pdfs:
            with path.open("rb") as handle:
                digest = file_sha256(handle)
                if digest in first_copy:
                    # Mismo contenido con otro nombre: es el mismo documento, no se cuenta ni se indexa dos veces.
                    self.stdout.write(self.style.WARNING(f"= {path.name}: copia idéntica de «{first_copy[digest]}», se omite"))
                    continue
                first_copy[digest] = path.name
                document = Document.objects.filter(sha256=digest).first()
                if document is None:
                    document = Document(sha256=digest)
                    document.file.save(repair_filename(path.name), File(handle), save=False)
                    new = True
                else:
                    new = False
                    storage = document.file.storage
                    if not document.file or not storage.exists(document.file.name):
                        # La base de datos conoce el documento pero falta su copia en MEDIA_ROOT (otra máquina,
                        # media/ borrado): se repone con el mismo nombre para que el visor pueda mostrar sus páginas.
                        name = document.file.name or f"corpus/{repair_filename(path.name)}"
                        document.file.name = storage.save(name, File(handle))
                        self.stdout.write(self.style.SUCCESS(f"↺ {path.name}: archivo restaurado en {document.file.name}"))
            row = metadata.get(repair_filename(path.name), {})
            for field in FIELDS:
                value = (row.get(field) or "").strip()
                if value:
                    setattr(document, field, int(value) if field == "year" else value)
            for field in CLEARABLE:
                if field in row:
                    setattr(document, field, "|".join(a.strip() for a in (row[field] or "").split("|") if a.strip()))
            document.save()
            if not new and not reindex and document.status == Document.Status.READY:
                self.stdout.write(f"= {path.name}: ya indexado (metadatos actualizados)")
                continue
            try:
                total = index_document(document)
                self.stdout.write(self.style.SUCCESS(f"+ {path.name}: {document.pages} páginas, {total} fragmentos"))
            except Exception as exc:
                failed += 1
                self.stdout.write(self.style.ERROR(f"x {path.name}: {exc}"))
        copies = len(pdfs) - len(first_copy)
        self.stdout.write(f"{len(pdfs)} PDF: {len(first_copy)} documentos distintos"
                          + (f", {copies} {'copia idéntica omitida' if copies == 1 else 'copias idénticas omitidas'}." if copies else "."))
        if failed:
            self.stdout.write(self.style.ERROR(f"{failed} documento(s) con error."))
