# Sounds for armour, falling enemies and dropped loot

50 new sounds for putting on armour, enemies falling, and the armour, grenades and ammunition they drop. Each is written as a prompt for Gemini with your audio-studio MCP connected. With all the takes that makes 155 files. None of them repeat a sound in `SOUND_PROMPTS.md` or `GEAR_SOUND_PROMPTS.md`. `loot_sounds.json` holds the same 50 for batch work.

The times come from the Blender animations in `sabit_loot.py`, so the finished files line up with those renders.

## Start here

Paste this first and attach `loot_sounds.json`.

> You are making sound effects for SABIT, a fast first-person shooter set in Metro Manila where the player swings between buildings on cable gear. Use the connected audio-studio tools. Before you start, check which tools you have and their limits on length, sample rate and looping, and tell me if anything below is not possible.
>
> Style for every sound: Realistic modern shooter sound design. Dry and close unless stated, no music, no voices, no reverb tail beyond what is described. 48 kHz, 24-bit WAV, mono for one-shots, stereo for loops. No silence before the sound starts. Peak at -3 dBFS.
>
> Read loot_sounds.json. Each entry has a file name, a length in seconds, a number of takes, whether it loops, and a prompt. When there are several takes, keep the same character, vary the detail slightly, and add _1, _2 and so on to the file name. If a sound lists exact times, treat them as fixed.
>
> Start with these five and wait for my answer: armor_equip_full, armor_plate_home, loot_armor_drop_concrete, loot_grenades_spill_concrete, loot_ammo_can_concrete.

When you like those five, paste this:

> Good. Keep that character. Make every sound in the section "Putting armour on: full animation", save each under its file name, then list what you made and anything that failed. Wait for me before the next section.

Then name the next section each time. The sections are: Putting armour on: full animation, Putting armour on: separate layers, Armour in use, Bodies falling, Armour dropping, Grenades dropping, Ammunition dropping, Picking up and interface.

If your tools cannot read the JSON file, paste the prompts below one at a time instead.

**If a tool cannot place events at exact times:** skip `armor_equip_full`. Make the nine sounds in "Putting armour on: separate layers" and place each at the start time given in its prompt.

**For the finished event:** start the fall sound at the shot. Start the release sound at 0.21 s, then the landing sound at 0.88 s for armour, 0.85 s for grenades or 0.76 s for ammunition. Start `loot_ring_on` at about 1.3 s.

**What to check**

- `armor_plate_home` is the loudest moment of the armour animation.
- The plate sounds like dense ceramic. It never rings like a metal sheet.
- With your eyes closed you can tell armour, grenades and ammunition apart as they land.
- The three falls rank by weight: Marksman lightest, then Raider, then Enforcer.
- No sound contains a voice.
- Loops join without a click.

**To put them in the game:** save as OGG in `public/audio/sfx/` and add each name to `manifest.json` there. The game uses a built-in sound for each of these until it finds a recording:

- **Armour:** `armor_gun_aside`, `armor_plate_draw`, `armor_plate_grip`, `armor_plate_seat`, `armor_plate_slide`, `armor_plate_home`, `armor_chest_pat`, `armor_hand_back`, `armor_equip_cancel`, `armor_empty_deny`, `armor_hit_plate`, `armor_break` and `pickup_armor`.
- **Bodies:** `fall_enforcer_concrete`, `fall_raider_concrete`, `fall_marksman_concrete`, `fall_water`, `fall_metal` and `fall_gear_settle`. In the game a body can take any time to reach the ground, so it finds the loudest moment in each recording and plays from there. The landing must be the loudest part.
- **Drops:** `loot_armor_release`, `loot_grenades_release`, `loot_ammo_release`, and `loot_armor_drop_` or `loot_ammo_can_` followed by `concrete`, `metal` or `water`.

Enemies in the game drop one grenade at a time, so it plays `grenade_bounce_sabog`, `grenade_bounce_usok` or `grenade_bounce_kidlat` from `GEAR_SOUND_PROMPTS.md` in place of the three-grenade spill. The other sounds in this list are for the finished Blender animations.

## Putting armour on: full animation

First person, 1.95 s. The left hand leaves the gun, draws a 2.6 kg ceramic plate, slides it into the front of the carrier, drives it home with the palm and pats it. All times are from the start of the animation.

**`armor_equip_full.wav`** · 2 s · 3 takes
> First-person armour plate swap, one continuous performance heard from the wearer's own head. Exact times: 0.05 s glove lets go of a rifle handguard; 0.15 s rifle sling and body rattle as the gun drops aside; 0.34 s a heavy ceramic plate pulled out of a cloth pouch; 0.60 s glove settles its grip on the plate edge; 0.94 s plate edge meets the cloth pocket; 0.94 to 1.08 s plate slides down against nylon; 1.24 s palm drives it home with a deep padded thump, the loudest moment; 1.41 s one firm pat on the chest; 1.80 s glove closes on the handguard again. Weighty, close and tactile. No beeps.

