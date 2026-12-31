import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/palawan.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'midday', name: 'Midday',
    sun: { direction: towards(190, 56), color: '#fff3df', power: 4.6 },
    sky: {
      zenith: [0.09, 0.27, 0.62], mid: [0.28, 0.5, 0.78], low: [0.66, 0.8, 0.88], far: [0.52, 0.7, 0.85], glow: [0.3, 0.28, 0.2],
      cloudLit: [1.25, 1.24, 1.2], cloudDark: [0.5, 0.56, 0.66], cover: 0.35, volume: true,
    },
    fill: { sky: '#bcd6f6', ground: '#c4b48e', power: 1.05 },
    air: { density: 0.0035, ambient: [0.34, 0.4, 0.45], sun: 1.5, far: '#bcd6e4', farDensity: 0.0009 },
    wet: 0, environment: 0.85, waves: 0.9,
    grade: { gain: [1.01, 1, 0.98], lift: [-0.002, 0, 0.001], saturation: 1.1, contrast: 1.07 },
  },
  {
    id: 'sunset', name: 'Sunset',
    sun: { direction: towards(275, 12), color: '#ffa25a', power: 3.8 },
    sky: {
      zenith: [0.11, 0.19, 0.42], mid: [0.44, 0.38, 0.5], low: [1.2, 0.6, 0.3], far: [0.46, 0.38, 0.46], glow: [1, 0.5, 0.2],
      cloudLit: [1.35, 0.75, 0.45], cloudDark: [0.3, 0.25, 0.35], cover: 0.35, volume: true,
    },
    fill: { sky: '#a8b2e0', ground: '#8a6a4c', power: 0.95 },
    air: { density: 0.005, ambient: [0.28, 0.22, 0.22], sun: 2.4, far: '#c29580', farDensity: 0.0013 },
    wet: 0, environment: 0.8, lamps: 0.5, waves: 0.7,
    grade: { gain: [1.05, 1, 0.95], lift: [-0.002, 0.001, 0.006], saturation: 1.1, contrast: 1.07 },
  },
];

export const PALAWAN = premade({ id: 'palawan', name: 'Palawan', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], masonry: { rock: true, dust: '#a9a59a', chips: '#c4c0b2' }, water: -0.75,
  // Behind the arch there is only a strip of beach with no way out.
  holes: [{ x: 29.5, z: 0, w: 5, d: 32 }],
  gaps: { boats: ['bangka'], most: 0, sea: -0.5 } });
