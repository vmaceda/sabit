import { propStuff } from '../weapons/Cover';
import type RAPIER from '@dimforge/rapier3d-compat';
import { Group, type Material, Matrix4, Mesh, type MeshStandardMaterial, type Object3D, Quaternion, Vector3 } from 'three';
import type { Physics } from '../core/Physics';
import { clamp, rand } from '../core/math';
import { PLAYER } from '../game/Match';
import { blastAssets, burntMaterial } from '../fx/BlastAssets';
import type { Wreck } from '../fx/BlastAssets';
import type { ModelVehicle } from './stages/Kit';
import type { DestructionSystem, Explosion } from './DestructionSystem';

export type VehicleKind = 'jeepney' | 'tricycle' | 'train' | ModelVehicle;

/** What the district builder knows about a parked vehicle or train car. */
export interface VehicleSpec {
  kind: VehicleKind;
  origin: Vector3;
  yaw: number;
  intact: Group;
  colliders: RAPIER.Collider[];
  /** Breakable panels that belong to it. */
  panels: number[];
  /** What it leaves behind, when that comes with the vehicle. Null: its own charred body. */
  remains?: Wreck | null;
}

interface Rules {
  /** Which blast it looks and sounds like. */
  blast: 'jeepney' | 'tricycle' | 'train' | 'truck' | 'genset' | 'barge';
  /** Bodies that are not sheet metal. */
  surface?: 'wood';
  name: string;
  hp: number;
  radius: number;
  damage: number;
  /** Middle and half size of the body in its own space, for blast distance. */
  middle: Vector3;
  half: Vector3;
  /** Blast points along the body and when each goes off, seconds. */
  blasts: { at: Vector3; delay: number }[];
}

