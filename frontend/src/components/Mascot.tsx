// El cuy de CriterIA. Cada pose tiene un papel fijo (DESIGN.md › Mascota); siempre recortado del original.
import { useStatic } from "../state/app";

export type Pose = "perfil" | "escudo" | "saludo" | "explorador" | "estudia" | "montana";

interface Props {
  pose: Pose;
  size: number;
  className?: string;
  priority?: boolean;
}

export function Mascot({ pose, size, className, priority }: Props) {
  const asset = useStatic();
  return (
    <img
      className={className}
      src={asset(`img/cuy/cuy-${pose}.webp`)}
      alt=""
      width={size}
      height={size}
      decoding="async"
      loading={priority ? "eager" : "lazy"}
      fetchPriority={priority ? "high" : "auto"}
      draggable={false}
    />
  );
}
