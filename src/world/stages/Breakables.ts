import { type Material, Vector3 } from 'three';
import type { DestructionSystem, PropArchetypeDef, PropPart } from '../DestructionSystem';
import { boxPoly, cylinderPoly } from '../Fracture';
import type { MaterialLibrary } from '../MaterialLibrary';
import type { Kit } from './Kit';
import type { ModelPainter } from './StageModels';

type RGB = [number, number, number];
const box = (w: number, h: number, d: number, x: number, y: number, z: number, pieces: number, color: RGB): PropPart => ({ poly: boxPoly(w, h, d, new Vector3(x, y, z)), pieces, color });
const drum = (r: number, h: number, x: number, y: number, z: number, pieces: number, color: RGB, sides = 10): PropPart => ({ poly: cylinderPoly(r, h, sides, new Vector3(x, y, z)), pieces, color });

const CLAY: RGB = [0.42, 0.2, 0.13];
const BROWN: RGB = [0.8, 0.7, 0.62];
const CANE: RGB = [0.42, 0.31, 0.14];
const GLAZE: RGB[] = [[0.12, 0.28, 0.42], [0.62, 0.66, 0.6], [0.36, 0.12, 0.08], [0.16, 0.34, 0.24]];

interface Recipe extends Pick<PropArchetypeDef, 'hp' | 'density' | 'surface'> { skin: string; parts: PropPart[] }

