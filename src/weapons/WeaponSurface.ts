import {
  BufferAttribute, type BufferGeometry, CanvasTexture, Color, Data3DTexture, LinearFilter, Mesh, MeshStandardMaterial, PlaneGeometry, RedFormat, SRGBColorSpace, type Texture, UnsignedByteType, Vector2, Vector3,
} from 'three';
import { TileNoise, bakePBR } from '../world/Textures';
import { splashed } from '../fx/Splash';
import { clamp, lerp, smoothstep } from '../core/math';

/** The finishes a gun is made of. Every one is a full PBR set; wear, grime and contact shadow are added per gun in the shader. */
export type MatName = 'gunmetal' | 'black' | 'anodized' | 'bronze' | 'polymer' | 'grip' | 'tan' | 'wood' | 'rubber' | 'knurl' | 'steel' | 'brass' | 'accent' | 'olive';
export type Mats = Record<MatName, MeshStandardMaterial>;

/** What shows where the finish has rubbed off: colour, roughness, metalness, and how readily it goes. */
const WORN: Record<MatName, readonly [string, number, number, number]> = {
  gunmetal: ['#a9adb0', 0.27, 1, 0.75], black: ['#b4b6b8', 0.33, 1, 0.8], anodized: ['#b9bcbf', 0.33, 1, 0.85], bronze: ['#bdbfc0', 0.35, 1, 0.8],
  polymer: ['#606266', 0.36, 0, 0.55], grip: ['#5a5c5f', 0.34, 0, 0.6], tan: ['#c9b691', 0.42, 0, 0.6], wood: ['#c09468', 0.6, 0, 0.6], rubber: ['#2c2c2d', 0.7, 0, 0.3],
  knurl: ['#b5b8ba', 0.3, 1, 0.9], steel: ['#e2e4e5', 0.16, 1, 0.35], brass: ['#f0cf85', 0.16, 1, 0.4], accent: ['#ffb060', 0.4, 0, 0], olive: ['#8b8c86', 0.36, 1, 0.7],
};

