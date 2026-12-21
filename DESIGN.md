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
  dark-rail: "#0d0b09"
  dark-on-rail: "#f6e7d2"
  dark-on-rail-2: "#b9a58b"
  # Claro editorial: pergamino, café y terracota (biblioteca ilustrada)
  light-bg: "#f7efe2"
  light-surface: "#fbf4e8"
  light-surface-2: "#f3e7d3"
  light-surface-3: "#efe2ce"
  light-line: "#dfcbb0"
  light-line-strong: "#c8a986"
  light-ink: "#2b1b12"
  light-ink-2: "#5a4030"
  light-ink-3: "#765a45"
  light-rail: "#efe2ce"
  light-rail-line: "#dfcbb0"
  light-on-rail: "#2b1b12"
  light-on-rail-2: "#6b5240"
  light-accent: "#d96b27"
  light-accent-strong: "#c25a1c"
  light-accent-deep: "#b8551b"
  light-accent-ink: "#9e4a16"
  light-accent-soft: "#f6dfc4"
  light-olive: "#6b7a3a"
  light-olive-ink: "#4f5a2e"
  light-olive-soft: "#e5eccb"
  light-user: "#4a5533"
  light-composer: "#f6ecdc"
  # Comunes
  on-accent-deep: "#fff8ee"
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
    backgroundColor: "{colors.light-composer}"
    border: "1px {colors.light-line-strong} + aro interior a 4 px"
    rounded: "24px"
    padding: "12px"
  mode-pill-active:
    backgroundColor: "{colors.light-accent-deep}"
    textColor: "{colors.on-accent-deep}"
    rounded: "{rounded.pill}"
    height: "36px"
  welcome-example:
    backgroundColor: "{colors.light-surface}"
    rounded: "10px"
    minHeight: "42px"
  source-card:
    backgroundColor: "{colors.light-surface}"
    rounded: "{rounded.md}"
    padding: "10px 12px"
  sidebar:
    backgroundColor: "{colors.light-rail}"
    textColor: "{colors.light-on-rail}"
    width: "288px"
---

# Sistema visual de CriterIA

## Overview

CriterIA es una herramienta de consulta (modo **Operate**): se trabaja con ella durante una clase, una tarea o una decisión editorial. La identidad nace de las láminas del **cuy explorador**: insignias redondas con contorno casi negro, pelaje naranja, cara crema, sombrero caqui y fondos oliva. La interfaz traduce esa insignia a una biblioteca de estudio: de noche, carbón cálido con la biblioteca en penumbra (tema firma); de día, un tema **editorial y académico** en pergamino, café y terracota, con la misma biblioteca ilustrada a plena luz. En ambos, naranja para **acción y evidencia**, oliva para **lo que escribes tú** y para los estados correctos.

**La conversación es seria, no sosa.** La usan periodistas y profesionales: es una mesa de trabajo en una biblioteca. La riqueza visual viene de **ilustración editorial** (la biblioteca de estudio detrás del título, libros, prensa y el pensador en las tarjetas de modo, el campus en sepia en la barra), nunca de la mascota: el cuy queda en el **logo** (`cuy-perfil`) y en el avatar de cada respuesta, sin asomarse, sin sonidos y sin stickers propios en el chat escrito. La procedencia siempre a la vista (la línea bajo el compositor y las citas completas) y la voz del asistente neutra y precisa. El encanto queda para la landing (`/inicio/`).

El gesto propio se mantiene: **la evidencia se ve**. Cada cita `[n]` ilumina su fuente y el visor subraya el pasaje del PDF como un marcador naranja.

Todo el frontend vive en [frontend/](frontend/) (React 19 + TypeScript + Vite). Los tokens están en [frontend/src/styles/tokens.css](frontend/src/styles/tokens.css); los componentes los consumen siempre por variable CSS.

## Colors

Los valores exactos están en el frontmatter. Papeles:

