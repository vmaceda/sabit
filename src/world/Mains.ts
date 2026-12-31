import { Color, Mesh, MeshBasicMaterial, MeshStandardMaterial, type Material, type Object3D, PointLight } from 'three';

/** Everything on a map that shines because there is electricity: signs, tubes, windows and lamps. */
export class Mains {
  private basic: { m: MeshBasicMaterial; color: Color }[] = [];
  private lit: { m: MeshStandardMaterial; power: number }[] = [];
  private lights: { l: PointLight; power: number }[] = [];
  private now = 1;

  /** A new map. Fire, water and whatever else shines by itself is marked `natural`. */
  enter(...roots: Object3D[]): void {
    this.set(1);
    const seen = new Set<Material>();
    this.basic = [];
    this.lit = [];
    this.lights = [];
    for (const root of roots) root.traverse((o) => {
      if (o instanceof PointLight) this.lights.push({ l: o, power: o.intensity });
      if (!(o instanceof Mesh)) return;
      for (const m of Array.isArray(o.material) ? (o.material as Material[]) : [o.material as Material]) {
        if (seen.has(m) || m.userData.natural) continue;
        seen.add(m);
        if (m instanceof MeshBasicMaterial) this.basic.push({ m, color: m.color.clone() });
        else if (m instanceof MeshStandardMaterial && m.emissiveMap && m.emissiveIntensity > 0.1) this.lit.push({ m, power: m.emissiveIntensity });
      }
    });
  }

  get size(): number { return this.basic.length + this.lit.length + this.lights.length; }

  /** 1 is the usual, 0 is dark. An unlit sign is still a painted board. */
  set(power: number): void {
    if (power === this.now) return;
    this.now = power;
    for (const { m, color } of this.basic) m.color.copy(color).multiplyScalar(m.map ? 0.1 + 0.9 * power : 0.03 + 0.97 * power);
    for (const { m, power: full } of this.lit) m.emissiveIntensity = full * power;
    for (const { l, power: full } of this.lights) l.intensity = full * power;
  }
}
