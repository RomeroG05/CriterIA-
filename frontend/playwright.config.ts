// Pruebas de extremo a extremo de la interfaz (Bloque B de la rúbrica) contra el Django local con el corpus y el
// modelo reales. Usan el Chrome instalado (channel "chrome"): no hace falta descargar navegadores.
//   npm run e2e                      → con el servidor ya arrancado en 127.0.0.1:8000, o lo arranca
//   E2E_BASE_URL=http://host npm run e2e
import { defineConfig, devices } from "@playwright/test";

const baseURL = process.env.E2E_BASE_URL ?? "http://127.0.0.1:8000";
// Relativo a la raíz del proyecto (el cwd del servidor). En Windows lo ejecuta cmd.exe, que solo acepta «\».
const python = process.platform === "win32" ? ".venv\\Scripts\\python.exe" : ".venv/bin/python";

export default defineConfig({
  testDir: "e2e",
  timeout: 120_000, // una respuesta del modelo local tarda unos segundos; la primera puede cargar el modelo
  expect: { timeout: 60_000 },
  workers: 1, // un solo Ollama: en paralelo, las respuestas se pisarían
  reporter: [["list"]],
  globalSetup: "./e2e/global-setup.ts",
  globalTeardown: "./e2e/global-teardown.ts",
  use: {
    baseURL,
    channel: "chrome",
    locale: "es-ES",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "escritorio", use: { ...devices["Desktop Chrome"], channel: "chrome", viewport: { width: 1366, height: 820 } }, grepInvert: /@movil/ },
    { name: "movil", use: { ...devices["Pixel 7"], channel: "chrome" }, grep: /@responsive|@movil/ },
  ],
  webServer: {
    command: `${python} manage.py runserver 127.0.0.1:8000 --noreload`,
    cwd: "..",
    url: `${baseURL}/api/estado/`,
    reuseExistingServer: true,
    timeout: 120_000,
  },
});
