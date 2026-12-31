import type RAPIER from '@dimforge/rapier3d-compat';
import {
  BufferAttribute, type BufferGeometry, CapsuleGeometry, Color, DynamicDrawUsage, Group, IcosahedronGeometry, InstancedMesh, Matrix4, Mesh, MeshStandardMaterial, Quaternion, Vector3,
} from 'three';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { type Physics, SOLID } from '../core/Physics';
import { mulberry32, rand } from '../core/math';
import type { Marks } from './Marks';
import type { ParticleSpec } from './Effects';

const MAX_BITS = 220;
const MAX_BONES = 60;
const MAX_DROPS = 180;
const STRANDS = 8;
const NODES = 13;
const LINK = 0.055;
const GRAVITY = 15;
const UP = new Vector3(0, 1, 0);
const MIST = new Color(0.13, 0.006, 0.005);
const FRESH = new Color(0.2, 0.006, 0.005);
const DARK = new Color(0.09, 0.003, 0.003);
const HIDDEN = new Matrix4().makeScale(0, 0, 0);

type BitKind = 'meat' | 'bone';
/** How a fighter goes: shot down, head burst, a limb shot off, blown to pieces, or nothing left but scraps. */
export type Death = 'whole' | 'head' | 'limb' | 'pieces' | 'burst';

interface Bit {
  kind: BitKind;
  slot: number;
  at: Vector3;
  vel: Vector3;
  turn: Quaternion;
  axis: Vector3;
  spin: number;
  size: Vector3;
  life: number;
  resting: boolean;
  hits: number;
  drip: number;
}

interface Drop { at: Vector3; vel: Vector3; size: number; life: number }
interface Strand { nodes: Vector3[]; before: Vector3[]; life: number; stuck: boolean; still: number }
/** A torn place on a falling body that keeps pumping. */
interface Leak { body: RAPIER.RigidBody; offset: Vector3; way: Vector3; life: number; max: number; force: number; beat: number }

/** A raw lump, never the same twice, with fat and darker muscle in it. */
function lump(seed: number, detail: number, rough: number, colors: [Color, Color, Color]): BufferGeometry {
  const r = mulberry32(seed);
  const g = mergeVertices(new IcosahedronGeometry(1, detail).deleteAttribute('uv').deleteAttribute('normal'));
  const p = g.getAttribute('position');
  const waves = Array.from({ length: 9 }, () => ({ d: new Vector3(r() - 0.5, r() - 0.5, r() - 0.5).normalize().multiplyScalar(1.5 + r() * 5), f: r() * 6.28 }));
  const col = new Float32Array(p.count * 3);
  const v = new Vector3();
  const c = new Color();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    let n = 0;
    waves.forEach((w, k) => { n += Math.sin(v.dot(w.d) + w.f) / (1 + k * 0.35); });
    v.multiplyScalar(1 + n * rough);
    p.setXYZ(i, v.x, v.y, v.z);
    c.copy(colors[0]).lerp(colors[1], Math.min(1, Math.max(0, n * 0.35 + 0.35)));
    if (Math.sin(v.x * 11 + n * 2) + Math.sin(v.y * 9 - n * 3) > 1.25) c.lerp(colors[2], 0.75);
    c.toArray(col, i * 3);
  }
  g.setAttribute('color', new BufferAttribute(col, 3));
  g.computeVertexNormals();
  return g;
}

