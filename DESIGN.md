---
name: CriterIA
description: Asistente para explorar dilemas éticos en IA, comunicación y periodismo. Identidad del cuy explorador.
colors:
  # Oscuro (tema firma). Medido de las láminas del cuy.
  dark-bg: "#13100d"
  dark-surface: "#1c1814"
  dark-surface-2: "#26211b"
  dark-surface-3: "#302921"
  dark-line: "#3a3128"
  dark-line-strong: "#4d4236"
  dark-ink: "#f6e7d2"
  dark-ink-2: "#cdb89d"
  dark-ink-3: "#a08c74"
  dark-accent: "#e0843a"
  dark-accent-strong: "#ec9a55"
  dark-accent-ink: "#f0a565"
  dark-accent-soft: "#3a2414"
  dark-olive: "#8a9763"
  dark-olive-ink: "#bcc893"
  dark-olive-soft: "#262b1a"
  dark-user: "#3b4429"
  # Claro
  light-bg: "#f6eee2"
  light-surface: "#fffaf3"
  light-surface-2: "#efe4d4"
  light-surface-3: "#e6d8c4"
  light-line: "#e2d3be"
  light-line-strong: "#cdb99d"
  light-ink: "#1f1913"
  light-ink-2: "#5a4c3e"
  light-ink-3: "#6f6053"
  light-accent: "#d4711f"
  light-accent-strong: "#c0611a"
  light-accent-ink: "#9a4510"
  light-accent-soft: "#f8e0c6"
  light-olive: "#5f6b40"
  light-olive-ink: "#4d5833"
  light-olive-soft: "#e7e8d3"
  light-user: "#4a5533"
  # Comunes
  rail: "#1a1612"
  rail-dark: "#0d0b09"
  on-rail: "#f6e7d2"
  on-rail-2: "#b9a58b"
  on-accent: "#1a0e05"
  on-user: "#fbf5ea"
  cream: "#f9e3c9"
  khaki: "#e5b786"
  fur: "#d5762e"
  fur-deep: "#b65113"
  jacket: "#65371b"
  outline: "#0d0a08"
typography:
  display:
    fontFamily: "Fraunces Variable, Georgia, serif"
    fontSize: "2rem"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Fraunces Variable, Georgia, serif"
    fontSize: "1.25rem"
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: "-0.01em"
  body:
    fontFamily: "Public Sans, system-ui, sans-serif"
    fontSize: "0.97rem"
    fontWeight: 400
    lineHeight: 1.65
  label:
    fontFamily: "Public Sans, system-ui, sans-serif"
    fontSize: "0.84rem"
    fontWeight: 600
    lineHeight: 1.3
  code:
    fontFamily: "JetBrains Mono, ui-monospace, monospace"
    fontSize: "0.84rem"
    fontWeight: 450
    lineHeight: 1.55
rounded:
  xs: "6px"
  sm: "10px"
  md: "14px"
  lg: "20px"
  xl: "26px"
  pill: "999px"
spacing:
  "1": "4px"
  "2": "8px"
  "3": "12px"
  "4": "16px"
  "5": "20px"
  "6": "24px"
  "8": "32px"
  "10": "40px"
components:
  button-primary:
    backgroundColor: "{colors.light-accent}"
    textColor: "{colors.on-accent}"
    rounded: "{rounded.md}"
    height: "44px"
    padding: "0 18px"
  button-primary-hover:
    backgroundColor: "{colors.light-accent-strong}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.light-ink}"
    rounded: "{rounded.sm}"
    height: "36px"
  icon-button:
    textColor: "{colors.light-ink-2}"
    rounded: "{rounded.sm}"
    size: "36px"
  user-bubble:
    backgroundColor: "{colors.light-user}"
    textColor: "{colors.on-user}"
    rounded: "{rounded.lg}"
    padding: "11px 16px"
  composer:
    backgroundColor: "{colors.light-surface}"
    rounded: "{rounded.xl}"
    padding: "12px"
  source-card:
    backgroundColor: "{colors.light-surface}"
    rounded: "{rounded.md}"
    padding: "10px 12px"
  sidebar:
    backgroundColor: "{colors.rail}"
    textColor: "{colors.on-rail}"
    width: "288px"
