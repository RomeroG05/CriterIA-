// La escena de la landing: el cuy explorador camina detrás de una pirca mientras los Andes pasan en capas.
// - El cuy es un dibujo propio de esta página (CuyFigure): camina sobre la pirca con un paso diagonal, como los
//   cuadrúpedos, y el paisaje se desplaza en paralaje. Parpadea de vez en cuando.
// - El desplazamiento de la página lo acelera; si subes, se da la vuelta y camina hacia atrás.
// - Cada tanto se detiene a mirarte; al pasar por el botón principal te mira; al final del recorrido celebra.
// - Al bajar, los cerros se hunden detrás de la pirca para dejar el cielo libre al texto; al final vuelven.
// - Solo se mueven `transform` y `opacity`. Con movimiento reducido la escena queda quieta en la portada.
import { useEffect, useMemo, useRef, useState, type RefObject } from "react";
import { cuyVoice } from "../../lib/cuyVoice";
import { useReducedMotion } from "../../lib/motion";
import { CUY_BOX, CuyFigure } from "../../components/CuyFigure";
import { H, W, terrain, type Layer } from "./terrain";

const POSES = ["idle", "happy", "celebrate", "thinking", "cool", "love"] as const;
type Pose = (typeof POSES)[number];
const PAUSE_POSES: Pose[] = ["happy", "thinking", "cool"];

// La página avisa al cuy cuando el puntero o el foco llegan a un botón principal.
const bus = new EventTarget();
export const lookAtMe = (source: string) => bus.dispatchEvent(new CustomEvent("look", { detail: source }));
export const carryOn = (source: string) => bus.dispatchEvent(new CustomEvent("release", { detail: source }));

const clamp01 = (v: number) => Math.min(1, Math.max(0, v));
const smooth = (t: number) => t * t * (3 - 2 * t);
const mod = (x: number, m: number) => ((x % m) + m) % m;
const between = (a: number, b: number) => a + Math.random() * (b - a);

/** Una capa del paisaje: la misma tesela repetida tantas veces como haga falta para cubrir el ancho. Se repite
 * el dibujo y no un <use>: los estilos de la página no llegan al árbol que crea <use>, y los colores viven en CSS. */
function Strip({ id, layer, copies, className, stripRef }: { id: string; layer: Layer; copies: number; className: string; stripRef: RefObject<HTMLDivElement | null> }) {
  return (
    <div ref={stripRef} className={`lp-strip ${className}`} style={{ width: `calc(var(--S) * ${(W / H) * copies})` }}>
      <svg viewBox={`0 0 ${W * copies} ${H}`} preserveAspectRatio="none" focusable="false">
        <defs>
          {layer.clip ? (
            <clipPath id={`${id}-layer`}>
              <path d={layer.clip} />
            </clipPath>
          ) : null}
          {layer.snow ? (
            <clipPath id={`${id}-snow`}>
              <path d={layer.snow} />
            </clipPath>
          ) : null}
        </defs>
        {Array.from({ length: copies }, (_, copy) => (
          <g key={copy} transform={copy ? `translate(${copy * W} 0)` : undefined}>
            {layer.shapes.map((shape, i) => (
              <path key={i} className={shape.c} d={shape.d} clipPath={shape.clip ? `url(#${id}-${shape.clip})` : undefined} />
            ))}
          </g>
        ))}
      </svg>
    </div>
  );
}

/** Estrellas fijas (semilla fija) y unas pocas que titilan. */
const STARS = (() => {
  let seed = 97;
  const rand = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
  return Array.from({ length: 120 }, () => ({ x: rand() * 1600, y: rand() * 640, r: 0.6 + rand() * 1.4, o: 0.35 + rand() * 0.65 }));
})();

interface Props {
  /** Sección final: al llegar, los cerros vuelven y el cuy celebra. */
  endRef: RefObject<HTMLElement | null>;
  /** Pie de página: empuja la escena hacia arriba para que no lo tape. */
  footRef: RefObject<HTMLElement | null>;
}

