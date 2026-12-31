import {
  Color, HalfFloatType, LinearFilter, Matrix4, type PerspectiveCamera, ShaderMaterial, type Texture, Vector2, Vector3, Vector4,
  type WebGLRenderTarget, WebGLRenderTarget as Target, type WebGLRenderer,
} from 'three';
import type { CSM } from 'three/addons/csm/CSM.js';
import { FullScreenQuad, Pass } from 'three/addons/postprocessing/Pass.js';
import type { Marks } from '../fx/Marks';
import { type Look, MANILA_LOOK } from './Look';
import { PUDDLE_TILE } from './Textures';

export const MAX_FOG_LIGHTS = 4;

const VERT = /* glsl */ `
varying vec2 vUv;
void main() { vUv = uv; gl_Position = vec4(position.xy, 1.0, 1.0); }`;

const COMMON = /* glsl */ `
#include <packing>
varying vec2 vUv;
uniform sampler2D tDepth;
uniform mat4 invViewProj;
uniform vec3 camPos;
vec3 worldAt(vec2 uv, float depth) {
  vec4 p = invViewProj * vec4(vec3(uv, depth) * 2.0 - 1.0, 1.0);
  return p.xyz / p.w;
}
float ign(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
`;

/** Half-resolution raymarch: sun shafts through the shadow cascades, street mist and flash-lit haze. */
const fogFragment = (cascades: number): string => /* glsl */ `
${COMMON}
#define CASCADES ${cascades}
uniform sampler2D shadow0;
uniform sampler2D shadow1;
uniform sampler2D shadow2;
uniform mat4 shadowMat[3];
uniform float shadowReady;
uniform vec3 sunDir;
uniform vec3 sunColor;
uniform vec3 ambientColor;
uniform float density;
uniform float time;
uniform float frame;
uniform int steps;
uniform vec4 lightPos[${MAX_FOG_LIGHTS}];
uniform vec3 lightColor[${MAX_FOG_LIGHTS}];

float hash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float noise(vec3 x) {
  vec3 i = floor(x); vec3 f = fract(x); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(hash(i), hash(i + vec3(1,0,0)), f.x), mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x), mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y), f.z);
}
bool inside(vec3 c) { return all(greaterThan(c, vec3(0.002))) && all(lessThan(c, vec3(0.998))); }
float sunVisibility(vec3 p) {
  if (shadowReady < 0.5) return 1.0;
  vec3 c = (shadowMat[0] * vec4(p, 1.0)).xyz;
  if (inside(c)) return step(c.z - 0.001, unpackRGBAToDepth(texture2D(shadow0, c.xy)));
  c = (shadowMat[1] * vec4(p, 1.0)).xyz;
  if (inside(c)) return step(c.z - 0.0015, unpackRGBAToDepth(texture2D(shadow1, c.xy)));
  #if CASCADES > 2
  c = (shadowMat[2] * vec4(p, 1.0)).xyz;
  if (inside(c)) return step(c.z - 0.002, unpackRGBAToDepth(texture2D(shadow2, c.xy)));
  #endif
  return 1.0;
}
float phase(float mu, float g) { float g2 = g * g; return (1.0 - g2) / (12.566 * pow(1.0 + g2 - 2.0 * g * mu, 1.5)); }

void main() {
  float depth = texture2D(tDepth, vUv).x;
  vec3 end = worldAt(vUv, depth);
  vec3 ray = end - camPos;
  float dist = min(length(ray), 170.0);
  vec3 dir = normalize(ray);
  float mu = dot(dir, sunDir);
  float sunPhase = phase(mu, 0.66) + phase(mu, 0.1) * 0.95;
  float jitter = fract(ign(gl_FragCoord.xy) + frame * 0.61803);
  vec3 scatter = vec3(0.0);
  float trans = 1.0;
  float prev = 0.0;
  float n = float(steps);
  for (int i = 0; i < steps; i++) {
    // Denser samples near the eye, where shafts cross the view fastest.
    float f1 = (float(i) + 1.0) / n;
    float t1 = dist * f1 * sqrt(f1);
    float ds = t1 - prev;
    vec3 p = camPos + dir * (prev + ds * jitter);
    prev = t1;
    float street = exp(-max(p.y, 0.0) / 5.5);
    float haze = 0.42 + 0.35 * exp(-max(p.y, 0.0) / 32.0);
    float d = density * (haze + street * 1.5 * (0.35 + 1.1 * noise(p * vec3(0.09, 0.2, 0.09) + vec3(time * 0.12, -time * 0.03, time * 0.07))));
    vec3 light = ambientColor * (0.75 + street * 0.35) + sunColor * sunPhase * sunVisibility(p);
    for (int k = 0; k < ${MAX_FOG_LIGHTS}; k++) {
      if (lightPos[k].w <= 0.0) continue;
      vec3 l = lightPos[k].xyz - p;
      light += lightColor[k] * lightPos[k].w / (1.5 + dot(l, l));
    }
    float a = exp(-d * ds);
    scatter += trans * (1.0 - a) * light;
    trans *= a;
  }
  gl_FragColor = vec4(scatter, trans);
}`;

