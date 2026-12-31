import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/manila_zoo.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'humid_morning', name: 'Humid morning',
    sun: { direction: towards(85, 20), color: '#ffcf9c', power: 3.3 },
    sky: {
      zenith: [0.22, 0.34, 0.52], mid: [0.52, 0.56, 0.62], low: [1.02, 0.82, 0.68], far: [0.66, 0.65, 0.66], glow: [0.66, 0.42, 0.26],
      cloudLit: [1.08, 0.95, 0.86], cloudDark: [0.44, 0.44, 0.5], cover: 0.4, volume: true,
    },
    fill: { sky: '#bccade', ground: '#6a6a48', power: 1.1 },
    air: { density: 0.0075, ambient: [0.42, 0.40, 0.38], sun: 1.9, far: '#c8bfb2', farDensity: 0.0022 },
    wet: 0.4, environment: 0.85, lamps: 0.45, waves: 0.12,
    grade: { gain: [1.03, 1, 0.97], lift: [-0.001, 0.001, 0.004], saturation: 1.05, contrast: 1.06 },
  },
  {
    id: 'hard_noon', name: 'Hard noon',
    sun: { direction: towards(200, 62), color: '#fff3dc', power: 4.6 },
    sky: {
      zenith: [0.1, 0.25, 0.55], mid: [0.32, 0.48, 0.72], low: [0.68, 0.76, 0.84], far: [0.52, 0.64, 0.78], glow: [0.3, 0.27, 0.2],
      cloudLit: [1.25, 1.22, 1.16], cloudDark: [0.46, 0.5, 0.58], cover: 0.3, volume: true,
    },
    fill: { sky: '#bcd2ee', ground: '#8a8058', power: 1.2 },
    air: { density: 0.0028, ambient: [0.32, 0.38, 0.44], sun: 1.0, far: '#a9bccb', farDensity: 0.0011 },
    wet: 0, environment: 1, lamps: 0.15, waves: 0.12,
    grade: { gain: [1.02, 1, 0.98], lift: [-0.002, 0, 0.003], saturation: 1.06, contrast: 1.08 },
  },
];

export const MANILA_ZOO = premade({ id: 'manila_zoo', name: 'Manila Zoo', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], pocket: 60, masonry: { dust: '#b3a88f', chips: '#8d8473' },
  // The lagoon is only wading depth, but nobody is sent through it.
  gaps: { boats: ['bangka'], most: 0, sea: -0.55 } });
