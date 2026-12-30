import {
  BufferAttribute, BufferGeometry, CatmullRomCurve3, Color, ConeGeometry, CylinderGeometry, Euler, Group, Matrix4, Mesh,
  MeshBasicMaterial, MeshStandardMaterial, type Object3D, PlaneGeometry, PointLight, Quaternion, TubeGeometry, Vector3,
} from 'three';
import type { SurfaceKind } from '../core/EventBus';
import { Layer, type Physics } from '../core/Physics';
import { mulberry32 } from '../core/math';
import { blastAssets } from '../fx/BlastAssets';
import { Batcher, normalizeGeometry } from './Batcher';
import type { DestructionSystem, Prop } from './DestructionSystem';
import { boxPoly, cylinderPoly, prismPoly } from './Fracture';
import { type JeepneyStyle, buildJeepney } from './Jeepney';
import type { MaterialLibrary } from './MaterialLibrary';
import { NavGrid } from './NavGrid';
import type { VehicleSpec } from './VehicleSystem';
import { type SignStyle, signTexture } from './Textures';
import { type TricycleStyle, buildTricycle } from './Tricycle';

export const DECK_Y = 12;
const DISTRICT = 80;

export interface District {
  group: Group;
  nav: NavGrid;
  playerSpawns: { position: Vector3; yaw: number }[];
  streetSpawns: Vector3[];
  /** Elevated positions for marksmen. */
  perches: Vector3[];
  skySpawns: Vector3[];
  coverProps: Prop[];
  /** Small vehicle trim, hidden beyond the distance where it would still be a pixel wide. */
  trims: { center: Vector3; meshes: Object3D[] }[];
  /** Everything that can be blown up as a whole. */
  vehicles: VehicleSpec[];
  /** Camera path for the title screen. */
  flyover: CatmullRomCurve3;
}

interface TowerSpec {
  x: number;
  z: number;
  w: number;
  d: number;
  h: number;
  facade: number;
  tint: string;
  trim: string;
}

const PAINT = {
  yellow: '#f2b51f', red: '#c9281f', blue: '#1f5fb0', green: '#1f8a55', cream: '#efe4c8', orange: '#e8711a',
  teal: '#22a3a0', pink: '#df4f86', chrome: '#d8dcdf', dark: '#23272b', bamboo: '#c9a15a', tarp: '#2f6ab8',
};

export class ManilaDistrictBuilder {
  private b = new Batcher();
  private readonly vehicles: VehicleSpec[] = [];
  private readonly rnd = mulberry32(1898);
  private readonly group = new Group();
  private readonly nav = new NavGrid();
  private readonly perches: Vector3[] = [];
  private readonly coverProps: Prop[] = [];
  private signCount = 0;

  constructor(
    private readonly physics: Physics,
    private readonly destruction: DestructionSystem,
    private readonly mats: MaterialLibrary,
  ) {}

  build(): District {
    this.defineProps();
    this.ground();
    this.viaduct();
    this.towers();
    this.streets();
    this.overhead();
    this.boundary();
    this.neonLights();
    this.group.add(this.b.build(this.mats.table()));
    this.destruction.finalize();
    this.group.add(this.destruction.group);

    return {
      group: this.group,
      nav: this.nav,
      playerSpawns: [
        { position: new Vector3(-9, DECK_Y + 1.1, 7.3), yaw: -Math.PI / 2 },
        { position: new Vector3(-24, 14.2, -34), yaw: Math.PI },
        { position: new Vector3(24, 11.2, 30), yaw: 0 },
        { position: new Vector3(4, 0.2, 66), yaw: 0 },
        { position: new Vector3(-4, 0.2, -66), yaw: Math.PI },
      ],
      streetSpawns: [
        [-74, 9], [-74, -9], [74, 9], [74, -9], [0, 74], [0, -74], [-38, -16], [38, -16], [-36, 18], [36, 14], [7, 40], [-7, -44], [70, 66], [-70, 68],
      ].map(([x, z]) => new Vector3(x, 0.2, z)),
      perches: this.perches,
      skySpawns: [
        new Vector3(-60, 48, -40), new Vector3(60, 44, 50), new Vector3(-50, 34, 60), new Vector3(20, 30, -60), new Vector3(0, 40, 0), new Vector3(70, 30, 0),
      ],
      coverProps: this.coverProps,
      trims: this.trims,
      vehicles: this.vehicles,
      flyover: new CatmullRomCurve3([
        new Vector3(-66, 20, 4), new Vector3(-22, 23, 13), new Vector3(16, 19, 14), new Vector3(33, 25, 6), new Vector3(11, 30, -16),
        new Vector3(-8, 21, -40), new Vector3(-30, 26, -14), new Vector3(-62, 24, -12),
      ], true, 'centripetal'),
    };
  }

  // ------------------------------------------------------------------ helpers

  /** Box with an optional collider, in the batcher's current frame. */
  private box(
    mat: string, x: number, y: number, z: number, w: number, h: number, d: number, color: string,
    opts: { solid?: SurfaceKind; rot?: Euler; uv?: Vector3 } = {},
  ): void {
    this.b.box(mat, x, y, z, w, h, d, color, opts.rot, opts.uv);
    if (opts.solid) this.solid(x, y, z, w, h, d, opts.solid, opts.rot);
  }

  private solid(x: number, y: number, z: number, w: number, h: number, d: number, surface: SurfaceKind, rot?: Euler): ReturnType<Physics['addStaticBox']> {
    const c = new Vector3(x, y, z).applyMatrix4(this.b.frame);
    const q = this.b.frameQuat.clone();
    if (rot) q.multiply(new Quaternion().setFromEuler(rot));
    const collider = this.physics.addStaticBox(c, { x: w / 2, y: h / 2, z: d / 2 }, surface, q);
    // Anything overlapping torso height at street level blocks ground navigation.
    if (c.y - h / 2 < 1.7 && c.y + h / 2 > 0.5) this.blockNav(c, w, d, q);
    return collider;
  }

  private blockNav(c: Vector3, w: number, d: number, q: Quaternion): void {
    const ax = new Vector3(w / 2, 0, 0).applyQuaternion(q);
    const az = new Vector3(0, 0, d / 2).applyQuaternion(q);
    const ex = Math.abs(ax.x) + Math.abs(az.x);
    const ez = Math.abs(ax.z) + Math.abs(az.z);
    this.nav.block({ minX: c.x - ex, maxX: c.x + ex, minZ: c.z - ez, maxZ: c.z + ez });
  }

  private cyl(mat: string, x: number, y: number, z: number, r: number, h: number, color: string, sides = 14, rTop = r, rot?: Euler): void {
    const m = new Matrix4().compose(new Vector3(x, y, z), rot ? new Quaternion().setFromEuler(rot) : new Quaternion(), new Vector3(1, 1, 1));
    this.b.add(mat, new CylinderGeometry(rTop, r, h, sides), color, m);
  }

  private prop(id: string, x: number, y: number, z: number, yaw = 0, cover = false): Prop {
    const p = this.destruction.place(id, new Vector3(x, y, z), yaw);
    if (cover) {
      this.coverProps.push(p);
      for (const box of p.arch.boxes) {
        const c = box.center.clone().applyQuaternion(p.rotation).add(p.position);
        this.blockNav(c, box.half.x * 2, box.half.z * 2, p.rotation);
      }
    }
    return p;
  }

  /** Fixed glowing sign. */
  private sign(style: Omit<SignStyle, 'aspect'>, x: number, y: number, z: number, w: number, h: number, yaw: number, glow = 1.7, doubleSided = false): void {
    const tex = signTexture({ ...style, aspect: w / h });
    const mat = new MeshBasicMaterial({ map: tex, color: new Color(glow, glow, glow) });
    const face = (dir: number): void => {
      const m = new Mesh(new PlaneGeometry(w, h), mat);
      const a = dir > 0 ? yaw : yaw + Math.PI;
      m.position.set(x + Math.sin(a) * 0.13, y, z + Math.cos(a) * 0.13);
      m.rotation.y = a;
      this.group.add(m);
    };
    face(1);
    if (doubleSided) face(-1);
    this.b.box('steel', x, y, z, w + 0.16, h + 0.16, 0.2, '#3b3f44', new Euler(0, yaw, 0));
  }

  // ------------------------------------------------------------------ destructible library

