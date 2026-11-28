// Catálogo de stickers del cuy (static/img/cuy/stickers) y las reglas con que el bot reacciona.
// Los comentarios del bot van en el idioma de la conversación (ES / EN / PT), no en el de la interfaz.
import type { Cue, Expression } from "./activity";
import type { Lang } from "./types";

export type StickerId =
  | "descargando" | "advertencia" | "besitos" | "relajate" | "vamos"
  | "idea" | "aprender" | "momento" | "delicioso" | "trabajando"
  | "perfecto" | "descanso" | "atencion" | "lo-siento" | "error"
  | "gracias" | "duda" | "genial" | "bienvenido" | "nuevo";

type Text = Record<Lang, string>;

interface StickerInfo {
  label: Text;
  /** Expresión con que el cuy del borde acompaña el sticker. */
  expression: Expression;
  cue: Cue;
}

export const STICKERS: Record<StickerId, StickerInfo> = {
  vamos: { label: { es: "¡Vamos!", en: "Let's go!", pt: "Vamos!" }, expression: "celebrate", cue: "celebrate" },
  genial: { label: { es: "Genial", en: "Great", pt: "Genial" }, expression: "cool", cue: "cool" },
  perfecto: { label: { es: "¡Perfecto!", en: "Perfect!", pt: "Perfeito!" }, expression: "thumbs_up", cue: "thumbs" },
  nuevo: { label: { es: "¡Nuevo!", en: "New!", pt: "Novo!" }, expression: "celebrate", cue: "celebrate" },
  bienvenido: { label: { es: "Bienvenido", en: "Welcome", pt: "Bem-vindo" }, expression: "happy", cue: "happy" },
  gracias: { label: { es: "Gracias", en: "Thank you", pt: "Obrigado" }, expression: "love", cue: "love" },
  besitos: { label: { es: "Besitos", en: "Kisses", pt: "Beijinhos" }, expression: "love", cue: "love" },
  delicioso: { label: { es: "Delicioso", en: "Delicious", pt: "Delicioso" }, expression: "snacking", cue: "happy" },
  relajate: { label: { es: "Relájate", en: "Relax", pt: "Relaxe" }, expression: "chill", cue: "shy" },
  momento: { label: { es: "Un momento…", en: "One moment…", pt: "Um momento…" }, expression: "sipping", cue: "thinking" },
  descanso: { label: { es: "En descanso", en: "On a break", pt: "Em descanso" }, expression: "sleeping", cue: "shy" },
  idea: { label: { es: "Idea", en: "Idea", pt: "Ideia" }, expression: "happy", cue: "happy" },
  aprender: { label: { es: "Aprender", en: "Learn", pt: "Aprender" }, expression: "thinking", cue: "thinking" },
  trabajando: { label: { es: "Trabajando…", en: "Working…", pt: "Trabalhando…" }, expression: "coding", cue: "thinking" },
  descargando: { label: { es: "Descargando…", en: "Downloading…", pt: "Baixando…" }, expression: "peeking", cue: "poke" },
  atencion: { label: { es: "Atención", en: "Heads up", pt: "Atenção" }, expression: "surprised", cue: "surprised" },
  advertencia: { label: { es: "Advertencia", en: "Warning", pt: "Aviso" }, expression: "surprised", cue: "surprised" },
  duda: { label: { es: "¿Duda?", en: "Question?", pt: "Dúvida?" }, expression: "thinking", cue: "confused" },
  error: { label: { es: "Error", en: "Error", pt: "Erro" }, expression: "confused", cue: "confused" },
  "lo-siento": { label: { es: "Lo siento", en: "Sorry", pt: "Desculpe" }, expression: "sad", cue: "sad" },
};

export const STICKER_IDS = Object.keys(STICKERS) as StickerId[];

/** Categorías de la bandeja, por emoción. Las claves de texto vienen de la interfaz (Django). */
export const CATEGORIES: { id: string; label: string; stickers: StickerId[] }[] = [
  { id: "joy", label: "stickerJoy", stickers: ["vamos", "genial", "perfecto", "nuevo", "bienvenido"] },
  { id: "love", label: "stickerLove", stickers: ["gracias", "besitos", "delicioso"] },
  { id: "calm", label: "stickerCalm", stickers: ["relajate", "momento", "descanso"] },
  { id: "study", label: "stickerStudy", stickers: ["idea", "aprender", "trabajando", "descargando"] },
  { id: "alert", label: "stickerAlert", stickers: ["atencion", "advertencia", "duda", "error", "lo-siento"] },
];

/** Reacciones rápidas que se ofrecen primero sobre un mensaje. */
export const QUICK_REACTIONS: StickerId[] = ["genial", "gracias", "perfecto", "idea", "duda", "vamos"];

export const stickerLabel = (id: StickerId, lang: Lang) => STICKERS[id].label[lang];

// ---------- Respuestas del bot ----------

export interface BotSticker {
  sticker: StickerId;
  comment: Text;
}