---

# Sistema visual de CriterIA

## Overview

CriterIA es una herramienta de consulta (modo **Operate**): se trabaja con ella durante una clase, una tarea o una decisión editorial. La identidad nace de las láminas del **cuy explorador**: insignias redondas con contorno casi negro, pelaje naranja, cara crema, sombrero caqui y fondos oliva. La interfaz traduce esa insignia a una mesa de campo: fondo carbón cálido (tema firma) o papel crema (tema claro), naranja para **acción y evidencia**, oliva para **lo que escribes tú** y para los estados correctos.

El gesto propio se mantiene: **la evidencia se ve**. Cada cita `[n]` ilumina su fuente y el visor subraya el pasaje del PDF como un marcador naranja.

Todo el frontend vive en [frontend/](frontend/) (React 19 + TypeScript + Vite). Los tokens están en [frontend/src/styles/tokens.css](frontend/src/styles/tokens.css); los componentes los consumen siempre por variable CSS.

## Colors

Los valores exactos están en el frontmatter. Papeles:

| Papel | Token | Oscuro | Claro | Uso |
|---|---|---|---|---|
| Fondo y superficies | `--bg`, `--surface`, `--surface-2/3` | carbón cálido | papel crema | Lectura, tarjetas, campos |
| Estructura | `--rail` | `#0d0b09` | `#1a1612` | Barra lateral, columna del acceso, modo voz. Siempre oscura, como el escudo |
| Texto | `--ink`, `--ink-2`, `--ink-3` | crema | tinta café | Principal, secundario, terciario (≥ 4.5:1 sobre `--bg`) |
| Acción y evidencia | `--accent` | `#e0843a` | `#d4711f` | Enviar, botón principal, número de cita, marcador del PDF, foco |
| Texto naranja | `--accent-ink` | `#f0a565` | `#9a4510` | Naranja legible en texto pequeño |
| Tu voz | `--user` | `#3b4429` | `#4a5533` | Burbuja del usuario (oliva de los fondos de las láminas) |
| Correcto | `--olive`, `--olive-ink` | | | IA activa, fuente localizada, copiado |

Avisos de estado: ambigua en ámbar, fuera de dominio en taupe, sin evidencia en oliva, error en rojo teja. Solo donde comunican algo.

Reglas:

- El naranja es para **acción principal y evidencia**. Nunca decoración ni fondos grandes.
- Texto naranja sobre papel: siempre `--accent-ink`. `--accent` solo como relleno de botón (con `--on-accent`) o en trazos.
- Nunca un color literal en un componente: tokens. El tema oscuro se define en dos sitios (`prefers-color-scheme` y `[data-theme="dark"]`); un token nuevo va en ambos.
- Las selecciones de texto, el cursor de escritura, las barras de desplazamiento y los anillos de foco usan la paleta.
- Los recursos generados (infografía, mapa conceptual, Ishikawa, cuadro y PDF exportado) usan la misma paleta: [chat/infographic.py](chat/infographic.py), [chat/visuals.py](chat/visuals.py), [chat/export.py](chat/export.py).

## Typography

- **Fraunces** (variable, eje `SOFT` al máximo): marca, bienvenida, títulos de diálogos, del visor y de la guía. Sus remates suaves repiten la forma redondeada de las insignias. Peso 600, tracking −0.01 a −0.02 em.
- **Public Sans**: toda la interfaz y el texto de las respuestas. Pensada para lectura larga y trámites.
- **JetBrains Mono**: solo código, BibTeX y RIS.

Fuentes locales con licencia SIL OFL (Fraunces se empaqueta con Vite; Public Sans y JetBrains Mono en `static/fonts/`). Escala fija en rem, razón ~1.2. Cifras que cambian (páginas, similitud, segundos, contadores) con `tabular-nums`. Medida de las respuestas: 68ch como máximo.

## Layout

