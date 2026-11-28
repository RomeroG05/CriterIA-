// Silenciar o activar la voz del cuy. La preferencia vive en cuyVoice (localStorage).
import { useSyncExternalStore } from "react";
import { cuyVoice } from "../lib/cuyVoice";
import { useT } from "../lib/i18n";
import { Icon } from "./Icon";

export function useCuyVoice() {
  const enabled = useSyncExternalStore(cuyVoice.subscribe, cuyVoice.getEnabled, () => true);
  return { enabled, toggle: () => cuyVoice.toggle() };
}

export function CuyVoiceToggle({ className }: { className?: string }) {
  const t = useT();
  const { enabled, toggle } = useCuyVoice();
  const label = enabled ? t("cuyMute") : t("cuyUnmute");
  return (
    <button type="button" className={`icon-btn sm cuy-sound ${className ?? ""}`} aria-label={label} title={label} onClick={toggle}>
      <span className="swap" data-on={enabled ? "a" : "b"}>
        <Icon name="volume-2" />
        <Icon name="volume-x" />
      </span>
    </button>
  );
}
