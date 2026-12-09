from types import SimpleNamespace

import numpy as np
from django.conf import settings
from django.test import SimpleTestCase, TestCase, override_settings

from criteria import mongo

from . import articles, citations, ingest, retrieval, sections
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

    def test_filenames_garbled_by_a_zip_are_repaired(self):
        garbled = "Normas argentinas ejercicio periodi╠üstico.pdf"  # UTF-8 leído como cp437 al descomprimir
        self.assertEqual(ingest.repair_filename(garbled), "Normas argentinas ejercicio periodístico.pdf")
        self.assertEqual(ingest.pick_title("", "texto", "corpus/" + garbled), "Normas argentinas ejercicio periodístico")
        for correct in ("periodístico.pdf", "ley11723.pdf", "guía (1).pdf"):
            self.assertEqual(ingest.repair_filename(correct), correct)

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

    @override_settings(RAG_KEEP_SIMILARITY=0.4)
    def test_hits_carry_article_and_document_metadata(self):
        Document.objects.filter(title="Doc").update(kind=Document.Kind.LAW, country="Argentina")
        Chunk.objects.filter(order=0).update(section="Art. 14")
        hit = self._search([1, 0, 0])[0]
        self.assertEqual((hit.section, hit.kind, hit.country), ("Art. 14", "Ley", "Argentina"))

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


class SectionTests(SimpleTestCase):
    """Formatos reales de los PDF del corpus."""

    def test_detects_every_heading_style_in_the_corpus(self):
        samples = {
            "ARTÍCULO 14.- Todos los habitantes de la Nación gozan": [14],  # Constitución
            "Art. 2º)– Se consideran periodistas profesionales": [2],  # Estatuto del Periodista
            "Artículo 1º A los efectos de la presente Ley": [1],  # Ley 11.723
            "De la venta Artículo 51 El autor o sus derechohabientes": [51],  # Ley 11.723, sin ordinal
            "ARTICULO 5° — (Consentimiento). 1. El tratamiento": [5],  # Ley 25.326
            "NOTA artículo 40 La realización de audiencias públicas": [40],  # notas de la Ley 26.522
        }
        for text, expected in samples.items():
            self.assertEqual([n for _, n in sections.headings(text)], expected, text)

    def test_mentions_inside_the_text_are_not_headings(self):
        for text in ("inscriptos según el Art. 2 y otorga el carnet", "organizar el fichero (Art. 11; ▪ y otros)",
                     "lo previsto en el artículo 14 de la Constitución", "Artículo 43 (tercer párrafo): protege"):
            self.assertEqual(sections.headings(text), [], text)

    def test_chunks_inherit_the_article_they_start_in(self):
        texts = ["ARTÍCULO 1.- La Nación adopta… ARTÍCULO 2.- El Gobierno federal",
                 "sostiene el culto católico apostólico romano.",
                 "ARTÍCULO 3.- Las autoridades… ARTÍCULO 4.- El Gobierno Federal provee"]
        self.assertEqual(sections.assign(texts), ["Arts. 1–2", "Art. 2", "Arts. 3–4"])

    def test_documents_without_articles_have_no_section(self):
        self.assertEqual(sections.assign(["Informe sobre el uso de IA", "en medios argentinos"]), ["", ""])

    def test_restarted_numbering_is_not_shown_as_a_backwards_range(self):
        self.assertEqual(sections.label([166, 1, 2]), "Arts. 166, 1, 2")

    def test_annex_opens_its_own_section_instead_of_inheriting_the_last_article(self):
        # Disposición 2/2023: el anexo con las recomendaciones no es el «Art. 4» (comuníquese) que lo precede.
        texts = ["ARTÍCULO 1° - Apruébanse las Recomendaciones que como ANEXO I (DI-2023-61676487) forma parte "
                 "integrante. ARTÍCULO 4° - Comuníquese y archívese.",
                 "extraídos de la edición web de Boletín Oficial) ANEXO I Recomendaciones para una IA fiable 1. Contexto",
                 "Explicabilidad: permite entender cómo se llegó al resultado.",
                 "DI-2023-61676487-APN-SSTI#JGM ANEXO II DI-2023-61679227-APN-SSTI#JGM"]
        self.assertEqual(sections.assign(texts), ["Arts. 1–4", "Art. 4 · Anexo I", "Anexo I", "Anexo I · Anexo II"])

    def test_annex_with_its_own_articles_is_named_with_them(self):
        # Ley 26.522: el decreto reglamentario anexo vuelve a numerar desde el artículo 1.
        texts = ["ARTICULO 166.- Comuníquese. — FERNANDEZ DE KIRCHNER. ANEXO I ARTICULO 1°.- Sin reglamentar. "
                 "ARTICULO 2°.- Sin reglamentar.",
                 "las licencias se otorgarán por concurso."]
        self.assertEqual(sections.assign(texts), ["Art. 166 · Anexo I, Arts. 1–2", "Anexo I, Art. 2"])

    def test_annex_mentions_inside_the_text_are_not_headings(self):
        for text in ("que como ANEXO I (DI-2023-61676487-APN-SSTI#JGM) forma parte", "Apruébase como ANEXO II el esquema",
                     "del ANEXO de la Resolución de la Asamblea General", "CONCLUSIONES ANEXOS INTRODUCCIÓN"):
            self.assertEqual(sections.annexes(text), [], text)

    def test_annex_articles_are_not_the_law_articles(self):
        self.assertEqual(articles.section_numbers("Art. 166 · Anexo I, Arts. 1–2"), {166})
        self.assertEqual(articles.section_numbers("Anexo I, Art. 2"), set())


