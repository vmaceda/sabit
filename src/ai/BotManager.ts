import RAPIER from '@dimforge/rapier3d-compat';
import { AdditiveBlending, Color, CylinderGeometry, Group, Mesh, MeshBasicMaterial, Quaternion, Sprite, Vector3 } from 'three';
import type { EventBus, KillInfo } from '../core/EventBus';
import { CharacterBody, Layer, type Physics, SOLID, groups } from '../core/Physics';
import { angleDelta, clamp, damp, jitterDirection, lerp, pick, rand, smoothstep } from '../core/math';
import type { Effects } from '../fx/Effects';
import type { Death } from '../fx/Gore';
import type { PlayerController } from '../player/PlayerController';
import { PLAYER } from '../game/Match';
import type { Projectiles } from '../weapons/Projectiles';
import { WEAPONS, type WeaponId } from '../weapons/WeaponDefs';
import type { CoverSpot, District } from '../world/ManilaDistrictBuilder';
import { TUMBLE_TIME, type Tumble } from './BotGait';
import { BotModel, RagdollPool, type TeamLook, badgeMaterial } from './BotModel';
import { SwingLines } from './SwingLines';

export type BotKind = 'enforcer' | 'marksman' | 'raider';

export const BOT_NAMES: Record<BotKind, string> = { enforcer: 'Street Enforcer', marksman: 'Rooftop Marksman', raider: 'Sky-Raider' };

const HEALTH: Record<BotKind, number> = { enforcer: 100, marksman: 75, raider: 85 };
const HEIGHT = 1.8;
const RADIUS = 0.36;
const CROUCH_HALF = 0.2;
const STAND_HALF = HEIGHT / 2 - RADIUS;
const UP = new Vector3(0, 1, 0);
/** Where the two harness lines look for a hold: sideways from the way to go, and upwards. */
const HOLDS: [number, number][] = [[0.35, 0.3], [0.6, 0.5], [0.2, 0.65], [0.9, 0.35], [0.5, 0.08], [1.25, 0.6], [0.4, -0.16], [0.75, -0.3], [1.3, -0.12]];
const LINE_RANGE = 48;

/** Anybody a bot can shoot at. */
interface Mark {
  /** Fighter number, -1 for the player. */
  readonly id: number;
  readonly side: number;
  readonly position: Vector3;
  readonly velocity: Vector3;
  readonly chest: Vector3;
  readonly speed: number;
  readonly alive: boolean;
  /** Just respawned and cannot be hurt. */
  readonly safe: boolean;
}

/** Where a bot belongs in a deathmatch. */
export interface Entry {
  seat: number;
  side: number;
  at: Vector3;
  look?: TeamLook;
}

export interface Down {
  victim: number;
  by: number;
  kind: BotKind;
  position: Vector3;
  weapon: KillInfo['weapon'];
  headshot: boolean;
  /** Who the victim was shooting at. */
  target: number;
  model: BotModel;
}

/** Seconds from the shout to the rocket, the last of them without following the target. */
const TUBE_AIM = 1.7;
const TUBE_HOLD = 0.3;
/** Nobody fires one nearer than this: it would take them along. */
const TUBE_NEAR = 15;
const TUBE_FAR = 95;
/** Their rockets fly slower than the player's, so there is time to swing away. */
const TUBE_PACE = 0.52;

export const PROTECTION = 2;
/** Fighters on the player's side stay this far off the line of fire. */
const FIRE_LANE = 0.95;
/** Chance that a teammate's next move is with the player. Those moves are short, so this comes to about a third of the time. */
const ESCORT = 0.3;
/** Raiders hover in the open and rarely miss; this keeps them from winning every match between bots. */
const RAIDER_ON_BOT = 0.62;

interface Bot {
  id: number;
  /** Fighter number in a deathmatch, otherwise the same as `id`. */
  seat: number;
  side: number;
  mark: Mark;
  target: Mark;
  /** Seconds until it reconsiders whom to fight. */
  choose: number;
  /** Who shot it last, and how long it holds that against them. */
  grudge: number;
  grudgeFor: number;
  protect: number;
  badge: Sprite | null;
  /** Seconds spent in the player's line of fire, and the side step out of it. */
  inLine: number;
  dodge: number;
  /** Moving with the player rather than on its own. */
  escort: boolean;
  dodgeX: number;
  dodgeZ: number;
  kind: BotKind;
  hp: number;
  maxHp: number;
  pos: Vector3;
  prev: Vector3;
  vel: Vector3;
  yaw: number;
  body: CharacterBody;
  head: RAPIER.Collider;
  /** Trunk and legs of a body lying in the air; off while it is upright. */
  trunk: RAPIER.Collider | null;
  model: BotModel;
  crouched: boolean;
  /** Line of sight to the target, refreshed on `think`. */
  sees: boolean;
  seenFor: number;
  unseenFor: number;
  lastSeen: Vector3;
  think: number;
  spotted: boolean;
  weapon: WeaponId;
  burst: number;
  burstGap: number;
  shotTimer: number;
  firing: number;
  // Enforcer
  state: 'move' | 'cover' | 'peek' | 'engage';
  timer: number;
  path: Vector3[];
  repath: number;
  coverProp: CoverSpot | null;
  stuck: number;
  // Marksman
  charge: number;
  aim: Vector3;
  locked: boolean;
  shots: number;
  perch: number;
  hop: { from: Vector3; to: Vector3; t: number; time: number; tumble: Tumble | null; held: boolean } | null;
  laser: Mesh | null;
  // Raider
  orbit: number;
  orbitDir: number;
  dash: number;
  dashAt: number;
  /** Seconds a raider has been pushing without getting anywhere. */
  jam: number;
  anchor: Vector3 | null;
  lines: SwingLines | null;
  /** Length of the present pull, seconds since the last one, and what is left of a turn in the air. */
  pull: number;
  coast: number;
  tumble: number;
  brake: number;
  /** Seconds left blinded by a flash. */
  stun: number;
  /** Seconds left running from a building that is about to fall. */
  flee: number;
  /** Stays to fight under one that merely cracks. */
  bold: boolean;
  tube: Tube | null;
}

/** The launcher some enforcers carry, and what they are doing with it. */
interface Tube {
  /** On the back, being taken to the shoulder and aimed, or smoking after the shot. */
  phase: 'back' | 'aim' | 'smoke';
  t: number;
  /** Seconds until they may use it again. */
  gap: number;
  rounds: number;
  /** Where on the building he is aiming, when it is the building he is after. */
  wall: Vector3 | null;
}

/** A building to tear down or to keep. */
export interface Mission { side: number; building: number; min: readonly number[]; max: readonly number[]; at: (handle: number) => number | undefined }

/** A building that is coming down, or close to it. */
export interface Danger { min: readonly number[]; max: readonly number[]; falling: boolean }

/** A hole in a wall to shoot through. */
export interface Peephole { at: Vector3; normal: Vector3 }

export interface Threat {
  position: Vector3;
  /** 0..1, how urgent the marker should look. */
  level: number;
  sniper: boolean;
  rocket: boolean;
}

/** Height of a perch whose building is gone. */
export const LOST = -999;

export class BotManager {
  readonly group = new Group();
  readonly ragdolls: RagdollPool;
  /** 0 = first wave, grows with progression. */
  difficulty = 0;
  /** Height of a flood. Nobody runs in it. */
  water = -99;
  onShot: ((weapon: WeaponId, at: Vector3) => void) | null = null;
  onLock: ((at: Vector3) => void) | null = null;
  onJet: ((at: Vector3) => void) | null = null;
  /** Any bot went down, whoever did it. */
  onDown: ((d: Down) => void) | null = null;
  onHurt: ((by: number, victim: number, amount: number) => void) | null = null;
  /** Takes the launcher to the shoulder: `at` the player, or at somebody else. */
  onRocketAim: ((at: Vector3, player: boolean) => void) | null = null;
  onRocket: ((from: Vector3, muzzle: Vector3, rear: Vector3, dir: Vector3, seat: number, side: number, pace: number) => void) | null = null;
  /** How many of a side may carry a launcher at a time. */
  rocketeers: (side: number) => number = () => 0;
  mission: Mission | null = null;
  /** Buildings to get away from. */
  dangers: () => Danger[] = () => [];
  /** Holes near a point. */
  peepholes: (near: Vector3, reach: number) => Peephole[] = () => [];
  /** Smoke between two points. */
  hidden: ((a: Vector3, b: Vector3) => boolean) | null = null;
  private bots: Bot[] = [];
  private nextId = 1;
  private tauntTimer = rand(3.5, 6);
  private readonly you: Mark;
  private readonly claimed = new Set<number>();
  private readonly laserMat = new MeshBasicMaterial({ color: new Color(5, 0.25, 0.15), transparent: true, opacity: 0.5, blending: AdditiveBlending, depthWrite: false });
  private readonly laserGeo: CylinderGeometry;

