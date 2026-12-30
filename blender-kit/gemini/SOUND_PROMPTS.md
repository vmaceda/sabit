# SABIT sound guide

126 sounds for the game, each written as a prompt you can paste into Gemini with your audio-studio MCP connected. 108 match a sound the game already makes. The 18 marked **new** are extras it does not play yet.

The pitches and timings come from the game's own sound code, so a finished file will fit where the current sound sits. `sounds.json` holds the same list for batch work. Sounds for the hook, ropes, grenades and explosions are in `GEAR_SOUND_PROMPTS.md`.

## Start here

Paste this first. It sets the style for everything after it.

> You are making sound effects for SABIT, a fast first-person shooter set in Metro Manila where the player swings between buildings on cable gear. Use the connected audio-studio tools. Check which tools and limits you have before you start, and tell me if a length or format below is not possible.
>
> Style for every sound: Realistic modern shooter sound design. Dry and close unless stated, no music, no voices, no reverb tail beyond what is described. 48 kHz, 24-bit WAV, mono for one-shots, stereo for loops. No silence before the sound starts. Peak at -3 dBFS.
>
> Where I ask for several takes, keep the same character and vary the detail slightly, and add _1, _2 and so on to the file name. Make one sound, let me hear it, then wait for me.

To work in batches, attach `sounds.json` and use:

> Read sounds.json. Make every sound in the section "Harness gear", using its prompt, length, loop and takes, and save each one under its file name. List anything that failed.

**Good order:** the four close gunshots, then harness, wind, one full reload, and the rest.

**Checks that matter:** loops must join without a click. Play the Volk shot 18 times a second and the AR-15 shot 13 times a second; if they turn to mush, ask for a shorter tail. Compare guns side by side: Volk lightest, then Kestrel, AR-15, and Summit far heavier.

## Weapons: shots

Close versions are what the player hears from their own gun: dry, mono, centred. Distant versions are for enemies.

**`gun_kestrel_close.wav`** · 0.6 s · 4 takes
> Sharp, snappy 9mm pistol shot. A hard high crack, a tight punch in the low mids around 200 Hz falling fast to 60 Hz, then the slide clattering back and forward 35 and 58 ms after the shot. Short concrete slapback, gone in a third of a second. Quick and light, never boomy.

**`gun_kestrel_far.wav`** · 1.2 s · 3 takes
> Single 9mm pistol shot 60 m away between concrete buildings. The crack is dulled, the body is a flat pop, and three separate echoes come back off facades within 0.3 s.

**`gun_ar15_close.wav`** · 0.8 s · 4 takes
> Tight 5.56mm rifle shot from the shoulder. A supersonic crack up front, a solid chest thump sweeping 180 down to 48 Hz in a tenth of a second, a metallic buffer spring twang underneath and the bolt cycling. Half a second of urban tail. It must stay clean when repeated 12 to 13 times a second.

**`gun_ar15_far.wav`** · 1.4 s · 3 takes
> Single 5.56mm rifle shot 80 m away in a concrete street. The crack arrives first, a softer thump follows, then echoes roll down the avenue.

**`gun_volk_close.wav`** · 0.35 s · 4 takes
> Fast, thin 5.7mm submachine gun shot. A bright spitting snap centred near 2.5 kHz, very little bass, a light rattle from the drum magazine, almost no tail. Built to be fired 18 times a second, so it has to end within 0.2 s without smearing.

**`gun_volk_far.wav`** · 1.2 s · 3 takes
> Submachine gun shot 50 m away, a dry papery snap with one quick echo from a wall.

**`gun_summit_close.wav`** · 2.2 s · 4 takes
> Enormous .338 sniper rifle shot. A violent crack, a deep pressure wave dropping from 140 to 28 Hz over 0.3 s that you feel in the chest, dust and loose objects rattling, then a long rolling thunder tail between tall concrete buildings for a second and a half.

**`gun_summit_far.wav`** · 2.8 s · 3 takes
> .338 sniper shot 150 m away. A supersonic crack overhead, a gap of 0.2 s, then a deep boom that rolls through the whole city district for two seconds.

