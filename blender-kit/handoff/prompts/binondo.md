# Binondo and Escolta: prompt for Gemini in Antigravity

Paste everything below the line into a new conversation opened in the `sabit` folder.

---

Build the SABIT stage **Binondo and Escolta**: old Chinatown and an art deco business street, with a steel arch bridge over a tidal canal.

Read these first, in this order, and tell me in five lines what you understood:

1. `blender-kit/handoff/RULES.md`: what you may change and how to work. It applies to everything below.
2. `blender-kit/stages/binondo/brief.json`: blocks, props, vehicles, textures, palette, cameras and limits.
3. `blender-kit/stages/binondo/blockout/blocks.jpg` and `modules.json`: the plan. Look at it in Blender with `ss.blockout(ss.module(ss.load("stages/binondo/blockout/modules.json"), "landmark"))`.
4. `blender-kit/stages/binondo/looks.json`: light, clouds, fog and grade for `blue_hour` and `rainy_night`.
5. `blender-kit/blender/sabit_intramuros.py`, `generate_intramuros_textures.py` and `sabit_look.py`, with `blender-kit/stages/intramuros/module_sheet.jpg`, `prop_sheet.jpg` and `environment_sheet.jpg`. This is the finished example. Match its quality and structure.

Then make the branch `gemini/binondo` from `origin/main`.

## Art direction

- Shophouses are 5 to 6 m wide and 2 to 4 floors. Give each its own front: deco fins, rounded corners, plain concrete, timber windows. Add air conditioners, pipes, meters and wire tangles.
- The bridge is riveted steel: built-up arch ribs, hangers, cross-bracing, a railing you can crouch behind.
- Archway: a painted gate with two tiled roofs and invented geometric panels. No real characters, dragons or temple motifs.
- The canal is 1.5 m below the street, with mud banks, steps and a moored barge. Use `sk.flood()` for the water with the values under `water` in `looks.json`.
- Signs are vertical boxes with invented English names, lit at night.
- Aim: On the rainy night, wet asphalt should carry long red and jade reflections, and faces of buildings should still be readable.
- Avoid: Do not copy real shop signs or temple art.

## Steps

**Stop after each step, show me the pictures, say what is still wrong, and wait for my answer.**

### 1. Textures

Write `blender-kit/blender/generate_binondo_textures.py` in the style of `generate_intramuros_textures.py`, using the helpers in `generate_textures.py` (`spectral`, `worley`, `erosion`, `ramp`, `save`). Make `deco_plaster`, `painted_shutter`, `canal_mud`, `glazed_tile` from the `textures` list in the brief: 2048 x 2048, with the tile size, relief, colours and roughness given there. Let one height field drive colour and roughness too.

For each set also make `blender-kit/textures/boards/<name>_board.jpg`: the texture repeated 3 x 3, a lit render on a slab, and the separate maps, labelled.

Check, in `blender-kit`: `uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py binondo textures`

### 2. Blocks

Write `blender-kit/blender/sabit_binondo.py` with the same public functions as `sabit_intramuros.py`: `block(data, ...)` and `prop(name, location, turn)`. Build one block first, `straight-a`, and show it to me from eye level before you do the other sixteen.

Then make `stages/binondo/module_sheet.jpg`, 3840 x 2160: every block from the same three-quarter angle with its name, and a 1.8 m figure (`ss.person()`) for scale.

### 3. Props and vehicles

Make all props and vehicles in the brief at the sizes given. Then make `stages/binondo/prop_sheet.jpg`, 3840 x 2160, with name and size under each.

### 4. Look

The skies are already made, in `stages/binondo/sky/`. Call `sl.look("binondo", "blue_hour")`, then `sl.look("binondo", "rainy_night")`. `looks.json` also has `water`, `rain`, `ash` or `lamps` where the stage needs them; `sabit_look.py` does not read those, so build them in your own module. Without its lamps the night is almost black, so place lamps before you judge it. `sl.look()` also adds a grass plain at the horizon. It is 0.2 m below the ground and covers the canal: cut it away there or hide it.

Set up the landmark with `straight-a`, `crossing-a` and two dense blocks around it, joined at their openings. Render the three cameras in the brief at both times to `stages/binondo/renders/<time>_<wide|street|roof>.jpg`, at least 1920 x 1080. If a camera is blocked by a wall, move it by up to 4 m and tell me. Then make `stages/binondo/environment_sheet.jpg`, 3840 x 2160: the six renders, close-ups of three materials, and the palette with hex codes.

### 5. Game files

Export to `stages/binondo/glb/`:

- `<block>_lod0.glb`, `_lod1.glb` (about 50% of the triangles) and `_lod2.glb` (about 15%) for all seventeen blocks
- `prop_<name>.glb` for every prop and vehicle

Y up, metres, centred, ground at 0. Triangle limits are in the brief. Leave the 2K textures out: name each material after its texture set and export without images, because the game shares textures between blocks. Join meshes that share a material.

Inside each `_lod0` file add:

- `COL_<surface>_<n>`: simple boxes for collision, from `solids` in the plan. Surface is `concrete`, `asphalt`, `metal`, `wood` or `glass`.
- Empties `HOOK_<n>`, `PERCH_<n>`, `COVER_<n>`, `SPAWN_<n>`, `LIGHT_<n>` and `VEHICLE_<kind>_<n>`, at the positions in the plan.

Save `stages/binondo/binondo.blend` with every block and prop ready to open, using relative texture paths.

## Before you say it is done

Run this in `blender-kit` and show me the whole output:

```bash
uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py binondo
```

Fix every FAIL, or explain why it should stay. Load three of the `.glb` files into an empty scene and show them. Put `straight-a` and `crossing-a` side by side and show the joint at eye level: no step, no gap. Then ask me before you push `gemini/binondo`.
