# Handing work to Gemini in Antigravity

Two packages are ready: the announcer's voice, and eight new stages. They do not depend on each other, so you can run the voices first or in between.

## 1. Announcer voices (Voicebox MCP)

Paste `prompts/announcer_voices.md`. It makes 92 new lines: names for the new stages, new calls such as headshots and comebacks, and more takes of the old ones so that they repeat less. The list to read or change is `voices/LINES.md`.

Two more announcers in the style of old arena shooters, deep Titan and cold Siren, are in `prompts/arena_announcers.md`: 116 short lines each. The words are in `voices/arena/LINES.md`. Their voice appears in the game settings once the recordings are in.

You need Voicebox open on the PC. Add its server to Antigravity: Manage MCP Servers, View raw config, then the `voicebox` entry from `handoff/mcp_config.json`. If Antigravity does not accept `url`, try `serverUrl`; if that fails too, use the `voicebox-mcp` program that comes with Voicebox (Settings, MCP shows its path).

**What is still missing** is in `missing_audio/PROMPT.md`: 33 lines and 40 sounds in one prompt, for Voicebox and audio-studio.

## 2. New stages (Blender MCP)

Each has a block plan, a brief, look settings, skies and its own prompt. Gemini builds the models, textures and pictures on your PC. Claude checks the result and puts it in the game.

| Order | Stage | Prompt | Why this order |
| --- | --- | --- | --- |
| 1 | Treetops | `prompts/treetops.md` | The most different one: fights on decks in giant trees, 26 m up |
| 2 | Mall of Asia | `prompts/mall_of_asia.md` | Open air, and its shop fronts help the other malls |
| 3 | Megamall | `prompts/megamall.md` | First indoor stage: ice rink under three galleries |
| 4 | Glorietta | `prompts/glorietta.md` | Same parts, round centre |
| 5 | Ali Mall | `prompts/ali_mall.md` | Same parts, spiral car ramp |
| 6 | BGC | `prompts/bgc.md` | Glass towers |
| 7 | Manila Zoo | `prompts/manila_zoo.md` | Rock and plants, the hardest to make look real |
| 8 | Manila Ocean Park | `prompts/ocean_park.md` | Water light indoors |

`gemini/NEW_STAGES_PLAN.md` says what is known about each real place and what is a choice for the game. **Before you start a stage, look at current photos of the place and tell Gemini what to correct.** The plans come from written descriptions only.

Do one stage at a time. The first seven stages (Vigan, Binondo, Divisoria, Abo, Laot, Terraces, Palawan) are already delivered: do not run their prompts again. Do not give Gemini the game code or the shared Python modules: Claude is working on those.

## Set up once

You need Blender 4.5 LTS or newer, Antigravity and Git on the PC. A graphics card that Cycles can use saves a lot of time.

**1. Get the files.** This skips the large explosion data:

```bash
git clone --filter=blob:none --sparse https://github.com/vmaceda/sabit.git
```

```bash
cd sabit
```

```bash
git sparse-checkout set blender-kit/blender blender-kit/stages blender-kit/handoff blender-kit/gemini blender-kit/textures/boards blender-kit/textures/adobe_block blender-kit/textures/cobble_wet blender-kit/textures/capiz_shell blender-kit/textures/clay_roof_tile blender-kit/textures/lime_plaster blender-kit/textures/dark_timber blender-kit/textures/rampart_grass blender-kit/textures/leaf_cards blender-kit/textures/viaduct_concrete blender-kit/textures/rusted_yero blender-kit/textures/rain_asphalt blender-kit/textures/eroded_mud blender-kit/textures/flood_water blender-kit/textures/jeepney_paint public/audio/announcer src/audio
```

If you already have the folder from last time, run these two in it instead:

```bash
git pull
```

```bash
git sparse-checkout add public/audio/announcer src/audio
```

**2. Install uv.** On Windows, then open a new terminal:

```powershell
winget install --id=astral-sh.uv -e
```

**3. Install MCP for Blender** (it used to be called `blender-mcp`). This installs the Blender add-on and sets up the AI apps it finds, Antigravity included:

```bash
uvx mcp-for-blender setup
```

Restart Antigravity. In Blender's 3D view press `N`, open the **MCP for Blender** tab and start the server if it is not running. If the tab is missing, turn on **Interface: MCP for Blender** in Edit > Preferences > Add-ons.

**4. Only if Antigravity does not list the Blender server:** open Manage MCP Servers, choose View raw config, and add the `blender` entry from `handoff/mcp_config.json`. Keep any servers already there. If it cannot start `uvx` on Windows, replace `"uvx"` with its full path, which `where uvx` prints. Have only one app connected to Blender at a time.

Your content is not sent to the makers unless you opt in. Leave the telemetry box in the add-on settings unticked. To switch off all usage data, copy the `env` part of `handoff/mcp_config.json` into the entry that setup made.

**5. Check Python**, in the `blender-kit` folder. This fetches what the scripts need and should end with "0 passed" or a list of FAIL lines, because nothing is built yet:

```bash
uv run --no-project --with numpy --with scipy --with pillow python blender/check_location.py treetops textures
```

**6. Test it.** Open the `sabit` folder in Antigravity and paste this:

> Use the Blender MCP server. Run Python in Blender that adds `blender-kit/blender` to `sys.path`, imports `sabit_stage as ss`, and calls `ss.blockout(ss.module(ss.load("stages/treetops/blockout/modules.json"), "landmark"))`. Take a viewport screenshot and tell me what you see. Change no files.

You should see a tower of hanging roots between giant trunks. If you do, everything works.

## For each stage

1. Start a new Antigravity conversation in the `sabit` folder.
2. Paste the whole of `handoff/prompts/<stage>.md`.
3. Gemini stops after each of its five steps and shows pictures. Look at them, ask for changes, then say "go on".
4. At the end it runs `check_location.py`. Ask for the full output. Every line should say PASS, or Gemini must say why not.
5. Let it push the branch `gemini/<stage>`. Then tell Claude: "Treetops is pushed, check it and add it to the game."

Save your Blender file before you start: the MCP server runs any code Gemini writes. Leave Antigravity's approval for terminal commands on.

## Other work you can hand over

| Job | Where | Tool |
| --- | --- | --- |
| Stage sounds and commentator lines | `gemini/STAGE_SOUND_PROMPTS.md` | audio-studio MCP |
| Concept paintings, new texture ideas | `gemini/GEMINI_PROMPTS.md`, part A | Gemini images |
