// Writes what the game models of a location are made from: every block once, with all its openings, and the plans of the first stages.
//   node blender-kit/blender/export_kit.mjs intramuros kit.json 100
// Needs Node 22.6 or newer. Positions stay in the game's axes: metres, Y up, north is -Z.
import { writeFileSync } from 'node:fs';
import { mulberry32 } from '../../src/core/math.ts';
import { CELL, CELLS, centre } from '../../src/world/stages/Grid.ts';
import { Kit } from '../../src/world/stages/Kit.ts';
import { LOCATIONS, plan } from '../../src/world/stages/index.ts';

const [id = 'intramuros', out = 'kit.json', many = '100'] = process.argv.slice(2);
const place = LOCATIONS[id];
if (!place) throw new Error(`Unknown stage: ${id}`);
const [R, L, W] = ['road', 'path', 'wall'];

/** Remembers how much was there before the streets were dressed. The dressing starts with a shuffle. */
class Marked extends Kit {
  shuffle(list) {
    this.mark ??= Object.fromEntries(['items', 'props', 'vehicles', 'wires', 'covers', 'solids', 'lights', 'hooks'].map((k) => [k, this[k].length]));
    return super.shuffle(list);
  }
}
const before = (k, key) => (k.mark ? k[key].slice(0, k.mark[key]) : k[key]);
const after = (k, key) => (k.mark ? k[key].slice(k.mark[key]) : []);

// ------------------------------------------------------------------ blocks, each with every opening it can have
const open = {
  base: [L, L, R, L], street: [R, L, R, L], arcade: [R, L, R, L], puente: [R, L, R, L], corner: [L, R, R, L], 'corner-garden': [L, R, R, L], tee: [R, R, R, L], 'tee-well': [R, R, R, L],
  crossing: [R, R, R, R], 'crossing-monument': [R, R, R, R], houses: [L, L, L, L], patio: [L, L, L, L], zaguan: [L, L, L, L], plaza: [R, R, R, R],
};
open.base[0] = W;
const cut = (k, x0, x1, z0, z1, ox, oz, long = 160) => {
  const inside = (p) => p.x >= x0 && p.x <= x1 && p.z >= z0 && p.z <= z1;
  const own = (key) => before(k, key).filter(inside).map((p) => ({ ...p, x: p.x - ox, z: p.z - oz }));
  const shift = (p) => ({ ...p, x: p.x - ox, z: p.z - oz });
  return {
    items: own('items').filter((i) => i.w < long && !(i.shape === 'box' && i.material.startsWith('facade'))), hooks: own('hooks'), perches: k.perches.filter(inside).map(shift), covers: own('covers'), props: own('props'),
    vehicles: [], spawns: k.spawns.map((l) => l.filter(inside).map(shift)), lights: own('lights'), signs: k.signs.filter(inside).map(shift),
    wires: before(k, 'wires').filter((w) => inside(w.a) && inside(w.b)).map((w) => ({ ...w, a: shift(w.a), b: shift(w.b) })), solids: own('solids').filter((s) => s.hx < 80),
  };
};
const modules = [];
for (const m of place.modules.filter((v) => v.role !== 'landmark')) {
  const [c, r] = m.role === 'base' ? [2, 0] : [2, 3];
  const sides = open[m.name];
  if (!sides) throw new Error(`No openings given for ${m.name}`);
  const teams = m.role === 'base' ? ['a', 'b'] : [''];
  for (const t of teams) {
    const kit = new Marked(mulberry32(11));
    const row = t === 'a' ? CELLS - 1 : r;
    // The base of team A looks north, so its plan is turned round to face south like the other.
    const s = t === 'a' ? [R, L, W, L] : sides;
    place.assemble(kit, { cells: [{ c, r: row, module: m.name, sides: s }], gate: 1, postern: 2, baseA: 2, baseB: 2 });
    const [x, z, h] = [centre(c), centre(row), CELL / 2];
    modules.push({ name: t ? `${m.name}-${t}` : m.name, role: m.role, weight: m.weight, cells: 1, size: [CELL, CELL], sides: s, ...cut(kit, x - h, x + h, z - h, z + h, x, z) });
  }
}
const kit = new Marked(mulberry32(11));
place.assemble(kit, { cells: [], gate: 1, postern: 2, baseA: 1, baseB: 1 });
const x = centre(1) + CELL / 2;
modules.unshift({ name: 'landmark', role: 'landmark', cells: 2, size: [CELL * 2, CELL], sides: [R, W, R, W], postern: [L, W, L, W], ...cut(kit, x - CELL, x + CELL, -CELL / 2, CELL / 2, x, 0) });

// ------------------------------------------------------------------ stages
const stages = {};
for (let seed = 1; seed <= Number(many); seed++) {
  const p = plan(id, seed);
  const k = new Marked(mulberry32(0));
  // The same plan again, to know which props belong to the streets rather than to a block.
  const hash = (s, salt) => Math.imul((s ^ (salt * 0x9e3779b1)) >>> 0, 0x85ebca6b) >>> 0;
  const again = new Marked(mulberry32(hash(p.seed, 2)));
  place.assemble(again, p.layout);
  if (again.props.length !== p.kit.props.length) throw new Error(`Seed ${seed}: the plan did not repeat`);
  const { gate, postern, baseA, baseB, cells } = p.layout;
  stages[seed] = {
    built: p.seed, look: p.look.id, gate, postern, baseA, baseB, cells: cells.map((q) => [q.module, q.sides.map((s) => s[0]).join('')]),
    props: after(again, 'props').map((q) => [q.id, q.x, q.y, q.z, q.yaw]), vehicles: again.vehicles.map((q) => [q.kind, q.x, q.z, q.yaw, q.style]),
    wires: after(again, 'wires').map((w) => [w.a.x, w.a.y, w.a.z, w.b.x, w.b.y, w.b.z, w.sag, w.flags]), lamps: after(again, 'items').filter((i) => i.material === 'steel' && i.h > 3).map((i) => [i.x, i.z]),
    report: p.report,
  };
}
const far = kit.items.filter((i) => i.shape === 'box' && (i.material.startsWith('facade') || (i.material === 'concrete#nocast' && Math.max(Math.abs(i.x), Math.abs(i.z)) > 120)));
const round = (_, v) => (typeof v === 'number' ? Math.round(v * 1000) / 1000 : v);
writeFileSync(out, JSON.stringify({ location: id, name: place.name, cell: CELL, footprint: place.footprint, proven: place.proven, far, modules, stages }, round));
console.log(out, modules.length, 'blocks', Object.keys(stages).length, 'stages');
