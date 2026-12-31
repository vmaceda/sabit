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

export function dataTexture(data: Uint8Array, size: number, srgb: boolean, tile: number): DataTexture {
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

/** Monsoon puddle mask, tiling every PUDDLE_TILE metres. 1 = standing water. Shared with the reflection pass. */
export const PUDDLE_TILE = 48;
export function puddleMask(u: number, v: number, n: TileNoise): number {
  const a = n.fbm(u, v, 7, 4);
  return smoothstep(0.53, 0.6, a);
}

export function puddleTexture(): Texture {
  const n = new TileNoise(23);
  const size = 512;
  const wet = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const i = (y * size + x) * 4;
      wet[i] = wet[i + 1] = wet[i + 2] = puddleMask(x / size, y / size, n) * 255;
      wet[i + 3] = 255;
    }
  }
  return dataTexture(wet, size, false, 1);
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
