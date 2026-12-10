// Páginas de lectura: guía de uso (contenido de las plantillas pages/guide_*.html) y biblioteca del corpus.
import { useState, type ReactNode } from "react";
import { Brand } from "../../components/Brand";
import { Icon } from "../../components/Icon";
import { Mascot } from "../../components/Mascot";
import { ThemeScene } from "../../components/ThemeScene";
import { LanguageSwitch, ThemeToggle } from "../../components/Prefs";
import { useT } from "../../lib/i18n";
import { useApp } from "../../state/app";
import "./doc.css";

function DocShell({ children }: { children: ReactNode }) {
  const { urls } = useApp();
  const t = useT();
  return (
    <>
      <div className="page-scene" aria-hidden="true">
        <ThemeScene variant="page" />
      </div>
      <a className="skip-link" href="#doc">
        {t("skip")}
      </a>
      <header className="doc-top">
        <Brand pose="escudo" size={34} />
        <span className="spacer" />
        <LanguageSwitch />
        <ThemeToggle />
        <a className="btn btn-primary btn-sm" href={urls.home}>
          {t("backToChat")}
        </a>
      </header>
      <main className="doc" id="doc">
        {children}
      </main>
    </>
  );
}

export function GuidePage() {
  // HTML escrito por el equipo en las plantillas de Django (no viene del usuario).
  const [html] = useState(() => document.getElementById("page-content")?.innerHTML ?? "");
  return (
    <DocShell>
      <article className="prose" dangerouslySetInnerHTML={{ __html: html }} />
    </DocShell>
  );
}

type LibraryFilter = "kind" | "media" | "country";
const FILTERS: { key: LibraryFilter; label: string }[] = [
  { key: "kind", label: "byKind" },
  { key: "media", label: "byMedia" },
  { key: "country", label: "byCountry" },
];

export function LibraryPage() {
  const { documents = [], corpus } = useApp();
  const t = useT();
  const [query, setQuery] = useState("");
  const [chosen, setChosen] = useState<Record<LibraryFilter, string>>({ kind: "", media: "", country: "" });
  const needle = query.trim().toLowerCase();
  const shown = documents.filter(
    (d) =>
      FILTERS.every(({ key }) => !chosen[key] || d[key] === chosen[key]) &&
      (!needle || `${d.title} ${d.publisher} ${d.authors}`.toLowerCase().includes(needle)),
  );
  const options = (key: LibraryFilter) => [...new Set(documents.map((d) => d[key]).filter(Boolean))].sort();
  return (
    <DocShell>
      <div className="doc-head">
        <Mascot pose="montana" size={84} priority />
        <div>
          <h1>{t("libraryTitle")}</h1>
          <p className="lead">{t("libraryLead")}</p>
          {corpus?.updated ? <p className="lib-updated">{t("corpusUpdated", { date: formatDate(corpus.updated) })}</p> : null}
        </div>
      </div>
      {documents.length ? (
        <form className="lib-filters" role="search" aria-label={t("explore")} onSubmit={(e) => e.preventDefault()}>
          <label className="lib-search">
            <Icon name="search" />
            <span className="sr-only">{t("searchLibrary")}</span>
            <input type="search" value={query} placeholder={t("searchLibrary")} onChange={(e) => setQuery(e.target.value)} />
          </label>
          {FILTERS.map(({ key, label }) => (
            <label key={key} className="lib-select">
              <span className="sr-only">{t(label)}</span>
              <select value={chosen[key]} onChange={(e) => setChosen({ ...chosen, [key]: e.target.value })}>
                <option value="">{t(label)}</option>
                {options(key).map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </label>
          ))}
          <p className="lib-count" aria-live="polite">
            {t("libraryCount", { shown: shown.length, total: documents.length })}
          </p>
        </form>
      ) : null}
      {documents.length ? (
        <ul className="lib">
          {shown.map((d) => (
            <li key={d.id}>
              <span className="lib-icon" aria-hidden="true">
                <Icon name="book-open" />
              </span>
              <div className="lib-info">
                <b>{d.title}</b>
                <small>
                  {[d.kind, d.media, d.country, d.publisher, d.authors, d.year, `${d.pages} ${t("pages")}`].filter(Boolean).join(" · ")}
                </small>
              </div>
              <a className="btn btn-quiet btn-sm" href={d.url} target="_blank" rel="noopener" aria-label={`${t("openPdf")}: ${d.title}`}>
                <Icon name="external-link" />
                {t("openPdf")}
              </a>
            </li>
          ))}
        </ul>
      ) : (
        <p className="notice-plain">{t("noDocuments")}</p>
      )}
    </DocShell>
  );
}

/** «2026-12-09» → fecha larga en el idioma de la página. */
function formatDate(iso: string): string {
  return new Date(`${iso}T12:00:00`).toLocaleDateString(document.documentElement.lang || "es", { day: "numeric", month: "long", year: "numeric" });
}
