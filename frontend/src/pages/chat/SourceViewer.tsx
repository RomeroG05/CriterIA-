import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent } from "react";
import { CopyButton } from "../../components/CopyButton";
import { Dialog } from "../../components/Dialog";
import { Icon } from "../../components/Icon";
import { api } from "../../lib/endpoints";
import { useT } from "../../lib/i18n";
import { reducedMotion, SHEET_VIEWER, useMedia } from "../../lib/motion";
import type { SourceDetail } from "../../lib/types";
import { useViewer, ZOOM_MAX, ZOOM_MIN } from "../../state/viewer";

export function SourceViewer() {
  const viewer = useViewer();
  const sheet = useMedia(SHEET_VIEWER);
  const [leaving, setLeaving] = useState(false);
  const [citing, setCiting] = useState(false);
  const closing = useRef(0);

  // Una fuente nueva (o el visor ya cerrado) cancela el cierre animado pendiente: si no, cerraría la recién abierta.
  useEffect(() => {
    clearTimeout(closing.current);
    setLeaving(false);
  }, [viewer.source, viewer.loading]);
  useEffect(() => () => clearTimeout(closing.current), []);

  const close = () => {
    if (reducedMotion()) return viewer.close();
    setLeaving(true);
    clearTimeout(closing.current);
    closing.current = window.setTimeout(viewer.close, 200);
  };

  if (!viewer.source) return null;
  return (
    <>
      {sheet ? <div className="viewer-scrim" data-leaving={leaving || undefined} onClick={close} aria-hidden="true" /> : null}
      <ViewerPanel source={viewer.source} sheet={sheet} leaving={leaving} onClose={close} onCite={() => setCiting(true)} />
      <CiteDialog source={viewer.source} open={citing} onClose={() => setCiting(false)} />
    </>
  );
}

interface PanelProps {
  source: SourceDetail;
  sheet: boolean;
  leaving: boolean;
  onClose: () => void;
  onCite: () => void;
}

function ViewerPanel({ source, sheet, leaving, onClose, onCite }: PanelProps) {
  const t = useT();
  const { page, zoom, goTo, zoomBy } = useViewer();
  const docRef = useRef<HTMLDivElement>(null);
  const sheetRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const [loaded, setLoaded] = useState<string | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const src = api.page(source.document_id, page);
  const onCitedPage = page === source.page;

  useEffect(() => {
    closeRef.current?.focus({ preventScroll: true });
  }, [source.chunk_id]);

  // Precarga las páginas vecinas para que pasar de página sea inmediato.
  useEffect(() => {
    for (const n of [page - 1, page + 1]) if (n >= 1 && n <= source.pages) new Image().src = api.page(source.document_id, n);
  }, [page, source]);

  // Al abrir en la página citada, el pasaje queda a la vista.
  useLayoutEffect(() => {
    if (loaded !== src || !onCitedPage) return;
    const first = source.bboxes[0];
    if (first && docRef.current && sheetRef.current) docRef.current.scrollTop = first[1] * sheetRef.current.offsetHeight - 48;
  }, [loaded, src, onCitedPage, source]);

  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key === "Escape") {
      event.stopPropagation();
      onClose();
    }
  };

  const meta = [source.authors, source.year, `SHA-256 ${source.sha256.slice(0, 16)}…`].filter(Boolean).join(" · ");
  const place = [source.kind, source.country, source.publisher, source.section, `${t("page")} ${source.page}`].filter(Boolean).join(" · ");
  return (
    <aside className="viewer" data-sheet={sheet || undefined} data-leaving={leaving || undefined} aria-label={t("source")} onKeyDown={onKeyDown}>
      <header className="v-head">
        <div className="v-title">
          <h2>{source.title}</h2>
          <small className="v-place">{place}</small>
          <small>
            <Icon name="check" />
            {t("sourceFound")}
          </small>
        </div>
        <button ref={closeRef} type="button" className="icon-btn" aria-label={t("close")} title={t("close")} onClick={onClose}>
          <Icon name="x" />
        </button>
      </header>
      <div className="v-tools">
        <button type="button" className="icon-btn" aria-label={t("prevPage")} title={t("prevPage")} disabled={page <= 1} onClick={() => goTo(page - 1)}>
          <Icon name="chevron-left" />
        </button>
        <span className="v-page" aria-live="polite">
          {page} / {source.pages}
        </span>
        <button
          type="button"
          className="icon-btn"
          aria-label={t("nextPage")}
          title={t("nextPage")}
          disabled={page >= source.pages}
          onClick={() => goTo(page + 1)}
        >
          <Icon name="chevron-right" />
        </button>
        {!onCitedPage ? (
          <button type="button" className="btn btn-quiet btn-sm" onClick={() => goTo(source.page)}>
            {t("page")} {source.page}
          </button>
        ) : null}
        <span className="spacer" />
        <button type="button" className="icon-btn" aria-label={t("zoomOut")} title={t("zoomOut")} disabled={zoom <= ZOOM_MIN} onClick={() => zoomBy(-20)}>
          <Icon name="zoom-out" />
        </button>
        <button type="button" className="icon-btn" aria-label={t("zoomIn")} title={t("zoomIn")} disabled={zoom >= ZOOM_MAX} onClick={() => zoomBy(20)}>
          <Icon name="zoom-in" />
        </button>
      </div>
      <div className="v-doc" ref={docRef} tabIndex={0} role="region" aria-label={`${source.title}, ${t("page")} ${page}`}>
        <div
          className="v-sheet"
          ref={sheetRef}
          style={{ width: `${zoom}%` }}
          data-loaded={loaded === src || undefined}
          data-failed={failed === src || undefined}
        >
          {failed === src ? (
            <p className="v-unavailable" role="status">
              {t("pageUnavailable")}
            </p>
          ) : (
            <img key={src} src={src} alt={`${source.title}, ${t("page")} ${page}`} onLoad={() => setLoaded(src)} onError={() => setFailed(src)} />
          )}
          {onCitedPage && loaded === src ? (
            <div className="v-marks" aria-hidden="true">
              {source.bboxes.map(([x0, y0, x1, y1], index) => (
                <span
                  key={index}
                  className="v-mark"
                  style={
                    {
                      left: `${x0 * 100}%`,
                      top: `${y0 * 100}%`,
                      width: `${(x1 - x0) * 100}%`,
                      height: `${(y1 - y0) * 100}%`,
                      "--i": Math.min(index, 12),
                    } as CSSProperties
                  }
                />
              ))}
            </div>
          ) : null}
        </div>
      </div>
      <div className="v-info">
        <blockquote tabIndex={0} aria-label={t("source")}>«{source.text}»</blockquote>
        <p className="v-meta">{meta}</p>
        <div className="v-actions">
          <button type="button" className="btn btn-primary btn-sm" onClick={onCite}>
            <Icon name="quote" />
            {t("cite")}
          </button>
          <a className="btn btn-quiet btn-sm" href={api.pdf(source.document_id, page)} target="_blank" rel="noopener">
            <Icon name="external-link" />
            {t("openPdf")}
          </a>
        </div>
      </div>
    </aside>
  );
}

