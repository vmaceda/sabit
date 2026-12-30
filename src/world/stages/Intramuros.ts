import type { Look } from '../Look.ts';
import { towards } from '../Look.ts';
import { CELL, type Cell, type Layout, type ModuleSpec, type Sides, type Socket, centre } from './Grid.ts';
import type { Kit } from './Kit.ts';

const count = (s: Sides, kind: Socket): number => s.filter((v) => v === kind).length;
const straight = (s: Sides): boolean => (s[0] === 'road' && s[2] === 'road') || (s[1] === 'road' && s[3] === 'road');

export const MODULES: ModuleSpec[] = [
  { name: 'gate', role: 'landmark', weight: 0, fits: (s) => s[0] === 'road' && s[2] === 'road' },
  { name: 'postern', role: 'landmark', weight: 0, fits: (s) => s[0] === 'path' && s[2] === 'path' },
  { name: 'base', role: 'base', weight: 0, fits: (s) => count(s, 'road') === 1 && count(s, 'path') === 2 },
  { name: 'street', role: 'road', weight: 3, fits: (s) => count(s, 'road') === 2 && straight(s) },
  { name: 'arcade', role: 'road', weight: 3, fits: (s) => count(s, 'road') === 2 && straight(s) },
  { name: 'corner', role: 'road', weight: 3, fits: (s) => count(s, 'road') === 2 && !straight(s) },
  { name: 'corner-garden', role: 'road', weight: 2, fits: (s) => count(s, 'road') === 2 && !straight(s) },
  { name: 'tee', role: 'road', weight: 3, fits: (s) => count(s, 'road') === 3 },
  { name: 'tee-well', role: 'road', weight: 2, fits: (s) => count(s, 'road') === 3 },
  { name: 'crossing', role: 'road', weight: 3, fits: (s) => count(s, 'road') === 4 },
  { name: 'crossing-monument', role: 'road', weight: 2, fits: (s) => count(s, 'road') === 4 },
  { name: 'houses', role: 'dense', weight: 3, fits: (s) => count(s, 'road') === 0 },
  { name: 'patio', role: 'dense', weight: 3, fits: (s) => count(s, 'road') === 0 },
  { name: 'zaguan', role: 'dense', weight: 3, fits: (s) => count(s, 'road') === 0 },
  { name: 'plaza', role: 'plaza', weight: 1.6, fits: (s) => count(s, 'road') <= 2 },
  { name: 'puente', role: 'high', weight: 1.5, fits: (s) => count(s, 'road') === 2 && straight(s) },
];

/** Width, height and depth of the props, for blocking the way. */
export const FOOTPRINT: Record<string, [number, number, number]> = {
  barrier: [3, 1.08, 0.72], crate: [1.2, 1.2, 1.2], stall: [2.8, 2.4, 1.8], lpg: [0.52, 0.9, 0.52], jar: [0.7, 0.9, 0.7], kalesa: [1.6, 2.2, 2.6], planter: [2.4, 1.05, 1], genset: [1.7, 1.3, 1],
};

const STONE = ['#efe6d2', '#e6dcc6', '#f2ead9', '#ddd2ba'];
const WASH = ['#f3ecdc', '#e9d9b4', '#dfe5dc', '#efdcc4', '#e4c8a4', '#cfdcd9'];
const TILE = ['#b9785c', '#a96a50', '#c08a6c', '#9c6450'];
const WOOD = '#5d4029';
const COPING = '#ddd3bf';
const GREEN = ['#4f7a35', '#5d8a3a', '#3f6b33', '#6f9440'];
const GROUND_FLOOR = 4;
const FLOOR = 3.6;

type Face = 'road' | 'path' | null;
interface Rect { x0: number; x1: number; z0: number; z1: number; /** What each side looks onto: north, east, south, west. */ faces: [Face, Face, Face, Face] }
interface HouseOptions { floors?: number; roof?: 'gable' | 'flat'; /** Overrides how far the upper floor leans out on road sides. */ arcade?: boolean; open?: number[]; quiet?: boolean }

// ------------------------------------------------------------------ houses