**`gun_dry_fire.wav`** · 0.15 s · 3 takes
> Trigger pulled on an empty gun. One small dry steel click around 3.2 kHz, no ring, no room.

**`gun_burst_ar15.wav`** · 0.6 s · 2 takes · **new**
> Three-round burst from a 5.56mm rifle at 760 rounds a minute, shots 79 ms apart. Same character as the single shot, with the buffer spring audible between shots and one shared echo at the end.


## Weapons: handling

**`gun_swap.wav`** · 0.35 s · 3 takes
> Swapping weapons: a quick rustle of nylon sling and jacket sleeve rising in pitch, then a firm click at 0.12 s as the new gun is gripped.

**`gun_aim_in.wav`** · 0.2 s · 3 takes · **new**
> Raising a rifle to the eye: very soft cloth movement and one tiny polymer tick. Barely audible.

**`casing_brass.wav`** · 0.35 s · 5 takes
> Empty brass cartridge bouncing on concrete. A bright ting between 3.6 and 5.2 kHz, then a second smaller bounce a tenth of a second later.

**`casing_338.wav`** · 0.6 s · 3 takes · **new**
> Large .338 brass case hitting concrete: lower, longer bell-like ring, two bounces, then a short roll.

**`magazine_ground_polymer.wav`** · 0.45 s · 4 takes
> Empty polymer rifle magazine dropped from chest height onto a concrete train platform. Hollow plastic clack, a corner bounce 0.1 s later, short skid.

**`magazine_ground_steel.wav`** · 0.45 s · 4 takes
> Empty steel magazine dropped on concrete. Hard metallic clank with a hollow ring near 400 Hz, one bounce and a scrape.

**`magazine_ground_drum.wav`** · 0.6 s · 3 takes
> Empty drum magazine dropped on concrete. Hollow plastic thud, spring rattle inside, wobbling to rest.

**`bullet_whiz.wav`** · 0.3 s · 5 takes
> Bullet passing close to the ear. A thin tearing whistle sweeping from 4.2 kHz down to 1.3 kHz in 0.16 s, left to right.

**`melee_swing.wav`** · 0.25 s · 3 takes
> Rifle butt swung hard through the air: a short whoosh rising from 500 Hz to 1.9 kHz with cloth snap.

**`melee_hit.wav`** · 0.35 s · 3 takes
> Rifle butt striking armour and body. Deep thud falling from 130 to 36 Hz, a plastic plate crack on top, no gore.


## Reload: Kestrel 9

9mm pistol. Overall character: light steel and polymer, higher pitched and quick. Record every step in the same dry, close space so they join up.

**`reload_kestrel_hand_leaves.wav`** · 0.25 s · 2 takes
> Nylon jacket sleeve and glove leaving the gun, soft and close, 0.2 s.

**`reload_kestrel_mag_release.wav`** · 0.12 s · 2 takes
> Magazine release pressed: one crisp click, light steel and polymer, higher pitched and quick.

**`reload_kestrel_mag_drop.wav`** · 0.16 s · 2 takes
> Slim steel pistol magazine released and sliding free of the polymer grip under its own weight, helped by a flick of the wrist. Quick hollow scrape falling in pitch, nothing at the end.

**`reload_kestrel_mag_out.wav`** · 0.2 s · 3 takes
> Slim steel pistol magazine pulled by hand from the polymer grip: a short scrape falling in pitch, then a faint click as it clears.

**`reload_kestrel_pouch.wav`** · 0.25 s · 3 takes
> Gloved hand at a nylon pouch: the empty goes in or a fresh slim steel pistol magazine comes out, a rustle of webbing and a small knock at 0.09 s.

**`reload_kestrel_mag_align.wav`** · 0.13 s · 2 takes
> Lip of a full slim steel pistol magazine finding the polymer grip: a small tick, then a scrape rising in pitch. You can hear that it is heavy with rounds.

**`reload_kestrel_mag_in.wav`** · 0.25 s · 3 takes
> Full slim steel pistol magazine driven home into the polymer grip. The biggest hit of the reload: a palm thud with weight behind it, the latch snapping shut 8 ms later and a small rattle after it. Light steel and polymer, higher pitched and quick.

