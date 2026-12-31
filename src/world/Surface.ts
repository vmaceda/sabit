import type { MeshStandardMaterial, Texture, WebGLProgramParametersWithUniforms } from 'three';
import { TileNoise, dataTexture } from './Textures';

/** How much a material shows of its age and of its grain, each 0..1 or a little more. */
export interface Wear {
  /** Fades and blotches over several metres, which also hide that the picture repeats. */
  fade?: number;
  /** Rain streaks on walls and the dirt that splashes up at their foot. */
  stain?: number;
  /** Fine relief and speckle within a few steps. */
  grain?: number;
  /** Darkening in the hollows, from the red channel of the roughness picture. */
  cavity?: number;
}

const KEY = 'WEATHERED';
const SIZE = 512;
let noise: Texture | null = null;

/** Red and green: slopes of a fine grain. Blue: soft clouds. Alpha: the grain itself. */
function noiseTexture(): Texture {
  const n = new TileNoise(1234);
  const px = SIZE * SIZE;
  const grain = new Float32Array(px);
  const data = new Uint8Array(px * 4);
  let [lo, hi] = [1, 0];
  const cloud = new Float32Array(px);
  for (let y = 0, i = 0; y < SIZE; y++) for (let x = 0; x < SIZE; x++, i++) {
    const [u, v] = [x / SIZE, y / SIZE];
    grain[i] = n.sample(u, v, 256) * 0.4 + n.sample(u, v, 128) * 0.35 + n.sample(u, v, 47) * 0.25;
    const c = cloud[i] = n.fbm(u, v, 5, 6);
    lo = Math.min(lo, c);
    hi = Math.max(hi, c);
  }
  const at = (x: number, y: number): number => grain[((y + SIZE) % SIZE) * SIZE + ((x + SIZE) % SIZE)] as number;
  for (let y = 0, i = 0; y < SIZE; y++) for (let x = 0; x < SIZE; x++, i++) {
    data[i * 4] = 127.5 + (at(x - 1, y) - at(x + 1, y)) * 220;
    data[i * 4 + 1] = 127.5 + (at(x, y - 1) - at(x, y + 1)) * 220;
    data[i * 4 + 2] = (((cloud[i] as number) - lo) / (hi - lo)) * 255;
    data[i * 4 + 3] = (grain[i] as number) * 255;
  }
  return dataTexture(data, SIZE, false, 1);
}

/** Marks a material as one that ages. The engine turns it on where the graphics quality allows. */
export function weather<M extends MeshStandardMaterial>(m: M, { fade = 1, stain = 1, grain = 1, cavity = 1 }: Wear = {}): M {
  m.userData.wear = [fade, stain, grain, m.roughnessMap ? cavity : 0].map((v) => v.toFixed(2));
  return m;
}

const FIBRE = 'FIBRE';
let threads: Texture | null = null;

/** Red and green: slopes of a plain weave with a doubled thread now and then. Blue: its height. Alpha: smudges and scuffs. */
function weaveTexture(): Texture {
  const size = 256;
  const count = 32;
  const n = new TileNoise(77);
  const high = new Float32Array(size * size);
  for (let y = 0, i = 0; y < size; y++) for (let x = 0; x < size; x++, i++) {
    const [u, v] = [(x / size) * count, (y / size) * count];
    const [cu, cv] = [Math.floor(u), Math.floor(v)];
    const round = (t: number): number => Math.sin(Math.PI * (t % 1));
    const over = (cu + cv) % 2 === 0;
    // The thread on top bulges over the one it crosses.
    const warp = round(u) * (over ? 0.65 + 0.35 * round(v) : 0.45);
    const weft = round(v) * (over ? 0.45 : 0.65 + 0.35 * round(u));
    const thick = cu % 8 === 0 || cv % 8 === 0 ? 0.22 : 0;
    high[i] = Math.max(warp, weft) + thick + (n.sample(x / size, y / size, 128) - 0.5) * 0.3 + (n.sample(cu / count, cv / count, 32) - 0.5) * 0.25;
  }
  const at = (x: number, y: number): number => high[((y + size) % size) * size + ((x + size) % size)] as number;
  const data = new Uint8Array(size * size * 4);
  for (let y = 0, i = 0; y < size; y++) for (let x = 0; x < size; x++, i++) {
    data[i * 4] = Math.min(255, Math.max(0, 127.5 + (at(x - 1, y) - at(x + 1, y)) * 130));
    data[i * 4 + 1] = Math.min(255, Math.max(0, 127.5 + (at(x, y - 1) - at(x, y + 1)) * 130));
    data[i * 4 + 2] = Math.min(255, (high[i] as number) * 200);
    data[i * 4 + 3] = Math.min(255, Math.max(0, (n.fbm(x / size, y / size, 4, 5) - 0.5) * 2.2 + 0.5) * 255);
  }
  return dataTexture(data, size, false, 4);
}

