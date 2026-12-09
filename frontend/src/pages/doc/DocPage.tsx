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

export function LibraryPage() {
  const { documents = [] } = useApp();
  const t = useT();
  return (
    <DocShell>
      <div className="doc-head">
        <Mascot pose="montana" size={84} priority />
        <div>
          <h1>{t("libraryTitle")}</h1>
          <p className="lead">{t("libraryLead")}</p>
        </div>
      </div>
      {documents.length ? (
        <ul className="lib">
          {documents.map((d) => (
            <li key={d.id}>
              <span className="lib-icon" aria-hidden="true">
                <Icon name="book-open" />
              </span>
              <div className="lib-info">
                <b>{d.title}</b>
                <small>
                  {[d.kind, d.country, d.publisher, d.authors, d.year, `${d.pages} ${t("pages")}`].filter(Boolean).join(" · ")}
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
