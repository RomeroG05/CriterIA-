from types import SimpleNamespace

import numpy as np
from django.conf import settings
from django.test import SimpleTestCase, TestCase, override_settings

from criteria import mongo

from . import citations, ingest, retrieval
from .models import Chunk, Document


def _word(text, y0=100.0, line=(0, 0)):
    return ingest.Word(10, y0, 20, y0 + 10, text, line)


class IngestTests(SimpleTestCase):
    def test_fix_word_composes_loose_latex_accents(self):
        self.assertEqual(ingest.fix_word("Introducci´on"), "Introducción")
        self.assertEqual(ingest.fix_word("T´ıtulo"), "Título")
        self.assertEqual(ingest.fix_word("ma˜nana"), "mañana")

    def test_fix_word_expands_ligatures_and_line_separators(self):
        self.assertEqual(ingest.fix_word("artiﬁcial"), "artificial")
        self.assertEqual(ingest.fix_word("cancelada\u2028Si"), "cancelada Si")

    def test_join_hyphenated_across_lines_only(self):
        words = [_word("AU-", line=(0, 0)), _word("TORIDAD", line=(0, 1)), _word("con-", line=(0, 1)), _word("ducción", line=(0, 2)),
                 _word("Art.", line=(0, 2)), _word("1º)–", line=(0, 2)), _word("Quedan", line=(0, 3)), _word("anti-", line=(0, 3)), _word("Trump", line=(0, 4))]
        texts = [w.text for w in ingest.join_hyphenated(words)]
        self.assertEqual(texts, ["AUTORIDAD", "", "conducción", "", "Art.", "1º)–", "Quedan", "anti-", "Trump"])

    def test_pick_title_rejects_junk_metadata(self):
        page = "Estatuto del Periodista Profesional (Ley 12.908) Art. 1"
        self.assertEqual(ingest.pick_title("Microsoft Word - Documento2", page, "corpus/7_trabajo_periodistico.pdf"), "Trabajo periodistico")
        self.assertEqual(ingest.pick_title("access_to_information_model_law", page, "x/1 constitucion.pdf"), "Constitucion")
        self.assertEqual(ingest.pick_title("Estatuto del Periodista Profesional", page, "x/a.pdf"), "Estatuto del Periodista Profesional")
        self.assertEqual(ingest.pick_title("Informe anual de ventas", page, "x/guia-ia.pdf"), "Guia ia")

    def test_garbled_accents_in_the_filename_take_the_spelling_of_the_first_page(self):
        page = "Noramas argentinas ejercicio periodístico Tipo de Medio"
        title = ingest.pick_title("", page, "corpus/Normas_argentinas_ejercicio_periodiüstico.pdf")
        self.assertEqual(title, "Normas argentinas ejercicio periodístico")  # «Normas» es ASCII: no se toca
        self.assertEqual(ingest.pick_title("", "otro texto", "x/periodiüstico.pdf"), "Periodiüstico")  # sin parecido, se deja

    def test_split_words_overlaps_and_covers_everything(self):
        words = [_word(f"w{i}") for i in range(500)]
        parts = ingest.split_words(words, 180, 40)
        self.assertGreater(len(parts), 2)
        self.assertEqual(parts[0][0].text, "w0")
        self.assertEqual(parts[-1][-1].text, "w499")
        self.assertIn(parts[0][-1].text, [w.text for w in parts[1]])

    def test_split_words_prefers_sentence_end(self):
        words = [_word(f"w{i}.") if i == 169 else _word(f"w{i}") for i in range(400)]
        self.assertEqual(ingest.split_words(words, 180, 40)[0][-1].text, "w169.")

    def test_repeated_margins_are_removed_but_body_stays(self):
        pages = []
        for number in range(6):
            pages.append(([_word("Revista", 10, (0, 0)), _word("Ética", 10, (0, 0)), _word("cuerpo", 400, (1, 0)),
                           _word(str(number), 780, (2, 0))], 800.0))
        cleaned = ingest.strip_repeated_margins(pages)
        self.assertEqual([[w.text for w in page] for page in cleaned], [["cuerpo"]] * 6)


class SearchTests(TestCase):
    def setUp(self):
        retrieval.invalidate()
        document = Document.objects.create(title="Doc", sha256="a" * 64, status=Document.Status.READY, pages=3)
        vectors = {"deepfake electoral manipulado": [1, 0, 0], "privacidad de las fuentes": [0, 1, 0], "receta": [0, 0, 1]}
        for order, (text, vector) in enumerate(vectors.items()):
            Chunk.objects.create(document=document, page=order + 1, order=order, text=text, bboxes=[],
                                 embedding=np.array(vector, dtype=np.float32).tobytes())

    def _search(self, vector):
        retrieval.invalidate()
        target = "corpus.retrieval.embed_queries"
        from unittest.mock import patch

        with patch(target, return_value=np.array([vector], dtype=np.float32)):
            return retrieval.search("deepfake")

    @override_settings(RAG_KEEP_SIMILARITY=0.4)
    def test_returns_only_chunks_above_similarity_floor(self):
        hits = self._search([1, 0, 0])
        self.assertEqual([hit.text for hit in hits], ["deepfake electoral manipulado"])
        self.assertAlmostEqual(hits[0].similarity, 1.0)

    @override_settings(RAG_KEEP_SIMILARITY=0.4)
    def test_several_phrasings_keep_the_best_similarity(self):
        retrieval.invalidate()
        from unittest.mock import patch

        with patch("corpus.retrieval.embed_queries", return_value=np.array([[0, 1, 0], [1, 0, 0]], dtype=np.float32)):
            hits = retrieval.search(["consent", "consentimiento"])
        self.assertEqual({hit.text for hit in hits}, {"deepfake electoral manipulado", "privacidad de las fuentes"})

    @override_settings(RAG_INDEX_CHECK_SECONDS=0)
    def test_index_rebuilds_when_the_corpus_version_changes(self):
        first = retrieval.get_index()
        self.assertIs(first, retrieval.get_index())  # misma versión: no se reconstruye ni se cuenta nada
        mongo.bump_corpus_version()  # lo que hacen la indexación y el borrado de un documento
        self.assertIsNot(first, retrieval.get_index())

    def test_deleting_a_document_invalidates_the_index(self):
        first = retrieval.get_index()
        Document.objects.get().delete()
        self.assertIsNone(retrieval.get_index())
        self.assertIsNotNone(first)

    def test_search_reports_embedding_and_search_times(self):
        timings = {}
        from unittest.mock import patch

        with patch("corpus.retrieval.embed_queries", return_value=np.array([[1, 0, 0]], dtype=np.float32)):
            retrieval.search("deepfake", timings=timings)
        self.assertEqual(set(timings) & {"embedding_ms", "search_ms"}, {"embedding_ms", "search_ms"})
        self.assertIsInstance(timings["search_ms"], int)


