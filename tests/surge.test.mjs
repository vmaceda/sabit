import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { Surge } from '../src/world/Surge.ts';

const box = (x, z, hx, hz, y = 2, hy = 2) => ({ center: { x, y, z }, half: { x: hx, y: hy, z: hz }, rotation: { x: 0, y: 0, z: 0, w: 1 }, round: false });
const room = () => [box(0, -10, 10, 0.5), box(0, 10, 10, 0.5), box(-10, 0, 0.5, 10), box(10, 0, 0.5, 10)];

test('water in a closed room is neither lost nor made, and comes to rest level', () => {
  const s = new Surge();
  s.sink = 0;
  s.survey(room());
  for (let x = -8.5; x < -4; x++) for (let z = -8.5; z < 9; z++) s.pour(x, z, 4);
  const was = s.volume;
  for (let i = 0; i < 60 * 40; i++) s.step(1 / 60);
  assert.ok(Math.abs(s.volume - was) < was * 0.002, `${was} became ${s.volume}`);
  const level = [[-8, -8], [0, 0], [8, 8]].map(([x, z]) => s.at(x, z).depth);
  assert.ok(Math.max(...level) - Math.min(...level) < 0.15, level.join());
  assert.ok([...s.depth].every((d) => d >= 0 && Number.isFinite(d)));
});

test('it stays behind a wall and runs out through a gap', () => {
  const s = new Surge();
  s.sink = 0;
  const shut = [...room(), box(0, 0, 0.5, 10)];
  s.survey(shut);
  for (let z = -8.5; z < 9; z++) s.pour(-5.5, z, 18);
  for (let i = 0; i < 300; i++) s.step(1 / 60);
  assert.equal(s.at(5.5, 0.5).depth, 0);
  s.survey([...room(), box(0, -6, 0.5, 4), box(0, 6, 0.5, 4)]);
  let fastest = 0;
  for (let i = 0; i < 120; i++) { s.step(1 / 60); fastest = Math.max(fastest, s.at(1.5, 0.5).x); }
  assert.ok(s.at(5.5, 0.5).depth > 0.1, 'nothing came through');
  assert.ok(fastest > 1.5, `too slow to take anyone along: ${fastest}`);
});

test('the drains take it in the end', () => {
  const s = new Surge();
  s.survey(room());
  s.pour(0.5, 0.5, 20);
  for (let i = 0; i < 60 * 120 && s.box; i++) s.step(1 / 60);
  assert.equal(s.box, null);
  assert.equal(s.volume, 0);
});

test('the oceanarium has its tanks on record', () => {
  const { modules } = JSON.parse(readFileSync(new URL('../src/world/stages/data/ocean_park.json', import.meta.url)));
  for (const [name, m] of Object.entries(modules)) for (const [x0, y0, z0, x1, y1, z1, nx, nz, great] of m.tanks) {
    assert.ok(x1 >= x0 && y1 > y0 + 2 && z1 >= z0, name);
    if (!great) assert.equal(Math.abs(nx) + Math.abs(nz), 1, name);
  }
  assert.equal(modules.landmark.tanks.filter((t) => t[8]).length, 2);
});
