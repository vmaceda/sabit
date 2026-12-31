import { BoxGeometry, BufferAttribute, BufferGeometry, CatmullRomCurve3, Color, CylinderGeometry, Matrix4, MeshStandardMaterial, DoubleSide, TubeGeometry, Vector3 } from 'three';
import type { Batcher } from './Batcher';

const { PI, sin, cos, abs, floor, min, max } = Math;
/** Faded by sun and soap. */
const DYES = ['#d6d0c2', '#e4e0d6', '#2f4d70', '#8f4438', '#b08c3c', '#4a6d60', '#6a4a68', '#26303c', '#7d9aae', '#c98a86', '#5f6f3e', '#a8a49a'];
const DENIM = ['#33465f', '#4a5f7a', '#23293a', '#6d6250', '#3c3f3a'];
const PEGS = ['#b89a68', '#b89a68', '#3f7fae', '#b8433a', '#4f9a5a'];

/** Way the wind moves cloth. `uv.x` holds a whole number (its beat) plus the way it faces, `uv.y` how far it hangs below the line. */
export function windPatch(time: { value: number }): (shader: { uniforms: Record<string, unknown>; vertexShader: string }) => void {
  return (shader) => {
    shader.uniforms.windTime = time;
    shader.vertexShader = shader.vertexShader
      .replace('void main() {', 'uniform float windTime;\nvoid main() {')
      .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
        float beat = floor(uv.x);
        float faces = fract(uv.x) * 7.0;
        float drop = uv.y;
        vec3 outward = vec3(sin(faces), 0.0, cos(faces));
        vec3 lengthwise = vec3(outward.z, 0.0, -outward.x);
        float along = dot(position, lengthwise);
        float gust = 0.55 + 0.45 * sin(windTime * 0.43 + dot(position.xz, vec2(0.11, 0.07)));
        float swing = gust * (0.16 + 0.15 * sin(windTime * 1.55 + beat * 2.4) + 0.07 * sin(windTime * 2.9 + beat));
        float wave = windTime * 4.6 - drop * 6.5 + along * 7.0 + beat * 1.7;
        objectNormal = normalize(objectNormal + (lengthwise * 0.30 + vec3(0.0, 0.28, 0.0)) * cos(wave) * gust * min(1.0, drop * 1.6));`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        transformed += outward * (drop * swing + sin(wave) * 0.028 * gust * min(1.0, drop * 1.5));
        transformed += lengthwise * sin(windTime * 1.1 + beat * 3.0) * 0.045 * gust * drop;
        transformed.y += drop * swing * swing * 0.5;`);
  };
}

export function laundryMaterial(time: { value: number }): MeshStandardMaterial {
  const m = new MeshStandardMaterial({ color: '#ffffff', roughness: 0.94, metalness: 0, vertexColors: true, side: DoubleSide });
  m.name = 'laundry';
  m.userData.shaderPatch = windPatch(time);
  return m;
}

type Point = [number, number, number];
type Dye = (u: number, v: number) => Color;

/** A paper pennant for a fiesta line, hanging from its origin and facing `yaw`. It moves like the washing. */
export function pennant(yaw: number, beat: number, m: Matrix4): BufferGeometry {
  const g = new BufferGeometry();
  const face = ((yaw % (2 * PI)) + 2 * PI) % (2 * PI);
  const uv = beat % 48 + face / 7;
  g.setAttribute('position', new BufferAttribute(new Float32Array([-0.17, 0, 0, -0.07, -0.25, 0.012, 0.17, 0, 0, 0.17, 0, 0, -0.07, -0.25, 0.012, 0.07, -0.25, 0.012, -0.07, -0.25, 0.012, 0, -0.42, 0, 0.07, -0.25, 0.012]), 3));
  g.setAttribute('uv', new BufferAttribute(new Float32Array([uv, 0, uv, 0.5, uv, 0, uv, 0, uv, 0.5, uv, 0.5, uv, 0.5, uv, 0.85, uv, 0.5]), 2));
  g.computeVertexNormals();
  return g.applyMatrix4(m);
}

