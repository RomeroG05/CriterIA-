// Tema claro/oscuro. El tema nuevo se revela en un círculo que nace del botón (View Transitions);
// sin soporte o con movimiento reducido, cambia al instante.
import { useCallback, useState } from "react";
import { reducedMotion } from "./motion";

const root = document.documentElement;
export const isDark = () =>
  root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;

function apply(next: "light" | "dark") {
  root.dataset.theme = next;
  try {
    localStorage.setItem("theme", next);
  } catch {
    /* almacenamiento bloqueado: el tema dura la sesión */
  }
  document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]').forEach((meta) => {
    meta.content = meta.dataset[next] ?? meta.content;
  });
}

export function useTheme() {
  const [dark, setDark] = useState(isDark);
  const toggle = useCallback((origin: HTMLElement) => {
    const next = isDark() ? "light" : "dark";
    const commit = () => {
      apply(next);
      setDark(next === "dark");
    };
    if (!document.startViewTransition || reducedMotion()) return commit();
    const r = origin.getBoundingClientRect();
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    root.classList.add("theme-switching");
    const transition = document.startViewTransition(commit);
    transition.ready
      .then(() =>
        root.animate(
          { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
          { duration: 380, easing: "cubic-bezier(0.23, 1, 0.32, 1)", pseudoElement: "::view-transition-new(root)" },
        ),
      )
      .catch(() => {});
    transition.finished.finally(() => root.classList.remove("theme-switching"));
  }, []);
  return { dark, toggle };
}