/** Stone below, timber and capiz windows above, clay tiles on top: a bahay na bato. */
function house(k: Kit, r: Rect, o: HouseOptions = {}): void {
  const w = r.x1 - r.x0;
  const d = r.z1 - r.z0;
  if (w < 3 || d < 3) return;
  const x = (r.x0 + r.x1) / 2;
  const z = (r.z0 + r.z1) / 2;
  const lean = r.faces.map((f) => (f === 'road' ? (o.arcade ? 2.8 : 0.7) : f === 'path' ? 0.2 : 0));
  const [n, e, s, west] = lean as [number, number, number, number];
  const floors = o.floors ?? (k.random() < 0.28 ? 2 : 1);
  const top = GROUND_FLOOR + floors * FLOOR;
  const gx = x + (west - e) / 2;
  const gz = z + (n - s) / 2;
  const gw = w - west - e;
  const gd = d - n - s;
  const wash = k.pick(WASH);
  k.facade('stoneface', gx, GROUND_FLOOR / 2, gz, gw, GROUND_FLOOR, gd, k.pick(STONE));
  k.solid(gx, GROUND_FLOOR / 2, gz, gw, GROUND_FLOOR, gd, 'concrete');
  for (let f = 0; f < floors; f++) k.facade('capiz', x, GROUND_FLOOR + (f + 0.5) * FLOOR, z, w, FLOOR, d, wash);
  k.solid(x, (GROUND_FLOOR + top) / 2, z, w, top - GROUND_FLOOR, d, 'wood');
  // Floor of the overhang, with the ends of its beams showing.
  k.box('wood', x, GROUND_FLOOR - 0.06, z, w, 0.14, d, WOOD);
  r.faces.forEach((f, i) => {
    if (!f) return;
    const long = i % 2 ? d : w;
    const out = (i === 0 || i === 3 ? -1 : 1) * ((i % 2 ? w : d) / 2);
    const put = (along: number, y: number, off: number, len: number, h: number, t: number, color: string, mat = 'wood'): void => {
      if (i % 2) k.box(mat, x + out + Math.sign(out) * off, y, z + along, t, h, len, color);
      else k.box(mat, x + along, y, z + out + Math.sign(out) * off, len, h, t, color);
    };
    for (let l = 0; l <= floors; l++) put(0, GROUND_FLOOR + l * FLOOR - (l === floors ? 0.12 : -0.1), 0.07, long + 0.14, 0.24, 0.2, WOOD);
    const bays = Math.max(1, Math.round(long / 4));
    for (let b = 0; b <= bays; b++) put(-long / 2 + (b * long) / bays, (GROUND_FLOOR + top) / 2, 0.05, 0.2, top - GROUND_FLOOR, 0.16, WOOD);
    for (let l = 0; l < floors; l++) put(0, GROUND_FLOOR + l * FLOOR + 1.02, 0.12, long, 0.09, 0.3, '#7a5a3c');
    if (f === 'road') {
      const depth = lean[i] as number;
      for (let b = 0; b <= bays * 2; b++) put(-long / 2 + (b * long) / (bays * 2), GROUND_FLOOR - 0.2, -depth / 2, 0.16, 0.2, depth, '#4c3423');
      if (o.arcade) {
        for (let b = 0; b <= bays; b++) {
          const a = -long / 2 + 0.35 + (b * (long - 0.7)) / bays;
          const at = i % 2 ? [x + out - Math.sign(out) * 0.35, z + a] as const : [x + a, z + out - Math.sign(out) * 0.35] as const;
          k.box('adobe', at[0], GROUND_FLOOR / 2, at[1], 0.62, GROUND_FLOOR, 0.62, COPING, { solid: 'concrete' });
          k.box('concrete', at[0], 0.3, at[1], 0.8, 0.6, 0.8, COPING);
          k.box('concrete', at[0], GROUND_FLOOR - 0.35, at[1], 0.8, 0.3, 0.8, COPING);
        }
      } else if (k.random() < 0.55) {
        // Canvas over the doors.
        const c = k.pick(['#a8482f', '#2f6b5e', '#c99a3d', '#56708f']);
        for (let q = 0; q < 5; q++) {
          const a = k.range(-0.2, 0.2) * long * 0.1 + (q - 2) * 0.62;
          const at = i % 2 ? [x + out - Math.sign(out) * 0.1, z + a] as const : [x + a, z + out - Math.sign(out) * 0.1] as const;
          if (i % 2) k.box('cloth', at[0], 2.95, at[1], 1.7, 0.03, 0.62, q % 2 ? c : '#efe4c8', { rz: -Math.sign(out) * 0.32 });
          else k.box('cloth', at[0], 2.95, at[1], 0.62, 0.03, 1.7, q % 2 ? c : '#efe4c8', { rx: Math.sign(out) * 0.32 });
        }
      }
      // Lamp by the door and flower boxes under the windows.
      const a = k.range(-0.3, 0.3) * long;
      put(a, 3.1, -depth + 0.24, 0.24, 0.34, 0.24, '#ffd08a', 'glow#nocast');
      put(a, 3.34, -depth + 0.24, 0.34, 0.07, 0.34, '#2c2c2c', 'steel');
      for (let b = 0; b < bays; b++) {
        if (k.random() > 0.4) continue;
        const at = -long / 2 + ((b + 0.5) * long) / bays;
        put(at, GROUND_FLOOR + 0.98, 0.3, 1.5, 0.26, 0.3, '#8a5a3c');
        const flower = k.pick(['#c23a6b', '#d9527f', '#e07a2e']);
        const p = i % 2 ? [x + out + Math.sign(out) * 0.34, z + at] as const : [x + at, z + out + Math.sign(out) * 0.34] as const;
        k.leaves(p[0], GROUND_FLOOR + 1.12, p[1], 0.62, 0.32, 46, k.random() < 0.5 ? flower : k.pick(GREEN));
      }
    }
  });
  const roof = o.roof ?? (k.random() < 0.7 ? 'gable' : 'flat');
  if (roof === 'gable') gable(k, x, z, w, d, top, wash);
  else terrace(k, r, top, o.open ?? []);
  if (!o.quiet) {
    // Eave corners over a street are where a hook wants to go.
    const eave = top - 0.1;
    if (r.faces[0] || r.faces[3]) k.hook(r.x0, eave, r.z0);
    if (r.faces[0] || r.faces[1]) k.hook(r.x1, eave, r.z0);
    if (r.faces[2] || r.faces[1]) k.hook(r.x1, eave, r.z1);
    if (r.faces[2] || r.faces[3]) k.hook(r.x0, eave, r.z1);
  }
}

function gable(k: Kit, x: number, z: number, w: number, d: number, y: number, wash: string): void {
  const turned = d > w;
  const yaw = turned ? Math.PI / 2 : 0;
  const long = Math.max(w, d);
  const half = Math.min(w, d) / 2;
  const rise = half * 0.52;
  const pitch = Math.atan2(rise, half);
  const reach = half + 0.6;
  const slab = reach / Math.cos(pitch);
  const tile = k.pick(TILE);
  k.prism('concrete', x, y + rise / 2, z, long, rise, half * 2, wash, yaw);
  for (const s of [-1, 1]) {
    const off = (s * reach) / 2;
    const cy = y + rise - (reach / 2) * Math.tan(pitch) + 0.12;
    k.box('tile', turned ? x + off : x, cy, turned ? z : z + off, long + 0.7, 0.2, slab, tile, { solid: 'concrete', yaw, rx: s * pitch });
  }
  k.box('tile', x, y + rise + 0.16, z, turned ? 0.4 : long + 0.8, 0.22, turned ? long + 0.8 : 0.4, tile);
  // Fills the loft, so nobody can slip in through the end wall.
  k.solid(x, y + rise * 0.25, z, turned ? half * 1.4 : long, rise * 0.5, turned ? long : half * 1.4, 'concrete');
  k.solid(x, y + rise * 0.65, z, turned ? half * 0.6 : long, rise * 0.3, turned ? long : half * 0.6, 'concrete');
}

