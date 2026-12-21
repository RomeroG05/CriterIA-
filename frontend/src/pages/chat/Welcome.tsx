// Bienvenida de la herramienta: qué hace, el compositor en el centro y, debajo, tres tarjetas ilustradas (una por
// modo, con su pregunta de ejemplo). Ilustración editorial, sin mascota: la usan periodistas y profesionales
// (DESIGN.md › Conversación). La procedencia y los límites están en la línea bajo el compositor y en la guía.
// <Welcome> va dentro del hilo, encima del compositor; <WelcomeMore> va debajo del compositor (ChatPage).
import type { CSSProperties } from "react";
import { Icon, type IconName } from "../../components/Icon";
import { useT } from "../../lib/i18n";
import type { Mode } from "../../lib/types";
import { EXAMPLES, EXAMPLES_LABEL, LEAD, MODE_HINT, MODES_LABEL, TITLE } from "../../lib/welcomeCopy";
import { useApp, useStatic } from "../../state/app";
import { useChatActions, useChatMeta } from "../../state/chat";

const MODE_ICON: Record<Mode, IconName> = { A: "book-open", B: "search", C: "scale" };
// Ilustración de cada tarjeta (static/img/tema/card-{l,d}-*.webp): libros, prensa y el pensador.
const MODE_ART: Record<Mode, string> = { A: "aprende", B: "explora", C: "reflexiona" };

export function Welcome() {
  const { lang, corpus } = useApp();
  return (
    <section className="welcome" aria-labelledby="welcome-title">
      <h2 id="welcome-title" className="welcome-title stagger" style={{ "--d": "0ms" } as CSSProperties}>
        {TITLE[lang]}
      </h2>
      {corpus ? (
        <p className="welcome-lead stagger" style={{ "--d": "70ms" } as CSSProperties}>
          {LEAD[lang](corpus.documents)}
        </p>
      ) : null}
    </section>
  );
}

export function WelcomeMore() {
  const t = useT();
  const { lang } = useApp();
  const asset = useStatic();
  const { mode } = useChatMeta();
  const actions = useChatActions();
  return (
    <div className="welcome-more">
      {/* Para lectores de pantalla: anuncia el modo elegido (las tarjetas lo muestran a la vista). */}
      <p className="welcome-mode sr-only" aria-live="polite">
        <b>{t(`mode${mode}`)}.</b> {MODE_HINT[mode][lang]}
      </p>

      <section className="mode-cards-wrap" aria-labelledby="welcome-modes">
        <h3 id="welcome-modes">{MODES_LABEL[lang]}</h3>
        <div className="mode-cards">
          {EXAMPLES.map((example, index) => {
            const active = mode === example.mode;
            return (
              <article
                key={example.mode}
                className="mode-card stagger"
                style={{ "--d": `${120 + index * 50}ms` } as CSSProperties}
                data-mode={example.mode}
                data-active={active || undefined}
              >
                <button
                  type="button"
                  className="mc-pick"
                  aria-pressed={active}
                  onClick={() => {
                    actions.setMode(example.mode);
                    actions.composer.current?.focus();
                  }}
                >
                  <span className="mc-art" aria-hidden="true">
                    <img className="mc-light" src={asset(`img/tema/card-l-${MODE_ART[example.mode]}.webp`)} alt="" loading="lazy" decoding="async" />
                    <img className="mc-dark" src={asset(`img/tema/card-d-${MODE_ART[example.mode]}.webp`)} alt="" loading="lazy" decoding="async" />
                  </span>
                  <span className="mc-check" aria-hidden="true">
                    <Icon name="check" />
                  </span>
                  <span className="mc-head">
                    <Icon name={MODE_ICON[example.mode]} />
                    {t(`mode${example.mode}`)}
                  </span>
                  <span className="mc-text">{MODE_HINT[example.mode][lang]}</span>
                </button>
                <button
                  type="button"
                  className="example-chip"
                  data-mode={example.mode}
                  title={EXAMPLES_LABEL[lang]}
                  onClick={() => {
                    actions.setMode(example.mode);
                    void actions.send(example.text[lang]);
                  }}
                >
                  <span className="mc-example">{EXAMPLES_LABEL[lang]}</span>
                  <span>{example.text[lang]}</span>
                  <Icon name="arrow-right" />
                </button>
              </article>
            );
          })}
        </div>
      </section>

    </div>
  );
}