| Papel | Token | Oscuro | Claro | Uso |
|---|---|---|---|---|
| Fondo y superficies | `--bg`, `--surface`, `--surface-2/3` | carbón cálido | papel crema | Lectura, tarjetas, campos |
| Estructura | `--rail` | `#0d0b09` | `#efe2ce` | Barra lateral y columna del acceso. En oscuro, el negro del escudo; en claro, pergamino con borde `#dfcbb0` |
| Texto | `--ink`, `--ink-2`, `--ink-3` | crema | tinta café | Principal, secundario, terciario (≥ 4.5:1 sobre `--bg`) |
| Acción y evidencia | `--accent` | `#e0843a` | `#d96b27` | Enviar, botón principal, número de cita, marcador del PDF, foco |
| Texto naranja | `--accent-ink` | `#f0a565` | `#9e4a16` | Naranja legible en texto pequeño; insignia de las tarjetas |
| Terracota de relleno | `--accent-deep` + `--on-accent-deep` | `#b8551b` | `#b8551b` | Píldora de modo activa y botón de enviar, con texto crema (4,6:1) |
| Tu voz | `--user` | `#3b4429` | `#4a5533` | Burbuja del usuario (oliva de los fondos de las láminas) |
| Correcto | `--olive`, `--olive-ink` | | | IA activa, fuente localizada, copiado |

Avisos de estado: ambigua en ámbar, fuera de dominio en taupe, sin evidencia en oliva, error en rojo teja. Solo donde comunican algo.

Reglas:

- El naranja es para **acción principal y evidencia**. Nunca decoración ni fondos grandes.
- Texto naranja sobre papel: siempre `--accent-ink`. `--accent` solo como relleno de botón (con `--on-accent`), en trazos o como fondo de un ícono (el círculo de flecha de las tarjetas: 3,45:1, válido para gráficos, nunca para texto).
- Las ilustraciones propias de cada tema se cambian con `--show-light` / `--show-dark` (opacidad), así el cambio de tema las funde en vez de cortarlas.
- Nunca un color literal en un componente: tokens. El tema oscuro se define en dos sitios (`prefers-color-scheme` y `[data-theme="dark"]`); un token nuevo va en ambos.
- Las selecciones de texto, el cursor de escritura, las barras de desplazamiento y los anillos de foco usan la paleta.
- Los recursos generados (infografía, mapa conceptual, Ishikawa, cuadro y PDF exportado) usan la misma paleta: [chat/infographic.py](chat/infographic.py), [chat/visuals.py](chat/visuals.py), [chat/export.py](chat/export.py).

## Typography

- **Fraunces** (variable, ejes `SOFT` y `WONK` en 0): marca, bienvenida, títulos de diálogos, del visor y de las respuestas. Así se lee como un serif de periódico, firme y sin redondeo. Peso 600–650, tracking −0.01 em. Solo la landing usa `SOFT` 100 y `WONK` 1 en su titular, donde sí corresponde el tono cercano.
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
- Radios: 10 px controles pequeños y ejemplos de la bienvenida, 14 px botones, 20 px burbujas, 24 px el compositor, píldora para chips y los modos.
- Bordes de 1 px en `--line`. Sin bordes laterales de color.
- El compositor lleva **doble filete**: borde exterior `--line-strong` y un aro interior a 4 px (sombra interior), como una ficha de archivo.

## Components

### Mascota (el cuy)

Cada pose tiene un papel. No se usa como decoración fuera de estos sitios.

El logo es la lámina `cuy-perfil` (y `cuy-escudo` en el acceso y las páginas de lectura); la landing usa el mismo logo en su cabecera. El dibujo SVG propio ([CuyFigure.tsx](frontend/src/components/CuyFigure.tsx)) solo aparece en la landing: la figura completa que camina y, de busto en un disco (`CuyBadge`), el avatar de la respuesta de ejemplo.

| Archivo (`static/img/cuy/`) | Dónde |
|---|---|
| `cuy-perfil` | Logo de la barra lateral y de la landing, favicon e íconos de la app |
| `cuy-escudo` | Marca institucional del acceso y de las páginas de lectura; cabecera de infografías, diagramas y PDF (`criteria-emblema-hd.png`) |
| `cuy-saludo` | Columna del acceso |
| `cuy-explorador` | Avatar de cada respuesta |
| `cuy-estudia` (gafas) | Avatar mientras busca y redacta |
| `cuy-montana` | Biblioteca |

