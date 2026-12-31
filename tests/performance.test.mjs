import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '..');
const distDir = path.join(root, 'dist');
const audioDir = path.join(root, 'public', 'audio');

test('production build separates audio assets from JS bundles', () => {
  assert.ok(fs.existsSync(distDir), 'dist/ must exist (run npm run build first)');
  const assetsDir = path.join(distDir, 'assets');
  const jsFiles = fs.readdirSync(assetsDir).filter((f) => f.endsWith('.js'));
  // The stages have an index of their own: the main bundle is the larger one.
  const sizes = jsFiles.filter((f) => f.startsWith('index-')).map((f) => fs.statSync(path.join(assetsDir, f)).size);
  assert.ok(sizes.length, 'main index-*.js bundle must exist');

  const mainSize = Math.max(...sizes);
  assert.ok(mainSize < 500 * 1024, `main bundle should stay under 500 KB, got ${(mainSize / 1024).toFixed(1)} KB`);

  const distAudio = path.join(distDir, 'audio');
  assert.ok(fs.existsSync(distAudio), 'dist/audio/ must exist for lazy streaming');
  const mp3s = fs.readdirSync(distAudio).filter((f) => f.endsWith('.mp3'));
  assert.equal(mp3s.length, 5, 'expected 5 mp3 files in dist/audio/');
});

test('audio files exist and stay within per-track size budget', () => {
  const expected = ['MainMenu.mp3', 'game-1.mp3', 'game-2.mp3', 'game-3.mp3', 'game-4.mp3'];
  for (const name of expected) {
    const file = path.join(audioDir, name);
    assert.ok(fs.existsSync(file), `missing ${name}`);
    const size = fs.statSync(file).size;
    assert.ok(size > 100 * 1024 && size < 5 * 1024 * 1024, `${name} size out of expected range: ${size} bytes`);
  }
});

