// Datos de la página actual (page-props) disponibles para cualquier componente.
import { createContext, use, type ReactNode } from "react";
import type { PageProps } from "../lib/types";

const AppContext = createContext<PageProps | null>(null);

export function AppProvider({ props, children }: { props: PageProps; children: ReactNode }) {
  return <AppContext value={props}>{children}</AppContext>;
}

export function useApp(): PageProps {
  const props = use(AppContext);
  if (!props) throw new Error("useApp fuera de AppProvider");
  return props;
}

/** URL de un archivo de static/ (lo resuelve Django: STATIC_URL). */
export function useStatic() {
  const { static: base } = useApp();
  return (path: string) => `${base}${path}`;
}
