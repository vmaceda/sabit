import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';

const text = (p) => readFileSync(p, 'utf8');

test('every folder of short sounds is packed for itch.io and looked for in its pack', () => {
  const reader = text('src/audio/SoundPack.ts').match(/FOLDERS = \[([^\]]*)\]/)[1].match(/audio\/[\w/]+(?=\/')/g).map((f) => f.slice(6));
  const writer = text('tools/release/itch.mjs').match(/for \(const folder of \[([^\]]*)\]/)[1].match(/[\w/]+/g);
  assert.deepEqual(reader, writer, 'same folders, innermost first');
  const folders = readdirSync('public/audio', { recursive: true, withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => `${e.parentPath}/${e.name}`.replace('public/audio/', ''));
  assert.deepEqual([...folders].sort(), [...writer].sort());
});

test('sounds are only reached through soundUrl', () => {
  assert.match(text('src/audio/SfxBank.ts'), /fetch\(await soundUrl\(/);
  assert.match(text('src/audio/CommentatorSystem.ts'), /const url = soundUrl\(src\)/);
});

test('a push to main makes a release', () => {
  const flow = text('.github/workflows/release.yml');
  assert.match(flow, /branches: \[main\]/);
  assert.match(flow, /tools\/release\/publish\.sh/);
  assert.ok(existsSync('tools/release/publish.sh'));
});
