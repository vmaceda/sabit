// Writes the game's own stage plan to a file Blender can read, so both show the same place.
//   node blender-kit/blender/export_stage.mjs intramuros 2 stage.json     one stage
//   node blender-kit/blender/export_stage.mjs intramuros modules modules.json   every block by itself
// Needs Node 22.6 or newer. Positions stay in the game's axes: metres, Y up, north is -Z.
import { writeFileSync } from 'node:fs';
import { mulberry32 } from '../../src/core/math.ts';
import { CELL, CELLS, STEP, centre } from '../../src/world/stages/Grid.ts';
import { Kit } from '../../src/world/stages/Kit.ts';
import { LOCATIONS, plan } from '../../src/world/stages/index.ts';

const [id = 'intramuros', what = '2', out = 'stage.json'] = process.argv.slice(2);
const place = LOCATIONS[id];
if (!place) throw new Error(`Unknown stage: ${id}`);
const round = (_, v) => (typeof v === 'number' ? Math.round(v * 1000) / 1000 : v);
const save = (data) => { writeFileSync(out, JSON.stringify(data, round)); console.log(out); };

/** Walks from base to base that share no block on the way, shortest first. */
function routes({ layout, nav, kit }) {
  const at = (c, r) => r * CELLS + c;
  const S = at(layout.baseA, CELLS - 1);
  const T = layout.baseB;
  const next = (i) => layout.cells[i].sides.flatMap((s, k) => (s === 'wall' ? [] : [i + STEP[k][0] + STEP[k][1] * CELLS]));
  // Unit flow over blocks that may be entered once: search, then undo wrong turns.
  const flow = new Set();
  const used = (i) => i !== S && i !== T && [...flow].some((f) => f.endsWith(`>${i}`));
  for (;;) {
    const from = new Map([[`${S}o`, null]]);
    const queue = [`${S}o`];
    for (let q = 0; q < queue.length && !from.has(`${T}i`); q++) {
      const state = queue[q];
      const i = parseInt(state, 10);
      const go = (s) => { if (!from.has(s)) { from.set(s, state); queue.push(s); } };
      if (state.endsWith('o')) {
        for (const n of next(i)) if (!flow.has(`${i}>${n}`)) go(`${n}i`);
        if (used(i)) go(`${i}i`);
      } else {
        if (!used(i)) go(`${i}o`);
        for (const n of next(i)) if (flow.has(`${n}>${i}`)) go(`${n}o`);
      }
    }
    if (!from.has(`${T}i`)) break;
    for (let b = `${T}i`; from.get(b); b = from.get(b)) {
      const a = from.get(b);
      const [x, y] = [parseInt(a, 10), parseInt(b, 10)];
      if (x === y) continue;
      if (a.endsWith('o') && b.endsWith('i')) flow.add(`${x}>${y}`); else flow.delete(`${y}>${x}`);
    }
  }
  const mid = (list) => list[Math.floor(list.length / 2)];
  const walks = [...flow].filter((f) => f.startsWith(`${S}>`)).map((f) => {
    const cells = [S];
    for (let i = parseInt(f.split('>')[1], 10); i !== T; i = parseInt([...flow].find((g) => g.startsWith(`${i}>`)).split('>')[1], 10)) cells.push(i);
    cells.push(T);
    const stops = [mid(kit.spawns[0])];
    for (let k = 1; k < cells.length; k++) {
      const [a, b] = [layout.cells[cells[k - 1]], layout.cells[cells[k]]];
      stops.push({ x: (centre(a.c) + centre(b.c)) / 2, y: 0, z: (centre(a.r) + centre(b.r)) / 2 });
    }
    stops.push(mid(kit.spawns[1]));
    const line = [stops[0]];
    for (let k = 1; k < stops.length; k++) {
      const [a, b] = [stops[k - 1], stops[k]].map((p) => nav.nearest(p.x, p.z));
      line.push(...nav.path(a, b), b);
    }
    const metres = line.slice(1).reduce((s, p, i) => s + Math.hypot(p.x - line[i].x, p.z - line[i].z), 0);
    return { metres, line: line.map((p) => [p.x, p.z]) };
  });
  return walks.sort((a, b) => a.metres - b.metres);
}

const dump = (k) => ({ items: k.items, solids: k.solids, props: k.props, vehicles: k.vehicles, signs: k.signs, wires: k.wires, lights: k.lights, hooks: k.hooks, perches: k.perches, covers: k.covers, spawns: k.spawns });

