import {
  BackSide, BoxGeometry, CustomBlending, AddEquation, ClampToEdgeWrapping, DynamicDrawUsage, HalfFloatType, InstancedBufferAttribute, InstancedBufferGeometry, Matrix4, Mesh, OneFactor, OneMinusSrcAlphaFactor,
  type PerspectiveCamera, Quaternion, SRGBColorSpace, Scene, ShaderMaterial, type Texture, TextureLoader, Vector2, Vector3, type WebGLRenderer, WebGLRenderTarget,
} from 'three';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import reliefUrl from '../assets/marks_relief.webp?url';
import marksUrl from '../assets/marks.webp?url';
import type { SurfaceKind } from '../core/EventBus';
import type { Physics } from '../core/Physics';
import { rand } from '../core/math';
import { SMOKE_AIR } from './Blasts';
import { Grime } from './Grime';

const MAX = 420;
/** Pixels across one picture of the 4 x 4 sheet. */
const CELL = 384;
const HOLES: Record<Exclude<SurfaceKind, 'glass'>, number[]> = { concrete: [0, 1, 2, 3], metal: [4, 5, 6, 7], wood: [8, 9], asphalt: [10] };
export const BLOOD = { spatter: 12, splash: 13, pool: 14, drops: 15 } as const;
export type BloodKind = keyof typeof BLOOD;
const OUT = new Vector3(0, 0, 1);
const UP = new Vector3(0, 1, 0);

interface Mark {
  handle: number;
  /** Final width, and how long it takes to spread that far. */
  size: number;
  spread: number;
  age: number;
}

/**
 * Bullet holes and blood, laid onto the finished picture of the world. Each is a box in space; whatever is seen inside it gets the mark.
 * They sit on what is drawn, not on the simpler shape bullets collide with, and follow every ledge and corner.
 */
export class Marks {
  count = 0;
  /** The dirt of the stage, underneath. */
  readonly grime = new Grime();
  private readonly scene = new Scene();
  private readonly material: ShaderMaterial;
  private readonly geometry: InstancedBufferGeometry;
  private readonly at = new Float32Array(MAX * 4);
  private readonly turn = new Float32Array(MAX * 4);
  /** width, cell, strength */
  private readonly look = new Float32Array(MAX * 3);
  private readonly attrs: InstancedBufferAttribute[];
  private readonly marks: (Mark | null)[] = Array.from({ length: MAX }, () => null);
  private next = 0;
  private dirty = false;
  private target: WebGLRenderTarget | null = null;
  private readonly copy: FullScreenQuad;
  private readonly unproject = new Matrix4();
  private check = 0;

