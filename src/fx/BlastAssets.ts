import {
  BufferAttribute, BufferGeometry, ClampToEdgeWrapping, Color, DoubleSide, FrontSide, type Group, type Material, Matrix4, Mesh, MeshStandardMaterial, Object3D, Quaternion, RepeatWrapping, SRGBColorSpace, type Texture,
  TextureLoader, ShaderChunk, Vector3, Vector4,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import armorUrl from '../assets/armor.glb?url';
import armorBaseUrl from '../assets/armor_base.webp?url';
import armorNormalUrl from '../assets/armor_normal.webp?url';
import armorOrmUrl from '../assets/armor_orm.webp?url';
import burntUrl from '../assets/burnt.webp?url';
import burntNormalUrl from '../assets/burnt_normal.webp?url';
import cableUrl from '../assets/cable.webp?url';
import craterUrl from '../assets/crater.webp?url';
import craterEmberUrl from '../assets/crater_ember.webp?url';
import craterNormalUrl from '../assets/crater_normal.webp?url';
import fireGrenadeUrl from '../assets/blast_grenade.webp?url';
import lightGrenadeUrl from '../assets/blast_grenade_light.webp?url';
import fireTrainUrl from '../assets/blast_train.webp?url';
import lightTrainUrl from '../assets/blast_train_light.webp?url';
import fireVehicleUrl from '../assets/blast_vehicle.webp?url';
import lightVehicleUrl from '../assets/blast_vehicle_light.webp?url';
import fighterEnforcerBaseUrl from '../assets/fighter_enforcer_base.webp?url';
import fighterEnforcerNormalUrl from '../assets/fighter_enforcer_normal.webp?url';
import fighterEnforcerOrmUrl from '../assets/fighter_enforcer_orm.webp?url';
import fighterMarksmanBaseUrl from '../assets/fighter_marksman_base.webp?url';
import fighterMarksmanNormalUrl from '../assets/fighter_marksman_normal.webp?url';
import fighterMarksmanOrmUrl from '../assets/fighter_marksman_orm.webp?url';
import fighterRaiderBaseUrl from '../assets/fighter_raider_base.webp?url';
import fighterRaiderNormalUrl from '../assets/fighter_raider_normal.webp?url';
import fighterRaiderOrmUrl from '../assets/fighter_raider_orm.webp?url';
import fightersUrl from '../assets/fighters.glb?url';
import fightersNearUrl from '../assets/fighters_near.glb?url';
import grenadesUrl from '../assets/grenades.glb?url';
import grenadesBaseUrl from '../assets/grenades_base.webp?url';
import grenadesNormalUrl from '../assets/grenades_normal.webp?url';
import grenadesOrmUrl from '../assets/grenades_orm.webp?url';
import rigUrl from '../assets/rig.glb?url';
import rigBaseUrl from '../assets/rig_base.webp?url';
import rigNormalUrl from '../assets/rig_normal.webp?url';
import rigOrmUrl from '../assets/rig_orm.webp?url';
import ropeUrl from '../assets/rope.webp?url';
import ropeNormalUrl from '../assets/rope_normal.webp?url';
import ropesUrl from '../assets/ropes.glb?url';
import scorchUrl from '../assets/scorch.webp?url';
import scorchNormalUrl from '../assets/scorch_normal.webp?url';
import trainUrl from '../assets/train.glb?url';
import shellUrl from '../assets/train_shell.webp?url';
import shellNormalUrl from '../assets/train_shell_normal.webp?url';
import shellOrmUrl from '../assets/train_shell_orm.webp?url';
import wrecksUrl from '../assets/wrecks.glb?url';
import { normalizeGeometry } from '../world/Batcher';
import { smoothstep } from '../core/math';
import { clothe } from '../world/Surface';
import type { Outfit } from './PlaceAssets';

export type GrenadeKind = 'sabog' | 'usok' | 'kidlat';
export const GRENADE_KINDS: readonly GrenadeKind[] = ['sabog', 'usok', 'kidlat'];
export type FighterKind = 'enforcer' | 'marksman' | 'raider';

export interface WreckPiece { geometry: BufferGeometry; position: Mesh['position'] }
export type BookName = 'grenade' | 'vehicle' | 'train';
/** One frame sheet: colour, and its light sheet (view-space normal in red and green, heat in blue). */
export interface BookMaps { color: Texture; light: Texture }
export type TrainCar = 'front' | 'mid' | 'rear';
/** Part of a train car, named after the world material it is drawn with. */
export interface CarPart { slot: 'shell' | 'paint' | 'chrome' | 'steel' | 'glass' | 'glow'; geometry: BufferGeometry }
export interface Wreck { hull: BufferGeometry; pieces: WreckPiece[] }

interface BlastAssets {
  rig: Group;
  grenades: Group;
  /** Armor plate and the front of the vest. */
  armor: Group;
  fighters: Group;
  /** Baked colour, normal and occlusion-roughness-metal maps. */
  skins: Record<'rig' | 'grenades' | 'armor', { map: Texture; normalMap: Texture; orm: Texture }>;
  fighterSkins: Record<FighterKind, { map: Texture; normalMap: Texture; orm: Texture }>;
  ropes: Record<'rope_coil' | 'wire_coil' | 'rope_knot', BufferGeometry>;
  rope: { map: Texture; normalMap: Texture };
  /** Lit picture of the wire rope, running up the image. */
  cable: Texture;
  train: Record<TrainCar, CarPart[]>;
  shell: { map: Texture; normalMap: Texture; orm: Texture };
  wrecks: { jeepney: Wreck; train: Wreck };
  burnt: Texture;
  burntNormal: Texture;
  crater: { map: Texture; normalMap: Texture; ember: Texture };
  scorch: { map: Texture; normalMap: Texture };
  fire: Record<BookName, BookMaps>;
}

let assets: BlastAssets | null = null;

/** Unpacks compressed attributes to plain floats, so the parts can be merged with built geometry. */
function floats(src: BufferGeometry): BufferGeometry {
  const g = new BufferGeometry();
  for (const [name, a] of Object.entries(src.attributes)) {
    const size = name === 'color' ? 3 : a.itemSize;
    const out = new Float32Array(a.count * size);
    for (let i = 0; i < a.count; i++) for (let k = 0; k < size; k++) out[i * size + k] = a.getComponent(i, k);
    g.setAttribute(name, new BufferAttribute(out, size));
  }
  if (src.index) g.setIndex(src.index.clone());
  return g;
}

/** Loads the hook, grenades, wrecks and blast pictures once. Must finish before the game is built. */
export async function loadBlastAssets(): Promise<void> {
  if (assets) return;
  const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const textures = new TextureLoader();
  const load = async (url: string, use: 'picture' | 'data', layout: 'single' | 'tile' | 'mesh' = 'single'): Promise<Texture> => {
    const t = await textures.loadAsync(url);
    if (use === 'picture') t.colorSpace = SRGBColorSpace;
    if (layout === 'tile') t.wrapS = t.wrapT = RepeatWrapping;
    if (layout === 'mesh') t.flipY = false;
    t.anisotropy = 8;
    return t;
  };
  const book = async (color: string, light: string): Promise<BookMaps> => {
    const maps = { color: await load(color, 'picture'), light: await load(light, 'data') };
    for (const t of [maps.color, maps.light]) {
      t.wrapS = t.wrapT = ClampToEdgeWrapping;
      // Mip levels would bleed one frame of the blast into the next.
      t.generateMipmaps = false;
      t.minFilter = t.magFilter;
      t.anisotropy = 1;
    }
    return maps;
  };
  const [models, pictures, armorSkin, books] = await Promise.all([
    Promise.all([rigUrl, grenadesUrl, ropesUrl, trainUrl, wrecksUrl, fightersUrl, armorUrl].map((u) => gltf.loadAsync(u))),
    Promise.all([
      load(rigBaseUrl, 'picture', 'mesh'), load(rigNormalUrl, 'data', 'mesh'), load(rigOrmUrl, 'data', 'mesh'),
      load(grenadesBaseUrl, 'picture', 'mesh'), load(grenadesNormalUrl, 'data', 'mesh'), load(grenadesOrmUrl, 'data', 'mesh'),
      load(fighterEnforcerBaseUrl, 'picture', 'mesh'), load(fighterEnforcerNormalUrl, 'data', 'mesh'), load(fighterEnforcerOrmUrl, 'data', 'mesh'),
      load(fighterMarksmanBaseUrl, 'picture', 'mesh'), load(fighterMarksmanNormalUrl, 'data', 'mesh'), load(fighterMarksmanOrmUrl, 'data', 'mesh'),
      load(fighterRaiderBaseUrl, 'picture', 'mesh'), load(fighterRaiderNormalUrl, 'data', 'mesh'), load(fighterRaiderOrmUrl, 'data', 'mesh'),
      load(ropeUrl, 'picture', 'tile'), load(ropeNormalUrl, 'data', 'tile'), load(cableUrl, 'picture', 'tile'),
      load(shellUrl, 'picture', 'tile'), load(shellNormalUrl, 'data', 'tile'), load(shellOrmUrl, 'data', 'tile'),
      load(craterUrl, 'picture'), load(craterNormalUrl, 'data'), load(craterEmberUrl, 'picture'),
      load(scorchUrl, 'picture', 'tile'), load(scorchNormalUrl, 'data', 'tile'), load(burntUrl, 'picture', 'tile'), load(burntNormalUrl, 'data', 'tile'),
    ] as const),
    Promise.all([load(armorBaseUrl, 'picture', 'mesh'), load(armorNormalUrl, 'data', 'mesh'), load(armorOrmUrl, 'data', 'mesh')] as const),
    Promise.all([book(fireGrenadeUrl, lightGrenadeUrl), book(fireVehicleUrl, lightVehicleUrl), book(fireTrainUrl, lightTrainUrl)]),
  ]);
  const [rig, grenades, ropes, train, wrecks, fighters, armor] = models.map((m) => m.scene) as [Group, Group, Group, Group, Group, Group, Group];
  const [
    rigBase, rigNormal, rigOrm, grenBase, grenNormal, grenOrm,
    enfBase, enfNormal, enfOrm, mrkBase, mrkNormal, mrkOrm, rdrBase, rdrNormal, rdrOrm,
    rope, ropeNormal, cable, shell, shellNormal, shellOrm, crater, craterNormal, craterEmber, scorch, scorchNormal, burnt, burntNormal,
  ] = pictures;
  const mesh = (root: Object3D, name: string): Mesh => {
    const m = root.getObjectByName(name);
    if (!(m instanceof Mesh)) throw new Error(`The model file has no mesh "${name}"`);
    return m;
  };
  const car = (name: string): CarPart[] => {
    const parts: CarPart[] = [];
    train.getObjectByName(name)?.traverse((o) => {
      if (!(o instanceof Mesh)) return;
      const slot = (o.material as Material).name.replace('g_', '') as CarPart['slot'];
      parts.push({ slot, geometry: floats(o.geometry as BufferGeometry) });
    });
    if (!parts.length) throw new Error(`The train file has no car "${name}"`);
    return parts;
  };
  const wreck = (name: string): Wreck => {
    const hull = wrecks.getObjectByName(`${name}_hull`) as Mesh;
    const pieces: WreckPiece[] = [];
    for (let i = 0; ; i++) {
      const m = wrecks.getObjectByName(`${name}_chunk${i}`) as Mesh | undefined;
      if (!m) break;
      pieces.push({ geometry: normalizeGeometry(m.geometry, null), position: m.position.clone() });
    }
    return { hull: normalizeGeometry(hull.geometry, null), pieces };
  };
  assets = {
    rig, grenades, fighters, armor,
    skins: { armor: { map: armorSkin[0], normalMap: armorSkin[1], orm: armorSkin[2] }, rig: { map: rigBase, normalMap: rigNormal, orm: rigOrm }, grenades: { map: grenBase, normalMap: grenNormal, orm: grenOrm } },
    fighterSkins: {
      enforcer: { map: enfBase, normalMap: enfNormal, orm: enfOrm },
      marksman: { map: mrkBase, normalMap: mrkNormal, orm: mrkOrm },
      raider: { map: rdrBase, normalMap: rdrNormal, orm: rdrOrm },
    },
    ropes: { rope_coil: floats(mesh(ropes, 'rope_coil').geometry), wire_coil: floats(mesh(ropes, 'wire_coil').geometry), rope_knot: floats(mesh(ropes, 'rope_knot').geometry) },
    rope: { map: rope, normalMap: ropeNormal }, cable,
    train: { front: car('car_front'), mid: car('car_mid'), rear: car('car_rear') },
    shell: { map: shell, normalMap: shellNormal, orm: shellOrm },
    wrecks: { jeepney: wreck('jeepney'), train: wreck('train') }, burnt, burntNormal,
    crater: { map: crater, normalMap: craterNormal, ember: craterEmber }, scorch: { map: scorch, normalMap: scorchNormal },
    fire: { grenade: books[0], vehicle: books[1], train: books[2] },
  };
}

export function blastAssets(): BlastAssets {
  if (!assets) throw new Error('loadBlastAssets() has to finish before the game is built');
  return assets;
}

/** Charred steel. Every wreck gets its own, so each can cool down separately. */
export function burntMaterial(): MeshStandardMaterial {
  const { burnt, burntNormal } = blastAssets();
  return new MeshStandardMaterial({
    map: burnt, normalMap: burntNormal, color: '#77726f', roughness: 0.82, metalness: 0.35, emissiveMap: burnt, emissive: '#ff7a2a', emissiveIntensity: 0,
  });
}

type Skin = 'rig' | 'grenades' | 'armor';
type Layer = 'world' | 'view';
const skins = new Map<string, MeshStandardMaterial>();
/** The baked finish of the hook and launcher, or of the grenades. One per `layer`, because the world and first-person scenes are lit differently. */
export function gearMaterial(skin: Skin, layer: Layer): MeshStandardMaterial {
  const key = `${skin} ${layer}`;
  let m = skins.get(key);
  if (!m) {
    const { map, normalMap, orm } = blastAssets().skins[skin];
    m = new MeshStandardMaterial({ map, normalMap, aoMap: orm, roughnessMap: orm, metalnessMap: orm, roughness: 1, metalness: 1, envMapIntensity: layer === 'world' ? 2 : 1.4 });
    // glTF texture space runs the other way up, which flips the green of the normal map.
    m.normalScale.set(1, -1);
    skins.set(key, m);
  }
  return m;
}

/** Copies a named part of a gear file. */
function part(skin: Skin, name: string, layer: Layer): Object3D {
  const src = blastAssets()[skin].getObjectByName(name);
  if (!src) throw new Error(`The ${skin} file has no part "${name}"`);
  const o = src.clone();
  o.traverse((c) => {
    if (!(c instanceof Mesh)) return;
    c.material = gearMaterial(skin, layer);
    c.castShadow = layer === 'world';
  });
  return o;
}

/** Launcher muzzle, metres ahead of the model's origin; its belt plate is on -X. */
export const LAUNCHER_MUZZLE = 0.218;

/** One hip launcher, barrel along -Z. The left one is mirrored so its belt plate stays on the inside. */
export function buildLauncher(side: 'left' | 'right', layer: Layer): Object3D {
  const root = new Object3D();
  const body = part('rig', 'launcher', layer);
  root.add(body);
  if (side === 'left') root.scale.x = -1;
  return root;
}

let pair: BufferGeometry | null = null;
/** Both launchers as worn on a belt `width` metres wide, in one piece. */
export function launcherPair(width: number): BufferGeometry {
  if (pair) return pair;
  const src = blastAssets().rig.getObjectByName('launcher') as Mesh;
  src.updateMatrix();
  const sides = [-1, 1].map((s) => {
    const g = floats(src.geometry).applyMatrix4(src.matrix);
    g.applyMatrix4(new Matrix4().makeTranslation((s * width) / 2, 0, 0).multiply(new Matrix4().makeScale(s, 1, 1)));
    // Mirroring turns the triangles inside out.
    if (s < 0 && g.index) for (let i = 0; i < g.index.count; i += 3) {
      const a = g.index.getX(i);
      g.index.setX(i, g.index.getX(i + 1));
      g.index.setX(i + 1, a);
    }
    return g;
  });
  pair = mergeGeometries(sides, false);
  return pair;
}

export interface HookModel { root: Object3D; /** 0 = claws swept back for flight, 1 = locked open. */ open(amount: number): void }

/** The grappling hook. Its tip points along -Z, 0.158 m ahead of the origin. */
export function buildHook(): HookModel {
  const root = part('rig', 'hook', 'world');
  const claws = [0, 1, 2, 3].map((i) => {
    const node = part('rig', `claw${i}`, 'world');
    const swept = new Quaternion().fromArray(node.userData.swept as number[]);
    root.add(node);
    return { node, swept, locked: node.quaternion.clone() };
  });
  return {
    root,
    open: (k) => { for (const c of claws) c.node.quaternion.slerpQuaternions(c.swept, c.locked, k); },
  };
}

export interface GrenadeModel { root: Object3D; pin: Object3D; lever: Object3D }

export function buildGrenade(kind: GrenadeKind, layer: Layer): GrenadeModel {
  const root = part('grenades', kind, layer);
  const pin = part('grenades', `${kind}_pin`, layer);
  const lever = part('grenades', `${kind}_lever`, layer);
  // They are modelled around the grenade's middle, so any placement left over from the file is dropped.
  pin.position.set(0, 0, 0);
  lever.position.set(0, 0, 0);
  root.add(pin, lever);
  return { root, pin, lever };
}

/** Material of the armor plate, for the shadow cascades. */
export const plateMaterial = (layer: Layer): MeshStandardMaterial => gearMaterial('armor', layer);

/** An armor plate, 25 by 30 cm, around its middle. The body side, with the label, faces -Z in the world and the player in the hand. */
export function buildPlate(layer: Layer): Object3D {
  const root = new Object3D();
  const turned = new Object3D();
  if (layer === 'view') turned.rotation.y = Math.PI;
  turned.add(part('armor', 'plate', layer));
  root.add(turned);
  return root;
}

/** Front of the plate carrier and the chest behind it, as the wearer sees it looking down. Origin at the middle of the chest. */
export function buildVest(): Object3D {
  const root = new Object3D();
  const vest = part('armor', 'vest', 'view');
  root.rotation.y = Math.PI;
  root.add(vest);
  return root;
}

/** How many blood-stained bodies, or parts of one, can be about at once. */
export const SOAKED = 16;
/** Who has blood on him: middle and amount, and which way it came from. Read by every fighter's material, so they can go on sharing it. */
export const soaked = {
  uWet: { value: Array.from({ length: SOAKED }, () => new Vector4()) },
  uWetFrom: { value: Array.from({ length: SOAKED }, () => new Vector3()) },
};

const fighterMats = new Map<string, { material: MeshStandardMaterial; kind: FighterKind; worn: { uOutfit: { value: number }; uPaint: { value: Texture } } }>();
/** The paint of a fighter who belongs to no team, in the clothes of a place. */
const OWN_PAINT: Record<FighterKind, string> = { enforcer: '#c4491d', marksman: '#b9302a', raider: '#6d35c0' };
let worn: Outfit | null = null;

/** Dresses every fighter for a place. Null: back to the armor they wear in Manila. */
export function wear(outfit: Outfit | null): void {
  const old = worn;
  worn = outfit;
  for (const m of fighterMats.values()) dress(m);
  for (const maps of Object.values(old ?? {})) for (const t of Object.values(maps) as Texture[]) t.dispose();
}

function dress({ material: m, kind, worn: w }: { material: MeshStandardMaterial; kind: FighterKind; worn: { uOutfit: { value: number }; uPaint: { value: Texture } } }): void {
  const maps = worn?.[kind] ?? blastAssets().fighterSkins[kind];
  m.map = maps.map;
  m.normalMap = maps.normalMap;
  m.aoMap = m.roughnessMap = m.metalnessMap = maps.orm;
  w.uOutfit.value = worn ? 1 : 0;
  w.uPaint.value = worn?.[kind].team ?? maps.map;
}

/** Baked Cycles PBR finish for one of the three fighter types. `team` dyes the outfit; nothing on it shines. */
export function fighterMaterial(kind: FighterKind, team?: string): MeshStandardMaterial {
  const key = `${kind}${team ?? ''}`;
  let hit = fighterMats.get(key);
  if (!hit) {
    const { map, normalMap, orm } = blastAssets().fighterSkins[kind];
    const m = new MeshStandardMaterial({
      map, normalMap, aoMap: orm, roughnessMap: orm, metalnessMap: orm, roughness: 1, metalness: 1, envMapIntensity: 1.8,
      side: kind === 'marksman' ? DoubleSide : FrontSide,
    });
    m.normalScale.set(1, -1);
    clothe(m, 'body');
    const color = new Color(team ?? OWN_PAINT[kind]);
    const uniforms = { uOutfit: { value: 0 }, uPaint: { value: map } };
    m.userData.shaderPatch = (shader: { uniforms: Record<string, { value: unknown }>; vertexShader: string; fragmentShader: string }): void => {
      Object.assign(shader.uniforms, uniforms, soaked, { uTeam: { value: color } });
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', `#include <common>\nuniform vec4 uWet[${SOAKED}]; uniform vec3 uWetFrom[${SOAKED}]; varying vec4 vWet;`)
        .replace('#include <begin_vertex>', `#include <begin_vertex>
          vWet = vec4(position, 0.0);
          {
            vec3 spot = (modelMatrix * vec4(position, 1.0)).xyz, face = normalize(mat3(modelMatrix) * normal);
            for (int i = 0; i < ${SOAKED}; i++) if (uWet[i].w > 0.0) {
              vec3 d = spot - uWet[i].xyz;
              if (dot(d.xz, d.xz) < 0.8 && abs(d.y) < 1.3) vWet.w = max(vWet.w, uWet[i].w * (0.35 + 0.65 * smoothstep(-0.5, 0.6, dot(face, uWetFrom[i]))));
            }
          }`);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>
          varying vec4 vWet;
          float goreHash(vec3 p) { p = fract(p * 0.3183 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
          float goreNoise(vec3 p) {
            vec3 i = floor(p), f = fract(p); f *= f * (3.0 - 2.0 * f);
            return mix(mix(mix(goreHash(i), goreHash(i + vec3(1, 0, 0)), f.x), mix(goreHash(i + vec3(0, 1, 0)), goreHash(i + vec3(1, 1, 0)), f.x), f.y),
              mix(mix(goreHash(i + vec3(0, 0, 1)), goreHash(i + vec3(1, 0, 1)), f.x), mix(goreHash(i + vec3(0, 1, 1)), goreHash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
          }`)
        .replace('#include <common>', '#include <common>\nuniform vec3 uTeam;\nuniform float uOutfit;\nuniform sampler2D uPaint;')
        .replace('#include <color_fragment>', `#include <color_fragment>
          vec3 painted = diffuseColor.rgb + texture2D(uPaint, vMapUv).g * uTeam;
          ${team ? `float teamLight = dot(diffuseColor.rgb, vec3(0.3, 0.59, 0.11));
          diffuseColor.rgb = mix(diffuseColor.rgb, mix(vec3(dot(uTeam, vec3(0.3, 0.59, 0.11))), uTeam, 0.75) * (0.08 + 1.5 * teamLight), 0.5 * smoothstep(0.03, 0.2, teamLight));` : ''}
          diffuseColor.rgb = mix(diffuseColor.rgb, painted, uOutfit);
          float gore = 0.0;
          if (vWet.w > 0.01) {
            // Splashes, runs that are longer than wide, and small drops between them.
            float n = 0.5 * goreNoise(vWet.xyz * 13.0) + 0.3 * goreNoise(vWet.xyz * vec3(46.0, 17.0, 46.0) + 7.0) + 0.2 * goreNoise(vWet.xyz * 95.0 + 3.0);
            float edge = mix(0.78, 0.4, vWet.w);
            gore = smoothstep(edge, edge + 0.035, n);
            diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.21, 0.006, 0.006) * (0.55 + 0.7 * n), gore * 0.94);
          }`)
        // One picture holds both, so it is read once. That leaves room for the paint among the 16 a shader may use.
        .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = metalness * texelRoughness.b * (1.0 - gore); roughnessFactor = mix(roughnessFactor, 0.28, gore);')
        .replace('#include <aomap_fragment>', ShaderChunk.aomap_fragment.replace('texture2D( aoMap, vAoMapUv ).r', 'texelRoughness.r'));
    };
    hit = { material: m, kind, worn: uniforms };
    dress(hit);
    fighterMats.set(key, hit);
  }
  return hit.material;
}

/** How dusty each point is: boots most, up to the knee. */
function soiled(g: BufferGeometry, joint: string): BufferGeometry {
  const at = g.getAttribute('position');
  const soil = new Float32Array(at.count);
  if (joint.startsWith('shin')) for (let i = 0; i < soil.length; i++) soil[i] = 0.62 * smoothstep(0.12, 0.5, -at.getY(i));
  return g.setAttribute('soil', new BufferAttribute(soil, 1));
}

const fighterGeos = new Map<string, { body: BufferGeometry; glow: BufferGeometry | null }>();
let nearFighters: Group | null = null;
let fetching: Promise<void> | null = null;
/** Fetches the rounder bodies for close views. Not part of the start: until they are here, the plain ones stand in. */
export function loadNearFighters(): Promise<void> {
  return (fetching ??= new GLTFLoader().loadAsync(fightersNearUrl).then((g) => { nearFighters = g.scene; }));
}

/** The rounder body of one part, made to be worn with the same pictures. Null while it is still on its way. */
export function fighterNearGeometry(kind: FighterKind, joint: string): BufferGeometry | null {
  const mesh = nearFighters?.getObjectByName(`${kind}_${joint}`);
  return mesh instanceof Mesh ? soiled(floats(mesh.geometry as BufferGeometry), joint) : null;
}

/** Jointed body and optional emissive visor/light geometry from `fighters.glb`. */
export function fighterJointGeometry(kind: FighterKind, joint: string): { body: BufferGeometry; glow: BufferGeometry | null } {
  const key = `${kind}_${joint}`;
  let hit = fighterGeos.get(key);
  if (!hit) {
    const root = blastAssets().fighters;
    const bodyMesh = root.getObjectByName(key);
    if (!(bodyMesh instanceof Mesh)) throw new Error(`fighters.glb has no mesh "${key}"`);
    const glowObj = root.getObjectByName(`${key}_glow`);
    hit = {
      body: soiled(floats(bodyMesh.geometry as BufferGeometry), joint),
      glow: glowObj instanceof Mesh ? floats(glowObj.geometry as BufferGeometry) : null,
    };
    fighterGeos.set(key, hit);
  }
  return hit;
}
