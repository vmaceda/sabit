import { type BufferGeometry, Color, Vector3 } from 'three';
import type { BotModel } from '../ai/BotModel';
import type { WeaponId } from '../weapons/WeaponDefs';
import { PLAYER } from './Match';

/** Seconds that are kept, and pictures a second. */
const KEEP = 10;
const RATE = 30;

/** Where one body was: every part of it, and what it held. */
export interface Pose { data: Float32Array; gun: BufferGeometry }
/** The player has no body of his own in the world: this is enough to give him one. */
export interface Me { at: Vector3; vel: Vector3; yaw: number; pitch: number; airborne: boolean; alive: boolean; firing: boolean; weapon: WeaponId; lines: (Vector3 | null)[] }
export interface Frame { t: number; cast: Map<BotModel, Pose>; me: Me }
export interface Bullet { owner: number; from: Vector3; to: Vector3; t0: number; t1: number; rgb: Color; width: number }
export interface Flight { owner: number; path: { t: number; at: Vector3; dir: Vector3 }[] }
export interface Act { t: number; run: () => void }
/** A building that came down, and the holes it had by then. */
export interface Fall { t: number; building: number; by: number; bites: { at: Vector3; normal: Vector3 }[] }

/** Something worth seeing again. */
export interface Play {
  t: number;
  by: number;
  killer: BotModel | null;
  /** Null when it was the player, or nobody. */
  victim: BotModel | null;
  where: Vector3;
  how: 'shot' | 'rocket' | 'fall' | 'other';
  score: number;
  text: string;
}
export interface Cut { play: Play; from: number; to: number; frames: Frame[]; bullets: Bullet[]; flights: Flight[]; acts: Act[]; falls: Fall[] }

/** How good a kill was. */
export function rate(k: { how: Play['how']; headshot: boolean; distance: number; airborne: boolean; player: boolean; streak: number }): number {
  return ({ shot: 1, other: 2, rocket: 4, fall: 7 }[k.how]) + +k.headshot + (k.how === 'shot' && k.distance > 45 ? 2 : 0) + 2 * +k.airborne + 2.5 * +k.player + 2.5 * Math.min(4, k.streak);
}

/** Seconds before and after a play that belong to it. */
export const SPAN: Record<Play['how'], [number, number]> = { shot: [2, 1.3], rocket: [2.8, 1.6], other: [2, 1.3], fall: [3.2, 4.4] };

/** Remembers the last seconds of a match, and the best thing that happened in it. */
export class Tape {
  t = 0;
  on = false;
  best: Cut | null = null;
  /** The latest play, whatever it was worth. */
  last: Play | null = null;
  private waiting: Play[] = [];
  private frames: Frame[] = [];
  private bullets: Bullet[] = [];
  private flights: Flight[] = [];
  private acts: Act[] = [];
  private falls: Fall[] = [];
  private next = 0;

  clear(): void {
    this.t = this.next = 0;
    this.best = this.last = null;
    this.waiting = [];
    this.frames = [];
    this.bullets = [];
    this.flights = [];
    this.acts = [];
    this.falls = [];
  }

  /** World time goes on. */
  tick(dt: number): void {
    if (!this.on) return;
    this.t += dt;
    for (const p of this.waiting.filter((w) => this.t >= w.t + SPAN[w.how][1])) {
      this.waiting.splice(this.waiting.indexOf(p), 1);
      if (!this.best || p.score > this.best.play.score) this.best = this.cut(p);
    }
  }

  /** Is it time for another picture? */
  get due(): boolean { return this.on && this.t >= this.next; }

  shoot(f: Omit<Frame, 't'>): void {
    this.next = this.t + 1 / RATE - 0.004;
    this.frames.push({ t: this.t, ...f });
    const old = this.t - KEEP;
    while (this.frames[0] && this.frames[0].t < old) this.frames.shift();
    if (this.bullets[0] && this.bullets[0].t0 < old - 1) this.bullets = this.bullets.filter((b) => b.t1 > old);
    if (this.acts[0] && this.acts[0].t < old - 1) this.acts = this.acts.filter((a) => a.t > old);
    this.flights = this.flights.filter((r) => (r.path[r.path.length - 1]?.t ?? this.t) > old);
    this.falls = this.falls.filter((r) => r.t > old);
  }

