import type { Flight, Tape } from '../game/Tape';
import { AdditiveBlending, Color, Group, type Material, Mesh, MeshBasicMaterial, MeshStandardMaterial, Quaternion, SphereGeometry, Vector3 } from 'three';
import { Layer, type Physics, SOLID } from '../core/Physics';
import { clamp, smoothstep } from '../core/math';
import type { Effects } from '../fx/Effects';
import { PLAYER } from '../game/Match';
import { RocketTrail } from './RocketTrail';
import { WeaponModelFactory } from './WeaponModelFactory';

/** The blast of one rocket: heavier than a Sabog, and enough to wreck a jeepney at the point of impact. */
export const ROCKET = { radius: 9, damage: 250 };
/** Metres per second: thrown out of the tube, then carried by its own motor. */
const LAUNCH = 70;
const CRUISE = 190;
/** Seconds before the motor lights, and how long it takes to reach full speed. */
const LIGHT = 0.1;
const BUILD = 0.45;
/** Seconds of flight after which it blows itself up. */
const LIFE = 3.2;
/** How near it has to pass to be heard tearing by. */
const FLYBY = 11;
/** Metres between two puffs of its trail. */
const PUFF = 3.4;
const NOSE = new Vector3(0, 0, -1);

interface Live {
  taped: Flight | null;
  model: Group;
  flame: Mesh;
  pos: Vector3;
  dir: Vector3;
  /** From the line it is aimed along to where it left the tube. Fades within the first metres. */
  offset: Vector3;
  /** Middle of the drawn rocket. */
  seen: Vector3;
  age: number;
  puff: number;
  lit: boolean;
  trail: RocketTrail | null;
  owner: number;
  side: number;
  /** Share of full speed. Those fired at the player leave time to swing away. */
  pace: number;
  /** Distance to the player's ear a step ago, until it has gone by. */
  near: number;
}

/** Rockets in the air. They live on world time, so Bullet Time makes them crawl. */
export class Rockets {
  readonly group = new Group();
  /** `at` is just off the surface that was hit. */
  onBurst: ((at: Vector3, owner: number, hit: { point: Vector3; normal: Vector3; handle: number; dir: Vector3 } | null) => void) | null = null;
  onLight: ((at: Vector3) => void) | null = null;
  /** Somebody else's rocket has just gone past the player's head. */
  onFlyby: ((at: Vector3) => void) | null = null;
  readonly listener = new Vector3();
  /** Which side a bot is on: a rocket passes its own side by. */
  sideOf: (botId: number) => number = () => 1;
  tape: Tape | null = null;
  private readonly ghosts: { model: Group; flame: Mesh }[] = [];
  private readonly live: Live[] = [];
  private readonly geometry = WeaponModelFactory.flyingRocket();
  private readonly paint = new MeshStandardMaterial({ vertexColors: true, roughness: 0.5, metalness: 0.35 });
  private readonly glow = new MeshBasicMaterial({ color: new Color(9, 4.6, 1.6), transparent: true, blending: AdditiveBlending, depthWrite: false });
  private readonly ball = new SphereGeometry(1, 12, 10);

  private readonly trails = [0, 1, 2].map(() => new RocketTrail());

  constructor(private readonly physics: Physics, private readonly fx: Effects) {
    this.group.add(...this.trails.map((t) => t.mesh));
  }

  materials(): Material[] { return [this.paint]; }
  get count(): number { return this.live.length; }

  private build(): { model: Group; flame: Mesh } {
    const model = new Group();
    const body = new Mesh(this.geometry, this.paint);
    body.castShadow = true;
    const flame = new Mesh(this.ball, this.glow);
    flame.position.z = 0.5;
    flame.visible = false;
    model.add(body, flame);
    this.group.add(model);
    return { model, flame };
  }

  /** Draws these besides the real ones. */
  show(list: { at: Vector3; dir: Vector3; spin: number }[]): void {
    while (this.ghosts.length < list.length) this.ghosts.push(this.build());
    this.ghosts.forEach(({ model, flame }, i) => {
      const r = list[i];
      model.visible = !!r;
      if (!r) return;
      model.position.copy(r.at);
      model.quaternion.setFromUnitVectors(NOSE, r.dir);
      model.rotateZ(r.spin);
      flame.visible = true;
      const s = 0.05 + Math.random() * 0.02;
      flame.scale.set(s, s, s * 4.5);
    });
  }

