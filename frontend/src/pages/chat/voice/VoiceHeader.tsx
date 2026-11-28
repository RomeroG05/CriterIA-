// Cabecera del modo voz: indicador con ecualizador en vivo y selector de modo con píldora deslizante.
import { memo, useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import { Icon } from "../../../components/Icon";
import { useT } from "../../../lib/i18n";
import { reducedMotion } from "../../../lib/motion";
import type { Mode } from "../../../lib/types";
import type { Meter } from "./meter";

const BARS = 5;
const SHAPE = [0.55, 0.85, 1, 0.8, 0.6]; // el centro sube más: forma de voz
const MODES: Mode[] = ["A", "B", "C"];

/** Ecualizador: las barras siguen el nivel real; en silencio descansan bajas y apagadas. */
function Equalizer({ meter }: { meter: Meter }) {
  const bars = useRef<(HTMLElement | null)[]>([]);
  const box = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (reducedMotion()) return;
    let active = false;
    return meter.subscribe(({ level, now }) => {
      const L = Math.min(1, level * 1.6);
      bars.current.forEach((bar, i) => {
        if (!bar) return;
        const wobble = 0.65 + 0.35 * Math.sin(now * (0.011 + i * 0.0023) + i * 1.9);
        bar.style.transform = `scaleY(${(0.2 + Math.min(0.8, L * SHAPE[i]! * wobble)).toFixed(3)})`;
      });
      const nowActive = level > 0.02;
      if (nowActive !== active && box.current) {
        active = nowActive;
        box.current.toggleAttribute("data-active", active);
      }
    });
  }, [meter]);
  return (
    <span className="voice-eq" ref={box} aria-hidden="true">
      {Array.from({ length: BARS }, (_, i) => (
        <i key={i} ref={(el) => void (bars.current[i] = el)} />
      ))}
    </span>
  );
}

/** Selector de modo: la píldora se desliza con un muelle hasta la opción elegida. */
function ModePills({ mode, onChange }: { mode: Mode; onChange: (mode: Mode) => void }) {
  const t = useT();
  const group = useRef<HTMLDivElement>(null);
  const [pill, setPill] = useState<{ x: number; w: number } | null>(null);

  useLayoutEffect(() => {
    const measure = () => {
      const el = group.current?.querySelector<HTMLElement>(`[data-mode="${mode}"]`);
      if (el?.offsetWidth) setPill({ x: el.offsetLeft, w: el.offsetWidth });
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(group.current!);
    return () => observer.disconnect();
  }, [mode]);

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const delta = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!delta) return;
    event.preventDefault();
    const next = MODES[(MODES.indexOf(mode) + delta + MODES.length) % MODES.length]!;
    onChange(next);
    requestAnimationFrame(() => group.current?.querySelector<HTMLElement>(`[data-mode="${next}"]`)?.focus());
  };

  return (
    <div className="voice-modes" role="radiogroup" aria-label={t("mode")} ref={group} onKeyDown={onKeyDown}>
      {pill ? <span className="voice-modes-pill" style={{ transform: `translateX(${pill.x}px)`, width: pill.w }} aria-hidden="true" /> : null}
      {MODES.map((m) => (
        <button key={m} type="button" role="radio" data-mode={m} aria-checked={mode === m} tabIndex={mode === m ? 0 : -1} onClick={() => onChange(m)}>
          {t(`mode${m}`)}
        </button>
      ))}
    </div>
  );
}

interface HeaderProps {
  meter: Meter;
  mode: Mode;
  captions: boolean;
  onMode: (mode: Mode) => void;
  onCaptions: () => void;
}

export const VoiceHeader = memo(function VoiceHeader({ meter, mode, captions, onMode, onCaptions }: HeaderProps) {
  const t = useT();
  const ccLabel = captions ? t("hideCaptions") : t("showCaptions");
  return (
    <header className="voice-top">
      <p className="voice-title" id="voice-title">
        <Equalizer meter={meter} />
        {t("voiceMode")}
      </p>
      <div className="voice-top-end">
        <ModePills mode={mode} onChange={onMode} />
        <button type="button" className="voice-cc" aria-pressed={captions} aria-label={ccLabel} title={ccLabel} onClick={onCaptions}>
          <Icon name="captions" />
        </button>
      </div>
    </header>
  );
});
