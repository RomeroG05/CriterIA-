// Tema claro/oscuro. Toda la página, fondos ilustrados incluidos, se funde de un tema al otro en 380 ms
// (View Transitions); sin soporte o con movimiento reducido, cambia al instante.
import { useCallback, useEffect, useState } from "react";
import { reducedMotion } from "./motion";

type Theme = "light" | "dark";
const root = document.documentElement;
const CHANGE = "themechange";

export const isDark = () =>
  root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;

function apply(next: Theme, manual: boolean) {
  root.dataset.theme = next;
  // Solo se recuerda lo que elige la persona; un cambio automático (la hora, en la landing) no se guarda.
  if (manual) {
    try {
      localStorage.setItem("theme", next);
    } catch {
      /* almacenamiento bloqueado: el tema dura la sesión */
    }
  }
  document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]').forEach((meta) => {
    meta.content = meta.dataset[next] ?? meta.content;
  });
  root.dispatchEvent(new CustomEvent(CHANGE, { detail: { manual } }));
}

/** Cambia el tema con el fundido de siempre. `manual`: lo pidió la persona (se guarda y avisa como tal). */
export function switchTheme(next: Theme, { manual }: { manual: boolean }) {
  const commit = () => apply(next, manual);
  if (!document.startViewTransition || reducedMotion()) return commit();
  document.startViewTransition(commit);
}

/** Avisa de cada cambio de tema; `manual` dice si lo pidió la persona. Devuelve cómo dejar de escuchar. */
export function onThemeChange(listener: (manual: boolean) => void) {
  const handler = (event: Event) => listener((event as CustomEvent<{ manual: boolean }>).detail.manual);
  root.addEventListener(CHANGE, handler);
  return () => root.removeEventListener(CHANGE, handler);
}

export function useTheme() {
  const [dark, setDark] = useState(isDark);
  useEffect(() => onThemeChange(() => setDark(isDark())), []);
  const toggle = useCallback(() => switchTheme(isDark() ? "light" : "dark", { manual: true }), []);
  return { dark, toggle };
}
