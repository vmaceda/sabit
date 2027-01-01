import { BoxGeometry, BufferAttribute, BufferGeometry, Color, Euler, Group, Material, Matrix4, Mesh, Quaternion, Vector3 } from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

/** Writes UVs in metres by projecting each triangle along its dominant normal axis. Geometry must be non-indexed. */
export function metreUVs(geo: BufferGeometry, offset = new Vector3()): void {
  const p = geo.getAttribute('position');
  const uv = new Float32Array(p.count * 2);
  const a = new Vector3();
  const b = new Vector3();
  const c = new Vector3();
  const n = new Vector3();
  for (let i = 0; i < p.count; i += 3) {
    a.fromBufferAttribute(p, i);
    b.fromBufferAttribute(p, i + 1);
    c.fromBufferAttribute(p, i + 2);
    n.subVectors(b, a).cross(c.sub(a));
    const ax = Math.abs(n.x);
    const ay = Math.abs(n.y);
    const az = Math.abs(n.z);
    for (let k = 0; k < 3; k++) {
      const x = p.getX(i + k) + offset.x;
      const y = p.getY(i + k) + offset.y;
      const z = p.getZ(i + k) + offset.z;
      const o = (i + k) * 2;
      if (ay > ax && ay > az) { uv[o] = x; uv[o + 1] = z; }
      else if (ax > az) { uv[o] = z; uv[o + 1] = y; }
      else { uv[o] = x; uv[o + 1] = y; }
    }
  }
  geo.setAttribute('uv', new BufferAttribute(uv, 2));
}

/** Strips a geometry to position/normal/uv/color, non-indexed, so anything can be merged with anything. */
export function normalizeGeometry(src: BufferGeometry, color: Color | null, uvOffset?: Vector3): BufferGeometry {
  const g = src.index ? src.toNonIndexed() : src.clone();
  if (!g.getAttribute('normal')) g.computeVertexNormals();
  for (const name of Object.keys(g.attributes)) if (name !== 'position' && name !== 'normal') g.deleteAttribute(name);
  g.clearGroups();
  g.morphAttributes = {};
  metreUVs(g, uvOffset);
  if (color) {
    const n = g.getAttribute('position').count;
    const c = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) color.toArray(c, i * 3);
    g.setAttribute('color', new BufferAttribute(c, 3));
  }
  return g;
}

const UNIT = new Vector3(1, 1, 1);

/** Collects static geometry by material and merges each bucket into a single draw call. */
export class Batcher {
  /** Placement frame applied to everything added, so vehicles can be authored in local space. */
  readonly frame = new Matrix4();
  readonly frameQuat = new Quaternion();
  /** Optional brightness by local position, for baked-in grime. */
  shade: ((x: number, y: number, z: number) => number) | null = null;
  private readonly buckets = new Map<string, BufferGeometry[]>();

  setFrame(x: number, y: number, z: number, yaw: number): void {
    this.frameQuat.setFromEuler(new Euler(0, yaw, 0));
    this.frame.compose(new Vector3(x, y, z), this.frameQuat, UNIT);
  }

  resetFrame(): void {
    this.frame.identity();
    this.frameQuat.identity();
  }

  add(material: string, geo: BufferGeometry, color: string | Color, matrix?: Matrix4, uvOffset?: Vector3): void {
    const g = normalizeGeometry(geo, color instanceof Color ? color : new Color(color), uvOffset);
    if (matrix) g.applyMatrix4(matrix);
    if (this.shade) {
      const p = g.getAttribute('position');
      const c = g.getAttribute('color');
      for (let i = 0; i < p.count; i++) {
        const k = this.shade(p.getX(i), p.getY(i), p.getZ(i));
        c.setXYZ(i, c.getX(i) * k, c.getY(i) * k, c.getZ(i) * k);
      }
    }
    g.applyMatrix4(this.frame);
    const list = this.buckets.get(material) ?? [];
    list.push(g);
    this.buckets.set(material, list);
  }

  box(material: string, x: number, y: number, z: number, w: number, h: number, d: number, color: string | Color, rot?: Euler, uvOffset?: Vector3): void {
    const m = new Matrix4().compose(new Vector3(x, y, z), rot ? new Quaternion().setFromEuler(rot) : new Quaternion(), UNIT);
    this.add(material, new BoxGeometry(w, h, d), color, m, uvOffset ?? new Vector3(x, y, z));
  }

  /** Like add, for geometry that brings its own texture coordinates and perhaps its own vertex colours. */
  addMapped(material: string, geo: BufferGeometry, color: string | null, matrix?: Matrix4): void {
    const g = geo.index ? geo.toNonIndexed() : geo.clone();
    if (color) {
      const n = g.getAttribute('position').count;
      const c = new Float32Array(n * 3);
      const col = new Color(color);
      for (let i = 0; i < n; i++) col.toArray(c, i * 3);
      g.setAttribute('color', new BufferAttribute(c, 3));
    }
    for (const name of Object.keys(g.attributes)) if (!['position', 'normal', 'uv', 'color'].includes(name)) g.deleteAttribute(name);
    if (matrix) g.applyMatrix4(matrix);
    g.applyMatrix4(this.frame);
    const list = this.buckets.get(material) ?? [];
    list.push(g);
    this.buckets.set(material, list);
  }

  /** Square bar between two points. */
  beam(material: string, a: Vector3, b: Vector3, thickness: number, color: string): void {
    const d = new Vector3().subVectors(b, a);
    const len = d.length();
    const q = new Quaternion().setFromUnitVectors(new Vector3(0, 0, 1), d.divideScalar(len));
    const m = new Matrix4().compose(new Vector3().addVectors(a, b).multiplyScalar(0.5), q, UNIT);
    this.add(material, new BoxGeometry(thickness, thickness, len), color, m);
  }

  /** Bucket names may end in "#nocast" to opt out of shadow casting, or "#detail" to also be hidden far away. */
  build(materials: Record<string, Material>): Group {
    const group = new Group();
    for (const [key, list] of this.buckets) {
      const [name, flag] = key.split('#') as [string, string | undefined];
      const mat = materials[name];
      if (!mat) throw new Error(`No material for batch "${name}"`);
      const merged = mergeGeometries(list, false);
      const mesh = new Mesh(merged, mat);
      mesh.name = name;
      mesh.castShadow = flag === undefined;
      mesh.userData.detail = flag === 'detail';
      mesh.receiveShadow = true;
      mesh.matrixAutoUpdate = false;
      group.add(mesh);
      for (const g of list) g.dispose();
    }
    this.buckets.clear();
    return group;
  }
}
