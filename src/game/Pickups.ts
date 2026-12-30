import { AdditiveBlending, BoxGeometry, type BufferGeometry, CapsuleGeometry, Color, CylinderGeometry, DoubleSide, ExtrudeGeometry, Group, Mesh, MeshBasicMaterial, MeshStandardMaterial, RingGeometry, Shape, Vector3 } from 'three';
import { type Physics, SOLID } from '../core/Physics';
import { GRENADE_KINDS, type GrenadeKind, buildGrenade } from '../fx/BlastAssets';

/** Each grenade is its own kind, so the drop shows what you will get. */
export type PickupKind = 'health' | 'mega' | 'ammo' | 'armor' | GrenadeKind;

const KINDS: PickupKind[] = ['health', 'mega', 'ammo', 'armor', ...GRENADE_KINDS];
export const PICKUP_COLOR: Record<PickupKind, string> = {
  health: '#4dff8a', mega: '#ffb02e', ammo: '#56c8ff', armor: '#a78bff', sabog: '#ff6b3d', usok: '#ff6b3d', kidlat: '#ff6b3d',
};

export const isGrenade = (k: PickupKind): k is GrenadeKind => (GRENADE_KINDS as readonly PickupKind[]).includes(k);

interface Pickup {
  kind: PickupKind;
  node: Group;
  pos: Vector3;
  life: number;
  vy: number;
  floor: number;
}

/** Outline of a chest plate: cut shoulders, tapered waist. */
function plate(w: number, h: number): Shape {
  const s = new Shape();
  s.moveTo(-w * 0.55, h);
  s.lineTo(w * 0.55, h);
  s.lineTo(w, h * 0.5);
  s.lineTo(w * 0.9, -h * 0.75);
  s.lineTo(w * 0.6, -h);
  s.lineTo(-w * 0.6, -h);
  s.lineTo(-w * 0.9, -h * 0.75);
  s.lineTo(-w, h * 0.5);
  s.closePath();
  return s;
}

export class Pickups {
  readonly group = new Group();
  readonly material = new MeshStandardMaterial({ color: '#20262b', roughness: 0.4, metalness: 0.6 });
  private items: Pickup[] = [];
  /** One finished model of each kind, cloned for every drop. */
  private readonly models = new Map<PickupKind, Group>();

  constructor(private readonly physics: Physics) {
    const ring = new RingGeometry(0.42, 0.47, 40).rotateX(-Math.PI / 2).translate(0, -0.5, 0);
    for (const k of KINDS) {
      const base = new Color(PICKUP_COLOR[k]);
      // The plate is a large lit area, and would bleach at the strength the small lights need.
      const color = base.clone().multiplyScalar(k === 'armor' ? 1.1 : 2.4);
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
      const cut = (w: number, h: number, depth: number): BufferGeometry =>
        new ExtrudeGeometry(plate(w, h), { depth, bevelEnabled: true, bevelSize: 0.015, bevelThickness: 0.015, bevelSegments: 2 }).translate(0, 0, -depth / 2);
      add(cut(0.23, 0.28, 0.07), this.material);
      // A lit chest plate, split down the middle and across the belly.
      add(cut(0.165, 0.21, 0.11), glow);
      add(new BoxGeometry(0.03, 0.46, 0.17), this.material);
      add(new BoxGeometry(0.36, 0.03, 0.17).translate(0, -0.06, 0), this.material);
      for (const s of [-1, 1]) add(new BoxGeometry(0.09, 0.2, 0.05).translate(s * 0.15, 0.3, 0), this.material);
    } else {
      const s = kind === 'mega' ? 1.4 : 1;
      add(new CylinderGeometry(0.27 * s, 0.27 * s, 0.1 * s, 6).rotateX(Math.PI / 2), this.material);
      add(new BoxGeometry(0.3 * s, 0.1 * s, 0.14 * s), glow);
      add(new BoxGeometry(0.1 * s, 0.3 * s, 0.14 * s), glow);
    }
    return node;
  }

  drop(kind: PickupKind, at: Vector3): void {
    if (this.items.length > 14) this.remove(this.items[0] as Pickup);
    const node = (this.models.get(kind) as Group).clone();
    node.position.copy(at);
    this.group.add(node);
    const hit = this.physics.raycast(at, new Vector3(0, -1, 0), 80, SOLID);
    this.items.push({ kind, node, pos: at.clone(), life: 28, vy: 3, floor: hit ? hit.point.y + 0.6 : 0.6 });
  }

  /** `wanted` says whether the player has room for it; what is not wanted stays on the ground. */
  update(dt: number, player: Vector3, wanted: (kind: PickupKind) => boolean, collect: (kind: PickupKind, at: Vector3) => void): void {
    const t = performance.now() / 1000;
    for (const p of [...this.items]) {
      p.life -= dt;
      p.vy -= 12 * dt;
      p.pos.y += p.vy * dt;
      if (p.pos.y < p.floor) { p.pos.y = p.floor; p.vy = 0; }
      const to = new Vector3(player.x - p.pos.x, player.y + 0.9 - p.pos.y, player.z - p.pos.z);
      const d = to.length();
      const near = d < 6 && wanted(p.kind);
      // Generous magnet radius: nobody should have to stop mid-swing for a drop.
      if (near) p.pos.addScaledVector(to, Math.min(1, ((7 - d) * 2.4 * dt) / Math.max(d, 0.3)));
      p.node.position.copy(p.pos);
      p.node.position.y += Math.sin(t * 2.4 + p.life) * 0.06;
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
