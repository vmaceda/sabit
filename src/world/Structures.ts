import type RAPIER from '@dimforge/rapier3d-compat';
import {
  BufferAttribute, BufferGeometry, Color, CatmullRomCurve3, DynamicDrawUsage, Euler, Group, IcosahedronGeometry, InstancedBufferAttribute, InstancedMesh, type Material, Matrix4, Mesh, MeshStandardMaterial,
  type Object3D, PlaneGeometry, Quaternion, Sphere, TubeGeometry, Vector3,
} from 'three';
import type { SurfaceKind } from '../core/EventBus';
import { Layer, type Physics, SOLID, type StaticBox } from '../core/Physics';
import { clamp, rand, smoothstep } from '../core/math';
import type { Danger, Peephole } from '../ai/BotManager';
import type { Effects } from '../fx/Effects';
import { type Block, type Building, findBuildings } from './Buildings';
import { BOXES, type CarveBox, MAX_BITES, addBite, addFallen, carveMap, clearCarving, liningPatch } from './Carve';
import { type Hanging, type Solid, findHanging } from './Hanging';
import type { DestructionSystem } from './DestructionSystem';
import { boxPoly, polyCentroid, polysToGeometry, voronoi } from './Fracture';
import type { MaterialLibrary } from './MaterialLibrary';

/** Metres from the middle of a hole to its edge, in a wall with room for it. */
const BITE = 2.35;
/** Loose stones that stay lying about, of each shape. */
const STONES = 900;
const RODS = 420;
/** How fast a building goes down, metres per second squared. */
const FALL = 6.5;
/** It groans before it goes. */
const WARN = 1.1;

/** Balconies and awnings stop breaking off after this many: each costs a little wherever the map is drawn. */
const SHED = 48;
/** The most of a long awning that comes off in one go, metres to each side. */
const LENGTH = 2.3;

export type StructureCue = 'chunk' | 'crack' | 'groan' | 'collapse' | 'settle' | 'ledge';

/** A balcony or an awning. */
interface Ledge { solid: StaticBox; /** 0 or 2: the way it runs. */ run: 0 | 2; balcony: boolean }
/** One on its way down. */
interface Loose { mesh: Mesh[]; box: Pick<Block, 'min' | 'max'>; pivot: Vector3; axis: Vector3; t: number; drop: number; spin: number; by: number; surface: SurfaceKind }
/** A broken edge that goes on losing bits for a while. */
interface Crumbling { at: Vector3; across: Vector3; normal: Vector3; wide: number; left: number; next: number; surface: SurfaceKind }

interface Falling {
  building: Building;
  t: number;
  time: number;
  height: number;
  /** Works out meanwhile what else comes down with it. */
  search: { meshes: Mesh[]; solids: StaticBox[]; run: Generator<void, Hanging>; found: Hanging | null };
  parts: { mesh: Mesh; lag: number; lean: [number, number] }[];
  mound: Mesh;
  moundTop: number;
  stones: { shape: number; slot: number; matrix: Matrix4 }[];
  by: number;
  gone: boolean;
  crushed: boolean;
  settled: boolean;
  puff: number;
}

/** What a wall is made of inside. */
const STUFF: Record<SurfaceKind, [number, number, number]> = { concrete: [1.05, 0.98, 0.9], glass: [1, 0.98, 0.95], metal: [0.62, 0.6, 0.6], wood: [0.78, 0.56, 0.36], asphalt: [0.8, 0.8, 0.8] };

/** Takes the buildings of a map apart: every rocket tears a piece out of them, and after enough of them they come down. */
export class Structures {
  readonly group = new Group();
  onCue: ((cue: StructureCue, at: Vector3, size: number, surface?: SurfaceKind) => void) | null = null;
  /** Everybody inside these bounds is under the building now. `top` is the height of the heap. */
  onCrush: ((min: readonly number[], max: readonly number[], top: number, by: number) => void) | null = null;
  /** Something of the map that others keep track of is gone. */
  onGone: ((building: Building, top: number) => void) | null = null;
  onReset: (() => void) | null = null;
  /** Whose hits a building shrugs off: its own defenders cannot bring it down. */
  spared: ((building: number, by: number) => boolean) | null = null;
  buildings: Building[] = [];
  private hits: number[] = [];
  /** By the handle of the collider. */
  private owner = new Map<number, number>();
  private map: Object3D | null = null;
  private readonly lining: InstancedMesh;
  private readonly biteOf: InstancedBufferAttribute;
  private readonly stuffOf: InstancedBufferAttribute;
  private readonly stones: InstancedMesh[];
  private readonly stoneNext: number[];
  private readonly rods: InstancedMesh;
  private rodNext = 0;
  private readonly chunks: BufferGeometry[];
  private readonly inside: MeshStandardMaterial;
  private readonly heap: MeshStandardMaterial;
  private falling: Falling[] = [];
  private ledges: Ledge[] = [];
  private shed: Pick<Block, 'min' | 'max'>[] = [];
  private loose: Loose[] = [];
  /** Cracked, and about to go. */
  private failing: { ledge: Ledge; at: Vector3; by: number; wait: number }[] = [];
  private crumbling: Crumbling[] = [];
  private readonly bits: BufferGeometry[];
  /** A balcony breaks off: these bounds are gone from the map. */
  onShed: ((min: readonly number[], max: readonly number[], by: number) => void) | null = null;
  /** It lands: whoever is inside these bounds is under it. */
  onLand: ((min: readonly number[], max: readonly number[], by: number) => void) | null = null;
  private readonly heaps: Mesh[] = [];
  /** For putting everything back. */
  private cut = new Map<StaticBox, { center: Vector3; half: Vector3 }>();
  private lost: StaticBox[] = [];
  private added: RAPIER.Collider[] = [];
  private hidden: Object3D[] = [];
  private broken = false;
  /** Told when a building starts to go, with the hits that were taken out of it. */
  onFall: ((building: number, by: number, bites: { at: Vector3; normal: Vector3 }[]) => void) | null = null;
  private log: { building: number; at: Vector3; normal: Vector3 }[] = [];
  /** Corners of the map's triangles that were taken out of it, to put back. */
  private blanked: { index: BufferAttribute; t: number; was: [number, number, number] }[] = [];
  /** What has been cut out of the map so far. */
  private cuts: { min: readonly number[]; max: readonly number[] }[] = [];
  /** Milliseconds a step may look for loose parts. */
  static readonly LOOK = 5;
  /** Holes made so far. A rocket into one of them counts, but does not dig on until it comes out at the back. */
  private holes: { at: Vector3; r: number; normal: Vector3 }[] = [];
  /** Buildings that are falling, or so far gone that it is wise to leave. Kept until something changes. */
  dangers: Danger[] = [];
  /** Rocks have no side walls to show when the one beside them goes. */
  private walled = true;
  private readonly tint = new Color(1, 1, 1);
  /** Broken masonry in the colour of the place: brick is red all the way through. */
  private readonly skin: [MeshStandardMaterial, MeshStandardMaterial];

