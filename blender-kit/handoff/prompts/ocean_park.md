# Manila Ocean Park: prompt for Gemini in Antigravity

Paste everything below the line into a new conversation opened in the `sabit` folder.

---

Build the SABIT stage **Manila Ocean Park**: a dark aquarium lit by its own water, with a glass tunnel through the great tank.

Read these first, in this order, and tell me in five lines what you understood:

1. `blender-kit/handoff/RULES.md`: what you may change and how to work. It applies to everything below.
2. `blender-kit/stages/ocean_park/brief.json`: blocks, props, vehicles, textures, palette, cameras and limits.
3. `blender-kit/stages/ocean_park/blockout/blocks.jpg` and `modules.json`: the plan. Look at it in Blender with `ss.blockout(ss.module(ss.load("stages/ocean_park/blockout/modules.json"), "landmark"))`.
4. `blender-kit/stages/ocean_park/looks.json`: light, clouds, fog and grade for `deep_blue` and `storm`.
5. `blender-kit/gemini/NEW_STAGES_PLAN.md`: what is known about the real place, and what is a choice for the game.
6. `blender-kit/blender/sabit_intramuros.py`, `generate_intramuros_textures.py` and `sabit_look.py`, with `blender-kit/stages/intramuros/module_sheet.jpg`, `prop_sheet.jpg` and `environment_sheet.jpg`. This is the finished example. Match its quality and structure.

Then make the branch `gemini/ocean_park` from `origin/main`.

## Art direction

- The water is the lamp. Ripples of light move over floor, walls and people. Bake a caustics strip that the game can scroll, 1024 x 1024, seamless, as `stages/ocean_park/fx/caustics.png`.
- The path at x = 16 runs through the great tank in a glass tunnel. Keep it 4.4 m wide and 2.2 m high at the sides. From inside you look up at rays and the light of the surface.
- Fish are cheap: flat cards with a small wave, in schools far from the glass, plus one large slow ray. No fish models over 200 triangles.
- The jellyfish passage (`dense-a`) has glass tubes 1 m thick that glow violet, with jellies as soft shells.
- Give a feeling of weight: thick frames, bolts, pipes, pump noise places, salt crust, signs for depth.
- `plaza` is open to the sky and the wind from the bay: bright, white and loud after the dark halls. Its pool is empty of animals.
- Aim: In the tunnel, everything should be blue and moving, with the shape of a ray passing over you.
- Avoid: No real park, hotel or sponsor names. No mermaid shows, no captive mammals. No fish is hurt: they are far shapes that turn away. Tanks crack and leak, but never empty.

## Steps

**Stop after each step, show me the pictures, say what is still wrong, and wait for my answer.**

### 1. Textures

Write `blender-kit/blender/generate_ocean_park_textures.py` in the style of `generate_intramuros_textures.py`, using the helpers in `generate_textures.py` (`spectral`, `worley`, `erosion`, `ramp`, `save`). Make `aquarium_wall`, `aquarium_floor`, `tank_glass`, `coral_rock` from the `textures` list in the brief: 2048 x 2048, with the tile size, relief, colours and roughness given there. Let one height field drive colour and roughness too.

For each set also make `blender-kit/textures/boards/<name>_board.jpg`: the texture repeated 3 x 3, a lit render on a slab, and the separate maps, labelled.

Check, in `blender-kit`: `uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py ocean_park textures`

### 2. Blocks

Write `blender-kit/blender/sabit_ocean_park.py` with the same public functions as `sabit_intramuros.py`: `block(data, ...)` and `prop(name, location, turn)`. Build one block first, `straight-a`, and show it to me from eye level before you do the other sixteen.

Then make `stages/ocean_park/module_sheet.jpg`, 3840 x 2160: every block from the same three-quarter angle with its name, and a 1.8 m figure (`ss.person()`) for scale.

### 3. Props and vehicles

Make all props and vehicles in the brief at the sizes given. Then make `stages/ocean_park/prop_sheet.jpg`, 3840 x 2160, with name and size under each.

### 4. Look

The skies are already made, in `stages/ocean_park/sky/`. Call `sl.look("ocean_park", "deep_blue")`, then `sl.look("ocean_park", "storm")`. `looks.json` also has `water`, `rain`, `ash` or `lamps` where the stage needs them; `sabit_look.py` does not read those, so build them in your own module. `sl.look()` also adds a grass plain at the horizon. It is 0.2 m below the ground and covers any water lower than that: hide it and use your own water out to the horizon.

Set up the landmark with `straight-a`, `crossing-a` and two dense blocks around it, joined at their openings. Render the three cameras in the brief at both times to `stages/ocean_park/renders/<time>_<wide|street|roof>.jpg`, at least 1920 x 1080. If a camera is blocked by a wall, move it by up to 4 m and tell me. This place is indoors: hide the glass roof for the `wide` camera only, and light the halls with your own lamps as `indoor` and `lamps` in `looks.json` say. The sky shows through the roof. Then make `stages/ocean_park/environment_sheet.jpg`, 3840 x 2160: the six renders, close-ups of three materials, and the palette with hex codes.

### 5. Game files

Export to `stages/ocean_park/glb/`:

- `<block>_lod0.glb`, `_lod1.glb` (about 50% of the triangles) and `_lod2.glb` (about 15%) for all seventeen blocks
- `prop_<name>.glb` for every prop and vehicle

Y up, metres, centred, ground at 0. Triangle limits are in the brief. Leave the 2K textures out: name each material after its texture set and export without images, because the game shares textures between blocks. Join meshes that share a material.

Inside each `_lod0` file add:

- `COL_<surface>_<n>`: simple boxes for collision, from `solids` in the plan. Surface is `concrete`, `asphalt`, `metal`, `wood` or `glass`.
- Empties `HOOK_<n>`, `PERCH_<n>`, `COVER_<n>`, `SPAWN_<n>`, `LIGHT_<n>` and `VEHICLE_<kind>_<n>`, at the positions in the plan.

Save `stages/ocean_park/ocean_park.blend` with every block and prop ready to open, using relative texture paths.

## Before you say it is done

Run this in `blender-kit` and show me the whole output:

```bash
uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py ocean_park
```

Fix every FAIL, or explain why it should stay. Load three of the `.glb` files into an empty scene and show them. Put `straight-a` and `crossing-a` side by side and show the joint at eye level: no step, no gap. Then ask me before you push `gemini/ocean_park`.
