import {
  CanvasTexture, DataTexture, LinearFilter, LinearMipmapLinearFilter, NoColorSpace, RGBAFormat, RepeatWrapping,
  SRGBColorSpace, Texture, UnsignedByteType,
} from 'three';
import { clamp, lerp, mulberry32, smoothstep } from '../core/math';

/** Tileable value noise. `period` is the lattice size and must be an integer. */
export class TileNoise {
  private readonly table: Float32Array;
  constructor(seed: number) {
    const r = mulberry32(seed);
    this.table = new Float32Array(4096).map(() => r());
  }
  private at(x: number, y: number, period: number): number {
    const xi = ((x % period) + period) % period;
    const yi = ((y % period) + period) % period;
    let h = Math.imul(xi + 1, 0x1f123bb5) ^ Math.imul(yi + 1, 0x5f356495) ^ Math.imul(period, 0x27d4eb2d);
    h = Math.imul(h ^ (h >>> 15), 0x2c1b3c6d);
    return this.table[(h ^ (h >>> 13)) & 4095] as number;
  }
  sample(u: number, v: number, period: number): number {
    const x = u * period;
    const y = v * period;
    const x0 = Math.floor(x);
    const y0 = Math.floor(y);
    const fx = x - x0;
    const fy = y - y0;
    const sx = fx * fx * (3 - 2 * fx);
    const sy = fy * fy * (3 - 2 * fy);
    return lerp(
      lerp(this.at(x0, y0, period), this.at(x0 + 1, y0, period), sx),
      lerp(this.at(x0, y0 + 1, period), this.at(x0 + 1, y0 + 1, period), sx),
      sy,
    );
  }
  fbm(u: number, v: number, period: number, octaves: number): number {
    let sum = 0;
    let amp = 0.5;
    let total = 0;
    let p = period;
    for (let i = 0; i < octaves; i++) {
      sum += this.sample(u, v, p) * amp;
      total += amp;
      amp *= 0.5;
      p *= 2;
    }
    return sum / total;
  }
}

export interface PBRMaps {
  map: Texture;
  normalMap: Texture;
  /** Green = roughness, blue = metalness, matching three.js channel use. */
  ormMap: Texture;
}

export interface Texel {
  /** sRGB 0..1 */
  r: number;
  g: number;
  b: number;
  height: number;
  rough: number;
  metal: number;
}

function dataTexture(data: Uint8Array, size: number, srgb: boolean, tile: number): DataTexture {
  const t = new DataTexture(data, size, size, RGBAFormat, UnsignedByteType);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.magFilter = LinearFilter;
  t.minFilter = LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = 8;
  t.colorSpace = srgb ? SRGBColorSpace : NoColorSpace;
  // World and weapon geometry carry UVs in metres, so repeat = 1 / tile size in metres.
  t.repeat.set(1 / tile, 1 / tile);
  t.needsUpdate = true;
  return t;
}

/** Bakes albedo, tangent-space normal and roughness/metalness maps from a per-texel surface function. */
export function bakePBR(size: number, tile: number, bump: number, shade: (u: number, v: number, out: Texel) => void): PBRMaps {
  const px = size * size;
  const albedo = new Uint8Array(px * 4);
  const orm = new Uint8Array(px * 4);
  const normal = new Uint8Array(px * 4);
  const height = new Float32Array(px);
  const t: Texel = { r: 0, g: 0, b: 0, height: 0, rough: 1, metal: 0 };
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const i = y * size + x;
      shade(x / size, y / size, t);
      height[i] = t.height;
      albedo[i * 4] = clamp(t.r, 0, 1) * 255;
      albedo[i * 4 + 1] = clamp(t.g, 0, 1) * 255;
      albedo[i * 4 + 2] = clamp(t.b, 0, 1) * 255;
      albedo[i * 4 + 3] = 255;
      orm[i * 4] = 255;
      orm[i * 4 + 1] = clamp(t.rough, 0.02, 1) * 255;
      orm[i * 4 + 2] = clamp(t.metal, 0, 1) * 255;
      orm[i * 4 + 3] = 255;
    }
  }
  const h = (x: number, y: number): number => height[((y + size) % size) * size + ((x + size) % size)] as number;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = (h(x - 1, y) - h(x + 1, y)) * bump;
      const dy = (h(x, y - 1) - h(x, y + 1)) * bump;
      const inv = 1 / Math.hypot(dx, dy, 1);
      const i = (y * size + x) * 4;
      normal[i] = (dx * inv * 0.5 + 0.5) * 255;
      normal[i + 1] = (dy * inv * 0.5 + 0.5) * 255;
      normal[i + 2] = (inv * 0.5 + 0.5) * 255;
      normal[i + 3] = 255;
    }
  }
  return {
    map: dataTexture(albedo, size, true, tile),
    normalMap: dataTexture(normal, size, false, tile),
    ormMap: dataTexture(orm, size, false, tile),
  };
}

