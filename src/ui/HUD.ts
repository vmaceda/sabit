import { type PerspectiveCamera, Vector3 } from 'three';
import type { Threat } from '../ai/BotManager';
import type { Speaker } from '../audio/CommentatorSystem';
import { clamp } from '../core/math';
import { GAS_CHARGES, MAX_ARMOR, MAX_HEALTH, type PlayerController } from '../player/PlayerController';
import type { BulletTimeSystem } from '../player/BulletTimeSystem';
import type { ZipLineSystem } from '../player/ZipLineSystem';
import type { WeaponSystem } from '../weapons/WeaponSystem';
import { GRENADE_KINDS } from '../fx/BlastAssets';
import { type ArmorSystem, MAX_PLATES } from '../weapons/ArmorSystem';
import { GRENADES, type GrenadeSystem } from '../weapons/GrenadeSystem';
import { WEAPONS, WEAPON_ORDER } from '../weapons/WeaponDefs';
import { type Match, TEAMS } from '../game/Match';
import { clockText, ordinal, scoreTables, teamMark } from './Scoreboard';
import { el, medalIcon, svg } from './dom';

const arc = (from: number, to: number, r = 112): string => {
  const p = (a: number): string => `${(125 + Math.cos(a) * r).toFixed(1)} ${(125 + Math.sin(a) * r).toFixed(1)}`;
  return `M${p(from)}A${r} ${r} 0 0 ${to > from ? 1 : 0} ${p(to)}`;
};

interface DamageNumber {
  node: HTMLElement;
  at: Vector3;
  t: number;
  drift: number;
}

interface HurtMark {
  node: HTMLElement;
  from: Vector3;
  t: number;
}

const SPEAKER: Record<Speaker, string> = { announcer: 'Commentator', enemy: 'Enemy radio', player: 'You' };

export class HUD {
  readonly root = el('div', 'hud');
  showFps = false;
  private readonly cross = el('div', 'cross', { parent: this.root }, el('i'), el('i'), el('i'), el('i'), el('b'));
  private readonly hit = svg('<svg class="hitmark" viewBox="0 0 34 34"><path d="M5 5l7 7M29 5l-7 7M5 29l7-7M29 29l-7-7"/></svg>');
  private hitT = 0;
  private readonly arcs: SVGSVGElement;
  private goalAt: Vector3 | null = null;
  private readonly goalText = el('b');
  private readonly goalFar = el('small');
  private readonly goal = el('div', 'goal', { parent: this.root, attrs: { hidden: '' } }, svg('<svg viewBox="0 0 26 26"><path d="M13 2 24 13 13 24 2 13z"/></svg>'), this.goalText, this.goalFar);
  private readonly focusArc: SVGPathElement;
  private readonly speedArc: SVGPathElement;
  private readonly speedo = el('div', 'speedo', { parent: this.root });
  private readonly focusLabel = el('div', 'focus-key', { parent: this.root });
  private readonly hooks: { root: HTMLElement; dist: HTMLElement; shown: Vector3 }[] = [];
  private readonly vitals = el('div', 'vitals', { parent: this.root });
  private readonly hp = el('b');
  private readonly hpBar = el('i');
  private readonly armor = el('b');
  private readonly armorBar = el('i');
  private readonly plateRow = el('div', 'plate');
  private readonly plates = Array.from({ length: MAX_PLATES }, () => el('i'));
  private readonly plateKey = el('em');
  private readonly hpOver = el('i', 'over');
  private readonly gas: HTMLElement[] = [];
  private readonly count = el('div', 'count');
  private readonly weaponName = el('div', 'name');
  private readonly slots: HTMLElement[] = [];
  private readonly nades: HTMLElement[] = [];
  private readonly nadeRow = el('div', 'nades');
  private readonly reload = el('div', 'reload');
  private readonly reloadFill = el('i', '', { parent: this.reload });
  private readonly topMain = el('div', 'main');
  private readonly topSub = el('div', 'sub');
  private readonly versus = el('div', 'versus', { parent: this.root, attrs: { hidden: '' } });
  private readonly sides = [0, 1].map(() => ({ mark: el('span', 'who'), score: el('b'), bar: el('i') }));
  private readonly matchClock = el('div', 'clock');
  private readonly matchNote = el('div', 'note');
  private readonly standings = el('div', 'standings', { parent: this.root, attrs: { hidden: '' } });
  private readonly score = el('div', 'score', { parent: this.root });
  private readonly feed = el('div', 'feed', { parent: this.root });
  private readonly gain = el('div', 'gain', { parent: this.root });
  private gainT = 0;
  private readonly medalBox = el('div', 'medal', { parent: this.root, attrs: { hidden: '' } });
  private medalQueue: { id: string; name: string; detail: string }[] = [];
  private medalT = 0;
  private readonly banner = el('div', 'banner', { parent: this.root });
  private readonly subtitle = el('div', 'subtitle', { parent: this.root, attrs: { role: 'status' } });
  private subtitleT = 0;
  private readonly chevrons: HTMLElement[] = [];
  private readonly hurts: HurtMark[] = [];
  private readonly numbers: DamageNumber[] = [];
  private readonly fps = el('div', 'fps', { parent: this.root });
  private readonly hint = el('div', 'lockhint', { parent: this.root, text: 'Click to capture the mouse', attrs: { hidden: '' } });
  private readonly text = new Map<HTMLElement, string>();

