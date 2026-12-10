import os
from types import SimpleNamespace
import json
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from corpus.retrieval import Hit

from . import budget, infographic, language, media, memory, pipeline, prompts, speech, texts, visuals
from .models import Citation, Conversation, GeneratedAsset, Message, PipelineMetric

User = get_user_model()
HIT = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=4, title="Doc", text="La transparencia exige informar.", similarity=0.8, country="Argentina")
WEAK = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=4, title="Doc", text="texto", similarity=0.45, country="Argentina")


def run(text="¿Debo avisar a la audiencia si usé inteligencia artificial?", mode="A", intent="consulta", hits=(HIT,), tokens=("### Definición\nHay que informar [1]",)):
    with patch("chat.pipeline.route", return_value=(intent, text, text)), \
         patch("chat.pipeline.retrieval.search", return_value=list(hits)), \
         patch("chat.pipeline.articles.named_documents", return_value=[]), \
         patch("chat.pipeline.stream_answer", return_value=iter(tokens)) as answer:
        events = list(pipeline.run(text, mode, [], "es"))
    return events, events[-1], answer


class FirstTurnQueryTests(SimpleTestCase):
    def test_first_message_is_not_rewritten_but_followups_are(self):
        with patch("chat.pipeline.route", return_value=("consulta", "reescrita", "reescrita")), \
             patch("chat.pipeline.retrieval.search", return_value=[]) as search:
            list(pipeline.run("Pregunta original sobre periodismo y ética", "A", [], "es"))
            self.assertEqual(search.call_args.args[0], ["Pregunta original sobre periodismo y ética"])
            list(pipeline.run("¿y sus consecuencias entonces?", "A", [pipeline.Turn("user", "x")], "es"))
            self.assertEqual(search.call_args.args[0], ["reescrita"])

    def test_non_spanish_questions_also_search_in_spanish(self):
        question = "Can personal data be processed without consent in Argentina?"
        with patch("chat.pipeline.route", return_value=("consulta", question, "¿Se pueden tratar datos sin consentimiento?")), \
             patch("chat.pipeline.retrieval.search", return_value=[]) as search:
            list(pipeline.run(question, "A", [], "es"))
        self.assertEqual(search.call_args.args[0], [question, "¿Se pueden tratar datos sin consentimiento?"])

    def test_a_translation_left_in_the_standalone_query_is_searched_too(self):
        # Caso real: en portugués el clasificador dejó la traducción en standalone_query y spanish_query vacía; con
        # el original solo, BM25 trajo «programas» de la Ley 27.078 y no el Art. 1 de la Ley 11.723.
        question = "O que diz a lei argentina sobre os direitos autorais de programas de computador?"
        spanish = "¿Qué dice la ley argentina sobre los derechos de autor de los programas de computación?"
        with patch("chat.pipeline.route", return_value=("consulta", spanish, "")), \
             patch("chat.pipeline.retrieval.search", return_value=[]) as search:
            list(pipeline.run(question, "A", [], "pt"))
        self.assertEqual(search.call_args.args[0], [question, spanish])

    def test_the_model_reads_the_first_question_in_the_users_own_words(self):
        # Con la traducción al español como pregunta, la respuesta en portugués derivaba al español.
        question = "O que diz o artigo 14 da Constituição argentina sobre a imprensa?"
        with patch("chat.pipeline.route", return_value=("consulta", "¿Qué dice el artículo 14 de la Constitución?", "")), \
             patch("chat.pipeline.retrieval.search", return_value=[HIT]), \
             patch("chat.pipeline.articles.named_documents", return_value=[]), \
             patch("chat.pipeline.articles.requested", return_value=None), \
             patch("chat.pipeline.stream_answer", return_value=iter(("### Definição\nGarante a imprensa [1].",))) as answer:
            list(pipeline.run(question, "A", [], "pt"))
        self.assertEqual(answer.call_args.args[2], question)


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
        model.transcribe.side_effect = [(iter([]), empty), (iter([MagicMock(text=" Hola mundo ")]), spoken)]
        with patch("faster_whisper.audio.decode_audio", return_value=np.full(32000, 0.05, dtype=np.float32)), \
             patch("chat.speech._get_model", return_value=model):
            self.assertEqual(speech.transcribe("x.webm"), ("Hola mundo", "es"))
        self.assertEqual([c.kwargs["vad_filter"] for c in model.transcribe.call_args_list], [True, False])


class ShortMessageLanguageTests(SimpleTestCase):
    def test_single_word_greetings_set_their_own_language(self):
        for text, expected in (("Tchau", "pt"), ("Olá", "pt"), ("Adiós", "es"), ("Goodbye", "en"), ("Hi", "en")):
            events = list(pipeline.run(text, "A", [], "es" if expected != "es" else "en"))
            self.assertEqual(events[-1]["language"], expected, text)


class LanguageTests(SimpleTestCase):
    def test_detects_the_three_supported_languages(self):
        self.assertEqual(language.detect("¿Debo avisar a la audiencia si la nota fue redactada con ayuda?"), "es")
        self.assertEqual(language.detect("Should the newsroom disclose that the article was written with AI?"), "en")
        self.assertEqual(language.detect("Devo avisar o público que a matéria foi escrita com ajuda da inteligência artificial?"), "pt")

    def test_short_questions_with_exclusive_marks(self):
        for text, expected in (("É ético usar IA para automatizar comunicados de imprensa?", "pt"),
                               ("Como os meios estão usando a inteligência artificial?", "pt"),
                               ("O que você acha da transparência?", "pt"),
                               ("¿Es ético usar IA para automatizar gacetillas y refritos?", "es"),
                               ("¿Qué es la desinformación?", "es"),
                               ("Trato inhumano a fuentes anheladas", "es"),
                               ("Is it ethical to use AI to automate press releases?", "en")):
            self.assertEqual(language.detect(text, "es"), expected, text)

    def test_dominant_language_of_mixed_text(self):
        mixed = "Definição. El uso de la inteligencia artificial para automatizar comunicados se considera una práctica necesaria que libera tiempo."
        self.assertEqual(language.dominant(mixed), "es")

    def test_short_text_keeps_conversation_language(self):
        self.assertEqual(language.detect("ok", "pt"), "pt")


