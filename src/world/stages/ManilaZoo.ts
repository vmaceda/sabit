import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/manila_zoo.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'humid_morning', name: 'Bright morning',
    sun: { direction: towards(85, 38), color: '#ffe9c8', power: 4.1 },
    sky: {
      zenith: [0.1, 0.25, 0.54], mid: [0.33, 0.49, 0.72], low: [0.76, 0.80, 0.84], far: [0.55, 0.65, 0.76], glow: [0.42, 0.34, 0.22],
      cloudLit: [1.22, 1.16, 1.08], cloudDark: [0.48, 0.52, 0.6], cover: 0.42, volume: true,
    },
    fill: { sky: '#bdd3ee', ground: '#74805a', power: 1.25 },
    air: { density: 0.0024, ambient: [0.34, 0.39, 0.44], sun: 0.9, far: '#b0c0cc', farDensity: 0.0011 },
    wet: 0.15, environment: 0.95, lamps: 0.25, waves: 0.12,
    grade: { gain: [1.01, 1, 0.99], lift: [-0.001, 0.001, 0.003], saturation: 1.08, contrast: 1.07 },
  },
  {
    id: 'hard_noon', name: 'Hard noon',
    sun: { direction: towards(200, 62), color: '#fff3dc', power: 4.6 },
    sky: {
      zenith: [0.1, 0.25, 0.55], mid: [0.32, 0.48, 0.72], low: [0.68, 0.76, 0.84], far: [0.52, 0.64, 0.78], glow: [0.3, 0.27, 0.2],
      cloudLit: [1.25, 1.22, 1.16], cloudDark: [0.46, 0.5, 0.58], cover: 0.3, volume: true,
    },
    fill: { sky: '#bcd2ee', ground: '#8a8058', power: 1.2 },
    air: { density: 0.002, ambient: [0.32, 0.38, 0.44], sun: 1.0, far: '#a9bccb', farDensity: 0.0011 },
    wet: 0, environment: 1, lamps: 0.15, waves: 0.12,
    grade: { gain: [1.02, 1, 0.98], lift: [-0.002, 0, 0.003], saturation: 1.06, contrast: 1.08 },
  },
];

export const MANILA_ZOO = premade({ id: 'manila_zoo', name: 'Manila Zoo', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], pocket: 170, masonry: { dust: '#b3a88f', chips: '#8d8473' },
  // The lagoon is only wading depth, but nobody is sent through it.
  gaps: { boats: ['bangka'], most: 0, sea: -0.55 } });
