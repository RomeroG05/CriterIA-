// Pantalla del modo voz. Django solo renderiza su contenedor (#voice-mode) para usuarios registrados.
// Orquesta tres piezas desacopladas: el motor (escucha, Whisper, consulta y Piper), la cara del cuy (VoiceFace, que
// elige entre sus 16 fotos) y el bus de niveles de audio (Meter). React solo se entera de lo que cambia de vez en
// cuando: fase, textos, pausa. Al abrir, todo entra en cascada; al cerrar, sale junto antes de desmontarse.
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { reducedMotion } from "../../../lib/motion";
import { isDark } from "../../../lib/theme";
import { useStrings, useT } from "../../../lib/i18n";
import type { Mode } from "../../../lib/types";
import { useChatActions, useChatMeta } from "../../../state/chat";
import { useToast } from "../../../state/toast";
import { CuyVoiceOrb } from "./CuyVoiceOrb";
import { VoiceEngine, type VoicePhase } from "./engine";
import { Meter } from "./meter";
import { VoiceAtmos } from "./VoiceAtmos";
import { VoiceCaptions, type Said } from "./VoiceCaptions";
import { VoiceDock } from "./VoiceDock";
import { VoiceHeader } from "./VoiceHeader";
import { VoiceFace } from "./voiceFace";
import "./voice.css";

export const canTalk = () =>
  !!navigator.mediaDevices?.getUserMedia &&
  typeof window.MediaRecorder !== "undefined" &&
  !!(window.AudioContext ?? (window as unknown as { webkitAudioContext?: unknown }).webkitAudioContext);

// El botón del compositor y la pantalla viven en ramas distintas: se encuentran aquí.
const launcher: { open: (() => void) | null } = { open: null };
export const useVoiceLauncher = () => () => launcher.open?.();

const CAPTIONS_KEY = "voice-captions";
const EXIT_MS = 300;
const readCaptions = () => {
  try {
    return localStorage.getItem(CAPTIONS_KEY) !== "off";
  } catch {
    return true;
  }
};