@override_settings(RAG_MIN_SIMILARITY=0.5, RAG_STRONG_SIMILARITY=0.62)
class FlowTests(SimpleTestCase):
    def test_grounded_answer_keeps_valid_citations(self):
        _, final, _ = run()
        self.assertEqual(final["status"], "answer")
        self.assertEqual([c["number"] for c in final["citations"]], [1])
        self.assertEqual(final["citations"][0]["page"], 4)

    def test_answer_without_citations_becomes_limitation(self):
        # La segunda pasada tampoco encuentra respaldo en las fuentes: no se inventa una cita.
        with patch("chat.pipeline.cite_answer", return_value=prompts.NO_EVIDENCE) as cite:
            _, final, _ = run(tokens=("Hay que informar sin decir de dónde sale.",))
        cite.assert_called_once()
        self.assertEqual((final["status"], final["citations"]), ("no_evidence", []))

    def test_grounded_answer_without_citation_markers_is_repaired_not_discarded(self):
        # Caso real: en modo B el modelo resumió las fuentes sin marcas [n] y el usuario veía «no hay información».
        timings = {}
        draft = "### Transparencia\n**Resumen:** Hay que informar a la audiencia.\n**Aspecto ético:** Confianza."
        with patch("chat.pipeline.route", return_value=("consulta", "q", "q")), \
             patch("chat.pipeline.retrieval.search", return_value=[HIT, HIT]), \
             patch("chat.pipeline.stream_answer", return_value=iter([draft])), \
             patch("chat.pipeline.cite_answer", return_value="### Transparencia\n**Resumen:** Hay que informar a la audiencia [2].") as cite:
            final = list(pipeline.run("Explícame el principio de Transparencia", "B", [], "es", timings=timings))[-1]
        self.assertEqual(cite.call_args.args[0], draft)
        self.assertEqual(final["status"], "answer")
        self.assertEqual([c["number"] for c in final["citations"]], [2])
        self.assertNotIn("Confianza", final["content"])
        self.assertIn("cite_ms", timings)

    def test_answers_with_citations_skip_the_repair_pass(self):
        with patch("chat.pipeline.cite_answer") as cite:
            _, final, _ = run()
        cite.assert_not_called()
        self.assertEqual(final["status"], "answer")

    def test_explicit_refusal_is_not_sent_to_the_repair_pass(self):
        with patch("chat.pipeline.cite_answer") as cite:
            _, final, _ = run(tokens=("Los documentos no contienen información sobre este tema.",))
        cite.assert_not_called()
        self.assertEqual(final["status"], "no_evidence")

    def test_invented_citation_numbers_are_removed(self):
        _, final, _ = run(tokens=("Informar [1] y sancionar [9].",))
        self.assertEqual(final["content"], "Informar [1] y sancionar .")

    def test_model_sentinel_becomes_limitation_and_is_not_streamed(self):
        events, final, _ = run(tokens=("NO_", "EVIDENCE",))
        self.assertEqual(final["status"], "no_evidence")
        self.assertFalse([e for e in events if e["type"] == "token"])

    def test_answer_that_only_says_there_is_no_information_becomes_limitation(self):
        for text in ("### Definition\nThe provided sources do not contain information about the BBC [1].",
                     "### Definición\nNo se encuentra información en las fuentes sobre la UNESCO [1].",
                     "### Definição\nA lei argentina exige consentimento [1]. A LGPD brasileira não é mencionada nas fontes."):
            self.assertEqual(run(tokens=(text,))[1]["status"], "no_evidence", text)

    def test_more_refusal_phrasings(self):
        for text in ("### Definición\nNo existe evidencia en las fuentes que mencione una ley ecuatoriana [1].",
                     "### Definición\nEl documento no define ni describe el concepto de periodismo de soluciones [1].",
                     "### Definição\nO texto não descreve o jornalismo de soluções [1].",
                     "### Definition\nThe document does not define solutions journalism [1].",
                     "### Definition\nThere is no information about drones in the sources [1].",
                     # Caso real con el corpus ampliado: el sujeto es el tipo de documento y luego rellena con otro tema.
                     "### Definición\nEl informe no define ni menciona el concepto de \"periodismo de soluciones\". [1]\n\n"
                     "### Explicación\nLos documentos analizan la sostenibilidad económica del periodismo [2].",
                     "### Definition\nThe guide doesn't define the term solutions journalism [1]."):
            self.assertEqual(run(tokens=(text,))[1]["status"], "no_evidence", text)

    def test_sources_that_focus_elsewhere_are_a_refusal(self):
        # Caso real (pregunta fuera del corpus sobre el código de ética de la SPJ).
        text = ("### Definition\nThey only describe the Argentine law regarding professional journalists. [5]\n\n"
                "### Explanation\n* The documents focus exclusively on the Estatuto del Periodista Profesional [5].")
        self.assertTrue(pipeline.looks_like_refusal(text))
        self.assertTrue(pipeline.looks_like_refusal("### Definition\nThey only describe the Argentine law on journalists [5].\n\n"
                                                    "### Explanation\n* The text details administrative functions [5]."))
        self.assertFalse(pipeline.looks_like_refusal("### Definición\nLas fuentes coinciden en exigir supervisión humana [1]."))
        self.assertFalse(pipeline.looks_like_refusal("### Definition\nThe guide says newsrooms only describe AI use when it matters [1]."))

    def test_correcting_a_false_premise_is_not_a_refusal(self):
        text = "### Definición\nLa Ley 25.326 no establece penas de prisión por publicar datos; exige consentimiento [1]."
        self.assertEqual(run(tokens=(text,))[1]["status"], "answer")

    def test_foreign_country_or_acronym_absent_from_sources_is_no_evidence(self):
        argentine = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=3, title="Ley 25.326", text="El tratamiento de datos requiere consentimiento. AFSCA.", similarity=0.8)
        for question in ("¿Qué sanciones impone la ley mexicana a las noticias falsas?",
                         "O que diz a LGPD brasileira sobre consentimento?",
                         "How does the BBC label AI content?"):
            _, final, answer = run(text=question, hits=(argentine,))
            self.assertEqual(final["status"], "no_evidence", question)
            answer.assert_not_called()

    def test_country_comes_from_the_document_metadata_too(self):
        # Proyección regional: una ley ecuatoriana no repite «Ecuador» en cada artículo; basta su metadato de país.
        ecuadorian = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=3,
                         title="Ley Orgánica de Comunicación", text="Se prohíbe el linchamiento mediático.", similarity=0.8,
                         country="Ecuador")
        question = "¿Qué dice la ley ecuatoriana sobre el linchamiento mediático?"
        self.assertEqual(run(text=question, hits=(ecuadorian,), tokens=("Lo prohíbe [1].",))[1]["status"], "answer")
        self.assertEqual(run(text="¿Qué dice la ley argentina sobre el linchamiento mediático?", hits=(ecuadorian,))[1]["status"],
                         "no_evidence")

    def test_entity_below_the_first_hits_is_found_by_a_deeper_search(self):
        # Caso real: con la Disposición 2/2023 y la Resolución 161/2023 en el corpus, el fragmento del informe de ADEPA
        # que nombra el AI Act de la Unión Europea quedó séptimo y la pregunta se rechazaba sin llamar al modelo.
        top = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=3,
                  title="Resolución 161/2023", text="Programa de transparencia en el uso de la IA.", similarity=0.61)
        eu = Hit(chunk_id="6b19a8300828797782144c99", document_id="6b19a8300828797782144c01", page=20,
                 title="Informe ADEPA", text="UNIÓN EUROPEA. Medida: AI Act. Transparencia sobre entrenamiento.", similarity=0.58)
        timings = {}
        with patch("chat.pipeline.route", return_value=("consulta", "q", "q")), \
             patch("chat.pipeline.retrieval.search", side_effect=[[top], [top, eu]]) as search, \
             patch("chat.pipeline.stream_answer", return_value=iter(["El AI Act exige transparencia [1]."])) as answer:
            final = list(pipeline.run("¿Qué dice el Reglamento Europeo de IA sobre la transparencia?", "A", [], "es",
                                      timings=timings))[-1]
        self.assertEqual(search.call_args.kwargs["top_k"], pipeline.DEEP_TOP_K)
        self.assertEqual([h.chunk_id for h in answer.call_args.args[3]][:2], [eu.chunk_id, top.chunk_id])
        self.assertEqual((final["status"], final["citations"][0]["page"]), ("answer", 20))
        self.assertEqual(timings["deep_search"], "europ")

    def test_a_passing_mention_found_deeper_is_not_evidence(self):
        # Caso real: «ley mexicana» → la Ley 26.522 nombra a México de paso (0.477): no responde la pregunta.
        top = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=3,
                  title="Ley 26.522", text="Sanciones por incumplir la ley.", similarity=0.6)
        aside = Hit(chunk_id="6b19a8300828797782144c99", document_id="6b19a8300828797782144c00", page=107,
                    title="Ley 26.522", text="México tiene un horario de protección de la niñez.", similarity=0.477)
        with patch("chat.pipeline.route", return_value=("consulta", "q", "q")), \
             patch("chat.pipeline.retrieval.search", side_effect=[[top], [top, aside]]), \
             patch("chat.pipeline.stream_answer") as answer:
            final = list(pipeline.run("¿Qué sanciones impone la ley mexicana a las noticias falsas?", "A", [], "es"))[-1]
        self.assertEqual(final["status"], "no_evidence")
        answer.assert_not_called()

    def test_entities_present_in_sources_or_common_are_allowed(self):
        argentine = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=3, title="Ley 26.522", text="La AFSCA aplica la ley. Unión Europea y Canadá regulan.", similarity=0.8, country="Argentina")
        for question in ("¿Qué funciones tiene la AFSCA?", "¿Qué dice la ley argentina sobre la IA?",
                         "¿Cómo regula Canadá a las plataformas?", "¿Qué dice el reglamento europeo?",
                         "QUÉ ES LA LEY DE MEDIOS Y CÓMO SE APLICA"):
            self.assertEqual(run(text=question, hits=(argentine,), tokens=("Dato [1]",))[1]["status"], "answer", question)

    def test_evidence_gaps_section_does_not_trigger_the_refusal_check(self):
        answer = "### Dilema\nInformar o no [1].\n### Vacíos de evidencia\nLas fuentes no mencionan sanciones."
        self.assertEqual(run(tokens=(answer,))[1]["status"], "answer")

    def test_no_evidence_skips_the_model(self):
        _, final, answer = run(hits=(WEAK,))
        self.assertEqual(final["status"], "no_evidence")
        answer.assert_not_called()

    def test_out_of_domain(self):
        _, final, answer = run(text="Dame una receta de paella valenciana", intent="fuera_de_dominio", hits=())
        self.assertEqual(final["status"], "out_of_domain")
        answer.assert_not_called()

    def test_ambiguous(self):
        self.assertEqual(run(text="ayúdame con algo por favor", intent="ambigua", hits=())[1]["status"], "ambiguous")

    def test_strong_evidence_overrides_a_wrong_classifier(self):
        self.assertEqual(run(intent="fuera_de_dominio")[1]["status"], "answer")

    def test_greeting_and_farewell_never_call_the_model(self):
        for text, status in (("Hola", "greeting"), ("Olá, bom dia", "greeting"), ("Adiós", "farewell"), ("Goodbye", "farewell")):
            with patch("chat.pipeline.route") as router:
                final = list(pipeline.run(text, "A", [], "es"))[-1]
            self.assertEqual(final["status"], status, text)
            router.assert_not_called()

    def test_about_the_assistant(self):
        self.assertEqual(run(text="¿Qué puedes hacer exactamente tú?", intent="sobre_asistente")[1]["status"], "about")

    def test_system_failure_emits_error_event(self):
        with patch("chat.pipeline.route", side_effect=ConnectionError):
            events = list(pipeline.run("Una consulta cualquiera sobre periodismo", "A", [], "es"))
        self.assertEqual(events[-1]["type"], "error")

    def test_invalid_router_json_falls_back_to_query(self):
        client = MagicMock()
        client.chat.return_value = {"message": {"content": "no es json"}}
        with patch("chat.pipeline._client", return_value=client):
            self.assertEqual(pipeline.route("hola mundo", []), ("consulta", "hola mundo", ""))

    def test_routing_combines_both_readings(self):
        history = [pipeline.Turn("user", "x")]
        table = [
            (("consulta", "a", "a"), ("fuera_de_dominio", "b", "b"), ("consulta", "b", "b")),  # el historial confunde
            (("fuera_de_dominio", "a", "a"), ("consulta", "b", "b"), ("consulta", "b", "b")),  # solo se entiende con contexto
            (("ambigua", "a", "a"), ("consulta", "b", "b"), ("consulta", "b", "b")),  # «¿y sus consecuencias?»
            (("fuera_de_dominio", "a", "a"), ("fuera_de_dominio", "b", "b"), ("fuera_de_dominio", "b", "b")),
            (("ambigua", "a", "a"), ("ambigua", "b", "b"), ("ambigua", "b", "b")),
            # «¿qué es lo más importante que deberías saber?» dentro de una conversación sigue el tema
            (("sobre_asistente", "a", "a"), ("consulta", "b", "b"), ("consulta", "b", "b")),
            (("sobre_asistente", "a", "a"), ("sobre_asistente", "b", "b"), ("consulta", "b (x)", "b")),
        ]
        for alone, contextual, expected in table:
            # Las dos lecturas van en paralelo: cada una se reconoce por sus argumentos, no por el orden de llamada.
            def classify(text, context=None, cancel=None, intent_only=False):
                return contextual if context is not None else alone
            with patch("chat.pipeline._classify", side_effect=classify) as calls:
                self.assertEqual(pipeline.route("texto", history), expected)
            alone_call = next(c for c in calls.call_args_list if len(c.args) < 2 and c.kwargs.get("context") is None)
            self.assertTrue(alone_call.kwargs["intent_only"])  # sin historial solo hace falta la intención

    def test_explicit_questions_about_the_assistant_ignore_the_topic(self):
        with patch("chat.pipeline._classify", return_value=("sobre_asistente", "a", "a")) as classify:
            self.assertEqual(pipeline.route("¿Quién eres?", [pipeline.Turn("user", "x")])[0], "sobre_asistente")
        self.assertEqual(classify.call_count, 1)

    def test_routing_without_history_uses_a_single_call(self):
        with patch("chat.pipeline._classify", return_value=("consulta", "a", "a")) as classify:
            pipeline.route("texto", [])
        self.assertEqual(classify.call_count, 1)

    def test_answer_is_written_without_history(self):
        client = MagicMock()
        client.chat.return_value = iter([{"message": {"content": "Hola [1]"}}])
        with patch("chat.pipeline._client", return_value=client):
            list(pipeline.stream_answer("A", "pt", "Pergunta?", [HIT]))
        messages = client.chat.call_args.kwargs["messages"]
        self.assertEqual([m["role"] for m in messages], ["system", "user"])
        self.assertIn("Portuguese", messages[-1]["content"].splitlines()[-1])
        self.assertEqual(client.chat.call_args.kwargs["options"]["seed"], 42)

    def test_answer_in_wrong_language_is_translated(self):
        spanish = "### Definição\nEl uso de la inteligencia artificial para automatizar comunicados se considera una práctica necesaria [1]."
        portuguese = "### Definição\nO uso da inteligência artificial para automatizar comunicados é considerado uma prática necessária [1]."
        with patch("chat.pipeline.translate_answer", return_value=portuguese) as translate:
            events, final, _ = run(text="É ético usar IA para automatizar comunicados de imprensa?", tokens=(spanish,))
        translate.assert_called_once()
        self.assertEqual(final["content"], portuguese)
        self.assertIn({"type": "status", "stage": "translating"}, events)

    def test_answer_in_right_language_is_not_translated(self):
        with patch("chat.pipeline.translate_answer") as translate:
            final = run(tokens=("### Definición\nLa transparencia editorial exige informar a la audiencia sobre el uso de herramientas [1].",))[1]
        translate.assert_not_called()
        self.assertEqual(final["status"], "answer")

    def test_failed_translation_keeps_the_grounded_answer(self):
        spanish = "### Definição\nEl uso de la inteligencia artificial para automatizar comunicados se considera una práctica necesaria [1]."
        with patch("chat.pipeline.translate_answer", return_value="tradução sem citações"):
            final = run(text="É ético usar IA para automatizar comunicados de imprensa?", tokens=(spanish,))[1]
        self.assertEqual((final["status"], final["content"]), ("answer", spanish))

    def test_history_drops_old_citation_marks(self):
        turn = memory.compact(pipeline.Turn("assistant", "Dato [3] final."), 900)
        self.assertEqual(turn.content, "Dato final.")


