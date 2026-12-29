import {
  AddEquation, AdditiveBlending, CustomBlending, DoubleSide, DynamicDrawUsage, Group, InstancedBufferAttribute, InstancedBufferGeometry, InstancedMesh, type Material, Matrix4, Mesh,
  MeshStandardMaterial, OneFactor, OneMinusSrcAlphaFactor, PlaneGeometry, Quaternion, ShaderMaterial, type Texture, Vector3, ZeroFactor,
} from 'three';
import { type Physics, SOLID } from '../core/Physics';
import { clamp, rand } from '../core/math';
import { blastAssets } from './BlastAssets';

interface Book {
  columns: number;
  rows: number;
  frames: number;
  /** Real size of a cell in metres; the ground is at `ground` of its height. */
  width: number;
  height: number;
  ground: number;
  seconds: number;
}

/** Rendered from the fluid simulations in blender-kit/effects. */
const BOOKS: Record<'grenade' | 'vehicle', Book> = {
  grenade: { columns: 8, rows: 4, frames: 32, width: 8, height: 8, ground: 0.05, seconds: 2 },
  vehicle: { columns: 8, rows: 5, frames: 40, width: 17, height: 17, ground: 0, seconds: 3 },
};
const MAX_PER_BOOK = 10;
const MAX_SCORCH = 16;
const MAX_RINGS = 8;

/** Smoke is drawn before the volumetric fog and skips it, so it fades into the distance by itself. */
export const SMOKE_HAZE = /* glsl */ `
  vec3 smokeHaze(vec3 c, float dist) { return mix(c, vec3(0.42, 0.3, 0.27), 1.0 - exp(-dist * 0.0075)); }`;

interface Puff { at: Vector3; scale: number; age: number; seconds: number; flip: number }

class Flipbook {
  readonly mesh: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  private readonly puffs: Puff[] = [];
  private readonly place = new Float32Array(MAX_PER_BOOK * 4);
  private readonly play = new Float32Array(MAX_PER_BOOK * 4);
  private readonly attrs: InstancedBufferAttribute[];

  constructor(private readonly book: Book, map: Texture) {
    const g = new InstancedBufferGeometry();
    const quad = new PlaneGeometry(1, 1);
    g.index = quad.index;
    g.setAttribute('position', quad.getAttribute('position'));
    this.attrs = [new InstancedBufferAttribute(this.place, 4), new InstancedBufferAttribute(this.play, 4)];
    for (const a of this.attrs) a.setUsage(DynamicDrawUsage);
    g.setAttribute('iPlace', this.attrs[0] as InstancedBufferAttribute);
    g.setAttribute('iPlay', this.attrs[1] as InstancedBufferAttribute);
    const f = (n: number): string => n.toFixed(4);
    this.mesh = new Mesh(g, new ShaderMaterial({
      transparent: true, depthWrite: false, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor, blendSrcAlpha: ZeroFactor, blendDstAlpha: OneMinusSrcAlphaFactor, uniforms: { map: { value: map } },
      vertexShader: /* glsl */ `
        attribute vec4 iPlace; attribute vec4 iPlay;
        varying vec2 vCell; varying vec3 vPlay;
        void main() {
          vCell = vec2(position.x * iPlay.y, position.y) + 0.5; vPlay = vec3(iPlay.x, iPlay.z, distance(cameraPosition, iPlace.xyz));
          vec2 size = vec2(${f(book.width)}, ${f(book.height)}) * iPlace.w;
          // The cloud is as deep as it is wide. Stand the picture near its front, so its foot covers what it surrounds.
          vec3 toEye = cameraPosition - iPlace.xyz;
          toEye.y = 0.0;
          float away = max(length(toEye), 0.01);
          float shift = min(size.x * 0.2, away * 0.4);
          size *= mix(1.0, (away - shift) / away, 0.7);
          vec4 c = viewMatrix * vec4(iPlace.xyz + toEye / away * shift + vec3(0.0, size.y * ${f(0.5 - book.ground)}, 0.0), 1.0);
          // Stand upright, except when seen from straight above or below.
          vec2 up = (viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xy + vec2(0.0, 0.15);
          up = normalize(up);
          c.xy += vec2(up.y, -up.x) * position.x * size.x + up * position.y * size.y;
          gl_Position = projectionMatrix * c;
          // The cloud has depth: test it nearer than its middle, so the road and walls do not slice through it.
          float near = min(size.x * 0.16, max(0.0, -c.z * 0.7));
          vec4 n = projectionMatrix * vec4(c.xy, c.z + near, 1.0);
          gl_Position.z = n.z / max(n.w, 0.001) * gl_Position.w;
        }`,
      fragmentShader: /* glsl */ `
        uniform sampler2D map;
        varying vec2 vCell; varying vec3 vPlay;
        ${SMOKE_HAZE}
        vec4 cell(float i) {
          vec2 at = vec2(mod(i, ${f(book.columns)}), floor(i / ${f(book.columns)}));
          vec2 uv = clamp(vCell, 0.004, 0.996);
          return texture2D(map, vec2((at.x + uv.x) / ${f(book.columns)}, 1.0 - (at.y + 1.0 - uv.y) / ${f(book.rows)}));
        }
        void main() {
          float i = floor(vPlay.x);
          vec4 a = cell(i); vec4 b = cell(min(i + 1.0, ${f(book.frames - 1)}));
          float k = fract(vPlay.x);
          // Blend premultiplied, or thin edges would darken.
          vec4 c = mix(vec4(a.rgb * a.a, a.a), vec4(b.rgb * b.a, b.a), k);
          vec3 col = c.rgb / max(c.a, 0.001);
          float fire = smoothstep(0.12, 0.55, col.r - col.b);
          // Smoke takes the colour of the low sun; fire is bright enough to bloom.
          col = mix(smokeHaze(col * vec3(0.92, 0.78, 0.68), vPlay.z), col * col * vec3(6.5, 4.6, 3.4), fire);
          float edge = smoothstep(0.0, 0.05, vCell.x) * smoothstep(1.0, 0.95, vCell.x) * smoothstep(1.0, 0.94, vCell.y) * smoothstep(0.0, 0.07, vCell.y - ${f(Math.max(0, book.ground - 0.05))});
          float alpha = c.a * vPlay.y * edge;
          if (alpha < 0.004) discard;
          gl_FragColor = vec4(col * alpha, alpha * mix(1.0, 0.75, fire));
        }`,
    }));
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 19;
    g.instanceCount = 0;
  }