  private defineProps(): void {
    const { concrete, rubble, glass, glassEdge, wood, splinter, paint, steel } = this.mats;
    const D = this.destruction;
    // Jersey barrier: two stacked convex prisms give the real profile while staying easy to fracture.
    const stripe: [number, number, number] = [1, 0.95, 0.88];
    const turn = (p: ReturnType<typeof prismPoly>): ReturnType<typeof prismPoly> =>
      p.map((f) => ({
        interior: f.interior,
        normal: new Vector3(f.normal.z, f.normal.y, -f.normal.x),
        verts: f.verts.map((v) => new Vector3(v.z, v.y, -v.x)),
      }));
    D.define({
      id: 'barrier', hp: 170, density: 60, surface: 'concrete', cover: true, exterior: concrete, interior: rubble,
      parts: [
        { poly: turn(prismPoly([[-0.36, 0], [0.36, 0], [0.36, 0.1], [0.17, 0.42], [-0.17, 0.42], [-0.36, 0.1]], 3)), pieces: 7, color: stripe },
        { poly: turn(prismPoly([[-0.17, 0.42], [0.17, 0.42], [0.11, 1.08], [-0.11, 1.08]], 3)), pieces: 7, color: [1, 0.72, 0.3] },
      ],
    });
    D.define({
      id: 'glass', hp: 12, density: 25, surface: 'glass', exterior: glass, interior: glassEdge, castShadow: false,
      parts: [{ poly: boxPoly(3.1, 3.1, 0.06), pieces: 13 }],
    });
    D.define({
      id: 'plank', hp: 26, density: 40, surface: 'wood', exterior: wood, interior: splinter,
      parts: [{ poly: boxPoly(3.4, 0.07, 1.1), pieces: 5, color: [0.95, 0.85, 0.65] }],
    });
    D.define({
      id: 'crate', hp: 45, density: 22, surface: 'wood', cover: true, exterior: wood, interior: splinter,
      parts: [{ poly: boxPoly(1.2, 1.2, 1.2, new Vector3(0, 0.6, 0)), pieces: 9 }],
    });
    const red: [number, number, number] = [0.85, 0.16, 0.12];
    const tarp: [number, number, number] = [0.16, 0.42, 0.78];
    D.define({
      id: 'stall', hp: 90, density: 18, surface: 'wood', cover: true, exterior: wood, interior: splinter,
      parts: [
        { poly: boxPoly(2.8, 1.05, 0.7, new Vector3(0, 0.52, 0.65)), pieces: 5, color: [0.55, 0.82, 0.72] },
        { poly: boxPoly(2.8, 2.3, 0.08, new Vector3(0, 1.15, -0.85)), pieces: 4, color: [0.9, 0.78, 0.55] },
        { poly: boxPoly(0.09, 2.45, 0.09, new Vector3(-1.36, 1.22, 0.95)), pieces: 1 },
        { poly: boxPoly(0.09, 2.45, 0.09, new Vector3(1.36, 1.22, 0.95)), pieces: 1 },
        { poly: boxPoly(3.3, 0.07, 2.5, new Vector3(0, 2.5, 0.1)), pieces: 4, color: tarp },
        { poly: boxPoly(2.6, 0.05, 0.4, new Vector3(0, 1.7, -0.6)), pieces: 1, color: red },
      ],
    });
    D.define({
      id: 'lpg', hp: 22, density: 50, surface: 'metal', exterior: paint, interior: steel,
      explosive: { radius: 7.5, damage: 130 },
      parts: [
        { poly: cylinderPoly(0.26, 0.78, 12, new Vector3(0, 0.42, 0)), pieces: 6, color: [0.9, 0.32, 0.05] },
        { poly: cylinderPoly(0.13, 0.16, 8, new Vector3(0, 0.89, 0)), pieces: 1, color: [0.75, 0.78, 0.8] },
      ],
    });
  }

  /** Large rooftop billboard: every shard keeps its slice of the artwork. */
  private billboard(style: Omit<SignStyle, 'aspect'>, x: number, y: number, z: number, w: number, h: number, yaw: number): void {
    const tex = signTexture({ ...style, aspect: w / h });
    const ext = new MeshStandardMaterial({
      map: tex, emissiveMap: tex, emissive: '#ffffff', emissiveIntensity: 1.5, roughness: 0.5, metalness: 0.1, vertexColors: true,
    });
    const id = `billboard-${this.signCount++}`;
    this.destruction.define({
      id, hp: 130, density: 14, surface: 'metal', exterior: ext, interior: this.mats.steel,
      uv: { mode: 'sign', width: w, height: h },
      parts: [{ poly: boxPoly(w, h, 0.22), pieces: 14 }],
    });
    this.prop(id, x, y, z, yaw);
    // Steel truss behind it survives the panel.
    this.b.setFrame(x, y, z, yaw);
    for (let i = 0; i <= 4; i++) {
      const px = -w / 2 + 0.4 + ((w - 0.8) * i) / 4;
      this.b.box('steel', px, -h / 2 - 0.4, -0.35, 0.14, h * 2 - 0.2, 0.14, '#6f6a64');
      this.b.beam('steel', new Vector3(px, h * 0.35, -0.35), new Vector3(px, -h / 2 - 1.3, -2.2), 0.1, '#6f6a64');
    }
    this.b.box('steel', 0, h * 0.3, -0.38, w, 0.1, 0.1, '#6f6a64');
    this.b.box('steel', 0, -h * 0.3, -0.38, w, 0.1, 0.1, '#6f6a64');
    this.b.resetFrame();
  }

  // ------------------------------------------------------------------ ground

  private ground(): void {
    this.box('asphalt', 0, -0.5, 0, 190, 1, 190, '#ffffff', { solid: 'asphalt' });
    // Four raised city blocks around the crossing of EDSA (x axis) and a side avenue (z axis).
    for (const sx of [-1, 1]) {
      for (const sz of [-1, 1]) {
        this.box('paver', sx * 45, 0.07, sz * 46.5, 70, 0.16, 67, '#ffffff', { solid: 'concrete' });
        this.box('concrete', sx * 45, 0.08, sz * 12.9, 70.4, 0.2, 0.3, '#d9d2c4');
        this.box('concrete', sx * 9.9, 0.08, sz * 46.5, 0.3, 0.2, 67, '#d9d2c4');
      }
    }
    const paint = '#cfcabb';
    for (let x = -76; x <= 76; x += 6) {
      if (Math.abs(x) < 13) continue;
      for (const z of [-8.6, 8.6]) this.b.box('paint#nocast', x, 0.012, z, 2.6, 0.02, 0.16, paint);
    }
    for (let z = -76; z <= 76; z += 6) {
      if (Math.abs(z) < 16) continue;
      this.b.box('paint#nocast', 0, 0.012, z, 0.16, 0.02, 2.6, PAINT.yellow);
    }
    for (let i = -4; i <= 4; i++) {
      for (const s of [-1, 1]) {
        this.b.box('paint#nocast', i * 1.9, 0.012, s * 14.6, 0.9, 0.02, 3, paint);
        this.b.box('paint#nocast', s * 11.6, 0.012, i * 2.4, 3, 0.02, 1.1, paint);
      }
    }
  }

  // ------------------------------------------------------------------ LRT-2 viaduct