| Ancho | Comportamiento |
|---|---|
| ≥ 1180 px | Barra lateral fija (288 px), conversación (máx. 760 px) y visor de fuentes en tres columnas |
| ≤ 1179 px | El visor pasa a hoja lateral sobre la conversación |
| ≤ 1023 px | La barra lateral pasa a cajón con velo |
| ≤ 719 px | Celular: visor y diálogos como hojas desde abajo; los modos se compactan; estado y «Exportar» solo con icono; el acceso se apila |

Detalles para celular: `100dvh`, `env(safe-area-inset-*)`, campos de 16 px (sin zoom en iOS), sin destello al tocar, `hover` solo con puntero fino, `theme-color` por página y tema.

## Elevation & Depth

Profundidad por **superficie, no por sombra**: el fondo es la mesa, las tarjetas son papel apoyado. Sombras cálidas (`rgba(26,18,10,…)`) con desplazamiento y desenfoque, nunca halos de color:

- `--shadow-sm`: botones y tarjetas en reposo.
- `--shadow-md`: compositor y menús.
- `--shadow-lg`: visor, diálogos y hojas.

## Shapes

- Insignia: la mascota siempre va en su disco o escudo recortado del original, con su contorno oscuro. El avatar de cada respuesta es un disco de 32 px.
- Radios: 10 px controles pequeños, 14 px tarjetas y botones, 20 px burbujas, 26 px el compositor, píldora para chips y el selector de modo.
- Bordes de 1 px en `--line`. Sin bordes laterales de color.

## Components

### Mascota (el cuy)

Cada pose tiene un papel. No se usa como decoración fuera de estos sitios.

| Archivo (`static/img/cuy/`) | Dónde |
|---|---|
| `cuy-perfil` | Marca en la barra lateral, favicon e íconos de la app |
| `cuy-escudo` | Marca institucional del acceso y de las páginas de lectura; cabecera de infografías, diagramas y PDF (`criteria-emblema-hd.png`) |
| `cuy-saludo` | Columna del acceso |
| `cuy-explorador` | Avatar de cada respuesta |
| `cuy-estudia` (gafas) | Avatar mientras piensa |
| `cuy-montana` | Biblioteca |

### El cuy con 20 expresiones

[frontend/src/components/CuyMascot.tsx](frontend/src/components/CuyMascot.tsx) muestra al cuy con 20 poses ilustradas en `static/img/cuy/poses/` (WebP con transparencia real, 424 KB en total). Todas comparten el encuadre de 314 × 251, así que el cuy no salta de sitio al cambiar. El cuerpo está cortado por abajo, como si estuviera detrás de un borde.

- **Dónde:** grande en la bienvenida (210 px, sobre una línea de horizonte) y, en cuanto hay mensajes, posado sobre el borde del compositor (112 px; 88 px en celular). Al empezar una conversación se asoma desde detrás del borde con un muelle.
- **Cambio de expresión:** cruce rápido. La pose nueva entra con un micro-rebote de muelle (escala 0,94 → 1, 300 ms) y la anterior se desvanece en 140 ms. Cada expresión suma su gesto de entrada (WAAPI `composite: "add"`): saltito al alegrarse, sobresalto al sorprenderse, sacudida al impactarse o enfadarse, hundimiento al entristecerse. También tiene su bucle sutil: respirar, mecerse al pensar, teclear, masticar o respirar lento dormido.
- **Hablar:** alterna `speaking` e `idle` en cada sílaba. Las sílabas salen del ritmo real con que aparece el texto (cada 95–165 ms); el cambio se escribe en un atributo del nodo, sin render de React.
- **Al pasar el puntero** se eleva un poco; **al tocarlo** se aplasta como un muelle y reacciona.

