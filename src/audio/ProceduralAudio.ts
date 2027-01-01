import { Vector3 } from 'three';
import type { SurfaceKind } from '../core/EventBus';
import type { SettingsManager } from '../core/SettingsManager';
import { clamp, lerp, rand } from '../core/math';
import type { BotKind } from '../ai/BotManager';
import type { WeaponId } from '../weapons/WeaponDefs';
import type { ArmorCue } from '../weapons/ArmorMotion';
import type { ReloadCue } from '../weapons/ReloadClips';
import type { GrenadeKind } from '../fx/BlastAssets';
import type { BlastKind } from '../fx/Effects';
import { SfxBank } from './SfxBank';
import { VoiceMix } from './VoiceMix';

/** What something lands on, as far as the ear can tell. */
export type Ground = 'concrete' | 'metal' | 'water';

export type MatchSound =
  | 'tdm_kill_team'
  | 'tdm_lost_mate'
  | 'tdm_lead_taken'
  | 'tdm_lead_lost'
  | 'tdm_last_minute'
  | 'tdm_countdown_tick'
  | 'tdm_sudden_death'
  | 'tdm_win'
  | 'tdm_lose'
  | 'respawn_in'
  | 'spawn_shield_off'
  | 'scoreboard_open'
  | 'stage_reveal';

const MATCH_SOUND_GAIN: Record<MatchSound, number> = {
  tdm_kill_team: 0.5,
  tdm_lost_mate: 0.5,
  tdm_lead_taken: 0.65,
  tdm_lead_lost: 0.65,
  tdm_last_minute: 0.65,
  tdm_countdown_tick: 0.45,
  tdm_sudden_death: 0.65,
  tdm_win: 0.75,
  tdm_lose: 0.75,
  respawn_in: 0.55,
  spawn_shield_off: 0.55,
  scoreboard_open: 0.45,
  stage_reveal: 0.65,
};

/** Places that share the sound of another. The rest have their own: amb_<place>. Until it is recorded, the city is heard. */
const AMBIENCE: Record<string, string> = { manila: 'amb_city', megamall: 'amb_mall', glorietta: 'amb_mall', ali_mall: 'amb_mall' };

interface GunVoice {
  crack: number;
  body: number;
  bodyFreq: number;
  thump: [from: number, to: number, time: number, gain: number];
  tail: number;
  gain: number;
}

const GUNS: Record<WeaponId, GunVoice> = {
  kestrel: { crack: 0.9, body: 0.09, bodyFreq: 1900, thump: [210, 62, 0.09, 0.8], tail: 0.35, gain: 0.55 },
  ar15: { crack: 1, body: 0.11, bodyFreq: 1500, thump: [180, 48, 0.1, 1], tail: 0.5, gain: 0.6 },
  volk: { crack: 0.9, body: 0.14, bodyFreq: 1150, thump: [165, 42, 0.13, 1.2], tail: 0.55, gain: 0.58 },
  summit: { crack: 1.2, body: 0.26, bodyFreq: 850, thump: [140, 28, 0.28, 1.6], tail: 1.5, gain: 0.95 },
  rpg: { crack: 1.1, body: 0.42, bodyFreq: 620, thump: [118, 22, 0.42, 2], tail: 2.1, gain: 1 },
};

/** Pitch and weight of each gun's working parts. */
const RELOAD_VOICE: Record<WeaponId, { f: number; w: number }> = {
  kestrel: { f: 1.22, w: 0.75 }, ar15: { f: 1, w: 1 }, volk: { f: 1.1, w: 0.95 }, summit: { f: 0.8, w: 1.35 },
  rpg: { f: 0.62, w: 1.7 },
};

const RELOAD_CUE_KEY: Record<Exclude<ReloadCue, 'stow'>, string> = {
  cloth: 'hand_leaves',
  release: 'mag_release',
  magDrop: 'mag_drop',
  magOut: 'mag_out',
  pouch: 'pouch',
  align: 'mag_align',
  magIn: 'mag_in',
  tap: 'mag_tap',
  boltBack: 'action_back',
  boltHome: 'action_home',
  settle: 'settle',
};

const MAG_GROUND_KEY: Record<WeaponId, string> = {
  kestrel: 'magazine_ground_steel',
  ar15: 'magazine_ground_polymer',
  volk: 'magazine_ground_drum',
  summit: 'magazine_ground_steel',
  rpg: 'magazine_ground_steel',
};

type SampleLoop = { src: AudioBufferSourceNode; gain: GainNode };
type NoteOpts = { type?: OscillatorType; to?: number; attack?: number; gain?: number; delay?: number; out?: AudioNode };

/** Sample-first Web Audio engine with full procedural synthesis fallback. */
export class ProceduralAudio {
  private ctx: AudioContext | null = null;
  private readonly bank = new SfxBank();
  /** Balances music, commentator and effects. Null until the browser lets sound start. */
  mix: VoiceMix | null = null;
  private master!: GainNode;
  private lowpass!: BiquadFilterNode;
  private sfx!: GainNode;
  /** Band-limited, overdriven bus for radio chatter. */
  private radio!: GainNode;
  private echo!: ConvolverNode;
  private noise!: AudioBuffer;
  private wind!: { gain: GainNode; filter: BiquadFilterNode };
  private whirr!: { gain: GainNode; osc: OscillatorNode; osc2: OscillatorNode; filter: BiquadFilterNode };
  private ambience!: GainNode;
  /** Which map the ears are on. */
  place = 'manila';
  private ambTraffic!: GainNode;
  /** How hard it rains on the current map, 0..1. */
  rain = 0;
  /** How hard the wind blows, 0..1. */
  gale = 0;
  private ambDrizzle!: GainNode;
  private waters!: GainNode;
  /** Fountains and falls where the listener stands, 0..1. */
  water = 0;
  private readonly sampleLoops = new Map<string, SampleLoop>();
  private pitch = 1;
  private depth = 0;
  /** 0..1, muffled hearing after a flash. */
  private deaf = 0;
  private readonly ear = new Vector3();
  private earYaw = 0;
  private beat = 0;
  private lastShatter = 0;
  private lastArmorLow = 0;

  constructor(private readonly settings: SettingsManager) {
    settings.onChange((s, k) => {
      if (k === 'masterVolume' && this.ctx) this.master.gain.setTargetAtTime(s.masterVolume, this.ctx.currentTime, 0.05);
    });
  }

  /** Browsers require a user gesture first; safe to call repeatedly. */
  resume(): void {
    if (this.ctx) {
      if (this.ctx.state !== 'running') void this.ctx.resume();
      return;
    }
    let ctx: AudioContext;
    try {
      ctx = new AudioContext({ latencyHint: 'interactive' });
    } catch {
      return;
    }
    this.ctx = ctx;
    this.master = ctx.createGain();
    this.master.gain.value = this.settings.values.masterVolume;
    this.lowpass = ctx.createBiquadFilter();
    this.lowpass.type = 'lowpass';
    this.lowpass.frequency.value = 20000;
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -14;
    comp.ratio.value = 5;
    comp.attack.value = 0.002;
    comp.release.value = 0.16;
    this.sfx = ctx.createGain();
    this.sfx.connect(this.lowpass);
    this.lowpass.connect(comp);
    this.mix = new VoiceMix(ctx, this.master);
    comp.connect(this.mix.effects);
    this.master.connect(ctx.destination);

    this.noise = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;

    // Concrete-canyon slapback: discrete early reflections, then a short diffuse tail.
    const ir = ctx.createBuffer(2, ctx.sampleRate * 1.6, ctx.sampleRate);
    for (let c = 0; c < 2; c++) {
      const h = ir.getChannelData(c);
      for (let i = 0; i < h.length; i++) {
        const t = i / ctx.sampleRate;
        h[i] = (Math.random() * 2 - 1) * Math.exp(-t * 5.2) * 0.3 * (t > 0.03 ? 1 : 0);
      }
      for (const [t, g] of [[0.061, 0.8], [0.113, 0.55], [0.197, 0.42], [0.31, 0.25]] as const) {
        const at = Math.floor((t + c * 0.009) * ctx.sampleRate);
        for (let k = 0; k < 60; k++) h[at + k] = (h[at + k] as number) + (Math.random() * 2 - 1) * g * (1 - k / 60);
      }
    }
    this.echo = ctx.createConvolver();
    this.echo.buffer = ir;
    const wet = ctx.createGain();
    wet.gain.value = 0.32;
    this.echo.connect(wet);
    wet.connect(this.lowpass);

    // Radio chain: telephone band, clipped.
    this.radio = ctx.createGain();
    const hp = ctx.createBiquadFilter();
    hp.type = 'highpass';
    hp.frequency.value = 480;
    const lp = ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 2900;
    const peak = ctx.createBiquadFilter();
    peak.type = 'peaking';
    peak.frequency.value = 1700;
    peak.gain.value = 9;
    const clip = ctx.createWaveShaper();
    clip.curve = new Float32Array(257).map((_, i) => Math.tanh(((i - 128) / 128) * 4.5) * 0.7);
    this.radio.connect(hp).connect(peak).connect(clip).connect(lp).connect(this.lowpass);

    const loop = (type: BiquadFilterType, freq: number, q: number, out: AudioNode): { gain: GainNode; filter: BiquadFilterNode } => {
      const src = ctx.createBufferSource();
      src.buffer = this.noise;
      src.loop = true;
      const filter = ctx.createBiquadFilter();
      filter.type = type;
      filter.frequency.value = freq;
      filter.Q.value = q;
      const gain = ctx.createGain();
      gain.gain.value = 0;
      src.connect(filter).connect(gain).connect(out);
      src.start();
      return { gain, filter };
    };
    this.wind = loop('bandpass', 500, 0.7, this.sfx);
    const w = loop('bandpass', 1400, 3, this.sfx);
    const mk = (f: number): OscillatorNode => {
      const o = ctx.createOscillator();
      o.type = 'sawtooth';
      o.frequency.value = f;
      const g = ctx.createGain();
      g.gain.value = 0.09;
      o.connect(g).connect(w.gain);
      o.start();
      return o;
    };
    this.whirr = { gain: w.gain, filter: w.filter, osc: mk(110), osc2: mk(167) };
    // Distant traffic and drizzle.
    this.ambience = ctx.createGain();
    this.ambience.gain.value = 0;
    this.ambience.connect(this.sfx);
    this.ambTraffic = loop('lowpass', 190, 0.5, this.ambience).gain;
    this.ambTraffic.gain.value = 0.5;
    this.ambDrizzle = loop('highpass', 5200, 0.4, this.ambience).gain;
    this.ambDrizzle.gain.value = 0.035;
    this.waters = loop('bandpass', 1250, 0.45, this.sfx).gain;
    this.bank.load(ctx);
  }

