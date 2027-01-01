import type { Stuff } from '../../weapons/Cover';
import { shuffle } from './Grid.ts';
import type { SurfaceKind } from '../../core/EventBus';

/** One drawn shape in world space. Rotation is `yaw` first, then `rx` or `rz` in the shape's own frame. */
export interface Item {
  shape: 'box' | 'cylinder' | 'prism' | 'facade' | 'leaves' | 'dome';
  material: string;
  x: number;
  y: number;
  z: number;
  w: number;
  h: number;
  d: number;
  yaw: number;
  rx: number;
  rz: number;
  color: string;
  /** Cylinders: sides and top radius (w is the bottom radius). Leaves: how many. */
  sides: number;
  top: number;
}

export interface Solid {
  /** What it is made of, where `surface` does not say it. */
  stuff?: Stuff;
  round: boolean;
  /** Round, and running to a point at the top: thatch. */
  cone?: boolean;
  x: number;
  y: number;
  z: number;
  /** Half sizes. A round solid uses hx as its radius. */
  hx: number;
  hy: number;
  hz: number;
  yaw: number;
  rx: number;
  rz: number;
  surface: SurfaceKind;
}

export interface Point {
  x: number;
  y: number;
  z: number;
}

/** What can blow up and whose shape comes with the location's own models. */
export type ModelVehicle = 'tour_van' | 'delivery_truck' | 'delivery_trike' | 'canal_barge' | 'supply_truck' | 'genset' | 'timber_stack' | 'winch_engine' | 'bus' | 'gas_tank_trailer' | 'motorboat' | 'vinta' | 'bangka' | 'fuel_drums' | 'farm_tractor' | 'display_car' | 'old_sedan' | 'food_cart' | 'food_truck' | 'sedan' | 'city_bus' | 'pump_unit' | 'tram_cart' | 'service_cart';
/** Middle and half sizes of an upright box in which there is no ground. */
export interface Gap { x: number; z: number; hx: number; hz: number }
export interface PlacedModel extends Point { name: string; yaw: number }
/** A tank of water: its corners, the way its pane looks, and whether it is a great one that stands free. */
export interface PlacedTank { min: Point; max: Point; nx: number; nz: number; great: boolean }
/** An animal's pen: the middle of its glass at ground height, the way into it, how wide it is, how far in the ground is free, and the bays of the deck over its front (0 for none). */
export interface PlacedPen extends Point { nx: number; nz: number; wide: number; free: number; kind: string; bays: number }
/** A sheet of water over a lip: the middle of the lip, the way it looks, its width, and how far down the water is. */
export interface PlacedFall extends Point { nx: number; nz: number; wide: number; drop: number }
/** What lives and plays in a zoo. */
export interface PlacedZoo { pens: PlacedPen[]; jets: PlacedJet[]; falls: PlacedFall[] }
/** One nozzle: where it is, which way it throws (1 is straight up in y), how high, and where in the dance it comes. */
export interface PlacedJet extends Point { vx: number; vz: number; high: number; part: number; turn: number }
export interface PlacedProp extends Point { id: string; yaw: number; cover: boolean }
export interface PlacedVehicle extends Point { kind: 'jeepney' | 'tricycle' | ModelVehicle; yaw: number; style: number }
export interface PlacedSign extends Point { lines: string[]; sub?: string; w: number; h: number; yaw: number; bg: string; fg: string }
export interface PlacedWire { a: Point; b: Point; sag: number; flags: 'none' | 'fiesta' | 'lanterns' | 'washing' }

export interface BoxOptions {
  solid?: SurfaceKind;
  rx?: number;
  rz?: number;
  yaw?: number;
}

/** Sine and cosine may differ in their last digit from browser to browser. A stage must not. */
const tidy = (v: number): number => Math.round(v * 1e5) / 1e5;

/** Everything a stage consists of, as plain data: it can be checked without drawing it. */
export class Kit {
  readonly items: Item[] = [];
  readonly solids: Solid[] = [];
  readonly props: PlacedProp[] = [];
  readonly vehicles: PlacedVehicle[] = [];
  /** Finished models, by the name they have in the location's file. */
  readonly models: PlacedModel[] = [];
  readonly holes: Gap[] = [];
  readonly tanks: PlacedTank[] = [];
  readonly zoo: PlacedZoo = { pens: [], jets: [], falls: [] };
  readonly signs: PlacedSign[] = [];
  readonly wires: PlacedWire[] = [];
  readonly lights: (Point & { color: string; power: number; reach: number })[] = [];
  perches: Point[] = [];
  readonly hooks: Point[] = [];
  /** Middle of everything a fighter can crouch behind. */
  readonly covers: Point[] = [];
  readonly spawns: [Point[], Point[]] = [[], []];
  private ox = 0;
  private oz = 0;
  private yaw = 0;
  private cos = 1;
  private sin = 0;

