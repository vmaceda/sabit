import { BufferAttribute, BufferGeometry, DynamicDrawUsage, Group, type Material, Mesh, Vector3 } from 'three';
import { type Physics, SOLID } from '../core/Physics';
import { rand } from '../core/math';
import { type Cut, follow, type Skin, strip } from './Strings';

/** A wire that hangs between two points. Its middle is `sag` metres below the straight line. */
export interface Wire {
  a: Vector3;
  b: Vector3;
  sag: number;
  r: number;
  /** A string of flags, lanterns or washing. The map draws it; only a torn one is drawn here, with all that hangs on it. */
  dressed?: boolean;
}

const SIDES = 4;
const STEPS = 12;
/** Points along a loose end, and how many ends can lie about at once. */
const JOINTS = 17;
const ENDS = 56;
/** How long the current stays on. */
const LIVE: readonly [number, number] = [7, 14];
/** Of a bundle that goes at once, only a few ends spit. */
const SPITTING = 3;

export const along = (w: Wire, f: number, out = new Vector3()): Vector3 => out.lerpVectors(w.a, w.b, f).setY(w.a.y + (w.b.y - w.a.y) * f - w.sag * 4 * f * (1 - f));

interface End {
  slot: number;
  points: Vector3[];
  last: Vector3[];
  link: number;
  r: number;
  floor: number;
  /** Seconds of current left, and until the next spark. */
  live: number;
  next: number;
  /** Seconds until it hangs still and costs nothing. */
  moving: number;
  skins?: { list: Skin[]; w: Wire; side: 0 | 1; cut: number };
}

/** The power lines of a map. A blast tears them: the ends whip round, hang down and spit sparks until the current goes. */
export class Cables {
  readonly group = new Group();
  /** A loose end that is live has touched something, or the air. */
  onSpark: ((at: Vector3, first: boolean) => void) | null = null;
  private wires: Wire[] = [];
  private torn = new Set<number>();
  private whole: Mesh | null = null;
  private loose: Mesh | null = null;
  private ends: End[] = [];
  private next = 0;
  private map: Group | null = null;
  private cuts: Cut[] = [];
  /** Strings that tore and are still to be taken out of the map: one a step, so that many at once do not stall it. */
  private waiting: { w: Wire; cut: number; from?: Vector3 }[] = [];
  private readonly scrap = new Vector3();

  constructor(private readonly physics: Physics) {
    // Never exactly in the middle of the map: that place is kept for what can be cut.
    this.group.position.set(1e-4, 0, 1e-4);
  }

  /** A new map. */
  enter(wires: Wire[], material: Material | null, map: Group | null = null): void {
    this.leave();
    this.map = map;
    this.wires = wires;
    if (!wires.length || !material) return;
    this.whole = this.tubes(wires.length, STEPS + 1, material);
    const p = new Vector3();
    wires.forEach((w, i) => !w.dressed && this.draw(this.whole as Mesh, i, STEPS + 1, (k) => along(w, k / STEPS, p), w.r));
    (this.whole.geometry as BufferGeometry).computeBoundingSphere();
    this.loose = this.tubes(ENDS, JOINTS, material);
    this.loose.frustumCulled = false;
    this.loose.visible = false;
    for (const name of ['position', 'normal']) ((this.loose.geometry as BufferGeometry).getAttribute(name) as BufferAttribute).setUsage(DynamicDrawUsage);
    this.group.add(this.whole, this.loose);
  }

  leave(): void {
    for (const m of [this.whole, this.loose]) { m?.removeFromParent(); (m?.geometry as BufferGeometry | undefined)?.dispose(); }
    this.whole = this.loose = null;
    this.wires = [];
    this.map = null;
    this.cuts = [];
    this.waiting = [];
    this.ends.forEach((e) => this.strike(e));
    this.ends = [];
    this.torn.clear();
    this.next = 0;
  }

  /** Everything that passes within `reach` of a point tears there. Returns how many did. */
  snap(at: Vector3, reach: number): number {
    const p = new Vector3();
    return this.tear((w) => {
      let [best, where] = [reach, -1];
      for (let k = 0; k <= STEPS; k++) {
        const d = along(w, k / STEPS, p).distanceTo(at);
        if (d < best) [best, where] = [d, k / STEPS];
      }
      return where;
    }, at);
  }

  /** Everything that was tied to, or ran over, what is gone. */
  drop(min: readonly number[], max: readonly number[]): number {
    const p = new Vector3();
    const inside = (): boolean => p.x > (min[0] as number) - 0.4 && p.x < (max[0] as number) + 0.4 && p.y > (min[1] as number) - 0.4 && p.y < (max[1] as number) + 1.5 && p.z > (min[2] as number) - 0.4 && p.z < (max[2] as number) + 0.4;
    return this.tear((w) => {
      for (const f of [0, 1, 0.5, 0.25, 0.75]) { along(w, f, p); if (inside()) return f; }
      return -1;
    });
  }

