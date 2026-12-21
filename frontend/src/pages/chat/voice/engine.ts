// Motor del modo voz (solo usuarios registrados), portado sin cambios de comportamiento del JavaScript anterior:
// escucha → Whisper transcribe (/api/voz/) → consulta breve (/api/chat/ con voice:true) → Piper lee cada frase al
// completarse (/api/voz/hablar/) → escucha otra vez. Todo queda escrito en la conversación, con sus fuentes.
import { api } from "../../../lib/endpoints";
import { csrf, postForm, timeoutSignal } from "../../../lib/http";
import type { Lang, StreamEvent } from "../../../lib/types";
import type { Outcome, SendOptions } from "../../../state/chat";

/** Whisper o Piper colgados (red móvil, servidor saturado): pasado esto se sigue sin ellos en vez de quedar atascado. */
const TRANSCRIBE_TIMEOUT_MS = 60_000;
const SPEAK_TIMEOUT_MS = 30_000;

export type VoicePhase = "idle" | "listening" | "transcribing" | "thinking" | "speaking" | "paused";

export interface VoiceUI {
  phase: (phase: VoicePhase, status?: string) => void;
  /** Lo que entendió (texto sin comillas); vacío para borrar. */
  heard: (text: string) => void;
  /** La frase que está diciendo y cuánto dura su audio (s), para revelar los subtítulos a su ritmo. */
  said: (text: string, duration?: number) => void;
  hint: (text: string) => void;
  paused: (paused: boolean) => void;
  /** Cada fotograma: nivel suavizado de lo que suena ahora, y los niveles crudos de micrófono y voz. */
  level: (value: number, mic: number, out: number) => void;
  /** Llegó la respuesta final de un turno (para la emoción con que la cerrará). */
  answered: (status: string, content: string, citations: number, tone?: string) => void;
  /** Terminó de decir la respuesta del turno. */
  turnDone: () => void;
  closed: () => void;
}

export interface VoiceChat {
  send: (text: string, options: SendOptions) => Promise<Outcome>;
  stop: () => void;
  isBusy: () => boolean;
  language: () => Lang;
}

interface QueueItem {
  clean: string;
  audio: Promise<AudioBuffer>;
  gen: number;
}

