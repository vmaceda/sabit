import {
  AdditiveBlending, BoxGeometry, BufferAttribute, type BufferGeometry, CapsuleGeometry, CatmullRomCurve3, CircleGeometry, Color, CylinderGeometry, DoubleSide,
  ExtrudeGeometry, Group, LatheGeometry, Matrix4, Mesh, MeshPhysicalMaterial, type Object3D, Path, PlaneGeometry, Quaternion, Euler,
  ShaderMaterial, Shape, SphereGeometry, TorusGeometry, TubeGeometry, Vector2, Vector3,
} from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { normalizeGeometry } from '../world/Batcher';
import { type MatName, type Mats, buildMaterials, chamfered, engraving, machined, wornMaterials } from './WeaponSurface';
import { HandRig } from './HandRig';
import type { WeaponId } from './WeaponDefs';

/** Moving groups. Everything else is baked into the static body. */
export type PartName = 'body' | 'slide' | 'bolt' | 'mag' | 'trigger';

export interface WeaponModel {
  root: Group;
  parts: Partial<Record<PartName, Group>>;
  hands: { left: HandRig; right: HandRig };
  muzzle: Vector3;
  eject: Vector3;
  /** Point that sits on the view axis when aiming. */
  sight: Vector3;
  eyeRelief: number;
  hip: Vector3;
  /** Travel of the slide or bolt, metres. */
  cycle: number;
  lens: ShaderMaterial | null;
  /** Visible cartridges at the top of the magazine; hidden once it is empty. */
  rounds: Object3D | null;
  triangles: number;
}

type V2 = [number, number];

/** Roughness and metalness of each finish where a gun is one plain piece. */
const FINISH: Record<MatName, readonly [number, number]> = {
  gunmetal: [0.42, 0.8], black: [0.5, 0.45], anodized: [0.46, 0.5], bronze: [0.48, 0.5], polymer: [0.6, 0], grip: [0.72, 0], tan: [0.62, 0],
  wood: [0.5, 0], rubber: [0.85, 0], knurl: [0.5, 0.7], steel: [0.3, 1], brass: [0.3, 1], accent: [0.45, 0], olive: [0.55, 0],
};

/** Kitbash helper: +f is towards the muzzle (-Z), +u is up, +x is right. */
class Kit {
  private readonly bins = new Map<PartName, Map<MatName, BufferGeometry[]>>();
  private readonly marks: [PartName, Mesh][] = [];
  part: PartName = 'body';
  /** Thin round bars bend everywhere, so their finish does not wear as an edge does. */
  private round = false;

  /** `lite` leaves out everything too small to see on a gun in someone else's hands. */
  constructor(readonly lite = false) {}

  add(mat: MatName, geo: BufferGeometry, x = 0, u = 0, f = 0, rot?: Euler, keepNormals = false): this {
    if (this.lite) {
      geo.computeBoundingSphere();
      if (geo.boundingSphere!.radius < 0.009) return this;
    }
    const g = normalizeGeometry(geo, null);
    if (!this.lite) {
      machined(g, keepNormals, this.round ? 0.45 : 1);
      // Grain and scratches run along the gun on top as they do on its sides.
      const n = g.getAttribute('normal');
      const uv = g.getAttribute('uv');
      for (let i = 0; i < n.count; i += 3) {
        const y = Math.abs(n.getY(i) + n.getY(i + 1) + n.getY(i + 2));
        if (y > Math.abs(n.getX(i) + n.getX(i + 1) + n.getX(i + 2)) && y > Math.abs(n.getZ(i) + n.getZ(i + 1) + n.getZ(i + 2))) {
          for (let k = i; k < i + 3; k++) uv.setXY(k, uv.getY(k), uv.getX(k));
        }
      }
    }
    g.applyMatrix4(new Matrix4().compose(new Vector3(x, u, -f), rot ? new Quaternion().setFromEuler(rot) : new Quaternion(), new Vector3(1, 1, 1)));
    const bin = this.bins.get(this.part) ?? new Map<MatName, BufferGeometry[]>();
    const list = bin.get(mat) ?? [];
    list.push(g);
    bin.set(mat, list);
    this.bins.set(this.part, bin);
    return this;
  }

  /** Rounded block: width (x), height (u), length (f). */
  block(mat: MatName, x: number, u: number, f: number, w: number, h: number, l: number, r = 0.002, rot?: Euler): this {
    if (this.lite) return this.add(mat, new BoxGeometry(w, h, l), x, u, f, rot);
    const rr = Math.min(r, w / 2.05, h / 2.05, l / 2.05);
    return this.add(mat, new RoundedBoxGeometry(w, h, l, Math.max(w, h, l) < 0.03 ? 2 : 3, rr), x, u, f, rot, true);
  }

  /** Engraved lettering that moves with the current part. */
  mark(...args: Parameters<typeof engraving>): this {
    if (!this.lite) this.marks.push([this.part, engraving(...args)]);
    return this;
  }

  /** Side-profile plate extruded across the gun, with real bevels. */
  plate(mat: MatName, outline: V2[], width: number, opts: { x?: number; bevel?: number; holes?: V2[][]; smooth?: boolean } = {}): this {
    const { x = 0, bevel = 0.0016, holes = [], smooth = false } = opts;
    const shape = new Shape();
    const pts = outline.map(([a, b]) => new Vector2(a, b));
    if (smooth) {
      shape.moveTo(pts[0]!.x, pts[0]!.y);
      shape.splineThru([...pts.slice(1), pts[0]!]);
    } else {
      shape.setFromPoints(pts);
    }
    if (!this.lite) for (const h of holes) shape.holes.push(new Path(h.map(([a, b]) => new Vector2(a, b))));
    const g = new ExtrudeGeometry(shape, {
      depth: Math.max(0.0005, width - bevel * 2), bevelEnabled: true, bevelThickness: bevel, bevelSize: bevel * 0.9, bevelOffset: -bevel * 0.9, bevelSegments: this.lite ? 1 : 3, curveSegments: this.lite ? 3 : 14,
    });
    g.translate(0, 0, -(width - bevel * 2) / 2);
    g.rotateY(Math.PI / 2);
    return this.add(mat, g, x);
  }

  /** Turned part on the bore axis from [forward, radius] stations. */
  turned(mat: MatName, stations: V2[], x = 0, u = 0, seg = 40): this {
    const g = new LatheGeometry(this.lite ? stations.map(([f, r]) => new Vector2(Math.max(r, 0.00001), f)) : chamfered(stations), this.lite ? 8 : seg);
    g.rotateX(-Math.PI / 2);
    return this.add(mat, g, x, u, 0);
  }

  /** Barrel section with milled flutes. */
  fluted(mat: MatName, f0: number, f1: number, r: number, depth: number, flutes: number, u = 0): this {
    if (this.lite) return this.turned(mat, [[f0, r], [f1, r]], 0, u);
    const shape = new Shape();
    const N = flutes * 12;
    for (let i = 0; i <= N; i++) {
      const a = (i / N) * Math.PI * 2;
      const w = Math.pow(Math.max(0, Math.cos(a * flutes)), 0.7);
      const rr = r - depth * w;
      if (i === 0) shape.moveTo(Math.cos(a) * rr, Math.sin(a) * rr);
      else shape.lineTo(Math.cos(a) * rr, Math.sin(a) * rr);
    }
    const g = new ExtrudeGeometry(shape, { depth: f1 - f0, bevelEnabled: true, bevelSize: 0.0008, bevelThickness: 0.0015, bevelSegments: 2, bevelOffset: -0.0008 });
    return this.add(mat, g, 0, u, f1);
  }

  /** MIL-STD-1913-style rail: dovetail base plus individual recoil lugs. */
  rail(mat: MatName, f0: number, f1: number, u: number, x = 0, roll = 0): this {
    const len = f1 - f0;
    const up = new Vector3(0, 1, 0).applyAxisAngle(new Vector3(0, 0, 1), roll);
    const rot = new Euler(0, 0, roll);
    this.block(mat, x + up.x * 0.002, u + up.y * 0.002, (f0 + f1) / 2, 0.0158, 0.004, len, 0.0006, rot);
    if (this.lite) return this.block(mat, x + up.x * 0.005, u + up.y * 0.005, (f0 + f1) / 2, 0.02, 0.006, len, 0, rot);
    const n = Math.floor(len / 0.0101);
    for (let i = 0; i < n; i++) {
      this.block(mat, x + up.x * 0.0055, u + up.y * 0.0055, f0 + 0.005 + i * 0.0101, 0.0211, 0.0042, 0.0052, 0.0009, rot);
    }
    return this;
  }

