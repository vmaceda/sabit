import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import { gzipSync } from 'node:zlib';
import { FIXED, RANDOM, address, fromAddress, pickStage } from '../src/game/Stages.ts';
import { retry } from '../src/core/retry.ts';
import { CELL, CELLS, mismatches } from '../src/world/stages/Grid.ts';
import { turned } from '../src/world/stages/Premade.ts';
import { LOCATIONS, draft, plan } from '../src/world/stages/index.ts';

const print = (p) => JSON.stringify([p.seed, p.look.id, p.layout, p.kit.items.length, p.kit.solids, p.kit.props, p.kit.vehicles, p.kit.spawns, p.kit.perches, p.kit.hooks]);

test('every random location in the menu exists', () => {
  assert.deepEqual([...RANDOM].sort(), Object.keys(LOCATIONS).sort());
});

for (const id of RANDOM) {
  test(`${id}: the same seed builds the same stage, another seed another one`, () => {
    assert.equal(print(plan(id, 7)), print(plan(id, 7)));
    assert.notEqual(print(draft(LOCATIONS[id], 7)), print(draft(LOCATIONS[id], 8)));
  });

  test(`${id}: neighbouring blocks always agree, and nothing opens onto the edge`, () => {
    const { modules } = LOCATIONS[id];
    for (let seed = 1; seed <= 40; seed++) {
      const { cells } = draft(LOCATIONS[id], seed).layout;
      assert.equal(cells.length, CELLS * CELLS);
      assert.deepEqual(mismatches(cells, modules), [], `seed ${seed}`);
    }
  });

  test(`${id}: what is handed to the game passes every check`, () => {
    for (let seed = 100; seed < 130; seed++) {
      const p = plan(id, seed);
      assert.deepEqual(p.report.problems, [], `seed ${seed}`);
      assert.equal(p.proven, false);
      assert.ok(p.kit.spawns.flat().every((s) => Math.abs(s.x) < (CELL * CELLS) / 2 && Math.abs(s.z) < (CELL * CELLS) / 2));
    }
  });

  test(`${id}: the hand-checked stages still pass`, () => {
    for (const seed of LOCATIONS[id].proven) assert.deepEqual(draft(LOCATIONS[id], seed).report.problems, [], `seed ${seed}`);
  });
}

