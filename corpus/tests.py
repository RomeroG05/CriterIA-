import tempfile
from types import SimpleNamespace

import pymupdf

import numpy as np
from django.conf import settings
from django.test import SimpleTestCase, TestCase, override_settings

from criteria import mongo

from . import articles, citations, countries, directory, ingest, retrieval, sections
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


def _table_pdf(path, pages):
    """PDF con una tabla dibujada con líneas: cada página es una lista de filas; la primera fila de la primera
    página es el encabezado y la tabla sigue en las demás sin repetirlo."""
    pdf = pymupdf.open()
    for rows in pages:
        page = pdf.new_page(width=600, height=800)
        top = 120
        for cells in rows:
            for column, text in enumerate(cells):
                x = 50 + column * 250
                page.draw_rect(pymupdf.Rect(x, top, x + 250, top + 40), color=(0, 0, 0), width=1)
                page.insert_text((x + 5, top + 25), text, fontsize=9)
            top += 40
        page.insert_text((50, 600), "Texto corrido de la página fuera de la tabla con suficientes palabras para un fragmento propio.", fontsize=9)
    pdf.save(path)
    pdf.close()


class TableTests(SimpleTestCase):
    def test_row_text_names_each_cell_with_its_column(self):
        self.assertEqual(ingest.row_text(["Medio", "Norma"], ["Radio", "Ley 26.522"]), "Medio: Radio; Norma: Ley 26.522")
        self.assertEqual(ingest.row_text(["Medio", "Norma"], ["Radio", ""]), "Medio: Radio")
        self.assertEqual(ingest.row_text([], ["Radio", "Ley 26.522"]), "Radio | Ley 26.522")
        self.assertEqual(ingest.row_text(["Tema", "Medios"], ["Supervisión", "Control humano."]), "Tema: Supervisión; Medios: Control humano")

    def test_tables_become_one_piece_per_row_group_and_leave_the_running_text(self):
        with tempfile.TemporaryDirectory() as folder:
            path = f"{folder}/tabla.pdf"
            _table_pdf(path, [[["Tipo de medio", "Marco regulatorio"], ["Radio y TV", "Ley 26.522 de medios"]],
                              [["", "y su reglamentación vigente"], ["Prensa digital", "Ley 27.078 Argentina Digital"]]])
            pieces, pages, _, blank = ingest.extract_pieces(path)
        texts = {piece.page: [p.text for p in pieces if p.page == piece.page] for piece in pieces}
        self.assertEqual((pages, blank), (2, 0))
        self.assertIn("Tipo de medio: Radio y TV; Marco regulatorio: Ley 26.522 de medios", texts[1])
        # la página 2 sigue la tabla sin encabezado: hereda las columnas y rotula la fila partida
        self.assertIn("Tipo de medio: Radio y TV (sigue); Marco regulatorio: y su reglamentación vigente. "
                      "Tipo de medio: Prensa digital; Marco regulatorio: Ley 27.078 Argentina Digital", texts[2])
        running = [t for t in texts[1] if t.startswith("Texto corrido")]
        self.assertEqual(len(running), 1)
        self.assertNotIn("26.522", running[0])
        # la tabla está arriba del texto corrido: va antes, para heredar el artículo en que aparece
        self.assertEqual(texts[1][-1], running[0])

    def test_a_label_column_without_header_keeps_the_other_column_names(self):
        with tempfile.TemporaryDirectory() as folder:
            path = f"{folder}/minimos.pdf"
            _table_pdf(path, [[["", "Radio"], ["Área de más de 600.000 habitantes", "16 horas"]]])
            pieces, *_ = ingest.extract_pieces(path)
        self.assertIn("Área de más de 600.000 habitantes; Radio: 16 horas", [p.text for p in pieces])

    def test_a_table_of_contents_is_not_a_data_table(self):
        with tempfile.TemporaryDirectory() as folder:
            path = f"{folder}/indice.pdf"
            _table_pdf(path, [[["Capítulo", "Página"], ["Disposiciones generales ..........", "4"], ["Autoridad ..........", "9"]]])
            pieces, *_ = ingest.extract_pieces(path)
        self.assertFalse(any("Capítulo:" in piece.text for piece in pieces))

    @override_settings(CHUNK_WORDS=20, CHUNK_OVERLAP=5)
    def test_long_rows_are_split_and_each_part_keeps_the_row_name(self):
        table = ingest.Table((0, 0, 100, 100), ["Medio", "Control"], [(["Radio", " ".join(f"p{i}" for i in range(50))], (0, 0, 100, 50))])
        pieces = ingest.table_pieces(1, [table], 100, 100)
        self.assertGreater(len(pieces), 2)
        self.assertTrue(pieces[0].text.startswith("Medio: Radio; Control: p0"))
        self.assertTrue(all(p.text.startswith("Medio: Radio (sigue): ") for p in pieces[1:]))
        self.assertIn("p49", pieces[-1].text)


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
    def test_search_can_be_limited_to_some_documents(self):
        other = Document.objects.create(title="Otro", sha256="b" * 64, status=Document.Status.READY, pages=1)
        Chunk.objects.create(document=other, page=1, order=0, text="deepfake en otra norma", bboxes=[],
                             embedding=np.array([0.9, 0.1, 0], dtype=np.float32).tobytes())
        retrieval.invalidate()
        from unittest.mock import patch

        with patch("corpus.retrieval.embed_queries", return_value=np.array([[1, 0, 0]], dtype=np.float32)):
            everywhere = retrieval.search("deepfake")
            only_other = retrieval.search("deepfake", documents={str(other.pk)})
        self.assertEqual(everywhere[0].text, "deepfake electoral manipulado")  # el mejor de todo el corpus
        self.assertEqual([hit.text for hit in only_other], ["deepfake en otra norma"])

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
                                           kind=Document.Kind.LAW, status=Document.Status.READY, country="Argentina",
                                           aliases="ley de datos personales|ley de protección de datos personales")
        self.addCleanup(directory.invalidate)  # la ficha en memoria no debe pasar a la prueba siguiente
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

    def test_named_documents_are_the_ones_the_question_names_not_its_topic(self):
        cases = {
            "¿Por qué la Ley 25.326 prohíbe a los periodistas usar IA?": [self.law],
            "¿Qué dice la ley de datos personales sobre el consentimiento?": [self.law],
            "¿Qué establece la ley de la protección de los datos personales?": [self.law],  # sin artículos ni «de»
            "Does the lei de datos personales apply?": [self.law],  # «law» y «lei» valen por «ley»
            "Compara la Constitución argentina y la Ley 25.326": [self.law, self.constitution],
            "¿Qué constituye censura previa?": [],  # «constituye» no es la Constitución
            "¿Cómo se protegen los datos personales?": [],  # el tema, no la ley
        }
        for text, documents in cases.items():
            self.assertEqual(articles.named_documents(text), documents, text)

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


