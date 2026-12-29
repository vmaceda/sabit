import {
  BufferAttribute, BufferGeometry, ConeGeometry, DoubleSide, DynamicDrawUsage, Group, Mesh, MeshBasicMaterial, type PerspectiveCamera, Quaternion, Vector3,
} from 'three';
import type { EventBus } from '../core/EventBus';
import { type Physics, SOLID } from '../core/Physics';
import { clamp, dirFromAngles } from '../core/math';
import type { InputManager } from '../input/InputManager';

export const HOOK_RANGE = 78;
const HOOK_MIN = 3.5;
const HOOK_SPEED = 170;
const REEL_SPEED = 26;
const REEL_ACCEL = 48;
const DUAL_ACCEL = 74;
const SPRING_K = 34;
const DETACH_DISTANCE = 2.3;
const SEGMENTS = 22;

export type Side = 'left' | 'right';

export interface HookTarget {
  point: Vector3;
  normal: Vector3;
  handle: number;
}

export interface Hook {
  side: Side;
  state: 'idle' | 'flying' | 'latched';
  /** Best surface this launcher could hit right now. */
  target: HookTarget | null;
  anchor: Vector3;
  normal: Vector3;
  handle: number;
  tip: Vector3;
  length: number;
  held: number;
  blocked: number;
  slackWave: number;
  tapMode: boolean;
}

/** What the zip-line needs from the player body. */
export interface ZipBody {
  position: Vector3;
  velocity: Vector3;
  yaw: number;
  pitch: number;
  moveY: number;
}

/** Search fan per launcher: outward yaw and upward pitch, best first. */
const FAN: [number, number][] = [
  [0.1, 0.03], [0.16, 0.12], [0.04, 0.02], [0.24, 0.1], [0.1, 0.24], [0.24, 0.26], [0.36, 0.18], [0.06, 0.4], [0.4, 0.4], [0.2, -0.08],
];

export class Cable {
  readonly mesh: Mesh;
  private readonly pos = new Float32Array((SEGMENTS + 1) * 6);
  private readonly attr: BufferAttribute;

  constructor() {
    const g = new BufferGeometry();
    this.attr = new BufferAttribute(this.pos, 3);
    this.attr.setUsage(DynamicDrawUsage);
    g.setAttribute('position', this.attr);
    const idx: number[] = [];
    for (let i = 0; i < SEGMENTS; i++) idx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 2, i * 2 + 1, i * 2 + 3);
    g.setIndex(idx);
    this.mesh = new Mesh(g, new MeshBasicMaterial({ color: '#8fa3ad', side: DoubleSide }));
    this.mesh.frustumCulled = false;
    this.mesh.visible = false;
  }

  /** Camera-facing ribbon with sag when slack and a travelling whip wave while the hook flies. */
  update(a: Vector3, b: Vector3, eye: Vector3, sag: number, wave: number, time: number): void {
    const dir = new Vector3().subVectors(b, a);
    const len = dir.length();
    if (len < 0.01) return;
    dir.divideScalar(len);
    const side = new Vector3(-dir.z, 0, dir.x);
    if (side.lengthSq() < 1e-4) side.set(1, 0, 0);
    side.normalize();
    const p = new Vector3();
    const w = new Vector3();
    for (let i = 0; i <= SEGMENTS; i++) {
      const t = i / SEGMENTS;
      p.lerpVectors(a, b, t);
      const env = Math.sin(t * Math.PI);
      p.y -= sag * env;
      p.addScaledVector(side, Math.sin(t * 24 - time * 42) * wave * env);
      w.subVectors(eye, p);
      const d = w.length();
      w.cross(dir).normalize().multiplyScalar(Math.max(0.011, d * 0.0011));
      this.pos.set([p.x + w.x, p.y + w.y, p.z + w.z, p.x - w.x, p.y - w.y, p.z - w.z], i * 6);
    }
    this.attr.needsUpdate = true;
  }
}

/** Dual hip-mounted ODM launchers: independent hooks, spring tension, swing, reel and midpoint pull. */
export class ZipLineSystem {
  readonly group = new Group();
  readonly hooks: [Hook, Hook];
  onLaunch: ((side: Side) => void) | null = null;
  onDetach: ((side: Side) => void) | null = null;
  private readonly cables = [new Cable(), new Cable()] as const;
  private readonly tips: [Mesh, Mesh];
  private time = 0;

