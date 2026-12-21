// Bloque B de la rúbrica (UX, conversación y navegabilidad) contra la aplicación real: Django, MongoDB, el corpus
// y el modelo local. Las preguntas de ejemplo tienen respuesta en el corpus, así que las fuentes son reales.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { AUTH_FILE, GUEST_FILE } from "./global-setup";

async function expectNoHorizontalScroll(page: Page) {
  const [scrollWidth, width] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  expect(scrollWidth, "la página no debe desplazarse en horizontal").toBeLessThanOrEqual(width + 1);
}

async function askExample(page: Page, mode: "A" | "B" | "C") {
  await page.locator(`.example-chip[data-mode=${mode}]`).click();
  await expect(page.locator(".thinking"), "indicador de carga").toBeVisible();
  await expect(page.locator(".src-card").first()).toBeVisible();
  await expect(page.locator(".actions").last()).toBeVisible(); // la respuesta terminó
}

async function axeViolations(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  return results.violations.map((v) => `${v.id} (${v.nodes.length}): ${v.nodes[0]?.target.join(" ")}`);
}

test.describe("Primera visita", () => {
  test("la raíz abre siempre la presentación y su botón lleva al chat", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveURL(/\/inicio\/$/);
    await page.getByRole("link", { name: "Empezar a usar CriterIA" }).first().click();
    await expect(page).toHaveURL(/\/chat\/$/);
    await expect(page.getByRole("heading", { name: /ética de la IA en el periodismo/ })).toBeVisible();
    await page.goto("/");
    await expect(page).toHaveURL(/\/inicio\/$/);
  });
});

