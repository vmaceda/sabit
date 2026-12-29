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
}

const LINES = {
  matchStart: ['Mabuhay, Manila! Sabit na, kapit lang!', 'Hooks hot, magazines full. Laban na!', 'Rush hour just got violent. Let us go!'],
  firstBlood: ['First blood! And the crowd on the platform goes wild!', 'First blood! Una sa listahan!'],
  double: ['Double kill!', 'Two down! Dalawa agad!'],
  triple: ['Triple kill! Somebody call traffic control!', 'Triple! Ang lupit!'],
  multi: ['Multi kill! Grabe naman!', 'They cannot stop this one! Absolute rampage!'],
  aerial: ['Straight off the zip line! Aerial ace!', 'Shot at highway speed! In this city? Unheard of!', 'Lipad! What a flying kill!'],
  time: ['Time bent, target spent!', 'Saw the bullet coming and shot first!', 'Everything slows down, except the aim!'],
  focusStreak: ['Bullet time streak! Time itself has given up!'],
  demolition: ['Right through the wall! Demolitionist!', 'Cover? What cover?'],
  streak: ['Five without falling! Streaker!', 'Unstoppable! Tuloy tuloy!'],
  waveStart: ['Next wave inbound. Eyes on the rooftops!', 'More of them! Heads up on the tracks!', 'Here they come, by street and by sky!'],
  waveClear: ['Wave clear! Breathe, reload, repeat!', 'Street swept! Malinis!', 'That is a wave clear. Merienda break!'],
  low: ['Critical health! Get off the street!', 'Hanging by a thread! Find a surge!'],
  died: ['Down goes the challenger!', 'Ay! That is the end of the line!'],
  over: ['Time! What a run!', 'Final whistle! Check that scoreboard!'],
  marksman: ['Laser on the rooftops! Zip up and shut it down!'],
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

  constructor(private readonly settings: SettingsManager, private readonly audio: ProceduralAudio, events: EventBus) {
    if (this.synth) {
      const load = (): void => { this.voices = this.synth?.getVoices() ?? []; };
      load();
      this.synth.addEventListener?.('voiceschanged', load);
    }
    settings.onChange((s, k) => {
      if ((k === 'commentatorMuted' && s.commentatorMuted) || (k === 'tauntMuted' && s.tauntMuted)) this.stop();
    });
    events.on('botAlert', ({ reason, kind }) => {
      if (reason === 'spot' && kind === 'marksman' && this.ready('marksman', 40)) { this.cue('marksman'); return; }
      if (this.ready(`enemy-${reason}`, reason === 'kill' ? 0 : 11) && this.ready('enemy', 5.5)) this.say(pick(ENEMY_TAUNTS[reason]), 'enemy', reason === 'kill' ? 5 : 2, 1.6);
    });
  }

  cue(name: Cue): void {
    this.say(pick(LINES[name]), 'announcer', PRIORITY[name] ?? 5, 2.6);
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

  private say(text: string, who: Speaker, priority: number, ttl: number): void {
    const s = this.settings.values;
    if (who === 'announcer' ? s.commentatorMuted : s.tauntMuted) return;
    // A big callout cuts across enemy chatter, but never across another announcer line.
    if (this.speaking && this.speaking.who === 'enemy' && priority >= 6) {
      this.token++;
      this.speaking = null;
      this.synth?.cancel();
    }
    this.queue.push({ text, who, priority, expires: performance.now() / 1000 + ttl });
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
    const radio = line.who !== 'announcer';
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
