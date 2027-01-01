import {
  DepthTexture,
  DirectionalLight, Group, HalfFloatType, HemisphereLight, Matrix4, type Mesh, type Object3D, PerspectiveCamera, PointLight, Quaternion, type ShaderMaterial, Vector2, Vector3,
  WebGLRenderTarget, type WebGLRenderer,
} from 'three';
import { PLAYER } from '../game/Match';
import type { Engine } from '../core/Engine';
import type { EventBus } from '../core/EventBus';
import type { SettingsManager } from '../core/SettingsManager';
import { clamp, damp, jitterDirection, lerp, rand, smoothstep } from '../core/math';
import type { Effects } from '../fx/Effects';
import type { InputManager } from '../input/InputManager';
import type { PlayerController } from '../player/PlayerController';
import type { Projectiles } from './Projectiles';
import type { Rockets } from './Rockets';
import type { HandGrip } from './HandGrips';
import { ReloadAnimator } from './ReloadAnimator';
import { RELOAD_SPEED, RELOADS, type ReloadClip, type ReloadCue } from './ReloadClips';
import { type FireMode, WEAPONS, WEAPON_ORDER, type WeaponDef, type WeaponId } from './WeaponDefs';
import { type WeaponModel, WeaponModelFactory } from './WeaponModelFactory';

interface Slot {
  def: WeaponDef;
  ammo: number;
  reserve: number;
  mode: number;
  /** Clip and time to pick up from when a reload was broken off after the magazine left the gun. */
  pending: { empty: boolean; from: number } | null;
}

const SCOPE_FOV = 11;

/** Seconds into its sound file at which each reload cue is heard to happen, less any time its movement takes: the file starts that much ahead. */
const SOUND_LEAD: Record<WeaponId, Partial<Record<ReloadCue, number>>> = {
  ar15: { release: 0.015, align: 0.03, magIn: 0.195, pouch: 0.03, boltHome: 0.115, settle: 0.06 },
  volk: { release: 0.012, align: 0.025, magIn: 0.182, pouch: 0.03, boltBack: 0.053, boltHome: 0.1, settle: 0.055 },
  summit: { release: 0.015, align: 0.03, magIn: 0.217, pouch: 0.03, boltHome: 0.066, settle: 0.07 },
  kestrel: { release: 0.011, align: 0.022, magIn: 0.165, pouch: 0.02, boltHome: 0.1, settle: 0.05 },
  rpg: {},
};

/** How the left hand holds an item, and what the gun does meanwhile. */
export interface OffhandHold {
  grip: HandGrip;
  /** In first-person space. */
  elbow: Vector3;
  /** 0 fingers closed, 1 let go. */
  open: number;
  /** Shift and turn of the gun: x, y, z, pitch, yaw, roll. */
  gun: readonly [number, number, number, number, number, number];
  /** The hand is on its way back: the gun works again. */
  yields?: boolean;
}

export class WeaponSystem {
  readonly factory = new WeaponModelFactory();
  current: WeaponId = 'ar15';
  /** 0 = hip, 1 = sights. */
  ads = 0;
  onDryFire: (() => void) | null = null;
  onReload: ((cue: ReloadCue, id: WeaponId) => void) | null = null;
  onSwap: ((to: WeaponId, from: WeaponId) => void) | null = null;
  onMelee: (() => void) | null = null;

  private readonly slots = new Map<WeaponId, Slot>();
  private readonly holder = new Group();
  private readonly flash = WeaponModelFactory.muzzleFlash();
  private readonly viewFlash = new PointLight('#ffae60', 0, 2.5, 2);
  private flashLife = 0;
  private cooldown = 0;
  private bloom = 0;
  private burstLeft = 0;
  private triggerQueued = 0;
  /** Seconds left; the clip runs from 0 to 1 over its length. */
  /** Clip time left, which runs RELOAD_SPEED times as fast as the player's. */
  private reloading = 0;
  private reloadEmpty = false;
  private reloadCue = 0;
  /** Sounds of the running clip still to start, in order. */
  private reloadSounds: [t: number, cue: ReloadCue][] = [];
  private committed = false;
  private readonly hands = new ReloadAnimator();
  private swapTo: WeaponId | null = null;
  private swapT = 0;
  private kickZ = 0;
  private kickRot = 0;
  private cycle = 0;
  private readonly sway = new Vector2();
  private flyPose = 0;
  private flourish = 0;
  private melee = 0;
  private meleeHit = false;
  private meleeCooldown = 0;
  private sprintPose = 0;
  /** What the left hand holds while it is off the gun, and how far it has got there. */
  private offhand: Object3D | null = null;
  private offhandHold: OffhandHold | null = null;
  private offhandWeight = 0;
  private readonly scopeCam = new PerspectiveCamera(SCOPE_FOV, 1, 0.3, 620);
  private readonly scopeTarget = new WebGLRenderTarget(768, 768, { type: HalfFloatType, depthTexture: new DepthTexture(768, 768) });
  private readonly scopeMarked = new WebGLRenderTarget(768, 768, { type: HalfFloatType, depthBuffer: false });