  /** How many times smaller than life things look to the player. 1 is the bare eye; Infinity asks for no close views at all. */
  shrink: () => number = () => 1;

  constructor(
    private readonly physics: Physics,
    private readonly events: EventBus,
    private district: District,
    private readonly player: PlayerController,
    private readonly projectiles: Projectiles,
    private readonly fx: Effects,
  ) {
    this.you = {
      id: PLAYER, side: 0, position: player.position, velocity: player.velocity,
      get chest() { return player.chest; }, get speed() { return player.speed; }, get alive() { return player.alive; }, get safe() { return player.protect > 0; },
    };
    projectiles.sideOf = (id) => this.bots.find((b) => b.id === id)?.side ?? 1;
    this.ragdolls = new RagdollPool(physics);
    this.group.add(this.ragdolls.group);
    this.laserGeo = new CylinderGeometry(1, 1, 1, 6, 1, true);
    this.laserGeo.translate(0, 0.5, 0);
    this.laserGeo.rotateX(Math.PI / 2);
  }

  get count(): number { return this.bots.length; }

  countOf(kind: BotKind): number {
    return this.bots.reduce((n, b) => n + (b.kind === kind ? 1 : 0), 0);
  }

  /** 0..1, or 1 for somebody who is not here. */
  healthOf(seat: number): number {
    const b = this.bots.find((x) => x.seat === seat);
    return b ? b.hp / b.maxHp : 1;
  }

  /** Another map. Call with no bots about. */
  enterDistrict(d: District): void {
    this.district = d;
    this.claimed.clear();
  }

  /** Eye level of everybody fighting `side`. */
  rivalEyes(side: number): Vector3[] {
    const eyes = this.bots.filter((b) => b.side !== side).map((b) => this.eye(b));
    if (side !== 0 && this.player.alive) eyes.push(this.player.eyePosition);
    return eyes;
  }

  /** In a deathmatch `entry` says where; in the solo modes everybody is on side 1 and picks a spot away from the player. */
  spawn(kind: BotKind, entry?: Entry): void {
    let at: Vector3 | null = null;
    let perch = -1;
    if (entry) at = entry.at.clone();
    else if (kind === 'marksman') {
      perch = this.choosePerch(this.player.position, null);
      if (perch < 0) return;
      at = (this.district.perches[perch] as Vector3).clone();
    } else if (kind === 'enforcer') {
      at = this.chooseSpawn(this.district.streetSpawns, 24);
      const open = this.district.nav.nearest(at.x, at.z);
      if (open) at.set(open.x, 0.3, open.z);
    } else {
      at = this.chooseSpawn(this.district.skySpawns, 30);
    }
    const id = this.nextId++;
    const body = new CharacterBody(this.physics, RADIUS, HEIGHT, Layer.BOT, SOLID | Layer.BOUNDS);
    body.teleport(at);
    this.physics.tags.set(body.collider.handle, { type: 'bot', botId: id, head: false });
    const head = this.physics.world.createCollider(
      RAPIER.ColliderDesc.ball(0.17).setTranslation(0, 1.66 - HEIGHT / 2, 0).setCollisionGroups(groups(Layer.BOT, 0xffff)),
      body.body,
    );
    this.physics.tags.set(head.handle, { type: 'bot', botId: id, head: true });
    const model = new BotModel(kind, entry?.look);
    model.root.position.copy(at);
    this.group.add(model.root);
    let laser: Mesh | null = null;
    if (kind === 'marksman') {
      laser = new Mesh(this.laserGeo, this.laserMat.clone());
      laser.visible = false;
      laser.frustumCulled = false;
      this.group.add(laser);
      if (perch >= 0) this.claimed.add(perch);
    }
    const lines = kind === 'enforcer' ? null : new SwingLines(this.group);
    let trunk: RAPIER.Collider | null = null;
    if (lines) {
      trunk = this.physics.world.createCollider(RAPIER.ColliderDesc.capsule(0.5, 0.2).setCollisionGroups(groups(Layer.BOT, 0xffff)), body.body);
      trunk.setEnabled(false);
      this.physics.tags.set(trunk.handle, { type: 'bot', botId: id, head: false });
    }
    const hp = HEALTH[kind] * (1 + this.difficulty * 0.05);
    let badge: Sprite | null = null;
    if (entry?.look) {
      badge = new Sprite(badgeMaterial(entry.look, entry.side === 0));
      badge.renderOrder = 30;
      this.group.add(badge);
    }
    const pos = at.clone();
    const vel = new Vector3();
    const seat = entry?.seat ?? id;
    const side = entry?.side ?? 1;
    const bot: Bot = {
      id, seat, side, target: this.you, choose: 0, grudge: seat, grudgeFor: 0, protect: entry ? PROTECTION : 0, badge, inLine: 0, dodge: 0, escort: false, dodgeX: 0, dodgeZ: 0,
      mark: {
        id: seat, side, position: pos, velocity: vel, get chest() { return new Vector3(pos.x, pos.y + (bot.crouched ? 0.75 : 1.1), pos.z); }, get speed() { return vel.length(); },
        get alive() { return bot.hp > 0; }, get safe() { return bot.protect > 0; },
      },
      kind, hp, maxHp: hp, pos, prev: at.clone(), vel, yaw: rand(-3, 3), body, head, trunk, model, crouched: false, sees: false,
      // A marksman who starts on the street takes a line to a roof at once.
      seenFor: 0, unseenFor: entry ? 10 : 0, lastSeen: this.player.position.clone(), think: rand(0, 0.2), spotted: false,
      weapon: kind === 'marksman' ? 'summit' : kind === 'raider' ? 'volk' : Math.random() < 0.5 ? 'ar15' : 'volk',
      burst: 0, burstGap: rand(0.6, 1.4), shotTimer: 0, firing: 0, state: 'move', timer: 0, path: [], repath: 0, coverProp: null, stuck: 0, charge: -rand(0.4, 1.4), aim: at.clone(),
      locked: false, shots: 0, perch, hop: null, laser, orbit: rand(0, 6.28), orbitDir: Math.random() < 0.5 ? 1 : -1, dash: 0, dashAt: rand(0.5, 1.5), jam: 0, anchor: null, lines, pull: 0, coast: 9, tumble: 0, brake: 0, stun: 0, flee: 0, bold: Math.random() < 0.35, tube: null,
    };
    if (kind === 'enforcer' && this.bots.reduce((n, b) => n + +(b.side === side && b.tube !== null), 0) < this.rocketeers(side) && Math.random() < (this.mission?.side === side ? 1 : 0.4)) {
      bot.tube = { phase: 'back', t: 0, gap: rand(3, 7), rounds: this.mission?.side === side ? 99 : 3, wall: null };
      model.giveLauncher();
    }
    this.bots.push(bot);
    if (entry) this.retarget(bot);
  }

  clear(): void {
    for (const b of [...this.bots]) this.dispose(b);
    this.bots = [];
    this.claimed.clear();
    this.ragdolls.clear();
  }

  // ------------------------------------------------------------------ simulation

  fixedUpdate(dt: number): void {
    if (dt <= 0) return;
    this.tauntTimer -= dt;
    if (this.tauntTimer <= 0) {
      this.tauntTimer = rand(6, 10);
      const speakers = this.bots.filter((b) => b.side !== 0 && b.target === this.you && this.you.alive && b.stun <= 0 && (b.sees || b.unseenFor < 5));
      if (speakers.length > 0) {
        const speaker = pick(speakers);
        this.events.emit('botAlert', { reason: 'taunt', kind: speaker.kind, position: speaker.pos.clone() });
      }
    }
    for (const b of this.bots) {
      b.prev.copy(b.pos);
      b.think -= dt;
      b.choose -= dt;
      b.grudgeFor -= dt;
      b.protect -= dt;
      b.flee -= dt;
      if (b.side === 0) this.clearLane(b, dt);
      if (b.think <= 0) {
        b.think = rand(0.12, 0.2);
        this.look(b);
        this.shy(b);
      }
      if (b.stun > 0) {
        b.stun -= dt;
        b.sees = false;
        b.burst = 0;
        b.burstGap = Math.max(b.burstGap, 0.5);
        b.charge = Math.min(b.charge, -0.4);
        b.locked = false;
        if (b.tube?.phase === 'aim') this.lower(b, rand(2, 4));
      }
      if (b.sees) { b.seenFor += dt; b.unseenFor = 0; } else { b.unseenFor += dt; b.seenFor = 0; }
      b.firing = Math.max(0, b.firing - dt * 9);
      if (b.kind === 'enforcer') this.enforcer(b, dt);
      else if (b.kind === 'marksman') this.marksman(b, dt);
      else this.raider(b, dt);
    }
  }

