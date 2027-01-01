import {
  BufferAttribute, BufferGeometry, DoubleSide, Group, Mesh, MeshStandardMaterial, Vector3,
} from 'three';

/** Nose to tail, metres. */
export const LENGTH = 4.9;
const HINGE = 1.32;
const MOUTH = 2.18;

type V3 = [number, number, number];

/** Collects faces with a colour at every corner. */
class Shape {
  private readonly pos: number[] = [];
  private readonly col: number[] = [];
  private readonly idx: number[] = [];

  point(p: V3, c: V3): number { this.pos.push(...p); this.col.push(...c); return this.pos.length / 3 - 1; }
  face(a: number, b: number, c: number): void { this.idx.push(a, b, c); }
  /** A fin with some thickness: its outline lies in a plane, its middle line stands out on both sides. */
  fin(outline: V3[], thick: V3, top: V3, tip: V3): void {
    const mid = outline.reduce<V3>((a, p) => [a[0] + p[0] / outline.length, a[1] + p[1] / outline.length, a[2] + p[2] / outline.length], [0, 0, 0]);
    for (const s of [1, -1]) {
      const m = this.point([mid[0] + thick[0] * s, mid[1] + thick[1] * s, mid[2] + thick[2] * s], top);
      const ring = outline.map((p, i) => this.point(p, i === 1 || i === 2 ? tip : top));
      ring.forEach((r, i) => { const n = ring[(i + 1) % ring.length] as number; if (s > 0) this.face(m, r, n); else this.face(m, n, r); });
    }
  }

  build(): BufferGeometry {
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array(this.pos), 3));
    g.setAttribute('color', new BufferAttribute(new Float32Array(this.col), 3));
    g.setIndex(this.idx);
    g.computeVertexNormals();
    return g;
  }
}

/** Half the height above and below the middle line and half the width, along the body. z runs forward. */
const RINGS: [number, number, number, number][] = [
  // z, up, down, wide
  [2.45, 0.02, 0.03, 0.03], [2.38, 0.1, 0.09, 0.13], [2.22, 0.18, 0.15, 0.24], [2.0, 0.26, 0.23, 0.34], [1.7, 0.35, 0.33, 0.43], [HINGE, 0.44, 0.43, 0.5],
  [0.9, 0.53, 0.53, 0.56], [0.45, 0.59, 0.6, 0.59], [0, 0.58, 0.6, 0.56], [-0.45, 0.5, 0.52, 0.47], [-0.9, 0.38, 0.39, 0.35], [-1.3, 0.26, 0.26, 0.24], [-1.65, 0.15, 0.15, 0.17], [-1.9, 0.09, 0.09, 0.15], [-2.08, 0.08, 0.08, 0.08],
];
const BACK: V3 = [0.032, 0.039, 0.046];
const FLANK: V3 = [0.075, 0.088, 0.098];
const BELLY: V3 = [0.46, 0.47, 0.45];
const GUMS: V3 = [0.34, 0.07, 0.07];
const TOOTH: V3 = [0.92, 0.9, 0.84];
const AROUND = 22;
const mix = (a: V3, b: V3, k: number): V3 => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
const clamp01 = (v: number): number => Math.min(1, Math.max(0, v));

const at = (z: number): [number, number, number] => {
  const i = Math.max(1, RINGS.findIndex((r) => r[0] <= z));
  const [a, b] = [RINGS[i - 1]!, RINGS[i]!];
  const k = clamp01((a[0] - z) / (a[0] - b[0]));
  return [a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k, a[3] + (b[3] - a[3]) * k];
};
/** Height of the roof of the mouth. */
const ROOF = -0.12;

/** The skin: dark above, white below, with a ragged line between. */
function skin(y: number, z: number, down: number): V3 {
  const line = -0.1 * down / 0.5 + 0.05 * Math.sin(z * 5.1) + 0.03 * Math.sin(z * 13 + 1);
  const k = clamp01((y - line) / 0.05 + 0.5);
  return mix(BELLY, mix(FLANK, BACK, clamp01((y - line) / 0.4)), k);
}

