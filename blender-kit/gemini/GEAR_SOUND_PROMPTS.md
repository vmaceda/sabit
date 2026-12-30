# Sounds for the hook, ropes, grenades and explosions

63 new sounds for the gear and blasts in this kit, each written as a prompt for Gemini with your audio-studio MCP connected. With all the takes that makes 180 files. None of them repeat a sound in `SOUND_PROMPTS.md`, so you can run both lists. `gear_sounds.json` holds the same 63 for batch work.

Timings for the pin, the lever and the three blasts come from the Blender animations, so the finished files line up with those renders.

## Start here

Paste this first and attach `gear_sounds.json`.

> You are making sound effects for SABIT, a fast first-person shooter set in Metro Manila where the player swings between buildings on cable gear. Use the connected audio-studio tools. Before you start, check which tools you have and their limits on length, sample rate and looping, and tell me if anything below is not possible.
>
> Style for every sound: Realistic modern shooter sound design. Dry and close unless stated, no music, no voices, no reverb tail beyond what is described. 48 kHz, 24-bit WAV, mono for one-shots, stereo for loops. No silence before the sound starts. Peak at -3 dBFS.
>
> Read gear_sounds.json. Each entry has a file name, a length in seconds, a number of takes, whether it loops, and a prompt. When there are several takes, keep the same character, vary the detail slightly, and add _1, _2 and so on to the file name. If a sound lists exact times, treat them as fixed.
>
> Start with these four and wait for my answer: hook_claws_open, grenade_pin_and_lever, sabog_blast_close, vehicle_blast_close.

When you like those four, paste this:

> Good. Keep that character. Make every sound in the section "Grappling hook", save each under its file name, then list what you made and anything that failed. Wait for me before the next section.

Then name the next section each time. The sections are: Grappling hook, Hip launcher, Ropes and cables, Grenades: handling, Grenades: landing, Sabog: blast grenade, Usok: smoke grenade, Kidlat: flash grenade, Vehicle explosion, Train explosion, Blast layers.

If your tools cannot read the JSON file, paste the prompts below one at a time instead.

**If a tool limits length:** make `train_blast_close` by asking for `train_blast_single` three times and placing the takes at 0.00, 0.33 and 0.70 s. Make long loops shorter, but not under 3 s.

**What to check**

- Loops join without a click.
- The four blasts rank by weight: Kidlat lightest, then Sabog, vehicle, train.
- You can tell the three grenades apart by their bounce alone.
- Climbing rope never sounds like metal, and wire never sounds like fabric.

## Grappling hook

Forged steel head, 27 cm long, with four sprung claws. It flies with the claws swept back and they lock open when it lands.

**`hook_claws_fold.wav`** · 0.35 s · 3 takes
> Four small sprung steel claws pushed back by hand against a coil spring. Four quick ratchet ticks rising from 1.8 to 2.6 kHz over 0.2 s, spring tension creaking underneath, then one firm click as they stay back.

**`hook_claws_open.wav`** · 0.3 s · 4 takes
> Four forged steel claws springing open together. A tight metallic snap made of four hits within 25 ms, a coil spring twang near 900 Hz, and a short hard ring at 2.2 kHz gone in 0.2 s. Mechanical and strong, not a knife or a sword.

**`hook_flight.wav`** · 1.2 s · 3 takes
> Heavy steel hook the size of a hand flying fast through open air with a thin wire rope running out behind it. A low fluttering whoosh around 300 Hz with an airy whistle near 2 kHz, the cable hissing behind. Passes from close to far and fades out.

**`hook_bite_concrete.wav`** · 0.6 s · 4 takes
> Forged steel hook driving its claws into a concrete parapet, heard from up close. A dense crack, four claw points scraping and biting within 0.1 s, a low 110 Hz knock through the slab, then grit trickling down for a third of a second.

**`hook_bite_steel.wav`** · 0.8 s · 3 takes
> Forged steel hook clamping onto the side of a train car. Hard clank, claws skidding for 0.08 s and catching, then the thin steel body panel booming near 160 Hz with a dull ring dying over half a second.