  constructor(parent: HTMLElement) {
    parent.append(this.root);
    this.root.append(this.hit);
    const arcs = svg(`<svg class="arcs" viewBox="0 0 250 250" aria-hidden="true">
      <path class="bg" d="${arc(Math.PI * 1.2, Math.PI * 0.8)}"/><path class="bg" d="${arc(-Math.PI * 0.2, Math.PI * 0.2)}"/>
      <path class="focus" pathLength="100" d="${arc(Math.PI * 0.8, Math.PI * 1.2)}"/><path class="speed" pathLength="100" d="${arc(Math.PI * 0.2, -Math.PI * 0.2)}"/></svg>`);
    this.root.append(arcs);
    this.arcs = arcs;
    this.focusArc = arcs.querySelector('.focus') as SVGPathElement;
    this.speedArc = arcs.querySelector('.speed') as SVGPathElement;
    for (const side of ['L', 'R']) {
      const root = el('div', 'hook', { parent: this.root });
      root.append(svg(side === 'L'
        ? '<svg viewBox="0 0 44 44"><path d="M18 5 5 22l13 17"/><path d="M27 22h-9"/><text x="33" y="26">L</text></svg>'
        : '<svg viewBox="0 0 44 44"><path d="m26 5 13 17-13 17"/><path d="M17 22h9"/><text x="11" y="26">R</text></svg>'));
      this.hooks.push({ root, dist: el('span', '', { parent: root }), shown: new Vector3() });
    }
    el('div', 'hp', { parent: this.vitals }, this.hp, el('span', '', { text: 'health' }));
    this.plateRow.append(el('div', 'bar', {}, this.armorBar), this.armor, el('span', '', { text: 'armor' }), el('div', 'plates', {}, ...this.plates), this.plateKey);
    this.vitals.append(this.plateRow);
    el('div', 'bar', { parent: this.vitals }, this.hpBar, this.hpOver);
    const gasRow = el('div', 'gas', { parent: this.vitals }, el('span', '', { text: 'gas' }));
    for (let i = 0; i < GAS_CHARGES; i++) this.gas.push(el('i', '', { parent: gasRow }));
    const ammo = el('div', 'ammo', { parent: this.root }, this.count, this.weaponName, this.reload);
    const slots = el('div', 'slots', { parent: ammo });
    WEAPON_ORDER.forEach((id, i) => this.slots.push(el('span', '', { parent: slots, text: `${i + 1} ${WEAPONS[id].name}` })));
    ammo.append(this.nadeRow);
    for (const k of GRENADE_KINDS) this.nades.push(el('span', '', { parent: this.nadeRow, text: GRENADES[k].name }));
    el('div', 'top', { parent: this.root }, this.topMain, this.topSub);
    const [ours, theirs] = this.sides as [HUD['sides'][number], HUD['sides'][number]];
    this.versus.append(
      el('div', 'side a', {}, el('div', 'line', {}, ours.mark, ours.score), el('div', 'bar', {}, ours.bar)),
      el('div', 'mid', {}, this.matchClock, this.matchNote),
      el('div', 'side b', {}, el('div', 'line', {}, theirs.score, theirs.mark), el('div', 'bar', {}, theirs.bar)),
    );
    for (let i = 0; i < 6; i++) {
      const c = el('div', 'chev', { parent: this.root, attrs: { hidden: '' } });
      c.append(svg('<svg viewBox="0 0 46 26"><path d="M23 1 45 18 38 24 23 12 8 24 1 18z"/></svg>'));
      this.chevrons.push(c);
    }
    for (let i = 0; i < 26; i++) {
      this.numbers.push({ node: el('div', 'dmg', { parent: this.root, attrs: { hidden: '' } }), at: new Vector3(), t: 0, drift: 0 });
    }
  }

