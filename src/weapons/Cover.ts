import type { SurfaceKind } from '../core/EventBus';

/**
 * What cover is made of, as far as a bullet is concerned. `hollow` is boards around air or loose goods: stalls, crates, kiosks.
 * `body` is a car: two skins of sheet metal with seats between them, and an engine if it is hit lengthwise.
 */
export type Stuff = 'stone' | 'earth' | 'wood' | 'sheet' | 'hollow' | 'drum' | 'body' | 'glass';

/** How hard each is to get through: what the skin costs, and every metre behind it. One unit is a centimetre of solid timber. */
const COST: Record<Stuff, readonly [skin: number, perMetre: number]> = {
  stone: [0, 800], earth: [0, 260], wood: [0, 100], sheet: [14, 160], hollow: [4, 9], drum: [14, 12], body: [11, 9], glass: [1, 30],
};

/** Props of the stages that are not simply what their surface says. */
const PROPS: Record<string, Stuff> = {
  // Stone, concrete, and pots full of soil.
  sandbags: 'earth', sack_pile: 'earth', rice_stack: 'earth', rope_coil_stack: 'earth', water_tank: 'earth', touch_pool: 'stone',
  concrete_planter: 'stone', granite_bench: 'stone', planter_box: 'stone', art_block: 'stone', seawall_block: 'stone', stone_bench: 'stone', marble_bench: 'stone',
  rock_planter: 'stone', stone_planter: 'stone', brick_wall: 'stone', wood_bench_planter: 'earth',
  // Thin boards, plastic and canvas.
  kiosk: 'hollow', ticket_booth: 'hollow', crate_stack: 'hollow', fruit_cart: 'hollow', stall_table: 'hollow', stage_case: 'hollow', food_stall: 'hollow', feed_crates: 'hollow',
  sale_bin: 'hollow', ticket_desk: 'hollow', wood_cart: 'hollow', carabao_sled: 'hollow', kalesa: 'hollow', net_pile: 'hollow', road_barrier: 'hollow', boat_hull_upturned: 'hollow',
  beached_hull: 'hollow', food_cart: 'hollow', vinta: 'hollow', bangka: 'hollow', motorboat: 'hollow', canal_barge: 'body',
  steel_drums: 'drum', fuel_drums: 'drum', pump_unit: 'drum', winch_engine: 'drum', gas_tank_trailer: 'drum',
  buried_car: 'body', old_sedan: 'body', sedan: 'body', display_car: 'body', bus: 'body', city_bus: 'body', delivery_truck: 'body', food_truck: 'body', tour_van: 'body', tricycle: 'body',
  delivery_trike: 'body', tram_cart: 'body', service_cart: 'body', farm_tractor: 'body',
};

export const propStuff = (id: string): Stuff | undefined => PROPS[id];

/** Walls, floors and posts. */
const SOLIDS: Record<SurfaceKind, Stuff> = { concrete: 'stone', asphalt: 'stone', wood: 'wood', metal: 'sheet', glass: 'glass' };
/** What can be shot to pieces is mostly boards. */
const LOOSE: Record<SurfaceKind, Stuff> = { concrete: 'stone', asphalt: 'stone', wood: 'hollow', metal: 'drum', glass: 'glass' };

export function stuffOf(tag: { type: 'static' | 'prop' | 'vehicle'; surface: SurfaceKind; stuff?: Stuff }): Stuff {
  if (tag.stuff) return tag.stuff;
  if (tag.type === 'vehicle') return tag.surface === 'wood' ? 'hollow' : 'body';
  return (tag.type === 'prop' ? LOOSE : SOLIDS)[tag.surface];
}

/** What it takes to get through `metres` of it. */
export const toll = (stuff: Stuff, metres: number): number => COST[stuff][0] + COST[stuff][1] * metres;

/** The share of its damage a round still does with `left` of the `full` punch it was fired with. */
export const bite = (left: number, full: number): number => (full > 0 ? 0.35 + 0.65 * Math.max(0, Math.min(1, left / full)) : 1);