const compositeFragment = (reflections: boolean): string => /* glsl */ `
${COMMON}
#define REFLECT ${reflections ? 1 : 0}
uniform sampler2D tColor;
uniform sampler2D tFog;
uniform sampler2D tView;
uniform sampler2D tMarks;
uniform float marked;
uniform sampler2D tPuddles;
uniform vec2 fogTexel;
uniform mat4 viewProj;
uniform float time, wetness, flood;
uniform int reflectSteps;

vec4 fogSample(float depth) {
  // Depth-aware upsample, so fog does not bleed around silhouettes.
  vec4 sum = vec4(0.0); float w = 0.0;
  float ref = 1.0 / max(1e-6, 1.0 - depth);
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec2 o = vec2(float(x), float(y)) * fogTexel;
    float d = 1.0 / max(1e-6, 1.0 - texture2D(tDepth, vUv + o).x);
    float k = 1.0 / (0.02 + abs(d - ref) / ref) * (x == 0 && y == 0 ? 1.6 : 1.0);
    sum += texture2D(tFog, vUv + o) * k; w += k;
  }
  return sum / w;
}

void main() {
  vec4 base = texture2D(tColor, vUv);
  vec3 col = base.rgb;
  if (marked > 0.5) { vec4 m = texture2D(tMarks, vUv); col = col * (1.0 - m.a) + m.rgb; }
  // Smoke writes no depth, so it stores how much it hides in alpha. Fog and reflections belong to what is behind it.
  float open = clamp(base.a, 0.0, 1.0);
  float depth = texture2D(tDepth, vUv).x;
  #if REFLECT
  if (depth < 1.0) {
    vec3 wp = worldAt(vUv, depth);
    vec3 v = wp - camPos;
    float dist = length(v);
    bool deep = flood > 0.0 && abs(wp.y - flood) < 0.03 + dist * 0.001;
    if ((abs(wp.y) < 0.05 || deep) && dist < 90.0) {
      float wet = deep ? 0.8 : texture2D(tPuddles, wp.xz / ${PUDDLE_TILE.toFixed(1)}).r * max(wetness, 0.0);
      // Below zero: no puddles, a polished floor instead.
      float polish = deep ? 0.0 : max(-wetness, 0.0);
      v /= dist;
      vec3 nrm = polish > 0.0 ? vec3(0.0, 1.0, 0.0) : normalize(vec3(sin(wp.x * 5.1 + time * 1.7) * 0.012, 1.0, cos(wp.z * 4.7 - time * 1.4) * 0.012));
      if (deep) nrm = normalize(vec3(sin(wp.x * 2.3 + wp.z * 1.1 + time * 1.3) * 0.022 + sin(wp.z * 3.7 - time) * 0.012, 1.0, cos(wp.z * 2.9 - time * 1.4) * 0.022));
      vec3 r = reflect(v, nrm);
      float fres = 0.04 + 0.96 * pow(1.0 - max(0.0, -dot(v, nrm)), 4.0);
      // Damp asphalt keeps a faint, broken reflection outside the puddles.
      float strength = mix(max(0.18 * wetness, polish), 1.0, wet) * clamp(fres * 1.35 + 0.1, 0.0, 1.0) * smoothstep(90.0, 60.0, dist);
      if (strength > 0.02) {
        float t = 0.25; float stepLen = 0.35;
        vec3 hit = vec3(0.0); float found = 0.0;
        for (int i = 0; i < reflectSteps; i++) {
          vec3 p = wp + r * t;
          vec4 c = viewProj * vec4(p, 1.0);
          if (c.w <= 0.0) break;
          vec3 s = c.xyz / c.w * 0.5 + 0.5;
          if (s.x < 0.0 || s.x > 1.0 || s.y < 0.0 || s.y > 1.0) break;
          float sd = texture2D(tDepth, s.xy).x;
          if (sd < s.z) {
            vec3 q = worldAt(s.xy, sd);
            float gap = distance(q, camPos) - distance(p, camPos);
            if (gap > -max(1.6, stepLen * 2.2)) {
              // Bisect back to the surface, which removes the stair-stepping a coarse march leaves behind.
              float lo = t - stepLen / 1.24; float hi = t;
              for (int k = 0; k < 6; k++) {
                float m = (lo + hi) * 0.5;
                vec4 mc = viewProj * vec4(wp + r * m, 1.0);
                vec3 ms = mc.xyz / mc.w * 0.5 + 0.5;
                if (texture2D(tDepth, ms.xy).x < ms.z) { hi = m; s = ms; } else lo = m;
              }
              // Converging on a silhouette rather than a surface means the ray passed behind it: fade that out.
              vec3 ph = wp + r * hi;
              float miss = distance(worldAt(s.xy, texture2D(tDepth, s.xy).x), ph);
              float solid = 1.0 - smoothstep(0.25 + hi * 0.012, 0.7 + hi * 0.04, miss);
              if (solid > 0.0) {
                vec2 edge = smoothstep(vec2(0.0), vec2(0.12), s.xy) * smoothstep(vec2(0.0), vec2(0.12), 1.0 - s.xy);
                hit = min(texture2D(tColor, s.xy).rgb, vec3(6.0));
                found = edge.x * edge.y * solid;
                break;
              }
            }
          }
          t += stepLen; stepLen *= 1.24;
        }
        col = mix(col, hit, strength * found * open);
      }
    }
  }
  #endif
  vec4 fog = fogSample(depth);
  col = col * mix(1.0, fog.a, open) + fog.rgb * open;
  vec4 view = texture2D(tView, vUv);
  col = col * (1.0 - clamp(view.a, 0.0, 1.0)) + view.rgb;
  gl_FragColor = vec4(col, 1.0);
}`;

