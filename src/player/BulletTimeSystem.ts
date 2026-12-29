import type { EventBus } from '../core/EventBus';
import { clamp, damp, lerp } from '../core/math';

export const BULLET_TIME_SCALE = 0.25;
/** The player's own body slows less than the world. Aim is never slowed. */
export const PLAYER_TIME_SCALE = 0.55;
const MIN_TO_START = 15;
const DRAIN = 15;

/** Focus meter and world time dilation. */
export class BulletTimeSystem {
  focus = 60;
  active = false;
  /** Smoothed world time scale. */
  scale = 1;
  /** Kills made during the current activation. */
  streak = 0;

  constructor(private readonly events: EventBus) {}

  /** 0 = real time, 1 = fully slowed. */
  get depth(): number {
    return clamp((1 - this.scale) / (1 - BULLET_TIME_SCALE), 0, 1);
  }

  get playerScale(): number {
    return lerp(1, PLAYER_TIME_SCALE, this.depth);
  }

  toggle(): boolean {
    if (this.active) this.stop();
    else if (this.focus >= MIN_TO_START) {
      this.active = true;
      this.streak = 0;
      this.events.emit('focus', { active: true });
    } else return false;
    return true;
  }

  stop(): void {
    if (!this.active) return;
    this.active = false;
    this.events.emit('focus', { active: false });
  }

  gain(amount: number): void {
    this.focus = clamp(this.focus + amount, 0, 100);
  }

  reset(): void {
    this.stop();
    this.focus = 60;
    this.scale = 1;
  }

  /** `dt` is real time; the meter does not stretch with the effect it powers. */
  update(dt: number, speed: number, zipping: boolean, airborne: boolean): void {
    if (this.active) {
      this.focus = Math.max(0, this.focus - DRAIN * dt);
      if (this.focus <= 0) this.stop();
    } else {
      this.gain(1.2 * dt);
    }
    if (airborne && speed > 14) this.gain((speed - 12) * (zipping ? 0.5 : 0.22) * dt * (this.active ? 0.4 : 1));
    this.scale = damp(this.scale, this.active ? BULLET_TIME_SCALE : 1, this.active ? 11 : 7, dt);
    if (Math.abs(this.scale - 1) < 0.002 && !this.active) this.scale = 1;
  }
}