/** Flat roof with a low wall: a place to stand, shoot from and be shot at. */
function terrace(k: Kit, r: Rect, y: number, open: number[]): void {
  const w = r.x1 - r.x0;
  const d = r.z1 - r.z0;
  const x = (r.x0 + r.x1) / 2;
  const z = (r.z0 + r.z1) / 2;
  k.box('tile', x, y + 0.02, z, w, 0.08, d, '#c08a6a');
  for (let i = 0; i < 4; i++) {
    if (open.includes(i)) continue;
    const s = i === 0 || i === 3 ? -1 : 1;
    if (i % 2) {
      k.box('concrete', x + s * (w / 2 - 0.15), y + 0.42, z, 0.3, 0.84, d, STONE[1] as string, { solid: 'concrete' });
      k.box('concrete', x + s * (w / 2 - 0.15), y + 0.88, z, 0.42, 0.1, d + 0.1, COPING);
    } else {
      k.box('concrete', x, y + 0.42, z + s * (d / 2 - 0.15), w, 0.84, 0.3, STONE[1] as string, { solid: 'concrete' });
      k.box('concrete', x, y + 0.88, z + s * (d / 2 - 0.15), w + 0.1, 0.1, 0.42, COPING);
    }
  }
  // Two nests at the corners over the street.
  const px = r.faces[1] === 'road' ? w / 2 - 1.1 : r.faces[3] === 'road' ? 1.1 - w / 2 : 0;
  const pz = r.faces[2] === 'road' ? d / 2 - 1.1 : r.faces[0] === 'road' ? 1.1 - d / 2 : 0;
  k.perch(x + px, y + 0.1, z + pz);
  if (d > 9) k.perch(x + px, y + 0.1, z + (pz || d / 2 - 1.1) * -0.7);
  // Laundry and pots.
  if (w > 5 && d > 5) {
    const lz = z - pz * 0.5;
    for (const s of [-1, 1]) k.box('wood', x + s * w * 0.3, y + 1, lz, 0.09, 2, 0.09, WOOD);
    k.box('steel#nocast', x, y + 1.9, lz, w * 0.6, 0.02, 0.02, '#222222');
    for (let i = 0; i < 5; i++) k.box('cloth', x + (i - 2) * w * 0.11, y + 1.5, lz, 0.6, 0.78, 0.02, k.pick(['#efe4c8', '#df4f86', '#22a3a0', '#ffffff', '#1f5fb0', '#c9281f']));
    k.cylinder('tile', x - px * 0.7, y + 0.28, z - pz * 0.9, 0.24, 0.5, '#b8603f', { sides: 12, top: 0.32 });
    k.leaves(x - px * 0.7, y + 0.8, z - pz * 0.9, 0.5, 0.45, 50, k.pick(GREEN));
  }
}

// ------------------------------------------------------------------ streets and yards

/** Half width of the opening a socket needs, building line to building line. */
const reach = (s: Socket): number => (s === 'road' ? 7.5 : s === 'path' ? 2 : 0);
const faceOf = (s: Socket): Face => (s === 'road' ? 'road' : s === 'path' ? 'path' : null);

/** The four corner plots left over by the openings: north-west, north-east, south-east, south-west. */
function plots(s: Sides): [Rect, Rect, Rect, Rect] {
  const H = CELL / 2;
  const [n, e, so, w] = s.map(reach) as [number, number, number, number];
  const [fn, fe, fs, fw] = s.map(faceOf) as [Face, Face, Face, Face];
  return [
    { x0: -H, x1: -n, z0: -H, z1: -w, faces: [null, fn, fw, null] },
    { x0: n, x1: H, z0: -H, z1: -e, faces: [null, null, fe, fn] },
    { x0: so, x1: H, z0: e, z1: H, faces: [fe, null, null, fs] },
    { x0: -H, x1: -so, z0: w, z1: H, faces: [fw, fs, null, null] },
  ];
}

function pavement(k: Kit, r: Rect): void {
  const out = r.faces.map((f) => (f === 'road' ? 1.5 : 0)) as [number, number, number, number];
  const x0 = r.x0 - out[3];
  const x1 = r.x1 + out[1];
  const z0 = r.z0 - out[0];
  const z1 = r.z1 + out[2];
  if (!out.some(Boolean)) return;
  k.box('paver', (x0 + x1) / 2, 0.06, (z0 + z1) / 2, x1 - x0, 0.16, z1 - z0, '#e8dcc8', { solid: 'concrete' });
}

/** One house, or two where the plot is large. */
function build(k: Kit, r: Rect, o: HouseOptions = {}): void {
  pavement(k, r);
  const w = r.x1 - r.x0;
  const d = r.z1 - r.z0;
  if (w >= 13 && w >= d && k.random() < 0.75) {
    const m = r.x0 + Math.round(w * k.range(0.42, 0.58));
    house(k, { ...r, x1: m, faces: [r.faces[0], null, r.faces[2], r.faces[3]] }, o);
    house(k, { ...r, x0: m, faces: [r.faces[0], r.faces[1], r.faces[2], null] }, o);
  } else if (d >= 13 && k.random() < 0.75) {
    const m = r.z0 + Math.round(d * k.range(0.42, 0.58));
    house(k, { ...r, z1: m, faces: [r.faces[0], r.faces[1], null, r.faces[3]] }, o);
    house(k, { ...r, z0: m, faces: [null, r.faces[1], r.faces[2], r.faces[3]] }, o);
  } else house(k, r, o);
}

function tree(k: Kit, x: number, z: number, size = 1, blossom = false): void {
  k.cylinder('wood', x, 1.7 * size, z, 0.3 * size, 3.4 * size, '#6d5a44', { sides: 9, top: 0.2 * size, solid: 'wood' });
  const green = k.pick(GREEN);
  for (let i = 0; i < 5; i++) {
    const a = (i / 5) * Math.PI * 2 + k.random();
    const r = i ? 1.5 * size : 0;
    k.leaves(x + Math.cos(a) * r, (4.6 + (i ? k.range(-0.5, 0.4) : 0.9)) * size, z + Math.sin(a) * r, 1.8 * size, 1.15 * size, 170, blossom && i % 2 ? '#d8452e' : green);
    k.box('wood', x + (Math.cos(a) * r) / 2, 3.6 * size, z + (Math.sin(a) * r) / 2, 0.12, 1.6 * size, 0.12, '#6d5a44', { rz: -Math.cos(a) * 0.7, rx: Math.sin(a) * 0.7 });
  }
}

/** Low broken walls round a tree: a plot that lost its house. */
function garden(k: Kit, r: Rect): void {
  pavement(k, r);
  const w = r.x1 - r.x0;
  const d = r.z1 - r.z0;
  const x = (r.x0 + r.x1) / 2;
  const z = (r.z0 + r.z1) / 2;
  k.box('grass', x, 0.05, z, w - 0.6, 0.16, d - 0.6, '#ffffff', { solid: 'concrete' });
  r.faces.forEach((f, i) => {
    const s = i === 0 || i === 3 ? -1 : 1;
    const long = i % 2 ? d : w;
    // Towards the street the wall has a gap to walk in by. Towards the neighbours it is whole and tall.
    const parts: [number, number, number][] = f ? [[-long / 2 + long * 0.15, long * 0.3, 1.25], ...(long > 11 ? [[long / 2 - long * 0.13, long * 0.26, k.range(1.2, 2.4)] as [number, number, number]] : [])] : [[0, long, 5]];
    for (const [a, len, h] of parts) {
      const at = i % 2 ? [x + s * (w / 2 - 0.3), z + a] as const : [x + a, z + s * (d / 2 - 0.3)] as const;
      k.box('adobe', at[0], h / 2, at[1], i % 2 ? 0.6 : len, h, i % 2 ? len : 0.6, k.pick(STONE), { solid: 'concrete' });
      k.box('concrete', at[0], h + 0.06, at[1], i % 2 ? 0.75 : len, 0.14, i % 2 ? len : 0.75, COPING);
      if (f && h < 1.6) k.cover(at[0], at[1]);
    }
  });
  const size = Math.min(w, d) > 7 ? 1.35 : 1;
  tree(k, x, z, size, k.random() < 0.5);
  k.hook(x, 0, z);
}

