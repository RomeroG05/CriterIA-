// Textos de la bienvenida. Viven aquí, en la interfaz, para no tocar el backend: Django sigue entregando
// el resto de los textos traducidos.
import type { Lang, Mode } from "./types";

type Text = Record<Lang, string>;

/** Título y entrada de la bienvenida: dicen qué hace la herramienta, sin saludo (DESIGN.md › Voz). */
export const TITLE: Text = {
  es: "Consulta la ética de la IA en el periodismo",
  en: "Ask about the ethics of AI in journalism",
  pt: "Consulte a ética da IA no jornalismo",
};
export const LEAD: Record<Lang, (documents: number) => string> = {
  es: (n) => `Responde solo con los ${n} documentos de su biblioteca y cita la página exacta de cada afirmación.`,
  en: (n) => `It answers only from the ${n} documents in its library and cites the exact page behind every claim.`,
  pt: (n) => `Responde apenas com os ${n} documentos de sua biblioteca e cita a página exata de cada afirmação.`,
};

/** Qué hace cada modo: se lee bajo el compositor, para el modo elegido. */
export const MODE_HINT: Record<Mode, Text> = {
  A: {
    es: "Consulta conceptos, definiciones y principios éticos, con su fuente en los PDF.",
    en: "Look up concepts, definitions and ethical principles, with their source in the PDFs.",
    pt: "Consulte conceitos, definições e princípios éticos, com a fonte nos PDF.",
  },
  B: {
    es: "Encuentra casos reales documentados, con resumen y fuente.",
    en: "Find real, documented cases, with a summary and source.",
    pt: "Encontre casos reais documentados, com resumo e fonte.",
  },
  C: {
    es: "Analiza un dilema ético: contrasta alternativas y evalúa sus consecuencias.",
    en: "Analyze an ethical dilemma: weigh alternatives and assess their consequences.",
    pt: "Analise um dilema ético: compare alternativas e avalie suas consequências.",
  },
};

/** Preguntas de ejemplo de la bienvenida, una por modo: todas tienen respuesta en el corpus actual
 * (comprobadas con `python manage.py evaluar_rubrica`). Al pulsarlas se envían en su modo. */
export const EXAMPLES_LABEL: Text = { es: "Por ejemplo", en: "For example", pt: "Por exemplo" };
/** Encabezado de las tres tarjetas de modo (como en la landing). */
export const MODES_LABEL: Text = { es: "Tres maneras de preguntar", en: "Three ways to ask", pt: "Três maneiras de perguntar" };
export const EXAMPLES: { mode: Mode; text: Text }[] = [
  {
    mode: "A",
    text: {
      es: "¿Qué dice el artículo 14 de la Constitución sobre la prensa?",
      en: "What does article 14 of the Argentine Constitution say about the press?",
      pt: "O que diz o artigo 14 da Constituição argentina sobre a imprensa?",
    },
  },
  {
    mode: "B",
    text: {
      es: "¿Cómo están usando la IA las redacciones argentinas?",
      en: "How are Argentine newsrooms using AI?",
      pt: "Como as redações argentinas estão usando a IA?",
    },
  },
  {
    mode: "C",
    text: {
      es: "¿Debe un medio avisar siempre que un texto se escribió con IA?",
      en: "Should a news outlet always disclose that a text was written with AI?",
      pt: "Um veículo deve sempre avisar que um texto foi escrito com IA?",
    },
  },
];
