import type { SettingsManager } from '../core/SettingsManager';
import { clamp } from '../core/math';

export const ACTIONS = [
  'fire', 'ads', 'hookL', 'hookR', 'jump', 'slide', 'sprint', 'reload', 'swap', 'prevWeapon', 'focus', 'taunt',
  'melee', 'fireMode', 'grenade', 'grenadeType', 'armor', 'weapon1', 'weapon2', 'weapon3', 'weapon4', 'weapon5', 'pause', 'scores',
] as const;
export type Action = (typeof ACTIONS)[number];
export type InputDevice = 'kbm' | 'gamepad' | 'touch';

const KEYMAP: Record<string, Action> = {
  KeyQ: 'hookL', KeyE: 'hookR', Space: 'jump', ControlLeft: 'slide', KeyC: 'slide', ShiftLeft: 'sprint',
  KeyR: 'reload', KeyX: 'swap', KeyF: 'focus', KeyT: 'taunt', KeyV: 'melee', KeyB: 'fireMode', KeyG: 'grenade', KeyH: 'grenadeType', KeyZ: 'armor',
  Digit1: 'weapon1', Digit2: 'weapon2', Digit3: 'weapon3', Digit4: 'weapon4', Digit5: 'weapon5', Escape: 'pause', KeyP: 'pause', Tab: 'scores',
};

/** Standard-mapping button index -> action. */
const PADMAP: Partial<Record<number, Action>> = {
  0: 'jump', 1: 'slide', 2: 'reload', 3: 'swap', 4: 'hookL', 5: 'hookR', 6: 'ads', 7: 'fire', 8: 'grenade', 9: 'pause',
  10: 'sprint', 11: 'melee', 12: 'focus', 13: 'taunt', 14: 'fireMode', 15: 'prevWeapon',
};

/** Y on the pad has two jobs, so it waits to see which one is meant. */
const SWAP_BUTTON = 3;
const HOLD_SECONDS = 0.28;
/** View on the pad: in a deathmatch a tap shows the scores, and holding it still readies a grenade. */
const BACK_BUTTON = 8;
const BACK_HOLD = 0.2;

export type MenuCommand = 'up' | 'down' | 'left' | 'right' | 'accept' | 'back';

/** What the touch overlay writes into; polled together with the other devices. */
export interface TouchState {
  moveX: number;
  moveY: number;
  lookX: number;
  lookY: number;
  held: Set<Action>;
}

/**
 * One action layer over three devices. `update()` runs once per rendered frame;
 * afterwards `held`, `pressed` and `released` are stable for that frame.
 */
export class InputManager {
  moveX = 0;
  /** Positive is forward. */
  moveY = 0;
  /** Look delta for this frame, in radians. */
  lookYaw = 0;
  lookPitch = 0;
  device: InputDevice = 'kbm';
  /** Set by the game: 0..1 slowdown applied to stick/touch aim when tracking an enemy. */
  aimFriction = 0;
  /** Zoom multiplier (1 = hip). */
  aimScale = 1;
  enabled = false;
  /** Set by the game for the next frame: the trigger pulls itself. 'tap' lets go in between, for guns that fire once a pull. */
  autoFire: 'hold' | 'tap' | null = null;
  /** Set in a deathmatch, where View on the pad also opens the scoreboard. */
  scoreboard = false;
  readonly touch: TouchState = { moveX: 0, moveY: 0, lookX: 0, lookY: 0, held: new Set() };

  private readonly keys = new Set<string>();
  private readonly mouse = new Set<Action>();
  private readonly pulses = new Set<Action>();
  private mouseX = 0;
  private mouseY = 0;
  private dragLook = false;
  private now = new Set<Action>();
  private prev = new Set<Action>();
  /** Seconds the Y button has been down: a tap swaps, a hold puts on armor. */
  private padSwap = 0;
  private padBack = 0;
  private menuPrev: boolean[] = [];
  private menuRepeat = 0;
  private stickRamp = 0;
  private lockUnavailable = false;
  onLockLost: (() => void) | null = null;
  onMenu: ((cmd: MenuCommand) => void) | null = null;
  onDeviceChange: ((d: InputDevice) => void) | null = null;

