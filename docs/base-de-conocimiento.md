# Base de conocimiento

CriterIA responde solo con estos documentos. Este documento cubre qué contiene el corpus, de dónde sale cada documento y cómo se convierte en fragmentos consultables.

## 1. Documentos

Son los 13 documentos de la compilación «Normas argentinas de ejercicio periodístico», más la compilación misma (14 en total). Todos están procesados y se pueden consultar en la biblioteca (`/corpus/`).

| N.º | Documento | Tipo | Tipo de medio | Páginas | Fragmentos* | Origen |
|---|---|---|---|---|---|---|
| 1 | Constitución de la Nación Argentina | Constitución | General | 24 | 103 | PDF (OEA) |
| 2 | Ley 26.032: Servicio de Internet | Ley | Internet y telecomunicaciones | 1 | 2 | Página de InfoLEG guardada como PDF |
| 3 | Ley 26.522: Servicios de Comunicación Audiovisual | Ley | Radio y televisión | 226 | ~750 | PDF (UNC) |
| 4 | Ley 11.723 de Propiedad Intelectual | Ley | General | 21 | 85 | PDF (IGN) |
| 5 | Ley 27.078: Argentina Digital | Ley | Internet y telecomunicaciones | 21 | 86 | Página de InfoLEG guardada como PDF |
| 6 | Ley 25.326 de Protección de los Datos Personales | Ley | General | 15 | 49 | PDF (OEA) |
| 7 | Estatuto del Periodista Profesional (Ley 12.908) | Ley | Prensa | 16 | 56 | PDF (SiPreBA) |
| 8 | Disposición 2/2023: Recomendaciones para una IA fiable | Norma | General | 21 | 101 | Página de argentina.gob.ar guardada como PDF |
| 9 | Resolución 161/2023 (AAIP): Transparencia y Protección de Datos en IA | Norma | General | 4 | 15 | Página de argentina.gob.ar guardada como PDF |
| 10 | Inteligencia artificial y medios argentinos 2026 (ADEPA) | Informe | Prensa | 57 | ~115 | PDF (ADEPA) |
| 11 | Guía para el uso de la IA en los medios argentinos (ADEPA) | Guía | Prensa | 6 | 9 | PDF (ADEPA) |
| 12 | Política de uso de IA en Chequeado | Política | Medios digitales | 3 | 11 | Página web guardada como PDF |
| 13 | Uso e instrumentación de la IA en Todo Jujuy | Política | Medios digitales | 2 | 5 | Página web guardada como PDF |
| — | Normas argentinas de ejercicio periodístico (compilación) | Compilación | Prensa | 7 | ~8 | PDF del reto |

\* Varía levemente al reindexar. `python manage.py shell -c "from corpus.models import Document; [print(d.title, d.chunks.count()) for d in Document.objects.all()]"` da la cifra actual.

El enlace oficial de cada documento está en la columna `url` de [`corpus_pdfs/metadata.csv`](../corpus_pdfs/metadata.csv). Los PDF no están en el repositorio, por derechos de autor y por tamaño.

### Cómo obtenerlos

`python manage.py descargar_corpus` hace los pasos 1 y 2: descarga los que se publican como PDF y las copias del paso 2, compara cada uno con su huella en [`corpus_pdfs/checksums.sha256`](../corpus_pdfs/checksums.sha256) (SHA-256 de la copia que indexó el equipo) y lista los que hay que guardar a mano. Si una fuente oficial cambió el PDF, lo avisa: las páginas citadas podrían no coincidir.

