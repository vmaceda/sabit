# Manila Zoo: prompt for Gemini in Antigravity

Paste everything below the line into a new conversation opened in the `sabit` folder.

---

Build the SABIT stage **Manila Zoo**: an old zoo made new: glass-fronted rock enclosures with animals, viewing decks, a lagoon with fountains and a botanical garden.

Read these first, in this order, and tell me in five lines what you understood:

1. `blender-kit/handoff/RULES.md`: what you may change and how to work. It applies to everything below.
2. `blender-kit/stages/manila_zoo/brief.json`: blocks, props, vehicles, textures, palette, cameras and limits.
3. `blender-kit/stages/manila_zoo/blockout/blocks.jpg` and `modules.json`: the plan. Look at it in Blender with `ss.blockout(ss.module(ss.load("stages/manila_zoo/blockout/modules.json"), "landmark"))`.
4. `blender-kit/stages/manila_zoo/looks.json`: light, clouds, fog and grade for `humid_morning` and `hard_noon`.
5. `blender-kit/gemini/NEW_STAGES_PLAN.md`: what is known about the real place, and what is a choice for the game.
6. `blender-kit/blender/sabit_intramuros.py`, `generate_intramuros_textures.py` and `sabit_look.py`, with `blender-kit/stages/intramuros/module_sheet.jpg`, `prop_sheet.jpg` and `environment_sheet.jpg`. This is the finished example. Match its quality and structure.

Then make the branch `gemini/manila_zoo` from `origin/main`.

## Art direction

- The enclosures are the trenches: a low wall, a glass front, rocks and a tree behind. The deck above each front is the high ground. Keep both free as in the plan.
- Rockwork is the hardest part. Start from the plan domes, carve ledges and cracks, undercut the foot, and stain it from top to bottom.
- Plants do the rest: figs with aerial roots, bamboo clumps, palms, heliconia, ferns. Use the same five plants at different sizes and turns.
- The lagoon is knee deep, green and still, with steps out on both sides. Use `sk.flood()`.
- The reptile house (`dense-a`) is dark, with rows of lit, empty glass cases. The butterfly garden (`dense-b`) has a high net over it and flowers.
- Show that everybody left in a hurry: open gates, a dropped balloon, a feeding bucket, a tram cart standing across the path.
- Aim: You should smell the place: wet leaves, algae and hot concrete, with light in spots on the path.
- Avoid: Animals walk, rest and graze behind the glass and run from gunfire: none is hurt and none lies about. No logo of the real zoo. The elephant is a statue at the entrance, not a likeness of a known animal.

## Steps

**Stop after each step, show me the pictures, say what is still wrong, and wait for my answer.**

### 1. Textures

Write `blender-kit/blender/generate_manila_zoo_textures.py` in the style of `generate_intramuros_textures.py`, using the helpers in `generate_textures.py` (`spectral`, `worley`, `erosion`, `ramp`, `save`). Make `zoo_path`, `rockwork`, `mesh_steel`, `jungle_litter` from the `textures` list in the brief: 2048 x 2048, with the tile size, relief, colours and roughness given there. Let one height field drive colour and roughness too.

For each set also make `blender-kit/textures/boards/<name>_board.jpg`: the texture repeated 3 x 3, a lit render on a slab, and the separate maps, labelled.

Check, in `blender-kit`: `uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py manila_zoo textures`

### 2. Blocks

Write `blender-kit/blender/sabit_manila_zoo.py` with the same public functions as `sabit_intramuros.py`: `block(data, ...)` and `prop(name, location, turn)`. Build one block first, `straight-a`, and show it to me from eye level before you do the other sixteen.

Then make `stages/manila_zoo/module_sheet.jpg`, 3840 x 2160: every block from the same three-quarter angle with its name, and a 1.8 m figure (`ss.person()`) for scale.

### 3. Props and vehicles

Make all props and vehicles in the brief at the sizes given. Then make `stages/manila_zoo/prop_sheet.jpg`, 3840 x 2160, with name and size under each.

### 4. Look

The skies are already made, in `stages/manila_zoo/sky/`. Call `sl.look("manila_zoo", "humid_morning")`, then `sl.look("manila_zoo", "hard_noon")`. `looks.json` also has `water`, `rain`, `ash` or `lamps` where the stage needs them; `sabit_look.py` does not read those, so build them in your own module. `sl.look()` also adds a grass plain at the horizon. It is 0.2 m below the ground and covers any water lower than that: hide it and use your own water out to the horizon.

Set up the landmark with `straight-a`, `crossing-a` and two dense blocks around it, joined at their openings. Render the three cameras in the brief at both times to `stages/manila_zoo/renders/<time>_<wide|street|roof>.jpg`, at least 1920 x 1080. If a camera is blocked by a wall, move it by up to 4 m and tell me. Then make `stages/manila_zoo/environment_sheet.jpg`, 3840 x 2160: the six renders, close-ups of three materials, and the palette with hex codes.

### 5. Game files

Export to `stages/manila_zoo/glb/`:

- `<block>_lod0.glb`, `_lod1.glb` (about 50% of the triangles) and `_lod2.glb` (about 15%) for all seventeen blocks
- `prop_<name>.glb` for every prop and vehicle

Y up, metres, centred, ground at 0. Triangle limits are in the brief. Leave the 2K textures out: name each material after its texture set and export without images, because the game shares textures between blocks. Join meshes that share a material.

Inside each `_lod0` file add:

- `COL_<surface>_<n>`: simple boxes for collision, from `solids` in the plan. Surface is `concrete`, `asphalt`, `metal`, `wood` or `glass`.
- Empties `HOOK_<n>`, `PERCH_<n>`, `COVER_<n>`, `SPAWN_<n>`, `LIGHT_<n>` and `VEHICLE_<kind>_<n>`, at the positions in the plan.

Save `stages/manila_zoo/manila_zoo.blend` with every block and prop ready to open, using relative texture paths.

## Before you say it is done

Run this in `blender-kit` and show me the whole output:

```bash
uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py manila_zoo
```

Fix every FAIL, or explain why it should stay. Load three of the `.glb` files into an empty scene and show them. Put `straight-a` and `crossing-a` side by side and show the joint at eye level: no step, no gap. Then ask me before you push `gemini/manila_zoo`.
