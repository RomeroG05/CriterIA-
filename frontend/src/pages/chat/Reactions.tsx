// Reacciones fijadas en la esquina de un mensaje (mini stickers) y el botón para añadir la tuya.
import { memo, useCallback, useRef, useState } from "react";
import { Icon } from "../../components/Icon";
import { Sticker } from "../../components/Sticker";
import { StickerPicker } from "../../components/StickerPicker";
import { useT } from "../../lib/i18n";
import { stickerLabel, type StickerId } from "../../lib/stickers";
import { useApp } from "../../state/app";
import { toggleReaction } from "../../state/stickerActions";
import { useStickerData } from "../../state/stickers";

export const Reactions = memo(function Reactions({ target, side }: { target: string; side: "start" | "end" }) {
  const t = useT();
  const { lang } = useApp();
  const { reactions } = useStickerData();
  const mine = reactions.filter((r) => r.target === target);
  if (!mine.length) return null;
  return (
    <div className="reactions" data-side={side}>
      {mine.slice(0, 5).map((r) =>
        r.from === "user" ? (
          <button
            key={`${r.from}-${r.sticker}`}
            type="button"
            className="reaction"
            data-fresh={r.fresh || undefined}
            aria-label={`${t("removeReaction")}: ${stickerLabel(r.sticker, lang)}`}
            title={`${t("yourReaction")} · ${t("removeReaction")}`}
            onClick={() => toggleReaction(target, r.sticker)}
          >
            <Sticker id={r.sticker} size={30} lang={lang} />
          </button>
        ) : (
          <span key={`${r.from}-${r.sticker}`} className="reaction from-bot" data-fresh={r.fresh || undefined} title={t("botReaction")}>
            <Sticker id={r.sticker} size={30} lang={lang} />
          </span>
        ),
      )}
    </div>
  );
});

export function ReactButton({ target, className }: { target: string; className?: string }) {
  const t = useT();
  const { reactions } = useStickerData();
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const selected = reactions.filter((r) => r.target === target && r.from === "user").map((r) => r.sticker);
  const close = useCallback(() => setOpen(false), []);
  const pick = (id: StickerId) => {
    toggleReaction(target, id);
    setOpen(false);
    button.current?.focus();
  };
  return (
    <>
      <button
        ref={button}
        type="button"
        className={`icon-btn react-btn ${className ?? ""}`}
        aria-label={t("react")}
        title={t("react")}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <Icon name="smile-plus" />
      </button>
      {open ? <StickerPicker variant="react" anchor={button} onPick={pick} onClose={close} selected={selected} /> : null}
    </>
  );
}
