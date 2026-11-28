// Idioma (formulario de Django /i18n/setlang/, con su CSRF) y tema.
import { useT } from "../lib/i18n";
import { useTheme } from "../lib/theme";
import { useApp } from "../state/app";
import { Icon } from "./Icon";

export function LanguageSwitch({ tone }: { tone?: "rail" }) {
  const { urls, csrf, path, languages, lang } = useApp();
  const t = useT();
  return (
    <form action={urls.setLanguage} method="post" className={`lang-switch ${tone ?? ""}`} aria-label={t("language")}>
      <input type="hidden" name="csrfmiddlewaretoken" value={csrf} />
      <input type="hidden" name="next" value={path} />
      {languages.map((language) => (
        <button
          key={language.code}
          name="language"
          value={language.code}
          title={language.name}
          aria-label={language.name}
          aria-current={language.code === lang ? "true" : undefined}
        >
          {language.code.toUpperCase()}
        </button>
      ))}
    </form>
  );
}

export function ThemeToggle({ tone }: { tone?: "rail" }) {
  const { dark, toggle } = useTheme();
  const t = useT();
  return (
    <button
      type="button"
      className={`icon-btn ${tone ?? ""}`}
      aria-label={t("theme")}
      title={t("theme")}
      onClick={(event) => toggle(event.currentTarget)}
    >
      <span className="swap" data-on={dark ? "a" : "b"}>
        <Icon name="sun" />
        <Icon name="moon" />
      </span>
    </button>
  );
}
