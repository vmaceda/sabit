/** Cells across and along, and their size in metres. */
export const CELLS = 5;
export const CELL = 32;

/** What meets at the edge between two cells. Two cells may only touch where these are the same. */
export type Socket = 'road' | 'path' | 'water' | 'wall' | 'deck';
/** North, east, south, west. North is -z. */
export type Sides = [Socket, Socket, Socket, Socket];
export const STEP = [[0, -1], [1, 0], [0, 1], [-1, 0]] as const;

export interface ModuleSpec {
  name: string;
  /** Row of the module table it belongs to. */
  role: 'landmark' | 'base' | 'road' | 'dense' | 'plaza' | 'high';
  /** Whether it can be built with these sockets. */
  fits: (sides: Sides) => boolean;
  weight: number;
}

export interface Cell {
  c: number;
  r: number;
  module: string;
  sides: Sides;
}

export interface Layout {
  cells: Cell[];
  /** Column of the landmark's road half, column of its path half. */
  gate: number;
  postern: number;
  baseA: number;
  baseB: number;
}

export function shuffle<T>(list: T[], random: () => number): T[] {
  for (let i = list.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [list[i], list[j]] = [list[j] as T, list[i] as T];
  }
  return list;
}

export const centre = (i: number): number => (i - (CELLS - 1) / 2) * CELL;
const inside = (c: number, r: number): boolean => c >= 0 && r >= 0 && c < CELLS && r < CELLS;
const opposite = (side: number): number => (side + 2) % 4;

/**
 * Lays out one stage: landmark across the middle, a base at each end, a road spine between them,
 * a road round one flank, and lanes through whatever is left. Same random numbers, same stage.
 */
export function layOut(random: () => number, modules: readonly ModuleSpec[]): Layout {
  const int = (lo: number, hi: number): number => lo + Math.floor(random() * (hi - lo + 1));
  const left = int(1, 2);
  const flip = random() < 0.5;
  const gate = flip ? left + 1 : left;
  const postern = flip ? left : left + 1;
  // Both bases are equally far from the gate, either on the same side of it or across from each other.
  const reach = [1, 2, 3].filter((a) => 2 * gate - a >= 1 && 2 * gate - a <= 3);
  const baseA = reach[int(0, reach.length - 1)] as number;
  const baseB = random() < 0.5 ? baseA : 2 * gate - baseA;

  const at = (c: number, r: number): number => r * CELLS + c;
  const sides: (Socket | null)[][] = Array.from({ length: CELLS * CELLS }, () => [null, null, null, null]);
  const set = (c: number, r: number, side: number, s: Socket, force = false): void => {
    const cell = sides[at(c, r)] as (Socket | null)[];
    if (cell[side] !== null && !force) return;
    cell[side] = s;
    const [dc, dr] = STEP[side] as readonly [number, number];
    if (inside(c + dc, r + dr)) (sides[at(c + dc, r + dr)] as (Socket | null)[])[opposite(side)] = s;
  };
  for (let i = 0; i < CELLS; i++) {
    set(i, 0, 0, 'wall');
    set(i, CELLS - 1, 2, 'wall');
    set(0, i, 3, 'wall');
    set(CELLS - 1, i, 1, 'wall');
  }
  // Landmark.
  for (const s of [0, 2]) {
    set(gate, 2, s, 'road');
    set(postern, 2, s, 'path');
  }
  set(left, 2, 3, 'wall');
  set(left, 2, 1, 'path');
  set(left + 1, 2, 1, 'wall');
  // Bases: a road out of the front, lanes to both sides.
  for (const [c, r, front] of [[baseA, 4, 0], [baseB, 0, 2]] as const) {
    set(c, r, front, 'road');
    set(c, r, 1, 'path');
    set(c, r, 3, 'path');
  }
  const along = (r: number, from: number, to: number): void => {
    for (let c = Math.min(from, to); c < Math.max(from, to); c++) set(c, r, 1, 'road');
  };
  // Spine, then a road round one flank of the landmark.
  along(3, baseA, gate);
  along(1, baseB, gate);
  const west = left === 1 ? [0] : [0, 1];
  const east = left === 1 ? [3, 4] : [4];
  const flank = random() < 0.5 ? west : east;
  const f = flank[int(0, flank.length - 1)] as number;
  along(3, gate, f);
  along(1, gate, f);
  set(f, 2, 0, 'road');
  set(f, 2, 2, 'road');
  // Lanes elsewhere.
  for (let r = 0; r < CELLS; r++) {
    for (let c = 0; c < CELLS; c++) {
      for (const s of [1, 2]) set(c, r, s, random() < 0.68 ? 'path' : 'wall');
    }
  }
  // Nobody runs into a dead end: every cell has at least two ways out.
  for (let r = 0; r < CELLS; r++) {
    for (let c = 0; c < CELLS; c++) {
      const cell = sides[at(c, r)] as Socket[];
      const order = shuffle([0, 1, 2, 3], random);
      for (const s of order) {
        if (cell.filter((v) => v !== 'wall').length >= 2) break;
        const [dc, dr] = STEP[s] as readonly [number, number];
        const landmark = r + dr === 2 && (c + dc === left || c + dc === left + 1);
        if (cell[s] === 'wall' && inside(c + dc, r + dr) && !landmark) set(c, r, s, 'path', true);
      }
    }
  }

  const cells: Cell[] = [];
  const used = new Map<string, number>();
  const spec = (name: string): ModuleSpec => modules.find((m) => m.name === name) as ModuleSpec;
  for (let r = 0; r < CELLS; r++) {
    for (let c = 0; c < CELLS; c++) {
      const s = sides[at(c, r)] as Sides;
      let module: string;
      if (r === 2 && c === gate) module = 'gate';
      else if (r === 2 && c === postern) module = 'postern';
      else if ((r === 4 && c === baseA) || (r === 0 && c === baseB)) module = 'base';
      else {
        const options = modules.filter((m) => m.role !== 'landmark' && m.role !== 'base' && m.fits(s));
        // Every use makes a module less likely to come up again.
        const weights = options.map((m) => m.weight / (1 + 2 * (used.get(m.name) ?? 0)));
        let roll = random() * weights.reduce((a, b) => a + b, 0);
        module = (options[weights.findIndex((w) => (roll -= w) <= 0)] ?? options[options.length - 1] as ModuleSpec).name;
      }
      used.set(module, (used.get(module) ?? 0) + 1);
      cells.push({ c, r, module, sides: s });
    }
  }
  // A walkway above the street, always: the flank road is straight there.
  if (!cells.some((k) => spec(k.module).role === 'high')) (cells[at(f, 2)] as Cell).module = (modules.find((m) => m.role === 'high') as ModuleSpec).name;
  return { cells, gate, postern, baseA, baseB };
}