  constructor(private readonly physics: Physics, private readonly destruction: DestructionSystem, private readonly fx: Effects, private readonly mats: MaterialLibrary) {
    const { rubble } = mats;
    this.skin = [mats.concrete.clone(), rubble.clone()];
    this.inside = new MeshStandardMaterial({ map: rubble.map, roughness: 0.95, metalness: 0, flatShading: true, side: 1 });
    this.inside.userData.shaderPatch = liningPatch;
    const ball = new IcosahedronGeometry(1, 11);
    this.biteOf = new InstancedBufferAttribute(new Float32Array(MAX_BITES), 1);
    this.stuffOf = new InstancedBufferAttribute(new Float32Array(MAX_BITES * 3), 3);
    ball.setAttribute('bite', this.biteOf);
    ball.setAttribute('stuff', this.stuffOf);
    this.lining = new InstancedMesh(ball, this.inside, MAX_BITES);
    for (let i = 0; i < MAX_BITES; i++) this.lining.setMatrixAt(i, new Matrix4());
    this.lining.count = 0;
    this.lining.frustumCulled = false;
    this.lining.receiveShadow = true;

    this.heap = new MeshStandardMaterial({ map: rubble.map, normalMap: rubble.normalMap, roughness: 0.97, metalness: 0, vertexColors: true });
    const pieces = (w: number, h: number, d: number, n: number, seed: number): BufferGeometry[] =>
      voronoi(boxPoly(w, h, d), n, seed).map((p) => polysToGeometry([p], polyCentroid(p), { mode: 'metres', width: 1, height: 1 }, [[0.8, 0.77, 0.72]]));
    // Slabs of wall as thick as a wall, most of them fist to table sized.
    this.chunks = [...pieces(3.2, 2.6, 0.55, 9, 41), ...pieces(1.9, 1.5, 0.5, 9, 43)];
    this.bits = pieces(0.9, 0.7, 0.32, 8, 47);
    const shapes = [1, 4, 6].map((i) => this.unit(this.chunks[i] as BufferGeometry));
    this.stones = shapes.map((g) => this.pool(g, this.heap, STONES));
    this.stoneNext = shapes.map(() => 0);
    const bend = new CatmullRomCurve3([[0, 0, 0], [0.02, 0, 0.35], [0.1, -0.03, 0.62], [0.27, -0.13, 0.82]].map(([x, y, z]) => new Vector3(x, y, z)));
    this.rods = this.pool(new TubeGeometry(bend, 7, 0.011, 5), new MeshStandardMaterial({ color: '#5d3a28', roughness: 0.8, metalness: 0.45 }), RODS);
    this.group.add(this.lining, ...this.stones, this.rods);
  }

  materials(): Material[] { return [...this.skin, this.inside, this.heap, this.rods.material as Material]; }

  /** Longest side one metre. */
  private unit(source: BufferGeometry): BufferGeometry {
    const g = source.clone();
    g.clearGroups();
    g.computeBoundingBox();
    const s = g.boundingBox?.getSize(new Vector3()) ?? new Vector3(1, 1, 1);
    g.scale(1 / Math.max(s.x, s.y, s.z), 1 / Math.max(s.x, s.y, s.z), 1 / Math.max(s.x, s.y, s.z));
    return g;
  }

  private pool(g: BufferGeometry, m: Material, n: number): InstancedMesh {
    const mesh = new InstancedMesh(g, m, n);
    mesh.instanceMatrix.setUsage(DynamicDrawUsage);
    mesh.count = 0;
    mesh.frustumCulled = false;
    mesh.castShadow = mesh.receiveShadow = true;
    return mesh;
  }

  /** A new map: finds what stands on it. `frames` are buildings without walls. */
  enter(map: Object3D, frames: readonly Pick<Block, 'min' | 'max'>[] = [], out?: number, rubble = '#ffffff', walled = true): void {
    this.reset();
    this.walled = walled;
    this.tint.set(rubble);
    for (const m of [this.heap, ...this.skin]) m.color.copy(this.tint);
    this.map = map;
    carveMap(map);
    const all = [...this.physics.statics.values()];
    this.buildings = findBuildings(all.map((s): Block => {
      const { x: ex, y: ey, z: ez } = extent(s);
      const { center: c } = s;
      return { min: [c.x - ex, c.y - ey, c.z - ez], max: [c.x + ex, c.y + ey, c.z + ez], plain: !s.round && Math.abs(s.rotation.x) < 0.07 && Math.abs(s.rotation.z) < 0.07 && s.surface !== 'asphalt' };
    }), frames, out);
    this.ledges = this.findLedges(all);
    this.hits = this.buildings.map(() => 0);
    this.owner.clear();
    this.buildings.forEach((b, i) => { for (const k of b.blocks) this.owner.set((all[k] as StaticBox).collider.handle, i); });
  }

  /** How badly a building is damaged, 0 to 1, for whatever is at this collider. */
  damageOf(handle: number): number {
    const i = this.owner.get(handle);
    return i === undefined ? 0 : (this.hits[i] as number) / (this.buildings[i] as Building).limit;
  }

  /** The same for a building by its number. */
  gone(i: number): number { return (this.hits[i] as number) / (this.buildings[i] as Building).limit; }

  /** Which building this collider belongs to. */
  at(handle: number): number | undefined { return this.owner.get(handle); }

  /** A rocket has hit the map. Returns how far the building is gone, 0 to 1, or null when it was none. */
  rocket(at: Vector3, normal: Vector3, handle: number, by: number): number | null {
    let s = this.physics.statics.get(handle);
    if (!s || !this.map) return null;
    // The wall is hit in any case, and what sticks out of it near there breaks off.
    this.loosen(at, BITE * 0.75, 1, by, true);
    this.loosen(at, 4.6, 0.55, by);
    if (!this.physics.statics.has(handle)) return null;
    // A ledge, an awning or a railing goes with the wall behind it.
    const e = extent(s);
    if (Math.abs(normal.y) < 0.7 && Math.min(e.y, Math.max(e.x, e.z)) < 0.75) {
      for (const drop of [0, -0.9, 0.9]) {
        const wall = this.physics.raycast(at.clone().setY(at.y + drop).addScaledVector(normal, 0.1), normal.clone().negate(), 3, Layer.STATIC, new Set([handle]));
        const w = wall && this.physics.statics.get(wall.handle);
        if (!wall || !w || Math.abs(wall.normal.y) > 0.7 || volume(w) < volume(s) * 3 || w.half.y < 0.9) continue;
        [at, normal, handle, s] = [wall.point, wall.normal, wall.handle, w];
        break;
      }
    }
    const i = this.owner.get(handle);
    this.bite(at, normal, s);
    if (i === undefined) return null;
    this.log.push({ building: i, at: at.clone(), normal: normal.clone() });
    if (this.log.length > 240) this.log.shift();
    const b = this.buildings[i] as Building;
    if ((this.hits[i] as number) >= b.limit || this.spared?.(i, by)) return null;
    const n = this.hits[i] = (this.hits[i] as number) + 1;
    if (n >= b.limit) this.bringDown(i, by);
    else if (n >= b.limit * 0.55) this.warn(b, n / b.limit);
    this.judge();
    return n / b.limit;
  }

  /** Other blasts weaken a building without tearing much out of it. */
  weaken(at: Vector3, radius: number, amount: number, by: number): void {
    this.loosen(at, radius, 0.8, by);
    this.buildings.forEach((b, i) => {
      const n = this.hits[i] as number;
      if (n >= b.limit || this.spared?.(i, by)) return;
      const d = Math.hypot(...[at.x, at.y, at.z].map((v, k) => Math.max(0, (b.core.min[k] as number) - v, v - (b.core.max[k] as number))));
      if (d > radius) return;
      this.hits[i] = Math.min(b.limit, n + amount);
      if (this.hits[i] === b.limit) this.bringDown(i, by);
    });
    this.judge();
  }

  /** Who should be running from what. */
  private judge(): void {
    this.dangers = this.buildings.flatMap((b, i): Danger[] => {
      const falling = this.falling.some((f) => f.building === b);
      const how = (this.hits[i] as number) / b.limit;
      return falling || (how > 0.86 && how < 1) ? [{ min: b.core.min, max: b.core.max, falling }] : [];
    });
  }

  /** Holes at the height of a man, nearest to `near` first. */
  peepholes(near: Vector3, reach: number): Peephole[] {
    return this.holes.filter((h) => h.r > 0.9 && h.at.y < 2.9 && Math.abs(h.normal.y) < 0.5 && h.at.distanceTo(near) < reach).sort((a, b) => a.at.distanceTo(near) - b.at.distanceTo(near)).slice(0, 5);
  }