function lamp(k: Kit, x: number, z: number): void {
  k.cylinder('steel', x, 1.9, z, 0.07, 3.8, '#23282a', { sides: 8, solid: 'metal' });
  k.cylinder('steel', x, 0.2, z, 0.2, 0.5, '#23282a', { sides: 8, top: 0.1 });
  k.box('glow#nocast', x, 4, z, 0.3, 0.42, 0.3, '#ffcf86');
  k.box('steel', x, 4.28, z, 0.46, 0.1, 0.46, '#23282a');
}

/** Jars, plants and steps against the walls of a lane. Nothing here is in the way. */
function lane(k: Kit, side: number, walled: boolean): void {
  const [sx, sz] = [[0, -1], [1, 0], [0, 1], [-1, 0]][side] as [number, number];
  for (const s of [-1, 1]) {
    const a = k.range(5, 14);
    const at: [number, number] = [sx * a + sz * s * 1.72, sz * a + sx * s * 1.72];
    k.cylinder('tile', at[0], 0.22, at[1], 0.2, 0.44, '#a9603f', { sides: 12, top: 0.26 });
    k.leaves(at[0], 0.72, at[1], 0.36, 0.42, 44, k.pick(GREEN));
  }
  if (!walled) return;
  const a = k.range(6, 13);
  const y = k.range(4.6, 6.4);
  const p = (s: number): [number, number, number] => [sx * a + sz * s * 1.95, y, sz * a + sx * s * 1.95];
  k.wire(p(-1), p(1), 0.35, k.random() < 0.5 ? 'lanterns' : 'fiesta');
}

// ------------------------------------------------------------------ modules

function street(k: Kit, cell: Cell): void {
  const { sides, module } = cell;
  const all = plots(sides);
  const garden1 = module === 'corner-garden' ? all.reduce((best, r, i) => (r.faces.filter((f) => f === 'road').length > (all[best] as Rect).faces.filter((f) => f === 'road').length ? i : best), 0)
    // A walled plot that no lane touches could never be entered.
    : module === 'patio' ? k.pick(all.map((r, i) => (r.faces.some(Boolean) ? i : -1)).filter((i) => i >= 0)) : -1;
  const arcade = Math.floor(k.random() * 2) * 2;
  if (module === 'puente') puente(k, sides, all);
  else all.forEach((r, i) => {
    if (i === garden1) { garden(k, r); return; }
    // The arcade runs along one whole side of the street: two neighbouring plots.
    const covered = module === 'arcade' && (sides[0] === 'road' ? [0, 3] : [0, 1]).includes((i + arcade) % 4);
    build(k, r, covered ? { arcade: true, floors: 1 } : {});
  });
  if (module === 'zaguan') {
    // Rooms over the lane: the way through is on the ground floor.
    sides.forEach((s, i) => {
      if (s !== 'path') return;
      const lz = i % 2;
      const c = i === 0 || i === 3 ? -9 : 9;
      const [x, z, w, d] = lz ? [c, 0, 7, 4.2] : [0, c, 4.2, 7];
      k.facade('capiz', x, 5.8, z, w, FLOOR, d, k.pick(WASH));
      k.box('wood', x, 3.98, z, w, 0.2, d, WOOD);
      k.solid(x, 5.75, z, w, 3.7, d, 'wood');
      gable(k, x, z, w, d, 7.6, k.pick(WASH));
      k.box('glow#nocast', x, 3.7, z, 0.3, 0.4, 0.3, '#ffcf86');
    });
  }
  if (module === 'crossing' || module === 'tee-well') {
    // Stone fountain.
    k.cylinder('concrete', 0, 0.4, 0, 1.9, 0.8, COPING, { sides: 8, solid: 'concrete' });
    k.cylinder('darkGlass', 0, 0.81, 0, 1.6, 0.04, '#5c7f86', { sides: 24 });
    k.cylinder('concrete', 0, 1.3, 0, 0.35, 1.8, COPING, { sides: 10, top: 0.22, solid: 'concrete' });
    k.cylinder('concrete', 0, 2.1, 0, 0.3, 0.3, COPING, { sides: 20, top: 0.8 });
    k.cover(0, 1.9);
    k.cover(0, -1.9);
  }
  if (module === 'crossing-monument') {
    for (let i = 0; i < 3; i++) k.box('concrete', 0, 0.2 + i * 0.4, 0, 3.6 - i * 0.8, 0.4, 3.6 - i * 0.8, COPING, { solid: 'concrete' });
    k.cylinder('concrete', 0, 4.4, 0, 0.62, 6.4, '#e9e1cf', { sides: 4, top: 0.34, solid: 'concrete' });
    k.cylinder('concrete', 0, 7.9, 0, 0.36, 0.7, '#e9e1cf', { sides: 4, top: 0.02 });
    k.hook(0, 7.4, 0);
    k.cover(0, 1.6);
    k.cover(0, -1.6);
  }
  sides.forEach((s, i) => { if (s === 'path') lane(k, i, garden1 < 0); });
}

