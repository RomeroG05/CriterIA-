// Landing (/inicio/): qué es CriterIA y cómo responde, sobre un paisaje andino por el que camina el cuy.
// El botón principal lleva al chat (urls.home). Textos en landingCopy.ts; escena en Landscape.tsx.
import { useEffect, useRef, useState } from "react";
import { Icon } from "../../components/Icon";
import { LanguageSwitch, ThemeToggle } from "../../components/Prefs";
import { useT } from "../../lib/i18n";
import { useReducedMotion } from "../../lib/motion";
import { useApp } from "../../state/app";
import { useClockTheme } from "./clockTheme";
import { CuyBadge } from "../../components/CuyFigure";
import { Mascot } from "../../components/Mascot";
import { LANDING, type LandingCopy } from "./landingCopy";
import { Landscape, carryOn, lookAtMe } from "./Landscape";
import { useSectionPaging } from "./sectionPaging";
import "./landing.css";

/** Botón principal: al llegar el puntero o el foco, el cuy se detiene a mirarlo. */
function StartButton({ href, label, id }: { href: string; label: string; id: string }) {
  return (
    <a
      className="btn btn-primary lp-cta"
      href={href}
      onPointerEnter={() => lookAtMe(`${id}-pointer`)}
      onPointerLeave={() => carryOn(`${id}-pointer`)}
      onFocus={() => lookAtMe(`${id}-focus`)}
      onBlur={() => carryOn(`${id}-focus`)}
    >
      {label}
    </a>
  );
}

/** Una respuesta de ejemplo: cada número enciende su fuente y el marcador naranja vuelve a pasar por el pasaje. */
function Demo({ copy }: { copy: LandingCopy["how"]["demo"] }) {
  const reduced = useReducedMotion();
  const [active, setActive] = useState(0);
  const [sweeps, setSweeps] = useState(0);
  const ref = useRef<HTMLElement>(null);

  // La primera vez que la tarjeta entra en pantalla, el marcador pasa una vez.
  useEffect(() => {
    const el = ref.current;
    if (!el || reduced) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (!entry?.isIntersecting) return;
        setSweeps((n) => n + 1);
        observer.disconnect();
      },
      { threshold: 0.6 },
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [reduced]);

  const source = copy.sources[active];
  const mark = reduced ? "on" : sweeps === 0 ? "off" : "sweep";
  return (
    <figure className="lp-demo" ref={ref} aria-label={copy.label}>
      <p className="lp-demo-q">{copy.question}</p>
      <div className="lp-demo-a">
        <CuyBadge size={36} className="lp-demo-avatar" />
        <p>
          {copy.answer.map((part, i) =>
            typeof part === "number" ? (
              <button
                key={i}
                type="button"
                className="lp-cite"
                aria-pressed={active === part - 1}
                aria-label={copy.cite(part)}
                onClick={() => {
                  setActive(part - 1);
                  setSweeps((n) => n + 1);
                }}
              >
                {part}
              </button>
            ) : (
              <span key={i}>{part}</span>
            ),
          )}
        </p>
      </div>
      <div className="lp-source" aria-live="polite">
        <span className="lp-source-n" aria-hidden="true">
          {active + 1}
        </span>
        <p className="lp-source-meta">
          <b>{source.title}</b>
          <span>{source.page}</span>
        </p>
        <blockquote lang="es">
          <mark key={sweeps} data-state={mark}>
            {source.quote}
          </mark>
        </blockquote>
      </div>
      <figcaption>{copy.caption}</figcaption>
    </figure>
  );
}

/** Invita a bajar: la portada ocupa toda la pantalla y nada más indica que la página sigue. Lleva a la sección
 * siguiente y se retira en cuanto la persona empieza a desplazarse. */
function ScrollHint({ label, target }: { label: string; target: string }) {
  const reduced = useReducedMotion();
  const [gone, setGone] = useState(false);
  useEffect(() => {
    const check = () => setGone(scrollY > 40);
    check();
    addEventListener("scroll", check, { passive: true });
    return () => removeEventListener("scroll", check);
  }, []);
  return (
    <a
      className="lp-hint"
      href={`#${target}`}
      data-gone={gone || undefined}
      tabIndex={gone ? -1 : undefined}
      onClick={(event) => {
        event.preventDefault();
        document.getElementById(target)?.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
      }}
      onPointerEnter={() => lookAtMe("hint")}
      onPointerLeave={() => carryOn("hint")}
    >
      <span className="lp-hint-text">{label}</span>
      <span className="lp-hint-arrow" aria-hidden="true">
        <Icon name="arrow-down" />
      </span>
    </a>
  );
}

