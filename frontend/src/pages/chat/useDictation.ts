// Dictado: graba hasta que se vuelve a pulsar (o 60 s) y Whisper transcribe en el servidor (/api/voz/).
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../lib/endpoints";
import { postForm } from "../../lib/http";

export type DictationState = "idle" | "recording" | "transcribing";
/** Whisper en CPU con 60 s de audio tarda bastante, pero no tanto: pasado esto la petición se da por perdida. */
export const TRANSCRIBE_TIMEOUT_MS = 90_000;
export const canRecord = () => !!navigator.mediaDevices?.getUserMedia && typeof window.MediaRecorder !== "undefined";

interface Handlers {
  onText: (text: string) => void;
  onError: (code: "denied" | "silent" | "too_short" | "no_speech" | "transcribe") => void;
}

export function useDictation({ onText, onError }: Handlers) {
  const [state, setState] = useState<DictationState>("idle");
  const recorder = useRef<MediaRecorder | null>(null);
  const timer = useRef(0);
  // Mientras el navegador pide permiso para el micrófono no hay grabadora todavía: un segundo toque no debe abrir otra
  // (la primera quedaría grabando sin forma de pararla). Al desmontar, lo grabado se descarta sin transcribir.
  const starting = useRef(false);
  const alive = useRef(true);
  const handlers = useRef({ onText, onError });
  handlers.current = { onText, onError };

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      clearTimeout(timer.current);
      if (recorder.current && recorder.current.state !== "inactive") recorder.current.stop();
    };
  }, []);

  const toggle = useCallback(async () => {
    if (recorder.current) {
      recorder.current.stop();
      return;
    }
    if (starting.current) return;
    starting.current = true;
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      handlers.current.onError("denied");
      return;
    } finally {
      starting.current = false;
    }
    if (!alive.current) {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    const chunks: Blob[] = [];
    const rec = new MediaRecorder(stream);
    const mime = rec.mimeType || "audio/webm";
    rec.ondataavailable = (event) => chunks.push(event.data);
    rec.onstop = async () => {
      clearTimeout(timer.current);
      stream.getTracks().forEach((track) => track.stop());
      recorder.current = null;
      if (!alive.current) return;
      setState("transcribing");
      const form = new FormData();
      form.append("audio", new Blob(chunks, { type: mime }), mime.includes("ogg") ? "voz.ogg" : "voz.webm");
      try {
        const response = await postForm(api.transcribe, form, TRANSCRIBE_TIMEOUT_MS);
        const data = (await response.json()) as { text?: string; error?: string };
        if (!alive.current) return;
        if (response.ok && data.text) handlers.current.onText(data.text);
        else handlers.current.onError((["silent", "too_short", "no_speech"].includes(data.error ?? "") ? data.error : "transcribe") as "silent");
      } catch {
        if (alive.current) handlers.current.onError("transcribe");
      } finally {
        // Pase lo que pase (red colgada, respuesta rara, un manejador que falla), el micrófono vuelve a estar listo.
        if (alive.current) setState("idle");
      }
    };
    recorder.current = rec;
    rec.start();
    setState("recording");
    timer.current = window.setTimeout(() => recorder.current?.stop(), 60000);
  }, []);

  return { state, toggle };
}
