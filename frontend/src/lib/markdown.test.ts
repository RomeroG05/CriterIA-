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
