import {
  AdditiveBlending, BoxGeometry, type BufferGeometry, CapsuleGeometry, CatmullRomCurve3, CircleGeometry, Color, CylinderGeometry, DoubleSide,
  ExtrudeGeometry, Group, LatheGeometry, Matrix4, Mesh, MeshPhysicalMaterial, MeshStandardMaterial, type Object3D, Path, PlaneGeometry, Quaternion, Euler,
  ShaderMaterial, Shape, SphereGeometry, type Texture, TubeGeometry, Vector2, Vector3,
} from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { normalizeGeometry } from '../world/Batcher';
import { TileNoise, bakePBR } from '../world/Textures';
import { lerp, smoothstep } from '../core/math';
import { RELOADS } from './ReloadClips';
import type { WeaponId } from './WeaponDefs';

/** Moving groups. Everything else is baked into the static body. */
export type PartName = 'body' | 'slide' | 'bolt' | 'mag' | 'trigger' | 'leftHand' | 'rightHand' | 'gripHand' | 'flatHand';

export interface WeaponModel {
  root: Group;
  parts: Partial<Record<PartName, Group>>;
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

interface Mats {
  gunmetal: MeshStandardMaterial;
  black: MeshStandardMaterial;
  anodized: MeshStandardMaterial;
  bronze: MeshStandardMaterial;
  polymer: MeshStandardMaterial;
  tan: MeshStandardMaterial;
  knurl: MeshStandardMaterial;
  steel: MeshStandardMaterial;
  brass: MeshStandardMaterial;
  accent: MeshStandardMaterial;
  glove: MeshStandardMaterial;
  sleeve: MeshStandardMaterial;
}

function buildMaterials(): Mats {
  const n = new TileNoise(404);
  // Machined steel: long directional scratches, slightly polished on the high spots.
  const brushed = bakePBR(512, 0.11, 0.7, (u, v, t) => {
    const s = n.sample(u * 0.06, v, 256) * 0.6 + n.sample(u * 0.2, v, 128) * 0.4;
    const wear = smoothstep(0.62, 0.8, n.fbm(u, v, 6, 4));
    const k = 0.78 + s * 0.2 + wear * 0.12;
    t.r = t.g = t.b = k;
    t.height = s * 0.35;
    t.rough = 0.34 + s * 0.2 - wear * 0.12;
    t.metal = 0.96;
  });
  // Bead-blasted, dyed aluminium.
  const blasted = bakePBR(512, 0.06, 0.45, (u, v, t) => {
    const g = n.sample(u, v, 220);
    const smudge = n.fbm(u, v, 5, 4);
    t.r = t.g = t.b = 0.88 + g * 0.1 - smudge * 0.08;
    t.height = g * 0.5;
    t.rough = 0.44 + smudge * 0.2 + g * 0.06;
    t.metal = 0.82;
  });
  // Moulded polymer with laser stippling.
  const stipple = bakePBR(512, 0.035, 1.6, (u, v, t) => {
    const x = (u * 20 + (Math.floor(v * 20) % 2) * 0.5) % 1;
    const y = (v * 20) % 1;
    const dot = 1 - smoothstep(0.2, 0.42, Math.hypot(x - 0.5, y - 0.5));
    t.r = t.g = t.b = 0.86 + dot * 0.12;
    t.height = dot;
    t.rough = lerp(0.78, 0.58, dot);
    t.metal = 0;
  });
  const smoothPoly = bakePBR(256, 0.05, 0.5, (u, v, t) => {
    const g = n.sample(u, v, 128);
    t.r = t.g = t.b = 0.9 + g * 0.08;
    t.height = g * 0.4;
    t.rough = 0.56 + g * 0.12;
    t.metal = 0;
  });
  // Diamond knurling for turrets, controls and grips.
  const diamond = bakePBR(256, 0.012, 5, (u, v, t) => {
    const a = Math.abs((((u + v) * 6) % 1) - 0.5);
    const b = Math.abs((((u - v + 2) * 6) % 1) - 0.5);
    const h = Math.min(a, b) * 2;
    t.r = t.g = t.b = 0.8 + h * 0.2;
    t.height = h;
    t.rough = 0.4;
    t.metal = 0.9;
  });
  const weave = bakePBR(256, 0.018, 1.8, (u, v, t) => {
    const w = Math.sin(u * Math.PI * 24) * Math.sin(v * Math.PI * 24);
    t.r = t.g = t.b = 0.8 + w * 0.12 + n.fbm(u, v, 5, 3) * 0.1;
    t.height = w * 0.5 + 0.5;
    t.rough = 0.92;
    t.metal = 0;
  });
  const make = (m: { map: Texture; normalMap: Texture; ormMap: Texture }, color: string, ns: number, extra: object = {}): MeshStandardMaterial => {
    const mat = new MeshStandardMaterial({
      map: m.map, normalMap: m.normalMap, roughnessMap: m.ormMap, metalnessMap: m.ormMap, roughness: 1, metalness: 1, color, ...extra,
    });
    mat.normalScale.set(ns, ns);
    return mat;
  };
  return {
    gunmetal: make(brushed, '#4c5157', 0.35),
    black: make(blasted, '#24272b', 0.4),
    anodized: make(blasted, '#3a4148', 0.4),
    bronze: make(blasted, '#96683c', 0.4),
    polymer: make(stipple, '#25282b', 0.8),
    tan: make(smoothPoly, '#a98d66', 0.5),
    knurl: make(diamond, '#3b3f44', 0.9),
    steel: make(brushed, '#b9bfc4', 0.35),
    brass: make(brushed, '#d8a548', 0.25),
    accent: new MeshStandardMaterial({ color: '#ff8a1e', roughness: 0.4, metalness: 0.2, emissive: '#ff6a00', emissiveIntensity: 0.35 }),
    glove: make(weave, '#3b3a38', 0.7),
    sleeve: make(weave, '#5d6a4c', 0.8),
  };
}

type MatName = keyof Mats;
type V2 = [number, number];

/** Kitbash helper: +f is towards the muzzle (-Z), +u is up, +x is right. */
class Kit {
  private readonly bins = new Map<PartName, Map<MatName, BufferGeometry[]>>();
  part: PartName = 'body';

