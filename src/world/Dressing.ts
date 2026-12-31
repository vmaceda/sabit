import { BufferAttribute, BufferGeometry, CatmullRomCurve3, CylinderGeometry, type Group, type Material, Matrix4, PlaneGeometry, SphereGeometry, TubeGeometry, Vector3 } from 'three';
import { Layer, type Physics } from '../core/Physics';
import { mulberry32 } from '../core/math';
import type { Stain } from '../fx/Grime';
import { Batcher } from './Batcher';
import type { NavGrid } from './NavGrid';

/** How much of everything a place gets, 0 to about 1. */
interface Recipe { damp: number; dirt: number; weeds: number; leaves: number; litter: number; pots: number; bags: number; blossom: number; cables: number; washing: number; pails: number }

const RECIPES: Record<string, Recipe> = {
  manila: { damp: 0.85, dirt: 0.8, weeds: 0.35, leaves: 0.25, litter: 0.8, pots: 0.2, bags: 0.4, blossom: 0.05, cables: 0.7, washing: 0.3, pails: 0.25 },
  intramuros: { damp: 0.8, dirt: 0.7, weeds: 0.9, leaves: 0.9, litter: 0.15, pots: 0.6, bags: 0.06, blossom: 0.3, cables: 0.3, washing: 0.4, pails: 0.12 },
  vigan: { damp: 0.8, dirt: 1, weeds: 0.8, leaves: 0.8, litter: 0.1, pots: 0.75, bags: 0.04, blossom: 0.4, cables: 0.7, washing: 0.3, pails: 0.15 },
  binondo: { damp: 0.8, dirt: 0.7, weeds: 0.25, leaves: 0.1, litter: 0.7, pots: 0.2, bags: 0.4, blossom: 0, cables: 0.35, washing: 0.4, pails: 0.35 },
  divisoria: { damp: 0.9, dirt: 0.8, weeds: 0.12, leaves: 0.1, litter: 1, pots: 0.05, bags: 0.55, blossom: 0, cables: 0.6, washing: 0.3, pails: 0.6 },
  abo: { damp: 0.25, dirt: 1, weeds: 0, leaves: 0, litter: 0.45, pots: 0, bags: 0.2, blossom: 0, cables: 0.35, washing: 0.05, pails: 0.35 },
  laot: { damp: 0.3, dirt: 0.12, weeds: 0, leaves: 0, litter: 0.04, pots: 0.12, bags: 0.03, blossom: 0, cables: 0, washing: 0.3, pails: 0.35 },
  palawan: { damp: 0.35, dirt: 0.06, weeds: 0.25, leaves: 0.35, litter: 0, pots: 0, bags: 0, blossom: 0.05, cables: 0, washing: 0.1, pails: 0.08 },
  megamall: { damp: 0, dirt: 0, weeds: 0, leaves: 0, litter: 0.05, pots: 0.15, bags: 0, blossom: 0, cables: 0, washing: 0, pails: 0 },
  ali_mall: { damp: 0.25, dirt: 0.2, weeds: 0, leaves: 0, litter: 0.3, pots: 0.15, bags: 0.08, blossom: 0, cables: 0, washing: 0, pails: 0.12 },
  glorietta: { damp: 0, dirt: 0, weeds: 0, leaves: 0, litter: 0.05, pots: 0.15, bags: 0, blossom: 0, cables: 0, washing: 0, pails: 0 },
  treetops: { damp: 0.5, dirt: 0.1, weeds: 0.12, leaves: 0.7, litter: 0, pots: 0, bags: 0, blossom: 0.08, cables: 0, washing: 0.03, pails: 0.08 },
  mall_of_asia: { damp: 0, dirt: 0, weeds: 0, leaves: 0.1, litter: 0.1, pots: 0.15, bags: 0, blossom: 0, cables: 0, washing: 0, pails: 0 },
  terraces: { damp: 0.6, dirt: 0.35, weeds: 0.8, leaves: 0.3, litter: 0, pots: 0, bags: 0, blossom: 0.05, cables: 0, washing: 0, pails: 0.05 },
};

const LEAF = ['#7a5a26', '#8f7430', '#5d5a24', '#6b4320', '#a08438'];
const PAPER = ['#b9b1a0', '#8d8472', '#c7c0ae', '#7d3a2c', '#3f5c74', '#a48d5e'];
const GREEN = ['#2c5a2a', '#3f7434', '#567f3a', '#254a27'];
const CLOTHES = ['#c9c2b2', '#2c4a6c', '#8a4236', '#a8904a', '#48685a', '#5b3d5c', '#d3cdbf'];
const PAILS = ['#1f5fa8', '#b8342a', '#2b7a4b', '#cfc9b8', '#c98a1f'];

