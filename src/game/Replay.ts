import { BufferAttribute, BufferGeometry, Color, Group, Line, LineBasicMaterial, type PerspectiveCamera, Vector3 } from 'three';
import { BotModel, type RagdollPool } from '../ai/BotModel';
import { Layer, type Physics } from '../core/Physics';
import { clamp, damp, smoothstep } from '../core/math';
import type { Effects } from '../fx/Effects';
import type { Projectiles } from '../weapons/Projectiles';
import type { Rockets } from '../weapons/Rockets';
import type { Structures } from '../world/Structures';
import { type Act, type Cut, type Flight, type Frame } from './Tape';
import { PLAYER, TEAMS } from './Match';

const UP = new Vector3(0, 1, 0);

interface Stage { physics: Physics; fx: Effects; projectiles: Projectiles; rockets: Rockets; structures: Structures; ragdolls: RagdollPool; camera: PerspectiveCamera }

/** Shows a cut again: slower where it matters, and from where it can be seen best. */
export class Replay {
  readonly group = new Group();
  /** How fast it runs right now. */
  rate = 1;
  /** The picture has jumped: nothing may be smeared or blended over from the last one. */
  jumped = true;
  private cut: Cut | null = null;
  private t = 0;
  private acts: Act[] = [];
  private readonly ghosts = new Map<BotModel, BotModel>();
  private you: BotModel | null = null;
  private down = false;
  private readonly lines: Line[];
  private readonly eye = new Vector3();
  private readonly look = new Vector3();
  private view = '';
  private stand: Vector3 | null = null;
  private turn = 0;
  private readonly flown = new Map<Flight, Vector3>();

  constructor(private readonly stage: Stage) {
    const rope = new LineBasicMaterial({ color: new Color('#1c1d20') });
    this.lines = [0, 1].map(() => {
      const l = new Line(new BufferGeometry().setAttribute('position', new BufferAttribute(new Float32Array(6), 3)), rope);
      l.frustumCulled = false;
      l.visible = false;
      return l;
    });
    this.group.add(...this.lines);
  }

  get playing(): boolean { return this.cut !== null; }

  start(cut: Cut, teams: boolean): void {
    this.stop();
    this.cut = cut;
    this.t = cut.from;
    this.rate = 1;
    this.view = '';
    this.turn = 0;
    this.stand = null;
    this.down = false;
    const { structures, camera } = this.stage;
    if (cut.falls.length) structures.rewind(cut.falls);
    this.acts = [...cut.acts, ...cut.falls.map((f) => ({ t: f.t, run: () => structures.fell(f.building, f.by) }))].sort((a, b) => a.t - b.t);
    for (const f of cut.frames) {
      for (const [m, p] of f.cast) if (!this.ghosts.has(m)) {
        const g = BotModel.ghost(m);
        g.weapon.geometry = p.gun;
        this.ghosts.set(m, g);
        this.group.add(g.root);
      }
    }
    this.you = new BotModel('raider', teams ? TEAMS[0] : undefined);
    this.group.add(this.you.root);
    camera.fov = 58;
    camera.updateProjectionMatrix();
  }

  stop(): void {
    for (const g of this.ghosts.values()) g.root.removeFromParent();
    this.ghosts.clear();
    this.you?.root.removeFromParent();
    this.you = null;
    for (const l of this.lines) l.visible = false;
    this.flown.clear();
    this.stage.rockets.show([]);
    this.stage.projectiles.show([]);
    this.cut = null;
    this.acts = [];
    this.rate = 1;
  }

  /** `dt` in real seconds. False once it is over. */
  update(dt: number): boolean {
    const { cut } = this;
    if (!cut) return false;
    this.jumped = false;
    this.rate = damp(this.rate, this.pace(cut), 9, dt);
    this.t += dt * this.rate;
    while (this.acts[0] && this.acts[0].t <= this.t) (this.acts.shift() as Act).run();
    this.pose(cut, dt * this.rate);
    this.fly(cut);
    this.film(cut, dt);
    return this.t < cut.to;
  }

  // ------------------------------------------------------------------ time

