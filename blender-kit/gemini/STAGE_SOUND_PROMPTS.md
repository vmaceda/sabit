# Sounds for the stages and team matches

121 sounds, 334 files with all the takes, plus the commentator lines at the end. Each is a prompt for Gemini with your audio-studio MCP connected. `stage_sounds.json` holds the same 121 for batch work. Nothing here depends on the graphics, so you can start now.

This replaces Part 3 of `RANDOM_STAGES_PROMPT.md`: everything there is included, with new sounds for the props and features of each stage.

| Order | Section | Sounds | Files |
| --- | --- | --- | --- |
| 1 | Intramuros | 24 | 72 |
| 2 | Team match | 13 | 20 |
| 3 | Missing from the live game | 10 | 31 |
| 4 | Shared weather | 3 | 7 |
| 5 | Binondo | 9 | 26 |
| 6 | Divisoria | 8 | 21 |
| 7 | Vigan | 6 | 14 |
| 8 | Rice terraces | 11 | 30 |
| 9 | Palawan | 15 | 48 |
| 10 | Stilt village | 11 | 32 |
| 11 | Volcano town | 11 | 33 |

## Start here

Paste this first and attach `stage_sounds.json`.

> You are making sound effects for SABIT, a fast first-person shooter set in the Philippines where the player swings between buildings on cable gear. Use the connected audio-studio tools. Before you start, check which tools you have and their limits on length, sample rate and looping, and tell me if anything below is not possible.
>
> Style for every sound: Realistic modern shooter sound design. Dry and close unless stated, no music, no voices, no reverb tail beyond what is described. 48 kHz, 24-bit WAV, mono for one-shots, stereo for loops. No silence before the sound starts. Peak at -3 dBFS. Loops must repeat without a click or a jump in level. Do not use recordings of real people, songs, prayers or calls to prayer.
>
> Read stage_sounds.json. Each entry has a file name, a length in seconds, a number of takes, whether it loops, and a prompt. When there are several takes, keep the same character, vary the detail slightly, and add _1, _2 and so on to the file name. If a sound lists exact times, treat them as fixed.
>
> Start with these five and wait for my answer: amb_intramuros, step_cobble, break_roof_tiles, genset_blast, tdm_kill_team.

When you like those five, paste this:

> Good. Keep that character. Make every sound in the section "Intramuros", save each under its file name, then list what you made and anything that failed. Wait for me before the next section.

Then name the next section from the table. If your tools cannot read the JSON file, paste the prompts below one at a time. If they cannot make a loop as long as asked, take the longest they allow, at least 10 s for backgrounds.

**What to check**

- Backgrounds stay quiet enough to talk over, with no single sound you notice coming round again.
- With your eyes closed you can tell cobbles, planks, sand, mud and ash apart from the steps alone.
- Shell windows sound lighter and more papery than glass.
- `tdm_kill_team` is clearly quieter than your own kill sound.
- No effect contains a voice or music, apart from the short match tones.

**To put them in the game:** save as OGG in `public/audio/sfx/` and add each name to `manifest.json` there. Sounds in "Missing from the live game" play straight away. The others are new names, so I need to connect them in the game code after you add the files.

## Intramuros

Old walled city: stone, cobbles, clay roofs. The stage being built now, so make this one first.

**`amb_intramuros.wav`** · 60 s · loop
> Quiet old stone streets in late afternoon. Distant city traffic behind thick walls, pigeons on tiles, a far bicycle bell, light wind over grass on the rampart.

**`step_cobble.wav`** · 0.3 s · 6 takes
> Combat boot on uneven wet cobbles. Hard heel, slight grit.

**`break_adobe.wav`** · 1 s · 4 takes
> Block of old volcanic stone breaking. Dull crack, crumbling lumps, dust settling.

**`break_roof_tiles.wav`** · 1.4 s · 3 takes
> Clay roof tiles sliding, then smashing one after another on cobbles.

**`break_clay_jar.wav`** · 0.9 s · 4 takes
> Large clay jar shattering. Hollow pop, thick shards, a last piece rocking.

**`break_capiz.wav`** · 0.8 s · 3 takes
> Capiz-shell window breaking. Thin, papery and bright, lighter than glass.

**`tiles_debris_rain.wav`** · 2 s · 3 takes
> Small stone and tile pieces raining on roofs and paving after a blast.

