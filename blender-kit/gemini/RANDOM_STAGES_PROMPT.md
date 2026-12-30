# SABIT: commentator, deathmatch and random Philippine stages

One master prompt in three parts, because three different tools do the work.

| Part | Paste it into | What comes back |
| --- | --- | --- |
| 1. Game | Claude Code, opened on the `sabit` repo | Louder commentator, two deathmatch modes, the random stage builder |
| 2. Graphics | Gemini connected to Blender through MCP, with the `blender-kit` folder on the same computer | Sheets, textures, depth, parallax plates and `.glb` models for eight locations |
| 3. Sound | Gemini connected to audio-studio MCP | Stage, team and commentator sounds |

**Order:** run the first job of Part 1 (the commentator) at any time. Then run Part 2 for one location, bring it into the game with Part 1, and play it before making the other seven. Part 3 can run alongside.

---

## Part 1. Game prompt (Claude Code)

> You are working on SABIT, a browser first-person shooter in TypeScript, three.js and Rapier, live on GitHub Pages. Read `README.md`, `src/game/Game.ts`, `src/ai/BotManager.ts`, `src/world/ManilaDistrictBuilder.ts`, `src/audio/MusicPlayer.ts` and `src/audio/CommentatorSystem.ts` before changing anything. Do the three jobs below in order. After each one, run the type check, the build and `npm test`, play-test it in a browser, and show me the result before you start the next.
>
> ### Job 1. The commentator must always be heard over the music
>
> **What is wrong now.** The recorded commentator lines measure about -20 LUFS. The four game tracks measure about -12 LUFS. With the default settings (master 0.8, music 0.7, commentator 0.9) the music plays about 6 dB louder than the voice. The music is only lowered on the pause menu, never while someone speaks.
>
> **What I want.**
> - While a commentator line plays, the voice is at least 10 LU louder than the music at default settings.
> - Send the music and the commentator through Web Audio gain nodes in the shared audio context. Do not rely on `HTMLAudioElement.volume`, which iPhones ignore.
> - Even out the source levels: bring the voice to about -15 LUFS with a limiter so it never clips, and trim the music to about -18 LUFS.
> - When a line starts, lower the music by 12 dB over 0.15 s. Hold it down between lines that are less than 0.6 s apart, then bring it back over 0.8 s. Lower gunfire and explosions by 3 dB at the same time, so the fight stays loud but the words are clear.
> - Cut a gentle 3 dB dip in the music between 1 and 4 kHz while the voice plays.
> - Player and enemy radio lines lower the music by 6 dB.
> - Lines spoken by the browser's own voice cannot go through Web Audio. Lower the music for them in the same way.
> - The music must return to normal if a line is cut off, muted, fails to load, or the match ends or pauses in the middle of it.
> - The volume sliders keep working. Someone who sets the commentator to zero or mutes it gets no lowering.
>
> **Prove it.** Render a match start, a multi kill and a wave clear with music and gunfire, measure voice and music separately, and give me the numbers before and after.
>
> ### Job 2. Deathmatch
>
> There is no online play. Every other fighter is a computer-controlled bot. The mode the code calls `deathmatch` is really a solo Score Attack, so rename it to `scoreattack` in the code, keep its rules, and carry saved best scores over from `sabit.best.deathmatch`.
>
> Add two modes to the title menu:
>
> | | Deathmatch | Team Deathmatch |
> | --- | --- | --- |
> | Sides | Everyone for themselves: you and 7 bots | 6 v 6: you and 5 bots against 6 bots |
> | Win | First to 25 kills, or most after 8 minutes | First team to 50 kills, or most after 10 minutes |
> | Tie | One more minute, next kill wins | One more minute, next kill wins |
> | Respawn | 3 s | 4 s, on your team's side |
> | Stage | Random | A new random stage every match |
>
> - Teams are the **Eagles** (teal `#22a3a0`) and the **Crocs** (orange `#e8711a`). Show the team by armour colour, an outline and a shape above the head (a circle for the Eagles, a diamond for the Crocs), so it still works for colour-blind players.
> - Bots only fight the player today. They must now choose targets among all enemies, shoot and hurt each other, notice who shot them, and die to each other. Kills by bots count for their side.
> - Friendly fire is off. Your own grenades still hurt you.
> - Teammates spread out, move with you about a third of the time, and never stand in your line of fire for more than a second.
> - Spawns: at least 25 m from any enemy, out of every enemy's sight, never the same point twice in a row. Two seconds of protection, which ends when you fire.
> - Drops, armour plates, grenades, zip lines and bullet time work as they do now. Bullet time slows everyone.
> - HUD: both scores with a bar, time left, a kill feed (killer, weapon, victim), and a scoreboard on Tab, on the gamepad's Back button and on a touch button. The end screen shows the result, your kills, deaths and assists, the best fighter, and **Next match**.
> - New commentator lines are listed in Part 3. Until recordings exist, use the browser voice, as the game does now.
>
> ### Job 3. Random stages
>
> **Structure.** Split the current map builder so a stage is data plus modules. Keep today's Manila map as a fixed stage and make it one of the choices. Every stage must return the same `District` object the game already uses, so bots, cover, vehicles, zip lines and spawns keep working.
>
> **Grid.** The playable area is 160 x 160 m, split into 5 x 5 cells of 32 m. Each module fills one cell, or two side by side. Every cell edge has one socket: `road` (12 m wide, centred, level with the ground), `path` (4 m), `water`, `wall`, or `deck` (an elevated walkway 12 m up). Two cells may only meet where their sockets match.
>
> **Assembly.**
> 1. Pick a location that was not used in the last two matches, then a time of day and a weather from that location's list.
> 2. Create a seed. The same seed must always build the same stage. Show it on the pause menu and accept it as `?stage=<location>&seed=<number>` in the address.
> 3. Place one landmark at or next to the centre, then two team bases at opposite ends, then fill the rest by matching sockets.
> 4. Add cover, vehicles, signs, plants and wires from the location's props list.
> 5. Check it. If any check fails, rebuild with the next seed, up to 20 times, then use a hand-checked seed for that location.
>
> **Checks every stage must pass.**
> - Every walkable area can be reached from both bases, with at least three separate routes between them.
> - The shortest route from each base to the centre differs by less than 10%.
> - No spawn sees another team's spawn, and no perch sees into a base.
> - No open stretch is longer than 45 m without cover on both sides.
> - At least 24 hook points above 6 m, no more than 22 m apart, so a player can cross the whole stage without touching the ground.
> - At least 6 marksman perches, 30 cover pieces and 4 vehicles that can explode.
> - Nobody can fall out of the world or get stuck. Deep water puts you back at the nearest shore after 2 s.
>
> **Look.** Each stage sets its own sky, sun, fog, clouds, water, ground wetness, motion blur and colour grade from the table in Part 2, section 2.4. Reuse the shared effects and change their settings. Do not write a separate shader for each location.
>
> **Speed.** Load a location's models and textures only when it is picked, with a loading screen showing its name. No more than 8 MB of extra download per location and 4 s to build on a mid-range laptop. Free the old stage's memory when the match ends: ten matches in a row must not grow memory by more than 10%. Keep 60 frames a second on a mid-range laptop and 30 on a recent phone. The quality setting turns clouds, water detail and motion blur down first.
>
> **Prove it.** Build 200 seeds for each location without drawing them and report how many passed first time, how many were rebuilt and how many used the hand-checked seed. Then play one match in each location, check ten matches in a row for memory, and show me a screenshot of each location from a team base, the centre and a rooftop.
>
> Do not weaken or delete existing tests to make them pass. Add tests for the seed, the socket rules, the stage checks, the scoring and the music lowering. Ask me before you push to `main`.