**`reload_kestrel_action_home.wav`** · 0.22 s · 2 takes
> Kestrel pistol slide released with the thumb and slamming forward: 0.02 s of spring, then a hard bright steel clack.

**`reload_kestrel_settle.wav`** · 0.25 s · 2 takes
> Both hands settling back on the Kestrel 9: soft cloth, one low knock of the stock against the shoulder.

**`reload_kestrel_full_tactical.wav`** · 1.3 s · 2 takes
> Complete Kestrel 9 reload in one take, 1.3 s long, rounds left, old magazine kept. Light steel and polymer, higher pitched and quick. Close, dry, first-person. Hits at exactly: 0.03 s hand leaves the gun, 0.21 s release click, 0.25 s magazine pulled out, 0.48 s hand at the pouch, 0.73 s new magazine meets the well, 0.82 s MAGAZINE SEATED (loudest), 1.17 s hands settle. Quiet breathing room between hits, no music, no gunshots.

**`reload_kestrel_full_empty.wav`** · 1.6 s · 2 takes
> Complete Kestrel 9 reload in one take, 1.6 s long, gun empty, magazine thrown away. Light steel and polymer, higher pitched and quick. Close, dry, first-person. Hits at exactly: 0.03 s hand leaves the gun, 0.10 s release click, 0.21 s magazine thrown clear, 0.32 s hand at the pouch, 0.70 s new magazine meets the well, 0.81 s MAGAZINE SEATED (loudest), 1.11 s ACTION CLOSES (second loudest), 1.44 s hands settle. Quiet breathing room between hits, no music, no gunshots.


## Reload: AR-15

5.56mm rifle. Overall character: aluminium receiver and steel bolt, medium pitch, solid. Record every step in the same dry, close space so they join up.

**`reload_ar15_hand_leaves.wav`** · 0.25 s · 2 takes
> Nylon jacket sleeve and glove leaving the gun, soft and close, 0.2 s.

**`reload_ar15_mag_release.wav`** · 0.12 s · 2 takes
> Magazine release pressed: one crisp click, aluminium receiver and steel bolt, medium pitch, solid.

**`reload_ar15_mag_drop.wav`** · 0.16 s · 2 takes
> Ribbed polymer rifle magazine released and sliding free of the aluminium magazine well under its own weight, helped by a flick of the wrist. Quick hollow scrape falling in pitch, nothing at the end.

**`reload_ar15_mag_out.wav`** · 0.2 s · 3 takes
> Ribbed polymer rifle magazine pulled by hand from the aluminium magazine well: a short scrape falling in pitch, then a faint click as it clears.

**`reload_ar15_pouch.wav`** · 0.25 s · 3 takes
> Gloved hand at a nylon pouch: the empty goes in or a fresh ribbed polymer rifle magazine comes out, a rustle of webbing and a small knock at 0.09 s.

**`reload_ar15_mag_align.wav`** · 0.13 s · 2 takes
> Lip of a full ribbed polymer rifle magazine finding the aluminium magazine well: a small tick, then a scrape rising in pitch. You can hear that it is heavy with rounds.

**`reload_ar15_mag_in.wav`** · 0.25 s · 3 takes
> Full ribbed polymer rifle magazine driven home into the aluminium magazine well. The biggest hit of the reload: a palm thud with weight behind it, the latch snapping shut 8 ms later and a small rattle after it. Aluminium receiver and steel bolt, medium pitch, solid.

**`reload_ar15_mag_tap.wav`** · 0.12 s · 2 takes
> Gloved palm tapping the base of a seated ribbed polymer rifle magazine to be sure: muted, rounded, half as loud as the insertion.

**`reload_ar15_action_home.wav`** · 0.22 s · 2 takes
> Palm slapping an AR-15 bolt release, the bolt flying forward: a flat slap, a buffer spring twang, then a heavy steel clack as it locks.

