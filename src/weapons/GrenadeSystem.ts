import RAPIER from '@dimforge/rapier3d-compat';
import { AdditiveBlending, Color, DoubleSide, Group, InstancedMesh, type Material, Matrix4, Mesh, MeshBasicMaterial, type Object3D, Quaternion, RingGeometry, SphereGeometry, Vector3 } from 'three';
import type { Engine } from '../core/Engine';
import { Layer, type Physics, SOLID, groups } from '../core/Physics';
import { clamp, damp, rand, smoothstep } from '../core/math';
import { GRENADE_KINDS, type GrenadeKind, type GrenadeModel, buildGrenade } from '../fx/BlastAssets';
import type { Effects } from '../fx/Effects';
import type { InputManager } from '../input/InputManager';
import type { PlayerController } from '../player/PlayerController';
import { GRENADE_GRIPS } from './HandGrips';
import { PIN_AT, READY_AT, RELEASE_AT, THROW_END, ThrowMotion } from './ThrowMotion';
import type { WeaponSystem } from './WeaponSystem';

export interface GrenadeDef { name: string; what: string; start: number; max: number; fuse: number; radius: number; damage: number }

export const GRENADES: Record<GrenadeKind, GrenadeDef> = {
  sabog: { name: 'Frag', what: 'blast', start: 3, max: 4, fuse: 2.2, radius: 8.5, damage: 170 },
  usok: { name: 'Smoke', what: 'smoke', start: 2, max: 3, fuse: 1.3, radius: 5.2, damage: 0 },
  kidlat: { name: 'Flash', what: 'flash', start: 2, max: 3, fuse: 1.5, radius: 16, damage: 0 },
};

const THROW_SPEED = 21;
const THROW_LIFT = 3.4;
const GRAVITY = 18;
/** Middle of each pull ring, relative to the grenade's middle. */
const RING: Record<GrenadeKind, Vector3> = { sabog: new Vector3(0.011, 0.03, 0.006), usok: new Vector3(0.011, 0.048, 0.006), kidlat: new Vector3(0.011, 0.046, 0.006) };
/** Where the gun hand's thumb takes the pin, in first-person space. */
const PIN_TO = new Vector3(0.075, -0.15, -0.3);
const SMOKE_SECONDS = 13;
const DOTS = 26;

interface Live {
  kind: GrenadeKind;
  model: Object3D;
  body: RAPIER.RigidBody;
  fuse: number;
  age: number;
  fall: number;
  /** Seconds of smoke already poured out, or -1 before the fuse ends. */
  smoke: number;
  emit: number;
}

/** Throwables: the left hand leaves the gun, pulls the pin, and throws when the button is let go. */
export class GrenadeSystem {
  readonly group = new Group();
  selected: GrenadeKind = 'sabog';
  readonly count: Record<GrenadeKind, number> = { sabog: 0, usok: 0, kidlat: 0 };
  /** Rises to 1 when an empty pouch is tried, for the HUD. */
  denied = 0;
  onCue: ((cue: 'draw' | 'pin' | 'throw' | 'cycle' | 'empty') => void) | null = null;
  onBounce: ((kind: GrenadeKind, at: Vector3, speed: number) => void) | null = null;
  onLand: ((at: Vector3) => void) | null = null;
  /** The fuse ran out. */
  onBurst: ((kind: GrenadeKind, at: Vector3) => void) | null = null;
  private readonly live: Live[] = [];
  private readonly view: Record<GrenadeKind, GrenadeModel>;
  private readonly world: Record<GrenadeKind, Object3D>;
  private state: 'idle' | 'ready' | 'throw' = 'idle';
  private t = 0;
  private weight = 0;
  private holding = false;
  private pinned = true;
  private released = false;
  private readonly motion = new ThrowMotion();
  private readonly pinFrom = new Vector3();
  private readonly dots: InstancedMesh;
  private readonly mark: Mesh;

