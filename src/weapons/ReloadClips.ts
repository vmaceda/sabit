import { Vector3 } from 'three';
import type { WeaponId } from './WeaponDefs';

/**
 * Reload choreography. Everything is in gun space (metres, +x right, +y up, -z towards the muzzle) and in seconds, as long as a practised shooter takes.
 * Every reload shows the whole handling: old magazine out, new one in, action worked. With rounds left the action starts closed, so a hand has to draw it.
 */
export type HandPose = 'rest' | 'grip' | 'flat' | 'knob';
export type ReloadCue = 'cloth' | 'release' | 'magOut' | 'magDrop' | 'stow' | 'pouch' | 'align' | 'magIn' | 'tap' | 'boltBack' | 'boltHome' | 'settle';
type Six = [x: number, y: number, z: number, rx: number, ry: number, rz: number];
type Key<N extends number[]> = [t: number, ...v: N];

/** How much faster the clips play than they are written: a fight does not wait for a tidy reload. */
export const RELOAD_SPEED = 1.2;

export interface ReloadClip {
  /** Seconds, before RELOAD_SPEED. */
  length: number;
  /** Offset of the whole weapon from its hip pose. */
  gun: Key<Six>[];
  /** Offset of the magazine from its seated pose, rotating about the point where the hand holds it. */
  mag: Key<Six>[];
  /** Palm of the left hand. Ignored while it holds the magazine. */
  hand: Key<Six>[];
  hold: [from: number, to: number][];
  poses: [t: number, pose: HandPose][];
  /** While true there is no magazine to see: it is in the pouch, or on the ground. From below 0, there is none in the gun to begin with. */
  noMag: [from: number, to: number];
  /** 0 = action closed, 1 = as far as a shot throws it. A hand can draw it further. */
  action: Key<[number]>[];
  /** Right hand leaving the grip, for the bolt handle. */
  right?: Key<Six>[];
  cues: [t: number, cue: ReloadCue][];
  /** Rounds count from here on. */
  commit: number;
  /** Where to pick up again if the reload was broken off with the magazine out. */
  resume: number;
}

/** One gun's choreography as it is written: the reload of an empty gun. */
type RigBase = Omit<ReloadRig, 'loaded'>;

export interface ReloadRig {
  /** Palm position of the resting support hand. */
  palm: Vector3;
  /** Where the hand holds the magazine, and the half width and half depth it closes around. */
  grip: Vector3;
  half: [width: number, depth: number];
  /** With rounds still in the gun. */
  loaded: ReloadClip;
  empty: ReloadClip;
}

const O: Six = [0, 0, 0, 0, 0, 0];

