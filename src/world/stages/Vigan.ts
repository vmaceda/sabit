import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/vigan.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'noon', name: 'Noon',
    sun: { direction: towards(200, 62), color: '#fff3df', power: 5.4 },
    sky: {
      zenith: [0.09, 0.24, 0.56], mid: [0.3, 0.5, 0.8], low: [0.82, 0.88, 0.95], far: [0.62, 0.74, 0.9], glow: [0.4, 0.36, 0.28],
      cloudLit: [1.7, 1.66, 1.58], cloudDark: [0.52, 0.58, 0.68], cover: 0.34, volume: true,
    },
    fill: { sky: '#c4dbff', ground: '#a08a68', power: 1.0 },
    air: { density: 0.0022, ambient: [0.3, 0.35, 0.42], sun: 0.8, far: '#b9cbe0', farDensity: 0.0011 },
    wet: 0, environment: 0.7,
    grade: { gain: [1, 1, 0.98], lift: [0, 0, 0.003], saturation: 1.04, contrast: 1.08 },
  },
  {
    id: 'dusk', name: 'Dusk',
    sun: { direction: towards(278, 9), color: '#ff9c55', power: 5 },
    sky: {
      zenith: [0.12, 0.17, 0.38], mid: [0.55, 0.36, 0.42], low: [1.35, 0.62, 0.28], far: [0.42, 0.34, 0.48], glow: [1.1, 0.58, 0.22],
      cloudLit: [1.8, 0.86, 0.46], cloudDark: [0.3, 0.24, 0.34], cover: 0.4, volume: true,
    },
    fill: { sky: '#a9b0e0', ground: '#8a5c40', power: 0.9 },
    air: { density: 0.0058, ambient: [0.26, 0.2, 0.21], sun: 2.4, far: '#c98d66', farDensity: 0.0015 },
    wet: 0, environment: 0.62, lamps: 0.8,
    grade: { gain: [1.05, 1, 0.93], lift: [-0.003, 0.001, 0.008], saturation: 1.05, contrast: 1.08 },
  },
];

export const VIGAN = premade({ id: 'vigan', name: 'Vigan', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], masonry: { rubble: '#b88672', dust: '#d9b9a2', chips: '#efe7d8', tiles: '#a3492f' },
  // The road past the belfry had nothing to hide behind on its outer side.
  more: { landmark: [['stone_planter', -20.9, 0, -9, 1.571], ['wood_cart', -20.9, 0, 1.5, 1.4], ['brick_wall', -20.9, 0, 11, 1.571], ['brick_wall', -11.2, 0, -8, 1.571]] },
});
