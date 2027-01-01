import RAPIER from '@dimforge/rapier3d-compat';
import { Vector3 } from 'three';
import type { Stuff } from '../weapons/Cover';
import type { SurfaceKind } from './EventBus';

/** Collision memberships. */
export const Layer = {
  STATIC: 1,
  PROP: 2,
  PLAYER: 4,
  BOT: 8,
  DEBRIS: 16,
  /** Invisible district limits: they stop characters but not bullets or hooks. */
  BOUNDS: 32,
} as const;

export const groups = (member: number, filter: number): number => ((member << 16) | filter) >>> 0;

export const SOLID = Layer.STATIC | Layer.PROP;

export type ColliderTag =
  | { type: 'static'; surface: SurfaceKind; stuff?: Stuff }
  | { type: 'prop'; surface: SurfaceKind; propId: number }
  | { type: 'vehicle'; surface: SurfaceKind; stuff?: Stuff; vehicleId: number }
  | { type: 'bot'; botId: number; head: boolean }
  | { type: 'player' };

export interface RayHit {
  point: Vector3;
  normal: Vector3;
  distance: number;
  handle: number;
  tag: ColliderTag;
}

const DEFAULT_TAG: ColliderTag = { type: 'static', surface: 'concrete' };

/** Something of the map that does not move, as it was put there. */
export interface StaticBox {
  stuff?: Stuff;
  collider: RAPIER.Collider;
  center: Vector3;
  half: Vector3;
  rotation: { x: number; y: number; z: number; w: number };
  surface: SurfaceKind;
  round: boolean;
}

export class Physics {
  readonly world: RAPIER.World;
  /** By the handle of its collider. */
  readonly statics = new Map<number, StaticBox>();
  readonly tags = new Map<number, ColliderTag>();
  private readonly ray = new RAPIER.Ray({ x: 0, y: 0, z: 0 }, { x: 0, y: 0, z: 1 });

  private constructor() {
    this.world = new RAPIER.World({ x: 0, y: -18, z: 0 });
  }

  static async create(): Promise<Physics> {
    await RAPIER.init();
    return new Physics();
  }

  /** Advance the simulation. `dt` is already scaled by Bullet Time, so motion stays smooth at any time scale. */
  step(dt: number): void {
    this.world.timestep = Math.max(dt, 1e-5);
    this.world.step();
  }

  addStaticBox(
    center: { x: number; y: number; z: number },
    half: { x: number; y: number; z: number },
    surface: SurfaceKind = 'concrete',
    rotation?: { x: number; y: number; z: number; w: number },
    member: number = Layer.STATIC,
  ): RAPIER.Collider {
    const desc = RAPIER.ColliderDesc.cuboid(half.x, half.y, half.z)
      .setTranslation(center.x, center.y, center.z)
      .setFriction(0.9)
      .setCollisionGroups(groups(member, 0xffff));
    if (rotation) desc.setRotation(rotation);
    const c = this.world.createCollider(desc);
    this.tags.set(c.handle, { type: 'static', surface });
    if (member === Layer.STATIC) {
      this.statics.set(c.handle, { collider: c, center: new Vector3(center.x, center.y, center.z), half: new Vector3(half.x, half.y, half.z), rotation: rotation ? { x: rotation.x, y: rotation.y, z: rotation.z, w: rotation.w } : { x: 0, y: 0, z: 0, w: 1 }, surface, round: false });
    }
    return c;
  }

  /** A pointed roof. */
  addStaticCone(x: number, y: number, z: number, radius: number, height: number, surface: SurfaceKind): RAPIER.Collider {
    return this.addRound(RAPIER.ColliderDesc.cone(height / 2, radius), x, y, z, radius, height, surface);
  }

  addStaticCylinder(x: number, y: number, z: number, radius: number, height: number, surface: SurfaceKind): RAPIER.Collider {
    return this.addRound(RAPIER.ColliderDesc.cylinder(height / 2, radius), x, y, z, radius, height, surface);
  }

