import { type Look, towards } from '../Look.ts';
import { type StageData, premade } from './Premade.ts';
import data from './data/divisoria.json' with { type: 'json' };

const LOOKS: Look[] = [
  {
    id: 'night', name: 'Night',
    sun: { direction: towards(160, 40), color: '#9db8ff', power: 0.8 },
    sky: {
      zenith: [0.014, 0.022, 0.055], mid: [0.035, 0.045, 0.085], low: [0.16, 0.11, 0.08], far: [0.09, 0.08, 0.09], glow: [0.06, 0.06, 0.09],
      cloudLit: [0.17, 0.16, 0.19], cloudDark: [0.045, 0.045, 0.07], cover: 0.4, volume: true,
    },
    fill: { sky: '#8292bd', ground: '#5a4a3c', power: 0.65 },
    air: { density: 0.0075, ambient: [0.115, 0.085, 0.065], sun: 0.7, far: '#3a3236', farDensity: 0.0025 },
    wet: 0.7, environment: 0.75, lamps: 1.1,
    grade: { gain: [1.05, 1, 0.95], lift: [-0.001, 0.002, 0.007], saturation: 1.1, contrast: 1.07 },
  },
  {
    id: 'dawn', name: 'Dawn',
    sun: { direction: towards(88, 10), color: '#ffa873', power: 3 },
    sky: {
      zenith: [0.12, 0.2, 0.4], mid: [0.38, 0.4, 0.52], low: [1.05, 0.62, 0.42], far: [0.42, 0.38, 0.44], glow: [0.7, 0.4, 0.24],
      cloudLit: [0.95, 0.66, 0.54], cloudDark: [0.27, 0.26, 0.36], cover: 0.4, volume: true,
    },
    fill: { sky: '#a8b6e2', ground: '#7a6250', power: 0.95 },
    air: { density: 0.0085, ambient: [0.27, 0.22, 0.22], sun: 1.8, far: '#a08c90', farDensity: 0.002 },
    wet: 0.55, environment: 0.85, lamps: 0.55,
    grade: { gain: [1.04, 1, 0.96], lift: [-0.002, 0.001, 0.006], saturation: 1.08, contrast: 1.06 },
  },
];

const SIDE = Math.PI / 2;
/** Rails of clothes on the walks and in the hall: they hide somebody, and stop nothing. */
const RAILS: NonNullable<Parameters<typeof premade>[0]['more']> = {
  'straight-a': [['clothes_rail', -7.1, 0.14, 4.6, SIDE], ['clothes_rail', 7.1, 0.14, -5.2, SIDE]],
  'tee-a': [['clothes_rail', 7.1, 0.14, -11.5, SIDE], ['clothes_rail', -7.1, 0.14, 11.5, SIDE]],
  landmark: [['clothes_rail', -10.5, 0, 9.4, 0], ['clothes_rail', 10.5, 0, -9.4, 0], ['clothes_rail', -22, 0, 2.2, SIDE], ['clothes_rail', 22, 0, -2.2, SIDE]],
};

export const DIVISORIA = premade({ id: 'divisoria', name: 'Divisoria', data: data as unknown as StageData, looks: LOOKS, proven: [1, 2, 3], masonry: { dust: '#a9a294', chips: '#cfc8b8' }, more: RAILS });
