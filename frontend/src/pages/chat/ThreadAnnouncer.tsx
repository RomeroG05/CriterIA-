import { useEffect, useRef, useState } from "react";
import { useT } from "../../lib/i18n";
import type { BotItem } from "../../state/chat";

/**
 * Región viva para lectores de pantalla: el texto de la respuesta llega a trozos y anunciarlo entero sería ruido,
 * así que solo se avisa cuando la respuesta en curso termina (lista, con error o detenida). Una respuesta que ya
 * estaba terminada al abrir la conversación no se anuncia: no la vio pasar de «pensando» a «lista».
 */
export function ThreadAnnouncer({ last }: { last: BotItem | null }) {
  const t = useT();
  const [message, setMessage] = useState("");
  const watching = useRef<string | null>(null);

  useEffect(() => {
    if (!last) return;
    if (last.phase === "thinking" || last.phase === "streaming") {
      watching.current = last.key;
      setMessage(""); // vaciar antes: dos anuncios seguidos con el mismo texto también se leen
      return;
    }
    if (watching.current !== last.key) return;
    watching.current = null;
    if (last.phase === "error") setMessage(last.text);
    else if (last.phase === "stopped") setMessage(t("stopped"));
    else {
      const sources = last.citations.length;
      setMessage(sources ? `${t("answerReady")} ${t("answerSources").replace("%(count)s", String(sources))}` : t("answerReady"));
    }
  }, [last, t]);

  return (
    <div className="sr-only" role="status" aria-live="polite" aria-atomic="true">
      {message}
    </div>
  );
}
