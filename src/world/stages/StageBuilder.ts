import {
  BoxGeometry, BufferAttribute, BufferGeometry, CatmullRomCurve3, Color, CylinderGeometry, Euler, Group, Material, Matrix4, Mesh, MeshBasicMaterial, PlaneGeometry, PointLight, Quaternion,
  SphereGeometry, TubeGeometry, Vector3,
} from 'three';
import { Layer, type Physics } from '../../core/Physics';
import { mulberry32 } from '../../core/math';
import type { Wire } from '../Cables';
import { Rain } from '../Rain';
import { hangWashing, pennant } from '../Laundry';
import { Batcher } from '../Batcher';
import { defineCommonProps } from '../CommonProps';
import type { DestructionSystem } from '../DestructionSystem';
import { boxPoly, cylinderPoly } from '../Fracture';
import type { JeepneyStyle } from '../Jeepney';
import type { District } from '../ManilaDistrictBuilder';
import type { MaterialLibrary } from '../MaterialLibrary';
import { Parking } from '../Parking';
import { signTexture } from '../Textures';
import type { TricycleStyle } from '../Tricycle';
import { turn } from './Checks';
import type { Item, PlacedWire } from './Kit';
import { stageMaterials } from './StageTextures';
import { breakables } from './Breakables';
import { ModelPainter, type StageModels, ashfall } from './StageModels';
import { type StagePlan, VEHICLE_SIZE } from './index';

export { loadStageModels } from './StageModels';

const JEEPNEYS: JeepneyStyle[] = [
  { main: '#c9281f', trim: '#f2b51f', accent: '#efe4c8', seat: '#2b2422', route: 'PIER - TAFT', via: 'via Intramuros', name: 'OLD CITY KING', plate: 'TWR 571', horses: 2 },
  { main: '#1f5fb0', trim: '#efe4c8', accent: '#f2b51f', seat: '#8c1f1f', route: 'PLAZA LOOP', via: 'via Real', name: 'GOLDEN HOUR', plate: 'PLR 208', horses: 3 },
  { main: '#1f8a55', trim: '#f2b51f', accent: '#c9281f', seat: '#5c1a22', route: 'GATE - PIER', via: 'via Muralla', name: 'WALL RUNNER', plate: 'NXC 934', horses: 1 },
  { main: '#efe4c8', trim: '#c9281f', accent: '#22a3a0', seat: '#23406e', route: 'BAYSIDE', via: 'via Burgos', name: 'SEA BREEZE', plate: 'ZKD 416', horses: 2 },
];
const TRICYCLES: TricycleStyle[] = [
  { main: '#22a3a0', trim: '#f2b51f', accent: '#c9281f', seat: '#7a1f1f', toda: 'WALLED CITY', number: '014', name: 'LITTLE GIANT' },
  { main: '#e8711a', trim: '#1f5fb0', accent: '#efe4c8', seat: '#23282c', toda: 'WALLED CITY', number: '092', name: 'HOT WHEELER' },
  { main: '#df4f86', trim: '#efe4c8', accent: '#1f8a55', seat: '#a9793c', toda: 'WALLED CITY', number: '037', name: 'ROSARIO' },
];
/** What tricycles are called where they are not from the walled city. */
const TODA: Record<string, string> = { vigan: 'OLD TOWN' };
const FIESTA = ['#c9281f', '#f2b51f', '#1f5fb0', '#1f8a55', '#df4f86', '#efe4c8'];

/** Turns a checked plan into meshes, colliders and spawn data: the same `District` the fixed map returns. */
export class StageBuilder {
  private readonly batch = new Batcher();
  private readonly group = new Group();
  private table: Record<string, Material>;
  private painter: ModelPainter | null = null;
  private readonly random = mulberry32(5);
  private readonly wires: Wire[] = [];

  constructor(private readonly physics: Physics, private readonly destruction: DestructionSystem, private readonly mats: MaterialLibrary, private readonly detail = 1) {
    this.table = mats.table();
  }