class RegionalCorpusTests(TestCase):
    """Rúbrica 11.2: un país nuevo entra al corpus con su PDF y una fila de metadata.csv, sin tocar código."""

    def setUp(self):
        self.addCleanup(directory.invalidate)
        ready = {"status": Document.Status.READY}
        self.argentina = Document.objects.create(title="Constitución de la Nación Argentina", sha256="1" * 64, country="Argentina",
                                                 kind=Document.Kind.CONSTITUTION, **ready)
        self.ecuador = Document.objects.create(title="Constitución de la República del Ecuador", sha256="2" * 64, country="Ecuador",
                                               kind=Document.Kind.CONSTITUTION, **ready)
        self.colombia = Document.objects.create(title="Ley 1341 de 2009: Tecnologías de la Información y las Comunicaciones",
                                                sha256="3" * 64, country="Colombia", kind=Document.Kind.LAW, year=2009, **ready)
        self.honduras = Document.objects.create(title="Ley de Transparencia y Acceso a la Información Pública", sha256="4" * 64,
                                                country="Honduras", kind=Document.Kind.LAW, aliases="ley de transparencia", **ready)
        Chunk.objects.create(document=self.ecuador, page=1, order=0, text="t", section="Art. 18", bboxes=[], embedding=b"")

    def test_two_constitutions_and_no_country_is_a_question_to_ask(self):
        named = articles.resolve("¿Qué dice la Constitución sobre la libertad de prensa?")
        self.assertEqual((named.documents, named.choices), ([], [self.argentina, self.ecuador]))
        self.assertEqual(articles.requested("¿Qué dice el artículo 18 de la Constitución?").documents, [])

    def test_the_country_in_the_question_picks_the_document(self):
        for text in ("¿Qué dice la Constitución del Ecuador sobre la prensa?", "la constitución ecuatoriana y la prensa",
                     "What does the Ecuadorian constitution say?"):
            self.assertEqual(articles.resolve(text).documents, [self.ecuador], text)
            self.assertEqual(articles.document_choices(text), [], text)
        asked = articles.requested("¿Qué dice el artículo 18 de la Constitución de Ecuador?")
        self.assertEqual([c.section for c in articles.chunks_for(asked)], ["Art. 18"])

    def test_a_category_in_quotes_is_not_ambiguous(self):
        named = articles.resolve("¿Qué dicen los documentos de tipo «Constitución» sobre la prensa?")
        self.assertEqual((named.documents, named.choices), ([self.argentina, self.ecuador], []))

    def test_law_numbers_without_thousands_dot_and_with_year(self):
        self.assertEqual(articles.named_documents("¿Qué dice la Ley 1341 de 2009 sobre internet?"), [self.colombia])
        self.assertEqual(articles.named_documents("según la ley N° 1.341"), [self.colombia])
        self.assertEqual(articles.unknown_laws("¿Qué dice la Ley 1341?", []), [])
        self.assertEqual(articles.unknown_laws("¿Y la Ley 1342 de 2009?", []), ["Ley 1342"])

    def test_aliases_and_countries_come_from_the_metadata(self):
        self.assertEqual(articles.named_documents("¿Qué exige la ley de transparencia a los medios?"), [self.honduras])
        self.assertIn(("honduras",), countries.groups())  # no está en la lista fija: sale del corpus
        self.assertEqual(countries.named_in("¿Qué dice la ley de Honduras?"), ["honduras"])
        self.assertEqual(countries.of("Ecuador"), "ecuador")

    def test_changing_the_metadata_refreshes_the_names_in_memory(self):
        self.assertEqual(articles.named_documents("¿Qué dice la ley hondureña de transparencia?"), [])
        self.honduras.aliases = "ley de transparencia|ley hondureña de transparencia"
        self.honduras.save()
        self.assertEqual(articles.named_documents("¿Qué dice la ley hondureña de transparencia?"), [self.honduras])