| Pose | Expresión | Cuándo |
|---|---|---|
| 1,1 | `idle` | En reposo; inclinado hacia el cuadro cuando escribes (`listening`) |
| 1,2 | `happy` | Respuesta con evidencia (1,4 s, con saltito) |
| 1,3 | `cool` | Tras una respuesta sobre código, o al tocarlo tres veces seguidas |
| 1,4 | `thinking` | Mientras Django procesa la pregunta |
| 2,1 | `celebrate` | Saludo o despedida |
| 2,2 | `thumbs_up` | Al copiar, valorar como útil o tocarlo |
| 2,3 | `annoyed` | Enviar sin texto, demasiadas peticiones (429) o seis toques seguidos |
| 2,4 | `sad` | Fallo de red o del servidor; se queda así hasta reintentar |
| 3,1 | `surprised` | Avisos: fuera de dominio o sin evidencia; también al despertar |
| 3,2 | `sleeping` | A los 45 s sin actividad; despierta al escribir |
| 3,3 | `love` | Cuando le das las gracias |
| 3,4 | `shy` | Ante un cumplido |
| 4,1 | `shocked` | Fallo inesperado (el stream se corta sin respuesta) |
| 4,2 | `coding` | Pensando o respondiendo sobre código |
| 4,3 | `snacking` | Si la espera pasa de 9 s |
| 4,4 | `sipping` | A los 25 s en reposo |
| 5,1 | `peeking` | Al entrar y al plegar la barra lateral |
| 5,2 | `chill` | Después de alegrarse por una respuesta (2,4 s) |
| 5,3 | `speaking` | Alterna con `idle` (y a veces `celebrate`) mientras el texto aparece |
| 5,4 | `confused` | Pregunta ambigua, error de validación (400) o tiempo agotado |

La expresión vive fuera de React, en [frontend/src/lib/activity.ts](frontend/src/lib/activity.ts). El chat le avisa (`submit`, primer token, `finish`, `fail` con el tipo de fallo, `settle`), el compositor le dice si escuchas o si intentas enviar vacío, y los botones de copiar y valorar lo alegran. El cuy, el fondo y la voz se suscriben por su cuenta, así que el streaming no los vuelve a renderizar.

### La voz del cuy

[frontend/src/lib/cuyVoice.ts](frontend/src/lib/cuyVoice.ts) sintetiza la voz con Web Audio, sin archivos:

- **Sílabas tipo «cui»:** triángulo en una escala pentatónica sobre 660 Hz, deslizamiento hacia arriba de 8–16 %, envolvente de 65–110 ms y paso bajo a 2,3 kHz.
- **Motivos breves por emoción:** alegría (arpegio ascendente), pensar (dos «mmm» suaves), sorpresa (subida rápida), tristeza (bajada con vibrato), cariño (dos notas cálidas con vibrato), toque («¡cui!»), y otros.
- **Volumen y protecciones:** volumen bajo con un compresor al final. Solo suena tras un gesto del usuario (política de reproducción automática), con la pestaña visible y con el modo voz cerrado, para no mezclarse con la voz de CriterIA ni disparar su detección de interrupciones.
- **Silencio:** el botón junto al cuy silencia o activa la voz; la preferencia se guarda en `localStorage`.

### Atmósfera

[frontend/src/components/AmbientBackground.tsx](frontend/src/components/AmbientBackground.tsx) vive detrás de la columna de conversación (`z-index: -1` dentro de un `isolation: isolate`, `pointer-events: none`, `contain: strict`):

- tres luces difusas (naranja, oliva y caqui, al 8–18 %) que derivan en ciclos de 22, 28 y 34 s;
- una retícula de puntos de cuaderno de campo, desvanecida hacia los bordes, y grano fino al 5 %, ambos estáticos;
- un aura junto al compositor que cambia con el ánimo: tranquila en reposo, más viva al escribir, respira al pensar (2,4 s), late con el texto al hablar, cálida al alegrarse y casi apagada tras un error;
- en escritorio, un paralaje muy amortiguado con el puntero (interpolación al 6 % por fotograma).

Con movimiento reducido las luces quedan quietas, no hay paralaje ni pulso y los estados son solo fundidos.

### Conversación

