# SABIT Blender kit

Character sheets, PBR textures, depth maps, parallax plates and a Blender script for the look of SABIT. The images were rendered in Blender Cycles from geometry and noise. No AI image model or stock photo was used.

Start with `gemini/GEMINI_PROMPTS.md` for Blender, or `gemini/SOUND_PROMPTS.md` for sound effects. Sounds for the hook, ropes, grenades and explosions are in `gemini/GEAR_SOUND_PROMPTS.md`; armour, falling enemies and dropped loot are in `gemini/LOOT_SOUND_PROMPTS.md`. Stages, their props and team matches are in `gemini/STAGE_SOUND_PROMPTS.md`.

| Folder | What is in it |
| --- | --- |
| `characters/` | A 4K sheet per fighter, clean transparent views (front, three-quarter, side, back) and the three fighters in the street |
| `textures/` | Thirty-one seamless 2K sets, plus a labelled board for each, and `crater_decal` with alpha. Street, armour and blast sets repeat every 2 m; the four `weapon_` sets every 6 or 12 cm; rope 4 cm, wire rope 3 cm, forged steel and grenade enamel 12 cm; armour plate 12 cm, pack cloth 5 cm, webbing 15.24 cm, ammo can paint 24 cm, cartridge brass 3 cm |
| `weapons/` | A 4K sheet per gun (Kestrel 9, AR-15, Volk, Summit), clean transparent views, all four in one scene, and a `.glb` model of each. `hands_left.glb` and `hands_right.glb` are the gloved hands, with a bone for every finger joint |
| `gear/` | 4K sheets for the grappling hook, its hip launcher, ropes and cable, and the three grenades (Sabog, Usok, Kidlat); clean transparent views, two in-scene shots and `.glb` models |
| `loot/` | 4K sheets for the armour, the armour equip animation, the ammunition, and the armour, grenade and ammo drops; clean transparent views, animation `stages/`, moving `previews/`, two in-scene shots and `.glb` models |
| `effects/` | 4K sheets for the vehicle explosion, train explosion and grenade blast; both explosions in the city; numbered `stages/`; `flipbooks/` and `vdb/` (see below) |
| `stages/` | One folder per location for the random stages. `intramuros/blockout/` holds step 1 of 8: a sheet of every block, a sheet of one finished stage with routes, bases and hook points, the plan as data (`modules.json`, `stage_2.json`) and `blockout.blend`. `blender/sabit_stage.py` builds the shapes; `blender/export_stage.mjs` writes the plan of any seed from the game itself |
| `textures/` for Intramuros | `adobe_block`, `cobble_wet`, `clay_roof_tile` (2 m a repeat) and `capiz_shell` (64 cm, 8 by 8 panes). `boards/intramuros_3x3.jpg` shows each one repeated. For the finished blocks there are also `lime_plaster`, `dark_timber`, `rampart_grass` and `leaf_cards` (leaves with alpha, one image). Extra masks: `cobble_wet_puddle_mask` (where water stands), `capiz_shell_light_mask` (multiply a warm lamp color by it for lit windows at night), and `moss_mask` for stone and roof. Three decals with alpha: `cobble_crater_decal`, `cobble_scorch_decal` and `wall_spall_decal`. Made by `blender/generate_intramuros_textures.py` |
| `stages/intramuros/` | Steps 3 and 4 of 8: `module_sheet.jpg` (17 finished blocks), `prop_sheet.jpg` (18 props), `closeups.jpg`, and `blocks_and_props.blend` with all of them ready to use. `blender/sabit_intramuros.py` builds them on the game's plan: `si.block(ss.module(mods, "arcade"))`, `si.prop("kalesa")`, or a whole stage from `stage_2.json` |
| `stages/intramuros/environment_sheet.jpg`, `looks.json`, `sky/` | The look, for `late_gold` and `after_rain`. Build a stage, then `import sabit_look as sl; sl.look('intramuros', 'late_gold')` sets the sky, sun, haze, moving cloud shadows, wet ground, exposure and 24 fps motion blur from `looks.json`. `sky/` holds, per time: `_sky.hdr` and `_sky.jpg` (4096 x 2048, north in the middle, east to the right; the sun itself is a separate lamp), `_cloud_shadow.png` and `_cloud_map.png` (seamless; the map has thickness, top height and detail in red, green and blue), `_clouds.vdb` (the real volume, `sl.clouds(place, time)`) and `.cube` (32-point grade, used after AgX: `python grade.py apply intramuros late_gold in.png out.png`). `generate_sky.py`, `clouds_to_vdb.py` and `grade.py` in `blender/` make them again after you edit `looks.json`. |
| `vehicles/` | `jeepney.glb` and `lrt_car.glb`, the two things that blow up, and `tricycle.glb` |
| `depth/` | Depth for each turnaround, gun and gear item, the street, the group shots and both explosions (16-bit PNG and 8-bit JPG; white is near), plus normals for the turnarounds and gear |
| `parallax/` | Five layers with alpha, `plates.json` with their distances, the flat composite and a moving preview |
| `parallax_vehicle_blast/`, `parallax_train_blast/` | The same for each explosion: foreground, wreck, fire, city and sky on separate plates |
| `parallax_loot/`, `parallax_equip/` | Dropped loot in the flooded street, and the armour plate held up in first person, each split into plates |
| `parallax_intramuros/` | Intramuros after rain, 2 m above the street: foreground, street, gate, far buildings, clouds and sky. Each plate is 3840 x 2160 with 20% extra on every side, and carries on behind the nearer ones. Colours are finished, so set Blender's view transform to `Standard` |
| `parallax_vigan/` | The same for Vigan: seed 2 at noon, north-east to the watch tower. Set the view transform to `Standard` |
| `parallax_binondo/` | The same for Binondo: seed 10 at blue hour, north over the steel bridge to the red gate. Set the view transform to `Standard` |
| `parallax_divisoria/`, `parallax_abo/` | The same for Divisoria (seed 2 at night, north past the market hall) and Abo (seed 6 at noon, north-west to the watch tower) |
| `stages/intramuros/explosion_sheet.jpg`, `blast/` | Step 5 of 8: the supply truck and the generator cart blown up beside a house. `blast/` has the eight numbered stages of each, one shot in the finished street, and both wrecks as `.glb` (one hull and five torn panels, lying where they fell). `blender/sabit_stage_blast.py` runs the whole event: see *Explosions* |
| `stages/intramuros/characters/` | Step 6 of 8: local outfits for the three fighters. A 4K sheet each, clean views, `in_street.jpg`, `game_models.jpg`, and `maps/` with 2K textures for the game's own UVs. `blender/sabit_outfits.py` holds the outfits and `textures/outfit_patterns/` the patterns: see *Outfits* |
| `stages/intramuros/*.glb`, `props/`, `textures/`, `stage.json`, `stage.blend` | Step 8 of 8: game models. 16 blocks, 6 pieces that go between and around them, 18 props and 8 texture sets, 7.8 MB in all. `stage.json` lists them with sockets, sizes, looks, palette and the plans of seeds 1 to 100. `stage.blend` is seed 2, ready to open: see *Game models* |
| `handoff/` | Work for Gemini in Antigravity: `START_HERE.md` (setup on your PC), `RULES.md`, one prompt for each new stage (Blender MCP), and `voices/` with 92 new announcer lines (Voicebox MCP) |
| `stages/vigan/` | The second stage, built in Antigravity from its prompt and checked here. Sheets of blocks, props and look, `vigan.blend`, and the untextured models in `glb/`. The game models are the `.glb` files beside them, with `props/`, `textures/` and `stage.json`: 17 blocks, 4 pieces, 13 props and 7 texture sets, 6.1 MB. New textures: `vigan_brick`, `whitewash_peeling`, `cobble_dry`, `narra_wood`. `explosion_sheet.jpg` and `blast/` hold its explosions, `characters/` the sheets, views and game maps of its three outfits |
| `stages/binondo/` | The third stage, built in Antigravity from its prompt and checked here. Sheets of blocks, props and look, `binondo.blend`, and Gemini's own untextured models in `glb/`. The game models are the `.glb` files beside them, with `props/`, `textures/` and `stage.json` (100 layouts, street lights, two looks). `explosion_sheet.jpg` and `blast/` hold its explosions, `characters/` the sheets, views and game maps of its three outfits. `ss.build("binondo", seed=2)` puts one together |
| `blender/sabit_streets.py`, `sabit_chinatown.py`, `render_binondo_fronts.py` | The new look of Binondo: painted shophouses with open shops, grilles, balconies, cables, poles and lantern strings; the gate, bridges and Chinese signs, all with invented names. `render_binondo_fronts.py` models the sixteen shop fronts and sixteen windows, and `generate_binondo_textures.py` packs them into `textures/shop_front` and `textures/window_wall`. The game models are up to date; the module, prop, environment, stage and explosion sheets, `renders/` and `binondo.blend` still show the old streets with English signs |
| `stages/intramuros/stage_sheet.jpg` | Step 7 of 8: three stages from seeds 2, 4 and 6, from above with bases, routes, hook points and the longest sight lines, and at eye level |
| `stages/vigan/stage_sheet.jpg` | The same for Vigan, seeds 2, 5 and 10. `stages/binondo/`, `stages/divisoria/` and `stages/abo/` have theirs |
| `blender/generate_city_textures.py` | Concrete, pavers, painted and galvanised steel and broken concrete for Metro Manila. `pack` writes the game's copies to `src/assets/city`, `walled` those of Intramuros |
| `blender/pack_stage.mjs` | Packs the finished Vigan or Binondo models (for `intramuros`, only the supply truck and the generator) for the game: one `.glb`, the textures and the block plan go to `src/`. Run `node blender-kit/blender/pack_stage.mjs vigan` after changing a model. It needs the glTF-Transform packages, which are not part of the game's own install |
| `blender/pack_pictures.py` | Shrinks finished outfits (`outfits vigan`) and blast sheets (`blast truck`) to the pictures the game loads |
| `depth/intramuros_*`, and the same for `vigan`, `binondo`, `divisoria` and `abo` | Step 7 of 8: depth (16-bit `.png` and `.jpg`, white is near) and camera normals for the wide view, the street view and the block sheet. The `.json` beside each gives near and far in metres |
| `stages/divisoria/` | The fourth stage: a night market round an open hall. Built in Antigravity from its prompt, then rebuilt here by `blender/sabit_divisoria.py`. The same set as Binondo: sheets of blocks, props, look, explosion and stages, `divisoria.blend`, `renders/`, `blast/`, `characters/`, and the game models with `stage.json`. `glb/` is Gemini's first, untextured version |
| `stages/abo/` | The fifth stage: a town half buried in ash, with its watch tower, lava cracks and the volcano behind it. Made by `blender/sabit_abo.py`, with the same set of sheets and models. New textures: `volcanic_ash`, `lava_rock`, `ash_dusted_yero`, `scorched_plaster` |
| `stages/laot/`, `palawan/`, `terraces/`, `megamall/`, `ali_mall/`, `glorietta/`, `mall_of_asia/`, `ocean_park/`, `manila_zoo/`, `treetops/`, `bgc/` | The later stages, each made by its own `blender/sabit_<place>.py`: blocks and props as `.glb`, 2K textures, both skies and `looks.json`. `module_sheet.jpg`, `prop_sheet.jpg` and `environment_sheet.jpg` where they are finished |
| `blender/stage_sheets.py` | Pictures and contact sheets for a stage: `python stage_sheets.py abo blocks DIR`, then `props`, `look`, `sheets` and `blend`. A new stage module needs only a `SHEET` with its titles and cameras |
| `blender/sabit_vehicles.py` | The delivery truck, the evacuation bus and the gas tank trailer |
| `stages/laot/`, `stages/palawan/`, `stages/terraces/` | A stilt village over the sea, beaches between limestone cliffs, and rice terraces in the mountains: 17 blocks, closing pieces, a skyline, breakable props and vehicles as `.glb`, `textures/` for the game, `characters/maps/` (three outfits), `stage.json`, and the plans they follow (`blockout/`, `brief.json`, `looks.json`, `sky/`). Made by `blender/sabit_laot.py`, `sabit_palawan.py`, `sabit_terraces.py` and `sabit_wild.py`; the textures by `blender/generate_wild_textures.py`. Their stage, character, explosion and depth sheets are still to be made |
| `stages/megamall/`, `stages/ali_mall/`, `stages/glorietta/`, `stages/mall_of_asia/` | Four malls with invented shops and signs: a skating rink, a spiral ramp, green walls, a globe by the bay. The same files as the three above. Made by `blender/sabit_malls.py`, `sabit_mall_props.py` and one script for each mall; shop fronts by `make_mall_shops.py`, textures by `generate_mall_textures.py`. Their sheets are still to be made |
| `sky/` | A 4K panorama as HDR and JPG |
| `blender/` | `sabit_kit.py` (materials, erosion, waves, atmosphere, parallax), `sabit_fighters.py` (character shaders), `sabit_weapons.py` (gun loader and finishes), `sabit_gear.py` (hook, launcher, ropes, grenades), `sabit_blast.py` (explosions), `sabit_stage_blast.py` (explosions beside a house in a stage), `sabit_loot.py` (armour, ammunition, falling fighters, drops, equip animation), the matching `.blend` files including one ready-to-play scene per blast, `loot_equip.blend`, `loot_drops.blend`, and the three `generate_` texture scripts `make_plans.py` writes and checks the block plans of the seven later stages; It also checks that the two bases cannot see each other in any of the 100 street nets (`sabit_nets.py`). `check_location.py` tests a finished stage before it is handed over. |

