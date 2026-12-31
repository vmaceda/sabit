import type { WebGLProgramParametersWithUniforms } from 'three';
import { clamp, damp } from '../core/math';

/** Seconds the gun and the gloves stay as they are, and how long they take to come clean after that. */
const HOLDS = 9;
const FADES = 26;
/** Seconds until the last drop has left the view. */
const CLEARS = 5.5;

/** Shared by everything the player holds. */
const onHands = { uSplash: { value: 0 }, uSplashAt: { value: 0 } };

/** Other people's blood on the player: on the gun, the gloves and across the view. */
export class Splash {
  /** 0 to 1. */
  hands = 0;
  view = 0;
  /** Seconds since the last splash, which is how far the drops in view have run. */
  age = 0;
  seed = 0;
  private held = 0;

  /** `amount` 1 is somebody bursting at arm's length. */
  hit(amount: number): void {
    if (amount <= 0.02) return;
    // A new pattern only on a clean view, or what is there would jump.
    if (this.view < 0.08) { this.seed = Math.random() * 40; this.age = 0; }
    this.age = Math.min(this.age, 1.2);
    this.view = clamp(Math.max(this.view, amount) + amount * 0.12, 0, 1);
    this.hands = clamp(Math.max(this.hands, amount) + amount * 0.18, 0, 1);
    this.held = HOLDS;
  }

  clean(): void {
    this.hands = this.view = 0;
    onHands.uSplash.value = 0;
  }

  /** `washed` is how hard rain helps, 0 to 1. */
  update(dt: number, washed: number): void {
    this.age += dt;
    this.held -= dt * (1 + washed * 2);
    if (this.held < 0) this.hands = Math.max(0, this.hands - (dt / FADES) * (1 + washed * 2));
    this.view = Math.max(0, this.view - (dt / CLEARS) * (1 + washed));
    onHands.uSplash.value = damp(onHands.uSplash.value, this.hands, 30, dt);
  }
}

/** Lets a material of the first-person layer get bloody. `at` is an expression for the place on the thing itself, in metres. */
export function splashed(shader: WebGLProgramParametersWithUniforms, at?: string): void {
  Object.assign(shader.uniforms, onHands);
  if (!at) {
    shader.vertexShader = shader.vertexShader.replace('void main() {', 'varying vec3 vSplash;\nvoid main() {').replace('#include <begin_vertex>', '#include <begin_vertex>\nvSplash = position;');
  }
  shader.fragmentShader = shader.fragmentShader
    .replace('void main() {', /* glsl */ `${at ? '' : 'varying vec3 vSplash;'}
      uniform float uSplash;
      float spHash(vec3 p) { p = fract(p * 0.3183 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
      float spNoise(vec3 p) {
        vec3 i = floor(p), f = fract(p); f *= f * (3.0 - 2.0 * f);
        return mix(mix(mix(spHash(i), spHash(i + vec3(1, 0, 0)), f.x), mix(spHash(i + vec3(0, 1, 0)), spHash(i + vec3(1, 1, 0)), f.x), f.y),
          mix(mix(spHash(i + vec3(0, 0, 1)), spHash(i + vec3(1, 0, 1)), f.x), mix(spHash(i + vec3(0, 1, 1)), spHash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
      }
      float splash = 0.0;
      void main() {`)
    .replace('#include <roughnessmap_fragment>', /* glsl */ `#include <roughnessmap_fragment>
      if (uSplash > 0.01) {
        vec3 sp = ${at ?? 'vSplash'} + 4.0;
        // Splashes, runs along the thing, and fine drops everywhere in between.
        float broad = 0.62 * spNoise(sp * 24.0) + 0.38 * spNoise(sp * vec3(120.0, 120.0, 46.0));
        float fine = spNoise(sp * 210.0) * 0.75 + spNoise(sp * 470.0) * 0.25;
        float edge = mix(0.86, 0.50, uSplash);
        splash = max(smoothstep(edge, edge + 0.03, broad), smoothstep(0.0, 0.05, fine - mix(0.97, 0.74, uSplash)));
        float thick = clamp((broad - edge) * 7.0, 0.0, 1.0);
        diffuseColor.rgb = mix(diffuseColor.rgb, mix(vec3(0.20, 0.008, 0.007), vec3(0.075, 0.002, 0.002), thick), splash * 0.93);
        roughnessFactor = mix(roughnessFactor, 0.2 + 0.1 * fine, splash);
      }`)
    .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\nmetalnessFactor *= 1.0 - splash;');
}