  render(dt: number, alpha: number): void {
    const p = new Vector3();
    const [eye, shrink] = [this.player.eyePosition, this.shrink()];
    for (const b of this.bots) {
      p.lerpVectors(b.prev, b.pos, alpha);
      b.model.root.position.copy(p);
      b.model.root.rotation.y = b.yaw;
      b.model.look(p.distanceTo(eye) * shrink);
      const s = Math.sin(b.yaw);
      const c = Math.cos(b.yaw);
      const target = b.kind === 'marksman' ? b.aim : b.lastSeen;
      const eyeY = p.y + 1.5;
      const flat = Math.hypot(target.x - p.x, target.z - p.z);
      const reeling = b.hop ? b.hop.held : b.dash > 0;
      b.model.animate(dt, {
        speed: Math.hypot(b.vel.x, b.vel.z), strafe: b.vel.x * c - b.vel.z * s, forward: -(b.vel.x * s + b.vel.z * c), crouch: b.crouched ? 1 : 0,
        pitch: clamp(Math.atan2(target.y + 1.1 - eyeY, Math.max(flat, 1)), -1.1, 1.15), airborne: b.kind === 'raider' || b.hop !== null, firing: b.firing, climb: b.vel.y,
        aim: b.tube && b.tube.phase !== 'back' ? 1 : b.stun <= 0 && b.flee <= 0 && (b.sees || b.unseenFor < 2.4 || b.firing > 0 || b.burst > 0) && b.tumble <= 0 && (!reeling || b.burst > 0) ? 1 : 0,
        zip: reeling ? 1 : 0, brake: b.brake,
      });
      if (b.badge) this.drawBadge(b, p);
      if (b.laser) this.drawLaser(b);
      if (b.lines) {
        b.model.root.updateMatrixWorld();
        b.lines.update(dt, (side, out) => b.model.lineStart(side, out), this.player.eyePosition, performance.now() / 1000);
        this.fitShapes(b, p);
        if (reeling || b.kind === 'raider') this.vent(b, dt, reeling);
      }
    }
    this.ragdolls.update(dt);
    this.ragdolls.soak(this.bots.map((b) => b.model));
  }

  /** Gas from the small of the back: a hard burst as the lines bite, then a thin trail that hangs along the way flown. */
  private vent(b: Bot, dt: number, reeling: boolean): void {
    const since = b.hop ? b.hop.t * b.hop.time : b.pull - b.dash;
    const burst = reeling && since < 0.32;
    let n = dt * (burst ? 120 : reeling ? 62 : 12);
    n = Math.floor(n) + (Math.random() < n % 1 ? 1 : 0);
    const back = b.vel.clone().multiplyScalar(-1 / Math.max(b.vel.length(), 1));
    if (!reeling) back.multiplyScalar(0.3).y -= 0.9;
    for (let i = 0; i < n; i++) {
      // Spread over the way of this frame, or a fast body leaves separate balls of smoke.
      const at = b.model.vent(rand(-0.16, 0.16)).addScaledVector(b.vel, -Math.random() * dt);
      this.fx.gas(at, back, burst ? 1.6 : 1);
    }
  }

  /** The shapes that take the hits follow the body when it lies in the air. */
  private fitShapes(b: Bot, at: Vector3): void {
    const { trunk, model } = b;
    if (!trunk) return;
    const q = model.attitude;
    const lying = Math.abs(q.w) < 0.99;
    if (!lying && !trunk.isEnabled()) return;
    trunk.setEnabled(lying);
    if (!lying) { b.head.setTranslationWrtParent({ x: 0, y: 1.66 - HEIGHT / 2, z: 0 }); return; }
    const head = model.nodes.head.localToWorld(new Vector3(0, 0.14, 0)).sub(at);
    b.head.setTranslationWrtParent({ x: head.x, y: head.y - HEIGHT / 2, z: head.z });
    const turn = new Quaternion().setFromAxisAngle(UP, b.yaw);
    const hip = model.hip.clone().applyQuaternion(turn);
    turn.multiply(q);
    trunk.setTranslationWrtParent({ x: hip.x, y: hip.y - HEIGHT / 2, z: hip.z });
    trunk.setRotationWrtParent({ x: turn.x, y: turn.y, z: turn.z, w: turn.w });
  }

  // ------------------------------------------------------------------ damage

  damage(id: number, amount: number, opts: { headshot: boolean; at: Vector3; dir: Vector3; weapon: KillInfo['weapon']; throughCover: boolean; force: number; by?: number; burst?: boolean }): boolean {
    const b = this.bots.find((x) => x.id === id);
    if (!b || b.protect > 0) return false;
    const by = opts.by ?? PLAYER;
    b.hp -= amount;
    b.model.hit();
    const killed = b.hp <= 0;
    this.onHurt?.(by, b.seat, Math.min(amount, b.hp + amount));
    if (by === PLAYER) this.events.emit('botDamaged', { position: opts.at.clone(), amount, headshot: opts.headshot, killed });
    if (!killed) {
      // Being shot gives the shooter away and shakes a charging marksman.
      const shooter = this.rivals(b).find((m) => m.id === by);
      if (shooter) {
        if (b.grudge !== by || b.grudgeFor <= 0) b.choose = Math.min(b.choose, 0.15);
        b.grudge = by;
        b.grudgeFor = 4;
        if (b.target === shooter) b.lastSeen.copy(shooter.position);
      }
      if (b.kind === 'marksman' && !b.locked) b.charge = Math.max(-0.3, b.charge - 0.35);
      if (b.kind === 'enforcer' && b.state === 'peek' && amount > 30) { b.state = 'cover'; b.timer = rand(0.6, 1.2); }
      return false;
    }
    const death: Death = opts.burst ? 'burst' : opts.weapon === 'explosion' || (opts.weapon === 'melee' && amount > 140) ? 'pieces' : opts.headshot ? 'head' : opts.weapon === 'summit' || opts.weapon === 'melee' || Math.random() < 0.4 ? 'limb' : 'whole';
    this.ragdolls.spawn(b.model, b.vel.clone(), opts.dir.clone().multiplyScalar(opts.force), opts.headshot ? 'head' : 'torso', death, opts.at);
    if (by === PLAYER) this.events.emit('botKilled', { kind: b.kind, position: b.pos.clone().setY(b.pos.y + 1), headshot: opts.headshot, weapon: opts.weapon, throughCover: opts.throughCover });
    this.dispose(b);
    this.bots = this.bots.filter((x) => x !== b);
    this.onDown?.({ victim: b.seat, by, kind: b.kind, position: b.pos.clone().setY(b.pos.y + 1), weapon: opts.weapon, headshot: opts.headshot, target: b.unseenFor < 1 ? b.target.id : b.seat, model: b.model });
    return true;
  }

  /** Hurts everybody in reach except the friends of whoever set it off. */
  blast(at: Vector3, radius: number, damage: number, by = PLAYER, side = 0, burst = false): void {
    for (const b of [...this.bots]) {
      if (b.side === side && b.seat !== by) continue;
      const c = new Vector3(b.pos.x, b.pos.y + 1, b.pos.z);
      const dist = c.distanceTo(at);
      if (dist > radius) continue;
      const dir = c.clone().sub(at).normalize();
      dir.y += 0.5;
      const k = 1 - dist / radius;
      this.damage(b.id, damage * (0.35 + 0.65 * k), { headshot: false, at: c, dir, weapon: 'explosion', throughCover: true, force: 6 + 12 * k, by, burst });
    }
  }

  /** Everybody the water can carry and a shark can reach. */
  *afoot(): Generator<{ id: number; seat: number; side: number; pos: Vector3; vel: Vector3; safe: boolean }> {
    for (const b of this.bots) yield { id: b.id, seat: b.seat, side: b.side, pos: b.pos, vel: b.vel, safe: b.protect > 0 };
  }

  /** How hard running water has a walker: 0 stands, 1 is carried. */
  current: ((p: Vector3) => number) | null = null;

  /** Blood flies from `at`: whoever stands near with nothing in between gets it. */
  splatter(at: Vector3, reach: number, most = 1): void {
    for (const b of this.bots) {
      const c = b.pos.clone().setY(b.pos.y + 1);
      const d = c.distanceTo(at);
      if (d < reach && d > 0.2 && this.physics.lineOfSight(c, at)) b.model.splatter(at, most * (0.3 + 0.65 * (1 - d / reach)));
    }
  }

  /** Everybody there is to see, standing or not. */
  get cast(): BotModel[] { return [...this.bots.map((b) => b.model), ...this.ragdolls.models]; }

  modelOf(seat: number): BotModel | null { return this.bots.find((b) => b.seat === seat)?.model ?? null; }

  /** Kills everybody where a building has come down. */
  bury(under: (p: Vector3) => boolean, by: number): void {
    for (const b of [...this.bots]) {
      if (!under(b.pos)) continue;
      b.protect = 0;
      this.damage(b.id, 9999, { headshot: false, at: b.pos.clone().setY(b.pos.y + 1), dir: new Vector3(0, -1, 0), weapon: 'explosion', throughCover: true, force: 4, by });
    }
  }

