import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/binondo.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'blue-hour', name: 'Blue hour',
    sun: { direction: towards(285, 12), color: '#ff9a72', power: 1.5 },
    sky: {
      zenith: [0.045, 0.085, 0.24], mid: [0.17, 0.2, 0.4], low: [0.75, 0.38, 0.3], far: [0.2, 0.22, 0.4], glow: [0.5, 0.26, 0.18],
      cloudLit: [0.62, 0.4, 0.42], cloudDark: [0.12, 0.13, 0.24], cover: 0.55, volume: true,
    },
    fill: { sky: '#8fa6ea', ground: '#4a4652', power: 0.95 },
    air: { density: 0.0075, ambient: [0.13, 0.15, 0.24], sun: 1.4, far: '#5a6288', farDensity: 0.002 },
    wet: 0.55, environment: 0.7, lamps: 1,
    grade: { gain: [1.04, 1, 0.97], lift: [-0.002, 0.002, 0.007], saturation: 1.08, contrast: 1.08 },
  },
  {
    id: 'rainy-night', name: 'Rainy night',
    sun: { direction: towards(120, 38), color: '#8fb0ff', power: 0.85 },
    sky: {
      zenith: [0.018, 0.026, 0.055], mid: [0.04, 0.052, 0.09], low: [0.1, 0.1, 0.13], far: [0.08, 0.085, 0.12], glow: [0.05, 0.06, 0.1],
      cloudLit: [0.17, 0.18, 0.24], cloudDark: [0.05, 0.055, 0.085], cover: 0.85, volume: true,
    },
    fill: { sky: '#7f95c8', ground: '#40404c', power: 0.6 },
    air: { density: 0.0085, ambient: [0.07, 0.085, 0.13], sun: 0.8, far: '#2a3148', farDensity: 0.003 },
    wet: 1, environment: 0.75, lamps: 1.25, rain: 0.7,
    grade: { gain: [1.04, 1, 0.97], lift: [0, 0.003, 0.007], saturation: 1.08, contrast: 1.06 },
  },
];

/** The canal runs west to east under two bridges. */
const CANAL = [[-32, -22.4], [-9.6, 13.6], [18.4, 32]].map(([a, b]) => ({ x: ((a as number) + (b as number)) / 2, z: 0, w: (b as number) - (a as number), d: 12.6 }));

export const BINONDO = premade({ id: 'binondo', name: 'Binondo', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], masonry: { dust: '#8f9699', chips: '#c9d0d3' }, holes: CANAL, water: -1.35,
  // Where the canal goes under the next block.
  walls: [-1, 1].map((s) => [[s * 32.1, -1.45, 0], [0.4, 2.7, 12.4], '#5c5a50'] as [[number, number, number], [number, number, number], string]),
});
