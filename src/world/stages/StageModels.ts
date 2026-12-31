import {
  BufferAttribute, BufferGeometry, Color, DoubleSide, Group, type InterleavedBufferAttribute, LineSegments, type Material, Matrix4, Mesh, MeshBasicMaterial, MeshPhysicalMaterial, MeshStandardMaterial, Points, RepeatWrapping,
  SRGBColorSpace, ShaderMaterial, type Texture, TextureLoader, Vector3, ShaderChunk,
} from 'three';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mulberry32 } from '../../core/math';
import { retry } from '../../core/retry';
import type { WreckPiece } from '../../fx/BlastAssets';
import { laundryMaterial } from '../Laundry';
import type { Look } from '../Look';
import type { MaterialLibrary } from '../MaterialLibrary';
import { type Wear, weather } from '../Surface';
import { CELL, CELLS } from './Grid';
import type { Kit, PlacedModel } from './Kit';

const MODELS = import.meta.glob<string>('../../assets/stages/*.glb', { query: '?url', import: 'default', eager: true });
const PICTURES = import.meta.glob<string>('../../assets/stages/*/*.webp', { query: '?url', import: 'default', eager: true });
/** Texture coordinates are stored this many times smaller than they are, to fit in 16 bits. */
const UV_SPAN = 32;

/** One material's share of a model, in the model's own space. */
interface Part {
  material: string;
  position: Float32Array;
  normal: Float32Array;
  uv: Float32Array | null;
  color: Float32Array | null;
  index: ArrayLike<number>;
}

/** The files of one location, read but not yet put in place. */
export interface StageModels {
  /** By name, then by level of detail (0 is the finest). Not every model has every level. */
  models: Map<string, (Part[] | undefined)[]>;
  pictures: Map<string, Texture>;
}

/** Half as wide and high: a quarter of the memory. */
function halve(t: Texture): void {
  const from = t.image as HTMLImageElement;
  if (from.width < 1024) return;
  const c = document.createElement('canvas');
  [c.width, c.height] = [from.width / 2, from.height / 2];
  const x = c.getContext('2d');
  if (!x) return;
  x.imageSmoothingQuality = 'high';
  x.drawImage(from, 0, 0, c.width, c.height);
  t.image = c;
}

/** The one colour a picture comes to from far off, in linear light. */
function average(t: Texture): [number, number, number] {
  const c = document.createElement('canvas');
  c.width = c.height = 32;
  const x = c.getContext('2d', { willReadFrequently: true });
  if (!x) return [1, 1, 1];
  x.drawImage(t.image as CanvasImageSource, 0, 0, 32, 32);
  const d = x.getImageData(0, 0, 32, 32).data;
  const sum: [number, number, number] = [0, 0, 0];
  for (let i = 0; i < d.length; i += 4) for (let k = 0; k < 3; k++) sum[k as 0] += ((d[i + k] as number) / 255) ** 2.2;
  return sum.map((v) => v / 1024) as [number, number, number];
}

export async function loadStageModels(id: string, smallMaps = false): Promise<StageModels> {
  const url = MODELS[`../../assets/stages/${id}.glb`];
  if (!url) throw new Error(`No models for ${id}`);
  const loader = new TextureLoader();
  const pictures = new Map<string, Texture>();
  const [gltf] = await Promise.all([
    retry(() => new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(url)),
    ...Object.entries(PICTURES).filter(([path]) => path.includes(`/${id}/`)).map(async ([path, at]) => {
      const name = path.slice(path.lastIndexOf('/') + 1, -5);
      const t = await retry(() => loader.loadAsync(at));
      t.wrapS = t.wrapT = RepeatWrapping;
      t.flipY = false;
      t.anisotropy = 8;
      if (name.endsWith('_base')) t.colorSpace = SRGBColorSpace;
      else if (smallMaps) halve(t);
      pictures.set(name, t);
    }),
  ]);
  const models: StageModels['models'] = new Map();
  gltf.scene.updateMatrixWorld(true);
  for (const node of gltf.scene.children) {
    const full = (node.userData.name as string | undefined) ?? node.name;
    const cut = full.lastIndexOf(':');
    const wreck = full.startsWith('wreck:');
    const name = wreck ? full : full.slice(0, cut);
    const parts: Part[] = [];
    node.traverse((o) => { if (o instanceof Mesh) parts.push(read(o)); });
    const levels = models.get(name) ?? [];
    const at = wreck ? 0 : Number(full.slice(cut + 1));
    levels[at] = [...(levels[at] ?? []), ...parts];
    models.set(name, levels);
  }
  gltf.scene.traverse((o) => { if (o instanceof Mesh) { (o.geometry as BufferGeometry).dispose(); (o.material as Material).dispose(); } });
  return { models, pictures };
}

/** Surfaces whose texture is laid on from the sides and from above, and the metres one picture covers: their files hold no coordinates. */
const PLACED: Record<string, number> = { volcanic_ash: 3, lava_rock: 3, scorched_plaster: 2, adobe_block: 2, viaduct_concrete: 2, karst_limestone: 4, coral_sand: 2, trodden_earth: 3 };
/** Lies flat enough to be laid on from above alone. */
const FLAT = /^(volcanic_ash|coral_sand|trodden_earth)$/;

function placed(position: ArrayLike<number>, normal: ArrayLike<number>, tile: number, flat: boolean): Float32Array {
  const uv = new Float32Array((position.length / 3) * 2);
  for (let i = 0; i < position.length / 3; i++) {
    const [x, y, z] = [position[i * 3], position[i * 3 + 1], position[i * 3 + 2]] as [number, number, number];
    const [a, b, c] = [normal[i * 3], normal[i * 3 + 1], normal[i * 3 + 2]].map((v) => Math.abs(v as number)) as [number, number, number];
    const up = flat || (b >= a && b >= c);
    uv[i * 2] = (up || c >= a ? x : z) / tile;
    uv[i * 2 + 1] = (up ? z : -y) / tile;
  }
  return uv;
}

