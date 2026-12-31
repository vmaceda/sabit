import type { BotKind } from '../ai/BotManager';

export type VersusMode = 'deathmatch' | 'teams' | 'demolition';

/** The player's number. Bots are 0 and up. */
export const PLAYER = -1;

export interface Team {
  name: string;
  color: string;
  /** Shown next to the color, so teams can be told apart without it. */
  shape: 'circle' | 'diamond';
}

/** Side 0 is always the player's. */
export const TEAMS: readonly [Team, Team] = [
  { name: 'Eagles', color: '#22a3a0', shape: 'circle' },
  { name: 'Crocs', color: '#e8711a', shape: 'diamond' },
];

export interface VersusRules {
  teams: boolean;
  /** Kills that win the match. In a demolition, percent of the building. */
  target: number;
  seconds: number;
  respawn: number;
}

export const VERSUS: Record<VersusMode, VersusRules> = {
  deathmatch: { teams: false, target: 25, seconds: 480, respawn: 3 },
  teams: { teams: true, target: 50, seconds: 600, respawn: 4 },
  /** Per round. */
  demolition: { teams: true, target: 100, seconds: 180, respawn: 4 },
};

const OVERTIME = 60;
/** Damage this recent earns an assist, seconds. */
const ASSIST_WINDOW = 8;
const ASSIST_DAMAGE = 20;
const NAMES = ['Rico', 'Maya', 'Dante', 'Luz', 'Paco', 'Nina', 'Santi', 'Ivy', 'Marco', 'Bea', 'Gio'];
const FREE_FOR_ALL: BotKind[] = ['enforcer', 'raider', 'enforcer', 'marksman', 'enforcer', 'raider', 'enforcer'];
const MATES: BotKind[] = ['enforcer', 'raider', 'enforcer', 'marksman', 'enforcer'];
const RIVALS: BotKind[] = ['enforcer', 'raider', 'enforcer', 'marksman', 'enforcer', 'enforcer'];

export interface Fighter {
  id: number;
  name: string;
  /** Null for the player. */
  kind: BotKind | null;
  side: number;
  kills: number;
  deaths: number;
  assists: number;
  alive: boolean;
  /** Seconds until the next respawn. */
  wait: number;
}

export type MatchCue = 'leadTaken' | 'leadLost' | 'tied' | 'tenToGo' | 'lastMinute' | 'suddenDeath' | 'teamWipe';

/** Scores, clock and winner of a deathmatch. Knows nothing about the world, so the rules can be tested on their own. */
export class Match {
  readonly rules: VersusRules;
  readonly fighters: Fighter[] = [];
  readonly scores: number[];
  timeLeft: number;
  /** Extra time after a tie. */
  sudden = false;
  over = false;
  /** Winning side, or null for a draw. */
  winner: number | null = null;
  readonly mode: VersusMode;
  protected clock = 0;
  private hits: { by: number; victim: number; amount: number; at: number }[] = [];
  private standing = 0;
  protected readonly said = new Map<MatchCue, number>();

  constructor(mode: VersusMode) {
    this.mode = mode;
    this.rules = VERSUS[mode];
    this.timeLeft = this.rules.seconds;
    this.add(PLAYER, 'You', null, 0);
    if (this.rules.teams) {
      for (const k of MATES) this.addBot(k, 0);
      for (const k of RIVALS) this.addBot(k, 1);
      this.scores = [0, 0];
    } else {
      FREE_FOR_ALL.forEach((k, i) => this.addBot(k, i + 1));
      this.scores = this.fighters.map(() => 0);
    }
  }

  private addBot(kind: BotKind, side: number): void {
    const id = this.fighters.length - 1;
    this.add(id, NAMES[id] ?? `Fighter ${id}`, kind, side);
  }

  private add(id: number, name: string, kind: BotKind | null, side: number): void {
    this.fighters.push({ id, name, kind, side, kills: 0, deaths: 0, assists: 0, alive: false, wait: 0 });
  }

  get(id: number): Fighter {
    return this.fighters[id + 1] as Fighter;
  }

  get you(): Fighter {
    return this.get(PLAYER);
  }

  friends(a: number, b: number): boolean {
    return a !== b && this.get(a).side === this.get(b).side;
  }

  hurt(by: number, victim: number, amount: number): void {
    if (by === victim || this.friends(by, victim)) return;
    this.hits = this.hits.filter((h) => this.clock - h.at < ASSIST_WINDOW);
    this.hits.push({ by, victim, amount, at: this.clock });
  }