export function buildMaterials(): Mats {
  const n = new TileNoise(404);
  // Ground and polished steel: long scratches along the bore, with a few deep ones.
  const ground = bakePBR(512, 0.09, 0.6, (u, v, t) => {
    const s = n.sample(u * 0.06, v, 256) * 0.6 + n.sample(u * 0.2, v, 128) * 0.4;
    const deep = smoothstep(0.93, 0.98, n.sample(u * 0.15 + v * 0.02, v, 200));
    const stain = n.fbm(u, v, 5, 4);
    t.r = t.g = t.b = 0.84 + s * 0.14 - stain * 0.1;
    t.height = s * 0.3 - deep * 0.6;
    t.rough = 0.2 + s * 0.14 + stain * 0.16;
    t.metal = 1;
  });
  // Bead-blasted metal under a hard matt finish: fine grain, finger marks and hairline scratches.
  const coat = bakePBR(512, 0.05, 0.5, (u, v, t) => {
    const g = n.sample(u, v, 256) * 0.6 + n.sample(u + 0.37, v + 0.11, 128) * 0.4;
    const smear = n.fbm(u, v, 4, 4);
    const hair = smoothstep(0.965, 0.99, n.sample(u * 0.12 + v * 0.05, v, 230)) * smoothstep(0.45, 0.7, n.fbm(u + 0.3, v, 6, 2));
    t.r = t.g = t.b = 0.86 + g * 0.1 + hair * 0.12 - smear * 0.08;
    t.height = g * 0.55 - hair * 0.5;
    t.rough = 0.46 + (g - 0.5) * 0.1 + (smear - 0.5) * 0.34 - hair * 0.12;
    t.metal = 0.45;
  });
  // Thick field paint over steel: brushed on, orange-peeled, chipped to primer and stained by handling.
  const paint = bakePBR(512, 0.07, 0.8, (u, v, t) => {
    const peel = n.sample(u, v, 70) * 0.6 + n.sample(u + 0.21, v + 0.4, 140) * 0.4;
    const brush = n.sample(u * 0.08, v, 170);
    const stain = n.fbm(u, v, 4, 5);
    const chip = smoothstep(0.71, 0.75, n.fbm(u + 0.6, v + 0.1, 22, 3));
    const g = 0.86 + (brush - 0.5) * 0.1 - smoothstep(0.45, 0.8, stain) * 0.2;
    t.r = lerp(g, 0.62, chip); t.g = lerp(g, 0.46, chip); t.b = lerp(g * 0.96, 0.4, chip);
    t.height = peel * 0.4 + brush * 0.2 - chip * 0.7;
    t.rough = 0.5 + (stain - 0.5) * 0.3 + (peel - 0.5) * 0.08 + chip * 0.2;
    t.metal = 0;
  });
  // Injection-moulded nylon: a fine eroded grain, shinier where it is handled.
  const pebble = bakePBR(512, 0.04, 1.1, (u, v, t) => {
    const g = smoothstep(0.35, 0.65, n.sample(u, v, 110) * 0.6 + n.sample(u + 0.5, v + 0.2, 190) * 0.4);
    const smear = n.fbm(u, v, 4, 3);
    t.r = t.g = t.b = 0.88 + g * 0.09;
    t.height = g * 0.6;
    t.rough = 0.6 - g * 0.08 + (smear - 0.5) * 0.26;
    t.metal = 0;
  });
  // Grip texture: small raised pyramids, 1.5 mm apart.
  const stipple = bakePBR(256, 0.012, 2.6, (u, v, t) => {
    const x = (u * 8 + (Math.floor(v * 8) % 2) * 0.5) % 1;
    const y = (v * 8) % 1;
    const dot = 1 - smoothstep(0.12, 0.46, Math.hypot(x - 0.5, y - 0.5));
    t.r = t.g = t.b = 0.8 + dot * 0.18;
    t.height = dot;
    t.rough = lerp(0.78, 0.5, dot);
    t.metal = 0;
  });
  const diamond = bakePBR(256, 0.012, 5, (u, v, t) => {
    const a = Math.abs((((u + v) * 6) % 1) - 0.5);
    const b = Math.abs((((u - v + 2) * 6) % 1) - 0.5);
    const h = Math.min(a, b) * 2;
    t.r = t.g = t.b = 0.7 + h * 0.3;
    t.height = h;
    t.rough = 0.5 - h * 0.14;
    t.metal = 0.7;
  });
  // Oiled walnut: growth rings cut lengthwise, dark pores, hand-rubbed sheen.
  const walnut = bakePBR(512, 0.16, 0.9, (u, v, t) => {
    const wave = n.fbm(u, v, 2, 3) * 0.8;
    const ring = 0.5 + 0.5 * Math.sin((v * 7 + wave * 2.6 + n.sample(u, v * 0.5, 12) * 0.25) * Math.PI * 2);
    const fibre = n.sample(u * 0.08, v, 230);
    const pore = smoothstep(0.8, 0.95, n.sample(u * 0.14 + 0.3, v, 250)) * (0.4 + ring * 0.6);
    const k = 0.74 + ring * ring * 0.2 + (fibre - 0.5) * 0.26 - pore * 0.3;
    t.r = 0.43 * k; t.g = 0.305 * k; t.b = 0.205 * k;
    t.height = fibre * 0.25 - pore * 0.8;
    t.rough = 0.4 + pore * 0.35 + (fibre - 0.5) * 0.12;
    t.metal = 0;
  });
  const make = (m: { map: Texture; normalMap: Texture; ormMap: Texture }, color: string, ns: number, extra: object = {}): MeshStandardMaterial => {
    const mat = new MeshStandardMaterial({ map: m.map, normalMap: m.normalMap, roughnessMap: m.ormMap, metalnessMap: m.ormMap, roughness: 1, metalness: 1, color, ...extra });
    mat.normalScale.set(ns, ns);
    return mat;
  };
  return {
    gunmetal: make(coat, '#6a6e73', 0.35, { metalness: 1.9 }),
    black: make(coat, '#3b3d41', 0.45),
    anodized: make(coat, '#565b61', 0.45),
    bronze: make(coat, '#7a6854', 0.45),
    polymer: make(pebble, '#37393b', 0.55),
    grip: make(stipple, '#323436', 0.8),
    tan: make(pebble, '#8d8069', 0.45),
    wood: make(walnut, '#ffffff', 0.5),
    rubber: make(pebble, '#212122', 0.7, { roughness: 1.4 }),
    knurl: make(diamond, '#4c5055', 0.9),
    steel: make(ground, '#b4b9bd', 0.35),
    brass: make(ground, '#d0a24c', 0.25),
    olive: make(paint, '#5b6142', 0.6),
    accent: new MeshStandardMaterial({ color: '#d9701c', roughness: 0.45, metalness: 0, emissive: '#ff6a00', emissiveIntensity: 0.12 }),
  };
}