### El cuy con 20 expresiones

[frontend/src/components/CuyMascot.tsx](frontend/src/components/CuyMascot.tsx) muestra al cuy con 20 poses ilustradas en `static/img/cuy/poses/` (WebP con transparencia real, 432 KB en total). Todas comparten el encuadre de 314 × 251, así que el cuy no salta de sitio al cambiar. El cuerpo está cortado por abajo, como si estuviera detrás de un borde.

**Limpieza de los recortes.** Las láminas originales venían sobre fondo negro (poses, fotos del modo voz) o gris `#232323` (stickers), y el recorte dejó un halo oscuro en el borde que se veía sobre el pergamino. El alfa del borde se recalculó contra ese color de fondo conocido y el borde recuperó el color del filete crema, así el contorno se ve limpio en ambos temas. Los stickers se recortaron de nuevo desde las láminas individuales con un margen transparente uniforme de 6 px (en «Trabajando…» faltaban la laptop y el final de la etiqueta). Seis poses (celebrate, coding, love, peeking, snacking, surprised) venían cortadas por la cuadrícula original contra el borde derecho; ese corte se convirtió en un borde troquelado recto (línea oscura + filete crema) y se quitaron los fragmentos sueltos.

- **Dónde:** ya no se monta en la conversación, que es sobria (ver Overview). El componente sigue en el código por si vuelve a hacer falta; antes iba grande en la bienvenida y posado sobre el borde del compositor.
- **Cambio de expresión:** cruce sedoso. La opacidad de la pose nueva cruza en 120 ms (lineal, sin rebote) y su escala lleva un muelle amortiguado propio (0,95 → 1, 360 ms, desde la base, así nunca se recorta contra el compositor); la anterior se desvanece en 140 ms. La respiración es asimétrica: inspira en el 38 % del ciclo, sostiene un instante y espira despacio. Cada expresión suma su gesto de entrada (WAAPI `composite: "add"`): saltito al alegrarse, sobresalto al sorprenderse, sacudida al impactarse o enfadarse, hundimiento al entristecerse. También tiene su bucle sutil: respirar, mecerse al pensar, teclear, masticar o respirar lento dormido.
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
- **Silencio:** en la conversación escrita el cuy no suena; su voz queda para el modo voz y la landing.

### Fondo ilustrado por tema (ThemeScene)

[frontend/src/components/ThemeScene.tsx](frontend/src/components/ThemeScene.tsx) pinta la biblioteca ilustrada detrás de la conversación (nítida en la bienvenida, con velo de lectura cuando hay mensajes), el acceso, la guía, la biblioteca y el modo voz: `static/img/tema/fondo-oscuro.webp` en oscuro y `fondo-claro.webp` en claro. Las dos capas están siempre montadas y el tema activo decide cuál se ve (opacidad, 380 ms), así el cambio de tema funde un fondo en el otro.

- Las imágenes originales miden 735 × 228 px. Se ampliaron al doble (Lanczos) y se usan como **banda superior** que se funde con el color base hacia abajo (máscara del 45 al 98 %), no a pantalla completa: estiradas se verían borrosas. Con versiones de mayor resolución bastaría cambiar los dos archivos.
- Variantes: `welcome` (fidelidad completa y paralaje sutil con el puntero, 12 × 6 px, solo puntero fino y sin movimiento reducido; `transform` en GPU), `reading` (con mensajes: velo horizontal del color de fondo, del 35 % en los bordes al 94 % en el centro, para que el texto se lea), `voice` (al 50 % con velo vertical) y `page` (guía, biblioteca y acceso).

### Landing (`/inicio/`)

[frontend/src/pages/landing/](frontend/src/pages/landing/) presenta el asistente sobre un paisaje andino por el que camina el cuy. El botón «Empezar a usar CriterIA» lleva al chat.

- **Solo en la primera visita de un invitado.** `/` envía a `/inicio/` a quien no ha iniciado sesión y no tiene la cookie `criteria_inicio`; la landing la deja por un año (httponly, `SameSite=Lax`, no identifica a nadie). Quien inició sesión nunca es redirigido. Quien abre el chat con su cuenta también recibe la cookie, así al cerrar sesión no vuelve a la presentación. Se vuelve a ella desde «Qué es CriterIA», en el menú de cuenta del pie de la barra lateral. La guía (sección de privacidad) menciona esta cookie.

