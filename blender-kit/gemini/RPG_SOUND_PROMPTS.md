# Sounds for the RPG and the falling buildings

27 sounds, 85 files with all the takes. `rpg_sounds.json` holds the same 27 for batch work.

The message below is written to run by itself: Gemini makes everything without waiting for an answer, so you can leave the computer on and go.

| Order | Section | Sounds | Files |
| --- | --- | --- | --- |
| 1 | RPG firing | 2 | 7 |
| 2 | RPG flight and blast | 3 | 10 |
| 3 | RPG reload | 7 | 20 |
| 4 | Buildings: chunks torn out | 2 | 8 |
| 5 | Buildings: warning and collapse | 5 | 17 |
| 6 | Extras | 8 | 23 |

## Start here

Attach `rpg_sounds.json` and paste this. It is the only message you need.

> You are making sound effects for SABIT, a fast first-person shooter set in the Philippines where the player swings between buildings on cable gear. Use the connected audio-studio tools. I am away from the computer, so do not wait for my answer at any point: work through the whole list, decide small things yourself, and report at the end.
>
> Style for every sound: Realistic modern shooter sound design. Dry and close unless stated, no music, no voices, no reverb tail beyond what is described. 48 kHz, 24-bit WAV, mono for one-shots, stereo for loops. No silence before the sound starts. Peak at -3 dBFS. Do not use recordings of real people or songs.
>
> Read rpg_sounds.json. Each entry has a section, a file name, a length in seconds, a number of takes and a prompt. Work in this order: RPG firing, RPG flight and blast, RPG reload, Buildings: chunks torn out, Buildings: warning and collapse, Extras. For each entry make every take, keep the same character, vary the detail slightly, and add _1, _2 and so on to the file name, for example gun_rpg_close_1.wav. Times inside a prompt are fixed: the picture on screen follows them. If a tool cannot make a sound that long, make the longest it allows and keep the times at the start. If a tool cannot make a sound that short, make a longer one and trim it.
>
> After each file, check it: it must start within 5 ms, must not clip, must not contain a voice or music, and must have the right length to within 10 percent. If one fails, make it again, at most three times, then go on and note it.
>
> When a section is done, save it before you start the next, so nothing is lost if you are cut off. Keep the WAV files in a folder called rpg_sounds_wav. Also save each one as OGG Vorbis, quality 6, in public/audio/sfx in the SABIT project folder if you can reach it, otherwise in a folder called rpg_sounds_ogg.
>
> If you can reach the project folder, add each sound to public/audio/sfx/manifest.json: the key is the file name without the take number, the value is the list of its OGG files, like the entries already there. Do not change or remove any entry that is already there, and change no other file. If you can use git there, commit only the new OGG files and the manifest to a new branch called gemini/rpg-sounds and push that branch. Do not push to main.
>
> At the end, list every file you made, every one that failed or came out shorter than asked, and where you saved them.

## If it stops early

Paste this:

> Continue with rpg_sounds.json from the first sound that has no finished file. Same rules, and do not wait for my answer.

If your tools cannot read the JSON file, paste the prompts below one at a time.

## The reload, on one line

The game plays each part at its own moment, so they are separate files. To hear whether they fit together, lay the first takes on a track at these times:

| Seconds | File | What you see |
| --- | --- | --- |
| 0.03 | `reload_rpg_hand_leaves` | The left hand lets go, the tube tips up |
| 0.52 | `reload_rpg_pouch` | The spare rocket comes off the back |
| 1.22 | `reload_rpg_mag_align` | Its tail meets the tube and slides in |
| 1.72 | `reload_rpg_mag_in` | It hits the bottom |
| 1.93 | `reload_rpg_mag_tap` | A quarter turn locks it |
| 2.54 | `reload_rpg_action_home` | The thumb cocks the hammer |
| 2.88 | `reload_rpg_settle` | Back on the shoulder |

The whole reload lasts 3.1 s.

## The collapse, on one line

| Seconds | File | What you see |
| --- | --- | --- |
| 0 | `building_groan` | Dust runs out of the walls |
| 1.1 | `building_collapse_close` | The building goes down |
| 3.5 to 5.4 | `building_settle` | The heap is all that is left: sooner for a low house, later for a tower |

