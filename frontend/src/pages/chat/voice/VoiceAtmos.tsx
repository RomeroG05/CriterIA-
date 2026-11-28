// Fondo del modo voz: halo cálido detrás del cuy (uno tranquilo, uno que respira al pensar, uno que late al hablar)
// y otro que se expande y brilla con el volumen real de la voz, más un grano fino imperceptible.
import { memo, useEffect, useRef } from "react";
import { ThemeScene } from "../../../components/ThemeScene";
import { reducedMotion } from "../../../lib/motion";
import type { Meter } from "./meter";

export const VoiceAtmos = memo(function VoiceAtmos({ meter }: { meter: Meter }) {
  const live = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (reducedMotion()) return;
    let smooth = 0;
    return meter.subscribe(({ level }) => {
      smooth += (Math.min(1, level) - smooth) * 0.12;
      const el = live.current;
      if (!el) return;
      el.style.opacity = (smooth * 0.9).toFixed(3);
      el.style.transform = `translate(-50%, -50%) scale(${(0.8 + smooth * 0.35).toFixed(3)})`;
    });
  }, [meter]);
  return (
    <div className="voice-atmos" aria-hidden="true">
      <ThemeScene variant="voice" />
      <span className="halo halo-calm" />
      <span className="halo halo-think" />
      <span className="halo halo-speak" />
      <span className="halo-live" ref={live} />
      <span className="voice-grain" />
    </div>
  );
});