## Maps in each set

| File | Colour space | Use |
| --- | --- | --- |
| `basecolor.jpg` | sRGB | Base Color |
| `normal_gl.png` | Non-Color | Normal Map node. OpenGL, green up |
| `roughness.jpg`, `metallic.jpg`, `ao.jpg` | Non-Color | Principled inputs. AO multiplies base colour |
| `orm.jpg` | Non-Color | The same three packed as R = AO, G = roughness, B = metallic |
| `height.png` | Non-Color, 16-bit | Displacement or parallax. `info.json` gives the real height in metres and the midlevel |

Some sets add a mask: `paint_mask`, `water_mask`, `foam_mask` or `ember_mask` (drives glow).

## The four effects

- **Erosion noise.** `generate_textures.py` carves gullies along the fall line of a height field, over several octaves. The node group *SABIT Erosion Noise* does the same live in Blender and drives stains on every material.
- **PBR materials.** `sk.pbr(name, coords, scale, relief)`. Relief is `displace`, `parallax` (shifts UVs along the view ray) or `bump`.
- **Wave shader.** The node group *SABIT Wave Shader* sums six Gerstner waves with deep-water dispersion and is driven by the scene clock. `flood_water` is a still wave tile made from an ocean spectrum.
- **Atmospheric scattering.** `sk.atmosphere()` builds a physical sky, a matching sun and a fog volume that thins with height.

