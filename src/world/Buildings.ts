/** An upright box around something solid, in the world. */
export interface Block {
  min: readonly [number, number, number];
  max: readonly [number, number, number];
  /** Pillars and slopes are part of a building but never make one by themselves. */
  plain: boolean;
}

/** A house, tower or shop unit that stands or falls as one. */
export interface Building {
  /** What it takes up, with the balconies, awnings and roof things that hang on it. */
  min: [number, number, number];
  max: [number, number, number];
  /** Its walls alone. */
  core: { min: [number, number, number]; max: [number, number, number] };
  /** Rockets it takes before it comes down. */
  limit: number;
  /** Where another building leans on it: -x, +x, -z, +z. */
  joined: [boolean, boolean, boolean, boolean];
  /** Which blocks go when it goes. */
  blocks: number[];
}

/** What a building takes: never fewer than the first, never more than the last. */
export const HITS = [15, 20] as const;
/** The row of houses that closes a stage starts here. It loses chunks, but it has to stay. */
const RIM = 79;
/** Tanks, sheds and masts on a roof. */
const ROOF = 8;
/** Pavements and floors stay. */
export const FOOT = 0.22;

const size = (b: Pick<Block, 'min' | 'max'>, k: 0 | 1 | 2): number => b.max[k] - b.min[k];
const overlap = (a: Pick<Block, 'min' | 'max'>, b: Pick<Block, 'min' | 'max'>, k: 0 | 1 | 2): number => Math.min(a.max[k], b.max[k]) - Math.max(a.min[k], b.min[k]);

/** Big enough to be the walls of something, and standing up. */
function isCore(b: Block): boolean {
  const [w, h, d] = [size(b, 0), size(b, 1), size(b, 2)];
  return b.plain && h >= 2.2 && Math.min(w, d) >= 2.6 && w * h * d >= 40;
}

/**
 * Finds the buildings among everything solid on a map: big boxes, with whatever big box stands on them. `frames` are buildings without walls,
 * such as one under construction; `out` is how far balconies, awnings and signs reach out of a wall. Every block belongs to one building at most.
 */
export function findBuildings(blocks: readonly Block[], frames: readonly Pick<Block, 'min' | 'max'>[] = [], out0 = 1.5): Building[] {
  const cores = blocks.filter(isCore);
  const groups: Pick<Block, 'min' | 'max'>[][] = frames.map((f) => [f]);
  // From the ground up, so a tower finds the podium it stands on.
  for (const c of [...cores].sort((a, b) => a.min[1] - b.min[1])) {
    const area = size(c, 0) * size(c, 2);
    const under = groups.find((g) => g.some((o) => {
      const [x, z] = [overlap(c, o, 0), overlap(c, o, 2)];
      return x > 0 && z > 0 && x * z > 0.35 * Math.min(area, size(o, 0) * size(o, 2)) && overlap(c, o, 1) > -1.2;
    }));
    if (under) under.push(c);
    else if (c.min[1] < 1.7) groups.push([c]);
  }
  const out = groups.map((g): Building => {
    const min = [0, 1, 2].map((k) => Math.min(...g.map((b) => b.min[k] as number))) as Building['min'];
    const max = [0, 1, 2].map((k) => Math.max(...g.map((b) => b.max[k] as number))) as Building['max'];
    // The same building always takes the same number, whatever the browser.
    const mark = Math.abs(Math.round(min[0] * 7 + min[2] * 13 + max[1] * 5));
    return { min, max, core: { min, max }, limit: HITS[0] + (mark % (HITS[1] - HITS[0] + 1)), joined: [false, false, false, false], blocks: [] };
  }).filter(({ core: c }) => Math.abs((c.min[0] + c.max[0]) / 2) < RIM && Math.abs((c.min[2] + c.max[2]) / 2) < RIM && c.max[1] - c.min[1] >= 2.4);
  for (const b of out) {
    const { min, max } = b.core;
    const reach = (k: 0 | 2, dir: -1 | 1): number => {
      const face = dir < 0 ? min[k] : max[k];
      const other = k === 0 ? 2 : 0;
      let room = out0;
      const near = (c: Pick<Block, 'min' | 'max'>): number => (dir < 0 ? face - c.max[k] : c.min[k] - face);
      for (const o of [...out.filter((o) => o !== b).map((o) => o.core), ...cores.filter((c) => !inside(c, b.core))]) {
        if (overlap(o, b.core, other) < 0.5 || overlap(o, b.core, 1) < 0.5) continue;
        const gap = near(o);
        if (gap > -0.6 && gap < room * 2) room = Math.max(0, gap / 2);
      }
      return room;
    };
    const room = [reach(0, -1), reach(0, 1), reach(2, -1), reach(2, 1)] as const;
    b.joined = room.map((r) => r < 0.15) as Building['joined'];
    // A shared wall stays with the neighbour.
    const by = room.map((r) => (r < 0.15 ? -0.07 : r)) as [number, number, number, number];
    b.min = [min[0] - by[0], Math.max(FOOT, min[1] + FOOT), min[2] - by[2]];
    b.max = [max[0] + by[1], max[1] + ROOF, max[2] + by[3]];
  }
  blocks.forEach((c, i) => {
    const mid = [0, 1, 2].map((k) => ((c.min[k] as number) + (c.max[k] as number)) / 2) as [number, number, number];
    if (c.max[1] < 0.6) return;
    const home = out.find((b) => [0, 1, 2].every((k) => mid[k] as number > (b.min[k] as number) && (mid[k] as number) < (b.max[k] as number))
      // A bridge or a deck that only runs through belongs to nobody.
      && size(c, 0) < size(b, 0) + 2 && size(c, 2) < size(b, 2) + 2);
    home?.blocks.push(i);
  });
  return out;
}

const inside = (a: Pick<Block, 'min' | 'max'>, b: Pick<Block, 'min' | 'max'>): boolean => [0, 1, 2].every((k) => (a.min[k] as number) > (b.min[k] as number) - 0.05 && (a.max[k] as number) < (b.max[k] as number) + 0.05);