**`hook_tear_free.wav`** · 0.45 s · 3 takes
> Steel hook ripped out of concrete by its cable. A gritty scrape rising in pitch for 0.12 s, a sharp pop as it comes loose, small chips falling, claws rattling as they swing.

**`hook_drop_ground.wav`** · 0.7 s · 3 takes
> Half a kilo of forged steel hook dropped on a concrete platform. A solid clunk, two uneven bounces 0.12 and 0.22 s later, loose claws jingling, then still.

## Hip launcher

Barrel, cable drum, gears and a gas bottle in one unit worn on each hip. Precise machinery that has been used hard.

**`launcher_hook_seat.wav`** · 0.4 s · 3 takes
> Steel hook pulled back into a hip launcher by its cable and locking home. A quick winding whirr slowing down, a hollow metal knock as the hook enters the barrel, then a heavy double latch click.

**`launcher_drum_payout.wav`** · 2 s · loop
> Small steel cable drum spinning freely as wire rope pays out at high speed. A smooth bearing whirr near 700 Hz, fast light ticking of cable layers coming off, oily and metallic. Seamless loop.

**`launcher_brake.wav`** · 0.6 s · 3 takes
> Drum brake grabbing a fast cable reel. A dry friction squeal falling from 1.6 kHz to 700 Hz over 0.35 s, gears clunking as the load comes on, then a short metallic groan.

**`launcher_gas_refill.wav`** · 1.1 s · 2 takes
> Small high-pressure gas bottle screwed into a hip launcher. Two short thread turns, a hiss as the seal breaks, a rising pressurised whistle for half a second, then a valve snapping shut.

## Ropes and cables

Two lines: a woven climbing rope with a soft sheath, and a galvanised wire rope. Keep them clearly different: the rope is dull and fibrous, the wire is bright and ringing.

**`rope_creak_load.wav`** · 1.6 s · 4 takes
> Woven climbing rope taking the weight of a person. Slow fibrous creaks, three or four of them unevenly spaced, stretching and rubbing at a metal edge. Dry, close, no wood.

**`rope_slack_whip.wav`** · 0.7 s · 4 takes
> Slack climbing rope flicked so that a wave runs down its length. A soft heavy swish that travels away, then a dull slap as the end cracks.

**`rope_slide_glove.wav`** · 1.5 s · 2 takes
> Leather glove sliding down a woven climbing rope at speed. Even fibrous friction, warm and hissy, rising slightly in pitch then gripping to a stop.

**`rope_knot_tighten.wav`** · 0.7 s · 3 takes
> Thick climbing rope knot pulled tight by hand. Two short creaking pulls 0.3 s apart, fibres squeezing, ending in a firm muffled stop.

**`rope_coil_drop.wav`** · 0.6 s · 3 takes
> Coil of climbing rope thrown down on a concrete floor. A soft heavy flop of many loops landing over a tenth of a second, no metal.

**`wire_go_taut.wav`** · 0.7 s · 4 takes
> Long slack steel wire rope snapping tight. A fast rising zing from 400 Hz to 1.8 kHz in 0.1 s, a hard metallic pluck, then a wavering hum near 220 Hz fading out.

**`wire_hum.wav`** · 4 s · loop
> Steel wire rope under steady heavy tension in wind. A low singing hum near 180 Hz with slow beating overtones and faint strand ticks. Tense and even. Seamless loop.

**`wire_strand_break.wav`** · 0.5 s · 3 takes
> Single strand of a loaded steel wire rope giving way. One sharp high ping near 3 kHz, a tiny whipping flick, and the remaining cable groaning for a moment.

**`wire_snap.wav`** · 1.3 s · 3 takes
> Loaded steel wire rope breaking completely. A crack like a rifle at the start, both ends whipping through the air with a tearing whistle, then the loose cable clattering on concrete.

## Grenades: handling

Shared by all three. The three fuses are the same part, so these work for every grenade. In the Blender animation the ring slides out from 0 to 0.18 s and the lever springs off at 0.40 s.

**`grenade_draw.wav`** · 0.35 s · 3 takes
> Metal grenade pulled from a nylon chest pouch. A hook-and-loop flap ripping open, webbing rustle, one small knock of steel on a buckle.

