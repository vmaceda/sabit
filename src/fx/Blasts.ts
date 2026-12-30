import {
  AddEquation, AdditiveBlending, Color, CustomBlending, DoubleSide, DynamicDrawUsage, Group, InstancedBufferAttribute, InstancedBufferGeometry, InstancedMesh, Matrix4, Mesh,
  MeshBasicMaterial, MeshStandardMaterial, OneFactor, OneMinusSrcAlphaFactor, PlaneGeometry, Quaternion, ShaderMaterial, Vector3, Vector4, type WebGLProgramParametersWithUniforms, ZeroFactor,
} from 'three';
import { type Physics, SOLID } from '../core/Physics';
import { clamp, rand } from '../core/math';
import { type Look, MANILA_LOOK } from '../world/Look';
import { type BookMaps, type BookName, blastAssets } from './BlastAssets';
import type { StreetBook } from './PlaceAssets';

interface Book {
  columns: number;
  rows: number;
  frames: number;
  /** Real size of a cell in metres; the ground is at `ground` of its height. */
  width: number;
  height: number;
  ground: number;
  /** Share of its height where it starts to fade out at the top. */
  top: number;
  seconds: number;
}

type AnyBook = BookName | StreetBook;

/** Rendered from the fluid simulations in blender-kit/effects. */
const BOOKS: Record<AnyBook, Book> = {
  grenade: { columns: 8, rows: 4, frames: 32, width: 8, height: 8, ground: 0.05, top: 0.94, seconds: 2 },
  vehicle: { columns: 8, rows: 5, frames: 40, width: 17, height: 17, ground: 0, top: 0.9, seconds: 3 },
  // All three blasts of a train car, seen from its side.
  train: { columns: 8, rows: 5, frames: 40, width: 37, height: 20.8, ground: 0, top: 0.72, seconds: 3.33 },
  // Burnt beside a house: a skirt of plaster dust, and smoke that stays low.
  truck: { columns: 8, rows: 6, frames: 48, width: 17, height: 17, ground: 0, top: 0.9, seconds: 4 },
  genset: { columns: 8, rows: 6, frames: 48, width: 10.6, height: 10.6, ground: 0, top: 0.9, seconds: 3.17 },
};
const MAX_PER_BOOK = 10;
const MAX_SCORCH = 16;
const MAX_RINGS = 8;
/** How often the burnt-ground picture repeats across one patch. */
const BURN_TILES = 2.4;
const EMBER_SECONDS = 9;

/** Smoke is drawn before the volumetric fog and skips it, so it fades into the distance by itself. */
export const SMOKE_HAZE = /* glsl */ `
  uniform vec4 uHaze;
  vec3 smokeHaze(vec3 c, float dist) { return mix(c, uHaze.rgb, 1.0 - exp(-dist * uHaze.a)); }`;

/** Light on smoke and dust, shared by everything that draws them. Set for Manila; other places are worked out from there. */
export const SMOKE_AIR = {
  uHaze: { value: new Vector4(0.42, 0.3, 0.27, 0.0075) },
  uSunWay: { value: new Vector3(-0.834, 0.362, 0.422) },
  uSunlit: { value: new Vector3(1.42, 1.1, 0.84) },
  uShaded: { value: new Vector3(0.5, 0.5, 0.56) },
  /** Brightness of plain dust and smoke against Manila's. */
  uDay: { value: new Vector3(1, 1, 1) },
};
const MANILA_AIR = Object.fromEntries(Object.entries(SMOKE_AIR).map(([k, u]) => [k, u.value.clone()])) as { [K in keyof typeof SMOKE_AIR]: (typeof SMOKE_AIR)[K]['value'] };

