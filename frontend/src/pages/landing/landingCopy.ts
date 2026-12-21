// Textos de la landing (/inicio/) en los tres idiomas de la interfaz. Viven en el frontend, como los de la
// bienvenida (lib/welcomeCopy.ts), para no tocar las traducciones de Django.
import type { Lang } from "../../lib/types";
import { EXAMPLES } from "../../lib/welcomeCopy";

interface Item {
  title: string;
  text: string;
}

/** Fragmentos de la respuesta de ejemplo: texto y números de cita. */
type AnswerPart = string | number;

export interface LandingCopy {
  title: string;
  hero: { title: string; lead: string; cta: string; note: string; scroll: string };
  how: {
    title: string;
    steps: (documents: number) => Item[];
    demo: {
      label: string;
      question: string;
      answer: AnswerPart[];
      sources: { title: string; page: string; quote: string }[];
      caption: string;
      cite: (n: number) => string;
    };
  };
  modes: { title: string; lead: string; items: { name: string; text: string; example: string }[]; exampleLabel: string };
  can: { title: string; items: Item[]; note: string };
  cannot: { title: string; items: (documents: number, countries: string) => Item[] };
  end: { title: string; text: string; cta: string; register: string };
  foot: string;
  and: string;
}

// Las citas son textuales: los PDF están en español, así que el pasaje no se traduce (igual que en el visor).
const SOURCES = {
  chequeado: { title: "Política de uso de IA en Chequeado", quote: "Toda implementación de IA debe ser revisada, validada y editada antes de su publicación o difusión." },
  adepa: { title: "Guía para el uso de la IA en los medios argentinos", quote: "Transparentar y explicitar siempre el uso de IA en las producciones periodísticas, en cualquier etapa de su utilización." },
};

const example = (lang: Lang, mode: "A" | "B" | "C") => EXAMPLES.find((e) => e.mode === mode)?.text[lang] ?? "";

const es: LandingCopy = {
  title: "CriterIA: ética de la IA y el periodismo, con la fuente a la vista",
  hero: {
    title: "Dilemas éticos de la IA y el periodismo, con la fuente a la vista.",
    lead: "CriterIA es un asistente que te ayuda a comprender y analizar la ética de la inteligencia artificial, la comunicación y el periodismo. Responde solo con su biblioteca de normas y guías, y cita la página exacta de cada afirmación.",
    cta: "Empezar a usar CriterIA",
    note: "Sin registro: entras como invitado.",
    scroll: "Desliza para ver cómo funciona",
  },
  how: {
    title: "Cada respuesta te dice de dónde sale.",
    steps: (n) => [
      { title: "Preguntas", text: "Por escrito o en voz alta, en español, inglés o portugués." },
      {
        title: "Busca en su biblioteca",
        text: `Solo en ${n ? `los ${n} documentos` : "los documentos"} de su corpus: leyes, normas, guías y políticas de medios. Nunca en internet.`,
      },
      { title: "Responde con citas", text: "Cada afirmación lleva un número. Al pulsarlo se abre la página del PDF con el pasaje resaltado." },
      { title: "O te dice que no lo sabe", text: "Si los documentos no lo cubren, lo dice en lugar de inventar." },
    ],
    demo: {
      label: "Ejemplo de respuesta",
      question: "¿Puedo publicar una nota escrita con IA sin revisarla?",
      answer: [
        "No. La política de Chequeado exige que una persona revise, valide y edite todo lo hecho con IA antes de publicarlo",
        1,
        ", y la guía de ADEPA pide avisar siempre a la audiencia cuando se usó",
        2,
        ".",
      ],
      sources: [
        { ...SOURCES.chequeado, page: "pág. 3" },
        { ...SOURCES.adepa, page: "pág. 4" },
      ],
      caption: "Así se ve una respuesta. Pulsa un número para ver su fuente.",
      cite: (n) => `Ver la fuente ${n}`,
    },
  },
  modes: {
    title: "Tres maneras de preguntar",
    lead: "Elige un modo antes de escribir. Puedes cambiarlo cuando quieras.",
    exampleLabel: "Pregunta de ejemplo",
    items: [
      { name: "Conceptos", text: "Define un término o un principio y explica sus puntos clave.", example: example("es", "A") },
      { name: "Casos", text: "Reúne casos documentados, con su resumen y el aspecto ético en juego.", example: example("es", "B") },
      { name: "Dilemas", text: "Muestra los principios en tensión, las alternativas y sus consecuencias. La decisión es tuya.", example: example("es", "C") },
    ],
  },
  can: {
    title: "También conversa, dibuja y cita.",
    items: [
      { title: "Conversa en voz alta.", text: "En el modo voz le hablas y te responde con su propia voz, en tu idioma." },
      { title: "Te lee la respuesta.", text: "Cualquier respuesta con fuentes se puede escuchar." },
      { title: "La convierte en imagen.", text: "Infografía, mapa conceptual, diagrama de Ishikawa o cuadro comparativo, con sus fuentes." },
      { title: "Te arma la cita.", text: "En APA 7, Chicago, MLA, BibTeX o RIS, lista para tu bibliografía." },
    ],
    note: "El modo voz, el audio y las imágenes necesitan una cuenta.",
  },
  cannot: {
    title: "Lo que no hace",
    items: (n, countries) => [
      {
        title: "No busca en internet.",
        text: n ? `Solo conoce su biblioteca: ${n} documentos${countries ? ` de ${countries}` : ""}.` : "Solo conoce los documentos de su biblioteca.",
      },
      { title: "No decide por ti.", text: "Te da elementos para pensar. No reemplaza la asesoría jurídica ni el criterio de tu medio." },
      { title: "No saca tus datos del servidor.", text: "El modelo, la búsqueda y la voz funcionan en el servidor del proyecto. Como invitado, tu conversación no se guarda." },
      { title: "No es infalible.", text: "Puede equivocarse. Revisa siempre la fuente." },
    ],
  },
  end: {
    title: "Haz tu primera pregunta.",
    text: "Entra como invitado, sin registrarte. Con una cuenta guardas tu historial y usas el modo voz.",
    cta: "Empezar a usar CriterIA",
    register: "Crear una cuenta",
  },
  foot: "CriterIA es un proyecto del Reto 2026 de la UTPL.",
  and: " y ",
};

