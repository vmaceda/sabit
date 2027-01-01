import assert from 'node:assert/strict';
import { test } from 'node:test';
import { build } from 'esbuild';
import { fileURLToPath, pathToFileURL } from 'node:url';

/** These classes use the parts of TypeScript that Node does not take by itself. */
const load = async (file) => {
  const out = await build({ entryPoints: [fileURLToPath(new URL(file, import.meta.url))], bundle: true, write: false, format: 'esm', platform: 'node', external: ['three', '@dimforge/*'], banner: { js: '' } });
  const { writeFileSync, mkdirSync, rmSync } = await import('node:fs');
  const dir = fileURLToPath(new URL('../node_modules/.sabit-test/', import.meta.url));
  mkdirSync(dir, { recursive: true });
  const path = `${dir}${file.replace(/\W+/g, '_')}_${process.pid}.mjs`;
  writeFileSync(path, out.outputFiles[0].text);
  try { return await import(pathToFileURL(path).href); } finally { rmSync(path); }
};
const { Fires, MAX_FIRES, APART, heat } = await load('../src/world/Fires.ts');
const { Cables } = await load('../src/world/Cables.ts');
const { Vector3 } = await import('three');

const seeded = (s) => () => { s = (s * 16807) % 2147483647; return s / 2147483647; };

/** A room of one material, 12 x 5 x 12 m, seen from inside. */
const room = (surface) => ({
  raycast(o, d, far) {
    let best = null;
    for (const [k, v, n] of [['x', -6, 1], ['x', 6, -1], ['y', 0, 1], ['y', 5, -1], ['z', -6, 1], ['z', 6, -1]]) {
      const t = (v - o[k]) / d[k];
      if (t >= -1e-6 && t < (best?.distance ?? far) && d[k] * n < 0) best = { distance: t, point: o.clone().addScaledVector(d, t), normal: new Vector3().setComponent('xyz'.indexOf(k), n), tag: { type: 'static', surface }, handle: 1 };
    }
    return best;
  },
});

const burn = (surface, seed, rain = 0) => {
  const f = new Fires(room(surface), seeded(seed));
  f.rain = rain;
  f.start(new Vector3(0, 1, -5), 2, 3, -1);
  let [most, total, last] = [0, 0, 0];
  f.onCatch = () => { total++; };
  total = f.list.length;
  for (let t = 0; t < 240; t += 1 / 30) {
    f.fixedUpdate(1 / 30);
    most = Math.max(most, f.list.length);
    if (f.list.length) last = t;
    for (const [i, a] of f.list.entries()) for (const b of f.list.slice(i + 1)) assert.ok(a.at.distanceTo(b.at) > APART * 0.8);
  }
  return { most, total, last };
};

test('fire spreads over timber, but never without end', () => {
  for (const seed of [3, 17, 91, 404]) {
    const { most, total, last } = burn('wood', seed);
    assert.ok(most >= 6 && most <= MAX_FIRES, `${most} fires at once`);
    assert.ok(total > most / 2);
    assert.ok(last < 239, 'it never goes out');
  }
});

test('fire dies down on stone, does not take to metal, and rain shortens it', () => {
  let [dry, wet] = [0, 0];
  for (const seed of [3, 17, 91, 404, 512, 777]) {
    const stone = burn('concrete', seed);
    assert.ok(stone.last < 120, `stone burns for ${stone.last} s`);
    assert.equal(burn('metal', seed).total, 0);
    dry += stone.last;
    wet += burn('concrete', seed, 1).last;
  }
  assert.ok(wet < dry);
});

test('a fire grows, blazes and goes out', () => {
  assert.ok(heat({ age: 0, fuel: 20 }) < 0.3);
  assert.equal(heat({ age: 8, fuel: 20 }), 1);
  assert.ok(heat({ age: 19.8, fuel: 20 }) < 0.1);
});

const floor = { raycast: (o) => ({ point: new Vector3(o.x, 0, o.z), normal: new Vector3(0, 1, 0), distance: o.y, handle: 1, tag: { type: 'static', surface: 'concrete' } }) };
const line = (z) => ({ a: new Vector3(-7, 6, z), b: new Vector3(7, 7, z), sag: 0.8, r: 0.012 });

test('a blast tears only the lines beside it, the ends stay tied, come down and go dead', () => {
  const c = new Cables(floor);
  c.enter([line(0), line(0.2), line(9)], {});
  let sparks = 0;
  c.onSpark = () => { sparks++; };
  assert.equal(c.snap(new Vector3(0, 5.6, 0), 2), 2);
  assert.equal(c.snap(new Vector3(0, 5.6, 0), 2), 0, 'the same line tears twice');
  for (let i = 0; i < 60 * 20; i++) c.fixedUpdate(1 / 60);
  assert.ok(sparks > 5);
  assert.equal(c.live.length, 0);
  assert.equal(c.ends.length, 4);
  for (const e of c.ends) {
    const [tied, tip] = [e.points[0], e.points.at(-1)];
    assert.ok(Math.abs(Math.abs(tied.x) - 7) < 1e-6);
    assert.ok(tip.y < 2 && tip.y >= 0, `the end hangs at ${tip.y}`);
    assert.ok(Math.abs(tip.x - tied.x) < 2.6, `the end is still ${Math.abs(tip.x - tied.x)} m out`);
    for (const p of e.points) assert.ok(Number.isFinite(p.x + p.y + p.z));
  }
  c.reset();
  assert.equal(c.ends.length, 0);
  assert.equal(c.snap(new Vector3(0, 5.6, 0), 2), 2, 'after a reset it hangs again');
});

test('a line falls with the house it was tied to', () => {
  const c = new Cables(floor);
  c.enter([line(0), line(30)], {});
  assert.equal(c.drop([6, 0, -3], [14, 8, 3]), 1);
  assert.equal(c.ends.length, 1);
  assert.equal(c.ends[0].points[0].x, -7);
});