  constructor(private readonly physics: Physics) {
    const loader = new TextureLoader();
    const load = (url: string): Texture => {
      const t = loader.load(url);
      t.wrapS = t.wrapT = ClampToEdgeWrapping;
      return t;
    };
    const map = load(marksUrl);
    map.colorSpace = SRGBColorSpace;
    const g = this.geometry = new InstancedBufferGeometry();
    const box = new BoxGeometry(1, 1, 1);
    g.index = box.index;
    g.setAttribute('position', box.getAttribute('position'));
    const attr = (name: string, data: Float32Array, n: number): InstancedBufferAttribute => {
      const a = new InstancedBufferAttribute(data, n);
      a.setUsage(DynamicDrawUsage);
      g.setAttribute(name, a);
      return a;
    };
    this.attrs = [attr('iAt', this.at, 4), attr('iTurn', this.turn, 4), attr('iLook', this.look, 3)];
    g.instanceCount = 0;
    this.material = new ShaderMaterial({
      // The far side of the box is drawn, so a mark stays when the eye is inside it.
      side: BackSide, depthTest: false, depthWrite: false, transparent: true, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor,
      uniforms: {
        tDepth: { value: null }, tColor: { value: null }, tMarks: { value: map }, tRelief: { value: load(reliefUrl) }, unproject: { value: this.unproject }, eye: { value: new Vector3() },
        screen: { value: new Vector2() }, pixel: { value: 0 }, uSunWay: SMOKE_AIR.uSunWay, uSunlit: SMOKE_AIR.uSunlit, uDay: SMOKE_AIR.uDay,
      },
      vertexShader: /* glsl */ `
        attribute vec4 iAt, iTurn; attribute vec3 iLook;
        varying vec4 vAt, vTurn; varying vec3 vLook;
        vec3 spin(vec4 q, vec3 v) { return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
        void main() {
          vAt = iAt; vTurn = iTurn; vLook = iLook;
          gl_Position = projectionMatrix * viewMatrix * vec4(iAt.xyz + spin(iTurn, position * vec3(iLook.xx, iAt.w)), 1.0);
        }`,
      fragmentShader: /* glsl */ `
        varying vec4 vAt, vTurn; varying vec3 vLook;
        uniform sampler2D tDepth, tColor, tMarks, tRelief;
        uniform mat4 unproject; uniform vec3 eye, uSunWay, uSunlit, uDay; uniform vec2 screen; uniform float pixel;
        vec3 spin(vec4 q, vec3 v) { return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
        vec3 world(vec2 uv) { vec4 p = unproject * vec4(vec3(uv, texture2D(tDepth, uv).x) * 2.0 - 1.0, 1.0); return p.xyz / p.w; }
        void main() {
          vec2 uv = gl_FragCoord.xy / screen;
          vec3 wp = world(uv);
          vec3 p = spin(vec4(-vTurn.xyz, vTurn.w), wp - vAt.xyz);
          vec2 q = p.xy / vLook.x + 0.5;
          if (abs(p.z) > vAt.w * 0.5 || q.x < 0.0 || q.y < 0.0 || q.x > 1.0 || q.y > 1.0) discard;
          // The nearer neighbour on each side gives the true slope even at an edge.
          vec2 e = 3.0 / screen;
          vec3 r = world(uv + vec2(e.x, 0.0)) - wp, l = wp - world(uv - vec2(e.x, 0.0)), u = world(uv + vec2(0.0, e.y)) - wp, d = wp - world(uv - vec2(0.0, e.y));
          vec3 n = normalize(cross(dot(r, r) < dot(l, l) ? r : l, dot(u, u) < dot(d, d) ? u : d));
          vec3 face = spin(vTurn, vec3(0.0, 0.0, 1.0));
          float on = smoothstep(0.12, 0.4, dot(n, face));
          vec3 v = eye - wp;
          float far = length(v);
          v /= far;
          float lod = clamp(log2(${CELL}.0 / vLook.x * far * pixel / max(0.35, dot(v, face))), 0.0, 4.5);
          float id = floor(vLook.y + 0.5);
          vec2 cell = vec2(mod(id, 4.0), 3.0 - floor(id / 4.0));
          vec2 s = (cell + q) / 4.0;
          vec4 m = textureLod(tMarks, s, lod);
          vec3 rel = textureLod(tRelief, s, lod).rgb;
          vec4 base = texture2D(tColor, uv);
          float lum = dot(base.rgb, vec3(0.2126, 0.7152, 0.0722));
          vec3 col;
          if (vLook.y > 11.5) {
            // Blood has its own colour: how much light falls here is read off the wall, evened out between dark and pale ones.
            float light = 1.05 * pow(max(lum, 0.0), 0.62) + 0.03;
            col = m.rgb * light;
            vec3 b = normalize(spin(vTurn, vec3((rel.xy - 0.5) * 2.0, 1.0)));
            vec3 h = normalize(v + uSunWay);
            float wet = rel.b * vLook.z;
            col += uSunlit * uDay * pow(max(dot(b, h), 0.0), 90.0) * wet * lum * 2.2;
            col += vec3(0.75, 0.8, 0.9) * lum * wet * (0.06 + 0.9 * pow(1.0 - max(dot(b, v), 0.0), 4.0));
          } else col = base.rgb * m.rgb * 2.0;
          // Smoke in front of the wall is in front of the mark too.
          float a = m.a * vLook.z * on * clamp(base.a, 0.0, 1.0);
          gl_FragColor = vec4(col * a, a);
        }`,
    });
    const mesh = new Mesh(g, this.material);
    mesh.frustumCulled = false;
    this.scene.add(this.grime.mesh, mesh);
    this.copy = new FullScreenQuad(new ShaderMaterial({
      uniforms: { t: { value: null } }, depthTest: false, depthWrite: false,
      vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 1.0, 1.0); }', fragmentShader: 'varying vec2 vUv; uniform sampler2D t; void main() { gl_FragColor = texture2D(t, vUv); }',
    }));
  }

  /** A hole. `handle` is the collider it is in: when that goes, so does the hole. */
  hole(at: Vector3, normal: Vector3, surface: SurfaceKind, power: number, handle = -1): void {
    if (surface === 'glass') return;
    const cells = HOLES[surface];
    const size = { concrete: 0.36, asphalt: 0.34, metal: 0.16, wood: 0.3 }[surface] * Math.sqrt(power) * rand(0.8, 1.25);
    // Light and wood grain keep their direction; only a small tilt tells one from the next.
    this.put(at, normal, cells[Math.floor(Math.random() * cells.length)]!, size, 0.4, surface === 'wood' ? rand(-0.05, 0.05) : rand(-0.45, 0.45), 1, handle, 0);
  }

  blood(at: Vector3, normal: Vector3, kind: BloodKind, size: number, spread = 0, handle = -1): void {
    // Runs go down the wall; everything on the ground may lie any way round.
    const roll = kind === 'spatter' && Math.abs(normal.y) < 0.7 ? rand(-0.12, 0.12) : rand(0, 6.283);
    this.put(at, normal, BLOOD[kind], size, kind === 'pool' ? 0.2 : 0.4, roll, 1, handle, spread);
  }

  private put(at: Vector3, normal: Vector3, cell: number, size: number, depth: number, roll: number, strength: number, handle: number, spread: number): void {
    const i = this.next;
    this.next = (this.next + 1) % MAX;
    this.count = Math.min(MAX, this.count + 1);
    const q = new Quaternion();
    if (Math.abs(normal.y) > 0.98) q.setFromUnitVectors(OUT, normal);
    else {
      const x = new Vector3().crossVectors(UP, normal).normalize();
      q.setFromRotationMatrix(new Matrix4().makeBasis(x, new Vector3().crossVectors(normal, x), normal));
    }
    q.multiply(new Quaternion().setFromAxisAngle(OUT, roll));
    this.at.set([at.x, at.y, at.z, depth], i * 4);
    this.turn.set([q.x, q.y, q.z, q.w], i * 4);
    this.look.set([spread > 0 ? size * 0.12 : size, cell, strength], i * 3);
    this.marks[i] = { handle, size, spread, age: 0 };
    this.dirty = true;
  }

  update(dt: number): void {
    // A look at the older holes now and then is enough: what they were in may have broken.
    for (let k = 0; k < 24 && this.count; k++) {
      this.check = (this.check + 1) % this.count;
      const m = this.marks[this.check];
      if (m && m.handle >= 0 && !this.physics.tags.has(m.handle)) this.hide(this.check);
    }
    for (let i = 0; i < this.count; i++) {
      const m = this.marks[i];
      if (!m || m.age >= m.spread) continue;
      m.age += dt;
      const t = Math.min(1, m.age / m.spread);
      this.look[i * 3] = m.size * (0.12 + 0.88 * (1 - (1 - t) ** 2.2));
      this.dirty = true;
    }
  }

  private hide(i: number): void {
    this.look[i * 3 + 2] = 0;
    this.look[i * 3] = 0;
    this.marks[i] = null;
    this.dirty = true;
  }

  /** The wall they were on has been blown away. */
  clearAround(at: Vector3, radius: number): void {
    for (let i = 0; i < this.count; i++) {
      if (this.marks[i] && Math.hypot((this.at[i * 4] as number) - at.x, (this.at[i * 4 + 1] as number) - at.y, (this.at[i * 4 + 2] as number) - at.z) < radius) this.hide(i);
    }
  }

  clear(): void {
    this.count = this.next = 0;
    this.marks.fill(null);
    this.dirty = true;
  }

  get any(): boolean {
    return this.count > 0 || this.grime.count > 0;
  }

  private draw(renderer: WebGLRenderer, camera: PerspectiveCamera, from: WebGLRenderTarget, to: WebGLRenderTarget): void {
    if (this.dirty) {
      this.geometry.instanceCount = this.count;
      for (const a of this.attrs) a.needsUpdate = true;
      this.dirty = false;
    }
    this.unproject.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).invert();
    for (const m of [this.material, this.grime.mesh.material]) {
      const u = m.uniforms as Record<string, { value: unknown }>;
      u.tDepth!.value = from.depthTexture;
      u.tColor!.value = from.texture;
      (u.unproject!.value as Matrix4).copy(this.unproject);
      (u.eye!.value as Vector3).setFromMatrixPosition(camera.matrixWorld);
      (u.screen!.value as Vector2).set(to.width, to.height);
      u.pixel!.value = (2 * Math.tan((camera.fov * Math.PI) / 360)) / to.height / camera.zoom;
    }
    renderer.setRenderTarget(to);
    renderer.render(this.scene, camera);
  }

  /** Marks over an empty picture the size of `from`, to be laid over it. Null when there are none. */
  layer(renderer: WebGLRenderer, camera: PerspectiveCamera, from: WebGLRenderTarget): Texture | null {
    if (!this.any) return null;
    this.target ??= new WebGLRenderTarget(4, 4, { type: HalfFloatType, depthBuffer: false });
    if (this.target.width !== from.width || this.target.height !== from.height) this.target.setSize(from.width, from.height);
    renderer.setRenderTarget(this.target);
    renderer.setClearColor(0x000000, 0);
    renderer.clear();
    this.draw(renderer, camera, from, this.target);
    return this.target.texture;
  }

  /** The picture in `from`, with its marks, into `to`. */
  over(renderer: WebGLRenderer, camera: PerspectiveCamera, from: WebGLRenderTarget, to: WebGLRenderTarget): void {
    ((this.copy.material as ShaderMaterial).uniforms.t as { value: unknown }).value = from.texture;
    renderer.setRenderTarget(to);
    this.copy.render(renderer);
    this.draw(renderer, camera, from, to);
  }
}
