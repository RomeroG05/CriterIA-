// Copiar con confirmación: el ícono cruza a ✓ (escala + desenfoque) y vuelve a los 1,4 s.
import { useEffect, useRef, useState } from "react";
import { activity } from "../lib/activity";
import { Icon, type IconName } from "./Icon";

interface Props {
  text: () => string;
  label: string;
  doneLabel: string;
  variant?: "icon" | "button";
  icon?: IconName;
}

export function CopyButton({ text, label, doneLabel, variant = "icon", icon: iconName = "copy" }: Props) {
  const [copied, setCopied] = useState(false);
  const timer = useRef(0);
  useEffect(() => () => clearTimeout(timer.current), []);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text());
    } catch {
      return; // portapapeles no disponible (http sin localhost): no se confirma lo que no ocurrió
    }
    setCopied(true);
    activity.cheer();
    clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setCopied(false), 1400);
  };

  const icon = (
    <span className="swap" data-on={copied ? "b" : "a"}>
      <Icon name={iconName} />
      <Icon name="check" />
    </span>
  );
  if (variant === "button") {
    return (
      <button type="button" className="btn btn-primary" onClick={copy}>
        {icon}
        <span aria-live="polite">{copied ? doneLabel : label}</span>
      </button>
    );
  }
  return (
    <button type="button" className="icon-btn" data-done={copied || undefined} aria-label={copied ? doneLabel : label} title={label} onClick={copy}>
      {icon}
    </button>
  );
}