  private addRound(shape: RAPIER.ColliderDesc, x: number, y: number, z: number, radius: number, height: number, surface: SurfaceKind): RAPIER.Collider {
    const c = this.world.createCollider(
      shape.setTranslation(x, y, z).setCollisionGroups(groups(Layer.STATIC, 0xffff)),
    );
    this.tags.set(c.handle, { type: 'static', surface });
    this.statics.set(c.handle, { collider: c, center: new Vector3(x, y, z), half: new Vector3(radius, height / 2, radius), rotation: { x: 0, y: 0, z: 0, w: 1 }, surface, round: true });
    return c;
  }

  /** Says what a wall is made of, where its surface does not. */
  mark(c: RAPIER.Collider, stuff: Stuff | undefined): RAPIER.Collider {
    const tag = this.tags.get(c.handle);
    const box = this.statics.get(c.handle);
    if (stuff && tag?.type === 'static') tag.stuff = stuff;
    if (stuff && box) box.stuff = stuff;
    return c;
  }

  /** Where a ray that entered a shape comes out again, or null if that is further than `reach`. */
  exit(handle: number, entry: Vector3, dir: Vector3, reach: number): { point: Vector3; normal: Vector3; depth: number } | null {
    const c = this.world.getCollider(handle);
    if (!c) return null;
    // Looking back from the far side. Every shape in the map is convex.
    const from = entry.clone().addScaledVector(dir, reach);
    const hit = c.castRayAndGetNormal(new RAPIER.Ray(from, { x: -dir.x, y: -dir.y, z: -dir.z }), reach + 0.05, true);
    if (!hit || hit.timeOfImpact <= 0) return null;
    const depth = Math.max(0, reach - hit.timeOfImpact);
    return { point: entry.clone().addScaledVector(dir, depth), normal: new Vector3(hit.normal.x, hit.normal.y, hit.normal.z), depth };
  }

  /** Takes the whole map away: ground, props and vehicles. */
  clearMap(): void {
    for (const [handle, tag] of [...this.tags]) {
      if (tag.type !== 'static' && tag.type !== 'prop' && tag.type !== 'vehicle') continue;
      const c = this.world.getCollider(handle);
      if (c) this.world.removeCollider(c, false);
      this.tags.delete(handle);
    }
    this.statics.clear();
  }

  removeCollider(c: RAPIER.Collider): void {
    this.tags.delete(c.handle);
    this.statics.delete(c.handle);
    this.world.removeCollider(c, false);
  }

  /** The engine itself, for shapes of one's own. */
  readonly rapier = RAPIER;

  raycast(origin: Vector3, dir: Vector3, maxDistance: number, mask: number, excludeHandles?: ReadonlySet<number>): RayHit | null {
    const r = this.ray;
    r.origin.x = origin.x; r.origin.y = origin.y; r.origin.z = origin.z;
    r.dir.x = dir.x; r.dir.y = dir.y; r.dir.z = dir.z;
    const predicate = excludeHandles && excludeHandles.size > 0
      ? (c: RAPIER.Collider): boolean => !excludeHandles.has(c.handle)
      : undefined;
    const hit = this.world.castRayAndGetNormal(
      r, maxDistance, true, undefined, groups(0xffff, mask), undefined, undefined, predicate,
    );
    if (!hit) return null;
    const d = hit.timeOfImpact;
    return {
      point: new Vector3(origin.x + dir.x * d, origin.y + dir.y * d, origin.z + dir.z * d),
      normal: new Vector3(hit.normal.x, hit.normal.y, hit.normal.z),
      distance: d,
      handle: hit.collider.handle,
      tag: this.tags.get(hit.collider.handle) ?? DEFAULT_TAG,
    };
  }

  /** What a downward ray finds, or null within `reach`. */
  groundBelow(x: number, y: number, z: number, reach: number): { point: Vector3; surface: SurfaceKind } | null {
    const hit = this.raycast(new Vector3(x, y, z), new Vector3(0, -1, 0), reach, SOLID);
    return hit && { point: hit.point, surface: 'surface' in hit.tag ? hit.tag.surface : 'concrete' };
  }