  /** Where a heap of rubble gives cover: a man's length apart along its open sides, a little way in. */
  static rubble(b: Building): Vector3[] {
    const { min, max } = b.core;
    const out: Vector3[] = [];
    for (const [side, on] of b.joined.entries()) {
      if (on) continue;
      const k = side < 2 ? 0 : 2;
      const o = k ? 0 : 2;
      const n = Math.max(1, Math.floor((max[o] - min[o]) / 3));
      for (let i = 0; i < n; i++) {
        const p = new Vector3().setComponent(k, side % 2 ? max[k] + 0.4 : min[k] - 0.4).setComponent(o, min[o] + ((i + 0.5) * (max[o] - min[o])) / n);
        out.push(p);
      }
    }
    return out;
  }

  // ------------------------------------------------------------------ holes

  private bite(at: Vector3, normal: Vector3, hit: StaticBox): void {
    const e = extent(hit);
    const flat = Math.abs(normal.y) > 0.7;
    // As large as the wall has room for: a post gets a notch, not a hole it could not stand with.
    const [a, b] = flat ? [e.x, e.z] : Math.abs(normal.x) > Math.abs(normal.z) ? [e.y, e.z] : [e.y, e.x];
    const r = Math.min(BITE * rand(0.88, 1.1), Math.min(a, b) * (hit.round ? 1.1 : 0.86));
    if (flat && at.y < 0.7) return;
    const middle = at.clone().addScaledVector(normal, flat ? r * 0.62 : -r * 0.2);
    this.broken = true;
    const again = this.holes.some((h) => h.at.distanceTo(at) < h.r * 0.95);
    if (r > 0.25 && !again) {
      this.holes.push({ at: middle.clone(), r, normal: normal.clone() });
      const near = [...this.physics.statics.values()].filter((s) => {
        const h = extent(s);
        const c = s.center;
        return Math.abs(c.x - middle.x) < h.x + r && Math.abs(c.y - middle.y) < h.y + r && Math.abs(c.z - middle.z) < h.z + r && c.y + h.y > 0.6;
      });
      // The largest matter most.
      near.sort((p, q) => (p === hit ? -1 : q === hit ? 1 : volume(q) - volume(p)));
      const boxes = near.slice(0, BOXES).map((s): CarveBox => {
        const o = this.cut.get(s) ?? s;
        const upright = Math.abs(s.rotation.x) < 0.07 && Math.abs(s.rotation.z) < 0.07;
        return { center: o.center.clone(), half: o.half.clone().multiply(new Vector3(s.round ? 0.8 : 1, 1, s.round ? 0.8 : 1)), yaw: upright ? 2 * Math.atan2(s.rotation.y, s.rotation.w) : 0 };
      });
      // What has been cut from a block before is not in its box any more, but its first shape is.
      const slot = addBite(middle, r, boxes);
      this.biteOf.setX(slot, slot);
      this.stuffOf.setXYZ(slot, ...this.stuff(hit.surface));
      this.biteOf.needsUpdate = this.stuffOf.needsUpdate = true;
      this.lining.count = Math.max(this.lining.count, slot + 1);
      if (!flat) for (const s of near) this.open(s, middle, r * 0.6);
      this.hideAround(middle, r);
      this.fx.marks.clearAround(middle, r * 1.15);
      if (hit.surface !== 'wood' && !flat && r > 1) this.reinforce(middle, normal, r);
      if (!flat && r > 0.8) this.crumble(middle.clone().addScaledVector(normal, r * 0.35).setY(middle.y + r * 0.8), normal, r * 0.7, hit.surface, 6 + Math.round(r * 4));
    }
    // From the mouth of the hole, not from the bottom of it.
    this.throwOut(again && !flat ? at.clone().addScaledVector(normal, 1.6) : at, normal, Math.max(r, 0.6), hit.surface);
    this.onCue?.('chunk', at, r / BITE, hit.surface);
  }

  private stuff(kind: SurfaceKind): [number, number, number] {
    const [r, g, b] = STUFF[kind];
    return kind === 'concrete' ? [r * this.tint.r, g * this.tint.g, b * this.tint.b] : [r, g, b];
  }

  /** Makes room for whoever flies into the hole. */
  private open(s: StaticBox, middle: Vector3, half: number): void { this.openBox(s, middle, new Vector3(half, half, half)); }

  private openBox(s: StaticBox, middle: Vector3, half: Vector3): void {
    if (s.round) return;
    const q = new Quaternion(s.rotation.x, s.rotation.y, s.rotation.z, s.rotation.w);
    const m = middle.clone().sub(s.center).applyQuaternion(q.clone().invert());
    const h = s.half;
    const lo = [m.x - half.x, m.y - half.y, m.z - half.z];
    const hi = [m.x + half.x, m.y + half.y, m.z + half.z];
    const H = [h.x, h.y, h.z];
    if ([0, 1, 2].some((k) => (lo[k] as number) >= (H[k] as number) - 0.02 || (hi[k] as number) <= -(H[k] as number) + 0.02)) return;
    // Up to six boxes are left around the hole: above and below the whole width, then the sides.
    const left: [number[], number[]][] = [];
    const min = [-h.x, -h.y, -h.z];
    const max = [h.x, h.y, h.z];
    for (const k of [1, 0, 2]) {
      if ((lo[k] as number) - (min[k] as number) > 0.12) { const top = [...max]; top[k] = lo[k] as number; left.push([[...min], top]); }
      if ((max[k] as number) - (hi[k] as number) > 0.12) { const foot = [...min]; foot[k] = hi[k] as number; left.push([foot, [...max]]); }
      min[k] = Math.max(min[k] as number, lo[k] as number);
      max[k] = Math.min(max[k] as number, hi[k] as number);
    }
    const i = this.owner.get(s.collider.handle);
    if (!left.length) { this.remove(s); return; }
    left.sort((p, o) => span(o) - span(p));
    const from = { center: s.center.clone(), half: h.clone() };
    left.forEach(([a, b], n) => {
      const c = new Vector3(...a.map((v, k) => (v + (b[k] as number)) / 2) as [number, number, number]).applyQuaternion(q).add(from.center);
      const g = new Vector3(...a.map((v, k) => ((b[k] as number) - v) / 2) as [number, number, number]);
      if (n === 0) {
        // The largest keeps its number: hooks and bullet holes stay where they are.
        if (!this.cut.has(s) && !this.added.includes(s.collider)) this.cut.set(s, from);
        s.collider.setHalfExtents(g);
        s.collider.setTranslation(c);
        s.center.copy(c);
        s.half.copy(g);
      } else {
        const made = this.physics.mark(this.physics.addStaticBox(c, g, s.surface, s.rotation), s.stuff);
        this.added.push(made);
        if (i !== undefined) this.owner.set(made.handle, i);
      }
    });
  }

  private remove(s: StaticBox): void {
    const made = this.added.indexOf(s.collider);
    if (made >= 0) this.added.splice(made, 1);
    else {
      const o = this.cut.get(s);
      if (o) { s.center.copy(o.center); s.half.copy(o.half); this.cut.delete(s); }
      this.lost.push(s);
    }
    this.physics.removeCollider(s.collider);
  }

  /** Signs and lamps that hung on what is gone. */
  private hideAround(at: Vector3, r: number): void {
    this.hide((p) => p.distanceTo(at) < r);
  }

  private hide(where: (p: Vector3) => boolean): void {
    const p = new Vector3();
    this.map?.children.forEach((o) => {
      if (!(o instanceof Mesh) || !o.visible || (o.position.x === 0 && o.position.z === 0) || !where(p.copy(o.position))) return;
      o.visible = false;
      this.hidden.push(o);
    });
  }