/** Straight-pull magazine change. Empty: the bolt is held open, so the palm hits the catch on the left of the receiver. */
const ar15: RigBase = {
  palm: new Vector3(0, -0.006, -0.265), grip: new Vector3(0, -0.118, -0.102), half: [0.0125, 0.03],
  empty: {
    length: 2.45,
    gun: [
      [0, ...O], [0.16, -0.045, 0.112, -0.08, 0.192, 0.08, 0.14], [0.27, -0.066, 0.136, -0.098, 0.36, 0.26, -0.62], [0.41, -0.06, 0.136, -0.094, 0.348, 0.25, -0.5],
      [0.82, -0.058, 0.139, -0.092, 0.36, 0.25, -0.38], [1.08, -0.06, 0.124, -0.08, 0.312, 0.23, -0.36], [1.24, -0.058, 0.155, -0.11, 0.36, 0.21, -0.32], [1.418, -0.056, 0.118, -0.079, 0.264, 0.3, -0.24],
      [1.537, -0.058, 0.115, -0.079, 0.252, 0.33, -0.2], [1.592, -0.044, 0.109, -0.072, 0.24, 0.25, -0.08], [1.82, -0.036, 0.078, -0.052, 0.156, 0.14, -0.06], [2.111, -0.012, 0.019, -0.02, 0, 0.02, -0.03],
      [2.305, -0.002, -0.003, 0, -0.012, 0, 0.008], [2.45, ...O],
    ],
    mag: [
      [0, ...O], [0.212, ...O], [0.27, -0.004, -0.07, 0.006, 0.1, 0, 0], [0.29, -0.008, -0.11, 0.01, 0.16, 0, 0.05],
      [0.5, -0.11, -0.3, 0.12, 0.6, 0, 0.6], [0.74, -0.11, -0.3, 0.12, 0.5, 0, 0.5], [0.98, -0.022, -0.125, 0.026, 0.24, 0, 0.16], [1.09, 0, -0.058, 0.006, 0.06, 0, 0.02],
      [1.147, 0, -0.05, 0.002, 0.02, 0, 0], [1.24, ...O], [2.45, ...O],
    ],
    hand: [
      [0, 0, -0.006, -0.265, 0, 0, 0], [0.112, -0.05, -0.07, -0.2, 0.1, 0, 0.2], [0.35, -0.13, -0.33, -0.02, 0.4, 0, 0.5], [0.62, -0.11, -0.418, 0.018, 0.5, 0, 0.5],
      [1.3, 0, -0.118, -0.102, 0, 0, 0], [1.42, -0.09, -0.05, -0.05, -0.3, 0, 0.2], [1.52, -0.062, -0.008, -0.045, -0.6, 0, 0.1], [1.58, -0.021, -0.004, -0.045, -0.65, 0, 0],
      [1.66, -0.032, -0.006, -0.05, -0.6, 0, 0], [1.8, -0.07, -0.035, -0.13, -0.3, 0, 0.1], [2.05, -0.02, -0.02, -0.25, 0, 0, 0.04], [2.16, 0, -0.006, -0.265, 0, 0, 0],
      [2.45, 0, -0.006, -0.265, 0, 0, 0],
    ],
    hold: [[0.71, 1.3]], poses: [[0, 'rest'], [0.13, 'grip'], [1.36, 'flat'], [1.84, 'rest']], noMag: [0.29, 0.68],
    action: [[0, 1], [1.58, 1], [1.6, 0], [2.45, 0]],
    cues: [[0.04, 'cloth'], [0.2, 'release'], [0.29, 'magDrop'], [0.5, 'pouch'], [1.1, 'align'], [1.234, 'magIn'], [1.58, 'boltHome'], [2.218, 'settle']],
    commit: 1.24, resume: 0.68,
  },
};