  constructor(private readonly physics: Physics, private readonly events: EventBus, private readonly input: InputManager) {
    const make = (side: Side): Hook => ({
      side, state: 'idle', target: null, anchor: new Vector3(), normal: new Vector3(), handle: -1, tip: new Vector3(), length: 0, held: 0, blocked: 0, slackWave: 0, tapMode: false,
    });
    this.hooks = [make('left'), make('right')];
    const tip = (): Mesh => {
      const g = new ConeGeometry(0.05, 0.24, 6);
      g.rotateX(Math.PI / 2);
      const m = new Mesh(g, new MeshBasicMaterial({ color: '#d8e4ea' }));
      m.visible = false;
      return m;
    };
    this.tips = [tip(), tip()];
    this.group.add(this.cables[0].mesh, this.cables[1].mesh, ...this.tips);
  }

  get attached(): number {
    return (this.hooks[0].state === 'latched' ? 1 : 0) + (this.hooks[1].state === 'latched' ? 1 : 0);
  }

  detach(h: Hook): void {
    if (h.state === 'idle') return;
    h.state = 'idle';
    h.handle = -1;
    this.onDetach?.(h.side);
  }

  /** Cut both lines, keeping every bit of momentum. */
  cut(): boolean {
    const any = this.hooks.some((h) => h.state !== 'idle');
    for (const h of this.hooks) this.detach(h);
    return any;
  }

  reset(): void {
    this.cut();
    for (const h of this.hooks) h.target = null;
  }

  /** Per-frame: targeting, trigger edges and visuals. */
  update(dt: number, body: ZipBody, camera: PerspectiveCamera): void {
    this.time += dt;
    const eye = camera.position;
    this.hooks.forEach((h, i) => {
      const action = i === 0 ? 'hookL' : 'hookR';
      this.acquire(h, i === 0 ? 1 : -1, eye, body.yaw, body.pitch);
      if (this.input.pressed(action)) {
        if (h.state !== 'idle' && h.tapMode) this.detach(h);
        else if (h.target) this.launch(h, camera, i);
      }
      if (this.input.held(action)) h.held += dt;
      if (this.input.released(action)) {
        // A quick tap leaves the hook latched until the next tap; a hold releases with the button.
        if (h.state !== 'idle' && h.held > 0.24) this.detach(h);
        else h.tapMode = true;
      }

      const cable = this.cables[i as 0 | 1];
      const tip = this.tips[i as 0 | 1];
      const on = h.state !== 'idle';
      cable.mesh.visible = tip.visible = on;
      if (on) {
        const start = this.launcher(camera, i);
        const dist = start.distanceTo(h.tip);
        h.slackWave = Math.max(0, h.slackWave - dt * (h.state === 'latched' ? 4 : 0.4));
        cable.update(start, h.tip, eye, h.state === 'latched' ? clamp((h.length - dist) * 0.35, 0, 2.5) : 0.2, 0.3 * h.slackWave, this.time);
        tip.position.copy(h.tip);
        tip.quaternion.setFromUnitVectors(new Vector3(0, 0, 1), new Vector3().subVectors(h.tip, start).normalize());
      }
    });
  }