  /** Side-to-side cylinder: pins, turrets, selectors. */
  pin(mat: MatName, x: number, u: number, f: number, r: number, len: number, seg = 24): this {
    const c = Math.min(0.0005, len * 0.3, r * 0.3);
    const h = len / 2;
    const g = this.lite ? new CylinderGeometry(r, r, len, 8, 1) : new LatheGeometry([[0.00001, -h], [r - c, -h], [r, c - h], [r, h - c], [r - c, h], [0.00001, h]].map(([a, b]) => new Vector2(a, b)), seg);
    return this.add(mat, g, x, u, f, new Euler(0, 0, Math.PI / 2));
  }

  screw(x: number, u: number, f: number, r = 0.0032): this {
    const s = Math.sign(x) || 1;
    this.pin('steel', x, u, f, r, 0.002, 20);
    return this.add('black', new CylinderGeometry(r * 0.5, r * 0.5, 0.0021, 6), x + s * 0.0002, u, f, new Euler(0, 0, Math.PI / 2));
  }

  tube(mat: MatName, points: [number, number, number][], r: number, seg = 22): this {
    if (this.lite) seg = 8;
    const curve = new CatmullRomCurve3(points.map(([x, u, f]) => new Vector3(x, u, -f)));
    this.round = true;
    this.add(mat, new TubeGeometry(curve, seg, r, this.lite ? 5 : 12));
    for (const p of [points[0], points[points.length - 1]] as [number, number, number][]) this.add(mat, new SphereGeometry(r, 12, 10), p[0], p[1], p[2]);
    this.round = false;
    return this;
  }

  build(mats: Mats): { root: Group; parts: Partial<Record<PartName, Group>>; triangles: number } {
    const root = new Group();
    const parts: Partial<Record<PartName, Group>> = {};
    let triangles = 0;
    const meshes: Mesh[] = [];
    const used = new Map<Mesh, MatName>();
    for (const [name, bin] of this.bins) {
      const group = new Group();
      group.name = name;
      for (const [mat, list] of bin) {
        const merged = mergeGeometries(list);
        triangles += merged.getAttribute('position').count / 3;
        const mesh = new Mesh(merged);
        mesh.name = mat;
        used.set(mesh, mat);
        meshes.push(mesh);
        group.add(mesh);
      }
      parts[name] = group;
      root.add(group);
    }
    const worn = wornMaterials(mats, [...new Set(used.values())], meshes);
    for (const [mesh, mat] of used) mesh.material = worn[mat]!;
    for (const [part, mesh] of this.marks) parts[part]?.add(mesh);
    return { root, parts, triangles };
  }

  /** Everything as one piece, for the fighters' hands: colour and, in `finish`, roughness, metalness and how far an edge sticks out. */
  flat(mats: Mats): BufferGeometry {
    const all: BufferGeometry[] = [];
    for (const bin of this.bins.values()) {
      for (const [mat, list] of bin) {
        const c = mat === 'wood' ? new Color('#5c3a22') : mat === 'tan' ? new Color('#7f7869') : mats[mat].color;
        for (const g of list) {
          const n = g.getAttribute('position').count;
          const color = new Float32Array(n * 3);
          const finish = new Float32Array(n * 3);
          const [rough, metal] = FINISH[mat];
          const edge = g.getAttribute('edge');
          for (let i = 0; i < n; i++) {
            // The pictures the first-person gun wears take this much off its colour.
            color.set([c.r * 0.62, c.g * 0.62, c.b * 0.62], i * 3);
            finish.set([rough, metal, edge ? edge.getX(i) : 0], i * 3);
          }
          g.setAttribute('color', new BufferAttribute(color, 3));
          g.setAttribute('finish', new BufferAttribute(finish, 3));
          all.push(g);
        }
      }
    }
    return mergeGeometries(all);
  }
}

const slot = (f0: number, f1: number, u0: number, u1: number): V2[] => {
  const r = (u1 - u0) / 2;
  const c = (u0 + u1) / 2;
  const out: V2[] = [];
  for (let i = 0; i <= 8; i++) { const a = -Math.PI / 2 + (i / 8) * Math.PI; out.push([f1 - r + Math.cos(a) * r, c + Math.sin(a) * r]); }
  for (let i = 0; i <= 8; i++) { const a = Math.PI / 2 + (i / 8) * Math.PI; out.push([f0 + r + Math.cos(a) * r, c + Math.sin(a) * r]); }
  return out;
};

/** Collimated holographic reticle: it stays on the target, not on the glass, as the gun moves. */
function reticleMaterial(color: string): ShaderMaterial {
  return new ShaderMaterial({
    transparent: true, depthWrite: false, side: DoubleSide,
    uniforms: { color: { value: new Color(color) }, intensity: { value: 1 } },
    vertexShader: /* glsl */ `
      varying vec3 vPos; varying vec3 vAxis; varying vec3 vUp; varying vec3 vRight; varying vec2 vUv;
      void main() {
        vUv = uv;
        vec4 p = modelViewMatrix * vec4(position, 1.0);
        vPos = p.xyz;
        vAxis = normalize((modelViewMatrix * vec4(0.0, 0.0, -1.0, 0.0)).xyz);
        vUp = normalize((modelViewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
        vRight = normalize((modelViewMatrix * vec4(1.0, 0.0, 0.0, 0.0)).xyz);
        gl_Position = projectionMatrix * p;
      }`,
    fragmentShader: /* glsl */ `
      varying vec3 vPos; varying vec3 vAxis; varying vec3 vUp; varying vec3 vRight; varying vec2 vUv;
      uniform vec3 color; uniform float intensity;
      float line(float d, float w) { float a = fwidth(d) + 1e-5; return 1.0 - smoothstep(w - a, w + a, abs(d)); }
      void main() {
        vec3 d = normalize(vPos);
        float z = max(dot(d, vAxis), 1e-3);
        vec2 a = vec2(dot(d, vRight), dot(d, vUp)) / z;
        float r = length(a);
        float ring = line(r - 0.021, 0.0011);
        float dot0 = 1.0 - smoothstep(0.0012, 0.0021, r);
        float tick = (line(a.x, 0.0009) * step(0.021, abs(a.y)) + line(a.y, 0.0009) * step(0.021, abs(a.x))) * step(r, 0.028);
        float m = clamp(ring + dot0 + tick, 0.0, 1.0);
        vec3 glass = vec3(0.10, 0.16, 0.20);
        float edge = smoothstep(0.35, 0.5, max(abs(vUv.x - 0.5), abs(vUv.y - 0.5)));
        gl_FragColor = vec4(mix(glass * 0.35, color * 4.5 * intensity, m), max(m, 0.07 + edge * 0.22));
      }`,
  });
}

/** Scope eyepiece: shows the second camera's render with reticle, exit-pupil shadow and coating glint. */
function lensMaterial(): ShaderMaterial {
  return new ShaderMaterial({
    uniforms: { tScope: { value: null }, engaged: { value: 0 }, sway: { value: new Vector2() } },
    vertexShader: /* glsl */ `
      varying vec2 vUv; varying vec3 vN; varying vec3 vV;
      void main() { vUv = uv; vec4 p = modelViewMatrix * vec4(position, 1.0); vN = normalMatrix * normal; vV = -p.xyz; gl_Position = projectionMatrix * p; }`,
    fragmentShader: /* glsl */ `
      varying vec2 vUv; varying vec3 vN; varying vec3 vV;
      uniform sampler2D tScope; uniform float engaged; uniform vec2 sway;
      float line(float d, float w) { float a = fwidth(d) + 1e-5; return 1.0 - smoothstep(w - a, w + a, abs(d)); }
      void main() {
        vec2 c = (vUv - 0.5) * 2.0;
        float r = length(c);
        float ca = 0.006 * r * r;
        vec3 img = vec3(texture2D(tScope, vUv + c * ca).r, texture2D(tScope, vUv).g, texture2D(tScope, vUv - c * ca).b);
        float cross0 = max(line(c.x, 0.0022) * step(0.045, abs(c.y)), line(c.y, 0.0022) * step(0.045, abs(c.x)));
        float posts = max(line(c.x, 0.011) * step(0.55, abs(c.y)), line(c.y, 0.011) * step(0.55, abs(c.x)));
        float mil = 0.0;
        for (int i = 1; i < 5; i++) {
          float k = float(i) * 0.11;
          mil = max(mil, line(abs(c.x) - k, 0.0022) * step(abs(c.y), 0.016));
          mil = max(mil, line(abs(c.y) - k, 0.0022) * step(abs(c.x), 0.016));
        }
        img = mix(img, vec3(0.0), clamp(cross0 + posts + mil, 0.0, 1.0) * 0.92);
        img = mix(img, vec3(5.0, 0.35, 0.1), 1.0 - smoothstep(0.008, 0.015, r));
        // Exit pupil: the image darkens towards the rim and slides when the eye is off axis.
        float pupil = 1.0 - smoothstep(0.80, 0.97, length(c + sway * 9.0));
        img *= pupil;
        float fres = pow(1.0 - max(0.0, dot(normalize(vN), normalize(vV))), 3.0);
        vec3 coat = mix(vec3(0.05, 0.16, 0.22), vec3(0.42, 0.16, 0.5), vUv.y) * (0.35 + 2.0 * fres);
        float glint = smoothstep(0.22, 0.0, abs(dot(c, normalize(vec2(0.7, 0.75))) - 0.35)) * 0.6;
        vec3 idle = coat + glint * vec3(1.0, 0.75, 0.5) * 0.5;
        gl_FragColor = vec4(mix(idle, img + coat * 0.04, engaged), 1.0);
      }`,
  });
}

