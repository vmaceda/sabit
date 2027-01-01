import {
  BufferAttribute, BufferGeometry, Color, DoubleSide, Group, InstancedBufferAttribute, InstancedBufferGeometry, Mesh, MeshStandardMaterial, NormalBlending, PlaneGeometry, ShaderMaterial, Vector3,
} from 'three';
import type RAPIER from '@dimforge/rapier3d-compat';
import { Layer, SOLID, groups, type Physics, type RayHit } from '../core/Physics';
import type { Effects } from '../fx/Effects';
import { SharkModel } from './Sharks';
import { CELLS, Surge } from './Surge';
import { SurgeView } from './SurgeView';
import { DRAINED, drain } from './stages/Drain';
import type { PlacedTank } from './stages/Kit';

/** Somebody the water can take along and a shark can bite. */
export interface Swimmer { id: number; side: number; pos: Vector3; vel: Vector3; alive: boolean; safe: boolean }

interface Tank {
  spec: PlacedTank;
  min: Vector3;
  max: Vector3;
  /** Height of the water now, and when full. */
  level: number;
  full: number;
  /** Ground area of the water. */
  area: number;
  burst: boolean;
  /** Who broke it. */
  by: number;
  /** Cubic metres still to come out. */
  left: number;
  /** Cells of the floor inside. */
  cells: number[];
  holes: { point: Vector3; normal: Vector3; jet: number }[];
}

interface Shark {
  model: SharkModel;
  tank: Tank;
  pos: Vector3;
  vel: Vector3;
  yaw: number;
  /** Its round in the tank. */
  round: { r: number; y: number; rate: number; phase: number };
  state: 'round' | 'loose' | 'dead';
  /** Seconds left out of the tank. */
  breath: number;
  lunge: number;
  rest: number;
  bite: number;
  hp: number;
  /** The way out. */
  gap: Vector3 | null;
  collider: RAPIER.Collider;
}

const JETS = 40;
const G = 9.8;
/** How wide a rocket breaks the great tank open, and how high. */
const GAP = 8;
const GAP_TOP = 6;
const KERB = 0.5;
/** Seconds a great white keeps fighting on the floor. */
const BREATH = 20;
const ROUNDS = [
  { r: 7.9, y: 4.3, rate: 0.27, phase: 0 }, { r: 6.3, y: 5.6, rate: -0.31, phase: 2.2 }, { r: 8.4, y: 3.2, rate: 0.24, phase: 3.3 },
];
const rand = (a: number, b: number): number => a + Math.random() * (b - a);
const clamp01 = (v: number): number => Math.min(1, Math.max(0, v));

/** The tanks of the oceanarium: they leak where a bullet goes in, burst under a rocket, and the sharks come out with the water. */
export class Aquariums {
  readonly group = new Group();
  readonly surge = new Surge();
  private readonly view = new SurgeView(this.surge);
  private tanks: Tank[] = [];
  private great: Tank | null = null;
  private sharks: Shark[] = [];
  private panes = new Map<number, Tank>();
  private off: RAPIER.Collider[] = [];
  private added: RAPIER.Collider[] = [];
  private known = false;
  private clock = 0;
  /** Water top inside the great tank, seen while it runs out. */
  private readonly top: Mesh<PlaneGeometry, MeshStandardMaterial>;
  private readonly jets: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  private readonly from = new Float32Array(JETS * 4);
  private readonly way = new Float32Array(JETS * 4);
  private readonly land: (Vector3 | null)[] = Array.from({ length: JETS }, () => null);
  private nextJet = 0;
  private trickle = 0;

  onBurst: ((at: Vector3, volume: number, by: number, sharks: boolean) => void) | null = null;
  onLeak: ((at: Vector3) => void) | null = null;
  onDrip: ((at: Vector3) => void) | null = null;
  onBite: ((who: Swimmer, at: Vector3, dir: Vector3, by: number) => void) | null = null;
  onSnap: ((at: Vector3) => void) | null = null;
  /** Hurt by being thrown about in fast water. */
  onBatter: ((who: Swimmer, amount: number, by: number) => void) | null = null;
  onSharkHit: ((at: Vector3, dir: Vector3, dead: boolean) => void) | null = null;
  swimmers: () => Swimmer[] = () => [];

  constructor(private readonly physics: Physics, private readonly fx: Effects) {
    const water = new MeshStandardMaterial({ color: '#3f8296', roughness: 0.08, transparent: true, opacity: 0.55, depthWrite: false, side: DoubleSide });
    this.top = new Mesh(new PlaneGeometry(1, 1).rotateX(-Math.PI / 2), water);
    this.top.visible = false;
    this.jets = this.makeJets();
    this.group.add(this.view.mesh, this.jets, this.top);
    this.group.visible = false;
  }

  get materials(): MeshStandardMaterial[] { return [this.view.mesh.material, this.top.material, ...this.sharks.flatMap((s) => s.model.materials)]; }
  get active(): boolean { return this.tanks.length > 0; }
  /** Somewhere loose water is worth reckoning with. */
  get flooding(): boolean { return this.surge.box !== null; }
  /** Who broke the last tank. */
  culprit = 0;

