import { ClampToEdgeWrapping, Color, Data3DTexture, DataUtils, HalfFloatType, LinearFilter, RGBAFormat, Vector3, type WebGLProgramParametersWithUniforms } from 'three';

/** What every lamp and lit room gets, 0 in a power cut. */
export const MAINS = { value: 1 };

export interface Lamp { x: number; y: number; z: number; color: string; power: number; reach: number }

/** Size of one cell in metres, and how many there are. Street lamps hang low, so the field does not go far up. */
const CELL = 1.6;
const NX = 124;
const NY = 9;
const NZ = 124;
const ORIGIN = new Vector3((-NX * CELL) / 2, -0.4, (-NZ * CELL) / 2);

const blank = (): Data3DTexture => {
  const t = new Data3DTexture(new Uint16Array(4), 1, 1, 1);
  t.type = HalfFloatType;
  t.format = RGBAFormat;
  t.needsUpdate = true;
  return t;
};

/**
 * A hundred street lamps for the price of one: how much light arrives, and from where, is worked out once per stage
 * and read from two small volumes by every lit material.
 */
export class Lamps {
  readonly uniforms = { lampTint: { value: blank() }, lampFrom: { value: blank() }, lampPower: MAINS };

  private lamps: readonly Lamp[] = [];
  private strength = 0;
  /** As it was with every lamp burning. */
  private whole: Uint16Array | null = null;