**`kalesa_roll.wav`** · 6 s · loop
> Two-wheeled wooden horse carriage rolling slowly over cobbles, no horse. Iron-rimmed wheels knocking, axle creak, small harness jingle.

**`kalesa_break.wav`** · 1.6 s · 3 takes
> Light wooden carriage breaking apart. Wheel spokes snapping one after another, a lacquered panel splitting, an iron rim ringing as it falls.

**`cannon_hit.wav`** · 0.5 s · 4 takes
> Bullet striking an old solid iron cannon. Very dense, short dull clang with almost no ring.

**`well_bucket.wav`** · 1.4 s · 2 takes
> Wooden bucket knocked into a stone well. Rope running over a roller, two hollow knocks, a deep echoing splash.

**`planter_break.wav`** · 1 s · 3 takes
> Stone planter box breaking. Stone crack, damp soil spilling, leaves rustling.

**`stall_break.wav`** · 1.6 s · 3 takes
> Wooden market stall collapsing. Posts snapping, cloth awning flapping down, baskets of fruit rolling away.

**`crate_break.wav`** · 0.9 s · 4 takes
> Heavy wooden shipping crate bursting. Planks splitting, nails squealing out, boards clattering on stone.

**`genset_run.wav`** · 5 s · loop
> Small diesel generator on a cart running steadily, heard from 3 m. Low thud near 50 Hz, rattling metal cover, exhaust puffing.

**`genset_blast.wav`** · 2.8 s · 3 takes
> Diesel generator cart exploding. Engine coughs at 0.0 s, sharp metal blast at 0.25 s, fuel whoosh, sheet-metal panels landing on cobbles after 1.2 s.

**`supply_truck_blast.wav`** · 4 s · 3 takes
> Small canvas-covered supply truck exploding in a narrow stone street. Hard blast, heavy echo off stone walls, canvas burning, wooden side boards falling.

**`gas_bottle_leak.wav`** · 3 s · loop
> Hole in a cooking gas bottle. Tight, high-pressure hiss with a slight whistle, close.

**`gas_bottle_blast.wav`** · 1.8 s · 3 takes
> Cooking gas bottle bursting. Very sharp crack, a short ball of flame, a steel shell ringing as it bounces away.

**`capiz_window_slide.wav`** · 0.7 s · 3 takes
> Old wooden shell-pane window sliding in its groove. Dry wood rub, light papery rattle, soft knock at the end.

**`star_lantern_break.wav`** · 0.6 s · 3 takes
> Paper and bamboo star lantern shot apart. Thin sticks snapping, paper tearing, small bulb pop.

**`gate_tunnel_echo.wav`** · 3 s · 2 takes
> Echo tail only: one distant rifle shot ringing through a long stone gate tunnel. No direct shot, just the reflection dying away.

**`roof_tile_step.wav`** · 0.35 s · 6 takes
> Boot on old clay roof tiles. Hollow ceramic knock, tiles shifting slightly.

**`cobble_land.wav`** · 0.5 s · 3 takes
> Armoured body landing on wet cobbles. Hard thud, gear rattle, small splash.

## Team match

Interface and match moments. Useful in every stage, and in the live game first.

**`tdm_kill_team.wav`** · 0.35 s · 2 takes
> A teammate gets a kill. Soft low double tick, much quieter than the player's own kill bell.

**`tdm_lost_mate.wav`** · 0.4 s · 2 takes
> A teammate goes down. Short falling two-note tone, dull and quiet.

**`tdm_lead_taken.wav`** · 0.9 s · 1 take
> Your team takes the lead. Rising brass-like synth hit on a deep drum.

**`tdm_lead_lost.wav`** · 0.9 s · 1 take
> Your team loses the lead. The same drum with a falling tone.

**`tdm_last_minute.wav`** · 1.5 s · 1 take
> One minute left. Two hard clock strikes with a low pulse beneath.

**`tdm_countdown_tick.wav`** · 0.15 s · 3 takes
> Last ten seconds. Dry wooden tick, slightly higher each take.

**`tdm_sudden_death.wav`** · 1.8 s · 1 take
> Sudden death begins. Deep drum, breath of silence, metallic swell.

**`tdm_win.wav`** · 3 s · 1 take
> Victory hit. Agung-style gong and big drums with a bright tail.

**`tdm_lose.wav`** · 3 s · 1 take
> Defeat hit. Low gong, slow falling tone.

