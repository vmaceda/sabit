import assert from 'node:assert/strict';
import { mkdirSync, readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';
import { Vector3 } from 'three';

mkdirSync('node_modules/.sabit-test', { recursive: true });
const outfile = `${process.cwd()}/node_modules/.sabit-test/cover.mjs`;
await build({ stdin: { contents: "export * from './src/weapons/Cover'; export * from './src/core/Physics'; export * from './src/weapons/Projectiles'; export * from './src/weapons/WeaponDefs';", resolveDir: process.cwd(), loader: 'ts' }, bundle: true, format: 'esm', platform: 'node', outfile, external: ['three', '@dimforge/*'], logLevel: 'error' });
const { Physics, Layer, Projectiles, WEAPONS, propStuff } = await import(pathToFileURL(outfile).href);

/** Shoots at somebody ten metres off. Returns the damage that got there, or 0. */
async function shoot(weapon, put, breaks = false) {
  const physics = await Physics.create();
  const c = physics.addStaticBox({ x: 0, y: 1.5, z: 10 }, { x: 0.3, y: 0.5, z: 0.2 }, 'concrete', undefined, Layer.BOT);
  physics.tags.set(c.handle, { type: 'bot', botId: 1, head: false });
  const calls = { prop: 0, vehicle: 0, marks: 0, through: false };
  put?.(physics);
  physics.step(1 / 60);
  const shots = new Projectiles(physics, { damage: () => { calls.prop++; return breaks; }, props: [] }, { impact: () => calls.marks++ });
  let got = 0;
  shots.onBotHit = (h) => { got = h.damage; calls.through = h.throughCover; };
  shots.onVehicleHit = () => calls.vehicle++;
  const d = WEAPONS[weapon];
  shots.fire({ ...d, origin: new Vector3(0, 1.5, 0), direction: new Vector3(0, 0, 1), speed: d.projectileSpeed, owner: -1, side: 0, weapon, color: '#fff', width: 0.02 });
  for (let i = 0; i < 20; i++) shots.fixedUpdate(1 / 60);
  return { got, ...calls };
}
const wall = (surface, thick, stuff) => (p) => p.mark(p.addStaticBox({ x: 0, y: 1.5, z: 5 }, { x: 2, y: 1.5, z: thick / 2 }, surface), stuff);
const passes = async (put) => { const out = []; for (const w of ['kestrel', 'volk', 'ar15', 'summit']) if ((await shoot(w, put)).got > 0) out.push(w); return out.join(' '); };

test('what cover is made of and how thick it is decide what gets through', async () => {
  assert.equal(await passes(null), 'kestrel volk ar15 summit');
  assert.equal(await passes(wall('glass', 0.05)), 'kestrel volk ar15 summit');
  assert.equal(await passes(wall('wood', 0.1)), 'kestrel volk ar15 summit', 'a board wall');
  assert.equal(await passes(wall('wood', 0.25)), 'ar15 summit', 'thick timber');
  assert.equal(await passes(wall('wood', 1.1)), '', 'a stack of logs');
  assert.equal(await passes(wall('metal', 0.06)), 'ar15 summit', 'sheet steel');
  assert.equal(await passes(wall('concrete', 0.1)), 'summit', 'a thin partition');
  assert.equal(await passes(wall('concrete', 0.2)), '', 'a real wall');
  assert.equal(await passes(wall('wood', 1.1, propStuff('stall_table'))), 'kestrel volk ar15 summit', 'a market stall');
  assert.equal(await passes(wall('wood', 0.9, propStuff('sandbags'))), '', 'sandbags');
  assert.equal(await passes(wall('wood', 0.8, propStuff('marble_bench'))), '', 'stone, whatever its surface is called');
});

test('cover takes the sting out of a round, and two walls take more than one', async () => {
  const open = await shoot('ar15');
  const one = await shoot('ar15', wall('wood', 0.1));
  const two = await shoot('ar15', (p) => { wall('wood', 0.1)(p); p.addStaticBox({ x: 0, y: 1.5, z: 7 }, { x: 2, y: 1.5, z: 0.05 }, 'wood'); });
  assert.ok(open.got > one.got && one.got > two.got && two.got > open.got * 0.3, `${open.got} ${one.got} ${two.got}`);
  assert.equal(open.through, false);
  assert.equal(one.through, true);
  assert.equal(one.marks, 2, 'a hole on either side');
  assert.equal((await shoot('ar15', wall('glass', 0.05))).through, false, 'a pane is no cover');
});

test('a car stops a pistol, and lengthwise it stops a rifle', async () => {
  const car = (x, z) => (p) => { const c = p.addStaticBox({ x: 0, y: 1, z: 5 }, { x, y: 1, z }, 'metal'); p.tags.set(c.handle, { type: 'vehicle', surface: 'metal', vehicleId: 0 }); };
  assert.equal(await passes(car(2.2, 0.95)), 'ar15 summit');
  assert.equal(await passes(car(0.95, 2.2)), 'summit');
});

test('a prop of several shapes is hurt once by one round', async () => {
  const prop = (p) => { for (const z of [4, 4.6, 5.2]) { const c = p.addStaticBox({ x: 0, y: 1.5, z }, { x: 1, y: 1, z: 0.1 }, 'wood', undefined, Layer.PROP); p.tags.set(c.handle, { type: 'prop', surface: 'wood', propId: 0 }); } };
  const r = await shoot('ar15', prop);
  assert.equal(r.prop, 1);
  assert.ok(r.got > 0);
});

test('a slanted path through a wall is a longer one', async () => {
  const turned = { x: 0, y: Math.sin(0.55), z: 0, w: Math.cos(0.55) };
  assert.ok((await shoot('ar15', wall('wood', 0.25))).got > 0);
  assert.equal((await shoot('ar15', (p) => p.addStaticBox({ x: 0, y: 1.5, z: 5 }, { x: 2, y: 1.5, z: 0.125 }, 'wood', turned))).got, 0);
});

test('every solid thing to hide behind has a say in what it is made of', () => {
  const plain = new Set(['lava_boulder', 'concrete_block', 'rock', 'stone_wall', 'boulder', 'log_bench', 'plank_stack', 'driftwood_log', 'log_pile', 'log_barrier', 'root_knot', 'timber_stack']);
  const dir = new URL('../src/world/stages/data/', import.meta.url);
  for (const f of readdirSync(dir)) for (const [id, p] of Object.entries(JSON.parse(readFileSync(new URL(f, dir))).props)) {
    if (p.does === 'solid') assert.ok(propStuff(id) || plain.has(id), `${f}: nobody has said what ${id} is made of`);
  }
});
