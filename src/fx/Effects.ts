import RAPIER from '@dimforge/rapier3d-compat';
import {
  AddEquation, Box3, type BufferGeometry, CanvasTexture, Color, CustomBlending, DynamicDrawUsage, Group, InstancedBufferAttribute, InstancedBufferGeometry, InstancedMesh, type Material, Matrix4,
  MeshStandardMaterial, type Object3D, OneFactor, OneMinusSrcAlphaFactor, PlaneGeometry, PointLight, Quaternion, SRGBColorSpace, ShaderMaterial, Mesh, Vector3, ZeroFactor,
} from 'three';
import type { SurfaceKind } from '../core/EventBus';
import { Layer, type Physics, groups } from '../core/Physics';
import { clamp, lerp, mulberry32, rand } from '../core/math';
import type { AtmospherePass } from '../world/AtmospherePass';
import type { WeaponId } from '../weapons/WeaponDefs';
import { type GrenadeKind } from './BlastAssets';
import { Blasts, SMOKE_HAZE } from './Blasts';
import { WeaponModelFactory } from '../weapons/WeaponModelFactory';

const MAX_PARTICLES = 1600;
const MAX_DECALS = 160;
const MAX_CASINGS = 28;
const MAX_MAGAZINES = 5;
const FORWARD = new Vector3(0, 0, 1);
const UP = new Vector3(0, 1, 0);
const ZERO = new Vector3();

interface ParticleSpec {
  pos: Vector3;
  vel: Vector3;
  color: Color;
  size: number;
  grow?: number;
  life: number;
  gravity?: number;
  drag?: number;
  /** 0 = alpha blended smoke, 1 = additive glow. */
  glow?: number;
  /** Streak length in seconds of travel. */
  stretch?: number;
  alpha?: number;
}

/** One draw call for every spark, puff, shard and droplet: camera-facing instanced quads, optionally velocity-stretched. */
class Particles {
  readonly mesh: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  cap = MAX_PARTICLES;
  private readonly pos = new Float32Array(MAX_PARTICLES * 3);
  private readonly vel = new Float32Array(MAX_PARTICLES * 3);
  private readonly col = new Float32Array(MAX_PARTICLES * 4);
  /** size, stretch, glow, seed */
  private readonly misc = new Float32Array(MAX_PARTICLES * 4);
  /** life, maxLife, gravity, drag, grow, alpha */
  private readonly sim = new Float32Array(MAX_PARTICLES * 6);
  private count = 0;
  private readonly attrs: InstancedBufferAttribute[];

  constructor() {
    const g = new InstancedBufferGeometry();
    const quad = new PlaneGeometry(1, 1);
    g.index = quad.index;
    g.setAttribute('position', quad.getAttribute('position'));
    g.setAttribute('uv', quad.getAttribute('uv'));
    const attr = (name: string, data: Float32Array, n: number): InstancedBufferAttribute => {
      const a = new InstancedBufferAttribute(data, n);
      a.setUsage(DynamicDrawUsage);
      g.setAttribute(name, a);
      return a;
    };
    this.attrs = [attr('iPos', this.pos, 3), attr('iVel', this.vel, 3), attr('iCol', this.col, 4), attr('iMisc', this.misc, 4)];
    const mat = new ShaderMaterial({
      transparent: true, depthWrite: false, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor,
      blendSrcAlpha: ZeroFactor, blendDstAlpha: OneMinusSrcAlphaFactor,
      vertexShader: /* glsl */ `
        attribute vec3 iPos; attribute vec3 iVel; attribute vec4 iCol; attribute vec4 iMisc;
        varying vec2 vUv; varying vec4 vCol; varying vec3 vMisc;
        void main() {
          vUv = uv; vCol = iCol; vMisc = vec3(iMisc.zw, distance(cameraPosition, iPos));
          vec4 c = viewMatrix * vec4(iPos, 1.0);
          vec3 v = (viewMatrix * vec4(iVel, 0.0)).xyz * iMisc.y;
          float len = length(v.xy);
          vec2 axis = len > 1e-4 ? v.xy / len : vec2(cos(iMisc.w * 6.28), sin(iMisc.w * 6.28));
          vec2 side = vec2(-axis.y, axis.x);
          c.xy += axis * position.x * (iMisc.x + len) + side * position.y * iMisc.x;
          gl_Position = projectionMatrix * c;
        }`,
      fragmentShader: /* glsl */ `
        varying vec2 vUv; varying vec4 vCol; varying vec3 vMisc;
        ${SMOKE_HAZE}
        float h(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1)) + vMisc.y * 57.0) * 43758.5); }
        float n(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
        void main() {
          vec2 c = (vUv - 0.5) * 2.0;
          float r = length(c);
          if (r > 1.0) discard;
          float soft = 1.0 - r;
          float puff = smoothstep(0.0, 0.75, soft * (0.45 + 0.9 * n(vUv * 4.0) * (0.6 + 0.6 * n(vUv * 9.0))));
          float a = mix(puff, soft * soft * 1.5, vMisc.x) * vCol.a;
          gl_FragColor = vec4(mix(smokeHaze(vCol.rgb, vMisc.z), vCol.rgb, vMisc.x) * a, a * (1.0 - vMisc.x));
        }`,
    });
    this.mesh = new Mesh(g, mat);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 20;
  }

