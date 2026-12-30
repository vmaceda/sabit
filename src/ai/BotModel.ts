import RAPIER from '@dimforge/rapier3d-compat';
import {
  type BufferGeometry, CapsuleGeometry, Color, CylinderGeometry, Euler, Group, Matrix4, Mesh, MeshStandardMaterial, Quaternion, SphereGeometry, Vector3,
} from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { Layer, type Physics, groups } from '../core/Physics';
import { clamp, damp, rand } from '../core/math';
import { gearMaterial, launcherPair } from '../fx/BlastAssets';
import { normalizeGeometry } from '../world/Batcher';
import { WeaponModelFactory } from '../weapons/WeaponModelFactory';
import type { BotKind } from './BotManager';

interface Palette {
  armor: string;
  accent: string;
  cloth: string;
  dark: string;
  visor: string;
}

const PALETTE: Record<BotKind, Palette> = {
  enforcer: { armor: '#c4491d', accent: '#f0a91e', cloth: '#3a3f3a', dark: '#1b1d1f', visor: '#ffb52e' },
  marksman: { armor: '#2f4a46', accent: '#b9302a', cloth: '#5c5340', dark: '#171a1a', visor: '#ff2d20' },
  raider: { armor: '#dfe3e6', accent: '#7a3fd0', cloth: '#2b2f45', dark: '#15171d', visor: '#35e8ff' },
};

export type JointName = 'torso' | 'head' | 'armL' | 'foreL' | 'armR' | 'foreR' | 'legL' | 'shinL' | 'legR' | 'shinR';

interface JointDef {
  parent: JointName | null;
  /** Pivot in the parent's space (torso: relative to the feet). */
  at: Vector3;
  half: Vector3;
  center: Vector3;
}

const v = (x: number, y: number, z: number): Vector3 => new Vector3(x, y, z);
export const JOINTS: Record<JointName, JointDef> = {
  torso: { parent: null, at: v(0, 0.95, 0), half: v(0.2, 0.28, 0.13), center: v(0, 0.28, 0) },
  head: { parent: 'torso', at: v(0, 0.56, 0), half: v(0.12, 0.13, 0.13), center: v(0, 0.14, 0) },
  armL: { parent: 'torso', at: v(-0.25, 0.48, 0), half: v(0.055, 0.14, 0.055), center: v(0, -0.14, 0) },
  foreL: { parent: 'armL', at: v(0, -0.29, 0), half: v(0.045, 0.14, 0.045), center: v(0, -0.14, 0) },
  armR: { parent: 'torso', at: v(0.25, 0.48, 0), half: v(0.055, 0.14, 0.055), center: v(0, -0.14, 0) },
  foreR: { parent: 'armR', at: v(0, -0.29, 0), half: v(0.045, 0.14, 0.045), center: v(0, -0.14, 0) },
  legL: { parent: 'torso', at: v(-0.11, 0.02, 0), half: v(0.075, 0.22, 0.08), center: v(0, -0.23, 0) },
  shinL: { parent: 'legL', at: v(0, -0.46, 0), half: v(0.06, 0.23, 0.07), center: v(0, -0.24, 0) },
  legR: { parent: 'torso', at: v(0.11, 0.02, 0), half: v(0.075, 0.22, 0.08), center: v(0, -0.23, 0) },
  shinR: { parent: 'legR', at: v(0, -0.46, 0), half: v(0.06, 0.23, 0.07), center: v(0, -0.24, 0) },
};
const JOINT_NAMES = Object.keys(JOINTS) as JointName[];

export const botArmorMaterial = new MeshStandardMaterial({ vertexColors: true, roughness: 0.5, metalness: 0.35 });
const visorMaterials: Record<BotKind, MeshStandardMaterial> = {
  enforcer: new MeshStandardMaterial({ color: '#000', emissive: PALETTE.enforcer.visor, emissiveIntensity: 4 }),
  marksman: new MeshStandardMaterial({ color: '#000', emissive: PALETTE.marksman.visor, emissiveIntensity: 4.5 }),
  raider: new MeshStandardMaterial({ color: '#000', emissive: PALETTE.raider.visor, emissiveIntensity: 4 }),
};