  bullet(owner: number, from: Vector3, rgb: Color, width: number): Bullet | null {
    if (!this.on) return null;
    const b: Bullet = { owner, from: from.clone(), to: from.clone(), t0: this.t, t1: this.t, rgb: rgb.clone(), width };
    this.bullets.push(b);
    return b;
  }

  flight(owner: number): Flight | null {
    if (!this.on) return null;
    const r: Flight = { owner, path: [] };
    this.flights.push(r);
    return r;
  }

  /** Has a rocket of theirs just landed? */
  rocketed(owner: number): boolean {
    return this.flights.some((r) => r.owner === owner && r.path.length > 1 && this.t - (r.path[r.path.length - 1] as { t: number }).t < 0.1);
  }

  fall(building: number, by: number, bites: Fall['bites']): void {
    if (this.on) this.falls.push({ t: this.t, building, by, bites });
  }

  /** From now on whatever `method` of `on` does is also remembered, to be done again. */
  tap<K extends string>(on: { [P in K]: (...args: never[]) => void }, method: K): void {
    const run = on[method].bind(on) as (...args: unknown[]) => void;
    (on as Record<string, unknown>)[method] = (...args: unknown[]): void => {
      if (this.on) {
        const kept = args.map((a) => (a instanceof Vector3 ? a.clone() : a));
        this.acts.push({ t: this.t, run: () => run(...kept.map((a) => (a instanceof Vector3 ? a.clone() : a))) });
      }
      run(...args);
    };
  }

  note(p: Omit<Play, 't'>): void {
    if (!this.on) return;
    this.last = { t: this.t, ...p };
    this.waiting.push(this.last);
  }

  /** From when on those in a play were there without a break: nobody is shown before he came back into the match. */
  private since(play: Play): number {
    const me = play.by === PLAYER || (!play.victim && play.how !== 'fall');
    let next: Frame | null = null;
    for (let i = this.frames.length - 1; i >= 0; i--) {
      const f = this.frames[i] as Frame;
      if (f.t > play.t) continue;
      const gone = (play.killer && !f.cast.has(play.killer)) || (play.victim && !f.cast.has(play.victim));
      // At the very moment of the kill he may be down already.
      const away = me && ((!f.me.alive && f.t < play.t - 0.1) || (next && f.me.at.distanceTo(next.me.at) > 5));
      if (gone || away) return next?.t ?? 0;
      next = f;
    }
    return 0;
  }

  /** The seconds around a play, as far as they are still there. */
  cut(play: Play): Cut {
    const [before, after] = SPAN[play.how];
    const fall = play.how === 'fall' ? this.falls.find((f) => f.t <= play.t + 0.1 && f.t > play.t - 6) : undefined;
    const from = Math.max((fall ? fall.t : play.t) - (fall ? 1.8 : before), this.frames[0]?.t ?? 0, fall ? 0 : Math.min(this.since(play), play.t - 0.6));
    const to = Math.min(play.t + (fall ? Math.max(1.2, after - (play.t - fall.t)) : after), this.t);
    return {
      play, from, to,
      frames: this.frames.filter((f) => f.t > from - 0.1 && f.t < to + 0.1),
      bullets: this.bullets.filter((b) => b.t1 > from && b.t0 < to),
      flights: this.flights.filter((r) => r.path.length > 1 && (r.path[r.path.length - 1] as { t: number }).t > from && (r.path[0] as { t: number }).t < to),
      acts: this.acts.filter((a) => a.t >= from && a.t <= to),
      falls: this.falls.filter((f) => f.t >= from && f.t <= to),
    };
  }
}