  add(at: Vector3, scale: number, speed: number): void {
    if (this.puffs.length >= MAX_PER_BOOK) this.puffs.shift();
    this.puffs.push({ at: at.clone(), scale, age: 0, seconds: this.book.seconds / speed, flip: Math.random() < 0.5 ? -1 : 1 });
  }

  update(dt: number, eye: Vector3): void {
    for (let i = this.puffs.length - 1; i >= 0; i--) {
      const p = this.puffs[i] as Puff;
      p.age += dt;
      if (p.age >= p.seconds) this.puffs.splice(i, 1);
    }
    // Far ones first, so overlapping clouds layer correctly.
    this.puffs.sort((a, b) => b.at.distanceToSquared(eye) - a.at.distanceToSquared(eye));
    this.puffs.forEach((p, i) => {
      const q = p.age / p.seconds;
      this.place.set([p.at.x, p.at.y, p.at.z, p.scale], i * 4);
      this.play.set([q * (this.book.frames - 1), p.flip, clamp((1 - q) * 3.2, 0, 1), 0], i * 4);
    });
    this.mesh.geometry.instanceCount = this.puffs.length;
    this.mesh.visible = this.puffs.length > 0;
    for (const a of this.attrs) a.needsUpdate = true;
  }

  clear(): void { this.puffs.length = 0; }
}

interface Ring { mesh: Mesh; age: number; seconds: number; radius: number }

/** The large parts of an explosion: simulated fire, the pressure ring and the burn left on the ground. */
export class Blasts {
  readonly group = new Group();
  readonly scorchMaterial: Material;
  private readonly books: Record<'grenade' | 'vehicle', Flipbook>;
  private readonly rings: Ring[] = [];
  private ringNext = 0;
  private readonly scorches: InstancedMesh;
  private scorchNext = 0;