**`armor_equip_fast.wav`** · 1.3 s · 2 takes
> The same armour plate swap done in a hurry. Exact times: 0.03 s glove off the rifle; 0.22 s plate yanked from its pouch; 0.60 s plate edge hits the cloth pocket; 0.60 to 0.72 s fast slide on nylon; 0.80 s hard palm thump, the loudest moment; 1.15 s hand slaps back on the rifle. Rougher and more urgent, no pat.

**`armor_equip_cancel.wav`** · 0.6 s · 2 takes
> Armour plate swap broken off halfway. A heavy plate scrapes back out of a nylon pocket at 0.05 s, gets shoved into a cloth pouch at 0.25 s, and a glove grabs a rifle handguard at 0.45 s.

## Putting armour on: separate layers

The same moments as single files, for lining up in a game engine. The start time of each is in its prompt.

**`armor_gun_aside.wav`** · 0.35 s · 3 takes
> Plays at 0.05 s. A gloved hand lets go of a polymer rifle handguard and the rifle swings aside on its sling. Soft rubbery release, webbing creak, one light rattle of loose metal.

**`armor_plate_draw.wav`** · 0.4 s · 4 takes
> Plays at 0.30 s. A 2.6 kg ceramic armour plate pulled out of a tight nylon pouch by its edge. A thick cloth zip-like rasp rising for 0.2 s, then a dull knock as the plate clears the opening.

**`armor_plate_grip.wav`** · 0.25 s · 3 takes
> Plays at 0.58 s. A leather and rubber glove shifting its grip on a hard, slightly gritty plate edge. Small squeak, two fingertip taps with a dense ceramic note near 700 Hz.

**`armor_plate_seat.wav`** · 0.3 s · 4 takes
> Plays at 0.94 s. The square bottom edge of a heavy plate finding the mouth of a cloth pocket. A blunt tap on webbing, then fabric spreading open.

**`armor_plate_slide.wav`** · 0.3 s · 4 takes
> Plays at 0.94 s, over the seat sound. A heavy flat plate sliding down between two layers of coarse nylon. Dry, broad friction noise from 500 Hz to 4 kHz that falls in pitch and slows.

**`armor_plate_home.wav`** · 0.45 s · 5 takes
> Plays at 1.24 s. A gloved palm driving a ceramic plate the last few centimetres into a vest worn on the chest. A deep padded thump near 80 Hz felt through the body, a dense ceramic knock on top, buckles jumping for a tenth of a second. Solid, final and satisfying.

**`armor_chest_pat.wav`** · 0.25 s · 4 takes
> Plays at 1.41 s. One flat gloved pat on a vest with a hard plate inside. Short, dull and firm, with a slight rustle of webbing. Half as loud as the palm drive.

**`armor_hand_back.wav`** · 0.3 s · 3 takes
> Plays at 1.70 s. The hand leaves the vest, sleeve cloth brushes past, and the glove closes around a rifle handguard with a rubbery clap at 0.12 s.

**`armor_breath.wav`** · 0.6 s · 3 takes
> Plays at 1.20 s, very quiet. The wearer's own short breath pushed out as the plate goes in, heard inside a helmet. Air only, no voice and no grunt.

## Armour in use

What the armour does during a fight.

**`armor_hit_plate.wav`** · 0.35 s · 5 takes
> Rifle round stopped by a ceramic chest plate, heard by the wearer. A hard, dry crack with a dense knock near 180 Hz through the chest and a few ceramic crumbs. No metal ring and no ricochet.

**`armor_hit_light.wav`** · 0.25 s · 4 takes
> Pistol round stopped by a thick armour plate, heard by the wearer. A tight, flat slap with little low end and a tiny click of cracked glaze.

**`armor_crack.wav`** · 0.4 s · 3 takes
> A ceramic armour plate starting to fail inside its cloth cover. Three brittle cracks close together, like thick pottery under a blanket, with grit shifting after.

**`armor_break.wav`** · 0.8 s · 3 takes
> Armour gives out completely. A loud brittle shatter of thick ceramic muffled by cloth, a low 70 Hz push, then heavy pieces settling downwards inside a pocket for half a second. The player must know at once that they are unprotected.

**`armor_vest_move.wav`** · 3 s · loop
> Loop. A loaded plate carrier moving with a running body. Webbing creak, plates shifting in their pockets, magazines nudging, in an even running rhythm of 160 steps a minute. Quiet, meant to sit under footsteps.

**`armor_buckle.wav`** · 0.2 s · 3 takes
> A plastic side-release buckle on a vest snapped shut. Two quick clicks 20 ms apart, crisp and light.

## Bodies falling