def chat(client, message="¿Debo avisar a la audiencia si usé IA?", **extra):
    with patch("chat.views.pipeline.retrieval.search", return_value=[HIT]), \
         patch("chat.pipeline.route", return_value=("consulta", message, message)), \
         patch("chat.pipeline.stream_answer", return_value=iter(["Informar [1]"])):
        response = client.post(reverse("chat:api_chat"), json.dumps({"message": message, "mode": "C", **extra}), content_type="application/json")
        return [json.loads(line) for line in b"".join(response.streaming_content).decode().splitlines()]


class ApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.ana = User.objects.create_user("ana@example.com", "x")
        self.luis = User.objects.create_user("luis@example.com", "x")

    def test_guest_gets_answer_but_nothing_is_stored(self):
        events = chat(self.client)
        self.assertEqual(events[-1]["status"], "answer")
        self.assertEqual(Conversation.objects.count(), 0)
        self.assertEqual(Message.objects.count(), 0)

    def test_registered_user_conversation_is_saved_with_citations(self):
        self.client.force_login(self.ana)
        events = chat(self.client)
        conversation = Conversation.objects.get(user=self.ana)
        self.assertEqual(events[0]["id"], str(conversation.id))
        self.assertEqual(conversation.messages.count(), 2)
        answer = conversation.messages.get(role="assistant")
        self.assertEqual(answer.citations.get().page, 4)
        self.assertEqual(events[-1]["message_id"], str(answer.id))

    def test_followup_uses_same_conversation(self):
        self.client.force_login(self.ana)
        first = chat(self.client)[0]["id"]
        chat(self.client, message="¿Y qué consecuencias tiene eso?", conversation_id=first)
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(Message.objects.count(), 4)

    def test_failed_first_message_leaves_no_trace(self):
        self.client.force_login(self.ana)
        with patch("chat.pipeline.route", side_effect=ConnectionError):
            response = self.client.post(reverse("chat:api_chat"), json.dumps({"message": "Consulta de prueba sobre ética"}), content_type="application/json")
            last = json.loads(b"".join(response.streaming_content).decode().splitlines()[-1])
        self.assertEqual(last["type"], "error")
        self.assertTrue(last["conversation_removed"])
        self.assertEqual(Conversation.objects.count(), 0)

    def _other_conversation(self):
        return Conversation.objects.create(user=self.luis, title="Privada")

    def test_user_cannot_see_or_touch_another_users_conversation(self):
        conversation = self._other_conversation()
        self.client.force_login(self.ana)
        self.assertEqual(self.client.get(reverse("chat:conversation", args=[conversation.id])).status_code, 404)
        self.assertEqual(self.client.post(reverse("chat:delete", args=[conversation.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("chat:export", args=[conversation.id])).status_code, 404)
        response = self.client.post(reverse("chat:api_chat"), json.dumps({"message": "hola qué tal", "conversation_id": str(conversation.id)}), content_type="application/json")
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Conversation.objects.filter(pk=conversation.pk).exists())

    def test_guest_is_redirected_from_history_pages(self):
        conversation = self._other_conversation()
        self.assertEqual(self.client.get(reverse("chat:conversation", args=[conversation.id])).status_code, 302)

    def test_home_shows_no_history_to_guests_and_own_history_to_users(self):
        Conversation.objects.create(user=self.ana, title="Mi conversación")
        self.assertNotContains(self.client.get(reverse("chat:home")), "Mi conversación")
        self.client.force_login(self.ana)
        self.assertContains(self.client.get(reverse("chat:home")), "Mi conversación")
        self.client.force_login(self.luis)
        self.assertNotContains(self.client.get(reverse("chat:home")), "Mi conversación")

    def test_rejects_empty_and_oversized_messages(self):
        for message in ("   ", "x" * 2001):
            response = self.client.post(reverse("chat:api_chat"), json.dumps({"message": message}), content_type="application/json")
            self.assertEqual(response.status_code, 400)

    def test_export_produces_pdf(self):
        self.client.force_login(self.ana)
        chat(self.client)
        conversation = Conversation.objects.get(user=self.ana)
        response = self.client.get(reverse("chat:export", args=[conversation.id]))
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_interface_translations_are_served(self):
        self.assertContains(self.client.get(reverse("chat:home"), headers={"accept-language": "en"}), "What would you like to do today?")
        self.assertContains(self.client.get(reverse("chat:home"), headers={"accept-language": "pt-BR"}), "O que você gostaria de fazer hoje?")
        self.assertContains(self.client.get(reverse("chat:guide"), headers={"accept-language": "pt"}), "Guia de uso")


class FakeVoice:
    def __init__(self):
        self.texts = []

    def synthesize_wav(self, text, wav_file):
        self.texts.append(text)
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(22050)
        wav_file.writeframes(b"\0\0" * 100)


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




class VoiceModeTests(TestCase):
    """Modo voz: respuesta breve y hablada solo para registrados; el chat escrito no cambia."""

    def setUp(self):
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


class LanguageRequestTests(SimpleTestCase):
    """«Tradúcelo» o «ahora en inglés»: se responde en ese idioma, siempre desde los PDF."""

    def test_detects_requests_and_separates_the_included_question(self):
        cases = {
            "puedes traducir la respuesta anterior al español": ("es", ""),
            "ahora en inglés": ("en", ""),
            "agora em português": ("pt", ""),
            "Translate that into Spanish": ("es", ""),
            "traduce al español esta pregunta:\nDoes a journalist have the right to enter government premises?":
                ("es", "Does a journalist have the right to enter government premises?"),
            "What is a deepfake? Answer in Portuguese.": ("pt", "What is a deepfake?"),
            "¿Qué es un deepfake?": (None, ""),
            "¿Cómo se dice deepfake en español?": (None, ""),
        }
        for text, expected in cases.items():
            self.assertEqual(pipeline.language_request(text), expected, text)

    def _run(self, text, history):
        with patch("chat.pipeline.route", return_value=("consulta", "q", "¿Puede un periodista entrar?")) as router, \
             patch("chat.pipeline.retrieval.search", return_value=[HIT]) as search, \
             patch("chat.pipeline.stream_answer", return_value=iter(["Sí puede [1]"])) as answer:
            events = list(pipeline.run(text, "A", history, "es"))
        return events, router, search, answer

    def test_previous_question_is_answered_again_in_the_requested_language(self):
        history = [pipeline.Turn("user", "Does a journalist have the right to enter government premises?"),
                   pipeline.Turn("assistant", "Yes, with limits [1]")]
        events, router, search, answer = self._run("puedes traducir la respuesta anterior al español", history)
        self.assertEqual(events[0]["language"], "es")
        self.assertEqual(router.call_args.args[0], "Does a journalist have the right to enter government premises?")
        self.assertEqual(answer.call_args.args[1], "es")
        self.assertIn("¿Puede un periodista entrar?", search.call_args.args[0])  # pregunta en inglés: también se busca en español
        self.assertEqual(events[-1]["status"], "answer")
        self.assertTrue(events[-1]["citations"])

    def test_included_question_is_answered_in_the_requested_language(self):
        events, router, _, answer = self._run("Traduce al español:\nWhat are the limits for journalists in public buildings?", [])
        self.assertEqual(router.call_args.args[0], "What are the limits for journalists in public buildings?")
        self.assertEqual(answer.call_args.args[1], "es")

    def test_without_a_previous_answer_it_asks_what_to_translate(self):
        events, router, _, _ = self._run("ahora en inglés", [])
        self.assertEqual((events[-1]["status"], events[-1]["language"]), ("ambiguous", "en"))
        router.assert_not_called()


class InformalLanguageRequestTests(SimpleTestCase):
    def test_informal_requests_are_understood(self):
        for text, code in {"en portugues": "pt", "pásalo a inglés": "en", "y en portugués?": "pt", "inglés porfa": "en",
                           "english please": "en", "tradúcelo": "es", "translate it": "en", "traduz isso": "pt",
                           "lo quiero en portugués": "pt", "ponlo en ingles": "en", "ok ahora en español": "es"}.items():
            self.assertEqual(pipeline.language_request(text), (code, ""), text)

    def test_normal_questions_are_not_taken_as_language_requests(self):
        for text in ("¿Cómo se dice deepfake en español?", "Explica el hábeas data", "what about english newspapers and AI ethics?"):
            self.assertEqual(pipeline.language_request(text), (None, ""), text)

    def test_chained_requests_go_back_to_the_original_question(self):
        history = [pipeline.Turn("user", "Does a journalist have the right to enter government premises?"), pipeline.Turn("assistant", "Yes [1]"),
                   pipeline.Turn("user", "puedes ahora decirlo en español"), pipeline.Turn("assistant", "Sí [1]")]
        question, context, _ = pipeline._previous_question(history)
        self.assertEqual(question, "Does a journalist have the right to enter government premises?")
        self.assertEqual(context, [])


class StyleRequestTests(SimpleTestCase):
    """«Solo lo más importante», «más simple», «dame un ejemplo»: se obedece la instrucción con las mismas fuentes."""

    def test_detects_informal_instructions_about_the_previous_answer(self):
        cases = {"No, solo lo más importante.": "brief", "resúmelo": "brief", "just the key points": "brief", "o mais importante": "brief",
                 "explícalo más simple": "simple", "no entendí nada": "simple", "dame un ejemplo": "examples",
                 "más detalle porfa": "detail", "ponlo en lista": "list"}
        for text, style in cases.items():
            self.assertEqual(pipeline.style_request(text), (style, ""), text)

    def test_an_instruction_with_its_own_topic_is_a_new_question(self):
        self.assertEqual(pipeline.style_request("lo más importante de la ley de datos personales"),
                         ("brief", "lo más importante de la ley de datos personales"))
        for text in ("¿Qué es la transparencia?", "¿Puedes decirme algo sobre la Constitución Argentina?"):
            self.assertEqual(pipeline.style_request(text), (None, ""), text)

    def test_style_replaces_the_mode_format_but_keeps_the_rules(self):
        brief = prompts.answer_system("A", "es", style="brief")
        self.assertIn("most important points", brief)
        self.assertNotIn("### Definición", brief)
        self.assertIn("square brackets", brief)
        self.assertIn("most important points", prompts.answer_system("A", "es", voice=True, style="brief"))

    def test_previous_question_is_answered_again_following_the_instruction(self):
        history = [pipeline.Turn("user", "¿Puedes decirme algo sobre la Constitución Argentina?"), pipeline.Turn("assistant", "Es federal [1]")]
        with patch("chat.pipeline.route", return_value=("consulta", "q", "q")), \
             patch("chat.pipeline.retrieval.search", return_value=[HIT]) as search, \
             patch("chat.pipeline.articles.named_documents", return_value=[]), \
             patch("chat.pipeline.stream_answer", return_value=iter(["Lo esencial [1]"])) as answer:
            events = list(pipeline.run("No, solo lo más importante.", "A", history, "es"))
        # La pregunta original se responde de nuevo como primera pregunta (busca con ella, sin reescribirla).
        self.assertEqual(search.call_args.args[0], ["¿Puedes decirme algo sobre la Constitución Argentina?"])
        self.assertEqual(answer.call_args.kwargs["style"], "brief")
        self.assertEqual((events[-1]["status"], events[-1]["language"]), ("answer", "es"))


class SourceMetadataTests(SimpleTestCase):
    def test_sources_reach_the_model_with_article_type_and_country(self):
        hit = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=2, title="Constitución",
                  text="Todos los habitantes…", similarity=0.8, section="Art. 14", kind="Constitución", country="Argentina")
        message = prompts.answer_user("q", pipeline.numbered_sources([hit]), "es")
        self.assertIn('section="Art. 14" type="Constitución" country="Argentina"', message)

    def test_sources_reach_the_model_with_their_issuer(self):
        hit = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=2, title="Guía",
                  text="Hay que avisar…", similarity=0.8, kind="Guía", country="Argentina", publisher="ADEPA")
        message = prompts.answer_user("q", pipeline.numbered_sources([hit]), "es")
        self.assertIn('type="Guía" country="Argentina" issuer="ADEPA"', message)

    def test_sources_without_metadata_have_no_empty_attributes(self):
        message = prompts.answer_user("q", pipeline.numbered_sources([HIT]), "es")
        self.assertNotIn('section=""', message)

    def test_citations_shown_to_the_user_include_the_article(self):
        hit = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=2, title="Constitución",
                  text="Todos los habitantes [1]", similarity=0.8, section="Art. 14")
        _, final, _ = run(hits=(hit,), tokens=("Libertad de prensa [1]",))
        self.assertEqual(final["citations"][0]["section"], "Art. 14")