export class WeaponModelFactory {
  private static shared: Mats | null = null;
  private static readonly inHand = new Map<string, BufferGeometry>();
  readonly mats = (WeaponModelFactory.shared ??= buildMaterials());
  private readonly models = new Map<WeaponId, WeaponModel>();
  private readonly loader = new GLTFLoader();
  /** Fired once a custom model has replaced the procedural one. */
  onReplaced: ((id: WeaponId) => void) | null = null;

  private assemble(id: WeaponId, k: Kit): WeaponModel {
    return { kestrel: () => this.kestrel(k), ar15: () => this.ar15(k), volk: () => this.volk(k), summit: () => this.summit(k), rpg: () => this.rpg(k) }[id]();
  }

  get(id: WeaponId): WeaponModel {
    let m = this.models.get(id);
    if (!m) {
      m = this.assemble(id, new Kit());
      m.root.traverse((o) => { o.frustumCulled = false; });
      this.models.set(id, m);
    }
    return m;
  }

  /**
   * Optional override: swaps the procedural gun for a .glb, keeping the hands and all animation hooks.
   * Model convention: metres, muzzle towards -Z, origin at the top of the pistol grip.
   * Nodes named "muzzle", "eject", "sight", "slide", "bolt" or "mag" are picked up automatically.
   */
  async registerCustomGLB(id: WeaponId, url: string, transform: { scale?: number; position?: Vector3; rotation?: Euler } = {}): Promise<void> {
    const gltf = await this.loader.loadAsync(url);
    const model = this.get(id);
    const custom = gltf.scene;
    custom.scale.setScalar(transform.scale ?? 1);
    if (transform.position) custom.position.copy(transform.position);
    if (transform.rotation) custom.rotation.copy(transform.rotation);
    custom.updateMatrixWorld(true);
    for (const name of ['body', 'slide', 'bolt', 'mag', 'trigger'] as const) {
      const old = model.parts[name];
      if (old) model.root.remove(old);
      delete model.parts[name];
    }
    for (const o of [...model.root.children]) if (o !== model.hands.left.root && o !== model.hands.right.root) model.root.remove(o);
    model.root.add(custom);
    model.lens = null;
    for (const key of ['muzzle', 'eject', 'sight'] as const) {
      const node = custom.getObjectByName(key);
      if (node) model[key].copy(custom.parent!.worldToLocal(node.getWorldPosition(new Vector3())));
    }
    for (const name of ['slide', 'bolt', 'mag'] as const) {
      const node = custom.getObjectByName(name);
      if (!node) continue;
      // Wrap so animation offsets add to the authored transform.
      const wrap = new Group();
      node.parent?.add(wrap);
      wrap.add(node);
      model.parts[name] = wrap;
    }
    custom.traverse((o) => { o.frustumCulled = false; });
    this.onReplaced?.(id);
  }

  // ------------------------------------------------------------------ shared assemblies

  private pistolGrip(k: Kit, mat: MatName, f = 0, w = 0.03): void {
    k.plate(mat === 'polymer' ? 'grip' : mat, [[f + 0.026, 0.004], [f + 0.022, -0.02], [f + 0.012, -0.034], [f + 0.014, -0.05], [f + 0.002, -0.066], [f + 0.003, -0.082], [f - 0.008, -0.104], [f - 0.046, -0.1], [f - 0.034, -0.06], [f - 0.03, -0.02], [f - 0.036, 0.004]], w, { bevel: 0.007 });
    k.block('black', 0, -0.103, f - 0.027, w * 0.9, 0.006, 0.04, 0.002);
  }

  private triggerGroup(k: Kit, f: number, u: number): void {
    k.tube('black', [[0, u + 0.004, f - 0.03], [0, u - 0.022, f - 0.024], [0, u - 0.028, f - 0.002], [0, u - 0.024, f + 0.02], [0, u + 0.004, f + 0.028]], 0.0026, 30);
    k.part = 'trigger';
    k.plate('steel', [[f - 0.004, u + 0.003], [f + 0.004, u + 0.003], [f + 0.0015, u - 0.008], [f + 0.005, u - 0.021], [f + 0.0015, u - 0.022], [f - 0.004, u - 0.009]], 0.007, { bevel: 0.0012 });
    k.part = 'body';
  }

  private holoSight(k: Kit, f: number, base: number): { center: number; add: (root: Group) => void } {
    k.block('black', 0, base + 0.006, f, 0.03, 0.012, 0.075, 0.003);
    k.block('anodized', 0, base + 0.016, f - 0.015, 0.034, 0.012, 0.044, 0.004);
    const c = base + 0.036;
    const w = 0.0225;
    const h = 0.0185;
    // Hood: a thick frame around the window, front to back.
    const outer = new Shape();
    const round = (s: Shape | Path, a: number, b: number, r: number): void => {
      s.moveTo(-a + r, -b); s.lineTo(a - r, -b); s.quadraticCurveTo(a, -b, a, -b + r); s.lineTo(a, b - r); s.quadraticCurveTo(a, b, a - r, b);
      s.lineTo(-a + r, b); s.quadraticCurveTo(-a, b, -a, b - r); s.lineTo(-a, -b + r); s.quadraticCurveTo(-a, -b, -a + r, -b);
    };
    round(outer, w, h, 0.005);
    const inner = new Path();
    round(inner, w - 0.0032, h - 0.0032, 0.003);
    outer.holes.push(inner);
    const hood = new ExtrudeGeometry(outer, { depth: 0.03, bevelEnabled: true, bevelSize: 0.0009, bevelThickness: 0.0009, bevelSegments: 3, curveSegments: 10 });
    k.add('black', hood, 0, c, f + 0.028);
    for (const s of [-1, 1]) {
      k.screw(s * 0.0165, base + 0.008, f - 0.018, 0.0045);
      k.pin('knurl', s * 0.0172, base + 0.018, f - 0.026, 0.004, 0.002);
    }
    k.block('accent', 0.0174, base + 0.018, f - 0.004, 0.001, 0.003, 0.014, 0.0004);
    return {
      center: c,
      add: (root) => {
        const glass = new Mesh(new PlaneGeometry((w - 0.0032) * 2, (h - 0.0032) * 2), reticleMaterial('#ff3b1f'));
        glass.position.set(0, c, -(f + 0.016));
        glass.renderOrder = 5;
        root.add(glass);
      },
    };
  }

  private finish(k: Kit, info: Omit<WeaponModel, 'root' | 'parts' | 'hands' | 'triangles' | 'lens' | 'rounds'> & { lens?: ShaderMaterial }, extra?: (root: Group) => void): WeaponModel {
    if (k.lite) return { ...info, root: new Group(), parts: {}, hands: null as never, triangles: 0, lens: null, rounds: null };      // only its shape is wanted
    const b = k.build(this.mats);
    extra?.(b.root);
    const rounds = b.parts.mag?.getObjectByName('brass') ?? null;
    const hands = { left: new HandRig('left'), right: new HandRig('right') };
    b.root.add(hands.left.root, hands.right.root);
    return { ...info, ...b, hands, triangles: b.triangles + hands.left.triangles + hands.right.triangles, lens: info.lens ?? null, rounds };
  }

  // ------------------------------------------------------------------ the arsenal

