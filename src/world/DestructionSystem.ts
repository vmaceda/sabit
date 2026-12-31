import RAPIER from '@dimforge/rapier3d-compat';
import {
  BufferGeometry, Color, DynamicDrawUsage, Group, InstancedMesh, Material, Matrix4, Mesh, Quaternion, Vector3,
} from 'three';
import { PLAYER } from '../game/Match';
import type { EventBus, SurfaceKind } from '../core/EventBus';
import { Layer, groups, type Physics } from '../core/Physics';
import { clamp, rand } from '../core/math';
import { type Poly, type UVRule, polyBounds, polyCentroid, polyPoints, polyVolume, polysToGeometry, voronoi } from './Fracture';

export interface PropPart {
  poly: Poly;
  /** Voronoi pieces this part breaks into. */
  pieces: number;
  color?: [number, number, number];
}

export interface PropArchetypeDef {
  id: string;
  parts: PropPart[];
  exterior: Material;
  interior: Material;
  uv?: UVRule;
  hp: number;
  /** kg per cubic metre (tuned for feel, not realism). */
  density: number;
  surface: SurfaceKind;
  /** Enemies may use it as cover. */
  cover?: boolean;
  explosive?: { radius: number; damage: number };
  castShadow?: boolean;
  /** Drawn instead of the parts while it is whole. */
  intact?: { geometry: BufferGeometry; materials: Material[] };
}

interface Chunk {
  geometry: BufferGeometry;
  center: Vector3;
  points: Float32Array;
  half: Vector3;
  mass: number;
}

interface Archetype extends PropArchetypeDef {
  geometry: BufferGeometry;
  chunks: Chunk[];
  boxes: { center: Vector3; half: Vector3 }[];
  instances: Prop[];
  mesh: InstancedMesh | null;
}

export interface Prop {
  id: number;
  arch: Archetype;
  slot: number;
  position: Vector3;
  rotation: Quaternion;
  hp: number;
  alive: boolean;
  colliders: RAPIER.Collider[];
  /** Set when this is a body panel of a vehicle. */
  vehicle?: number;
}

interface Debris {
  mesh: Mesh;
  body: RAPIER.RigidBody;
  life: number;
  maxLife: number;
  prev: Vector3;
}

export interface Explosion {
  position: Vector3;
  radius: number;
  damage: number;
  /** Fighter who set it off. */
  by: number;
}

const HIDDEN = new Matrix4().makeScale(0, 0, 0);

/**
 * Props are drawn instanced while intact. When one breaks, its instance is hidden and the
 * matching pre-computed Voronoi chunks are spawned as Rapier dynamic bodies in the same place.
 */
export class DestructionSystem {
  readonly group = new Group();
  readonly props: Prop[] = [];
  onExplosion: ((e: Explosion) => void) | null = null;
  private readonly archetypes = new Map<string, Archetype>();
  /** Oldest first: when the cap is hit, the head is recycled. */
  private debris: Debris[] = [];
  private pendingBlasts: { at: Vector3; radius: number; delay: number; damage: number; by: number }[] = [];
  private cap = 100;

  constructor(private readonly physics: Physics, private readonly events: EventBus) {}

  define(def: PropArchetypeDef): void {
    const uv: UVRule = def.uv ?? { mode: 'metres', width: 1, height: 1 };
    const white: [number, number, number] = [1, 1, 1];
    const chunks: Chunk[] = [];
    def.parts.forEach((part, i) => {
      for (const cell of voronoi(part.poly, part.pieces, 1009 * (i + 1) + def.id.length * 31)) {
        const center = polyCentroid(cell);
        const { min, max } = polyBounds([cell]);
        chunks.push({
          geometry: polysToGeometry([cell], center, uv, [part.color ?? white]),
          center,
          points: polyPoints(cell, center),
          half: new Vector3().subVectors(max, min).multiplyScalar(0.5),
          mass: Math.max(0.4, polyVolume(cell) * def.density),
        });
      }
    });
    this.archetypes.set(def.id, {
      ...def,
      geometry: def.intact?.geometry ?? polysToGeometry(def.parts.map((p) => p.poly), new Vector3(), uv, def.parts.map((p) => p.color ?? white)),
      chunks,
      boxes: def.parts.map((p) => {
        const { min, max } = polyBounds([p.poly]);
        return { center: new Vector3().addVectors(min, max).multiplyScalar(0.5), half: new Vector3().subVectors(max, min).multiplyScalar(0.5) };
      }),
      instances: [],
      mesh: null,
    });
  }

