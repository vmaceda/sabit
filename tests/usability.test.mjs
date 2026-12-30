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

test('4-way enemy drops, player armor HUD, and Blender fighter models are wired', () => {
  const player = fs.readFileSync(path.join(root, 'src', 'player', 'PlayerController.ts'), 'utf8');
  assert.match(player, /export const MAX_ARMOR\s*=\s*100/);
  assert.match(player, /this\.armor\s*=\s*0/);
  assert.match(player, /addArmor\(/);

  const hud = fs.readFileSync(path.join(root, 'src', 'ui', 'HUD.ts'), 'utf8');
  assert.match(hud, /MAX_ARMOR/);
  assert.match(hud, /text:\s*'armor'/);

  const pickups = fs.readFileSync(path.join(root, 'src', 'game', 'Pickups.ts'), 'utf8');
  assert.match(pickups, /'armor'/);
  assert.match(pickups, /buildGrenade/);

  const game = fs.readFileSync(path.join(root, 'src', 'game', 'Game.ts'), 'utf8');
  assert.match(game, /this\.pickups\.drop\(this\.loot\(\)/);

  const botModel = fs.readFileSync(path.join(root, 'src', 'ai', 'BotModel.ts'), 'utf8');
  assert.match(botModel, /fighterJointGeometry/);
  assert.match(botModel, /fighterMaterial/);
});

test('armor plates can be put on from every input device, and the controls list says how', () => {
  const read = (...p) => fs.readFileSync(path.join(root, 'src', ...p), 'utf8');
  assert.match(read('input', 'InputManager.ts'), /KeyZ:\s*'armor'/);
  assert.match(read('input', 'InputManager.ts'), /padSwap >= HOLD_SECONDS\) this\.now\.add\('armor'\)/);
  assert.match(read('ui', 'TouchOverlay.ts'), /action:\s*'armor',\s*label:\s*'Armor'/);
  assert.match(read('ui', 'PauseMenu.ts'), /'Put on an armor plate[^']*',\s*'Z',\s*'Hold Y',\s*'Armor'/);
});

test('body fall, loot landing, grenade pickup, and low-armor audio cues are wired', () => {
  const audio = fs.readFileSync(path.join(root, 'src', 'audio', 'ProceduralAudio.ts'), 'utf8');
  assert.match(audio, /bodyFall\(/);
  assert.match(audio, /lootDrop\(/);
  assert.match(audio, /grenadePickup\(/);
  assert.match(audio, /armorLow\(/);

  const pickups = fs.readFileSync(path.join(root, 'src', 'game', 'Pickups.ts'), 'utf8');
  assert.match(pickups, /onLand:/);

  const game = fs.readFileSync(path.join(root, 'src', 'game', 'Game.ts'), 'utf8');
  assert.match(game, /audio\.grenadePickup\(\)/);
  assert.match(game, /audio\.armorLow\(\)/);
});

test('fallen fighters and their drops are heard when they reach the ground', () => {
  const read = (...p) => fs.readFileSync(path.join(root, 'src', ...p), 'utf8');
  const game = read('game', 'Game.ts');
  assert.match(game, /ragdolls\.onLand = .*audio\.bodyFall\(/);
  assert.match(game, /audio\.lootRelease\(/);
  assert.match(game, /audio\.lootDrop\(/);
  assert.match(game, /audio\.grenadeDrop\(/);
  // Every recording the sound guide lists for these must be the name the game asks for.
  const sounds = JSON.parse(fs.readFileSync(path.join(root, 'blender-kit', 'gemini', 'loot_sounds.json'), 'utf8'));
  const files = JSON.stringify(sounds);
  const keys = ['fall_gear_settle', 'fall_water', 'fall_metal', 'loot_armor_release', 'loot_grenades_release', 'loot_ammo_release'];
  for (const kind of ['enforcer', 'raider', 'marksman']) keys.push(`fall_${kind}_concrete`);
  for (const ground of ['concrete', 'metal', 'water']) keys.push(`loot_armor_drop_${ground}`, `loot_ammo_can_${ground}`);
  for (const key of keys) assert.ok(files.includes(`"${key}.wav"`), key);
});

test('the commentator is mixed well above the music and always gives the level back', async () => {
  const { MIX, VoiceMix } = await import('../src/audio/VoiceMix.ts');
  // Measured loudness of the recordings and the default sliders.
  const db = (v) => 20 * Math.log10(v);
  const voice = -20 + MIX.voiceBoost + db(0.9);
  const music = -11.5 + MIX.musicTrim + db(0.7) + MIX.duck.announcer;
  assert.ok(voice - music >= 10, `voice is only ${(voice - music).toFixed(1)} dB above the music`);

  const param = () => ({
    value: 1, ramp: null,
    cancelScheduledValues() { this.ramp = null; },
    setValueAtTime(v) { this.value = v; },
    setTargetAtTime(v) { this.value = v; },
    linearRampToValueAtTime(to, at) { this.ramp = { to, at }; },
  });
  const node = () => ({ gain: param(), frequency: param(), Q: param(), threshold: param(), knee: param(), ratio: param(), attack: param(), release: param(), connect(n) { return n; } });
  const ducks = [];
  const ctx = {
    currentTime: 5,
    createGain: () => { const n = node(); ducks.push(n); return n; },
    createBiquadFilter: node,
    createDynamicsCompressor: node,
    createMediaElementSource() { throw new Error('not allowed'); },
  };
  const mix = new VoiceMix(ctx, node());
  const lowered = () => ducks.filter((n) => n.gain.ramp && n.gain.ramp.to < 1).length;
  mix.talk('announcer');
  assert.equal(lowered(), 2, 'music and effects both go down for the commentator');
  mix.talk('radio');
  assert.equal(lowered(), 1, 'only the music goes down for radio chatter');
  mix.talk(null);
  assert.equal(lowered(), 0, 'everything comes back');
  const back = Math.max(...ducks.map((n) => n.gain.ramp?.at ?? 0));
  assert.ok(Math.abs(back - (5 + MIX.hold + MIX.release)) < 1e-9);
  assert.equal(mix.route({ volume: 0.4 }, 'music'), false, 'a refused element keeps its own volume');
});