The enemy is hit in the chest, the knees give way and the body lands on its back. The full fall is 1.25 s: hit at 0.00, knees at 0.30, back on the ground at 0.86, hands and heels at 1.00. No voices, no gore.

**`fall_enforcer_concrete.wav`** · 1.4 s · 3 takes
> Large fighter in heavy hard armour falling backwards onto concrete. Exact times: 0.10 s boots scuff; 0.30 s knee guards creak; 0.86 s the main impact, a deep thud with thick armour plates clattering and a radio pack crunching underneath; 1.00 s gloves and boot heels slap down. The heaviest of the three. No voice.

**`fall_raider_concrete.wav`** · 1.4 s · 3 takes
> Agile fighter in light composite armour with a small jet pack falling backwards onto concrete. Exact times: 0.10 s boots scuff; 0.86 s a medium thud with hollow composite shells clacking and two metal turbine housings knocking the ground; 0.90 to 1.40 s a tiny turbine whining down; 1.00 s heels drop. No voice.

**`fall_marksman_concrete.wav`** · 1.4 s · 3 takes
> Lean fighter in a heavy cloth poncho falling backwards onto concrete. Exact times: 0.10 to 0.80 s thick cloth flapping; 0.86 s a soft, dull thud with a hard rifle case knocking once under the body; 1.00 to 1.35 s the poncho settling. The softest of the three. No voice.

**`fall_water.wav`** · 1.6 s · 3 takes
> Armoured body falling backwards into two centimetres of flood water over a street. Exact times: 0.86 s a flat, wide slap with a deep thud under it; 0.90 to 1.30 s spray raining back; 1.00 to 1.60 s small waves lapping outward. No voice.

**`fall_metal.wav`** · 1.4 s · 3 takes
> Armoured body falling backwards onto the steel roof of a train. 0.86 s a booming hollow thud near 95 Hz, armour clattering on sheet steel, the roof humming for 0.4 s. No voice.

**`fall_gear_settle.wav`** · 0.8 s · 4 takes
> The last small movements of gear on a fallen body. A strap slips, one buckle ticks, a plate shifts and cloth sighs. Very quiet, for 0.3 s after any fall.

## Armour dropping

A single plate, 25 by 30 cm and 2.6 kg, breaks loose from the body at 0.21 s and lands face up. Impacts at 0.88, 1.23 and 1.35 s after the shot.

**`loot_armor_release.wav`** · 0.35 s · 3 takes
> An armour plate torn out of a vest by an impact. Hook-and-loop tape ripping for 0.12 s, a strap popping free, then a low short whoosh as the plate leaves.

**`loot_armor_tumble.wav`** · 0.6 s · 3 takes
> A heavy flat plate turning end over end through the air close by. Three slow, soft pulses of air, about 0.2 s apart. No metal.

**`loot_armor_drop_concrete.wav`** · 0.7 s · 4 takes
> Thick ceramic armour plate landing on concrete. Exact times: 0.00 s a dense, dead clack with a low knock at 140 Hz; 0.35 s a lighter bounce on one corner; 0.47 s it falls flat with a clap of trapped air. Like a heavy paving tile wrapped in rubber, never like a metal sheet.

**`loot_armor_drop_metal.wav`** · 0.8 s · 3 takes
> Thick ceramic armour plate landing on a steel train roof. Same three hits at 0.00, 0.35 and 0.47 s, each setting off a hollow boom in the sheet steel near 160 Hz.

**`loot_armor_drop_water.wav`** · 0.9 s · 3 takes
> Thick ceramic armour plate landing flat in two centimetres of flood water. A sharp flat smack, a muffled knock on the road under it, a ring of droplets falling back over 0.4 s and small ripples lapping.

## Grenades dropping

Three grenades break loose together: Sabog, a thick iron ball; Usok, a thin steel canister; Kidlat, a perforated steel tube. They land at 0.85, 0.87 and 0.99 s and bounce once or twice each. All pins stay in. For one grenade alone, use the bounce sounds in gear_sounds.json.

**`loot_grenades_release.wav`** · 0.4 s · 3 takes
> A grenade pouch bursting open on a falling body. Two press studs popping 40 ms apart, stiff nylon flapping, three metal objects knocking together once as they come free.

**`loot_grenades_spill_concrete.wav`** · 1.1 s · 4 takes
> Three different grenades spilling onto concrete, all harmless with their pins in. Exact times: 0.00 s a solid heavy clunk of thick iron; 0.02 s a thin hollow can hitting beside it; 0.14 s a tight ring from a perforated tube; 0.32 to 0.46 s their second, lighter bounces; then short uneven rolling until 1.0 s. Each keeps its own voice.

**`loot_grenades_spill_metal.wav`** · 1.2 s · 3 takes
> The same three grenades spilling onto a steel train roof. Same times, but every hit rings the sheet steel, and the rolling is louder and longer.

