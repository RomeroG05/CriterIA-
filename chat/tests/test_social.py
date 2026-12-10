"""Charla: saludos, agradecimientos, chistes y su traducción."""
from unittest.mock import patch

from chat import language, pipeline, prompts
from .base import HIT, PipelineTestCase, WEAK, run


class SocialTests(PipelineTestCase):
    """Charla: saludos informales, gracias, risas, cumplidos y chistes en los tres idiomas."""

    def test_social_cues_in_three_languages(self):
        cases = {
            "cuéntame un chiste": "joke", "tell me a joke about journalists": "joke", "me conta uma piada": "joke", "otro chiste porfa": "joke", "jajaja otro": "joke", "haha another one": "joke",
            "jajaja buenísimo": "laugh", "haha good one": "laugh", "kkkk boa": "laugh", "jaja buenísimo, gracias crack": "thanks",
            "gracias crack": "thanks", "thx!": "thanks", "valeu, cara": "thanks",
            "eres un crack": "compliment", "you're awesome": "compliment", "você é demais": "compliment",
            "qué onda": "greeting", "what's up bro": "greeting", "e aí, beleza?": "greeting",
        }
        for text, cue in cases.items():
            self.assertEqual(pipeline.social_cue(text), cue, text)

    def test_questions_are_not_taken_for_chat(self):
        for text in ("jaja pero en serio, ¿es ético usar deepfakes en campañas?", "¿Es ético hacer chistes sobre víctimas en un noticiero?",
                     "gracias, ¿y qué dice la ley de datos personales sobre el consentimiento?", "thanks, now what about press freedom laws?"):
            self.assertIsNone(pipeline.social_cue(text), text)

    def _run(self, text, history=(), hits=(HIT,), **patches):
        with patch("chat.pipeline.route", **patches.get("route", {"return_value": ("consulta", text, text)})) as router, \
             patch("chat.pipeline.retrieval.search", return_value=list(hits)) as search, \
             patch("chat.pipeline.stream_social", return_value=iter(["¡Jaja! ", "Uno rápido."])) as social:
            events = list(pipeline.run(text, "A", list(history), "es"))
        return events, router, search, social

    def test_a_joke_request_skips_the_router_and_the_documents(self):
        events, router, search, social = self._run("cuéntame un chiste")
        router.assert_not_called()
        search.assert_not_called()
        self.assertEqual([e["text"] for e in events if e["type"] == "token"], ["¡Jaja! ", "Uno rápido."])
        self.assertEqual((events[-1]["status"], events[-1]["tone"], events[-1]["citations"]), ("social", "joke", []))
        self.assertEqual(social.call_args.args[3], "joke")

    def test_emojis_are_removed_from_chat_replies(self):
        with patch("chat.pipeline.stream_social", return_value=iter(["¡Buenísima! 😂 ", "Otra cuando quieras."])):
            final = list(pipeline.run("cuéntame un chiste", "A", [], "es"))[-1]
        self.assertEqual(final["content"], "¡Buenísima! Otra cuando quieras.")

    def test_stray_chinese_words_from_the_model_are_removed(self):
        self.assertEqual(pipeline.clean_text("¿Tienes alguna noticia最近 que te interese?"), "¿Tienes alguna noticia que te interese?")
        events, final, _ = run(tokens=("### Definición\nHay que informar 最近 al público [1]",))
        self.assertNotIn("最近", final["content"])

    def test_the_router_can_also_choose_chat(self):
        # En la primera pregunta la búsqueda corre a la vez que el clasificador; sin evidencia fuerte gana la charla.
        events, router, search, _ = self._run("estoy aburrido, hablemos un rato", hits=(WEAK,), route={"return_value": ("charla", "x", "x")})
        router.assert_called_once()
        self.assertEqual(search.call_count, 1)
        self.assertEqual(events[-1]["status"], "social")
        self.assertFalse([e for e in events if e["type"] == "sources"])

    def test_a_greeting_inside_a_conversation_is_conversational(self):
        history = [pipeline.Turn("user", "¿Qué es la veracidad?"), pipeline.Turn("assistant", "Es verificar [1].", status="answer")]
        events, _, _, social = self._run("hola", history)
        social.assert_called_once()
        self.assertEqual(events[-1]["status"], "social")

    def test_each_answer_carries_a_tone_for_the_mascot(self):
        self.assertEqual(run()[1]["tone"], "neutral")
        self.assertEqual(list(pipeline.run("Hola", "A", [], "es"))[-1]["tone"], "warm")

    def test_a_previous_joke_is_translated_as_text(self):
        history = [pipeline.Turn("user", "cuéntame un chiste"), pipeline.Turn("assistant", "¿Por qué el periodista…?", status="social")]
        with patch("chat.pipeline.translate_answer", return_value="Why did the journalist bring a ladder to the newsroom?") as translate:
            events = list(pipeline.run("now in english", "A", history, "es"))
        translate.assert_called_once()
        self.assertEqual((events[-1]["status"], events[-1]["language"]), ("social", "en"))

    def test_the_social_prompt_mirrors_the_user_and_avoids_robotic_openers(self):
        system = prompts.social_system("pt", "joke")
        self.assertIn("Portuguese", system)
        self.assertIn("tell one now", system)
        self.assertIn("As an AI", system)
        self.assertIn("valeu", system)
        self.assertNotIn("bacán", system)  # solo la jerga del idioma de la respuesta

    def test_slang_sets_the_language_of_short_messages(self):
        for text, expected in (("sup bro", "en"), ("valeu, cara", "pt"), ("qué onda", "es"), ("yo no sé bien", "es"), ("top, curti", "pt")):
            self.assertEqual(language.detect(text, "es" if expected != "es" else "en"), expected, text)