  constructor(
    private readonly engine: Engine,
    private readonly settings: SettingsManager,
    private readonly events: EventBus,
    private readonly input: InputManager,
    private readonly player: PlayerController,
    private readonly projectiles: Projectiles,
    private readonly rockets: Rockets,
    private readonly fx: Effects,
  ) {
    const v = engine.viewScene;
    v.add(this.holder);
    const key = new DirectionalLight('#ffc48e', 3.4);
    key.position.set(-1.4, 1.8, 0.8);
    const rim = new DirectionalLight('#7fb0ff', 1.3);
    rim.position.set(1.5, 0.6, -1.5);
    v.add(key, rim, new HemisphereLight('#c5cfee', '#5a4538', 0.8), this.viewFlash);
    this.flash.group.visible = false;
    this.resetAmmo();
    this.show('ar15');
    // The other guns are put together while nothing else happens, so the first swap does not stutter.
    const idle = window.requestIdleCallback ?? ((f: () => void) => window.setTimeout(f, 400));
    const warm = (rest: WeaponId[]): void => { if (rest.length) idle(() => { this.factory.get(rest[0]!); warm(rest.slice(1)); }); };
    warm(WEAPON_ORDER.filter((w) => w !== 'ar15'));
    this.factory.onReplaced = (id) => { if (id === this.current) this.show(id); };
    engine.onPreRender = (r) => this.renderScope(r);
    this.resizeScope();
    settings.onChange((_, k) => { if (k === 'quality') this.resizeScope(); });
  }

  get slot(): Slot { return this.slots.get(this.current) as Slot; }
  get def(): WeaponDef { return this.slot.def; }
  get fireMode(): FireMode { return this.def.modes[this.slot.mode] as FireMode; }
  get isReloading(): boolean { return this.reloading > 0; }
  get reloadProgress(): number { return this.reloading > 0 ? clamp(1 - this.reloading / this.reloadLength, 0, 1) : 0; }
  private get reloadLength(): number { return this.clip.length; }
  /** Clip seconds into the reload. */
  private get reloadClock(): number { return this.reloadLength - Math.max(this.reloading, 0); }
  private get clip(): ReloadClip { return RELOADS[this.current][this.reloadEmpty ? 'empty' : 'loaded']; }
  /** 0..1 while the player is busy with the gun: softens the background. */
  get attention(): number { return this.hands.attention * (1 - this.ads * 0.35); }
  /** Camera follow-through in radians. It never moves the aim. */
  get cameraSway(): Vector3 { return this.hands.camera; }
  get model(): WeaponModel { return this.factory.get(this.current); }
  /** Current cone half-angle, for the crosshair. */
  get spread(): number {
    const d = this.def;
    const move = this.player.airborne ? 1 : clamp(Math.hypot(this.player.velocity.x, this.player.velocity.z) / 10, 0, 1);
    return lerp(d.spreadHip + d.spreadMove * move, d.spreadAds + d.spreadMove * move * 0.06, this.ads) + this.bloom * (1 - this.ads * 0.6);
  }
  get zoom(): number { return lerp(1, this.def.adsZoom, this.ads); }
  /** Look sensitivity multiplier; the scope needs far finer control. */
  get aimScale(): number { return lerp(1, this.model.lens ? 0.26 : this.def.adsZoom * 0.85, this.ads); }

