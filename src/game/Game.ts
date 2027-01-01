import { Color, type Material, Mesh, type Object3D, type Texture, Vector3 } from 'three';
import { BOT_NAMES, type BotKind, BotManager, type Down, LOST, PROTECTION } from '../ai/BotManager';
import { BotModel } from '../ai/BotModel';
import { CommentatorSystem, type Cue } from '../audio/CommentatorSystem';
import { MusicPlayer } from '../audio/MusicPlayer';
import { type Ground, ProceduralAudio } from '../audio/ProceduralAudio';
import { Engine } from '../core/Engine';
import { EventBus, type KillInfo, type SurfaceKind } from '../core/EventBus';
import { Layer, type Physics } from '../core/Physics';
import { SettingsManager } from '../core/SettingsManager';
import { clamp, damp, pick, rand, smoothstep } from '../core/math';
import { type BlastKind, type CarBlast, Effects, HEAVY } from '../fx/Effects';
import { Splash } from '../fx/Splash';
import { type PlaceAssets, loadPlace } from '../fx/PlaceAssets';
import { InputManager } from '../input/InputManager';
import { BulletTimeSystem } from '../player/BulletTimeSystem';
import { HipLaunchers } from '../player/HipLaunchers';
import { ARMOR_PER_PLATE, MAX_HEALTH, OVERHEAL, PlayerController } from '../player/PlayerController';
import { ZipLineSystem } from '../player/ZipLineSystem';
import { HUD } from '../ui/HUD';
import { type GameMode, PauseMenu, type RunSummary, toggleFullscreen } from '../ui/PauseMenu';
import { TouchOverlay } from '../ui/TouchOverlay';
import { el } from '../ui/dom';
import { GRENADE_KINDS, plateMaterial, wear } from '../fx/BlastAssets';
import { ArmorSystem, MAX_PLATES } from '../weapons/ArmorSystem';
import { GRENADES, GrenadeSystem } from '../weapons/GrenadeSystem';
import { Projectiles } from '../weapons/Projectiles';
import { ROCKET, Rockets } from '../weapons/Rockets';
import { Cables } from '../world/Cables';
import { Replay } from './Replay';
import { type Cut, type Play, SPAN, Tape, rate } from './Tape';
import { Demolition, pickTarget } from './Demolition';
import { Animals } from '../world/Animals';
import { Aquariums, type Swimmer } from '../world/Aquariums';
import { Fountains } from '../world/Fountains';
import { Flood } from '../world/Flood';
import { Mains } from '../world/Mains';
import { Rain, Roofs } from '../world/Rain';
import type { Look } from '../world/Look';
import { DEEP, Weather, climateOf, eased, forecast, indoors, mixLook, stormy, unlit } from '../world/Weather';
import { MAINS } from '../core/Lamps';
import { Fires, flameSize } from '../world/Fires';
import { Structures } from '../world/Structures';
import { WEAPONS, type WeaponId } from '../weapons/WeaponDefs';
import { WeaponSystem } from '../weapons/WeaponSystem';
import { DestructionSystem } from '../world/DestructionSystem';
import { dress } from '../world/Dressing';
import { type CoverSpot, type District, ManilaDistrictBuilder } from '../world/ManilaDistrictBuilder';
import type { StageModels } from '../world/stages/StageModels';
import { VehicleSystem } from '../world/VehicleSystem';
import { MaterialLibrary } from '../world/MaterialLibrary';
import { Match, PLAYER, TEAMS } from './Match';
import { pickSpawn } from './Spawns';
import { FIXED, type StageChoice, address, fromAddress, newSeed, BUILT, pickStage } from './Stages';
import { Accolades } from './Accolades';
import { PICKUP_COLOR, type PickupKind, Pickups, isGrenade } from './Pickups';

type State = 'title' | 'playing' | 'paused' | 'replay' | 'results';

const MATCH_SECONDS = 300;
const INTERMISSION = 7;
const RESPAWN = 2.6;
const MELEE_RANGE = 3.6;
/** Bots hit the player's armor and health just hard enough to be fair; against each other they hit harder, so matches move along. */
const BOT_ON_BOT = 1.25;
const ASSIST_POINTS = 50;
/** Seconds the scoreboard stays up after a tap on the pad. */
const BOARD_SECONDS = 4;
/** One plate from the ground. */
const TRIM_DISTANCE = 42;
/** What a dip in the water costs. */
const WATER_DAMAGE = 20;

/** Owns every system, wires them together, and runs the two game modes. */
export class Game {
  readonly settings = new SettingsManager();
  readonly events = new EventBus();
  readonly engine: Engine;
  readonly input: InputManager;
  readonly audio: ProceduralAudio;
  readonly music: MusicPlayer;
  readonly commentator: CommentatorSystem;
  readonly player: PlayerController;
  readonly zip: ZipLineSystem;
  private readonly launchers: HipLaunchers;
  readonly focus: BulletTimeSystem;
  readonly weapons: WeaponSystem;
  readonly bots: BotManager;
  readonly destruction: DestructionSystem;
  readonly vehicles: VehicleSystem;
  readonly grenades: GrenadeSystem;
  readonly armor: ArmorSystem;
  readonly projectiles: Projectiles;
  readonly rockets: Rockets;
  readonly structures: Structures;
  /** Places that went down with a building, and how high they were. */
  private readonly splash = new Splash();
  private readonly moved: [Vector3, number][] = [];
  /** Cover that fallen buildings have left. */
  private readonly heaps: CoverSpot[] = [];
  readonly fx: Effects;
  readonly cables: Cables;
  readonly fires: Fires;
  readonly weather = new Weather();
  private readonly flood = new Flood();
  private readonly aquariums: Aquariums;
  /** Only in the zoo. */
  private animals: Animals | null = null;
  private fountains: Fountains | null = null;
  private readonly mains = new Mains();
  private readonly roofs: Roofs;
  private readonly rain: Rain;
  /** The look of the stage in fair weather, under the storm and without power, and which of it is on screen. */
  private readonly skies = { storm: null as Look | null, shown: '', baked: 0 };
  private readonly gust = new Vector3();
  private heading = 0;
  private litter = 0;
  private readonly tape = new Tape();
  private readonly replay: Replay;
  private readonly card: HTMLElement;
  private readonly told = { title: el('h2'), what: el('b'), skip: el('small') };
  /** Seconds the world still runs after the last kill, so that there is something to show. */
  private ending: number | null = null;
  private closing = '';
  private crushing = false;
  private skipped = false;
  /** Whether a pad's A was down already. */
  private held = true;
  private shownAt = 0;
  private firedAt = -9;
  private lastFeat = -9;
  private feats = 0;
  /** The building of a demolition, by number, and where its marker floats. */
  private target: number | null = null;
  private goal: Vector3 | null = null;
  private supply = 0;
  private halfGone = false;
  private lastShare = 0;
  readonly pickups: Pickups;
  readonly accolades: Accolades;
  readonly hud: HUD;
  readonly menu: PauseMenu;
  readonly touch: TouchOverlay;
  district: District;
  /** The map that stands now, and what it is called. */
  stage: StageChoice & { name: string } = { id: FIXED, seed: 0, name: 'Metro Manila' };
  private readonly history: string[] = [];
  private asked = fromAddress(location.search);
  private travelling = false;
  private readonly travelScreen: HTMLElement;
  private readonly mats = new MaterialLibrary();
  state: State = 'title';
  mode: GameMode = 'survival';
  wave = 0;
  private readonly pauseButton: HTMLButtonElement;
  /** Running deathmatch, or null in the solo modes. */
  match: Match | null = null;
  private streets: Vector3[] = [];
  private readonly lastSpawn = new Map<number, Vector3>();
  private spawnedAt: Vector3 | undefined;
  private boardFor = 0;
  private lastCountdownSec = -1;
  /** For the announcer: the player's kills in the blast being worked out, who dropped the player last, how far the side was behind, how long nobody has scored. */
  private blastKills = 0;
  private nemesis: number | null = null;
  private behind = 0;
  private quiet = 0;
  private halved = false;
  private wasProtected = false;
  private boardOpen = false;
  /** Fighter behind the damage the player is about to take, and what with. */
  private attacker: { id: number; weapon: KillInfo['weapon'] } = { id: PLAYER, weapon: 'explosion' };
  private spawnQueue: BotKind[] = [];
  private spawnTimer = 0;
  private intermission = 0;
  private timeLeft = MATCH_SECONDS;
  private clock = 0;
  private deadFor = 0;
  private titleTime = 0;
  private lastTaunt = -99;
  private lastKill = -99;
  private killer = '';
  private hurtFx = 0;
  /** 0..1, how blinded the player is. */
  private dazzle = 0;

  constructor(view: HTMLElement, ui: HTMLElement, readonly physics: Physics) {
    this.engine = new Engine(view, this.settings);
    this.input = new InputManager(this.engine.canvas, this.settings);
    this.audio = new ProceduralAudio(this.settings);
    this.music = new MusicPlayer(this.settings, this.audio);
    this.commentator = new CommentatorSystem(this.settings, this.audio, this.events);

    const { mats } = this;
    this.destruction = new DestructionSystem(physics, this.events);
    this.district = new ManilaDistrictBuilder(physics, this.destruction, mats).build();
    this.vehicles = new VehicleSystem(physics, this.destruction, this.district.vehicles);
    this.fx = new Effects(physics);
    this.fx.registerMaterial = (m) => this.engine.registerMaterial(m);
    this.projectiles = new Projectiles(physics, this.destruction, this.fx);
    this.rockets = new Rockets(physics, this.fx);
    this.aquariums = new Aquariums(physics, this.fx);
    this.structures = new Structures(physics, this.destruction, this.fx, mats);
    this.cables = new Cables(physics);
    this.fires = new Fires(physics);
    this.roofs = new Roofs(physics);
    this.rain = new Rain(1, 0.3, this.roofs);
    this.structures.onMaterial = (m) => this.engine.registerMaterial(m);
    this.zip = new ZipLineSystem(physics, this.events, this.input);
    this.launchers = new HipLaunchers(this.engine, this.zip);
    this.player = new PlayerController(physics, this.events, this.input, this.zip);
    this.focus = new BulletTimeSystem(this.events);
    this.weapons = new WeaponSystem(this.engine, this.settings, this.events, this.input, this.player, this.projectiles, this.rockets, this.fx);
    this.grenades = new GrenadeSystem(physics, this.engine, this.input, this.player, this.weapons, this.fx);
    this.armor = new ArmorSystem(this.engine, this.input, this.player, this.weapons);
    this.bots = new BotManager(physics, this.events, this.district, this.player, this.projectiles, this.fx);
    this.bots.shrink = () => (this.settings.preset.weathering ? this.weapons.shrink : Infinity);
    this.pickups = new Pickups(physics);
    this.accolades = new Accolades(this.events);

    this.dress();
    this.structures.enter(this.district.group, this.district.frames, this.district.overhang);
    this.structures.warm();
    this.engine.scene.add(this.district.group, this.vehicles.group, this.grenades.group, this.fx.group, this.projectiles.mesh, this.rockets.group, this.structures.group, this.cables.group, this.flood.mesh, this.rain.mesh, this.zip.group, this.bots.group, this.pickups.group);
    this.engine.registerMaterial(...BotModel.materials(), ...this.grenades.materials(), ...this.rockets.materials(), ...this.structures.materials(), plateMaterial('world'), this.pickups.material, mats.rubble, mats.splinter, mats.glassEdge);
    this.engine.registerScene();
    this.engine.initPipeline(mats.puddles, mats.wetness);
    this.engine.atmosphere.marks = this.fx.marks;

    this.hud = new HUD(ui);
    this.touch = new TouchOverlay(ui, this.input);
    this.pauseButton = el('button', 'pausebtn', { parent: ui, attrs: { type: 'button', 'aria-label': 'Pause' } });
    this.pauseButton.addEventListener('click', () => this.pause());
    this.menu = new PauseMenu(ui, this.settings, this.audio, {
      start: (m) => this.start(m), resume: () => this.resume(), restart: () => this.start(this.mode, false), next: () => this.start(this.mode), quit: () => this.quit(),
      stage: () => ({ name: this.stage.name, link: address(`${location.origin}${location.pathname}`, this.stage) }),
      machine: () => ({ gpu: this.engine.gpu, software: this.engine.software, fps: this.engine.fps }),
      announcers: () => this.commentator.announcers,
      sample: () => { this.commentator.stop(); this.commentator.cue('headshot'); },
    });
    this.travelScreen = el('div', 'travel', { parent: ui, attrs: { role: 'status', hidden: '' } });
    const rotate = el('div', 'rotate-prompt', { parent: ui, attrs: { role: 'status', 'aria-live': 'polite' } },
      el('div', 'board', {}, el('h2', '', { text: 'ROTATE TO LANDSCAPE' }), el('p', '', { text: 'Turn your device sideways to play Sabit' })),
    );
    if (document.fullscreenEnabled) {
      const fsBtn = el('button', 'btn', { parent: rotate, text: 'Enter Fullscreen & Landscape', attrs: { type: 'button' } });
      fsBtn.addEventListener('click', () => { this.music.unlock(); this.audio.resume(); void toggleFullscreen(true); });
    }
    this.card = el('div', 'replay', { parent: ui, attrs: { hidden: '' } }, el('div', 'band', {}, this.told.title, this.told.what), el('div', 'band', {}, el('span'), this.told.skip));
    this.replay = new Replay({ physics, fx: this.fx, projectiles: this.projectiles, rockets: this.rockets, structures: this.structures, ragdolls: this.bots.ragdolls, camera: this.engine.camera });
    this.engine.scene.add(this.replay.group, this.aquariums.group);
    this.record();
    this.wire();
    this.applySettings();
    this.physics.step(1 / 60);
    this.engine.onFixed = (dt) => this.fixedUpdate(dt);
    this.engine.onFrame = (dt, alpha) => this.frame(dt, alpha);
    this.quit();
  }