**`grenade_pin_pull.wav`** · 0.45 s · 4 takes
> Grenade pin pulled out by its ring. The ring jingles, a stiff split pin scrapes out of its hole over 0.18 s, then slips free with a thin bright ting near 4 kHz.

**`grenade_lever.wav`** · 0.35 s · 4 takes
> Sprung grenade lever flying off. A sharp metallic ping, a light strip of steel fluttering through the air, no landing.

**`grenade_lever_land.wav`** · 0.5 s · 3 takes
> Thin steel grenade lever landing on concrete. Three light tinny bounces, quickly closer together.

**`grenade_pin_and_lever.wav`** · 1 s · 2 takes
> Pin and lever in one take, exactly 1 second. 0.00 s ring jingles and the pin starts to slide. 0.18 s pin comes free with a bright ting. 0.40 s lever springs off with a sharp ping, the loudest moment. Fluttering strip of steel fades by 0.95 s.

**`grenade_throw.wav`** · 0.4 s · 4 takes
> Overarm throw of something heavy by a person in combat gear. Jacket sleeve snapping, a quick deep whoosh, webbing settling. No voice, no grunt.

**`grenade_cycle.wav`** · 0.2 s · 2 takes
> Choosing a different grenade on a chest rig: one short tap of steel against steel and a rustle of nylon.

## Grenades: landing

A bounce for each body, because each one is made differently.

**`grenade_bounce_sabog.wav`** · 0.5 s · 4 takes
> Heavy cast steel ball-shaped grenade bouncing once on concrete. A dense dull clonk near 500 Hz, almost no ring, a grain of grit. One bounce only.

**`grenade_bounce_usok.wav`** · 0.5 s · 4 takes
> Thin-walled steel smoke can bouncing once on concrete. A hollow tinny clank near 850 Hz with a short can-like ring. One bounce only.

**`grenade_bounce_kidlat.wav`** · 0.5 s · 4 takes
> Perforated steel tube with solid end caps bouncing once on concrete. A bright hard clink near 1.4 kHz with a quick tubular ring. One bounce only.

**`grenade_bounce_metal.wav`** · 0.6 s · 3 takes
> Steel grenade landing on the sheet metal roof of a jeepney. A loud hollow bang of the roof panel, a second smaller hit 0.2 s later, metal rattling.

**`grenade_roll.wav`** · 1.4 s · 3 takes
> Steel grenade rolling to a stop on rough concrete. Uneven knocking roll, slowing down, rocking twice, then still.

## Sabog: blast grenade

Fast, dirty and hard. It has much less fire than a vehicle, so the sound is a crack and flying concrete, not a roar. The Blender blast runs 2 seconds.

**`sabog_blast_close.wav`** · 2.4 s · 4 takes
> Fragmentation grenade exploding 5 m away in a concrete street. An instant brutal crack with no build-up, a short punch from 150 down to 38 Hz lasting 0.25 s, a burst of dust and stone, then chips and pebbles raining down from 0.4 to 1.6 s. Very little fire. One hard slapback off a wall at 0.12 s.

**`sabog_blast_far.wav`** · 2.2 s · 3 takes
> Grenade exploding 60 m away between concrete buildings. A flat heavy thud, the crack dulled, two or three echoes off facades within 0.6 s, a low rumble fading.

**`sabog_fragments.wav`** · 0.7 s · 4 takes
> Steel fragments and concrete chips hitting walls and a parked vehicle just after a grenade blast. Eight to twelve quick hits in 0.3 s, a mix of spats, pings and one short ricochet whine. No explosion.

## Usok: smoke grenade

A small pop, then pressure. The hiss tells the player that cover is building.

**`usok_pop.wav`** · 0.4 s · 3 takes
> Smoke grenade igniting. A small dull pop like a cork in a tin, a spit of sparks, and gas starting to rush out.

**`usok_hiss.wav`** · 5 s · loop
> Smoke grenade pouring out thick smoke through four small ports. Strong breathy hiss between 1.5 and 6 kHz with a low burbling gurgle inside the can. Even pressure. Seamless loop.

**`usok_hiss_end.wav`** · 1.8 s · 2 takes
> Smoke grenade running out. The hiss loses pressure, drops in pitch, sputters three or four times, then a last soft breath and a tick of cooling metal.

