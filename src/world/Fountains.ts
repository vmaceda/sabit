import { BufferGeometry, Color, DoubleSide, Group, InstancedBufferAttribute, InstancedBufferGeometry, Mesh, NormalBlending, PlaneGeometry, ShaderMaterial, Sphere, Vector3 } from 'three';
import type { PlacedFall, PlacedJet } from './stages/Kit';

const G = 9.81;
/** Seconds from one drop of a nozzle to the next. */
const GAP = 0.009;

/** How high each nozzle throws at a moment: the dance. `part` is its row, `turn` its place in the row, 0..1. */
export function dance(part: number, turn: number, t: number): number {
  const wave = (speed: number, turns: number): number => 0.5 + 0.5 * Math.sin(t * speed - turn * turns * Math.PI * 2);
  const figure = Math.floor(t / 12) % 3;
  const blend = Math.min(1, (t % 12) / 1.5);
  const at = (f: number): number => {
    if (part === 2) return 0.45 + 0.55 * wave(0.9, 0);
    if (f === 0) return 0.3 + 0.7 * wave(2.2, part === 4 ? 2 : 1);
    if (f === 1) return 0.25 + 0.75 * Math.abs(Math.sin(t * 1.3 + (Math.round(turn * 16) % 2) * Math.PI * 0.5));
    return 0.35 + 0.65 * wave(1.6, 0) * (0.55 + 0.45 * Math.cos((turn - 0.5) * Math.PI));
  };
  return at((figure + 2) % 3) * (1 - blend) + at(figure) * blend;
}

const DANCE = `
  float wave(float s, float n, float t, float turn) { return 0.5 + 0.5 * sin(t * s - turn * n * 6.2831853); }
  float figureAt(float f, float part, float turn, float t) {
    if (part == 2.0) return 0.45 + 0.55 * wave(0.9, 0.0, t, turn);
    if (f < 0.5) return 0.3 + 0.7 * wave(2.2, part == 4.0 ? 2.0 : 1.0, t, turn);
    if (f < 1.5) return 0.25 + 0.75 * abs(sin(t * 1.3 + mod(floor(turn * 16.0 + 0.5), 2.0) * 1.5707963));
    return 0.35 + 0.65 * wave(1.6, 0.0, t, turn) * (0.55 + 0.45 * cos((turn - 0.5) * 3.1415927));
  }
  float dance(float part, float turn, float t) {
    float f = mod(floor(t / 12.0), 3.0);
    return mix(figureAt(mod(f + 2.0, 3.0), part, turn, t), figureAt(f, part, turn, t), min(1.0, mod(t, 12.0) / 1.5));
  }`;

/** Water that is thrown up and falls back, drawn as short streaks that each fly their own arc, and sheets that fall over a lip. */
export class Fountains {
  readonly group = new Group();
  private readonly time = { value: 0 };
  private readonly light = { value: new Color(1, 1, 1) };
  private readonly parts: Mesh<BufferGeometry, ShaderMaterial>[] = [];

  private readonly jets: readonly PlacedJet[];
  private readonly falls: readonly PlacedFall[];

  constructor(jets: readonly PlacedJet[], falls: readonly PlacedFall[], detail = 1) {
    this.jets = jets;
    this.falls = falls;
    if (jets.length) this.parts.push(this.spray(detail));
    for (const f of falls) this.parts.push(this.sheet(f));
    this.group.add(...this.parts);
  }

  /** How bright the day is on white water. */
  lit(sun: Color): void { this.light.value.copy(sun).lerp(new Color().setScalar(Math.max(sun.r, sun.g, sun.b)), 0.75); }

