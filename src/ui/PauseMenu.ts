import type { Quality, Settings, SettingsManager } from '../core/SettingsManager';
import type { ProceduralAudio } from '../audio/ProceduralAudio';
import type { MenuCommand } from '../input/InputManager';
import { type Match, TEAMS, type VersusMode } from '../game/Match';
import { RANDOM } from '../game/Stages';
import { ordinal, scoreTables } from './Scoreboard';
import { el, medalIcon } from './dom';

export type GameMode = 'survival' | 'scoreattack' | VersusMode;

export interface RunSummary {
  mode: GameMode;
  title: string;
  score: number;
  best: number;
  kills: number;
  headshots: number;
  bestStreak: number;
  wave: number;
  medals: ReadonlyMap<string, number>;
  /** Set after a deathmatch. */
  match?: Match | undefined;
}

export interface MenuActions {
  start: (mode: GameMode) => void;
  resume: () => void;
  restart: () => void;
  /** Another match in the same mode: on a new stage, where the mode has them. */
  next: () => void;
  /** Name and seed of the current stage, and the address that builds it again. */
  stage: () => { name: string; link: string } | null;
  quit: () => void;
  /** What the browser draws with, and how fast it goes. */
  machine: () => { gpu: string; software: boolean; fps: number };
  announcers: () => Settings['announcer'][];
  /** Lets the chosen announcer say something. */
  sample: () => void;
}

const MEDAL_NAMES: Record<string, string> = {
  'first-blood': 'First Blood', 'aerial-ace': 'Aerial Ace', 'time-bender': 'Time Bender', demolitionist: 'Demolitionist', streaker: 'Streaker',
};

const CONTROLS: [string, string, string, string][] = [
  ['Move / look', 'WASD, mouse', 'Left stick, right stick', 'Left thumb, right drag'],
  ['Fire / aim', 'Left click, right click', 'RT, LT', 'Fire, Aim'],
  ['Left hook / right hook', 'Q, E (both to surge)', 'LB, RB', 'Left hook, Right hook'],
  ['Jump, gas burst in the air', 'Space', 'A', 'Jump gas'],
  ['Slide, or cut both lines', 'C or Ctrl', 'B', 'Slide cut'],
  ['Sprint', 'Shift', 'Push stick fully', 'Push thumb fully'],
  ['Bullet Time', 'F', 'D-pad up', 'Focus'],
  ['Tactical strike', 'V or middle click', 'R3', 'Strike'],
  ['Reload / swap weapon', 'R, X or wheel or 1-5', 'X, Y', 'Reload, Swap'],
  ['Grenade: hold to aim, let go to throw', 'G', 'Hold View', 'Hold throw'],
  ['Change grenade', 'H, or wheel while holding', 'Y while holding', 'Next type'],
  ['Put on an armor plate (keep holding for more)', 'Z', 'Hold Y', 'Armor'],
  ['Fire mode', 'B', 'D-pad left', 'Not mapped'],
  ['Taunt', 'T', 'D-pad down', 'Taunt'],
  ['Scoreboard, in a deathmatch', 'Hold Tab', 'Tap View', 'Hold Scores'],
  ['Pause', 'Esc or P', 'Start', 'Pause icon'],
];

type Screen = 'title' | 'pause' | 'settings' | 'controls' | 'results';

/** Title, pause, settings, controls and results. Works with mouse, touch, keyboard and gamepad. */
export class PauseMenu {
  private readonly root = el('div', 'menu', { attrs: { hidden: '' } });
  private screen: Screen = 'title';
  private home: Screen = 'title';
  private summary: RunSummary | null = null;
  private items: HTMLElement[] = [];
  private index = 0;

  constructor(parent: HTMLElement, private readonly settings: SettingsManager, private readonly audio: ProceduralAudio, private readonly actions: MenuActions) {
    parent.append(this.root);
    addEventListener('keydown', (e) => {
      if (!this.open) return;
      const map: Record<string, MenuCommand> = { ArrowUp: 'up', ArrowDown: 'down' };
      const cmd = map[e.code];
      if (cmd) { e.preventDefault(); this.command(cmd); }
      if (e.repeat) return;
      if (e.code === 'Escape' || (e.code === 'KeyP' && this.screen === 'pause')) { e.preventDefault(); this.command('back'); }
    });
    document.addEventListener('fullscreenchange', () => { if (this.open && this.screen === 'settings') this.render(); });
  }