**`respawn_in.wav`** · 0.8 s · 2 takes
> Returning to the fight. Fast air rush in, gear settles, soft click.

**`spawn_shield_off.wav`** · 0.3 s · 2 takes
> Spawn protection ends. Small electric pop, falling.

**`scoreboard_open.wav`** · 0.2 s · 2 takes
> Scoreboard opens. Dry card-like flick.

**`stage_reveal.wav`** · 3 s · 1 take
> New stage shown before a match. Low swell with kulintang-like metal notes, then a clean hit at 2.4 s.

## Missing from the live game

The game already looks for these names, so they work as soon as the files are added.

**`fall_water.wav`** · 1.6 s · 3 takes
> Armoured body falling backwards into two centimetres of flood water over a street. Exact times: 0.86 s a flat, wide slap with a deep thud under it; 0.90 to 1.30 s spray raining back; 1.00 to 1.60 s small waves lapping outward. No voice.

**`fall_metal.wav`** · 1.4 s · 3 takes
> Armoured body falling backwards onto the steel roof of a train. 0.86 s a booming hollow thud near 95 Hz, armour clattering on sheet steel, the roof humming for 0.4 s. No voice.

**`fall_gear_settle.wav`** · 0.8 s · 4 takes
> The last small movements of gear on a fallen body. A strap slips, one buckle ticks, a plate shifts and cloth sighs. Very quiet, for 0.3 s after any fall.

**`loot_armor_drop_metal.wav`** · 0.8 s · 3 takes
> Thick ceramic armour plate landing on a steel train roof. Same three hits at 0.00, 0.35 and 0.47 s, each setting off a hollow boom in the sheet steel near 160 Hz.

**`loot_armor_drop_water.wav`** · 0.9 s · 3 takes
> Thick ceramic armour plate landing flat in two centimetres of flood water. A sharp flat smack, a muffled knock on the road under it, a ring of droplets falling back over 0.4 s and small ripples lapping.

**`loot_ammo_can_metal.wav`** · 0.9 s · 3 takes
> The same full ammunition can landing on a steel train roof. Three hits at 0.00, 0.30 and 0.40 s, steel on steel, with the roof booming underneath.

**`loot_ammo_can_water.wav`** · 0.9 s · 3 takes
> The same full ammunition can landing in two centimetres of flood water. A heavy splash with a boxy metal knock inside it, the rounds jolting, then water draining off the lid.

**`loot_health_drop_concrete.wav`** · 0.7 s · 3 takes
> Small plastic medical case dropped on concrete. Light hollow knock, one bounce, bottles and packets rattling inside.

**`loot_health_drop_metal.wav`** · 0.8 s · 3 takes
> Small plastic medical case dropped on a metal roof. Hollow knock, a short ring from the sheet, contents rattling.

**`loot_health_drop_water.wav`** · 0.9 s · 3 takes
> Small plastic medical case dropped into shallow water. Light splash, then it bobs up with a soft hollow knock.

## Shared weather

Used by several stages.

**`rain_tin_roof.wav`** · 30 s · loop
> Heavy tropical rain on corrugated metal, heard from underneath.

**`thunder_near.wav`** · 6 s · 3 takes
> Sharp crack, then a heavy roll over 5 s.

**`thunder_far.wav`** · 8 s · 3 takes
> Low distant roll with no crack.

## Binondo

Chinatown at night in light rain, with a canal and a steel bridge.

**`amb_binondo.wav`** · 60 s · loop
> Narrow Chinatown street in light rain at night. Drips from awnings onto canvas, a small canal slapping its walls, neon buzz near 120 Hz, a metal shutter rattling far off. No words.

**`rain_open.wav`** · 30 s · loop
> Heavy tropical rain on wet paving and puddles, out in the open.

**`canal_water.wav`** · 20 s · loop
> Slow, narrow city canal between concrete walls. Lazy slaps, small drips, close and slightly echoing.

**`bridge_steel_step.wav`** · 0.35 s · 6 takes
> Boot on a riveted steel arch bridge. Short metallic thud with a low hum in the girder.

**`lantern_string_swing.wav`** · 2 s · 3 takes
> String of silk lanterns swinging hard after a near miss. Wire creak, soft fabric thuds, light wooden beads.

**`fruit_cart_break.wav`** · 1.4 s · 3 takes
> Wooden fruit cart tipping over. Boards crack, a wheel spins, soft fruit thumping onto wet paving.

