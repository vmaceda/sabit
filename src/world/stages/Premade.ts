import { type Stuff, propStuff } from '../../weapons/Cover.ts';
import type { SurfaceKind } from '../../core/EventBus';
import type { Look } from '../Look.ts';
import { type Layout, type ModuleSpec, type Sides, type Socket, centre } from './Grid.ts';
import type { Kit, PlacedVehicle } from './Kit.ts';
import type { Location } from './index.ts';

type Triple = [number, number, number];
/** Surface, whether it is round (2: a pointed roof), middle, half sizes, then yaw, rx and rz. */
type SolidRow = [string, number, number, number, number, number, number, number, number, number, number];

interface ModuleData {
  role: string;
  sides: string[];
  weight: number;
  solids: SolidRow[];
  hooks: Triple[];
  perches: Triple[];
  covers: Triple[];
  spawns: Triple[];
  /** Place, colour, candela and reach. */
  lights: [number, number, number, Triple, number, number][];
  props: [string, number, number, number, number][];
  vehicles: [string, number, number, number, number][];
  /** Tanks of water: two corners, the way the pane looks (x and z), and 1 for one that stands free. */
  tanks?: number[][];
  /** A zoo's pens, nozzles and falls, as `Kit` reads them. */
  pens?: (number | string)[][];
  jets?: number[][];
  falls?: number[][];
}

/** What `blender-kit/blender/pack_stage.mjs` writes for a location built in Blender. */
export interface StageData {
  modules: Record<string, ModuleData>;
  /** Solids of the closing pieces. */
  pieces: Record<string, SolidRow[]>;
  props: Record<string, { does: 'solid' | 'breaks' | 'explodes' | 'plant' | 'light' | 'hangs' | 'scenery'; size: Triple; solids: SolidRow[] }>;
  vehicles: string[];
}

/** What can close an opening that is wider than the neighbour's. */
const CLOSES: Record<string, string> = { 'path wall': 'stopper_path', 'road wall': 'stopper_road', 'road path': 'narrow_road' };

/** Quarter turns clockwise that make a block fit, and what has to be closed on which side. Null when it cannot. */
export function turned(have: readonly string[], need: Sides): { quarters: number; close: [number, string][] } | null {
  let best: { quarters: number; close: [number, string][] } | null = null;
  for (let q = 0; q < 4; q++) {
    const close: [number, string][] = [];
    const fits = need.every((n, k) => {
      const h = have[(k - q + 4) % 4] as string;
      if (h === n) return true;
      const piece = CLOSES[`${h} ${n}`];
      if (piece) close.push([k, piece]);
      return !!piece;
    });
    if (fits && (!best || close.length < best.close.length)) best = { quarters: q, close };
  }
  return best;
}

export interface Hole { x: number; z: number; w: number; d: number }

export interface PremadeOptions {
  id: string;
  name: string;
  data: StageData;
  looks: Look[];
  proven: number[];
  masonry: Location['masonry'];
  /** Openings in the ground of the landmark, in its own space: nobody can walk there. */
  holes?: Hole[];
  /** Walls the models leave out, in the landmark's own space: middle, then size, then colour. */
  walls?: [Triple, Triple, string][];
  /** Feet below this height are in the water. */
  water?: number;
  /** That height is a long drop, not a surface. */
  drop?: boolean;
  /** How far out one can walk; left out: up to the wall the last row of blocks ends at. */
  limit?: number;
  /** There is water wherever a block has no floor: nobody can walk there, and up to this many boats of these kinds lie in it. */
  gaps?: { boats: PlacedVehicle['kind'][]; most: number; sea: number };
  hookHeight?: number;
  /** Corners of up to this many walkable cells may be cut off by what stands there. */
  pocket?: number;
  /** Props on top of those the blocks bring, by block. */
  more?: Record<string, [string, number, number, number, number][]>;
}