  /** A new map. */
  enter(tanks: readonly PlacedTank[]): void {
    this.leave();
    this.group.visible = tanks.length > 0;
    for (const spec of tanks) {
      const min = new Vector3(spec.min.x, spec.min.y, spec.min.z);
      const max = new Vector3(spec.max.x, spec.max.y, spec.max.z);
      if (!spec.great) {
        // The pane is a flat rectangle; the water stands behind it.
        min.x -= spec.nx > 0 ? 1.5 : 0.06; max.x += spec.nx < 0 ? 1.5 : 0.06;
        min.z -= spec.nz > 0 ? 1.5 : 0.06; max.z += spec.nz < 0 ? 1.5 : 0.06;
      }
      const full = spec.great ? 7.2 : max.y - 0.05;
      const area = spec.great ? (max.x - min.x) * (max.z - min.z) : ((max.x - min.x) * (max.z - min.z)) / 1.56 * 1.35;
      const t: Tank = { spec, min, max, level: full, full, area, burst: false, by: 0, left: 0, cells: [], holes: [] };
      this.tanks.push(t);
      if (spec.great && (!this.great || area > this.great.area)) this.great = t;
    }
    for (const t of this.tanks) if (t.spec.great) {
      for (const s of this.physics.statics.values()) {
        if (s.surface !== 'glass' || Math.min(s.half.x, s.half.z) > 0.2 || s.half.y < 3) continue;
        const inside = Math.abs(s.center.x - (t.min.x + t.max.x) / 2) <= (t.max.x - t.min.x) / 2 + 0.1 && Math.abs(s.center.z - (t.min.z + t.max.z) / 2) <= (t.max.z - t.min.z) / 2 + 0.1;
        if (inside) this.panes.set(s.collider.handle, t);
      }
    }
    const g = this.great;
    if (g) for (const round of ROUNDS) {
      const model = new SharkModel();
      this.group.add(model.root);
      const collider = this.physics.world.createCollider(this.physicsDesc());
      this.sharks.push({ model, tank: g, pos: new Vector3(), vel: new Vector3(), yaw: 0, round, state: 'round', breath: BREATH, lunge: 0, rest: 0, bite: 0, hp: 420, gap: null, collider });
    }
    this.reset();
  }

  private physicsDesc(): RAPIER.ColliderDesc {
    // Bullets find it, people pass: it is its teeth that count.
    const { ColliderDesc } = this.physics.rapier;
    return ColliderDesc.capsule(1.5, 0.5).setCollisionGroups(groups(Layer.STATIC, 0xffff & ~(Layer.PLAYER | Layer.BOT | Layer.DEBRIS)));
  }

  leave(): void {
    for (const s of this.sharks) {
      s.model.root.removeFromParent();
      for (const m of s.model.materials) m.dispose();
      this.physics.world.removeCollider(s.collider, false);
    }
    this.sharks = [];
    this.off = [];
    this.added = [];
    this.tanks = [];
    this.great = null;
    this.panes.clear();
    this.reset();
    this.group.visible = false;
  }

  /** Full tanks and dry floors, for a new match. */
  reset(): void {
    for (const c of this.off.splice(0)) if (this.physics.statics.has(c.handle)) c.setEnabled(true);
    for (const c of this.added.splice(0)) { this.panes.delete(c.handle); if (this.physics.statics.has(c.handle)) this.physics.removeCollider(c); }
    for (const t of this.tanks) Object.assign(t, { level: t.full, burst: false, left: 0, by: 0, cells: [], holes: [] });
    this.surge.clear();
    this.known = false;
    drain.tankCount.value = drain.holeCount.value = 0;
    this.from.fill(0);
    this.land.fill(null);
    this.jets.visible = this.top.visible = false;
    for (const s of this.sharks) {
      Object.assign(s, { state: 'round', breath: BREATH, hp: 420, lunge: 0, rest: 0, bite: 0, gap: null });
      Object.assign(s.model, { lie: 0, open: 0.08, sway: 0.5, beat: 3.2 });
      this.circle(s, 0);
      s.model.root.position.copy(s.pos);
    }
    this.view.render(0);
  }

  // ------------------------------------------------------------------ hits

  private tankAt(hit: { point: Vector3; normal: Vector3; handle: number }): Tank | null {
    const great = this.panes.get(hit.handle);
    if (great) return great;
    const { point: p, normal: n } = hit;
    for (const t of this.tanks) {
      const { min, max, nx, nz } = t.spec;
      if (t.spec.great || n.x * nx + n.z * nz < 0.9) continue;
      if (Math.abs(nx ? p.x - min.x : p.z - min.z) > 0.12 || p.y < min.y || p.y > max.y) continue;
      if (nx ? p.z > min.z && p.z < max.z : p.x > min.x && p.x < max.x) return t;
    }
    return null;
  }