  private ensureLoop(key: string, out: AudioNode): SampleLoop | null {
    const existing = this.sampleLoops.get(key);
    if (existing) return existing;
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return null;
    const buf = this.bank.get(key);
    if (!buf) return null;
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.loop = true;
    const gain = ctx.createGain();
    gain.gain.value = 0;
    src.connect(gain).connect(out);
    src.start();
    const handle = { src, gain };
    this.sampleLoops.set(key, handle);
    return handle;
  }

  /** Called every frame with the state the continuous sounds depend on. */
  update(dt: number, s: { ear: Vector3; yaw: number; speed: number; cables: number; airborne: boolean; focusDepth: number; health: number; playing: boolean }): void {
    this.ear.copy(s.ear);
    this.earYaw = s.yaw;
    const ctx = this.ctx;
    if (!ctx) return;
    const t = ctx.currentTime;
    this.depth = s.focusDepth;
    this.pitch = 1 - 0.45 * s.focusDepth;
    // Exponential sweep: the ear hears frequency in octaves.
    this.deaf = Math.max(0, this.deaf - dt / 2.8);
    this.lowpass.frequency.setTargetAtTime(20000 * Math.pow(620 / 20000, Math.max(s.focusDepth, this.deaf)), t, 0.03);
    const fountain = this.ensureLoop('fountain_loop', this.sfx);
    this.waters.gain.setTargetAtTime(s.playing && !fountain ? 0.16 * this.water : 0, t, 0.25);
    fountain?.gain.gain.setTargetAtTime(s.playing ? 0.5 * this.water : 0, t, 0.25);
    const rush = s.playing ? clamp((s.speed - 7) / 36, 0, 1) : 0;
    const wLight = this.ensureLoop('wind_light', this.sfx);
    const wMed = this.ensureLoop('wind_medium', this.sfx);
    const wHeavy = this.ensureLoop('wind_heavy', this.sfx);
    if (wLight || wMed || wHeavy) {
      this.wind.gain.gain.setTargetAtTime(0, t, 0.08);
      const gainBase = rush * rush * 0.55;
      const gL = wLight ? clamp(1 - rush * 2, 0, 1) * gainBase : 0;
      const gM = Math.max(wMed ? clamp(1 - Math.abs(rush - 0.5) * 2, 0, 1) * gainBase : 0, s.playing ? this.gale * (0.17 + 0.07 * Math.sin(t * 0.7)) : 0);
      const gH = wHeavy ? clamp(rush * 2 - 1, 0, 1) * gainBase : 0;
      if (wLight) { wLight.gain.gain.setTargetAtTime(gL, t, 0.08); wLight.src.playbackRate.setTargetAtTime(this.pitch, t, 0.08); }
      if (wMed) { wMed.gain.gain.setTargetAtTime(gM, t, 0.08); wMed.src.playbackRate.setTargetAtTime(this.pitch, t, 0.08); }
      if (wHeavy) { wHeavy.gain.gain.setTargetAtTime(gH, t, 0.08); wHeavy.src.playbackRate.setTargetAtTime(this.pitch, t, 0.08); }
    } else {
      this.wind.gain.gain.setTargetAtTime(Math.max(rush * rush * 0.55, s.playing ? this.gale * 0.2 : 0), t, 0.08);
      this.wind.filter.frequency.setTargetAtTime((350 + rush * 1500) * this.pitch, t, 0.08);
    }
    const pull = s.playing && s.cables > 0 ? 1 : 0;
    const rSlow = this.ensureLoop('harness_reel_slow', this.sfx);
    const rFast = this.ensureLoop('harness_reel_fast', this.sfx);
    if (rSlow || rFast) {
      this.whirr.gain.gain.setTargetAtTime(0, t, 0.05);
      const reelGain = pull * (0.12 + s.cables * 0.06);
      const fastMix = clamp((s.speed - 8) / 28, 0, 1);
      if (rSlow) {
        rSlow.gain.gain.setTargetAtTime(rFast ? reelGain * (1 - fastMix) : reelGain, t, 0.05);
        rSlow.src.playbackRate.setTargetAtTime((0.9 + fastMix * 0.35) * this.pitch, t, 0.05);
      }
      if (rFast) {
        rFast.gain.gain.setTargetAtTime(rSlow ? reelGain * fastMix : reelGain, t, 0.05);
        rFast.src.playbackRate.setTargetAtTime((0.85 + fastMix * 0.4) * this.pitch, t, 0.05);
      }
    } else {
      this.whirr.gain.gain.setTargetAtTime(pull * (0.055 + s.cables * 0.035), t, 0.05);
      const f = (95 + s.speed * 9) * this.pitch;
      this.whirr.osc.frequency.setTargetAtTime(f, t, 0.05);
      this.whirr.osc2.frequency.setTargetAtTime(f * 1.51, t, 0.05);
      this.whirr.filter.frequency.setTargetAtTime(900 + s.speed * 50, t, 0.05);
    }
    const home = AMBIENCE[this.place] ?? `amb_${this.place}`;
    this.bank.want(ctx, home);
    const here = this.ensureLoop(home, this.ambience);
    for (const [key, l] of this.sampleLoops) {
      if (!key.startsWith('amb_') || key === 'amb_drizzle') continue;
      const on = here ? l === here : key === 'amb_city';
      l.gain.gain.setTargetAtTime(on ? 0.65 : 0, t, 0.4);
    }
    const ambCity = this.ensureLoop('amb_city', this.ambience);
    const ambDriz = this.ensureLoop('amb_drizzle', this.ambience);
    if (ambCity) {
      this.ambTraffic.gain.setTargetAtTime(0, t, 0.4);
    }
    if (ambDriz) {
      this.ambDrizzle.gain.setTargetAtTime(0, t, 0.4);
      ambDriz.gain.gain.setTargetAtTime(0.25 + 0.9 * this.rain, t, 0.4);
    }
    this.ambience.gain.setTargetAtTime(s.playing ? 0.16 : 0.1, t, 0.4);
    if (s.playing && s.health > 0 && s.health < 30) {
      this.beat -= dt;
      if (this.beat <= 0) {
        this.beat = lerp(0.55, 0.95, s.health / 30);
        if (!this.bank.play(ctx, 'heartbeat', this.sfx, { gain: 0.7, rate: this.pitch })) {
          this.tone(62, 0.13, { to: 38, gain: 0.7 });
          this.tone(55, 0.14, { to: 34, gain: 0.5, delay: 0.17 });
        }
      }
    }
  }

  // ------------------------------------------------------------------ primitives

  private spot(at: Vector3 | null, range = 70): GainNode | null {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return null;
    const g = ctx.createGain();
    if (!at) {
      g.connect(this.sfx);
      return g;
    }
    const dx = at.x - this.ear.x;
    const dz = at.z - this.ear.z;
    const d = Math.hypot(dx, at.y - this.ear.y, dz);
    if (d > range * 2.2) return null;
    const pan = ctx.createStereoPanner();
    const right = dx * Math.cos(this.earYaw) - dz * Math.sin(this.earYaw);
    pan.pan.value = clamp(right / Math.max(d, 3), -0.9, 0.9);
    const air = ctx.createBiquadFilter();
    air.type = 'lowpass';
    air.frequency.value = lerp(16000, 1800, clamp(d / range, 0, 1));
    g.gain.value = 1 / (1 + (d / (range * 0.16)) ** 1.5);
    g.connect(air).connect(pan).connect(this.sfx);
    return g;
  }