export function lightSmoke(look: Look): void {
  const rgb = (l: Look): { sun: Vector3; fill: Vector3; far: Vector3 } => {
    const v = (c: string, k: number): Vector3 => { const x = new Color(c); return new Vector3(x.r, x.g, x.b).multiplyScalar(k); };
    return { sun: v(l.sun.color, l.sun.power), fill: v(l.fill.sky, l.fill.power), far: v(l.air.far, 1) };
  };
  const [here, home] = [rgb(look), rgb(MANILA_LOOK)];
  const scale = (out: Vector3, base: Vector3, a: Vector3, b: Vector3, max: number): void => {
    out.set(...(['x', 'y', 'z'] as const).map((k) => Math.min(max, (base[k] * a[k]) / b[k])) as [number, number, number]);
  };
  scale(SMOKE_AIR.uSunlit.value, MANILA_AIR.uSunlit, here.sun.clone().add(here.fill), home.sun.clone().add(home.fill), 1.5);
  scale(SMOKE_AIR.uShaded.value, MANILA_AIR.uShaded, here.fill, home.fill, 0.75);
  const haze = new Vector3();
  const m = MANILA_AIR.uHaze;
  scale(haze, new Vector3(m.x, m.y, m.z), here.far, home.far, 0.9);
  SMOKE_AIR.uHaze.value.set(haze.x, haze.y, haze.z, (m.w * look.air.density) / MANILA_LOOK.air.density);
  SMOKE_AIR.uSunWay.value.set(...look.sun.direction).normalize();
  const mean = (a: Vector3, b: Vector3): number => (a.x + a.y + a.z + b.x + b.y + b.z);
  SMOKE_AIR.uDay.value.setScalar(Math.min(1.25, mean(SMOKE_AIR.uSunlit.value, SMOKE_AIR.uShaded.value) / mean(MANILA_AIR.uSunlit, MANILA_AIR.uShaded)));
}

interface Puff { at: Vector3; scale: number; age: number; seconds: number; flip: number }

class Flipbook {
  readonly mesh: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  private readonly puffs: Puff[] = [];
  private readonly place = new Float32Array(MAX_PER_BOOK * 4);
  private readonly play = new Float32Array(MAX_PER_BOOK * 4);
  private readonly attrs: InstancedBufferAttribute[];

