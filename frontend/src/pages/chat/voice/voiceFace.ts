// La cara del cuy en el modo voz: elige cuál de las 16 fotos (static/img/cuy/voz) se ve en cada momento.
// Recibe la fase del motor, el modo de consulta, lo que entendió y los niveles de audio de cada fotograma.
// Vive fuera de React: el retrato se suscribe y cambia la foto directo en el DOM, sin renders a 60 fps.
//
//   abrir: smile ─▶ attentive · escuchando: attentive (wow ante un golpe de voz, gasp ante una exclamación)
//   transcribiendo: curious · pensando: ponder (Conceptos) · curious (Casos) · ambas alternando (Dilemas)
//   respondiendo: la boca sigue la voz real de CriterIA (attentive · murmur/smile · talk/chatter · excited/chatter)
//   fin de turno: la emoción de la respuesta · 40 s en silencio: se duerme (serene ↔ yawn), despierta con wow
import { cuyVoice } from "../../../lib/cuyVoice";
import { COMPLIMENT, EXCLAIM, THANKS } from "../../../lib/sentiment";
import type { Mode } from "../../../lib/types";
import type { VoicePhase } from "./engine";

export type Photo =
  | "attentive" | "serene" | "yawn" | "gasp" | "shock" | "chatter" | "wow" | "curious"
  | "smile" | "laugh" | "giggle" | "content" | "excited" | "talk" | "murmur" | "ponder";

export const PHOTOS: Photo[] = [
  "attentive", "serene", "yawn", "gasp", "shock", "chatter", "wow", "curious",
  "smile", "laugh", "giggle", "content", "excited", "talk", "murmur", "ponder",
];

/** «expression»: cambia el gesto (cruce de 140 ms y rebote); «mouth»: solo se mueve la boca al hablar (cruce corto). */
export type Change = "expression" | "mouth";
type Listener = (photo: Photo, change: Change) => void;

const SLEEP_MS = 40000;
const ALTERNATE_MS = 1800;
const MOUTH_HOLD_MS = 95; // una foto de boca dura al menos esto: el ritmo del habla, sin parpadeo
// Apertura de la boca según el nivel de la voz de CriterIA (envolvente), con fotos que se alternan en cada nivel.
const TIERS: { at: number; photos: Photo[] }[] = [
  { at: 0, photos: ["attentive"] },
  { at: 0.028, photos: ["murmur", "smile"] },
  { at: 0.065, photos: ["talk", "chatter"] },
  { at: 0.12, photos: ["excited", "chatter"] },
];
const HYSTERESIS = 0.82; // para bajar de nivel, la voz tiene que caer por debajo del 82 % del umbral
const POKE: Photo[] = ["laugh", "giggle", "excited", "content"];

const pick = <T,>(items: T[], avoid?: T) => {
  const options = items.length > 1 ? items.filter((item) => item !== avoid) : items;
  return options[Math.floor(Math.random() * options.length)]!;
};

export class VoiceFace {
  private phase: VoicePhase = "idle";
  private mode: Mode = "A";
  private current: Photo = "attentive";
  private flashing: Photo | null = null;
  private flashTimer = 0;
  private sleepTimer = 0;
  private snoreTimer = 0;
  private alternateTimer = 0;
  private alternateOn = false;
  private asleep = false;
  private pending: { photo: Photo; ms: number } | null = null;
  private heardText = "";
  private listeners = new Set<Listener>();
  // Habla
  private envelope = 0;
  private tier = 0;
  private mouthUntil = 0;
  private lastGiggle = 0;
  // Escucha
  private speechLevel = 0;
  private speechFrames = 0;
  private lastEmphasis = 0;
  private lastActive = 0;

  subscribe(listener: Listener) {
    this.listeners.add(listener);
    return () => void this.listeners.delete(listener);
  }
  get photo() {
    return this.current;
  }
  get sleeping() {
    return this.asleep;
  }

