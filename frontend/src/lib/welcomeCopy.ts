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
