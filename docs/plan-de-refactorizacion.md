# Plan de refactorización (auditoría de diciembre de 2026)

Plan de trabajo para continuar la auditoría de código de CriterIA. Cada tarea indica el archivo, el criterio de la rúbrica DilemaBot que afecta ([`docs/Rubrica_DilemaBot_CriterIA_autoevaluacion.pdf`](Rubrica_DilemaBot_CriterIA_autoevaluacion.pdf)), qué hacer y cómo comprobarlo. Las líneas citadas son las de la rama `mongodb-latencia-y-citas` al escribir el plan: búscalas por el código, no por el número.

**Estado:** marca `[x]` cada tarea al terminarla y anota lo que cambió respecto al plan.

## Reglas del proyecto (léelas antes de tocar nada)

- Responde y documenta **en español**. Los comentarios del código también van en español.
- Trabaja sobre la carpeta local; no clones el repositorio.
- Busca la causa raíz. No falsees pruebas, no relajes aserciones para que pasen y no uses `try/except` vacíos.
- No rompas el audio (Piper, Whisper, modo voz), las infografías y mapas (`chat/visuals.py`, `chat/infographic.py`) ni los tres idiomas (es, en, pt): cualquier texto visible va en los tres.
- No inventes información fuera del corpus en prompts, textos ni documentación.
- Haz commit o push solo cuando el usuario lo pida («sube los cambios»). Commits temáticos, mensaje en español.
- Las ejecuciones largas (baterías con el modelo) van en segundo plano.

## Entorno (Windows)

| Qué | Comando (desde la raíz del proyecto) |
|---|---|
| Python | `.venv/Scripts/python.exe` (usa `PYTHONIOENCODING=utf-8` en Git Bash) |
| Pruebas del backend (modelo simulado, ~1 min) | `.venv/Scripts/python.exe manage.py test` (267 tras el bloque 3) |
| Pruebas de la interfaz | `cd frontend && npm test` (Vitest; **no** `npx vitest run`, que también recoge los e2e) |
| Compilar la interfaz | `cd frontend && npm run build` → `static/dist/` (está versionado: hay que commitearlo) |
| E2E con el Chrome instalado | `cd frontend && npx playwright test` (necesita Django en 127.0.0.1:8000, MongoDB y Ollama) |
| Batería de la rúbrica (modelo real, ~3 min) | `manage.py evaluar_rubrica` → referencia: **50/51** |
| Latencia (modelo real) | `manage.py benchmark_latencia` → referencia: media 3,99 s, máx. 8,46 s, «CUMPLE» |
| Auditoría de caja negra (servidor en marcha) | `.venv/Scripts/python.exe -m pytest tests/test_rubrica_dilemabot.py` → referencia: **31/31** |
| Comprobación de despliegue | `DJANGO_DEBUG=false DJANGO_SECRET_KEY=<aleatoria> OLLAMA_WARMUP=false manage.py check --deploy` |

Servicios: MongoDB local (`mongodb://127.0.0.1:27017`), Ollama (`qwen3.5:4b` y `bge-m3`). `manage.py runserver 127.0.0.1:8000`.

**Criterio de terminado de cada bloque:** `manage.py test` y `npm test` en verde. Si el bloque toca `chat/pipeline.py`, `chat/prompts.py`, `corpus/` o el streaming, además `evaluar_rubrica` sin bajar de 50/51 y la auditoría pytest en 31/31.

---

## Bloque 1. Configuración segura y errores pequeños (~1 h)

Criterios: 9.1, 7.1, 7.3, 6.2, 9.3.