export function VoiceMode({ onOpen }: { onOpen: () => void }) {
  const t = useT();
  const strings = useStrings();
  const toast = useToast();
  const { mode } = useChatMeta();
  const actions = useChatActions();
  const host = useRef(document.getElementById("voice-mode"));
  const endButton = useRef<HTMLButtonElement>(null);
  const returnFocus = useRef<HTMLElement | null>(null);
  const [open, setOpen] = useState(false);
  const [closing, setClosing] = useState(false);
  const returnTo = useRef<"launcher" | "composer">("launcher");
  const [phase, setPhase] = useState<VoicePhase>("idle");
  const phaseRef = useRef<VoicePhase>("idle");
  const [status, setStatus] = useState("");
  const [heard, setHeard] = useState("");
  const [said, setSaid] = useState<Said>({ id: 0, text: "", duration: 0 });
  const [hint, setHint] = useState("");
  const [paused, setPaused] = useState(false);
  const [captions, setCaptions] = useState(readCaptions);
  const face = useRef(new VoiceFace()).current;
  const meter = useRef(new Meter()).current;
  const engine = useRef<VoiceEngine | null>(null);

  if (!engine.current) {
    engine.current = new VoiceEngine(
      {
        phase: (next, text) => {
          meter.phase = next;
          phaseRef.current = next;
          face.setPhase(next);
          setPhase(next);
          setStatus(text ?? "");
        },
        heard: (text) => {
          face.heard(text);
          setHeard(text);
        },
        said: (text, duration = 0) => setSaid((current) => ({ id: current.id + 1, text, duration })),
        hint: setHint,
        paused: setPaused,
        level: (level, mic, out) => {
          face.level(mic, out);
          meter.push(level, mic, out);
        },
        answered: (status, _content, citations, tone) => face.answered(status, citations, tone),
        turnDone: () => face.turnDone(),
        // El motor ya calló y soltó el micrófono: la pantalla sale con su animación y luego se desmonta.
        closed: () => {
          face.close();
          setClosing(true);
          window.setTimeout(() => {
            setClosing(false);
            setOpen(false);
          }, reducedMotion() ? 120 : EXIT_MS);
        },
      },
      {
        send: (text, options) => actions.send(text, options),
        stop: () => actions.stop(),
        isBusy: () => actions.isBusy(),
        language: () => actions.currentLanguage(),
      },
      strings,
    );
  }

  useEffect(() => face.setMode(mode), [face, mode]);

  useEffect(() => {
    launcher.open = () => {
      if (actions.isBusy()) return;
      returnFocus.current = document.activeElement as HTMLElement | null;
      returnTo.current = "launcher";
      void engine.current!.open().then((ok) => {
        if (!ok) return toast(t("micDenied"));
        face.open(actions.currentMode());
        onOpen();
        setOpen(true);
      });
    };
    return () => {
      launcher.open = null;
    };
  }, [actions, face, onOpen, t, toast]);

  // Abierta: el resto de la app queda inerte y la barra del sistema toma el color del modo voz.
  useEffect(() => {
    const el = host.current;
    const root = document.getElementById("root");
    if (!el || !root) return;
    el.hidden = !open;
    root.inert = open;
    document.body.classList.toggle("voice-open", open);
    const metas = Array.from(document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]'));
    const previous = metas.map((m) => m.content);
    if (open) {
      metas.forEach((m) => (m.content = isDark() ? "#131210" : "#f3e7d3"));
      endButton.current?.focus();
    }
    return () => {
      if (!open) return;
      metas.forEach((m, i) => (m.content = previous[i]!));
      root.inert = false;
      el.hidden = true;
      document.body.classList.remove("voice-open");
      if (returnTo.current === "composer") {
        // «Volver al chat escrito»: la conversación hablada ya está en el hilo; se sigue escribiendo al final.
        const thread = document.querySelector<HTMLElement>(".thread");
        thread?.scrollTo({ top: thread.scrollHeight, behavior: reducedMotion() ? "auto" : "smooth" });
        document.getElementById("prompt")?.focus({ preventScroll: true });
      } else returnFocus.current?.focus();
    };
  }, [face, open]);

  useEffect(() => () => engine.current?.close(), []);

  const onMode = useCallback((next: Mode) => actions.setMode(next), [actions]);
  const onOrb = useCallback(() => {
    const before = phaseRef.current;
    engine.current?.orb(); // interrumpe si habla o piensa; reanuda si estaba en pausa
    face.poke(before);
  }, [face]);
  const onChat = useCallback(() => {
    returnTo.current = "composer";
    engine.current?.close();
  }, []);
  const onPause = useCallback(() => engine.current?.togglePause(), []);
  const onEnd = useCallback(() => engine.current?.close(), []);
  const onCaptions = useCallback(
    () =>
      setCaptions((on) => {
        try {
          localStorage.setItem(CAPTIONS_KEY, on ? "off" : "on");
        } catch {
          /* almacenamiento bloqueado: dura la sesión */
        }
        return !on;
      }),
    [],
  );

  if (!host.current) return null;
  return createPortal(
    open ? (
      <div
        className="voice"
        role="dialog"
        aria-modal="true"
        aria-labelledby="voice-title"
        data-state={phase}
        data-mode={mode}
        data-closing={closing || undefined}
        onKeyDown={(event) => event.key === "Escape" && engine.current?.close()}
      >
        <VoiceAtmos meter={meter} />
        <VoiceHeader meter={meter} mode={mode} captions={captions} onMode={onMode} onCaptions={onCaptions} />
        <div className="voice-stage">
          <CuyVoiceOrb face={face} meter={meter} mode={mode} label={t("interrupt")} onPress={onOrb} />
          <VoiceCaptions status={status} heard={heard} said={said} hint={hint} captions={captions} />
        </div>
        <VoiceDock paused={paused} listening={phase === "listening"} endRef={endButton} onChat={onChat} onPause={onPause} onEnd={onEnd} />
      </div>
    ) : null,
    host.current,
  );
}
