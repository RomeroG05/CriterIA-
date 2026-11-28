// Un sticker en la conversación, sin burbuja: el del usuario a la derecha; el del bot con su avatar y un comentario.
import { memo } from "react";
import { Mascot } from "../../components/Mascot";
import { Sticker } from "../../components/Sticker";
import { useApp } from "../../state/app";
import type { StickerEntry } from "../../state/stickers";

export const StickerMessage = memo(function StickerMessage({ entry }: { entry: StickerEntry }) {
  const { lang } = useApp();
  if (entry.from === "user") {
    return (
      <article className="msg user sticker-msg" data-fresh={entry.fresh || undefined}>
        <Sticker id={entry.sticker} size={132} lang={lang} stamp={entry.fresh} seed={entry.id} />
      </article>
    );
  }
  return (
    <article className="msg bot sticker-msg" data-fresh={entry.fresh || undefined}>
      <div className="bot-avatar" aria-hidden="true">
        <Mascot pose="explorador" size={36} className="pose pose-main" />
      </div>
      <div className="msg-body">
        <div className="msg-meta">
          <span className="who" translate="no">
            CriterIA
          </span>
        </div>
        <Sticker id={entry.sticker} size={124} lang={lang} stamp={entry.fresh} seed={entry.id} />
        {entry.comment ? <p className="sticker-comment">{entry.comment}</p> : null}
      </div>
    </article>
  );
});