export interface FogLight {
  position: Vector3;
  color: Color;
  /** Zero disables the slot. */
  intensity: number;
}

/**
 * Combines the scene and first-person buffers with volumetric fog and wet-street reflections.
 * It samples the live CSM shadow maps, so every beam in the haze matches the shadow on the ground.
 */
export class AtmospherePass extends Pass {
  readonly lights: FogLight[] = Array.from({ length: MAX_FOG_LIGHTS }, () => ({ position: new Vector3(), color: new Color(), intensity: 0 }));
  time = 0;
  /** Height of the water in the streets, 0 when there is none. */
  readonly flood = { value: 0 };
  /** Bullet holes and blood. */
  marks: Marks | null = null;
  private readonly fogTarget: Target;
  private fogMat: ShaderMaterial;
  private compMat: ShaderMaterial;
  private readonly quad: FullScreenQuad;
  private csm: CSM | null = null;
  private frame = 0;
  private look: Look = MANILA_LOOK;
  private readonly viewProj = new Matrix4();
  private readonly invViewProj = new Matrix4();

  constructor(
    private readonly camera: PerspectiveCamera,
    private readonly sceneTarget: WebGLRenderTarget,
    private readonly viewTarget: WebGLRenderTarget,
    private readonly puddles: Texture,
    private readonly wetness: { value: number },
    private readonly sun: { direction: Vector3; color: Color },
  ) {
    super();
    this.fogTarget = new Target(4, 4, { type: HalfFloatType, minFilter: LinearFilter, magFilter: LinearFilter, depthBuffer: false });
    this.fogMat = this.makeFog(3);
    this.compMat = this.makeComposite(true);
    this.quad = new FullScreenQuad(this.fogMat);
  }

  configure(csm: CSM, fogSteps: number, reflectSteps: number): void {
    this.csm = csm;
    this.fogMat.dispose();
    this.compMat.dispose();
    this.fogMat = this.makeFog(csm.cascades);
    this.compMat = this.makeComposite(reflectSteps > 0);
    (this.fogMat.uniforms.steps as { value: number }).value = fogSteps;
    (this.compMat.uniforms.reflectSteps as { value: number }).value = reflectSteps;
    const { width, height } = this.fogTarget;
    (this.compMat.uniforms.fogTexel as { value: Vector2 }).value.set(1 / width, 1 / height);
  }

  /** Air of a stage. The sun is shared with the engine and already up to date. */
  setLook(look: Look): void {
    this.look = look;
    this.air(this.fogMat);
  }