  /** Fire. It does not throw anybody about, and they get out of it. */
  scald(at: Vector3, reach: number, damage: number, by: number, side: number): void {
    for (const b of [...this.bots]) {
      if (b.side === side && b.seat !== by) continue;
      const c = new Vector3(b.pos.x, b.pos.y + 0.9, b.pos.z);
      if (Math.min(c.distanceTo(at), b.pos.distanceTo(at)) > reach) continue;
      this.damage(b.id, damage, { headshot: false, at: c, dir: new Vector3(0, 1, 0), weapon: 'explosion', throughCover: true, force: 1, by });
    }
  }

  /** Blinds every opponent of the player with a clear view of a flash. Returns how many. */
  flash(at: Vector3, radius: number): number {
    let n = 0;
    for (const b of this.bots) {
      const d = this.eye(b).distanceTo(at);
      if (b.side === 0 || d > radius || !this.physics.lineOfSight(this.eye(b), at)) continue;
      b.stun = lerp(4.5, 1.8, d / radius);
      b.model.hit();
      n++;
    }
    return n;
  }

  /** A live grenade nearby: get out of cover and move. */
  alarm(at: Vector3, radius: number): void {
    for (const b of this.bots) {
      if (b.kind !== 'enforcer' || b.stun > 0 || b.state === 'move' || b.pos.distanceTo(at) > radius) continue;
      b.state = 'move';
      b.path = [];
      b.coverProp = null;
    }
  }

  /** Closest bot inside a forward cone, for melee. */
  inCone(from: Vector3, dir: Vector3, range: number, minDot: number): { id: number; position: Vector3 } | null {
    let best: { id: number; position: Vector3 } | null = null;
    let bestD = range;
    for (const b of this.bots) {
      if (b.side === 0) continue;
      const c = new Vector3(b.pos.x, b.pos.y + 1.1, b.pos.z);
      const to = c.clone().sub(from);
      const d = to.length();
      if (d < bestD && (d < 1.3 || to.divideScalar(d).dot(dir) > minDot)) { bestD = d; best = { id: b.id, position: c }; }
    }
    return best;
  }

  /** 0..1 closeness of the crosshair to an enemy, used for controller and touch aim friction. */
  aimProximity(from: Vector3, dir: Vector3): number {
    let best = 0;
    for (const b of this.bots) {
      if (b.side === 0) continue;
      const to = new Vector3(b.pos.x, b.pos.y + 1.2, b.pos.z).sub(from);
      const d = to.length();
      if (d > 90) continue;
      const off = Math.acos(clamp(to.divideScalar(d).dot(dir), -1, 1));
      const size = 0.75 / d + 0.02;
      if (off < size * 1.6) best = Math.max(best, 1 - off / (size * 1.6));
    }
    return best;
  }

  /** The enemy in view nearest to the crosshair, for auto aim: where its chest is and how far off the line, in radians. */
  aimTarget(from: Vector3, dir: Vector3, cone: number, range: number): { at: Vector3; off: number; distance: number } | null {
    const near = this.bots.filter((b) => b.side !== 0).map((b) => {
      const at = new Vector3(b.pos.x, b.pos.y + (b.crouched ? 0.75 : 1.2), b.pos.z);
      const to = at.clone().sub(from);
      const distance = to.length();
      return { at, distance, off: to.angleTo(dir) };
    }).filter((t) => t.distance > 0.8 && t.distance < range && t.off < cone + 0.5 / t.distance).sort((a, b) => a.off - b.off);
    return near.slice(0, 3).find((t) => this.physics.lineOfSight(from, t.at)) ?? null;
  }

  threats(): Threat[] {
    return this.bots
      .filter((b) => b.target === this.you && (b.sees || b.tube?.phase === 'aim') && (b.firing > 0 || b.burst > 0 || b.tube?.phase === 'aim' || (b.kind === 'marksman' && b.charge > 0.2)))
      .sort((a, b) => +(b.tube?.phase === 'aim') - +(a.tube?.phase === 'aim'))
      .map((b) => ({ position: b.pos.clone(), rocket: b.tube?.phase === 'aim', level: b.tube?.phase === 'aim' ? 1 : b.kind === 'marksman' ? clamp(b.charge / this.chargeTime, 0.3, 1) : 0.55, sniper: b.kind === 'marksman' }));
  }

  // ------------------------------------------------------------------ perception and shooting

  private eye(b: Bot): Vector3 {
    return new Vector3(b.pos.x, b.pos.y + (b.crouched ? 0.95 : 1.6), b.pos.z);
  }

  private rivals(b: Bot): Mark[] {
    const out: Mark[] = [];
    if (b.side !== 0) out.push(this.you);
    for (const o of this.bots) if (o.side !== b.side) out.push(o.mark);
    return out;
  }

  /** Nearest first, then whoever is in view, whoever shot it, and whoever nobody else is busy with. */
  private retarget(b: Bot): void {
    b.choose = rand(0.5, 0.9);
    const rivals = this.rivals(b);
    // The solo modes only ever have the player to fight.
    if (rivals.length === 1 && rivals[0] === this.you) { b.target = this.you; return; }
    let best: Mark | null = null;
    let least = Infinity;
    const eye = new Vector3(b.pos.x, b.pos.y + 1.6, b.pos.z);
    for (const m of rivals) {
      if (!m.alive) continue;
      const chest = m.chest;
      const d = chest.distanceTo(eye);
      const crowd = this.bots.reduce((n, o) => n + (o !== b && o.target === m ? 1 : 0), 0);
      const clear = d < 130 && this.physics.lineOfSight(eye, chest);
      const cost = d + (clear ? 0 : 35) + crowd * 7 + (m.safe ? 60 : 0) - (m === b.target ? 12 : 0) - (b.grudgeFor > 0 && b.grudge === m.id ? 40 : 0);
      if (cost < least) { least = cost; best = m; }
    }
    if (!best || best === b.target) return;
    b.target = best;
    b.lastSeen.copy(best.position);
    b.seenFor = 0;
    if (!b.locked) b.charge = Math.min(b.charge, 0);
    if (b.kind === 'enforcer' && b.state === 'move') b.path = [];
  }

  /** Steps out of the way when the player has been aiming at a teammate's back. */
  private clearLane(b: Bot, dt: number): void {
    b.dodge -= dt;
    const p = this.player;
    const aim = p.forward();
    const to = this.eye(b).setY(b.pos.y + 1).sub(p.eyePosition);
    const along = to.dot(aim);
    const off = to.addScaledVector(aim, -along);
    if (!p.alive || along < 0.5 || along > 45 || off.length() > FIRE_LANE) {
      b.inLine = Math.max(0, b.inLine - dt * 2);
      return;
    }
    b.inLine += dt;
    if (b.inLine < 0.2 || b.dodge > 0) return;
    let x = -aim.z;
    let z = aim.x;
    const flat = Math.hypot(x, z) || 1;
    x /= flat;
    z /= flat;
    if (off.x * x + off.z * z < 0) { x = -x; z = -z; }
    // Still in the way after the first step: something blocks that side.
    if (b.inLine > 0.65) { x = -b.dodgeX; z = -b.dodgeZ; }
    if (b.kind === 'enforcer' && !this.district.nav.walkable(b.pos.x + x * 1.8, b.pos.z + z * 1.8)) { x = -x; z = -z; }
    b.dodge = 0.5;
    b.dodgeX = x;
    b.dodgeZ = z;
  }

  private look(b: Bot): void {
    if (b.choose <= 0 || !b.target.alive) this.retarget(b);
    const p = b.target;
    b.sees = p.alive && !(p.safe && p !== this.you) && this.eye(b).distanceTo(p.chest) < 130 && this.physics.lineOfSight(new Vector3(b.pos.x, b.pos.y + 1.6, b.pos.z), p.chest)
      && !this.hidden?.(this.eye(b), p.chest);
    if (!b.sees) return;
    b.lastSeen.copy(p.position);
    if (!b.spotted && p === this.you) {
      b.spotted = true;
      this.events.emit('botAlert', { reason: 'spot', kind: b.kind, position: b.pos.clone() });
    }
  }