/** Rough rock, where neighbouring corners face different ways: each face is laid on from one side, and corners two sides share are doubled. */
function split(position: Float32Array, normal: Float32Array, color: Float32Array | null, index: ArrayLike<number>, tile: number): Omit<Part, 'material'> {
  const known = new Map<number, number>();
  const P: number[] = [];
  const N: number[] = [];
  const U: number[] = [];
  const C: number[] = [];
  const I = new Uint32Array(index.length);
  const n = [0, 0, 0];
  for (let f = 0; f < index.length; f += 3) {
    for (let k = 0; k < 3; k++) n[k] = Math.abs([0, 1, 2].reduce((s, c) => s + (normal[(index[f + c] as number) * 3 + k] as number), 0));
    const [a, b, c] = n as [number, number, number];
    const side = b > a * 1.3 && b > c * 1.3 ? 1 : a > c ? 0 : 2;
    for (let c3 = 0; c3 < 3; c3++) {
      const v = index[f + c3] as number;
      const key = v * 3 + side;
      let at = known.get(key);
      if (at === undefined) {
        at = P.length / 3;
        known.set(key, at);
        const [x, y, z] = [position[v * 3], position[v * 3 + 1], position[v * 3 + 2]] as [number, number, number];
        P.push(x, y, z);
        N.push(normal[v * 3] as number, normal[v * 3 + 1] as number, normal[v * 3 + 2] as number);
        if (color) C.push(color[v * 3] as number, color[v * 3 + 1] as number, color[v * 3 + 2] as number);
        U.push((side === 0 ? z : x) / tile, (side === 1 ? z : -y) / tile);
      }
      I[f + c3] = at;
    }
  }
  return { position: new Float32Array(P), normal: new Float32Array(N), uv: new Float32Array(U), color: color ? new Float32Array(C) : null, index: I };
}

function read(mesh: Mesh): Part {
  const g = mesh.geometry as BufferGeometry;
  const flat = (name: string, size: number, scale = 1): Float32Array | null => {
    const a = g.getAttribute(name) as BufferAttribute | InterleavedBufferAttribute | undefined;
    if (!a) return null;
    const out = new Float32Array(a.count * size);
    for (let i = 0; i < a.count; i++) for (let k = 0; k < size; k++) out[i * size + k] = a.getComponent(i, k) * scale;
    return out;
  };
  const position = new BufferAttribute(flat('position', 3) as Float32Array, 3).applyMatrix4(mesh.matrixWorld);
  const material = (mesh.material as Material).name;
  const normal = flat('normal', 3) as Float32Array;
  const tile = PLACED[material];
  const index = (g.index as BufferAttribute).array;
  if (material === 'karst_limestone' && !g.getAttribute('uv')) return { material, ...split(position.array as Float32Array, normal, flat('color', 3), index, tile as number) };
  return {
    material, position: position.array as Float32Array, normal,
    uv: flat('uv', 2, UV_SPAN) ?? (tile ? placed(position.array, normal, tile, FLAT.test(material)) : null), color: flat('color', 3), index,
  };
}

/** Coarsest level that is still at least as good as asked, or the best there is. */
function level(levels: (Part[] | undefined)[], want: number): Part[] {
  for (let i = want; i >= 0; i--) if (levels[i]) return levels[i] as Part[];
  return levels.find((l) => l) ?? [];
}

/** Joins parts of one material into one geometry. */
class Merge {
  private readonly parts: { part: Part; matrix: Matrix4; tint: readonly number[] | null }[] = [];
  private vertices = 0;
  private indices = 0;

  add(part: Part, matrix: Matrix4, tint: readonly number[] | null = null): void {
    this.parts.push({ part, matrix, tint });
    this.vertices += part.position.length / 3;
    this.indices += part.index.length;
  }

  build(shape = false): BufferGeometry {
    const position = new Float32Array(this.vertices * 3);
    const normal = shape ? null : new Int8Array(this.vertices * 4);
    const uv = shape ? null : new Float32Array(this.vertices * 2);
    const color = shape ? null : new Uint8Array(this.vertices * 4).fill(255);
    const index = new Uint32Array(this.indices);
    let v = 0;
    let n = 0;
    for (const { part, matrix, tint } of this.parts) {
      const m = matrix.elements;
      const count = part.position.length / 3;
      // Washing keeps the way it faces in the fraction of u.
      const turn = part.material === 'laundry' ? Math.atan2(m[8] as number, m[0] as number) / 7 : 0;
      const round = (2 * Math.PI) / 7;
      const facing = (u: number): number => { const f = u - Math.floor(u) + turn; return Math.floor(u) + (((f % round) + round) % round); };
      // A fish keeps the way from the middle of its round, in metres.
      const swims = part.material === 'fish';
      for (let i = 0; i < count; i++) {
        const x = part.position[i * 3] as number;
        const y = part.position[i * 3 + 1] as number;
        const z = part.position[i * 3 + 2] as number;
        const o = v + i;
        position[o * 3] = (m[0] as number) * x + (m[8] as number) * z + (m[12] as number);
        position[o * 3 + 1] = y + (m[13] as number);
        position[o * 3 + 2] = (m[2] as number) * x + (m[10] as number) * z + (m[14] as number);
        if (!normal || !uv || !color) continue;
        const a = part.normal[i * 3] as number;
        const c = part.normal[i * 3 + 2] as number;
        normal[o * 4] = Math.round(((m[0] as number) * a + (m[8] as number) * c) * 127);
        normal[o * 4 + 1] = Math.round((part.normal[i * 3 + 1] as number) * 127);
        normal[o * 4 + 2] = Math.round(((m[2] as number) * a + (m[10] as number) * c) * 127);
        if (part.uv && swims) {
          const [du, dv] = [part.uv[i * 2] as number, part.uv[i * 2 + 1] as number];
          uv[o * 2] = (m[0] as number) * du + (m[8] as number) * dv;
          uv[o * 2 + 1] = (m[2] as number) * du + (m[10] as number) * dv;
        } else if (part.uv) { uv[o * 2] = turn ? facing(part.uv[i * 2] as number) : (part.uv[i * 2] as number); uv[o * 2 + 1] = part.uv[i * 2 + 1] as number; }
        if (part.color || tint) for (let k = 0; k < 3; k++) color[o * 4 + k] = Math.min(255, Math.round((part.color ? (part.color[i * 3 + k] as number) : 1) * (tint ? (tint[k] as number) : 1) * 255));
      }
      for (let i = 0; i < part.index.length; i++) index[n + i] = (part.index[i] as number) + v;
      v += count;
      n += part.index.length;
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(position, 3));
    if (normal && uv && color) {
      g.setAttribute('normal', new BufferAttribute(normal, 4, true));
      g.setAttribute('uv', new BufferAttribute(uv, 2));
      g.setAttribute('color', new BufferAttribute(color, 4, true));
    }
    g.setIndex(new BufferAttribute(index, 1));
    return g;
  }
}

