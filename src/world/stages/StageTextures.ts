import { CanvasTexture, DoubleSide, type Material, MeshStandardMaterial, NoColorSpace, RepeatWrapping, SRGBColorSpace, type Texture } from 'three';
import { clamp, lerp, mulberry32, smoothstep } from '../../core/math';
import type { MaterialLibrary } from '../MaterialLibrary';
import { type PBRMaps, TileNoise, bakePBR } from '../Textures';

/** Rain channels: noise stretched down the wall and carved deeper with every octave. */
function erosion(n: TileNoise, u: number, v: number): number {
  const wander = n.fbm(u, v, 4, 3) * 0.06;
  const wide = n.sample(u + wander, v * 0.12, 16);
  const thin = n.sample(u + wander * 2, v * 0.2, 48);
  const fine = n.sample(u, v, 64);
  return clamp(smoothstep(0.5, 0.95, wide) * 0.6 + smoothstep(0.55, 0.95, thin) * 0.35 + (fine - 0.5) * 0.12, 0, 1);
}

interface Block { id: number; edge: number }
/** Courses of cut stone with staggered, uneven joints. */
function ashlar(n: TileNoise, u: number, v: number, rows: number, cols: number): Block {
  const y = v * rows;
  const row = Math.floor(y);
  const x = u * cols + (row % 2) * 0.5 + (n.sample(row / rows, 0.37, rows) - 0.5) * 0.3;
  const col = Math.floor(x);
  const w = 1.6;
  const jitter = (n.sample(u, v, 40) - 0.5) * 0.05;
  return { id: n.sample((((col % cols) + cols) % cols) / cols, row / rows, 32), edge: Math.min(Math.min(x - col, 1 - (x - col)) * w, y - row, 1 - (y - row)) + jitter };
}

/** Volcanic tuff blocks of the old city wall. */
function adobeMaps(): PBRMaps {
  const n = new TileNoise(131);
  return bakePBR(512, 3.2, 4.2, (u, v, t) => {
    const b = ashlar(n, u, v, 8, 4);
    const joint = 1 - smoothstep(0.03, 0.12, b.edge);
    const cut = erosion(n, u, v);
    const pit = smoothstep(0.68, 0.82, n.fbm(u, v, 40, 2));
    const broad = n.fbm(u, v, 3, 4);
    const moss = smoothstep(0.6, 0.78, n.fbm(u + 0.3, v, 5, 4)) * (0.35 + joint * 0.5);
    const tone = 0.6 + (b.id - 0.5) * 0.22 + (broad - 0.5) * 0.22 - cut * 0.2 - joint * 0.12 - pit * 0.1;
    t.r = lerp(tone * 1.02, 0.3, moss);
    t.g = lerp(tone * 0.93, 0.33, moss);
    t.b = lerp(tone * 0.78, 0.2, moss);
    t.height = 0.5 + b.id * 0.12 - joint * 0.55 - cut * 0.3 - pit * 0.28 + n.sample(u, v, 128) * 0.06;
    t.rough = 0.92 - moss * 0.08 - cut * 0.06;
    t.metal = 0;
  });
}

/** River cobbles worn round, with grit between them. */
const COBBLE_TILE = 2.6;
function cobbleMaps(): PBRMaps {
  const n = new TileNoise(149);
  const rnd = mulberry32(149);
  const N = 13;
  const stones = Array.from({ length: N * N }, () => [rnd(), rnd(), rnd()] as const);
  return bakePBR(512, COBBLE_TILE, 5, (u, v, t) => {
    const x = u * N;
    const y = v * N;
    const cx = Math.floor(x);
    const cy = Math.floor(y);
    let near = 9;
    let next = 9;
    let id = 0;
    for (let j = -1; j <= 1; j++) {
      for (let i = -1; i <= 1; i++) {
        const [a, b, c] = stones[((cy + j + N) % N) * N + ((cx + i + N) % N)] as readonly [number, number, number];
        const d = Math.hypot(cx + i + 0.22 + a * 0.56 - x, cy + j + 0.22 + b * 0.56 - y);
        if (d < near) { next = near; near = d; id = c; } else if (d < next) next = d;
      }
    }
    const crown = smoothstep(0.02, 0.5, next - near) * (0.7 + 0.3 * (1 - smoothstep(0.1, 0.6, near)));
    const grit = n.sample(u, v, 150);
    const dirt = n.fbm(u, v, 4, 4);
    const tone = lerp(0.32 + grit * 0.1, 0.42 + id * 0.2 + (grit - 0.5) * 0.07, crown) - dirt * 0.1;
    t.r = tone * 1.03;
    t.g = tone * 0.98;
    t.b = tone * 0.9;
    t.height = Math.sqrt(crown) * 0.95 + grit * 0.07;
    t.rough = lerp(0.95, 0.62, crown) + dirt * 0.1;
    t.metal = 0;
  });
}