  constructor(
    private readonly physics: Physics, private readonly engine: Engine, private readonly input: InputManager,
    private readonly player: PlayerController, private readonly weapons: WeaponSystem, private readonly fx: Effects,
  ) {
    const each = <T>(f: (k: GrenadeKind) => T): Record<GrenadeKind, T> => ({ sabog: f('sabog'), usok: f('usok'), kidlat: f('kidlat') });
    this.view = each((k) => buildGrenade(k, 'view'));
    this.world = each((k) => {
      const m = buildGrenade(k, 'world');
      m.pin.visible = m.lever.visible = false;
      return m.root;
    });
    const glow = new MeshBasicMaterial({ color: new Color(2.2, 1.5, 0.5), transparent: true, opacity: 0.8, blending: AdditiveBlending, depthWrite: false });
    this.dots = new InstancedMesh(new SphereGeometry(1, 6, 5), glow, DOTS);
    this.dots.frustumCulled = false;
    this.mark = new Mesh(new RingGeometry(0.82, 1, 40), new MeshBasicMaterial({ color: new Color(2.2, 1.5, 0.5), transparent: true, opacity: 0.55, blending: AdditiveBlending, depthWrite: false, side: DoubleSide }));
    this.dots.visible = this.mark.visible = false;
    this.group.add(this.dots, this.mark);
  }

  /** World materials, to be registered with the shadow cascades. */
  materials(): Material[] {
    const out = new Set<Material>();
    for (const o of Object.values(this.world)) o.traverse((m) => { if (m instanceof Mesh) out.add(m.material as Material); });
    return [...out];
  }

  get busy(): boolean { return this.state !== 'idle'; }

  reset(): void {
    for (const k of GRENADE_KINDS) this.count[k] = GRENADES[k].start;
    this.selected = 'sabog';
    this.cancel();
  }

  clear(): void {
    while (this.live.length) this.remove(0);
    this.cancel();
  }

  /** Puts a grenade that has not been thrown back in the pouch. */
  stow(): void {
    if (this.state === 'ready') this.cancel();
  }

  refill(): void {
    for (const k of GRENADE_KINDS) this.count[k] = Math.min(GRENADES[k].max, this.count[k] + 1);
  }

  room(kind: GrenadeKind): number { return GRENADES[kind].max - this.count[kind]; }

  /** One more of a kind, from the ground. False when the pouch is full. */
  add(kind: GrenadeKind): boolean {
    if (this.room(kind) <= 0) return false;
    this.count[kind]++;
    // With nothing else to throw, the new one becomes the one in reach.
    if (this.state === 'idle' && this.count[this.selected] <= 0) this.selected = kind;
    return true;
  }

  /** Gives the hand back, unless something else has it. */
  private free(): void {
    if (this.holding) this.weapons.setOffhand(null, 0);
    this.holding = false;
  }

  private cancel(): void {
    this.state = 'idle';
    this.weight = 0;
    this.free();
    this.dots.visible = this.mark.visible = false;
  }

  private cycle(dir: number): void {
    const i = GRENADE_KINDS.indexOf(this.selected);
    this.selected = GRENADE_KINDS[(i + dir + GRENADE_KINDS.length) % GRENADE_KINDS.length] as GrenadeKind;
    this.onCue?.('cycle');
  }

  /** Per frame: buttons, the hand and the aiming arc. `dt` runs on the player's own clock. */
  update(dt: number): void {
    const { input, player } = this;
    this.denied = Math.max(0, this.denied - dt * 2.5);
    if (!player.alive) {
      if (this.busy) this.cancel();
      return;
    }
    if (input.pressed('grenadeType') && this.state !== 'throw') this.change(1);
    if (this.state === 'ready') {
      // With a grenade in hand, the weapon swap buttons pick the grenade instead.
      if (input.pressed('swap')) this.change(1);
      if (input.pressed('prevWeapon')) this.change(-1);
    }
    if (this.state === 'idle' && input.pressed('grenade')) this.draw();
    this.t += dt;
    if (this.state === 'ready') {
      if (this.pinned && this.t >= PIN_AT) { this.pinned = false; this.onCue?.('pin'); }
      if (this.t >= READY_AT && !input.held('grenade')) {
        this.state = 'throw';
        this.t = 0;
        this.motion.start(false);
        this.released = false;
        this.onCue?.('throw');
      }
    } else if (this.state === 'throw') {
      if (!this.released && this.t >= RELEASE_AT) { this.released = true; this.launch(); }
      if (this.t >= THROW_END) this.state = 'idle';
    }
    const up = this.state === 'ready' || (this.state === 'throw' && this.t < 0.33);
    this.weight = damp(this.weight, up ? 1 : 0, up ? 24 : 13, dt);
    if (this.state === 'idle' && this.weight < 0.01) this.free();
    else this.pose();
    this.arc();
  }

  private change(dir: number): void {
    if (this.state !== 'ready') { this.cycle(dir); return; }
    for (let i = 0; i < GRENADE_KINDS.length; i++) {
      this.cycle(dir);
      if (this.count[this.selected] > 0) break;
    }
    this.t = 0;
    this.pinned = true;
    this.motion.start(false);
  }