  private viaduct(): void {
    const c = '#cfcac0';
    const Y = DECK_Y;
    // Haunched box girder, split so shadows and hooks land on believable shapes.
    this.box('concrete', 0, Y - 0.3, 0, 160, 0.6, 10.6, c, { solid: 'concrete' });
    this.box('concrete', 0, Y - 1.25, 0, 160, 1.3, 5.2, '#bdb7ac', { solid: 'concrete' });
    for (const s of [-1, 1]) {
      for (const [x0, x1] of [[-80, -15], [15, 80]] as const) {
        this.box('concrete', (x0 + x1) / 2, Y + 0.5, s * 5.2, x1 - x0, 1.0, 0.22, '#d6d1c6', { solid: 'concrete' });
      }
      // Slung maintenance catwalks.
      this.box('steel', 0, 7.4, s * 4.6, 150, 0.1, 1.5, '#8a8f92', { solid: 'metal' });
      for (let x = -74; x <= 74; x += 4) {
        this.b.box('steel', x, 9.2, s * 5.3, 0.07, 3.6, 0.07, '#767b7e');
        this.b.box('steel', x, 9.2, s * 3.9, 0.07, 3.6, 0.07, '#767b7e');
      }
      this.b.box('steel', 0, 8.45, s * 5.3, 150, 0.06, 0.06, '#e0a020');
      this.b.box('steel', 0, 7.95, s * 5.3, 150, 0.05, 0.05, '#e0a020');
    }
    // Hammerhead piers.
    for (const x of [-74, -54, -34, -14, 14, 34, 54, 74]) {
      this.cyl('concrete', x, 4.6, 0, 1.25, 9.4, '#c6c0b5', 28);
      this.physics.addStaticCylinder(x, 4.6, 0, 1.25, 9.4, 'concrete');
      this.nav.block({ minX: x - 1.25, maxX: x + 1.25, minZ: -1.25, maxZ: 1.25 });
      const head = new CylinderGeometry(4.4, 1.5, 1.7, 4, 1);
      head.rotateY(Math.PI / 4);
      head.scale(0.42, 1, 1);
      this.b.add('concrete', head, '#c6c0b5', new Matrix4().makeTranslation(x, 9.35, 0));
      this.solid(x, 9.6, 0, 2.4, 1.1, 5.6, 'concrete');
      this.box('paint', x, 0.75, 0, 2.7, 1.5, 2.7, PAINT.yellow, { solid: 'concrete' });
      for (let i = 0; i < 4; i++) this.b.box('paint', x, 0.2 + i * 0.36, 0, 2.72, 0.16, 2.72, '#1d1d1d');
    }
    // Two tracks: rails, sleepers and ballast plinths.
    for (const z of [-2.4, 2.4]) {
      for (const r of [-0.72, 0.72]) {
        this.b.box('steel', 0, Y + 0.24, z + r, 160, 0.14, 0.08, '#b0a59a');
        this.b.box('concrete', 0, Y + 0.08, z + r, 160, 0.16, 0.5, '#a39d92');
      }
      for (let x = -79; x < 80; x += 1.6) this.b.box('concrete#nocast', x, Y + 0.05, z, 0.28, 0.1, 2.1, '#8d877d');
    }
    // Overhead line equipment.
    for (let x = -72; x <= 72; x += 16) {
      if (Math.abs(x) < 14) continue;
      for (const s of [-1, 1]) this.box('steel', x, Y + 3.6, s * 5.05, 0.22, 7.2, 0.22, '#9aa0a3', { solid: 'metal' });
      this.box('steel', x, Y + 6.9, 0, 0.18, 0.24, 10.2, '#9aa0a3', { solid: 'metal' });
      for (const z of [-2.4, 2.4]) this.b.box('steel', x, Y + 6.4, z, 0.08, 0.9, 0.08, '#6c7174');
    }
    for (const z of [-2.4, 2.4]) this.b.box('steel#nocast', 0, Y + 5.95, z, 160, 0.03, 0.03, '#2a2a2a');

    this.train(-46, -2.4, 3);
    this.train(47, 2.4, 2);
    this.station();
    this.perches.push(
      new Vector3(-66, Y + 0.1, 4), new Vector3(66, Y + 0.1, -4), new Vector3(28, Y + 0.1, -4), new Vector3(-30, Y + 0.1, 4),
      new Vector3(-46, Y + 4, -2.4), new Vector3(47, Y + 4, 2.4),
    );
  }

  private train(cx: number, z: number, cars: number): void {
    const L = 15.4;
    const Y = DECK_Y + 0.35;
    for (let i = 0; i < cars; i++) {
      const x = cx + (i - (cars - 1) / 2) * (L + 0.9);
      const colliders = [this.solid(x, Y + 1.85, z, L, 3.3, 2.7, 'metal')];
      // Each car is a batch of its own, so it can be swapped for its wreck.
      const shared = this.b;
      this.b = new Batcher();
      this.b.setFrame(x, Y, z, 0);
      // The kit's floor is a little above these rails, so its cars are lowered onto them.
      const drop = new Matrix4().makeTranslation(0, -0.3, 0);
      for (const { slot, geometry } of blastAssets().train[i === 0 ? 'front' : i === cars - 1 ? 'rear' : 'mid']) {
        if (slot === 'shell') this.b.addMapped('trainShell', geometry, null, drop);
        else {
          const colors = geometry.getAttribute('color') as BufferAttribute;
          const g = normalizeGeometry(geometry, null);
          const index = geometry.index;
          const c = new Float32Array(g.getAttribute('position').count * 3);
          // Lamps go above 1 so they bloom.
          const k = slot === 'glow' ? 1.5 : 1;
          for (let v = 0; v < c.length / 3; v++) {
            const from = index ? index.getX(v) : v;
            c.set([colors.getX(from) * k, colors.getY(from) * k, colors.getZ(from) * k], v * 3);
          }
          g.setAttribute('color', new BufferAttribute(c, 3));
          this.b.addMapped(slot === 'glow' || slot === 'glass' ? `${slot}#nocast` : slot, g, null, drop);
        }
      }
      const intact = this.b.build(this.mats.table());
      this.b = shared;
      this.group.add(intact);
      this.vehicles.push({ kind: 'train', origin: new Vector3(x, Y, z), yaw: 0, intact, colliders, panels: [] });
    }
  }

  private station(): void {
    const Y = DECK_Y;
    for (const s of [-1, 1]) {
      this.box('concrete', 0, Y + 0.35, s * 7.2, 30, 1.5, 4.4, '#d2ccc0', { solid: 'concrete' });
      this.b.box('paint', 0, Y + 1.105, s * 5.2, 30, 0.02, 0.4, PAINT.yellow);
      this.box('steel', 0, Y + 1.75, s * 9.3, 30, 1.2, 0.12, '#8fb4c4', { solid: 'metal' });
      for (const x of [-13.5, -4.5, 4.5, 13.5]) this.box('steel', x, Y + 3.2, s * 8.9, 0.32, 4.3, 0.32, '#e6e2d8', { solid: 'metal' });
      // Butterfly canopy.
      this.box('steel', 0, Y + 5.6, s * 7.1, 31, 0.16, 5.6, '#b8c4c8', { solid: 'metal', rot: new Euler(s * 0.09, 0, 0) });
      this.b.box('glow#nocast', 0, Y + 5.25, s * 7.6, 26, 0.06, 0.14, '#eaf4ff');
      this.sign({ lines: ['LRT-2'], sub: 'RECTO  ·  CUBAO  ·  ANTIPOLO', bg: '#4b1f86', fg: '#ffffff', border: '#ffd23a' }, 0, Y + 4.3, s * 9.5, 9, 1.9, s > 0 ? 0 : Math.PI, 1.3);
      for (const x of [-11.8, 11.8]) this.prop('crate', x, Y + 1.1, s * 8, x);
      // Pier columns down to the kerb line.
      for (const x of [-13, 13]) {
        this.box('concrete', x, 5.8, s * 8.4, 1, 11.4, 1, '#c6c0b5', { solid: 'concrete' });
      }
      // Stair flights to street level, one each side, running in opposite directions.
      const x0 = s * 15;
      const run = 23;
      const top = Y + 1.1;
      const steps = 44;
      for (let i = 0; i < steps; i++) {
        const f = (i + 0.5) / steps;
        this.b.box('concrete', x0 + s * run * f, top * (1 - f) - 0.3, s * 7.8, run / steps + 0.02, 0.62, 2.8, '#bcb6aa');
      }
      const ang = Math.atan2(top, run);
      const len = Math.hypot(top, run);
      const rot = new Euler(0, 0, -s * ang);
      this.solid(x0 + (s * run) / 2, top / 2 - 0.17, s * 7.8, len, 0.3, 2.8, 'concrete', rot);
      for (const o of [-1.45, 1.45]) this.box('steel', x0 + (s * run) / 2, top / 2 + 0.55, s * 7.8 + o, len, 0.9, 0.08, '#9aa7ad', { solid: 'metal', rot });
      for (const f of [0.3, 0.62]) this.box('concrete', x0 + s * run * f, (top * (1 - f)) / 2 - 0.3, s * 7.8, 0.6, top * (1 - f), 1.6, '#bcb6aa', { solid: 'concrete' });
    }
    this.perches.push(new Vector3(-10, Y + 5.75, -7.1), new Vector3(10, Y + 5.75, 7.1));
  }

  // ------------------------------------------------------------------ buildings

