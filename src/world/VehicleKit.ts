import {
  BufferGeometry, CatmullRomCurve3, CylinderGeometry, Euler, ExtrudeGeometry, Float32BufferAttribute, LatheGeometry, Matrix4, type Path, Quaternion, type Shape,
  ShapeUtils, SphereGeometry, TubeGeometry, Vector2, Vector3,
} from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { toCreasedNormals } from 'three/addons/utils/BufferGeometryUtils.js';
import type { Batcher } from './Batcher';

/** Modelling and signwriting tools shared by the street vehicles. */
export type P2 = [number, number];
export type P3 = [number, number, number];

export const CHROME = '#f4f6f7';
export const DARK = '#1b1e21';
/** Rotations that point a lathed part's axis forwards or backwards. */
export const LATHE_FWD = new Euler(-Math.PI / 2, 0, 0);
export const LATHE_BACK = new Euler(Math.PI / 2, 0, 0);

export const LETTERS = '"Arial Black", Impact, "Helvetica Neue", Arial, sans-serif';

export function fitText(g: CanvasRenderingContext2D, text: string, size: number, maxWidth: number, style = 'italic 900'): number {
  g.font = `${style} ${size}px ${LETTERS}`;
  const w = g.measureText(text).width;
  const s = w > maxWidth ? (size * maxWidth) / w : size;
  g.font = `${style} ${s}px ${LETTERS}`;
  return s;
}

/** Signwriter lettering: drop shadow, dark outline, bright inline and a chrome-style gradient fill. */
export function lettering(g: CanvasRenderingContext2D, text: string, x: number, y: number, size: number, maxWidth: number, top: string, bottom: string): void {
  const s = fitText(g, text, size, maxWidth);
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.lineJoin = 'round';
  g.fillStyle = 'rgba(0,0,0,.5)';
  g.fillText(text, x + s * 0.06, y + s * 0.07);
  g.strokeStyle = '#14100c';
  g.lineWidth = s * 0.17;
  g.strokeText(text, x, y);
  g.strokeStyle = '#fff6da';
  g.lineWidth = s * 0.07;
  g.strokeText(text, x, y);
  const grad = g.createLinearGradient(0, y - s * 0.4, 0, y + s * 0.4);
  grad.addColorStop(0, top);
  grad.addColorStop(0.48, '#fffbe6');
  grad.addColorStop(0.52, bottom);
  grad.addColorStop(1, top);
  g.fillStyle = grad;
  g.fillText(text, x, y);
}

export function star(g: CanvasRenderingContext2D, x: number, y: number, r: number, color: string): void {
  g.beginPath();
  for (let i = 0; i < 10; i++) {
    const a = (i / 10) * Math.PI * 2 - Math.PI / 2;
    const q = i % 2 ? r * 0.42 : r;
    g.lineTo(x + Math.cos(a) * q, y + Math.sin(a) * q);
  }
  g.closePath();
  g.fillStyle = color;
  g.fill();
}