- [x] **A1. `DEBUG` desactivado por defecto.** `criteria/settings.py` (`DEBUG = _bool("DJANGO_DEBUG", True)`). Cambiar el valor por defecto a `False`; `.env.example` mantiene `DJANGO_DEBUG=true` para desarrollo. Con `DEBUG=False` y sin `.env`, Django ya exige `DJANGO_SECRET_KEY` (bien). Ojo: con `DEBUG=False`, `runserver` no sirve `/static/`; documentarlo en el README (el despliegue real lo resuelve el bloque 4).
- [x] **M1. Ajustes de HTTPS.** `criteria/settings.py`. Añadir un interruptor `DJANGO_HTTPS` (por defecto `false`, porque la evaluación local va por http): si está activo, `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_HSTS_SECONDS` (configurable). `CSRF_TRUSTED_ORIGINS` desde `DJANGO_CSRF_TRUSTED_ORIGINS` siempre (hace falta detrás de ngrok o de un dominio). `SECURE_PROXY_SSL_HEADER` solo si se configura. Documentar las variables en `.env.example` y en el README. Comprobación: `check --deploy` con `DJANGO_HTTPS=true` sin avisos W004/W008/W012/W016.
- [x] **M3. IP real del cliente detrás de un proxy.** `chat/views.py`, función `_allowed` (usa `REMOTE_ADDR`). Detrás de nginx, ngrok o un proxy institucional todos los invitados comparten IP y agotan juntos las 80 consultas. Añadir el ajuste `TRUSTED_PROXY_HEADER` (vacío por defecto = `REMOTE_ADDR`); si se define (p. ej. `HTTP_X_FORWARDED_FOR`), tomar la **última** dirección de la lista (la que añadió nuestro proxy; la primera la puede falsear el cliente). Prueba unitaria con y sin el ajuste. Actualizar la guía de privacidad si cambia qué se registra (no debería).
- [x] **B1. Conversación vacía al detener.** `chat/views.py`, bloque `finally` de `api_chat`: si el usuario detiene una conversación **nueva** antes del primer token, se borra su mensaje pero la conversación queda vacía en el historial. Borrarla, como ya hace la rama de error. **También el frontend** (`frontend/src/state/chat.tsx`, rama `AbortError` de `send`): el evento `conversation` ya llegó, así que la barra lateral y la URL apuntan a ella; al abortar sin texto en una conversación creada en ese envío, hacer lo mismo que la rama `error` con `conversation_removed` (`forget-conversation`, `replaceState("/")`, título, `stickerStore.detach()`). Si no, la siguiente pregunta recibe un 404. Prueba de backend: cerrar `response` tras el primer evento y comprobar que no queda la conversación.
- [x] **B3. Escapar los metadatos en `<source>`.** `chat/prompts.py` (`answer_user`, `_source_attributes`): título y atributos con `html.escape(..., quote=True)`; neutralizar `</source` y `</sources` dentro del texto de un fragmento. El corpus lo controla el equipo (riesgo bajo), pero un PDF nuevo no debe poder cerrar la etiqueta. Prueba unitaria. Correr `evaluar_rubrica` al final (el prompt cambia).

**Hecho (bloque 1).** Lo que cambió respecto al plan:

- `criteria/settings.py`: `DEBUG` por defecto `False`; `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_HTTPS` (+ `DJANGO_HSTS_SECONDS`), `DJANGO_BEHIND_HTTPS_PROXY` y `TRUSTED_PROXY_HEADER`, documentadas en `.env.example` y el README. `check --deploy` con `DJANGO_HTTPS=true` solo deja W005/W021 (HSTS de subdominios y precarga), apagados a propósito porque afectarían a todo el dominio.
- `chat/views.py`: `client_ip()` (última dirección de la cabecera de confianza).
- **Error que ya existía, encontrado al probar B1:** el evento `conversation` se emitía antes del `try` del stream; si el navegador cortaba ahí, el `finally` no se ejecutaba y quedaban el mensaje y la conversación. Ahora va dentro del `try`.
- B1 necesitó más que borrar en el `finally`: con `runserver` el servidor solo nota el corte al escribir, así que a veces guardaba unas palabras que el navegador nunca recibió (respuesta «stopped» de 9 caracteres). Ahora el navegador, si detiene una conversación nueva sin haber visto texto, pide `POST /c/<id>/eliminar/`, y el servidor comprueba `_still_saved()` antes de guardar la respuesta final o la detenida, para no dejar mensajes huérfanos si el borrado llega antes.
- `chat/prompts.py`: `_attr()` y `_body()`. Con el corpus actual el prompt queda idéntico (0 de 1.395 fragmentos y ningún título cambian), así que no hacía falta repetir `evaluar_rubrica`.
- Pruebas nuevas en `chat/tests.py`: `ClientIpTests`, `StoppedBeforeAnswerTests` (3) y una en `CitationPromptTests`. Total 248.
- Verificado en el navegador real (usuario registrado): detener antes de ver texto devuelve la URL a `/`, quita la conversación de la barra lateral, deja la pregunta en el compositor, no queda nada en MongoDB y la siguiente consulta funciona.

