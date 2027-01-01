import {
  AdditiveBlending, Color, DynamicDrawUsage, InstancedBufferAttribute, InstancedBufferGeometry, Mesh, PlaneGeometry, ShaderMaterial, Vector3,
} from 'three';
import { Layer, type Physics, type RayHit, SOLID } from '../core/Physics';
import type { DestructionSystem } from '../world/DestructionSystem';
import type { Effects } from '../fx/Effects';
import { bite, stuffOf, toll } from './Cover';
import type { WeaponId } from './WeaponDefs';
import type { Bullet, Tape } from '../game/Tape';

const MAX = 160;
/** Nothing gets through more than this many metres of anything. */
const REACH = 12;

export interface ShotSpec {
  origin: Vector3;
  direction: Vector3;
  speed: number;
  damage: number;
  /** -1 for the player, otherwise the firing bot's fighter number. */
  owner: number;
  /** Rounds pass through everybody on the same side. The player is always on side 0. */
  side: number;
  weapon: WeaponId;
  headMultiplier: number;
  falloffStart: number;
  falloffPerMetre: number;
  impulse: number;
  propDamage: number;
  /** Bodies it may pass through. */
  penetration: number;
  /** How much cover it goes through. See Cover.ts. */
  punch: number;
  color: string;
  width: number;
  /** Where the tracer should appear to start (the muzzle), if not the true origin. */
  visualFrom?: Vector3;
}

interface Shot extends ShotSpec {
  pos: Vector3;
  vel: Vector3;
  travelled: number;
  ignore: Set<number>;
  /** What is left of its punch. */
  left: number;
  /** Props (from 0) and vehicles (below 0) it has been through: they are hit once, however many shapes they have. */
  met: Set<number>;
  throughCover: boolean;
  offset: Vector3;
  whizzed: boolean;
  rgb: Color;
  taped: Bullet | null;
}

export interface ShotHit {
  shot: Readonly<ShotSpec>;
  hit: RayHit;
  damage: number;
  throughCover: boolean;
}

/**
 * Bullets are simulated points swept by a ray every physics step. They live on world time, so Bullet Time
 * makes every round and its tracer visibly crawl through the air.
 */
export class Projectiles {
  readonly mesh: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  onBotHit: ((h: ShotHit, botId: number, head: boolean) => void) | null = null;
  onPlayerHit: ((h: ShotHit) => void) | null = null;
  onVehicleHit: ((h: ShotHit, vehicleId: number, amount: number) => void) | null = null;
  /** Which side a bot is on. */
  sideOf: (botId: number) => number = () => 1;
  onWhiz: ((at: Vector3) => void) | null = null;
  onSurface: ((h: ShotHit) => void) | null = null;
  /** Takes a hit on the map that is more than a hit on a wall. */
  special: ((hit: RayHit, dir: Vector3, damage: number) => boolean) | null = null;
  readonly listener = new Vector3();
  tape: Tape | null = null;
  private shots: Shot[] = [];
  private readonly a = new Float32Array(MAX * 3);
  private readonly b = new Float32Array(MAX * 3);
  private readonly c = new Float32Array(MAX * 4);
  private readonly attrs: InstancedBufferAttribute[];

