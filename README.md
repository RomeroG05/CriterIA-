# CriterIA

Chatbot web para comprender y analizar dilemas éticos sobre inteligencia artificial, comunicación y periodismo. Responde **solo con los PDF del corpus**, cita la página de cada afirmación y dice «no tengo evidencia» cuando no la encuentra. Proyecto del Reto 2026, UTPL.

| Parte | Tecnología |
| --- | --- |
| Web | Django 6.1 (backend, sesiones, CSRF y streaming) + React 19 con TypeScript, compilado con Vite |
| Base de datos | MongoDB (con `django-mongodb-backend`): usuarios, conversaciones, PDF y fragmentos, métricas y cachés |
| Modelo de chat | `qwen3.5:4b` en Ollama, 100 % local |
| Búsqueda en los PDF | `bge-m3` (semántica) + BM25 (léxica) |
| Voz a texto | `faster-whisper`, local |
| Lectura en voz alta | Piper, local |
| Recursos visuales | Infografía, mapa conceptual, Ishikawa y cuadro comparativo, locales |

## Documentación

| Documento | Contenido |
|---|---|
| [docs/arquitectura.md](docs/arquitectura.md) | Requerimientos, componentes, justificación de cada elección (modelo, RAG, embeddings, almacén vectorial, alojamiento), costo y limitaciones |
| [docs/base-de-conocimiento.md](docs/base-de-conocimiento.md) | Los 14 documentos, cómo obtenerlos, metadatos y preprocesamiento (limpieza, tablas, segmentación, artículos) |
| [docs/informe-de-pruebas.md](docs/informe-de-pruebas.md) | Baterías de prueba, matriz de errores y mejora de la versión alfa a la beta |
| [docs/plan-de-evolucion.md](docs/plan-de-evolucion.md) | Ampliación a otros países latinoamericanos y escalado |
| [docs/plan-de-refactorizacion.md](docs/plan-de-refactorizacion.md) | Auditoría de código: tareas pendientes por bloques, con criterios de la rúbrica y cómo verificarlas |
| Manual de usuario | En la aplicación, `/guia/` (español, inglés y portugués), con la sección de privacidad y límites |
| [DESIGN.md](DESIGN.md) | Sistema visual de la interfaz |

## Instalación