/** A walkway from roof to roof over the street, with a stair up to it. */
function puente(k: Kit, sides: Sides, all: [Rect, Rect, Rect, Rect]): void {
  const across = sides[0] === 'road';
  const top = GROUND_FLOOR + FLOOR;
  // Worked out for a street running north-south. The other way round is the same thing seen in a mirror.
  const [nw, ne, se, sw] = all;
  const flat = { roof: 'flat', floors: 1 } as const;
  if (across) {
    pavement(k, nw); pavement(k, ne); pavement(k, sw);
    house(k, nw, { ...flat, open: [1, 2] });
    house(k, ne, { ...flat, open: [3] });
    build(k, se);
    house(k, { ...sw, x1: -9.8, faces: [sw.faces[0], 'path', null, null] });
  } else {
    pavement(k, nw); pavement(k, sw); pavement(k, ne);
    house(k, nw, { ...flat, open: [2, 1] });
    house(k, sw, { ...flat, open: [0] });
    build(k, se);
    house(k, { ...ne, z1: -9.8, faces: [null, null, 'path', ne.faces[3]] });
  }
  /** Box given along the bridge (a) and along the street (b). */
  const box = (m: string, a: number, y: number, b: number, la: number, h: number, lb: number, color: string, o: { solid?: 'concrete' | 'wood' | 'metal'; tilt?: number } = {}): void => {
    const solid = o.solid ? { solid: o.solid } : {};
    if (across) k.box(m, a, y, b, la, h, lb, color, { ...solid, rx: o.tilt ?? 0 });
    else k.box(m, b, y, a, lb, h, la, color, { ...solid, rz: -(o.tilt ?? 0) });
  };
  const at = -8;
  box('wood', 0, top - 0.12, at, 15.4, 0.24, 3, '#8a6644', { solid: 'wood' });
  for (const s of [-1, 1]) {
    box('wood', 0, top + 0.5, at + s * 1.45, 15, 0.9, 0.1, '#74532f', { solid: 'wood' });
    box('wood', 0, top - 0.42, at + s * 1.2, 15.6, 0.4, 0.24, WOOD);
    for (let a = -7; a <= 7; a += 3.5) box('wood', a, top + 1.6, at + s * 1.45, 0.14, 3, 0.14, WOOD);
    // Brackets.
    for (const e of [-1, 1]) box('wood', e * 6.9, top - 1.1, at + s * 1.2, 0.2, 1.4, 0.2, WOOD);
  }
  box('tile', 0, top + 3.15, at, 16, 0.16, 3.7, TILE[0] as string, { solid: 'concrete' });
  const put = (a: number, y: number, b: number, fn: (x: number, y: number, z: number) => void): void => { if (across) fn(a, y, b); else fn(b, y, a); };
  for (const a of [-7, 0, 7]) for (const s of [-1, 1]) put(a, top + 3.1, at + s * 1.8, (x, y, z) => k.hook(x, y, z));
  put(2, top + 0.1, at, (x, y, z) => k.perch(x, y, z));
  // Stair along the street, over the side lane, onto the first roof.
  const run = 12.6;
  const from = 15.4;
  const steps = 30;
  for (let i = 0; i < steps; i++) box('concrete', -8.7, (top * (i + 0.5)) / steps - 0.12, from - (run * (i + 0.5)) / steps, 2, 0.3, run / steps + 0.03, COPING);
  const pitch = Math.atan2(top, run);
  box('steel#nocast', -8.7, top / 2 - 0.14, from - run / 2, 0.02, 0.02, Math.hypot(top, run), '#555555', { solid: 'concrete', tilt: pitch });
  const slab = across ? { x: -8.7, z: from - run / 2 } : { x: from - run / 2, z: -8.7 };
  if (across) k.solid(slab.x, top / 2 - 0.16, slab.z, 2, 0.3, Math.hypot(top, run), 'concrete', { rx: pitch });
  else k.solid(slab.x, top / 2 - 0.16, slab.z, Math.hypot(top, run), 0.3, 2, 'concrete', { rz: -pitch });
  box('concrete', -8.7, top - 0.15, 0.35, 2, 0.3, 5.1, COPING, { solid: 'concrete' });
  box('concrete', -8.7, top / 2 - 0.2, 2.5, 1.6, top - 0.3, 0.4, STONE[2] as string, { solid: 'concrete' });
}

/** Trees, a bandstand and long views. */
function plaza(k: Kit, cell: Cell): void {
  const H = CELL / 2;
  k.box('paver', 0, 0.05, 0, 22, 0.14, 22, '#eadfca', { solid: 'concrete' });
  cell.sides.forEach((s, i) => {
    const sign = i === 0 || i === 3 ? -1 : 1;
    const wall = (a: number, len: number): void => {
      const [x, z] = i % 2 ? [sign * (H - 0.6), a] : [a, sign * (H - 0.6)];
      k.box('adobe', x, 2.4, z, i % 2 ? 1.2 : len, 4.8, i % 2 ? len : 1.2, k.pick(STONE), { solid: 'concrete' });
      k.box('concrete', x, 4.9, z, i % 2 ? 1.5 : len, 0.24, i % 2 ? len : 1.5, COPING);
      // Blind arches with bougainvillea hanging over.
      for (let b = -len / 2 + 2; b < len / 2 - 1; b += 4) {
        const [ax, az] = i % 2 ? [x - sign * 0.62, z + b] : [x + b, z - sign * 0.62];
        k.box('stoneface#nocast', ax, 1.6, az, i % 2 ? 0.06 : 2.2, 3.1, i % 2 ? 2.2 : 0.06, '#8d8372');
        if (k.random() < 0.5) k.leaves(ax, 4.6, az, 1.4, 0.8, 120, k.pick(['#c23a7b', '#a83a8b', ...GREEN]));
      }
    };
    const open = reach(s);
    if (!open) wall(0, CELL);
    else for (const e of [-1, 1]) wall((e * (H + open)) / 2, H - open);
  });
  // Bandstand.
  k.cylinder('concrete', 0, 0.35, 0, 3.1, 0.7, COPING, { sides: 8, solid: 'concrete' });
  for (let i = 0; i < 8; i++) {
    const a = ((i + 0.5) / 8) * Math.PI * 2;
    k.box('paint', Math.cos(a) * 2.75, 2.2, Math.sin(a) * 2.75, 0.14, 3, 0.14, '#e9e6da');
    if (i % 2) k.box('paint', Math.cos(a) * 2.75, 1.2, Math.sin(a) * 2.75, 0.08, 0.9, 1.7, '#e9e6da', { yaw: -a, solid: 'wood' });
  }
  k.cylinder('tile', 0, 4.5, 0, 3.7, 1.7, TILE[1] as string, { sides: 8, top: 0.35, solid: 'concrete' });
  k.box('glow#nocast', 0, 3.3, 0, 0.4, 0.3, 0.4, '#ffcf86');
  k.cover(2.8, 0);
  k.cover(-2.8, 0);
  for (const [x, z] of [[-9, -9], [9, -9], [9, 9], [-9, 9]] as const) {
    k.cylinder('adobe', x, 0.35, z, 1.5, 0.7, STONE[0] as string, { sides: 8, solid: 'concrete' });
    tree(k, x, z, 1.7, k.random() < 0.4);
    k.cover(x, z);
  }
  k.prop('planter', 0, 0.12, -8.5, 0, true);
  k.prop('planter', 0, 0.12, 8.5, 0, true);
  k.prop('jar', 6.5, 0.12, 0.5);
  k.prop('jar', 7.1, 0.12, -0.3);
  for (const [x, z] of [[-6, -13], [6, 13]] as const) lamp(k, x, z);
}

