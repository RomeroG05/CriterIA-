import { memo, useDeferredValue, useEffect, useRef, useState, ViewTransition, type FormEvent, type MouseEvent } from "react";
import { Brand } from "../../components/Brand";
import { Dialog } from "../../components/Dialog";
import { Icon, type IconName } from "../../components/Icon";
import { LanguageSwitch, ThemeToggle } from "../../components/Prefs";
import { useT } from "../../lib/i18n";
import type { HistoryGroup, HistoryItem } from "../../lib/types";
import { useApp, useStatic } from "../../state/app";
import { useChatActions, useChatMeta } from "../../state/chat";
import { useToast } from "../../state/toast";

interface Props {
  drawerMode: boolean;
  open: boolean;
  onClose: () => void;
}

export function Sidebar({ drawerMode, open, onClose }: Props) {
  const { history, conversationId, mode } = useChatMeta();
  return <SidebarView drawerMode={drawerMode} open={open} onClose={onClose} history={history} activeId={conversationId} mode={mode} />;
}

interface ViewProps extends Props {
  history: HistoryGroup[];
  activeId: string | null;
  mode: string;
}

// Íconos de los principios, en el orden en que los entrega Django: veracidad, transparencia, autoría, privacidad,
// independencia, pluralismo y responsabilidad.
const PRINCIPLE_ICONS: IconName[] = ["shield", "eye", "pencil", "lock", "layers", "users", "award"];

// Memo: mientras llega una respuesta el estado del chat cambia en cada fotograma; la barra no necesita enterarse.
const SidebarView = memo(function SidebarView({ drawerMode, open, onClose, history, activeId, mode }: ViewProps) {
  const { user, urls, principles = [], csrf } = useApp();
  const asset = useStatic();
  const t = useT();
  const actions = useChatActions();
  const ref = useRef<HTMLElement>(null);

  // En modo cajón, el foco entra al abrir y la barra queda inerte al cerrar.
  useEffect(() => {
    if (drawerMode && open) ref.current?.querySelector<HTMLElement>(".btn-new")?.focus();
  }, [drawerMode, open]);

  const goHome = (event: MouseEvent<HTMLAnchorElement>) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return;
    event.preventDefault();
    void actions.navigate(urls.home);
    if (drawerMode) onClose();
  };

  const pickPrinciple = (name: string) => {
    const template = mode === "B" ? t("casePrinciple") : mode === "C" ? t("dilemmaPrinciple") : t("conceptPrinciple");
    actions.composer.current?.set(template.replace("%(name)s", name));
    if (drawerMode) onClose();
    actions.composer.current?.focus();
  };

  return (
    <aside
      ref={ref}
      className="sidebar"
      aria-label={t("menu")}
      data-open={open || undefined}
      inert={drawerMode && !open}
    >
      <div className="sb-head">
        <Brand caption="Reto 2026 · UTPL" onNavigate={goHome} />
        <button type="button" className="icon-btn rail" aria-label={t("closeMenu")} title={t("closeMenu")} onClick={onClose}>
          <Icon name="panel-left" />
        </button>
      </div>

      <a className="btn-new" href={urls.home} onClick={goHome}>
        <Icon name="plus" />
        {t("newChat")}
      </a>

      <div className="sb-scroll">
        <section className="sb-section" aria-labelledby="sb-principles">
          <h2 className="sb-heading" id="sb-principles">
            {t("principles")}
          </h2>
          <div className="chips">
            {principles.map((name, index) => (
              <button key={name} type="button" className="chip" onClick={() => pickPrinciple(name)}>
                <Icon name={PRINCIPLE_ICONS[index] ?? "scale"} />
                {name}
              </button>
            ))}
          </div>
        </section>

        <ExploreCorpus onPick={drawerMode ? onClose : undefined} />

        {user.authenticated ? (
          <HistoryNav history={history} activeId={activeId} onPick={drawerMode ? onClose : undefined} />
        ) : (
          <div className="guest-card">
            <Icon name="history" />
            <p>
              <b>{t("guestTitle")}</b> {t("guestBody")}
            </p>
            <div className="guest-actions">
              <a className="btn btn-primary btn-sm" href={urls.register}>
                {t("createAccount")}
              </a>
              <a className="btn btn-quiet btn-sm rail" href={urls.login}>
                {t("login")}
              </a>
            </div>
          </div>
        )}
      </div>

      {/* Tema claro: la ilustración del campus, fundida al pie de la barra (decorativa). */}
      <img className="sb-art" src={asset("img/tema/sidebar-claro.webp")} alt="" aria-hidden="true" loading="lazy" decoding="async" />
      <div className="sb-foot">
        <nav className="sb-links" aria-label={t("guide")}>
          <a href={urls.library}>
            <Icon name="book-open" />
            {t("library")}
          </a>
          <a href={urls.guide}>
            <Icon name="circle-help" />
            {t("guide")}
          </a>
          <a href={`${urls.guide}#privacidad`}>
            <Icon name="lock" />
            {t("privacy")}
          </a>
        </nav>
        {user.authenticated ? (
          <div className="user-row">
            <a className="user" href={urls.profile} title={t("myProfile")}>
              <span className="avatar-u" aria-hidden="true">
                {user.initials}
              </span>
              <span className="u-name">{user.name}</span>
            </a>
            <form action={urls.logout} method="post">
              <input type="hidden" name="csrfmiddlewaretoken" value={csrf} />
              <button className="icon-btn rail" aria-label={t("logout")} title={t("logout")}>
                <Icon name="log-out" />
              </button>
            </form>
          </div>
        ) : null}
        <div className="sb-prefs">
          <LanguageSwitch tone="rail" />
          <ThemeToggle tone="rail" />
        </div>
      </div>
    </aside>
  );
});