class CitationTests(SimpleTestCase):
    def _doc(self, **extra):
        data = dict(title="Ética <IA>", authors="Pérez, A.; Lima, B.", year=2024, publisher="UTPL", doi="10.1/x", url="")
        return SimpleNamespace(**{**data, **extra})

    def test_apa_uses_real_metadata_and_escapes_html(self):
        apa = citations.build(self._doc(), 34, "es")["styles"][0]["html"]
        self.assertIn("Pérez, A., &amp; Lima, B. (2024)", apa)
        self.assertIn("&lt;IA&gt;", apa)
        self.assertIn("https://doi.org/10.1/x", apa)

    def test_missing_year_is_not_invented(self):
        built = citations.build(self._doc(year=None), 2, "en")
        self.assertIn("n.d.", built["styles"][0]["html"])
        self.assertTrue(built["incomplete"])

    def test_in_text_includes_page(self):
        self.assertEqual(citations.in_text(self._doc(), 34, "es"), "(Pérez & Lima, 2024, p. 34)")


class EmbeddingCacheTests(TestCase):
    def setUp(self):
        from . import embeddings

        self.embeddings = embeddings
        embeddings._memory.clear()

    def _vector(self, *values):
        return np.array([values], dtype=np.float32)

    def test_repeated_question_is_computed_once_then_served_from_memory(self):
        from unittest.mock import patch

        with patch("corpus.embeddings.embed_texts", return_value=self._vector(1, 0, 0)) as compute:
            stats = {}
            first = self.embeddings.embed_queries(["¿Qué es un deepfake?"], stats)
            self.assertEqual(stats["embedding_computed"], 1)
            again = self.embeddings.embed_queries(["  ¿Qué es   un deepfake? "], stats)  # mismos espacios normalizados
        compute.assert_called_once()
        self.assertEqual(stats["embedding_cache_memory"], 1)
        np.testing.assert_array_equal(first, again)

    def test_vectors_persist_in_mongodb_for_other_processes(self):
        from unittest.mock import patch

        with patch("corpus.embeddings.embed_texts", return_value=self._vector(0, 1, 0)):
            self.embeddings.embed_queries(["consentimiento informado"])
        self.embeddings._memory.clear()  # como si fuera otro proceso
        stats = {}
        with patch("corpus.embeddings.embed_texts") as compute:
            vector = self.embeddings.embed_queries(["consentimiento informado"], stats)
        compute.assert_not_called()
        self.assertEqual(stats["embedding_cache_mongo"], 1)
        np.testing.assert_array_equal(vector, self._vector(0, 1, 0))
        stored = mongo.collection(mongo.EMBEDDING_CACHE).find_one({"_id": self.embeddings.cache_key("consentimiento informado")})
        self.assertEqual((stored["model"], stored["dims"]), (settings.OLLAMA_EMBED_MODEL, 3))

    def test_key_depends_on_the_model(self):
        key = self.embeddings.cache_key("texto")
        with override_settings(OLLAMA_EMBED_MODEL="otro-modelo"):
            self.assertNotEqual(key, self.embeddings.cache_key("texto"))


class EmbeddingDeviceTests(SimpleTestCase):
    def _device(self, vram, choice="auto"):
        from unittest.mock import patch

        from . import embeddings

        embeddings.device.cache_clear()
        try:
            with override_settings(OLLAMA_EMBED_DEVICE=choice, OLLAMA_EMBED_GPU_MIN_VRAM_MB=8192), \
                 patch("corpus.embeddings.total_vram_mb", return_value=vram):
                return embeddings.device(), embeddings._options()
        finally:
            embeddings.device.cache_clear()

    def test_auto_keeps_embeddings_on_cpu_when_vram_is_tight(self):
        self.assertEqual(self._device(6141), ("cpu", {"num_gpu": 0}))
        self.assertEqual(self._device(None), ("cpu", {"num_gpu": 0}))

    def test_auto_uses_the_gpu_with_enough_vram(self):
        self.assertEqual(self._device(12288), ("gpu", {}))

    def test_explicit_choice_wins(self):
        self.assertEqual(self._device(4096, "gpu")[0], "gpu")
        self.assertEqual(self._device(24576, "cpu")[0], "cpu")


class TitleFromFilenameTests(SimpleTestCase):
    def test_windows_and_posix_paths_give_the_file_name(self):
        for path in (r"C:\Users\ana\media\corpus\03_guia_etica_ia.pdf", "/home/ana/media/corpus/03_guia_etica_ia.pdf"):
            self.assertEqual(ingest.pick_title("", "texto", path), "Guia etica ia", path)
