import type { Building } from '../world/Buildings';
import { Match, type MatchCue } from './Match';

/** What a round ended with, and what comes next. */
export type RoundEvent = 'felled' | 'held' | 'swap';

/** Seconds to look at the ruin before the sides swap. */
const BREAK = 8;

/**
 * One building, two rounds. The Eagles try to bring it down first, then the Crocs get their turn at the same building, whole again.
 * The score is how much of it a side tore down, in percent. When the first side brings it down, the other has to be at least as fast.
 */
export class Demolition extends Match {
  round: 1 | 2 = 1;
  /** Seconds until the second round, while they last. */
  pause = 0;
  /** Seconds the first side took, when it brought the building down. */
  toBeat: number | null = null;
  readonly events: RoundEvent[] = [];

  constructor() {
    super('demolition');
  }

  /** The side that is tearing it down. */
  get attackers(): 0 | 1 { return this.round === 1 ? 0 : 1; }

  /** `share` of the building is gone. */
  damage(share: number): void {
    if (this.over || this.pause > 0) return;
    const side = this.attackers;
    this.scores[side] = Math.max(this.scores[side] as number, share >= 1 ? 100 : Math.min(99, Math.round(share * 100)));
    if (share >= 1) {
      this.events.push('felled');
      if (side === 0) { this.toBeat = this.rules.seconds - this.timeLeft; this.rest(); } else this.end(1);
    } else if (side === 1 && this.toBeat === null && (this.scores[1] as number) > (this.scores[0] as number)) this.end(1);
  }

  protected override score(): MatchCue[] { return []; }

  protected override timeUp(): MatchCue[] {
    this.events.push('held');
    if (this.round === 1) this.rest();
    else {
      const [a, b] = this.scores as [number, number];
      this.end(a === b ? null : a > b ? 0 : 1);
    }
    return [];
  }

  override tick(real: number, world: number): { due: number[]; cues: MatchCue[] } {
    if (this.pause > 0 && !this.over) {
      this.pause -= real;
      if (this.pause > 0) return { due: [], cues: [] };
      this.pause = 0;
      this.round = 2;
      this.timeLeft = Math.max(20, this.toBeat ?? this.rules.seconds);
      this.renew();
      // A short round starts in its last minute: no need to say so.
      if (this.timeLeft <= 65) this.said.set('lastMinute', this.clock);
      for (const f of this.fighters) f.wait = 0;
      this.events.push('swap');
      return { due: [], cues: [] };
    }
    return super.tick(real, world);
  }

  private rest(): void {
    this.pause = BREAK;
    this.timeLeft = 0;
  }
}

/** The building to fight over: a big one near the middle, one of the best few so that it is not always the same. Null where nothing can fall. */
export function pickTarget(buildings: readonly Building[], random: () => number = Math.random): number | null {
  const worth = buildings.map((b, i) => {
    const [w, h, d] = [0, 1, 2].map((k) => (b.max[k] as number) - (b.min[k] as number)) as [number, number, number];
    const [x, z] = [(b.min[0] + b.max[0]) / 2, (b.min[2] + b.max[2]) / 2];
    return { i, score: w < 5 || d < 5 || h < 8 ? -1 : Math.min(1, (w * d) / 180) + Math.min(1, h / 18) - Math.hypot(x, z) / 32 };
  }).filter((w) => w.score > -1).sort((a, b) => b.score - a.score).slice(0, 4);
  return worth[Math.floor(random() * worth.length)]?.i ?? null;
}
