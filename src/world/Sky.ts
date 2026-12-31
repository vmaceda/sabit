import {
  BackSide, DataTexture, LinearFilter, LinearMipmapLinearFilter, Mesh, RedFormat, RepeatWrapping, ShaderMaterial, SphereGeometry, UnsignedByteType, Vector3,
} from 'three';
import { clamp } from '../core/math';
import type { Look } from './Look';
import { TileNoise } from './Textures';

/** Small tiling density field: broad shapes in red. Shared by every sky. */
function cloudNoise(): DataTexture {
  const S = 256;
  const n = new TileNoise(311);
  const data = new Uint8Array(S * S);
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) data[y * S + x] = clamp(n.fbm(x / S, y / S, 6, 5) * 1.5 - 0.25, 0, 1) * 255;
  const t = new DataTexture(data, S, S, RedFormat, UnsignedByteType);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.magFilter = LinearFilter;
  t.minFilter = LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.needsUpdate = true;
  return t;
}

let noise: DataTexture | null = null;

/** Sky dome with sunlit cloud. Also baked into the environment map. */
export function createSky(sunDir: Vector3): Mesh<SphereGeometry, ShaderMaterial> {
  const v = (): { value: Vector3 } => ({ value: new Vector3() });
  const mat = new ShaderMaterial({
    side: BackSide,
    depthWrite: false,
    fog: false,
    uniforms: {
      sunDir: { value: sunDir }, time: { value: 0 }, disc: { value: 26 }, zenith: v(), mid: v(), low: v(), east: v(), glow: v(), cloudLit: v(), cloudDark: v(),
      cover: { value: 0.5 }, bolt: { value: 0 }, steps: { value: 0 }, tNoise: { value: (noise ??= cloudNoise()) },
    },
    vertexShader: /* glsl */ `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        gl_Position = p.xyww;
      }`,
    fragmentShader: /* glsl */ `
      varying vec3 vDir;
      uniform float disc;
      uniform vec3 sunDir, zenith, mid, low, east, glow, cloudLit, cloudDark;
      uniform float time, cover, bolt;
      uniform int steps;
      uniform sampler2D tNoise;
      float h(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float n(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
        return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
      float fbm(vec2 p) { float s = 0.0, a = 0.5; for (int i = 0; i < 5; i++) { s += n(p) * a; p = p * 2.03 + 17.0; a *= 0.5; } return s; }
      // "wide" is how far apart the samples are: detail finer than that would only turn into dots.
      // Cloud layer from 0.9 to 1.7 km. Height inside the layer picks how much of the noise survives, which rounds the tops and flattens the bases.
      float density(vec3 p, float wide) {
        float y = clamp((p.y - 0.9) / 0.8, 0.0, 1.0);
        vec2 drift = vec2(time * 0.0009, time * 0.0004);
        float big = textureLod(tNoise, p.xz * 0.11 + drift, max(0.0, log2(wide * 0.11 * 256.0))).r;
        float puff = textureLod(tNoise, p.xz * 0.37 + drift * 2.0 + y * 0.13, max(0.0, log2(wide * 0.37 * 256.0))).r;
        float edge = textureLod(tNoise, vec2(p.x + p.y * 0.7, p.z - p.y * 0.6) * 1.15 + drift * 3.0, max(0.0, log2(wide * 1.15 * 256.0))).r;
        float shape = big * 0.62 + puff * 0.38 - (1.0 - cover) * 0.92 + 0.06;
        float profile = smoothstep(0.0, 0.12, y) * (1.0 - smoothstep(0.35, 1.0, y));
        return clamp(shape * 2.4 * profile - (1.0 - profile) * 0.18 - edge * 0.26, 0.0, 1.0);
      }
      void main() {
        vec3 d = normalize(vDir);
        float y = max(d.y, 0.0);
        float mu = max(dot(d, sunDir), 0.0);
        float side = 0.5 + 0.5 * dot(normalize(d.xz + 1e-4), normalize(sunDir.xz));
        vec3 horizon = mix(east, low, side * side);
        vec3 col = mix(horizon, mid, smoothstep(0.0, 0.22, y));
        col = mix(col, zenith, smoothstep(0.12, 0.62, y));
        col += glow * (pow(mu, 12.0) * 0.55 + pow(mu, 90.0) * 1.2);
        col += vec3(1.0, 0.82, 0.55) * smoothstep(0.9992, 0.9997, mu) * disc;
        if (steps > 0 && d.y > 0.035) {
          float from = 0.9 / d.y;
          float ds = 0.8 / d.y / float(steps);
          float trans = 1.0;
          vec3 light = vec3(0.0);
          float wide = min(ds, 2.0) * 0.75;
          float t = from + ds * (0.3 + 0.4 * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))));
          float rim = pow(mu, 6.0);
          for (int i = 0; i < steps; i++) {
            vec3 p = d * t;
            float k = density(p, wide);
            if (k > 0.004) {
              float shade = density(p + sunDir * 0.16, wide) + density(p + sunDir * 0.4, wide) * 0.8;
              float beer = exp(-shade * 3.2);
              vec3 c = mix(cloudDark, cloudLit, beer * (0.72 + 0.28 * clamp((p.y - 0.9) / 0.8, 0.0, 1.0))) + cloudLit * rim * beer * 1.1;
              float a = 1.0 - exp(-k * min(ds, 0.9) * 13.0);
              light += trans * a * c;
              trans *= 1.0 - a;
              if (trans < 0.03) break;
            }
            t += ds;
          }
          float far = smoothstep(0.035, 0.16, d.y);
          col = mix(col, col * trans + light, far);
        } else if (d.y > 0.01) {
          vec2 uv = d.xz / (d.y + 0.12) * 1.15 + vec2(time * 0.004, 0.0);
          float c = fbm(uv);
          float thick = fbm(uv + normalize(sunDir.xz) * 0.16);
          float at = 0.42 + (0.5 - cover) * 0.4;
          float cloud = smoothstep(at, at + 0.3, c) * smoothstep(0.01, 0.14, d.y);
          vec3 lit = mix(cloudDark, cloudLit, clamp((c - thick) * 3.2 + 0.28 + mu * 0.45, 0.0, 1.0));
          col = mix(col, lit, cloud * 0.88);
        }
        if (d.y < 0.0) col = mix(horizon, vec3(0.12, 0.10, 0.11), smoothstep(0.0, -0.25, d.y));
        // Lightning lights the cloud from inside, brightest around one spot.
        if (bolt > 0.0) col += bolt * vec3(0.5, 0.58, 0.78) * (0.12 + 0.95 * fbm(d.xz / (abs(d.y) + 0.2) * 1.6 + 9.0) * smoothstep(-0.05, 0.15, d.y)) * (0.35 + 0.65 * smoothstep(-0.4, 0.9, dot(d.xz, vec2(sin(floor(time * 0.31) * 2.4), cos(floor(time * 0.31) * 2.4)))));
        gl_FragColor = vec4(col, 1.0);
      }`,
  });
  const sky = new Mesh(new SphereGeometry(500, 48, 24), mat);
  sky.frustumCulled = false;
  sky.renderOrder = 1000;
  return sky;
}

/** `steps` is how finely real cloud volume is marched; 0 paints the clouds instead. */
export function dressSky(sky: Mesh<SphereGeometry, ShaderMaterial>, look: Look, steps: number): void {
  const u = sky.material.uniforms as Record<string, { value: unknown }>;
  const s = look.sky;
  for (const [key, c] of [['zenith', s.zenith], ['mid', s.mid], ['low', s.low], ['east', s.far], ['glow', s.glow], ['cloudLit', s.cloudLit], ['cloudDark', s.cloudDark]] as const) {
    (u[key]?.value as Vector3).set(...c);
  }
  (u.disc as { value: number }).value = look.sun.hidden ? 0 : 26;
  (u.cover as { value: number }).value = s.cover;
  (u.steps as { value: number }).value = s.volume ? steps : 0;
}
