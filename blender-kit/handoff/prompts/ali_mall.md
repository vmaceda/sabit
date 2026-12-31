# Ali Mall: prompt for Gemini in Antigravity

Paste everything below the line into a new conversation opened in the `sabit` folder.

---

Build the SABIT stage **Ali Mall**: the oldest mall in the country in 1970s brown and orange, wound around a spiral car ramp.

Read these first, in this order, and tell me in five lines what you understood:

1. `blender-kit/handoff/RULES.md`: what you may change and how to work. It applies to everything below.
2. `blender-kit/stages/ali_mall/brief.json`: blocks, props, vehicles, textures, palette, cameras and limits.
3. `blender-kit/stages/ali_mall/blockout/blocks.jpg` and `modules.json`: the plan. Look at it in Blender with `ss.blockout(ss.module(ss.load("stages/ali_mall/blockout/modules.json"), "landmark"))`.
4. `blender-kit/stages/ali_mall/looks.json`: light, clouds, fog and grade for `rainy_noon` and `power_cut`.
5. `blender-kit/gemini/NEW_STAGES_PLAN.md`: what is known about the real place, and what is a choice for the game.
6. `blender-kit/blender/sabit_intramuros.py`, `generate_intramuros_textures.py` and `sabit_look.py`, with `blender-kit/stages/intramuros/module_sheet.jpg`, `prop_sheet.jpg` and `environment_sheet.jpg`. This is the finished example. Match its quality and structure.

Then make the branch `gemini/ali_mall` from `origin/main`.

## Art direction

- The spiral ramp is the landmark: two and a half turns round an open core, with a tiled outer wall. Players run up it, swing across the core and drop down it. Each turn must meet its gallery without a step.
- Build the seventies, forty years later: brown terrazzo, orange tiles, walnut panels, rounded corners, low ceilings with round lamps, and cheap repairs from every decade since.
- Signs are painted glass and neon. In the power cut only red exit lamps, a few torches left on the floor and the flicker of one neon sign are lit.
- The glass picture in `plaza` is a leaded window 5 m wide, showing red boxing gloves on a hook. Light behind it throws colour on the floor.
- Shops: shoe repair, barber, records, uniforms, keys, noodles, pawn counter. All names invented.
- Aim: Looking down the core of the ramp you should see three turns, wet tyre marks and a lamp swinging at the bottom.
- Avoid: No boxer, no portrait, no real name on a sign. The glass picture shows only a pair of boxing gloves. No real shop, film or band names.

## Steps

**Stop after each step, show me the pictures, say what is still wrong, and wait for my answer.**

### 1. Textures

Write `blender-kit/blender/generate_ali_mall_textures.py` in the style of `generate_intramuros_textures.py`, using the helpers in `generate_textures.py` (`spectral`, `worley`, `erosion`, `ramp`, `save`). Make `terrazzo_brown`, `tile_orange`, `ramp_concrete`, `wood_veneer` from the `textures` list in the brief: 2048 x 2048, with the tile size, relief, colours and roughness given there. Let one height field drive colour and roughness too.

For each set also make `blender-kit/textures/boards/<name>_board.jpg`: the texture repeated 3 x 3, a lit render on a slab, and the separate maps, labelled.

Check, in `blender-kit`: `uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py ali_mall textures`

### 2. Blocks

Write `blender-kit/blender/sabit_ali_mall.py` with the same public functions as `sabit_intramuros.py`: `block(data, ...)` and `prop(name, location, turn)`. Build one block first, `straight-a`, and show it to me from eye level before you do the other sixteen.

Then make `stages/ali_mall/module_sheet.jpg`, 3840 x 2160: every block from the same three-quarter angle with its name, and a 1.8 m figure (`ss.person()`) for scale.

### 3. Props and vehicles

Make all props and vehicles in the brief at the sizes given. Then make `stages/ali_mall/prop_sheet.jpg`, 3840 x 2160, with name and size under each.

### 4. Look

The skies are already made, in `stages/ali_mall/sky/`. Call `sl.look("ali_mall", "rainy_noon")`, then `sl.look("ali_mall", "power_cut")`. `looks.json` also has `water`, `rain`, `ash` or `lamps` where the stage needs them; `sabit_look.py` does not read those, so build them in your own module. `sl.look()` also adds a grass plain at the horizon. It is 0.2 m below the ground and covers any water lower than that: hide it and use your own water out to the horizon.

Set up the landmark with `straight-a`, `crossing-a` and two dense blocks around it, joined at their openings. Render the three cameras in the brief at both times to `stages/ali_mall/renders/<time>_<wide|street|roof>.jpg`, at least 1920 x 1080. If a camera is blocked by a wall, move it by up to 4 m and tell me. This place is indoors: hide the glass roof for the `wide` camera only, and light the halls with your own lamps as `indoor` and `lamps` in `looks.json` say. The sky shows through the roof. Then make `stages/ali_mall/environment_sheet.jpg`, 3840 x 2160: the six renders, close-ups of three materials, and the palette with hex codes.

### 5. Game files

Export to `stages/ali_mall/glb/`:

- `<block>_lod0.glb`, `_lod1.glb` (about 50% of the triangles) and `_lod2.glb` (about 15%) for all seventeen blocks
- `prop_<name>.glb` for every prop and vehicle

Y up, metres, centred, ground at 0. Triangle limits are in the brief. Leave the 2K textures out: name each material after its texture set and export without images, because the game shares textures between blocks. Join meshes that share a material.

Inside each `_lod0` file add:

- `COL_<surface>_<n>`: simple boxes for collision, from `solids` in the plan. Surface is `concrete`, `asphalt`, `metal`, `wood` or `glass`.
- Empties `HOOK_<n>`, `PERCH_<n>`, `COVER_<n>`, `SPAWN_<n>`, `LIGHT_<n>` and `VEHICLE_<kind>_<n>`, at the positions in the plan.

Save `stages/ali_mall/ali_mall.blend` with every block and prop ready to open, using relative texture paths.

## Before you say it is done

Run this in `blender-kit` and show me the whole output:

```bash
uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py ali_mall
```

Fix every FAIL, or explain why it should stay. Load three of the `.glb` files into an empty scene and show them. Put `straight-a` and `crossing-a` side by side and show the joint at eye level: no step, no gap. Then ask me before you push `gemini/ali_mall`.
