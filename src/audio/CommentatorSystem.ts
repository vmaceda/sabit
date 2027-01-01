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
    'Welcome to Manila! Hook up and hang on!',
    'Hooks hot, magazines full. Fight on!',
    'Rush hour just got violent. Let us go!',
    'Try not to embarrass yourselves in the first ten seconds.',
    'Hooks ready! Please, pretend you know what you are doing.',
  ],
  firstBlood: [
    'First blood! And the crowd on the platform goes wild!',
    'First blood! First on the board!',
    'First blood! Somebody finally remembered which button shoots.',
  ],
  double: ['Double kill!', 'Two down! Back to back!', 'Two kills! Should I call the newspapers?'],
  triple: [
    'Triple kill! Somebody call traffic control!',
    'Triple kill! Pure devastation!',
    'Three down! Even a broken clock hits twice a day.',
  ],
  multi: [
    'Multi kill! Absolutely ruthless!',
    'They cannot stop this one! Absolute rampage!',
    'Multi kill! Did you actually aim, or did your hand slip?',
  ],
  aerial: [
    'Straight off the zip line! Aerial ace!',
    'Shot at highway speed! In this city? Unheard of!',
    'Airborne! What a flying kill!',
    'Oh, airborne kill! Gravity must be taking the day off.',
  ],
  time: [
    'Time bent, target spent!',
    'Saw the bullet coming and shot first!',
    'Everything slows down, except the aim!',
    'Slowed down time and you still barely hit them.',
  ],
  focusStreak: [
    'Bullet time streak! Time itself has given up!',
    'Another bullet-time kill! Must be nice playing in slow motion.',
  ],
  demolition: [
    'Right through the wall! Demolitionist!',
    'Cover? What cover?',
    'Shot through the wall! Subtlety is clearly not your thing.',
  ],
  streak: [
    'Five without falling! Streaker!',
    'Unstoppable! Keep it rolling!',
    'Five in a row! Who replaced the bots with cardboard cutouts?',
  ],
  waveStart: [
    'Next wave inbound. Eyes on the rooftops!',
    'More of them! Heads up on the tracks!',
    'Here they come, by street and by sky!',
    'Next wave coming! Try aiming at them this time.',
  ],
  waveClear: [
    'Wave clear! Breathe, reload, repeat!',
    'Street swept! Spotless!',
    'That is a wave clear. Take a breather!',
    'Wave clear! Took you long enough.',
  ],
  low: [
    'Critical health! Get off the street!',
    'Hanging by a thread! Find a surge!',
    'Critical health! Bold strategy, catching bullets with your face.',
    'You are bleeding out! Maybe try dodging next time?',
  ],
  died: [
    'Down goes the challenger!',
    'That is the end of the line!',
    'And down you go! Truly inspiring.',
    'Did you forget how to aim, or was that a tactical nap?',
  ],
  over: [
    'Time! What a run!',
    'Final whistle! Check that scoreboard!',
    'Time is up! Let us never speak of that performance again.',
  ],
  marksman: [
    'Laser on the rooftops! Zip up and shut it down!',
    'Sniper on the roof! Please, stand still for them.',
  ],
  dmStart: [
    'Eight fighters, no friends! Go!',
    'Every fighter for themselves! Hooks hot!',
    'Every fighter for themselves! Good luck, you are going to need it.',
  ],
  tdmStart: [
    'Eagles against Crocs! Pick your side of the street!',
    'Two teams, one stage. Fight on!',
    'Two teams! Try shooting the ones in the other color.',
  ],
  leadTaken: [
    'We have a new leader!',
    'And they take the lead!',
    'You took the lead! Must be an error on the scoreboard.',
  ],
  leadLost: [
    'The lead is gone! Get it back!',
    'They have slipped behind!',
    'Lead lost! Shocking. Nobody saw that coming.',
    'They just passed you! Were you taking a coffee break?',
  ],
  tied: [
    'All square! Nothing in it!',
    'Dead level!',
    'All tied up! Both sides equally disappointing.',
  ],
  tenToGo: [
    'Ten kills from victory!',
    'Ten more and it is over!',
    'Ten kills left! Try not to choke at the finish line.',
  ],
  lastMinute: [
    'Sixty seconds! Leave nothing behind!',
    'Final minute!',
    'Sixty seconds left! Now would be a great time to start trying.',
  ],
  suddenDeath: [
    'Sudden death! Next kill wins!',
    'One kill decides it all!',
    'Sudden death! One lucky shot settles this mess.',
  ],
  victory: [
    'Victory! The crowd is on its feet!',
    'That is the match! What a team!',
    'You actually won! Color me shocked.',
  ],
  defeat: [
    'Not today! Rematch, anyone?',
    'Beaten, but what a fight!',
    'Defeat! Maybe try an easier hobby?',
  ],
  teamWipe: [
    'The whole team is down!',
    'Clean sweep of the street!',
    'Whole team wiped! At least you failed together.',
  ],
  savedMate: [
    'Saved a teammate! That is how you do it!',
    'Right on time for a friend!',
    'Saved a teammate! Do not expect a thank-you card.',
  ],
  stage_intramuros: ['Tonight, inside the old walls. Intramuros!'],
  stage_binondo: ['Lanterns, rain and rooftops. Binondo!'],
  stage_divisoria: ['The market is open late. Divisoria!'],
  stage_vigan: ['Cobbles and carriage doors. Vigan!'],
  stage_terraces: ['High in the Cordillera. The rice terraces!'],
  stage_palawan: ['Hook the cliffs, mind the water. Palawan!'],
  stage_laot: ['Nothing but planks between you and the sea. The stilt village!'],
  stage_abo: ['Ash in the air, fire on the hill. Welcome to Bicol!'],
} as const;