/** Cuando el usuario envía un sticker, el bot contesta con otro que le haga juego. */
const REPLIES: Record<StickerId, BotSticker> = {
  vamos: { sticker: "perfecto", comment: { es: "¡Con todo! ¿Qué exploramos?", en: "All in! What shall we explore?", pt: "Com tudo! O que vamos explorar?" } },
  genial: { sticker: "perfecto", comment: { es: "¡Genial! ¿Seguimos?", en: "Great! Shall we go on?", pt: "Genial! Vamos continuar?" } },
  perfecto: { sticker: "genial", comment: { es: "¡Perfecto entonces!", en: "Perfect, then!", pt: "Perfeito, então!" } },
  nuevo: { sticker: "vamos", comment: { es: "¡Novedades! Me encantan.", en: "Something new! I love it.", pt: "Novidades! Adoro." } },
  bienvenido: { sticker: "bienvenido", comment: { es: "¡Hola! ¿Qué te gustaría explorar hoy?", en: "Hi! What would you like to explore today?", pt: "Olá! O que você gostaria de explorar hoje?" } },
  gracias: { sticker: "besitos", comment: { es: "¡A ti! Me alegra ayudar.", en: "Thank you! Happy to help.", pt: "Eu que agradeço! Fico feliz em ajudar." } },
  besitos: { sticker: "gracias", comment: { es: "¡Aww, gracias!", en: "Aww, thank you!", pt: "Own, obrigado!" } },
  delicioso: { sticker: "genial", comment: { es: "¡Qué rico! Guárdame una.", en: "Yum! Save me one.", pt: "Que delícia! Guarde uma para mim." } },
  relajate: { sticker: "descanso", comment: { es: "Un respiro nunca viene mal.", en: "A little break never hurts.", pt: "Uma pausa sempre faz bem." } },
  momento: { sticker: "relajate", comment: { es: "Sin prisa, aquí te espero.", en: "No rush, I'll be right here.", pt: "Sem pressa, estou aqui." } },
  descanso: { sticker: "relajate", comment: { es: "Descansa, aquí estaré.", en: "Rest up, I'll be here.", pt: "Descanse, estarei aqui." } },
  idea: { sticker: "genial", comment: { es: "¡Me encanta! Cuéntame tu idea.", en: "Love it! Tell me your idea.", pt: "Adorei! Conte sua ideia." } },
  aprender: { sticker: "idea", comment: { es: "¡A aprender juntos! Pregúntame lo que quieras.", en: "Let's learn together! Ask me anything.", pt: "Vamos aprender juntos! Pergunte o que quiser." } },
  trabajando: { sticker: "vamos", comment: { es: "¡Tú puedes! Si necesitas una fuente, pregúntame.", en: "You've got this! Ask me if you need a source.", pt: "Você consegue! Se precisar de uma fonte, pergunte." } },
  descargando: { sticker: "momento", comment: { es: "Tranquilo, aquí te espero.", en: "Take your time, I'll wait.", pt: "Tranquilo, eu espero." } },
  atencion: { sticker: "duda", comment: { es: "¿Qué pasó? Cuéntame.", en: "What happened? Tell me.", pt: "O que aconteceu? Me conte." } },
  advertencia: { sticker: "atencion", comment: { es: "¡Anotado! Voy con cuidado.", en: "Noted! I'll be careful.", pt: "Anotado! Vou com cuidado." } },
  duda: { sticker: "idea", comment: { es: "Pregunta sin miedo: busco en los documentos.", en: "Ask away: I'll search the documents.", pt: "Pergunte à vontade: eu busco nos documentos." } },
  error: { sticker: "lo-siento", comment: { es: "Uy… ¿me lo explicas otra vez?", en: "Oops… could you explain it again?", pt: "Ops… pode explicar de novo?" } },
  "lo-siento": { sticker: "besitos", comment: { es: "No pasa nada, ¡aquí estoy!", en: "No worries, I'm here!", pt: "Tudo bem, estou aqui!" } },
};

export const replyToSticker = (id: StickerId): BotSticker => REPLIES[id];

/** Sticker con que el bot acompaña su respuesta según lo que escribió el usuario. */
export const SENTIMENT_REPLIES: Record<"thanks" | "compliment" | "laugh", BotSticker> = {
  thanks: { sticker: "gracias", comment: { es: "¡Con gusto! Para eso estoy.", en: "My pleasure! That's what I'm here for.", pt: "Com prazer! É para isso que estou aqui." } },
  compliment: { sticker: "besitos", comment: { es: "¡Me sonrojas!", en: "You're making me blush!", pt: "Assim você me deixa sem graça!" } },
  laugh: { sticker: "genial", comment: { es: "¡Jeje! Me alegra que te diviertas.", en: "Hehe! Glad you're having fun.", pt: "Hehe! Que bom que está se divertindo." } },
};

/** Hitos: preguntas respondidas con evidencia en la conversación. */
export const MILESTONES: Record<number, BotSticker> = {
  3: { sticker: "vamos", comment: { es: "¡Ya van 3 preguntas con fuentes! Sigue explorando.", en: "That's 3 answers with sources! Keep exploring.", pt: "Já são 3 respostas com fontes! Continue explorando." } },
  10: { sticker: "nuevo", comment: { es: "¡10 preguntas! Eres todo un investigador.", en: "10 questions! You're a real researcher.", pt: "10 perguntas! Você é um verdadeiro pesquisador." } },
};