/** Barracks round a yard: three ways out, a roof over the place where the team comes in. */
function base(k: Kit, side: 0 | 1): void {
  const wash = STONE[0] as string;
  const team = side === 0 ? '#22a3a0' : '#e8711a';
  house(k, { x0: -16, x1: 16, z0: 9, z1: 16, faces: ['path', null, null, null] }, { floors: 1, roof: 'gable' });
  for (const s of [-1, 1]) {
    const [x0, x1] = s < 0 ? [-16, -9.6] : [9.6, 16];
    const f = (n: Face, so: Face): [Face, Face, Face, Face] => [n, s < 0 ? 'path' : null, so, s < 0 ? null : 'path'];
    house(k, { x0, x1, z0: -16, z1: -2, faces: f('road', 'path') }, { floors: 1, roof: 'gable' });
    house(k, { x0, x1, z0: 2, z1: 9, faces: f('path', null) }, { floors: 1, roof: 'gable', quiet: true });
    // Front wall with a wide arch.
    k.box('adobe', s * 7.1, 2.6, -15.4, 5, 5.2, 1.1, wash, { solid: 'concrete' });
    k.box('concrete', s * 7.1, 5.3, -15.4, 5.2, 0.3, 1.4, COPING);
    k.box('cloth', s * 7.1, 3.1, -16.02, 1.7, 3.4, 0.04, team);
    k.box('cloth', s * 3.2, 1.75, -7.42, 1.4, 2.1, 0.04, team);
    k.prop('crate', s * 7.8, 0, -11.5, s * 0.3, true);
    k.prop('barrier', s * 6.4, 0, 0.6, 0.1 * s, true);
    k.prop('jar', s * 8.7, 0, 3.6);
    lamp(k, s * 5.6, -12.6);
  }
  k.box('adobe', 0, 6, -15.4, 19.2, 1.5, 1.1, wash, { solid: 'concrete' });
  k.box('concrete', 0, 6.85, -15.4, 19.4, 0.24, 1.4, COPING);
  k.hook(-4, 6.7, -15.9);
  k.hook(4, 6.7, -15.9);
  k.sign(side === 0 ? ['EAGLES'] : ['CROCS'], 0, 6.05, -16.05, 5.4, 1.1, Math.PI, '#efe4c8', side === 0 ? '#0f6f6c' : '#a8440c');
  // Screen wall: nobody shoots from the street into the yard.
  k.box('adobe', 0, 1.7, -7, 9.6, 3.4, 0.8, wash, { solid: 'concrete' });
  k.box('concrete', 0, 3.46, -7, 9.8, 0.2, 1.1, COPING);
  k.cover(0, -7);
  // Gallery.
  k.box('wood', 0, 4.1, 6.4, 19.2, 0.3, 5.2, '#7a5a3c', { solid: 'wood' });
  k.box('tile', 0, 4.36, 6.4, 19.2, 0.22, 5.4, TILE[0] as string);
  for (let x = -9.3; x <= 9.4; x += 3.72) k.box('adobe', x, 2, 4.1, 0.55, 4, 0.55, COPING, { solid: 'concrete' });
  for (const x of [-6, 0, 6]) k.box('glow#nocast', x, 3.8, 6.4, 0.5, 0.08, 0.5, '#ffd79a');
  for (const x of [-8, -5.7, -3.4, -1.1, 1.1, 3.4, 5.7, 8]) k.spawn(side, x, 6.4);
  k.light(0, 3.2, 5.6, '#ffc27a', 60, 16);
}