  readonly random: () => number;

  constructor(random: () => number) {
    this.random = random;
  }

  /** Following calls are relative to this spot, turned by whole quarters (clockwise from above). */
  at(x: number, z: number, quarters = 0): void {
    this.ox = x;
    this.oz = z;
    this.yaw = (-quarters * Math.PI) / 2;
    this.cos = Math.round(Math.cos(this.yaw));
    this.sin = Math.round(Math.sin(this.yaw));
  }

  point(x: number, y: number, z: number): Point {
    return { x: tidy(this.ox + x * this.cos + z * this.sin), y: tidy(y), z: tidy(this.oz - x * this.sin + z * this.cos) };
  }

  /** Which way the frame is turned. */
  get heading(): number { return this.yaw; }

  /** Mixes a list. Sorting by chance is not an option: browsers compare in different orders, so a seed would not give the same stage everywhere. */
  shuffle<T>(list: T[]): T[] {
    return shuffle(list, this.random);
  }

  pick<T>(list: readonly T[]): T {
    return list[Math.floor(this.random() * list.length)] as T;
  }

  range(lo: number, hi: number): number {
    return lo + this.random() * (hi - lo);
  }

  private item(shape: Item['shape'], material: string, x: number, y: number, z: number, w: number, h: number, d: number, color: string, o: BoxOptions, sides = 0, top = 0): void {
    this.items.push({ shape, material, ...this.point(x, y, z), w: tidy(w), h: tidy(h), d: tidy(d), yaw: tidy(this.yaw + (o.yaw ?? 0)), rx: tidy(o.rx ?? 0), rz: tidy(o.rz ?? 0), color, sides, top });
  }

  solid(x: number, y: number, z: number, w: number, h: number, d: number, surface: SurfaceKind, o: BoxOptions = {}): void {
    this.solids.push({ round: false, ...this.point(x, y, z), hx: tidy(w / 2), hy: tidy(h / 2), hz: tidy(d / 2), yaw: tidy(this.yaw + (o.yaw ?? 0)), rx: tidy(o.rx ?? 0), rz: tidy(o.rz ?? 0), surface });
  }

  box(material: string, x: number, y: number, z: number, w: number, h: number, d: number, color: string, o: BoxOptions = {}): void {
    this.item('box', material, x, y, z, w, h, d, color, o);
    if (o.solid) this.solid(x, y, z, w, h, d, o.solid, o);
  }

  /** Four walls of whole window bays, without top or bottom. */
  facade(material: string, x: number, y: number, z: number, w: number, h: number, d: number, color: string): void {
    this.item('facade', material, x, y, z, w, h, d, color, {});
  }

  cylinder(material: string, x: number, y: number, z: number, r: number, h: number, color: string, o: BoxOptions & { sides?: number; top?: number } = {}): void {
    this.item('cylinder', material, x, y, z, r, h, r, color, o, o.sides ?? 16, o.top ?? r);
    if (o.solid) this.solids.push({ round: true, ...this.point(x, y, z), hx: Math.max(r, o.top ?? r), hy: h / 2, hz: Math.max(r, o.top ?? r), yaw: 0, rx: 0, rz: 0, surface: o.solid });
  }

  dome(material: string, x: number, y: number, z: number, r: number, h: number, color: string): void {
    this.item('dome', material, x, y, z, r, h, r, color, {}, 18);
  }

  /** Triangular prism with its ridge along x: the wall under a gable roof. */
  prism(material: string, x: number, y: number, z: number, w: number, h: number, d: number, color: string, yaw = 0): void {
    this.item('prism', material, x, y, z, w, h, d, color, { yaw });
  }

  leaves(x: number, y: number, z: number, r: number, h: number, count: number, color: string): void {
    this.item('leaves', 'leaf', x, y, z, r, h, r, color, {}, count);
  }

  prop(id: string, x: number, y: number, z: number, yaw = 0, cover = false): void {
    const at = this.point(x, y, z);
    this.props.push({ id, ...at, yaw: tidy(this.yaw + yaw), cover });
    if (cover) this.covers.push(at);
  }