  private towers(): void {
    const T: TowerSpec[] = [
      { x: -52, z: -50, w: 28, d: 28, h: 42, facade: 0, tint: '#ffffff', trim: '#aab0b3' },
      { x: -24, z: -34, w: 16, d: 24, h: 14, facade: 1, tint: '#ffffff', trim: '#d6c3a2' },
      { x: 24, z: -33, w: 16, d: 22, h: 17.5, facade: 3, tint: '#ffffff', trim: '#d8d2c4' },
      { x: -48, z: 46, w: 28, d: 24, h: 28, facade: 2, tint: '#ffffff', trim: '#d9cfbd' },
      { x: -21, z: 52, w: 14, d: 26, h: 21, facade: 3, tint: '#f6dfc8', trim: '#c9c1b2' },
      { x: 48, z: 50, w: 26, d: 28, h: 38.5, facade: 0, tint: '#ffe9d2', trim: '#8f979b' },
      { x: 24, z: 30, w: 14, d: 18, h: 10.5, facade: 1, tint: '#dfe8dc', trim: '#d6c3a2' },
    ];
    for (const t of T) this.tower(t);
    this.constructionTower(50, -48, 26, 26);

    // Curtain-wall skins on the two office towers: shoot them out to expose the slab edge behind.
    this.curtain(-52, -50 + 14, 28, 0, 8, 11);
    this.curtain(48, 50 - 14, 26, Math.PI, 7, 10);
    this.curtain(-52 + 14, -50, 28, Math.PI / 2, 8, 6);

    this.scaffold(-48 + 14, 46, 20, Math.PI / 2, 6);
    this.scaffold(24, -33 + 11, 14, 0, 7);
    this.scaffold(50 - 13, -48, 22, -Math.PI / 2, 9);

    this.billboard({ lines: ['MANILA'], sub: 'MABUHAY  ·  KAPIT LANG', bg: '#0b1d4f', fg: '#ffd23a', border: '#e8352b' }, -48, 34.2, 57, 18, 6.4, Math.PI);
    this.billboard({ lines: ['HALO-HALO', 'WEATHER'], sub: 'KAHIT TAG-ULAN', bg: '#c2185b', fg: '#fff3c4' }, -24, 18.6, -24, 11, 5, 0);
    this.billboard({ lines: ['LOAD NA DITO'], sub: 'ALL NETWORKS', bg: '#0b6b45', fg: '#ffffff', border: '#ffd23a' }, 24, 22, -24, 11, 4.4, 0);
    this.billboard({ lines: ['KAPE'], sub: 'BARAKO, ALL NIGHT', bg: '#2b1409', fg: '#ff9d3c' }, 24, 14.8, 22.4, 9, 4.4, Math.PI);
    this.billboard({ lines: ['SABIT'], sub: 'SEASON OF THE HABAGAT', bg: '#10151a', fg: '#36e0e6', border: '#ffb43a' }, 48, 43.5, 40, 18, 6, Math.PI);
  }

