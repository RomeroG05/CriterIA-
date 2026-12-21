// La voz del cuy: un sintetizador mínimo con Web Audio, sin archivos. Sílabas tipo «cui» (triángulo con un
// deslizamiento hacia arriba, paso bajo cálido, envolvente corta) mientras el texto aparece, y motivos breves
// para cada emoción. Volumen bajo y un compresor al final: nunca estridente.
// - Solo suena después de un gesto del usuario (política de reproducción automática del navegador).
// - Calla con la pestaña oculta y mientras el modo voz está abierto (no se mezcla con la voz de CriterIA).
// - En la conversación escrita calla siempre: solo suena en el modo voz y en la landing.
// - Se silencia desde el botón junto al cuy; la preferencia se guarda en localStorage.
import { activity, type Cue } from "./activity";

const KEY = "cuy-voice";
const PENTATONIC = [0, 2, 4, 7, 9, 12]; // semitonos sobre la nota base: siempre suena «afinado»
const BASE = 660; // Hz: voz pequeña

type Note = { at: number; freq: number; to?: number; dur: number; gain?: number; type?: OscillatorType; vibrato?: number };

const semitone = (n: number) => Math.pow(2, n / 12);

const MOTIFS: Record<Cue, Note[]> = {
  happy: [{ at: 0, freq: 660, to: 740, dur: 0.09 }, { at: 0.09, freq: 830, to: 880, dur: 0.09 }, { at: 0.18, freq: 990, to: 1100, dur: 0.16 }],
  celebrate: [{ at: 0, freq: 660, dur: 0.08 }, { at: 0.08, freq: 830, dur: 0.08 }, { at: 0.16, freq: 990, dur: 0.08 }, { at: 0.24, freq: 1320, to: 1400, dur: 0.2, vibrato: 12 }],
  thumbs: [{ at: 0, freq: 740, to: 830, dur: 0.07 }, { at: 0.08, freq: 990, to: 1050, dur: 0.11 }],
  thinking: [{ at: 0, freq: 520, to: 560, dur: 0.16, type: "sine" }, { at: 0.2, freq: 560, to: 600, dur: 0.22, type: "sine", vibrato: 6 }],
  surprised: [{ at: 0, freq: 600, to: 1150, dur: 0.16 }],
  wake: [{ at: 0, freq: 700, to: 1000, dur: 0.1 }],
  sad: [{ at: 0, freq: 620, to: 520, dur: 0.24, type: "sine", vibrato: 7 }, { at: 0.26, freq: 520, to: 430, dur: 0.32, type: "sine", vibrato: 7 }],
  shocked: [{ at: 0, freq: 900, to: 1300, dur: 0.07 }, { at: 0.09, freq: 1200, to: 700, dur: 0.18 }],
  confused: [{ at: 0, freq: 640, to: 760, dur: 0.12, type: "sine" }, { at: 0.14, freq: 760, to: 600, dur: 0.18, type: "sine" }],
  annoyed: [{ at: 0, freq: 420, to: 390, dur: 0.07, gain: 0.8 }, { at: 0.1, freq: 400, to: 360, dur: 0.09, gain: 0.8 }],
  love: [{ at: 0, freq: 740, to: 780, dur: 0.18, type: "sine", vibrato: 9 }, { at: 0.2, freq: 990, to: 1040, dur: 0.3, type: "sine", vibrato: 9 }],
  shy: [{ at: 0, freq: 830, to: 780, dur: 0.12, type: "sine" }, { at: 0.13, freq: 780, to: 740, dur: 0.16, type: "sine" }],
  cool: [{ at: 0, freq: 520, dur: 0.07 }, { at: 0.08, freq: 780, to: 820, dur: 0.18 }],
  poke: [{ at: 0, freq: 760, to: 1060, dur: 0.1 }],
  pop: [{ at: 0, freq: 880, to: 1320, dur: 0.06, type: "sine", gain: 0.8 }],
  stamp: [{ at: 0, freq: 330, to: 220, dur: 0.09, type: "sine", gain: 1.1 }, { at: 0.07, freq: 990, to: 1180, dur: 0.1, gain: 0.7 }],
};

class CuyVoice {
  private ctx: AudioContext | null = null;
  private out: GainNode | null = null;
  private listeners = new Set<() => void>();
  enabled = readEnabled();