/**
 * Gives baked clothing the threads, scuffs and dust its picture is too coarse for.
 * `lie`: 'body' lays them over the shape itself, 'uv' follows the picture, `repeat` times over it. 'hard' has scuffs and dust, but no threads.
 */
export function clothe<M extends MeshStandardMaterial>(m: M, lie: 'body' | 'uv' | 'hard', repeat = 1): M {
  m.userData.fibre = lie === 'body' ? '0.0' : lie === 'hard' ? '(-1.0)' : repeat.toFixed(1);
  return m;
}

/** Adds the threads to a lit material that defines them. */
export function fibrePatch(shader: WebGLProgramParametersWithUniforms): void {
  shader.uniforms.tWeave = { value: (threads ??= weaveTexture()) };
  shader.vertexShader = shader.vertexShader
    .replace('void main() {', `#ifdef ${FIBRE}
      attribute float soil;
      varying vec4 vLaid; varying vec3 vLaidOn;
      #endif
      void main() {`)
    .replace('#include <begin_vertex>', `#include <begin_vertex>
      #ifdef ${FIBRE}
        vLaid = vec4(position, soil); vLaidOn = normal;
      #endif`);
  shader.fragmentShader = shader.fragmentShader
    .replace('void main() {', `#ifdef ${FIBRE}
      uniform sampler2D tWeave; uniform mat3 normalMatrix;
      varying vec4 vLaid; varying vec3 vLaidOn;
      #endif
      void main() {`)
    .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
      #ifdef ${FIBRE}
        vec3 facing = abs(vLaidOn);
        bool sideways = facing.x > facing.y && facing.x > facing.z;
        bool upwards = !sideways && facing.y > facing.z;
        vec2 laid = sideways ? vLaid.zy : upwards ? vLaid.xz : vLaid.xy;
        vec2 threadAt = laid * 21.0, scuffAt = laid * 1.9 + vLaid.z * 0.7;
        #ifdef USE_MAP
          if (${FIBRE} > 0.0) { threadAt = vMapUv * ${FIBRE}; scuffAt = vMapUv * 1.7; }
        #endif
        vec4 thread = texture2D(tWeave, threadAt);
        vec4 scuff = texture2D(tWeave, scuffAt);
        #ifdef USE_ROUGHNESSMAP
          float woven = smoothstep(0.5, 0.75, texelRoughness.g) * (1.0 - smoothstep(0.1, 0.4, texelRoughness.b));
        #else
          float woven = step(0.0, ${FIBRE});
        #endif
        diffuseColor.rgb *= 1.0 + (thread.b - 0.5) * 0.55 * woven;
        // Sun-bleached and rubbed here, sweat and oil there; dust from the road up to the knee.
        diffuseColor.rgb *= 1.0 + (scuff.a - 0.5) * 0.45;
        float dusty = clamp(vLaid.w * (0.35 + 0.9 * scuff.a) + smoothstep(0.62, 0.95, scuff.a) * 0.12, 0.0, 0.8);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.205, 0.165, 0.118) * (0.8 + 0.4 * thread.b), dusty);
        roughnessFactor = clamp(roughnessFactor + (scuff.a - 0.5) * 0.24 + dusty * 0.3, 0.05, 1.0);
      #endif`)
    .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
      #ifdef ${FIBRE}
        vec2 slope = (thread.rg - 0.5) * mix(0.18, 1.1, woven);
        if (${FIBRE} > 0.0) {
          #ifdef USE_NORMALMAP_TANGENTSPACE
            normal = normalize(normal + tbn * vec3(slope, 0.0));
          #endif
        } else normal = normalize(normal + normalMatrix * (sideways ? vec3(0.0, slope.y, slope.x) : upwards ? vec3(slope.x, 0.0, slope.y) : vec3(slope, 0.0)));
      #endif`);
}

