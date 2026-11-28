// Lo que pasa cuando alguien usa un sticker, y cómo reacciona el bot por su cuenta.
import { activity } from "../lib/activity";
import { sentiment } from "../lib/sentiment";
import { MILESTONES, replyToSticker, SENTIMENT_REPLIES, STICKERS, type BotSticker, type StickerId } from "../lib/stickers";
import type { Lang, Mode } from "../lib/types";
import { stickerStore } from "./stickers";

const REPLY_DELAY = 950; // el bot «lee» el sticker antes de contestar
const AFTER_ANSWER = 700; // su sticker llega cuando la respuesta ya se asentó
const PIN_DELAY = 420;

function later(fn: () => void, ms: number) {
  const token = stickerStore.token;
  window.setTimeout(() => {
    if (token === stickerStore.token) fn(); // si cambió de conversación, no cae en la otra
  }, ms);
}

function botSays(reply: BotSticker, after: string | null, language: Lang) {
  stickerStore.add({ from: "bot", sticker: reply.sticker, after, comment: reply.comment[language] });
  const info = STICKERS[reply.sticker];
  activity.react(info.expression, info.cue);
}

/** El usuario envía un sticker: se estampa y el bot contesta con otro que le haga juego. */
export function sendSticker(sticker: StickerId, after: string | null, language: Lang) {
  stickerStore.add({ from: "user", sticker, after });
  activity.sound("stamp");
  later(() => botSays(replyToSticker(sticker), after, language), REPLY_DELAY);
}

/** Reacción propia sobre un mensaje: se pone o se quita, con su sonido. */
export function toggleReaction(target: string, sticker: StickerId) {
  if (stickerStore.toggle(target, sticker, "user")) {
    activity.sound("pop");
    const info = STICKERS[sticker];
    activity.react(info.expression, info.cue, 1100);
  }
}

interface Answer {
  userText: string;
  status: string;
  mode: Mode;
  citations: number;
  language: Lang;
  /** Claves del mensaje del usuario y de la respuesta. */
  userTarget: string;
  botTarget: string;
  /** Respuestas con evidencia en la conversación, contando esta. */
  answered: number;
  /** Número de pregunta en la conversación. */
  turn: number;
}

/** Tras cada respuesta, el bot puede contestar con un sticker y fijar una reacción. Nunca en cada turno. */
export function reactToAnswer(a: Answer) {
  const feel = sentiment(a.userText);
  // Si la risa ya tuvo una respuesta de charla, el texto basta; las gracias y los cumplidos sí llevan sticker.
  if (feel === "thanks" || feel === "compliment" || (feel === "laugh" && a.status !== "social")) {
    later(() => botSays(SENTIMENT_REPLIES[feel], a.botTarget, a.language), AFTER_ANSWER);
  } else if (a.status === "answer" && MILESTONES[a.answered]) {
    later(() => botSays(MILESTONES[a.answered]!, a.botTarget, a.language), AFTER_ANSWER);
  }

  let pin: StickerId | null = null;
  if (feel === "idea") pin = "idea";
  else if (a.turn - stickerStore.botTurn >= 3) {
    if (a.mode === "B" && a.status === "answer" && a.citations >= 2) pin = "perfecto"; // confirma un caso
    else if (a.mode === "C" && (a.status === "ambiguous" || a.status === "no_evidence")) pin = "duda"; // dilema sin salida
    else if (a.status === "answer" && a.citations >= 4) pin = "genial"; // pregunta que dio mucho
  }
  if (pin) {
    const sticker = pin;
    later(() => {
      stickerStore.pin(a.userTarget, sticker);
      stickerStore.botTurn = a.turn;
      activity.sound("pop");
    }, PIN_DELAY);
  }
}
