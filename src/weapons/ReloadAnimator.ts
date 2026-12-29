import { Euler, type Group, Quaternion, Vector3 } from 'three';
import { clamp, damp, smoothstep } from '../core/math';
import { type HandPose, RELOADS, type ReloadClip, type ReloadCue, type ReloadRig } from './ReloadClips';
import type { WeaponId } from './WeaponDefs';
import type { WeaponModel } from './WeaponModelFactory';

/** Monotone cubic through keys: smooth, but it never swings past a pose, so parts do not clip through each other. */
class Track {
  private readonly slopes: number[][];
  constructor(private readonly keys: readonly number[][]) {
    const n = keys.length;
    const width = (keys[0] as number[]).length;
    this.slopes = keys.map(() => new Array<number>(width).fill(0));
    for (let c = 1; c < width; c++) {
      for (let i = 1; i < n - 1; i++) {
        const [a, b, d] = [keys[i - 1] as number[], keys[i] as number[], keys[i + 1] as number[]];
        const s0 = (b[c]! - a[c]!) / (b[0]! - a[0]!);
        const s1 = (d[c]! - b[c]!) / (d[0]! - b[0]!);
        this.slopes[i]![c] = s0 * s1 <= 0 ? 0 : (2 * s0 * s1) / (s0 + s1);
      }
    }
  }

  at(t: number, out: number[]): number[] {
    const k = this.keys;
    let i = 0;
    while (i < k.length - 2 && t > (k[i + 1] as number[])[0]!) i++;
    const [a, b] = [k[i] as number[], k[i + 1] as number[]];
    const h = b[0]! - a[0]!;
    const u = clamp((t - a[0]!) / h, 0, 1);
    const u2 = u * u;
    const u3 = u2 * u;
    for (let c = 1; c < a.length; c++) {
      out[c - 1] = (2 * u3 - 3 * u2 + 1) * a[c]! + (u3 - 2 * u2 + u) * h * this.slopes[i]![c]! + (3 * u2 - 2 * u3) * b[c]! + (u3 - u2) * h * this.slopes[i + 1]![c]!;
    }
    return out;
  }
}

interface Compiled { clip: ReloadClip; gun: Track; mag: Track; hand: Track; action: Track; right: Track | null }
const compile = (clip: ReloadClip): Compiled => ({
  clip, gun: new Track(clip.gun), mag: new Track(clip.mag), hand: new Track(clip.hand), action: new Track(clip.action), right: clip.right ? new Track(clip.right) : null,
});

/** Critically under-damped spring: hits ring for a moment instead of stopping dead. */
class Spring {
  value = 0;
  private velocity = 0;
  constructor(private readonly stiffness: number, private readonly damping: number) {}
  hit(v: number): void { this.velocity += v; }
  step(dt: number): void {
    // Substeps keep the spring stable when a frame is long.
    const n = Math.ceil(Math.min(dt, 0.1) / 0.008);
    for (let i = 0; i < n; i++) {
      const h = Math.min(dt, 0.1) / n;
      this.velocity += (-this.stiffness * this.value - this.damping * this.velocity) * h;
      this.value += this.velocity * h;
    }
  }
}

/** Strength of the jolt each cue sends through the gun: [lift, pitch, roll]. */
const JOLT: Partial<Record<ReloadCue, [number, number, number]>> = {
  release: [0.04, 0.4, 0.5], magOut: [-0.24, -1.1, 0.5], magDrop: [0.1, 0.9, 1.2], align: [0.05, 0.5, -0.4], magIn: [0.62, 2.8, -1.2], tap: [0.26, 1.2, 0.6],
  boltBack: [-0.05, 1.2, 0.8], boltHome: [-0.12, -3, -1.8], settle: [-0.12, -0.7, 0.4],
};
const WEIGHT: Record<WeaponId, number> = { kestrel: 0.8, ar15: 1, volk: 0.9, summit: 1.15 };

/** Poses the hands, magazine, action and weapon for one moment of a reload. */
export class ReloadAnimator {
  /** Gun offset from its normal pose. */
  readonly position = new Vector3();
  private readonly basePosition = new Vector3();
  private readonly baseRotation = new Vector3();
  readonly rotation = new Vector3();
  /** What the body does while the hands work: radians for the camera, view only, never the aim. */
  readonly camera = new Vector3();
  /** 0..1, drives the background blur. */
  attention = 0;
  /** 0..1 while the clip drives the action, else null. */
  action: number | null = null;
  private readonly compiled = new Map<ReloadClip, Compiled>();
  private readonly lift = new Spring(420, 20);
  private readonly pitch = new Spring(330, 17);
  private readonly roll = new Spring(260, 15);
  private readonly tmp: number[] = [];
  private readonly e = new Euler();
  private readonly q = new Quaternion();
  private readonly v = new Vector3();
  private readonly target = new Vector3();
  private readonly targetQ = new Quaternion();

  constructor() {
    for (const rig of Object.values(RELOADS)) for (const clip of [rig.tactical, rig.empty]) this.compiled.set(clip, compile(clip));
  }

