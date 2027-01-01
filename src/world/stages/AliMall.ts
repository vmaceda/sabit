import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/ali_mall.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'rainy_noon', name: 'Rainy noon',
    sun: { direction: towards(235, 48), color: '#e6eaf0', power: 1.2, hidden: true },
    sky: {
      zenith: [0.2, 0.23, 0.27], mid: [0.33, 0.365, 0.4], low: [0.46, 0.5, 0.53], far: [0.38, 0.42, 0.45], glow: [0.05, 0.06, 0.07],
      cloudLit: [0.52, 0.56, 0.6], cloudDark: [0.17, 0.19, 0.22], cover: 0.95, volume: false,
    },
    fill: { sky: '#cfd9e6', ground: '#a89a88', power: 1.0 },
    air: { density: 0.003, ambient: [0.24, 0.25, 0.27], sun: 0.5, far: '#8f989e', farDensity: 0.003 },
    wet: 0, environment: 0.8, polish: 0.34, drumming: 0.3, lamps: 0.7,
    grade: { gain: [1.03, 1, 0.95], lift: [0.001, 0.001, 0.002], saturation: 1.14, contrast: 1.14 },
  },
  {
    id: 'power_cut', name: 'Power cut',
    sun: { direction: towards(120, 42), color: '#a9bfe6', power: 0.75 },
    sky: {
      zenith: [0.008, 0.012, 0.028], mid: [0.018, 0.024, 0.046], low: [0.06, 0.05, 0.06], far: [0.035, 0.036, 0.055], glow: [0.02, 0.015, 0.01],
      cloudLit: [0.05, 0.05, 0.07], cloudDark: [0.012, 0.013, 0.022], cover: 0.5, volume: false,
    },
    fill: { sky: '#7d92c0', ground: '#4a4a56', power: 0.62 },
    air: { density: 0.009, ambient: [0.07, 0.08, 0.11], sun: 0.7, far: '#232a3a', farDensity: 0.005 },
    wet: 0, environment: 0.5, polish: 0.34, drumming: 0.7, lamps: 0.2,
    grade: { gain: [1, 1.01, 1.03], lift: [0, 0.002, 0.005], saturation: 0.98, contrast: 1.08 },
  },
];

export const ALI_MALL = premade({ id: 'ali_mall', name: 'Ali Mall', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], pocket: 16, masonry: { dust: '#b3a68f', chips: '#c0ab8c' } });
