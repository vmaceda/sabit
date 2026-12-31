import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/abo.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'ash_noon', name: 'Ash noon',
    sun: { direction: towards(190, 50), color: '#fff0dc', power: 2.6 },
    sky: {
      zenith: [0.27, 0.29, 0.32], mid: [0.45, 0.445, 0.45], low: [0.74, 0.66, 0.58], far: [0.53, 0.5, 0.48], glow: [0.3, 0.24, 0.18],
      cloudLit: [0.74, 0.7, 0.66], cloudDark: [0.2, 0.2, 0.215], cover: 0.6, volume: true,
    },
    fill: { sky: '#bcc0c6', ground: '#74716e', power: 1.15 },
    air: { density: 0.0095, ambient: [0.3, 0.29, 0.285], sun: 1.1, far: '#a09a95', farDensity: 0.0014 },
    wet: 0, environment: 0.85, ash: { fall: 0.6, embers: 0 },
    grade: { gain: [1, 1, 1], lift: [-0.002, -0.001, 0.001], saturation: 0.92, contrast: 1.13 },
  },
  {
    id: 'glowing_night', name: 'Glowing night',
    sun: { direction: towards(20, 34), color: '#ff8a4c', power: 1.5, hidden: true },
    sky: {
      zenith: [0.022, 0.02, 0.032], mid: [0.075, 0.045, 0.045], low: [0.62, 0.2, 0.06], far: [0.1, 0.07, 0.075], glow: [0.16, 0.05, 0.014],
      cloudLit: [0.42, 0.17, 0.08], cloudDark: [0.055, 0.04, 0.045], cover: 0.5, volume: true,
    },
    fill: { sky: '#9a94b8', ground: '#7a4a34', power: 1.05 },
    air: { density: 0.0085, ambient: [0.105, 0.068, 0.06], sun: 0.7, far: '#46302e', farDensity: 0.0013 },
    wet: 0, environment: 0.75, lamps: 0.9, ash: { fall: 0.8, embers: 0.35 },
    grade: { gain: [1.06, 1, 0.93], lift: [0, 0.001, 0.005], saturation: 1.02, contrast: 1.07 },
  },
];

export const ABO = premade({ id: 'abo', name: 'Abo', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], masonry: { rubble: '#8f8a86', dust: '#8b857e', chips: '#a59a8c' } });