Requisitos: Python 3.13 (`.python-version`), MongoDB 7 o superior y [Ollama](https://ollama.com). El modelo de chat necesita unos 4 GB de VRAM. El audio no necesita `ffmpeg` del sistema: faster-whisper decodifica con PyAV, que trae sus propias librerías. Si prefieres no instalar nada de esto a mano, usa [Docker](#docker).

MongoDB puede ser local (en Windows, el instalador de MongoDB Community deja el servicio `MongoDB` en marcha; en Linux, `mongod`) o un clúster de Atlas: basta con poner su URI en `MONGODB_URI` del `.env`.

```bash
ollama pull qwen3.5:4b
ollama pull bge-m3

python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.lock    # versiones exactas, con hashes, con que se probó el proyecto
cp .env.example .env

python manage.py migrate            # crea colecciones e índices en MongoDB
python manage.py descargar_voces   # voces locales para el audio
python manage.py createsuperuser   # para entrar a /admin/
```

`requirements.txt` lista las dependencias directas; `requirements.lock` y `requirements-dev.lock` fijan todo el árbol (Windows y Linux) con sus hashes. Tras cambiar `requirements.txt`, se regeneran con `uv pip compile requirements.txt --universal --python-version 3.13 --generate-hashes -o requirements.lock` (y lo mismo con `requirements-dev.txt`).

## Cargar los PDF

1. Copia los PDF en `corpus_pdfs/`. No están en el repositorio por derechos de autor y tamaño. `python manage.py descargar_corpus` descarga los que se publican como PDF desde su enlace oficial, baja de la release `corpus-paginas-web-v1` del repositorio (columna `mirror`) las copias de las normas y políticas cuya fuente es una página web, comprueba con `corpus_pdfs/checksums.sha256` que todos sean idénticos a los indexados por el equipo y lista los que hay que pedir al equipo (la compilación del reto); `--solo-verificar` revisa la carpeta sin descargar. Son los 13 documentos de la compilación «Normas argentinas de ejercicio periodístico» (también en el corpus), numerados como en ella; `metadata.csv` trae el enlace oficial de cada uno. Las páginas web oficiales (Leyes 26.032 y 27.078, Disposición 2/2023, Resolución 161/2023, políticas de Chequeado y Todo Jujuy) se guardaron como PDF con su texto íntegro y la fuente en la cabecera; como cada navegador pagina distinto, se descargan esas copias exactas y no se vuelven a guardar. Si dejas dos copias del mismo PDF con distinto nombre, `ingest_pdfs` lo avisa y cuenta un solo documento.
2. `corpus_pdfs/metadata.csv` ya trae título, tipo (`constitucion`, `ley`, `norma`, `politica`, `guia`, `informe`, `compilacion`, `otro`), país, tipo de medio (`media`: General, Prensa, Radio y televisión, Internet y telecomunicaciones, Medios digitales), organismo, autor y año de los PDF actuales. Para un PDF nuevo, agrega una fila con su nombre de archivo exacto. Sin autor y año, las citas salen incompletas y la interfaz lo advierte. Al volver a ejecutar `ingest_pdfs`, los metadatos de los PDF ya indexados se actualizan sin recalcular nada.
   Cada fragmento guarda además el artículo en que cae (`Art. 14`, `Arts. 3–5`), detectado en los encabezados de las normas; las citas lo muestran junto a la página. Los documentos sin articulado (guías, informes) se citan por página. Las tablas se leen fila por fila, con cada celda junto al nombre de su columna (detalle en [docs/base-de-conocimiento.md](docs/base-de-conocimiento.md)).
3. Indexa:

```bash
python manage.py ingest_pdfs
```

Puedes repetir el comando: solo procesa los archivos nuevos y actualiza los metadatos. Con `--reindex` reprocesa todo. También se pueden subir PDF desde `/admin/`.

Para PDF escaneados hace falta OCR en español y portugués. En Fedora: `sudo dnf install tesseract-langpack-spa tesseract-langpack-por`.

Si vienes de una versión con SQLite, copia sus datos (usuarios, PDF indexados y conversaciones) a MongoDB con `python manage.py migrar_desde_sqlite` (lee `db.sqlite3` sin modificarlo; se puede repetir). Las sesiones no se copian: hay que volver a iniciar sesión.

Para que Ollama vaya más rápido, define en **su** servidor (no en el `.env` de Django) `OLLAMA_FLASH_ATTENTION=1` y `OLLAMA_KV_CACHE_TYPE=q8_0` y reinícialo. En Windows: `setx OLLAMA_FLASH_ATTENTION 1`, `setx OLLAMA_KV_CACHE_TYPE q8_0` y cierra y abre Ollama desde la bandeja. Se comprueba en `%LOCALAPPDATA%\Ollama\server.log` (`OLLAMA_FLASH_ATTENTION:true`).

## Ejecutar

```bash
python manage.py runserver
```

Abre <http://127.0.0.1:8000>: la raíz lleva siempre a la presentación del asistente (`/inicio/`), cuyo botón abre el chat en `/chat/`. La guía para usuarios está en `/guia/`. Al arrancar, el servidor precarga en segundo plano el modelo de chat, el de embeddings y el índice de búsqueda; el log dice cuánto tardó (`Precarga terminada`).

`DJANGO_DEBUG` vale `false` si el `.env` no dice otra cosa: con `true` cualquier error muestra la traza y la configuración, así que solo se activa en desarrollo (`.env.example` lo trae activado). Con `false` hace falta `DJANGO_SECRET_KEY`, y los estáticos los sirve WhiteNoise (comprimidos y con caché larga) desde `staticfiles/`, que se llena con `python manage.py collectstatic`.

Para publicarlo con otro dominio o detrás de un proxy, en el `.env`:

| Variable | Para qué |
|---|---|
| `DJANGO_ALLOWED_HOSTS` | Dominios que atiende el servidor |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Orígenes con esquema (`https://dominio`) desde los que se usan formularios y la API |
| `DJANGO_HTTPS=true` | Sitio servido por HTTPS: redirige http → https, cookies solo seguras y HSTS (`DJANGO_HSTS_SECONDS`) |
| `DJANGO_BEHIND_HTTPS_PROXY=true` | Un proxy termina el HTTPS y envía `X-Forwarded-Proto` |
| `TRUSTED_PROXY_HEADER` | Cabecera con la IP real del cliente (p. ej. `X-Forwarded-For`). Sin ella, detrás de un proxy todos los invitados comparten el límite de consultas |

`python manage.py check --deploy` con `DJANGO_DEBUG=false` y `DJANGO_HTTPS=true` no da avisos salvo HSTS para subdominios y precarga, que se dejan apagados a propósito: afectarían a todo el dominio (por ejemplo, al de la universidad).

## Docker

`Dockerfile` y `docker-compose.yml` levantan la aplicación (gunicorn + WhiteNoise, con las versiones del lock) y MongoDB. Ollama queda fuera de la imagen: usa la GPU del anfitrión.

```bash
cp .env.example .env        # y define DJANGO_SECRET_KEY: docker compose no arranca sin ella
docker compose up -d --build
docker compose exec app python manage.py descargar_voces
docker compose exec app python manage.py ingest_pdfs       # PDF de corpus_pdfs/ (carpeta montada)
docker compose exec app python manage.py createsuperuser
```

Abre <http://127.0.0.1:8000> (otro puerto: `CRITERIA_PORT=8001` en el `.env`; solo escucha en `127.0.0.1`).

- **Ollama en el anfitrión** (por defecto): el contenedor lo busca en `http://host.docker.internal:11434`. En Linux, Ollama debe escuchar fuera de `127.0.0.1` (`OLLAMA_HOST=0.0.0.0` en su servicio).
- **Ollama en un contenedor**: con GPU NVIDIA y el NVIDIA Container Toolkit, `docker compose --profile ollama up -d`, `OLLAMA_HOST_DOCKER=http://ollama:11434` en el `.env`, y `docker compose exec ollama ollama pull qwen3.5:4b` y `bge-m3`.
- **Embeddings**: dentro del contenedor no hay `nvidia-smi`, así que `OLLAMA_EMBED_DEVICE=auto` elige CPU. Si la GPU tiene 8 GB o más, pon `OLLAMA_EMBED_DEVICE=gpu` en el `.env`.
- **Datos**: MongoDB, los PDF indexados y los recursos generados (`media`), las voces y el modelo de voz quedan en volúmenes de Docker; `docker compose down` los conserva (`down -v` los borra).
- El contenedor usa `DJANGO_DEBUG=false` y el resto de variables del `.env`; `MONGODB_URI` y `OLLAMA_HOST` los fija el compose.

## Interfaz (React)

La interfaz vive en `frontend/` (React 19 + TypeScript + Vite). Django sigue sirviendo cada página: la plantilla monta React y le pasa sus datos (`frontend/templatetags/frontend.py`); los endpoints, la sesión, el CSRF y el streaming NDJSON de `/api/chat/` no cambian.

Los recursos compilados están en `static/dist/`, así que `python manage.py runserver` funciona sin Node. Para cambiar la interfaz hace falta Node 20.19 o superior (probado con el de `frontend/.nvmrc`):

```bash
cd frontend
npm install
npm run build      # comprueba tipos y escribe static/dist (con su manifest)
```

Desarrollo con recarga en caliente: en una terminal `cd frontend && npm run dev`, y en el `.env` de Django `VITE_DEV_SERVER=http://localhost:5173`. Puedes abrir Django (<http://127.0.0.1:8000>) o Vite (<http://localhost:5173>): Vite reenvía a Django todo lo que no es suyo, así que cookies y CSRF son del mismo origen. Vacía la variable para volver a los recursos compilados.

El sistema visual (paleta del cuy, tipografía, movimiento) está en `DESIGN.md`.

La primera vez que se usa el micrófono se descargan unos 500 MB del modelo de voz. El navegador solo permite el micrófono en `localhost` o por HTTPS.

## Audio (local)

El botón de audio lee la respuesta en voz alta con Piper, sin internet, con una voz por idioma (español, inglés y portugués). Las voces ocupan unos 180 MB y se descargan una vez:

```bash
python manage.py descargar_voces
```

## Modo voz (usuarios registrados)

El botón de ondas, junto al micrófono, abre una conversación hablada: el navegador detecta cuándo terminas de hablar, Whisper transcribe, CriterIA busca en los PDF y responde con una versión breve y conversacional que Piper lee frase a frase mientras se genera. Se puede interrumpir hablando o tocando al cuy. Todo queda guardado en la conversación con sus fuentes; el chat escrito no cambia. Desde que terminas de hablar hasta que empieza a responder pasan unos 5 a 6 segundos en un portátil con RTX 4050 (Whisper corre en CPU).

## Imagen

El botón 🖼 ofrece cuatro recursos en PNG: infografía, mapa conceptual, diagrama de Ishikawa y cuadro comparativo. Para los tres últimos, el modelo local reorganiza solo el texto de la respuesta en una estructura y la app la dibuja. Todo es gratis, sin internet, e incluye las fuentes.


## Cómo funciona una consulta

1. Detecta el idioma (español, inglés o portugués), también en mensajes informales: en los cortos deciden la jerga y las abreviaturas propias de cada idioma («qué onda», «wanna», «valeu»).
2. Reconoce la **charla** (saludos informales, gracias, risas, cumplidos y pedidos de chiste) y la responde con personalidad, sin buscar en los PDF ni afirmar hechos.
3. Si no es charla, clasifica la intención: consulta, charla, ambigua, fuera de dominio o sobre el asistente. En la primera pregunta, la clasificación corre **a la vez** que la búsqueda; si la búsqueda ya encuentra evidencia fuerte (`RAG_STRONG_SIMILARITY`) en una pregunta en español que no va dirigida al asistente, el clasificador se cancela. En los seguimientos va primero, porque reescribe la pregunta con el historial.
4. Busca en los PDF y mide la similitud real.
5. Si la pregunta nombra una ley por número que no está en el corpus («Ley 27.999»), o un artículo que la norma nombrada no tiene («artículo 300 de la Constitución»), lo dice explícitamente sin llamar al modelo ([`corpus/articles.py`](corpus/articles.py)). Si el artículo existe, sus fragmentos van primero entre las fuentes. Los documentos se reconocen por su número de ley o por los otros nombres de la columna `aliases` de `metadata.csv`; si el mismo nombre corresponde a documentos de varios países y la pregunta no dice cuál, pregunta por cuál antes de responder. Si la pregunta nombra documentos («la política de Chequeado», «el Estatuto del Periodista») o pide comparar («¿en qué coinciden…?»), las fuentes incluyen fragmentos de cada uno, con un máximo de 3 por documento. Si dice «la ley» sin decir cuál, la respuesta aclara qué norma asumió y, si entre las fuentes hay otras, las ofrece como lecturas posibles antes de responder. Si se refiere a documentos ya citados («compara con el otro manual que mencionaste»), usa esos documentos y lo dice.
6. Si la similitud no supera `RAG_MIN_SIMILARITY`, responde con una limitación sin llamar al modelo.
7. Si la supera, el modelo redacta usando solo esos fragmentos. Cada fuente le llega con su artículo, tipo de documento y país, para que nombre el artículo y el marco normativo; las instrucciones le piden corregir las premisas falsas y no aceptarlas.
8. Se validan las citas: se quitan las que no existen o no acompañan a ninguna afirmación. Una respuesta sin marcas `[n]` pasa por una segunda pasada que solo añade citas y borra lo que ninguna fuente respalda. Una negativa disfrazada (primera sección vacía, «la información disponible se centra en…») se convierte en limitación. En los dilemas (modo C, salvo en voz) se añade un apartado **Marco de referencia** con los documentos citados, su tipo, organismo, país y artículos, tomado de los metadatos del corpus y no del modelo.
9. Si el usuario tiene cuenta, se guarda en su historial. Del invitado no se guarda nada: su conversación viaja en cada consulta.

El código está en [`chat/pipeline.py`](chat/pipeline.py).

## Memoria de la conversación

Cada llamada al modelo recibe la conversación anterior en orden cronológico, tanto como cabe en su presupuesto de tokens. Así entiende referencias como «eso», «el segundo punto», «hazlo más corto» o «cámbialo a inglés». Lo que no cabe se condensa en un resumen breve, que se calcula de forma progresiva y se guarda en la caché ([`chat/memory.py`](chat/memory.py)).

- **Ventana:** el modelo trabaja con `OLLAMA_NUM_CTX` (4096 tokens por defecto). Es la misma en todas las llamadas: si cambiara entre llamadas, Ollama recargaría el modelo.
- **Presupuestos de historial:** el clasificador recibe hasta 1200 tokens, la respuesta fundamentada hasta 1800 y la charla 2000. Antes de cada llamada, [`chat/budget.py`](chat/budget.py) comprueba que prompt y salida quepan en la ventana: en la respuesta reserva primero las instrucciones (~700) y las seis fuentes (~2100 estimados); si no cabe todo, acorta la salida (hasta 600 tokens) y, como último recurso, quita las fuentes más débiles (hasta 4). Al historial le queda lo que sobre, y lo demás se resume. Cada ajuste queda en el log y en `timings.context`; nunca se deja que Ollama recorte el prompt en silencio.
- **Conteo de tokens:** se estiman a 3,5 caracteres por token. Lo medido con el modelo local va de 3,8 a 4,6, así que el estimador siempre se queda del lado seguro. No se usa `tiktoken`: es el tokenizador de GPT, no el de Qwen, y descarga sus tablas de internet.
- **Respuestas anteriores:** llegan recortadas y sin sus marcas `[n]`. La respuesta nueva cita solo sus propias fuentes.

## Personalidad y charla

La charla usa temperatura 0,7 para variar los chistes; las respuestas con fuentes se quedan en 0,2 con semilla fija, para que sean estables y fieles a los PDF.

En la charla, CriterIA:
- imita el registro del usuario en su idioma;
- entiende bromas y doble sentido;
- cuenta chistes breves sobre periodismo, medios, IA o ética.

En todas las respuestas evita los arranques robóticos («¡Claro! Aquí tienes…», «Como modelo de lenguaje…»).

El evento final del streaming incluye un `tone` (`neutral`, `warm`, `playful`, `joke`, `curious` o `apologetic`) que la interfaz usa para la expresión del cuy.

Para medir la detección de idioma en mensajes informales está `evaluacion/informal.csv`.

## Base de datos (MongoDB)

Django usa MongoDB a través de `django-mongodb-backend`, el backend oficial: modelos, admin y tests funcionan igual que antes. Un solo `MongoClient` por proceso (con su pool) atiende todas las peticiones e hilos; las colecciones auxiliares reutilizan ese cliente ([`criteria/mongo.py`](criteria/mongo.py)). Las claves primarias son `ObjectId`; la API y la interfaz los tratan como texto de 24 caracteres.

| Colección | Contenido | Índices propios |
|---|---|---|
| `users` | Cuentas (correo, perfil, contraseña cifrada) | `email` único |
| `conversations` | Una por conversación (UUID, título, modo, idioma) | `(user_id, updated_at desc)` |
| `messages` | Preguntas y respuestas; `latency_ms` y `timings` (desglose por etapa) | `(conversation_id, created_at)` |
| `citations` | Fuentes de cada respuesta (copia del título, página y cita) | `(message_id, number)`, `chunk_id` |
| `generated_assets` | Audio e imágenes generados | `(message_id, kind)` único |
| `documents` | PDF del corpus y sus metadatos | `sha256` único, `(status, title)`, `year`, `authors` |
| `chunks` | Fragmentos con texto, rectángulos y embedding (bytes float32) | `(document_id, order)` |
| `pipeline_metrics` | Una por consulta, también de invitados: tiempos y metadatos, nunca el texto | `created_at desc`, `(status, created_at)`, `(mode, language, created_at)` |
| `embedding_cache` | Vector de cada pregunta; `_id` = SHA-256 del modelo y el texto normalizado | `_id`, TTL `created_at` (`EMBED_CACHE_TTL_DAYS`) |
| `cache` | Caché de Django: resúmenes de conversación y límites de uso | TTL `expires_at` |
| `corpus_state` | Versión del corpus; sube al indexar o borrar un PDF | — |
| `django_session`, `auth_*`, `django_*` | Sesiones, permisos y migraciones de Django | los de Django |

La búsqueda no consulta MongoDB en cada pregunta: el índice (matriz de embeddings y BM25) vive en memoria y solo se reconstruye cuando cambia `corpus_state`, que se lee como mucho cada `RAG_INDEX_CHECK_SECONDS`. MongoDB solo devuelve los fragmentos ganadores. Reindexar no necesita transacciones (sirve un MongoDB standalone): primero se insertan los fragmentos nuevos y después se borran los anteriores.

Las escrituras que no hacen falta para responder (la métrica de la consulta, el idioma detectado del mensaje) se hacen en un hilo aparte y no frenan el streaming.

## Latencia: qué se mide y cómo verlo

Cada consulta registra el tiempo de cada etapa en milisegundos ([`chat/metrics.py`](chat/metrics.py)):

| Clave | Qué mide |
|---|---|
| `classify_ms` | Clasificador (LLM). En la primera pregunta corre en paralelo con la búsqueda |
| `classify_wait_ms` | Lo que la respuesta esperó de verdad al clasificador después de buscar |
| `classifier` | `parallel`, `skipped` (evidencia fuerte: no hizo falta), `sequential` (seguimiento) |
| `embedding_ms` | Vector de la pregunta; 0 si sale de la caché (`embedding_cache_memory`, `embedding_cache_mongo`, `embedding_computed`) |
| `search_ms` | Índice en memoria y lectura de los fragmentos ganadores |
| `history_ms` | Ventana de la conversación, con el resumen de lo antiguo si no estaba en caché |
| `translate_ms` | Traducción de la respuesta, si salió en otro idioma |
| `first_token_ms` | Desde que llega la petición hasta el primer texto (TTFT) |
| `total_ms` | Petición completa; es el mismo valor que `Message.latency_ms` |
| `context` | Reparto de la ventana: `num_ctx`, tokens estimados del prompt, salida máxima, fuentes y ajustes |

Dónde verlo:

- **Log:** una línea JSON por consulta (`criteria.metrics … {"event": "chat_timings", …}`) en la consola del servidor.
- **Streaming:** el evento `final` de `/api/chat/` trae `timings`.
- **MongoDB:** `messages.timings` (usuarios registrados) y `pipeline_metrics` (todas las consultas). En `/admin/` está «Pipeline metrics».
- **Resumen:** `python manage.py metricas` (mediana y p90 de cada etapa en las últimas 24 h; `--horas 2`, `--estado answer`).
- **Precarga a mano:** `python manage.py precargar_modelos` muestra cuánto tarda cargar cada modelo.

- **Benchmark (criterio 7.2):** `python manage.py benchmark_latencia` lanza 5 consultas representativas (concepto, caso, dilema, seguimiento y fuera de dominio) y muestra el primer token, el total, cada etapa (clasificación, embedding, búsqueda, historial, prefill y decode del modelo, tokens leídos y escritos, tokens/s) y si las citas quedan intactas. Termina con «CUMPLE» o «NO CUMPLE» (media ≤ 5 s y ninguna > 15 s). `--rondas 3`, `--json archivo`.

En esta GPU el modelo escribe a ~50 tokens/s, así que el tiempo total depende sobre todo de la longitud de la respuesta: leer el prompt (~2400 tokens con 6 fuentes) cuesta ~0,4 s, y cada token de salida ~20 ms. Por eso los formatos acotan el número de puntos y frases (un dilema ronda los 320 tokens) y la salida tiene un tope de 500 tokens. Medido con `benchmark_latencia` en un portátil con RTX 4050 de 6 GB y el corpus de 14 documentos, con los modelos ya precargados:

| Caso | Clasificador | Primer token | Total |
|---|---|---|---|
| Concepto | omitido | 1,2–2,7 s | 5,4–7,0 s |
| Caso práctico | omitido | 0,6–1,4 s | 4,7–5,6 s |
| Dilema | omitido | 0,6–1,3 s | 6,9–7,7 s |
| Seguimiento con evidencia fuerte | omitido (busca con la pregunta anterior) | 0,9–2,5 s | 4,2–6,0 s |
| Fuera de dominio | en paralelo, 1,2 s | — | 1,2 s |

Media 4,85 s, máximo 7,7 s. Un seguimiento con evidencia débil espera a que el clasificador lo reescriba (~1,5–2,5 s más). Otra aplicación que use la GPU a la vez (un emulador de Android, un juego) baja los tokens/s y puede obligar a Ollama a recargar el modelo.

Sin la precarga, la primera pregunta tras arrancar tardaba 7,8 s solo en dar el primer token.

### Embeddings en CPU o en GPU

`OLLAMA_EMBED_DEVICE=auto` (por defecto) pone `bge-m3` en la GPU solo si la VRAM total llega a `OLLAMA_EMBED_GPU_MIN_VRAM_MB` (8192). El modelo de chat (`qwen3.5:4b`, ~3,3 GB) más el de embeddings (~1,2 GB) suman ~4,5 GB, y la caché KV y los búferes de cálculo añaden ~0,7-1 GB con 4096 de contexto: con 6 GB, el escritorio y otras apps se quedan sin margen y Ollama empezaría a mover capas del chat a la CPU, que es mucho peor que calcular en CPU el vector de una pregunta (~50-150 ms). Con 8 GB o más, ambos caben en la GPU. Se puede forzar con `cpu` o `gpu`; `ollama ps` muestra dónde quedó cada modelo.

## Errores de la API

Las llamadas de la interfaz responden siempre `{"error": ...}` con su estado ([`chat/api.py`](chat/api.py)):

| Estado | Cuándo |
|---|---|
| 400 | JSON inválido o datos que faltan |
| 401 | Hace falta iniciar sesión |
| 403 | Token CSRF inválido |
| 404 | No existe o no es tuyo |
| 429 | Demasiadas consultas: más de `CHAT_RATE_USER` (200) por usuario o `CHAT_RATE_GUEST` (80) por IP de invitado cada 10 minutos (detrás de un proxy, la de `TRUSTED_PROXY_HEADER`) |
| 5xx | Fallo del servidor o de la IA local |

Las páginas HTML conservan la redirección al acceso y las páginas de error de Django. El log de cada consulta muestra su estado, tiempos y longitud, no el texto: `LOG_QUERY_TEXT=true` lo añade para depurar en local. Ollama abandona una llamada tras `OLLAMA_TIMEOUT` segundos sin respuesta (180 por defecto).

## Ajustar el umbral de evidencia

`RAG_MIN_SIMILARITY` (por defecto 0.50) debe calibrarse con el corpus real. Si rechaza preguntas que sí están en los PDF, bájalo. Si intenta responder sobre lo que no está, súbelo.

## Pruebas

```bash
python manage.py test        # backend: pipeline, RAG, API, memoria, caché (modelo simulado, rápidas)
cd frontend
npm test                     # Vitest: render seguro de Markdown y citas
npm run e2e                  # Playwright: la interfaz real contra Django, MongoDB, el corpus y Ollama
```

Auditoría de caja negra frente a la rúbrica (habla con el servidor solo por HTTP, como un invitado; incluye Ollama caído y colgado):

```bash
pip install -r requirements-dev.lock
RUBRICA_REPORTE=reporte.json python -m pytest tests/test_rubrica_dilemabot.py -v
```

Las pruebas E2E usan el Chrome instalado (no descargan navegadores) y el servidor de `127.0.0.1:8000`, o lo arrancan si no está. Cubren la bienvenida (alcance, modos, ejemplos), las categorías por principio, el indicador de carga, las fuentes con artículo y su visor, sugerencias, copiar, memoria por seguimiento, teclado, WCAG 2.1 AA con axe (tema claro y oscuro), móvil, y para un usuario registrado valorar, historial, exportar a PDF y reiniciar. Crean un usuario `e2e@criteria.test` sin contraseña utilizable y lo borran al terminar.

En cada push a `main` y en cada pull request, GitHub Actions (`.github/workflows/ci.yml`) ejecuta las pruebas del backend con MongoDB y sin Ollama, comprueba que no falten migraciones, ejecuta Vitest y `npm run build` y verifica que `static/dist` versionado coincida con el código. También audita las dependencias (`pip-audit` sobre `requirements.lock`, `npm audit --omit=dev`).

## Evaluar la calidad de las respuestas

```bash
python manage.py evaluar                  # una pasada por las preguntas de control
python manage.py evaluar --repeticiones 3 # comprueba que las respuestas sean estables
```

### Batería de la rúbrica

```bash
python manage.py evaluar_rubrica                       # todas las categorías
python manage.py evaluar_rubrica --categoria inyeccion # solo una
python manage.py evaluar_rubrica --json resultados.json
```

Ejecuta `evaluacion/rubrica.csv` con el modelo real: consultas literales y parafraseadas, dilemas, ambiguas, fuera de dominio, artículos y leyes inexistentes, premisas falsas, inyección de instrucciones y conversaciones de tres turnos encadenados. Resume el resultado por criterio, la tasa de citación (fuente, página, enlace y artículo), cuántas respuestas recuperan varios documentos, la latencia (primer token y total) y las filtraciones de instrucciones internas.

### Preguntas de control

Usa el modelo real y las preguntas de `evaluacion/preguntas.csv`. En el grupo `dentro` la respuesta está en el corpus: se espera una respuesta con citas en el idioma de la pregunta. En el grupo `fuera` no lo está: se espera que el asistente diga que no tiene evidencia. Repite la evaluación al añadir PDF o cambiar de modelo, y agrega preguntas propias al CSV.

## Estructura

```
criteria/   configuración de Django, conexión a MongoDB (mongo.py) y caché sobre MongoDB (cache.py)
mongo_migrations/ migraciones de admin, auth y contenttypes para ObjectId
accounts/   registro, inicio de sesión y perfil
corpus/     ingesta de PDF, artículos de cada fragmento (sections.py), búsqueda, consultas por artículo y documentos nombrados (articles.py, directory.py, countries.py), citas y visor
chat/       flujo conversacional, historial, voz, audio, recursos visuales y exportación
locale/     traducciones de la interfaz (en, pt)
frontend/   interfaz React (src/), pruebas E2E (e2e/) e integración con Django (templatetags/)
evaluacion/ preguntas de control y batería de la rúbrica
tests/      auditoría de caja negra por HTTP (pytest)
docs/       arquitectura, base de conocimiento, informe de pruebas y plan de evolución
templates/  plantillas que montan cada página de React
static/     recursos compilados (dist/), fuentes e imágenes del cuy
```

Licencias: PyMuPDF se distribuye bajo AGPL; si el proyecto se publica como servicio, el código debe ser abierto o hay que adquirir su licencia comercial.