  /** A bullet. Returns whether it hit something of the aquarium, which then answers for the marks. */
  shot(hit: RayHit, dir: Vector3, damage: number): boolean {
    if (!this.active) return false;
    const shark = this.sharks.find((s) => s.collider.handle === hit.handle);
    if (shark) {
      if (shark.state !== 'dead') {
        shark.hp -= damage;
        if (shark.hp <= 0) this.die(shark);
      }
      this.onSharkHit?.(hit.point, dir, shark.state === 'dead');
      return true;
    }
    const t = this.tankAt(hit);
    if (!t) return false;
    // Nothing is left of a burst window but the wall behind it.
    if (t.burst && !t.spec.great) return false;
    this.fx.impact(hit.point, hit.normal, 'glass', 1, hit.handle);
    if (hit.point.y < t.level - 0.05 && hit.point.y > t.min.y + (t.spec.great ? 0.55 : 0) && !t.burst) this.leak(t, hit.point.clone(), hit.normal.clone());
    return true;
  }

  private leak(t: Tank, point: Vector3, normal: Vector3): void {
    this.onLeak?.(point);
    // Holes close together make one.
    if (t.holes.some((h) => h.point.distanceTo(point) < 0.12)) return;
    const jet = this.nextJet;
    this.nextJet = (jet + 1) % JETS;
    for (const o of this.tanks) o.holes = o.holes.filter((h) => h.jet !== jet);
    const h = { point: point.addScaledVector(normal, 0.02), normal, jet };
    t.holes.push(h);
    this.land[jet] = null;
    this.spout(t, h);
    this.shareLevels();
  }

  /** Sets one jet by how much water still stands over its hole. */
  private spout(t: Tank, h: Tank['holes'][number]): void {
    const head = Math.max(0, t.level - h.point.y);
    const speed = 0.8 * Math.sqrt(2 * G * head);
    const o = h.jet * 4;
    if (!this.land[h.jet]) {
      const at = h.point.clone();
      const v = h.normal.clone().multiplyScalar(speed);
      for (let k = 0; k < 24; k++) {
        const to = at.clone().addScaledVector(v, 0.06);
        const step = to.clone().sub(at);
        const len = step.length();
        const hit = len > 1e-4 ? this.physics.raycast(at, step.divideScalar(len), len, SOLID) : null;
        if (hit) { this.land[h.jet] = hit.point; break; }
        at.copy(to);
        v.y -= G * 0.06;
      }
    }
    const end = this.land[h.jet];
    const fall = end ? Math.sqrt(Math.max(0.02, (2 * (h.point.y - end.y)) / G)) : 1.2;
    this.from.set([h.point.x, h.point.y, h.point.z, fall], o);
    this.way.set([h.normal.x * speed, h.normal.z * speed, 0.016 + 0.006 * Math.min(1, head), Math.random()], o);
    this.jets.geometry.getAttribute('aFrom').needsUpdate = true;
    this.jets.geometry.getAttribute('aWay').needsUpdate = true;
    this.jets.visible = true;
  }

  private stop(h: Tank['holes'][number]): void {
    this.from[h.jet * 4 + 3] = 0;
    this.land[h.jet] = null;
    this.jets.geometry.getAttribute('aFrom').needsUpdate = true;
  }

  /** A rocket or what is as strong. Returns whether a tank took it. */
  rocket(at: Vector3, hit: { point: Vector3; normal: Vector3; handle: number } | null, by: number): boolean {
    if (!this.active) return false;
    if (hit && this.sharks.some((s) => s.collider.handle === hit.handle)) return true;
    const near = (hit && this.tankAt(hit)) ?? null;
    if (near) {
      if (near.burst && !near.spec.great) return false;
      this.break(near, (hit as RayHit).point.clone(), (hit as RayHit).normal.clone(), by, (hit as RayHit).handle);
      return true;
    }
    // Next to a pane is enough.
    for (const t of this.tanks) {
      if (t.spec.great || t.burst) continue;
      const { min, max, nx, nz } = t.spec;
      const p = new Vector3(Math.min(max.x, Math.max(min.x, at.x)), Math.min(max.y, Math.max(min.y, at.y)), Math.min(max.z, Math.max(min.z, at.z)));
      if (p.distanceTo(at) < 2.4 && (at.x - p.x) * nx + (at.z - p.z) * nz > -0.05) this.break(t, p, new Vector3(nx, 0, nz), by, -1);
    }
    for (const [handle, t] of [...this.panes]) {
      const s = this.physics.statics.get(handle);
      if (!s || !s.collider.isEnabled()) continue;
      const p = new Vector3(Math.min(s.center.x + s.half.x, Math.max(s.center.x - s.half.x, at.x)), Math.min(s.center.y + s.half.y, Math.max(s.center.y - s.half.y, at.y)), Math.min(s.center.z + s.half.z, Math.max(s.center.z - s.half.z, at.z)));
      if (p.distanceTo(at) > 1.6) continue;
      const wide = s.half.x > s.half.z;
      const out = wide ? new Vector3(0, 0, Math.sign(at.z - s.center.z) || 1) : new Vector3(Math.sign(at.x - s.center.x) || 1, 0, 0);
      this.break(t, p, out, by, handle);
      break;
    }
    return false;
  }

  private survey(): void {
    this.surge.survey(this.physics.statics.values());
    this.known = true;
  }