  run(): void {
    this.engine.start();
  }

  // ------------------------------------------------------------------ flow

  /** Starts a match. The two deathmatches move to another stage first, unless `fresh` is false. */
  start(mode: GameMode, fresh = true): void {
    if (this.travelling) return;
    this.audio.resume();
    this.music.unlock();
    const to = this.destination(mode, fresh);
    if (to.id === this.stage.id && to.seed === this.stage.seed) this.begin(mode);
    else {
      if (this.state !== 'title') this.commentator.cue('nextMatch');
      void this.travel(to, mode);
    }
  }

  private destination(mode: GameMode, fresh: boolean): StageChoice {
    if (!fresh && this.state !== 'title') return this.stage;
    const { asked } = this;
    if (asked && (mode !== 'demolition' || BUILT.includes(asked.id))) {
      // A seed in the address is for the first match only; a location without one stays.
      if (asked.seed !== null) this.asked = null;
      return { id: asked.id, seed: asked.id === FIXED ? 0 : asked.seed ?? newSeed() };
    }
    if (mode === 'demolition') return pickStage(this.history, Math.random, BUILT);
    return mode === 'teams' || mode === 'deathmatch' ? pickStage(this.history) : { id: FIXED, seed: 0 };
  }

  private async travel(to: StageChoice, mode: GameMode): Promise<void> {
    this.travelling = true;
    this.menu.hide();
    this.hud.root.hidden = true;
    // Asked for now, while the click still counts.
    this.input.requestLock();
    const name = to.id === FIXED ? 'Metro Manila' : to.id.split('_').map((w) => (w === 'of' ? w : w.charAt(0).toUpperCase() + w.slice(1))).join(' ');
    this.travelScreen.replaceChildren(el('span', 'boot-board', { text: name.toUpperCase() }), el('span', '', { text: 'Laying out the streets' }));
    this.travelScreen.hidden = false;
    this.audio.matchCue('stage_reveal');
    try {
      const stages = to.id === FIXED ? null : await Promise.all([import('../world/stages/index'), import('../world/stages/StageBuilder')]);
      const where = stages?.[0].LOCATIONS[to.id];
      const [models, place] = await Promise.all([
        stages && (where?.models || where?.extras) ? stages[1].loadStageModels(to.id, this.settings.preset.smallMaps) : null,
        // Nice to have. Without them everybody keeps the armor they came in.
        stages ? loadPlace(to.id).catch((e: unknown) => { console.warn(`No outfits for ${to.id}`, e); return null; }) : null,
      ]);
      // Two frames, so the name is on screen before the work starts.
      await new Promise((r) => { const t = setTimeout(r, 120); requestAnimationFrame(() => requestAnimationFrame(() => { clearTimeout(t); r(null); })); });
      this.settle(to, name, stages, models, place);
    } catch (e) {
      // Offline, most likely: play where we are.
      console.warn(`Could not load ${to.id}`, e);
      if (!this.district.group.parent) this.settle({ id: FIXED, seed: 0 }, 'Metro Manila', null);
    }
    this.travelling = false;
    this.travelScreen.hidden = true;
    this.begin(mode);
  }

  /** Takes the old map down, frees its memory and puts up the new one. */
  private settle(to: StageChoice, name: string, stages: [typeof import('../world/stages/index'), typeof import('../world/stages/StageBuilder')] | null, models: StageModels | null = null, place: PlaceAssets | null = null): void {
    this.setTarget(null);
    this.calm();
    // Planned first: if that fails, the old map still stands.
    const plan = stages?.[0].plan(to.id, to.seed);
    this.clearField();
    this.zip.reset();
    this.tearDown();
    this.district = plan && stages ? new stages[1].StageBuilder(this.physics, this.destruction, this.mats, this.settings.preset.detail).build(plan, models) : new ManilaDistrictBuilder(this.physics, this.destruction, this.mats).build();
    this.stage = plan ? { id: to.id, seed: plan.seed, name: `${name}, ${plan.look.name.toLowerCase()}, stage ${plan.seed}` } : { id: FIXED, seed: 0, name };
    const { engine, mats, district } = this;
    this.streets = [];
    this.vehicles.load(district.vehicles);
    this.bots.enterDistrict(district);
    mats.wetness.value = district.look.polish ? -district.look.polish : district.look.wet;
    this.audio.rain = district.look.rain ?? district.look.drumming ?? 0;
    engine.scene.add(district.group);
    this.dress();
    this.structures.enter(district.group, district.frames, district.overhang, plan?.location.masonry.rubble, !plan?.location.masonry.rock);
    this.aquariums.enter(district.tanks ?? []);
    if (district.zoo) {
      const { pens, jets, falls } = district.zoo;
      const detail = this.settings.preset.detail;
      this.animals = new Animals(pens, detail);
      this.animals.onCry = (species, at, fright) => this.audio.cry(species, at, fright);
      this.fountains = new Fountains(jets, falls, detail);
      this.fountains.lit(new Color(district.look.sun.color).multiplyScalar(0.16 * district.look.sun.power));
      engine.scene.add(this.animals.group, this.fountains.group);
    }
    engine.registerScene();
    engine.setLook(district.look);
    wear(place?.outfit ?? null);
    this.fx.enter(district.look, plan?.location.masonry ?? null, place?.books);
    this.physics.step(1 / 60);
    if (district.lamps && district.look.lamps) engine.lamps.set(district.lamps, district.look.lamps, (a, b) => this.physics.lineOfSight(a, b));
    else engine.lamps.free();
  }

  /** Dirt, plants and washing, put where the walls and floors of this map turn out to be. */
  private dress(): void {
    this.physics.step(1 / 60);
    const { group, stains, wires } = dress(this.stage.id, this.physics, this.district.nav, this.mats.table(), this.stage.seed, this.district.clean);
    this.district.group.add(group);
    this.cables.enter([...(this.district.wires ?? []), ...wires], this.mats.rubber, this.district.group);
    this.fires.clear();
    this.mains.enter(this.district.group);
    this.skies.storm = null;
    this.skies.shown = '';
    this.fx.marks.grime.set(stains);
  }

  private tearDown(): void {
    const { engine, district, destruction, vehicles, mats } = this;
    const shared = new Set<Material>([...Object.values(mats.table()), mats.rubble, mats.splinter, mats.glassEdge]);
    const own = new Set<Material>(vehicles.materials());
    const collect = (o: Object3D): void => {
      if (!(o instanceof Mesh)) return;
      (o.geometry as Mesh['geometry']).dispose();
      for (const m of Array.isArray(o.material) ? (o.material as Material[]) : [o.material as Material]) if (!shared.has(m)) own.add(m);
    };
    engine.forgetMaterial(...this.aquariums.materials.slice(2));
    this.aquariums.leave();
    if (this.animals) engine.forgetMaterial(...this.animals.materials);
    this.animals?.dispose();
    this.fountains?.dispose();
    this.animals = this.fountains = null;
    this.audio.water = 0;
    this.structures.leave();
    this.cables.leave();
    district.group.traverse(collect);
    destruction.group.removeFromParent();
    destruction.clear();
    vehicles.load([]);
    district.group.removeFromParent();
    engine.forgetMaterial(...own);
    for (const m of own) {
      for (const v of Object.values(m)) if ((v as Texture | null)?.isTexture) (v as Texture).dispose();
      m.dispose();
    }
    this.physics.clearMap();
  }

  private clearField(): void {
    this.bots.clear();
    this.projectiles.clear();
    this.rockets.clear();
    this.pickups.clear();
    this.fires.clear();
    this.fx.clear();
    this.grenades.clear();
  }

  private begin(mode: GameMode): void {
    this.mode = mode;
    this.music.playGame();
    this.clearField();
    this.aquariums.reset();
    this.structures.reset();
    this.cables.reset();
    this.calm();
    this.roofs.measure();
    if (this.settings.values.weather) this.weather.begin(forecast(climateOf(this.stage.id), 1800));
    this.heading = rand(0, 6.283);
    this.destruction.restoreAll();
    this.vehicles.restoreAll();
    const versus = mode === 'teams' || mode === 'deathmatch' || mode === 'demolition';
    if (versus) this.history.push(this.stage.id);
    this.commentator.place = this.audio.place = this.stage.id;
    this.engine.cut();
    this.accolades.reset();
    this.focus.reset();
    this.weapons.resetAmmo();
    this.dazzle = 0;
    this.hud.reset();
    this.commentator.stop();
    this.wave = 0;
    this.clock = 0;
    this.timeLeft = MATCH_SECONDS;
    this.spawnQueue = [];
    this.intermission = 3.5;
    this.spawnTimer = 3;
    this.lastKill = this.lastTaunt = -99;
    this.setTarget(null);
    this.match = mode === 'demolition' ? new Demolition() : versus ? new Match(mode) : null;
    this.bots.difficulty = mode === 'survival' ? 0 : 3;
    this.input.scoreboard = !!this.match;
    this.touch.setScores(!!this.match);
    this.boardFor = 0;
    this.lastCountdownSec = -1;
    this.nemesis = null;
    this.behind = this.quiet = 0;
    this.halved = false;
    this.wasProtected = false;
    this.boardOpen = false;
    this.lastSpawn.clear();
    this.spawnedAt = undefined;
    if (this.match instanceof Demolition) this.setTarget(pickTarget(this.structures.buildings));
    if (this.match) this.lineUp(this.match);
    else this.respawn(0);
    this.tape.clear();
    this.tape.on = true;
    this.ending = null;
    this.lastFeat = -9;
    this.feats = 0;
    this.enterPlay();
    this.events.emit('matchStart', { mode });
  }

  private enterPlay(): void {
    this.state = 'playing';
    this.music.setDucked(false);
    this.menu.hide();
    this.input.clear();
    this.input.enabled = true;
    this.input.requestLock();
    this.hud.root.hidden = false;
    this.pauseButton.hidden = false;
    this.syncTouch();
  }

  pause(): void {
    if (this.state !== 'playing') return;
    this.grenades.stow();
    this.state = 'paused';
    this.music.setDucked(true);
    this.leavePlay();
    this.menu.show('pause');
  }

  resume(): void {
    if (this.state !== 'paused') return;
    this.audio.resume();
    this.music.unlock();
    this.enterPlay();
  }

