// Fondo ilustrado de cada tema: la biblioteca oscura y cálida, o la biblioteca de pergamino.
// Las dos escenas están siempre montadas y el tema decide cuál se ve (CSS): al cambiar de tema se funden en 380 ms,
// sin recargar imágenes. La escena ocupa la franja superior (las panorámicas son de 3,2:1) y se funde con el color
// base hacia abajo. Variantes:
// - welcome: nitidez completa y un paralaje muy sutil con el puntero (transform, solo escritorio y sin movimiento reducido);
// - reading: un velo del color de lectura sobre la columna central, para que mensajes y citas se lean perfecto;
// - voice y page: la escena más tenue, como atmósfera.
import { memo, useEffect, useRef } from "react";
import { reducedMotion } from "../lib/motion";
import { useStatic } from "../state/app";
import "./scene.css";

export type SceneVariant = "welcome" | "reading" | "voice" | "page";

export const ThemeScene = memo(function ThemeScene({ variant }: { variant: SceneVariant }) {
  const asset = useStatic();
  const layer = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = layer.current;
    if (!el || variant !== "welcome") return;
    const fine = matchMedia("(hover: hover) and (pointer: fine)");
    if (!fine.matches || reducedMotion()) return;
    let frame = 0;
    let target = { x: 0, y: 0 };
    const current = { x: 0, y: 0 };
    const step = () => {
      current.x += (target.x - current.x) * 0.05;
      current.y += (target.y - current.y) * 0.05;
      el.style.transform = `translate3d(${(-current.x * 12).toFixed(2)}px, ${(-current.y * 6).toFixed(2)}px, 0) scale(1.03)`;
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
      el.style.transform = "";
    };
  }, [variant]);

  return (
    <div className="scene" data-variant={variant} aria-hidden="true">
      <div className="scene-layer" ref={layer}>
        <img className="scene-img scene-dark" src={asset("img/tema/fondo-oscuro.webp")} alt="" width={1470} height={456} decoding="async" />
        <img className="scene-img scene-light" src={asset("img/tema/fondo-claro.webp")} alt="" width={1474} height={456} decoding="async" />
      </div>
      <span className="scene-veil" />
    </div>
  );
});