**`reload_ar15_settle.wav`** · 0.25 s · 2 takes
> Both hands settling back on the AR-15: soft cloth, one low knock of the stock against the shoulder.

**`reload_ar15_full_tactical.wav`** · 1.85 s · 2 takes
> Complete AR-15 reload in one take, 1.85 s long, rounds left, old magazine kept. Aluminium receiver and steel bolt, medium pitch, solid. Close, dry, first-person. Hits at exactly: 0.06 s hand leaves the gun, 0.37 s release click, 0.43 s magazine pulled out, 0.72 s hand at the pouch, 1.08 s new magazine meets the well, 1.16 s MAGAZINE SEATED (loudest), 1.29 s palm tap, 1.67 s hands settle. Quiet breathing room between hits, no music, no gunshots.

**`reload_ar15_full_empty.wav`** · 2.35 s · 2 takes
> Complete AR-15 reload in one take, 2.35 s long, gun empty, magazine thrown away. Aluminium receiver and steel bolt, medium pitch, solid. Close, dry, first-person. Hits at exactly: 0.05 s hand leaves the gun, 0.21 s release click, 0.31 s magazine thrown clear, 0.47 s hand at the pouch, 0.99 s new magazine meets the well, 1.09 s MAGAZINE SEATED (loudest), 1.54 s ACTION CLOSES (second loudest), 2.16 s hands settle. Quiet breathing room between hits, no music, no gunshots.


## Reload: Volk

5.7mm submachine gun. Overall character: hollow polymer shell with light steel inside, slightly hollow and rattly. Record every step in the same dry, close space so they join up.

**`reload_volk_hand_leaves.wav`** · 0.25 s · 2 takes
> Nylon jacket sleeve and glove leaving the gun, soft and close, 0.2 s.

**`reload_volk_mag_release.wav`** · 0.12 s · 2 takes
> Magazine release pressed: one crisp click, hollow polymer shell with light steel inside, slightly hollow and rattly.

**`reload_volk_mag_drop.wav`** · 0.16 s · 2 takes
> 50-round drum magazine full of loose-sounding cartridges released and sliding free of the polymer shell under its own weight, helped by a flick of the wrist. Quick hollow scrape falling in pitch, nothing at the end.

**`reload_volk_mag_out.wav`** · 0.2 s · 3 takes
> 50-round drum magazine full of loose-sounding cartridges pulled by hand from the polymer shell: a short scrape falling in pitch, then a faint click as it clears.

**`reload_volk_pouch.wav`** · 0.25 s · 3 takes
> Gloved hand at a nylon pouch: the empty goes in or a fresh 50-round drum magazine full of loose-sounding cartridges comes out, a rustle of webbing and a small knock at 0.09 s.

**`reload_volk_mag_align.wav`** · 0.13 s · 2 takes
> Lip of a full 50-round drum magazine full of loose-sounding cartridges finding the polymer shell: a small tick, then a scrape rising in pitch. You can hear that it is heavy with rounds.

**`reload_volk_mag_in.wav`** · 0.25 s · 3 takes
> Full 50-round drum magazine full of loose-sounding cartridges driven home into the polymer shell. The biggest hit of the reload: a palm thud with weight behind it, the latch snapping shut 8 ms later and a small rattle after it. Hollow polymer shell with light steel inside, slightly hollow and rattly.

**`reload_volk_mag_tap.wav`** · 0.12 s · 2 takes
> Gloved palm tapping the base of a seated 50-round drum magazine full of loose-sounding cartridges to be sure: muted, rounded, half as loud as the insertion.

**`reload_volk_action_back.wav`** · 0.22 s · 2 takes
> Volk charging handle hooked by the fingers and racked back: ratcheting steel slide rising in pitch, ending in a click.

**`reload_volk_action_home.wav`** · 0.22 s · 2 takes
> Volk charging handle let go: the spring snaps it forward into a light, hollow steel clack.

**`reload_volk_settle.wav`** · 0.25 s · 2 takes
> Both hands settling back on the Volk: soft cloth, one low knock of the stock against the shoulder.

