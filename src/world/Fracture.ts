import { BufferAttribute, BufferGeometry, Vector3 } from 'three';
import { mulberry32 } from '../core/math';

/** Convex polyhedron as a face list. `interior` marks faces created by a fracture cut. */
export interface Face {
  verts: Vector3[];
  normal: Vector3;
  interior: boolean;
}
export type Poly = Face[];

const EPS = 1e-5;

function face(verts: Vector3[], interior = false): Face {
  const n = new Vector3();
  // Newell's method: stable even for slivers.
  for (let i = 0; i < verts.length; i++) {
    const a = verts[i] as Vector3;
    const b = verts[(i + 1) % verts.length] as Vector3;
    n.x += (a.y - b.y) * (a.z + b.z);
    n.y += (a.z - b.z) * (a.x + b.x);
    n.z += (a.x - b.x) * (a.y + b.y);
  }
  return { verts, normal: n.normalize(), interior };
}

/** Extrudes a convex, counter-clockwise XY profile along Z (centred). */
export function prismPoly(profile: [number, number][], length: number, offset = new Vector3()): Poly {
  const h = length / 2;
  const at = (p: [number, number], z: number): Vector3 => new Vector3(p[0], p[1], z).add(offset);
  const poly: Poly = [
    face(profile.map((p) => at(p, h))),
    face([...profile].reverse().map((p) => at(p, -h))),
  ];
  for (let i = 0; i < profile.length; i++) {
    const a = profile[i] as [number, number];
    const b = profile[(i + 1) % profile.length] as [number, number];
    poly.push(face([at(a, -h), at(b, -h), at(b, h), at(a, h)]));
  }
  return poly;
}

export function boxPoly(w: number, h: number, d: number, offset = new Vector3()): Poly {
  return prismPoly([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]], d, offset);
}

/** Vertical cylinder approximated by an n-gon prism. */
export function cylinderPoly(radius: number, height: number, sides: number, offset = new Vector3()): Poly {
  const ring: [number, number][] = [];
  for (let i = 0; i < sides; i++) {
    const a = (i / sides) * Math.PI * 2;
    ring.push([Math.cos(a) * radius, Math.sin(a) * radius]);
  }
  return prismPoly(ring, height).map((f) =>
    face(f.verts.map((v) => new Vector3(v.x, v.z, -v.y).add(offset))),
  );
}

/** Keeps the part of `poly` on the negative side of the plane, capping the cut with an interior face. */
export function clipPoly(poly: Poly, normal: Vector3, constant: number): Poly {
  const out: Poly = [];
  const cap: Vector3[] = [];
  for (const f of poly) {
    const kept: Vector3[] = [];
    for (let i = 0; i < f.verts.length; i++) {
      const a = f.verts[i] as Vector3;
      const b = f.verts[(i + 1) % f.verts.length] as Vector3;
      const da = a.dot(normal) - constant;
      const db = b.dot(normal) - constant;
      if (da <= EPS) kept.push(a);
      if ((da < -EPS && db > EPS) || (da > EPS && db < -EPS)) {
        const p = new Vector3().lerpVectors(a, b, da / (da - db));
        kept.push(p);
        cap.push(p);
      } else if (Math.abs(da) <= EPS) {
        cap.push(a);
      }
    }
    if (kept.length >= 3) out.push({ verts: kept, normal: f.normal, interior: f.interior });
  }
  const unique: Vector3[] = [];
  for (const p of cap) if (!unique.some((q) => q.distanceToSquared(p) < 1e-8)) unique.push(p);
  if (unique.length >= 3 && out.length > 0) {
    const c = unique.reduce((s, p) => s.add(p), new Vector3()).divideScalar(unique.length);
    const u = new Vector3().subVectors(unique[0] as Vector3, c).normalize();
    const v = new Vector3().crossVectors(normal, u);
    const ang = (p: Vector3): number => Math.atan2(new Vector3().subVectors(p, c).dot(v), new Vector3().subVectors(p, c).dot(u));
    unique.sort((a, b) => ang(a) - ang(b));
    out.push({ verts: unique, normal: normal.clone(), interior: true });
  }
  return out;
}

export function polyBounds(polys: Poly[]): { min: Vector3; max: Vector3 } {
  const min = new Vector3(Infinity, Infinity, Infinity);
  const max = new Vector3(-Infinity, -Infinity, -Infinity);
  for (const p of polys) for (const f of p) for (const v of f.verts) { min.min(v); max.max(v); }
  return { min, max };
}