const RULES: Record<VehicleKind, Rules> = {
  jeepney: { blast: 'jeepney', name: 'jeepney', hp: 420, radius: 10, damage: 190, middle: new Vector3(0, 1.4, 0.1), half: new Vector3(1, 1.3, 3), blasts: [{ at: new Vector3(0, 0.1, 0.3), delay: 0 }] },
  tricycle: { blast: 'tricycle', name: 'tricycle', hp: 150, radius: 6.5, damage: 130, middle: new Vector3(0.35, 0.95, 0), half: new Vector3(0.95, 0.95, 0.95), blasts: [{ at: new Vector3(0.2, 0.1, 0), delay: 0 }] },
  train: {
    blast: 'train', name: 'train', hp: 950, radius: 10, damage: 190, middle: new Vector3(0, 1.85, 0), half: new Vector3(7.7, 1.65, 1.35),
    // The same timing as the train blast in the Blender kit.
    blasts: [{ at: new Vector3(-4.8, 0.9, 0), delay: 0 }, { at: new Vector3(0.2, 0.9, 0), delay: 0.33 }, { at: new Vector3(5, 0.9, 0), delay: 0.7 }],
  },
  tour_van: { blast: 'truck', name: 'tour van', hp: 340, radius: 9, damage: 180, middle: new Vector3(0, 1.05, 0), half: new Vector3(0.95, 1.05, 2.4), blasts: [{ at: new Vector3(0, 0.1, 0.3), delay: 0 }] },
  delivery_truck: { blast: 'truck', name: 'delivery truck', hp: 440, radius: 10, damage: 190, middle: new Vector3(0, 1.45, 0), half: new Vector3(1.05, 1.45, 2.8), blasts: [{ at: new Vector3(0, 0.1, 0.3), delay: 0 }] },
  delivery_trike: { blast: 'tricycle', name: 'delivery trike', hp: 130, radius: 6, damage: 120, middle: new Vector3(0, 0.85, 0), half: new Vector3(0.65, 0.85, 1.3), blasts: [{ at: new Vector3(0, 0.1, 0), delay: 0 }] },
  canal_barge: { blast: 'barge', name: 'canal barge', hp: 480, radius: 10, damage: 190, middle: new Vector3(0, 0.8, 0), half: new Vector3(1.7, 0.8, 5), blasts: [{ at: new Vector3(0, 0.3, 1.5), delay: 0 }] },
  supply_truck: { blast: 'truck', name: 'supply truck', hp: 440, radius: 10, damage: 190, middle: new Vector3(0, 1.3, 0.05), half: new Vector3(1.05, 1.3, 2.65), blasts: [{ at: new Vector3(0, 0.1, 0.3), delay: 0 }] },
  genset: { blast: 'genset', name: 'generator', hp: 110, radius: 7, damage: 120, middle: new Vector3(0, 0.65, 0), half: new Vector3(0.85, 0.65, 0.5), blasts: [{ at: new Vector3(0, 0.1, 0), delay: 0 }] },
  bus: { blast: 'jeepney', name: 'bus', hp: 620, radius: 12, damage: 210, middle: new Vector3(0, 1.55, 0), half: new Vector3(1.25, 1.55, 5.25), blasts: [{ at: new Vector3(0, 0.1, 1.5), delay: 0 }, { at: new Vector3(0, 0.1, -3.2), delay: 0.28 }] },
  gas_tank_trailer: { blast: 'truck', name: 'gas tanker', hp: 380, radius: 13, damage: 230, middle: new Vector3(0, 1.5, 0), half: new Vector3(1.2, 1.5, 4), blasts: [{ at: new Vector3(0, 0.6, -1.4), delay: 0 }, { at: new Vector3(0, 0.6, 1.8), delay: 0.16 }] },
  motorboat: { blast: 'barge', name: 'motorboat', hp: 260, radius: 8, damage: 160, middle: new Vector3(0, 0.5, 0), half: new Vector3(0.75, 0.5, 3), blasts: [{ at: new Vector3(0, 0.3, -1.6), delay: 0 }] },
  vinta: { blast: 'barge', name: 'sailing boat', hp: 300, radius: 8, damage: 150, surface: 'wood', middle: new Vector3(0, 0.55, 0), half: new Vector3(0.65, 0.55, 3.6), blasts: [{ at: new Vector3(0, 0.3, -1), delay: 0 }] },
  bangka: { blast: 'barge', name: 'outrigger boat', hp: 300, radius: 8, damage: 160, surface: 'wood', middle: new Vector3(0, 0.55, 0), half: new Vector3(0.65, 0.55, 3.9), blasts: [{ at: new Vector3(0, 0.3, -1.4), delay: 0 }] },
  fuel_drums: { blast: 'genset', name: 'fuel drums', hp: 120, radius: 8, damage: 150, middle: new Vector3(0, 0.5, 0), half: new Vector3(0.8, 0.5, 0.72), blasts: [{ at: new Vector3(0, 0.1, 0), delay: 0 }] },
  farm_tractor: { blast: 'tricycle', name: 'tractor', hp: 260, radius: 8, damage: 160, middle: new Vector3(0, 1.1, 0), half: new Vector3(0.85, 1.1, 1.65), blasts: [{ at: new Vector3(0, 0.1, 0.6), delay: 0 }] },
  display_car: { blast: 'tricycle', name: 'display car', hp: 260, radius: 8.5, damage: 170, middle: new Vector3(0, 0.75, 0), half: new Vector3(0.95, 0.75, 2.2), blasts: [{ at: new Vector3(0, 0.1, 0.4), delay: 0 }] },
  old_sedan: { blast: 'tricycle', name: 'old sedan', hp: 280, radius: 8.5, damage: 170, middle: new Vector3(0, 0.7, 0), half: new Vector3(0.9, 0.7, 2.2), blasts: [{ at: new Vector3(0, 0.1, -0.6), delay: 0 }] },
  food_cart: { blast: 'genset', name: 'snack cart', hp: 100, radius: 6, damage: 110, middle: new Vector3(0, 0.95, 0), half: new Vector3(0.8, 0.95, 0.55), blasts: [{ at: new Vector3(0, 0.1, 0), delay: 0 }] },
  winch_engine: { blast: 'genset', name: 'winch', hp: 150, radius: 7.5, damage: 140, middle: new Vector3(0, 0.75, 0), half: new Vector3(0.8, 0.75, 1.1), blasts: [{ at: new Vector3(0, 0.1, -0.4), delay: 0 }] },
  food_truck: { blast: 'truck', name: 'food truck', hp: 440, radius: 10, damage: 190, middle: new Vector3(0, 1.4, 0), half: new Vector3(1.05, 1.4, 2.7), blasts: [{ at: new Vector3(0, 0.1, -0.4), delay: 0 }] },
  sedan: { blast: 'tricycle', name: 'car', hp: 280, radius: 8.5, damage: 170, middle: new Vector3(0, 0.75, 0), half: new Vector3(0.95, 0.75, 2.2), blasts: [{ at: new Vector3(0, 0.1, 0.6), delay: 0 }] },
  city_bus: { blast: 'jeepney', name: 'city bus', hp: 620, radius: 12, damage: 210, middle: new Vector3(0, 1.55, 0), half: new Vector3(1.25, 1.55, 5.25), blasts: [{ at: new Vector3(0, 0.1, 1.5), delay: 0 }, { at: new Vector3(0, 0.1, -3.2), delay: 0.28 }] },
  pump_unit: { blast: 'genset', name: 'pump unit', hp: 160, radius: 7.5, damage: 140, middle: new Vector3(0, 0.85, 0), half: new Vector3(0.9, 0.85, 1.3), blasts: [{ at: new Vector3(0, 0.1, -0.3), delay: 0 }] },
  tram_cart: { blast: 'truck', name: 'zoo tram', hp: 260, radius: 8, damage: 160, middle: new Vector3(0, 1.05, 0), half: new Vector3(0.8, 1.05, 2.3), blasts: [{ at: new Vector3(0, 0.1, 0), delay: 0 }] },
  service_cart: { blast: 'genset', name: 'service cart', hp: 170, radius: 7, damage: 130, middle: new Vector3(0, 0.95, 0), half: new Vector3(0.75, 0.95, 1.4), blasts: [{ at: new Vector3(0, 0.1, 0.4), delay: 0 }] },
  timber_stack: { blast: 'genset', name: 'timber stack', hp: 260, radius: 6, damage: 110, surface: 'wood', middle: new Vector3(0, 0.52, 0), half: new Vector3(1.2, 0.52, 0.5), blasts: [{ at: new Vector3(0, 0.1, 0), delay: 0 }] },
};
/** Small fires. */
const SMALL = new Set<Rules['blast']>(['tricycle', 'genset']);
/** Explosions hurt sheet metal far more than people. */
const BLAST_FACTOR = 3;
/** Below this share of its health a vehicle is on fire and will go up by itself. */
const FIRE_AT = 0.25;
const FIRE_SECONDS = 4;
const WRECK_BURNS = 22;