  private tear(where: (w: Wire) => number, from?: Vector3): number {
    let n = 0;
    let lines = 0;
    this.wires.forEach((w, i) => {
      if (this.torn.has(i)) return;
      const f = where(w);
      if (f < 0) return;
      this.torn.add(i);
      // Torn off at one end, the whole length hangs from the other.
      const cut = f < 0.06 ? 0 : f > 0.94 ? 1 : f + rand(-0.03, 0.03);
      n++;
      if (w.dressed) {
        this.waiting.push({ w, cut, ...(from ? { from: from.clone() } : {}) });
        return;
      }
      this.flatten(this.whole as Mesh, i, STEPS + 1);
      const live = lines < SPITTING ? rand(...LIVE) : 0;
      if (cut > 0) this.let(w, 0, cut, live, from);
      if (cut < 1) this.let(w, 1, cut, cut > 0 && lines ? 0 : live, from);
      lines++;
    });
    if (n && this.whole) for (const name of ['position', 'normal']) (this.whole.geometry as BufferGeometry).getAttribute(name).needsUpdate = true;
    return n;
  }

  /** A loose end, tied at `side` and free at `cut`. */
  private let(w: Wire, side: 0 | 1, cut: number, live: number, from?: Vector3, skins?: Skin[]): void {
    const points = Array.from({ length: JOINTS }, (_, k) => along(w, side + ((cut - side) * k) / (JOINTS - 1)));
    const kick = new Vector3(rand(-1, 1), rand(-0.3, 1), rand(-1, 1));
    const last = points.map((p, k) => {
      const push = from ? p.clone().sub(from).setLength(0.1) : new Vector3();
      return p.clone().addScaledVector(push.addScaledVector(kick, 0.05), -(k / JOINTS));
    });
    const tip = points[JOINTS - 1] as Vector3;
    const link = points.reduce((s, p, k) => s + (k ? p.distanceTo(points[k - 1] as Vector3) : 0), 0) / (JOINTS - 1);
    const under = this.physics.raycast(new Vector3().lerpVectors(points[0] as Vector3, tip, 0.12).setY(tip.y), new Vector3(0, -1, 0), 60, SOLID);
    const floor = (under?.point.y ?? -50) + w.r;
    if (skins) {
      for (const s of skins) this.group.add(s.mesh);
      this.ends.push({ slot: -1, points, last, link, r: w.r, floor, live: 0, next: 0, moving: 10 + rand(0, 4), skins: { list: skins, w, side, cut } });
      return;
    }
    const slot = this.next;
    this.next = (this.next + 1) % ENDS;
    this.ends = this.ends.filter((e) => e.slot !== slot);
    this.ends.push({ slot, points, last, link, r: w.r, floor, live, next: live ? 0.02 : 0, moving: 9 + rand(0, 4) });
    if (this.loose) this.loose.visible = true;
  }

  /** No current, no sparks. */
  cut(): void { for (const e of this.ends) e.live = 0; }

  /** Where live ends are, for whoever is too close. */
  get live(): Vector3[] { return this.ends.filter((e) => e.live > 0).map((e) => e.points[JOINTS - 1] as Vector3); }

  fixedUpdate(dt: number): void {
    if (dt <= 0) return;
    let drawn = false;
    const torn = this.waiting.shift();
    if (torn && this.map) {
      const { w, cut, from } = torn;
      const { skins, cuts } = strip(this.map, w, cut);
      this.cuts.push(...cuts);
      if (cut > 0) this.let(w, 0, cut, 0, from, skins[0]);
      if (cut < 1) this.let(w, 1, cut, 0, from, skins[1]);
    }
    for (const e of this.ends) {
      const tip = e.points[JOINTS - 1] as Vector3;
      if (e.live > 0) {
        e.live -= dt;
        e.next -= dt;
        if (e.next <= 0) {
          this.onSpark?.(tip, e.moving > 8.9);
          // Every spark makes it jump.
          (e.last[JOINTS - 1] as Vector3).add(new Vector3(rand(-1, 1), rand(-0.8, 0.1), rand(-1, 1)).multiplyScalar(0.045));
          e.moving = Math.max(e.moving, 3);
          e.next = Math.random() < 0.4 ? rand(0.04, 0.14) : rand(0.4, 1.7);
        }
      }
      if (e.moving <= 0) continue;
      e.moving -= dt;
      this.swing(e, dt);
      if (e.skins) { const { list, w, side, cut } = e.skins; for (const s of list) follow(s, w, side, cut, e.points, e.floor); continue; }
      this.draw(this.loose as Mesh, e.slot, JOINTS, (k) => e.points[k] as Vector3, e.r);
      drawn = true;
    }
    if (drawn && this.loose) for (const name of ['position', 'normal']) (this.loose.geometry as BufferGeometry).getAttribute(name).needsUpdate = true;
  }