const key = (x: number, y: number, z: number): number => ((Math.round(x * 5e4) + 131072) * 262144 + Math.round(y * 5e4) + 131072) * 262144 + Math.round(z * 5e4) + 131072;

/**
 * Gives one part of a gun the shading of a machined piece: flat faces stay flat, their bevels roll from one to the other,
 * and `edge` says how sharply each triangle bends, which is where the finish wears off. Geometry must be non-indexed.
 */
export function machined(geo: BufferGeometry, keepNormals = false, ease = 1): BufferGeometry {
  const p = geo.getAttribute('position');
  const n = p.count;
  const normal = keepNormals ? (geo.getAttribute('normal').array as Float32Array) : new Float32Array(n * 3);
  const a = new Vector3();
  const b = new Vector3();
  const c = new Vector3();
  if (!keepNormals) {
    const face = new Float32Array(n);
    const at = new Map<number, number[]>();
    for (let i = 0; i < n; i += 3) {
      a.fromBufferAttribute(p, i);
      b.fromBufferAttribute(p, i + 1).sub(a);
      c.fromBufferAttribute(p, i + 2).sub(a);
      b.cross(c);
      face[i] = b.x; face[i + 1] = b.y; face[i + 2] = b.z;
      for (let k = i; k < i + 3; k++) {
        const id = key(p.getX(k), p.getY(k), p.getZ(k));
        const list = at.get(id);
        if (list) list.push(i); else at.set(id, [i]);
      }
    }
    for (let i = 0; i < n; i++) {
      const f = i - (i % 3);
      const x = face[f]!;
      const y = face[f + 1]!;
      const z = face[f + 2]!;
      const own = Math.hypot(x, y, z);
      let sx = 0;
      let sy = 0;
      let sz = 0;
      for (const g of at.get(key(p.getX(i), p.getY(i), p.getZ(i)))!) {
        const gx = face[g]!;
        const gy = face[g + 1]!;
        const gz = face[g + 2]!;
        if (gx * x + gy * y + gz * z >= 0.68 * own * Math.hypot(gx, gy, gz)) { sx += gx; sy += gy; sz += gz; }
      }
      const l = Math.hypot(sx, sy, sz) || 1;
      normal[i * 3] = sx / l; normal[i * 3 + 1] = sy / l; normal[i * 3 + 2] = sz / l;
    }
    geo.setAttribute('normal', new BufferAttribute(normal, 3));
  }
  const edge = new Float32Array(n);
  for (let i = 0; i < n; i += 3) {
    let bend = 0;
    for (let k = 0; k < 3; k++) {
      const u = i + k;
      const v = i + ((k + 1) % 3);
      const d = Math.hypot(p.getX(u) - p.getX(v), p.getY(u) - p.getY(v), p.getZ(u) - p.getZ(v));
      if (d < 1e-6) continue;
      bend = Math.max(bend, Math.hypot(normal[u * 3]! - normal[v * 3]!, normal[u * 3 + 1]! - normal[v * 3 + 1]!, normal[u * 3 + 2]! - normal[v * 3 + 2]!) / d);
    }
    edge[i] = edge[i + 1] = edge[i + 2] = smoothstep(130, 420, bend) * ease;
  }
  geo.setAttribute('edge', new BufferAttribute(edge, 1));
  return geo;
}

const CELL = 0.0025;

