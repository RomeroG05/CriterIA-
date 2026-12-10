"""Recursos generados a partir de una respuesta: audio, infografías y diagramas."""
import os
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from chat import infographic, language, media, visuals
from chat.models import Citation, Conversation, GeneratedAsset, Message
from .base import FakeVoice, User


@override_settings(MEDIA_ROOT="/tmp/claude-1000/-home-anthony-Documentos-Chat-IA/caa7948b-67b5-4b40-ac83-b043d0f999e7/scratchpad/test_media")
class GenerationTests(TestCase):
    def setUp(self):
        self.ana = User.objects.create_user("ana@example.com", "x")
        conversation = Conversation.objects.create(user=self.ana, title="t")
        self.message = Message.objects.create(conversation=conversation, role="assistant", content="### Dilema\nInformar **es clave** [1]", status="answer", language="pt")
        self.client.force_login(self.ana)
        self.audio_url = reverse("chat:generate", args=[self.message.id, "audio"])
        self.image_url = reverse("chat:generate", args=[self.message.id, "image"])
        self.voice = FakeVoice()

    def _voice(self, language):
        self.voice_language = language
        return "voz-prueba", self.voice

    def test_audio_is_local_generated_once_and_reused(self):
        with patch("chat.media._voice", side_effect=self._voice):
            first = self.client.post(self.audio_url).json()
            second = self.client.post(self.audio_url).json()
        self.assertEqual(first["url"], second["url"])
        self.assertEqual(self.voice.texts, ["Dilema\nInformar es clave"])
        response = self.client.get(first["url"])
        self.assertEqual((response.status_code, response["Content-Type"]), (200, "audio/wav"))

    def test_audio_uses_the_voice_of_the_answer_language(self):
        with patch("chat.media._voice", side_effect=self._voice):
            self.client.post(self.audio_url)
        self.assertEqual(self.voice_language, "pt")

    def test_missing_voice_is_reported(self):
        with override_settings(PIPER_VOICES_DIR="/tmp/claude-1000/-home-anthony-Documentos-Chat-IA/caa7948b-67b5-4b40-ac83-b043d0f999e7/scratchpad/sin_voces"):
            from chat import media as media_module
            media_module._voices.clear()
            self.assertEqual(self.client.post(self.audio_url).json()["error"], "voice_missing")

    def test_owner_can_delete_an_asset_and_generate_it_again(self):
        data = self.client.post(self.image_url).json()
        asset = GeneratedAsset.objects.get(message=self.message, kind="image")
        path = asset.file.path
        self.assertTrue(os.path.exists(path))
        self.assertEqual(self.client.post(data["delete_url"]).json(), {"deleted": True})
        self.assertFalse(GeneratedAsset.objects.filter(pk=asset.pk).exists())
        self.assertFalse(os.path.exists(path))
        self.assertEqual(self.client.get(data["url"]).status_code, 404)
        self.assertNotEqual(self.client.post(self.image_url).json()["url"], data["url"])

    def test_visual_kinds_extract_from_the_answer_and_render_locally(self):
        structures = {
            "concept_map": {"central": "Transparencia", "branches": [{"concept": "Informar", "details": ["a"]}, {"concept": "Explicar", "details": ["b"]}]},
            "ishikawa": {"effect": "Publicar sin revisión", "categories": [{"name": "Calidad", "causes": ["x"]}, {"name": "Control", "causes": ["y"]}]},
            "comparison": {"criteria": ["Riesgo"], "options": [{"name": "Avisar", "values": ["Bajo"]}, {"name": "Ocultar", "values": ["Alto"]}]},
        }
        for kind, data in structures.items():
            with patch("chat.visuals.extract", return_value=visuals.clean(kind, data)) as extract:
                response = self.client.post(reverse("chat:generate", args=[self.message.id, kind]))
            self.assertEqual(response.status_code, 200, kind)
            self.assertEqual(extract.call_args.args, (kind, self.message.content, "pt"))
            self.assertEqual(self.client.get(response.json()["url"])["Content-Type"], "image/png")
        self.assertEqual(self.message.assets.count(), 3)

    def test_thin_structures_are_rejected_instead_of_drawn(self):
        for kind, data in (("concept_map", {"central": "X", "branches": [{"concept": "solo una", "details": []}]}),
                           ("ishikawa", {"effect": "", "categories": []}),
                           ("comparison", {"criteria": ["a"], "options": [{"name": "una", "values": ["b"]}]})):
            with self.assertRaises(visuals.NotEnoughContent):
                visuals.clean(kind, data)
        with patch("chat.visuals.extract", side_effect=visuals.NotEnoughContent):
            response = self.client.post(reverse("chat:generate", args=[self.message.id, "ishikawa"]))
        self.assertEqual((response.status_code, response.json()["error"]), (422, "not_enough"))

    def test_unknown_visual_kind_is_rejected(self):
        self.assertEqual(self.client.post(reverse("chat:generate", args=[self.message.id, "pizza"])).status_code, 400)

    def test_others_cannot_delete_assets(self):
        asset = GeneratedAsset.objects.create(message=self.message, kind="audio", file="x.wav", model_name="m")
        url = reverse("chat:asset_delete", args=[asset.id])
        self.client.force_login(User.objects.create_user("luis@example.com", "x"))
        self.assertEqual(self.client.post(url).status_code, 404)
        self.client.logout()
        response = self.client.post(url)
        self.assertEqual((response.status_code, response.json()), (401, {"error": "auth"}))
        self.assertTrue(GeneratedAsset.objects.filter(pk=asset.pk).exists())

    def test_other_users_and_guests_cannot_generate_or_download(self):
        asset = GeneratedAsset.objects.create(message=self.message, kind="audio", file="x.wav", model_name="m")
        self.client.force_login(User.objects.create_user("luis@example.com", "x"))
        self.assertEqual(self.client.post(self.audio_url).status_code, 404)
        self.assertEqual(self.client.get(reverse("chat:asset", args=[asset.id])).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.post(self.audio_url).status_code, 401)

    def test_limitations_cannot_be_turned_into_media(self):
        limitation = Message.objects.create(conversation=self.message.conversation, role="assistant", content="sin evidencia", status="no_evidence")
        self.assertEqual(self.client.post(reverse("chat:generate", args=[limitation.id, "image"])).status_code, 400)

    def test_plain_text_strips_markdown_and_citations(self):
        self.assertEqual(media.plain_text("**Hola** [2] _mundo_"), "Hola mundo")

    def test_image_is_a_local_infographic(self):
        Message.objects.create(conversation=self.message.conversation, role="user", content="¿Debo avisar del uso de IA?")
        answer = Message.objects.create(conversation=self.message.conversation, role="assistant", status="answer", language="es",
                                        content="### Definición\nHay que informar [1].")
        Citation.objects.create(message=answer, number=1, title="Guía ADEPA", page=4, similarity=0.7, quote="q")
        with patch("chat.infographic.render", wraps=infographic.render) as render:
            url = self.client.post(reverse("chat:generate", args=[answer.id, "image"])).json()["url"]
        question, content, citations, language, mode = render.call_args.args
        self.assertEqual((question, language, [c.page for c in citations]), ("¿Debo avisar del uso de IA?", "es", [4]))
        response = self.client.get(url)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertTrue(b"".join(response.streaming_content).startswith(b"\x89PNG"))

    def test_infographic_has_no_daily_limit(self):
        GeneratedAsset.objects.create(message=self.message, kind="image", file="x.png", model_name="m")
        other = Message.objects.create(conversation=self.message.conversation, role="assistant", content="Dato b [1]", status="answer")
        self.assertEqual(self.client.post(reverse("chat:generate", args=[other.id, "image"])).status_code, 200)
