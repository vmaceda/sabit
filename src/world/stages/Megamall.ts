import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/megamall.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'open_day', name: 'Open day',
    sun: { direction: towards(200, 62), color: '#fff4e2', power: 2.5 },
    sky: {
      zenith: [0.1, 0.25, 0.56], mid: [0.32, 0.5, 0.76], low: [0.72, 0.8, 0.9], far: [0.62, 0.74, 0.9], glow: [0.32, 0.28, 0.2],
      cloudLit: [1.2, 1.17, 1.12], cloudDark: [0.42, 0.47, 0.56], cover: 0.38, volume: true,
    },
    fill: { sky: '#e6e9f0', ground: '#d6cebf', power: 0.72 },
    air: { density: 0.0018, ambient: [0.2, 0.205, 0.21], sun: 0.7, far: '#c4d2e2', farDensity: 0.0012 },
    wet: 0, environment: 0.5, polish: 0.36, lamps: 0.6,
    grade: { gain: [1.03, 1, 0.95], lift: [0, 0, 0.001], saturation: 1.14, contrast: 1.14 },
  },
  {
    id: 'closing_time', name: 'Closing time',
    sun: { direction: towards(285, 4), color: '#ff9a63', power: 0.7 },
    sky: {
      zenith: [0.05, 0.075, 0.17], mid: [0.17, 0.16, 0.27], low: [0.72, 0.36, 0.24], far: [0.22, 0.19, 0.3], glow: [0.5, 0.22, 0.12],
      cloudLit: [0.42, 0.28, 0.3], cloudDark: [0.08, 0.08, 0.13], cover: 0.45, volume: false,
    },
    fill: { sky: '#a9abc2', ground: '#8a7a6c', power: 0.72 },
    air: { density: 0.006, ambient: [0.095, 0.095, 0.115], sun: 0.7, far: '#5a5268', farDensity: 0.003 },
    wet: 0, environment: 0.75, polish: 0.5, lamps: 0.62,
    grade: { gain: [1.05, 1, 0.96], lift: [-0.002, 0.001, 0.006], saturation: 1.08, contrast: 1.08 },
  },
];

export const MEGAMALL = premade({ id: 'megamall', name: 'Megamall', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], pocket: 16, masonry: { dust: '#cfcabf', chips: '#d8d3c8' } });