  constructor(private readonly book: Book, maps: BookMaps | null) {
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
      transparent: true, depthWrite: false, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor, blendSrcAlpha: ZeroFactor, blendDstAlpha: OneMinusSrcAlphaFactor, uniforms: { map: { value: maps?.color ?? null }, light: { value: maps?.light ?? null }, ...SMOKE_AIR },
      vertexShader: /* glsl */ `
        attribute vec4 iPlace; attribute vec4 iPlay;
        uniform vec3 uSunWay;
        varying vec2 vCell; varying vec3 vPlay; varying vec3 vSun;
        void main() {
          // The sun as the picture sees it: right, up and towards the viewer.
          vSun = (viewMatrix * vec4(uSunWay, 0.0)).xyz * vec3(iPlay.y, 1.0, 1.0);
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
        uniform sampler2D map; uniform sampler2D light; uniform vec3 uSunlit; uniform vec3 uShaded;
        varying vec2 vCell; varying vec3 vPlay; varying vec3 vSun;
        ${SMOKE_HAZE}
        vec4 cell(sampler2D sheet, float i) {
          vec2 at = vec2(mod(i, ${f(book.columns)}), floor(i / ${f(book.columns)}));
          vec2 uv = clamp(vCell, 0.004, 0.996);
          return texture2D(sheet, vec2((at.x + uv.x) / ${f(book.columns)}, 1.0 - (at.y + 1.0 - uv.y) / ${f(book.rows)}));
        }
        void main() {
          float i = floor(vPlay.x);
          float next = min(i + 1.0, ${f(book.frames - 1)});
          vec4 a = cell(map, i); vec4 b = cell(map, next);
          float k = fract(vPlay.x);
          vec3 l = mix(cell(light, i).rgb, cell(light, next).rgb, k);
          // Blend premultiplied, or thin edges would darken.
          vec4 c = mix(vec4(a.rgb * a.a, a.a), vec4(b.rgb * b.a, b.a), k);
          vec3 col = c.rgb / max(c.a, 0.001);
          // Fire is where the simulation was hot and the render shows flame, not merely sunlit smoke.
          float fire = smoothstep(0.12, 0.55, col.r - col.b) * smoothstep(0.02, 0.16, l.b + 0.06);
          vec3 n = vec3(l.rg * 2.0 - 1.0, 0.0);
          n.z = sqrt(max(0.05, 1.0 - dot(n.xy, n.xy)));
          float sun = dot(normalize(n), normalize(vSun)) * 0.5 + 0.5;
          // Smoke is lit by the game's own sun: warm on its side, blue-grey on the other. Fire is bright enough to bloom.
          vec3 shade = mix(uShaded, uSunlit, sun * sun);
          col = mix(smokeHaze(col * shade, vPlay.z), col * col * vec3(6.5, 4.6, 3.4), fire);
          float edge = smoothstep(0.0, 0.05, vCell.x) * smoothstep(1.0, 0.95, vCell.x) * smoothstep(1.0, ${f(book.top)}, vCell.y) * smoothstep(0.0, ${f(book.ground > 0 ? 0.16 : 0.07)}, vCell.y - ${f(Math.max(0, book.ground - 0.05))});
          float alpha = c.a * vPlay.y * edge;
          if (alpha < 0.004) discard;
          gl_FragColor = vec4(col * alpha, alpha * mix(1.0, 0.75, fire));
        }`,
    }));
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 19;
    g.instanceCount = 0;
  }

  /** Pictures that arrive later than the game does. */
  open(maps: BookMaps): void {
    const u = this.mesh.material.uniforms as Record<'map' | 'light', { value: unknown }>;
    u.map.value = maps.color;
    u.light.value = maps.light;
  }

  get ready(): boolean { return !!(this.mesh.material.uniforms.map as { value: unknown }).value; }

  add(at: Vector3, scale: number, speed: number, flip = Math.random() < 0.5 ? -1 : 1): void {
    if (this.puffs.length >= MAX_PER_BOOK) this.puffs.shift();
    this.puffs.push({ at: at.clone(), scale, age: 0, seconds: this.book.seconds / speed, flip });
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
  private readonly books: Record<AnyBook, Flipbook>;
  private readonly rings: Ring[] = [];
  private ringNext = 0;
  private readonly scorches: InstancedMesh;
  private scorchNext = 0;
  /** Embers glowing in fresh craters, one per scorch mark. */
  private readonly embers: InstancedMesh;
  private readonly heat = new Float32Array(MAX_SCORCH);
  /** Wide burnt ground around wrecks. */
  private readonly burns: InstancedMesh;
  private burnNext = 0;

  constructor(private readonly physics: Physics) {
    const { fire, crater, scorch } = blastAssets();
    this.books = { grenade: new Flipbook(BOOKS.grenade, fire.grenade), vehicle: new Flipbook(BOOKS.vehicle, fire.vehicle), train: new Flipbook(BOOKS.train, fire.train), truck: new Flipbook(BOOKS.truck, null), genset: new Flipbook(BOOKS.genset, null) };
    const mark = new MeshStandardMaterial({ map: crater.map, normalMap: crater.normalMap, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, roughness: 0.95 });
    this.scorches = new InstancedMesh(new PlaneGeometry(1, 1), mark, MAX_SCORCH);
    this.scorches.renderOrder = 2;
    this.embers = new InstancedMesh(new PlaneGeometry(1, 1), new MeshBasicMaterial({
      map: crater.ember, transparent: true, depthWrite: false, blending: AdditiveBlending, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4,
    }), MAX_SCORCH);
    this.embers.renderOrder = 3;
    for (const t of [scorch.map, scorch.normalMap]) t.repeat.setScalar(BURN_TILES);
    const burnt = new MeshStandardMaterial({ map: scorch.map, normalMap: scorch.normalMap, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, roughness: 0.95 });
    // Fades out from the middle; soot in the picture decides how raggedly.
    burnt.userData.shaderPatch = (shader: WebGLProgramParametersWithUniforms): void => {
      shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
        float away = length(vMapUv / ${BURN_TILES.toFixed(2)} * 2.0 - 1.0);
        diffuseColor.a = 0.92 * (1.0 - smoothstep(0.35, 1.0, away + dot(diffuseColor.rgb, vec3(1.3)) - 0.12));`);
    };
    this.burns = new InstancedMesh(new PlaneGeometry(1, 1), burnt, MAX_SCORCH);
    this.burns.renderOrder = 1;
    for (const m of [this.scorches, this.embers, this.burns]) m.frustumCulled = false;
    this.scorches.receiveShadow = this.burns.receiveShadow = true;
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
    this.group.add(this.burns, this.scorches, this.embers, ...Object.values(this.books).map((b) => b.mesh));
    this.clear();
  }

  /** `flip` -1 mirrors the picture; left out, it is random. */
  fire(book: AnyBook, at: Vector3, scale: number, speed = 1, flip?: number): void {
    // Until its own pictures are there, the jeepney's fire at the same size will do.
    if (this.books[book].ready) this.books[book].add(at, scale, speed, flip);
    else this.books.vehicle.add(at, (scale * BOOKS[book].width) / BOOKS.vehicle.width, speed, flip);
  }

  lend(books: Record<StreetBook, BookMaps>): void {
    this.books.truck.open(books.truck);
    this.books.genset.open(books.genset);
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
  scorch(at: Vector3, size: number, reach = 2.5, burn = 0): void {
    const down = new Vector3(0, -1, 0);
    const from = at.clone();
    from.y += 0.4;
    const hit = this.physics.raycast(from, down, reach + 0.4, SOLID);
    if (!hit || hit.tag.type !== 'static' || hit.normal.y < 0.6) return;
    const q = new Quaternion().setFromUnitVectors(new Vector3(0, 0, 1), hit.normal);
    const fit = (want: number, spread: number): number => {
      let s = want;
      for (let tries = 0; tries < 4; tries++, s *= 0.6) if (this.flat(hit.point, q, s * spread)) return s;
      return 0;
    };
    const turned = (): Quaternion => q.clone().multiply(new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), rand(0, 6.28)));
    if (burn > 0) {
      const wide = fit(burn, 0.42);
      if (wide > 0) {
        this.burns.setMatrixAt(this.burnNext, new Matrix4().compose(hit.point.clone().addScaledVector(hit.normal, 0.006 + this.burnNext * 0.0003), turned(), new Vector3(wide, wide, 1)));
        this.burns.instanceMatrix.needsUpdate = true;
        this.burnNext = (this.burnNext + 1) % MAX_SCORCH;
      }
    }
    const s = fit(size, 0.36);
    if (s <= 0) return;
    const place = new Matrix4().compose(hit.point.clone().addScaledVector(hit.normal, 0.014 + this.scorchNext * 0.0006), turned(), new Vector3(s, s, 1));
    this.scorches.setMatrixAt(this.scorchNext, place);
    this.embers.setMatrixAt(this.scorchNext, place);
    this.heat[this.scorchNext] = 1;
    this.scorches.instanceMatrix.needsUpdate = this.embers.instanceMatrix.needsUpdate = true;
    this.scorchNext = (this.scorchNext + 1) % MAX_SCORCH;
  }

  /** Whether a square of this half size lies fully on the ground. */
  private flat(at: Vector3, turn: Quaternion, half: number): boolean {
    const corner = new Vector3();
    return [[-1, -1], [1, -1], [-1, 1], [1, 1]].every(([x, y]) => {
      corner.set((x as number) * half, (y as number) * half, 0.5).applyQuaternion(turn).add(at);
      const h = this.physics.raycast(corner, new Vector3(0, -1, 0), 0.7, SOLID);
      return !!h && h.tag.type === 'static' && h.distance > 0.3;
    });
  }

  update(dt: number, eye: Vector3): void {
    for (const b of Object.values(this.books)) b.update(dt, eye);
    let hot = false;
    for (let i = 0; i < MAX_SCORCH; i++) {
      const h = this.heat[i] as number;
      if (h <= 0) continue;
      hot = true;
      this.heat[i] = Math.max(0, h - dt / EMBER_SECONDS);
      // Red heat dies unevenly.
      const k = h * h * (0.85 + 0.15 * Math.sin(h * 130 + i));
      this.embers.setColorAt(i, new Color(7 * k, 2.2 * k * h, 0.5 * k * h));
    }
    this.embers.visible = hot;
    if (hot && this.embers.instanceColor) this.embers.instanceColor.needsUpdate = true;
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
    for (const b of Object.values(this.books)) b.clear();
    for (const r of this.rings) r.mesh.visible = false;
    const hidden = new Matrix4().makeScale(0, 0, 0);
    for (let i = 0; i < MAX_SCORCH; i++) for (const m of [this.scorches, this.embers, this.burns]) m.setMatrixAt(i, hidden);
    for (const m of [this.scorches, this.embers, this.burns]) m.instanceMatrix.needsUpdate = true;
    this.heat.fill(0);
  }
}
