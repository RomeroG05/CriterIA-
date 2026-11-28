// Comprueba que el build dejó el manifest y la entrada que lee Django.
import { readFileSync } from "node:fs";
const manifest = JSON.parse(readFileSync(new URL("../../static/dist/.vite/manifest.json", import.meta.url), "utf8"));
const entry = manifest["src/main.tsx"];
if (!entry?.isEntry || !entry.file) {
  console.error("El manifest no tiene la entrada src/main.tsx");
  process.exit(1);
}
console.log(`BUILD-OK ${entry.file} (${Object.keys(manifest).length} módulos)`);