  private burst(out: AudioNode, type: BiquadFilterType, freq: number, q: number, dur: number, gain: number, opts: { to?: number; delay?: number; attack?: number } = {}): void {
    const ctx = this.ctx as AudioContext;
    const t = ctx.currentTime + (opts.delay ?? 0);
    const src = ctx.createBufferSource();
    src.buffer = this.noise;
    src.playbackRate.value = this.pitch * rand(0.94, 1.06);
    const f = ctx.createBiquadFilter();
    f.type = type;
    f.Q.value = q;
    f.frequency.setValueAtTime(freq * this.pitch, t);
    if (opts.to) f.frequency.exponentialRampToValueAtTime(Math.max(20, opts.to * this.pitch), t + dur);
    const g = ctx.createGain();
    const stretch = 1 + this.depth * 1.2;
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(Math.max(gain, 0.0002), t + (opts.attack ?? 0.001));
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur * stretch);
    src.connect(f).connect(g).connect(out);
    src.start(t, Math.random() * 1.5);
    src.stop(t + dur * stretch + 0.02);
  }

  tone(freq: number, dur: number, o: NoteOpts = {}): void {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return;
    const t = ctx.currentTime + (o.delay ?? 0);
    const osc = ctx.createOscillator();
    osc.type = o.type ?? 'sine';
    osc.frequency.setValueAtTime(freq * this.pitch, t);
    if (o.to) osc.frequency.exponentialRampToValueAtTime(Math.max(12, o.to * this.pitch), t + dur);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(o.gain ?? 0.3, t + (o.attack ?? 0.003));
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    osc.connect(g).connect(o.out ?? this.sfx);
    osc.start(t);
    osc.stop(t + dur + 0.02);
  }

  // ------------------------------------------------------------------ weapons

  gun(id: WeaponId, at: Vector3 | null): void {
    const out = this.spot(at, id === 'summit' || id === 'rpg' ? 150 : 85);
    if (!out) return;
    const g = GUNS[id];
    out.gain.value *= g.gain;
    const key = at ? `gun_${id}_far` : `gun_${id}_close`;
    if (this.ctx && this.bank.play(this.ctx, key, out, { rate: this.pitch, detuneRange: 35 })) return;
    out.connect(this.echo);
    this.burst(out, 'highpass', 2600, 0.6, 0.03, g.crack * 1.1);
    this.burst(out, 'bandpass', g.bodyFreq, 0.55, g.body, 1.5, { to: g.bodyFreq * 0.35 });
    this.burst(out, 'lowpass', 900, 0.4, g.tail, 0.4, { to: 160 });
    const [from, to, time, gain] = g.thump;
    this.tone(from, time, { to, gain, out });
    if (id === 'rpg') {
      // The back-blast roars on after the bang, and the rocket tears away.
      this.burst(out, 'lowpass', 1500, 0.5, 0.9, 1.2, { to: 200, delay: 0.02 });
      this.burst(out, 'bandpass', 2600, 0.8, 1, 0.8, { to: 420, delay: 0.09, attack: 0.06 });
    } else if (!at) {
      // First person only: bolt cycling.
      this.burst(out, 'bandpass', 3800, 5, 0.018, 0.4, { delay: 0.035 });
      this.burst(out, 'bandpass', 2700, 5, 0.02, 0.3, { delay: 0.058 });
    }
  }

  /** The motor of a rocket lights and carries it away. */
  rocketFlight(at: Vector3): void {
    const out = this.spot(at, 170);
    if (!out || this.sample('rpg_flight', out, 1, 30)) return;
    this.burst(out, 'bandpass', 1700, 0.7, 1.3, 1.1, { to: 380, attack: 0.05 });
    this.burst(out, 'highpass', 3800, 0.6, 0.7, 0.35, { to: 1800, attack: 0.04 });
  }

  /** A rocket tears past the head. */
  rocketFlyby(at: Vector3): void {
    const out = this.spot(at, 90);
    if (!out || this.sample('rpg_flyby', out, 1.1, 40)) return;
    this.burst(out, 'bandpass', 2400, 1.2, 0.7, 1.4, { to: 500, attack: 0.05 });
  }

  /** Buildings being taken apart. `size` 1 is a piece of ordinary size, or a building of four or five storeys. */
  /** A torn power line arcs. */
  arc(at: Vector3, big: boolean): void {
    const out = this.spot(at, big ? 90 : 45);
    if (!out) return;
    if (this.sample(big ? 'power_line_snap' : 'power_line_spark', out, big ? 0.9 : 0.55, 120)) return;
    if (big) {
      // The cable parts like a whip.
      this.burst(out, 'highpass', 2200, 0.7, 0.09, 1.1, { to: 900 });
      this.tone(210, 0.3, { type: 'sawtooth', to: 70, gain: 0.2, out });
    }
    for (let i = 0; i < (big ? 9 : 4); i++) this.burst(out, 'bandpass', rand(2600, 7000), 2.5, rand(0.012, 0.05), rand(0.3, 0.8), { delay: i * rand(0.012, 0.04) });
    this.tone(120, big ? 0.34 : 0.13, { type: 'sawtooth', to: 118, gain: 0.13, out });
  }

  private lastCrackle = 0;
  /** One pop of a fire, and the breath of it. Called for as long as it burns. */
  crackle(at: Vector3, heat: number): void {
    const now = performance.now() / 1000;
    const real = this.bank.has('fire_crackle');
    if (now - this.lastCrackle < (real ? 0.4 : 0.09)) return;
    this.lastCrackle = now;
    const out = this.spot(at, 34);
    if (!out) return;
    if (real && this.sample('fire_crackle', out, 0.7 * heat, 150)) return;
    if (Math.random() < 0.55) this.burst(out, 'bandpass', rand(900, 4200), 3, rand(0.006, 0.03), rand(0.15, 0.6) * heat);
    if (Math.random() < 0.3) this.burst(out, 'lowpass', rand(260, 420), 0.4, 0.75, 0.2 * heat, { attack: 0.3 });
  }

  structure(cue: 'chunk' | 'crack' | 'groan' | 'collapse' | 'settle' | 'ledge', at: Vector3, size: number, surface: SurfaceKind = 'concrete'): void {
    const big = cue === 'collapse' || cue === 'settle';
    const out = this.spot(at, big ? 320 : 170);
    if (!out) return;
    const far = at.distanceTo(this.ear) > 45;
    const key = cue === 'collapse' || cue === 'chunk' ? `building_${cue}_${far ? 'far' : 'close'}` : `building_${cue}`;
    if (cue === 'ledge') {
      if (this.sample(surface === 'wood' ? 'building_wood_break' : 'building_crack', out, 0.8, 120)) return;
      for (let i = 0; i < 5; i++) this.burst(out, 'bandpass', rand(400, 1700), 2.4, 0.07, 0.8, { delay: Math.random() * 0.3 });
      return;
    }
    if (cue === 'chunk' && !far && surface === 'wood' && this.sample('building_wood_break', out, 0.9, 40)) return;
    if (cue === 'chunk' && !far) this.sample(surface === 'glass' ? 'building_glass_front' : 'building_rebar_twang', out, 0.6, 60);
    if (this.sample(key, out, cue === 'collapse' ? 1.2 : 0.9, 40)) return;
    if (cue === 'chunk') {
      // The wall breaks, then lands.
      this.burst(out, 'lowpass', 1500, 0.5, 0.5, 1.1 * size, { to: 180 });
      for (let i = 0; i < 9; i++) this.burst(out, 'bandpass', rand(260, 1300), 1.4, rand(0.05, 0.17), rand(0.25, 0.75) * size, { delay: 0.35 + Math.random() * 1.5, to: 160 });
      this.burst(out, 'highpass', 2600, 0.5, 1.5, 0.12, { delay: 0.3, attack: 0.2 });
    } else if (cue === 'crack') {
      for (let i = 0; i < 4; i++) this.burst(out, 'bandpass', rand(500, 1900), 3, 0.05, 0.8, { delay: Math.random() * 0.8 });
    } else if (cue === 'groan') {
      for (let i = 0; i < 3; i++) this.tone(rand(46, 90), rand(0.9, 1.6), { type: 'sawtooth', to: rand(30, 60), gain: 0.16, delay: i * 0.35, out });
      for (let i = 0; i < 6; i++) this.burst(out, 'bandpass', rand(400, 1500), 3, 0.06, 0.7, { delay: rand(0.2, 1.4) });
    } else if (cue === 'collapse') {
      const long = 2.6 + size;
      this.burst(out, 'lowpass', 240, 0.6, long + 1.5, 2.4, { to: 50, attack: 0.5 });
      this.burst(out, 'bandpass', 700, 0.5, long, 0.9, { to: 180, attack: 0.3 });
      for (let i = 0; i < 26; i++) this.burst(out, 'bandpass', rand(160, 1200), 1.2, rand(0.08, 0.3), rand(0.4, 1.1), { delay: Math.random() * long, to: 120 });
      for (let i = 0; i < 6; i++) this.tone(rand(40, 70), 0.6, { to: 22, gain: 0.9, delay: 0.3 + (i * long) / 6, out });
    } else {
      this.burst(out, 'highpass', 1700, 0.4, 4.5, 0.22, { attack: 0.4 });
      for (let i = 0; i < 14; i++) this.burst(out, 'bandpass', rand(400, 2200), 2, 0.06, rand(0.1, 0.4), { delay: Math.random() ** 1.6 * 4.5 });
    }
  }

  casing(at: Vector3): void {
    const out = this.spot(at, 22);
    if (!out) return;
    if (this.ctx && this.bank.play(this.ctx, 'casing_brass', out, { gain: 0.45, rate: this.pitch, detuneRange: 80 })) return;
    const f = rand(3600, 5200);
    this.tone(f, 0.09, { gain: 0.1, out });
    this.tone(f * 1.47, 0.06, { gain: 0.06, out });
    this.tone(f * 1.04, 0.05, { gain: 0.05, delay: rand(0.09, 0.14), out });
  }

  dryFire(id?: WeaponId): void {
    const out = this.spot(null);
    if (!out) return;
    if (id === 'rpg' && this.sample('rpg_dry_fire', out, 0.7)) return;
    if (this.ctx && this.bank.play(this.ctx, 'gun_dry_fire', out, { gain: 0.6, rate: this.pitch })) return;
    this.burst(out, 'bandpass', 3200, 6, 0.025, 0.5);
  }

  /** Reload foley. Each gun has its own pitch and weight; polymer, steel and cloth are layered per action. */
  reload(cue: ReloadCue, id: WeaponId): void {
    if (cue === 'stow') return;
    const out = this.spot(null);
    if (!out) return;
    const sampleKey = `reload_${id}_${RELOAD_CUE_KEY[cue]}`;
    if (this.ctx && this.bank.play(this.ctx, sampleKey, out, { gain: 0.85, rate: this.pitch })) return;
    const { f, w } = RELOAD_VOICE[id];
    const steel = (at: number, gain: number, k = 1): void => {
      this.burst(out, 'bandpass', 3300 * f * k, 7, 0.022, gain, { delay: at });
      this.tone(1850 * f * k, 0.07, { to: 1700 * f * k, gain: gain * 0.07, delay: at, out });
      this.tone(2930 * f * k, 0.045, { gain: gain * 0.045, delay: at, out });
    };
    const thud = (at: number, gain: number): void => {
      this.tone(170 * f, 0.07 * w, { to: 70 * f, gain: gain * 0.55 * w, delay: at, out });
      this.burst(out, 'bandpass', 620 * f, 1.2, 0.05 * w, gain * 0.75, { delay: at });
    };
    const cloth = (at: number, gain: number, len: number): void => this.burst(out, 'bandpass', 1500, 0.7, len, gain, { delay: at, to: 700, attack: len * 0.35 });
    switch (cue) {
      case 'cloth': cloth(0, 0.16, 0.2); break;
      case 'release': steel(0, 0.42, 1.15); break;
      case 'magOut': // Polymer scraping down the well.
        this.burst(out, 'bandpass', 1050 * f, 1.6, 0.11, 0.36, { to: 560 * f, attack: 0.012 });
        steel(0.012, 0.25, 0.8);
        break;
      case 'magDrop': this.burst(out, 'bandpass', 1300 * f, 1.4, 0.09, 0.32, { to: 600 * f, attack: 0.008 }); break;
      case 'pouch': cloth(0, 0.24, 0.16); this.burst(out, 'bandpass', 900 * f, 3, 0.03, 0.22, { delay: 0.09 }); break;
      case 'align': this.burst(out, 'bandpass', 1500 * f, 3, 0.028, 0.34); this.burst(out, 'bandpass', 900 * f, 1.4, 0.07, 0.2, { delay: 0.02, to: 1300 * f }); break;
      case 'magIn': thud(0, 1); steel(0.008, 0.85); steel(0.045, 0.22, 1.3); break;
      case 'tap': thud(0, 0.4); this.burst(out, 'bandpass', 1200 * f, 2, 0.03, 0.25); break;
      case 'boltBack': this.burst(out, 'bandpass', 1900 * f, 2.4, 0.09, 0.42, { to: 2700 * f, attack: 0.02 }); steel(0.075, 0.5, 0.9); break;
      case 'boltHome': // Spring first, then steel on steel.
        this.burst(out, 'bandpass', 2700 * f, 2, 0.035, 0.4, { to: 1500 * f });
        thud(0.02, 1); steel(0.02, 1, 0.92); steel(0.062, 0.2, 1.2);
        break;
      case 'settle': cloth(0, 0.12, 0.14); this.burst(out, 'bandpass', 780, 1.5, 0.04, 0.14, { delay: 0.05 }); break;
    }
  }

  /** An empty magazine hitting the ground. */
  magazineHit(at: Vector3, speed: number, id: WeaponId): void {
    const out = this.spot(at, 26);
    if (!out) return;
    const g = clamp(speed / 5, 0.15, 1);
    if (this.ctx && this.bank.play(this.ctx, MAG_GROUND_KEY[id], out, { gain: 0.8 * g, rate: this.pitch, detuneRange: 50 })) return;
    const { f } = RELOAD_VOICE[id];
    this.burst(out, 'bandpass', 780 * f, 1.4, 0.05, 0.9 * g);
    this.burst(out, 'bandpass', 2300 * f, 5, 0.03, 0.5 * g, { delay: 0.004 });
    this.tone(410 * f, 0.07, { to: 330 * f, gain: 0.16 * g, out });
    this.burst(out, 'bandpass', 1500 * f, 3, 0.03, 0.25 * g, { delay: rand(0.07, 0.12) });
  }

  swap(to?: WeaponId, from?: WeaponId): void {
    const out = this.spot(null);
    if (!out) return;
    if (to === 'rpg' && this.sample('rpg_equip', out, 0.75)) return;
    if (from === 'rpg' && this.sample('rpg_stow', out, 0.7)) return;
    if (this.ctx && this.bank.play(this.ctx, 'gun_swap', out, { gain: 0.7, rate: this.pitch })) return;
    this.burst(out, 'bandpass', 1100, 0.8, 0.12, 0.2, { to: 2200, attack: 0.03 });
    this.burst(out, 'bandpass', 2800, 5, 0.025, 0.35, { delay: 0.12 });
  }

  melee(hit: boolean): void {
    const out = this.spot(null);
    if (!out) return;
    if (!this.ctx || !this.bank.play(this.ctx, 'melee_swing', out, { gain: 0.75, rate: this.pitch })) {
      this.burst(out, 'bandpass', 500, 1, 0.16, 0.6, { to: 1900, attack: 0.05 });
    }
    if (hit && (!this.ctx || !this.bank.play(this.ctx, 'melee_hit', out, { gain: 0.95, rate: this.pitch }))) {
      this.tone(130, 0.16, { to: 36, gain: 1.1, out });
      this.burst(out, 'lowpass', 1500, 0.7, 0.09, 1);
    }
  }

  whiz(at: Vector3): void {
    const out = this.spot(at, 40);
    if (!out) return;
    if (this.ctx && this.bank.play(this.ctx, 'bullet_whiz', out, { gain: 0.7, rate: this.pitch, detuneRange: 60 })) return;
    this.burst(out, 'bandpass', 4200, 7, 0.16, 0.8, { to: 1300, attack: 0.02 });
  }

  ricochet(at: Vector3, surface: SurfaceKind = 'concrete'): void {
    if (surface !== 'metal' && surface !== 'concrete' && surface !== 'asphalt') return;
    const out = this.spot(at, 45);
    if (!out) return;
    const gain = surface === 'metal' ? 0.65 : 0.48;
    if (this.ctx && this.bank.play(this.ctx, 'bullet_ricochet', out, { gain, rate: this.pitch, detuneRange: 90 })) return;
    this.tone(3100, 0.22, { to: 980, gain: gain * 0.45, out });
    this.burst(out, 'bandpass', 3200, 5, 0.14, gain * 0.5, { to: 1200 });
  }

  private lastImpact = 0;
  /** A bullet meets something, or comes out of it. Only where there is a recording. */
  impact(at: Vector3, surface: SurfaceKind): void {
    const now = performance.now();
    if (now - this.lastImpact < 45) return;
    const key = `impact_${surface === 'asphalt' ? 'concrete' : surface}`;
    if (!this.bank.has(key)) return;
    this.lastImpact = now;
    const out = this.spot(at, 38);
    if (out) this.sample(key, out, 0.55, 90);
  }

  private lastCry = 0;
  /** An animal calls, or takes fright. */
  cry(species: string, at: Vector3, fright: boolean): void {
    const now = performance.now();
    if (now - this.lastCry < (fright ? 900 : 4000)) return;
    const key = `animal_${species === 'white_tiger' ? 'tiger' : species}`;
    if (!this.bank.has(key)) return;
    this.lastCry = now;
    const out = this.spot(at, 60);
    if (out) this.sample(key, out, fright ? 0.9 : 0.55, 120);
  }

  laserLock(at: Vector3): void {
    const out = this.spot(at, 200);
    if (!out) return;
    out.gain.value = Math.max(out.gain.value, 0.3);
    if (this.ctx && this.bank.play(this.ctx, 'enemy_sniper_lock', out, { gain: 0.8, rate: this.pitch })) return;
    for (let i = 0; i < 3; i++) this.tone(1900, 0.045, { type: 'square', gain: 0.12, delay: i * 0.075, out });
  }

  // ------------------------------------------------------------------ movement

  hookLaunch(side: 'left' | 'right'): void {
    const out = this.spot(null);
    if (!out) return;
    if (this.ctx && this.bank.play(this.ctx, `harness_fire_${side}`, out, { gain: 0.85, rate: this.pitch })) return;
    this.burst(out, 'bandpass', 1300, 1.4, 0.09, 0.9, { to: 3600 });
    this.tone(side === 'left' ? 320 : 360, 0.08, { type: 'square', to: 90, gain: 0.16, out });
    this.burst(out, 'highpass', 5200, 1, 0.2, 0.12, { attack: 0.03 });
  }

  hookLatch(at: Vector3, surface: SurfaceKind = 'concrete'): void {
    const out = this.spot(at, 110);
    if (!out) return;
    out.gain.value = Math.max(out.gain.value, 0.35);
    this.sample('hook_claws_open', out, 0.5, 40);
    if (this.sample(surface === 'metal' ? 'hook_bite_steel' : 'hook_bite_concrete', out, 0.85, 40)) return;
    if (this.ctx && this.bank.play(this.ctx, 'harness_latch_concrete', out, { gain: 0.85, rate: this.pitch, detuneRange: 40 })) return;
    this.burst(out, 'bandpass', 2400, 3, 0.05, 1);
    this.tone(1240, 0.24, { type: 'triangle', to: 1180, gain: 0.2, out });
    this.tone(210, 0.09, { to: 80, gain: 0.6, out });
  }

  hookRelease(): void {
    const out = this.spot(null);
    if (!out) return;
    if (this.ctx && this.bank.play(this.ctx, 'harness_release', out, { gain: 0.7, rate: this.pitch })) return;
    this.burst(out, 'bandpass', 3000, 4, 0.05, 0.35, { to: 1500 });
  }

  gas(): void {
    const out = this.spot(null);
    if (!out) return;
    if (this.ctx && this.bank.play(this.ctx, 'harness_gas_burst', out, { gain: 0.85, rate: this.pitch, detuneRange: 30 })) return;
    this.burst(out, 'highpass', 2200, 0.7, 0.55, 0.75, { to: 5200, attack: 0.012 });
    this.burst(out, 'lowpass', 420, 0.8, 0.24, 0.9);
  }

  jet(at: Vector3): void {
    const out = this.spot(at, 60);
    if (!out) return;
    if (this.ctx && this.bank.play(this.ctx, 'enemy_jetpack', out, { gain: 0.85, rate: this.pitch })) return;
    this.burst(out, 'bandpass', 800, 0.6, 0.6, 0.9, { to: 2400, attack: 0.05 });
  }

  step(ground: SurfaceKind = 'concrete'): void {
    const out = this.spot(null);
    if (!out) return;
    if ((ground === 'wood' || ground === 'metal') && this.sample(`step_${ground}`, out, 0.45, 60)) return;
    if (this.ctx && this.bank.play(this.ctx, 'step_concrete', out, { gain: 0.45, rate: this.pitch, detuneRange: 60 })) return;
    this.burst(out, 'lowpass', rand(420, 640), 0.8, 0.06, 0.22);
    this.burst(out, 'highpass', 4600, 0.6, 0.05, 0.035, { delay: 0.012 });
  }

  /** A step through knee-deep water. */
  wade(): void {
    const out = this.spot(null);
    if (!out || this.sample('step_water', out, 0.5, 90)) return;
    this.burst(out, 'bandpass', rand(500, 800), 0.8, 0.22, 0.3, { to: 1500, attack: 0.04 });
    this.burst(out, 'highpass', 2600, 0.5, 0.2, 0.09, { delay: 0.05, attack: 0.03 });
  }

  /** `delay` seconds after the flash: the closer, the harder. */
  thunder(delay: number): void {
    setTimeout(() => {
      const out = this.spot(null);
      if (!out) return;
      const near = delay < 1.1;
      if (this.sample(near ? 'thunder_near' : 'thunder_far', out, near ? 0.9 : 0.7, 200)) return;
      if (near) this.burst(out, 'highpass', 900, 0.5, 0.5, 0.7, { to: 200 });
      this.burst(out, 'lowpass', near ? 420 : 170, 0.5, near ? 3 : 4.5, near ? 1.3 : 0.8, { to: 50, attack: near ? 0.01 : 0.5 });
    }, delay * 1000);
  }

  /** The hum of the street stops with a clunk, or comes back. */
  mains(on: boolean): void {
    const out = this.spot(null);
    if (!out || this.sample(on ? 'power_back' : 'power_cut', out, 0.8)) return;
    this.tone(on ? 60 : 118, on ? 0.7 : 1.1, { type: 'sawtooth', to: on ? 120 : 26, gain: 0.12, out });
    this.burst(out, 'lowpass', 700, 0.8, 0.12, 0.7, { to: 120 });
  }

  jump(): void {
    const out = this.spot(null);
    if (!out) return;
    if (this.ctx && this.bank.play(this.ctx, 'jump', out, { gain: 0.5, rate: this.pitch })) return;
    this.burst(out, 'bandpass', 700, 0.8, 0.09, 0.22, { to: 1300 });
  }

  land(speed: number): void {
    const out = this.spot(null);
    if (!out) return;
    const k = clamp(speed / 22, 0.2, 1);
    const key = speed > 13 ? 'land_hard' : 'land_soft';
    if (this.ctx && this.bank.play(this.ctx, key, out, { gain: 0.85 * k, rate: this.pitch })) return;
    this.tone(110, 0.13, { to: 40, gain: 0.8 * k, out });
    this.burst(out, 'lowpass', 900, 0.6, 0.1, 0.5 * k);
  }

  // ------------------------------------------------------------------ destruction

  shatter(surface: SurfaceKind, at: Vector3): void {
    const now = performance.now();
    if (now - this.lastShatter < 35) return;
    this.lastShatter = now;
    const out = this.spot(at, 80);
    if (!out) return;
    if (this.ctx && this.bank.play(this.ctx, `break_${surface}`, out, { gain: 0.9, rate: this.pitch, detuneRange: 45 })) return;
    if (surface === 'glass') {
      this.burst(out, 'highpass', 3800, 0.7, 0.32, 0.9);
      for (let i = 0; i < 7; i++) this.tone(rand(2400, 7600), rand(0.05, 0.2), { gain: 0.09, delay: rand(0.02, 0.45), out });
    } else if (surface === 'wood') {
      for (let i = 0; i < 4; i++) this.burst(out, 'bandpass', rand(500, 1500), 2, 0.07, 0.9, { delay: i * rand(0.02, 0.05) });
    } else if (surface === 'metal') {
      this.burst(out, 'bandpass', 1500, 1.2, 0.18, 0.8);
      for (const f of [410, 673, 1130]) this.tone(f * rand(0.95, 1.05), 0.5, { type: 'triangle', gain: 0.12, out });
    } else {
      this.tone(95, 0.3, { to: 32, gain: 1, out });
      this.burst(out, 'lowpass', 1500, 0.5, 0.5, 1.1, { to: 260 });
      for (let i = 0; i < 5; i++) this.burst(out, 'bandpass', rand(350, 1100), 2, 0.05, 0.4, { delay: rand(0.12, 0.6) });
    }
  }

  /** `kind` picks the recording; without one, the general explosion is pitched to suit. */
  explosion(at: Vector3, kind: BlastKind = 'lpg'): void {
    const big = kind === 'jeepney' || kind === 'train' || kind === 'truck' || kind === 'barge' || kind === 'rocket';
    const out = this.spot(at, big ? 260 : 190);
    if (!out) return;
    const name = { lpg: '', tricycle: 'vehicle_blast', jeepney: 'vehicle_blast', train: 'train_blast', grenade: 'sabog_blast', truck: 'vehicle_blast', genset: 'vehicle_blast', barge: 'vehicle_blast', rocket: 'rpg_blast' }[kind];
    const distant = at.distanceTo(this.ear) > 40;
    const key = kind === 'train' ? 'train_blast_single' : `${name}_${distant ? 'far' : 'close'}`;
    if (name && this.sample(key, out, 1, 30)) return;
    const rate = { lpg: 1, tricycle: 0.94, jeepney: 0.8, train: 0.74, grenade: 1.28, truck: 0.8, genset: 1, barge: 0.76, rocket: 0.9 }[kind];
    if (big) {
      // Weight under the hit, then sheet metal coming down.
      this.tone(86, 1.3, { to: 19, gain: 1.7, out });
      for (let i = 0; i < 6; i++) this.tone(rand(300, 900), rand(0.12, 0.3), { type: 'triangle', to: rand(200, 420), gain: 0.16, delay: rand(0.7, 2.1), out });
    }
    if (this.ctx && this.bank.play(this.ctx, 'explosion', out, { gain: 1, rate: this.pitch * rate, detuneRange: 30 })) return;
    out.connect(this.echo);
    this.tone(120, 0.9 / rate, { to: 22, gain: 1.8, out });
    this.burst(out, 'lowpass', 2600, 0.4, 1.3 / rate, 1.8, { to: 90 });
    this.burst(out, 'highpass', 1800, 0.5, 0.12, 1.1);
  }

  /** Plays a recording if it has been added to the sound bank. */
  private sample(key: string, out: AudioNode, gain: number, detuneRange = 0, fromPeak = false): boolean {
    return !!this.ctx && this.bank.play(this.ctx, key, out, { gain, rate: this.pitch, detuneRange, fromPeak });
  }

  // ------------------------------------------------------------------ grenades

  grenade(cue: 'draw' | 'pin' | 'throw' | 'cycle' | 'empty'): void {
    if (cue === 'empty') { this.dryFire(); return; }
    const out = this.spot(null);
    if (!out) return;
    const key = { draw: 'grenade_draw', pin: 'grenade_pin_pull', throw: 'grenade_throw', cycle: 'grenade_cycle' }[cue];
    if (cue === 'throw' && !this.sample('grenade_lever', out, 0.5)) {
      this.tone(2900, 0.09, { type: 'triangle', to: 2500, gain: 0.12, delay: 0.1, out });
    }
    if (this.sample(key, out, 0.8, 30)) return;
    if (cue === 'draw') this.burst(out, 'bandpass', 1300, 0.7, 0.16, 0.32, { to: 2600, attack: 0.03 });
    else if (cue === 'pin') {
      this.burst(out, 'bandpass', 3600, 5, 0.12, 0.4, { to: 5200, attack: 0.02 });
      this.tone(4100, 0.16, { type: 'triangle', gain: 0.12, delay: 0.13, out });
    } else if (cue === 'throw') this.burst(out, 'bandpass', 380, 0.9, 0.2, 0.7, { to: 1500, attack: 0.06 });
    else this.burst(out, 'bandpass', 2600, 6, 0.03, 0.4);
  }

  grenadeBounce(kind: GrenadeKind, at: Vector3, speed: number): void {
    const out = this.spot(at, 36);
    if (!out) return;
    const g = clamp(speed / 9, 0.15, 1);
    if (this.sample(`grenade_bounce_${kind}`, out, g, 50)) return;
    const f = { sabog: 500, usok: 850, kidlat: 1400 }[kind] * rand(0.95, 1.05);
    this.burst(out, 'bandpass', f * 1.6, 2, 0.03, 0.9 * g);
    this.tone(f, kind === 'sabog' ? 0.06 : 0.16, { type: 'triangle', to: f * 0.93, gain: 0.35 * g, out });
  }

  /** A smoke grenade opening up and pouring for `seconds`. */
  smoke(at: Vector3, seconds: number): void {
    const out = this.spot(at, 34);
    if (!out) return;
    if (this.sample('usok_full', out, 0.9)) return;
    this.tone(210, 0.09, { to: 70, gain: 0.8, out });
    this.burst(out, 'bandpass', 2600, 0.6, seconds, 0.5, { to: 1500, attack: 0.35 });
  }

  /** `near` 0..1 is how badly the player was caught by it. */
  flashbang(at: Vector3, near: number): void {
    const out = this.spot(at, 160);
    if (out && !this.sample(`kidlat_bang_${at.distanceTo(this.ear) > 30 ? 'far' : 'close'}`, out, 1)) {
      this.burst(out, 'highpass', 2200, 0.6, 0.1, 1.3);
      this.tone(150, 0.16, { to: 45, gain: 1.2, out });
    }
    if (near < 0.15) return;
    this.deaf = Math.max(this.deaf, near);
    const ring = this.spot(null);
    if (ring && !this.sample('kidlat_ear_ring', ring, 0.4 * near)) this.tone(3400, 2.6 * near + 0.6, { gain: 0.05 * near, out: ring });
  }

  // ------------------------------------------------------------------ bodies and loot

  /** The ground's part of a landing: steel booms, water slaps and rains back. `size` 0..1. */
  private underneath(out: AudioNode, ground: Ground, size: number, delay = 0): void {
    if (ground === 'metal') {
      this.tone(96 + (1 - size) * 70, 0.42, { type: 'triangle', to: 84 + (1 - size) * 60, gain: 0.55 * size + 0.12, delay, out });
      this.tone(233, 0.26, { to: 221, gain: 0.12, delay, out });
      this.burst(out, 'bandpass', 1150, 2.2, 0.16, 0.28, { delay });
    } else if (ground === 'water') {
      this.burst(out, 'highpass', 1500, 0.5, 0.13, 0.55 * size + 0.15, { to: 3600, delay });
      this.burst(out, 'bandpass', 520, 0.8, 0.3, 0.45 * size + 0.1, { to: 260, attack: 0.02, delay });
      for (let i = 0; i < 7; i++) this.tone(rand(900, 2300), 0.03, { to: rand(1500, 3200), gain: 0.03, delay: delay + rand(0.1, 0.45), out });
    }
  }

  /** A tank lets go: the crack, the fall of glass, then the roar of `volume` cubic metres. */
  tankBurst(at: Vector3, volume: number): void {
    const out = this.spot(at, 130);
    if (!out) return;
    const k = clamp(Math.log10(Math.max(10, volume)) / 3.6, 0.3, 1);
    if (this.sample(volume > 150 ? 'tank_burst_large' : 'tank_burst_small', out, 1.2, 40)) return;
    this.tone(70, 0.5, { to: 28, gain: 1.2 * k, out });
    this.burst(out, 'highpass', 3000, 0.6, 0.7, 1);
    for (let i = 0; i < 16; i++) this.tone(rand(1900, 7200), rand(0.05, 0.25), { gain: 0.08, delay: rand(0.05, 1.3), out });
    const long = 2 + 7 * k * k;
    this.burst(out, 'lowpass', 900, 0.5, long, 1.5 * k, { to: 110, attack: 0.25 });
    this.burst(out, 'bandpass', 1700, 0.4, long * 0.7, 0.55 * k, { to: 420, attack: 0.35 });
  }

  /** A hole in a tank: a tick and a hiss. */
  leak(at: Vector3): void {
    const out = this.spot(at, 45);
    if (!out) return;
    if (this.sample('tank_leak', out, 0.8, 80)) return;
    this.tone(rand(2600, 3600), 0.06, { gain: 0.14, out });
    this.burst(out, 'bandpass', 3200, 0.9, 0.8, 0.3, { to: 1900, attack: 0.02 });
  }

  /** Water falls on a floor. */
  drip(at: Vector3): void {
    const out = this.spot(at, 22);
    if (!out) return;
    if (this.sample('water_drip', out, 0.4, 150)) return;
    this.burst(out, 'bandpass', rand(1100, 2000), 0.7, 0.36, 0.13, { to: rand(700, 1300), attack: 0.1 });
    this.tone(rand(700, 1700), 0.03, { to: rand(1300, 2600), gain: 0.02, out });
  }

  /** Jaws. With somebody in them or without. */
  jaws(at: Vector3, caught: boolean): void {
    const out = this.spot(at, 60);
    if (!out) return;
    if (this.sample(caught ? 'shark_bite' : 'shark_snap', out, 1, 60)) return;
    if (!caught) {
      this.burst(out, 'lowpass', 420, 0.8, 0.3, 0.8, { to: 120, attack: 0.03 });
      this.burst(out, 'bandpass', 900, 0.6, 0.35, 0.3, { to: 2000, attack: 0.05 });
      return;
    }
    this.tone(120, 0.18, { to: 42, gain: 1, out });
    for (let i = 0; i < 5; i++) this.burst(out, 'bandpass', rand(700, 2300), 3, 0.05, 0.7, { delay: i * 0.035 });
    this.burst(out, 'lowpass', 900, 1.2, 0.25, 0.8, { to: 200, delay: 0.05 });
  }

  /** Somebody goes into the canal. */
  splash(at: Vector3): void {
    const out = this.spot(at, 60);
    if (out && !this.sample('fall_water', out, 1.2, 30, true)) this.underneath(out, 'water', 1);
  }

  /** Something wet lands. `size` 1 is a fistful. */
  splat(at: Vector3, size: number): void {
    const out = this.spot(at, 26);
    if (!out) return;
    const g = clamp(size, 0.3, 1.3);
    if (this.sample('gore_splat', out, 0.6 * g, 150)) return;
    this.burst(out, 'lowpass', 900, 1.4, 0.07, 0.5 * g, { to: 260 });
    this.burst(out, 'bandpass', 2100, 1.1, 0.05, 0.16 * g, { delay: 0.012, to: 700, attack: 0.008 });
    this.burst(out, 'bandpass', 620, 3, 0.09, 0.2 * g, { delay: 0.035, to: 300, attack: 0.02 });
  }

  /** A fighter hits the ground, `speed` m/s down. The recordings start before the body lands, so they play from the impact. */
  bodyFall(kind: BotKind, at: Vector3, ground: Ground, speed: number, first: boolean): void {
    const out = this.spot(at, 42);
    if (!out) return;
    const g = clamp(speed / 5, 0.45, 1.25) * (first ? 1 : 0.7);
    const key = ground === 'concrete' ? `fall_${kind}_concrete` : `fall_${ground}`;
    if (this.sample(key, out, g, 30, true)) {
      if (this.ctx) this.bank.play(this.ctx, 'fall_gear_settle', out, { gain: 0.4, rate: this.pitch, detuneRange: 40, delay: 0.3 });
      return;
    }
    // Well under the player's own rifle, so a fall never masks a fight.
    out.gain.value *= g * 0.6;
    this.underneath(out, ground, { enforcer: 1, raider: 0.7, marksman: 0.6 }[kind]);
    const heels = rand(0.11, 0.17);
    const cloth = (freq: number, dur: number, gain: number, delay: number): void => this.burst(out, 'bandpass', freq, 0.6, dur, gain, { to: freq * 0.5, attack: dur * 0.3, delay });
    if (kind === 'enforcer') {
      this.tone(92, 0.2, { to: 38, gain: 1, out });
      this.burst(out, 'lowpass', 620, 0.5, 0.13, 1);
      // Hard armor clattering, each plate a little later than the last.
      for (const d of [0.006, 0.03, 0.055]) {
        this.burst(out, 'bandpass', rand(1100, 2100), 3.5, 0.035, 0.45, { delay: d });
        this.tone(rand(300, 480), 0.06, { type: 'triangle', to: 250, gain: 0.16, delay: d, out });
      }
    } else if (kind === 'raider') {
      this.tone(118, 0.15, { to: 52, gain: 0.75, out });
      this.burst(out, 'lowpass', 850, 0.5, 0.1, 0.75);
      for (const d of [0.004, 0.04]) this.tone(rand(520, 760), 0.09, { type: 'triangle', to: 480, gain: 0.2, delay: d, out });
      // The jet pack winds down.
      if (first) this.tone(2300, 0.65, { to: 340, gain: 0.05, attack: 0.03, delay: 0.05, out });
    } else {
      this.tone(104, 0.17, { to: 46, gain: 0.6, out });
      this.burst(out, 'lowpass', 480, 0.5, 0.14, 0.7);
      cloth(1400, 0.24, 0.24, 0.01);
      this.tone(265, 0.06, { type: 'triangle', to: 215, gain: 0.26, delay: 0.035, out });
      cloth(900, 0.32, 0.12, 0.18);
    }
    // Gloves and heels, then the last of the gear.
    for (const d of [heels, heels + 0.045]) this.burst(out, 'lowpass', 1100, 0.7, 0.045, 0.4, { delay: d });
    cloth(2100, 0.12, 0.09, 0.42);
    this.burst(out, 'bandpass', 3600, 6, 0.02, 0.1, { delay: 0.55 });
  }

  /** Something tears loose from a falling fighter. Null for what has no recording of its own. */
  lootRelease(kind: 'armor' | 'grenades' | 'ammo' | null, at: Vector3): void {
    const out = this.spot(at, 28);
    if (!out || (kind && this.sample(`loot_${kind}_release`, out, 0.7, 40))) return;
    // Hook-and-loop tape, then a strap or stud giving way.
    this.burst(out, 'bandpass', 2700, 0.9, 0.12, 0.3, { to: 4200, attack: 0.03 });
    if (kind === 'ammo') this.tone(2650, 0.12, { type: 'triangle', to: 2500, gain: 0.1, delay: 0.1, out });
    else for (const d of kind === 'grenades' ? [0.1, 0.14] : [0.12]) this.burst(out, 'bandpass', 3100, 5, 0.02, 0.4, { delay: d });
  }

  /** Armor, ammunition or a medkit lands and bounces twice; the times match the bounces on screen. */
  lootDrop(kind: 'armor' | 'ammo' | 'health' | 'mega', at: Vector3, ground: Ground): void {
    const out = this.spot(at, 34);
    if (!out) return;
    this.sample('loot_ring_on', out, 0.35, 20);
    const key = { armor: `loot_armor_drop_${ground}`, ammo: `loot_ammo_can_${ground}`, health: `loot_health_drop_${ground}`, mega: `loot_health_drop_${ground}` }[kind];
    if (this.sample(key, out, 0.9, 30)) return;
    const hits = kind === 'armor' ? [[0, 1], [0.35, 0.45], [0.47, 0.55]] : [[0, 1], [0.3, 0.42], [0.4, 0.4]];
    for (const [d, g] of hits as [number, number][]) {
      this.underneath(out, ground, 0.55 * g, d);
      if (kind === 'armor') {
        // Dense and dead, like a paving tile wrapped in rubber.
        this.tone(142, 0.09, { to: 92, gain: 0.75 * g, delay: d, out });
        this.tone(rand(690, 740), 0.04, { type: 'triangle', to: 620, gain: 0.32 * g, delay: d, out });
        this.burst(out, 'bandpass', 1500, 1.2, 0.035, 0.6 * g, { delay: d });
      } else if (kind === 'ammo') {
        // A full steel box, with the rounds jolting inside.
        this.tone(242, 0.13, { type: 'triangle', to: 226, gain: 0.5 * g, delay: d, out });
        this.tone(97, 0.08, { to: 60, gain: 0.5 * g, delay: d, out });
        this.burst(out, 'bandpass', 1900, 2, 0.04, 0.6 * g, { delay: d });
        for (let i = 0; i < 4; i++) this.tone(rand(3100, 5400), 0.035, { gain: 0.05 * g, delay: d + rand(0.008, 0.07), out });
      } else {
        const low = kind === 'mega' ? 0.8 : 1;
        this.tone(205 * low, 0.07, { to: 120 * low, gain: 0.45 * g, delay: d, out });
        this.burst(out, 'bandpass', 950 * low, 1.4, 0.05, 0.6 * g, { delay: d });
      }
    }
    // The wire handle flops over.
    if (kind === 'ammo') this.burst(out, 'bandpass', 3300, 6, 0.02, 0.25, { delay: 0.47 });
  }

  /** One grenade lands, pin in. `bounce` counts from 0. */
  grenadeDrop(kind: GrenadeKind, at: Vector3, ground: Ground, bounce: number): void {
    const size = [1, 0.5, 0.25][bounce] ?? 0.2;
    const out = ground === 'concrete' && bounce > 0 ? null : this.spot(at, 32);
    if (out && bounce === 0) {
      this.sample('loot_ring_on', out, 0.35, 20);
      if (ground === 'concrete' && this.sample('loot_grenades_spill_concrete', out, 0.65, 30)) return;
    }
    if (out && ground !== 'concrete') this.underneath(out, ground, 0.4 * size);
    this.grenadeBounce(kind, at, 7 * size);
  }

  // ------------------------------------------------------------------ feedback

  hitMarker(head: boolean): void {
    if (this.ctx && this.bank.play(this.ctx, head ? 'hit_head' : 'hit_body', this.sfx, { gain: head ? 0.5 : 0.35 })) return;
    this.tone(head ? 2100 : 1500, 0.05, { type: 'triangle', gain: head ? 0.3 : 0.18 });
    if (head) this.tone(3150, 0.08, { gain: 0.16, delay: 0.015 });
  }

  /** The signature two-note bell on every elimination. */
  killChing(head: boolean): void {
    if (this.ctx && this.bank.play(this.ctx, head ? 'kill_bell_head' : 'kill_bell', this.sfx, { gain: 0.65 })) return;
    const base = head ? 1568 : 1319;
    for (const [m, g] of [[1, 0.3], [2.01, 0.13], [3.02, 0.06]] as const) this.tone(base * m, 0.34, { gain: g, delay: 0.02 });
    for (const [m, g] of [[1, 0.28], [2.01, 0.12], [2.76, 0.07]] as const) this.tone(base * 1.5 * m, 0.6, { gain: g, delay: 0.095 });
  }

  healthSurge(mega: boolean): void {
    if (this.ctx && this.bank.play(this.ctx, mega ? 'pickup_mega' : 'pickup_health', this.sfx, { gain: 0.7 })) return;
    const notes = mega ? [392, 523, 659, 784, 1047] : [523, 659, 784];
    notes.forEach((f, i) => {
      this.tone(f, 0.4, { gain: 0.17, attack: 0.02, delay: i * 0.055 });
      this.tone(f * 2, 0.3, { type: 'triangle', gain: 0.05, attack: 0.02, delay: i * 0.055 });
    });
    const out = this.spot(null);
    if (out) this.burst(out, 'bandpass', 600, 1, 0.5, 0.25, { to: 4200, attack: 0.1 });
  }

  ammo(rocket = false): void {
    if (rocket) this.sample('ammo_rocket_pickup', this.sfx, 0.7);
    if (this.ctx && this.bank.play(this.ctx, 'pickup_ammo', this.sfx, { gain: 0.7 })) return;
    this.reload('magIn', 'ar15');
    this.tone(660, 0.1, { type: 'triangle', gain: 0.12, delay: 0.05 });
  }

  grenadePickup(): void {
    const out = this.spot(null);
    if (out && this.sample('pickup_grenade', out, 0.75, 25)) return;
    this.grenade('draw');
  }

  /** Putting a plate in the vest, one sound for each thing the hand does. */
  armorCue(cue: ArmorCue | 'cancel' | 'empty'): void {
    const out = this.spot(null);
    if (!out) return;
    const key = {
      aside: 'armor_gun_aside', draw: 'armor_plate_draw', grip: 'armor_plate_grip', seat: 'armor_plate_seat', slide: 'armor_plate_slide', home: 'armor_plate_home', pat: 'armor_chest_pat',
      back: 'armor_hand_back', cancel: 'armor_equip_cancel', empty: 'armor_empty_deny',
    }[cue];
    if (cue === 'home') this.sample('armor_bar_fill', out, 0.45);
    if (this.sample(key, out, 0.85, 25)) return;
    const cloth = (freq: number, to: number, dur: number, gain: number, delay = 0): void => this.burst(out, 'bandpass', freq, 0.7, dur, gain, { to, attack: dur * 0.3, delay });
    const knock = (freq: number, gain: number, delay = 0): void => {
      this.tone(freq, 0.1, { to: freq * 0.5, gain, delay, out });
      this.burst(out, 'lowpass', freq * 5, 0.6, 0.06, gain * 0.8, { delay });
    };
    // Dense ceramic: short, dull and a little gritty.
    const ceramic = (gain: number, delay = 0): void => {
      this.tone(710, 0.045, { type: 'triangle', to: 640, gain, delay, out });
      this.tone(1630, 0.025, { gain: gain * 0.4, delay, out });
    };
    if (cue === 'aside') {
      cloth(1500, 700, 0.14, 0.2);
      this.burst(out, 'bandpass', 3400, 6, 0.03, 0.12, { delay: 0.1 });
    } else if (cue === 'draw') {
      cloth(1300, 3200, 0.2, 0.42);
      knock(160, 0.3, 0.17);
      ceramic(0.12, 0.17);
    } else if (cue === 'grip') {
      ceramic(0.12);
      ceramic(0.08, 0.06);
    } else if (cue === 'seat') {
      knock(210, 0.32);
      cloth(1700, 900, 0.1, 0.2, 0.01);
    } else if (cue === 'slide') cloth(2600, 1100, 0.16, 0.42);
    else if (cue === 'home') {
      knock(112, 0.95);
      ceramic(0.16);
      cloth(900, 400, 0.12, 0.4, 0.01);
    } else if (cue === 'pat') {
      knock(150, 0.45);
      cloth(1100, 600, 0.07, 0.2);
    } else if (cue === 'back') {
      cloth(1800, 1000, 0.08, 0.2);
      knock(240, 0.2, 0.04);
    } else if (cue === 'cancel') {
      cloth(2200, 900, 0.16, 0.3);
      knock(170, 0.25, 0.14);
    } else {
      knock(190, 0.25);
      knock(170, 0.2, 0.1);
    }
  }

  /** A round stopped by the plate. `broken` when that was the last of it. */
  armorHit(amount: number, broken: boolean): void {
    const out = this.spot(null);
    if (!out) return;
    const gain = clamp(amount / 16, 0.35, 1);
    if (broken) {
      if (this.sample('armor_break', out, 0.9, 20)) return;
      this.burst(out, 'highpass', 2400, 0.7, 0.22, 0.45, { to: 5200 });
      for (const [f, d] of [[1900, 0], [1460, 0.03], [2350, 0.07], [1180, 0.11]] as const) this.tone(f, 0.05, { type: 'triangle', to: f * 0.8, gain: 0.12, delay: d, out });
      this.tone(120, 0.2, { to: 50, gain: 0.6, out });
      return;
    }
    if (this.sample('armor_hit_plate', out, gain * 0.8, 30)) return;
    this.tone(820, 0.05, { type: 'triangle', to: 600, gain: gain * 0.2, out });
    this.burst(out, 'bandpass', 2900, 2, 0.05, gain * 0.35);
  }

  armorLow(): void {
    const now = performance.now() / 1000;
    if (now - this.lastArmorLow < 2.2) return;
    this.lastArmorLow = now;
    const out = this.spot(null);
    if (out) this.sample('armor_low', out, 0.65);
  }

  /** Picking a plate up: webbing, then a dull knock. */
  armor(): void {
    const out = this.spot(null);
    if (!out) return;
    if (this.ctx && this.bank.play(this.ctx, 'pickup_armor', this.sfx, { gain: 0.7 })) return;
    this.burst(out, 'bandpass', 2100, 0.8, 0.12, 0.3, { to: 900, attack: 0.02 });
    this.tone(190, 0.16, { to: 95, gain: 0.35, delay: 0.1 });
    this.tone(740, 0.2, { type: 'triangle', gain: 0.1, delay: 0.12 });
  }

  hurt(amount: number): void {
    const out = this.spot(null);
    if (!out) return;
    if (this.ctx && this.bank.play(this.ctx, 'hurt', out, { gain: clamp(amount / 30, 0.3, 1), rate: this.pitch })) return;
    this.tone(170, 0.14, { to: 60, gain: clamp(amount / 30, 0.3, 1), out });
    this.burst(out, 'bandpass', 1000, 0.8, 0.08, 0.5);
  }

  focus(on: boolean): void {
    if (this.ctx && this.bank.play(this.ctx, on ? 'focus_in' : 'focus_out', this.sfx, { gain: 0.7 })) return;
    if (on) {
      this.tone(880, 0.8, { to: 70, gain: 0.35, type: 'triangle' });
      this.tone(52, 1.1, { gain: 0.65, attack: 0.08 });
    } else {
      this.tone(90, 0.45, { to: 700, gain: 0.26, type: 'triangle' });
    }
  }

  medal(): void {
    if (this.ctx && this.bank.play(this.ctx, 'medal', this.sfx, { gain: 0.65 })) return;
    [784, 988, 1175, 1568].forEach((f, i) => this.tone(f, 0.5, { type: 'triangle', gain: 0.13, delay: i * 0.06 }));
  }

  ui(kind: 'move' | 'accept' | 'back'): void {
    if (this.ctx && this.bank.play(this.ctx, `ui_${kind}`, this.sfx, { gain: 0.45 })) return;
    this.tone(kind === 'accept' ? 720 : kind === 'back' ? 360 : 520, 0.05, { type: 'square', gain: 0.05 });
  }

  /** Plays a team-match or stage-reveal cue from the SFX bank with a subtle synth fallback. */
  matchCue(cue: MatchSound): void {
    if (this.ctx && this.bank.play(this.ctx, cue, this.sfx, { gain: MATCH_SOUND_GAIN[cue] })) return;
    if (cue === 'scoreboard_open' || cue === 'tdm_countdown_tick') {
      this.tone(cue === 'tdm_countdown_tick' ? 980 : 620, 0.04, { type: 'triangle', gain: 0.08 });
    } else if (cue === 'tdm_win' || cue === 'tdm_lead_taken' || cue === 'stage_reveal') {
      this.tone(523, 0.16, { type: 'triangle', to: 784, gain: 0.12 });
    } else if (cue === 'tdm_lose' || cue === 'tdm_lead_lost' || cue === 'tdm_lost_mate') {
      this.tone(392, 0.18, { type: 'triangle', to: 262, gain: 0.1 });
    }
  }

  horn(): void {
    if (this.ctx && this.bank.play(this.ctx, 'horn_jeepney', this.sfx, { gain: 0.6 })) return;
    // Jeepney horn for match start.
    for (const [f, d] of [[392, 0], [494, 0], [392, 0.22], [494, 0.22]] as const) this.tone(f, 0.17, { type: 'sawtooth', gain: 0.09, delay: d, attack: 0.012 });
  }

  /** Squelch around a radio line. */
  radioClick(open: boolean, volume: number): void {
    if (!this.ctx || this.ctx.state !== 'running') return;
    if (this.bank.play(this.ctx, open ? 'radio_open' : 'radio_close', this.radio, { gain: 0.7 * volume })) return;
    this.burst(this.radio, 'bandpass', open ? 1900 : 1300, 0.7, open ? 0.07 : 0.14, 0.5 * volume);
    this.tone(open ? 1250 : 900, 0.04, { type: 'square', gain: 0.1 * volume, out: this.radio });
  }

  /** Carrier hiss that sits under spoken radio lines. */
  radioBed(seconds: number, volume: number): void {
    if (!this.ctx || this.ctx.state !== 'running') return;
    const buf = this.bank.get('radio_bed');
    if (buf) {
      const t = this.ctx.currentTime;
      const src = this.ctx.createBufferSource();
      src.buffer = buf;
      src.loop = true;
      const g = this.ctx.createGain();
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(Math.max(0.08 * volume, 0.0002), t + 0.05);
      g.gain.setValueAtTime(Math.max(0.08 * volume, 0.0002), t + Math.max(0.06, seconds - 0.05));
      g.gain.exponentialRampToValueAtTime(0.0001, t + seconds + 0.02);
      src.connect(g).connect(this.radio);
      src.start(t);
      src.stop(t + seconds + 0.03);
      return;
    }
    this.burst(this.radio, 'highpass', 900, 0.5, seconds, 0.05 * volume, { attack: 0.05 });
  }

  /** Syllable-like chirps for browsers with no speech voices installed. */
  babble(text: string, base: number, volume: number): number {
    const words = text.split(/\s+/);
    let t = 0;
    for (const w of words) {
      const syl = clamp(Math.round(w.length / 2.6), 1, 4);
      for (let i = 0; i < syl; i++) {
        const f = base * rand(0.85, 1.25);
        this.tone(f, 0.085, { type: 'sawtooth', to: f * rand(0.8, 1.2), gain: 0.22 * volume, delay: t, attack: 0.012, out: this.ctx ? this.radio : undefined });
        t += 0.085;
      }
      t += 0.05;
    }
    return t;
  }

  get pitchScale(): number {
    return this.pitch;
  }
}