**`reload_volk_full_tactical.wav`** · 1.75 s · 2 takes
> Complete Volk reload in one take, 1.75 s long, rounds left, old magazine kept. Hollow polymer shell with light steel inside, slightly hollow and rattly. Close, dry, first-person. Hits at exactly: 0.05 s hand leaves the gun, 0.35 s release click, 0.42 s magazine pulled out, 0.68 s hand at the pouch, 1.01 s new magazine meets the well, 1.09 s MAGAZINE SEATED (loudest), 1.19 s palm tap, 1.57 s hands settle. Quiet breathing room between hits, no music, no gunshots.

**`reload_volk_full_empty.wav`** · 2.3 s · 2 takes
> Complete Volk reload in one take, 2.3 s long, gun empty, magazine thrown away. Hollow polymer shell with light steel inside, slightly hollow and rattly. Close, dry, first-person. Hits at exactly: 0.05 s hand leaves the gun, 0.23 s release click, 0.32 s magazine thrown clear, 0.46 s hand at the pouch, 0.97 s new magazine meets the well, 1.06 s MAGAZINE SEATED (loudest), 1.53 s action pulled back, 1.67 s ACTION CLOSES (second loudest), 2.12 s hands settle. Quiet breathing room between hits, no music, no gunshots.


## Reload: Summit

.338 bolt-action sniper rifle. Overall character: heavy machined steel, low pitched, weighty and precise. Record every step in the same dry, close space so they join up.

**`reload_summit_hand_leaves.wav`** · 0.25 s · 2 takes
> Nylon jacket sleeve and glove leaving the gun, soft and close, 0.2 s.

**`reload_summit_mag_release.wav`** · 0.12 s · 2 takes
> Magazine release pressed: one crisp click, heavy machined steel, low pitched, weighty and precise.

**`reload_summit_mag_drop.wav`** · 0.16 s · 2 takes
> Short heavy steel box magazine released and sliding free of the steel magazine well under its own weight, helped by a flick of the wrist. Quick hollow scrape falling in pitch, nothing at the end.

**`reload_summit_mag_out.wav`** · 0.2 s · 3 takes
> Short heavy steel box magazine pulled by hand from the steel magazine well: a short scrape falling in pitch, then a faint click as it clears.

**`reload_summit_pouch.wav`** · 0.25 s · 3 takes
> Gloved hand at a nylon pouch: the empty goes in or a fresh short heavy steel box magazine comes out, a rustle of webbing and a small knock at 0.09 s.

**`reload_summit_mag_align.wav`** · 0.13 s · 2 takes
> Lip of a full short heavy steel box magazine finding the steel magazine well: a small tick, then a scrape rising in pitch. You can hear that it is heavy with rounds.

**`reload_summit_mag_in.wav`** · 0.25 s · 3 takes
> Full short heavy steel box magazine driven home into the steel magazine well. The biggest hit of the reload: a palm thud with weight behind it, the latch snapping shut 8 ms later and a small rattle after it. Heavy machined steel, low pitched, weighty and precise.

**`reload_summit_mag_tap.wav`** · 0.12 s · 2 takes
> Gloved palm tapping the base of a seated short heavy steel box magazine to be sure: muted, rounded, half as loud as the insertion.

**`reload_summit_action_back.wav`** · 0.35 s · 2 takes
> Summit bolt handle lifted and drawn back: a greased steel clunk as it unlocks, a long smooth slide rising in pitch, then a firm stop.

**`reload_summit_action_home.wav`** · 0.35 s · 2 takes
> Summit bolt pushed forward and turned down: a smooth heavy slide, a round being chambered, then a deep precise lock like a safe door closing.

**`reload_summit_settle.wav`** · 0.25 s · 2 takes
> Both hands settling back on the Summit: soft cloth, one low knock of the stock against the shoulder.

**`reload_summit_full_tactical.wav`** · 2.3 s · 2 takes
> Complete Summit reload in one take, 2.3 s long, rounds left, old magazine kept. Heavy machined steel, low pitched, weighty and precise. Close, dry, first-person. Hits at exactly: 0.07 s hand leaves the gun, 0.46 s release click, 0.55 s magazine pulled out, 0.92 s hand at the pouch, 1.36 s new magazine meets the well, 1.47 s MAGAZINE SEATED (loudest), 1.59 s palm tap, 2.07 s hands settle. Quiet breathing room between hits, no music, no gunshots.

