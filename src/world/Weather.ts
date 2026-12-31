import { Color } from 'three';
import { clamp, smoothstep } from '../core/math';
import type { Look, RGB } from './Look';

export type WeatherEvent = 'typhoon' | 'flood' | 'brownout';
/** What can happen on a map. */
export interface Climate { typhoon: boolean; flood: boolean; brownout: boolean }
export type WeatherCue = 'typhoon' | 'flood' | 'brownout' | 'powerBack' | 'stormOver';

/** Seconds: the sky takes this long to turn, the water to rise and to drain. */
const TURN = 16;
const RISE = 38;
const DRAIN = 45;
/** How deep the streets get, metres. */
export const DEEP = 0.34;

/** What happens when: start and end in seconds after the match began. */
export interface Spell { what: WeatherEvent; from: number; to: number }

const INDOORS = new Set(['megamall', 'ali_mall', 'glorietta', 'ocean_park']);
/** Open water, terraces and a rope village do not flood, and a volcano brings its own weather. */
const NO_FLOOD = new Set(['laot', 'palawan', 'terraces', 'treetops', 'mall_of_asia', 'binondo']);

export function climateOf(id: string): Climate {
  const inside = INDOORS.has(id);
  const typhoon = !inside && id !== 'abo';
  return { typhoon, flood: typhoon && !NO_FLOOD.has(id), brownout: id !== 'palawan' && id !== 'terraces' };
}
export const indoors = (id: string): boolean => INDOORS.has(id);

/** Plans one storm, with what comes with it, or a power cut where no storm gets in. Then a quiet spell, and it starts again. */
export function forecast(climate: Climate, seconds: number, random: () => number = Math.random): Spell[] {
  const out: Spell[] = [];
  const span = (a: number, b: number): number => a + (b - a) * random();
  let t = span(45, 85);
  while (t < seconds - 20) {
    if (climate.typhoon) {
      const end = t + span(115, 150);
      out.push({ what: 'typhoon', from: t, to: end });
      if (climate.flood) out.push({ what: 'flood', from: t + 22, to: end + 12 });
      // The wind takes the lines down.
      if (climate.brownout) { const cut = t + span(34, 60); out.push({ what: 'brownout', from: cut, to: cut + span(30, 45) }); }
      t = end + span(110, 170);
    } else if (climate.brownout) {
      const end = t + span(32, 48);
      out.push({ what: 'brownout', from: t, to: end });
      t = end + span(80, 140);
    } else break;
  }
  return out;
}

const CUES: Record<WeatherEvent, [WeatherCue | null, WeatherCue | null]> = { typhoon: ['typhoon', 'stormOver'], flood: ['flood', null], brownout: ['brownout', 'powerBack'] };

/** Runs the plan. Everything it changes is a number between 0 and 1. */
export class Weather {
  /** How far the storm has come. */
  storm = 0;
  /** How high the water stands, as a share of `DEEP`. */
  water = 0;
  /** What the lamps still get: 1 is all of it. */
  power = 1;
  onCue: ((cue: WeatherCue) => void) | null = null;
  /** Lightning: how bright, 0..1, and how many seconds until the thunder. */
  onStrike: ((delay: number) => void) | null = null;
  flash = 0;
  private spells: Spell[] = [];
  private begun = new Set<Spell>();
  private clock = 0;
  private strike = 5;
  private flicker: number[] = [];

  constructor(private readonly random: () => number = Math.random) {}

  begin(spells: Spell[]): void {
    this.spells = spells;
    this.begun.clear();
    this.clock = this.storm = this.water = this.flash = 0;
    this.power = 1;
    this.strike = 5;
    this.flicker = [];
  }

  /** True while anything is on its way in or out. */
  get stirring(): boolean { return this.storm > 0 || this.water > 0 || this.power < 1; }

  update(dt: number): void {
    if (dt <= 0) return;
    const { random } = this;
    const t = this.clock += dt;
    let [storm, wet, dark] = [false, false, null as Spell | null];
    for (const s of this.spells) {
      const on = t >= s.from && t < s.to;
      if (on && !this.begun.has(s)) { this.begun.add(s); const cue = CUES[s.what][0]; if (cue) this.onCue?.(cue); }
      else if (t >= s.to && this.begun.has(s)) {
        this.begun.delete(s);
        s.from = Infinity;
        const cue = CUES[s.what][1];
        if (cue) this.onCue?.(cue);
      }
      if (!on) continue;
      if (s.what === 'typhoon') storm = true;
      else if (s.what === 'flood') wet = true;
      else dark = s;
    }
    this.storm = clamp(this.storm + (storm ? dt : -dt) / TURN, 0, 1);
    this.water = clamp(this.water + (wet ? dt / RISE : -dt / DRAIN), 0, 1);
    this.power = dark ? this.fail(t - dark.from, dark.to - t) : 1;
    this.flash = Math.max(0, this.flash - dt * 5.5);
    const next = this.flicker[0];
    if (next !== undefined && (this.flicker[0] = next - dt) <= 0) { this.flicker.shift(); this.flash = 0.5 + random() * 0.5; }
    if (this.storm < 0.55) return;
    this.strike -= dt;
    if (this.strike > 0) return;
    this.strike = 5 + random() * 11;
    this.flash = 1;
    this.flicker = [0.09 + random() * 0.08, ...(random() < 0.6 ? [0.12 + random() * 0.2] : [])];
    this.onStrike?.(0.25 + random() ** 1.5 * 3);
  }

