from django.core.management.base import BaseCommand

from chat import warmup


class Command(BaseCommand):
    help = "Carga en memoria los modelos de Ollama (chat y embeddings) y el índice de búsqueda, y muestra cuánto tardó."

    def handle(self, *args, **options):
        for step, value in warmup.warm_up().items():
            self.stdout.write(f"{step}: {value}" + (" ms" if isinstance(value, int) else ""))
