import { BufferAttribute, BufferGeometry, type Group, InstancedMesh, type Material, Mesh, Vector3 } from 'three';
import { along, type Wire } from './Cables';

/** What hangs on a string, by the material it is made of: how far beside the line it may reach, and from how high to how deep. */
const PARTS: Record<string, { side: number; up: number; down: number }> = {
  laundry: { side: 0.5, up: 0.12, down: 1.7 },
  glow: { side: 0.24, up: 0, down: 0.75 },
  rubber: { side: 0.035, up: 0.12, down: 0.3 },
  steel: { side: 0.16, up: 0.12, down: 0.3 },
  vinyl: { side: 0.05, up: 0.1, down: 0.25 },
};
/** Along the line, one lantern is no longer than this. */
const ONE = 0.5;

export interface Cut { index: BufferAttribute; t: number; was: [number, number, number] }

/** One piece of what hangs on a torn string: every corner knows its place on the string and how far off it lies. */
export interface Skin { mesh: Mesh; at: Float32Array; off: Float32Array; wide: Uint8Array }

const flat = new Vector3();

/** The corners of a mesh that hang on a string, three to a triangle, with their place along it. */
export function onString(w: Wire, kind: string, pos: ArrayLike<number>, index: ArrayLike<number> | null, count: number): { t: number; f: number }[] {
  const reach = PARTS[kind];
  if (!reach) return [];
  const [dx, dz] = [w.b.x - w.a.x, w.b.z - w.a.z];
  const long = dx * dx + dz * dz;
  const size = Math.sqrt(long);
  const line = new Vector3();
  const out: { t: number; f: number }[] = [];
  const [x0, x1] = [Math.min(w.a.x, w.b.x) - 0.5, Math.max(w.a.x, w.b.x) + 0.5];
  const [z0, z1] = [Math.min(w.a.z, w.b.z) - 0.5, Math.max(w.a.z, w.b.z) + 0.5];
  for (let t = 0; t < count; t += 3) {
    let sum = 0;
    let k = 0;
    const first = index ? index[t] as number : t;
    if (index && first === index[t + 1]) continue;                          // taken out before
    for (; k < 3; k++) {
      const i = (index ? index[t + k] as number : t + k) * 3;
      const [x, y, z] = [pos[i] as number, pos[i + 1] as number, pos[i + 2] as number];
      if (x < x0 || x > x1 || z < z0 || z > z1) break;
      const f = ((x - w.a.x) * dx + (z - w.a.z) * dz) / long;
      if (f < -0.05 / size || f > 1 + 0.05 / size) break;
      if (Math.abs((x - w.a.x) * dz - (z - w.a.z) * dx) / size > reach.side) break;
      const d = y - along(w, f, line).y;
      if (d > reach.up || d < -reach.down) break;
      sum += f;
    }
    if (k === 3) out.push({ t, f: sum / 3 });
  }
  return out;
}

