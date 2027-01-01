import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/mall_of_asia.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'bay_sunset', name: 'Bay sunset',
    sun: { direction: towards(275, 9), color: '#ff9a55', power: 3.9 },
    sky: {
      zenith: [0.12, 0.17, 0.36], mid: [0.42, 0.33, 0.4], low: [1.25, 0.62, 0.32], far: [0.46, 0.36, 0.44], glow: [1.1, 0.5, 0.2],
      cloudLit: [1.2, 0.66, 0.44], cloudDark: [0.3, 0.22, 0.3], cover: 0.4, volume: true,
    },
    fill: { sky: '#b9b4dd', ground: '#8c7262', power: 1.05 },
    air: { density: 0.006, ambient: [0.32, 0.24, 0.24], sun: 2.2, far: '#c99a86', farDensity: 0.0014 },
    wet: 0.15, environment: 0.9, lamps: 0.55, waves: 1.2,
    grade: { gain: [1.05, 1, 0.95], lift: [-0.002, 0.001, 0.006], saturation: 1.1, contrast: 1.06 },
  },
  {
    id: 'neon_night', name: 'Neon night after rain',
    sun: { direction: towards(120, 42), color: '#a9bfe6', power: 0.6 },
    sky: {
      zenith: [0.008, 0.012, 0.028], mid: [0.018, 0.024, 0.046], low: [0.06, 0.05, 0.06], far: [0.035, 0.036, 0.055], glow: [0.02, 0.015, 0.01],
      cloudLit: [0.05, 0.05, 0.07], cloudDark: [0.012, 0.013, 0.022], cover: 0.5, volume: false,
    },
    fill: { sky: '#7c8ec4', ground: '#54505e', power: 0.7 },
    air: { density: 0.011, ambient: [0.09, 0.09, 0.13], sun: 0.6, far: '#252a3c', farDensity: 0.004 },
    wet: 0.85, environment: 0.65, lamps: 1, waves: 1,
    grade: { gain: [1.03, 1, 0.98], lift: [0, 0.001, 0.006], saturation: 1.12, contrast: 1.08 },
  },
];

export const MALL_OF_ASIA = premade({ id: 'mall_of_asia', limit: 83.2, name: 'Mall of Asia', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], pocket: 16, masonry: { dust: '#c4b89f', chips: '#cfc0a2' }, water: -1 });