## What to check when you are back

- The launch and the blast are clearly different: the launch is mostly rushing gas, the blast is mostly a hard crack.
- `building_chunk_close` contains no explosion. The game plays it together with `rpg_blast_close`.
- In `building_collapse_close` you can hear floor after floor, not one even roar.
- The far versions are duller than the close ones, not just quieter.
- The reload parts are quieter and drier than the shot.

**To put them in the game:** the sounds in the first five sections play by themselves as soon as the OGG files and the manifest entries are in. Until then the game makes its own simple versions. The "Extras" are new names: I still have to connect those in the game code once you have them.

## RPG firing

The shot itself. The rocket's own motor is a separate sound.

**`gun_rpg_close.wav`** · 2.2 s · 4 takes
> Shoulder-fired rocket launcher going off, heard by the person firing it. At 0 s one huge, dry, chest-hitting bang with a very fast attack, deeper and wider than any rifle. Straight after it a violent rush of gas out of the open rear of the tube, bright at first and dropping in pitch, gone by 0.9 s. From 0.9 s only grit and small stones settling on the ground and a faint hollow ring of the steel tube. Leave out the rocket flying away: that is a separate sound.

**`gun_rpg_far.wav`** · 3 s · 3 takes
> The same rocket launcher fired 60 to 100 metres away in a city street. A dull, heavy thump with no sharp crack, then the blast rolling between buildings and fading by 2.5 s. Darker and softer than the close version.

## RPG flight and blast

The rocket leaves the tube, lights its motor a tenth of a second later and flies up to about 190 metres a second.

**`rpg_flight.wav`** · 2.6 s · 3 takes
> Rocket motor lighting in the air and carrying the rocket away from the listener. At 0 s a sharp pop as the motor lights, then a tearing, crackling roar that gets quieter and lower as it speeds away. A slight fast flutter in it from the spinning fins. Fades to nothing by 2.6 s. No launch bang and no explosion.

**`rpg_blast_close.wav`** · 4 s · 4 takes
> Rocket warhead bursting on a concrete wall about 15 metres away. At 0 s an extremely sharp, hard crack with a deep punch under it, harder and drier than a hand grenade. By 0.4 s the low end rolls off. From 0.5 to 2.5 s masonry splinters, gravel and small metal pieces rain down. The last second is only fine grit.

**`rpg_blast_far.wav`** · 4 s · 3 takes
> The same rocket warhead bursting 80 metres or more away. A deep, round boom without a sharp top, one short slap back off nearby buildings, then a low rumble that fades by 4 s.

## RPG reload

One rocket in the tube, one spare on the back. Every part is a separate file.

**`reload_rpg_hand_leaves.wav`** · 0.5 s · 2 takes
> Gloved hand letting go of a launcher's wooden and steel front grip, sleeve and strap moving, the heavy tube shifting on the shoulder. Soft and close.

**`reload_rpg_pouch.wav`** · 0.7 s · 3 takes
> A long, heavy rocket pulled up out of a canvas back carrier. Stiff canvas scraping along a metal and cardboard tube, one strap buckle ticking.

**`reload_rpg_mag_align.wav`** · 0.5 s · 3 takes
> The metal tail of a rocket touching the mouth of a steel tube at 0 s with two light, hollow ticks, then sliding down into it for 0.45 s with a hollow metal scrape that rises in pitch. It ends without a stop: the clunk is the next sound.

**`reload_rpg_mag_in.wav`** · 0.7 s · 4 takes
> Rocket stopping hard at the bottom of a steel launch tube. A solid, deep, tubular clunk right at 0 s, a short hollow ring after it. No slide before it. This is the loudest part of the reload.

**`reload_rpg_mag_tap.wav`** · 0.4 s · 3 takes
> A small steel stud dropping into its notch as a rocket is turned in its tube. One firm, dry click at 0 s with a faint metal twist under it.

**`reload_rpg_action_home.wav`** · 0.4 s · 3 takes
> Stout steel hammer on the grip of a launcher locking back under the thumb. A heavy double click at 0 s, then the spring going quiet. Clear and mechanical.

**`reload_rpg_settle.wav`** · 0.6 s · 2 takes
> Heavy launcher brought back up on the shoulder. Wood and steel bumping padded cloth, a sling swivel ticking, both gloves taking hold.