  private quit(): void {
    this.state = 'title';
    this.tape.on = false;
    this.match = null;
    this.setTarget(null);
    this.leavePlay();
    this.bots.clear();
    this.projectiles.clear();
    this.rockets.clear();
    this.pickups.clear();
    this.fires.clear();
    this.structures.reset();
    this.cables.reset();
    this.calm();
    this.destruction.restoreAll();
    this.vehicles.restoreAll();
    this.grenades.clear();
    this.armor.stop();
    this.focus.reset();
    this.zip.reset();
    this.commentator.stop();
    this.hud.root.hidden = true;
    this.menu.show('title');
    this.music.playMenu();
  }

  private leavePlay(): void {
    this.input.enabled = false;
    this.input.clear();
    this.input.releaseLock();
    this.touch.show(false);
    this.pauseButton.hidden = true;
  }

  /** What has to be remembered to show a moment again. */
  private record(): void {
    const { tape, fx, audio } = this;
    this.projectiles.tape = this.rockets.tape = tape;
    tape.tap(fx, 'explosion');
    tape.tap(fx, 'muzzle');
    tape.tap(fx, 'impact');
    tape.tap(fx.gore, 'death');
    tape.tap(fx.gore, 'wound');
    tape.tap(audio, 'explosion');
    tape.tap(audio, 'gun');
    this.structures.onFall = (i, by, bites) => {
      tape.fall(i, by, bites);
      if (i !== this.target || !(this.match instanceof Demolition)) return;
      const b = this.structures.buildings[i]!;
      this.remember({ by, victim: null, model: null, where: new Vector3((b.min[0] + b.max[0]) / 2, 2, (b.min[2] + b.max[2]) / 2), weapon: 'explosion', headshot: false, fall: true, text: `${this.nameOf(by)} brought it down` });
    };
  }

  private nameOf(id: number): string { return id === PLAYER ? 'You' : this.match ? this.match.get(id).name : 'The enemy'; }

  /** One more picture for the tape. */
  private film(): void {
    const { player, tape, weapons } = this;
    tape.shoot({
      cast: new Map(this.bots.cast.map((m) => [m, { data: m.capture(), gun: m.weapon.geometry }])),
      me: { at: player.position.clone(), vel: player.velocity.clone(), yaw: player.yaw, pitch: player.pitch, airborne: player.airborne, alive: player.alive, firing: tape.t - this.firedAt < 0.08, weapon: weapons.current, lines: this.zip.hooks.map((h) => (h.state === 'latched' ? h.anchor.clone() : null)) },
    });
  }

  /** Somebody went down: is it worth showing again? */
  private remember(k: { by: number; victim: number | null; model: BotModel | null; where: Vector3; weapon: KillInfo['weapon']; headshot: boolean; fall?: boolean; text?: string }): void {
    const { tape, player } = this;
    // What happens after the last kill is not the last kill.
    if (k.by === k.victim || !tape.on || this.match?.over) return;
    const mine = k.by === PLAYER;
    const killer = mine ? null : this.bots.modelOf(k.by);
    const from = mine ? player.position : killer?.root.position ?? k.where;
    this.feats = tape.t - this.lastFeat < 2.2 ? this.feats + 1 : 0;
    this.lastFeat = tape.t;
    const how: Play['how'] = k.fall ?? this.crushing ? 'fall' : k.weapon === 'explosion' ? (tape.rocketed(k.by) ? 'rocket' : 'other') : k.weapon === 'melee' ? 'other' : 'shot';
    const what = how === 'fall' ? 'dropped a building on' : how === 'rocket' ? 'rocketed' : 'got';
    const whom = k.victim === PLAYER ? 'you' : this.match && k.victim !== null ? this.match.get(k.victim).name : 'an enemy';
    tape.note({
      by: k.by, killer, victim: k.model, where: k.where.clone(), how, text: k.text ?? `${this.nameOf(k.by)} ${what} ${whom}`,
      score: rate({ how, headshot: k.headshot, distance: from.distanceTo(k.where), airborne: mine && player.airborne, player: mine, streak: this.feats }),
    });
  }

  /** The match is over: first the last kill, or the best one, then the score. */
  private close(title: string): void {
    const { tape } = this;
    const last = tape.last && tape.t - tape.last.t < 5 && this.ending !== null ? tape.last : null;
    const cut = last ? tape.cut(last) : tape.best;
    this.ending = null;
    if (!this.settings.values.replay || !cut || cut.frames.length < 8) { this.finish(title); return; }
    this.show(cut, title, last ? (last.how === 'fall' ? 'FINAL BLOW' : 'FINAL KILL') : 'BEST PLAY');
  }

  private show(cut: Cut, title: string, name: string): void {
    this.tape.on = false;
    this.closing = title;
    this.state = 'replay';
    this.skipped = false;
    this.held = true;
    this.shownAt = performance.now();
    this.player.protect = Infinity;
    this.focus.stop();
    this.armor.stop();
    this.grenades.stow();
    this.input.enabled = false;
    this.input.clear();
    this.touch.show(false);
    this.pauseButton.hidden = true;
    this.hud.root.hidden = true;
    this.pickups.group.visible = false;
    this.zip.reset();
    this.clearField();
    this.replay.start(cut, !!this.match?.rules.teams);
    this.told.title.textContent = name;
    this.told.what.textContent = cut.play.text;
    this.told.skip.textContent = this.input.device === 'touch' ? 'Tap to skip' : this.input.device === 'gamepad' ? 'Press A to skip' : 'Press any key to skip';
    this.card.hidden = false;
    this.engine.cut();
  }

  private playBack(dt: number, sim: number): void {
    const { replay, engine } = this;
    const down = !!navigator.getGamepads?.().some((p) => p?.buttons[0]?.pressed);
    const pad = down && !this.held;
    this.held = down;
    const on = replay.update(dt);
    this.bots.render(sim, 1);
    if (replay.jumped) engine.cut();
    if (on && !this.skipped && !(pad && performance.now() - this.shownAt > 1000)) return;
    replay.stop();
    this.card.hidden = true;
    this.pickups.group.visible = true;
    this.finish(this.closing);
    engine.cut();
  }

  private finish(title: string): void {
    this.tape.on = false;
    this.state = 'results';
    // The fight goes on behind the results, but no longer hurts.
    if (this.match) this.player.protect = Infinity;
    const key = `sabit.best.${this.match ? 'versus.' : ''}${this.mode}`;
    let best = 0;
    try {
      best = Math.max(Number(localStorage.getItem(key)) || 0, this.accolades.score);
      localStorage.setItem(key, String(best));
    } catch {
      best = this.accolades.score;
    }
    this.focus.stop();
    this.armor.stop();
    this.leavePlay();
    this.hud.root.hidden = true;
    const a = this.accolades;
    const summary: RunSummary = {
      mode: this.mode, title, score: a.score, best, kills: a.kills, headshots: a.headshots, bestStreak: a.bestStreak, wave: this.wave, medals: a.medals, match: this.match ?? undefined,
    };
    this.menu.show('results', summary);
  }

  private respawn(index?: number): void {
    const spots = this.district.playerSpawns;
    const s = index !== undefined ? spots[index] : pick(spots);
    if (!s) return;
    this.place(s.position, s.yaw);
  }

  private place(at: Vector3, yaw: number): void {
    this.player.spawn(at, yaw);
    this.engine.cut();
    this.weapons.resetAmmo();
    this.grenades.reset();
    this.armor.reset();
    this.deadFor = 0;
    this.splash.clean();
  }

  private lineUp(m: Match): void {
    if (!this.streets.length) this.streets = this.district.nav.open();
    for (const f of m.fighters) this.enter(m, f.id, m.rules.teams ? this.district.bases?.[this.home(m, f.side)] : undefined);
  }

  /** Which half of the map is a side's own, 0 the south. In a demolition the defenders hold the half with the building, so that both rounds are the same. */
  private home(m: Match, side: number): 0 | 1 {
    if (!(m instanceof Demolition) || !this.goal) return side as 0 | 1;
    const near = this.goal.z >= 0 ? 0 : 1;
    return side === m.attackers ? ((1 - near) as 0 | 1) : near;
  }

  /** The building a demolition is about. */
  private setTarget(i: number | null): void {
    this.target = i;
    const b = i === null ? null : this.structures.buildings[i];
    this.goal = b ? new Vector3((b.min[0] + b.max[0]) / 2, Math.min(b.core.max[1] + 2, 16), (b.min[2] + b.max[2]) / 2) : null;
    this.structures.spared = b ? (k, by) => k === i && this.match instanceof Demolition && (this.match.pause > 0 || this.match.over || this.match.get(by).side !== this.match.attackers) : null;
    this.brief();
    this.supply = 0;
    this.halfGone = false;
  }

  private brief(): void {
    const m = this.match;
    const b = this.target === null ? null : this.structures.buildings[this.target];
    this.bots.mission = b && m instanceof Demolition ? { side: m.attackers, building: this.target as number, min: b.core.min, max: b.core.max, at: (h) => this.structures.at(h) } : null;
  }

  /** Rounds, rockets and callouts of a demolition. */
  private demolish(m: Demolition, dt: number): void {
    const { target, player, commentator, hud } = this;
    if (target === null) return;
    const share = this.structures.gone(target);
    if (share !== this.lastShare) {
      this.lastShare = share;
      m.damage(share);
      if (share >= 0.5 && share < 1 && !this.halfGone) { this.halfGone = true; commentator.cue('demoHalf'); }
    }
    if (m.attackers === 0 && player.alive && m.pause <= 0 && (this.supply += dt) > 8) {
      this.supply = 0;
      this.weapons.addRocket();
    }
    for (const e of m.events.splice(0)) {
      if (e === 'swap') this.swapSides(m);
      else {
        commentator.cue(e === 'felled' ? 'demoFelled' : 'demoHeld');
        hud.announce(e === 'felled' ? 'BUILDING DOWN!' : 'IT STILL STANDS!');
        if (e === 'felled') { this.accolades.award(500); this.audio.matchCue(m.attackers === 0 ? 'tdm_lead_taken' : 'tdm_lead_lost'); }
      }
    }
  }

  /** The map is made whole, everybody goes to the other end, and the others get to try. */
  private swapSides(m: Demolition): void {
    this.clearField();
    this.aquariums.reset();
    this.structures.reset();
    this.cables.reset();
    this.destruction.restoreAll();
    this.vehicles.restoreAll();
    this.lastSpawn.clear();
    this.spawnedAt = undefined;
    this.lastShare = 0;
    this.setTarget(this.target);
    this.lineUp(m);
    this.hud.announce('PROTECT THE BUILDING');
    this.commentator.cue('demoDefend');
    this.audio.horn();
  }

  /** Puts a fighter in the match, away from everybody who wants to shoot them. */
  private enter(m: Match, id: number, base?: Vector3[]): void {
    const f = m.get(id);
    const { physics } = this;
    const eye = (s: { x: number; y: number; z: number }): Vector3 => new Vector3(s.x, s.y + 1.4, s.z);
    const at = pickSpawn(base ? base.filter((s) => ![...this.lastSpawn.values()].some((t) => t.distanceTo(s) < 1)) : this.streets, {
      enemies: this.bots.rivalEyes(f.side),
      seen: (s, e) => physics.lineOfSight(eye(s), e as Vector3),
      avoid: base ? [] : [this.lastSpawn.get(id), this.spawnedAt],
      // The train line or the city wall splits every map: Eagles hold the south, Crocs the north.
      ...(m.rules.teams ? { home: (s) => (this.home(m, f.side) === 0 ? s.z > 14 : s.z < -14) } : {}),
      clear: (s) => (physics.groundBelow(s.x, 2.4, s.z, 4)?.point.y ?? 9) < 0.5,
    });
    this.lastSpawn.set(id, at);
    this.spawnedAt = at;
    f.alive = true;
    f.wait = 0;
    if (f.kind === null) {
      if (!base && this.clock > 0.5) this.audio.matchCue('respawn_in');
      this.place(at, Math.atan2(at.x, at.z));
      this.player.protect = PROTECTION;
      return;
    }
    const team = m.rules.teams ? TEAMS[f.side as 0 | 1] : undefined;
    this.bots.spawn(f.kind, { seat: id, side: f.side, at, ...(team ? { look: team } : {}) });
  }