  constructor(private readonly physics: Physics, private readonly destruction: DestructionSystem, private readonly fx: Effects) {
    const g = new InstancedBufferGeometry();
    const quad = new PlaneGeometry(1, 1);
    g.index = quad.index;
    g.setAttribute('position', quad.getAttribute('position'));
    g.setAttribute('uv', quad.getAttribute('uv'));
    const attr = (n: string, d: Float32Array, s: number): InstancedBufferAttribute => {
      const at = new InstancedBufferAttribute(d, s);
      at.setUsage(DynamicDrawUsage);
      g.setAttribute(n, at);
      return at;
    };
    this.attrs = [attr('iA', this.a, 3), attr('iB', this.b, 3), attr('iC', this.c, 4)];
    this.mesh = new Mesh(g, new ShaderMaterial({
      transparent: true, depthWrite: false, blending: AdditiveBlending,
      vertexShader: /* glsl */ `
        attribute vec3 iA; attribute vec3 iB; attribute vec4 iC; varying vec2 vUv; varying vec3 vCol;
        void main() {
          vUv = uv; vCol = iC.rgb;
          vec4 a = viewMatrix * vec4(iA, 1.0); vec4 b = viewMatrix * vec4(iB, 1.0);
          vec4 p = mix(a, b, uv.x);
          vec2 d = b.xy / max(0.05, -b.z) - a.xy / max(0.05, -a.z);
          vec2 s = length(d) > 1e-5 ? normalize(vec2(-d.y, d.x)) : vec2(0.0, 1.0);
          // Keep distant tracers at least about a pixel wide.
          p.xy += s * position.y * max(iC.w, -p.z * 0.0016) * 2.0;
          p.xy += (length(d) > 1e-5 ? normalize(d) : vec2(1.0, 0.0)) * position.x * iC.w * 2.0;
          gl_Position = projectionMatrix * p;
        }`,
      fragmentShader: /* glsl */ `
        varying vec2 vUv; varying vec3 vCol;
        void main() {
          float side = 1.0 - abs(vUv.y - 0.5) * 2.0;
          float head = smoothstep(0.0, 0.92, vUv.x) * smoothstep(1.0, 0.95, vUv.x);
          float core = pow(side, 4.0);
          gl_FragColor = vec4((vCol * side + vec3(1.0) * core) * head * 4.0, 1.0);
        }`,
    }));
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 21;
  }

  fire(s: ShotSpec): void {
    if (this.shots.length >= MAX) this.shots.shift();
    const rgb = new Color(s.color);
    this.shots.push({
      ...s, pos: s.origin.clone(), vel: s.direction.clone().multiplyScalar(s.speed), travelled: 0, ignore: new Set(), left: s.punch, met: new Set(), throughCover: false,
      offset: s.visualFrom ? s.visualFrom.clone().sub(s.origin) : new Vector3(), whizzed: false, rgb, taped: this.tape?.bullet(s.owner, s.visualFrom ?? s.origin, rgb, s.width) ?? null,
    });
  }

  clear(): void {
    this.shots = [];
  }

  fixedUpdate(dt: number): void {
    const dir = new Vector3();
    this.shots = this.shots.filter((s) => {
      const on = this.advance(s, dir, dt);
      if (s.taped && this.tape) { s.taped.to.copy(s.pos); s.taped.t1 = this.tape.t; }
      return on;
    });
  }

  private advance(s: Shot, dir: Vector3, dt: number): boolean {
      s.vel.y -= 3.5 * dt;
      let remaining = s.vel.length() * dt;
      dir.copy(s.vel).normalize();
      const mask = s.side === 0 ? SOLID | Layer.BOT : SOLID | Layer.PLAYER | Layer.BOT;
      if (s.owner >= 0 && !s.whizzed) {
        const rel = this.listener.clone().sub(s.pos);
        const along = rel.dot(dir);
        if (along > 0 && along < remaining && rel.addScaledVector(dir, -along).length() < 2.2) {
          s.whizzed = true;
          this.onWhiz?.(s.pos.clone().addScaledVector(dir, along));
        }
      }
      for (let guard = 0; guard < 12 && remaining > 0; guard++) {
        const hit = this.physics.raycast(s.pos, dir, remaining, mask, s.ignore);
        if (!hit) {
          s.pos.addScaledVector(dir, remaining);
          s.travelled += remaining;
          break;
        }
        s.travelled += hit.distance;
        remaining -= hit.distance;
        s.pos.copy(hit.point);
        if (!this.resolve(s, hit, dir)) return false;
        s.ignore.add(hit.handle);
      }
      return s.travelled < 320;
  }

  /** Draws these and no others. */
  show(list: { head: Vector3; tail: Vector3; rgb: Color; width: number }[]): void {
    list.slice(0, MAX).forEach((s, i) => {
      s.tail.toArray(this.a, i * 3);
      s.head.toArray(this.b, i * 3);
      this.c.set([s.rgb.r, s.rgb.g, s.rgb.b, s.width], i * 4);
    });
    this.mesh.geometry.instanceCount = Math.min(MAX, list.length);
    for (const a of this.attrs) a.needsUpdate = true;
  }