  private shoot(b: Bot, dmg: number, speed: number, spread: number, target: Vector3): void {
    b.model.root.updateMatrixWorld();
    const muzzle = b.model.muzzle();
    const from = this.eye(b);
    // Never let a barrel that pokes through a wall shoot from the far side of it.
    const origin = this.physics.lineOfSight(from, muzzle) ? muzzle : from;
    const dir = jitterDirection(target.clone().sub(origin).normalize(), spread);
    this.projectiles.fire({
      origin, direction: dir, speed, damage: dmg, owner: b.seat, side: b.side, weapon: b.weapon, headMultiplier: 1, falloffStart: 60, falloffPerMetre: 0.05,
      impulse: b.kind === 'marksman' ? 16 : 6, propDamage: b.kind === 'marksman' ? 90 : 12, penetration: 0, punch: WEAPONS[b.weapon].punch,
      color: b.kind === 'marksman' ? '#ff4030' : b.kind === 'raider' ? '#5fe6ff' : '#ff9d3c', width: b.kind === 'marksman' ? 0.05 : 0.026,
    });
    this.fx.muzzle(origin, dir, b.kind === 'marksman' ? 1.8 : 0.8);
    b.firing = 1;
    b.protect = 0;
    this.onShot?.(b.weapon, origin);
  }

  /** Shared burst logic for the automatic weapons. */
  private tryBurst(b: Bot, dt: number, accuracy: number, damage: number): void {
    const p = b.target;
    b.shotTimer -= dt;
    if (b.burst > 0) {
      if (b.shotTimer > 0) return;
      b.shotTimer = b.weapon === 'volk' ? 0.085 : 0.115;
      b.burst--;
      if (b.burst === 0) b.burstGap = rand(0.9, 1.9) / (1 + this.difficulty * 0.06);
      const target = b.sees ? p.chest : b.lastSeen.clone().setY(b.lastSeen.y + 1.1);
      const dist = target.distanceTo(b.pos);
      // Partial lead: enough to punish running in a straight line, not enough to track a swing.
      if (b.sees) target.addScaledVector(p.velocity, (dist / 105) * 0.55);
      const dodge = clamp(p.speed / 30, 0, 1) * 0.055;
      this.shoot(b, b.kind === 'raider' && p !== this.you ? damage * RAIDER_ON_BOT : damage, 105, accuracy + dodge + clamp(0.03 - b.seenFor * 0.02, 0, 0.03), target);
      return;
    }
    b.burstGap -= dt;
    if (b.burstGap > 0 || !p.alive) return;
    const suppress = !b.sees && b.unseenFor < 2.2 && b.kind === 'enforcer' && Math.random() < 0.5;
    if ((b.sees && b.seenFor > 0.4) || suppress) {
      b.burst = Math.round(rand(3, b.weapon === 'volk' ? 8 : 5));
      b.shotTimer = 0;
      if (suppress && p === this.you) this.events.emit('botAlert', { reason: 'suppress', kind: b.kind, position: b.pos.clone() });
    }
  }

  /** A launcher, now and then: he stands still, takes it to the shoulder, shouts, follows, and lets go. True while he is busy with it. */
  private launcher(b: Bot, dt: number): boolean {
    const u = b.tube;
    if (!u) return false;
    const p = b.target;
    u.gap -= dt;
    if (u.phase === 'back' && this.mission?.side === b.side && u.gap <= 0 && b.flee <= 0 && b.burst <= 0) {
      u.wall = this.facade(b, this.mission);
      if (u.wall) {
        if (b.crouched) this.setCrouch(b, false);
        u.phase = 'aim';
        u.t = 0;
        b.aim.copy(u.wall);
        b.model.shoulder(true, true);
        return true;
      }
      u.gap = rand(0.4, 0.9);
      return false;
    }
    if (u.phase === 'back') {
      if (u.gap > 0 || u.rounds <= 0 || !b.sees || b.seenFor < 0.35 || p.safe || b.flee > 0 || b.crouched || b.burst > 0) return false;
      const d = b.pos.distanceTo(p.position);
      if (d < TUBE_NEAR || d > TUBE_FAR || !this.clearShot(b, p.chest)) { u.gap = 0.6; return false; }
      u.phase = 'aim';
      u.t = 0;
      b.aim.copy(p.chest);
      b.model.shoulder(true, true);
      if (b.side !== 0) this.events.emit('botAlert', { reason: 'rocket', kind: b.kind, position: b.pos.clone() });
      this.onRocketAim?.(b.pos.clone(), p === this.you);
      return true;
    }
    u.t += dt;
    if (u.phase === 'smoke') {
      if (u.t > 0.7) this.lower(b, u.wall ? rand(9, 14) : rand(8, 12));
      return true;
    }
    const time = TUBE_AIM * Math.max(0.75, 1 - this.difficulty * 0.02);
    if (b.flee > 0 || (!u.wall && (!p.alive || p.safe || b.unseenFor > 1.1))) { this.lower(b, rand(1.5, 3)); return false; }
    if (!u.wall && u.t < time - TUBE_HOLD && b.sees) {
      // Where it will be when the rocket gets there, but only half believed. On the street the ground at the feet does.
      const far = p.position.distanceTo(b.pos);
      const at = p.position.y < 3 ? p.position.clone().setY(p.position.y + 0.35) : p.chest;
      at.addScaledVector(p.velocity, (far / 85) * 0.5);
      const k = 1 - Math.exp(-7 * dt);
      b.aim.lerp(at, k);
    }
    b.lastSeen.copy(b.aim).setY(b.aim.y - 1.1);
    if (u.t < time) return true;
    if (!this.clearShot(b, b.aim)) { this.lower(b, 1.5); return false; }
    b.model.root.updateMatrixWorld();
    const from = this.eye(b);
    const dir = jitterDirection(b.aim.clone().sub(from).normalize(), 0.012);
    this.onRocket?.(from, b.model.muzzle(), b.model.rear(), dir, b.seat, b.side, p === this.you && !u.wall ? TUBE_PACE : 0.8);
    this.onShot?.('rpg', from);
    b.firing = 1;
    b.protect = 0;
    u.phase = 'smoke';
    u.t = 0;
    u.rounds--;
    b.model.shoulder(true, false);
    return true;
  }

  /** A piece of the mission's building he can hit from where he stands, or null. */
  private facade(b: Bot, m: Mission): Vector3 | null {
    const from = this.eye(b);
    const near = (k: 0 | 2, v: number): number => clamp(v, (m.min[k] as number) + 0.8, (m.max[k] as number) - 0.8);
    const at = new Vector3(near(0, from.x + rand(-5, 5)), rand(1.5, Math.min(12, (m.max[1] as number) - 1)), near(2, from.z + rand(-5, 5)));
    const d = at.distanceTo(from);
    if (d < TUBE_NEAR - 2 || d > TUBE_FAR) return null;
    const hit = this.physics.raycast(from, at.clone().sub(from).normalize(), d + 1, SOLID);
    return hit && m.at(hit.handle) === m.building && this.clearShot(b, hit.point) ? hit.point : null;
  }

  /** Where the building decides it: whoever carries a rocket goes where they can hit it, the others go where they can keep them off. */
  private post(b: Bot, m: Mission, safe: (c: Vector3) => boolean): Vector3 | null {
    const nav = this.district.nav;
    const attack = b.side === m.side;
    const mid = [0, 2].map((k) => ((m.min[k] as number) + (m.max[k] as number)) / 2) as [number, number];
    const wide = [0, 2].map((k) => ((m.max[k] as number) - (m.min[k] as number)) / 2) as [number, number];
    const base = Math.atan2(b.pos.z - mid[1], b.pos.x - mid[0]);
    let best: Vector3 | null = null;
    for (let i = 0; i < 12; i++) {
      const a = base + rand(-1, 1) * (attack ? 1.3 : 3.1);
      const r = attack ? rand(15, 34) : rand(4, 17);
      const c = nav.nearest(clamp(mid[0] + Math.cos(a) * (wide[0] + r), -76, 76), clamp(mid[1] + Math.sin(a) * (wide[1] + r), -76, 76));
      if (!c || !safe(c)) continue;
      best ??= c;
      if (!attack || !b.tube) return c;
      const eye = new Vector3(c.x, 1.7, c.z);
      const wall = new Vector3(clamp(c.x, m.min[0] as number, m.max[0] as number), Math.min(6, (m.max[1] as number) * 0.6), clamp(c.z, m.min[2] as number, m.max[2] as number));
      const d = wall.distanceTo(eye);
      const hit = d > TUBE_NEAR && this.physics.raycast(eye, wall.sub(eye).normalize(), d + 2, SOLID);
      if (hit && m.at(hit.handle) === m.building) return c;
    }
    return best;
  }

  private lower(b: Bot, gap: number): void {
    const u = b.tube as Tube;
    u.phase = 'back';
    u.gap = gap;
    u.wall = null;
    b.model.shoulder(false, u.rounds > 0);
    b.state = 'move';
    b.path = [];
  }

  /** Nothing near the muzzle, and no friend where it would go off. */
  private clearShot(b: Bot, at: Vector3): boolean {
    const from = this.eye(b);
    const dir = at.clone().sub(from).normalize();
    if (this.physics.raycast(from, dir, TUBE_NEAR - 3, SOLID)) return false;
    return !this.bots.some((o) => {
      if (o === b || o.side !== b.side) return false;
      const to = this.eye(o).sub(from);
      const along = to.dot(dir);
      return o.pos.distanceTo(at) < 6 || (along > 0 && to.addScaledVector(dir, -along).length() < 1);
    });
  }

