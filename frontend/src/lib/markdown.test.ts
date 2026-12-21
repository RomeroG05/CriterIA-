// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { renderMarkdown, withSources, withoutCitations } from "./markdown";
import type { Citation } from "./types";

const labels = { page: "p.", copy: "Copiar", code: "código", showAll: "Ver todo" };
const constitution: Citation = {
  number: 1,
  chunk_id: "6b19a8300828797782144c98",
  title: "Constitución de la Nación Argentina",
  page: 2,
  section: "Art. 14",
  similarity: 0.66,
  quote: "Todos los habitantes…",
};

describe("renderMarkdown", () => {
  it("convierte cada cita en un botón accesible con documento, artículo y página", () => {
    const html = renderMarkdown("Se puede publicar sin censura previa [1].", [constitution], labels);
    const ref = html.querySelector("button.cite-ref")!;
    expect(ref.textContent).toBe("1");
    expect(ref.getAttribute("data-chunk")).toBe(constitution.chunk_id);
    expect(ref.getAttribute("aria-label")).toBe("1: Constitución de la Nación Argentina, Art. 14, p. 2");
  });

  it("deja como texto las citas sin fuente y no inventa enlaces", () => {
    const html = renderMarkdown("Algo [3].", [constitution], labels);
    expect(html.querySelector(".cite-ref")).toBeNull();
    expect(html.textContent).toContain("[3]");
  });

  it("una fuente sin fragmento (corpus cambiado) se muestra sin botón", () => {
    const html = renderMarkdown("Algo [1].", [{ ...constitution, chunk_id: null }], labels);
    expect(html.querySelector("span.cite-ref")).not.toBeNull();
    expect(html.querySelector("button.cite-ref")).toBeNull();
  });

  it("elimina scripts, manejadores y enlaces javascript: que lleguen en la respuesta", () => {
    const html = renderMarkdown(
      '<script>alert(1)</script><img src="x" onerror="alert(2)"> [x](javascript:alert(3))',
      [],
      labels,
    );
    expect(html.querySelector("script")).toBeNull();
    expect(html.querySelector("img")?.getAttribute("onerror")).toBeNull();
    expect(html.querySelector("a")?.getAttribute("href") ?? "").not.toContain("javascript:");
  });

  it("los enlaces abren en otra pestaña sin acceso a la ventana original", () => {
    const link = renderMarkdown("[ADEPA](https://adepa.org.ar)", [], labels).querySelector("a")!;
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toBe("noopener noreferrer");
  });

  it("respeta emojis y caracteres especiales", () => {
    expect(renderMarkdown("🤖 ñandú «IA» ü [1]", [constitution], labels).textContent).toContain("🤖 ñandú «IA» ü");
  });
});

describe("withoutCitations", () => {
  it("quita las marcas para copiar o leer en voz alta", () => {
    expect(withoutCitations("Hay que informar [1] y verificar [2].")).toBe("Hay que informar y verificar.");
  });
});

describe("withSources", () => {
  it("conserva las marcas y añade la lista de fuentes, una por número y en orden", () => {
    const guide: Citation = { ...constitution, number: 2, title: "Guía de ADEPA", section: "", page: 4 };
    expect(withSources("Hay que informar [1] y avisar [2].", [guide, constitution, constitution], "Fuentes", "p.")).toBe(
      `Hay que informar [1] y avisar [2].\n\nFuentes:\n[1] Constitución de la Nación Argentina, ${constitution.section}, p. ${constitution.page}.\n[2] Guía de ADEPA, p. 4.`,
    );
  });
  it("sin citas devuelve solo el texto", () => {
    expect(withSources(" Texto. ", [], "Fuentes", "p.")).toBe("Texto.");
  });
});

describe("respuesta de Dilemas", () => {
  const dilemma = [
    "### Dilema",
    "Publicar rápido o verificar la autoría [1].",
    "### Principios en tensión",
    "- **Transparencia:** la audiencia debe saber cómo se hizo la nota [1].",
    "- **Integridad profesional:** el periodista responde por lo publicado [1].",
    "### Alternativas y consecuencias",
    "**Avisar siempre:** gana confianza, pero puede estigmatizar [1]. **Avisar solo si la IA redactó:** es más preciso, pero menos claro [1].",
    "### Vacíos de evidencia",
    "Las fuentes no tratan los textos traducidos con IA.",
  ].join("\n\n");

  it("agrupa cada apartado y marca los vacíos de evidencia", () => {
    const html = renderMarkdown(dilemma, [constitution], labels);
    const kinds = Array.from(html.querySelectorAll(".md-sec"), (el) => (el as HTMLElement).dataset.sec);
    expect(kinds).toEqual(["dilemma", "principles", "alternatives", "gaps"]);
    expect(html.querySelector('[data-sec="gaps"]')!.textContent).toContain("traducidos con IA");
  });

  it("muestra los principios en tensión como etiquetas enfrentadas, solo con la respuesta completa", () => {
    const chips = (complete: boolean) =>
      Array.from(renderMarkdown(dilemma, [constitution], labels, complete).querySelectorAll(".tension-chip"), (el) => el.textContent);
    expect(chips(true)).toEqual(["Transparencia", "Integridad profesional"]);
    expect(chips(false)).toEqual([]);
  });

  it("separa en bloques las alternativas escritas seguidas en un párrafo, sin perder texto ni citas", () => {
    const html = renderMarkdown(dilemma, [constitution], labels);
    const alts = Array.from(html.querySelectorAll(".alts > .alt"));
    expect(alts.map((el) => el.querySelector("strong")!.textContent)).toEqual(["Avisar siempre", "Avisar solo si la IA redactó"]);
    expect(alts[1]!.querySelector("button.cite-ref")).not.toBeNull();
    expect(html.querySelector('[data-sec="alternatives"]')!.textContent).toContain("es más preciso, pero menos claro");
  });

  it("el nombre de la alternativa queda en su línea sin los dos puntos, también si van fuera de la negrita", () => {
    const html = renderMarkdown("### Alternativas y consecuencias\n\n- **Revelar el origen**: cumple con la transparencia [1].", [constitution], labels);
    const alt = html.querySelector(".alt")!;
    expect(alt.querySelector("strong")!.textContent).toBe("Revelar el origen");
    expect(alt.textContent).toMatch(/^Revelar el origencumple con la transparencia/);
  });

  it("oculta el marco de referencia si las fuentes ya dicen su tipo y país; si no, lo deja", () => {
    const text = "### Dilema\n\nTexto [1].\n\n### Marco de referencia\n\n- Constitución (constitución, Argentina) [1]";
    const situated = { ...constitution, kind: "Constitución", country: "Argentina" };
    expect(renderMarkdown(text, [situated], labels).textContent).not.toContain("Marco de referencia");
    expect(renderMarkdown(text, [constitution], labels).querySelector('[data-sec="framework"]')).not.toBeNull();
  });

  it("no toca las respuestas sin esos apartados", () => {
    const html = renderMarkdown("### Definición\n\nTexto [1].", [constitution], labels);
    expect(html.querySelector(".md-sec")).toBeNull();
  });
});