/** Switches the ageing and the threads of a material on or off. True when its shader has to change. */
export function weatherDefine(m: MeshStandardMaterial, on: boolean): boolean {
  const wear = m.userData.wear as string[] | undefined;
  const fibre = m.userData.fibre as string | undefined;
  const defines = ((m as { defines?: Record<string, unknown> }).defines ??= {});
  if ((!wear && !fibre) || (KEY in defines || FIBRE in defines) === on) return false;
  if (on) {
    if (wear) defines[KEY] = `vec4(${wear.join(', ')})`;
    if (fibre) defines[FIBRE] = fibre;
  } else {
    delete defines[KEY];
    delete defines[FIBRE];
  }
  return true;
}

/** Adds the ageing to a lit material. Does nothing unless the material defines it. */
export function weatherPatch(shader: WebGLProgramParametersWithUniforms): void {
  fibrePatch(shader);
  shader.uniforms.tWear = { value: (noise ??= noiseTexture()) };
  shader.fragmentShader = shader.fragmentShader
    .replace('void main() {', `#ifdef ${KEY}
      uniform sampler2D tWear;
      #endif
      void main() {`)
    .replace('#include <map_fragment>', `#include <map_fragment>
      #ifdef ${KEY}
        #ifdef USE_MAP
          #define GRIT_AT vMapUv * 5.3
        #else
          #define GRIT_AT lie * 2.3
        #endif
        const vec4 WEAR = ${KEY};
        vec3 wearAt = cameraPosition - vViewPosition * mat3(viewMatrix);
        vec3 wearUp = inverseTransformDirection(normalize(vNormal), viewMatrix);
        float wall = 1.0 - smoothstep(0.35, 0.75, abs(wearUp.y));
        // One line along the ground serves every wall, however it is turned.
        float along = dot(wearAt.xz, vec2(0.83, 0.61));
        vec2 lie = mix(wearAt.xz, vec2(along, wearAt.y), step(0.5, wall));
        float broad = texture2D(tWear, lie * 0.031).b;
        float near = texture2D(tWear, lie.yx * 0.127 + 0.37).b;
        float worn = (broad * 0.6 + near * 0.4 - 0.5) * 2.0;
        diffuseColor.rgb *= 1.0 + worn * 0.24 * WEAR.x;
        // What has faded is a little warmer, what has stayed damp a little greener.
        diffuseColor.rgb *= mix(vec3(1.0), worn > 0.0 ? vec3(1.02, 1.0, 0.95) : vec3(0.97, 1.0, 0.96), min(abs(worn) * WEAR.x, 1.0));
        float streak = texture2D(tWear, vec2(along * 0.61, wearAt.y * 0.028)).b;
        float run = smoothstep(0.54, 0.86, streak) * smoothstep(0.3, 0.7, near) * wall;
        float splash = exp(-max(wearAt.y, 0.0) * 2.4) * smoothstep(-0.4, 0.1, wearAt.y) * (0.35 + 0.65 * near) * wall;
        float soiled = clamp((run * 0.42 + splash * 0.55) * WEAR.y, 0.0, 0.8);
        diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(0.36, 0.33, 0.28), soiled);
        float close = (1.0 - smoothstep(3.0, 13.0, length(vViewPosition))) * WEAR.z;
        vec4 grit = close > 0.0 ? texture2D(tWear, GRIT_AT) : vec4(0.5);
        diffuseColor.rgb *= 1.0 + (grit.a - 0.5) * 0.42 * close;
      #endif`)
    .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
      #ifdef ${KEY}
        roughnessFactor = clamp(roughnessFactor + soiled * 0.22 - worn * 0.07 * WEAR.x + (grit.a - 0.5) * 0.2 * close, 0.03, 1.0);
        #ifdef USE_ROUGHNESSMAP
          diffuseColor.rgb *= mix(1.0, texelRoughness.r, 0.62 * WEAR.w);
        #endif
      #endif`)
    .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
      #if defined(${KEY}) && defined(USE_NORMALMAP_TANGENTSPACE)
        normal = normalize(normal + tbn * vec3((grit.rg - 0.5) * 0.5 * close, 0.0));
      #endif`);
}
