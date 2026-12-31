import { Euler, Quaternion, Vector3 } from 'three';
import { clamp, damp, lerp, smoothstep } from '../core/math';
import { GRIPS, type HandGrip } from './HandGrips';
import { JOINTS } from './HandRig';
import { type HandPose, RELOAD_SPEED, RELOADS, type ReloadClip, type ReloadCue, type ReloadRig } from './ReloadClips';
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
  release: [0.04, 0.4, 0.5], stow: [0.03, 0.2, 0.2], magOut: [-0.24, -1.1, 0.5], magDrop: [0.1, 0.9, 1.2], align: [0.05, 0.5, -0.4], magIn: [0.62, 2.8, -1.2], tap: [0.26, 1.2, 0.6],
  boltBack: [-0.05, 1.2, 0.8], boltHome: [-0.12, -3, -1.8], settle: [-0.12, -0.7, 0.4],
};
const WEIGHT: Record<WeaponId, number> = { kestrel: 0.8, ar15: 1, volk: 0.9, summit: 1.15, rpg: 1.3 };

/** Where one hand is going, blended between grips so that it opens, travels and closes instead of switching shape. */
class HandState {
  readonly position = new Vector3();
  readonly rotation = new Quaternion();
  readonly elbow = new Vector3();
  readonly angles = new Array<number>(JOINTS).fill(0);
  private readonly p = new Vector3();
  private readonly q = new Quaternion();
  private readonly e = new Vector3();
  private total = 0;

  begin(): void { this.total = 0; }

  /** Adds a grip carried by an anchor. `open` 0..1 loosens the fingers; `arm` is how the forearm turns, if not with the hand. */
  add(g: HandGrip, at: Vector3, rot: Quaternion, weight: number, open: number, arm = rot): void {
    if (weight < 0.001) return;
    this.total += weight;
    const k = weight / this.total;
    this.p.fromArray(g.p).applyQuaternion(rot).add(at);
    this.q.fromArray(g.q).premultiply(rot);
    this.e.fromArray(g.e).applyQuaternion(arm).add(at);
    if (k === 1) {
      this.position.copy(this.p);
      this.rotation.copy(this.q);
      this.elbow.copy(this.e);
    } else {
      this.position.lerp(this.p, k);
      this.rotation.slerp(this.q, k);
      this.elbow.lerp(this.e, k);
    }
    for (let i = 0; i < JOINTS; i++) {
      let v = g.a[i] as number;
      if (i > 4) {
        // Knuckles and middle joints straighten and the fingers fan out as the hand opens.
        const j = (i - 5) % 4;
        v = j === 1 ? v + open * (0.1 - ((i - 6) / 4) * 0.07) : v * (1 - open * (j === 0 ? 0.62 : 0.5)) + open * 0.12;
      } else if (i > 2) v *= 1 - open * 0.6;
      this.angles[i] = k === 1 ? v : lerp(this.angles[i] as number, v, k);
    }
  }
}