/** Collects one garment's cloth. */
class Cloth {
  readonly pos: number[] = [];
  readonly col: number[] = [];

  /** A grid of points, `around` joins its two long edges into a tube. */
  grid(nu: number, nv: number, at: (u: number, v: number) => Point, dye: Dye): void {
    const p: Point[][] = [];
    for (let j = 0; j <= nv; j++) p.push(Array.from({ length: nu + 1 }, (_, i) => at(i / nu, j / nv)));
    for (let j = 0; j < nv; j++) {
      for (let i = 0; i < nu; i++) {
        const c = dye((i + 0.5) / nu, (j + 0.5) / nv);
        const [a, b, d, e] = [p[j][i], p[j][i + 1], p[j + 1][i], p[j + 1][i + 1]] as [Point, Point, Point, Point];
        for (const q of [a, d, b, b, d, e]) { this.pos.push(...q); this.col.push(c.r, c.g, c.b); }
      }
    }
  }

  /** Normals shared by neighbours, so folds are round. */
  geometry(beat: number, facing: number, top: number): BufferGeometry {
    const g = new BufferGeometry();
    const n = this.pos.length / 3;
    const sum = new Map<string, Vector3>();
    const key = (i: number): string => `${Math.round(this.pos[i * 3] * 2000)},${Math.round(this.pos[i * 3 + 1] * 2000)},${Math.round(this.pos[i * 3 + 2] * 2000)}`;
    const v = [new Vector3(), new Vector3(), new Vector3()];
    for (let i = 0; i < n; i += 3) {
      v.forEach((q, k) => q.fromArray(this.pos, (i + k) * 3));
      const f = v[1].clone().sub(v[0]).cross(v[2].clone().sub(v[0]));
      for (let k = 0; k < 3; k++) { const id = key(i + k); const s = sum.get(id); if (s) s.add(f); else sum.set(id, f.clone()); }
    }
    const nor = new Float32Array(n * 3);
    const uv = new Float32Array(n * 2);
    const face = ((facing % (2 * PI)) + 2 * PI) % (2 * PI);
    for (let i = 0; i < n; i++) {
      (sum.get(key(i)) as Vector3).clone().normalize().toArray(nor, i * 3);
      uv[i * 2] = beat + face / 7;
      uv[i * 2 + 1] = max(0, top - this.pos[i * 3 + 1]);
    }
    g.setAttribute('position', new BufferAttribute(new Float32Array(this.pos), 3));
    g.setAttribute('normal', new BufferAttribute(nor, 3));
    g.setAttribute('uv', new BufferAttribute(uv, 2));
    g.setAttribute('color', new BufferAttribute(new Float32Array(this.col), 3));
    return g;
  }
}

const mix = (table: number[][], v: number): number[] => {
  let k = 1;
  while (k < table.length - 1 && table[k][0] < v) k++;
  const [a, b] = [table[k - 1], table[k]];
  const f = min(1, max(0, (v - a[0]) / (b[0] - a[0])));
  return a.map((x, i) => x + (b[i] - x) * f);
};

function dyes(r: () => number, base: string): Dye {
  const c = new Color(base).multiplyScalar(0.8 + r() * 0.3);
  const kind = r();
  const other = kind < 0.25 ? new Color(DYES[floor(r() * DYES.length)] as string) : c.clone().multiplyScalar(0.72);
  if (kind < 0.2) return (_, v) => (floor(v * 11) % 2 ? c : other);       // hoops
  if (kind < 0.3) return (u) => (floor(u * 16) % 2 ? c : other);           // stripes
  return (_, v) => (v > 0.93 ? other : c);                                 // plain, with a hem
}