  private show(photo: Photo, change: Change) {
    if (photo === this.current) return;
    this.current = photo;
    this.listeners.forEach((fn) => fn(photo, change));
  }
  /** La foto de base para la fase, salvo que haya un gesto pasajero en curso. */
  private settle() {
    if (this.flashing) return this.show(this.flashing, "expression");
    if (this.asleep) return; // el ronquido maneja sus fotos
    this.show(this.base(), "expression");
  }
  private base(): Photo {
    if (this.phase === "transcribing") return "curious";
    if (this.phase === "thinking") {
      if (this.mode === "B") return "curious";
      if (this.mode === "C") return this.alternateOn ? "curious" : "ponder";
      return "ponder";
    }
    if (this.phase === "speaking") return TIERS[this.tier]!.photos[0]!;
    return "attentive";
  }
  private flash(photo: Photo, ms: number) {
    clearTimeout(this.flashTimer);
    this.flashing = photo;
    this.flashTimer = window.setTimeout(() => {
      this.flashing = null;
      this.settle();
    }, ms);
    this.show(photo, "expression");
  }

  // ---------- Ciclo de vida ----------
  /** Al abrir: saluda con una sonrisa y queda atento. */
  open(mode: Mode) {
    this.mode = mode;
    this.asleep = false;
    this.pending = null;
    this.flash("smile", 900);
    this.armSleep();
  }
  close() {
    clearTimeout(this.flashTimer);
    clearTimeout(this.sleepTimer);
    clearTimeout(this.snoreTimer);
    clearInterval(this.alternateTimer);
    this.alternateTimer = 0;
    this.flashing = null;
    this.asleep = false;
  }
  setMode(mode: Mode) {
    if (mode === this.mode) return;
    this.mode = mode;
    if (this.phase === "thinking") this.settle();
  }

  setPhase(phase: VoicePhase) {
    if (phase === this.phase) return;
    const previous = this.phase;
    this.phase = phase;
    const thinking = phase === "thinking";
    if (thinking && !this.alternateTimer) {
      this.alternateTimer = window.setInterval(() => {
        this.alternateOn = !this.alternateOn;
        if (this.mode === "C" && !this.flashing) this.settle();
      }, ALTERNATE_MS);
    } else if (!thinking) {
      clearInterval(this.alternateTimer);
      this.alternateTimer = 0;
      this.alternateOn = false;
    }
    if (thinking && previous !== "thinking") cuyVoice.cue("thinking");
    if (phase === "speaking") {
      this.envelope = 0;
      this.tier = 0;
    }
    if (phase === "listening") this.armSleep();
    else this.wakeQuietly();
    this.settle();
  }

  /** Lo que entendió: una exclamación le sorprende un instante. */
  heard(text: string) {
    this.heardText = text;
    if (text && EXCLAIM.test(text)) this.flash("gasp", 700);
  }

  /** Llegó la respuesta final: elige con qué emoción cerrará el turno. */
  answered(status: string, citations: number, tone?: string) {
    const said = this.heardText;
    let photo: Photo;
    if (status === "error") photo = "gasp";
    else if (THANKS.test(said)) photo = "content";
    else if (COMPLIMENT.test(said)) photo = "giggle";
    else if (status === "social") photo = tone === "joke" ? "laugh" : "smile";
    else if (status === "answer") photo = citations >= 4 ? "excited" : "smile";
    else if (status === "farewell") photo = "content";
    else if (status === "greeting" || status === "about") photo = "smile";
    else if (status === "ambiguous") photo = "curious";
    else photo = "gasp"; // sin evidencia o fuera de dominio
    this.pending = { photo, ms: photo === "gasp" ? 2200 : 1700 };
  }

  /** Terminó de hablar: muestra la emoción mientras vuelve a escuchar. */
  turnDone() {
    if (this.pending) this.flash(this.pending.photo, this.pending.ms);
    this.pending = null;
  }

