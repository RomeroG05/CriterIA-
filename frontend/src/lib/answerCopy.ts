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
