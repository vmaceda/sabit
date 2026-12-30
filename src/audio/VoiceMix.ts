/** Who is talking, or null for nobody. */
export type Talker = 'announcer' | 'radio';

const db = (v: number): number => 10 ** (v / 20);

/** Levels in dB, times in seconds. The music masters sit near -12 LUFS and the commentator recordings near -20. */
export const MIX = {
  musicTrim: -6,
  voiceBoost: 5,
  duck: { announcer: -12, radio: -6 },
  /** Dip in the music where consonants live. */
  clarity: { hz: 2000, q: 0.7, db: -3 },
  sfxDuck: -3,
  attack: 0.15,
  /** Music stays down across gaps shorter than this. */
  hold: 0.6,
  release: 0.8,
} as const;

/** Keeps speech above the music: levels both, and lowers music and effects while someone talks. */
export class VoiceMix {
  /** Connect effects here. */
  readonly effects: GainNode;
  private readonly ctx: BaseAudioContext;
  private readonly musicLevel: GainNode;
  private readonly musicDuck: GainNode;
  private readonly clarity: BiquadFilterNode;
  private readonly voiceIn: GainNode;
  private readonly voiceLevel: GainNode;
  private readonly routed = new WeakSet<HTMLMediaElement>();
  private talking: Talker | null = null;

  constructor(ctx: BaseAudioContext, out: AudioNode) {
    this.ctx = ctx;
    this.effects = ctx.createGain();
    this.effects.connect(out);
    this.musicLevel = ctx.createGain();
    this.clarity = ctx.createBiquadFilter();
    this.clarity.type = 'peaking';
    this.clarity.frequency.value = MIX.clarity.hz;
    this.clarity.Q.value = MIX.clarity.q;
    this.clarity.gain.value = 0;
    this.musicDuck = ctx.createGain();
    this.musicLevel.connect(this.clarity).connect(this.musicDuck).connect(out);
    this.voiceIn = ctx.createGain();
    this.voiceIn.gain.value = db(MIX.voiceBoost);
    const limiter = ctx.createDynamicsCompressor();
    limiter.threshold.value = -4;
    limiter.knee.value = 0;
    limiter.ratio.value = 20;
    limiter.attack.value = 0.001;
    limiter.release.value = 0.08;
    this.voiceLevel = ctx.createGain();
    this.voiceIn.connect(limiter).connect(this.voiceLevel).connect(out);
  }

  input(bus: 'music' | 'voice'): AudioNode {
    return bus === 'music' ? this.musicLevel : this.voiceIn;
  }

  /** Sends a media element through the mix. False if the browser will not allow it. */
  route(el: HTMLMediaElement, bus: 'music' | 'voice'): boolean {
    if (this.routed.has(el)) return true;
    try {
      (this.ctx as AudioContext).createMediaElementSource(el).connect(this.input(bus));
    } catch {
      return false;
    }
    el.volume = 1;
    this.routed.add(el);
    return true;
  }

  /** Slider positions, 0..1. */
  setLevel(bus: 'music' | 'voice', level: number): void {
    const node = bus === 'music' ? this.musicLevel : this.voiceLevel;
    node.gain.setTargetAtTime(level * (bus === 'music' ? db(MIX.musicTrim) : 1), this.ctx.currentTime, 0.04);
  }

  talk(who: Talker | null): void {
    if (who === this.talking) return;
    this.talking = who;
    const wait = who ? 0 : MIX.hold;
    const time = who ? MIX.attack : MIX.release;
    this.glide(this.musicDuck.gain, who ? db(MIX.duck[who]) : 1, wait, time);
    this.glide(this.clarity.gain, who ? MIX.clarity.db : 0, wait, time);
    this.glide(this.effects.gain, who === 'announcer' ? db(MIX.sfxDuck) : 1, wait, time);
  }

  private glide(param: AudioParam, to: number, wait: number, time: number): void {
    const now = this.ctx.currentTime;
    const from = param.value;
    param.cancelScheduledValues(now);
    param.setValueAtTime(from, now);
    if (wait) param.setValueAtTime(from, now + wait);
    param.linearRampToValueAtTime(to, now + wait + time);
  }
}