/** Blood in the air, on the walls and on the ground, and what flies when a fighter is hit. */
export class Gore {
  readonly group = new Group();
  enabled = true;
  /** Something wet hit the ground. */
  onSplat: ((at: Vector3, size: number) => void) | null = null;
  /** Blood was thrown in every direction, `reach` metres far. */
  onSplatter: ((at: Vector3, reach: number, most: number) => void) | null = null;
  private readonly meshes: Record<BitKind, InstancedMesh>;
  private readonly gut: InstancedMesh;
  private readonly bits: Bit[] = [];
  private readonly free: Record<BitKind, number[]>;
  private readonly drops: Drop[] = [];
  private readonly strands: (Strand | null)[] = Array.from({ length: STRANDS }, () => null);
  private leaks: Leak[] = [];
  private readonly stumpGeo: BufferGeometry;
  private readonly boneGeo: BufferGeometry;
  private readonly wet = new MeshStandardMaterial({ vertexColors: true, roughness: 0.52, metalness: 0 });
  /** Same again for single pieces: the shadow cascades keep one compiled form per material. */
  private readonly raw = this.wet.clone();
  private quiet = 0;

  constructor(private readonly physics: Physics, private readonly marks: Marks, private readonly spray: (s: ParticleSpec) => void) {
    const meat: [Color, Color, Color] = [new Color(0.055, 0.003, 0.003), new Color(0.2, 0.014, 0.012), new Color(0.42, 0.22, 0.12)];
    const bone: [Color, Color, Color] = [new Color(0.62, 0.5, 0.36), new Color(0.72, 0.62, 0.48), new Color(0.35, 0.02, 0.015)];
    const make = (g: BufferGeometry, n: number): InstancedMesh => {
      const m = new InstancedMesh(g, this.wet, n);
      m.instanceMatrix.setUsage(DynamicDrawUsage);
      m.frustumCulled = false;
      m.castShadow = m.receiveShadow = true;
      for (let i = 0; i < n; i++) m.setMatrixAt(i, HIDDEN);
      this.group.add(m);
      return m;
    };
    this.meshes = { meat: make(lump(3, 4, 0.25, meat), MAX_BITS), bone: make(lump(8, 1, 0.1, bone), MAX_BONES) };
    this.free = { meat: Array.from({ length: MAX_BITS }, (_, i) => i), bone: Array.from({ length: MAX_BONES }, (_, i) => i) };
    const gut = new CapsuleGeometry(0.021, LINK, 3, 7).deleteAttribute('uv');
    const p = gut.getAttribute('position');
    const col = new Float32Array(p.count * 3);
    for (let i = 0; i < p.count; i++) new Color(0.36, 0.1, 0.075).lerp(new Color(0.14, 0.012, 0.01), 0.5 + 0.5 * Math.sin(p.getX(i) * 190 + p.getY(i) * 120)).toArray(col, i * 3);
    gut.setAttribute('color', new BufferAttribute(col, 3));
    this.gut = make(gut, STRANDS * (NODES - 1));
    this.stumpGeo = lump(21, 2, 0.07, meat);
    this.boneGeo = lump(33, 1, 0.04, bone);
    // In the scene from the start, so its material is known to the lights before it is needed.
    const known = new Mesh(this.boneGeo, this.raw);
    known.visible = false;
    this.group.add(known);
  }

  // ------------------------------------------------------------------ what happens

  /** A round, or a blow, goes in at `at` travelling along `dir`. */
  wound(at: Vector3, dir: Vector3, power: number, head: boolean): void {
    if (!this.enabled) {
      for (let i = 0; i < 6; i++) this.spray({ pos: at.clone(), vel: this.cone(dir, 0.6, rand(1, 4)), color: MIST, size: 0.05, grow: 0.3, life: 0.3, alpha: 0.6 });
      return;
    }
    const k = Math.min(2, 0.7 + power / 70) * (head ? 1.3 : 1);
    // A little comes back at the shooter, most leaves on the far side.
    this.burst(at, dir.clone().negate(), 5 * k, 3.4, 0.7);
    this.burst(at.clone().addScaledVector(dir, 0.22), dir, 15 * k, 9, 0.42);
    for (let i = 0; i < 3 * k; i++) this.spray({ pos: at.clone().addScaledVector(dir, rand(0, 0.4)), vel: this.cone(dir, 0.5, rand(0.5, 3.2)), color: MIST, size: rand(0.1, 0.2), grow: rand(0.9, 1.7), life: rand(0.35, 0.7), drag: 4, gravity: 0.8, alpha: 0.55 });
    this.stain(at, dir, 5.5, rand(0.5, 0.85) * k);
    for (let i = 0; i < 3 * k; i++) this.drop(at, this.cone(dir, 0.5, rand(2, 7)).addScaledVector(UP, rand(0, 2)), rand(0.12, 0.3));
    if (Math.random() < 0.35 * k) this.bit('meat', at, this.cone(dir, 0.5, rand(3, 8)), rand(0.012, 0.028));
  }