/** Where the gun is, as a soft 3D picture. A point that has much of it in front is in a corner: dark, and full of dust. */
function crowding(meshes: readonly Mesh[]): { texture: Data3DTexture; low: Vector3; size: Vector3 } {
  const low = new Vector3(Infinity, Infinity, Infinity);
  const high = low.clone().negate();
  for (const m of meshes) {
    m.geometry.computeBoundingBox();
    low.min(m.geometry.boundingBox!.min);
    high.max(m.geometry.boundingBox!.max);
  }
  low.subScalar(CELL * 7);
  const w = Math.ceil((high.x - low.x) / CELL) + 7;
  const h = Math.ceil((high.y - low.y) / CELL) + 7;
  const d = Math.ceil((high.z - low.z) / CELL) + 7;
  let grid = new Float32Array(w * h * d);
  const a = new Vector3();
  const b = new Vector3();
  const c = new Vector3();
  for (const m of meshes) {
    const p = m.geometry.getAttribute('position');
    for (let i = 0; i < p.count; i += 3) {
      a.fromBufferAttribute(p, i).sub(low);
      b.fromBufferAttribute(p, i + 1).sub(low).sub(a);
      c.fromBufferAttribute(p, i + 2).sub(low).sub(a);
      const su = Math.max(1, Math.ceil(b.length() / CELL));
      const sv = Math.max(1, Math.ceil(c.length() / CELL));
      for (let u = 0; u <= su; u++) {
        for (let v = 0; v <= sv; v++) {
          const s = u / su;
          const t = v / sv;
          if (s + t > 1.0001) break;
          const x = ((a.x + b.x * s + c.x * t) / CELL) | 0;
          const y = ((a.y + b.y * s + c.y * t) / CELL) | 0;
          const z = ((a.z + b.z * s + c.z * t) / CELL) | 0;
          grid[(z * h + y) * w + x] = 1;
        }
      }
    }
  }
  for (const step of [1, w, w * h, 1, w, w * h]) {
    const out = new Float32Array(grid.length);
    for (let i = step; i < grid.length - step; i++) out[i] = grid[i]! * 0.5 + (grid[i - step]! + grid[i + step]!) * 0.25;
    grid = out;
  }
  const data = new Uint8Array(grid.length);
  for (let i = 0; i < data.length; i++) data[i] = clamp(grid[i]!, 0, 1) * 255;
  const texture = new Data3DTexture(data, w, h, d);
  texture.format = RedFormat;
  texture.type = UnsignedByteType;
  texture.minFilter = texture.magFilter = LinearFilter;
  texture.unpackAlignment = 1;
  texture.needsUpdate = true;
  return { texture, low, size: new Vector3(w, h, d).multiplyScalar(CELL) };
}

const NOISE = /* glsl */ `
  varying vec3 vRest; varying vec3 vRestNormal; varying float vEdge;
  uniform highp sampler3D crowd; uniform vec3 crowdLow; uniform vec3 crowdSize;
  uniform vec3 wornColor; uniform vec3 wornLook;
  float wHash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float wNoise(vec3 x) {
    vec3 i = floor(x); vec3 f = fract(x); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(wHash(i), wHash(i + vec3(1, 0, 0)), f.x), mix(wHash(i + vec3(0, 1, 0)), wHash(i + vec3(1, 1, 0)), f.x), f.y),
      mix(mix(wHash(i + vec3(0, 0, 1)), wHash(i + vec3(1, 0, 1)), f.x), mix(wHash(i + vec3(0, 1, 1)), wHash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
  }
  float wCrowd(float reach) { return texture(crowd, (vRest + normalize(vRestNormal) * reach - crowdLow) / crowdSize).r; }`;

