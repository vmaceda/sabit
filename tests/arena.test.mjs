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