  // ------------------------------------------------------------------ events

  hitMarker(headshot: boolean, killed: boolean): void {
    this.hit.setAttribute('class', `hitmark${headshot ? ' head' : ''}${killed ? ' kill' : ''}`);
    this.hitT = killed ? 0.34 : 0.17;
  }

  damageNumber(at: Vector3, amount: number, headshot: boolean): void {
    const n = this.numbers.reduce((a, b) => (b.t < a.t ? b : a));
    n.at.copy(at);
    n.at.y += 0.25;
    n.t = 0.85;
    n.drift = (Math.random() - 0.5) * 70;
    n.node.textContent = String(Math.round(amount));
    n.node.className = headshot ? 'dmg head' : 'dmg';
    n.node.hidden = false;
  }

  hurt(from: Vector3): void {
    const node = el('div', 'chev hurt', { parent: this.root });
    node.append(svg('<svg viewBox="0 0 120 24"><path d="M0 24Q60-16 120 24Q60 2 0 24z"/></svg>'));
    this.hurts.push({ node, from: from.clone(), t: 1.1 });
  }

  killFeed(who: string, how: string): void {
    const row = el('div', '', {}, el('b', '', { text: who }), document.createTextNode(`  ${how}`));
    this.feed.prepend(row);
    while (this.feed.children.length > 4) this.feed.lastElementChild?.remove();
    setTimeout(() => row.remove(), 5200);
  }

  /** Who took out whom, and with what. Names are colored by side; the player's own always stand out. */
  versusFeed(m: Match, by: number, how: string, victim: number): void {
    const name = (id: number): HTMLElement => {
      const f = m.get(id);
      return el('b', `${id < 0 ? 'you' : m.rules.teams ? (f.side ? 'crocs' : 'eagles') : 'other'}`, { text: f.name });
    };
    const row = by === victim ? el('div', '', {}, name(victim), document.createTextNode('  went down')) : el('div', '', {}, name(by), el('span', '', { text: how }), name(victim));
    if (by < 0 || victim < 0) row.classList.add('mine');
    this.feed.prepend(row);
    while (this.feed.children.length > 5) this.feed.lastElementChild?.remove();
    setTimeout(() => row.remove(), 5200);
  }

  /** Scores, clock and scoreboard of a deathmatch; null in the solo modes. */
  match(m: Match | null, note: string, showBoard: boolean): void {
    this.versus.hidden = !m;
    this.root.classList.toggle('versus-on', !!m);
    this.standings.hidden = !m || !showBoard;
    if (!m) return;
    const rival = m.rivalSide();
    const rank = m.ranking().findIndex((f) => f.id < 0) + 1;
    [0, rival].forEach((side, i) => {
      const ui = this.sides[i] as HUD['sides'][number];
      const score = m.scores[side] as number;
      const name = m.rules.teams ? '' : side === 0 ? `You, ${ordinal(rank)}` : (m.fighters[side]?.name ?? '');
      if (this.changed(ui.mark, `${m.mode}${name}`)) {
        const team = TEAMS[i as 0 | 1];
        ui.mark.replaceChildren(...(m.rules.teams ? [teamMark(team), document.createTextNode(team.name)] : [document.createTextNode(name)]));
        this.versus.classList.toggle('teams', m.rules.teams);
      }
      this.set(ui.score, m.mode === 'demolition' ? `${score}%` : String(score));
      ui.bar.style.transform = `scaleX(${clamp(score / m.rules.target, 0, 1)})`;
    });
    this.set(this.matchClock, clockText(m.timeLeft));
    this.matchClock.classList.toggle('late', m.sudden || m.timeLeft < 60);
    this.set(this.matchNote, note);
    if (showBoard && this.changed(this.standings, m.fighters.map((f) => `${f.kills}/${f.deaths}/${f.assists}/${f.alive}`).join())) this.standings.replaceChildren(scoreTables(m));
  }