/** Categorías del corpus (tipo de documento, tipo de medio, país) y casos. Cada una deja empezada la pregunta en el
 * compositor con su valor entre «»: el usuario la completa con su tema y la búsqueda se limita a esos documentos. */
function ExploreCorpus({ onPick }: { onPick?: () => void }) {
  const { corpus } = useApp();
  const t = useT();
  const actions = useChatActions();
  if (!corpus) return null;
  const start = (text: string, mode?: "B") => {
    if (mode) actions.setMode(mode);
    actions.composer.current?.set(text);
    onPick?.();
    actions.composer.current?.focus();
  };
  const groups: { key: string; label: string; values: string[]; prompt: string }[] = [
    { key: "kind", label: t("byKind"), values: corpus.categories.kinds, prompt: "kindPrompt" },
    { key: "media", label: t("byMedia"), values: corpus.categories.media, prompt: "mediaPrompt" },
    { key: "country", label: t("byCountry"), values: corpus.categories.countries, prompt: "countryPrompt" },
  ];
  return (
    <section className="sb-section" aria-labelledby="sb-explore">
      <h2 className="sb-heading" id="sb-explore">
        {t("explore")}
      </h2>
      {groups
        .filter((group) => group.values.length)
        .map((group) => (
          <details key={group.key} className="sb-group">
            <summary>
              <Icon name="chevron-right" />
              {group.label}
            </summary>
            <div className="chips">
              {group.values.map((value) => (
                <button key={value} type="button" className="chip" onClick={() => start(t(group.prompt, { name: value }))}>
                  {value}
                </button>
              ))}
            </div>
          </details>
        ))}
      <div className="chips sb-cases">
        <button type="button" className="chip" onClick={() => start(t("casesPrompt"), "B")}>
          <Icon name="search" />
          {t("cases")}
        </button>
      </div>
    </section>
  );
}

