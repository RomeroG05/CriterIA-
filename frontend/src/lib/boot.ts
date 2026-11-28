// Datos que Django incrusta en la página (frontend/templatetags/frontend.py y la vista del chat).
import type { Bootstrap, PageProps } from "./types";

function readJSON<T>(root: ParentNode, id: string): T | null {
  const node = root.querySelector<HTMLScriptElement>(`script#${id}`);
  return node?.textContent ? (JSON.parse(node.textContent) as T) : null;
}

export const readPageProps = (root: ParentNode = document) => readJSON<PageProps>(root, "page-props");
export const readBootstrap = (root: ParentNode = document) => readJSON<Bootstrap>(root, "bootstrap");

/** Carga otra página del chat sin recargar: pide el mismo HTML que serviría Django y lee sus datos. */
export async function fetchChatPage(url: string, signal?: AbortSignal) {
  const response = await fetch(url, { credentials: "same-origin", headers: { Accept: "text/html" }, signal });
  if (!response.ok || response.redirected) throw new Error(`navigation ${response.status}`);
  const html = await response.text();
  const doc = new DOMParser().parseFromString(html, "text/html");
  const props = readPageProps(doc);
  const bootstrap = readBootstrap(doc);
  if (!props || props.page !== "chat" || !bootstrap) throw new Error("not a chat page");
  return { props, bootstrap, title: doc.title };
}