  /** Marks a place in the world: the building of a demolition. */
  mark(at: Vector3 | null, text = '', ours = true): void {
    this.goalAt = at;
    this.goal.hidden = !at;
    this.goal.classList.toggle('crocs', !ours);
    this.set(this.goalText, text);
  }

  points(points: number, notes: string[]): void {
    this.gain.replaceChildren(el('b', '', { text: `+${points}` }), document.createTextNode(notes.join(', ')));
    this.gainT = 1.7;
  }

  medal(m: { id: string; name: string; detail: string }): void {
    if (this.medalQueue.length < 4) this.medalQueue.push(m);
  }

  announce(text: string): void {
    this.banner.textContent = text;
    this.banner.classList.remove('in');
    void this.banner.offsetWidth;
    this.banner.classList.add('in');
  }

  say(line: { text: string; who: Speaker; seconds: number }): void {
    this.subtitle.className = `subtitle on ${line.who}`;
    this.subtitle.replaceChildren(el('b', '', { text: SPEAKER[line.who] }), document.createTextNode(line.text));
    this.subtitleT = line.seconds;
  }

  setObjective(main: string, sub: string): void {
    this.set(this.topMain, main);
    this.set(this.topSub, sub);
  }

  setLockHint(on: boolean): void {
    this.hint.hidden = !on;
  }

  reset(): void {
    this.medalQueue = [];
    this.medalT = 0;
    this.medalBox.hidden = true;
    this.banner.classList.remove('in');
    this.feed.replaceChildren();
    this.text.delete(this.standings);
    this.gainT = this.subtitleT = 0;
    for (const h of this.hurts) h.node.remove();
    this.hurts.length = 0;
    for (const n of this.numbers) { n.t = 0; n.node.hidden = true; }
  }

  // ------------------------------------------------------------------ frame

