import { mulberry32 } from '../../core/math.ts';
import type { Masonry } from '../../fx/Effects.ts';
import type { Look } from '../Look.ts';
import { NavGrid } from '../NavGrid.ts';
import { type Report, check } from './Checks.ts';
import { type Layout, type ModuleSpec, layOut } from './Grid.ts';
import { ABO } from './Abo.ts';
import { ALI_MALL } from './AliMall.ts';
import { BGC } from './Bgc.ts';
import { BINONDO } from './Binondo.ts';
import { DIVISORIA } from './Divisoria.ts';
import { GLORIETTA } from './Glorietta.ts';
import * as intramuros from './Intramuros.ts';
import { Kit, type PlacedVehicle, type Solid } from './Kit.ts';
import { LAOT } from './Laot.ts';
import { MALL_OF_ASIA } from './MallOfAsia.ts';
import { MEGAMALL } from './Megamall.ts';
import { MANILA_ZOO } from './ManilaZoo.ts';
import { OCEAN_PARK } from './OceanPark.ts';
import { PALAWAN } from './Palawan.ts';
import { TERRACES } from './Terraces.ts';
import { TREETOPS } from './Treetops.ts';
import { VIGAN } from './Vigan.ts';

export interface Location {
  id: string;
  name: string;
  modules: ModuleSpec[];
  footprint: Record<string, [number, number, number]>;
  looks: Look[];
  assemble: (kit: Kit, layout: Layout) => void;
  /** Seeds somebody has walked through. The first one is used when nothing else passes. */
  proven: number[];
  /** Drawn with models from its own file in `src/assets/stages`. */
  models?: boolean;
  /** Drawn by the game, but some of what blows up comes from such a file. */
  extras?: boolean;
  /** Colours of what falls off the houses when something blows up. */
  masonry: Masonry;
  /** Hooks from this height up make the chain across the stage; left out: 6 m. */
  hookHeight?: number;
  /** Walkable cells without a way out that are simply closed off; left out: 8. Decks and beaches come in larger pieces than back yards. */
  pocket?: number;
  /** Anybody whose feet get below this height is in the water. */
  water?: number;
  /** There is no water below, only a long drop. */
  drop?: boolean;
  /** How far from the middle the stage can be walked; left out: 80 m. Something has to be seen there. */
  limit?: number;
}

export const LOCATIONS: Record<string, Location> = {
  intramuros: { id: 'intramuros', name: 'Intramuros', modules: intramuros.MODULES, footprint: intramuros.FOOTPRINT, looks: intramuros.LOOKS, assemble: intramuros.assemble, proven: [2, 3, 8], extras: true, masonry: { dust: '#d8cfbd', chips: '#f1eada', tiles: '#a65a3c' } },
  vigan: VIGAN,
  binondo: BINONDO,
  divisoria: DIVISORIA,
  abo: ABO,
  laot: LAOT,
  palawan: PALAWAN,
  terraces: TERRACES,
  megamall: MEGAMALL,
  ali_mall: ALI_MALL,
  glorietta: GLORIETTA,
  mall_of_asia: MALL_OF_ASIA,
  treetops: TREETOPS,
  bgc: BGC,
  ocean_park: OCEAN_PARK,
  manila_zoo: MANILA_ZOO,
};

export interface StagePlan {
  location: Location;
  /** What was asked for, and what was built: they differ when a layout failed its checks. */
  asked: number;
  seed: number;
  tries: number;
  proven: boolean;
  look: Look;
  layout: Layout;
  kit: Kit;
  nav: NavGrid;
  report: Report;
}

export const MAX_TRIES = 20;

const hash = (seed: number, salt: number): number => Math.imul((seed ^ (salt * 0x9e3779b1)) >>> 0, 0x85ebca6b) >>> 0;

/** Width, height and length of everything that parks. */
export const VEHICLE_SIZE: Record<PlacedVehicle['kind'], readonly [number, number, number]> = { jeepney: [2, 2.6, 6], tricycle: [1.9, 1.9, 1.9], tour_van: [1.9, 2.1, 4.8], delivery_truck: [2.1, 2.9, 5.6], delivery_trike: [1.3, 1.7, 2.6], canal_barge: [3.4, 1.6, 10],
  supply_truck: [2.1, 2.6, 5.3], pump_unit: [1.8, 1.7, 2.6], tram_cart: [1.6, 2.1, 4.6], service_cart: [1.5, 1.9, 2.8], genset: [1.7, 1.3, 1], timber_stack: [2.4, 1.05, 1], bus: [2.5, 3.1, 10.5], gas_tank_trailer: [2.4, 3, 8],
  // Of the sailing boats only the hull: outriggers and sails stop nobody.
  motorboat: [1.5, 1, 6], vinta: [1.3, 1.1, 7.2], bangka: [1.3, 1.1, 7.8], fuel_drums: [1.6, 1, 1.45], farm_tractor: [1.7, 2.2, 3.3],
  display_car: [1.9, 1.5, 4.4], old_sedan: [1.8, 1.4, 4.4], food_cart: [1.6, 1.9, 1.1], food_truck: [2.1, 2.8, 5.4], winch_engine: [1.6, 1.5, 2.2], sedan: [1.9, 1.5, 4.4], city_bus: [2.5, 3.1, 10.5],
};

export function propSolids(kit: Kit, footprint: Location['footprint']): Solid[] {
  const block = (p: { x: number; y: number; z: number; yaw: number }, [w, h, d]: readonly [number, number, number]): Solid =>
    ({ round: false, x: p.x, y: p.y + h / 2, z: p.z, hx: w / 2, hy: h / 2, hz: d / 2, yaw: p.yaw, rx: 0, rz: 0, surface: 'wood' });
  return [
    ...kit.props.map((p) => block(p, footprint[p.id] ?? [1, 1, 1])),
    ...kit.vehicles.map((v) => block(v, VEHICLE_SIZE[v.kind])),
  ];
}

/** One layout, checked but not repaired. */
export function draft(location: Location, seed: number): Omit<StagePlan, 'asked' | 'tries' | 'proven'> {
  const layout = layOut(mulberry32(hash(seed, 1)), location.modules);
  const kit = new Kit(mulberry32(hash(seed, 2)));
  location.assemble(kit, layout);
  const nav = new NavGrid();
  const report = check(layout, location.modules, kit, nav, propSolids(kit, location.footprint), location.hookHeight, location.pocket);
  const look = location.looks[Math.floor(mulberry32(hash(seed, 3))() * location.looks.length)] as Look;
  return { location, seed, look, layout, kit, nav, report };
}

/** The stage for a seed: the seed itself, or the next one that passes every check. */
export function plan(id: string, seed: number): StagePlan {
  const location = LOCATIONS[id];
  if (!location) throw new Error(`Unknown stage: ${id}`);
  for (let i = 0; i < MAX_TRIES; i++) {
    const d = draft(location, seed + i);
    if (!d.report.problems.length) return { ...d, asked: seed, tries: i + 1, proven: false };
  }
  return { ...draft(location, location.proven[0] as number), asked: seed, tries: MAX_TRIES, proven: true };
}