type PartGeo = { body: BufferGeometry; glow: BufferGeometry | null };
const cache = new Map<BotKind, Record<JointName, PartGeo>>();

function buildParts(kind: BotKind): Record<JointName, PartGeo> {
  const hit = cache.get(kind);
  if (hit) return hit;
  const p = PALETTE[kind];
  const heavy = kind === 'enforcer';
  const out = {} as Record<JointName, PartGeo>;
  let solid: BufferGeometry[] = [];
  let glow: BufferGeometry[] = [];
  const put = (g: BufferGeometry, color: string | null, x: number, y: number, z: number, rot?: Euler): void => {
    const n = normalizeGeometry(g, color ? new Color(color) : null);
    n.applyMatrix4(new Matrix4().compose(v(x, y, z), rot ? new Quaternion().setFromEuler(rot) : new Quaternion(), v(1, 1, 1)));
    (color ? solid : glow).push(n);
  };
  const box = (c: string | null, x: number, y: number, z: number, w: number, h: number, d: number, r = 0.02, rot?: Euler): void =>
    put(new RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 2.1, h / 2.1, d / 2.1)), c, x, y, z, rot);
  const cap = (c: string, x: number, y: number, z: number, r: number, l: number, rot?: Euler): void => put(new CapsuleGeometry(r, l, 5, 12), c, x, y, z, rot);
  const done = (name: JointName): void => {
    out[name] = { body: mergeGeometries(solid), glow: glow.length ? mergeGeometries(glow) : null };
    solid = [];
    glow = [];
  };

  // Torso: undersuit, plate carrier, pouches, role-specific back gear. -Z is forward.
  cap(p.cloth, 0, 0.12, 0, 0.145, 0.12);
  box(p.cloth, 0, 0.36, 0, 0.36, 0.34, 0.22, 0.08);
  const w = heavy ? 0.4 : 0.34;
  box(p.armor, 0, 0.36, -0.105, w, 0.32, 0.075, 0.03);
  box(p.armor, 0, 0.36, 0.105, w, 0.34, 0.07, 0.03);
  box(p.accent, 0, 0.45, -0.147, w * 0.62, 0.045, 0.012, 0.005);
  for (let i = -1; i <= 1; i++) box(p.dark, i * 0.095, 0.2, -0.15, 0.078, 0.12, 0.05, 0.012);
  box(p.dark, 0, 0.05, 0, 0.33, 0.055, 0.25, 0.02);
  box(p.dark, -0.18, 0.02, 0, 0.05, 0.11, 0.1, 0.015);
  cap(p.dark, 0, 0.55, 0, 0.065, 0.05);
  if (heavy) {
    for (const s of [-1, 1]) box(p.armor, s * 0.17, 0.53, 0, 0.1, 0.05, 0.22, 0.02);
    box(p.dark, 0, 0.36, 0.17, 0.26, 0.28, 0.08, 0.03);
    box(null, 0.09, 0.44, -0.148, 0.05, 0.02, 0.006, 0.002);
  } else if (kind === 'marksman') {
    // Rain poncho with a deep cowl.
    put(new CylinderGeometry(0.17, 0.34, 0.42, 16, 1, true), p.cloth, 0, 0.36, 0.02);
    put(new CylinderGeometry(0.14, 0.18, 0.1, 16, 1, true), p.accent, 0, 0.58, 0.01);
    box(p.dark, 0.02, 0.3, 0.21, 0.09, 0.62, 0.09, 0.03, new Euler(0, 0, 0.35));
  } else {
    // Jump pack: twin turbines and stub winglets.
    box(p.armor, 0, 0.36, 0.19, 0.24, 0.32, 0.12, 0.04);
    for (const s of [-1, 1]) {
      put(new CylinderGeometry(0.07, 0.058, 0.34, 18), p.dark, s * 0.15, 0.3, 0.23);
      put(new CylinderGeometry(0.05, 0.075, 0.09, 18), p.accent, s * 0.15, 0.1, 0.23);
      put(new CylinderGeometry(0.045, 0.045, 0.02, 16), null, s * 0.15, 0.06, 0.23);
      box(p.accent, s * 0.3, 0.44, 0.22, 0.2, 0.02, 0.1, 0.008, new Euler(0, 0, s * 0.35));
    }
  }
  done('torso');

  put(new SphereGeometry(0.115, 20, 16), p.dark, 0, 0.13, 0);
  box(p.armor, 0, 0.19, 0.01, 0.235, 0.13, 0.25, 0.055);
  box(p.dark, 0, 0.065, -0.05, 0.15, 0.07, 0.13, 0.03);
  if (kind === 'marksman') {
    put(new SphereGeometry(0.155, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.55), p.cloth, 0, 0.13, 0.035);
    put(new CylinderGeometry(0.032, 0.028, 0.05, 16), null, 0.035, 0.145, -0.125, new Euler(Math.PI / 2, 0, 0));
    put(new SphereGeometry(0.013, 8, 8), null, -0.045, 0.145, -0.122);
  } else {
    box(null, 0, 0.145, -0.112, heavy ? 0.17 : 0.2, heavy ? 0.032 : 0.05, 0.03, 0.012);
    for (const s of [-1, 1]) box(p.accent, s * 0.12, 0.15, 0.02, 0.025, 0.08, 0.09, 0.01);
    if (!heavy) box(p.accent, 0, 0.27, 0.05, 0.02, 0.06, 0.2, 0.008);
  }
  done('head');

  for (const side of ['L', 'R'] as const) {
    const s = side === 'L' ? -1 : 1;
    cap(p.cloth, 0, -0.14, 0, 0.055, 0.2);
    box(p.armor, s * 0.02, -0.05, 0, heavy ? 0.16 : 0.12, 0.15, 0.15, 0.04);
    box(p.accent, s * (heavy ? 0.1 : 0.08), -0.05, 0, 0.01, 0.07, 0.07, 0.004);
    done(`arm${side}`);
    cap(p.cloth, 0, -0.13, 0, 0.044, 0.18);
    box(p.armor, 0, -0.13, 0.01, 0.1, 0.17, 0.1, 0.025);
    box(p.dark, 0, -0.27, 0, 0.075, 0.1, 0.085, 0.03);
    done(`fore${side}`);
    cap(p.cloth, 0, -0.22, 0, 0.082, 0.3);
    box(p.armor, s * 0.02, -0.18, -0.045, 0.14, 0.22, 0.09, 0.03);
    done(`leg${side}`);
    cap(p.cloth, 0, -0.2, 0, 0.06, 0.28);
    box(p.armor, 0, -0.03, -0.05, 0.12, 0.13, 0.07, 0.03);
    box(p.dark, 0, -0.2, -0.03, 0.115, 0.22, 0.1, 0.025);
    box(p.dark, 0, -0.43, -0.04, 0.115, 0.1, 0.27, 0.03);
    done(`shin${side}`);
  }
  cache.set(kind, out);
  return out;
}