  constructor(private readonly element: HTMLElement, private readonly settings: SettingsManager) {
    addEventListener('keydown', (e) => {
      if (this.enabled) {
        // Stop browser shortcuts such as Ctrl+S, Ctrl+D and Space-to-scroll from firing mid-fight.
        if (e.code in KEYMAP || e.ctrlKey || e.code.startsWith('Arrow')) e.preventDefault();
        this.setDevice('kbm');
      }
      if (!e.repeat) this.keys.add(e.code);
    });
    // Runs before any touch button sees the event: pointer capture is refused while the mouse is locked.
    addEventListener('pointerdown', (e) => {
      if (e.pointerType !== 'touch') return;
      if (!this.padInstead) this.setDevice('touch');
      this.releaseLock();
    }, { capture: true });
    addEventListener('keyup', (e) => this.keys.delete(e.code));
    addEventListener('blur', () => this.clear());
    element.addEventListener('mousedown', (e) => {
      if (!this.enabled || this.device === 'touch') return;
      this.setDevice('kbm');
      if (!this.locked && !this.lockUnavailable) {
        this.requestLock();
        return;
      }
      this.dragLook = !this.locked;
      if (e.button === 0) this.mouse.add('fire');
      if (e.button === 2) this.mouse.add('ads');
      if (e.button === 1) { this.pulses.add('melee'); e.preventDefault(); }
    });
    addEventListener('mouseup', (e) => {
      if (e.button === 0) this.mouse.delete('fire');
      if (e.button === 2) this.mouse.delete('ads');
      this.dragLook = false;
    });
    addEventListener('mousemove', (e) => {
      if (!this.enabled || !(this.locked || this.dragLook || this.lockUnavailable)) return;
      // Chromium occasionally reports a huge spurious delta when the pointer re-centres.
      if (Math.abs(e.movementX) > 600 || Math.abs(e.movementY) > 600) return;
      this.mouseX += e.movementX;
      this.mouseY += e.movementY;
    });
    element.addEventListener('contextmenu', (e) => e.preventDefault());
    addEventListener('wheel', (e) => {
      if (this.enabled && e.deltaY !== 0) this.pulses.add(e.deltaY > 0 ? 'swap' : 'prevWeapon');
    }, { passive: true });
    document.addEventListener('pointerlockchange', () => {
      if (!this.locked && this.enabled && this.device === 'kbm') this.onLockLost?.();
    });
  }

  get locked(): boolean {
    return document.pointerLockElement === this.element;
  }

  /** False once the embedding page has refused pointer lock outright. */
  get canLock(): boolean {
    return !this.lockUnavailable;
  }

  requestLock(): void {
    if (this.locked || this.lockUnavailable || this.device !== 'kbm') return;
    const lock = async (options?: PointerLockOptions): Promise<void> => {
      await this.element.requestPointerLock(options);
    };
    // Raw (unaccelerated) input where supported, ordinary pointer lock otherwise.
    lock({ unadjustedMovement: true }).catch((err: unknown) => {
      if (err instanceof DOMException && err.name === 'NotSupportedError') {
        lock().catch(() => undefined);
      } else if (err instanceof DOMException && err.name === 'SecurityError' && window.self !== window.top) {
        // Sandboxed iframe: fall back to unlocked mouse look.
        this.lockUnavailable = true;
      }
      // Otherwise the browser's cool-down after Escape is active; the next click tries again.
    });
  }

  releaseLock(): void {
    if (this.locked) document.exitPointerLock();
  }

  held(a: Action): boolean { return this.now.has(a); }
  pressed(a: Action): boolean { return this.now.has(a) && !this.prev.has(a); }
  released(a: Action): boolean { return !this.now.has(a) && this.prev.has(a); }