/** Fifty-round drum. Empty: the handle on the left is drawn to its stop and let go. */
const volk: RigBase = {
  palm: new Vector3(0, -0.012, -0.15), grip: new Vector3(0, -0.074, -0.086), half: [0.032, 0.044],
  empty: {
    length: 2.95,
    gun: [
      [0, ...O], [0.152, -0.05, 0.113, -0.052, 0.168, 0.1, 0.12], [0.27, -0.068, 0.133, -0.062, 0.36, 0.3, -0.62], [0.47, -0.062, 0.131, -0.054, 0.324, 0.3, -0.48],
      [0.908, -0.062, 0.131, -0.052, 0.324, 0.32, -0.42], [1.177, -0.064, 0.119, -0.046, 0.288, 0.3, -0.4], [1.34, -0.062, 0.151, -0.069, 0.348, 0.25, -0.33], [1.677, -0.05, 0.102, -0.046, 0.168, -0.06, 0.14],
      [1.869, -0.05, 0.102, -0.048, 0.168, -0.1, 0.18], [2.02, -0.05, 0.107, -0.029, 0.264, -0.16, 0.24], [2.095, -0.047, 0.096, -0.049, 0.096, -0.06, 0.1], [2.504, -0.012, 0.017, -0.014, 0, 0.02, -0.02],
      [2.744, -0.002, -0.003, 0, -0.012, 0, 0.008], [2.95, ...O],
    ],
    mag: [
      [0, ...O], [0.22, ...O], [0.295, -0.004, -0.06, -0.01, -0.1, 0, 0.05], [0.32, -0.008, -0.1, -0.01, -0.14, 0, 0.1],
      [0.5, -0.13, -0.32, 0.12, 0.2, 0, 0.7], [0.8, -0.13, -0.32, 0.12, 0.2, 0, 0.6], [1.06, -0.03, -0.11, -0.012, -0.22, 0, 0.2], [1.188, 0, -0.044, -0.01, -0.12, 0, 0.02],
      [1.34, ...O], [2.95, ...O],
    ],
    hand: [
      [0, 0, -0.012, -0.15, 0, 0, 0], [0.108, -0.07, -0.08, -0.1, 0.1, 0, 0.2], [0.35, -0.14, -0.32, 0, 0.3, 0, 0.6], [0.65, -0.13, -0.394, 0.034, 0.2, 0, 0.6],
      [1.42, 0, -0.074, -0.086, 0, 0, 0], [1.58, -0.1, 0.01, -0.13, 0, 0, 0.1], [1.74, -0.045, 0.056, -0.125, 0, 0, 0], [1.82, -0.026, 0.05, -0.12, 0, 0, 0],
      [1.9, -0.026, 0.05, -0.12, 0, 0, 0], [2.04, -0.026, 0.05, -0.0744, 0, 0, 0], [2.09, -0.026, 0.05, -0.0744, 0, 0, 0], [2.15, -0.055, 0.055, -0.055, 0, 0, 0.1],
      [2.34, -0.06, -0.02, -0.12, 0.04, 0, 0.1], [2.6, 0, -0.012, -0.15, 0, 0, 0], [2.95, 0, -0.012, -0.15, 0, 0, 0],
    ],
    hold: [[0.762, 1.42]], poses: [[0, 'rest'], [0.14, 'grip'], [1.5, 'knob'], [2.24, 'rest']], noMag: [0.32, 0.725],
    action: [[0, 0], [1.9, 0], [2.04, 1.9], [2.09, 1.9], [2.115, 0], [2.95, 0]],
    cues: [[0.04, 'cloth'], [0.22, 'release'], [0.32, 'magDrop'], [0.5, 'pouch'], [1.2, 'align'], [1.331, 'magIn'], [1.9, 'boltBack'], [2.09, 'boltHome'], [2.62, 'settle']],
    commit: 1.34, resume: 0.725,
  },
};

