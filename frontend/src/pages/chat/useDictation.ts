// Dictado: graba hasta que se vuelve a pulsar (o 60 s) y Whisper transcribe en el servidor (/api/voz/).
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../lib/endpoints";
import { postForm } from "../../lib/http";

export type DictationState = "idle" | "recording" | "transcribing";
export const canRecord = () => !!navigator.mediaDevices?.getUserMedia && typeof window.MediaRecorder !== "undefined";

interface Handlers {
  onText: (text: string) => void;
  onError: (code: "denied" | "silent" | "too_short" | "no_speech" | "transcribe") => void;
}

export function useDictation({ onText, onError }: Handlers) {
  const [state, setState] = useState<DictationState>("idle");
  const recorder = useRef<MediaRecorder | null>(null);
  const timer = useRef(0);
  const handlers = useRef({ onText, onError });
  handlers.current = { onText, onError };

  useEffect(
    () => () => {
      clearTimeout(timer.current);
      if (recorder.current && recorder.current.state !== "inactive") recorder.current.stop();
    },
    [],
  );

  const toggle = useCallback(async () => {
    if (recorder.current) {
      recorder.current.stop();
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      handlers.current.onError("denied");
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
      setState("transcribing");
      const form = new FormData();
      form.append("audio", new Blob(chunks, { type: mime }), mime.includes("ogg") ? "voz.ogg" : "voz.webm");
      try {
        const response = await postForm(api.transcribe, form);
        const data = (await response.json()) as { text?: string; error?: string };
        if (response.ok && data.text) handlers.current.onText(data.text);
        else handlers.current.onError((["silent", "too_short", "no_speech"].includes(data.error ?? "") ? data.error : "transcribe") as "silent");
      } catch {
        handlers.current.onError("transcribe");
      }
      setState("idle");
    };
    recorder.current = rec;
    rec.start();
    setState("recording");
    timer.current = window.setTimeout(() => recorder.current?.stop(), 60000);
  }, []);

  return { state, toggle };
}