test('nothing about a stage depends on the order a browser sorts in', () => {
  const dir = new URL('../src/world/stages/', import.meta.url);
  for (const f of readdirSync(dir).filter((n) => n.endsWith('.ts'))) {
    const text = readFileSync(new URL(f, dir), 'utf8');
    assert.doesNotMatch(text, /sort\(\(\) =>/, f);
    if (!/Builder|Textures/.test(f)) assert.doesNotMatch(text, /Math\.random/, f);
  }
});

test('a block from Blender is turned to fit, and what stays open is closed', () => {
  assert.deepEqual(turned(['road', 'wall', 'road', 'wall'], ['wall', 'road', 'wall', 'road']), { quarters: 1, close: [] });
  assert.deepEqual(turned(['path', 'path', 'path', 'path'], ['path', 'wall', 'path', 'path']), { quarters: 0, close: [[1, 'stopper_path']] });
  assert.equal(turned(['path', 'wall', 'path', 'wall'], ['road', 'wall', 'road', 'wall']), null);
});

for (const id of RANDOM.filter((r) => LOCATIONS[r].models || LOCATIONS[r].extras)) {
  test(`${id}: the model file holds every model a stage asks for, and stays small`, () => {
    const file = readFileSync(new URL(`../src/assets/stages/${id}.glb`, import.meta.url));
    const most = { treetops: 4, manila_zoo: 4, binondo: 2.75 }[id] ?? 2.5; // washing on Binondo's balconies; in the trees three heights of decks, and every trunk down to the forest floor; at the zoo every slat of the railings
    assert.ok(gzipSync(file).length < most * 1024 * 1024, `over ${most} MB on the way to the player`);
    const { nodes } = JSON.parse(file.subarray(20, 20 + file.readUInt32LE(12)).toString());
    const names = new Set(nodes.map((n) => n.name.slice(0, n.name.lastIndexOf(':'))));
    for (let seed = 1; seed <= 25; seed++) {
      const { kit } = plan(id, seed);
      const parked = kit.vehicles.map((v) => v.kind).filter((k) => k !== 'jeepney' && (LOCATIONS[id].models || k !== 'tricycle')); // the game has its own jeepney
      for (const m of [...kit.models.map((k) => k.name), ...(LOCATIONS[id].models ? kit.props.map((p) => p.id) : []), ...parked]) assert.ok(names.has(m), m);
    }
  });
}

for (const id of RANDOM) {
  test(`${id}: every fighter has an outfit, small enough to fetch on the way`, () => {
    let total = 0;
    for (const kind of ['enforcer', 'marksman', 'raider']) for (const map of ['base', 'normal', 'orm', 'team']) total += readFileSync(new URL(`../src/assets/outfits/${id}/${kind}_${map}.webp`, import.meta.url)).length;
    assert.ok(total < 2 * 1024 * 1024, `${total} bytes`);
  });

  test(`${id}: something other than a jeepney can blow up, but not on every corner`, () => {
    for (let seed = 1; seed <= 25; seed++) {
      const { kit } = plan(id, seed);
      assert.ok(kit.vehicles.length <= 19, `${kit.vehicles.length} in stage ${seed}`);
      assert.ok(kit.vehicles.some((v) => !['jeepney', 'tricycle'].includes(v.kind)));
    }
  });
}

test('a download that fails twice is tried a third time, and then given up', async () => {
  const flaky = (bad) => { let n = 0; return () => (n++ < bad ? Promise.reject(new Error('503')) : Promise.resolve(n)); };
  assert.equal(await retry(flaky(2), 1), 3);
  await assert.rejects(retry(flaky(3), 1), /503/);
});

test('a wreck lies the way its vehicle stood', () => {
  for (const [id, kinds] of [['intramuros', ['supply_truck']], ['vigan', ['tour_van']], ['binondo', ['delivery_truck', 'canal_barge']], ['divisoria', ['delivery_truck']], ['abo', ['bus', 'gas_tank_trailer']]]) {
    const file = readFileSync(new URL(`../src/assets/stages/${id}.glb`, import.meta.url));
    const { nodes } = JSON.parse(file.subarray(20, 20 + file.readUInt32LE(12)).toString());
    // Blown up lying along x in Blender; the game's vehicles point along z.
    for (const k of kinds) assert.ok(Math.abs(nodes.find((n) => n.name === `wreck:${k}_hull`).rotation[1] - Math.SQRT1_2) < 1e-3, k);
  }
});

for (const [id, least] of [['binondo', 3], ['laot', 4], ['palawan', 1]]) {
  test(`${id}: nobody starts in the water or is sent through it`, () => {
    for (const seed of [1, 2, 3, 40, 77]) {
      const { kit, nav } = plan(id, seed);
      assert.ok(id === 'binondo' ? kit.holes.length === least : kit.holes.length >= least, `${kit.holes.length} openings`);
      for (const h of kit.holes) assert.ok(!nav.walkable(h.x, h.z));
      const inside = (p) => kit.holes.some((h) => Math.abs(p.x - h.x) < h.hx && Math.abs(p.z - h.z) < h.hz);
      assert.ok(![...kit.spawns.flat(), ...nav.open()].some(inside));
    }
  });
}

test('the checks notice a broken layout', () => {
  const { modules } = LOCATIONS.intramuros;
  const { cells } = draft(LOCATIONS.intramuros, 7).layout;
  const c = structuredClone(cells);
  const k = c.find((x) => x.sides[1] === 'road');
  k.sides[1] = 'wall';
  assert.ok(mismatches(c, modules).length > 0);
});

test('a stage address survives the round trip and nonsense is ignored', () => {
  const url = address('https://example.test/', { id: 'intramuros', seed: 42 });
  assert.deepEqual(fromAddress(new URL(url).search), { id: 'intramuros', seed: 42 });
  assert.deepEqual(fromAddress('?stage=manila'), { id: FIXED, seed: null });
  assert.equal(fromAddress('?stage=__proto__&seed=1'), null);
  assert.equal(fromAddress(''), null);
  for (const seed of ['', '-1', '1.5', 'x', '1e99']) assert.equal(fromAddress(`?stage=intramuros&seed=${seed}`).seed, null);
});

test('a place does not come up again within two matches once there are enough of them', () => {
  const all = ['a', 'b', 'c', 'd'];
  const history = [];
  for (let i = 0; i < 200; i++) {
    const { id } = pickStage(history, Math.random, all);
    assert.ok(!history.slice(-2).includes(id));
    history.push(id);
  }
  // With two places Manila never comes twice in a row.
  const two = [];
  for (let i = 0; i < 200; i++) two.push(pickStage(two).id);
  assert.ok(two.every((id, i) => id !== FIXED || two[i - 1] !== FIXED));
  assert.ok(two.includes(FIXED) && two.includes('intramuros'));
});
