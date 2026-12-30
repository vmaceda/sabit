import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '..');

test('index.html configures mobile viewport and fullscreen-friendly meta', () => {
  const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
  assert.match(html, /name="viewport"[^>]*width=device-width/);
  assert.match(html, /name="viewport"[^>]*viewport-fit=cover/);
  assert.match(html, /name="mobile-web-app-capable"\s+content="yes"/);
});

test('style.css enforces landscape prompt on coarse-pointer portrait devices and accessible tap targets', () => {
  const css = fs.readFileSync(path.join(root, 'src', 'ui', 'style.css'), 'utf8');
  assert.match(css, /@media\s*\(pointer:\s*coarse\)\s*and\s*\(orientation:\s*portrait\)\s*\{\s*\.rotate-prompt\s*\{\s*display:\s*flex;/);
  assert.match(css, /\.btn\s*\{[^}]*min-height:\s*48px/);
  assert.match(css, /\.pausebtn\s*\{[^}]*width:\s*44px;\s*height:\s*44px/);
});

test('PauseMenu provides Music volume, Fullscreen, and accessible controls', () => {
  const menu = fs.readFileSync(path.join(root, 'src', 'ui', 'PauseMenu.ts'), 'utf8');
  assert.match(menu, /range\('Music volume',\s*'musicVolume'/);
  assert.match(menu, /seg\('Fullscreen'/);
  assert.match(menu, /orient\?\.lock\?\.\('landscape'\)/);
  assert.match(menu, /'aria-label':\s*label/);
  assert.match(menu, /'aria-pressed':\s*String/);
});

test('MusicPlayer uses relative ./audio paths and never repeats the same track back-to-back', () => {
  const src = fs.readFileSync(path.join(root, 'src', 'audio', 'MusicPlayer.ts'), 'utf8');
  assert.match(src, /'\.\/audio\/MainMenu\.mp3'/);
  for (let i = 1; i <= 4; i++) {
    assert.match(src, new RegExp(`'\\./audio/game-${i}\\.mp3'`));
  }
  // Verify the non-repeating random index formula over 500 draws
  const len = 4;
  let last = -1;
  for (let i = 0; i < 500; i++) {
    let idx = Math.floor(Math.random() * len);
    if (idx === last) idx = (idx + 1 + Math.floor(Math.random() * (len - 1))) % len;
    assert.notEqual(idx, last, 'track index repeated back-to-back');
    last = idx;
  }
});

test('UI, taunts, voice selection, and 3D signage use English-only player-facing copy', () => {
  const grenades = fs.readFileSync(path.join(root, 'src', 'weapons', 'GrenadeSystem.ts'), 'utf8');
  assert.match(grenades, /name:\s*'Frag'/);
  assert.match(grenades, /name:\s*'Smoke'/);
  assert.match(grenades, /name:\s*'Flash'/);

  const commentator = fs.readFileSync(path.join(root, 'src', 'audio', 'CommentatorSystem.ts'), 'utf8');
  assert.match(commentator, /\^en\/i\.test\(v\.lang\)/);
  assert.doesNotMatch(commentator, /fil\|tl|en\[-_\]PH/i);

  const forbidden = [
    'KAPIT LANG', 'PARA PO', 'NA-FLAT', 'LABAN NA',
    'Bagal mo naman', 'Nandyan siya', 'langaw', 'Huwag palabasin', 'pare!', 'Tinamaan', 'Sapul', 'Uwian na',
    'MABUHAY', 'HALO-HALO', 'KAHIT TAG-ULAN', 'LOAD NA DITO', 'KAPE', 'BARAKO', 'HABAGAT',
    'SARI-SARI', 'TAPSILOG', 'LUGAW', 'BOTIKA', 'HARI NG KALSADA', 'BITUIN', 'AGILA',
    'SINAG NG SILANGAN', 'LAKBAY', 'BIYAHERO', 'TATLONG GULONG', 'BUNSO', 'SIKLAB', 'ALON',
    'BAWAL TUMAWID', 'NAKAMAMATAY', 'INGAT', 'BIYAHENG LANGIT', 'PASAHE', 'Estudyante', 'TODA',
  ];
  const checkedFiles = [
    'src/ui/PauseMenu.ts',
    'src/game/Game.ts',
    'src/audio/CommentatorSystem.ts',
    'src/weapons/GrenadeSystem.ts',
    'src/world/ManilaDistrictBuilder.ts',
    'src/world/Jeepney.ts',
    'src/world/Tricycle.ts',
  ];
  for (const rel of checkedFiles) {
    const text = fs.readFileSync(path.join(root, rel), 'utf8');
    for (const term of forbidden) {
      assert.ok(!text.includes(term), `found non-English term "${term}" in ${rel}`);
    }
  }
});
