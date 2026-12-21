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
const ANCHOR_GAP = 12; // aire entre el borde superior y la pregunta anclada
const TALL_QUESTION = 0.3; // de una pregunta más alta que esto (fracción de la pantalla) solo queda a la vista el final

/** Dónde dejar el scroll para que `question` quede arriba, sin pasar del final. */
function anchorTop(scroller: HTMLElement, question: HTMLElement): number {
  const box = question.getBoundingClientRect();
  const top = box.top - scroller.getBoundingClientRect().top + scroller.scrollTop;
  const hidden = Math.max(0, box.height - scroller.clientHeight * TALL_QUESTION);
  return Math.max(0, Math.min(top + hidden - ANCHOR_GAP, scroller.scrollHeight - scroller.clientHeight));
}

export function Thread() {
  const t = useT();
  const { items, generation } = useChat();
  const viewer = useViewer();
  const toast = useToast();
  const scroller = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const stuck = useRef(true);
  // La pregunta que se está respondiendo: el scroll acompaña la respuesta hasta dejarla arriba y ahí se queda, para
  // leer la respuesta desde su inicio. Se suelta si la persona desplaza por su cuenta.
  const anchor = useRef<HTMLElement | null>(null);
  const programmatic = useRef(0);
  const [away, setAway] = useState(false);
  const [unread, setUnread] = useState(false);
  const hasMessages = useRef(items.length > 0);
  hasMessages.current = items.length > 0;

  const toBottom = useCallback((smooth: boolean) => {
    const el = scroller.current;
    if (!el) return;
    anchor.current = null;
    stuck.current = true;
    programmatic.current = performance.now();
    setAway(false);
    setUnread(false);
    el.scrollTo({ top: el.scrollHeight, behavior: smooth && !reducedMotion() ? "smooth" : "auto" });
  }, []);

  // Solo un gesto de la persona suelta la pregunta anclada (un desplazamiento suave del propio chat no cuenta).
  const release = () => {
    anchor.current = null;
  };
  const releaseOnKey = (event: { key: string; target: EventTarget }) => {
    if (/^(PageUp|PageDown|ArrowUp|ArrowDown|Home|End| )$/.test(event.key) && !(event.target as HTMLElement).closest("textarea, input")) release();
  };

  // El usuario manda: si sube a leer, se deja de seguir; al volver abajo, se sigue otra vez.
  const onScroll = () => {
    const el = scroller.current!;
    const distance = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (anchor.current) {
      setAway(distance >= STICK);
    } else if (distance < STICK) {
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
      const el = scroller.current!;
      if (!hasMessages.current) return;
      if (anchor.current?.isConnected) {
        const top = anchorTop(el, anchor.current);
        if (top > el.scrollTop + 1) {
          programmatic.current = performance.now();
          el.scrollTop = top;
        }
        setAway(el.scrollHeight - el.scrollTop - el.clientHeight >= STICK); // «Ir al final» si la respuesta sigue abajo
        return;
      }
      if (!stuck.current) return;
      programmatic.current = performance.now();
      el.scrollTop = el.scrollHeight;
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // Conversación cargada: se abre con la última pregunta arriba, para leer su respuesta desde el principio, sin
  // animar el historial. La bienvenida se lee desde arriba.
  useLayoutEffect(() => {
    anchor.current = null;
    setUnread(false);
    const el = scroller.current;
    if (!el) return;
    const questions = list.current?.querySelectorAll<HTMLElement>(".msg.user");
    const lastQuestion = questions?.length ? questions[questions.length - 1]! : null;
    if (!hasMessages.current || !lastQuestion) {
      stuck.current = true;
      setAway(false);
      el.scrollTop = hasMessages.current ? el.scrollHeight : 0;
      return;
    }
    el.scrollTop = anchorTop(el, lastQuestion);
    const distance = el.scrollHeight - el.scrollTop - el.clientHeight;
    stuck.current = distance < STICK;
    setAway(distance >= STICK);
  }, [generation]);

  const last = items.at(-1);

  // Llegó contenido (mensaje o texto nuevo) mientras se lee más arriba: el botón lo avisa con un punto.
  const lastSize = last ? (last.kind === "bot" ? `${last.key}:${last.text.length}:${last.phase}` : last.key) : "";
  useEffect(() => {
    if (lastSize && !stuck.current) setUnread(true);
  }, [lastSize]);

  // Pregunta nueva: sube hasta quedar arriba y la respuesta crece debajo, sin arrastrar la pantalla hasta su final.
  // Un sticker del usuario, en cambio, se ve salir abajo.
  const lastFreshUser = items.findLast((item) => item.kind === "user" && item.fresh)?.key;
  const { entries } = useStickerData();
  const lastFreshSticker = entries.findLast((entry) => entry.fresh && entry.from === "user")?.id;
  useEffect(() => {
    if (!lastFreshUser) return;
    const el = scroller.current;
    const questions = list.current?.querySelectorAll<HTMLElement>(".msg.user");
    const question = questions?.length ? questions[questions.length - 1]! : null;
    if (!el || !question) return;
    anchor.current = question;
    stuck.current = false;
    setUnread(false);
    programmatic.current = performance.now();
    el.scrollTo({ top: anchorTop(el, question), behavior: reducedMotion() ? "auto" : "smooth" });
  }, [lastFreshUser]);
  useEffect(() => {
    if (lastFreshSticker) toBottom(true);
  }, [lastFreshSticker, toBottom]);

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
    <div
      className="thread"
      ref={scroller}
      onScroll={onScroll}
      onWheel={release}
      onTouchMove={release}
      onKeyDown={releaseOnKey}
      onPointerDown={(event) => event.target === event.currentTarget && release()} // la barra de desplazamiento
    >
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