  add(s: ParticleSpec): void {
    if (this.count >= this.cap) return;
    const i = this.count++;
    s.pos.toArray(this.pos, i * 3);
    s.vel.toArray(this.vel, i * 3);
    this.col[i * 4] = s.color.r;
    this.col[i * 4 + 1] = s.color.g;
    this.col[i * 4 + 2] = s.color.b;
    this.col[i * 4 + 3] = s.alpha ?? 1;
    this.misc[i * 4] = s.size;
    this.misc[i * 4 + 1] = s.stretch ?? 0;
    this.misc[i * 4 + 2] = s.glow ?? 0;
    this.misc[i * 4 + 3] = Math.random();
    this.sim.set([s.life, s.life, s.gravity ?? 0, s.drag ?? 0, s.grow ?? 0, s.alpha ?? 1], i * 6);
  }

  update(dt: number): void {
    const { pos, vel, col, misc, sim } = this;
    let i = 0;
    while (i < this.count) {
      const s = i * 6;
      const life = (sim[s] as number) - dt;
      if (life <= 0) {
        // Swap-remove keeps live particles packed at the front.
        const last = --this.count;
        if (last !== i) {
          pos.copyWithin(i * 3, last * 3, last * 3 + 3);
          vel.copyWithin(i * 3, last * 3, last * 3 + 3);
          col.copyWithin(i * 4, last * 4, last * 4 + 4);
          misc.copyWithin(i * 4, last * 4, last * 4 + 4);
          sim.copyWithin(s, last * 6, last * 6 + 6);
        }
        continue;
      }
      sim[s] = life;
      const p = i * 3;
      const drag = Math.exp(-(sim[s + 3] as number) * dt);
      vel[p] = (vel[p] as number) * drag;
      vel[p + 1] = (vel[p + 1] as number) * drag - (sim[s + 2] as number) * dt;
      vel[p + 2] = (vel[p + 2] as number) * drag;
      pos[p] = (pos[p] as number) + (vel[p] as number) * dt;
      pos[p + 1] = (pos[p + 1] as number) + (vel[p + 1] as number) * dt;
      pos[p + 2] = (pos[p + 2] as number) + (vel[p + 2] as number) * dt;
      misc[i * 4] = (misc[i * 4] as number) + (sim[s + 4] as number) * dt;
      const t = life / (sim[s + 1] as number);
      col[i * 4 + 3] = (sim[s + 5] as number) * Math.min(1, t * 1.6);
      i++;
    }
    this.mesh.geometry.instanceCount = this.count;
    for (const a of this.attrs) a.needsUpdate = true;
  }

  clear(): void {
    this.count = 0;
  }
}

interface Casing {
  body: RAPIER.RigidBody | null;
  life: number;
  bounced: boolean;
}

interface DroppedMagazine {
  group: Group;
  body: RAPIER.RigidBody;
  life: number;
  age: number;
  /** Size on the first frame. The gun is drawn with a longer lens than the world, so the magazine starts larger and settles. */
  from: number;
  fall: number;
  hits: number;
}

interface Flash {
  light: PointLight;
  life: number;
  max: number;
  peak: number;
  fog: number;
}

const C = {
  spark: new Color(6, 3, 1), hot: new Color(9, 6, 2.5), dust: new Color(0.42, 0.38, 0.34), dark: new Color(0.2, 0.19, 0.19), glass: new Color(1.3, 1.9, 1.9),
  wood: new Color(0.42, 0.29, 0.16), blood: new Color(0.5, 0.02, 0.02), energy: new Color(0.6, 3.6, 5), steam: new Color(0.75, 0.74, 0.76), fire: new Color(7, 2.4, 0.5),
  water: new Color(0.65, 0.7, 0.78), soot: new Color(0.055, 0.047, 0.042), dirt: new Color(0.3, 0.26, 0.22), flame: new Color(5.5, 1.7, 0.32), white: new Color(14, 13, 11), screen: new Color(0.46, 0.17, 0.06),
};

export type BlastKind = 'lpg' | 'grenade' | 'tricycle' | 'jeepney' | 'train';

