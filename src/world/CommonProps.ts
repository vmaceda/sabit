import { Vector3 } from 'three';
import type { DestructionSystem } from './DestructionSystem';
import { boxPoly, cylinderPoly, prismPoly } from './Fracture';
import type { MaterialLibrary } from './MaterialLibrary';

/** Breakable things that every map may use. */
export function defineCommonProps(D: DestructionSystem, mats: MaterialLibrary): void {
  const { concrete, rubble, glass, glassEdge, wood, splinter, paint, steel } = mats;
  // Jersey barrier: two stacked convex prisms give the real profile while staying easy to fracture.
  const stripe: [number, number, number] = [1, 0.95, 0.88];
  const turn = (p: ReturnType<typeof prismPoly>): ReturnType<typeof prismPoly> =>
    p.map((f) => ({
      interior: f.interior,
      normal: new Vector3(f.normal.z, f.normal.y, -f.normal.x),
      verts: f.verts.map((v) => new Vector3(v.z, v.y, -v.x)),
    }));
  D.define({
    id: 'barrier', hp: 170, density: 60, surface: 'concrete', cover: true, exterior: concrete, interior: rubble,
    parts: [
      { poly: turn(prismPoly([[-0.36, 0], [0.36, 0], [0.36, 0.1], [0.17, 0.42], [-0.17, 0.42], [-0.36, 0.1]], 3)), pieces: 7, color: stripe },
      { poly: turn(prismPoly([[-0.17, 0.42], [0.17, 0.42], [0.11, 1.08], [-0.11, 1.08]], 3)), pieces: 7, color: [1, 0.72, 0.3] },
    ],
  });
  D.define({
    id: 'glass', hp: 12, density: 25, surface: 'glass', exterior: glass, interior: glassEdge, castShadow: false,
    parts: [{ poly: boxPoly(3.1, 3.1, 0.06), pieces: 13 }],
  });
  D.define({
    id: 'plank', hp: 26, density: 40, surface: 'wood', exterior: wood, interior: splinter,
    parts: [{ poly: boxPoly(3.4, 0.07, 1.1), pieces: 5, color: [0.95, 0.85, 0.65] }],
  });
  D.define({
    id: 'crate', hp: 45, density: 22, surface: 'wood', cover: true, exterior: wood, interior: splinter,
    parts: [{ poly: boxPoly(1.2, 1.2, 1.2, new Vector3(0, 0.6, 0)), pieces: 9 }],
  });
  const red: [number, number, number] = [0.85, 0.16, 0.12];
  const tarp: [number, number, number] = [0.16, 0.42, 0.78];
  D.define({
    id: 'stall', hp: 90, density: 18, surface: 'wood', cover: true, exterior: wood, interior: splinter,
    parts: [
      { poly: boxPoly(2.8, 1.05, 0.7, new Vector3(0, 0.52, 0.65)), pieces: 5, color: [0.55, 0.82, 0.72] },
      { poly: boxPoly(2.8, 2.3, 0.08, new Vector3(0, 1.15, -0.85)), pieces: 4, color: [0.9, 0.78, 0.55] },
      { poly: boxPoly(0.09, 2.45, 0.09, new Vector3(-1.36, 1.22, 0.95)), pieces: 1 },
      { poly: boxPoly(0.09, 2.45, 0.09, new Vector3(1.36, 1.22, 0.95)), pieces: 1 },
      { poly: boxPoly(3.3, 0.07, 2.5, new Vector3(0, 2.5, 0.1)), pieces: 4, color: tarp },
      { poly: boxPoly(2.6, 0.05, 0.4, new Vector3(0, 1.7, -0.6)), pieces: 1, color: red },
    ],
  });
  D.define({
    id: 'lpg', hp: 22, density: 50, surface: 'metal', exterior: paint, interior: steel,
    explosive: { radius: 7.5, damage: 130 },
    parts: [
      { poly: cylinderPoly(0.26, 0.78, 12, new Vector3(0, 0.42, 0)), pieces: 6, color: [0.9, 0.32, 0.05] },
      { poly: cylinderPoly(0.13, 0.16, 8, new Vector3(0, 0.89, 0)), pieces: 1, color: [0.75, 0.78, 0.8] },
    ],
  });
}
