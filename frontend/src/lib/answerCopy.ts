// Textos de las fuentes, la vista lado a lado y el aviso bajo el compositor. Como los de la bienvenida
// (welcomeCopy.ts), viven en la interfaz.
import type { Lang } from "./types";

type Text = Record<Lang, string>;

export const SOURCES_VIEW: Record<"list" | "compare" | "label", Text> = {
  label: { es: "Cómo ver las fuentes", en: "How to view the sources", pt: "Como ver as fontes" },
  list: { es: "Lista", en: "List", pt: "Lista" },
  compare: { es: "Lado a lado", en: "Side by side", pt: "Lado a lado" },
};

export const COMPARE_CAPTION: Text = {
  es: "Qué dice cada documento en esta respuesta",
  en: "What each document says in this answer",
  pt: "O que cada documento diz nesta resposta",
};

export const DOCUMENTS: Record<Lang, (n: number) => string> = {
  es: (n) => (n === 1 ? "1 documento" : `${n} documentos`),
  en: (n) => (n === 1 ? "1 document" : `${n} documents`),
  pt: (n) => (n === 1 ? "1 documento" : `${n} documentos`),
};

/** Aviso permanente bajo el compositor: qué es, de dónde responde, hasta cuándo está al día y qué no sustituye
 * (rúbrica 9.2). `date` llega ya escrita en el idioma de la interfaz; vacía si no se conoce. */
export const NOTICE: Record<Lang, (documents: number, date: string) => string> = {
  es: (n, date) =>
    `Sistema automatizado: responde solo con ${n} documentos${date ? ` (actualizados el ${date})` : ""} y puede equivocarse. No sustituye la asesoría jurídica ni profesional.`,
  en: (n, date) =>
    `Automated system: it answers only from ${n} documents${date ? ` (updated ${date})` : ""} and can be wrong. It does not replace legal or professional advice.`,
  pt: (n, date) =>
    `Sistema automatizado: responde apenas com ${n} documentos${date ? ` (atualizados em ${date})` : ""} e pode errar. Não substitui a assessoria jurídica nem profissional.`,
};

export const NOTICE_LINK: Text = { es: "Límites y privacidad", en: "Limits and privacy", pt: "Limites e privacidade" };

/** Errores de la interfaz que el servidor no conoce (portapapeles, visor, corte a mitad de respuesta). */
export const UI_ERRORS: Record<"copy" | "source" | "cut" | "cutOffline", Text> = {
  copy: {
    es: "No se pudo copiar. Selecciona el texto y cópialo a mano.",
    en: "Couldn't copy. Select the text and copy it manually.",
    pt: "Não foi possível copiar. Selecione o texto e copie manualmente.",
  },
  source: {
    es: "No se pudo abrir esa fuente. Inténtalo de nuevo.",
    en: "Couldn't open that source. Please try again.",
    pt: "Não foi possível abrir essa fonte. Tente novamente.",
  },
  cut: {
    es: "La respuesta se cortó antes de terminar. Lo que llegó queda a la vista; puedes volver a preguntar.",
    en: "The answer was cut off before it finished. What arrived stays on screen; you can ask again.",
    pt: "A resposta foi interrompida antes de terminar. O que chegou continua na tela; você pode perguntar de novo.",
  },
  cutOffline: {
    es: "Se perdió la conexión y la respuesta quedó incompleta. Revisa tu red y vuelve a preguntar.",
    en: "The connection dropped and the answer is incomplete. Check your network and ask again.",
    pt: "A conexão caiu e a resposta ficou incompleta. Verifique sua rede e pergunte de novo.",
  },
};
