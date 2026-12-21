// El cuy de la marca dibujado en SVG: de perfil y de cuerpo entero, con sombrero de explorador y poncho andino.
// Mismo lenguaje que las insignias: contorno oscuro grueso y rellenos planos. Las expresiones son capas que
// cuy-figure.css muestra según el `data-pose` de un contenedor. La landing lo hace caminar; en el resto de la
// aplicación aparece como sello (CuyBadge): logo y avatar de las respuestas.
import { useId } from "react";
import "./cuy-figure.css";

/** Ancho y alto del dibujo completo (viewBox "0 -24 230 174"); los pies tocan y = 146. */
export const CUY_BOX = { x: 0, y: -24, w: 230, h: 174, ground: 146 };

const BODY =
  "M40,124 C18,122 11,97 22,76 C34,53 70,45 100,46 C128,46 150,44 168,52 C190,62 206,80 206,96 C206,110 194,120 176,122 C150,126 70,127 40,124 Z";
const FACE = "M166,52 C190,62 206,80 206,96 C206,110 194,120 176,122 C161,123 150,117 147,105 C148,90 153,68 166,52 Z";
const PONCHO = "M66,50 C92,43 124,43 146,50 C151,70 148,96 140,110 C114,117 88,117 62,110 C56,90 58,64 66,50 Z";
const LEG = "M-7,0 L-7,24 Q-7,32 2,32 L9,32 Q14,32 12,26 L7,0 Z";

/** Una pata: el grupo exterior la sitúa en la cadera; el interior gira (lo mueve Landscape.tsx al caminar). */
function Leg({ x, far, name }: { x: number; far?: boolean; name: string }) {
  return (
    <g transform={`translate(${x} 112)`}>
      <g className={`cuy-leg ${far ? "far" : ""}`} data-leg={name}>
        <path d={LEG} />
      </g>
    </g>
  );
}

