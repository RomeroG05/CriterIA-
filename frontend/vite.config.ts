import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Django sirve las páginas y Vite los recursos.
// - Desarrollo: `npm run dev` y `VITE_DEV_SERVER=http://localhost:5173` en el .env de Django. Se puede abrir Django
//   (http://127.0.0.1:8000) o el propio Vite (http://localhost:5173): todo lo que no es de Vite se reenvía a Django,
//   así que cookies de sesión y CSRF son del mismo origen.
// - Producción: `npm run build` escribe en ../static/dist con un manifest que lee el template tag `vite_assets`.
const DJANGO = process.env.DJANGO_ORIGIN ?? "http://127.0.0.1:8000";
const VITE_OWN = "^/(?!@vite|@react-refresh|@id|@fs|src/|node_modules/|__vite|static/dist/).*";

export default defineConfig(({ command }) => ({
  plugins: [react()],
  base: command === "build" ? "/static/dist/" : "/",
  server: {
    port: 5173,
    strictPort: true,
    origin: "http://localhost:5173",
    cors: { origin: [DJANGO, "http://localhost:8000"] },
    proxy: {
      [VITE_OWN]: { target: DJANGO, changeOrigin: false, ws: false },
    },
  },
  build: {
    outDir: "../static/dist",
    emptyOutDir: true,
    manifest: true,
    target: "es2022",
    cssCodeSplit: true,
    rollupOptions: { input: "src/main.tsx" },
  },
}));
