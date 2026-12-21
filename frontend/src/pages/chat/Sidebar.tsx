import { memo, useDeferredValue, useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type MouseEvent, type ReactNode } from "react";
import { Brand } from "../../components/Brand";
import { Dialog } from "../../components/Dialog";
import { Icon, type IconName } from "../../components/Icon";
import { LanguageSwitch, ThemeToggle } from "../../components/Prefs";
import { useT } from "../../lib/i18n";
import type { HistoryGroup, HistoryItem, Lang } from "../../lib/types";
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

// «about»: la presentación solo se abre sola en la primera visita (chat/views.py); desde el menú de cuenta se vuelve a ella.
const COPY: Record<Lang, { about: string; guest: string; account: string }> = {
  es: { about: "Qué es CriterIA", guest: "Invitado", account: "Cuenta y ajustes" },
  en: { about: "What is CriterIA", guest: "Guest", account: "Account and settings" },
  pt: { about: "O que é o CriterIA", guest: "Convidado", account: "Conta e ajustes" },
};

// Íconos de los principios, en el orden en que los entrega Django: veracidad, transparencia, autoría, privacidad,
// independencia, pluralismo y responsabilidad.
const PRINCIPLE_ICONS: IconName[] = ["shield", "eye", "pencil", "lock", "layers", "users", "award"];

// Memo: mientras llega una respuesta el estado del chat cambia en cada fotograma; la barra no necesita enterarse.
const SidebarView = memo(function SidebarView({ drawerMode, open, onClose, history, activeId, mode }: ViewProps) {
  const { user, urls, principles = [] } = useApp();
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

  const hasHistory = history.some((group) => group.items.length > 0);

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
        <Fold id="principles" title={t("principles")} defaultOpen={!hasHistory}>
          <ul className="sb-principles">
            {principles.map((name, index) => (
              <li key={name}>
                <button type="button" className="chip" onClick={() => pickPrinciple(name)}>
                  <Icon name={PRINCIPLE_ICONS[index] ?? "scale"} />
                  {name}
                </button>
              </li>
            ))}
          </ul>
        </Fold>

        <ExploreCorpus onPick={drawerMode ? onClose : undefined} defaultOpen={!hasHistory} />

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

      {/* Tema claro: el campus en sepia, detrás del pie de la barra (decorativo, no ocupa sitio). */}
      <img className="sb-art" src={asset("img/tema/sidebar-claro.webp")} alt="" aria-hidden="true" loading="lazy" decoding="async" />
      <div className="sb-foot">
        <AccountMenu />
      </div>
    </aside>
  );
});

/** Categorías del corpus (tipo de documento, tipo de medio, país) y casos. Cada una deja empezada la pregunta en el
 * compositor con su valor entre «»: el usuario la completa con su tema y la búsqueda se limita a esos documentos. */
function ExploreCorpus({ onPick, defaultOpen }: { onPick?: () => void; defaultOpen: boolean }) {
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
  const groups: {
    key: string;
    label: string;
    values: string[];
    prompt: string;
  }[] = [
    {
      key: "kind",
      label: t("byKind"),
      values: corpus.categories.kinds,
      prompt: "kindPrompt",
    },
    {
      key: "media",
      label: t("byMedia"),
      values: corpus.categories.media,
      prompt: "mediaPrompt",
    },
    {
      key: "country",
      label: t("byCountry"),
      values: corpus.categories.countries,
      prompt: "countryPrompt",
    },
  ];
  return (
    <Fold id="explore" title={t("explore")} defaultOpen={defaultOpen}>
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
    </Fold>
  );
}

/** Sección plegable de la barra. Abierta por defecto para quien aún no tiene historial; después, cada persona la deja
 * como prefiera (se recuerda en este navegador). */