---

## Part 2. Graphics prompt (Gemini with Blender MCP)

Attach `blender-kit/README.md`, `characters/fighters_in_scene.jpg`, `parallax/composite.jpg` and one board from `textures/boards/`.

> You are the environment artist for SABIT, a realistic first-person shooter set in the Philippines. You control Blender through MCP. The folder `blender-kit` already holds the project's Python modules, textures, characters, weapons and explosions. Read its README first and reuse what is there:
>
> - `sabit_kit.py`: `sk.pbr()` for materials, the node groups *SABIT Erosion Noise* and *SABIT Wave Shader*, `sk.flood()` for water, `sk.atmosphere()` for sky, sun and fog, `sk.cycles()` for render settings.
> - `sabit_fighters.py`, `sabit_weapons.py`, `sabit_gear.py`, `sabit_blast.py`, `sabit_loot.py`: characters, guns, hook and ropes, explosions, armour and drops.
>
> Work in metres with Z up. Make everything from geometry, noise and the kit's own maps. Use no stock photos, no real brand names, no real shop names, no flags on destructible objects and no portraits of real people. Write all signs in English with invented names, as the rest of the game does. Churches, mosques and shrines are scenery only: they cannot be destroyed, and no fighting positions go inside them.
>
> **Work on one location at a time, starting with Intramuros. Stop after each numbered step in 2.1, show me the renders, and wait for my answer.**
>
> ### 2.1 Steps for each location
>
> 1. **Blockout.** Every module as plain boxes on the 32 m grid, one sample stage put together from them, and a top view with routes, bases and hook points drawn on it.
> 2. **Textures.** The sets listed for the location in 2.3.
> 3. **Modules and props.** Finished models with materials, then the module sheet.
> 4. **Look.** Sky, clouds, water, fog, blur and grade from 2.4, then the environment sheet.
> 5. **Explosions.** The location's explosion sheet from 2.5.
> 6. **Characters.** The location's outfits from 2.6.
> 7. **Depth and parallax.** Depth, normals and plates from 2.7.
> 8. **Export.** `.glb` files and `stage.json` from 2.8, then the checks in 2.9.
>
> ### 2.2 Modules every location needs
>
> | Module | Cells | Purpose |
> | --- | --- | --- |
> | Landmark | 2 | The thing you remember. Climbable, with at least 6 hook points |
> | Team base, A and B | 1 each | Three exits, solid cover, no view in from above |
> | Straight road, corner, T, crossing | 1 each | The road network. Two versions of each |
> | Dense block, A, B and C | 1 each | Buildings with a way through the ground floor and a roof you can stand on |
> | Open plaza or water | 1 | Low cover and long views |
> | High route | 1 | Bridge, walkway, scaffolding or cliff ledge at 6 to 12 m |
> | Edge, straight and corner | 1 each | Closes off the stage without looking like a wall |
>
> Give each location at least 12 props: 4 solid cover pieces, 4 that break, 2 vehicles that can explode and 2 plants or hanging things.
>
> ### 2.3 The eight locations
>
> | # | Folder name | Place | Landmark | Main modules and props | New texture sets |
> | --- | --- | --- | --- | --- | --- |
> | 1 | `intramuros` | Walled old city, Manila | Stone gate and rampart with a grass top | Bahay na bato houses, cobbled lanes, arcades, bastion ramps; kalesa carriage, cannon, clay jars, capiz windows | `adobe_block`, `cobble_wet`, `capiz_shell`, `clay_roof_tile` |
> | 2 | `binondo` | Chinatown and Escolta, Manila | Steel arch bridge over an estero with a painted archway | Narrow shophouses, art deco corners, canal steps, wire tangles; fruit carts, lantern strings, delivery trikes | `deco_plaster`, `painted_shutter`, `canal_mud`, `glazed_tile` |
> | 3 | `divisoria` | Night market, Manila | Three-storey market hall with an open atrium | Tarp alleys, stall rows, loading bays, roof car park; crates, sacks, hanging clothes, parols | `tarp_blue`, `market_floor_wet`, `jute_sack`, `corrugated_painted` |
> | 4 | `vigan` | Spanish-era street, Ilocos | Bell tower and plaza | Long two-storey houses with carriage doors, courtyards, pottery kiln; kalesa, burnay jars, wooden balconies | `vigan_brick`, `narra_wood`, `whitewash_peeling`, `cobble_dry` |
> | 5 | `terraces` | Rice terraces, Cordillera | Carved terraces with a suspension bridge across the valley | Stone paddy walls, thatched huts on posts, stream crossings, view deck; rice stacks, carabao sled, bamboo fences | `terrace_stone`, `paddy_water_mud`, `thatch_cogon`, `rice_seedling` |
> | 6 | `palawan` | Limestone island cove, Palawan | Karst arch with a rope route over the lagoon | Beach huts, cliff ledges, cave tunnel, jetty; bangka boats, nets, drums, palms | `karst_limestone`, `coral_sand`, `bangka_paint`, `reef_shallow` |
> | 7 | `laot` | Stilt village on the sea, Sulu Sea | Two-level wooden market on posts | Plank walkways, houses on stilts, boat shed, fish pens; vinta boats with bright sails, drying fish, water tanks | `driftwood_plank`, `nipa_wall`, `sail_striped`, `barnacle_post` |
> | 8 | `abo` | Town under a smoking volcano, Bicol | Half-buried stone bell tower in dark ash | Ash-covered streets, lava rock channels, evacuation school, bus yard; jeepneys under ash, sandbags, tents | `volcanic_ash`, `lava_rock`, `ash_dusted_yero`, `scorched_plaster` |
>
> Also reuse the kit's `viaduct_concrete`, `rusted_yero`, `rain_asphalt`, `eroded_mud`, `flood_water` and `jeepney_paint`.
>
> **Every texture set** goes in `textures/<name>/`, 2048 x 2048, seamless on all four edges: `<name>_basecolor.jpg`, `_normal_gl.png` (OpenGL, green up), `_roughness.jpg`, `_metallic.jpg`, `_ao.jpg`, `_orm.jpg` (red AO, green roughness, blue metallic), `_height.png` (16-bit) and `info.json` with the real tile size, the height range in metres and the mid level. Add a labelled board in `textures/boards/`.
>
> **Erosion noise** has to follow the material, not sit on top of it as dirt. Carve it along the fall line over four or more octaves, and let the same field drive height, roughness and colour:
> - Stone and plaster: rain channels under ledges, salt bloom at the base, spalled corners.
> - Limestone: vertical flutes, undercut waterline, sharp ridges.
> - Wood: grain raised by sun and salt, split ends, dark water marks.
> - Metal: rust running down from screws and seams.
> - Earth and ash: branching gullies, fans of loose material at the bottom.
>
> **Real values.** Metallic is 0 or 1, apart from thin dust and rust. Plaster and stone roughness 0.75 to 0.95, wet stone 0.15 to 0.35, painted wood 0.45 to 0.7, glazed tile 0.1 to 0.25. Keep base colours between 30 and 240 sRGB.
>
> ### 2.4 Look of each stage
>
> Give every location all its times of day. Save each as a preset in `stage.json`. Starting values:
>
> | Location | Times of day | Sun height | Air (atmospheric scattering) | Clouds (volumetric) | Water (wave shader) | Colour grade |
> | --- | --- | --- | --- | --- | --- | --- |
> | `intramuros` | Late gold, after rain | 13°, 30° | Warm haze, fog 0.009, strong towards the sun | Broken cumulus, cover 0.45, base 900 m | Puddles, waves 2 mm | Amber light, teal shadows, contrast +10% |
> | `binondo` | Blue hour, rainy night | -4°, night | Damp, fog 0.014, lantern glow | Low overcast, cover 0.9 | Canal, waves 3 cm, 1.2 m long, murky | Red and jade accents, black lifted 3% |
> | `divisoria` | Night, dawn | night, 4° | Smoke from grills, fog 0.018 | None at night, thin high cloud at dawn | Wet floor, puddles | Mixed neon and tungsten, saturation +8% |
> | `vigan` | Noon, dusk | 62°, 5° | Clear and dry, fog 0.003 | Small fair-weather cumulus, cover 0.25 | None | Clean white, soft terracotta, film shoulder |
> | `terraces` | Misty morning, storm coming | 12°, 35° behind cloud | Valley mist, fog 0.02 that thins above 25 m | Cloud below the ridge, cover 0.7, tall towers | Still paddies, waves 1 mm, mirror-like | Fresh greens held back 10%, cool shadows |
> | `palawan` | Midday, sunset | 58°, 6° | Sea haze, fog 0.004 | Trade-wind cumulus, cover 0.35 | Lagoon, waves 12 cm, 4 m long, turquoise by depth, foam at rocks, caustics | Bright, turquoise and cream, highlights rolled off |
> | `laot` | Sunrise, squall | 7°, 25° behind rain | Salt haze, fog 0.006; squall 0.02 with rain | Sunrise streaks; squall wall, cover 0.95 | Open sea, waves 25 cm, 7 m long, foam at posts | Pink and cobalt; squall loses 25% colour |
> | `abo` | Ash noon, glowing night | 50° behind ash, night | Ash in the air, fog 0.016, grey-brown | Ash column over the cone, wide anvil, lit orange from below at night | Ash-choked stream, slow and grey | Near monochrome with orange kept |
>
> - **Wave shader:** six or more Gerstner waves with deep-water dispersion, driven by scene time, plus fine ripples, foam on crests and at contact lines, and colour that deepens with depth. Boats and floating props follow the same waves.
> - **Atmospheric scattering:** physical sky with a matching sun and fog that thins with height. Far objects shift towards the sky colour, most of all towards the sun.
> - **Volumetric clouds:** real volumes in Blender, shaped by layered noise with eroded edges, lit through with a bright rim near the sun. They cast soft moving shadows on the ground. Bake each to a 4K sky panorama (HDR and JPG), and a small seamless density texture for the browser.
> - **Motion blur:** 180° shutter at 24 frames a second in the renders. In the game use it for camera turns, vehicles, debris and zip-line speed only, at up to 40% strength, never on the gun or the crosshair, with a switch to turn it off.
> - **Colour grade:** work in AgX. Deliver one 32-point `.cube` table per preset. Enemies, pick-ups and team colours must still stand out after grading: check them in a small side-by-side image.
>
> ### 2.5 Explosion sheets
>
> Use `sabit_blast.py` as the base. Make one 4K sheet per location with 8 numbered stages: before, flash, fireball, shockwave, debris, smoke column, fire, aftermath. Visual effect only: show nothing about how any device is built.
>
> | Location | What blows up | What makes it different |
> | --- | --- | --- |
> | `intramuros` | Generator cart, supply truck | Stone chips and lime dust, roof tiles sliding off |
> | `binondo` | Delivery truck, canal barge | Ring wave down the canal, lanterns swinging, wet steam |
> | `divisoria` | Cooking gas stall, jeepney | Burning tarps, cloth scraps, sparks from wires |
> | `vigan` | Kiln shed, tour van | Red brick dust, clay shards, wooden shutters |
> | `terraces` | Farm tractor, fuel drums | Mud fountain, paddy wall giving way, water spilling down a level |
> | `palawan` | Bangka boat, fuel drums | Water column, spray, sand crater, floating planks |
> | `laot` | Motorboat, boat shed | Walkway planks lifting in sequence, burning sail, steam |
> | `abo` | Bus, gas tank trailer | Ground ash thrown into a rolling cloud, glowing rocks |
>
> For each: a 64-frame flipbook with colour, heat, depth and normal sheets, matching `effects/flipbooks/`; a scorch decal and a crater or ring-wave decal; the wreck as `.glb`; and one shot of it in the location.
>
> ### 2.6 Character sheets
>
> Keep the bodies, helmets and silhouettes of the Enforcer, Marksman and Raider, so players always know what they face. For each location make an outfit from local cloth and weather gear, in both team colours:
>
> - One 4K sheet per fighter and location: front, three-quarter, side and back on one baseline, a close-up of the materials, and both team colours.
> - Examples: ash goggles and wrapped cloth for `abo`; salt-faded rash guard and rope belt for `palawan`; woven-cloth trim inspired by Cordillera weaving for `terraces`, as a pattern of your own and not a copy of a community's sacred design.
> - Deliver the texture maps for the existing UVs. Do not change the mesh or the joints.
>
> ### 2.7 Sheets, depth and parallax
>
> **Module sheet**, `stages/<location>/module_sheet.jpg`, 3840 x 2160: every module from the same three-quarter angle, with its name, cell size, sockets and hook points marked, and a 1.8 m figure for scale.
>
> **Environment sheet**, `stages/<location>/environment_sheet.jpg`, 3840 x 2160: a wide view, a street-level view, a rooftop view, every time of day, close-ups of three materials, and the palette with hex codes.
>
> **Stage sheet**, `stages/<location>/stage_sheet.jpg`, 3840 x 2160: three random stages from different seeds, each from above and at eye level, with both bases, routes, hook points and sight lines drawn on the top views.
>
> **Depth and normals**, in `depth/`: for the wide view, street view and module sheet. 16-bit PNG and 8-bit JPG, white near. Write the near and far distances in metres to a JSON file beside each one.
>
> **Parallax plates**, in `parallax_<location>/`: `01_foreground.png`, `02_street.png`, `03_landmark.png`, `04_far_buildings_or_hills.png`, `05_clouds.png`, `06_sky.png`, at 3840 x 2160 with alpha and 20% extra around the edges. Add `plates.json` with each plate's distance in metres, the flat composite and a moving preview. Leave no holes behind a nearer plate.
>
> ### 2.8 Files for the game
>
> - `stages/<location>/<module>.glb`: metres, Y up, centred on its cell, ground at 0, one material per texture set.
> - Three levels of detail: near, 50% and 15% of the triangles. A near module stays under 25,000 triangles and a prop under 3,000.
> - Simple box or convex collision shapes named `COL_<surface>_<n>`, where surface is `concrete`, `asphalt`, `metal`, `wood` or `glass`.
> - Empties named `HOOK_`, `PERCH_`, `COVER_`, `SPAWN_A_`, `SPAWN_B_`, `VEHICLE_`, `LIGHT_` and `SOCKET_<N|E|S|W>_<type>`.
> - Game textures at 1024 x 1024 as WebP, up to 8 sets per location, with the whole location under 8 MB compressed.
> - `stage.json`: module list with size, sockets and how often each may appear; props; vehicles; look presets from 2.4; palette; and three hand-checked seeds.
> - `sabit_stage.py` in `blender/`, with `ss.build("intramuros", seed=7, time="late_gold")` that puts together the same stage in Blender from `stage.json`. Save one ready-to-open `.blend` per location.
>
> ### 2.9 Before you say a location is done
>
> - Open the finished renders and look at them. No black or missing parts, no floating objects, no gaps at cell edges, no visible repeats in textures, no unreadable or cut-off labels.
> - Every texture tiles: show it 3 x 3.
> - Every socket type meets every matching one without a step or gap.
> - Load each `.glb` into an empty scene to check its size, direction and materials.
> - Every file named in `stage.json` exists.
> - Tell me plainly what is missing, unfinished or not checked.

