import uuid

from django.conf import settings
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver


class Mode(models.TextChoices):
    CONCEPTS = "A", "Consultar conceptos"
    CASES = "B", "Explorar casos"
    DILEMMAS = "C", "Analizar dilemas éticos"


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations")
    title = models.CharField(max_length=120)
    mode = models.CharField(max_length=1, choices=Mode.choices, default=Mode.CONCEPTS)
    language = models.CharField(max_length=2, default="es")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "conversations"
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["user", "-updated_at"], name="conversation_user_updated")]

    def __str__(self):
        return self.title


class Message(models.Model):
    class Role(models.TextChoices):
        USER = "user"
        ASSISTANT = "assistant"

    class Status(models.TextChoices):
        ANSWER = "answer"
        GREETING = "greeting"
        FAREWELL = "farewell"
        ABOUT = "about"
        AMBIGUOUS = "ambiguous"
        OUT_OF_DOMAIN = "out_of_domain"
        NO_EVIDENCE = "no_evidence"
        STOPPED = "stopped"
        SOCIAL = "social"  # charla: saludos informales, agradecimientos, bromas y chistes (sin fuentes)

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=Role.choices)
    content = models.TextField()
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.ANSWER)
    mode = models.CharField(max_length=1, choices=Mode.choices, default=Mode.CONCEPTS)
    language = models.CharField(max_length=2, default="es")
    model_name = models.CharField(max_length=80, blank=True)
    latency_ms = models.PositiveIntegerField(null=True, blank=True)  # total, igual a timings["total_ms"]
    # Desglose por etapa en ms (chat/metrics.py): classify_ms, embedding_ms, search_ms, first_token_ms, total_ms…
    timings = models.JSONField(default=dict, blank=True)
    feedback = models.SmallIntegerField(default=0)  # -1, 0 o 1
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "messages"
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["conversation", "created_at"], name="message_conversation_created")]


class Citation(models.Model):
    """Copia lo esencial de la fuente para que el historial sobreviva si cambia el corpus."""

    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="citations")
    chunk = models.ForeignKey("corpus.Chunk", null=True, on_delete=models.SET_NULL)
    number = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=400)
    page = models.PositiveIntegerField()
    section = models.CharField(max_length=60, blank=True)  # artículo de la norma: «Art. 14»
    similarity = models.FloatField()
    quote = models.TextField()

    class Meta:
        db_table = "citations"
        ordering = ["number"]
        indexes = [models.Index(fields=["message", "number"], name="citation_message_number")]


class GeneratedAsset(models.Model):
    class Kind(models.TextChoices):
        IMAGE = "image"  # infografía
        AUDIO = "audio"
        CONCEPT_MAP = "concept_map"
        ISHIKAWA = "ishikawa"
        COMPARISON = "comparison"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="assets")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    file = models.FileField(upload_to="generated/")
    model_name = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "generated_assets"
        constraints = [models.UniqueConstraint(fields=["message", "kind"], name="one_asset_per_kind")]


class PipelineMetric(models.Model):
    """Una fila por consulta al chat, también de invitados: solo tiempos y metadatos, nunca el texto."""

    message = models.ForeignKey(Message, null=True, blank=True, on_delete=models.SET_NULL, related_name="metrics")
    authenticated = models.BooleanField(default=False)
    status = models.CharField(max_length=15)
    mode = models.CharField(max_length=1, choices=Mode.choices)
    language = models.CharField(max_length=2)
    model_name = models.CharField(max_length=80, blank=True)
    timings = models.JSONField(default=dict)
    total_ms = models.PositiveIntegerField()
    hits = models.PositiveSmallIntegerField(default=0)
    best_similarity = models.FloatField(null=True, blank=True)
    # Valoración del invitado (1 útil, -1 no útil). La de un usuario registrado va en su Message.
    feedback = models.SmallIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pipeline_metrics"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["-created_at"], name="metric_created"),
            models.Index(fields=["status", "-created_at"], name="metric_status_created"),
            models.Index(fields=["mode", "language", "-created_at"], name="metric_mode_language_created"),
        ]


@receiver(post_delete, sender=GeneratedAsset)
def _remove_asset_file(sender, instance, **kwargs):
    if instance.file:
        instance.file.delete(save=False)
