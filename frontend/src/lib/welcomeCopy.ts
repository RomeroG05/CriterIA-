// Textos de la bienvenida editorial. Viven aquí, en la interfaz, para no tocar el backend: Django sigue entregando
// el resto de los textos traducidos.
import type { Lang, Mode } from "./types";

type Text = Record<Lang, string>;

export const HELLO: Text = { es: "¡Hola, soy CriterIA!", en: "Hi, I'm CriterIA!", pt: "Olá, sou o CriterIA!" };

export const CARDS: { mode: Mode; kind: "learn" | "explore" | "reflect"; title: Text; text: Text }[] = [
  {
    mode: "A",
    kind: "learn",
    title: { es: "Aprende", en: "Learn", pt: "Aprenda" },
    text: {
      es: "Consulta conceptos, definiciones y principios éticos, con su fuente en los PDF.",
      en: "Look up concepts, definitions and ethical principles, with their source in the PDFs.",
      pt: "Consulte conceitos, definições e princípios éticos, com a fonte nos PDF.",
    },
  },
  {
    mode: "B",
    kind: "explore",
    title: { es: "Explora", en: "Explore", pt: "Explore" },
    text: {
      es: "Descubre casos reales documentados, con resumen y fuente.",
      en: "Discover real, documented cases, with a summary and source.",
      pt: "Descubra casos reais documentados, com resumo e fonte.",
    },
  },
  {
    mode: "C",
    kind: "reflect",
    title: { es: "Reflexiona", en: "Reflect", pt: "Reflita" },
    text: {
      es: "Analiza dilemas éticos, contrasta alternativas y evalúa sus consecuencias.",
      en: "Analyze ethical dilemmas, weigh alternatives and assess their consequences.",
      pt: "Analise dilemas éticos, compare alternativas e avalie suas consequências.",
    },
  },
];

/** Preguntas de ejemplo de la bienvenida, una por modo: todas tienen respuesta en el corpus actual
 * (comprobadas con `python manage.py evaluar_rubrica`). Al pulsarlas se envían en su modo. */
export const EXAMPLES_LABEL: Text = { es: "Prueba con una pregunta", en: "Try a question", pt: "Experimente uma pergunta" };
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

/** Aviso de transparencia bajo los ejemplos: naturaleza automatizada, límites y fecha del corpus (criterio 9.2). */
export const NOTICE: Record<Lang, (documents: number, date: string) => string> = {
  es: (n, date) =>
    `CriterIA es un sistema automatizado de IA: responde solo con los ${n} documentos del corpus${date ? ` (actualizado el ${date})` : ""}, puede equivocarse y no sustituye la asesoría jurídica o profesional.`,
  en: (n, date) =>
    `CriterIA is an automated AI system: it answers only from the ${n} corpus documents${date ? ` (updated ${date})` : ""}, can be wrong and does not replace legal or professional advice.`,
  pt: (n, date) =>
    `CriterIA é um sistema automatizado de IA: responde apenas com os ${n} documentos do corpus${date ? ` (atualizado em ${date})` : ""}, pode errar e não substitui a assessoria jurídica ou profissional.`,
};
export const NOTICE_LINK: Text = { es: "Privacidad y límites", en: "Privacy and limits", pt: "Privacidade e limites" };
