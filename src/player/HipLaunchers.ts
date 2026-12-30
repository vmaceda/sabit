import { type Object3D, Vector3 } from 'three';
import type { Engine } from '../core/Engine';
import { damp } from '../core/math';
import { LAUNCHER_MUZZLE, buildLauncher } from '../fx/BlastAssets';
import type { ZipLineSystem } from './ZipLineSystem';

/** Where a launcher sits at the lower corner of the view while its hook is out, for the right side. */
const OUT = new Vector3(0.42, -0.262, -0.4);
/** Tucked away at the hip, below the view. */
const AWAY = new Vector3(0.36, -0.5, -0.26);

interface Launcher { side: 1 | -1; root: Object3D; raised: number; kick: number }

/** The two gas launchers on the harness, as the player sees them: they swing up while a line is out. */
export class HipLaunchers {
  private readonly pair: [Launcher, Launcher];

  constructor(private readonly engine: Engine, private readonly zip: ZipLineSystem) {
    const make = (side: 1 | -1): Launcher => {
      const root = buildLauncher(side < 0 ? 'left' : 'right', 'view');
      root.visible = false;
      engine.viewScene.add(root);
      return { side, root, raised: 0, kick: 0 };
    };
    this.pair = [make(-1), make(1)];
    zip.muzzle = (i, out) => this.muzzle(this.pair[i], out);
  }

  /** `hidden` 0..1 lowers them, for aiming down sights. */
  update(dt: number, hidden: number): void {
    this.pair.forEach((l, i) => {
      const hook = this.zip.hooks[i as 0 | 1];
      const out = hook.state !== 'idle' && hidden < 0.5;
      if (hook.state === 'flying' && l.raised < 0.3) l.kick = 1;
      l.raised = damp(l.raised, out ? 1 : 0, out ? 26 : 9, dt);
      l.kick = damp(l.kick, 0, 11, dt);
      l.root.visible = l.raised > 0.02;
      if (!l.root.visible) return;
      l.root.position.lerpVectors(AWAY, OUT, l.raised);
      l.root.position.x *= l.side;
      l.root.position.z += l.kick * 0.07;
      l.root.rotation.set(0.1 + l.kick * 0.16 - (1 - l.raised) * 0.5, l.side * 0.1, l.side * -0.18);
    });
  }

  /** The muzzle in the world. The view has a lens of its own, so the point is moved to where that shows it. */
  private muzzle(l: Launcher, out: Vector3): Vector3 {
    const { camera, viewCamera } = this.engine;
    l.root.updateMatrixWorld();
    l.root.localToWorld(out.set(0, 0, -LAUNCHER_MUZZLE));
    const k = Math.tan((camera.fov * Math.PI) / 360) / Math.tan((viewCamera.fov * Math.PI) / 360);
    out.x *= k;
    out.y *= k;
    return camera.localToWorld(out);
  }
}