/** Long drooping leaves out of a pot whose rim is at `y`. */
export function potPlant(b: Batcher, r: () => number, x: number, y: number, z: number, size = 1): void {
  for (let k = 0; k < 13; k++) {
    const g = new PlaneGeometry(0.1 + r() * 0.06, 1, 2, 4);
    const p = g.getAttribute('position') as BufferAttribute;
    const long = (0.55 + r() * 0.35) * size;
    for (let i = 0; i < p.count; i++) {
      const f = p.getY(i) + 0.5;
      p.setXYZ(i, p.getX(i) * Math.sin(Math.min(1, f * 1.1 + 0.12) * Math.PI) * 1.1 * size, long * f * (1 - 0.35 * f), f * f * 0.42 * size + Math.abs(p.getX(i)) * 0.5);
    }
    g.computeVertexNormals();
    b.add('cloth#detail', g, GREEN[k % 4] as string, new Matrix4().makeRotationY(k * 2.4 + r()).setPosition(x, y, z));
  }
}

/** Many loose quads as one geometry: position, facing and size of each come from `put`. */
class Confetti {
  private readonly colors = new Map<string, number[]>();

  /** A quad round `c` with half axes `u` and `v`. */
  quad(color: string, c: Vector3, u: Vector3, v: Vector3): void {
    const a = this.colors.get(color) ?? [];
    this.colors.set(color, a);
    for (const [p, q] of [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]] as const) a.push(c.x + u.x * p + v.x * q, c.y + u.y * p + v.y * q, c.z + u.z * p + v.z * q);
  }

  tri(color: string, ...p: Vector3[]): void {
    const a = this.colors.get(color) ?? [];
    this.colors.set(color, a);
    for (const q of p) a.push(q.x, q.y, q.z);
  }

  flush(b: Batcher, key: string): void {
    for (const [color, list] of this.colors) {
      const g = new BufferGeometry();
      g.setAttribute('position', new BufferAttribute(new Float32Array(list), 3));
      g.computeVertexNormals();
      g.setAttribute('uv', new BufferAttribute(new Float32Array((list.length / 3) * 2), 2));
      b.add(key, g, color);
    }
    this.colors.clear();
  }
}

/**
 * The small stuff that makes a street look lived in. It asks the finished stage where its walls and floors are, so every place gets it whatever it
 * is built from. Nothing here can be walked into or hides anybody. Call with the collision world up to date.
 */
