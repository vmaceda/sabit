// Turns the finished blocks of a location into what the game loads: one model file, its textures, and the plan data.
//   npm i @gltf-transform/core @gltf-transform/extensions @gltf-transform/functions meshoptimizer draco3dgltf   (in any folder)
//   NODE_PATH=<that folder>/node_modules node blender-kit/blender/pack_stage.mjs vigan
// Writes src/assets/stages/<id>.glb, src/assets/stages/<id>/*.webp and src/world/stages/data/<id>.json.
import { createRequire } from 'node:module';
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const need = createRequire(`${process.env.NODE_PATH ?? process.cwd()}/x.js`);
const { NodeIO, Document } = need('@gltf-transform/core');
const { ALL_EXTENSIONS, EXTMeshoptCompression } = need('@gltf-transform/extensions');
const { getBounds } = need('@gltf-transform/core');
const { compactPrimitive, copyToDocument, dedup, prune, quantize, reorder, weld } = need('@gltf-transform/functions');
const { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } = need('meshoptimizer');
const draco = need('draco3dgltf');

const id = process.argv[2];
const kit = path.resolve(import.meta.dirname, '..', 'stages', id);
const game = path.resolve(import.meta.dirname, '..', '..', 'src');
const stage = JSON.parse(readFileSync(path.join(kit, 'stage.json'), 'utf8'));
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'draco3d.decoder': await draco.createDecoderModule(), 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder,
});

const r3 = (v) => Math.round(v * 1000) / 1000 || 0;
/** Yaw, then rx, then rz: the order the game turns its solids in. Boxes look the same after half a turn, so those are dropped. */
function angles([x, y, z, w]) {
  const m13 = 2 * (x * z + w * y); const m33 = 1 - 2 * (x * x + y * y); const m23 = 2 * (y * z - w * x);
  const m21 = 2 * (x * y + w * z); const m22 = 1 - 2 * (x * x + z * z);
  const half = (a) => { const b = a - Math.PI * Math.round(a / Math.PI); return Math.abs(b) < 1e-3 ? 0 : r3(b); };
  // A box looks the same after half a turn, but then it leans the other way.
  const yaw = Math.atan2(m13, m33);
  const lean = Math.round(yaw / Math.PI) % 2 ? -1 : 1;
  return [half(yaw), lean * half(Math.asin(Math.max(-1, Math.min(1, -m23)))) || 0, lean * half(Math.atan2(m21, m22)) || 0];
}
const heading = ([x, y, z, w]) => r3(Math.atan2(2 * (x * z + w * y), 1 - 2 * (x * x + y * y)));

const out = new Document();
const scene = out.createScene(id);
const buffer = out.createBuffer();
/** Height of the eaves where the blocks give a pitched roof one plain box. */
const EAVES = { vigan: 7.6 }[id];
/** Intramuros is drawn by the game itself. Only what blows up there comes from the kit. */
const ONLY = { intramuros: ['supply_truck', 'genset'] }[id];
/** Tinted enamel in all but name: it needs no pictures. */
const RENAME = ONLY ? { lime_plaster: 'paint' } : {};
const materials = new Map();

/** Reads one file of the kit: adds its levels of detail to the pack and returns its marks and collision shapes. */
async function take(file, name, levels) {
  const doc = await io.read(path.join(kit, file));
  const data = { solids: [], marks: {} };
  // No pictures in the pack: every file names the same ones, and the game loads them once.
  for (const t of doc.getRoot().listTextures()) t.dispose();
  for (const node of doc.getRoot().listNodes()) {
    const n = node.getName();
    const t = node.getTranslation().map(r3);
    const [kind, surface] = n.split('_');
    if (kind === 'COL') {
      const s = node.getScale().map((v) => r3(Math.abs(v)));
      data.solids.push([surface, node.getMesh().getName().includes('round') ? 1 : 0, ...t, ...s, ...angles(node.getRotation())]);
    } else if (kind === 'LIGHT') {
      const { color, power, reach } = node.getExtras();
      (data.marks.LIGHT ??= []).push([...t, color.map(r3), power, reach]);
    } else if (['HOOK', 'PERCH', 'COVER', 'SPAWN'].includes(kind)) (data.marks[kind] ??= []).push(t);
    else if (kind === 'VEHICLE') (data.marks.VEHICLE ??= []).push([node.getExtras().kind, ...t, heading(node.getRotation())]);
    else if (/_LOD\d$/.test(n) && levels.includes(+n.at(-1))) {
      const mesh = node.getMesh();
      if (id === 'ocean_park' && n.endsWith('_LOD1')) data.tanks = windows(mesh);
      const map = copyToDocument(out, doc, [mesh]);
      const copy = map.get(mesh);
      for (const p of copy.listPrimitives()) {
        const m = p.getMaterial();
        m.setName(RENAME[m.getName()] ?? m.getName());
        const known = materials.get(m.getName());
        if (known) p.setMaterial(known); else materials.set(m.getName(), m);
      }
      scene.addChild(out.createNode(`${name}:${n.at(-1)}`).setMesh(copy));
    }
  }
  return data;
}