/** A location whose blocks come from Blender. The layout and every check are shared with the others. */
export function premade(o: PremadeOptions): Location {
  const { data } = o;
  const modules: ModuleSpec[] = [
    { name: 'gate', role: 'landmark', weight: 0, fits: (s) => s[0] === 'road' && s[2] === 'road' },
    { name: 'postern', role: 'landmark', weight: 0, fits: (s) => s[0] === 'path' && s[2] === 'path' },
  ];
  for (const [name, m] of Object.entries(data.modules)) {
    if (m.role === 'landmark' || m.role === 'edge') continue;
    modules.push({ name, role: m.role as ModuleSpec['role'], weight: m.role === 'base' ? 0 : m.weight, fits: (s) => turned(m.sides, s) !== null });
  }
  return {
    id: o.id, name: o.name, modules, looks: o.looks, proven: o.proven, masonry: o.masonry,
    footprint: Object.fromEntries(Object.entries(data.props).map(([k, p]) => [k, p.size])),
    ...(o.water === undefined ? {} : { water: o.water }),
    ...(o.drop ? { drop: true } : {}),
    limit: o.limit ?? LIMIT,
    ...(o.hookHeight === undefined ? {} : { hookHeight: o.hookHeight }),
    ...(o.gaps || o.pocket ? { pocket: o.pocket ?? 16 } : {}),
    models: true,
    assemble: (k, layout) => assemble(k, layout, o),
  };
}

/** The far side of the last row of blocks. Their own walls stop people long before. */
const LIMIT = 89;
/** Half the height of an escalator's sides. */
const RAIL = 0.5;
/** The slope of an escalator, among the solids of a mall. */
const escalator = (surface: string, hx: number, hz: number, rx: number): boolean => surface === 'metal' && Math.abs(hx - 0.7) < 0.01 && hz > 4 && Math.abs(rx) > 0.4 && Math.abs(rx) < 0.6;

function solids(k: Kit, rows: readonly SolidRow[], at: { x: number; y: number; z: number; yaw: number } = { x: 0, y: 0, z: 0, yaw: 0 }, stuff?: Stuff): void {
  const first = k.solids.length;
  const c = Math.cos(at.yaw);
  const s = Math.sin(at.yaw);
  for (const [surface, round, x, y, z, hx, hy, hz, yaw, rx, rz] of rows) {
    const place = [at.x + x * c + z * s, at.y + y, at.z - x * s + z * c] as const;
    if (round && !rx && !rz) k.pillar(...place, hx, hy * 2, surface as SurfaceKind, round === 2);
    else k.solid(...place, hx * 2, hy * 2, hz * 2, surface as SurfaceKind, { yaw: yaw + at.yaw, rx, rz });
    if (escalator(surface, hx, hz, rx)) {
      // The glass sides: without them everybody slides off the edge on the way up.
      const [lift, half] = [hy + RAIL, yaw + at.yaw];
      for (const e of [-1, 1]) {
        const [a, b] = [e * (hx - 0.04), lift * Math.sin(rx)];
        k.solid(place[0] + a * Math.cos(half) + b * Math.sin(half), place[1] + lift * Math.cos(rx), place[2] - a * Math.sin(half) + b * Math.cos(half), 0.08, RAIL * 2, hz * 2, 'glass', { yaw: half, rx });
      }
    }
  }
  if (stuff) for (const s of k.solids.slice(first)) s.stuff = stuff;
}