/** Stone gate and rampart with a grass top. Two cells wide, centred on the line between them. */
function landmark(k: Kit): void {
  const H = 8;
  const T = 7;
  const stone = '#e2d6bd';
  const gx = -16;
  const px = 16;
  const wall = (x0: number, x1: number): void => k.box('adobe', (x0 + x1) / 2, H / 2, 0, x1 - x0, H, T * 2, stone, { solid: 'concrete' });
  wall(-32, gx - 3.5);
  wall(gx + 3.5, px - 2);
  wall(px + 2, 32);
  // Vaults: thin courses that close in as they rise.
  const vault = (x: number, half: number, spring: number): void => {
    const n = 9;
    for (let i = 0; i < n; i++) {
      const y0 = (i / n) * half;
      const open = Math.sqrt(Math.max(0, half * half - ((i + 0.6) / n * half) ** 2));
      const t = half - open;
      for (const s of [-1, 1]) if (t > 0.03) k.box('adobe', x + s * (half - t / 2), spring + y0 + half / n / 2, 0, t, half / n, T * 2, stone, { solid: 'concrete' });
    }
    const crown = spring + half;
    k.box('adobe', x, (crown + H) / 2, 0, half * 2, H - crown, T * 2, stone, { solid: 'concrete' });
    for (const f of [-1, 1]) {
      const blocks = half > 3 ? 13 : 9;
      for (let i = 0; i < blocks; i++) {
        const a = ((i + 0.5) / blocks) * Math.PI;
        k.box('concrete', x + Math.cos(a) * (half + 0.3), spring + Math.sin(a) * (half + 0.3), f * (T + 0.08), 0.72, (Math.PI * (half + 0.3)) / blocks - 0.05, 0.4, i === (blocks - 1) / 2 ? '#efe5cf' : COPING, { rz: a });
      }
      for (const s of [-1, 1]) k.box('concrete', x + s * (half + 0.3), spring / 2, f * (T + 0.08), 0.72, spring, 0.4, COPING);
    }
  };
  vault(gx, 3.5, 2.6);
  vault(px, 2, 1.7);
  k.light(gx, 4.6, 0, '#ffb765', 70, 18);
  k.box('glow#nocast', gx, 5.6, 0, 0.4, 0.5, 0.4, '#ffcf86');
  k.box('glow#nocast', px, 3.3, 0, 0.3, 0.3, 0.3, '#ffcf86');
  k.box('grass', 0, H + 0.03, 0, 64, 0.1, T * 2 - 1.6, '#ffffff', { solid: 'concrete' });
  // String course, parapets and merlons, with a gap at the head of each ramp.
  for (const f of [-1, 1]) {
    k.box('concrete', 0, H - 0.5, f * (T + 0.1), 64, 0.4, 0.45, COPING);
    const gap = f < 0 ? [8, 10.8] : [-10.8, -8];
    for (const [a, b] of [[-32, gap[0]], [gap[1], 32]] as [number, number][]) k.box('adobe', (a + b) / 2, H + 0.4, f * (T - 0.45), b - a, 0.8, 0.9, stone, { solid: 'concrete' });
    for (let x = -30.8; x < 31; x += 2.8) {
      if (x > (gap[0] as number) - 0.9 && x < (gap[1] as number) + 0.9) continue;
      k.box('adobe', x, H + 1.15, f * (T - 0.45), 1.5, 0.75, 0.9, stone, { solid: 'concrete' });
      k.box('concrete', x, H + 1.56, f * (T - 0.45), 1.6, 0.1, 1, COPING);
    }
    // Carved front over the road gate.
    k.box('concrete', gx, H + 1.6, f * (T + 0.1), 10.6, 3.2, 1.3, '#e8decb', { solid: 'concrete' });
    k.box('concrete', gx, H + 3.3, f * (T + 0.1), 11.4, 0.3, 1.7, COPING);
    k.prism('concrete', gx, H + 4.3, f * (T + 0.1), 1.3, 1.8, 9, '#e8decb', Math.PI / 2);
    for (const s of [-1, 1]) {
      for (const o of [4.75, 5.55]) {
        k.cylinder('concrete', gx + s * o, H / 2 + 0.3, f * (T + 0.35), 0.32, H - 0.6, '#ede4d2', { sides: 14, top: 0.27 });
      }
      k.box('concrete', gx + s * 5.15, 0.4, f * (T + 0.4), 1.7, 0.8, 1, COPING, { solid: 'concrete' });
      k.box('concrete', gx + s * 5.15, H - 0.05, f * (T + 0.35), 1.7, 0.4, 0.9, COPING);
      k.dome('concrete', gx + s * 5, H + 3.45, f * (T + 0.1), 0.4, 1, COPING);
      k.hook(gx + s * 5.4, H + 3.2, f * (T + 0.8));
    }
    k.cylinder('concrete', gx, H + 1.7, f * (T + 0.8), 0.95, 0.24, COPING, { sides: 24, rx: Math.PI / 2 });
    k.cylinder('concrete', gx, H + 1.7, f * (T + 0.9), 0.62, 0.24, '#c9b48c', { sides: 8, rx: Math.PI / 2 });
    // Ramp up the back of the wall.
    const run = 16;
    const pitch = Math.atan2(H, run);
    const z = f * (T + 1.6);
    for (let i = 0; i < 8; i++) {
      const top = (H * i) / 8;
      if (top > 0.2) k.box('adobe', -f * (-run / 2 + i * 2 + 1), top / 2, z, 2, top, 3.2, stone, { solid: 'concrete' });
    }
    k.box('paver', 0, H / 2 - 0.13, z, Math.hypot(H, run), 0.3, 3.2, '#e8dcc6', { solid: 'concrete', rz: -f * pitch });
    k.box('adobe', 0, H / 2 + 0.35, z + f * 1.45, Math.hypot(H, run), 0.9, 0.3, stone, { solid: 'concrete', rz: -f * pitch });
    k.box('adobe', -f * 9.4, H / 2, z, 2.8, H, 3.2, stone, { solid: 'concrete' });
    // Cannon.
    for (const x of [-4, 24]) {
      k.cylinder('steel', x, H + 0.95, f * (T - 1.9), 0.24, 2.6, '#3a3d3c', { sides: 14, top: 0.17, rx: f * (Math.PI / 2 - 0.06), solid: 'metal' });
      for (const s of [-1, 1]) k.cylinder('wood', x + s * 0.42, H + 0.45, f * (T - 2.4), 0.42, 0.14, WOOD, { sides: 14, rz: Math.PI / 2 });
      k.box('wood', x, H + 0.55, f * (T - 2.5), 0.7, 0.4, 1.5, WOOD, { solid: 'wood' });
    }
    k.perch(-26, H + 0.15, f * (T - 1.6));
    k.perch(27, H + 0.15, f * (T - 1.6));
    k.perch(0, H + 0.15, f * (T - 1.6));
    k.prop('planter', gx - f * 2, 0, f * 12.6, 0, true);
    k.prop('barrier', px + f * 3.6, 0, f * 12.4, 0.2, true);
  }
  // Sentry boxes at the corners.
  for (const [x, z] of [[-30.6, -6.2], [30.6, -6.2], [30.6, 6.2], [-30.6, 6.2]] as const) {
    k.cylinder('adobe', x, H + 1.6, z, 1.15, 3.2, stone, { sides: 14, solid: 'concrete' });
    k.cylinder('concrete', x, H + 3.25, z, 1.4, 0.24, COPING, { sides: 20 });
    k.dome('concrete', x, H + 3.35, z, 1.25, 1.35, '#d8c9ab');
    k.box('darkGlass', x, H + 1.9, z + Math.sign(z) * 1.14, 0.35, 0.8, 0.06, '#ffffff');
    k.hook(x, H + 3.2, z + Math.sign(z) * 1.1);
  }
  for (const x of [-8, 8]) k.hook(x, H + 1.2, x < 0 ? -6.9 : 6.9);
}

// ------------------------------------------------------------------ what stands in the streets

interface Arm { x: number; z: number; /** Unit vector from the middle of the cell outwards. */ dx: number; dz: number; busy: boolean }

