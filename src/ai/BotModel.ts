import RAPIER from '@dimforge/rapier3d-compat';
import { type BufferGeometry, CanvasTexture, Color, Group, Mesh, MeshStandardMaterial, Quaternion, SRGBColorSpace, SpriteMaterial, Vector3 } from 'three';
import type { SurfaceKind } from '../core/EventBus';
import { Layer, type Physics, groups } from '../core/Physics';
import { clamp, rand } from '../core/math';
import { fighterJointGeometry, fighterMaterial, fighterNearGeometry, gearMaterial, launcherPair, loadNearFighters, SOAKED, soaked } from '../fx/BlastAssets';
import type { Death, Gore } from '../fx/Gore';
import { TEAMS } from '../game/Match';
import { clothe } from '../world/Surface';
import { WeaponModelFactory } from '../weapons/WeaponModelFactory';
import { ANKLE, BotGait, type GaitPose, type Hold, type Tumble, WAIST, cut, filler } from './BotGait';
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

export const botArmorMaterial = clothe(new MeshStandardMaterial({ vertexColors: true, roughness: 1, metalness: 1 }), 'hard');
/** Every part of a gun keeps its own finish, and its edges are rubbed bare. */
botArmorMaterial.userData.shaderPatch = (shader: { vertexShader: string; fragmentShader: string }): void => {
  shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 finish; varying vec3 vFinish;')
    .replace('#include <begin_vertex>', '#include <begin_vertex>\nvFinish = finish;');
  shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vFinish;')
    .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
      float bared = smoothstep(0.35, 0.9, vFinish.z) * 0.45;
      diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.34, 0.35, 0.36), bared);
      roughnessFactor = mix(vFinish.x, 0.34, bared);`)
    .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = max(vFinish.y, bared);');
};
/** Smoked glass with a trace of its colour in it, not a lamp. */
const visor = (kind: BotKind): MeshStandardMaterial => new MeshStandardMaterial({ color: new Color('#0b0c0e').lerp(new Color(PALETTE[kind].visor), 0.12), emissive: PALETTE[kind].visor, emissiveIntensity: 0.06, roughness: 0.08, metalness: 0.6, envMapIntensity: 1.6 });
const visorMaterials: Record<BotKind, MeshStandardMaterial> = { enforcer: visor('enforcer'), marksman: visor('marksman'), raider: visor('raider') };

const KINDS: BotKind[] = ['enforcer', 'marksman', 'raider'];

export interface TeamLook {
  color: string;
  shape: 'circle' | 'diamond';
}

const badges = new Map<string, SpriteMaterial>();
/** The shape that floats above a team's fighters. `through` keeps it in view behind walls. */
export function badgeMaterial(look: TeamLook, through: boolean): SpriteMaterial {
  const key = `${look.color}${through}`;
  let m = badges.get(key);
  if (!m) {
    const c = document.createElement('canvas');
    c.width = c.height = 64;
    const x = c.getContext('2d') as CanvasRenderingContext2D;
    x.beginPath();
    if (look.shape === 'circle') x.arc(32, 32, 20, 0, Math.PI * 2);
    else { x.moveTo(32, 6); x.lineTo(58, 32); x.lineTo(32, 58); x.lineTo(6, 32); x.closePath(); }
    x.fillStyle = look.color;
    x.fill();
    x.lineWidth = 5;
    x.strokeStyle = '#ffffff';
    x.stroke();
    m = new SpriteMaterial({ map: new CanvasTexture(c), depthTest: !through, depthWrite: false, transparent: true });
    (m.map as CanvasTexture).colorSpace = SRGBColorSpace;
    badges.set(key, m);
  }
  return m;
}

const weaponGeo = new Map<string, BufferGeometry>();

export type BotPose = GaitPose;

/** Weapons in hand: where each hand goes, and from the grip back to the butt. */
const HOLD: Record<BotKind | 'rpg', Hold> = {
  // The tube lies on the shoulder, beside the head.
  rpg: { grip: v(0.012, -0.05, 0.03), fore: v(-0.01, 0.025, -0.19), butt: 0.27, out: 0.07, up: 0.02 },
  enforcer: { grip: v(0.012, -0.05, 0.02), fore: v(-0.01, -0.02, -0.2), butt: 0.2 },
  marksman: { grip: v(0.012, -0.05, 0.02), fore: v(-0.01, -0.03, -0.2), butt: 0.2 },
  raider: { grip: v(0.012, -0.05, 0.02), fore: v(-0.01, -0.03, -0.16), butt: 0.18 },
};

/** One piece of a fighter in one level of detail. `low` is the part below a joint the model came without. */
interface Piece { body: BufferGeometry; low: BufferGeometry | null; ball: BufferGeometry | null }

/** Splits a part where it has to bend, and fills the inside of the bend: hip, knee and ankle. */
function piece(name: JointName, body: BufferGeometry): Piece {
  const ball = name.startsWith('leg') ? filler(body, v(0, -0.2, 0.12), 0.1, 1.45) : name.startsWith('shin') ? filler(body, v(0, -0.12, 0.12), 0.066, 1.1) : null;
  if (name !== 'torso' && !name.startsWith('shin')) return { body, low: null, ball };
  const { upper, lower } = name === 'torso' ? cut(body, WAIST, 0.035, (x, z) => Math.abs(x) < 0.235 && z > -0.2 && z < 0.165) : cut(body, ANKLE.y + 0.03, 0.02, () => true);
  return { body: upper, low: lower, ball };
}

const plain = new Map<string, Piece>();
function plainPiece(kind: BotKind, name: JointName): Piece {
  const key = `${kind}${name}`;
  let hit = plain.get(key);
  if (!hit) plain.set(key, (hit = piece(name, fighterJointGeometry(kind, name).body)));
  return hit;
}

/** The rounder bodies, once they have been fetched and cut. */
const round = new Map<BufferGeometry, BufferGeometry>();
let asked = false;
/** Fetches them and gets them ready one part at a time, so no frame has to wait. */
function fetchRound(): void {
  if (asked) return;
  asked = true;
  loadNearFighters().then(async () => {
    for (const kind of KINDS) {
      const made: [BufferGeometry, BufferGeometry][] = [];
      for (const name of JOINT_NAMES) {
        await new Promise((next) => { setTimeout(next, 30); });
        const near = fighterNearGeometry(kind, name);
        if (!near) continue;
        const from = plainPiece(kind, name);
        const to = piece(name, near);
        made.push([from.body, to.body]);
        if (from.low && to.low) made.push([from.low, to.low]);
      }
      for (const [from, to] of made) round.set(from, to);
    }
  }).catch(() => { /* The plain bodies stay. */ });
}

export class BotModel {
  readonly root = new Group();
  readonly nodes = {} as Record<JointName, Group>;
  readonly weapon: Mesh;
  private readonly gait: BotGait;
  private readonly toes: [Group, Group];
  private readonly pelvis = new Group();
  /** Every piece that has a rounder version, with its plain geometry. */
  private readonly pieces: { mesh: Mesh; plain: BufferGeometry }[] = [];
  private near = false;
  /** The launcher on the back of those who carry one. */
  private tube: Mesh | null = null;
  private up = false;
  private readonly rifle: BufferGeometry;
  /** Other people's blood: how much, 0 to 1, and from which side, seen from the body. */
  wet = 0;
  readonly from = new Vector3(0, 0, 1);

  constructor(readonly kind: BotKind, private readonly team?: TeamLook) {
    const look = team;
    const mat = fighterMaterial(kind, look?.color);
    const { pelvis } = this;
    const toes = this.toes = [new Group(), new Group()] as [Group, Group];
    const solid = (g: BufferGeometry): Mesh => {
      const m = new Mesh(g, mat);
      m.castShadow = m.receiveShadow = true;
      this.pieces.push({ mesh: m, plain: g });
      return m;
    };
    for (const name of JOINT_NAMES) {
      const def = JOINTS[name];
      const node = new Group();
      node.position.copy(def.at);
      const part = fighterJointGeometry(kind, name);
      const foot = name === 'shinL' ? toes[0] : name === 'shinR' ? toes[1] : null;
      const { body, low: lower, ball: fill } = plainPiece(kind, name);
      node.add(solid(body));
      if (lower) {
        const low = solid(lower);
        const joint = foot ?? pelvis;
        if (foot) { joint.position.copy(ANKLE); low.position.copy(ANKLE).negate(); }
        joint.add(low);
        node.add(joint);
      }
      if (fill) node.add(solid(fill));
      if (part.glow) node.add(new Mesh(part.glow, visorMaterials[kind]));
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
      pelvis.add(gear);
    }
    this.rifle = g;
    this.weapon = new Mesh(g, botArmorMaterial);
    this.weapon.castShadow = true;
    this.nodes.torso.add(this.weapon);
    this.gait = new BotGait(this.root, this.nodes, pelvis, toes, this.weapon, HOLD[kind], rand(0, 6));
  }

  /** A copy in loose parts, that only goes where `place` puts it. */
  static ghost(of: BotModel): BotModel {
    const g = new BotModel(of.kind, of.team);
    if (of.tube) g.giveLauncher();
    for (const n of JOINT_NAMES) g.root.add(g.nodes[n]);
    return g;
  }

  /** Where every part is now, living or not: the joints in the world, then hips, feet and gun within them. A part that is gone has no number. */
  capture(): Float32Array {
    const out = new Float32Array((JOINT_NAMES.length + 4) * 7 + 1);
    const alive = this.root.parent !== null;
    if (alive) this.root.updateMatrixWorld();
    const [pos, quat, size] = [v(0, 0, 0), new Quaternion(), v(1, 1, 1)];
    JOINT_NAMES.forEach((n, i) => {
      const node = this.nodes[n];
      if (!node.parent) { out[i * 7] = NaN; return; }
      if (alive) node.matrixWorld.decompose(pos, quat, size);
      else { pos.copy(node.position); quat.copy(node.quaternion); }
      pos.toArray(out, i * 7);
      quat.toArray(out, i * 7 + 3);
    });
    [this.pelvis, ...this.toes, this.weapon].forEach((o, i) => {
      o.position.toArray(out, (JOINT_NAMES.length + i) * 7);
      o.quaternion.toArray(out, (JOINT_NAMES.length + i) * 7 + 3);
    });
    out[out.length - 1] = +!!this.tube?.visible;
    return out;
  }

  /** Puts a ghost between two captured poses. */
  place(a: Float32Array, b: Float32Array, k: number): void {
    const to = new Quaternion();
    const at = v(0, 0, 0);
    [...JOINT_NAMES.map((n) => this.nodes[n]), this.pelvis, ...this.toes, this.weapon].forEach((o, i) => {
      const j = i * 7;
      o.visible = !Number.isNaN(a[j] as number) && !Number.isNaN(b[j] as number);
      if (!o.visible) return;
      o.position.fromArray(a, j).lerp(at.fromArray(b, j), k);
      o.quaternion.fromArray(a, j + 3).slerp(to.fromArray(b, j + 3), k);
    });
    if (this.tube) this.tube.visible = !!a[a.length - 1];
  }

  /** Rounder bodies for a fighter near enough to tell, `seen` metres away through whatever the player looks through. */
  look(seen: number): void {
    // A little slack, or a fighter on the line would flicker.
    const near = seen < (this.near ? 17 : 14);
    if (near) fetchRound();
    if (near === this.near) return;
    const torso = this.pieces[0]!.plain;
    if (near && !round.has(torso)) return;
    this.near = near;
    for (const p of this.pieces) p.mesh.geometry = (near && round.get(p.plain)) || p.plain;
  }

  static materials(): MeshStandardMaterial[] {
    return [botArmorMaterial, fighterMaterial('enforcer'), fighterMaterial('marksman'), fighterMaterial('raider'), ...TEAMS.flatMap((t) => KINDS.map((k) => fighterMaterial(k, t.color))), gearMaterial('rig', 'world'), ...Object.values(visorMaterials)];
  }

  /** Blood lands on this fighter, thrown from `at`. */
  splatter(at: Vector3, amount: number): void {
    if (amount > this.wet) this.root.worldToLocal(this.from.copy(at)).setY(0.4).normalize();
    this.wet = Math.min(1, Math.max(this.wet, amount) + 0.12 * +(this.wet > 0));
  }

  /** Straps a launcher across the back. */
  giveLauncher(): void {
    this.tube = new Mesh(WeaponModelFactory.botWeapon('rpg'), botArmorMaterial);
    this.tube.castShadow = true;
    this.tube.position.set(0.02, 0.27, 0.17);
    this.tube.quaternion.setFromAxisAngle(v(0, 0, 1), 0.6).multiply(new Quaternion().setFromAxisAngle(v(1, 0, 0), Math.PI / 2));
    this.nodes.torso.add(this.tube);
  }

  /** Takes the launcher to the shoulder, or puts it back for the rifle. `loaded` is whether a rocket sits in it. */
  shoulder(up: boolean, loaded: boolean): void {
    if (!this.tube) return;
    this.up = up;
    const tube = WeaponModelFactory.botWeapon('rpg', !loaded);
    this.tube.visible = !up;
    this.tube.geometry = tube;
    this.weapon.geometry = up ? tube : this.rifle;
    this.gait.hold = HOLD[up ? 'rpg' : this.kind];
  }

  /** The open rear of the launcher. */
  rear(out = new Vector3()): Vector3 {
    return this.weapon.localToWorld(out.set(0, 0.066, 0.62));
  }

  hit(): void {
    this.gait.hit();
  }

  /** Where a line leaves the launcher on the left (0) or right (1) hip. */
  lineStart(side: 0 | 1, out = new Vector3()): Vector3 {
    return this.pelvis.localToWorld(out.set(side ? 0.22 : -0.22, 0.05, -0.2));
  }

  /** Where the gas leaves, at the small of the back. */
  vent(x: number, out = new Vector3()): Vector3 {
    return this.pelvis.localToWorld(out.set(x, 0.06, 0.24));
  }

  turnOver(kind: Tumble): void {
    this.gait.turnOver(kind);
  }

  /** How the body lies in the air, about `hip`, before the heading. */
  get attitude(): Quaternion { return this.gait.attitude; }
  get hip(): Vector3 { return this.gait.hip; }

  muzzle(out = new Vector3()): Vector3 {
    if (this.up) return this.weapon.localToWorld(out.set(0, 0.066, -0.7));
    return this.weapon.localToWorld(out.set(0, 0.045, this.kind === 'marksman' ? -0.95 : -0.5));
  }

  animate(dt: number, pose: BotPose): void {
    this.gait.animate(dt, pose);
  }
}

interface RagPiece {
  node: Group;
  body: RAPIER.RigidBody;
}

interface Rag {
  model: BotModel;
  pieces: RagPiece[];
  life: number;
  kind: BotKind;
  torso: RAPIER.RigidBody;
  /** Fastest fall since it last hit something, m/s. */
  fall: number;
  /** Downward speed a frame ago, seconds since the last hit, and how many there have been. */
  sink: number;
  since: number;
  hits: number;
  /** Blood on it, 0 to 1, and which side of it. */
  wet: number;
  from: Vector3;
}

const MAX_RAGDOLLS = 7;

/** The arm or leg nearest to where the round went in. */
function nearestLimb(model: BotModel, at: Vector3): JointName {
  const p = v(0, 0, 0);
  const far = (n: JointName): number => model.nodes[n].getWorldPosition(p).distanceToSquared(at) * rand(0.7, 1.3);
  return (['armL', 'foreL', 'armR', 'foreR', 'legL', 'shinL', 'legR', 'shinR'] as JointName[]).map((n) => [far(n), n] as const).reduce((a, b) => (b[0] < a[0] ? b : a))[1];
}

const bodyPoint = (torso: Group, at: Vector3): Vector3 => torso.worldToLocal(at.clone()).clamp(v(-0.18, 0.05, -0.13), v(0.18, 0.5, 0.13));

/** Converts a dead bot's own meshes into jointed (or, for heavy hits, separated) rigid bodies. */
export class RagdollPool {
  readonly group = new Group();
  /** A body hit the ground. */
  onLand: ((kind: BotKind, at: Vector3, surface: SurfaceKind, speed: number, first: boolean) => void) | null = null;
  private rags: Rag[] = [];

  constructor(private readonly physics: Physics) {}

  /** Blood, if there is to be any. */
  gore: Gore | null = null;

  /** `at` is where the last blow landed. */
  spawn(model: BotModel, velocity: Vector3, impulse: Vector3, struck: JointName, death: Death, at: Vector3): void {
    const gore = this.gore?.enabled ? this.gore : null;
    const burst = !!gore && death === 'burst';
    const shatter = death === 'pieces' || death === 'burst';
    // After a direct hit only a few parts can still be told apart.
    const left = new Set<JointName>(burst ? (['foreL', 'foreR', 'shinL', 'shinR', 'legL', 'armR'] as JointName[]).sort(() => Math.random() - 0.5).slice(0, 3) : JOINT_NAMES);
    const headless = !!gore && (death === 'head' || burst || (shatter && Math.random() < 0.5));
    const lost = gore && death === 'limb' ? nearestLimb(model, at) : null;
    /** Does the joint above this part give way? */
    const torn = (name: JointName): boolean => shatter || name === lost;
    const middle = model.nodes.torso.getWorldPosition(v(0, 0, 0)).add(v(0, 0.25, 0));
    gore?.death(death, middle, struck === 'head' ? model.nodes.head.getWorldPosition(v(0, 0, 0)).add(v(0, 0.12, 0)) : at, impulse.clone().normalize(), velocity.clone().multiplyScalar(0.6));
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
      if (!left.has(name)) { model.nodes[name].removeFromParent(); continue; }
      if (name === 'head' && headless) { model.nodes.head.removeFromParent(); continue; }
      const vel = velocity.clone().addScaledVector(impulse, name === struck ? 1 : 0.4);
      if (name === lost) vel.add(v(rand(-2, 2), rand(1.5, 4), rand(-2, 2)));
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
    if (gore) {
      for (const name of JOINT_NAMES) {
        const def = JOINTS[name];
        if (!def.parent || !(torn(name) || (name === 'head' && headless))) continue;
        const way = def.at.clone().sub(JOINTS[def.parent].center).normalize();
        const r = Math.max(def.half.x, 0.05) * (name === 'head' ? 0.62 : 1.05);
        if (bodies[def.parent]) {
          gore.stump(model.nodes[def.parent], def.at, r, way);
          gore.leak(bodies[def.parent], def.at, way, name === 'head' ? 4.5 : 2.6, name === 'head' ? 4.6 : 3);
        }
        if (!bodies[name]) continue;
        gore.stump(model.nodes[name], v(0, 0, 0), r, v(0, name === 'head' ? -1 : 1, 0));
        gore.leak(bodies[name], v(0, 0, 0), v(0, name === 'head' ? -1 : 1, 0), 1.8, 2.2);
      }
      if (death === 'whole') gore.leak(bodies.torso, bodyPoint(model.nodes.torso, at), v(0, 0.2, 1), 2.4, 2);
    }
    if (!shatter) {
      for (const name of JOINT_NAMES) {
        const def = JOINTS[name];
        if (!def.parent || !bodies[name] || torn(name)) continue;
        world.createImpulseJoint(RAPIER.JointData.spherical(def.at, { x: 0, y: 0, z: 0 }), bodies[def.parent], bodies[name], true);
      }
    }
    this.rags.push({ model, pieces, life: 7, kind: model.kind, torso: bodies.torso ?? pieces[0]!.body, fall: 0, sink: 0, since: 0, hits: 0, wet: burst ? 1 : shatter && gore ? 0.75 : model.wet, from: model.from.clone().applyQuaternion(model.root.quaternion) });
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
      if (dt > 0 && r.life > 0.7) this.land(r, dt);
      return true;
    });
  }

  /** Everybody lying about. */
  get models(): BotModel[] { return this.rags.map((r) => r.model); }

  /** Tells the fighters' material where the blood is: on the living first, then on what lies about. */
  soak(living: Iterable<BotModel>): void {
    const { uWet: { value: wet }, uWetFrom: { value: from } } = soaked;
    let n = 0;
    for (const m of living) {
      if (m.wet <= 0 || n >= SOAKED) continue;
      const { x, y, z } = m.root.position;
      wet[n]!.set(x, y + 0.95, z, m.wet);
      from[n++]!.copy(m.from).applyQuaternion(m.root.quaternion);
    }
    for (const r of [...this.rags].reverse()) {
      if (r.wet <= 0) continue;
      const loose = r.pieces.length < 6;
      for (const p of loose ? r.pieces : [r.pieces[0]!]) {
        if (n >= SOAKED) break;
        const { x, y, z } = p.node.position;
        wet[n]!.set(x, y, z, r.wet);
        from[n++]!.copy(r.from);
      }
    }
    for (; n < SOAKED; n++) wet[n]!.w = 0;
  }

  /** Notices the moment the trunk stops falling with ground right under it. */
  private land(r: Rag, dt: number): void {
    const sink = -r.torso.linvel().y;
    r.since += dt;
    r.fall = Math.max(r.fall, sink);
    const stopped = r.sink > 0.5 ? sink < r.sink * 0.6 : sink < 0.5;
    r.sink = sink;
    // After the first hit only a real second drop counts, not the body settling.
    if (!stopped || r.fall < (r.hits ? 4.5 : 1.2) || (r.hits > 0 && r.since < 0.5)) return;
    const t = r.torso.translation();
    const hit = this.physics.groundBelow(t.x, t.y + 0.1, t.z, 0.65);
    if (!hit) return;
    this.onLand?.(r.kind, hit.point, hit.surface, r.fall, r.hits === 0);
    r.hits++;
    r.fall = r.since = 0;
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