  private break(t: Tank, at: Vector3, normal: Vector3, by: number, handle: number): void {
    const volume = t.area * Math.max(0, t.level - t.min.y);
    for (const h of t.holes) this.stop(h);
    t.holes = [];
    const first = !t.burst;
    t.by = this.culprit = by;
    if (t.spec.great) this.openPane(t, at, handle);
    else this.hole(t.spec.min, t.spec.max);
    t.burst = true;
    this.survey();
    const width = t.spec.great ? GAP : Math.max(t.max.x - t.min.x, t.max.z - t.min.z);
    if (first) {
      if (t.spec.great) {
        // Inside, the water stands in the cells of the floor; what is over the other half runs across.
        t.cells = [];
        for (let x = Math.ceil(t.min.x) + 0.5; x < t.max.x - 0.5; x++) for (let z = Math.ceil(t.min.z) + 0.5; z < t.max.z - 0.5; z++) {
          const c = this.surge.cell(x, z);
          if (c >= 0 && !this.surge.wall[c]) t.cells.push(c);
        }
        const deep = Math.max(0, t.level - 0.42);
        for (const c of t.cells) this.surge.pour((c % CELLS) + 0.5 - CELLS / 2, Math.floor(c / CELLS) + 0.5 - CELLS / 2, deep);
        for (const o of this.tanks) if (o.spec.great && o !== t && !o.burst) { t.left += o.area * Math.max(0, o.level - 0.42); this.emptyInto(o); }
      } else t.left = volume;
      // Through the gap it comes with all its weight.
      for (const s of this.sharks) if (s.state === 'round') this.loosen(s, t.spec.great && t === s.tank ? at : null, normal);
    }
    this.deluge(t, at, normal, width, first ? volume : 0);
    this.fx.uncrack(at, width / 2 + 0.6);
    this.shareLevels();
    if (first) this.onBurst?.(at, volume, by, t.spec.great && this.great === t);
  }

  /** The other half runs out with the one that broke. */
  private emptyInto(o: Tank): void {
    for (const h of o.holes) this.stop(h);
    o.holes = [];
    o.burst = true;
    o.level = o.min.y;
  }

  /** Takes a pane out of the way and puts back what stands on either side of the gap. */
  private openPane(t: Tank, at: Vector3, handle: number): void {
    const s = this.physics.statics.get(handle);
    if (!s) return;
    s.collider.setEnabled(false);
    this.off.push(s.collider);
    this.panes.delete(handle);
    const wide = s.half.x > s.half.z;
    const [c, h, p] = wide ? [s.center.x, s.half.x, at.x] : [s.center.z, s.half.z, at.z];
    const mid = h * 2 <= GAP + 2 ? c : Math.min(c + h - GAP / 2 - 0.4, Math.max(c - h + GAP / 2 + 0.4, p));
    const [a, b] = h * 2 <= GAP + 2 ? [c - h + 0.1, c + h - 0.1] : [mid - GAP / 2, mid + GAP / 2];
    const put = (u0: number, u1: number, y0: number, y1: number): void => {
      if (u1 - u0 < 0.15 || y1 - y0 < 0.15) return;
      const [u, hu] = [(u0 + u1) / 2, (u1 - u0) / 2];
      const col = this.physics.addStaticBox({ x: wide ? u : s.center.x, y: (y0 + y1) / 2, z: wide ? s.center.z : u }, { x: wide ? hu : s.half.x, y: (y1 - y0) / 2, z: wide ? s.half.z : hu }, 'glass');
      this.added.push(col);
      this.panes.set(col.handle, t);
    };
    const [lo, hi] = [s.center.y - s.half.y, s.center.y + s.half.y];
    put(c - h, a, lo, hi);
    put(b, c + h, lo, hi);
    put(a, b, GAP_TOP, hi);
    put(a, b, lo, KERB);
    // The bed of sand, for whoever walks in.
    if (!t.burst) this.added.push(this.physics.addStaticBox({ x: (t.min.x + t.max.x) / 2, y: 0.2, z: (t.min.z + t.max.z) / 2 }, { x: (t.max.x - t.min.x) / 2 - 0.2, y: 0.2, z: (t.max.z - t.min.z) / 2 - 0.2 }, 'concrete'));
    this.hole(wide ? { x: a, y: KERB, z: s.center.z - 0.4 } : { x: s.center.x - 0.4, y: KERB, z: a }, wide ? { x: b, y: GAP_TOP, z: s.center.z + 0.4 } : { x: s.center.x + 0.4, y: GAP_TOP, z: b });
  }

  private hole(min: { x: number; y: number; z: number }, max: { x: number; y: number; z: number }): void {
    const i = drain.holeCount.value % DRAINED;
    const pad = (a: number, b: number): number => (b - a < 0.3 ? 0.12 : 0);
    const [px, pz] = [pad(min.x, max.x), pad(min.z, max.z)];
    drain.holes.value[i * 2]!.set(min.x - px, min.y, min.z - pz, 0);
    drain.holes.value[i * 2 + 1]!.set(max.x + px, max.y, max.z + pz, 0);
    if (drain.holeCount.value < DRAINED) drain.holeCount.value++;
  }