const weaponGeo = new Map<string, BufferGeometry>();

export interface BotPose {
  speed: number;
  /** Local-space movement direction, x right, z forward. */
  strafe: number;
  forward: number;
  crouch: number;
  pitch: number;
  airborne: boolean;
  firing: number;
}

export class BotModel {
  readonly root = new Group();
  readonly nodes = {} as Record<JointName, Group>;
  readonly weapon: Mesh;
  private phase = rand(0, 6);
  private flinch = 0;
  private readonly smooth = { crouch: 0, air: 0, pitch: 0 };

  constructor(readonly kind: BotKind) {
    const parts = buildParts(kind);
    for (const name of JOINT_NAMES) {
      const def = JOINTS[name];
      const node = new Group();
      node.position.copy(def.at);
      const body = new Mesh(parts[name].body, botArmorMaterial);
      body.castShadow = true;
      body.receiveShadow = true;
      node.add(body);
      const g = parts[name].glow;
      if (g) node.add(new Mesh(g, visorMaterials[kind]));
      (def.parent ? this.nodes[def.parent] : this.root).add(node);
      this.nodes[name] = node;
    }
    const id = kind === 'marksman' ? 'summit' : kind === 'raider' ? 'volk' : 'ar15';
    let g = weaponGeo.get(id);
    if (!g) { g = WeaponModelFactory.botWeapon(id); weaponGeo.set(id, g); }
    if (kind !== 'enforcer') {
      // The same launchers the player wears. Marksmen and raiders travel by line.
      const gear = new Mesh(launcherPair(0.44), gearMaterial('rig', 'world'));
      gear.position.set(0, 0.03, 0.02);
      gear.rotation.x = -0.1;
      gear.receiveShadow = true;
      this.nodes.torso.add(gear);
    }
    this.weapon = new Mesh(g, botArmorMaterial);
    this.weapon.castShadow = true;
    this.weapon.position.set(0.1, 0.42, -0.3);
    this.nodes.torso.add(this.weapon);
  }