**`usok_full.wav`** · 9 s · 1 take
> Complete smoke grenade in one take, 9 seconds. 0.00 s dull pop. 0.05 s gas rushes out and builds to full pressure by 0.6 s. Steady strong hiss with a gurgle until 7.2 s. Then it sputters, falls in pitch and dies by 8.8 s.

## Kidlat: flash grenade

Keep these at the same -3 dBFS peak as the rest. The effect must come from the sharp attack and the ringing, never from extra loudness.

**`kidlat_bang_close.wav`** · 1.2 s · 4 takes
> Flash grenade going off in a concrete street. A single extremely short bright crack, mostly between 2 and 8 kHz, with a tight 90 Hz thump under it, both gone in 0.15 s. Then a thin metallic shimmer and one quick echo. No fire, no debris.

**`kidlat_bang_far.wav`** · 1.2 s · 3 takes
> Flash grenade 50 m away: a crisp dry snap with a small thump and two quick echoes from buildings.

**`kidlat_ear_ring.wav`** · 4 s · 1 take
> Ringing ears after a flash grenade. A pure tone near 3.4 kHz with a faint second tone at 4.1 kHz, starting at once at a gentle level, slowly fading to nothing over 4 seconds. Soft, not painful.

**`kidlat_muffle.wav`** · 3 s · 1 take
> Muffled hearing after a loud bang. A low woolly pressure under 250 Hz with a slow heartbeat, opening up again and fading out over 3 seconds.

## Vehicle explosion

A steel-bodied jeepney with a full diesel tank. The Blender blast runs 3 seconds: fire bursts from the windows at once, the roof lifts, two fires stay lit after 0.4 s.

**`vehicle_burning.wav`** · 5 s · loop
> Damaged jeepney with its engine bay on fire, just before it blows. Flames flapping and crackling, paint blistering, a hissing hose and a low ticking of hot metal. Threatening and close. Seamless loop.

**`vehicle_blast_close.wav`** · 4 s · 4 takes
> Jeepney exploding 10 m away in a concrete street. 0.00 s a sharp crack and every window bursting. 0.02 s a huge low hit falling from 110 to 24 Hz over 0.8 s. 0.08 s a second softer whump as the fuel catches. 0.1 to 1.6 s a roaring, rolling fireball that swells then thins out. 0.6 to 2.8 s steel panels and glass crashing down on the road. Echoes off tall buildings to the end.

**`vehicle_blast_far.wav`** · 4 s · 3 takes
> Vehicle exploding 90 m away in a dense city. The crack is soft, a deep boom follows, then a long rolling echo between buildings and distant metal clattering at 1.5 s.

**`vehicle_body_tear.wav`** · 1 s · 3 takes
> Steel vehicle body ripped open by pressure. A violent metal shriek falling from 1.4 kHz to 300 Hz, panels buckling with deep oil-drum booms, rivets popping. No explosion, no fire.

**`vehicle_panel_land.wav`** · 0.9 s · 5 takes
> Torn steel body panel falling from height onto a road. A loud flat clang, a second bounce at 0.2 s, then wobbling to rest like a dropped tray.

**`vehicle_glass_rain.wav`** · 1.2 s · 3 takes
> Safety glass from several windows showering onto asphalt after a blast. Hundreds of small dull glass pellets, dense at first and thinning out over a second.

**`vehicle_wreck_fire.wav`** · 6 s · loop
> Burned-out jeepney shell still on fire. Steady low flame roar, uneven crackles, a tyre bubbling and now and then a creak of cooling steel. Seamless loop.

## Train explosion

Elevated light rail cars on a concrete viaduct, 12 m above the street. Three blasts run along the train at 0.00, 0.33 and 0.70 seconds, left to right in the renders. The Blender blast runs 3.3 seconds.

**`train_blast_close.wav`** · 5.5 s · 3 takes
> Light rail train blowing up on a concrete viaduct in three blasts that run left to right. 0.00 s first blast: hard crack and a deep hit from 100 to 24 Hz. 0.33 s second blast, nearer and heavier. 0.70 s third blast, the biggest, with a long low drop. Windows burst along both sides, thin steel walls peel with a metal shriek at 0.9 s, fire roars until 2.5 s, panels and glass fall 12 m to the street from 1.6 to 3.8 s, the viaduct rumbles to the end. Stereo.

