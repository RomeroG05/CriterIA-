// Peticiones al backend con el token CSRF de Django (cookie `csrftoken`, cabecera `X-CSRFToken`).

export function csrf(): string {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return match ? decodeURIComponent(match[1]!) : "";
}

export function postJSON(url: string, body: unknown = {}, init: RequestInit = {}): Promise<Response> {
  return fetch(url, {
    ...init,
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrf(), ...(init.headers ?? {}) },
    body: JSON.stringify(body),
  });
}

/** Señal que corta la petición pasados `ms`: una red móvil que se queda colgada no deja la interfaz esperando. */
export const timeoutSignal = (ms: number): AbortSignal | undefined =>
  typeof AbortSignal.timeout === "function" ? AbortSignal.timeout(ms) : undefined;

/** `timeoutMs`: se rinde pasado ese tiempo (lanza `TimeoutError`) en vez de esperar para siempre. */
export function postForm(url: string, form: FormData, timeoutMs?: number): Promise<Response> {
  return fetch(url, {
    method: "POST",
    credentials: "same-origin",
    headers: { "X-CSRFToken": csrf() },
    body: form,
    signal: timeoutMs ? timeoutSignal(timeoutMs) : undefined,
  });
}

/**
 * Lee una respuesta NDJSON línea a línea, tal como la escribe `StreamingHttpResponse`. Si quien lee se detiene antes
 * del final (`break`), se cancela el cuerpo: la conexión no queda abierta esperando a que el servidor la cierre.
 */
export async function* readNDJSON<T>(response: Response): AsyncGenerator<T> {
  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finished = false;
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let newline: number;
      while ((newline = buffer.indexOf("\n")) >= 0) {
        const line = buffer.slice(0, newline);
        buffer = buffer.slice(newline + 1);
        if (line.trim()) yield JSON.parse(line) as T;
      }
    }
    finished = true;
    if (buffer.trim()) yield JSON.parse(buffer) as T;
  } finally {
    if (!finished) reader.cancel().catch(() => {});
  }
}
