# SABIT

**[Play it in your browser](https://vmaceda.github.io/sabit/)**

*Kapit lang.* A first-person shooter for the browser: twin zip-line hooks, bullet time, and destructible battlegrounds across the Philippines, starting with a Metro Manila block built around an LRT viaduct. The district, vehicles and guns are built in code. The hook, launchers, grenades, train, wrecks, ropes and explosions are made in Blender.

## Run it

Needs Node 20.19+ or 22.12+ and a browser with WebGL 2.

```bash
npm install
npm run dev
```

Then open the address Vite prints. For a static build, `npm run build` type-checks the project and writes it to `dist/`; `npm run preview` serves that folder.

## Put it online

`.github/workflows/pages.yml` builds the game and serves it on GitHub Pages after every push to `main`. In a fork, turn it on once under **Settings > Pages > Source: GitHub Actions**.

## Releases

`.github/workflows/release.yml` turns every push to `main` into a numbered [release](https://github.com/vmaceda/sabit/releases) (v1.0.1, v1.0.2 and so on) with a zip ready for itch.io. To start a new series, change `version` in `package.json`: 1.1.0 gives v1.1.1 next. The store page's text, pictures and settings are in [`itch/`](itch/).

## Modes

- **Wave Survival**: endless waves, one life.
- **Team Deathmatch**: Eagles against Crocs, 6 v 6. First team to 50 kills, or most after ten minutes.
- **Deathmatch**: you against seven others. First to 25 kills, or most after eight minutes.
- **Score Attack**: five minutes, unlimited respawns.

The two deathmatches move around. Each new match is either Manila or one of three places that are laid out afresh every time. The solo modes stay in Manila.

- **Intramuros**: a walled city, in late gold light or after rain.
- **Vigan**: brick houses with tiled roofs around a bell tower, at noon or dusk.
- **Binondo**: shop streets with lit signs and a canal, at blue hour or on a rainy night. Falling into the canal costs up to 20 health, never the last of it, and puts you back on the nearest street.

In these three places fighters wear local outfits, with their team colour worked into the cloth and plates. Supply trucks, generators, tour vans, delivery trucks, the canal barge and a few of Vigan's timber stacks can be blown up; each leaves its own wreck, and houses nearby shed dust and roof tiles.

Every one of these stages has a number, shown on the pause menu. "Copy link to this stage" gives an address that builds the same one again: `?stage=intramuros&seed=8`. `vigan` and `binondo` work the same way. `?stage=manila` keeps every match in Manila.

Every other fighter is a computer-controlled bot; there is no online play.

## Controls

| Action | Keyboard and mouse | Xbox gamepad | Touch |
| --- | --- | --- | --- |
| Move / look | WASD / mouse | Left stick / right stick | Left thumb / drag on the right |
| Sprint | Shift | L3, or push the stick fully | Push the thumb fully |
| Fire / aim | Left click / right click | RT / LT | Fire / Aim (toggle) |
| Left hook / right hook | Q / E | LB / RB | Left hook / Right hook |
| Jump, or gas burst in the air | Space | A | Jump gas |
| Slide, or cut both lines | C or Ctrl | B | Slide cut |
| Bullet Time | F | D-pad up | Focus |
| Grenade: hold to aim, let go to throw | G | Hold View | Hold throw |
| Scoreboard, in a deathmatch | Hold Tab | Tap View | Hold Scores |
| Change grenade | H, or wheel while holding | Y while holding | Next type |
| Tactical strike | V or middle click | R3 | Strike |
| Reload | R | X | Reload |
| Swap weapon | X, wheel, or 1 to 4 | Y (next), D-pad right (previous) | Swap |
| Put on an armor plate (keep holding for more) | Z | Hold Y | Armor |
| Fire mode | B | D-pad left | Not mapped |
| Taunt | T | D-pad down | Taunt |
| Pause | Esc or P | Start | Pause icon |
| Frame rate counter | F3 | | |

Movement tips:

- **Hold** a hook button to release when you let go. **Tap** it to stay latched until the next tap.
- Fire both hooks to surge between them. Pull back on the move control to stop reeling and swing.
- Strikes hit harder the faster you are moving.
- Vehicles and trains take damage. Below a quarter of their health they burn, then blow up and can set off whatever is next to them.
- Kills in the air, headshots and airborne taunts refill the Focus meter.

Every enemy drops something when they go down, more often what you are short of. Walk near it to pick it up; if you are full, it stays on the ground for a while.

| Drop | What you get |
| --- | --- |

On phones and tablets, Settings has auto aim (on at first), auto fire (off at first) and hiding the touch controls while a controller is connected (on at first). Graphics start on Low there: fewer and simpler far-off models, and shadows drawn in turns.
| Green cross | 35 health |
| Big amber cross (rare) | 100 health, up to 150 |
| Violet plate | An armor plate to carry, up to 3. You start with one |
| Blue ammo box | Two magazines for every gun |
| Grenade | One more of the grenade shown |

Armor plates do nothing until you put them on. Press Z (hold Y, or tap Armor) and the left hand pushes a plate into your vest for 50 armor, up to 100. Armor takes 65% of each hit while it lasts. It takes about two seconds, and the armor counts from the moment the plate is pushed home. Firing, aiming, reloading, swapping, striking or a grenade breaks it off, and you keep the plate.

Grenades (cleared waves add one of each):

| Grenade | What it does |
| --- | --- |
| Sabog | Blast. Breaks cover and does triple damage to vehicles. |
| Usok | Smoke screen for about 13 seconds. Enemies cannot see through it. |
| Kidlat | Flash. Blinds enemies who can see it, and you too if you are looking at it. |

## Use your own weapon models

1. Put the file in `public/models/`, for example `public/models/ar15.glb`.
2. List it in `CUSTOM_WEAPONS` at the top of `src/main.ts`:

   ```ts
   const CUSTOM_WEAPONS: Partial<Record<WeaponId, string>> = { ar15: 'models/ar15.glb' };
   ```

Weapon IDs are `kestrel`, `ar15`, `volk` and `summit`.

If a model needs adjusting, or you want to try one from the browser console, call the hook directly:

```js
sabit.weapons.factory.registerCustomGLB('ar15', 'models/ar15.glb', { scale: 0.01 });
```

It also accepts `position` (a `Vector3`) and `rotation` (an `Euler`).

Model conventions:

- Units are metres, the muzzle points towards **-Z**, and the origin sits at the top of the pistol grip.
- These node names are picked up if present: `muzzle`, `eject`, `sight` (the eye line when aiming), and `slide`, `bolt`, `mag` (animated parts).
- The gloved hands stay in place, posed for the built-in gun. If your grip sits elsewhere, adjust that gun in `src/weapons/HandGrips.ts`. A custom Summit loses the magnified scope picture, because the lens belongs to the built-in model.
- Draco and Meshopt compression are not set up, so export uncompressed geometry.

## Where things live

| Folder | Contents |
| --- | --- |
| `src/core` | Renderer and post-processing, physics, settings, events |
| `src/input` | Keyboard, mouse, gamepad, touch and rumble |
| `src/world` | District builder, procedural materials, destruction, atmosphere, navigation |
| `src/player` | Movement, zip lines, hip launchers, bullet time |
| `src/weapons` | Weapon stats, procedural models, projectiles, handling |
| `src/fx` | Particles, explosions, scorch marks, and the loader for everything made in Blender |
| `src/ai` | Enemy behaviour, bodies and ragdolls |
| `src/audio` | Recorded and synthesised sound, commentator and taunts |
| `src/game` | Game modes, scoring, medals, pickups |
| `src/ui` | HUD, menus, touch controls |

Jeepneys (colours, routes, names, seats, hood horses) are the `fleet` list in `src/world/ManilaDistrictBuilder.ts`; the tricycles (colours, association, unit number, name) are just below it.

Quality presets (shadows, fog, reflections, debris limits) are in `src/core/SettingsManager.ts`, and weapon balance is in `src/weapons/WeaponDefs.ts`. If the frame rate drops, the game lowers its render resolution before anything else; switching Graphics quality to Medium is the next step.

Voices use the browser's speech engine, so they vary by device. Subtitles always show.

## Blender kit

[`blender-kit/`](blender-kit/) holds character sheets, PBR textures, depth maps, parallax plates and a Blender script in the look of the game, with prompts for Gemini and Blender MCP, plus a guide to all the sound effects. The game loads nothing from that folder. It uses lighter copies in `src/assets/`: the hook, launcher and grenades with their finishes baked to textures, the train cars, wrecks, ropes, burnt ground and the simulated explosions.

## License

Copyright © 2027 Victor Maceda (`vmaceda`). All Rights Reserved.

Using, copying, modifying, distributing, or deploying the source code or assets requires purchasing a paid license. See [`LICENSE`](LICENSE) for full terms and licensing contact details.