if (what !== 'modules') {
  const p = plan(id, Number(what));
  save({ location: id, name: place.name, seed: p.seed, look: p.look, looks: place.looks, layout: p.layout, footprint: place.footprint, report: p.report, routes: routes(p), ...dump(p.kit) });
} else {
  const R = 'road'; const L = 'path'; const W = 'wall';
  const sides = {
    base: [W, L, R, L], street: [R, L, R, W], arcade: [R, W, R, L], corner: [W, R, R, L], 'corner-garden': [W, R, R, L], tee: [R, R, R, W], 'tee-well': [R, R, R, W],
    crossing: [R, R, R, R], 'crossing-monument': [R, R, R, R], houses: [L, W, L, W], patio: [W, L, L, L], zaguan: [L, L, L, L], plaza: [L, R, L, W], puente: [R, L, R, W],
  };
  const inside = (p, x0, x1, z0, z1) => p.x >= x0 && p.x <= x1 && p.z >= z0 && p.z <= z1;
  const cut = (k, x0, x1, z0, z1, ox, oz, long = 160) => {
    const move = (p) => ({ ...p, x: p.x - ox, z: p.z - oz });
    const own = (list) => list.filter((p) => inside(p, x0, x1, z0, z1)).map(move);
    return {
      items: own(k.items.filter((i) => i.w < long && !(i.shape === 'box' && i.material.startsWith('facade')))), hooks: own(k.hooks), perches: own(k.perches), covers: own(k.covers), props: own(k.props), vehicles: own(k.vehicles),
      spawns: k.spawns.map(own), lights: own(k.lights), wires: [], signs: own(k.signs), solids: own(k.solids),
    };
  };
  const empty = [W, W, W, W];
  const modules = [];
  // One block in an otherwise empty stage, then cut out. The landmark is always there.
  for (const m of place.modules.filter((v) => v.role !== 'landmark')) {
    const kit = new Kit(mulberry32(11));
    const [c, r] = m.role === 'base' ? [2, 0] : [2, 3];
    const s = sides[m.name];
    if (!m.fits(s)) throw new Error(`${m.name} does not fit ${s}`);
    place.assemble(kit, { cells: [{ c, r, module: m.name, sides: s }], gate: 1, postern: 2, baseA: 2, baseB: 2 });
    const x = centre(c); const z = centre(r); const h = CELL / 2;
    modules.push({ name: m.name, role: m.role, cells: 1, size: [CELL, CELL], sides: s, ...cut(kit, x - h, x + h, z - h, z + h, x, z) });
  }
  const kit = new Kit(mulberry32(11));
  place.assemble(kit, { cells: [], gate: 1, postern: 2, baseA: 1, baseB: 1 });
  const x = centre(1) + CELL / 2;
  modules.unshift({ name: 'landmark', role: 'landmark', cells: 2, size: [CELL * 2, CELL], sides: [R, W, R, W], postern: [L, W, L, W], ...cut(kit, x - CELL, x + CELL, -CELL / 2, CELL / 2, x, 0) });
  // The city wall is one long piece in the game; here it is a 32 m length and a corner.
  const wall = cut(kit, -90, 90, -90, 90, 0, 0, 180).items.filter((i) => i.z < -76);
  const clip = (i, x0, x1) => {
    const a = Math.max(i.x - i.w / 2, x0); const b = Math.min(i.x + i.w / 2, x1);
    return b - a > 0.05 ? [{ ...i, x: (a + b) / 2, w: b - a }] : [];
  };
  modules.push({ name: 'edge', role: 'edge', cells: 0, size: [CELL, 9], sides: empty, items: wall.filter((i) => i.yaw === 0).flatMap((i) => clip(i, -16, 16)).map((i) => ({ ...i, z: i.z + 84 })), hooks: [], perches: [], props: [], vehicles: [], spawns: [[], []] });
  modules.push({ name: 'edge corner', role: 'edge', cells: 0, size: [CELL, CELL], sides: empty, items: [...cut(kit, -90, 90, -90, 90, 0, 0, 180).items.filter((i) => i.yaw === 0 && i.z < -76).flatMap((i) => clip(i, 58, 89)).map((i) => ({ ...i, x: i.x - 73, z: i.z + 73 })), ...cut(kit, -90, 90, -90, 90, 0, 0, 180).items.filter((i) => i.yaw === 0 && i.z < -76).flatMap((i) => clip(i, -89, -58)).filter((i) => i.shape === 'box').map((i) => ({ ...i, x: -(i.z + 73), z: -(-i.x - 73), w: i.d, d: i.w }))], hooks: [], perches: [], props: [], vehicles: [], spawns: [[], []] });
  save({ location: id, name: place.name, cell: CELL, footprint: place.footprint, modules });
}
