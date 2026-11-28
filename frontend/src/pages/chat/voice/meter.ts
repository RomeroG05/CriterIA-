// Niveles de audio de cada fotograma (micrófono y voz de CriterIA) para quien los dibuje: anillos, ecualizador.
// Fuera de React: los suscriptores escriben `transform` directo en sus nodos.
import type { VoicePhase } from "./engine";

export interface Levels {
  /** Nivel suavizado de lo que suena ahora (micrófono al escuchar, voz al responder). */
  level: number;
  mic: number;
  out: number;
  phase: VoicePhase;
  now: number;
}
type Listener = (levels: Levels) => void;

export class Meter {
  private listeners = new Set<Listener>();
  phase: VoicePhase = "idle";
  subscribe(listener: Listener) {
    this.listeners.add(listener);
    return () => void this.listeners.delete(listener);
  }
  push(level: number, mic: number, out: number) {
    const levels = { level, mic, out, phase: this.phase, now: performance.now() };
    this.listeners.forEach((fn) => fn(levels));
  }
}
