// Estado emocional de la interfaz, fuera de React. El chat le cuenta lo que pasa; la mascota, el fondo y la voz
// se suscriben por su cuenta. Así el streaming (que cambia el estado del chat en cada fotograma) no los vuelve a
// renderizar: se enteran solo cuando cambia la expresión, y el ritmo del habla lo reciben como sílabas.
//
//   idle ─foco─▶ listening ─enviar─▶ thinking (coding · snacking si tarda) ─1.er token─▶ speaking ─fin─▶ happy ▶ chill ▶ idle
//                                              └── sad · shocked · confused · annoyed (según el fallo) ◀──┘
//   En reposo: sipping a los 25 s, sleeping a los 45 s; se despierta al escribir.

import { CODE, COMPLIMENT, THANKS } from "./sentiment";

export type Expression =
  | "idle" | "happy" | "cool" | "thinking"
  | "celebrate" | "thumbs_up" | "annoyed" | "sad"
  | "surprised" | "sleeping" | "love" | "shy"
  | "shocked" | "coding" | "snacking" | "sipping"
  | "peeking" | "chill" | "speaking" | "confused";

export const EXPRESSIONS: Expression[] = [
  "idle", "happy", "cool", "thinking", "celebrate", "thumbs_up", "annoyed", "sad", "surprised", "sleeping",
  "love", "shy", "shocked", "coding", "snacking", "sipping", "peeking", "chill", "speaking", "confused",
];

/** Ánimo general para la atmósfera (menos matices que la expresión del cuy). */
export type Mood = "idle" | "listening" | "thinking" | "speaking" | "happy" | "error";
/** Señales para la voz. */
export type Cue = "happy" | "thinking" | "surprised" | "sad" | "love" | "shy" | "poke" | "annoyed" | "thumbs" | "celebrate" | "confused" | "shocked" | "cool" | "wake" | "pop" | "stamp";
export type FailKind = "network" | "server" | "unexpected" | "validation" | "timeout" | "rate";
type Phase = "idle" | "thinking" | "speaking" | "error";
type Listener = () => void;
type Step = { expression: Expression; ms: number };

const SLOW_MS = 9000; // espera larga: se pone a comer una galleta
const SIP_MS = 25000;
const SLEEP_MS = 45000;
const ENERGY_HALF_LIFE = 140;

const ERROR_EXPRESSION: Record<FailKind, Expression> = {
  network: "sad",
  server: "sad",
  unexpected: "shocked",
  validation: "confused",
  timeout: "confused",
  rate: "annoyed",
};
const ERROR_CUE: Record<FailKind, Cue> = { network: "sad", server: "sad", unexpected: "shocked", validation: "confused", timeout: "confused", rate: "annoyed" };

/** Boca del cuy mientras habla: cerrada (pose atenta), abierta (pose de habla) o entusiasmo (pose de celebración). */
export type Mouth = "closed" | "open" | "cheer";

class Activity {
  private phase: Phase = "idle";
  private errorExpression: Expression = "sad";
  private listening = false;
  private topicCode = false;
  private userMood: "thanks" | "compliment" | null = null;
  private slow = false;
  private rest: "idle" | "sipping" | "sleeping" = "idle";
  private queue: Step[] = [];
  private stepTimer = 0;
  private slowTimer = 0;
  private restTimers: number[] = [];
  private taps: number[] = [];
  private expression: Expression = "peeking";
  private mood: Mood = "idle";
  private listeners = new Set<Listener>();
  private cueListeners = new Set<(cue: Cue) => void>();
  private syllableListeners = new Set<() => void>();
  private mouthListeners = new Set<(mouth: Mouth) => void>();
  private mouthTimer = 0;
  private keyListeners = new Set<Listener>();
  private energyListeners = new Set<(energy: number) => void>();
  private energyValue = 0;
  private frame = 0;
  private last = 0;
  private lastSyllable = 0;
  private syllableGap = 120;

  constructor() {
    // Al entrar, el cuy se asoma; luego queda en reposo.
    this.play([{ expression: "peeking", ms: 1300 }]);
    this.armRest();
  }

  // ---------- Suscripción ----------
  subscribe = (listener: Listener) => {
    this.listeners.add(listener);
    return () => void this.listeners.delete(listener);
  };
  getExpression = () => this.expression;
  getMood = () => this.mood;
  isListening = () => this.listening && this.phase === "idle" && !this.queue.length;

  onCue(listener: (cue: Cue) => void) {
    this.cueListeners.add(listener);
    return () => void this.cueListeners.delete(listener);
  }
  onMouth(listener: (mouth: Mouth) => void) {
    this.mouthListeners.add(listener);
    return () => void this.mouthListeners.delete(listener);
  }
  private mouth(mouth: Mouth) {
    this.mouthListeners.forEach((fn) => fn(mouth));
  }
  onSyllable(listener: () => void) {
    this.syllableListeners.add(listener);
    return () => void this.syllableListeners.delete(listener);
  }
  onKey(listener: Listener) {
    this.keyListeners.add(listener);
    return () => void this.keyListeners.delete(listener);
  }
  onEnergy(listener: (energy: number) => void) {
    this.energyListeners.add(listener);
    return () => void this.energyListeners.delete(listener);
  }
  private cue(cue: Cue) {
    this.cueListeners.forEach((fn) => fn(cue));
  }