class IngestCommandTests(TestCase):
    def test_aliases_are_loaded_without_reindexing_and_can_be_cleared(self):
        from io import StringIO
        from pathlib import Path
        from unittest.mock import patch

        from django.core.management import call_command

        def ingest(folder, aliases):
            Path(folder, "metadata.csv").write_text(f"filename,title,aliases\nley.pdf,Ley de prueba,{aliases}\n", encoding="utf-8")
            call_command("ingest_pdfs", folder, stdout=StringIO())
            return Document.objects.get()

        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as media, \
             override_settings(MEDIA_ROOT=media), \
             patch("corpus.management.commands.ingest_pdfs.index_document", return_value=1) as index:
            Path(folder, "ley.pdf").write_bytes(b"%PDF-1.4 ley")
            ingest(folder, "ley de prueba")
            Document.objects.update(status=Document.Status.READY)
            self.assertEqual(ingest(folder, " ley corta | ley de prueba ").aliases, "ley corta|ley de prueba")
            self.assertEqual(ingest(folder, "").aliases, "")
        self.assertEqual(index.call_count, 1)  # los nombres no cambian los vectores: no se reindexa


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

    def test_missing_media_copy_is_restored_without_reindexing(self):
        # Caso real: la base de datos venía de otra máquina y media/ no existía; el visor no podía pintar páginas.
        from io import StringIO
        from pathlib import Path
        from unittest.mock import patch

        from django.core.management import call_command

        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as media, \
             override_settings(MEDIA_ROOT=media), \
             patch("corpus.management.commands.ingest_pdfs.index_document", return_value=1) as index:
            Path(folder, "12 guia.pdf").write_bytes(b"%PDF-1.4 guia")
            call_command("ingest_pdfs", folder, stdout=StringIO())
            Document.objects.update(status=Document.Status.READY)
            document = Document.objects.get()
            stored = Path(document.file.path)
            stored.unlink()
            out = StringIO()
            call_command("ingest_pdfs", folder, stdout=out)
            document.refresh_from_db()
            self.assertEqual(Path(document.file.path), stored)
            self.assertEqual(stored.read_bytes(), b"%PDF-1.4 guia")
        self.assertIn("archivo restaurado", out.getvalue())
        self.assertEqual(index.call_count, 1)


class PageImageTests(TestCase):
    def test_missing_pdf_is_a_404_not_a_server_error(self):
        from django.http import Http404
        from django.test import RequestFactory

        from .views import page_image

        with tempfile.TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            document = Document.objects.create(sha256="f" * 64, pages=3, status=Document.Status.READY)
            document.file.name = "corpus/no-esta.pdf"
            document.save()
            with self.assertRaises(Http404):
                page_image(RequestFactory().get("/"), document.pk, 1)


