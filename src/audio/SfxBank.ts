import { soundUrl } from './SoundPack';

const MANIFEST_URL = './audio/sfx/manifest.json';
const BASE_URL = './audio/sfx/';

export interface PlayOpts {
  gain?: number;
  rate?: number;
  detuneRange?: number;
  loop?: boolean;
  /** Skip the lead-in and start at the loudest moment. */
  fromPeak?: boolean;
  /** Seconds to wait before it plays. */
  delay?: number;
}

/** Lazily loads sample-backed SFX listed in public/audio/sfx/manifest.json. */
export class SfxBank {
  private readonly buffers = new Map<string, AudioBuffer[]>();
  private readonly lastIndex = new Map<string, number>();
  private readonly peaks = new WeakMap<AudioBuffer, number>();
  private started = false;
  private late: Record<string, string[]> = {};

  load(ctx: AudioContext): void {
    if (this.started) return;
    this.started = true;
    void this.fetchAll(ctx);
  }

  /** The sound of one place is long and only loaded once somebody is there. */
  want(ctx: AudioContext, key: string): void {
    const files = this.late[key];
    if (!files) return;
    delete this.late[key];
    for (const f of files) void this.loadOne(ctx, key, f);
  }

  has(key: string): boolean {
    const list = this.buffers.get(key);
    return !!list && list.length > 0;
  }

  get(key: string): AudioBuffer | null {
    const list = this.buffers.get(key);
    if (!list || list.length === 0) return null;
    if (list.length === 1) return list[0] ?? null;
    const prev = this.lastIndex.get(key) ?? -1;
    let idx = Math.floor(Math.random() * list.length);
    if (idx === prev) {
      idx = (idx + 1 + Math.floor(Math.random() * (list.length - 1))) % list.length;
    }
    this.lastIndex.set(key, idx);
    return list[idx] ?? null;
  }

  play(ctx: AudioContext, key: string, out: AudioNode, opts: PlayOpts = {}): boolean {
    if (ctx.state !== 'running') return false;
    const buf = this.get(key);
    if (!buf) return false;
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.loop = opts.loop ?? false;
    src.playbackRate.value = opts.rate ?? 1;
    if (opts.detuneRange) src.detune.value = (Math.random() * 2 - 1) * opts.detuneRange;
    const gain = opts.gain ?? 1;
    if (gain !== 1) {
      const g = ctx.createGain();
      g.gain.value = gain;
      src.connect(g).connect(out);
    } else {
      src.connect(out);
    }
    src.start(ctx.currentTime + (opts.delay ?? 0), opts.fromPeak ? this.peakAt(buf) : 0);
    return true;
  }

  /** Seconds to just before the loudest sample, worked out once for each recording. */
  private peakAt(buf: AudioBuffer): number {
    let at = this.peaks.get(buf);
    if (at === undefined) {
      const data = buf.getChannelData(0);
      let best = 0;
      let index = 0;
      for (let i = 0; i < data.length; i++) {
        const level = Math.abs(data[i] as number);
        if (level > best) { best = level; index = i; }
      }
      at = Math.max(0, index / buf.sampleRate - 0.012);
      this.peaks.set(buf, at);
    }
    return at;
  }

  private async fetchAll(ctx: AudioContext): Promise<void> {
    let manifest: Record<string, string[]>;
    try {
      const res = await fetch(MANIFEST_URL, { cache: 'no-cache' });
      if (!res.ok) return;
      const raw: unknown = await res.json();
      if (typeof raw !== 'object' || raw === null || Array.isArray(raw)) return;
      manifest = raw as Record<string, string[]>;
    } catch {
      return;
    }

    const jobs: Promise<void>[] = [];
    for (const [key, files] of Object.entries(manifest)) {
      if (!Array.isArray(files) || files.length === 0) continue;
      if (key.startsWith('amb_') && key !== 'amb_city' && key !== 'amb_drizzle') { this.late[key] = files.filter((f) => typeof f === 'string' && f && !f.includes('..')); continue; }
      for (const file of files) {
        if (typeof file !== 'string' || !file || file.includes('..')) continue;
        jobs.push(this.loadOne(ctx, key, file));
      }
    }
    await Promise.allSettled(jobs);
  }

  private async loadOne(ctx: AudioContext, key: string, file: string): Promise<void> {
    try {
      const res = await fetch(await soundUrl(`${BASE_URL}${file}`));
      if (!res.ok) return;
      const data = await res.arrayBuffer();
      const buf = await ctx.decodeAudioData(data);
      let list = this.buffers.get(key);
      if (!list) {
        list = [];
        this.buffers.set(key, list);
      }
      list.push(buf);
    } catch {
      // Missing or undecodable take: stay silent and fall back to procedural synth.
    }
  }
}