**`reload_summit_full_empty.wav`** · 3.1 s · 2 takes
> Complete Summit reload in one take, 3.1 s long, gun empty, magazine thrown away. Heavy machined steel, low pitched, weighty and precise. Close, dry, first-person. Hits at exactly: 0.06 s hand leaves the gun, 0.31 s release click, 0.43 s magazine thrown clear, 0.68 s hand at the pouch, 1.35 s new magazine meets the well, 1.48 s MAGAZINE SEATED (loudest), 1.98 s action pulled back, 2.37 s ACTION CLOSES (second loudest), 2.88 s hands settle. Quiet breathing room between hits, no music, no gunshots.


## Harness gear

Steam-age cable gear worn on the hips: compressed gas, steel cable, precise machined reels. Left and right are slightly different so the player can tell them apart.

**`harness_fire_left.wav`** · 0.4 s · 3 takes
> Left hip launcher firing a grappling hook. A compressed-gas pop, a pitch dropping from 320 to 90 Hz, steel cable whipping out with a rising zing from 1.3 to 3.6 kHz, and a thin hiss trailing off.

**`harness_fire_right.wav`** · 0.4 s · 3 takes
> Right hip launcher firing a grappling hook. Same as the left but slightly higher and tighter, the pitch dropping from 360 to 90 Hz.

**`harness_latch_concrete.wav`** · 0.4 s · 4 takes
> Steel hook biting into concrete at a distance. A sharp crunch, a low knock from 210 to 80 Hz, grit falling, and the cable ringing at 1.2 kHz as it goes tight.

**`harness_latch_metal.wav`** · 0.5 s · 3 takes · **new**
> Steel hook clamping onto a steel girder. Bright clang with a 1.2 kHz ring for a quarter of a second, cable humming as it goes tight.

**`harness_release.wav`** · 0.2 s · 3 takes
> Hook letting go and the cable snapping back: a quick metallic flick falling from 3 to 1.5 kHz.

**`harness_reel_slow.wav`** · 3 s · loop
> Cable reel pulling a person at low speed. Two meshed gears humming at 95 and 143 Hz under a light mechanical whirr near 1 kHz. Even and seamless.

**`harness_reel_fast.wav`** · 3 s · loop
> Cable reel at full speed. The gear hum climbs to about 400 and 600 Hz, a bright turbine-like whirr on top near 2.5 kHz, slight cable vibration. Even and seamless.

**`harness_cable_strain.wav`** · 1.2 s · 3 takes · **new**
> Steel cable under heavy load through a hard swing: a low creak and a rising metallic groan, then relief.

**`harness_gas_burst.wav`** · 0.8 s · 4 takes
> Short burst of compressed gas kicking the body forward. A deep whump below 420 Hz, then a bright jet rushing from 2.2 up to 5.2 kHz and dying in half a second. Powerful, clean, no fire.

**`harness_gas_low.wav`** · 0.6 s · 2 takes · **new**
> The same gas burst with a nearly empty tank: sputtering, thinner, coughing out.

**`enemy_jetpack.wav`** · 0.8 s · 3 takes
> Enemy twin-turbine jump pack lighting up nearby: a breathy roar sweeping from 800 Hz to 2.4 kHz over 0.6 s.


## Wind and speed

The game cross-fades these by speed. Wind starts at 7 m/s and is at its loudest at 43 m/s.

**`wind_light.wav`** · 6 s · loop
> Air moving past the ears at jogging-to-cycling speed. Soft, low, around 350 Hz, slow natural variation, no gusts. Seamless loop.

**`wind_medium.wav`** · 6 s · loop
> Air rushing past at motorcycle speed. Fuller, centred near 1 kHz, light buffeting in both ears. Seamless loop.

