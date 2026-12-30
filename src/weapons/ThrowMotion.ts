import { Matrix4, Quaternion, Vector3 } from 'three';
import { clamp } from '../core/math';

/**
 * The grenade throw as keyframes in first-person space (metres, camera at the origin looking down -Z).
 * Each row: time, grenade, direction of the fingers, back of the hand, elbow, then the gun's shift and turn.
 */
type Key = readonly [
  t: number, x: number, y: number, z: number, fx: number, fy: number, fz: number, bx: number, by: number, bz: number, ex: number, ey: number, ez: number,
  gx: number, gy: number, gz: number, grx: number, gry: number, grz: number,
];
const CHANNELS = 18;

/** Down to the pouch, up to the gun hand for the pin, then the arm cocks beside the head. */
const READY: readonly Key[] = [
  [0, -0.15, -0.3, -0.28, 0.3, 0.1, -0.95, -0.6, 0.8, 0.1, -0.3, -0.5, -0.02, 0.01, -0.02, 0, 0.04, -0.02, -0.06],
  [0.1, -0.16, -0.31, -0.28, 0.35, 0.25, -0.9, -0.65, 0.7, 0.2, -0.32, -0.52, -0.04, 0, -0.02, 0.01, 0.1, 0.08, 0.05],
  [0.25, -0.03, -0.1, -0.36, 0.72, 0.38, -0.58, -0.55, 0.45, 0.62, -0.26, -0.33, -0.16, -0.04, 0.004, 0.02, 0.24, 0.26, 0.24],
  [0.31, -0.035, -0.098, -0.36, 0.7, 0.4, -0.58, -0.56, 0.44, 0.62, -0.26, -0.33, -0.16, -0.036, 0.004, 0.02, 0.24, 0.24, 0.22],
  [0.42, -0.15, -0.07, -0.39, 0.42, 0.72, -0.55, -0.72, 0.18, 0.6, -0.29, -0.36, -0.22, 0.045, -0.045, 0.015, 0.08, -0.08, -0.12],
  [0.56, -0.16, -0.058, -0.38, 0.32, 0.8, -0.5, -0.72, 0.12, 0.64, -0.29, -0.37, -0.22, 0.05, -0.05, 0.01, 0.06, -0.1, -0.16],
];

/** Back past the ear, over the top, let go with the arm out, and down across the body. */
const THROW: readonly Key[] = [
  [0, -0.16, -0.058, -0.38, 0.32, 0.8, -0.5, -0.72, 0.12, 0.64, -0.29, -0.37, -0.22, 0.05, -0.05, 0.01, 0.06, -0.1, -0.16],
  [0.09, -0.2, 0.085, -0.25, -0.05, 0.98, 0.12, -0.45, -0.1, 0.88, -0.31, -0.2, -0.1, 0.055, -0.06, 0.03, 0.04, -0.16, -0.24],
  [0.17, -0.07, 0.085, -0.46, 0.14, 0.62, -0.76, -0.3, 0.76, 0.56, -0.22, -0.16, -0.2, 0.06, -0.075, 0.04, -0.02, -0.06, -0.26],
  [0.25, 0, -0.07, -0.52, 0.3, -0.35, -0.88, -0.2, 0.9, -0.4, -0.18, -0.24, -0.26, 0.05, -0.08, 0.04, -0.06, 0.02, -0.22],
  [0.36, -0.02, -0.28, -0.42, 0.3, -0.5, -0.8, -0.3, 0.8, -0.5, -0.2, -0.46, -0.14, 0.03, -0.05, 0.02, 0, 0, -0.1],
  [0.5, -0.04, -0.32, -0.38, 0.4, -0.1, -0.9, -0.5, 0.8, 0, -0.2, -0.5, -0.1, 0.01, -0.02, 0, 0, 0, -0.04],
];

export const PIN_AT = 0.31;
export const READY_AT = 0.46;
export const RELEASE_AT = 0.17;
export const THROW_END = 0.5;

export interface ThrowPose {
  position: Vector3;
  /** Of the hand: fingers along -Z, its back along +Y. */
  hand: Quaternion;
  elbow: Vector3;
  gun: [number, number, number, number, number, number];
}

/** Plays the two clips, and glides from wherever the hand was whenever one starts. */
export class ThrowMotion {
  readonly pose: ThrowPose = { position: new Vector3(), hand: new Quaternion(), elbow: new Vector3(), gun: [0, 0, 0, 0, 0, 0] };
  private readonly now = new Float32Array(CHANNELS);
  private readonly before = new Float32Array(CHANNELS);
  private glide = false;
  private readonly m = new Matrix4();

  /** Call when a clip starts. `fresh` ignores where the hand was. */
  start(fresh: boolean): void {
    this.before.set(this.now);
    this.glide = !fresh;
  }

  at(clip: 'ready' | 'throw', t: number): ThrowPose {
    const keys = clip === 'ready' ? READY : THROW;
    const last = keys.length - 1;
    const time = clamp(t, 0, (keys[last] as Key)[0]);
    let i = 0;
    while (i < last - 1 && time > (keys[i + 1] as Key)[0]) i++;
    const [a, b] = [keys[i] as Key, keys[i + 1] as Key];
    const [z, c] = [keys[Math.max(0, i - 1)] as Key, keys[Math.min(last, i + 2)] as Key];
    const span = b[0] - a[0];
    const u = (time - a[0]) / span;
    const [u2, u3] = [u * u, u * u * u];
    const mix = this.glide ? clamp(t / 0.1, 0, 1) : 1;
    for (let k = 0; k < CHANNELS; k++) {
      const [pa, pb] = [a[k + 1] as number, b[k + 1] as number];
      // The hand runs through the inner keys without stopping, and is at rest at the ends.
      const va = i === 0 ? 0 : ((pb - (z[k + 1] as number)) / (b[0] - z[0])) * span;
      const vb = i + 1 === last ? 0 : (((c[k + 1] as number) - pa) / (c[0] - a[0])) * span;
      const v = (2 * u3 - 3 * u2 + 1) * pa + (u3 - 2 * u2 + u) * va + (3 * u2 - 2 * u3) * pb + (u3 - u2) * vb;
      this.now[k] = v * mix + (this.before[k] as number) * (1 - mix);
    }
    const n = this.now;
    const { pose } = this;
    pose.position.fromArray(n, 0);
    const back = new Vector3().fromArray(n, 6);
    const zAxis = new Vector3().fromArray(n, 3).normalize().negate();
    back.addScaledVector(zAxis, -back.dot(zAxis)).normalize();
    pose.hand.setFromRotationMatrix(this.m.makeBasis(new Vector3().crossVectors(back, zAxis), back, zAxis));
    pose.elbow.fromArray(n, 9);
    for (let k = 0; k < 6; k++) pose.gun[k] = n[12 + k] as number;
    return pose;
  }
}
