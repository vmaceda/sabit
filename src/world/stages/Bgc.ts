import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/bgc.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'golden_hour', name: 'Golden hour',
    sun: { direction: towards(262, 24), color: '#ffc07a', power: 4.2 },
    sky: {
      zenith: [0.16, 0.27, 0.5], mid: [0.42, 0.47, 0.56], low: [1.1, 0.8, 0.5], far: [0.5, 0.48, 0.5], glow: [0.95, 0.56, 0.24],
      cloudLit: [1.2, 0.9, 0.64], cloudDark: [0.36, 0.34, 0.4], cover: 0.35, volume: true,
    },
    fill: { sky: '#bccbe8', ground: '#8f8172', power: 1.25 },
    air: { density: 0.0045, ambient: [0.32, 0.29, 0.28], sun: 1.9, far: '#c2ab98', farDensity: 0.0014 },
    wet: 0.05, environment: 1, lamps: 0.45,
    grade: { gain: [1.04, 1, 0.96], lift: [-0.002, 0.001, 0.005], saturation: 1.06, contrast: 1.06 },
  },
  {
    id: 'rain_night', name: 'Night after rain',
    sun: { direction: towards(130, 48), color: '#a9bfe6', power: 0.55 },
    sky: {
      zenith: [0.01, 0.014, 0.03], mid: [0.022, 0.028, 0.05], low: [0.09, 0.075, 0.08], far: [0.05, 0.048, 0.062], glow: [0.03, 0.022, 0.015],
      cloudLit: [0.07, 0.065, 0.085], cloudDark: [0.018, 0.018, 0.028], cover: 0.7, volume: false,
    },
    fill: { sky: '#8293c4', ground: '#5c5660', power: 0.72 },
    air: { density: 0.012, ambient: [0.1, 0.095, 0.125], sun: 0.6, far: '#2b2e40', farDensity: 0.004 },
    wet: 0.8, environment: 0.7, lamps: 1,
    grade: { gain: [1.03, 1, 0.98], lift: [0, 0.001, 0.006], saturation: 1.1, contrast: 1.08 },
  },
];

export const BGC = premade({ id: 'bgc', name: 'Bonifacio Global City', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], pocket: 16, masonry: { dust: '#bdbab2', chips: '#d2cfc7' } });