  /** Gets out from under a building that comes down, and mostly from one that is about to. */
  private shy(b: Bot): void {
    if (b.flee > 0) return;
    const threat = this.dangers().find((d) => (d.falling || !b.bold) && this.beside(b.pos, d, b.kind === 'raider' ? 5 : b.kind === 'marksman' ? 1 : 3.5));
    // Not everybody looks up at once.
    if (!threat || Math.random() > 0.3) return;
    b.flee = 3;
    b.burst = 0;
    if (b.kind !== 'enforcer') return;
    const mid = new Vector3(((threat.min[0] as number) + (threat.max[0] as number)) / 2, 0, ((threat.min[2] as number) + (threat.max[2] as number)) / 2);
    const nav = this.district.nav;
    const away = Math.atan2(b.pos.z - mid.z, b.pos.x - mid.x);
    let best: Vector3 | null = null;
    let least = Infinity;
    for (let i = 0; i < 14; i++) {
      const a = away + rand(-1.7, 1.7);
      const r = rand(8, 16);
      const c = nav.nearest(clamp(b.pos.x + Math.cos(a) * r, -76, 76), clamp(b.pos.z + Math.sin(a) * r, -76, 76));
      if (!c || this.beside(c, threat, 4.5)) continue;
      const d = c.distanceTo(b.pos);
      if (d < least) { least = d; best = c; }
    }
    if (!best) return;
    b.coverProp = null;
    b.state = 'move';
    b.path = nav.path(b.pos, best);
    b.repath = 9;
    if (b.target === this.you && threat.falling) this.events.emit('botAlert', { reason: 'flee', kind: b.kind, position: b.pos.clone() });
  }

  private beside(p: { x: number; z: number }, d: Danger, room: number): boolean {
    return p.x > (d.min[0] as number) - room && p.x < (d.max[0] as number) + room && p.z > (d.min[2] as number) - room && p.z < (d.max[2] as number) + room;
  }

  private face(b: Bot, x: number, z: number, dt: number, rate = 9): void {
    const want = Math.atan2(-(x - b.pos.x), -(z - b.pos.z));
    b.yaw += angleDelta(b.yaw, want) * (1 - Math.exp(-rate * dt));
  }

  private setCrouch(b: Bot, on: boolean): void {
    if (b.crouched === on) return;
    b.crouched = on;
    const half = on ? CROUCH_HALF : STAND_HALF;
    b.body.collider.setHalfHeight(half);
    b.body.collider.setTranslationWrtParent({ x: 0, y: on ? half + RADIUS - HEIGHT / 2 : 0, z: 0 });
    b.head.setTranslationWrtParent({ x: 0, y: (on ? 1.0 : 1.66) - HEIGHT / 2, z: 0 });
  }

  // ------------------------------------------------------------------ Street Enforcer

  private enforcer(b: Bot, dt: number): void {
    const p = b.target;
    const accuracy = Math.max(0.014, 0.034 - this.difficulty * 0.0018);
    const damage = (b.weapon === 'volk' ? 5 : 7) + this.difficulty * 0.35;
    b.timer -= dt;
    b.repath -= dt;
    const goalGone = b.coverProp !== null && !b.coverProp.alive;
    let wishX = 0;
    let wishZ = 0;

    if (this.launcher(b, dt)) b.stuck = 0;
    else if (b.state === 'move') {
      if (b.path.length === 0 || goalGone || (b.repath <= 0 && b.flee <= 0 && b.lastSeen.distanceTo(p.position) > 9)) this.planMove(b);
      const next = b.path[0];
      if (next) {
        const dx = next.x - b.pos.x;
        const dz = next.z - b.pos.z;
        const d = Math.hypot(dx, dz);
        if (d < 0.8) {
          b.path.shift();
          if (b.path.length === 0) {
            b.state = b.coverProp?.alive ? 'cover' : 'engage';
            b.timer = b.state === 'cover' ? rand(0.7, 1.5) : rand(1.8, 3.4);
          }
        } else {
          wishX = dx / d;
          wishZ = dz / d;
        }
      } else if (b.timer <= 0) {
        b.state = 'engage';
        b.timer = 1.5;
      }
      if (b.flee <= 0) this.tryBurst(b, dt, accuracy + 0.03, damage);
    } else if (b.state === 'cover') {
      if (goalGone) b.state = 'move';
      else if (b.timer <= 0) { b.state = 'peek'; b.timer = rand(1.6, 2.8); b.burstGap = Math.min(b.burstGap, 0.25); }
    } else if (b.state === 'peek') {
      this.tryBurst(b, dt, accuracy, damage);
      if (goalGone || (b.unseenFor > 3 && b.timer <= 0)) { b.state = 'move'; b.path = []; }
      else if (b.timer <= 0) { b.state = Math.random() < 0.28 ? 'move' : 'cover'; b.timer = rand(0.8, 1.7); if (b.state === 'move') b.path = []; }
    } else {
      // Caught in the open: strafe and shoot, then look for something to hide behind.
      const to = new Vector3(p.position.x - b.pos.x, 0, p.position.z - b.pos.z).normalize();
      const s = Math.sin(b.id * 1.7 + b.timer * 2) > 0 ? 1 : -1;
      if (this.district.nav.walkable(b.pos.x - to.z * s * 1.4, b.pos.z + to.x * s * 1.4)) { wishX = -to.z * s * 0.55; wishZ = to.x * s * 0.55; }
      this.tryBurst(b, dt, accuracy + 0.008, damage);
      if (b.timer <= 0) { b.state = 'move'; b.path = []; }
    }

    if (b.dodge > 0) {
      wishX = b.dodgeX;
      wishZ = b.dodgeZ;
    }
    this.setCrouch(b, b.state === 'cover' && b.dodge <= 0 && (!b.tube || b.tube.phase === 'back'));
    // Keep squads from stacking on one spot.
    for (const o of this.bots) {
      if (o === b || o.kind !== 'enforcer') continue;
      const dx = b.pos.x - o.pos.x;
      const dz = b.pos.z - o.pos.z;
      const d = Math.hypot(dx, dz);
      if (d < 1.5 && d > 0.01) { wishX += (dx / d) * 0.6; wishZ += (dz / d) * 0.6; }
    }
    const speed = (5.4 + this.difficulty * 0.12) * (b.flee > 0 ? 1.4 : 1);
    const swept = this.current?.(b.pos) ?? 0;
    // Off its feet it can do little about where it goes.
    const foot = 9 * (1 - 0.94 * swept);
    b.vel.x = damp(b.vel.x, wishX * speed * (b.pos.y < this.water - 0.08 ? 0.72 : 1), foot, dt);
    b.vel.z = damp(b.vel.z, wishZ * speed * (b.pos.y < this.water - 0.08 ? 0.72 : 1), foot, dt);
    b.vel.y = b.body.grounded && !(swept > 0.9 && b.vel.y > 0) ? -2 : b.vel.y - 20 * dt;
    if (!b.crouched || swept > 0.3) {
      const before = b.pos.clone();
      b.body.move(b.pos, b.vel, dt);
      const wanted = Math.hypot(wishX, wishZ) > 0.3;
      b.stuck = wanted && before.distanceTo(b.pos) < speed * dt * 0.25 ? b.stuck + dt : 0;
      if (b.stuck > 0.8) {
        b.stuck = 0;
        b.path = [];
        const open = this.district.nav.nearest(b.pos.x + rand(-3, 3), b.pos.z + rand(-3, 3));
        if (open) b.path = [open];
      }
    } else {
      b.vel.set(0, 0, 0);
    }
    if (b.flee <= 0 && (b.sees || b.state !== 'move' || b.unseenFor < 2)) this.face(b, b.lastSeen.x, b.lastSeen.z, dt);
    else this.face(b, b.pos.x + b.vel.x, b.pos.z + b.vel.z, dt);
  }

