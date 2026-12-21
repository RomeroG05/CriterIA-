"""Flujo de una consulta: clasificación, búsqueda, compuertas de evidencia, documentos nombrados y respuesta."""
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from corpus.retrieval import Hit

from chat import budget, memory, pipeline, prompts, texts
from chat.models import Message, PipelineMetric
from .base import HIT, PipelineTestCase, User, WEAK, chat, run


class FirstTurnQueryTests(PipelineTestCase):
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


@override_settings(RAG_MIN_SIMILARITY=0.5, RAG_STRONG_SIMILARITY=0.62)
class FlowTests(PipelineTestCase):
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
        final = run(text="ayúdame con algo por favor", intent="ambigua", hits=())[1]
        self.assertEqual(final["status"], "ambiguous")
        # Rúbrica 3.3: se ofrecen las lecturas posibles como botones, una por modo, en lugar de solo pedir más datos.
        self.assertEqual([s["mode"] for s in final["suggestions"]], ["A", "B", "C"])
        self.assertTrue(all(s["prompt"].endswith("?") for s in final["suggestions"]))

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


class ParallelRoutingTests(PipelineTestCase):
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
class ContextBudgetTests(PipelineTestCase):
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


class RefusalCleanupTests(PipelineTestCase):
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
        # Pregunta y respuesta en inglés: lo que se prueba es la limpieza, no la traducción (que llamaría al modelo).
        tokens = ("### Definition\nThe sources do not contain information regarding whether it can be published.\n\n"
                  "### Explanation\n* Publishing requires consent [1].\n* There are public interest exceptions [2].",)
        with patch("chat.pipeline.translate_answer") as translate:
            _, final, _ = run("Can a newspaper publish a photo of a minor without consent?", hits=(HIT, HIT), tokens=tokens)
        translate.assert_not_called()
        self.assertEqual(final["status"], "answer")
        self.assertEqual(final["language"], "en")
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


class ArticleGuardTests(PipelineTestCase):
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


class DocumentCoverageTests(PipelineTestCase):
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


class DocumentChoiceTests(PipelineTestCase):
    """Rúbrica 4.3: si el nombre corresponde a documentos de varios países y la pregunta no dice cuál, se pregunta."""

    def test_two_constitutions_are_offered_without_calling_the_model(self):
        options = [SimpleNamespace(title="Constitución de la Nación Argentina", country="Argentina"),
                   SimpleNamespace(title="Constitución de la República del Ecuador", country="Ecuador")]
        with patch("chat.pipeline.articles.document_choices", return_value=options):
            events, final, answer = run("¿Qué dice la Constitución sobre la libertad de prensa?")
        self.assertEqual(final["status"], "ambiguous")
        self.assertIn("«Constitución de la Nación Argentina» o «Constitución de la República del Ecuador»", final["content"])
        # Un botón por documento, que repite la pregunta diciendo de qué país.
        self.assertEqual([s["label"] for s in final["suggestions"]], ["Constitución (Argentina)", "Constitución (Ecuador)"])
        self.assertEqual(final["suggestions"][1]["prompt"], "¿Qué dice la Constitución sobre la libertad de prensa? (Ecuador)")
        answer.assert_not_called()

    def test_an_acronym_that_names_a_retrieved_document_is_not_missing(self):
        loc = SimpleNamespace(pk=HIT.document_id, aliases=("ley de comunicación", "LOC"), country="Ecuador")
        with patch("corpus.directory.entries", return_value=[loc]):
            self.assertIsNone(pipeline.missing_entity("¿Qué dice la LOC sobre la censura previa?", [HIT]))
            self.assertEqual(pipeline.missing_entity("¿Qué dice la LOPDP sobre la censura previa?", [HIT]), "LOPDP")

    def test_a_country_of_the_corpus_that_is_not_in_the_fixed_list_is_still_checked(self):
        honduras = SimpleNamespace(pk="y", aliases=(), country="Honduras")
        with patch("corpus.directory.entries", return_value=[honduras]):
            self.assertEqual(pipeline.missing_entity("¿Qué dice la ley de Honduras sobre la prensa?", [HIT]), "honduras")
            self.assertTrue(pipeline.mentions("honduras", Hit(chunk_id="x", document_id="y", page=1, title="Ley", text="t",
                                                                similarity=0.8, country="Honduras")))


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


class FrameworkSectionTests(PipelineTestCase):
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


class SuggestionTests(PipelineTestCase):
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

    def test_two_long_titles_do_not_overflow_the_comparison_button(self):
        guide = {"title": "Guía para el uso de la IA en los medios de comunicación: recomendaciones de ADEPA", "section": ""}
        items = texts.suggestions("C", "es", [guide, self.REPORT])
        self.assertEqual(items[1]["label"], "Comparar ambos documentos")
        self.assertIn("«Inteligencia artificial y medios argentinos 2026", items[1]["prompt"])  # la pregunta sí los nombra
        self.assertTrue(all(len(i["label"]) <= 48 for i in items))

    def test_without_sources_only_the_next_mode_and_the_end_remain(self):
        self.assertEqual([i["mode"] for i in texts.suggestions("B", "pt")], ["C", "B"])


class SourceMetadataTests(PipelineTestCase):
    def test_each_source_reaches_the_interface_with_its_document_type_and_country(self):
        hit = Hit(chunk_id="6b19a8300828797782144c98", document_id="6b19a8300828797782144c00", page=2, title="Guía",
                  text="Hay que avisar…", similarity=0.8, kind="Guía", country="Argentina", publisher="ADEPA")
        source = pipeline._source_dict(1, hit)
        self.assertEqual({k: source[k] for k in ("document", "kind", "kind_code", "country", "publisher")},
                         {"document": "6b19a8300828797782144c00", "kind": "Guía", "kind_code": "guia", "country": "Argentina",
                          "publisher": "ADEPA"})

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


class OrdinalReferenceTests(PipelineTestCase):
    def test_a_reference_to_a_point_keeps_the_message_as_a_new_question(self):
        for text in ("explícame más el segundo punto", "make the second point shorter", "resume o terceiro ponto"):
            style, question = pipeline.style_request(text)
            self.assertTrue(style, text)
            self.assertEqual(question, text, text)
        self.assertEqual(pipeline.style_request("hazlo más corto"), ("brief", ""))


class QueryLogPrivacyTests(PipelineTestCase):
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
