/** What is left in the air when a building is taken out of the map: eaves, signs, brackets and roof things that reached past it. */

export interface Box { min: readonly number[]; max: readonly number[] }
/** Triangles of the map, wherever they come from. */
export interface Soup { array: ArrayLike<number>; stride: number; index: ArrayLike<number> | null; count: number }
/** Something solid. `near` tells whether a point lies on it, give or take a few centimetres. */
export interface Solid extends Box { stands: boolean; near: (x: number, y: number, z: number) => boolean }
export interface Hanging {
  /** For each soup, where the triangles that come down start in its index. */
  triangles: number[][];
  /** The solids that come down. */
  solids: number[];
}

/** How far around a building is looked, to the sides and up, m. */
const AROUND = 7;
const ABOVE = 32;
const GROUND = 0.3;
const TOUCH = 0.07;
/** The cut is taken this much narrower, so what ends exactly at it counts as in it. */
const EDGE = 0.02;
/** What is mostly part of the building goes with it, if it reaches out no further than this. */
const LIP = 1.6;
/** Anything that was cut and reaches out no further than this is only a splinter, whoever it belonged to. */
const SPLINTER = 0.42;
/** Points looked at on each triangle: corners, middles of the sides, and the middle. */
const SPOTS = [[1, 0, 0], [0, 1, 0], [0, 0, 1], [0.5, 0.5, 0], [0, 0.5, 0.5], [0.5, 0, 0.5], [1 / 3, 1 / 3, 1 / 3]] as const;

interface Piece {
  tris: number[];
  /** Points of it that will still be seen. */
  spots: number[];
  min: number[];
  max: number[];
  /** Reaches into the cut. */
  cut: boolean;
  held: boolean;
  own: boolean;
  /** Lies close along the cut. */
  thin: boolean;
  on: number[];
}

const meet = (a: Box, b: Box, room: number): boolean => {
  for (let k = 0; k < 3; k++) if (!((a.min[k] as number) < (b.max[k] as number) + room && (a.max[k] as number) > (b.min[k] as number) - room)) return false;
  return true;
};

class Sets {
  readonly of: number[] = [];
  add(): number { return this.of.push(this.of.length) - 1; }
  find(i: number): number {
    while (this.of[i] !== i) i = this.of[i] = this.of[this.of[i] as number] as number;
    return i;
  }
  join(a: number, b: number): void { this.of[this.find(a)] = this.find(b); }
}

/**
 * Works a little at a time: every `next` is a small step. `gone` are the boxes cut out before this one.
 * Something stays if it stands on the ground, goes on far outside, or touches something that stays.
 */