  /** Bent steel sticks out of the broken edge. */
  private reinforce(middle: Vector3, normal: Vector3, r: number): void {
    const across = new Vector3(-normal.z, 0, normal.x).normalize();
    const n = 5 + Math.floor(Math.random() * 4);
    for (let i = 0; i < n; i++) {
      const a = rand(0, 6.283);
      const out = across.clone().multiplyScalar(Math.cos(a)).setY(Math.sin(a));
      const at = middle.clone().addScaledVector(out, r * rand(0.88, 0.98)).addScaledVector(normal, r * rand(-0.35, 0.12));
      // Only where there is still a wall to come out of.
      const wall = this.physics.raycast(at.clone().addScaledVector(out, -r * 0.35), out, r * 0.9, SOLID);
      if (!wall || wall.tag.type !== 'static') continue;
      const way = out.clone().negate().addScaledVector(normal, rand(0.1, 0.8)).normalize();
      const q = new Quaternion().setFromUnitVectors(new Vector3(0, 0, 1), way).multiply(new Quaternion().setFromEuler(new Euler(0, 0, rand(0, 6.283))));
      const m = new Matrix4().compose(at, q, new Vector3().setScalar(rand(0.7, 1.35)));
      this.rods.setMatrixAt(this.rodNext, m);
      this.rodNext = (this.rodNext + 1) % RODS;
      this.rods.count = Math.min(RODS, Math.max(this.rods.count, this.rodNext));
    }
    this.rods.instanceMatrix.needsUpdate = true;
  }

  private throwOut(at: Vector3, normal: Vector3, r: number, surface: SurfaceKind): void {
    const { wood, splinter } = this.mats;
    const skin = surface === 'wood' ? [wood, splinter] : this.skin;
    const across = new Vector3(-normal.z, 0, normal.x);
    if (across.lengthSq() < 0.01) across.set(1, 0, 0);
    across.normalize();
    const up = new Vector3().crossVectors(across, normal);
    const n = Math.round(6 + 9 * Math.min(1, r / BITE));
    for (let i = 0; i < n; i++) {
      const g = this.chunks[Math.random() < r / BITE * 0.65 ? Math.floor(Math.random() * 9) : 9 + Math.floor(Math.random() * (this.chunks.length - 9))] as BufferGeometry;
      const spot = at.clone().addScaledVector(normal, rand(0.7, 1.5)).addScaledVector(across, rand(-0.7, 0.7) * r).addScaledVector(up, rand(-0.6, 0.7) * r);
      const v = normal.clone().multiplyScalar(rand(3.5, 11)).addScaledVector(across, rand(-4, 4)).add(new Vector3(0, rand(0, 5.5), 0));
      this.destruction.throwPiece(g, skin, spot, new Quaternion().setFromEuler(new Euler(rand(0, 6), rand(0, 6), rand(0, 6))), v);
    }
    // What has fallen straight down stays there.
    for (let i = 0; i < 9 * Math.min(1, r / 1.4); i++) {
      const from = at.clone().addScaledVector(normal, rand(0.5, 2.6)).addScaledVector(across, rand(-1, 1) * r);
      const g = this.physics.raycast(from, new Vector3(0, -1, 0), 60, SOLID);
      if (g && g.tag.type === 'static' && g.normal.y > 0.7) this.stone(g.point, rand(0.18, 0.62), 0.25);
    }
    this.fx.breach(at, normal, r, surface === 'wood');
  }

  private stone(at: Vector3, size: number, sink: number, hidden = false): { shape: number; slot: number; matrix: Matrix4 } {
    const shape = Math.floor(Math.random() * this.stones.length);
    const pool = this.stones[shape] as InstancedMesh;
    const slot = this.stoneNext[shape] as number;
    this.stoneNext[shape] = (slot + 1) % STONES;
    const matrix = new Matrix4().compose(at.clone().setY(at.y + size * (0.2 - sink * 0.4)), new Quaternion().setFromEuler(new Euler(rand(0, 6), rand(0, 6), rand(0, 6))), new Vector3(size * rand(0.8, 1.2), size * rand(0.8, 1.1), size));
    pool.setMatrixAt(slot, hidden ? new Matrix4().makeScale(0, 0, 0) : matrix);
    pool.setColorAt(slot, new Color().setScalar(rand(0.72, 1.1)));
    pool.count = Math.max(pool.count, slot + 1);
    pool.instanceMatrix.needsUpdate = true;
    if (pool.instanceColor) pool.instanceColor.needsUpdate = true;
    return { shape, slot, matrix };
  }

  // ------------------------------------------------------------------ balconies and awnings

  /** Thin slabs that stick out of a wall with room below. */
  private findLedges(all: StaticBox[]): Ledge[] {
    return all.flatMap((s): Ledge[] => {
      const { half: h, center: c, rotation: q } = s;
      const run = h.x > h.z ? 0 : 2;
      const [deep, long] = [Math.min(h.x, h.z), Math.max(h.x, h.z)];
      // Metal ones are footbridges and platforms: people have to be able to use those.
      if (s.round || s.surface === 'metal' || s.surface === 'asphalt' || Math.abs(q.x) + Math.abs(q.y) + Math.abs(q.z) > 0.02) return [];
      if (c.y - h.y < 2.1 || h.y > 0.3 || deep < 0.3 || deep > 1.3 || long > 18) return [];
      const under = this.physics.raycast(new Vector3(c.x, c.y - h.y - 0.05, c.z), new Vector3(0, -1, 0), 60, Layer.STATIC);
      if (!under || under.distance < 1.9) return [];
      return [{ solid: s, run, balcony: long < 2.6 }];
    });
  }

  /** Those within `reach` of a blast crack, and some of them go: at once, or after hanging on for a moment. */
  private loosen(at: Vector3, reach: number, chance: number, by: number, now = false): void {
    for (const ledge of this.ledges) {
      const { center: c, half: h } = ledge.solid;
      const d = Math.hypot(Math.max(0, Math.abs(at.x - c.x) - h.x), Math.max(0, Math.abs(at.y - c.y) - h.y - (at.y > c.y && ledge.balcony ? 1 : 0)), Math.max(0, Math.abs(at.z - c.z) - h.z));
      if (d > reach || this.failing.some((f) => f.ledge === ledge) || Math.random() > chance) continue;
      this.failing.push({ ledge, at: at.clone(), by, wait: now ? 0.05 : rand(0.25, 1.9) });
    }
  }

