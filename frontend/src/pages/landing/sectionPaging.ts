// Paso por secciones en la landing: cada gesto de rueda o de panel táctil lleva a la sección siguiente o a la anterior.
//
// El CSS ya encuadra las secciones (scroll-snap, en landing.css), pero con la rueda no basta: Chrome devuelve al
// inicio de la misma sección cualquier giro menor que media pantalla, así que había que girar «con precisión».
// Aquí cada gesto cuenta como un paso. Solo actúa donde el CSS hace el encuadre obligatorio (pantallas de 720 × 600 o
// más, con la escena animada); en el celular, el tacto y el desplazamiento libre siguen como siempre.
import { useEffect } from "react";

const FRAMED = "(min-width: 720px) and (min-height: 600px)";
const STEP_PX = 30; // movimiento acumulado de un gesto que cuenta como «pasar de sección»: un deslizamiento suave también llega
const QUIET_MS = 180; // un gesto termina cuando la rueda calla este tiempo (la inercia del panel sigue enviando)
// La inercia siempre frena: si la velocidad (media rápida) supera tanto a la media lenta, alguien volvió a deslizar.
// Se mide en px/ms con la hora de cada evento: cuando el navegador junta varios eventos en uno (página ocupada), el
// evento trae más píxeles pero también más tiempo, y la velocidad no salta. Las dos medias absorben los valores
// irregulares de algunos paneles (5, 13, 6, 12…).
const RISE = 1.8;
const MIN_RISE_SPEED = 0.6; // px/ms: por debajo, es el final de una inercia, no un gesto
const RISE_AFTER_MS = 250; // tras un paso, se espera un poco antes de aceptar otro gesto dentro de la misma racha
const MAX_LOCK_MS = 1200; // por si el navegador no avisa del fin del desplazamiento

/** Inicios de las secciones y, al final, la posición que muestra el pie (su borde inferior). */
function stops(root: HTMLElement): number[] {
  const tops = [...root.querySelectorAll<HTMLElement>(".lp-hero, .lp-section")].map((s) => Math.round(s.getBoundingClientRect().top + scrollY));
  const end = document.documentElement.scrollHeight - innerHeight;
  return [...tops, end].filter((y, i, all) => y >= 0 && all.indexOf(y) === i).sort((a, b) => a - b);
}

/** Píxeles del evento, aunque llegue en líneas o en páginas (algunos ratones en Firefox). */
function pixels(event: WheelEvent): number {
  if (event.deltaMode === 1) return event.deltaY * 16;
  if (event.deltaMode === 2) return event.deltaY * innerHeight;
  return event.deltaY;
}

export function useSectionPaging(rootRef: React.RefObject<HTMLElement | null>) {
  useEffect(() => {
    const framed = matchMedia(FRAMED);
    let lastWheel = 0;
    let fast = 0; // velocidad del gesto: media rápida y lenta, para notar si vuelve a crecer
    let slow = 0;
    let total = 0; // movimiento acumulado del gesto actual
    let used = false; // este gesto ya pasó de sección
    let movedAt = 0;
    let moving = false;
    let timer = 0;

    const release = () => {
      moving = false;
      clearTimeout(timer);
    };

    const onWheel = (event: WheelEvent) => {
      const root = rootRef.current;
      if (!root || !framed.matches || !root.classList.contains("is-live")) return;
      if (event.ctrlKey || event.defaultPrevented || Math.abs(event.deltaX) > Math.abs(event.deltaY)) return; // zoom o gesto lateral
      if ((event.target as Element | null)?.closest("textarea, select, [data-scroll-own]")) return;

      const delta = pixels(event);
      const y = scrollY;
      const points = stops(root);
      const ahead = delta > 0 ? points.find((p) => p > y + 2) : [...points].reverse().find((p) => p < y - 2);
      // En el borde, o dentro de una sección más alta que la pantalla: desplazamiento normal.
      if (ahead === undefined || Math.abs(ahead - y) > innerHeight + 2) return;
      event.preventDefault();

      const now = event.timeStamp;
      const gap = now - lastWheel;
      const quiet = gap > QUIET_MS;
      lastWheel = now;
      const speed = Math.abs(delta) / Math.max(gap, 8);
      fast = quiet ? speed : fast * 0.5 + speed * 0.5;
      slow = quiet ? speed : slow * 0.9 + speed * 0.1;
      const rising = used && now - movedAt > RISE_AFTER_MS && fast > MIN_RISE_SPEED && fast > slow * RISE;
      if (quiet || rising) {
        used = false;
        total = 0;
      }
      if (used) return;
      if (total !== 0 && Math.sign(total) !== Math.sign(delta)) total = 0; // cambió de dirección
      total += delta;
      if (Math.abs(total) < STEP_PX || moving) return;

      const down = total > 0;
      const next = down ? points.find((p) => p > y + 2) : [...points].reverse().find((p) => p < y - 2);
      if (next === undefined) return;
      used = true;
      total = 0;
      movedAt = now;
      moving = true;
      clearTimeout(timer);
      timer = window.setTimeout(release, MAX_LOCK_MS);
      scrollTo({ top: next, behavior: "smooth" });
    };

    addEventListener("wheel", onWheel, { passive: false });
    addEventListener("scrollend", release);
    return () => {
      removeEventListener("wheel", onWheel);
      removeEventListener("scrollend", release);
      clearTimeout(timer);
    };
  }, [rootRef]);
}