/** Box-fed bolt gun. Empty: open the bolt, change the magazine, push the bolt home on a fresh round and turn it down. */
const summit: RigBase = {
  palm: new Vector3(0, -0.014, -0.27), grip: new Vector3(0, -0.062, -0.09), half: [0.0165, 0.041],
  empty: {
    length: 3.9,
    gun: [
      [0, ...O], [0.18, -0.03, 0.05, -0.03, 0.08, 0.04, 0.05], [0.36, -0.05, 0.084, -0.035, 0.12, 0.05, 0.18], [0.6, -0.046, 0.09, -0.004, 0.2, 0.05, 0.27],
      [0.74, -0.052, 0.098, -0.03, 0.2, 0.1, 0.08], [0.9, -0.06, 0.115, -0.05, 0.24, 0.2, -0.1], [1.06, -0.076, 0.135, -0.061, 0.336, 0.3, -0.56], [1.26, -0.07, 0.131, -0.052, 0.264, 0.29, -0.46],
      [1.7, -0.068, 0.128, -0.05, 0.25, 0.29, -0.4], [1.98, -0.072, 0.124, -0.047, 0.24, 0.28, -0.4], [2.14, -0.07, 0.151, -0.072, 0.3, 0.24, -0.33], [2.36, -0.056, 0.1, -0.045, 0.18, 0.14, -0.08],
      [2.62, -0.048, 0.08, -0.034, 0.12, 0.05, 0.16], [2.86, -0.046, 0.084, -0.014, 0.17, 0.05, 0.25], [3.02, -0.045, 0.074, -0.044, 0.08, 0.04, 0.2], [3.14, -0.043, 0.07, -0.036, 0.1, 0.03, 0.1],
      [3.5, -0.012, 0.018, -0.012, 0.006, 0.01, -0.02], [3.9, ...O],
    ],
    mag: [
      [0, ...O], [1.02, ...O], [1.06, -0.004, -0.06, 0.006, 0.1, 0, 0.04], [1.1, -0.008, -0.1, 0.01, 0.15, 0, 0.08],
      [1.28, -0.12, -0.32, 0.12, 0.6, 0, 0.6], [1.58, -0.12, -0.32, 0.12, 0.5, 0, 0.5], [1.86, -0.028, -0.11, 0.022, 0.24, 0, 0.18], [1.98, 0, -0.045, 0.006, 0.09, 0, 0.02],
      [2.14, ...O], [3.9, ...O],
    ],
    hand: [
      [0, 0, -0.014, -0.27, 0, 0, 0], [0.72, 0, -0.014, -0.27, 0, 0, 0], [0.86, -0.06, -0.07, -0.18, 0.1, 0, 0.2], [1.14, -0.14, -0.34, -0.02, 0.4, 0, 0.5],
      [1.46, -0.12, -0.382, 0.03, 0.5, 0, 0.5], [2.24, 0, -0.062, -0.09, 0, 0, 0], [2.38, -0.04, -0.06, -0.18, 0.05, 0, 0.1], [2.62, 0, -0.014, -0.27, 0, 0, 0],
      [3.9, 0, -0.014, -0.27, 0, 0, 0],
    ],
    right: [
      [0, ...O], [0.1, ...O], [0.24, 0.05, 0.045, 0.035, 0, 0, 0], [0.36, 0.032, 0.058, 0.03, 0, 0, 0.1],
      [0.6, 0.03, 0.078, 0.088, 0, 0, 0.25], [0.68, 0.034, 0.075, 0.085, 0, 0, 0.2], [0.86, ...O], [2.42, ...O],
      [2.64, 0.05, 0.06, 0.08, 0, 0, 0.1], [2.76, 0.03, 0.078, 0.088, 0, 0, 0.25], [2.86, 0.03, 0.078, 0.088, 0, 0, 0.25], [3.08, 0.032, 0.06, 0.03, 0, 0, 0.1],
      [3.18, 0.04, 0.05, 0.03, 0, 0, 0.05], [3.44, ...O], [3.9, ...O],
    ],
    hold: [[1.52, 2.24]], poses: [[0, 'rest'], [0.8, 'grip'], [2.44, 'rest']], noMag: [1.1, 1.5],
    action: [[0, 0], [0.36, 0], [0.45, 0.33], [0.6, 1], [2.86, 1], [2.99, 0.33], [3.08, 0], [3.9, 0]],
    cues: [[0.05, 'cloth'], [0.36, 'boltBack'], [1.02, 'release'], [1.1, 'magDrop'], [1.4, 'pouch'], [1.99, 'align'], [2.13, 'magIn'], [2.86, 'boltHome'], [3.56, 'settle']],
    commit: 2.14, resume: 1.5,
  },
};

/** Pistol. Empty: the slide is held back until the right thumb presses the stop. */
const kestrel: RigBase = {
  palm: new Vector3(-0.03, -0.056, -0.004), grip: new Vector3(0, -0.09, 0.024), half: [0.0115, 0.025],
  empty: {
    length: 1.9,
    gun: [
      [0, ...O], [0.128, -0.034, 0.088, -0.04, 0.242, 0.08, 0.14], [0.213, -0.05, 0.112, -0.053, 0.484, 0.24, -0.56], [0.42, -0.045, 0.105, -0.038, 0.44, 0.23, -0.44],
      [0.767, -0.043, 0.105, -0.032, 0.462, 0.24, -0.38], [0.994, -0.045, 0.095, -0.025, 0.418, 0.22, -0.35], [1.08, -0.044, 0.133, -0.057, 0.517, 0.19, -0.28], [1.254, -0.034, 0.088, -0.036, 0.352, 0.02, 0.08],
      [1.372, -0.034, 0.084, -0.034, 0.33, -0.02, 0.12], [1.403, -0.032, 0.074, -0.044, 0.198, 0, 0.06], [1.647, -0.005, 0.011, -0.013, -0.033, 0.01, 0.02], [1.9, ...O],
    ],
    mag: [
      [0, ...O], [0.128, ...O], [0.213, 0, -0.1, 0.021, 0, 0, 0], [0.23, -0.002, -0.13, 0.028, 0.05, 0, 0.03],
      [0.42, -0.1, -0.28, 0.08, 0.5, 0, 0.6], [0.599, -0.1, -0.28, 0.08, 0.4, 0, 0.5], [0.86, -0.016, -0.14, 0.032, 0.14, 0, 0.12], [0.98, 0, -0.1, 0.021, 0, 0, 0],
      [1.08, ...O], [1.9, ...O],
    ],
    hand: [
      [0, -0.03, -0.056, -0.004, 0, 0, 0], [0.111, -0.08, -0.1, 0.02, 0.1, 0, 0.2], [0.311, -0.12, -0.34, 0.08, 0.4, 0, 0.5], [0.58, -0.1, -0.37, 0.104, 0.4, 0, 0.5],
      [1.037, 0, -0.14, 0.036, 0, 0, 0], [1.08, -0.004, -0.124, 0.03, 0, 0, 0], [1.14, -0.006, -0.126, 0.03, 0, 0, 0], [1.27, -0.075, -0.085, 0.01, 0, 0, 0.1],
      [1.45, -0.036, -0.058, -0.004, 0, 0, 0], [1.56, -0.03, -0.056, -0.004, 0, 0, 0], [1.9, -0.03, -0.056, -0.004, 0, 0, 0],
    ],
    hold: [[0.589, 1.001]], poses: [[0, 'rest'], [0.102, 'grip'], [1.321, 'rest']], noMag: [0.23, 0.58],
    action: [[0, 1], [1.38, 1], [1.395, 0], [1.9, 0]],
    cues: [[0.04, 'cloth'], [0.12, 'release'], [0.23, 'magDrop'], [0.42, 'pouch'], [0.98, 'align'], [1.076, 'magIn'], [1.38, 'boltHome'], [1.7, 'settle']],
    commit: 1.08, resume: 0.58,
  },
};

