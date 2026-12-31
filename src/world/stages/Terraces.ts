import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/terraces.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'misty_morning', name: 'Misty morning',
    sun: { direction: towards(95, 17), color: '#ffd6a4', power: 3.2 },
    sky: {
      zenith: [0.2, 0.32, 0.5], mid: [0.5, 0.57, 0.64], low: [0.98, 0.84, 0.68], far: [0.64, 0.67, 0.7], glow: [0.6, 0.42, 0.24],
      cloudLit: [1.05, 0.95, 0.85], cloudDark: [0.42, 0.45, 0.5], cover: 0.6, volume: true,
    },
    fill: { sky: '#b6c6de', ground: '#5c6440', power: 1.05 },
    air: { density: 0.0062, ambient: [0.42, 0.44, 0.45], sun: 1.7, far: '#bcc4c8', farDensity: 0.0019 },
    wet: 0.4, environment: 0.85, lamps: 0.35, waves: 0.12,
    grade: { gain: [1.03, 1, 0.96], lift: [-0.001, 0.001, 0.004], saturation: 1.02, contrast: 1.05 },
  },
  {
    id: 'storm', name: 'Storm coming',
    sun: { direction: towards(215, 38), color: '#e6ecf2', power: 1.7 },
    sky: {
      zenith: [0.15, 0.19, 0.25], mid: [0.3, 0.35, 0.4], low: [0.56, 0.59, 0.58], far: [0.4, 0.45, 0.48], glow: [0.08, 0.09, 0.09],
      cloudLit: [0.62, 0.65, 0.68], cloudDark: [0.15, 0.17, 0.21], cover: 0.78, volume: true,
    },
    fill: { sky: '#a6b6ca', ground: '#565e40', power: 1.15 },
    air: { density: 0.009, ambient: [0.25, 0.29, 0.32], sun: 0.9, far: '#8b99a2', farDensity: 0.0028 },
    wet: 0.7, environment: 0.85, lamps: 0.55, rain: 0.35, waves: 0.35,
    grade: { gain: [1.01, 1, 0.98], lift: [-0.001, 0.001, 0.004], saturation: 0.96, contrast: 1.1 },
  },
];

export const TERRACES = premade({ id: 'terraces', name: 'Terraces', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], masonry: { dust: '#7d7462', chips: '#8f8872' },
  // The stream is only ankle-deep, but nobody is sent through it.
  gaps: { boats: ['bangka'], most: 0, sea: -0.8 } });