/** Rows of half-round clay tiles running down the slope (v), lichen in the troughs. */
function tileMaps(): PBRMaps {
  const n = new TileNoise(163);
  return bakePBR(512, 2, 5, (u, v, t) => {
    const cols = 8;
    const rows = 5;
    const x = u * cols;
    const col = Math.floor(x);
    const f = (x - col) * 2 - 1;
    const y = v * rows + n.sample(col / cols, 0.5, cols) * 0.2;
    const row = Math.floor(y);
    const lap = y - row;
    const round = Math.sqrt(Math.max(0, 1 - f * f));
    const id = n.sample(col / cols, (((row % rows) + rows) % rows) / rows, 40);
    const step = smoothstep(0, 0.1, lap);
    const lichen = smoothstep(0.55, 0.75, n.fbm(u, v, 9, 4)) * (1 - round * 0.5);
    const tone = (0.72 + (id - 0.5) * 0.34) * (0.55 + 0.45 * round) * (0.7 + 0.3 * step) + (n.sample(u, v, 128) - 0.5) * 0.07;
    t.r = lerp(tone, 0.36, lichen * 0.7);
    t.g = lerp(tone * 0.94, 0.37, lichen * 0.7);
    t.b = lerp(tone * 0.88, 0.3, lichen * 0.7);
    t.height = round * 0.85 + (1 - lap) * 0.25 * step;
    t.rough = 0.82 + lichen * 0.12 - id * 0.1;
    t.metal = 0;
  });
}

function grassMaps(): PBRMaps {
  const n = new TileNoise(177);
  return bakePBR(512, 3, 3.4, (u, v, t) => {
    const blade = n.sample(u, v * 0.4, 190);
    const tuft = n.fbm(u, v, 14, 4);
    const dry = smoothstep(0.48, 0.72, n.fbm(u, v, 4, 4));
    const k = 0.55 + blade * 0.35 + (tuft - 0.5) * 0.5;
    t.r = lerp(0.29, 0.45, dry) * k * 1.1;
    t.g = lerp(0.35, 0.41, dry) * k * 1.1;
    t.b = lerp(0.18, 0.25, dry) * k * 1.1;
    t.height = tuft * 0.7 + blade * 0.4;
    t.rough = 0.95;
    t.metal = 0;
  });
}

export const BAYS = 4;
const BAY = 4;
const GROUND = 4;
const UPPER = 3.6;

/** Four bays of ground floor: cut stone, two arched doors, two barred windows. */
function stoneFaceMaps(): PBRMaps {
  const n = new TileNoise(191);
  const W = BAY * BAYS;
  const maps = bakePBR(1024, 1, 3, (u, v, t) => {
    const x = (u * W) % BAY - BAY / 2;
    const bay = Math.floor((u * W) / BAY);
    const y = v * GROUND;
    const door = bay % 2 === 0;
    const half = door ? 1.05 : 0.62;
    const sill = door ? 0 : 1.15;
    const spring = door ? 1.95 : 2.2;
    const over = y > spring ? Math.hypot(x, (y - spring) * (door ? 1 : 1.15)) : Math.abs(x);
    const open = over < half && y > sill;
    const frame = !open && over < half + 0.24 && y > sill - (door ? 0 : 0.2);
    const b = ashlar(n, u, v, 8, 20);
    const joint = 1 - smoothstep(0.04, 0.14, b.edge);
    // The picture is four times as wide as it is tall.
    const cut = erosion(n, u * 4, v);
    const worn = smoothstep(0.54, 0.62, n.fbm(u * 4, v, 3, 5) * 0.6 + n.fbm(u, v, 5, 2) * 0.4 + smoothstep(1.3, 0, y) * 0.16);
    if (open) {
      const rim = smoothstep(half, half - 0.09, over);
      if (door) {
        const plank = Math.abs(((x * 5) % 1 + 1) % 1 - 0.5);
        const rail = Math.abs(((y + 0.1) % 0.85) - 0.42) < 0.07 ? 1 : 0;
        const stud = rail && Math.abs((((x * 5) % 1) + 1) % 1 - 0.5) < 0.12 ? 1 : 0;
        const tone = 0.26 + n.sample(u * 4, v, 60) * 0.08 - (plank > 0.46 ? 0.12 : 0) + rail * 0.05;
        t.r = tone * 1.12; t.g = tone * 0.82; t.b = tone * 0.58;
        if (stud) { t.r = t.g = t.b = 0.3; }
        t.height = -1.1 * rim + rail * 0.12 + stud * 0.15 - (plank > 0.46 ? 0.15 : 0);
        t.rough = 0.66; t.metal = 0;
      } else {
        const bar = Math.abs((((x * 5) % 1) + 1) % 1 - 0.5) < 0.12 || Math.abs((y % 0.55) - 0.27) < 0.035;
        t.r = t.g = t.b = bar ? 0.2 : 0.07;
        t.height = (bar ? -0.5 : -1.5) * rim;
        t.rough = bar ? 0.6 : 0.3; t.metal = 0;
      }
      return;
    }
    // Lime plaster over stone, fallen away where water gets at it.
    const lime = 0.84 + (n.fbm(u * 4, v, 6, 3) - 0.5) * 0.16 - cut * 0.24;
    const stone = 0.58 + (b.id - 0.5) * 0.2 - joint * 0.2 - cut * 0.12;
    const k = frame ? 0 : worn;
    t.r = lerp(lime, stone * 1.02, k);
    t.g = lerp(lime * 0.97, stone * 0.93, k);
    t.b = lerp(lime * 0.9, stone * 0.78, k);
    if (frame) { const f = 0.74 - cut * 0.16 + (b.id - 0.5) * 0.1; t.r = f; t.g = f * 0.95; t.b = f * 0.85; }
    t.height = frame ? 0.35 : lerp(0, -0.22 - joint * 0.3, k) - cut * 0.1;
    t.rough = 0.88 - cut * 0.06;
    t.metal = 0;
  });
  for (const m of [maps.map, maps.normalMap, maps.ormMap]) m.repeat.set(1 / W, 1 / GROUND);
  return maps;
}

