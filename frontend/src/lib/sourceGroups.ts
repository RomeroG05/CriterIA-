// Fuentes de una respuesta agrupadas por documento, y qué afirma la respuesta con cada uno (la vista lado a lado).
// Todo sale de la respuesta y de sus citas: no se pide nada al modelo.
import { sectionOf } from "./answerLayout";
import type { Citation } from "./types";

/** Familia de un tipo de documento: da el color del lomo en la interfaz. */
export type Family = "norma" | "pauta" | "estudio" | "otro";
const FAMILY: Record<string, Family> = {
  constitucion: "norma",
  ley: "norma",
  norma: "norma",
  compilacion: "norma",
  politica: "pauta",
  guia: "pauta",
  informe: "estudio",
};

export interface DocumentGroup {
  key: string;
  title: string;
  kind: string;
  family: Family;
  country: string;
  publisher: string;
  citations: Citation[];
}

const keyOf = (c: Citation) => c.document || c.title;

/** Un grupo por documento, en el orden en que aparece cada uno; dentro, las citas por número. */
export function groupByDocument(citations: Citation[]): DocumentGroup[] {
  const groups = new Map<string, DocumentGroup>();
  for (const c of [...citations].sort((a, b) => a.number - b.number)) {
    const key = keyOf(c);
    let group = groups.get(key);
    if (!group) {
      group = {
        key,
        title: c.title,
        kind: c.kind ?? "",
        family: FAMILY[c.kind_code ?? ""] ?? "otro",
        country: c.country ?? "",
        publisher: c.publisher ?? "",
        citations: [],
      };
      groups.set(key, group);
    }
    group.citations.push(c);
  }
  return [...groups.values()];
}

export interface Statement {
  text: string;
  numbers: number[];
}

const CITE = /\[(\d{1,2})\]/g;
// Fin de oración: punto (o ? !) seguido de espacio y de lo que abre la siguiente; los [n] van antes del punto.
const SENTENCE_END = /(?<=[.!?…])\s+(?=[\p{Lu}¿¡«"(*])/u;

/** Texto plano de una línea de Markdown: sin marcas de encabezado, lista, negrita ni cursiva. */
const plain = (line: string) =>
  line
    .replace(/^\s{0,3}(#{1,6}\s+|[-*+]\s+|\d+[.)]\s+|>\s?)/, "")
    .replace(/(\*\*|__|\*|_|`)/g, "")
    .trim();

const HEADING_LINE = /^\s{0,3}#{1,6}\s+(.*)$/;

/** Por documento, las frases de la respuesta que lo citan, sin los números (van aparte, como botones). Los
 * encabezados se descartan (no afirman nada), y también el marco de referencia: solo nombra las fuentes. */
export function statementsByDocument(text: string, citations: Citation[]): Map<string, Statement[]> {
  const byNumber = new Map(citations.map((c) => [c.number, keyOf(c)]));
  const result = new Map<string, Statement[]>();
  let skipping = false;
  for (const raw of text.split(/\n+/)) {
    const heading = raw.match(HEADING_LINE);
    if (heading) {
      skipping = sectionOf(plain(heading[1] ?? "")) === "framework";
      continue;
    }
    if (skipping) continue;
    for (const sentence of plain(raw).split(SENTENCE_END)) {
      const numbers = [...new Set(Array.from(sentence.matchAll(CITE), (m) => Number(m[1])))].filter((n) => byNumber.has(n));
      if (!numbers.length) continue;
      const clean = sentence.replace(/\s*\[\d{1,2}\]/g, "").replace(/\s+([.,;:!?])/g, "$1").trim();
      for (const key of new Set(numbers.map((n) => byNumber.get(n)!))) {
        const list = result.get(key) ?? [];
        list.push({ text: clean, numbers: numbers.filter((n) => byNumber.get(n) === key) });
        result.set(key, list);
      }
    }
  }
  return result;
}