  // ------------------------------------------------------------------ loops

  private fixedUpdate(dt: number): void {
    if (this.state === 'paused') return;
    if (this.state === 'title') {
      this.physics.step(dt);
      return;
    }
    if (this.state === 'replay') {
      const slow = dt * this.replay.rate;
      this.engine.timeScale = this.replay.rate;
      for (const part of [this.structures, this.cables, this.fires, this.destruction, this.vehicles]) part.fixedUpdate(slow);
      this.physics.step(slow);
      return;
    }
    const world = dt * this.focus.scale;
    const body = dt * this.focus.playerScale;
    this.engine.timeScale = this.focus.scale;
    if (this.state === 'playing') this.weather.update(world);
    this.tape.tick(world);
    this.blow(body);
    if (this.player.alive) {
      this.player.fixedUpdate(body);
      if (this.player.position.y < (this.district.water ?? -Infinity)) this.fishOut();
    }
    this.player.protect = Math.max(0, this.player.protect - dt);
    if (this.player.protect > 0 && Number.isFinite(this.player.protect)) this.wasProtected = true;
    else if (this.wasProtected) {
      this.wasProtected = false;
      if (this.state === 'playing' && this.player.alive) this.audio.matchCue('spawn_shield_off');
    }
    this.weapons.fixedUpdate(body);
    this.projectiles.listener.copy(this.player.eyePosition);
    this.rockets.listener.copy(this.player.eyePosition);
    this.bots.fixedUpdate(world);
    this.projectiles.fixedUpdate(world);
    this.rockets.fixedUpdate(world);
    this.structures.fixedUpdate(world);
    this.cables.fixedUpdate(world);
    this.fires.fixedUpdate(world);
    this.destruction.fixedUpdate(world);
    this.vehicles.fixedUpdate(world);
    this.grenades.fixedUpdate(world);
    this.aquariums.fixedUpdate(world);
    this.physics.step(world);
    if (this.state === 'playing') this.director(world, dt);
  }

  /** Fair weather, dry streets, and the lights on. */
  private calm(): void {
    this.weather.begin([]);
    this.sky(0);
  }

  /** Wind and water on people. */
  private blow(dt: number): void {
    const { weather, player, gust, flood } = this;
    const t = this.clock;
    gust.set(Math.sin(this.heading + Math.sin(t * 0.13) * 0.5), 0, Math.cos(this.heading + Math.sin(t * 0.13) * 0.5)).multiplyScalar(weather.storm * (6 + 3 * Math.sin(t * 0.7) + 2 * Math.sin(t * 1.9)));
    if (player.alive && player.airborne) player.velocity.addScaledVector(gust, 0.42 * dt);
    const level = flood.mesh.visible ? flood.level : -99;
    this.bots.water = level;
    player.wade = player.position.y < level - 0.1 ? 0.72 : 1 - 0.55 * this.drift(player.position);
  }

  /** How much of a hold loose water has on somebody there. */
  private drift(p: Vector3): number {
    const a = this.aquariums;
    return a.flooding ? clamp((a.surge.at(p.x, p.z).depth - Math.max(0, p.y) - 0.1) / 0.9, 0, 1) : 0;
  }

  /** Everybody the water of a burst tank can reach. */
  private swimmers(): Swimmer[] {
    const { player } = this;
    const out: Swimmer[] = [...this.bots.afoot()].map((b) => ({ id: b.seat, side: b.side, pos: b.pos, vel: b.vel, alive: true, safe: b.safe }));
    out.push({ id: PLAYER, side: 0, pos: player.position, vel: player.velocity, alive: player.alive, safe: player.protect > 0 });
    return out;
  }

  /** The water or what came with it hurts somebody. It counts for whoever broke the tank, unless it is one of their own. */
  private drowned(who: Swimmer, amount: number, by: number, weapon: 'shark' | 'flood', at: Vector3, dir: Vector3): void {
    const { player, match } = this;
    if (who.id === PLAYER) {
      this.attacker = { id: match && by !== PLAYER ? by : PLAYER, weapon };
      player.hurt(amount, at.clone().sub(dir), weapon === 'shark' ? 'a great white shark' : 'the flood');
      return;
    }
    const bot = [...this.bots.afoot()].find((b) => b.seat === who.id);
    if (!bot) return;
    const own = match ? by !== who.id && match.friends(by, who.id) : false;
    this.bots.damage(bot.id, amount, { headshot: false, at, dir, weapon, throughCover: false, force: weapon === 'shark' ? 7 : 2, by: own ? who.id : by });
  }

  /** Puts the weather on screen. Costs nothing in fair weather. */
  private sky(dt: number): void {
    const { weather, district, engine, skies, rain, flood } = this;
    const base = district.look;
    const inside = indoors(this.stage.id);
    const [storm, power] = [eased(weather.storm), weather.power];
    const key = `${district.look.id} ${storm.toFixed(3)} ${power}`;
    if (key !== skies.shown) {
      const fair = weather.storm <= 0 && power >= 1;
      if (!fair || skies.shown.length) {
        // The mirror image of the sky follows in a few steps.
        const step = Math.round(storm * 4) + (power < 0.5 ? 10 : 0);
        const bake = step !== skies.baked || fair;
        skies.baked = step;
        const under = storm > 0 ? mixLook(base, skies.storm ??= stormy(base), storm) : base;
        const now = power < 1 ? mixLook(unlit(under, inside), under, power) : under;
        engine.blend(now, bake);
        this.fx.shade(now);
        this.mains.set(power);
        MAINS.value = power;
      }
      skies.shown = key;
      if (!base.polish) this.mats.wetness.value = Math.max(base.wet, weather.storm, Math.min(1, weather.water * 3));
      const falls = Math.max(base.rain ?? 0, storm);
      this.audio.rain = Math.max(falls, base.drumming ?? 0);
      this.fires.rain = falls;
    }
    engine.lightning = weather.flash;
    this.audio.gale = storm;
    rain.mesh.visible = storm > 0.02;
    rain.amount.value = storm;
    rain.lean.value.set(this.gust.x, this.gust.z).multiplyScalar(0.055);
    if (rain.mesh.visible && dt > 0) {
      const eye = engine.camera.position;
      this.roofs.measure(2);
      for (this.litter += dt * 26 * storm; this.litter > 1; this.litter--) if (!this.roofs.over(eye.x, eye.y, eye.z)) this.fx.gale(eye, this.gust, storm);
    }
    flood.set(weather.water > 0 ? eased(weather.water) * DEEP : -1, storm, dt);
    engine.atmosphere.flood.value = flood.mesh.visible ? flood.level : 0;
  }

  private frame(dt: number, alpha: number): void {
    this.input.update(dt);
    const playing = this.state === 'playing';
    const { player, engine, focus } = this;
    if (playing) {
      if (this.input.pressed('pause')) this.pause();
      else this.playerFrame(dt);
    }
    const again = this.state === 'replay';
    const sim = this.state === 'paused' ? 0 : dt * (again ? this.replay.rate : focus.scale);
    this.mats.wind.value += sim * (1 + 1.6 * this.weather.storm);
    this.sky(sim);
    if (again) this.playBack(dt, sim);
    else if (this.state !== 'title') {
      if (playing) focus.update(dt, player.speed, this.zip.attached > 0, player.airborne);
      const zoom = this.weapons.zoom;
      engine.setFov(damp(engine.camera.fov, player.applyCamera(engine.camera, this.state === 'paused' ? 1 : alpha, this.settings.values.fov, zoom), 16, dt));
      for (const sway of [this.weapons.cameraSway, this.armor.cameraSway]) {
        engine.camera.rotation.x += sway.x;
        engine.camera.rotation.y += sway.y;
        engine.camera.rotation.z += sway.z;
      }
      engine.camera.updateMatrixWorld();
      this.launchers.update(playing ? dt : 0, this.weapons.ads);
      if (playing) this.zip.update(dt, player, engine.camera);
      if (playing) this.flight(dt * focus.playerScale);
      if (this.state !== 'paused') {
        if (playing) {
          this.armor.update(dt * focus.playerScale);
          this.grenades.update(dt * focus.playerScale);
        }
        this.weapons.update(playing ? dt : 0.0001, dt * focus.playerScale);
        this.bots.render(sim, alpha);
      }
    } else {
      this.titleCamera(dt);
    }
    const scoped = this.weapons.ads > 0.3 && !!this.weapons.model.lens;
    for (const t of this.district.trims) {
      // Magnification brings far trim back into view, so the scope always gets the full model.
      const near = scoped || t.center.distanceToSquared(engine.camera.position) < TRIM_DISTANCE ** 2;
      for (const m of t.meshes) m.visible = near;
    }
    this.district.update?.(engine.camera.position, scoped, sim);
    this.aquariums.render(sim);
    this.animals?.update(engine.camera.position, sim);
    if (this.fountains) {
      this.fountains.update(sim);
      this.audio.water = this.fountains.near(engine.camera.position);
    }
    if (!again) this.projectiles.render(sim);
    this.rockets.render();
    this.structures.render();
    this.destruction.render(alpha);
    this.grenades.render();
    this.fx.lookFrom(engine.camera.position);
    this.fires.show(this.fx.flames, sim);
    this.fx.update(sim, engine.atmosphere);
    if (playing) this.pickups.update(dt, player.position, (k) => this.wants(k), (k, at) => this.collect(k, at));

    engine.viewVisible = this.state !== 'title' && this.state !== 'results' && !again && player.alive;
    if (this.tape.due && playing) this.film();
    if (this.state !== 'paused') this.splash.update(dt * focus.playerScale, Math.max(this.district.look.rain ? 1 : 0, this.weather.storm));
    engine.splash.set((this.state === 'playing' || this.state === 'paused') && player.alive ? this.splash.view : 0, this.splash.age, this.splash.seed);
    this.hurtFx = Math.max(0, this.hurtFx - dt * 1.6);
    if (this.state !== 'paused') this.dazzle = Math.max(0, this.dazzle - dt / 2.4);
    const live = this.state === 'playing' || this.state === 'paused';
    engine.fx.focus = live ? focus.depth : 0;
    engine.fx.damage = live ? (player.alive ? this.hurtFx : 0.8) : 0;
    engine.fx.white = this.state === 'playing' && player.alive ? 0.94 * smoothstep(0, 0.62, this.dazzle) : 0;
    engine.fx.soften = live && player.alive ? Math.max(this.weapons.attention, this.armor.attention) : 0;
    engine.fx.danger = live && player.alive ? clamp((32 - player.health) / 32, 0, 1) : 0;
    engine.fx.speed = damp(engine.fx.speed, live ? clamp((player.speed - 17) / 26, 0, 1) : 0, 6, dt);

    this.commentator.update();
    this.audio.update(dt, {
      ear: engine.camera.position, yaw: this.state === 'title' ? 0 : player.yaw, speed: player.speed, cables: this.zip.attached, airborne: player.airborne,
      focusDepth: live ? focus.depth : 0, health: player.alive ? player.health : 0, playing,
    });
    if (playing) {
      this.versusHud(dt);
      this.hud.setLockHint(this.input.device === 'kbm' && !this.input.locked && this.input.canLock);
      this.hud.update(dt, {
        camera: engine.camera, player, weapons: this.weapons, grenades: this.grenades, armor: this.armor, zip: this.zip, focus, threats: this.bots.threats(), score: this.accolades.score, kills: this.accolades.kills,
        focusKey: { kbm: '[F]', gamepad: 'D-pad up', touch: '' }[this.input.device],
        armorKey: { kbm: '[Z]', gamepad: 'hold Y', touch: '' }[this.input.device], fps: engine.fps,
      });
    }
  }

