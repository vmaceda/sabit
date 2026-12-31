import assert from 'node:assert/strict';
import { test } from 'node:test';
import { HITS, findBuildings } from '../src/world/Buildings.ts';
import { LOCATIONS, plan } from '../src/world/stages/index.ts';
import { WEAPONS, WEAPON_ORDER } from '../src/weapons/WeaponDefs.ts';
import { RELOADS, RELOAD_SPEED } from '../src/weapons/ReloadClips.ts';

/** Open country and a village in the trees: nothing there is a building. */
const NONE = new Set(['terraces', 'treetops']);

const blocksOf = (id, seed) => plan(id, seed).kit.solids.map((s) => {
  const [c, n] = [Math.abs(Math.cos(s.yaw)), Math.abs(Math.sin(s.yaw))];
  const [ex, ez] = [s.hx * c + s.hz * n, s.hx * n + s.hz * c];
  return { min: [s.x - ex, s.y - s.hy, s.z - ez], max: [s.x + ex, s.y + s.hy, s.z + ez], plain: !s.round && Math.abs(s.rx) < 0.15 && Math.abs(s.rz) < 0.15 && s.surface !== 'asphalt' };
});

for (const id of Object.keys(LOCATIONS)) {
  test(`${id}: buildings take 15 to 20 rockets, and the same number every time`, () => {
    const blocks = blocksOf(id, LOCATIONS[id].proven[0]);
    const found = findBuildings(blocks);
    if (NONE.has(id)) { assert.equal(found.length, 0); return; }
    assert.ok(found.length >= 10, `only ${found.length} buildings`);
    for (const b of found) {
      assert.ok(Number.isInteger(b.limit) && b.limit >= HITS[0] && b.limit <= HITS[1], `limit ${b.limit}`);
      for (const k of [0, 1, 2]) assert.ok(b.core.max[k] > b.core.min[k]);
      assert.ok(b.blocks.length > 0);
    }
    assert.deepEqual(findBuildings(blocks).map((b) => b.limit), found.map((b) => b.limit));
    const all = found.flatMap((b) => b.blocks);
    assert.equal(new Set(all).size, all.length, 'a block belongs to two buildings');
  });
}

test('one rocket in the tube and one spare', () => {
  const { rpg } = WEAPONS;
  assert.ok(WEAPON_ORDER.includes('rpg'));
  assert.equal(rpg.magazine, 1);
  assert.equal(rpg.magazine + rpg.reserve, 2);
});

test('every reload runs in order and ends with the gun in both hands', () => {
  for (const [id, rig] of Object.entries(RELOADS)) for (const clip of [rig.empty, rig.loaded]) {
    const times = clip.cues.map(([t]) => t);
    assert.deepEqual(times, [...times].sort((a, b) => a - b), id);
    assert.ok(times.at(-1) < clip.length && clip.commit < clip.length, id);
    assert.ok(clip.length / RELOAD_SPEED < 4, `${id} takes ${clip.length / RELOAD_SPEED} s`);
  }
});

test('every sound the game lists is there', async () => {
  const { existsSync, readFileSync } = await import('node:fs');
  const dir = new URL('../public/audio/sfx/', import.meta.url);
  const list = JSON.parse(readFileSync(new URL('manifest.json', dir), 'utf8'));
  assert.ok(list.rpg_flyby?.length >= 2 && list.gun_rpg_close?.length >= 2 && list.building_collapse_close?.length >= 2);
  for (const [key, files] of Object.entries(list)) for (const f of files) assert.ok(existsSync(new URL(f, dir)), `${key}: ${f}`);
});