/** Lists every place where neighbours disagree or an edge of the stage is left open. Empty when the layout is sound. */
export function mismatches(cells: readonly Cell[], modules: readonly ModuleSpec[]): string[] {
  const out: string[] = [];
  const find = (c: number, r: number): Cell | undefined => cells.find((k) => k.c === c && k.r === r);
  for (const k of cells) {
    if (!modules.find((m) => m.name === k.module)?.fits(k.sides)) out.push(`${k.module} at ${k.c},${k.r} cannot have ${k.sides.join(' ')}`);
    k.sides.forEach((s, i) => {
      const [dc, dr] = STEP[i] as readonly [number, number];
      const n = find(k.c + dc, k.r + dr);
      if (!n && s !== 'wall') out.push(`${k.c},${k.r} opens onto the edge of the stage`);
      if (n && n.sides[opposite(i)] !== s) out.push(`${k.c},${k.r} has ${s} where ${n.c},${n.r} has ${n.sides[opposite(i)]}`);
    });
  }
  return out;
}

/** Most routes between the bases that share no cell on the way. */
export function separateRoutes(layout: Layout): number {
  const { cells } = layout;
  const N = CELLS * CELLS;
  const S = 4 * CELLS + layout.baseA;
  const T = layout.baseB;
  // Each cell is split into an entrance (i) and an exit (i + N) joined by a link of capacity one.
  const cap = new Map<number, number>();
  const key = (a: number, b: number): number => a * 100 + b;
  const links: number[][] = Array.from({ length: 2 * N }, () => []);
  const link = (a: number, b: number, n: number): void => {
    cap.set(key(a, b), n);
    if (!cap.has(key(b, a))) cap.set(key(b, a), 0);
    links[a]?.push(b);
    links[b]?.push(a);
  };
  cells.forEach((k, i) => {
    link(i, i + N, i === S || i === T ? 9 : 1);
    k.sides.forEach((s, side) => {
      const [dc, dr] = STEP[side] as readonly [number, number];
      if (s !== 'wall' && inside(k.c + dc, k.r + dr)) link(i + N, (k.r + dr) * CELLS + k.c + dc, 1);
    });
  });
  for (let flow = 0; ; flow++) {
    const from = new Map<number, number>([[S, -1]]);
    const queue = [S];
    for (let i = 0; i < queue.length && !from.has(T + N); i++) {
      const a = queue[i] as number;
      for (const b of links[a] as number[]) if (!from.has(b) && (cap.get(key(a, b)) ?? 0) > 0) { from.set(b, a); queue.push(b); }
    }
    if (!from.has(T + N)) return flow;
    for (let b = T + N; b !== S; b = from.get(b) as number) {
      const a = from.get(b) as number;
      cap.set(key(a, b), (cap.get(key(a, b)) ?? 0) - 1);
      cap.set(key(b, a), (cap.get(key(b, a)) ?? 0) + 1);
    }
  }
}
