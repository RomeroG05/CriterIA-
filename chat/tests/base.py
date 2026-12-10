"""Datos y ayudas compartidos por las pruebas de chat: fragmentos de ejemplo, el pipeline con el modelo simulado
y la API en streaming."""
import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase
from django.urls import reverse

from corpus.retrieval import Hit

from chat import pipeline


User = get_user_model()
HIT = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=4, title="Doc", text="La transparencia exige informar.", similarity=0.8, country="Argentina")
WEAK = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=4, title="Doc", text="texto", similarity=0.45, country="Argentina")


class PipelineTestCase(SimpleTestCase):
    """Pruebas sin base de datos: la ficha de documentos (corpus/directory.py) es la de un corpus sin otros nombres
    ni países propios, así que solo se reconocen los países de la lista fija."""

    def setUp(self):
        super().setUp()
        entries = patch("corpus.directory.entries", return_value=[])
        entries.start()
        self.addCleanup(entries.stop)


def run(text="¿Debo avisar a la audiencia si usé inteligencia artificial?", mode="A", intent="consulta", hits=(HIT,), tokens=("### Definición\nHay que informar [1]",)):
    with patch("chat.pipeline.route", return_value=(intent, text, text)), \
         patch("chat.pipeline.retrieval.search", return_value=list(hits)), \
         patch("chat.pipeline.articles.named_documents", return_value=[]), \
         patch("chat.pipeline.stream_answer", return_value=iter(tokens)) as answer:
        events = list(pipeline.run(text, mode, [], "es"))
    return events, events[-1], answer


def chat(client, message="¿Debo avisar a la audiencia si usé IA?", **extra):
    with patch("chat.views.pipeline.retrieval.search", return_value=[HIT]), \
         patch("chat.pipeline.route", return_value=("consulta", message, message)), \
         patch("chat.pipeline.stream_answer", return_value=iter(["Informar [1]"])):
        response = client.post(reverse("chat:api_chat"), json.dumps({"message": message, "mode": "C", **extra}), content_type="application/json")
        return [json.loads(line) for line in b"".join(response.streaming_content).decode().splitlines()]


class FakeVoice:
    def __init__(self):
        self.texts = []

    def synthesize_wav(self, text, wav_file):
        self.texts.append(text)
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(22050)
        wav_file.writeframes(b"\0\0" * 100)