## Bloque 2. Robustez y accesibilidad del chat (~2-3 h)

Criterios: 9.3, 7.2, 5.4, 4.3.

- [x] **M7. Vigilante de inactividad en el cliente.** `frontend/src/state/chat.tsx`, bucle `for await (const event of readNDJSON(...))`. Hoy, si el stream se cuelga, la interfaz espera hasta `OLLAMA_TIMEOUT=180` s. Abortar tras ~45 s **sin ningún evento** (reiniciar el temporizador con cada evento, incluidos `status` y `token`) con un motivo propio (`"timeout"`, distinto de `"user"` y `"navigation"`), y mostrar un mensaje de tiempo agotado con reintento (`fail(..., "timeout")`). Texto nuevo en es/en/pt (`T` viene de `js_strings()` en `chat/views.py`; regenerar `.po`/`.mo` en `locale/`). Prueba Vitest si el código queda aislado (ver M5).
- [x] **M6. Anuncio para lectores de pantalla.** `frontend/src/pages/chat/Thread.tsx`: el hilo no tiene región viva; solo el indicador de carga anuncia. Añadir un `<p className="sr-only" aria-live="polite">` que diga «Respuesta lista, N fuentes» (o el error) cuando una respuesta termina; no anunciar cada token. Textos en tres idiomas. Comprobar que axe sigue sin violaciones (`npx playwright test`).
- [x] **Detener en una conversación existente.** Mismo origen que B1: si el usuario detiene una pregunta de seguimiento antes de ver texto, la interfaz descarta el turno, pero el servidor puede guardar unas palabras que nunca llegaron (respuesta `stopped`), que aparecen al recargar. Propuesta: que el navegador mande en el evento de corte (o en una llamada aparte) que no recibió texto, y el servidor borre ese turno (mensaje del usuario y respuesta parcial) sin tocar el resto de la conversación.
- [x] **M2. Firmar el historial del invitado.** `chat/views.py`, `_parse_guest_history`: el invitado reenvía sus turnos anteriores, incluidos los del asistente, y el servidor los cree. Firmar cada respuesta final del invitado con `django.core.signing` (HMAC sobre un hash del contenido y del estado) en el evento `final`; el cliente la guarda en `guestHistory` y la reenvía; el servidor descarta los turnos de asistente sin firma válida (los del usuario se aceptan: son suyos). Pruebas: turno forjado descartado, turno legítimo conservado, multiturno de invitado intacto (`evaluar_rubrica --categoria multiturno`).

Hecho (bloque 2):

- M7: `watch()` en `send` (`frontend/src/state/chat.tsx`) se rearma antes del `fetch` y con cada evento; al vencer aborta con motivo `"timeout"`. Sin texto recibido, se quita el turno del servidor y se muestra `T.timeout` con «Reintentar»; con texto, se queda lo leído como respuesta detenida. El plazo no es 45 s sino `bootstrap.streamIdleMs = (OLLAMA_TIMEOUT + 30) * 1000`: cada llamada a Ollama ya termina en un evento de error a los `OLLAMA_TIMEOUT` s, y la primera carga del modelo puede pasar de 45 s sin eventos; así el vigilante solo actúa cuando el servidor dejó de responder del todo.
- M6: `frontend/src/pages/chat/ThreadAnnouncer.tsx`, región `role="status"` `aria-live="polite"` en el hilo. Solo anuncia la respuesta que vio pasar de «pensando» a terminada («Respuesta lista. Fuentes citadas: N.», el error o «Respuesta detenida.»), no las que ya estaban al abrir la conversación.
- Detener en una conversación existente: el evento `conversation` trae `turn` (id de la pregunta guardada). Si se corta sin texto, el navegador llama a `POST /api/mensajes/<id>/descartar/` (`api_discard_turn`), que borra la pregunta y lo que haya después, solo si es el último turno (409 si no). `_still_saved` ahora comprueba la pregunta, así que tampoco se guarda una respuesta que termina después del descarte.
- M2: `guest_turn_signature` (`salted_hmac` sobre estado y contenido) en el `final` del invitado; `_parse_guest_history` descarta la respuesta sin firma válida y la pregunta que respondía. `tests/test_rubrica_dilemabot.py` reenvía la firma como el navegador.
- Textos nuevos (`timeout`, `answerReady`, `answerSources`) en es/en/pt. Pruebas: `GuestHistorySignatureTests` (5), `DiscardTurnTests` (3) y una más en `StoppedBeforeAnswerTests`; en Playwright, la consulta colgada (con `page.clock`), el anuncio y «detener» en una conversación existente.

