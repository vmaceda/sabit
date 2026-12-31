import { splashed } from '../fx/Splash';
import { type Bone, BufferAttribute, type BufferGeometry, Group, Matrix4, type MeshStandardMaterial, Quaternion, type SkinnedMesh, Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js';
import handsUrl from '../assets/hands.glb?url';
import { clothe, fibrePatch, weatherDefine } from '../world/Surface';
import type { FingerAngles } from './HandGrips';

const FINGERS = ['index', 'middle', 'ring', 'pinky'] as const;
export const JOINTS = 21;

let source: { left: Group; right: Group } | null = null;

/** Loads the gloved hand once. Must finish before the first weapon is built. */
export async function loadHands(): Promise<void> {
  if (source) return;
  const left = (await new GLTFLoader().loadAsync(handsUrl)).scene;
  left.traverse((o) => {
    const m = o as SkinnedMesh;
    if (!m.isSkinnedMesh) return;
    m.frustumCulled = false;
    const mat = m.material as MeshStandardMaterial;
    for (const t of [mat.map, mat.normalMap, mat.roughnessMap]) if (t) t.anisotropy = 8;
    // The red channel of the packed map holds the baked occlusion.
    mat.aoMap = mat.roughnessMap;
    mat.metalness = 0;
    mat.metalnessMap = null;
    clothe(mat, 'uv', mat.name === 'sleeve' ? 9 : 14);
    weatherDefine(mat, true);
    mat.onBeforeCompile = (shader) => { fibrePatch(shader); splashed(shader); };
  });
  source = { left, right: mirror(left) };
}

/** The right hand is the left one reflected: positions, normals, winding, bones and bind pose. */
function mirror(left: Group): Group {
  const right = cloneSkinned(left) as Group;
  right.traverse((o) => {
    o.position.x *= -1;
    o.quaternion.set(o.quaternion.x, -o.quaternion.y, -o.quaternion.z, o.quaternion.w);
    const m = o as SkinnedMesh;
    if (!m.isSkinnedMesh) return;
    const g: BufferGeometry = m.geometry.clone();
    for (const name of ['position', 'normal']) {
      const a = g.getAttribute(name);
      for (let i = 0; i < a.count; i++) a.setX(i, -a.getX(i));
    }
    const index = Array.from((g.index as BufferAttribute).array);
    for (let i = 0; i < index.length; i += 3) [index[i + 1], index[i + 2]] = [index[i + 2] as number, index[i + 1] as number];
    g.setIndex(index);
    m.geometry = g;
    const flip = new Matrix4().makeScale(-1, 1, 1);
    m.skeleton.boneInverses = m.skeleton.boneInverses.map((b) => flip.clone().multiply(b).multiply(flip));
  });
  return right;
}

interface Joint { bone: Bone; rest: Quaternion }

/** One gloved hand and its sleeve, posed by a wrist, an elbow and a list of joint angles. */
export class HandRig {
  readonly root: Group;
  triangles = 0;
  /** How far the sleeve is drawn out, so that a long reach never shows where it ends. */
  reach = 1;
  private readonly wrist: Bone;
  private readonly forearm: Bone;
  private readonly joints = new Map<string, Joint>();
  private readonly sign: 1 | -1;
  private readonly q = new Quaternion();
  private readonly x = new Vector3();
  private readonly y = new Vector3();
  private readonly z = new Vector3();
  private readonly m = new Matrix4();

  constructor(side: 'left' | 'right') {
    if (!source) throw new Error('loadHands() has to finish before a weapon is built');
    this.root = cloneSkinned(source[side]) as Group;
    this.root.name = `${side}Hand`;
    this.sign = side === 'left' ? 1 : -1;
    this.root.traverse((o) => {
      if ((o as Bone).isBone) this.joints.set(o.name, { bone: o as Bone, rest: o.quaternion.clone() });
      const m = o as SkinnedMesh;
      if (m.isSkinnedMesh) this.triangles += (m.geometry.index?.count ?? 0) / 3;
    });
    this.wrist = this.joint('wrist').bone;
    this.forearm = this.joint('forearm').bone;
  }

  private joint(name: string): Joint {
    const j = this.joints.get(name);
    if (!j) throw new Error(`The hand model has no joint "${name}"`);
    return j;
  }

  /** `x` bends towards the palm when negative; `y` and `z` spread and twist, and flip with the side. */
  private bend(name: string, x: number, y = 0, z = 0): void {
    const j = this.joint(name);
    const [cx, sx, cy, sy, cz, sz] = [Math.cos(x / 2), Math.sin(x / 2), Math.cos(y / 2), Math.sin(y / 2) * this.sign, Math.cos(z / 2), Math.sin(z / 2) * this.sign];
    // Rx * Ry * Rz, the order the grips were solved in.
    this.q.set(sx * cy * cz + cx * sy * sz, cx * sy * cz - sx * cy * sz, cx * cy * sz + sx * sy * cz, cx * cy * cz - sx * sy * sz);
    j.bone.quaternion.copy(j.rest).multiply(this.q);
  }

  /** Wrist and elbow are in the space of the weapon's root. */
  pose(position: Vector3, rotation: Quaternion, elbow: Vector3, a: FingerAngles): void {
    this.wrist.position.copy(position);
    this.wrist.quaternion.copy(rotation);
    // The sleeve runs to the elbow and turns with the back of the hand.
    this.z.copy(elbow).sub(position).normalize();
    this.y.set(0, 1, 0).applyQuaternion(rotation);
    this.y.addScaledVector(this.z, -this.y.dot(this.z)).normalize();
    this.x.crossVectors(this.y, this.z);
    this.forearm.quaternion.setFromRotationMatrix(this.m.makeBasis(this.x, this.y, this.z)).premultiply(this.q.copy(rotation).invert());
    this.forearm.scale.z = this.reach;
    const v = (i: number): number => a[i] as number;
    this.bend('thumb0', v(0), v(1), v(2));
    this.bend('thumb1', -v(3));
    this.bend('thumb2', -v(4));
    FINGERS.forEach((f, i) => {
      const k = 5 + i * 4;
      this.bend(`${f}1`, -v(k), v(k + 1));
      this.bend(`${f}2`, -v(k + 2));
      this.bend(`${f}3`, -v(k + 3));
    });
  }
}