  /** Glass and white water thrown out of the gap. */
  private deluge(t: Tank, at: Vector3, n: Vector3, width: number, volume: number): void {
    const side = new Vector3(-n.z, 0, n.x);
    const [lo, hi] = [t.spec.great ? KERB : t.min.y, t.spec.great ? GAP_TOP : t.max.y];
    const mid = t.spec.great ? at : new Vector3((t.spec.min.x + t.spec.max.x) / 2, 0, (t.spec.min.z + t.spec.max.z) / 2);
    const spot = (): Vector3 => mid.clone().addScaledVector(side, rand(-0.5, 0.5) * width).setY(rand(lo, hi));
    this.fx.shards(Array.from({ length: t.spec.great ? 90 : 45 }, spot), n);
    if (volume > 0) this.fx.deluge(Array.from({ length: t.spec.great ? 90 : 40 }, spot), n, t.spec.great ? 9 : 5);
  }

  // ------------------------------------------------------------------ time

  fixedUpdate(dt: number): void {
    if (!this.active || dt <= 0) return;
    this.clock += dt;
    let changed = false;
    for (const t of this.tanks) {
      if (t.holes.length && !t.burst) { this.seep(t, dt); changed = true; }
      if (t.burst && (t.left > 0 || t.cells.length)) { this.run(t, dt); changed = true; }
    }
    if (changed) this.shareLevels();
    this.surge.step(dt);
    if (this.flooding) this.sweep(dt);
    for (const s of this.sharks) this.live(s, dt);
  }

  private seep(t: Tank, dt: number): void {
    for (const h of [...t.holes]) {
      const head = t.level - h.point.y;
      if (head < 0.02) {
        this.stop(h);
        t.holes = t.holes.filter((o) => o !== h);
        continue;
      }
      // More than a bullet hole would let out, or nobody would live to see it.
      const out = 0.14 * Math.sqrt(head) * dt * (t.spec.great ? 3 : 1);
      t.level -= out / t.area;
      const end = this.land[h.jet];
      if (!end) continue;
      if (Math.floor((this.clock + h.jet * 0.37) * 2.5) !== Math.floor((this.clock - dt + h.jet * 0.37) * 2.5)) {
        this.land[h.jet] = null;
        this.spout(t, h);
      }
      if (Math.random() < dt * 14) this.fx.slosh(end, 0.35);
      if (end.y < 1) {
        if (!this.known) this.survey();
        this.surge.pour(end.x, end.z, out);
      }
    }
    if ((this.trickle -= dt) < 0) {
      this.trickle = 0.28;
      const h = t.holes[Math.floor(Math.random() * t.holes.length)];
      if (h) this.onDrip?.(this.land[h.jet] ?? h.point);
    }
  }

  /** What a burst tank still gives. */
  private run(t: Tank, dt: number): void {
    const { surge } = this;
    if (t.spec.great) {
      let sum = 0;
      for (const c of t.cells) {
        const d = surge.depth[c] as number;
        sum += d;
        const more = Math.min(t.left, Math.max(0, 6.7 - d), dt * 1.2);
        if (more > 0) { t.left -= more; surge.pour((c % CELLS) + 0.5 - CELLS / 2, Math.floor(c / CELLS) + 0.5 - CELLS / 2, more); }
      }
      t.level = sum / Math.max(1, t.cells.length) + 0.42;
      for (const o of this.tanks) if (o.spec.great && o !== t) o.level = t.level;
      if (!surge.box) t.cells = [];
      return;
    }
    const { spec } = t;
    const long = Math.max(spec.max.x - spec.min.x, spec.max.z - spec.min.z);
    const out = Math.min(t.left, (t.area * (t.full - t.min.y) * dt) / 2.2);
    t.left -= out;
    t.level = t.min.y + t.left / t.area;
    const n = Math.max(1, Math.round(long));
    for (let k = 0; k < n; k++) {
      const f = (k + 0.5) / n;
      const x = spec.min.x + (spec.max.x - spec.min.x) * f;
      const z = spec.min.z + (spec.max.z - spec.min.z) * f;
      // From upstairs it goes over the edge of the gallery.
      const from = spec.min.y > 3 ? 3 : 1;
      for (let d = from; d < from + 4; d++) if (surge.pour(x + spec.nx * d, z + spec.nz * d, out / n, spec.nx * 5, spec.nz * 5)) break;
      if (Math.random() < dt * 9) this.fx.deluge([new Vector3(x, t.min.y + rand(0, Math.max(0.1, t.level - t.min.y)), z)], new Vector3(spec.nx, 0, spec.nz), 4);
    }
    if (spec.min.y > 3) this.hose(t, dt);
  }

  /** On the gallery itself there is no sheet of water to carry anyone, only the rush out of the window. */
  private hose(t: Tank, dt: number): void {
    const { min, max, nx, nz } = t.spec;
    for (const w of this.swimmers()) {
      if (!w.alive || Math.abs(w.pos.y + 1 - min.y) > 2) continue;
      const out = nx ? (w.pos.x - min.x) * nx : (w.pos.z - min.z) * nz;
      const along = nx ? w.pos.z > min.z - 0.5 && w.pos.z < max.z + 0.5 : w.pos.x > min.x - 0.5 && w.pos.x < max.x + 0.5;
      if (out > -0.2 && out < 3.5 && along) { w.vel.x += nx * 55 * dt; w.vel.z += nz * 55 * dt; }
    }
  }

