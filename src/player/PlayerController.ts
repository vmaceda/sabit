import { type PerspectiveCamera, Vector3 } from 'three';
import type { EventBus } from '../core/EventBus';
import { CharacterBody, Layer, type Physics, SOLID } from '../core/Physics';
import { clamp, damp, dirFromAngles, lerp, rand } from '../core/math';
import type { InputManager } from '../input/InputManager';
import type { ZipLineSystem } from './ZipLineSystem';

const GRAVITY = 21;
const WALK = 7.4;
const SPRINT = 10.6;
const JUMP = 8.4;
const COYOTE = 0.13;
const JUMP_BUFFER = 0.14;
const GAS_IMPULSE = 12.5;
const GAS_RECHARGE = 1.5;
const MAX_SPEED = 54;
export const GAS_CHARGES = 3;
export const MAX_HEALTH = 100;
export const OVERHEAL = 150;
export const MAX_ARMOR = 100;
export const ARMOR_PER_PLATE = 50;
/** Share of every hit that armor takes, while it lasts. */
const ARMOR_SHARE = 0.65;

export class PlayerController {
  /** Feet position. */
  readonly position = new Vector3();
  readonly velocity = new Vector3();
  yaw = 0;
  pitch = 0;
  moveY = 0;
  health = MAX_HEALTH;
  armor = 0;
  alive = true;
  /** Seconds of protection left after a respawn. */
  protect = 0;
  gas = GAS_CHARGES;
  sliding = false;
  sprinting = false;
  aiming = false;
  mobility = 1;
  /** Below 1 when wading. */
  wade = 1;
  /** Eased 0..1 strafe lean for the camera and viewmodel. */
  lean = 0;
  bobPhase = 0;
  landImpact = 0;
  fovKick = 0;
  /** Recoil sits on top of the aim angles and settles back to them. */
  readonly recoil = { pitch: 0, yaw: 0, pitchVel: 0, yawVel: 0 };
  onGas: ((dir: Vector3) => void) | null = null;
  onStep: (() => void) | null = null;
  onLand: ((speed: number) => void) | null = null;
  onJump: (() => void) | null = null;

  readonly body: CharacterBody;
  private readonly prev = new Vector3();
  private airTime = 0;
  private jumpBuffer = 0;
  private slideBuffer = 0;
  private slideTime = 0;
  private wishX = 0;
  private wishZ = 0;
  private eye = 1.62;
  private lastHurt = 99;
  private shake = 0;
  private stepDist = 0;
  private lowWarned = false;

  constructor(
    physics: Physics,
    private readonly events: EventBus,
    private readonly input: InputManager,
    private readonly zip: ZipLineSystem,
  ) {
    this.body = new CharacterBody(physics, 0.36, 1.78, Layer.PLAYER, SOLID | Layer.BOUNDS);
    physics.tags.set(this.body.collider.handle, { type: 'player' });
  }

  get grounded(): boolean { return this.body.grounded; }
  /** Long enough off the floor to count as a real jump rather than a kerb. */
  get airborne(): boolean { return this.airTime > 0.18; }
  get speed(): number { return this.velocity.length(); }
  get eyePosition(): Vector3 { return new Vector3(this.position.x, this.position.y + this.eye, this.position.z); }
  get chest(): Vector3 { return new Vector3(this.position.x, this.position.y + 1.1, this.position.z); }

  forward(out = new Vector3()): Vector3 {
    return dirFromAngles(this.yaw + this.recoil.yaw, this.pitch + this.recoil.pitch, out);
  }

  spawn(at: Vector3, yaw: number): void {
    this.position.copy(at);
    this.prev.copy(at);
    this.velocity.set(0, 0, 0);
    this.yaw = yaw;
    this.pitch = 0;
    this.health = MAX_HEALTH;
    this.armor = 0;
    this.alive = true;
    this.protect = 0;
    this.gas = GAS_CHARGES;
    this.sliding = false;
    this.lowWarned = false;
    this.lastHurt = 99;
    this.recoil.pitch = this.recoil.yaw = this.recoil.pitchVel = this.recoil.yawVel = 0;
    this.body.teleport(at);
    this.zip.reset();
  }