  /** Puts out the lamps that hung on something that is gone. Only the squares they reached are touched, so it costs nothing worth mentioning. */
  putOut(where: (l: Lamp) => boolean): void {
    const out = this.lamps.filter(where);
    if (!out.length) return;
    this.lamps = this.lamps.filter((l) => !out.includes(l));
    const t = this.uniforms.lampTint.value;
    const tint = t.image.data as Uint16Array;
    this.whole ??= tint.slice();
    const { fromHalfFloat: read, toHalfFloat: half } = DataUtils;
    const c = new Color();
    for (const l of out) {
      c.set(l.color);
      const mean = (c.r + c.g + c.b) / 3;
      const span = (v: number, o: number, count: number): [number, number] => [Math.max(0, Math.floor((v - l.reach - o) / CELL)), Math.min(count - 1, Math.ceil((v + l.reach - o) / CELL))];
      const [x0, x1] = span(l.x, ORIGIN.x, NX);
      const [y0, y1] = span(l.y, ORIGIN.y, NY);
      const [z0, z1] = span(l.z, ORIGIN.z, NZ);
      for (let z = z0; z <= z1; z++) for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        const i = (z * NY * NX + y * NX + x) * 4;
        const now = (read(tint[i] as number) + read(tint[i + 1] as number) + read(tint[i + 2] as number)) / 3;
        if (now <= 0) continue;
        const d = Math.hypot(ORIGIN.x + (x + 0.5) * CELL - l.x, ORIGIN.y + (y + 0.5) * CELL - l.y, ORIGIN.z + (z + 0.5) * CELL - l.z);
        if (d >= l.reach) continue;
        const e = ((l.power * this.strength) / (d * d + 0.8)) * Math.max(0, 1 - (d / l.reach) ** 4) ** 2 * mean;
        const left = Math.max(0, 1 - e / now);
        for (let k = 0; k < 3; k++) tint[i + k] = half(read(tint[i + k] as number) * left);
      }
    }
    t.needsUpdate = true;
  }

  /** Every lamp burns again. */
  relight(lamps: readonly Lamp[]): void {
    if (!this.whole) return;
    this.lamps = lamps;
    (this.uniforms.lampTint.value.image.data as Uint16Array).set(this.whole);
    this.uniforms.lampTint.value.needsUpdate = true;
    this.whole = null;
  }

  set(lamps: readonly Lamp[], strength: number, clear: (a: Vector3, b: Vector3) => boolean): void {
    this.free();
    this.lamps = lamps;
    this.strength = strength;
    const n = NX * NY * NZ;
    const light = new Float32Array(n * 3);
    const from = new Float32Array(n * 3);
    const lamp = new Vector3();
    const p = new Vector3();
    const c = new Color();
    for (const l of lamps) {
      lamp.set(l.x, l.y, l.z);
      c.set(l.color);
      const span = (v: number, o: number, count: number): [number, number] => [Math.max(0, Math.floor((v - l.reach - o) / CELL)), Math.min(count - 1, Math.ceil((v + l.reach - o) / CELL))];
      const [x0, x1] = span(l.x, ORIGIN.x, NX);
      const [y0, y1] = span(l.y, ORIGIN.y, NY);
      const [z0, z1] = span(l.z, ORIGIN.z, NZ);
      for (let z = z0; z <= z1; z++) for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        p.set(ORIGIN.x + (x + 0.5) * CELL, ORIGIN.y + (y + 0.5) * CELL, ORIGIN.z + (z + 0.5) * CELL);
        const d = p.distanceTo(lamp);
        if (d >= l.reach) continue;
        // The same falloff as a point light, softened by the size of a cell.
        const e = ((l.power * strength) / (d * d + 0.8)) * Math.max(0, 1 - (d / l.reach) ** 4) ** 2;
        if (e < 0.01 || (d > CELL && !clear(p, lamp))) continue;
        const i = (z * NY * NX + y * NX + x) * 3;
        light[i] = (light[i] as number) + c.r * e;
        light[i + 1] = (light[i + 1] as number) + c.g * e;
        light[i + 2] = (light[i + 2] as number) + c.b * e;
        const w = e / Math.max(d, 0.01);
        from[i] = (from[i] as number) + (l.x - p.x) * w;
        from[i + 1] = (from[i + 1] as number) + (l.y - p.y) * w;
        from[i + 2] = (from[i + 2] as number) + (l.z - p.z) * w;
      }
    }
    const tint = new Uint16Array(n * 4);
    const dir = new Uint16Array(n * 4);
    const half = DataUtils.toHalfFloat;
    const lit = (i: number): boolean => (light[i * 3] as number) + (light[i * 3 + 1] as number) + (light[i * 3 + 2] as number) > 0;
    for (let z = 0; z < NZ; z++) for (let y = 0; y < NY; y++) for (let x = 0; x < NX; x++) {
      const i = z * NY * NX + y * NX + x;
      // A cell inside a wall borrows from its neighbours, or the wall in front of it would darken.
      const cells = lit(i) ? [i] : [x > 0 ? i - 1 : -1, x < NX - 1 ? i + 1 : -1, z > 0 ? i - NX * NY : -1, z < NZ - 1 ? i + NX * NY : -1, y > 0 ? i - NX : -1, y < NY - 1 ? i + NX : -1].filter((k) => k >= 0 && lit(k));
      if (!cells.length) continue;
      const sum = (a: Float32Array, k: number): number => cells.reduce((s, m) => s + (a[m * 3 + k] as number), 0) / cells.length;
      const total = Math.max(1e-4, (sum(light, 0) + sum(light, 1) + sum(light, 2)) / 3);
      for (let k = 0; k < 3; k++) {
        tint[i * 4 + k] = half(Math.min(60, sum(light, k)));
        dir[i * 4 + k] = half(Math.max(-60, Math.min(60, sum(from, k))) / Math.max(1, total));
      }
      tint[i * 4 + 3] = dir[i * 4 + 3] = half(1);
    }
    this.uniforms.lampTint.value = texture(tint);
    this.uniforms.lampFrom.value = texture(dir);
  }

  free(): void {
    this.lamps = [];
    this.whole = null;
    for (const u of [this.uniforms.lampTint, this.uniforms.lampFrom]) {
      u.value.dispose();
      u.value = blank();
    }
  }

  /** Adds the lamps to a lit material. Does nothing unless the material defines LAMPS. */
  patch(shader: WebGLProgramParametersWithUniforms): void {
    Object.assign(shader.uniforms, this.uniforms);
    shader.fragmentShader = shader.fragmentShader
      .replace('void main() {', `#ifdef LAMPS
        uniform highp sampler3D lampTint, lampFrom; uniform float lampPower;
        #endif
        void main() {`)
      .replace('#include <lights_fragment_end>', `#ifdef LAMPS
        {
          vec3 at = cameraPosition - vViewPosition * mat3(viewMatrix) + inverseTransformDirection(normal, viewMatrix) * 0.6;
          vec3 cell = (at - vec3(${ORIGIN.x.toFixed(3)}, ${ORIGIN.y.toFixed(3)}, ${ORIGIN.z.toFixed(3)})) / vec3(${(NX * CELL).toFixed(3)}, ${(NY * CELL).toFixed(3)}, ${(NZ * CELL).toFixed(3)});
          if (cell.y < 1.0) {
            vec3 e = texture(lampTint, cell).rgb * lampPower;
            vec3 from = texture(lampFrom, cell).xyz;
            IncidentLight lamp;
            lamp.color = e * 0.8;
            lamp.direction = normalize(mat3(viewMatrix) * from + geometryNormal * 0.001);
            lamp.visible = true;
            RE_Direct(lamp, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight);
            // What comes back from the street and the walls.
            reflectedLight.indirectDiffuse += e * 0.3 * BRDF_Lambert(material.diffuseColor);
          }
        }
        #endif
        #include <lights_fragment_end>`);
  }
}

function texture(data: Uint16Array<ArrayBuffer>): Data3DTexture {
  const t = new Data3DTexture(data, NX, NY, NZ);
  t.type = HalfFloatType;
  t.format = RGBAFormat;
  t.minFilter = t.magFilter = LinearFilter;
  t.wrapS = t.wrapT = t.wrapR = ClampToEdgeWrapping;
  t.unpackAlignment = 1;
  t.needsUpdate = true;
  return t;
}
