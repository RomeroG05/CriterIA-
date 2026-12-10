"""Memoria de la conversación: ventana de contexto, resumen de lo antiguo y presupuesto de tokens."""
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import TestCase

from chat import memory, pipeline, views
from chat.models import Conversation, Message
from .base import HIT, PipelineTestCase, User


class MemoryTests(TestCase):
    """Ventana de contexto: los turnos recientes en orden y un resumen progresivo de lo antiguo."""

    def setUp(self):
        cache.clear()

    def _history(self, pairs, size=300):
        turns = []
        for i in range(pairs):
            turns += [pipeline.Turn("user", f"Pregunta {i}: " + "q" * size), pipeline.Turn("assistant", f"Respuesta {i} [1]. " + "r" * size)]
        return turns

    def test_token_estimate_never_falls_short_of_the_model(self):
        # Medido con el modelo: 3,8 caracteres por token en el peor caso. El estimador cuenta más.
        self.assertGreaterEqual(memory.estimate_tokens("x" * 380), 100)

    def test_short_history_fits_whole_and_in_order(self):
        history = self._history(2, size=20)
        context = memory.window(history, 2000, "es")
        self.assertEqual(context.summary, "")
        self.assertEqual([t.content[:11] for t in context.turns], ["Pregunta 0:", "Respuesta 0", "Pregunta 1:", "Respuesta 1"])
        self.assertNotIn("[1]", context.turns[1].content)

    def test_long_answers_are_cut_at_a_sentence(self):
        turn = memory.compact(pipeline.Turn("assistant", "Primera frase larga. " * 80), 300)
        self.assertLessEqual(len(turn.content), 302)
        self.assertTrue(turn.content.endswith("…"))

    def test_old_turns_are_summarized_and_the_window_respects_the_budget(self):
        with patch("chat.memory._summarize", return_value="- resumen") as summarize:
            context = memory.window(self._history(20), 640, "es")
        summarize.assert_called_once()
        self.assertEqual(context.summary, "- resumen")
        used = sum(memory.estimate_tokens(t.content) for t in context.turns) + memory.summary_tokens(context.summary)
        self.assertLessEqual(used, 640)
        self.assertTrue(context.turns[-1].content.startswith("Respuesta 19"))

    def test_summary_is_progressive_and_cached(self):
        history = self._history(20)
        with patch("chat.memory._summarize", side_effect=lambda previous, turns, language: f"{previous}+{len(turns)}") as summarize:
            memory.window(history, 640, "es")
            memory.window(history, 640, "es")  # misma conversación: sale de la caché
            self.assertEqual(summarize.call_count, 1)
            memory.window(history + self._history(1), 640, "es")  # un turno más: parte del resumen guardado
        previous, new_turns, _ = summarize.call_args.args
        self.assertTrue(previous.startswith("+"))
        self.assertLessEqual(len(new_turns), 4)

    def test_summary_without_the_model_lists_the_questions(self):
        with patch("chat.memory.ollama.Client", side_effect=ConnectionError):
            summary = memory._summarize("", [pipeline.Turn("user", "¿Qué es la veracidad?"), pipeline.Turn("assistant", "x")], "es")
        self.assertIn("¿Qué es la veracidad?", summary)

    def test_the_answer_sees_the_conversation_without_old_citations(self):
        client = MagicMock()
        client.chat.return_value = iter([{"message": {"content": "Sí [1]"}}])
        context = memory.Context("- habló de deepfakes", [pipeline.Turn("user", "¿Qué son los deepfakes?"), pipeline.Turn("assistant", "Videos falsos.")])
        with patch("chat.pipeline._client", return_value=client):
            list(pipeline.stream_answer("A", "es", "¿Y el segundo punto?", [HIT], context=context))
        messages = client.chat.call_args.kwargs["messages"]
        self.assertEqual([m["role"] for m in messages], ["system", "user", "assistant", "user"])
        self.assertIn("deepfakes", messages[0]["content"])
        self.assertIn("<sources>", messages[-1]["content"])

    def test_run_gives_the_answer_the_previous_turns(self):
        history = [pipeline.Turn("user", "¿Qué son los deepfakes?"), pipeline.Turn("assistant", "Videos falsos [1].", status="answer")]
        with patch("chat.pipeline.route", return_value=("consulta", "¿Qué riesgos tienen los deepfakes?", "x")), \
             patch("chat.pipeline.retrieval.search", return_value=[HIT]), \
             patch("chat.pipeline.stream_answer", return_value=iter(["Riesgos [1]"])) as answer:
            list(pipeline.run("¿y qué riesgos tienen?", "A", history, "es"))
        context = answer.call_args.kwargs["context"]
        self.assertEqual([t.content for t in context.turns], ["¿Qué son los deepfakes?", "Videos falsos."])


class WindowBudgetTests(PipelineTestCase):
    """El historial nunca supera su presupuesto: si lo hiciera, Ollama recortaría las instrucciones del sistema."""

    def test_a_long_last_turn_is_cut_to_fit(self):
        history = [memory.Turn("user", "¿Qué dice la ley?"), memory.Turn("assistant", "La ley protege los datos personales. " * 60)]
        with patch("chat.memory.summarize", return_value="Preguntó por la ley."):
            context = memory.window(history, 120, "es")
        used = memory.estimate_tokens(context.summary) + sum(memory.estimate_tokens(t.content) for t in context.turns)
        self.assertLessEqual(used, 120)
        self.assertTrue(context.turns)

    def test_summary_and_last_turn_together_fit(self):
        history = [memory.Turn("user", f"Pregunta {i} sobre el consentimiento y los datos personales") for i in range(6)]
        history += [memory.Turn("assistant", "Respuesta larga sobre el consentimiento. " * 40)]
        with patch("chat.memory.summarize", return_value="El usuario preguntó por el consentimiento y la ley 25.326. " * 3):
            context = memory.window(history, 260, "es")
        used = memory.summary_tokens(context.summary) + sum(memory.estimate_tokens(t.content) for t in context.turns)
        self.assertLessEqual(used, 260)
        self.assertEqual(len(context.turns), 1)


class ConversationMemoryViewTests(TestCase):
    def setUp(self):
        self.ana = User.objects.create_user("ana@example.com", "x")

    def test_saved_history_keeps_answers_and_chat_in_order(self):
        conversation = Conversation.objects.create(user=self.ana, title="t")
        for role, content, status in (("user", "¿Qué es la veracidad?", "answer"), ("assistant", "Es verificar [1]", "answer"),
                                      ("user", "cuéntame un chiste", "answer"), ("assistant", "Uno de periodistas…", "social"),
                                      ("user", "¿Y Marte?", "answer"), ("assistant", "Fuera de mi ámbito", "out_of_domain")):
            Message.objects.create(conversation=conversation, role=role, content=content, status=status)
        from chat.views import _user_history
        turns = _user_history(conversation)
        self.assertEqual([(t.role, t.status) for t in turns], [("user", ""), ("assistant", "answer"), ("user", ""), ("assistant", "social")])

    def test_guest_history_keeps_the_status_of_each_answer(self):
        sign = views.guest_turn_signature
        turns = views._parse_guest_history([
            {"role": "user", "content": "hola"},
            {"role": "assistant", "content": "Un chiste", "status": "social", "signature": sign("Un chiste", "social")},
            {"role": "assistant", "content": "x", "status": "inventado", "signature": sign("x", "")}])
        self.assertEqual([t.status for t in turns], ["", "social", ""])