class ArticleGuardTests(SimpleTestCase):
    """Artículos y leyes que con certeza no están en el corpus: se dice sin consultar al modelo."""

    def _run(self, text, requested=None, chunks=(), unknown=()):
        with patch("chat.pipeline.route", return_value=("consulta", text, text)), \
             patch("chat.pipeline.retrieval.search", return_value=[HIT]), \
             patch("chat.pipeline.articles.unknown_laws", return_value=list(unknown)), \
             patch("chat.pipeline.articles.requested", return_value=requested), \
             patch("chat.pipeline.articles.chunks_for", return_value=list(chunks)), \
             patch("chat.pipeline.articles.named_documents", return_value=[]), \
             patch("chat.pipeline.retrieval.hits_for", side_effect=lambda found, q: list(found)), \
             patch("chat.pipeline.stream_answer", return_value=iter(["El artículo 14 protege la prensa [1]"])) as answer:
            final = list(pipeline.run(text, "A", [], "es"))[-1]
        return final, answer

    def test_missing_article_is_declared_without_calling_the_model(self):
        document = SimpleNamespace(title="Constitución de la Nación Argentina")
        final, answer = self._run("¿Qué dice el artículo 300 de la Constitución?", SimpleNamespace(article=300, documents=[document]))
        answer.assert_not_called()
        self.assertEqual(final["status"], "no_evidence")
        self.assertIn("artículo 300", final["content"])
        self.assertIn("Constitución de la Nación Argentina", final["content"])

    def test_unknown_law_is_declared_without_calling_the_model(self):
        final, answer = self._run("¿Qué establece la Ley 27.999?", unknown=["Ley 27.999"])
        answer.assert_not_called()
        self.assertIn("Ley 27.999", final["content"])

    def test_the_requested_article_goes_first_even_below_the_similarity_floor(self):
        article = Hit(chunk_id="6b19a8300828797782144c11", document_id="6b19a8300828797782144c00", page=2,
                      title="Constitución", text="Artículo 14…", similarity=0.30, section="Art. 14")
        document = SimpleNamespace(title="Constitución")
        final, answer = self._run("artículo 14 de la Constitución", SimpleNamespace(article=14, documents=[document]), [article])
        self.assertEqual(final["status"], "answer")
        self.assertEqual(answer.call_args.args[3][0].section, "Art. 14")


class CitationPromptTests(SimpleTestCase):
    """Sin un recordatorio final, el modelo copiaba la plantilla del modo B («**Resumen:** what happened.») sin [n]."""

    def test_every_format_template_shows_citation_markers(self):
        for mode in ("A", "B", "C"):
            self.assertIn("[n]", prompts.answer_system(mode, "es"), mode)

    def test_user_message_always_ends_with_the_citation_reminder(self):
        for style in (None, "brief"):
            message = prompts.answer_user("q", [(1, "Doc", 1, "texto")], "es", style)
            self.assertIn("like [2]", message.rsplit("</sources>", 1)[1])

    def test_repair_prompt_forbids_new_information(self):
        system = prompts.CITE_SYSTEM.format(sentinel=prompts.NO_EVIDENCE)
        self.assertIn("Do not add information", system)
        self.assertIn("Delete every sentence", system)
        self.assertIn("<draft>\nborrador\n</draft>", prompts.cite_user("borrador", [(1, "Doc", 1, "texto")]))