/** The panes of the tanks in the walls: lowest and highest corner, then the way they look, and 0. A pane is one rectangle, so each of its triangles spans all of it. */
function windows(mesh) {
  const out = new Map();
  for (const p of mesh.listPrimitives()) {
    if (p.getMaterial().getName() !== 'glass') continue;
    const [at, face, index] = [p.getAttribute('POSITION'), p.getAttribute('NORMAL'), p.getIndices()];
    for (let i = 0; i < index.getCount(); i += 3) {
      const v = [0, 1, 2].map((k) => at.getElement(index.getScalar(i + k), []));
      const [lo, hi] = [Math.min, Math.max].map((f) => [0, 1, 2].map((a) => r3(f(...v.map((q) => q[a])))));
      if (Math.abs(hi[1] - lo[1] - 2.95) > 0.02 || Math.max(hi[0] - lo[0], hi[2] - lo[2]) < 1.5 || Math.min(hi[0] - lo[0], hi[2] - lo[2]) > 0.01) continue;
      const n = face.getElement(index.getScalar(i), []);
      out.set([...lo, ...hi].join(), [...lo, ...hi, Math.round(n[0]), Math.round(n[2]), 0]);
    }
  }
  return [...out.values()];
}

/** A pitched roof is two slabs over a core, not a box people could stand on in mid-air. Its ridge runs along the box's own x. */
function pitched(rows, perches) {
  if (EAVES === undefined) return rows;
  const roofs = rows.filter(([, , , y, , , hy, hz, , rx, rz]) => Math.abs(y - hy - EAVES) < 0.02 && hz >= 1.5 && hy > 0.5 && !rx && !rz);
  // The best two of a block make lookouts: one standing astride the ridge.
  for (const [, , x, y, z, , hy] of [...roofs].sort((a, b) => b[5] * b[7] - a[5] * a[7] || a[2] - b[2] || a[4] - b[4]).slice(0, 2)) perches.push([x, r3(y + hy + 0.12), z]);
  return rows.flatMap((row) => {
    if (!roofs.includes(row)) return [row];
    const [surface, , x, y, z, hx, hy, hz, yaw] = row;
    const pitch = Math.atan2(hy * 2, hz);
    const reach = hz + 0.35;
    const slabs = [-1, 1].map((s) => {
      const off = (s * reach) / 2;
      return [surface, 0, r3(x + off * Math.sin(yaw)), r3(y + hy - (reach / 2) * Math.tan(pitch)), r3(z + off * Math.cos(yaw)), hx, 0.1, r3(reach / 2 / Math.cos(pitch)), yaw, r3(s * pitch), 0];
    });
    return [[surface, 0, x, r3(y - hy / 2), z, hx, r3(hy / 2), r3(hz * 0.45), yaw, 0, 0], ...slabs];
  });
}

/** Gables of the houses on stilts, as the plan has them: middle, half sizes, yaw. */
const GABLES = { laot: 1, palawan: 1, terraces: 1 }[id] ? Object.fromEntries(JSON.parse(readFileSync(path.join(kit, 'blockout', 'modules.json'), 'utf8')).modules.map((m) => [m.name, m.items.filter((i) => i.shape === 'prism')])) : {};

