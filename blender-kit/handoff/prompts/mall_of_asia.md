# Mall of Asia: prompt for Gemini in Antigravity

Paste everything below the line into a new conversation opened in the `sabit` folder.

---

Build the SABIT stage **Mall of Asia**: an open-air mall by the bay with a great steel globe, palm walks and a small wheel by the water.

Read these first, in this order, and tell me in five lines what you understood:

1. `blender-kit/handoff/RULES.md`: what you may change and how to work. It applies to everything below.
2. `blender-kit/stages/mall_of_asia/brief.json`: blocks, props, vehicles, textures, palette, cameras and limits.
3. `blender-kit/stages/mall_of_asia/blockout/blocks.jpg` and `modules.json`: the plan. Look at it in Blender with `ss.blockout(ss.module(ss.load("stages/mall_of_asia/blockout/modules.json"), "landmark"))`.
4. `blender-kit/stages/mall_of_asia/looks.json`: light, clouds, fog and grade for `bay_neon_night` and `neon_night`.
5. `blender-kit/gemini/NEW_STAGES_PLAN.md`: what is known about the real place, and what is a choice for the game.
6. `blender-kit/blender/sabit_intramuros.py`, `generate_intramuros_textures.py` and `sabit_look.py`, with `blender-kit/stages/intramuros/module_sheet.jpg`, `prop_sheet.jpg` and `environment_sheet.jpg`. This is the finished example. Match its quality and structure.

Then make the branch `gemini/mall_of_asia` from `origin/main`.

## Art direction

- Two floors, open to the sky. The gallery on the first floor is the high road: keep it clear and joined from block to block.
- The globe is a steel ball 12 m across on three rings of steps, blue with pale land and a net of small lamps. Players walk on the steel ring around its middle.
- Behind it stands a front 64 m long that bows forward: pale panels in level courses, a dark band above with a sweeping lower edge, a deep canopy with timber under it. An open blue steel drum and a covered blue footbridge stand beside it. The walks are yellow, terracotta, sky blue and pale grey, with date palms in beds.
- The wheel in `plaza` stands still. Each hanging cabin with a hook point must carry a swing.
- Palms lean a little, all the same way, from the bay wind.
- `edge` looks out over the sea wall to open water, the sun, and far ships. Use `sk.flood()` for the bay with the values under `water` in `looks.json`. There is no beach.
- Shops differ: cafe, shoes, toys, phones, books, sweets. Invent all names. No two neighbours alike.
- Aim: At neon_night the globe should be dark steel against an orange bay with its first lamps coming on.
- Avoid: No real mall, shop or sponsor names or logos anywhere, the globe included. No copy of the real mall's sign.

## Steps

**Stop after each step, show me the pictures, say what is still wrong, and wait for my answer.**

### 1. Textures

Write `blender-kit/blender/generate_mall_of_asia_textures.py` in the style of `generate_intramuros_textures.py`, using the helpers in `generate_textures.py` (`spectral`, `worley`, `erosion`, `ramp`, `save`). Make `bay_paver`, `facade_panel`, `shop_glass`, `globe_steel`, `stucco_cream` from the `textures` list in the brief: 2048 x 2048, with the tile size, relief, colours and roughness given there. Let one height field drive colour and roughness too.

For each set also make `blender-kit/textures/boards/<name>_board.jpg`: the texture repeated 3 x 3, a lit render on a slab, and the separate maps, labelled.

Check, in `blender-kit`: `uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py mall_of_asia textures`

### 2. Blocks

Write `blender-kit/blender/sabit_mall_of_asia.py` with the same public functions as `sabit_intramuros.py`: `block(data, ...)` and `prop(name, location, turn)`. Build one block first, `straight-a`, and show it to me from eye level before you do the other sixteen.

Then make `stages/mall_of_asia/module_sheet.jpg`, 3840 x 2160: every block from the same three-quarter angle with its name, and a 1.8 m figure (`ss.person()`) for scale.

### 3. Props and vehicles

Make all props and vehicles in the brief at the sizes given. Then make `stages/mall_of_asia/prop_sheet.jpg`, 3840 x 2160, with name and size under each.

### 4. Look

The skies are already made, in `stages/mall_of_asia/sky/`. Call `sl.look("mall_of_asia", "bay_neon_night")`, then `sl.look("mall_of_asia", "neon_night")`. `looks.json` also has `water`, `rain`, `ash` or `lamps` where the stage needs them; `sabit_look.py` does not read those, so build them in your own module. `sl.look()` also adds a grass plain at the horizon. It is 0.2 m below the ground and covers any water lower than that: hide it and use your own water out to the horizon.

Set up the landmark with `straight-a`, `crossing-a` and two dense blocks around it, joined at their openings. Render the three cameras in the brief at both times to `stages/mall_of_asia/renders/<time>_<wide|street|roof>.jpg`, at least 1920 x 1080. If a camera is blocked by a wall, move it by up to 4 m and tell me. Then make `stages/mall_of_asia/environment_sheet.jpg`, 3840 x 2160: the six renders, close-ups of three materials, and the palette with hex codes.

### 5. Game files

Export to `stages/mall_of_asia/glb/`:

- `<block>_lod0.glb`, `_lod1.glb` (about 50% of the triangles) and `_lod2.glb` (about 15%) for all seventeen blocks
- `prop_<name>.glb` for every prop and vehicle

Y up, metres, centred, ground at 0. Triangle limits are in the brief. Leave the 2K textures out: name each material after its texture set and export without images, because the game shares textures between blocks. Join meshes that share a material.

Inside each `_lod0` file add:

- `COL_<surface>_<n>`: simple boxes for collision, from `solids` in the plan. Surface is `concrete`, `asphalt`, `metal`, `wood` or `glass`.
- Empties `HOOK_<n>`, `PERCH_<n>`, `COVER_<n>`, `SPAWN_<n>`, `LIGHT_<n>` and `VEHICLE_<kind>_<n>`, at the positions in the plan.

Save `stages/mall_of_asia/mall_of_asia.blend` with every block and prop ready to open, using relative texture paths.

## Before you say it is done

Run this in `blender-kit` and show me the whole output:

```bash
uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py mall_of_asia
```

Fix every FAIL, or explain why it should stay. Load three of the `.glb` files into an empty scene and show them. Put `straight-a` and `crossing-a` side by side and show the joint at eye level: no step, no gap. Then ask me before you push `gemini/mall_of_asia`.