  model(name: string, x = 0, y = 0, z = 0, yaw = 0): void {
    this.models.push({ name, ...this.point(x, y, z), yaw: tidy(this.yaw + yaw) });
  }

  tank([x0, y0, z0, x1, y1, z1, nx, nz, great]: readonly number[]): void {
    const [a, b] = [this.point(x0 as number, y0 as number, z0 as number), this.point(x1 as number, y1 as number, z1 as number)];
    const [o, n] = [this.point(0, 0, 0), this.point(nx as number, 0, nz as number)];
    this.tanks.push({
      min: { x: Math.min(a.x, b.x), y: a.y, z: Math.min(a.z, b.z) }, max: { x: Math.max(a.x, b.x), y: b.y, z: Math.max(a.z, b.z) },
      nx: Math.round(n.x - o.x), nz: Math.round(n.z - o.z), great: !!great,
    });
  }

  /** Runs from the block's own frame: a pen, and a nozzle. */
  pen([x, y, z, nx, nz, wide, free, kind, bays = 0]: readonly (number | string)[]): void {
    const [o, n] = [this.point(0, 0, 0), this.point(nx as number, 0, nz as number)];
    this.zoo.pens.push({ ...this.point(x as number, y as number, z as number), nx: Math.round(n.x - o.x), nz: Math.round(n.z - o.z), wide: wide as number, free: free as number, kind: kind as string, bays: bays as number });
  }

  fall([x, y, z, nx, nz, wide, drop]: readonly number[]): void {
    const [o, n] = [this.point(0, 0, 0), this.point(nx as number, 0, nz as number)];
    this.zoo.falls.push({ ...this.point(x as number, y as number, z as number), nx: Math.round(n.x - o.x), nz: Math.round(n.z - o.z), wide: wide as number, drop: drop as number });
  }

  jet([x, y, z, vx, vz, high, part, turn]: readonly number[]): void {
    const [o, n] = [this.point(0, 0, 0), this.point(vx as number, 0, vz as number)];
    this.zoo.jets.push({ ...this.point(x as number, y as number, z as number), vx: n.x - o.x, vz: n.z - o.z, high: high as number, part: part as number, turn: turn as number });
  }

  /** An upright round solid, given by its middle. */
  pillar(x: number, y: number, z: number, r: number, h: number, surface: SurfaceKind, cone = false): void {
    this.solids.push({ round: true, ...(cone ? { cone } : {}), ...this.point(x, y, z), hx: tidy(r), hy: tidy(h / 2), hz: tidy(r), yaw: 0, rx: 0, rz: 0, surface });
  }

  /** Ground nobody can walk on, such as a canal. */
  hole(x: number, z: number, w: number, d: number): void {
    const p = this.point(x, 0, z);
    this.holes.push({ x: p.x, z: p.z, hx: this.cos ? w / 2 : d / 2, hz: this.cos ? d / 2 : w / 2 });
  }

  vehicle(kind: PlacedVehicle['kind'], x: number, z: number, yaw: number, style: number, y = 0): void {
    const at = this.point(x, y, z);
    this.vehicles.push({ kind, ...at, yaw: tidy(this.yaw + yaw), style });
    // Something down in the water shields nobody.
    if (y >= 0) this.covers.push(at);
  }

  sign(lines: string[], x: number, y: number, z: number, w: number, h: number, yaw: number, bg: string, fg: string, sub?: string): void {
    this.signs.push({ lines, ...this.point(x, y, z), w, h, yaw: tidy(this.yaw + yaw), bg, fg, ...(sub ? { sub } : {}) });
  }

  wire(a: [number, number, number], b: [number, number, number], sag: number, flags: PlacedWire['flags'] = 'none'): void {
    this.wires.push({ a: this.point(...a), b: this.point(...b), sag, flags });
  }

  light(x: number, y: number, z: number, color: string, power: number, reach: number): void {
    this.lights.push({ ...this.point(x, y, z), color, power, reach });
  }

  perch(x: number, y: number, z: number): void { this.perches.push(this.point(x, y, z)); }
  hook(x: number, y: number, z: number): void { this.hooks.push(this.point(x, y, z)); }
  cover(x: number, z: number): void { this.covers.push(this.point(x, 0, z)); }
  spawn(side: 0 | 1, x: number, z: number): void { this.spawns[side].push(this.point(x, 0.2, z)); }
}