const grey = (t: Texel, v: number, tint: readonly [number, number, number] = [1, 1, 1]): void => {
  t.r = v * tint[0];
  t.g = v * tint[1];
  t.b = v * tint[2];
};

/** Weathered cast concrete with formwork seams, tie holes and rain streaks. */
export function concreteMaps(): PBRMaps {
  const n = new TileNoise(11);
  return bakePBR(512, 5, 2.6, (u, v, t) => {
    const big = n.fbm(u, v, 4, 4);
    const fine = n.sample(u, v, 128);
    const streak = n.fbm(u, v * 0.06, 32, 3);
    const seam = Math.min(Math.abs(((u * 2) % 1) - 0.5), Math.abs(((v * 2) % 1) - 0.5)) < 0.0045 ? 1 : 0;
    const hu = ((u * 4) % 1) - 0.5;
    const hv = ((v * 4) % 1) - 0.5;
    const hole = 1 - smoothstep(0.018, 0.03, Math.hypot(hu, hv));
    const pore = smoothstep(0.86, 0.95, n.sample(u, v, 64));
    const c = 0.74 + (big - 0.5) * 0.3 + (fine - 0.5) * 0.07 - streak * 0.14 - seam * 0.2 - hole * 0.35 - pore * 0.1;
    grey(t, c, [1, 0.985, 0.95]);
    t.height = big * 0.5 + fine * 0.12 - seam * 0.5 - hole * 0.9 - pore * 0.3;
    t.rough = 0.82 + (fine - 0.5) * 0.2 - streak * 0.1;
    t.metal = 0;
  });
}

/** Coarse broken aggregate: only ever seen on the inside faces of fractured concrete. */
export function rubbleMaps(): PBRMaps {
  const n = new TileNoise(47);
  return bakePBR(256, 0.9, 5, (u, v, t) => {
    const big = n.fbm(u, v, 8, 4);
    const stone = smoothstep(0.55, 0.7, n.sample(u, v, 24));
    grey(t, 0.5 + big * 0.25 + stone * 0.18, [1, 0.94, 0.86]);
    t.height = big + stone * 0.5;
    t.rough = 0.97;
    t.metal = 0;
  });
}

/** Monsoon puddle mask, tiling every PUDDLE_TILE metres. 1 = standing water. Shared with the reflection pass. */
export const PUDDLE_TILE = 48;
export function puddleMask(u: number, v: number, n: TileNoise): number {
  const a = n.fbm(u, v, 7, 4);
  return smoothstep(0.53, 0.6, a);
}

/** Fine aggregate that tiles every few metres, plus a separate large-scale puddle mask. */
export const ASPHALT_TILE = 3.2;
export function asphaltMaps(): PBRMaps & { puddles: Texture } {
  const n = new TileNoise(23);
  const maps = bakePBR(1024, ASPHALT_TILE, 1.5, (u, v, t) => {
    const grit = n.sample(u, v, 230);
    const stone = smoothstep(0.62, 0.8, n.sample(u, v, 120));
    const patch = n.fbm(u, v, 5, 4);
    const crack = 1 - smoothstep(0.0015, 0.006, Math.abs(n.fbm(u, v, 5, 5) - 0.5));
    grey(t, 0.27 + (grit - 0.5) * 0.12 + stone * 0.09 + (patch - 0.5) * 0.12 - crack * 0.1, [0.97, 0.99, 1.03]);
    t.height = grit * 0.7 + stone * 0.5 - crack * 0.8;
    t.rough = 0.6 + (grit - 0.5) * 0.25 - patch * 0.1;
    t.metal = 0;
  });
  const size = 512;
  const wet = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const i = (y * size + x) * 4;
      wet[i] = wet[i + 1] = wet[i + 2] = puddleMask(x / size, y / size, n) * 255;
      wet[i + 3] = 255;
    }
  }
  return { ...maps, puddles: dataTexture(wet, size, false, 1) };
}