- **Envío**: con texto válido, el botón de enviar rebota con un muelle (0,84 → 1). Al enviar, el campo se vacía al instante, el botón se convierte en «detener» (cruce de íconos con desenfoque) con un aro naranja que gira mientras responde, y un segundo envío queda bloqueado. Tu burbuja entra desde abajo a la derecha (10 px, escala 0.97 → 1, 260 ms).
- **Pensando**: el bloque de la respuesta aparece al momento con el cuy de gafas dentro de un aro naranja punteado que gira, la etapa real del backend («Analizando», «Buscando», «Redactando», «Traduciendo») con cruce suave, una onda de tres puntos (cada punto es una etapa; los completados en naranja), los segundos transcurridos a partir de 3 s, un aviso a partir de 9 s si la IA local tarda más de lo normal y tres líneas de esqueleto con brillo que reservan el alto: cuando llega el texto no hay salto.
- **Streaming**: el texto se revela a un ritmo constante que se adapta a lo pendiente (no a golpes de red) y los bloques nuevos (párrafos, listas, citas) entran con opacidad y 4 px. Un cursor naranja respira al final. Si la respuesta llega en bloque, el esqueleto cruza a la respuesta sin corte.
- **Desplazamiento**: sigue los mensajes nuevos mientras estás abajo; si subes a leer, se detiene y aparece «Ir al final» (con punto naranja si llegó contenido nuevo).
- **Acciones**: copiar (el ícono cambia a ✓ con escala y desenfoque), valorar, regenerar, audio y recurso visual (menú que crece desde su botón). Las fuentes se pliegan y despliegan.
- **Historial**: cambiar de conversación no recarga la página; la conversación cruza con View Transitions y el indicador de la activa se desliza. Una conversación nueva entra deslizándose en la lista. En celular, el velo del cajón desenfoca 3 px.
- **Error**: la tarjeta entra con una sacudida horizontal amortiguada (5 → 4 → 2 → 1 px, 600 ms); el ícono de reintentar gira al pasar el puntero.
- **Bloques de código**: encabezado con el lenguaje y botón de copiar (cruza a ✓); los de más de 14 líneas se muestran plegados con un degradado y se despliegan con una transición de altura (la única, junto al plegado de fuentes).
- **Bienvenida**: entra como una ola con huecos que se acortan (0, 60, 110, 150, 185, 215 y 240 ms); el cuy y el título suben más que el resto. Las tarjetas de modo se elevan 2 px con un brillo de borde naranja al pasar el puntero.

### Modo voz

Pantalla completa en el negro cálido de la insignia (`#131210`, superficies `#1D1B18`), igual en ambos temas. Vive en [frontend/src/pages/chat/voice/](frontend/src/pages/chat/voice/) y separa cuatro piezas para no renderizar a 60 fps:

- el **motor** (`engine.ts`): escucha, Whisper, consulta y Piper;
- la **cara del cuy** (`voiceFace.ts`): elige cuál de sus 16 fotos se ve;
- el **bus de niveles** (`meter.ts`): reparte el audio de cada fotograma; anillos, halo, ecualizador e inclinación del cuy escriben `transform` en sus nodos;
- la **interfaz React**: solo se entera de la fase, los textos y la pausa.

**El retrato.** El medallón muestra 16 fotos del cuy (`static/img/cuy/voz/`, WebP con transparencia real, 448 KB). Venían desplazadas hasta 15 px entre sí y se alinearon al píxel, así el cuy no salta al cambiar de foto. El corte recto de la lámina queda bajo el borde del círculo, que lo funde con un borde suave.

- **Fotos apiladas:** el componente (`CuyPortrait`) apila las 16 y cambia de una a otra en el DOM, sin renders.
- **Cambio de gesto:** la foto nueva aparece encima en 140 ms (la anterior sigue debajo, así no hay bajón a mitad del cruce) y el retrato da un micro-rebote de muelle con una leve inclinación que alterna de lado.
- **Boca al hablar:** el mismo cruce en 80 ms, sin rebote.
- **Capas, cada una moviendo solo `transform`:** inclinación hacia tu voz (JS), pose por fase (CSS), bucle (respira 1 → 1,025, se mece, asiente) y rebotes (WAAPI).

