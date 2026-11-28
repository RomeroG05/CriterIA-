# CriterIA

Chatbot web para comprender y analizar dilemas éticos sobre inteligencia artificial, comunicación y periodismo. Responde **solo con los PDF del corpus**, cita la página de cada afirmación y dice «no tengo evidencia» cuando no la encuentra. Proyecto del Reto 2026, UTPL.

| Parte | Tecnología |
| --- | --- |
| Web | Django 6.1 (backend, sesiones, CSRF y streaming) + React 19 con TypeScript, compilado con Vite |
| Modelo de chat | `qwen3.5:4b` en Ollama, 100 % local |
| Búsqueda en los PDF | `bge-m3` (semántica) + BM25 (léxica) |
| Voz a texto | `faster-whisper`, local |
| Lectura en voz alta | Piper, local |
| Recursos visuales | Infografía, mapa conceptual, Ishikawa y cuadro comparativo, locales |

## Instalación

Requisitos: Python 3.13, [Ollama](https://ollama.com) y `ffmpeg`. El modelo de chat necesita unos 4 GB de VRAM.

```bash
ollama pull qwen3.5:4b
ollama pull bge-m3

python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

python manage.py migrate
python manage.py descargar_voces   # voces locales para el audio
python manage.py createsuperuser   # para entrar a /admin/
```

## Cargar los PDF

1. Copia los PDF en `corpus_pdfs/`. No están en el repositorio por derechos de autor y tamaño: pídelos al equipo.
2. `corpus_pdfs/metadata.csv` ya trae título, autor y año de los PDF actuales. Para un PDF nuevo, agrega una fila con su nombre de archivo exacto. Sin autor y año, las citas salen incompletas y la interfaz lo advierte.
3. Indexa:

```bash
python manage.py ingest_pdfs
```

Puedes repetir el comando: solo procesa los archivos nuevos y actualiza los metadatos. Con `--reindex` reprocesa todo. También se pueden subir PDF desde `/admin/`.

Para PDF escaneados hace falta OCR en español y portugués. En Fedora: `sudo dnf install tesseract-langpack-spa tesseract-langpack-por`.

## Ejecutar

```bash
python manage.py runserver
```

Abre <http://127.0.0.1:8000>. La guía para usuarios está en `/guia/`.

## Interfaz (React)

La interfaz vive en `frontend/` (React 19 + TypeScript + Vite). Django sigue sirviendo cada página: la plantilla monta React y le pasa sus datos (`frontend/templatetags/frontend.py`); los endpoints, la sesión, el CSRF y el streaming NDJSON de `/api/chat/` no cambian.

Los recursos compilados están en `static/dist/`, así que `python manage.py runserver` funciona sin Node. Para cambiar la interfaz hace falta Node 20.19 o superior:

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
3. Si no es charla, clasifica la intención: consulta, charla, ambigua, fuera de dominio o sobre el asistente.
4. Busca en los PDF y mide la similitud real.
5. Si no supera `RAG_MIN_SIMILARITY`, responde con una limitación sin llamar al modelo.
6. Si la supera, el modelo redacta usando solo esos fragmentos.
7. Se validan las citas: una respuesta sin citas válidas se convierte en limitación.
8. Si el usuario tiene cuenta, se guarda en su historial. Del invitado no se guarda nada: su conversación viaja en cada consulta.

El código está en [`chat/pipeline.py`](chat/pipeline.py).

## Memoria de la conversación

Cada llamada al modelo recibe la conversación anterior en orden cronológico, tanto como cabe en su presupuesto de tokens. Así entiende referencias como «eso», «el segundo punto», «hazlo más corto» o «cámbialo a inglés». Lo que no cabe se condensa en un resumen breve, que se calcula de forma progresiva y se guarda en la caché ([`chat/memory.py`](chat/memory.py)).

- **Ventana:** el modelo trabaja con `OLLAMA_NUM_CTX` (8192 tokens).
- **Presupuestos de historial:** el clasificador recibe hasta 1200 tokens, la respuesta fundamentada 1800 (junto a sus instrucciones, seis fragmentos de los PDF y la salida) y la charla 2000.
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

## Errores de la API

Las llamadas de la interfaz responden siempre `{"error": ...}` con su estado ([`chat/api.py`](chat/api.py)):

| Estado | Cuándo |
|---|---|
| 400 | JSON inválido o datos que faltan |
| 401 | Hace falta iniciar sesión |
| 403 | Token CSRF inválido |
| 404 | No existe o no es tuyo |
| 429 | Demasiadas consultas |
| 5xx | Fallo del servidor o de la IA local |

Las páginas HTML conservan la redirección al acceso y las páginas de error de Django. Ollama abandona una llamada tras `OLLAMA_TIMEOUT` segundos sin respuesta (180 por defecto).

## Ajustar el umbral de evidencia

`RAG_MIN_SIMILARITY` (por defecto 0.50) debe calibrarse con el corpus real. Si rechaza preguntas que sí están en los PDF, bájalo. Si intenta responder sobre lo que no está, súbelo.

## Pruebas

```bash
python manage.py test
```

## Evaluar la calidad de las respuestas

```bash
python manage.py evaluar                  # una pasada por las preguntas de control
python manage.py evaluar --repeticiones 3 # comprueba que las respuestas sean estables
```

Usa el modelo real y las preguntas de `evaluacion/preguntas.csv`. En el grupo `dentro` la respuesta está en el corpus: se espera una respuesta con citas en el idioma de la pregunta. En el grupo `fuera` no lo está: se espera que el asistente diga que no tiene evidencia. Repite la evaluación al añadir PDF o cambiar de modelo, y agrega preguntas propias al CSV.

## Estructura

```
criteria/   configuración de Django
accounts/   registro, inicio de sesión y perfil
corpus/     ingesta de PDF, búsqueda, citas y visor de páginas
chat/       flujo conversacional, historial, voz, audio, recursos visuales y exportación
locale/     traducciones de la interfaz (en, pt)
frontend/   interfaz React (src/) e integración con Django (templatetags/)
templates/  plantillas que montan cada página de React
static/     recursos compilados (dist/), fuentes e imágenes del cuy
```

Licencias: PyMuPDF se distribuye bajo AGPL; si el proyecto se publica como servicio, el código debe ser abierto o hay que adquirir su licencia comercial.