/** Flat ground and lit or see-through things throw no shadow worth drawing. Leaves cast their own, with their holes. */
const NO_SHADOW = /^(cobble_dry|rain_asphalt|market_floor_wet|water|canal_mud|glow|glow_red|lava|leaf_cards|rice_seedling|coral_sand|trodden_earth|lit|glass|mall_shops|terrazzo|terrazzo_brown|marble_inlay|bay_paver|ice_rink|aquarium_floor|fish|tank_water|zoo_path|jungle_litter)$/;
/** Leaves glow yellow-green with the sun behind them. Goes by the same shadows as all other light. */
function shineThrough(shader: { fragmentShader: string }): void {
  const lit = 'reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );';
  shader.fragmentShader = shader.fragmentShader.replace('#include <lights_physical_pars_fragment>', ShaderChunk.lights_physical_pars_fragment.replace(lit, `${lit}
    reflectedLight.directDiffuse += saturate( - dot( geometryNormal, directLight.direction ) ) * directLight.color * vec3( 0.62, 0.70, 0.22 ) * BRDF_Lambert( material.diffuseColor );`));
}

/** Pictures with their own light, lettering or see-through edges. */
const UNWORN = /^(leaf_cards|rice_seedling|sign_board|shop_front|window_wall|mural_paint|ice_rink)$/;
/** Swept and polished indoor floors and walls stay clean; the open country gets no rain streaks. */
const INDOORS = { fade: 0.35, stain: 0.12, grain: 0.35 };
const COUNTRY = { stain: 0 };
const WEAR: Record<string, Wear> = {
  terrazzo: INDOORS, terrazzo_brown: INDOORS, marble_inlay: INDOORS, ceiling_grid: INDOORS, wood_veneer: INDOORS, timber_slat: INDOORS, barcode_panel: INDOORS, tile_orange: INDOORS,
  aquarium_floor: INDOORS, aquarium_wall: INDOORS, curtain_glass: { fade: 0.2, stain: 0.15, grain: 0 }, globe_steel: { fade: 0.4, stain: 0.3, grain: 0.3 }, gate_paint: { fade: 0.6, stain: 0.5 },
  karst_limestone: COUNTRY, coral_sand: COUNTRY, volcanic_ash: COUNTRY, trodden_earth: COUNTRY, jungle_litter: COUNTRY, lava_rock: COUNTRY, rampart_grass: COUNTRY, promenade_lawn: COUNTRY,
  green_wall: COUNTRY, bark_giant: COUNTRY, balete_root: COUNTRY, rockwork: COUNTRY, tarp_blue: { stain: 0.4 }, sail_striped: { stain: 0.3 }, capiz_shell: { fade: 0.5, stain: 0.5 },
};
const UP = new Vector3(0, 1, 0);
/** Everything far off that needs no material of its own, joined into one. */
const PLAIN = 'plain';
const SPECIAL = /^(glow|glow_red|lit|mall_shops|fish|tank_water|glass|lava|water|leaf_cards|rice_seedling|laundry|sign_board|shop_front|window_wall|car_glass|chrome)$/;
/** Hall floors run on from block to block however those are turned, so their pattern is laid out by where a point is. Metres one picture covers. */
const SPREAD: Record<string, number> = { terrazzo: 3, terrazzo_brown: 3, marble_inlay: 4, bay_paver: 3, aquarium_floor: 4, zoo_path: 3, jungle_litter: 2 };
const spread = (tile: number) => (shader: { vertexShader: string }): void => {
  shader.vertexShader = shader.vertexShader.replace('#include <uv_vertex>', `#include <uv_vertex>
    if (abs((mat3(modelMatrix) * normal).y) > 0.5) {
      vec2 lie = (modelMatrix * vec4(position, 1.0)).xz / ${tile.toFixed(2)};
      vMapUv = lie; vNormalMapUv = lie; vRoughnessMapUv = lie; vMetalnessMapUv = lie;
    }`);
};
const matrixOf = (m: { x: number; y: number; z: number; yaw: number }): Matrix4 => new Matrix4().makeRotationAxis(UP, m.yaw).setPosition(m.x, m.y, m.z);

/** Puts the models of a location in place: one mesh per material and cell, in three levels of detail. */
export class ModelPainter {
  readonly materials: Record<string, Material>;
  private readonly time = { value: 0 };
  /** What shines at night and so is not drawn plain. */
  private keepsOwn = /^$/;
  private readonly means = new Map<string, readonly number[]>();