function HistoryNav({ history, activeId, onPick }: { history: HistoryGroup[]; activeId: string | null; onPick?: () => void }) {
  const t = useT();
  const [query, setQuery] = useState("");
  const deferred = useDeferredValue(query.trim().toLowerCase());
  const [pendingDelete, setPendingDelete] = useState<HistoryItem | null>(null);
  const actions = useChatActions();
  const toast = useToast();

  const groups = deferred
    ? history.map((g) => ({ ...g, items: g.items.filter((c) => c.title.toLowerCase().includes(deferred)) })).filter((g) => g.items.length)
    : history;

  const confirmDelete = async () => {
    const item = pendingDelete;
    setPendingDelete(null);
    if (item && !(await actions.remove(item.id))) toast(t("genError"));
  };

  return (
    <section className="sb-section" aria-labelledby="sb-history">
      <h2 className="sb-heading" id="sb-history">
        {t("history")}
      </h2>
      <label className="sb-search">
        <Icon name="search" />
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={t("searchHistory")}
          aria-label={t("searchHistory")}
          autoComplete="off"
          spellCheck={false}
        />
      </label>
      <nav aria-label={t("history")}>
        {groups.map((group) => (
          <div className="hist-group" key={group.label} role="group" aria-label={group.label}>
            <h3>{group.label}</h3>
            {group.items.map((item) => (
              <HistoryRow
                key={item.id}
                item={item}
                active={item.id === activeId}
                onPick={onPick}
                onDelete={() => setPendingDelete(item)}
              />
            ))}
          </div>
        ))}
        {deferred && !groups.length ? <p className="sb-empty">{t("noResults")}</p> : null}
      </nav>
      <Dialog
        open={!!pendingDelete}
        onClose={() => setPendingDelete(null)}
        title={t("confirmDelete")}
        size="sm"
        tone={{ icon: "trash", kind: "danger" }}
        footer={
          <>
            <button type="button" className="btn btn-quiet" onClick={() => setPendingDelete(null)}>
              {t("cancel")}
            </button>
            <button type="button" className="btn btn-danger" onClick={confirmDelete}>
              <Icon name="trash" />
              {t("deleteAction")}
            </button>
          </>
        }
      >
        <p className="dialog-text">
          <b>«{pendingDelete?.title}»</b> {t("cannotUndo")}
        </p>
      </Dialog>
    </section>
  );
}

interface RowProps {
  item: HistoryItem;
  active: boolean;
  onPick?: () => void;
  onDelete: () => void;
}

function HistoryRow({ item, active, onPick, onDelete }: RowProps) {
  const t = useT();
  const actions = useChatActions();
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(item.title);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (editing) {
      input.current?.focus();
      input.current?.select();
    }
  }, [editing]);

  const open = (event: MouseEvent<HTMLAnchorElement>) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return;
    event.preventDefault();
    if (!active) void actions.navigate(item.url);
    onPick?.();
  };

  const save = async (event?: FormEvent) => {
    event?.preventDefault();
    const title = draft.trim();
    setEditing(false);
    if (!title || title === item.title) return setDraft(item.title);
    if (!(await actions.rename(item.id, title))) {
      setDraft(item.title);
      toast(t("genError"));
    }
  };

  if (editing) {
    return (
      <form className="hist-item editing" onSubmit={save}>
        <input
          ref={input}
          value={draft}
          maxLength={120}
          aria-label={t("rename")}
          onChange={(event) => setDraft(event.target.value)}
          onBlur={() => void save()}
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              event.stopPropagation();
              setDraft(item.title);
              setEditing(false);
            }
          }}
        />
      </form>
    );
  }

  return (
    <div className="hist-item" data-active={active || undefined} data-fresh={item.fresh || undefined}>
      {active ? (
        <ViewTransition name="history-active" share="history-slide" default="none">
          <span className="hist-active" aria-hidden="true" />
        </ViewTransition>
      ) : null}
      <a href={item.url} title={item.title} aria-current={active ? "page" : undefined} onClick={open}>
        {item.title}
      </a>
      <button
        type="button"
        className="icon-btn rail sm"
        aria-label={`${t("renameAction")}: ${item.title}`}
        title={t("renameAction")}
        onClick={() => {
          setDraft(item.title);
          setEditing(true);
        }}
      >
        <Icon name="pencil" />
      </button>
      <button type="button" className="icon-btn rail sm" aria-label={`${t("deleteAction")}: ${item.title}`} title={t("deleteAction")} onClick={onDelete}>
        <Icon name="trash" />
      </button>
    </div>
  );
}