  /** Takes along whoever stands in it. */
  private sweep(dt: number): void {
    for (const w of this.swimmers()) {
      if (!w.alive) continue;
      const f = this.surge.at(w.pos.x, w.pos.z);
      const wet = f.depth - Math.max(0, w.pos.y);
      if (wet < 0.15) continue;
      const hold = clamp01((wet - 0.1) / 0.9);
      const speed = Math.hypot(f.x, f.z);
      if (speed > 0.8) {
        const k = 1 - Math.exp(-dt * 16 * hold);
        w.vel.x += (f.x * 1.15 - w.vel.x) * k;
        w.vel.z += (f.z * 1.15 - w.vel.z) * k;
      }
      if (wet > 1.25) w.vel.y += (Math.min(4, (wet - 1.2) * 3) - w.vel.y) * (1 - Math.exp(-dt * 9));
      if (wet > 0.7 && speed > 3.5) this.onBatter?.(w, (speed - 2) * 2.2 * dt, this.culprit);
    }
  }

  private shareLevels(): void {
    const low = this.tanks.filter((t) => t.level < t.full - 1e-3 || t.burst).slice(-DRAINED);
    low.forEach((t, i) => {
      drain.tanks.value[i * 2]!.set(t.min.x, t.min.y - 0.02, t.min.z, 0);
      drain.tanks.value[i * 2 + 1]!.set(t.max.x, t.max.y + 0.06, t.max.z, t.level);
    });
    drain.tankCount.value = low.length;
    const g = this.great;
    this.top.visible = !!g && !g.burst && g.level < g.full - 0.02;
    if (g && this.top.visible) {
      this.top.scale.set(g.max.x - g.min.x - 0.1, 1, g.max.z - g.min.z - 0.1);
      this.top.position.set((g.min.x + g.max.x) / 2, g.level, (g.min.z + g.max.z) / 2);
    }
  }

  // ------------------------------------------------------------------ sharks

  /** The round in the tank, by the clock. */
  private circle(s: Shark, dt: number): void {
    const { r, y, rate, phase } = s.round;
    const a = phase + this.clock * rate;
    const way = Math.sign(rate);
    const to = new Vector3((s.tank.min.x + s.tank.max.x) / 2 + Math.cos(a) * r, 0, (s.tank.min.z + s.tank.max.z) / 2 - Math.sin(a) * r);
    to.y = Math.min(y + Math.sin(this.clock * 0.31 + phase) * 0.35, Math.max(1, s.tank.level - 0.9));
    s.pos.copy(to);
    s.yaw = Math.atan2(-Math.sin(a) * way, -Math.cos(a) * way);
    // Into the bend it leans.
    s.model.lie = -0.14 * way;
    void dt;
  }

  /** Out with the water when its own tank breaks; left on the bed when the other one does. */
  private loosen(s: Shark, gap: Vector3 | null, n: Vector3): void {
    s.state = 'loose';
    s.model.lie = 0;
    s.breath = BREATH + rand(0, 4);
    s.vel.set(0, 0, 0);
    s.gap = gap ? gap.clone().addScaledVector(n, 4) : null;
  }

