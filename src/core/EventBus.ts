import type { Vector3 } from 'three';
import type { WeaponId } from '../weapons/WeaponDefs';
import type { PickupKind } from '../game/Pickups';
import type { GameMode } from '../ui/PauseMenu';
import type { BotKind } from '../ai/BotManager';

export type SurfaceKind = 'concrete' | 'metal' | 'glass' | 'wood' | 'asphalt';

export interface KillInfo {
  kind: BotKind;
  position: Vector3;
  headshot: boolean;
  weapon: WeaponId | 'melee' | 'explosion' | 'shark' | 'flood';
  /** Projectile penetrated destructible cover, or the kill came from an exploding prop. */
  throughCover: boolean;
}

export interface GameEvents {
  matchStart: { mode: GameMode };
  waveStart: { wave: number };
  waveClear: { wave: number };
  botDamaged: { position: Vector3; amount: number; headshot: boolean; killed: boolean };
  botKilled: KillInfo;
  botAlert: { reason: 'spot' | 'rocket' | 'flee' | 'suppress' | 'hit' | 'kill' | 'taunt'; kind: BotKind; position: Vector3 };
  playerDamaged: { amount: number; from: Vector3; health: number };
  armorHit: { amount: number; broken: boolean };
  playerDied: { killer: string };
  lowHealth: Record<string, never>;
  weaponFired: { weapon: WeaponId };
  hookLatched: { side: 'left' | 'right'; position: Vector3; surface: SurfaceKind };
  focus: { active: boolean };
  taunt: { line: string };
  propBroken: { position: Vector3; surface: SurfaceKind; explosive: boolean };
  pickup: { kind: PickupKind };
  medal: { id: string; name: string; detail: string };
  announce: { text: string; big?: boolean };
}

type Handler<T> = (payload: T) => void;

export class EventBus {
  private readonly map = new Map<keyof GameEvents, Handler<never>[]>();

  on<K extends keyof GameEvents>(type: K, handler: Handler<GameEvents[K]>): void {
    const list = this.map.get(type) ?? [];
    list.push(handler as Handler<never>);
    this.map.set(type, list);
  }

  emit<K extends keyof GameEvents>(type: K, payload: GameEvents[K]): void {
    for (const h of this.map.get(type) ?? []) (h as Handler<GameEvents[K]>)(payload);
  }
}