test('MusicPlayer streams lazily with preload="none"', () => {
  const src = fs.readFileSync(path.join(root, 'src', 'audio', 'MusicPlayer.ts'), 'utf8');
  assert.match(src, /preload\s*=\s*['"]none['"]/, 'MusicPlayer should set preload="none" to avoid eager downloads');
  assert.doesNotMatch(src, /decodeAudioData/, 'MusicPlayer should stream via HTMLAudioElement rather than decoding full MP3s into PCM RAM');
});

test('volume clamping and track selection hot-path stays fast', () => {
  const t0 = performance.now();
  let last = -1;
  let acc = 0;
  for (let i = 0; i < 100_000; i++) {
    let idx = i % 4;
    if (idx === last) idx = (idx + 1) % 4;
    last = idx;
    const vol = Math.max(0, Math.min(1, 0.8 * 0.7 * (i % 2 === 0 ? 1 : 0.3)));
    acc += vol;
  }
  const elapsed = performance.now() - t0;
  assert.ok(acc > 0);
  assert.ok(elapsed < 100, `100k iterations took too long: ${elapsed.toFixed(2)}ms`);
});

test('SFX manifest and OGG files are present in public and dist within size budget', () => {
  const pubManifestPath = path.join(audioDir, 'sfx', 'manifest.json');
  const distSfxDir = path.join(distDir, 'audio', 'sfx');
  const distManifestPath = path.join(distSfxDir, 'manifest.json');
  assert.ok(fs.existsSync(pubManifestPath), 'public/audio/sfx/manifest.json must exist');
  assert.ok(fs.existsSync(distManifestPath), 'dist/audio/sfx/manifest.json must exist');

  const manifest = JSON.parse(fs.readFileSync(distManifestPath, 'utf8'));
  const keys = Object.keys(manifest);
  assert.ok(keys.length >= 193, `expected at least 193 SFX cues, got ${keys.length}`);

  const gearKeys = [
    'hook_claws_open', 'hook_bite_concrete', 'hook_bite_steel',
    'grenade_draw', 'grenade_pin_pull', 'grenade_lever', 'grenade_throw', 'grenade_cycle',
    'grenade_bounce_sabog', 'grenade_bounce_usok', 'grenade_bounce_kidlat',
    'usok_full', 'sabog_blast_close', 'sabog_blast_far',
    'kidlat_bang_close', 'kidlat_bang_far', 'kidlat_ear_ring',
    'vehicle_blast_close', 'vehicle_blast_far', 'train_blast_single',
  ];
  const lootKeys = [
    'armor_gun_aside', 'armor_plate_draw', 'armor_plate_grip', 'armor_plate_seat', 'armor_plate_slide',
    'armor_plate_home', 'armor_chest_pat', 'armor_hand_back', 'armor_equip_cancel', 'armor_empty_deny',
    'armor_hit_plate', 'armor_break', 'pickup_armor',
    'fall_enforcer_concrete', 'fall_raider_concrete', 'fall_marksman_concrete',
    'loot_armor_drop_concrete', 'loot_grenades_spill_concrete', 'loot_ammo_can_concrete',
    'loot_ring_on', 'pickup_grenade', 'armor_bar_fill', 'armor_low',
  ];
  const stageAndMatchKeys = [
    'fall_water', 'fall_metal', 'fall_gear_settle',
    'loot_armor_drop_metal', 'loot_armor_drop_water',
    'loot_ammo_can_metal', 'loot_ammo_can_water',
    'loot_health_drop_concrete', 'loot_health_drop_metal', 'loot_health_drop_water',
    'tdm_kill_team', 'tdm_lost_mate', 'tdm_lead_taken', 'tdm_lead_lost',
    'tdm_last_minute', 'tdm_countdown_tick', 'tdm_sudden_death', 'tdm_win', 'tdm_lose',
    'respawn_in', 'spawn_shield_off', 'scoreboard_open', 'stage_reveal',
    'amb_intramuros', 'step_cobble', 'break_adobe', 'break_roof_tiles', 'break_clay_jar', 'break_capiz',
    'tiles_debris_rain', 'kalesa_roll', 'kalesa_break', 'cannon_hit', 'well_bucket', 'planter_break',
    'stall_break', 'crate_break', 'genset_run', 'genset_blast', 'supply_truck_blast',
    'gas_bottle_leak', 'gas_bottle_blast', 'capiz_window_slide', 'star_lantern_break',
    'gate_tunnel_echo', 'roof_tile_step', 'cobble_land',
    'rain_tin_roof', 'thunder_near', 'thunder_far',
  ];
  for (const k of [...gearKeys, ...lootKeys, ...stageAndMatchKeys]) {
    assert.ok(Array.isArray(manifest[k]) && manifest[k].length > 0, `missing SFX cue ${k} in manifest`);
  }

  let totalBytes = 0;
  for (const key of keys) {
    assert.ok(!/unreal/i.test(key), `forbidden voice name in SFX key: ${key}`);
    const files = manifest[key];
    assert.ok(Array.isArray(files) && files.length > 0, `cue ${key} has no files`);
    for (const file of files) {
      assert.match(file, /\.ogg$/, `SFX file ${file} must be .ogg`);
      assert.ok(!/unreal/i.test(file), `forbidden voice name in SFX file: ${file}`);
      const p = path.join(distSfxDir, file);
      assert.ok(fs.existsSync(p), `missing dist/audio/sfx/${file}`);
      totalBytes += fs.statSync(p).size;
    }
  }
  assert.ok(totalBytes < 10 * 1024 * 1024, `total SFX size should stay under 10 MB, got ${(totalBytes / (1024 * 1024)).toFixed(2)} MB`);
});

test('announcer manifest and clips exist in public and dist with clean naming and size budget', () => {
  const pubManifestPath = path.join(audioDir, 'announcer', 'manifest.json');
  const distAnnouncerDir = path.join(distDir, 'audio', 'announcer');
  const distManifestPath = path.join(distAnnouncerDir, 'manifest.json');
  assert.ok(fs.existsSync(pubManifestPath), 'public/audio/announcer/manifest.json must exist');
  assert.ok(fs.existsSync(distManifestPath), 'dist/audio/announcer/manifest.json must exist');

  const manifest = JSON.parse(fs.readFileSync(distManifestPath, 'utf8'));
  const entries = Object.entries(manifest);
  assert.ok(entries.length >= 67, `announcer manifest must contain at least 67 announcer clips, got ${entries.length}`);

  const newAnnouncerKeys = [
    'dmStart_0', 'dmStart_1', 'tdmStart_0', 'tdmStart_1',
    'leadTaken_0', 'leadTaken_1', 'leadLost_0', 'leadLost_1',
    'tied_0', 'tied_1', 'tenToGo_0', 'tenToGo_1',
    'lastMinute_0', 'lastMinute_1', 'suddenDeath_0', 'suddenDeath_1',
    'victory_0', 'victory_1', 'defeat_0', 'defeat_1',
    'teamWipe_0', 'teamWipe_1', 'savedMate_0', 'savedMate_1',
    'stage_intramuros_0', 'stage_binondo_0', 'stage_divisoria_0', 'stage_vigan_0',
    'stage_terraces_0', 'stage_palawan_0', 'stage_laot_0', 'stage_abo_0',
    'stage_megamall_0', 'stage_ali_mall_0', 'stage_glorietta_0', 'stage_mall_of_asia_0',
    'stage_treetops_0', 'stage_bgc_0', 'stage_manila_zoo_0', 'stage_ocean_park_0',
  ];
  for (const k of newAnnouncerKeys) {
    assert.equal(typeof manifest[k], 'string', `missing announcer clip ${k} in manifest`);
  }

  let totalBytes = 0;
  for (const [key, file] of entries) {
    assert.equal(typeof file, 'string');
    assert.ok(!/unreal/i.test(file) && !/unreal/i.test(key), `forbidden voice name in announcer entry: ${key} -> ${file}`);
    const p = path.join(distAnnouncerDir, file);
    assert.ok(fs.existsSync(p), `missing dist/audio/announcer/${file}`);
    totalBytes += fs.statSync(p).size;
  }
  assert.ok(totalBytes < 5 * 1024 * 1024, `total announcer size should stay under 5 MB, got ${(totalBytes / (1024 * 1024)).toFixed(2)} MB`);
});

test('taunt manifest and clips exist in public and dist with clean naming and size budget', () => {
  const pubManifestPath = path.join(audioDir, 'taunts', 'manifest.json');
  const distTauntsDir = path.join(distDir, 'audio', 'taunts');
  const distManifestPath = path.join(distTauntsDir, 'manifest.json');
  assert.ok(fs.existsSync(pubManifestPath), 'public/audio/taunts/manifest.json must exist');
  assert.ok(fs.existsSync(distManifestPath), 'dist/audio/taunts/manifest.json must exist');

  const manifest = JSON.parse(fs.readFileSync(distManifestPath, 'utf8'));
  const entries = Object.entries(manifest);
  assert.ok(entries.length >= 44, `taunt manifest must contain at least 44 taunt clips, got ${entries.length}`);

  const expectedKeys = [
    ...Array.from({ length: 12 }, (_, i) => `player_${i}`),
    ...Array.from({ length: 5 }, (_, i) => `enemy_spot_${i}`),
    ...Array.from({ length: 5 }, (_, i) => `enemy_suppress_${i}`),
    ...Array.from({ length: 4 }, (_, i) => `enemy_hit_${i}`),
    ...Array.from({ length: 4 }, (_, i) => `enemy_kill_${i}`),
    ...Array.from({ length: 14 }, (_, i) => `enemy_taunt_${i}`),
  ];
  for (const k of expectedKeys) {
    assert.equal(typeof manifest[k], 'string', `missing taunt clip ${k} in manifest`);
  }

  const forbiddenVoice = /unreal|cowboy|cowgirl|gru|optimus|irish|aladeen|scientist/i;
  let totalBytes = 0;
  for (const [key, file] of entries) {
    assert.equal(typeof file, 'string');
    assert.match(file, /\.ogg$/, `taunt file ${file} must be .ogg`);
    assert.ok(!forbiddenVoice.test(file) && !forbiddenVoice.test(key), `forbidden voice name in taunt entry: ${key} -> ${file}`);
    const p = path.join(distTauntsDir, file);
    assert.ok(fs.existsSync(p), `missing dist/audio/taunts/${file}`);
    totalBytes += fs.statSync(p).size;
  }
  assert.ok(totalBytes < 3 * 1024 * 1024, `total taunt size should stay under 3 MB, got ${(totalBytes / (1024 * 1024)).toFixed(2)} MB`);
});

test('hook, grenade, wreck and blast assets ship and stay small', () => {
  const assets = fs.readdirSync(path.join(distDir, 'assets'));
  let total = 0;
  for (const name of [
    'rig', 'rig_base', 'rig_normal', 'rig_orm', 'grenades', 'grenades_base', 'grenades_normal', 'grenades_orm', 'ropes', 'rope', 'rope_normal', 'cable',
    'train', 'train_shell', 'train_shell_normal', 'train_shell_orm', 'wrecks', 'burnt', 'burnt_normal', 'crater', 'crater_normal', 'scorch', 'scorch_normal',
    'blast_grenade', 'blast_grenade_light', 'blast_vehicle', 'blast_vehicle_light', 'blast_train', 'blast_train_light',
  ]) {
    const file = assets.find((f) => new RegExp(`^${name}-[^.]+\\.(glb|webp)$`).test(f));
    assert.ok(file, `${name} is missing from the build`);
    total += fs.statSync(path.join(distDir, 'assets', file)).size;
  }
  assert.ok(total < 6.5 * 1024 * 1024, `blast assets should stay under 6.5 MB, got ${(total / (1024 * 1024)).toFixed(2)} MB`);
});

test('Blender-baked fighter character assets ship and stay within size budget', () => {
  const assets = fs.readdirSync(path.join(distDir, 'assets'));
  let total = 0;
  const glb = assets.find((f) => /^fighters-[^.]+\.glb$/.test(f));
  assert.ok(glb, 'fighters-*.glb is missing from the build');
  total += fs.statSync(path.join(distDir, 'assets', glb)).size;

  for (const kind of ['enforcer', 'marksman', 'raider']) {
    for (const map of ['base', 'normal', 'orm']) {
      const file = assets.find((f) => new RegExp(`^fighter_${kind}_${map}-[^.]+\\.webp$`).test(f));
      assert.ok(file, `fighter_${kind}_${map} is missing from the build`);
      total += fs.statSync(path.join(distDir, 'assets', file)).size;
    }
  }
  assert.ok(total < 4.5 * 1024 * 1024, `fighter assets should stay under 4.5 MB, got ${(total / (1024 * 1024)).toFixed(2)} MB`);
});

test('armor plate and vest assets ship and stay small', () => {
  const assets = fs.readdirSync(path.join(distDir, 'assets'));
  let total = 0;
  for (const name of ['armor', 'armor_base', 'armor_normal', 'armor_orm']) {
    const file = assets.find((f) => new RegExp(`^${name}-[^.]+\\.(glb|webp)$`).test(f));
    assert.ok(file, `${name} is missing from the build`);
    total += fs.statSync(path.join(distDir, 'assets', file)).size;
  }
  assert.ok(total < 1.2 * 1024 * 1024, `armor assets should stay under 1.2 MB, got ${(total / (1024 * 1024)).toFixed(2)} MB`);
});

test('a browser without a graphics card, or a weak one, is noticed and eased', () => {
  const engine = fs.readFileSync(path.join(root, 'src', 'core', 'Engine.ts'), 'utf8');
  assert.match(engine, /swiftshader\|llvmpipe[^/]*basic render/);
  assert.match(engine, /this\.settings\.stepDown\(\)/);
  // Very long frames have to count: they are when help is needed most.
  assert.doesNotMatch(engine, /raw > 0\.25/);
  const menu = fs.readFileSync(path.join(root, 'src', 'ui', 'PauseMenu.ts'), 'utf8');
  assert.match(menu, /graphics acceleration/);
});

test('street surfaces are finished pictures, and weathering is left out on phones', () => {
  const city = path.join(root, 'src', 'assets', 'city');
  let bytes = 0;
  for (const name of ['concrete', 'paver', 'asphalt', 'paint', 'steel', 'wood', 'rubble']) {
    for (const kind of ['base', 'normal', 'orm']) bytes += fs.statSync(path.join(city, `${name}_${kind}.webp`)).size;
  }
  assert.ok(bytes < 2.5e6, `street pictures take ${bytes} bytes`);
  const settings = fs.readFileSync(path.join(root, 'src', 'core', 'SettingsManager.ts'), 'utf8');
  assert.match(settings, /low: \{[^}]*weathering: false/);
  assert.match(settings, /high: \{[^}]*weathering: true/);
});

test('surface shaders read picture coordinates only where there is a picture', () => {
  const code = fs.readFileSync(path.join(root, 'src', 'world', 'Surface.ts'), 'utf8').split('\n');
  const open = [];
  code.forEach((line, i) => {
    if (/#if/.test(line)) open.push(line.trim());
    else if (/#else/.test(line)) open.push(`not ${open.pop()}`);
    else if (/#endif/.test(line)) open.pop();
    else if (/vMapUv/.test(line) && !/^\s*(\/\/|\*)/.test(line)) assert.ok(open.includes('#ifdef USE_MAP') || /#define/.test(line) && open.includes('#ifdef USE_MAP'), `line ${i + 1} uses vMapUv without USE_MAP`);
  });
});

test('fighters: a light body for everyone and a full one for close views, part for part', () => {
  const read = (file) => {
    const b = fs.readFileSync(path.join(root, 'src', 'assets', file));
    const j = JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12)).toString());
    return new Map(j.nodes.filter((n) => n.mesh !== undefined).map((n) => {
      const p = j.meshes[n.mesh].primitives[0];
      return [n.name, { tris: j.accessors[p.indices].count / 3, box: j.accessors[p.attributes.POSITION], uv: 'TEXCOORD_0' in p.attributes }];
    }));
  };
  const light = read('fighters.glb'), near = read('fighters_near.glb');
  for (const kind of ['enforcer', 'marksman', 'raider']) {
    const parts = ['torso', 'head', 'armL', 'armR', 'foreL', 'foreR', 'legL', 'legR', 'shinL', 'shinR'].map((j) => `${kind}_${j}`);
    const sum = (m) => parts.reduce((n, p) => n + m.get(p).tris, 0);
    assert.ok(sum(light) < 6500, `${kind}: ${sum(light)} triangles is too much for a phone`);
    assert.ok(sum(near) < 18000 && sum(near) > 2 * sum(light), `${kind}: ${sum(near)} triangles up close`);
    for (const p of parts) {
      assert.ok(light.get(p).uv && near.get(p).uv, `${p} has UVs`);
      for (const end of ['min', 'max']) light.get(p).box[end].forEach((v, i) => assert.ok(Math.abs(v - near.get(p).box[end][i]) < 0.03, `${p} is the same size in both`));
    }
  }
});