const en: LandingCopy = {
  title: "CriterIA: AI and journalism ethics, with the source in plain view",
  hero: {
    title: "Ethical dilemmas in AI and journalism, with the source in plain view.",
    lead: "CriterIA is an assistant that helps you understand and analyze the ethics of artificial intelligence, communication and journalism. It answers only from its library of laws and guidelines, and cites the exact page behind every claim.",
    cta: "Start using CriterIA",
    note: "No sign-up: you continue as a guest.",
    scroll: "Scroll to see how it works",
  },
  how: {
    title: "Every answer tells you where it comes from.",
    steps: (n) => [
      { title: "You ask", text: "In writing or out loud, in Spanish, English or Portuguese." },
      {
        title: "It searches its library",
        text: `Only the ${n ? `${n} documents` : "documents"} in its corpus: laws, regulations, guidelines and newsroom policies. Never the internet.`,
      },
      { title: "It answers with citations", text: "Every claim carries a number. Tap it to open the PDF page with the passage highlighted." },
      { title: "Or it tells you it doesn't know", text: "If the documents don't cover it, it says so instead of making something up." },
    ],
    demo: {
      label: "Sample answer",
      question: "Can I publish an AI-written story without reviewing it?",
      answer: [
        "No. Chequeado's policy requires a person to review, validate and edit anything made with AI before it is published",
        1,
        ", and ADEPA's guide asks newsrooms to always tell their audience when AI was used",
        2,
        ".",
      ],
      sources: [
        { ...SOURCES.chequeado, page: "p. 3" },
        { ...SOURCES.adepa, page: "p. 4" },
      ],
      caption: "This is what an answer looks like. Tap a number to see its source.",
      cite: (n) => `See source ${n}`,
    },
  },
  modes: {
    title: "Three ways to ask",
    lead: "Pick a mode before you type. You can switch at any time.",
    exampleLabel: "Sample question",
    items: [
      { name: "Concepts", text: "Defines a term or principle and explains its key points.", example: example("en", "A") },
      { name: "Cases", text: "Gathers documented cases, with a summary and the ethical issue at stake.", example: example("en", "B") },
      { name: "Dilemmas", text: "Lays out the principles in tension, the alternatives and their consequences. The decision is yours.", example: example("en", "C") },
    ],
  },
  can: {
    title: "It also talks, draws and cites.",
    items: [
      { title: "Talk out loud.", text: "In voice mode you speak and it replies in its own voice, in your language." },
      { title: "Listen to answers.", text: "Any answer with sources can be read aloud." },
      { title: "Turn it into a visual.", text: "Infographic, concept map, Ishikawa diagram or comparison table, with its sources." },
      { title: "Get the citation.", text: "In APA 7, Chicago, MLA, BibTeX or RIS, ready for your bibliography." },
    ],
    note: "Voice mode, audio and visuals need an account.",
  },
  cannot: {
    title: "What it doesn't do",
    items: (n, countries) => [
      {
        title: "It doesn't search the internet.",
        text: n ? `It only knows its library: ${n} documents${countries ? ` from ${countries}` : ""}.` : "It only knows the documents in its library.",
      },
      { title: "It doesn't decide for you.", text: "It gives you elements to think with. It doesn't replace legal advice or your newsroom's judgment." },
      { title: "It doesn't send your data elsewhere.", text: "The model, the search and the voice run on the project's server. As a guest, your conversation isn't saved." },
      { title: "It isn't infallible.", text: "It can be wrong. Always check the source." },
    ],
  },
  end: {
    title: "Ask your first question.",
    text: "Continue as a guest, no sign-up needed. With an account you keep your history and can use voice mode.",
    cta: "Start using CriterIA",
    register: "Create an account",
  },
  foot: "CriterIA is a project for the Reto 2026 challenge at UTPL.",
  and: " and ",
};

