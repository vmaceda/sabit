import {
  DirectionalLight, Group, HalfFloatType, HemisphereLight, type Mesh, PerspectiveCamera, PointLight, type ShaderMaterial, Vector2, Vector3,
  WebGLRenderTarget, type WebGLRenderer,
} from 'three';
import type { Engine } from '../core/Engine';
import type { EventBus } from '../core/EventBus';
import type { SettingsManager } from '../core/SettingsManager';
import { clamp, damp, jitterDirection, lerp, rand, smoothstep } from '../core/math';
import type { Effects } from '../fx/Effects';
import type { InputManager } from '../input/InputManager';
import type { PlayerController } from '../player/PlayerController';
import type { Projectiles } from './Projectiles';
import { type FireMode, WEAPONS, WEAPON_ORDER, type WeaponDef, type WeaponId } from './WeaponDefs';
import { type WeaponModel, WeaponModelFactory } from './WeaponModelFactory';

interface Slot {
  def: WeaponDef;
  ammo: number;
  reserve: number;
  mode: number;
}

const SCOPE_FOV = 11;

export class WeaponSystem {
  readonly factory = new WeaponModelFactory();
  current: WeaponId = 'ar15';
  /** 0 = hip, 1 = sights. */
  ads = 0;
  onDryFire: (() => void) | null = null;
  onReload: ((stage: 'out' | 'in' | 'rack', id: WeaponId) => void) | null = null;
  onSwap: (() => void) | null = null;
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
  private reloading = 0;
  private reloadStage = 0;
  private swapTo: WeaponId | null = null;
  private swapT = 0;
  private kickZ = 0;
  private kickRot = 0;
  private cycle = 0;
  private readonly sway = new Vector2();
  private flourish = 0;
  private melee = 0;
  private meleeHit = false;
  private meleeCooldown = 0;
  private sprintPose = 0;
  private readonly scopeCam = new PerspectiveCamera(SCOPE_FOV, 1, 0.3, 620);
  private readonly scopeTarget = new WebGLRenderTarget(768, 768, { type: HalfFloatType });

  constructor(
    private readonly engine: Engine,
    private readonly settings: SettingsManager,
    private readonly events: EventBus,
    private readonly input: InputManager,
    private readonly player: PlayerController,
    private readonly projectiles: Projectiles,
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
    this.factory.onReplaced = (id) => { if (id === this.current) this.show(id); };
    engine.onPreRender = (r) => this.renderScope(r);
    this.resizeScope();
    settings.onChange((_, k) => { if (k === 'quality') this.resizeScope(); });
  }