  // ---------- Cálculo ----------
  private base(): Expression {
    if (this.phase === "error") return this.errorExpression;
    if (this.phase === "thinking") return this.topicCode ? "coding" : this.slow ? "snacking" : "thinking";
    if (this.phase === "speaking") return this.topicCode ? "coding" : "speaking";
    return this.rest;
  }

  private recompute() {
    const expression = this.queue[0]?.expression ?? this.base();
    const mood: Mood =
      this.phase === "thinking" ? "thinking"
        : this.phase === "speaking" ? "speaking"
          : this.phase === "error" ? "error"
            : this.queue.length && ["happy", "chill", "celebrate", "love", "shy", "thumbs_up", "cool"].includes(this.queue[0]!.expression) ? "happy"
              : this.isListening() ? "listening"
                : "idle";
    if (expression === this.expression && mood === this.mood) {
      this.listeners.forEach((fn) => fn()); // `listening` también lo leen los suscriptores
      return;
    }
    this.expression = expression;
    this.mood = mood;
    this.listeners.forEach((fn) => fn());
  }

  /** Reproduce una secuencia de expresiones pasajeras (p. ej. happy → chill) y vuelve a la de base. */
  private play(steps: Step[]) {
    clearTimeout(this.stepTimer);
    this.queue = steps;
    const next = () => {
      if (!this.queue.length) return this.recompute();
      this.recompute();
      this.stepTimer = window.setTimeout(() => {
        this.queue.shift();
        next();
      }, this.queue[0]!.ms);
    };
    next();
  }
  private clearQueue() {
    clearTimeout(this.stepTimer);
    this.queue = [];
  }

  // Reposo: bebe su té a los 25 s y se duerme a los 45 s sin actividad.
  private armRest() {
    this.restTimers.forEach(clearTimeout);
    this.restTimers = [
      window.setTimeout(() => this.setRest("sipping"), SIP_MS),
      window.setTimeout(() => this.setRest("sleeping"), SLEEP_MS),
    ];
  }
  private setRest(rest: "idle" | "sipping" | "sleeping") {
    if (this.phase !== "idle" || this.rest === rest) return;
    this.rest = rest;
    this.recompute();
  }
  /** Cualquier actividad del usuario: despierta y reinicia la cuenta del reposo. */
  private wake() {
    const wasSleeping = this.rest === "sleeping";
    this.rest = "idle";
    this.armRest();
    if (wasSleeping) {
      this.cue("wake");
      this.play([{ expression: "surprised", ms: 700 }]);
    }
  }

  // ---------- Eventos del chat ----------
  submit(text: string) {
    this.wake();
    this.clearQueue();
    this.phase = "thinking";
    this.topicCode = CODE.test(text);
    this.userMood = THANKS.test(text) ? "thanks" : COMPLIMENT.test(text) ? "compliment" : null;
    this.slow = false;
    clearTimeout(this.slowTimer);
    this.slowTimer = window.setTimeout(() => {
      this.slow = true;
      this.recompute();
    }, SLOW_MS);
    this.cue("thinking");
    this.recompute();
  }

  speaking() {
    if (this.phase === "speaking") return;
    clearTimeout(this.slowTimer);
    this.phase = "speaking";
    this.recompute();
  }