  resetAmmo(): void {
    for (const id of WEAPON_ORDER) {
      const def = WEAPONS[id];
      this.slots.set(id, { def, ammo: def.magazine, reserve: def.reserve, mode: 0, pending: null });
    }
    this.reloading = 0;
    this.swapTo = null;
    this.cooldown = 0;
  }

  /** Whether any gun has room for more spare rounds. */
  get needsAmmo(): boolean {
    return [...this.slots.values()].some((s) => s.reserve < s.def.reserve);
  }

  /** True when a rocket was among it. */
  addRocket(): void {
    const s = this.slots.get('rpg');
    if (s && s.ammo + s.reserve < s.def.magazine + s.def.reserve) s.reserve++;
  }

  addAmmo(): boolean {
    const rpg = this.slots.get('rpg');
    const before = rpg?.reserve ?? 0;
    for (const s of this.slots.values()) s.reserve = Math.min(s.def.reserve, s.reserve + s.def.magazine * 2);
    return (rpg?.reserve ?? 0) > before;
  }

  /** The left hand is busy, so the gun cannot be used. */
  private get handBusy(): boolean { return !!this.offhand && !this.offhandHold?.yields; }

  /** Takes the left hand off the gun for `item`. False while the guns are being swapped or the hand holds something else. */
  freeLeftHand(item: Object3D | null = null): boolean {
    if (this.swapTo || this.melee > 0) return false;
    if (item && this.offhand && this.offhand !== item) return false;
    this.breakOffReload();
    this.burstLeft = 0;
    this.flourish = 0;
    return true;
  }

  /** `item` sits in first-person space and is held by the left hand. */
  setOffhand(item: Object3D | null, weight: number, hold: OffhandHold | null = null): void {
    if (this.offhand !== item) {
      this.offhand?.removeFromParent();
      if (item) this.holder.add(item);
      this.offhand = item;
    }
    this.offhandHold = item ? hold : null;
    this.offhandWeight = item ? weight : 0;
  }

  /** Too near for a launcher: the blast would reach the player. */
  unsafeAt(distance: number): boolean { return this.current === 'rpg' && distance < 13; }

  /** Pulling the trigger would do something: shoot, or start a reload. */
  get ready(): boolean {
    return this.player.alive && !this.handBusy && !this.swapTo && this.reloading <= 0 && this.melee <= 0 && (this.slot.ammo > 0 || this.slot.reserve > 0);
  }

  /** Little spin-and-catch used by taunts. */
  playFlourish(): void {
    if (this.reloading <= 0 && this.melee <= 0 && !this.offhand) this.flourish = 1;
  }

  /** Per frame, real time: input edges and viewmodel animation. */
  update(dt: number, simDt: number): void {
    const { input, player } = this;
    if (this.handBusy) this.triggerQueued = 0;
    else if (player.alive) {
      if (input.pressed('fire')) this.triggerQueued = 0.1;
      if (input.pressed('reload')) this.startReload();
      if (input.pressed('swap')) this.step(1);
      if (input.pressed('prevWeapon')) this.step(-1);
      WEAPON_ORDER.forEach((id, i) => { if (input.pressed(`weapon${i + 1}` as 'weapon1')) this.swap(id); });
      if (input.pressed('fireMode')) {
        this.slot.mode = (this.slot.mode + 1) % this.def.modes.length;
        this.onDryFire?.();
      }
      if (input.pressed('melee') && this.meleeCooldown <= 0) {
        this.melee = 0.34;
        this.meleeCooldown = 0.7;
        this.meleeHit = false;
        this.breakOffReload();
      }
    }
    const wantAds = player.alive && !this.handBusy && input.held('ads') && !this.swapTo && !(this.reloading > 0 && this.model.lens) && this.melee <= 0;
    this.ads = clamp(this.ads + ((wantAds ? 1 : -1) * dt) / this.def.adsTime, 0, 1);
    player.aiming = this.ads > 0.4;
    player.mobility = this.def.mobility;
    this.triggerQueued -= dt;
    this.animate(dt, simDt);
  }

