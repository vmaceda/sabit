import { type Vector3, Color, DoubleSide, type Material, MeshBasicMaterial, MeshPhysicalMaterial, MeshStandardMaterial, type Texture, type WebGLProgramParametersWithUniforms } from 'three';
import { PUDDLE_TILE, type PBRMaps, carPaintMaps, puddleTexture, stainlessMaps } from './Textures';
import { blastAssets } from '../fx/BlastAssets';
import { ASPHALT_TILE, cityAssets } from './CityAssets';
import { type Wear, weather } from './Surface';
import { laundryMaterial } from './Laundry';

const pbr = (m: PBRMaps, normalScale = 1, extra: ConstructorParameters<typeof MeshStandardMaterial>[0] = {}, wear: Wear = {}): MeshStandardMaterial => {
  const mat = new MeshStandardMaterial({
    map: m.map, normalMap: m.normalMap, roughnessMap: m.ormMap, metalnessMap: m.ormMap,
    roughness: 1, metalness: 1, vertexColors: true, ...extra,
  });
  mat.normalScale.set(normalScale, normalScale);
  return weather(mat, wear);
};

/** Every world material, baked once at start-up. All PBR ones must be registered with the CSM. */
export class MaterialLibrary {
  readonly concrete: MeshStandardMaterial;
  readonly rubble: MeshStandardMaterial;
  readonly asphalt: MeshStandardMaterial;
  readonly puddles: Texture;
  /** Share of the puddles that hold water. Shared by every wet material and by the reflections. */
  /** Share of the puddles that hold water. Below zero there are none: then it is how much a polished floor mirrors. */
  readonly wetness = { value: 1 };
  /** Seconds the wind has blown: moves washing and pennants. */
  readonly wind = { value: 0 };
  readonly laundry = laundryMaterial(this.wind);
  readonly paver: MeshStandardMaterial;
  readonly paint: MeshStandardMaterial;
  readonly steel: MeshStandardMaterial;
  /** Clear-coated vehicle enamel. */
  readonly autoPaint: MeshPhysicalMaterial;
  readonly chrome: MeshStandardMaterial;
  readonly vinyl: MeshStandardMaterial;
  readonly wood: MeshStandardMaterial;
  readonly splinter: MeshStandardMaterial;
  readonly glass: MeshStandardMaterial;
  readonly glassEdge: MeshStandardMaterial;
  readonly darkGlass: MeshStandardMaterial;
  readonly rubber: MeshStandardMaterial;
  readonly cloth: MeshStandardMaterial;
  /** Unlit vertex colours above 1.0, for lamps and window strips that should bloom. */
  readonly glow: MeshBasicMaterial;
  readonly facades: MeshStandardMaterial[];
  /** Shop fronts and shop boards on one sheet, for geometry with its own texture coordinates. */
  readonly shops: MeshStandardMaterial;
  /** Fluted stainless train sides, climbing rope and wire rope from the Blender kit. */
  readonly trainShell: MeshStandardMaterial;
  readonly rope: MeshStandardMaterial;
  readonly cable: MeshStandardMaterial;

  constructor() {
    const { ground } = cityAssets();
    this.concrete = pbr(ground.concrete);
    const { rubble } = ground;
    this.rubble = pbr(rubble, 1.4);
    this.puddles = puddleTexture();
    this.asphalt = pbr(ground.asphalt, 0.8, { envMapIntensity: 1.2 });
    // Standing water: darker, dead flat and mirror-smooth. Chained after the CSM patch by the engine.
    this.asphalt.userData.shaderPatch = this.puddlePatch(ASPHALT_TILE);
    this.paver = pbr(ground.paver);
    this.paint = pbr(ground.paint, 1, {}, { stain: 0.5 });
    this.steel = pbr(ground.steel, 1, {}, { stain: 0.5 });
    const enamel = carPaintMaps();
    this.autoPaint = new MeshPhysicalMaterial({
      map: enamel.map, normalMap: enamel.normalMap, roughnessMap: enamel.ormMap, metalnessMap: enamel.ormMap, roughness: 1, metalness: 1, vertexColors: true,
      clearcoat: 0.9, clearcoatRoughness: 0.08,
    });
    this.chrome = pbr(stainlessMaps(), 0.45, { envMapIntensity: 2.6 }, { stain: 0, grain: 0 });
    this.vinyl = weather(new MeshStandardMaterial({ color: '#ffffff', roughness: 0.48, metalness: 0, vertexColors: true }), { stain: 0.3, grain: 0.5 });
    this.wood = pbr(ground.wood);
    this.splinter = pbr(rubble, 1.2, { color: new Color('#c99a5e') });
    this.glass = new MeshStandardMaterial({
      color: '#7fb4bd', roughness: 0.04, metalness: 0.65, transparent: true, opacity: 0.46, vertexColors: true,
      envMapIntensity: 1.5, side: DoubleSide, depthWrite: false,
    });
    this.glassEdge = new MeshStandardMaterial({
      color: '#a9f0e2', roughness: 0.25, metalness: 0, transparent: true, opacity: 0.85, vertexColors: true,
      emissive: '#123c38',
    });
    this.darkGlass = new MeshStandardMaterial({ color: '#0d1519', roughness: 0.06, metalness: 0.6, vertexColors: true });
    this.rubber = weather(new MeshStandardMaterial({ color: '#ffffff', roughness: 0.9, metalness: 0, vertexColors: true }), {});
    this.cloth = weather(new MeshStandardMaterial({ color: '#ffffff', roughness: 0.95, metalness: 0, vertexColors: true, side: DoubleSide }), { stain: 0.4 });
    this.glow = new MeshBasicMaterial({ vertexColors: true });
    const { shell, rope, cable } = blastAssets();
    this.trainShell = new MeshStandardMaterial({
      map: shell.map, normalMap: shell.normalMap, roughnessMap: shell.orm, metalnessMap: shell.orm, roughness: 1, metalness: 1, vertexColors: true, envMapIntensity: 1.6,
    });
    this.rope = new MeshStandardMaterial({ map: rope.map, normalMap: rope.normalMap, roughness: 0.85, metalness: 0, vertexColors: true });
    this.cable = new MeshStandardMaterial({ map: cable, roughness: 0.42, metalness: 0.55, vertexColors: true });
    const city = cityAssets();
    this.facades = city.facades.map((m) => {
      const mat = new MeshStandardMaterial({
        map: m.map, normalMap: m.normalMap, emissiveMap: m.light, emissive: '#ffffff', emissiveIntensity: 1.25,
        aoMap: m.orm, roughnessMap: m.orm, metalnessMap: m.orm, roughness: 1, metalness: 1, vertexColors: true,
      });
      mat.normalScale.set(1.1, 1.1);
      return weather(mat, { grain: 0.6, cavity: 0 });
    });
    this.shops = new MeshStandardMaterial({ map: city.shops, emissiveMap: city.shopsLight, emissive: '#ffffff', emissiveIntensity: 0.62, roughness: 0.6, metalness: 0, vertexColors: true });
  }