/**
 * Shoulder launcher, always from empty. The tube comes off the shoulder with its muzzle up, a rocket is drawn from the pack, its tail finds the muzzle,
 * it slides home and is turned until its stud drops into the notch. Then the tube goes back up and the thumb draws the hammer.
 */
const rpg: RigBase = {
  palm: new Vector3(0, 0.036, -0.21), grip: new Vector3(0, 0.066, -0.555), half: [0.042, 0.042],
  empty: {
    length: 3.75,
    gun: [
      [0, ...O], [0.2, -0.03, 0.02, -0.02, 0.12, 0.04, 0.03], [0.62, -0.085, -0.35, 0, 0.86, 0.2, -0.06], [0.8, -0.09, -0.37, 0.005, 0.92, 0.22, -0.08],
      [1.4, -0.09, -0.365, 0.005, 0.94, 0.22, -0.08], [1.95, -0.092, -0.36, 0.005, 0.92, 0.22, -0.07], [2.08, -0.092, -0.375, 0.012, 0.89, 0.22, -0.06], [2.34, -0.09, -0.355, 0, 0.92, 0.2, -0.1],
      [2.62, -0.075, -0.25, -0.045, 0.62, 0.17, -0.05], [2.95, -0.035, -0.03, -0.03, 0.14, 0.07, 0.02], [3.12, -0.03, 0, -0.02, 0.1, 0.05, 0.04], [3.45, -0.006, -0.004, 0, -0.012, 0.01, 0.008], [3.75, ...O],
    ],
    mag: [
      [0, -0.289, -0.103, 0.516, -0.246, 0.091, 0.309], [0.62, -0.289, -0.103, 0.516, -0.246, 0.091, 0.309], [0.86, -0.223, -0.085, 0.326, -0.251, -0.133, 0.321],
      [1.12, -0.07, -0.02, -0.12, -0.08, -0.14, 0.5], [1.36, -0.008, 0.004, -0.283, -0.014, -0.014, 0.62], [1.46, 0, 0, -0.262, 0, 0, 0.62], [1.58, 0, 0, -0.245, 0, 0, 0.62], [1.96, 0, 0, -0.02, 0, 0, 0.6],
      [2.06, 0, 0, -0.003, 0, 0, 0.58], [2.12, 0, 0, -0.003, 0, 0, 0.56], [2.32, ...O], [3.75, ...O],
    ],
    hand: [
      [0, 0, 0.036, -0.21, 0, 0, 0], [0.12, -0.03, 0.01, -0.2, 0, 0, 0.1], [0.32, -0.14, -0.05, -0.1, -0.1, 0, 0.2], [0.62, -0.289, -0.059, 0.014, -0.29, 0, 0.3],
      [2.42, 0, 0.066, -0.555, 0, 0, 0], [2.6, -0.09, 0.03, -0.5, 0, 0, 0.15], [2.84, -0.06, 0.02, -0.32, 0, 0, 0.1], [3.05, 0, 0.036, -0.21, 0, 0, 0], [3.75, 0, 0.036, -0.21, 0, 0, 0],
    ],
    hold: [[0.78, 2.42]], poses: [[0, 'rest'], [0.16, 'grip'], [2.62, 'rest']], noMag: [-1, 0.66],
    action: [[0, 0], [2.92, 0], [3.06, 1], [3.75, 1]],
    cues: [[0.04, 'cloth'], [0.62, 'pouch'], [1.46, 'align'], [2.06, 'magIn'], [2.31, 'tap'], [3.05, 'boltHome'], [3.45, 'settle']],
    commit: 2.32, resume: 0.66,
  },
};