interface Vehicle extends VehicleSpec {
  id: number;
  rules: Rules;
  hp: number;
  alive: boolean;
  wreck: Object3D;
  skin: MeshStandardMaterial;
  matrix: Matrix4;
  inverse: Matrix4;
  burnt: number;
  emit: number;
  /** Fighter who damaged it last. */
  by: number;
}

export interface VehicleBlast extends Explosion { kind: Rules['blast']; name: string; first: boolean; middle: Vector3; along: Vector3   /** Fighter who did the most recent damage. */
  by: number;
}

/** Jeepneys, tricycles and train cars: they take damage, burn, blow up and stay behind as wrecks. */
export class VehicleSystem {
  readonly group = new Group();
  readonly list: Vehicle[] = [];
  onExplosion: ((e: VehicleBlast) => void) | null = null;
  /** Called while something burns: where, how big, and 0 (smoke only) to 1 (open fire). */
  onFire: ((at: Vector3, size: number, heat: number) => void) | null = null;
  private pending: { v: Vehicle; index: number; delay: number }[] = [];

  constructor(private readonly physics: Physics, private readonly destruction: DestructionSystem, specs: VehicleSpec[]) {
    this.load(specs);
  }

  /** Swaps in the vehicles of another map. */
  load(specs: VehicleSpec[]): void {
    for (const v of this.list) {
      v.wreck.removeFromParent();
      v.remains?.hull.dispose();
      for (const p of v.remains?.pieces ?? []) p.geometry.dispose();
      v.skin.dispose();
    }
    this.list.length = 0;
    this.pending = [];
    for (const s of specs) this.add(s);
  }