  private breakOff(ledge: Ledge, at: Vector3, by: number): void {
    const { solid: s, run } = ledge;
    if (this.shed.length >= SHED || !this.physics.statics.has(s.collider.handle)) return;
    const { center: c, half: h } = s;
    const min: [number, number, number] = [c.x - h.x, c.y - h.y - 0.3, c.z - h.z];
    const max: [number, number, number] = [c.x + h.x, c.y + h.y + (ledge.balcony ? 1.3 : 0.16), c.z + h.z];
    const o = run === 0 ? 2 : 0;
    // Which side is the wall on?
    const inside = (sign: number): boolean => {
      const p = c.clone().setY(c.y + h.y + 0.5);
      return !!this.physics.raycast(p, new Vector3().setComponent(o, sign), h.getComponent(o) + 0.5, Layer.STATIC, new Set([s.collider.handle]));
    };
    const wall = inside(1) ? 1 : inside(-1) ? -1 : 0;
    if (wall > 0) max[o] -= 0.03; else if (wall < 0) min[o] += 0.03;
    // What hangs over its open edges goes too.
    if (wall >= 0) min[o] -= 0.16;
    if (wall <= 0) max[o] += 0.16;
    if (h.getComponent(run) > LENGTH * 1.4) {
      const mid = clamp(at.getComponent(run), min[run] + LENGTH, max[run] - LENGTH);
      min[run] = Math.max(min[run], mid - LENGTH * rand(0.8, 1));
      max[run] = Math.min(max[run], mid + LENGTH * rand(0.8, 1));
      // Nothing narrow is left standing on its own.
      if (min[run] - (c.getComponent(run) - h.getComponent(run)) < 1) min[run] = c.getComponent(run) - h.getComponent(run);
      if (c.getComponent(run) + h.getComponent(run) - max[run] < 1) max[run] = c.getComponent(run) + h.getComponent(run);
    } else { min[run] -= 0.12; max[run] += 0.12; }
    const box = { min, max };
    this.broken = true;
    const mid = new Vector3((min[0] + max[0]) / 2, c.y, (min[2] + max[2]) / 2);
    const under = this.physics.raycast(mid.clone().setY(c.y - h.y - 0.05), new Vector3(0, -1, 0), 60, Layer.STATIC);
    const parts = this.takeOut({ ...box, core: box }, max[1]);
    addFallen(min, max);
    this.cuts.push(box);
    this.shed.push(box);
    this.openBox(s, mid, new Vector3((max[0] - min[0]) / 2 + 0.01, 3, (max[2] - min[2]) / 2 + 0.01));
    // It folds down along the wall, hanging on by its steel for a moment.
    const pivot = mid.clone().setY(c.y - h.y).setComponent(o, wall > 0 ? max[o] : min[o]);
    const out = new Vector3().setComponent(o, wall > 0 ? -1 : 1);
    this.loose.push({ mesh: parts.map((p) => p.mesh), box, pivot, axis: new Vector3(0, 1, 0).cross(out), t: 0, drop: under?.distance ?? 8, spin: rand(1.1, 2.3), by, surface: s.surface });
    this.hide((p) => [p.x, p.y, p.z].every((v, k) => v > (min[k] as number) - 0.15 && v < (max[k] as number) + 0.15));
    const normal = out.clone();
    if (wall && s.surface !== 'wood') this.stubs(pivot.clone().setY(c.y), out, (max[run] - min[run]) / 2);
    this.crumble(pivot.clone().addScaledVector(out, 0.12), normal, (max[run] - min[run]) / 2, s.surface, 7);
    this.fx.breach(pivot.clone().addScaledVector(out, 0.3), normal, 0.8, s.surface === 'wood');
    this.onShed?.(min, max, by);
    this.onCue?.('ledge', mid, 0.5, s.surface);
    this.fx.marks.clearAround(mid, 1.2);
  }

  /** The bars it hung on. */
  private stubs(at: Vector3, out: Vector3, wide: number): void {
    const across = new Vector3(-out.z, 0, out.x);
    for (let i = 0; i < 6; i++) {
      const way = out.clone().add(new Vector3(0, rand(-1.4, 0.1), 0)).normalize();
      const q = new Quaternion().setFromUnitVectors(new Vector3(0, 0, 1), way);
      this.rods.setMatrixAt(this.rodNext, new Matrix4().compose(at.clone().addScaledVector(across, rand(-0.9, 0.9) * wide), q, new Vector3().setScalar(rand(0.35, 0.8))));
      this.rodNext = (this.rodNext + 1) % RODS;
      this.rods.count = Math.min(RODS, Math.max(this.rods.count, this.rodNext));
    }
    this.rods.instanceMatrix.needsUpdate = true;
  }

  private crumble(at: Vector3, normal: Vector3, wide: number, surface: SurfaceKind, left: number): void {
    if (this.crumbling.length > 11) this.crumbling.shift();
    this.crumbling.push({ at, normal: normal.clone(), across: new Vector3(-normal.z, 0, normal.x), wide, left, next: 0.35, surface });
  }

  /** Bits that let go of the broken edges, and balconies on their way down. */
  private pieces(dt: number): void {
    for (const f of this.failing) {
      if (f.wait > 0.4 && Math.random() < dt * 9) {
        const { center: c, half: h } = f.ledge.solid;
        this.fx.crumb(new Vector3(c.x + rand(-1, 1) * h.x, c.y - h.y, c.z + rand(-1, 1) * h.z), f.ledge.solid.surface === 'wood');
      }
      if ((f.wait -= dt) <= 0) this.breakOff(f.ledge, f.at, f.by);
    }
    this.failing = this.failing.filter((f) => f.wait > 0);
    for (const c of this.crumbling) {
      if ((c.next -= dt) > 0) continue;
      c.next = rand(0.08, 0.95);
      c.left--;
      const at = c.at.clone().addScaledVector(c.across, rand(-1, 1) * c.wide).addScaledVector(c.normal, rand(0.05, 0.3));
      this.fx.crumb(at, c.surface === 'wood');
      if (Math.random() < 0.5) {
        const skin = c.surface === 'wood' ? [this.mats.wood, this.mats.splinter] : this.skin;
        this.destruction.throwPiece(this.bits[Math.floor(Math.random() * this.bits.length)] as BufferGeometry, skin, at, new Quaternion().setFromEuler(new Euler(rand(0, 6), rand(0, 6), rand(0, 6))), c.normal.clone().multiplyScalar(rand(0.2, 1.3)));
      }
    }
    this.crumbling = this.crumbling.filter((c) => c.left > 0);
    for (const l of this.loose) {
      l.t += dt;
      if (this.fallen(l) < l.drop) continue;
      for (const m of l.mesh) this.discard(m);
      l.mesh = [];
      this.land(l);
    }
    this.loose = this.loose.filter((l) => l.mesh.length);
  }

  /** How far it has come down. At first it only tips. */
  private fallen(l: Loose): number { return 0.5 * 9.8 * Math.max(0, l.t - 0.28) ** 2; }

  private tilt(): void {
    const q = new Quaternion();
    const m = new Matrix4();
    for (const l of this.loose) {
      const angle = Math.min(1.9, 0.5 * l.spin * 3 * l.t * l.t);
      q.setFromAxisAngle(l.axis, angle);
      m.makeRotationFromQuaternion(q).setPosition(l.pivot.x, l.pivot.y - this.fallen(l), l.pivot.z);
      m.multiply(new Matrix4().makeTranslation(-l.pivot.x + 1e-3, -l.pivot.y, -l.pivot.z + 1e-3));
      for (const mesh of l.mesh) { mesh.matrix.copy(m); mesh.matrixWorldNeedsUpdate = true; }
    }
  }

  private land(l: Loose): void {
    const { min, max } = l.box;
    const y = l.pivot.y - l.drop;
    const at = new Vector3((min[0] + max[0]) / 2, y + 0.3, (min[2] + max[2]) / 2);
    const wood = l.surface === 'wood';
    const skin = wood ? [this.mats.wood, this.mats.splinter] : this.skin;
    const n = Math.round(clamp((max[0] - min[0]) * (max[2] - min[2]) * 1.5, 5, 11));
    const somewhere = (): Vector3 => new Vector3(rand(min[0], max[0]), y, rand(min[2], max[2]));
    for (let i = 0; i < n; i++) {
      const set = i < 3 && !wood ? this.chunks : this.bits;
      const p = somewhere().setY(y + rand(0.3, 0.8));
      const v = p.clone().sub(at).setY(0).multiplyScalar(rand(0.8, 2)).setY(rand(0.5, 3));
      this.destruction.throwPiece(set[Math.floor(Math.random() * set.length)] as BufferGeometry, skin, p, new Quaternion().setFromEuler(new Euler(rand(0, 6), rand(0, 6), rand(0, 6))), v);
    }
    if (!wood) for (let i = 0; i < 14; i++) this.stone(somewhere(), rand(0.14, 0.5), 0.3);
    this.fx.breach(at, new Vector3(0, 1, 0), 0.9, wood);
    this.onLand?.(min, max, l.by);
    this.onCue?.('chunk', at, 0.5, l.surface);
  }

  // ------------------------------------------------------------------ the end of a building

