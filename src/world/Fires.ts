import { Vector3 } from 'three';
import type { SurfaceKind } from '../core/EventBus';
import { Layer, type Physics } from '../core/Physics';
import type { Flames } from '../fx/Flames';
import { clamp } from '../core/math';

/** More than this burn at no time. */
export const MAX_FIRES = 18;
/** Two fires are never closer than this. */
export const APART = 1.15;
/** Seconds of fuel. Timber feeds a fire, anything else only what lies on it. */
export const FUEL: Record<SurfaceKind, number> = { wood: 26, concrete: 15, asphalt: 9, metal: 0, glass: 0 };
/** How likely fire takes to it, when it reaches it. */
const TAKES: Record<SurfaceKind, number> = { wood: 1, concrete: 0.3, asphalt: 0.05, metal: 0, glass: 0 };
const REACH = 2.7;

export interface Fire {
  at: Vector3;
  normal: Vector3;
  kind: SurfaceKind;
  age: number;
  fuel: number;
  /** Seconds until it tries to spread. */
  next: number;
  emit: number;
  /** Fighter who started it. */
  by: number;
  /** How many fires it is away from the first. */
  far: number;
  seed: number;
}

/** 0 when it has just caught or is going out, 1 in full blaze. */
export const heat = (f: Pick<Fire, 'age' | 'fuel'>): number => clamp(Math.min(0.25 + f.age / 2.2, (f.fuel - f.age) / 4), 0, 1);

/** Fires on walls, floors and roofs. They creep over timber, set off what stands beside them and die where there is nothing to burn. */
export class Fires {
  readonly list: Fire[] = [];
  /** 0..1, how hard it rains on them. */
  rain = 0;
  /** One lick: where, which way is out, how big, how hot. */
  onLick: ((f: Fire, heat: number) => void) | null = null;
  /** Twice a second for each: whoever is this close is burnt. */
  onHeat: ((f: Fire, heat: number) => void) | null = null;
  onCatch: ((f: Fire) => void) | null = null;
  private tick = 0;

  constructor(private readonly physics: Pick<Physics, 'raycast'>, private readonly random: () => number = Math.random) {}

  /** Sets fire to up to `n` places around a point. */
  start(at: Vector3, n: number, reach: number, by: number): void {
    const { random } = this;
    // Timber first, if there is any.
    for (let tries = 0; tries < 30 && n > 0; tries++) {
      const way = new Vector3(random() * 2 - 1, tries % 2 ? -1 : random() * 1.2 - 0.6, random() * 2 - 1).normalize();
      if (this.reach(at, way, reach, by, 0, 5, tries < 18)) n--;
    }
  }

  /** `eager` makes even stone take: something else is burning on it. */
  private reach(from: Vector3, way: Vector3, far: number, by: number, step: number, eager = 1, timber = false): boolean {
    if (this.list.length >= MAX_FIRES) return false;
    const hit = this.physics.raycast(from, way, far, Layer.STATIC | Layer.PROP);
    if (!hit || (hit.tag.type !== 'static' && hit.tag.type !== 'prop')) return false;
    const kind = hit.tag.surface;
    // The underside of things is left to the flames below.
    if (timber && kind !== 'wood') return false;
    if (hit.normal.y < -0.6 || hit.distance < 0.05 || this.random() > TAKES[kind] * eager) return false;
    if (this.list.some((f) => f.at.distanceTo(hit.point) < APART)) return false;
    const fire: Fire = { at: hit.point.clone().addScaledVector(hit.normal, 0.08), normal: hit.normal.clone(), kind, age: 0, fuel: FUEL[kind] * (0.75 + this.random() * 0.5) , next: 2 + this.random() * 3, emit: 0, by, far: step, seed: this.random() };
    this.list.push(fire);
    this.onCatch?.(fire);
    return true;
  }

  /** What burnt there is gone. */
  clearBox(min: readonly number[], max: readonly number[]): void {
    this.drop((p) => [p.x, p.y, p.z].every((v, k) => v > (min[k] as number) - 0.4 && v < (max[k] as number) + 0.4));
  }

  /** Puts out what has lost the thing it burnt on. */
  prune(): void {
    this.drop((p) => { const f = this.list.find((o) => o.at === p) as Fire; return !this.physics.raycast(f.at.clone().addScaledVector(f.normal, 0.1), f.normal.clone().negate(), 0.5, Layer.STATIC | Layer.PROP); });
  }

  clearAround(at: Vector3, r: number): void { this.drop((p) => p.distanceTo(at) < r); }

  private drop(where: (p: Vector3) => boolean): void {
    for (let i = this.list.length - 1; i >= 0; i--) if (where((this.list[i] as Fire).at)) this.list.splice(i, 1);
  }

  clear(): void { this.list.length = 0; }

  show(flames: Flames, dt: number): void {
    flames.begin(dt);
    for (const f of this.list) flames.put(f.at, f.normal, flameSize(f), heat(f), f.seed);
    flames.end();
  }

  fixedUpdate(dt: number): void {
    if (dt <= 0 || !this.list.length) return;
    this.tick -= dt;
    const burns = this.tick <= 0;
    if (burns) this.tick = 0.5;
    for (let i = this.list.length - 1; i >= 0; i--) {
      const f = this.list[i] as Fire;
      // Rain puts it out, slowly.
      f.age += dt * (1 + this.rain * 1.4);
      if (f.age >= f.fuel) { this.list.splice(i, 1); continue; }
      const h = heat(f);
      f.emit -= dt;
      if (f.emit <= 0) { f.emit = 0.075; this.onLick?.(f, h); }
      if (burns) {
        // The crate it fed on has gone to pieces, or the wall has.
        if (f.age > 0.6 && !this.physics.raycast(f.at.clone().addScaledVector(f.normal, 0.1), f.normal.clone().negate(), 0.6, Layer.STATIC | Layer.PROP)) { this.list.splice(i, 1); continue; }
        this.onHeat?.(f, h);
      }
      f.next -= dt;
      if (f.next > 0) continue;
      f.next = 1.6 + this.random() * 2.6;
      if (h < 0.7 || f.far > (f.kind === 'wood' ? 8 : 3)) continue;
      // Fire climbs: it looks for something above and to the side of it first.
      const from = f.at.clone().addScaledVector(f.normal, 0.5);
      for (let k = 0; k < 7; k++) {
        const way = new Vector3(this.random() * 2 - 1, this.random() * 1.6 - 0.5, this.random() * 2 - 1).addScaledVector(f.normal, -0.7).normalize();
        if (this.reach(from, way, REACH, f.by, f.far + 1)) break;
      }
    }
  }
}

/** How big the flames are on a wall, a floor or a post. */
export const flameSize = (f: Pick<Fire, 'kind'>): number => (f.kind === 'wood' ? 0.66 : 0.46);