## Hook, ropes and grenades

```python
import sabit_gear as sg
hook = sg.hook(claws=1.0)              # 0 swept back, 1 locked open
sg.set_claws(hook, 0, frame=1); sg.set_claws(hook, 1, frame=8)
line = sg.rope([(0, 0, 8), (12, 0, 3)], "steel_cable", slack=0.4)   # hangs as a catenary
sg.whip(line, amplitude=0.08)          # travelling wave
nade = sg.grenade("sabog")             # or "usok", "kidlat"
sg.pull_pin(nade, start=10)
```

## Explosions

```python
import sabit_blast as sb
car = sb.vehicle("jeepney")            # or sb.train(cars=2)
sb.explosion("vehicle", (0, 0, 0), start=10, target=car)     # "train" or "grenade"
sb.flipbook("vehicle", (30, 40, 0), start=10)                # cheap card for the background
```

`explosion` loads the simulated fire, tears the target into panels, burns its paint and adds sparks, a pressure ring and a scorch mark. Pass `water=` a `sk.flood()` surface and the blast sends a ring wave through it.

For a target beside a house in Intramuros:

```python
import sabit_stage_blast as sp
sp.intramuros("supply_truck", (-4.7, -5, 0), house=math.pi / 2, start=4,      # or "genset"
              eave=((-7.0, -12, 7.56), (-7.0, 1.8, 7.56)))
sp.export_wreck("supply_truck", "wreck.glb")
sp.vigan("tour_van", (-5, 9.1, 0), house=math.pi / 2, start=4)      # or "timber_stack"; hang= and pots= place shutters and jars
sp.binondo("delivery_truck", (-5, 5.6, 0), house=math.pi / 2, start=4)  # awning= sheds rain, lanterns= swing
sp.binondo("canal_barge", (1.5, 0, -1.95), start=4, floor=-2.2, water=sk.flood(size=66, z=-1.5, cuts=420))
sp.divisoria("delivery_truck", (-3.6, 4.6, 0), house=math.pi / 2, start=4)  # burning cloth goes up and sinks
sp.abo("bus", (-3.6, 2.5, 0), house=math.pi / 2, start=4)           # or "gas_tank_trailer", which throws up glowing rocks
```