interface BlastLook {
  book: 'grenade' | 'vehicle';
  scale: number;
  speed: number;
  /** Height of the blast point above the ground it burns, metres. */
  lift: number;
  color: string;
  light: number;
  /** Seconds the light lasts. */
  glow: number;
  fog: number;
  scorch: number;
  /** Width of the burnt ground around it. */
  burn: number;
  sparks: number;
  dust: number;
}

const BLASTS: Record<BlastKind, BlastLook> = {
  lpg: { book: 'vehicle', scale: 0.42, speed: 1.5, lift: 0.4, color: '#ff8a34', light: 420, glow: 0.5, fog: 40, scorch: 3.4, burn: 0, sparks: 34, dust: 12 },
  grenade: { book: 'grenade', scale: 1.5, speed: 1, lift: 0.1, color: '#ffb468', light: 380, glow: 0.2, fog: 34, scorch: 3, burn: 0, sparks: 44, dust: 22 },
  tricycle: { book: 'vehicle', scale: 0.55, speed: 1.3, lift: 0.9, color: '#ff8a34', light: 620, glow: 0.6, fog: 46, scorch: 4.4, burn: 6, sparks: 44, dust: 16 },
  jeepney: { book: 'vehicle', scale: 0.95, speed: 1, lift: 0.9, color: '#ff7a28', light: 1500, glow: 0.95, fog: 90, scorch: 7.5, burn: 13, sparks: 80, dust: 26 },
  train: { book: 'vehicle', scale: 0.92, speed: 1.05, lift: 0.9, color: '#ff7a28', light: 1400, glow: 0.8, fog: 80, scorch: 6, burn: 9, sparks: 60, dust: 16 },
};

/** Which car a train blast belongs to: its middle, and the way its blasts run. */
export interface CarBlast { first: boolean; middle: Vector3; along: Vector3 }

export class Effects {
  readonly group = new Group();
  private readonly particles = new Particles();
  private readonly decals: InstancedMesh;
  private decalNext = 0;
  private readonly casingMesh: InstancedMesh;
  private readonly casings: Casing[] = Array.from({ length: MAX_CASINGS }, () => ({ body: null, life: 0, bounced: false }));
  private casingNext = 0;
  private readonly flashes: Flash[] = [];
  private readonly blasts: Blasts;
  private sideOn = false;
  private readonly eye = new Vector3();
  onCasingBounce: ((at: Vector3) => void) | null = null;
  onMagazineHit: ((at: Vector3, speed: number, id: WeaponId) => void) | null = null;
  /** World materials have to be registered with the shadow cascades. */
  registerMaterial: ((m: Material) => void) | null = null;
  private readonly magazineModels = new Map<WeaponId, { group: Group; half: Vector3 }>();
  private readonly magazines: (DroppedMagazine & { id: WeaponId })[] = [];

  constructor(private readonly physics: Physics) {
    this.blasts = new Blasts(physics);
    this.group.add(this.blasts.group, this.particles.mesh);
    const decalMat = new MeshStandardMaterial({
      map: bulletHoleTexture(), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4, roughness: 0.9,
    });
    this.decals = new InstancedMesh(new PlaneGeometry(1, 1), decalMat, MAX_DECALS);
    this.decals.frustumCulled = false;
    this.decals.receiveShadow = true;
    this.casingMesh = new InstancedMesh(WeaponModelFactory.casing(), new MeshStandardMaterial({ color: '#d9a441', metalness: 1, roughness: 0.28 }), MAX_CASINGS);
    this.casingMesh.frustumCulled = false;
    const hidden = new Matrix4().makeScale(0, 0, 0);
    for (let i = 0; i < MAX_DECALS; i++) this.decals.setMatrixAt(i, hidden);
    for (let i = 0; i < MAX_CASINGS; i++) this.casingMesh.setMatrixAt(i, hidden);
    this.group.add(this.decals, this.casingMesh);
    for (let i = 0; i < 3; i++) {
      const light = new PointLight('#ffb060', 0, 18, 2);
      this.group.add(light);
      this.flashes.push({ light, life: 0, max: 1, peak: 0, fog: 0 });
    }
  }

  /** Where the camera is, for sorting. */
  lookFrom(eye: Vector3): void { this.eye.copy(eye); }

  setParticleCap(n: number): void {
    this.particles.cap = Math.min(n, MAX_PARTICLES);
  }

  /** World-space light flash that also lights the volumetric fog. */
  flash(at: Vector3, color: string, intensity: number, life: number, fog = 1, range = 18): void {
    const f = this.flashes.reduce((a, b) => (b.life < a.life ? b : a));
    f.light.position.copy(at);
    f.light.color.set(color);
    f.light.distance = range;
    f.peak = intensity;
    f.life = f.max = life;
    f.fog = fog;
  }