function body(): BufferGeometry {
  const s = new Shape();
  const zs = [2.45, 2.42, 2.38, 2.3, 2.22, 2.1, 2.0, 1.85, 1.7, 1.5, HINGE + 0.01, HINGE - 0.06, 1.1, 0.9, 0.68, 0.45, 0.22, 0, -0.22, -0.45, -0.68, -0.9, -1.1, -1.3, -1.48, -1.65, -1.78, -1.9, -2.08];
  const rings = zs.map((z) => {
    const [up, down, wide] = at(z);
    const open = z > HINGE && z < MOUTH;
    return Array.from({ length: AROUND + 1 }, (_, i) => {
      const a = (i / AROUND) * Math.PI * 2;
      // A little pointed above and below, the way a shark is.
      const x = Math.sin(a) * wide * (1 - 0.06 * Math.abs(Math.cos(a)));
      let y = Math.cos(a) * (Math.cos(a) > 0 ? up : down);
      let c = skin(y, z, down);
      if (open && y < ROOF) { y = ROOF; if (Math.abs(x) < wide * 0.86) c = GUMS; }
      return s.point([x, y, z], c);
    });
  });
  rings.slice(1).forEach((r, j) => { const p = rings[j] as number[]; for (let i = 0; i < AROUND; i++) { s.face(p[i]!, r[i]!, r[i + 1]!); s.face(p[i]!, r[i + 1]!, p[i + 1]!); } });
  const shade = mix(FLANK, BACK, 0.7);
  const dark: V3 = [0.04, 0.045, 0.05];
  s.fin([[0, 0.5, 0.52], [0, 1.16, -0.16], [0, 1.1, -0.27], [0, 0.62, -0.16], [0, 0.44, -0.3]], [0.035, 0, 0], shade, dark);      // back
  s.fin([[0, 0.24, -1.2], [0, 0.36, -1.36], [0, 0.34, -1.4], [0, 0.17, -1.42]], [0.012, 0, 0], shade, dark);
  s.fin([[0, -0.22, -1.25], [0, -0.33, -1.41], [0, -0.31, -1.45], [0, -0.16, -1.45]], [0.012, 0, 0], BELLY, shade);
  s.fin([[0, 0.05, -1.9], [0, 0.86, -2.5], [0, 0.82, -2.6], [0, 0.2, -2.26], [0, 0, -2.2]], [0.03, 0, 0], shade, dark);            // tail
  s.fin([[0, 0.02, -2.18], [0, -0.16, -2.25], [0, -0.64, -2.5], [0, -0.66, -2.42], [0, -0.05, -1.9]], [0.03, 0, 0], shade, shade);
  for (const k of [1, -1]) {
    s.fin([[0.46 * k, -0.22, 0.86], [1.34 * k, -0.62, 0.06], [1.3 * k, -0.64, -0.06], [0.8 * k, -0.4, 0.16], [0.46 * k, -0.28, 0.24]], [0, 0.035, 0], shade, dark);      // sides
    s.fin([[0.24 * k, -0.36, -0.7], [0.44 * k, -0.48, -0.96], [0.4 * k, -0.48, -1.0], [0.2 * k, -0.34, -0.98]], [0, 0.015, 0], BELLY, shade);
    for (let g = 0; g < 5; g++) {                                                                                                     // gills
      const z = 1.06 - g * 0.085;
      const p = [0, 1, 2, 3, 4].map((q) => { const y = 0.2 - q * 0.13; const [up, down, wide] = at(z); const r = y > 0 ? up : down; const a = Math.acos(Math.max(-1, Math.min(1, y / r))); return [k * (Math.sin(a) * wide * (1 - 0.06 * Math.abs(Math.cos(a))) + 0.014), y, z - 0.05 * Math.sin((q / 4) * Math.PI)] as V3; });
      for (let q = 0; q < 4; q++) { const [a, b] = [p[q]!, p[q + 1]!]; const w = 0.016; const i = [s.point([a[0], a[1], a[2] + w], dark), s.point([b[0], b[1], b[2] + w], dark), s.point([b[0], b[1], b[2] - w], dark), s.point([a[0], a[1], a[2] - w], dark)]; s.face(i[0]!, i[1]!, i[2]!); s.face(i[0]!, i[2]!, i[3]!); }
    }
    const e: V3 = [0.355 * k, 0.07, 1.98];                                                                                            // eye, black all over
    const c = s.point([e[0] + 0.035 * k, e[1], e[2] + 0.01], [0.03, 0.03, 0.035]);
    const ring = Array.from({ length: 10 }, (_, q) => s.point([e[0] - 0.01 * k, e[1] + Math.sin((q / 10) * 6.283) * 0.045, e[2] + Math.cos((q / 10) * 6.283) * 0.05], [0.004, 0.004, 0.005]));
    ring.forEach((r, q) => s.face(c, r, ring[(q + 1) % 10]!));
    teeth(s, k, ROOF, -1, 0.085);
  }
  return s.build();
}