  clear(): void {
    this.keys.clear();
    this.mouse.clear();
    this.pulses.clear();
    this.touch.held.clear();
    this.touch.moveX = this.touch.moveY = this.touch.lookX = this.touch.lookY = 0;
    this.mouseX = this.mouseY = 0;
  }

  update(dt: number): void {
    const inMenu = !this.enabled;
    const s = this.settings.values;
    const invert = s.invertY ? -1 : 1;
    [this.prev, this.now] = [this.now, this.prev];
    this.now.clear();

    // --- Keyboard and mouse
    let mx = 0;
    let my = 0;
    for (const code of this.keys) {
      const a = KEYMAP[code];
      if (a) this.now.add(a);
    }
    if (this.keys.has('KeyW') || this.keys.has('ArrowUp')) my += 1;
    if (this.keys.has('KeyS') || this.keys.has('ArrowDown')) my -= 1;
    if (this.keys.has('KeyD') || this.keys.has('ArrowRight')) mx += 1;
    if (this.keys.has('KeyA') || this.keys.has('ArrowLeft')) mx -= 1;
    for (const a of this.mouse) this.now.add(a);
    for (const a of this.pulses) this.now.add(a);
    this.pulses.clear();
    const mouseGain = 0.0021 * s.mouseSensitivity * this.aimScale;
    this.lookYaw = -this.mouseX * mouseGain;
    this.lookPitch = -this.mouseY * mouseGain * invert;
    this.mouseX = this.mouseY = 0;

    // --- Gamepad
    const pad = this.activePad();
    if (pad) {
      const [lx, ly] = this.deadzone(pad.axes[0] ?? 0, pad.axes[1] ?? 0);
      const [rx, ry] = this.deadzone(pad.axes[2] ?? 0, pad.axes[3] ?? 0);
      const buttonsDown = pad.buttons.some((b) => b.pressed);
      if (lx || ly || rx || ry || buttonsDown) this.setDevice('gamepad');
      if (this.enabled) {
        mx += lx;
        my -= ly;
        const mag = Math.hypot(rx, ry);
        // Hold the stick at the rim and the turn rate ramps up, for quick 180s without twitchy micro-aim.
        this.stickRamp = mag > 0.95 ? Math.min(1, this.stickRamp + dt * 2.2) : 0;
        const curve = mag > 0 ? Math.pow(mag, 1.7) / mag : 0;
        const rate = (3.1 + this.stickRamp * 2.6) * s.stickSensitivity * this.aimScale * (1 - 0.45 * this.aimFriction);
        this.lookYaw -= rx * curve * rate * dt;
        this.lookPitch -= ry * curve * rate * 0.78 * dt * invert;
      } else {
        this.pollMenu(pad, dt);
      }
      pad.buttons.forEach((b, i) => {
        const a = PADMAP[i];
        if (a && i !== SWAP_BUTTON && !(i === BACK_BUTTON && this.scoreboard) && (b.pressed || b.value > 0.35)) this.now.add(a);
      });
      if (pad.buttons[SWAP_BUTTON]?.pressed) {
        this.padSwap += dt;
        if (this.padSwap >= HOLD_SECONDS) this.now.add('armor');
      } else {
        if (this.padSwap > 0 && this.padSwap < HOLD_SECONDS) this.now.add('swap');
        this.padSwap = 0;
      }
      if (this.scoreboard && pad.buttons[BACK_BUTTON]?.pressed) {
        this.padBack += dt;
        if (this.padBack >= BACK_HOLD) this.now.add('grenade');
      } else {
        if (this.padBack > 0 && this.padBack < BACK_HOLD) this.now.add('scores');
        this.padBack = 0;
      }
      this.menuPrev = pad.buttons.map((b) => b.pressed);
    }

    // --- Touch
    const t = this.touch;
    if (t.moveX || t.moveY || t.lookX || t.lookY || t.held.size) this.setDevice('touch');
    mx += t.moveX;
    my += t.moveY;
    const touchGain = 0.0046 * s.stickSensitivity * this.aimScale * (1 - 0.35 * this.aimFriction);
    this.lookYaw -= t.lookX * touchGain;
    this.lookPitch -= t.lookY * touchGain * invert;
    t.lookX = t.lookY = 0;
    for (const a of t.held) this.now.add(a);
    if (this.autoFire === 'hold' || (this.autoFire === 'tap' && !this.prev.has('fire'))) this.now.add('fire');
    this.autoFire = null;
    if (this.padInstead !== this.padWas) {
      this.padWas = this.padInstead;
      this.onDeviceChange?.(this.device);
    }
    // The press that closes a menu must not read as a fresh press in the match on the same frame.
    if (inMenu) for (const a of this.now) this.prev.add(a);

    const len = Math.hypot(mx, my);
    const k = len > 1 ? 1 / len : 1;
    this.moveX = mx * k;
    this.moveY = my * k;
  }

