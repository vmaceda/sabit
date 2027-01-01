# What is still to be recorded

33 spoken lines and 40 sounds (116 files with all the takes). `voices.json` and `sounds.json` hold the same lists. Change `make_pack.py`, not this file.

## Spoken lines

### SABIT Announcer

| Id | When it plays | Line | How to say it | At most |
| --- | --- | --- | --- | --- |
| `stadium/stage_ali_mall_1` | The Ali Mall stage appears | In this corner, seventies neon. In the other, you! Ali Mall! | Old boxing ring announcer, long vowels | 6.0 s |
| `stadium/sharks_0` | A shark tank breaks and the sharks are out | Sharks on the loose! Everybody out of the water! | Real alarm that turns into delight | 4.0 s |
| `stadium/sharks_1` | A shark tank breaks and the sharks are out | The glass is gone, and lunch is walking around! Sharks! | Real alarm that turns into delight | 4.0 s |
| `stadium/tankBurst_0` | An aquarium bursts near you | There goes the aquarium! Hold on to something! | Shouted over rushing water | 4.0 s |
| `stadium/tankBurst_1` | An aquarium bursts near you | Somebody broke the big fish tank! Mind the wave! | Shouted over rushing water | 4.0 s |
| `stadium/buildingDown_0` | You bring a building down | Look out below! The whole thing is coming down! | Full roar | 4.0 s |
| `stadium/buildingDown_1` | You bring a building down | One less building on the skyline! Run! | Full roar | 4.0 s |
| `stadium/swim_0` | You are pulled out of the water | Out of the water! This is not a beach holiday! | Amused, shaking his head | 4.0 s |
| `stadium/swim_1` | You are pulled out of the water | Wet boots, warm gun. Back in the fight! | Amused, shaking his head | 4.0 s |

### Ghost Face

| Id | When it plays | Line | How to say it | At most |
| --- | --- | --- | --- | --- |
| `enemy/enemy_taunt_24` | An enemy shouts at you over the radio | That crate will not stop a bullet! | Rough and fast, out of breath, in the middle of a fight | 3.5 s |
| `enemy/enemy_taunt_26` | An enemy shouts at you over the radio | Wood is not armor, my friend! | Rough and fast, out of breath, in the middle of a fight | 3.5 s |
| `enemy/enemy_taunt_28` | An enemy shouts at you over the radio | One rocket and that wall comes down on you! | Rough and fast, out of breath, in the middle of a fight | 3.5 s |
| `enemy/enemy_taunt_30` | An enemy shouts at you over the radio | I will level this whole block to get you! | Rough and fast, out of breath, in the middle of a fight | 3.5 s |
| `enemy/enemy_taunt_32` | An enemy shouts at you over the radio | Cut the cable! Watch them drop! | Rough and fast, out of breath, in the middle of a fight | 3.5 s |
| `enemy/enemy_taunt_34` | An enemy shouts at you over the radio | I saw your boots! Bad place to hide! | Rough and fast, out of breath, in the middle of a fight | 3.5 s |

### Dwarf Voice

| Id | When it plays | Line | How to say it | At most |
| --- | --- | --- | --- | --- |
| `enemy/enemy_taunt_25` | An enemy shouts at you over the radio | Nice hiding place! I can shoot straight through it! | Rough and fast, out of breath, in the middle of a fight | 3.5 s |
| `enemy/enemy_taunt_27` | An enemy shouts at you over the radio | Stay behind that stall! Makes it easy for me! | Rough and fast, out of breath, in the middle of a fight | 3.5 s |
| `enemy/enemy_taunt_29` | An enemy shouts at you over the radio | Your fortress is falling apart! So are you! | Rough and fast, out of breath, in the middle of a fight | 3.5 s |
| `enemy/enemy_taunt_31` | An enemy shouts at you over the radio | Hear that? That is the sound of you losing! | Rough and fast, out of breath, in the middle of a fight | 3.5 s |
| `enemy/enemy_taunt_33` | An enemy shouts at you over the radio | You are loud, you are slow, and you are next! | Rough and fast, out of breath, in the middle of a fight | 3.5 s |
| `enemy/enemy_taunt_35` | An enemy shouts at you over the radio | Go on, peek again! I dare you! | Rough and fast, out of breath, in the middle of a fight | 3.5 s |