  private ar15(k: Kit): WeaponModel {
    const bore = 0.047;
    // Upper receiver, forged profile with ejection port, brass deflector and forward assist.
    k.plate('anodized', [[-0.075, 0.018], [0.125, 0.018], [0.128, 0.07], [-0.07, 0.07], [-0.078, 0.06]], 0.033, { bevel: 0.0035 });
    k.block('gunmetal', 0.0163, bore + 0.001, 0.048, 0.002, 0.017, 0.062, 0.001);
    k.plate('anodized', [[0.012, 0.03], [0.016, 0.06], [0.004, 0.06], [-0.004, 0.032]], 0.009, { x: 0.018, bevel: 0.0025 });
    k.add('anodized', new CylinderGeometry(0.0065, 0.0065, 0.03, 24), 0.0185, 0.053, -0.018, new Euler(Math.PI / 2 - 0.35, 0, 0));
    k.add('knurl', new CylinderGeometry(0.0056, 0.0056, 0.008, 24), 0.0185, 0.0585, -0.034, new Euler(Math.PI / 2 - 0.35, 0, 0));
    k.plate('black', [[0.02, 0.028], [0.078, 0.028], [0.078, 0.033], [0.02, 0.033]], 0.004, { x: 0.0185, bevel: 0.0008 });
    // Lower receiver with flared magazine well.
    k.plate('anodized', [[-0.078, 0.02], [0.125, 0.02], [0.125, -0.006], [0.12, -0.034], [0.058, -0.034], [0.052, -0.004], [-0.02, -0.004], [-0.058, -0.002], [-0.078, 0.004]], 0.03, { bevel: 0.003 });
    k.plate('anodized', [[0.126, -0.026], [0.124, -0.036], [0.054, -0.036], [0.055, -0.026]], 0.036, { bevel: 0.003 });
    for (const f of [0.112, -0.062]) k.pin('steel', 0, 0.013, f, 0.0036, 0.0345);
    k.pin('steel', 0, 0.004, 0.012, 0.0024, 0.0315).pin('steel', 0, 0.009, 0.034, 0.0024, 0.0315);
    k.pin('knurl', 0.0165, 0.004, 0.067, 0.0055, 0.004);
    k.plate('black', [[-0.03, 0.002], [-0.006, 0.006], [-0.006, 0.012], [-0.03, 0.01]], 0.004, { x: -0.0168, bevel: 0.001 });
    k.plate('black', [[0.036, 0.0], [0.05, 0.0], [0.048, 0.018], [0.04, 0.018]], 0.004, { x: -0.0168, bevel: 0.001 });
    k.mark(['SABIT ARMS WORKS', 'MOD. AR-15   CAL 5.56 MM', 'SER. NO. SA 048217'], -1, 0.01665, 0.089, -0.0135, 0.052);
    k.mark(['SAFE'], -1, 0.0153, -0.002, 0.0125, 0.0062).mark(['SEMI'], -1, 0.0153, -0.018, 0.0165, 0.0062).mark(['AUTO'], -1, 0.0153, -0.037, 0.0125, 0.0062);
    k.mark(['5.56 MM'], 1, 0.0153, 0.1, -0.012, 0.022);
    // Charging handle.
    k.block('black', 0, 0.0655, -0.077, 0.044, 0.008, 0.012, 0.0025);
    k.block('black', -0.02, 0.0655, -0.07, 0.012, 0.009, 0.018, 0.002);
    k.rail('anodized', -0.07, 0.125, 0.069);
    this.pistolGrip(k, 'polymer', -0.03);
    this.triggerGroup(k, 0.026, -0.004);
    // Free-float handguard: eight panels, six of them cut with ventilation slots.
    const hg0 = 0.13;
    const hg1 = 0.385;
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2;
      const slots = i === 0 || k.lite ? [] : [0, 1, 2, 3, 4, 5].map((s) => slot(hg0 + 0.02 + s * 0.039, hg0 + 0.05 + s * 0.039, -0.0036, 0.0036));
      const shape = new Shape([new Vector2(hg0, -0.0102), new Vector2(hg1 - (i % 2 ? 0.006 : 0), -0.0102), new Vector2(hg1 - (i % 2 ? 0.006 : 0), 0.0102), new Vector2(hg0, 0.0102)]);
      for (const s of slots) shape.holes.push(new Path(s.map(([x, y]) => new Vector2(x, y))));
      const g = new ExtrudeGeometry(shape, { depth: 0.0022, bevelEnabled: true, bevelSize: 0.0007, bevelThickness: 0.0007, bevelSegments: k.lite ? 1 : 2, curveSegments: 6 });
      g.rotateX(-Math.PI / 2);
      g.rotateY(Math.PI / 2);
      g.translate(0, 0.0212, 0);
      g.rotateZ(a);
      k.add('bronze', g, 0, bore, 0);
    }
    k.turned('black', [[hg0 - 0.006, 0.017], [hg0 - 0.004, 0.0245], [hg0 + 0.008, 0.0245], [hg0 + 0.01, 0.017]], 0, bore);
    k.rail('anodized', hg0 + 0.004, hg1 - 0.004, 0.0694);
    // Barrel, gas block, three-prong brake.
    k.fluted('gunmetal', 0.12, 0.43, 0.0092, 0.0022, 6, bore);
    k.turned('black', [[0.3, 0.004], [0.3, 0.0135], [0.33, 0.0135], [0.33, 0.004]], 0, bore);
    k.turned('gunmetal', [[0.428, 0.007], [0.43, 0.0112], [0.438, 0.0112], [0.44, 0.0098], [0.446, 0.0098], [0.448, 0.0112], [0.456, 0.0112], [0.458, 0.0098], [0.464, 0.0098], [0.466, 0.0112], [0.478, 0.0112], [0.481, 0.0095], [0.481, 0.0036], [0.45, 0.0034]], 0, bore, 48);
    // Buffer tube and adjustable stock.
    k.turned('anodized', [[-0.2, 0.0001], [-0.2, 0.0145], [-0.09, 0.0145], [-0.088, 0.018], [-0.078, 0.018], [-0.078, 0.001]], 0, 0.042);
    k.plate('polymer', [[-0.12, 0.066], [-0.262, 0.07], [-0.268, 0.064], [-0.264, -0.052], [-0.252, -0.056], [-0.236, -0.05], [-0.19, 0.012], [-0.13, 0.02]], 0.034, { bevel: 0.006, holes: [[[-0.232, -0.02], [-0.205, 0.012], [-0.24, 0.014]]] });
    k.block('rubber', 0, 0.006, -0.268, 0.035, 0.12, 0.012, 0.005);
    for (let i = 0; i < 9; i++) k.block('rubber', 0, -0.044 + i * 0.0125, -0.2745, 0.027, 0.005, 0.003, 0.0012);
    // Angled foregrip and weapon light.
    k.plate('polymer', [[0.2, 0.024], [0.3, 0.024], [0.292, 0.016], [0.24, -0.006], [0.222, -0.008], [0.204, 0.012]], 0.024, { bevel: 0.005 });
    k.turned('black', [[0.33, 0.001], [0.33, 0.009], [0.352, 0.009], [0.356, 0.0125], [0.378, 0.0125], [0.38, 0.011], [0.378, 0.001]], 0.034, bore + 0.006, 32);
    k.block('black', 0.0275, bore + 0.004, 0.345, 0.012, 0.012, 0.02, 0.002);
    const holo = this.holoSight(k, 0.03, 0.0765);
    // Folded back-up irons.
    k.block('black', 0, 0.08, 0.36, 0.018, 0.008, 0.024, 0.002).block('black', 0, 0.08, -0.055, 0.018, 0.008, 0.022, 0.002);
    k.part = 'bolt';
    k.turned('steel', [[0.02, 0.001], [0.02, 0.0085], [0.075, 0.0085], [0.075, 0.001]], 0.0085, bore + 0.001, 24);
    k.part = 'mag';
    const curve = (f: number, u: number): V2 => [f + Math.pow(Math.max(0, -u - 0.02) / 0.16, 2) * 0.034, u];
    const side: V2[] = [];
    for (let i = 0; i <= 12; i++) side.push(curve(0.119, -0.012 - i * 0.0136));
    for (let i = 12; i >= 0; i--) side.push(curve(0.061, -0.012 - i * 0.0136 - (i / 12) * 0.01));
    k.plate('polymer', side, 0.0235, { bevel: 0.0035 });
    for (let i = 0; i < 6; i++) {
      const p = curve(0.09, -0.052 - i * 0.021);
      k.block('polymer', 0, p[1], p[0], 0.0262, 0.0045, 0.052, 0.0016, new Euler(0.13 + i * 0.05, 0, 0));
    }
    const foot = curve(0.09, -0.182);
    k.block('black', 0, foot[1], foot[0], 0.03, 0.012, 0.07, 0.004, new Euler(0.42, 0, 0));
    k.block('accent', 0, foot[1] - 0.007, foot[0], 0.012, 0.002, 0.03, 0.0008, new Euler(0.42, 0, 0));
    k.add('brass', new CapsuleGeometry(0.0046, 0.03, 6, 14), 0.002, -0.008, 0.09, new Euler(Math.PI / 2, 0, 0));
    return this.finish(k, {
      muzzle: new Vector3(0, bore, -0.49), eject: new Vector3(0.024, bore, -0.05), sight: new Vector3(0, holo.center, 0.0), eyeRelief: 0.17,
      hip: new Vector3(0.092, -0.142, -0.255), cycle: 0.03,
    }, holo.add);
  }

  private kestrel(k: Kit): WeaponModel {
    const bore = 0.03;
    // Frame with dust-cover rail.
    k.plate('polymer', [[-0.05, 0.014], [0.125, 0.014], [0.125, 0.002], [0.12, -0.004], [0.06, -0.006], [0.028, -0.004], [-0.034, -0.002], [-0.058, 0.008]], 0.0265, { bevel: 0.003 });
    for (let i = 0; i < 4; i++) k.block('polymer', 0, -0.007, 0.076 + i * 0.012, 0.022, 0.005, 0.0062, 0.0012);
    this.pistolGrip(k, 'polymer', -0.008, 0.029);
    k.plate('polymer', [[-0.04, 0.008], [-0.064, 0.006], [-0.07, -0.002], [-0.052, -0.012], [-0.036, -0.014]], 0.02, { bevel: 0.004 });
    this.triggerGroup(k, 0.034, -0.002);
    k.plate('steel', [[0.02, 0.006], [0.048, 0.006], [0.046, 0.012], [0.024, 0.0125]], 0.0025, { x: -0.0143, bevel: 0.0007 });
    k.pin('knurl', -0.0142, -0.012, 0.008, 0.0045, 0.003);
    k.pin('steel', 0, 0.004, 0.058, 0.0022, 0.0275).pin('steel', 0, 0.002, 0.002, 0.0022, 0.0275);
    k.turned('gunmetal', [[0.03, 0.0072], [0.135, 0.0072], [0.137, 0.0064], [0.137, 0.0047], [0.1, 0.0046]], 0, bore, 36);
    k.turned('steel', [[0.05, 0.0045], [0.124, 0.0045], [0.124, 0.0001]], 0, 0.0165, 24);
    // Reciprocating slide with lightening windows and serrations.
    k.part = 'slide';
    const win = (f: number): V2[] => slot(f, f + 0.02, bore - 0.004, bore + 0.006);
    k.plate('anodized', [[-0.06, 0.0155], [0.13, 0.0155], [0.13, 0.036], [0.124, 0.043], [-0.054, 0.043], [-0.06, 0.038]], 0.0262, { bevel: 0.003, holes: [win(0.072), win(0.098)] });
    for (let i = 0; i < 8; i++) for (const s of [-1, 1]) k.block('gunmetal', s * 0.0131, 0.029, -0.052 + i * 0.0046, 0.0012, 0.022, 0.0024, 0.0005, new Euler(0.22, 0, 0));
    for (let i = 0; i < 4; i++) for (const s of [-1, 1]) k.block('gunmetal', s * 0.0131, 0.024, 0.107 + i * 0.0046, 0.0012, 0.013, 0.0024, 0.0005, new Euler(0.22, 0, 0));
    k.mark(['KESTREL 9'], -1, 0.01325, 0.045, 0.0262, 0.036).mark(['CAL 9 MM   KS 20714'], -1, 0.01325, 0.045, 0.0205, 0.03).mark(['SABIT ARMS WORKS'], 1, 0.01325, 0.02, 0.0215, 0.036);
    k.block('steel', 0.0095, 0.0388, 0.034, 0.0085, 0.0095, 0.036, 0.001);
    k.block('black', 0, 0.0455, -0.046, 0.02, 0.0065, 0.01, 0.0012);
    for (const s of [-1, 1]) {
      k.block('black', s * 0.0062, 0.0505, -0.046, 0.0066, 0.006, 0.009, 0.001);
      k.add('accent', new SphereGeometry(0.0013, 10, 8), s * 0.0062, 0.0506, -0.0506);
    }
    k.block('black', 0, 0.049, 0.121, 0.0036, 0.0085, 0.008, 0.0008);
    k.add('accent', new SphereGeometry(0.0016, 12, 10), 0, 0.0508, 0.1168);
    k.part = 'mag';
    k.plate('gunmetal', [[0.016, -0.002], [-0.03, -0.002], [-0.046, -0.104], [-0.012, -0.108]], 0.021, { bevel: 0.002 });
    k.block('black', 0, -0.11, -0.03, 0.028, 0.011, 0.052, 0.004, new Euler(0.1, 0, 0));
    return this.finish(k, {
      muzzle: new Vector3(0, bore, -0.145), eject: new Vector3(0.014, 0.042, -0.03), sight: new Vector3(0, 0.0532, 0.046), eyeRelief: 0.3,
      hip: new Vector3(0.088, -0.118, -0.33), cycle: 0.034,
    });
  }

  private volk(k: Kit): WeaponModel {
    const bore = 0.034;
    // Monolithic bullpup-ish shell with skeleton cut-outs.
    k.plate('tan', [[-0.09, 0.058], [0.16, 0.058], [0.178, 0.046], [0.178, 0.012], [0.16, 0.0], [0.06, -0.004], [-0.04, -0.002], [-0.09, 0.004]], 0.04, {
      bevel: 0.007, holes: [slot(0.084, 0.112, 0.016, 0.026), slot(0.13, 0.158, 0.016, 0.026)],
    });
    k.plate('black', [[-0.08, 0.066], [0.15, 0.066], [0.158, 0.056], [-0.086, 0.056]], 0.03, { bevel: 0.003 });
    k.rail('black', -0.075, 0.148, 0.065);
    for (const s of [-1, 1]) {
      k.plate('polymer', [[-0.082, 0.05], [0.02, 0.05], [0.034, 0.03], [0.02, 0.01], [-0.082, 0.012]], 0.003, { x: s * 0.0212, bevel: 0.001 });
      for (const [f, u] of [[-0.07, 0.018], [-0.07, 0.044], [0.062, 0.05], [0.166, 0.04]] as V2[]) k.screw(s * 0.0208, u, f);
      k.block('knurl', s * 0.0225, 0.004, -0.012, 0.004, 0.008, 0.018, 0.0015);
    }
    k.mark(['VOLK', '5.7 MM   VK 33092'], -1, 0.0229, -0.03, 0.031, 0.036).mark(['SABIT ARMS WORKS'], 1, 0.0229, -0.03, 0.031, 0.042);
    k.block('gunmetal', 0.0208, bore + 0.004, 0.046, 0.002, 0.016, 0.05, 0.001);
    this.pistolGrip(k, 'polymer', -0.018, 0.032);
    this.triggerGroup(k, 0.032, -0.004);
    k.fluted('gunmetal', 0.17, 0.215, 0.009, 0.0018, 8, bore);
    // Ported compensator.
    k.turned('black', [[0.21, 0.008], [0.212, 0.0155], [0.224, 0.0155], [0.226, 0.013], [0.232, 0.013], [0.234, 0.0155], [0.246, 0.0155], [0.248, 0.013], [0.254, 0.013], [0.256, 0.0155], [0.272, 0.0155], [0.276, 0.0125], [0.276, 0.0045], [0.23, 0.0045]], 0, bore, 48);
    // Vertical foregrip.
    k.turned('grip', [[-0.001, 0.0001], [0, 0.012], [0.006, 0.0145], [0.03, 0.0125], [0.055, 0.0145], [0.068, 0.013], [0.07, 0.0001]], 0, 0, 28);
    // Side-folding wire stock.
    k.tube('black', [[0.014, 0.048, -0.085], [0.014, 0.05, -0.19], [0.014, 0.044, -0.205], [0.014, -0.034, -0.212], [0.014, -0.046, -0.206]], 0.0042, 40);
    k.tube('black', [[-0.014, 0.048, -0.085], [-0.014, 0.05, -0.19], [-0.014, 0.044, -0.205], [-0.014, -0.034, -0.212], [-0.014, -0.046, -0.206]], 0.0042, 40);
    k.block('rubber', 0, 0.002, -0.213, 0.038, 0.1, 0.012, 0.005);
    k.block('gunmetal', 0, 0.034, -0.092, 0.036, 0.036, 0.012, 0.004);
    // Compact reflex on a riser.
    k.block('black', 0, 0.079, 0.01, 0.024, 0.014, 0.034, 0.003);
    const c = 0.101;
    const ring = new Shape();
    ring.absarc(0, 0, 0.0165, 0, Math.PI * 2, false);
    const hole = new Path();
    hole.absarc(0, 0, 0.0142, 0, Math.PI * 2, true);
    ring.holes.push(hole);
    k.add('black', new ExtrudeGeometry(ring, { depth: 0.012, bevelEnabled: true, bevelSize: 0.0008, bevelThickness: 0.0008, bevelSegments: 3, curveSegments: 28 }), 0, c, 0.022);
    k.pin('knurl', 0.0165, 0.082, 0.002, 0.005, 0.006);
    k.part = 'bolt';
    k.block('steel', 0.017, bore + 0.004, 0.052, 0.006, 0.012, 0.034, 0.002);
    k.block('steel', -0.026, 0.05, 0.12, 0.014, 0.008, 0.01, 0.003);
    k.part = 'mag';
    // Drum: side-to-side cylinder with ribs and a clear witness window.
    k.block('black', 0, -0.018, 0.086, 0.024, 0.04, 0.036, 0.004);
    k.add('polymer', new CylinderGeometry(0.044, 0.044, 0.05, 56, 1), 0, -0.07, 0.086, new Euler(0, 0, Math.PI / 2));
    for (const s of [-1, 1]) {
      k.add('black', new CylinderGeometry(0.037, 0.0425, 0.006, 56), s * 0.0275, -0.07, 0.086, new Euler(0, 0, s > 0 ? -Math.PI / 2 : Math.PI / 2));
      k.pin('knurl', s * 0.032, -0.07, 0.086, 0.011, 0.005, 32);
      for (let i = 0; i < 12; i++) {
        const a = (i / 12) * Math.PI * 2;
        k.block('polymer', s * 0.0305, -0.07 + Math.sin(a) * 0.025, 0.086 + Math.cos(a) * 0.025, 0.003, 0.0035, 0.016, 0.001, new Euler(a, 0, 0));
      }
    }
    k.block('accent', 0, -0.114, 0.086, 0.03, 0.002, 0.014, 0.0008);
    return this.finish(k, {
      muzzle: new Vector3(0, bore, -0.285), eject: new Vector3(0.026, bore + 0.004, -0.05), sight: new Vector3(0, c, 0), eyeRelief: 0.2,
      hip: new Vector3(0.094, -0.142, -0.3), cycle: 0.024,
    }, (root) => {
      const glass = new Mesh(new CircleGeometry(0.0142, 40), reticleMaterial('#35f0c8'));
      glass.position.set(0, c, -0.016);
      root.add(glass);
    });
  }

  private summit(k: Kit): WeaponModel {
    const bore = 0.05;
    // Chassis with skeletonised fore-end.
    k.plate('anodized', [[-0.1, 0.032], [0.2, 0.032], [0.205, 0.008], [0.19, -0.004], [0.05, -0.006], [-0.03, -0.002], [-0.1, 0.004]], 0.04, { bevel: 0.0045 });
    k.plate('wood', [[0.2, 0.042], [0.43, 0.042], [0.44, 0.03], [0.42, 0.01], [0.2, 0.004]], 0.042, {
      bevel: 0.005, holes: [0, 1, 2, 3, 4].map((i) => slot(0.222 + i * 0.041, 0.254 + i * 0.041, 0.017, 0.029)),
    });
    k.turned('gunmetal', [[-0.095, 0.001], [-0.095, 0.017], [-0.09, 0.019], [0.15, 0.019], [0.155, 0.017], [0.2, 0.0155], [0.2, 0.001]], 0, bore, 48);
    k.block('black', 0.0185, bore + 0.003, 0.03, 0.004, 0.018, 0.086, 0.001);
    k.rail('black', -0.085, 0.19, bore + 0.016);
    k.rail('black', 0.25, 0.42, 0.01, 0, Math.PI);
    k.mark(['SUMMIT', 'CAL .338   SM 00417'], -1, 0.0202, 0.11, 0.0145, 0.056).mark(['SABIT ARMS WORKS'], 1, 0.0202, 0.11, 0.0145, 0.06);
    // Heavy fluted barrel and clamshell brake.
    k.turned('gunmetal', [[0.19, 0.0155], [0.26, 0.0135], [0.27, 0.0128]], 0, bore, 40);
    k.fluted('gunmetal', 0.265, 0.66, 0.0126, 0.003, 7, bore);
    k.turned('black', [[0.655, 0.01], [0.658, 0.019], [0.672, 0.02], [0.674, 0.0135], [0.682, 0.0135], [0.684, 0.021], [0.698, 0.022], [0.7, 0.0135], [0.708, 0.0135], [0.71, 0.022], [0.73, 0.02], [0.733, 0.016], [0.733, 0.006], [0.69, 0.006]], 0, bore, 48);
    this.pistolGrip(k, 'polymer', -0.05, 0.033);
    this.triggerGroup(k, 0.01, -0.004);
    // Precision stock with cheek riser and hook.
    k.plate('anodized', [[-0.1, 0.05], [-0.3, 0.054], [-0.312, 0.044], [-0.314, -0.07], [-0.298, -0.076], [-0.28, -0.068], [-0.262, -0.03], [-0.18, 0.004], [-0.1, 0.006]], 0.034, {
      bevel: 0.005, holes: [[[-0.27, -0.012], [-0.2, 0.018], [-0.2, 0.034], [-0.285, 0.034], [-0.29, 0.0]]],
    });
    k.plate('wood', [[-0.13, 0.062], [-0.262, 0.066], [-0.27, 0.056], [-0.13, 0.052]], 0.04, { bevel: 0.005 });
    k.block('rubber', 0, -0.012, -0.32, 0.04, 0.13, 0.018, 0.007);
    for (const f of [-0.16, -0.236]) k.pin('knurl', 0.021, 0.046, f, 0.0075, 0.008);
    // Folded bipod.
    k.block('black', 0, -0.004, 0.405, 0.036, 0.014, 0.03, 0.003);
    for (const s of [-1, 1]) {
      k.turned('gunmetal', [[0.25, 0.0001], [0.25, 0.008], [0.262, 0.009], [0.266, 0.0058], [0.4, 0.0058], [0.41, 0.0075], [0.418, 0.0001]], s * 0.018, -0.014, 20);
    }
    // Scope: turned tube, rings, knurled turrets.
    const so = bore + 0.062;
    k.turned('black', [[-0.075, 0.024], [-0.078, 0.0282], [-0.05, 0.0282], [-0.044, 0.0245], [-0.02, 0.0225], [-0.01, 0.017], [0.075, 0.017], [0.078, 0.02], [0.082, 0.02], [0.085, 0.017], [0.13, 0.017], [0.17, 0.0275], [0.215, 0.0275], [0.218, 0.0255], [0.216, 0.0245], [0.17, 0.0245]], 0, so, 64);
    k.turned('knurl', [[-0.074, 0.0282], [-0.073, 0.0292], [-0.056, 0.0292], [-0.055, 0.0282]], 0, so, 64);
    for (const f of [0.012, 0.105]) {
      k.turned('anodized', [[f - 0.009, 0.0172], [f - 0.009, 0.0216], [f + 0.009, 0.0216], [f + 0.009, 0.0172]], 0, so, 40);
      k.block('anodized', 0, bore + 0.033, f, 0.026, 0.026, 0.018, 0.003);
      for (const s of [-1, 1]) k.screw(s * 0.0135, bore + 0.03, f, 0.004);
    }
    k.add('knurl', new CylinderGeometry(0.0125, 0.0125, 0.017, 40), 0, so + 0.026, 0.055);
    k.add('black', new CylinderGeometry(0.0135, 0.014, 0.008, 40), 0, so + 0.0185, 0.055);
    k.pin('knurl', 0.0265, so, 0.055, 0.0115, 0.015, 40).pin('black', 0.019, so, 0.055, 0.013, 0.007, 40);
    k.pin('knurl', -0.0245, so, 0.055, 0.0125, 0.012, 40);
    k.block('accent', 0, so + 0.0347, 0.055, 0.002, 0.0008, 0.012, 0.0003);
    k.part = 'bolt';
    k.turned('steel', [[-0.045, 0.0001], [-0.045, 0.0095], [0.07, 0.0095], [0.07, 0.0001]], 0.006, bore + 0.001, 28);
    k.tube('steel', [[0.012, bore, -0.05], [0.034, bore - 0.008, -0.052], [0.052, bore - 0.024, -0.056]], 0.0044);
    k.add('knurl', new SphereGeometry(0.0105, 24, 18), 0.056, bore - 0.029, -0.057);
    k.part = 'mag';
    k.plate('gunmetal', [[0.13, -0.004], [0.052, -0.004], [0.05, -0.074], [0.128, -0.08]], 0.029, { bevel: 0.0025 });
    for (let i = 0; i < 3; i++) for (const s of [-1, 1]) k.block('black', s * 0.0146, -0.038, 0.07 + i * 0.02, 0.0015, 0.056, 0.006, 0.0006);
    k.block('black', 0, -0.08, 0.089, 0.034, 0.009, 0.084, 0.003, new Euler(-0.07, 0, 0));
    const lens = lensMaterial();
    return this.finish(k, {
      muzzle: new Vector3(0, bore, -0.74), eject: new Vector3(0.022, bore + 0.004, -0.03), sight: new Vector3(0, so, 0.07), eyeRelief: 0.066,
      hip: new Vector3(0.098, -0.162, -0.3), cycle: 0.055, lens,
    }, (root) => {
      const eye = new Mesh(new CircleGeometry(0.0245, 64), lens);
      eye.position.set(0, so, 0.0735);
      root.add(eye);
      const front = new Mesh(new CircleGeometry(0.0252, 48), new MeshPhysicalMaterial({ color: '#10202c', roughness: 0.02, metalness: 0.2, clearcoat: 1, iridescence: 1, iridescenceIOR: 1.6 }));
      front.position.set(0, so, -0.205);
      front.rotation.y = Math.PI;
      root.add(front);
    });
  }

  /** The rocket: warhead, motor and the boost charge behind it, nose at the front. `spread` stands its tail fins open, as in flight. */
  private rocketBody(k: Kit, bore: number, spread: boolean): void {
    const ogive: V2[] = [];
    for (let i = 0; i <= 14; i++) { const q = i / 14; ogive.push([0.606 + q * 0.142, 0.0132 + 0.0288 * Math.pow(1 - q * q, 0.72)]); }
    k.turned('olive', [[0.446, 0.02], [0.45, 0.0215], [0.462, 0.0232], [0.538, 0.0402], [0.546, 0.0418], [0.566, 0.0422]], 0, bore, 72);
    k.turned('olive', [[0.578, 0.0422], ...ogive, [0.748, 0.0001]], 0, bore, 72);
    // Crimped steel belt where the two halves of the shell meet.
    k.turned('gunmetal', [[0.5655, 0.041], [0.566, 0.0434], [0.569, 0.0438], [0.5705, 0.0428], [0.5735, 0.0428], [0.575, 0.0438], [0.578, 0.0434], [0.5785, 0.041]], 0, bore, 72);
    if (!k.lite) for (let i = 0; i < 12; i++) { const a = (i / 12) * Math.PI * 2; k.add('steel', new SphereGeometry(0.0013, 10, 8), Math.cos(a) * 0.0424, bore + Math.sin(a) * 0.0424, 0.5605); }
    // Nose piece: knurled collar and a plain cap.
    k.turned('black', [[0.746, 0.0001], [0.746, 0.0138], [0.7485, 0.0146], [0.755, 0.0146], [0.757, 0.0132]], 0, bore, 48);
    k.turned('knurl', [[0.757, 0.012], [0.7575, 0.0126], [0.767, 0.0122], [0.768, 0.011]], 0, bore, 48);
    k.turned('brass', [[0.768, 0.0001], [0.768, 0.0104], [0.772, 0.0098], [0.788, 0.0084], [0.7925, 0.0066], [0.794, 0.0001]], 0, bore, 40);
    // Motor: steel tube, a ring of angled vents behind the warhead, then the boost charge in its card tube.
    k.turned('gunmetal', [[0.17, 0.0001], [0.17, 0.0182], [0.174, 0.019], [0.395, 0.019], [0.397, 0.0212], [0.402, 0.0216], [0.424, 0.0216], [0.429, 0.0205], [0.446, 0.0205]], 0, bore, 56);
    if (!k.lite) for (let i = 0; i < 6; i++) { const a = (i / 6) * Math.PI * 2 + 0.3; k.add('black', new CylinderGeometry(0.0036, 0.0044, 0.011, 18), Math.cos(a) * 0.0196, bore + Math.sin(a) * 0.0196, 0.409, new Euler(0, 0, a - Math.PI / 2).set(-0.9 * Math.sin(a) + Math.PI / 2, 0.9 * Math.cos(a), 0)); }
    for (const f of [0.215, 0.3, 0.375]) k.turned('black', [[f - 0.002, 0.0188], [f - 0.0015, 0.0197], [f + 0.0015, 0.0197], [f + 0.002, 0.0188]], 0, bore, 48);
    if (!spread) k.turned('tan', [[0.115, 0.0001], [0.115, 0.0165], [0.117, 0.0178], [0.166, 0.0178], [0.168, 0.0165], [0.169, 0.0001]], 0, bore, 48);
    k.turned('black', [[spread ? 0.12 : 0.106, 0.0001], [spread ? 0.12 : 0.106, 0.013], [spread ? 0.125 : 0.11, 0.0165], [spread ? 0.17 : 0.118, 0.0165]], 0, bore, 40);
    for (let i = 0; i < 4; i++) {
      const a = (i / 4) * Math.PI * 2 + Math.PI / 4;
      if (spread) k.block('steel', Math.cos(a) * 0.075, bore + Math.sin(a) * 0.075, 0.15, 0.13, 0.0016, 0.034, 0.0006, new Euler(0, 0, a));
      else k.block('steel', Math.cos(a) * 0.0186, bore + Math.sin(a) * 0.0186, 0.205, 0.0014, 0.013, 0.07, 0.0005, new Euler(0, 0, a));
    }
    // Stencils on the shell, clear of the hand that loads it.
    for (const s of [-1, 1]) k.mark(['SABIT ARMS WORKS', '85 MM   LOT 26-04'], s, 0.0428, 0.602, bore + 0.002, 0.046, { color: '#d9c25a' });
  }

  /** Shoulder launcher: a plain steel tube in walnut heat guards, flared behind, with the rocket loaded from the front. */
  private spent = false;
  private rpg(k: Kit): WeaponModel {
    const bore = 0.066;
    const R = 0.0238;
    // Tube, open at both ends, with its muzzle ring and welded collars.
    k.turned('gunmetal', [[-0.506, 0.0305], [-0.5, 0.0305], [-0.468, 0.0275], [-0.46, R], [0.335, R], [0.338, 0.0278], [0.357, 0.0278], [0.36, 0.0268], [0.36, 0.0215], [0.352, 0.0205], [0.05, 0.0205]], 0, bore, 72);
    for (const f of [0.312, 0.098, -0.092]) k.turned('black', [[f - 0.009, R - 0.001], [f - 0.008, R + 0.0026], [f + 0.008, R + 0.0026], [f + 0.009, R - 0.001]], 0, bore, 64);
    // Flared rear with a rolled lip, dark and scorched inside.
    k.turned('gunmetal', [[-0.44, 0.0205], [-0.5, 0.0262], [-0.53, 0.0285], [-0.6, 0.0525], [-0.611, 0.0545], [-0.614, 0.0565], [-0.612, 0.0585], [-0.606, 0.0585], [-0.6, 0.0555], [-0.53, 0.0318], [-0.518, 0.031], [-0.514, 0.0322], [-0.506, 0.0322], [-0.504, 0.029]], 0, bore, 80);
    k.turned('black', [[-0.45, 0.0001], [-0.45, 0.0206]], 0, bore, 40);
    k.turned('knurl', [[-0.5135, 0.0318], [-0.513, 0.0328], [-0.507, 0.0328], [-0.5065, 0.0318]], 0, bore, 64);
    // Two walnut half shells held by steel straps: a seam along each side, shallow finger grooves.
    const guard: V2[] = [[-0.112, R], [-0.1125, 0.031], [-0.118, 0.0345], [-0.142, 0.0352]];
    for (let i = 0; i < 9; i++) guard.push([-0.158 - i * 0.026, 0.0353], [-0.163 - i * 0.026, 0.0339], [-0.17 - i * 0.026, 0.0353]);
    guard.push([-0.42, 0.0352], [-0.436, 0.0335], [-0.44, 0.03], [-0.4405, R]);
    k.turned('wood', guard.reverse(), 0, bore, 80);
    for (const s of [-1, 1]) k.block('black', s * 0.0349, bore, -0.276, 0.0012, 0.0014, 0.3, 0.0004);
    for (const f of [-0.134, -0.402]) {
      k.turned('gunmetal', [[f - 0.0065, 0.034], [f - 0.006, 0.0368], [f + 0.006, 0.0368], [f + 0.0065, 0.034]], 0, bore, 72);
      k.block('gunmetal', 0, bore - 0.0385, f, 0.012, 0.007, 0.011, 0.0012);
      for (const s of [-1, 1]) k.screw(s * 0.0064, bore - 0.039, f, 0.003);
    }
    // Ribbed front guard for the other hand.
    const ribs: V2[] = [[0.118, R], [0.1185, 0.0285], [0.122, 0.0298]];
    for (let i = 0; i < 13; i++) ribs.push([0.13 + i * 0.0125, 0.0298], [0.1325 + i * 0.0125, 0.0284], [0.1365 + i * 0.0125, 0.0284], [0.139 + i * 0.0125, 0.0298]);
    ribs.push([0.296, 0.0298], [0.299, 0.0285], [0.2995, R]);
    k.turned('polymer', ribs, 0, bore, 72);
    k.rail('anodized', 0.13, 0.288, bore + 0.0288);
    // Trigger housing on a saddle under the tube.
    k.plate('anodized', [[-0.084, 0.03], [0.074, 0.03], [0.086, 0.044], [0.086, 0.052], [-0.094, 0.052], [-0.094, 0.038]], 0.026, { bevel: 0.003 });
    k.plate('anodized', [[-0.078, 0.032], [0.066, 0.032], [0.066, 0.002], [0.058, -0.004], [-0.058, -0.004], [-0.07, 0.0], [-0.078, 0.008]], 0.03, { bevel: 0.003 });
    for (const f of [0.052, -0.06]) for (const u of [0.024, 0.006]) k.screw(-0.0152, u, f, 0.003).screw(0.0152, u, f, 0.003);
    k.pin('steel', 0, 0.012, -0.004, 0.003, 0.0318).pin('knurl', -0.0165, 0.014, -0.036, 0.0055, 0.005);
    k.plate('black', [[-0.036, 0.01], [-0.014, 0.014], [-0.014, 0.019], [-0.036, 0.018]], 0.003, { x: -0.0175, bevel: 0.0008 });
    k.mark(['SABIT ARMS WORKS', 'RPG   CAL 40 / 85 MM', 'SER. NO. SA 700126'], -1, 0.01535, 0.026, 0.0178, 0.046);
    k.mark(['SAFE'], -1, 0.0154, -0.05, 0.022, 0.0075).mark(['FIRE'], -1, 0.0154, -0.03, 0.0245, 0.0075);
    k.mark(['REAR DANGER AREA', 'KEEP CLEAR'], -1, 0.0366, -0.33, bore, 0.052, { color: '#e2dccb', align: 'center' }).mark(['REAR DANGER AREA', 'KEEP CLEAR'], 1, 0.0366, -0.33, bore, 0.052, { color: '#e2dccb', align: 'center' });
    this.pistolGrip(k, 'polymer', -0.03);
    this.triggerGroup(k, 0.026, -0.004);
    // Second grip further back.
    k.plate('grip', [[-0.148, 0.026], [-0.186, 0.026], [-0.194, -0.02], [-0.204, -0.062], [-0.176, -0.068], [-0.164, -0.03], [-0.156, -0.004]], 0.027, { bevel: 0.007 });
    k.block('black', 0, 0.027, -0.168, 0.03, 0.007, 0.052, 0.002).block('black', 0, -0.066, -0.19, 0.024, 0.006, 0.03, 0.002);
    // Sling loops.
    for (const f of [0.312, -0.452]) k.tube('steel', [[-0.0235, bore + 0.008, f - 0.012], [-0.034, bore + 0.004, f - 0.011], [-0.036, bore, f], [-0.034, bore + 0.004, f + 0.011], [-0.0235, bore + 0.008, f + 0.012]], 0.0017, 26);
    // Open sights on tall posts, high enough to see over the warhead.
    const eye = bore + 0.084;
    k.block('black', 0, bore + 0.0275, -0.024, 0.02, 0.009, 0.04, 0.002);
    k.plate('black', [[-0.034, bore + 0.03], [-0.014, bore + 0.03], [-0.02, eye - 0.013], [-0.028, eye - 0.013]], 0.007, { bevel: 0.0012 });
    k.block('black', 0, eye - 0.0105, -0.024, 0.026, 0.006, 0.007, 0.001);
    for (const s of [-1, 1]) {
      k.block('black', s * 0.0078, eye - 0.0045, -0.024, 0.0104, 0.009, 0.006, 0.0009);
      k.add('accent', new SphereGeometry(0.0012, 12, 10), s * 0.0062, eye - 0.0035, -0.0272);
      k.pin('knurl', s * 0.0145, eye - 0.0105, -0.024, 0.0042, 0.004);
    }
    k.turned('black', [[0.298, R], [0.2985, 0.0275], [0.3115, 0.0275], [0.312, R]], 0, bore, 56);
    k.plate('black', [[0.297, bore + 0.026], [0.313, bore + 0.026], [0.3085, eye - 0.014], [0.3015, eye - 0.014]], 0.006, { bevel: 0.001 });
    if (!k.lite) {
      const hood = new TorusGeometry(0.0125, 0.0014, 14, 44);
      k.add('black', hood, 0, eye - 0.0015, 0.305);
    }
    k.block('black', 0, eye - 0.0075, 0.305, 0.0024, 0.0145, 0.003, 0.0005);
    k.add('accent', new SphereGeometry(0.0014, 12, 10), 0, eye - 0.0006, 0.3032);
    // Hammer spur the thumb draws back.
    k.part = 'bolt';
    k.plate('steel', [[-0.076, 0.012], [-0.084, 0.016], [-0.096, 0.03], [-0.102, 0.031], [-0.1, 0.025], [-0.09, 0.008], [-0.078, 0.004]], 0.008, { bevel: 0.0012 });
    for (let i = 0; i < 4; i++) k.block('black', 0, 0.0318 - i * 0.0014, -0.0965 + i * 0.0022 - 0.003, 0.0086, 0.0009, 0.0012, 0.0003);
    k.part = 'mag';
    if (!this.spent) this.rocketBody(k, bore, false);
    return this.finish(k, {
      muzzle: new Vector3(0, bore, -0.37), eject: new Vector3(0, 0.02, 0.088), sight: new Vector3(0, eye, 0.024), eyeRelief: 0.33,
      hip: new Vector3(0.122, -0.162, -0.29), cycle: 0.006,
    });
  }

  /** The rocket in the air, nose along -Z, its middle at the origin. */
  static flyingRocket(): BufferGeometry {
    const k = new Kit();
    const f = new WeaponModelFactory();
    f.rocketBody(k, 0, true);
    return k.flat(f.mats).translate(0, 0, 0.45);
  }

  /** Cross-shaped flash card shared by every weapon. */
  static muzzleFlash(): { group: Group; material: ShaderMaterial } {
    const material = new ShaderMaterial({
      transparent: true, depthWrite: false, blending: AdditiveBlending, side: DoubleSide,
      uniforms: { life: { value: 0 }, seed: { value: 0 } },
      vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: /* glsl */ `
        varying vec2 vUv; uniform float life, seed;
        float h(float n) { return fract(sin(n * 91.7 + seed * 13.1) * 43758.5); }
        void main() {
          vec2 c = (vUv - 0.5) * 2.0;
          float r = length(c); float a = atan(c.y, c.x);
          float k = a / 6.2831 * 9.0 + 4.5;
          float spikes = mix(h(floor(k)), h(mod(floor(k) + 1.0, 9.0)), smoothstep(0.0, 1.0, fract(k)));
          float edge = 0.25 + 0.7 * spikes;
          float m = smoothstep(edge, 0.0, r);
          vec3 col = mix(vec3(1.0, 0.42, 0.08), vec3(1.0, 0.93, 0.7), m * m) * m * 7.0 * life;
          gl_FragColor = vec4(col, m * life * 0.6);
        }`,
    });
    const group = new Group();
    const front = new Mesh(new PlaneGeometry(0.2, 0.2), material);
    group.add(front);
    for (const r of [0, Math.PI / 2]) {
      const side = new Mesh(new PlaneGeometry(0.26, 0.1), material);
      side.rotation.set(r, Math.PI / 2, 0, 'XYZ');
      side.position.z = -0.08;
      group.add(side);
    }
    return { group, material };
  }

  /** Bottle-necked case used by the ejection pool. */
  static casing(): BufferGeometry {
    const g = new LatheGeometry([[0, 0.0001], [0, 0.0048], [0.0012, 0.0048], [0.0016, 0.0041], [0.0026, 0.0041], [0.003, 0.0048], [0.03, 0.0046], [0.035, 0.0032], [0.043, 0.0032], [0.043, 0.0026], [0.01, 0.0026]].map(([y, r]) => new Vector2(r, (y as number) - 0.02)), 18);
    return g;
  }

  /** The same gun for other fighters' hands, without the parts nobody can see from there. */
  static botWeapon(id: WeaponId, spent = false): BufferGeometry {
    const key = spent ? `${id}-spent` : id;
    let g = WeaponModelFactory.inHand.get(key);
    if (!g) {
      const k = new Kit(true);
      const f = new WeaponModelFactory();
      f.spent = spent;
      f.assemble(id, k);
      g = k.flat(f.mats);
      WeaponModelFactory.inHand.set(key, g);
    }
    return g;
  }
}
