import type { EventBus } from '../core/EventBus';
import type { SettingsManager } from '../core/SettingsManager';
import { pick } from '../core/math';
import type { ProceduralAudio } from './ProceduralAudio';

export type Speaker = 'announcer' | 'enemy' | 'player';

interface Line {
  text: string;
  who: Speaker;
  priority: number;
  /** Stale callouts are worse than silence. */
  expires: number;
  clipKey?: string;
}

const LINES = {
  matchStart: [
    'Mabuhay, Maynila! Sabit na, kapit lang!',
    'Mainit na ang mga kawit, puno na ang bala. Laban na!',
    'Nag-iinit na ang rush hour sa kalsada. Sugod na!',
  ],
  firstBlood: [
    'First blood! Nagwawala na ang mga tao sa estasyon!',
    'First blood! Una sa listahan, ang bilis!',
  ],
  double: ['Double kill! Dalawa agad!', 'Dalawang bagsak! Walang takas!'],
  triple: ['Triple kill! Tawagin na ang traffic control!', 'Tatlong sunod! Ang lupit mo!'],
  multi: ['Multi kill! Grabe naman ito!', 'Walang makakapigil sa kanya! Sunod-sunod ang bagsak!'],
  aerial: [
    'Diretso mula sa kable! Aerial ace!',
    'Tira habang lumilipad sa ere! Sa lungsod na ito? Ang galing!',
    'Lipad! Anong klaseng tira sa hangin iyon!',
  ],
  time: [
    'Bumagal ang oras, tapos ang kalaban!',
    'Nakita ang bala at naunang bumaril!',
    'Lahat bumabagal, maliban sa asinta!',
  ],
  focusStreak: ['Sunod-sunod sa bullet time! Sumuko na ang oras!'],
  demolition: ['Tagos sa pader! Demolitionist!', 'Pader? Walang silbi ang taguan nila!'],
  streak: ['Lima nang walang bagsak! Streaker!', 'Walang tigil! Tuloy-tuloy lang ang banat!'],
  waveStart: [
    'Paparating na ang kasunod na alon. Bantayan ang mga bubong!',
    'Marami pa sila! Alerto sa riles ng tren!',
    'Ayan na sila, sa kalsada at sa himpapawid!',
  ],
  waveClear: [
    'Wave clear! Huminga, mag-reload, at banat ulit!',
    'Malinis ang kalsada! Walang natira!',
    'Tapos na ang alon! Merienda break muna!',
  ],
  low: ['Delikado na ang buhay mo! Umalis sa kalsada!', 'Nasa bingit ka na! Maghanap agad ng lunas!'],
  died: ['Bumagsak na ang lumalaban!', 'Ay! Dito na nagtatapos ang biyahe!'],
  over: ['Tapos na ang oras! Ang galing ng laban!', 'Huling pito na! Tingnan ang scoreboard!'],
  marksman: ['May laser sa mga bubong! Kumapit sa kable at patumbahin!'],
} as const;

export type Cue = keyof typeof LINES;

const PRIORITY: Partial<Record<Cue, number>> = { matchStart: 9, died: 10, over: 10, firstBlood: 7, waveClear: 8, waveStart: 7, low: 8, multi: 7, triple: 6, focusStreak: 7 };

const PLAYER_TAUNTS = [
  'Catch the next train, boss.', 'Para po! That is your stop.', 'You call that a barricade?', 'Bagal mo naman!', 'Keep the change.', 'Too slow. Must be EDSA traffic.',
  'I have had scarier jeepney rides.', 'Next customer, please.',
];

const ENEMY_TAUNTS = {
  spot: ['Contact! On the wires!', 'There! Nandyan siya!', 'Target spotted, moving in!', 'I see you, langaw!', 'Up on the viaduct!'],
  suppress: ['Keep that head down!', 'Pin them down! Huwag palabasin!', 'Shred that cover!', 'Nowhere to hide, pare!'],
  hit: ['Tinamaan! That one hurt!', 'Got a piece of that one!', 'Good hit, good hit!', 'Sapul!'],
  kill: ['Target down. Uwian na!', 'That is how we do it in the metro.'],
} as const;

/**
 * Announcer, player and enemy radio share a single in-memory queue, so no two lines ever overlap.
 * Every line also drives a subtitle, and falls back to a synthesised radio babble when the browser has no voices.
 */
export class CommentatorSystem {
  onSubtitle: ((line: { text: string; who: Speaker; seconds: number }) => void) | null = null;
  private queue: Line[] = [];
  private speaking: Line | null = null;
  private token = 0;
  private voices: SpeechSynthesisVoice[] = [];
  private lastText = '';
  private readonly cooldown = new Map<string, number>();
  private readonly synth: SpeechSynthesis | null = 'speechSynthesis' in window ? window.speechSynthesis : null;
  private manifest: Record<string, string> = {};
  private readonly announcerEl = new Audio();