test.describe("Invitado", () => {
  test.use({ storageState: GUEST_FILE });

  test("bienvenida con alcance, modos, ejemplos y estado del corpus @responsive", async ({ page }) => {
    await page.goto("/chat/");
    await expect(page.getByRole("heading", { name: /ética de la IA en el periodismo/ })).toBeVisible();
    await expect(page.locator(".welcome-lead")).toContainText(/\d+ documentos/);
    await expect(page.locator(".modes").getByRole("radio")).toHaveCount(3);
    await expect(page.locator(".welcome-mode")).toContainText("Conceptos.");
    await expect(page.locator(".example-chip")).toHaveCount(3);
    await expect(page.locator(".mode-card")).toHaveCount(3);
    // Transparencia (criterio 9.2): bajo el compositor, que es automatizado, de dónde salen las respuestas, la fecha
    // del corpus, que puede equivocarse y que no sustituye la asesoría jurídica; con enlace a límites y privacidad.
    const notice = page.locator(".disclaimer");
    await expect(notice).toContainText(/Sistema automatizado: responde solo con \d+ documentos \(actualizados el \d+ \w+\.? \d{4}\)/);
    await expect(notice).toContainText("No sustituye la asesoría jurídica");
    await expect(notice.getByRole("link", { name: "Límites y privacidad" })).toHaveAttribute("href", /#privacidad$/);
    await expect(page.locator(".topbar .status")).toContainText(/documentos/);
    await expectNoHorizontalScroll(page);
  });

  test("categorías temáticas: un principio prepara la pregunta en el modo elegido", async ({ page }) => {
    await page.goto("/chat/");
    await page.getByRole("radio", { name: /Casos/ }).click();
    await expect(page.locator(".welcome-mode")).toContainText("Casos.");
    await page.locator(".sidebar .chip").first().click();
    await expect(page.locator("#prompt")).toHaveValue(/^Busca casos relacionados con /);
  });

  test("respuesta: carga visible, fuentes con artículo, visor, sugerencias y copiar", async ({ page, context }) => {
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
    await page.goto("/chat/");
    await askExample(page, "A");

    // El lector de pantalla oye el final de la respuesta, no cada trozo que llega.
    await expect(page.locator(".thread > [role=status]")).toHaveText(/^Respuesta lista\. Fuentes citadas: \d+\.$/);
    await expect(page.locator(".sources")).toContainText(/Constitución de la Nación Argentina/);
    await expect(page.locator(".sources")).toContainText(/Art\. 14|Arts\. \d+–\d+/);
    const cite = page.locator("button.cite-ref").first();
    await expect(cite).toHaveAttribute("aria-label", /^\d+: .+, p\. \d+$/);
    await expect(page.locator(".suggest-chip").first()).toBeVisible();

    await page.locator(".actions").last().getByRole("button", { name: "Copiar", exact: true }).click();
    const copied = await page.evaluate(() => navigator.clipboard.readText());
    expect(copied.length).toBeGreaterThan(40);
    expect(copied).not.toMatch(/\[\d+\]/);

    // Copiar con fuentes: el texto conserva sus [n] y termina con la lista de documentos y páginas.
    await page.locator(".actions").last().getByRole("button", { name: "Copiar con fuentes" }).click();
    const cited = await page.evaluate(() => navigator.clipboard.readText());
    expect(cited).toMatch(/\[\d+\]/);
    expect(cited).toMatch(/\n\nFuentes:\n\[\d+\] .+, p\. \d+\./);

    await cite.click();
    const viewer = page.locator("aside.viewer");
    await expect(viewer).toBeVisible();
    await expect(viewer.locator(".v-place")).toContainText(/p\. \d+/);
    await expect(viewer.getByRole("link", { name: /Abrir PDF/ })).toHaveAttribute("href", /\/corpus\/[0-9a-f]{24}\/archivo\//);
    await page.keyboard.press("Escape");
    await expect(viewer).toBeHidden();
  });

  test("memoria: una sugerencia de seguimiento continúa la conversación", async ({ page }) => {
    await page.goto("/chat/");
    await askExample(page, "A");
    const bots = page.locator(".actions");
    await page.locator(".suggest-chip:not(.end)").first().click();
    await expect(bots).toHaveCount(2);
    await expect(page.locator(".src-card").last()).toBeVisible();
  });

  test("teclado: se llega al compositor con Tab y se envía con Enter", async ({ page }) => {
    await page.goto("/chat/");
    for (let i = 0; i < 60 && !(await page.evaluate(() => document.activeElement?.id === "prompt")); i++) {
      await page.keyboard.press("Tab");
    }
    await expect(page.locator("#prompt")).toBeFocused();
    // El foco se ve: el compositor cambia de borde y anillo respecto a cuando no tiene el foco.
    const look = () => page.locator(".composer").evaluate((el) => `${getComputedStyle(el).borderColor} ${getComputedStyle(el).boxShadow}`);
    const focused = await look();
    await page.locator("#prompt").evaluate((el) => (el as HTMLElement).blur());
    expect(focused).not.toBe(await look());
    await page.locator("#prompt").focus();
    await page.keyboard.type("¿Cuál es la capital de Francia?");
    await page.keyboard.press("Enter");
    await expect(page.locator(".msg.bot").last()).toContainText(/fuera de mi ámbito/, { timeout: 60_000 });
  });

  test("consulta colgada: tras el silencio máximo se avisa con «Reintentar»", async ({ page }) => {
    await page.clock.install();
    await page.route("**/api/chat/", () => {}); // el servidor acepta la consulta y no vuelve a responder
    await page.goto("/chat/");
    const idle = await page.evaluate(() => JSON.parse(document.getElementById("bootstrap")!.textContent!).streamIdleMs as number);
    await page.locator("#prompt").fill("¿Qué es la veracidad?");
    await page.locator("#prompt").press("Enter");
    await expect(page.locator(".thinking")).toBeVisible();
    await page.clock.fastForward(idle + 1000);
    const bot = page.locator(".msg.bot").last();
    await expect(bot).toContainText("El servidor dejó de responder");
    await expect(bot.getByRole("button", { name: "Reintentar" })).toBeVisible();
    await expect(page.locator(".thread > [role=status]")).toContainText("El servidor dejó de responder");
    await expect(page.locator(".send")).toHaveAttribute("data-mode", "send");
  });

  test("accesibilidad WCAG AA en la bienvenida, tema claro y oscuro @responsive", async ({ page }) => {
    for (const scheme of ["light", "dark"] as const) {
      await page.emulateMedia({ colorScheme: scheme, reducedMotion: "reduce" });
      await page.goto("/chat/");
      await expect(page.locator(".example-chip").first()).toBeVisible();
      expect(await axeViolations(page), `tema ${scheme}`).toEqual([]);
    }
  });

  test("accesibilidad WCAG AA con una respuesta y el visor abierto", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/chat/");
    await askExample(page, "A");
    expect(await axeViolations(page), "conversación").toEqual([]);
    await page.locator("button.cite-ref").first().click();
    await expect(page.locator("aside.viewer img")).toBeVisible();
    expect(await axeViolations(page), "visor").toEqual([]);
  });

  test("Dilemas: apartados, fuentes situadas por tipo y país, lado a lado y WCAG AA en claro y oscuro", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/chat/");
    await askExample(page, "C");
    const answer = page.locator(".msg.bot").last();
    // Criterio 1.3 y 4.2: las alternativas, cada una en su bloque; los vacíos de evidencia, aparte.
    await expect(answer.locator('.md-sec[data-sec="alternatives"] .alt').first()).toBeVisible();
    await expect(answer.locator('.md-sec[data-sec="gaps"]')).toBeVisible();
    // Cada fuente dice qué tipo de documento es y de qué país.
    await expect(answer.locator(".src-doc .src-kind").first()).toBeVisible();
    await expect(answer.locator(".src-doc .src-place").first()).toContainText(/Argentina|Ecuador/);
    for (const scheme of ["light", "dark"] as const) {
      await page.emulateMedia({ colorScheme: scheme, reducedMotion: "reduce" });
      await page.waitForTimeout(600); // el cambio de tema funde los colores (--theme-fade): se mide al terminar
      expect(await axeViolations(page), `tema ${scheme}`).toEqual([]);
    }
    const sideBySide = answer.getByRole("button", { name: "Lado a lado" });
    if (await sideBySide.isVisible()) {
      await sideBySide.click();
      expect(await answer.locator(".compare-col").count()).toBeGreaterThanOrEqual(2);
      expect(await axeViolations(page), "lado a lado").toEqual([]);
    }
  });

  test("móvil: el menú abre el cajón con principios e historial @movil", async ({ page }) => {
    await page.goto("/chat/");
    await page.getByRole("button", { name: "Abrir menú" }).click();
    await expect(page.locator(".sidebar .chip").first()).toBeVisible();
    await expect(page.locator(".sidebar .btn-new")).toBeFocused();
    await expectNoHorizontalScroll(page);
  });
});

