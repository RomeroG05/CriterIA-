// Estructura visual de las respuestas de Dilemas. El modelo escribe Markdown con cuatro apartados fijos
// (chat/prompts.py); aquí cada apartado se vuelve un bloque reconocible: los principios en tensión como etiquetas
// enfrentadas, cada alternativa en su propio bloque y los vacíos de evidencia como advertencia aparte.
// Solo se reordena lo que el modelo escribió: no se añade ni se quita texto.

/** «framework»: el marco de referencia que añade chat/texts.py (FRAMEWORK_HEADING) con el tipo y país de cada fuente. */
export type SectionKind = "dilemma" | "principles" | "alternatives" | "gaps" | "framework";

/** Encabezados de chat/prompts.py (_HEADINGS["C"]) en los tres idiomas, en minúsculas. */
const HEADINGS: Record<string, SectionKind> = {
  dilema: "dilemma",
  dilemma: "dilemma",
  "principios en tensión": "principles",
  "principles in tension": "principles",
  "princípios em tensão": "principles",
  "alternativas y consecuencias": "alternatives",
  "alternatives and consequences": "alternatives",
  "alternativas e consequências": "alternatives",
  "vacíos de evidencia": "gaps",
  "evidence gaps": "gaps",
  "lacunas de evidência": "gaps",
  "marco de referencia": "framework",
  "reference framework": "framework",
  "marco de referência": "framework",
};

const HEADING = /^H[1-4]$/;
const CITES = /\s*\[\d{1,2}\]/g;
const NAME_MAX = 48;

export const sectionOf = (heading: string): SectionKind | undefined => HEADINGS[heading.trim().replace(/:$/, "").toLowerCase()];

const kindOf = (el: Element): SectionKind | undefined =>
  HEADING.test(el.tagName) ? sectionOf(el.textContent ?? "") : undefined;

/** Nombre de un principio: lo que va en negrita al inicio, o lo que precede a «:» o a una raya. */
function principleName(item: Element): string | null {
  const first = item.firstElementChild;
  const lead = first?.tagName === "P" ? first.firstElementChild : first;
  const text = (item.textContent ?? "").trim();
  let name = "";
  if (lead?.tagName === "STRONG" && text.startsWith((lead.textContent ?? "").trim())) name = lead.textContent ?? "";
  else name = text.split(/:|\s[—–-]\s/)[0] ?? "";
  name = name.replace(CITES, "").replace(/[:.\s]+$/, "").trim();
  return name && name.length <= NAME_MAX && name !== text ? name : null;
}

/** «A ⇄ B»: los principios en tensión, encima de su explicación. Decorativo para lectores de pantalla (la lista
 * de debajo dice lo mismo con sus razones). */
function tensionBar(section: Element) {
  const list = section.querySelector(":scope > ul, :scope > ol");
  const names = list ? Array.from(list.children, principleName) : [];
  if (names.length < 2 || names.some((name) => !name)) return;
  const bar = document.createElement("div");
  bar.className = "tension";
  bar.setAttribute("aria-hidden", "true");
  names.forEach((name, index) => {
    if (index) {
      const between = document.createElement("span");
      between.className = "tension-x";
      between.textContent = "⇄";
      bar.append(between);
    }
    const chip = document.createElement("span");
    chip.className = "tension-chip";
    chip.textContent = name!;
    bar.append(chip);
  });
  section.querySelector(":scope > h1, :scope > h2, :scope > h3, :scope > h4")?.after(bar);
}

/** El nombre de la alternativa va en su propia línea: sobran los «:» o la raya que lo separaban del texto, estén
 * dentro de la negrita («**Avisar:**») o justo después («**Avisar**: …»). */
function tidyTitle(alt: HTMLElement) {
  const title = alt.firstChild;
  if (title?.nodeName !== "STRONG") return;
  const last = title.lastChild;
  if (last?.nodeType === Node.TEXT_NODE) last.nodeValue = (last.nodeValue ?? "").replace(/\s*[:—–]\s*$/, "");
  const next = title.nextSibling;
  if (next?.nodeType === Node.TEXT_NODE) next.nodeValue = (next.nodeValue ?? "").replace(/^\s*[:.—–-]?\s*/, "");
}

/** Cada alternativa en su bloque. El modelo a veces las escribe como lista y a veces seguidas en un párrafo, cada
 * una abierta por su nombre en negrita: en ese caso el párrafo se corta antes de cada negrita. */
function alternativeBlocks(section: Element) {
  const blocks: HTMLElement[] = [];
  const block = () => {
    const el = document.createElement("div");
    el.className = "alt";
    blocks.push(el);
    return el;
  };
  const sources = Array.from(section.children).filter((el) => !HEADING.test(el.tagName));
  for (const el of sources) {
    if (el.tagName === "UL" || el.tagName === "OL") {
      for (const item of Array.from(el.children)) {
        const alt = block();
        const only = item.children.length === 1 && item.firstElementChild?.tagName === "P" ? item.firstElementChild : item;
        alt.append(...Array.from(only.childNodes));
      }
    } else if (el.tagName === "P" && el.querySelector(":scope > strong")) {
      let current: HTMLElement | null = null;
      for (const node of Array.from(el.childNodes)) {
        if (node.nodeName === "STRONG") current = block();
        else if (!current) {
          if (!(node.textContent ?? "").trim()) continue;
          const intro = document.createElement("p"); // frase introductoria antes de la primera alternativa
          blocks.push(intro);
          current = intro;
        }
        current.append(node);
      }
    } else {
      blocks.push(el as HTMLElement);
    }
    el.remove();
  }
  for (const alt of blocks) if (alt.className === "alt") tidyTitle(alt);
  let wrap: HTMLElement | null = null; // alternativas seguidas comparten contenedor; otro bloque lo cierra
  for (const el of blocks) {
    if (el.className !== "alt") {
      wrap = null;
      section.append(el);
      continue;
    }
    if (!wrap) {
      wrap = document.createElement("div");
      wrap.className = "alts";
      section.append(wrap);
    }
    wrap.append(el);
  }
}

/** Agrupa cada apartado conocido con su encabezado en una <section data-sec>. Si la respuesta no tiene ninguno
 * (modos Aprende y Explora, charla), no cambia nada. `complete`: la respuesta terminó de llegar. `situated`: las
 * fuentes ya traen tipo, país y organismo (las tarjetas de Fuentes los muestran), así que el marco de referencia, que
 * repetía los documentos y sus números al final, no se muestra; sigue en el texto que se copia o se exporta. */
export function structureAnswer(root: HTMLElement, complete: boolean, situated = false) {
  const children = Array.from(root.children);
  if (!children.some(kindOf)) return;
  let section: HTMLElement | null = null;
  for (const el of children) {
    const kind = kindOf(el);
    if (kind) {
      section = document.createElement("section");
      section.className = "md-sec";
      section.dataset.sec = kind;
      el.before(section);
    } else if (HEADING.test(el.tagName)) {
      section = null;
    }
    section?.append(el);
  }
  root.querySelectorAll<HTMLElement>(":scope > .md-sec").forEach((sec) => {
    if (sec.dataset.sec === "framework" && situated) sec.remove();
    if (sec.dataset.sec === "alternatives") alternativeBlocks(sec);
    if (sec.dataset.sec === "principles" && complete) tensionBar(sec);
  });
}
