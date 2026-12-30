import type { SettingsManager } from '../core/SettingsManager';
import { clamp } from '../core/math';
import type { ProceduralAudio } from './ProceduralAudio';

const MENU_TRACK = './audio/MainMenu.mp3';
const GAME_TRACKS = [
  './audio/game-1.mp3',
  './audio/game-2.mp3',
  './audio/game-3.mp3',
  './audio/game-4.mp3',
];

type MusicMode = 'stopped' | 'menu' | 'game';

/** Streams menu and random in-game music on demand with minimal memory overhead. */
export class MusicPlayer {
  private readonly el: HTMLAudioElement;
  private mode: MusicMode = 'stopped';
  private currentSrc = '';
  private lastGameIndex = -1;
  private ducked = false;
  private unlocked = false;

  constructor(private readonly settings: SettingsManager, private readonly audio: ProceduralAudio) {
    this.el = new Audio();
    this.el.preload = 'none';
    this.el.addEventListener('ended', () => {
      if (this.mode === 'game') this.playNextGameTrack();
    });
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) {
        this.el.pause();
      } else if (this.mode !== 'stopped' && this.unlocked) {
        void this.el.play().catch(() => {});
      }
    });
    settings.onChange((_, k) => {
      if (k === 'masterVolume' || k === 'musicVolume') this.syncVolume();
    });
    this.syncVolume();
  }

  /** Call on any user gesture so browsers allow playback to start. */
  unlock(): void {
    this.unlocked = true;
    this.audio.resume();
    this.syncVolume();
    if (this.mode !== 'stopped' && this.el.paused && !document.hidden) {
      void this.el.play().catch(() => {});
    }
  }

  playMenu(): void {
    this.ducked = false;
    this.syncVolume();
    if (this.mode === 'menu') {
      this.tryPlay();
      return;
    }
    this.mode = 'menu';
    this.el.loop = true;
    this.loadAndPlay(MENU_TRACK);
  }

  playGame(): void {
    this.ducked = false;
    this.syncVolume();
    this.mode = 'game';
    this.el.loop = false;
    this.playNextGameTrack();
  }

  setDucked(ducked: boolean): void {
    if (this.ducked === ducked) return;
    this.ducked = ducked;
    this.syncVolume();
  }

  private playNextGameTrack(): void {
    let idx = Math.floor(Math.random() * GAME_TRACKS.length);
    if (GAME_TRACKS.length > 1 && idx === this.lastGameIndex) {
      idx = (idx + 1 + Math.floor(Math.random() * (GAME_TRACKS.length - 1))) % GAME_TRACKS.length;
    }
    this.lastGameIndex = idx;
    const track = GAME_TRACKS[idx];
    if (track) this.loadAndPlay(track);
  }

  private loadAndPlay(src: string): void {
    if (this.currentSrc !== src) {
      this.currentSrc = src;
      this.el.src = src;
      this.el.currentTime = 0;
    }
    this.tryPlay();
  }

  private tryPlay(): void {
    if (!this.unlocked || document.hidden) return;
    void this.el.play().catch(() => {});
  }

  private syncVolume(): void {
    const { masterVolume, musicVolume } = this.settings.values;
    const level = clamp(musicVolume * (this.ducked ? 0.3 : 1), 0, 1);
    const mix = this.audio.mix;
    // Phones ignore the element's own volume, so the mix does the work wherever it can.
    if (mix?.route(this.el, 'music')) mix.setLevel('music', level);
    else this.el.volume = clamp(level * masterVolume, 0, 1);
  }
}
