// Estado de la conversación y todo lo que habla con /api/chat/ y las rutas del historial.
// El contrato con Django es el mismo de siempre: POST JSON con CSRF, respuesta NDJSON por streaming.
import {
  addTransitionType,
  createContext,
  startTransition,
  use,
  useCallback,
  useEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
  type ReactNode,
  type RefObject,
} from "react";
import { activity, type FailKind } from "../lib/activity";
import { fetchChatPage } from "../lib/boot";
import { contentKeys, keyFor } from "../lib/messageKeys";
import { reactToAnswer } from "./stickerActions";
import { stickerStore } from "./stickers";
import { api } from "../lib/endpoints";
import { ChatHttpError, StreamIdleError, chatEvents, eventHandler, type GuestTurn } from "../lib/chatStream";
import { postJSON } from "../lib/http";
import type {
  Asset,
  AssetKind,
  Bootstrap,
  Citation,
  FinalEvent,
  HistoryGroup,
  Lang,
  Mode,
  ServerMessage,
  Stage,
  Status,
  StreamEvent,
  Suggestion,
} from "../lib/types";

// ---------- Modelo ----------

export type Phase = "thinking" | "streaming" | "done" | "error" | "stopped";

export interface UserItem {
  kind: "user";
  key: string;
  content: string;
  fresh: boolean;
}

export interface BotItem {
  kind: "bot";
  key: string;
  fresh: boolean;
  /** ObjectId del mensaje guardado (texto); null para invitados o mientras se escribe. */
  id: string | null;
  /** Invitados: id anónimo para valorar la respuesta. */
  ratingId?: string | null;
  phase: Phase;
  stage: Stage;
  translating: boolean;
  text: string;
  status: Status | null;
  citations: Citation[];
  sourcesFound: number;
  language: Lang | null;
  mode: Mode;
  feedback: number;
  assets: Asset[];
  suggestions: Suggestion[];
  retry: string | null;
  startedAt: number;
}

export type Item = UserItem | BotItem;

export interface ChatState {
  conversationId: string | null;
  title: string;
  mode: Mode;
  language: Lang;
  items: Item[];
  history: HistoryGroup[];
  /** Cambia en cada carga de conversación: los componentes que dependen de ella se reinician. */
  generation: number;
}

type Action =
  | { type: "load"; bootstrap: Bootstrap; history: HistoryGroup[] }
  | { type: "submit"; userKey: string; botKey: string; text: string }
  | { type: "conversation"; id: string; title: string }
  | { type: "language"; key: string; language: Lang }
  | { type: "stage"; key: string; stage: Stage }
  | { type: "sources"; key: string; citations: Citation[] }
  | { type: "tokens"; key: string; text: string }
  | { type: "final"; key: string; event: FinalEvent }
  | { type: "error"; key: string; content: string; retry: string }
  | { type: "stopped"; key: string }
  | { type: "discard"; keys: string[] }
  | { type: "forget-conversation" }
  | { type: "mode"; mode: Mode }
  | { type: "feedback"; key: string; value: number }
  | { type: "asset-add"; key: string; asset: Asset }
  | { type: "asset-remove"; key: string; url: string }
  | { type: "history-add"; id: string; title: string; url: string; today: string }
  | { type: "history-rename"; id: string; title: string }
  | { type: "history-remove"; id: string };

let counter = 0;
const uid = () => `k${Date.now().toString(36)}${(counter++).toString(36)}`;

function fromServer(message: ServerMessage): Item {
  if (message.role === "user") return { kind: "user", key: `m${message.id}`, content: message.content, fresh: false };
  return {
    kind: "bot",
    key: `m${message.id}`,
    fresh: false,
    id: message.id,
    phase: message.status === "stopped" ? "stopped" : "done",
    stage: "writing",
    translating: false,
    text: message.content,
    status: message.status,
    citations: message.status === "stopped" ? [] : message.citations,
    sourcesFound: message.citations.length,
    language: message.language,
    mode: message.mode,
    feedback: message.feedback,
    assets: message.assets,
    suggestions: message.suggestions ?? [],
    retry: null,
    startedAt: 0,
  };
}

export function initialState(bootstrap: Bootstrap, history: HistoryGroup[], generation = 0): ChatState {
  return {
    conversationId: bootstrap.conversationId,
    title: bootstrap.title,
    mode: bootstrap.mode,
    language: bootstrap.uiLanguage,
    items: bootstrap.messages.map(fromServer),
    history,
    generation,
  };
}

