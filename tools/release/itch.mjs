// Builds the game for itch.io and zips it, ready to upload: node tools/release/itch.mjs [version]
// itch.io takes a zip with index.html at the top, at most 1,000 files, 500 MB in all and 200 MB for one file.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '../..');
const out = path.join(root, 'dist-itch');
const version = process.argv[2] ?? 'dev';
if (!/^[\w.-]+$/.test(version)) throw new Error(`Not a version: ${version}`);
const zip = path.join(root, 'release', `sabit-itch-${version}.zip`);

execFileSync(process.execPath, [path.join(root, 'node_modules/vite/bin/vite.js'), 'build', '--mode', 'itch', '--outDir', out, '--emptyOutDir', '--logLevel', 'warn'], { cwd: root, stdio: 'inherit' });

// Short sounds go into one file for each folder. src/audio/SoundPack.ts reads them. Innermost folders first.
for (const folder of ['announcer/titan', 'announcer/siren', 'announcer', 'taunts', 'sfx']) {
  const dir = path.join(out, 'audio', folder);
  const names = readdirSync(dir).filter((n) => /\.(ogg|mp3|wav)$/.test(n)).sort();
  const files = names.map((n) => readFileSync(path.join(dir, n)));
  const list = Buffer.from(JSON.stringify(names.map((n, i) => [n, files[i].length])));
  const head = Buffer.alloc(4);
  head.writeUInt32LE(list.length);
  writeFileSync(`${dir}.pack`, Buffer.concat([head, list, ...files]));
  for (const n of names) rmSync(path.join(dir, n));
}

const from = (f) => readFileSync(path.join(root, f), 'utf8').trim();
const apache = path.join(root, 'tools/release/APACHE-2.0.txt');
writeFileSync(path.join(out, 'LICENSES.txt'), [
  `SABIT ${version}\nCopyright (c) 2027 Victor Maceda. All rights reserved.\n\nSABIT includes the following work by others.`,
  `three.js\n\n${from('node_modules/three/LICENSE')}`,
  `Rapier (@dimforge/rapier3d-compat), by Dimforge, under the Apache License 2.0\n\n${readFileSync(apache, 'utf8').trim()}`,
  from('THIRD_PARTY.md'),
].join(`\n\n${'-'.repeat(72)}\n\n`) + '\n');
writeFileSync(path.join(out, 'version.txt'), `${version}\n`);

const files = readdirSync(out, { recursive: true }).filter((f) => statSync(path.join(out, f)).isFile());
const sizes = files.map((f) => statSync(path.join(out, f)).size);
const total = sizes.reduce((a, b) => a + b, 0);
const wrong = [];
if (!existsSync(path.join(out, 'index.html'))) wrong.push('no index.html at the top');
if (files.length > 1000) wrong.push(`${files.length} files, over 1,000`);
if (total > 500e6) wrong.push(`${Math.round(total / 1e6)} MB, over 500`);
if (Math.max(...sizes) > 200e6) wrong.push('a file over 200 MB');
if (/(?:src|href)="\//.test(readFileSync(path.join(out, 'index.html'), 'utf8'))) wrong.push('index.html has links that start with /');
if (wrong.length) throw new Error(`itch.io would refuse this build: ${wrong.join('; ')}`);

mkdirSync(path.dirname(zip), { recursive: true });
rmSync(zip, { force: true });
execFileSync('zip', ['-q', '-r', '-X', zip, '.'], { cwd: out, stdio: 'inherit' });
console.log(`${path.relative(root, zip)}: ${files.length} files, ${Math.round(total / 1e6)} MB unpacked, ${Math.round(statSync(zip).size / 1e6)} MB zipped`);