| Fase | Anillos y halo | El cuy |
|---|---|---|
| Al abrir | el medallión crece con un muelle desde 0,82; los anillos se abren de dentro hacia fuera (70 ms entre uno y otro); la botonera sube | `smile` y luego `attentive` |
| Escuchando | los anillos y un halo vivo se expanden y brillan con la amplitud del micrófono (doble suavizado); 8 destellos se encienden con tu voz | `attentive`, respirando e inclinado hacia lo que oye; `wow` ante un golpe de voz muy por encima de tu nivel (como mucho cada 8 s); `gasp` si lo que dijiste tiene exclamaciones |
| Transcribiendo | — | `curious` |
| Pensando | los anillos punteados giran en sentidos opuestos y laten; el disco respira y un brillo recorre su borde | `ponder` (Conceptos), `curious` (Casos) o ambos alternando cada 1,8 s (Dilemas), meciéndose; un «mmm» suave |
| Respondiendo | cada subida de la voz emite una onda concéntrica; el halo late | la boca sigue la envolvente real de la voz en cuatro niveles: `attentive` · `murmur`/`smile` · `talk`/`chatter` · `excited`/`chatter`, alternando fotos dentro de cada nivel y, de vez en cuando, una risita (`giggle`); cada foto dura al menos 95 ms |
| Fin de turno | — | `content` si le agradeciste; `giggle` ante un cumplido; `laugh` tras un chiste; `excited` si la respuesta tuvo 4 o más fuentes, si no `smile`; `curious` si la pregunta fue ambigua; `gasp` sin evidencia o con un error |
| Inactividad | — | a los 40 s sin voz se duerme (`serene` con algún bostezo `yawn`); despierta con `wow` al volver a hablarle |
| En pausa | anillos casi apagados | el retrato en gris y quieto |

- **Tocar al cuy:**
  - si escucha, reacciona con una foto simpática (`laugh`, `giggle`, `excited` o `content`) y un «¡cui!»;
  - si habla o piensa, lo interrumpe y se sobresalta (`gasp`).
- **Cambio de modo:** el medallión late una vez y el halo cambia de tinte.
- **Cabecera:** a la izquierda, «Modo voz» con un ecualizador de 5 barras que sigue el nivel real. A la derecha, el selector Conceptos · Casos · Dilemas con una píldora que se desliza con muelle y el botón de subtítulos (se recuerda la preferencia).
- **Botonera (`VoiceDock`):** vidrio oscuro cálido (desenfoque de 18 px) flotando sobre el halo, con tres botones:
  - volver al chat escrito: se eleva 2 px al pasar el puntero; cierra el modo voz y deja el foco en el compositor, al final de la conversación, que ya contiene lo hablado;
  - micrófono: naranja, con un aro que late mientras escucha, rojo teja en pausa;
  - terminar: la ✕ gira 90° al pasar el puntero.

  Al pulsar, escala 0,95.
- **Salida:** todo se va a la vez en 300 ms (el medallión se encoge a 0,9, los anillos a 0,86, la botonera baja) antes de desmontarse.
- **Subtítulos:** la frase que dice CriterIA se revela palabra a palabra, repartida en la duración real de su audio. Lo que entendió va entre comillas.
  - Estado, lo entendido (2 líneas), la frase (3 líneas, más pequeña si es larga) y la ayuda tienen alturas fijas, así el medallión nunca se mueve.
  - Ocultarlos los deja invisibles sin quitar su espacio.
- **Altura de pantalla:** el medallión se adapta a la altura (entre 150 y 270 px), así la columna cabe entre cabecera y botonera.

En el modo voz el cuy solo hace dos sonidos propios: el «mmm» al pensar y el «¡cui!» al tocarlo (0,1 s, por debajo de los 0,2 s que exige la detección de voz). Cualquier otro se mezclaría con la voz de CriterIA o se colaría en lo que dices.

No hay transcripción parcial mientras hablas: Whisper transcribe en el servidor al terminar la frase, y el reconocimiento de voz del navegador enviaría el audio fuera del equipo.