const POSES: HandPose[] = ['rest', 'grip', 'flat', 'knob'];
const ZERO = new Vector3();
const SLACK_THUMB = [0.1, 0.25, 0.1, 0.45, 0.4];
/** Palm down over a bolt knob, relative to the knob. Mirrored, like the other right-hand grips. */
const BOLT_GRIP: HandGrip = {
  p: [-0.0725, 0.0456, 0.0679], q: [-0.096, -0.3196, 0.0947, 0.9379], e: [-0.202, -0.124, 0.338],
  a: [0.1, 0, -0.15, 0.5, 0.6, 0.62, 0.02, 1.15, 0.7, 0.7, 0, 1.2, 0.72, 0.78, 0, 1.25, 0.76, 0.86, -0.02, 1.3, 0.8],
};
/** The Summit's knob with the bolt closed, in gun space. */
const KNOB = new Vector3(0.06, 0.0215, 0.058);
const STILL = new Quaternion();
const AXIS_Z = new Vector3(0, 0, 1);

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
  private readonly left = new HandState();
  private readonly right = new HandState();
  private readonly other = new HandState();
  private readonly weights: Record<HandPose, number> = { rest: 1, grip: 0, flat: 0, knob: 0 };
  /** 0 = finger on the trigger, 1 = laid along the frame. */
  private safe = 0;
  private squeeze = 0;
  /** The right thumb on a slide stop: -1 lifted over it, 1 pressing down. */
  private thumb = 0;
  private press = 0;
  private shown: WeaponModel | null = null;
  private readonly at = new Vector3();
  private readonly rot = new Quaternion();
  private readonly anchor = new Vector3();
  private readonly mirrored = new Quaternion();
  private readonly tmp: number[] = [];
  private readonly e = new Euler();
  private readonly q = new Quaternion();
  private readonly v = new Vector3();
  private readonly target = new Vector3();
  private readonly targetQ = new Quaternion();

  constructor() {
    for (const rig of Object.values(RELOADS)) for (const clip of [rig.loaded, rig.empty]) this.compiled.set(clip, compile(clip));
  }

  jolt(cue: ReloadCue, id: WeaponId): void {
    const j = JOLT[cue];
    if (!j) return;
    const w = WEIGHT[id];
    this.lift.hit(j[0] * w);
    this.pitch.hit(j[1] * w);
    this.roll.hit(j[2] * w);
  }

  /** `q` is seconds into the clip. */
  update(id: WeaponId, model: WeaponModel, clip: ReloadClip | null, q: number, dt: number, firing = false, loaded = true): void {
    for (const s of [this.lift, this.pitch, this.roll]) s.step(dt);
    const rig = RELOADS[id];
    if (this.shown !== model) {
      // A different gun comes up already held.
      this.shown = model;
      this.safe = 0;
      for (const p of POSES) this.weights[p] = p === 'rest' ? 1 : 0;
    }
    this.squeeze = damp(this.squeeze, firing ? 1 : 0, firing ? 45 : 22, dt);
    this.attention = damp(this.attention, clip && q < clip.length * 0.8 ? 1 : 0, clip ? 7 : 5, dt);
    if (clip) {
      const c = this.compiled.get(clip) as Compiled;
      const g = c.gun.at(q, this.tmp);
      this.basePosition.set(g[0]!, g[1]!, g[2]!);
      this.baseRotation.set(g[3]!, g[4]!, g[5]!);
      this.action = c.action.at(q, this.tmp)[0]!;
      this.poseMagazine(rig, model, c, q);
      this.poseHands(id, rig, model, c, q, dt * RELOAD_SPEED);
    } else {
      // A broken-off reload glides back to the hip.
      const k = Math.exp(-12 * dt);
      this.basePosition.multiplyScalar(k);
      this.baseRotation.multiplyScalar(k);
      this.action = null;
      this.rest(id, rig, model, dt, loaded || rig.empty.noMag[0] >= 0);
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

  private rest(id: WeaponId, rig: ReloadRig, model: WeaponModel, dt: number, seated: boolean): void {
    const { mag } = model.parts;
    if (mag) {
      mag.position.set(0, 0, 0);
      mag.rotation.set(0, 0, 0);
      mag.visible = seated;
    }
    this.showRounds(model, true);
    this.setLeft(id, rig, model, 'rest', rig.palm, STILL, 1, dt);
    this.thumb = 0;
    this.setRight(id, model, ZERO, STILL, dt, 0);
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

  private poseHands(id: WeaponId, rig: ReloadRig, model: WeaponModel, c: Compiled, q: number, dt: number): void {
    let pose: HandPose = 'rest';
    for (const [t, p] of c.clip.poses) if (q >= t) pose = p;
    const h = c.hand.at(q, this.tmp);
    this.at.set(h[0]!, h[1]!, h[2]!);
    this.rot.setFromEuler(this.e.set(h[3]!, h[4]!, h[5]!));
    let held = 0;
    let closed = 0;
    for (const [a, b] of c.clip.hold) {
      held = Math.max(held, smoothstep(a - 0.1, a, q) * (1 - smoothstep(b, b + 0.1, q)));
      closed = Math.max(closed, smoothstep(a - 0.07, a + 0.03, q) * (1 - smoothstep(b - 0.015, b + 0.07, q)));
    }
    this.at.lerp(this.target, held);
    this.rot.slerp(this.targetQ, held);
    this.setLeft(id, rig, model, pose, this.at, this.rot, closed, dt);
    const r = c.right?.at(q, this.tmp);
    this.at.set(r?.[0] ?? 0, r?.[1] ?? 0, r?.[2] ?? 0);
    this.rot.setFromEuler(this.e.set(r?.[3] ?? 0, r?.[4] ?? 0, r?.[5] ?? 0));
    const shut = id === 'kestrel' || id === 'rpg' ? c.clip.cues.find(([, cue]) => cue === 'boltHome') : undefined;
    this.thumb = shut ? smoothstep(shut[0] - 0.16, shut[0] - 0.05, q) * (1 - smoothstep(shut[0] + 0.05, shut[0] + 0.2, q)) * (q < shut[0] - 0.02 ? -1 : 1) : 0;
    this.setRight(id, model, this.at, this.rot, dt, q > 0.06 && q < c.clip.length - 0.16 ? 1 : 0);
  }

  private setLeft(id: WeaponId, rig: ReloadRig, model: WeaponModel, pose: HandPose, at: Vector3, rot: Quaternion, closed: number, dt: number): void {
    const s = this.left;
    const away = smoothstep(0.012, 0.075, at.distanceTo(rig.palm));
    s.begin();
    for (const p of POSES) {
      this.weights[p] = damp(this.weights[p], p === pose ? 1 : 0, 20, dt);
      // The resting grip is solved in place; the other two around the point the hand holds.
      const anchor = p === 'rest' ? this.anchor.copy(rig.palm).negate().applyQuaternion(rot).add(at) : at;
      s.add(p === 'knob' ? BOLT_GRIP : GRIPS[id][p], anchor, rot, this.weights[p], p === 'rest' ? away * 0.8 : p === 'grip' ? (1 - closed) * 0.75 : 0, p === 'flat' ? STILL : rot);
    }
    // The arm swings from the shoulder: the elbow follows only part of the way.
    this.anchor.fromArray(GRIPS[id].rest.e);
    s.elbow.lerp(this.anchor, 0.35);
    model.hands.left.reach = 1 + 0.9 * smoothstep(0.35, 0.55, rig.palm.z - at.z);
    model.hands.left.pose(s.position, s.rotation, s.elbow, s.angles);
  }

  /** Lays another pose over the left hand, in the weapon root's space. `weight` 1 replaces it. */
  overrideLeft(model: WeaponModel, grip: HandGrip, at: Vector3, rot: Quaternion, elbow: Vector3, open: number, weight: number): void {
    const s = this.left;
    const o = this.other;
    o.begin();
    o.add(grip, at, rot, 1, open);
    o.elbow.copy(elbow);
    // An opened hand is relaxed, so the thumb falls in beside the fingers instead of sticking out.
    for (let i = 0; i < 5; i++) o.angles[i] = lerp(o.angles[i] as number, SLACK_THUMB[i] as number, open);
    // Shapes blend faster than the path, so the fingers have closed by the time the hand arrives.
    const k = smoothstep(0, 1, weight);
    s.position.lerp(o.position, k);
    s.rotation.slerp(o.rotation, k);
    s.elbow.lerp(o.elbow, k);
    for (let i = 0; i < JOINTS; i++) s.angles[i] = lerp(s.angles[i] as number, o.angles[i] as number, Math.min(1, k * 1.5));
    model.hands.left.pose(s.position, s.rotation, s.elbow, s.angles);
  }

  private setRight(id: WeaponId, model: WeaponModel, at: Vector3, rot: Quaternion, dt: number, busy: number): void {
    const s = this.right;
    const away = smoothstep(0, 0.03, at.length());
    this.safe = damp(this.safe, busy * (1 - away), 14, dt);
    // Grips are stored for a left hand, so the anchor is reflected to match, and the result is reflected back.
    this.anchor.set(-at.x, at.y, at.z);
    this.mirrored.set(rot.x, -rot.y, -rot.z, rot.w);
    s.begin();
    s.add(GRIPS[id].trigger, this.anchor, this.mirrored, 1 - this.safe, 0);
    s.add(GRIPS[id].safe, this.anchor, this.mirrored, this.safe, 0);
    if (away > 0 && id === 'summit') {
      // Follow the knob itself: it lifts, then slides back.
      const open = this.action ?? 0;
      this.anchor.copy(KNOB).applyAxisAngle(AXIS_Z, 0.5 * Math.min(1, open * 3));
      this.anchor.z += open * model.cycle;
      this.anchor.x *= -1;
      s.add(BOLT_GRIP, this.anchor, STILL, away >= 1 ? 1e4 : away / (1 - away), 0);
    }
    this.anchor.fromArray(GRIPS[id].trigger.e);
    s.elbow.lerp(this.anchor, 0.35);
    s.position.x *= -1;
    s.elbow.x *= -1;
    s.rotation.set(s.rotation.x, -s.rotation.y, -s.rotation.z, s.rotation.w);
    const pull = this.squeeze * (1 - this.safe) * (1 - away);
    s.angles[7] = (s.angles[7] as number) + pull * 0.09;
    s.angles[8] = (s.angles[8] as number) + pull * 0.07;
    this.press = damp(this.press, this.thumb, 45, dt);
    s.angles[3] = (s.angles[3] as number) + this.press * 0.22;
    s.angles[4] = (s.angles[4] as number) + this.press * 0.3;
    model.hands.right.pose(s.position, s.rotation, s.elbow, s.angles);
  }
}
