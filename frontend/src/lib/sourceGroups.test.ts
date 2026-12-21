import { describe, expect, it } from "vitest";
import { groupByDocument, statementsByDocument } from "./sourceGroups";
import type { Citation } from "./types";

const cite = (number: number, document: string, title: string, extra: Partial<Citation> = {}): Citation => ({
  number,
  chunk_id: `6b19a83008287977821440${number}0`,
  title,
  page: number * 10,
  similarity: 0.6,
  quote: "",
  document,
  ...extra,
});
const guide = (n: number) => cite(n, "g", "Guía de ADEPA", { kind: "Guía", kind_code: "guia", country: "Argentina" });
const report = (n: number) => cite(n, "r", "Informe 2026", { kind: "Informe", kind_code: "informe", country: "Argentina" });

describe("groupByDocument", () => {
  it("junta las páginas de un mismo documento y le da el color de su tipo", () => {
    const groups = groupByDocument([report(4), guide(1), report(6)]);
    expect(groups.map((g) => [g.title, g.family, g.citations.map((c) => c.page)])).toEqual([
      ["Guía de ADEPA", "pauta", [10]],
      ["Informe 2026", "estudio", [40, 60]],
    ]);
  });

  it("una cita de una respuesta antigua, sin metadatos, se agrupa por título", () => {
    const old = { ...guide(2), document: undefined, kind: undefined, kind_code: undefined };
    expect(groupByDocument([guide(1), old]).map((g) => g.family)).toEqual(["pauta", "otro"]);
  });
});

describe("statementsByDocument", () => {
  const text = [
    "### Dilema",
    "Avisar genera confianza [1]. Pero puede estigmatizar el trabajo [4].",
    "- **Supervisar:** nada sale sin edición [4][6].",
    "### Marco de referencia",
    "- Guía de ADEPA (guía, Argentina) [1]",
  ].join("\n");

  it("pone cada frase con el documento que cita, sin marcas ni números", () => {
    const byDoc = statementsByDocument(text, [guide(1), report(4), report(6)]);
    expect(byDoc.get("g")).toEqual([{ text: "Avisar genera confianza.", numbers: [1] }]);
    expect(byDoc.get("r")).toEqual([
      { text: "Pero puede estigmatizar el trabajo.", numbers: [4] },
      { text: "Supervisar: nada sale sin edición.", numbers: [4, 6] },
    ]);
  });
});
