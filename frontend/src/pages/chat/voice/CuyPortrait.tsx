// El cuy del medallón del modo voz: las 16 fotos apiladas y alineadas al píxel, y el cambio entre ellas sin renders.
// - Cambio de gesto: la foto nueva aparece encima en 140 ms (la anterior sigue debajo a plena opacidad, así no hay
//   «bajón» a mitad del cruce) y el retrato da un micro-rebote de muelle con una leve inclinación.
// - Boca al hablar: el mismo cruce en 80 ms, sin rebote: son sílabas, no gestos.
// - Capas: lean (se inclina con tu voz, JS) > pose (inclinación por fase, CSS) > loop (respira, se mece, CSS)
//   > react (rebotes, WAAPI) > fotos. Cada capa mueve solo `transform`; las fotos, solo `opacity`.
import { memo, useEffect, useRef } from "react";
import { reducedMotion } from "../../../lib/motion";
import { useStatic } from "../../../state/app";
import { PHOTOS, type Change, type Photo, type VoiceFace } from "./voiceFace";

const SPRING = "linear(0, 0.3 9%, 0.83 22%, 1.04 33%, 1.06 39%, 1.02 52%, 0.995 68%, 1)";
const CROSSFADE: Record<Change, number> = { expression: 140, mouth: 80 };

export const CuyPortrait = memo(function CuyPortrait({ face, lean }: { face: VoiceFace; lean: (el: HTMLDivElement | null) => void }) {
  const asset = useStatic();
  const root = useRef<HTMLDivElement>(null);
  const react = useRef<HTMLDivElement>(null);
  const images = useRef(new Map<Photo, HTMLImageElement>());

  useEffect(() => {
    let z = 1;
    let tilt = 1;
    const map = images.current;
    const reveal = (img: HTMLImageElement, change: Change) => {
      z += 1;
      img.style.zIndex = String(z);
      img.style.visibility = "visible";
      const below = z;
      const fade = img.animate([{ opacity: 0 }, { opacity: 1 }], {
        duration: reducedMotion() ? 120 : CROSSFADE[change],
        easing: "cubic-bezier(0.23, 1, 0.32, 1)",
      });
      img.style.opacity = "1";
      // Cuando la nueva ya cubre del todo, las de debajo se ocultan (las de encima, si llegó otra, siguen).
      fade.onfinish = () => {
        for (const other of map.values()) {
          if (other !== img && Number(other.style.zIndex) < below) {
            other.style.opacity = "0";
            other.style.visibility = "hidden";
          }
        }
      };
    };
    const first = map.get(face.photo);
    if (first) {
      first.style.opacity = "1";
      first.style.visibility = "visible";
      first.style.zIndex = "1";
    }
    // Las fotos ocultas (visibility: hidden) no se pintan, y Chrome en Android suelta su imagen decodificada para
    // ahorrar memoria: al mostrar una así, el primer fotograma sale vacío y el cuy parpadea. Se decodifica antes de
    // revelarla (si ya lo estaba, la promesa se resuelve al instante) y solo se revela la última pedida.
    for (const img of map.values()) img.decode().catch(() => {});
    let wanted: HTMLImageElement | null = null;
    let alive = true;
    const show = (img: HTMLImageElement, change: Change) => {
      reveal(img, change);
      root.current?.toggleAttribute("data-asleep", face.sleeping);
      if (change === "expression" && !reducedMotion()) {
        tilt = -tilt; // alterna el lado de la inclinación: cada gesto se siente distinto
        react.current?.animate(
          [
            { transform: "translateY(0) scale(1) rotate(0)" },
            { transform: `translateY(2.5%) scale(0.965, 0.975) rotate(${tilt * 1.4}deg)`, offset: 0.25 },
            { transform: `translateY(-1%) scale(1.015) rotate(${-tilt * 0.6}deg)`, offset: 0.6 },
            { transform: "translateY(0) scale(1) rotate(0)" },
          ],
          { duration: 440, easing: SPRING },
        );
      }
    };
    const unsubscribe = face.subscribe((photo, change) => {
      const img = map.get(photo);
      if (!img) return;
      wanted = img;
      img
        .decode()
        .catch(() => {}) // sin decodificar (error de red): se revela igual, como antes
        .then(() => {
          if (alive && wanted === img) show(img, change);
        });
    });
    return () => {
      alive = false;
      unsubscribe();
    };
  }, [face]);

  return (
    <div className="portrait" ref={root} aria-hidden="true">
      <div className="portrait-lean" ref={lean}>
        <div className="portrait-pose">
          <div className="portrait-loop">
            <div className="portrait-react" ref={react}>
              {PHOTOS.map((photo) => (
                <img
                  key={photo}
                  ref={(el) => {
                    if (el) images.current.set(photo, el);
                    else images.current.delete(photo);
                  }}
                  className="portrait-photo"
                  src={asset(`img/cuy/voz/${photo}.webp`)}
                  alt=""
                  width={314}
                  height={314}
                  decoding="async"
                  draggable={false}
                />
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
});