/** Four bays of upper floor: sliding capiz-shell windows between posts, turned balusters below. */
function capizMaps(): { map: Texture; glow: Texture; orm: Texture } {
  const W = 1024;
  const H = 230;
  const S = 2;
  const make = (): [HTMLCanvasElement, CanvasRenderingContext2D] => {
    const c = document.createElement('canvas');
    c.width = W * S;
    c.height = H * S;
    const g = c.getContext('2d') as CanvasRenderingContext2D;
    g.scale(S, S);
    return [c, g];
  };
  const [cm, m] = make();
  const [cg, g] = make();
  const [co, o] = make();
  const rnd = mulberry32(203);
  m.fillStyle = '#f1ebdd'; m.fillRect(0, 0, W, H);
  g.fillStyle = '#000'; g.fillRect(0, 0, W, H);
  o.fillStyle = 'rgb(255,215,0)'; o.fillRect(0, 0, W, H);
  for (let i = 0; i < 240; i++) { m.fillStyle = `rgba(70,56,38,${rnd() * 0.08})`; m.fillRect(rnd() * W, rnd() * H * 0.6, 1 + rnd() * 5, 30 + rnd() * 160); }
  const px = W / 16;
  for (let b = 0; b < BAYS; b++) {
    const x0 = b * BAY * px;
    const lit = rnd() < 0.55;
    // Window band.
    const wx = x0 + 0.42 * px;
    const ww = 3.16 * px;
    const wy = 0.5 * px;
    const wh = 1.75 * px;
    m.fillStyle = '#4c3322'; m.fillRect(wx - 6, wy - 6, ww + 12, wh + 12);
    o.fillStyle = 'rgb(255,150,0)'; o.fillRect(wx - 6, wy - 6, ww + 12, wh + 12);
    const panels = 4;
    const slid = rnd() < 0.4 ? Math.floor(rnd() * panels) : -1;
    for (let p = 0; p < panels; p++) {
      const pw = ww / panels;
      const x = wx + p * pw + 2;
      if (p === slid) {
        m.fillStyle = '#17130f'; m.fillRect(x, wy, pw - 4, wh);
        if (lit) { g.fillStyle = '#c98d48'; g.globalAlpha = 0.55; g.fillRect(x, wy, pw - 4, wh); g.globalAlpha = 1; }
        continue;
      }
      const nx = 5;
      const ny = 13;
      const sx = (pw - 4) / nx;
      const sy = wh / ny;
      for (let j = 0; j < ny; j++) {
        for (let i = 0; i < nx; i++) {
          const k = 0.8 + rnd() * 0.2;
          m.fillStyle = `rgb(${226 * k},${216 * k},${192 * k})`;
          m.fillRect(x + i * sx + 0.7, wy + j * sy + 0.7, sx - 1.4, sy - 1.4);
          o.fillStyle = `rgb(255,${70 + rnd() * 40},0)`;
          o.fillRect(x + i * sx + 0.7, wy + j * sy + 0.7, sx - 1.4, sy - 1.4);
          if (lit) { g.fillStyle = `rgb(${215 * k},${150 * k},${78 * k})`; g.fillRect(x + i * sx + 0.9, wy + j * sy + 0.9, sx - 1.8, sy - 1.8); }
        }
      }
    }
    // Transom of coloured glass above, balusters below.
    for (let i = 0; i < 8; i++) {
      const c = ['#7a2f28', '#c79a3e', '#2f5f55', '#c9b98d'][i % 4] as string;
      m.fillStyle = '#4c3322'; m.fillRect(wx + (i * ww) / 8, 0.14 * px, ww / 8, 0.28 * px);
      m.fillStyle = c; m.fillRect(wx + (i * ww) / 8 + 2, 0.14 * px + 2, ww / 8 - 4, 0.28 * px - 4);
      if (lit) { g.globalAlpha = 0.5; g.fillStyle = c; g.fillRect(wx + (i * ww) / 8 + 2, 0.14 * px + 2, ww / 8 - 4, 0.28 * px - 4); g.globalAlpha = 1; }
    }
    m.fillStyle = '#1e1712'; m.fillRect(wx, 2.5 * px, ww, 0.72 * px);
    for (let i = 0; i < 16; i++) {
      const x = wx + ((i + 0.5) * ww) / 16;
      m.fillStyle = '#8a6440';
      m.fillRect(x - 2.4, 2.5 * px, 4.8, 0.72 * px);
      m.fillStyle = '#a97f55';
      m.beginPath(); m.ellipse(x, 2.9 * px, 4.6, 0.17 * px, 0, 0, 7); m.fill();
    }
    m.fillStyle = 'rgba(0,0,0,.28)'; m.fillRect(wx - 6, wy - 8, ww + 12, 5);
  }
  const wrap = (c: HTMLCanvasElement, srgb: boolean): Texture => {
    const t = new CanvasTexture(c);
    t.wrapS = t.wrapT = RepeatWrapping;
    t.anisotropy = 8;
    t.colorSpace = srgb ? SRGBColorSpace : NoColorSpace;
    t.repeat.set(1 / (BAY * BAYS), 1 / UPPER);
    return t;
  };
  return { map: wrap(cm, true), glow: wrap(cg, true), orm: wrap(co, false) };
}

