const MANIFEST_URL = './audio/sfx/manifest.json';
const BASE_URL = './audio/sfx/';

export interface PlayOpts {
  gain?: number;
  rate?: number;
  detuneRange?: number;
  loop?: boolean;
  /** Seconds into the recording to start from. */
  from?: number;
  /** Seconds to wait before it plays. */
  delay?: number;
}

/** Lazily loads sample-backed SFX listed in public/audio/sfx/manifest.json. */
export class SfxBank {
  private readonly buffers = new Map<string, AudioBuffer[]>();
  private readonly lastIndex = new Map<string, number>();
  private started = false;

  load(ctx: AudioContext): void {
    if (this.started) return;
    this.started = true;
    void this.fetchAll(ctx);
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
    src.start(ctx.currentTime + (opts.delay ?? 0), Math.min(opts.from ?? 0, buf.duration));
    return true;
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
      for (const file of files) {
        if (typeof file !== 'string' || !file || file.includes('..')) continue;
        jobs.push(this.loadOne(ctx, key, file));
      }
    }
    await Promise.allSettled(jobs);
  }

  private async loadOne(ctx: AudioContext, key: string, file: string): Promise<void> {
    try {
      const res = await fetch(`${BASE_URL}${file}`);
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