  get slot(): Slot { return this.slots.get(this.current) as Slot; }
  get def(): WeaponDef { return this.slot.def; }
  get fireMode(): FireMode { return this.def.modes[this.slot.mode] as FireMode; }
  get isReloading(): boolean { return this.reloading > 0; }
  get reloadProgress(): number { return this.reloading > 0 ? 1 - this.reloading / this.def.reloadTime : 0; }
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
      this.slots.set(id, { def, ammo: def.magazine, reserve: def.reserve, mode: 0 });
    }
    this.reloading = 0;
    this.swapTo = null;
    this.cooldown = 0;
  }

  addAmmo(): void {
    for (const s of this.slots.values()) s.reserve = Math.min(s.def.reserve, s.reserve + s.def.magazine * 2);
  }

  /** Little spin-and-catch used by taunts. */
  playFlourish(): void {
    if (this.reloading <= 0 && this.melee <= 0) this.flourish = 1;
  }

  /** Per frame, real time: input edges and viewmodel animation. */
  update(dt: number, simDt: number): void {
    const { input, player } = this;
    if (player.alive) {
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
        this.reloading = 0;
      }
    }
    const wantAds = player.alive && input.held('ads') && !this.swapTo && this.reloading <= 0 && this.melee <= 0;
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
      if (this.swapT >= 1) this.swapTo = null;
      return;
    }
    if (this.reloading > 0) {
      const d = this.def;
      this.reloading -= dt;
      const p = 1 - this.reloading / d.reloadTime;
      if (this.reloadStage === 0 && p > 0.16) { this.reloadStage = 1; this.onReload?.('out', this.current); }
      if (this.reloadStage === 1 && p > 0.62) { this.reloadStage = 2; this.onReload?.('in', this.current); this.finishReload(); }
      if (this.reloadStage === 2 && p > 0.85) { this.reloadStage = 3; this.cycle = 1; this.onReload?.('rack', this.current); }
      return;
    }
    if (!this.player.alive || this.melee > 0.05) return;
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
    const k = Math.tan((this.engine.camera.fov * Math.PI) / 360) / Math.tan((this.engine.viewCamera.fov * Math.PI) / 360);
    return p.set(p.x * k, p.y * k, p.z).applyMatrix4(this.engine.camera.matrixWorld);
  }

  private shoot(): void {
    const d = this.def;
    const { player } = this;
    this.slot.ammo--;
    const dir = jitterDirection(player.forward(), this.spread);
    const muzzle = this.muzzleWorld();
    this.projectiles.fire({
      origin: player.eyePosition, direction: dir, speed: d.projectileSpeed, damage: d.damage, owner: -1, weapon: d.id, headMultiplier: d.headMultiplier,
      falloffStart: d.falloffStart, falloffPerMetre: d.falloffPerMetre, impulse: d.impulse, propDamage: d.propDamage, penetration: d.penetration,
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

  private startReload(): void {
    const s = this.slot;
    if (this.reloading > 0 || this.swapTo || s.ammo >= s.def.magazine || s.reserve <= 0) return;
    this.reloading = s.def.reloadTime;
    this.reloadStage = 0;
    this.burstLeft = 0;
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
    this.swapTo = id;
    this.reloading = 0;
    this.burstLeft = 0;
    this.onSwap?.();
  }

  private show(id: WeaponId): void {
    this.holder.clear();
    const m = this.factory.get(id);
    this.holder.add(m.root);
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

    if (this.swapTo) {
      const k = 1 - Math.abs(this.swapT * 2 - 1);
      p.y -= k * 0.26;
      rx -= k * 0.9;
    }

    const mag = m.parts.mag;
    const left = m.parts.leftHand;
    let magDrop = 0;
    let tilt = 0;
    let rack = 0;
    if (this.reloading > 0) {
      const q = 1 - this.reloading / d.reloadTime;
      tilt = smoothstep(0, 0.14, q) * (1 - smoothstep(0.84, 1, q));
      magDrop = smoothstep(0.16, 0.34, q) * (1 - smoothstep(0.42, 0.62, q));
      rack = smoothstep(0.7, 0.8, q) * (1 - smoothstep(0.86, 0.95, q));
      p.x -= 0.022 * tilt;
      p.y += 0.018 * tilt;
      rx += 0.2 * tilt;
      rz += 0.42 * tilt - 0.1 * rack;
      ry += 0.14 * tilt;
      p.y += smoothstep(0.59, 0.63, q) * (1 - smoothstep(0.63, 0.72, q)) * 0.016;
    }
    if (mag) {
      mag.position.set(0, -magDrop * 0.3, magDrop * 0.05);
      mag.rotation.x = magDrop * 0.35;
      mag.visible = magDrop < 0.97;
    }
    if (left) {
      const reach = Math.max(magDrop, tilt * 0.35);
      left.position.set(-0.012 * reach, -reach * 0.16 - 0.02 * rack, reach * 0.1 + rack * 0.05);
      left.rotation.x = reach * 0.3;
    }
    const moving = m.parts.slide ?? m.parts.bolt;
    if (moving) {
      const locked = this.slot.ammo === 0 && this.reloading <= 0 && !!m.parts.slide;
      const c = d.id === 'summit' ? Math.sin(clamp((0.72 - this.cycle) / 0.62, 0, 1) * Math.PI) * (this.cycle > 0 ? 1 : 0) : this.cycle;
      moving.position.z = Math.max(c, locked ? 0.9 : 0, rack) * m.cycle;
      if (d.id === 'summit') moving.rotation.z = c > 0.02 ? 0.5 * Math.min(1, c * 3) : 0;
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
    m.root.position.copy(p);
    m.root.rotation.set(rx, ry, rz);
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
    renderer.setRenderTarget(null);
    renderer.shadowMap.autoUpdate = auto;
    (lens.uniforms.tScope as { value: unknown }).value = this.scopeTarget.texture;
  }
}
