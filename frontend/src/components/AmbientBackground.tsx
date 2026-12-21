// Atmósfera del área de conversación: papel liso con grano fino y un aura tenue junto al compositor. Es una
// herramienta de trabajo, así que no hay escenografía: el aura solo informa (respira al pensar y late con el
// texto que aparece al hablar).
// Capa propia (position absolute, pointer-events none, contain strict); solo `transform` y `opacity`.
import { memo, useEffect, useRef, useSyncExternalStore } from "react";
import { activity, type Mood } from "../lib/activity";
import { reducedMotion } from "../lib/motion";
import "./ambient.css";

export const AmbientBackground = memo(function AmbientBackground() {
  const mood = useSyncExternalStore(activity.subscribe, activity.getMood, () => "idle" as Mood);
  const pulse = useRef<HTMLSpanElement>(null);

  // Mientras habla, el aura late con la energía del texto (escrito directamente en el nodo).
  useEffect(
    () =>
      activity.onEnergy((energy) => {
        const el = pulse.current;
        if (!el || reducedMotion()) return;
        el.style.opacity = (energy * 0.9).toFixed(3);
        el.style.transform = `translateX(-50%) scale(${(0.94 + energy * 0.1).toFixed(3)})`;
      }),
    [],
  );

  return (
    <div className="ambient" data-mood={mood} aria-hidden="true">
      <span className="ambient-aura aura-calm" />
      <span className="ambient-aura aura-active" />
      <span className="ambient-aura aura-pulse" ref={pulse} />
      <span className="ambient-grain" />
    </div>
  );
});