  get open(): boolean {
    return !this.root.hidden;
  }

  show(screen: 'title' | 'pause' | 'results', summary?: RunSummary): void {
    this.home = screen;
    if (summary) this.summary = summary;
    this.root.hidden = false;
    this.go(screen);
  }

  hide(): void {
    this.root.hidden = true;
    (document.activeElement as HTMLElement | null)?.blur();
  }

  command(cmd: MenuCommand): void {
    if (!this.open) return;
    const cur = this.items[this.index];
    if (cmd === 'up' || cmd === 'down') {
      this.select(this.index + (cmd === 'down' ? 1 : -1));
      // Move real focus too, so Enter, Space and screen readers follow the highlight.
      const it = this.items[this.index];
      const target = it instanceof HTMLButtonElement ? it : it?.querySelector<HTMLElement>('input, [aria-pressed=true]');
      target?.focus({ preventScroll: true });
      this.audio.ui('move');
    } else if (cmd === 'accept') {
      if (cur instanceof HTMLButtonElement) cur.click();
      else this.nudge(cur, 1, true);
    } else if (cmd === 'back') {
      this.back();
    } else {
      this.nudge(cur, cmd === 'right' ? 1 : -1, false);
    }
  }

  private back(): void {
    this.audio.ui('back');
    if (this.screen !== this.home) this.go(this.home);
    else if (this.home === 'pause') this.actions.resume();
  }

  private go(screen: Screen): void {
    this.screen = screen;
    this.index = 0;
    this.render();
    this.root.scrollTop = 0;
  }

  private select(i: number): void {
    if (!this.items.length) return;
    this.items[this.index]?.classList.remove('sel');
    this.index = (i + this.items.length) % this.items.length;
    const it = this.items[this.index] as HTMLElement;
    it.classList.add('sel');
    it.scrollIntoView({ block: 'nearest' });
  }

  private nudge(row: HTMLElement | undefined, dir: number, cycle: boolean): void {
    if (!row) return;
    const range = row.querySelector<HTMLInputElement>('input[type=range]');
    if (range) {
      range.value = String(Number(range.value) + dir * Number(range.step) * 2);
      range.dispatchEvent(new Event('input'));
      return;
    }
    const seg = [...row.querySelectorAll<HTMLButtonElement>('.seg button')];
    if (!seg.length) return;
    const at = seg.findIndex((b) => b.getAttribute('aria-pressed') === 'true');
    const next = cycle ? (at + 1) % seg.length : Math.max(0, Math.min(seg.length - 1, at + dir));
    seg[next]?.click();
  }

  private render(): void {
    const keep = this.index;
    const col = el('div', 'col');
    this.root.classList.toggle('wide', this.screen === 'controls' || (this.screen === 'results' && !!this.summary?.match));
    ({ title: () => this.title(col), pause: () => this.pause(col), settings: () => this.settingsScreen(col), controls: () => this.controls(col), results: () => this.results(col) })[this.screen]();
    this.root.replaceChildren(col);
    this.items = [...col.querySelectorAll<HTMLElement>('[data-item]')];
    this.items.forEach((n, i) => n.addEventListener('pointerenter', () => this.select(i)));
    this.select(Math.min(keep, this.items.length - 1));
  }

  private board(parent: Element, title: string, sub: string, main = false): void {
    el('div', 'board', { parent }, el(main ? 'h1' : 'h2', '', { text: title }), el('p', '', { text: sub }));
  }

  private button(parent: Element, label: string, note: string, run: () => void): void {
    const b = el('button', 'btn', { parent, text: label, attrs: { type: 'button', 'data-item': '' } });
    if (note) el('small', '', { parent: b, text: note });
    b.addEventListener('click', () => { this.audio.resume(); this.audio.ui('accept'); run(); });
  }