/** Skins a closed outline through several stations along Z. Winding is corrected from the signed volume. */
export function loft(stations: { z: number; outline: P2[] }[], crease = 0.6): BufferGeometry {
  const n = stations[0]!.outline.length;
  const pos: number[] = [];
  for (const s of stations) for (const [x, y] of s.outline) pos.push(x, y, s.z);
  const idx: number[] = [];
  for (let i = 0; i < stations.length - 1; i++) {
    for (let k = 0; k < n; k++) {
      const a = i * n + k;
      const b = i * n + ((k + 1) % n);
      idx.push(a, b, a + n, b, b + n, a + n);
    }
  }
  const cap = (station: number, flip: boolean): void => {
    const pts = stations[station]!.outline.map(([x, y]) => new Vector2(x, y));
    const ccw = !ShapeUtils.isClockWise(pts);
    for (const [a, b, c] of ShapeUtils.triangulateShape(pts, []) as [number, number, number][]) {
      const o = station * n;
      // triangulateShape preserves the outline's own winding.
      if (flip === ccw) idx.push(o + a, o + b, o + c);
      else idx.push(o + c, o + b, o + a);
    }
  };
  const forward = stations[stations.length - 1]!.z > stations[0]!.z;
  const ccw = !ShapeUtils.isClockWise(stations[0]!.outline.map(([x, y]) => new Vector2(x, y)));
  if (forward !== ccw) for (let i = 0; i < idx.length; i += 3) [idx[i], idx[i + 1]] = [idx[i + 1]!, idx[i]!];
  cap(stations.length - 1, forward);
  cap(0, !forward);
  const g = new BufferGeometry();
  g.setAttribute('position', new Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  return toCreasedNormals(g, crease);
}

/** Rounded rectangle, optionally crowned along the top edge, always with the same point count. */
export function roundRect(w: number, y0: number, y1: number, r: number, crown = 0, cx = 0): P2[] {
  const out: P2[] = [];
  const corner = (x: number, y: number, a0: number): void => {
    for (let i = 0; i <= 4; i++) {
      const a = a0 + (i / 4) * (Math.PI / 2);
      out.push([x + Math.cos(a) * r, y + Math.sin(a) * r]);
    }
  };
  corner(w / 2 - r, y1 - r, 0);
  for (let i = 1; i < 6; i++) out.push([(w / 2 - r) * (1 - i / 3), y1]);
  corner(-w / 2 + r, y1 - r, Math.PI / 2);
  corner(-w / 2 + r, y0 + r, Math.PI);
  corner(w / 2 - r, y0 + r, Math.PI * 1.5);
  const mid = (y0 + y1) / 2;
  return out.map(([x, y]) => [x + cx, y > mid ? y + crown * (1 - (x / (w / 2)) ** 2) : y]);
}

export function roundedPath<T extends Path>(p: T, x0: number, y0: number, x1: number, y1: number, r: number): T {
  p.moveTo(x0 + r, y0);
  p.lineTo(x1 - r, y0);
  p.absarc(x1 - r, y0 + r, r, -Math.PI / 2, 0, false);
  p.lineTo(x1, y1 - r);
  p.absarc(x1 - r, y1 - r, r, 0, Math.PI / 2, false);
  p.lineTo(x0 + r, y1);
  p.absarc(x0 + r, y1 - r, r, Math.PI / 2, Math.PI, false);
  p.lineTo(x0, y0 + r);
  p.absarc(x0 + r, y0 + r, r, Math.PI, Math.PI * 1.5, false);
  return p;
}

/** Part builders that feed a batch in the vehicle's local space. */
export function vehicleKit(b: Batcher) {
  const mat = (px: number, py: number, pz: number, rot?: Euler, scale = new Vector3(1, 1, 1)): Matrix4 =>
    new Matrix4().compose(new Vector3(px, py, pz), rot ? new Quaternion().setFromEuler(rot) : new Quaternion(), scale);
  const rbox = (m: string, px: number, py: number, pz: number, w: number, h: number, d: number, color: string, r = 0.02, rot?: Euler): void => {
    b.add(m, new RoundedBoxGeometry(w, h, d, Math.min(w, h, d) > 0.06 ? 2 : 1, Math.min(r, w / 2.01, h / 2.01, d / 2.01)), color, mat(px, py, pz, rot));
  };
  const rod = (m: string, a: P3, c: P3, r: number, color: string, sides = r < 0.02 ? 6 : 8): void => {
    const from = new Vector3(...a);
    const d = new Vector3(...c).sub(from);
    const len = d.length();
    const q = new Quaternion().setFromUnitVectors(new Vector3(0, 1, 0), d.clone().divideScalar(len));
    b.add(m, new CylinderGeometry(r, r, len, sides), color, new Matrix4().compose(from.addScaledVector(d, 0.5), q, new Vector3(1, 1, 1)));
  };
  const pipe = (m: string, pts: P3[], r: number, color: string, segments = 20, closed = false): void => {
    b.add(m, new TubeGeometry(new CatmullRomCurve3(pts.map((p) => new Vector3(...p)), closed, 'catmullrom', 0.35), segments, r, r < 0.02 ? 6 : 8, closed), color);
  };
  /** Extrudes a (z, y) profile across X, centred on px. */
  const slab = (m: string, shape: Shape, px: number, thick: number, color: string, bevel = 0.008): void => {
    const t = thick - bevel * 2;
    const g = new ExtrudeGeometry(shape, { depth: t, bevelEnabled: bevel > 0, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 1, curveSegments: 6 });
    const to = new Matrix4().makeBasis(new Vector3(0, 0, 1), new Vector3(0, 1, 0), new Vector3(-1, 0, 0)).setPosition(px + t / 2, 0, 0);
    b.add(m, toCreasedNormals(g, 0.6), color, to);
  };
  /** Extrudes an (x, y) profile along Z, centred on pz. */
  const plate = (m: string, shape: Shape, pz: number, thick: number, color: string, bevel = 0.008, tilt = 0, pivotY = 0): void => {
    const t = thick - bevel * 2;
    const g = new ExtrudeGeometry(shape, { depth: t, bevelEnabled: bevel > 0, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 1, curveSegments: 6 });
    g.translate(0, -pivotY, -t / 2);
    b.add(m, toCreasedNormals(g, 0.6), color, mat(0, pivotY, pz, new Euler(tilt, 0, 0)));
  };
  /** Round lamp with a chrome bezel and a domed lens. */
  const lamp = (px: number, py: number, pz: number, r: number, color: string, back = false, glow = true): void => {
    const rot = back ? LATHE_BACK : LATHE_FWD;
    const bezel = new LatheGeometry([[0.2, -0.9], [0.75, -0.62], [1.02, -0.1], [1.2, 0.08], [1.2, 0.2], [1.06, 0.26], [0.96, 0.16]].map(([a, c]) => new Vector2(a! * r, c! * r)), r > 0.06 ? 20 : 12);
    b.add('chrome#detail', bezel, CHROME, mat(px, py, pz, rot));
    b.add(glow ? 'glow#nocast' : 'autoPaint#nocast', new SphereGeometry(r, r > 0.06 ? 16 : 10, 4, 0, Math.PI * 2, 0, Math.PI / 2), color, mat(px, py, pz, rot, new Vector3(1, 0.32, 1)));
  };

  return { mat, rbox, rod, pipe, slab, plate, lamp };
}