/** Painted steel: orange-peel paint with chips down to bare metal and rust. Tinted by vertex colour. */
export function paintedMetalMaps(): PBRMaps {
  const n = new TileNoise(31);
  return bakePBR(512, 2.4, 1.6, (u, v, t) => {
    const grime = n.fbm(u, v, 5, 5);
    const chip = smoothstep(0.76, 0.79, n.fbm(u, v, 26, 3));
    const drip = n.fbm(u, v * 0.08, 24, 2);
    const base = 0.98 - grime * 0.22 - drip * 0.12;
    t.r = lerp(base, 0.42, chip);
    t.g = lerp(base, 0.27, chip);
    t.b = lerp(base, 0.18, chip);
    t.height = n.sample(u, v, 128) * 0.08 - chip * 0.7;
    t.rough = lerp(0.36 + grime * 0.25, 0.85, chip);
    t.metal = lerp(0.25, 0.5, chip);
  });
}

/** Showroom enamel after a year of traffic: near-smooth, with dust film and the odd stone chip. */
export function carPaintMaps(): PBRMaps {
  const n = new TileNoise(47);
  return bakePBR(512, 1.8, 0.35, (u, v, t) => {
    const film = n.fbm(u, v, 4, 5);
    const chip = smoothstep(0.9, 0.92, n.fbm(u, v, 64, 2));
    const tone = 1 - film * 0.12;
    t.r = lerp(tone, 0.5, chip);
    t.g = lerp(tone * 0.99, 0.42, chip);
    t.b = lerp(tone * 0.97, 0.36, chip);
    t.height = -chip * 0.5;
    t.rough = lerp(0.3 + film * 0.22, 0.7, chip);
    t.metal = 0.05;
  });
}

/** Polished stainless: mirror-bright with smears and shallow hammering. */
export function stainlessMaps(): PBRMaps {
  const n = new TileNoise(59);
  return bakePBR(512, 1.2, 0.5, (u, v, t) => {
    const smear = n.fbm(u, v, 6, 5);
    const spot = smoothstep(0.88, 0.94, n.fbm(u, v, 56, 2));
    const tone = 1 - smear * 0.08 - spot * 0.25;
    t.r = tone;
    t.g = tone * 0.99;
    t.b = tone * 0.975;
    t.height = n.sample(u, v, 14) * 0.35;
    t.rough = 0.05 + smear * 0.17 + spot * 0.4;
    t.metal = 1 - spot * 0.4;
  });
}

/** Galvanised / structural steel. */
export function steelMaps(): PBRMaps {
  const n = new TileNoise(5);
  return bakePBR(512, 2, 1.1, (u, v, t) => {
    const flake = n.sample(u, v, 40);
    const rust = smoothstep(0.62, 0.86, n.fbm(u, v, 9, 5)) * 0.8;
    const fine = n.sample(u, v, 200);
    t.r = lerp(0.72 + flake * 0.12, 0.46, rust);
    t.g = lerp(0.74 + flake * 0.12, 0.29, rust);
    t.b = lerp(0.76 + flake * 0.12, 0.19, rust);
    t.height = rust * 0.4 + fine * 0.15;
    t.rough = lerp(0.42 + flake * 0.12, 0.9, rust);
    t.metal = lerp(0.9, 0.35, rust);
  });
}

export function woodMaps(): PBRMaps {
  const n = new TileNoise(77);
  return bakePBR(512, 1.6, 2.4, (u, v, t) => {
    const plank = Math.floor(v * 8);
    const edge = Math.min((v * 8) % 1, 1 - ((v * 8) % 1));
    const gap = 1 - smoothstep(0.02, 0.06, edge);
    const warp = n.fbm(u + plank * 0.37, v, 4, 3);
    const grain = Math.sin((v * 90 + warp * 9 + n.sample(u * 0.5 + plank * 0.21, v, 16) * 3) * 2.2) * 0.5 + 0.5;
    const tone = 0.62 + n.sample(plank / 8, 0.3, 8) * 0.28 - grain * 0.07 - gap * 0.4;
    t.r = tone;
    t.g = tone * 0.79;
    t.b = tone * 0.57;
    t.height = grain * 0.25 - gap;
    t.rough = 0.78 + grain * 0.12;
    t.metal = 0;
  });
}