  /** Player-time step: fire control, reload and swap timing. */
  fixedUpdate(dt: number): void {
    this.cooldown -= dt;
    this.meleeCooldown -= dt;
    this.bloom = Math.max(0, this.bloom - dt * 0.05);
    if (this.melee > 0) {
      this.melee -= dt;
      if (!this.meleeHit && this.melee < 0.24) {
        this.meleeHit = true;
        this.onMelee?.();
      }
    }
    if (this.swapTo) {
      const before = this.swapT;
      this.swapT += dt / this.def.swapTime;
      if (before < 0.5 && this.swapT >= 0.5) {
        this.current = this.swapTo;
        this.show(this.current);
      }
      if (this.swapT >= 1) {
        this.swapTo = null;
        if (this.slot.pending) this.startReload();
      }
      return;
    }
    if (this.reloading > 0) {
      this.reloading -= dt * RELOAD_SPEED;
      this.runCues();
      return;
    }
    if (!this.player.alive || this.melee > 0.05 || this.handBusy) return;
    // A melee broke the reload off with the gun open: finish it before anything else.
    if (this.slot.pending) { this.startReload(); return; }
    // Nothing else to do with an empty tube: reach for the next rocket as soon as the smoke lets go.
    if (this.current === 'rpg' && this.slot.ammo <= 0 && this.slot.reserve > 0 && this.cooldown <= 0) { this.startReload(); return; }
    const mode = this.fireMode;
    const held = this.input.held('fire');
    const pull = this.triggerQueued > 0;
    if (this.burstLeft > 0 || (mode === 'auto' ? held || pull : pull)) {
      if (this.cooldown > 0) return;
      if (this.slot.ammo <= 0) {
        this.burstLeft = 0;
        this.triggerQueued = 0;
        this.onDryFire?.();
        this.cooldown = 0.25;
        this.startReload();
        return;
      }
      if (this.burstLeft > 0) this.burstLeft--;
      else if (mode === 'burst') this.burstLeft = 2;
      this.triggerQueued = 0;
      this.shoot();
      this.cooldown = 60 / this.def.rpm + (mode === 'burst' && this.burstLeft === 0 ? 0.16 : 0);
    }
  }

  /** Muzzle in world space, approximated through the first-person camera. */
  muzzleWorld(): Vector3 {
    const m = this.model;
    return this.viewToWorld(m.root.localToWorld(m.muzzle.clone()));
  }

  private viewToWorld(p: Vector3): Vector3 {
    // The two cameras differ in FOV; scale laterally so the point lands on the same pixel.
    const k = this.fovRatio;
    return p.set(p.x * k, p.y * k, p.z).applyMatrix4(this.engine.camera.matrixWorld);
  }

  /** How much smaller things look than to a wide open eye, through the scope if one is up. */
  get shrink(): number {
    // The glass fills about half the height of the screen.
    const fov = this.model.lens && this.ads > 0.5 ? SCOPE_FOV * 2 : this.engine.camera.fov;
    return Math.tan((fov * Math.PI) / 360) / Math.tan((75 * Math.PI) / 360);
  }

  private get fovRatio(): number {
    return Math.tan((this.engine.camera.fov * Math.PI) / 360) / Math.tan((this.engine.viewCamera.fov * Math.PI) / 360);
  }

  private shoot(): void {
    const d = this.def;
    const { player } = this;
    this.slot.ammo--;
    const dir = jitterDirection(player.forward(), this.spread);
    const muzzle = this.muzzleWorld();
    if (d.id === 'rpg') { this.launch(dir, muzzle); return; }
    this.projectiles.fire({
      origin: player.eyePosition, direction: dir, speed: d.projectileSpeed, damage: d.damage, owner: PLAYER, side: 0, weapon: d.id, headMultiplier: d.headMultiplier,
      falloffStart: d.falloffStart, falloffPerMetre: d.falloffPerMetre, impulse: d.impulse, propDamage: d.propDamage, penetration: d.penetration, punch: d.punch,
      color: d.tracer, width: d.id === 'summit' ? 0.035 : 0.017, visualFrom: muzzle,
    });
    const power = d.id === 'summit' ? 2.2 : d.id === 'volk' ? 0.8 : 1;
    this.fx.muzzle(muzzle, dir, power, d.tracer);
    this.bloom = Math.min(0.03, this.bloom + d.spreadPerShot);
    const steady = lerp(1, 0.72, this.ads);
    player.kick(d.recoilPitch * steady * rand(0.85, 1.15), d.recoilYaw * steady);
    this.kickZ += d.kick;
    this.kickRot += d.kick * 1.7;
    this.cycle = 1;
    this.flashLife = 1;
    this.flash.group.rotation.z = rand(0, 6.28);
    this.flash.group.scale.setScalar((d.id === 'summit' ? 2 : d.id === 'volk' ? 0.8 : 1) * rand(0.85, 1.2));
    (this.flash.material.uniforms.seed as { value: number }).value = Math.random();
    const right = new Vector3(1, 0, 0).transformDirection(this.engine.camera.matrixWorld);
    const up = new Vector3(0, 1, 0).transformDirection(this.engine.camera.matrixWorld);
    const eject = this.viewToWorld(this.model.root.localToWorld(this.model.eject.clone()));
    this.fx.ejectCasing(eject, right, up, player.velocity, d.id === 'summit' ? 1.7 : d.id === 'ar15' ? 1.15 : 0.85);
    this.input.rumble(...d.rumble);
    this.events.emit('weaponFired', { weapon: d.id });
  }