  static materials(): MeshStandardMaterial[] {
    return [botArmorMaterial, gearMaterial('rig', 'world'), ...Object.values(visorMaterials)];
  }

  hit(): void {
    this.flinch = 1;
  }

  /** Where a line leaves the right-hand launcher. */
  lineStart(out = new Vector3()): Vector3 {
    return this.nodes.torso.localToWorld(out.set(0.22, 0.05, -0.2));
  }

  muzzle(out = new Vector3()): Vector3 {
    return this.weapon.localToWorld(out.set(0, 0.045, this.kind === 'marksman' ? -0.95 : -0.5));
  }

  animate(dt: number, pose: BotPose): void {
    const n = this.nodes;
    const s = this.smooth;
    s.crouch = damp(s.crouch, pose.crouch, 9, dt);
    s.air = damp(s.air, pose.airborne ? 1 : 0, 8, dt);
    s.pitch = damp(s.pitch, pose.pitch, 14, dt);
    this.flinch = Math.max(0, this.flinch - dt * 5);
    this.phase += pose.speed * dt * 1.55;
    const run = clamp(pose.speed / 5, 0, 1) * (1 - s.air) * (1 - s.crouch);
    const a = Math.sin(this.phase) * 0.8 * run;
    const dir = pose.forward >= -0.2 ? 1 : -1;
    n.torso.position.y = 0.95 - s.crouch * 0.42 + Math.abs(Math.cos(this.phase)) * 0.045 * run;
    n.torso.rotation.set(-0.1 * run * dir - s.crouch * 0.12 + s.pitch * 0.45 - s.air * 0.25 + this.flinch * 0.22, 0.16, -pose.strafe * 0.08 * run);
    n.head.rotation.set(s.pitch * 0.5 + s.crouch * 0.12 + s.air * 0.2, -0.16, 0);
    // Kneeling folds one leg under; hanging in the air trails both.
    n.legL.rotation.set(a * dir + s.crouch * 1.55 - s.air * 0.25, 0, -0.03);
    n.legR.rotation.set(-a * dir + s.crouch * 0.15 - s.air * 0.6, 0, 0.03);
    n.shinL.rotation.x = -Math.max(0, -a * dir) * 1.25 - s.crouch * 1.55 - s.air * 0.45;
    n.shinR.rotation.x = -Math.max(0, a * dir) * 1.25 - s.crouch * 1.75 - s.air * 0.75;
    const p = s.pitch * 0.5;
    n.armR.rotation.set(0.72 + p, 0, 0.12);
    n.foreR.rotation.set(1.05, -0.5, 0);
    n.armL.rotation.set(1.05 + p, 0.42, 0);
    n.foreL.rotation.set(0.62, 0.32, 0);
    this.weapon.position.z = -0.3 + pose.firing * 0.035;
    this.weapon.rotation.set(p, -0.16, 0);
  }
}

