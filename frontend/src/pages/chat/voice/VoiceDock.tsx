// Botonera flotante del modo voz: volver al chat escrito, micrófono (pausar/activar) y terminar.
import { memo, type Ref } from "react";
import { Icon } from "../../../components/Icon";
import { useT } from "../../../lib/i18n";

interface Props {
  paused: boolean;
  listening: boolean;
  endRef: Ref<HTMLButtonElement>;
  onChat: () => void;
  onPause: () => void;
  onEnd: () => void;
}

export const VoiceDock = memo(function VoiceDock({ paused, listening, endRef, onChat, onPause, onEnd }: Props) {
  const t = useT();
  const micLabel = paused ? t("voiceResume") : t("voicePause");
  return (
    <footer className="voice-dock-wrap">
      <div className="voice-dock">
        <button type="button" className="voice-btn small chat" aria-label={t("backToWriting")} title={t("backToWriting")} onClick={onChat}>
          <Icon name="message-square" />
        </button>
        <button
          type="button"
          className="voice-btn mic"
          data-live={listening && !paused ? "" : undefined}
          aria-pressed={paused}
          aria-label={micLabel}
          title={micLabel}
          onClick={onPause}
        >
          <span className="swap" data-on={paused ? "b" : "a"}>
            <Icon name="mic" />
            <Icon name="mic-off" />
          </span>
        </button>
        <button ref={endRef} type="button" className="voice-btn end" aria-label={t("endVoice")} title={t("endVoice")} onClick={onEnd}>
          <Icon name="x" />
        </button>
      </div>
    </footer>
  );
});