  /** True when nothing solid lies between the two points. */
  lineOfSight(a: Vector3, b: Vector3, mask: number = SOLID): boolean {
    const dir = new Vector3().subVectors(b, a);
    const len = dir.length();
    if (len < 0.01) return true;
    dir.divideScalar(len);
    const r = this.ray;
    r.origin.x = a.x; r.origin.y = a.y; r.origin.z = a.z;
    r.dir.x = dir.x; r.dir.y = dir.y; r.dir.z = dir.z;
    return this.world.castRay(r, len - 0.05, true, undefined, groups(0xffff, mask)) === null;
  }
}

/** Capsule character driven by Rapier's kinematic controller: we own the velocity, Rapier resolves contact. */
export class CharacterBody {
  readonly body: RAPIER.RigidBody;
  readonly collider: RAPIER.Collider;
  readonly controller: RAPIER.KinematicCharacterController;
  grounded = false;
  collided = false;
  private readonly filter: number;
  private halfHeight: number;

  constructor(
    private readonly physics: Physics,
    readonly radius: number,
    readonly height: number,
    member: number,
    collideWith: number,
  ) {
    this.halfHeight = height / 2 - radius;
    this.body = physics.world.createRigidBody(RAPIER.RigidBodyDesc.kinematicPositionBased());
    this.collider = physics.world.createCollider(
      RAPIER.ColliderDesc.capsule(this.halfHeight, radius).setCollisionGroups(groups(member, 0xffff & ~Layer.DEBRIS)),
      this.body,
    );
    this.controller = physics.world.createCharacterController(0.02);
    this.controller.enableAutostep(0.55, 0.2, false);
    this.controller.enableSnapToGround(0.3);
    this.controller.setMaxSlopeClimbAngle((50 * Math.PI) / 180);
    this.controller.setSlideEnabled(true);
    this.filter = groups(member, collideWith);
  }

  setSnap(enabled: boolean): void {
    if (enabled) this.controller.enableSnapToGround(0.3);
    else this.controller.disableSnapToGround();
  }

  /** Teleport so that the feet rest at `feet`. */
  teleport(feet: Vector3): void {
    this.body.setTranslation({ x: feet.x, y: feet.y + this.height / 2, z: feet.z }, true);
    this.body.setNextKinematicTranslation({ x: feet.x, y: feet.y + this.height / 2, z: feet.z });
  }

  /**
   * Moves by `velocity * dt`, writes the new feet position to `feet`, and folds
   * whatever the world blocked back into `velocity`.
   */
  move(feet: Vector3, velocity: Vector3, dt: number): void {
    if (dt <= 0) return;
    const want = { x: velocity.x * dt, y: velocity.y * dt, z: velocity.z * dt };
    // Keep the collider where our authoritative position says it is.
    this.collider.setTranslation({ x: feet.x, y: feet.y + this.height / 2, z: feet.z });
    this.controller.computeColliderMovement(this.collider, want, undefined, this.filter);
    const m = this.controller.computedMovement();
    this.grounded = this.controller.computedGrounded();
    this.collided = this.controller.numComputedCollisions() > 0;
    feet.x += m.x; feet.y += m.y; feet.z += m.z;
    if (this.collided) {
      let hitWall = false;
      const nCol = this.controller.numComputedCollisions();
      for (let i = 0; i < nCol; i++) {
        const col = this.controller.computedCollision(i);
        if (col && col.normal1.y < 0.5) { hitWall = true; break; }
      }
      const speed = velocity.length();
      if (hitWall) {
        velocity.x = m.x / dt;
        velocity.z = m.z / dt;
      }
      const vy = m.y / dt;
      // Only accept a vertical change that reduces motion; autostep lifts must not launch the character.
      if (Math.abs(vy) < Math.abs(velocity.y)) velocity.y = vy;
      const now = velocity.length();
      if (now > speed && now > 1e-6) velocity.multiplyScalar(speed / now);
    }
    this.body.setNextKinematicTranslation({ x: feet.x, y: feet.y + this.height / 2, z: feet.z });
  }

  dispose(): void {
    this.physics.tags.delete(this.collider.handle);
    this.physics.world.removeCharacterController(this.controller);
    this.physics.world.removeRigidBody(this.body);
  }
}