/** A row of triangles along one side of a jaw. */
function teeth(s: Shape, side: number, y: number, way: number, size: number): void {
  for (let q = 0; q < 12; q++) {
    const z = HINGE + 0.14 + (q / 11) * (MOUTH - HINGE - 0.24);
    const edge = (v: number): number => at(v)[2] * 0.84 * Math.min(1, Math.sqrt(Math.max(0, MOUTH - v) / 0.25));
    const h = size * (0.55 + 0.6 * (q / 11));
    for (const [back, k] of [[0, 1], [0.06, 0.7]] as const) {
      const a = s.point([side * (edge(z - 0.028) - back), y, z - 0.028], TOOTH);
      const b = s.point([side * (edge(z + 0.028) - back), y, z + 0.028], TOOTH);
      const c = s.point([side * (edge(z) - back - 0.02), y + way * h * k, z - 0.012], TOOTH);
      s.face(a, b, c);
    }
  }
}

/** Turned about the hinge when it opens. */
function jaw(): BufferGeometry {
  const s = new Shape();
  const zs = [HINGE - 0.1, HINGE + 0.1, 1.55, 1.75, 1.9, 2.02, 2.1, 2.15];
  const top = ROOF - 0.03;
  const rings = zs.map((z) => {
    const [, down, wide] = at(z);
    const end = Math.min(1, Math.sqrt(Math.max(0.002, 2.16 - z) / 0.25));
    return Array.from({ length: 13 }, (_, i) => {
      const a = (i / 12) * Math.PI;
      return s.point([Math.cos(a) * wide * 0.93 * end, top - Math.sin(a) * Math.max(0.05, down - 0.1) * end, z], i < 2 || i > 10 ? mix(BELLY, FLANK, 0.25) : BELLY);
    });
  });
  const inner = zs.map((z, j) => [s.point([at(z)[2] * 0.93 * Math.min(1, Math.sqrt(Math.max(0.002, 2.16 - z) / 0.25)), top, z], GUMS), s.point([0, top - (j < zs.length - 1 ? 0.07 : 0), z], mix(GUMS, [0.08, 0.01, 0.01], j < 4 ? 0.7 : 0)), s.point([-at(z)[2] * 0.93 * Math.min(1, Math.sqrt(Math.max(0.002, 2.16 - z) / 0.25)), top, z], GUMS)]);
  for (let j = 1; j < zs.length; j++) {
    const [p, r] = [rings[j - 1]!, rings[j]!];
    for (let i = 0; i < 12; i++) { s.face(p[i]!, r[i]!, r[i + 1]!); s.face(p[i]!, r[i + 1]!, p[i + 1]!); }
    const [a, b] = [inner[j - 1]!, inner[j]!];
    for (let i = 0; i < 2; i++) { s.face(a[i]!, a[i + 1]!, b[i + 1]!); s.face(a[i]!, b[i + 1]!, b[i]!); }
  }
  for (const k of [1, -1]) teeth(s, k, top, 1, 0.07);
  const g = s.build();
  g.translate(0, -top, -HINGE);
  return g;
}

let shapes: [BufferGeometry, BufferGeometry] | null = null;