export function Landscape({ endRef, footRef }: Props) {
  const reduced = useReducedMotion();
  const scene = useMemo(terrain, []);
  const [copies, setCopies] = useState(2);

  const skyRef = useRef<HTMLDivElement>(null);
  const backRef = useRef<HTMLDivElement>(null);
  const frontRef = useRef<HTMLDivElement>(null);
  const sunRef = useRef<HTMLDivElement>(null);
  const farRef = useRef<HTMLDivElement>(null);
  const midRef = useRef<HTMLDivElement>(null);
  const nearRef = useRef<HTMLDivElement>(null);
  const wallRef = useRef<HTMLDivElement>(null);
  const walkerRef = useRef<HTMLDivElement>(null);
  const bodyRef = useRef<HTMLDivElement>(null);
  const size = useRef(480);

  // Alto de la escena (lo decide el CSS con clamp) y cuántas teselas hacen falta para cubrir el ancho.
  useEffect(() => {
    const back = backRef.current;
    if (!back) return;
    const measure = () => {
      size.current = back.getBoundingClientRect().height || 480;
      setCopies(Math.ceil(innerWidth / ((size.current * W) / H)) + 1);
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(back);
    addEventListener("resize", measure);
    return () => {
      observer.disconnect();
      removeEventListener("resize", measure);
    };
  }, []);

  useEffect(() => {
    const root = skyRef.current?.closest<HTMLElement>(".landing");
    const walker = walkerRef.current;
    const body = bodyRef.current;
    if (!root || !walker || !body) return;
    const torso = walker.querySelector<SVGGElement>(".cuy-torso");
    // Paso diagonal: pata delantera cercana con trasera lejana, y al revés.
    const legs = [...walker.querySelectorAll<SVGGElement>(".cuy-leg")].map((el) => ({
      el,
      offset: el.dataset.leg === "front-near" || el.dataset.leg === "back-far" ? 0 : Math.PI,
    }));
    const setPose = (pose: Pose) => {
      if (walker.dataset.pose !== pose) walker.dataset.pose = pose;
    };
    setPose("idle");
    if (reduced) {
      root.classList.remove("is-live");
      return;
    }
    root.classList.add("is-live");

    const hop = () =>
      body.animate([{ transform: "translateY(0)" }, { transform: "translateY(-8%)", offset: 0.38 }, { transform: "translateY(0)" }], {
        duration: 460,
        easing: "cubic-bezier(0.3, 0.7, 0.4, 1)",
        composite: "add",
      });
    const squash = () =>
      body.animate(
        [{ transform: "scale(1, 1)" }, { transform: "scale(1.06, 0.9)", offset: 0.3 }, { transform: "scale(0.98, 1.04)", offset: 0.65 }, { transform: "scale(1, 1)" }],
        { duration: 420, easing: "ease-out", composite: "add" },
      );

    const st = {
      x: 0,
      speed: 0,
      phase: 0,
      dir: 1,
      flip: 1,
      mode: "walk" as "walk" | "pause" | "look" | "arrived",
      until: 0,
      nextPause: performance.now() + between(9000, 14000),
      nextBlink: performance.now() + between(1500, 3500),
      blinkUntil: 0,
      pausePose: "happy" as Pose,
      arrivedAt: 0,
      loveUntil: 0,
      scrollV: 0,
      scrollY: scrollY,
      scrollT: performance.now(),
    };
    const lookers = new Set<string>();

    const onScroll = () => {
      const now = performance.now();
      const dt = Math.max(16, now - st.scrollT);
      const v = ((scrollY - st.scrollY) / dt) * 1000;
      st.scrollV = st.scrollV * 0.55 + v * 0.45;
      st.scrollY = scrollY;
      st.scrollT = now;
    };
    const onLook = (event: Event) => {
      const wasLooking = lookers.size > 0;
      lookers.add((event as CustomEvent<string>).detail);
      if (!wasLooking && st.mode === "arrived") {
        setPose("celebrate");
        hop();
        st.arrivedAt = performance.now();
      }
    };
    const onRelease = (event: Event) => void lookers.delete((event as CustomEvent<string>).detail);
    const onPoke = () => {
      st.loveUntil = performance.now() + 1500;
      setPose("love");
      squash();
      cuyVoice.cue("love");
    };

    let raf = 0;
    let last = performance.now();
    const place = (el: HTMLElement | null, x: number, y: number) => {
      if (el) el.style.transform = `translate3d(${x.toFixed(2)}px, ${y.toFixed(2)}px, 0)`;
    };

    const frame = (now: number) => {
      raf = requestAnimationFrame(frame);
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      const S = size.current;
      const unit = S / H;
      const tile = W * unit;
      const vh = innerHeight;

      // Lecturas de geometría primero, escrituras después (sin reflujos forzados).
      const endTop = endRef.current?.getBoundingClientRect().top ?? Infinity;
      const footTop = footRef.current?.getBoundingClientRect().top ?? Infinity;
      const pIn = smooth(clamp01(scrollY / (vh * 0.8)));
      const pEnd = smooth(clamp01((vh - endTop) / (vh * 0.85)));
      const sink = pIn * (1 - pEnd);
      const push = Math.max(0, vh - footTop);

      if (now - st.scrollT > 90) st.scrollV *= Math.exp(-dt * 8);
      const V0 = 0.16 * S;
      const scrolling = Math.abs(st.scrollV) > 60;

      // Conducta: caminar, detenerse a mirar, mirar el botón o celebrar la llegada.
      const previous = st.mode;
      if (lookers.size > 0) st.mode = "look";
      else if (pEnd > 0.9) st.mode = "arrived";
      else if (st.mode === "look" || st.mode === "arrived") st.mode = "walk";
      else if (st.mode === "pause" && (now > st.until || scrolling)) st.mode = "walk";
      else if (st.mode === "walk" && now > st.nextPause && !scrolling && Math.abs(st.speed) < V0 * 1.3) {
        st.mode = "pause";
        st.until = now + between(2200, 3000);
        st.pausePose = PAUSE_POSES[Math.floor(Math.random() * PAUSE_POSES.length)];
      }
      if (st.mode === "walk" && previous !== "walk") st.nextPause = now + between(13000, 21000);
      if (st.mode === "arrived" && previous !== "arrived") {
        setPose("celebrate");
        hop();
        st.arrivedAt = now;
      }

      const boost = Math.max(-9 * V0, Math.min(9 * V0, st.scrollV * 0.35));
      const target = st.mode === "walk" ? V0 + boost : 0;
      st.speed += (target - st.speed) * (1 - Math.exp(-dt * (target === 0 ? 4.5 : 2.6)));
      st.x += st.speed * dt;
      if (st.speed < -0.15 * V0) st.dir = -1;
      else if (st.speed > 0.15 * V0) st.dir = 1;
      st.flip += (st.dir - st.flip) * (1 - Math.exp(-dt * 12));

      // Expresión: la de cada modo, cuando ya casi no se mueve.
      const still = Math.abs(st.speed) < V0 * 0.25;
      if (now < st.loveUntil) setPose("love");
      else if (st.mode === "walk") setPose("idle");
      else if (st.mode === "pause" && still) setPose(st.pausePose);
      else if (st.mode === "look") setPose("happy");
      else if (st.mode === "arrived" && now - st.arrivedAt > 1700) setPose("happy");

      // Parpadeo: un instante cada pocos segundos (no mientras tiene los ojos cerrados de felicidad).
      if (now > st.nextBlink) {
        st.blinkUntil = now + 130;
        st.nextBlink = now + between(2500, 6000);
      }
      walker.classList.toggle("blink", now < st.blinkUntil);

      // Pasos: las patas giran desde la cadera, el cuerpo rebota un poco en cada paso y, si corre, se inclina.
      const pace = Math.min(1.8, Math.abs(st.speed) / V0);
      st.phase += Math.PI * (Math.abs(st.speed) / (0.05 * S)) * dt;
      const swing = 26 * Math.min(1, pace);
      for (const leg of legs) leg.el.style.transform = `rotate(${(Math.sin(st.phase + leg.offset) * swing).toFixed(2)}deg)`;
      const bob = Math.abs(Math.cos(st.phase)) * 0.006 * S * Math.min(1, pace);
      const sway = Math.sin(st.phase * 2) * 0.9 * Math.min(1, pace);
      if (torso) torso.style.transform = `translateY(${(-bob).toFixed(2)}px) rotate(${sway.toFixed(2)}deg)`;
      const lean = clamp01((Math.abs(st.speed) - V0) / (4 * V0)) * 4;
      const drift = Math.sin(now * 0.00021) * 0.03 * S;

      place(skyRef.current, 0, -push);
      place(backRef.current, 0, -push);
      place(frontRef.current, 0, -push);
      place(sunRef.current, 0, sink * 300 * unit);
      place(farRef.current, -mod(st.x * 0.08, tile), sink * 470 * unit);
      place(midRef.current, -mod(st.x * 0.2, tile), sink * 330 * unit);
      place(nearRef.current, -mod(st.x * 0.45, tile), sink * 215 * unit);
      place(wallRef.current, -mod(st.x, tile), 0);
      walker.style.transform = `translate3d(${drift.toFixed(2)}px, 0, 0) scaleX(${st.flip.toFixed(3)}) rotate(${lean.toFixed(2)}deg)`;
    };

    const start = () => {
      cancelAnimationFrame(raf);
      last = performance.now();
      raf = requestAnimationFrame(frame);
    };
    const onVisibility = () => (document.hidden ? cancelAnimationFrame(raf) : start());

    addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("visibilitychange", onVisibility);
    bus.addEventListener("look", onLook);
    bus.addEventListener("release", onRelease);
    walker.addEventListener("click", onPoke);
    start();
    return () => {
      cancelAnimationFrame(raf);
      removeEventListener("scroll", onScroll);
      document.removeEventListener("visibilitychange", onVisibility);
      bus.removeEventListener("look", onLook);
      bus.removeEventListener("release", onRelease);
      walker.removeEventListener("click", onPoke);
      root.classList.remove("is-live");
      for (const el of [skyRef, backRef, frontRef, sunRef, farRef, midRef, nearRef, wallRef]) el.current?.style.removeProperty("transform");
      walker.style.removeProperty("transform");
      walker.classList.remove("blink");
      torso?.style.removeProperty("transform");
      for (const leg of legs) leg.el.style.removeProperty("transform");
    };
  }, [reduced, endRef, footRef]);

  return (
    <>
      <div className="lp-sky" ref={skyRef} aria-hidden="true">
        <div className="lp-night">
          <svg className="lp-stars" viewBox="0 0 1600 640" preserveAspectRatio="xMidYMin slice" focusable="false">
            {STARS.map((s, i) => (
              <circle key={i} cx={s.x} cy={s.y} r={s.r} opacity={s.o} />
            ))}
          </svg>
          {STARS.slice(0, 9).map((s, i) => (
            <span key={i} className="lp-twinkle" style={{ left: `${(s.x / 1600) * 100}%`, top: `${(s.y / 640) * 62}%`, animationDelay: `${i * 0.7}s` }} />
          ))}
          <div className="lp-moon" />
        </div>
      </div>

      <div className="lp-stage lp-back" ref={backRef} aria-hidden="true">
        <div className="lp-sun" ref={sunRef} />
        <Strip id="lp-far" layer={scene.far} copies={copies} className="lp-far" stripRef={farRef} />
        <Strip id="lp-mid" layer={scene.mid} copies={copies} className="lp-mid" stripRef={midRef} />
        <Strip id="lp-near" layer={scene.near} copies={copies} className="lp-near" stripRef={nearRef} />
      </div>

      <div className="lp-stage lp-front" ref={frontRef} aria-hidden="true">
        <div className="lp-walker" ref={walkerRef} data-pose="idle">
          <div className="lp-walker-body" ref={bodyRef}>
            <svg className="lp-cuy" viewBox={`${CUY_BOX.x} ${CUY_BOX.y} ${CUY_BOX.w} ${CUY_BOX.h}`} focusable="false">
              <CuyFigure />
            </svg>
          </div>
        </div>
        <Strip id="lp-wall" layer={scene.wall} copies={copies} className="lp-wall" stripRef={wallRef} />
      </div>
    </>
  );
}