/** Sidewalk pavers. */
export function paverMaps(): PBRMaps {
  const n = new TileNoise(91);
  return bakePBR(512, 2.4, 3, (u, v, t) => {
    const gy = v * 8;
    const gx = u * 4 + (Math.floor(gy) % 2) * 0.5;
    const e = Math.min(gx % 1, 1 - (gx % 1), (gy % 1) * 0.5, (1 - (gy % 1)) * 0.5);
    const joint = 1 - smoothstep(0.012, 0.03, e);
    const id = n.sample(Math.floor(gx) / 4, Math.floor(gy) / 8, 8);
    const dirt = n.fbm(u, v, 6, 4);
    grey(t, 0.56 + id * 0.16 - dirt * 0.2 - joint * 0.22, [1, 0.95, 0.89]);
    t.height = -joint + n.sample(u, v, 128) * 0.15;
    t.rough = 0.5 + dirt * 0.4;
    t.metal = 0;
  });
}

export interface FacadeStyle {
  wall: string;
  frame: string;
  glass: string;
  seed: number;
  /** Share of windows lit at dusk. */
  lit: number;
  strip: boolean;
}

/** One 4-bay x 4-floor facade tile (16 m x 14 m) with an emissive map for lit windows. */
export const FACADE_W = 16;
export const FACADE_H = 14;
export function facadeMaps(style: FacadeStyle): { map: Texture; emissiveMap: Texture; ormMap: Texture } {
  const W = 1024;
  const H = 896;
  const rnd = mulberry32(style.seed);
  const mk = (): [HTMLCanvasElement, CanvasRenderingContext2D] => {
    const c = document.createElement('canvas');
    c.width = W;
    c.height = H;
    return [c, c.getContext('2d') as CanvasRenderingContext2D];
  };
  const [cMap, map] = mk();
  const [cEm, em] = mk();
  const [cOrm, orm] = mk();
  map.fillStyle = style.wall;
  map.fillRect(0, 0, W, H);
  em.fillStyle = '#000';
  em.fillRect(0, 0, W, H);
  orm.fillStyle = 'rgb(255,215,0)';
  orm.fillRect(0, 0, W, H);
  // Weathering streaks.
  for (let i = 0; i < 260; i++) {
    map.fillStyle = `rgba(20,16,12,${rnd() * 0.07})`;
    map.fillRect(rnd() * W, rnd() * H, 2 + rnd() * 9, 60 + rnd() * 280);
  }
  const bw = W / 4;
  const bh = H / 4;
  const warm = ['#ffcf87', '#ffe0ad', '#ffb765', '#d7ecff', '#fff2d0'];
  for (let y = 0; y < 4; y++) {
    for (let x = 0; x < 4; x++) {
      const mxp = style.strip ? 5 : 38;
      const x0 = x * bw + mxp;
      const y0 = y * bh + 46;
      const w = bw - mxp * 2;
      const h = bh - (style.strip ? 78 : 88);
      map.fillStyle = 'rgba(0,0,0,.45)';
      map.fillRect(x0 - 8, y0 - 8, w + 16, h + 16);
      map.fillStyle = style.frame;
      map.fillRect(x0 - 5, y0 - 5, w + 10, h + 10);
      const panes = style.strip ? 3 : 2;
      const litWindow = rnd() < style.lit;
      const tone = warm[Math.floor(rnd() * warm.length)] as string;
      for (let p = 0; p < panes; p++) {
        const pw = w / panes;
        const px = x0 + p * pw + 3;
        const g = map.createLinearGradient(px, y0, px + pw, y0 + h);
        g.addColorStop(0, style.glass);
        g.addColorStop(0.5, '#0d1620');
        g.addColorStop(1, style.glass);
        map.fillStyle = g;
        map.fillRect(px, y0, pw - 6, h);
        orm.fillStyle = 'rgb(255,22,40)';
        orm.fillRect(px, y0, pw - 6, h);
        if (litWindow && rnd() > 0.18) {
          em.globalAlpha = 0.35 + rnd() * 0.6;
          em.fillStyle = tone;
          em.fillRect(px, y0, pw - 6, h);
          em.globalAlpha = 1;
          // Curtains and silhouettes, so lit rooms do not read as flat stickers.
          em.fillStyle = 'rgba(0,0,0,.55)';
          if (rnd() < 0.5) em.fillRect(px, y0, (pw - 6) * (0.2 + rnd() * 0.3), h);
          if (rnd() < 0.4) em.fillRect(px + rnd() * pw * 0.5, y0 + h * 0.55, pw * 0.3, h * 0.45);
          em.fillStyle = 'rgba(0,0,0,.35)';
          em.fillRect(px, y0, pw - 6, h * 0.12);
        }
      }
      if (!style.strip && rnd() < 0.4) {
        // Window air conditioner with a rust streak below.
        map.fillStyle = '#b9b4a6';
        map.fillRect(x0 + w * 0.55, y0 + h - 34, 62, 40);
        map.fillStyle = 'rgba(40,40,40,.6)';
        for (let k = 0; k < 6; k++) map.fillRect(x0 + w * 0.55 + 5, y0 + h - 30 + k * 6, 52, 2);
        map.fillStyle = 'rgba(96,52,24,.35)';
        map.fillRect(x0 + w * 0.55 + 14, y0 + h + 6, 14, 40);
        em.fillStyle = '#000';
        em.fillRect(x0 + w * 0.55, y0 + h - 34, 62, 40);
      }
    }
    map.fillStyle = 'rgba(0,0,0,.35)';
    map.fillRect(0, (y + 1) * bh - 6, W, 6);
    map.fillStyle = 'rgba(255,255,255,.09)';
    map.fillRect(0, (y + 1) * bh - 12, W, 5);
  }
  const wrap = (c: HTMLCanvasElement, srgb: boolean): Texture => {
    const t = new CanvasTexture(c);
    t.wrapS = t.wrapT = RepeatWrapping;
    t.anisotropy = 8;
    t.colorSpace = srgb ? SRGBColorSpace : NoColorSpace;
    t.repeat.set(1 / FACADE_W, 1 / FACADE_H);
    return t;
  };
  return { map: wrap(cMap, true), emissiveMap: wrap(cEm, true), ormMap: wrap(cOrm, false) };
}

