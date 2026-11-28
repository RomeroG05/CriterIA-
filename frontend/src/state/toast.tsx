// Avisos breves. Entran y salen por abajo con transiciones (interrumpibles), se apilan hasta tres
// y el temporizador se pausa mientras la pestaña está oculta o el puntero está encima.
import { createContext, use, useCallback, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

interface Toast {
  id: number;
  text: string;
  leaving: boolean;
}
const ToastContext = createContext<(text: string) => void>(() => {});
export const useToast = () => use(ToastContext);

const LIFETIME = 3600;
const EXIT = 200;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const timers = useRef(new Map<number, { left: number; started: number; handle: number }>());
  const nextId = useRef(1);
  const hovering = useRef(false);
  const current = useRef<Toast[]>([]);
  useEffect(() => {
    current.current = toasts;
  }, [toasts]);

  const dismiss = useCallback((id: number) => {
    timers.current.delete(id);
    setToasts((list) => list.map((t) => (t.id === id ? { ...t, leaving: true } : t)));
    window.setTimeout(() => setToasts((list) => list.filter((t) => t.id !== id)), EXIT);
  }, []);

  const schedule = useCallback(
    (id: number, ms: number) => {
      const handle = window.setTimeout(() => dismiss(id), ms);
      timers.current.set(id, { left: ms, started: performance.now(), handle });
    },
    [dismiss],
  );

  const pauseAll = useCallback(() => {
    for (const timer of timers.current.values()) {
      clearTimeout(timer.handle);
      timer.left -= performance.now() - timer.started;
    }
  }, []);
  const resumeAll = useCallback(() => {
    for (const [id, timer] of timers.current) schedule(id, Math.max(800, timer.left));
  }, [schedule]);

  const show = useCallback(
    (text: string) => {
      const id = nextId.current++;
      const active = current.current.filter((t) => !t.leaving);
      active.filter((t) => t.text === text).forEach((t) => dismiss(t.id));
      const others = active.filter((t) => t.text !== text);
      others.slice(0, Math.max(0, others.length - 2)).forEach((t) => dismiss(t.id));
      setToasts((list) => [...list, { id, text, leaving: false }]);
      if (hovering.current || document.hidden) timers.current.set(id, { left: LIFETIME, started: performance.now(), handle: 0 });
      else schedule(id, LIFETIME);
    },
    [dismiss, schedule],
  );

  useEffect(() => {
    const onVisibility = () => (document.hidden ? pauseAll() : resumeAll());
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, [pauseAll, resumeAll]);

  const visible = toasts.slice(-3);
  return (
    <ToastContext value={show}>
      {children}
      <div
        className="toasts"
        role="status"
        aria-live="polite"
        onPointerEnter={() => {
          hovering.current = true;
          pauseAll();
        }}
        onPointerLeave={() => {
          hovering.current = false;
          resumeAll();
        }}
      >
        {visible.map((toast, index) => (
          <div
            key={toast.id}
            className="toast"
            data-leaving={toast.leaving || undefined}
            style={{ "--depth": visible.length - 1 - index } as CSSProperties}
          >
            {toast.text}
          </div>
        ))}
      </div>
    </ToastContext>
  );
}
