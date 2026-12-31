import { NoColorSpace, RepeatWrapping, SRGBColorSpace, type Texture, TextureLoader } from 'three';
import type { PBRMaps } from './Textures';

/** Pictures of Manila City's walls and shops, made by blender-kit/city/facades.py. A facade tile is 4 bays by 4 floors. */
export const FACADE_W = 16;
export const FACADE_H = 14;
/** The shop sheet: 4 x 3 fronts above, 4 x 4 boards below. */
export const SHOP_FRONTS = 12;
export const SHOP_BOARDS = 16;

export interface FacadeMaps { map: Texture; normalMap: Texture; orm: Texture; light: Texture }
/** Surfaces of the street, made by blender-kit/blender/generate_city_textures.py, and the metres one picture covers. */
const GROUND = { concrete: 4, paver: 2.4, asphalt: 2, paint: 2.4, steel: 2, wood: 2, rubble: 0.9 } as const;
export type Ground = keyof typeof GROUND;
export const ASPHALT_TILE = GROUND.asphalt;
export interface CityAssets { facades: FacadeMaps[]; shops: Texture; shopsLight: Texture; ground: Record<Ground, PBRMaps> }

const files = import.meta.glob<string>('../assets/city/*.webp', { eager: true, query: '?url', import: 'default' });
let assets: CityAssets | null = null;

export async function loadCityAssets(): Promise<void> {
  if (assets) return;
  const loader = new TextureLoader();
  const load = async (name: string, picture: boolean): Promise<Texture> => {
    const url = files[`../assets/city/${name}.webp`];
    if (!url) throw new Error(`The city pictures have no "${name}"`);
    const t = await loader.loadAsync(url);
    t.colorSpace = picture ? SRGBColorSpace : NoColorSpace;
    t.anisotropy = 8;
    return t;
  };
  const facade = async (i: number): Promise<FacadeMaps> => {
    const [map, normalMap, orm, light] = await Promise.all([
      load(`facade${i}_map`, true), load(`facade${i}_normal`, false), load(`facade${i}_orm`, false), load(`facade${i}_light`, true),
    ]);
    for (const t of [map, normalMap, orm, light]) {
      t.wrapS = t.wrapT = RepeatWrapping;
      t.repeat.set(1 / FACADE_W, 1 / FACADE_H);
    }
    return { map, normalMap, orm, light };
  };
  const surface = async ([name, tile]: [string, number]): Promise<[string, PBRMaps]> => {
    const [map, normalMap, ormMap] = await Promise.all([load(`${name}_base`, true), load(`${name}_normal`, false), load(`${name}_orm`, false)]);
    for (const t of [map, normalMap, ormMap]) {
      t.wrapS = t.wrapT = RepeatWrapping;
      t.repeat.set(1 / tile, 1 / tile);
    }
    return [name, { map, normalMap, ormMap }];
  };
  const [facades, shops, shopsLight, ground] = await Promise.all([
    Promise.all([0, 1, 2, 3].map(facade)), load('shops', true), load('shops_light', true), Promise.all(Object.entries(GROUND).map(surface)),
  ]);
  assets = { facades, shops, shopsLight, ground: Object.fromEntries(ground) as Record<Ground, PBRMaps> };
}

export function cityAssets(): CityAssets {
  if (!assets) throw new Error('loadCityAssets() has to finish before the game is built');
  return assets;
}

/** Where a shop front or a board lies on the sheet: left, bottom, right, top. */
export function shopCell(kind: 'front' | 'board', n: number): [number, number, number, number] {
  const x = (n % 4) / 4;
  const row = Math.floor(n / 4);
  const e = 1 / 2048;
  // A front is cropped a little above and below to suit an opening wider than it is high.
  if (kind === 'front') return [x + e, 1 - (row + 0.93) / 4, x + 0.25 - e, 1 - (row + 0.09) / 4];
  return [x + e, 0.25 - (row + 1) / 16 + e, x + 0.25 - e, 0.25 - row / 16 - e];
}