  update(dt: number, s: {
    camera: PerspectiveCamera; player: PlayerController; weapons: WeaponSystem; grenades: GrenadeSystem; armor: ArmorSystem; zip: ZipLineSystem; focus: BulletTimeSystem; threats: Threat[];
    score: number; kills: number; focusKey: string; armorKey: string; fps: number;
  }): void {
    const { camera, player, weapons } = s;
    const w = this.root.clientWidth;
    const h = this.root.clientHeight;
    const project = (at: Vector3, out: Vector3): boolean => {
      out.copy(at).project(camera);
      const front = out.z < 1;
      out.x = (out.x * 0.5 + 0.5) * w;
      out.y = (-out.y * 0.5 + 0.5) * h;
      return front;
    };

    // Crosshair gap equals the real spread cone, projected.
    const gap = 4 + (Math.tan(weapons.spread) / Math.tan((camera.fov * Math.PI) / 360)) * h * 0.5;
    const [l, r, t, b] = this.cross.children as unknown as HTMLElement[];
    if (l && r && t && b) {
      l.style.transform = `translateX(${-gap - 9}px)`;
      r.style.transform = `translateX(${gap}px)`;
      t.style.transform = `translateY(${-gap - 9}px)`;
      b.style.transform = `translateY(${gap}px)`;
    }
    this.cross.style.opacity = String(clamp(1 - weapons.ads * 2.2, 0, 1));
    // The meters step back when a sight or scope fills the middle of the screen.
    const dim = String(1 - weapons.ads * (weapons.model.lens ? 1 : 0.65));
    this.arcs.style.opacity = this.speedo.style.opacity = this.focusLabel.style.opacity = dim;
    this.hitT = Math.max(0, this.hitT - dt);
    this.hit.style.opacity = this.hitT > 0 ? '1' : '0';

    // Focus and speed arcs.
    const focus = s.focus;
    this.focusArc.setAttribute('class', `focus${focus.active ? ' on' : focus.focus < 15 ? ' low' : ''}`);
    this.focusArc.style.strokeDasharray = `${focus.focus} 200`;
    this.speedArc.style.strokeDasharray = `${clamp(player.speed / 50, 0, 1) * 100} 200`;
    const speed = Math.round(player.speed);
    if (this.changed(this.speedo, String(speed))) this.speedo.replaceChildren(document.createTextNode(String(speed)), el('small', '', { text: 'm/s' }));
    this.set(this.focusLabel, focus.active ? 'Focus on' : focus.focus >= 15 ? `Focus ${s.focusKey}` : '');

    // Independent grapple locks.
    const p = new Vector3();
    s.zip.hooks.forEach((hook, i) => {
      const ui = this.hooks[i];
      if (!ui) return;
      const live = hook.state !== 'idle';
      const target = live ? hook.anchor : hook.target?.point;
      const side = i === 0 ? -1 : 1;
      let x = w / 2 + side * 78;
      let y = h / 2 + 8;
      if (target && project(target, p)) {
        x = clamp(p.x, 40, w - 40);
        y = clamp(p.y, 40, h - 40);
      }
      const k = live ? 1 : 1 - Math.exp(-22 * dt);
      ui.shown.x += (x - ui.shown.x) * k;
      ui.shown.y += (y - ui.shown.y) * k;
      ui.root.className = `hook${live ? ' live' : target ? ' lock' : ''}`;
      ui.root.style.transform = `translate(${ui.shown.x.toFixed(1)}px, ${ui.shown.y.toFixed(1)}px)`;
      this.set(ui.dist, target ? `${Math.round(target.distanceTo(player.eyePosition))} m` : '');
    });

    if (this.goalAt) {
      const ahead = project(this.goalAt, p);
      // Behind the player it waits at the edge it is nearest to.
      let [x, y] = ahead ? [p.x, p.y] : [w - p.x, h * 0.72];
      if (!ahead) x = x < w / 2 ? 0 : w;
      x = clamp(x, 70, w - 70);
      // Clear of the kill feed in the corner.
      y = clamp(y, x > w * 0.68 ? h * 0.36 : h * 0.2, h * 0.72);
      this.goal.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) translate(-50%, -50%)`;
      this.goal.style.opacity = String(1 - 0.75 * weapons.ads);
      this.set(this.goalFar, `${Math.round(this.goalAt.distanceTo(player.eyePosition))} m`);
    }

    // Vitals and ammo.
    this.set(this.hp, String(Math.ceil(player.health)));
    this.hpBar.style.transform = `scaleX(${clamp(player.health / MAX_HEALTH, 0, 1)})`;
    this.hpOver.style.transform = `scaleX(${clamp((player.health - MAX_HEALTH) / 50, 0, 1)})`;
    this.set(this.armor, String(Math.ceil(player.armor)));
    this.armorBar.style.transform = `scaleX(${clamp(player.armor / MAX_ARMOR, 0, 1)})`;
    this.vitals.classList.toggle('bare', player.armor <= 0);
    this.plates.forEach((n, i) => n.classList.toggle('have', i < s.armor.plates));
    this.plateRow.classList.toggle('denied', s.armor.denied > 0);
    this.set(this.plateKey, s.armor.ready && !s.armor.busy ? s.armorKey : '');
    this.vitals.classList.toggle('low', player.health < 30);
    this.gas.forEach((g, i) => g.style.setProperty('--v', String(clamp(player.gas - i, 0, 1))));
    const slot = weapons.slot;
    const key = `${slot.ammo}/${slot.reserve}`;
    if (this.changed(this.count, key)) {
      this.count.replaceChildren(document.createTextNode(String(slot.ammo)), el('small', '', { text: ` / ${Number.isFinite(slot.reserve) ? slot.reserve : '∞'}` }));
      this.count.classList.toggle('dry', slot.ammo <= (slot.def.magazine > 1 ? Math.ceil(slot.def.magazine * 0.2) : 0));
    }
    const label = `${slot.def.name}|${weapons.fireMode}`;
    if (this.changed(this.weaponName, label)) {
      this.weaponName.replaceChildren(document.createTextNode(slot.def.name), el('em', '', { text: `${slot.def.caliber}, ${weapons.fireMode}` }));
      this.slots.forEach((n, i) => n.classList.toggle('on', WEAPON_ORDER[i] === slot.def.id));
    }
    GRENADE_KINDS.forEach((k, i) => {
      const n = this.nades[i] as HTMLElement;
      const left = s.grenades.count[k];
      if (this.changed(n, `${left}|${k === s.grenades.selected}`)) {
        n.replaceChildren(document.createTextNode(GRENADES[k].name), el('b', '', { text: String(left) }));
        n.className = `${k === s.grenades.selected ? 'on' : ''}${left ? '' : ' none'}`;
      }
    });
    this.nadeRow.classList.toggle('denied', s.grenades.denied > 0);
    this.reload.style.visibility = weapons.isReloading ? 'visible' : 'hidden';
    this.reloadFill.style.transform = `scaleX(${weapons.reloadProgress})`;
    const score = `${s.score}|${s.kills}`;
    if (this.changed(this.score, score)) {
      this.score.replaceChildren(document.createTextNode(s.score.toLocaleString('en-US')), el('small', '', { text: `${s.kills} ${s.kills === 1 ? 'elimination' : 'eliminations'}` }));
    }

    // Threat and damage direction, rotated into the player's view.
    const bearing = (at: Vector3): number => {
      const dx = at.x - player.position.x;
      const dz = at.z - player.position.z;
      return Math.atan2(dx, -dz) + player.yaw;
    };
    this.chevrons.forEach((c, i) => {
      const threat = s.threats[i];
      const a = threat ? bearing(threat.position) : 0;
      // On-screen shooters do not need an arrow.
      const show = !!threat && Math.cos(a) < 0.72;
      c.hidden = !show;
      if (show && threat) {
        c.classList.toggle('sniper', threat.sniper);
        c.classList.toggle('rocket', threat.rocket);
        c.style.transform = `rotate(${a}rad)`;
        c.style.opacity = String(threat.level);
      }
    });
    for (let i = this.hurts.length - 1; i >= 0; i--) {
      const m = this.hurts[i] as HurtMark;
      m.t -= dt;
      if (m.t <= 0) { m.node.remove(); this.hurts.splice(i, 1); continue; }
      m.node.style.transform = `rotate(${bearing(m.from)}rad)`;
      m.node.style.opacity = String(Math.min(1, m.t * 1.6));
    }

    for (const n of this.numbers) {
      if (n.t <= 0) continue;
      n.t -= dt;
      if (n.t <= 0 || !project(n.at, p)) { n.node.hidden = true; if (n.t > 0) n.t = 0; continue; }
      const q = 1 - n.t / 0.85;
      const pop = q < 0.12 ? 1 + (0.12 - q) * 5 : 1;
      n.node.style.transform = `translate(${(p.x + n.drift * q).toFixed(1)}px, ${(p.y - 62 * q * (2 - q)).toFixed(1)}px) translate(-50%, -50%) scale(${pop.toFixed(2)})`;
      n.node.style.opacity = String(clamp(n.t * 3.2, 0, 1));
    }

    this.gainT -= dt;
    this.gain.style.opacity = String(clamp(this.gainT * 3, 0, 1));
    this.subtitleT -= dt;
    if (this.subtitleT <= 0) this.subtitle.classList.remove('on');
    this.medalT -= dt;
    if (this.medalT <= 0 && !this.medalBox.hidden) this.medalBox.hidden = true;
    if (this.medalT <= 0 && this.medalQueue.length) {
      const m = this.medalQueue.shift() as { id: string; name: string; detail: string };
      this.medalBox.replaceChildren(medalIcon(m.id), el('div', '', {}, el('b', '', { text: m.name }), el('span', '', { text: m.detail })));
      this.medalBox.hidden = false;
      this.medalBox.classList.remove('in');
      void this.medalBox.offsetWidth;
      this.medalBox.classList.add('in');
      this.medalT = this.medalQueue.length ? 1.5 : 2.4;
    }
    this.fps.hidden = !this.showFps;
    if (this.showFps) this.set(this.fps, `${Math.round(s.fps)} fps`);
  }

  /** Avoids touching the DOM when nothing changed. */
  private changed(node: HTMLElement, value: string): boolean {
    if (this.text.get(node) === value) return false;
    this.text.set(node, value);
    return true;
  }

  private set(node: HTMLElement, value: string): void {
    if (this.changed(node, value)) node.textContent = value;
  }
}