  /** `models` are the files of a location that has its own. */
  build(plan: StagePlan, models: StageModels | null = null): District {
    const { kit, nav } = plan;
    const { physics, destruction } = this;
    this.table = { ...this.table, ...stageMaterials(this.mats, models?.pictures) };
    for (const s of kit.solids) {
      const made = s.cone ? physics.addStaticCone(s.x, s.y, s.z, s.hx, s.hy * 2, s.surface)
        : s.round ? physics.addStaticCylinder(s.x, s.y, s.z, s.hx, s.hy * 2, s.surface)
        : physics.addStaticBox(s, { x: s.hx, y: s.hy, z: s.hz }, s.surface, turn(s));
      physics.mark(made, s.stuff);
    }
    this.bounds(plan.location.limit);
    for (const i of kit.items) this.draw(i);
    for (const w of kit.wires) this.wire(w);
    for (const s of kit.signs) this.sign(s);
    this.group.add(this.batch.build(this.table));
    let painted: Group | null = null;
    if (models) this.painter = new ModelPainter(models, plan.look, this.mats, this.detail);
    const drawn = !!plan.location.models;
    if (drawn && this.painter) {
      painted = this.painter.paint(kit);
      this.group.add(painted);
    }
    if (plan.look.rain) this.group.add(new Rain(plan.look.rain).mesh);
    if (plan.look.ash) this.group.add(ashfall(plan.look.ash.fall, plan.look.ash.embers));
    if (!drawn) for (const l of kit.lights) {
      const p = new PointLight(l.color, l.power, l.reach, 2);
      p.position.set(l.x, l.y, l.z);
      this.group.add(p);
    }

    defineCommonProps(destruction, this.mats);
    if (drawn && this.painter) breakables(destruction, this.painter, this.mats, kit);
    else this.props();
    const coverProps = kit.props.map((p) => ({ cover: p.cover, prop: destruction.place(p.id, new Vector3(p.x, p.y, p.z), p.yaw) })).filter((p) => p.cover).map((p) => p.prop);
    const vehicles: District['vehicles'] = [];
    const trims: District['trims'] = [];
    // The plan has already taken their footprints off the walking grid.
    const parking = new Parking(physics, destruction, this.mats, this.group, vehicles, trims, () => undefined);
    kit.vehicles.forEach((v) => {
      if (v.kind === 'jeepney') parking.jeepney(v.x, v.y, v.z, v.yaw, JEEPNEYS[v.style % JEEPNEYS.length] as JeepneyStyle);
      else if (v.kind === 'tricycle') {
        const style = TRICYCLES[v.style % TRICYCLES.length] as TricycleStyle;
        parking.tricycle(v.x, v.y, v.z, v.yaw, { ...style, toda: TODA[plan.location.id] ?? style.toda });
      } else if (this.painter) parking.model(v.kind, v.x, v.y, v.z, v.yaw, this.painter.single(v.kind), VEHICLE_SIZE[v.kind], this.painter.wreck(v.kind));
    });
    destruction.finalize();
    this.group.add(destruction.group);

    const at = (p: { x: number; y: number; z: number }): Vector3 => new Vector3(p.x, p.y, p.z);
    const open = nav.open();
    const rim = open.filter((p) => Math.max(Math.abs(p.x), Math.abs(p.z)) > 40).filter((_, i) => i % 9 === 0);
    return {
      group: this.group, nav, look: plan.look, vehicles, trims, wires: this.wires,
      coverProps: drawn ? kit.covers.map((p) => ({ position: at(p), alive: true })) : coverProps,
      ...(drawn ? { lamps: kit.lights } : {}),
      ...(plan.location.water === undefined ? {} : { water: plan.location.water }),
      ...(plan.location.drop ? { drop: true } : {}),
      ...(kit.tanks.length ? { tanks: kit.tanks } : {}),
      ...(kit.zoo.pens.length ? { zoo: kit.zoo } : {}),
      ...(painted && this.painter ? { update: this.painter.update.bind(this.painter, painted) } : {}),
      playerSpawns: kit.spawns.flatMap((list, side) => list.map((p) => ({ position: at(p), yaw: side === 0 ? 0 : Math.PI }))),
      streetSpawns: rim,
      perches: kit.perches.map(at),
      skySpawns: [[-60, 34, -40], [60, 34, 50], [-50, 30, 60], [20, 28, -60], [0, 36, 0], [70, 30, 0]].map(([x, y, z]) => new Vector3(x, y, z)),
      bases: [kit.spawns[0].map(at), kit.spawns[1].map(at)],
      flyover: new CatmullRomCurve3([[-60, 26, 20], [-20, 22, 40], [30, 24, 34], [58, 27, 0], [26, 22, -36], [-24, 25, -42]].map(([x, y, z]) => new Vector3(x, y, z)), true, 'centripetal'),
    };
  }