  jolt(cue: ReloadCue, id: WeaponId): void {
    const j = JOLT[cue];
    if (!j) return;
    const w = WEIGHT[id];
    this.lift.hit(j[0] * w);
    this.pitch.hit(j[1] * w);
    this.roll.hit(j[2] * w);
  }

  /** `q` is clip time, or null when not reloading. */
  update(id: WeaponId, model: WeaponModel, clip: ReloadClip | null, q: number, dt: number): void {
    for (const s of [this.lift, this.pitch, this.roll]) s.step(dt);
    const rig = RELOADS[id];
    this.attention = damp(this.attention, clip && q < 0.8 ? 1 : 0, clip ? 7 : 5, dt);
    if (clip) {
      const c = this.compiled.get(clip) as Compiled;
      const g = c.gun.at(q, this.tmp);
      this.basePosition.set(g[0]!, g[1]!, g[2]!);
      this.baseRotation.set(g[3]!, g[4]!, g[5]!);
      this.action = c.action.at(q, this.tmp)[0]!;
      this.poseMagazine(rig, model, c, q);
      this.poseHands(rig, model, c, q);
    } else {
      // A broken-off reload glides back to the hip.
      const k = Math.exp(-12 * dt);
      this.basePosition.multiplyScalar(k);
      this.baseRotation.multiplyScalar(k);
      this.action = null;
      this.rest(model);
    }
    this.position.copy(this.basePosition);
    this.rotation.copy(this.baseRotation);
    // The head follows the hands a little, and feels every hit.
    this.camera.x = damp(this.camera.x, this.rotation.x * -0.03, 9, dt) + this.pitch.value * 0.0016;
    this.camera.y = damp(this.camera.y, this.rotation.y * 0.022, 9, dt);
    this.camera.z = damp(this.camera.z, this.rotation.z * 0.035, 8, dt) + this.roll.value * 0.0016;
    this.position.y += this.lift.value;
    this.rotation.x += this.pitch.value * 0.5;
    this.rotation.z += this.roll.value * 0.5;
  }

  private rest(model: WeaponModel): void {
    for (const name of ['mag', 'leftHand', 'rightHand'] as const) {
      const o = model.parts[name];
      if (!o) continue;
      o.position.set(0, 0, 0);
      o.rotation.set(0, 0, 0);
      o.visible = true;
    }
    if (model.parts.gripHand) model.parts.gripHand.visible = false;
    if (model.parts.flatHand) model.parts.flatHand.visible = false;
    this.showRounds(model, true);
  }

  private poseMagazine(rig: ReloadRig, model: WeaponModel, c: Compiled, q: number): void {
    const mag = model.parts.mag;
    const m = c.mag.at(q, this.tmp);
    this.q.setFromEuler(this.e.set(m[3]!, m[4]!, m[5]!));
    // Rotate about the point the hand holds, not about the gun's origin.
    this.target.copy(rig.grip).add(this.v.set(m[0]!, m[1]!, m[2]!));
    this.targetQ.copy(this.q);
    if (!mag) return;
    mag.quaternion.copy(this.q);
    mag.position.copy(this.target).sub(this.v.copy(rig.grip).applyQuaternion(this.q));
    mag.visible = q < c.clip.noMag[0] || q > c.clip.noMag[1];
    this.showRounds(model, c.clip !== rig.empty || q > c.clip.noMag[1]);
  }

  private showRounds(model: WeaponModel, on: boolean): void {
    if (model.rounds) model.rounds.visible = on;
  }

  private poseHands(rig: ReloadRig, model: WeaponModel, c: Compiled, q: number): void {
    let pose: HandPose = 'rest';
    for (const [t, p] of c.clip.poses) if (q >= t) pose = p;
    const h = c.hand.at(q, this.tmp);
    const at = this.v.set(h[0]!, h[1]!, h[2]!);
    const rot = this.q.setFromEuler(this.e.set(h[3]!, h[4]!, h[5]!));
    let held = 0;
    for (const [a, b] of c.clip.hold) held = Math.max(held, smoothstep(a - 0.045, a, q) * (1 - smoothstep(b, b + 0.045, q)));
    at.lerp(this.target, held);
    rot.slerp(this.targetQ, held);
    const { leftHand, gripHand, flatHand, rightHand } = model.parts;
    for (const [name, o] of [['rest', leftHand], ['grip', gripHand], ['flat', flatHand]] as [HandPose, Group | undefined][]) {
      if (!o) continue;
      o.visible = pose === name;
      if (pose !== name) continue;
      o.quaternion.copy(rot);
      o.position.copy(at);
      // The resting hand is modelled in place; the other two are modelled around their own palm.
      if (name === 'rest') o.position.sub(rig.palm.clone().applyQuaternion(rot));
    }
    if (rightHand) {
      const r = c.right?.at(q, this.tmp);
      rightHand.position.set(r?.[0] ?? 0, r?.[1] ?? 0, r?.[2] ?? 0);
      rightHand.rotation.set(r?.[3] ?? 0, r?.[4] ?? 0, r?.[5] ?? 0);
    }
  }
}
