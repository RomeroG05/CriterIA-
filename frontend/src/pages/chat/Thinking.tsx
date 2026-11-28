// Estado «pensando»: desde que se envía hasta el primer token. Muestra la etapa real del backend, cuántos
// fragmentos encontró y los segundos transcurridos; el esqueleto reserva el alto de las primeras líneas.
import { useEffect, useState } from "react";
import { useT } from "../../lib/i18n";
import type { Stage } from "../../lib/types";

const ORDER: Stage[] = ["analyzing", "searching", "writing"];
const SLOW = 9; // s: a partir de aquí se avisa de que la IA local tarda más de lo normal

function useCrossfade<T>(value: T) {
  const [layers, setLayers] = useState([{ value, id: 0 }]);
  useEffect(() => {
    setLayers((current) => (current.at(-1)!.value === value ? current : [current.at(-1)!, { value, id: current.at(-1)!.id + 1 }]));
    const timer = window.setTimeout(() => setLayers((current) => current.slice(-1)), 240);
    return () => clearTimeout(timer);
  }, [value]);
  return layers;
}

export function Thinking({ stage, startedAt, found }: { stage: Stage; startedAt: number; found: number }) {
  const t = useT();
  const [seconds, setSeconds] = useState(0);
  const labels = useCrossfade(stage);
  const step = stage === "translating" ? 3 : ORDER.indexOf(stage) + 1;

  useEffect(() => {
    const tick = () => setSeconds(Math.floor((performance.now() - startedAt) / 1000));
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [startedAt]);

  return (
    <div className="thinking">
      <div className="thinking-row">
        <span className="thinking-label" role="status">
          {labels.map((layer, index) => (
            <span key={layer.id} className="thinking-text" data-leaving={index < labels.length - 1 || undefined}>
              {t(layer.value)}
            </span>
          ))}
        </span>
        <span className="thinking-steps" aria-hidden="true">
          {[1, 2, 3].map((n) => (
            <i key={n} data-on={n <= step || undefined} data-current={n === step || undefined} />
          ))}
        </span>
        <span className="thinking-time" data-visible={seconds >= 3 || undefined} aria-hidden="true">
          {seconds} s
        </span>
      </div>
      <p className="thinking-found" data-visible={found > 0 || seconds >= SLOW || undefined}>
        {seconds >= SLOW ? (
          <span key="slow" className="thinking-slow">
            {found > 0 ? `${t("fragmentsFound", { n: found })} · ` : ""}
            {t("slowAnswer")}
          </span>
        ) : found > 0 ? (
          t("fragmentsFound", { n: found })
        ) : (
          "\u00a0"
        )}
      </p>
      <div className="skeleton" aria-hidden="true">
        <i />
        <i />
        <i />
      </div>
    </div>
  );
}