  materials(): Material[] {
    return this.list.map((v) => v.skin);
  }

  private add(s: VehicleSpec): void {
    const matrix = new Matrix4().compose(s.origin, new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), s.yaw), new Vector3(1, 1, 1));
    const skin = burntMaterial();
    let wreck: Object3D;
    const remains = s.remains === undefined && (s.kind === 'jeepney' || s.kind === 'train') ? blastAssets().wrecks[s.kind] : s.remains ?? null;
    if (!remains) {
      // Small enough to be its own shape: charred, and sagging to one side on burnt-out tyres.
      wreck = new Group();
      const body = s.intact.clone(true);
      body.traverse((o) => { if (o instanceof Mesh) o.material = skin; });
      wreck.add(body);
      const tip = new Matrix4().makeRotationZ(rand(0.09, 0.14)).premultiply(new Matrix4().makeTranslation(-0.3, -0.07, 0)).multiply(new Matrix4().makeTranslation(0.3, 0, 0));
      wreck.matrix.copy(matrix).multiply(tip).multiply(matrix.clone().invert());
      wreck.matrixAutoUpdate = false;
    } else {
      const mesh = new Mesh(remains.hull, skin);
      mesh.castShadow = mesh.receiveShadow = true;
      wreck = mesh;
      wreck.position.copy(s.origin);
      // The game's rails sit a little below the floor its train cars are built from.
      if (s.kind === 'train') wreck.position.y -= 0.3;
      wreck.rotation.y = s.yaw;
    }
    wreck.visible = false;
    this.group.add(wreck);
    const v: Vehicle = {
      ...s, remains, id: this.list.length, rules: RULES[s.kind], hp: RULES[s.kind].hp, alive: true, wreck, skin, matrix, inverse: matrix.clone().invert(), burnt: 0, emit: 0, by: PLAYER,
    };
    this.list.push(v);
    for (const c of s.colliders) this.physics.tags.set(c.handle, { type: 'vehicle', surface: v.rules.surface ?? 'metal', stuff: v.kind === 'timber_stack' ? 'wood' : propStuff(v.kind), vehicleId: v.id });
    for (const p of s.panels) {
      const prop = this.destruction.props[p];
      if (prop) prop.vehicle = v.id;
    }
  }

  damage(id: number, amount: number, by?: number): void {
    const v = this.list[id];
    if (!v?.alive || amount <= 0) return;
    if (by !== undefined) v.by = by;
    v.hp -= amount;
    if (v.hp <= 0) this.ignite(v, 0);
  }

  /** Radial damage, measured to the nearest point of each body. */
  blast(at: Vector3, radius: number, damage: number, by = PLAYER): void {
    const p = new Vector3();
    for (const v of this.list) {
      if (!v.alive) continue;
      p.copy(at).applyMatrix4(v.inverse).sub(v.rules.middle);
      const h = v.rules.half;
      const d = Math.hypot(Math.max(0, Math.abs(p.x) - h.x), Math.max(0, Math.abs(p.y) - h.y), Math.max(0, Math.abs(p.z) - h.z));
      if (d > radius) continue;
      v.by = by;
      v.hp -= damage * BLAST_FACTOR * (1 - d / radius);
      // Neighbours go up one after another, not in the same frame.
      if (v.hp <= 0) this.ignite(v, 0.1 + d * 0.05);
    }
  }

  private ignite(v: Vehicle, delay: number): void {
    v.alive = false;
    v.rules.blasts.forEach((b, index) => this.pending.push({ v, index, delay: delay + b.delay }));
  }

  fixedUpdate(dt: number): void {
    if (dt <= 0) return;
    if (this.pending.length) {
      const due = this.pending.filter((p) => (p.delay -= dt) <= 0);
      if (due.length) this.pending = this.pending.filter((p) => p.delay > 0);
      for (const p of due) this.explode(p.v, p.index);
    }
    const at = new Vector3();
    for (const v of this.list) {
      const share = v.hp / v.rules.hp;
      let heat = -1;
      if (v.alive && share < 0.55) {
        heat = share < FIRE_AT ? 1 : 0;
        if (heat > 0) this.damage(v.id, (v.rules.hp * FIRE_AT * dt) / FIRE_SECONDS);
      } else if (v.burnt > 0) {
        v.burnt -= dt;
        heat = clamp(v.burnt / WRECK_BURNS, 0, 1);
        v.skin.emissiveIntensity = clamp((v.burnt - WRECK_BURNS + 9) / 9, 0, 1) ** 2 * 0.22;
      }
      if (heat < 0) continue;
      v.emit -= dt;
      if (v.emit > 0) continue;
      const long = v.kind === 'train';
      v.emit = long ? 0.05 : 0.09;
      const h = v.rules.half;
      at.set(rand(-0.7, 0.7) * h.x, v.rules.blast === 'tricycle' ? 0 : h.y * rand(0, 0.95), v.kind === 'jeepney' && v.alive ? -h.z * rand(0.6, 0.9) : rand(-0.7, 0.7) * h.z).add(v.rules.middle).applyMatrix4(v.matrix);
      this.onFire?.(at, SMALL.has(v.rules.blast) ? 0.6 : 1, heat);
    }
  }

  private explode(v: Vehicle, index: number): void {
    const b = v.rules.blasts[index];
    if (!b) return;
    const at = b.at.clone().applyMatrix4(v.matrix);
    if (index === 0) {
      v.intact.visible = false;
      v.wreck.visible = true;
      v.burnt = WRECK_BURNS;
      for (const p of v.panels) this.destruction.damage(p, 9999, new Vector3(0, 7, 0), at, v.by);
    }
    if (v.remains) this.throwPieces(v, v.remains, at, index);
    this.onExplosion?.({
      position: at.setY(at.y + 0.9), radius: v.rules.radius, damage: v.rules.damage, kind: v.rules.blast, name: v.rules.name, first: index === 0, by: v.by,
      middle: v.origin.clone(), along: new Vector3(1, 0, 0).applyAxisAngle(new Vector3(0, 1, 0), v.yaw),
    });
  }

  /** Each piece leaves with the blast nearest to it. */
  private throwPieces(v: Vehicle, { pieces }: Wreck, at: Vector3, index: number): void {
    const turn = new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), v.yaw);
    for (const piece of pieces) {
      const nearest = v.rules.blasts.reduce((best, b, i) => (Math.abs(b.at.x - piece.position.x) < Math.abs((v.rules.blasts[best] as { at: Vector3 }).at.x - piece.position.x) ? i : best), 0);
      if (nearest !== index) continue;
      const from = piece.position.clone().applyMatrix4(v.matrix);
      const out = from.clone().sub(at);
      out.y = Math.abs(out.y) * 0.6 + 1.1;
      out.normalize().multiplyScalar(rand(7, 14)).y += rand(1.5, 4);
      this.destruction.throwPiece(piece.geometry, v.skin, from, turn, out);
    }
  }

  restoreAll(): void {
    this.pending = [];
    for (const v of this.list) {
      v.hp = v.rules.hp;
      v.alive = true;
      v.burnt = 0;
      v.skin.emissiveIntensity = 0;
      v.intact.visible = true;
      v.wreck.visible = false;
    }
  }
}