  constructor(private readonly settings: SettingsManager, private readonly audio: ProceduralAudio, events: EventBus) {
    this.announcerEl.preload = 'none';
    void this.loadManifest();
    if (this.synth) {
      const load = (): void => { this.voices = this.synth?.getVoices() ?? []; };
      load();
      this.synth.addEventListener?.('voiceschanged', load);
    }
    settings.onChange((s, k) => {
      if ((k === 'commentatorMuted' && s.commentatorMuted) || (k === 'tauntMuted' && s.tauntMuted)) this.stop();
      if (k === 'masterVolume' || k === 'commentatorVolume') {
        this.announcerEl.volume = Math.min(1, s.commentatorVolume * s.masterVolume);
        this.audio.setRadioClipVolume(s.commentatorVolume);
      }
    });
    events.on('botAlert', ({ reason, kind }) => {
      if (reason === 'spot' && kind === 'marksman' && this.ready('marksman', 40)) { this.cue('marksman'); return; }
      if (this.ready(`enemy-${reason}`, reason === 'kill' ? 0 : 11) && this.ready('enemy', 5.5)) this.say(pick(ENEMY_TAUNTS[reason]), 'enemy', reason === 'kill' ? 5 : 2, 1.6);
    });
  }

  cue(name: Cue): void {
    const options = LINES[name];
    const idx = Math.floor(Math.random() * options.length);
    const text = options[idx] as string;
    this.say(text, 'announcer', PRIORITY[name] ?? 5, 2.6, `${name}_${idx}`);
  }

  playerTaunt(): string {
    const text = pick(PLAYER_TAUNTS.filter((t) => t !== this.lastText));
    this.say(text, 'player', 6, 1.2);
    return text;
  }

  stop(): void {
    this.queue = [];
    this.token++;
    this.speaking = null;
    this.stopAnnouncerEl();
    this.synth?.cancel();
  }

  /** Real-time pump: starts the next line and drops expired ones. */
  update(): void {
    const now = performance.now() / 1000;
    this.queue = this.queue.filter((l) => l.expires > now);
    if (this.speaking || this.queue.length === 0) return;
    this.queue.sort((a, b) => b.priority - a.priority);
    this.speak(this.queue.shift() as Line);
  }

  private say(text: string, who: Speaker, priority: number, ttl: number, clipKey?: string): void {
    const s = this.settings.values;
    if (who === 'announcer' ? s.commentatorMuted : s.tauntMuted) return;
    // A big callout cuts across enemy chatter, but never across another announcer line.
    if (this.speaking && this.speaking.who === 'enemy' && priority >= 6) {
      this.token++;
      this.speaking = null;
      this.synth?.cancel();
    }
    this.queue.push({ text, who, priority, expires: performance.now() / 1000 + ttl, clipKey });
    if (this.queue.length > 3) {
      this.queue.sort((a, b) => b.priority - a.priority);
      this.queue.length = 3;
    }
  }

  private speak(line: Line): void {
    this.speaking = line;
    this.lastText = line.text;
    const token = ++this.token;
    const s = this.settings.values;
    const volume = (line.who === 'announcer' ? s.commentatorVolume : s.tauntVolume) * s.masterVolume;
    const estimate = 0.6 + line.text.length * 0.062;
    const radio = true;
    const done = (): void => {
      if (token !== this.token) return;
      this.token++;
      if (radio) this.audio.radioClick(false, volume);
      this.speaking = null;
    };
    if (radio) {
      this.audio.radioClick(true, volume);
      this.audio.radioBed(estimate, volume);
    }
    this.onSubtitle?.({ text: line.text, who: line.who, seconds: estimate + 0.9 });

    const clip = line.who === 'announcer' && line.clipKey ? this.manifest[line.clipKey] : undefined;
    if (clip) {
      void this.playAnnouncerClip(clip, volume, estimate, token, line, done);
      return;
    }

    this.speakFallback(line, volume, estimate, token, done);
  }