export function* findHanging(soups: readonly Soup[], cut: Box, gone: readonly Box[], solids: readonly Solid[]): Generator<void, Hanging> {
  const room: Box = { min: [cut.min[0] as number - AROUND, -99, cut.min[2] as number - AROUND], max: [cut.max[0] as number + AROUND, cut.max[1] as number + ABOVE, cut.max[2] as number + AROUND] };
  const [x0, y0, z0, x1, y1, z1] = [...cut.min.map((v) => v + EDGE), ...cut.max.map((v) => v - EDGE)] as [number, number, number, number, number, number];
  const inCut = (x: number, y: number, z: number): boolean => x > x0 && x < x1 && y > y0 && y < y1 && z > z0 && z < z1;
  const before = gone.filter((g) => meet(g, room, 0));
  const unseen = (x: number, y: number, z: number): boolean => inCut(x, y, z) || before.some((g) => x > (g.min[0] as number) && x < (g.max[0] as number) && y > (g.min[1] as number) && y < (g.max[1] as number) && z > (g.min[2] as number) && z < (g.max[2] as number));

  // Triangles that share a corner belong together. Once over whole things, once over what will be left of them.
  const tris: { soup: number; t: number; p: number[]; whole: number; rest: number }[] = [];
  const [whole, rest] = [new Sets(), new Sets()];
  const [wholeAt, restAt] = [new Map<number, number>(), new Map<number, number>()];
  const key = (x: number, y: number, z: number): number => ((Math.round(x * 250) + 50000) * 100000 + Math.round(y * 250) + 25000) * 100000 + Math.round(z * 250) + 50000;
  const weld = (sets: Sets, at: Map<number, number>, id: number, k: number): void => {
    const other = at.get(k);
    if (other === undefined) at.set(k, id); else sets.join(id, other);
  };
  let work = 0;
  const [left, , back] = room.min as [number, number, number];
  const [right, top, front] = room.max as [number, number, number];
  for (const [s, soup] of soups.entries()) {
    const { array: a, stride, index } = soup;
    for (let t = 0; t < soup.count; t += 3) {
      if (++work > 6000) { work = 0; yield; }
      // Most of a map is somewhere else: this has to be quick.
      const i = (index ? index[t] as number : t) * stride;
      const ax = a[i] as number;
      const az = a[i + 2] as number;
      const j = (index ? index[t + 1] as number : t + 1) * stride;
      const bx = a[j] as number;
      const bz = a[j + 2] as number;
      const k = (index ? index[t + 2] as number : t + 2) * stride;
      const cx = a[k] as number;
      const cz = a[k + 2] as number;
      if ((ax < left && bx < left && cx < left) || (ax > right && bx > right && cx > right) || (az < back && bz < back && cz < back) || (az > front && bz > front && cz > front) || i === j) continue;
      const p = [ax, a[i + 1] as number, az, bx, a[j + 1] as number, bz, cx, a[k + 1] as number, cz];
      if (Math.min(p[1] as number, p[4] as number, p[7] as number) > top) continue;
      const tri = { soup: s, t, p, whole: whole.add(), rest: -1 };
      let all = true;
      for (let c = 0; c < 9; c += 3) {
        weld(whole, wholeAt, tri.whole, key(p[c] as number, p[c + 1] as number, p[c + 2] as number));
        if (!unseen(p[c] as number, p[c + 1] as number, p[c + 2] as number)) all = false;
      }
      // Cut off at both ends there can still be a middle.
      if (all && before.length) all = SPOTS.every((w) => unseen(...([0, 1, 2].map((c) => (p[c] as number) * w[0] + (p[c + 3] as number) * w[1] + (p[c + 6] as number) * w[2]) as [number, number, number])));
      if (!all) {
        tri.rest = rest.add();
        for (let c = 0; c < 9; c += 3) if (!unseen(p[c] as number, p[c + 1] as number, p[c + 2] as number)) weld(rest, restAt, tri.rest, key(p[c] as number, p[c + 1] as number, p[c + 2] as number));
      }
      tris.push(tri);
      work += 12;
    }
  }

  // How much of each whole thing is the building's.
  const share = new Map<number, [number, number]>();
  const pieces = new Map<number, Piece>();
  for (const [n, tri] of tris.entries()) {
    if (n % 1500 === 0) yield;
    const { p } = tri;
    const at = (w: readonly [number, number, number], k: number): number => (p[k] as number) * w[0] + (p[k + 3] as number) * w[1] + (p[k + 6] as number) * w[2];
    const [ux, uy, uz, vx, vy, vz] = [3, 4, 5, 6, 7, 8].map((k) => (p[k] as number) - (p[k % 3] as number)) as [number, number, number, number, number, number];
    const area = Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx);
    const w = whole.find(tri.whole);
    let of = share.get(w);
    if (!of) share.set(w, of = [0, 0]);
    of[1] += area;
    let piece: Piece | undefined;
    if (tri.rest >= 0) {
      const r = rest.find(tri.rest);
      piece = pieces.get(r);
      if (!piece) pieces.set(r, piece = { tris: [], spots: [], min: [1e9, 1e9, 1e9], max: [-1e9, -1e9, -1e9], cut: false, held: false, own: false, thin: false, on: [] });
      piece.tris.push(n);
      for (let c = 0; c < 9; c += 3) if (!meet({ min: p.slice(c, c + 3), max: p.slice(c, c + 3) }, room, 0)) piece.held = true;
    }
    for (const spot of SPOTS) {
      const q = [at(spot, 0), at(spot, 1), at(spot, 2)] as const;
      const hit = inCut(...q);
      if (hit) of[0] += area / SPOTS.length;
      if (!piece) continue;
      if (hit) piece.cut = true;
      else if (!unseen(...q)) {
        piece.spots.push(...q);
        if (q[1] < GROUND) piece.held = true;
        for (let k = 0; k < 3; k++) { piece.min[k] = Math.min(piece.min[k] as number, q[k] as number); piece.max[k] = Math.max(piece.max[k] as number, q[k] as number); }
      }
    }
  }
  const list = [...pieces.values()];
  for (const p of list) {
    const [mine, all] = share.get(whole.find((tris[p.tris[0] as number] as { whole: number }).whole)) as [number, number];
    const within = (out: number): boolean => [0, 2].every((k) => (p.min[k] as number) > (cut.min[k] as number) - out && (p.max[k] as number) < (cut.max[k] as number) + out);
    p.thin = within(SPLINTER);
    // Its own outer walls stand right at the cut, as thin as paper: they go too, though they reach the ground. Pavements stay.
    const sheet = mine > all * 0.5 && p.thin && (p.max[1] as number) > GROUND + 0.1;
    p.own = sheet || (!p.held && ((mine > all * 0.5 && within(LIP)) || (p.cut && p.thin)));
  }
  yield;

  // What each piece touches, and from there everything that is held.
  const near = solids.map((s, i) => [s, i] as const).filter(([s]) => meet(s, room, 0));
  for (const [n, p] of list.entries()) {
    if (n % 40 === 0) yield;
    if (p.own || p.held) continue;
    for (const [s, i] of near) {
      if (!meet(s, p, TOUCH * 2)) continue;
      for (let k = 0; k < p.spots.length; k += 3) if (s.near(p.spots[k] as number, p.spots[k + 1] as number, p.spots[k + 2] as number)) { p.on.push(i); break; }
    }
  }
  // Around what can still be seen of it: the rest carries nothing any more.
  const box = (n: number): Box => {
    const { p } = tris[n] as { p: number[] };
    const out = { min: [1e9, 1e9, 1e9], max: [-1e9, -1e9, -1e9] };
    for (const w of SPOTS) {
      const q = [0, 1, 2].map((k) => (p[k] as number) * w[0] + (p[k + 3] as number) * w[1] + (p[k + 6] as number) * w[2]) as [number, number, number];
      if (!unseen(...q)) for (let k = 0; k < 3; k++) { out.min[k] = Math.min(out.min[k] as number, q[k] as number); out.max[k] = Math.max(out.max[k] as number, q[k] as number); }
    }
    return out;
  };
  const boxes = new Map<Piece, Box[]>();
  const boxesOf = (p: Piece): Box[] => { let b = boxes.get(p); if (!b) boxes.set(p, b = p.tris.map(box)); return b; };
  const reaches = (a: Piece, b: Piece): boolean => {
    const there = boxesOf(b).filter((t) => meet(t, a, TOUCH));
    const on = (t: Box, k: number): boolean => {
      for (let c = 0; c < 3; c++) { const v = a.spots[k + c] as number; if (v < (t.min[c] as number) - TOUCH || v > (t.max[c] as number) + TOUCH) return false; }
      return true;
    };
    for (let k = 0; there.length && k < a.spots.length; k += 3) if (on(b, k) && there.some((t) => on(t, k))) return true;
    return false;
  };
  const touching = (a: Piece, b: Piece): boolean => meet(a, b, TOUCH) && (reaches(a, b) || reaches(b, a));
  // Boards along the edge of a roof go with the roof, even when they lie against the house next door.
  for (const q = list.filter((p) => p.own); q.length;) {
    yield;
    const o = q.pop() as Piece;
    for (const p of list) if (p.thin && !p.held && !p.own && touching(o, p)) { p.own = true; q.push(p); }
  }
  const stands = solids.map((s) => s.stands);
  const queue: (Piece | number)[] = [...list.filter((p) => p.held), ...near.filter(([s]) => s.stands).map(([, i]) => i)];
  const loose = new Set(list.filter((p) => !p.held && !p.own));
  while (queue.length) {
    yield;
    const q = queue.pop() as Piece | number;
    const solid = typeof q === 'number' ? solids[q] as Solid : null;
    for (const p of loose) {
      if (typeof q === 'number' ? !p.on.includes(q) : !touching(q, p)) continue;
      loose.delete(p);
      p.held = true;
      queue.push(p);
    }
    for (const [s, i] of near) {
      if (stands[i] || !(solid ? meet(s, solid, TOUCH) : (q as Piece).on.includes(i) || resting(q as Piece, s))) continue;
      stands[i] = true;
      queue.push(i);
    }
  }

  // Of all that is not held, only what had to do with the building comes down.
  const down = new Set<Piece>(list.filter((p) => p.own));
  const falls = new Set<number>();
  const next: (Piece | number)[] = [...down];
  const take = (p: Piece): void => { loose.delete(p); down.add(p); next.push(p); };
  const drop = (i: number): void => { falls.add(i); next.push(i); };
  for (const p of [...loose]) if (p.cut || !p.spots.length || meet(p, cut, TOUCH * 2)) take(p);
  for (const [s, i] of near) if (!stands[i] && meet(s, cut, TOUCH * 2)) drop(i);
  while (next.length) {
    yield;
    const q = next.pop() as Piece | number;
    for (const p of [...loose]) if (typeof q === 'number' ? p.on.includes(q) : touching(q, p)) take(p);
    for (const [s, i] of near) if (!stands[i] && !falls.has(i) && (typeof q === 'number' ? meet(s, solids[q] as Solid, TOUCH) : q.on.includes(i))) drop(i);
  }
  const triangles = soups.map((): number[] => []);
  for (const p of down) for (const n of p.tris) { const tri = tris[n] as { soup: number; t: number }; (triangles[tri.soup] as number[]).push(tri.t); }
  return { triangles, solids: [...falls] };
}

function resting(p: Piece, s: Solid): boolean {
  if (!meet(p, s, TOUCH)) return false;
  for (let k = 0; k < p.spots.length; k += 3) if (s.near(p.spots[k] as number, p.spots[k + 1] as number, p.spots[k + 2] as number)) return true;
  return false;
}