class DownloadCorpusTests(SimpleTestCase):
    """descargar_corpus: otro equipo arma corpus_pdfs/ desde los enlaces oficiales (criterio 8.3)."""

    def _run(self, folder, responses, *args):
        from io import StringIO
        from pathlib import Path
        from unittest.mock import patch

        from django.core.management import call_command

        def fetch(url):
            result = responses[url]
            if isinstance(result, Exception):
                raise result
            return result

        out = StringIO()
        with patch("corpus.management.commands.descargar_corpus.fetch", side_effect=fetch):
            call_command("descargar_corpus", str(folder), *args, stdout=out)
        return out.getvalue(), Path(folder)

    def _folder(self, tmp, rows, checksums=""):
        from pathlib import Path
        folder = Path(tmp)
        lines = ["filename,title,url"] + [f"{name},{name},{url}" for name, url in rows]
        (folder / "metadata.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        if checksums:
            (folder / "checksums.sha256").write_text(checksums, encoding="utf-8")
        return folder

    def test_pdfs_are_downloaded_and_checked_and_web_pages_are_listed_for_manual_saving(self):
        from corpus.management.commands.descargar_corpus import sha256
        pdf = b"%PDF-1.7 ley"
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._folder(tmp, [("ley.pdf", "https://a.gob/ley.pdf"), ("web.pdf", "https://b.gob/norma.htm"),
                                        ("caida.pdf", "https://c.gob/x.pdf"), ("reto.pdf", "")],
                                  checksums=f"{sha256(pdf)}  ley.pdf\n")
            out, folder = self._run(folder, {"https://a.gob/ley.pdf": pdf, "https://b.gob/norma.htm": b"<html>",
                                             "https://c.gob/x.pdf": OSError("timeout")})
            self.assertEqual((folder / "ley.pdf").read_bytes(), pdf)
            self.assertFalse((folder / "web.pdf").exists())  # una página HTML no se guarda como si fuera el PDF
        self.assertIn("✓ ley.pdf: idéntico al indexado por el equipo", out)
        self.assertIn("… web.pdf: abre https://b.gob/norma.htm y guárdala con «Imprimir → Guardar como PDF»", out)
        self.assertIn("✗ caida.pdf: no se pudo descargar", out)
        self.assertIn("… reto.pdf: pídelo al equipo", out)
        self.assertNotIn("Corpus completo", out)

    def test_web_pages_come_from_the_copy_published_by_the_team(self):
        from pathlib import Path

        from corpus.management.commands.descargar_corpus import sha256
        pdf = b"%PDF-1.7 norma guardada por el equipo"
        mirror = "https://github.com/equipo/repo/releases/download/corpus/web.pdf"
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "metadata.csv").write_text(
                f"filename,title,url,mirror\nweb.pdf,Norma,https://b.gob/norma.htm,{mirror}\n"
                f"otra.pdf,Otra,https://c.gob/otra.htm,https://caido.example/otra.pdf\n", encoding="utf-8")
            (folder / "checksums.sha256").write_text(f"{sha256(pdf)}  web.pdf\n", encoding="utf-8")
            out, folder = self._run(folder, {mirror: pdf, "https://caido.example/otra.pdf": OSError("404"),
                                             "https://c.gob/otra.htm": b"<html>"})
            self.assertEqual((folder / "web.pdf").read_bytes(), pdf)
        self.assertIn(f"↓ web.pdf: descargado de {mirror}", out)
        self.assertIn("✓ web.pdf: idéntico al indexado por el equipo", out)
        # Si la copia no responde, se intenta la fuente oficial; si es una página web, se pide guardarla a mano.
        self.assertIn("… otra.pdf: abre https://c.gob/otra.htm y guárdala", out)

    def test_a_copy_that_differs_from_the_indexed_one_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._folder(tmp, [("ley.pdf", "https://a.gob/ley.pdf")], checksums=f"{'0' * 64}  ley.pdf\n")
            out, _ = self._run(folder, {"https://a.gob/ley.pdf": b"%PDF-1.7 version nueva"})
        self.assertIn("≠ ley.pdf: difiere de la copia del equipo", out)

    def test_files_already_present_are_only_verified(self):
        from corpus.management.commands.descargar_corpus import sha256
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._folder(tmp, [("ley.pdf", "https://a.gob/ley.pdf")], checksums=f"{sha256(b'%PDF-x')}  ley.pdf\n")
            (folder / "ley.pdf").write_bytes(b"%PDF-x")
            out, _ = self._run(folder, {})  # sin respuestas: si intentara descargar, fallaría
        self.assertIn("✓ ley.pdf", out)
        self.assertIn("Corpus completo: 1 documentos", out)