  /** The shot or the rocket that did it. */
  private chased(cut: Cut): { t0: number; t1: number; at: (t: number) => Vector3; dir: Vector3 } | null {
    const { play } = cut;
    if (play.how === 'shot') {
      const b = cut.bullets.filter((s) => s.owner === play.by && Math.abs(s.t1 - play.t) < 0.12 && s.to.distanceTo(play.where) < 3).pop();
      if (!b || b.from.distanceTo(b.to) < 6) return null;
      return { t0: b.t0, t1: b.t1, dir: b.to.clone().sub(b.from).normalize(), at: (t) => b.from.clone().lerp(b.to, clamp((t - b.t0) / Math.max(1e-3, b.t1 - b.t0), 0, 1)) };
    }
    if (play.how !== 'rocket') return null;
    const r = cut.flights.filter((f) => f.owner === play.by && Math.abs((f.path[f.path.length - 1] as { t: number }).t - play.t) < 0.15).pop();
    if (!r) return null;
    const [a, z] = [r.path[0] as Flight['path'][0], r.path[r.path.length - 1] as Flight['path'][0]];
    return { t0: a.t, t1: z.t, dir: z.at.clone().sub(a.at).normalize(), at: (t) => along(r, t).at };
  }

  private pace(cut: Cut): number {
    const { play } = cut;
    const rel = this.t - play.t;
    if (play.how === 'fall') return this.t < (cut.falls[0]?.t ?? play.t) + 0.9 ? 1 : 0.62;
    const c = this.chased(cut);
    // A flight takes about as long to watch however short it was.
    if (c && this.t >= c.t0 && this.t < c.t1) return clamp((c.t1 - c.t0) / (play.how === 'rocket' ? 1.7 : 1), 0.03, 0.6);
    if (rel < -0.4) return 1;
    return rel < 0.45 ? 0.24 : play.how === 'rocket' ? 0.9 : 0.6;
  }

  // ------------------------------------------------------------------ people

  private pose(cut: Cut, dt: number): void {
    const i = Math.max(1, cut.frames.findIndex((f) => f.t > this.t));
    const [a, b] = [cut.frames[i - 1], cut.frames[i] ?? cut.frames[i - 1]] as [Frame | undefined, Frame | undefined];
    if (!a || !b) return;
    const k = clamp((this.t - a.t) / Math.max(1e-3, b.t - a.t), 0, 1);
    const { camera, ragdolls } = this.stage;
    for (const [m, g] of this.ghosts) {
      const [p, q] = [a.cast.get(m), b.cast.get(m)];
      g.root.visible = !!p;
      if (!p) continue;
      g.place(p.data, q?.data ?? p.data, k);
      g.weapon.geometry = p.gun;
      g.look(g.nodes.torso.position.distanceTo(camera.position));
    }
    const { you } = this;
    if (!you || this.down) return;
    const me = a.me;
    if (!me.alive) {
      // The body is let go where it was hit.
      this.down = true;
      for (const l of this.lines) l.visible = false;
      const push = cut.play.victim ? new Vector3() : cut.play.where.clone().sub(this.look).setY(0).normalize().multiplyScalar(2);
      ragdolls.spawn(you, me.vel.clone(), push, 'torso', cut.play.how === 'rocket' && !cut.play.victim ? 'pieces' : 'whole', me.at.clone().setY(me.at.y + 1.1));
      you.root.removeFromParent();
      return;
    }
    you.root.position.lerpVectors(me.at, b.me.at, k);
    you.root.rotation.y = me.yaw;
    const [s, c] = [Math.sin(me.yaw), Math.cos(me.yaw)];
    const v = me.vel;
    const reeling = me.lines.some(Boolean);
    you.animate(dt, {
      speed: Math.hypot(v.x, v.z), strafe: v.x * c - v.z * s, forward: -(v.x * s + v.z * c), climb: v.y, crouch: 0, pitch: me.pitch, airborne: me.airborne,
      firing: +me.firing, aim: 1, zip: +reeling,
    });
    you.look(you.root.position.distanceTo(camera.position));
    you.root.updateMatrixWorld();
    this.lines.forEach((l, side) => {
      const to = me.lines[side];
      l.visible = !!to;
      if (!to) return;
      const p = l.geometry.getAttribute('position') as BufferAttribute;
      const from = you.lineStart(side as 0 | 1);
      p.setXYZ(0, from.x, from.y, from.z);
      p.setXYZ(1, to.x, to.y, to.z);
      p.needsUpdate = true;
    });
  }

