// Bienvenida de la herramienta: qué hace, el compositor en el centro y, debajo, el modo elegido, preguntas de
// ejemplo y una ficha (biblioteca, privacidad, límites). Sobria a propósito: la usan periodistas y profesionales;
// la marca vive en el sello del cuy, no en ilustraciones (DESIGN.md › Conversación).
// <Welcome> va dentro del hilo, encima del compositor; <WelcomeMore> va debajo del compositor (ChatPage).
import type { CSSProperties } from "react";
import { Icon, type IconName } from "../../components/Icon";
import { useT } from "../../lib/i18n";
import type { Lang, Mode } from "../../lib/types";
import { EXAMPLES, EXAMPLES_LABEL, FACTS, LEAD, MODE_HINT, TITLE } from "../../lib/welcomeCopy";
import { useApp } from "../../state/app";
import { useChatActions, useChatMeta } from "../../state/chat";

const MODE_ICON: Record<Mode, IconName> = { A: "book-open", B: "search", C: "scale" };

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
  const { lang, corpus, urls } = useApp();
  const { mode } = useChatMeta();
  const actions = useChatActions();
  const facts = FACTS[lang];
  return (
    <div className="welcome-more">
      <p className="welcome-mode" aria-live="polite">
        <b>{t(`mode${mode}`)}.</b> {MODE_HINT[mode][lang]}
      </p>

      <div className="welcome-examples">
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
                <Icon name={MODE_ICON[example.mode]} />
                {example.text[lang]}
              </button>
            </li>
          ))}
        </ul>
      </div>

      {corpus ? (
        <dl className="welcome-facts">
          <div>
            <dt>{facts.library}</dt>
            <dd>
              {facts.libraryText(
                corpus.documents,
                list(corpus.categories.countries, lang),
                corpus.categories.kinds.map((kind) => kind.toLocaleLowerCase(lang)).join(", "),
                corpus.updated ? longDate(corpus.updated, lang) : "",
              )}{" "}
              <a href={urls.library}>{facts.libraryLink}</a>
            </dd>
          </div>
          <div>
            <dt>{facts.privacy}</dt>
            <dd>{facts.privacyText}</dd>
          </div>
          <div>
            <dt>{facts.limits}</dt>
            <dd>
              {facts.limitsText} <a href={`${urls.guide}#privacidad`}>{facts.limitsLink}</a>
            </dd>
          </div>
        </dl>
      ) : null}
    </div>
  );
}

function list(items: string[], lang: Lang): string {
  return new Intl.ListFormat(lang, { type: "conjunction" }).format(items);
}

function longDate(iso: string, lang: string): string {
  return new Date(`${iso}T12:00:00`).toLocaleDateString(lang, { day: "numeric", month: "long", year: "numeric" });
}
