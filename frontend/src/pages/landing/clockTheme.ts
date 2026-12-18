// La landing es de día o de noche según la hora local de quien la visita, no según su sistema.
// Las horas son las de un día ecuatorial (en Ecuador amanece hacia las 6:00 y anochece hacia las 18:30 todo
// el año) y se repiten en el script de templates/pages/landing.html, que las aplica antes de pintar.
import { useEffect } from "react";
import { isDark, onThemeChange, switchTheme } from "../../lib/theme";

const DAWN = 6 * 60;
const DUSK = 18 * 60 + 30;

export function clockTheme(date = new Date()): "light" | "dark" {
  const minutes = date.getHours() * 60 + date.getMinutes();
  return minutes >= DAWN && minutes < DUSK ? "light" : "dark";
}

/** Sigue el reloj mientras la página está abierta (al amanecer o al anochecer cambia sola), hasta que la
 * persona elige un tema con el botón: desde ahí manda su elección durante la visita. */
export function useClockTheme() {
  useEffect(() => {
    let chosen = false;
    const stop = onThemeChange((manual) => {
      if (manual) chosen = true;
    });
    const tick = () => {
      const want = clockTheme();
      if (!chosen && (want === "dark") !== isDark()) switchTheme(want, { manual: false });
    };
    tick();
    const timer = setInterval(tick, 60_000);
    return () => {
      stop();
      clearInterval(timer);
    };
  }, []);
}
