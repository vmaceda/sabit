import './ui/style.css';
import { Physics } from './core/Physics';
import { loadBlastAssets } from './fx/BlastAssets';
import { loadCityAssets } from './world/CityAssets';
import { Game } from './game/Game';
import { loadHands } from './weapons/HandRig';
import type { WeaponId } from './weapons/WeaponDefs';

/**
 * Optional: drop .glb files into /public/models and list them here to replace the procedural guns.
 * See the README for the model conventions. Example: { ar15: 'models/ar15.glb' }
 */
const CUSTOM_WEAPONS: Partial<Record<WeaponId, string>> = {};

declare global {
  interface Window {
    /** Console and modding handle. */
    sabit?: Game;
  }
}

const byId = (id: string): HTMLElement => document.getElementById(id) as HTMLElement;

/** Carries settings and best scores over from the game's working title. */
function adoptOldSaves(): void {
  const old = 'arenacore-manila.';
  try {
    for (const key of Object.keys(localStorage).filter((k) => k.startsWith(old))) {
      const renamed = `sabit.${key.slice(old.length)}`;
      if (localStorage.getItem(renamed) === null) localStorage.setItem(renamed, localStorage.getItem(key) ?? '');
      localStorage.removeItem(key);
    }
  } catch {
    // Storage is blocked: nothing to carry over.
  }
}

/** Score Attack used to be saved as "deathmatch", which is now a mode of its own. */
function adoptScoreAttackBest(): void {
  const old = 'sabit.best.deathmatch';
  const key = 'sabit.best.scoreattack';
  try {
    const saved = localStorage.getItem(old);
    if (saved === null) return;
    localStorage.setItem(key, String(Math.max(Number(saved) || 0, Number(localStorage.getItem(key)) || 0)));
    localStorage.removeItem(old);
  } catch {
    // Storage is blocked: nothing to carry over.
  }
}

async function boot(): Promise<void> {
  const screen = byId('boot');
  const label = byId('boot-text');
  try {
    adoptOldSaves();
    adoptScoreAttackBest();
    const [physics] = await Promise.all([Physics.create(), loadHands(), loadBlastAssets(), loadCityAssets()]);
    label.textContent = 'Laying out the streets';
    // Let the label paint before the synchronous world build.
    await new Promise((r) => setTimeout(r, 40));
    const game = new Game(byId('view'), byId('ui'), physics);
    window.sabit = game;
    for (const [id, url] of Object.entries(CUSTOM_WEAPONS)) {
      game.weapons.factory.registerCustomGLB(id as WeaponId, url).catch((e: unknown) => console.warn(`Could not load custom model for ${id}`, e));
    }
    game.run();
    screen.classList.add('done');
    setTimeout(() => screen.remove(), 700);
  } catch (e) {
    console.error(e);
    screen.classList.add('failed');
    label.textContent = 'The game could not start. It needs WebGL 2 and WebAssembly: update your browser, turn on hardware acceleration, then reload.';
  }
}

void boot();