  /** A rocket goes out at the front and its blast out at the back. */
  private launch(dir: Vector3, muzzle: Vector3): void {
    const d = this.def;
    const { player } = this;
    this.rockets.fire(player.eyePosition, muzzle, dir, PLAYER, 0);
    // The rear of the tube is behind the eye, where the two cameras no longer agree: measure it from the shoulder.
    const rear = player.eyePosition.addScaledVector(dir, -0.55).addScaledVector(new Vector3(1, 0, 0).transformDirection(this.engine.camera.matrixWorld), 0.16);
    this.fx.rocketLaunch(muzzle, rear, dir, player.velocity);
    this.bloom = Math.min(0.03, this.bloom + d.spreadPerShot);
    player.kick(d.recoilPitch * rand(0.9, 1.1), d.recoilYaw);
    player.addShake(0.42);
    // The tube itself hardly recoils: it jumps as the weight in front leaves it.
    this.kickZ += d.kick;
    this.kickRot += d.kick * 1.5;
    this.flashLife = 1;
    this.flash.group.rotation.z = rand(0, 6.28);
    this.flash.group.scale.setScalar(2.4);
    (this.flash.material.uniforms.seed as { value: number }).value = Math.random();
    this.input.rumble(...d.rumble);
    this.events.emit('weaponFired', { weapon: d.id });
  }

  private startReload(): void {
    const s = this.slot;
    if (this.reloading > 0 || this.swapTo) return;
    if (!s.pending && (s.ammo >= s.def.magazine || s.reserve <= 0)) return;
    this.reloadEmpty = s.pending ? s.pending.empty : s.ammo === 0;
    const from = s.pending?.from ?? 0;
    this.reloading = this.reloadLength - from;
    this.committed = from >= this.clip.commit;
    this.reloadCue = this.clip.cues.findIndex(([t]) => t >= from);
    const lead = SOUND_LEAD[this.current];
    this.reloadSounds = this.clip.cues.filter(([t]) => t >= from).map(([t, cue]): [number, ReloadCue] => [t - (lead[cue] ?? 0) * RELOAD_SPEED, cue]).sort((a, b) => a[0] - b[0]);
    s.pending = null;
    this.burstLeft = 0;
  }

  /** Stops a reload. Work already done is kept, so the next one resumes from the last sensible point. */
  private breakOffReload(): void {
    if (this.reloading <= 0) return;
    const { clip } = this;
    const q = this.reloadClock;
    const closed = clip.cues.find(([, c]) => c === 'boltHome')?.[0] ?? 0;
    if (this.committed) {
      // Loaded, but an empty gun still has to be charged.
      if (q < closed) this.slot.pending = { empty: this.reloadEmpty, from: clip.commit };
    } else if (clip.noMag[0] >= 0 && q >= clip.noMag[0]) {
      this.slot.pending = { empty: this.reloadEmpty, from: clip.resume };
    }
    this.reloading = 0;
  }

  private runCues(): void {
    const { clip } = this;
    const q = this.reloadClock;
    while (this.reloadSounds[0] && q >= this.reloadSounds[0][0]) this.onReload?.(this.reloadSounds.shift()![1], this.current);
    while (this.reloadCue >= 0 && this.reloadCue < clip.cues.length && q >= clip.cues[this.reloadCue]![0]) {
      this.reloadEffect(clip.cues[this.reloadCue++]![1]);
    }
    if (!this.committed && q >= clip.commit) { this.committed = true; this.finishReload(); }
  }