### Fighting Announcer

| Id | When it plays | Line | How to say it | At most |
| --- | --- | --- | --- | --- |
| `titan/sharks_0` | A shark tank breaks and the sharks are out | Sharks. Feed them. | Delighted, slow | 3.4 s |
| `titan/tankBurst_0` | An aquarium bursts | The sea is free. | Flat fact | 2.0 s |
| `titan/buildingDown_0` | You bring a building down | It falls. All of it. | Full weight | 3.4 s |
| `titan/swim_0` | You are pulled out of the water | The water does not want you. | Disappointed | 3.4 s |

### Unreal Voice

| Id | When it plays | Line | How to say it | At most |
| --- | --- | --- | --- | --- |
| `siren/multi_0` | Four or more kills quickly | Slaughter! | The biggest line of all: long vowels. AGAIN: The long vowel was swallowed, so speak it very clearly | 3.4 s |
| `siren/sharks_0` | A shark tank breaks and the sharks are out | Sharks. Feed them. | Delighted, slow | 3.4 s |
| `siren/tankBurst_0` | An aquarium bursts | The sea is free. | Flat fact | 2.0 s |
| `siren/buildingDown_0` | You bring a building down | It falls. All of it. | Full weight | 3.4 s |
| `siren/swim_0` | You are pulled out of the water | The water does not want you. | Disappointed | 3.4 s |
| `siren/demoHeld_1` | Time runs out and it stands | The wall holds. | Respect. AGAIN: Heard as "The war hates", so speak it very clearly | 3.4 s |
| `siren/victory_0` | You win | Victory. | Full weight. AGAIN: The middle of the word was lost, so speak it very clearly | 3.4 s |
| `siren/died_1` | You fall | Pathetic. | Without pity. AGAIN: Heard as "Has started", so speak it very clearly | 2.0 s |

## Sounds

Style for all of them: Realistic modern shooter sound design. Dry and close unless stated, no music, no voices, no reverb tail beyond what is described. 48 kHz, 24-bit WAV, mono for one-shots, stereo for loops. No silence before the sound starts. Peak at -3 dBFS.

### Aquarium

**`tank_burst_large`** (6 s, 2 takes). A tank the size of a house breaks.

A public aquarium tank of 1000 cubic metres bursting, heard from about 12 m inside a hall. At 0 s one thick, deep acrylic crack like a cannon. Until 0.8 s heavy shards break and fall. From 0.3 s a huge wall of water roars out, deepest at 1.5 s, hits walls and floor, then thins into a rushing, sucking drain until the end. No voices.

**`tank_burst_small`** (2.5 s, 3 takes). A small tank breaks.

A wall aquarium of two cubic metres bursting, from 6 m. At 0 s a sharp glass crack, shards raining on tile until 0.6 s, and one heavy slap of water on the floor at 0.3 s that spreads and runs off.

**`tank_leak`** (0.9 s, 4 takes). A bullet makes a hole in a tank.

One bullet through thick aquarium glass. At 0 s a hard tick with a tiny crunch, then a thin jet of water hissing out under pressure, steady until it fades at the end.

**`water_drip`** (0.5 s, 6 takes). The jet from a leak lands on the floor.

A short splatter of a thin water jet hitting a wet tile floor: a few quick patters and one rounder drop.

**`shark_snap`** (0.7 s, 3 takes). A shark bites and misses.

A great white shark lunging in knee-deep water and snapping at nothing. At 0 s a heavy push of water, at 0.25 s the jaws clap shut with a dull, wooden knock, then water falls back. No growl: sharks have no voice.