  /** Counts a death, and the kill unless it was the victim's own doing. */
  kill(by: number, victim: number): { scored: boolean; assists: number[]; cues: MatchCue[] } {
    const v = this.get(victim);
    if (this.over || !v.alive) return { scored: false, assists: [], cues: [] };
    v.alive = false;
    v.wait = this.rules.respawn;
    v.deaths++;
    const dealt = new Map<number, number>();
    for (const h of this.hits) {
      if (h.victim === victim && h.by !== by && this.clock - h.at < ASSIST_WINDOW) dealt.set(h.by, (dealt.get(h.by) ?? 0) + h.amount);
    }
    this.hits = this.hits.filter((h) => h.victim !== victim);
    const cues: MatchCue[] = [];
    const scored = by !== victim && !this.friends(by, victim);
    const assists: number[] = [];
    if (scored) {
      const k = this.get(by);
      k.kills++;
      for (const [id, amount] of dealt) if (amount >= ASSIST_DAMAGE && (!this.rules.teams || this.friends(id, by))) { this.get(id).assists++; assists.push(id); }
      cues.push(...this.score(k.side));
    }
    if (!this.over && this.rules.teams && this.fighters.every((f) => f.side !== v.side || !f.alive)) this.say(cues, 'teamWipe', 30);
    return { scored, assists, cues };
  }

  /** A kill for this side. */
  protected score(side: number): MatchCue[] {
    const cues: MatchCue[] = [];
    const score = ++this.scores[side]!;
    const lead = this.leader();
    if (score >= this.rules.target || (this.sudden && lead !== null)) this.end(score >= this.rules.target ? side : lead);
    else {
      if (score === this.rules.target - 10) this.say(cues, 'tenToGo', Infinity);
      this.compare(cues);
    }
    return cues;
  }

  /** The clock has run out. */
  protected timeUp(): MatchCue[] {
    const cues: MatchCue[] = [];
    const lead = this.leader();
    if (lead !== null || this.sudden) this.end(lead);
    else {
      this.sudden = true;
      this.timeLeft = OVERTIME;
      this.say(cues, 'suddenDeath', Infinity);
    }
    return cues;
  }

  /** `real` runs the match clock and the player's respawn, `world` everybody else's. Returns who is due back. */
  tick(real: number, world: number): { due: number[]; cues: MatchCue[] } {
    const cues: MatchCue[] = [];
    if (this.over) return { due: [], cues };
    this.clock += real;
    this.timeLeft -= real;
    if (this.timeLeft <= 0) {
      cues.push(...this.timeUp());
      if (this.over || !this.sudden) return { due: [], cues };
    } else if (this.timeLeft <= 60 && !this.sudden) this.say(cues, 'lastMinute', Infinity);
    const due: number[] = [];
    for (const f of this.fighters) {
      if (f.alive) continue;
      f.wait -= f.id === PLAYER ? real : world;
      if (f.wait <= 0) due.push(f.id);
    }
    return { due, cues };
  }

  /** The side alone in front, or null while the top score is shared. */
  leader(): number | null {
    const top = Math.max(...this.scores);
    const at = this.scores.indexOf(top);
    return this.scores.indexOf(top, at + 1) < 0 ? at : null;
  }

  /** Best first: kills, then fewest deaths, then assists. */
  ranking(side?: number): Fighter[] {
    return this.fighters.filter((f) => side === undefined || f.side === side).sort((a, b) => b.kills - a.kills || a.deaths - b.deaths || b.assists - a.assists);
  }

  /** Best score among the other sides. */
  rivalSide(): number {
    let best = 1;
    this.scores.forEach((s, i) => { if (i > 0 && s > (this.scores[best] as number)) best = i; });
    return best;
  }

  /** A new round: what was called out may be called out again. */
  protected renew(): void { this.said.clear(); }

  protected end(winner: number | null): void {
    this.over = true;
    this.winner = winner;
  }

  /** Calls out changes at the top as the player's side sees them. */
  private compare(cues: MatchCue[]): void {
    const now = Math.sign((this.scores[0] as number) - (this.scores[this.rivalSide()] as number));
    const before = this.standing;
    this.standing = now;
    // The first few kills swap the lead constantly.
    if (now === before || this.scores.reduce((a, b) => a + b, 0) < 5) return;
    if (now > 0) this.say(cues, 'leadTaken', 20);
    else if (now < 0) this.say(cues, 'leadLost', 20);
    else if (this.rules.teams) this.say(cues, 'tied', 25);
  }

  protected say(cues: MatchCue[], cue: MatchCue, gap: number): void {
    const last = this.said.get(cue);
    if (last !== undefined && this.clock - last < gap) return;
    this.said.set(cue, this.clock);
    cues.push(cue);
  }
}