  /** `from` is the eye; `muzzle` is where the rocket is seen to leave. */
  fire(from: Vector3, muzzle: Vector3, dir: Vector3, owner: number, side: number, pace = 1): void {
    const { model, flame } = this.build();
    this.live.push({ taped: this.tape?.flight(owner) ?? null, model, flame, pos: from.clone(), dir: dir.clone().normalize(), offset: muzzle.clone().sub(from), seen: muzzle.clone(), age: 0, puff: 0, lit: false, trail: null, owner, side, pace, near: owner === PLAYER ? 0 : Infinity });
    this.render();
  }

  fixedUpdate(dt: number): void {
    if (dt <= 0) return;
    for (const t of this.trails) t.update(dt);
    for (let i = this.live.length - 1; i >= 0; i--) {
      const r = this.live[i] as Live;
      r.age += dt;
      if (!r.lit && r.age >= LIGHT) {
        r.lit = r.flame.visible = true;
        this.fx.rocketLight(r.seen, r.dir);
        r.trail = this.trails.find((t) => t.free) ?? null;
        r.trail?.start(r.seen);
        this.onLight?.(r.seen);
      }
      // It drops a little, less once the motor pushes.
      r.dir.y -= (r.lit ? 0.012 : 0.09) * dt;
      r.dir.normalize();
      const step = (LAUNCH + (CRUISE - LAUNCH) * smoothstep(LIGHT, LIGHT + BUILD, r.age)) * r.pace * dt;
      const hit = this.sweep(r, step);
      const go = hit ? hit.distance : step;
      const before = r.seen.clone();
      r.pos.addScaledVector(r.dir, go);
      r.offset.multiplyScalar(Math.exp(-dt * 7));
      r.seen.copy(this.at(r));
      this.trail(r, before);
      if (this.tape) r.taped?.path.push({ t: this.tape.t, at: r.seen.clone(), dir: r.dir.clone() });
      r.trail?.to(r.seen);
      if (r.near > 0) {
        const d = r.seen.distanceTo(this.listener);
        if (d > r.near && r.near < FLYBY) { this.onFlyby?.(r.seen); r.near = 0; } else r.near = d;
      }
      if (hit || r.age > LIFE / r.pace) {
        this.group.remove(r.model);
        this.live.splice(i, 1);
        r.trail?.end(r.seen);
        this.onBurst?.(hit ? hit.point.clone().addScaledVector(hit.normal, 0.25) : r.pos.clone(), r.owner, hit && { ...hit, dir: r.dir.clone() });
      }
    }
  }

  private sweep(r: Live, length: number): { distance: number; point: Vector3; normal: Vector3; handle: number } | null {
    const ignore = new Set<number>();
    const layers = SOLID | Layer.BOT | (r.side === 0 ? 0 : Layer.PLAYER);
    for (let guard = 0; guard < 6; guard++) {
      const hit = this.physics.raycast(r.pos, r.dir, length, layers, ignore);
      if (!hit) return null;
      if (hit.tag.type !== 'bot' || this.sideOf(hit.tag.botId) !== r.side) return hit;
      ignore.add(hit.handle);
    }
    return null;
  }

  /** The spin of the fins turns a slight wobble into a corkscrew. */
  private at(r: Live): Vector3 {
    const w = 0.11 * clamp((r.age - LIGHT) * 2.2, 0, 1);
    const right = new Vector3(-r.dir.z, 0, r.dir.x).normalize();
    const up = new Vector3().crossVectors(right, r.dir);
    return r.pos.clone().add(r.offset).addScaledVector(right, Math.cos(r.age * 21) * w).addScaledVector(up, Math.sin(r.age * 21) * w);
  }

  private trail(r: Live, from: Vector3): void {
    const len = from.distanceTo(r.seen);
    // Far away the puffs are pixels: fewer do.
    const gap = PUFF * (1 + r.age * 1.6);
    for (r.puff += len; r.puff >= gap; r.puff -= gap) {
      this.fx.rocketTrail(r.seen.clone().lerp(from, clamp((r.puff - gap) / Math.max(len, 0.01), 0, 1)).addScaledVector(r.dir, -0.45), r.dir, r.lit);
    }
  }

  render(): void {
    const q = new Quaternion();
    for (const r of this.live) {
      r.model.position.copy(r.seen);
      r.model.quaternion.copy(q.setFromUnitVectors(NOSE, r.dir));
      r.model.rotateZ(r.age * 30);
      const s = 0.05 + Math.random() * 0.02;
      r.flame.scale.set(s, s, s * 4.5);
    }
  }

  clear(): void {
    for (const r of this.live) this.group.remove(r.model);
    this.live.length = 0;
    for (const t of this.trails) t.stop();
  }
}
