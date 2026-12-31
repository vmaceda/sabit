# Treetops: prompt for Gemini in Antigravity

Paste everything below the line into a new conversation opened in the `sabit` folder.

---

Build the SABIT stage **Treetops**: a village of decks, nests and rope bridges in the crowns of giant rainforest trees.

Read these first, in this order, and tell me in five lines what you understood:

1. `blender-kit/handoff/RULES.md`: what you may change and how to work. It applies to everything below.
2. `blender-kit/stages/treetops/brief.json`: blocks, props, vehicles, textures, palette, cameras and limits.
3. `blender-kit/stages/treetops/blockout/blocks.jpg` and `modules.json`: the plan. Look at it in Blender with `ss.blockout(ss.module(ss.load("stages/treetops/blockout/modules.json"), "landmark"))`.
4. `blender-kit/stages/treetops/looks.json`: light, clouds, fog and grade for `misty_dawn` and `firefly_night`.
5. `blender-kit/gemini/NEW_STAGES_PLAN.md`: what is known about the real place, and what is a choice for the game.
6. `blender-kit/blender/sabit_intramuros.py`, `generate_intramuros_textures.py` and `sabit_look.py`, with `blender-kit/stages/intramuros/module_sheet.jpg`, `prop_sheet.jpg` and `environment_sheet.jpg`. This is the finished example. Match its quality and structure.

Then make the branch `gemini/treetops` from `origin/main`.

## Art direction

- Height 0 is the main deck. The forest floor is 26 m below, hidden in mist. Anyone who falls is lost, so every edge a player can walk off must be easy to see: a lashed rail, a paler plank, a rope.
- Trunks are as wide as rooms, thicker than real ones, so that they are cover. Make them from the plan cylinders: flutes and buttresses that start at the bottom, bark with real relief, slight lean, never a clean cylinder. Hide the lower 15 m in fog, but build it.
- Every deck is tied to a tree: bearers, wedges, rope lashings, diagonal braces down to the trunk. Nothing may float.
- The great balete is a tower of roots grown around a host that has rotted away. It is hollow. Leave the ways in and the half floors exactly where the plan has them.
- Limbs with hook points must look strong enough to swing from. Keep them clear of leaves for 1 m around the hook.
- Crowns are leaf cards on real twigs, dense at the rim, with holes where light falls through. Ferns, orchids and moss sit on limbs, not on thin air.
- The night look has fireflies in loose groups and faint glowing fungi on dead wood. Keep both dim.
- Aim: Standing on the deck at dawn you should feel the height: trunks fade into mist below, and shafts of light cross between the crowns.
- Avoid: No real tribe, its dress, houses or symbols. No harm to animals. No logging as a sport.

## Steps

**Stop after each step, show me the pictures, say what is still wrong, and wait for my answer.**

### 1. Textures

Write `blender-kit/blender/generate_treetops_textures.py` in the style of `generate_intramuros_textures.py`, using the helpers in `generate_textures.py` (`spectral`, `worley`, `erosion`, `ramp`, `save`). Make `bark_giant`, `deck_plank`, `balete_root`, `woven_bamboo` from the `textures` list in the brief: 2048 x 2048, with the tile size, relief, colours and roughness given there. Let one height field drive colour and roughness too.

For each set also make `blender-kit/textures/boards/<name>_board.jpg`: the texture repeated 3 x 3, a lit render on a slab, and the separate maps, labelled.

Check, in `blender-kit`: `uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py treetops textures`

### 2. Blocks

Write `blender-kit/blender/sabit_treetops.py` with the same public functions as `sabit_intramuros.py`: `block(data, ...)` and `prop(name, location, turn)`. Build one block first, `straight-a`, and show it to me from eye level before you do the other sixteen.

Then make `stages/treetops/module_sheet.jpg`, 3840 x 2160: every block from the same three-quarter angle with its name, and a 1.8 m figure (`ss.person()`) for scale.

### 3. Props and vehicles

Make all props and vehicles in the brief at the sizes given. Then make `stages/treetops/prop_sheet.jpg`, 3840 x 2160, with name and size under each.

### 4. Look

The skies are already made, in `stages/treetops/sky/`. Call `sl.look("treetops", "misty_dawn")`, then `sl.look("treetops", "firefly_night")`. `looks.json` also has `water`, `rain`, `ash` or `lamps` where the stage needs them; `sabit_look.py` does not read those, so build them in your own module. `sl.look()` also adds a grass plain at the horizon. It is 0.2 m below the ground and covers any water lower than that: hide it and use your own water out to the horizon.

Set up the landmark with `straight-a`, `crossing-a` and two dense blocks around it, joined at their openings. Render the three cameras in the brief at both times to `stages/treetops/renders/<time>_<wide|street|roof>.jpg`, at least 1920 x 1080. If a camera is blocked by a wall, move it by up to 4 m and tell me. Then make `stages/treetops/environment_sheet.jpg`, 3840 x 2160: the six renders, close-ups of three materials, and the palette with hex codes.

### 5. Game files

Export to `stages/treetops/glb/`:

- `<block>_lod0.glb`, `_lod1.glb` (about 50% of the triangles) and `_lod2.glb` (about 15%) for all seventeen blocks
- `prop_<name>.glb` for every prop and vehicle

Y up, metres, centred, ground at 0. Triangle limits are in the brief. Leave the 2K textures out: name each material after its texture set and export without images, because the game shares textures between blocks. Join meshes that share a material.

Inside each `_lod0` file add:

- `COL_<surface>_<n>`: simple boxes for collision, from `solids` in the plan. Surface is `concrete`, `asphalt`, `metal`, `wood` or `glass`.
- Empties `HOOK_<n>`, `PERCH_<n>`, `COVER_<n>`, `SPAWN_<n>`, `LIGHT_<n>` and `VEHICLE_<kind>_<n>`, at the positions in the plan.

Save `stages/treetops/treetops.blend` with every block and prop ready to open, using relative texture paths.

## Before you say it is done

Run this in `blender-kit` and show me the whole output:

```bash
uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py treetops
```

Fix every FAIL, or explain why it should stay. Load three of the `.glb` files into an empty scene and show them. Put `straight-a` and `crossing-a` side by side and show the joint at eye level: no step, no gap. Then ask me before you push `gemini/treetops`.