  constructor() {
    // El contexto de audio nace con el primer gesto del usuario (si no, el navegador lo bloquea).
    const unlock = () => {
      const page = document.documentElement.dataset.page;
      if (this.enabled && (page === "chat" || page === "landing")) this.ensure();
    };
    addEventListener("pointerdown", unlock, { capture: true, passive: true });
    addEventListener("keydown", unlock, { capture: true });
    activity.onCue((cue) => this.cue(cue));
    activity.onSyllable(() => this.syllable());
  }

  subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => void this.listeners.delete(listener);
  };
  getEnabled = () => this.enabled;

  toggle() {
    this.enabled = !this.enabled;
    try {
      localStorage.setItem(KEY, this.enabled ? "on" : "off");
    } catch {
      /* almacenamiento bloqueado: la preferencia dura la sesión */
    }
    if (this.enabled) {
      this.ensure();
      this.cue("poke");
    } else void this.ctx?.suspend();
    this.listeners.forEach((fn) => fn());
  }

  private ensure() {
    if (!this.ctx) {
      const Context = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!Context) return;
      const ctx = new Context();
      const compressor = ctx.createDynamicsCompressor();
      compressor.threshold.value = -24;
      compressor.ratio.value = 6;
      const out = ctx.createGain();
      out.gain.value = 0.55;
      out.connect(compressor).connect(ctx.destination);
      this.ctx = ctx;
      this.out = out;
    }
    if (this.ctx.state === "suspended") void this.ctx.resume();
  }

  // En el modo voz solo suenan el «mmm» al pensar (el micrófono no graba y la voz de CriterIA aún no suena) y el
  // «¡cui!» al tocar al cuy (dura 0,1 s: la detección de voz exige 0,2 s, así que no cuenta como tu voz).
  // Cualquier otro sonido se mezclaría con la voz de CriterIA o se colaría en lo que dices.
  private silent(cue?: Cue) {
    const voiceOpen = document.body.classList.contains("voice-open");
    // En la conversación escrita el cuy no suena (es una herramienta de trabajo); sí en el modo voz y en la landing.
    const textChat = document.documentElement.dataset.page === "chat" && !voiceOpen;
    return !this.enabled || !this.ctx || this.ctx.state !== "running" || document.hidden || textChat || (voiceOpen && cue !== "thinking" && cue !== "poke");
  }

  private note({ at, freq, to, dur, gain = 1, type = "triangle", vibrato = 0 }: Note) {
    const ctx = this.ctx!;
    const t = ctx.currentTime + 0.01 + at;
    const osc = ctx.createOscillator();
    const filter = ctx.createBiquadFilter();
    const env = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, t);
    if (to) osc.frequency.exponentialRampToValueAtTime(to, t + dur * 0.8);
    if (vibrato) {
      const lfo = ctx.createOscillator();
      const depth = ctx.createGain();
      lfo.frequency.value = vibrato;
      depth.gain.value = freq * 0.018;
      lfo.connect(depth).connect(osc.frequency);
      lfo.start(t);
      lfo.stop(t + dur + 0.05);
    }
    filter.type = "lowpass";
    filter.frequency.value = 2300;
    filter.Q.value = 0.6;
    const peak = 0.09 * gain;
    env.gain.setValueAtTime(0.0001, t);
    env.gain.exponentialRampToValueAtTime(peak, t + 0.012);
    env.gain.exponentialRampToValueAtTime(peak * 0.55, t + dur * 0.5);
    env.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    osc.connect(filter).connect(env).connect(this.out!);
    osc.start(t);
    osc.stop(t + dur + 0.02);
  }

  cue(cue: Cue) {
    if (this.silent(cue)) return;
    MOTIFS[cue].forEach((note) => this.note(note));
  }

  /** Una sílaba «cui»: nota de la escala pentatónica con un deslizamiento hacia arriba. */
  syllable() {
    if (this.silent()) return;
    const step = PENTATONIC[Math.floor(Math.random() * PENTATONIC.length)]!;
    const freq = BASE * semitone(step) * (0.97 + Math.random() * 0.06);
    const dur = 0.065 + Math.random() * 0.045;
    this.note({ at: 0, freq, to: freq * (1.08 + Math.random() * 0.08), dur, gain: 0.55 });
  }
}

function readEnabled() {
  try {
    return localStorage.getItem(KEY) !== "off";
  } catch {
    return true;
  }
}

export const cuyVoice = new CuyVoice();