---

## Part 3. Sound prompt (Gemini with audio-studio MCP)

**Newer and fuller version:** use `STAGE_SOUND_PROMPTS.md` with `stage_sounds.json` instead of this part.

> You make the sounds for SABIT, a realistic first-person shooter set in the Philippines, using the audio-studio MCP tools. Make every file in the tables below.
>
> **Style.** Realistic modern shooter sound. No music inside sound effects. 48 kHz, 24-bit WAV; mono for one-shots, stereo for loops. No silence at the start. Peak at -3 dBFS. Loops must repeat without a click or a bump in level. When there are several takes, keep the character, vary the detail, and add `_1`, `_2` and so on. Do not use recordings of real people, songs, prayers or calls to prayer.
>
> **Then** save a copy of each as OGG at about 128 kbps, and write a manifest that lists the takes under each name, like this: `{"amb_vigan": ["amb_vigan.ogg"], "step_ash": ["step_ash_1.ogg", "step_ash_2.ogg"]}`.
>
> Start with `amb_intramuros`, `water_explosion_near`, `tdm_kill_team`, `step_wood_plank` and `tdmStart_0`, and wait for my answer before you make the rest.
>
> ### 3.1 Background loops (stereo, 60 s)
>
> | File | Prompt |
> | --- | --- |
> | `amb_intramuros` | Quiet old stone streets in late afternoon. Distant city traffic behind thick walls, pigeons on tiles, a far bicycle bell, light wind over grass on the rampart. |
> | `amb_binondo` | Narrow Chinatown street in light rain at night. Drips from awnings onto canvas, a small canal slapping its walls, neon buzz near 120 Hz, a metal shutter rattling far off. No words. |
> | `amb_divisoria` | Large covered night market, emptied in a hurry. Loose tarps flapping, a generator humming near 100 Hz, a grill still sizzling, hangers ticking on a rail. |
> | `amb_vigan` | Hot, still colonial street at noon. Cicadas far away, a wooden shutter creaking, dry leaves scraping across cobbles, one distant rooster. |
> | `amb_terraces` | Mountain rice terraces in morning mist. Water trickling from level to level, frogs, a few birds with a long natural echo across the valley, soft wind in grass. |
> | `amb_palawan` | Sheltered limestone lagoon. Small waves on coral sand, water knocking in rock hollows, palms rustling, swiftlets chirping high on the cliff. |
> | `amb_laot` | Stilt village above the sea. Swell washing round wooden posts, planks creaking slowly, sails flapping, boats knocking together, a few gulls. |
> | `amb_abo` | Town under a restless volcano. Very low rumble near 30 Hz that comes and goes, fine ash hissing on tin roofs, muffled air, a loose sheet of metal tapping. |
>
> ### 3.2 Weather and nature
>
> | File | Length | Takes | Prompt |
> | --- | --- | --- | --- |
> | `rain_tin_roof` | 30 s loop | 1 | Heavy tropical rain on corrugated metal, heard from underneath. |
> | `rain_open` | 30 s loop | 1 | Heavy tropical rain on wet paving and puddles, out in the open. |
> | `rain_sea` | 30 s loop | 1 | Rain falling on open water, wide and soft. |
> | `wind_mountain` | 30 s loop | 1 | Steady ridge wind with slow gusts and tall grass. |
> | `wind_squall` | 30 s loop | 1 | Violent sea squall, gusts with spray and rope whistling. |
> | `thunder_near` | 6 s | 3 | Sharp crack, then a heavy roll over 5 s. |
> | `thunder_far` | 8 s | 3 | Low distant roll with no crack. |
> | `volcano_boom` | 7 s | 3 | Deep muffled blast far away, a pressure thump, then a long rumble below 60 Hz. |
> | `ash_fall` | 30 s loop | 1 | Fine grit pattering softly on metal and cloth. |
>
> ### 3.3 Footsteps and landings
>
> | File | Length | Takes | Prompt |
> | --- | --- | --- | --- |
> | `step_cobble` | 0.3 s | 6 | Combat boot on uneven wet cobbles. Hard heel, slight grit. |
> | `step_wood_plank` | 0.35 s | 6 | Boot on a hollow plank walkway above water, with a faint creak. |
> | `step_sand` | 0.35 s | 6 | Boot pushing into dry coral sand, soft crunch. |
> | `step_mud` | 0.4 s | 6 | Boot in a flooded paddy. Splash, suck and release. |
> | `step_ash` | 0.35 s | 6 | Boot in ankle-deep ash. Very soft, dry and muffled. |
> | `step_shallow_water` | 0.4 s | 6 | Boot in water over the ankle. |
> | `land_wood_plank` | 0.6 s | 3 | Armoured body landing on a plank walkway. Boom, creak, and the posts taking the load. |
> | `land_sand` | 0.5 s | 3 | Armoured body landing in dry sand. Deep and dull with a spray of grains. |
> | `water_fall_in` | 1.4 s | 3 | Armoured body falling into deep water. Heavy splash, rush of bubbles, spray falling back. |
> | `water_climb_out` | 1.2 s | 3 | Climbing out of the water. Water pouring from cloth and gear. |
>
> ### 3.4 Breaking things and explosions
>
> | File | Length | Takes | Prompt |
> | --- | --- | --- | --- |
> | `break_adobe` | 1.0 s | 4 | Block of old volcanic stone breaking. Dull crack, crumbling lumps, dust settling. |
> | `break_roof_tiles` | 1.4 s | 3 | Clay roof tiles sliding, then smashing one after another on cobbles. |
> | `break_clay_jar` | 0.9 s | 4 | Large clay jar shattering. Hollow pop, thick shards, a last piece rocking. |
> | `break_capiz` | 0.8 s | 3 | Capiz-shell window breaking. Thin, papery and bright, lighter than glass. |
> | `break_bamboo` | 0.8 s | 4 | Bamboo poles splitting under force. Sharp hollow cracks at different pitches. |
> | `break_thatch` | 0.7 s | 3 | Dry thatch torn apart. Rustle and small twigs snapping. |
> | `tarp_rip` | 0.7 s | 3 | Plastic tarp tearing under load, then flapping. |
> | `water_explosion_near` | 3.0 s | 3 | Explosion at the water surface, close. Hard thump, a wall of water going up, heavy rain-back from 1.0 s. |
> | `water_explosion_far` | 3.0 s | 3 | The same from 60 m. Softer thump, long hiss of spray. |
> | `boat_break` | 2.0 s | 3 | Wooden outrigger boat breaking up. Hull crack, floats snapping, planks slapping the water. |
> | `ash_explosion` | 3.0 s | 3 | Vehicle explosion in deep ash. Muffled blast, a long soft roar of ash rolling outwards. |
> | `tiles_debris_rain` | 2.0 s | 3 | Small stone and tile pieces raining on roofs and paving after a blast. |
> | `paddy_wall_collapse` | 2.5 s | 2 | Terrace wall giving way. Stones grinding, mud sliding, water pouring down a level. |
> | `plank_wave` | 1.6 s | 3 | Shockwave running along a plank walkway. A fast row of wooden knocks moving away. |
>
> ### 3.5 Team deathmatch
>
> | File | Length | Takes | Prompt |
> | --- | --- | --- | --- |
> | `tdm_kill_team` | 0.35 s | 2 | A teammate gets a kill. Soft low double tick, much quieter than the player's own kill bell. |
> | `tdm_lost_mate` | 0.4 s | 2 | A teammate goes down. Short falling two-note tone, dull and quiet. |
> | `tdm_lead_taken` | 0.9 s | 1 | Your team takes the lead. Rising brass-like synth hit on a deep drum. |
> | `tdm_lead_lost` | 0.9 s | 1 | Your team loses the lead. The same drum with a falling tone. |
> | `tdm_last_minute` | 1.5 s | 1 | One minute left. Two hard clock strikes with a low pulse beneath. |
> | `tdm_countdown_tick` | 0.15 s | 3 | Last ten seconds. Dry wooden tick, slightly higher each take. |
> | `tdm_sudden_death` | 1.8 s | 1 | Sudden death begins. Deep drum, breath of silence, metallic swell. |
> | `tdm_win` | 3.0 s | 1 | Victory hit. Agung-style gong and big drums with a bright tail. |
> | `tdm_lose` | 3.0 s | 1 | Defeat hit. Low gong, slow falling tone. |
> | `respawn_in` | 0.8 s | 2 | Returning to the fight. Fast air rush in, gear settles, soft click. |
> | `spawn_shield_off` | 0.3 s | 2 | Spawn protection ends. Small electric pop, falling. |
> | `scoreboard_open` | 0.2 s | 2 | Scoreboard opens. Dry card-like flick. |
> | `stage_reveal` | 3.0 s | 1 | New stage shown before a match. Low swell with kulintang-like metal notes, then a clean hit at 2.4 s. |
>
> ### 3.6 Commentator lines
>
> Same voice as the existing `announcer_` files: excited stadium commentator, English with a light Filipino accent. Clear consonants, no background, no echo. **Level these to -15 LUFS with peaks under -1 dBFS**, so they stay above the music. Up to 3.5 s each. The file name is the cue name and a number from 0.
>
> | Cue | Lines |
> | --- | --- |
> | `dmStart` | "Eight fighters, no friends! Go!" / "Every fighter for themselves! Hooks hot!" |
> | `tdmStart` | "Eagles against Crocs! Pick your side of the street!" / "Two teams, one stage. Fight on!" |
> | `leadTaken` | "We have a new leader!" / "And they take the lead!" |
> | `leadLost` | "The lead is gone! Get it back!" / "They have slipped behind!" |
> | `tied` | "All square! Nothing in it!" / "Dead level!" |
> | `tenToGo` | "Ten kills from victory!" / "Ten more and it is over!" |
> | `lastMinute` | "Sixty seconds! Leave nothing behind!" / "Final minute!" |
> | `suddenDeath` | "Sudden death! Next kill wins!" / "One kill decides it all!" |
> | `victory` | "Victory! The crowd is on its feet!" / "That is the match! What a team!" |
> | `defeat` | "Not today! Rematch, anyone?" / "Beaten, but what a fight!" |
> | `teamWipe` | "The whole team is down!" / "Clean sweep of the street!" |
> | `savedMate` | "Saved a teammate! That is how you do it!" / "Right on time for a friend!" |
> | `stage_intramuros` | "Tonight, inside the old walls. Intramuros!" |
> | `stage_binondo` | "Lanterns, rain and rooftops. Binondo!" |
> | `stage_divisoria` | "The market is open late. Divisoria!" |
> | `stage_vigan` | "Cobbles and carriage doors. Vigan!" |
> | `stage_terraces` | "High in the Cordillera. The rice terraces!" |
> | `stage_palawan` | "Hook the cliffs, mind the water. Palawan!" |
> | `stage_laot` | "Nothing but planks between you and the sea. The stilt village!" |
> | `stage_abo` | "Ash in the air, fire on the hill. Welcome to Bicol!" |

---

## Choices made for you

Change these in the prompt before you paste it if you want something different:

- **All fighters except you are bots.** Playing online against other people needs a paid server and is a separate project.
- **Two modes:** everyone for themselves (25 kills) and 6 v 6 teams (50 kills).
- **Eight locations.** To start smaller, keep `intramuros`, `palawan` and `abo`: they look the least alike.
- **Team names:** Eagles and Crocs. A test in the repo keeps all in-game text in English.
