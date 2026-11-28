// Atmósfera del área de conversación: luz difusa que deriva muy despacio, una retícula de cuaderno de campo que
// se desvanece hacia los bordes y grano fino. Reacciona al ánimo sin estridencias: en reposo casi no se mueve,
// al pensar el aura junto al compositor respira, y al hablar late con el texto que aparece.
// Capa propia (position absolute, pointer-events none, contain strict); solo `transform` y `opacity`.
import { memo, useEffect, useRef, useSyncExternalStore } from "react";
import { activity, type Mood } from "../lib/activity";
import { reducedMotion } from "../lib/motion";
import { useChatMeta } from "../state/chat";
import { ThemeScene } from "./ThemeScene";
import "./ambient.css";

export const AmbientBackground = memo(function AmbientBackground() {
  const mood = useSyncExternalStore(activity.subscribe, activity.getMood, () => "idle" as Mood);
  const { hasMessages } = useChatMeta();
  const drift = useRef<HTMLDivElement>(null);
  const pulse = useRef<HTMLSpanElement>(null);

  // Paralaje muy amortiguado con el puntero (solo escritorio, sin movimiento reducido).
  useEffect(() => {
    const fine = matchMedia("(hover: hover) and (pointer: fine)");
    if (!fine.matches || reducedMotion()) return;
    let frame = 0;
    let target = { x: 0, y: 0 };
    const current = { x: 0, y: 0 };
    const step = () => {
      current.x += (target.x - current.x) * 0.06;
      current.y += (target.y - current.y) * 0.06;
      if (drift.current) drift.current.style.transform = `translate3d(${(current.x * 14).toFixed(2)}px, ${(current.y * 10).toFixed(2)}px, 0)`;
      frame = Math.abs(target.x - current.x) + Math.abs(target.y - current.y) > 0.001 ? requestAnimationFrame(step) : 0;
    };
    const onMove = (event: PointerEvent) => {
      target = { x: event.clientX / innerWidth - 0.5, y: event.clientY / innerHeight - 0.5 };
      if (!frame) frame = requestAnimationFrame(step);
    };
    addEventListener("pointermove", onMove, { passive: true });
    return () => {
      removeEventListener("pointermove", onMove);
      cancelAnimationFrame(frame);
    };
  }, []);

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
      <ThemeScene variant={hasMessages ? "reading" : "welcome"} />
      <div className="ambient-drift" ref={drift}>
        <span className="orb orb-a" />
        <span className="orb orb-b" />
        <span className="orb orb-c" />
      </div>
      <span className="ambient-aura aura-calm" />
      <span className="ambient-aura aura-active" />
      <span className="ambient-aura aura-pulse" ref={pulse} />
      <span className="ambient-grain" />
    </div>
  );
});
