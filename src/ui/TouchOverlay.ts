import type { Action, InputManager } from '../input/InputManager';
import { clamp } from '../core/math';
import { el } from './dom';

interface ButtonSpec {
  action: Action;
  label: string;
  /** Offsets in px from the bottom-right (or bottom-left) corner to the button centre. */
  x: number;
  y: number;
  side?: 'left';
  cls?: string;
  /** Tap to latch on or off (used for ADS, which is tiring to hold). */
  toggle?: boolean;
}

/** Thumb arcs: fire under the right thumb, hooks just above it, movement on the left. */
const BUTTONS: ButtonSpec[] = [
  { action: 'fire', label: 'Fire', x: 78, y: 96, cls: 'fire' },
  { action: 'ads', label: 'Aim', x: 164, y: 62, toggle: true },
  { action: 'jump', label: 'Jump gas', x: 62, y: 186 },
  { action: 'hookL', label: 'Left hook', x: 226, y: 136, cls: 'hookb' },
  { action: 'hookR', label: 'Right hook', x: 146, y: 162, cls: 'hookb' },
  { action: 'slide', label: 'Slide cut', x: 236, y: 52 },
  { action: 'focus', label: 'Focus', x: 128, y: 246 },
  { action: 'reload', label: 'Reload', x: 56, y: 258 },
  { action: 'swap', label: 'Swap', x: 206, y: 218 },
  { action: 'fire', label: 'Fire', x: 60, y: 238, side: 'left', cls: '' },
  { action: 'melee', label: 'Strike', x: 132, y: 238, side: 'left' },
  { action: 'taunt', label: 'Taunt', x: 204, y: 238, side: 'left' },
  { action: 'armor', label: 'Armor', x: 276, y: 238, side: 'left', cls: 'plateb' },
  { action: 'scores', label: 'Scores', x: 348, y: 238, side: 'left', cls: 'scoresb' },
  { action: 'grenade', label: 'Hold throw', x: 306, y: 118, cls: 'nade' },
  { action: 'grenadeType', label: 'Next type', x: 306, y: 48 },
];

const STICK_RADIUS = 56;

/** Capture can be refused while a mouse lock is still being released; the press itself must still count. */
function capture(node: Element, id: number): void {
  try {
    node.setPointerCapture(id);
  } catch {
    // Without capture the button still works until the finger slides off it.
  }
}

export class TouchOverlay {
  readonly root = el('div', 'touch');
  private readonly stick = el('div', 'stick');
  private readonly knob = el('i', '', { parent: this.stick });
  private moveId = -1;
  private originX = 0;
  private originY = 0;
  private readonly look = new Map<number, { x: number; y: number }>();
  private readonly latched = new Set<Action>();

  constructor(parent: HTMLElement, private readonly input: InputManager) {
    const move = el('div', 'zone move', { parent: this.root });
    const look = el('div', 'zone look', { parent: this.root });
    this.root.append(this.stick);
    this.stick.hidden = true;

    move.addEventListener('pointerdown', (e) => {
      if (this.moveId !== -1) return;
      e.preventDefault();
      this.moveId = e.pointerId;
      capture(move, e.pointerId);
      this.originX = e.clientX;
      this.originY = e.clientY;
      this.stick.hidden = false;
      this.stick.style.left = `${e.clientX}px`;
      this.stick.style.top = `${e.clientY}px`;
      this.knob.style.transform = '';
    });
    move.addEventListener('pointermove', (e) => {
      if (e.pointerId !== this.moveId) return;
      const dx = e.clientX - this.originX;
      const dy = e.clientY - this.originY;
      const len = Math.hypot(dx, dy);
      const k = len > STICK_RADIUS ? STICK_RADIUS / len : 1;
      this.knob.style.transform = `translate(${dx * k}px, ${dy * k}px)`;
      const dead = 0.12;
      const m = clamp((Math.min(1, len / STICK_RADIUS) - dead) / (1 - dead), 0, 1);
      input.touch.moveX = len > 0 ? (dx / len) * m : 0;
      input.touch.moveY = len > 0 ? (-dy / len) * m : 0;
    });
    const endMove = (e: PointerEvent): void => {
      if (e.pointerId !== this.moveId) return;
      this.moveId = -1;
      this.stick.hidden = true;
      input.touch.moveX = input.touch.moveY = 0;
    };
    move.addEventListener('pointerup', endMove);
    move.addEventListener('pointercancel', endMove);

    look.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      capture(look, e.pointerId);
      this.look.set(e.pointerId, { x: e.clientX, y: e.clientY });
    });
    look.addEventListener('pointermove', (e) => this.drag(e));
    const endLook = (e: PointerEvent): void => { this.look.delete(e.pointerId); };
    look.addEventListener('pointerup', endLook);
    look.addEventListener('pointercancel', endLook);

    for (const b of BUTTONS) this.addButton(b);
    parent.append(this.root);
    this.show(false);
  }

  /** The scoreboard button is only there when there is a scoreboard. */
  setScores(on: boolean): void {
    this.root.classList.toggle('versus-on', on);
  }

  show(on: boolean): void {
    this.root.hidden = !on;
    if (!on) {
      this.moveId = -1;
      this.stick.hidden = true;
      this.look.clear();
      this.latched.clear();
      const t = this.input.touch;
      t.held.clear();
      t.moveX = t.moveY = 0;
      for (const n of this.root.querySelectorAll('.tb.on')) n.classList.remove('on');
    }
  }

  private drag(e: PointerEvent): void {
    const last = this.look.get(e.pointerId);
    if (!last) return;
    this.input.touch.lookX += e.clientX - last.x;
    this.input.touch.lookY += e.clientY - last.y;
    last.x = e.clientX;
    last.y = e.clientY;
  }

  private addButton(b: ButtonSpec): void {
    const node = el('button', `tb ${b.cls ?? ''}`, { parent: this.root, text: b.label, attrs: { type: 'button' } });
    const size = b.cls === 'fire' ? 84 : b.cls === 'hookb' ? 72 : 58;
    node.style[b.side ?? 'right'] = `calc(${b.x - size / 2}px + env(safe-area-inset-${b.side ?? 'right'}))`;
    node.style.bottom = `calc(${b.y - size / 2}px + env(safe-area-inset-bottom))`;
    const { held } = this.input.touch;
    node.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      capture(node, e.pointerId);
      // Buttons double as aim surfaces: keep dragging after pressing Fire to track a target.
      this.look.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (b.toggle) {
        if (this.latched.has(b.action)) { this.latched.delete(b.action); held.delete(b.action); node.classList.remove('on'); return; }
        this.latched.add(b.action);
      }
      held.add(b.action);
      node.classList.add('on');
    });
    node.addEventListener('pointermove', (e) => this.drag(e));
    const up = (e: PointerEvent): void => {
      this.look.delete(e.pointerId);
      if (b.toggle) return;
      held.delete(b.action);
      node.classList.remove('on');
    };
    node.addEventListener('pointerup', up);
    node.addEventListener('pointercancel', up);
    node.addEventListener('contextmenu', (e) => e.preventDefault());
  }
}
