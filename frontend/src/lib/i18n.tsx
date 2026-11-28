// Textos de la interfaz: los de la vista del chat (`bootstrap.i18n`) más los de la plantilla (`page-props.t`).
import { createContext, use, type ReactNode } from "react";

type Strings = Record<string, string>;
const I18nContext = createContext<Strings>({});

export function I18nProvider({ strings, children }: { strings: Strings; children: ReactNode }) {
  return <I18nContext value={strings}>{children}</I18nContext>;
}

export function useT() {
  const strings = use(I18nContext);
  return (key: string, vars?: Record<string, string | number>) => {
    let text = strings[key] ?? key;
    if (vars) for (const [name, value] of Object.entries(vars)) text = text.replace(`%(${name})s`, String(value));
    return text;
  };
}

/** El diccionario completo, para código que no es un componente (mensajes de error del stream). */
export const useStrings = () => use(I18nContext);