function dress(k: Kit, layout: Layout): void {
  const arms: Arm[] = [];
  for (const cell of layout.cells) {
    if (cell.module === 'gate' || cell.module === 'base') continue;
    cell.sides.forEach((s, i) => {
      if (s !== 'road') return;
      const [dx, dz] = [[0, -1], [1, 0], [0, 1], [-1, 0]][i] as [number, number];
      arms.push({ x: centre(cell.c), z: centre(cell.r), dx, dz, busy: ['crossing', 'crossing-monument', 'tee-well'].includes(cell.module) });
    });
  }
  k.shuffle(arms);
  k.at(0, 0);
  const wheels = arms.slice(0, 7);
  arms.forEach((arm, i) => {
    const place = (along: number, side: number): [number, number] => [arm.x + arm.dx * along - arm.dz * side, arm.z + arm.dz * along + arm.dx * side];
    const yaw = Math.atan2(arm.dx, arm.dz);
    const first = k.random() < 0.5 ? -1 : 1;
    const parked = wheels.includes(arm);
    for (const side of [first, -first]) {
      const along = k.range(7.5, 11.5);
      const [x, z] = place(along, side * (parked && side === first ? 4.2 : 4.9));
      if (parked && side === first) { k.vehicle(i === 1 || i === 3 ? 'supply_truck' : i < 4 ? 'jeepney' : 'tricycle', x, z, yaw + (k.random() < 0.5 ? Math.PI : 0) + k.range(-0.06, 0.06), i); continue; }
      const kind = k.pick(['barrier', 'barrier', 'planter', 'kalesa', 'stall', 'crate', 'genset']);
      const turn = kind === 'barrier' || kind === 'planter' ? yaw + k.range(-0.25, 0.25) : kind === 'stall' ? yaw + (side * Math.PI) / 2 : yaw + k.range(-0.3, 0.3);
      if (kind === 'genset') k.vehicle('genset', x, z, turn, i);
      else k.prop(kind, x, 0, z, turn, true);
      if (kind === 'crate') k.prop('crate', x, 1.2, z, turn + 0.4);
      if (kind === 'stall') { const p = place(along + 2.1, side * 5.2); k.prop('lpg', p[0], 0, p[1]); }
      if (kind === 'planter' || k.random() < 0.3) { const p = place(along - 2.2, side * 5.4); k.prop('jar', p[0], 0, p[1]); }
    }
    // Something overhead on most stretches.
    if (k.random() < 0.7) {
      const along = k.range(6, 14);
      const [ax, az] = place(along, -7.4);
      const [bx, bz] = place(along + k.range(-1.5, 1.5), 7.4);
      const kind = k.pick(['fiesta', 'fiesta', 'lanterns'] as const);
      k.wire([ax, k.range(6.6, 7.4), az], [bx, k.range(6.6, 7.4), bz], 1.2, kind);
    }
    const post = place(13.6, first * 6.7);
    lamp(k, post[0], post[1]);
  });
}

/** The city wall goes all the way round, and the new city stands behind it in the haze. */
function edge(k: Kit): void {
  k.at(0, 0);
  k.box('cobble', 0, -0.5, 0, 190, 1, 190, '#ffffff', { solid: 'concrete' });
  const stone = '#d9ccb2';
  for (let q = 0; q < 4; q++) {
    k.at(0, 0, q);
    k.box('adobe', 0, 4.6, -84.5, 178, 9.2, 9, stone, { solid: 'concrete' });
    k.box('concrete', 0, 8.6, -79.92, 178, 0.4, 0.5, COPING);
    k.box('grass', 0, 9.25, -85, 178, 0.12, 7, '#ffffff');
    for (let x = -79; x < 80; x += 3) k.box('adobe', x, 9.9, -80.5, 1.6, 1.4, 0.9, stone);
    k.box('adobe', 0, 9.5, -80.5, 160, 0.7, 0.9, stone);
    k.cylinder('adobe', 81.5, 10.6, -81.5, 1.5, 3.6, stone, { sides: 14 });
    k.dome('concrete', 81.5, 12.4, -81.5, 1.7, 1.7, '#d8c9ab');
    k.box('grass#nocast', 0, -0.8, -170, 700, 1, 160, '#d8e0c0');
    for (let i = 0; i < 16; i++) {
      const x = k.range(-230, 230);
      const z = -k.range(150, 290);
      const h = q === 3 ? k.range(10, 26) : k.range(16, 40) + k.random() ** 2 * 70;
      const w = k.range(13, 26);
      k.box(`facade${k.pick([0, 0, 1])}#nocast`, x, h / 2, z, w, h, k.range(12, 24), k.pick(['#c9cdd0', '#b9bcc4', '#d6d2c8']));
      k.box('concrete#nocast', x + w * 0.1, h + 1, z, w * 0.35, 3, 6, '#aaa498');
    }
    for (let i = 0; i < 12; i++) {
      const x = k.range(-95, 95);
      const z = -k.range(93, 108);
      k.cylinder('wood#nocast', x, 5, z, 0.3, 12, '#7d6a52', { sides: 7, top: 0.2 });
      k.leaves(x, 12, z, 3.6, 2.2, 90, k.pick(GREEN));
    }
  }
}

export function assemble(k: Kit, layout: Layout): void {
  edge(k);
  const left = Math.min(layout.gate, layout.postern);
  k.at((centre(left) + centre(left + 1)) / 2, 0, layout.gate === left ? 0 : 2);
  landmark(k);
  for (const cell of layout.cells) {
    k.at(centre(cell.c), centre(cell.r));
    if (cell.module === 'gate' || cell.module === 'postern') continue;
    if (cell.module === 'base') {
      const side = cell.r > 2 ? 0 : 1;
      k.at(centre(cell.c), centre(cell.r), side === 0 ? 0 : 2);
      base(k, side);
    } else if (cell.module === 'plaza') plaza(k, cell);
    else street(k, cell);
  }
  dress(k, layout);
}

export const LOOKS: Look[] = [
  {
    id: 'late-gold', name: 'Late gold',
    sun: { direction: towards(262, 15), color: '#ffc184', power: 5.6 },
    sky: {
      zenith: [0.13, 0.25, 0.46], mid: [0.52, 0.47, 0.47], low: [1.25, 0.72, 0.34], far: [0.5, 0.45, 0.5], glow: [1, 0.62, 0.28],
      cloudLit: [1.75, 1.12, 0.66], cloudDark: [0.36, 0.33, 0.42], cover: 0.45, volume: true,
    },
    fill: { sky: '#a9bfe6', ground: '#8a6a4a', power: 0.85 },
    air: { density: 0.0085, ambient: [0.24, 0.21, 0.2], sun: 2.6, far: '#d0a27c', farDensity: 0.0016 },
    wet: 0.35, environment: 0.62,
    grade: { gain: [1.05, 1, 0.94], lift: [-0.004, 0.002, 0.007], saturation: 1.04, contrast: 1.08 },
  },
  {
    id: 'after-rain', name: 'After rain',
    sun: { direction: towards(235, 32), color: '#fff0d8', power: 4.4 },
    sky: {
      zenith: [0.17, 0.31, 0.5], mid: [0.5, 0.6, 0.7], low: [0.98, 0.93, 0.84], far: [0.58, 0.65, 0.72], glow: [0.5, 0.44, 0.34],
      cloudLit: [1.5, 1.42, 1.32], cloudDark: [0.36, 0.42, 0.5], cover: 0.62, volume: true,
    },
    fill: { sky: '#c3d4ea', ground: '#7d7466', power: 1.0 },
    air: { density: 0.0042, ambient: [0.24, 0.28, 0.32], sun: 1.1, far: '#a9b8c2', farDensity: 0.002 },
    wet: 1, environment: 0.75,
    grade: { gain: [0.99, 1, 1.02], lift: [0, 0.002, 0.005], saturation: 1.1, contrast: 1.12 },
  },
];
