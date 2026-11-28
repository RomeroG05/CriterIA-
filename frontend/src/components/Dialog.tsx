// Diálogo modal nativo (<dialog>): foco atrapado, Escape y fondo inerte los da el navegador.
// Entra con escala 0.96 → 1 y opacidad; en celular sube como hoja desde abajo (CSS).
import { useEffect, useId, useRef, type ReactNode } from "react";
import { useT } from "../lib/i18n";
import { Icon, type IconName } from "./Icon";

interface Props {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  footer?: ReactNode;
  size?: "sm" | "md";
  /** Diálogo de confirmación: ícono centrado en un aro con el color del tono. */
  tone?: { icon: IconName; kind: "danger" | "info" };
}

export function Dialog({ open, onClose, title, children, footer, size = "md", tone }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    else if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      className={`modal modal-${size}`}
      data-tone={tone?.kind}
      data-open-anim={tone && open ? "" : undefined}
      aria-labelledby={titleId}
      onClose={onClose}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === ref.current) onClose(); // clic en el velo
      }}
    >
      <header className="modal-head">
        {tone ? (
          <span className="modal-icon" aria-hidden="true">
            <Icon name={tone.icon} />
          </span>
        ) : null}
        <h2 id={titleId}>{title}</h2>
        <CloseButton onClose={onClose} />
      </header>
      <div className="modal-body">{children}</div>
      {footer ? <footer className="modal-foot">{footer}</footer> : null}
    </dialog>
  );
}

function CloseButton({ onClose }: { onClose: () => void }) {
  const t = useT();
  return (
    <button type="button" className="icon-btn" aria-label={t("close")} onClick={onClose}>
      <Icon name="x" />
    </button>
  );
}
