import { BufferAttribute, BufferGeometry, ClampToEdgeWrapping, DataTexture, FloatType, LineSegments, NearestFilter, RedFormat, ShaderMaterial, Vector2, Vector3 } from 'three';
import { mulberry32 } from '../core/math';
import { Layer, type Physics } from '../core/Physics';

/** Cells along a side of the map of roofs, and metres to a cell. */
const N = 128;
const CELL = 1;
const OPEN = -50;

/** How high up the rain is stopped, all over the map. Measured a few rows at a time, over and over, since roofs can fall. */
export class Roofs {
  readonly heights = new Float32Array(N * N).fill(OPEN);
  readonly texture = new DataTexture(this.heights, N, N, RedFormat, FloatType);
  private row = 0;

  constructor(private readonly physics: Physics) {
    this.texture.minFilter = this.texture.magFilter = NearestFilter;
    this.texture.wrapS = this.texture.wrapT = ClampToEdgeWrapping;
    this.texture.needsUpdate = true;
  }

  measure(rows = N): void {
    const down = new Vector3(0, -1, 0);
    const from = new Vector3();
    for (let k = 0; k < rows; k++, this.row = (this.row + 1) % N) {
      for (let i = 0; i < N; i++) {
        const hit = this.physics.raycast(from.set((i + 0.5 - N / 2) * CELL, 90, (this.row + 0.5 - N / 2) * CELL), down, 95, Layer.STATIC);
        this.heights[this.row * N + i] = hit ? hit.point.y : OPEN;
      }
    }
    this.texture.needsUpdate = true;
  }

  over(x: number, y: number, z: number): boolean {
    const [i, j] = [Math.floor(x / CELL + N / 2), Math.floor(z / CELL + N / 2)];
    return i >= 0 && j >= 0 && i < N && j < N && (this.heights[j * N + i] as number) > y;
  }
}

/** Streaks that fall around the camera wherever it goes. A storm changes `amount` and lets the wind lean them over. */
export class Rain {
  readonly mesh: LineSegments;
  /** 0..1: how many of the streaks are drawn. */
  readonly amount = { value: 1 };
  /** Metres to the side for every metre down. */
  readonly lean = { value: new Vector2(0.047, 0.02) };

  constructor(strength: number, bright = 0.2, roofs: Roofs | null = null) {
    const n = Math.round(2600 * strength);
    const seed = new Float32Array(n * 6);
    const end = new Float32Array(n * 4);
    const random = mulberry32(7);
    for (let i = 0; i < n; i++) {
      const at = [random(), random(), random()];
      seed.set([...at, ...at], i * 6);
      end.set([0, i / n, 1, i / n], i * 4);
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(seed, 3));
    g.setAttribute('end', new BufferAttribute(end, 2));
    const time = { value: 0 };
    const rain = this.mesh = new LineSegments(g, new ShaderMaterial({
      transparent: true, depthWrite: false, uniforms: { time, amount: this.amount, lean: this.lean, tRoofs: { value: roofs?.texture ?? null } },
      defines: roofs ? { ROOFS: '' } : {},
      vertexShader: `
        attribute vec2 end;
        uniform float time, amount;
        uniform highp sampler2D tRoofs;
        uniform vec2 lean;
        varying float fade;
        void main() {
          vec3 box = vec3(26.0, 15.0, 26.0);
          float fall = 15.0 * time * (0.85 + 0.3 * position.x);
          vec3 p = position * box + vec3(lean.x * fall, -fall, lean.y * fall);
          p = mod(p - cameraPosition, box) - box * vec3(0.5, 0.45, 0.5) + cameraPosition;
          fade = smoothstep(13.0, 5.0, distance(p.xz, cameraPosition.xz)) * smoothstep(0.7, 2.2, distance(p, cameraPosition)) * smoothstep(0.0, 0.04, amount - end.y);
          #ifdef ROOFS
          if (textureLod(tRoofs, p.xz / ${(N * CELL).toFixed(1)} + 0.5, 0.0).r > p.y) fade = 0.0;
          #endif
          p += vec3(-lean.x, 1.0, -lean.y) * 0.42 * end.x;
          gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
        }`,
      fragmentShader: `
        varying float fade;
        void main() { if (fade < 0.01) discard; gl_FragColor = vec4(0.62, 0.68, 0.8, ${bright.toFixed(2)} * fade); }`,
    }));
    rain.frustumCulled = false;
    rain.renderOrder = 900;
    rain.onBeforeRender = () => { time.value = (performance.now() / 1000) % 1000; };
  }
}