**`shark_bite`** (1.1 s, 3 takes). A shark catches somebody.

A great white shark catching a fighter in armor in shallow water. At 0 s a violent thrash of water, at 0.15 s jaws close on cloth and hard plates with a deep crunch and two cracks, then one shake and a heavy splash. No scream, no growl.

### Zoo

**`animal_tiger`** (2.2 s, 3 takes). A tiger calls.

One adult tiger, 15 m away in the open: a low rasping moan that opens into a short roar and ends in a breath. Natural, no echo effect.

**`animal_lion`** (2.6 s, 3 takes). A lion calls.

One male lion, 15 m away in the open: one full chesty roar, then two shorter grunts that die away.

**`animal_zebra`** (1.4 s, 3 takes). A zebra calls.

One plains zebra, 12 m away: its high, barking, two-tone bray, three or four quick calls with an audible breath in between.

**`animal_deer`** (0.7 s, 3 takes). A deer takes fright.

One small spotted deer, 12 m away: a single sharp alarm bark with a whistle in it, and one hoof stamp.

**`animal_capybara`** (0.9 s, 3 takes). A capybara calls.

One capybara, 8 m away: a few soft purring clicks and a short high whistle, then a low cough-like bark.

**`animal_macaque`** (1.2 s, 4 takes). Macaques quarrel.

Two or three long-tailed macaques, 10 m away: short angry chatter, one shrill screech, a bark.

**`animal_ostrich`** (1.6 s, 2 takes). An ostrich booms.

One male ostrich, 12 m away: its deep boom from the throat, two short notes and a long one, almost like a distant lion.

**`animal_peacock`** (1.5 s, 3 takes). A peacock calls.

One peacock, 20 m away in the open: its loud rising and falling cry, twice, piercing.

**`animal_crocodile`** (1.5 s, 2 takes). A crocodile hisses.

One large saltwater crocodile, 8 m away: a long low hiss that grows into a rattling growl, then jaws clap once and water laps.

**`fountain_loop`** (12 s, 1 take, loop). Beside a fountain.

Close beside a round stone park fountain three metres high: steady falling water with a soft splash in the basin, a few heavier drops. Even from start to end. Seamless loop.

### Fire and blood

**`fire_crackle`** (0.7 s, 8 takes). A fire burns near you, played again and again.

A short piece of a burning wood and fabric fire, from 3 m: two to five dry pops over a soft breath of flame. Starts and ends softly enough to be laid over another take.

**`gore_splat`** (0.35 s, 6 takes). Something wet hits a wall or the floor.

A wet handful of raw meat slapped on concrete: one dull, soft smack, a tiny squelch, two or three drops after it. No voice, no bone.

### Bullets and steps

**`impact_wood`** (0.35 s, 5 takes). A bullet hits or leaves wood.

Single rifle bullet going through a wooden crate board, from 4 m: a hard dry knock with a splintering crack, two small chips falling.

**`impact_concrete`** (0.3 s, 5 takes). A bullet hits concrete.

Single rifle bullet hitting a concrete wall, from 4 m: a hard spat with a puff of grit, a few crumbs falling.

**`impact_metal`** (0.4 s, 5 takes). A bullet hits or leaves metal.

Single rifle bullet punching through sheet steel such as a car door, from 4 m: a short flat bang with a tinny ring that stops quickly. No ricochet whine.

**`impact_glass`** (0.4 s, 5 takes). A bullet goes through a shop window that stays standing.

Single rifle bullet through thick laminated shop glass, from 4 m: a sharp tick, a short crunch of cracks spreading, a few crumbs of glass falling.

**`step_wood`** (0.3 s, 6 takes). A step on planks.

Combat boot running on a hollow plank walkway: a dull knock with a faint creak and a little grit.

**`step_metal`** (0.25 s, 6 takes). A step on steel.

Combat boot running on a steel grating: a short hollow ring under a rubber thud.

### Loot