  // ------------------------------------------------------------------ shapes

  private draw(i: Item): void {
    const b = this.batch;
    const m = new Matrix4().compose(new Vector3(i.x, i.y, i.z), turn(i), new Vector3(1, 1, 1));
    if (i.shape === 'box') {
      b.add(i.material, new BoxGeometry(i.w, i.h, i.d), i.color, m, new Vector3(i.x, i.y, i.z));
      return;
    }
    const uv = new Vector3(i.x, i.y, i.z);
    if (i.shape === 'cylinder') b.add(i.material, new CylinderGeometry(i.top, i.w, i.h, i.sides), i.color, m, uv);
    else if (i.shape === 'dome') b.add(i.material, new SphereGeometry(1, i.sides, 8, 0, Math.PI * 2, 0, Math.PI / 2).scale(i.w, i.h, i.w), i.color, m, uv);
    else if (i.shape === 'prism') b.add(i.material, gableEnds(i.w, i.h, i.d), i.color, m, uv);
    else if (i.shape === 'facade') b.addMapped(i.material, windowWalls(i.w, i.h, i.d, i.material === 'capiz' ? 3.6 : 4, Math.floor(this.random() * 4) * 4), i.color, m);
    else this.leaves(i);
  }

  private leaves(i: Item): void {
    const r = this.random;
    const n = i.sides;
    const pos = new Float32Array(n * 18);
    const nor = new Float32Array(n * 18);
    const uv = new Float32Array(n * 12);
    const col = new Float32Array(n * 18);
    const base = new Color(i.color);
    const c = new Vector3();
    const u = new Vector3();
    const v = new Vector3();
    const q = new Quaternion();
    const size = Math.max(0.16, Math.min(0.85, i.w * 0.42));
    for (let k = 0; k < n; k++) {
      // Mostly near the surface of the ball, facing outwards: that reads as volume.
      c.set(r() * 2 - 1, r() * 2 - 1, r() * 2 - 1).normalize();
      const out = c.clone();
      const depth = 0.55 + 0.45 * Math.sqrt(r());
      q.setFromEuler(new Euler(r() * 6.3, r() * 6.3, r() * 6.3));
      u.set(size / 2, 0, 0).applyQuaternion(q);
      v.set(0, size / 2, 0).applyQuaternion(q);
      c.set(i.x + out.x * i.w * depth, i.y + out.y * i.h * depth, i.z + out.z * i.w * depth);
      const tone = (0.5 + 0.5 * depth * (0.6 + 0.4 * out.y)) * (0.8 + r() * 0.4);
      [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]].forEach(([a, e], j) => {
        const o = (k * 6 + j) * 3;
        pos.set([c.x + u.x * (a as number) + v.x * (e as number), c.y + u.y * (a as number) + v.y * (e as number), c.z + u.z * (a as number) + v.z * (e as number)], o);
        nor.set([out.x, Math.abs(out.y) * 0.6 + 0.4, out.z], o);
        col.set([base.r * tone, base.g * tone, base.b * tone], o);
        uv.set([((a as number) + 1) / 2, ((e as number) + 1) / 2], (k * 6 + j) * 2);
      });
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(pos, 3));
    g.setAttribute('normal', new BufferAttribute(nor, 3));
    g.setAttribute('uv', new BufferAttribute(uv, 2));
    g.setAttribute('color', new BufferAttribute(col, 3));
    this.batch.addMapped('leaf', g, null);
  }

  private wire(w: PlacedWire): void {
    const a = new Vector3(w.a.x, w.a.y, w.a.z);
    const b = new Vector3(w.b.x, w.b.y, w.b.z);
    if (w.flags !== 'none') this.wires.push({ a, b, sag: w.sag, r: 0.013, dressed: true });
    if (w.flags === 'washing') { hangWashing(this.batch, a, b, w.sag, this.random); return; }
    if (w.flags === 'none') { this.wires.push({ a, b, sag: w.sag, r: 0.013 }); return; }
    const at = (f: number): Vector3 => { const p = new Vector3().lerpVectors(a, b, f); p.y -= w.sag * 4 * f * (1 - f); return p; };
    this.batch.add('rubber#nocast', new TubeGeometry(new CatmullRomCurve3([0, 0.25, 0.5, 0.75, 1].map(at)), 12, 0.013, 3), '#1c1a18');
    const length = a.distanceTo(b);
    const n = w.flags === 'fiesta' ? Math.round(length / 0.7) : w.flags === 'lanterns' ? Math.max(2, Math.round(length / 2.4)) : 0;
    for (let i = 1; i < n; i++) {
      const p = at(i / n);
      if (w.flags === 'fiesta') {
        const yaw = Math.atan2(-(b.z - a.z), b.x - a.x);
        const m = new Matrix4().compose(p, new Quaternion().setFromEuler(new Euler((this.random() - 0.5) * 0.4, yaw, 0)), new Vector3(1, 1, 1));
        this.batch.addMapped('laundry#nocast', pennant(yaw, i, m), FIESTA[i % FIESTA.length] as string);
      } else {
        // Capiz-shell star lantern: two crossed diamonds that glow.
        const m = new Matrix4().makeTranslation(p.x, p.y - 0.4, p.z);
        this.batch.add('glow#nocast', new SphereGeometry(0.2, 5, 2), i % 2 ? '#ffb45a' : '#ffd9a0', m);
        this.batch.add('rubber#nocast', new CylinderGeometry(0.006, 0.006, 0.24, 3), '#1c1a18', new Matrix4().makeTranslation(p.x, p.y - 0.1, p.z));
      }
    }
  }

  private sign(s: StagePlan['kit']['signs'][number]): void {
    const map = signTexture({ lines: s.lines, ...(s.sub ? { sub: s.sub } : {}), bg: s.bg, fg: s.fg, aspect: s.w / s.h });
    const m = new Mesh(new PlaneGeometry(s.w, s.h), new MeshBasicMaterial({ map, color: new Color(0.8, 0.8, 0.8) }));
    m.position.set(s.x, s.y, s.z);
    m.rotation.y = s.yaw;
    this.group.add(m);
  }

  private bounds(L = 80): void {
    const H = 60;
    for (const s of [-1, 1]) {
      this.physics.addStaticBox({ x: 0, y: H / 2, z: s * (L + 1) }, { x: L + 2, y: H, z: 1 }, 'concrete', undefined, Layer.BOUNDS);
      this.physics.addStaticBox({ x: s * (L + 1), y: H / 2, z: 0 }, { x: 1, y: H, z: L + 2 }, 'concrete', undefined, Layer.BOUNDS);
    }
    this.physics.addStaticBox({ x: 0, y: 60, z: 0 }, { x: L + 2, y: 1, z: L + 2 }, 'concrete', undefined, Layer.BOUNDS);
  }

  // ------------------------------------------------------------------ breakables

  private props(): void {
    const { rubble, splinter, wood } = this.mats;
    const tile = this.table.tile as Material;
    const adobe = this.table.adobe as Material;
    const D = this.destruction;
    D.define({
      id: 'jar', hp: 16, density: 26, surface: 'concrete', exterior: tile, interior: rubble,
      parts: [
        { poly: cylinderPoly(0.27, 0.42, 12, new Vector3(0, 0.23, 0)), pieces: 5, color: [0.62, 0.42, 0.34] },
        { poly: cylinderPoly(0.34, 0.24, 12, new Vector3(0, 0.55, 0)), pieces: 5, color: [0.7, 0.47, 0.37] },
        { poly: cylinderPoly(0.2, 0.16, 12, new Vector3(0, 0.75, 0)), pieces: 2, color: [0.55, 0.37, 0.3] },
      ],
    });
    D.define({
      id: 'planter', hp: 190, density: 60, surface: 'concrete', cover: true, exterior: adobe, interior: rubble,
      parts: [
        { poly: boxPoly(2.4, 0.86, 0.95, new Vector3(0, 0.43, 0)), pieces: 11, color: [0.95, 0.9, 0.8] },
        { poly: boxPoly(2.6, 0.16, 1.15, new Vector3(0, 0.94, 0)), pieces: 6, color: [1, 0.97, 0.9] },
      ],
    });
    const red: [number, number, number] = [0.42, 0.1, 0.08];
    const wheel = (x: number, z: number): { poly: ReturnType<typeof boxPoly>; pieces: number; color: [number, number, number] } =>
      ({ poly: cylinderPoly(0.62, 0.09, 14).map((f) => ({ ...f, normal: new Vector3(f.normal.y, f.normal.x, -f.normal.z), verts: f.verts.map((p) => new Vector3(p.y + x, p.x + 0.62, -p.z + z)) })), pieces: 4, color: [0.5, 0.36, 0.24] });
    D.define({
      id: 'kalesa', hp: 120, density: 20, surface: 'wood', cover: true, exterior: wood, interior: splinter,
      parts: [
        wheel(-0.76, 0.1), wheel(0.76, 0.1),
        { poly: boxPoly(1.25, 0.7, 1.35, new Vector3(0, 0.98, 0.1)), pieces: 7, color: red },
        { poly: boxPoly(1.25, 0.95, 0.12, new Vector3(0, 1.75, -0.56)), pieces: 3, color: red },
        { poly: boxPoly(1.45, 0.09, 1.7, new Vector3(0, 2.26, 0.12)), pieces: 4, color: [0.12, 0.11, 0.11] },
        { poly: boxPoly(0.07, 1, 0.07, new Vector3(-0.6, 1.78, 0.72)), pieces: 1, color: [0.75, 0.6, 0.3] },
        { poly: boxPoly(0.07, 1, 0.07, new Vector3(0.6, 1.78, 0.72)), pieces: 1, color: [0.75, 0.6, 0.3] },
        { poly: boxPoly(0.07, 0.07, 1.9, new Vector3(-0.42, 0.72, 1.6)), pieces: 2, color: [0.6, 0.42, 0.25] },
        { poly: boxPoly(0.07, 0.07, 1.9, new Vector3(0.42, 0.72, 1.6)), pieces: 2, color: [0.6, 0.42, 0.25] },
      ],
    });
  }
}


