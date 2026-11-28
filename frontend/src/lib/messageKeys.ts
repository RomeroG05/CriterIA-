// Clave estable de cada mensaje para anclar stickers y reacciones. La API no da id a los mensajes del usuario,
// así que la clave sale del rol, el contenido y cuántas veces apareció antes el mismo contenido: es la misma
// antes y después de recargar la conversación guardada.
import type { Item } from "../state/chat";

function hash(text: string) {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return (h >>> 0).toString(36);
}

const contentOf = (item: Item) => (item.kind === "user" ? item.content : item.text);
// Los mensajes terminados conservan su objeto entre actualizaciones: su clave base se calcula una vez.
const baseCache = new WeakMap<Item, string>();
const baseOf = (item: Item) => {
  let base = baseCache.get(item);
  if (!base) baseCache.set(item, (base = `${item.kind}:${hash(contentOf(item).trim())}`));
  return base;
};
const settled = (item: Item) => item.kind === "user" || item.phase === "done" || item.phase === "stopped" || item.phase === "error";

/** Clave de cada mensaje terminado (los que aún se escriben no tienen). */
export function contentKeys(items: Item[]): Map<string, string> {
  const keys = new Map<string, string>();
  const seen = new Map<string, number>();
  for (const item of items) {
    if (!settled(item)) continue;
    const base = baseOf(item);
    const n = seen.get(base) ?? 0;
    seen.set(base, n + 1);
    keys.set(item.key, `${base}:${n}`);
  }
  return keys;
}

/** Clave que tendrá un mensaje con este contenido si se añade al final de `items`. */
export function keyFor(items: Item[], kind: Item["kind"], content: string, before = items.length) {
  const base = `${kind}:${hash(content.trim())}`;
  let n = 0;
  for (const item of items.slice(0, before)) if (item.kind === kind && settled(item) && baseOf(item) === base) n++;
  return `${base}:${n}`;
}