  muzzle(at: Vector3, dir: Vector3, scale: number, color = '#ffb060'): void {
    this.flash(at, color, 60 * scale, 0.07, 9 * scale);
    for (let i = 0; i < 3; i++) {
      this.particles.add({
        pos: at.clone(), vel: dir.clone().multiplyScalar(rand(1, 4)).add(new Vector3(rand(-0.4, 0.4), rand(0.2, 0.9), rand(-0.4, 0.4))),
        color: C.steam, size: 0.06 * scale, grow: 0.9, life: rand(0.25, 0.5), drag: 4, alpha: 0.12,
      });
    }
  }

  /** Impact response differs by surface: sparks, dust and scar, spall, or splinters. */
  impact(at: Vector3, normal: Vector3, surface: SurfaceKind, power = 1): void {
    const out = (spread: number, speed: number): Vector3 =>
      normal.clone().multiplyScalar(speed).add(new Vector3(rand(-1, 1), rand(-1, 1), rand(-1, 1)).multiplyScalar(speed * spread));
    const P = this.particles;
    if (surface === 'metal') {
      for (let i = 0; i < 12 * power; i++) P.add({ pos: at.clone(), vel: out(0.9, rand(3, 11)), color: C.spark, size: 0.02, life: rand(0.15, 0.55), gravity: 14, glow: 1, stretch: 0.03 });
      P.add({ pos: at.clone(), vel: new Vector3(), color: C.hot, size: 0.24, life: 0.06, glow: 1 });
    } else if (surface === 'glass') {
      for (let i = 0; i < 14 * power; i++) P.add({ pos: at.clone(), vel: out(0.8, rand(1.5, 6)), color: C.glass, size: rand(0.012, 0.035), life: rand(0.4, 0.9), gravity: 15, glow: 0.6, stretch: 0.012 });
    } else if (surface === 'wood') {
      for (let i = 0; i < 9 * power; i++) P.add({ pos: at.clone(), vel: out(0.7, rand(1.5, 5)), color: C.wood, size: rand(0.02, 0.05), life: rand(0.4, 0.8), gravity: 13, stretch: 0.02 });
      P.add({ pos: at.clone(), vel: out(0.3, 0.8), color: C.wood, size: 0.16, grow: 0.7, life: 0.5, drag: 3, alpha: 0.4 });
    } else {
      const wet = surface === 'asphalt';
      for (let i = 0; i < 4 * power; i++) P.add({ pos: at.clone(), vel: out(0.45, rand(0.8, 2.6)), color: wet ? C.dark : C.dust, size: 0.12, grow: 1.2, life: rand(0.45, 0.95), drag: 3.2, gravity: -0.3, alpha: 0.5 });
      for (let i = 0; i < 7 * power; i++) P.add({ pos: at.clone(), vel: out(0.8, rand(2, 6)), color: wet ? C.water : C.dust, size: rand(0.015, 0.035), life: rand(0.3, 0.7), gravity: 16, stretch: 0.02 });
      for (let i = 0; i < 2; i++) P.add({ pos: at.clone(), vel: out(1, rand(3, 8)), color: C.spark, size: 0.014, life: 0.18, gravity: 12, glow: 1, stretch: 0.03 });
    }
    if (surface !== 'glass') this.decal(at, normal, surface === 'metal' ? 0.09 * power : 0.17 * power);
  }

  hitBurst(at: Vector3, dir: Vector3, head: boolean): void {
    const n = head ? 18 : 9;
    for (let i = 0; i < n; i++) {
      this.particles.add({
        pos: at.clone(), vel: dir.clone().multiplyScalar(rand(-2, 5)).add(new Vector3(rand(-2.5, 2.5), rand(-0.5, 3), rand(-2.5, 2.5))),
        color: i % 3 ? C.blood : C.energy, size: i % 3 ? rand(0.05, 0.12) : 0.03, grow: i % 3 ? 0.25 : 0, life: rand(0.25, 0.6), gravity: 9, glow: i % 3 ? 0 : 1, stretch: 0.025, alpha: 0.9,
      });
    }
  }

  steam(at: Vector3, dir: Vector3, amount: number): void {
    for (let i = 0; i < amount; i++) {
      this.particles.add({
        pos: at.clone().add(new Vector3(rand(-0.15, 0.15), rand(-0.1, 0.1), rand(-0.15, 0.15))),
        vel: dir.clone().multiplyScalar(rand(2, 9)).add(new Vector3(rand(-1, 1), rand(-0.6, 1), rand(-1, 1))),
        color: C.steam, size: rand(0.1, 0.24), grow: rand(1.4, 2.8), life: rand(0.35, 0.95), drag: 4, gravity: -1, alpha: 0.32,
      });
    }
  }

