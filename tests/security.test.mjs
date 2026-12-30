import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '..');

function walk(dir, extFilter) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walk(full, extFilter));
    else if (!extFilter || extFilter(entry.name)) out.push(full);
  }
  return out;
}

test('source files contain no dangerous DOM/eval sinks or hardcoded secrets', () => {
  const files = [path.join(root, 'index.html'), ...walk(path.join(root, 'src'), (n) => n.endsWith('.ts') || n.endsWith('.css'))];
  const forbidden = [
    { name: 'eval()', re: /\beval\s*\(/ },
    { name: 'new Function()', re: /\bnew\s+Function\s*\(/ },
    { name: 'innerHTML assignment', re: /\.innerHTML\s*=/ },
    { name: 'outerHTML assignment', re: /\.outerHTML\s*=/ },
    { name: 'document.write()', re: /\bdocument\.write\s*\(/ },
    { name: 'javascript: URI', re: /javascript:/i },
    { name: 'hardcoded secret/token', re: /(?:api_key|secret_key|private_key|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,})/ },
  ];

  for (const file of files) {
    const rel = path.relative(root, file).replace(/\\/g, '/');
    const content = fs.readFileSync(file, 'utf8');
    for (const rule of forbidden) {
      if (rule.name === 'innerHTML assignment' && rel === 'src/ui/dom.ts') {
        const matches = content.match(/\.innerHTML\s*=/g) ?? [];
        assert.equal(matches.length, 1, 'only the static svg() helper in src/ui/dom.ts may use innerHTML');
        continue;
      }
      assert.doesNotMatch(content, rule.re, `${rule.name} found in ${rel}`);
    }
  }
});

test('SettingsManager validates localStorage input against defaults and quality allowlist', () => {
  const src = fs.readFileSync(path.join(root, 'src', 'core', 'SettingsManager.ts'), 'utf8');
  assert.match(src, /if\s*\(k in base && typeof v === typeof base\[k\]\)/);
  assert.match(src, /if\s*\(!\(String\(clean\.quality\) in QUALITY_PRESETS\)\) delete clean\.quality/);
});

test('dist output does not leak source maps or env files', () => {
  const distFiles = walk(path.join(root, 'dist'));
  for (const f of distFiles) {
    assert.ok(!f.endsWith('.map'), `source map leaked into dist: ${f}`);
    assert.ok(!path.basename(f).startsWith('.env'), `env file leaked into dist: ${f}`);
  }
});

test('audio manifests contain only safe relative .ogg filenames', () => {
  const forbiddenVoice = /unreal|cowboy|cowgirl|gru|optimus|irish|aladeen|scientist/i;
  for (const sub of ['sfx', 'announcer', 'taunts']) {
    const manifest = JSON.parse(fs.readFileSync(path.join(root, 'public', 'audio', sub, 'manifest.json'), 'utf8'));
    for (const [key, val] of Object.entries(manifest)) {
      assert.ok(!forbiddenVoice.test(key), `forbidden voice name in ${sub} manifest key: ${key}`);
      const files = Array.isArray(val) ? val : [val];
      for (const file of files) {
        assert.equal(typeof file, 'string');
        assert.match(file, /^[a-z0-9_]+\.ogg$/, `unsafe filename in ${sub} manifest: ${file}`);
        assert.ok(!forbiddenVoice.test(file), `forbidden voice name in ${sub} manifest file: ${file}`);
      }
    }
  }
});
