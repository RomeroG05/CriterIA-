import { addTransitionType, startTransition, useCallback, useEffect, useState, ViewTransition } from "react";
import { AmbientBackground } from "../../components/AmbientBackground";
import { activity } from "../../lib/activity";
import { readBootstrap } from "../../lib/boot";
import { useStrings, useT } from "../../lib/i18n";
import { DRAWER, useMedia } from "../../lib/motion";
import { useApp } from "../../state/app";
import { ChatProvider, useChatMeta } from "../../state/chat";
import { useStickerData } from "../../state/stickers";
import { ViewerProvider } from "../../state/viewer";
import { Composer } from "./Composer";
import { Sidebar } from "./Sidebar";
import { SourceViewer } from "./SourceViewer";
import { Thread } from "./Thread";
import { Topbar } from "./Topbar";
import { VoiceMode } from "./voice/VoiceMode";
import { WelcomeMore } from "./Welcome";
import "./chat.css";

export function ChatPage() {
  const props = useApp();
  const strings = useStrings();
  const [bootstrap] = useState(() => readBootstrap()!);
  return (
    <ChatProvider bootstrap={bootstrap} history={props.history ?? []} strings={strings}>
      <ViewerProvider>
        <ChatLayout />
      </ViewerProvider>
    </ChatProvider>
  );
}

function ChatLayout() {
  const { user } = useApp();
  const { hasMessages: hasConversation } = useChatMeta();
  const { entries } = useStickerData();
  const hasMessages = hasConversation || entries.length > 0; // un sticker suelto también empieza la conversación
  const t = useT();
  const drawerMode = useMedia(DRAWER);
  const [collapsed, setCollapsed] = useState(false);
  const [drawer, setDrawer] = useState(false);

  useEffect(() => {
    if (!drawerMode) setDrawer(false);
  }, [drawerMode]);

  useEffect(() => {
    if (!drawer) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setDrawer(false);
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [drawer]);

  const openSidebar = useCallback(() => {
    if (drawerMode) setDrawer(true);
    else
      startTransition(() => {
        addTransitionType("sidebar");
        setCollapsed(false);
      });
  }, [drawerMode]);

  const closeSidebar = useCallback(() => {
    if (drawerMode) setDrawer(false);
    else {
      activity.minimize(); // al plegar la barra, el cuy se asoma
      startTransition(() => {
        addTransitionType("sidebar");
        setCollapsed(true);
      });
    }
  }, [drawerMode]);

  const showSidebar = drawerMode || !collapsed;
  return (
    <div className="app" data-collapsed={!drawerMode && collapsed ? "" : undefined} data-drawer={drawer ? "" : undefined}>
      <a className="skip-link" href="#prompt">
        {t("skip")}
      </a>
      {drawerMode ? <div className="scrim" data-open={drawer || undefined} onClick={() => setDrawer(false)} aria-hidden="true" /> : null}
      {showSidebar ? (
        <ViewTransition enter={{ sidebar: "rail-in", default: "none" }} exit={{ sidebar: "rail-out", default: "none" }} default="none">
          <Sidebar drawerMode={drawerMode} open={drawerMode ? drawer : true} onClose={closeSidebar} />
        </ViewTransition>
      ) : null}
      <ViewTransition name="main-col" update={{ sidebar: "col-resize", default: "none" }} default="none">
        <main className="main" inert={drawerMode && drawer}>
          <AmbientBackground />
          <Topbar showMenu={drawerMode || collapsed} onMenu={openSidebar} />
          <Thread />
          <Composer />
          {/* Sin conversación, el compositor queda en el centro y bajo él siguen los ejemplos y la ficha. */}
          {hasMessages ? null : <WelcomeMore />}
        </main>
      </ViewTransition>
      <SourceViewer />
      {user.authenticated ? <VoiceMode onOpen={() => setDrawer(false)} /> : null}
    </div>
  );
}