  jet(at: Vector3, dir: Vector3): void {
    this.particles.add({ pos: at.clone(), vel: dir.clone().multiplyScalar(rand(4, 8)), color: C.fire, size: 0.13, grow: -0.25, life: rand(0.1, 0.22), glow: 1, stretch: 0.03, alpha: 0.7 });
    if (Math.random() < 0.3) this.particles.add({ pos: at.clone(), vel: dir.clone().multiplyScalar(3), color: C.dark, size: 0.14, grow: 0.9, life: 0.55, drag: 2, alpha: 0.25 });
  }

  /** Fire, light, sparks, dust, a pressure ring and a burn on the ground. `kind` sets the character. */
  explosion(at: Vector3, radius: number, kind: BlastKind = 'lpg', car?: CarBlast): void {
    const B = BLASTS[kind];
    const P = this.particles;
    const ground = at.clone();
    ground.y -= B.lift;
    this.flash(at, B.color, B.light, B.glow, B.fog, radius * 3.4);
    if (kind !== 'train') this.blasts.fire(B.book, ground, B.scale * rand(0.94, 1.08), B.speed);
    else if (!car) this.blasts.fire(B.book, ground, B.scale * rand(0.94, 1.08), B.speed);
    else this.trainFire(ground, car);
    this.blasts.ring(ground.clone().setY(ground.y + 0.12), radius * 1.15, 0.34);
    this.blasts.scorch(at, B.scorch, B.lift + 1.2, B.burn);
    for (let i = 0; i < B.sparks; i++) {
      const d = new Vector3(rand(-1, 1), rand(-0.1, 1.1), rand(-1, 1)).normalize();
      P.add({ pos: at.clone(), vel: d.multiplyScalar(rand(9, 30)), color: C.spark, size: rand(0.025, 0.055), life: rand(0.4, 1.5), gravity: 15, drag: 0.4, glow: 1, stretch: 0.028 });
    }
    for (let i = 0; i < B.dust; i++) {
      // A skirt of dust races out along the ground.
      const a = (i / B.dust) * 6.283 + rand(-0.2, 0.2);
      const v = rand(0.6, 1.3) * radius;
      P.add({
        pos: ground.clone().add(new Vector3(Math.cos(a) * 0.5, rand(0.1, 0.4), Math.sin(a) * 0.5)), vel: new Vector3(Math.cos(a) * v, rand(0.3, 1.6), Math.sin(a) * v),
        color: C.dirt, size: rand(0.4, 0.8), grow: rand(1, 2), life: rand(0.7, 1.5), drag: 2.6, gravity: -0.15, alpha: 0.28,
      });
    }
    for (let i = 0; i < B.dust * 0.8; i++) {
      const d = new Vector3(rand(-1, 1), rand(0.4, 1.4), rand(-1, 1)).normalize();
      P.add({ pos: ground.clone(), vel: d.multiplyScalar(rand(5, 15)), color: C.dark, size: rand(0.03, 0.1), life: rand(0.8, 1.7), gravity: 16, stretch: 0.014 });
    }
  }

  /** Seen from its side, a train car has its own picture of all three blasts. From its ends that would face the wrong way, so each blast gets its own cloud. */
  private trainFire(ground: Vector3, car: CarBlast): void {
    if (car.first) {
      const to = this.eye.clone().sub(car.middle).setY(0).normalize();
      this.sideOn = Math.abs(to.dot(car.along)) < 0.8;
      if (this.sideOn) {
        // The picture runs from the first blast on the left to the last on the right.
        const right = new Vector3(to.z, 0, -to.x);
        this.blasts.fire('train', car.middle.clone().setY(ground.y), 1, 1, right.dot(car.along) > 0 ? 1 : -1);
      }
    }
    if (!this.sideOn) this.blasts.fire('vehicle', ground, 0.92 * rand(0.94, 1.08), 1.05);
  }

  /** One lick of a fire that keeps burning. `heat` 0 gives smoke only. */
  burn(at: Vector3, size: number, heat: number): void {
    if (heat > 0.05 && Math.random() < 0.35 + heat * 0.65) {
      this.particles.add({
        pos: at.clone(), vel: new Vector3(rand(-0.4, 0.4), rand(1.4, 3.2), rand(-0.4, 0.4)), color: C.flame, size: rand(1, 2.1) * size * (0.5 + heat * 0.5), grow: -1, life: rand(0.45, 0.9),
        drag: 0.6, glow: 0.92, stretch: 0.09, alpha: 0.5,
      });
    }
    if (Math.random() < 0.75) {
      this.particles.add({
        pos: at.clone().add(new Vector3(rand(-0.3, 0.3), 0.6, rand(-0.3, 0.3))), vel: new Vector3(rand(-0.2, 0.7), rand(1.8, 3.2), rand(-0.2, 0.5)), color: C.soot, size: rand(0.8, 1.5) * size,
        grow: rand(0.8, 1.3), life: rand(3, 5.5), drag: 0.18, alpha: 0.45 + heat * 0.35,
      });
    }
  }

