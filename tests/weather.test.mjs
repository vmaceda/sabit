import assert from 'node:assert/strict';
import { mkdirSync } from 'node:fs';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';

mkdirSync('node_modules/.sabit-test', { recursive: true });
const load = async (name, code) => {
  const outfile = `${process.cwd()}/node_modules/.sabit-test/${name}.mjs`;
  await build({ stdin: { contents: code, resolveDir: process.cwd(), loader: 'ts' }, bundle: true, format: 'esm', platform: 'node', outfile, external: ['three'], logLevel: 'error' });
  return import(pathToFileURL(outfile).href);
};
const W = await load('weather', "export * from './src/world/Weather'; export { MANILA_LOOK } from './src/world/Look';");
const seeded = (n) => () => { n = (n * 16807) % 2147483647; return n / 2147483647; };

test('every forecast starts after the opening and only brings what the place can have', () => {
  for (let s = 1; s < 60; s++) {
    for (const id of ['manila', 'megamall', 'abo', 'laot', 'palawan', 'treetops', 'vigan']) {
      const c = W.climateOf(id);
      const spells = W.forecast(c, 600, seeded(s * 7919));
      for (const x of spells) {
        assert.ok(c[x.what], `${id} gets a ${x.what}`);
        assert.ok(x.from >= 45 && x.to > x.from);
      }
    }
    assert.ok(W.forecast(W.climateOf('manila'), 600, seeded(s * 7919)).some((x) => x.what === 'typhoon'));
  }
});

test('no storm or flood gets indoors, and open water does not flood', () => {
  for (const id of ['megamall', 'ali_mall', 'glorietta', 'ocean_park']) assert.deepEqual(W.climateOf(id), { typhoon: false, flood: false, brownout: true });
  for (const id of ['laot', 'palawan', 'treetops', 'binondo']) assert.equal(W.climateOf(id).flood, false);
  assert.equal(W.climateOf('abo').typhoon, false);
});

test('a storm comes, floods the street, cuts the power, and all of it goes away again', () => {
  const w = new W.Weather(seeded(5));
  const cues = [];
  let strikes = 0;
  w.onCue = (c) => cues.push(c);
  w.onStrike = (d) => { strikes++; assert.ok(d > 0.2 && d < 4); };
  w.begin([{ what: 'typhoon', from: 5, to: 95 }, { what: 'flood', from: 20, to: 100 }, { what: 'brownout', from: 40, to: 60 }]);
  let [top, deep, dark] = [0, 0, 1];
  for (let t = 0; t < 200; t += 1 / 30) {
    w.update(1 / 30);
    for (const v of [w.storm, w.water, w.power, w.flash]) assert.ok(v >= 0 && v <= 1);
    top = Math.max(top, w.storm); deep = Math.max(deep, w.water); dark = Math.min(dark, w.power);
  }
  assert.deepEqual(cues, ['typhoon', 'flood', 'brownout', 'powerBack', 'stormOver']);
  assert.deepEqual([top, deep, dark], [1, 1, 0]);
  assert.ok(strikes >= 3);
  assert.equal(w.stirring, false);
});

test('a new match starts in fair weather', () => {
  const w = new W.Weather(seeded(5));
  w.begin([{ what: 'typhoon', from: 1, to: 95 }, { what: 'brownout', from: 2, to: 60 }]);
  for (let t = 0; t < 30; t += 0.1) w.update(0.1);
  assert.equal(w.stirring, true);
  w.begin([]);
  assert.equal(w.stirring, false);
  assert.equal(w.flash, 0);
});

test('the look blends all the way there and leaves the original alone', () => {
  const base = W.MANILA_LOOK;
  const before = JSON.stringify(base);
  const storm = W.stormy(base);
  assert.equal(W.mixLook(base, storm, 0), base);
  assert.equal(W.mixLook(base, storm, 1), storm);
  const half = W.mixLook(base, storm, 0.5);
  assert.ok(half.sun.power < base.sun.power && half.sun.power > storm.sun.power);
  assert.ok(W.unlit(base, true).fill.power < W.unlit(base, false).fill.power);
  assert.equal(JSON.stringify(base), before);
});
