import { Euler, Matrix4, Quaternion, Vector3 } from 'three';
import { clamp, lerp, smoothstep } from '../core/math';
import type { FingerAngles } from './HandGrips';

/**
 * Putting on an armor plate, as keyframes in first-person space (metres and radians, eye at the origin looking down -Z).
 * The same clip as `equip()` in blender-kit/blender/sabit_loot.py.
 */
type Row = readonly [t: number, ...values: number[]];

/** Middle of the chest as the eye sees it, and the mouth of the plate pocket. */
export const VEST_AT = new Vector3(0, -0.47, -0.14);
const LIP = VEST_AT.y + 0.16;

/** Plate: x, y, z, pitch, yaw, roll. */
const PLATE: readonly Row[] = [
  [0.3, -0.3, -0.6, -0.26, 0.35, 0.55, 0.5], [0.42, -0.19, -0.36, -0.38, 0.15, 0.62, 0.3], [0.56, -0.055, -0.145, -0.47, -0.12, 0.4, 0.04],
  [0.68, -0.04, -0.125, -0.46, -0.16, 0.26, 0], [0.84, -0.004, -0.15, -0.335, 0.1, 0.05, -0.02], [0.92, 0, -0.205, -0.29, 0.03, 0, 0],
  [1.02, 0, -0.338, -0.284, 0, 0, 0], [1.08, 0, -0.352, -0.283, 0, 0, 0], [1.17, 0, -0.352, -0.283, 0, 0, 0], [1.24, 0, -0.488, -0.282, 0, 0, 0],
];
/** Elbow while the hand holds the plate. */
const HOLD_ELBOW: readonly Row[] = [
  [0.3, -0.42, -0.74, 0.02], [0.56, -0.36, -0.46, -0.12], [0.68, -0.36, -0.44, -0.12], [0.92, -0.44, -0.33, -0.1], [1.1, -0.45, -0.36, -0.08],
];
/** The empty hand: wrist, direction of the fingers, back of the hand, elbow. */
const FREE: readonly Row[] = [
  [0, -0.24, -0.4, -0.26, 0.2, -0.5, -0.8, -0.6, 0.6, -0.3, -0.36, -0.7, 0.02], [0.22, -0.33, -0.6, -0.16, 0.1, -0.8, -0.5, -0.8, 0.3, -0.4, -0.42, -0.72, 0.06],
  [1.02, -0.17, -0.27, -0.26, 0.75, -0.2, -0.6, -0.6, 0.3, -0.7, -0.45, -0.34, -0.08], [1.1, -0.105, -0.155, -0.235, 0.8, -0.25, -0.55, -0.15, 0.96, -0.2, -0.42, -0.3, -0.06],
  [1.17, -0.072, -0.168, -0.232, 0.84, -0.12, -0.52, -0.05, 0.99, -0.1, -0.41, -0.32, -0.05], [1.24, -0.07, LIP + 0.03, -0.238, 0.86, -0.06, -0.5, -0.02, 1, -0.06, -0.41, -0.42, -0.05],
  [1.33, -0.085, LIP + 0.07, -0.24, 0.8, -0.2, -0.55, -0.15, 0.97, -0.1, -0.41, -0.4, -0.05], [1.41, -0.068, LIP + 0.031, -0.24, 0.86, -0.04, -0.5, -0.02, 1, -0.04, -0.41, -0.42, -0.05],
  [1.5, -0.095, LIP + 0.06, -0.3, 0.6, -0.1, -0.78, -0.45, 0.85, -0.1, -0.38, -0.44, -0.06], [1.95, -0.1, -0.3, -0.4, 0.4, 0, -0.9, -0.8, 0.5, 0, -0.32, -0.52, -0.1],
];
/** Gun: shift x, y, z and turn x, y, z. It hangs aside, and jumps when the plate is hit home. */
const GUN: readonly Row[] = [
  [0, 0, 0, 0, 0, 0, 0], [0.2, 0.06, -0.075, 0.02, -0.16, 0.1, -0.42], [0.6, 0.075, -0.095, 0.03, -0.22, 0.12, -0.5], [1.02, 0.078, -0.1, 0.032, -0.22, 0.12, -0.5],
  [1.24, 0.08, -0.112, 0.034, -0.25, 0.12, -0.53], [1.36, 0.077, -0.098, 0.032, -0.21, 0.12, -0.49], [1.55, 0.055, -0.07, 0.02, -0.14, 0.08, -0.36], [1.8, -0.002, 0.004, 0, 0.02, 0, 0.03], [1.95, 0, 0, 0, 0, 0, 0],
];
/** Head: pitch, yaw, roll in degrees, and dip in metres. */
const HEAD: readonly Row[] = [
  [0, 0, 0, 0, 0], [0.35, -5, 3, 0.5, 0], [0.6, -11, 2, 1.2, 0], [0.86, -24, 0, 0.6, -0.004], [1.16, -27, 0, 0, -0.004], [1.24, -29.5, 0, -0.8, -0.016], [1.34, -26, 0, 0, -0.005],
  [1.41, -27, 0, -0.5, -0.01], [1.6, -12, 1, 0, 0], [1.85, 0, 0, 0, 0], [1.95, 0, 0, 0, 0],
];

