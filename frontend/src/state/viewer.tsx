// Visor de fuentes: qué fragmento del corpus está abierto, en qué página y con qué zoom.
import { createContext, use, useCallback, useMemo, useRef, useState, type ReactNode } from "react";
import { api } from "../lib/endpoints";
import type { SourceDetail } from "../lib/types";

interface ViewerState {
  source: SourceDetail | null;
  page: number;
  zoom: number;
  loading: boolean;
}
interface ViewerApi extends ViewerState {
  open: (chunkId: number) => Promise<boolean>;
  close: () => void;
  goTo: (page: number) => void;
  zoomBy: (delta: number) => void;
}

const ViewerContext = createContext<ViewerApi | null>(null);
export const useViewer = () => use(ViewerContext)!;

export const ZOOM_MIN = 70;
export const ZOOM_MAX = 220;

export function ViewerProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<ViewerState>({ source: null, page: 1, zoom: 100, loading: false });
  const request = useRef<AbortController | null>(null);

  const open = useCallback(async (chunkId: number) => {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setState((s) => ({ ...s, loading: true }));
    try {
      const response = await fetch(api.source(chunkId), { credentials: "same-origin", signal: controller.signal });
      if (!response.ok) throw new Error(String(response.status));
      const source = (await response.json()) as SourceDetail;
      setState({ source, page: source.page, zoom: 100, loading: false });
      return true;
    } catch (error) {
      if ((error as Error).name === "AbortError") return false;
      setState((s) => ({ ...s, loading: false }));
      return false;
    }
  }, []);

  const close = useCallback(() => {
    request.current?.abort();
    setState((s) => ({ ...s, source: null, loading: false }));
  }, []);
  const goTo = useCallback(
    (page: number) => setState((s) => (s.source ? { ...s, page: Math.min(Math.max(1, page), s.source.pages) } : s)),
    [],
  );
  const zoomBy = useCallback(
    (delta: number) => setState((s) => ({ ...s, zoom: Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, s.zoom + delta)) })),
    [],
  );

  const value = useMemo(() => ({ ...state, open, close, goTo, zoomBy }), [state, open, close, goTo, zoomBy]);
  return <ViewerContext value={value}>{children}</ViewerContext>;
}