  /** The kill. `at` is the middle of the body, `struck` where it was hit. */
  death(how: Death, at: Vector3, struck: Vector3, dir: Vector3, carried: Vector3): void {
    if (!this.enabled) return;
    if (how === 'burst') { this.apart(at, dir, carried); return; }
    if (how === 'pieces') this.onSplatter?.(at, 4, 1);
    else this.onSplatter?.(struck, { whole: 2.6, limb: 3, head: 3.6 }[how], { whole: 0.35, limb: 0.55, head: 0.8 }[how]);
    const n = { whole: 5, limb: 11, head: 17, pieces: 44 }[how];
    const speed = { whole: 4, limb: 6, head: 7, pieces: 11 }[how];
    const from = how === 'pieces' ? at : struck;
    const way = dir.clone();
    if (how !== 'whole') way.y += 0.35;
    way.normalize();
    const wide = how === 'pieces' ? 1.5 : how === 'head' ? 1.1 : 0.7;
    for (let i = 0; i < n; i++) {
      const v = this.cone(way, wide, speed * rand(0.35, 1.15)).add(carried);
      if (how !== 'whole') v.y += rand(0.5, how === 'pieces' ? 6 : 3.4);
      const small = how === 'head' ? rand(0.014, 0.036) : rand(0.018, how === 'pieces' ? 0.075 : 0.045);
      this.bit(i % 5 === 4 && how !== 'whole' ? 'bone' : 'meat', from.clone().add(new Vector3(rand(-0.14, 0.14), rand(-0.14, 0.14), rand(-0.14, 0.14))), v, small);
    }
    const jets = { whole: 14, limb: 26, head: 40, pieces: 90 }[how];
    this.burst(from, way, jets, speed * 1.15, wide);
    for (let i = 0; i < jets / 5; i++) {
      this.spray({ pos: from.clone().add(new Vector3(rand(-0.2, 0.2), rand(-0.2, 0.2), rand(-0.2, 0.2))), vel: this.cone(way, wide, rand(0.8, speed * 0.6)), color: MIST, size: rand(0.18, 0.4), grow: rand(1, 2.4), life: rand(0.5, 1.1), drag: 3.4, gravity: 1, alpha: 0.6 });
    }
    for (let i = 0; i < jets / 4; i++) this.drop(from, this.cone(way, wide, speed * rand(0.4, 1.2)).addScaledVector(UP, rand(0, 3)).add(carried), rand(0.2, 0.5));
    const stains = how === 'pieces' ? 9 : how === 'head' ? 4 : 1;
    for (let i = 0; i < stains; i++) this.stain(from, i ? this.cone(way, wide * 1.4, 1).normalize() : dir, how === 'pieces' ? 6 : 5, rand(0.7, 1.5));
    if (how === 'pieces') {
      const g = this.physics.groundBelow(at.x, at.y, at.z, 3);
      if (g) this.marks.blood(g.point, UP, 'splash', rand(1.9, 2.6));
      this.guts(at, way, 3, 7, carried);
    } else if (how === 'whole' && Math.random() < 0.3) this.guts(struck, way, 1, 3.2, carried);
  }