  private playerFrame(dt: number): void {
    const { input, player, weapons } = this;
    input.aimScale = weapons.aimScale;
    input.aimFriction = input.device === 'kbm' ? 0 : damp(input.aimFriction, this.bots.aimProximity(player.eyePosition, player.forward()), 14, dt);
    if (input.device !== 'kbm' && this.settings.handheld && player.alive) this.helpAim(dt);
    player.update(dt);
    if (!player.alive) return;
    if (input.pressed('focus')) {
      if (this.focus.toggle()) this.input.rumble(0.3, 0.6, 140);
      else this.audio.dryFire();
    }
    if (input.pressed('taunt')) this.taunt();
  }

  /** Auto aim and auto fire, for thumbs on glass. */
  private helpAim(dt: number): void {
    const { input, player, weapons } = this;
    const { autoAim, autoFire } = this.settings.values;
    if (!autoAim && !autoFire) return;
    const from = player.eyePosition;
    const dir = player.forward();
    const busy = weapons.ads > 0.5 || input.held('fire');
    const t = this.bots.aimTarget(from, dir, (busy ? 0.2 : 0.13) * weapons.aimScale, weapons.current === 'summit' ? 160 : 80);
    if (!t) return;
    if (autoAim) {
      const to = t.at.clone().sub(from);
      const yaw = Math.atan2(-to.x, -to.z) - Math.atan2(-dir.x, -dir.z);
      const pitch = Math.asin(clamp(to.y / t.distance, -1, 1)) - Math.asin(clamp(dir.y, -1, 1));
      // A thumb that swings away wins: the pull lets go while the view is being turned fast.
      const turning = Math.hypot(input.lookYaw, input.lookPitch) / Math.max(dt, 0.001);
      const pull = (1 - Math.exp(-(busy ? 11 : 4.5) * dt)) / (1 + turning * 0.8);
      input.lookYaw += Math.atan2(Math.sin(yaw), Math.cos(yaw)) * pull;
      input.lookPitch += pitch * pull;
    }
    if (!autoFire || !weapons.ready || weapons.unsafeAt(t.distance) || (player.protect > 0 && Number.isFinite(player.protect))) return;
    // On the body, and near enough that the gun's scatter would not waste the round.
    const miss = Math.tan(t.off) * t.distance;
    if (miss < 0.42 && weapons.spread * t.distance < 0.9) input.autoFire = weapons.fireMode === 'auto' ? 'hold' : 'tap';
  }

  private titleCamera(dt: number): void {
    this.titleTime += dt;
    const c = this.engine.camera;
    const path = this.district.flyover;
    const u = (this.titleTime / 95) % 1;
    path.getPointAt(u, c.position);
    const ahead = path.getPointAt((u + 0.045) % 1);
    ahead.y -= 4.5;
    c.up.set(0, 1, 0);
    c.lookAt(ahead);
    this.engine.setFov(66);
  }

  // ------------------------------------------------------------------ modes

  private director(world: number, real: number): void {
    this.clock += real;
    const { player } = this;
    if (!player.alive) {
      this.deadFor += real;
      if (!this.match && this.deadFor > RESPAWN) {
        if (this.mode === 'survival') this.close('END OF THE LINE');
        else this.respawn();
      }
      if (this.state !== 'playing') return;
    }
    if (this.match) this.versus(this.match, world, real);
    else if (this.mode === 'survival') this.survival(world);
    else this.scoreAttack(world, real);
  }

  private survival(dt: number): void {
    const remaining = this.spawnQueue.length + this.bots.count;
    if (this.intermission > 0) {
      this.intermission -= dt;
      this.hud.setObjective(this.wave === 0 ? 'Get ready' : `Wave ${this.wave} clear`, `Next wave in ${Math.max(1, Math.ceil(this.intermission))}`);
      if (this.intermission <= 0 && this.player.alive) this.nextWave();
      return;
    }
    this.hud.setObjective(`Wave ${this.wave}`, `${remaining} ${remaining === 1 ? 'enemy' : 'enemies'} left`);
    if (remaining === 0) {
      this.intermission = INTERMISSION;
      this.accolades.award(250 * this.wave);
      this.weapons.addAmmo();
      this.grenades.refill();
      this.player.heal(35);
      this.events.emit('waveClear', { wave: this.wave });
      return;
    }
    this.spawnTimer -= dt;
    if (this.spawnQueue.length && this.spawnTimer <= 0 && this.bots.count < Math.min(11, 4 + this.wave)) {
      this.bots.spawn(this.spawnQueue.shift() as BotKind);
      this.spawnTimer = rand(0.5, 1.3);
    }
  }

  private nextWave(): void {
    this.wave++;
    const w = this.wave;
    this.bots.difficulty = w - 1;
    const queue: BotKind[] = [];
    const push = (k: BotKind, n: number): void => { for (let i = 0; i < n; i++) queue.push(k); };
    push('enforcer', 4 + Math.floor(w * 1.6));
    push('marksman', Math.min(6, Math.ceil(w * 0.7)));
    push('raider', Math.min(8, w - 1));
    for (let i = queue.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [queue[i], queue[j]] = [queue[j] as BotKind, queue[i] as BotKind];
    }
    this.spawnQueue = queue;
    this.spawnTimer = 0;
    this.events.emit('waveStart', { wave: w });
  }

  /** Launchers are rare, and the first waves come without. */
  private rocketeers(side: number): number {
    if (this.match instanceof Demolition) return side === this.match.attackers ? 2 : 1;
    if (this.match) return +(this.match.rules.teams || side % 3 === 0);
    if (this.mode === 'survival') return this.wave < 3 ? 0 : this.wave < 7 ? 1 : 2;
    return this.clock > 45 ? 1 : 0;
  }

  private versus(m: Match, world: number, real: number): void {
    if (m instanceof Demolition) this.demolish(m, real);
    const { due, cues } = m.tick(real, world);
    this.call(cues);
    this.quiet += real;
    if (!m.over && this.quiet > 40) {
      this.quiet = 0;
      this.commentator.cue('comeOn');
    }
    const sec = Math.ceil(m.timeLeft);
    if (!m.over && sec <= 10 && sec > 0 && sec !== this.lastCountdownSec) {
      if (sec === 10) this.commentator.cue('tenSeconds');
      this.lastCountdownSec = sec;
      this.audio.matchCue('tdm_countdown_tick');
    }
    if (m.over && this.ending !== null) {
      // The world runs on a moment, or the last kill would have no end.
      this.ending -= world;
      if (this.ending <= 0) this.close(m.winner === null ? 'DRAW' : m.winner === 0 ? 'VICTORY' : 'DEFEAT');
      return;
    }
    if (m.over) {
      const won = m.winner === 0;
      if (m.winner !== null) this.audio.matchCue(won ? 'tdm_win' : 'tdm_lose');
      this.commentator.cue(m.winner === null ? 'over' : won ? 'victory' : 'defeat');
      const { last, t } = this.tape;
      const final = this.settings.values.replay && last && t - last.t < 0.2 ? last : null;
      if (final) this.ending = SPAN[final.how][1];
      else this.close(m.winner === null ? 'DRAW' : won ? 'VICTORY' : 'DEFEAT');
      return;
    }
    // One at a time, so nobody lands on a spot chosen in the same moment.
    const [next] = due;
    if (next !== undefined) this.enter(m, next);
  }

  private call(cues: Cue[]): void {
    const { hud, commentator, audio } = this;
    for (const c of cues) commentator.cue(c);
    if (cues.includes('leadTaken')) audio.matchCue('tdm_lead_taken');
    else if (cues.includes('leadLost')) audio.matchCue('tdm_lead_lost');
    if (cues.includes('suddenDeath')) {
      audio.matchCue('tdm_sudden_death');
      hud.announce('NEXT KILL WINS');
    } else if (cues.includes('lastMinute')) {
      audio.matchCue('tdm_last_minute');
      hud.announce('LAST MINUTE');
    }
  }

  private versusHud(dt: number): void {
    const m = this.match;
    const { input, player } = this;
    this.boardFor -= dt;
    if (m && input.device === 'gamepad' && input.pressed('scores')) this.boardFor = this.boardFor > 0 ? 0 : BOARD_SECONDS;
    const showBoard = this.boardFor > 0 || (input.device !== 'gamepad' && input.held('scores'));
    if (m && showBoard && !this.boardOpen) this.audio.matchCue('scoreboard_open');
    this.boardOpen = !!m && showBoard;
    const note = !m ? '' : !player.alive ? `Back in ${Math.max(1, Math.ceil(m.you.wait))}` : player.protect > 0 ? 'Protected' : m instanceof Demolition ? (m.pause > 0 ? `Sides swap in ${Math.ceil(m.pause)}` : m.attackers === 0 ? 'Bring it down' : 'Protect it') : m.sudden ? 'Next kill wins' : `First to ${m.rules.target}`;
    if (m instanceof Demolition && this.target !== null) this.hud.mark(m.pause > 0 ? null : this.goal, `${m.attackers === 0 ? 'Bring it down' : 'Protect'}: ${100 - Math.floor(this.structures.gone(this.target) * 100)}%`, m.attackers !== 0);
    else this.hud.mark(null);
    this.hud.match(m, note, showBoard);
  }

  /** Scores a death in a deathmatch and tells everybody. */
  private down(by: number, victim: number, weapon: KillInfo['weapon'], headshot: boolean): void {
    const m = this.match;
    if (!m || m.over) return;
    const { assists, cues: news } = m.kill(by, victim);
    const cues: Cue[] = news;
    if (m.rules.teams) {
      if (by !== PLAYER && victim !== PLAYER && m.get(by).side === 0 && !m.friends(by, victim)) this.audio.matchCue('tdm_kill_team');
      else if (victim !== PLAYER && m.get(victim).side === 0) this.audio.matchCue('tdm_lost_mate');
    }
    this.hud.versusFeed(m, by, this.how(weapon, headshot), victim);
    this.quiet = 0;
    if (victim === PLAYER) this.nemesis = by === PLAYER ? null : by;
    else if (by === PLAYER && victim === this.nemesis) {
      this.nemesis = null;
      cues.push('revenge');
    }
    if (m instanceof Demolition) {
      if (assists.includes(PLAYER)) this.assisted();
      this.call(cues);
      return;
    }
    const lead = (m.scores[0] as number) - (m.scores[m.rivalSide()] as number);
    this.behind = Math.max(this.behind, -lead);
    if (lead >= 0 && this.behind >= 10) cues.push('comeback');
    if (lead >= 0) this.behind = 0;
    if (!this.halved && Math.max(...m.scores) * 2 >= m.rules.target) {
      this.halved = true;
      cues.push('halfway');
    }
    if (assists.includes(PLAYER)) this.assisted();
    this.call(cues);
  }

  private assisted(): void {
    this.accolades.award(ASSIST_POINTS);
    this.hud.points(ASSIST_POINTS, ['Assist']);
  }

  private botDown(d: Down): void {
    const m = this.match;
    if (!m || m.over) return;
    this.down(d.by, d.victim, d.weapon, d.headshot);
    // The player's own kills drop their loot in onKill.
    if (d.by !== PLAYER) this.release(d.position);
    else if (d.target >= 0 && m.friends(PLAYER, d.target) && this.bots.healthOf(d.target) < 0.5) this.commentator.cue('savedMate');
  }

  private how(weapon: KillInfo['weapon'], headshot: boolean): string {
    return weapon === 'melee' ? 'struck down' : weapon === 'shark' ? 'fed to a great white' : weapon === 'flood' ? 'washed away' : weapon === 'explosion' ? 'blew up' : `${WEAPONS[weapon].name}${headshot ? ', headshot' : ''}`;
  }

  private scoreAttack(world: number, real: number): void {
    this.timeLeft -= real;
    const t = Math.max(0, Math.ceil(this.timeLeft));
    this.hud.setObjective(`${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`, 'Score Attack');
    if (this.timeLeft <= 0) {
      this.commentator.cue('over');
      this.close('FINAL SCORE');
      return;
    }
    this.bots.difficulty = 3 + (this.clock / MATCH_SECONDS) * 5;
    this.spawnTimer -= world;
    if (this.spawnTimer <= 0 && this.bots.count < 9) {
      const b = this.bots;
      b.spawn(b.countOf('marksman') < 2 ? 'marksman' : b.countOf('raider') < 3 && Math.random() < 0.5 ? 'raider' : 'enforcer');
      this.spawnTimer = b.count < 6 ? 0.35 : rand(1, 2.2);
    }
  }

