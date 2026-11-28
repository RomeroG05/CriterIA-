// Bandeja de stickers del cuy, por emoción. Se abre como popover fijo (escapa del scroll del hilo) y crece desde
// su botón. Dos usos: enviar un sticker desde el compositor ("tray") o fijar una reacción sobre un mensaje ("react").
import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent, type RefObject } from "react";
import { useT } from "../lib/i18n";
import { CATEGORIES, QUICK_REACTIONS, type StickerId } from "../lib/stickers";
import { useApp } from "../state/app";
import { Sticker } from "./Sticker";

type Variant = "tray" | "react";
const COLUMNS: Record<Variant, number> = { tray: 4, react: 5 };
const WIDTH: Record<Variant, number> = { tray: 344, react: 312 };

interface Props {
  variant: Variant;
  anchor: RefObject<HTMLElement | null>;
  onPick: (id: StickerId) => void;
  onClose: () => void;
  /** Stickers ya elegidos (reacciones propias), marcados en la bandeja. */
  selected?: StickerId[];
}

export function StickerPicker({ variant, anchor, onPick, onClose, selected = [] }: Props) {
  const t = useT();
  const { lang } = useApp();
  const panel = useRef<HTMLDivElement>(null);
  const categories = variant === "react" ? [{ id: "quick", label: "stickerQuick", stickers: QUICK_REACTIONS }, ...CATEGORIES] : CATEGORIES;
  const [active, setActive] = useState(categories[0]!.id);
  const [place, setPlace] = useState<{ left: number; top?: number; bottom?: number; up: boolean; originX: number } | null>(null);
  const category = categories.find((c) => c.id === active) ?? categories[0]!;
  const columns = COLUMNS[variant];
  const tile = variant === "tray" ? 70 : 50;

  useLayoutEffect(() => {
    const r = anchor.current?.getBoundingClientRect();
    if (!r) return;
    const width = Math.min(WIDTH[variant], innerWidth - 16);
    const left = Math.max(8, Math.min(r.left + r.width / 2 - 28, innerWidth - width - 8));
    const up = r.top > innerHeight - r.bottom;
    setPlace({ left, up, originX: r.left + r.width / 2 - left, ...(up ? { bottom: innerHeight - r.top + 8 } : { top: r.bottom + 8 }) });
  }, [anchor, variant]);

  // Al abrir, el foco entra al primer sticker; al cerrar, vuelve al botón.
  useEffect(() => {
    const trigger = anchor.current;
    requestAnimationFrame(() => panel.current?.querySelector<HTMLElement>(".sp-tile")?.focus());
    const close = (event: Event) => {
      const target = event.target as Node;
      if (event.type === "scroll" && panel.current?.contains(target)) return;
      if (event.type === "pointerdown" && (panel.current?.contains(target) || trigger?.contains(target))) return;
      onClose();
    };
    addEventListener("pointerdown", close);
    addEventListener("resize", close);
    document.addEventListener("scroll", close, true);
    return () => {
      removeEventListener("pointerdown", close);
      removeEventListener("resize", close);
      document.removeEventListener("scroll", close, true);
    };
  }, [anchor, onClose]);

  const closeAndReturn = () => {
    onClose();
    anchor.current?.focus();
  };

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      return closeAndReturn();
    }
    const tabs = Array.from(panel.current?.querySelectorAll<HTMLElement>(".sp-tab") ?? []);
    const tiles = Array.from(panel.current?.querySelectorAll<HTMLElement>(".sp-tile") ?? []);
    const current = document.activeElement as HTMLElement;
    const inTabs = tabs.indexOf(current);
    const inTiles = tiles.indexOf(current);
    const move: Record<string, number> = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: columns, ArrowUp: -columns };
    if (!(event.key in move)) return;
    event.preventDefault();
    if (inTabs >= 0 && (event.key === "ArrowRight" || event.key === "ArrowLeft")) {
      const next = categories[(inTabs + move[event.key]! + categories.length) % categories.length]!;
      setActive(next.id);
      requestAnimationFrame(() => panel.current?.querySelector<HTMLElement>(`.sp-tab[data-id="${next.id}"]`)?.focus());
    } else if (inTabs >= 0 && event.key === "ArrowDown") tiles[0]?.focus();
    else if (inTiles >= 0) {
      const next = inTiles + move[event.key]!;
      if (next < 0) tabs.find((tab) => tab.dataset.id === active)?.focus();
      else tiles[Math.min(next, tiles.length - 1)]?.focus();
    }
  };

  if (!place) return null;
  return (
    <div
      ref={panel}
      className={`sticker-picker sp-${variant}`}
      role="dialog"
      aria-label={variant === "tray" ? t("stickers") : t("react")}
      data-up={place.up || undefined}
      style={{
        left: place.left,
        top: place.top,
        bottom: place.bottom,
        width: Math.min(WIDTH[variant], innerWidth - 16),
        transformOrigin: `${place.originX}px ${place.up ? "100%" : "0"}`,
      }}
      onKeyDown={onKeyDown}
    >
      <div className="sp-tabs" role="tablist" aria-label={t("stickers")}>
        {categories.map((c) => (
          <button
            key={c.id}
            type="button"
            role="tab"
            className="sp-tab"
            data-id={c.id}
            aria-selected={c.id === active}
            aria-controls="sp-grid"
            tabIndex={c.id === active ? 0 : -1}
            onClick={() => setActive(c.id)}
          >
            {t(c.label)}
          </button>
        ))}
      </div>
      <div
        id="sp-grid"
        className="sp-grid"
        role="tabpanel"
        aria-label={t(category.label)}
        key={category.id}
        style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}
      >
        {category.stickers.map((id) => (
          <button
            key={id}
            type="button"
            className="sp-tile"
            aria-pressed={variant === "react" ? selected.includes(id) : undefined}
            data-selected={selected.includes(id) || undefined}
            onClick={() => onPick(id)}
          >
            <Sticker id={id} size={tile} lang={lang} />
          </button>
        ))}
      </div>
    </div>
  );
}