  /** A rocket or a grenade right beside somebody: scraps and blood in every direction, and it sticks to whatever is there. */
  private apart(at: Vector3, dir: Vector3, carried: Vector3): void {
    const away = dir.clone().multiplyScalar(0.55).add(new Vector3(0, 0.3, 0));
    const spot = (): Vector3 => at.clone().add(new Vector3(rand(-0.2, 0.2), rand(-0.55, 0.45), rand(-0.2, 0.2)));
    for (let i = 0; i < 120; i++) {
      const v = this.cone(away, 1.9, rand(3, 15)).add(carried);
      v.y += rand(0.5, 6.5);
      // Mostly small scraps, a few lumps the size of a fist.
      this.bit(i % 6 === 5 ? 'bone' : 'meat', spot(), v, i % 9 === 0 ? rand(0.05, 0.075) : rand(0.012, 0.042));
    }
    for (let i = 0; i < 4; i++) this.burst(spot(), this.cone(away, 1.9, 1), 42, 14, 1.3);
    for (let i = 0; i < 30; i++) {
      this.spray({ pos: spot(), vel: this.cone(away, 1.9, rand(0.8, 7)), color: MIST, size: rand(0.3, 0.65), grow: rand(1.6, 3.4), life: rand(1, 2.2), drag: 2.6, gravity: 0.9, alpha: 0.62 });
    }
    for (let i = 0; i < 46; i++) this.drop(spot(), this.cone(away, 1.9, rand(3, 13)).addScaledVector(UP, rand(0, 4)).add(carried), rand(0.2, 0.65));
    // Straight at every wall, floor and ceiling around. The nearer it is, the wider and thicker.
    for (let i = 0; i < 40; i++) this.stain(at, this.cone(away, 3.2, 1), 9, i % 4 ? rand(0.8, 1.9) : rand(2, 3.1));
    const g = this.physics.groundBelow(at.x, at.y, at.z, 4);
    if (g) for (let i = 0; i < 4; i++) this.marks.blood(g.point.clone().add(new Vector3(rand(-1, 1) * i * 0.4, 0, rand(-1, 1) * i * 0.4)), UP, 'splash', i ? rand(1.2, 2.2) : rand(2.8, 3.6));
    this.guts(at, away.normalize(), 4, 8.5, carried);
    this.onSplat?.(at, 1.3);
    this.onSplatter?.(at, 7, 1);
  }

  /** Raw ends for a joint that came apart, on both sides of it. */
  stump(node: Group, at: Vector3, radius: number, way: Vector3): void {
    if (!this.enabled) return;
    const flesh = new Mesh(this.stumpGeo, this.raw);
    flesh.position.copy(at);
    flesh.scale.set(radius, radius * 0.6, radius);
    flesh.quaternion.setFromUnitVectors(UP, way);
    const bone = new Mesh(this.boneGeo, this.raw);
    bone.position.copy(at).addScaledVector(way, radius * 0.55);
    bone.scale.set(radius * 0.26, radius * 0.5, radius * 0.26);
    bone.quaternion.copy(flesh.quaternion);
    flesh.receiveShadow = bone.receiveShadow = true;
    node.add(flesh, bone);
  }

  /** Blood pumping out of a torn end while the piece still moves. */
  leak(body: RAPIER.RigidBody, offset: Vector3, way: Vector3, seconds: number, force: number): void {
    if (this.enabled && this.leaks.length < 26) this.leaks.push({ body, offset: offset.clone(), way: way.clone(), life: seconds, max: seconds, force, beat: rand(0, 6) });
  }

  /** What runs out under a body that has come to rest. */
  pool(at: Vector3): void {
    if (this.enabled) this.marks.blood(at, UP, 'pool', rand(1.0, 1.6), rand(6, 10));
  }

  // ------------------------------------------------------------------ parts

  private cone(dir: Vector3, wide: number, speed: number): Vector3 {
    return new Vector3(rand(-1, 1), rand(-1, 1), rand(-1, 1)).normalize().multiplyScalar(wide * Math.sqrt(Math.random())).add(dir).normalize().multiplyScalar(speed);
  }

