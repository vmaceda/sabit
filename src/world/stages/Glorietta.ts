import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/glorietta.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'bright_noon', name: 'Bright noon',
    sun: { direction: towards(190, 58), color: '#fff5e0', power: 2.7 },
    sky: {
      zenith: [0.1, 0.25, 0.56], mid: [0.32, 0.5, 0.76], low: [0.72, 0.8, 0.9], far: [0.62, 0.74, 0.9], glow: [0.32, 0.28, 0.2],
      cloudLit: [1.2, 1.17, 1.12], cloudDark: [0.42, 0.47, 0.56], cover: 0.38, volume: true,
    },
    fill: { sky: '#e9f1fa', ground: '#d2c6ae', power: 0.85 },
    air: { density: 0.0018, ambient: [0.35, 0.38, 0.4], sun: 0.9, far: '#c6d8e4', farDensity: 0.0012 },
    wet: 0, environment: 0.62, polish: 0.42, lamps: 0.6,
    grade: { gain: [1.01, 1, 0.98], lift: [0, 0, 0.002], saturation: 1.05, contrast: 1.05 },
  },
  {
    id: 'holiday_night', name: 'Holiday night',
    sun: { direction: towards(160, 48), color: '#a9bfe6', power: 0.35 },
    sky: {
      zenith: [0.008, 0.012, 0.028], mid: [0.018, 0.024, 0.046], low: [0.06, 0.05, 0.06], far: [0.035, 0.036, 0.055], glow: [0.02, 0.015, 0.01],
      cloudLit: [0.05, 0.05, 0.07], cloudDark: [0.012, 0.013, 0.022], cover: 0.5, volume: false,
    },
    fill: { sky: '#a99ab4', ground: '#8a6a4c', power: 0.7 },
    air: { density: 0.006, ambient: [0.14, 0.105, 0.08], sun: 0.5, far: '#3a2c2a', farDensity: 0.004 },
    wet: 0, environment: 0.6, polish: 0.5, lamps: 0.85,
    grade: { gain: [1.05, 1, 0.94], lift: [0, 0.001, 0.004], saturation: 1.12, contrast: 1.08 },
  },
];

export const GLORIETTA = premade({ id: 'glorietta', name: 'Glorietta', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], pocket: 16, masonry: { dust: '#d0c8b8', chips: '#d9cfbb' } });