function updateBot(state: ChatState, key: string, change: (item: BotItem) => Partial<BotItem>): ChatState {
  let found = false;
  const items = state.items.map((item) => {
    if (item.kind !== "bot" || item.key !== key) return item;
    found = true;
    return { ...item, ...change(item) };
  });
  return found ? { ...state, items } : state;
}

function reducer(state: ChatState, action: Action): ChatState {
  switch (action.type) {
    case "load":
      return initialState(action.bootstrap, action.history, state.generation + 1);
    case "submit": {
      // Las sugerencias de respuestas anteriores dejan de tener sentido en cuanto se pregunta otra cosa.
      const items = state.items.map((item) => (item.kind === "bot" && item.suggestions.length ? { ...item, suggestions: [] } : item));
      const user: UserItem = { kind: "user", key: action.userKey, content: action.text, fresh: true };
      return { ...state, items: [...items, user, pendingBot(action.botKey, state.mode)] };
    }
    case "conversation":
      return { ...state, conversationId: action.id, title: action.title };
    case "language":
      return { ...updateBot(state, action.key, () => ({ language: action.language })), language: action.language };
    case "stage":
      return updateBot(state, action.key, (item) =>
        item.phase === "thinking" ? { stage: action.stage } : action.stage === "translating" ? { translating: true } : {},
      );
    case "sources":
      return updateBot(state, action.key, () => ({ citations: action.citations, sourcesFound: action.citations.length }));
    case "tokens":
      return updateBot(state, action.key, (item) => ({ phase: "streaming", text: item.text + action.text }));
    case "final":
      return { ...updateBot(state, action.key, () => finished(action.event)), language: action.event.language };
    case "error":
      return updateBot(state, action.key, () => ({ phase: "error", status: "error", text: action.content, retry: action.retry, translating: false }));
    case "stopped":
      return updateBot(state, action.key, () => ({ phase: "stopped", status: "stopped", translating: false }));
    case "discard":
      return { ...state, items: state.items.filter((item) => !action.keys.includes(item.key)) };
    case "forget-conversation":
      return {
        ...state,
        history: removeFromHistory(state.history, state.conversationId),
        conversationId: null,
        title: "",
      };
    case "mode":
      return { ...state, mode: action.mode };
    case "feedback":
      return updateBot(state, action.key, () => ({ feedback: action.value }));
    case "asset-add":
      return updateBot(state, action.key, (item) =>
        item.assets.some((a) => a.kind === action.asset.kind) ? {} : { assets: [...item.assets, action.asset] },
      );
    case "asset-remove":
      return updateBot(state, action.key, (item) => ({ assets: item.assets.filter((a) => a.url !== action.url) }));
    case "history-add":
      return { ...state, history: addToHistory(state.history, { id: action.id, title: action.title, url: action.url }, action.today) };
    case "history-rename":
      return {
        ...state,
        title: state.conversationId === action.id ? action.title : state.title,
        history: state.history.map((g) => ({ ...g, items: g.items.map((c) => (c.id === action.id ? { ...c, title: action.title } : c)) })),
      };
    case "history-remove":
      return { ...state, history: removeFromHistory(state.history, action.id) };
  }
}

/** Respuesta recién pedida: «pensando» hasta que llegue el primer evento. */
function pendingBot(key: string, mode: Mode): BotItem {
  return {
    kind: "bot",
    key,
    fresh: true,
    id: null,
    phase: "thinking",
    stage: "analyzing",
    translating: false,
    text: "",
    status: null,
    citations: [],
    sourcesFound: 0,
    language: null,
    mode,
    feedback: 0,
    assets: [],
    suggestions: [],
    retry: null,
    startedAt: performance.now(),
  };
}

/** Lo que el evento `final` fija en la respuesta: su texto definitivo sustituye al que llegó por tokens. */
function finished(e: FinalEvent): Partial<BotItem> {
  return {
    phase: "done",
    translating: false,
    id: e.message_id ?? null,
    ratingId: e.rating_id ?? null,
    text: e.content,
    status: e.status,
    citations: e.citations,
    language: e.language,
    mode: e.mode,
    suggestions: e.suggestions,
  };
}