/** Only the two triangular ends of a gable: roof slabs cover the rest. */
function gableEnds(w: number, h: number, d: number): BufferGeometry {
  const [x, y, z] = [w / 2, h / 2, d / 2];
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array([
    x, -y, z, x, -y, -z, x, y, 0,
    -x, -y, -z, -x, -y, z, -x, y, 0,
    -x, -y, z, x, -y, z, x, y, 0, -x, -y, z, x, y, 0, -x, y, 0,
    x, -y, -z, -x, -y, -z, -x, y, 0, x, -y, -z, -x, y, 0, x, y, 0,
  ]), 3));
  g.computeVertexNormals();
  return g;
}

/** Four walls whose windows always come out whole. `tall` is the height of one storey in the picture. */
function windowWalls(w: number, h: number, d: number, tall: number, shift: number): BufferGeometry {
  const pos: number[] = [];
  const nor: number[] = [];
  const uv: number[] = [];
  const side = (len: number, at: (s: number, y: number) => [number, number, number], n: [number, number, number]): void => {
    const u = Math.max(1, Math.round(len / 4)) * 4;
    for (const [a, b] of [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]] as const) {
      pos.push(...at((a - 0.5) * len, (b - 0.5) * h));
      nor.push(...n);
      uv.push(shift + a * u, b * tall);
    }
  };
  side(w, (s, y) => [s, y, d / 2], [0, 0, 1]);
  side(w, (s, y) => [-s, y, -d / 2], [0, 0, -1]);
  side(d, (s, y) => [w / 2, y, -s], [1, 0, 0]);
  side(d, (s, y) => [-w / 2, y, s], [-1, 0, 0]);
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  g.setAttribute('normal', new BufferAttribute(new Float32Array(nor), 3));
  g.setAttribute('uv', new BufferAttribute(new Float32Array(uv), 2));
  return g;
}