  // ------------------------------------------------------------------ actions

  private taunt(): void {
    if (this.clock - this.lastTaunt < 2.2) return;
    this.lastTaunt = this.clock;
    const line = this.commentator.playerTaunt();
    this.weapons.playFlourish();
    // Style pays: taunt in the air or straight after a kill.
    if (this.player.airborne || this.clock - this.lastKill < 3) this.focus.gain(10);
    this.events.emit('taunt', { line });
  }

  private melee(): void {
    const { player } = this;
    player.protect = 0;
    const dir = player.forward();
    const speed = player.speed;
    // Sweep a longer window at speed so a fly-by strike connects.
    const hit = this.bots.inCone(player.eyePosition, dir, MELEE_RANGE + speed * 0.05, 0.45);
    this.audio.melee(!!hit);
    if (hit) {
      const fast = clamp((speed - 8) / 30, 0, 1);
      const damage = 65 + fast * 190;
      this.fx.gore.wound(hit.position, dir, damage, fast > 0.3);
      this.stain(hit.position, MELEE_RANGE + 1, 0.55);
      this.bots.damage(hit.id, damage, { headshot: false, at: hit.position, dir, weapon: 'melee', throughCover: false, force: 7 + speed * 0.4 });
      this.input.rumble(0.9, 0.5, 130);
      player.addShake(0.25);
      return;
    }
    const wall = this.physics.raycast(player.eyePosition, dir, MELEE_RANGE, 3);
    if (!wall) return;
    if (wall.tag.type === 'prop') this.destruction.damage(wall.tag.propId, 60 + speed * 6, dir.clone().multiplyScalar(6 + speed * 0.4), wall.point);
    if (wall.tag.type === 'vehicle') this.vehicles.damage(wall.tag.vehicleId, 25 + speed * 2);
    if (wall.tag.type !== 'bot' && wall.tag.type !== 'player') this.fx.impact(wall.point, wall.normal, wall.tag.surface);
  }

  private wants(kind: PickupKind): boolean {
    const { player } = this;
    if (!player.alive) return false;
    if (kind === 'health') return player.health < MAX_HEALTH;
    if (kind === 'mega') return player.health < OVERHEAL;
    if (kind === 'armor') return this.armor.room > 0;
    if (kind === 'ammo') return this.weapons.needsAmmo;
    return this.grenades.room(kind) > 0;
  }

  private collect(kind: PickupKind, at: Vector3): void {
    const { player, audio, hud } = this;
    if (isGrenade(kind)) {
      this.grenades.add(kind);
      audio.grenadePickup();
      hud.killFeed(`${GRENADES[kind].name} grenade`, 'picked up');
    } else if (kind === 'ammo') {
      audio.ammo(this.weapons.addAmmo());
      hud.killFeed('Ammo', 'picked up');
    } else if (kind === 'armor') {
      this.armor.add();
      audio.armor();
      hud.killFeed('Armor plate', `picked up, ${this.armor.plates} of ${MAX_PLATES}`);
    } else {
      if (kind === 'mega') player.heal(100, OVERHEAL);
      else player.heal(35);
      audio.healthSurge(kind === 'mega');
      hud.killFeed('Health', kind === 'mega' ? '+100' : '+35');
    }
    this.fx.pickupBurst(at, PICKUP_COLOR[kind]);
    this.events.emit('pickup', { kind });
  }

  /** Every enemy leaves something, more often what the player is short of. */
  private loot(): PickupKind {
    const { player, grenades } = this;
    if (Math.random() < 0.06) return 'mega';
    const low = this.weapons.slot.reserve < this.weapons.slot.def.magazine * 2;
    const protection = player.armor + this.armor.plates * ARMOR_PER_PLATE;
    const kinds = GRENADE_KINDS.filter((k) => grenades.room(k) > 0);
    const none = GRENADE_KINDS.every((k) => grenades.count[k] <= 0);
    const table: [PickupKind, number][] = [
      ['health', player.health < 45 ? 5 : player.health < MAX_HEALTH ? 2.5 : 1],
      ['armor', protection < 50 ? 3 : this.armor.room > 0 ? 2 : 0.5],
      ['ammo', low ? 5 : this.weapons.needsAmmo ? 3 : 1],
      [pick(kinds.length ? kinds : GRENADE_KINDS), none ? 3.5 : kinds.length ? 2 : 0.5],
    ];
    let roll = Math.random() * table.reduce((n, [, w]) => n + w, 0);
    for (const [k, w] of table) if ((roll -= w) < 0) return k;
    return 'ammo';
  }

  /** What flying on the lines leaves in the air: gas behind the hips and the rush of wind ahead. */
  private flight(dt: number): void {
    const { player, fx } = this;
    if (player.grounded || !player.alive) return;
    const v = player.velocity;
    const speed = player.speed;
    if (speed > 18) fx.rush(player.eyePosition, v, dt * Math.min(70, (speed - 18) * 3.5));
    if (this.zip.attached === 0 || player.moveY <= -0.5 || speed < 4) return;
    const back = v.clone().multiplyScalar(-1 / speed);
    let n = dt * (player.tug > 0.15 ? 110 : 55);
    n = Math.floor(n) + (Math.random() < n % 1 ? 1 : 0);
    const right = new Vector3(Math.cos(player.yaw), 0, -Math.sin(player.yaw));
    // Behind the back, so it is seen on looking round and never fogs the view.
    while (n-- > 0) fx.gas(player.position.clone().setY(player.position.y + 0.95).addScaledVector(back, 0.7 + Math.random() * speed * dt).addScaledVector(right, rand(-0.2, 0.2)), back, player.tug > 0.15 ? 1.6 : 1);
  }

  private onKill(k: KillInfo): void {
    const { player, focus } = this;
    this.lastKill = this.clock;
    const zipping = this.zip.attached > 0;
    const s = this.accolades.kill({ ...k, speed: player.speed, zipping, airborne: player.airborne, bulletTime: focus.active }, this.clock);
    focus.gain(player.airborne ? 20 : 7);
    if (k.headshot) focus.gain(13);
    if (focus.active) focus.streak++;
    this.hud.points(s.points, s.notes);
    const how = k.weapon === 'explosion' ? 'blown up' : this.how(k.weapon, k.headshot);
    if (!this.match) this.hud.killFeed(BOT_NAMES[k.kind], how);
    this.audio.killChing(k.headshot);

    // One callout per kill, most impressive first.
    const c = this.commentator;
    const { slot } = this.weapons;
    if (k.weapon === 'explosion') this.blastKills++;
    if (s.firstBlood) c.cue('firstBlood');
    else if (this.accolades.streak === 12) c.cue('legend');
    else if (this.accolades.streak === 8) c.cue('untouched');
    else if (s.chain >= 4) c.cue('multi');
    else if (focus.active && focus.streak === 3) c.cue('focusStreak');
    else if (s.chain === 3) c.cue('triple');
    else if (s.streaker) c.cue('streak');
    else if (s.aerial) c.cue('aerial');
    else if (k.weapon === slot.def.id && slot.ammo === 0) c.cue('lastBullet');
    else if (k.weapon !== 'explosion' && k.weapon !== 'melee' && k.position.distanceTo(player.position) > 60) c.cue('longshot');
    else if (s.chain === 2 && k.weapon !== 'explosion') c.cue('double');
    else if (k.weapon === 'melee' && Math.random() < 0.8) c.cue('melee');
    else if (k.headshot && Math.random() < 0.6) c.cue('headshot');
    else if (s.demolition && Math.random() < 0.7) c.cue('demolition');
    else if (s.time && Math.random() < 0.6) c.cue('time');

    this.release(k.position);
  }

  /** Falling in the water, or out of the trees, costs some health, never the last of it, and puts the player back on the nearest street. */
  private fishOut(): void {
    const { player, audio, physics } = this;
    const from = player.position.clone();
    const shore = this.ashore(from);
    if (!shore) return;
    const { drop } = this.district;
    if (!drop) { audio.splash(from); this.splash.clean(); }
    player.move(shore);
    this.engine.cut();
    this.input.rumble(0.7, 0.6, 220);
    player.hurt(Math.min(WATER_DAMAGE, Math.max(0, player.health - 1)), from, drop ? 'the fall' : 'the water');
    this.hud.announce(drop ? 'BACK ON THE DECK' : 'OUT OF THE WATER');
    this.commentator.cue(drop ? 'fell' : 'swim');
    player.position.y = Math.max(player.position.y, physics.groundBelow(shore.x, 2.4, shore.z, 4)?.point.y ?? 0);
  }

  private ashore(p: Vector3): Vector3 | null {
    const s = this.district.nav.nearest(p.x, p.z);
    return s && s.setY((this.physics.groundBelow(s.x, 2.4, s.z, 4)?.point.y ?? 0) + 0.1);
  }

  private release(at: Vector3): void {
    // Nobody could fetch it out of the water.
    const { water } = this.district;
    const lost = water !== undefined && (this.physics.groundBelow(at.x, at.y, at.z, 80)?.point.y ?? 0) < water;
    if (lost) at = this.ashore(at)?.setY(Math.max(1, at.y)) ?? at;
    const kind = this.pickups.drop(this.loot(), at);
    this.audio.lootRelease(isGrenade(kind) ? 'grenades' : kind === 'armor' || kind === 'ammo' ? kind : null, at);
  }

  // ------------------------------------------------------------------ wiring