  /** The bright crack of a flash grenade. */
  flashbang(at: Vector3): void {
    this.flash(at, '#fff3d8', 900, 0.24, 60, 46);
    this.particles.add({ pos: at.clone(), vel: new Vector3(), color: C.white, size: 2.6, grow: 14, life: 0.09, glow: 1 });
    for (let i = 0; i < 30; i++) {
      const d = new Vector3(rand(-1, 1), rand(-0.3, 1), rand(-1, 1)).normalize();
      this.particles.add({ pos: at.clone(), vel: d.multiplyScalar(rand(6, 22)), color: C.white, size: 0.025, life: rand(0.12, 0.4), gravity: 9, drag: 1.5, glow: 1, stretch: 0.02 });
      if (i % 4 === 0) this.particles.add({ pos: at.clone(), vel: d.multiplyScalar(0.12), color: C.steam, size: 0.5, grow: 1.4, life: rand(0.8, 1.6), drag: 2, gravity: -0.4, alpha: 0.3 });
    }
  }

  /** One puff of the wall a smoke grenade builds. */
  smokeScreen(at: Vector3, radius: number, age: number): void {
    const a = rand(0, 6.283);
    const r = Math.sqrt(Math.random()) * radius * 0.85;
    // Taller in the middle, and every puff catches the light differently.
    const top = 0.5 + (0.6 + radius * 0.55) * Math.sqrt(Math.max(0, 1 - (r / Math.max(radius, 0.1)) ** 2));
    const shade = rand(0.5, 1.25);
    this.particles.add({
      pos: at.clone().add(new Vector3(Math.cos(a) * r, rand(0.4, top), Math.sin(a) * r)), vel: new Vector3(Math.cos(a) * 0.8, rand(0.1, 0.5), Math.sin(a) * 0.8),
      color: C.screen.clone().multiplyScalar(shade), size: 0.6 + radius * rand(0.28, 0.55), grow: rand(0.3, 0.6), life: rand(3, 4.4), drag: 0.9, alpha: 0.7,
    });
    if (age < 9) this.particles.add({ pos: at.clone(), vel: new Vector3(rand(-1.4, 1.4), rand(2.5, 5), rand(-1.4, 1.4)), color: C.screen, size: 0.12, grow: 1.9, life: 0.8, drag: 2.2, alpha: 0.6 });
  }

  trail(at: Vector3, kind: GrenadeKind): void {
    this.particles.add({ pos: at.clone(), vel: new Vector3(), color: kind === 'sabog' ? C.dust : C.steam, size: 0.05, grow: 0.22, life: 0.45, alpha: 0.28 });
  }

  crumble(at: Vector3, surface: SurfaceKind): void {
    const c = surface === 'wood' ? C.wood : surface === 'glass' ? C.glass : C.dust;
    for (let i = 0; i < 10; i++) {
      this.particles.add({
        pos: at.clone().add(new Vector3(rand(-1, 1), rand(0, 1), rand(-1, 1))), vel: new Vector3(rand(-1.6, 1.6), rand(0, 2), rand(-1.6, 1.6)), color: c,
        size: surface === 'glass' ? 0.03 : rand(0.3, 0.6), grow: surface === 'glass' ? 0 : 1, life: rand(0.6, 1.5), drag: 2, gravity: surface === 'glass' ? 10 : 0,
        alpha: surface === 'glass' ? 1 : 0.4, glow: surface === 'glass' ? 0.6 : 0,
      });
    }
  }

  pickupBurst(at: Vector3, color: string): void {
    const c = new Color(color).multiplyScalar(4);
    for (let i = 0; i < 16; i++) {
      const a = (i / 16) * Math.PI * 2;
      this.particles.add({ pos: at.clone(), vel: new Vector3(Math.cos(a) * 3, rand(1, 4), Math.sin(a) * 3), color: c, size: 0.05, life: 0.5, gravity: 6, glow: 1, stretch: 0.03 });
    }
  }