  private title(col: Element): void {
    this.board(col, 'SABIT', 'HANG ON, PHILIPPINES', true);
    el('p', 'lede', { parent: col, text: `Two hooks, four guns, one rocket launcher, ${RANDOM.length + 1} battlegrounds across the islands. Swing through city streets, malls, rice terraces and giant trees, bend time, and leave nothing standing.` });
    if (this.actions.machine().software) {
      el('p', 'warn', { parent: col, attrs: { role: 'status' } },
        el('strong', '', { text: 'This browser is not using your graphics card, so the game will be very slow.' }),
        el('span', '', { text: ' Open the browser settings, search for "graphics acceleration", turn it on and restart the browser. If it is already on, update the graphics driver or play in another browser.' }));
    }
    const list = el('div', 'list', { parent: col });
    this.button(list, 'Wave Survival', 'Endless waves, one life. Street, rooftop and sky.', () => { void toggleFullscreen(true); this.actions.start('survival'); });
    this.button(list, 'Team Deathmatch', 'Eagles against Crocs, 6 v 6. First team to 50 kills.', () => { void toggleFullscreen(true); this.actions.start('teams'); });
    this.button(list, 'Deathmatch', 'You against seven others. First to 25 kills.', () => { void toggleFullscreen(true); this.actions.start('deathmatch'); });
    this.button(list, 'Demolition', 'Bring their building down in three minutes, then keep it standing.', () => { void toggleFullscreen(true); this.actions.start('demolition'); });
    this.button(list, 'Score Attack', 'Five minutes, unlimited respawns, highest score wins.', () => { void toggleFullscreen(true); this.actions.start('scoreattack'); });
    this.button(list, 'Settings', '', () => this.go('settings'));
    this.button(list, 'Controls', '', () => this.go('controls'));
  }

  private pause(col: Element): void {
    const stage = this.actions.stage();
    this.board(col, 'PAUSED', stage?.name ?? 'Match paused');
    const list = el('div', 'list', { parent: col });
    this.button(list, 'Resume', '', () => this.actions.resume());
    this.button(list, 'Settings', '', () => this.go('settings'));
    this.button(list, 'Controls', '', () => this.go('controls'));
    this.button(list, 'Restart match', '', () => this.actions.restart());
    // On itch.io the game sits in a frame whose own address is no use to anybody else.
    if (stage && import.meta.env.MODE !== 'itch') this.copyLink(list, stage.link);
    this.button(list, 'Quit to title', '', () => this.actions.quit());
  }

  private copyLink(list: Element, link: string): void {
    this.button(list, 'Copy link to this stage', '', () => {
      const note = (text: string): void => { const b = this.items.find((n) => n.textContent?.startsWith('Copy link')); if (b) b.querySelector('small')?.remove(), el('small', '', { parent: b, text }); };
      if (!navigator.clipboard) { note(link); return; }
      navigator.clipboard.writeText(link).then(() => note('Copied'), () => note(link));
    });
  }

  private results(col: Element): void {
    const s = this.summary;
    if (!s) return;
    if (s.match) { this.matchResults(col, s, s.match); return; }
    this.board(col, s.title, s.score >= s.best && s.score > 0 ? 'New personal best' : `Personal best ${s.best.toLocaleString('en-US')}`);
    const dl = el('dl', 'stats', { parent: col });
    const stat = (k: string, v: string | number): void => { el('div', '', { parent: dl }, el('dt', '', { text: k }), el('dd', '', { text: String(v) })); };
    stat('Score', s.score.toLocaleString('en-US'));
    if (s.mode === 'survival') stat('Wave reached', s.wave);
    stat('Eliminations', s.kills);
    stat('Headshots', s.headshots);
    stat('Best streak', s.bestStreak);
    if (s.medals.size) {
      const m = el('div', 'medals', { parent: col });
      for (const [id, n] of s.medals) el('div', '', { parent: m }, medalIcon(id), el('span', '', { text: `${MEDAL_NAMES[id] ?? id} x${n}` }));
    }
    const list = el('div', 'list', { parent: col });
    this.button(list, 'Play again', '', () => this.actions.restart());
    this.button(list, 'Quit to title', '', () => this.actions.quit());
  }

