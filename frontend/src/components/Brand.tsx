import type { MouseEvent } from "react";
import { useApp } from "../state/app";
import { Mascot, type Pose } from "./Mascot";

interface Props {
  pose?: Pose;
  size?: number;
  caption?: string;
  onNavigate?: (event: MouseEvent<HTMLAnchorElement>) => void;
  className?: string;
}

/** «Criter» en el color del texto, «IA» en naranja, junto a la insignia del cuy. */
export function Brand({ pose = "perfil", size = 36, caption, onNavigate, className }: Props) {
  const { urls } = useApp();
  return (
    <a className={`brand ${className ?? ""}`} href={urls.home} onClick={onNavigate}>
      <Mascot pose={pose} size={size} priority />
      <span className="brand-text">
        <b translate="no">
          Criter<em>IA</em>
        </b>
        {caption ? <small>{caption}</small> : null}
      </span>
    </a>
  );
}