## Bloque 3. Escalabilidad regional (~3 h)

Criterio: 11.2. Objetivo: añadir documentos de otro país (p. ej. la Ley Orgánica de Comunicación de Ecuador) solo con el PDF, una fila en `corpus_pdfs/metadata.csv` y `manage.py ingest_pdfs`, sin tocar código.

- [x] **M4. Alias de documentos en los metadatos.** `corpus/articles.py`, `_NAMED`: relaciona nombres coloquiales («ley de medios», «Chequeado», «informe de ADEPA») con títulos argentinos fijos. Añadir columna `aliases` a `metadata.csv` (separados por `|`), campo `Document.aliases` (migración), cargarlo en `ingest_pdfs` sin recalcular embeddings, y compilar los patrones desde la base de datos (con caché que se invalide con `mongo.bump_corpus_version()`). Mantener el caso de la Constitución por `kind`, pero si hay dos países con constitución y la pregunta no nombra el país, tratarla como ambigua (mismo mecanismo que `texts.LAW_READINGS`). Migrar los alias actuales al CSV. Las pruebas de `corpus/tests.py` y `chat/tests.py` sobre documentos nombrados deben seguir pasando.
- [x] **M4b. Números de ley de otros países.** `corpus/articles.py`, `_LAW_NUMBER` solo reconoce «25.326». Aceptar también números sin punto y con año («Ley 2013-22», «Ley 1341 de 2009»), resolviendo contra el título del documento y su país.
- [x] **B4. Países de la compuerta.** `chat/pipeline.py`, `_COUNTRIES`: lista fija. Completarla con `Document.objects.values_list("country")` (con sus variantes sin tilde) para que un país nuevo del corpus no se trate como «fuera del corpus».
- [x] **B2. Texto de la guía.** `templates/pages/guide_{es,en,pt}.html`, «todos de Argentina»: generar la lista de países desde `Document.country`.
- [x] Documentar el procedimiento en `docs/base-de-conocimiento.md` y `docs/plan-de-evolucion.md`.

Hecho (bloque 3):

- M4: campo `Document.aliases` (migración `0007_otros_nombres`), columna `aliases` en `metadata.csv` (los 12 patrones de `_NAMED` pasaron ahí) y en el admin. `ingest_pdfs` los carga sin reindexar y una celda vacía los borra. `corpus/directory.py` guarda en memoria una ficha de los documentos listos que se rehace con la versión del corpus (la sube ahora también la señal `post_save` de `Document`). `articles.resolve()` devuelve los documentos nombrados y, si un mismo nombre corresponde a varios países y la pregunta no dice cuál, `choices`: el pipeline responde `ambiguous` con `texts.RESPONSES["which_document"]`. Comprobado contra el corpus real: 39 frases, mismos documentos que con `_NAMED`.
- M4b: `_LAW_NUMBER` acepta números sin punto, desde tres cifras, y el año («Ley 1341 de 2009», «Ley N° 29.733», «Decreto 100/2020»); se comparan con los números de ley de los títulos.
- B4: `corpus/countries.py` reúne la lista fija (antes `_COUNTRIES` en el pipeline) y los países del corpus. La compuerta de siglas cuenta también los otros nombres del documento recuperado («LOC»).
- B2: la guía arma la lista de países desde `catalog.summary()` en los tres idiomas.
- Pruebas: `RegionalCorpusTests` (6), una de ingesta, `DocumentChoiceTests` (3) y dos frases más en `ArticleLookupTests`. Las `SimpleTestCase` de `chat/tests.py` heredan de `PipelineTestCase`, que simula una ficha vacía.

## Bloque 4. Reproducibilidad (~3-4 h)

Criterio: 8.3 (y 2.3).

