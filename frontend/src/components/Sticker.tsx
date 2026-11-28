// Un sticker del cuy. Recién llegado, se «estampa»: cae girado desde un poco más grande, rebota con un muelle y
// suelta unas pocas partículas de la paleta. Solo transform y opacity.
import { memo, useMemo, type CSSProperties } from "react";
import { STICKERS, type StickerId } from "../lib/stickers";
import "./stickers.css";
import type { Lang } from "../lib/types";
import { useStatic } from "../state/app";

const COLORS = ["var(--accent)", "#e5b786", "var(--olive)", "#f9e3c9", "#e9846a"];

function seeded(seed: string) {
  let h = 2166136261;
  for (let i = 0; i < seed.length; i++) h = Math.imul(h ^ seed.charCodeAt(i), 16777619);
  return () => {
    h = Math.imul(h ^ (h >>> 15), 2246822507);
    h = Math.imul(h ^ (h >>> 13), 3266489909);
    return ((h ^= h >>> 16) >>> 0) / 4294967296;
  };
}

interface Props {
  id: StickerId;
  size: number;
  lang: Lang;
  /** Recién enviado: se estampa con partículas. */
  stamp?: boolean;
  /** Semilla de las partículas (estable entre renders). */
  seed?: string;
  className?: string;
}

export const Sticker = memo(function Sticker({ id, size, lang, stamp, seed = id, className }: Props) {
  const asset = useStatic();
  const particles = useMemo(() => {
    if (!stamp) return [];
    const rand = seeded(seed);
    return Array.from({ length: 9 }, (_, i) => {
      const angle = (i / 9) * Math.PI * 2 + rand() * 0.5;
      const distance = 0.42 + rand() * 0.22;
      return {
        "--dx": `${(Math.cos(angle) * distance * size).toFixed(1)}px`,
        "--dy": `${(Math.sin(angle) * distance * size * 0.8).toFixed(1)}px`,
        "--rot": `${Math.round(rand() * 160 - 80)}deg`,
        "--delay": `${Math.round(170 + rand() * 70)}ms`, // salen en el impacto del estampado
        "--c": COLORS[i % COLORS.length],
      } as CSSProperties;
    });
  }, [stamp, seed, size]);

  return (
    <span className={`sticker ${className ?? ""}`} data-stamp={stamp || undefined} style={{ width: size, height: size }}>
      <img src={asset(`img/cuy/stickers/${id}.webp`)} alt={STICKERS[id].label[lang]} width={size} height={size} draggable={false} decoding="async" />
      {particles.length ? (
        <span className="sticker-burst" aria-hidden="true">
          {particles.map((style, i) => (
            <i key={i} style={style} data-shape={i % 3} />
          ))}
        </span>
      ) : null}
    </span>
  );
});