  private draw(): void {
    if (this.count[this.selected] <= 0) {
      const other = GRENADE_KINDS.find((k) => this.count[k] > 0);
      this.denied = 1;
      if (!other) { this.onCue?.('empty'); return; }
      this.selected = other;
    }
    if (!this.weapons.freeLeftHand()) return;
    this.state = 'ready';
    this.t = 0;
    this.pinned = true;
    this.released = false;
    this.motion.start(true);
    this.onCue?.('draw');
  }

  /** Moves the hand and the grenade in it, and the pin that stays behind with the gun hand. */
  private pose(): void {
    const kind = this.selected;
    const m = this.view[kind];
    const grip = GRENADE_GRIPS[kind];
    const drawn = this.state === 'ready';
    const p = this.motion.at(drawn ? 'ready' : 'throw', drawn ? this.t : this.state === 'throw' ? this.t : THROW_END);
    const time = performance.now() / 1000;
    m.root.position.copy(p.position);
    if (drawn) {
      m.root.position.y += Math.sin(time * 1.9) * 0.002;
      m.root.position.x += Math.sin(time * 1.1) * 0.0015;
    }
    // The grip says how the hand sits on the grenade; here the hand leads and the grenade follows.
    m.root.quaternion.copy(p.hand).multiply(new Quaternion().fromArray(grip.q).invert());
    // Out of the pouch at the bottom of the reach.
    m.root.visible = drawn ? this.t > 0.08 : this.state === 'throw' && !this.released;
    const since = drawn ? this.t - PIN_AT : 1;
    if (drawn && since < 0) this.pinFrom.copy(RING[kind]).applyQuaternion(m.root.quaternion).add(m.root.position);
    m.pin.visible = since < 0.42;
    m.pin.position.set(0, 0, 0);
    m.pin.rotation.set(0, 0, 0);
    if (since > 0 && m.pin.visible) {
      // Hooked on the thumb of the gun hand, pulled clear, then dropped.
      const pull = smoothstep(0, 0.11, since);
      const drop = Math.max(0, since - 0.12);
      const at = this.pinFrom.clone().lerp(PIN_TO, pull);
      at.y -= 5 * drop * drop;
      at.sub(m.root.position).applyQuaternion(m.root.quaternion.clone().invert());
      m.pin.rotation.set(drop * 9, pull * 0.6, drop * 6);
      m.pin.position.copy(at).sub(RING[kind].clone().applyEuler(m.pin.rotation));
    }
    this.holding = true;
    this.weapons.setOffhand(m.root, this.weight, { grip, elbow: p.elbow, open: this.released ? smoothstep(0, 0.05, this.t - RELEASE_AT) * 0.75 : 0, gun: p.gun });
  }

  private aim(): { from: Vector3; velocity: Vector3 } {
    const { player } = this;
    const eye = player.eyePosition;
    const dir = player.forward();
    const right = new Vector3(1, 0, 0).applyQuaternion(this.engine.camera.quaternion);
    const from = eye.clone().addScaledVector(dir, 0.6).addScaledVector(right, -0.1);
    from.y += 0.1;
    // Never start on the far side of a wall.
    if (!this.physics.lineOfSight(eye, from)) from.copy(eye).addScaledVector(dir, 0.05);
    const velocity = dir.multiplyScalar(THROW_SPEED).addScaledVector(player.velocity, 0.8);
    velocity.y += THROW_LIFT;
    return { from, velocity };
  }