function CiteDialog({ source, open, onClose }: { source: SourceDetail; open: boolean; onClose: () => void }) {
  const t = useT();
  const styles = source.citation.styles;
  const [active, setActive] = useState(styles[0]!.id);
  const tabs = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const [pill, setPill] = useState<{ x: number; w: number } | null>(null);
  const style = styles.find((s) => s.id === active) ?? styles[0]!;

  useEffect(() => setActive(styles[0]!.id), [source.chunk_id, styles]);

  // El <dialog> se abre después de este render: se mide cuando la lista ya tiene tamaño.
  useLayoutEffect(() => {
    const list = tabs.current;
    if (!open || !list) return;
    const measure = () => {
      const el = list.querySelector<HTMLElement>(`[data-id="${active}"]`);
      if (el?.offsetWidth) setPill({ x: el.offsetLeft, w: el.offsetWidth });
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(list);
    return () => observer.disconnect();
  }, [active, open]);

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const index = styles.findIndex((s) => s.id === active);
    const delta = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!delta) return;
    event.preventDefault();
    const next = styles[(index + delta + styles.length) % styles.length]!;
    setActive(next.id);
    tabs.current?.querySelector<HTMLElement>(`[data-id="${next.id}"]`)?.focus();
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={t("makeCitation")}
      footer={<CopyButton variant="button" text={() => box.current?.textContent ?? ""} label={t("copy")} doneLabel={t("copied")} />}
    >
      <div className="tabs" role="tablist" aria-label={t("makeCitation")} ref={tabs} onKeyDown={onKeyDown}>
        {pill ? <span className="tabs-pill" style={{ transform: `translateX(${pill.x}px)`, width: pill.w }} aria-hidden="true" /> : null}
        {styles.map((s) => (
          <button
            key={s.id}
            type="button"
            role="tab"
            data-id={s.id}
            id={`cite-tab-${s.id}`}
            aria-selected={s.id === active}
            aria-controls="cite-panel"
            tabIndex={s.id === active ? 0 : -1}
            onClick={() => setActive(s.id)}
          >
            {s.label}
          </button>
        ))}
      </div>
      <div
        id="cite-panel"
        role="tabpanel"
        aria-labelledby={`cite-tab-${style.id}`}
        className={style.code ? "cite-box code" : "cite-box"}
        ref={box}
        key={style.id}
        // El servidor escapa todos los metadatos (corpus/citations.py); solo añade <i> en los títulos.
        dangerouslySetInnerHTML={{ __html: style.html }}
      />
      <p className="cite-intext">
        {t("inText")}: <span>{source.citation.in_text}</span>
      </p>
      {source.citation.incomplete ? (
        <p className="cite-warn">
          <Icon name="triangle-alert" />
          {t("incompleteCitation")}
        </p>
      ) : null}
    </Dialog>
  );
}