/** Their solids are plain boxes in the kit. Here each becomes two slopes over a core, with a lookout astride the best two ridges and something to hook on to at the ends. */
function gabled(name, rows, marks, low) {
  const roofs = [];
  const out = rows.flatMap((row) => {
    const [surface, , x, y, z, hx, hy, hz, yaw] = row;
    const g = (GABLES[name] ?? []).find((i) => Math.hypot(i.x - x, i.z - z) < 0.05 && Math.abs(i.y - y) < 0.6 );
    if (!g || hy < 0.4) return [row];
    // The ridge runs along the prism's own x.
    const [half, long, up, base] = [g.d / 2, g.w / 2, g.h, g.y - g.h / 2];
    const [c, s] = [Math.cos(g.yaw), Math.sin(g.yaw)];
    /** Along the ridge, up, and down the slope. */
    const at = (a, h, b) => [r3(g.x + a * c + b * s), r3(base + h), r3(g.z - a * s + b * c)];
    roofs.push({ at, up, long, size: half * long });
    const slope = Math.atan2(up, half);
    return [[surface, 0, ...at(0, up * 0.3, 0), r3(long * 0.94), r3(up * 0.3), r3(half * 0.55), r3(g.yaw), 0, 0],
      ...[-1, 1].map((k) => [surface, 0, ...at(0, up * 0.5 - 0.02, k * half * 0.5), r3(long), 0.08, r3(Math.hypot(half, up) / 2), r3(g.yaw), r3(k * slope), 0])];
  });
  if (low) for (const r of roofs) (marks.HOOK ??= []).push(...[-1, 1].map((k) => r.at(k * r.long * 0.9, r.up + 0.05, 0)));
  roofs.sort((a, b) => b.size - a.size);
  return { rows: out, perches: roofs.slice(0, 2).map((r) => r.at(0, r.up + 0.12, 0)) };
}

/** Something to hook on to near the top of every crag, on the side of the street. */
function crags(rows, marks) {
  const inside = ([x, y, z]) => rows.some(([, , a, b, c, hx, hy, hz, yaw]) => {
    const [dx, dz] = [x - a, z - c];
    return Math.abs(y - b) < hy && Math.abs(dx * Math.cos(yaw) - dz * Math.sin(yaw)) < hx && Math.abs(dx * Math.sin(yaw) + dz * Math.cos(yaw)) < hz;
  });
  for (const [surface, , x, y, z, hx, hy, hz, yaw, rx, rz] of rows) {
    if (surface !== 'concrete' || rx || rz || y + hy < 7 || hx > 7 || hz > 7) continue;
    const spots = [[1, 0, hx], [-1, 0, hx], [0, 1, hz], [0, -1, hz]].map(([a, b, h]) => [r3(x + (a * Math.cos(yaw) + b * Math.sin(yaw)) * (h + 0.2)), r3(y + hy - 0.4), r3(z + (-a * Math.sin(yaw) + b * Math.cos(yaw)) * (h + 0.2))]);
    const open = spots.filter((p) => !inside(p) && Math.abs(p[2]) < 15.8 && (Math.abs(p[0]) < 15.8 || Math.abs(x) > 16)).sort((p, q) => Math.hypot(p[0], p[2]) - Math.hypot(q[0], q[2]))[0];
    if (open) (marks.HOOK ??= []).push(open);
  }
}

/** These were blown up lying along x with the nose at -x. In the game a vehicle points along +z. */
const ALONG_X = ['supply_truck', 'tour_van', 'delivery_truck', 'canal_barge', 'bus', 'gas_tank_trailer'];
const quarter = (m) => m.map((v, i) => (i % 4 === 0 ? m[i + 2] : i % 4 === 2 ? -m[i - 2] : v));

async function wreck(name) {
  let flying = 0;
  const doc = await io.read(path.join(kit, 'blast', `${name}_wreck.glb`));
  for (const t of doc.getRoot().listTextures()) t.dispose();
  for (const node of doc.getRoot().listNodes()) {
    if (!node.getMesh()) continue;
    const copy = copyToDocument(out, doc, [node.getMesh()]).get(node.getMesh());
    // Loose planks: those that stay near are the heap that is left, the others fly.
    const plank = node.getName().match(/_plank_(\d+)$/);
    const at = getBounds(node);
    const [x, z] = [0, 2].map((i) => (at.min[i] + at.max[i]) / 2);
    const label = !plank ? node.getName() : Math.hypot(x, z) < 2.4 ? `${name}_hull` : `${name}_panel_${++flying}`;
    scene.addChild(out.createNode(`wreck:${label}`).setMesh(copy).setMatrix(ALONG_X.includes(name) ? quarter(node.getWorldMatrix()) : node.getWorldMatrix()));
  }
}