  constructor(private readonly physics: Physics) {
    const { fire, crater } = blastAssets();
    this.books = { grenade: new Flipbook(BOOKS.grenade, fire.grenade), vehicle: new Flipbook(BOOKS.vehicle, fire.vehicle) };
    this.scorchMaterial = new MeshStandardMaterial({ map: crater, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, roughness: 0.95 });
    this.scorches = new InstancedMesh(new PlaneGeometry(1, 1), this.scorchMaterial, MAX_SCORCH);
    this.scorches.frustumCulled = false;
    this.scorches.receiveShadow = true;
    const plane = new PlaneGeometry(2, 2).rotateX(-Math.PI / 2);
    for (let i = 0; i < MAX_RINGS; i++) {
      const mesh = new Mesh(plane, new ShaderMaterial({
        transparent: true, depthWrite: false, blending: AdditiveBlending, side: DoubleSide, uniforms: { q: { value: 0 } },
        vertexShader: 'varying vec2 vUv; void main() { vUv = uv * 2.0 - 1.0; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
        fragmentShader: /* glsl */ `
          varying vec2 vUv; uniform float q;
          void main() {
            float d = abs(length(vUv) - 0.92) / mix(0.05, 0.075, q);
            float a = exp(-d * d) * (1.0 - q) * (1.0 - q);
            if (a < 0.003) discard;
            gl_FragColor = vec4(vec3(1.0, 0.72, 0.48) * a * 0.75, 1.0);
          }`,
      }));
      mesh.visible = false;
      mesh.renderOrder = 18;
      this.rings.push({ mesh, age: 1, seconds: 1, radius: 1 });
      this.group.add(mesh);
    }
    this.group.add(this.scorches, this.books.grenade.mesh, this.books.vehicle.mesh);
    this.clear();
  }

  fire(book: 'grenade' | 'vehicle', at: Vector3, scale: number, speed = 1): void {
    this.books[book].add(at, scale, speed);
  }

  ring(at: Vector3, radius: number, seconds: number): void {
    const r = this.rings[this.ringNext] as Ring;
    this.ringNext = (this.ringNext + 1) % MAX_RINGS;
    r.age = 0;
    r.seconds = seconds;
    r.radius = radius;
    r.mesh.position.copy(at);
    r.mesh.visible = true;
  }

  /** Burns the surface below. The mark shrinks until it fits, so it never hangs over an edge. */
  scorch(at: Vector3, size: number, reach = 2.5): void {
    const down = new Vector3(0, -1, 0);
    const from = at.clone();
    from.y += 0.4;
    const hit = this.physics.raycast(from, down, reach + 0.4, SOLID);
    if (!hit || hit.tag.type !== 'static' || hit.normal.y < 0.6) return;
    const q = new Quaternion().setFromUnitVectors(new Vector3(0, 0, 1), hit.normal);
    const corner = new Vector3();
    let s = size;
    for (let tries = 0; tries < 4; tries++, s *= 0.6) {
      const flat = [[-1, -1], [1, -1], [-1, 1], [1, 1]].every(([x, y]) => {
        corner.set((x as number) * s * 0.36, (y as number) * s * 0.36, 0.5).applyQuaternion(q).add(hit.point);
        const h = this.physics.raycast(corner, down, 0.7, SOLID);
        return !!h && h.tag.type === 'static' && h.distance > 0.3;
      });
      if (flat) break;
      if (tries === 3) return;
    }
    q.multiply(new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), rand(0, 6.28)));
    this.scorches.setMatrixAt(this.scorchNext, new Matrix4().compose(hit.point.addScaledVector(hit.normal, 0.012 + this.scorchNext * 0.0006), q, new Vector3(s, s, 1)));
    this.scorches.instanceMatrix.needsUpdate = true;
    this.scorchNext = (this.scorchNext + 1) % MAX_SCORCH;
  }

  update(dt: number, eye: Vector3): void {
    this.books.grenade.update(dt, eye);
    this.books.vehicle.update(dt, eye);
    for (const r of this.rings) {
      if (!r.mesh.visible) continue;
      r.age += dt;
      const q = r.age / r.seconds;
      if (q >= 1) { r.mesh.visible = false; continue; }
      r.mesh.scale.setScalar(r.radius * (1 - (1 - q) ** 3));
      ((r.mesh.material as ShaderMaterial).uniforms.q as { value: number }).value = q;
    }
  }

  clear(): void {
    this.books.grenade.clear();
    this.books.vehicle.clear();
    for (const r of this.rings) r.mesh.visible = false;
    const hidden = new Matrix4().makeScale(0, 0, 0);
    for (let i = 0; i < MAX_SCORCH; i++) this.scorches.setMatrixAt(i, hidden);
    this.scorches.instanceMatrix.needsUpdate = true;
  }
}