export type Cue = keyof typeof LINES;

const PRIORITY: Partial<Record<Cue, number>> = { matchStart: 9, died: 10, over: 10, firstBlood: 7, waveClear: 8, waveStart: 7, low: 8, multi: 7, triple: 6, focusStreak: 7,
  dmStart: 9, tdmStart: 9, leadTaken: 7, leadLost: 7, tied: 6, tenToGo: 8, lastMinute: 9, suddenDeath: 10, victory: 10, defeat: 10, teamWipe: 8, savedMate: 6,
  stage_intramuros: 9, stage_binondo: 9, stage_divisoria: 9, stage_vigan: 9, stage_terraces: 9, stage_palawan: 9, stage_laot: 9, stage_abo: 9,
};

const PLAYER_TAUNTS = [
  'Catch the next train, boss.', 'Next stop! That is your exit.', 'You call that a barricade?', 'Too slow! Try keeping up!', 'Keep the change.', 'Too slow. Stuck in rush hour traffic.',
  'I have had scarier jeepney rides.', 'Next customer, please.',
  'Watch the rooftops! Coming through!', 'Is that the best you have got?', 'Blink and you will miss me!', 'Do not bring armor to a grapple fight!',
];

const ENEMY_TAUNTS = {
  spot: ['Contact! On the wires!', 'There! Right on the line!', 'Target spotted, moving in!', 'I see you up there!', 'Up on the viaduct!'],
  suppress: ['Keep that head down!', 'Pin them down! Do not let them out!', 'Shred that cover!', 'Nowhere to hide, pal!', 'Flush them off the roof!'],
  hit: ['Direct hit! That one hurt!', 'Got a piece of that one!', 'Good hit, good hit!', 'Bullseye!'],
  kill: ['Target down. Game over!', 'That is how we do it in the metro.', 'Scratch one jumper!', 'Stay down next time!'],
  taunt: [
    'Come out and fight, coward!',
    'We have got you surrounded!',
    'Running will not save you!',
    'Nice swing! Now catch this!',
    'Reloading! Keep them pinned!',
    'You cannot hide up there forever!',
    'Move up! Cut off their escape!',
    'Is that the best hook you have got?',
    'Stay still so I can end this!',
    'Flanking left! Box them in!',
    'All units, converge on that rooftop!',
    'That armor will not hold much longer!',
    'Drop the grapple and face us!',
    'We own these streets!',
    'I am going to tear you apart, piece by piece!',
    'Run all you want! When I catch you, there will be nothing left!',
    'Your bones are going to snap under my boots!',
    'Bleed out in the dirt! Nobody is coming to save you!',
    'I can hear you breathing! You are dead meat!',
    'Drop your weapon and beg! It will not save your life!',
    'I am going to rip that grapple right out of your hands!',
    'Every bullet I put in you is going to hurt!',
    'Hide behind that wall! I will blast right through it and bury you!',
    'You are trapped! Tonight, I paint these streets red with you!',
  ],
} as const;