  private warn(b: Building, how: number): void {
    const { min, max } = b.core;
    const mid = new Vector3((min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2);
    this.fx.sift(min, max, Math.round(5 + how * 14));
    this.onCue?.(how > 0.8 ? 'groan' : 'crack', mid, how);
  }

  /** Brings a building down now. */
  fell(i: number, by: number): void {
    if (this.buildings[i] && (this.hits[i] as number) < (this.buildings[i] as Building).limit) this.bringDown(i, by);
  }

  /** Puts the map back to just before these fell: whole, but for the holes they had. */
  rewind(falls: readonly { building: number; bites: readonly { at: Vector3; normal: Vector3 }[] }[]): void {
    this.reset();
    for (const f of falls) {
      const b = this.buildings[f.building];
      if (!b) continue;
      for (const { at, normal } of f.bites.slice(0, -1)) {
        const hit = this.physics.raycast(at.clone().addScaledVector(normal, 0.4), normal.clone().negate(), 1.6, Layer.STATIC);
        const s = hit && this.physics.statics.get(hit.handle);
        if (hit && s && this.owner.get(hit.handle) === f.building) this.bite(hit.point, hit.normal, s);
      }
      this.hits[f.building] = b.limit - 1;
    }
  }

  private bringDown(i: number, by: number): void {
    const b = this.buildings[i] as Building;
    this.hits[i] = b.limit;
    this.broken = true;
    this.onFall?.(i, by, this.log.filter((l) => l.building === i));
    const { min, max } = b.core;
    const height = max[1] - Math.max(0, min[1]);
    const { mound, top } = this.moundFor(b, height);
    const stones: Falling['stones'] = [];
    const [w, d] = [max[0] - min[0], max[2] - min[2]];
    const n = Math.min(420, Math.round(40 + w * d * 1.1));
    for (let k = 0; k < n; k++) {
      const [x, z] = [rand(min[0] - 1.2 * +!b.joined[0], max[0] + 1.2 * +!b.joined[1]), rand(min[2] - 1.2 * +!b.joined[2], max[2] + 1.2 * +!b.joined[3])];
      stones.push(this.stone(new Vector3(x, this.heapHeight(b, height, x, z) + Math.max(0, min[1]), z), rand(0.35, 1) ** 1.5 * 2.3, 0.6, true));
    }
    const time = Math.sqrt((2 * (height + 4)) / FALL) + 0.45;
    this.falling.push({ building: b, search: this.search(b), t: -WARN, time, height, parts: [], mound, moundTop: top, stones, by, gone: false, crushed: false, settled: false, puff: 0 });
    this.fx.sift(min, max, 26);
    this.onCue?.('groan', new Vector3((min[0] + max[0]) / 2, height / 2, (min[2] + max[2]) / 2), 1);
  }

  /** Height of the heap above the ground at a point, highest in the middle. */
  private heapHeight(b: Building, height: number, x: number, z: number): number {
    const { min, max } = b.core;
    const top = clamp(height * 0.17, 1.1, 4.2);
    const edge = Math.min((b.joined[0] ? 9 : x - min[0] + 1.2), (b.joined[1] ? 9 : max[0] + 1.2 - x), (b.joined[2] ? 9 : z - min[2] + 1.2), (b.joined[3] ? 9 : max[2] + 1.2 - z));
    const slope = smoothstep(0, Math.min(4.5, (max[0] - min[0]) * 0.45, (max[2] - min[2]) * 0.45) + 0.8, Math.max(0, edge));
    const lumps = 0.5 + 0.28 * Math.sin(x * 1.3 + z * 0.7) * Math.sin(z * 1.1 - x * 0.4) + 0.22 * Math.sin(x * 3.1 + 2) * Math.sin(z * 2.7);
    return top * slope * (0.62 + 0.38 * lumps) + 0.05;
  }

  private moundFor(b: Building, height: number): { mound: Mesh; top: number } {
    const { min, max } = b.core;
    const base = Math.max(0, min[1]);
    const lo = [min[0] - (b.joined[0] ? 0 : 1.2), min[2] - (b.joined[2] ? 0 : 1.2)] as const;
    const hi = [max[0] + (b.joined[1] ? 0 : 1.2), max[2] + (b.joined[3] ? 0 : 1.2)] as const;
    const [w, d] = [hi[0] - lo[0], hi[1] - lo[1]];
    const g = new PlaneGeometry(w, d, Math.min(40, Math.ceil(w / 0.55)), Math.min(40, Math.ceil(d / 0.55))).rotateX(-Math.PI / 2);
    const p = g.getAttribute('position') as BufferAttribute;
    const uv = g.getAttribute('uv') as BufferAttribute;
    const color = new Float32Array(p.count * 3);
    const [cx, cz] = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2];
    let top = 0;
    for (let i = 0; i < p.count; i++) {
      const [x, z] = [p.getX(i) + cx, p.getZ(i) + cz];
      const y = this.heapHeight(b, height, x, z) + rand(-0.09, 0.09);
      top = Math.max(top, y);
      p.setY(i, y);
      uv.setXY(i, x * 0.45, z * 0.45);
      color.fill(rand(0.62, 0.92), i * 3, i * 3 + 3);
    }
    g.setAttribute('color', new BufferAttribute(color, 3));
    g.computeVertexNormals();
    const mound = new Mesh(g, this.heap);
    // Never exactly in the middle of the map: that place is kept for what can be cut.
    mound.position.set(cx + 1e-4, base, cz + 1e-4);
    mound.scale.y = 0.01;
    mound.receiveShadow = mound.castShadow = true;
    mound.visible = false;
    this.group.add(mound);
    this.heaps.push(mound);
    return { mound, top: base + top };
  }

  /** The last moment before it goes: takes it off the map and puts what falls in its place. */
  private letGo(f: Falling): void {
    const b = f.building;
    f.gone = true;
    const found = this.look(f.search, Infinity);
    const extra = new Map(f.search.meshes.map((m, k) => [m, found?.triangles[k] ?? []]));
    f.parts = this.takeOut(b, f.height, extra);
    for (const [m, list] of extra) this.blank(m.geometry as BufferGeometry, list);
    addFallen(b.min, b.max);
    this.cuts.push({ min: b.min, max: b.max });
    for (const k of found?.solids ?? []) {
      const s = f.search.solids[k] as StaticBox;
      if (this.physics.statics.has(s.collider.handle)) this.remove(s);
    }
    if (this.walled) this.partyWalls(b);
    const i = this.buildings.indexOf(b);
    for (const s of [...this.physics.statics.values()]) {
      const h = s.collider.handle;
      if (this.owner.get(h) === i) this.remove(s);
    }
    this.hide((p) => [p.x, p.y, p.z].every((v, k) => v > (b.min[k] as number) - 0.2 && v < (b.max[k] as number) + 0.2));
    this.destruction.crush(b.min, b.max, f.by);
    f.mound.visible = true;
    this.onCue?.('collapse', new Vector3((b.min[0] + b.max[0]) / 2, Math.min(f.height / 2, 6), (b.min[2] + b.max[2]) / 2), clamp(f.height / 16, 0.5, 2.5));
    this.fx.sift(b.core.min, b.core.max, 30);
  }

  /** Everything of the map that can be cut and comes within `room` of a box. */
  private meshesIn(min: readonly number[], max: readonly number[], room = 0): Mesh[] {
    const meshes: Mesh[] = [];
    this.map?.updateMatrixWorld();
    this.map?.traverseVisible((o) => {
      if (!(o instanceof Mesh) || o instanceof InstancedMesh || Array.isArray(o.material)) return;
      const m = o.material as Material;
      const at = o.matrixWorld.elements;
      if (m.colorWrite === false || !m.userData.carve || at[12] !== 0 || at[13] !== 0 || at[14] !== 0) return;
      const g = o.geometry as BufferGeometry;
      if (!g.boundingBox) g.computeBoundingBox();
      const box = g.boundingBox;
      if (!box || box.min.x > (max[0] as number) + room || box.max.x < (min[0] as number) - room || box.min.y > (max[1] as number) + room * 4 || box.max.y < (min[1] as number) || box.min.z > (max[2] as number) + room || box.max.z < (min[2] as number) - room) return;
      meshes.push(o);
    });
    return meshes;
  }

