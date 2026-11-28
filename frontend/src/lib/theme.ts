// Tema claro/oscuro. Toda la página, fondos ilustrados incluidos, se funde de un tema al otro en 380 ms
// (View Transitions); sin soporte o con movimiento reducido, cambia al instante.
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
  const toggle = useCallback(() => {
    const next = isDark() ? "light" : "dark";
    const commit = () => {
      apply(next);
      setDark(next === "dark");
    };
    if (!document.startViewTransition || reducedMotion()) return commit();
    document.startViewTransition(commit);
  }, []);
  return { dark, toggle };
}