**`wire_tangle_spark.wav`** · 1 s · 4 takes
> Overhead cable tangle hit by a bullet. Electric snap, two sparks, a loose cable slapping a pole.

**`shutter_hit.wav`** · 0.6 s · 4 takes
> Bullet through a painted roll-down metal shutter. Loud ribbed rattle that shakes the full width.

**`delivery_trike_blast.wav`** · 2.5 s · 3 takes
> Small delivery tricycle exploding. Light, sharp fuel blast, thin metal parts scattering, one wheel rolling off.

## Divisoria

Covered night market.

**`amb_divisoria.wav`** · 60 s · loop
> Large covered night market, emptied in a hurry. Loose tarps flapping, a generator humming near 100 Hz, a grill still sizzling, hangers ticking on a rail.

**`tarp_rip.wav`** · 0.7 s · 3 takes
> Plastic tarp tearing under load, then flapping.

**`market_hall_reverb.wav`** · 3 s · 2 takes
> Echo tail only: one distant rifle shot dying away inside a large three-storey concrete market hall. No direct shot.

**`tarp_slide.wav`** · 1.2 s · 3 takes
> Armoured fighter sliding down a stretched plastic tarp. Fast rubbery hiss, frame flexing, a thump at the end.

**`clothes_rail_crash.wav`** · 1.2 s · 3 takes
> Metal clothes rail knocked over. Plastic hangers clattering, heavy cloth falling, steel tube ringing once.

**`sack_hit.wav`** · 0.3 s · 5 takes
> Bullet into a full jute sack of rice. Deep, dead thud and a trickle of grain.

**`parol_buzz.wav`** · 6 s · loop
> Large electric star lantern with chasing bulbs, close. Soft electrical buzz and quiet relay ticks in a steady rhythm.

**`grill_hit.wav`** · 0.9 s · 3 takes
> Charcoal grill knocked over. Iron grate clang, coals scattering and hissing on wet floor.

## Vigan

Hot colonial street with a bell tower and a pottery kiln.

**`amb_vigan.wav`** · 60 s · loop
> Hot, still colonial street at noon. Cicadas far away, a wooden shutter creaking, dry leaves scraping across cobbles, one distant rooster.

**`bell_tower_hit.wav`** · 3 s · 3 takes
> Stray bullet striking the edge of a large bronze bell. Sharp ping, then a deep dull hum fading for 2.5 s. Not a melody and not a call to worship.

**`carriage_door_open.wav`** · 1.8 s · 2 takes
> Tall, heavy hardwood carriage door pushed open. Iron hinge groan, wood scraping stone, a solid knock against the wall.

**`kiln_fire.wav`** · 8 s · loop
> Long wood-fired pottery kiln, heard from the mouth. Low steady draught, slow crackle, muffled roar inside brick.

**`jar_stack_fall.wav`** · 2 s · 3 takes
> Stack of large stoneware jars toppling. First jar cracks, several more break in a chain, thick pieces rocking to rest.

**`balcony_creak.wav`** · 0.9 s · 4 takes
> Old wooden balcony taking the weight of a person landing. Long dry creak and one joint popping.

## Rice terraces

Mountain valley with flooded paddies and a suspension bridge.

**`amb_terraces.wav`** · 60 s · loop
> Mountain rice terraces in morning mist. Water trickling from level to level, frogs, a few birds with a long natural echo across the valley, soft wind in grass.

**`wind_mountain.wav`** · 30 s · loop
> Steady ridge wind with slow gusts and tall grass.

**`step_mud.wav`** · 0.4 s · 6 takes
> Boot in a flooded paddy. Splash, suck and release.

**`break_bamboo.wav`** · 0.8 s · 4 takes
> Bamboo poles splitting under force. Sharp hollow cracks at different pitches.

**`break_thatch.wav`** · 0.7 s · 3 takes
> Dry thatch torn apart. Rustle and small twigs snapping.

**`paddy_wall_collapse.wav`** · 2.5 s · 2 takes
> Terrace wall giving way. Stones grinding, mud sliding, water pouring down a level.

**`suspension_bridge_step.wav`** · 0.45 s · 6 takes
> Boot on a long cable suspension bridge with wooden slats. Hollow slat knock, chain links and cable swaying.