  /** Physics: runs on player time, before the character controller moves. */
  fixedUpdate(dt: number, body: ZipBody): void {
    const chest = new Vector3(body.position.x, body.position.y + 1.05, body.position.z);
    const v = body.velocity;
    const pulls: { h: Hook; dir: Vector3; dist: number }[] = [];
    for (const h of this.hooks) {
      if (h.state === 'flying') {
        const to = new Vector3().subVectors(h.anchor, h.tip);
        const d = to.length();
        const step = HOOK_SPEED * dt;
        if (d <= step) {
          h.tip.copy(h.anchor);
          h.state = 'latched';
          h.length = chest.distanceTo(h.anchor);
          h.blocked = 0;
          this.events.emit('hookLatched', { side: h.side, position: h.anchor.clone() });
        } else {
          h.tip.addScaledVector(to, step / d);
        }
      }
      if (h.state !== 'latched') continue;
      // The anchor's collider vanished: the cover it was sunk into has been destroyed.
      if (!this.physics.tags.has(h.handle)) { this.detach(h); continue; }
      const dir = new Vector3().subVectors(h.anchor, chest);
      const dist = dir.length();
      dir.divideScalar(Math.max(dist, 1e-4));
      if (dist < DETACH_DISTANCE) {
        // Arriving at a wall: hop, so the momentum carries over the lip instead of dying on it.
        if (Math.abs(h.normal.y) < 0.5) v.y = Math.max(v.y, 8.5);
        this.detach(h);
        continue;
      }
      const seen = this.physics.raycast(chest, dir, dist - 0.4, SOLID);
      h.blocked = seen && seen.handle !== h.handle ? h.blocked + dt : 0;
      if (h.blocked > 0.7) { this.detach(h); continue; }
      pulls.push({ h, dir, dist });
    }
    if (pulls.length === 0) return;

    // Pulling back on the stick pays out line for a pure pendulum swing.
    const reeling = body.moveY > -0.5;
    if (pulls.length === 2) {
      const [a, b] = pulls as [(typeof pulls)[0], (typeof pulls)[0]];
      const mid = new Vector3().addVectors(a.h.anchor, b.h.anchor).multiplyScalar(0.5).sub(chest);
      const d = mid.length();
      if (d > 0.5) {
        mid.divideScalar(d);
        if (reeling) v.addScaledVector(mid, DUAL_ACCEL * clamp(d / 9, 0.25, 1) * dt);
        // Two lines stabilise the flight path: bleed off drift across it, never speed along it.
        const along = v.dot(mid);
        const drift = v.clone().addScaledVector(mid, -along);
        v.addScaledVector(drift, -(1 - Math.exp(-2.6 * dt)));
      }
    }
    for (const { h, dir, dist } of pulls) {
      if (reeling) {
        h.length = Math.max(DETACH_DISTANCE * 0.8, Math.min(h.length, dist) - REEL_SPEED * dt * 0.5);
        if (pulls.length === 1) v.addScaledVector(dir, REEL_ACCEL * clamp(dist / 8, 0.35, 1) * dt);
      }
      const stretch = dist - h.length;
      if (stretch > 0) {
        // Taut: cancel motion away from the anchor (leaving the tangential swing intact), then spring back.
        const outward = -v.dot(dir);
        if (outward > 0) v.addScaledVector(dir, outward * (1 - Math.exp(-16 * dt)));
        v.addScaledVector(dir, Math.min(stretch * SPRING_K, 70) * dt * (pulls.length === 2 ? 0.45 : 0.7));
      }
    }
  }

  private launch(h: Hook, camera: PerspectiveCamera, i: number): void {
    const t = h.target;
    if (!t) return;
    h.state = 'flying';
    h.anchor.copy(t.point);
    h.normal.copy(t.normal);
    h.handle = t.handle;
    h.tip.copy(this.launcher(camera, i));
    h.held = 0;
    h.tapMode = false;
    h.slackWave = 1;
    this.onLaunch?.(h.side);
  }

  private launcher(camera: PerspectiveCamera, i: number): Vector3 {
    return new Vector3(i === 0 ? -0.3 : 0.3, -0.42, -0.35).applyQuaternion(camera.getWorldQuaternion(new Quaternion())).add(camera.position);
  }

  /** First surface in the fan that is in range wins, so the lock follows where you look. */
  private acquire(h: Hook, sign: number, eye: Vector3, yaw: number, pitch: number): void {
    for (const [oy, op] of FAN) {
      const dir = dirFromAngles(yaw + oy * sign, clamp(pitch + op, -1.5, 1.5));
      const hit = this.physics.raycast(eye, dir, HOOK_RANGE, SOLID);
      if (!hit || hit.distance < HOOK_MIN) continue;
      // Hooking the ground underfoot is never what anyone wants.
      if (hit.normal.y > 0.7 && hit.point.y < eye.y - 1 && pitch > -0.45) continue;
      h.target = { point: hit.point, normal: hit.normal, handle: hit.handle };
      return;
    }
    h.target = null;
  }
}