  private async playAnnouncerClip(clip: string, volume: number, estimate: number, token: number, line: Line, done: () => void): Promise<void> {
    const url = `./audio/announcer/${clip}`;
    const duration = await this.audio.playRadioClip(url, this.settings.values.commentatorVolume, done);
    if (token !== this.token) {
      if (duration !== null) this.audio.stopRadioClip();
      return;
    }
    if (duration !== null) {
      if (Number.isFinite(duration) && duration > 0) {
        this.onSubtitle?.({ text: line.text, who: line.who, seconds: duration + 0.6 });
      }
      setTimeout(() => {
        if (token !== this.token) return;
        this.audio.stopRadioClip();
        done();
      }, (duration + 1.5) * 1000);
      return;
    }

    this.stopAnnouncerEl();
    const el = this.announcerEl;
    el.src = url;
    el.volume = Math.min(1, volume);
    el.onloadedmetadata = () => {
      if (token !== this.token) return;
      if (Number.isFinite(el.duration) && el.duration > 0) {
        this.onSubtitle?.({ text: line.text, who: line.who, seconds: el.duration + 0.6 });
      }
    };
    el.onended = () => {
      this.clearAnnouncerHandlers();
      done();
    };
    el.onerror = () => {
      this.clearAnnouncerHandlers();
      if (token !== this.token) return;
      this.speakFallback(line, volume, estimate, token, done);
    };
    void el.play().catch(() => {
      this.clearAnnouncerHandlers();
      if (token !== this.token) return;
      this.speakFallback(line, volume, estimate, token, done);
    });
    setTimeout(() => {
      if (token !== this.token) return;
      this.stopAnnouncerEl();
      done();
    }, (estimate * 2.2 + 2.5) * 1000);
  }

  private speakFallback(line: Line, volume: number, estimate: number, token: number, done: () => void): void {
    if (this.synth && this.voices.length > 0) {
      const u = new SpeechSynthesisUtterance(line.text);
      const profile = { announcer: { pitch: 0.85, rate: 1.16 }, enemy: { pitch: 0.45, rate: 1.22 }, player: { pitch: 1.05, rate: 1.08 } }[line.who];
      const voice = this.voiceFor(line.who);
      if (voice) { u.voice = voice; u.lang = voice.lang; }
      u.pitch = profile.pitch;
      u.rate = profile.rate * (0.62 + 0.38 * this.audio.pitchScale);
      u.volume = Math.min(1, volume);
      u.onend = done;
      u.onerror = done;
      this.synth.speak(u);
      // Some engines never fire `end`; do not let that jam the queue.
      setTimeout(() => {
        if (token !== this.token) return;
        this.synth?.cancel();
        done();
      }, (estimate * 1.8 + 1.5) * 1000);
    } else {
      const base = { announcer: 190, enemy: 115, player: 230 }[line.who];
      const t = this.audio.babble(line.text, base, volume);
      setTimeout(done, Math.max(t, estimate) * 1000);
    }
  }

  private stopAnnouncerEl(): void {
    this.audio.stopRadioClip();
    this.clearAnnouncerHandlers();
    this.announcerEl.pause();
    this.announcerEl.currentTime = 0;
  }

  private clearAnnouncerHandlers(): void {
    this.announcerEl.onended = null;
    this.announcerEl.onerror = null;
    this.announcerEl.onloadedmetadata = null;
  }

  private async loadManifest(): Promise<void> {
    try {
      const res = await fetch('./audio/announcer/manifest.json', { cache: 'no-cache' });
      if (!res.ok) return;
      const raw: unknown = await res.json();
      if (typeof raw !== 'object' || raw === null || Array.isArray(raw)) return;
      const clean: Record<string, string> = {};
      for (const [k, v] of Object.entries(raw)) {
        if (typeof v === 'string' && v && !v.includes('..')) clean[k] = v;
      }
      this.manifest = clean;
    } catch {
      // Missing or invalid manifest: fall back to browser speechSynthesis/babble.
    }
  }

  private voiceFor(who: Speaker): SpeechSynthesisVoice | undefined {
    const local = this.voices.filter((v) => /^(en|fil|tl)/i.test(v.lang));
    const pool = local.length ? local : this.voices;
    const prefer: Record<Speaker, RegExp[]> = {
      announcer: [/en[-_]PH/i, /Guy|Daniel|UK English Male|Aaron|Alex|David/i],
      enemy: [/fil|tl[-_]PH/i, /Mark|Fred|Rishi|Ralph|George|Male/i],
      player: [/Ryan|Tom|Christopher|US English|Samantha/i],
    };
    for (const re of prefer[who]) {
      const v = pool.find((x) => re.test(x.lang) || re.test(x.name));
      if (v) return v;
    }
    return pool[{ announcer: 0, enemy: 1, player: 2 }[who] % Math.max(1, pool.length)];
  }

  private ready(key: string, seconds: number): boolean {
    const now = performance.now() / 1000;
    if ((this.cooldown.get(key) ?? -Infinity) + seconds > now) return false;
    this.cooldown.set(key, now);
    return true;
  }
}