### Stickers y reacciones

Los 20 stickers del cuy están en `static/img/cuy/stickers/`, recortados con transparencia real. El catálogo, las etiquetas y los comentarios del bot (ES/EN/PT) viven en [frontend/src/lib/stickers.ts](frontend/src/lib/stickers.ts). Las etiquetas impresas en el dibujo están en español; el texto alternativo va en el idioma de la interfaz.

- **Bandeja (`StickerPicker`):** botón junto al micrófono. Se abre como popover que crece desde su botón, con cinco pestañas por emoción:
  - Alegría;
  - Cariño;
  - Calma;
  - Estudio;
  - Avisos.

  Se maneja con flechas, Tab y Escape.
- **Enviar un sticker:** entra sin burbuja, «estampándose»: cae girado desde 1,32×, rebota con un muelle, deja un aro y suelta 9 partículas de la paleta en el impacto. El bot contesta a los 0,95 s con un sticker que le hace juego y un comentario breve en el idioma de la conversación; el cuy del borde pone la expresión del sticker. No se envía nada al backend.
- **El bot reacciona por su cuenta:**
  - **Con un sticker después de su respuesta** cuando le agradeces, le haces un cumplido o te ríes, o al llegar a 3 y 10 respuestas con fuentes.
  - **Con un mini sticker en tu pregunta:**
    - «Idea» si propones algo;
    - «¡Perfecto!» al confirmar un caso con 2 o más fuentes;
    - «¿Duda?» ante un dilema sin evidencia;
    - «Genial» si la respuesta tuvo 4 o más fuentes.

    Como mucho una vez cada 3 preguntas, salvo «Idea».
- **Tus reacciones:** el botón de cara con «+» (junto a tu burbuja al pasar el puntero, y en las acciones de cada respuesta) abre la bandeja con una pestaña «Rápidas». La reacción aparece en la esquina del mensaje con un pop y un sonido suave; tocarla la quita.
- **Dónde se guardan:** con cuenta, en este navegador (`localStorage`, por conversación, máximo 150 stickers y 300 reacciones), porque el backend no cambia. Como invitado, solo durante la sesión, como la conversación. Al borrar una conversación se borran sus stickers.
- Las claves de los mensajes salen del rol, el contenido y su número de aparición ([frontend/src/lib/messageKeys.ts](frontend/src/lib/messageKeys.ts)): son las mismas antes y después de recargar.

### Movimiento

- Curvas: `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)` para entradas e interacciones, `--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1)` para lo que se mueve en pantalla, `--ease-drawer: cubic-bezier(0.32, 0.72, 0, 1)` para cajón y hojas.
- Duraciones: 120–160 ms al pulsar, 150–250 ms en menús y estados, 220–320 ms en hojas y diálogos. El cambio de tema (380 ms) es la excepción.
- Solo `transform`, `opacity`, `filter` (desenfoque ≤ 4 px) y `clip-path`. La única altura animada es el plegado de fuentes (`grid-template-rows`).
- Al pulsar: escala 0.94–0.98. Nada nace de `scale(0)`; los menús crecen desde su botón.
- Solo se anima lo nuevo. El historial cargado no se anima.
- El cambio de tema se revela en círculo desde el botón (View Transitions).
- `prefers-reduced-motion: reduce`: sin desplazamientos ni giros; quedan los cambios de opacidad y el texto aparece completo.

## Do's and Don'ts

- Sí: tokens siempre; `:focus-visible` en todo control; nombres accesibles en botones con ícono; `aria-live` para estados y respuestas.
- Sí: la mascota recortada del original con su contorno, nunca redibujada.
- No: etiquetas pequeñas encima de los títulos, bordes laterales de color, texto con degradado, emojis como íconos.
- Vidrio solo donde hace un trabajo: la botonera del modo voz flota sobre el halo animado. En ningún otro sitio.
- No: el naranja como fondo de secciones, ni animar al usar el teclado (atajos, Enter para enviar): la respuesta del sistema es inmediata.
