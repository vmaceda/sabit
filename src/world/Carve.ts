import {
  ClampToEdgeWrapping, DataTexture, FloatType, type Material, Mesh, MeshDepthMaterial, MeshStandardMaterial, NearestFilter, type Object3D, RGBADepthPacking, RGBAFormat, UnsignedByteType, Vector3,
  type WebGLProgramParametersWithUniforms,
} from 'three';

/** Holes torn out of the map, and buildings that are gone, are cut out of the picture where it is drawn: the map itself stays one piece. */
export const MAX_BITES = 128;
export const MAX_FALLEN = 128;
/** Solids a hole can lie in: only inside them has it a wall. */
export const BOXES = 4;
const ROWS = 3 + BOXES * 2;
/** The map from above, in squares of 3 m: each knows the few holes that reach into it. */
const GRID = 64;
const SQUARE = 3;
const PER_SQUARE = 12;
/** How far a hole's ragged edge and its soot reach, in radii. */
export const REACH = 1.9;

export interface CarveBox { center: Vector3; half: Vector3; yaw: number }

type Shader = WebGLProgramParametersWithUniforms;

const data = new Float32Array(MAX_BITES * ROWS * 4);
const cells = new Uint8Array(GRID * (PER_SQUARE / 4) * GRID * 4);
const texture = new DataTexture(data, MAX_BITES, ROWS, RGBAFormat, FloatType);
const grid = new DataTexture(cells, GRID * (PER_SQUARE / 4), GRID, RGBAFormat, UnsignedByteType);
for (const t of [texture, grid]) {
  t.minFilter = t.magFilter = NearestFilter;
  t.wrapS = t.wrapT = ClampToEdgeWrapping;
  t.generateMipmaps = false;
  t.needsUpdate = true;
}
export const CARVE = { tCarve: { value: texture }, tCarveGrid: { value: grid }, uCarved: { value: 0 } };

let bites = 0;
let next = 0;
let fallen = 0;

/** The shape of a hole: how far it reaches from its middle in the direction `d`, in radii. Used for the wall and for what is seen in the hole, so they meet. */
export const RAGGED = /* glsl */ `
  float carveHash(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
  float carveNoise(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(carveHash(i), carveHash(i + vec3(1, 0, 0)), f.x), mix(carveHash(i + vec3(0, 1, 0)), carveHash(i + vec3(1, 1, 0)), f.x), f.y),
      mix(mix(carveHash(i + vec3(0, 0, 1)), carveHash(i + vec3(1, 0, 1)), f.x), mix(carveHash(i + vec3(0, 1, 1)), carveHash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
  }
  float ragged(vec3 d, float seed) {
    vec3 p = d * 1.9 + 20.0 + seed * 7.0;
    float broad = carveNoise(p);
    float bricks = carveNoise(p * 3.7);
    float crumbs = carveNoise(p * 10.0);
    return 0.62 + 0.5 * broad + 0.24 * abs(bricks - 0.5) * 2.0 * 0.8 + 0.09 * crumbs;
  }`;

const TEST = /* glsl */ `
  uniform highp sampler2D tCarve;
  uniform sampler2D tCarveGrid;
  uniform float uCarved;
  varying highp vec4 vCarve;
  /** x: how close to a torn edge, y: soot. */
  vec2 carveMark = vec2(0.0);
  ${RAGGED}
  bool carveHole(vec3 p, int skip) {
    ivec2 c = ivec2(floor(p.xz / ${SQUARE}.0)) + ${GRID / 2};
    if (c.x < 0 || c.y < 0 || c.x >= ${GRID} || c.y >= ${GRID}) return false;
    for (int t = 0; t < ${PER_SQUARE / 4}; t++) {
      vec4 four = texelFetch(tCarveGrid, ivec2(c.x * ${PER_SQUARE / 4} + t, c.y), 0) * 255.0;
      for (int k = 0; k < 4; k++) {
        int i = int(four[k] + 0.5) - 1;
        if (i < 0) return false;
        if (i == skip) continue;
        vec4 b = texelFetch(tCarve, ivec2(i, 0), 0);
        vec3 d = p - b.xyz;
        float far = length(d) / b.w;
        if (far > ${REACH.toFixed(1)}) continue;
        float edge = ragged(d / max(far * b.w, 1e-4), float(i));
        // Streets and floors stay whole: nobody is to fall out of the map.
        if (far < edge && p.y > 0.21) return true;
        carveMark.x = max(carveMark.x, 1.0 - smoothstep(0.0, 0.22 / b.w, far - edge));
        carveMark.y = max(carveMark.y, 1.0 - smoothstep(0.0, 0.75, far - edge));
      }
    }
    return false;
  }
  bool carveGone(vec3 p) {
    for (int i = 0; i < ${MAX_FALLEN}; i++) {
      vec4 a = texelFetch(tCarve, ivec2(i, 1), 0);
      if (a.w < 0.5) return false;
      vec3 b = texelFetch(tCarve, ivec2(i, 2), 0).xyz;
      if (all(greaterThan(p, a.xyz)) && all(lessThan(p, b))) return true;
    }
    return false;
  }`;