  private live(s: Shark, dt: number): void {
    const { model } = s;
    if (s.state === 'round') {
      this.circle(s, dt);
      model.face(s.yaw, 0);
      this.follow(s);
      return;
    }
    const f = this.surge.at(s.pos.x, s.pos.z);
    const afloat = f.depth > 0.85;
    const inTank = s.pos.x > s.tank.min.x && s.pos.x < s.tank.max.x && s.pos.z > s.tank.min.z && s.pos.z < s.tank.max.z;
    const floor = inTank ? 0.42 : 0;
    const rest = s.state === 'dead' ? 0.42 : 0.55;
    const y = Math.max(floor + rest, Math.min(s.pos.y, floor + f.depth - 0.55));
    s.pos.y += (y - s.pos.y) * Math.min(1, dt * (afloat ? 3 : 9));
    const grip = afloat ? 3.2 : 1.6 + f.depth * 2;
    s.vel.x += (f.x - s.vel.x) * Math.min(1, dt * (f.depth > 0.15 ? grip : 3.5));
    s.vel.z += (f.z - s.vel.z) * Math.min(1, dt * (f.depth > 0.15 ? grip : 3.5));
    if (s.state === 'loose') {
      if (!afloat) s.breath -= dt;
      this.hunt(s, dt, afloat, inTank);
      if (s.breath <= 0) this.die(s);
    } else {
      model.sway *= 1 - Math.min(1, dt * 1.6);
      model.lie += (1 - model.lie) * Math.min(1, dt * 2.5);
      model.open += (0.35 - model.open) * Math.min(1, dt * 2);
    }
    // They keep clear of each other.
    for (const o of this.sharks) {
      if (o === s) continue;
      const [dx, dz] = [s.pos.x - o.pos.x, s.pos.z - o.pos.z];
      const d = Math.hypot(dx, dz) || 0.01;
      if (d < 2.4) { const k = ((2.4 - d) * 14 * dt) / d; s.vel.x += dx * k + dz * k * 0.4; s.vel.z += dz * k - dx * k * 0.4; }
    }
    // Head, middle and tail stay out of the walls.
    for (const k of [1.8, 0, -1.6]) {
      const [x, z] = [s.pos.x + Math.sin(s.yaw) * k, s.pos.z + Math.cos(s.yaw) * k];
      const c = this.surge.cell(x + s.vel.x * dt, z + s.vel.z * dt);
      if (c >= 0 && !this.surge.wall[c]) continue;
      const [cx, cz] = c < 0 ? [x, z] : [(c % CELLS) + 0.5 - CELLS / 2, Math.floor(c / CELLS) + 0.5 - CELLS / 2];
      // Away from the cell it is about to enter.
      const [dx, dz] = [x - cx, z - cz];
      if (Math.abs(dx) > Math.abs(dz)) { s.vel.x = Math.sign(dx) * Math.max(0.6, Math.abs(s.vel.x) * 0.2); } else { s.vel.z = Math.sign(dz) * Math.max(0.6, Math.abs(s.vel.z) * 0.2); }
      if (k) s.yaw += Math.sign(k) * (Math.sin(s.yaw) * dz - Math.cos(s.yaw) * dx > 0 ? -1 : 1) * dt * 1.4;
    }
    s.pos.x += s.vel.x * dt;
    s.pos.z += s.vel.z * dt;
    model.face(s.yaw, s.state === 'loose' && !afloat ? 0.12 * Math.max(0, Math.sin(this.clock * 7 + s.round.phase)) + (s.lunge > 0 ? 0.16 : 0) : 0);
    this.follow(s);
  }

  /** Goes for the nearest living thing. */
  private hunt(s: Shark, dt: number, afloat: boolean, inTank: boolean): void {
    const { model } = s;
    const sight = afloat ? 26 : 11;
    let prey: Swimmer | null = null;
    let best = sight;
    const own = new Set(this.sharks.map((o) => o.collider.handle));
    for (const w of this.swimmers()) {
      if (!w.alive || w.safe || w.pos.y > s.pos.y + 1.9 || w.pos.y < s.pos.y - 3) continue;
      const d = Math.hypot(w.pos.x - s.pos.x, w.pos.z - s.pos.z);
      if (d >= best) continue;
      const to = new Vector3(w.pos.x, w.pos.y + 0.8, w.pos.z).sub(s.pos);
      const far = to.length();
      if (!this.physics.raycast(s.pos, to.divideScalar(far || 1), far, Layer.STATIC, own)) { best = d; prey = w; }
    }
    s.lunge -= dt;
    s.rest -= dt;
    s.bite -= dt;
    const tired = clamp01(s.breath / 5);
    if (prey) {
      const want = Math.atan2(prey.pos.x - s.pos.x, prey.pos.z - s.pos.z);
      const off = Math.atan2(Math.sin(want - s.yaw), Math.cos(want - s.yaw));
      s.yaw += Math.sign(off) * Math.min(Math.abs(off), dt * (afloat ? 3 : 2.4 + 2 * tired));
      if (Math.abs(off) < 0.6) {
        if (afloat) { s.vel.x += Math.sin(s.yaw) * 36 * dt; s.vel.z += Math.cos(s.yaw) * 36 * dt; }
        else if (s.rest < 0) {
          // On its belly it throws itself forward.
          s.lunge = 0.45;
          s.rest = rand(0.9, 1.5) + (1 - tired);
          s.vel.x += Math.sin(s.yaw) * (6.5 + 5 * tired);
          s.vel.z += Math.cos(s.yaw) * (6.5 + 5 * tired);
          this.fx.slosh(s.pos.clone(), 2);
          this.onSnap?.(s.pos);
        }
      }
      const m = model.mouth().setY(s.pos.y);
      const reach = Math.hypot(prey.pos.x - m.x, prey.pos.z - m.z);
      model.open = s.bite > 0 ? 0 : reach < 3.2 || s.lunge > 0 ? 1 : 0.35;
      if (reach < 1.15 && s.bite <= 0) {
        s.bite = 0.7;
        model.open = 0;
        const dir = new Vector3(Math.sin(s.yaw), 0.25, Math.cos(s.yaw)).normalize();
        this.onBite?.(prey, new Vector3(prey.pos.x, Math.max(prey.pos.y + 0.5, s.pos.y), prey.pos.z), dir, s.tank.by);
      }
    } else {
      model.open = 0.25 + 0.25 * Math.sin(this.clock * 2.3 + s.round.phase);
      if (afloat) {
        // The pull of the gap, and then wherever the water goes.
        const out = inTank && s.gap ? s.gap.clone().sub(s.pos).setY(0).normalize() : null;
        if (out) { s.vel.addScaledVector(out, 26 * dt); s.pos.y += (2.6 - s.pos.y) * dt; }
        const want = Math.atan2(s.vel.x, s.vel.z);
        s.yaw += Math.atan2(Math.sin(want - s.yaw), Math.cos(want - s.yaw)) * Math.min(1, dt * 4);
      }
    }
    if (!afloat) {
      // Thrashing: the whole body whips from side to side.
      s.yaw += Math.sin(this.clock * 6.5 + s.round.phase) * dt * 1.5 * tired;
      model.sway += ((0.55 + 0.9 * tired) - model.sway) * Math.min(1, dt * 4);
      model.beat = 6 + 9 * tired;
      if (Math.random() < dt * 7 * tired) this.fx.slosh(s.pos.clone().add(new Vector3(-Math.sin(s.yaw) * 2, -0.3, -Math.cos(s.yaw) * 2)), 1.2);
    } else {
      model.sway = 0.9;
      model.beat = 9;
    }
  }