  private air(m: ShaderMaterial): void {
    const u = m.uniforms as Record<string, { value: unknown }>;
    const { air } = this.look;
    (u.sunColor?.value as Vector3).set(this.sun.color.r, this.sun.color.g, this.sun.color.b).multiplyScalar(air.sun);
    (u.ambientColor?.value as Vector3).set(...air.ambient);
    (u.density as { value: number }).value = air.density;
  }

  override setSize(width: number, height: number): void {
    const w = Math.max(1, Math.round(width / 2));
    const h = Math.max(1, Math.round(height / 2));
    this.fogTarget.setSize(w, h);
    (this.compMat.uniforms.fogTexel as { value: Vector2 }).value.set(1 / w, 1 / h);
  }

  override render(renderer: WebGLRenderer, writeBuffer: WebGLRenderTarget): void {
    this.frame = (this.frame + 1) % 64;
    this.viewProj.multiplyMatrices(this.camera.projectionMatrix, this.camera.matrixWorldInverse);
    this.invViewProj.copy(this.viewProj).invert();
    const depth = this.sceneTarget.depthTexture;
    const f = this.fogMat.uniforms as Record<string, { value: unknown }>;
    const c = this.compMat.uniforms as Record<string, { value: unknown }>;
    f.tDepth!.value = c.tDepth!.value = depth;
    f.time!.value = c.time!.value = this.time;
    f.frame!.value = this.frame;
    (f.camPos!.value as Vector3).setFromMatrixPosition(this.camera.matrixWorld);
    (c.camPos!.value as Vector3).copy(f.camPos!.value as Vector3);
    let ready = 1;
    this.csm?.lights.forEach((l, i) => {
      const map = l.shadow.map;
      if (!map) ready = 0;
      f[`shadow${i}`]!.value = map ? map.texture : null;
      (f.shadowMat!.value as Matrix4[])[i]!.copy(l.shadow.matrix);
    });
    f.shadowReady!.value = ready;
    this.lights.forEach((l, i) => {
      (f.lightPos!.value as Vector4[])[i]!.set(l.position.x, l.position.y, l.position.z, l.intensity);
      (f.lightColor!.value as Vector3[])[i]!.set(l.color.r, l.color.g, l.color.b);
    });

    this.quad.material = this.fogMat;
    renderer.setRenderTarget(this.fogTarget);
    this.quad.render(renderer);

    c.tMarks!.value = this.marks?.layer(renderer, this.camera, this.sceneTarget) ?? null;
    c.marked!.value = c.tMarks!.value ? 1 : 0;
    c.tFog!.value = this.fogTarget.texture;
    c.tColor!.value = this.sceneTarget.texture;
    c.tView!.value = this.viewTarget.texture;
    this.quad.material = this.compMat;
    renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer);
    this.quad.render(renderer);
  }

  private makeFog(cascades: number): ShaderMaterial {
    const m = new ShaderMaterial({
      vertexShader: VERT,
      fragmentShader: fogFragment(cascades),
      depthTest: false,
      depthWrite: false,
      uniforms: {
        tDepth: { value: null }, invViewProj: { value: this.invViewProj }, camPos: { value: new Vector3() },
        shadow0: { value: null }, shadow1: { value: null }, shadow2: { value: null },
        shadowMat: { value: [new Matrix4(), new Matrix4(), new Matrix4()] }, shadowReady: { value: 0 },
        sunDir: { value: this.sun.direction }, sunColor: { value: new Vector3() },
        ambientColor: { value: new Vector3() }, density: { value: 0 }, time: { value: 0 }, frame: { value: 0 }, steps: { value: 20 },
        lightPos: { value: Array.from({ length: MAX_FOG_LIGHTS }, () => new Vector4()) },
        lightColor: { value: Array.from({ length: MAX_FOG_LIGHTS }, () => new Vector3()) },
      },
    });
    this.air(m);
    return m;
  }

  private makeComposite(reflections: boolean): ShaderMaterial {
    return new ShaderMaterial({
      vertexShader: VERT,
      fragmentShader: compositeFragment(reflections),
      depthTest: false,
      depthWrite: false,
      uniforms: {
        tDepth: { value: null }, invViewProj: { value: this.invViewProj }, camPos: { value: new Vector3() }, viewProj: { value: this.viewProj },
        tColor: { value: null }, tFog: { value: null }, tView: { value: null }, tMarks: { value: null }, marked: { value: 0 }, tPuddles: { value: this.puddles },
        fogTexel: { value: new Vector2() }, time: { value: 0 }, wetness: this.wetness, flood: this.flood, reflectSteps: { value: 18 },
      },
    });
  }
}