/**
 * Announcer, player and enemy radio share a single in-memory queue, so no two lines ever overlap.
 * Every line also drives a subtitle, and falls back to a synthesised radio babble when the browser has no voices.
 */
export class CommentatorSystem {
  onSubtitle: ((line: { text: string; who: Speaker; seconds: number }) => void) | null = null;
  /** Which map the fight is on: some lines only make sense on one. */
  place = 'manila';
  private queue: Line[] = [];
  private speaking: Line | null = null;
  private token = 0;
  private voices: SpeechSynthesisVoice[] = [];
  private lastText = '';
  private readonly cooldown = new Map<string, number>();
  private readonly synth: SpeechSynthesis | null = 'speechSynthesis' in window ? window.speechSynthesis : null;
  private manifest: Record<string, string> = {};
  private tauntManifest: Record<string, string> = {};
  private readonly voiceEl = new Audio();

  constructor(private readonly settings: SettingsManager, private readonly audio: ProceduralAudio, events: EventBus) {
    this.voiceEl.preload = 'none';
    void this.loadManifests();
    if (this.synth) {
      const load = (): void => { this.voices = this.synth?.getVoices() ?? []; };
      load();
      this.synth.addEventListener?.('voiceschanged', load);
    }
    settings.onChange((s, k) => {
      if ((k === 'commentatorMuted' && s.commentatorMuted) || (k === 'tauntMuted' && s.tauntMuted)) this.stop();
      if (k === 'masterVolume' || k === 'commentatorVolume' || k === 'tauntVolume') {
        if (this.speaking) {
          this.setVoiceVolume(this.speaking.who);
          const activeVol = this.speaking.who === 'announcer' ? s.commentatorVolume : s.tauntVolume;
          if (activeVol === 0) this.audio.mix?.talk(null);
        }
      }
    });
    events.on('botAlert', ({ reason, kind }) => {
      if (reason === 'spot' && kind === 'marksman' && this.ready('marksman', 40)) { this.cue('marksman'); return; }
      if (this.ready(`enemy-${reason}`, reason === 'kill' ? 0 : reason === 'taunt' ? 6 : 9) && this.ready('enemy', 4.2)) {
        const pool = ENEMY_TAUNTS[reason]
          .map((text, idx) => ({ text, idx }))
          .filter((entry) => this.place === 'manila' || !entry.text.includes('viaduct'));
        const chosen = pick(pool);
        this.say(chosen.text, 'enemy', reason === 'kill' ? 5 : 2, 1.6, `enemy_${reason}_${chosen.idx}`);
      }
    });
  }

  cue(name: Cue): void {
    const options = LINES[name];
    const idx = Math.floor(Math.random() * options.length);
    const text = options[idx] as string;
    const ttl = name.startsWith('stage_') || name === 'tdmStart' || name === 'dmStart' ? 5.5 : 2.6;
    this.say(text, 'announcer', PRIORITY[name] ?? 5, ttl, `${name}_${idx}`);
  }

  /** Announces a stage by ID when a matching stage_* cue exists. */
  stageCue(stageId: string): void {
    const key = `stage_${stageId}` as Cue;
    if (key in LINES) this.cue(key);
  }

  playerTaunt(): string {
    const eligible = PLAYER_TAUNTS.map((text, idx) => ({ text, idx })).filter((e) => e.text !== this.lastText);
    const chosen = pick(eligible.length ? eligible : PLAYER_TAUNTS.map((text, idx) => ({ text, idx })));
    this.say(chosen.text, 'player', 6, 1.2, `player_${chosen.idx}`);
    return chosen.text;
  }