  /** Lo tocaron. Hablando o pensando, el motor lo interrumpe (se sobresalta); si no, reacciona con simpatía. */
  poke(phaseBefore: VoicePhase) {
    cuyVoice.cue("poke");
    if (phaseBefore === "speaking" || phaseBefore === "thinking") return this.flash("gasp", 650);
    if (this.asleep) return this.wake();
    this.flash(pick(POKE, this.current), 900);
  }

  // ---------- Audio de cada fotograma ----------
  level(mic: number, out: number) {
    const now = performance.now();
    if (this.phase === "listening") {
      if (this.asleep && mic > 0.05) this.wake();
      // Tono enfático: muy por encima del nivel habitual de *tu voz* (no del silencio), y como mucho cada 8 s.
      if (mic > 0.02) {
        if (this.speechFrames > 45 && mic > Math.max(0.22, this.speechLevel * 2.6) && now - this.lastEmphasis > 8000 && !this.flashing) {
          this.lastEmphasis = now;
          this.flash("wow", 650);
        }
        this.speechLevel = this.speechFrames ? this.speechLevel * 0.98 + mic * 0.02 : mic;
        this.speechFrames++;
      }
      if (mic > 0.03) this.lastActive = now;
    } else if (this.phase === "speaking" && !this.flashing) {
      this.mouth(out, now);
    }
  }

  /** La boca sigue la envolvente de la voz: sube al instante, baja más despacio, y cada nivel alterna sus fotos. */
  private mouth(out: number, now: number) {
    this.envelope = out > this.envelope ? out : this.envelope * 0.86 + out * 0.14;
    let tier = this.tier;
    while (tier < TIERS.length - 1 && this.envelope >= TIERS[tier + 1]!.at) tier++;
    while (tier > 0 && this.envelope < TIERS[tier]!.at * HYSTERESIS) tier--;
    if (now < this.mouthUntil) return;
    if (tier !== this.tier || (tier > 0 && Math.random() < 0.08)) {
      this.tier = tier;
      let photo = pick(TIERS[tier]!.photos, this.current);
      // De vez en cuando, en una sílaba fuerte, una risita de entusiasmo (nunca a ritmo fijo).
      if (tier === TIERS.length - 1 && now - this.lastGiggle > 4200 && Math.random() < 0.1) {
        photo = "giggle";
        this.lastGiggle = now;
      }
      this.mouthUntil = now + MOUTH_HOLD_MS + Math.random() * 50;
      this.show(photo, "mouth");
    }
  }

  // ---------- Sueño ----------
  private armSleep() {
    clearTimeout(this.sleepTimer);
    this.lastActive = performance.now();
    this.sleepTimer = window.setTimeout(() => this.sleepCheck(), SLEEP_MS);
  }
  /** Se duerme a los 40 s sin voz; si hubo voz entre medias, vuelve a mirar cuando se cumplan. */
  private sleepCheck() {
    if (this.phase !== "listening") return;
    const idle = performance.now() - this.lastActive;
    if (idle < SLEEP_MS) {
      this.sleepTimer = window.setTimeout(() => this.sleepCheck(), SLEEP_MS - idle);
      return;
    }
    this.asleep = true;
    this.snore(false); // el retrato lee `sleeping` al recibir la foto
  }
  /** Dormido: respira con los ojos cerrados y, de vez en cuando, un bostezo. */
  private snore(yawning: boolean) {
    if (!this.asleep) return;
    this.show(yawning ? "yawn" : "serene", "expression");
    this.snoreTimer = window.setTimeout(() => this.snore(!yawning), yawning ? 1500 : 3400 + Math.random() * 1600);
  }
  private wakeQuietly() {
    clearTimeout(this.sleepTimer);
    clearTimeout(this.snoreTimer);
    this.asleep = false;
  }
  private wake() {
    this.wakeQuietly();
    this.flash("wow", 700); // despierta con un sobresalto tierno
    this.armSleep();
  }
}
