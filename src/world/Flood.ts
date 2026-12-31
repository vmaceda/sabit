import { Mesh, MeshStandardMaterial, PlaneGeometry } from 'three';

/** Brown water over the whole map. The streets are level, so it only has to rise. */
export class Flood {
  readonly mesh: Mesh<PlaneGeometry, MeshStandardMaterial>;
  private readonly time = { value: 0 };
  /** 0..1, how hard the rain drums on it. */
  private readonly rain = { value: 0 };
  level = -1;

  constructor() {
    const m = new MeshStandardMaterial({ color: '#5c4c36', roughness: 0.1, metalness: 0 });
    m.envMapIntensity = 1.25;
    m.userData.shaderPatch = ((shader) => {
      shader.uniforms.floodTime = this.time;
      shader.uniforms.floodRain = this.rain;
      shader.fragmentShader = shader.fragmentShader.replace('void main() {', `uniform float floodTime, floodRain;
        float fh(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5); }
        float fn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(fh(i), fh(i+vec2(1,0)), f.x), mix(fh(i+vec2(0,1)), fh(i+vec2(1,1)), f.x), f.y); }
        void main() {`)
        .replace('#include <map_fragment>', `#include <map_fragment>
          vec3 wet3 = cameraPosition - vViewPosition * mat3(viewMatrix);
          {
            // Mud in streaks, and lines of foam and litter that drift along.
            vec2 q = wet3.xz * 0.22 + vec2(floodTime * 0.05, floodTime * 0.02);
            float mud = fn(q) * 0.6 + fn(q * 2.7 + 5.0) * 0.4;
            diffuseColor.rgb *= 0.7 + 0.7 * mud;
            float line = abs(fn(q * 1.7 + fn(q * 4.0) * 0.6) - 0.5);
            diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.42, 0.38, 0.3), smoothstep(0.022, 0.0, line) * 0.4 * fn(wet3.xz * 5.0));
          }`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
          {
            vec2 s = vec2(0.0);
            float a = 0.016;
            vec2 k = vec2(2.3, 1.1);
            for (int i = 0; i < 4; i++) { s += k * cos(dot(wet3.xz, k) + floodTime * (1.2 + float(i) * 0.5)) * a / length(k); k = mat2(0.35, 1.5, -1.45, 0.4) * k; a *= 0.8; }
            // Rings of raindrops, only where they are more than a pixel wide.
            float near = smoothstep(16.0, 4.0, length(vViewPosition)) * floodRain;
            if (near > 0.01) for (int j = 0; j < 3; j++) {
              vec2 g = wet3.xz * (2.6 + float(j)) + float(j) * 17.3;
              vec2 id = floor(g);
              float beat = floodTime * 1.7 + fh(id) * 9.0;
              float age = fract(beat);
              vec2 off = fract(g) - 0.5 - (vec2(fh(id + floor(beat)), fh(id * 1.7 + floor(beat))) - 0.5) * 0.4;
              float d = length(off);
              s += off / max(d, 0.01) * cos((d - age * 0.42) * 60.0) * smoothstep(0.07, 0.0, abs(d - age * 0.42)) * (1.0 - age) * near * 0.4;
            }
            normal = normalize(mat3(viewMatrix) * normalize(vec3(-s.x, 1.0, -s.y)));
          }`)
        .replace('#include <opaque_fragment>', `#include <opaque_fragment>
          gl_FragColor.rgb = min(gl_FragColor.rgb, vec3(24.0));`);
    }) as NonNullable<MeshStandardMaterial['onBeforeCompile']>;
    this.mesh = new Mesh(new PlaneGeometry(200, 200).rotateX(-Math.PI / 2), m);
    this.mesh.receiveShadow = true;
    this.mesh.visible = false;
    this.mesh.frustumCulled = false;
    // Never in the middle of the map: that place is kept for what can be cut.
    this.mesh.position.set(1e-3, -1, 1e-3);
  }

  set(level: number, rain: number, dt: number): void {
    this.level = level;
    this.mesh.visible = level > 0.004;
    this.mesh.position.y = level;
    this.rain.value = rain;
    this.time.value = (this.time.value + dt) % 1000;
  }
}