- **Paisaje:** cuatro franjas SVG que [terrain.ts](frontend/src/pages/landing/terrain.ts) genera con semilla fija: nevados, cerros con su cara en sombra (el fondo de la insignia «montaña», desplegado), andenes con un pueblo y su capilla, y una pirca con ichu y chuquiragua. Cada franja es periódica, así se repite sin costura, y solo se mueve con `transform`. Los colores están en `landing.css`: de día con el tema claro; de noche con el oscuro, con estrellas, luna y ventanas encendidas.
- **El cuy de la landing es un dibujo propio** ([CuyFigure.tsx](frontend/src/components/CuyFigure.tsx)), para no repetir las láminas. Es de cuerpo entero y de perfil, con sombrero de explorador y poncho a rayas; usa el mismo contorno grueso y los mismos colores que las insignias. Las expresiones son capas SVG que `landing.css` muestra según `data-pose`: ojos, boca, rubor, gafas, burbujas, chispas y corazones. La misma figura, de busto en un disco (`CuyBadge`), es el avatar de la respuesta de ejemplo. La cabecera usa el logo de siempre (`cuy-perfil`).
- **El cuy camina** sobre la pirca con paso diagonal: cada pata gira desde la cadera, el cuerpo rebota un poco en cada paso y de vez en cuando parpadea. El desplazamiento de la página lo acelera y, si subes, se da la vuelta. Cada 13–21 s se detiene a mirarte (`happy`, `thinking` o `cool`). Con el puntero o el foco en el botón principal, se detiene y sonríe. Al llegar al cierre celebra (`celebrate`); al tocarlo, `love` y su «¡cui!».
- **Encuadre por secciones:** cada sección es un encuadre. En pantallas de 720 × 600 o más, con la escena animada, cada sección ocupa la pantalla con su contenido centrado en el cielo, por encima del muro y del cuy, y un gesto de rueda o de panel táctil pasa a la sección siguiente o a la anterior ([sectionPaging.ts](frontend/src/pages/landing/sectionPaging.ts); el `scroll-snap` obligatorio de `landing.css` cubre el teclado y la barra de desplazamiento). Con panel táctil, un deslizamiento suave basta (30 px acumulados) y su inercia cuenta como el mismo gesto; si la persona vuelve a deslizar mientras dura la inercia, se nota porque la velocidad vuelve a subir (se mide en px/ms, así no la confunden los eventos que el navegador junta) y cuenta como otro paso. En el celular las secciones son más altas que la pantalla: se leen con desplazamiento libre y solo se acomodan cerca del inicio de cada una (`proximity`). Con movimiento reducido no hay paso por secciones.
- **Capas:** cielo y cerros quedan detrás del texto; el cuy y la pirca, delante, así cada sección sale de detrás del muro. Al bajar, los cerros se hunden para dejar el cielo libre al texto y en el cierre vuelven. El pie es la tierra bajo la pirca y empuja la escena hacia arriba.
- **Respuesta de ejemplo:** tarjeta con el contorno oscuro y el filete crema de las insignias. Cada número enciende su fuente y el marcador naranja vuelve a pasar por el pasaje.
- **Día o noche según la hora local** ([clockTheme.ts](frontend/src/pages/landing/clockTheme.ts)), no según el sistema: de 6:00 a 18:30 es de día, como en Ecuador todo el año. Un script en `templates/pages/landing.html` lo aplica antes de pintar, sin parpadeo. Con la página abierta cambia sola al amanecer o al anochecer. Si la persona usa el botón de tema, manda su elección durante la visita. El cambio automático no se guarda; la elección con el botón, sí.
- **Aviso para bajar:** la portada ocupa toda la pantalla, así que una píldora sobre los andenes («Desliza para ver cómo funciona», con una flecha que se mece) lleva a la sección siguiente y desaparece al empezar a bajar. En el móvil, para no tapar al cuy, solo se ve la flecha, a la derecha; el texto queda para los lectores de pantalla.
- Con movimiento reducido, el paisaje queda quieto en la portada y el resto de la página es estático.