  private burst(at: Vector3, dir: Vector3, count: number, speed: number, wide: number): void {
    for (let i = 0; i < count; i++) {
      this.spray({ pos: at.clone(), vel: this.cone(dir, wide, speed * rand(0.25, 1.1)), color: i % 3 ? FRESH : DARK, size: rand(0.012, 0.042), life: rand(0.35, 0.95), gravity: 13, drag: 0.7, stretch: 0.026, alpha: 0.95 });
    }
  }

  /** Whatever stands behind gets it. */
  private stain(at: Vector3, dir: Vector3, reach: number, size: number): void {
    const hit = this.physics.raycast(at, dir, reach, SOLID);
    if (!hit) return;
    const flat = Math.abs(hit.normal.y) > 0.7;
    this.marks.blood(hit.point, hit.normal, flat ? 'splash' : 'spatter', size * (0.7 + hit.distance * 0.14), 0, hit.tag.type === 'static' ? -1 : hit.handle);
  }

  private drop(at: Vector3, vel: Vector3, size: number): void {
    if (this.drops.length < MAX_DROPS) this.drops.push({ at: at.clone(), vel, size, life: 2.5 });
  }

  private bit(kind: BitKind, at: Vector3, vel: Vector3, size: number): void {
    let slot = this.free[kind].pop();
    if (slot === undefined) {
      const old = this.bits.findIndex((b) => b.kind === kind);
      slot = (this.bits.splice(old, 1)[0] as Bit).slot;
    }
    const long = kind === 'bone' ? new Vector3(size * 0.45, size * rand(1.2, 2.2), size * 0.35) : new Vector3(size * rand(0.7, 1.3), size * rand(0.6, 1), size * rand(0.8, 1.6));
    this.bits.push({
      kind, slot, at: at.clone(), vel, turn: new Quaternion().setFromAxisAngle(this.cone(UP, 2, 1).normalize(), rand(0, 6)), axis: this.cone(UP, 2, 1).normalize(), spin: rand(6, 22),
      size: long, life: rand(11, 17), resting: false, hits: 0, drip: 0,
    });
  }

  private guts(at: Vector3, dir: Vector3, count: number, speed: number, carried: Vector3): void {
    for (let c = 0; c < count; c++) {
      let i = this.strands.findIndex((s) => !s);
      if (i < 0) i = this.strands.reduce((a, s, k) => (s!.life < this.strands[a]!.life ? k : a), 0);
      const v = this.cone(dir, 1, speed * rand(0.5, 1.1)).add(carried);
      v.y += rand(1, 3.5);
      const nodes = Array.from({ length: NODES }, (_, k) => at.clone().add(new Vector3(Math.sin(k * 1.9) * 0.045, k * 0.012 - 0.08, Math.cos(k * 1.9) * 0.045)));
      // One end is thrown harder than the other, so it unrolls in the air.
      this.strands[i] = { nodes, before: nodes.map((n, k) => n.clone().addScaledVector(v, -(0.45 + (0.9 * k) / NODES) / 60).add(new Vector3(rand(-1, 1), rand(-1, 1), rand(-1, 1)).multiplyScalar(0.008))), life: rand(13, 18), stuck: false, still: 0 };
    }
  }

  // ------------------------------------------------------------------ every frame

  update(dt: number): void {
    if (dt <= 0) return;
    this.quiet -= dt;
    this.moveBits(dt);
    this.moveDrops(dt);
    this.moveGuts(dt);
    this.pump(dt);
  }