  private swing(e: End, dt: number): void {
    const { points, last, link, floor } = e;
    const v = this.scrap;
    for (let k = 1; k < JOINTS; k++) {
      const p = points[k] as Vector3;
      const o = last[k] as Vector3;
      v.subVectors(p, o).multiplyScalar(p.y <= floor + 0.01 ? 0.7 : 0.992);
      o.copy(p);
      p.add(v);
      p.y -= 9.8 * dt * dt;
    }
    for (let pass = 0; pass < 12; pass++) {
      for (let k = 1; k < JOINTS; k++) {
        const [a, b] = [points[k - 1] as Vector3, points[k] as Vector3];
        v.subVectors(b, a);
        const d = v.length() || 1e-6;
        v.multiplyScalar((d - link) / d);
        if (k === 1) b.sub(v);
        else { a.addScaledVector(v, 0.5); b.addScaledVector(v, -0.5); }
      }
    }
    for (let k = 1; k < JOINTS; k++) { const p = points[k] as Vector3; if (p.y < floor) p.y = floor; }
  }

  // ------------------------------------------------------------------ shapes

  private tubes(count: number, rings: number, material: Material): Mesh {
    const g = new BufferGeometry();
    const n = count * rings * SIDES;
    g.setAttribute('position', new BufferAttribute(new Float32Array(n * 3), 3));
    g.setAttribute('normal', new BufferAttribute(new Float32Array(n * 3), 3));
    g.setAttribute('uv', new BufferAttribute(new Float32Array(n * 2), 2));
    g.setAttribute('color', new BufferAttribute(new Float32Array(n * 3).fill(0.011), 3));
    const index: number[] = [];
    for (let i = 0; i < count; i++) for (let k = 0; k < rings - 1; k++) for (let s = 0; s < SIDES; s++) {
      const [a, b] = [(i * rings + k) * SIDES + s, (i * rings + k) * SIDES + ((s + 1) % SIDES)];
      index.push(a, a + SIDES, b, b, a + SIDES, b + SIDES);
    }
    g.setIndex(index);
    const m = new Mesh(g, material);
    m.receiveShadow = true;
    return m;
  }

  private readonly way = new Vector3();
  private readonly right = new Vector3();
  private readonly up = new Vector3();
  private readonly ring = Array.from({ length: Math.max(STEPS + 1, JOINTS) }, () => new Vector3());

  private draw(mesh: Mesh, slot: number, rings: number, at: (k: number) => Vector3, r: number): void {
    const g = mesh.geometry as BufferGeometry;
    const pos = g.getAttribute('position').array as Float32Array;
    const nor = g.getAttribute('normal').array as Float32Array;
    const { way, right, up, ring } = this;
    for (let k = 0; k < rings; k++) (ring[k] as Vector3).copy(at(k));
    for (let k = 0; k < rings; k++) {
      way.subVectors(ring[Math.min(rings - 1, k + 1)] as Vector3, ring[Math.max(0, k - 1)] as Vector3).normalize();
      if (Math.abs(way.y) > 0.9) right.set(way.y, -way.x, 0); else right.set(-way.z, 0, way.x);
      right.normalize();
      up.crossVectors(right, way);
      const c = ring[k] as Vector3;
      for (let s = 0; s < SIDES; s++) {
        const [x, y] = [Math.cos((s / SIDES) * 6.2832), Math.sin((s / SIDES) * 6.2832)];
        const o = ((slot * rings + k) * SIDES + s) * 3;
        nor[o] = right.x * x + up.x * y; nor[o + 1] = right.y * x + up.y * y; nor[o + 2] = right.z * x + up.z * y;
        pos[o] = c.x + (nor[o] as number) * r; pos[o + 1] = c.y + (nor[o + 1] as number) * r; pos[o + 2] = c.z + (nor[o + 2] as number) * r;
      }
    }
  }

  private flatten(mesh: Mesh, slot: number, rings: number): void {
    const pos = (mesh.geometry as BufferGeometry).getAttribute('position').array as Float32Array;
    pos.fill(0, slot * rings * SIDES * 3, (slot + 1) * rings * SIDES * 3);
  }

  private strike(e: End): void { for (const s of e.skins?.list ?? []) { s.mesh.removeFromParent(); s.mesh.geometry.dispose(); } }

  /** Every line hangs again. */
  reset(): void {
    if (!this.torn.size || !this.whole) return;
    const p = new Vector3();
    for (const i of this.torn) { const w = this.wires[i] as Wire; if (!w.dressed) this.draw(this.whole, i, STEPS + 1, (k) => along(w, k / STEPS, p), w.r); }
    for (const name of ['position', 'normal']) (this.whole.geometry as BufferGeometry).getAttribute(name).needsUpdate = true;
    for (const { index, t, was } of this.cuts.splice(0).reverse()) { index.array.set(was, t); index.needsUpdate = true; }
    this.waiting = [];
    this.torn.clear();
    this.ends.forEach((e) => this.strike(e));
    this.ends = [];
    this.next = 0;
    if (this.loose) {
      ((this.loose.geometry as BufferGeometry).getAttribute('position').array as Float32Array).fill(0);
      (this.loose.geometry as BufferGeometry).getAttribute('position').needsUpdate = true;
      this.loose.visible = false;
    }
  }
}