  /** Starts to look for what would be left in the air without this building. */
  private search(b: Building): Falling['search'] {
    const i = this.buildings.indexOf(b);
    const meshes = this.meshesIn(b.min, b.max, 7);
    const solids = [...this.physics.statics.values()].filter((s) => this.owner.get(s.collider.handle) !== i);
    const turn = new Quaternion();
    const p = new Vector3();
    const run = findHanging(
      meshes.map((m) => {
        const g = m.geometry as BufferGeometry;
        const { array, itemSize, count } = g.getAttribute('position') as BufferAttribute;
        return { array, stride: itemSize, index: g.index?.array ?? null, count: g.index?.count ?? count };
      }), b, this.cuts,
      solids.map((s): Solid => {
        const e = extent(s);
        const { center: c, half: h } = s;
        const other = this.owner.get(s.collider.handle);
        const min = [c.x - e.x, c.y - e.y, c.z - e.z];
        const max = [c.x + e.x, c.y + e.y, c.z + e.z];
        return {
          min, max,
          stands: (other !== undefined && (this.hits[other] as number) < (this.buildings[other] as Building).limit) || (min[1] as number) < 0.5 || [0, 2].some((k) => (min[k] as number) < (b.min[k] as number) - 7 || (max[k] as number) > (b.max[k] as number) + 7),
          near: (x, y, z) => {
            p.set(x, y, z).sub(c).applyQuaternion(turn.copy(s.rotation as Quaternion).invert());
            return Math.abs(p.x) < h.x + 0.1 && Math.abs(p.y) < h.y + 0.1 && Math.abs(p.z) < h.z + 0.1;
          },
        };
      }),
    );
    return { meshes, solids, run, found: null };
  }

  /** Goes on looking for so many milliseconds. */
  private look(s: Falling['search'], time: number): Hanging | null {
    const end = performance.now() + time;
    while (!s.found && performance.now() < end) {
      const step = s.run.next();
      if (step.done) s.found = step.value;
    }
    return s.found;
  }

  /** Takes single triangles out of the map. */
  private blank(g: BufferGeometry, list: readonly number[]): void {
    if (!list.length) return;
    if (!g.index) g.setIndex(new BufferAttribute(Uint32Array.from({ length: g.getAttribute('position').count }, (_, k) => k), 1));
    const index = g.index as BufferAttribute;
    for (const t of list) {
      const was: [number, number, number] = [index.array[t] as number, index.array[t + 1] as number, index.array[t + 2] as number];
      this.blanked.push({ index, t, was });
      index.array.set([was[0], was[0], was[0]], t);
    }
    index.needsUpdate = true;
  }

  /** Every triangle of the map that belongs to the building, in four stacks that go down on their own. They share the corners with the map, so this costs next to no memory. */
  private takeOut(b: Pick<Building, 'min' | 'max' | 'core'>, height: number, extra = new Map<Mesh, number[]>()): Falling['parts'] {
    const parts: Falling['parts'] = [];
    const { min, max } = b;
    const [mx, mz] = [(b.core.min[0] + b.core.max[0]) / 2, (b.core.min[2] + b.core.max[2]) / 2];
    // Balconies that came off before are not up there any more.
    const gone = this.shed.filter((s) => s !== b);
    const meshes = new Set([...this.meshesIn(min, max), ...[...extra.keys()].filter((m) => extra.get(m)?.length)]);
    const lags = [0, 1, 2, 3].map(() => ({ lag: rand(0, 0.38), lean: [rand(-0.05, 0.05), rand(-0.05, 0.05)] as [number, number] }));
    for (const mesh of meshes) {
      const g = mesh.geometry as BufferGeometry;
      const p = g.getAttribute('position');
      const { array, itemSize } = p as BufferAttribute;
      const index = g.index?.array;
      const total = index ? index.length : p.count;
      const lists: number[][] = [[], [], [], []];
      const more = new Set(extra.get(mesh));
      for (let t = 0; t < total; t += 3) {
        const [i0, i1, i2] = index ? [index[t] as number, index[t + 1] as number, index[t + 2] as number] : [t, t + 1, t + 2];
        const x = ((array[i0 * itemSize] as number) + (array[i1 * itemSize] as number) + (array[i2 * itemSize] as number)) / 3;
        const also = more.size > 0 && more.has(t);
        if (!also && (x < min[0] || x > max[0])) continue;
        const z = ((array[i0 * itemSize + 2] as number) + (array[i1 * itemSize + 2] as number) + (array[i2 * itemSize + 2] as number)) / 3;
        if (!also && (z < min[2] || z > max[2])) continue;
        const y = ((array[i0 * itemSize + 1] as number) + (array[i1 * itemSize + 1] as number) + (array[i2 * itemSize + 1] as number)) / 3;
        if (!also && (y < min[1] || y > max[1])) continue;
        if (gone.some((s) => x > s.min[0] && x < s.max[0] && y > s.min[1] && y < s.max[1] && z > s.min[2] && z < s.max[2])) continue;
        lists[(x > mx ? 1 : 0) + (z > mz ? 2 : 0)]?.push(i0, i1, i2);
      }
      lists.forEach((list, k) => {
        if (!list.length) return;
        const piece = new BufferGeometry();
        for (const [name, a] of Object.entries(g.attributes)) piece.setAttribute(name, a);
        piece.setIndex(list);
        piece.boundingSphere = new Sphere(new Vector3(mx, height / 2, mz), Math.hypot(max[0] - min[0], max[1] - min[1], max[2] - min[2]));
        const m = new Mesh(piece, mesh.material as Material);
        m.castShadow = mesh.castShadow;
        m.receiveShadow = true;
        m.matrixAutoUpdate = false;
        this.group.add(m);
        const { lag, lean } = lags[k] as (typeof lags)[number];
        parts.push({ mesh: m, lag, lean });
      });
    }
    return parts;
  }

  /** Where a neighbour leaned on it, its bare side wall comes to light. */
  private partyWalls(b: Building): void {
    const { min, max } = b.core;
    b.joined.forEach((on, side) => {
      if (!on) return;
      const k = side < 2 ? 0 : 2;
      const o = k === 0 ? 2 : 0;
      const face = (side % 2 ? max[k] : min[k]) + (side % 2 ? -0.035 : 0.035);
      this.buildings.forEach((n, i) => {
        if (n === b || (this.hits[i] as number) >= n.limit) return;
        const c = n.core;
        if (Math.abs((side % 2 ? c.min[k] : c.max[k]) - (side % 2 ? max[k] : min[k])) > 0.7) return;
        const [lo, hi] = [Math.max(c.min[o], min[o]), Math.min(c.max[o], max[o])];
        const h = c.max[1];
        if (hi - lo < 0.5) return;
        const at = (s: number, y: number): [number, number, number] => (k === 0 ? [face, y, s] : [s, y, face]);
        const inward = side % 2 ? -1 : 1;
        const corner = [at(lo, 0), at(hi, 0), at(hi, h), at(lo, 0), at(hi, h), at(lo, h)];
        // Turned to be seen from where the building was.
        if ((k === 0) === (inward > 0)) for (const t of [0, 3]) [corner[t + 1], corner[t + 2]] = [corner[t + 2] as [number, number, number], corner[t + 1] as [number, number, number]];
        const g = new BufferGeometry();
        g.setAttribute('position', new BufferAttribute(new Float32Array(corner.flat()), 3));
        g.computeVertexNormals();
        g.setAttribute('uv', new BufferAttribute(new Float32Array(corner.flatMap(([x, y, z]) => [(k === 0 ? z : x) * 0.35, y * 0.35])), 2));
        g.setAttribute('color', new BufferAttribute(new Float32Array(18).fill(0.66), 3));
        const wall = new Mesh(g, this.bare);
        wall.receiveShadow = true;
        this.group.add(wall);
        this.heaps.push(wall);
      });
    });
  }