### Atmósfera

[frontend/src/components/AmbientBackground.tsx](frontend/src/components/AmbientBackground.tsx) vive detrás de la columna de conversación (`z-index: -1` dentro de un `isolation: isolate`, `pointer-events: none`, `contain: strict`). Lleva la biblioteca ilustrada (ThemeScene) en la franja superior; nada se mueve solo (sin orbes ni luces que deriven). Detrás del título de la bienvenida, un halo del color de fondo lo separa de la ilustración.

- grano fino al 5 %, estático;
- un aura muy tenue junto al compositor que informa del estado: casi invisible en reposo, respira al pensar (2,4 s), late con el texto al hablar y se apaga tras un error.

Con movimiento reducido no hay pulso y los estados son solo fundidos.

### Conversación

- **Envío**: con texto válido, el botón de enviar rebota con un muelle (0,84 → 1). Al enviar, el campo se vacía al instante, el botón se convierte en «detener» (cruce de íconos con desenfoque) con un aro naranja que gira mientras responde, y un segundo envío queda bloqueado. Tu burbuja entra desde abajo a la derecha (10 px, escala 0.97 → 1, 260 ms).
- **Pensando**: el bloque de la respuesta aparece al momento con el cuy de gafas dentro de un aro naranja punteado que gira, la etapa real del backend («Analizando», «Buscando», «Redactando», «Traduciendo») con cruce suave, una onda de tres puntos (cada punto es una etapa; los completados en naranja), los segundos transcurridos a partir de 3 s, un aviso a partir de 9 s si la IA local tarda más de lo normal y tres líneas de esqueleto con brillo que reservan el alto: cuando llega el texto no hay salto.
- **Streaming**: el texto se revela a un ritmo constante que se adapta a lo pendiente (no a golpes de red) y los bloques nuevos (párrafos, listas, citas) entran con opacidad y 4 px. Un cursor naranja respira al final. Si la respuesta llega en bloque, el esqueleto cruza a la respuesta sin corte.
- **Desplazamiento**: al enviar, tu pregunta sube hasta quedar arriba y la respuesta crece debajo: la pantalla la acompaña solo hasta ese punto y ahí se queda, para leerla desde su inicio sin volver a subir. Si la respuesta sigue más abajo aparece «Ir al final» (con punto naranja si llegó contenido nuevo). La rueda, el touchpad, el dedo, el teclado o la barra sueltan ese ancla. Una conversación abierta desde el historial empieza también con su última pregunta arriba.
- **Mensajes**: tu pregunta va en una burbuja oliva a la derecha (`--user`, radio 20 px con la esquina inferior derecha recta); la respuesta, sin burbuja, con el avatar del cuy a la izquierda del nombre «CriterIA» (rejilla de 36 px + texto). La diferencia entre quién pregunta y quién responde se ve de un vistazo (rúbrica 4.2).
- **Respuestas de Dilemas** ([answerLayout.ts](frontend/src/lib/answerLayout.ts)): el modelo escribe cuatro apartados fijos y la interfaz los vuelve bloques reconocibles, sin añadir ni quitar texto. **Principios en tensión**: al terminar la respuesta, los nombres en negrita de la lista suben a dos o tres etiquetas terracota enfrentadas con «⇄» (decorativas para lectores de pantalla: la lista de debajo dice lo mismo con sus razones). **Alternativas y consecuencias**: cada una en su bloque con filete, el nombre en su línea; si el modelo las escribió seguidas en un párrafo, se corta antes de cada negrita. **Vacíos de evidencia**: recuadro ámbar con lupa, como advertencia aparte. Las demás respuestas no cambian.
- **Fuentes**: una tarjeta por documento, no por fragmento. Arriba, el tipo en una etiqueta («Ley», «Guía», «Informe»…) y un lomo del color de su familia (normas en terracota, pautas editoriales en oliva, estudios en ámbar), el título y dónde situarlo (país · organismo, rúbrica 1.3); debajo, una píldora por página citada («3 p. 24», con el artículo si lo hay), que abre el visor. La similitud ya no se muestra: no le dice nada a quien lee. El backend añade `document`, `kind`, `kind_code`, `country` y `publisher` a cada cita; las respuestas guardadas los recuperan por título. Como las tarjetas ya sitúan cada documento, el «Marco de referencia» que el backend añade a los dilemas no se muestra en el chat (repetía los documentos y sus números al final); sigue en lo que se copia y se exporta, y se muestra si una respuesta antigua no trae esos datos.
- **Lado a lado**: si la respuesta cita dos documentos o más, un selector «Lista | Lado a lado» muestra una columna por documento con las frases de la respuesta que lo citan (el comparador entre fuentes y países, rúbrica 11.1). Sale del texto y las citas, sin volver a preguntar al modelo; el marco de referencia no entra porque solo nombra las fuentes.
- **Aclarar una pregunta ambigua**: bajo el aviso ámbar van las lecturas posibles como botones (explicar un principio, ver casos reales, analizar un dilema), o un botón por documento cuando «la Constitución» puede ser de dos países (rúbrica 3.3).
- **Aviso bajo el compositor**: «Sistema automatizado: responde solo con N documentos (actualizados el 17 dic 2026) y puede equivocarse. No sustituye la asesoría jurídica ni profesional.» y el enlace «Límites y privacidad» a la guía (rúbrica 9.2). Textos en [answerCopy.ts](frontend/src/lib/answerCopy.ts).
- **Acciones**: copiar (el ícono cambia a ✓ con escala y desenfoque), **copiar con fuentes** (el texto con sus [n] y, al final, «Fuentes:» con documento, artículo y página de cada cita, para pegarlo en una nota o un informe), valorar, regenerar, audio y recurso visual (menú que crece desde su botón). Las fuentes se pliegan y despliegan.
- **Barra lateral**: arriba, el logo y «Nueva consulta»; en el centro, lo que se usa a diario. «Principios éticos» y «Explorar el corpus» son secciones plegables: abiertas para quien aún no tiene historial (invitados y cuentas nuevas), plegadas para quien ya lo tiene, y cada navegador recuerda cómo las dejó la persona (`localStorage`, `criteria:sb:*`). Debajo va el historial con su buscador. En la fila de cada conversación, renombrar y borrar no ocupan sitio con ratón: aparecen sobre el final del título al pasar o enfocar la fila (en pantallas táctiles quedan visibles). El pie es **una sola fila** con la persona (o «Invitado»); al pulsarla se abre hacia arriba un panel con Mi perfil, Qué es CriterIA, Biblioteca, Guía de uso, Privacidad y límites, idioma, tema y Cerrar sesión (o Iniciar sesión). Es un botón con panel (patrón de divulgación, no `role=menu`, porque lleva formularios); se cierra con Escape (el foco vuelve al botón) o al pulsar fuera. En tema claro, el campus en sepia (`sidebar-claro.webp`, 50 %) queda detrás del historial y del pie, fundido arriba y abajo: no ocupa sitio.
- **Historial**: cambiar de conversación no recarga la página; la conversación cruza con View Transitions y el indicador de la activa se desliza. Una conversación nueva entra deslizándose en la lista. En celular, el velo del cajón desenfoca 3 px.
- **Error**: la tarjeta entra con una sacudida horizontal amortiguada (5 → 4 → 2 → 1 px, 600 ms); el ícono de reintentar gira al pasar el puntero.
- **Bloques de código**: encabezado con el lenguaje y botón de copiar (cruza a ✓); los de más de 14 líneas se muestran plegados con un degradado y se despliegan con una transición de altura (la única, junto al plegado de fuentes).
- **Bienvenida**: dice qué hace la herramienta, sin saludo. Título en Fraunces (30–44 px): «Consulta la ética de la IA en el periodismo»; debajo, una línea con el tamaño de la biblioteca y la promesa de citar la página. El bloque título + compositor queda centrado en la altura, sobre la biblioteca ilustrada, y bajo el compositor siguen: **«Tres maneras de preguntar»**, una tarjeta por modo: arriba, una miniatura cuadrada de 56 px con su ilustración (`static/img/tema/card-{l,d}-{aprende,explora,reflexiona}.webp`: libros, prensa, el pensador; cada una con su encuadre, porque son pequeñas y de proporciones distintas), el nombre en Fraunces y qué hace; al pie, su pregunta de ejemplo (se envía en su modo). Pulsar la tarjeta elige el modo (`aria-pressed`); la activa lleva filete naranja y una marca ✓. Las tres se alinean con `subgrid`; en el celular se apilan. El modo elegido se anuncia a los lectores de pantalla (`.welcome-mode`, oculto a la vista). En una pantalla de escritorio todo cabe sin desplazarse. La procedencia y los límites están en la línea bajo el compositor, el menú de cuenta (Biblioteca, Privacidad y límites) y la guía. Entrada: título y línea suben 6 px (0 y 70 ms). Textos en [frontend/src/lib/welcomeCopy.ts](frontend/src/lib/welcomeCopy.ts) (es/en/pt), sin tocar Django.
- **Compositor**: ícono de mensaje, campo, píldoras de modo separadas (activa en terracota con texto crema; inactivas crema con borde), dictado, modo voz y enviar en terracota. En la bienvenida mide 760 px, como las tarjetas de modo que siguen debajo.