  private wire(): void {
    const { events, audio, hud, fx, input, player, commentator } = this;

    events.on('weaponFired', ({ weapon }) => { audio.gun(weapon, null); this.animals?.alarm(this.player.position, 26); player.protect = 0; this.firedAt = this.tape.t; });
    events.on('botDamaged', ({ position, amount, headshot, killed }) => {
      hud.damageNumber(position, amount, headshot);
      hud.hitMarker(headshot, killed);
      if (!killed) audio.hitMarker(headshot);
    });
    events.on('botKilled', (k) => this.onKill(k));
    events.on('playerDamaged', ({ amount, from }) => {
      hud.hurt(from);
      this.hurtFx = clamp(this.hurtFx + amount / 40, 0.25, 1);
      audio.hurt(amount);
      input.rumble(clamp(amount / 35, 0.35, 1), 0.4, 160);
    });
    events.on('armorHit', ({ amount, broken }) => {
      audio.armorHit(amount, broken);
      if (!broken && player.armor > 0 && player.armor <= 25) audio.armorLow();
    });
    events.on('lowHealth', () => commentator.cue('low'));
    events.on('playerDied', ({ killer }) => {
      this.killer = killer;
      const run = this.accolades.streak;
      this.accolades.death();
      this.focus.stop();
      hud.announce('DOWN!');
      this.remember({ by: this.attacker.id, victim: PLAYER, model: null, where: player.chest, weapon: this.attacker.weapon, headshot: false });
      if (this.match) this.down(this.attacker.id, PLAYER, this.attacker.weapon, false);
      else hud.killFeed('You', `taken out by ${this.killer}`);
      commentator.cue(run >= 5 ? 'ended' : 'died');
      events.emit('botAlert', { reason: 'kill', kind: 'enforcer', position: player.position.clone() });
    });
    events.on('hookLatched', ({ position, surface }) => {
      audio.hookLatch(position, surface);
      const back = player.eyePosition.sub(position).normalize();
      fx.impact(position, back, surface, surface === 'metal' ? 1.2 : 0.9);
      fx.impact(position, back, 'metal', 0.4);
      input.rumble(0.55, 0.9, 90);
    });
    events.on('focus', ({ active }) => audio.focus(active));
    events.on('medal', (m) => { hud.medal(m); audio.medal(); });
    events.on('propBroken', ({ position, surface, explosive }) => {
      if (explosive) return;
      audio.shatter(surface, position);
      fx.crumble(position, surface);
    });
    events.on('matchStart', ({ mode }) => {
      hud.announce(mode === 'demolition' ? 'BRING IT DOWN!' : mode === 'teams' ? `${TEAMS[0].name} vs ${TEAMS[1].name}`.toUpperCase() : mode === 'deathmatch' ? 'FREE FOR ALL' : 'GAME ON!');
      audio.horn();
      if (this.stage.id !== FIXED) commentator.stageCue(this.stage.id);
      commentator.cue(mode === 'demolition' ? 'demoAttack' : mode === 'teams' ? 'tdmStart' : mode === 'deathmatch' ? 'dmStart' : 'matchStart');
    });
    events.on('waveStart', ({ wave }) => { hud.announce(`WAVE ${wave}`); if (wave > 1) commentator.cue('waveStart'); });
    events.on('waveClear', ({ wave }) => { hud.announce(`WAVE ${wave} CLEAR`); commentator.cue('waveClear'); });
    commentator.onSubtitle = (l) => hud.say(l);

    this.projectiles.onBotHit = (h, id, head) => {
      const dir = h.hit.point.clone().sub(h.shot.origin).normalize();
      fx.gore.wound(h.hit.point, dir, h.damage, head);
      const { owner } = h.shot;
      if (owner === PLAYER) this.stain(h.hit.point, 3, head ? 0.32 : 0.2);
      this.bots.damage(id, owner < 0 ? h.damage : h.damage * BOT_ON_BOT, { by: owner, headshot: head, at: h.hit.point, dir, weapon: h.shot.weapon, throughCover: h.throughCover, force: h.shot.impulse * 0.55 });
    };
    this.projectiles.onPlayerHit = (h) => {
      const kind: BotKind = h.shot.weapon === 'summit' ? 'marksman' : h.shot.color === '#5fe6ff' ? 'raider' : 'enforcer';
      this.attacker = { id: h.shot.owner, weapon: h.shot.weapon };
      player.hurt(h.damage, h.shot.origin, this.match ? this.match.get(h.shot.owner).name : `a ${BOT_NAMES[kind]}`);
      if (player.alive && Math.random() < 0.3) events.emit('botAlert', { reason: 'hit', kind, position: h.shot.origin });
    };
    const tanks = this.aquariums;
    tanks.swimmers = () => this.swimmers();
    this.bots.current = (p) => this.drift(p);
    this.projectiles.special = (hit, dir, damage) => tanks.shot(hit, dir, damage);
    tanks.onLeak = (at) => audio.leak(at);
    tanks.onDrip = (at) => audio.drip(at);
    tanks.onSnap = (at) => audio.jaws(at, false);
    tanks.onSharkHit = (at, dir) => fx.gore.wound(at, dir, 40, false);
    tanks.onBatter = (who, amount, by) => this.drowned(who, amount, by, 'flood', who.pos.clone().setY(who.pos.y + 1), who.vel.clone().setY(0.2).normalize());
    tanks.onBite = (who, at, dir, by) => {
      audio.jaws(at, true);
      for (let i = 0; i < 3; i++) fx.gore.wound(at, dir.clone().add(new Vector3(Math.random() - 0.5, Math.random() * 0.6, Math.random() - 0.5)).normalize(), 130, false);
      if (player.position.distanceTo(at) < 12) player.addShake(0.35);
      this.drowned(who, 999, by, 'shark', at, dir);
    };
    tanks.onBurst = (at, volume, _by, sharks) => {
      audio.tankBurst(at, volume);
      const far = player.position.distanceTo(at);
      if (far < 60) player.addShake(clamp((volume / 1500) * (1 - far / 60) + 0.1, 0, 0.7));
      if (sharks) { hud.announce('SHARKS ON THE LOOSE!'); commentator.cue('sharks'); }
      else if (far < 40) { hud.announce('TANK BURST!'); commentator.cue('tankBurst'); }
    };
    this.projectiles.onWhiz = (at) => audio.whiz(at);
    this.projectiles.onSurface = (h) => {
      const tag = h.hit.tag;
      const surf = tag.type === 'vehicle' ? 'metal' : (tag.type === 'static' || tag.type === 'prop') ? tag.surface : null;
      if (!surf) return;
      const dir = h.hit.point.clone().sub(h.shot.origin).normalize();
      audio.impact(h.hit.point, surf);
      const grazing = Math.abs(dir.dot(h.hit.normal)) < 0.72;
      if (grazing || Math.random() < 0.38) audio.ricochet(h.hit.point, surf);
    };
    this.projectiles.onVehicleHit = (h, id, amount) => {
      // Crossfire chips at vehicles, but it is mostly the player who gets to blow them up.
      this.vehicles.damage(id, h.shot.owner < 0 ? amount : amount * 0.3, h.shot.owner);
    };
    this.bots.onDown = (d) => {
      this.remember({ by: d.by, victim: d.victim, model: d.model, where: d.position, weapon: d.weapon, headshot: d.headshot });
      this.botDown(d);
    };
    this.bots.onHurt = (by, victim, amount) => this.match?.hurt(by, victim, amount);
    this.destruction.onExplosion = ({ position, radius, damage, by }) => {
      this.vehicles.blast(position, radius, damage, by);
      this.shock('lpg', position, radius, damage, 'an exploding LPG tank', by);
    };
    this.vehicles.onExplosion = (e) => {
      const { position, radius, damage, kind, name, by } = e;
      this.destruction.blast(position, radius, damage * 1.5, by);
      this.vehicles.blast(position, radius, damage, by);
      this.shock(kind, position, radius, damage, `an exploding ${name}`, by, e);
    };
    this.vehicles.onFire = (at, size, heat) => fx.burn(at, size, heat);
    this.bots.hidden = (a, b) => this.grenades.blocks(a, b);
    this.armor.onCue = (cue) => {
      audio.armorCue(cue);
      if (cue === 'home') { input.rumble(0.7, 0.4, 110); player.addShake(0.12); }
      if (cue === 'pat') input.rumble(0.25, 0.2, 50);
    };
    this.grenades.onCue = (cue) => { audio.grenade(cue); if (cue === 'throw') player.protect = 0; if (cue === 'throw') input.rumble(0.35, 0.3, 90); };
    this.grenades.onBounce = (kind, at, speed) => { audio.grenadeBounce(kind, at, speed); if (kind === 'sabog') this.bots.alarm(at, 6); };
    this.grenades.onBurst = (kind, at) => {
      const g = GRENADES[kind];
      if (kind === 'sabog') {
        this.destruction.blast(at, g.radius, g.damage * 1.5);
        this.vehicles.blast(at, g.radius, g.damage);
        this.shock('grenade', at, g.radius, g.damage, 'your own Sabog', PLAYER);
      } else if (kind === 'usok') audio.smoke(at, 9);
      else this.flashbang(at, g.radius);
    };
    this.rockets.sideOf = (id) => this.projectiles.sideOf(id);
    this.rockets.onFlyby = (at) => { audio.rocketFlyby(at); player.addShake(0.16); };
    this.bots.rocketeers = (side) => this.rocketeers(side);
    this.bots.dangers = () => this.structures.dangers;
    this.bots.peepholes = (near, reach) => this.structures.peepholes(near, reach);
    this.bots.onRocketAim = (at, mine) => {
      if (!mine) return;
      hud.announce('RPG!');
      audio.laserLock(at);
    };
    this.bots.onRocket = (from, muzzle, rear, dir, seat, side, pace) => {
      this.rockets.fire(from, muzzle, dir, seat, side, pace);
      fx.rocketLaunch(muzzle, rear, dir, new Vector3());
    };
    this.rockets.onLight = (at) => audio.rocketFlight(at);
    this.rockets.onBurst = (at, by, hit) => {
      // First of all, so the chunks fly with the blast.
      const wet = this.aquariums.rocket(at, hit ?? null, by);
      this.animals?.alarm(at, 60);
      if (!wet && hit) this.breach(hit, by);
      this.cables.snap(at, 4);
      if (hit) this.fires.clearAround(hit.point, 1.8);
      if (!wet) this.fires.start(at, Math.random() < 0.6 ? 2 : 1, 5, by);
      this.destruction.blast(at, ROCKET.radius, ROCKET.damage * 1.5, by);
      this.vehicles.blast(at, ROCKET.radius, ROCKET.damage, by);
      this.shock('rocket', at, ROCKET.radius, ROCKET.damage, by === PLAYER ? 'your own rocket' : this.match ? `${this.match.get(by).name}'s rocket` : `a ${BOT_NAMES.enforcer}'s rocket`, by);
    };
    this.structures.onShed = (min, max, by) => {
      const inside = (p: Vector3): boolean => [p.x, p.y, p.z].every((v, k) => v > (min[k] as number) - 0.4 && v < (max[k] as number) + 0.4);
      this.engine.lamps.putOut((l) => inside(new Vector3(l.x, l.y, l.z)));
      // Whoever stood on it goes down with it.
      this.bots.bury(inside, by);
      for (const p of this.district.perches) if (inside(p)) { this.moved.push([p, p.y]); p.y = LOST; }
      this.fires.clearBox(min, max);
      this.cables.drop(min, max);
    };
    this.structures.onLand = (min, max, by) => {
      const top = (this.physics.groundBelow(((min[0] as number) + (max[0] as number)) / 2, (min[1] as number) - 0.1, ((min[2] as number) + (max[2] as number)) / 2, 60)?.point.y ?? 0) + 1.6;
      const under = (p: Vector3): boolean => p.x > (min[0] as number) - 0.3 && p.x < (max[0] as number) + 0.3 && p.z > (min[2] as number) - 0.3 && p.z < (max[2] as number) + 0.3 && p.y < top && p.y > top - 3;
      this.bots.bury(under, by);
      const middle = new Vector3(((min[0] as number) + (max[0] as number)) / 2, top, ((min[2] as number) + (max[2] as number)) / 2);
      const d = player.position.distanceTo(middle);
      if (d < 14) player.addShake(0.4 * (1 - d / 14));
      if (!player.alive || !under(player.position)) return;
      this.attacker = { id: by, weapon: 'explosion' };
      player.hurt(55, middle, 'falling concrete');
    };
    this.cables.onSpark = (at, first) => {
      if (at.distanceTo(player.position) < 70) fx.arc(at, first);
      audio.arc(at, first);
      if (Math.random() < 0.05) this.fires.start(at, 1, 1.5, PLAYER);
      if (!player.alive || player.chest.distanceTo(at) > 1.5) return;
      this.attacker = { id: PLAYER, weapon: 'explosion' };
      player.hurt(9, at, 'a live wire');
    };
    this.fires.onLick = (f, heat) => {
      const d = f.at.distanceTo(this.engine.camera.position);
      if (d > 75) return;
      fx.smoulder(f.at, f.normal, flameSize(f), heat);
      if (d < 16) fx.glow(f.at, heat);
      audio.crackle(f.at, heat);
    };
    this.fires.onHeat = (f, heat) => {
      if (heat < 0.35) return;
      this.vehicles.blast(f.at, 1.9, 7 * heat, f.by);
      if (f.age > 3) this.destruction.scald(f.at, 1.5, 9 * heat, f.by);
      const m = this.match;
      const side = m ? m.get(f.by).side : 0;
      this.bots.scald(f.at, 1.25, 9 * heat, f.by, side);
      if (!player.alive || Math.min(player.position.distanceTo(f.at), player.chest.distanceTo(f.at)) > 1.2 || m?.friends(f.by, PLAYER)) return;
      this.attacker = { id: f.by, weapon: 'explosion' };
      player.hurt(5 * heat, f.at, 'the fire');
    };
    this.structures.onCue = (cue, at, size, surface) => {
      audio.structure(cue, at, size, surface);
      const d = player.position.distanceTo(at);
      const felt = cue === 'collapse' ? 60 * size : cue === 'settle' ? 45 * size : 0;
      if (d < felt) { player.addShake(0.8 * (1 - d / felt)); input.rumble(1 - d / felt, 0.5, 700); }
    };
    this.structures.onCrush = (min, max, top, by) => {
      const under = (p: Vector3, room: number): boolean => p.x > (min[0] as number) - room && p.x < (max[0] as number) + room && p.z > (min[2] as number) - room && p.z < (max[2] as number) + room && p.y < (max[1] as number) + 3;
      const middle = new Vector3(((min[0] as number) + (max[0] as number)) / 2, 2, ((min[2] as number) + (max[2] as number)) / 2);
      this.crushing = true;
      this.bots.bury((p) => under(p, 0.8), by);
      this.crushing = false;
      if (!player.alive || !under(player.position, 0.4)) return;
      const low = player.position.y < top + 0.5;
      player.position.y = Math.max(player.position.y, top + 0.1);
      player.velocity.y = Math.max(player.velocity.y, 3);
      this.attacker = { id: by, weapon: 'explosion' };
      player.hurt(low ? 85 : 35, middle, 'a collapsing building');
    };
    this.structures.onGone = (b, top) => {
      this.fires.clearBox(b.min, b.max);
      this.fires.prune();
      this.cables.drop(b.min, b.max);
      this.fires.start(new Vector3((b.min[0] + b.max[0]) / 2, top + 3, (b.min[2] + b.max[2]) / 2), 3, 14, PLAYER);
      const inside = (p: Vector3): boolean => [p.x, p.y, p.z].every((v, k) => v > (b.min[k] as number) - 0.5 && v < (b.max[k] as number) + 0.5);
      const move = (p: Vector3, y: number): void => { this.moved.push([p, p.y]); p.y = y; };
      this.engine.lamps.putOut((l) => inside(new Vector3(l.x, l.y, l.z)));
      for (const p of this.district.perches) if (inside(p)) move(p, LOST);
      for (const s of this.district.playerSpawns) if (inside(s.position)) move(s.position, top + 0.2);
      const heap = Structures.rubble(b).map((position) => ({ position, alive: true }));
      this.heaps.push(...heap);
      this.district.coverProps.push(...heap);
    };
    this.structures.onReset = () => { this.engine.lamps.relight(this.district.lamps ?? []); for (const [p, y] of this.moved.splice(0).reverse()) p.y = y; const heaps = new Set(this.heaps.splice(0)); if (heaps.size) this.district.coverProps = this.district.coverProps.filter((c) => !heaps.has(c)); };
    this.bots.onShot = (w: WeaponId, at) => audio.gun(w, at);
    const ground = (at: Vector3, surface: SurfaceKind): Ground => (surface === 'metal' ? 'metal' : this.mats.wetAt(at) ? 'water' : 'concrete');
    this.bots.ragdolls.onLand = (kind, at, surface, speed, first) => { audio.bodyFall(kind, at, ground(at, surface), speed, first); if (first) fx.gore.pool(at); };
    this.bots.ragdolls.gore = fx.gore;
    fx.gore.onSplatter = (at, reach, most) => { this.bots.splatter(at, reach, most); this.stain(at, reach, most); };
    fx.gore.onSplat = (at, size) => audio.splat(at, size);
    this.pickups.onLand = (kind, at, surface, bounce) => {
      if (isGrenade(kind)) audio.grenadeDrop(kind, at, ground(at, surface), bounce);
      else if (bounce === 0) audio.lootDrop(kind, at, ground(at, surface));
    };
    this.bots.onLock = (at) => audio.laserLock(at);
    this.bots.onJet = (at) => audio.jet(at);
    this.zip.onLaunch = (side) => { audio.hookLaunch(side); input.rumble(0.2, 0.5, 45); };
    this.zip.onDetach = () => audio.hookRelease();
    player.onGas = (dir) => {
      audio.gas();
      input.rumble(0.75, 0.35, 170);
      fx.steam(player.chest, dir.clone().negate(), 26);
    };
    player.onStep = () => {
      if (player.wade >= 1) { audio.step(this.physics.groundBelow(player.position.x, player.position.y + 0.3, player.position.z, 1.6)?.surface); return; }
      audio.wade();
      fx.slosh(player.position.clone().setY(this.flood.level), 1);
    };
    this.weather.onStrike = (delay) => audio.thunder(delay);
    this.weather.onCue = (cue) => {
      commentator.cue(cue);
      const said = { typhoon: 'TYPHOON COMING IN', flood: 'THE STREETS ARE FLOODING', brownout: 'BROWNOUT!', powerBack: 'POWER IS BACK', stormOver: 'THE STORM IS PASSING' }[cue];
      if (said) hud.announce(said);
      if (cue === 'brownout') { audio.mains(false); this.cables.cut(); }
      else if (cue === 'powerBack') audio.mains(true);
      else if (cue === 'typhoon') audio.thunder(2);
    };
    player.onJump = () => audio.jump();
    player.onLand = (s) => { audio.land(s); if (s > 13) { player.addShake(clamp(s / 90, 0, 0.4)); input.rumble(clamp(s / 40, 0, 0.8), 0.2, 90); } };
    fx.onCasingBounce = (at) => audio.casing(at);
    this.weapons.onDryFire = () => audio.dryFire(this.weapons.current);
    this.weapons.onReload = (cue, id) => audio.reload(cue, id);
    fx.onMagazineHit = (at, speed, id) => audio.magazineHit(at, speed, id);
    this.weapons.onSwap = (to, from) => audio.swap(to, from);
    this.weapons.onMelee = () => this.melee();

    input.onLockLost = () => this.pause();
    input.onMenu = (cmd) => { audio.resume(); this.music.unlock(); this.menu.command(cmd); };
    const unlockMusic = (): void => { this.music.unlock(); };
    addEventListener('pointerdown', unlockMusic, { once: true, capture: true });
    addEventListener('keydown', unlockMusic, { once: true, capture: true });
    input.onDeviceChange = () => this.syncTouch();
    document.addEventListener('visibilitychange', () => { if (document.hidden) this.pause(); });
    addEventListener('gamepaddisconnected', () => { if (input.device === 'gamepad') this.pause(); });
    addEventListener('beforeunload', (e) => {
      // Ctrl is slide and W is forward; without this, Ctrl+W would silently end the match.
      if (this.state === 'playing') e.preventDefault();
    });
    // Whoever was still shooting when the match ended does not mean to skip it.
    const skip = (e: Event): void => { if (this.state === 'replay' && !(e as KeyboardEvent).repeat && performance.now() - this.shownAt > 1000) this.skipped = true; };
    addEventListener('keydown', skip);
    addEventListener('pointerdown', skip);
    addEventListener('keydown', (e) => { if (e.code === 'F3') { e.preventDefault(); hud.showFps = !hud.showFps; } });
    this.settings.onChange(() => this.applySettings());
  }