/** A T-shirt, long shirt or dress on a wire hanger: a body with a front and a back, sleeves that hang, folds that open towards the hem. */
function upper(c: Cloth, r: () => number, kind: 'tee' | 'long' | 'dress'): void {
  const dye = dyes(r, DYES[floor(r() * DYES.length)] as string);
  const size = 0.86 + r() * 0.24;
  const long = (kind === 'dress' ? 0.98 : 0.66) * size;
  const hem = kind === 'dress' ? 0.3 : 0.225;
  const ph = r() * 6;
  const n = 4 + floor(r() * 3);
  // v, half width, how far down, half depth
  const body = [[0, 0.07, 0.015, 0.035], [0.1, 0.135, 0.04, 0.04], [0.2, 0.2, 0.075, 0.045], [0.34, 0.2, 0.2, 0.06], [0.62, kind === 'dress' ? 0.185 : 0.205, 0.45, 0.06], [1, hem, 1, 0.075]];
  c.grid(18, 9, (u, v) => {
    const [, w, y, d] = mix(body, v) as [number, number, number, number];
    const a = u * 2 * PI;
    const open = max(0, v - 0.28) / 0.72;
    const fold = sin(a * n + ph + v * 1.3) * 0.026 * open + sin(a * 3 - ph + v * 7) * 0.007;
    const drop = v <= 0.34 ? y * size : 0.2 * size + (long - 0.2 * size) * ((v - 0.34) / 0.66);
    return [cos(a) * (w * size + fold * 0.5), -drop - (v < 0.05 ? 0.03 * max(0, sin(a)) : 0) - 0.012 * open * sin(a * 2 + ph), sin(a) * d + fold * (sin(a) >= 0 ? 1 : -0.8)];
  }, dye);
  if (kind === 'dress' && r() < 0.5) return;
  const arm = (kind === 'long' ? 0.52 : 0.2) * size;
  for (const s of [-1, 1]) {
    const out = 0.32 + r() * 0.2;
    c.grid(10, kind === 'long' ? 6 : 3, (u, v) => {
      const a = u * 2 * PI;
      const w = 0.075 - 0.02 * v + 0.006 * sin(a * 3 + v * 9 + ph);
      const x = 0.17 * size + arm * v * (kind === 'long' ? out * (1 - 0.45 * v) : out + 0.25) + cos(a) * w * 0.55;
      return [s * x, -0.115 * size - arm * v * 0.93 + cos(a) * w * 0.8 * (1 - v * 0.4), sin(a) * (0.04 + 0.008 * v) + 0.01 * sin(v * 8 + ph)];
    }, dye);
  }
}

/** Trousers or shorts, pegged at the waist: two legs that hang by themselves. */
function lower(c: Cloth, r: () => number, short: boolean): void {
  const base = DENIM[floor(r() * DENIM.length)] as string;
  const dye = short ? dyes(r, base) : dyes(() => 0.9, base);
  const long = short ? 0.46 : 0.98;
  const ph = r() * 6;
  c.grid(16, 3, (u, v) => {
    const a = u * 2 * PI;
    return [cos(a) * (0.2 + 0.02 * v), -0.26 * v - 0.018 * (1 - v) * abs(sin(a)), sin(a) * (0.022 + 0.045 * v) + 0.006 * sin(a * 5 + ph)];
  }, dye);
  for (const s of [-1, 1]) {
    c.grid(10, short ? 3 : 7, (u, v) => {
      const a = u * 2 * PI;
      const w = (short ? 0.108 : 0.105 - 0.022 * v) + 0.009 * sin(a * 3 + v * 11 + ph + s);
      return [s * (0.108 + 0.012 * v) + cos(a) * w, -0.24 - (long - 0.24) * v, sin(a) * (0.05 + 0.012 * sin(v * 6 + ph)) + 0.018 * s * v * sin(ph)];
    }, dye);
  }
}

