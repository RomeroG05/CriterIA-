import { Icon, type IconName } from "../../components/Icon";
import type { CSSProperties } from "react";
import { CuyMascot } from "../../components/CuyMascot";
import { CuyVoiceToggle } from "../../components/CuyVoiceToggle";
import { useT } from "../../lib/i18n";
import type { Mode } from "../../lib/types";
import { useChatActions, useChatMeta } from "../../state/chat";

const CARDS: { mode: Mode; icon: IconName; title: string; text: string }[] = [
  { mode: "A", icon: "book-open", title: "modeCardA", text: "modeCardAText" },
  { mode: "B", icon: "search", title: "modeCardB", text: "modeCardBText" },
  { mode: "C", icon: "scale", title: "modeCardC", text: "modeCardCText" },
];

export function Welcome() {
  const t = useT();
  const { mode } = useChatMeta();
  const actions = useChatActions();
  return (
    <section className="welcome" aria-labelledby="welcome-title">
      <div className="welcome-mascot stagger" style={{ "--d": "0ms" } as CSSProperties}>
        <CuyMascot size={210} variant="hero" />
        <span className="welcome-ledge" aria-hidden="true" />
        <CuyVoiceToggle className="cuy-sound-hero" />
      </div>
      <h2 id="welcome-title" className="stagger" style={{ "--d": "60ms" } as CSSProperties}>
        {t("hello")}
      </h2>
      <p className="welcome-lead stagger" style={{ "--d": "110ms" } as CSSProperties}>
        {t("tagline")}
      </p>
      <p className="welcome-ask stagger" style={{ "--d": "150ms" } as CSSProperties}>
        {t("ask")}
      </p>
      <div className="mode-cards" role="radiogroup" aria-label={t("mode")}>
        {CARDS.map((card, index) => (
          <button
            key={card.mode}
            type="button"
            role="radio"
            aria-checked={mode === card.mode}
            className="mode-card stagger"
            style={{ "--d": `${[185, 215, 240][index]}ms` } as CSSProperties}
            data-mode={card.mode}
            onClick={() => {
              actions.setMode(card.mode);
              actions.composer.current?.focus();
            }}
          >
            <span className="mc-icon" aria-hidden="true">
              <Icon name={card.icon} />
            </span>
            <b>{t(card.title)}</b>
            <small>{t(card.text)}</small>
          </button>
        ))}
      </div>
    </section>
  );
}
