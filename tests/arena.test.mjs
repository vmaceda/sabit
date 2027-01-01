import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { test } from 'node:test';

const json = (p) => JSON.parse(readFileSync(p, 'utf8'));
const lines = json('blender-kit/handoff/voices/arena/lines.json');
const table = readFileSync('src/audio/ArenaLines.ts', 'utf8');
const main = readFileSync('src/audio/CommentatorSystem.ts', 'utf8');

test('the arena announcers have words for everything the commentator calls, and the kit asks for the same words', () => {
  const body = main.slice(main.indexOf('LINES'), main.indexOf('} as const'));
  const cues = [...body.matchAll(/^ {2}(\w+): \[/gm)].map((m) => m[1]);
  assert.ok(cues.length > 60);
  for (const c of cues) assert.ok(table.includes(`  ${c}: [`), c);
  for (const q of lines) assert.ok(table.includes(`'${q.text}'`), q.text);
  for (const q of lines) assert.ok(cues.includes(q.cue), q.cue);
});

test('every arena recording that is listed is there', () => {
  for (const voice of ['titan', 'siren']) {
    const dir = `public/audio/announcer/${voice}`;
    for (const [id, file] of Object.entries(json(`${dir}/manifest.json`))) {
      assert.ok(lines.some((q) => q.id === id && q.file === file), id);
      assert.ok(existsSync(`${dir}/${file}`), file);
    }
  }
});

test('nobody is left to the robot voice: every line anybody can say has a recording', () => {
  const words = (from, src = main) => { const t = src.slice(src.indexOf(from)); return t.slice(0, t.search(/\n[}\]]( as const)?;/)); };
  const count = (list) => [...list.replace(/\/\*.*?\*\//g, '').matchAll(/'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"/g)].length;
  const cues = (block) => [...block.matchAll(/^ {2}(\w+): \[([\s\S]*?)\],?$/gm)].map((m) => [m[1], count(m[2])]);
  const has = (dir, id) => { const f = json(`public/audio/${dir}/manifest.json`)[id]; assert.ok(f && existsSync(`public/audio/${dir}/${f}`), `${dir}: ${id}`); };
  let n = 0;
  const all = (dir, list, start = '') => { for (const [c, k] of list) for (let i = 0; i < k; i++, n++) has(dir, `${start}${c}_${i}`); };
  all('announcer', cues(words('const LINES = {')));
  all('taunts', cues(words('const ENEMY_TAUNTS = {')), 'enemy_');
  all('taunts', [['player', count(words('const PLAYER_TAUNTS = ['))]]);
  for (const voice of ['titan', 'siren']) all(`announcer/${voice}`, cues(words('ARENA_LINES', table)));
  assert.ok(n >= 181 + 61 + 2 * 116, `only ${n} lines found`);
});