/** A towel or a sheet laid over the line, one side longer, gathered between the pegs. */
function sheet(c: Cloth, r: () => number, wide: number, long: number): void {
  const dye = dyes(r, DYES[floor(r() * DYES.length)] as string);
  const back = long * (0.55 + r() * 0.35);
  const ph = r() * 6;
  const n = max(2, Math.round(wide * 5));
  const total = long + back;
  c.grid(max(8, Math.round(wide * 14)), 12, (u, v) => {
    const s = v * total - long;                                            // below the line in front, behind it past zero
    const down = abs(s);
    const deep = min(1, down / 0.35);
    const fold = sin(u * n * 2 * PI + ph) * 0.034 * deep + sin(u * n * 4 * PI + ph * 2 + down * 5) * 0.009 * deep;
    return [(u - 0.5) * wide * (1 - 0.05 * deep), -down - 0.014 * sin(u * PI * 3) ** 2 * (1 - deep), (s < 0 ? 1 : -1) * (0.008 + 0.03 * deep) + fold];
  }, dye);
}

/**
 * Washing on a line from `a` to `b`: shirts on hangers, trousers and towels on pegs, all with a body, all moving in the wind.
 * Adds the line, not what holds it.
 */
export function hangWashing(batch: Batcher, a: Vector3, b: Vector3, sag: number, r: () => number): void {
  const long = a.distanceTo(b);
  const at = (f: number): Vector3 => new Vector3().lerpVectors(a, b, f).add(new Vector3(0, -sag * 4 * f * (1 - f), 0));
  batch.add('rubber#nocast', new TubeGeometry(new CatmullRomCurve3([0, 0.2, 0.4, 0.6, 0.8, 1].map(at)), 18, 0.006, 4), '#24302c');
  const line = Math.atan2(-(b.z - a.z), b.x - a.x);
  let s = 0.4 + r() * 0.3;
  let beat = floor(r() * 40);
  while (s < long - 0.4) {
    const c = new Cloth();
    const pick = r();
    let half: number;
    let yaw = line;
    const pegs: number[] = [];
    if (pick < 0.5) {
      // A hanger's hook lies over the line, so the shirt stands across it.
      half = 0.13;
      yaw = line + PI / 2 + (r() - 0.5) * 0.9;
      upper(c, r, pick < 0.3 ? 'tee' : pick < 0.4 ? 'long' : 'dress');
    } else if (pick < 0.74) {
      half = 0.24;
      lower(c, r, pick > 0.65);
      pegs.push(-0.17, 0.17);
    } else {
      const wide = pick < 0.9 ? 0.45 + r() * 0.25 : 1.05 + r() * 0.4;
      half = wide / 2 + 0.02;
      sheet(c, r, wide, wide > 1 ? 0.95 : 0.6 + r() * 0.2);
      pegs.push(-wide / 2 + 0.05, 0, wide / 2 - 0.05);
    }
    if (s + half * 2 > long - 0.3) break;
    const p = at((s + half) / long);
    const hung = pegs.length === 0;
    if (hung) p.y -= 0.075;
    const m = new Matrix4().makeRotationY(yaw).setPosition(p);
    batch.addMapped('laundry', c.geometry(beat, yaw, hung ? 0.075 : 0).applyMatrix4(m), null);
    if (hung) {
      const wire = (pts: Point[]): void => batch.add('steel#nocast', new TubeGeometry(new CatmullRomCurve3(pts.map((q) => new Vector3(...q))), 10, 0.0028, 3), '#8b9196', m);
      wire([[0.016, 0.068, 0], [0, 0.082, 0], [-0.016, 0.066, 0], [0, 0.045, 0], [0, 0.005, 0]]);
      for (const e of [-1, 1]) batch.add('steel#nocast', new CylinderGeometry(0.0032, 0.0032, 0.21, 4), '#8b9196', new Matrix4().makeRotationZ(e * 1.25).setPosition(e * 0.1, -0.028, 0).premultiply(m));
    }
    const up = Math.atan2(at((s + half) / long + 0.01).y - at((s + half) / long - 0.01).y, long * 0.02);
    for (const x of pegs) batch.add('vinyl#nocast', new BoxGeometry(0.012, 0.07, 0.022), PEGS[floor(r() * PEGS.length)] as string, new Matrix4().makeTranslation(x, x * up - 0.012, 0).premultiply(m));
    s += half * 2 + 0.05 + r() * (r() < 0.2 ? 0.7 : 0.14);
    beat = (beat + 1 + floor(r() * 5)) % 48;
  }
}