  private launch(): void {
    const kind = this.selected;
    this.count[kind]--;
    const { from, velocity } = this.aim();
    if (this.live.length >= 10) this.remove(0);
    const body = this.physics.world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic().setTranslation(from.x, from.y, from.z).setLinvel(velocity.x, velocity.y, velocity.z)
        .setAngvel({ x: rand(-12, -6), y: rand(-4, 4), z: rand(-6, 6) }).setAngularDamping(1.6).setLinearDamping(0.08).setCcdEnabled(true),
    );
    this.physics.world.createCollider(
      RAPIER.ColliderDesc.capsule(0.022, 0.042).setRestitution(0.36).setFriction(0.9).setMass(0.45).setCollisionGroups(groups(Layer.DEBRIS, Layer.STATIC | Layer.PROP)), body,
    );
    const model = this.world[kind].clone();
    model.position.copy(from);
    // A touch larger than life, so it can be followed in flight.
    model.scale.setScalar(1.5);
    this.group.add(model);
    this.live.push({ kind, model, body, fuse: GRENADES[kind].fuse, age: 0, fall: velocity.y, smoke: -1, emit: 0 });
    if (this.count[kind] <= 0) this.selected = GRENADE_KINDS.find((k) => this.count[k] > 0) ?? kind;
  }

  private arc(): void {
    const show = this.state === 'ready' && this.t > READY_AT * 0.7;
    this.dots.visible = show;
    this.mark.visible = false;
    if (!show) return;
    const { from, velocity } = this.aim();
    const step = 0.055;
    const at = from.clone();
    const v = velocity.clone();
    const dir = new Vector3();
    const m = new Matrix4();
    let n = 0;
    const eye = this.engine.camera.position;
    for (; n < DOTS; n++) {
      const len = v.length() * step;
      dir.copy(v).normalize();
      const hit = this.physics.raycast(at, dir, len, SOLID);
      if (hit) {
        this.mark.visible = true;
        this.mark.position.copy(hit.point).addScaledVector(hit.normal, 0.03);
        this.mark.quaternion.setFromUnitVectors(new Vector3(0, 0, 1), hit.normal);
        this.mark.scale.setScalar(clamp(hit.point.distanceTo(eye) * 0.022, 0.16, 0.7));
        break;
      }
      at.addScaledVector(dir, len);
      v.y -= GRAVITY * step;
      const s = n < 2 ? 0 : clamp(at.distanceTo(eye) * 0.0042, 0.012, 0.13);
      this.dots.setMatrixAt(n, m.makeScale(s, s, s).setPosition(at));
    }
    this.dots.count = n;
    this.dots.instanceMatrix.needsUpdate = true;
  }

  fixedUpdate(dt: number): void {
    if (dt <= 0) return;
    for (let i = this.live.length - 1; i >= 0; i--) {
      const g = this.live[i] as Live;
      const t = g.body.translation();
      const at = new Vector3(t.x, t.y, t.z);
      const v = g.body.linvel();
      if (g.age > 0.05 && g.fall < -1.5 && v.y > g.fall * 0.5) this.onBounce?.(g.kind, at, -g.fall);
      g.fall = v.y;
      g.age += dt;
      g.fuse -= dt;
      if (at.y < -6) { this.remove(i); continue; }
      if (g.fuse > 0) {
        g.emit -= dt;
        if (g.emit <= 0 && Math.hypot(v.x, v.y, v.z) > 3) { g.emit = 0.025; this.fx.trail(at, g.kind); }
        continue;
      }
      if (g.smoke < 0) {
        this.onBurst?.(g.kind, at);
        if (g.kind !== 'usok') { this.remove(i); continue; }
        g.smoke = 0;
        // It digs in where it lies, or the cloud would wander off with it.
        g.body.setLinearDamping(3);
        g.body.setAngularDamping(8);
      }
      g.smoke += dt;
      if (g.smoke > SMOKE_SECONDS) { this.remove(i); continue; }
      g.emit -= dt;
      if (g.emit <= 0 && g.smoke < SMOKE_SECONDS - 3) {
        g.emit = 0.06;
        this.fx.smokeScreen(at, GRENADES.usok.radius * smoothstep(-0.5, 1.6, g.smoke), g.smoke);
      }
    }
  }

  render(): void {
    for (const g of this.live) {
      const t = g.body.translation();
      g.model.position.set(t.x, t.y, t.z);
      g.model.quaternion.copy(g.body.rotation() as Quaternion);
    }
  }

  /** True when a smoke cloud hides one point from the other. */
  blocks(a: Vector3, b: Vector3): boolean {
    const ab = new Vector3().subVectors(b, a);
    const len2 = Math.max(ab.lengthSq(), 1e-4);
    const c = new Vector3();
    for (const g of this.live) {
      if (g.smoke < 0) continue;
      const r = GRENADES.usok.radius * smoothstep(0.1, 1.9, g.smoke) * (1 - smoothstep(SMOKE_SECONDS - 2.5, SMOKE_SECONDS, g.smoke)) * 0.85;
      const t = g.body.translation();
      c.set(t.x, t.y + 1.4, t.z);
      const k = clamp(c.clone().sub(a).dot(ab) / len2, 0, 1);
      if (c.sub(a).addScaledVector(ab, -k).lengthSq() < r * r) return true;
    }
    return false;
  }

  private remove(i: number): void {
    const [g] = this.live.splice(i, 1);
    if (!g) return;
    this.physics.world.removeRigidBody(g.body);
    this.group.remove(g.model);
  }
}