/** A great white. The body bends in the shader; `sway` is how hard it beats, `open` how wide the jaws are. */
export class SharkModel {
  readonly root = new Group();
  private readonly roll = new Group();
  private readonly jaw: Mesh;
  private readonly phase = { value: Math.random() * 6 };
  private readonly amount = { value: 0.5 };
  private readonly shine = { value: 1 };
  readonly materials: MeshStandardMaterial[];
  sway = 0.5;
  beat = 3.2;
  open = 0.08;
  /** 0 upright, 1 on its side. */
  lie = 0;

  constructor() {
    const [b, j] = (shapes ??= [body(), jaw()]);
    const make = (from: number): MeshStandardMaterial => {
      const m = new MeshStandardMaterial({ vertexColors: true, roughness: 0.55, metalness: 0, side: DoubleSide, envMapIntensity: 0.6 });
      m.userData.shaderPatch = ((shader) => {
        Object.assign(shader.uniforms, { sharkPhase: this.phase, sharkSway: this.amount, sharkShine: this.shine });
        shader.vertexShader = shader.vertexShader.replace('void main() {', 'uniform float sharkPhase, sharkSway;\nvoid main() {').replace('#include <begin_vertex>', `#include <begin_vertex>
          float along = position.z + ${from.toFixed(3)};
          float tail = smoothstep(1.3, -2.4, along);
          transformed.x += sharkSway * (0.05 + 0.75 * tail * tail) * sin(sharkPhase + along * 1.25);`);
        // Under water the lamps over the tank reach it from all sides.
        shader.vertexShader = shader.vertexShader.replace('void main() {', 'varying vec3 hide;\nvoid main() {').replace('#include <begin_vertex>', `#include <begin_vertex>\n hide = position + vec3(0.0, 0.0, ${from.toFixed(3)});`);
        shader.fragmentShader = shader.fragmentShader.replace('#include <color_fragment>', `#include <color_fragment>
          float mottle = hn(hide.zy * 5.0) * 0.5 + hn(hide.zy * 17.0) * 0.3 + hn(hide.zy * 60.0) * 0.2;
          diffuseColor.rgb *= 0.72 + 0.55 * mottle;
          vec2 w = hide.zy * mat2(0.94, 0.34, -0.34, 0.94) * vec2(2.2, 46.0);
          diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.3, 0.31, 0.31), smoothstep(0.93, 0.99, hn(w)) * smoothstep(0.55, 0.8, hn(hide.zy * 1.7)) * 0.5);`);
        shader.fragmentShader = shader.fragmentShader.replace('void main() {', `uniform float sharkShine; varying vec3 hide;
          float hh(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5); }
          float hn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(hh(i), hh(i+vec2(1,0)), f.x), mix(hh(i+vec2(0,1)), hh(i+vec2(1,1)), f.x), f.y); }
          void main() {`).replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
          totalEmissiveRadiance += vColor.rgb * vec3(0.4, 0.8, 1.0) * 0.28 * sharkShine;`);
      }) as NonNullable<MeshStandardMaterial['onBeforeCompile']>;
      return m;
    };
    this.materials = [make(0), make(HINGE)];
    const trunk = new Mesh(b, this.materials[0]);
    this.jaw = new Mesh(j, this.materials[1]);
    this.jaw.position.set(0, ROOF - 0.03, HINGE);
    for (const m of [trunk, this.jaw]) { m.castShadow = true; this.roll.add(m); }
    this.root.add(this.roll);
  }

  /** `wet` is how much of it is under lit water. */
  render(dt: number, wet: number): void {
    this.phase.value += dt * this.beat;
    this.amount.value += (this.sway - this.amount.value) * Math.min(1, dt * 6);
    this.shine.value += (wet - this.shine.value) * Math.min(1, dt * 3);
    const wide = this.jaw.rotation.x + (this.open * 0.85 - this.jaw.rotation.x) * Math.min(1, dt * 16);
    this.jaw.rotation.x = wide;
    this.roll.rotation.z = this.lie * 1.35;
  }

  face(yaw: number, pitch: number): void { this.root.rotation.set(-pitch, yaw, 0, 'YXZ'); }

  /** Just in front of the teeth. */
  mouth(out = new Vector3()): Vector3 { const y = this.root.rotation.y; return out.set(Math.sin(y) * 1.9, -0.1, Math.cos(y) * 1.9).add(this.root.position); }
}
