import { useCallback, useEffect, useLayoutEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { CuyMascot } from "../../components/CuyMascot";
import { CuyVoiceToggle } from "../../components/CuyVoiceToggle";
import { Icon, type IconName } from "../../components/Icon";
import { StickerPicker } from "../../components/StickerPicker";
import { activity } from "../../lib/activity";
import { useT } from "../../lib/i18n";
import type { Mode } from "../../lib/types";
import { useApp } from "../../state/app";
import { useBusy, useChatActions, useChatMeta } from "../../state/chat";
import { sendSticker } from "../../state/stickerActions";
import { useStickerData } from "../../state/stickers";
import { useToast } from "../../state/toast";
import type { StickerId } from "../../lib/stickers";
import { canRecord, useDictation } from "./useDictation";
import { canTalk, useVoiceLauncher } from "./voice/VoiceMode";

const MODES: { mode: Mode; icon: IconName }[] = [
  { mode: "A", icon: "book-open" },
  { mode: "B", icon: "search" },
  { mode: "C", icon: "scale" },
];
const MAX_HEIGHT = 200;

export function Composer() {
  const t = useT();
  const { user } = useApp();
  const { mode, hasMessages: hasConversation } = useChatMeta();
  const { entries } = useStickerData();
  const hasMessages = hasConversation || entries.length > 0;
  const [stickers, setStickers] = useState(false);
  const stickerButton = useRef<HTMLButtonElement>(null);
  const closeStickers = useCallback(() => setStickers(false), []);
  const pickSticker = (id: StickerId) => {
    setStickers(false);
    sendSticker(id, actions.stickerAnchor(), actions.currentLanguage());
    input.current?.focus();
  };
  const busy = useBusy();
  const actions = useChatActions();
  const toast = useToast();
  const [text, setText] = useState("");
  const [focused, setFocused] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  // El cuy del borde entra asomándose solo cuando empieza una conversación en esta sesión, no al cargarla.
  const dockInstant = useRef(hasMessages);
  useEffect(() => {
    if (!hasMessages) dockInstant.current = false;
  }, [hasMessages]);
  const launchVoice = useVoiceLauncher();

  // Para el resto de la interfaz (principios, reintentos): escribir aquí y enfocar.
  useEffect(() => {
    actions.composer.current = {
      set: (value) => setText(value),
      focus: () => input.current?.focus(),
    };
    return () => {
      actions.composer.current = null;
    };
  }, [actions]);

  useEffect(() => {
    if (!matchMedia("(max-width: 1023px)").matches) input.current?.focus();
  }, []);

  // Escuchando: con el foco en el cuadro o con algo escrito.
  const hasText = text.trim().length > 0;
  useEffect(() => {
    activity.composer(focused || hasText);
  }, [focused, hasText]);
  useEffect(() => () => activity.composer(false), []);

  useLayoutEffect(() => {
    const el = input.current!;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, MAX_HEIGHT)}px`;
  }, [text]);

  const dictation = useDictation({
    onText: (heard) => {
      setText((current) => `${current} ${heard}`.trim());
      input.current?.focus();
    },
    onError: (code) =>
      toast(
        code === "denied"
          ? t("micDenied")
          : code === "silent"
            ? t("voiceSilent")
            : code === "too_short"
              ? t("voiceShort")
              : code === "no_speech"
                ? t("voiceNoSpeech")
                : t("voiceError"),
      ),
  });

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (busy) return actions.stop();
    const value = text.trim();
    if (!value) return activity.emptySubmit(); // el cuy se queja: no hay nada que enviar
    setText(""); // se vacía al instante: el mensaje ya está en el hilo
    void actions.send(value);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      if (!busy) submit();
    }
  };

  const recording = dictation.state === "recording";
  const empty = !text.trim();
  return (
    <footer className="composer-wrap">
      <form className="composer" onSubmit={submit} data-busy={busy || undefined}>
        {hasMessages ? (
          <>
            <div className="cuy-dock" data-instant={dockInstant.current || undefined}>
              <CuyMascot size={112} variant="dock" />
            </div>
            <CuyVoiceToggle className="cuy-sound-dock" />
          </>
        ) : null}
        <textarea
          id="prompt"
          ref={input}
          rows={1}
          maxLength={2000}
          value={text}
          onChange={(event) => {
            if (event.target.value.length > text.length) activity.key();
            setText(event.target.value);
          }}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          onKeyDown={onKeyDown}
          placeholder={dictation.state === "transcribing" ? t("transcribing") : t(`placeholder${mode}`)}
          aria-label={t("inputLabel")}
          enterKeyHint="send"
        />
        <div className="composer-row">
          <ModeSwitch mode={mode} onChange={(next) => {
            actions.setMode(next);
            input.current?.focus();
          }} />
          <span className="spacer" />
          <button
            ref={stickerButton}
            type="button"
            className="icon-btn sticker-btn"
            aria-label={t("stickers")}
            title={t("stickers")}
            aria-haspopup="dialog"
            aria-expanded={stickers}
            disabled={busy}
            onClick={() => setStickers(!stickers)}
          >
            <Icon name="sticker" />
          </button>
          {stickers ? <StickerPicker variant="tray" anchor={stickerButton} onPick={pickSticker} onClose={closeStickers} /> : null}
          {canRecord() ? (
            <button
              type="button"
              className="icon-btn mic"
              data-state={dictation.state}
              aria-label={recording ? t("recording") : t("dictate")}
              aria-pressed={recording}
              title={t("dictate")}
              disabled={dictation.state === "transcribing"}
              onClick={() => {
                if (!recording) toast(t("recording"));
                void dictation.toggle();
              }}
            >
              <Icon name={dictation.state === "transcribing" ? "loader" : "mic"} className={dictation.state === "transcribing" ? "spinner" : undefined} />
            </button>
          ) : null}
          {canTalk() ? (
            <button
              type="button"
              className="icon-btn"
              aria-label={t("talk")}
              title={user.authenticated ? t("talk") : t("voiceGuest")}
              onClick={() => (user.authenticated ? !busy && launchVoice() : toast(t("voiceGuest")))}
            >
              <Icon name="audio-lines" />
            </button>
          ) : null}
          <button
            type="submit"
            className="send"
            data-mode={busy ? "stop" : "send"}
            data-ready={!busy && !empty ? "" : undefined}
            aria-label={busy ? t("stop") : t("send")}
            title={busy ? t("stop") : t("send")}
            aria-disabled={!busy && empty}
          >
            <span className="swap" data-on={busy ? "b" : "a"}>
              <Icon name="arrow-up" />
              <Icon name="square" />
            </span>
          </button>
        </div>
      </form>
      <p className="disclaimer">
        {user.authenticated ? null : <b>{t("guestNotice")} </b>}
        {t("disclaimer")}
      </p>
    </footer>
  );
}

function ModeSwitch({ mode, onChange }: { mode: Mode; onChange: (mode: Mode) => void }) {
  const t = useT();
  const group = useRef<HTMLDivElement>(null);
  const [indicator, setIndicator] = useState<{ x: number; w: number } | null>(null);

  useLayoutEffect(() => {
    const measure = () => {
      const el = group.current?.querySelector<HTMLElement>(`[data-mode="${mode}"]`);
      if (el) setIndicator({ x: el.offsetLeft, w: el.offsetWidth });
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(group.current!);
    return () => observer.disconnect();
  }, [mode]);

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const index = MODES.findIndex((m) => m.mode === mode);
    const delta = event.key === "ArrowRight" || event.key === "ArrowDown" ? 1 : event.key === "ArrowLeft" || event.key === "ArrowUp" ? -1 : 0;
    if (!delta) return;
    event.preventDefault();
    const next = MODES[(index + delta + MODES.length) % MODES.length]!.mode;
    onChange(next);
    requestAnimationFrame(() => group.current?.querySelector<HTMLElement>(`[data-mode="${next}"]`)?.focus());
  };

  return (
    <div className="modes" role="radiogroup" aria-label={t("mode")} ref={group} onKeyDown={onKeyDown}>
      {indicator ? <span className="modes-pill" style={{ transform: `translateX(${indicator.x}px)`, width: indicator.w }} aria-hidden="true" /> : null}
      {MODES.map((m) => (
        <button
          key={m.mode}
          type="button"
          role="radio"
          data-mode={m.mode}
          aria-checked={mode === m.mode}
          tabIndex={mode === m.mode ? 0 : -1}
          onClick={() => onChange(m.mode)}
        >
          <Icon name={m.icon} />
          <span>{t(`mode${m.mode}`)}</span>
        </button>
      ))}
    </div>
  );
}