  render(dt: number): void {
    const tail = new Vector3();
    this.shots.forEach((s, i) => {
      s.offset.multiplyScalar(Math.exp(-dt * 26));
      const speed = s.vel.length();
      const len = Math.min(s.travelled + 0.4, speed * 0.011 + 1.4);
      tail.copy(s.vel).multiplyScalar(-len / speed).add(s.pos).add(s.offset);
      tail.toArray(this.a, i * 3);
      this.b[i * 3] = s.pos.x + s.offset.x;
      this.b[i * 3 + 1] = s.pos.y + s.offset.y;
      this.b[i * 3 + 2] = s.pos.z + s.offset.z;
      this.c.set([s.rgb.r, s.rgb.g, s.rgb.b, s.width], i * 4);
    });
    this.mesh.geometry.instanceCount = this.shots.length;
    for (const a of this.attrs) a.needsUpdate = true;
  }

  /** Lets a round through a whole body: head and torso are separate colliders. */
  private skip(s: Shot, botId: number): void {
    for (const [h, t] of this.physics.tags) if (t.type === 'bot' && t.botId === botId) s.ignore.add(h);
  }

  /** Returns true if the round carries on. */
  private resolve(s: Shot, hit: RayHit, dir: Vector3): boolean {
    const drop = Math.max(0, s.travelled - s.falloffStart) * s.falloffPerMetre;
    const damage = Math.max(s.damage * 0.35, s.damage - drop) * bite(s.left, s.punch);
    const info: ShotHit = { shot: s, hit, damage, throughCover: s.throughCover };
    switch (hit.tag.type) {
      case 'bot':
        if (this.sideOf(hit.tag.botId) === s.side) {
          this.skip(s, hit.tag.botId);
          return true;
        }
        this.onBotHit?.({ ...info, damage: hit.tag.head ? damage * s.headMultiplier : damage }, hit.tag.botId, hit.tag.head);
        if (s.penetration <= 0) return false;
        s.penetration--;
        this.skip(s, hit.tag.botId);
        return true;
      case 'player':
        this.onPlayerHit?.(info);
        return false;
      case 'prop': {
        if (s.met.has(hit.tag.propId)) return this.through(s, hit, dir);
        s.met.add(hit.tag.propId);
        const broke = this.destruction.damage(hit.tag.propId, s.propDamage, dir.clone().multiplyScalar(s.impulse), hit.point, s.owner);
        this.fx.impact(hit.point, hit.normal, hit.tag.surface, broke ? 1.4 : 1, hit.handle);
        const vehicle = this.destruction.props[hit.tag.propId]?.vehicle;
        if (vehicle !== undefined) this.onVehicleHit?.(info, vehicle, damage);
        this.onSurface?.(info);
        // What flies to pieces does not hold a round back for long.
        return this.through(s, hit, dir, broke ? 0.35 : 1);
      }
      case 'vehicle':
        if (s.met.has(-1 - hit.tag.vehicleId)) return this.through(s, hit, dir);
        s.met.add(-1 - hit.tag.vehicleId);
        this.fx.impact(hit.point, hit.normal, 'metal', s.weapon === 'summit' ? 2 : 1, hit.handle);
        this.onVehicleHit?.(info, hit.tag.vehicleId, damage);
        this.onSurface?.(info);
        return this.through(s, hit, dir);
      default:
        if (this.special?.(hit, dir, damage)) return false;
        // Walls overlap: coming out of one inside the next leaves no mark.
        if (hit.normal.lengthSq() < 0.5) return this.through(s, hit, dir);
        this.fx.impact(hit.point, hit.normal, hit.tag.surface, s.weapon === 'summit' ? 2 : 1, hit.handle);
        this.onSurface?.(info);
        return this.through(s, hit, dir);
    }
  }

  /** Whether a round comes out on the far side of what it hit. What it is made of and how thick it is there decide, and both cost it damage. */
  private through(s: Shot, hit: RayHit, dir: Vector3, share = 1): boolean {
    const { tag } = hit;
    if (s.left <= 0 || tag.type === 'bot' || tag.type === 'player') return false;
    const out = this.physics.exit(hit.handle, hit.point, dir, REACH);
    if (!out) return false;
    const stuff = stuffOf(tag);
    const cost = toll(stuff, out.depth) * share;
    if (cost >= s.left) { s.left = 0; return false; }
    s.left -= cost;
    // A pane is no cover.
    if (stuff !== 'glass') s.throughCover = true;
    this.fx.impact(out.point, out.normal, tag.surface, 0.7, hit.handle);
    return true;
  }
}