/** Left hand on the upper left edge of the plate, whose body side faces the player. Solved against the model. */
const GRIP_P = new Vector3(-0.1907, 0.058, 0.0023);
const GRIP_Q = new Quaternion(-0.3185, -0.2394, 0.69, 0.6043);
const GRIP_A: FingerAngles = [0.178, -0.403, 0.208, 0.448, 0.317, 1.048, 0.039, 0.536, 0.232, 0.956, -0.004, 0.494, 0.21, 0.874, 0, 0.386, 0.201, 0.847, -0.033, 0.337, 0.187];
const OPEN: FingerAngles = [0.1, 0.1, 0.1, 0.2, 0.2, 0.16, 0.04, 0.24, 0.14, 0.18, 0, 0.26, 0.16, 0.22, -0.01, 0.3, 0.18, 0.28, -0.03, 0.34, 0.2];
const RELAX: FingerAngles = [0.1, 0.1, 0.1, 0.4, 0.35, 0.42, 0.03, 0.55, 0.32, 0.5, 0, 0.62, 0.36, 0.56, -0.01, 0.68, 0.4, 0.62, -0.03, 0.72, 0.42];

const PLATE_EULER = new Euler();
const GLIDE = 0.22;

export const EQUIP_END = 1.95;
/** The palm drives the plate home: from here on the armor counts. */
export const PLATE_HOME_AT = 1.24;
/** The plate comes out of its pouch below the view. */
export const PLATE_OUT_AT = 0.3;
/** Earliest moment another plate can follow. */
export const CHAIN_AT = 1.52;

export type ArmorCue = 'aside' | 'draw' | 'grip' | 'seat' | 'slide' | 'home' | 'pat' | 'back';
export const ARMOR_CUES: readonly (readonly [number, ArmorCue])[] = [
  [0.05, 'aside'], [0.3, 'draw'], [0.58, 'grip'], [0.94, 'seat'], [0.96, 'slide'], [PLATE_HOME_AT, 'home'], [1.41, 'pat'], [1.78, 'back'],
];

/** Smooth path through the rows: passes inner keys without stopping, rests at both ends, and holds still between equal keys. */
function sample(rows: readonly Row[], t: number, out: number[]): number[] {
  const last = rows.length - 1;
  const time = clamp(t, (rows[0] as Row)[0], (rows[last] as Row)[0]);
  let i = 0;
  while (i < last - 1 && time >= (rows[i + 1] as Row)[0]) i++;
  const [a, b] = [rows[i] as Row, rows[i + 1] as Row];
  const [z, c] = [rows[Math.max(0, i - 1)] as Row, rows[Math.min(last, i + 2)] as Row];
  const span = b[0] - a[0];
  const u = (time - a[0]) / span;
  const [u2, u3] = [u * u, u * u * u];
  for (let k = 1; k < a.length; k++) {
    const [pa, pb] = [a[k] as number, b[k] as number];
    const held = Math.abs(pb - pa) < 1e-6;
    const va = i === 0 || held ? 0 : ((pb - (z[k] as number)) / (b[0] - z[0])) * span;
    const vb = i + 1 === last || held ? 0 : (((c[k] as number) - pa) / (c[0] - a[0])) * span;
    out[k - 1] = (2 * u3 - 3 * u2 + 1) * pa + (u3 - 2 * u2 + u) * va + (3 * u2 - 2 * u3) * pb + (u3 - u2) * vb;
  }
  return out;
}

export interface ArmorPose {
  plate: { position: Vector3; rotation: [pitch: number, yaw: number, roll: number] };
  /** Left wrist, its turn (fingers along -Z, back of the hand +Y), finger angles and elbow. */
  wrist: Vector3;
  hand: Quaternion;
  fingers: number[];
  elbow: Vector3;
  /** 0 the hand is on the gun, 1 it is not. */
  away: number;
  gun: [number, number, number, number, number, number];
  /** Radians and metres. */
  head: { pitch: number; yaw: number; roll: number; dip: number };
}

