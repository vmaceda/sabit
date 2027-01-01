import assert from 'node:assert/strict';
import { mkdirSync } from 'node:fs';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';

mkdirSync('node_modules/.sabit-test', { recursive: true });
const outfile = `${process.cwd()}/node_modules/.sabit-test/replay.mjs`;
await build({ stdin: { contents: "export * from './src/game/Tape'; export { Vector3, Color } from 'three';", resolveDir: process.cwd(), loader: 'ts' }, bundle: true, format: 'esm', platform: 'node', outfile, logLevel: 'error' });
const { Tape, rate, Vector3, Color } = await import(pathToFileURL(outfile).href);

const at = new Vector3();
const me = { at, vel: at, yaw: 0, pitch: 0, airborne: false, alive: true, firing: false, weapon: 'ar15', lines: [null, null] };
const roll = (tape, seconds) => { for (let i = 0; i < seconds * 60; i++) { tape.tick(1 / 60); if (tape.due) tape.shoot({ cast: new Map(), me }); } };
const play = (over = {}) => ({ by: 1, killer: null, victim: null, where: at, how: 'shot', score: 1, text: '', ...over });
const fresh = () => { const t = new Tape(); t.clear(); t.on = true; return t; };

test('the tape keeps only the last seconds, at thirty pictures a second', () => {
  const t = fresh();
  roll(t, 40);
  const n = t.cut(play({ t: t.t - 5 })).frames.length;
  assert.ok(n > 100 && n < 125, `${n}`);
  const all = t.cut({ ...play(), t: t.t, how: 'fall' });
  assert.ok(all.frames[0].t > 29.9);
});

test('nothing is taped while it is off', () => {
  const t = fresh();
  t.on = false;
  roll(t, 2);
  t.note(play());
  assert.equal(t.t, 0);
  assert.equal(t.last, null);
  assert.equal(t.bullet(1, at, new Color(), 1), null);
});

test('the best play stays the best, and keeps its pictures long after', () => {
  const t = fresh();
  roll(t, 4);
  t.note(play({ score: 6, text: 'good' }));
  roll(t, 3);
  t.note(play({ score: 2, text: 'dull' }));
  roll(t, 30);
  assert.equal(t.best.play.text, 'good');
  assert.ok(t.best.frames.length > 80);
  t.clear();
  assert.equal(t.best, null);
});

test('what an effect did can be done again, with the values it had', () => {
  const t = fresh();
  const seen = [];
  const fx = { boom(p, r) { seen.push([p.x, r]); } };
  t.tap(fx, 'boom');
  roll(t, 2);
  const p = new Vector3(3, 0, 0);
  fx.boom(p, 5);
  p.x = 9;
  t.note(play());
  roll(t, 2);
  t.on = false;
  const cut = t.cut(t.last);
  assert.equal(cut.acts.length, 1);
  cut.acts[0].run();
  assert.deepEqual(seen, [[3, 5], [3, 5]]);
});

test('a collapse is shown from before it starts', () => {
  const t = fresh();
  roll(t, 6);
  t.fall(2, 1, []);
  const start = t.t;
  roll(t, 2);
  t.note(play({ how: 'fall' }));
  roll(t, 5);
  const cut = t.cut(t.last);
  assert.ok(cut.from < start - 1 && cut.to > start + 3);
  assert.equal(cut.falls.length, 1);
});

test('spectacular beats plain', () => {
  const plain = { how: 'shot', headshot: false, distance: 10, airborne: false, player: false, streak: 0 };
  const of = (o) => rate({ ...plain, ...o });
  assert.ok(of({ how: 'fall' }) > of({ how: 'rocket' }) && of({ how: 'rocket' }) > of({ headshot: true, distance: 60 }) - 1);
  assert.ok(of({ airborne: true }) > of({}) && of({ streak: 2 }) > of({ streak: 1 }));
});

test('a cut starts only once the one it is about is back in the match', () => {
  const t = fresh();
  const killer = {};
  const film = (seconds, cast, mine = me) => { for (let i = 0; i < seconds * 60; i++) { t.tick(1 / 60); if (t.due) t.shoot({ cast, me: mine }); } };
  film(5, new Map());
  const came = t.t;
  film(1.2, new Map([[killer, {}]]));
  t.note(play({ killer, victim: killer }));
  film(2, new Map([[killer, {}]]));
  assert.ok(Math.abs(t.cut(t.last).from - came) < 0.06);

  // The player: down until a second ago, then back somewhere else.
  film(4, new Map(), { ...me, alive: false });
  const back = t.t;
  film(1, new Map(), { ...me, at: new Vector3(40, 0, 0) });
  t.note(play({ by: -1, victim: killer }));
  t.last.victim = null;
  film(2, new Map(), { ...me, at: new Vector3(40, 0, 0) });
  assert.ok(Math.abs(t.cut(t.last).from - back) < 0.06);
});
