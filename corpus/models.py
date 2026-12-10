import hashlib

from django.db import models
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from criteria import mongo


def file_sha256(fileobj) -> str:
    digest = hashlib.sha256()
    fileobj.seek(0)
    for block in iter(lambda: fileobj.read(1 << 20), b""):
        digest.update(block)
    fileobj.seek(0)
    return digest.hexdigest()


class Document(models.Model):
    class Kind(models.TextChoices):
        CONSTITUTION = "constitucion", "Constitución"
        LAW = "ley", "Ley"
        REGULATION = "norma", "Norma administrativa"  # disposiciones y resoluciones de organismos del Estado
        POLICY = "politica", "Política editorial"  # reglas que un medio se da a sí mismo
        GUIDE = "guia", "Guía"
        REPORT = "informe", "Informe"
        COMPILATION = "compilacion", "Compilación normativa"
        OTHER = "otro", "Otro"

    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        PROCESSING = "processing", "Procesando"
        READY = "ready", "Listo"
        ERROR = "error", "Error"

    title = models.CharField("título", max_length=400, blank=True, help_text="Vacío: se toma del PDF.")
    authors = models.CharField("autores", max_length=600, blank=True, help_text="Apellido, N.; Apellido, M.")
    year = models.PositiveSmallIntegerField("año", null=True, blank=True)
    publisher = models.CharField("organismo o institución", max_length=300, blank=True)
    country = models.CharField("país", max_length=80, blank=True)
    kind = models.CharField("tipo de documento", max_length=20, choices=Kind.choices, blank=True)
    media = models.CharField("tipo de medio", max_length=60, blank=True,
                             help_text="Medio al que se refiere: Prensa, Radio y televisión, Medios digitales…")
    aliases = models.TextField(
        "otros nombres", blank=True,
        help_text="Cómo se nombra el documento en una pregunta, separados por «|»: «ley de medios|ley de servicios de "
                  "comunicación audiovisual». Deben nombrar el documento, no su tema.")
    url = models.URLField("URL", max_length=500, blank=True)
    doi = models.CharField("DOI", max_length=200, blank=True)
    file = models.FileField("PDF", upload_to="corpus/")
    sha256 = models.CharField(max_length=64, unique=True, editable=False)
    pages = models.PositiveIntegerField("páginas", default=0, editable=False)
    status = models.CharField("estado", max_length=12, choices=Status.choices, default=Status.PENDING, editable=False)
    error = models.TextField(blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    indexed_at = models.DateTimeField("indexado", null=True, blank=True, editable=False)

    class Meta:
        db_table = "documents"
        ordering = ["title"]
        verbose_name = "documento"
        indexes = [
            models.Index(fields=["status", "title"], name="document_status_title"),
            models.Index(fields=["year"], name="document_year"),
            models.Index(fields=["authors"], name="document_authors"),
        ]

    def __str__(self):
        return self.title or self.file.name


class Chunk(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    page = models.PositiveIntegerField()  # numeración desde 1
    order = models.PositiveIntegerField()
    text = models.TextField()
    section = models.CharField(max_length=60, blank=True)  # «Art. 14», «Arts. 3–5»; vacío si el texto no tiene articulado
    bboxes = models.JSONField(default=list)  # rectángulos normalizados (0-1) para resaltar el pasaje
    embedding = models.BinaryField()

    class Meta:
        db_table = "chunks"
        ordering = ["document_id", "order"]
        indexes = [models.Index(fields=["document", "order"], name="chunk_document_order")]

    def __str__(self):
        return f"{self.document_id}:p{self.page}#{self.order}"


@receiver(post_delete, sender=Document)
def _remove_pdf(sender, instance, **kwargs):
    if instance.file:
        instance.file.delete(save=False)
    mongo.bump_corpus_version()  # sus fragmentos ya no existen: el índice de búsqueda debe rehacerse
    from . import directory, retrieval

    retrieval.invalidate()
    directory.invalidate()


@receiver(post_save, sender=Document)
def _metadata_changed(sender, instance, **kwargs):
    """Título, país u otros nombres nuevos (ingest_pdfs, el admin): los procesos que reconocen documentos en las
    preguntas rehacen su ficha (corpus/directory.py) al ver la nueva versión del corpus."""
    mongo.bump_corpus_version()
    from . import directory

    directory.invalidate()