**`loot_armor_release`** (0.35 s, 3 takes). A falling fighter loses an armor plate.

An armor plate torn out of a vest by an impact. Hook-and-loop tape ripping for 0.12 s, a strap popping free, then a low short whoosh as the plate leaves.

**`loot_grenades_release`** (0.4 s, 3 takes). A falling fighter loses grenades.

A grenade pouch bursting open on a falling body. Two press studs popping 40 ms apart, stiff nylon flapping, three metal objects knocking together once as they come free.

**`loot_ammo_release`** (0.35 s, 3 takes). A falling fighter loses ammunition.

A loaded ammunition can torn off a belt. A metal clip pinging open, a web strap sliding through a ring, cartridges shifting inside the can.

### Places

**`amb_binondo`** (30 s, 1 take, loop). All the time in Binondo.

Narrow Chinatown street in light rain at night. Drips from awnings onto canvas, a small canal slapping its walls, neon buzz near 120 Hz, a metal shutter rattling far off. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.

**`amb_divisoria`** (30 s, 1 take, loop). All the time in Divisoria.

Large covered night market, emptied in a hurry. Loose tarps flapping, a generator humming near 100 Hz, a grill still sizzling, hangers ticking on a rail. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.

**`amb_vigan`** (30 s, 1 take, loop). All the time in Vigan.

Hot, still colonial street at noon. Cicadas far away, a wooden shutter creaking, dry leaves scraping across cobbles, one distant rooster. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.

**`amb_terraces`** (30 s, 1 take, loop). All the time in The rice terraces.

Mountain rice terraces in morning mist. Water trickling from level to level, frogs, a few birds with a long natural echo across the valley, soft wind in grass. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.

**`amb_palawan`** (30 s, 1 take, loop). All the time in Palawan.

Sheltered limestone lagoon. Small waves on coral sand, water knocking in rock hollows, palms rustling, swiftlets chirping high on the cliff. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.

**`amb_laot`** (30 s, 1 take, loop). All the time in The stilt village.

Stilt village above the sea. Swell washing round wooden posts, planks creaking slowly, sails flapping, boats knocking together, a few gulls. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.

**`amb_abo`** (30 s, 1 take, loop). All the time in Abo.

Town under a restless volcano. Very low rumble near 30 Hz that comes and goes, fine ash hissing on tin roofs, muffled air, a loose sheet of metal tapping. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.

**`amb_treetops`** (30 s, 1 take, loop). All the time in The treetops.

High in the crown of a giant rainforest tree, 26 m up. Wind moving through large leaves, rope and timber creaking, insects, a hornbill calling far off now and then. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.

**`amb_mall`** (30 s, 1 take, loop). All the time in Megamall, Glorietta and Ali Mall.

Inside a very large shopping mall that has just been emptied. Broad hum of air conditioning, an escalator still running with a soft tick, a shop shutter knocking once, high empty echo. No people, no music. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.

**`amb_mall_of_asia`** (30 s, 1 take, loop). All the time in Mall of Asia.

Open-air seaside promenade beside a large mall in the evening. Small waves against a stone sea wall, warm wind, palm leaves, a halyard ticking on a pole, a slow creak of a big wheel far off. No people, no music. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.

**`amb_bgc`** (30 s, 1 take, loop). All the time in BGC.

Modern business district between glass towers, emptied of people. Wind whistling softly round high corners, hum of roof fans, a pedestrian signal ticking, traffic very far away. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.

**`amb_manila_zoo`** (30 s, 1 take, loop). All the time in Manila Zoo.

Old city zoo full of trees at midday. Cicadas, many small birds, a lagoon lapping, leaves in light wind, city traffic faint behind the wall. No roars and no peacocks: those are separate sounds. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.

**`amb_ocean_park`** (30 s, 1 take, loop). All the time in Ocean Park.

Inside a dark public aquarium without visitors. Deep hum of pumps near 60 Hz, water circulating behind thick glass, slow bubbles, a cool hollow echo. No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.
