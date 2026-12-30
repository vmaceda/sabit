export type Quality = 'ultra' | 'high' | 'medium';

export interface Settings {
  quality: Quality;
  motionBlur: boolean;
  /** Blood, wounds and flying parts. */
  gore: boolean;
  invertY: boolean;
  vibration: boolean;
  touchControls: 'auto' | 'on' | 'off';
  mouseSensitivity: number;
  stickSensitivity: number;
  stickDeadzone: number;
  fov: number;
  masterVolume: number;
  musicVolume: number;
  commentatorVolume: number;
  commentatorMuted: boolean;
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
}

export const QUALITY_PRESETS: Record<Quality, QualityPreset> = {
  ultra: {
    cascades: 3, shadowMapSize: 4096, shadowDistance: 170, fogSteps: 32, reflectionSteps: 28,
    pixelRatio: 2, msaa: 4, bloom: true, debrisCap: 180, particleCap: 1600, scopeResolution: 1024, cloudSteps: 18, motionBlur: true,
  },
  high: {
    cascades: 3, shadowMapSize: 2048, shadowDistance: 140, fogSteps: 20, reflectionSteps: 18,
    pixelRatio: 1.25, msaa: 2, bloom: true, debrisCap: 100, particleCap: 1000, scopeResolution: 768, cloudSteps: 11, motionBlur: true,
  },
  medium: {
    cascades: 2, shadowMapSize: 1024, shadowDistance: 90, fogSteps: 10, reflectionSteps: 0,
    pixelRatio: 1, msaa: 0, bloom: true, debrisCap: 50, particleCap: 500, scopeResolution: 512, cloudSteps: 0, motionBlur: false,
  },
};

const STORAGE_KEY = 'sabit.settings.v1';

const isTouchDevice = (): boolean => matchMedia('(pointer: coarse)').matches && navigator.maxTouchPoints > 0;

const defaults = (): Settings => ({
  quality: isTouchDevice() ? 'medium' : 'high',
  motionBlur: true,
  gore: true,
  invertY: false,
  vibration: true,
  touchControls: 'auto',
  mouseSensitivity: 1,
  stickSensitivity: 1,
  stickDeadzone: 0.14,
  fov: 88,
  masterVolume: 0.8,
  musicVolume: 0.7,
  commentatorVolume: 0.9,
  commentatorMuted: false,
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

  get preset(): QualityPreset {
    return QUALITY_PRESETS[this.values.quality];
  }

  get touchEnabled(): boolean {
    return this.values.touchControls === 'on' || (this.values.touchControls === 'auto' && isTouchDevice());
  }

  set<K extends keyof Settings>(key: K, value: Settings[K]): void {
    if (this.values[key] === value) return;
    this.values[key] = value;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(this.values));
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
      return clean as Partial<Settings>;
    } catch {
      return {};
    }
  }
}