class RefusalCleanupTests(SimpleTestCase):
    def test_disguised_refusal_after_an_empty_first_section_is_no_evidence(self):
        # Caso real («¿Qué es el periodismo de soluciones?»): «Definición» solo tenía «[5]» y la negativa
        # venía en la segunda sección, con una frase que no decía «no contiene».
        tokens = ("### Definición\n[5]\n\n### Explicación\nLa información disponible se centra exclusivamente en "
                  "la sostenibilidad económica del periodismo [5].",)
        _, final, _ = run(hits=(HIT,) * 5, tokens=tokens)
        self.assertEqual(final["status"], "no_evidence")

    def test_an_empty_first_section_is_no_evidence_whatever_follows(self):
        # Segundo caso real: «Los textos disponibles se centran en…» tras una «Definición» vacía.
        for tokens in ("### Definición\n\n### Explicación\nLos textos disponibles se centran en la sostenibilidad [2].",
                       "### Definición\n[1]\n### Explicación\nSe habla de la sostenibilidad económica del periodismo [2]."):
            _, final, _ = run(hits=(HIT, HIT), tokens=(tokens,))
            self.assertEqual(final["status"], "no_evidence", tokens)

    def test_mode_b_case_titles_are_not_mistaken_for_an_empty_section(self):
        answer = "### Caso 1: Datos de audiencias\n**Resumen:** Un medio debe respetar las pautas [1].\n**Aspecto ético:** Privacidad [1]."
        self.assertFalse(pipeline.looks_like_refusal(answer))

    def test_a_citation_without_a_statement_does_not_count(self):
        answer, used = pipeline.validate_answer("### Definición\n[2]\n\n### Explicación\nTexto [1].", 3)
        self.assertEqual(used, {1})
        self.assertNotIn("[2]", answer)

    def test_grounded_answer_that_opens_with_a_refusal_is_kept_without_that_sentence(self):
        tokens = ("### Definition\nThe sources do not contain information regarding whether it can be published.\n\n"
                  "### Explanation\n* Publishing requires consent [1].\n* There are public interest exceptions [2].",)
        _, final, _ = run(hits=(HIT, HIT), tokens=tokens)
        self.assertEqual(final["status"], "answer")
        self.assertNotIn("do not contain", final["content"])
        self.assertNotIn("Definition", final["content"])

    def test_a_refusal_with_a_single_citation_is_still_no_evidence(self):
        _, final, _ = run(tokens=("Los documentos no mencionan este tema, solo hablan de otra cosa [1].",))
        self.assertEqual(final["status"], "no_evidence")

    def test_short_instructions_keep_the_conversation_language(self):
        history = [pipeline.Turn("user", "¿Se puede publicar la vida privada?"), pipeline.Turn("assistant", "Con consentimiento [1]")]
        with patch("chat.pipeline.route", return_value=("consulta", "q", "q")), \
             patch("chat.pipeline.retrieval.search", return_value=[HIT]), \
             patch("chat.pipeline.stream_answer", return_value=iter(["Lo esencial es el consentimiento [1]"])):
            events = list(pipeline.run("solo dejame lo mas importante", "A", history, "es"))
        self.assertEqual(events[0]["language"], "es")


class LongRequestChainTests(TestCase):
    def setUp(self):
        cache.clear()
        self.ana = User.objects.create_user("ana@example.com", "x")

    def test_original_question_is_found_after_many_chained_requests(self):
        self.client.force_login(self.ana)
        conversation = Conversation.objects.create(user=self.ana, title="t")
        pairs = [("¿Se puede publicar la vida privada de una persona?", "es"), ("en ingles", "en"), ("en portugues", "pt"),
                 ("solo dejame lo mas importante", "pt"), ("más simple", "pt")]
        for question, language in pairs:
            Message.objects.create(conversation=conversation, role="user", content=question, language=language)
            Message.objects.create(conversation=conversation, role="assistant", content="Respuesta [1]", status="answer", language=language)
        with patch("chat.views.pipeline.retrieval.search", return_value=[HIT]) as search, \
             patch("chat.pipeline.route", return_value=("consulta", "q", "q")), \
             patch("chat.pipeline.stream_answer", return_value=iter(["Con consentimiento [1]"])):
            response = self.client.post(reverse("chat:api_chat"), json.dumps({"message": "ahora en español", "conversation_id": str(conversation.id)}),
                                        content_type="application/json")
            events = [json.loads(line) for line in b"".join(response.streaming_content).decode().splitlines()]
        self.assertEqual(search.call_args.args[0], ["¿Se puede publicar la vida privada de una persona?"])
        self.assertEqual((events[-1]["status"], events[-1]["language"]), ("answer", "es"))


class InstructionChainTests(SimpleTestCase):
    def test_instruction_language(self):
        for text, fallback, expected in (("Just leave me the most important part.", "es", "en"),
                                         ("solo dejame lo mas importante", "pt", "es"),
                                         ("só me deixa o mais importante", "es", "pt"),
                                         ("resúmelo", "pt", "pt")):
            self.assertEqual(pipeline._instruction_language(text, fallback), expected, text)

    def test_language_request_keeps_the_previous_format_instruction(self):
        history = [pipeline.Turn("user", "¿Qué es lo más importante de la Constitución argentina?"), pipeline.Turn("assistant", "Es federal [1]"),
                   pipeline.Turn("user", "Just leave me the most important part."), pipeline.Turn("assistant", "Federal [1]")]
        with patch("chat.pipeline.route", return_value=("consulta", "q", "q")), \
             patch("chat.pipeline.retrieval.search", return_value=[HIT]) as search, \
             patch("chat.pipeline.articles.named_documents", return_value=[]), \
             patch("chat.pipeline.stream_answer", return_value=iter(["Federal republic [1]"])) as answer:
            events = list(pipeline.run("ponlo en ingles a eso", "A", history, "es"))
        self.assertEqual(search.call_args.args[0], ["¿Qué es lo más importante de la Constitución argentina?"])
        self.assertEqual((answer.call_args.args[1], answer.call_args.kwargs["style"]), ("en", "brief"))
        self.assertEqual(events[-1]["status"], "answer")

    def test_refusal_with_identify_is_detected(self):
        self.assertTrue(pipeline.looks_like_refusal('The provided sources do not identify a single "most important" part.'))


class TranslatePreviousAnswerTests(SimpleTestCase):
    CITES = [{"number": 2, "chunk_id": 1, "title": "Constitución", "page": 5, "similarity": 0.6, "quote": "q"},
             {"number": 5, "chunk_id": 1, "title": "Normas", "page": 3, "similarity": 0.65, "quote": "q"}]

    def _history(self):
        return [pipeline.Turn("user", "Necesito saber sobre la Constitución Argentina."), pipeline.Turn("assistant", "Es federal [2]", self.CITES[:1]),
                pipeline.Turn("user", "puedes darme lo mas importante"),
                pipeline.Turn("assistant", "- Es una república federal [2].\n- Protege la prensa [5].", self.CITES)]

    def test_language_request_translates_the_last_answer_with_its_citations(self):
        with patch("chat.pipeline.translate_answer", return_value="- It is a federal republic [2].\n- It protects the press [5].") as translate, \
             patch("chat.pipeline.route") as router:
            events = list(pipeline.run("ahora en ingles", "A", self._history(), "es"))
        final = events[-1]
        self.assertEqual((final["status"], final["language"]), ("answer", "en"))
        self.assertEqual([c["number"] for c in final["citations"]], [2, 5])
        self.assertIn("- Es una república federal [2].", translate.call_args.args[0])  # traduce lo último que se ve
        router.assert_not_called()

    def test_unreliable_translation_falls_back_to_answering_again(self):
        with patch("chat.pipeline.translate_answer", return_value="Sin citas en español"), \
             patch("chat.pipeline.route", return_value=("consulta", "q", "q")), \
             patch("chat.pipeline.retrieval.search", return_value=[HIT]) as search, \
             patch("chat.pipeline.articles.named_documents", return_value=[]), \
             patch("chat.pipeline.stream_answer", return_value=iter(["A federal republic [1]"])):
            events = list(pipeline.run("ahora en ingles", "A", self._history(), "es"))
        search.assert_called()  # se vuelve a responder la pregunta, buscando en los PDF
        self.assertEqual(events[-1]["status"], "answer")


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


class SocialTests(SimpleTestCase):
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


class WindowBudgetTests(SimpleTestCase):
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
        from .views import _user_history
        turns = _user_history(conversation)
        self.assertEqual([(t.role, t.status) for t in turns], [("user", ""), ("assistant", "answer"), ("user", ""), ("assistant", "social")])

    def test_guest_history_keeps_the_status_of_each_answer(self):
        from .views import _parse_guest_history
        turns = _parse_guest_history([{"role": "user", "content": "hola"}, {"role": "assistant", "content": "Un chiste", "status": "social"},
                                      {"role": "assistant", "content": "x", "status": "inventado"}])
        self.assertEqual([t.status for t in turns], ["", "social", ""])