// Lo que se lee en voz alta: sin números de cita ni símbolos de Markdown.
export const speakable = (text: string) =>
  text
    .replace(/\[\d{1,2}\]/g, "")
    .replace(/^\s*(?:[-*•]|\d+[.)])\s+/gm, "")
    .replace(/[#*_`>|]+/g, "")
    .replace(/\s+/g, " ")
    .replace(/\s+([.,;:!?…])/g, "$1")
    .trim();

export class VoiceEngine {
  on = false;
  private paused = false;
  private phase: VoicePhase = "idle";
  private turn = 0;
  private gen = 0;
  private turns = 0;
  private stream: MediaStream | null = null;
  private ctx: AudioContext | null = null;
  private micAnalyser: AnalyserNode | null = null;
  private outAnalyser: AnalyserNode | null = null;
  private micData = new Float32Array(1024);
  private outData = new Float32Array(1024);
  private raf = 0;
  private last = 0;
  private level = 0;
  private recorder: (MediaRecorder & { discard?: boolean }) | null = null;
  private recStart = 0;
  private heardVoice = false;
  private speechMs = 0;
  private silenceMs = 0;
  private bargeMs = 0;
  private echo = 0;
  private floor = 0.008;
  private raw = "";
  private consumed = 0;
  private language: Lang = "es";
  private queue: QueueItem[] = [];
  private playing = false;
  private source: AudioBufferSourceNode | null = null;
  private answerDone = false;
  private endAfter = false;

  constructor(
    private ui: VoiceUI,
    private chat: VoiceChat,
    private T: Record<string, string>,
  ) {}

  private status(phase: VoicePhase) {
    const map: Partial<Record<VoicePhase, string>> = {
      listening: this.T.voiceListening,
      transcribing: this.T.transcribing,
      thinking: this.T.analyzing,
      speaking: this.T.voiceSpeaking,
      paused: this.T.voicePaused,
    };
    return map[phase] ?? "";
  }

  private setPhase(phase: VoicePhase, status?: string) {
    this.phase = phase;
    this.ui.phase(phase, status ?? this.status(phase));
    this.ui.hint(phase === "speaking" ? this.T.voiceInterrupt ?? "" : phase === "listening" && !this.turns ? this.T.voiceHint ?? "" : "");
  }

  /** Se llama dentro del clic: el navegador solo deja crear y reanudar el audio con un gesto del usuario. */
  async open(): Promise<boolean> {
    if (this.on) return true;
    const Context = window.AudioContext ?? (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    const ctx = new Context();
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    } catch {
      void ctx.close();
      return false;
    }
    if (ctx.state === "suspended") await ctx.resume().catch(() => {});
    const micAnalyser = ctx.createAnalyser();
    const outAnalyser = ctx.createAnalyser();
    const mute = ctx.createGain();
    micAnalyser.fftSize = outAnalyser.fftSize = 1024;
    mute.gain.value = 0; // el micrófono se analiza pero no se oye
    ctx.createMediaStreamSource(stream).connect(micAnalyser);
    micAnalyser.connect(mute).connect(ctx.destination);
    outAnalyser.connect(ctx.destination);
    Object.assign(this, {
      on: true, paused: false, turns: 0, stream, ctx, micAnalyser, outAnalyser, level: 0, last: 0, floor: 0.008,
      queue: [], playing: false, source: null,
    });
    this.ui.paused(false);
    this.ui.heard("");
    this.ui.said("");
    this.startListening();
    this.raf = requestAnimationFrame(this.loop);
    return true;
  }

  close() {
    if (!this.on) return;
    this.on = false;
    this.turn++;
    this.stopSpeech();
    this.stopRecorder(true);
    cancelAnimationFrame(this.raf);
    this.stream?.getTracks().forEach((track) => track.stop());
    void this.ctx?.close().catch(() => {});
    this.phase = "idle";
    this.ui.closed();
  }

  /** Tocar al cuy: interrumpe si habla o piensa; reanuda si está en pausa; da por terminada la frase si escucha. */
  orb() {
    if (this.phase === "speaking" || this.phase === "thinking") this.interrupt();
    else if (this.phase === "paused") this.togglePause();
    else if (this.phase === "listening" && this.heardVoice) this.endUtterance();
  }

  togglePause() {
    this.paused = !this.paused;
    this.ui.paused(this.paused);
    this.stream?.getAudioTracks().forEach((track) => (track.enabled = !this.paused));
    if (this.paused && this.phase === "listening") {
      this.stopRecorder(true);
      this.setPhase("paused");
    } else if (!this.paused && this.phase === "paused") this.startListening();
  }

  // ---------- Lectura en voz alta ----------

  // Frases completas recibidas hasta ahora (un punto seguido de espacio cierra una frase; «25.326» no).
  // Las muy cortas se juntan con la siguiente para que la entonación suene natural.
  private takeSentences(flush: boolean) {
    const rest = this.raw.slice(this.consumed);
    const pieces: string[] = [];
    const boundary = /[.!?…]+(?=\s)|\n+/g;
    let start = 0;
    let match: RegExpExecArray | null;
    while ((match = boundary.exec(rest))) {
      const end = match.index + match[0].length;
      if (speakable(rest.slice(start, end)).length >= 18 || match[0][0] === "\n") {
        pieces.push(rest.slice(start, end));
        start = end;
      }
    }
    if (flush) {
      pieces.push(rest.slice(start));
      start = rest.length;
    }
    this.consumed += start;
    return pieces;
  }

  private enqueue = (text: string) => {
    const clean = speakable(text);
    if (!/[\p{L}\p{N}]/u.test(clean) || !this.ctx) return;
    const ctx = this.ctx;
    const audio = fetch(api.speak, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf() },
      body: JSON.stringify({ text: clean, language: this.language }),
      signal: timeoutSignal(SPEAK_TIMEOUT_MS),
    })
      .then((res) => {
        if (!res.ok) throw res;
        return res.arrayBuffer();
      })
      .then((data) => ctx.decodeAudioData(data));
    audio.catch(() => {}); // el error se atiende al reproducir
    this.queue.push({ clean, audio, gen: this.gen });
    if (!this.playing) void this.playNext();
  };

  private async playNext(): Promise<void> {
    const item = this.queue.shift();
    if (!item) {
      this.playing = false;
      if (this.answerDone) this.answerSpoken();
      return;
    }
    this.playing = true;
    let buffer: AudioBuffer;
    try {
      buffer = await item.audio;
    } catch (error) {
      if (item.gen !== this.gen) return;
      if ((error as Response)?.status === 503) this.ui.hint(this.T.voiceMissing ?? "");
      return this.playNext();
    }
    // Android suspende el audio (pantalla apagada, otra app que suena): se reanuda antes de hablar.
    if (this.ctx?.state === "suspended") await this.ctx.resume().catch(() => {});
    if (item.gen !== this.gen || !this.on || !this.ctx || !this.outAnalyser) return;
    if (this.phase !== "speaking") this.setPhase("speaking");
    this.ui.said(item.clean, buffer.duration);
    const source = this.ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(this.outAnalyser);
    let guard = 0;
    const ended = () => {
      clearTimeout(guard);
      if (this.source === source) {
        this.source = null;
        void this.playNext();
      }
    };
    source.onended = ended;
    // Con el audio suspendido `ended` no llega nunca y el turno quedaría «hablando»: un margen sobre la duración real.
    guard = window.setTimeout(ended, buffer.duration * 1000 + 1500);
    this.source = source;
    source.start();
  }

  // Corta la voz en curso y descarta las frases pendientes.
  private stopSpeech() {
    this.gen++;
    this.queue = [];
    this.playing = false;
    const source = this.source;
    this.source = null;
    try {
      source?.stop();
    } catch {
      /* ya había terminado */
    }
  }

  private answerSpoken() {
    if (!this.on) return;
    this.ui.turnDone();
    if (this.endAfter) return this.close(); // «adiós»: se despide y cierra
    if (this.paused) this.setPhase("paused");
    else this.startListening();
  }

  private speakAll(content: string) {
    this.stopSpeech();
    this.raw = content;
    this.consumed = 0;
    this.takeSentences(true).forEach(this.enqueue);
  }

  // ---------- Escucha ----------

  private startRecorder() {
    this.stopRecorder(true);
    if (!this.stream) return;
    const recorder: MediaRecorder & { discard?: boolean } = new MediaRecorder(this.stream);
    const chunks: Blob[] = [];
    recorder.ondataavailable = (e) => {
      if (e.data.size) chunks.push(e.data);
    };
    recorder.onstop = () => {
      if (!recorder.discard) void this.transcribe(new Blob(chunks, { type: recorder.mimeType || "audio/webm" }));
    };
    recorder.start();
    Object.assign(this, { recorder, recStart: performance.now(), heardVoice: false, speechMs: 0, silenceMs: 0 });
  }

  private stopRecorder(discard: boolean) {
    const recorder = this.recorder;
    this.recorder = null;
    if (recorder && recorder.state !== "inactive") {
      recorder.discard = discard;
      recorder.stop();
    }
  }

  private startListening() {
    if (!this.on) return;
    this.bargeMs = 0;
    this.echo = 0;
    this.setPhase("listening");
    this.startRecorder();
  }

  // Detección de voz por volumen: aprende el ruido de fondo y da la frase por terminada tras 0,9 s de silencio.
  private listenStep(level: number, dt: number, now: number) {
    if (!this.heardVoice && level < this.floor * 3) this.floor = this.floor * 0.98 + level * 0.02;
    const threshold = Math.max(0.012, this.floor * 3);
    if (level > threshold) {
      this.speechMs += dt;
      this.silenceMs = 0;
      if (this.speechMs > 200) this.heardVoice = true;
    } else if (this.heardVoice) this.silenceMs += dt;
    else this.speechMs = Math.max(0, this.speechMs - dt);
    const length = now - this.recStart;
    if (this.heardVoice && (this.silenceMs > 900 || length > 30000)) this.endUtterance();
    else if (!this.heardVoice && length > 15000) this.startRecorder(); // sin voz: se reinicia para no acumular silencio
  }

  // Fin de la frase: la grabadora se para y su `onstop` la manda a transcribir. Sin grabadora viva (no pudo crearse o
  // el sistema la paró) no llegaría ningún `onstop` y la pantalla quedaría en «Transcribiendo…»: se vuelve a escuchar.
  private endUtterance() {
    if (!this.recorder || this.recorder.state === "inactive") return this.startListening();
    this.setPhase("transcribing");
    this.stopRecorder(false);
  }

  // Mientras CriterIA habla, una voz clara y sostenida la interrumpe (el navegador cancela el eco de los altavoces).
  private bargeStep(level: number, dt: number) {
    if (this.bargeMs === 0) this.echo = this.echo * 0.97 + level * 0.03; // eco residual que se cuela de los altavoces
    const threshold = Math.max(0.05, this.floor * 6, this.echo * 2.5);
    this.bargeMs = level > threshold ? this.bargeMs + dt : Math.max(0, this.bargeMs - dt * 2);
    if (this.bargeMs > 380) this.interrupt();
  }

  private rms(analyser: AnalyserNode, data: Float32Array<ArrayBuffer>) {
    analyser.getFloatTimeDomainData(data);
    let sum = 0;
    for (const value of data) sum += value * value;
    return Math.sqrt(sum / data.length);
  }

  private loop = (now: number) => {
    if (!this.on || !this.micAnalyser || !this.outAnalyser) return;
    const dt = Math.min(100, now - (this.last || now));
    this.last = now;
    const mic = this.rms(this.micAnalyser, this.micData);
    const out = this.rms(this.outAnalyser, this.outData);
    if (this.phase === "listening") this.listenStep(mic, dt, now);
    else if (this.phase === "speaking" && !this.paused) this.bargeStep(mic, dt);
    const target = this.phase === "speaking" ? out * 4 : this.phase === "listening" ? mic * 6 : 0;
    this.level += (Math.min(1, target) - this.level) * 0.35;
    this.ui.level(this.level, mic, out);
    this.raf = requestAnimationFrame(this.loop);
  };

  // ---------- Turnos ----------

  private async transcribe(blob: Blob) {
    if (!this.on) return;
    const turn = ++this.turn;
    this.setPhase("transcribing");
    const form = new FormData();
    form.append("audio", blob, blob.type.includes("ogg") ? "voz.ogg" : "voz.webm");
    let data: { text?: string; error?: string };
    try {
      data = (await (await postForm(api.transcribe, form, TRANSCRIBE_TIMEOUT_MS)).json()) as typeof data;
    } catch {
      data = { error: "transcribe" };
    }
    if (turn !== this.turn || !this.on) return;
    if (!data.text) {
      // Ruido, tos o una grabación muy corta: se sigue escuchando sin molestar.
      if (!["no_speech", "too_short", "silent"].includes(data.error ?? "")) this.ui.said(this.T.voiceRetry ?? "");
      return this.paused ? this.setPhase("paused") : this.startListening();
    }
    void this.ask(data.text, turn);
  }

  private async ask(text: string, turn: number) {
    this.ui.heard(text);
    this.ui.said("");
    Object.assign(this, { raw: "", consumed: 0, answerDone: false, endAfter: false, language: this.chat.language() });
    this.turns++;
    this.setPhase("thinking");
    for (let waited = 0; this.chat.isBusy() && waited < 3000; waited += 50) await new Promise((r) => setTimeout(r, 50));
    if (turn !== this.turn || !this.on) return;
    const outcome = await this.chat.send(text, { voice: true, onEvent: (event) => this.onEvent(event, turn) });
    if (turn !== this.turn || !this.on || this.answerDone) return;
    this.answerDone = true; // la consulta falló antes de responder
    if (outcome !== "aborted") this.enqueue(this.T.voiceFailed ?? "");
    if (!this.playing && !this.queue.length) this.answerSpoken();
  }

  private onEvent(event: StreamEvent, turn: number) {
    if (turn !== this.turn || !this.on) return;
    const stages: Record<string, string | undefined> = {
      analyzing: this.T.analyzing,
      searching: this.T.searching,
      writing: this.T.writing,
      translating: this.T.translating,
    };
    switch (event.type) {
      case "language":
        this.language = event.language;
        break;
      case "status":
        if (this.phase === "thinking") this.setPhase("thinking", stages[event.stage]);
        break;
      case "token":
        this.raw += event.text;
        this.takeSentences(false).forEach(this.enqueue);
        break;
      case "final":
        this.answerDone = true;
        this.ui.answered(event.status, event.content, event.citations.length, event.tone);
        this.endAfter = event.status === "farewell";
        this.language = event.language || this.language;
        // Si la respuesta final no es la que se fue leyendo (otro idioma o sin evidencia), se lee la final.
        if (event.status === "answer" && speakable(this.raw) === speakable(event.content)) this.takeSentences(true).forEach(this.enqueue);
        else this.speakAll(event.content);
        if (!this.playing && !this.queue.length) this.answerSpoken();
        break;
      case "error":
        this.answerDone = true;
        this.ui.answered("error", event.content, 0);
        this.speakAll(event.content);
        if (!this.playing && !this.queue.length) this.answerSpoken();
        break;
    }
  }

  // Interrumpir: calla, detiene la respuesta si aún se escribe y vuelve a escuchar.
  private interrupt() {
    this.turn++;
    this.stopSpeech();
    if (this.chat.isBusy()) this.chat.stop();
    if (this.paused) this.setPhase("paused");
    else this.startListening();
  }
}
