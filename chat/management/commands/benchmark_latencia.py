"""Latencia por etapa del pipeline con el modelo real (criterio 7.2: media ≤ 5 s y ninguna respuesta > 15 s).

    python manage.py benchmark_latencia                 # 5 consultas representativas, 2 rondas
    python manage.py benchmark_latencia --rondas 3 --json resultado.json

Cada consulta pasa por pipeline.run igual que en la web y se desglosa en: clasificación (reescritura), embedding,
búsqueda, historial, prefill (leer el prompt), decode (escribir la respuesta), pasada de citas y traducción.
"""
import json
import re
import statistics
import time

from django.core.management.base import BaseCommand

from chat import pipeline
from chat.pipeline import Turn

CASES = (
    ("conceptual", "A", (), "¿Qué es la supervisión humana en el uso de IA según la guía de ADEPA?"),
    ("caso", "B", (), "¿Qué casos de uso de IA en redacciones argentinas describe el informe de ADEPA?"),
    ("dilema", "C", (), "¿Debe un medio avisar siempre que un texto fue escrito con IA aunque lo haya revisado un editor?"),
    ("seguimiento", "A", ("¿Qué dice la Ley 25.326 sobre el consentimiento?",), "¿y en qué casos no hace falta?"),
    ("fuera", "A", (), "Dame una receta de paella valenciana"),
)
STAGES = (("clasif", "classify_ms"), ("embed", "embedding_ms"), ("búsq", "search_ms"), ("hist", "history_ms"),
          ("prefill", "prefill_ms"), ("decode", "decode_ms"), ("citas", "cite_ms"), ("trad", "translate_ms"))
LIMIT_MEAN, LIMIT_MAX = 5.0, 15.0


def citations_intact(final: dict) -> bool | None:
    """Toda marca [n] apunta a una cita entregada y cada cita trae documento, página y fragmento."""
    if final.get("status") != "answer":
        return None
    numbers = {int(n) for n in re.findall(r"\[(\d+)\]", final.get("content", ""))}
    cited = {c["number"]: c for c in final.get("citations", [])}
    return bool(numbers) and numbers <= set(cited) and all(
        c.get("title") and c.get("page") and c.get("chunk_id") for c in cited.values())


def run_case(mode: str, history: list[Turn], question: str) -> tuple[dict, dict]:
    timings: dict = {}
    started, first = time.perf_counter(), None
    final = {}
    for event in pipeline.run(question, mode, history, "es", timings=timings):
        if event["type"] == "token" and first is None:
            first = time.perf_counter() - started
        if event["type"] in {"final", "error"}:
            final = event
    total = time.perf_counter() - started
    timings.update(timings.pop("llm", None) or {})
    timings["ttft_s"] = round(first if first is not None else total, 2)
    timings["total_s"] = round(total, 2)
    return final, timings


class Command(BaseCommand):
    help = "Mide TTFT, tiempo total y cada etapa del pipeline en 5 consultas representativas."

    def add_arguments(self, parser):
        parser.add_argument("--rondas", type=int, default=2, help="Repeticiones de cada consulta (por defecto 2).")
        parser.add_argument("--json", dest="output", help="Guarda cada medición en este archivo.")

    def handle(self, *args, rondas: int, output: str | None, **options):
        rows = []
        for round_number in range(1, rondas + 1):
            for name, mode, previous, question in CASES:
                history: list[Turn] = []
                for earlier in previous:  # el turno anterior del seguimiento no se mide
                    final, _ = run_case(mode, [], earlier)
                    history += [Turn("user", earlier), Turn("assistant", final.get("content", ""),
                                                            final.get("citations", []))]
                final, timings = run_case(mode, history, question)
                row = {"ronda": round_number, "consulta": name, "status": final.get("status", "error"),
                       "citas": citations_intact(final), **timings}
                rows.append(row)
                self._print_row(row)
        self._summary(rows)
        if output:
            with open(output, "w", encoding="utf-8") as handle:
                json.dump(rows, handle, ensure_ascii=False, indent=2, default=str)

    def _print_row(self, row: dict) -> None:
        stages = " ".join(f"{label} {row[key]:>5}" for label, key in STAGES if isinstance(row.get(key), int))
        tokens = (f" | {row.get('prompt_tokens', 0)}→{row.get('output_tokens', 0)} tok {row.get('tokens_per_s', 0)} tok/s"
                  if row.get("output_tokens") else "")
        cites = {True: "citas OK", False: "CITAS ROTAS", None: "-"}[row["citas"]]
        self.stdout.write(f"{row['consulta']:<12} {row['status']:<12} TTFT {row['ttft_s']:>5.2f} s  total "
                          f"{row['total_s']:>5.2f} s  {cites:<11} | {stages}{tokens}")

    def _summary(self, rows: list[dict]) -> None:
        totals = [r["total_s"] for r in rows]
        ttfts = [r["ttft_s"] for r in rows if r["status"] == "answer"]
        self.stdout.write("\n=== Media por etapa (ms; solo donde la etapa ocurrió) ===")
        for label, key in STAGES + (("tok salida", "output_tokens"), ("tok prompt", "prompt_tokens")):
            values = [r[key] for r in rows if isinstance(r.get(key), int) and r[key]]
            if values:
                self.stdout.write(f"{label:<11} {statistics.mean(values):>8.0f}   (n={len(values)})")
        mean, worst = statistics.mean(totals), max(totals)
        broken = sum(r["citas"] is False for r in rows)
        self.stdout.write(f"\nTotal: media {mean:.2f} s · mediana {statistics.median(totals):.2f} s · máx {worst:.2f} s"
                          f" | TTFT medio (respuestas) {statistics.mean(ttfts) if ttfts else 0:.2f} s"
                          f" | citas rotas: {broken}")
        ok = mean <= LIMIT_MEAN and worst < LIMIT_MAX and not broken
        verdict = f"7.2 {'CUMPLE' if ok else 'NO CUMPLE'} (media ≤ {LIMIT_MEAN:g} s, máximo < {LIMIT_MAX:g} s)"
        self.stdout.write(self.style.SUCCESS(verdict) if ok else self.style.ERROR(verdict))