/** Voronoi fracture: each seed keeps the region closer to it than to any other seed. */
export function voronoi(poly: Poly, pieces: number, seed: number): Poly[] {
  if (pieces <= 1) return [poly];
  const rnd = mulberry32(seed);
  const { min, max } = polyBounds([poly]);
  const seeds = Array.from({ length: pieces }, () => new Vector3(
    min.x + (max.x - min.x) * rnd(), min.y + (max.y - min.y) * rnd(), min.z + (max.z - min.z) * rnd(),
  ));
  const cells: Poly[] = [];
  seeds.forEach((s, i) => {
    let cell = poly;
    seeds.forEach((o, j) => {
      if (i === j || cell.length === 0) return;
      const n = new Vector3().subVectors(o, s);
      if (n.lengthSq() < 1e-8) return;
      n.normalize();
      const mid = new Vector3().addVectors(o, s).multiplyScalar(0.5);
      cell = clipPoly(cell, n, mid.dot(n));
    });
    if (cell.length >= 4) cells.push(cell);
  });
  return cells;
}

export interface UVRule {
  /** 'metres' gives world-scale tiling UVs; 'sign' maps the XY bounds to 0..1 so pieces keep their share of the artwork. */
  mode: 'metres' | 'sign';
  width: number;
  height: number;
}

/**
 * Builds a render geometry with group 0 = original surface, group 1 = fracture interior.
 * UVs come from the un-fractured position, so chunks line up with the intact prop exactly.
 */
export function polysToGeometry(polys: Poly[], center: Vector3, uv: UVRule, colors: [number, number, number][]): BufferGeometry {
  const pos: number[] = [];
  const nor: number[] = [];
  const tex: number[] = [];
  const col: number[] = [];
  const geo = new BufferGeometry();
  let start = 0;
  for (const interior of [false, true]) {
    polys.forEach((poly, pi) => {
      const c = colors[pi] ?? [1, 1, 1];
      for (const f of poly) {
        if (f.interior !== interior) continue;
        for (let i = 1; i < f.verts.length - 1; i++) {
          for (const v of [f.verts[0], f.verts[i], f.verts[i + 1]] as Vector3[]) {
            pos.push(v.x - center.x, v.y - center.y, v.z - center.z);
            nor.push(f.normal.x, f.normal.y, f.normal.z);
            col.push(c[0], c[1], c[2]);
            if (uv.mode === 'sign' && !interior) {
              const flip = f.normal.z < -0.5 ? -1 : 1;
              tex.push(0.5 + (flip * v.x) / uv.width, 0.5 + v.y / uv.height);
            } else {
              const ax = Math.abs(f.normal.x);
              const ay = Math.abs(f.normal.y);
              const az = Math.abs(f.normal.z);
              if (ax >= ay && ax >= az) tex.push(v.z, v.y);
              else if (ay >= az) tex.push(v.x, v.z);
              else tex.push(v.x, v.y);
            }
          }
        }
      }
    });
    const count = pos.length / 3 - start;
    if (count > 0) geo.addGroup(start, count, interior ? 1 : 0);
    start = pos.length / 3;
  }
  geo.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  geo.setAttribute('normal', new BufferAttribute(new Float32Array(nor), 3));
  geo.setAttribute('uv', new BufferAttribute(new Float32Array(tex), 2));
  geo.setAttribute('color', new BufferAttribute(new Float32Array(col), 3));
  geo.computeBoundingSphere();
  return geo;
}

export function polyCentroid(poly: Poly): Vector3 {
  const c = new Vector3();
  let n = 0;
  for (const f of poly) for (const v of f.verts) { c.add(v); n++; }
  return c.divideScalar(Math.max(1, n));
}

export function polyPoints(poly: Poly, center: Vector3): Float32Array {
  const seen = new Set<string>();
  const out: number[] = [];
  for (const f of poly) {
    for (const v of f.verts) {
      const k = `${v.x.toFixed(3)},${v.y.toFixed(3)},${v.z.toFixed(3)}`;
      if (seen.has(k)) continue;
      seen.add(k);
      out.push(v.x - center.x, v.y - center.y, v.z - center.z);
    }
  }
  return new Float32Array(out);
}

/** Convex volume via the divergence theorem. */
export function polyVolume(poly: Poly): number {
  let v = 0;
  for (const f of poly) {
    const a = f.verts[0] as Vector3;
    for (let i = 1; i < f.verts.length - 1; i++) {
      v += a.dot(new Vector3().crossVectors(f.verts[i] as Vector3, f.verts[i + 1] as Vector3)) / 6;
    }
  }
  return Math.abs(v);
}
