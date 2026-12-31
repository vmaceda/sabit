/** A stage somebody can play: the fixed Manila map, or a location with a seed. */
export interface StageChoice {
  id: string;
  seed: number;
}

export const FIXED = 'manila';
/** Locations that are put together afresh for every match. */
export const RANDOM = ['intramuros', 'vigan', 'binondo', 'divisoria', 'abo', 'laot', 'palawan', 'terraces', 'megamall', 'ali_mall', 'glorietta', 'mall_of_asia', 'treetops', 'bgc', 'ocean_park', 'manila_zoo'] as const;
const known = (id: string | null): id is string => id === FIXED || (RANDOM as readonly string[]).includes(id ?? '');

/** Reads `?stage=<location>&seed=<number>`. Without a seed the location is fixed but every match is new. */
export function fromAddress(search: string): { id: string; seed: number | null } | null {
  const q = new URLSearchParams(search);
  const id = q.get('stage');
  if (!known(id)) return null;
  const seed = Number(q.get('seed'));
  return { id, seed: q.get('seed') !== null && Number.isInteger(seed) && seed > 0 && seed < 2 ** 31 ? seed : null };
}

export const address = (base: string, s: StageChoice): string => `${base}?stage=${s.id}${s.id === FIXED ? '' : `&seed=${s.seed}`}`;

export const newSeed = (random: () => number = Math.random): number => 1 + Math.floor(random() * 99_999);

/** Where there is a building to bring down. */
export const BUILT: readonly string[] = [FIXED, ...RANDOM.filter((id) => !['terraces', 'treetops', 'manila_zoo'].includes(id))];

/** Next place for a team match: none of the last two if that can be helped, and never the fixed map twice in a row. */
export function pickStage(history: readonly string[], random: () => number = Math.random, all: readonly string[] = [FIXED, ...RANDOM]): StageChoice {
  const recent = history.slice(-2);
  const fresh = all.filter((id) => !recent.includes(id));
  const last = history[history.length - 1];
  const options = fresh.length ? fresh : all.filter((id) => id !== FIXED && (id !== last || all.length < 3));
  const id = (options[Math.floor(random() * options.length)] ?? all[0]) as string;
  return { id, seed: id === FIXED ? 0 : newSeed(random) };
}
