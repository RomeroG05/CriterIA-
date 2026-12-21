// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ChatHttpError, StreamIdleError, chatEvents, eventHandler, type ChatRequest } from "./chatStream";
import type { StreamEvent } from "./types";

const REQUEST: ChatRequest = { message: "hola", mode: "A", conversation_id: null, history: [], language: "es", voice: false };
const encoder = new TextEncoder();

/** Cuerpo NDJSON que entrega los trozos indicados y, si `hang`, se queda abierto hasta que se aborte la petición. */
function ndjson(chunks: string[], { hang = false, signal }: { hang?: boolean; signal?: AbortSignal | null } = {}) {
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      if (!hang) controller.close();
      signal?.addEventListener("abort", () => controller.error(new DOMException("Abortada", "AbortError")));
    },
  });
}

/** Sustituye `fetch`: devuelve lo que construya `respond` con la señal de la petición. */
function serve(respond: (signal: AbortSignal | null) => Response) {
  const fetchMock = vi.fn((_url: string, init: RequestInit) => Promise.resolve(respond(init.signal ?? null)));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

async function collect(stream: AsyncGenerator<StreamEvent>) {
  const events: StreamEvent[] = [];
  for await (const event of stream) events.push(event);
  return events;
}

const options = (signal = new AbortController().signal) => ({ signal, idleMs: 1000 });

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("chatEvents", () => {
  it("envía la consulta como JSON con CSRF y entrega los eventos en orden", async () => {
    document.cookie = "csrftoken=abc";
    const fetchMock = serve(
      () =>
        new Response(
          // Una línea partida entre dos trozos y la última sin salto final: así escribe StreamingHttpResponse.
          ndjson(['{"type":"status","stage":"searching"}\n{"type":"tok', 'en","text":"Ho"}\n\n{"type":"token","text":"la"}']),
        ),
    );
    const events = await collect(chatEvents(REQUEST, options()));
    expect(events).toEqual([
      { type: "status", stage: "searching" },
      { type: "token", text: "Ho" },
      { type: "token", text: "la" },
    ]);
    const [url, init] = fetchMock.mock.calls[0]!;
    expect(url).toBe("/api/chat/");
    expect(JSON.parse(init.body as string)).toEqual(REQUEST);
    expect((init.headers as Record<string, string>)["X-CSRFToken"]).toBe("abc");
  });

  it("convierte una respuesta HTTP de error en ChatHttpError con el código del servidor", async () => {
    serve(() => new Response(JSON.stringify({ error: "csrf" }), { status: 403 }));
    const error = await collect(chatEvents(REQUEST, options())).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ChatHttpError);
    expect(error).toMatchObject({ status: 403, code: "csrf" });
  });

  it("deja el código vacío si el cuerpo del error no es JSON", async () => {
    serve(() => new Response("<h1>Bad gateway</h1>", { status: 502 }));
    await expect(collect(chatEvents(REQUEST, options()))).rejects.toMatchObject({ status: 502, code: "" });
  });

  it("una línea NDJSON rota se nota como SyntaxError", async () => {
    serve(() => new Response(ndjson(['{"type":"token"\n'])));
    await expect(collect(chatEvents(REQUEST, options()))).rejects.toBeInstanceOf(SyntaxError);
  });

  it("termina con el evento final aunque el servidor no cierre la conexión, y suelta el cuerpo", async () => {
    let cancelled = false;
    serve(
      () =>
        new Response(
          new ReadableStream<Uint8Array>({
            start(controller) {
              controller.enqueue(encoder.encode('{"type":"token","text":"Hola"}\n{"type":"final","status":"answer"}\n'));
              // Sin close(): un proxy o túnel que retiene el cierre del stream.
            },
            cancel() {
              cancelled = true;
            },
          }),
        ),
    );
    const events = await collect(chatEvents(REQUEST, options()));
    expect(events.map((event) => event.type)).toEqual(["token", "final"]);
    expect(cancelled).toBe(true);
  });

  it("también termina con un evento de error del servidor", async () => {
    serve((signal) => new Response(ndjson(['{"type":"error","content":"x","language":"es"}\n'], { hang: true, signal })));
    const events = await collect(chatEvents(REQUEST, options()));
    expect(events.map((event) => event.type)).toEqual(["error"]);
  });

  it("el corte desde fuera llega como AbortError, no como inactividad", async () => {
    const controller = new AbortController();
    serve((signal) => new Response(ndjson(['{"type":"status","stage":"searching"}\n'], { hang: true, signal })));
    const stream = chatEvents(REQUEST, options(controller.signal));
    await stream.next();
    controller.abort();
    const error = await stream.next().catch((e: unknown) => e);
    expect(error).toMatchObject({ name: "AbortError" });
    expect(error).not.toBeInstanceOf(StreamIdleError);
  });

  describe("vigilante de inactividad", () => {
    beforeEach(() => {
      vi.useFakeTimers();
    });

    it("corta con StreamIdleError cuando el servidor se calla más de idleMs", async () => {
      serve((signal) => new Response(ndjson([], { hang: true, signal })));
      const pending = collect(chatEvents(REQUEST, options())).catch((e: unknown) => e);
      await vi.advanceTimersByTimeAsync(1000);
      expect(await pending).toBeInstanceOf(StreamIdleError);
    });

    it("se rearma con cada evento: una respuesta lenta pero viva no se corta", async () => {
      let push: (line: string) => void = () => {};
      let close: () => void = () => {};
      serve(
        (signal) =>
          new Response(
            new ReadableStream<Uint8Array>({
              start(controller) {
                push = (line) => controller.enqueue(encoder.encode(`${line}\n`));
                close = () => controller.close();
                // Como fetch: abortar la petición rompe el cuerpo que se está leyendo.
                signal?.addEventListener("abort", () => controller.error(new DOMException("Abortada", "AbortError")));
              },
            }),
          ),
      );
      const pending = collect(chatEvents(REQUEST, options()));
      for (let i = 0; i < 3; i++) {
        await vi.advanceTimersByTimeAsync(800); // cada evento llega antes de que venza el plazo
        push('{"type":"token","text":"."}');
      }
      await vi.advanceTimersByTimeAsync(800);
      close();
      expect(await pending).toHaveLength(3);
    });

    it("no deja temporizadores vivos al terminar", async () => {
      serve(() => new Response(ndjson(['{"type":"token","text":"a"}\n'])));
      await collect(chatEvents(REQUEST, options()));
      expect(vi.getTimerCount()).toBe(0);
    });
  });
});

describe("eventHandler", () => {
  it("llama solo al manejador del tipo de cada evento", () => {
    const seen: string[] = [];
    const handle = eventHandler({
      conversation: (e) => seen.push(`conversation:${e.id}`),
      language: (e) => seen.push(`language:${e.language}`),
      status: (e) => seen.push(`status:${e.stage}`),
      sources: (e) => seen.push(`sources:${e.citations.length}`),
      token: (e) => seen.push(`token:${e.text}`),
      final: (e) => seen.push(`final:${e.status}`),
      error: (e) => seen.push(`error:${e.content}`),
    });
    handle({ type: "token", text: "x" });
    handle({ type: "status", stage: "writing" });
    handle({ type: "error", content: "fallo", language: "es" });
    expect(seen).toEqual(["token:x", "status:writing", "error:fallo"]);
  });
});