  /** Somewhere else in the same life: health, ammo and view stay. */
  move(to: Vector3): void {
    this.position.copy(to);
    this.prev.copy(to);
    this.velocity.set(0, 0, 0);
    this.sliding = false;
    this.body.teleport(to);
    this.zip.reset();
  }

  kick(pitch: number, yaw: number): void {
    this.recoil.pitchVel += pitch * 26;
    this.recoil.yawVel += rand(-1, 1) * yaw * 26;
  }

  addShake(amount: number): void {
    this.shake = Math.min(1, this.shake + amount);
  }

  heal(amount: number, cap = MAX_HEALTH): void {
    this.health = Math.max(this.health, Math.min(cap, this.health + amount));
    if (this.health > 35) this.lowWarned = false;
  }

  addArmor(amount: number): void {
    this.armor = Math.min(MAX_ARMOR, this.armor + amount);
  }

  hurt(amount: number, from: Vector3, by: string): void {
    if (!this.alive || this.protect > 0) return;
    const soaked = Math.min(this.armor, amount * ARMOR_SHARE);
    this.armor -= soaked;
    if (soaked > 0) this.events.emit('armorHit', { amount: soaked, broken: this.armor <= 0 });
    this.health = Math.max(0, this.health - (amount - soaked));
    this.lastHurt = 0;
    this.addShake(clamp(amount / 60, 0.1, 0.6));
    this.events.emit('playerDamaged', { amount, from, health: this.health });
    if (this.health <= 0) {
      this.alive = false;
      this.zip.cut();
      this.events.emit('playerDied', { killer: by });
    } else if (this.health < 30 && !this.lowWarned) {
      this.lowWarned = true;
      this.events.emit('lowHealth', {});
    }
  }

  /** Per rendered frame, real time: look and input edges only. */
  update(dt: number): void {
    if (this.alive) {
      this.yaw += this.input.lookYaw;
      this.pitch = clamp(this.pitch + this.input.lookPitch, -1.52, 1.52);
      if (this.input.pressed('jump')) this.jumpBuffer = JUMP_BUFFER;
      if (this.input.pressed('slide')) this.slideBuffer = 0.12;
      const { moveX, moveY } = this.input;
      this.moveY = moveY;
      const s = Math.sin(this.yaw);
      const c = Math.cos(this.yaw);
      this.wishX = moveX * c - moveY * s;
      this.wishZ = -moveX * s - moveY * c;
      // Sprint by holding the key, or simply by pushing a stick to its rim.
      const analog = this.input.device !== 'kbm' && moveY > 0.9;
      this.sprinting = !this.aiming && moveY > 0.3 && (this.input.held('sprint') || analog);
      this.lean = damp(this.lean, moveX, 8, dt);
    } else {
      this.wishX = this.wishZ = this.moveY = 0;
    }
    const r = this.recoil;
    // Critically damped spring back to the aim point.
    const k = 210;
    const d = 29;
    const h = Math.min(dt, 0.03);
    r.pitchVel += (-k * r.pitch - d * r.pitchVel) * h;
    r.yawVel += (-k * r.yaw - d * r.yawVel) * h;
    r.pitch += r.pitchVel * h;
    r.yaw += r.yawVel * h;
    this.shake = Math.max(0, this.shake - dt * 1.7);
    this.landImpact = damp(this.landImpact, 0, 9, dt);
    this.fovKick = damp(this.fovKick, 0, 4, dt);
    this.tug = damp(this.tug, 0, 6, dt);
    this.hang = damp(this.hang, this.zip.attached > 0 ? 1 : 0, this.zip.attached > 0 ? 9 : 4, dt);
    this.eye = damp(this.eye, !this.alive ? 0.4 : this.sliding ? 0.92 : 1.62, 13, dt);
  }

