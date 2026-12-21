// Contratos con Django. Reflejan exactamente lo que devuelven chat/views.py, chat/pipeline.py y corpus/views.py.

export type Mode = "A" | "B" | "C";
export type Lang = "es" | "en" | "pt";
export type Stage = "analyzing" | "searching" | "writing" | "translating";
export type Status =
  | "answer"
  | "greeting"
  | "farewell"
  | "about"
  | "ambiguous"
  | "out_of_domain"
  | "no_evidence"
  | "stopped"
  | "social"
  | "error";
/** Tono de una respuesta (metadato opcional del backend para la mascota). */
export type Tone = "neutral" | "warm" | "playful" | "joke" | "curious" | "apologetic";
export type AssetKind = "image" | "audio" | "concept_map" | "ishikawa" | "comparison";

export interface Citation {
  number: number;
  /** ObjectId de MongoDB, en texto. */
  chunk_id: string | null;
  title: string;
  page: number;
  /** Artículo de la norma («Art. 14»); vacío en documentos sin articulado. */
  section?: string;
  similarity: number;
  quote: string;
  /** Documento, tipo («Ley»), su código («ley»), país y organismo: sitúan la fuente. Faltan en respuestas antiguas. */
  document?: string;
  kind?: string;
  kind_code?: string;
  country?: string;
  publisher?: string;
}

export interface Asset {
  kind: AssetKind;
  url: string;
  delete_url?: string;
}

export interface Suggestion {
  label: string;
  prompt: string;
  mode: Mode;
  end?: boolean;
}

/** Mensaje tal como lo serializa `_serialize_message`. */
export interface ServerMessage {
  /** ObjectId de MongoDB, en texto. */
  id: string;
  role: "user" | "assistant";
  content: string;
  status: Status;
  mode: Mode;
  language: Lang;
  feedback: number;
  citations: Citation[];
  assets: Asset[];
  suggestions?: Suggestion[];
}

/** `bootstrap` que la vista incrusta con json_script. */
export interface Bootstrap {
  authenticated: boolean;
  conversationId: string | null;
  title: string;
  mode: Mode;
  messages: ServerMessage[];
  uiLanguage: Lang;
  i18n: Record<string, string>;
  /** Milisegundos sin eventos de /api/chat/ tras los que el navegador da la consulta por colgada. */
  streamIdleMs?: number;
}

/** Eventos NDJSON de /api/chat/. */
export type StreamEvent =
  | {
      type: "conversation";
      id: string;
      title: string;
      new: boolean;
      url: string;
      /** Id de la pregunta guardada: con él se descarta el turno si se detiene antes de ver texto. */
      turn?: string;
    }
  | { type: "language"; language: Lang; label: string }
  | { type: "status"; stage: Stage }
  | { type: "sources"; citations: Citation[] }
  | { type: "token"; text: string }
  | {
      type: "final";
      status: Status;
      content: string;
      language: Lang;
      mode: Mode;
      citations: Citation[];
      suggestions: Suggestion[];
      model: string;
      tone?: Tone;
      message_id?: string;
      /** Solo invitados: id anónimo con el que valorar la respuesta (no se guarda su texto). */
      rating_id?: string;
      /** Solo invitados: firma con que el servidor reconoce esta respuesta cuando vuelve en su historial. */
      signature?: string;
      /** Milisegundos de cada etapa del pipeline (chat/metrics.py). */
      timings?: Record<string, unknown>;
    }
  | { type: "error"; content: string; language: Lang; conversation_removed?: boolean };

export type FinalEvent = Extract<StreamEvent, { type: "final" }>;

/** /corpus/fuente/<chunk>/ */
export interface SourceDetail {
  chunk_id: string;
  document_id: string;
  title: string;
  authors: string;
  year: number | null;
  publisher: string;
  kind: string;
  country: string;
  pages: number;
  page: number;
  section: string;
  text: string;
  bboxes: [number, number, number, number][];
  sha256: string;
  citation: {
    in_text: string;
    styles: { id: string; label: string; html: string; code?: boolean }[];
    incomplete: boolean;
  };
}

// ---------- Datos de cada página (frontend/templatetags/frontend.py) ----------

export interface HistoryItem {
  id: string;
  title: string;
  url: string;
  /** Creada en esta sesión: entra con animación. */
  fresh?: boolean;
}
export interface HistoryGroup {
  label: string;
  items: HistoryItem[];
}

export interface FormField {
  name: string;
  id: string;
  label: string;
  type: string;
  value: string;
  required: boolean;
  errors: string[];
  help: string;
  attrs: Record<string, string | number | boolean>;
  options?: { value: string; label: string; selected: boolean }[];
}

export interface LibraryDocument {
  id: string;
  title: string;
  authors: string;
  year: number | null;
  pages: number;
  url: string;
  kind: string;
  country: string;
  media: string;
  publisher: string;
}

export type PageName = "chat" | "login" | "register" | "profile" | "password" | "library" | "doc" | "landing";

export interface PageProps {
  page: PageName;
  lang: Lang;
  languages: { code: Lang; name: string }[];
  path: string;
  csrf: string;
  static: string;
  user: { authenticated: boolean; name: string; initials: string; email: string };
  urls: Record<"home" | "landing" | "guide" | "library" | "login" | "register" | "logout" | "profile" | "password" | "setLanguage", string>;
  flash: string[];
  t: Record<string, string>;
  history?: HistoryGroup[];
  principles?: string[];
  form?: { fields: FormField[]; errors: string[] };
  next?: string;
  documents?: LibraryDocument[];
  corpus?: CorpusSummary;
}

/** corpus/catalog.py: tamaño, fecha de actualización (ISO) y categorías para explorar. */
export interface CorpusSummary {
  documents: number;
  updated: string;
  categories: { countries: string[]; kinds: string[]; media: string[] };
}
