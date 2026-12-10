// Rutas del backend (chat/urls.py y corpus/urls.py). Son las mismas que usaba el JavaScript anterior.
import type { AssetKind } from "./types";

export const api = {
  chat: "/api/chat/",
  status: "/api/estado/",
  transcribe: "/api/voz/",
  speak: "/api/voz/hablar/",
  feedback: (id: string) => `/api/mensajes/${id}/valorar/`,
  discard: (id: string) => `/api/mensajes/${id}/descartar/`,
  guestFeedback: (id: string) => `/api/valorar/${id}/`,
  generate: (id: string, kind: AssetKind) => `/api/mensajes/${id}/generar/${kind}/`,
  rename: (id: string) => `/c/${id}/renombrar/`,
  remove: (id: string) => `/c/${id}/eliminar/`,
  exportPdf: (id: string) => `/c/${id}/exportar.pdf`,
  conversation: (id: string) => `/c/${id}/`,
  source: (chunk: string) => `/corpus/fuente/${chunk}/`,
  page: (doc: string, page: number) => `/corpus/${doc}/pagina/${page}.jpg`,
  pdf: (doc: string, page: number) => `/corpus/${doc}/archivo/#page=${page}`,
};