  /** A controller is connected and takes the place of the touch controls. */
  get padInstead(): boolean {
    // Some phones list a remote or a sensor as a gamepad: a real one has sticks and a full set of buttons.
    return this.settings.values.padHidesTouch && [...(navigator.getGamepads?.() ?? [])].some((p) => p?.connected && p.axes.length >= 4 && p.buttons.length >= 10);
  }
  private padWas = false;

  /** Dual-rumble haptics: strong = low-frequency motor, weak = high-frequency motor. */
  rumble(strong: number, weak: number, ms: number): void {
    if (!this.settings.values.vibration) return;
    if (this.device === 'touch') {
      if (strong > 0.3) navigator.vibrate?.(Math.min(40, ms * 0.4));
      return;
    }
    if (this.device !== 'gamepad') return;
    const actuator = this.activePad()?.vibrationActuator;
    actuator?.playEffect('dual-rumble', {
      duration: ms, strongMagnitude: clamp(strong, 0, 1), weakMagnitude: clamp(weak, 0, 1),
    }).catch(() => undefined);
  }

  private setDevice(d: InputDevice): void {
    if (d === this.device) return;
    this.device = d;
    this.onDeviceChange?.(d);
  }

  private activePad(): Gamepad | null {
    let fallback: Gamepad | null = null;
    for (const p of navigator.getGamepads?.() ?? []) {
      if (!p?.connected) continue;
      if (p.mapping === 'standard') return p;
      fallback ??= p;
    }
    return fallback;
  }

  /** Radial deadzone, rescaled so motion starts from zero at its edge. */
  private deadzone(x: number, y: number): [number, number] {
    const dz = this.settings.values.stickDeadzone;
    const m = Math.hypot(x, y);
    if (m < dz) return [0, 0];
    const k = Math.min(1, (m - dz) / (1 - dz)) / m;
    return [x * k, y * k];
  }

  private pollMenu(pad: Gamepad, dt: number): void {
    const edge = (i: number): boolean => !!pad.buttons[i]?.pressed && !this.menuPrev[i];
    if (edge(0)) this.onMenu?.('accept');
    if (edge(1)) this.onMenu?.('back');
    if (edge(9)) this.onMenu?.('back');
    const x = (pad.axes[0] ?? 0) + (pad.buttons[15]?.pressed ? 1 : 0) - (pad.buttons[14]?.pressed ? 1 : 0);
    const y = (pad.axes[1] ?? 0) + (pad.buttons[13]?.pressed ? 1 : 0) - (pad.buttons[12]?.pressed ? 1 : 0);
    this.menuRepeat -= dt;
    if (Math.max(Math.abs(x), Math.abs(y)) < 0.5) {
      this.menuRepeat = 0;
    } else if (this.menuRepeat <= 0) {
      this.menuRepeat = 0.2;
      this.onMenu?.(Math.abs(y) >= Math.abs(x) ? (y > 0 ? 'down' : 'up') : x > 0 ? 'right' : 'left');
    }
  }
}