**`train_blast_single.wav`** · 2.6 s · 4 takes
> One light rail car section exploding on a viaduct, meant to be layered three times. Hard crack, deep hit from 100 to 24 Hz over 0.7 s, long hollow steel body boom near 140 Hz, a short burst of fire. End cleanly with no echoes.

**`train_blast_far.wav`** · 6 s · 2 takes
> Train exploding on an elevated track 150 m away. Three separate deep booms at 0.00, 0.33 and 0.70 s, the last one the longest, then thunder rolling down the avenue and faint falling metal at 3 s.

**`train_shell_peel.wav`** · 1.6 s · 3 takes
> Long fluted stainless steel train wall peeling away from its frame. A rising and falling metal scream, ribs popping one after another, ending in a deep groan. No explosion.

**`train_car_settle.wav`** · 2.4 s · 2 takes
> Wrecked train car dropping back onto its rails. A massive steel slam, wheels grinding sideways for half a second, couplers clanking, then the frame groaning as it settles.

**`train_power_arc.wav`** · 1.2 s · 4 takes
> Overhead train power line shorting out. A violent buzzing 60 Hz arc with bright crackling spits, stopping suddenly with a loud snap, then a few falling sparks.

**`train_debris_street.wav`** · 2 s · 3 takes
> Heavy train parts falling from a viaduct to the street 12 m below. One large slam of a door panel, several smaller steel hits, glass scattering, concrete dust settling.

**`train_wreck_fire.wav`** · 6 s · loop
> Several burning train cars on a viaduct. A wide heavy flame roar with wind pulling at it, plastic seats crackling, steel ticking and groaning, hollow concrete resonance underneath. Seamless loop, stereo.

## Blast layers

Short pieces to stack under any explosion, so that repeats never sound the same.

**`blast_shockwave.wav`** · 0.6 s · 3 takes
> Pressure wave from an explosion passing over the listener. A fast deep whoomp with a sucking dip in the middle, below 200 Hz, with a brief flap of clothing. No crack, no fire.

**`blast_sub_hit.wav`** · 1.2 s · 2 takes
> Pure low explosion layer: a clean sine-like drop from 90 to 25 Hz, instant attack, smooth fade over a second. Nothing above 200 Hz.

**`blast_fireball.wav`** · 1.8 s · 3 takes
> Fireball rolling upward. A deep breathy roar that swells for 0.2 s, turns over itself, and thins into a soft hiss. No bang at the start.

**`blast_dust_settle.wav`** · 2.5 s · 3 takes
> Dust and small rubble settling after an explosion. Fine grit pattering down, a few pebbles, a soft hiss of dust. Quiet and calm.

**`blast_embers.wav`** · 5 s · loop
> Scorched road just after a blast. Tiny embers ticking, faint fizzing, light wind. Very quiet. Seamless loop.

## Putting them in the game

Convert each finished take to OGG Vorbis at 44.1 kHz, put it in `public/audio/sfx/`, and add it to `manifest.json` in the same folder. The key is the name without its ending, and the list holds the takes:

```json
"grenade_pin_pull": ["grenade_pin_pull_1.ogg", "grenade_pin_pull_2.ogg"]
```

The game already plays these as soon as they are in the manifest:

- `grenade_draw`
- `grenade_pin_pull`
- `grenade_lever`
- `grenade_throw`
- `grenade_cycle`
- `grenade_bounce_sabog`
- `grenade_bounce_usok`
- `grenade_bounce_kidlat`
- `usok_full`
- `sabog_blast_close`
- `sabog_blast_far`
- `kidlat_bang_close`
- `kidlat_bang_far`
- `kidlat_ear_ring`
- `vehicle_blast_close`
- `vehicle_blast_far`
- `train_blast_single`
- `hook_claws_open`
- `hook_bite_concrete`
- `hook_bite_steel`

Until then it uses the general explosion recording and built-in stand-ins. The other sounds here still need a line of code each in `src/audio/ProceduralAudio.ts`.
