import { DataTexture, FloatType, Mesh, MeshStandardMaterial, NearestFilter, PlaneGeometry, RGBAFormat } from 'three';
import { CELLS, FILM, type Surge } from './Surge';

/** Draws the loose water: one sheet over the map that takes its height from the cells. */
export class SurgeView {
  readonly mesh: Mesh<PlaneGeometry, MeshStandardMaterial>;
  private readonly data = new Float32Array(CELLS * CELLS * 4);
  private readonly map = new DataTexture(this.data, CELLS, CELLS, RGBAFormat, FloatType);
  private readonly time = { value: 0 };

  constructor(private readonly surge: Surge) {
    this.map.minFilter = this.map.magFilter = NearestFilter;
    const m = new MeshStandardMaterial({ color: '#4f8596', roughness: 0.06, metalness: 0, transparent: true, depthWrite: false });
    m.envMapIntensity = 1.5;
    m.userData.shaderPatch = ((shader) => {
      shader.uniforms.surgeMap = { value: this.map };
      shader.uniforms.surgeTime = this.time;
      shader.vertexShader = shader.vertexShader.replace('void main() {', `uniform sampler2D surgeMap; varying vec4 surgeAt; varying vec2 surgeSlope;
        vec4 surgeCell(ivec2 p) { return texelFetch(surgeMap, clamp(p, ivec2(0), ivec2(${CELLS - 1})), 0); }
        void main() {`).replace('#include <begin_vertex>', `#include <begin_vertex>
        ivec2 cell = ivec2(floor(position.xz + ${(CELLS / 2).toFixed(1)}));
        surgeAt = surgeCell(cell);
        surgeSlope = vec2(surgeCell(cell + ivec2(1, 0)).x - surgeCell(cell - ivec2(1, 0)).x, surgeCell(cell + ivec2(0, 1)).x - surgeCell(cell - ivec2(0, 1)).x) * 0.5;
        transformed.y += surgeAt.x;`);
      shader.fragmentShader = shader.fragmentShader.replace('void main() {', `uniform float surgeTime; varying vec4 surgeAt; varying vec2 surgeSlope;
        float sh(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5); }
        float sn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(sh(i), sh(i+vec2(1,0)), f.x), mix(sh(i+vec2(0,1)), sh(i+vec2(1,1)), f.x), f.y); }
        void main() {
          if (surgeAt.w < 0.02) discard;`)
        .replace('#include <map_fragment>', `#include <map_fragment>
          vec3 wet3 = cameraPosition - vViewPosition * mat3(viewMatrix);
          // Foam rides on fast water and is drawn out along its way.
          vec2 q = wet3.xz * 1.3 - vec2(surgeTime * 0.7, surgeTime * 0.4);
          float fast = clamp(surgeAt.y / 6.0, 0.0, 1.0);
          float froth = sn(q + sn(q * 2.1) * 1.4) * 0.38 + sn(q * 3.1 + 7.0) * 0.27 + sn(q * 7.7) * 0.2 + sn(q * 19.0) * 0.15;
          float foam = smoothstep(0.78 - 0.48 * fast, 1.02 - 0.3 * fast, froth) * (0.55 + 0.45 * sn(q * 31.0));
          diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.82, 0.9, 0.92), foam);
          diffuseColor.a = surgeAt.w * mix(smoothstep(0.0, 0.25, surgeAt.x) * 0.45 + 0.12 + 0.25 * clamp(surgeAt.x, 0.0, 1.0), 0.92, foam);`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
          {
            vec2 s = surgeSlope;
            float a = 0.02 + 0.03 * clamp(surgeAt.y / 4.0, 0.0, 1.0);
            vec2 k = vec2(2.7, 1.3);
            for (int i = 0; i < 4; i++) { s += k * cos(dot(wet3.xz, k) + surgeTime * (2.0 + float(i) * 0.9)) * a / length(k); k = mat2(0.35, 1.5, -1.45, 0.4) * k; a *= 0.8; }
            normal = normalize(mat3(viewMatrix) * normalize(vec3(-s.x, 1.0, -s.y)));
          }`).replace('#include <opaque_fragment>', `#include <opaque_fragment>
          gl_FragColor.rgb = min(gl_FragColor.rgb, vec3(24.0));`);
    }) as NonNullable<MeshStandardMaterial['onBeforeCompile']>;
    this.mesh = new Mesh(new PlaneGeometry(CELLS - 1, CELLS - 1, CELLS - 1, CELLS - 1).rotateX(-Math.PI / 2), m);
    this.mesh.frustumCulled = false;
    this.mesh.visible = false;
    this.mesh.receiveShadow = true;
    this.mesh.position.set(1e-3, 0.03, 1e-3);
  }

  render(dt: number): void {
    const { surge, data } = this;
    this.mesh.visible = surge.box !== null;
    this.time.value += dt;
    if (!surge.box) return;
    const [i0, i1, j0, j1] = surge.box;
    const { depth, wall } = surge;
    data.fill(0);
    for (let j = Math.max(1, j0 - 1); j <= Math.min(CELLS - 2, j1 + 1); j++) for (let i = Math.max(1, i0 - 1); i <= Math.min(CELLS - 2, i1 + 1); i++) {
      const c = j * CELLS + i;
      const o = c * 4;
      if (!wall[c]) {
        const h = depth[c] as number;
        const f = h > FILM ? surge.at(i + 0.5 - CELLS / 2, j + 0.5 - CELLS / 2) : null;
        data[o] = h;
        data[o + 1] = f ? Math.hypot(f.x, f.z) : 0;
        data[o + 3] = Math.min(1, Math.max(0, (h - FILM) / 0.06));
        continue;
      }
      // Up to the face of the wall the sheet keeps its height, unless it stands much higher on the other side.
      let [n, sum, lo, hi] = [0, 0, 99, 0];
      for (const k of [c - 1, c + 1, c - CELLS, c + CELLS]) {
        if (wall[k]) continue;
        const h = depth[k] as number;
        n++; sum += h; lo = Math.min(lo, h); hi = Math.max(hi, h);
      }
      if (!n) continue;
      data[o] = hi - lo > 0.7 ? lo : sum / n;
      data[o + 3] = hi - lo > 0.7 ? 0 : Math.min(1, Math.max(0, ((data[o] as number) - FILM) / 0.06));
    }
    this.map.needsUpdate = true;
  }
}
