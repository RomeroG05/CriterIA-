// Stickers enviados y reacciones fijadas, por conversación. El backend no cambia: con cuenta se guardan en este
// navegador (localStorage, por id de conversación); como invitado viven solo en la sesión, como la conversación.
// Store externo: los componentes se suscriben con useSyncExternalStore y el streaming no los re-renderiza.
import { useSyncExternalStore } from "react";
import type { StickerId } from "../lib/stickers";

export interface StickerEntry {
  id: string;
  from: "user" | "bot";
  sticker: StickerId;
  /** Clave del mensaje tras el que aparece (null: al principio de la conversación). */
  after: string | null;
  comment?: string;
  at: number;
  /** Llegó en esta sesión: entra con animación. No se guarda. */
  fresh?: boolean;
}

export interface Reaction {
  target: string;
  sticker: StickerId;
  from: "user" | "bot";
  at: number;
  fresh?: boolean;
}

export interface StickerData {
  entries: StickerEntry[];
  reactions: Reaction[];
}

const PREFIX = "criteria:stickers:v1:";
const MAX_ENTRIES = 150;
const MAX_REACTIONS = 300;
const EMPTY: StickerData = { entries: [], reactions: [] };

let counter = 0;
const uid = () => `s${Date.now().toString(36)}${(counter++).toString(36)}`;

class StickerStore {
  private scope: string | null = null;
  private persist = false;
  private data: StickerData = EMPTY;
  private listeners = new Set<() => void>();
  /** Turno en que el bot fijó su última reacción (para no reaccionar a todo). */
  botTurn = -10;
  /** Cambia con cada conversación abierta: una respuesta retrasada del bot no cae en otra conversación. */
  token = 0;

  subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => void this.listeners.delete(listener);
  };
  getSnapshot = () => this.data;

  private commit(next: StickerData) {
    this.data = next;
    if (this.persist && this.scope) {
      const clean = {
        entries: next.entries.slice(-MAX_ENTRIES).map(({ fresh: _f, ...entry }) => entry),
        reactions: next.reactions.slice(-MAX_REACTIONS).map(({ fresh: _f, ...reaction }) => reaction),
      };
      try {
        if (clean.entries.length || clean.reactions.length) localStorage.setItem(PREFIX + this.scope, JSON.stringify(clean));
        else localStorage.removeItem(PREFIX + this.scope);
      } catch {
        /* almacenamiento lleno o bloqueado: siguen en memoria */
      }
    }
    this.listeners.forEach((fn) => fn());
  }

  /** Abre la conversación `id` (o una nueva si es null). */
  load(id: string | null, persist: boolean) {
    this.scope = id;
    this.persist = persist && !!id;
    this.botTurn = -10;
    this.token++;
    let data = EMPTY;
    if (this.persist) {
      try {
        const raw = localStorage.getItem(PREFIX + id);
        if (raw) data = JSON.parse(raw) as StickerData;
      } catch {
        data = EMPTY;
      }
    }
    this.data = { entries: data.entries ?? [], reactions: data.reactions ?? [] };
    this.listeners.forEach((fn) => fn());
  }

  /** La conversación nueva acaba de crearse en el servidor: lo enviado hasta ahora pasa a ser suyo. */
  adopt(id: string, persist: boolean) {
    this.scope = id;
    this.persist = persist;
    this.commit(this.data);
  }

  /** La conversación ya no existe en el servidor: sigue en memoria pero deja de guardarse. */
  detach() {
    this.scope = null;
    this.persist = false;
  }

  /** Se eliminó una conversación: se borran sus stickers. */
  forget(id: string) {
    try {
      localStorage.removeItem(PREFIX + id);
    } catch {
      /* nada que borrar */
    }
    if (id === this.scope) this.load(null, false);
  }

  add(entry: Omit<StickerEntry, "id" | "at" | "fresh">) {
    const full: StickerEntry = { ...entry, id: uid(), at: Date.now(), fresh: true };
    this.commit({ ...this.data, entries: [...this.data.entries, full] });
    return full;
  }

  /** El bot fija una reacción (si ya estaba, no la quita). */
  pin(target: string, sticker: StickerId) {
    if (this.data.reactions.some((r) => r.target === target && r.sticker === sticker && r.from === "bot")) return;
    this.commit({ ...this.data, reactions: [...this.data.reactions, { target, sticker, from: "bot", at: Date.now(), fresh: true }] });
  }

  /** Pone o quita la reacción `sticker` de `from` sobre un mensaje. Devuelve si quedó puesta. */
  toggle(target: string, sticker: StickerId, from: "user" | "bot") {
    const same = (r: Reaction) => r.target === target && r.sticker === sticker && r.from === from;
    const exists = this.data.reactions.some(same);
    const reactions = exists
      ? this.data.reactions.filter((r) => !same(r))
      : [...this.data.reactions, { target, sticker, from, at: Date.now(), fresh: true }];
    this.commit({ ...this.data, reactions });
    return !exists;
  }
}

export const stickerStore = new StickerStore();

export const useStickerData = () => useSyncExternalStore(stickerStore.subscribe, stickerStore.getSnapshot, () => EMPTY);