const pt: LandingCopy = {
  title: "CriterIA: ética da IA e do jornalismo, com a fonte à vista",
  hero: {
    title: "Dilemas éticos da IA e do jornalismo, com a fonte à vista.",
    lead: "O CriterIA é um assistente que ajuda você a compreender e analisar a ética da inteligência artificial, da comunicação e do jornalismo. Responde apenas com sua biblioteca de normas e guias e cita a página exata de cada afirmação.",
    cta: "Começar a usar o CriterIA",
    note: "Sem cadastro: você entra como convidado.",
    scroll: "Role para ver como funciona",
  },
  how: {
    title: "Cada resposta mostra de onde vem.",
    steps: (n) => [
      { title: "Você pergunta", text: "Por escrito ou em voz alta, em espanhol, inglês ou português." },
      {
        title: "Busca na sua biblioteca",
        text: `Apenas ${n ? `nos ${n} documentos` : "nos documentos"} do seu corpus: leis, normas, guias e políticas de veículos. Nunca na internet.`,
      },
      { title: "Responde com citações", text: "Cada afirmação leva um número. Ao tocá-lo, abre-se a página do PDF com o trecho destacado." },
      { title: "Ou diz que não sabe", text: "Se os documentos não cobrem o tema, ele diz isso em vez de inventar." },
    ],
    demo: {
      label: "Exemplo de resposta",
      question: "Posso publicar uma matéria escrita com IA sem revisá-la?",
      answer: [
        "Não. A política do Chequeado exige que uma pessoa revise, valide e edite tudo o que for feito com IA antes da publicação",
        1,
        ", e o guia da ADEPA pede avisar sempre o público quando a IA foi usada",
        2,
        ".",
      ],
      sources: [
        { ...SOURCES.chequeado, page: "p. 3" },
        { ...SOURCES.adepa, page: "p. 4" },
      ],
      caption: "É assim que uma resposta aparece. Toque em um número para ver a fonte.",
      cite: (n) => `Ver a fonte ${n}`,
    },
  },
  modes: {
    title: "Três maneiras de perguntar",
    lead: "Escolha um modo antes de escrever. Você pode mudá-lo quando quiser.",
    exampleLabel: "Pergunta de exemplo",
    items: [
      { name: "Conceitos", text: "Define um termo ou princípio e explica seus pontos-chave.", example: example("pt", "A") },
      { name: "Casos", text: "Reúne casos documentados, com resumo e o aspecto ético em jogo.", example: example("pt", "B") },
      { name: "Dilemas", text: "Mostra os princípios em tensão, as alternativas e suas consequências. A decisão é sua.", example: example("pt", "C") },
    ],
  },
  can: {
    title: "Também conversa, desenha e cita.",
    items: [
      { title: "Converse em voz alta.", text: "No modo voz você fala e ele responde com a própria voz, no seu idioma." },
      { title: "Ouça as respostas.", text: "Qualquer resposta com fontes pode ser lida em voz alta." },
      { title: "Transforme em imagem.", text: "Infográfico, mapa conceitual, diagrama de Ishikawa ou quadro comparativo, com as fontes." },
      { title: "Gere a citação.", text: "Em APA 7, Chicago, MLA, BibTeX ou RIS, pronta para a sua bibliografia." },
    ],
    note: "O modo voz, o áudio e as imagens exigem uma conta.",
  },
  cannot: {
    title: "O que ele não faz",
    items: (n, countries) => [
      {
        title: "Não busca na internet.",
        text: n ? `Só conhece sua biblioteca: ${n} documentos${countries ? ` de ${countries}` : ""}.` : "Só conhece os documentos da sua biblioteca.",
      },
      { title: "Não decide por você.", text: "Dá elementos para pensar. Não substitui a assessoria jurídica nem o critério do seu veículo." },
      { title: "Não envia seus dados para fora.", text: "O modelo, a busca e a voz funcionam no servidor do projeto. Como convidado, sua conversa não é salva." },
      { title: "Não é infalível.", text: "Pode errar. Confira sempre a fonte." },
    ],
  },
  end: {
    title: "Faça sua primeira pergunta.",
    text: "Entre como convidado, sem cadastro. Com uma conta você guarda seu histórico e usa o modo voz.",
    cta: "Começar a usar o CriterIA",
    register: "Criar uma conta",
  },
  foot: "O CriterIA é um projeto do Reto 2026 da UTPL.",
  and: " e ",
};

export const LANDING: Record<Lang, LandingCopy> = { es, en, pt };
