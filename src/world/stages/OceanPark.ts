import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/ocean_park.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'deep_blue', name: 'Deep blue',
    sun: { direction: towards(200, 62), color: '#e6f2ff', power: 0.9 },
    sky: {
      zenith: [0.1, 0.26, 0.56], mid: [0.3, 0.48, 0.74], low: [0.62, 0.74, 0.86], far: [0.5, 0.66, 0.84], glow: [0.26, 0.26, 0.22],
      cloudLit: [1.1, 1.12, 1.14], cloudDark: [0.38, 0.45, 0.56], cover: 0.4, volume: true,
    },
    fill: { sky: '#8fc4e6', ground: '#3c6278', power: 0.95 },
    air: { density: 0.004, ambient: [0.1, 0.2, 0.28], sun: 0.6, far: '#7fa9c0', farDensity: 0.0016 },
    wet: 0, environment: 0.62, polish: 0.55, lamps: 0.7,
    grade: { gain: [0.97, 1, 1.05], lift: [0, 0.002, 0.006], saturation: 1.12, contrast: 1.06 },
  },
  {
    id: 'storm', name: 'Storm on the bay',
    sun: { direction: towards(250, 40), color: '#b8cce6', power: 0.3 },
    sky: {
      zenith: [0.05, 0.065, 0.09], mid: [0.09, 0.11, 0.14], low: [0.16, 0.18, 0.21], far: [0.12, 0.14, 0.17], glow: [0.02, 0.025, 0.03],
      cloudLit: [0.24, 0.27, 0.32], cloudDark: [0.05, 0.06, 0.08], cover: 0.95, volume: false,
    },
    fill: { sky: '#6f9cc4', ground: '#2e4e60', power: 0.7 },
    air: { density: 0.007, ambient: [0.06, 0.12, 0.17], sun: 0.4, far: '#2c3f4c', farDensity: 0.004 },
    wet: 0.35, environment: 0.5, polish: 0.6, lamps: 0.9,
    grade: { gain: [0.95, 1, 1.07], lift: [0, 0.002, 0.008], saturation: 1.1, contrast: 1.1 },
  },
];

export const OCEAN_PARK = premade({ id: 'ocean_park', name: 'Manila Ocean Park', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], pocket: 16, masonry: { dust: '#8f979c', chips: '#4a565e' } });