  /** Everything a cue sets off besides its sound: jolt, rumble, smoke, dust and the thrown magazine. */
  private reloadEffect(cue: ReloadCue): void {
    const { player, fx } = this;
    const id = this.current;
    const m = this.model;
    this.hands.jolt(cue, id);
    const world = (p: Vector3): Vector3 => this.viewToWorld(m.root.localToWorld(p.clone()));
    const cam = this.engine.camera.matrixWorld;
    const right = new Vector3(1, 0, 0).transformDirection(cam);
    const up = new Vector3(0, 1, 0).transformDirection(cam);
    const big = id === 'summit' ? 1.5 : id === 'kestrel' ? 0.7 : 1;
    if (cue === 'magDrop' && m.parts.mag) {
      const spin = new Vector3(rand(-5, -2), rand(-2, 2), rand(3, 7)).applyMatrix4(new Matrix4().extractRotation(cam));
      const vel = player.velocity.clone().addScaledVector(up, rand(-0.1, 0.15)).addScaledVector(right, rand(-1.15, -0.8));
      m.root.updateMatrixWorld(true);
      const view = m.parts.mag.getWorldQuaternion(new Quaternion());
      fx.dropMagazine(id, this.viewToWorld(m.parts.mag.localToWorld(RELOADS[id].grip.clone())), this.engine.camera.quaternion.clone().multiply(view), vel, spin, this.fovRatio);
      fx.chamberSmoke(world(m.eject), right, up, player.velocity, big);
    } else if (cue === 'magOut') {
      fx.gunDust(world(RELOADS[id].grip), up.clone().negate(), player.velocity, 3);
    } else if (cue === 'magIn') {
      fx.gunDust(world(RELOADS[id].grip.clone().setY(-0.02)), up.clone().negate(), player.velocity, 7);
      this.input.rumble(0.3 * big, 0.45, 55);
    } else if (cue === 'boltBack') {
      fx.chamberSmoke(world(m.eject), right, up, player.velocity, big * 0.7);
      this.input.rumble(0.1, 0.35, 40);
    } else if (cue === 'boltHome') {
      fx.actionGlint(world(m.eject), right, up, player.velocity);
      fx.gunDust(world(m.eject), right, player.velocity, 5);
      this.input.rumble(0.55 * big, 0.6, 70);
    } else if (cue === 'tap') {
      this.input.rumble(0.12, 0.25, 35);
    }
  }

  private finishReload(): void {
    const s = this.slot;
    const n = Math.min(s.def.magazine - s.ammo, s.reserve);
    s.ammo += n;
    s.reserve -= n;
  }

  private step(dir: number): void {
    const i = WEAPON_ORDER.indexOf(this.swapTo ?? this.current);
    this.swap(WEAPON_ORDER[(i + dir + WEAPON_ORDER.length) % WEAPON_ORDER.length] as WeaponId);
  }

  private swap(id: WeaponId): void {
    if (id === (this.swapTo ?? this.current)) return;
    if (this.swapTo && this.swapT >= 0.5) { this.swapT = 1 - this.swapT; } else if (!this.swapTo) this.swapT = 0;
    this.breakOffReload();
    this.swapTo = id;
    this.burstLeft = 0;
    this.onSwap?.(id, this.current);
  }

  private show(id: WeaponId): void {
    this.holder.clear();
    if (this.offhand) this.holder.add(this.offhand);
    const m = this.factory.get(id);
    this.holder.add(m.root);
    if (m.parts.mag && id !== 'rpg') this.fx.prepareMagazine(id, m.parts.mag, m.rounds, RELOADS[id].grip);
    this.flash.group.position.copy(m.muzzle);
    m.root.add(this.flash.group);
  }

