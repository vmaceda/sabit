import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/treetops.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'misty_dawn', name: 'Misty dawn',
    sun: { direction: towards(95, 21), color: '#ffd09a', power: 3.4 },
    sky: {
      zenith: [0.3, 0.4, 0.5], mid: [0.52, 0.6, 0.62], low: [0.92, 0.84, 0.68], far: [0.6, 0.66, 0.64], glow: [0.7, 0.5, 0.28],
      cloudLit: [1.05, 0.96, 0.82], cloudDark: [0.45, 0.5, 0.54], cover: 0.6, volume: true,
    },
    fill: { sky: '#c4d6d8', ground: '#5c6a48', power: 1.25 },
    air: { density: 0.0125, ambient: [0.36, 0.42, 0.4], sun: 2.1, far: '#a9b9ae', farDensity: 0.005 },
    wet: 0.15, environment: 0.95, lamps: 0.5,
    grade: { gain: [1.03, 1.01, 0.96], lift: [-0.002, 0.002, 0.003], saturation: 1.04, contrast: 1.07 },
  },
  {
    id: 'firefly_night', name: 'Firefly night',
    sun: { direction: towards(160, 44), color: '#a9c2ff', power: 0.75 },
    sky: {
      zenith: [0.012, 0.022, 0.05], mid: [0.03, 0.05, 0.085], low: [0.07, 0.1, 0.13], far: [0.045, 0.07, 0.085], glow: [0.05, 0.07, 0.1],
      cloudLit: [0.12, 0.15, 0.2], cloudDark: [0.02, 0.03, 0.045], cover: 0.3, volume: false,
    },
    fill: { sky: '#7f9cc8', ground: '#3c4a3c', power: 0.62 },
    air: { density: 0.011, ambient: [0.045, 0.07, 0.085], sun: 0.6, far: '#26363c', farDensity: 0.005 },
    wet: 0.2, environment: 0.6, lamps: 1,
    grade: { gain: [1, 1.01, 1.02], lift: [0, 0.002, 0.005], saturation: 1.08, contrast: 1.06 },
  },
];

/** The deck is height 0 and the forest floor 26 m below. There is time to hook a trunk on the way down; past twelve metres it counts as a fall. */
export const TREETOPS = premade({ id: 'treetops', limit: 80, name: 'Treetops', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], masonry: { dust: '#7d6c50', chips: '#8a7354' }, water: -12, drop: true, hookHeight: 4.6,
  gaps: { boats: [], most: 0, sea: -30 } });