## Buildings: chunks torn out

Each rocket tears a piece out of a building. These play on top of the blast.

**`building_chunk_close.wav`** · 3.2 s · 5 takes
> A piece of wall the size of a car torn out of a concrete and brick building close by, just after an explosion. Leave the explosion itself out. At 0 s a thick, splitting crunch. Between 0.35 and 1.8 s large slabs and blocks hit the street one after another, each with its own weight, some rolling. From 1.8 s bricks, gravel and dust trickle out of the hole. Vary the number and size of the falling blocks between the takes.

**`building_chunk_far.wav`** · 3 s · 3 takes
> The same piece of wall falling 50 metres or more away. Muffled heavy thuds on the street, no detail on top, short slap back off buildings, over by 2.5 s.

## Buildings: warning and collapse

A building cracks from about its tenth hit on, groans near the end, and comes down after 15 to 20.

**`building_crack.wav`** · 1.4 s · 5 takes
> Warning that a damaged building is getting weak. Three to five separate hard cracks running through a concrete frame, like thick stone snapping, then a little plaster and sand trickling down. No low rumble.

**`building_groan.wav`** · 2.6 s · 4 takes
> A tall damaged building just before it gives way. Long, deep groan of bending steel and grinding concrete that rises slightly in tension, a few loud snaps of reinforcing bars, dust and small stones falling. It ends tense, not resolved, because the collapse follows about 1.1 seconds after it starts: put the strongest moment at 1.0 s.

**`building_collapse_close.wav`** · 7.5 s · 3 takes
> A whole concrete building coming down close by. It starts at once with a deep crack as the ground floor gives way. From 0.2 to 3 s the floors fall on top of each other in a fast run of enormous low hits, closer and closer together, with roaring masonry, breaking glass and bending steel over them. The heaviest hit is at about 3 s. From 3 to 5.5 s a wall of dust and rubble rushes outward. The last 2 s are loose stones coming to rest. Enormous low end, but every hit must stay distinct.

**`building_collapse_far.wav`** · 7 s · 2 takes
> The same building collapse from 80 metres or more away. A long, low thunder that swells until about 3 s, a slap back off other buildings, then a slow fade. No bright detail.

**`building_settle.wav`** · 6 s · 3 takes
> The heap of rubble just after a building has fallen. Slabs shifting, bricks sliding and knocking, one sheet of metal rocking to rest, a long hiss of falling dust. Busy in the first 2 s, then thinner, nearly silent at 6 s.

## Extras

Make these last. They need connecting in the game first.

**`rpg_equip.wav`** · 1.1 s · 2 takes
> Launcher swung off the back and up on the shoulder. Sling and cloth, hollow steel tube, wooden guard slapped into the left glove.

**`rpg_stow.wav`** · 0.9 s · 2 takes
> Launcher taken off the shoulder and hung on the back. The equip movement in reverse, softer, ending with the sling pulling tight.

**`rpg_dry_fire.wav`** · 0.35 s · 2 takes
> Trigger of an empty rocket launcher. The stout hammer falls on nothing: one heavy, dead, metallic clack with a faint hollow ring in the tube.

**`rpg_flyby.wav`** · 1.3 s · 4 takes
> A rocket passing two metres from the listener's head. A fierce crackling roar that comes up fast, passes at 0.45 s with a sharp drop in pitch, and tears away. Mono, no explosion.

**`ammo_rocket_pickup.wav`** · 0.7 s · 3 takes
> Picking up a spare rocket and pushing it into a canvas back carrier. A dull metal knock, a canvas slide, one buckle.

**`building_glass_front.wav`** · 2.4 s · 3 takes
> The whole glass front of an office floor blown out. A wide burst of heavy panes at 0 s, then large sheets smashing on the street until 1.6 s and small pieces ringing after them.

**`building_wood_break.wav`** · 2.2 s · 3 takes
> A piece torn out of an old wooden house. Thick beams splitting, boards ripping off their nails, planks and roof sheets clattering down.

**`building_rebar_twang.wav`** · 1 s · 4 takes
> Steel reinforcing bars torn loose in broken concrete. One or two dull, thick metallic twangs with a short wobble, a few crumbs of concrete falling.