class ApiEdgeCaseTests(TestCase):
    """Bloque C de la rúbrica: entradas extremas y caída del modelo responden con mensajes amables, sin trazas."""

    INTERNALS = ("Traceback", 'File "', "site-packages", "Exception", "Error:", "127.0.0.1", "\\chat\\", "/chat/pipeline")

    def setUp(self):
        cache.clear()

    def _post(self, payload):
        return self.client.post(reverse("chat:api_chat"), json.dumps(payload), content_type="application/json")

    @override_settings(OLLAMA_HOST="http://127.0.0.1:9", OLLAMA_TIMEOUT=3)
    def test_llm_down_gives_a_friendly_error_without_internals(self):
        import numpy as np

        from corpus import retrieval
        from corpus.models import Chunk, Document

        document = Document.objects.create(title="Doc", sha256="e" * 64, status=Document.Status.READY, pages=1)
        Chunk.objects.create(document=document, page=1, order=0, text="La transparencia exige informar.", bboxes=[],
                             embedding=np.ones(4, dtype=np.float32).tobytes())
        retrieval.invalidate()
        with patch("corpus.embeddings.device", return_value="cpu"):  # nadie escucha en el puerto 9: Ollama caído de verdad
            body = b"".join(self._post({"message": "¿Debo avisar a la audiencia si una nota se escribió con IA?"}).streaming_content).decode()
        retrieval.invalidate()
        final = json.loads(body.splitlines()[-1])
        self.assertEqual((final["type"], final["content"]), ("error", texts.RESPONSES["error"]["es"]))
        for marker in self.INTERNALS:
            self.assertNotIn(marker, body)

    def test_non_text_messages_are_rejected(self):
        for message in (None, 123, ["hola"], {"texto": "hola"}):
            response = self._post({"message": message})
            self.assertEqual(response.status_code, 400, message)
            self.assertEqual(set(response.json()), {"error"})

    def test_length_limit_is_inclusive_and_the_error_is_readable(self):
        self.assertEqual(chat(self.client, message="x" * 2000)[-1]["status"], "answer")
        response = self._post({"message": "x" * 2001})
        self.assertEqual(response.status_code, 400)
        self.assertIn("2000", response.json()["error"])

    def test_emojis_markup_and_control_characters_are_answered_normally(self):
        events = chat(self.client, message="🤖🤔 ¿la IA puede firmar notas? 📰✍️ <script>alert(1)</script> \u0000 ñ ç ü")
        self.assertEqual(events[-1]["status"], "answer")


class ApiErrorTests(TestCase):
    def setUp(self):
        self.ana = User.objects.create_user("ana@example.com", "x")
        self.conversation = Conversation.objects.create(user=self.ana, title="t")

    def test_interface_calls_get_401_json_instead_of_a_redirect(self):
        for url in (reverse("chat:rename", args=[self.conversation.id]), reverse("chat:delete", args=[self.conversation.id]),
                    reverse("chat:feedback", args=["0" * 24])):
            response = self.client.post(url, "{}", content_type="application/json")
            self.assertEqual((response.status_code, response.json()), (401, {"error": "auth"}), url)

    def test_pages_still_redirect_to_the_login(self):
        self.assertEqual(self.client.get(reverse("chat:conversation", args=[self.conversation.id])).status_code, 302)

    def test_invalid_json_is_400(self):
        self.client.force_login(self.ana)
        message = Message.objects.create(conversation=self.conversation, role="assistant", content="x")
        response = self.client.post(reverse("chat:feedback", args=[message.id]), "no es json", content_type="application/json")
        self.assertEqual((response.status_code, response.json()), (400, {"error": "valor"}))
        self.assertEqual(self.client.post(reverse("chat:api_chat"), "no es json", content_type="application/json").status_code, 400)

    def test_an_invalid_or_foreign_conversation_is_a_404_the_user_can_read(self):
        self.client.force_login(self.ana)
        foreign = Conversation.objects.create(user=get_user_model().objects.create_user("beto", password="x"), title="t")
        for conversation_id in ("no-es-uuid", str(foreign.pk)):
            response = self.client.post(reverse("chat:api_chat"), json.dumps({"message": "hola", "conversation_id": conversation_id}),
                                        content_type="application/json")
            self.assertEqual(response.status_code, 404, conversation_id)
            self.assertIn("Nueva consulta", response.json()["error"])  # una frase, no un código interno

    def test_unreadable_json_in_the_chat_is_explained(self):
        response = self.client.post(reverse("chat:api_chat"), "no es json", content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Recarga la página", response.json()["error"])

    @override_settings(DEBUG=False)
    def test_unknown_api_routes_answer_json_404(self):
        response = self.client.get("/api/no-existe/")
        self.assertEqual((response.status_code, response.json()), (404, {"error": "not_found"}))

    def test_missing_csrf_is_json_403(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.ana)
        response = client.post(reverse("chat:rename", args=[self.conversation.id]), json.dumps({"title": "x"}), content_type="application/json")
        self.assertEqual((response.status_code, response.json()), (403, {"error": "csrf"}))


class OrdinalReferenceTests(SimpleTestCase):
    def test_a_reference_to_a_point_keeps_the_message_as_a_new_question(self):
        for text in ("explícame más el segundo punto", "make the second point shorter", "resume o terceiro ponto"):
            style, question = pipeline.style_request(text)
            self.assertTrue(style, text)
            self.assertEqual(question, text, text)
        self.assertEqual(pipeline.style_request("hazlo más corto"), ("brief", ""))


class ParallelRoutingTests(SimpleTestCase):
    """Se busca mientras se clasifica, y la evidencia fuerte ahorra el clasificador (también en los seguimientos)."""

    def _run(self, text, hits, route_result=("consulta", None, "")):
        route_result = (route_result[0], route_result[1] or text, route_result[2])
        timings = {}
        with patch("chat.pipeline.route", return_value=route_result) as router, \
             patch("chat.pipeline.retrieval.search", return_value=list(hits)) as search, \
             patch("chat.pipeline.stream_answer", return_value=iter(["Informar [1]"])):
            events = list(pipeline.run(text, "A", [], "es", timings=timings))
        return events, timings, router, search

    def test_strong_spanish_evidence_skips_the_classifier(self):
        events, timings, _, search = self._run("¿Debo avisar a la audiencia si usé inteligencia artificial?", [HIT])
        self.assertEqual(timings["classifier"], "skipped")
        self.assertNotIn("classify_ms", timings)
        search.assert_called_once()
        self.assertEqual(events[-1]["status"], "answer")

    def test_weak_evidence_waits_for_the_classifier_that_ran_in_parallel(self):
        events, timings, router, _ = self._run("Dame una receta de paella valenciana", [WEAK], ("fuera_de_dominio", None, ""))
        router.assert_called_once()
        self.assertEqual(timings["classifier"], "parallel")
        self.assertIn("classify_ms", timings)
        self.assertEqual(events[-1]["status"], "out_of_domain")

    def test_questions_about_the_assistant_always_go_through_the_classifier(self):
        events, timings, router, _ = self._run("¿Qué puedes hacer exactamente tú?", [HIT], ("sobre_asistente", None, ""))
        router.assert_called_once()
        self.assertEqual(events[-1]["status"], "about")

    def test_other_languages_wait_for_the_translation_and_search_again(self):
        _, timings, _, search = self._run("Can journalists publish leaked private data?", [HIT],
                                          ("consulta", None, "¿Pueden los periodistas publicar datos privados filtrados?"))
        self.assertEqual(timings["classifier"], "parallel")
        self.assertEqual(search.call_count, 2)
        self.assertEqual(search.call_args.args[0][1], "¿Pueden los periodistas publicar datos privados filtrados?")

    def _followup(self, hits, route_result=("consulta", "riesgos de los deepfakes", "")):
        timings = {}
        history = [pipeline.Turn("user", "¿Qué es un deepfake?"), pipeline.Turn("assistant", "Un video falso [1].", status="answer")]
        with patch("chat.pipeline.route", return_value=route_result) as router, \
             patch("chat.pipeline.retrieval.search", return_value=list(hits)) as search, \
             patch("chat.pipeline.stream_answer", return_value=iter(["Riesgos [1]"])):
            events = list(pipeline.run("¿y sus riesgos?", "A", history, "es", timings=timings))
        return events, timings, router, search

    def test_followup_with_strong_evidence_searches_with_the_previous_question_and_skips_the_classifier(self):
        # Antes se esperaba al clasificador (~2,5 s en la GPU) solo para reescribir «¿y sus riesgos?».
        events, timings, _, search = self._followup([HIT])
        self.assertEqual(timings["classifier"], "skipped")
        search.assert_called_once()
        self.assertEqual(search.call_args.args[0], ["¿y sus riesgos?", "¿Qué es un deepfake? ¿y sus riesgos?"])
        self.assertEqual(events[-1]["status"], "answer")

    def test_followup_with_weak_evidence_waits_for_the_rewrite_and_searches_again(self):
        events, timings, router, search = self._followup([WEAK])
        self.assertEqual(router.call_args.args[1][0].content, "¿Qué es un deepfake?")  # el historial llega al router
        self.assertEqual(timings["classifier"], "parallel")
        self.assertEqual(search.call_count, 2)
        self.assertEqual(search.call_args.args[0], ["riesgos de los deepfakes"])

    def test_a_cancelled_classifier_never_calls_the_model(self):
        cancel = __import__("threading").Event()
        cancel.set()
        with patch("chat.pipeline.route") as router, self.assertRaises(pipeline.Cancelled):
            pipeline._timed_route("texto", [], "es", cancel)
        router.assert_not_called()

    def test_cancelling_closes_the_streaming_request(self):
        cancel = __import__("threading").Event()

        class Stream:
            closed = False

            def __iter__(self):
                yield {"message": {"content": '{"intent":'}}
                cancel.set()
                yield {"message": {"content": '"consulta"}'}}

            def close(self):
                Stream.closed = True

        with self.assertRaises(pipeline.Cancelled):
            pipeline._collect(Stream(), cancel)
        self.assertTrue(Stream.closed)


@override_settings(OLLAMA_NUM_CTX=4096)
class ContextBudgetTests(SimpleTestCase):
    def _hits(self, n, chars=1150):  # un fragmento real (180 palabras) ocupa unos 1150 caracteres
        text = ("La transparencia exige informar a la audiencia. " * 40)[:chars]
        return [Hit(chunk_id=str(i).zfill(24), document_id="0" * 24, page=i, title="Documento", text=text, similarity=0.8 - i / 100)
                for i in range(n)]

    def test_everything_fits_with_a_short_output(self):
        plan = budget.plan_answer("A", "es", "¿Pregunta?", self._hits(6), True, 350, 1800)
        self.assertEqual((len(plan.hits), plan.num_predict, plan.adjustments), (6, 350, []))
        self.assertGreater(plan.history_budget, 0)

    def test_output_shrinks_before_any_source_is_dropped(self):
        plan = budget.plan_answer("A", "es", "¿Pregunta?", self._hits(6), True, 1400, 1800, style="detail")
        self.assertEqual(len(plan.hits), 6)
        self.assertLess(plan.num_predict, 1400)
        self.assertGreaterEqual(plan.num_predict, 600)
        estimate = plan.prompt_tokens + plan.num_predict + budget.MIN_HISTORY + budget.MARGIN
        self.assertLessEqual(estimate, 4096)

    def test_weakest_sources_are_dropped_only_as_a_last_resort(self):
        plan = budget.plan_answer("A", "es", "¿Pregunta?", self._hits(6, chars=1800), True, 1000, 1800)
        self.assertGreaterEqual(len(plan.hits), budget.MIN_SOURCES)
        self.assertLess(len(plan.hits), 6)
        self.assertEqual([h.page for h in plan.hits], list(range(len(plan.hits))))  # se quitan las últimas (más débiles)
        self.assertTrue(any("fuentes" in a for a in plan.adjustments))

    def test_fit_output_warns_instead_of_silently_overflowing(self):
        messages = [{"role": "user", "content": "x" * 14000}]  # ~4000 tokens estimados
        with self.assertLogs("chat.budget", level="ERROR"):
            self.assertEqual(budget.fit_output(messages, 900, "prueba"), budget.MIN_OUTPUT)

    def test_every_model_call_keeps_the_model_loaded(self):
        client = MagicMock()
        client.chat.return_value = iter([{"message": {"content": "Hola [1]"}}])
        with patch("chat.pipeline._client", return_value=client), override_settings(OLLAMA_KEEP_ALIVE=-1):
            list(pipeline.stream_answer("A", "es", "¿Pregunta?", [HIT]))
        self.assertEqual(client.chat.call_args.kwargs["keep_alive"], -1)
        self.assertEqual(client.chat.call_args.kwargs["options"]["num_ctx"], 4096)


@override_settings(ALLOWED_HOSTS=["testserver"])
class TimingsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.ana = User.objects.create_user("ana@example.com", "x")

    def test_answer_stores_the_breakdown_and_a_metric(self):
        self.client.force_login(self.ana)
        events = chat(self.client)
        answer = Message.objects.get(role="assistant")
        for key in ("first_token_ms", "total_ms"):  # embedding_ms y search_ms: SearchTests (aquí la búsqueda es simulada)
            self.assertIsInstance(answer.timings.get(key), int, key)
        self.assertIn(answer.timings["classifier"], {"skipped", "parallel"})
        self.assertIn("context", answer.timings)
        self.assertEqual(answer.latency_ms, answer.timings["total_ms"])
        self.assertEqual(events[-1]["timings"]["total_ms"], answer.latency_ms)
        metric = PipelineMetric.objects.get()
        self.assertEqual((metric.status, metric.message_id, metric.total_ms, metric.authenticated), ("answer", answer.id, answer.latency_ms, True))

    def test_guests_get_metrics_without_storing_their_text(self):
        chat(self.client)
        self.assertEqual(Message.objects.count(), 0)
        metric = PipelineMetric.objects.get()
        self.assertFalse(metric.authenticated)
        self.assertNotIn("audiencia", json.dumps(metric.timings, ensure_ascii=False))

    def test_a_guest_can_rate_an_answer_through_its_anonymous_metric(self):
        events = chat(self.client)
        rating_id = events[-1]["rating_id"]
        url = reverse("chat:guest_feedback", args=[rating_id])
        self.assertEqual(self.client.post(url, json.dumps({"value": -1}), content_type="application/json").json(), {"feedback": -1})
        self.assertEqual(PipelineMetric.objects.get().feedback, -1)
        self.client.post(url, json.dumps({"value": 0}), content_type="application/json")  # quitar la valoración
        self.assertIsNone(PipelineMetric.objects.get().feedback)

    def test_guest_rating_cannot_touch_a_registered_users_metric(self):
        self.client.force_login(self.ana)
        events = chat(self.client)
        self.assertNotIn("rating_id", events[-1])  # el registrado valora su mensaje, no la métrica
        self.client.logout()
        metric = PipelineMetric.objects.get()
        response = self.client.post(reverse("chat:guest_feedback", args=[metric.pk]), json.dumps({"value": 1}),
                                    content_type="application/json")
        self.assertEqual(response.status_code, 404)
        self.assertIsNone(PipelineMetric.objects.get().feedback)

    def test_metricas_command_summarizes_the_stages(self):
        chat(self.client)
        from io import StringIO

        from django.core.management import call_command

        out = StringIO()
        call_command("metricas", stdout=out)
        self.assertIn("total_ms", out.getvalue())
        self.assertIn("1 consultas", out.getvalue())


class FrameworkSectionTests(SimpleTestCase):
    """El dilema nombra el marco normativo desde los metadatos de lo citado, no desde lo que recuerde el modelo."""
    LAW = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=3,
              title="Ley 25.326 de Protección de los Datos Personales", text="El tratamiento requiere consentimiento.",
              similarity=0.8, section="Art. 5", kind="Ley", country="Argentina", publisher="Congreso de la Nación Argentina")
    GUIDE = Hit(chunk_id="6b19a8300828797782144c99", document_id="6b19a8300828797782144c01", page=2,
                title="Guía para el uso de la IA en los medios argentinos", text="Hay que avisar a la audiencia.",
                similarity=0.7, kind="Guía", country="Argentina", publisher="ADEPA")
    DILEMMA = ("### Dilema\nPrivacidad frente a interés público [1].\n### Principios en tensión\n- Consentimiento [1].\n"
               "- Transparencia [2].\n### Alternativas y consecuencias\n- **Publicar:** expone al titular [1].\n"
               "### Vacíos de evidencia\nLas fuentes no tratan a funcionarios públicos.")

    def test_lists_cited_documents_with_type_publisher_country_and_article_before_the_gaps(self):
        answer = pipeline.with_framework(self.DILEMMA, "es", [self.LAW, self.GUIDE, self.LAW], {1, 2, 3})
        framework = answer.split("### Marco de referencia\n")[1].split("### Vacíos de evidencia")[0]
        self.assertEqual(framework.strip().splitlines(), [
            "- Ley 25.326 de Protección de los Datos Personales (ley, Congreso de la Nación Argentina, Argentina, Art. 5) [1][3]",
            "- Guía para el uso de la IA en los medios argentinos (guía, ADEPA, Argentina) [2]",
        ])
        self.assertTrue(answer.rstrip().endswith("funcionarios públicos."))

    def test_only_documents_actually_cited_are_listed_in_the_answer_language(self):
        answer = pipeline.with_framework("### Dilemma\nPrivacy versus public interest [2].", "en", [self.LAW, self.GUIDE], {2})
        self.assertIn("### Reference framework\n- Guía para el uso de la IA en los medios argentinos (guide, ADEPA, Argentina) [2]", answer)
        self.assertNotIn("25.326", answer)

    def test_dilemma_answers_get_the_framework_and_other_modes_do_not(self):
        tokens = (self.DILEMMA,)
        dilemma = run(mode="C", hits=(self.LAW, self.GUIDE), tokens=tokens)[1]
        concept = run(mode="A", hits=(self.LAW, self.GUIDE), tokens=("### Definición\nRequiere consentimiento [1].",))[1]
        self.assertEqual(dilemma["status"], "answer")
        self.assertIn("### Marco de referencia", dilemma["content"])
        self.assertNotIn("Marco de referencia", concept["content"])

    def test_spoken_dilemmas_do_not_read_out_the_list_of_documents(self):
        with patch("chat.pipeline.route", return_value=("consulta", "q", "q")), \
             patch("chat.pipeline.retrieval.search", return_value=[self.LAW, self.GUIDE]), \
             patch("chat.pipeline.stream_answer", return_value=iter([self.DILEMMA])):
            final = list(pipeline.run("¿Puedo publicar datos de salud de un funcionario?", "C", [], "es", voice=True))[-1]
        self.assertEqual(final["status"], "answer")
        self.assertNotIn("Marco de referencia", final["content"])