  stop(): void {
    this.queue = [];
    this.token++;
    this.speaking = null;
    this.audio.mix?.talk(null);
    this.stopVoiceEl();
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
      this.audio.mix?.talk(null);
      this.stopVoiceEl();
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
    const radio = line.who === 'enemy';
    const done = (): void => {
      if (token !== this.token) return;
      this.token++;
      if (radio) this.audio.radioClick(false, volume);
      this.speaking = null;
      this.audio.mix?.talk(null);
    };
    if (volume > 0) this.audio.mix?.talk(line.who === 'announcer' ? 'announcer' : 'radio');
    if (radio) {
      this.audio.radioClick(true, volume);
      this.audio.radioBed(estimate, volume);
    }
    this.onSubtitle?.({ text: line.text, who: line.who, seconds: estimate + 0.9 });

    const clip = line.clipKey
      ? line.who === 'announcer'
        ? this.manifest[line.clipKey]
        : this.tauntManifest[line.clipKey]
      : undefined;
    if (clip) {
      const src = `./audio/${line.who === 'announcer' ? 'announcer' : 'taunts'}/${clip}`;
      this.playVoiceClip(src, volume, estimate, token, line, done);
      return;
    }

    this.speakFallback(line, volume, estimate, token, done);
  }

  private playVoiceClip(src: string, volume: number, estimate: number, token: number, line: Line, done: () => void): void {
    this.stopVoiceEl();
    const el = this.voiceEl;
    el.src = src;
    this.setVoiceVolume(line.who);
    el.onloadedmetadata = () => {
      if (token !== this.token) return;
      if (Number.isFinite(el.duration) && el.duration > 0) {
        this.onSubtitle?.({ text: line.text, who: line.who, seconds: el.duration + 0.6 });
      }
    };
    el.onended = () => {
      this.clearVoiceHandlers();
      done();
    };
    el.onerror = () => {
      this.clearVoiceHandlers();
      if (token !== this.token) return;
      this.speakFallback(line, volume, estimate, token, done);
    };
    void el.play().catch(() => {
      this.clearVoiceHandlers();
      if (token !== this.token) return;
      this.speakFallback(line, volume, estimate, token, done);
    });
    setTimeout(() => {
      if (token !== this.token) return;
      this.stopVoiceEl();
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

  private setVoiceVolume(who: Speaker): void {
    const { commentatorVolume, tauntVolume, masterVolume } = this.settings.values;
    const level = who === 'announcer' ? commentatorVolume : tauntVolume;
    const mix = this.audio.mix;
    if (mix?.route(this.voiceEl, 'voice')) mix.setLevel('voice', level);
    else this.voiceEl.volume = Math.min(1, level * masterVolume);
  }

  private stopVoiceEl(): void {
    this.clearVoiceHandlers();
    this.voiceEl.pause();
    this.voiceEl.currentTime = 0;
  }

  private clearVoiceHandlers(): void {
    this.voiceEl.onended = null;
    this.voiceEl.onerror = null;
    this.voiceEl.onloadedmetadata = null;
  }

  private async loadManifests(): Promise<void> {
    const [announcer, taunts] = await Promise.all([
      this.fetchManifest('./audio/announcer/manifest.json'),
      this.fetchManifest('./audio/taunts/manifest.json'),
    ]);
    this.manifest = announcer;
    this.tauntManifest = taunts;
  }

  private async fetchManifest(url: string): Promise<Record<string, string>> {
    try {
      const res = await fetch(url, { cache: 'no-cache' });
      if (!res.ok) return {};
      const raw: unknown = await res.json();
      if (typeof raw !== 'object' || raw === null || Array.isArray(raw)) return {};
      const clean: Record<string, string> = {};
      for (const [k, v] of Object.entries(raw)) {
        if (typeof v === 'string' && v && !v.includes('..')) clean[k] = v;
      }
      return clean;
    } catch {
      return {};
    }
  }

  private voiceFor(who: Speaker): SpeechSynthesisVoice | undefined {
    const local = this.voices.filter((v) => /^en/i.test(v.lang));
    const pool = local.length ? local : this.voices;
    const prefer: Record<Speaker, RegExp[]> = {
      announcer: [/Guy|Daniel|UK English Male|Aaron|Alex|David/i],
      enemy: [/Mark|Fred|Rishi|Ralph|George|Male/i],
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