/** Only the map itself is cut: it is drawn where it was made. Whatever has been moved into place is something else, such as a loose chunk. What is falling has only gone down. */
const VERTEX = /* glsl */ `
  #ifdef USE_INSTANCING
    vCarve = vec4(0.0);
  #else
    vCarve = vec4(position, modelMatrix[3].x == 0.0 && modelMatrix[3].z == 0.0 ? (modelMatrix[3].y == 0.0 ? 2.0 : 1.0) : 0.0);
  #endif`;

export function carvePatch(shader: Pick<Shader, 'uniforms' | 'vertexShader' | 'fragmentShader'>): void {
  Object.assign(shader.uniforms, CARVE);
  shader.vertexShader = shader.vertexShader.replace('void main() {', 'varying highp vec4 vCarve;\nvoid main() {').replace('#include <project_vertex>', `#include <project_vertex>\n${VERTEX}`);
  shader.fragmentShader = shader.fragmentShader
    .replace('void main() {', `${TEST}\nvoid main() {`)
    .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
      if (uCarved > 0.5 && vCarve.w > 0.5) {
        if (vCarve.w > 1.5 && uCarved > 1.5 && carveGone(vCarve.xyz)) discard;
        if (carveHole(vCarve.xyz, -1)) discard;
      }`)
    .replace('#include <alphatest_fragment>', `#include <alphatest_fragment>
      if (carveMark.y > 0.0) {
        float torn = carveNoise(vCarve.xyz * 6.0);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.34, 0.31, 0.275) * (0.7 + 0.6 * torn), carveMark.x);
        diffuseColor.rgb *= mix(1.0, 0.3 + 0.5 * torn, carveMark.y * carveMark.y);
      }`);
}

/** Lets a material of the map be cut. Lit ones are patched by the engine, together with everything else it adds. */
export function carvable(m: Material): void {
  if (m.userData.carve || 'uniforms' in m) return;
  m.userData.carve = true;
  const own = m as Material & { defines?: Record<string, unknown> };
  (own.defines ??= {}).CARVE = '';
  if (m instanceof MeshStandardMaterial) return;
  const [before, key] = [m.onBeforeCompile, m.customProgramCacheKey];
  const named = key.call(m);
  m.onBeforeCompile = (shader, renderer) => { before.call(m, shader, renderer); carvePatch(shader); };
  m.customProgramCacheKey = () => `carve ${named}`;
  m.needsUpdate = true;
}

/** Its shadow has the same holes. */
const depth = new MeshDepthMaterial({ depthPacking: RGBADepthPacking });
depth.onBeforeCompile = carvePatch;

/** Prepares everything that belongs to a map. */
export function carveMap(map: Object3D): void {
  map.traverse((o) => {
    if (!(o instanceof Mesh)) return;
    const all = Array.isArray(o.material) ? (o.material as Material[]) : [o.material as Material];
    all.forEach(carvable);
    if (o.castShadow && !all.some((m) => m.alphaTest > 0)) o.customDepthMaterial = depth;
  });
}

const row = (i: number, r: number, x: number, y: number, z: number, w: number): void => { data.set([x, y, z, w], (r * MAX_BITES + i) * 4); };

/** Returns the hole's number. When there are too many, the oldest closes. */
export function addBite(at: Vector3, radius: number, boxes: readonly CarveBox[]): number {
  const i = next;
  next = (next + 1) % MAX_BITES;
  bites = Math.min(MAX_BITES, bites + 1);
  row(i, 0, at.x, at.y, at.z, radius);
  for (let k = 0; k < BOXES; k++) {
    const b = boxes[k];
    row(i, 3 + k * 2, b?.center.x ?? 0, b?.center.y ?? 0, b?.center.z ?? 0, b?.yaw ?? 0);
    row(i, 4 + k * 2, b?.half.x ?? 0, b?.half.y ?? 0, b?.half.z ?? 0, b ? 1 : 0);
  }
  refresh();
  return i;
}

export function dropBite(i: number): void {
  row(i, 0, 0, -999, 0, 0.001);
  refresh();
}

export function addFallen(min: readonly number[], max: readonly number[]): void {
  if (fallen >= MAX_FALLEN) return;
  row(fallen, 1, min[0] as number, min[1] as number, min[2] as number, 1);
  row(fallen, 2, max[0] as number, max[1] as number, max[2] as number, 1);
  fallen++;
  refresh();
}

export function clearCarving(): void {
  bites = next = fallen = 0;
  data.fill(0);
  refresh();
}

export const biteCount = (): number => bites;

function refresh(): void {
  cells.fill(0);
  for (let i = 0; i < bites; i++) {
    const [x, y, z, r] = data.subarray(i * 4, i * 4 + 4) as unknown as [number, number, number, number];
    if (y < -900) continue;
    const reach = r * REACH;
    const lo = (v: number): number => Math.max(0, Math.floor((v - reach) / SQUARE) + GRID / 2);
    const hi = (v: number): number => Math.min(GRID - 1, Math.floor((v + reach) / SQUARE) + GRID / 2);
    for (let cz = lo(z); cz <= hi(z); cz++) for (let cx = lo(x); cx <= hi(x); cx++) {
      const o = (cz * GRID + cx) * PER_SQUARE;
      for (let k = 0; k < PER_SQUARE; k++) if (!cells[o + k]) { cells[o + k] = i + 1; break; }
    }
  }
  CARVE.uCarved.value = fallen ? 2 : bites ? 1 : 0;
  texture.needsUpdate = grid.needsUpdate = true;
}

/**
 * What is seen in the holes: the broken inside of the walls. One ball for each hole, drawn from within and only where there was something solid.
 * `material` needs a picture; it is laid on from three sides.
 */
export function liningPatch(shader: Pick<Shader, 'uniforms' | 'vertexShader' | 'fragmentShader'>): void {
  Object.assign(shader.uniforms, CARVE);
  shader.vertexShader = shader.vertexShader
    .replace('void main() {', `attribute float bite; attribute vec3 stuff; uniform highp sampler2D tCarve; varying highp vec4 vCarve; varying vec3 vStuff; flat varying int vBite; ${RAGGED}
      void main() {`)
    .replace('#include <begin_vertex>', `
      int which = int(bite + 0.5);
      vec4 hole = texelFetch(tCarve, ivec2(which, 0), 0);
      vec3 way = normalize(position);
      vec3 transformed = hole.xyz + way * hole.w * ragged(way, bite) * 1.012;
      vBite = which; vStuff = stuff;
      vCarve = vec4(transformed, 1.0);`);
  shader.fragmentShader = shader.fragmentShader
    .replace('void main() {', `${TEST}
      varying vec3 vStuff; flat varying int vBite;
      void main() {`)
    .replace('#include <clipping_planes_fragment>', `
      float deep = -1.0;
      for (int k = 0; k < ${BOXES}; k++) {
        vec4 half4 = texelFetch(tCarve, ivec2(vBite, 4 + k * 2), 0);
        if (half4.w < 0.5) break;
        vec4 mid = texelFetch(tCarve, ivec2(vBite, 3 + k * 2), 0);
        vec3 q = vCarve.xyz - mid.xyz;
        float c = cos(mid.w), s = sin(mid.w);
        q = abs(vec3(q.x * c - q.z * s, q.y, q.x * s + q.z * c));
        vec3 room = half4.xyz - q;
        deep = max(deep, min(room.x, min(room.y, room.z)));
      }
      if (deep < 0.0 || vCarve.y < 0.2) discard;
      if (uCarved > 1.5 && carveGone(vCarve.xyz)) discard;
      if (carveHole(vCarve.xyz, vBite)) discard;
      carveMark = vec2(0.0);`)
    .replace('#include <map_fragment>', `
      vec3 lay = abs(normalize(cross(dFdx(vCarve.xyz), dFdy(vCarve.xyz))));
      lay = pow(lay, vec3(4.0)); lay /= lay.x + lay.y + lay.z;
      vec3 at3 = vCarve.xyz * 0.42;
      vec3 stone = texture2D(map, at3.zy).rgb * lay.x + texture2D(map, at3.xz).rgb * lay.y + texture2D(map, at3.xy).rgb * lay.z;
      float lump = carveNoise(vCarve.xyz * 3.1);
      diffuseColor.rgb = stone * vStuff * (0.72 + 0.56 * lump);
      // The edges of the floors, every storey.
      float storey = fract((vCarve.y + (lump - 0.5) * 0.12) / 3.5);
      diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.36, 0.345, 0.32) * (0.75 + 0.4 * lump), step(storey, 0.075) * step(vStuff.b, vStuff.r * 1.15) * 0.8);
      // Little light gets in, and the blast has blackened it.
      diffuseColor.rgb *= mix(1.0, 0.16, smoothstep(0.05, 1.9, deep)) * (0.7 + 0.3 * carveNoise(vCarve.xyz * 0.9));`);
}