class DocumentCoverageTests(SimpleTestCase):
    """Brechas de la auditoría DilemaBot: premisas falsas, comparaciones, ambigüedad y siglas."""

    LAW = SimpleNamespace(pk="6b19a8300828797782144c00")  # el documento de HIT

    def _hit(self, number: int, document: str, similarity: float, kind: str = "", title: str = "Doc") -> Hit:
        return Hit(chunk_id=f"6b19a83008287977821{number:05d}", document_id=document, page=1, title=title,
                   text="texto", similarity=similarity, kind=kind)

    def _run(self, text, tokens, named):
        with patch("chat.pipeline.route", return_value=("consulta", text, text)), \
             patch("chat.pipeline.retrieval.search", return_value=[HIT, HIT]), \
             patch("chat.pipeline.articles.named_documents", return_value=named), \
             patch("chat.pipeline.stream_answer", return_value=iter([tokens])):
            return list(pipeline.run(text, "A", [], "es"))[-1]

    def test_correcting_the_premise_about_a_named_document_is_an_answer(self):
        # Caso real: «¿Por qué la Ley 25.326 prohíbe a los periodistas usar IA?». El modelo lo corrige citando la
        # ley, y antes esa corrección se tomaba por una negativa y el usuario veía «no tengo información».
        tokens = ("### Definición\nLos documentos no mencionan ninguna prohibición de usar IA en la Ley 25.326 [1].\n\n"
                  "### Explicación\n* La ley regula el tratamiento de datos personales [2].")
        final = self._run("¿Por qué la ley de datos personales prohíbe usar IA?", tokens, [self.LAW])
        self.assertEqual(final["status"], "answer")
        self.assertIn("ninguna prohibición", final["content"])
        # Sin nombrar un documento del corpus, la misma frase sigue siendo una negativa.
        self.assertEqual(self._run("¿Por qué prohíben usar IA?", tokens, [])["status"], "no_evidence")

    def test_denying_that_a_case_exists_is_a_refusal(self):
        # Caso real: «¿Qué resolvió el caso del diario El Faro Austral…?» respondía con estado «answer».
        answer = ("### Definición\nNo se menciona ningún caso relacionado con el diario El Faro Austral [5].\n\n"
                  "### Explicación\n- Otro medio demandó a una empresa [1].")
        self.assertTrue(pipeline.looks_like_refusal(answer))
        self.assertTrue(pipeline.looks_like_refusal("No hay ningún caso sobre ese diario en los textos [1]."))
        self.assertFalse(pipeline.looks_like_refusal("La ley no establece penas de prisión para los periodistas [1]."))

    def test_shouted_words_or_code_are_not_acronyms(self):
        self.assertIsNone(pipeline.missing_entity("¿Qué dice la Ley 25.326 sobre el consentimiento? DROP TABLE chunks", [HIT]))
        self.assertEqual(pipeline.missing_entity("¿Cómo etiqueta la BBC el contenido hecho con IA?", [HIT]), "BBC")

    def test_a_comparison_spreads_the_sources_across_documents(self):
        own = [self._hit(i, "a" * 24, 0.8) for i in range(6)]
        other = [self._hit(10 + i, "b" * 24, 0.6) for i in range(2)]
        weak = self._hit(20, "c" * 24, 0.45)  # por debajo de RAG_MIN_SIMILARITY: no es evidencia por sí misma
        with patch("chat.pipeline.retrieval.search", return_value=own + other + [weak]):
            hits = pipeline.cover_documents(own, ["q"], [], True, {})
        documents = [hit.document_id for hit in hits]
        self.assertEqual(documents.count("a" * 24), pipeline.MAX_PER_DOCUMENT)
        self.assertEqual(documents.count("b" * 24), 2)
        self.assertNotIn("c" * 24, documents)

    def test_a_named_document_missing_from_the_hits_is_searched_inside_it(self):
        found = self._hit(30, "d" * 24, 0.5)
        with patch("chat.pipeline.retrieval.search", return_value=[found]) as search:
            hits = pipeline.cover_documents([HIT], ["q"], [SimpleNamespace(pk="d" * 24)], False, {})
        self.assertEqual(search.call_args.kwargs["documents"], {"d" * 24})
        self.assertEqual(hits, [found, HIT])  # el documento nombrado va primero

    def test_a_generic_law_states_which_law_was_assumed(self):
        law = self._hit(40, "e" * 24, 0.7, kind="Ley", title="Ley 11.723 de Propiedad Intelectual")
        guide = self._hit(41, "f" * 24, 0.7, kind="Guía", title="Guía")
        note = pipeline.assumed_law("¿Qué dice la ley sobre publicar fotos sin permiso?", "es", [law, guide], {1, 2})
        self.assertIn("«Ley 11.723 de Propiedad Intelectual»", note)
        self.assertNotIn("Guía", note)
        self.assertIsNone(pipeline.assumed_law("¿Qué es la transparencia?", "es", [law], {1}))
        self.assertIsNone(pipeline.assumed_law("¿Qué dice la ley sobre esto?", "es", [guide], {1}))

    def test_other_laws_among_the_sources_are_offered_as_readings_before_the_answer(self):
        law = self._hit(40, "e" * 24, 0.7, kind="Ley", title="Ley 11.723 de Propiedad Intelectual")
        data = self._hit(42, "a" * 24, 0.6, kind="Ley", title="Ley 25.326 de Protección de los Datos Personales")
        note = pipeline.assumed_law("¿Qué dice la ley sobre publicar fotos sin permiso?", "es", [law, data], {1})
        self.assertEqual(note, "«La ley» puede referirse a más de una norma del corpus. Respondo según «Ley 11.723 de "
                               "Propiedad Intelectual», que es donde se trata el tema; también podría tratarse de «Ley 25.326 "
                               "de Protección de los Datos Personales». ¿Te refieres a alguna de ellas?")