### Modo voz

Pantalla completa. En oscuro, el negro cálido de la insignia (`#131210`, superficies `#1D1B18`); en claro, pergamino `#f3e7d3` con aros dorados y terracota (`#b8551b`), medallón crema y controles oscuros legibles (colgar en café `#2b1b12`). Los colores salen de variables `--v-*` que el tema claro redefine. La biblioteca ilustrada queda detrás al 50 %. Vive en [frontend/src/pages/chat/voice/](frontend/src/pages/chat/voice/) y separa cuatro piezas para no renderizar a 60 fps:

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
- Duraciones: 120–160 ms al pulsar, 150–250 ms en menús y estados, 220–320 ms en hojas y diálogos. El cambio de tema y de página (300 ms, `--theme-fade`) es la excepción.
- Solo `transform`, `opacity`, `filter` (desenfoque ≤ 4 px) y `clip-path`. La única altura animada es el plegado de fuentes (`grid-template-rows`).
- Al pulsar: escala 0.94–0.98. Nada nace de `scale(0)`; los menús crecen desde su botón.
- Solo se anima lo nuevo. El historial cargado no se anima.
- El cambio de tema es un **fundido cruzado de 300 ms** de toda la página (View Transitions, `::view-transition-old/new(root)`); fondos e ilustraciones propias de cada tema se funden por opacidad. Con movimiento reducido, cambio inmediato.
- Entre páginas (chat, biblioteca, guía, acceso) y al cambiar de idioma, que recarga, las **View Transitions entre documentos** (`@view-transition { navigation: auto; }`) funden una página en la otra sin pantallazo; la píldora del idioma activo (`view-transition-name: lang-current`) se desliza con el muelle hasta el idioma nuevo.
- Sombras que cambian al pasar el puntero: en una capa propia que solo cambia de opacidad, nunca animando `box-shadow`.
- Los stickers llevan una sombra de contacto en dos capas (`--sticker-shadow`: corta y nítida + amplia y suave), más densa en oscuro.
- `prefers-reduced-motion: reduce`: sin desplazamientos ni giros; quedan los cambios de opacidad y el texto aparece completo.

## Do's and Don'ts

- Sí: tokens siempre; `:focus-visible` en todo control; nombres accesibles en botones con ícono; `aria-live` para estados y respuestas.
- Sí: el cuy solo en sus versiones oficiales: las láminas recortadas del original o el dibujo SVG de `CuyFigure`, solo en la landing. Ningún otro dibujo.
- No: etiquetas pequeñas encima de los títulos, bordes laterales de color, texto con degradado, emojis como íconos.
- Vidrio solo donde hace un trabajo: la botonera del modo voz flota sobre el halo animado. En ningún otro sitio.
- No: el naranja como fondo de secciones, ni animar al usar el teclado (atajos, Enter para enviar): la respuesta del sistema es inmediata.