/** What the pieces are cut from. While it is whole a prop shows its model; these shapes only have to fill the same room. */
const RECIPES: Record<string, Recipe> = {
  burnay_jar: { hp: 16, density: 26, surface: 'concrete', skin: 'clay', parts: [drum(0.3, 0.45, 0, 0.23, 0, 5, CLAY), drum(0.39, 0.3, 0, 0.6, 0, 6, CLAY), drum(0.24, 0.24, 0, 0.87, 0, 3, CLAY)] },
  jar_row: {
    hp: 20, density: 26, surface: 'concrete', skin: 'clay',
    parts: [box(1.9, 0.1, 0.5, 0, 0.06, 0, 3, [0.3, 0.2, 0.13]), ...[-0.66, 0, 0.66].map((x) => drum(0.29, 0.62, x, 0.44, 0, 6, CLAY))],
  },
  wood_bench: { hp: 40, density: 22, surface: 'wood', skin: 'narra_wood', parts: [box(1.6, 0.08, 0.44, 0, 0.44, 0, 5, BROWN), box(1.6, 0.36, 0.06, 0, 0.7, -0.2, 4, BROWN), box(0.08, 0.42, 0.42, -0.68, 0.21, 0, 1, BROWN), box(0.08, 0.42, 0.42, 0.68, 0.21, 0, 1, BROWN)] },
  capiz_screen: { hp: 18, density: 12, surface: 'glass', skin: 'capiz_shell', parts: [box(1.56, 1.76, 0.05, 0, 0.98, 0, 16, [1, 1, 1]), box(0.07, 1.9, 0.08, -0.77, 0.95, 0, 2, [0.35, 0.22, 0.14]), box(0.07, 1.9, 0.08, 0.77, 0.95, 0, 2, [0.35, 0.22, 0.14])] },
  jar_shelf: {
    hp: 45, density: 24, surface: 'wood', skin: 'dark_timber',
    parts: [
      box(0.07, 1.66, 0.46, -0.76, 0.83, 0, 2, BROWN), box(0.07, 1.66, 0.46, 0.76, 0.83, 0, 2, BROWN), ...[0.12, 0.66, 1.2].map((y) => box(1.46, 0.05, 0.46, 0, y, 0, 3, BROWN)),
      ...[0.36, 0.9, 1.42].flatMap((y, i) => [-0.48, 0, 0.48].map((x, k) => drum(0.16, 0.36, x, y, 0, 3, GLAZE[(i + k) % 4] as RGB, 8))),
    ],
  },
  mirror_stand: { hp: 14, density: 14, surface: 'glass', skin: 'dark', parts: [box(0.86, 1.56, 0.04, 0, 0.98, 0, 14, [0.75, 0.82, 0.86]), box(0.07, 1.8, 0.1, -0.46, 0.9, 0, 2, [0.4, 0.22, 0.12]), box(0.07, 1.8, 0.1, 0.46, 0.9, 0, 2, [0.4, 0.22, 0.12])] },
  fish_tub: { hp: 24, density: 14, surface: 'wood', skin: 'paint', parts: [drum(0.48, 0.42, 0, 0.21, 0, 9, [0.05, 0.2, 0.45]), drum(0.5, 0.12, 0, 0.5, 0, 5, [0.06, 0.24, 0.52])] },
  plastic_stools: { hp: 16, density: 8, surface: 'wood', skin: 'paint', parts: [box(0.36, 0.95, 0.36, -0.24, 0.48, -0.2, 6, [0.55, 0.05, 0.04]), box(0.36, 0.72, 0.36, 0.24, 0.36, -0.1, 5, [0.04, 0.18, 0.5]), box(0.36, 0.46, 0.36, 0, 0.23, 0.26, 4, [0.6, 0.4, 0.04])] },
  egg_trays: { hp: 14, density: 10, surface: 'wood', skin: 'paint', parts: [box(0.84, 0.4, 0.62, 0, 0.22, 0, 5, [0.42, 0.28, 0.16]), box(0.38, 0.54, 0.56, -0.21, 0.72, 0, 7, [0.5, 0.42, 0.33]), box(0.38, 0.54, 0.56, 0.21, 0.72, 0, 7, [0.72, 0.62, 0.5])] },
  glass_case: { hp: 18, density: 18, surface: 'glass', skin: 'paint', parts: [box(1.26, 0.42, 0.56, 0, 0.21, 0, 5, [0.15, 0.03, 0.016]), box(1.28, 0.6, 0.03, 0, 0.77, 0.27, 9, [0.6, 0.7, 0.72]), box(1.28, 0.03, 0.56, 0, 1.07, 0, 7, [0.6, 0.7, 0.72]), box(0.03, 0.6, 0.5, -0.62, 0.77, 0, 3, [0.6, 0.7, 0.72]), box(0.03, 0.6, 0.5, 0.62, 0.77, 0, 3, [0.6, 0.7, 0.72])] },
  basin_stack: { hp: 12, density: 6, surface: 'wood', skin: 'paint', parts: [drum(0.33, 0.22, 0, 0.11, 0, 5, [0.02, 0.12, 0.38]), drum(0.36, 0.2, 0, 0.32, 0, 5, [0.55, 0.03, 0.025]), drum(0.36, 0.2, 0, 0.52, 0, 5, [0.03, 0.26, 0.1]), drum(0.16, 0.26, 0, 0.75, 0, 3, [0.03, 0.27, 0.3], 8)] },
  gas_stove: { hp: 45, density: 30, surface: 'metal', skin: 'metal', parts: [box(1.1, 0.05, 0.68, 0, 0.8, 0, 4, [0.5, 0.5, 0.5]), box(1.02, 0.56, 0.05, 0, 0.48, 0.31, 5, [0.4, 0.05, 0.03]), drum(0.15, 0.46, -0.3, 0.4, -0.08, 1, [0.03, 0.14, 0.38]), drum(0.22, 0.12, 0.27, 0.92, 0, 2, [0.1, 0.1, 0.1]), drum(0.17, 0.14, -0.27, 0.92, 0, 1, [0.5, 0.5, 0.5])] },
  school_desk: { hp: 16, density: 14, surface: 'wood', skin: 'paint', parts: [box(0.42, 0.04, 0.4, 0, 0.44, 0, 3, [0.3, 0.19, 0.1]), box(0.42, 0.3, 0.04, 0, 0.7, -0.2, 3, [0.3, 0.19, 0.1]), box(0.3, 0.03, 0.36, 0.2, 0.68, 0.12, 2, [0.34, 0.22, 0.12]), box(0.04, 0.44, 0.38, -0.19, 0.22, 0, 1, [0.12, 0.12, 0.12]), box(0.04, 0.44, 0.38, 0.19, 0.22, 0, 1, [0.12, 0.12, 0.12])] },
  water_drum: { hp: 30, density: 14, surface: 'metal', skin: 'paint', parts: [drum(0.29, 0.44, 0, 0.23, 0, 6, [0.03, 0.12, 0.34]), drum(0.29, 0.44, 0, 0.68, 0, 6, [0.03, 0.12, 0.34])] },
  window_frame: { hp: 14, density: 14, surface: 'glass', skin: 'paint', parts: [box(1.2, 1.2, 0.03, 0, 0.72, 0, 14, [0.4, 0.42, 0.42]), box(0.09, 1.4, 0.1, -0.65, 0.72, 0, 2, [0.24, 0.16, 0.1]), box(0.09, 1.4, 0.1, 0.65, 0.72, 0, 2, [0.24, 0.16, 0.1]), box(1.3, 0.09, 0.1, 0, 1.38, 0, 2, [0.24, 0.16, 0.1]), box(1.3, 0.09, 0.1, 0, 0.06, 0, 2, [0.24, 0.16, 0.1])] },
  fish_basket: { hp: 12, density: 8, surface: 'wood', skin: 'sawali_weave', parts: [drum(0.33, 0.4, 0, 0.2, 0, 8, [0.8, 0.72, 0.58]), drum(0.38, 0.14, 0, 0.47, 0, 6, [0.85, 0.76, 0.6])] },
  clay_jar: { hp: 16, density: 26, surface: 'concrete', skin: 'clay', parts: [drum(0.24, 0.32, 0, 0.16, 0, 4, CLAY), drum(0.32, 0.34, 0, 0.49, 0, 7, CLAY), drum(0.2, 0.2, 0, 0.77, 0, 3, CLAY)] },
  clay_pot: { hp: 14, density: 26, surface: 'concrete', skin: 'clay', parts: [drum(0.24, 0.28, 0, 0.14, 0, 4, CLAY), drum(0.32, 0.3, 0, 0.43, 0, 7, CLAY), drum(0.2, 0.2, 0, 0.69, 0, 3, CLAY)] },
  drying_rack: { hp: 14, density: 8, surface: 'wood', skin: 'paint', parts: [...[-1, 1].map((x) => box(0.07, 1.7, 0.5, x, 0.85, 0, 2, CANE)), ...[0.85, 1.6].map((y) => box(2.1, 0.06, 0.06, 0, y, 0, 4, CANE)), box(1.8, 0.4, 0.04, 0, 1.32, 0, 9, [0.3, 0.24, 0.18])] },
  bamboo_rack: { hp: 14, density: 8, surface: 'wood', skin: 'paint', parts: [...[-0.9, 0.9].map((x) => box(0.07, 1.7, 0.5, x, 0.85, 0, 2, CANE)), ...[0.85, 1.6].map((y) => box(1.9, 0.06, 0.06, 0, y, 0, 4, CANE)), box(1.6, 0.4, 0.04, 0, 1.32, 0, 8, [0.3, 0.24, 0.18])] },
  orchid_basket: { hp: 10, density: 8, surface: 'wood', skin: 'sawali_weave', parts: [drum(0.3, 0.4, 0, 0.2, 0, 8, [0.8, 0.72, 0.58]), drum(0.26, 0.24, 0, 0.5, 0, 6, [0.2, 0.32, 0.1])] },
  lantern_post: { hp: 12, density: 14, surface: 'wood', skin: 'driftwood_plank', parts: [drum(0.18, 0.17, 0, 0.09, 0, 4, BROWN), box(0.08, 1.95, 0.08, 0, 1.1, 0, 6, BROWN), box(0.16, 0.26, 0.16, 0, 1.84, 0.16, 4, [0.55, 0.1, 0.06])] },
  bamboo_screen: { hp: 16, density: 9, surface: 'wood', skin: 'sawali_weave', parts: [box(1.72, 1.66, 0.04, 0, 0.9, 0, 15, [0.9, 0.82, 0.66]), ...[-0.87, 0, 0.87].map((x) => box(0.06, 1.8, 0.07, x, 0.9, 0, 2, [0.8, 0.7, 0.5]))] },
  bamboo_fence: { hp: 16, density: 9, surface: 'wood', skin: 'paint', parts: [...[-1.1, -0.37, 0.37, 1.1].map((x) => box(0.07, 1.2, 0.07, x, 0.6, 0, 2, CANE)), ...[0.3, 0.68, 1.05].map((y) => box(2.36, 0.05, 0.05, 0, y, 0.03, 5, CANE)), ...[-0.93, -0.74, -0.55, -0.18, 0, 0.18, 0.55, 0.74, 0.93].map((x) => box(0.035, 1, 0.035, x, 0.55, -0.03, 2, CANE))] },
  fish_crate: { hp: 20, density: 14, surface: 'wood', skin: 'driftwood_plank', parts: [box(0.95, 0.38, 0.72, 0, 0.2, 0, 7, BROWN), box(0.9, 0.36, 0.7, 0.04, 0.58, 0, 7, BROWN)] },
  glass_floats: { hp: 8, density: 14, surface: 'glass', skin: 'paint', parts: [[-0.2, 0.16, -0.18], [0.2, 0.16, -0.14], [-0.02, 0.16, 0.22], [0, 0.42, 0]].map(([x, y, z], i) => drum(0.17, 0.3, x as number, y as number, z as number, 5, ([[0.06, 0.3, 0.24], [0.05, 0.2, 0.34], [0.1, 0.34, 0.2], [0.08, 0.26, 0.3]] as RGB[])[i] as RGB, 8)) },
  basket_stack: { hp: 14, density: 8, surface: 'wood', skin: 'sawali_weave', parts: [drum(0.38, 0.42, 0, 0.21, 0, 7, [0.8, 0.72, 0.58]), drum(0.3, 0.34, 0.03, 0.59, 0, 5, [0.75, 0.66, 0.52]), drum(0.25, 0.32, -0.03, 0.94, 0.02, 4, [0.85, 0.78, 0.64])] },
  rice_mortar: { hp: 45, density: 30, surface: 'wood', skin: 'driftwood_plank', parts: [drum(0.28, 0.2, 0, 0.1, 0, 4, BROWN), drum(0.21, 0.14, 0, 0.27, 0, 2, BROWN), drum(0.32, 0.26, 0, 0.47, 0, 6, BROWN), box(0.07, 0.42, 0.07, 0.15, 0.66, 0.05, 2, BROWN)] },
  mannequin_group: { hp: 16, density: 12, surface: 'wood', skin: 'paint', parts: [box(1.4, 0.1, 0.8, 0, 0.05, 0, 3, [0.75, 0.74, 0.7]), ...[-0.42, 0.02, 0.44].flatMap((x, i) => [drum(0.15, 0.8, x, 0.5, 0, 4, ([[0.05, 0.06, 0.08], [0.2, 0.05, 0.04], [0.1, 0.16, 0.3]] as RGB[])[i] as RGB), drum(0.18, 0.55, x, 1.2, 0, 5, ([[0.5, 0.36, 0.16], [0.42, 0.24, 0.26], [0.14, 0.19, 0.12]] as RGB[])[i] as RGB), drum(0.08, 0.3, x, 1.68, 0, 2, [0.7, 0.67, 0.62])])] },
  perfume_case: { hp: 14, density: 18, surface: 'glass', skin: 'paint', parts: [box(1.2, 0.62, 0.6, 0, 0.31, 0, 5, [0.05, 0.045, 0.05]), box(1.18, 0.74, 0.03, 0, 1, 0.28, 10, [0.6, 0.7, 0.72]), box(1.18, 0.74, 0.03, 0, 1, -0.28, 8, [0.6, 0.7, 0.72]), box(1.2, 0.03, 0.6, 0, 1.38, 0, 4, [0.75, 0.74, 0.7]), ...[-0.4, -0.13, 0.13, 0.4].map((x, i) => box(0.1, 0.16, 0.1, x, 0.75, 0, 2, ([[0.6, 0.3, 0.36], [0.3, 0.45, 0.6], [0.7, 0.5, 0.2], [0.5, 0.6, 0.45]] as RGB[])[i] as RGB))] },
  arcade_cabinet: { hp: 60, density: 26, surface: 'wood', skin: 'paint', parts: [box(0.78, 0.86, 0.76, 0, 0.43, -0.05, 5, [0.03, 0.05, 0.27]), box(0.78, 0.6, 0.5, 0, 1.2, -0.18, 6, [0.02, 0.02, 0.03]), box(0.78, 0.26, 0.7, 0, 1.66, -0.08, 4, [0.8, 0.36, 0.03])] },
  popcorn_cart: { hp: 22, density: 14, surface: 'glass', skin: 'paint', parts: [box(1.0, 0.24, 0.62, 0, 0.66, 0, 5, [0.38, 0.01, 0.01]), box(0.9, 0.62, 0.03, 0, 1.1, 0.29, 8, [0.6, 0.66, 0.66]), box(0.9, 0.3, 0.5, 0, 0.93, 0, 9, [0.85, 0.7, 0.3]), box(1.1, 0.2, 0.72, 0, 1.52, 0, 5, [0.38, 0.01, 0.01]), box(0.06, 0.54, 0.54, -0.54, 0.27, 0, 3, [0.4, 0.23, 0.03]), box(0.06, 0.54, 0.54, 0.54, 0.27, 0, 3, [0.4, 0.23, 0.03])] },
  phone_booth: { hp: 40, density: 20, surface: 'glass', skin: 'paint', parts: [box(0.9, 0.22, 0.9, 0, 1.98, 0, 4, [0.58, 0.09, 0.012]), box(0.9, 1.8, 0.05, 0, 0.95, -0.42, 6, [0.58, 0.09, 0.012]), ...[-0.43, 0.43].flatMap((x) => [box(0.04, 0.7, 0.84, x, 0.4, 0, 3, [0.52, 0.08, 0.01]), box(0.03, 1.1, 0.8, x, 1.3, 0, 8, [0.6, 0.68, 0.64])]), box(0.32, 0.45, 0.15, 0, 1.32, -0.33, 2, [0.03, 0.03, 0.03])] },
  record_bin: { hp: 24, density: 16, surface: 'wood', skin: 'paint', parts: [box(1.4, 0.44, 0.7, 0, 0.5, 0, 7, [0.24, 0.13, 0.07]), ...[-0.51, -0.17, 0.17, 0.51].map((x, i) => box(0.31, 0.3, 0.55, x, 0.82, 0, 7, ([[0.5, 0.06, 0.04], [0.06, 0.16, 0.42], [0.7, 0.4, 0.05], [0.08, 0.3, 0.16]] as RGB[])[i] as RGB))] },
  shoe_rack: { hp: 26, density: 14, surface: 'wood', skin: 'paint', parts: [...[-0.78, 0.78].map((x) => box(0.04, 1.6, 0.38, x, 0.8, 0, 3, [0.24, 0.13, 0.07])), ...[0.1, 0.64, 1.18, 1.58].map((y) => box(1.52, 0.04, 0.38, 0, y, 0, 3, [0.24, 0.13, 0.07])), ...[0.2, 0.74, 1.28].map((y, i) => box(1.4, 0.14, 0.26, 0, y, 0, 9, ([[0.1, 0.05, 0.03], [0.4, 0.08, 0.05], [0.05, 0.05, 0.06]] as RGB[])[i] as RGB))] },
  bike_rack: { hp: 26, density: 20, surface: 'metal', skin: 'paint', parts: [...[-0.7, 0, 0.7].map((x) => box(0.05, 0.8, 0.46, x, 0.4, 0, 2, [0.42, 0.43, 0.44])), box(1.1, 0.06, 0.04, -0.02, 0.62, 0.09, 4, [0.03, 0.2, 0.22]), box(0.6, 0.6, 0.03, -0.5, 0.35, 0.09, 4, [0.03, 0.03, 0.03]), box(0.6, 0.6, 0.03, 0.52, 0.35, 0.09, 4, [0.03, 0.03, 0.03])] },
  bin_pair: { hp: 34, density: 16, surface: 'metal', skin: 'paint', parts: [box(0.47, 1, 0.52, -0.25, 0.52, 0, 6, [0.36, 0.37, 0.38]), box(0.47, 1, 0.52, 0.25, 0.52, 0, 6, [0.36, 0.37, 0.38]), box(0.47, 0.05, 0.53, -0.25, 1.06, 0, 2, [0.05, 0.2, 0.07]), box(0.47, 0.05, 0.53, 0.25, 1.06, 0, 2, [0.03, 0.11, 0.25])] },
  glass_poster_stand: { hp: 16, density: 16, surface: 'glass', skin: 'paint', parts: [box(1.2, 1.72, 0.12, 0, 1.02, 0, 14, [0.12, 0.3, 0.42]), box(1.1, 0.06, 0.3, 0, 0.03, 0, 2, [0.1, 0.085, 0.07])] },
  shrub: { hp: 16, density: 5, surface: 'wood', skin: 'paint', parts: [drum(0.6, 0.8, 0, 0.7, 0, 10, [0.06, 0.17, 0.04]), drum(0.55, 0.22, 0, 0.11, 0, 4, [0.1, 0.085, 0.07])] },
  cafe_set: { hp: 18, density: 12, surface: 'wood', skin: 'paint', parts: [drum(0.36, 0.04, 0, 0.73, 0, 5, [0.75, 0.74, 0.7], 14), drum(0.05, 0.7, 0, 0.36, 0, 2, [0.05, 0.05, 0.05], 6), ...[-0.47, 0.47].flatMap((x) => [box(0.4, 0.04, 0.4, x, 0.45, 0, 3, [0.4, 0.25, 0.13]), box(0.03, 0.4, 0.38, x * 1.43, 0.75, 0, 4, [0.4, 0.25, 0.13]), box(0.3, 0.42, 0.03, x, 0.21, 0.15, 2, [0.05, 0.05, 0.05])])] },
  book_table: { hp: 26, density: 16, surface: 'wood', skin: 'paint', parts: [box(1.6, 0.05, 0.9, 0, 0.7, 0, 5, [0.4, 0.26, 0.14]), ...[-0.74, 0.74].map((x) => box(0.07, 0.68, 0.84, x, 0.34, 0, 2, [0.38, 0.24, 0.13])), ...[-0.6, -0.3, 0, 0.3, 0.6].flatMap((x, i) => [-0.22, 0.2].map((z, k) => box(0.2, 0.12, 0.26, x, 0.79, z, 4, ([[0.5, 0.06, 0.04], [0.06, 0.16, 0.42], [0.7, 0.4, 0.05], [0.08, 0.3, 0.16], [0.7, 0.66, 0.56]] as RGB[])[(i + k * 2) % 5] as RGB)))] },
  grocery_shelf: { hp: 34, density: 14, surface: 'metal', skin: 'paint', parts: [box(2, 0.14, 0.6, 0, 0.07, 0, 3, [0.05, 0.05, 0.05]), ...[0.5, 0.92, 1.34].map((y) => box(1.96, 0.03, 0.58, 0, y, 0, 3, [0.7, 0.69, 0.66])), box(1.98, 1.55, 0.03, 0, 0.92, 0, 6, [0.7, 0.69, 0.66]), ...[0.27, 0.67, 1.09, 1.52].map((y, i) => box(1.8, 0.24, 0.5, 0, y, 0, 13, ([[0.5, 0.06, 0.04], [0.7, 0.4, 0.05], [0.06, 0.16, 0.42], [0.08, 0.3, 0.16]] as RGB[])[i] as RGB))] },
  balloon_cart: { hp: 14, density: 6, surface: 'wood', skin: 'paint', parts: [box(0.86, 0.44, 0.56, 0, 0.66, 0, 5, [0.8, 0.68, 0.38]), box(0.9, 0.4, 0.06, 0, 0.27, 0, 3, [0.05, 0.16, 0.38]), ...([[-0.2, 1.45, 0], [0.2, 1.4, 0.1], [0, 1.65, 0], [0.05, 1.4, -0.22], [-0.1, 1.42, 0.22]] as const).map(([x, y, z], i) => drum(0.13, 0.26, x, y, z, 4, ([[0.55, 0.04, 0.03], [0.06, 0.16, 0.42], [0.75, 0.4, 0.04], [0.08, 0.34, 0.16], [0.65, 0.2, 0.3]] as RGB[])[i] as RGB, 8))] },
  ice_box: { hp: 22, density: 14, surface: 'wood', skin: 'paint', parts: [box(1.1, 0.66, 0.7, 0, 0.47, 0, 7, [0.55, 0.04, 0.03]), box(0.96, 0.12, 0.56, 0, 0.84, 0, 12, [0.6, 0.74, 0.82]), ...[-0.3, 0, 0.3].map((x, i) => drum(0.035, 0.24, x, 0.98, 0, 2, ([[0.04, 0.26, 0.1], [0.6, 0.26, 0.03], [0.1, 0.03, 0.01]] as RGB[])[i] as RGB, 7))] },
  parasol: { hp: 14, density: 6, surface: 'wood', skin: 'paint', parts: [drum(0.3, 0.1, 0, 0.05, 0, 3, [0.5, 0.49, 0.46]), drum(0.03, 2.2, 0, 1.2, 0, 3, [0.6, 0.55, 0.45], 6), drum(0.5, 0.04, 0, 0.71, 0, 4, [0.75, 0.74, 0.7], 14), drum(1.05, 0.1, 0, 2.08, 0, 14, [0.7, 0.3, 0.06], 12)] },
  palm_pot: { hp: 20, density: 14, surface: 'concrete', skin: 'paint', parts: [drum(0.33, 0.55, 0, 0.28, 0, 8, [0.58, 0.48, 0.32], 12), box(0.7, 0.05, 0.12, 0.2, 1.7, 0, 3, [0.07, 0.2, 0.04]), box(0.12, 0.05, 0.7, 0, 1.9, 0.2, 3, [0.07, 0.2, 0.04]), box(0.6, 0.05, 0.12, -0.25, 1.5, 0, 3, [0.07, 0.2, 0.04])] },
  relief_boxes: { hp: 18, density: 8, surface: 'wood', skin: 'paint', parts: [box(0.56, 0.4, 0.44, -0.3, 0.2, 0.1, 4, [0.38, 0.26, 0.14]), box(0.56, 0.4, 0.44, 0.3, 0.2, 0, 4, [0.42, 0.29, 0.16]), box(0.5, 0.36, 0.42, 0, 0.6, 0.05, 5, [0.36, 0.24, 0.13]), box(0.6, 0.24, 0.4, 0, 0.12, -0.32, 3, [0.4, 0.28, 0.16])] },
  jelly_tube: { hp: 20, density: 18, surface: 'glass', skin: 'paint', parts: [drum(0.5, 0.54, 0, 0.27, 0, 4, [0.03, 0.03, 0.035], 14), drum(0.46, 1.82, 0, 1.45, 0, 18, [0.2, 0.3, 0.6], 14), drum(0.5, 0.24, 0, 2.48, 0, 4, [0.03, 0.03, 0.035], 14)] },
  info_stand: { hp: 14, density: 16, surface: 'metal', skin: 'paint', parts: [box(0.8, 0.03, 0.4, 0, 0.015, 0, 1, [0.03, 0.03, 0.035]), box(0.1, 0.86, 0.06, 0, 0.45, -0.05, 2, [0.03, 0.03, 0.035]), box(0.9, 0.62, 0.07, 0, 1.17, 0, 9, [0.5, 0.6, 0.62])] },
  gift_shelf: { hp: 26, density: 14, surface: 'wood', skin: 'narra_wood', parts: [...[-0.78, 0.78].map((x) => box(0.04, 1.7, 0.5, x, 0.85, 0, 3, BROWN)), ...[0.12, 0.62, 1.12, 1.66].map((y) => box(1.54, 0.035, 0.48, 0, y, 0, 3, BROWN)), ...[0.22, 0.7, 1.22].flatMap((y, i) => [-0.48, -0.16, 0.16, 0.48].map((x, k) => box(0.16, 0.14, 0.14, x, y, 0.05, 1, ([[0.05, 0.28, 0.42], [0.8, 0.38, 0.05], [0.7, 0.12, 0.05]] as RGB[])[(i + k) % 3] as RGB)))] },
  dive_rack: { hp: 40, density: 26, surface: 'metal', skin: 'paint', parts: [...[-0.7, -0.42, -0.14, 0.14, 0.42, 0.7].map((x, i) => drum(0.09, 0.64, x, 0.34, 0.1, 2, ([[0.72, 0.42, 0.02], [0.6, 0.65, 0.68], [0.03, 0.16, 0.38]] as RGB[])[i % 3] as RGB, 10)), ...[-0.55, 0, 0.55].map((x) => box(0.38, 0.62, 0.1, x, 1.12, -0.06, 3, [0.03, 0.04, 0.05])), ...[-0.86, 0.86].map((x) => box(0.05, 1.56, 0.3, x, 0.78, 0, 2, [0.36, 0.38, 0.4]))] },
  coral_cluster: { hp: 50, density: 30, surface: 'concrete', skin: 'rockwork', parts: [drum(0.72, 0.42, 0, 0.21, 0, 12, [0.9, 0.9, 0.9]), box(0.3, 0.4, 0.26, -0.35, 0.6, 0.1, 5, [0.6, 0.15, 0.2]), drum(0.36, 0.14, 0.3, 0.68, -0.1, 5, [0.12, 0.34, 0.26]), box(0.26, 0.4, 0.26, 0, 0.64, 0.2, 5, [0.7, 0.5, 0.08])] },
};

/** Makes everything breakable that a stage from Blender uses. */
export function breakables(D: DestructionSystem, painter: ModelPainter, mats: MaterialLibrary, kit: Kit): void {
  for (const id of new Set(kit.props.map((p) => p.id))) {
    const recipe = RECIPES[id];
    if (!recipe) throw new Error(`Nobody has said how "${id}" breaks`);
    const { skin, ...rest } = recipe;
    D.define({ id, ...rest, exterior: painter.materials[skin] as Material, interior: recipe.surface === 'wood' ? mats.splinter : recipe.surface === 'glass' ? mats.glassEdge : mats.rubble, intact: painter.grouped(id) });
  }
}