**`wind_heavy.wav`** · 6 s · loop
> Skydiving-level wind roar centred near 1.9 kHz, with jacket fabric flapping hard and low buffeting. Intense but not harsh. Seamless loop.

**`wind_passby.wav`** · 0.5 s · 4 takes · **new**
> Whoosh of a concrete pillar passing very close at high speed, left to right, deep and quick.


## Movement

**`step_concrete.wav`** · 0.2 s · 6 takes
> Combat boot footstep running on dusty concrete. Low thump near 500 Hz with a little grit.

**`step_metal.wav`** · 0.25 s · 6 takes · **new**
> Combat boot running on steel train-station grating. Short hollow ring.

**`step_wet.wav`** · 0.25 s · 6 takes · **new**
> Combat boot running through a shallow puddle on asphalt.

**`jump.wav`** · 0.25 s · 3 takes
> Push-off jump: boot scuff and jacket cloth, pitch rising slightly.

**`land_soft.wav`** · 0.3 s · 3 takes
> Boots landing from a small drop on concrete, knees absorbing it, gear rattling lightly.

**`land_hard.wav`** · 0.6 s · 3 takes
> Heavy landing from height. Deep thud from 110 to 40 Hz, concrete dust, harness buckles and magazines clattering.


## Environment: Metro Manila

A wet golden-hour district with an elevated railway. Loops sit far below the weapons.

**`amb_city.wav`** · 30 s · loop
> Metro Manila at golden hour heard from an elevated train platform. Constant distant traffic below 200 Hz, faint jeepney engines and horns, light drizzle, a far-off tricycle. No clear voices, no music, no birds close by. Seamless loop.

**`amb_drizzle.wav`** · 15 s · loop
> Very light drizzle on concrete and corrugated steel roofing, thin and high, above 5 kHz. Seamless loop.

**`horn_jeepney.wav`** · 0.6 s · 2 takes
> Classic jeepney horn at the start of a match: two cheerful brassy double-toots, G4 and B4 together, 0.22 s apart.

**`amb_street.wav`** · 30 s · loop · **new**
> Busy Manila side street at ground level: idling diesel jeepneys, a tricycle passing, sari-sari store chatter with no understandable words, a sizzling food stall, a dog barking far away. Seamless loop.

**`amb_under_viaduct.wav`** · 20 s · loop · **new**
> Under a concrete railway viaduct: boomy echo, water dripping into puddles, traffic hum bouncing off pillars. Seamless loop.

**`amb_rooftop.wav`** · 20 s · loop · **new**
> High rooftop above the city: open wind, humming air-conditioning units, laundry flapping, the city far below. Seamless loop.

**`train_pass.wav`** · 8 s · **new**
> Elevated light-rail train passing overhead: rails singing first, then heavy rhythmic wheel clatter through concrete, brakes squealing faintly as it leaves.

**`jeepney_pass.wav`** · 4 s · **new**
> Old diesel jeepney driving past: clattering engine, loose steel body panels, chrome rattling, a puff of exhaust.

**`tricycle_pass.wav`** · 4 s · **new**
> Philippine tricycle passing: small two-stroke motorcycle engine buzzing, sidecar frame rattling.

**`neon_buzz.wav`** · 5 s · loop · **new**
> Neon shop sign with a failing transformer: 60 Hz hum with small irregular crackles. Seamless loop.


## Destruction and explosions

**`break_concrete.wav`** · 0.9 s · 4 takes
> Concrete wall chunk blown apart by bullets. Low thump from 95 to 32 Hz, a crumbling burst, then five or six pebbles falling over half a second.

**`break_glass.wav`** · 0.8 s · 4 takes
> Shop window shattering: a bright burst above 3.8 kHz, then shards tinkling between 2.4 and 7.6 kHz on concrete.

**`break_wood.wav`** · 0.35 s · 4 takes
> Wooden crate splintering: four fast dry cracks between 500 Hz and 1.5 kHz.

**`break_metal.wav`** · 0.7 s · 4 takes
> Corrugated steel sheet punched and torn: a dull bang and an inharmonic ring at 410, 670 and 1130 Hz dying over half a second.