  ejectCasing(at: Vector3, right: Vector3, up: Vector3, inherit: Vector3, scale: number): void {
    const i = this.casingNext;
    this.casingNext = (i + 1) % MAX_CASINGS;
    const c = this.casings[i] as Casing;
    if (c.body) this.physics.world.removeRigidBody(c.body);
    const v = inherit.clone().addScaledVector(right, rand(1.8, 3)).addScaledVector(up, rand(1.4, 2.4));
    c.body = this.physics.world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic().setTranslation(at.x, at.y, at.z).setLinvel(v.x, v.y, v.z)
        .setAngvel({ x: rand(-30, 30), y: rand(-30, 30), z: rand(-30, 30) }).setGravityScale(0.8),
    );
    this.physics.world.createCollider(
      RAPIER.ColliderDesc.cuboid(0.008, 0.024, 0.008).setRestitution(0.45).setFriction(0.5).setMass(0.02).setCollisionGroups(groups(Layer.DEBRIS, Layer.STATIC | Layer.PROP)),
      c.body,
    );
    c.body.userData = scale;
    c.life = 4;
    c.bounced = false;
  }

  /** Copies a gun's magazine for use in the world, without its cartridges and centred on the hand's grip. */
  prepareMagazine(id: WeaponId, source: Group, rounds: Object3D | null, grip: Vector3): void {
    if (this.magazineModels.has(id)) return;
    const group = new Group();
    for (const c of source.children) {
      if (c === rounds || !(c instanceof Mesh)) continue;
      const mat = (c.material as Material).clone();
      this.registerMaterial?.(mat);
      const mesh = new Mesh(c.geometry as BufferGeometry, mat);
      mesh.position.copy(grip).negate();
      mesh.castShadow = true;
      group.add(mesh);
    }
    const half = new Box3().setFromObject(group).getSize(new Vector3()).multiplyScalar(0.5);
    this.magazineModels.set(id, { group, half });
  }

  dropMagazine(id: WeaponId, at: Vector3, rotation: Quaternion, velocity: Vector3, spin: Vector3, from: number): void {
    const model = this.magazineModels.get(id);
    if (!model) return;
    if (this.magazines.length >= MAX_MAGAZINES) this.removeMagazine(0);
    const { world } = this.physics;
    const body = world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic().setTranslation(at.x, at.y, at.z).setRotation(rotation).setLinvel(velocity.x, velocity.y, velocity.z).setAngvel(spin)
        .setAngularDamping(0.6).setCcdEnabled(true),
    );
    const h = model.half;
    world.createCollider(
      RAPIER.ColliderDesc.cuboid(h.x, h.y * 0.92, h.z * 0.8).setRestitution(0.28).setFriction(0.75).setMass(0.12).setCollisionGroups(groups(Layer.DEBRIS, Layer.STATIC | Layer.PROP)), body,
    );
    const group = model.group.clone();
    group.position.copy(at);
    group.quaternion.copy(rotation);
    group.scale.setScalar(from);
    this.group.add(group);
    this.magazines.push({ id, group, body, life: 14, age: 0, from, fall: 0, hits: 0 });
  }

  private removeMagazine(i: number): void {
    const [m] = this.magazines.splice(i, 1);
    if (!m) return;
    this.physics.world.removeRigidBody(m.body);
    this.group.remove(m.group);
  }

  private updateMagazines(dt: number): void {
    for (let i = this.magazines.length - 1; i >= 0; i--) {
      const m = this.magazines[i]!;
      m.life -= dt;
      m.age += dt;
      const t = m.body.translation();
      if (m.life <= 0 || t.y < -5) { this.removeMagazine(i); continue; }
      m.group.position.set(t.x, t.y, t.z);
      m.group.quaternion.copy(m.body.rotation());
      m.group.scale.setScalar(lerp(m.from, 1, clamp(m.age / 0.4, 0, 1)) * Math.min(1, m.life * 2));
      const v = m.body.linvel();
      // A sudden loss of falling speed is an impact.
      if (m.fall < -1 && v.y > m.fall * 0.5 && m.hits < 3) {
        m.hits++;
        this.onMagazineHit?.(m.group.position, -m.fall, m.id);
        if (m.hits === 1) this.gunDust(m.group.position, UP, ZERO, 6, 2.2);
      }
      m.fall = v.y;
    }
  }

  /** Thin powder smoke curling out of an open action. */
  chamberSmoke(at: Vector3, right: Vector3, up: Vector3, inherit: Vector3, amount: number): void {
    for (let i = 0; i < 7; i++) {
      const v = inherit.clone().multiplyScalar(0.9).addScaledVector(right, rand(0.05, 0.4)).addScaledVector(up, rand(0.2, 0.65));
      this.particles.add({
        pos: at.clone().addScaledVector(up, rand(0, 0.02)), vel: v, color: C.steam, size: rand(0.02, 0.04) * amount, grow: rand(0.12, 0.24), life: rand(0.45, 1.1), gravity: -0.25, drag: 1.6,
        alpha: rand(0.07, 0.15),
      });
    }
  }

  /** Grit knocked loose when metal seats against metal. */
  gunDust(at: Vector3, dir: Vector3, inherit: Vector3, n: number, spread = 1): void {
    for (let i = 0; i < n; i++) {
      const v = inherit.clone().addScaledVector(dir, rand(0.15, 0.6)).add(new Vector3(rand(-0.35, 0.35), rand(-0.1, 0.3), rand(-0.35, 0.35)).multiplyScalar(spread));
      this.particles.add({ pos: at.clone(), vel: v, color: C.dust, size: rand(0.008, 0.02) * spread, grow: 0.1 * spread, life: rand(0.2, 0.5), drag: 3, gravity: 0.6, alpha: 0.22 });
    }
  }

  /** A few short glints as the bolt slams home. */
  actionGlint(at: Vector3, right: Vector3, up: Vector3, inherit: Vector3): void {
    for (let i = 0; i < 4; i++) {
      const v = inherit.clone().addScaledVector(right, rand(0.6, 1.8)).addScaledVector(up, rand(0.2, 1.3));
      this.particles.add({ pos: at.clone(), vel: v, color: C.spark, size: 0.006, life: rand(0.08, 0.18), gravity: 7, glow: 1, stretch: 0.018 });
    }
  }

  update(dt: number, atmosphere: AtmospherePass): void {
    this.particles.update(dt);
    this.blasts.update(dt, this.eye);
    this.updateMagazines(dt);
    this.flashes.forEach((f, i) => {
      f.life = Math.max(0, f.life - dt);
      const k = f.life / f.max;
      f.light.intensity = f.peak * k * k;
      const slot = atmosphere.lights[i];
      if (slot) {
        slot.position.copy(f.light.position);
        slot.color.copy(f.light.color);
        slot.intensity = f.fog * k * k;
      }
    });
    const m = new Matrix4();
    const p = new Vector3();
    const q = new Quaternion();
    this.casings.forEach((c, i) => {
      if (!c.body) return;
      c.life -= dt;
      const t = c.body.translation();
      if (c.life <= 0 || t.y < -5) {
        this.physics.world.removeRigidBody(c.body);
        c.body = null;
        this.casingMesh.setMatrixAt(i, m.makeScale(0, 0, 0));
        return;
      }
      if (!c.bounced && c.life < 3.9 && c.body.linvel().y > 0) {
        c.bounced = true;
        this.onCasingBounce?.(p.set(t.x, t.y, t.z));
      }
      const r = c.body.rotation();
      const s = (c.body.userData as number) * Math.min(1, c.life * 3);
      this.casingMesh.setMatrixAt(i, m.compose(p.set(t.x, t.y, t.z), q.set(r.x, r.y, r.z, r.w), new Vector3(s, s, s)));
    });
    this.casingMesh.instanceMatrix.needsUpdate = true;
  }

  clear(): void {
    this.particles.clear();
    this.blasts.clear();
    while (this.magazines.length) this.removeMagazine(0);
    const hidden = new Matrix4().makeScale(0, 0, 0);
    for (let i = 0; i < MAX_DECALS; i++) this.decals.setMatrixAt(i, hidden);
    this.decals.instanceMatrix.needsUpdate = true;
  }

  private decal(at: Vector3, normal: Vector3, size: number): void {
    const q = new Quaternion().setFromUnitVectors(FORWARD, normal).multiply(new Quaternion().setFromAxisAngle(FORWARD, rand(0, 6.28)));
    const s = clamp(size * rand(0.8, 1.25), 0.05, 0.6);
    this.decals.setMatrixAt(this.decalNext, new Matrix4().compose(at.clone().addScaledVector(normal, 0.006), q, new Vector3(s, s, s)));
    this.decalNext = (this.decalNext + 1) % MAX_DECALS;
    this.decals.instanceMatrix.needsUpdate = true;
  }
}

function bulletHoleTexture(): CanvasTexture {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d') as CanvasRenderingContext2D;
  const r = mulberry32(6);
  const grad = g.createRadialGradient(64, 64, 4, 64, 64, 60);
  grad.addColorStop(0, 'rgba(8,7,6,1)');
  grad.addColorStop(0.18, 'rgba(20,18,16,.95)');
  grad.addColorStop(0.3, 'rgba(150,142,130,.75)');
  grad.addColorStop(0.55, 'rgba(120,112,102,.3)');
  grad.addColorStop(1, 'rgba(120,112,102,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  g.strokeStyle = 'rgba(15,13,12,.7)';
  for (let i = 0; i < 9; i++) {
    let a = r() * 6.28;
    let x = 64;
    let y = 64;
    g.lineWidth = 1 + r() * 1.4;
    g.beginPath();
    g.moveTo(x, y);
    for (let k = 0; k < 4; k++) {
      a += (r() - 0.5) * 0.9;
      x += Math.cos(a) * (5 + r() * 9);
      y += Math.sin(a) * (5 + r() * 9);
      g.lineTo(x, y);
    }
    g.stroke();
  }
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  return t;
}