/** The same clip from `at` on, `by` seconds later. */
const later = (clip: ReloadClip, at: number, by: number): ReloadClip => {
  const t = (v: number): number => (v >= at ? v + by : v);
  const move = <K extends readonly number[]>(keys: readonly K[]): K[] => keys.map((k) => [t(k[0]!), ...k.slice(1)] as unknown as K);
  return {
    ...clip, length: clip.length + by, gun: move(clip.gun), mag: move(clip.mag), hand: move(clip.hand), action: move(clip.action),
    poses: clip.poses.map(([v, p]) => [t(v), p]), cues: clip.cues.map(([v, c]) => [t(v), c]),
  };
};

/** Nothing holds these two open while rounds are left, so the free hand draws the action back and lets it run home. */
const drawn = (clip: ReloadClip, home: number, by: number, reach: Key<Six>[], pose: [number, HandPose], back: [number, number]): ReloadClip => {
  const c = later(clip, home, by);
  const first = reach[0]![0];
  const last = reach[reach.length - 1]![0];
  return {
    ...c,
    hand: [...c.hand.filter(([t]) => t < first), ...reach, ...c.hand.filter(([t]) => t > last)],
    poses: [...c.poses.filter(([t, p]) => p !== 'flat' && t < pose[0]), pose, ...c.poses.filter(([t]) => t > pose[0]).map(([t, p]): [number, HandPose] => [Math.max(t, last), p])],
    action: [[0, 0], [back[0], 0], [back[1], 1], [home + by, 1], [home + by + 0.02, 0], [c.length, 0]],
  };
};

export const RELOADS: Record<WeaponId, ReloadRig> = {
  ar15: {
    ...ar15,
    loaded: drawn(ar15.empty, 1.58, 0.2, [
      [1.42, -0.09, -0.02, -0.06, 0, 0, 0.1], [1.54, -0.045, 0.03, -0.05, 0, 0, 0], [1.6, -0.026, 0.026, -0.048, 0, 0, 0],
      [1.74, -0.026, 0.026, -0.014, 0, 0, 0], [1.78, -0.026, 0.026, -0.014, 0, 0, 0], [1.84, -0.055, 0.03, 0.0, 0, 0, 0.1],
    ], [1.44, 'knob'], [1.6, 1.74]),
  },
  volk: { ...volk, loaded: volk.empty },
  summit: { ...summit, loaded: summit.empty },
  rpg: { ...rpg, loaded: rpg.empty },
  kestrel: {
    ...kestrel,
    loaded: drawn(kestrel.empty, 1.38, 0.2, [
      [1.26, -0.075, -0.02, 0.02, 0, 0, 0.1], [1.36, -0.045, 0.034, 0.026, 0, 0, 0], [1.41, -0.02, 0.03, 0.024, 0, 0, 0],
      [1.53, -0.02, 0.03, 0.054, 0, 0, 0], [1.58, -0.02, 0.03, 0.054, 0, 0, 0], [1.64, -0.055, 0.02, 0.06, 0, 0, 0.1],
    ], [1.24, 'knob'], [1.41, 1.53]),
  },
};