  place(archId: string, position: Vector3, yaw = 0, rotation?: Quaternion): Prop {
    const arch = this.archetypes.get(archId);
    if (!arch) throw new Error(`Unknown destructible archetype: ${archId}`);
    const prop: Prop = {
      id: this.props.length,
      arch,
      slot: arch.instances.length,
      position: position.clone(),
      rotation: rotation?.clone() ?? new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), yaw),
      hp: arch.hp,
      alive: true,
      colliders: [],
    };
    this.props.push(prop);
    arch.instances.push(prop);
    this.addColliders(prop);
    return prop;
  }

  /** Call once after every prop is placed. */
  finalize(): void {
    for (const a of this.archetypes.values()) {
      if (a.instances.length === 0) continue;
      const mesh = new InstancedMesh(a.geometry, a.intact?.materials ?? a.exterior, a.instances.length);
      mesh.instanceMatrix.setUsage(DynamicDrawUsage);
      mesh.castShadow = a.castShadow ?? true;
      mesh.receiveShadow = true;
      a.mesh = mesh;
      for (const p of a.instances) this.showIntact(p);
      mesh.computeBoundingSphere();
      this.group.add(mesh);
    }
  }

  /** Forgets every prop, so another map can bring its own. Colliders go with the map. */
  clear(): void {
    while (this.debris.length) this.dropOldest();
    this.pendingBlasts = [];
    this.props.length = 0;
    for (const a of this.archetypes.values()) {
      a.mesh?.removeFromParent();
      a.mesh?.dispose();
      a.geometry.dispose();
      for (const c of a.chunks) c.geometry.dispose();
    }
    this.archetypes.clear();
  }

  setCap(cap: number): void {
    this.cap = cap;
    while (this.debris.length > cap) this.dropOldest();
  }

  get debrisCount(): number {
    return this.debris.length;
  }

  /** Returns true if this hit destroyed the prop. */
  damage(propId: number, amount: number, impulse: Vector3, at: Vector3, by = PLAYER): boolean {
    const p = this.props[propId];
    if (!p?.alive) return false;
    p.hp -= amount;
    if (p.hp <= 0) {
      this.shatter(p, impulse, at, by);
      return true;
    }
    this.tint(p);
    p.arch.mesh?.instanceColor && (p.arch.mesh.instanceColor.needsUpdate = true);
    return false;
  }

  /** Fire eats at whatever stands in it. Gas bottles go up. */
  scald(at: Vector3, radius: number, damage: number, by: number): void {
    for (const p of this.props) if (p.alive && (p.arch.explosive || p.arch.surface === 'wood') && p.position.distanceTo(at) < radius) this.damage(p.id, p.arch.explosive ? damage * 0.4 : damage, new Vector3(0, 1, 0), at, by);
  }

  /** Radial damage to props plus an outward shove to loose debris. */
  blast(at: Vector3, radius: number, damage: number, by = PLAYER): void {
    const d = new Vector3();
    for (const p of this.props) {
      if (!p.alive) continue;
      const dist = d.subVectors(p.position, at).length();
      if (dist > radius) continue;
      const k = 1 - dist / radius;
      if (p.arch.explosive && p.hp > 0) {
        // Chain reactions ripple outward instead of going off in one frame.
        if (dist > 0.01) this.pendingBlasts.push({ at: p.position.clone(), radius: 0.5, delay: 0.08 + dist * 0.035, damage: 999, by });
        continue;
      }
      d.normalize();
      d.y += 0.4;
      this.damage(p.id, damage * k, d.clone().multiplyScalar(12 * k + 4), at, by);
    }
    for (const b of this.debris) {
      const t = b.body.translation();
      d.set(t.x - at.x, t.y - at.y, t.z - at.z);
      const dist = d.length();
      if (dist > radius || dist < 0.01) continue;
      d.normalize();
      d.y += 0.5;
      const k = (1 - dist / radius) * 13;
      const v = b.body.linvel();
      b.body.setLinvel({ x: v.x + d.x * k, y: v.y + d.y * k, z: v.z + d.z * k }, true);
    }
  }

  fixedUpdate(dt: number): void {
    if (this.pendingBlasts.length) {
      const due = this.pendingBlasts.filter((b) => (b.delay -= dt) <= 0);
      this.pendingBlasts = this.pendingBlasts.filter((b) => b.delay > 0);
      for (const b of due) {
        for (const p of this.props) {
          if (p.alive && p.arch.explosive && p.position.distanceToSquared(b.at) < 0.25) this.damage(p.id, b.damage, new Vector3(0, 6, 0), b.at, b.by);
        }
      }
    }
    for (const d of this.debris) {
      const t = d.body.translation();
      d.prev.set(t.x, t.y, t.z);
      d.life -= dt;
    }
    while (this.debris.length > 0 && (this.debris[0] as Debris).life <= 0) this.dropOldest();
    // Lifetimes vary, so sweep the rest too.
    for (let i = this.debris.length - 1; i >= 0; i--) {
      const d = this.debris[i] as Debris;
      if (d.life <= 0 || d.prev.y < -8) {
        this.free(d);
        this.debris.splice(i, 1);
      }
    }
  }

  render(alpha: number): void {
    for (const d of this.debris) {
      const t = d.body.translation();
      d.mesh.position.set(t.x, t.y, t.z);
      if (alpha < 1) d.mesh.position.lerpVectors(d.prev, d.mesh.position, alpha);
      const q = d.body.rotation();
      d.mesh.quaternion.set(q.x, q.y, q.z, q.w);
      d.mesh.scale.setScalar(clamp(d.life / 0.8, 0.001, 1));
    }
  }

  /** Rebuild every broken prop and clear all rubble. */
  restoreAll(): void {
    while (this.debris.length) this.dropOldest();
    this.pendingBlasts = [];
    for (const p of this.props) {
      const wasAlive = p.alive;
      p.hp = p.arch.hp;
      p.alive = true;
      if (!wasAlive) this.addColliders(p);
      this.showIntact(p);
    }
  }

  private shatter(p: Prop, impulse: Vector3, at: Vector3, by: number): void {
    p.alive = false;
    for (const c of p.colliders) this.physics.removeCollider(c);
    p.colliders = [];
    const mesh = p.arch.mesh;
    if (mesh) {
      mesh.setMatrixAt(p.slot, HIDDEN);
      mesh.instanceMatrix.needsUpdate = true;
    }
    const local = new Vector3();
    const away = new Vector3();
    for (const c of p.arch.chunks) {
      local.copy(c.center).applyQuaternion(p.rotation).add(p.position);
      // Pieces near the impact inherit most of the hit; the far side mostly just falls.
      const near = clamp(1.25 - local.distanceTo(at) / 2.6, 0.15, 1);
      away.subVectors(local, at).normalize().multiplyScalar(impulse.length() * 0.35 * near);
      this.spawnChunk(p.arch, c, local, p.rotation, away.addScaledVector(impulse, near * 0.75));
    }
    this.events.emit('propBroken', { position: p.position.clone(), surface: p.arch.surface, explosive: !!p.arch.explosive });
    if (p.arch.explosive) {
      const boom: Explosion = { position: p.position.clone(), radius: p.arch.explosive.radius, damage: p.arch.explosive.damage, by };
      this.blast(boom.position, boom.radius, boom.damage * 1.5, by);
      this.onExplosion?.(boom);
    }
  }

  private spawnChunk(arch: Archetype, c: Chunk, pos: Vector3, rot: Quaternion, vel: Vector3): void {
    while (this.debris.length >= this.cap) this.dropOldest();
    const world = this.physics.world;
    const body = world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic()
        .setTranslation(pos.x, pos.y, pos.z)
        .setRotation({ x: rot.x, y: rot.y, z: rot.z, w: rot.w })
        .setLinvel(vel.x + rand(-1, 1), vel.y + rand(0, 1.6), vel.z + rand(-1, 1))
        .setAngvel({ x: rand(-6, 6), y: rand(-6, 6), z: rand(-6, 6) })
        .setAngularDamping(0.5),
    );
    const desc = RAPIER.ColliderDesc.convexHull(c.points)
      ?? RAPIER.ColliderDesc.cuboid(Math.max(0.02, c.half.x * 0.8), Math.max(0.02, c.half.y * 0.8), Math.max(0.02, c.half.z * 0.8));
    world.createCollider(
      desc.setMass(c.mass).setFriction(0.8).setRestitution(arch.surface === 'metal' ? 0.35 : 0.15)
        .setCollisionGroups(groups(Layer.DEBRIS, Layer.STATIC | Layer.PROP | Layer.DEBRIS)),
      body,
    );
    const mesh = new Mesh(c.geometry, [arch.exterior, arch.interior]);
    mesh.castShadow = arch.surface !== 'glass' && c.half.length() > 0.2;
    mesh.receiveShadow = true;
    mesh.position.copy(pos);
    mesh.quaternion.copy(rot);
    this.group.add(mesh);
    const life = rand(6, 10);
    this.debris.push({ mesh, body, life, maxLife: life, prev: pos.clone() });
  }

  /** Throws a loose piece that is not part of a prop, such as a torn body panel. */
  throwPiece(geometry: BufferGeometry, material: Material | Material[], at: Vector3, rotation: Quaternion, velocity: Vector3): void {
    while (this.debris.length >= this.cap) this.dropOldest();
    if (!geometry.boundingBox) geometry.computeBoundingBox();
    const half = geometry.boundingBox?.getSize(new Vector3()).multiplyScalar(0.42) ?? new Vector3(0.2, 0.2, 0.2);
    const { world } = this.physics;
    const body = world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic().setTranslation(at.x, at.y, at.z).setRotation(rotation).setLinvel(velocity.x, velocity.y, velocity.z)
        .setAngvel({ x: rand(-7, 7), y: rand(-5, 5), z: rand(-7, 7) }).setAngularDamping(0.4),
    );
    // Panels cross the road and the deck, but not the vehicles they came from: those would trap them.
    world.createCollider(
      RAPIER.ColliderDesc.cuboid(Math.max(half.x, 0.04), Math.max(half.y, 0.04), Math.max(half.z, 0.04)).setMass(18).setFriction(0.8).setRestitution(0.25)
        .setCollisionGroups(groups(Layer.DEBRIS, Layer.STATIC | Layer.DEBRIS)), body,
    );
    const mesh = new Mesh(geometry, material);
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.position.copy(at);
    mesh.quaternion.copy(rotation);
    this.group.add(mesh);
    const life = rand(11, 16);
    this.debris.push({ mesh, body, life, maxLife: life, prev: at.clone() });
  }

  /** Breaks everything that stands in a box. */
  crush(min: readonly number[], max: readonly number[], by = PLAYER): void {
    for (const p of [...this.props]) {
      const { x, y, z } = p.position;
      if (!p.alive || x < (min[0] as number) || x > (max[0] as number) || y < (min[1] as number) - 0.3 || y > (max[1] as number) || z < (min[2] as number) || z > (max[2] as number)) continue;
      this.damage(p.id, 1e5, new Vector3(0, -3, 0), p.position.clone().setY(y + 1), by);
    }
  }

  private dropOldest(): void {
    const d = this.debris.shift();
    if (d) this.free(d);
  }

  private free(d: Debris): void {
    this.group.remove(d.mesh);
    this.physics.world.removeRigidBody(d.body);
  }

  private addColliders(p: Prop): void {
    const v = new Vector3();
    for (const b of p.arch.boxes) {
      v.copy(b.center).applyQuaternion(p.rotation).add(p.position);
      const half = { x: Math.max(b.half.x, 0.03), y: Math.max(b.half.y, 0.03), z: Math.max(b.half.z, 0.03) };
      const c = this.physics.addStaticBox(v, half, p.arch.surface, p.rotation, Layer.PROP);
      this.physics.tags.set(c.handle, { type: 'prop', surface: p.arch.surface, propId: p.id });
      p.colliders.push(c);
    }
  }

  private showIntact(p: Prop): void {
    const mesh = p.arch.mesh;
    if (!mesh) return;
    mesh.setMatrixAt(p.slot, new Matrix4().compose(p.position, p.rotation, new Vector3(1, 1, 1)));
    mesh.instanceMatrix.needsUpdate = true;
    this.tint(p);
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }

  /** Damaged props darken as they lose integrity. */
  private tint(p: Prop): void {
    const k = 0.5 + 0.5 * clamp(p.hp / p.arch.hp, 0, 1);
    p.arch.mesh?.setColorAt(p.slot, new Color(k, k, k));
  }
}