  /** Player-time physics step. */
  fixedUpdate(dt: number): void {
    this.prev.copy(this.position);
    const v = this.velocity;
    const zipping = this.zip.attached > 0;
    const wasGrounded = this.grounded;
    this.jumpBuffer -= dt;
    this.slideBuffer -= dt;
    this.lastHurt += dt;
    this.airTime = wasGrounded ? 0 : this.airTime + dt;
    this.gas = Math.min(GAS_CHARGES, this.gas + (dt / GAS_RECHARGE) * (wasGrounded ? 1.6 : 1));
    // Slow recovery to half health, so a lucky escape is worth something.
    if (this.alive && this.lastHurt > 6 && this.health < 50) this.heal(5 * dt, 50);

    const [wasX, wasZ] = [v.x, v.z];
    this.zip.fixedUpdate(dt, this);
    if (this.zip.attached > this.wasHung) this.tug = 1;
    this.wasHung = this.zip.attached;

    if (this.slideBuffer > 0) {
      this.slideBuffer = 0;
      if (this.zip.cut()) {
        this.sliding = !wasGrounded;
      } else if (wasGrounded && Math.hypot(v.x, v.z) > 4) {
        this.sliding = true;
        this.slideTime = 0;
        const h = Math.hypot(v.x, v.z);
        const boost = Math.max(h, 13.5) / h;
        v.x *= boost;
        v.z *= boost;
      } else if (!wasGrounded) {
        // Air-slide: dive, and carry the drop into a ground slide on landing.
        this.sliding = true;
        this.slideTime = 0;
        v.y = Math.min(v.y, -4);
      }
    }
    if (this.sliding) {
      this.slideTime += dt;
      const h = Math.hypot(v.x, v.z);
      if ((wasGrounded && (h < 4.5 || this.slideTime > 1.6)) || !this.input.held('slide') && this.slideTime > 0.35) this.sliding = false;
    }

    if (this.jumpBuffer > 0) {
      if ((wasGrounded || this.airTime < COYOTE) && !zipping) {
        v.y = JUMP;
        this.airTime = COYOTE;
        this.jumpBuffer = 0;
        this.sliding = false;
        this.onJump?.();
      } else if (this.gas >= 1) {
        this.jumpBuffer = 0;
        this.gasBurst();
      }
    }

    const max = (this.aiming ? WALK * 0.62 : this.sprinting ? SPRINT : WALK) * this.mobility * this.wade;
    if (wasGrounded && v.y <= 0.5) {
      const speed = Math.hypot(v.x, v.z);
      const friction = this.sliding ? 0.55 : 9.5;
      if (speed > 0) {
        const k = Math.max(0, speed - Math.max(speed, 2) * friction * dt) / speed;
        v.x *= k;
        v.z *= k;
      }
      if (!this.sliding) this.accelerate(max, 11, dt);
      v.y = 0;
    } else {
      // Classic arena air control: a low wish-speed cap with high acceleration lets strafing redirect momentum.
      const h = Math.hypot(v.x, v.z);
      this.accelerate(h > max ? 2.4 : max * 0.9, h > max ? 16 : 3.2, dt);
      v.y -= GRAVITY * (zipping ? 0.5 : 1) * dt;
    }

    // Bend of the flight, for the lean: the push across the way it is going.
    const flat = Math.hypot(v.x, v.z);
    const bend = !wasGrounded && flat > 6 && dt > 0 ? ((v.x - wasX) * -v.z + (v.z - wasZ) * v.x) / (flat * dt) : 0;
    this.bank = damp(this.bank, clamp(bend / 26, -1, 1), 5, dt);

    const speed = v.length();
    if (speed > MAX_SPEED) v.multiplyScalar(lerp(1, MAX_SPEED / speed, Math.min(1, dt * 6)));

    const fall = v.y;
    this.body.setSnap(wasGrounded && v.y <= 0.5 && !zipping);
    this.body.move(this.position, v, dt);
    if (this.grounded && !wasGrounded && fall < -4) {
      this.landImpact = clamp(-fall / 24, 0.1, 1);
      this.onLand?.(-fall);
    }
    if (this.grounded && !this.sliding) {
      this.stepDist += Math.hypot(v.x, v.z) * dt;
      if (this.stepDist > (this.sprinting ? 2.9 : 2.3)) {
        this.stepDist = 0;
        this.onStep?.();
      }
      this.bobPhase += Math.hypot(v.x, v.z) * dt * 1.25;
    }
    // Below any stage's own rescue from water or a fall, which comes first.
    if (this.position.y < -20) {
      this.position.y = 14;
      v.set(0, 0, 0);
    }
  }