  /** The lights stutter, die, and stutter again when they come back. */
  private fail(since: number, left: number): number {
    if (since < 1.1) return since < 0.12 ? 0.2 : since < 0.3 ? 0.95 : since < 0.42 ? 0.1 : since < 0.8 ? 0.7 : 0.25;
    if (left < 0.7) return left > 0.55 ? 0.6 : left > 0.35 ? 0 : 0.8;
    return 0;
  }
}

// ------------------------------------------------------------------ what it looks like

const lum = (c: RGB): number => c[0] * 0.21 + c[1] * 0.72 + c[2] * 0.07;
const mixed = (a: RGB, b: RGB, t: number): RGB => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const hex = (a: string, b: string, t: number): string => `#${new Color(a).lerp(new Color(b), t).getHexString()}`;
const num = (a: number, b: number, t: number): number => a + (b - a) * t;

/** The same place under a typhoon: no sun, low racing cloud, air full of water. */
export function stormy(look: Look): Look {
  const s = look.sky;
  const day = (lum(s.zenith) + lum(s.mid) + lum(s.far) * 2) / 4;
  const grey = clamp(day * 0.62, 0.055, 0.42);
  const g = (k: number): RGB => [grey * k * 0.9, grey * k, grey * k * 1.06];
  const veil = `#${new Color(grey * 0.95, grey * 1.02, grey * 1.08).getHexString()}`;
  return {
    ...look,
    sun: { ...look.sun, color: hex(look.sun.color, '#b9c4cc', 0.8), power: look.sun.power * 0.17, hidden: true },
    sky: { ...s, zenith: g(0.62), mid: g(0.9), low: g(1.2), far: g(1.05), glow: g(0.25), cloudLit: g(1.35), cloudDark: g(0.42), cover: 0.97 },
    fill: { sky: hex(look.fill.sky, '#a9b7c0', 0.7), ground: hex(look.fill.ground, '#4e5350', 0.6), power: look.fill.power * 1.12 },
    air: { density: look.air.density * 1.7 + 0.005, ambient: g(0.95), sun: look.air.sun * 0.15, far: veil, farDensity: look.air.farDensity * 2.2 + 0.0035 },
    wet: 1,
    environment: look.environment * 0.95,
    grade: { gain: look.grade.gain.map((v) => num(v, 1, 0.5)) as RGB, lift: look.grade.lift, saturation: look.grade.saturation * 0.82, contrast: look.grade.contrast },
  };
}

/** The same place without electric light. Indoors that is most of the light there is. */
export function unlit(look: Look, inside: boolean): Look {
  const k = inside ? 0.42 : 0.86;
  return { ...look, fill: { ...look.fill, power: look.fill.power * k }, environment: look.environment * (inside ? 0.45 : 0.9), air: { ...look.air, ambient: look.air.ambient.map((v) => v * k) as RGB } };
}

export function mixLook(a: Look, b: Look, t: number): Look {
  if (t <= 0) return a;
  if (t >= 1) return b;
  const sky = { ...a.sky };
  for (const k of ['zenith', 'mid', 'low', 'far', 'glow', 'cloudLit', 'cloudDark'] as const) sky[k] = mixed(a.sky[k], b.sky[k], t);
  sky.cover = num(a.sky.cover, b.sky.cover, t);
  return {
    ...a, sky,
    sun: { ...a.sun, color: hex(a.sun.color, b.sun.color, t), power: num(a.sun.power, b.sun.power, t), ...(a.sun.hidden || (b.sun.hidden && t > 0.4) ? { hidden: true } : {}) },
    fill: { sky: hex(a.fill.sky, b.fill.sky, t), ground: hex(a.fill.ground, b.fill.ground, t), power: num(a.fill.power, b.fill.power, t) },
    air: { density: num(a.air.density, b.air.density, t), ambient: mixed(a.air.ambient, b.air.ambient, t), sun: num(a.air.sun, b.air.sun, t), far: hex(a.air.far, b.air.far, t), farDensity: num(a.air.farDensity, b.air.farDensity, t) },
    wet: num(a.wet, b.wet, t), environment: num(a.environment, b.environment, t),
    grade: { gain: mixed(a.grade.gain, b.grade.gain, t), lift: mixed(a.grade.lift, b.grade.lift, t), saturation: num(a.grade.saturation, b.grade.saturation, t), contrast: num(a.grade.contrast, b.grade.contrast, t) },
  };
}

export const eased = (t: number): number => smoothstep(0, 1, t);
