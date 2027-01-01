export type WeaponId = 'kestrel' | 'ar15' | 'volk' | 'summit' | 'rpg';
export type FireMode = 'auto' | 'burst' | 'semi';

export interface WeaponDef {
  id: WeaponId;
  name: string;
  caliber: string;
  modes: FireMode[];
  rpm: number;
  damage: number;
  headMultiplier: number;
  /** Damage lost per metre beyond `falloffStart`. */
  falloffStart: number;
  falloffPerMetre: number;
  magazine: number;
  reserve: number;
  swapTime: number;
  /** Seconds from hip to sights. */
  adsTime: number;
  /** World FOV multiplier when aimed. */
  adsZoom: number;
  spreadHip: number;
  spreadAds: number;
  /** Extra spread at full run or in the air. Low = made for zip-lining. */
  spreadMove: number;
  spreadPerShot: number;
  recoilPitch: number;
  recoilYaw: number;
  /** Viewmodel kick distance in metres. */
  kick: number;
  projectileSpeed: number;
  /** Metres per second pushed into debris. */
  impulse: number;
  propDamage: number;
  /** Bodies a round may pass through. */
  penetration: number;
  /** How much cover it goes through, in centimetres of solid timber. See Cover.ts. */
  punch: number;
  mobility: number;
  tracer: string;
  rumble: [strong: number, weak: number, ms: number];
}

export const WEAPONS: Record<WeaponId, WeaponDef> = {
  kestrel: {
    id: 'kestrel', name: 'Kestrel 9', caliber: '9mm', modes: ['semi'], rpm: 440, damage: 34, headMultiplier: 2.2, falloffStart: 22, falloffPerMetre: 0.35,
    magazine: 17, reserve: Infinity, swapTime: 0.26, adsTime: 0.11, adsZoom: 0.86, spreadHip: 0.011, spreadAds: 0.0016, spreadMove: 0.008,
    spreadPerShot: 0.004, recoilPitch: 0.016, recoilYaw: 0.005, kick: 0.028, projectileSpeed: 330, impulse: 6, propDamage: 30, penetration: 0, punch: 16, mobility: 1.08,
    tracer: '#ffd08a', rumble: [0.35, 0.5, 60],
  },
  ar15: {
    id: 'ar15', name: 'AR-15', caliber: '5.56mm', modes: ['auto', 'burst', 'semi'], rpm: 760, damage: 27, headMultiplier: 2, falloffStart: 45, falloffPerMetre: 0.18,
    magazine: 30, reserve: 180, swapTime: 0.42, adsTime: 0.17, adsZoom: 0.74, spreadHip: 0.02, spreadAds: 0.0012, spreadMove: 0.02,
    spreadPerShot: 0.0022, recoilPitch: 0.0098, recoilYaw: 0.0045, kick: 0.02, projectileSpeed: 480, impulse: 9, propDamage: 34, penetration: 0, punch: 32, mobility: 1,
    tracer: '#ffc061', rumble: [0.4, 0.55, 55],
  },
  volk: {
    id: 'volk', name: 'Volk', caliber: '5.7mm', modes: ['auto'], rpm: 1080, damage: 18, headMultiplier: 1.8, falloffStart: 20, falloffPerMetre: 0.3,
    magazine: 50, reserve: 250, swapTime: 0.32, adsTime: 0.13, adsZoom: 0.84, spreadHip: 0.0125, spreadAds: 0.005, spreadMove: 0.003,
    spreadPerShot: 0.0011, recoilPitch: 0.0055, recoilYaw: 0.005, kick: 0.013, projectileSpeed: 400, impulse: 6, propDamage: 22, penetration: 0, punch: 21, mobility: 1.06,
    tracer: '#8af0ff', rumble: [0.25, 0.45, 40],
  },
  summit: {
    id: 'summit', name: 'Summit', caliber: '.338', modes: ['semi'], rpm: 68, damage: 135, headMultiplier: 2.5, falloffStart: 200, falloffPerMetre: 0,
    magazine: 6, reserve: 36, swapTime: 0.6, adsTime: 0.26, adsZoom: 0.8, spreadHip: 0.05, spreadAds: 0.0002, spreadMove: 0.03,
    spreadPerShot: 0.01, recoilPitch: 0.05, recoilYaw: 0.012, kick: 0.075, projectileSpeed: 760, impulse: 24, propDamage: 600, penetration: 3, punch: 95, mobility: 0.92,
    tracer: '#ff7a50', rumble: [1, 0.8, 190],
  },
  // One rocket in the tube and one on the back. Its blast is in Rockets.ts; `damage` is unused by the ray-swept rounds.
  rpg: {
    id: 'rpg', name: 'RPG', caliber: '85mm', modes: ['semi'], rpm: 80, damage: 0, headMultiplier: 1, falloffStart: 0, falloffPerMetre: 0,
    magazine: 1, reserve: 1, swapTime: 0.75, adsTime: 0.3, adsZoom: 0.8, spreadHip: 0.022, spreadAds: 0.0025, spreadMove: 0.02,
    spreadPerShot: 0.012, recoilPitch: 0.03, recoilYaw: 0.014, kick: 0.05, projectileSpeed: 70, impulse: 0, propDamage: 0, penetration: 0, punch: 0, mobility: 0.9,
    tracer: '#ffb070', rumble: [1, 1, 280],
  },
};

export const WEAPON_ORDER: WeaponId[] = ['ar15', 'volk', 'summit', 'kestrel', 'rpg'];