`house` is the turn from +Y to the wall, `eave` the roof edge whose tiles slide off. The wall sheds lime dust, chips and debris bounce off it, and scars appear only on flat wall that is really there. The fire for these two (`truck`, `genset`) was simulated against a wall, 3.2 m and 1.9 m from the middle, so keep about that distance.

- `effects/vdb/` holds the fire as OpenVDB sequences at 24 frames a second, with erosion noise already carved in. The `_hires` folders have three sharper frames per blast for stills.
- `effects/flipbooks/` holds each blast as one image, 8 cells wide: colour with alpha, depth, normal and heat. The `.json` beside it gives cell size, order and speed for a game engine.
- Fire is a volume, so it renders in Cycles at roughly 10 to 60 seconds a frame on a CPU. Use the flipbook in Eevee.

The grenades, launcher and explosions are visual effects and solid props. Nothing in them describes how a real device works.

## Outfits

```python
import sabit_outfits as so, sabit_loot as sl
so.dress(so.sculpt("enforcer"), "intramuros")                          # in its own colour
so.dress(sl.fighter("marksman"), "intramuros", team="crocs")           # a rigged one; or "eagles", or any "#rrggbb"
so.recolor(root, "eagles")                                             # change the team of a sculpt afterwards
```

Only materials change. Bodies, helmets, joints and UVs stay as they are, and patterns follow the cloth when a rig bends it.

