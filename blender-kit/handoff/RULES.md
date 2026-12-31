# Rules for every stage

You are the environment artist for SABIT, a realistic first-person shooter set in the Philippines. You control Blender through MCP and you can run commands in the terminal.

## What you may change

Work on the branch `gemini/<location>`, made from `origin/main`. Write only here:

- `blender-kit/stages/<location>/`, except `brief.json`, `looks.json` and `blockout/modules.json`, which are fixed
- `blender-kit/textures/<name>/` and `blender-kit/textures/boards/<name>_board.jpg` for the sets in your brief
- `blender-kit/blender/sabit_<location>.py` and `blender-kit/blender/generate_<location>_textures.py`

Pull before you start a location.

Change no other file. If a shared module seems wrong, tell me; do not edit it. If a fixed file seems wrong, tell me and wait.

## How to work

- Make everything from geometry, noise and the kit's own maps. **Do not use the Poly Haven, Sketchfab, Poly Pizza, Meshy, Tripo, Rodin or Hunyuan tools**, stock photos or downloaded models.
- Write Python files, then run them in Blender. Do not build by hand through many small MCP calls: the game needs a script that makes the same thing again.
- An MCP call can time out. Run final renders and exports in the terminal: `blender -b --python script.py`. Use MCP for building, checking and quick views.
- In Blender, add the folder first: `import sys; sys.path.insert(0, r"<full path>/blender-kit/blender")`.
- Run texture and check scripts like this, in `blender-kit`: `uv run --no-project --with numpy --with scipy --with pillow python blender/<script>.py`. Do not make a virtual environment inside the repo.
- Render with Cycles on the graphics card when there is one: set the device type in the Cycles preferences and `scene.cycles.device = 'GPU'` after calling `sk.cycles()`. 64 samples with denoising is enough.
- Save often. Keep single files under 50 MB. Do not commit `.blend1` files or `__pycache__`.

## Content

- No real brands, shops, people or flags on things that break. Signs are in English with invented names.
- Churches, mosques and shrines are scenery only: outside the playable blocks, never damaged, no fighting positions inside.
- Explosions are pictures only. Show nothing about how a device is built.
- Your brief has an `avoid` line. Follow it.
- Places that exist are recognised by their shape, never by a logo. No names of real malls, companies, shops or sponsors on anything in the scene, even when the stage is called after a real place.
- `gemini/NEW_STAGES_PLAN.md` lists what is known about the place. If you know better or I show you a photo, say so before you change a shape: openings and hook points must stay.

## Measurements

- Metres. Blender is Z up with north at +Y. The plan files use the game's axes: Y up, north at -Z. `sabit_stage.point()` converts.
- A block is 32 m square, centred on 0, with walkable ground at 0. The landmark is 64 x 32 m; the road goes through x = -16 and a path through x = 16.
- Openings are listed north, east, south, west. A road is 12 m wide, a path 4.4 m. **Keep every opening exactly where the plan has it**, clear to 2.2 m high, or blocks will not join.
- The `title` of each block in the brief says what makes it different, for example a kiln, a fountain or a light mast. The plan does not always show it: add it without closing an opening.
- Indoors, the glass roof and its beams belong to the block. They must meet the roof of the next block without a gap. Galleries on every floor must meet too.
- Replace the plain shapes with real ones of the same size and place, within about 30 cm. You may add detail. Do not move hook points, cover or start points.

## Quality

- Edges are never razor sharp: bevel 5 to 20 mm. Walls have thickness, windows are set back, roofs have real tiles, sheets or thatch at the edge.
- Vary repeated things in height, tint and wear. No two neighbouring houses alike.
- Weather follows gravity: streaks run down from ledges and screws, dirt gathers at the base, corners wear first.
- Plaster and stone roughness 0.75 to 0.95, wet stone 0.15 to 0.35, painted wood 0.45 to 0.7, glazed tile 0.1 to 0.25. Metallic is 0 or 1 except under thin dust or rust.

## Honesty

After each step, open every picture you made and look at it. List what is wrong before you say what is good. Never say a check passed unless you ran it and can show its output. Say plainly what is missing.
