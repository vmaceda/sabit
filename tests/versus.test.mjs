import test from 'node:test';
import assert from 'node:assert/strict';

const { Match, PLAYER, TEAMS } = await import('../src/game/Match.ts');
const { pickSpawn, SPAWN_DISTANCE } = await import('../src/game/Spawns.ts');

const begin = (mode) => {
  const m = new Match(mode);
  for (const f of m.fighters) f.alive = true;
  return m;
};
/** A kill, with the victim straight back on their feet. */
const kill = (m, by, victim) => {
  const r = m.kill(by, victim);
  m.get(victim).alive = true;
  return r;
};
const onSide = (m, side) => m.fighters.filter((f) => f.side === side);

test('deathmatch has you and seven others, all enemies; teams are six against six', () => {
  const d = begin('deathmatch');
  assert.equal(d.fighters.length, 8);
  assert.equal(new Set(d.fighters.map((f) => f.side)).size, 8);
  const t = begin('teams');
  assert.equal(onSide(t, 0).length, 6);
  assert.equal(onSide(t, 1).length, 6);
  assert.equal(t.you.side, 0);
  assert.equal(new Set(t.fighters.map((f) => f.name)).size, 12);
  assert.notEqual(TEAMS[0].shape, TEAMS[1].shape);
});

test('kills by bots count for their side, and the target score wins at once', () => {
  const m = begin('teams');
  const [, mate] = onSide(m, 0);
  const [foe] = onSide(m, 1);
  for (let i = 0; i < 49; i++) kill(m, mate.id, foe.id);
  assert.deepEqual([m.scores[0], m.over, mate.kills, foe.deaths], [49, false, 49, 49]);
  kill(m, PLAYER, foe.id);
  assert.deepEqual([m.scores[0], m.over, m.winner], [50, true, 0]);
  kill(m, foe.id, PLAYER);
  assert.equal(m.scores[1], 0, 'nothing counts after the end');

  const d = begin('deathmatch');
  for (let i = 0; i < 25; i++) kill(d, 3, PLAYER);
  assert.deepEqual([d.over, d.winner], [true, d.get(3).side]);
});

test('a death by your own hand, or a friend, scores for nobody', () => {
  const m = begin('teams');
  const [, mate] = onSide(m, 0);
  assert.equal(kill(m, PLAYER, PLAYER).scored, false);
  assert.equal(kill(m, mate.id, PLAYER).scored, false);
  assert.deepEqual([m.scores, m.you.deaths, m.you.kills], [[0, 0], 2, 0]);
});

test('one death is only counted once', () => {
  const m = begin('teams');
  const [foe] = onSide(m, 1);
  m.kill(PLAYER, foe.id);
  m.kill(PLAYER, foe.id);
  assert.deepEqual([m.scores[0], foe.deaths], [1, 1]);
});

test('the side in front when the time runs out wins; the player respawns on real time, bots on world time', () => {
  const m = begin('teams');
  const [foe] = onSide(m, 1);
  kill(m, foe.id, PLAYER);
  m.tick(601, 601);
  assert.deepEqual([m.over, m.winner], [true, 1]);

  const r = begin('teams');
  const [f] = onSide(r, 1);
  r.kill(f.id, PLAYER);
  r.kill(PLAYER, f.id);
  assert.deepEqual(r.tick(3.9, 1).due, []);
  assert.deepEqual(r.tick(0.2, 0.05).due, [PLAYER]);
  r.you.alive = true;
  assert.deepEqual(r.tick(12, 3).due, [f.id]);
});