function Fold({ id, title, defaultOpen, children }: { id: string; title: string; defaultOpen: boolean; children: ReactNode }) {
  const key = `criteria:sb:${id}`;
  const [open, setOpen] = useState(() => {
    try {
      const saved = localStorage.getItem(key);
      return saved === null ? defaultOpen : saved === "1";
    } catch {
      return defaultOpen;
    }
  });
  return (
    <details
      className="sb-section sb-fold"
      open={open}
      onToggle={(event) => {
        const next = event.currentTarget.open;
        if (next === open) return;
        setOpen(next);
        try {
          localStorage.setItem(key, next ? "1" : "0");
        } catch {
          /* sin almacenamiento: vale para esta visita */
        }
      }}
    >
      <summary>
        <h2 className="sb-heading" id={`sb-${id}`}>
          {title}
        </h2>
        <Icon name="chevron-right" />
      </summary>
      {children}
    </details>
  );
}

/** Pie de la barra: una fila con la persona; al pulsarla, un panel hacia arriba con su perfil, las páginas de consulta,
 * idioma, tema y salir. Patrón de divulgación (botón + panel), no role=menu: el panel lleva enlaces y formularios. */
function AccountMenu() {
  const { user, urls, lang, csrf } = useApp();
  const t = useT();
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const copy = COPY[lang];

  useEffect(() => {
    if (!open) return;
    const away = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);

  const onKey = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "Escape" || !open) return;
    event.stopPropagation(); // que no cierre también el cajón en el celular
    setOpen(false);
    button.current?.focus();
  };

  return (
    <div className="account" ref={root} onKeyDown={onKey}>
      <button
        ref={button}
        type="button"
        className="account-btn"
        aria-expanded={open}
        aria-controls="sb-account"
        title={copy.account}
        onClick={() => setOpen(!open)}
      >
        <span className="avatar-u" data-guest={user.authenticated ? undefined : ""} aria-hidden="true">
          {user.authenticated ? user.initials : <Icon name="user" />}
        </span>
        <span className="u-name">{user.authenticated ? user.name : copy.guest}</span>
        <span className="sr-only">{copy.account}</span>
        <Icon name="chevron-down" />
      </button>
      <div id="sb-account" className="account-panel" hidden={!open}>
        <nav aria-label={copy.account}>
          {user.authenticated ? (
            <a href={urls.profile}>
              <Icon name="user" />
              {t("myProfile")}
            </a>
          ) : null}
          <a href={urls.landing}>
            <Icon name="message-square" />
            {copy.about}
          </a>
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
        <div className="account-prefs">
          <LanguageSwitch />
          <ThemeToggle />
        </div>
        {user.authenticated ? (
          <form action={urls.logout} method="post">
            <input type="hidden" name="csrfmiddlewaretoken" value={csrf} />
            <button className="account-row">
              <Icon name="log-out" />
              {t("logout")}
            </button>
          </form>
        ) : (
          <a className="account-row" href={urls.login}>
            <Icon name="arrow-right" />
            {t("login")}
          </a>
        )}
      </div>
    </div>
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
    ? history
        .map((g) => ({
          ...g,
          items: g.items.filter((c) => c.title.toLowerCase().includes(deferred)),
        }))
        .filter((g) => g.items.length)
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
              <HistoryRow key={item.id} item={item} active={item.id === activeId} onPick={onPick} onDelete={() => setPendingDelete(item)} />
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
  const saving = useRef(false);

  useEffect(() => {
    if (editing) {
      saving.current = false;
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
    // Enter envía el formulario y, al desmontarse el campo, el navegador puede emitir también su blur (con el manejador
    // de la renderización anterior): un solo guardado.
    if (saving.current) return;
    saving.current = true;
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
              saving.current = true; // cancelar: el blur del desmontaje no debe guardar el borrador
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
      <a href={item.url} title={item.title} aria-current={active ? "page" : undefined} onClick={open}>
        {item.title}
      </a>
      <span className="hist-tools">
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
        <button
          type="button"
          className="icon-btn rail sm"
          aria-label={`${t("deleteAction")}: ${item.title}`}
          title={t("deleteAction")}
          onClick={onDelete}
        >
          <Icon name="trash" />
        </button>
      </span>
    </div>
  );
}
