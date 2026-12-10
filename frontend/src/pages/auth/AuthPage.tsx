// Acceso, registro, perfil y contraseña. Los formularios se envían como siempre (POST con CSRF a la misma URL):
// Django valida, muestra errores o redirige. React solo los dibuja a partir del formulario que la vista ya creó.
import { useState, type FormEvent } from "react";
import { Brand } from "../../components/Brand";
import { Icon } from "../../components/Icon";
import { Mascot } from "../../components/Mascot";
import { ThemeScene } from "../../components/ThemeScene";
import { LanguageSwitch, ThemeToggle } from "../../components/Prefs";
import { useT } from "../../lib/i18n";
import type { FormField, PageName } from "../../lib/types";
import { useApp } from "../../state/app";
import "./auth.css";

const HEADING: Partial<Record<PageName, string>> = {
  login: "login",
  register: "createAccount",
  profile: "myProfile",
  password: "changePassword",
};
const SUBMIT: Partial<Record<PageName, string>> = {
  login: "enter",
  register: "createAccount",
  profile: "save",
  password: "save",
};

export function AuthPage() {
  const { page, form, next, csrf, flash, urls, user } = useApp();
  const t = useT();
  const [pending, setPending] = useState(false);

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    if (pending) return event.preventDefault(); // un segundo envío no sale
    setPending(true);
  };

  return (
    <main className="auth">
      <aside className="auth-aside">
        <Brand pose="escudo" size={52} caption={t("institutional")} className="auth-brand" />
        <div className="auth-hero">
          <Mascot pose="saludo" size={148} className="auth-mascot" priority />
          <p className="auth-claim">{t("tagline")}</p>
          <ul className="auth-points">
            <li>
              <Icon name="book-open" />
              {t("modeCardA")}
            </li>
            <li>
              <Icon name="search" />
              {t("modeCardB")}
            </li>
            <li>
              <Icon name="scale" />
              {t("modeCardC")}
            </li>
          </ul>
        </div>
        <small className="auth-foot">Reto 2026 · UTPL</small>
      </aside>

      <div className="auth-main">
        <ThemeScene variant="page" />
        <section className="auth-card" aria-labelledby="auth-title">
          <h1 id="auth-title">{t(HEADING[page] ?? "login")}</h1>
          {page === "register" ? <p className="auth-lead">{t("registerLead")}</p> : null}
          {page === "profile" ? <p className="auth-lead">{user.email}</p> : null}
          {flash.map((message) => (
            <p key={message} className="form-ok" role="status">
              <Icon name="check" />
              {message}
            </p>
          ))}
          {form ? (
            <form method="post" className="form" onSubmit={onSubmit} noValidate={false}>
              <input type="hidden" name="csrfmiddlewaretoken" value={csrf} />
              {page === "login" ? <input type="hidden" name="next" value={next ?? ""} /> : null}
              {form.errors.length ? (
                <div className="form-err" role="alert">
                  {form.errors.map((error) => (
                    <p key={error}>{error}</p>
                  ))}
                </div>
              ) : null}
              {form.fields.map((field, index) => (
                <Field key={field.name} field={field} autoFocus={index === firstFocus(form.fields)} />
              ))}
              <button className="btn btn-primary btn-lg" data-pending={pending || undefined} aria-busy={pending || undefined}>
                <span className="swap" data-on={pending ? "b" : "a"}>
                  <span>{t(SUBMIT[page] ?? "enter")}</span>
                  <Icon name="loader" className="spinner" />
                </span>
              </button>
            </form>
          ) : null}
          <AltLinks />
        </section>
        <div className="auth-prefs">
          <LanguageSwitch />
          <ThemeToggle />
        </div>
      </div>
      <a className="sr-only" href={urls.home}>
        {t("backToChat")}
      </a>
    </main>
  );
}

/** Con errores, el foco va al primer campo con error; si no, al primero. */
function firstFocus(fields: FormField[]) {
  const withError = fields.findIndex((f) => f.errors.length);
  return withError >= 0 ? withError : fields.some((f) => f.attrs.autofocus) ? fields.findIndex((f) => f.attrs.autofocus) : 0;
}

function AltLinks() {
  const { page, urls } = useApp();
  const t = useT();
  if (page === "login")
    return (
      <>
        <p className="auth-alt">
          {t("noAccount")} <a href={urls.register}>{t("signUp")}</a>
        </p>
        <p className="auth-alt">
          <a href={urls.home}>{t("asGuest")}</a>
        </p>
      </>
    );
  if (page === "register")
    return (
      <>
        <p className="auth-privacy">
          {t("registerPrivacy")} <a href={`${urls.guide}#privacidad`}>{t("privacy")}</a>
        </p>
        <p className="auth-alt">
          {t("haveAccount")} <a href={urls.login}>{t("signIn")}</a>
        </p>
      </>
    );
  if (page === "password")
    return (
      <p className="auth-alt">
        <a href={urls.profile}>{t("backToProfile")}</a>
      </p>
    );
  return (
    <p className="auth-alt">
      <a href={urls.password}>{t("changePassword")}</a> · <a href={urls.home}>{t("backToChat")}</a>
    </p>
  );
}

function Field({ field, autoFocus }: { field: FormField; autoFocus: boolean }) {
  const t = useT();
  const errorId = `${field.id}-err`;
  const helpId = `${field.id}-help`;
  const invalid = field.errors.length > 0;
  const { autofocus: _ignored, ...attrs } = field.attrs;
  const common = {
    id: field.id,
    name: field.name,
    required: field.required,
    autoFocus,
    "aria-invalid": invalid || undefined,
    "aria-describedby": invalid ? errorId : field.help ? helpId : undefined,
  };
  return (
    <div className="field" data-invalid={invalid || undefined}>
      <div className="field-label">
        <label htmlFor={field.id}>{field.label}</label>
        {field.help && !invalid ? (
          <details className="help">
            <summary aria-label={t("help")}>?</summary>
            <div id={helpId} className="help-body" dangerouslySetInnerHTML={{ __html: field.help }} />
          </details>
        ) : null}
      </div>
      {field.type === "select" ? (
        <select {...common} defaultValue={field.options?.find((o) => o.selected)?.value}>
          {field.options?.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      ) : (
        <input
          {...common}
          type={field.type}
          defaultValue={field.value}
          maxLength={typeof attrs.maxlength === "string" || typeof attrs.maxlength === "number" ? Number(attrs.maxlength) : undefined}
          autoComplete={typeof attrs.autocomplete === "string" ? attrs.autocomplete : undefined}
          spellCheck={field.type === "email" || field.type === "password" ? false : undefined}
        />
      )}
      {invalid ? (
        <div className="field-err" id={errorId}>
          {field.errors.map((error) => (
            <p key={error}>
              <Icon name="triangle-alert" />
              {error}
            </p>
          ))}
        </div>
      ) : null}
    </div>
  );
}