test('a tie gives one more minute in which the next kill wins, then a draw', () => {
  const m = begin('teams');
  const [foe] = onSide(m, 1);
  kill(m, PLAYER, foe.id);
  kill(m, foe.id, PLAYER);
  assert.deepEqual(m.tick(600.1, 600.1).cues, ['suddenDeath']);
  assert.deepEqual([m.over, m.sudden, m.timeLeft], [false, true, 60]);
  kill(m, foe.id, PLAYER);
  assert.deepEqual([m.over, m.winner], [true, 1]);

  const d = begin('deathmatch');
  d.tick(481, 481);
  assert.equal(d.over, false);
  d.tick(61, 61);
  assert.deepEqual([d.over, d.winner], [true, null]);
});

test('assists need real, recent damage from the killer\'s side', () => {
  const m = begin('teams');
  const [, a, b] = onSide(m, 0);
  const [foe] = onSide(m, 1);
  m.hurt(PLAYER, foe.id, 40);
  m.hurt(a.id, foe.id, 5);
  assert.deepEqual(kill(m, b.id, foe.id).assists, [PLAYER]);
  m.hurt(PLAYER, foe.id, 40);
  m.tick(9, 9);
  assert.deepEqual(kill(m, b.id, foe.id).assists, []);
  m.hurt(PLAYER, foe.id, 90);
  assert.deepEqual(kill(m, PLAYER, foe.id).assists, [], 'no assist for your own kill');
  assert.equal(m.you.assists, 1);
});

test('the commentator is told about the lead, the last ten, the last minute and a wiped team', () => {
  const m = begin('teams');
  const [foe] = onSide(m, 1);
  const cues = [];
  for (let i = 0; i < 40; i++) { m.tick(1, 1); cues.push(...kill(m, PLAYER, foe.id).cues); }
  assert.deepEqual(cues, ['tenToGo']);
  assert.deepEqual(m.tick(501, 501).cues, ['lastMinute']);
  assert.deepEqual(m.tick(1, 1).cues, []);

  const w = begin('teams');
  const said = onSide(w, 1).flatMap((f) => w.kill(PLAYER, f.id).cues);
  assert.equal(said.at(-1), 'teamWipe');

  const l = begin('teams');
  const [x] = onSide(l, 1);
  const lead = [];
  const run = (by, victim, n) => { for (let i = 0; i < n; i++) { l.tick(8, 8); lead.push(...kill(l, by, victim).cues); } };
  run(x.id, PLAYER, 3);
  run(PLAYER, x.id, 4);
  run(x.id, PLAYER, 2);
  assert.deepEqual(lead.filter((c) => c !== 'tied'), ['leadTaken', 'leadLost']);
});

test('spawns are far from enemies, out of sight, on the home side and never the same twice', () => {
  const spots = [];
  for (let x = -70; x <= 70; x += 7) for (let z = -70; z <= 70; z += 7) spots.push({ x, y: 0, z });
  // A wall along x = 0 hides one half from the other.
  const seen = (s, e) => Math.sign(s.x) === Math.sign(e.x);
  let last;
  for (let i = 0; i < 400; i++) {
    const enemies = [{ x: 20, y: 0, z: -30 }, { x: 60, y: 10, z: 50 }, { x: 35, y: 0, z: 10 }];
    const at = pickSpawn(spots, { enemies, seen, avoid: [last], home: (s) => s.z > 14 });
    assert.ok(at.x <= 0 && at.z > 14, JSON.stringify(at));
    for (const e of enemies) assert.ok(Math.hypot(e.x - at.x, e.z - at.z) >= SPAWN_DISTANCE);
    assert.notEqual(at, last);
    last = at;
  }
  // With a full home half it leaves home rather than land next to somebody.
  const crowd = [{ x: -40, y: 0, z: 40 }, { x: 0, y: 0, z: 40 }, { x: 40, y: 0, z: 40 }, { x: 70, y: 0, z: 40 }, { x: -70, y: 0, z: 40 }];
  const away = pickSpawn(spots, { enemies: crowd, seen: (s) => s.z > 14, home: (s) => s.z > 14 });
  assert.ok(away.z <= 14);
  // And always returns something.
  assert.ok(pickSpawn(spots, { enemies: crowd, seen: () => true }));
});
