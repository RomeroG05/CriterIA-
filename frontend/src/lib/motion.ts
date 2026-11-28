import { useSyncExternalStore } from "react";

function mediaStore(query: string) {
  return {
    subscribe(callback: () => void) {
      const list = matchMedia(query);
      list.addEventListener("change", callback);
      return () => list.removeEventListener("change", callback);
    },
    get: () => matchMedia(query).matches,
  };
}

const stores = new Map<string, ReturnType<typeof mediaStore>>();

export function useMedia(query: string): boolean {
  let store = stores.get(query);
  if (!store) stores.set(query, (store = mediaStore(query)));
  return useSyncExternalStore(store.subscribe, store.get, () => false);
}

export const REDUCED = "(prefers-reduced-motion: reduce)";
export const reducedMotion = () => matchMedia(REDUCED).matches;
export const useReducedMotion = () => useMedia(REDUCED);
/** Mismo corte que el CSS: por debajo, la barra lateral es un cajón. */
export const DRAWER = "(max-width: 1023px)";
export const SHEET_VIEWER = "(max-width: 1179px)";