  private matchResults(col: Element, s: RunSummary, m: Match): void {
    const you = m.you;
    const place = m.ranking().indexOf(you) + 1;
    const [best] = m.ranking();
    this.board(col, s.title, m.mode === 'demolition' ? `Torn down: ${TEAMS[0].name} ${m.scores[0]}%, ${TEAMS[1].name} ${m.scores[1]}%` : m.rules.teams ? `${TEAMS[0].name} ${m.scores[0]}, ${TEAMS[1].name} ${m.scores[1]}` : `You finished ${ordinal(place)} of ${m.fighters.length}`);
    const dl = el('dl', 'stats', { parent: col });
    const stat = (k: string, v: string | number): void => { el('div', '', { parent: dl }, el('dt', '', { text: k }), el('dd', '', { text: String(v) })); };
    stat('Kills', you.kills);
    stat('Deaths', you.deaths);
    stat('Assists', you.assists);
    stat('Best fighter', best?.name ?? '');
    stat('Score', s.score.toLocaleString('en-US'));
    const list = el('div', 'list', { parent: col });
    this.button(list, 'Next match', 'On another stage', () => this.actions.next());
    this.button(list, 'Play this stage again', this.actions.stage()?.name ?? '', () => this.actions.restart());
    this.button(list, 'Quit to title', '', () => this.actions.quit());
    col.append(scoreTables(m));
  }

  private controls(col: Element): void {
    this.board(col, 'CONTROLS', 'Tap a hook key to stay latched, hold it to release with your finger');
    const t = el('table', 'keys', { parent: col });
    const head = el('tr', '', { parent: el('thead', '', { parent: t }) });
    for (const h of ['Action', 'Keyboard and mouse', 'Xbox gamepad', 'Touch']) el('th', '', { parent: head, text: h, attrs: { scope: 'col' } });
    const body = el('tbody', '', { parent: t });
    for (const row of CONTROLS) {
      const tr = el('tr', '', { parent: body });
      row.forEach((c) => el('td', '', { parent: tr, text: c }));
    }
    this.button(el('div', 'list', { parent: col }), 'Back', '', () => this.go(this.home));
  }