1. Descarga los documentos publicados como PDF desde el enlace de `metadata.csv`.
2. Las normas publicadas solo como página web (Leyes 26.032 y 27.078, Disposición 2/2023, Resolución 161/2023) y las políticas de Chequeado y Todo Jujuy se guardaron con «Imprimir → Guardar como PDF» del navegador, con el texto íntegro y la URL en la cabecera. Cada navegador pagina distinto, así que guardarlas de nuevo cambiaría las páginas citadas: las copias exactas que indexó el equipo están publicadas en la release [`corpus-paginas-web-v1`](https://github.com/RomeroG05/CriterIA-/releases/tag/corpus-paginas-web-v1) del repositorio, y la columna `mirror` de `metadata.csv` da el enlace de cada una. Si un enlace dejara de funcionar, se guardan desde la fuente oficial como se describe arriba.
3. Nombra cada archivo como en la columna `filename` del CSV y cópialo en `corpus_pdfs/`.
4. Ejecuta `python manage.py ingest_pdfs`.

## 2. Metadatos

Cada documento tiene una fila en `corpus_pdfs/metadata.csv`:

| Columna | Uso |
|---|---|
| `filename` | Nombre exacto del PDF |
| `title` | Título con que se cita |
| `kind` | `constitucion`, `ley`, `norma`, `politica`, `guia`, `informe`, `compilacion`, `otro`. Decide el marco de referencia de los dilemas y las respuestas por tipo («¿qué dicen las leyes…?») |
| `country` | Jurisdicción. Aparece en el marco de referencia y en la compuerta de países, y agrupa la biblioteca |
| `media` | Tipo de medio que regula u orienta: General, Prensa, Radio y televisión, Internet y telecomunicaciones, Medios digitales. Se usa en los filtros de la biblioteca y de la barra lateral |
| `authors`, `year`, `publisher` | Cita completa (estilo APA) |
| `aliases` | Otros nombres con que se nombra el documento en una pregunta, separados por `\|`: `ley de medios\|ley de servicios de comunicación audiovisual`, `Chequeado`, una sigla como `LOC`. Deben nombrar el documento, no su tema («datos personales» es un tema; «ley de datos personales» es la Ley 25.326). Se comparan sin tildes, sin artículos ni preposiciones («de», «la», «los»…) y con «law»/«lei» como «ley», así que no hace falta escribir cada variante |
| `url`, `doi` | Enlace oficial de la cita |
| `mirror` | Opcional: enlace a la copia exacta indexada por el equipo cuando la fuente oficial es una página web. `descargar_corpus` la prefiere a `url` |

La clasificación de `media` es del equipo, a partir de la columna «Tipo de Medio» de la compilación y del ámbito de cada norma: conviene revisarla con el criterio del curso. Al volver a ejecutar `ingest_pdfs`, los metadatos se actualizan sin recalcular los embeddings.

## 3. Preprocesamiento

El código está en [`corpus/ingest.py`](../corpus/ingest.py) y [`corpus/sections.py`](../corpus/sections.py). Cada paso tiene pruebas en `corpus/tests.py`.

| Paso | Qué hace | Por qué |
|---|---|---|
| **Lectura por palabras** | PyMuPDF extrae cada palabra con sus coordenadas. Las páginas que son imágenes (casi sin texto) se pasan por OCR (Tesseract, español y portugués) | Las coordenadas permiten resaltar la cita exacta en el visor |
| **Limpieza de caracteres** | Recompone acentos sueltos de PDF generados con LaTeX («Introducci´on» → «Introducción»), expande ligaduras («ﬁ» → «fi») y quita separadores de línea Unicode | Sin esto, la búsqueda léxica no encuentra «Introducción» |
| **Márgenes repetidos** | Quita las líneas del 9 % superior e inferior de la página que se repiten en al menos el 30 % de las páginas (títulos de revista, nombre de la ley), y los números de página | Ruido que se colaba en todos los fragmentos |
| **Guiones de fin de línea** | Une palabras partidas entre líneas («AU-» + «TORIDAD» → «AUTORIDAD»). Respeta los guiones que no cortan una palabra («anti-Trump», «1º)–») | La palabra partida no se encuentra en la búsqueda |
| **Tablas** | Detecta las tablas con `find_tables` y escribe una línea por fila, con cada celda junto al nombre de su columna: «Tipo de Medio: 3. Radio y TV; Marco Regulatorio Principal: Ley 26.522; …». Las palabras de la tabla salen del texto corrido. Detalles en la sección 4 | Leída de corrido, una tabla mezcla las columnas y el modelo atribuye una norma al medio equivocado |
| **Segmentación** | Fragmentos de 180 palabras con 40 de solapamiento. Corta preferentemente en fin de oración (`CHUNK_WORDS`, `CHUNK_OVERLAP`) | Unidad que cabe 6 veces en la ventana del modelo. El solapamiento evita partir una idea entre dos fragmentos |
| **Artículos y anexos** | Detecta los encabezados «ARTÍCULO 14.», «Art. 5º», «ANEXO I». Cada fragmento guarda la sección en que cae («Art. 14», «Arts. 3–5», «Anexo I, Art. 2»), y un fragmento que no empieza con encabezado hereda la del anterior | Las citas nombran el artículo, y «¿qué dice el artículo 43?» trae ese artículo y no otro |
| **Embeddings** | `bge-m3` sobre «título + texto» de cada fragmento. El vector se guarda en MongoDB como bytes float32 | El título ayuda a recuperar el documento correcto cuando la pregunta lo nombra |
| **Duplicados** | Un mismo PDF con distinto nombre (mismo SHA-256) se cuenta una vez | Evita fuentes repetidas |

