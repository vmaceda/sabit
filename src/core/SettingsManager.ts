export type Quality = 'ultra' | 'high' | 'medium' | 'low';

export interface Settings {
  quality: Quality;
  motionBlur: boolean;
  /** Blood, wounds and flying parts. */
  gore: boolean;
  /** Storms, floods and power cuts in the middle of a match. */
  weather: boolean;
  /** Show the last kill again when a match is over. */
  replay: boolean;
  invertY: boolean;
  vibration: boolean;
  touchControls: 'auto' | 'on' | 'off';
  /** Off screen for as long as a controller is connected. */
  padHidesTouch: boolean;
  /** On phones: the view follows an enemy near the crosshair. */
  autoAim: boolean;
  /** On phones: shoots by itself while an enemy is in the crosshair. */
  autoFire: boolean;
  mouseSensitivity: number;
  stickSensitivity: number;
  stickDeadzone: number;
  fov: number;
  masterVolume: number;
  musicVolume: number;
  commentatorVolume: number;
  commentatorMuted: boolean;
  announcer: 'stadium' | 'titan' | 'siren';
  tauntVolume: number;
  tauntMuted: boolean;
}

export interface QualityPreset {
  cascades: number;
  shadowMapSize: number;
  shadowDistance: number;
  fogSteps: number;
  reflectionSteps: number;
  pixelRatio: number;
  msaa: number;
  bloom: boolean;
  debrisCap: number;
  particleCap: number;
  scopeResolution: number;
  /** Slices through the clouds; 0 paints them flat. */
  cloudSteps: number;
  motionBlur: boolean;
  /** Each part of the shadows is drawn anew every so many frames, sooner when the view turns away from it. */
  shadowEvery: number;
  /** How far the finer models of a stage reach, against the best. Below 1, far blocks are drawn in plain colours, all in one go. Taken when a stage is built. */
  detail: number;
  /** Relief and gloss pictures of a stage are kept at half size. Taken when a stage is loaded. */
  smallMaps: boolean;
  /** Stains, fading and fine grain on every wall and floor. */
  weathering: boolean;
}

export const QUALITY_PRESETS: Record<Quality, QualityPreset> = {
  ultra: {
    cascades: 3, shadowMapSize: 4096, shadowDistance: 170, fogSteps: 32, reflectionSteps: 28,
    pixelRatio: 2, msaa: 4, bloom: true, debrisCap: 180, particleCap: 1600, scopeResolution: 1024, cloudSteps: 28, motionBlur: true,
    shadowEvery: 1, detail: 1, smallMaps: false, weathering: true,
  },
  high: {
    cascades: 3, shadowMapSize: 2048, shadowDistance: 140, fogSteps: 20, reflectionSteps: 18,
    pixelRatio: 1.25, msaa: 2, bloom: true, debrisCap: 100, particleCap: 1000, scopeResolution: 768, cloudSteps: 14, motionBlur: true,
    shadowEvery: 2, detail: 1, smallMaps: false, weathering: true,
  },
  medium: {
    cascades: 2, shadowMapSize: 1024, shadowDistance: 90, fogSteps: 10, reflectionSteps: 0,
    pixelRatio: 1, msaa: 0, bloom: true, debrisCap: 50, particleCap: 500, scopeResolution: 512, cloudSteps: 0, motionBlur: false,
    shadowEvery: 2, detail: 0.8, smallMaps: false, weathering: true,
  },
  /** For phones. */
  low: {
    cascades: 2, shadowMapSize: 1024, shadowDistance: 60, fogSteps: 7, reflectionSteps: 0,
    pixelRatio: 1, msaa: 0, bloom: true, debrisCap: 35, particleCap: 350, scopeResolution: 384, cloudSteps: 0, motionBlur: false,
    shadowEvery: 2, detail: 0.6, smallMaps: true, weathering: false,
  },
};

const LADDER: readonly Quality[] = ['low', 'medium', 'high', 'ultra'];

const STORAGE_KEY = 'sabit.settings.v1';
/** Written along with the settings. Before 2 there was no Low, and phones were given Medium without asking. */
const SAVED = 2;

const isTouchDevice = (): boolean => matchMedia('(pointer: coarse)').matches && navigator.maxTouchPoints > 0;

const defaults = (): Settings => ({
  quality: isTouchDevice() ? 'low' : 'high',
  motionBlur: true,
  gore: true,
  weather: true,
  replay: true,
  invertY: false,
  vibration: true,
  touchControls: 'auto',
  padHidesTouch: true, autoAim: true, autoFire: false,
  mouseSensitivity: 1,
  stickSensitivity: 1,
  stickDeadzone: 0.14,
  fov: 88,
  masterVolume: 0.8,
  musicVolume: 0.7,
  commentatorVolume: 0.9,
  commentatorMuted: false,
  announcer: 'stadium',
  tauntVolume: 0.8,
  tauntMuted: false,
});

type Listener = (settings: Settings, changed: keyof Settings) => void;

export class SettingsManager {
  readonly values: Settings;
  private readonly listeners: Listener[] = [];

  constructor() {
    this.values = { ...defaults(), ...this.load() };
  }

  /** The best this machine turned out to manage. Never saved; choosing a quality by hand lifts it. */
  ceiling: Quality | null = null;

  /** The quality in use: the chosen one, or less on a machine that cannot keep up with it. */
  get running(): Quality {
    const { quality } = this.values;
    return this.ceiling && LADDER.indexOf(this.ceiling) < LADDER.indexOf(quality) ? this.ceiling : quality;
  }

  get preset(): QualityPreset {
    return QUALITY_PRESETS[this.running];
  }

  /** One quality down until the next choice. False when there is nothing lower. */
  stepDown(): boolean {
    const lower = LADDER[LADDER.indexOf(this.running) - 1];
    if (!lower) return false;
    this.ceiling = lower;
    for (const l of this.listeners) l(this.values, 'quality');
    return true;
  }

  /** A phone or tablet, or somebody who wants its controls anyway. */
  get handheld(): boolean {
    return isTouchDevice() || this.touchEnabled;
  }

  get touchEnabled(): boolean {
    return this.values.touchControls === 'on' || (this.values.touchControls === 'auto' && isTouchDevice());
  }

  set<K extends keyof Settings>(key: K, value: Settings[K]): void {
    const lifted = key === 'quality' && this.ceiling !== null;
    if (lifted) this.ceiling = null;
    if (this.values[key] === value && !lifted) return;
    this.values[key] = value;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...this.values, saved: SAVED }));
    } catch {
      // Private browsing or a sandboxed frame: settings simply last for this session.
    }
    for (const l of this.listeners) l(this.values, key);
  }

  onChange(listener: Listener): void {
    this.listeners.push(listener);
  }

  private load(): Partial<Settings> {
    try {
      const raw: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}');
      if (typeof raw !== 'object' || raw === null) return {};
      const base = defaults() as unknown as Record<string, unknown>;
      const clean: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(raw)) {
        if (k in base && typeof v === typeof base[k]) clean[k] = v;
      }
      if (!(String(clean.quality) in QUALITY_PRESETS)) delete clean.quality;
      if (!['stadium', 'titan', 'siren'].includes(String(clean.announcer))) delete clean.announcer;
      if ((raw as { saved?: unknown }).saved !== SAVED && clean.quality === 'medium' && isTouchDevice()) delete clean.quality;
      return clean as Partial<Settings>;
    } catch {
      return {};
    }
  }
}
