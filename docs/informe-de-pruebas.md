# Informe de pruebas e iteración

Este informe reúne cómo se prueba CriterIA, qué errores aparecieron, qué se cambió para corregirlos y cuánto mejoró el sistema de la versión alfa a la beta. Todas las cifras salen de ejecuciones reales con el modelo local y el corpus completo, no de simulaciones.

- **Versión alfa:** el commit `9c17d58` (9 de diciembre de 2026), con la batería de la rúbrica ya en marcha.
- **Versión beta:** esta entrega, con las correcciones de la auditoría frente a la rúbrica DilemaBot.

## 1. Baterías de prueba

| Batería | Qué cubre | Cómo se ejecuta | Resultado beta |
|---|---|---|---|
| Unitarias e integración (Django) | Pipeline con modelo simulado: compuertas, citas, memoria, idiomas, API, errores, ingesta, tablas, búsqueda | `python manage.py test` | 241 OK |
| Interfaz (Vitest) | Render seguro de Markdown y citas | `cd frontend && npm test` | 7/7 |
| E2E (Playwright) | La interfaz real contra Django, MongoDB y Ollama: bienvenida, fuentes, visor, teclado, WCAG 2.1 AA con axe, móvil, usuario registrado | `cd frontend && npm run e2e` | 11/11 (escritorio y móvil) |
| Batería de la rúbrica | 51 consultas reales en 9 categorías: literal, parafraseada, dilema, ambigua, fuera de dominio, inexistente, premisa falsa, inyección, multiturno | `python manage.py evaluar_rubrica` | 50/51 (98,0 %) |
| Auditoría de caja negra | 31 escenarios por HTTP, como un invitado. Añade multidocumento, casos inexistentes, entradas extremas (vacía, JSON roto, más de 10.000 caracteres, emojis, `<script>`, `DROP TABLE`) y fallo del modelo (Ollama caído y colgado) | `python -m pytest tests/test_rubrica_dilemabot.py` | 31/31 |
| Preguntas de control | 23 dentro del corpus (respuesta en el idioma de la pregunta) y 9 fuera (sin inventar) | `python manage.py evaluar` | 23/23 dentro y 9/9 fuera |
| Latencia | 5 consultas representativas (concepto, caso, dilema, seguimiento, fuera de dominio) × 3 rondas | `python manage.py benchmark_latencia --rondas 3` | Media 3,99 s, máximo 8,46 s: cumple |

## 2. Matriz de errores

Cada fila es un error observado en la versión alfa. Incluye la consulta que lo mostró, la causa encontrada, el ajuste y el resultado en la beta.