interface RagPiece {
  node: Group;
  body: RAPIER.RigidBody;
}

interface Rag {
  pieces: RagPiece[];
  life: number;
}

const MAX_RAGDOLLS = 7;

/** Converts a dead bot's own meshes into jointed (or, for heavy hits, separated) rigid bodies. */
export class RagdollPool {
  readonly group = new Group();
  private rags: Rag[] = [];

  constructor(private readonly physics: Physics) {}

  spawn(model: BotModel, velocity: Vector3, impulse: Vector3, struck: JointName, shatter: boolean): void {
    while (this.rags.length >= MAX_RAGDOLLS) this.remove(this.rags.shift() as Rag);
    model.root.updateMatrixWorld(true);
    const world = this.physics.world;
    const bodies = {} as Record<JointName, RAPIER.RigidBody>;
    const pieces: RagPiece[] = [];
    const poses = JOINT_NAMES.map((name) => {
      const pos = v(0, 0, 0);
      const quat = new Quaternion();
      model.nodes[name].matrixWorld.decompose(pos, quat, v(0, 0, 0));
      return { name, pos, quat };
    });
    for (const { name, pos, quat } of poses) {
      const def = JOINTS[name];
      const vel = velocity.clone().addScaledVector(impulse, name === struck ? 1 : 0.4);
      if (shatter) vel.add(v(rand(-4, 4), rand(1, 6), rand(-4, 4)));
      const body = world.createRigidBody(
        RAPIER.RigidBodyDesc.dynamic().setTranslation(pos.x, pos.y, pos.z).setRotation({ x: quat.x, y: quat.y, z: quat.z, w: quat.w })
          .setLinvel(vel.x, vel.y, vel.z).setAngvel(shatter ? { x: rand(-12, 12), y: rand(-12, 12), z: rand(-12, 12) } : { x: rand(-2, 2), y: rand(-2, 2), z: rand(-2, 2) })
          .setAngularDamping(1.6).setLinearDamping(0.12),
      );
      world.createCollider(
        RAPIER.ColliderDesc.cuboid(def.half.x, def.half.y, def.half.z).setTranslation(def.center.x, def.center.y, def.center.z)
          .setMass(name === 'torso' ? 26 : name.startsWith('leg') ? 9 : 5).setFriction(0.9)
          .setCollisionGroups(groups(Layer.DEBRIS, Layer.STATIC | Layer.PROP)),
        body,
      );
      bodies[name] = body;
      const node = model.nodes[name];
      node.removeFromParent();
      // Child joints were nested; each piece now stands alone in world space.
      for (const child of [...node.children]) if (JOINT_NAMES.some((j) => model.nodes[j] === child)) node.remove(child);
      node.position.copy(pos);
      node.quaternion.copy(quat);
      this.group.add(node);
      pieces.push({ node, body });
    }
    if (!shatter) {
      for (const name of JOINT_NAMES) {
        const def = JOINTS[name];
        if (!def.parent) continue;
        world.createImpulseJoint(RAPIER.JointData.spherical(def.at, { x: 0, y: 0, z: 0 }), bodies[def.parent], bodies[name], true);
      }
    }
    this.rags.push({ pieces, life: 7 });
  }

  update(dt: number): void {
    this.rags = this.rags.filter((r) => {
      r.life -= dt;
      if (r.life <= 0) { this.remove(r); return false; }
      const s = clamp(r.life / 0.7, 0.001, 1);
      for (const p of r.pieces) {
        const t = p.body.translation();
        const q = p.body.rotation();
        p.node.position.set(t.x, t.y, t.z);
        p.node.quaternion.set(q.x, q.y, q.z, q.w);
        p.node.scale.setScalar(s);
      }
      return true;
    });
  }

  clear(): void {
    for (const r of this.rags) this.remove(r);
    this.rags = [];
  }

  private remove(r: Rag): void {
    for (const p of r.pieces) {
      this.group.remove(p.node);
      this.physics.world.removeRigidBody(p.body);
    }
  }
}
