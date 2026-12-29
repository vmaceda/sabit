import type { EventBus, KillInfo } from '../core/EventBus';

export interface KillContext extends KillInfo {
  speed: number;
  zipping: boolean;
  airborne: boolean;
  bulletTime: boolean;
}

export interface KillScore {
  points: number;
  notes: string[];
  /** Kills within the multi-kill window, including this one. */
  chain: number;
  firstBlood: boolean;
  aerial: boolean;
  time: boolean;
  demolition: boolean;
  streaker: boolean;
}

const CHAIN_WINDOW = 4.5;

/** Medal rules and score for each elimination. */
export class Accolades {
  score = 0;
  kills = 0;
  headshots = 0;
  streak = 0;
  bestStreak = 0;
  readonly medals = new Map<string, number>();
  private first = false;
  private chain = 0;
  private chainAt = -99;
  private readonly shown = new Map<string, number>();

  constructor(private readonly events: EventBus) {}

  reset(): void {
    this.score = this.kills = this.headshots = this.streak = this.bestStreak = this.chain = 0;
    this.first = false;
    this.chainAt = -99;
    this.medals.clear();
    this.shown.clear();
  }

  death(): void {
    this.streak = 0;
    this.chain = 0;
  }

  award(points: number): void {
    this.score += points;
  }

  kill(k: KillContext, now: number): KillScore {
    this.kills++;
    this.streak++;
    this.bestStreak = Math.max(this.bestStreak, this.streak);
    this.chain = now - this.chainAt < CHAIN_WINDOW ? this.chain + 1 : 1;
    this.chainAt = now;
    let points = 100;
    const notes: string[] = [];
    const add = (p: number, note: string): void => { points += p; notes.push(note); };
    if (k.headshot) { this.headshots++; add(50, 'Headshot'); }
    if (k.weapon === 'melee') add(75, 'Tactical strike');
    const firstBlood = !this.first;
    this.first = true;
    const aerial = k.zipping && k.speed > 20;
    const time = k.bulletTime;
    const demolition = k.throughCover;
    const streaker = this.streak > 0 && this.streak % 5 === 0;
    if (firstBlood) { add(100, 'First blood'); this.medal('first-blood', 'First Blood', 'Opened the scoring', now); }
    if (aerial) { add(100, 'Aerial'); this.medal('aerial-ace', 'Aerial Ace', `Kill at ${Math.round(k.speed)} m/s`, now); }
    else if (k.airborne) add(25, 'Mid-air');
    if (time) { add(50, 'Bullet Time'); this.medal('time-bender', 'Time Bender', 'Kill in Bullet Time', now); }
    if (demolition) { add(75, 'Through cover'); this.medal('demolitionist', 'Demolitionist', k.weapon === 'explosion' ? 'Kill with an explosion' : 'Kill through cover', now); }
    if (streaker) { add(150, `${this.streak} streak`); this.medal('streaker', 'Streaker', `${this.streak} kills without dying`, now); }
    if (this.chain > 1) add(50 * (this.chain - 1), this.chain === 2 ? 'Double kill' : this.chain === 3 ? 'Triple kill' : `Multi kill x${this.chain}`);
    this.score += points;
    return { points, notes, chain: this.chain, firstBlood, aerial, time, demolition, streaker };
  }

  private medal(id: string, name: string, detail: string, now: number): void {
    this.medals.set(id, (this.medals.get(id) ?? 0) + 1);
    // Count every one, but do not replay the same banner back to back.
    if (now - (this.shown.get(id) ?? -99) < 6) return;
    this.shown.set(id, now);
    this.events.emit('medal', { id, name, detail });
  }
}