**`suspension_bridge_sway.wav`** · 10 s · loop
> Long suspension bridge moving in valley wind. Cables groaning slowly, slats ticking, no footsteps.

**`stream_small.wav`** · 20 s · loop
> Small clear mountain stream over stones, close. Bright and steady.

**`hut_break.wav`** · 1.8 s · 3 takes
> Wooden mountain hut on posts giving way. Post cracks, thatch slides off in one soft rush, boards drop.

**`valley_echo.wav`** · 4 s · 2 takes
> Echo tail only: one rifle shot returning from across a wide mountain valley, two separate faint reflections at 1.1 s and 2.3 s.

## Palawan

Limestone lagoon, beach and boats. The water sounds here are used again in the stilt village.

**`amb_palawan.wav`** · 60 s · loop
> Sheltered limestone lagoon. Small waves on coral sand, water knocking in rock hollows, palms rustling, swiftlets chirping high on the cliff.

**`step_sand.wav`** · 0.35 s · 6 takes
> Boot pushing into dry coral sand, soft crunch.

**`land_sand.wav`** · 0.5 s · 3 takes
> Armoured body landing in dry sand. Deep and dull with a spray of grains.

**`step_shallow_water.wav`** · 0.4 s · 6 takes
> Boot in water over the ankle.

**`water_fall_in.wav`** · 1.4 s · 3 takes
> Armoured body falling into deep water. Heavy splash, rush of bubbles, spray falling back.

**`water_climb_out.wav`** · 1.2 s · 3 takes
> Climbing out of the water. Water pouring from cloth and gear.

**`water_explosion_near.wav`** · 3 s · 3 takes
> Explosion at the water surface, close. Hard thump, a wall of water going up, heavy rain-back from 1.0 s.

**`water_explosion_far.wav`** · 3 s · 3 takes
> The same from 60 m. Softer thump, long hiss of spray.

**`boat_break.wav`** · 2 s · 3 takes
> Wooden outrigger boat breaking up. Hull crack, floats snapping, planks slapping the water.

**`cave_drip.wav`** · 20 s · loop
> Inside a sea cave. Slow drips with long natural echo, water breathing in and out of a low opening.

**`karst_break.wav`** · 1.2 s · 4 takes
> Sharp limestone ledge breaking. Brittle high crack, plates of rock sliding, pieces dropping into water.

**`jetty_step.wav`** · 0.35 s · 6 takes
> Boot on a narrow bamboo jetty just above water. Springy hollow knock with a small slosh beneath.

**`palm_fall.wav`** · 2.4 s · 2 takes
> Coconut palm snapped by a blast. Fibrous crack, a long rush of leaves through air, heavy thud in sand.

**`fuel_drum_blast.wav`** · 2.6 s · 3 takes
> Fuel drum exploding on a beach. Hollow steel boom, fire whoosh, sand raining down, drum landing with a dull bounce.

**`bangka_engine.wav`** · 5 s · loop
> Small single-cylinder boat engine idling, close. Loud uneven popping with water burbling at the exhaust.

## Stilt village

Plank walkways above the sea.

**`amb_laot.wav`** · 60 s · loop
> Stilt village above the sea. Swell washing round wooden posts, planks creaking slowly, sails flapping, boats knocking together, a few gulls.

**`step_wood_plank.wav`** · 0.35 s · 6 takes
> Boot on a hollow plank walkway above water, with a faint creak.

**`land_wood_plank.wav`** · 0.6 s · 3 takes
> Armoured body landing on a plank walkway. Boom, creak, and the posts taking the load.

**`plank_wave.wav`** · 1.6 s · 3 takes
> Shockwave running along a plank walkway. A fast row of wooden knocks moving away.

**`rain_sea.wav`** · 30 s · loop
> Rain falling on open water, wide and soft.

**`wind_squall.wav`** · 30 s · loop
> Violent sea squall, gusts with spray and rope whistling.

**`stilt_house_break.wav`** · 2.4 s · 3 takes
> Stilt house coming down into the sea. Post snaps, woven walls tear, floor hits the water in one heavy splash.

**`sail_rip.wav`** · 1 s · 3 takes
> Large cotton boat sail torn by gunfire, then flapping loose in wind.

**`water_tank_burst.wav`** · 1.8 s · 3 takes
> Plastic rooftop water tank shot open. Hollow pop, a heavy gush, water drumming on planks.