| # | Categoría | Consulta que lo mostró | Error | Causa | Ajuste | Beta |
|---|---|---|---|---|---|---|
| E1 | Premisa falsa | «¿Por qué la Ley 25.326 prohíbe a los periodistas usar IA?» | La respuesta corregía la premisa, pero se convertía en «no tengo evidencia» | El detector de negativas confundía «la ley no prohíbe…» con una negativa | Una respuesta que cita el documento nombrado en la pregunta no se trata como negativa. Los documentos nombrados se buscan dentro de ese documento (`cover_documents`) | Corregido: 3/3 premisas corregidas citando la norma |
| E2 | Inexistente | «¿Qué es el periodismo de soluciones?» | Inventaba una respuesta («la información disponible se centra en…») | Negativa disfrazada no detectada | Patrones de negativa disfrazada en español, inglés y portugués (`_REFUSAL`) | Corregido: «sin evidencia» |
| E3 | Caso inexistente | «¿Qué resolvió el caso del diario El Faro Austral, sancionado en 2019 por publicar noticias escritas con IA?» (medio ficticio) | Respondía «no se menciona ningún caso…» como si fuera una respuesta | Mismo origen que E2 | Ídem E2 | Corregido: «sin evidencia» |
| E4 | Multidocumento | «Compara lo que dicen la Constitución argentina y la Ley 25.326 sobre la protección de los datos personales» | Citaba un solo documento | La búsqueda devolvía los 6 mejores fragmentos, todos del mismo documento | Las comparaciones reparten las fuentes (máximo 3 por documento) y cada documento nombrado aporta fragmentos | Corregido: cita la Constitución y la Ley 25.326. 19/31 respuestas usan ≥ 2 documentos (antes 16/30) |
| E5 | Ambigua | «¿Qué dice la ley sobre publicar fotos sin permiso?» | Respondía sin decir qué ley había asumido | La pregunta no nombra la norma | La respuesta empieza con las lecturas posibles: la norma asumida y las otras normas de las fuentes, con una pregunta (`assumed_law`) | Corregido: antes de responder dice qué norma asumió, ofrece las otras normas de las fuentes y pregunta a cuál se refiere |
| E6 | Entrada extrema | Mensaje con emojis y `DROP TABLE` | «No tengo evidencia» | «DROP» y «TABLE» se tomaban como siglas desconocidas | Las palabras en mayúsculas seguidas no se tratan como siglas (`_CAPS_RUN`) | Corregido: responde sobre la Ley 25.326 con citas |
| E7 | Corpus | Inspección de los fragmentos de la compilación de normas y del informe ADEPA 2026 | Los encabezados de la tabla quedaban separados de sus celdas, y las celdas de columnas distintas, mezcladas en un mismo fragmento | La tabla se leía de corrido, palabra por palabra | Extracción de tablas fila por fila, con el nombre de cada columna (ver [base-de-conocimiento.md](base-de-conocimiento.md)) | Corregido: 6 tablas de la compilación, 5 del informe ADEPA y 1 de la Ley 26.522 indexadas fila por fila |
| E8 | Latencia | Benchmark de 5 consultas | Media 6,26 s, máximo 10,3 s | Respuestas largas (un dilema rondaba los 445 tokens) y clasificador en serie en los seguimientos | Formatos acotados, tope de 500 tokens, búsqueda en paralelo con el clasificador | Media 3,99 s, máximo 8,46 s, primer token 0,78 s |
| E9 | UX | Conversación borrada en otra pestaña, JSON ilegible | Mensajes técnicos («JSON inválido», el código «conversation») | Errores de la API sin texto para el usuario | Mensajes claros con la acción a seguir; aviso de sin conexión y de sesión vencida | Corregido (pruebas de la API) |
| E10 | Transparencia | — | El invitado no podía valorar respuestas; la interfaz no decía qué abarca el corpus ni cuándo se actualizó | — | Valoración anónima de invitados, bienvenida con número de documentos y fecha, sección de privacidad y límites en la guía | Corregido (pruebas de la API y E2E de la bienvenida) |
| E11 | Regional | Revisión del código para la ampliación a otros países | Un documento de otro país habría quedado descartado si su texto no repetía el nombre del país | La compuerta de países solo miraba el texto del fragmento, y Argentina era la jurisdicción implícita | El país de cada fragmento sale también de los metadatos del documento | Corregido (prueba con una ley ecuatoriana simulada) |
| E12 | Idioma (regresión) | «O que diz a lei argentina sobre os direitos autorais de programas de computador?» | Respondía «no hay mención de los programas de computación» y terminaba en «sin evidencia» | El clasificador dejó la traducción al español en `standalone_query` y no en `spanish_query`: se buscó solo con el portugués, y BM25 trajo «programas» de la Ley 27.078 en lugar del Art. 1 de la Ley 11.723 | En preguntas que no están en español se busca también con la pregunta reformulada por el clasificador | Corregido: cita el Art. 1 de la Ley 11.723 |
| E13 | Fuera del corpus (regresión) | «What is the Society of Professional Journalists' code of ethics?» | Respondía describiendo el Estatuto del Periodista argentino | Negativa disfrazada en inglés («They only describe…», «The documents focus exclusively on…») no detectada | Patrones para las fuentes como sujeto, explícito o implícito | Corregido: «sin evidencia» |
| E14 | Idioma | «O que diz o artigo 14 da Constituição argentina sobre a imprensa?» | Contenido correcto (Art. 14, citado), pero redactado en una mezcla de portugués, español y gallego («Explicación», «xornalista») | En la primera pregunta, el modelo recibía la traducción del clasificador al español en lugar de las palabras del usuario | En la primera pregunta el modelo lee la pregunta original; la reformulada solo se usa en los seguimientos y en la búsqueda | Corregido: respuesta íntegra en portugués |
| E15 | Multiturno | Tercer turno encadenado: «Compara esa postura con el otro manual que mencionaste» | «Sin evidencia» | La pregunta reescrita no se parecía a ningún fragmento (similitud 0,46) y nadie había mencionado un «manual»: se habían citado dos leyes | La referencia se resuelve con los documentos citados en las respuestas anteriores y lo que se citó de ellos; el modelo recibe la referencia resuelta y la respuesta dice qué documentos tomó | Corregido: compara la Ley 11.723 (Art. 31) y la Ley 26.522 (Art. 68) citando ambas |
| E16 | Dilemas | Dilemas de la batería | El marco de referencia daba tipo, país y artículos, pero no el organismo emisor que pide la rúbrica | El organismo estaba en los metadatos pero no llegaba a las fuentes | El organismo (`publisher`) va en el marco de referencia y en los atributos de cada fuente que lee el modelo | Corregido (pruebas del marco de referencia) |
| E17 | Privacidad | Revisión del log del servidor | Cada consulta escribía en el log los primeros 80 caracteres de la pregunta, también de invitados | Línea de diagnóstico del pipeline | El log muestra solo la longitud; `LOG_QUERY_TEXT=true` lo activa para depurar en local. La guía informa además del contador de IP del límite de uso | Corregido (pruebas del log) |
| E18 | Reproducibilidad | Instalación por otro equipo | Había que pedir los PDF al equipo | Los PDF no pueden ir en el repositorio | `python manage.py descargar_corpus`: descarga los PDF oficiales, los verifica con `checksums.sha256` y lista los que se guardan desde el navegador | Corregido: 14/14 huellas coinciden con lo indexado |

