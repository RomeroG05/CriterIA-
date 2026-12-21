// Punto de entrada. Django decide la página (plantilla) y le pasa sus datos; aquí se monta el componente que toca.
import "@fontsource-variable/fraunces/full.css";
import "./styles/tokens.css";
import "./styles/base.css";
import { StrictMode, useEffect, type JSX } from "react";
import { createRoot } from "react-dom/client";
import { readBootstrap, readPageProps } from "./lib/boot";
import { I18nProvider } from "./lib/i18n";
import type { PageName } from "./lib/types";
import { AuthPage } from "./pages/auth/AuthPage";
import { ChatPage } from "./pages/chat/ChatPage";
import { GuidePage, LibraryPage } from "./pages/doc/DocPage";
import { LandingPage } from "./pages/landing/LandingPage";
import { AppProvider } from "./state/app";
import { ToastProvider, useToast } from "./state/toast";

const PAGES: Record<PageName, () => JSX.Element> = {
  chat: ChatPage,
  login: AuthPage,
  register: AuthPage,
  profile: AuthPage,
  password: AuthPage,
  library: LibraryPage,
  doc: GuidePage,
  landing: LandingPage,
};

/** Mensajes de Django (messages framework) como avisos, salvo en el acceso, que los muestra en la tarjeta. */
function Flash({ messages, page }: { messages: string[]; page: PageName }) {
  const toast = useToast();
  useEffect(() => {
    if (page === "chat" || page === "library" || page === "doc") messages.forEach(toast);
  }, [messages, page, toast]);
  return null;
}

const props = readPageProps();
const root = document.getElementById("root");
if (props && root) {
  const strings = { ...(readBootstrap()?.i18n ?? {}), ...props.t };
  const Page = PAGES[props.page];
  document.documentElement.dataset.page = props.page;
  createRoot(root).render(
    <StrictMode>
      <AppProvider props={props}>
        <I18nProvider strings={strings}>
          <ToastProvider>
            <Page />
            <Flash messages={props.flash} page={props.page} />
          </ToastProvider>
        </I18nProvider>
      </AppProvider>
    </StrictMode>,
  );
}