  private animate(dt: number, simDt: number): void {
    const { player, input } = this;
    const m = this.model;
    const d = this.def;
    this.kickZ = damp(this.kickZ, 0, 15, simDt);
    this.kickRot = damp(this.kickRot, 0, 13, simDt);
    this.cycle = Math.max(0, this.cycle - simDt * (d.id === 'summit' ? 2.4 : 15));
    this.flourish = Math.max(0, this.flourish - dt / 0.85);
    this.flashLife = Math.max(0, this.flashLife - simDt * 22);
    this.sway.x = damp(this.sway.x, clamp(input.lookYaw / Math.max(dt, 0.001), -8, 8) * 0.006, 11, dt);
    this.sway.y = damp(this.sway.y, clamp(input.lookPitch / Math.max(dt, 0.001), -8, 8) * 0.006, 11, dt);
    const speed = Math.hypot(player.velocity.x, player.velocity.z);
    const running = player.sprinting && player.grounded && !input.held('fire') && this.reloading <= 0 && this.ads < 0.1;
    this.sprintPose = damp(this.sprintPose, running ? 1 : 0, 9, dt);
    // On the lines the gun trails low beside the hip; firing or aiming brings it straight back up.
    const calm = !input.held('fire') && this.reloading <= 0 && !this.swapTo && this.ads < 0.1 && !this.offhand;
    const flying = calm ? player.hang * clamp((player.speed - 6) / 12, 0, 1) : 0;
    this.flyPose = damp(this.flyPose, flying, flying < this.flyPose && !calm ? 24 : 7, dt);

    const a = smoothstep(0, 1, this.ads);
    const free = 1 - a * 0.92;
    const t = performance.now() / 1000;
    const bob = player.grounded && !player.sliding ? clamp(speed / 9, 0, 1) * free : 0;
    const p = m.hip.clone().lerp(new Vector3(-m.sight.x, -m.sight.y, -m.eyeRelief - m.sight.z), a);
    p.x += Math.cos(player.bobPhase) * 0.012 * bob + this.sway.x * 0.5 * free;
    p.y += Math.sin(player.bobPhase * 2) * 0.009 * bob - this.sway.y * 0.5 * free - player.landImpact * 0.06 * free + Math.sin(t * 1.4) * 0.0014 * free;
    p.y += clamp(-player.velocity.y * 0.0012, -0.03, 0.03) * free;
    p.z += this.kickZ * lerp(1, 0.55, a);
    let rx = this.kickRot * lerp(1.5, 0.25, a) + this.sway.y * free;
    let ry = -this.sway.x * 1.2 * free;
    let rz = -player.lean * 0.05 * free - this.sway.x * 0.8 * free + (player.sliding ? 0.18 * free : 0);

    // Sprint: gun carried across the chest.
    p.x -= 0.03 * this.sprintPose;
    p.y -= 0.02 * this.sprintPose;
    ry += 0.62 * this.sprintPose;
    rx -= 0.18 * this.sprintPose;
    rz += 0.12 * this.sprintPose;

    const f = this.flyPose;
    p.x += 0.035 * f - player.bank * 0.03 * free;
    p.y -= 0.05 * f + player.tug * 0.03 * free;
    p.z += 0.05 * f + player.tug * 0.045 * free;
    rx -= 0.2 * f - Math.sin(t * 9) * 0.006 * f;
    ry += 0.3 * f;
    rz -= 0.42 * f - player.bank * 0.22 * free;

    if (this.swapTo) {
      const k = 1 - Math.abs(this.swapT * 2 - 1);
      p.y -= k * 0.26;
      rx -= k * 0.9;
    }

    // The reload clip poses the hands, the magazine and the gun. Aiming keeps the sights closer to the eye.
    const h = this.hands;
    const q0 = this.reloading > 0 ? this.reloadClock : this.slot.pending ? this.slot.pending.from : -1;
    if (this.reloading <= 0 && this.slot.pending) this.reloadEmpty = this.slot.pending.empty;
    h.update(this.current, m, q0 >= 0 ? this.clip : null, q0, simDt, input.held('fire') && player.alive, this.slot.ammo > 0);
    const near = lerp(1, 0.42, a);
    p.addScaledVector(h.position, near);
    rx += h.rotation.x * near;
    ry += h.rotation.y * near;
    rz += h.rotation.z * lerp(1, 0.7, a);
    const moving = m.parts.slide ?? m.parts.bolt;
    if (moving) {
      const locked = this.slot.ammo === 0 && (!!m.parts.slide || d.id === 'ar15');
      const c = d.id === 'summit' ? Math.sin(clamp((0.72 - this.cycle) / 0.62, 0, 1) * Math.PI) * (this.cycle > 0 ? 1 : 0) : this.cycle;
      // The launcher's hammer stays drawn until it is fired.
      const open = h.action ?? (d.id === 'rpg' ? Math.min(1, this.slot.ammo) : Math.max(c, locked ? 1 : 0));
      moving.position.z = open * m.cycle;
      if (d.id === 'summit') moving.rotation.z = open > 0.02 ? 0.5 * Math.min(1, open * 3) : 0;
    }
    if (m.parts.trigger) m.parts.trigger.position.z = input.held('fire') && player.alive ? 0.003 : 0;

    if (this.melee > 0) {
      // Butt-strike: wind up right, drive across.
      const q = 1 - this.melee / 0.34;
      const s = Math.sin(q * Math.PI);
      p.x -= 0.16 * s;
      p.z -= 0.2 * s;
      p.y += 0.05 * s;
      ry += 1.15 * s;
      rz -= 0.5 * s;
    }
    if (this.flourish > 0) {
      const q = 1 - this.flourish;
      const s = Math.sin(q * Math.PI);
      p.y += 0.05 * s;
      p.z -= 0.05 * s;
      rx += d.id === 'kestrel' || d.id === 'volk' ? smoothstep(0.1, 0.85, q) * Math.PI * 2 : 0.55 * s;
      rz += 0.9 * s;
    }
    // One hand on the gun: it follows what the other hand is doing.
    const off = smoothstep(0, 1, this.offhandWeight);
    const hold = this.offhandHold;
    if (hold) {
      const [gx, gy, gz, grx, gry, grz] = hold.gun;
      p.x += off * gx;
      p.y += off * gy;
      p.z += off * gz;
      rx += off * grx;
      ry += off * gry;
      rz += off * grz;
    }
    m.root.position.copy(p);
    m.root.rotation.set(rx, ry, rz);
    if (this.offhand && hold && this.offhandWeight > 0.001) {
      const back = m.root.quaternion.clone().invert();
      h.overrideLeft(
        m, hold.grip, this.offhand.position.clone().sub(p).applyQuaternion(back), back.clone().multiply(this.offhand.quaternion), hold.elbow.clone().sub(p).applyQuaternion(back),
        hold.open, this.offhandWeight,
      );
    }
    this.holder.visible = player.alive;

    const flash = this.flash;
    flash.group.visible = this.flashLife > 0.02;
    (flash.material.uniforms.life as { value: number }).value = this.flashLife;
    this.viewFlash.intensity = this.flashLife * 1.6;
    this.viewFlash.position.copy(m.hip).setZ(-0.62);
    if (m.lens) {
      (m.lens.uniforms.engaged as { value: number }).value = smoothstep(0.55, 0.95, this.ads);
      (m.lens.uniforms.sway as { value: Vector2 }).value.set(this.sway.x * 0.35, -this.sway.y * 0.35 + this.kickRot * 0.25);
    }
    m.root.traverse((o) => {
      const mat = (o as Mesh).material as ShaderMaterial | undefined;
      if (mat?.uniforms?.intensity) (mat.uniforms.intensity as { value: number }).value = 1 + this.flashLife * 0.6;
    });
  }

  private resizeScope(): void {
    const r = this.settings.preset.scopeResolution;
    this.scopeTarget.setSize(r, r);
    this.scopeMarked.setSize(r, r);
  }

  /** Dual render: a true second camera feeds the scope glass. Shadow maps are reused, not redrawn. */
  private renderScope(renderer: WebGLRenderer): void {
    const lens = this.model.lens;
    if (!lens || this.ads < 0.5 || !this.engine.viewVisible) return;
    const cam = this.scopeCam;
    cam.position.copy(this.engine.camera.position);
    cam.quaternion.copy(this.engine.camera.quaternion);
    cam.updateMatrixWorld();
    const auto = renderer.shadowMap.autoUpdate;
    renderer.shadowMap.autoUpdate = false;
    renderer.setRenderTarget(this.scopeTarget);
    renderer.clear();
    renderer.render(this.engine.scene, cam);
    const marked = this.fx.marks.any;
    if (marked) this.fx.marks.over(renderer, cam, this.scopeTarget, this.scopeMarked);
    renderer.setRenderTarget(null);
    renderer.shadowMap.autoUpdate = auto;
    (lens.uniforms.tScope as { value: unknown }).value = (marked ? this.scopeMarked : this.scopeTarget).texture;
  }
}