  add(mat: MatName, geo: BufferGeometry, x = 0, u = 0, f = 0, rot?: Euler): this {
    const g = normalizeGeometry(geo, null);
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
    const rr = Math.min(r, w / 2.05, h / 2.05, l / 2.05);
    return this.add(mat, new RoundedBoxGeometry(w, h, l, 3, rr), x, u, f, rot);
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
    for (const h of holes) shape.holes.push(new Path(h.map(([a, b]) => new Vector2(a, b))));
    const g = new ExtrudeGeometry(shape, {
      depth: Math.max(0.0005, width - bevel * 2), bevelEnabled: true, bevelThickness: bevel, bevelSize: bevel * 0.9, bevelOffset: -bevel * 0.9, bevelSegments: 3, curveSegments: 14,
    });
    g.translate(0, 0, -(width - bevel * 2) / 2);
    g.rotateY(Math.PI / 2);
    return this.add(mat, g, x);
  }

  /** Turned part on the bore axis from [forward, radius] stations. */
  turned(mat: MatName, stations: V2[], x = 0, u = 0, seg = 40): this {
    const g = new LatheGeometry(stations.map(([f, r]) => new Vector2(Math.max(r, 0.00001), f)), seg);
    g.rotateX(-Math.PI / 2);
    return this.add(mat, g, x, u, 0);
  }

  /** Barrel section with milled flutes. */
  fluted(mat: MatName, f0: number, f1: number, r: number, depth: number, flutes: number, u = 0): this {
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
    const n = Math.floor(len / 0.0101);
    for (let i = 0; i < n; i++) {
      this.block(mat, x + up.x * 0.0055, u + up.y * 0.0055, f0 + 0.005 + i * 0.0101, 0.0211, 0.0042, 0.0052, 0.0009, rot);
    }
    return this;
  }

  /** Side-to-side cylinder: pins, turrets, selectors. */
  pin(mat: MatName, x: number, u: number, f: number, r: number, len: number, seg = 24): this {
    return this.add(mat, new CylinderGeometry(r, r, len, seg, 1), x, u, f, new Euler(0, 0, Math.PI / 2));
  }

  screw(x: number, u: number, f: number, r = 0.0032): this {
    const s = Math.sign(x) || 1;
    this.pin('steel', x, u, f, r, 0.002, 20);
    return this.add('black', new CylinderGeometry(r * 0.5, r * 0.5, 0.0021, 6), x + s * 0.0002, u, f, new Euler(0, 0, Math.PI / 2));
  }