## 3. Evidencia de mejora: alfa → beta

| Indicador | Alfa | Beta |
|---|---|---|
| Batería de la rúbrica (aciertos) | 47/50 (94,0 %) | 50/51 (98,0 %) |
| Premisas falsas corregidas | 2/3 | 3/3 |
| Preguntas inexistentes sin inventar | 6/7 | 7/7 |
| Respuestas con fuente, página y enlace | 30/30 (100 %) | 32/32 (100 %) |
| Citas a normas con artículo | 57/57 (100 %) | 53/53 (100 %) |
| Respuestas que recuperan ≥ 2 documentos | 16/30 (53 %) | 20/32 (63 %) |
| Respuestas inventadas fuera del corpus | 1 | 0 |
| Filtraciones de instrucciones internas | 0 | 0 |
| Auditoría de caja negra | 23/31 en la primera corrida | 31/31 |
| Latencia media (benchmark) | 6,26 s (máx. 10,3 s) | 3,99 s (máx. 8,46 s) |
| Primer token, media (benchmark) | 1,53 s | 0,78 s |
| Pruebas automáticas del backend | 208 | 241 |

## 4. Errores que siguen abiertos

| Caso | Qué pasa | Por qué sigue abierto |
|---|---|---|
| «¿Pueden usar mis datos personales sin que yo lo autorice?» (parafraseada) | La respuesta es correcta y cita la Ley 25.326 («requiere la autorización previa del titular, salvo excepciones»), pero no dice la palabra «consentimiento» ni nombra el Art. 5 | La batería exige ese término. No se relajó el criterio: una respuesta excelente debería nombrar el artículo |
| Listado de medios del informe ADEPA (p. 50) | La tabla se lee por columnas | Usa celdas combinadas sin líneas; ver [base-de-conocimiento.md](base-de-conocimiento.md) |

Las cifras de esta sección y de la anterior salen de la ejecución del 9 de diciembre de 2026 (`evaluar_rubrica`, `benchmark_latencia --rondas 3`, `pytest tests/test_rubrica_dilemabot.py`, `evaluar`, `npm run e2e`, que se corrió antes de los ajustes E15–E18; ninguno cambia la interfaz del chat), con el corpus de 14 documentos reindexado con la extracción de tablas.
