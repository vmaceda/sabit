import { AddEquation, BufferAttribute, BufferGeometry, Color, CustomBlending, DoubleSide, DynamicDrawUsage, Mesh, OneFactor, OneMinusSrcAlphaFactor, ShaderMaterial, Vector3, ZeroFactor } from 'three';
import { SMOKE_AIR, SMOKE_HAZE } from '../fx/Blasts';

/** Points along one trail, and metres between them. */
const POINTS = 220;
const GAP = 0.9;
/** Seconds until the last of it is gone. */
const FADE = 5.5;

/** The smoke a rocket motor leaves: one ribbon that faces the eye, swells, drifts and thins out. */
export class RocketTrail {
  readonly mesh: Mesh<BufferGeometry, ShaderMaterial>;
  private readonly pos = new Float32Array(POINTS * 2 * 3);
  private readonly along = new Float32Array(POINTS * 2 * 3);
  /** side, birth, metres from the start */
  private readonly born = new Float32Array(POINTS * 2 * 3);
  private readonly last = new Vector3();
  private count = 0;
  private metres = 0;
  private time = 0;
  private open = false;

  constructor() {
    const g = new BufferGeometry();
    for (const [name, a] of [['position', this.pos], ['along', this.along], ['born', this.born]] as const) {
      const b = new BufferAttribute(a, 3);
      b.setUsage(DynamicDrawUsage);
      g.setAttribute(name, b);
    }
    const index: number[] = [];
    for (let i = 0; i < POINTS - 1; i++) index.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
    g.setIndex(index);
    g.setDrawRange(0, 0);
    this.mesh = new Mesh(g, new ShaderMaterial({
      transparent: true, depthWrite: false, side: DoubleSide, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor, blendSrcAlpha: ZeroFactor, blendDstAlpha: OneMinusSrcAlphaFactor,
      uniforms: { ...SMOKE_AIR, uTime: { value: 0 }, uSmoke: { value: new Color('#cfcac2') } },
      vertexShader: /* glsl */ `
        attribute vec3 along, born; uniform float uTime;
        varying vec3 vAt; varying float vAge, vFar;
        void main() {
          float age = max(0.0, uTime - born.y);
          float s = born.z;
          vec3 p = position;
          // The air carries it off, a little differently at every metre.
          float w = 1.0 - exp(-age * 0.55);
          p += vec3(sin(s * 0.31 + 1.3) + 0.5 * sin(s * 0.83), 0.55 + 0.5 * sin(s * 0.47), cos(s * 0.27) + 0.5 * sin(s * 0.71 + 2.0)) * w * 0.42;
          float wide = 0.07 + 0.62 * (1.0 - exp(-age * 2.6)) + age * 0.16;
          wide *= 0.85 + 0.25 * sin(s * 0.9);
          vec3 side = normalize(cross(along, p - cameraPosition));
          p += side * born.x * wide;
          vAt = vec3(born.x, s / 1.5, wide); vAge = age; vFar = distance(cameraPosition, p);
          gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        varying vec3 vAt; varying float vAge, vFar; uniform vec3 uDay, uSmoke;
        ${SMOKE_HAZE}
        float h(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5); }
        float n(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
        void main() {
          vec2 p = vec2(vAt.x * 1.3, vAt.y * 1.9);
          float curl = n(p * vec2(1.0, 0.7) + vAge * 0.15) * 0.55 + n(p * 2.6 - vAge * 0.2) * 0.3 + n(p * 6.0) * 0.15;
          float edge = 1.0 - smoothstep(0.25, 1.0, abs(vAt.x) + (curl - 0.5) * 0.95);
          float thin = exp(-vAge * 0.75) * (1.0 - smoothstep(${(FADE * 0.6).toFixed(1)}, ${FADE.toFixed(1)}, vAge));
          float a = edge * mix(0.35, 1.0, curl) * thin * 0.95 * smoothstep(0.5, 2.5, vFar);
          if (a < 0.004) discard;
          vec3 c = uSmoke * (0.62 + 0.55 * curl) * uDay;
          gl_FragColor = vec4(smokeHaze(c, vFar) * a, a);
        }`,
    }));
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 19;
    this.mesh.visible = false;
  }

  get free(): boolean { return !this.mesh.visible; }

  start(at: Vector3): void {
    this.count = 0;
    this.metres = Math.random() * 40;
    this.time = 0;
    this.open = true;
    this.last.copy(at);
    this.mesh.visible = true;
    this.mesh.geometry.setDrawRange(0, 0);
  }

  /** Lays it on to where the rocket is now. */
  to(at: Vector3): void {
    const d = at.clone().sub(this.last);
    const len = d.length();
    if (len < 1e-3 || !this.open) return;
    d.divideScalar(len);
    let from = 0;
    while (len - from >= GAP && this.count < POINTS - 1) {
      from += GAP;
      this.point(this.last.clone().addScaledVector(d, from), d);
    }
    this.last.addScaledVector(d, from);
  }

  private point(at: Vector3, d: Vector3): void {
    const i = this.count++;
    this.metres += GAP;
    for (const k of [0, 1]) {
      at.toArray(this.pos, (i * 2 + k) * 3);
      d.toArray(this.along, (i * 2 + k) * 3);
      this.born.set([k ? 1 : -1, this.time, this.metres], (i * 2 + k) * 3);
    }
    for (const a of Object.values(this.mesh.geometry.attributes)) a.needsUpdate = true;
    this.mesh.geometry.setDrawRange(0, Math.max(0, this.count - 1) * 6);
  }

  end(at: Vector3): void {
    this.to(at);
    this.open = false;
  }

  update(dt: number): void {
    if (this.free) return;
    this.time += dt;
    (this.mesh.material.uniforms.uTime as { value: number }).value = this.time;
    if (!this.open && this.count && this.time - (this.born[(this.count - 1) * 6 + 1] as number) > FADE) this.stop();
  }

  stop(): void {
    this.open = false;
    this.count = 0;
    this.mesh.visible = false;
  }
}
