import { AddEquation, CustomBlending, DynamicDrawUsage, InstancedBufferAttribute, InstancedBufferGeometry, Mesh, OneFactor, OneMinusSrcAlphaFactor, PlaneGeometry, ShaderMaterial, type Vector3 } from 'three';

/** Tongues of fire, three to a fire. */
const MAX = 60;

/** Flames that stand on burning things: upright sheets turned to the viewer, each with its own rising, tearing tongues. One draw call. */
export class Flames {
  readonly mesh: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  private readonly at = new InstancedBufferAttribute(new Float32Array(MAX * 3), 3);
  /** width, height, heat, seed */
  private readonly look = new InstancedBufferAttribute(new Float32Array(MAX * 4), 4);
  private readonly time = { value: 0 };
  private n = 0;

  constructor() {
    const g = new InstancedBufferGeometry();
    const q = new PlaneGeometry(1, 1).translate(0, 0.5, 0);
    g.index = q.index;
    g.setAttribute('position', q.getAttribute('position'));
    g.setAttribute('uv', q.getAttribute('uv'));
    for (const a of [this.at, this.look]) a.setUsage(DynamicDrawUsage);
    g.setAttribute('iAt', this.at);
    g.setAttribute('iLook', this.look);
    g.instanceCount = 0;
    this.mesh = new Mesh(g, new ShaderMaterial({
      transparent: true, depthWrite: false, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor, uniforms: { time: this.time },
      vertexShader: /* glsl */ `
        attribute vec3 iAt; attribute vec4 iLook;
        varying vec2 vUv; varying vec3 vLook;
        void main() {
          vUv = uv; vLook = vec3(iLook.zw, iLook.y / iLook.x);
          vec3 to = cameraPosition - iAt;
          vec3 side = normalize(vec3(to.z, 0.0, -to.x) + vec3(1e-4, 0.0, 0.0));
          // Seen from above it leans back, so it never turns into a line.
          vec3 up = normalize(mix(vec3(0.0, 1.0, 0.0), cross(normalize(to), side), 0.35 * smoothstep(0.3, 0.9, normalize(to).y)));
          vec3 p = iAt + side * position.x * iLook.x + up * (position.y * iLook.y - 0.12);
          // A little nearer, or the wall it burns on would cut it in half.
          p += normalize(to) * 0.18;
          gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        varying vec2 vUv; varying vec3 vLook; uniform float time;
        float h(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5); }
        float n(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
        float fbm(vec2 p) { return n(p) * 0.55 + n(p * 2.1 + 7.0) * 0.3 + n(p * 4.3 + 3.0) * 0.15; }
        void main() {
          float seed = vLook.y * 31.0;
          float t = time * (1.0 + fract(seed) * 0.3) + seed;
          vec2 p = vec2((vUv.x - 0.5) * 2.0, vUv.y);
          // The air pulls it about, more and more towards the top.
          p.x += (fbm(vec2(p.y * 1.6 - t * 1.3, seed)) - 0.5) * 1.1 * p.y;
          float tear = fbm(vec2(p.x * 1.9 + seed, p.y * vLook.z * 1.25 - t * 2.4));
          float fine = fbm(vec2(p.x * 4.6 - seed, p.y * vLook.z * 2.8 - t * 3.9));
          float body = 1.0 - smoothstep(0.0, 0.78 * (1.0 - p.y * 0.55), abs(p.x));
          float d = body * (1.15 - p.y) + (tear - 0.5) * 1.15 + (fine - 0.5) * 0.45 - 0.28 - p.y * 0.18 - (1.0 - vLook.x) * 0.4;
          d *= smoothstep(1.0, 0.8, vUv.y) * smoothstep(1.0, 0.75, abs(vUv.x - 0.5) * 2.0);
          float a = smoothstep(0.02, 0.2, d) * smoothstep(0.0, 0.1, vUv.y - 0.3 * (vUv.x - 0.5) * (vUv.x - 0.5) * 4.0 * (0.6 + tear));
          if (a < 0.004) discard;
          float hot = clamp(d * 1.75 - p.y * 0.25, 0.0, 1.0);
          vec3 c = mix(vec3(1.05, 0.13, 0.012), vec3(3.1, 0.82, 0.09), smoothstep(0.0, 0.42, hot));
          c = mix(c, vec3(5.2, 2.7, 0.75), smoothstep(0.42, 0.95, hot));
          gl_FragColor = vec4(c * a, a * 0.55);
        }`,
    }));
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 19;
  }

  /** Called once for every fire, every frame, between `begin` and `end`. */
  begin(dt: number): void { this.time.value = (this.time.value + dt) % 600; this.n = 0; }

  put(at: Vector3, normal: Vector3, size: number, heat: number, seed: number): void {
    const wall = 1 - Math.abs(normal.y);
    for (let k = 0; k < 3 && this.n < MAX; k++, this.n++) {
      const a = seed * 40 + k * 2.4;
      const out = k ? size * 0.55 : 0;
      // Round about on the ground, side by side on a wall.
      this.at.setXYZ(this.n, at.x + (Math.cos(a) * (1 - wall) - normal.z * wall * Math.cos(a)) * out, at.y + (k && wall ? Math.sin(a) * out * 0.7 : 0), at.z + (Math.sin(a) * (1 - wall) + normal.x * wall * Math.cos(a)) * out);
      const s = size * (k ? 0.72 : 1.05) * (0.45 + 0.55 * heat);
      this.look.setXYZW(this.n, s * 1.7, s * 2.9, heat, (seed * 7.3 + k * 0.37) % 1);
    }
  }

  end(): void {
    this.mesh.geometry.instanceCount = this.n;
    this.mesh.visible = this.n > 0;
    this.at.needsUpdate = this.look.needsUpdate = true;
  }
}
