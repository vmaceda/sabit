# Megamall: prompt for Gemini in Antigravity

Paste everything below the line into a new conversation opened in the `sabit` folder.

---

Build the SABIT stage **Megamall**: a huge mall on the avenue: striped grey metal and dark glass outside, long halls of white galleries inside, an ice rink at its heart.

Read these first, in this order, and tell me in five lines what you understood:

1. `blender-kit/handoff/RULES.md`: what you may change and how to work. It applies to everything below.
2. `blender-kit/stages/megamall/brief.json`: blocks, props, vehicles, textures, palette, cameras and limits.
3. `blender-kit/stages/megamall/blockout/blocks.jpg` and `modules.json`: the plan. Look at it in Blender with `ss.blockout(ss.module(ss.load("stages/megamall/blockout/modules.json"), "landmark"))`.
4. `blender-kit/stages/megamall/looks.json`: light, clouds, fog and grade for `open_day` and `closing_time`.
5. `blender-kit/gemini/NEW_STAGES_PLAN.md`: what is known about the real place, and what is a choice for the game.
6. `blender-kit/blender/sabit_intramuros.py`, `generate_intramuros_textures.py` and `sabit_look.py`, with `blender-kit/stages/intramuros/module_sheet.jpg`, `prop_sheet.jpg` and `environment_sheet.jpg`. This is the finished example. Match its quality and structure.

Then make the branch `gemini/megamall` from `origin/main`.

## Art direction

- Three floors of shops along halls 16 m wide. White plaster, pale beige porcelain, a deep skylight down the middle, round lamps in rows.
- The gallery rails are glass with upright white fins of uneven width in front, like a bar code. A blue lift tower goes up through the galleries.
- The rink is real ice: scratched, wet at the edges, with a low board and glass. Its ceiling is black, hung with light strips at odd angles, and the ice mirrors them. No plants on it.
- The avenue in front is open to the sky: a dark glass front with a tilted canopy and blue letters on the roof, a tall wall of striped grey metal that bends away, orange road barriers, rain trees.
- Escalators have steps and rubber handrails, but stand still. The plan has a slope there: keep it as the walking surface under the steps.
- Shops need depth: at least 2 m of room behind the glass with shelves, racks and a counter, and goods with invented labels.
- Aim: From the top gallery you should see the rink three floors down, with the light of the roof lying on it.
- Avoid: No real mall, shop, film or sponsor names or logos. The stripes on the front are your own pattern.

## Steps

**Stop after each step, show me the pictures, say what is still wrong, and wait for my answer.**

### 1. Textures

Write `blender-kit/blender/generate_megamall_textures.py` in the style of `generate_intramuros_textures.py`, using the helpers in `generate_textures.py` (`spectral`, `worley`, `erosion`, `ramp`, `save`). Make `porcelain`, `barcode_panel`, `ice_rink`, `curtain_glass` from the `textures` list in the brief: 2048 x 2048, with the tile size, relief, colours and roughness given there. Let one height field drive colour and roughness too.

For each set also make `blender-kit/textures/boards/<name>_board.jpg`: the texture repeated 3 x 3, a lit render on a slab, and the separate maps, labelled.

Check, in `blender-kit`: `uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py megamall textures`

### 2. Blocks

Write `blender-kit/blender/sabit_megamall.py` with the same public functions as `sabit_intramuros.py`: `block(data, ...)` and `prop(name, location, turn)`. Build one block first, `straight-a`, and show it to me from eye level before you do the other sixteen.

Then make `stages/megamall/module_sheet.jpg`, 3840 x 2160: every block from the same three-quarter angle with its name, and a 1.8 m figure (`ss.person()`) for scale.

### 3. Props and vehicles

Make all props and vehicles in the brief at the sizes given. Then make `stages/megamall/prop_sheet.jpg`, 3840 x 2160, with name and size under each.

### 4. Look

The skies are already made, in `stages/megamall/sky/`. Call `sl.look("megamall", "open_day")`, then `sl.look("megamall", "closing_time")`. `looks.json` also has `water`, `rain`, `ash` or `lamps` where the stage needs them; `sabit_look.py` does not read those, so build them in your own module. `sl.look()` also adds a grass plain at the horizon. It is 0.2 m below the ground and covers any water lower than that: hide it and use your own water out to the horizon.

Set up the landmark with `straight-a`, `crossing-a` and two dense blocks around it, joined at their openings. Render the three cameras in the brief at both times to `stages/megamall/renders/<time>_<wide|street|roof>.jpg`, at least 1920 x 1080. If a camera is blocked by a wall, move it by up to 4 m and tell me. This place is indoors: hide the glass roof for the `wide` camera only, and light the halls with your own lamps as `indoor` and `lamps` in `looks.json` say. The sky shows through the roof. Then make `stages/megamall/environment_sheet.jpg`, 3840 x 2160: the six renders, close-ups of three materials, and the palette with hex codes.

### 5. Game files

Export to `stages/megamall/glb/`:

- `<block>_lod0.glb`, `_lod1.glb` (about 50% of the triangles) and `_lod2.glb` (about 15%) for all seventeen blocks
- `prop_<name>.glb` for every prop and vehicle

Y up, metres, centred, ground at 0. Triangle limits are in the brief. Leave the 2K textures out: name each material after its texture set and export without images, because the game shares textures between blocks. Join meshes that share a material.

Inside each `_lod0` file add:

- `COL_<surface>_<n>`: simple boxes for collision, from `solids` in the plan. Surface is `concrete`, `asphalt`, `metal`, `wood` or `glass`.
- Empties `HOOK_<n>`, `PERCH_<n>`, `COVER_<n>`, `SPAWN_<n>`, `LIGHT_<n>` and `VEHICLE_<kind>_<n>`, at the positions in the plan.

Save `stages/megamall/megamall.blend` with every block and prop ready to open, using relative texture paths.

## Before you say it is done

Run this in `blender-kit` and show me the whole output:

```bash
uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py megamall
```

Fix every FAIL, or explain why it should stay. Load three of the `.glb` files into an empty scene and show them. Put `straight-a` and `crossing-a` side by side and show the joint at eye level: no step, no gap. Then ask me before you push `gemini/megamall`.
