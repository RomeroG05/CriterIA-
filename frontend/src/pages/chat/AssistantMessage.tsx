import { memo, useId, useRef, useState } from "react";
import { Icon, type IconName } from "../../components/Icon";
import { Mascot } from "../../components/Mascot";
import { useT } from "../../lib/i18n";
import type { Citation, Lang } from "../../lib/types";
import { useBusy, useChatActions, type BotItem } from "../../state/chat";
import { Markdown } from "./Markdown";
import { MessageActions } from "./MessageActions";
import { Reactions } from "./Reactions";
import { Thinking } from "./Thinking";

const LANGUAGE_LABEL: Record<Lang, string> = { es: "Español", en: "English", pt: "Português" };
const NOTICE: Partial<Record<string, IconName>> = {
  ambiguous: "circle-help",
  out_of_domain: "ban",
  no_evidence: "file-x",
  error: "triangle-alert",
};

export const AssistantMessage = memo(function AssistantMessage({ item, isLast, reactKey }: { item: BotItem; isLast: boolean; reactKey?: string }) {
  const t = useT();
  const busy = useBusy();
  const actions = useChatActions();
  const streamedOnce = useRef(false);
  if (item.phase === "streaming") streamedOnce.current = true;

  const thinking = item.phase === "thinking";
  const notice = item.status ? NOTICE[item.status] : undefined;
  const done = item.phase === "done";

  return (
    <article className="msg bot" data-fresh={item.fresh || undefined} data-phase={item.phase}>
      <div className="bot-avatar" data-thinking={thinking || undefined} aria-hidden="true">
        <Mascot pose="explorador" size={36} className="pose pose-main" />
        <Mascot pose="estudia" size={36} className="pose pose-think" />
        <svg className="orbit" viewBox="0 0 48 48">
          <circle cx="24" cy="24" r="22.5" />
        </svg>
      </div>
      <div className="msg-body">
        {reactKey ? <Reactions target={reactKey} side="end" /> : null}
        <div className="msg-meta">
          <span className="who" translate="no">
            CriterIA
          </span>
          {item.language ? (
            <span className="tag" title={t("languageDetected")}>
              {LANGUAGE_LABEL[item.language]}
            </span>
          ) : null}
          {done && item.status === "answer" ? <span className="tag tag-mode">{t(`mode${item.mode}`)}</span> : null}
          {item.translating ? (
            <span className="tag tag-live" role="status">
              {t("translating")}
            </span>
          ) : null}
        </div>

        {thinking ? (
          <Thinking stage={item.stage} startedAt={item.startedAt} found={item.sourcesFound} />
        ) : notice ? (
          <div className={`notice notice-${item.status}`} data-fresh={item.fresh || undefined}>
            <Icon name={notice} />
            <div className="notice-text">
              <Markdown text={item.text} citations={[]} fresh={false} reveal={false} streaming={false} />
              {item.retry ? (
                <button type="button" className="btn btn-quiet btn-sm" disabled={busy} onClick={() => actions.retry(item.key)}>
                  <Icon name="rotate-ccw" className="spin-once" />
                  {t("retry")}
                </button>
              ) : null}
            </div>
          </div>
        ) : (
          <Markdown
            text={item.text}
            citations={item.citations}
            fresh={item.fresh}
            reveal={item.fresh && streamedOnce.current}
            streaming={item.phase === "streaming"}
          />
        )}

        {item.phase === "stopped" ? <p className="stopped-note">{t("stopped")}</p> : null}
        {done && item.citations.length ? <Sources citations={item.citations} fresh={item.fresh} /> : null}
        {item.assets.length ? <Assets item={item} /> : null}
        {done && item.status === "answer" ? <MessageActions item={item} isLast={isLast} reactKey={reactKey} /> : null}
        {isLast && done && item.suggestions.length && !busy ? <Suggestions item={item} /> : null}
      </div>
    </article>
  );
});

function Sources({ citations, fresh }: { citations: Citation[]; fresh: boolean }) {
  const t = useT();
  const [open, setOpen] = useState(true);
  const id = useId();
  return (
    <div className="sources" data-open={open || undefined} data-fresh={fresh || undefined}>
      <button type="button" className="sources-toggle" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>
        <span>{t("sources")}</span>
        <span className="count">{citations.length}</span>
        <Icon name="chevron-down" className="chev" />
      </button>
      <div className="sources-panel" id={id} inert={!open}>
        <div className="sources-grid">
          {citations.map((c) => (
            <button
              key={c.number}
              type="button"
              className="src-card"
              data-n={c.number}
              data-chunk={c.chunk_id ?? undefined}
              disabled={!c.chunk_id}
              title={c.quote || undefined}
            >
              <span className="n">{c.number}</span>
              <span className="src-info">
                <b>{c.title}</b>
                <small>
                  {c.section ? `${c.section} · ` : ""}
                  {t("page")} {c.page} · {Math.round(c.similarity * 100)}% {t("similarity")}
                </small>
              </span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

function Assets({ item }: { item: BotItem }) {
  const t = useT();
  const actions = useChatActions();
  const [removing, setRemoving] = useState<string | null>(null);
  const labels: Record<string, string> = {
    image: t("visualInfographic"),
    concept_map: t("visualConceptMap"),
    ishikawa: t("visualIshikawa"),
    comparison: t("visualComparison"),
    audio: t("audio"),
  };
  return (
    <div className="assets">
      {item.assets.map((asset) => (
        <div key={asset.url} className={`asset ${asset.kind === "audio" ? "asset-audio" : "asset-image"}`} data-leaving={removing === asset.url || undefined}>
          {asset.kind === "audio" ? (
            <audio controls preload="none" src={asset.url} aria-label={labels.audio} />
          ) : (
            <a href={asset.url} target="_blank" rel="noopener" aria-label={labels[asset.kind]}>
              <img src={asset.url} alt={labels[asset.kind]} loading="lazy" decoding="async" />
            </a>
          )}
          {asset.delete_url ? (
            <button
              type="button"
              className="icon-btn asset-del"
              aria-label={`${t("removeAsset")}: ${labels[asset.kind]}`}
              title={t("removeAsset")}
              disabled={removing === asset.url}
              onClick={async () => {
                setRemoving(asset.url);
                const ok = await actions.removeAsset(item, asset);
                if (!ok) setRemoving(null);
              }}
            >
              <Icon name="trash" />
            </button>
          ) : null}
        </div>
      ))}
    </div>
  );
}

function Suggestions({ item }: { item: BotItem }) {
  const actions = useChatActions();
  return (
    <div className="suggest">
      {item.suggestions.map((s) => (
        <button
          key={s.label}
          type="button"
          className={s.end ? "suggest-chip end" : "suggest-chip"}
          onClick={() => {
            actions.setMode(s.mode);
            void actions.send(s.prompt);
          }}
        >
          {s.label}
          {s.end ? null : <Icon name="arrow-up" />}
        </button>
      ))}
    </div>
  );
}