  private fly(cut: Cut): void {
    const { projectiles, rockets, fx } = this.stage;
    const { t } = this;
    projectiles.show(cut.bullets.filter((b) => t >= b.t0 && t < b.t1).map((b) => {
      const k = (t - b.t0) / Math.max(1e-3, b.t1 - b.t0);
      const head = b.from.clone().lerp(b.to, k);
      return { head, tail: head.clone().lerp(b.from, Math.min(1, 1.6 / Math.max(0.1, head.distanceTo(b.from)))), rgb: b.rgb, width: b.width };
    }));
    const live = cut.flights.filter((r) => t >= (r.path[0] as { t: number }).t && t < (r.path[r.path.length - 1] as { t: number }).t);
    rockets.show(live.map((r) => {
      const now = along(r, t);
      const last = this.flown.get(r) ?? now.at.clone();
      const way = now.at.distanceTo(last);
      for (let d = 0; d < way; d += 0.35) fx.rocketTrail(now.at.clone().lerp(last, d / way).addScaledVector(now.dir, -0.45), now.dir, true);
      this.flown.set(r, now.at.clone());
      return { ...now, spin: t * 30 };
    }));
  }

  // ------------------------------------------------------------------ camera

  private film(cut: Cut, dt: number): void {
    const { camera } = this.stage;
    const { play } = cut;
    const chase = this.chased(cut);
    const victim = this.middle(play.victim) ?? play.where;
    const killer = play.by === PLAYER ? this.you && !this.down ? this.you.root.position.clone().setY(this.you.root.position.y + 1.1) : null : this.middle(play.killer);
    let view = 'round';
    const eye = new Vector3();
    const look = new Vector3();
    if (play.how === 'fall') {
      view = 'wide';
      const b = this.stage.structures.buildings[cut.falls[0]?.building ?? -1];
      if (b) {
        look.set((b.core.min[0] + b.core.max[0]) / 2, b.core.max[1] * (0.42 - 0.2 * smoothstep(cut.falls[0]!.t + 1, cut.to, this.t)), (b.core.min[2] + b.core.max[2]) / 2);
        this.stand ??= this.outlook(cut.falls[0]!.building, look, b.core);
        if (this.stand) eye.copy(this.stand).addScaledVector(look.clone().sub(this.stand).setY(0).normalize(), (this.t - cut.from) * 0.35);
      } else look.copy(play.where);
    } else if (chase && this.t >= chase.t0 && this.t < chase.t1) {
      view = 'chase';
      const at = chase.at(this.t);
      const side = new Vector3().crossVectors(chase.dir, UP).normalize();
      const back = play.how === 'rocket' ? 2.6 : 1.9;
      eye.copy(at).addScaledVector(chase.dir, -back).addScaledVector(side, back * 0.24).setY(at.y + back * 0.2);
      look.copy(at).addScaledVector(chase.dir, 6);
    } else if (killer && chase && this.t < chase.t0) {
      view = 'behind';
      const to = victim.clone().sub(killer).setY(0).normalize();
      const side = new Vector3().crossVectors(to, UP).normalize();
      eye.copy(this.clear(killer.clone().setY(killer.y + 0.5), killer.clone().addScaledVector(to, -2.5).addScaledVector(side, 0.95).setY(killer.y + 0.8)));
      look.copy(killer).addScaledVector(side, 0.35).lerp(victim, 0.55);
    }
    if (view === 'round' || (view === 'wide' && !this.stand)) {
      view = 'round';
      this.turn += dt * 0.28;
      look.copy(victim);
      const from = chase ? chase.dir.clone().negate() : killer && killer.distanceTo(victim) > 1 ? killer.clone().sub(victim).normalize() : new Vector3(0.6, 0, 0.8);
      const r = play.how === 'rocket' ? 14 : 3.6;
      if (!this.stand || this.view !== 'round') this.stand = this.around(look, Math.atan2(from.z, from.x), r);
      const off = this.stand.clone().sub(look).applyAxisAngle(UP, this.turn);
      eye.copy(this.clear(look, look.clone().add(off)));
    }
    const jump = view !== this.view;
    this.view = view;
    if (jump) { this.eye.copy(eye); this.look.copy(look); this.jumped = true; } else {
      const k = 1 - Math.exp(-(view === 'chase' ? 60 : 7) * dt);
      this.eye.lerp(eye, k);
      this.look.lerp(look, k);
    }
    camera.position.copy(this.eye);
    camera.up.copy(UP);
    camera.lookAt(this.look);
    camera.updateMatrixWorld();
  }