## 4. Tablas

Tres documentos tienen tablas de datos:

| Documento | Tablas | Contenido |
|---|---|---|
| Normas argentinas de ejercicio periodístico | 1 tabla que ocupa 6 páginas | Tipo de medio, marco regulatorio, control de contenidos y enlace |
| Informe ADEPA 2026 | 5 | Comparación medios / periodistas por tema (pp. 31, 36, 41), contenidos más resilientes y más expuestos (p. 34), listado de medios (p. 50) |
| Ley 26.522 | 1 (p. 53) | Horas mínimas de programación por área de servicio, radio y TV |

Reglas de extracción (`read_tables` y `table_pieces`):

- **El texto de cada celda sale de las palabras de la página** que caen dentro de ella, en su orden de lectura. El texto que PyMuPDF devuelve por celda desordena la puntuación («Prensa en\n.\ngeneral»).
- **Encabezado:** es la primera fila si sus celdas son cortas. Si la primera celda está vacía, esa columna rotula las filas (tabla de la Ley 26.522).
- **Tablas que siguen en la página siguiente** sin repetir el encabezado heredan las columnas de la anterior. La fila que quedó partida entre páginas se rotula con el nombre de su fila: «Tipo de Medio: 5. Periodismo Digital / Streaming (sigue); …».
- **Columnas fantasma** (vacías en toda la tabla, creadas por líneas dobles) se descartan.
- **Índices:** una «tabla» con puntos guía («Capítulo …… 4») es un índice y no se trata como tabla de datos. Es el caso de la página 4 de la Ley 26.522.
- **Filas largas:** las filas se agrupan hasta 180 palabras. Una fila más larga se parte, y cada parte repite el nombre de la fila.
- **Posición:** cada fragmento de tabla se ubica en la página donde está, para que herede el artículo en que aparece.

**Limitación conocida:** el listado de medios del informe ADEPA (p. 50) usa celdas combinadas sin líneas que las separen. Esa tabla se lee por columnas y no queda asociado cada medio con su alcance.

## 5. Agregar documentos

1. Copia el PDF en `corpus_pdfs/` y agrega su fila a `metadata.csv`, con `country` y `media`.
2. Ejecuta `python manage.py ingest_pdfs`: procesa solo los archivos nuevos.
3. Si es una ley, se reconoce sola cuando la pregunta la nombra por su número y su título lo incluye: «Ley 19.798», «ley 19798», «Ley 1341 de 2009», «Ley N° 29.733». Si se la nombra de otro modo («ley de medios», «la LOC»), escribe esos nombres en la columna `aliases` y vuelve a ejecutar `ingest_pdfs` (actualiza los metadatos sin recalcular los embeddings; el servidor los toma en unos segundos, sin reiniciarlo).
4. El país (`country`) basta para la compuerta de países: si no está en la lista fija de `corpus/countries.py`, se agrega solo. Esa lista solo hace falta para reconocer sus variantes («hondureño», «Honduras» en otro idioma).
5. Si el corpus tiene dos documentos que se nombran igual en países distintos (dos constituciones, dos «leyes de datos personales»), una pregunta que no dice el país recibe la pregunta «¿De cuál de ellos quieres saber?» con las opciones. Si nombra el país («la Constitución de Ecuador», «la constitución ecuatoriana»), se usa el de ese país.
6. Ejecuta `python manage.py evaluar` y agrega preguntas de control del documento nuevo a `evaluacion/preguntas.csv`.

`--reindex` reprocesa todo el corpus, por ejemplo tras cambiar `CHUNK_WORDS`. También se pueden subir PDF desde `/admin/`.