  /** A rocket has met something. Whatever stands just in front of a wall, such as a window, does not save the wall. */
  private breach(hit: { point: Vector3; normal: Vector3; handle: number; dir: Vector3 }, by: number): void {
    let { point, normal, handle } = hit;
    if (!this.physics.statics.has(handle)) {
      const wall = this.physics.raycast(point.clone().addScaledVector(hit.dir, 0.05), hit.dir, 2.6, Layer.STATIC, new Set([handle]));
      if (!wall || wall.tag.type !== 'static') return;
      ({ point, normal, handle } = wall);
    }
    const gone = this.structures.rocket(point, normal, handle, by);
    if (gone !== null && gone >= 1 && by !== PLAYER && this.structures.dangers.some((d) => d.falling && this.player.position.x > (d.min[0] as number) - 12 && this.player.position.x < (d.max[0] as number) + 12 && this.player.position.z > (d.min[2] as number) - 12 && this.player.position.z < (d.max[2] as number) + 12)) this.hud.announce('RUN! IT IS COMING DOWN!');
    if (gone !== null && by === PLAYER) this.hud.announce(gone >= 1 ? 'IT IS COMING DOWN!' : `BUILDING DAMAGE ${Math.floor(gone * 100)}%`);
    if (gone !== null && gone >= 1 && by === PLAYER && this.mode !== 'demolition') this.commentator.cue('buildingDown');
  }

  /** What every explosion does to people, the camera and the ears. Props and vehicles are handled by their own systems. */
  private shock(kind: BlastKind, position: Vector3, radius: number, damage: number, what: string, by: number, car?: CarBlast): void {
    const { player } = this;
    if (kind !== 'rocket') {
      this.cables.snap(position, kind === 'grenade' ? 2.6 : radius * 0.45);
      // Fuel burns on what is around it.
      if (kind !== 'grenade' && kind !== 'barge') this.fires.start(position, kind === 'lpg' ? 2 : 3, 4.5, by);
      else if (kind === 'grenade' && Math.random() < 0.35) this.fires.start(position, 1, 2.5, by);
    }
    if (kind !== 'rocket') this.structures.weaken(position, radius * 0.4, kind === 'grenade' ? 0.5 : 1, by);
    this.fx.explosion(position, radius, kind, car);
    this.audio.explosion(position, kind);
    if (kind === 'barge') this.audio.splash(position);
    const m = this.match;
    this.blastKills = 0;
    const wet = kind === 'rocket' || kind === 'grenade';
    // The solo modes credit every explosion to the player.
    if (m) this.bots.blast(position, radius, damage, by, m.get(by).side, wet);
    else if (kind === 'rocket' && by !== PLAYER) this.bots.blast(position, radius, damage, by, 1, wet);
    else this.bots.blast(position, radius, damage, PLAYER, 0, wet);
    if (this.blastKills > 1) this.commentator.cue('doubleBlast');
    else if (this.blastKills && car) this.commentator.cue('wrecked');
    else if (this.blastKills && kind === 'grenade') this.commentator.cue('grenade');
    const to = player.chest.sub(position);
    const d = to.length();
    const felt = radius * (HEAVY.has(kind) ? 3.4 : 1.7);
    if (d < felt) player.addShake(0.85 * (1 - d / felt) ** 1.4);
    if (d >= radius || !player.alive) return;
    const k = 1 - d / radius;
    // Rocket-jump friendly: more shove than sting.
    player.velocity.addScaledVector(to.normalize(), 17 * k).y += 6 * k;
    if (m?.friends(by, PLAYER)) return;
    this.attacker = { id: by, weapon: 'explosion' };
    player.hurt(damage * 0.3 * k, position, what);
    this.input.rumble(1, 1, 320);
  }

  /** Blood reaches the player: gloves, gun and view. */
  private stain(at: Vector3, reach: number, most: number): void {
    const { player } = this;
    if (!player.alive || !this.fx.gore.enabled) return;
    const eye = player.eyePosition;
    const d = Math.min(eye.distanceTo(at), player.chest.distanceTo(at));
    if (d < reach && this.physics.lineOfSight(eye, at)) this.splash.hit(most * (0.25 + 0.75 * (1 - d / reach)));
  }

  private flashbang(at: Vector3, radius: number): void {
    const { player } = this;
    this.fx.flashbang(at);
    this.bots.flash(at, radius);
    const to = at.clone().sub(player.eyePosition);
    const d = to.length();
    let near = 0;
    if (player.alive && d < radius && this.physics.lineOfSight(player.eyePosition, at)) {
      // Looking away saves most of your sight.
      const facing = clamp(to.normalize().dot(player.forward()) * 1.6, 0, 1);
      near = (1 - (d / radius) * 0.65) * (0.22 + 0.78 * facing);
      this.dazzle = Math.max(this.dazzle, near);
    }
    this.audio.flashbang(at, near);
  }

  private syncTouch(): void {
    const on = this.state === 'playing' && this.settings.touchEnabled && !this.input.padInstead;
    this.touch.show(on);
    this.hud.root.classList.toggle('touching', on);
  }

  private applySettings(): void {
    const q = this.settings.preset;
    this.destruction.setCap(q.debrisCap);
    this.fx.setParticleCap(q.particleCap);
    this.fx.gore.enabled = this.settings.values.gore;
    this.engine.registerScene();
    this.syncTouch();
  }

  /** Development aid: live counts for the console. */
  get stats(): { bots: number; debris: number; draws: number; triangles: number; fps: number } {
    const r = this.engine.renderer.info.render;
    return { bots: this.bots.count, debris: this.destruction.debrisCount, draws: r.calls, triangles: r.triangles, fps: this.engine.fps };
  }
}

