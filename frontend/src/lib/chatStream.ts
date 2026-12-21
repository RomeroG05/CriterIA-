// Transporte de /api/chat/, sin React: POST JSON con CSRF y respuesta NDJSON leída evento a evento. Quien lo usa
// (state/chat.tsx) decide qué hacer con cada evento; aquí solo se habla con el servidor y se vigila que no se calle.
import { api } from "./endpoints";
import { postJSON, readNDJSON } from "./http";
import type { Citation, Lang, Mode, StreamEvent } from "./types";

export interface GuestTurn {
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  status?: string;
  signature?: string;
}

export interface ChatRequest {
  message: string;
  mode: Mode;
  conversation_id: string | null;
  history: GuestTurn[];
  language: Lang;
  voice: boolean;
}

/** El servidor respondió con un código HTTP de error. `code` es el campo `error` de su JSON («» si no lo traía). */
export class ChatHttpError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
  ) {
    super(`HTTP ${status}${code ? `: ${code}` : ""}`);
    this.name = "ChatHttpError";
  }
}

/** El servidor dejó de enviar eventos durante más de `idleMs`: la consulta se cortó. */
export class StreamIdleError extends Error {
  constructor(readonly idleMs: number) {
    super(`Sin eventos durante ${idleMs} ms`);
    this.name = "StreamIdleError";
  }
}

export interface StreamOptions {
  /** Corte desde fuera (detener, navegar): se propaga como `AbortError`. */
  signal: AbortSignal;
  /** Vigilante de inactividad: se rearma con cada evento; al vencer, aborta y lanza `StreamIdleError`. */
  idleMs: number;
}

async function errorCode(response: Response): Promise<string> {
  try {
    return ((await response.json()) as { error?: string }).error ?? "";
  } catch {
    return ""; // el cuerpo no era JSON
  }
}

/**
 * Envía una consulta y devuelve sus eventos según llegan. Errores posibles: `ChatHttpError` (respuesta no 2xx),
 * `StreamIdleError` (vigilante), `AbortError` (señal externa), `SyntaxError` (línea NDJSON rota) o un fallo de red.
 */
export async function* chatEvents(request: ChatRequest, { signal, idleMs }: StreamOptions): AsyncGenerator<StreamEvent> {
  const controller = new AbortController();
  const forward = () => controller.abort();
  if (signal.aborted) controller.abort();
  else signal.addEventListener("abort", forward, { once: true });
  let idle = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const watch = () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      idle = true;
      controller.abort();
    }, idleMs);
  };
  try {
    watch();
    const response = await postJSON(api.chat, request, { signal: controller.signal });
    if (!response.ok) throw new ChatHttpError(response.status, await errorCode(response));
    for await (const event of readNDJSON<StreamEvent>(response)) {
      watch();
      yield event;
      // `final` o `error` cierran el turno. No se espera a que el servidor cierre la conexión: un proxy, un túnel o
      // la red móvil pueden tardar en entregar ese cierre, y mientras tanto el chat seguiría «ocupado» (botón ■).
      if (event.type === "final" || event.type === "error") return;
    }
  } catch (error) {
    if (idle && (error as Error).name === "AbortError") throw new StreamIdleError(idleMs);
    throw error;
  } finally {
    clearTimeout(timer);
    signal.removeEventListener("abort", forward);
  }
}

type Handlers = { [K in StreamEvent["type"]]: (event: Extract<StreamEvent, { type: K }>) => void };

/** Un manejador por tipo de evento; el tipo del mapa obliga a cubrirlos todos. */
export function eventHandler(handlers: Handlers): (event: StreamEvent) => void {
  return (event) => (handlers[event.type] as (event: StreamEvent) => void)(event);
}