  /** The colour a material comes to far off, or null for one that has to stay itself. */
  private mean(name: string): readonly number[] | null {
    if (SPECIAL.test(name) || this.keepsOwn.test(name)) return null;
    let c = this.means.get(name);
    if (!c) {
      const map = this.pack.pictures.get(`${name}_base`);
      this.means.set(name, c = map ? average(map) : [1, 1, 1]);
    }
    return c;
  }

  constructor(private readonly pack: StageModels, look: Look, private readonly mats: MaterialLibrary, private readonly detail = 1) {
    const names = new Set<string>();
    for (const levels of pack.models.values()) for (const l of levels) for (const p of l ?? []) names.add(p.material);
    this.materials = Object.fromEntries([...names].map((n) => [n, this.material(n, look)]));
    if (detail < 1) {
      this.materials[PLAIN] = weather(new MeshStandardMaterial({ roughness: 0.85, metalness: 0, vertexColors: true }), { grain: 0 });
      this.keepsOwn = (look.lamps ?? 0) > 0 ? /^(narra_wood|capiz_shell)$/ : /^$/;
    }
  }

  private material(name: string, look: Look): Material {
    const picture = (kind: string): Texture | null => this.pack.pictures.get(`${name}_${kind}`) ?? null;
    const lamps = look.lamps ?? 0;
    if (name === 'glow' || name === 'glow_red') {
      const c = name === 'glow' ? new Color(1, 0.62, 0.3) : new Color(1, 0.1, 0.05);
      return new MeshBasicMaterial({ color: c.multiplyScalar(0.7 + 2.1 * lamps), vertexColors: true });
    }
    // In the malls the corners of a lamp carry its colour, and the rooms behind the shop windows are one lit picture.
    if (name === 'lit') return new MeshBasicMaterial({ color: new Color().setScalar(0.05 + 2.2 * lamps), vertexColors: true });
    if (name === 'mall_shops') return new MeshBasicMaterial({ map: this.pack.pictures.get('mall_shops_base') ?? null, color: new Color().setScalar(0.07 + 1.25 * lamps), vertexColors: true });
    if (name === 'fish') {
      // Lit by the lamps over the tank more than by the hall.
      const m = new MeshStandardMaterial({ roughness: 0.35, metalness: 0.1, vertexColors: true });
      m.userData.shaderPatch = this.swim(0.25 + 0.75 * lamps);
      return m;
    }
    if (name === 'tank_water') return new MeshBasicMaterial({ color: new Color().setScalar(0.35 + 1.1 * lamps), vertexColors: true, transparent: true, opacity: 0.2, depthWrite: false, side: DoubleSide, forceSinglePass: true });
    if (name === 'glass') {
      const m = new MeshStandardMaterial({ roughness: 0.04, metalness: 0, vertexColors: true, transparent: true, opacity: 0.13, depthWrite: false, side: DoubleSide, forceSinglePass: true });
      m.envMapIntensity = 2.2;
      return m;
    }
    if (name === 'lava') {
      const m = new MeshBasicMaterial({ vertexColors: true });
      m.onBeforeCompile = this.crust(lamps > 0 ? 1.15 : 1.6);
      m.customProgramCacheKey = () => `lava-${lamps > 0}`;
      return m;
    }
    if (name === 'laundry') return laundryMaterial(this.mats.wind);
    const map = picture('base');
    if (name === 'car_paint') return weather(new MeshPhysicalMaterial({ roughness: 0.38, metalness: 0, clearcoat: 1, clearcoatRoughness: 0.07, vertexColors: true }), { fade: 0.3, stain: 0.6, grain: 0.15 });
    if (name === 'chrome' || name === 'car_glass') {
      const m = new MeshStandardMaterial({ roughness: name === 'chrome' ? 0.14 : 0.05, metalness: name === 'chrome' ? 1 : 0, vertexColors: true });
      m.envMapIntensity = name === 'chrome' ? 1.2 : 1.7;
      return m;
    }
    if (!map) {
      const [roughness, metalness] = ({ metal: [0.42, 0.85], paint: [0.45, 0], water: [0.05, 0], rubber: [0.9, 0], dark: [0.25, 0.1], cloth: [0.88, 0] } as Record<string, [number, number]>)[name] ?? [0.8, 0];
      const m = new MeshStandardMaterial({ roughness, metalness, vertexColors: true, side: name === 'cloth' ? DoubleSide : 0 });
      if (name === 'water') {
        m.envMapIntensity = 1.4;
        m.userData.shaderPatch = this.ripples(look.waves ?? 1);
        return m;
      }
      return weather(m, { grain: 0.7 });
    }
    const orm = picture('orm');
    const m = new MeshStandardMaterial({ map, normalMap: picture('normal'), roughnessMap: orm, metalnessMap: orm, roughness: orm ? 1 : 0.6, metalness: orm ? 1 : 0, vertexColors: true });
    // Turned over like the pictures themselves: glTF space runs the other way.
    m.normalScale.set(1, -1);
    if (name === 'leaf_cards' || name === 'rice_seedling') { m.alphaTest = 0.45; m.side = DoubleSide; }
    if (name === 'leaf_cards') { m.roughness = 0.5; m.userData.shaderPatch = shineThrough; }
    // Grass and seedlings are lit from above whichever side is seen.
    if (name === 'rice_seedling') m.userData.shaderPatch = (shader: { fragmentShader: string }) => { shader.fragmentShader = shader.fragmentShader.replace('#include <normal_fragment_begin>', 'float faceDirection = 1.0;\nvec3 normal = normalize(vNormal);\nvec3 nonPerturbedNormal = normal;'); };
    if (name === 'volcanic_ash') m.normalScale.multiplyScalar(0.38);
    if (name === 'coral_sand' || name === 'trodden_earth') m.normalScale.multiplyScalar(0.55);
    if (name === 'tarp_blue' || name === 'sail_striped') m.side = DoubleSide;
    if (name === 'narra_wood' && !this.pack.pictures.has('mall_shops_base')) m.userData.shaderPatch = rooms(lamps);
    const tile = SPREAD[name];
    if (tile) {
      const [lay, puddles] = [spread(tile), look.wet > 0 ? this.mats.puddlesInPlace() : null];
      m.userData.shaderPatch = (shader: Parameters<ReturnType<MaterialLibrary['puddlesInPlace']>>[0]) => { lay(shader); puddles?.(shader); };
    }
    if (name === 'rain_asphalt' || name === 'market_floor_wet') {
      // Seen flat along the street, its full relief would look like a ploughed field.
      m.normalScale.multiplyScalar(0.4);
      m.userData.shaderPatch = this.mats.puddlesInPlace();
    }
    if (name === 'sign_board' || name === 'shop_front' || name === 'window_wall') {
      // Light boxes: the picture shines by itself, the painted boards among it hardly at all, being dark.
      m.emissiveMap = map;
      m.emissive.set('#ffffff');
      if (name !== 'sign_board') {
        // Sixteen pictures in one: shutters and unlit windows stay dark (row counted from the top).
        const dark = name === 'shop_front' ? 'vEmissiveMapUv.y > 0.75 && vEmissiveMapUv.x < 0.5' : 'vEmissiveMapUv.y < 0.5';
        m.userData.shaderPatch = (shader: { fragmentShader: string }) => {
          shader.fragmentShader = shader.fragmentShader.replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
          if (${dark}) totalEmissiveRadiance = vec3(0.0);`);
        };
      }
      m.emissiveIntensity = name === 'sign_board' ? 0.25 + 0.95 * lamps : name === 'shop_front' ? 0.1 + 0.6 * lamps : 0.03 + 0.4 * lamps;
    }
    if (name === 'capiz_shell' && lamps > 0) {
      m.emissiveMap = map;
      m.emissive.set('#ffa850');
      m.emissiveIntensity = 0.55 * lamps;
    }
    return UNWORN.test(name) ? m : weather(m, WEAR[name] ?? {});
  }

  /** Every fish goes round the middle of its shoal, and its tail beats. */
  private swim(light: number): NonNullable<Material['onBeforeCompile']> {
    return (shader) => {
      shader.uniforms.waveTime = this.time;
      shader.vertexShader = shader.vertexShader.replace('void main() {', `uniform float waveTime;
        // The way from the middle is in the texture coordinates. One rate for all, or a fish would tear between its own points.
        vec3 swimTurn(vec3 p, float a) { float c = cos(a), s = sin(a); return vec3(p.x * c + p.z * s, p.y, p.z * c - p.x * s); }
        void main() {`).replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
        float swimAngle = waveTime * 0.13;
        objectNormal = swimTurn(objectNormal, swimAngle);`).replace('#include <begin_vertex>', `#include <begin_vertex>
        {
          vec3 off = vec3(uv.x, 0.0, uv.y);
          float beat = sin(dot(uv, vec2(8.0, 6.5)) + waveTime * 6.0) * 0.014;
          vec3 moved = off * (1.0 + beat / max(length(uv), 0.6));
          transformed += swimTurn(moved, swimAngle) - off;
          transformed.y += 0.05 * sin(waveTime * 0.7 + position.y * 0.9);
        }`);
      shader.fragmentShader = shader.fragmentShader.replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        totalEmissiveRadiance += vColor.rgb * vec3(0.55, 0.85, 1.0) * ${(0.42 * light).toFixed(3)};`);
    };
  }

  /** Two trains of small waves across the canal. */
  private ripples(height: number): NonNullable<Material['onBeforeCompile']> {
    return (shader) => {
      shader.uniforms.waveTime = this.time;
      shader.fragmentShader = shader.fragmentShader.replace('void main() {', 'uniform float waveTime;\nvoid main() {').replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
        {
          vec3 at = cameraPosition - vViewPosition * mat3(viewMatrix);
          vec2 s = vec2(0.0);
          float a = ${(0.05 * height).toFixed(4)};
          vec2 k = vec2(3.1, 1.3);
          for (int i = 0; i < 4; i++) { s += k * cos(dot(at.xz, k) + waveTime * (1.0 + float(i) * 0.45)) * a / length(k); k = mat2(0.35, 1.5, -1.45, 0.4) * k; a *= 0.72; }
          normal = normalize(mat3(viewMatrix) * normalize(vec3(-s.x, 1.0, -s.y)));
        }`).replace('#include <opaque_fragment>', `#include <opaque_fragment>
        // The mirrored flash of an explosion right above would be too bright to store.
        gl_FragColor.rgb = min(gl_FragColor.rgb, vec3(24.0));`);
    };
  }

  /** Molten rock: the model's colour says how hot it is, dark plates of crust drift over it. */
  private crust(power: number): NonNullable<Material['onBeforeCompile']> {
    return (shader) => {
      shader.uniforms.waveTime = this.time;
      shader.vertexShader = shader.vertexShader.replace('void main() {', 'varying vec3 lavaAt;\nvoid main() {').replace('#include <begin_vertex>', '#include <begin_vertex>\nlavaAt = (modelMatrix * vec4(position, 1.0)).xyz;');
      shader.fragmentShader = shader.fragmentShader.replace('void main() {', `
        uniform float waveTime;
        varying vec3 lavaAt;
        float lavaHash(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
        float lavaNoise(vec2 p) {
          vec2 i = floor(p), f = fract(p);
          f = f * f * (3.0 - 2.0 * f);
          return mix(mix(lavaHash(i), lavaHash(i + vec2(1.0, 0.0)), f.x), mix(lavaHash(i + vec2(0.0, 1.0)), lavaHash(i + vec2(1.0, 1.0)), f.x), f.y);
        }
        void main() {`).replace('#include <color_fragment>', `
        {
          // Far off, on the volcano, the same pattern in a larger size.
          float wide = length(lavaAt.xz) > 90.0 ? 0.04 : 1.0;
          vec2 p = (lavaAt.xz + lavaAt.y * vec2(0.7, 0.4)) * wide + vec2(0.0, waveTime * 0.12);
          float n = lavaNoise(p * 2.3) * 0.6 + lavaNoise(p * 6.1 + 7.0) * 0.4;
          float open = smoothstep(0.62, 0.36, abs(n - 0.45) * 2.6);
          float beat = 0.88 + 0.12 * sin(waveTime * 1.3 + lavaAt.x * 0.4 + lavaAt.z * 0.3);
          diffuseColor.rgb = vColor.rgb * (0.22 + 1.5 * open) * beat * ${power.toFixed(2)} * 2.0;
        }`);
    };
  }

  private levels(name: string): (Part[] | undefined)[] {
    const l = this.pack.models.get(name);
    if (!l) throw new Error(`The models have no "${name}"`);
    return l;
  }

  /** A model by itself, one mesh per material, for things that come and go. */
  single(name: string, detail = 0): Group {
    const g = new Group();
    for (const [material, geometry] of this.joined(name, detail)) {
      const m = new Mesh(geometry, this.materials[material]);
      m.castShadow = !NO_SHADOW.test(material);
      m.receiveShadow = true;
      g.add(m);
    }
    return g;
  }

  /** The same as one geometry with a group for each material. */
  grouped(name: string): { geometry: BufferGeometry; materials: Material[] } {
    const parts = this.joined(name, 0);
    const total = parts.reduce((n, [, g]) => n + g.getAttribute('position').count, 0);
    const out = new BufferGeometry();
    for (const key of ['position', 'normal', 'uv', 'color']) {
      const first = (parts[0] as [string, BufferGeometry])[1].getAttribute(key) as BufferAttribute;
      const array = new (first.array.constructor as new (n: number) => Float32Array)(total * first.itemSize);
      let at = 0;
      for (const [, g] of parts) { const a = g.getAttribute(key) as BufferAttribute; array.set(a.array, at); at += a.array.length; }
      out.setAttribute(key, new BufferAttribute(array, first.itemSize, first.normalized));
    }
    const index: number[] = [];
    let base = 0;
    parts.forEach(([, g], i) => {
      const from = index.length;
      for (const k of (g.index as BufferAttribute).array) index.push(k + base);
      out.addGroup(from, index.length - from, i);
      base += g.getAttribute('position').count;
      g.dispose();
    });
    out.setIndex(index);
    return { geometry: out, materials: parts.map(([m]) => this.materials[m] as Material) };
  }

  private joined(name: string, detail: number): [string, BufferGeometry][] {
    const merges = new Map<string, Merge>();
    for (const p of level(this.levels(name), detail)) (merges.get(p.material) ?? merges.set(p.material, new Merge()).get(p.material) as Merge).add(p, new Matrix4());
    return [...merges].map(([m, g]) => [m, g.build()]);
  }

  /** What a blown-up vehicle leaves behind, or null when the location has no wreck of it. */
  wreck(kind: string): { hull: BufferGeometry; pieces: WreckPiece[] } | null {
    const whole = (name: string): BufferGeometry | null => {
      const parts = this.pack.models.get(`wreck:${kind}_${name}`)?.[0];
      if (!parts) return null;
      const m = new Merge();
      for (const p of parts) m.add(p, new Matrix4());
      const g = m.build();
      g.deleteAttribute('color');
      return g;
    };
    const hull = whole('hull');
    if (!hull) return null;
    const pieces: WreckPiece[] = [];
    for (let i = 1; ; i++) {
      const g = whole(`panel_${i}`);
      if (!g) break;
      g.computeBoundingBox();
      const position = g.boundingBox?.getCenter(new Vector3()) ?? new Vector3();
      g.translate(-position.x, -position.y, -position.z);
      pieces.push({ geometry: g, position });
    }
    return { hull, pieces };
  }

  paint(kit: Kit): Group {
    const group = new Group();
    const cells = new Map<string, PlacedModel[]>();
    const half = (CELLS - 1) / 2;
    for (const m of kit.models) {
      const cell = (v: number): number => Math.max(-half, Math.min(half, Math.round(v / CELL)));
      const key = m.name === 'skyline' ? 'skyline' : `${cell(m.x)} ${cell(m.z)}`;
      (cells.get(key) ?? cells.set(key, []).get(key) as PlacedModel[]).push(m);
    }
    for (const [key, models] of cells) group.add(key === 'skyline' ? this.chunk(models, 1, false) : this.cell(models));
    return group;
  }

  private cell(models: PlacedModel[]): Group {
    const g = new Group();
    const details = [0, 1, 2].map((d) => this.chunk(models, d, d === 0, d === 2 && this.detail < 1));
    const box = (details[0] as Group).userData.box as { min: Vector3; max: Vector3 };
    g.add(...details);
    // Leaves aside, one plain shape casts the shadow of the whole cell: near and far version.
    const shades = [1, 2].map((d) => this.shade(models, d));
    g.add(...shades);
    g.userData.shades = shades;
    g.userData.details = details;
    g.userData.box = box;
    return g;
  }

  private shade(models: PlacedModel[], detail: number): Mesh {
    const shape = new Merge();
    for (const m of models) for (const p of level(this.levels(m.name), detail)) if (!NO_SHADOW.test(p.material)) shape.add(p, matrixOf(m));
    const g = shape.build(true);
    const mesh = new Mesh(g, new MeshBasicMaterial({ colorWrite: false, depthWrite: false }));
    mesh.castShadow = true;
    // Shadow maps are drawn first. In the picture itself there is nothing of it to draw.
    mesh.onBeforeRender = () => { g.setDrawRange(0, 0); };
    mesh.onAfterRender = () => { g.setDrawRange(0, Infinity); };
    return mesh;
  }

  private chunk(models: PlacedModel[], detail: number, shadows: boolean, plain = false): Group {
    const merges = new Map<string, Merge>();
    for (const m of models) {
      const matrix = matrixOf(m);
      for (const p of level(this.levels(m.name), detail)) {
        const tint = plain ? this.mean(p.material) : null;
        const into = tint ? PLAIN : p.material;
        (merges.get(into) ?? merges.set(into, new Merge()).get(into) as Merge).add(p, matrix, tint);
      }
    }
    const g = new Group();
    const min = new Vector3(Infinity, Infinity, Infinity);
    const max = new Vector3(-Infinity, -Infinity, -Infinity);
    for (const [name, merge] of merges) {
      const mesh = new Mesh(merge.build(), this.materials[name]);
      mesh.geometry.computeBoundingBox();
      min.min((mesh.geometry.boundingBox as { min: Vector3 }).min);
      max.max((mesh.geometry.boundingBox as { max: Vector3 }).max);
      mesh.receiveShadow = !/^(glow|lava|lit|glass|mall_shops)/.test(name);
      mesh.castShadow = shadows && name === 'leaf_cards';
      g.add(mesh);
    }
    g.userData.box = { min, max };
    return g;
  }

  /** Call every frame: shows each cell as fine as its distance deserves. */
  update(painted: Group, eye: Vector3, zoomed: boolean, dt: number): void {
    this.time.value += dt;
    for (const cell of painted.children) {
      const details = cell.userData.details as Group[] | undefined;
      if (!details) continue;
      const { min, max } = cell.userData.box as { min: Vector3; max: Vector3 };
      const d = Math.hypot(Math.max(min.x - eye.x, 0, eye.x - max.x), Math.max(min.z - eye.z, 0, eye.z - max.z)) * (zoomed ? 0.25 : 1) / this.detail;
      const want = d < 16 ? 0 : d < 50 ? 1 : 2;
      details.forEach((g, i) => { g.visible = i === want; });
      (cell.userData.shades as Mesh[]).forEach((m, i) => { m.visible = i === (d < 40 ? 0 : 1); });
    }
  }
}

/**
 * Rooms behind windows that are only a board painted all but black in the model. Each pixel looks on into a room of 3.4 x 3.1 x 3 m behind it: plaster walls with a
 * wooden dado, a boarded floor, a beamed ceiling, furniture along the back. `lamps` lights some of them.
 */
function rooms(lamps: number): NonNullable<Material['onBeforeCompile']> {
  return (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace('void main() {', `
      vec3 roomLight;
      float roomHash(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
      vec3 room(vec3 at, vec3 ray, vec3 n) {
        vec3 along = vec3(-n.z, 0.0, n.x);
        const vec3 S = vec3(3.4, 3.1, 3.0);
        vec3 p = vec3(dot(at, along), at.y, 0.0);
        vec3 d = vec3(dot(ray, along), ray.y, max(-dot(ray, n), 0.02));
        vec2 id = floor(p.xy / S.xy);
        vec3 q = vec3(p.xy - id * S.xy, 0.0);
        vec3 t = vec3((d.x > 0.0 ? S.x - q.x : -q.x) / (abs(d.x) < 1e-4 ? 1e-4 : d.x), (d.y > 0.0 ? S.y - q.y : -q.y) / (abs(d.y) < 1e-4 ? 1e-4 : d.y), S.z / d.z);
        float h = roomHash(id + floor(dot(at, n) * 0.5 + 0.25));
        float k = min(t.x, min(t.y, t.z));
        vec3 e = q + d * k;
        vec3 paint = mix(vec3(0.60, 0.52, 0.38), vec3(0.38, 0.48, 0.44), step(0.5, fract(h * 7.0)));
        vec3 wood = vec3(0.16, 0.085, 0.045);
        vec3 c;
        if (k == t.y) c = d.y > 0.0 ? mix(vec3(0.30, 0.22, 0.14), wood, step(0.72, fract(e.x * 1.9))) : wood * (1.1 + 0.5 * roomHash(vec2(floor(e.x * 6.0), id.y)));
        else {
          float u = k == t.z ? e.x : e.z;
          c = e.y < 0.95 ? wood * (0.9 + 0.5 * step(0.06, fract(u * 3.0))) : paint;
          if (k == t.z) {
            // Against the back wall: a cabinet, a doorway or framed pictures.
            float x = u - 0.5 - h * 1.3;
            if (h < 0.4) { if (x > 0.0 && x < 1.1 && e.y < 1.95) c = wood * (1.7 - 0.9 * step(0.93, fract(e.y * 2.1)) - 0.5 * step(0.47, abs(x - 0.55) / 1.1)); }
            else if (h < 0.7) { if (x > 0.0 && x < 0.9 && e.y < 2.1) c = vec3(0.02, 0.016, 0.012); else if (x > -0.09 && x < 0.99 && e.y < 2.19) c = wood * 1.6; }
            else { vec2 f = abs(vec2(fract(u / 1.1) * 1.1 - 0.55, e.y - 1.75)); if (f.x < 0.26 && f.y < 0.34) c = f.x < 0.2 && f.y < 0.28 ? vec3(0.32, 0.30, 0.22) * (0.6 + 0.5 * roomHash(floor(vec2(u, e.y) * 9.0))) : wood; }
          }
        }
        float lit = step(roomHash(id * 1.7 + 3.1), 0.45) * ${lamps.toFixed(3)};
        vec3 lampAt = vec3(S.x * 0.5, 2.5, 1.5);
        roomLight = c * vec3(1.0, 0.66, 0.36) * lit * 0.75 / (0.6 + dot(e - lampAt, e - lampAt));
        // Daylight falls off away from the opening and pools on the floor just inside.
        float day = exp(-e.z * 0.75) * (k == t.y && d.y < 0.0 ? 1.3 : 0.85);
        return c * day * (0.6 + 0.4 * smoothstep(0.0, 0.35, min(min(e.x, S.x - e.x), min(e.y, S.y - e.y))));
      }
      void main() {`)
      .replace('#include <color_fragment>', `#include <color_fragment>
        roomLight = vec3(0.0);
        {
          vec3 at = cameraPosition - vViewPosition * mat3(viewMatrix);
          // The model's own direction: one worked out from neighbouring pixels breaks down on slivers.
          vec3 n = vNormal * mat3(viewMatrix);
          vec3 ray = normalize(at - cameraPosition);
          if (dot(n, ray) > 0.0) n = -n;
          if (dot(n.xz, n.xz) > 0.5 && max(vColor.r, max(vColor.g, vColor.b)) < 0.045) diffuseColor.rgb = clamp(room(at, ray, normalize(vec3(n.x, 0.0, n.z))) * 0.42, 0.0, 1.0);
          roomLight = clamp(roomLight, 0.0, 4.0);
        }`)
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += roomLight;');
  };
}

/** Flakes of ash that sink and drift around the camera wherever it goes. Some still glow. */
export function ashfall(strength: number, embers: number): Points {
  const n = Math.round(2200 * strength);
  const at = new Float32Array(n * 3);
  const kind = new Float32Array(n * 2);
  const random = mulberry32(11);
  for (let i = 0; i < n; i++) {
    at.set([random(), random(), random()], i * 3);
    kind.set([random(), random() < embers * 0.25 ? 1 : 0], i * 2);
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(at, 3));
  g.setAttribute('kind', new BufferAttribute(kind, 2));
  const time = { value: 0 };
  const ash = new Points(g, new ShaderMaterial({
    transparent: true, depthWrite: false, uniforms: { time, shade: { value: embers > 0 ? new Color(0.2, 0.15, 0.13) : new Color(0.3, 0.29, 0.28) } },
    vertexShader: `
      attribute vec2 kind;
      uniform float time;
      varying float fade;
      varying float hot;
      void main() {
        vec3 box = vec3(24.0, 13.0, 24.0);
        float s = kind.x * 40.0;
        vec3 p = position * box + vec3(0.45 * time + 0.35 * sin(time * 0.9 + s), (kind.y > 0.5 ? 0.35 : -0.55) * time * (0.7 + 0.6 * kind.x), 0.2 * time + 0.35 * cos(time * 0.7 + s * 1.3));
        p = mod(p - cameraPosition, box) - box * vec3(0.5, 0.45, 0.5) + cameraPosition;
        float d = distance(p, cameraPosition);
        fade = smoothstep(12.0, 5.0, d) * smoothstep(0.8, 2.0, d);
        hot = kind.y * (0.6 + 0.4 * sin(time * 7.0 + s));
        gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
        gl_PointSize = clamp((10.0 + 12.0 * kind.x) / max(d, 0.5), 1.0, 9.0);
      }`,
    fragmentShader: `
      uniform vec3 shade;
      varying float fade;
      varying float hot;
      void main() {
        float r = length(gl_PointCoord - 0.5) * 2.0;
        gl_FragColor = vec4(mix(shade, vec3(2.4, 0.75, 0.16), hot), fade * smoothstep(1.0, 0.2, r) * (0.5 + 0.45 * hot));
      }`,
  }));
  ash.frustumCulled = false;
  ash.renderOrder = 900;
  ash.onBeforeRender = () => { time.value = (performance.now() / 1000) % 1000; };
  return ash;
}

/** Streaks that fall around the camera wherever it goes. */
export function rainfall(strength: number): LineSegments {
  const n = Math.round(2600 * strength);
  const seed = new Float32Array(n * 6);
  const end = new Float32Array(n * 2);
  const random = mulberry32(7);
  for (let i = 0; i < n; i++) {
    const at = [random(), random(), random()];
    seed.set([...at, ...at], i * 6);
    end[i * 2 + 1] = 1;
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(seed, 3));
  g.setAttribute('end', new BufferAttribute(end, 1));
  const time = { value: 0 };
  const rain = new LineSegments(g, new ShaderMaterial({
    transparent: true, depthWrite: false, uniforms: { time },
    vertexShader: `
      attribute float end;
      uniform float time;
      varying float fade;
      void main() {
        vec3 box = vec3(26.0, 15.0, 26.0);
        vec3 p = position * box + vec3(0.7 * time, -15.0 * time * (0.85 + 0.3 * position.x), 0.3 * time);
        p = mod(p - cameraPosition, box) - box * vec3(0.5, 0.45, 0.5) + cameraPosition;
        fade = smoothstep(13.0, 5.0, distance(p.xz, cameraPosition.xz)) * smoothstep(0.7, 2.2, distance(p, cameraPosition));
        p += vec3(-0.02, 0.42, -0.01) * end;
        gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
      }`,
    fragmentShader: `
      varying float fade;
      void main() { gl_FragColor = vec4(0.62, 0.68, 0.8, 0.2 * fade); }`,
  }));
  rain.frustumCulled = false;
  rain.renderOrder = 900;
  rain.onBeforeRender = () => { time.value = (performance.now() / 1000) % 1000; };
  return rain;
}