The places are `"intramuros"`, `"vigan"`, `"binondo"`, `"divisoria"` and `"abo"`.

`python build_fighters.py` makes the game's fighters from the sculpts. It thins every piece by itself, cuts the cloth at the joints and lays out one set of UVs. `src/assets/fighters_near.glb` (about 16,000 triangles each) is for close views, `src/assets/fighters.glb` (about 6,000) for the rest and for phones; both wear the same maps. It needs the Python package `xatlas`. Bake every outfit again after running it, because the UVs change. `fighter_pieces.json` tells the baker which triangles came from which piece.

`python bake_outfits.py enforcer intramuros` bakes an outfit onto them. The place `manila` is the first stage, with the sculpts' own look and no team map. `pack_pictures.py outfits <place>` then shrinks the maps for the game:

| File | Colour space | Use |
| --- | --- | --- |
| `<kind>_base.webp` | sRGB | Colour of everything that is not team paint |
| `<kind>_team.webp` | Non-Color | How much team paint shows. Final colour = base + team map x team colour, all linear |
| `<kind>_normal.webp` | Non-Color | OpenGL, green up |
| `<kind>_orm.webp` | Non-Color | R = AO, G = roughness, B = metallic |

To dress the fighters for another place, add a function beside `_intramuros` and list it in `OUTFITS`. `generate_outfit_patterns.py` draws the pattern images. Lay the team colour with `"team"`, never a fixed colour, or the team map will miss it.

