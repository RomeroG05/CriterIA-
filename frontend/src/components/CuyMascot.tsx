// El cuy de CriterIA: 20 expresiones ilustradas (static/img/cuy/poses), todas con el mismo encuadre, así que el
// cuy no salta de sitio al cambiar. La expresión llega de `activity` (fuera de React):
// - cambio de expresión: la nueva entra con un micro-rebote de muelle y la anterior se desvanece (140 ms);
// - cada expresión tiene su bucle sutil (respirar, mecerse, masticar…) y un gesto de entrada (WAAPI, se suma);
// - al hablar, la boca (atenta · hablando · entusiasmo) se escribe en un atributo del nodo: ningún render por sílaba.
import { memo, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { activity, EXPRESSIONS, type Expression } from "../lib/activity";
import { reducedMotion } from "../lib/motion";
import { useStatic } from "../state/app";
import "./cuy.css";

type Variant = "dock" | "hero";
const SPRING = "linear(0, 0.3 9%, 0.83 22%, 1.04 33%, 1.06 39%, 1.02 52%, 0.995 68%, 1)";
const ADD = { composite: "add" as CompositeOperation };

/** Gesto con el que entra cada expresión (se suma al bucle en curso). */
const ENTER: Partial<Record<Expression, { frames: Keyframe[]; ms: number; easing: string }>> = {
  happy: { frames: [{ transform: "translateY(0)" }, { transform: "translateY(-7%)", offset: 0.4 }, { transform: "translateY(0) scale(1.02, 0.98)", offset: 0.75 }, { transform: "translateY(0)" }], ms: 520, easing: "ease-out" },
  celebrate: { frames: [{ transform: "translateY(0)" }, { transform: "translateY(-9%)", offset: 0.35 }, { transform: "translateY(0)", offset: 0.62 }, { transform: "translateY(-4%)", offset: 0.8 }, { transform: "translateY(0)" }], ms: 700, easing: "ease-out" },
  thumbs_up: { frames: [{ transform: "rotate(0)" }, { transform: "rotate(-4deg)", offset: 0.4 }, { transform: "rotate(0)" }], ms: 420, easing: "ease-out" },
  surprised: { frames: [{ transform: "scale(1)" }, { transform: "scale(1.06) translateY(-3%)", offset: 0.3 }, { transform: "scale(1)" }], ms: 380, easing: "ease-out" },
  shocked: { frames: [{ transform: "translateX(0)" }, { transform: "translateX(-3%)" }, { transform: "translateX(3%)" }, { transform: "translateX(-2%)" }, { transform: "translateX(1%)" }, { transform: "translateX(0)" }], ms: 460, easing: "ease-out" },
  annoyed: { frames: [{ transform: "rotate(0)" }, { transform: "rotate(-3deg)" }, { transform: "rotate(3deg)" }, { transform: "rotate(-1.5deg)" }, { transform: "rotate(0)" }], ms: 420, easing: "ease-out" },
  confused: { frames: [{ transform: "rotate(0)" }, { transform: "rotate(-5deg)", offset: 0.35 }, { transform: "rotate(3deg)", offset: 0.7 }, { transform: "rotate(0)" }], ms: 640, easing: "ease-in-out" },
  sad: { frames: [{ transform: "translateY(0)" }, { transform: "translateY(4%)" }], ms: 520, easing: "ease-out" },
  love: { frames: [{ transform: "scale(1)" }, { transform: "scale(1.05)", offset: 0.35 }, { transform: "scale(0.99)", offset: 0.7 }, { transform: "scale(1)" }], ms: 560, easing: "ease-out" },
  shy: { frames: [{ transform: "translateX(0)" }, { transform: "translateX(-3%) rotate(-2deg)", offset: 0.5 }, { transform: "translateX(0)" }], ms: 600, easing: "ease-in-out" },
  cool: { frames: [{ transform: "rotate(0)" }, { transform: "rotate(3deg) translateY(-2%)", offset: 0.4 }, { transform: "rotate(0)" }], ms: 480, easing: "ease-out" },
  peeking: { frames: [{ transform: "translateY(42%)" }, { transform: "translateY(0)" }], ms: 620, easing: SPRING },
};
const TALK: { mouth: string; pose: Expression }[] = [
  { mouth: "closed", pose: "idle" },
  { mouth: "open", pose: "speaking" },
  { mouth: "cheer", pose: "celebrate" },
];

export const CuyMascot = memo(function CuyMascot({ size, variant }: { size: number; variant: Variant }) {
  const expression = useSyncExternalStore(activity.subscribe, activity.getExpression, () => "idle" as Expression);
  const listening = useSyncExternalStore(activity.subscribe, activity.isListening, () => false);
  const asset = useStatic();
  const root = useRef<HTMLDivElement>(null);
  const react = useRef<HTMLDivElement>(null);
  const [layers, setLayers] = useState<{ expression: Expression; id: number }[]>([{ expression, id: 0 }]);
  const pose = (name: Expression) => asset(`img/cuy/poses/${name}.webp`);

  // Precarga de las 20 poses cuando el navegador está libre: los cambios de expresión son inmediatos.
  useEffect(() => {
    const load = () => EXPRESSIONS.forEach((name) => (new Image().src = pose(name)));
    if (window.requestIdleCallback) {
      const handle = window.requestIdleCallback(load);
      return () => window.cancelIdleCallback(handle);
    }
    const handle = window.setTimeout(load, 600);
    return () => clearTimeout(handle);
  }, []);

  // Cruce: la expresión nueva se monta encima; la anterior se retira al terminar su salida.
  useEffect(() => {
    setLayers((current) => (current.at(-1)!.expression === expression ? current : [...current.slice(-1), { expression, id: current.at(-1)!.id + 1 }]));
    const timer = window.setTimeout(() => setLayers((current) => current.slice(-1)), 180);
    const enter = ENTER[expression];
    if (enter && !reducedMotion()) react.current?.animate(enter.frames, { duration: enter.ms, easing: enter.easing, ...ADD });
    return () => clearTimeout(timer);
  }, [expression]);

  // Boca: la fuente avisa solo cuando cambia; se escribe directo en el nodo.
  useEffect(
    () =>
      activity.onMouth((mouth) => {
        if (root.current) root.current.dataset.mouth = mouth;
      }),
    [],
  );

  // Al escribir, asiente apenas con cada tecla.
  useEffect(
    () =>
      activity.onKey(() => {
        if (reducedMotion()) return;
        react.current?.animate([{ transform: "translateY(0)" }, { transform: "translateY(1.5%)" }, { transform: "translateY(0)" }], { duration: 180, easing: "ease-out", ...ADD });
      }),
    [],
  );

  const onPointerDown = () => {
    activity.poke();
    if (reducedMotion()) return;
    react.current?.animate([{ transform: "scale(1)" }, { transform: "scale(0.94, 1.04)", offset: 0.3 }, { transform: "scale(1)" }], { duration: 360, easing: SPRING, ...ADD });
  };

  const speaking = expression === "speaking";
  return (
    <div
      ref={root}
      className={`cuy cuy--${variant}`}
      data-expression={expression}
      data-listening={listening || undefined}
      data-mouth="closed"
      style={{ width: size }}
      aria-hidden="true"
      onPointerDown={onPointerDown}
    >
      <div className="cuy-react" ref={react}>
        <div className="cuy-loop">
          {speaking ? (
            <div className="cuy-talk">
              {TALK.map((frame) => (
                <img key={frame.mouth} className={`cuy-pose talk-${frame.mouth}`} src={pose(frame.pose)} alt="" draggable={false} />
              ))}
            </div>
          ) : (
            layers.map((layer, index) => (
              <img
                key={layer.id}
                className="cuy-pose"
                data-state={index < layers.length - 1 ? "out" : layer.id === 0 ? "still" : "in"}
                src={pose(layer.expression)}
                alt=""
                draggable={false}
              />
            ))
          )}
        </div>
      </div>
    </div>
  );
});