const SIDES = ['N', 'E', 'S', 'W'];
/** Pens, nozzles and falls stand in the plan alone. */
const zoo = id === 'manila_zoo' ? Object.fromEntries(JSON.parse(readFileSync(path.join(kit, 'blockout', 'modules.json'), 'utf8')).modules.map((m) => [m.name, m])) : null;
const data = { modules: {}, pieces: {}, props: {}, vehicles: (stage.vehicles ?? []).map((v) => v.name) };
for (const m of ONLY ? [] : stage.modules) {
  const { solids, marks, tanks = [] } = await take(m.file, m.name, m.role === 'edge' ? [1, 2] : [0, 1, 2]);
  const perches = marks.PERCH ?? [];
  const { rows, perches: ridges } = gabled(m.name, solids, marks, id === 'laot' && m.role !== 'edge');
  if (m.role !== 'edge' && m.role !== 'base') perches.push(...ridges);
  if (id === 'palawan' && m.role !== 'edge') crags(solids, marks);
  // Upland thatch runs to a point; a drum round it would stop people in clear air.
  if (id === 'terraces') for (const r of rows) if (r[1] === 1 && r[5] > 2) { r[1] = 2; r[5] = r[7] = r3(r[5] * 0.92); }
  const shapes = pitched(rows, m.role === 'edge' || m.role === 'base' ? [] : perches);
  data.modules[m.name] = {
    role: m.role, sides: SIDES.map((s) => m.sockets[s]), weight: m.often.weight ?? 1, solids: shapes,
    hooks: marks.HOOK ?? [], perches, covers: marks.COVER ?? [], spawns: marks.SPAWN ?? [], lights: marks.LIGHT ?? [],
    props: m.props, vehicles: (m.vehicles ?? []).map(([kind, x, z, yaw, y = 0]) => [kind, x, y, z, yaw]),
  };
  if (zoo) for (const k of ['pens', 'jets', 'falls']) if (zoo[m.name]?.[k]) data.modules[m.name][k] = zoo[m.name][k];
  if (id === 'ocean_park') {
    // The great tank stands in two halves, left and right of its tunnel.
    data.modules[m.name].tanks = [...tanks, ...(m.role === 'landmark' ? [[-9.4, 0, -12.2, 13.2, 7.6, 12.2, 0, 0, 1], [18.8, 0, -12.2, 23, 7.6, 12.2, 0, 0, 1]] : [])];
  }

}
for (const p of ONLY ? [] : stage.pieces) data.pieces[p.name] = (await take(p.file, p.name, p.name === 'skyline' ? [1] : [0, 1])).solids;
for (const p of stage.props) {
  if (ONLY && !ONLY.includes(p.name)) continue;
  const { solids } = await take(p.file, p.name, [0, 1]);
  data.props[p.name] = { does: p.does, size: p.footprint_m, solids };
  // What is left of a vehicle: a hull and the panels that fly off.
  if (existsSync(path.join(kit, 'blast', `${p.name}_wreck.glb`))) await wreck(p.name);
}
// Coordinates run over many repeats of a texture. Shrunk to -1..1 they fit in 16 bits; the game's textures repeat UV_SPAN times to make up for it.
const UV_SPAN = 32;
/** Rounded a little for a location with more loose shapes than the rest: to 16 mm of a 1 m texture. */
const COARSE = { abo: 16, laot: 16, palawan: 16, terraces: 16, treetops: 32, megamall: 16, ali_mall: 16, glorietta: 16, mall_of_asia: 16, bgc: 16, ocean_park: 16, manila_zoo: 16 }[id] ?? 1;
for (const mesh of out.getRoot().listMeshes()) for (const p of mesh.listPrimitives()) {
  const uv = p.getAttribute('TEXCOORD_0');
  if (!uv) continue;
  if (/^(metal|paint|glow|glow_red|lava|dark|rubber|cloth|clay|tower|water|car_paint|chrome|car_glass|lit|glass|tank_water)$/.test(p.getMaterial().getName())) { p.setAttribute('TEXCOORD_0', null); continue; }
  const a = uv.getArray();
  // Whole repeats can go: only the fraction shows.
  const low = [Math.floor(uv.getMinNormalized([])[0]), Math.floor(uv.getMinNormalized([])[1])];
  const high = uv.getMaxNormalized([]);
  const mid = /^(laundry|fish)$/.test(p.getMaterial().getName()) ? [0, 0] : [0, 1].map((k) => Math.round((low[k] + high[k]) / 2));      // washing: numbers for the wind, not a picture
  const b = new Int16Array(a.length);
  const step = /^(mall_shops|laundry|fish)$/.test(p.getMaterial().getName()) ? 1 : COARSE;       // a picture must not slide, nor a fish off its round
  for (let i = 0; i < a.length; i++) {
    const v = (a[i] - mid[i % 2]) / UV_SPAN;
    if (Math.abs(v) > 1) throw new Error(`${mesh.getName()}: texture runs over more than ${UV_SPAN * 2} repeats`);
    const fine = i % 2 && p.getMaterial().getName() === 'laundry' ? 32767 / UV_SPAN / 32 : step;             // how far a point hangs, to 3 cm
    b[i] = Math.round(Math.round((v * 32767) / fine) * fine);
  }
  p.setAttribute('TEXCOORD_0', out.createAccessor().setType('VEC2').setArray(b).setNormalized(true).setBuffer(buffer));
}
/** Laid on straight from the sides and from above: the game works these out from where a point is (`PLACED` in StageModels.ts). */
const PLACED = { abo: /^(volcanic_ash|lava_rock|scorched_plaster|adobe_block|viaduct_concrete)$/, palawan: /^(karst_limestone|coral_sand)$/, terraces: /^(trodden_earth|karst_limestone)$/ }[id];
if (PLACED) for (const mesh of out.getRoot().listMeshes()) for (const p of mesh.listPrimitives()) if (PLACED.test(p.getMaterial().getName())) p.setAttribute('TEXCOORD_0', null);
for (const e of out.getRoot().listExtensionsUsed()) e.dispose();
for (const a of out.getRoot().listAccessors()) a.setBuffer(buffer);
for (const b of out.getRoot().listBuffers()) if (b !== buffer) b.dispose();
await out.transform(prune({ keepAttributes: true }), dedup({ keepUniqueNames: true }), weld());
/** Drifts are finer than they need to be where they lie smooth. Their rims stay as they are, or the blocks would gape. */
const SMOOTH = { abo: /^volcanic_ash$/, laot: /^water$/, palawan: /^(coral_sand|water)$/, terraces: /^trodden_earth$/, treetops: /^none$/, manila_zoo: /^none$/ }[id];
if (SMOOTH) {
  await MeshoptSimplifier.ready;
  /** Rock cut by the weather keeps more of its shape. */
  const ROCK = { palawan: /^karst_limestone$/, manila_zoo: /^rockwork$/ }[id];
  for (const mesh of out.getRoot().listMeshes()) for (const p of mesh.listPrimitives()) {
    const c = p.getAttribute('COLOR_0');
    const rock = ROCK?.test(p.getMaterial().getName());
    const drift = SMOOTH.test(p.getMaterial().getName());
    if (c) {                                               // shades a little apart become the same: that packs far better
      const top = c.getNormalized() ? (c.getArray() instanceof Uint16Array ? 65535 : 255) : 1;
      const steps = drift ? 32 : { laot: 17, palawan: 17, treetops: 17, manila_zoo: 17 }[id] ?? 51;      // fewer shades where there are many loose boards and leaves: each has one of its own
      const shades = c.getArray().map((v) => { const q = Math.min(1, Math.round((v / top) * steps) / steps); return top === 1 ? q : Math.round(q * top); });
      c.setArray(shades);
    }
    if (!drift && !rock) continue;
    const index = p.getIndices();
    const [few] = MeshoptSimplifier.simplify(Uint32Array.from(index.getArray()), Float32Array.from(p.getAttribute('POSITION').getArray()), 3, Math.floor(index.getCount() * (rock ? 0.5 : 0.25) / 3) * 3, rock ? (id === 'palawan' ? 0.06 : 0.03) : 0.035, ['LockBorder', 'ErrorAbsolute']);
    index.setArray(few);
  }
}
for (const mesh of out.getRoot().listMeshes()) for (const p of mesh.listPrimitives()) compactPrimitive(p);
await out.transform(prune({ keepAttributes: true }), reorder({ encoder: MeshoptEncoder }), quantize({ quantizePosition: SMOOTH ? 13 : 14, quantizeNormal: 8, pattern: /^(POSITION|NORMAL|COLOR_0)$/ }));
out.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });

const assets = path.join(game, 'assets', 'stages');
mkdirSync(path.join(assets, id), { recursive: true });
mkdirSync(path.join(game, 'world', 'stages', 'data'), { recursive: true });
const bytes = await io.writeBinary(out);
writeFileSync(path.join(assets, `${id}.glb`), bytes);
for (const f of readdirSync(path.join(kit, 'textures'))) if (/\.webp$/.test(f) && (!ONLY || [...materials.keys()].some((m) => f.startsWith(`${m}_`)))) copyFileSync(path.join(kit, 'textures', f), path.join(assets, id, f));
const json = JSON.stringify(data);
if (!ONLY) writeFileSync(path.join(game, 'world', 'stages', 'data', `${id}.json`), json);
console.log(id, 'model', bytes.length, 'data', json.length, 'materials', [...materials.keys()].join(' '), existsSync(assets));