class ArticleLookupTests(TestCase):
    def setUp(self):
        self.constitution = Document.objects.create(title="Constitución de la Nación Argentina", sha256="c" * 64,
                                                    kind=Document.Kind.CONSTITUTION, status=Document.Status.READY)
        self.law = Document.objects.create(title="Ley 25.326 de Protección de los Datos Personales", sha256="d" * 64,
                                           kind=Document.Kind.LAW, status=Document.Status.READY)
        for document, sections_ in ((self.constitution, ["Arts. 1–2", "Arts. 12–14", "Art. 14"]), (self.law, ["Arts. 4–5"])):
            for order, section in enumerate(sections_):
                Chunk.objects.create(document=document, page=1, order=order, text="t", section=section, bboxes=[], embedding=b"")

    def test_reads_article_and_law_in_every_language(self):
        cases = {
            "¿Qué dice el artículo 14 de la Constitución?": (14, [self.constitution]),
            "¿Qué establece el art. 5 de la Ley 25.326?": (5, [self.law]),
            "What does article 5 of law 25326 say?": (5, [self.law]),
            "O que diz o artigo 14 da Constituição?": (14, [self.constitution]),
        }
        for text, (article, documents) in cases.items():
            asked = articles.requested(text)
            self.assertEqual((asked.article, asked.documents), (article, documents), text)

    def test_an_article_without_a_named_law_is_left_to_the_normal_search(self):
        self.assertIsNone(articles.requested("¿Qué dice el artículo 5?"))
        self.assertIsNone(articles.requested("¿Qué dice la Constitución sobre la prensa?"))

    def test_finds_the_chunks_of_the_article_most_specific_first(self):
        chunks = articles.chunks_for(articles.requested("artículo 14 de la Constitución"))
        self.assertEqual([c.section for c in chunks], ["Art. 14", "Arts. 12–14"])

    def test_an_article_the_corpus_does_not_have_returns_nothing(self):
        self.assertEqual(articles.chunks_for(articles.requested("artículo 300 de la Constitución")), [])

    def test_section_ranges(self):
        self.assertEqual(articles.section_numbers("Arts. 3–5"), {3, 4, 5})
        self.assertEqual(articles.section_numbers("Arts. 166, 1, 2"), {166, 1, 2})

    def test_unknown_laws_are_those_not_in_titles_nor_in_the_retrieved_text(self):
        mention = SimpleNamespace(text="según la Ley 26.032 de servicios de internet")
        self.assertEqual(articles.unknown_laws("¿Qué dice la Ley 27.999?", [mention]), ["Ley 27.999"])
        self.assertEqual(articles.unknown_laws("¿Qué dice la ley 25326?", []), [])
        self.assertEqual(articles.unknown_laws("¿Qué dice la Ley 26.032?", [mention]), [])


class IngestCommandTests(TestCase):
    def test_identical_copies_under_another_name_count_once(self):
        # Caso real: la carpeta tenía 15 PDF, siete de ellos copias exactas con otro nombre. Son 8 documentos.
        import tempfile
        from io import StringIO
        from pathlib import Path
        from unittest.mock import patch

        from django.core.management import call_command

        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as media, \
             override_settings(MEDIA_ROOT=media), \
             patch("corpus.management.commands.ingest_pdfs.index_document", return_value=1) as index:
            Path(folder, "1 ley11723.pdf").write_bytes(b"%PDF-1.4 ley")
            Path(folder, "ley11723.pdf").write_bytes(b"%PDF-1.4 ley")
            Path(folder, "guia.pdf").write_bytes(b"%PDF-1.4 guia")
            out = StringIO()
            call_command("ingest_pdfs", folder, stdout=out)
        self.assertEqual(index.call_count, 2)
        self.assertEqual(Document.objects.count(), 2)
        self.assertIn("ley11723.pdf: copia idéntica de «1 ley11723.pdf», se omite", out.getvalue())
        self.assertIn("3 PDF: 2 documentos distintos, 1 copia idéntica omitida.", out.getvalue())