/** Drops on the view, for the last pass over the picture. Reads `tDiffuse`, `vUv`, `aspect`; changes `col`. */
export const VIEW_SPLASH = {
  head: /* glsl */ `
    uniform vec3 splash;
    vec3 dropHash(vec2 p) { return fract(sin(vec3(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)), dot(p, vec2(419.2, 371.9)))) * 43758.5453); }
    float smoothHash(vec2 p) {
      vec2 i = floor(p), f = fract(p); f *= f * (3.0 - 2.0 * f);
      return mix(mix(dropHash(i).x, dropHash(i + vec2(1, 0)).x, f.x), mix(dropHash(i + vec2(0, 1)).x, dropHash(i + vec2(1, 1)).x, f.x), f.y);
    }
    /** Depth of blood at a point, for drops one cell large. */
    float dropsAt(vec2 uv, float cells, float share) {
      float deep = 0.0;
      vec2 g = uv * cells;
      for (int y = 0; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 cell = floor(g) + vec2(float(x), float(y));
        vec3 r = dropHash(cell + splash.z * 7.0);
        vec2 mid = (cell + 0.2 + 0.6 * r.xy) / cells;
        // Thick at the rim of the view, hardly any where the sights are.
        float room = smoothstep(0.10, 0.62, length((mid - vec2(aspect * 0.5, 0.5)) * vec2(0.75, 1.0)));
        // They come in swarms, not evenly.
        room *= smoothstep(0.30, 0.72, smoothHash(mid * 3.1 + splash.z));
        float size = (r.z - 1.0 + share * room) / max(share * room, 0.01);
        if (size <= 0.0) continue;
        float rad = (0.10 + 0.46 * size * size * size) / cells;
        vec2 d = uv - mid;
        // Most are nearly round, some hit at a slant.
        float turn = r.x * 6.283, slant = 1.0 + 0.9 * r.y * r.y;
        vec2 s = vec2(d.x * cos(turn) + d.y * sin(turn), (d.y * cos(turn) - d.x * sin(turn)) * slant);
        deep = max(deep, 1.0 - length(s) / rad);
        // The heavy ones run.
        float run = size > 0.55 ? rad * 5.0 * r.x * smoothstep(0.1, 4.0, splash.y) : 0.0;
        if (run > 0.0 && d.y < 0.0 && d.y > -run) {
          float wide = rad * (0.30 + 0.12 * sin(d.y * 160.0 + r.y * 6.3)) * (0.7 + 0.5 * smoothstep(-run * 0.6, -run, d.y));
          deep = max(deep, (1.0 - abs(d.x + 0.12 * rad * sin(d.y * 55.0 + r.x * 6.3)) / wide) * smoothstep(-run, -run + wide, d.y) * 0.8);
        }
      }
      return deep;
    }`,
  /** After the exposure, before the vignette. */
  body: /* glsl */ `
      if (splash.x > 0.01) {
        vec2 p = vec2(vUv.x * aspect, vUv.y);
        float share = splash.x;
        // Ragged edges, the same however small the drop.
        vec2 rough = vec2(smoothHash(p * 26.0), smoothHash(p * 26.0 + 31.0)) - 0.5;
        vec2 fine = vec2(smoothHash(p * 95.0 + 5.0), smoothHash(p * 95.0 + 47.0)) - 0.5;
        float deep = max(dropsAt(p + rough * 0.042 + fine * 0.011, 4.2, share * 0.8), dropsAt(p + rough * 0.012 + fine * 0.006, 11.0, share * 0.75));
        deep = max(deep, dropsAt(p + fine * 0.003, 36.0, share * 0.8));
        if (deep > 0.0) {
          float body = smoothstep(0.0, 0.22, deep);
          vec3 thin = col * vec3(0.52, 0.035, 0.03) + vec3(0.03, 0.0, 0.0);
          vec3 thick = col * vec3(0.10, 0.004, 0.004) + vec3(0.024, 0.0005, 0.0005);
          col = mix(col, mix(thin, thick, smoothstep(0.1, 0.8, deep)), body * min(1.0, splash.x * 2.4) * 0.94);
        }
      }`,
};
