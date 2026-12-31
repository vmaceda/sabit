import { AdditiveBlending, BoxGeometry, type BufferGeometry, CapsuleGeometry, Color, CylinderGeometry, DoubleSide, Group, Mesh, MeshBasicMaterial, MeshStandardMaterial, RingGeometry, Vector3 } from 'three';
import type { SurfaceKind } from '../core/EventBus';
import type { Physics } from '../core/Physics';
import { GRENADE_KINDS, type GrenadeKind, buildGrenade, buildPlate } from '../fx/BlastAssets';

/** Each grenade is its own kind, so the drop shows what you will get. */
export type PickupKind = 'health' | 'mega' | 'ammo' | 'armor' | GrenadeKind;

const KINDS: PickupKind[] = ['health', 'mega', 'ammo', 'armor', ...GRENADE_KINDS];
export const PICKUP_COLOR: Record<PickupKind, string> = {
  health: '#4dff8a', mega: '#ffb02e', ammo: '#56c8ff', armor: '#d8d3c4', sabog: '#ff6b3d', usok: '#ff6b3d', kidlat: '#ff6b3d',
};

export const isGrenade = (k: PickupKind): k is GrenadeKind => (GRENADE_KINDS as readonly PickupKind[]).includes(k);

interface Pickup {
  kind: PickupKind;
  node: Group;
  pos: Vector3;
  life: number;
  vy: number;
  /** Height of the middle while touching the ground, and while hovering over it. */
  rest: number;
  floor: number;
  surface: SurfaceKind;
  /** Times it has hit the ground; after the last one it lifts off and hovers. */
  hits: number;
}

const GRAVITY = 12;
const BOX_BOUNCES = [0.3, 0.1] as const;
/** Half height of each drop, and the seconds between its bounces. The recordings of armor and ammo follow the same times. */
const LANDING: Record<PickupKind, { half: number; bounces: readonly [number, number] }> = {
  health: { half: 0.24, bounces: BOX_BOUNCES }, mega: { half: 0.34, bounces: BOX_BOUNCES }, ammo: { half: 0.13, bounces: BOX_BOUNCES }, armor: { half: 0.32, bounces: [0.35, 0.12] },
  sabog: { half: 0.24, bounces: [0.32, 0.14] }, usok: { half: 0.3, bounces: [0.32, 0.14] }, kidlat: { half: 0.3, bounces: [0.32, 0.14] },
};
/** Speed it lifts off with after the last bounce. */
const LIFT = 2.6;

export class Pickups {
  /** A drop hit the ground, for the first time (0) or on a bounce. */
  onLand: ((kind: PickupKind, at: Vector3, surface: SurfaceKind, bounce: number) => void) | null = null;
  readonly group = new Group();
  readonly material = new MeshStandardMaterial({ color: '#20262b', roughness: 0.4, metalness: 0.6 });
  private items: Pickup[] = [];
  /** One finished model of each kind, cloned for every drop. */
  private readonly models = new Map<PickupKind, Group>();

  constructor(private readonly physics: Physics) {
    const ring = new RingGeometry(0.42, 0.47, 40).rotateX(-Math.PI / 2).translate(0, -0.5, 0);
    for (const k of KINDS) {
      const base = new Color(PICKUP_COLOR[k]);
      const color = base.clone().multiplyScalar(2.4);
      const model = this.model(k, new MeshBasicMaterial({ color }));
      model.add(new Mesh(ring, new MeshBasicMaterial({ color: base, transparent: true, blending: AdditiveBlending, depthWrite: false, side: DoubleSide })));
      this.models.set(k, model);
    }
  }

