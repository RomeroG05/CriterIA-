// Markdown de las respuestas: marked + DOMPurify, con las citas [n] convertidas en botones que abren su fuente.
// `morph` actualiza el DOM existente en lugar de reemplazarlo: durante el streaming solo se añaden nodos nuevos,
// así lo ya leído no parpadea y lo que llega puede entrar con su animación.
import DOMPurify from "dompurify";
import { Marked } from "marked";
import { structureAnswer } from "./answerLayout";
import type { Citation } from "./types";

const marked = new Marked({ gfm: true, breaks: false, async: false });
const CITE = /\[(\d{1,2})\]/;
const CITE_SPLIT = /(\[\d{1,2}\])/;
const FRESH = "is-fresh";

function linkCitations(root: HTMLElement, citations: Citation[], pageLabel: string) {
  const byNumber = new Map(citations.map((c) => [c.number, c]));
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes: Text[] = [];
  while (walker.nextNode()) {
    const node = walker.currentNode as Text;
    if (CITE.test(node.nodeValue ?? "") && !node.parentElement?.closest("code")) nodes.push(node);
  }
  for (const node of nodes) {
    const fragment = document.createDocumentFragment();
    for (const part of (node.nodeValue ?? "").split(CITE_SPLIT)) {
      const match = part.match(/^\[(\d{1,2})\]$/);
      const citation = match ? byNumber.get(Number(match[1])) : undefined;
      if (!match || !citation) {
        if (part) fragment.append(part);
        continue;
      }
      const ref = document.createElement(citation.chunk_id ? "button" : "span");
      ref.className = "cite-ref";
      ref.textContent = match[1]!;
      ref.dataset.n = match[1]!;
      if (citation.chunk_id) {
        const where = [citation.title, citation.section, `${pageLabel} ${citation.page}`].filter(Boolean).join(", ");
        (ref as HTMLButtonElement).type = "button";
        ref.dataset.chunk = String(citation.chunk_id);
        ref.title = where;
        ref.setAttribute("aria-label", `${match[1]}: ${where}`);
      }
      fragment.append(ref);
    }
    node.replaceWith(fragment);
  }
}

export interface MarkdownLabels {
  page: string;
  copy: string;
  code: string;
  showAll: string;
}

const COPY_ICON =
  '<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="14" height="14" x="8" y="8" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>';
const CHECK_ICON =
  '<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>';
const LONG_CODE = 14; // líneas a partir de las cuales el bloque se muestra plegado

/** Cada bloque de código lleva encabezado (lenguaje + copiar) y, si es largo, un botón para desplegarlo. */
function decorateCode(root: HTMLElement, labels: MarkdownLabels) {
  root.querySelectorAll("pre").forEach((pre) => {
    const code = pre.querySelector("code");
    const language = code?.className.match(/language-([\w+-]+)/)?.[1] ?? labels.code;
    const lines = (pre.textContent ?? "").split("\n").length;
    const block = document.createElement("div");
    block.className = "code-block";
    const head = document.createElement("div");
    head.className = "code-head";
    const name = document.createElement("span");
    name.className = "code-lang";
    name.textContent = language;
    const copy = document.createElement("button");
    copy.type = "button";
    copy.className = "code-copy";
    copy.title = labels.copy;
    copy.setAttribute("aria-label", labels.copy);
    copy.innerHTML = `<span class="swap" data-on="a">${COPY_ICON}${CHECK_ICON}</span>`;
    head.append(name, copy);
    pre.replaceWith(block);
    block.append(head, pre);
    if (lines > LONG_CODE) {
      block.dataset.collapsible = "";
      const expand = document.createElement("button");
      expand.type = "button";
      expand.className = "code-expand";
      expand.setAttribute("aria-expanded", "false");
      expand.textContent = labels.showAll;
      block.append(expand);
    }
  });
}

/** `complete`: la respuesta terminó de llegar (lo que depende del texto entero, como las etiquetas de los principios
 * en tensión, espera a tenerlo). */
export function renderMarkdown(text: string, citations: Citation[], labels: MarkdownLabels, complete = true): HTMLElement {
  const holder = document.createElement("div");
  holder.innerHTML = DOMPurify.sanitize(marked.parse(text) as string, { USE_PROFILES: { html: true } });
  holder.querySelectorAll("a[href]").forEach((a) => {
    a.setAttribute("target", "_blank");
    a.setAttribute("rel", "noopener noreferrer");
  });
  structureAnswer(holder, complete, citations.length > 0 && citations.every((c) => c.kind || c.country));
  linkCitations(holder, citations, labels.page);
  decorateCode(holder, labels);
  return holder;
}

function syncAttributes(current: Element, next: Element) {
  for (const { name } of Array.from(current.attributes)) {
    if (!next.hasAttribute(name)) current.removeAttribute(name);
  }
  for (const { name, value } of Array.from(next.attributes)) {
    if (name === "class" && current.classList.contains(FRESH)) {
      const merged = `${value} ${FRESH}`.trim();
      if (current.getAttribute("class") !== merged) current.setAttribute("class", merged);
    } else if (current.getAttribute(name) !== value) {
      current.setAttribute(name, value);
    }
  }
}

function markFresh(node: Node, animate: boolean) {
  if (!animate || !(node instanceof HTMLElement)) return;
  node.classList.add(FRESH);
  node.addEventListener("animationend", () => node.classList.remove(FRESH), { once: true });
}

/** Lleva `target` a tener los hijos de `next`, tocando solo lo que cambió. */
export function morph(target: Element, next: Element, animate: boolean) {
  const current = target.childNodes;
  const wanted = Array.from(next.childNodes);
  wanted.forEach((node, index) => {
    const existing = current[index];
    if (!existing) {
      const clone = node.cloneNode(true);
      target.appendChild(clone);
      markFresh(clone, animate);
      return;
    }
    const sameKind =
      existing.nodeType === node.nodeType &&
      (existing.nodeType !== Node.ELEMENT_NODE || (existing as Element).tagName === (node as Element).tagName);
    if (!sameKind) {
      const clone = node.cloneNode(true);
      target.replaceChild(clone, existing);
      markFresh(clone, animate);
      return;
    }
    if (existing.nodeType === Node.TEXT_NODE) {
      if (existing.nodeValue !== node.nodeValue) existing.nodeValue = node.nodeValue;
      return;
    }
    if (existing.nodeType === Node.ELEMENT_NODE) {
      syncAttributes(existing as Element, node as Element);
      morph(existing as Element, node as Element, animate);
    }
  });
  while (current.length > wanted.length) target.removeChild(target.lastChild!);
}

/** Texto para copiar o leer: sin los números de cita. */
export const withoutCitations = (text: string) => text.replace(/[ \t]*\[\d{1,2}\]/g, "").replace(/[ \t]+([.,;:!?])/g, "$1").trim();

/** Para copiar en una nota o un informe: el texto con sus marcas [n] y, al final, la lista de fuentes
 * («[1] Título, Art. 14, p. 3.»), una por número citado, en orden. */
export function withSources(text: string, citations: Citation[], heading: string, page: string): string {
  const body = text.trim();
  const seen = new Set<number>();
  const lines = [...citations]
    .sort((a, b) => a.number - b.number)
    .filter((c) => !seen.has(c.number) && seen.add(c.number))
    .map((c) => `[${c.number}] ${[c.title, c.section, `${page} ${c.page}`].filter(Boolean).join(", ")}.`);
  return lines.length ? `${body}\n\n${heading}:\n${lines.join("\n")}` : body;
}
