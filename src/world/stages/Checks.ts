import { Matrix4, Quaternion, Vector3 } from 'three';
import { NavGrid } from '../NavGrid.ts';
import { CELL, CELLS, type Layout, type ModuleSpec, centre, mismatches, separateRoutes } from './Grid.ts';
import type { Kit, Point, Solid } from './Kit.ts';

const UP = new Vector3(0, 1, 0);

interface Block { solid: Solid; inverse: Matrix4; reach: number }

/** The solid parts of a stage, for sight lines without a physics engine. */
export class Blocks {
  private readonly list: Block[];

  constructor(solids: readonly Solid[]) {
    this.list = solids.map((s) => ({ solid: s, inverse: turned(s).invert(), reach: Math.hypot(s.hx, s.hy, s.hz) }));
  }

  /** True when nothing solid lies between the two points. */
  clear(a: Point, b: Point): boolean {
    const from = new Vector3();
    const to = new Vector3();
    const d = new Vector3(b.x - a.x, b.y - a.y, b.z - a.z);
    const length = d.length() || 1;
    d.divideScalar(length);
    for (const { solid: s, inverse, reach } of this.list) {
      const cx = s.x - a.x;
      const cy = s.y - a.y;
      const cz = s.z - a.z;
      const t = Math.max(0, Math.min(length, cx * d.x + cy * d.y + cz * d.z));
      if ((cx - d.x * t) ** 2 + (cy - d.y * t) ** 2 + (cz - d.z * t) ** 2 > reach * reach) continue;
      from.set(a.x, a.y, a.z).applyMatrix4(inverse);
      to.set(b.x, b.y, b.z).applyMatrix4(inverse).sub(from);
      let near = 0;
      let far = 1;
      for (const [p, v, h] of [[from.x, to.x, s.hx], [from.y, to.y, s.hy], [from.z, to.z, s.hz]] as const) {
        if (Math.abs(v) < 1e-9) { if (Math.abs(p) > h) far = -1; continue; }
        const t1 = (-h - p) / v;
        const t2 = (h - p) / v;
        near = Math.max(near, Math.min(t1, t2));
        far = Math.min(far, Math.max(t1, t2));
      }
      if (near < far) return false;
    }
    return true;
  }

  /** Distance from a point to the nearest solid surface; 0 inside one. */
  gap(p: Point): number {
    const v = new Vector3();
    let best = Infinity;
    for (const { solid: s, inverse } of this.list) {
      v.set(p.x, p.y, p.z).applyMatrix4(inverse);
      best = Math.min(best, Math.hypot(Math.max(0, Math.abs(v.x) - s.hx), Math.max(0, Math.abs(v.y) - s.hy), Math.max(0, Math.abs(v.z) - s.hz)));
    }
    return best;
  }
}

export function turn(s: { yaw: number; rx: number; rz: number }): Quaternion {
  return new Quaternion().setFromAxisAngle(UP, s.yaw)
    .multiply(new Quaternion().setFromAxisAngle(new Vector3(1, 0, 0), s.rx)).multiply(new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), s.rz));
}

const turned = (s: Solid): Matrix4 => new Matrix4().compose(new Vector3(s.x, s.y, s.z), turn(s), new Vector3(1, 1, 1));

/** Marks what a solid takes away from the street. The game's own district builder uses the same rule. */
export function blockNav(nav: NavGrid, s: Solid): void {
  if (s.y - s.hy >= 1.7 || s.y + s.hy <= 0.5) return;
  const m = new Matrix4().makeRotationFromQuaternion(turn(s)).elements;
  // Ramps and other tilted solids only block where they are low, so they are walked in slices.
  const slices = s.rx || s.rz ? 16 : 1;
  const along = s.rx ? 'z' : 'x';
  for (let i = 0; i < slices; i++) {
    const f = ((i + 0.5) / slices) * 2 - 1;
    const lx = slices > 1 && along === 'x' ? f * s.hx : 0;
    const lz = slices > 1 && along === 'z' ? f * s.hz : 0;
    const cx = s.x + (m[0] as number) * lx + (m[8] as number) * lz;
    const cy = s.y + (m[1] as number) * lx + (m[9] as number) * lz;
    const cz = s.z + (m[2] as number) * lx + (m[10] as number) * lz;
    if (slices > 1 && (cy - s.hy >= 1.7 || cy + s.hy <= 0.5)) continue;
    const wx = slices > 1 && along === 'x' ? s.hx / slices : s.hx;
    const wz = slices > 1 && along === 'z' ? s.hz / slices : s.hz;
    const ex = Math.abs((m[0] as number) * wx) + Math.abs((m[8] as number) * wz);
    const ez = Math.abs((m[2] as number) * wx) + Math.abs((m[10] as number) * wz);
    nav.block({ minX: cx - ex, maxX: cx + ex, minZ: cz - ez, maxZ: cz + ez });
  }
}

export interface Report {
  problems: string[];
  routes: number;
  /** Walking distance from each base to the middle of the landmark. */
  walk: [number, number];
  hooks: number;
  perches: number;
  covers: number;
  vehicles: number;
  longest: number;
}

const HOOK_REACH = 22;
/** Lower ones do not count towards the chain, except in a place of low houses. */
export const HOOK_HEIGHT = 6;
const eye = (p: Point): Point => ({ x: p.x, y: p.y + 1.4, z: p.z });

