import { Fragment, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, ViewTransition } from "react";
import { Icon } from "../../components/Icon";
import { activity } from "../../lib/activity";
import { useT } from "../../lib/i18n";
import { contentKeys } from "../../lib/messageKeys";
import { reducedMotion } from "../../lib/motion";
import { useChat } from "../../state/chat";
import { useStickerData, type StickerEntry } from "../../state/stickers";
import { useToast } from "../../state/toast";
import { useViewer } from "../../state/viewer";
import { AssistantMessage } from "./AssistantMessage";
import { StickerMessage } from "./StickerMessage";
import { ThreadAnnouncer } from "./ThreadAnnouncer";
import { UserMessage } from "./UserMessage";
import { Welcome } from "./Welcome";

const STICK = 72; // px desde el final que aún cuentan como «abajo»

export function Thread() {
  const t = useT();
  const { items, generation } = useChat();
  const viewer = useViewer();
  const toast = useToast();
  const scroller = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const stuck = useRef(true);
  const programmatic = useRef(0);
  const [away, setAway] = useState(false);
  const [unread, setUnread] = useState(false);
  const hasMessages = useRef(items.length > 0);
  hasMessages.current = items.length > 0;

  const toBottom = useCallback((smooth: boolean) => {
    const el = scroller.current;
    if (!el) return;
    stuck.current = true;
    programmatic.current = performance.now();
    setAway(false);
    setUnread(false);
    el.scrollTo({ top: el.scrollHeight, behavior: smooth && !reducedMotion() ? "smooth" : "auto" });
  }, []);

  // El usuario manda: si sube a leer, se deja de seguir; al volver abajo, se sigue otra vez.
  const onScroll = () => {
    const el = scroller.current!;
    const distance = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (distance < STICK) {
      stuck.current = true;
      setAway(false);
      setUnread(false);
    } else if (performance.now() - programmatic.current > 400) {
      stuck.current = false;
      setAway(true);
    }
  };

  // Cada vez que el contenido crece (mensaje nuevo, tokens, imágenes): se acompaña si estamos abajo.
  useEffect(() => {
    const el = list.current;
    if (!el) return;
    const observer = new ResizeObserver(() => {
      if (!stuck.current || !hasMessages.current) return;
      programmatic.current = performance.now();
      scroller.current!.scrollTop = scroller.current!.scrollHeight;
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // Conversación cargada: se abre por el final, sin animar el historial.
  useLayoutEffect(() => {
    stuck.current = true;
    setAway(false);
    setUnread(false);
    const el = scroller.current;
    if (el) el.scrollTop = hasMessages.current ? el.scrollHeight : 0; // la bienvenida se lee desde arriba
  }, [generation]);

  const last = items.at(-1);

  // Llegó contenido (mensaje o texto nuevo) mientras se lee más arriba: el botón lo avisa con un punto.
  const lastSize = last ? (last.kind === "bot" ? `${last.key}:${last.text.length}:${last.phase}` : last.key) : "";
  useEffect(() => {
    if (lastSize && !stuck.current) setUnread(true);
  }, [lastSize]);

  // Pregunta o sticker nuevo del usuario: siempre se vuelve abajo para verlo salir.
  const lastFreshUser = items.findLast((item) => item.kind === "user" && item.fresh)?.key;
  const { entries } = useStickerData();
  const lastFreshSticker = entries.findLast((entry) => entry.fresh && entry.from === "user")?.id;
  useEffect(() => {
    if (lastFreshUser || lastFreshSticker) toBottom(true);
  }, [lastFreshUser, lastFreshSticker, toBottom]);

  // Stickers intercalados: cada uno aparece tras el mensaje al que quedó anclado.
  const keys = useMemo(() => contentKeys(items), [items]);
  const { byAnchor, orphans } = useMemo(() => {
    const known = new Set(keys.values());
    const byAnchor = new Map<string | null, StickerEntry[]>();
    const orphans: StickerEntry[] = [];
    for (const entry of entries) {
      if (entry.after !== null && !known.has(entry.after)) {
        orphans.push(entry); // su mensaje ya no está (p. ej. un error que no se guardó): al final
        continue;
      }
      const list = byAnchor.get(entry.after) ?? [];
      list.push(entry);
      byAnchor.set(entry.after, list);
    }
    return { byAnchor, orphans };
  }, [entries, keys]);
  const stickersAfter = (anchor: string | null | undefined) =>
    anchor === undefined ? null : byAnchor.get(anchor)?.map((entry) => <StickerMessage key={entry.id} entry={entry} />);

  // Cita ↔ fuente: al señalar una, se ilumina la otra dentro de la misma respuesta.
  const link = (target: EventTarget | null, on: boolean) => {
    const node = (target as HTMLElement | null)?.closest?.<HTMLElement>(".cite-ref[data-n], .src-card[data-n]");
    const body = node?.closest(".msg-body");
    if (!node || !body) return;
    body
      .querySelectorAll(`.cite-ref[data-n="${node.dataset.n}"], .src-card[data-n="${node.dataset.n}"]`)
      .forEach((el) => el.classList.toggle("is-linked", on));
  };

  // Bloques de código: copiar (el ícono cruza a ✓) y desplegar los largos.
  const codeAction = (target: EventTarget | null) => {
    const el = target as HTMLElement | null;
    const copy = el?.closest?.<HTMLButtonElement>(".code-copy");
    const expand = el?.closest?.<HTMLButtonElement>(".code-expand");
    const block = (copy ?? expand)?.closest<HTMLElement>(".code-block");
    if (!block) return false;
    if (copy) {
      navigator.clipboard
        .writeText(block.querySelector("pre")?.textContent ?? "")
        .then(() => {
          const swap = copy.querySelector<HTMLElement>(".swap");
          swap?.setAttribute("data-on", "b");
          copy.setAttribute("aria-label", t("copied"));
          activity.cheer();
          window.setTimeout(() => {
            swap?.setAttribute("data-on", "a");
            copy.setAttribute("aria-label", t("copy"));
          }, 1400);
        })
        .catch(() => toast(t("genError")));
    } else if (expand) {
      const open = !block.hasAttribute("data-expanded");
      block.toggleAttribute("data-expanded", open);
      expand.setAttribute("aria-expanded", String(open));
      expand.textContent = open ? t("showLess") : t("showAll");
    }
    return true;
  };

  const openFromCitation = async (target: EventTarget | null) => {
    if (codeAction(target)) return;
    const ref = (target as HTMLElement | null)?.closest?.<HTMLElement>("[data-chunk]");
    if (!ref) return;
    if (!(await viewer.open(ref.dataset.chunk ?? ""))) toast(t("genError"));
  };

  return (
    <div className="thread" ref={scroller} onScroll={onScroll}>
      <ThreadAnnouncer last={last?.kind === "bot" ? last : null} />
      <div
        className="thread-inner"
        ref={list}
        onClick={(event) => void openFromCitation(event.target)}
        onPointerOver={(event) => event.pointerType !== "touch" && link(event.target, true)}
        onPointerOut={(event) => event.pointerType !== "touch" && link(event.target, false)}
        onFocus={(event) => link(event.target, true)}
        onBlur={(event) => link(event.target, false)}
      >
        <ViewTransition
          key={generation}
          enter={{ "nav-forward": "thread-in", "nav-back": "thread-in", default: "none" }}
          exit={{ "nav-forward": "thread-out", "nav-back": "thread-out", default: "none" }}
          default="none"
        >
          <div className="messages">
            {items.length === 0 && entries.length === 0 ? <Welcome /> : null}
            {stickersAfter(null)}
            {items.map((item) => {
              const reactKey = keys.get(item.key);
              return (
                <Fragment key={item.key}>
                  {item.kind === "user" ? (
                    <UserMessage item={item} reactKey={reactKey} />
                  ) : (
                    <AssistantMessage item={item} isLast={item === last} reactKey={reactKey} />
                  )}
                  {stickersAfter(reactKey)}
                </Fragment>
              );
            })}
            {orphans.map((entry) => (
              <StickerMessage key={entry.id} entry={entry} />
            ))}
          </div>
        </ViewTransition>
      </div>
      <button
        type="button"
        className="to-bottom"
        data-visible={away || undefined}
        data-unread={unread || undefined}
        aria-label={t("toBottom")}
        title={t("toBottom")}
        tabIndex={away ? 0 : -1}
        aria-hidden={!away}
        onClick={() => toBottom(true)}
      >
        <Icon name="arrow-down" />
      </button>
    </div>
  );
}
