# Arquitectura de CriterIA

CriterIA es un asistente que ayuda a analizar dilemas éticos sobre inteligencia artificial, comunicación y periodismo. Responde solo con un corpus cerrado de documentos argentinos y cita la fuente de cada afirmación. Este documento explica qué hace el sistema, cómo está construido y por qué se eligió cada pieza.

## 1. Requerimientos

### Funcionales

| Id | Requerimiento | Dónde se cumple |
|---|---|---|
| RF1 | Responder preguntas sobre el corpus con citas: documento, página, artículo y enlace oficial | `chat/pipeline.py`, `corpus/citations.py` |
| RF2 | Decir «no tengo evidencia» cuando el corpus no responde, sin inventar | Umbrales de similitud, compuertas de leyes, artículos y países (`chat/pipeline.py`, `corpus/articles.py`) |
| RF3 | Tres modos: A) consulta normativa, B) casos documentados, C) dilema con análisis por perspectivas | `chat/prompts.py` |
| RF4 | Seguir una conversación («¿y eso?», «hazlo más corto», «en inglés») | `chat/memory.py`, clasificador que reescribe la pregunta |
| RF5 | Español, inglés y portugués en la interfaz y en las respuestas | `locale/`, `chat/language.py` |
| RF6 | Pedir aclaración ante preguntas ambiguas y rechazar las ajenas al dominio | Clasificador de intención |
| RF7 | Accesibilidad: lectura en voz alta, dictado y conversación por voz, recursos visuales | `chat/speech.py`, `chat/media.py`, `chat/visuals.py` |
| RF8 | Consultar el corpus: biblioteca con filtros, visor del PDF con la cita resaltada | `corpus/views.py`, `frontend/src/pages/doc/` |
| RF9 | Valorar respuestas (también como invitado) y medir calidad y latencia | `chat/metrics.py`, `python manage.py metricas` |

### No funcionales

| Id | Requerimiento | Meta | Estado |
|---|---|---|---|
| RNF1 | Latencia | Media ≤ 5 s, ninguna respuesta > 15 s | Media 4,85 s, máximo 7,7 s (`benchmark_latencia`) |
| RNF2 | Costo de operación | Sin pago por consulta | 0 $: todos los modelos corren en local |
| RNF3 | Privacidad | Nada sale del equipo; del invitado no se guarda la conversación | Modelos locales; métricas y log sin el texto de las preguntas (`LOG_QUERY_TEXT`) |
| RNF4 | Fidelidad | Ninguna afirmación sin fuente | Validación de citas y segunda pasada (`cite_answer`) |
| RNF5 | Robustez | Sin trazas técnicas al usuario; mensajes claros ante fallos de la IA | `chat/api.py`, prueba de Ollama caído y colgado |
| RNF6 | Reproducibilidad | Otro equipo lo instala con el README | Variables en `.env.example`, sin claves en el código; `descargar_corpus` arma y verifica el corpus |
| RNF7 | Ampliación regional | Sumar países sin rediseño | País como metadato del documento (sección 5) |

## 2. Vista general

```
Navegador (React 19 + TypeScript)
   │  HTML inicial con datos (Django) · /api/chat/ en streaming NDJSON · CSRF + sesión
   ▼
Django 6.1  ─────────────────────────────────────────────────────────────┐
   │ chat/pipeline.py                                                     │
   │  1. idioma y charla      2. clasificador (LLM, en paralelo)          │
   │  3. búsqueda híbrida     4. compuertas: ley, artículo, país, umbral  │
   │  5. redacción (LLM)      6. validación y citas   7. traducción        │
   ▼                                                                      ▼
corpus/retrieval.py  (índice en memoria: matriz numpy + BM25)       MongoDB
   │  embeddings de la pregunta                                     usuarios, conversaciones,
   ▼                                                                documentos, fragmentos
Ollama (local): qwen3.5:4b (GPU) · bge-m3 (CPU o GPU)               (con su vector), métricas,
faster-whisper (voz a texto) · Piper (texto a voz)                  cachés
```

Una consulta sigue estos pasos (detalle en el README, «Cómo funciona una consulta»):

1. Detecta el idioma y la charla, que se responde sin buscar.
2. Clasifica la intención (consulta, ambigua, fuera de dominio, sobre el asistente), en paralelo con la búsqueda.
3. Recupera fragmentos con búsqueda híbrida. Si la pregunta nombra documentos o pide comparar, asegura fuentes de cada uno. Si se refiere a documentos ya citados («el otro manual que mencionaste»), usa esos documentos y lo que se citó de ellos.
4. Las compuertas cortan sin llamar al modelo en estos casos: una ley o un artículo que no existe, evidencia por debajo del umbral, o un país o una sigla que ningún fragmento menciona.
5. El modelo redacta solo con esos fragmentos. Luego se validan las citas, se detectan las negativas disfrazadas y se añade el marco normativo (tipo de documento, país y artículos) tomado de los metadatos.

## 3. Decisiones y su justificación

