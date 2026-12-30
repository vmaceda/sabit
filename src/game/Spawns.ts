export interface Spot {
  x: number;
  y: number;
  z: number;
}

export const SPAWN_DISTANCE = 25;

export interface SpawnOptions {
  enemies: readonly Spot[];
  /** Whether an enemy could see somebody standing on the spot. */
  seen: (spot: Spot, enemy: Spot) => boolean;
  /** Places used last: never twice in a row. */
  avoid?: readonly (Spot | undefined)[];
  /** The team's own half, used whenever it has a safe spot. */
  home?: (spot: Spot) => boolean;
  /** Free to stand on right now. */
  clear?: (spot: Spot) => boolean;
  random?: () => number;
}

const TRIES = 90;

/** A random spot far from every enemy and out of their sight. If there is none, the least exposed one. */
export function pickSpawn<T extends Spot>(spots: readonly T[], o: SpawnOptions): T {
  const random = o.random ?? Math.random;
  const pool = spots.filter((s) => !o.avoid?.some((a) => a && Math.hypot(a.x - s.x, a.z - s.z) < 4));
  if (!pool.length) pool.push(...spots);
  const nearest = (s: Spot): number => o.enemies.reduce((d, e) => Math.min(d, Math.hypot(e.x - s.x, e.y - s.y, e.z - s.z)), Infinity);
  let fallback: { spot: T; score: number } | null = null;
  const search = (from: T[]): T | null => {
    for (let i = 0; i < TRIES && from.length; i++) {
      const at = Math.floor(random() * from.length);
      const spot = from[at] as T;
      from[at] = from[from.length - 1] as T;
      from.pop();
      if (o.clear && !o.clear(spot)) continue;
      const gap = nearest(spot);
      const watchers = gap < SPAWN_DISTANCE && fallback ? 9 : o.enemies.filter((e) => o.seen(spot, e)).length;
      if (gap >= SPAWN_DISTANCE && watchers === 0) return spot;
      const score = Math.min(gap, 60) - watchers * 12 - (gap < SPAWN_DISTANCE ? 60 : 0);
      if (!fallback || score > fallback.score) fallback = { spot, score };
    }
    return null;
  };
  const home = o.home;
  const found = (home && search(pool.filter((s) => home(s)))) ?? search(home ? pool.filter((s) => !home(s)) : [...pool]);
  return found ?? (fallback as { spot: T } | null)?.spot ?? (pool[0] as T);
}
