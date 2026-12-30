import { ClampToEdgeWrapping, SRGBColorSpace, type Texture, TextureLoader } from 'three';
import gensetUrl from '../assets/blast_genset.webp?url';
import gensetLightUrl from '../assets/blast_genset_light.webp?url';
import truckUrl from '../assets/blast_truck.webp?url';
import truckLightUrl from '../assets/blast_truck_light.webp?url';
import { retry } from '../core/retry';
import type { BookMaps, FighterKind } from './BlastAssets';

const PICTURES = import.meta.glob<string>('../assets/outfits/*/*.webp', { query: '?url', import: 'default', eager: true });
const KINDS: readonly FighterKind[] = ['enforcer', 'marksman', 'raider'];

/** `map` holds everything but the team paint; `team` says how much of that shows. */
export interface OutfitMaps { map: Texture; normalMap: Texture; orm: Texture; team: Texture }
export type Outfit = Record<FighterKind, OutfitMaps>;
export type StreetBook = 'truck' | 'genset';

const loader = new TextureLoader();

async function outfit(place: string): Promise<Outfit | null> {
  const load = async (kind: FighterKind, name: string): Promise<Texture> => {
    const url = PICTURES[`../assets/outfits/${place}/${kind}_${name}.webp`];
    if (!url) throw new Error(`No ${name} picture for the ${kind} in ${place}`);
    const t = await retry(() => loader.loadAsync(url));
    if (name === 'base') t.colorSpace = SRGBColorSpace;
    t.flipY = false;
    t.anisotropy = 8;
    return t;
  };
  if (!Object.keys(PICTURES).some((p) => p.includes(`/${place}/`))) return null;
  const dressed = await Promise.all(KINDS.map(async (kind) => {
    const [map, normalMap, orm, team] = await Promise.all([load(kind, 'base'), load(kind, 'normal'), load(kind, 'orm'), load(kind, 'team')]);
    return [kind, { map, normalMap, orm, team }] as const;
  }));
  return Object.fromEntries(dressed) as Outfit;
}

let books: Promise<Record<StreetBook, BookMaps>> | null = null;
async function streetBooks(): Promise<Record<StreetBook, BookMaps>> {
  const one = async (color: string, light: string): Promise<BookMaps> => {
    const [c, l] = await Promise.all([retry(() => loader.loadAsync(color)), retry(() => loader.loadAsync(light))]);
    c.colorSpace = SRGBColorSpace;
    for (const t of [c, l]) {
      t.wrapS = t.wrapT = ClampToEdgeWrapping;
      // Mip levels would bleed one frame of the blast into the next.
      t.generateMipmaps = false;
      t.minFilter = t.magFilter;
    }
    return { color: c, light: l };
  };
  const [truck, genset] = await Promise.all([one(truckUrl, truckLightUrl), one(gensetUrl, gensetLightUrl)]);
  return { truck, genset };
}

export interface PlaceAssets { outfit: Outfit | null; books: Record<StreetBook, BookMaps> }

/** What fighters wear and how things burn in the random stages. The fire is kept once it is there. */
export async function loadPlace(place: string): Promise<PlaceAssets> {
  books ??= streetBooks().catch((e: unknown) => { books = null; throw e; });
  const [clothes, fire] = await Promise.all([outfit(place), books]);
  return { outfit: clothes, books: fire };
}
