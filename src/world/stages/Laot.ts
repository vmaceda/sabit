import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/laot.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'sunrise', name: 'Sunrise',
    sun: { direction: towards(85, 13), color: '#ffb27c', power: 3.6 },
    sky: {
      zenith: [0.13, 0.24, 0.46], mid: [0.42, 0.45, 0.56], low: [1.1, 0.66, 0.46], far: [0.5, 0.44, 0.52], glow: [0.85, 0.45, 0.26],
      cloudLit: [1.15, 0.78, 0.62], cloudDark: [0.32, 0.31, 0.42], cover: 0.35, volume: true,
    },
    fill: { sky: '#adc0ea', ground: '#5d7078', power: 1.0 },
    air: { density: 0.006, ambient: [0.3, 0.25, 0.25], sun: 2.0, far: '#c2a5a0', farDensity: 0.0014 },
    wet: 0.2, environment: 0.9, lamps: 0.45, waves: 1.6,
    grade: { gain: [1.04, 1, 0.97], lift: [-0.002, 0.001, 0.006], saturation: 1.08, contrast: 1.06 },
  },
  {
    id: 'squall', name: 'Squall',
    sun: { direction: towards(250, 38), color: '#d3e0ec', power: 1.3 },
    sky: {
      zenith: [0.17, 0.2, 0.24], mid: [0.3, 0.335, 0.37], low: [0.44, 0.48, 0.51], far: [0.36, 0.4, 0.43], glow: [0.05, 0.06, 0.07],
      cloudLit: [0.5, 0.54, 0.58], cloudDark: [0.15, 0.17, 0.2], cover: 0.95, volume: true,
    },
    fill: { sky: '#a9b8c8', ground: '#55636a', power: 1.15 },
    air: { density: 0.013, ambient: [0.25, 0.29, 0.325], sun: 0.6, far: '#87939c', farDensity: 0.0042 },
    wet: 0.9, environment: 0.85, lamps: 0.6, rain: 0.9, waves: 2.6,
    grade: { gain: [1, 1, 1.01], lift: [0, 0.001, 0.003], saturation: 0.88, contrast: 1.08 },
  },
];

export const LAOT = premade({ id: 'laot', limit: 80, name: 'Laot', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], masonry: { dust: '#8d7f69', chips: '#a08a66' }, water: -1.2, hookHeight: 4.6,
  gaps: { boats: ['motorboat', 'vinta'], most: 7, sea: -2.4 } });