/** A sprig, so foliage has leaf-shaped edges. */
function leafTexture(): Texture {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d') as CanvasRenderingContext2D;
  const rnd = mulberry32(7);
  for (let i = 0; i < 26; i++) {
    const k = 150 + rnd() * 105;
    g.save();
    g.translate(18 + rnd() * 92, 18 + rnd() * 92);
    g.rotate(rnd() * 7);
    g.fillStyle = `rgb(${k},${k},${k})`;
    g.beginPath(); g.ellipse(0, 0, 14, 5.6, 0, 0, 7); g.fill();
    g.fillStyle = 'rgba(0,0,0,.25)'; g.fillRect(-12, -0.5, 24, 1);
    g.restore();
  }
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  return t;
}

/** The location's own materials. Baked when it is picked, freed when another one is. */
export function stageMaterials(mats: MaterialLibrary): Record<string, Material> {
  const pbr = (m: PBRMaps, bump: number): MeshStandardMaterial => {
    const mat = new MeshStandardMaterial({ map: m.map, normalMap: m.normalMap, roughnessMap: m.ormMap, metalnessMap: m.ormMap, roughness: 1, metalness: 1, vertexColors: true });
    mat.normalScale.set(bump, bump);
    return mat;
  };
  const cobble = pbr(cobbleMaps(), 1);
  cobble.userData.shaderPatch = mats.puddlePatch(COBBLE_TILE);
  const upper = capizMaps();
  return {
    adobe: pbr(adobeMaps(), 1),
    cobble,
    tile: pbr(tileMaps(), 1),
    grass: pbr(grassMaps(), 0.8),
    stoneface: pbr(stoneFaceMaps(), 1),
    capiz: new MeshStandardMaterial({
      map: upper.map, emissiveMap: upper.glow, emissive: '#ffffff', emissiveIntensity: 0.9, roughnessMap: upper.orm, metalnessMap: upper.orm, roughness: 1, metalness: 1, vertexColors: true,
    }),
    leaf: new MeshStandardMaterial({ map: leafTexture(), alphaTest: 0.5, roughness: 0.75, metalness: 0, vertexColors: true, side: DoubleSide }),
  };
}
