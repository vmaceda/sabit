import {
  type BufferGeometry, ClampToEdgeWrapping, type Group, type Material, Mesh, MeshStandardMaterial, type Object3D, Quaternion, RepeatWrapping, SRGBColorSpace, type Texture, TextureLoader,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import burntUrl from '../assets/burnt.webp?url';
import burntNormalUrl from '../assets/burnt_normal.webp?url';
import craterUrl from '../assets/crater.webp?url';
import gearUrl from '../assets/gear.glb?url';
import fireGrenadeUrl from '../assets/blast_grenade.webp?url';
import fireVehicleUrl from '../assets/blast_vehicle.webp?url';
import wrecksUrl from '../assets/wrecks.glb?url';
import { normalizeGeometry } from '../world/Batcher';

export type GrenadeKind = 'sabog' | 'usok' | 'kidlat';
export const GRENADE_KINDS: readonly GrenadeKind[] = ['sabog', 'usok', 'kidlat'];

export interface WreckPiece { geometry: BufferGeometry; position: Mesh['position'] }
export interface Wreck { hull: BufferGeometry; pieces: WreckPiece[] }

interface BlastAssets {
  gear: Group;
  wrecks: { jeepney: Wreck; train: Wreck };
  burnt: Texture;
  burntNormal: Texture;
  crater: Texture;
  fire: { grenade: Texture; vehicle: Texture };
}

let assets: BlastAssets | null = null;

/** Loads the hook, grenades, wrecks and blast pictures once. Must finish before the game is built. */
export async function loadBlastAssets(): Promise<void> {
  if (assets) return;
  const gltf = new GLTFLoader();
  const tex = new TextureLoader();
  const [gear, wrecks, burnt, burntNormal, crater, grenade, vehicle] = await Promise.all([
    gltf.loadAsync(gearUrl), gltf.loadAsync(wrecksUrl), tex.loadAsync(burntUrl), tex.loadAsync(burntNormalUrl), tex.loadAsync(craterUrl),
    tex.loadAsync(fireGrenadeUrl), tex.loadAsync(fireVehicleUrl),
  ]);
  for (const t of [burnt, burntNormal]) t.wrapS = t.wrapT = RepeatWrapping;
  for (const t of [burnt, crater, grenade, vehicle]) t.colorSpace = SRGBColorSpace;
  for (const t of [burnt, burntNormal, crater]) t.anisotropy = 8;
  for (const t of [grenade, vehicle]) {
    t.wrapS = t.wrapT = ClampToEdgeWrapping;
    // Mip levels would bleed one frame of the blast into the next.
    t.generateMipmaps = false;
    t.minFilter = t.magFilter;
  }
  const wreck = (name: string): Wreck => {
    const hull = wrecks.scene.getObjectByName(`${name}_hull`) as Mesh;
    const pieces: WreckPiece[] = [];
    for (let i = 0; ; i++) {
      const m = wrecks.scene.getObjectByName(`${name}_chunk${i}`) as Mesh | undefined;
      if (!m) break;
      pieces.push({ geometry: normalizeGeometry(m.geometry, null), position: m.position.clone() });
    }
    return { hull: normalizeGeometry(hull.geometry, null), pieces };
  };
  assets = { gear: gear.scene, wrecks: { jeepney: wreck('jeepney'), train: wreck('train') }, burnt, burntNormal, crater, fire: { grenade, vehicle } };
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

/** Copies a named part of the gear file. Materials are shared per `layer`, because the world and first-person scenes are lit differently. */
const layers = new Map<string, Map<Material, Material>>();
function part(name: string, layer: 'world' | 'view'): Object3D {
  const src = blastAssets().gear.getObjectByName(name);
  if (!src) throw new Error(`The gear file has no part "${name}"`);
  const copies = layers.get(layer) ?? new Map<Material, Material>();
  layers.set(layer, copies);
  const o = src.clone();
  o.traverse((c) => {
    if (!(c instanceof Mesh)) return;
    const m = c.material as Material;
    const copy = copies.get(m) ?? m.clone();
    copies.set(m, copy);
    c.material = copy;
    c.castShadow = layer === 'world';
  });
  return o;
}

export interface HookModel { root: Object3D; /** 0 = claws swept back for flight, 1 = locked open. */ open(amount: number): void }

/** The grappling hook. Its tip points along -Z, 0.158 m ahead of the origin. */
export function buildHook(): HookModel {
  const root = part('hook', 'world');
  const claws = [0, 1, 2, 3].map((i) => {
    const node = part(`claw${i}`, 'world');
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

export function buildGrenade(kind: GrenadeKind, layer: 'world' | 'view'): GrenadeModel {
  const root = part(kind, layer);
  const pin = part(`${kind}_pin`, layer);
  const lever = part(`${kind}_lever`, layer);
  root.add(pin, lever);
  return { root, pin, lever };
}