**`loot_grenades_spill_water.wav`** · 1.1 s · 3 takes
> The same three grenades dropping into two centimetres of flood water. Three plops of different depth at 0.00, 0.02 and 0.14 s, each with a muffled knock on the road beneath, then bubbles and small ripples.

**`loot_grenade_rock.wav`** · 0.5 s · 3 takes
> One iron grenade rocking to a stop on concrete on its lever. Four quiet wobbling ticks that get faster and closer, then still.

## Ammunition dropping

A steel ammunition can, two polymer rifle magazines and seven loose rounds. The can lands at 0.76 s, tips once at 1.06 s and settles at 1.16 s.

**`loot_ammo_release.wav`** · 0.35 s · 3 takes
> A loaded ammunition can torn off a belt. A metal clip pinging open, a web strap sliding through a ring, cartridges shifting inside the can.

**`loot_ammo_can_concrete.wav`** · 0.8 s · 4 takes
> Pressed-steel ammunition can, full of cartridges, landing upright on concrete. Exact times: 0.00 s a hard boxy clank with a body note near 240 Hz and hundreds of rounds jolting inside; 0.30 s a smaller hop on one edge; 0.40 s it sits flat, the wire handle flopping over with a tick. Full and heavy, not an empty tin.

**`loot_ammo_can_metal.wav`** · 0.9 s · 3 takes
> The same full ammunition can landing on a steel train roof. Three hits at 0.00, 0.30 and 0.40 s, steel on steel, with the roof booming underneath.

**`loot_ammo_can_water.wav`** · 0.9 s · 3 takes
> The same full ammunition can landing in two centimetres of flood water. A heavy splash with a boxy metal knock inside it, the rounds jolting, then water draining off the lid.

**`loot_magazine_loaded.wav`** · 0.5 s · 4 takes
> Loaded 30-round polymer rifle magazine falling on concrete. A solid plastic clack with weight behind it, a faint brass rattle inside, one short bounce at 0.2 s. Heavier than an empty magazine.

**`loot_rounds_scatter.wav`** · 1.2 s · 4 takes
> Seven loose loaded rifle cartridges scattering on concrete. Uneven bright brass ticks between 3 and 6 kHz with a little more weight than empty casings, spread over 0.5 s, then two or three rolling in slow curves until they stop.

**`loot_rounds_roll.wav`** · 0.8 s · 3 takes
> One loaded cartridge rolling in a curve on rough concrete and rocking to a stop. Small, dry and bright.

## Picking up and interface

Short cues that tell the player what they got without looking. Each item has its own material, so they are easy to tell apart. pickup_ammo and the health sounds already exist in sounds.json.

**`loot_ring_on.wav`** · 0.45 s · 3 takes
> The pick-up light opening on the ground around a dropped item. A soft airy rise from 400 Hz to 1.2 kHz in 0.15 s, a gentle glassy tap, quick fade. Subtle, not musical.

**`loot_ring_hum.wav`** · 4 s · loop
> Loop. A very quiet electric hum around a glowing pick-up, near 220 Hz, breathing slowly once every 1.2 s. It should only be noticed within two metres.

**`pickup_armor.wav`** · 0.55 s · 3 takes
> Picking up an armour plate. A glove scrapes a heavy ceramic plate off the ground, one dense knock near 180 Hz, then a short nylon slide as it goes in a pouch. A faint, clean confirming tone near 520 Hz under the last 0.15 s.

**`pickup_grenade.wav`** · 0.45 s · 3 takes
> Picking up a grenade. A glove closes on thick iron, the lever gives one small tick, then it is pushed into a stiff pouch and a press stud snaps. A faint confirming tone near 390 Hz under the snap.

**`pickup_ammo_can.wav`** · 0.6 s · 3 takes
> Grabbing ammunition out of a steel can. The latch clanks open, a hand pulls a loaded magazine through loose rounds, brass rattles, the magazine is slapped into a pouch.

**`pickup_full.wav`** · 0.3 s · 2 takes
> The player already carries the maximum. A soft gloved tap on the item and two quick dull ticks, falling slightly in pitch. A calm no, not an alarm.

**`armor_bar_fill.wav`** · 0.4 s · 2 takes
> Interface. The armour bar fills on screen. A short granular ceramic shimmer rising from 500 Hz to 1.5 kHz, ending in one small solid click. Plays at 1.24 s of the armour animation.

**`armor_low.wav`** · 0.5 s · 2 takes
> Interface. Armour is nearly gone. Two low, dry ceramic ticks 0.12 s apart with a short tense hum under them. Clear over gunfire without being loud.

**`armor_empty_deny.wav`** · 0.25 s · 2 takes
> Interface. The player tries to fit a plate but has none. An empty nylon pouch pressed flat, then one dull click.