  private tower(t: TowerSpec): void {
    const { x, z, w, d, h } = t;
    const key = `facade${t.facade}`;
    // Offset UVs so window bays start at the building corner rather than at the world origin.
    this.box(key, x, h / 2, z, w, h, d, t.tint, { solid: t.facade === 0 ? 'glass' : 'concrete', uv: new Vector3(w / 2, h / 2, d / 2) });
    const ring = (y: number, out: number, th: number, solid: boolean): void => {
      const o = solid ? { solid: 'concrete' as const } : {};
      this.box('concrete', x, y, z + d / 2 + out / 2, w + out * 2, th, out, t.trim, o);
      this.box('concrete', x, y, z - d / 2 - out / 2, w + out * 2, th, out, t.trim, o);
      this.box('concrete', x + w / 2 + out / 2, y, z, out, th, d, t.trim, o);
      this.box('concrete', x - w / 2 - out / 2, y, z, out, th, d, t.trim, o);
    };
    for (let y = 7; y < h - 2; y += 7) ring(y, 0.35, 0.4, false);
    ring(3.6, 1.5, 0.22, true);
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) this.b.box('concrete', x + sx * (w / 2), h / 2, z + sz * (d / 2), 0.7, h, 0.7, t.trim);
    // Roof slab and parapet.
    this.b.box('concrete', x, h + 0.02, z, w, 0.06, d, '#9d978c');
    const p = 0.9;
    for (const s of [-1, 1]) {
      this.box('concrete', x, h + p / 2, z + s * (d / 2 - 0.15), w, p, 0.3, t.trim, { solid: 'concrete' });
      this.box('concrete', x + s * (w / 2 - 0.15), h + p / 2, z, 0.3, p, d, t.trim, { solid: 'concrete' });
    }
    this.rooftop(t);
    this.shopfronts(t);
    if (h < 30) this.balconies(t);
    // Marksman nests stand just inside the parapet that faces the centre of the map.
    const fx = -Math.sign(x) * (w / 2 - 1.3);
    const fz = -Math.sign(z) * (d / 2 - 1.3);
    this.perches.push(new Vector3(x + fx, h + 0.1, z + fz), new Vector3(x + fx, h + 0.1, z - fz * 0.4));
  }

  private rooftop(t: TowerSpec): void {
    const { x, z, w, d, h } = t;
    const r = this.rnd;
    // Stair hut.
    const hx = x + Math.sign(x) * w * 0.22;
    const hz = z + Math.sign(z) * d * 0.2;
    this.box('concrete', hx, h + 1.4, hz, 4, 2.8, 3.4, t.trim, { solid: 'concrete' });
    this.b.box('steel', hx, h + 2.85, hz, 4.4, 0.12, 3.8, '#8b8f91');
    this.b.box('paint', hx - Math.sign(x) * 2.02, h + 1.05, hz, 0.06, 2.1, 1, PAINT.green);
    // Water tank on a steel stand.
    const tx = x + Math.sign(x) * w * 0.2;
    const tz = z - Math.sign(z) * d * 0.16;
    for (const a of [-0.9, 0.9]) for (const b of [-0.9, 0.9]) this.b.box('steel', tx + a, h + 1, tz + b, 0.14, 2, 0.14, '#7a6f66');
    this.b.box('steel', tx, h + 2, tz, 2.3, 0.14, 2.3, '#7a6f66');
    this.cyl('paint', tx, h + 3.3, tz, 1.15, 2.4, r() > 0.5 ? '#3b83c4' : '#cfd4d6', 24);
    this.cyl('paint', tx, h + 4.65, tz, 1.15, 0.35, '#b9bfc2', 24, 0.35);
    this.solid(tx, h + 2.4, tz, 2.3, 4.8, 2.3, 'metal');
    // Air-conditioning condensers.
    const units = w > 20 ? 5 : 3;
    for (let i = 0; i < units; i++) {
      const ux = x - w / 2 + 3 + ((w - 6) * i) / (units - 1);
      const uz = z + Math.sign(z) * (d / 2 - 2.2);
      this.box('paint', ux, h + 0.75, uz, 1.5, 1.2, 1.1, '#c8c5b9', { solid: 'metal' });
      this.cyl('steel', ux, h + 1.38, uz, 0.45, 0.08, '#4b4f52', 20);
      for (let k = 0; k < 5; k++) this.b.box('steel', ux, h + 0.35 + k * 0.18, uz + Math.sign(-z) * 0.56, 1.3, 0.04, 0.03, '#6d7174');
      this.b.box('steel', ux + 0.95, h + 0.4, uz, 0.12, 0.12, 2.4, '#b57a4a');
    }
    // Antennas with aviation lights, laundry lines.
    for (let i = 0; i < 2; i++) {
      const ax = x + (r() - 0.5) * w * 0.5;
      const az = z + (r() - 0.5) * d * 0.5;
      const ah = 3 + r() * 4;
      this.b.box('steel', ax, h + ah / 2, az, 0.07, ah, 0.07, '#9a9a9a');
      this.b.box('steel', ax, h + ah * 0.8, az, 1.2, 0.05, 0.05, '#9a9a9a');
      this.b.box('glow#nocast', ax, h + ah, az, 0.14, 0.14, 0.14, '#ff3020');
    }
    if (h < 30) {
      const lz = z + (r() - 0.5) * 3;
      this.b.box('steel#nocast', x, h + 1.75, lz, w * 0.5, 0.02, 0.02, '#222222');
      for (let i = 0; i < 6; i++) {
        const c = [PAINT.cream, PAINT.pink, PAINT.teal, PAINT.red, '#ffffff', PAINT.blue][i] as string;
        this.b.box('cloth', x - w * 0.22 + i * w * 0.085, h + 1.35, lz, 0.6, 0.8, 0.02, c);
      }
    }
  }

  /** Ground-floor strip facing the main road and the side avenue: shutters, awnings and neon. */
  private shopfronts(t: TowerSpec): void {
    const { x, z, w, d } = t;
    const r = this.rnd;
    const names: [string, string, string][] = [
      ['OPEN 24/7', '#07130f', '#35ffc0'], ['SARI-SARI', '#2a0710', '#ff5a7d'], ['KAPE', '#1a0d04', '#ffa13d'], ['TAPSILOG', '#1a1503', '#ffe14d'],
      ['PAWNSHOP', '#04122a', '#4fc3ff'], ['LUGAW', '#13041c', '#d77bff'], ['BOTIKA', '#031a08', '#5cff7a'], ['VULCANIZING', '#1c0a03', '#ff7a3c'],
    ];
    const faces: { yaw: number; cx: number; cz: number; len: number }[] = [
      { yaw: z > 0 ? Math.PI : 0, cx: x, cz: z - Math.sign(z) * (d / 2), len: w },
      { yaw: x > 0 ? -Math.PI / 2 : Math.PI / 2, cx: x - Math.sign(x) * (w / 2), cz: z, len: d },
    ];
    for (const f of faces) {
      this.b.setFrame(f.cx, 0.15, f.cz, f.yaw);
      const bays = Math.floor(f.len / 4.6);
      for (let i = 0; i < bays; i++) {
        const bx = (i - (bays - 1) / 2) * 4.6;
        const open = r() < 0.45;
        this.b.box('concrete', bx, 1.6, 0.02, 4.4, 3.2, 0.12, '#6e675d');
        if (open) {
          this.b.box('glow#nocast', bx, 1.4, 0.09, 3.7, 2.5, 0.05, r() < 0.5 ? '#d9a050' : '#9ec4b8');
          for (let s = 0; s < 3; s++) this.b.box('wood', bx, 0.7 + s * 0.65, 0.14, 3.7, 0.06, 0.2, '#6b4a2c');
          for (let s = 0; s < 14; s++) {
            const c = [PAINT.red, PAINT.yellow, PAINT.green, PAINT.blue, PAINT.cream][Math.floor(r() * 5)] as string;
            this.b.box('paint', bx - 1.7 + r() * 3.4, 0.86 + Math.floor(r() * 3) * 0.65, 0.17, 0.16 + r() * 0.14, 0.24, 0.12, c);
          }
        } else {
          const c = [PAINT.green, PAINT.blue, '#8b8f91', '#9a4a34'][Math.floor(r() * 4)] as string;
          for (let k = 0; k < 13; k++) this.b.box('paint', bx, 0.2 + k * 0.2, 0.1 + (k % 2) * 0.02, 3.8, 0.19, 0.05, c);
        }
        const aw = [PAINT.red, PAINT.teal, PAINT.yellow, PAINT.tarp, PAINT.orange][Math.floor(r() * 5)] as string;
        for (let k = 0; k < 6; k++) this.b.box('cloth', bx - 1.83 + k * 0.73, 2.95, 0.85, 0.72, 0.04, 1.7, k % 2 ? aw : PAINT.cream, new Euler(0.32, 0, 0));
      }
      this.b.resetFrame();
      // Projecting neon, hung perpendicular to the wall so it reads along the street.
      const pickA = names[(this.signCount * 3 + 1) % names.length] as [string, string, string];
      this.signCount++;
      const off = f.len * 0.28;
      const alongX = Math.cos(f.yaw) * off;
      const alongZ = -Math.sin(f.yaw) * off;
      const nx = Math.sin(f.yaw);
      const nz = Math.cos(f.yaw);
      this.sign({ lines: [pickA[0]], bg: pickA[1], fg: pickA[2], neon: true }, f.cx + alongX + nx * 1.75, 5.6, f.cz + alongZ + nz * 1.75, 3.2, 1.25, f.yaw + Math.PI / 2, 2.1, true);
    }
  }

  private balconies(t: TowerSpec): void {
    const { x, z, w, d, h } = t;
    const s = -Math.sign(z);
    const fz = z + s * (d / 2);
    for (let y = 7.1; y < h - 3; y += 3.5) {
      for (let bx = -w / 2 + 2.6; bx < w / 2 - 1.5; bx += 4.6) {
        this.box('concrete', x + bx, y, fz + s * 0.75, 2.6, 0.16, 1.5, t.trim, { solid: 'concrete' });
        this.box('steel', x + bx, y + 0.6, fz + s * 1.46, 2.6, 0.06, 0.05, '#2c2c2c');
        for (let k = 0; k <= 8; k++) this.b.box('steel', x + bx - 1.28 + k * 0.32, y + 0.33, fz + s * 1.46, 0.03, 0.56, 0.03, '#2c2c2c');
        if (this.rnd() < 0.5) {
          this.cyl('paint', x + bx + 0.8, y + 0.28, fz + s * 1, 0.2, 0.36, '#a5502f', 12, 0.25);
          this.b.add('cloth', new ConeGeometry(0.36, 0.8, 7), '#2f6b34', new Matrix4().makeTranslation(x + bx + 0.8, y + 0.8, fz + s * 1));
        }
      }
    }
  }

  /** Glass panels in steel mullions. Front faces the frame's +Z. */
  private curtain(x: number, z: number, width: number, yaw: number, cols: number, rows: number): void {
    const cw = width / cols;
    const nx = Math.sin(yaw);
    const nz = Math.cos(yaw);
    const ox = x + nx * 0.62;
    const oz = z + nz * 0.62;
    const base = 5.9;
    this.b.setFrame(ox, 0, oz, yaw);
    for (let i = 0; i <= cols; i++) this.b.box('steel', -width / 2 + i * cw, base + (rows * 3.3) / 2 - 1.6, 0, 0.14, rows * 3.3, 0.2, '#6f7b80');
    for (let j = 0; j <= rows; j++) this.b.box('steel', 0, base - 1.6 + j * 3.3, 0, width, 0.14, 0.2, '#6f7b80');
    this.b.resetFrame();
    for (let i = 0; i < cols; i++) {
      for (let j = 0; j < rows; j++) {
        const lx = -width / 2 + (i + 0.5) * cw;
        this.prop('glass', ox + Math.cos(yaw) * lx, base + j * 3.3 + 0.05, oz - Math.sin(yaw) * lx, yaw);
      }
    }
  }

  /** Rope or wire along points, `radius` metres thick. Its picture repeats with the size of the strands. */
  private line(kind: 'rope' | 'cable', points: Vector3[], radius: number, color = '#ffffff'): void {
    const curve = new CatmullRomCurve3(points);
    const long = curve.getLength();
    const g = new TubeGeometry(curve, Math.max(2, Math.min(60, Math.round(long / 0.5), points.length * 6)), radius, 7);
    const uv = g.getAttribute('uv') as BufferAttribute;
    // The rope sheath repeats every 7.3 radii along and once around; the wire picture runs up the image.
    for (let i = 0; i < uv.count; i++) {
      const u = (uv.getX(i) * long) / (radius * (kind === 'rope' ? 7.3 : 13));
      const v = uv.getY(i);
      if (kind === 'rope') uv.setXY(i, u, v);
      else uv.setXY(i, v * 2, u);
    }
    this.b.addMapped(`${kind}#detail`, g, color);
  }

  /** A haul rope tied off at the top and hanging free, with a stopper knot at its end. */
  private haulRope(top: Vector3, length: number, sway: number): void {
    const end = new Vector3(top.x + sway, top.y - length, top.z + sway * 0.6);
    this.line('rope', [top, new Vector3(top.x + sway * 0.15, top.y - length * 0.4, top.z + sway * 0.1), end], 0.017);
    // The knot is modelled in 11 mm rope along +X.
    const down = new Quaternion().setFromUnitVectors(new Vector3(1, 0, 0), new Vector3(0, -1, 0));
    const knot = blastAssets().ropes.rope_knot;
    const p = knot.getAttribute('position');
    // Its first ring carries on from where the rope stops.
    const start = new Vector3();
    knot.computeBoundingBox();
    const from = (knot.boundingBox?.min.x ?? 0) + 0.002;
    let n = 0;
    for (let i = 0; i < p.count; i++) if (p.getX(i) < from) { start.add(new Vector3().fromBufferAttribute(p, i)); n++; }
    start.divideScalar(Math.max(1, n));
    const place = new Matrix4().compose(end, down, new Vector3(3.1, 3.1, 3.1)).multiply(new Matrix4().makeTranslation(-start.x, -start.y, -start.z));
    this.b.addMapped('rope#detail', knot, '#ffffff', place);
  }

  /** A hank of climbing rope or wire lying on a floor. */
  private coil(kind: 'rope' | 'cable', at: Vector3, yaw: number): void {
    const place = new Matrix4().compose(at, new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), yaw), new Vector3(1.5, 1.5, 1.5));
    const g = blastAssets().ropes[kind === 'rope' ? 'rope_coil' : 'wire_coil'].clone();
    if (kind === 'cable') {
      const uv = g.getAttribute('uv') as BufferAttribute;
      for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getY(i) * 2, uv.getX(i) * 0.77);
    }
    this.b.addMapped(`${kind}#detail`, g, '#ffffff', place);
  }

  /** Bamboo scaffold bays with breakable walkways. Front faces the frame's +Z. */
  private scaffold(x: number, z: number, width: number, yaw: number, levels: number): void {
    const bays = Math.round(width / 3.4);
    const w = bays * 3.4;
    const H = levels * 2.8 + 1;
    this.b.setFrame(x, 0.15, z, yaw);
    for (let i = 0; i <= bays; i++) {
      for (const o of [0.7, 2]) {
        const lean = (this.rnd() - 0.5) * 0.12;
        const a = new Vector3(-w / 2 + i * 3.4 + lean, 0, o);
        const b = new Vector3(-w / 2 + i * 3.4 - lean, H, o);
        this.b.beam('wood', a, b, 0.11, PAINT.bamboo);
      }
    }
    for (let l = 1; l <= levels; l++) {
      for (const o of [0.7, 2]) {
        this.b.box('wood', 0, l * 2.8 - 0.1, o, w + 0.8, 0.09, 0.09, PAINT.bamboo);
        this.b.box('wood', 0, l * 2.8 + 0.95, o, w + 0.8, 0.07, 0.07, PAINT.bamboo);
      }
      for (let i = 0; i < bays; i += 2) {
        const bx = -w / 2 + i * 3.4;
        this.b.beam('wood', new Vector3(bx, (l - 1) * 2.8, 2.06), new Vector3(bx + 3.4, l * 2.8, 2.06), 0.08, '#b48b48');
      }
    }
    // Haul ropes for lifting planks, tied to the top rail.
    for (const [i, o] of [[0.5, 2.25], [bays - 0.6, 2.3]] as const) this.haulRope(new Vector3(-w / 2 + i * 3.4, H - 1.1, o), H - 4 - i * 0.1, 0.12);
    this.b.resetFrame();
    for (let l = 1; l <= levels; l++) {
      for (let i = 0; i < bays; i++) {
        if (this.rnd() < 0.14) continue;
        const lx = -w / 2 + (i + 0.5) * 3.4;
        const lz = 1.35;
        this.prop('plank', x + Math.cos(yaw) * lx + Math.sin(yaw) * lz, 0.15 + l * 2.8, z - Math.sin(yaw) * lx + Math.cos(yaw) * lz, yaw);
      }
    }
  }

  /** Bare concrete frame, open on all sides, with a tower crane reaching over the viaduct. */
  private constructionTower(x: number, z: number, w: number, d: number): void {
    const floors = 9;
    const fh = 5;
    for (let f = 1; f <= floors; f++) {
      const y = f * fh;
      this.box('concrete', x, y - 0.2, z, w, 0.4, d, '#c3beb4', { solid: 'concrete' });
      if (f < floors) {
        for (const s of [-1, 1]) {
          this.b.box('paint', x, y + 1, z + s * (d / 2 - 0.1), w, 0.07, 0.07, PAINT.orange);
          this.b.box('paint', x + s * (w / 2 - 0.1), y + 1, z, 0.07, 0.07, d, PAINT.orange);
        }
      }
      if (f % 2 === 0) this.b.box('cloth', x + w / 2 + 0.06, y + 2.2, z + 4, 0.04, 4.2, 9, '#2c7a4d');
      if (f % 3 === 1) this.b.box('cloth', x - 5, y + 2.2, z - d / 2 - 0.06, 9, 4.2, 0.04, PAINT.tarp);
    }
    for (const cx of [-1, 0, 1]) {
      for (const cz of [-1, 0, 1]) {
        this.box('concrete', x + cx * (w / 2 - 1.2), (floors * fh) / 2, z + cz * (d / 2 - 1.2), 0.9, floors * fh, 0.9, '#b9b3a8', { solid: 'concrete' });
        for (let k = 0; k < 4; k++) {
          this.b.box('steel', x + cx * (w / 2 - 1.2) + (k % 2 ? 0.25 : -0.25), floors * fh + 0.7, z + cz * (d / 2 - 1.2) + (k < 2 ? 0.25 : -0.25), 0.05, 1.4, 0.05, '#8a4b2b');
        }
      }
    }
    this.box('concrete', x + 4, (floors * fh) / 2, z - 4, 5, floors * fh, 5, '#b4aea3', { solid: 'concrete' });
    for (const [px, py, pz] of [[-6, 5, 6], [6, 10, 7], [-7, 15, -5], [-5, 20, 8], [7, 25, 6], [-8, 45, 3], [3, 45, 8]] as const) {
      this.prop('crate', x + px, py, z + pz, px);
    }
    this.perches.push(
      new Vector3(x - 11, 45.1, z + 11), new Vector3(x - 11, 25.1, z + 11), new Vector3(x - 11, 15.1, z + 2), new Vector3(x + 2, 35.1, z + 11.5),
    );

    // Riggers' gear: hanks of rope and wire by the edges, and haul ropes down the open sides.
    for (const [k, [px, py, pz]] of ([[-9, 5, 9.6], [9.4, 10, 9.4], [-9.4, 15, 9], [9, 20, 9.6], [-9.6, 25, 9.2], [-6, 45, 9.8]] as const).entries()) {
      this.coil(k % 2 ? 'cable' : 'rope', new Vector3(x + px, py + 0.01, z + pz), k * 1.3);
      this.coil(k % 2 ? 'rope' : 'cable', new Vector3(x + px + 0.95, py + 0.01, z + pz - 0.35), k * 2.1 + 0.6);
    }
    for (const [px, py, len] of [[-6.5, 10, 8.4], [5.8, 15, 7.2], [-3, 20, 9], [8, 25, 6.5]] as const) this.haulRope(new Vector3(x + px, py - 0.4, z + d / 2 + 0.12), len, 0.25);

    // Tower crane.
    const mx = x - 9;
    const mz = z + 5;
    const top = 53.5;
    const c = PAINT.yellow;
    for (const a of [-0.8, 0.8]) for (const b of [-0.8, 0.8]) this.b.box('paint', mx + a, (45 + top) / 2, mz + b, 0.18, top - 45, 0.18, c);
    for (let y = 45; y < top - 1; y += 1.7) {
      for (const s of [-0.8, 0.8]) {
        this.b.beam('paint', new Vector3(mx - 0.8, y, mz + s), new Vector3(mx + 0.8, y + 1.7, mz + s), 0.08, c);
        this.b.beam('paint', new Vector3(mx + s, y, mz - 0.8), new Vector3(mx + s, y + 1.7, mz + 0.8), 0.08, c);
      }
    }
    this.solid(mx, (45 + top) / 2, mz, 1.8, top - 45, 1.8, 'metal');
    const boom = new Vector3(-1, 0, 1).normalize();
    const L = 52;
    const yaw = Math.atan2(boom.x, boom.z);
    this.b.setFrame(mx, top, mz, yaw);
    for (const s of [-0.7, 0.7]) this.b.box('paint', s, 0, (L - 12) / 2, 0.16, 0.16, L + 12, c);
    this.b.box('paint', 0, 1.3, L / 2, 0.16, 0.16, L, c);
    for (let k = 0; k < 30; k++) {
      const z0 = (k / 30) * L;
      const z1 = ((k + 1) / 30) * L;
      for (const s of [-0.7, 0.7]) this.b.beam('paint', new Vector3(s, 0, z0), new Vector3(0, 1.3, z1), 0.07, c);
      this.b.beam('paint', new Vector3(-0.7, 0, z0), new Vector3(0.7, 0, z1), 0.07, c);
    }
    this.solid(0, 0.55, L / 2, 1.6, 1.5, L, 'metal');
    this.box('concrete', 0, -0.4, -10, 2.4, 2, 3, '#a39d92', { solid: 'concrete' });
    this.box('paint', 1.6, -0.6, 1, 1.4, 2, 1.8, PAINT.cream, { solid: 'metal' });
    this.b.box('darkGlass', 1.6, -0.4, 1.92, 1.2, 1.2, 0.04, '#ffffff');
    this.b.beam('steel', new Vector3(0, 5, 0), new Vector3(0, 1.2, L * 0.7), 0.06, '#2a2a2a');
    this.b.beam('steel', new Vector3(0, 5, 0), new Vector3(0, 0.6, -9), 0.06, '#2a2a2a');
    this.b.box('paint', 0, 2.7, 0, 0.5, 5, 0.5, c);
    // Hoist: two falls of wire to a ring, then four slings to the corners of the load.
    for (const s of [-0.16, 0.16]) this.line('cable', [new Vector3(s, 0, L * 0.62), new Vector3(s * 0.5, -5, L * 0.62), new Vector3(0, -10.6, L * 0.62)], 0.03);
    for (const a of [-1.5, 1.5]) for (const b of [-1.5, 1.5]) this.line('cable', [new Vector3(0, -10.6, L * 0.62), new Vector3(a / 2, -12.4, L * 0.62 + b / 2), new Vector3(a, -14.15, L * 0.62 + b)], 0.026);
    this.box('steel', 0, -14.4, L * 0.62, 3.4, 0.5, 3.4, '#9aa0a3', { solid: 'metal' });
    this.b.box('glow#nocast', 0, 1.6, L, 0.25, 0.25, 0.25, '#ff3020');
    this.b.resetFrame();
  }

  // ------------------------------------------------------------------ street dressing

  private jeepneys = 0;
  private readonly trims: District['trims'] = [];

  private jeepney(x: number, z: number, yaw: number, style: JeepneyStyle): void {
    const y = Math.abs(z) > 13 && Math.abs(x) > 10 ? 0.15 : 0;
    // A batch of its own, so a jeepney behind the camera costs nothing.
    const batch = new Batcher();
    const frame = this.b;
    frame.setFrame(x, y, z, yaw);
    const intact = new Group();
    const colliders: VehicleSpec['colliders'] = [];
    const first = this.destruction.props.length;
    buildJeepney({
      batch, group: intact, destruction: this.destruction, mats: this.mats,
      solid: (cx, cy, cz, w, h, d) => { colliders.push(this.solid(cx, cy, cz, w, h, d, 'metal')); },
    }, this.jeepneys++, style, x, y, z, yaw);
    frame.resetFrame();
    this.park(batch, intact, { kind: 'jeepney', origin: new Vector3(x, y, z), yaw, intact, colliders, panels: this.destruction.props.slice(first).map((p) => p.id) });
  }

  private tricycle(x: number, z: number, yaw: number, style: TricycleStyle): void {
    const y = Math.abs(z) > 13 && Math.abs(x) > 10 ? 0.15 : 0;
    const batch = new Batcher();
    this.b.setFrame(x, y, z, yaw);
    const colliders = [this.solid(0.35, 0.95, 0, 1.9, 1.9, 1.9, 'metal')];
    this.b.resetFrame();
    const intact = new Group();
    intact.add(buildTricycle(batch, style, x, y, z, yaw));
    this.park(batch, intact, { kind: 'tricycle', origin: new Vector3(x, y, z), yaw, intact, colliders, panels: [] });
  }

  /** Adds a finished vehicle and registers its small trim for distance hiding. */
  private park(batch: Batcher, intact: Group, spec: VehicleSpec): void {
    const model = batch.build(this.mats.table());
    intact.add(...model.children);
    this.group.add(intact);
    this.vehicles.push(spec);
    this.trims.push({ center: new Vector3(spec.origin.x, 1.5, spec.origin.z), meshes: intact.children.filter((m) => m.userData.detail === true) });
  }

  private streets(): void {
    const fleet: [number, number, number, JeepneyStyle][] = [
      [-28, 7.2, Math.PI / 2, { main: PAINT.yellow, trim: PAINT.red, accent: PAINT.blue, seat: '#8c1f1f', route: 'CUBAO - QUIAPO', via: 'via España', name: 'HARI NG KALSADA', plate: 'TVK 482', horses: 3 }],
      [-42, -7.4, -Math.PI / 2, { main: PAINT.red, trim: PAINT.yellow, accent: PAINT.cream, seat: '#2b2422', route: 'DIVISORIA', via: 'via Recto', name: 'BITUIN', plate: 'PXD 917', horses: 2 }],
      [44, -7, -Math.PI / 2 + 0.12, { main: PAINT.blue, trim: PAINT.cream, accent: PAINT.red, seat: '#b98a4b', route: 'STA. MESA', via: 'via Pureza', name: 'AGILA', plate: 'NYE 305', horses: 1 }],
      [58, 9.4, Math.PI / 2, { main: PAINT.teal, trim: PAINT.orange, accent: PAINT.yellow, seat: '#7a2a18', route: 'BACLARAN', via: 'via Taft', name: 'SINAG NG SILANGAN', plate: 'UVB 660', horses: 2 }],
      [5.6, 36, 0, { main: PAINT.green, trim: PAINT.yellow, accent: PAINT.red, seat: '#5c1a22', route: 'UP - PHILCOA', via: 'via Commonwealth', name: 'LAKBAY', plate: 'ZRT 128', horses: 1 }],
      [-5.4, -38, Math.PI + 0.08, { main: PAINT.cream, trim: PAINT.red, accent: PAINT.tarp, seat: '#23406e', route: 'STOP & SHOP', via: 'via Pureza', name: 'BIYAHERO', plate: 'WJA 754', horses: 3 }],
    ];
    for (const [x, z, yaw, style] of fleet) this.jeepney(x, z, yaw, style);
    this.tricycle(-14.4, -16, 0.4, { main: PAINT.blue, trim: PAINT.yellow, accent: PAINT.red, seat: '#7a1f1f', toda: 'LRT TODA', number: '042', name: 'TATLONG GULONG' });
    this.tricycle(-17.4, -15.4, 0.1, { main: PAINT.red, trim: PAINT.cream, accent: PAINT.blue, seat: '#23282c', toda: 'LRT TODA', number: '117', name: 'KIDLAT' });
    this.tricycle(33, 16.6, 2.2, { main: PAINT.green, trim: PAINT.yellow, accent: PAINT.orange, seat: '#a9793c', toda: 'PALENGKE TODA', number: '008', name: 'BUNSO' });
    this.tricycle(14.6, 44, 1.6, { main: PAINT.orange, trim: PAINT.blue, accent: PAINT.yellow, seat: '#1f3f63', toda: 'KANTO TODA', number: '063', name: 'SIKLAB' });
    this.tricycle(-62, 17, -0.7, { main: PAINT.teal, trim: PAINT.pink, accent: PAINT.cream, seat: '#6b2440', toda: 'PALENGKE TODA', number: '025', name: 'ALON' });

    const barriers: [number, number, number][] = [
      [-20, 10.3, 0], [-10.5, 3, 1.57], [10.8, -4, 1.57], [22, -10, 0], [25.4, -10, 0], [-58, 8.8, 0.2], [-52, -10, 0], [-64, -4, 1.57],
      [64, 5, 1.57], [36, 10.4, 0], [69, -9, 0.1], [-5.5, 20, 0], [4, 25, 0.1], [6.4, -22, 0], [-4.6, -27, 0], [0.5, 53, 0], [-7, 60, 0.3],
      [2, -56, 0], [7, -66, 0.2], [-16, -7, 0.3], [18, 5.4, -0.2], [-39, 3.6, 1.57], [48, 3, 1.2],
    ];
    for (const [x, z, a] of barriers) this.prop('barrier', x, 0, z, a, true);

    const stalls: [number, number, number][] = [
      [-36.5, 17, Math.PI], [-31.6, 17.2, Math.PI], [36, -17.5, 0], [40.6, -17.2, 0], [14, -58, Math.PI / 2], [14, -52, Math.PI / 2],
      [-14, 27, -Math.PI / 2], [-14, 32, -Math.PI / 2], [-66, -18, 0], [68, 20, Math.PI],
    ];
    for (const [x, z, a] of stalls) this.prop('stall', x, 0.15, z, a, true);

    const crates: [number, number, number, number][] = [
      [-33.6, 0.15, 20, 0.3], [-33.6, 1.35, 20, 0.6], [-35, 0.15, 20.4, 1], [13, 0.15, 24, 0.2], [43.4, 0.15, -18.4, 0.8], [13.5, 0.15, -48, 0.1],
      [14.8, 0.15, -47, 0.5], [-13.4, 0.15, -50, 0.4], [-60, 0.15, 22, 0.9], [62, 0.15, 24, 0.2], [63.4, 0.15, 24.6, 0.7], [62.5, 1.35, 24.3, 0.4],
    ];
    for (const [x, y, z, a] of crates) this.prop('crate', x, y, z, a, y < 1);

    const lpg: [number, number, number][] = [
      [-34.2, 0.15, 17.4], [38.4, 0.15, -17.6], [14.4, 0.15, -55], [-14.2, 0.15, 29.4], [-22.4, 0, 9.6], [24, 0, -9], [-55, 0, -9], [65.5, 0, 6.8],
      [3, 0, 54], [-6, 0, -28.4], [-20, 14.05, -28], [30, 17.55, -30], [-40, 28.05, 40], [44, 45.05, -40], [40, 38.55, 42], [-44, 42.05, -44],
    ];
    for (const [x, y, z] of lpg) this.prop('lpg', x, y, z);

    // Lamp posts along both kerbs of the main road.
    for (let x = -72; x <= 72; x += 18) {
      if (Math.abs(x) < 12) continue;
      for (const s of [-1, 1]) {
        const z = s * 14;
        this.box('steel', x, 3.6, z, 0.16, 7.2, 0.16, '#5a6064', { solid: 'metal' });
        this.b.beam('steel', new Vector3(x, 7, z), new Vector3(x, 7.6, z - s * 2.2), 0.09, '#5a6064');
        this.b.box('glow#nocast', x, 7.5, z - s * 2.3, 0.3, 0.07, 0.8, '#ffc980');
      }
    }
    // Traffic lights at the crossing.
    for (const sx of [-1, 1]) {
      const x = sx * 11;
      const z = sx * 14;
      this.box('steel', x, 2.8, z, 0.14, 5.6, 0.14, '#3a3f42', { solid: 'metal' });
      this.b.box('paint', x, 5, z, 0.42, 1.2, 0.36, '#1b1d1f');
      this.b.box('glow#nocast', x - sx * 0.23, 5.36, z, 0.02, 0.24, 0.24, '#ff2a1a');
      this.b.box('glow#nocast', x - sx * 0.23, 4.64, z, 0.02, 0.24, 0.24, '#0b4024');
    }
    // MMDA-pink footbridge over the side avenue.
    this.box('paint', 0, 7, -30, 34, 0.3, 2.6, '#e46aa0', { solid: 'metal' });
    for (const s of [-1, 1]) {
      this.box('paint', 0, 7.8, -30 + s * 1.25, 34, 0.9, 0.08, '#e46aa0', { solid: 'metal' });
      this.b.box('steel', 0, 9.9, -30 + s * 1.25, 34, 0.08, 0.08, '#6aa0d8');
      for (let x = -16; x <= 16; x += 4) this.b.box('steel', x, 8.6, -30 + s * 1.25, 0.08, 2.8, 0.08, '#6aa0d8');
    }
    this.box('steel', 0, 10, -30, 34, 0.1, 3, '#6aa0d8', { solid: 'metal' });
    this.sign({ lines: ['BAWAL TUMAWID', 'NAKAMAMATAY'], bg: '#d81b60', fg: '#ffffff' }, 0, 8, -28.6, 7, 1.5, 0, 1.1);
  }

  /** Spaghetti wiring, fiesta bunting, and utility poles. */
  private overhead(): void {
    const poles: Vector3[] = [];
    for (let x = -70; x <= 70; x += 20) {
      for (const s of [-1, 1]) {
        if (Math.abs(x) < 12) continue;
        const z = s * 15.4;
        this.box('concrete', x, 5, z, 0.32, 10, 0.32, '#9c968b', { solid: 'concrete' });
        this.b.box('wood', x, 9.2, z, 0.14, 0.14, 2, '#6f5a42');
        this.b.box('wood', x, 8.4, z, 0.14, 0.14, 1.6, '#6f5a42');
        this.cyl('steel', x + 0.5, 7.6, z, 0.32, 0.9, '#7e8487', 14);
        poles.push(new Vector3(x, 9.2, z));
      }
    }
    const wire = (a: Vector3, b: Vector3, sag: number, r = 0.022): void => {
      const mid = new Vector3().addVectors(a, b).multiplyScalar(0.5);
      mid.y -= sag;
      const c = new CatmullRomCurve3([a, new Vector3().lerpVectors(a, b, 0.25).setY(a.y * 0.75 + b.y * 0.25 - sag * 0.75), mid, new Vector3().lerpVectors(a, b, 0.75).setY(a.y * 0.25 + b.y * 0.75 - sag * 0.75), b]);
      this.b.add('rubber#nocast', new TubeGeometry(c, 14, r, 3), '#141414');
    };
    for (const s of [-1, 1]) {
      const row = poles.filter((p) => Math.sign(p.z) === s);
      for (let i = 0; i < row.length - 1; i++) {
        const a = row[i] as Vector3;
        const b = row[i + 1] as Vector3;
        for (let k = 0; k < 7; k++) {
          const o = new Vector3(0, -0.12 - (k % 3) * 0.4, (k - 3) * 0.26);
          wire(a.clone().add(o), b.clone().add(o), 0.6 + this.rnd() * 1.3);
        }
      }
      for (const p of row) wire(p.clone(), new Vector3(p.x + 4, 11 + this.rnd() * 3, s * 22), 0.8);
    }
    // Banderitas strung across the avenue for a barangay fiesta.
    const colors = [PAINT.red, PAINT.yellow, PAINT.blue, PAINT.green, PAINT.pink, PAINT.cream];
    const flag = new BufferGeometry();
    flag.setAttribute('position', new BufferAttribute(new Float32Array([-0.17, 0, 0, 0.17, 0, 0, 0, -0.42, 0]), 3));
    flag.computeVertexNormals();
    for (const z of [22, 26.5, 34, 40, 48, 58, -24, -40, -46, -54]) {
      const a = new Vector3(z > 0 ? -13.8 : -15.8, 9.4 + this.rnd() * 2, z);
      const b = new Vector3(z > 0 ? 16.8 : 15.8, 9.4 + this.rnd() * 0.8, z + (this.rnd() - 0.5) * 6);
      const sag = 1.7;
      wire(a, b, sag, 0.012);
      for (let i = 1; i < 44; i++) {
        const f = i / 44;
        const p = new Vector3().lerpVectors(a, b, f);
        p.y -= sag * 4 * f * (1 - f);
        const m = new Matrix4().compose(p, new Quaternion().setFromEuler(new Euler((this.rnd() - 0.5) * 0.7, (this.rnd() - 0.5) * 0.5, 0)), new Vector3(1, 1, 1));
        this.b.add('cloth#nocast', flag, colors[i % colors.length] as string, m);
      }
    }
  }

  // ------------------------------------------------------------------ edges

  private boundary(): void {
    const T = 2;
    const H = 60;
    for (const s of [-1, 1]) {
      this.box('concrete', 0, 2, s * (DISTRICT + 0.5), 162, 4, 1, '#b7afa1', { solid: 'concrete' });
      this.box('concrete', s * (DISTRICT + 0.5), 2, 0, 1, 4, 162, '#b7afa1', { solid: 'concrete' });
      this.physics.addStaticBox({ x: 0, y: H / 2, z: s * (DISTRICT + T / 2) }, { x: DISTRICT + T, y: H, z: T / 2 }, 'concrete', undefined, Layer.BOUNDS);
      this.physics.addStaticBox({ x: s * (DISTRICT + T / 2), y: H / 2, z: 0 }, { x: T / 2, y: H, z: DISTRICT + T }, 'concrete', undefined, Layer.BOUNDS);
    }
    this.physics.addStaticBox({ x: 0, y: 76, z: 0 }, { x: DISTRICT + T, y: 1, z: DISTRICT + T }, 'concrete', undefined, Layer.BOUNDS);
    // The viaduct carries on past the playable area.
    for (const s of [-1, 1]) {
      this.b.box('concrete#nocast', s * 140, DECK_Y - 0.9, 0, 120, 1.8, 10.6, '#cfcac0');
      for (let x = 94; x < 200; x += 20) this.b.box('concrete#nocast', s * x, 5, 0, 2.4, 10, 2.4, '#c6c0b5');
    }
    this.b.box('asphalt#nocast', 0, -1.1, 0, 700, 1, 700, '#8d8d8d');
    // Backdrop skyline, denser to the east; the west is left lower so the sun can come through.
    const r = this.rnd;
    for (let i = 0; i < 120; i++) {
      const a = (i / 120) * Math.PI * 2 + r() * 0.05;
      const dist = 108 + r() * 130;
      const x = Math.cos(a) * dist;
      const z = Math.sin(a) * dist;
      if (Math.abs(z) < 12 || Math.max(Math.abs(x), Math.abs(z)) < 98) continue;
      const west = Math.cos(a) < -0.75;
      const h = west ? 8 + r() * 16 : 14 + r() * r() * 85;
      const w = 12 + r() * 16;
      const d = 12 + r() * 16;
      this.b.box(`facade${Math.floor(r() * 4)}#nocast`, x, h / 2 - 0.5, z, w, h, d, ['#ffffff', '#ffe8d0', '#dfe6ee'][i % 3] as string);
      this.b.box('concrete#nocast', x + w * 0.2, h + 1, z, w * 0.3, 3, d * 0.3, '#aaa498');
    }
  }

  private neonLights(): void {
    const lights: [string, number, number, number, number, number][] = [
      ['#ffb066', 0, 9.5, 14, 160, 26], ['#ff5a7d', -15, 5, 22, 90, 20], ['#4fd6ff', 14, 5.4, -21, 90, 20],
    ];
    for (const [c, x, y, z, i, d] of lights) {
      const l = new PointLight(c, i, d, 2);
      l.position.set(x, y, z);
      this.group.add(l);
    }
  }
}

// Re-exported so tests and tools can size geometry against the playable area.
export const DISTRICT_HALF = DISTRICT;
