import assert from 'node:assert/strict';
import { mkdirSync } from 'node:fs';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';

mkdirSync('node_modules/.sabit-test', { recursive: true });
const outfile = `${process.cwd()}/node_modules/.sabit-test/demolition.mjs`;
await build({ stdin: { contents: "export * from './src/game/Demolition'; export { BUILT } from './src/game/Stages';", resolveDir: process.cwd(), loader: 'ts' }, bundle: true, format: 'esm', platform: 'node', outfile, external: ['three'], logLevel: 'error' });
const { Demolition, pickTarget, BUILT } = await import(pathToFileURL(outfile).href);

const run = (m, seconds) => { for (let t = 0; t < seconds; t += 0.1) m.tick(0.1, 0.1); };
const taken = (m) => m.events.splice(0);

test('a building brought down in both rounds goes to the faster side', () => {
  for (const [second, winner] of [[30, 1], [80, 0]]) {
    const m = new Demolition();
    run(m, 60);
    m.damage(1);
    assert.deepEqual(taken(m), ['felled']);
    assert.ok(m.pause > 0 && !m.over);
    run(m, 9);
    assert.deepEqual(taken(m), ['swap']);
    assert.equal(m.attackers, 1);
    assert.ok(Math.abs(m.timeLeft - 60) < 1.5, `the clock is the time to beat, ${m.timeLeft}`);
    run(m, second);
    if (second === 30) m.damage(1);
    assert.equal(m.over, true);
    assert.equal(m.winner, winner);
  }
});

test('when it stands both times, more damage wins and the same is a draw', () => {
  for (const [a, b, winner] of [[0.5, 0.3, 0], [0.3, 0.5, 1], [0.4, 0.4, null], [0, 0, null]]) {
    const m = new Demolition();
    m.damage(a);
    run(m, 181);
    assert.deepEqual(taken(m), ['held']);
    run(m, 9);
    m.damage(b);
    if (!m.over) run(m, 181);
    assert.equal(m.over, true);
    assert.equal(m.winner, winner, `${a} against ${b}`);
  }
});

test('kills count for the fighters but not for the score, and nothing counts in the break', () => {
  const m = new Demolition();
  for (const f of m.fighters) f.alive = true;
  assert.equal(m.kill(-1, m.fighters.find((f) => f.side === 1).id).scored, true);
  assert.equal(m.you.kills, 1);
  assert.deepEqual(m.scores, [0, 0]);
  m.damage(0.999);
  assert.equal(m.scores[0], 99, 'standing is never 100%');
  m.damage(1);
  m.damage(0.2);
  assert.deepEqual(m.scores, [100, 0]);
});

test('the target is a real building near the middle, and stages without any are left out', () => {
  const box = (x, z, w, h) => ({ min: [x - w / 2, 0, z - w / 2], max: [x + w / 2, h, z + w / 2] });
  const all = [box(0, 0, 3, 20), box(20, 0, 12, 4), box(12, 10, 12, 16), box(60, 60, 20, 40), box(-15, -10, 10, 14)];
  const seen = new Set();
  for (let r = 0; r < 1; r += 0.05) seen.add(pickTarget(all, () => r));
  assert.deepEqual([...seen].filter((i) => i < 2), []);
  assert.ok(seen.has(2) && seen.has(4));
  assert.equal(pickTarget([]), null);
  assert.ok(!BUILT.includes('terraces') && !BUILT.includes('treetops') && BUILT.includes('manila'));
});