  private die(s: Shark): void {
    if (s.state === 'round') s.vel.set(0, 0, 0);
    s.state = 'dead';
  }

  private follow(s: Shark): void {
    const half = Math.SQRT1_2;
    s.collider.setTranslation({ x: s.pos.x, y: s.pos.y, z: s.pos.z });
    // A capsule stands; this one lies along the body.
    const [sy, cy] = [Math.sin(s.yaw / 2), Math.cos(s.yaw / 2)];
    s.collider.setRotation({ x: cy * half, y: sy * half, z: -sy * half, w: cy * half });
  }

  render(dt: number): void {
    if (!this.active) return;
    this.jets.material.uniforms.time!.value += dt;
    this.view.render(dt);
    for (const s of this.sharks) {
      const { root } = s.model;
      if (root.position.distanceTo(s.pos) > 4) root.position.copy(s.pos);
      else root.position.lerp(s.pos, 1 - Math.exp(-dt * 22));
      const wet = s.state === 'round' ? 1 : clamp01(this.surge.at(s.pos.x, s.pos.z).depth / 2) * 0.6;
      s.model.render(dt, wet);
    }
  }

  // ------------------------------------------------------------------ jets

  private makeJets(): Mesh<InstancedBufferGeometry, ShaderMaterial> {
    const [along, around] = [22, 6];
    const g = new InstancedBufferGeometry();
    const pos: number[] = [];
    const index: number[] = [];
    for (let i = 0; i <= along; i++) for (let k = 0; k < around; k++) pos.push(i / along, (k / around) * Math.PI * 2, 0);
    for (let i = 0; i < along; i++) for (let k = 0; k < around; k++) {
      const [a, b] = [i * around + k, i * around + ((k + 1) % around)];
      index.push(a, b, a + around, b, b + around, a + around);
    }
    (g as BufferGeometry).setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
    g.setIndex(index);
    g.setAttribute('aFrom', new InstancedBufferAttribute(this.from, 4));
    g.setAttribute('aWay', new InstancedBufferAttribute(this.way, 4));
    g.instanceCount = JETS;
    const m = new ShaderMaterial({
      uniforms: { time: { value: 0 }, tint: { value: new Color(0.62, 0.8, 0.88) } },
      transparent: true, depthWrite: false, blending: NormalBlending,
      vertexShader: `attribute vec4 aFrom, aWay; uniform float time; varying float vT; varying vec3 vN, vE; varying float vSeed;
        void main() {
          float t = position.x * aFrom.w;
          vec3 v = vec3(aWay.x, -9.8 * t, aWay.y);
          vec3 p = aFrom.xyz + vec3(aWay.x, 0.0, aWay.y) * t + vec3(0.0, -4.9 * t * t, 0.0);
          vec3 f = normalize(v + vec3(0.0, -1e-3, 0.0));
          vec3 s = normalize(cross(f, vec3(aWay.y, 0.2, -aWay.x) + 1e-4));
          vec3 u = cross(s, f);
          vec3 n = s * cos(position.y) + u * sin(position.y);
          // It frays on the way down.
          float r = aFrom.w > 0.0 ? aWay.z * (0.75 + position.x * 1.5 + 0.4 * sin(position.x * 31.0 - time * 26.0 + aWay.w * 9.0) * position.x) : 0.0;
          p += n * r;
          vec4 mv = viewMatrix * vec4(p, 1.0);
          vT = position.x; vN = mat3(viewMatrix) * n; vE = -mv.xyz; vSeed = aWay.w;
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: `uniform vec3 tint; uniform float time; varying float vT; varying vec3 vN, vE; varying float vSeed;
        void main() {
          float rim = 1.0 - abs(dot(normalize(vN), normalize(vE)));
          float streak = 0.5 + 0.5 * sin(vT * 60.0 - time * 34.0 + vSeed * 40.0);
          gl_FragColor = vec4(tint * (0.35 + 0.75 * rim + 0.35 * streak * vT), 0.4 + 0.45 * rim - 0.15 * vT);
        }`,
    });
    const mesh = new Mesh(g, m);
    mesh.frustumCulled = false;
    mesh.visible = false;
    return mesh;
  }
}