  /** Pick destructible cover facing the player, or a flanking position with a clear shot. */
  private planMove(b: Bot): void {
    const p = b.target.position;
    b.repath = rand(1.5, 3);
    b.timer = 2;
    b.lastSeen.copy(p);
    b.coverProp = null;
    const nav = this.district.nav;
    let goal: Vector3 | null = null;
    const dangers = this.dangers();
    const safe = (c: { x: number; z: number }): boolean => !dangers.some((d) => this.beside(c, d, 4));
    const { mission } = this;
    if (mission && Math.random() < (b.tube && b.side === mission.side ? 1 : 0.6)) goal = this.post(b, mission, safe);
    b.escort = !goal && b.side === 0 && this.player.alive && Math.random() < ESCORT;
    if (b.escort) {
      // Move up with the player, beside or behind and never in front of the gun.
      const { position, yaw } = this.player;
      const a = yaw + (Math.random() < 0.5 ? 1 : -1) * rand(1.4, 2.8);
      const r = rand(5, 11);
      goal = nav.nearest(clamp(position.x - Math.sin(a) * r, -76, 76), clamp(position.z - Math.cos(a) * r, -76, 76));
    }
    if (!goal && p.y < 8 && Math.random() < 0.72) {
      let bestScore = Infinity;
      for (const c of this.district.coverProps) {
        if (!c.alive || this.bots.some((o) => o !== b && o.coverProp === c)) continue;
        const range = Math.hypot(c.position.x - p.x, c.position.z - p.z);
        if (range < 7 || range > 42) continue;
        const away = new Vector3(c.position.x - p.x, 0, c.position.z - p.z).normalize();
        const spot = new Vector3(c.position.x + away.x * 1.5, 0, c.position.z + away.z * 1.5);
        if (!nav.walkable(spot.x, spot.z) || !safe(spot)) continue;
        const score = spot.distanceTo(b.pos) * 0.7 + Math.abs(range - 17) + rand(0, 9);
        if (score < bestScore) { bestScore = score; goal = spot; b.coverProp = c; }
      }
    }
    const chest = b.target.chest;
    if (!goal && Math.random() < 0.6) {
      // A hole somebody blew in a wall is a place to shoot from: stand back from it, on the far side.
      for (const h of this.peepholes(p, 34)) {
        const side = Math.sign((b.pos.x - h.at.x) * h.normal.x + (b.pos.z - h.at.z) * h.normal.z) || 1;
        const c = nav.nearest(h.at.x + h.normal.x * side * 3, h.at.z + h.normal.z * side * 3);
        if (!c || !safe(c) || c.distanceTo(b.pos) > 45 || Math.hypot(c.x - h.at.x, c.z - h.at.z) > 5) continue;
        if (this.physics.lineOfSight(new Vector3(c.x, 1.7, c.z), chest)) { goal = c; break; }
      }
    }
    if (!goal) {
      // Flank: sample a ring around the player and keep the first spot that can actually see them.
      const base = Math.atan2(b.pos.z - p.z, b.pos.x - p.x);
      for (let i = 0; i < 9; i++) {
        const a = base + rand(-1.5, 1.5);
        const r = rand(9, 26) + Math.min(14, p.y * 0.8);
        const c = nav.nearest(clamp(p.x + Math.cos(a) * r, -76, 76), clamp(p.z + Math.sin(a) * r, -76, 76));
        if (!c || !safe(c)) continue;
        goal ??= c;
        if (this.physics.lineOfSight(new Vector3(c.x, 1.7, c.z), chest)) { goal = c; break; }
      }
    }
    if (goal) {
      b.path = nav.path(b.pos, goal);
      if (b.coverProp && b.path.length) b.path.push(goal);
    }
  }

  // ------------------------------------------------------------------ Rooftop Marksman

  private get chargeTime(): number {
    return Math.max(1.05, 1.9 - this.difficulty * 0.07);
  }

  private marksman(b: Bot, dt: number): void {
    const p = b.target;
    if (b.hop) {
      const h = b.hop;
      h.t += dt / h.time;
      const s = Math.min(1, h.t);
      // The lines snatch it off the roof; it lets go on the way down and swings its feet under it.
      const t = lerp(s, s * s * (3 - 2 * s), 0.45);
      const old = b.pos.clone();
      if (h.held && s > 0.62) {
        h.held = false;
        b.lines?.release();
        if (h.tumble) { b.model.turnOver(h.tumble); b.tumble = TUMBLE_TIME[h.tumble]; }
      }
      b.tumble -= dt;
      b.brake = smoothstep(0.8, 0.93, s);
      b.pos.lerpVectors(h.from, h.to, t);
      b.pos.y += Math.sin(t * Math.PI) * (5 + Math.abs(h.to.y - h.from.y) * 0.15);
      b.vel.subVectors(b.pos, old).divideScalar(dt);
      b.body.body.setNextKinematicTranslation({ x: b.pos.x, y: b.pos.y + HEIGHT / 2, z: b.pos.z });
      this.face(b, h.to.x, h.to.z, dt);
      if (h.t >= 1) { b.hop = null; b.brake = 0; b.tumble = 0; b.charge = -rand(0.5, 1); b.shots = 0; b.vel.set(0, 0, 0); }
      return;
    }
    // Stand on whatever is under the perch.
    b.vel.set(0, b.vel.y - 20 * dt, 0);
    b.body.move(b.pos, b.vel, dt);
    if (b.body.grounded) b.vel.y = 0;

    if (!b.locked) {
      const k = b.charge > 0 ? 4.2 + this.difficulty * 0.25 : 7;
      const c = p.chest;
      b.aim.set(damp(b.aim.x, c.x, k, dt), damp(b.aim.y, c.y, k, dt), damp(b.aim.z, c.z, k, dt));
    }
    this.face(b, b.aim.x, b.aim.z, dt, 12);
    if (b.sees || b.locked) b.charge += dt;
    else b.charge = Math.max(-0.4, b.charge - dt * 1.4);
    if (!b.locked && b.charge > this.chargeTime - 0.3) {
      // The beam freezes and flares: this is the player's cue to break the line.
      b.locked = true;
      if (p === this.you) this.onLock?.(b.pos.clone());
    }
    if (b.charge >= this.chargeTime) {
      this.shoot(b, 38 + this.difficulty * 1.5, 230, 0.0015, b.aim);
      b.charge = -rand(0.7, 1.3);
      b.locked = false;
      b.shots++;
    }
    const near = b.pos.distanceTo(p.position) < 10;
    if ((!b.locked && ((near && b.seenFor > 0.7) || b.shots >= 3 || b.unseenFor > 9 || b.inLine > 0.5)) || (b.flee > 0 && !b.hop)) {
      b.locked = false;
      const next = this.choosePerch(p.position, b);
      if (next >= 0) {
        this.claimed.delete(b.perch);
        this.claimed.add(next);
        b.perch = next;
        const to = (this.district.perches[next] as Vector3).clone();
        const time = clamp(b.pos.distanceTo(to) / 24, 0.7, 2.6);
        // Room for a turn between letting go and the landing.
        b.hop = { from: b.pos.clone(), to, t: 0, time, held: true, tumble: time > 2.1 && Math.random() < 0.6 ? 'roll' : null };
        const across = to.clone().sub(b.pos).setY(0).normalize().cross(UP).multiplyScalar(1.5);
        const hold = (side: number): Vector3 => {
          const at = to.clone().addScaledVector(across, side);
          return this.physics.groundBelow(at.x, at.y + 1.5, at.z, 3)?.point ?? to.clone();
        };
        b.lines?.fire([hold(-1), hold(1)]);
        this.onJet?.(b.pos.clone());
        b.unseenFor = 0;
        b.charge = -1;
      }
    }
  }

  private drawLaser(b: Bot): void {
    const l = b.laser as Mesh;
    const on = b.charge > 0 && !b.hop && (b.sees || b.locked);
    l.visible = on;
    if (!on) return;
    b.model.root.updateMatrixWorld();
    const from = b.model.muzzle();
    const dir = b.aim.clone().sub(from).normalize();
    const hit = this.physics.raycast(from, dir, 160, SOLID | Layer.PLAYER);
    const len = hit ? hit.distance : 160;
    const k = clamp(b.charge / this.chargeTime, 0, 1);
    const w = b.locked ? 0.03 : lerp(0.006, 0.014, k);
    l.position.copy(from);
    l.quaternion.setFromUnitVectors(new Vector3(0, 0, 1), dir);
    l.scale.set(w, w, len);
    (l.material as MeshBasicMaterial).opacity = b.locked ? 1 : lerp(0.22, 0.65, smoothstep(0, 1, k));
  }

  /** The team's shape above the head: friends always, opponents only when nothing is in the way. */
  private drawBadge(b: Bot, at: Vector3): void {
    const s = b.badge as Sprite;
    const d = this.player.eyePosition.distanceTo(at);
    s.position.set(at.x, at.y + 2.12 + d * 0.012, at.z);
    s.scale.setScalar(clamp(d * 0.026, 0.24, 2));
    // Protection blinks.
    s.visible = b.protect <= 0 || Math.sin(b.protect * 22) > -0.2;
  }

  private choosePerch(near: Vector3, b: Bot | null): number {
    const dangers = this.dangers();
    const options = this.district.perches
      .map((at, i) => ({ i, d: at.distanceTo(near), hop: b ? at.distanceTo(b.pos) : 0 }))
      .filter((o, i) => (this.district.perches[i] as Vector3).y > LOST && !dangers.some((d) => this.beside(this.district.perches[i] as Vector3, d, 1)) && !this.claimed.has(o.i) && o.d > 20 && o.d < 95 && o.hop < 75);
    return options.length ? pick(options).i : -1;
  }

  // ------------------------------------------------------------------ Sky-Raider

