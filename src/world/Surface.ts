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

/** Switches the ageing of a material on or off. True when its shader has to change. */
export function weatherDefine(m: MeshStandardMaterial, on: boolean): boolean {
  const wear = m.userData.wear as string[] | undefined;
  const defines = ((m as { defines?: Record<string, unknown> }).defines ??= {});
  if (!wear || KEY in defines === on) return false;
  if (on) defines[KEY] = `vec4(${wear.join(', ')})`;
  else delete defines[KEY];
  return true;
}

/** Adds the ageing to a lit material. Does nothing unless the material defines it. */
export function weatherPatch(shader: WebGLProgramParametersWithUniforms): void {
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
