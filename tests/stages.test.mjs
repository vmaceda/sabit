import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import { FIXED, RANDOM, address, fromAddress, pickStage } from '../src/game/Stages.ts';
import { CELL, CELLS, mismatches } from '../src/world/stages/Grid.ts';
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
  for (const f of readdirSync(dir)) {
    const text = readFileSync(new URL(f, dir), 'utf8');
    assert.doesNotMatch(text, /sort\(\(\) =>/, f);
    if (!/Builder|Textures/.test(f)) assert.doesNotMatch(text, /Math\.random/, f);
  }
});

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