  /** Terminó la respuesta. La reacción depende de cómo terminó y de lo que dijo el usuario. */
  finish(status: string, content: string, tone?: string) {
    clearTimeout(this.slowTimer);
    this.phase = "idle";
    if (/```/.test(content)) this.topicCode = true;
    this.armRest();
    if (this.userMood === "thanks") {
      this.cue("love");
      return this.play([{ expression: "love", ms: 2600 }]);
    }
    if (this.userMood === "compliment") {
      this.cue("shy");
      return this.play([{ expression: "shy", ms: 2400 }]);
    }
    if (status === "answer" || status === "about") {
      this.cue("happy");
      return this.play([
        { expression: "happy", ms: 1400 },
        { expression: this.topicCode ? "cool" : "chill", ms: 2400 },
      ]);
    }
    if (status === "social") {
      // Charla: se ríe con un chiste; si no, una sonrisa cómplice.
      this.cue(tone === "joke" ? "celebrate" : "happy");
      return this.play([{ expression: tone === "joke" ? "happy" : "chill", ms: tone === "joke" ? 2000 : 1600 }]);
    }
    if (status === "greeting" || status === "farewell") {
      this.cue("celebrate");
      return this.play([{ expression: "celebrate", ms: 1800 }]);
    }
    if (status === "ambiguous") {
      this.cue("confused");
      return this.play([{ expression: "confused", ms: 2400 }]);
    }
    this.cue("surprised"); // fuera de dominio o sin evidencia: un aviso, no un error
    this.play([{ expression: "surprised", ms: 2200 }]);
  }

  /** Falló la consulta. Red o servidor: llora hasta reintentar; lo inesperado le impacta; lo demás pasa solo. */
  fail(kind: FailKind) {
    clearTimeout(this.slowTimer);
    this.clearQueue();
    this.cue(ERROR_CUE[kind]);
    if (kind === "validation" || kind === "timeout" || kind === "rate") {
      this.phase = "idle";
      this.play([{ expression: ERROR_EXPRESSION[kind], ms: 2600 }]);
      return;
    }
    this.phase = "error";
    this.errorExpression = ERROR_EXPRESSION[kind];
    this.recompute();
  }

  /** Respuesta detenida o conversación cambiada: vuelve a la calma. */
  settle() {
    clearTimeout(this.slowTimer);
    this.clearQueue();
    this.phase = "idle";
    this.armRest();
    this.recompute();
  }

  // ---------- Interfaz ----------
  /** Una acción salió bien (copiar, valorar): guiño con el pulgar arriba. */
  cheer() {
    if (this.phase === "thinking" || this.phase === "speaking") return;
    if (this.phase === "error") this.phase = "idle";
    this.cue("thumbs");
    this.play([{ expression: "thumbs_up", ms: 1400 }]);
  }
  /** Intentó enviar sin escribir nada. */
  emptySubmit() {
    if (this.phase !== "idle") return;
    this.cue("annoyed");
    this.play([{ expression: "annoyed", ms: 1500 }]);
  }
  /** La barra lateral se plegó: el cuy se asoma. */
  minimize() {
    if (this.phase !== "idle") return;
    this.play([{ expression: "peeking", ms: 1200 }]);
  }
  /** Reacción breve del cuy a un sticker o a una reacción (la elige el sistema de stickers). */
  react(expression: Expression, cue: Cue, ms = 1500) {
    if (this.phase === "thinking" || this.phase === "speaking") return;
    if (this.phase === "error") this.phase = "idle";
    this.wake();
    this.cue(cue);
    this.play([{ expression, ms }]);
  }
  /** Sonido suelto sin cambiar de expresión (estampar un sticker, fijar una reacción). */
  sound(cue: Cue) {
    this.cue(cue);
  }
  /** El compositor tiene el foco o texto escrito. */
  composer(active: boolean) {
    if (active) this.wake();
    if (this.listening === active) return;
    this.listening = active;
    this.recompute();
  }
  key() {
    this.wake();
    this.keyListeners.forEach((fn) => fn());
  }
  /** Tocar al cuy. Tres toques seguidos: gafas de sol. Muchos: se enfada. */
  poke() {
    const now = performance.now();
    this.taps = [...this.taps.filter((t) => now - t < 2200), now];
    this.wake();
    this.cue("poke");
    if (this.phase === "thinking" || this.phase === "speaking") return;
    if (this.taps.length >= 6) {
      this.cue("annoyed");
      this.play([{ expression: "annoyed", ms: 2000 }]);
    } else if (this.taps.length === 3) {
      this.cue("cool");
      this.play([{ expression: "cool", ms: 2400 }]);
    } else if (this.taps.length < 3) {
      const pick: Expression[] = ["happy", "thumbs_up", "shy", "love"];
      this.play([{ expression: pick[Math.floor(Math.random() * pick.length)]!, ms: 1200 }]);
    }
  }

  // ---------- Ritmo del habla ----------
  get energy() {
    return this.energyValue;
  }
  /** Cada trozo de texto que aparece en pantalla: sube la energía y, a ritmo de sílabas, emite una. */
  pulse(chars: number) {
    this.energyValue = Math.min(1, this.energyValue + chars / 22);
    const now = performance.now();
    if (this.phase === "speaking" && now - this.lastSyllable > this.syllableGap) {
      this.lastSyllable = now;
      this.syllableGap = 95 + Math.random() * 70;
      this.syllableListeners.forEach((fn) => fn());
      // La boca se abre en cada sílaba y se cierra sola; de vez en cuando, un gesto de entusiasmo.
      this.mouth(Math.random() < 0.06 ? "cheer" : "open");
      clearTimeout(this.mouthTimer);
      this.mouthTimer = window.setTimeout(() => this.mouth("closed"), 85 + Math.random() * 40);
    }
    if (!this.frame) {
      this.last = now;
      this.frame = requestAnimationFrame(this.tick);
    }
  }
  private tick = (now: number) => {
    const dt = Math.min(64, now - this.last);
    this.last = now;
    this.energyValue *= Math.pow(0.5, dt / ENERGY_HALF_LIFE);
    if (this.energyValue < 0.004) this.energyValue = 0;
    this.energyListeners.forEach((fn) => fn(this.energyValue));
    this.frame = this.energyValue > 0 ? requestAnimationFrame(this.tick) : 0;
  };
}

export const activity = new Activity();
