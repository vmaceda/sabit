import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { draft, LOCATIONS } from '../src/world/stages/index.ts';
import { dance } from '../src/world/Fountains.ts';

const data = JSON.parse(readFileSync(new URL('../src/world/stages/data/manila_zoo.json', import.meta.url), 'utf8'));
const glb = readFileSync(new URL('../src/assets/stages/manila_zoo/animals.glb', import.meta.url));
const model = JSON.parse(glb.subarray(20, 20 + glb.readUInt32LE(12)).toString());

test('every pen has room, and a body for what lives in it', () => {
  const bodies = new Set(model.nodes.map((n) => n.name));
  const pens = Object.values(data.modules).flatMap((m) => m.pens ?? []);
  assert.ok(pens.length > 50);
  for (const [, , , nx, nz, wide, free, kind, bays] of pens) {
    assert.equal(Math.abs(nx) + Math.abs(nz), 1);
    assert.ok(wide > 3 && free > 2.5, `${kind} ${wide} x ${free}`);
    assert.ok(bodies.has(`${kind}_0`) && bodies.has(`${kind}_1`), kind);
    assert.ok(bays >= 0);
  }
  assert.equal(new Set(pens.map((p) => p[7])).size, 10);
});

test('no solid stands where an animal walks, but for the columns of a deck', () => {
  for (const [name, m] of Object.entries(data.modules)) for (const [x, , z, nx, nz, , free, kind] of m.pens ?? []) {
    const at = [x + nx * free * 0.8, z + nz * free * 0.8];
    for (const [, shape, sx, sy, sz, hx, hy, hz] of m.solids) {
      if (shape !== 0 || sy - hy > 1.5 || sy + hy < 0.3) continue;
      assert.ok(Math.abs(at[0] - sx) > hx - 0.01 || Math.abs(at[1] - sz) > hz - 0.01, `${name} ${kind}`);
    }
  }
});

test('the pens of a stage keep the way they look when its blocks are turned', () => {
  const zoo = draft(LOCATIONS.manila_zoo, 1).kit.zoo;
  assert.ok(zoo.jets.length > 30 && zoo.falls.length === 1 && zoo.pens.length > 50);
  for (const p of zoo.pens) assert.equal(Math.abs(p.nx) + Math.abs(p.nz), 1);
});

test('the fountains rise and fall, and never stop or overshoot', () => {
  let [low, high] = [1, 0];
  for (let t = 0; t < 72; t += 0.05) for (const part of [0, 1, 2, 3, 4]) {
    const h = dance(part, 0.3, t);
    assert.ok(h > 0.05 && h <= 1.0001);
    [low, high] = [Math.min(low, h), Math.max(high, h)];
  }
  assert.ok(high - low > 0.6);
});