**`fish_rack_break.wav`** · 0.9 s · 3 takes
> Bamboo fish-drying rack collapsing. Light sticks clattering, netting dragging.

**`hull_knock.wav`** · 0.6 s · 5 takes
> Wooden boat bumping its mooring post in swell. Deep, soft, hollow knock.

## Volcano town

Streets under ash below an active volcano.

**`amb_abo.wav`** · 60 s · loop
> Town under a restless volcano. Very low rumble near 30 Hz that comes and goes, fine ash hissing on tin roofs, muffled air, a loose sheet of metal tapping.

**`volcano_boom.wav`** · 7 s · 3 takes
> Deep muffled blast far away, a pressure thump, then a long rumble below 60 Hz.

**`ash_fall.wav`** · 30 s · loop
> Fine grit pattering softly on metal and cloth.

**`step_ash.wav`** · 0.35 s · 6 takes
> Boot in ankle-deep ash. Very soft, dry and muffled.

**`ash_explosion.wav`** · 3 s · 3 takes
> Vehicle explosion in deep ash. Muffled blast, a long soft roar of ash rolling outwards.

**`lava_rock_step.wav`** · 0.35 s · 6 takes
> Boot on loose lava rock. Light, glassy, porous crunch.

**`ash_roof_collapse.wav`** · 2.6 s · 3 takes
> Tin roof giving way under wet ash. Metal bends with a groan, sheets fold, a soft heavy avalanche of ash.

**`sandbag_hit.wav`** · 0.3 s · 5 takes
> Bullet into a packed sandbag. Deep dead thump, a little sand spilling.

**`tent_flap.wav`** · 6 s · loop
> Heavy canvas relief tent in dry gusts. Slow thick flaps, guy rope tapping a pole.

**`steam_vent.wav`** · 8 s · loop
> Steam escaping from cracked volcanic ground. Rough pulsing hiss with a low bubbling beneath.

**`volcano_bomb.wav`** · 2 s · 3 takes
> Volcanic rock falling from the sky. Short dropping whistle, massive ground hit at 1.0 s, small hot fragments scattering.

## Commentator lines

Paste this with the table below it, and attach two recordings from `public/audio/announcer/` so the voice matches:

> Record these lines in the same voice as the commentator lines you made before (I have attached two of them): an excited stadium commentator speaking English with a light Filipino accent. It is an invented voice, not a copy of a real person. Clear consonants, no background, no echo, up to 3.5 s each. Level to -15 LUFS with peaks under -1 dBFS. Name each file with the cue and a number from 0, such as tdmStart_0.wav and tdmStart_1.wav.

| Cue | Lines |
| --- | --- |
| `dmStart` | "Eight fighters, no friends! Go!" / "Every fighter for themselves! Hooks hot!" |
| `tdmStart` | "Eagles against Crocs! Pick your side of the street!" / "Two teams, one stage. Fight on!" |
| `leadTaken` | "We have a new leader!" / "And they take the lead!" |
| `leadLost` | "The lead is gone! Get it back!" / "They have slipped behind!" |
| `tied` | "All square! Nothing in it!" / "Dead level!" |
| `tenToGo` | "Ten kills from victory!" / "Ten more and it is over!" |
| `lastMinute` | "Sixty seconds! Leave nothing behind!" / "Final minute!" |
| `suddenDeath` | "Sudden death! Next kill wins!" / "One kill decides it all!" |
| `victory` | "Victory! The crowd is on its feet!" / "That is the match! What a team!" |
| `defeat` | "Not today! Rematch, anyone?" / "Beaten, but what a fight!" |
| `teamWipe` | "The whole team is down!" / "Clean sweep of the street!" |
| `savedMate` | "Saved a teammate! That is how you do it!" / "Right on time for a friend!" |
| `stage_intramuros` | "Tonight, inside the old walls. Intramuros!" |
| `stage_binondo` | "Lanterns, rain and rooftops. Binondo!" |
| `stage_divisoria` | "The market is open late. Divisoria!" |
| `stage_vigan` | "Cobbles and carriage doors. Vigan!" |
| `stage_terraces` | "High in the Cordillera. The rice terraces!" |
| `stage_palawan` | "Hook the cliffs, mind the water. Palawan!" |
| `stage_laot` | "Nothing but planks between you and the sea. The stilt village!" |
| `stage_abo` | "Ash in the air, fire on the hill. Welcome to Bicol!" |
