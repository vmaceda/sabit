import {
  BufferAttribute, BufferGeometry, Color, DoubleSide, Group, type InterleavedBufferAttribute, LineSegments, type Material, Matrix4, Mesh, MeshBasicMaterial, MeshPhysicalMaterial, MeshStandardMaterial, RepeatWrapping,
  SRGBColorSpace, ShaderMaterial, type Texture, TextureLoader, Vector3,
} from 'three';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mulberry32 } from '../../core/math';
import { retry } from '../../core/retry';
import type { WreckPiece } from '../../fx/BlastAssets';
import type { Look } from '../Look';
import type { MaterialLibrary } from '../MaterialLibrary';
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

export async function loadStageModels(id: string): Promise<StageModels> {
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
  return {
    material: (mesh.material as Material).name, position: position.array as Float32Array, normal: flat('normal', 3) as Float32Array,
    uv: flat('uv', 2, UV_SPAN), color: flat('color', 3), index: (g.index as BufferAttribute).array,
  };
}

/** Coarsest level that is still at least as good as asked, or the best there is. */
function level(levels: (Part[] | undefined)[], want: number): Part[] {
  for (let i = want; i >= 0; i--) if (levels[i]) return levels[i] as Part[];
  return levels.find((l) => l) ?? [];
}

/** Joins parts of one material into one geometry. */
class Merge {
  private readonly parts: { part: Part; matrix: Matrix4 }[] = [];
  private vertices = 0;
  private indices = 0;

  add(part: Part, matrix: Matrix4): void {
    this.parts.push({ part, matrix });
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
    for (const { part, matrix } of this.parts) {
      const m = matrix.elements;
      const count = part.position.length / 3;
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
        if (part.uv) { uv[o * 2] = part.uv[i * 2] as number; uv[o * 2 + 1] = part.uv[i * 2 + 1] as number; }
        if (part.color) for (let k = 0; k < 3; k++) color[o * 4 + k] = Math.round((part.color[i * 3 + k] as number) * 255);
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
const NO_SHADOW = /^(cobble_dry|rain_asphalt|market_floor_wet|water|canal_mud|glow|glow_red|leaf_cards)$/;
const UP = new Vector3(0, 1, 0);
const matrixOf = (m: { x: number; y: number; z: number; yaw: number }): Matrix4 => new Matrix4().makeRotationAxis(UP, m.yaw).setPosition(m.x, m.y, m.z);

/** Puts the models of a location in place: one mesh per material and cell, in three levels of detail. */
export class ModelPainter {
  readonly materials: Record<string, Material>;
  private readonly time = { value: 0 };

  constructor(private readonly pack: StageModels, look: Look, private readonly mats: MaterialLibrary) {
    const names = new Set<string>();
    for (const levels of pack.models.values()) for (const l of levels) for (const p of l ?? []) names.add(p.material);
    this.materials = Object.fromEntries([...names].map((n) => [n, this.material(n, look)]));
  }

  private material(name: string, look: Look): Material {
    const picture = (kind: string): Texture | null => this.pack.pictures.get(`${name}_${kind}`) ?? null;
    const lamps = look.lamps ?? 0;
    if (name === 'glow' || name === 'glow_red') {
      const c = name === 'glow' ? new Color(1, 0.62, 0.3) : new Color(1, 0.1, 0.05);
      return new MeshBasicMaterial({ color: c.multiplyScalar(0.7 + 2.1 * lamps), vertexColors: true });
    }
    const map = picture('base');
    if (name === 'car_paint') return new MeshPhysicalMaterial({ roughness: 0.38, metalness: 0, clearcoat: 1, clearcoatRoughness: 0.07, vertexColors: true });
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
        m.userData.shaderPatch = this.ripples();
      }
      return m;
    }
    const orm = picture('orm');
    const m = new MeshStandardMaterial({ map, normalMap: picture('normal'), roughnessMap: orm, metalnessMap: orm, roughness: orm ? 1 : 0.6, metalness: orm ? 1 : 0, vertexColors: true });
    // Turned over like the pictures themselves: glTF space runs the other way.
    m.normalScale.set(1, -1);
    if (name === 'leaf_cards') { m.alphaTest = 0.45; m.side = DoubleSide; }
    if (name === 'tarp_blue') m.side = DoubleSide;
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
    return m;
  }

  /** Two trains of small waves across the canal. */
  private ripples(): NonNullable<Material['onBeforeCompile']> {
    return (shader) => {
      shader.uniforms.waveTime = this.time;
      shader.fragmentShader = shader.fragmentShader.replace('void main() {', 'uniform float waveTime;\nvoid main() {').replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
        {
          vec3 at = cameraPosition - vViewPosition * mat3(viewMatrix);
          vec2 s = vec2(0.0);
          float a = 0.05;
          vec2 k = vec2(3.1, 1.3);
          for (int i = 0; i < 4; i++) { s += k * cos(dot(at.xz, k) + waveTime * (1.0 + float(i) * 0.45)) * a / length(k); k = mat2(0.35, 1.5, -1.45, 0.4) * k; a *= 0.72; }
          normal = normalize(mat3(viewMatrix) * normalize(vec3(-s.x, 1.0, -s.y)));
        }`).replace('#include <opaque_fragment>', `#include <opaque_fragment>
        // The mirrored flash of an explosion right above would be too bright to store.
        gl_FragColor.rgb = min(gl_FragColor.rgb, vec3(24.0));`);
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
    const details = [0, 1, 2].map((d) => this.chunk(models, d, d === 0));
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

  private chunk(models: PlacedModel[], detail: number, shadows: boolean): Group {
    const merges = new Map<string, Merge>();
    for (const m of models) {
      const matrix = matrixOf(m);
      for (const p of level(this.levels(m.name), detail)) (merges.get(p.material) ?? merges.set(p.material, new Merge()).get(p.material) as Merge).add(p, matrix);
    }
    const g = new Group();
    const min = new Vector3(Infinity, Infinity, Infinity);
    const max = new Vector3(-Infinity, -Infinity, -Infinity);
    for (const [name, merge] of merges) {
      const mesh = new Mesh(merge.build(), this.materials[name]);
      mesh.geometry.computeBoundingBox();
      min.min((mesh.geometry.boundingBox as { min: Vector3 }).min);
      max.max((mesh.geometry.boundingBox as { max: Vector3 }).max);
      mesh.receiveShadow = !/^glow/.test(name);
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
      const d = Math.hypot(Math.max(min.x - eye.x, 0, eye.x - max.x), Math.max(min.z - eye.z, 0, eye.z - max.z)) * (zoomed ? 0.25 : 1);
      const want = d < 16 ? 0 : d < 50 ? 1 : 2;
      details.forEach((g, i) => { g.visible = i === want; });
      (cell.userData.shades as Mesh[]).forEach((m, i) => { m.visible = i === (d < 40 ? 0 : 1); });
    }
  }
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
