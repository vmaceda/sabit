import { AdditiveBlending, BoxGeometry, CapsuleGeometry, Color, CylinderGeometry, DoubleSide, Group, Mesh, MeshBasicMaterial, MeshStandardMaterial, RingGeometry, Vector3 } from 'three';
import { type Physics, SOLID } from '../core/Physics';

export type PickupKind = 'health' | 'mega' | 'ammo';

export const PICKUP_COLOR: Record<PickupKind, string> = { health: '#4dff8a', mega: '#ffb02e', ammo: '#56c8ff' };

interface Pickup {
  kind: PickupKind;
  node: Group;
  pos: Vector3;
  life: number;
  vy: number;
  floor: number;
}

export class Pickups {
  readonly group = new Group();
  readonly material = new MeshStandardMaterial({ color: '#20262b', roughness: 0.4, metalness: 0.6 });
  private items: Pickup[] = [];
  private readonly glow: Record<PickupKind, MeshBasicMaterial>;

  constructor(private readonly physics: Physics) {
    const g = (k: PickupKind): MeshBasicMaterial => new MeshBasicMaterial({ color: new Color(PICKUP_COLOR[k]).multiplyScalar(2.4) });
    this.glow = { health: g('health'), mega: g('mega'), ammo: g('ammo') };
  }

  drop(kind: PickupKind, at: Vector3): void {
    if (this.items.length > 14) this.remove(this.items[0] as Pickup);
    const node = new Group();
    const glow = this.glow[kind];
    if (kind === 'ammo') {
      node.add(new Mesh(new BoxGeometry(0.46, 0.26, 0.28), this.material));
      for (let i = -1; i <= 1; i++) {
        const round = new Mesh(new CapsuleGeometry(0.035, 0.16, 4, 10), glow);
        round.position.set(i * 0.12, 0.2, 0);
        node.add(round);
      }
    } else {
      const s = kind === 'mega' ? 1.4 : 1;
      node.add(new Mesh(new CylinderGeometry(0.27 * s, 0.27 * s, 0.1 * s, 6).rotateX(Math.PI / 2), this.material));
      node.add(new Mesh(new BoxGeometry(0.3 * s, 0.1 * s, 0.14 * s), glow), new Mesh(new BoxGeometry(0.1 * s, 0.3 * s, 0.14 * s), glow));
    }
    const ring = new Mesh(new RingGeometry(0.42, 0.47, 40), new MeshBasicMaterial({ color: glow.color, transparent: true, blending: AdditiveBlending, depthWrite: false, side: DoubleSide }));
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = -0.5;
    node.add(ring);
    node.position.copy(at);
    this.group.add(node);
    const hit = this.physics.raycast(at, new Vector3(0, -1, 0), 80, SOLID);
    this.items.push({ kind, node, pos: at.clone(), life: 28, vy: 3, floor: hit ? hit.point.y + 0.6 : 0.6 });
  }

  update(dt: number, player: Vector3, collect: (kind: PickupKind, at: Vector3) => boolean): void {
    const t = performance.now() / 1000;
    for (const p of [...this.items]) {
      p.life -= dt;
      p.vy -= 12 * dt;
      p.pos.y += p.vy * dt;
      if (p.pos.y < p.floor) { p.pos.y = p.floor; p.vy = 0; }
      const to = new Vector3(player.x - p.pos.x, player.y + 0.9 - p.pos.y, player.z - p.pos.z);
      const d = to.length();
      // Generous magnet radius: nobody should have to stop mid-swing for a drop.
      if (d < 6) p.pos.addScaledVector(to, Math.min(1, ((7 - d) * 2.4 * dt) / Math.max(d, 0.3)));
      p.node.position.copy(p.pos);
      p.node.position.y += Math.sin(t * 2.4 + p.life) * 0.06;
      p.node.rotation.y = t * 1.7;
      p.node.visible = p.life > 5 || Math.sin(p.life * 14) > -0.3;
      if (p.life <= 0 || (d < 1.7 && collect(p.kind, p.pos))) this.remove(p);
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
