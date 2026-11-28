// Rutas del backend (chat/urls.py y corpus/urls.py). Son las mismas que usaba el JavaScript anterior.
import type { AssetKind } from "./types";

export const api = {
  chat: "/api/chat/",
  status: "/api/estado/",
  transcribe: "/api/voz/",
  speak: "/api/voz/hablar/",
  feedback: (id: number) => `/api/mensajes/${id}/valorar/`,
  generate: (id: number, kind: AssetKind) => `/api/mensajes/${id}/generar/${kind}/`,
  rename: (id: string) => `/c/${id}/renombrar/`,
  remove: (id: string) => `/c/${id}/eliminar/`,
  exportPdf: (id: string) => `/c/${id}/exportar.pdf`,
  conversation: (id: string) => `/c/${id}/`,
  source: (chunk: number) => `/corpus/fuente/${chunk}/`,
  page: (doc: number, page: number) => `/corpus/${doc}/pagina/${page}.jpg`,
  pdf: (doc: number, page: number) => `/corpus/${doc}/archivo/#page=${page}`,
};
