import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import { createPortal } from "react-dom";
import { CopyButton } from "../../components/CopyButton";
import { Icon, type IconName } from "../../components/Icon";
import { activity } from "../../lib/activity";
import { useT } from "../../lib/i18n";
import { withSources, withoutCitations } from "../../lib/markdown";
import type { AssetKind, Lang } from "../../lib/types";
import { useApp } from "../../state/app";
import { useBusy, useChatActions, type BotItem } from "../../state/chat";
import { ReactButton } from "./Reactions";
import { useToast } from "../../state/toast";

const VISUALS: { kind: AssetKind; label: string }[] = [
  { kind: "image", label: "visualInfographic" },
  { kind: "concept_map", label: "visualConceptMap" },
  { kind: "ishikawa", label: "visualIshikawa" },
  { kind: "comparison", label: "visualComparison" },
];

/** Copiar para citar en una nota o un informe: el texto con sus [n] y la lista de fuentes al final. */
const COPY_SOURCES: Record<Lang, { label: string; done: string; heading: string }> = {
  es: { label: "Copiar con fuentes", done: "Copiado con fuentes", heading: "Fuentes" },
  en: { label: "Copy with sources", done: "Copied with sources", heading: "Sources" },
  pt: { label: "Copiar com fontes", done: "Copiado com fontes", heading: "Fontes" },
};

export function MessageActions({ item, isLast, reactKey }: { item: BotItem; isLast: boolean; reactKey?: string }) {
  const t = useT();
  const { user, lang } = useApp();
  const busy = useBusy();
  const actions = useChatActions();
  const toast = useToast();
  const [working, setWorking] = useState<AssetKind | null>(null);

  const generate = async (kind: AssetKind) => {
    if (!user.authenticated) return toast(t("registerToGenerate"));
    if (working) return;
    setWorking(kind);
    toast(t("generating"));
    const result = await actions.generate(item, kind);
    setWorking(null);
    if (result === "voice_missing") toast(t("voiceMissing"));
    else if (result === "not_enough") toast(t("notEnough"));
    else if (result === "error") toast(t("genError"));
  };

  return (
    <div className="actions" role="toolbar" aria-label="CriterIA">
      <CopyButton text={() => withoutCitations(item.text)} label={t("copy")} doneLabel={t("copied")} />
      {item.citations.length ? (
        <CopyButton
          icon="quote"
          text={() => withSources(item.text, item.citations, COPY_SOURCES[lang].heading, t("page"))}
          label={COPY_SOURCES[lang].label}
          doneLabel={COPY_SOURCES[lang].done}
        />
      ) : null}
      {(user.authenticated && item.id) || item.ratingId ? (
        <>
          <VoteButton
            icon="thumbs-up"
            label={t("useful")}
            pressed={item.feedback === 1}
            onClick={() => {
              if (item.feedback !== 1) activity.cheer();
              void actions.feedback(item, 1);
            }}
          />
          <VoteButton icon="thumbs-down" label={t("notUseful")} pressed={item.feedback === -1} onClick={() => actions.feedback(item, -1)} />
        </>
      ) : null}
      {isLast ? (
        <button type="button" className="icon-btn" aria-label={t("regenerate")} title={t("regenerate")} disabled={busy} onClick={() => actions.regenerate(item.key)}>
          <Icon name="rotate-ccw" className="spin-once" />
        </button>
      ) : null}
      {reactKey ? <ReactButton target={reactKey} /> : null}
      <span className="actions-sep" aria-hidden="true" />
      <button
        type="button"
        className="icon-btn"
        aria-label={t("audio")}
        title={t("audio")}
        aria-busy={working === "audio" || undefined}
        onClick={() => generate("audio")}
      >
        <Working active={working === "audio"} icon="volume-2" />
      </button>
      <VisualMenu working={working !== null && working !== "audio"} onPick={generate} />
    </div>
  );
}

function Working({ active, icon }: { active: boolean; icon: IconName }) {
  return (
    <span className="swap" data-on={active ? "b" : "a"}>
      <Icon name={icon} />
      <Icon name="loader" className="spinner" />
    </span>
  );
}

function VoteButton({ icon, label, pressed, onClick }: { icon: IconName; label: string; pressed: boolean; onClick: () => void }) {
  return (
    <button type="button" className="icon-btn vote" aria-label={label} title={label} aria-pressed={pressed} onClick={onClick}>
      <Icon name={icon} />
    </button>
  );
}

/** Menú de recursos visuales. Se posiciona fijo (escapa del scroll del hilo) y crece desde su botón. */
function VisualMenu({ working, onPick }: { working: boolean; onPick: (kind: AssetKind) => void }) {
  const t = useT();
  const { user } = useApp();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [place, setPlace] = useState<{ x: number; y: number; up: boolean } | null>(null);
  const button = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    if (!open || !button.current) return;
    const r = button.current.getBoundingClientRect();
    const up = innerHeight - r.bottom < 240;
    setPlace({ x: Math.min(r.left, innerWidth - 248), y: up ? innerHeight - r.top + 6 : r.bottom + 6, up });
  }, [open]);

  useEffect(() => {
    if (!open) return;
    menu.current?.querySelector<HTMLElement>("[role=menuitem]")?.focus();
    const close = (event: Event) => {
      if (event.type === "pointerdown" && (menu.current?.contains(event.target as Node) || button.current?.contains(event.target as Node))) return;
      setOpen(false);
    };
    addEventListener("pointerdown", close);
    addEventListener("resize", close);
    document.addEventListener("scroll", close, true);
    return () => {
      removeEventListener("pointerdown", close);
      removeEventListener("resize", close);
      document.removeEventListener("scroll", close, true);
    };
  }, [open]);

  const onKey = (event: KeyboardEvent<HTMLDivElement>) => {
    const items = Array.from(menu.current?.querySelectorAll<HTMLElement>("[role=menuitem]") ?? []);
    const index = items.indexOf(document.activeElement as HTMLElement);
    if (event.key === "Escape" || event.key === "Tab") {
      event.preventDefault();
      setOpen(false);
      button.current?.focus();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const next = (index + (event.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
      items[next]?.focus();
    } else if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      items[event.key === "Home" ? 0 : items.length - 1]?.focus();
    }
  };

  return (
    <>
      <button
        ref={button}
        type="button"
        className="icon-btn"
        aria-label={t("image")}
        title={t("image")}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-busy={working || undefined}
        onClick={() => (user.authenticated ? setOpen(!open) : toast(t("registerToGenerate")))}
      >
        <Working active={working} icon="image" />
      </button>
      {open && place ? createPortal(
        <div
          ref={menu}
          className="visual-menu"
          role="menu"
          aria-label={t("visualPrompt")}
          data-up={place.up || undefined}
          style={place.up ? { left: place.x, bottom: place.y } : { left: place.x, top: place.y }}
          onKeyDown={onKey}
        >
          <p className="visual-menu-title" aria-hidden="true">
            {t("visualPrompt")}
          </p>
          {VISUALS.map((visual) => (
            <button
              key={visual.kind}
              type="button"
              role="menuitem"
              tabIndex={-1}
              onClick={() => {
                setOpen(false);
                button.current?.focus();
                onPick(visual.kind);
              }}
            >
              {t(visual.label)}
            </button>
          ))}
        </div>,
        document.body,
      ) : null}
    </>
  );
}