  private model(kind: PickupKind, glow: MeshBasicMaterial): Group {
    const node = new Group();
    const add = (g: BufferGeometry, m: MeshBasicMaterial | MeshStandardMaterial): void => { node.add(new Mesh(g, m)); };
    if (isGrenade(kind)) {
      const g = buildGrenade(kind, 'world').root;
      // Bigger than in the hand, or it would be lost on the street.
      g.scale.setScalar(5);
      g.position.set(0, 0, 0);
      g.rotation.z = 0.3;
      node.add(g);
    } else if (kind === 'ammo') {
      add(new BoxGeometry(0.46, 0.26, 0.28), this.material);
      for (let i = -1; i <= 1; i++) add(new CapsuleGeometry(0.035, 0.16, 4, 10).translate(i * 0.12, 0.2, 0), glow);
    } else if (kind === 'armor') {
      const p = buildPlate('world');
      // About twice life size, like the other drops, and leaning back a little.
      p.scale.setScalar(2);
      p.rotation.x = -0.16;
      // A strip of reflective tape on the front, so it can be found on a dark street.
      p.add(new Mesh(new BoxGeometry(0.1, 0.011, 0.008).translate(0, 0.068, 0.0078), new MeshBasicMaterial({ color: new Color(PICKUP_COLOR.armor).multiplyScalar(1.5) })));
      node.add(p);
    } else {
      const s = kind === 'mega' ? 1.4 : 1;
      add(new CylinderGeometry(0.27 * s, 0.27 * s, 0.1 * s, 6).rotateX(Math.PI / 2), this.material);
      add(new BoxGeometry(0.3 * s, 0.1 * s, 0.14 * s), glow);
      add(new BoxGeometry(0.1 * s, 0.3 * s, 0.14 * s), glow);
    }
    return node;
  }

  drop(kind: PickupKind, at: Vector3): PickupKind {
    if (this.items.length > 14) this.remove(this.items[0] as Pickup);
    const node = (this.models.get(kind) as Group).clone();
    node.position.copy(at);
    this.group.add(node);
    const hit = this.physics.groundBelow(at.x, at.y, at.z, 80);
    this.items.push({ kind, node, pos: at.clone(), life: 28, vy: 3, rest: (hit?.point.y ?? 0) + LANDING[kind].half, floor: (hit?.point.y ?? 0) + 0.6, surface: hit?.surface ?? 'concrete', hits: 0 });
    return kind;
  }

  /** `wanted` says whether the player has room for it; what is not wanted stays on the ground. */
  update(dt: number, player: Vector3, wanted: (kind: PickupKind) => boolean, collect: (kind: PickupKind, at: Vector3) => void): void {
    const t = performance.now() / 1000;
    for (const p of [...this.items]) {
      p.life -= dt;
      p.vy -= GRAVITY * dt;
      p.pos.y += p.vy * dt;
      const hovering = p.hits > 2;
      if (hovering && p.vy < 0 && p.pos.y < p.floor) {
        p.pos.y = p.floor;
        p.vy = 0;
      } else if (!hovering && p.pos.y < p.rest) {
        p.pos.y = p.rest;
        const gap = LANDING[p.kind].bounces[p.hits];
        p.vy = gap ? (GRAVITY * gap) / 2 : LIFT;
        this.onLand?.(p.kind, p.pos.clone().setY(p.rest - LANDING[p.kind].half), p.surface, p.hits);
        p.hits++;
      }
      const to = new Vector3(player.x - p.pos.x, player.y + 0.9 - p.pos.y, player.z - p.pos.z);
      const d = to.length();
      const near = d < 6 && wanted(p.kind);
      // Generous magnet radius: nobody should have to stop mid-swing for a drop.
      if (near) p.pos.addScaledVector(to, Math.min(1, ((7 - d) * 2.4 * dt) / Math.max(d, 0.3)));
      p.node.position.copy(p.pos);
      if (p.hits > 2) p.node.position.y += Math.sin(t * 2.4 + p.life) * 0.06;
      p.node.rotation.y = t * 1.7;
      p.node.visible = p.life > 5 || Math.sin(p.life * 14) > -0.3;
      if (near && d < 1.7) { collect(p.kind, p.pos); this.remove(p); } else if (p.life <= 0) this.remove(p);
    }
  }

  clear(): void {
    for (const p of [...this.items]) this.remove(p);
  }

  private remove(p: Pickup): void {
    this.group.remove(p.node);
    this.items = this.items.filter((x) => x !== p);
  }
}
