"""Voz: transcripción, lectura en voz alta y modo voz."""
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from chat import language, media, pipeline, prompts, speech, views
from chat.models import GeneratedAsset
from .base import FakeVoice, HIT, User


@override_settings(ALLOWED_HOSTS=["testserver"])
class VoiceTests(TestCase):
    def setUp(self):
        cache.clear()

    def _post(self, exception=None, result=("hola", "es")):
        with patch("chat.views.speech.transcribe", side_effect=exception, return_value=result):
            return self.client.post(reverse("chat:transcribe"), {"audio": SimpleUploadedFile("voz.webm", b"x" * 100)})

    def test_transcription_ok(self):
        self.assertEqual(self._post().json(), {"text": "hola", "language": "es"})

    def test_each_problem_has_its_own_error(self):
        for exception, code in ((speech.SilentAudio, "silent"), (speech.TooShort, "too_short"), (speech.NoSpeech, "no_speech")):
            response = self._post(exception)
            self.assertEqual((response.status_code, response.json()["error"]), (422, code))

    def test_silent_and_short_audio_are_detected_before_whisper(self):
        import numpy as np

        for audio, exception in ((np.zeros(16000 * 2, dtype=np.float32), speech.SilentAudio),
                                 (np.full(4000, 0.5, dtype=np.float32), speech.TooShort)):
            with patch("faster_whisper.audio.decode_audio", return_value=audio), patch("chat.speech._get_model") as model:
                with self.assertRaises(exception):
                    speech.transcribe("x.webm")
            model.assert_not_called()

    def test_falls_back_without_voice_detection_when_it_drops_everything(self):
        import numpy as np

        model = MagicMock()
        empty, spoken = MagicMock(language="es"), MagicMock(language="es")
        model.transcribe.side_effect = [(iter([]), empty), (iter([self.segment(" Hola mundo ")]), spoken)]
        with patch("faster_whisper.audio.decode_audio", return_value=np.full(32000, 0.05, dtype=np.float32)), \
             patch("chat.speech._get_model", return_value=model):
            self.assertEqual(speech.transcribe("x.webm"), ("Hola mundo", "es"))
        self.assertEqual([c.kwargs["vad_filter"] for c in model.transcribe.call_args_list], [True, False])
        # Una sola pasada a temperatura 0: los reintentos a más temperatura multiplicaban el tiempo con ruido.
        self.assertTrue(all(c.kwargs["temperature"] == 0.0 for c in model.transcribe.call_args_list))

    def test_text_invented_over_noise_is_dropped(self):
        import numpy as np

        model = MagicMock()
        noise = self.segment("Thank you for watching!", no_speech_prob=0.55, avg_logprob=-1.75)
        model.transcribe.side_effect = [(iter([noise]), MagicMock(language="en")), (iter([noise]), MagicMock(language="en"))]
        with patch("faster_whisper.audio.decode_audio", return_value=np.full(32000, 0.5, dtype=np.float32)), \
             patch("chat.speech._get_model", return_value=model):
            with self.assertRaises(speech.NoSpeech):
                speech.transcribe("x.webm")

    @staticmethod
    def segment(text, no_speech_prob=0.0, avg_logprob=-0.2):
        return SimpleNamespace(text=text, no_speech_prob=no_speech_prob, avg_logprob=avg_logprob)


class VoiceModeTests(TestCase):
    """Modo voz: respuesta breve y hablada solo para registrados; el chat escrito no cambia."""

    def setUp(self):
        self.client.cookies[views.SEEN_LANDING_COOKIE] = "1"  # ya vio la presentación: `/` es el chat
        cache.clear()
        self.ana = User.objects.create_user("ana@example.com", "x")

    def test_written_prompt_keeps_its_format_and_spoken_prompt_is_short_plain_text(self):
        written = prompts.answer_system("A", "es")
        spoken = prompts.answer_system("A", "es", voice=True)
        self.assertIn("Use Markdown", written)
        self.assertIn("### Definición", written)
        self.assertNotIn("Use Markdown", spoken)
        self.assertNotIn("###", spoken)
        self.assertIn("spoken aloud", spoken)
        self.assertIn("square brackets", spoken)  # sigue citando sus fuentes

    def test_spoken_answer_is_shorter(self):
        client = MagicMock()
        client.chat.return_value = iter([{"message": {"content": "Hola [1]"}}])
        with patch("chat.pipeline._client", return_value=client):
            list(pipeline.stream_answer("C", "es", "¿Pregunta?", [HIT], voice=True))
        self.assertEqual(client.chat.call_args.kwargs["options"]["num_predict"], 320)
        self.assertIn("spoken aloud", client.chat.call_args.kwargs["messages"][0]["content"])

    def _voice_flag(self, **extra):
        with patch("chat.views.pipeline.retrieval.search", return_value=[HIT]), \
             patch("chat.pipeline.route", return_value=("consulta", "q", "q")), \
             patch("chat.pipeline.stream_answer", return_value=iter(["Informar [1]"])) as answer:
            response = self.client.post(reverse("chat:api_chat"), json.dumps({"message": "¿Debo avisar si usé IA?", "mode": "A", **extra}),
                                        content_type="application/json")
            b"".join(response.streaming_content)
        return answer.call_args.kwargs["voice"]

    def test_only_registered_users_get_the_spoken_answer(self):
        self.assertFalse(self._voice_flag(voice=True))
        self.client.force_login(self.ana)
        self.assertTrue(self._voice_flag(voice=True))
        self.assertFalse(self._voice_flag())

    def _speak(self, text="Hay que **informar** al público [2].", language="es"):
        return self.client.post(reverse("chat:speak"), json.dumps({"text": text, "language": language}), content_type="application/json")

    def test_speaking_requires_an_account(self):
        self.assertEqual(self._speak().status_code, 401)

    def test_speaks_the_sentence_without_citations_or_markdown_and_stores_nothing(self):
        self.client.force_login(self.ana)
        voice = FakeVoice()
        with patch("chat.media._voice", return_value=("voz", voice)) as pick:
            response = self._speak(language="pt")
        self.assertEqual((response.status_code, response["Content-Type"]), (200, "audio/wav"))
        self.assertTrue(response.content.startswith(b"RIFF"))
        pick.assert_called_with("pt")
        self.assertNotIn("[2]", voice.texts[0])
        self.assertNotIn("**", voice.texts[0])
        self.assertFalse(GeneratedAsset.objects.exists())

    def test_rejects_empty_text_or_unknown_language_and_reports_missing_voices(self):
        self.client.force_login(self.ana)
        self.assertEqual(self._speak(text=" [1] ").status_code, 400)
        self.assertEqual(self._speak(language="fr").status_code, 400)
        with patch("chat.media._voice", side_effect=media.VoiceUnavailable("x")):
            response = self._speak()
        self.assertEqual((response.status_code, response.json()["error"]), (503, "voice_missing"))

    def test_voice_screen_is_only_rendered_for_registered_users(self):
        self.assertNotContains(self.client.get(reverse("chat:home")), 'id="voice-mode"')
        self.client.force_login(self.ana)
        self.assertContains(self.client.get(reverse("chat:home")), 'id="voice-mode"')