  private moveBits(dt: number): void {
    const m = new Matrix4();
    const step = new Quaternion();
    const s = new Vector3();
    for (let i = this.bits.length - 1; i >= 0; i--) {
      const b = this.bits[i]!;
      b.life -= dt;
      if (b.life <= 0 || b.at.y < -6) {
        this.meshes[b.kind].setMatrixAt(b.slot, HIDDEN);
        this.free[b.kind].push(b.slot);
        this.bits.splice(i, 1);
        continue;
      }
      if (!b.resting) {
        b.vel.y -= GRAVITY * dt;
        const v = b.vel.length();
        const hit = v > 0.01 ? this.physics.raycast(b.at, b.vel.clone().divideScalar(v), v * dt + 0.01, SOLID) : null;
        if (hit) {
          b.at.copy(hit.point).addScaledVector(hit.normal, b.size.x * 0.5);
          const flat = hit.normal.y > 0.6;
          const into = b.vel.dot(hit.normal);
          const big = Math.max(b.size.x, b.size.z);
          if (b.hits++ < 2 && into < -1.2) {
            this.marks.blood(hit.point, hit.normal, flat ? (Math.random() < 0.5 ? 'splash' : 'drops') : 'spatter', big * rand(6, 11), 0, hit.tag.type === 'static' ? -1 : hit.handle);
            if (big > 0.03 && this.quiet <= 0) { this.quiet = 0.07; this.onSplat?.(hit.point, big / 0.07); }
          }
          // Wet things hardly bounce. On a wall they hang for a moment, then slide.
          b.vel.addScaledVector(hit.normal, -into * (flat ? 1.22 : 1.05)).multiplyScalar(flat ? 0.45 : 0.18);
          b.spin *= 0.4;
          if (flat && b.vel.lengthSq() < 0.5) b.resting = true;
        } else {
          b.at.addScaledVector(b.vel, dt);
          b.turn.premultiply(step.setFromAxisAngle(b.axis, b.spin * dt));
          b.drip -= dt;
          if (b.drip <= 0 && v > 2 && b.kind === 'meat') {
            b.drip = 0.035;
            this.spray({ pos: b.at.clone(), vel: b.vel.clone().multiplyScalar(0.25), color: DARK, size: b.size.x * 0.4, life: 0.45, gravity: 10, stretch: 0.02, alpha: 0.9 });
          }
        }
      }
      const k = Math.min(1, b.life / 0.8);
      this.meshes[b.kind].setMatrixAt(b.slot, m.compose(b.at, b.turn, s.copy(b.size).multiplyScalar(k)));
    }
    this.meshes.meat.instanceMatrix.needsUpdate = this.meshes.bone.instanceMatrix.needsUpdate = true;
  }

  private moveDrops(dt: number): void {
    for (let i = this.drops.length - 1; i >= 0; i--) {
      const d = this.drops[i]!;
      d.life -= dt;
      d.vel.y -= GRAVITY * dt;
      const v = d.vel.length();
      const hit = this.physics.raycast(d.at, d.vel.clone().divideScalar(v), v * dt + 0.01, SOLID);
      if (hit) this.marks.blood(hit.point, hit.normal, hit.normal.y > 0.6 ? (d.size > 0.3 ? 'splash' : 'drops') : 'spatter', d.size, 0, hit.tag.type === 'static' ? -1 : hit.handle);
      if (hit || d.life <= 0) this.drops.splice(i, 1);
      else d.at.addScaledVector(d.vel, dt);
    }
  }