**`impact_concrete.wav`** · 0.2 s · 5 takes · **new**
> Single bullet hitting concrete: a hard spat with a puff of grit.

**`impact_metal.wav`** · 0.4 s · 5 takes · **new**
> Single bullet striking thick steel: sharp ping with a short ricochet whine.

**`explosion.wav`** · 2.5 s · 3 takes
> Fuel drum explosion in a concrete street. Instant sharp crack, a massive low drop from 120 to 22 Hz lasting 0.9 s, a roaring fireball fading over 1.3 s, debris raining down and echoes off buildings.


## Player, enemies and feedback

These are designed sounds, not recordings. Keep them short and clean enough to read through gunfire.

**`hit_body.wav`** · 0.1 s · 2 takes
> Hit marker: a tiny soft triangle-wave tick at 1.5 kHz, 50 ms.

**`hit_head.wav`** · 0.15 s · 2 takes
> Headshot marker: a brighter double tick at 2.1 and 3.15 kHz, crisp and satisfying.

**`kill_bell.wav`** · 0.8 s
> Signature kill sound: a clean two-note glass bell, E6 then B6 about 75 ms later, warm and short-tailed.

**`kill_bell_head.wav`** · 0.8 s
> Headshot kill: the same two-note bell a minor third higher, G6 then D7, with extra sparkle.

**`enemy_sniper_lock.wav`** · 0.25 s
> Enemy sniper laser locking on: three urgent electronic beeps at 1.9 kHz, 75 ms apart.

**`hurt.wav`** · 0.25 s · 4 takes
> Player hit by a bullet on armour: a dull thud from 170 to 60 Hz with a short gritty slap. No voice.

**`heartbeat.wav`** · 0.5 s
> Low-health heartbeat: one muffled lub-dub, two beats near 60 and 55 Hz, 0.17 s apart. Loops every 0.55 to 0.95 s.

**`focus_in.wav`** · 1.1 s
> Time slowing down: a tone sliding from 880 to 70 Hz over 0.8 s into a deep 52 Hz drone, as if going underwater.

**`focus_out.wav`** · 0.5 s
> Time snapping back to normal: a tone rising from 90 to 700 Hz, opening up at the end.

**`pickup_health.wav`** · 0.7 s
> Health pickup: three soft bells rising, C5 E5 G5, over a gentle upward shimmer.

**`pickup_mega.wav`** · 0.9 s
> Large health pickup: five bells rising, G4 C5 E5 G5 C6, bigger shimmer.

**`pickup_ammo.wav`** · 0.35 s · 2 takes
> Ammunition pickup: a loaded magazine clacking into a pouch with one small tone at 660 Hz.

**`medal.wav`** · 0.8 s
> Medal earned: four quick rising bells, G5 B5 D6 G6, 60 ms apart, proud but short.

**`ui_move.wav`** · 0.08 s
> Menu move: tiny soft tick at 520 Hz.

**`ui_accept.wav`** · 0.08 s
> Menu confirm: small clean tick at 720 Hz.

**`ui_back.wav`** · 0.08 s
> Menu back: small low tick at 360 Hz.


## Radio

The announcer comes through a handheld radio: narrow band from 480 Hz to 2.9 kHz, overdriven.

**`radio_open.wav`** · 0.1 s · 2 takes
> Handheld radio keyed on: a short squelch burst with a 1.25 kHz blip.

**`radio_close.wav`** · 0.18 s · 2 takes
> Handheld radio released: a longer squelch tail falling in pitch.

**`radio_bed.wav`** · 5 s · loop
> Quiet radio carrier hiss that sits under a voice, narrow band, with the odd crackle. Seamless loop.

## Putting them in the game

Convert each finished take to OGG Vorbis at 44.1 kHz, put it in `public/audio/sfx/`, and add it to `manifest.json` in the same folder. The key is the name without its ending, and the list holds the takes:

```json
"gun_dry_fire": ["gun_dry_fire_1.ogg", "gun_dry_fire_2.ogg"]
```

The game picks a take at random, and falls back to a built-in sound for anything missing.
