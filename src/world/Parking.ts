import { Group, type Quaternion, Vector3 } from 'three';
import type { Physics } from '../core/Physics';
import { Batcher } from './Batcher';
import type { DestructionSystem } from './DestructionSystem';
import { type JeepneyStyle, buildJeepney } from './Jeepney';
import type { District } from './ManilaDistrictBuilder';
import type { MaterialLibrary } from './MaterialLibrary';
import { type TricycleStyle, buildTricycle } from './Tricycle';
import type { Wreck } from '../fx/BlastAssets';
import type { VehicleSpec } from './VehicleSystem';
import type { ModelVehicle } from './stages/Kit';

/** Parks vehicles that can be blown up, on any map. */
export class Parking {
  private jeepneys = 0;

  constructor(
    private readonly physics: Physics,
    private readonly destruction: DestructionSystem,
    private readonly mats: MaterialLibrary,
    private readonly group: Group,
    private readonly vehicles: VehicleSpec[],
    private readonly trims: District['trims'],
    private readonly block: (centre: Vector3, w: number, d: number, turn: Quaternion) => void,
  ) {}

  jeepney(x: number, y: number, z: number, yaw: number, style: JeepneyStyle): void {
    // A batch of its own, so a jeepney behind the camera costs nothing.
    const batch = new Batcher();
    const frame = new Batcher();
    frame.setFrame(x, y, z, yaw);
    const intact = new Group();
    const colliders: VehicleSpec['colliders'] = [];
    const first = this.destruction.props.length;
    buildJeepney({
      batch, group: intact, destruction: this.destruction, mats: this.mats,
      solid: (cx, cy, cz, w, h, d) => { colliders.push(this.solid(frame, cx, cy, cz, w, h, d)); },
    }, this.jeepneys++, style, x, y, z, yaw);
    this.park(batch, intact, { kind: 'jeepney', origin: new Vector3(x, y, z), yaw, intact, colliders, panels: this.destruction.props.slice(first).map((p) => p.id) });
  }

  tricycle(x: number, y: number, z: number, yaw: number, style: TricycleStyle): void {
    const batch = new Batcher();
    const frame = new Batcher();
    frame.setFrame(x, y, z, yaw);
    const colliders = [this.solid(frame, 0.35, 0.95, 0, 1.9, 1.9, 1.9)];
    const intact = new Group();
    intact.add(buildTricycle(batch, style, x, y, z, yaw));
    this.park(batch, intact, { kind: 'tricycle', origin: new Vector3(x, y, z), yaw, intact, colliders, panels: [] });
  }

  /** A vehicle from the location's own models. */
  model(kind: ModelVehicle, x: number, y: number, z: number, yaw: number, body: Group, [w, h, d]: readonly [number, number, number], remains: Wreck | null): void {
    const frame = new Batcher();
    frame.setFrame(x, y, z, yaw);
    body.position.set(x, y, z);
    body.rotation.y = yaw;
    const intact = new Group();
    intact.add(body);
    this.group.add(intact);
    this.vehicles.push({ kind, origin: new Vector3(x, y, z), yaw, intact, colliders: [this.solid(frame, 0, h / 2, 0, w, h, d)], panels: [], remains });
  }

  private solid(frame: Batcher, x: number, y: number, z: number, w: number, h: number, d: number): VehicleSpec['colliders'][number] {
    const c = new Vector3(x, y, z).applyMatrix4(frame.frame);
    if (c.y - h / 2 < 1.7 && c.y + h / 2 > 0.5) this.block(c, w, d, frame.frameQuat);
    return this.physics.addStaticBox(c, { x: w / 2, y: h / 2, z: d / 2 }, 'metal', frame.frameQuat);
  }

  /** Adds a finished vehicle and registers its small trim for distance hiding. */
  private park(batch: Batcher, intact: Group, spec: VehicleSpec): void {
    const model = batch.build(this.mats.table());
    intact.add(...model.children);
    this.group.add(intact);
    this.vehicles.push(spec);
    this.trims.push({ center: new Vector3(spec.origin.x, 1.5, spec.origin.z), meshes: intact.children.filter((m) => m.userData.detail === true) });
  }
}