  private moveGuts(dt: number): void {
    const m = new Matrix4();
    const q = new Quaternion();
    const way = new Vector3();
    const mid = new Vector3();
    const size = new Vector3();
    const h = Math.min(dt, 1 / 30);
    this.strands.forEach((s, i) => {
      if (!s) return;
      s.life -= dt;
      const row = i * (NODES - 1);
      if (s.life <= 0) {
        for (let k = 0; k < NODES - 1; k++) this.gut.setMatrixAt(row + k, HIDDEN);
        this.strands[i] = null;
        this.gut.instanceMatrix.needsUpdate = true;
        return;
      }
      if (s.still < 0.6) {
        let most = 0;
        s.nodes.forEach((n, k) => {
          const b = s.before[k]!;
          way.subVectors(n, b).multiplyScalar(0.992);
          way.y -= GRAVITY * h * h;
          b.copy(n);
          const len = way.length();
          const hit = len > 1e-5 ? this.physics.raycast(n, mid.copy(way).divideScalar(len), len + 0.02, SOLID) : null;
          if (hit) {
            n.copy(hit.point).addScaledVector(hit.normal, 0.02);
            b.copy(n);
            if (!s.stuck && len / h > 2) {
              s.stuck = true;
              this.marks.blood(hit.point, hit.normal, hit.normal.y > 0.6 ? 'splash' : 'spatter', rand(0.6, 0.95), 0, hit.tag.type === 'static' ? -1 : hit.handle);
              this.onSplat?.(hit.point, 1);
            }
          } else n.add(way);
          most = Math.max(most, len / h);
        });
        for (let pass = 0; pass < 5; pass++) {
          for (let k = 1; k < NODES; k++) {
            const a = s.nodes[k - 1]!;
            const b = s.nodes[k]!;
            way.subVectors(b, a);
            const len = Math.max(1e-4, way.length());
            way.multiplyScalar(((len - LINK) / len) * 0.5);
            a.add(way);
            b.sub(way);
          }
        }
        s.still = most < 0.35 ? s.still + dt : 0;
      }
      const fade = Math.min(1, s.life);
      for (let k = 0; k < NODES - 1; k++) {
        const a = s.nodes[k]!;
        const b = s.nodes[k + 1]!;
        way.subVectors(b, a);
        const len = Math.max(1e-4, way.length());
        const thick = (0.85 + 0.3 * Math.sin(k * 2.3 + i)) * fade;
        this.gut.setMatrixAt(row + k, m.compose(mid.addVectors(a, b).multiplyScalar(0.5), q.setFromUnitVectors(UP, way.divideScalar(len)), size.set(thick, (len / LINK) * fade, thick)));
      }
      this.gut.instanceMatrix.needsUpdate = true;
    });
  }

  private pump(dt: number): void {
    const q = new Quaternion();
    this.leaks = this.leaks.filter((l) => {
      l.life -= dt;
      if (l.life <= 0 || !l.body.isValid()) return false;
      l.beat += dt * 9;
      const k = (l.life / l.max) * (0.35 + 0.65 * Math.max(0, Math.sin(l.beat)));
      const t = l.body.translation();
      const r = l.body.rotation();
      const v = l.body.linvel();
      q.set(r.x, r.y, r.z, r.w);
      const at = l.offset.clone().applyQuaternion(q).add(t as Vector3);
      const way = l.way.clone().applyQuaternion(q);
      const drag = new Vector3(v.x, v.y, v.z).multiplyScalar(0.7);
      for (let n = 0; n < 2; n++) if (Math.random() < k * dt * 70) this.spray({ pos: at.clone(), vel: this.cone(way, 0.22, l.force * k * rand(0.7, 1.1)).add(drag), color: n ? FRESH : DARK, size: rand(0.014, 0.036), life: rand(0.4, 0.8), gravity: 13, stretch: 0.03, alpha: 0.95 });
      if (Math.random() < k * dt * 9) this.drop(at, this.cone(way, 0.3, l.force * k).add(drag), rand(0.12, 0.3));
      return true;
    });
  }

  clear(): void {
    for (const k of ['meat', 'bone'] as const) {
      for (const b of this.bits) if (b.kind === k) { this.meshes[k].setMatrixAt(b.slot, HIDDEN); this.free[k].push(b.slot); }
      this.meshes[k].instanceMatrix.needsUpdate = true;
    }
    this.bits.length = this.drops.length = this.leaks.length = 0;
    this.strands.fill(null);
    for (let i = 0; i < STRANDS * (NODES - 1); i++) this.gut.setMatrixAt(i, HIDDEN);
    this.gut.instanceMatrix.needsUpdate = true;
  }
}