export interface SignStyle {
  lines: string[];
  sub?: string;
  bg: string;
  fg: string;
  border?: string;
  /** Rounded neon-tube outline lettering instead of painted lettering. */
  neon?: boolean;
  aspect: number;
}

export function signTexture(s: SignStyle): CanvasTexture {
  const H = 256;
  const W = Math.min(2048, Math.round(H * s.aspect));
  const c = document.createElement('canvas');
  c.width = W;
  c.height = H;
  const g = c.getContext('2d') as CanvasRenderingContext2D;
  g.fillStyle = s.bg;
  g.fillRect(0, 0, W, H);
  if (!s.neon) {
    const grad = g.createLinearGradient(0, 0, 0, H);
    grad.addColorStop(0, 'rgba(255,255,255,.18)');
    grad.addColorStop(1, 'rgba(0,0,0,.28)');
    g.fillStyle = grad;
    g.fillRect(0, 0, W, H);
  }
  g.lineWidth = 10;
  g.strokeStyle = s.border ?? s.fg;
  g.strokeRect(12, 12, W - 24, H - 24);
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.lineJoin = 'round';
  const area = s.sub ? H * 0.68 : H * 0.86;
  const rowH = area / s.lines.length;
  s.lines.forEach((line, i) => {
    let size = rowH * 0.86;
    const font = (px: number): string => `italic 900 ${px}px "Arial Black", Impact, "Helvetica Neue", Arial, sans-serif`;
    g.font = font(size);
    const w = g.measureText(line).width;
    if (w > W - 70) size *= (W - 70) / w;
    g.font = font(size);
    const y = H * 0.09 + rowH * (i + 0.5);
    if (s.neon) {
      g.shadowColor = s.fg;
      g.shadowBlur = 34;
      g.strokeStyle = s.fg;
      g.lineWidth = Math.max(4, size * 0.07);
      g.strokeText(line, W / 2, y);
      g.shadowBlur = 0;
      g.strokeStyle = '#ffffff';
      g.lineWidth = Math.max(1.5, size * 0.02);
      g.strokeText(line, W / 2, y);
    } else {
      g.fillStyle = 'rgba(0,0,0,.45)';
      g.fillText(line, W / 2 + 5, y + 6);
      g.fillStyle = s.fg;
      g.fillText(line, W / 2, y);
    }
  });
  if (s.sub) {
    g.font = `700 ${H * 0.12}px Arial, sans-serif`;
    g.fillStyle = s.border ?? s.fg;
    g.fillText(s.sub, W / 2, H * 0.84, W - 60);
  }
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}
