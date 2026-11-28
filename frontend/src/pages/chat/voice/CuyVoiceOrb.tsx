// Núcleo del modo voz: el retrato del cuy en su medallón y un sistema orbital que vive con el audio.
// - Escuchando: los anillos respiran con la amplitud del micrófono, unos destellos se encienden y el cuy se inclina
//   apenas hacia tu voz.
// - Pensando: los anillos punteados giran en sentidos opuestos, el disco late y un brillo recorre su borde (CSS).
// - Respondiendo: cada subida de la voz de CriterIA emite una onda concéntrica hacia fuera.
// Todo por `transform`/`opacity`, escrito en los nodos desde el bus de niveles con un suavizado extra: cero renders.
import { memo, useCallback, useEffect, useRef, type CSSProperties } from "react";
import { reducedMotion } from "../../../lib/motion";
import type { Mode } from "../../../lib/types";
import { CuyPortrait } from "./CuyPortrait";
import type { Meter } from "./meter";
import type { VoiceFace } from "./voiceFace";

const SPARKS = 8;
const WAVES = 4;
const SPRING = "linear(0, 0.3 9%, 0.83 22%, 1.04 33%, 1.06 39%, 1.02 52%, 0.995 68%, 1)";

interface Props {
  face: VoiceFace;
  meter: Meter;
  mode: Mode;
  label: string;
  onPress: () => void;
}

export const CuyVoiceOrb = memo(function CuyVoiceOrb({ face, meter, mode, label, onPress }: Props) {
  const rings = useRef<(HTMLSpanElement | null)[]>([]);
  const sparks = useRef<(HTMLElement | null)[]>([]);
  const waves = useRef<(HTMLSpanElement | null)[]>([]);
  const disc = useRef<HTMLSpanElement>(null);
  const leanEl = useRef<HTMLDivElement | null>(null);
  const setLean = useCallback((el: HTMLDivElement | null) => void (leanEl.current = el), []);

  useEffect(() => {
    if (reducedMotion()) return;
    let smooth = 0;
    let lean = 0;
    let lastWave = 0;
    let previousOut = 0;
    let nextWave = 0;
    return meter.subscribe(({ level, mic, out, phase, now }) => {
      smooth += (Math.min(1, level) - smooth) * 0.22; // segundo suavizado: sin vibraciones a 60 fps
      const L = smooth;
      const [outer, middle, inner] = rings.current;
      if (outer) {
        outer.style.transform = `scale(${(1.07 + L * 0.3).toFixed(3)})`;
        outer.style.opacity = (0.22 + L * 0.6).toFixed(3);
      }
      if (middle) middle.style.transform = `scale(${(1.025 + L * 0.13).toFixed(3)})`;
      if (inner) inner.style.transform = `scale(${(1 + L * 0.045).toFixed(3)})`;
      if (disc.current) disc.current.style.transform = `scale(${(1 + L * 0.022).toFixed(3)})`;

      // El cuy se inclina hacia tu voz mientras escucha (y vuelve despacio al callar).
      const listening = phase === "listening";
      lean += ((listening ? Math.min(1, mic * 8) : 0) - lean) * 0.12;
      if (leanEl.current) leanEl.current.style.transform = `rotate(${(-lean * 3).toFixed(2)}deg) translateX(${(-lean * 1.5).toFixed(2)}%)`;

      // Destellos: solo al escuchar, cada uno con su fase para que no se enciendan a la vez.
      sparks.current.forEach((spark, i) => {
        if (!spark) return;
        const flicker = 0.55 + 0.45 * Math.sin(now * 0.004 + i * 1.7);
        const glow = listening ? Math.min(1, mic * 9) * flicker : 0;
        spark.style.opacity = glow.toFixed(3);
        spark.style.transform = `scale(${(0.4 + glow * 0.8).toFixed(3)})`;
      });

      // Ondas: al hablar, cada subida marcada de la voz emite una (con un respiro mínimo entre ellas).
      if (phase === "speaking" && out > 0.05 && out > previousOut * 1.25 && now - lastWave > 320) {
        const wave = waves.current[nextWave % WAVES];
        nextWave++;
        lastWave = now;
        wave?.animate(
          [
            { transform: "scale(1)", opacity: Math.min(0.75, 0.3 + out * 2) },
            { transform: `scale(${(1.55 + Math.min(0.35, out)).toFixed(2)})`, opacity: 0 },
          ],
          { duration: 1150, easing: "cubic-bezier(0.23, 1, 0.32, 1)" },
        );
      }
      previousOut = previousOut * 0.7 + out * 0.3;
    });
  }, [meter]);

  // Cambio de contexto (Conceptos · Casos · Dilemas): el medallón late una vez.
  const firstMode = useRef(true);
  useEffect(() => {
    if (firstMode.current) {
      firstMode.current = false;
      return;
    }
    if (reducedMotion()) return;
    disc.current?.parentElement?.animate(
      [{ transform: "scale(1)" }, { transform: "scale(1.045)", offset: 0.3 }, { transform: "scale(1)" }],
      { duration: 420, easing: SPRING },
    );
  }, [mode]);

  return (
    <button type="button" className="voice-orb" aria-label={label} onClick={onPress}>
      <span className="orb-waves" aria-hidden="true">
        {Array.from({ length: WAVES }, (_, i) => (
          <span key={i} className="orb-wave" ref={(el) => void (waves.current[i] = el)} />
        ))}
      </span>
      {(["outer", "middle", "inner"] as const).map((name, i) => (
        <span key={name} className={`orb-ring orb-ring-${name}`} ref={(el) => void (rings.current[i] = el)} aria-hidden="true">
          <b style={{ "--i": 2 - i } as CSSProperties}>
            <i />
          </b>
        </span>
      ))}
      <span className="orb-sparks" aria-hidden="true">
        {Array.from({ length: SPARKS }, (_, i) => (
          <span key={i} className="orb-spark" style={{ "--a": `${(360 / SPARKS) * i + (i % 2 ? 9 : -6)}deg`, "--r": i % 2 ? "57%" : "62%" } as CSSProperties}>
            <i ref={(el) => void (sparks.current[i] = el)} />
          </span>
        ))}
      </span>
      <span className="orb-medallion">
        <span className="orb-disc" ref={disc} aria-hidden="true">
          <CuyPortrait face={face} lean={setLean} />
        </span>
        <span className="orb-rim" aria-hidden="true" />
      </span>
    </button>
  );
});