/** Takes the flags, lanterns or washing of a string out of the map, as pieces that can follow it down. `split` is where it tore. */
export function strip(map: Group, w: Wire, split: number): { skins: [Skin[], Skin[]]; cuts: Cut[] } {
  const skins: [Skin[], Skin[]] = [[], []];
  const cuts: Cut[] = [];
  const long = Math.hypot(w.b.x - w.a.x, w.b.z - w.a.z);
  const found: { mesh: Mesh; kind: string; list: { t: number; f: number }[] }[] = [];
  map.traverse((o) => {
    if (!(o instanceof Mesh) || o instanceof InstancedMesh || Array.isArray(o.material)) return;
    const { name: kind, matrixWorld: { elements: at } } = o;
    const g = o.geometry as BufferGeometry;
    if (!(kind in PARTS) || at[12] || at[13] || at[14]) return;
    const p = g.getAttribute('position') as BufferAttribute;
    const list = onString(w, kind, p.array, g.index?.array ?? null, g.index?.count ?? p.count);
    if (list.length) found.push({ mesh: o, kind, list });
  });
  for (const { mesh, kind, list } of found) {
    const g = mesh.geometry as BufferGeometry;
    if (!g.index) g.setIndex(new BufferAttribute(Uint32Array.from({ length: g.getAttribute('position').count }, (_, k) => k), 1));
    const index = g.index as BufferAttribute;
    const pos = g.getAttribute('position') as BufferAttribute;
    const uv = g.getAttribute('uv') as BufferAttribute | undefined;
    // A flag, a shirt or a lantern keeps its shape: all of it goes with one point of the string.
    const whole = kind === 'laundry' || kind === 'glow';
    const groups: { key: number; from: number; to: number; list: number[] }[] = [];
    for (const { t, f } of list) {
      const key = kind === 'laundry' && uv ? uv.getX(index.array[t] as number) : 0;
      const last = groups[groups.length - 1];
      const same = last && whole && Math.abs(last.key - key) < 1e-5 && (kind === 'laundry' || Math.max(last.to, f) - Math.min(last.from, f) < ONE / long);
      if (last && same) { last.list.push(t); last.from = Math.min(last.from, f); last.to = Math.max(last.to, f); } else groups.push({ key, from: f, to: f, list: [t] });
    }
    for (const side of [0, 1] as const) {
      const mine = groups.filter((q) => ((q.from + q.to) / 2 < split) === (side === 0));
      const ids: number[] = [];
      const at: number[] = [];
      const off: number[] = [];
      const wide: number[] = [];
      const line = new Vector3();
      for (const q of mine) for (const t of q.list) for (let k = 0; k < 3; k++) {
        const i = index.array[t + k] as number;
        flat.set(pos.getX(i), pos.getY(i), pos.getZ(i));
        const f = whole ? (q.from + q.to) / 2 : ((flat.x - w.a.x) * (w.b.x - w.a.x) + (flat.z - w.a.z) * (w.b.z - w.a.z)) / (long * long);
        along(w, f, line);
        ids.push(i);
        at.push(f);
        off.push(flat.x - line.x, flat.y - line.y, flat.z - line.z);
        wide.push(whole && (q.to - q.from) * long > 0.45 ? 1 : 0);
      }
      if (!ids.length) continue;
      const piece = new BufferGeometry();
      for (const [name, a] of Object.entries(g.attributes) as [string, BufferAttribute][]) {
        const array = new (a.array.constructor as Float32ArrayConstructor)(ids.length * a.itemSize);
        ids.forEach((i, n) => { for (let c = 0; c < a.itemSize; c++) array[n * a.itemSize + c] = a.array[i * a.itemSize + c] as number; });
        piece.setAttribute(name, new BufferAttribute(array, a.itemSize, a.normalized));
      }
      const m = new Mesh(piece, mesh.material as Material);
      m.castShadow = mesh.castShadow;
      m.receiveShadow = mesh.receiveShadow;
      m.customDepthMaterial = mesh.customDepthMaterial;
      m.frustumCulled = false;
      skins[side].push({ mesh: m, at: new Float32Array(at), off: new Float32Array(off), wide: new Uint8Array(wide) });
    }
    for (const { t } of list) {
      const was: Cut['was'] = [index.array[t] as number, index.array[t + 1] as number, index.array[t + 2] as number];
      cuts.push({ index, t, was });
      index.array.set([was[0], was[0], was[0]], t);
    }
    index.needsUpdate = true;
  }
  return { skins, cuts };
}

/** Puts a piece where its end of the string is now. */
export function follow(s: Skin, w: Wire, side: 0 | 1, cut: number, points: readonly Vector3[], floor: number): void {
  const p = s.mesh.geometry.getAttribute('position') as BufferAttribute;
  const array = p.array as Float32Array;
  const n = points.length - 1;
  const size = Math.hypot(w.b.x - w.a.x, w.b.z - w.a.z);
  const [lx, lz] = [(w.b.x - w.a.x) / size, (w.b.z - w.a.z) / size];
  for (let i = 0; i < s.at.length; i++) {
    const k = Math.min(n, Math.max(0, (((s.at[i] as number) - side) / (cut - side)) * n));
    const j = Math.min(n - 1, Math.floor(k));
    const [a, b] = [points[j] as Vector3, points[j + 1] as Vector3];
    const u = k - j;
    let [x, z] = [s.off[i * 3] as number, s.off[i * 3 + 2] as number];
    if (s.wide[i]) {
      // A sheet bunches up when its line hangs down.
      const steep = Math.abs(b.y - a.y) / (a.distanceTo(b) || 1);
      const l = (x * lx + z * lz) * 0.7 * steep;
      x -= l * lx;
      z -= l * lz;
    }
    array[i * 3] = a.x + (b.x - a.x) * u + x;
    array[i * 3 + 1] = Math.max(floor + 0.015 + (i % 7) * 0.004, a.y + (b.y - a.y) * u + (s.off[i * 3 + 1] as number));
    array[i * 3 + 2] = a.z + (b.z - a.z) * u + z;
  }
  p.needsUpdate = true;
}