  /** Standing water for a street whose picture repeats every `tile` metres. */
  puddlePatch(tile: number): (shader: WebGLProgramParametersWithUniforms) => void {
    return (shader) => {
      shader.uniforms.tPuddles = { value: this.puddles };
      shader.uniforms.wetness = this.wetness;
      shader.fragmentShader = shader.fragmentShader
        .replace('void main() {', 'uniform sampler2D tPuddles;\nuniform float wetness;\nvoid main() {')
        .replace('#include <map_fragment>', `#include <map_fragment>
          float wet = texture2D(tPuddles, vMapUv * ${(tile / PUDDLE_TILE).toFixed(6)}).r * max(wetness, 0.0);
          diffuseColor.rgb *= mix(1.0, 0.36, wet);`)
        .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix(roughnessFactor, 0.035, wet);')
        .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(mix(normal, nonPerturbedNormal, wet));');
    };
  }

  /** The same for ground whose texture is turned with its block: finds the puddles by where they are. */
  puddlesInPlace(): (shader: WebGLProgramParametersWithUniforms) => void {
    return (shader) => {
      shader.uniforms.tPuddles = { value: this.puddles };
      shader.uniforms.wetness = this.wetness;
      shader.fragmentShader = shader.fragmentShader
        .replace('void main() {', 'uniform sampler2D tPuddles;\nuniform float wetness;\nvoid main() {')
        .replace('#include <map_fragment>', `#include <map_fragment>
          vec3 stand = cameraPosition - vViewPosition * mat3(viewMatrix);
          float wet = abs(stand.y) < 0.08 ? texture2D(tPuddles, stand.xz * ${(1 / PUDDLE_TILE).toFixed(6)}).r * max(wetness, 0.0) : 0.0;
          diffuseColor.rgb *= mix(1.0, 0.42, wet);`)
        .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix(roughnessFactor, 0.035, wet);')
        .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(mix(normal, nonPerturbedNormal, wet));');
    };
  }

  /** Lookup used by the static batcher. */
  table(): Record<string, Material> {
    const t: Record<string, Material> = {
      concrete: this.concrete, asphalt: this.asphalt, paver: this.paver, paint: this.paint, steel: this.steel,
      wood: this.wood, darkGlass: this.darkGlass, rubber: this.rubber, cloth: this.cloth, laundry: this.laundry, glow: this.glow, shops: this.shops,
      autoPaint: this.autoPaint, chrome: this.chrome, vinyl: this.vinyl, glass: this.glass, trainShell: this.trainShell, rope: this.rope, cable: this.cable,
    };
    this.facades.forEach((f, i) => { t[`facade${i}`] = f; });
    return t;
  }

  /** Whether standing water covers a point on the street, from the same mask the reflections use. */
  wetAt(p: Vector3): boolean {
    if (Math.abs(p.y) > 0.06 || this.wetness.value < 0.3) return false;
    const { data, width } = this.puddles.image as { data: Uint8Array; width: number };
    const texel = (v: number): number => Math.floor((((v / PUDDLE_TILE) % 1) + 1) % 1 * width) % width;
    return (data[(texel(p.z) * width + texel(p.x)) * 4] as number) > 128;
  }
}