  private settingsScreen(col: Element): void {
    this.board(col, 'SETTINGS', 'Saved on this device');
    const list = el('div', 'list', { parent: col });
    const row = (label: string, control: HTMLElement): void => { el('div', 'row', { parent: list, attrs: { 'data-item': '' } }, el('span', '', { text: label }), control); };
    const seg = <T extends string>(label: string, options: [T, string][], value: T, set: (v: T) => void): void => {
      const s = el('div', 'seg', { attrs: { role: 'group', 'aria-label': label } });
      for (const [v, text] of options) {
        const b = el('button', '', { parent: s, text, attrs: { type: 'button', 'aria-pressed': String(v === value) } });
        b.addEventListener('click', () => {
          this.audio.ui('accept');
          for (const o of s.children) o.setAttribute('aria-pressed', String(o === b));
          set(v);
        });
      }
      row(label, s);
    };
    const v = this.settings.values;
    const toggle = (label: string, key: 'motionBlur' | 'gore' | 'weather' | 'replay' | 'padHidesTouch' | 'autoAim' | 'autoFire' | 'invertY' | 'vibration' | 'commentatorMuted' | 'tauntMuted', flip = false): void =>
      seg(label, [['on', 'On'], ['off', 'Off']], v[key] !== flip ? 'on' : 'off', (o) => this.settings.set(key, (o === 'on') !== flip));
    const range = (label: string, key: NumericKey, min: number, max: number, step: number, show: (n: number) => string): void => {
      const out = el('output', '', { text: show(v[key]) });
      const input = el('input', '', { attrs: { type: 'range', min: String(min), max: String(max), step: String(step), 'aria-label': label } });
      input.value = String(v[key]);
      input.addEventListener('input', () => { this.settings.set(key, Number(input.value)); out.textContent = show(Number(input.value)); });
      row(label, el('div', 'range', {}, input, out));
    };
    const pct = (n: number): string => `${Math.round(n * 100)}%`;
    if (document.fullscreenEnabled) {
      seg('Fullscreen', [['on', 'On'], ['off', 'Off']], document.fullscreenElement ? 'on' : 'off', (o) => { void toggleFullscreen(o === 'on'); });
    }
    seg<Quality>('Graphics quality', [['low', 'Low'], ['medium', 'Medium'], ['high', 'High'], ['ultra', 'Ultra']], v.quality, (q) => this.settings.set('quality', q));
    const { gpu, fps } = this.actions.machine();
    const { running } = this.settings;
    el('p', 'fine', { parent: list, text: `${running === v.quality ? '' : `Running at ${running} for now, to keep up. Pick a quality to change that. `}Drawn by ${gpu || 'an unnamed graphics chip'}, ${Math.round(fps)} frames a second.` });
    toggle('Motion blur', 'motionBlur');
    toggle('Blood and gore', 'gore');
    toggle('Storms and power cuts (from the next match)', 'weather');
    toggle('Replay of the final kill', 'replay');
    toggle('Invert Y-axis', 'invertY');
    toggle('Controller vibration', 'vibration');
    range('Mouse sensitivity', 'mouseSensitivity', 0.1, 4, 0.05, (n) => n.toFixed(2));
    range('Stick and touch sensitivity', 'stickSensitivity', 0.3, 2.5, 0.05, (n) => n.toFixed(2));
    range('Stick deadzone', 'stickDeadzone', 0.02, 0.4, 0.01, pct);
    range('Field of view', 'fov', 65, 110, 1, (n) => `${n}°`);
    seg('Touch controls', [['auto', 'Auto'], ['on', 'On'], ['off', 'Off']], v.touchControls, (t) => this.settings.set('touchControls', t));
    toggle('Hide touch controls when a controller is connected', 'padHidesTouch');
    if (this.settings.handheld) {
      toggle('Auto aim (phone and tablet)', 'autoAim');
      toggle('Auto fire (phone and tablet)', 'autoFire');
    }
    range('Master volume', 'masterVolume', 0, 1, 0.05, pct);
    range('Music volume', 'musicVolume', 0, 1, 0.05, pct);
    toggle('Commentator', 'commentatorMuted', true);
    const voices = this.actions.announcers();
    if (voices.length > 1) seg('Announcer voice', ([['stadium', 'Stadium'], ['titan', 'Titan'], ['siren', 'Siren']] as [Settings['announcer'], string][]).filter(([a]) => voices.includes(a)), v.announcer, (a) => { this.settings.set('announcer', a); this.actions.sample(); });
    range('Commentator volume', 'commentatorVolume', 0, 1, 0.05, pct);
    toggle('Taunts', 'tauntMuted', true);
    range('Taunt volume', 'tauntVolume', 0, 1, 0.05, pct);
    this.button(list, 'Back', '', () => this.go(this.home));
  }
}

type NumericKey = { [K in keyof Settings]: Settings[K] extends number ? K : never }[keyof Settings];

interface KeyboardLock { lock?: (keys?: string[]) => Promise<void>; unlock?: () => void }
interface OrientationLock { lock?: (orientation: string) => Promise<void>; unlock?: () => void }

export async function toggleFullscreen(on: boolean): Promise<void> {
  const kb = (navigator as Navigator & { keyboard?: KeyboardLock }).keyboard;
  const orient = screen.orientation as ScreenOrientation & OrientationLock;
  try {
    if (on && !document.fullscreenElement) {
      await document.documentElement.requestFullscreen({ navigationUI: 'hide' });
      // Lock to landscape when fullscreen is active on mobile/tablet browsers.
      await orient?.lock?.('landscape').catch(() => {});
      // Fullscreen lets us claim Ctrl+W, so Ctrl-to-slide while running forward cannot close the tab.
      await kb?.lock?.(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyQ', 'KeyE', 'KeyR', 'KeyT', 'KeyF']);
    } else if (!on && document.fullscreenElement) {
      orient?.unlock?.();
      kb?.unlock?.();
      await document.exitFullscreen();
    }
  } catch {
    // Denied by the browser or the embedding page; the toggle re-renders from the real state.
  }
}