| Elección | Alternativas consideradas | Por qué esta |
|---|---|---|
| **Modelo de lenguaje: `qwen3.5:4b` en Ollama, local** | API comercial (GPT, Gemini, Claude); modelos de 7–8B en local | Costo cero por consulta y sin enviar datos de usuarios a terceros (RNF2, RNF3). Cabe en una GPU de 6 GB con 4096 de contexto y escribe a unos 50 tokens/s, lo que permite cumplir la meta de 5 s (RNF1). Un 7–8B no cabe junto a los embeddings en 6 GB, y una API añade costo y dependencia de internet. Su menor capacidad se compensa con compuertas deterministas, validación de citas y prompts acotados. |
| **RAG en lugar de ajuste fino** | Ajuste fino; contexto largo con todo el corpus | El requisito central es citar página y artículo: con RAG, cada afirmación apunta a un fragmento concreto y verificable. Agregar un documento no exige reentrenar. Las 424 páginas del corpus no caben en 4096 tokens. |
| **Búsqueda híbrida: densa (`bge-m3`) + léxica (BM25), fusionadas con RRF** | Solo vectores; solo palabras clave | Las preguntas mezclan paráfrasis («¿me pueden echar sin pagarme?») con referencias exactas («art. 43», «Ley 25.326»). Los vectores cubren lo primero y BM25 lo segundo. RRF combina ambos rankings sin calibrar escalas. |
| **Embeddings: `bge-m3`** | `nomic-embed-text`, modelos solo en inglés | Es multilingüe (español, inglés y portugués en el mismo espacio), así que una pregunta en portugués encuentra un artículo en español. Se sirve con Ollama (sin otra dependencia) y en CPU tarda 50–150 ms por pregunta, lo que libera la GPU para el modelo de chat. |
| **Almacén vectorial: MongoDB + índice numpy en memoria** | Chroma, FAISS, pgvector, Atlas Vector Search | Con unos 1.400 fragmentos, un producto matricial en numpy tarda milisegundos: una base vectorial aparte sería una pieza más que instalar sin ganancia medible. MongoDB guarda cada vector junto a su fragmento. El índice se reconstruye solo cuando cambia la versión del corpus. Si el corpus creciera a cientos de miles de fragmentos, el reemplazo natural es Atlas Vector Search, sin cambiar el modelo de datos (ver [plan de evolución](plan-de-evolucion.md)). |
| **MongoDB** (antes SQLite) | PostgreSQL | Documentos con estructura variable (tiempos por etapa, rectángulos de cada cita, metadatos por país), caché con caducidad (TTL) y métricas en la misma base. Funciona en local o en Atlas cambiando solo `MONGODB_URI`. |
| **Django + React** | Streamlit, Gradio | Cuentas, sesiones, CSRF, administración del corpus y traducciones ya resueltas en Django. React permite una interfaz accesible (WCAG 2.1 AA verificada con axe), streaming y modo voz. |
| **Alojamiento: un equipo propio con GPU** | Nube con GPU por horas | Sin costo de nube y con los datos dentro de la institución. Requisitos mínimos: GPU de 6 GB de VRAM, 16 GB de RAM y MongoDB. Para un piloto público, la misma configuración corre en una VM con GPU (ver plan de evolución). |
| **Voz: faster-whisper + Piper, locales** | Servicios de voz en la nube | Gratis, sin internet y sin enviar audio a terceros: el audio se procesa y se descarta. |

### Costo

| Concepto | Costo |
|---|---|
| Modelos (chat, embeddings, voz) | 0 $: licencias abiertas, ejecución local |
| Base de datos | 0 $ (MongoDB Community local o Atlas M0 gratuito) |
| Hardware | El de la institución: GPU de 6 GB o más |
| Por consulta | 0 $; solo electricidad |

## 4. Restricciones y limitaciones

- **Corpus cerrado:** solo responde lo que está en los 13 documentos y la compilación. Lo demás recibe «no tengo evidencia», aunque sea de conocimiento general.
- **Modelo pequeño:** un modelo de 4B redacta peor que uno grande y puede omitir matices. Por eso cada respuesta pasa por compuertas y validación de citas, y las respuestas largas se acotan.
- **Una GPU:** las consultas simultáneas se atienden en cola por Ollama. Para muchos usuarios a la vez hace falta escalar (ver plan de evolución). Si otra aplicación usa la GPU a la vez, la latencia sube.
- **No es asesoría jurídica:** la interfaz, la guía y la respuesta sobre el asistente lo advierten.
- **Tablas complejas:** las tablas con celdas combinadas sin líneas (por ejemplo, el listado de medios del anexo del informe de ADEPA 2026) se leen como texto corrido y pueden perder la alineación entre columnas.
- **Vigencia:** el corpus refleja las normas a la fecha de su indexación, que se muestra en la bienvenida, en la biblioteca y en la guía. Una reforma posterior no se conoce hasta reindexar.
- **Límite de uso:** 200 consultas cada 10 minutos por usuario registrado y 80 por dirección IP de invitado (`CHAT_RATE_USER`, `CHAT_RATE_GUEST`).

## 5. Ampliación a otros países

El país es un **metadato del documento** (`country` en `corpus_pdfs/metadata.csv`), no una regla en el código:

- El marco de referencia de cada respuesta toma el país de los metadatos.
- La compuerta de países comprueba si la pregunta nombra un país que ninguna fuente menciona. Lo comprueba con el texto del fragmento y con el país de su documento, así una ley ecuatoriana responde por Ecuador aunque sus artículos no repitan el nombre del país (prueba `test_country_comes_from_the_document_metadata_too`).
- La búsqueda, la segmentación por artículos, las citas y el visor son independientes del país.
- La biblioteca y la barra lateral agrupan por país automáticamente.

Agregar un país es copiar sus PDF, agregar sus filas al CSV y ejecutar `python manage.py ingest_pdfs`. El plan por etapas está en [plan-de-evolucion.md](plan-de-evolucion.md).