/** Runs every rule a stage has to pass. Also seals pockets of up to `pocket` cells in `nav` and drops perches that overlook a base. */
export function check(layout: Layout, modules: readonly ModuleSpec[], kit: Kit, nav: NavGrid, propSolids: readonly Solid[], hookHeight = HOOK_HEIGHT, pocket = 8): Report {
  const problems = mismatches(layout.cells, modules);
  const blocks = new Blocks(kit.solids);
  for (const s of [...kit.solids, ...propSolids]) blockNav(nav, s);
  for (const h of kit.holes) nav.block({ minX: h.x - h.hx, maxX: h.x + h.hx, minZ: h.z - h.hz, maxZ: h.z + h.hz });

  // Reachability.
  const middle = new Vector3(centre(layout.gate), 0, 0);
  const homes = kit.spawns.map((list) => new Vector3(list.reduce((a, p) => a + p.x, 0) / list.length, 0, list.reduce((a, p) => a + p.z, 0) / list.length)) as [Vector3, Vector3];
  const length = (from: Vector3, to: Vector3): number => {
    const path = nav.path(from, to);
    return path.length ? path.reduce((a, p, i) => a + (i ? p.distanceTo(path[i - 1] as Vector3) : 0), 0) : Infinity;
  };
  const walk: [number, number] = [length(homes[0], middle), length(homes[1], middle)];
  if (!Number.isFinite(walk[0] + walk[1])) problems.push('a base is cut off from the landmark');
  else if (Math.abs(walk[0] - walk[1]) / Math.max(...walk) >= 0.1) problems.push(`unequal walk to the middle, ${walk.map((w) => Math.round(w)).join(' and ')} m`);
  const lost = nav.seal(homes[0], pocket);
  if (lost) problems.push(`${lost} walkable cells cannot be reached`);
  for (const cell of layout.cells) {
    cell.sides.forEach((s, i) => {
      // The two halves of the landmark join along its forecourts, not in the middle.
      if (s === 'wall' || (cell.r === 2 && (cell.c === layout.gate ? i === (layout.postern > layout.gate ? 1 : 3) : cell.c === layout.postern && i === (layout.gate > layout.postern ? 1 : 3)))) return;
      const x = centre(cell.c) + (i === 1 ? 1 : i === 3 ? -1 : 0) * (CELL / 2 - 1);
      const z = centre(cell.r) + (i === 0 ? -1 : i === 2 ? 1 : 0) * (CELL / 2 - 1);
      const open = [-1, 1].some((o) => (i % 2 ? nav.walkable(x, z + o) : nav.walkable(x + o, z)));
      if (!open) problems.push(`${s} blocked at ${cell.c},${cell.r} side ${i}`);
    });
  }
  const routes = separateRoutes(layout);
  if (routes < 3) problems.push(`only ${routes} separate routes`);

  // Sight.
  if (kit.spawns[0].some((a) => kit.spawns[1].some((b) => blocks.clear(eye(a), eye(b))))) problems.push('the bases can see each other');
  kit.perches = kit.perches.filter((p) => ![...kit.spawns[0], ...kit.spawns[1]].some((s) => blocks.clear(eye(p), eye(s))));
  if (kit.perches.length < 6) problems.push(`only ${kit.perches.length} perches`);

  // Cover along every straight run of road.
  let longest = 0;
  const run = (line: number, vertical: boolean): void => {
    let start: number | null = null;
    const close = (end: number): void => {
      if (start === null) return;
      for (const s of [-1, 1]) {
        const marks = kit.covers.filter((p) => {
          const lateral = (vertical ? p.x : p.z) - line;
          return Math.sign(lateral || s) === s && Math.abs(lateral) <= 9;
        }).map((p) => (vertical ? p.z : p.x)).filter((v) => v > (start as number) && v < end).sort((a, b) => a - b);
        const stops = [start, ...marks, end];
        stops.forEach((v, i) => { if (i) longest = Math.max(longest, v - (stops[i - 1] as number)); });
      }
      start = null;
    };
    for (let i = 0; i < CELLS; i++) {
      const cell = layout.cells.find((k) => centre(vertical ? k.c : k.r) === line && (vertical ? k.r : k.c) === i);
      const [near, far] = vertical ? [0, 2] : [3, 1];
      const c = centre(i);
      if (cell?.sides[near] === 'road') start ??= c - CELL / 2; else close(c);
      if (cell?.sides[far] === 'road') start ??= c; else close(c);
    }
    close(CELL * CELLS / 2);
  };
  for (let i = 0; i < CELLS; i++) { run(centre(i), true); run(centre(i), false); }
  if (longest > 45) problems.push(`${Math.round(longest)} m of road without cover`);

  // Hooks: a chain across the stage that never needs the ground.
  const hooks = kit.hooks.filter((h) => h.y >= hookHeight && blocks.gap(h) < 0.6);
  const group = hooks.map((_, i) => i);
  const root = (i: number): number => { while (group[i] !== i) i = group[i] as number; return i; };
  hooks.forEach((a, i) => hooks.forEach((b, j) => { if (j > i && Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z) <= HOOK_REACH) group[root(i)] = root(j); }));
  const chains = new Map<number, Point[]>();
  hooks.forEach((h, i) => chains.set(root(i), [...(chains.get(root(i)) ?? []), h]));
  const chain = [...chains.values()].sort((a, b) => b.length - a.length)[0] ?? [];
  if (chain.length < 24) problems.push(`only ${chain.length} hook points in one chain`);
  if (!homes.every((home) => chain.some((h) => Math.hypot(h.x - home.x, h.z - home.z) <= HOOK_REACH))) problems.push('the hook chain does not reach both bases');

  if (kit.covers.length < 30) problems.push(`only ${kit.covers.length} pieces of cover`);
  if (kit.vehicles.length < 4) problems.push(`only ${kit.vehicles.length} vehicles`);
  return { problems, routes, walk, hooks: chain.length, perches: kit.perches.length, covers: kit.covers.length, vehicles: kit.vehicles.length, longest };
}