  private get bare(): Material { return this.raw ??= this.rawWall(); }
  private raw: MeshStandardMaterial | null = null;
  private rawWall(): MeshStandardMaterial {
    const m = this.mats.concrete.clone();
    m.userData = { carve: true };
    (m as { defines?: Record<string, unknown> }).defines = { ...(m as { defines?: Record<string, unknown> }).defines, CARVE: '' };
    this.onMaterial?.(m);
    return m;
  }
  /** A material has been made that the engine has to know. */
  onMaterial: ((m: Material) => void) | null = null;

  /** Compiles what a collapse needs before there is one. */
  warm(): void { void this.bare; }

  fixedUpdate(dt: number): void {
    this.pieces(dt);
    for (const f of this.falling) {
      f.t += dt;
      if (f.t < 0) {
        this.look(f.search, Structures.LOOK);
        f.puff += dt * 26;
        for (; f.puff > 1; f.puff--) this.fx.sift(f.building.core.min, f.building.core.max, 1);
        continue;
      }
      if (!f.gone) this.letGo(f);
      const { min, max } = f.building.core;
      const q = clamp(f.t / f.time, 0, 1);
      if (f.t < f.time + 0.4) {
        f.puff += dt * 105;
        for (; f.puff > 1; f.puff--) this.fx.collapseDust(min, max, f.height * (1 - q * q), q, f.building.joined);
      }
      if (q > 0.5 && !f.crushed) {
        f.crushed = true;
        const { building: b } = f;
        this.solidHeap(f);
        this.onCrush?.(b.min, b.max, f.moundTop, f.by);
        this.onGone?.(b, f.moundTop);
      }
      if (q >= 1 && !f.settled) {
        f.settled = true;
        this.fx.collapseEnd(min, max, f.building.joined);
        this.onCue?.('settle', new Vector3((min[0] + max[0]) / 2, 1, (min[2] + max[2]) / 2), clamp(f.height / 16, 0.5, 2.5));
        for (const p of f.parts) this.discard(p.mesh);
        f.parts = [];
      }
    }
    if (this.falling.some((f) => f.settled)) {
      this.falling = this.falling.filter((f) => !f.settled);
      this.judge();
    }
  }

  /** Steps a fighter can walk up, in place of the heap. */
  private solidHeap(f: Falling): void {
    const { building: b, height } = f;
    const { min, max } = b.core;
    const base = Math.max(0, min[1]);
    const top = clamp(height * 0.17, 1.1, 4.2) * 0.8;
    const steps = Math.max(2, Math.ceil(top / 0.42));
    const run = Math.min(4.5, (max[0] - min[0]) * 0.45, (max[2] - min[2]) * 0.45) + 0.8;
    for (let k = 0; k < steps; k++) {
      const y = (top * (k + 1)) / steps;
      // Where the slope of the heap reaches this height.
      const away = run * (0.18 + 0.62 * ((k + 0.5) / steps)) - 1.2;
      const lo = [min[0] + (b.joined[0] ? 0 : away), min[2] + (b.joined[2] ? 0 : away)] as const;
      const hi = [max[0] - (b.joined[1] ? 0 : away), max[2] - (b.joined[3] ? 0 : away)] as const;
      if (hi[0] - lo[0] < 0.6 || hi[1] - lo[1] < 0.6) break;
      this.added.push(this.physics.addStaticBox({ x: (lo[0] + hi[0]) / 2, y: base + y - top / steps / 2, z: (lo[1] + hi[1]) / 2 }, { x: (hi[0] - lo[0]) / 2, y: top / steps / 2, z: (hi[1] - lo[1]) / 2 }, 'concrete'));
    }
  }

  render(): void {
    this.tilt();
    for (const f of this.falling) {
      if (!f.gone) continue;
      for (const p of f.parts) {
        const t = Math.max(0, f.t - p.lag);
        const drop = 0.5 * FALL * t * t;
        const m = p.mesh.matrix;
        const k = smoothstep(0, f.time, t);
        // It leans from the ground up and goes straight down, so it stays where the ragged holes in it are.
        m.set(1, p.lean[0] * k, 0, 0, 0, 1, 0, -Math.max(drop, 0.001), 0, p.lean[1] * k, 1, 0, 0, 0, 0, 1);
        p.mesh.matrixWorldNeedsUpdate = true;
        p.mesh.visible = drop < f.height + 9;
      }
      const grown = smoothstep(0.35, 0.95, f.t / f.time);
      f.mound.scale.y = Math.max(0.01, grown);
      const seen = Math.floor(grown * f.stones.length);
      for (let i = 0; i < f.stones.length && f.stones.length; i++) {
        const s = f.stones[i] as Falling['stones'][number];
        if (i > seen) break;
        (this.stones[s.shape] as InstancedMesh).setMatrixAt(s.slot, s.matrix);
        (this.stones[s.shape] as InstancedMesh).instanceMatrix.needsUpdate = true;
      }
      f.stones.splice(0, seen);
    }
  }

  private discard(m: Mesh): void {
    m.removeFromParent();
    const g = m.geometry as BufferGeometry;
    // The corners belong to the map.
    for (const name of Object.keys(g.attributes)) g.deleteAttribute(name);
    g.dispose();
  }

  /** Puts every building back up. */
  reset(): void {
    for (const f of this.falling) for (const p of f.parts) this.discard(p.mesh);
    for (const l of this.loose) for (const m of l.mesh) this.discard(m);
    this.falling = [];
    this.dangers = [];
    this.loose = [];
    this.failing = [];
    this.crumbling = [];
    this.shed = [];
    if (!this.broken) return;
    this.broken = false;
    this.onReset?.();
    for (const h of this.heaps.splice(0)) { h.removeFromParent(); (h.geometry as BufferGeometry).dispose(); }
    clearCarving();
    this.cuts = [];
    for (const { index, t, was } of this.blanked.splice(0).reverse()) { index.array.set(was, t); index.needsUpdate = true; }
    this.holes = [];
    this.lining.count = this.rods.count = this.rodNext = 0;
    this.stones.forEach((s, i) => { s.count = 0; this.stoneNext[i] = 0; });
    for (const o of this.hidden.splice(0)) o.visible = true;
    for (const c of this.added.splice(0)) if (this.physics.statics.has(c.handle)) this.physics.removeCollider(c);
    for (const [s, o] of this.cut) {
      if (!this.physics.statics.has(s.collider.handle)) continue;
      s.center.copy(o.center);
      s.half.copy(o.half);
      s.collider.setTranslation(o.center);
      s.collider.setHalfExtents(o.half);
    }
    this.cut.clear();
    const again = new Map<StaticBox, RAPIER.Collider>();
    for (const s of this.lost.splice(0)) again.set(s, this.physics.mark(s.round ? this.physics.addStaticCylinder(s.center.x, s.center.y, s.center.z, s.half.x, s.half.y * 2, s.surface) : this.physics.addStaticBox(s.center, s.half, s.surface, s.rotation), s.stuff));
    this.log = [];
    for (const [s, c] of again) {
      const i = this.owner.get(s.collider.handle);
      if (i !== undefined) this.owner.set(c.handle, i);
    }
    for (const h of [...this.owner.keys()]) if (!this.physics.statics.has(h)) this.owner.delete(h);
    this.hits = this.buildings.map(() => 0);
  }

  /** The map is about to go, colliders and all. */
  leave(): void {
    this.reset();
    this.map = null;
    this.buildings = [];
    this.ledges = [];
    this.owner.clear();
  }
}

/** Half the size of the upright box around it. */
function extent(s: StaticBox): Vector3 {
  const { x, y, z, w } = s.rotation;
  const { half: h } = s;
  const row = (a: number, b: number, c: number): number => Math.abs(a) * h.x + Math.abs(b) * h.y + Math.abs(c) * h.z;
  return new Vector3(
    row(1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)), row(2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)), row(2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
  );
}
const volume = (s: StaticBox): number => s.half.x * s.half.y * s.half.z;
const span = ([a, b]: [number[], number[]]): number => a.reduce((v, p, k) => v * ((b[k] as number) - p), 1);
