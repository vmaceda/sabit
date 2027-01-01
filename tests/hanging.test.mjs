import assert from 'node:assert/strict';
import { mkdirSync } from 'node:fs';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';

mkdirSync('node_modules/.sabit-test', { recursive: true });
const outfile = `${process.cwd()}/node_modules/.sabit-test/hanging.mjs`;
await build({ entryPoints: ['src/world/Hanging.ts'], bundle: true, format: 'esm', platform: 'node', outfile, logLevel: 'error' });
const { findHanging } = await import(pathToFileURL(outfile).href);

/** A box as twelve triangles. */
const box = (x0, y0, z0, x1, y1, z1) => {
  const c = [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], [x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]];
  return [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7], [3, 2, 1, 0]].flatMap(([a, b, d, e]) => [a, b, d, a, d, e].flatMap((k) => c[k]));
};
const soup = (...boxes) => { const array = boxes.flat(); return { array, stride: 3, index: null, count: array.length / 3 }; };
const solid = (x0, y0, z0, x1, y1, z1, stands = false) => ({ min: [x0, y0, z0], max: [x1, y1, z1], stands, near: (x, y, z) => x > x0 - 0.1 && x < x1 + 0.1 && y > y0 - 0.1 && y < y1 + 0.1 && z > z0 - 0.1 && z < z1 + 0.1 });
const CUT = { min: [-5.5, 0.22, -5.5], max: [5.5, 18, 5.5] };
const HOUSE = box(-4, 0, -4, 4, 10, 4);
/** How many triangles come down of each box that was passed. */
const fall = (boxes, solids = [], gone = []) => {
  const run = findHanging([soup(...boxes)], CUT, gone, solids);
  let r = run.next();
  while (!r.done) r = run.next();
  const count = boxes.map(() => 0);
  for (const t of r.value.triangles[0]) count[Math.floor(t / 36)]++;
  return { count, solids: r.value.solids };
};

test('a sign that hung on the wall comes down, and what hangs on the sign', () => {
  const { count } = fall([HOUSE, box(4, 5, 0, 7, 5.1, 0.1), box(6.8, 3, 0, 6.9, 5.02, 0.1)]);
  // The end that was in the wall is gone in any case.
  assert.equal(count[1], 10);
  assert.equal(count[2], 12);
});

test('a lamp post, the pavement and the house next door stay', () => {
  const next = box(7, 0, -4, 13, 10, 4);
  const { count } = fall([HOUSE, box(6, 0, 0, 6.2, 6, 0.2), box(-6.5, 0, -6.5, 6.5, 0.2, 6.5), next, box(6.5, 4, 0, 7, 4.2, 1)], [solid(7, 0, -4, 13, 10, 4, true)]);
  assert.deepEqual(count.slice(1), [0, 0, 0, 0]);
});

test('a roof that leaves its edge over the neighbour does not leave it there', () => {
  const { count } = fall([HOUSE, box(-4.3, 10, -4.3, 6, 10.3, 4.3)], [solid(5.9, 0, -4, 13, 10.1, 4, true)]);
  assert.ok(count[1] >= 8, `${count[1]}`);
});

test('a bridge with its other end on something that stands stays', () => {
  const { count } = fall([HOUSE, box(4, 6, -1, 20, 6.2, 1)], []);
  assert.equal(count[1], 0);
});

test('something solid goes when nothing else carries it', () => {
  const hung = solid(4, 5, 0, 7, 5.1, 1);
  assert.deepEqual(fall([HOUSE, box(4, 5, 0, 7, 5.1, 1)], [hung]).solids, [0]);
  assert.deepEqual(fall([HOUSE, box(4, 5, 0, 7, 5.1, 1), box(6.5, 0, 0, 6.7, 5, 0.2)], [hung]).solids, []);
});

test('what a building that fell before carried is not held up by its memory', () => {
  const other = box(7, 0, -4, 13, 10, 4);
  const { count } = fall([HOUSE, other, box(4, 5, 0, 8, 5.1, 0.2)], [], [{ min: [6.9, 0.22, -5], max: [14, 18, 5] }]);
  assert.ok(count[2] >= 8, `${count[2]}`);
});

test('the work can be spread over many steps', () => {
  const run = findHanging([soup(HOUSE, ...Array.from({ length: 600 }, (_, k) => box(4 + (k % 5) * 0.5, 2 + k * 0.01, 0, 4.4 + (k % 5) * 0.5, 2.1 + k * 0.01, 0.2)))], CUT, [], []);
  let steps = 0;
  while (!run.next().done) steps++;
  assert.ok(steps > 20, `${steps}`);
});