  private raider(b: Bot, dt: number): void {
    const p = b.target;
    b.orbit += b.orbitDir * dt * 0.55;
    if (Math.random() < dt * 0.15) b.orbitDir *= -1;
    // Lose sight and it climbs to find you again; that is what makes hiding on a roof temporary.
    const lift = 3.5 + Math.sin(b.orbit * 2.3 + b.id) * 2.5 + clamp(b.unseenFor - 1, 0, 6) * 3;
    const r = b.unseenFor > 2 ? 7 : 14;
    const goal = new Vector3(
      clamp(p.position.x + Math.cos(b.orbit) * r, -74, 74), clamp(p.position.y + lift, 2, 66), clamp(p.position.z + Math.sin(b.orbit) * r, -74, 74),
    );
    const to = goal.sub(b.pos);
    const dist = to.length();
    const max = dist > 30 ? 22 : 13 + this.difficulty * 0.3;
    to.multiplyScalar(Math.min(max, dist * 1.6) / Math.max(dist, 0.01));
    b.tumble -= dt;
    b.coast += dt;
    if (b.dash > 0) {
      b.dash -= dt;
      if (b.anchor) {
        to.copy(b.anchor).sub(b.pos).setLength(30);
        // A swing: down into the arc first, then up and out of it.
        if (b.pull > 0) to.y -= 9 * Math.cos(Math.PI * clamp(1 - b.dash / b.pull, 0, 1));
      }
      if (b.dash <= 0 || (b.anchor && b.anchor.distanceTo(b.pos) < 4)) this.letGo(b);
    } else {
      // Thrown clear by the swing: it rises, hangs, and drops until the next line.
      if (b.coast < 1.1) to.y += 7 - 13 * b.coast;
      b.dashAt -= dt;
      if (b.dashAt <= 0) this.raiderDash(b);
    }
    // Look ahead along the flight path and bank around whatever is in the way.
    const heading = b.vel.lengthSq() > 1 ? b.vel.clone().normalize() : to.clone().normalize();
    const chest = new Vector3(b.pos.x, b.pos.y + 1, b.pos.z);
    const hit = this.physics.raycast(chest, heading, 7, SOLID | Layer.BOUNDS);
    // A wall coming up fast is met with the feet.
    b.brake = damp(b.brake, hit && b.tumble <= 0 && b.vel.lengthSq() > 40 && Math.abs(hit.normal.y) < 0.5 ? smoothstep(6, 2.5, hit.distance) : 0, 12, dt);
    if (hit && b.dash <= 0) {
      const k = 1 - hit.distance / 7;
      to.addScaledVector(hit.normal, 22 * k);
      to.y += 15 * k;
    }
    if (b.flee > 0) {
      const d = this.dangers().find((x) => this.beside(b.pos, x, 7));
      if (d) to.add(new Vector3(b.pos.x - ((d.min[0] as number) + (d.max[0] as number)) / 2, 0, b.pos.z - ((d.min[2] as number) + (d.max[2] as number)) / 2).setLength(18));
      to.y += 8;
    }
    for (const o of this.bots) {
      if (o === b || o.kind !== 'raider') continue;
      const d = b.pos.distanceTo(o.pos);
      if (d < 4 && d > 0.01) to.add(b.pos.clone().sub(o.pos).multiplyScalar(6 / d));
    }
    if (b.dodge > 0) { to.x += b.dodgeX * 16; to.z += b.dodgeZ * 16; }
    b.vel.lerp(to, 1 - Math.exp(-(b.dash > 0 ? 5 : 2.6) * dt));
    b.body.setSnap(false);
    const before = b.pos.clone();
    b.body.move(b.pos, b.vel, dt);
    b.jam = b.pos.distanceTo(before) < 1.2 * dt && b.vel.length() > 3 ? b.jam + dt : 0;
    if (b.jam > 0.8) this.raiderFree(b);
    // On the lines it looks where it flies; between them it turns to shoot.
    const onLines = b.dash > 0 && b.pull > 0 && b.burst === 0;
    if ((onLines || b.tumble > 0) && b.vel.x ** 2 + b.vel.z ** 2 > 9) this.face(b, b.pos.x + b.vel.x, b.pos.z + b.vel.z, dt, 8);
    else this.face(b, p.position.x, p.position.z, dt, 7);
    if (onLines || b.tumble > 0) b.burstGap -= dt;
    else this.tryBurst(b, dt, Math.max(0.018, 0.042 - this.difficulty * 0.002), 5 + this.difficulty * 0.3);
  }

  /** Caught under eaves or in a corner: leave by the most open way out. */
  private raiderFree(b: Bot): void {
    b.jam = 0;
    const chest = new Vector3(b.pos.x, b.pos.y + 1, b.pos.z);
    let best = 0;
    for (let i = 0; i < 12; i++) {
      const a = (i / 12) * Math.PI * 2;
      const dir = new Vector3(Math.cos(a), -0.08, Math.sin(a));
      const open = Math.min(16, this.physics.raycast(chest, dir, 16, SOLID | Layer.BOUNDS)?.distance ?? 16);
      if (open <= best) continue;
      best = open;
      b.anchor = chest.clone().addScaledVector(dir, open);
    }
    b.dash = clamp(best / 30, 0.25, 0.6);
    b.pull = 0;
    b.lines?.release();
    b.dashAt = rand(1, 2);
  }

  /** Lets both lines go and keeps the speed, often with a turn in the air. */
  private letGo(b: Bot): void {
    b.anchor = null;
    b.dash = 0;
    if (b.pull <= 0) return;
    b.pull = 0;
    b.coast = 0;
    b.lines?.release();
    if (b.vel.length() < 14 || b.burst > 0 || Math.random() > 0.55) return;
    const kind = Math.random() < 0.5 ? 'flip' : 'roll';
    b.tumble = TUMBLE_TIME[kind];
    b.model.turnOver(kind);
  }

  /** Shoots a line from each hip at whatever stands to the left and right of the way it wants to go. */
  private raiderDash(b: Bot): void {
    b.dashAt = rand(1.2, 2.4);
    const chest = new Vector3(b.pos.x, b.pos.y + 1, b.pos.z);
    const way = b.target.chest.sub(chest).normalize().add(new Vector3(rand(-1.2, 1.2), 0, rand(-1.2, 1.2))).setY(0).normalize();
    if (way.lengthSq() < 0.5) return;
    const hold = (side: number): { at: Vector3; normal: Vector3; far: number } | null => {
      for (const [out, up] of HOLDS) {
        const dir = way.clone().applyAxisAngle(UP, out * side).setY(up + rand(-0.08, 0.08)).normalize();
        const hit = this.physics.raycast(chest, dir, LINE_RANGE, SOLID);
        if (hit && hit.distance > 9 && (dir.y > 0 || hit.normal.y < 0.5)) return { at: hit.point, normal: hit.normal, far: hit.distance };
      }
      return null;
    };
    const left = hold(1);
    const right = hold(-1);
    if (!left && !right) { b.dashAt = 0.3; return; }
    b.lines?.fire([left?.at ?? null, right?.at ?? null]);
    const one = left ?? right;
    if (!one) return;
    // Between two holds, or wide of a single one.
    b.anchor = left && right ? left.at.clone().add(right.at).multiplyScalar(0.5) : one.at.clone().addScaledVector(one.normal, 4);
    // Holds below it still throw it forward, not into the street.
    b.anchor.y = Math.max(b.anchor.y, Math.min(b.pos.y, b.target.position.y + 9));
    const far = b.anchor.distanceTo(b.pos);
    if (far < 6) { b.anchor = null; b.lines?.release(); return; }
    b.dash = b.pull = clamp((far * 0.8) / 27, 0.45, 1.5);
    this.onJet?.(b.pos.clone());
  }

  // ------------------------------------------------------------------ bookkeeping

  private chooseSpawn(points: Vector3[], min: number): Vector3 {
    const eye = this.player.eyePosition;
    const scored = points.map((at) => {
      const d = at.distanceTo(eye);
      const visible = this.physics.lineOfSight(new Vector3(at.x, at.y + 1.5, at.z), eye);
      return { at, score: Math.abs(d - 45) + (d < min ? 200 : 0) + (visible ? 40 : 0) + rand(0, 25) };
    });
    scored.sort((a, b) => a.score - b.score);
    return (scored[0] as { at: Vector3 }).at.clone();
  }

  private dispose(b: Bot): void {
    b.badge?.removeFromParent();
    this.physics.tags.delete(b.head.handle);
    b.body.dispose();
    b.model.root.removeFromParent();
    if (b.laser) { b.laser.removeFromParent(); (b.laser.material as MeshBasicMaterial).dispose(); }
    b.lines?.dispose();
    if (b.trunk) this.physics.tags.delete(b.trunk.handle);
    if (b.perch >= 0) this.claimed.delete(b.perch);
  }
}