/** The finishes of one gun: its own wear, dust in its corners and the shadow its parts throw on each other. */
export function wornMaterials(mats: Mats, used: readonly MatName[], meshes: readonly Mesh[]): Partial<Mats> {
  const { texture, low, size } = crowding(meshes);
  const out: Partial<Mats> = {};
  for (const name of used) {
    const m = mats[name].clone();
    const [color, rough, metal, ease] = WORN[name];
    m.customProgramCacheKey = () => 'worn-weapon';
    m.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, {
        crowd: { value: texture }, crowdLow: { value: low }, crowdSize: { value: size }, wornColor: { value: new Color(color) }, wornLook: { value: new Vector3(rough, metal, ease) },
      });
      shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nattribute float edge; varying vec3 vRest; varying vec3 vRestNormal; varying float vEdge;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRest = position; vRestNormal = normal; vEdge = edge;');
      shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>\n${NOISE}`)
        .replace('#include <map_fragment>', /* glsl */ `#include <map_fragment>
          float wBroad = wNoise(vRest * vec3(70.0, 90.0, 55.0));
          float wPatch = wNoise(vRest * vec3(150.0, 170.0, 120.0) + 3.0) * 0.65 + wBroad * 0.35;
          float wFine = wNoise(vRest * 620.0) * 0.6 + wNoise(vRest * 1700.0) * 0.4;
          float wShut = clamp(wCrowd(0.0065) * 1.7 + wCrowd(0.013) * 1.5, 0.0, 1.0);
          // Edges that stick out rub bare, in patches; the finish round a bare spot has thinned.
          float wRub = vEdge * (1.0 - wShut * 0.6) * wornLook.z;
          float wBare = smoothstep(0.54, 0.70, wRub * (0.12 + 0.95 * wPatch) + (wFine - 0.5) * 0.42);
          float wThin = smoothstep(0.10, 0.75, wRub * (0.5 + 0.6 * wBroad));
          // Hairline scratches from slings and walls, a few short ones in the places that get knocked.
          vec2 wLine = vec2(vRest.y * 1500.0 + vRest.z * 330.0, vRest.z * 95.0 - vRest.y * 60.0);
          float wNick = smoothstep(0.90, 0.95, wNoise(vec3(wLine, vRest.x * 260.0))) * smoothstep(0.60, 0.78, wNoise(vRest * 34.0 + 7.0)) * wornLook.z * 0.55;
          wBare = max(wBare, wNick);
          diffuseColor.rgb = mix(diffuseColor.rgb, wornColor, max(wBare * 0.78, wThin * 0.10));
          float wDust = smoothstep(0.22, 0.75, wShut) * (0.35 + 0.65 * wFine);
          diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.115, 0.095, 0.072), wDust * 0.30);`)
        .replace('#include <roughnessmap_fragment>', /* glsl */ `#include <roughnessmap_fragment>
          roughnessFactor = mix(roughnessFactor + (wBroad - 0.5) * 0.12 - wThin * 0.10, wornLook.x + wFine * 0.12, wBare);
          roughnessFactor = clamp(mix(roughnessFactor, 0.92, wDust * 0.55), 0.06, 1.0);`)
        .replace('#include <metalnessmap_fragment>', /* glsl */ `#include <metalnessmap_fragment>
          metalnessFactor = clamp(mix(metalnessFactor, wornLook.y, wBare) * (1.0 - wDust * 0.5), 0.0, 1.0);`)
        .replace('#include <aomap_fragment>', /* glsl */ `#include <aomap_fragment>
          float wOpen = 1.0 - wShut * 0.72;
          reflectedLight.indirectDiffuse *= wOpen;
          reflectedLight.indirectSpecular *= mix(wOpen, 1.0, 0.12) * wOpen;
          reflectedLight.directDiffuse *= mix(1.0, wOpen, 0.55);
          reflectedLight.directSpecular *= mix(1.0, wOpen, 0.65);`);
      splashed(shader, 'vRest');
    };
    out[name] = m;
  }
  return out;
}

/** Laser-engraved lettering on the side of a gun. side: -1 left, 1 right. f, u: middle, metres. */
export function engraving(lines: readonly string[], side: number, x: number, f: number, u: number, width: number, opts: { color?: string; align?: 'left' | 'center' } = {}): Mesh {
  const { color = '#c3c3bd', align = 'left' } = opts;
  const canvas = document.createElement('canvas');
  const row = 64;
  canvas.width = 1024;
  canvas.height = 32;
  const g = canvas.getContext('2d')!;
  const font = `600 ${row * 0.78}px "Barlow Condensed", "Arial Narrow", "Roboto Condensed", sans-serif`;
  g.font = font;
  const longest = Math.max(...lines.map((l) => g.measureText(l).width)) + 12;
  canvas.width = Math.ceil(longest);
  canvas.height = row * lines.length;
  g.font = font;
  g.fillStyle = '#fff';
  g.textBaseline = 'middle';
  g.textAlign = align;
  lines.forEach((l, i) => g.fillText(l, align === 'left' ? 6 : canvas.width / 2, row * (i + 0.54)));
  const map = new CanvasTexture(canvas);
  map.colorSpace = SRGBColorSpace;
  map.anisotropy = 8;
  const mesh = new Mesh(new PlaneGeometry(width, (width * canvas.height) / canvas.width), new MeshStandardMaterial({
    map, color, transparent: true, opacity: 0.8, depthWrite: false, roughness: 0.62, metalness: 0.2, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
  }));
  mesh.position.set(side * x, u, -f);
  mesh.rotation.y = (side * Math.PI) / 2;
  return mesh;
}

/** Corners of a turned profile, broken by a small chamfer as a lathe leaves them. */
export function chamfered(stations: readonly (readonly [number, number])[], c = 0.0005): Vector2[] {
  const out: Vector2[] = [];
  const P = stations.map(([f, r]) => new Vector2(Math.max(r, 0.00001), f));
  P.forEach((q, i) => {
    const a = P[i - 1];
    const b = P[i + 1];
    if (!a || !b) { out.push(q); return; }
    const u = a.clone().sub(q);
    const v = b.clone().sub(q);
    const k = Math.min(c, u.length() * 0.35, v.length() * 0.35);
    u.normalize(); v.normalize();
    if (u.dot(v) < -0.8 || q.x < 0.0005) { out.push(q); return; }
    out.push(q.clone().addScaledVector(u, k), q.clone().addScaledVector(v, k));
  });
  return out;
}
