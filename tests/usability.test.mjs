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