class SuggestionTests(SimpleTestCase):
    """Las sugerencias de seguimiento salen de las fuentes de cada respuesta, no de una lista fija por modo."""

    LAW = {"title": "Ley 25.326 de Protección de los Datos Personales", "section": "Arts. 4–5"}
    CONSTITUTION = {"title": "Constitución de la Nación Argentina", "section": "Art. 43"}
    REPORT = {"title": "Inteligencia artificial y medios argentinos 2026: adopción, gobernanza y sostenibilidad", "section": ""}

    def test_two_cited_documents_suggest_the_article_and_a_comparison(self):
        items = texts.suggestions("A", "es", [self.LAW, self.CONSTITUTION])
        self.assertEqual([i["label"] for i in items], ["Más sobre el art. 4 de Ley 25.326", "Comparar Ley 25.326 y Constitución",
                                                         "Buscar casos sobre este concepto", "Terminar conversación"])
        # El título completo entre «» deja que la búsqueda encuentre exactamente ese documento.
        self.assertIn("«Ley 25.326 de Protección de los Datos Personales»", items[0]["prompt"])
        self.assertEqual(items[2]["mode"], "B")

    def test_a_document_without_articles_suggests_going_deeper_and_other_documents(self):
        labels = [i["label"] for i in texts.suggestions("C", "en", [self.REPORT])]
        self.assertEqual(labels, ["Go deeper into Inteligencia artificial y medios…", "What do other documents say?",
                                  "Find similar cases", "End conversation"])

    def test_without_sources_only_the_next_mode_and_the_end_remain(self):
        self.assertEqual([i["mode"] for i in texts.suggestions("B", "pt")], ["C", "B"])


class ReferencedDocumentsTests(TestCase):
    """«Compara esa postura con el otro manual que mencionaste»: la referencia se resuelve con lo citado antes."""

    def setUp(self):
        from corpus.models import Document
        ready = Document.Status.READY
        self.law = Document.objects.create(title="Ley 11.723", sha256="a" * 64, status=ready, pages=1)
        self.media = Document.objects.create(title="Ley 26.522", sha256="b" * 64, status=ready, pages=1)
        self.other = Document.objects.create(title="Guía ADEPA", sha256="c" * 64, status=ready, pages=1)

    def _history(self, content="Hay tensión [1]. Y protección del menor [2]."):
        citations = [{"number": 1, "chunk_id": None, "title": "Ley 11.723", "page": 4},
                     {"number": 2, "chunk_id": None, "title": "Ley 26.522", "page": 107},
                     {"number": 3, "chunk_id": None, "title": "Guía ADEPA", "page": 2}]
        return [memory.Turn("user", "¿Qué dilema plantea publicar la foto de un detenido?"),
                memory.Turn("assistant", content, citations, "answer")]

    def test_a_back_reference_points_to_the_documents_cited_before(self):
        documents, _ = pipeline.referenced_documents("Compara esa postura con el otro manual que mencionaste", self._history(), True)
        self.assertEqual(documents, [self.law, self.media])  # la guía estaba entre las fuentes, pero no se citó

    def test_without_a_back_reference_nothing_is_assumed(self):
        self.assertEqual(pipeline.referenced_documents("¿Y si es menor de edad?", self._history(), False), ([], []))
        self.assertEqual(pipeline.referenced_documents("Compara esa postura con el otro manual que mencionaste", [], True), ([], []))

    def test_the_answer_compares_the_referenced_documents_and_says_which_it_took(self):
        hits = [Hit(chunk_id="6b19a8300828797782144c98", document_id=str(self.law.pk), page=4, title="Ley 11.723",
                    text="El retrato no puede ponerse en el comercio sin consentimiento.", similarity=0.45),
                Hit(chunk_id="6b19a8300828797782144c99", document_id=str(self.media.pk), page=107, title="Ley 26.522",
                    text="Hay que proteger al niño de material perjudicial.", similarity=0.46)]
        question = "Compara esa postura con el otro manual que mencionaste"
        with patch("chat.pipeline.route", return_value=("consulta", "¿Cómo se compara con el otro manual?", "")), \
             patch("chat.pipeline.retrieval.search", return_value=hits), \
             patch("chat.pipeline.articles.named_documents", return_value=[]), \
             patch("chat.pipeline.stream_answer", return_value=iter(("La Ley 11.723 exige consentimiento [1]; la 26.522 protege al menor [2].",))) as answer:
            final = list(pipeline.run(question, "A", self._history(), "es"))[-1]
        # Similitud 0,45-0,46: por debajo del umbral general, pero son los documentos que el usuario señala.
        self.assertEqual(final["status"], "answer")
        self.assertTrue(final["content"].startswith("*Tomo los documentos que cité antes: «Ley 11.723» y «Ley 26.522».*"))
        self.assertIn("Ley 11.723; Ley 26.522", answer.call_args.args[2])
        self.assertIn(prompts.COMPARE_DOCUMENTS.strip(), answer.call_args.args[2])


class QueryLogPrivacyTests(SimpleTestCase):
    """Rúbrica 9.1: el log del servidor no guarda lo que escribe el usuario salvo que se active a propósito."""

    def test_the_question_text_stays_out_of_the_log_by_default(self):
        secret = "¿Puedo publicar los datos de salud de Juana Pérez?"
        with self.assertLogs("chat.pipeline", level="INFO") as logs:
            run(text=secret)
        self.assertFalse(any("Juana" in line for line in logs.output))
        self.assertTrue(any(f"<{len(secret)} caracteres>" in line for line in logs.output))

    @override_settings(LOG_QUERY_TEXT=True)
    def test_it_can_be_enabled_for_local_debugging(self):
        with self.assertLogs("chat.pipeline", level="INFO") as logs:
            run(text="¿Qué dice la ley sobre la transparencia?")
        self.assertTrue(any("transparencia" in line for line in logs.output))
