export type RGB = [number, number, number];

/** Sky, light, air and colour of a stage. The shaders are shared: a stage only brings numbers. */
export interface Look {
  id: string;
  name: string;
  /** `hidden`: the light comes from there, but no disc is seen. */
  sun: { direction: RGB; color: string; power: number; hidden?: boolean };
  sky: {
    zenith: RGB;
    mid: RGB;
    /** Horizon towards the sun and away from it. */
    low: RGB;
    far: RGB;
    glow: RGB;
    cloudLit: RGB;
    cloudDark: RGB;
    /** Share of the sky under cloud, 0..1. */
    cover: number;
    /** Real thickness, marched through, instead of a painted layer. */
    volume: boolean;
  };
  /** Fill light from above and from the ground. */
  fill: { sky: string; ground: string; power: number };
  air: { density: number; ambient: RGB; sun: number; far: string; farDensity: number };
  /** Share of the puddles that hold water, 0..1. */
  wet: number;
  /** How much a polished floor mirrors, 0..1. Not together with puddles. */
  polish?: number;
  environment: number;
  /** Street lamps, 0 (off) to about 1. Left out: off. */
  lamps?: number;
  /** How hard it rains, 0..1. */
  rain?: number;
  /** Rain on a roof: heard, not seen. */
  drumming?: number;
  /** Height of the waves on open water, 1 for a sheltered canal. */
  waves?: number;
  /** How thick the ash falls, 0..1, and how many of its flakes still glow. */
  ash?: { fall: number; embers: number };
  grade: { gain: RGB; lift: RGB; saturation: number; contrast: number };
}

export const NEUTRAL: Look['grade'] = { gain: [1, 1, 1], lift: [0, 0, 0], saturation: 1, contrast: 1 };

/** Compass direction in degrees (0 north, 90 east) and height above the horizon. */
export function towards(compass: number, height: number): RGB {
  const a = (compass * Math.PI) / 180;
  const h = (height * Math.PI) / 180;
  return [Math.sin(a) * Math.cos(h), Math.sin(h), -Math.cos(a) * Math.cos(h)];
}

/** The fixed Manila map at dusk after rain. */
export const MANILA_LOOK: Look = {
  id: 'dusk', name: 'Monsoon dusk',
  sun: { direction: [-0.83, 0.36, 0.42], color: '#ffb877', power: 5.2 },
  sky: {
    zenith: [0.10, 0.16, 0.33], mid: [0.52, 0.34, 0.42], low: [1.15, 0.55, 0.24], far: [0.42, 0.33, 0.44], glow: [1, 0.55, 0.22],
    cloudLit: [1.5, 0.72, 0.38], cloudDark: [0.24, 0.20, 0.29], cover: 0.5, volume: false,
  },
  fill: { sky: '#a8b6e0', ground: '#6b5040', power: 0.75 },
  air: { density: 0.0085, ambient: [0.25, 0.19, 0.2], sun: 2.7, far: '#b98468', farDensity: 0.0016 },
  wet: 1, environment: 0.62, grade: NEUTRAL,
};