## Game models

```python
import sabit_stage as ss
ss.build("intramuros", seed=7, time="late_gold")      # the whole stage with sky, sun and haze; detail=1 or 2 for the lighter levels
```

- **Files.** One `.glb` per block, piece and prop: metres, Y up, ground at 0. Compressed with Draco, so three.js needs `DRACOLoader`. They share the WebP files in `textures/`, so keep the folder together.
- **Inside each.** `<name>_LOD0`, `_LOD1` and `_LOD2` (all, half and 15% of the triangles; show one). `COL_<surface>_<n>` are boxes and round pillars for collision: hide them. Empties: `HOOK_`, `PERCH_`, `COVER_`, `SPAWN_A_`, `SPAWN_B_`, `VEHICLE_`, `LIGHT_` and `SOCKET_<N|E|S|W>_<road|path|wall>`.
- **Openings.** Every block has all the openings it can have. Turn it until its roads match the plan, then close the rest with `stopper_path`, `stopper_road` or `narrow_road`. `ss.turned()` works this out.
- **What differs from the live game.** For Intramuros the layout, streets, props and vehicles of a seed are the same. The other places have layouts of their own here: seed 2 in the kit is not seed 2 in the game. House colours and doors are not: the game makes up each house, and these blocks are shared. For the exact houses use `si.block()` with a plan from `export_stage.mjs`.
- **Make them again.** `node --experimental-strip-types blender/export_kit.mjs intramuros kit.json 100`, then `build_kit.py kit.json` with `textures`, `blocks`, `pieces`, `props` and `pack`. `check_kit.py intramuros` loads every file and measures it.
- **Other places.** `ss.build("vigan", seed=5, time="noon")` works the same way. For a place built from a handoff prompt, `build_kit.py vigan` with the same five words reads its plan from `blockout/modules.json`. Its stages use the street plans of the Intramuros seeds with its own blocks, because the live game does not have the place yet.

## Armour, falling enemies and loot

```python
import sabit_loot as sl
bpy.context.scene.render.fps = 24
enemy = sl.fighter("enforcer")         # rigged copy; also "raider" or "marksman"
sl.kill(enemy, start=10)               # falls and drops armour; raider: grenades, marksman: ammo
sl.kill(enemy, "ammo", start=10)       # or choose: "armor", "grenade", "ammo"
sl.equip(start=1)                      # first-person armour animation, 1.95 s
sl.plate(hits=3); sl.carrier(); sl.ammo_can(open=True); sl.magazine(); sl.cartridge()
```

- Move and turn the enemy before you call `kill`. Every fall is solved against the floor at the enemy's feet, or at `floor=`.
- Pass `water=` a `sk.flood()` surface and each landing sends a ring wave through it. Without it, landings raise dust.
- `sl.EQUIP_CUES` lists the moment of each action in seconds, for sound and for the armour bar.
- The equip animation is an original one in the style of modern first-person shooters. It uses no footage or assets from any game.

Quick look at everything, in Blender's Scripting tab:

```python
import sys
sys.path.append(r"/PATH/TO/sabit/blender-kit/blender")
import sabit_kit as sk
sk.demo()
```

The guns load with their finishes, and their slide, bolt, magazine and trigger stay separate for animation:

```python
import sabit_weapons as sw
gun = sw.load("ar15")       # kestrel, ar15, volk or summit
sw.explode(gun, 0.6)        # 0 puts it back together
sw.explode(gun, 0)
sw.first_person_camera(gun)
sw.reload(gun, empty=True)  # or empty=False to keep the magazine
```

Blender 4.5 LTS or newer. Displacement, edge wear and fog look best in Cycles.

The guns are the game's own models: metres, muzzle along +Y, origin at the top of the grip. They are visual props with no working internals.

The fighters are sculpts for reference and rendering: no UVs, and too dense for a game engine as they are. The `.blend` holds them unrigged; `sl.fighter()` adds a 17-bone skeleton.
