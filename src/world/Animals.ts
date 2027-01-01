import { type Bone, Group, MeshStandardMaterial, type Object3D, Quaternion, SkinnedMesh, type Sphere, Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { clone } from 'three/addons/utils/SkeletonUtils.js';
import animalsUrl from '../assets/stages/manila_zoo/animals.glb?url';
import type { PlacedPen } from './stages/Kit';

export type Species = 'tiger' | 'white_tiger' | 'lion' | 'zebra' | 'deer' | 'capybara' | 'macaque' | 'ostrich' | 'peacock' | 'crocodile';

interface Nature {
  /** Metres per second at a walk and in fright, and how far one cycle of the legs goes. */
  walk: number;
  run: number;
  stride: number;
  /** How far the legs swing, radians. */
  swing: number;
  /** Share of its time it stands, and what it does meanwhile. */
  rest: number;
  idle: 'look' | 'graze' | 'bask' | 'peck';
  /** Room it needs round it. */
  size: number;
  herd: [number, number];
  /** Number of the coat in the shader. */
  coat: number;
}

const NATURE: Record<Species, Nature> = {
  tiger: { walk: 0.95, run: 5, stride: 1.35, swing: 0.42, rest: 0.35, idle: 'look', size: 1.4, herd: [1, 2], coat: 1 },
  white_tiger: { walk: 0.9, run: 5, stride: 1.35, swing: 0.42, rest: 0.35, idle: 'look', size: 1.4, herd: [1, 1], coat: 1 },
  lion: { walk: 0.85, run: 4.6, stride: 1.35, swing: 0.40, rest: 0.5, idle: 'look', size: 1.45, herd: [1, 2], coat: 0 },
  zebra: { walk: 1.1, run: 5.5, stride: 1.75, swing: 0.36, rest: 0.55, idle: 'graze', size: 1.4, herd: [2, 3], coat: 2 },
  deer: { walk: 0.8, run: 5.5, stride: 1.05, swing: 0.38, rest: 0.6, idle: 'graze', size: 0.75, herd: [3, 4], coat: 0 },
  capybara: { walk: 0.5, run: 2.6, stride: 0.62, swing: 0.42, rest: 0.65, idle: 'graze', size: 0.65, herd: [3, 5], coat: 0 },
  macaque: { walk: 0.7, run: 3.6, stride: 0.55, swing: 0.55, rest: 0.45, idle: 'look', size: 0.45, herd: [4, 6], coat: 0 },
  ostrich: { walk: 1.2, run: 6, stride: 1.7, swing: 0.42, rest: 0.45, idle: 'peck', size: 0.8, herd: [2, 3], coat: 5 },
  peacock: { walk: 0.45, run: 2, stride: 0.5, swing: 0.45, rest: 0.5, idle: 'peck', size: 1.35, herd: [2, 4], coat: 3 },
  crocodile: { walk: 0.28, run: 1.6, stride: 0.75, swing: 0.5, rest: 0.85, idle: 'bask', size: 2.3, herd: [1, 2], coat: 4 },
};

const COAT = `
  float ch(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float cn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(ch(i), ch(i+vec2(1,0)), f.x), mix(ch(i+vec2(0,1)), ch(i+vec2(1,1)), f.x), f.y); }
  float band(float v, float wide, float soft) { return smoothstep(wide + soft, wide - soft, abs(fract(v) - 0.5) * 2.0); }
  vec3 coat(vec3 base, vec3 p, vec3 n) {
    float side = sign(p.x + 1e-4) * 3.7;
    vec2 flat2 = vec2(p.z, p.y + abs(p.x) * 0.4);
  #if COAT == 1
    // Tiger: thin broken bands that taper to the belly, rings on the legs and tail.
    float leg = smoothstep(0.50, 0.40, p.y);
    float warp = cn(flat2 * 5.0 + side) * 0.16 + cn(flat2 * 13.0 + side) * 0.05;
    float a = band((p.z + warp) * 9.5, 0.20 + 0.20 * cn(flat2 * 8.0 + side * 2.0), 0.10) * smoothstep(0.42, 0.62, p.y + 0.1 * cn(flat2 * 11.0));
    float b = band((p.y + warp * 0.4) * 13.0, 0.28, 0.12) * leg * step(0.09, p.y);
    float head = smoothstep(0.72, 0.80, p.z);
    float c = band((p.y * 1.3 + abs(p.x) * 1.2 + warp * 0.25) * 17.0, 0.26, 0.12) * smoothstep(0.935, 0.985, p.y) + band((abs(p.x) * 1.0 + p.z * 0.7 + warp * 0.2) * 15.0, 0.22, 0.1) * step(0.075, abs(p.x)) * smoothstep(0.94, 0.90, p.z);
    float t = p.z < -0.70 ? band((p.z + 0.4 * p.y) * 9.0, 0.36, 0.12) : 0.0;
    float s = p.z < -0.70 ? t : mix(max(a, b), c, head);
    s *= 0.72 + 0.4 * cn(flat2 * 30.0);
    base = mix(base, vec3(0.012, 0.009, 0.007), clamp(s, 0.0, 1.0));
  #elif COAT == 2
    // Zebra: upright on the barrel, turning level over the rump, rings down the legs.
    vec3 q = p / 1.26;
    float warp = (cn(flat2 * 3.0 + side) - 0.5) * 0.05 + (cn(flat2 * 9.0 + side) - 0.5) * 0.012;
    float barrel = band((q.z + warp + 0.10 * (q.y - 0.8)) * 13.5, 0.46, 0.07);
    float rump = band((q.y * 0.92 + q.z * 0.42 + warp) * 11.0, 0.48, 0.07);
    float legs = band((q.y + warp) * 19.0, 0.46, 0.09);
    float neck = band((q.z * 0.62 + (q.y - 1.0) * 0.72 + warp) * 15.0, 0.46, 0.07);
    float face = band((q.z * 0.25 - q.y * 0.30 + abs(q.x) * 1.1 + warp * 0.5) * 34.0, 0.44, 0.10);
    float s = mix(barrel, rump, smoothstep(-0.14, -0.22, q.z + (q.y - 0.8) * 0.3));
    s = mix(s, legs, smoothstep(0.60, 0.54, q.y));
    s = mix(s, neck, smoothstep(0.34, 0.40, q.z + (q.y - 0.95) * 0.2) * smoothstep(0.80, 0.88, q.y));
    s = mix(s, face, smoothstep(0.76, 0.80, q.z));
    s *= smoothstep(-0.9, -0.55, n.y) ;
    base = mix(base, vec3(0.016, 0.013, 0.012), s * step(base.r + 0.25, 1.4) * smoothstep(0.1, 0.3, base.r));
  #elif COAT == 3
    // Peacock: eyes in rows down the train.
    if (p.z < -0.14 && p.y < 0.42) {
      vec2 g = vec2(p.x * 17.0, p.z * 9.5);
      g.x += mod(floor(g.y), 2.0) * 0.5;
      float r = length((fract(g) - 0.5) * vec2(1.0, 1.25));
      vec3 e = mix(vec3(0.005, 0.02, 0.09), vec3(0.01, 0.20, 0.32), smoothstep(0.10, 0.16, r));
      e = mix(e, vec3(0.32, 0.17, 0.04), smoothstep(0.20, 0.25, r));
      e = mix(e, base * (0.6 + 0.8 * cn(vec2(p.x * 90.0, p.z * 30.0))), smoothstep(0.33, 0.40, r));
      base = mix(base, e, smoothstep(-0.18, -0.34, p.z));
    } else if (p.z < 0.02 && abs(p.x) > 0.05 && p.y > 0.3) base *= 0.45 + 0.9 * band(p.z * 42.0 + cn(flat2 * 40.0) * 0.5, 0.5, 0.2);
  #elif COAT == 4
    // Crocodile: plates, and dark bands over the back.
    vec2 g = vec2(p.z * 17.0, atan(p.x, p.y - 0.1203) * 5.0);
    g.x += mod(floor(g.y), 2.0) * 0.5;
    vec2 f = abs(fract(g) - 0.5) * 2.0;
    float seam = smoothstep(0.70, 1.0, max(f.x, f.y));
    float dark = band(p.z * 2.6 + cn(flat2 * 6.0) * 0.5, 0.42, 0.25) * smoothstep(0.10, 0.24, p.y);
    base *= (1.0 - 0.55 * seam) * (1.0 - 0.5 * dark) * (0.75 + 0.5 * cn(g * 1.0 + 3.0));
  #elif COAT == 5
    // Ostrich: loose plumes.
    if (p.y > 0.98 && p.y < 1.62 && p.z < 0.48) base *= 0.35 + 1.5 * cn(vec2(p.z * 14.0 + p.y * 5.0, p.y * 46.0 + p.x * 30.0));
  #endif
  #if COAT != 4
    // Hair, lying towards the tail.
    float hair = cn(vec2(p.z * 26.0 + p.y * 14.0, (p.y + p.x * 1.3) * 190.0)) * 0.6 + cn(vec2(p.z * 60.0, (p.y - p.x) * 420.0)) * 0.4;
    base *= 0.72 + 0.56 * hair;
  #endif
    return base * (0.82 + 0.3 * cn(flat2 * 4.0));
  }`;

interface Kind { near: SkinnedMesh; far: SkinnedMesh; root: Object3D; material: MeshStandardMaterial }
let library: Promise<Group> | null = null;
let bodies: Group | null = null;
/** Reads the models once. */
export const fetchAnimals = (): Promise<Group> => (library ??= new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(animalsUrl).then((g) => (bodies = g.scene)).catch((e: unknown) => { library = null; throw e; }));

const pick = <T>(list: readonly T[]): T => list[Math.floor(Math.random() * list.length)] as T;
const rand = (a: number, b: number): number => a + Math.random() * (b - a);
const clamp01 = (v: number): number => Math.min(1, Math.max(0, v));
const TURN = new Quaternion();

class Beast {
  readonly group = new Group();
  private readonly near: SkinnedMesh;
  private readonly far: SkinnedMesh;
  private readonly bones = new Map<string, { bone: Bone; rest: Quaternion }>();
  private readonly hipsAt: Vector3;
  /** Across and into its pen, metres. */
  u = 0;
  v = 0;
  yaw = rand(0, 6.28);
  private phase = rand(0, 6.28);
  private speed = 0;
  private wait = rand(0, 5);
  private goal: [number, number] | null = null;
  private down = 0;
  private gaze = 0;
  private wantGaze = 0;
  private blink = rand(0, 4);
  private clock = rand(0, 20);
  fright = 0;
  readonly nature: Nature;

  constructor(readonly species: Species, kind: Kind, readonly scale: number) {
    this.nature = NATURE[species];
    const copy = clone(kind.root) as Group;
    this.near = copy.getObjectByName(`${species}_0`) as SkinnedMesh;
    this.far = copy.getObjectByName(`${species}_1`) as SkinnedMesh;
    for (const m of [this.near, this.far]) { m.material = kind.material; m.castShadow = m === this.near; m.receiveShadow = true; m.geometry.computeBoundingSphere(); m.boundingSphere = (m.geometry.boundingSphere as Sphere).clone(); m.boundingSphere.radius *= 1.3; }
    copy.traverse((o) => { if ((o as Bone).isBone) this.bones.set(o.name.slice(species.length + 1), { bone: o as Bone, rest: o.quaternion.clone() }); });
    this.hipsAt = (this.bones.get('hips') as { bone: Bone }).bone.position.clone();
    this.group.add(copy);
    this.group.scale.setScalar(scale);
  }

  private bend(name: string, x: number, y = 0, z = 0): void {
    const b = this.bones.get(name);
    if (!b) return;
    b.bone.rotation.set(x, y, z, 'YXZ');
    b.bone.quaternion.premultiply(TURN.copy(b.rest));
  }

  /** Lives: where it goes. `half` across and `deep` into the pen is free ground. */
  live(dt: number, half: number, deep: number, others: readonly Beast[], posts: readonly (readonly [number, number])[] = []): void {
    const n = this.nature;
    this.clock += dt;
    this.fright = Math.max(0, this.fright - dt);
    const scared = this.fright > 0;
    if (scared && (!this.goal || this.wait > 0)) { this.wait = 0; this.goal = [(this.u > 0 ? -1 : 1) * rand(0.5, 0.95) * half, rand(0.4, 1) * deep]; }
    this.wait -= dt;
    if (!this.goal && this.wait <= 0) this.goal = [rand(-half, half), rand(0, deep)];
    let want = 0;
    if (this.goal) {
      let [x, z] = [this.goal[0] - this.u, this.goal[1] - this.v];
      const far = Math.hypot(x, z);
      for (const o of others) {
        if (o === this) continue;
        const [a, b] = [this.u - o.u, this.v - o.v];
        const d = Math.hypot(a, b);
        const room = (n.size + o.nature.size) * 0.72;
        if (d < room && d > 0.01) { x += (a / d) * (room - d) * 2.4; z += (b / d) * (room - d) * 2.4; }
      }
      const turn = Math.atan2(x, z) - this.yaw;
      const off = Math.atan2(Math.sin(turn), Math.cos(turn));
      this.yaw += Math.max(-1, Math.min(1, off * 1.6)) * dt * (scared ? 4 : 1.5);
      want = (scared ? n.run : n.walk) * this.scale * clamp01(1.25 - Math.abs(off) * 0.8);
      this.wantGaze = Math.max(-0.5, Math.min(0.5, off));
      if (far < 0.45 + (scared ? 0.5 : 0) || (this.stuck += dt) > 14) {
        this.goal = null;
        this.stuck = 0;
        this.wait = scared ? 0 : Math.random() < n.rest ? rand(4, 12) : rand(0.2, 1);
      }
    }
    this.speed += (want - this.speed) * Math.min(1, dt * 3.5);
    const [s, c] = [Math.sin(this.yaw), Math.cos(this.yaw)];
    this.u = Math.max(-half, Math.min(half, this.u + s * this.speed * dt));
    this.v = Math.max(0, Math.min(deep, this.v + c * this.speed * dt));
    // Round the columns, not through them.
    for (const [a, b] of posts) {
      const [x, z] = [this.u - a, this.v + this.front - b];
      const d = Math.hypot(x, z);
      const room = 0.25 + n.size * 0.32;
      if (d < room && d > 1e-3) { this.u += (x / d) * (room - d); this.v += (z / d) * (room - d); }
    }
    this.phase += (this.speed / (n.stride * this.scale * (scared ? 1.5 : 1))) * Math.PI * 2 * dt;
    if ((this.blink -= dt) < 0) { this.blink = rand(1.5, 5); if (!this.goal) this.wantGaze = rand(-0.9, 0.9); }
    const eats = this.speed < 0.15 && !scared && n.idle !== 'look' && n.idle !== 'bask' && (n.idle !== 'peck' || Math.sin(this.clock * 0.9) > -0.1);
    this.down += ((eats ? 1 : 0) - this.down) * Math.min(1, dt * (n.idle === 'peck' ? 5 : 1.8));
    this.gaze += ((eats ? 0 : this.wantGaze) - this.gaze) * Math.min(1, dt * 2);
  }
  private stuck = 0;
  /** How far behind the glass its ground begins. */
  get front(): number { return this.nature.size * 0.75 + 0.35; }

  /** Holds the skeleton. */
  pose(): void {
    const n = this.nature;
    const moving = clamp01(this.speed / (n.walk * this.scale));
    const fast = clamp01((this.speed / this.scale - n.walk * 1.5) / (n.run - n.walk * 1.5));
    const A = n.swing * moving * (1 + 0.55 * fast);
    const breath = Math.sin(this.clock * (1.5 + 3 * fast)) * 0.5 + 0.5;
    const hips = (this.bones.get('hips') as { bone: Bone }).bone;
    const two = this.species === 'ostrich' || this.species === 'peacock';
    const croc = this.species === 'crocodile';
    const p = this.phase;
    // A walk puts the feet down one by one; at speed the pairs go together.
    const beats: [string, number][] = two ? [['HL', 0], ['HR', Math.PI]]
      : [['HL', 0], ['FL', Math.PI * (0.5 + 0.5 * fast)], ['HR', Math.PI * (1 - 0.75 * fast)], ['FR', Math.PI * (1.5 - 0.25 * fast)]];
    for (const [leg, lag] of beats) {
      const a = p + lag;
      const [back, lift] = [Math.sin(a), Math.max(0, Math.cos(a))];
      if (croc) {
        const e = leg.endsWith('L') ? 1 : -1;
        this.bend(`${leg}U`, 0, e * back * -A, e * lift * 0.35 * moving);
        this.bend(`${leg}L`, 0, e * back * -A * 0.5, 0);
        continue;
      }
      const front = leg.startsWith('F');
      this.bend(`${leg}U`, -A * back - (front ? 0.1 : 0.05) * lift * moving);
      if (two) { this.bend(`${leg}L`, lift * 0.9 * A / 0.42 + A * back * 0.35); this.bend(`${leg}F`, -lift * 0.6 * A / 0.42 + A * back * 0.5); } else {
        this.bend(`${leg}L`, lift * (front ? 1.5 : 1.25) * A + Math.max(0, -back) * 0.25 * A);
        this.bend(`${leg}F`, front ? lift * 1.9 * A - back * 0.1 * A : -lift * 0.8 * A + back * 0.55 * A);
      }
    }
    const bob = Math.sin(p * 2) * 0.012 * moving + Math.abs(Math.sin(p)) * 0.07 * fast;
    hips.position.copy(this.hipsAt).y += this.hipsAt.y * (bob + 0.004 * breath);
    const wave = Math.sin(p);
    if (croc) {
      hips.rotation.set(0, wave * 0.10 * moving, 0);
      this.bend('chest', 0, -wave * 0.2 * moving);
      this.bend('neck', -0.05 - 0.03 * breath, this.gaze * 0.25 + wave * 0.1 * moving);
      // Basking, the jaws stand open.
      this.bend('jaw', 0.04 + 0.42 * clamp01(Math.sin(this.clock * 0.16) * 3) * (1 - moving));
      for (let k = 0; k < 4; k++) this.bend(`tail${k}`, 0, Math.sin(p - k * 0.9) * (0.10 + 0.05 * k) * moving + Math.sin(this.clock * 0.35 - k * 0.7) * 0.05);
      return;
    }
    hips.rotation.set(Math.sin(p + 0.6) * 0.10 * fast, wave * 0.035 * moving, wave * 0.03 * moving);
    this.bend('chest', -Math.sin(p + 0.6) * 0.16 * fast + 0.006 * breath, -wave * 0.07 * moving, -wave * 0.03 * moving);
    const nod = Math.sin(p * 2 + 0.8) * 0.045 * moving;
    if (two) {
      const peck = this.down * (0.75 + 0.25 * Math.sin(this.clock * 5));
      this.bend('neck', peck * 1.15 + nod * 1.5, this.gaze * 0.3);
      this.bend('neck2', peck * 1.2 - nod, this.gaze * 0.35);
      this.bend('head', -peck * 0.7 + nod, this.gaze * 0.5);
      if (this.species === 'peacock') for (let k = 0; k < 4; k++) this.bend(`tail${k}`, 0.02 * Math.sin(this.clock * 1.1 + k), Math.sin(p - k * 0.8) * 0.05 * moving);
      return;
    }
    const low = this.species === 'zebra' ? 1.15 : this.species === 'deer' ? 1.25 : 0.5;
    const chew = this.down * Math.sin(this.clock * 4.5) * 0.03;
    this.bend('neck', this.down * low + nod + 0.15 * fast, this.gaze * 0.45);
    this.bend('head', this.down * (low > 1 ? 0.05 : 0.35) + chew - nod * 0.6, this.gaze * 0.55, this.gaze * 0.1);
    const flick = this.species === 'zebra' || this.species === 'deer' ? Math.max(0, Math.sin(this.clock * 0.8)) * Math.sin(this.clock * 5) * 0.5 : Math.sin(this.clock * 0.9) * 0.28;
    for (let k = 0; k < 4; k++) this.bend(`tail${k}`, -0.25 * fast + (k ? 0.05 * Math.sin(this.clock * 0.7 + k) : 0), flick * (0.35 + 0.25 * k) * Math.cos(k * 0.7));
  }

  show(distance: number, reach: number): boolean {
    const seen = distance < reach;
    this.group.visible = seen;
    const close = distance < 20;
    this.near.visible = close;
    this.far.visible = !close;
    return seen;
  }
}

interface Home { pen: PlacedPen; half: number; deep: number; beasts: Beast[]; posts: [number, number][]; away: number }

/** The animals of a zoo, in their pens. */
export class Animals {
  readonly group = new Group();
  readonly materials: MeshStandardMaterial[] = [];
  private homes: Home[] = [];
  private turn = 0;

  constructor(pens: readonly PlacedPen[], private readonly detail = 1, scene = bodies) {
    if (!scene) return;
    const kinds = new Map<Species, Kind>();
    const kind = (s: Species): Kind => {
      const had = kinds.get(s);
      if (had) return had;
      const root = scene.getObjectByName(s) as Object3D;
      const k: Kind = { root, near: root.getObjectByName(`${s}_0`) as SkinnedMesh, far: root.getObjectByName(`${s}_1`) as SkinnedMesh, material: coatOf(s) };
      this.materials.push(k.material);
      kinds.set(s, k);
      return k;
    };
    const list = pens.filter((p) => p.kind in NATURE && Math.max(Math.abs(p.x), Math.abs(p.z)) < 88);
    let next = 0;
    for (const pen of list) {
      const species = pen.kind as Species;
      const n = NATURE[species];
      const [half, deep] = [Math.max(0.3, pen.wide / 2 - 0.5 - n.size), Math.max(0.2, pen.free - n.size * 0.75 - 0.35)];
      const count = Math.min(n.herd[0] + (next++ % (n.herd[1] - n.herd[0] + 1)), Math.max(1, Math.floor((pen.wide * pen.free) / (n.size * n.size * 3))));
      const beasts = Array.from({ length: detail < 1 ? Math.ceil(count / 2) : count }, (_, i) => {
        const b = new Beast(species, kind(species), i ? rand(0.84, 1) : 1);
        [b.u, b.v] = [count > 1 ? ((i + 0.5) / count - 0.5) * 2 * half : 0, rand(0, deep)];
        this.group.add(b.group);
        return b;
      });
      const posts = pen.bays ? Array.from({ length: pen.bays + 1 }, (_, k): [number, number] => [(pen.wide / 2 + 0.1) * ((2 * k) / pen.bays - 1), 2.13]) : [];
      this.homes.push({ pen, half, deep, beasts, posts, away: 0 });
    }
  }

  get count(): number { return this.homes.reduce((n, h) => n + h.beasts.length, 0); }
  species(i: number): Species { return (this.homes[i] as Home).beasts[0]!.species; }
  get pens(): readonly PlacedPen[] { return this.homes.map((h) => h.pen); }

  /** One of them calls: now and then, or because it is frightened. */
  onCry: ((species: Species, at: Vector3, fright: boolean) => void) | null = null;
  private quiet = 4;

  /** A shot or worse. */
  alarm(at: Vector3, reach: number): void {
    const hears = this.homes.filter((h) => h.beasts[0] && Math.hypot(h.pen.x - at.x, h.pen.z - at.z) < reach);
    if (hears.length && Math.random() < 0.3) this.call(pick(hears), true);
    for (const h of this.homes) if (Math.hypot(h.pen.x - at.x, h.pen.z - at.z) < reach) for (const b of h.beasts) b.fright = Math.max(b.fright, rand(2, 5));
  }

  private call(h: Home, fright: boolean): void {
    this.onCry?.(h.beasts[0]!.species, new Vector3(h.pen.x, h.pen.y + 0.8, h.pen.z), fright);
  }

  update(eye: Vector3, dt: number): void {
    if (dt <= 0) return;
    this.quiet -= dt;
    if (this.quiet < 0) {
      this.quiet = rand(5, 14);
      const near = this.homes.filter((h) => h.beasts[0] && Math.hypot(h.pen.x - eye.x, h.pen.z - eye.z) < 45);
      if (near.length) this.call(pick(near), false);
    }
    this.turn++;
    const reach = this.detail < 1 ? 42 : 85;
    this.homes.forEach((h, i) => {
      const { pen } = h;
      const far = Math.hypot(pen.x - eye.x, pen.z - eye.z);
      // Those far off move every fourth frame.
      h.away += dt;
      if (far > 30 && (this.turn + i) % 4) return;
      const step = Math.min(0.15, h.away);
      h.away = 0;
      for (const b of h.beasts) {
        const seen = b.show(far, reach);
        b.live(step, h.half, h.deep, h.beasts, h.posts);
        if (!seen) continue;
        const v = b.v + b.front;
        // Into the pen is the way (nx, nz); across is at a right angle to it.
        b.group.position.set(pen.x + pen.nx * v + pen.nz * b.u, pen.y, pen.z + pen.nz * v - pen.nx * b.u);
        b.group.rotation.y = b.yaw + Math.atan2(pen.nx, pen.nz);
        b.pose();
      }
    });
  }

  dispose(): void {
    this.group.removeFromParent();
    for (const m of this.materials) m.dispose();
    this.group.traverse((o) => { if (o instanceof SkinnedMesh) o.skeleton.dispose(); });
    this.homes = [];
  }
}

export function coatOf(s: Species): MeshStandardMaterial {
  const { coat } = NATURE[s];
  const m = new MeshStandardMaterial({ vertexColors: true, roughness: coat === 4 ? 0.55 : coat === 3 ? 0.45 : 0.82, metalness: coat === 3 ? 0.25 : 0 });
  const own = m as MeshStandardMaterial & { defines?: Record<string, unknown> };
  own.defines = { ...own.defines, COAT: coat };
  m.userData.shaderPatch = ((shader) => {
    shader.vertexShader = shader.vertexShader.replace('void main() {', 'varying vec3 coatAt; varying vec3 coatN;\nvoid main() {').replace('#include <begin_vertex>', '#include <begin_vertex>\n  coatAt = position; coatN = normal;');
    shader.fragmentShader = shader.fragmentShader.replace('void main() {', `varying vec3 coatAt; varying vec3 coatN;\n${COAT}\nvoid main() {`)
      .replace('#include <color_fragment>', '#include <color_fragment>\n  diffuseColor.rgb = coat(diffuseColor.rgb, coatAt, normalize(coatN));');
  }) as NonNullable<MeshStandardMaterial['onBeforeCompile']>;
  return m;
}
