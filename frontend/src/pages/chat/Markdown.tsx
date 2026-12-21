// Texto de una respuesta. Durante el streaming se revela a ritmo constante (se adapta a lo pendiente, no a los
// golpes de red) y los bloques nuevos entran con su animación; un cursor naranja respira al final.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { activity } from "../../lib/activity";
import { useT } from "../../lib/i18n";
import { morph, renderMarkdown } from "../../lib/markdown";
import { reducedMotion } from "../../lib/motion";
import type { Citation } from "../../lib/types";

const CARET_HOST = /^(P|UL|OL|LI|BLOCKQUOTE|H[1-6]|TABLE|TBODY|TR|TD)$/;

function useRevealed(target: string, enabled: boolean): string {
  const [shown, setShown] = useState(() => (enabled ? "" : target));
  const current = useRef(shown);

  useEffect(() => {
    if (!enabled || reducedMotion() || !target.startsWith(current.current)) {
      current.current = target; // otro contenido (traducción, aviso): se muestra entero
      setShown(target);
      return;
    }
    let frame = 0;
    const tick = () => {
      const now = current.current;
      if (now.length >= target.length) return;
      const backlog = target.length - now.length;
      let end = now.length + Math.max(2, Math.ceil(backlog / 7));
      const space = target.indexOf(" ", end);
      if (space !== -1 && space - end < 6) end = space + 1; // corta en palabra
      const next = target.slice(0, end);
      activity.pulse(next.length - now.length); // el cuy habla al ritmo del texto que aparece
      current.current = next;
      setShown(next);
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [target, enabled]);

  return enabled ? shown : target;
}

interface Props {
  text: string;
  citations: Citation[];
  /** Mensaje nuevo en esta sesión: sus bloques entran animados. */
  fresh: boolean;
  /** El texto llegó por streaming: se revela de forma progresiva. */
  reveal: boolean;
  streaming: boolean;
}

export function Markdown({ text, citations, fresh, reveal, streaming }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const t = useT();
  const page = t("page");
  const copy = t("copy");
  const code = t("code");
  const showAll = t("showAll");
  const shown = useRevealed(text, reveal);
  const typing = streaming || shown.length < text.length;

  useLayoutEffect(() => {
    const el = ref.current!;
    morph(el, renderMarkdown(shown, citations, { page, copy, code, showAll }, !typing), fresh && !reducedMotion());
    el.querySelectorAll("[data-caret]").forEach((node) => node.removeAttribute("data-caret"));
    if (!typing) return;
    let host: Element = el;
    while (host.lastElementChild && CARET_HOST.test(host.lastElementChild.tagName)) host = host.lastElementChild;
    if (host !== el) host.setAttribute("data-caret", "");
  }, [shown, citations, page, copy, code, showAll, fresh, typing]);

  return <div className="md" ref={ref} data-typing={typing || undefined} />;
}