export function LandingPage() {
  const { lang, urls, corpus, user } = useApp();
  const t = useT();
  const copy = LANDING[lang] ?? LANDING.es;
  const endRef = useRef<HTMLElement>(null);
  const footRef = useRef<HTMLElement>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const documents = corpus?.documents ?? 0;
  const countries = corpus?.categories.countries ?? [];
  const countryList = countries.length > 1 ? `${countries.slice(0, -1).join(", ")}${copy.and}${countries.at(-1)}` : (countries[0] ?? "");

  useEffect(() => {
    document.title = copy.title;
  }, [copy.title]);
  useClockTheme();
  useSectionPaging(rootRef);

  return (
    <div className="landing" ref={rootRef}>
      <a className="skip-link" href="#contenido">
        {t("skip")}
      </a>
      <Landscape endRef={endRef} footRef={footRef} />

      <header className="lp-top">
        <span className="brand lp-brand">
          <Mascot pose="perfil" size={38} priority />
          <span className="brand-text">
            <b translate="no">
              Criter<em>IA</em>
            </b>
          </span>
        </span>
        <nav className="lp-nav" aria-label={t("menu")}>
          <a href={urls.guide}>{t("guide")}</a>
          <a href={urls.library}>{t("library")}</a>
          {user.authenticated ? null : <a href={urls.login}>{t("login")}</a>}
          <LanguageSwitch />
          <ThemeToggle />
        </nav>
      </header>

      <main id="contenido" className="lp-main" tabIndex={-1}>
        <section className="lp-hero" aria-labelledby="lp-title">
          <h1 id="lp-title">{copy.hero.title}</h1>
          <p className="lp-lead">{copy.hero.lead}</p>
          <div className="lp-actions">
            <StartButton href={urls.home} label={copy.hero.cta} id="hero" />
            <p className="lp-note">{copy.hero.note}</p>
          </div>
          <ScrollHint label={copy.hero.scroll} target="como-responde" />
        </section>

        <section id="como-responde" className="lp-section lp-how" aria-labelledby="lp-how-title">
          <div className="lp-how-text">
            <h2 id="lp-how-title">{copy.how.title}</h2>
            <ol className="lp-steps">
              {copy.how.steps(documents).map((step) => (
                <li key={step.title}>
                  <h3>{step.title}</h3>
                  <p>{step.text}</p>
                </li>
              ))}
            </ol>
          </div>
          <Demo copy={copy.how.demo} />
        </section>

        <section className="lp-section lp-modes" aria-labelledby="lp-modes-title">
          <h2 id="lp-modes-title">{copy.modes.title}</h2>
          <p className="lp-section-lead">{copy.modes.lead}</p>
          <div className="lp-mode-grid">
            {copy.modes.items.map((mode) => (
              <article key={mode.name} className="lp-mode">
                <h3>{mode.name}</h3>
                <p>{mode.text}</p>
                <p className="lp-bubble" aria-label={`${copy.modes.exampleLabel}: ${mode.example}`}>
                  {mode.example}
                </p>
              </article>
            ))}
          </div>
        </section>

        <section className="lp-section lp-scope" aria-label={`${copy.can.title} ${copy.cannot.title}`}>
          <div className="lp-scope-col">
            <h2>{copy.can.title}</h2>
            <ul className="lp-list" data-tone="can">
              {copy.can.items.map((item) => (
                <li key={item.title}>
                  <Icon name="check" />
                  <span>
                    <b>{item.title}</b> {item.text}
                  </span>
                </li>
              ))}
            </ul>
            <p className="lp-small">{copy.can.note}</p>
          </div>
          <div className="lp-scope-col">
            <h2>{copy.cannot.title}</h2>
            <ul className="lp-list" data-tone="cannot">
              {copy.cannot.items(documents, countryList).map((item) => (
                <li key={item.title}>
                  <Icon name="ban" />
                  <span>
                    <b>{item.title}</b> {item.text}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section ref={endRef} className="lp-section lp-end" aria-labelledby="lp-end-title">
          <h2 id="lp-end-title">{copy.end.title}</h2>
          <p>{copy.end.text}</p>
          <div className="lp-actions">
            <StartButton href={urls.home} label={copy.end.cta} id="end" />
            {user.authenticated ? null : (
              <a className="btn btn-quiet btn-lg" href={urls.register}>
                {copy.end.register}
              </a>
            )}
          </div>
        </section>
      </main>

      <footer ref={footRef} className="lp-foot">
        <p>{copy.foot}</p>
        <nav aria-label={t("help")}>
          <a href={urls.guide}>{t("guide")}</a>
          <a href={urls.library}>{t("library")}</a>
          <a href={`${urls.guide}#privacidad`}>{t("privacy")}</a>
        </nav>
      </footer>
    </div>
  );
}