/** La conversación nueva va arriba, en el grupo de hoy (que se crea si aún no existe). */
function addToHistory(history: HistoryGroup[], conversation: { id: string; title: string; url: string }, today: string): HistoryGroup[] {
  const entry = { ...conversation, fresh: true };
  const [first, ...rest] = history;
  return first && first.label === today
    ? [{ ...first, items: [entry, ...first.items] }, ...rest]
    : [{ label: today, items: [entry] }, ...history];
}

function removeFromHistory(history: HistoryGroup[], id: string | null): HistoryGroup[] {
  if (!id) return history;
  return history.map((g) => ({ ...g, items: g.items.filter((c) => c.id !== id) })).filter((g) => g.items.length);
}

// ---------- Respuestas de /api/chat/ ----------

/** Mensaje y tipo de fallo para una respuesta HTTP de error. */
function httpFailure(error: ChatHttpError, T: Record<string, string>): [string, FailKind] {
  const generic = T.chatError ?? "";
  // Los manejadores globales de Django responden con un código («csrf», «server»): nunca se muestra tal cual.
  const { code, status } = error;
  const message = code === "csrf" ? (T.sessionExpired ?? generic) : /^[a-z_]+$/.test(code) ? generic : code || generic;
  const kind: FailKind = status === 400 ? "validation" : status === 429 ? "rate" : status === 408 || status === 504 ? "timeout" : "server";
  return [message, kind];
}

/** Al terminar una respuesta, el bot puede reaccionar con un sticker a la pregunta (ya terminada) y a la respuesta. */
function reactToFinal(items: Item[], userKey: string, botKey: string, userText: string, event: FinalEvent) {
  const userIndex = items.findIndex((item) => item.key === userKey);
  const botIndex = items.findIndex((item) => item.key === botKey);
  const userTarget = contentKeys(items).get(userKey);
  if (!userTarget || botIndex < 0) return;
  const answered = items.filter((item, i) => i < botIndex && item.kind === "bot" && item.status === "answer").length;
  reactToAnswer({
    userText,
    status: event.status,
    mode: event.mode,
    citations: event.citations.length,
    language: event.language,
    userTarget,
    botTarget: keyFor(items, "bot", event.content, botIndex),
    answered: answered + (event.status === "answer" ? 1 : 0),
    turn: items.slice(0, userIndex + 1).filter((item) => item.kind === "user").length,
  });
}

// ---------- Contexto ----------

export type Outcome = "final" | "error" | "aborted" | "busy";
/** Corte pedido desde la interfaz: el usuario pulsó «detener» o cambió de página. */
type StopReason = "user" | "navigation";
/** Por qué se cortó una consulta: una de las anteriores o el servidor dejó de responder. */
type AbortReason = StopReason | "timeout";
/** Igual que el valor por defecto del servidor (OLLAMA_TIMEOUT 180 s + 30 s), por si la página no lo trae. */
const DEFAULT_STREAM_IDLE_MS = 210_000;
export interface SendOptions {
  voice?: boolean;
  onEvent?: (event: StreamEvent) => void;
}
export interface ComposerHandle {
  set: (text: string) => void;
  focus: () => void;
}

interface ChatActions {
  send: (text: string, options?: SendOptions) => Promise<Outcome>;
  stop: () => void;
  setMode: (mode: Mode) => void;
  navigate: (url: string, options?: { push?: boolean }) => Promise<void>;
  retry: (botKey: string) => void;
  regenerate: (botKey: string) => void;
  rename: (id: string, title: string) => Promise<boolean>;
  remove: (id: string) => Promise<boolean>;
  feedback: (item: BotItem, value: number) => Promise<void>;
  generate: (item: BotItem, kind: AssetKind) => Promise<"ok" | "voice_missing" | "not_enough" | "error">;
  removeAsset: (item: BotItem, asset: Asset) => Promise<boolean>;
  composer: RefObject<ComposerHandle | null>;
  /** Para el modo voz: leen el estado vivo sin volver a renderizar. */
  isBusy: () => boolean;
  currentMode: () => Mode;
  currentLanguage: () => Lang;
  /** Clave del último mensaje terminado: ahí se ancla un sticker nuevo. */
  stickerAnchor: () => string | null;
}

const StateContext = createContext<ChatState | null>(null);
/** Lo que no cambia con cada token: modo, conversación, título e historial. */
export interface ChatMeta {
  mode: Mode;
  conversationId: string | null;
  title: string;
  history: HistoryGroup[];
  hasMessages: boolean;
}
const MetaContext = createContext<ChatMeta | null>(null);
const BusyContext = createContext(false);
const ActionsContext = createContext<ChatActions | null>(null);