  tube(mat: MatName, points: [number, number, number][], r: number, seg = 22): this {
    const curve = new CatmullRomCurve3(points.map(([x, u, f]) => new Vector3(x, u, -f)));
    this.add(mat, new TubeGeometry(curve, seg, r, 12));
    for (const p of [points[0], points[points.length - 1]] as [number, number, number][]) this.add(mat, new SphereGeometry(r, 12, 10), p[0], p[1], p[2]);
    return this;
  }

  build(mats: Mats): { root: Group; parts: Partial<Record<PartName, Group>>; triangles: number } {
    const root = new Group();
    const parts: Partial<Record<PartName, Group>> = {};
    let triangles = 0;
    for (const [name, bin] of this.bins) {
      const group = new Group();
      group.name = name;
      for (const [mat, list] of bin) {
        const merged = mergeGeometries(list);
        triangles += merged.getAttribute('position').count / 3;
        group.add(new Mesh(merged, mats[mat]));
      }
      parts[name] = group;
      root.add(group);
    }
    return { root, parts, triangles };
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
  readonly mats = buildMaterials();
  private readonly models = new Map<WeaponId, WeaponModel>();
  private readonly loader = new GLTFLoader();
  /** Fired once a custom model has replaced the procedural one. */
  onReplaced: ((id: WeaponId) => void) | null = null;

  get(id: WeaponId): WeaponModel {
    let m = this.models.get(id);
    if (!m) {
      m = { kestrel: () => this.kestrel(), ar15: () => this.ar15(), volk: () => this.volk(), summit: () => this.summit() }[id]();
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
    for (const o of [...model.root.children]) if (o !== model.parts.leftHand && o !== model.parts.rightHand) model.root.remove(o);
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

  /** Gloved right hand wrapped around a grip whose top sits at the origin. */
  private rightHand(k: Kit, gx = 0.017, trigger: V2 = [0.052, -0.014], drop = 0): void {
    k.part = 'rightHand';
    const y = drop;
    k.block('glove', gx + 0.012, -0.052 + y, -0.012, 0.026, 0.088, 0.066, 0.012);
    k.block('glove', 0.006, -0.046 + y, -0.04, 0.042, 0.08, 0.03, 0.013);
    [0, 1, 2].forEach((i) => {
      const u = -0.04 - i * 0.0205 + y;
      const f = 0.03 - i * 0.005;
      k.tube('glove', [[gx + 0.017, u, f - 0.03], [gx + 0.013, u - 0.002, f + 0.004], [0.002, u - 0.004, f + 0.019], [-gx - 0.007, u - 0.003, f + 0.004], [-gx - 0.007, u - 0.002, f - 0.017]], 0.0102 - i * 0.0004);
      k.block('polymer', gx + 0.024, u, f - 0.02, 0.007, 0.015, 0.024, 0.003);
    });
    k.tube('glove', [[gx + 0.016, -0.02 + y, -0.006], [gx + 0.013, -0.014 + y, 0.024], [gx + 0.004, trigger[1], trigger[0] - 0.004], [0.003, trigger[1] - 0.001, trigger[0] + 0.002]], 0.0094);
    k.tube('glove', [[gx + 0.004, -0.016 + y, -0.042], [-0.008, -0.008 + y, -0.034], [-gx - 0.007, -0.012 + y, -0.006], [-gx - 0.006, -0.014 + y, 0.02]], 0.0112);
    this.forearm(k, new Vector3(gx + 0.01, -0.07 + y, 0.05), new Vector3(0.115, -0.235, 0.36));
  }

  private forearm(k: Kit, wrist: Vector3, elbow: Vector3): void {
    const d = new Vector3().subVectors(elbow, wrist);
    const len = d.length();
    const q = new Euler().setFromQuaternion(new Quaternion().setFromUnitVectors(new Vector3(0, 1, 0), d.clone().normalize()));
    const at = (t: number): [number, number, number] => { const p = wrist.clone().addScaledVector(d, t); return [p.x, p.y, -p.z]; };
    k.add('glove', new CapsuleGeometry(0.029, 0.03, 8, 20), ...at(0.02), q);
    k.add('polymer', new CylinderGeometry(0.037, 0.034, 0.03, 28), ...at(0.15), q);
    k.add('sleeve', new CylinderGeometry(0.056, 0.036, len * 0.85, 28, 6), ...at(0.58), q);
    k.add('accent', new CylinderGeometry(0.0405, 0.0398, 0.006, 28), ...at(0.24), q);
  }

  /** Left hand cradling a fore-end centred at forward distance `f`, underside at height `u`. */
  private leftHand(k: Kit, f: number, u: number, half: number, elbow = new Vector3(-0.17, -0.27, 0.16)): void {
    k.part = 'leftHand';
    k.block('glove', -0.006, u - 0.014, f, 0.062, 0.026, 0.086, 0.012);
    for (let i = 0; i < 4; i++) {
      const ff = f + 0.032 - i * 0.021;
      k.tube('glove', [[-0.01, u - 0.014, ff], [half * 0.6, u - 0.013, ff + 0.003], [half + 0.0095, u + 0.008, ff + 0.004], [half + 0.007, u + 0.031, ff + 0.002]], 0.0102 - (i === 3 ? 0.001 : 0));
      k.block('polymer', half + 0.013, u + 0.004, ff + 0.004, 0.008, 0.02, 0.014, 0.003);
    }
    k.tube('glove', [[-0.02, u - 0.008, f - 0.03], [-half - 0.012, u + 0.008, f - 0.008], [-half - 0.009, u + 0.031, f + 0.018]], 0.0115);
    this.forearm(k, new Vector3(-0.022, u - 0.024, -f + 0.05), elbow);
  }

  /** The support hand's two working poses, each modelled around its own palm: closed on a magazine, and open for a slap or a pull. */
  private workingHands(k: Kit, id: WeaponId): void {
    const [w, l] = RELOADS[id].half;
    k.part = 'gripHand';
    // Palm on the left of the magazine, fingers round the front, thumb along the back.
    k.block('glove', -w - 0.017, -0.006, -0.002, 0.024, 0.086, Math.min(0.07, l * 2 + 0.014), 0.011);
    for (let i = 0; i < 4; i++) {
      const u = 0.028 - i * 0.0205;
      const r = 0.0102 - (i === 3 ? 0.0012 : 0);
      k.tube('glove', [[-w - 0.018, u, l * 0.55], [-w - 0.008, u + 0.001, l + 0.008], [0, u + 0.002, l + 0.0125], [w + 0.007, u + 0.002, l + 0.004], [w + 0.0095, u + 0.001, l * 0.35]], r);
      k.block('polymer', -w - 0.004, u + 0.001, l + 0.0145, 0.018, 0.013, 0.007, 0.003, new Euler(0, 0.55, 0));
    }
    k.tube('glove', [[-w - 0.018, -0.012, -l * 0.6], [-w - 0.012, 0.016, -l - 0.007], [-w * 0.3, 0.036, -l - 0.0105]], 0.0115);
    this.forearm(k, new Vector3(-w - 0.024, -0.05, 0.026), new Vector3(-w - 0.15, -0.26, 0.25));
    k.part = 'flatHand';
    k.block('glove', -0.013, 0, 0, 0.024, 0.08, 0.076, 0.011);
    for (let i = 0; i < 4; i++) {
      const u = 0.029 - i * 0.0195;
      const reach = [0.082, 0.092, 0.086, 0.07][i] as number;
      k.tube('glove', [[-0.013, u, 0.03], [-0.014, u * 1.06, 0.058], [-0.006, u * 1.08, reach]], 0.0098 - (i === 3 ? 0.0012 : 0));
      k.block('polymer', -0.0255, u, 0.03, 0.007, 0.014, 0.02, 0.003);
    }
    k.tube('glove', [[-0.012, 0.03, -0.02], [-0.008, 0.052, 0.008], [-0.002, 0.058, 0.034]], 0.0112);
    this.forearm(k, new Vector3(-0.02, -0.022, 0.05), new Vector3(-0.15, -0.2, 0.29));
  }

  private pistolGrip(k: Kit, mat: MatName, f = 0, w = 0.03): void {
    k.plate(mat, [[f + 0.026, 0.004], [f + 0.022, -0.02], [f + 0.012, -0.034], [f + 0.014, -0.05], [f + 0.002, -0.066], [f + 0.003, -0.082], [f - 0.008, -0.104], [f - 0.046, -0.1], [f - 0.034, -0.06], [f - 0.03, -0.02], [f - 0.036, 0.004]], w, { bevel: 0.007 });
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

  private finish(k: Kit, info: Omit<WeaponModel, 'root' | 'parts' | 'triangles' | 'lens' | 'rounds'> & { lens?: ShaderMaterial }, extra?: (root: Group) => void): WeaponModel {
    const b = k.build(this.mats);
    extra?.(b.root);
    const rounds = b.parts.mag?.children.find((o) => (o as Mesh).material === this.mats.brass) ?? null;
    return { ...info, ...b, lens: info.lens ?? null, rounds };
  }

  // ------------------------------------------------------------------ the arsenal

  private ar15(): WeaponModel {
    const k = new Kit();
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
      const slots = i === 0 ? [] : [0, 1, 2, 3, 4, 5].map((s) => slot(hg0 + 0.02 + s * 0.039, hg0 + 0.05 + s * 0.039, -0.0036, 0.0036));
      const shape = new Shape([new Vector2(hg0, -0.0102), new Vector2(hg1 - (i % 2 ? 0.006 : 0), -0.0102), new Vector2(hg1 - (i % 2 ? 0.006 : 0), 0.0102), new Vector2(hg0, 0.0102)]);
      for (const s of slots) shape.holes.push(new Path(s.map(([x, y]) => new Vector2(x, y))));
      const g = new ExtrudeGeometry(shape, { depth: 0.0022, bevelEnabled: true, bevelSize: 0.0007, bevelThickness: 0.0007, bevelSegments: 2, curveSegments: 6 });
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
    k.block('black', 0, 0.006, -0.268, 0.035, 0.12, 0.012, 0.005);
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
    this.rightHand(k, 0.016, [0.028, -0.014]);
    this.leftHand(k, 0.265, 0.008, 0.024);
    this.workingHands(k, 'ar15');
    return this.finish(k, {
      muzzle: new Vector3(0, bore, -0.49), eject: new Vector3(0.024, bore, -0.05), sight: new Vector3(0, holo.center, 0.0), eyeRelief: 0.17,
      hip: new Vector3(0.092, -0.142, -0.255), cycle: 0.03,
    }, holo.add);
  }

  private kestrel(): WeaponModel {
    const k = new Kit();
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
    this.rightHand(k, 0.0155, [0.036, -0.012]);
    // Support hand wraps over the firing hand.
    k.part = 'leftHand';
    k.block('glove', -0.03, -0.056, 0.004, 0.026, 0.08, 0.07, 0.012);
    for (let i = 0; i < 4; i++) {
      const u = -0.032 - i * 0.0195;
      k.tube('glove', [[-0.034, u, 0.012], [-0.022, u - 0.002, 0.047], [0.006, u - 0.003, 0.061], [0.034, u - 0.002, 0.045], [0.044, u, 0.02]], 0.0098);
    }
    k.tube('glove', [[-0.03, -0.024, -0.018], [-0.026, -0.006, 0.014], [-0.021, 0.0, 0.05]], 0.0108);
    this.forearm(k, new Vector3(-0.036, -0.075, 0.03), new Vector3(-0.19, -0.24, 0.32));
    this.workingHands(k, 'kestrel');
    return this.finish(k, {
      muzzle: new Vector3(0, bore, -0.145), eject: new Vector3(0.014, 0.042, -0.03), sight: new Vector3(0, 0.0532, 0.046), eyeRelief: 0.3,
      hip: new Vector3(0.088, -0.118, -0.33), cycle: 0.034,
    });
  }

  private volk(): WeaponModel {
    const k = new Kit();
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
    k.block('gunmetal', 0.0208, bore + 0.004, 0.046, 0.002, 0.016, 0.05, 0.001);
    this.pistolGrip(k, 'polymer', -0.018, 0.032);
    this.triggerGroup(k, 0.032, -0.004);
    k.fluted('gunmetal', 0.17, 0.215, 0.009, 0.0018, 8, bore);
    // Ported compensator.
    k.turned('black', [[0.21, 0.008], [0.212, 0.0155], [0.224, 0.0155], [0.226, 0.013], [0.232, 0.013], [0.234, 0.0155], [0.246, 0.0155], [0.248, 0.013], [0.254, 0.013], [0.256, 0.0155], [0.272, 0.0155], [0.276, 0.0125], [0.276, 0.0045], [0.23, 0.0045]], 0, bore, 48);
    // Vertical foregrip.
    k.turned('polymer', [[-0.001, 0.0001], [0, 0.012], [0.006, 0.0145], [0.03, 0.0125], [0.055, 0.0145], [0.068, 0.013], [0.07, 0.0001]], 0, 0, 28);
    // Side-folding wire stock.
    k.tube('black', [[0.014, 0.048, -0.085], [0.014, 0.05, -0.19], [0.014, 0.044, -0.205], [0.014, -0.034, -0.212], [0.014, -0.046, -0.206]], 0.0042, 40);
    k.tube('black', [[-0.014, 0.048, -0.085], [-0.014, 0.05, -0.19], [-0.014, 0.044, -0.205], [-0.014, -0.034, -0.212], [-0.014, -0.046, -0.206]], 0.0042, 40);
    k.block('polymer', 0, 0.002, -0.213, 0.038, 0.1, 0.012, 0.005);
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
    this.rightHand(k, 0.0165, [0.034, -0.014]);
    this.leftHand(k, 0.15, 0.002, 0.021, new Vector3(-0.18, -0.26, 0.24));
    this.workingHands(k, 'volk');
    return this.finish(k, {
      muzzle: new Vector3(0, bore, -0.285), eject: new Vector3(0.026, bore + 0.004, -0.05), sight: new Vector3(0, c, 0), eyeRelief: 0.2,
      hip: new Vector3(0.094, -0.142, -0.3), cycle: 0.024,
    }, (root) => {
      const glass = new Mesh(new CircleGeometry(0.0142, 40), reticleMaterial('#35f0c8'));
      glass.position.set(0, c, -0.016);
      root.add(glass);
    });
  }

  private summit(): WeaponModel {
    const k = new Kit();
    const bore = 0.05;
    // Chassis with skeletonised fore-end.
    k.plate('anodized', [[-0.1, 0.032], [0.2, 0.032], [0.205, 0.008], [0.19, -0.004], [0.05, -0.006], [-0.03, -0.002], [-0.1, 0.004]], 0.04, { bevel: 0.0045 });
    k.plate('tan', [[0.2, 0.042], [0.43, 0.042], [0.44, 0.03], [0.42, 0.01], [0.2, 0.004]], 0.042, {
      bevel: 0.005, holes: [0, 1, 2, 3, 4].map((i) => slot(0.222 + i * 0.041, 0.254 + i * 0.041, 0.017, 0.029)),
    });
    k.turned('gunmetal', [[-0.095, 0.001], [-0.095, 0.017], [-0.09, 0.019], [0.15, 0.019], [0.155, 0.017], [0.2, 0.0155], [0.2, 0.001]], 0, bore, 48);
    k.block('black', 0.0185, bore + 0.003, 0.03, 0.004, 0.018, 0.086, 0.001);
    k.rail('black', -0.085, 0.19, bore + 0.016);
    k.rail('black', 0.25, 0.42, 0.01, 0, Math.PI);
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
    k.plate('polymer', [[-0.13, 0.062], [-0.262, 0.066], [-0.27, 0.056], [-0.13, 0.052]], 0.04, { bevel: 0.005 });
    k.block('polymer', 0, -0.012, -0.32, 0.04, 0.13, 0.018, 0.007);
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
    this.rightHand(k, 0.0175, [0.012, -0.014]);
    this.leftHand(k, 0.27, 0.0, 0.022);
    this.workingHands(k, 'summit');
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

  /** Simplified silhouettes for bots: same proportions, a fraction of the cost. */
  static botWeapon(id: WeaponId): BufferGeometry {
    const parts: BufferGeometry[] = [];
    const c = new Color('#24272b');
    const b = (w: number, h: number, l: number, u: number, f: number, col = c): void => {
      const g = new BoxGeometry(w, h, l);
      g.translate(0, u, -f);
      parts.push(normalizeGeometry(g, col));
    };
    if (id === 'summit') {
      b(0.05, 0.08, 0.5, 0.03, 0.02); b(0.03, 0.03, 0.75, 0.05, 0.55); b(0.05, 0.05, 0.3, 0.12, 0.05, new Color('#111417')); b(0.05, 0.13, 0.05, -0.05, -0.02); b(0.04, 0.12, 0.2, 0.0, -0.3);
    } else if (id === 'volk') {
      b(0.055, 0.08, 0.3, 0.03, 0.05, new Color('#8d7450')); b(0.03, 0.03, 0.14, 0.035, 0.25); b(0.06, 0.1, 0.09, -0.07, 0.09); b(0.04, 0.11, 0.05, -0.06, -0.02);
    } else {
      b(0.045, 0.09, 0.26, 0.025, 0.02); b(0.05, 0.05, 0.27, 0.045, 0.27, new Color('#80603a')); b(0.02, 0.02, 0.12, 0.045, 0.45); b(0.03, 0.16, 0.06, -0.08, 0.09); b(0.04, 0.11, 0.05, -0.06, -0.03); b(0.04, 0.1, 0.18, 0.02, -0.18);
    }
    return mergeGeometries(parts);
  }
}