export function dress(place: string, physics: Physics, nav: NavGrid, materials: Record<string, Material>, seed: number, clean: (p: Vector3) => boolean = () => false): { group: Group; stains: Stain[] } {
  const recipe = RECIPES[place] ?? (RECIPES.manila as Recipe);
  const r = mulberry32(seed * 31 + 77);
  const b = new Batcher();
  const loose = new Confetti();
  const stains: Stain[] = [];
  const open = nav.open();
  for (let i = open.length - 1; i > 0; i--) {
    const j = Math.floor(r() * (i + 1));
    [open[i], open[j]] = [open[j] as Vector3, open[i] as Vector3];
  }
  const ways = [new Vector3(1, 0, 0), new Vector3(-1, 0, 0), new Vector3(0, 0, 1), new Vector3(0, 0, -1)];
  const wallAt = (x: number, y: number, z: number, way: Vector3, reach: number): { point: Vector3; normal: Vector3 } | null => {
    const hit = physics.raycast(new Vector3(x, y, z), way, reach, Layer.STATIC);
    return hit && hit.tag.type === 'static' && hit.distance > 0.02 && Math.abs(hit.normal.y) < 0.1 && hit.normal.dot(way) < -0.95 ? hit : null;
  };
  const floorAt = (x: number, z: number): number | null => {
    const hit = physics.raycast(new Vector3(x, 1.6, z), new Vector3(0, -1, 0), 2.2, Layer.STATIC);
    return hit && hit.tag.type === 'static' && hit.normal.y > 0.95 && hit.distance > 0.05 ? hit.point.y : null;
  };
  const taken = new Set<string>();
  const free = (kind: string, p: Vector3, step: number): boolean => {
    const key = `${kind}${Math.round(p.x / step)} ${Math.round(p.z / step)}`;
    if (taken.has(key)) return false;
    taken.add(key);
    return true;
  };
  const up = new Vector3(0, 1, 0);

  // The street itself.
  for (const p of open) {
    if (stains.length > 260) break;
    if (!free('dirt', p, 4) || r() > recipe.dirt) continue;
    const y = floorAt(p.x, p.z);
    if (y === null) continue;
    const k = r();
    const size = 3.5 + r() * 5;
    const cell = k < 0.72 ? 8 + Math.floor(r() * 4) : k < 0.82 ? 14 : k < 0.92 ? 15 : 13;
    stains.push({ at: new Vector3(p.x, y, p.z), normal: up, cell, size: cell >= 14 ? [2 + r() * 1.5, 2 + r() * 1.5, 0.12] : [size, size, 0.12], roll: r() * 6.28, strength: 0.6 + r() * 0.35 });
  }

  // Everything that gathers along the walls.
  let walls = 0;
  for (const p of open) {
    if (walls > 420) break;
    for (const way of ways) {
      const hit = wallAt(p.x, 1.1, p.z, way, 3.2);
      if (!hit || !free('wall', hit.point, 2.6)) continue;
      const out = hit.normal;
      const tidy = clean(hit.point);
      const along = new Vector3(-out.z, 0, out.x);
      const base = hit.point.clone().addScaledVector(out, 0.12);
      const y = floorAt(base.x, base.z);
      if (y === null || y > 0.9) continue;
      const flat = [-1.1, 1.1].every((s) => { const q = wallAt(p.x + along.x * s, 1.1, p.z + along.z * s, way, 3.6); return q && Math.abs(q.point.clone().sub(hit.point).dot(out)) < 0.12; });
      walls++;
      if (!tidy && r() < recipe.damp) {
        const h = 1.5 + r() * 1.6;
        stains.push({ at: new Vector3(hit.point.x, y + h / 2 - 0.02, hit.point.z), normal: out, cell: Math.floor(r() * 4), size: [3.4 + r() * 1.6, h, 0.8], roll: 0, strength: 0.65 + 0.35 * r() });
      }
      // Rain comes down from the ledges above: streaks higher up.
      const high = wallAt(p.x, 4.6, p.z, way, 3.4);
      if (high && !clean(high.point) && r() < recipe.damp * 0.8) stains.push({ at: new Vector3(high.point.x, 3.6 + r() * 2.4, high.point.z), normal: out, cell: 4 + Math.floor(r() * 4), size: [2.6 + r() * 2, 2.4 + r() * 1.8, 1], roll: 0, strength: 0.55 + 0.4 * r() });
      const spot = (s: number, d: number): Vector3 => new Vector3(hit.point.x, 0, hit.point.z).addScaledVector(along, s).addScaledVector(out, d).setY(y);
      const clear = (s: number, d: number): boolean => { const q = spot(s, d); const f = floorAt(q.x, q.z); return f !== null && Math.abs(f - y) < 0.05; };

      // Grass in the joint between wall and street.
      const tufts = Math.round(recipe.weeds * r() * 7);
      for (let k = 0; k < tufts; k++) {
        const c = spot((r() - 0.5) * 2.4, 0.02 + r() * 0.08);
        const tall = 0.08 + r() * 0.24;
        for (let i = 0; i < 9; i++) {
          const a = r() * 6.28;
          const lean = 0.25 + r() * 0.6;
          const foot = c.clone().add(new Vector3((r() - 0.5) * 0.08, 0, (r() - 0.5) * 0.08));
          const side = new Vector3(Math.sin(a), 0, -Math.cos(a)).multiplyScalar(0.006 + r() * 0.007);
          const tip = foot.clone().add(new Vector3(Math.cos(a) * lean * tall + out.x * 0.05, tall * (0.7 + r() * 0.5), Math.sin(a) * lean * tall + out.z * 0.05));
          loose.tri(['#5b6b2c', '#6d7434', '#47592a', '#847a3c'][i % 4] as string, foot.clone().sub(side), foot.clone().add(side), tip);
        }
      }
      // What the wind has swept together.
      const swept = Math.round((recipe.leaves * 16 + recipe.litter * 6) * r());
      for (let k = 0; k < swept; k++) scrap(spot((r() - 0.5) * 2.6, 0.05 + r() * r() * 0.9), r() < recipe.leaves / (recipe.leaves + recipe.litter * 0.4));

      if (!flat || !clear(0, 0.4) || !clear(-0.6, 0.4) || !clear(0.6, 0.4)) continue;
      if (tidy) continue;
      const pick = r();
      if (pick < recipe.pots * 0.45) {
        const n = 1 + Math.floor(r() * 3);
        for (let k = 0; k < n; k++) {
          const c = spot((k - (n - 1) / 2) * 0.62, 0.32 + r() * 0.06);
          const s = 0.75 + r() * 0.5;
          const h = 0.42 * s;
          const clay = ['#8a4a30', '#9c5a3a', '#6f655a', '#7b3f2a'][Math.floor(r() * 4)] as string;
          b.add('concrete#detail', new CylinderGeometry(0.23 * s, 0.155 * s, h, 16, 1), clay, new Matrix4().makeTranslation(c.x, c.y + h / 2, c.z));
          b.add('concrete#detail', new CylinderGeometry(0.255 * s, 0.245 * s, 0.06 * s, 16, 1), clay, new Matrix4().makeTranslation(c.x, c.y + h - 0.02, c.z));
          potPlant(b, r, c.x, c.y + h, c.z, s * (0.9 + r() * 0.5));
        }
      } else if (pick < recipe.pots * 0.45 + recipe.bags * 0.4) {
        const n = 2 + Math.floor(r() * 4);
        for (let k = 0; k < n; k++) bag(spot((r() - 0.5) * 1.3, 0.3 + r() * 0.35), 0.2 + r() * 0.12);
      } else if (pick < recipe.pots * 0.45 + recipe.bags * 0.4 + recipe.pails * 0.4) {
        const c = spot(0, 0.3);
        const color = PAILS[Math.floor(r() * PAILS.length)] as string;
        for (let k = 0; k < 3 + Math.floor(r() * 3); k++) b.add('vinyl#detail', new CylinderGeometry(0.19, 0.15, 0.3, 16, 1), color, new Matrix4().makeTranslation(c.x, c.y + 0.16 + k * 0.09, c.z));
        const d = spot(0.5, 0.32);
        b.add('vinyl#detail', new CylinderGeometry(0.3, 0.24, 0.2, 18, 1), PAILS[Math.floor(r() * PAILS.length)] as string, new Matrix4().makeRotationZ(0.05).setPosition(d.x, d.y + 0.11, d.z));
      }
      if (high && r() < recipe.blossom * 0.35) climber(high.point, out, along, y);
    }
  }

  // Leaves and paper out in the open.
  const strewn = Math.round((recipe.leaves + recipe.litter) * 420);
  for (let i = 0; i < strewn && open.length; i++) {
    const p = open[Math.floor(r() * open.length)] as Vector3;
    const x = p.x + (r() - 0.5) * 1.6;
    const z = p.z + (r() - 0.5) * 1.6;
    const y = floorAt(x, z);
    if (y !== null) scrap(new Vector3(x, y, z), r() < recipe.leaves / (recipe.leaves + recipe.litter));
  }

  // Wires from house to house, some with the washing on.
  let lines = 0;
  for (const p of open) {
    if (lines >= 34 * recipe.cables) break;
    const way = ways[r() < 0.5 ? 0 : 2] as Vector3;
    const y = 4.7 + r() * 1.7;
    const a = wallAt(p.x, y, p.z, way, 12);
    const c = a && wallAt(p.x, y, p.z, way.clone().negate(), 12);
    if (!a || !c) continue;
    const long = a.point.distanceTo(c.point);
    if (long < 4 || long > 15 || !free('wire', p, 9)) continue;
    lines++;
    const laundry = r() < recipe.washing;
    const n = laundry ? 1 : 2 + Math.floor(r() * 3);
    for (let k = 0; k < n; k++) {
      const off = new Vector3(way.z, 0, way.x).multiplyScalar(k * 0.09 + (r() - 0.5) * 0.05);
      const sag = 0.25 + r() * 0.5;
      const at = (f: number): Vector3 => new Vector3().lerpVectors(a.point, c.point, f).add(off).add(new Vector3(0, k * 0.07 - sag * 4 * f * (1 - f), 0));
      b.add('rubber#nocast', new TubeGeometry(new CatmullRomCurve3([0, 0.25, 0.5, 0.75, 1].map(at)), 14, laundry ? 0.007 : 0.012, 4), '#1b1a18');
      if (!laundry) continue;
      for (let s = 1.1; s < long - 1; s += 0.62 + r() * 0.5) garment(at(s / long), way);
    }
  }

  loose.flush(b, 'cloth#detail');
  return { group: b.build(materials), stains };

  function scrap(at: Vector3, leaf: boolean): void {
    const a = r() * 6.28;
    const s = leaf ? 0.03 + r() * 0.035 : 0.04 + r() * 0.09;
    const tilt = (r() - 0.5) * 0.5;
    const u = new Vector3(Math.cos(a), tilt * 0.5, Math.sin(a)).multiplyScalar(s);
    const v = new Vector3(-Math.sin(a), 0, Math.cos(a)).multiplyScalar(s * (leaf ? 0.5 : 0.7));
    const c = at.clone().setY(at.y + 0.012 + Math.abs(tilt) * s * 0.5);
    if (!leaf) { loose.quad(PAPER[Math.floor(r() * PAPER.length)] as string, c, u, v); return; }
    // Two halves folded along the rib.
    const [tip, tail] = [c.clone().add(u), c.clone().sub(u)];
    const color = LEAF[Math.floor(r() * LEAF.length)] as string;
    const rise = new Vector3(0, s * 0.35, 0);
    loose.tri(color, tail, tip, c.clone().add(v).add(rise));
    loose.tri(color, tip, tail, c.clone().sub(v).add(rise));
  }

  /** A tied rubbish bag: a slumped, creased ball with its neck sticking up. */
  function bag(at: Vector3, size: number): void {
    const g = new SphereGeometry(size, 14, 10);
    const p = g.getAttribute('position') as BufferAttribute;
    const phase = r() * 6;
    for (let i = 0; i < p.count; i++) {
      const [x, y, z] = [p.getX(i) / size, p.getY(i) / size, p.getZ(i) / size];
      const around = Math.atan2(z, x);
      const crease = 1 + 0.06 * Math.sin(around * 7 + phase + y * 3) * (0.4 + 0.6 * Math.max(0, y)) + 0.04 * Math.sin(around * 13 - y * 9);
      const neck = y > 0.86 ? 0.25 : 1;
      p.setXYZ(i, x * size * crease * neck * 1.1, (y > 0.86 ? 0.95 + (y - 0.86) * 2.2 : Math.max(y, -0.62) * 0.95) * size, z * size * crease * neck);
    }
    g.computeVertexNormals();
    b.add('vinyl#detail', g, ['#17181a', '#17181a', '#1d2b38', '#c4bfae'][Math.floor(r() * 4)] as string, new Matrix4().makeRotationY(r() * 6).setPosition(at.x, at.y + size * 0.58, at.z));
  }

  function garment(top: Vector3, way: Vector3): void {
    const color = CLOTHES[Math.floor(r() * CLOTHES.length)] as string;
    const shirt = r() < 0.65;
    const [w, h] = shirt ? [0.44, 0.6] : [0.5 + r() * 0.5, 0.65 + r() * 0.4];
    const g = new PlaneGeometry(w, h, 8, 5);
    const p = g.getAttribute('position') as BufferAttribute;
    const phase = r() * 6;
    for (let i = 0; i < p.count; i++) {
      const down = 0.5 - p.getY(i) / h;
      p.setZ(i, Math.sin(p.getX(i) * 17 + phase) * 0.028 * (0.3 + down) + down * down * 0.06);
      if (shirt && down < 0.3) p.setX(i, p.getX(i) * (1.42 - down * 0.7));
    }
    g.computeVertexNormals();
    b.add('cloth', g, color, new Matrix4().makeRotationY(Math.atan2(-way.z, way.x)).setPosition(top.x, top.y - h / 2, top.z));
  }

  /** Bougainvillea hanging down a wall. */
  function climber(top: Vector3, out: Vector3, along: Vector3, floor: number): void {
    const wide = 0.9 + r() * 1.1;
    const drop = 1.2 + r() * 1.5;
    const flower = r() < 0.75 ? ['#b3246f', '#c93a86', '#9c1f63'] : ['#d9d2c2', '#c9782a', '#d8953c'];
    for (let i = 0; i < 520; i++) {
      const s = (r() + r() - 1) * wide;
      const f = r();
      if (f > 1 - 0.55 * (Math.abs(s) / wide) - 0.25 * Math.sin(s * 7) ** 2) continue;
      const c = top.clone().addScaledVector(along, s).addScaledVector(out, 0.03 + r() * 0.3 * (1 - 0.5 * f));
      c.y = Math.max(floor + 0.4, 5 - f * drop + (r() - 0.5) * 0.3);
      const a = r() * 6.28;
      const u = along.clone().multiplyScalar(Math.cos(a)).add(new Vector3(0, Math.sin(a), 0)).addScaledVector(out, (r() - 0.5) * 1.2).normalize().multiplyScalar(0.05 + r() * 0.03);
      const v = new Vector3().crossVectors(u, out).normalize().addScaledVector(out, (r() - 0.5) * 1).normalize().multiplyScalar(0.035 + r() * 0.02);
      loose.quad(r() < 0.5 ? (flower[i % 3] as string) : (GREEN[i % 4] as string), c, u, v);
    }
  }
}