- [x] **M8a. Docker.** `Dockerfile` (Python 3.13, ffmpeg, dependencias, `collectstatic`) y `docker-compose.yml` con `mongo` y `app`. Ollama: en el anfitrión (`OLLAMA_HOST=http://host.docker.internal:11434`) o como servicio opcional con GPU; documentar ambos. Servir estáticos con `DEBUG=False` (WhiteNoise o nginx; si se añade WhiteNoise, fijar versión en `requirements.txt`). Volúmenes para `corpus_pdfs/`, `media/` y `voices/`. Probar `docker compose up` de cero.
- [x] **M8b. Integración continua.** `.github/workflows/ci.yml`: servicio MongoDB, `pip install -r requirements-dev.txt`, `manage.py test` (con `OLLAMA_WARMUP=false`), `npm ci && npm test && npm run build`, y comprobar que `static/dist` compilado coincide con el versionado. Sin Ollama en CI: las pruebas del backend ya simulan el modelo.
- [x] **M8c. Versiones fijadas.** `.python-version` (3.13), `.nvmrc` (20.19+), `"engines"` en `frontend/package.json`, y lock de Python (`pip-compile` → `requirements.lock` o similar) documentado en el README.
- [x] **M9. Los 6 PDF guardados a mano.** Leyes 26.032 y 27.078, Disposición 2/2023, Resolución 161/2023, Chequeado y Todo Jujuy se guardan con «Imprimir → Guardar como PDF», y cada navegador pagina distinto: cambian las páginas citadas y no coinciden las huellas de `corpus_pdfs/checksums.sha256`. Propuesta: publicar esas copias (normas y políticas públicas) como *release asset* del repositorio y que `descargar_corpus` las baje de ahí cuando la fuente oficial es una página web. **Pide confirmación al usuario antes de publicar nada.**
- [x] **B6. Auditoría de dependencias.** `pip-audit` y `npm audit --omit=dev` en CI.

Hecho (bloque 4):