test.describe("Usuario registrado", () => {
  test.use({ storageState: AUTH_FILE });

  test("valorar, historial, exportar a PDF y reiniciar el chat", async ({ page }) => {
    await page.goto("/chat/");
    await askExample(page, "A");

    const useful = page.locator(".actions").last().getByRole("button", { name: "Útil", exact: true });
    await useful.click();
    await expect(useful).toHaveAttribute("aria-pressed", "true");

    await expect(page.locator(".sidebar")).toContainText("artículo 14 de la Constitución");

    const href = await page.locator(".topbar a.export").getAttribute("href");
    const pdf = await page.request.get(href!);
    expect(pdf.status()).toBe(200);
    expect(pdf.headers()["content-type"]).toContain("application/pdf");

    await page.locator(".sidebar .btn-new").click();
    await expect(page.getByRole("heading", { name: /ética de la IA en el periodismo/ })).toBeVisible();
  });

  test("detener en una conversación existente antes de ver texto no deja el turno guardado", async ({ page }) => {
    await page.goto("/chat/");
    await askExample(page, "A");
    const url = page.url();
    const question = `¿Qué dice la Ley 25.326 sobre el consentimiento? (${Date.now()})`;
    await page.locator("#prompt").fill(question);
    const started = page.waitForResponse((r) => r.url().endsWith("/api/chat/"));
    await page.locator("#prompt").press("Enter");
    await started;
    const discarded = page.waitForResponse((r) => /\/api\/mensajes\/[0-9a-f]{24}\/descartar\/$/.test(r.url()));
    await page.locator(".send[data-mode=stop]").click();
    expect((await discarded).status()).toBe(200);
    await expect(page.locator("#prompt")).toHaveValue(question);
    expect(page.url()).toBe(url);
    await page.reload(); // lo guardado en el servidor: solo la consulta anterior
    await expect(page.locator(".msg.user")).toHaveCount(1);
    await expect(page.locator(".actions")).toHaveCount(1);
  });
});
