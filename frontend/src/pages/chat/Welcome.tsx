// Bienvenida editorial: título con «IA» en terracota y trazo de pincel, separador ornamental y tres tarjetas
// (Aprende · Explora · Reflexiona) con su ilustración. Elegir una fija el modo y lleva al compositor.
import type { CSSProperties } from "react";
import { CuyMascot } from "../../components/CuyMascot";
import { CuyVoiceToggle } from "../../components/CuyVoiceToggle";
import { Icon, type IconName } from "../../components/Icon";
import { useT } from "../../lib/i18n";
import { CARDS, EXAMPLES, EXAMPLES_LABEL, HELLO, NOTICE, NOTICE_LINK } from "../../lib/welcomeCopy";
import { useApp, useStatic } from "../../state/app";
import { useChatActions, useChatMeta } from "../../state/chat";

const ICON: Record<(typeof CARDS)[number]["kind"], IconName> = { learn: "book-open", explore: "search", reflect: "scale" };

/** «¡Hola, soy CriterIA!» con la marca en dos tonos y el trazo de pincel bajo ella. */
function Title({ text }: { text: string }) {
  const [before, after] = text.split("CriterIA");
  return (
    <h2 id="welcome-title" className="welcome-title stagger" style={{ "--d": "60ms" } as CSSProperties}>
      {before}
      <span className="welcome-brand" translate="no">
        Criter<em>IA</em>
        <svg className="welcome-brush" viewBox="0 0 220 18" preserveAspectRatio="none" aria-hidden="true">
          <path d="M3 12.5C40 6.5 92 4.2 140 5.4c27 .7 52 2.6 77 6.1" />
        </svg>
      </span>
      {after}
    </h2>
  );
}

export function Welcome() {
  const t = useT();
  const { lang, corpus, urls } = useApp();
  const asset = useStatic();
  const { mode } = useChatMeta();
  const actions = useChatActions();
  return (
    <section className="welcome" aria-labelledby="welcome-title">
      <div className="welcome-mascot stagger" style={{ "--d": "0ms" } as CSSProperties}>
        <CuyMascot size={180} variant="hero" />
        <span className="welcome-ledge" aria-hidden="true" />
        <CuyVoiceToggle className="cuy-sound-hero" />
      </div>
      <Title text={HELLO[lang]} />
      <p className="welcome-lead stagger" style={{ "--d": "110ms" } as CSSProperties}>
        {t("tagline")}
      </p>
      <span className="welcome-rule stagger" style={{ "--d": "150ms" } as CSSProperties} aria-hidden="true">
        <i />
        <b />
        <i />
      </span>
      <div className="mode-cards" role="radiogroup" aria-label={t("mode")}>
        {CARDS.map((card, index) => (
          <button
            key={card.mode}
            type="button"
            role="radio"
            aria-checked={mode === card.mode}
            className={`mode-card mode-card-${card.kind} stagger`}
            style={{ "--d": `${[185, 215, 240][index]}ms` } as CSSProperties}
            data-mode={card.mode}
            onClick={() => {
              actions.setMode(card.mode);
              actions.composer.current?.focus();
            }}
          >
            <img className="mc-art mc-art-light" src={asset(`img/tema/card-l-${ARTS[card.kind]}.webp`)} alt="" loading="lazy" decoding="async" />
            <img className="mc-art mc-art-dark" src={asset(`img/tema/card-d-${ARTS[card.kind]}.webp`)} alt="" loading="lazy" decoding="async" />
            {card.kind === "learn" ? <span className="mc-ribbon" aria-hidden="true" /> : null}
            <span className="mc-icon" aria-hidden="true">
              <Icon name={ICON[card.kind]} />
            </span>
            <b>{card.title[lang]}</b>
            <small>{card.text[lang]}</small>
            <span className="mc-go" aria-hidden="true">
              <Icon name="arrow-right" />
            </span>
          </button>
        ))}
      </div>
      <div className="welcome-examples stagger" style={{ "--d": "270ms" } as CSSProperties}>
        <h3 id="welcome-examples">{EXAMPLES_LABEL[lang]}</h3>
        <ul aria-labelledby="welcome-examples">
          {EXAMPLES.map((example) => (
            <li key={example.mode}>
              <button
                type="button"
                className="example-chip"
                data-mode={example.mode}
                onClick={() => {
                  actions.setMode(example.mode);
                  void actions.send(example.text[lang]);
                }}
              >
                <Icon name={ICON[CARDS.find((c) => c.mode === example.mode)!.kind]} />
                {example.text[lang]}
              </button>
            </li>
          ))}
        </ul>
      </div>
      {corpus ? (
        <p className="welcome-notice stagger" style={{ "--d": "300ms" } as CSSProperties}>
          <Icon name="circle-help" />
          <span>
            {NOTICE[lang](corpus.documents, corpus.updated ? longDate(corpus.updated, lang) : "")}{" "}
            <a href={`${urls.guide}#privacidad`}>{NOTICE_LINK[lang]}</a>
          </span>
        </p>
      ) : null}
    </section>
  );
}

function longDate(iso: string, lang: string): string {
  return new Date(`${iso}T12:00:00`).toLocaleDateString(lang, { day: "numeric", month: "long", year: "numeric" });
}

const ARTS = { learn: "aprende", explore: "explora", reflect: "reflexiona" } as const;