- M8a: `Dockerfile` (Python 3.13.18-slim, tesseract spa/por/eng, dependencias del lock, `collectstatic`, usuario sin privilegios, gunicorn con 1 proceso y 8 hilos, `migrate` al arrancar), `docker-compose.yml` (`mongo:8.0` con healthcheck, `app` solo en `127.0.0.1:${CRITERIA_PORT:-8000}`, volúmenes `mongo-data`, `media`, `voices`, `hf-cache`; perfil opcional `ollama` con GPU NVIDIA) y `.dockerignore`. WhiteNoise sirve `/static/` con `DEBUG=false` (comprimido; `dist/assets/` con caché inmutable). No hace falta `ffmpeg`: faster-whisper decodifica con PyAV. Probado de cero en Docker Desktop (Windows): imagen en 2 min 22 s (1,8 GB), migraciones en base vacía, `ingest_pdfs` en el contenedor (14 documentos, 1.395 fragmentos, igual que en local) y auditoría pytest contra el contenedor (`CRITERIA_URL=http://127.0.0.1:8001`) 31/31.
- M8b: `.github/workflows/ci.yml` con dos trabajos: backend (MongoDB de servicio, `requirements-dev.lock`, `makemigrations --check`, `manage.py test`) y frontend (`npm ci`, `npm test`, `npm run build` y `static/dist` sin cambios). Comprobado que el build con finales de línea LF da los mismos nombres con huella que en Windows. Primera ejecución en GitHub (PR #9): destapó una prueba que llamaba al Ollama real (`RefusalCleanupTests`, ya aislada) y un color que lightningcss redondeaba distinto en Linux y Windows (`ambient.css`, ya fijado); después, los dos trabajos en verde.
- M8c: `.python-version` (3.13), `frontend/.nvmrc` (26, el probado; `engines` sigue en `>=20.19`), `requirements.lock` y `requirements-dev.lock` generados con `uv pip compile --universal --generate-hashes`, restringidos a las versiones del entorno probado.
- B6: `pip-audit -r requirements.lock --disable-pip` y `npm audit --omit=dev` en la CI; en local, sin vulnerabilidades conocidas.
- M9 (con la confirmación del usuario): release pública [`corpus-paginas-web-v1`](https://github.com/RomeroG05/CriterIA-/releases/tag/corpus-paginas-web-v1) con las 6 copias exactas (nombres con guiones en lugar de espacios). Columna `mirror` en `metadata.csv`; `descargar_corpus` la prefiere a `url` y, si falla, prueba la fuente oficial. Comprobado en una carpeta vacía: los 6 se descargan de la release con la huella de `checksums.sha256`.

## Bloque 5. Deuda técnica (~1 día)

Criterio: 8.2. Cambios sin efecto visible: la batería de la rúbrica, la latencia y las capturas deben quedar igual.

- [x] **A2. Dividir `pipeline.run`.** `chat/pipeline.py`, `def run(...)`: ~257 líneas, complejidad ~118. Llevar las variables locales a un objeto de estado del turno y separar etapas (idioma → intención → referencias y documentos nombrados → recuperación → compuertas de evidencia → generación → cierre), cada una capaz de terminar el turno con una respuesta. Mantener exactamente los mismos eventos NDJSON y `timings`. Hacerlo por pasos pequeños, con `manage.py test` tras cada uno; al final `evaluar_rubrica` (50/51) y `benchmark_latencia` (sin empeorar).
- [x] **M5. Separar el streaming de `chat.tsx`.** `frontend/src/state/chat.tsx`, `send` (~150 líneas): mover el transporte a `lib/chatStream.ts` (generador asíncrono de eventos, sin React) y despachar con un manejador por tipo de evento. Facilita probar M7 con Vitest. Revisar también `reducer` (complejidad ~22).
- [x] **B5. Dividir las pruebas.** `chat/tests.py` (~1.670 líneas, `FlowTests` con 35 métodos) en un paquete `chat/tests/` por módulo (pipeline, API, memoria, prompts, voz, visuales). Mismo número de pruebas antes y después.

Hecho (bloque 5):

- A2: `run` queda en 20 líneas (complejidad 7, antes 265 y 126). El estado del turno vive en `_Consulta` (dataclass) y cada etapa es un generador que emite eventos y devuelve `True` si ya cerró el turno: `_instructions` (idioma e instrucciones), `_courtesy`, `_route_and_search` (intención y recuperación), `_named_documents`, `_evidence_gates` y `_answer` (con `_stream_draft` y `_checked_answer`). Etapas de 11 a 53 líneas, complejidad ≤ 24. Mismos eventos NDJSON y `timings`. `evaluar_rubrica` 50/51 (el mismo fallo documentado de «parafraseada»); `benchmark_latencia` aislado: media 3,86 s, máximo 7,68 s (antes 3,99 y 8,46), mismos tokens de entrada y salida en cada consulta.
- B5: paquete `chat/tests/` con `base.py` (dobles y `PipelineTestCase`) y ocho módulos: `test_pipeline` (92), `test_api` (36), `test_language` (22), `test_assets` (13), `test_memory` (12), `test_social` (11), `test_voice` (11) y `test_prompts` (4). Las mismas 201 pruebas de `chat` que antes; el proyecto entero, 268.
- M5: `frontend/src/lib/chatStream.ts` (sin React) envía la consulta, lee el NDJSON y vigila la inactividad: `chatEvents()` es un generador asíncrono que lanza `ChatHttpError` (estado y código del servidor), `StreamIdleError` (vigilante) o `AbortError` (detener o navegar). `eventHandler()` despacha con un manejador por tipo de evento y el tipo obliga a cubrirlos todos. En `chat.tsx`, `send` solo traduce eventos a acciones del reducer (`httpFailure` y `reactToFinal` salen fuera). `reducer` mantiene el `switch` plano, cuya exhaustividad comprueba TypeScript, pero los casos largos pasan a funciones con nombre (`pendingBot`, `finished`, `addToHistory`): de 100 a 59 líneas. Nueve pruebas Vitest de `chatStream` (orden de eventos y CSRF, errores HTTP con y sin JSON, NDJSON roto, corte externo, vigilante que corta, vigilante que se rearma y temporizadores limpios); se comprobó que fallan si se quita el rearme o la conversión a `StreamIdleError`. Vitest 16, Playwright 13/13 y `static/dist` recompilado (mismo CSS).

## Descartado en la auditoría (no hace falta tocarlo)

- 8 «secretos» del escáner: fragmentos de hashes `sha512-…` de `frontend/package-lock.json`.
- `pickle` en `criteria/cache.py`: solo lee lo que escribe el propio servidor, como la caché de base de datos de Django.
- SQL con f-string en `chat/management/commands/migrar_desde_sqlite.py`: nombres de tabla fijos.
- SHA-1 en `chat/memory.py`: clave de caché, no seguridad.
- `innerHTML` y `dangerouslySetInnerHTML` en el frontend: Markdown saneado con DOMPurify, citas escapadas en el servidor (`corpus/citations.py`), textos de ayuda de Django y plantillas propias.