  private middle(m: BotModel | null): Vector3 | null {
    const g = m && this.ghosts.get(m);
    return g?.root.visible ? g.nodes.torso.position.clone().setY(g.nodes.torso.position.y + 0.25) : null;
  }

  /** As far from `look` towards `want` as the walls let it. */
  private clear(look: Vector3, want: Vector3): Vector3 {
    const way = want.clone().sub(look);
    const d = way.length();
    const hit = this.stage.physics.raycast(look, way.divideScalar(d), d + 0.3, Layer.STATIC);
    return hit ? look.clone().addScaledVector(way, Math.max(0.4, hit.distance - 0.3)) : want;
  }

  /** The place around somebody, at `r`, with the most room, preferably from where the shot came. */
  private around(look: Vector3, angle: number, r: number): Vector3 {
    let best = look.clone().add(new Vector3(r, 1.5, 0));
    let most = -1;
    for (let i = 0; i < 12; i++) {
      const a = angle + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 0.52 + 0.5;
      const at = this.clear(look, look.clone().add(new Vector3(Math.cos(a) * r, r * 0.3, Math.sin(a) * r)));
      const room = at.distanceTo(look) - i * 0.12;
      if (room > most) { most = room; best = at; }
    }
    return best;
  }

  /** A place in the air, clear of the roofs, from where a building can be seen from bottom to top. */
  private outlook(building: number, mid: Vector3, b: { min: readonly number[]; max: readonly number[] }): Vector3 | null {
    const { physics, structures } = this.stage;
    const height = b.max[1] as number;
    const wide = Math.hypot((b.max[0] as number) - (b.min[0] as number), (b.max[2] as number) - (b.min[2] as number)) / 2;
    const near = Math.max(height * 0.95, wide * 1.1) + wide * 0.6 + 6;
    const down = UP.clone().negate();
    let best: Vector3 | null = null;
    let score = -Infinity;
    for (let i = 0; i < 24; i++) {
      const a = (i / 24) * Math.PI * 2;
      for (const far of [1, 1.3]) for (const over of [0, 1, 2, 3]) {
        const at = new Vector3(mid.x + Math.cos(a) * near * far, height * 0.45 + 5 + over * (4 + height * 0.25), mid.z + Math.sin(a) * near * far);
        const under = physics.raycast(at.clone().setY(at.y + 60), down, 120, Layer.STATIC);
        if (!under || under.distance < 62) continue;
        let seen = 0;
        for (const part of [0.12, 0.35, 0.6, 0.85]) for (const side of [-0.5, 0, 0.5]) {
          const to = new Vector3(mid.x - Math.sin(a) * wide * side, height * part, mid.z + Math.cos(a) * wide * side).sub(at);
          const reach = to.length();
          const hit = physics.raycast(at, to.divideScalar(reach), reach + 1, Layer.STATIC);
          if (hit && structures.at(hit.handle) === building) seen++;
        }
        const s = seen * 5 - (far - 1) * 10 - over * 2.2;
        if (seen && s > score) { score = s; best = at; }
      }
    }
    return best;
  }
}

function along(r: Flight, t: number): { at: Vector3; dir: Vector3 } {
  const i = Math.max(1, r.path.findIndex((p) => p.t > t));
  const [a, b] = [r.path[i - 1], r.path[i] ?? r.path[i - 1]] as [Flight['path'][0], Flight['path'][0]];
  const k = clamp((t - a.t) / Math.max(1e-3, b.t - a.t), 0, 1);
  return { at: a.at.clone().lerp(b.at, k), dir: a.dir.clone().lerp(b.dir, k).normalize() };
}
