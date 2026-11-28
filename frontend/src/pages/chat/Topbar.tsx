import { useEffect, useState } from "react";
import { Icon } from "../../components/Icon";
import { api } from "../../lib/endpoints";
import { useT } from "../../lib/i18n";
import { useChatMeta } from "../../state/chat";

interface Status {
  online: boolean;
  documents: number;
}

export function Topbar({ showMenu, onMenu }: { showMenu: boolean; onMenu: () => void }) {
  const t = useT();
  const { title, conversationId } = useChatMeta();
  const [status, setStatus] = useState<Status | null | "error">(null);

  useEffect(() => {
    const controller = new AbortController();
    fetch(api.status, { signal: controller.signal, credentials: "same-origin" })
      .then((r) => r.json() as Promise<Status>)
      .then(setStatus)
      .catch((error: Error) => error.name !== "AbortError" && setStatus("error"));
    return () => controller.abort();
  }, []);

  const online = status !== null && status !== "error" && status.online;
  const label =
    status === null
      ? ""
      : status === "error"
        ? t("aiOffline")
        : `${status.online ? t("aiOnline") : t("aiOffline")} · ${status.documents} ${t("documents")}`;

  return (
    <header className="topbar">
      {showMenu ? (
        <button type="button" className="icon-btn" aria-label={t("openMenu")} title={t("openMenu")} onClick={onMenu}>
          <Icon name="menu" />
        </button>
      ) : null}
      <h1 className="top-title">{title || t("defaultTitle")}</h1>
      <span className="status" data-state={status === null ? "loading" : online ? "ok" : "bad"} title={label} role="status">
        <i className="dot" aria-hidden="true" />
        <span className="status-text">{label}</span>
      </span>
      {conversationId ? (
        <a className="btn btn-quiet btn-sm export" href={api.exportPdf(conversationId)} download>
          <Icon name="file-down" />
          <span>{t("export")}</span>
        </a>
      ) : null}
    </header>
  );
}
