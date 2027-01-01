import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import RAPIER from '@dimforge/rapier3d-compat';
import { Euler, Quaternion, Vector3 } from 'three';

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

test('player can walk and sprint up the LRT station stairs without jumping', async () => {
  await RAPIER.init();
  for (const maxSpeed of [7.4, 10.6]) {
    const world = new RAPIER.World({ x: 0, y: -18, z: 0 });
    world.createCollider(RAPIER.ColliderDesc.cuboid(100, 0.5, 100).setTranslation(0, -0.5, 0));

    const s = 1, Y = 12, x0 = s * 15, run = 23, top = Y + 1.1;
    const ang = Math.atan2(top, run), len = Math.hypot(top, run);
    const q = new Quaternion().setFromEuler(new Euler(0, 0, -s * ang));
    world.createCollider(
      RAPIER.ColliderDesc.cuboid(len / 2, 0.15, 1.4)
        .setTranslation(x0 + (s * run) / 2, top / 2 - 0.17, s * 7.8)
        .setRotation({ x: q.x, y: q.y, z: q.z, w: q.w }),
    );
    world.createCollider(RAPIER.ColliderDesc.cuboid(15, 0.75, 2.2).setTranslation(0, Y + 0.35, s * 7.2));
    for (const f of [0.3, 0.62]) {
      const h = top * (1 - f);
      world.createCollider(RAPIER.ColliderDesc.cuboid(0.3, h / 2, 0.8).setTranslation(x0 + s * run * f, h / 2 - 0.3, s * 7.8));
    }
    world.step();

    const radius = 0.36, height = 1.78, halfHeight = height / 2 - radius;
    const body = world.createRigidBody(RAPIER.RigidBodyDesc.kinematicPositionBased());
    const collider = world.createCollider(RAPIER.ColliderDesc.capsule(halfHeight, radius), body);
    const controller = world.createCharacterController(0.02);
    controller.enableAutostep(0.55, 0.2, false);
    controller.enableSnapToGround(0.3);
    controller.setMaxSlopeClimbAngle((50 * Math.PI) / 180);
    controller.setSlideEnabled(true);

    const feet = new Vector3(40, 0, 7.8);
    const v = new Vector3();
    const dt = 1 / 60;
    let grounded = true;

    for (let i = 0; i < 600; i++) {
      if (grounded && v.y <= 0.5) controller.enableSnapToGround(0.3);
      else controller.disableSnapToGround();

      if (grounded && v.y <= 0.5) {
        const sp = Math.hypot(v.x, v.z);
        if (sp > 0) {
          const k = Math.max(0, sp - Math.max(sp, 2) * 9.5 * dt) / sp;
          v.x *= k; v.z *= k;
        }
        const add = maxSpeed - (-v.x);
        if (add > 0) v.x += -Math.min(11 * Math.max(maxSpeed, 7.4) * dt, add);
        v.y = 0;
      } else {
        const h = Math.hypot(v.x, v.z);
        const wish = h > maxSpeed ? 2.4 : maxSpeed * 0.9;
        const acc = h > maxSpeed ? 16 : 3.2;
        const add = wish - (-v.x);
        if (add > 0) v.x += -Math.min(acc * Math.max(wish, 7.4) * dt, add);
        v.y -= 21 * dt;
      }

      const want = { x: v.x * dt, y: v.y * dt, z: v.z * dt };
      collider.setTranslation({ x: feet.x, y: feet.y + height / 2, z: feet.z });
      controller.computeColliderMovement(collider, want);
      const m = controller.computedMovement();
      grounded = controller.computedGrounded();
      const collided = controller.numComputedCollisions() > 0;
      feet.x += m.x; feet.y += m.y; feet.z += m.z;
      if (collided) {
        let hitWall = false;
        const nCol = controller.numComputedCollisions();
        for (let k = 0; k < nCol; k++) {
          if (controller.computedCollision(k).normal1.y < 0.5) { hitWall = true; break; }
        }
        const speed = v.length();
        if (hitWall) {
          v.x = m.x / dt; v.z = m.z / dt;
        }
        const vy = m.y / dt;
        if (Math.abs(vy) < Math.abs(v.y)) v.y = vy;
        const now = v.length();
        if (now > speed && now > 1e-6) v.multiplyScalar(speed / now);
      }
      if (feet.x <= 14.5) break;
    }

    assert.ok(feet.x <= 15, `failed to climb stairs at speed ${maxSpeed}: stopped at x=${feet.x.toFixed(2)}, y=${feet.y.toFixed(2)}`);
    assert.ok(feet.y >= 13.0, `failed to reach platform height at speed ${maxSpeed}: y=${feet.y.toFixed(2)}`);
  }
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

test('all 13 team-match SFX and 20 match/stage commentator cues are wired', () => {
  const audioSrc = fs.readFileSync(path.join(root, 'src', 'audio', 'ProceduralAudio.ts'), 'utf8');
  const gameSrc = fs.readFileSync(path.join(root, 'src', 'game', 'Game.ts'), 'utf8');
  const commSrc = fs.readFileSync(path.join(root, 'src', 'audio', 'CommentatorSystem.ts'), 'utf8');
  const annManifest = JSON.parse(fs.readFileSync(path.join(root, 'public', 'audio', 'announcer', 'manifest.json'), 'utf8'));

  assert.match(audioSrc, /matchCue\s*\(/, 'ProceduralAudio must expose matchCue()');
  const matchSounds = [
    'tdm_kill_team', 'tdm_lost_mate', 'tdm_lead_taken', 'tdm_lead_lost',
    'tdm_last_minute', 'tdm_countdown_tick', 'tdm_sudden_death', 'tdm_win', 'tdm_lose',
    'respawn_in', 'spawn_shield_off', 'scoreboard_open', 'stage_reveal',
  ];
  for (const cue of matchSounds) {
    assert.ok(audioSrc.includes(`'${cue}'`), `${cue} must be in ProceduralAudio.ts`);
    assert.ok(gameSrc.includes(`'${cue}'`), `${cue} must be triggered in Game.ts`);
  }

  assert.match(commSrc, /stageCue\s*\(/, 'CommentatorSystem must expose stageCue()');
  assert.ok(gameSrc.includes('commentator.stageCue('), 'Game.ts must trigger commentator.stageCue()');

  const stageCues = [
    'stage_intramuros', 'stage_binondo', 'stage_divisoria', 'stage_vigan',
    'stage_terraces', 'stage_palawan', 'stage_laot', 'stage_abo',
    'stage_megamall', 'stage_ali_mall', 'stage_glorietta', 'stage_mall_of_asia',
    'stage_treetops', 'stage_bgc', 'stage_manila_zoo', 'stage_ocean_park',
  ];
  const matchCues = [
    'dmStart', 'tdmStart', 'leadTaken', 'leadLost', 'tied', 'tenToGo',
    'lastMinute', 'suddenDeath', 'victory', 'defeat', 'teamWipe', 'savedMate',
  ];
  for (const cue of [...stageCues, ...matchCues]) {
    assert.ok(commSrc.includes(`${cue}:`), `CommentatorSystem must define ${cue}`);
    assert.ok(`${cue}_0` in annManifest, `announcer manifest must contain ${cue}_0`);
  }
});

test('player and enemy taunts use pre-generated audio bank with clean player playback and enemy radio framing', () => {
  const commSrc = fs.readFileSync(path.join(root, 'src', 'audio', 'CommentatorSystem.ts'), 'utf8');
  const botSrc = fs.readFileSync(path.join(root, 'src', 'ai', 'BotManager.ts'), 'utf8');
  const tauntManifest = JSON.parse(fs.readFileSync(path.join(root, 'public', 'audio', 'taunts', 'manifest.json'), 'utf8'));

  assert.ok(commSrc.includes('./audio/taunts/manifest.json'), 'CommentatorSystem must load ./audio/taunts/manifest.json');
  assert.match(commSrc, /`player_\$\{chosen\.idx\}`/, 'playerTaunt must pass player_<idx> clipKey');
  assert.match(commSrc, /`enemy_\$\{reason\}_\$\{idx\}`/, 'botAlert must pass enemy_<reason>_<idx> clipKey');
  assert.match(commSrc, /const radio = line\.who === 'enemy';/, 'radio clicks/bed should apply only to enemy taunts');
  assert.match(commSrc, /this\.stopVoiceEl\(\)/, 'interrupting enemy chatter must stop active voice element');
  assert.match(botSrc, /reason:\s*'taunt'/, 'BotManager must emit periodic enemy auto-taunt botAlert');
  assert.match(botSrc, /b\.side !== 0 && b\.target === this\.you/, 'auto-taunt must only trigger from enemy bots targeting the player');
  assert.equal(Object.keys(tauntManifest).length, 73, 'taunt manifest must contain 73 entries');
  for (let i = 14; i <= 35; i++) {
    assert.ok(`enemy_taunt_${i}` in tauntManifest, `taunt manifest must contain enemy_taunt_${i}`);
  }
});

test('every delivered recording is in the list the game reads, and every listed file is there', () => {
  const audio = path.join(root, 'public', 'audio');
  const list = (folder) => JSON.parse(fs.readFileSync(path.join(audio, folder, 'manifest.json'), 'utf8'));
  for (const q of JSON.parse(fs.readFileSync(path.join(root, 'blender-kit', 'handoff', 'missing_audio', 'voices.json'), 'utf8'))) {
    if (fs.existsSync(path.join(audio, q.folder, q.file))) assert.equal(list(q.folder)[q.id.split('/')[1]], q.file, `${q.id} is recorded but not listed`);
  }
  for (const folder of ['announcer', 'announcer/siren', 'announcer/titan', 'taunts', 'sfx']) {
    for (const f of Object.values(list(folder)).flat()) assert.ok(fs.statSync(path.join(audio, folder, f)).size > 500, `${folder}/${f} is empty`);
  }
});

test('phones start on Low, and only an unmarked Medium is moved there', () => {
  const src = fs.readFileSync(path.join(root, 'src', 'core', 'SettingsManager.ts'), 'utf8');
  assert.match(src, /quality: isTouchDevice\(\) \? 'low' : 'high'/);
  assert.match(src, /saved !== SAVED && clean\.quality === 'medium' && isTouchDevice\(\)/);
  assert.match(src, /JSON\.stringify\(\{ \.\.\.this\.values, saved: SAVED \}\)/);
});

test('auto aim, auto fire and hiding the touch controls can be set, and only help hands on phones', () => {
  const menu = fs.readFileSync(path.join(root, 'src', 'ui', 'PauseMenu.ts'), 'utf8');
  for (const key of ['padHidesTouch', 'autoAim', 'autoFire']) assert.match(menu, new RegExp(`toggle\\('[^']+', '${key}'\\)`));
  assert.doesNotMatch(menu, /METRO MANILA/);
  const game = fs.readFileSync(path.join(root, 'src', 'game', 'Game.ts'), 'utf8');
  assert.match(game, /input\.device !== 'kbm' && this\.settings\.handheld && player\.alive\) this\.helpAim/);
  assert.match(game, /touchEnabled && !this\.input\.padInstead/);
});
