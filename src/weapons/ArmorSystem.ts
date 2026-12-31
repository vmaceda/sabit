import { Group, Object3D, Vector3 } from 'three';
import type { Engine } from '../core/Engine';
import { clamp, damp, smoothstep } from '../core/math';
import { buildPlate, buildVest } from '../fx/BlastAssets';
import type { Action, InputManager } from '../input/InputManager';
import { ARMOR_PER_PLATE, MAX_ARMOR, type PlayerController } from '../player/PlayerController';
import { ARMOR_CUES, ArmorMotion, type ArmorCue, CHAIN_AT, EQUIP_END, PLATE_HOME_AT, PLATE_OUT_AT, VEST_AT } from './ArmorMotion';
import type { WeaponSystem } from './WeaponSystem';

export const MAX_PLATES = 3;
/** What you carry into a match. */
const START_PLATES = 1;
/** A press made while the hands are busy is remembered this long. */
const REMEMBER = 0.6;
/** Share of the look down that reaches the world, so the fight stays in view. The aim itself never moves. */
const WORLD_SHARE = 0.24;
/** Where the clip picks up for a second plate: the hand is already off the gun. */
const NEXT_FROM = 0.2;
/** Any of these puts the plate away and gets on with it. */
const BREAKS: readonly Action[] = ['fire', 'ads', 'reload', 'swap', 'prevWeapon', 'weapon1', 'weapon2', 'weapon3', 'weapon4', 'weapon5', 'melee', 'grenade'];

/** Armor plates: carried from the ground, then pushed into the vest by hand. */
export class ArmorSystem {
  plates = 0;
  /** Rises to 1 when there is nothing to put on, or no need to, for the HUD. */
  denied = 0;
  onCue: ((cue: ArmorCue | 'cancel' | 'empty') => void) | null = null;
  /** Follow-through for the world camera, radians. */
  readonly cameraSway = new Vector3();
  /** 0..1, softens the background. */
  attention = 0;
  private readonly rig = new Group();
  private readonly plate: Object3D;
  private readonly vest: Object3D;
  private readonly motion = new ArmorMotion();
  private state: 'idle' | 'equip' | 'break' = 'idle';
  private t = 0;
  private cue = 0;
  private fitted = false;
  private wanted = 0;
  /** 1 while playing; runs out when the clip is broken off. */
  private grip = 0;

  constructor(
    private readonly engine: Engine, private readonly input: InputManager, private readonly player: PlayerController, private readonly weapons: WeaponSystem,
  ) {
    this.plate = buildPlate('view');
    this.plate.rotation.order = 'YXZ';
    this.vest = buildVest();
    this.vest.position.copy(VEST_AT);
    this.rig.add(this.plate, this.vest);
  }

  get busy(): boolean { return this.state !== 'idle'; }
  get room(): number { return MAX_PLATES - this.plates; }
  /** Worth telling the player about. */
  get ready(): boolean { return this.plates > 0 && this.player.armor < MAX_ARMOR; }

  reset(): void {
    this.plates = START_PLATES;
    this.stop();
  }

  add(): boolean {
    if (this.room <= 0) return false;
    this.plates++;
    return true;
  }

  /** Drops everything at once: death, a new match, or a grenade taking over the hand. */
  stop(): void {
    if (this.busy) this.weapons.setOffhand(null, 0);
    this.state = 'idle';
    this.wanted = this.grip = this.attention = 0;
    this.look(0);
  }

  /** Per frame, before the grenades and the gun. `dt` runs on the player's own clock. */
  update(dt: number): void {
    const { input, player } = this;
    this.denied = Math.max(0, this.denied - dt * 2.5);
    this.wanted = Math.max(0, this.wanted - dt);
    if (!player.alive) {
      if (this.busy) this.stop();
      return;
    }
    if (input.pressed('armor') && this.state !== 'equip') {
      if (this.ready) this.wanted = REMEMBER;
      else { this.denied = 1; this.onCue?.('empty'); }
    }
    if (this.wanted > 0 && this.state !== 'equip' && this.ready && this.weapons.freeLeftHand(this.rig)) this.begin();
    if (this.state === 'equip') {
      if (BREAKS.some((a) => input.pressed(a)) || (this.fitted && input.held('fire'))) this.breakOff();
      else this.play(dt);
    }
    if (input.pressed('grenade') && this.busy) { this.stop(); return; }
    if (this.state === 'break') {
      this.grip = Math.max(0, this.grip - dt / 0.2);
      if (this.grip <= 0) { this.stop(); return; }
    }
    this.attention = damp(this.attention, this.state === 'equip' && this.t > 0.2 && this.t < 1.45 ? 1 : 0, 7, dt);
    if (this.busy) this.pose();
  }

  private begin(): void {
    this.motion.glide(null);
    this.state = 'equip';
    this.t = this.cue = this.wanted = 0;
    this.fitted = false;
    this.grip = 1;
  }

  private breakOff(): void {
    this.state = 'break';
    if (!this.fitted) this.onCue?.('cancel');
  }

  private play(dt: number): void {
    this.t += dt;
    for (; this.cue < ARMOR_CUES.length && this.t >= (ARMOR_CUES[this.cue] as readonly [number, ArmorCue])[0]; this.cue++) {
      this.onCue?.((ARMOR_CUES[this.cue] as readonly [number, ArmorCue])[1]);
    }
    if (!this.fitted && this.t >= PLATE_HOME_AT) {
      this.fitted = true;
      this.plates--;
      this.player.addArmor(ARMOR_PER_PLATE);
    }
    // Keep the button down and the next plate follows straight on, from the pouch.
    if (this.fitted && this.t >= CHAIN_AT && this.t < CHAIN_AT + 0.15 && this.ready && this.input.held('armor')) {
      this.begin();
      this.t = NEXT_FROM;
      this.cue = 1;
      this.motion.glide(NEXT_FROM);
    }
    if (this.t >= EQUIP_END) this.stop();
  }

  private pose(): void {
    const p = this.motion.at(this.t);
    const k = smoothstep(0, 1, this.grip);
    this.plate.visible = this.t >= PLATE_OUT_AT;
    this.plate.position.copy(p.plate.position);
    // Let go of early, it drops out of view.
    if (!this.fitted) this.plate.position.y -= (1 - this.grip) ** 2 * 0.7;
    this.plate.rotation.set(p.plate.rotation[0], p.plate.rotation[1], p.plate.rotation[2]);
    this.weapons.setOffhand(this.rig, p.away * this.grip, {
      grip: { p: [p.wrist.x, p.wrist.y, p.wrist.z], q: [p.hand.x, p.hand.y, p.hand.z, p.hand.w], e: [0, 0, 0], a: p.fingers }, elbow: p.elbow, open: 0, gun: p.gun, yields: this.state === 'break',
    });
    this.look(k);
  }

  /** The first-person layer looks down at the vest; the world follows only a little. */
  private look(k: number): void {
    const { head } = this.motion.pose;
    const eye = this.engine.viewCamera;
    eye.rotation.set(head.pitch * k, head.yaw * k, head.roll * k, 'YXZ');
    eye.position.y = head.dip * k;
    this.cameraSway.set(head.pitch, head.yaw, head.roll).multiplyScalar(WORLD_SHARE * clamp(k, 0, 1));
  }
}
