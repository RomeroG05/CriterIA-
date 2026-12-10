"""Descarga los PDF del corpus desde sus enlaces oficiales (columna url de metadata.csv) y los verifica.

Los PDF no están en el repositorio (derechos de autor y tamaño). Con este comando otro equipo arma la misma carpeta
corpus_pdfs/ sin pedirle los archivos a nadie: descarga los que se publican como PDF, comprueba que sean idénticos a
los que indexó el equipo (checksums.sha256) y lista los que hay que guardar a mano porque su fuente es una página web.

Las normas y políticas cuya fuente oficial es una página web se guardaron como PDF desde el navegador, y cada
navegador pagina distinto (cambiarían las páginas citadas). Esas copias exactas están publicadas como archivos de una
release del repositorio: la columna `mirror` de metadata.csv da su enlace y se descargan de ahí, con la misma huella.
"""
import csv
import hashlib
import urllib.request
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from corpus.ingest import repair_filename

CHECKSUMS = "checksums.sha256"
TIMEOUT = 60
USER_AGENT = "Mozilla/5.0 (compatible; CriterIA-corpus/1.0)"  # algunos sitios oficiales rechazan clientes sin agente


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_checksums(folder: Path) -> dict[str, str]:
    """Huella de cada PDF tal como lo indexó el equipo: «<sha256>  <archivo>» por línea (formato de sha256sum)."""
    path = folder / CHECKSUMS
    if not path.exists():
        return {}
    pairs = (line.split("  ", 1) for line in path.read_text(encoding="utf-8").splitlines() if "  " in line)
    return {repair_filename(name.strip()): digest.strip() for digest, name in pairs}


def local_copy(folder: Path, filename: str) -> Path | None:
    """El PDF ya presente, aunque su nombre haya llegado deformado de un ZIP («periodi╠üstico»)."""
    for path in folder.glob("*.pdf"):
        if repair_filename(path.name) == filename:
            return path
    return None


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return response.read()


class Command(BaseCommand):
    help = "Descarga los PDF del corpus desde los enlaces de metadata.csv y los compara con checksums.sha256."

    def add_arguments(self, parser):
        parser.add_argument("folder", nargs="?", default=str(settings.CORPUS_DIR))
        parser.add_argument("--solo-verificar", action="store_true", help="No descarga: solo compara los PDF presentes.")
        parser.add_argument("--generar-huellas", action="store_true",
                            help="Escribe checksums.sha256 con los PDF presentes (lo usa el equipo tras indexar).")

    def handle(self, *args, folder, solo_verificar, generar_huellas, **options):
        folder = Path(folder)
        with (folder / "metadata.csv").open(encoding="utf-8-sig", newline="") as handle:
            rows = [row for row in csv.DictReader(handle) if row.get("filename", "").strip()]
        if generar_huellas:
            self._write_checksums(folder, rows)
            return
        expected = read_checksums(folder)
        manual, failed = [], 0
        for row in rows:
            filename, url = repair_filename(row["filename"].strip()), (row.get("url") or "").strip()
            present = local_copy(folder, filename)
            if present is not None:
                failed += not self._verify(filename, present.read_bytes(), expected)
                continue
            # Primero la copia publicada por el equipo (idéntica a la indexada), después la fuente oficial.
            sources = [source for source in ((row.get("mirror") or "").strip(), url) if source]
            if solo_verificar or not sources:
                manual.append((filename, url))
                continue
            data = self._download(filename, sources)
            if data is None:
                manual.append((filename, url))
                failed += 1
                continue
            if not data:  # ninguna fuente es un PDF: la oficial es una página web
                manual.append((filename, url))
                continue
            (folder / filename).write_bytes(data)
            failed += not self._verify(filename, data, expected)
        for filename, url in manual:
            how = f"abre {url} y guárdala con «Imprimir → Guardar como PDF»" if url else "pídelo al equipo (no tiene enlace público)"
            self.stdout.write(self.style.WARNING(f"… {filename}: {how}"))
        if manual:
            self.stdout.write("Guarda cada uno con el nombre exacto indicado en corpus_pdfs/ y vuelve a ejecutar --solo-verificar.")
        if not manual and not failed:
            self.stdout.write(self.style.SUCCESS(f"Corpus completo: {len(rows)} documentos. Ahora: python manage.py ingest_pdfs"))

    def _download(self, filename: str, sources: list[str]) -> bytes | None:
        """El primer PDF que se pueda bajar de `sources`; b"" si todas responden con otra cosa (una página web) y None
        si ninguna se pudo descargar."""
        errors, reachable = [], False
        for source in sources:
            try:
                data = fetch(source)
            except OSError as exc:  # URLError, HTTPError y tiempos de espera son OSError
                errors.append(f"{source}: {exc}")
                continue
            reachable = True
            if data.startswith(b"%PDF"):
                self.stdout.write(f"↓ {filename}: descargado de {source} ({len(data) // 1024} KB)")
                return data
        if reachable:
            return b""
        self.stdout.write(self.style.ERROR(f"✗ {filename}: no se pudo descargar ({'; '.join(errors)})"))
        return None

    def _verify(self, filename: str, data: bytes, expected: dict[str, str]) -> bool:
        digest = expected.get(filename)
        if digest is None:
            self.stdout.write(f"? {filename}: sin huella de referencia")
            return True
        if sha256(data) == digest:
            self.stdout.write(self.style.SUCCESS(f"✓ {filename}: idéntico al indexado por el equipo"))
            return True
        self.stdout.write(self.style.WARNING(
            f"≠ {filename}: difiere de la copia del equipo (la fuente pudo actualizarse; páginas y citas pueden variar)"))
        return False

    def _write_checksums(self, folder: Path, rows: list[dict]) -> None:
        lines = []
        for row in rows:
            filename = repair_filename(row["filename"].strip())
            present = local_copy(folder, filename)
            if present is not None:
                lines.append(f"{sha256(present.read_bytes())}  {filename}")
        (folder / CHECKSUMS).write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"{len(lines)} huellas en {folder / CHECKSUMS}"))