  private spray(detail: number): Mesh<BufferGeometry, ShaderMaterial> {
    const each = this.jets.map((j) => Math.ceil(((2 * Math.sqrt((2 * j.high) / G)) / GAP) * (detail < 1 ? 0.4 : 1)));
    const mist = this.falls.length * (detail < 1 ? 60 : 160);
    const n = each.reduce((a, b) => a + b, 0) + mist;
    const [at, aim, play] = [new Float32Array(n * 4), new Float32Array(n * 4), new Float32Array(n * 4)];
    let i = 0;
    const put = (x: number, y: number, z: number, vx: number, vz: number, high: number, part: number, turn: number, seed: number, size: number): void => {
      at.set([x, y, z, seed], i * 4);
      aim.set([vx, vz, high, size], i * 4);
      play.set([part, turn, Math.random(), Math.random()], i * 4);
      i++;
    };
    this.jets.forEach((j, k) => { for (let q = 0; q < (each[k] as number); q++) put(j.x, j.y, j.z, j.vx, j.vz, j.high, j.part, j.turn, q / (each[k] as number), 1); });
    // Where a fall comes down it throws up spray.
    for (const f of this.falls) for (let q = 0; q < mist / this.falls.length; q++) {
      const s = (Math.random() - 0.5) * f.wide;
      put(f.x + f.nx * 0.45 - f.nz * s, f.y - f.drop, f.z + f.nz * 0.45 + f.nx * s, f.nx * 0.5 + (Math.random() - 0.5) * 0.6, f.nz * 0.5 + (Math.random() - 0.5) * 0.6, 0.35 + 0.5 * Math.random(), 9, 0, Math.random(), 1.6);
    }
    const g = new InstancedBufferGeometry();
    const quad = new PlaneGeometry(1, 1);
    g.index = quad.index;
    g.setAttribute('position', quad.getAttribute('position'));
    g.setAttribute('at', new InstancedBufferAttribute(at, 4));
    g.setAttribute('aim', new InstancedBufferAttribute(aim, 4));
    g.setAttribute('play', new InstancedBufferAttribute(play, 4));
    g.instanceCount = n;
    g.boundingSphere = around([...this.jets, ...this.falls], 10);
    const m = new ShaderMaterial({
      uniforms: { time: this.time, light: this.light },
      transparent: true, depthWrite: false, blending: NormalBlending, side: DoubleSide,
      vertexShader: `attribute vec4 at; attribute vec4 aim; attribute vec4 play; uniform float time; varying vec2 c; varying float a;
        ${DANCE}
        void main() {
          float top = aim.z, full = 2.0 * sqrt(2.0 * top / ${G.toFixed(2)});
          float turn = time / full + at.w, age = fract(turn) * full, born = time - age;
          float high = top * (play.x > 8.0 ? 1.0 : dance(play.x, play.y, born));
          float v0 = sqrt(2.0 * ${G.toFixed(2)} * high), life = 2.0 * v0 / ${G.toFixed(2)};
          float t = min(age, life), k = t / life;
          vec2 off = (vec2(play.z, play.w) - 0.5) * 2.0;
          vec3 v = vec3(aim.xy * 2.2 + off * (0.06 + 0.035 * v0), v0 - ${G.toFixed(2)} * t).xzy;
          vec3 p = at.xyz + vec3((aim.xy * 2.2 + off * (0.06 + 0.035 * v0) * k) * t, v0 * t - ${(G / 2).toFixed(3)} * t * t).xzy;
          vec4 eye = viewMatrix * vec4(p, 1.0);
          vec2 way = (viewMatrix * vec4(v, 0.0)).xy;
          float fast = length(way);
          way = fast > 0.05 ? way / fast : vec2(0.0, 1.0);
          float wide = (0.030 + 0.085 * k) * aim.w * (0.6 + 0.8 * play.w), tall = wide + 0.045 * length(v);
          wide = max(wide, -eye.z * 0.0011);
          eye.xy += way * position.y * tall + vec2(way.y, -way.x) * position.x * wide;
          c = position.xy * 2.0;
          a = (age < life ? 1.0 : 0.0) * mix(0.85, 0.26, smoothstep(0.05, 0.9, k)) * (0.6 + 0.4 * play.z) * (play.x > 8.0 ? 0.35 : 1.0);
          gl_Position = projectionMatrix * eye;
        }`,
      fragmentShader: `uniform vec3 light; varying vec2 c; varying float a;
        void main() {
          float s = (1.0 - smoothstep(0.1, 1.0, length(c))) * a;
          if (s < 0.01) discard;
          gl_FragColor = vec4(light * vec3(0.90, 0.96, 1.0), s);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    });
    const mesh = new Mesh(g as BufferGeometry, m);
    mesh.renderOrder = 4;
    return mesh;
  }

  private sheet(f: PlacedFall): Mesh<BufferGeometry, ShaderMaterial> {
    const g = new PlaneGeometry(f.wide, 1, 10, 14);
    const p = g.getAttribute('position');
    for (let i = 0; i < p.count; i++) {
      const k = 0.5 - p.getY(i);
      // Over the lip, then down.
      const out = 0.14 + 0.5 * Math.sqrt(k);
      const s = p.getX(i);
      p.setXYZ(i, f.x + f.nx * out + f.nz * s, f.y - f.drop * k * k * 0.25 - f.drop * k * 0.75, f.z + f.nz * out - f.nx * s);
    }
    const m = new ShaderMaterial({
      uniforms: { time: this.time, light: this.light, size: { value: [f.wide, f.drop] } },
      transparent: true, depthWrite: false, side: DoubleSide,
      vertexShader: 'varying vec2 q; void main() { q = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: `uniform vec3 light; uniform float time; uniform vec2 size; varying vec2 q;
        float h(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5); }
        float n(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
        void main() {
          float d = 1.0 - q.y;
          vec2 p = vec2(q.x * size.x * 5.0, q.y * size.y * 0.9 + time * (1.3 + 1.2 * d));
          float s = n(p) * 0.5 + n(p * vec2(2.7, 1.9) + 9.0) * 0.3 + n(p * vec2(6.1, 3.0) + 4.0) * 0.2;
          float body = smoothstep(0.30 + 0.16 * d, 0.72, s);
          float edge = smoothstep(0.0, 0.10, q.x + 0.10 * (n(vec2(time * 2.0, q.y * 7.0)) - 0.5)) * smoothstep(0.0, 0.10, 1.0 - q.x + 0.10 * (n(vec2(time * 2.0 + 5.0, q.y * 7.0)) - 0.5));
          float a = (0.28 + 0.66 * body) * edge;
          gl_FragColor = vec4(light * mix(vec3(0.34, 0.50, 0.52), vec3(0.92, 0.97, 1.0), body), a);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    });
    const mesh = new Mesh(g as BufferGeometry, m);
    g.computeBoundingSphere();
    mesh.renderOrder = 3;
    return mesh;
  }

  /** How loud the water is where somebody stands, 0..1. */
  near(ear: Vector3): number {
    let best = Infinity;
    for (const j of [...this.jets, ...this.falls]) best = Math.min(best, Math.hypot(j.x - ear.x, j.y - ear.y, j.z - ear.z));
    return Math.max(0, 1 - best / 34) ** 2;
  }

  update(dt: number): void { this.time.value += dt; }

  dispose(): void {
    this.group.removeFromParent();
    for (const m of this.parts) { m.geometry.dispose(); m.material.dispose(); }
  }
}

function around(points: readonly { x: number; y: number; z: number }[], more: number): Sphere {
  const s = new Sphere().setFromPoints(points.map((p) => new Vector3(p.x, p.y, p.z)));
  s.radius += more;
  return s;
}
