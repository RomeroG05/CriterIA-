// Paisaje andino de la landing, generado una vez con semilla fija (siempre el mismo dibujo).
// Cada capa es una franja periódica de ancho W: f(0) = f(W), así se repite sin costura mientras el cuy camina.
// Estilo de las insignias del cuy: rellenos planos, contorno oscuro y una cara en sombra por cerro.
// Los colores no viven aquí: cada figura lleva una clase y landing.css le da el color del tema (día o noche).

export const W = 3000; // ancho de una tesela, en unidades del viewBox
export const H = 600; // alto de la escena
/** Borde superior de la pirca. El corte inferior de las poses del cuy queda siempre por debajo. */
export const WALL_TOP = 531;

type Rand = () => number;
type Pt = [number, number];

export interface Shape {
  d: string;
  /** Clase de color (landing.css). */
  c: string;
  /** Recorte: la silueta de la propia capa o la zona de nieve. */
  clip?: "layer" | "snow";
}

export interface Layer {
  shapes: Shape[];
  clip?: string;
  snow?: string;
}

/** Generador pseudoaleatorio con semilla (mulberry32). */
function rng(seed: number): Rand {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const between = (rand: Rand, a: number, b: number) => a + (b - a) * rand();
const fmt = ([x, y]: Pt) => `${Math.round(x * 10) / 10},${Math.round(y * 10) / 10}`;
const mod = (x: number) => ((x % W) + W) % W;
/** Distancia con signo dentro de la tesela periódica, en (-W/2, W/2]. */
const wrap = (dx: number) => mod(dx + W / 2) - W / 2;

/** Ruido periódico por desplazamiento del punto medio (f(0) = f(W)), interpolado linealmente. */
function noise(rand: Rand, levels: number, amp: number, rough = 0.55) {
  const n = 2 ** levels;
  const v = new Array<number>(n + 1).fill(0);
  let step = n;
  let scale = amp;
  while (step > 1) {
    const half = step / 2;
    for (let i = half; i < n; i += step) v[i] = (v[i - half] + v[i + half]) / 2 + (rand() * 2 - 1) * scale;
    scale *= rough;
    step = half;
  }
  return (x: number) => {
    const t = (mod(x) / W) * n;
    const i = Math.floor(t);
    const f = t - i;
    return v[i] * (1 - f) + v[Math.min(i + 1, n)] * f;
  };
}

/** Silueta desde un poco antes de 0 hasta un poco después de W: las teselas se solapan y no queda una línea
 * clara en la unión. */
function sample(fn: (x: number) => number, step: number, from = -4, to = W + 4): Pt[] {
  const pts: Pt[] = [];
  for (let x = from; x < to; x += step) pts.push([x, fn(x)]);
  pts.push([to, fn(to)]);
  return pts;
}

const line = (pts: Pt[]) => `M${pts.map(fmt).join("L")}`;
const poly = (pts: Pt[]) => `${line(pts)}Z`;
const toBottom = (pts: Pt[]) => `${line(pts)}L${pts[pts.length - 1][0]},${H + 12}L${pts[0][0]},${H + 12}Z`;
const shift = (pts: Pt[], dx: number): Pt[] => pts.map(([x, y]) => [x + dx, y]);
/** Una figura cerca del borde de la tesela se dibuja también a ±W, así la tesela vecina la continúa. */
const tiled = (pts: Pt[], draw: (p: Pt[]) => string) => [-W, 0, W].map((dx) => draw(shift(pts, dx))).join("");

/** Contorno cerrado y suave que pasa por los puntos medios (piedras, copas de árbol, flores). */
function blob(points: Pt[]) {
  const n = points.length;
  const mid = (a: Pt, b: Pt): Pt => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
  let d = `M${fmt(mid(points[n - 1], points[0]))}`;
  for (let i = 0; i < n; i++) d += `Q${fmt(points[i])} ${fmt(mid(points[i], points[(i + 1) % n]))}`;
  return `${d}Z`;
}

/** Óvalo irregular (superelipse con ruido) centrado en (cx, cy). */
function pebble(rand: Rand, cx: number, cy: number, rx: number, ry: number, sides = 10, jitter = 0.1): Pt[] {
  const pts: Pt[] = [];
  for (let k = 0; k < sides; k++) {
    const a = (k / sides) * Math.PI * 2 + between(rand, -0.12, 0.12);
    const c = Math.cos(a);
    const s = Math.sin(a);
    const j = 1 + between(rand, -jitter, jitter);
    pts.push([cx + Math.sign(c) * Math.abs(c) ** 0.7 * rx * j, cy + Math.sign(s) * Math.abs(s) ** 0.7 * ry * j]);
  }
  return pts;
}

/** Cara en sombra de un cerro (luz desde la izquierda): del pico baja por el flanco derecho y vuelve por una
 * arista quebrada. Devuelve el polígono y la arista, que se dibuja con trazo como en la insignia «montaña». */
function shadedFace(rand: Rand, y: (x: number) => number, px: number, width: number, reach: number, floor: number, zig: number) {
  const apex: Pt = [px, y(px)];
  const flank: Pt[] = [];
  for (let x = px; x <= px + width; x += 8) flank.push([x, y(x)]);
  const edge: Pt[] = [];
  for (let i = 0, t = 1; t > 0.02; t -= 0.09, i++) {
    edge.push([px + t * width * reach + (i % 2 ? zig : -zig * 0.6) + between(rand, -2, 2), apex[1] + t * (floor - apex[1])]);
  }
  edge.push(apex);
  return { face: [apex, ...flank, [px + width, H + 12], [px + width * reach, H + 12], ...edge] as Pt[], edge };
}

// ---------- Cordillera lejana: nevados ----------

function farRange(rand: Rand): Layer {
  const rough = noise(rand, 8, 22, 0.62);
  const peaks = Array.from({ length: 3 }, (_, i) => ({
    x: (i + between(rand, 0.2, 0.8)) * (W / 3),
    h: between(rand, 125, 168),
    w: between(rand, 270, 390),
  }));
  const base = 246;
  const y = (x: number) => {
    let lift = 0;
    for (const p of peaks) {
      const d = Math.abs(wrap(x - p.x)) / p.w;
      if (d < 1) lift = Math.max(lift, p.h * (1 - d) ** 1.55);
    }
    return base + rough(x) - lift;
  };
  const ridge = sample(y, 6);
  const fill = toBottom(ridge);

  // Nieve: la parte de la silueta que queda por encima de una línea de nieve en zigzag.
  const snowline: Pt[] = [];
  for (let x = -4, i = 0; x <= W + 4; x += 16, i++) snowline.push([x, 156 + (i % 2 ? 9 : -4) + between(rand, -3, 3)]);
  const snow = `M-4,-20L${W + 4},-20L${[...snowline].reverse().map(fmt).join("L")}Z`;

  const faces = peaks.map((p) => shadedFace(rand, y, p.x, p.w, 0.28, base + 60, 5));
  return {
    clip: fill,
    snow,
    shapes: [
      { d: fill, c: "far" },
      { d: faces.map((f) => tiled(f.face, poly)).join(""), c: "far-shade", clip: "layer" },
      { d: fill, c: "snow", clip: "snow" },
      { d: faces.map((f) => tiled(f.face, poly)).join(""), c: "snow-shade", clip: "snow" },
      { d: line(ridge), c: "far-line" },
    ],
  };
}

// ---------- Cerros medianos: el fondo de la insignia «montaña», desplegado ----------

function midRange(rand: Rand): Layer {
  const jag = noise(rand, 8, 7, 0.6);
  const count = 9;
  const peaks = Array.from({ length: count }, (_, i) => ({
    x: (i + between(rand, 0.15, 0.85)) * (W / count),
    top: between(rand, 196, 262),
    w: between(rand, 160, 250),
  }));
  const floor = 410;
  const y = (x: number) => {
    let best = floor;
    for (const p of peaks) best = Math.min(best, p.top + (Math.abs(wrap(x - p.x)) / p.w) ** 1.08 * (floor - p.top));
    return best + jag(x);
  };
  const ridge = sample(y, 6);
  const fill = toBottom(ridge);
  const faces = peaks.map((p) => shadedFace(rand, y, p.x, p.w, 0.32, floor + 40, 8));
  return {
    clip: fill,
    shapes: [
      { d: fill, c: "mid" },
      { d: faces.map((f) => tiled(f.face, poly)).join(""), c: "mid-shade", clip: "layer" },
      { d: faces.map((f) => tiled(f.edge, line)).join(""), c: "mid-edge", clip: "layer" },
      { d: line(ridge), c: "mid-line" },
    ],
  };
}

// ---------- Lomas cercanas: andenes, un pueblo con su capilla y árboles ----------

function chapel(x: number, base: number): Shape[] {
  const bw = 40;
  const bh = 30;
  const tw = 18;
  const top = base - bh;
  return [
    { d: `M${x},${base}V${top}H${x + bw}V${base}Z`, c: "house" },
    { d: `M${x - 4},${top + 1}L${x + bw / 2 + 6},${top - 15}L${x + bw + 4},${top + 1}Z`, c: "roof" },
    { d: `M${x},${base}V${top - 30}H${x + tw}V${base}Z`, c: "house" },
    { d: `M${x - 3},${top - 29}L${x + tw / 2},${top - 50}L${x + tw + 3},${top - 29}Z`, c: "roof" },
    { d: `M${x + tw / 2},${top - 50}V${top - 61}M${x + tw / 2 - 4},${top - 57}H${x + tw / 2 + 4}`, c: "cross" },
    { d: `M${x + 6},${top - 12}h6v-8a3,3 0 0 0 -6,0Z`, c: "window" },
    { d: `M${x + bw / 2 + 2},${base}v-12a5,5 0 0 1 10,0v12Z`, c: "door" },
  ];
}

function house(rand: Rand, x: number, base: number): Shape[] {
  const w = between(rand, 26, 36);
  const h = between(rand, 17, 23);
  const wx = x + w * between(rand, 0.25, 0.6);
  return [
    { d: `M${x},${base}V${base - h}H${x + w}V${base}Z`, c: "house" },
    { d: `M${x - 4},${base - h + 1}L${x + w * 0.5},${base - h - between(rand, 11, 15)}L${x + w + 4},${base - h + 1}Z`, c: "roof" },
    { d: `M${wx},${base - h + 6}h6v6h-6Z`, c: "window" },
  ];
}

function tree(rand: Rand, x: number, base: number): Shape[] {
  if (rand() < 0.55) {
    // Eucalipto: tronco alto y copas apiladas.
    const tall = between(rand, 44, 62);
    const crowns: string[] = [];
    for (let k = 0; k < 3; k++) {
      const cy = base - tall + k * 15 + 6;
      crowns.push(tiled(pebble(rand, x + between(rand, -3, 3), cy, 10 - k + between(rand, 0, 3), 9 + between(rand, 0, 3), 8, 0.12), blob));
    }
    return [
      { d: tiled([[x - 1.6, base], [x - 1, base - tall + 8], [x + 1, base - tall + 8], [x + 1.6, base]], poly), c: "trunk" },
      { d: crowns.join(""), c: "tree" },
    ];
  }
  return [{ d: tiled(pebble(rand, x, base - 7, between(rand, 12, 17), between(rand, 8, 11), 9, 0.12), blob), c: "bush" }];
}

function nearHills(rand: Rand): Layer {
  const waves = [2, 3, 5, 9].map((k, i) => ({ k, a: [15, 11, 7, 3][i], p: between(rand, 0, Math.PI * 2) }));
  const y = (x: number) => 404 + waves.reduce((sum, w) => sum + w.a * Math.sin((2 * Math.PI * w.k * x) / W + w.p), 0);
  const ridge = sample(y, 8);
  const fill = toBottom(ridge);

  // Andenes: líneas que siguen el contorno de la loma; cada franja, un color de cultivo.
  const terraces = Array.from({ length: 13 }, (_, j) => {
    const k = 4 + (j % 5);
    const p = between(rand, 0, Math.PI * 2);
    return sample((x) => y(x) + 18 + j * 15 + 3 * Math.sin((2 * Math.PI * k * x) / W + p), 10);
  });
  const tones = ["field-a", "field-b", "field-c", "field-b"];
  const bands: Shape[] = [];
  for (let j = 0; j < terraces.length - 1; j++) {
    bands.push({ d: `${line(terraces[j])}L${[...terraces[j + 1]].reverse().map(fmt).join("L")}Z`, c: tones[j % tones.length] });
  }

  // El pueblo, en la loma más alta de la segunda mitad de la tesela.
  let vx = W * 0.6;
  for (let x = W * 0.55; x < W * 0.8; x += 10) if (y(x) < y(vx)) vx = x;
  const village: Shape[] = [];
  [-118, -78, -36, 18, 66, 106].forEach((dx, i) => {
    const x = vx + dx;
    const base = Math.max(y(x), y(x + 34)) + 5;
    village.push(...(i === 3 ? chapel(x, base) : house(rand, x, base)));
  });

  const trees: Shape[] = [];
  for (let x = between(rand, 20, 120); x < W; x += between(rand, 70, 210)) {
    if (Math.abs(wrap(x - vx)) > 190) trees.push(...tree(rand, x, y(x) + 5));
  }

  return {
    shapes: [
      { d: fill, c: "near" },
      ...bands,
      { d: terraces.map(line).join(""), c: "terrace" },
      ...trees,
      ...village,
      { d: line(ridge), c: "near-line" },
    ],
  };
}

// ---------- Pirca (muro de piedra seca) e ichu: el primer plano donde camina el cuy ----------

function wall(rand: Rand): Layer {
  const top = noise(rand, 6, 2.5, 0.5);
  const shapes: Shape[] = [{ d: toBottom(sample((x) => WALL_TOP + top(x), 12)), c: "mortar" }];
  const rows = [
    { cy: 542, h: [24, 30] },
    { cy: 569, h: [24, 29] },
    { cy: 597, h: [26, 32] },
  ];
  const tones = ["stone-a", "stone-b", "stone-c"];
  const lit: Record<string, string[]> = { "stone-a": [], "stone-b": [], "stone-c": [] };
  const whole: string[] = [];
  for (const row of rows) {
    let x = between(rand, -40, 0);
    while (x < W) {
      const w = between(rand, 46, 92);
      const h = between(rand, row.h[0], row.h[1]);
      const cx = x + w / 2;
      const cy = row.cy + between(rand, -2.5, 2.5);
      const outer = pebble(rand, cx, cy, w / 2, h / 2, 10, 0.07);
      // Cara iluminada: el mismo óvalo, más chico y corrido hacia arriba a la izquierda; deja un borde en sombra.
      const face = outer.map(([px, py]): Pt => [cx + (px - cx) * 0.84 - 2.2, cy + (py - cy) * 0.8 - 2.4]);
      whole.push(tiled(outer, blob));
      lit[tones[Math.floor(rand() * tones.length)]].push(tiled(face, blob));
      x += w + between(rand, 2, 5);
    }
  }
  shapes.push({ d: whole.join(""), c: "stone" });
  for (const tone of tones) shapes.push({ d: lit[tone].join(""), c: tone });

  // Matas de ichu delante del muro; algunas con chuquiragua, la flor naranja del páramo.
  const blades: Record<string, string[]> = { "grass-a": [], "grass-b": [] };
  const flowers: string[] = [];
  for (let x = between(rand, 30, 160); x < W; x += between(rand, 150, 330)) {
    const count = 7 + Math.floor(rand() * 6);
    const spread = between(rand, 26, 42);
    const tall = between(rand, 0.75, 1.15);
    const tips: Pt[] = [];
    for (let b = 0; b < count; b++) {
      const bx = x - spread / 2 + (b / (count - 1)) * spread + between(rand, -3, 3);
      const lean = (bx - x) * between(rand, 0.9, 1.8) + between(rand, -10, 10);
      const length = Math.max(30, between(rand, 52, 104) * tall * (1 - Math.abs(bx - x) / spread));
      const half = between(rand, 2.4, 3.4);
      const tip: Pt = [bx + lean, H + 4 - length];
      const blade: Pt[] = [[bx - half, H + 6], [bx + lean * 0.2, H - length * 0.5], tip, [bx + half, H + 6]];
      const draw = (q: Pt[]) =>
        `M${fmt(q[0])}Q${fmt([q[1][0] - half * 0.4, q[1][1]])} ${fmt(q[2])}Q${fmt([q[1][0] + half * 1.2, q[1][1]])} ${fmt(q[3])}Z`;
      blades[b % 2 ? "grass-a" : "grass-b"].push(tiled(blade, draw));
      tips.push(tip);
    }
    if (rand() < 0.4) {
      tips.filter((_, i) => i % 3 === 1).forEach((tip) => flowers.push(tiled(pebble(rand, tip[0], tip[1] + 2, 4.4, 4.4, 7, 0.15), blob)));
    }
  }
  shapes.push({ d: blades["grass-b"].join(""), c: "grass-b" }, { d: blades["grass-a"].join(""), c: "grass-a" }, { d: flowers.join(""), c: "flower" });
  return { shapes };
}

export interface Terrain {
  far: Layer;
  mid: Layer;
  near: Layer;
  wall: Layer;
}

let cached: Terrain | null = null;

/** El paisaje se calcula una vez por carga de página (pocos milisegundos). */
export function terrain(): Terrain {
  cached ??= {
    far: farRange(rng(11)),
    mid: midRange(rng(23)),
    near: nearHills(rng(37)),
    wall: wall(rng(53)),
  };
  return cached;
}