/** The parts of a block without a floor, as few upright boxes as it takes. */
export function gaps(rows: readonly SolidRow[], half: [number, number]): Hole[] {
  const floors = rows.filter(([, round, , y, , , hy, , , rx, rz]) => !round && !rx && !rz && y + hy > -0.5 && y - hy < 1.7).map(([, , x, , z, hx, , hz, yaw]) => {
    const [c, s] = [Math.abs(Math.cos(yaw)), Math.abs(Math.sin(yaw))];
    return [x - hx * c - hz * s, x + hx * c + hz * s, z - hx * s - hz * c, z + hx * s + hz * c] as const;
  });
  const lines = (a: 0 | 2, h: number): number[] => [...new Set([-h, h, ...floors.flatMap((f) => [f[a], f[a + 1] as number])].map((v) => Math.round(Math.max(-h, Math.min(h, v)) * 100) / 100))].sort((p, q) => p - q);
  const xs = lines(0, half[0]);
  const zs = lines(2, half[1]);
  const out: (Hole & { from: number; to: number })[] = [];
  for (let j = 1; j < zs.length; j++) {
    const [z0, z1] = [zs[j - 1] as number, zs[j] as number];
    let start: number | null = null;
    for (let i = 1; i <= xs.length; i++) {
      const x = i < xs.length ? ((xs[i - 1] as number) + (xs[i] as number)) / 2 : NaN;
      const open = i < xs.length && !floors.some((f) => x > f[0] && x < f[1] && (z0 + z1) / 2 > f[2] && (z0 + z1) / 2 < f[3]);
      if (open) start ??= xs[i - 1] as number;
      else if (start !== null) {
        const [from, to] = [start, xs[i - 1] as number];
        const above = out.find((h) => h.from === from && h.to === to && Math.abs(h.z + h.d / 2 - z0) < 1e-6);
        if (above) { above.d += z1 - z0; above.z = z1 - above.d / 2; }
        else out.push({ from, to, x: (from + to) / 2, w: to - from, z: (z0 + z1) / 2, d: z1 - z0 });
        start = null;
      }
    }
  }
  // Cracks between two decks are stepped over.
  return out.filter((h) => h.w > 0.5 && h.d > 0.5).map(({ x, z, w, d }) => ({ x, z, w, d }));
}