export function CuyFigure({ legs = true }: { legs?: boolean }) {
  const id = useId().replace(/:/g, "");
  return (
    <g className="cuyf">
      <defs>
        <clipPath id={`${id}-body`}>
          <path d={BODY} />
        </clipPath>
        <clipPath id={`${id}-poncho`}>
          <path d={PONCHO} />
        </clipPath>
      </defs>

      {legs ? (
        <g className="cuy-legs">
          <Leg x={62} far name="back-far" />
          <Leg x={150} far name="front-far" />
        </g>
      ) : null}

      <g className="cuy-torso">
        {legs ? (
          <g className="cuy-legs">
            <Leg x={52} name="back-near" />
            <Leg x={140} name="front-near" />
          </g>
        ) : null}

        {/* Cuerpo: pelaje naranja, cara y hocico crema, sombra bajo el vientre y en la grupa. */}
        <path className="cuy-fur" d={BODY} />
        <g clipPath={`url(#${id}-body)`}>
          <path className="cuy-fur-shade" d="M20,110 C60,121 130,123 170,116 L170,140 L10,140 Z" />
          <path className="cuy-fur-shade" d="M22,74 C12,96 20,118 42,125 C33,108 31,90 42,72 Z" />
          <path className="cuy-cream" d={FACE} />
          <path className="cuy-cream-shade" d="M150,108 C160,118 178,121 192,116 L192,130 L140,130 Z" />
        </g>
        <path className="cuy-ink-fine" d="M34,88 q5,-5 11,-2 M40,100 q5,-4 10,-1 M150,62 q4,-4 9,-3" />

        {/* Poncho a rayas, con flecos. */}
        <path className="cuy-poncho" d={PONCHO} />
        <g clipPath={`url(#${id}-poncho)`}>
          <path className="cuy-stripe-a" d="M50,72 C90,66 125,66 155,72 L155,78 C125,72 90,72 50,78 Z" />
          <path className="cuy-stripe-b" d="M50,84 C90,78 125,78 155,84 L155,88 C125,82 90,82 50,88 Z" />
          <path className="cuy-stripe-a" d="M50,94 C90,88 125,88 155,94 L155,100 C125,94 90,94 50,100 Z" />
        </g>
        <path className="cuy-outline" d={PONCHO} />
        <path className="cuy-fringe" d="M66,111 l3,7 M76,113 l2,7 M86,114 l1,7 M96,114 l0,7 M106,114 l-1,7 M116,114 l-1,7 M126,113 l-2,7 M135,111 l-3,7" />
        <path className="cuy-outline" d={BODY} />

        {/* Oreja caída, bajo el ala del sombrero. */}
        <path className="cuy-ear" d="M150,60 C139,53 127,57 127,68 C129,77 142,77 151,70 Z" />
        <path className="cuy-ear-in" d="M146,63 C139,60 132,62 132,68 C134,72 141,72 146,68 Z" />

        {/* Cara: ojos (cada expresión es una capa), nariz, boca, bigotes y rubor. */}
        <ellipse className="cuy-blush" cx="186" cy="98" rx="7" ry="4" />
        <g className="cuy-eye eye-open">
          <circle className="cuy-ink" cx="176" cy="78" r="6.6" />
          <circle className="cuy-shine" cx="178.6" cy="75.4" r="2.3" />
        </g>
        <g className="cuy-eye eye-up">
          <circle className="cuy-ink" cx="177.5" cy="74.5" r="6.6" />
          <circle className="cuy-shine" cx="180" cy="71.8" r="2.3" />
        </g>
        <path className="cuy-eye eye-happy cuy-stroke" d="M169,80 Q176,71 183,80" />
        <path className="cuy-eye eye-closed cuy-stroke" d="M169,78.5 H183" />
        <path className="cuy-nose" d="M198,89 Q205,87 207,92 Q205,96 199,94 Q196,92 198,89 Z" />
        <path className="cuy-mouth mouth-smile cuy-stroke" d="M201,99 Q198,104 192,103" />
        <path className="cuy-mouth mouth-open" d="M193,100 Q199,113 205,100 Q199,103 193,100 Z" />
        <path className="cuy-whisker" d="M196,98 L222,91 M197,101 L224,101 M196,104 L220,110" />

        {/* Gafas de sol (expresión «cool»). */}
        <g className="cuy-extra x-cool">
          <path className="cuy-shades" d="M199,72 L207,71 Q209,79 203,83 Q199,82 199,72 Z" />
          <path className="cuy-stroke" d="M188,73 L200,72" />
          <path className="cuy-shades" d="M164,70 H190 V76 Q190,87 177,87 Q164,87 164,76 Z" />
          <path className="cuy-stroke" d="M164,72 L149,68" />
          <path className="cuy-shine-line" d="M169,75 l6,-3 M172,81 l3,-1.5" />
        </g>

        {/* Sombrero de explorador: copa, cinta y ala. */}
        <path className="cuy-hat" d="M138,52 C137,32 150,21 163,21 C178,21 188,33 185,52 Z" />
        <path className="cuy-hat-band" d="M138,44 C152,40 172,40 186,44 L185,52 C171,48 152,48 138,52 Z" />
        <path className="cuy-hat-shine" d="M148,36 C151,29 157,26 163,26" />
        <ellipse className="cuy-hat" cx="162" cy="53" rx="36" ry="8" transform="rotate(-7 162 53)" />
      </g>

      {/* Detalles que flotan fuera del cuerpo según la expresión. */}
      <g className="cuy-extra x-think">
        <circle className="cuy-bubble" cx="198" cy="34" r="3.5" />
        <circle className="cuy-bubble" cx="207" cy="20" r="5" />
        <circle className="cuy-bubble" cx="219" cy="2" r="7" />
      </g>
      <g className="cuy-extra x-spark">
        <path className="cuy-spark" d="M196,30 l8,-12 M206,40 l13,-6 M184,22 l1,-14" />
      </g>
      <g className="cuy-extra x-love">
        <path className="cuy-heart h1" d="M200,30 c-4,-6 -13,-2 -9,5 l9,8 l9,-8 c4,-7 -5,-11 -9,-5 Z" />
        <path className="cuy-heart h2" d="M216,8 c-3,-4 -9,-1 -6,3 l6,6 l6,-6 c3,-4 -3,-7 -6,-3 Z" />
      </g>
    </g>
  );
}

/** El mismo cuy en una insignia redonda (logo de la cabecera y avatar de la respuesta de ejemplo). */
export function CuyBadge({ size, className }: { size: number; className?: string }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg className={`cuy-badge ${className ?? ""}`} width={size} height={size} viewBox="0 0 100 100" aria-hidden="true" focusable="false">
      <defs>
        <clipPath id={`${id}-disc`}>
          <circle cx="50" cy="50" r="44" />
        </clipPath>
      </defs>
      <circle cx="50" cy="50" r="48" className="cuy-badge-rim" />
      <circle cx="50" cy="50" r="44" className="cuy-badge-bg" />
      <g clipPath={`url(#${id}-disc)`}>
        <path className="cuy-badge-hill" d="M0,78 L22,56 L36,68 L56,46 L80,70 L100,58 L100,100 L0,100 Z" />
        <g transform="translate(46 60) scale(0.78) translate(-168 -78)" data-pose="idle">
          <CuyFigure legs={false} />
        </g>
      </g>
      <circle cx="50" cy="50" r="44" className="cuy-badge-line" />
    </svg>
  );
}
