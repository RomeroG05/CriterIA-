"""Resumen de latencias por etapa a partir de la colección pipeline_metrics."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from chat.models import Message, PipelineMetric

STAGES = ("classify_ms", "classify_wait_ms", "embedding_ms", "search_ms", "history_ms", "translate_ms",
          "first_token_ms", "total_ms")


def _percentile(values: list[int], fraction: float) -> int:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))]


class Command(BaseCommand):
    help = "Muestra la mediana y el p90 de cada etapa del pipeline (pipeline_metrics) en las últimas horas."

    def add_arguments(self, parser):
        parser.add_argument("--horas", type=float, default=24, help="Ventana de tiempo (por defecto 24 h).")
        parser.add_argument("--estado", default="", help="Solo un estado: answer, no_evidence, social…")

    def handle(self, *args, horas, estado, **options):
        rows = PipelineMetric.objects.filter(created_at__gte=timezone.now() - timedelta(hours=horas))
        if estado:
            rows = rows.filter(status=estado)
        metrics = list(rows.values_list("timings", flat=True))
        if not metrics:
            self.stdout.write("Sin consultas registradas en esa ventana.")
            return
        self.stdout.write(f"{len(metrics)} consultas en las últimas {horas:g} h\n")
        self.stdout.write(f"{'etapa':<18}{'n':>6}{'mediana':>10}{'p90':>10}")
        for stage in STAGES:
            values = [m[stage] for m in metrics if isinstance(m.get(stage), int)]
            if values:
                self.stdout.write(f"{stage:<18}{len(values):>6}{_percentile(values, 0.5):>10}{_percentile(values, 0.9):>10}")
        classifier = {}
        for m in metrics:
            classifier[m.get("classifier", "none")] = classifier.get(m.get("classifier", "none"), 0) + 1
        cached = sum(1 for m in metrics if m.get("embedding_computed") == 0 and "embedding_ms" in m)
        self.stdout.write(f"\nclasificador: {classifier}")
        self.stdout.write(f"embedding desde caché: {cached} de {sum(1 for m in metrics if 'embedding_ms' in m)}")
        # Valoraciones: las de usuarios registrados están en su mensaje; las de invitados, en la métrica anónima.
        votes = list(rows.exclude(feedback=None).values_list("feedback", flat=True))
        answered = rows.exclude(message=None).values_list("message_id", flat=True)
        votes += list(Message.objects.filter(pk__in=list(answered), feedback__in=(1, -1)).values_list("feedback", flat=True))
        useful, not_useful = votes.count(1), votes.count(-1)
        self.stdout.write(f"valoraciones: {useful} útiles, {not_useful} no útiles"
                          + (f" ({useful * 100 // (useful + not_useful)} % útiles)" if useful + not_useful else ""))
