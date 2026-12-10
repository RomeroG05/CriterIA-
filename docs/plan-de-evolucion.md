# Plan de evolución

CriterIA hoy cubre el marco argentino. Este plan describe cómo llevarlo a otros países latinoamericanos y a más usuarios sin rediseñarlo, con etapas y criterios para pasar de una a otra.

## Punto de partida

Lo que ya permite crecer sin cambiar la arquitectura (detalle en [arquitectura.md](arquitectura.md), sección 5):

- **El país es un metadato del documento.** Un PDF ecuatoriano se agrega con `country=Ecuador` en `metadata.csv`. La compuerta de países, el marco de referencia, la biblioteca, los filtros y la guía de uso lo usan sin cambios de código; un país que no esté en la lista fija de `corpus/countries.py` se agrega solo (pruebas `test_country_comes_from_the_document_metadata_too` y `RegionalCorpusTests`).
- **Los nombres de los documentos también son metadatos.** La columna `aliases` de `metadata.csv` dice cómo se nombra cada documento en una pregunta («ley de medios», «LOC»); los números de ley se reconocen en las formas de la región («Ley 1341 de 2009», «Ley N° 29.733»). Si dos países tienen un documento con el mismo nombre (dos constituciones) y la pregunta no dice cuál, CriterIA pregunta en lugar de elegir.
- **La búsqueda es multilingüe.** `bge-m3` pone el español, el portugués y el inglés en el mismo espacio. La interfaz, las respuestas y la voz ya funcionan en los tres idiomas: Brasil entra sin traducir el corpus.
- **La segmentación por artículos es genérica.** Reconoce encabezados como «ARTÍCULO 14.-», «Art. 5º» o «ANEXO I», que son la forma habitual en las leyes de la región, incluidas las brasileñas («Art. 1º»).
- **La base de datos ya puede estar en la nube.** Para pasar de MongoDB local a Atlas basta con cambiar `MONGODB_URI`.

## Etapas

### Etapa 1 — Piloto en la universidad (0–3 meses)

- Despliegue en un servidor de la UTPL con GPU (6–8 GB) detrás de HTTPS. Es necesario para el micrófono y el modo voz fuera de `localhost`.
- Docentes y estudiantes de Comunicación usan el sistema en clase. Se recogen las valoraciones 👍/👎 (también de invitados) con `python manage.py metricas`.
- Cada mes se revisan las respuestas mal valoradas. Las que fallan se agregan a `evaluacion/rubrica.csv` como casos de regresión.
- **Criterio para avanzar:** ≥ 80 % de valoraciones útiles, latencia media ≤ 5 s con uso real y ninguna respuesta inventada en la batería.

### Etapa 2 — Segundo país: Ecuador (3–6 meses)

- **Corpus:** Ley Orgánica de Comunicación, Constitución de 2008 (artículos sobre comunicación), Ley Orgánica de Protección de Datos Personales y códigos deontológicos de medios ecuatorianos. Se cargan con `metadata.csv` y `ingest_pdfs`.
- **Ajustes previstos, todos de configuración:**
  - Otros nombres en la columna `aliases` de `metadata.csv` («ley de comunicación», «LOC»).
  - Preguntas de control ecuatorianas en `evaluacion/preguntas.csv`.
  - Recalibrar `RAG_MIN_SIMILARITY` con `evaluar` sobre el corpus ampliado.
- **Comparación entre países:** las preguntas que piden comparar («¿en qué coinciden Argentina y Ecuador sobre…?») ya reparten las fuentes entre documentos.
- **Criterio para avanzar:** la batería de la rúbrica con preguntas de ambos países mantiene ≥ 95 %, y ninguna respuesta atribuye una ley a otro país.

### Etapa 3 — Región andina y Brasil (6–12 meses)

- Perú, Colombia, Chile y Brasil (LGPD, Marco Civil da Internet), con el mismo procedimiento. Si alguna norma escribe el encabezado completo en portugués («Artigo 5»), se suma esa palabra a los patrones de `corpus/sections.py`.
- **Filtro por país en la búsqueda:** si la pregunta nombra un país, la búsqueda se limita a sus documentos. `retrieval.search` ya acepta un conjunto de documentos (`documents=`), así que es un cambio acotado en el pipeline.
- **Selector de jurisdicción en la interfaz**, opcional, que reutiliza los grupos por país de la barra lateral.
- **Cuando el corpus supere ~50.000 fragmentos:** reemplazar el índice numpy en memoria por Atlas Vector Search, o por un índice HNSW. El modelo de datos no cambia: el vector ya está en cada fragmento.

### Etapa 4 — Escala y sostenibilidad (12+ meses)

- **Concurrencia:** varias instancias de Django detrás de un balanceador. Ollama va en un servidor de inferencia propio, o con vLLM si hacen falta muchas consultas simultáneas. El estado ya está fuera del proceso (sesiones, caché y límites en MongoDB), así que las instancias son intercambiables.
- **Actualización del corpus:** un responsable por país revisa cada semestre las reformas legales y reindexa. La fecha de actualización ya se muestra en la interfaz.
- **Modelo:** evaluar un modelo mayor (7–14B) si la GPU lo permite, con la misma batería como criterio de aceptación.

## Riesgos y mitigación

| Riesgo | Mitigación |
|---|---|
| Normas de un país atribuidas a otro | Compuerta de países con el metadato `country`; prompt que lo prohíbe; casos de regresión por país |
| El umbral de evidencia deja de servir con un corpus mayor | Recalibrar con `evaluar` en cada ampliación; las métricas muestran la tasa de «sin evidencia» |
| Documentos desactualizados | Fecha de indexación visible; revisión semestral por país |
| Más usuarios que capacidad de GPU | Límite de uso configurable (`CHAT_RATE_*`); escalado horizontal en la etapa 4 |
| Derechos sobre los PDF | Solo documentos públicos oficiales; los PDF no se redistribuyen en el repositorio |