export const useChat = () => use(StateContext)!;
export const useChatMeta = () => use(MetaContext)!;
export const useBusy = () => use(BusyContext);
export const useChatActions = () => use(ActionsContext)!;

interface ProviderProps {
  bootstrap: Bootstrap;
  history: HistoryGroup[];
  strings: Record<string, string>;
  children: ReactNode;
}

export function ChatProvider({ bootstrap, history, strings, children }: ProviderProps) {
  const [state, dispatch] = useReducer(reducer, undefined, () => {
    stickerStore.load(bootstrap.conversationId, bootstrap.authenticated);
    return initialState(bootstrap, history);
  });
  const [busy, setBusy] = useState(false);
  const live = useRef(state);
  live.current = state;
  const busyRef = useRef(false);
  const abortRef = useRef<{ controller: AbortController; reason: StopReason } | null>(null);
  // Memoria del invitado: nada suyo se guarda en el servidor, así que la conversación viaja en cada consulta. Cada
  // respuesta lleva la firma del servidor, que solo acepta como suyas las que él mismo dio.
  const guestHistory = useRef<GuestTurn[]>([]);
  const composer = useRef<ComposerHandle | null>(null);
  const navAbort = useRef<AbortController | null>(null);
  const T = strings;

  // Los tokens se acumulan y se aplican una vez por fotograma.
  const pending = useRef<{ key: string; text: string } | null>(null);
  const frame = useRef(0);
  const flush = useCallback(() => {
    frame.current = 0;
    const batch = pending.current;
    pending.current = null;
    if (batch?.text) dispatch({ type: "tokens", key: batch.key, text: batch.text });
  }, []);

  const send = useCallback(
    async (raw: string, options: SendOptions = {}): Promise<Outcome> => {
      const text = raw.trim();
      if (!text || busyRef.current) return "busy";
      busyRef.current = true;
      setBusy(true);
      const userKey = uid();
      const botKey = uid();
      const snapshot = live.current;
      dispatch({ type: "submit", userKey, botKey, text });
      activity.submit(text);
      const controller = new AbortController();
      abortRef.current = { controller, reason: "user" };
      let ended = false;
      let streamed = false;
      let created: string | null = null; // id de la conversación nacida con este envío (usuario registrado)
      let turn: string | null = null; // id de la pregunta guardada en el servidor (usuario registrado)
      let outcome: Outcome = "error";
      const flushTokens = () => {
        cancelAnimationFrame(frame.current);
        flush();
      };
      const forgetConversation = () => {
        window.history.replaceState({ chat: true }, "", "/");
        document.title = "CriterIA";
        dispatch({ type: "forget-conversation" });
        stickerStore.detach();
      };
      const fail = (content: string, kind: FailKind) => {
        ended = true;
        activity.fail(kind);
        dispatch({ type: "error", key: botKey, content, retry: text });
      };

      const handle = eventHandler({
        conversation: (event) => {
          dispatch({ type: "conversation", id: event.id, title: event.title });
          turn = event.turn ?? null;
          if (!event.new) return;
          created = event.id;
          stickerStore.adopt(event.id, bootstrap.authenticated);
          window.history.replaceState({ chat: true }, "", event.url);
          document.title = `${event.title} · CriterIA`;
          dispatch({ type: "history-add", id: event.id, title: event.title, url: event.url, today: T.today ?? "" });
        },
        language: (event) => dispatch({ type: "language", key: botKey, language: event.language }),
        status: (event) => dispatch({ type: "stage", key: botKey, stage: event.stage }),
        sources: (event) => dispatch({ type: "sources", key: botKey, citations: event.citations }),
        token: (event) => {
          if (!streamed) activity.speaking();
          streamed = true;
          pending.current = { key: botKey, text: (pending.current?.text ?? "") + event.text };
          if (!frame.current) frame.current = requestAnimationFrame(flush);
        },
        final: (event) => {
          ended = true;
          outcome = "final";
          flushTokens();
          dispatch({ type: "final", key: botKey, event });
          activity.finish(event.status, event.content, event.tone);
          reactToFinal(live.current.items, userKey, botKey, text, event);
          if (!bootstrap.authenticated && (event.status === "answer" || event.status === "social")) {
            guestHistory.current = [
              ...guestHistory.current,
              { role: "user" as const, content: text },
              { role: "assistant" as const, content: event.content, citations: event.citations, status: event.status, signature: event.signature },
            ].slice(-60); // el servidor toma lo que cabe en la ventana del modelo y resume lo anterior
          }
        },
        error: (event) => {
          flushTokens();
          if (event.conversation_removed) forgetConversation();
          fail(event.content, "server");
        },
      });

      // Corte por «detener», por navegar a otra página o por el vigilante de inactividad.
      const interrupted = (reason: AbortReason) => {
        outcome = "aborted";
        activity.settle();
        if (streamed) {
          // Lo que ya se leyó se queda (el servidor lo guarda como respuesta detenida).
          dispatch({ type: "stopped", key: botKey });
          if (reason === "timeout") activity.fail("timeout");
          return;
        }
        // Cortada antes de ver texto: la pregunta no debe quedar guardada. El servidor solo nota el corte al escribir,
        // así que pudo guardar unas palabras que nunca llegaron; se le pide quitar el turno entero.
        if (created) {
          const id = created;
          postJSON(api.remove(id)).catch((error: unknown) => console.warn(`No se pudo borrar la conversación ${id}`, error));
          // Si se abortó por navegar a otra página, esa navegación ya fija la URL y el estado: solo sale del historial.
          if (reason === "navigation") dispatch({ type: "history-remove", id });
          else forgetConversation();
        } else if (turn) {
          const id = turn;
          postJSON(api.discard(id)).catch((error: unknown) => console.warn(`No se pudo descartar el turno ${id}`, error));
        }
        if (reason === "timeout") {
          outcome = "error";
          fail(T.timeout ?? T.chatError ?? "", "timeout"); // con «Reintentar»: la pregunta sigue a la vista
        } else {
          dispatch({ type: "discard", keys: [userKey, botKey] });
          if (!options.voice && reason === "user") composer.current?.set(text);
        }
      };

      const request = {
        message: text,
        mode: snapshot.mode,
        conversation_id: snapshot.conversationId,
        history: guestHistory.current,
        language: snapshot.language,
        voice: !!options.voice,
      };
      try {
        const idleMs = bootstrap.streamIdleMs ?? DEFAULT_STREAM_IDLE_MS;
        for await (const event of chatEvents(request, { signal: controller.signal, idleMs })) {
          options.onEvent?.(event);
          handle(event);
        }
        if (!ended) fail(T.chatError ?? "", "unexpected"); // el stream se cortó sin respuesta final
      } catch (error) {
        flushTokens();
        if (error instanceof ChatHttpError) fail(...httpFailure(error, T));
        else if (error instanceof StreamIdleError) interrupted("timeout");
        else if ((error as Error).name === "AbortError") interrupted(abortRef.current?.reason ?? "user");
        else if (!ended) {
          if (error instanceof SyntaxError) fail(T.chatError ?? "", "unexpected");
          else fail((navigator.onLine ? T.chatError : T.offline) ?? "", "network");
        }
      } finally {
        busyRef.current = false;
        abortRef.current = null;
        setBusy(false);
      }
      return outcome;
    },
    [T, bootstrap.authenticated, bootstrap.streamIdleMs, flush],
  );

  const stop = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.reason = "user";
      abortRef.current.controller.abort();
    }
  }, []);

  const setMode = useCallback((mode: Mode) => {
    live.current = { ...live.current, mode }; // un envío inmediato (sugerencias) ya usa el modo nuevo
    dispatch({ type: "mode", mode });
  }, []);

  const navigate = useCallback(async (url: string, { push = true } = {}) => {
    if (abortRef.current) {
      abortRef.current.reason = "navigation";
      abortRef.current.controller.abort();
    }
    navAbort.current?.abort();
    const controller = new AbortController();
    navAbort.current = controller;
    try {
      const page = await fetchChatPage(url, controller.signal);
      if (controller.signal.aborted) return;
      activity.settle();
      startTransition(() => {
        addTransitionType(push ? "nav-forward" : "nav-back");
        dispatch({ type: "load", bootstrap: page.bootstrap, history: page.props.history ?? [] });
        stickerStore.load(page.bootstrap.conversationId, page.bootstrap.authenticated);
      });
      document.title = page.title;
      if (push) window.history.pushState({ chat: true }, "", url);
    } catch (error) {
      if ((error as Error).name !== "AbortError") location.assign(url);
    }
  }, []);

  // Atrás y adelante del navegador entre conversaciones, sin recargar.
  useEffect(() => {
    window.history.replaceState({ chat: true }, "", location.href);
    const onPop = (event: PopStateEvent) => {
      if (event.state?.chat) void navigate(location.pathname, { push: false });
    };
    addEventListener("popstate", onPop);
    return () => removeEventListener("popstate", onPop);
  }, [navigate]);

  const findPair = (botKey: string) => {
    const items = live.current.items;
    const index = items.findIndex((item) => item.key === botKey);
    const previous = items[index - 1];
    return { index, user: previous?.kind === "user" ? previous : null };
  };

  const retry = useCallback(
    (botKey: string) => {
      const item = live.current.items.find((i) => i.key === botKey);
      if (item?.kind !== "bot" || !item.retry) return;
      const { user } = findPair(botKey);
      dispatch({ type: "discard", keys: user ? [user.key, botKey] : [botKey] });
      void send(item.retry);
    },
    [send],
  );

  const regenerate = useCallback(
    (botKey: string) => {
      const { user } = findPair(botKey);
      if (user) void send(user.content);
    },
    [send],
  );

  const rename = useCallback(async (id: string, title: string) => {
    const clean = title.trim();
    if (!clean) return false;
    const response = await postJSON(api.rename(id), { title: clean });
    if (!response.ok) return false;
    const saved = ((await response.json()) as { title: string }).title;
    dispatch({ type: "history-rename", id, title: saved });
    if (live.current.conversationId === id) document.title = `${saved} · CriterIA`;
    return true;
  }, []);

  const remove = useCallback(
    async (id: string) => {
      const response = await postJSON(api.remove(id));
      if (!response.ok) return false;
      stickerStore.forget(id);
      if (live.current.conversationId === id) await navigate("/");
      else dispatch({ type: "history-remove", id });
      return true;
    },
    [navigate],
  );

  const feedback = useCallback(async (item: BotItem, value: number) => {
    const url = item.id ? api.feedback(item.id) : item.ratingId ? api.guestFeedback(item.ratingId) : null;
    if (!url) return;
    const next = item.feedback === value ? 0 : value;
    dispatch({ type: "feedback", key: item.key, value: next }); // optimista; se revierte si falla
    const response = await postJSON(url, { value: next }).catch(() => null);
    if (!response?.ok) dispatch({ type: "feedback", key: item.key, value: item.feedback });
  }, []);

  const generate = useCallback(async (item: BotItem, kind: AssetKind) => {
    if (!item.id) return "error" as const;
    try {
      const response = await postJSON(api.generate(item.id, kind));
      const data = (await response.json()) as Asset & { error?: string };
      if (response.ok) {
        dispatch({ type: "asset-add", key: item.key, asset: data });
        return "ok" as const;
      }
      return data.error === "voice_missing" ? "voice_missing" : data.error === "not_enough" ? "not_enough" : "error";
    } catch {
      return "error" as const;
    }
  }, []);

  const removeAsset = useCallback(async (item: BotItem, asset: Asset) => {
    if (!asset.delete_url) return false;
    const response = await postJSON(asset.delete_url).catch(() => null);
    if (!response?.ok) return false;
    dispatch({ type: "asset-remove", key: item.key, url: asset.url });
    return true;
  }, []);

  const actions = useMemo<ChatActions>(
    () => ({
      send,
      stop,
      setMode,
      navigate,
      retry,
      regenerate,
      rename,
      remove,
      feedback,
      generate,
      removeAsset,
      composer,
      isBusy: () => busyRef.current,
      currentMode: () => live.current.mode,
      currentLanguage: () => live.current.language,
      stickerAnchor: () => {
        const keys = contentKeys(live.current.items);
        const last = live.current.items.findLast((item) => keys.has(item.key));
        return last ? keys.get(last.key)! : null;
      },
    }),
    [send, stop, setMode, navigate, retry, regenerate, rename, remove, feedback, generate, removeAsset],
  );

  const hasMessages = state.items.length > 0;
  const meta = useMemo<ChatMeta>(
    () => ({ mode: state.mode, conversationId: state.conversationId, title: state.title, history: state.history, hasMessages }),
    [state.mode, state.conversationId, state.title, state.history, hasMessages],
  );

  return (
    <ActionsContext value={actions}>
      <BusyContext value={busy}>
        <MetaContext value={meta}>
          <StateContext value={state}>{children}</StateContext>
        </MetaContext>
      </BusyContext>
    </ActionsContext>
  );
}