  applyCamera(camera: PerspectiveCamera, alpha: number, baseFov: number, zoom: number): number {
    camera.position.lerpVectors(this.prev, this.position, alpha);
    const bob = this.grounded && !this.sliding ? Math.min(1, Math.hypot(this.velocity.x, this.velocity.z) / 9) * (this.aiming ? 0.2 : 1) : 0;
    camera.position.y += this.eye + Math.sin(this.bobPhase * 2) * 0.028 * bob - this.landImpact * 0.22;
    const s = this.shake * this.shake;
    const t = performance.now() / 1000;
    const swing = this.zip.attached === 1 ? (this.zip.hooks[0].state === 'latched' ? 1 : -1) * 0.055 : 0;
    this.roll = damp(this.roll, -this.lean * 0.018 + swing - this.bank * (this.aiming ? 0.05 : 0.2) + (this.sliding ? 0.05 : 0) + (this.alive ? 0 : 0.6), 7, 1 / 60);
    camera.rotation.set(
      this.pitch + this.recoil.pitch - Math.sin(this.tug * Math.PI) * 0.028 + s * 0.05 * Math.sin(t * 47),
      this.yaw + this.recoil.yaw + s * 0.05 * Math.sin(t * 53 + 1),
      this.roll + s * 0.05 * Math.sin(t * 41 + 2),
      'YXZ',
    );
    const rush = clamp((this.speed - 11) / 34, 0, 1);
    return Math.min(125, (baseFov + rush * 15 + this.fovKick * 14) * zoom);
  }
  private roll = 0;
  /** -1..1, leaning into the bend of a flight; 0..1 hanging in the lines; 1 as they bite, fading. */
  bank = 0;
  hang = 0;
  tug = 0;
  private wasHung = 0;

  private accelerate(wishSpeed: number, accel: number, dt: number): void {
    const m = Math.hypot(this.wishX, this.wishZ);
    if (m < 0.01) return;
    const dx = this.wishX / m;
    const dz = this.wishZ / m;
    const wish = wishSpeed * Math.min(1, m);
    const add = wish - (this.velocity.x * dx + this.velocity.z * dz);
    if (add <= 0) return;
    const a = Math.min(accel * Math.max(wish, WALK) * dt, add);
    this.velocity.x += dx * a;
    this.velocity.z += dz * a;
  }

  private gasBurst(): void {
    this.gas -= 1;
    const dir = new Vector3(this.wishX, 0, this.wishZ);
    if (dir.lengthSq() < 0.05) this.forward(dir);
    else dir.normalize().addScaledVector(new Vector3(0, 1, 0), Math.max(0.42, Math.sin(this.pitch) * 0.9));
    dir.normalize();
    const v = this.velocity;
    // Never fight a fall: the burst first arrests downward speed, then adds its impulse.
    if (v.y < 0) v.y *= 0.25;
    v.addScaledVector(dir, GAS_IMPULSE);
    v.y += 2.5;
    this.fovKick = 1;
    this.onGas?.(dir);
  }
}
