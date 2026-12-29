import { BackSide, Mesh, ShaderMaterial, SphereGeometry, type Vector3 } from 'three';

/** Dusk dome with broken monsoon cloud lit from below. Also baked into the environment map. */
export function createSky(sunDir: Vector3): Mesh<SphereGeometry, ShaderMaterial> {
  const mat = new ShaderMaterial({
    side: BackSide,
    depthWrite: false,
    fog: false,
    uniforms: { sunDir: { value: sunDir }, time: { value: 0 } },
    vertexShader: /* glsl */ `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        gl_Position = p.xyww;
      }`,
    fragmentShader: /* glsl */ `
      varying vec3 vDir;
      uniform vec3 sunDir;
      uniform float time;
      float h(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float n(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
        return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
      float fbm(vec2 p) { float s = 0.0, a = 0.5; for (int i = 0; i < 5; i++) { s += n(p) * a; p = p * 2.03 + 17.0; a *= 0.5; } return s; }
      void main() {
        vec3 d = normalize(vDir);
        float y = max(d.y, 0.0);
        float mu = max(dot(d, sunDir), 0.0);
        vec3 zenith = vec3(0.10, 0.16, 0.33);
        vec3 mid = vec3(0.52, 0.34, 0.42);
        vec3 low = vec3(1.15, 0.55, 0.24);
        vec3 east = vec3(0.42, 0.33, 0.44);
        float side = 0.5 + 0.5 * dot(normalize(d.xz + 1e-4), normalize(sunDir.xz));
        vec3 horizon = mix(east, low, side * side);
        vec3 col = mix(horizon, mid, smoothstep(0.0, 0.22, y));
        col = mix(col, zenith, smoothstep(0.12, 0.62, y));
        col += vec3(1.0, 0.55, 0.22) * (pow(mu, 12.0) * 0.55 + pow(mu, 90.0) * 1.2);
        col += vec3(1.0, 0.82, 0.55) * smoothstep(0.9992, 0.9997, mu) * 26.0;
        if (d.y > 0.01) {
          vec2 uv = d.xz / (d.y + 0.12) * 1.15 + vec2(time * 0.004, 0.0);
          float c = fbm(uv);
          float thick = fbm(uv + normalize(sunDir.xz) * 0.16);
          float cover = smoothstep(0.42, 0.72, c) * smoothstep(0.01, 0.14, d.y);
          vec3 lit = mix(vec3(0.24, 0.20, 0.29), vec3(1.5, 0.72, 0.38), clamp((c - thick) * 3.2 + 0.28 + mu * 0.45, 0.0, 1.0));
          col = mix(col, lit, cover * 0.88);
        }
        if (d.y < 0.0) col = mix(horizon, vec3(0.12, 0.10, 0.11), smoothstep(0.0, -0.25, d.y));
        gl_FragColor = vec4(col, 1.0);
      }`,
  });
  const sky = new Mesh(new SphereGeometry(500, 48, 24), mat);
  sky.frustumCulled = false;
  sky.renderOrder = 1000;
  return sky;
}