export class ArmorMotion {
  readonly pose: ArmorPose = {
    plate: { position: new Vector3(), rotation: [0, 0, 0] }, wrist: new Vector3(), hand: new Quaternion(), fingers: new Array<number>(OPEN.length).fill(0), elbow: new Vector3(),
    away: 0, gun: [0, 0, 0, 0, 0, 0], head: { pitch: 0, yaw: 0, roll: 0, dip: 0 },
  };
  /** Set while gliding in from another moment: when it began, and how things stood. */
  private from: number | null = null;
  private readonly before = { wrist: new Vector3(), hand: new Quaternion(), fingers: [] as number[], elbow: new Vector3(), gun: [] as number[], head: [0, 0, 0, 0] };
  private readonly row: number[] = [];
  private readonly m = new Matrix4();
  private readonly turn = new Quaternion();
  private readonly held = new Vector3();
  private readonly heldQ = new Quaternion();
  private readonly back = new Vector3();
  private readonly z = new Vector3();

  /** Blends from the present pose into the clip, which is about to jump to `t`. Null starts clean. */
  glide(t: number | null): void {
    this.from = t;
    const { pose, before } = this;
    before.wrist.copy(pose.wrist);
    before.hand.copy(pose.hand);
    before.elbow.copy(pose.elbow);
    before.fingers = [...pose.fingers];
    before.gun = [...pose.gun];
    before.head = [pose.head.pitch, pose.head.yaw, pose.head.roll, pose.head.dip];
  }

  at(t: number): ArmorPose {
    const { pose, row } = this;
    const { plate, head } = pose;
    sample(PLATE, t, row);
    plate.position.fromArray(row);
    plate.rotation = [row[3] as number, row[4] as number, row[5] as number];

    // The empty hand
    sample(FREE, t, row);
    pose.wrist.fromArray(row, 0);
    this.z.fromArray(row, 3).normalize().negate();
    this.back.fromArray(row, 6);
    this.back.addScaledVector(this.z, -this.back.dot(this.z)).normalize();
    pose.hand.setFromRotationMatrix(this.m.makeBasis(new Vector3().crossVectors(this.back, this.z), this.back, this.z));
    pose.elbow.fromArray(row, 9);
    // Flat for the push and the pat, loose on the way there and back.
    const loose = t < 1 ? 1 : 0.4 * (0.4 + 0.6 * smoothstep(1.42, 1.6, t));

    // The hand on the plate
    const hold = smoothstep(0.24, 0.32, t) * (1 - smoothstep(1.02, 1.12, t));
    this.turn.setFromEuler(PLATE_EULER.set(...plate.rotation, 'YXZ'));
    this.held.copy(GRIP_P).applyQuaternion(this.turn).add(plate.position);
    this.heldQ.copy(this.turn).multiply(GRIP_Q);
    pose.wrist.lerp(this.held, hold);
    pose.hand.slerp(this.heldQ, hold);
    sample(HOLD_ELBOW, t, row);
    pose.elbow.lerp(this.back.fromArray(row), hold);
    for (let i = 0; i < OPEN.length; i++) {
      const free = (OPEN[i] as number) * (1 - loose) + (RELAX[i] as number) * loose;
      pose.fingers[i] = free * (1 - hold) + (GRIP_A[i] as number) * hold;
    }
    pose.away = clamp((t - 0.03) / 0.17, 0, 1) * (1 - clamp((t - 1.5) / 0.3, 0, 1));

    sample(GUN, t, row);
    for (let k = 0; k < 6; k++) pose.gun[k] = row[k] as number;
    sample(HEAD, t, row);
    const deg = Math.PI / 180;
    head.pitch = (row[0] as number) * deg;
    head.yaw = (row[1] as number) * deg;
    head.roll = (row[2] as number) * deg;
    head.dip = row[3] as number;
    const mix = this.from === null ? 1 : smoothstep(0, GLIDE, t - this.from);
    if (mix < 1) {
      const b = this.before;
      pose.wrist.lerpVectors(b.wrist, pose.wrist, mix);
      pose.hand.slerpQuaternions(b.hand, pose.hand.clone(), mix);
      pose.elbow.lerpVectors(b.elbow, pose.elbow, mix);
      for (let i = 0; i < pose.fingers.length; i++) pose.fingers[i] = lerp(b.fingers[i] as number, pose.fingers[i] as number, mix);
      for (let i = 0; i < 6; i++) pose.gun[i] = lerp(b.gun[i] as number, pose.gun[i] as number, mix);
      head.pitch = lerp(b.head[0] as number, head.pitch, mix);
      head.yaw = lerp(b.head[1] as number, head.yaw, mix);
      head.roll = lerp(b.head[2] as number, head.roll, mix);
      head.dip = lerp(b.head[3] as number, head.dip, mix);
    }
    return pose;
  }
}