function assemble(k: Kit, layout: Layout, o: PremadeOptions): void {
  const { data } = o;
  const parked: Omit<PlacedVehicle, 'style'>[] = [];
  const stacks: Omit<PlacedVehicle, 'style'>[] = [];
  const moorings: Omit<PlacedVehicle, 'style'>[] = [];
  const open = new Map<string, Hole[]>();
  /** Puts one block down at the frame the kit is at. */
  const block = (name: string, side: 0 | 1 = 0): void => {
    const m = data.modules[name] as ModuleData;
    k.model(name);
    solids(k, m.solids);
    if (o.gaps && m.role !== 'edge') {
      const holes = open.get(name) ?? open.set(name, gaps(m.solids, m.role === 'landmark' ? [32, 16] : [16, 16])).get(name) as Hole[];
      for (const h of holes) {
        k.hole(h.x, h.z, h.w, h.d);
        const [wide, long] = [Math.min(h.w, h.d), Math.max(h.w, h.d)];
        if (m.role !== 'landmark' && wide > 3.4 && long > 8.4) moorings.push({ kind: o.gaps.boats[0] as PlacedVehicle['kind'], ...k.point(h.x, o.gaps.sea, h.z), yaw: (h.w > h.d ? Math.PI / 2 : 0) + k.heading });
      }
    }
    for (const t of m.tanks ?? []) k.tank(t);
    for (const p of m.pens ?? []) k.pen(p);
    for (const j of m.jets ?? []) k.jet(j);
    for (const f of m.falls ?? []) k.fall(f);
    for (const h of m.hooks) k.hook(...h);
    for (const p of m.perches) k.perch(...p);
    for (const [x, , z] of m.covers) k.cover(x, z);
    for (const [x, , z] of m.spawns) k.spawn(side, x, z);
    for (const [x, y, z, [r, g, b], power, reach] of m.lights) k.light(x, y, z, `#${[r, g, b].map((v) => Math.round(v * 255).toString(16).padStart(2, '0')).join('')}`, power, reach);
    for (const [, x, , z] of o.more?.[name] ?? []) k.cover(x, z);
    for (const [id, x, y, z, yaw] of [...m.props, ...(o.more?.[name] ?? [])]) {
      const p = data.props[id];
      if (!p) throw new Error(`${name} asks for an unknown prop: ${id}`);
      if (id === 'timber_stack') stacks.push({ kind: id, ...k.point(x, y, z), yaw: yaw + k.heading });
      else if (p.does === 'breaks') k.prop(id, x, y, z, yaw, false);
      else {
        k.model(id, x, y, z, yaw);
        solids(k, p.solids, { x, y, z, yaw }, propStuff(id));
      }
      if (p.does === 'light') k.light(x, y + p.size[1] - 0.35, z, '#ffb868', 24, 11);
    }
    for (const [kind, x, y, z, yaw] of m.vehicles) parked.push({ kind: kind as PlacedVehicle['kind'], ...k.point(x, y, z), yaw: yaw + k.heading });
  };

  const row = 2;
  k.at((centre(layout.gate) + centre(layout.postern)) / 2, centre(row), layout.gate < layout.postern ? 0 : 2);
  block('landmark');
  for (const h of o.holes ?? []) k.hole(h.x, h.z, h.w, h.d);
  for (const [at, size, color] of o.walls ?? []) k.box('concrete', ...at, ...size, color, { solid: 'concrete' });
  for (const cell of layout.cells) {
    if (cell.module === 'gate' || cell.module === 'postern') continue;
    const fit = turned((data.modules[cell.module] as ModuleData).sides as Socket[], cell.sides);
    if (!fit) throw new Error(`${cell.module} cannot meet ${cell.sides.join(' ')}`);
    k.at(centre(cell.c), centre(cell.r), fit.quarters);
    block(cell.module, cell.r > row ? 0 : 1);
    for (const [side, piece] of fit.close) {
      k.at(centre(cell.c), centre(cell.r), side);
      k.model(piece);
      solids(k, data.pieces[piece] as SolidRow[]);
    }
  }
  // The town goes on behind the last street.
  for (let side = 0; side < 4; side++) {
    const [dx, dz] = [[0, -1], [1, 0], [0, 1], [-1, 0]][side] as [number, number];
    for (let i = 0; i < 5; i++) {
      k.at(dx * EDGE - dz * centre(i), dz * EDGE + dx * centre(i), side);
      block('edge');
    }
    k.at(EDGE * (dx - dz), EDGE * (dz + dx), side);
    block('edge-corner');
  }
  k.at(0, 0);
  k.model('skyline');
  // Every street block brings vehicles. All of them would be one long traffic jam that goes up in a chain, so the best spread few stay.
  k.shuffle(parked);
  if (o.gaps) {
    const { boats, most } = o.gaps;
    k.shuffle(moorings);
    const taken = parked.filter((v) => v.y < 0);
    parked.push(...spread(moorings.filter((v) => taken.every((t) => Math.hypot(t.x - v.x, t.z - v.z) > 12)), most).map((v, i) => ({ ...v, kind: boats[i % boats.length] as PlacedVehicle['kind'] })));
  }
  // Boats, and what only this place has, come before the jeepneys.
  const stay = spread(parked, VEHICLES, [...parked.filter((v) => v.y < 0), ...spread(parked.filter((v) => v.kind === 'bus' || v.kind === 'gas_tank_trailer'), 4)]);
  // A few of the timber stacks go up in flames; the rest are only something to hide behind.
  const dry = spread(stacks, DRY_STACKS);
  [...stay, ...dry].forEach((v, i) => k.vehicle(v.kind, v.x, v.z, v.yaw, i, v.y));
  for (const s of stacks) {
    if (dry.includes(s)) continue;
    k.model(s.kind, s.x, s.y, s.z, s.yaw);
    solids(k, (data.props[s.kind] as StageData['props'][string]).solids, s, propStuff(s.kind));
  }
}

/** Picks up to `n` things, each as far from the others as it can be. */
function spread<T extends { x: number; z: number }>(all: readonly T[], n: number, picked: T[] = []): T[] {
  while (picked.length < n && picked.length < all.length) {
    const room = (v: T): number => Math.min(99, ...picked.map((s) => Math.hypot(s.x - v.x, s.z - v.z)));
    picked.push(all.filter((v) => !picked.includes(v)).reduce((a, b) => (room(b) > room(a) ? b : a)));
  }
  return picked;
}

const VEHICLES = 13;
const DRY_STACKS = 6;

/** Distance from the middle to the row of buildings that closes the stage. */
const EDGE = 84.5;
