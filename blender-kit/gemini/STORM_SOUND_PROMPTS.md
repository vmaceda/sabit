# Sounds and voices for the storm, the power cut and Demolition

5 sounds (18 files with all the takes) and 29 spoken lines. `storm_sounds.json` holds the sounds for batch work. Until they exist the game makes its own simple sounds and uses the browser's voice for these lines.

## Sounds: audio-studio

Attach `storm_sounds.json` and paste this:

> You are making sound effects for SABIT, a fast first-person shooter set in the Philippines. Use the connected audio-studio tools. Do not wait for my answer at any point: decide small things yourself and report at the end.
>
> Style for every sound: Realistic modern shooter sound design. Dry and close unless stated, no music, no voices, no reverb tail beyond what is described. 48 kHz, 24-bit WAV, mono for one-shots, stereo for loops. No silence before the sound starts. Peak at -3 dBFS. Do not use recordings of real people or songs.
>
> Read storm_sounds.json. Each entry has a file name, a length in seconds, a number of takes and a prompt. Work in this order: Power lines, Storm, Brownout. Make every take, keep the same character, vary the detail slightly, and add _1, _2 and so on to the file name, for example power_cut_1.wav. Times inside a prompt are fixed.
>
> Check each file: it starts within 5 ms, does not clip, holds no voice or music, and has the right length to within 10 percent. If one fails, make it again, at most three times, then go on and note it.
>
> Keep the WAV files in a folder called storm_sounds_wav. Also save each as OGG Vorbis, quality 6, in public/audio/sfx in the SABIT project folder, and add it to public/audio/sfx/manifest.json: the key is the file name without the take number, the value is the list of its OGG files, like the entries already there. Do not change any entry or file that is already there. If you can use git, commit only the new OGG files and the manifest to a new branch called gemini/storm-sounds and push that branch. Do not push to main.
>
> At the end, list every file you made, every one that failed, and where you saved them.

### `power_line_snap` (1.4 s, 3 takes)

A live overhead street power cable tearing apart, heard from about 10 m. At 0 s one violent electric crack with a hard blue-white snap to it. At once the cable whips through the air, a fast falling whoosh with a thin metallic twang, gone by 0.5 s. Until the end the loose end spits short, irregular, dry electric bursts.

### `power_line_spark` (0.6 s, 5 takes)

One short burst from the loose end of a live power cable touching wet concrete: two to four sharp, dry electric crackles with a buzzing 60 Hz edge, then nothing. No explosion.

### `step_water` (0.5 s, 6 takes)

One step of a boot wading through knee-deep flood water in a street: the leg pushes in with a heavy, dull slosh, then a short trickle off the trousers. Close, dry, no voice.

### `power_cut` (1.8 s, 2 takes)

The electricity of a whole street failing. At 0 s a heavy relay clunk from a transformer. The hum of lamps, signs and fans sags in pitch and stops within 1.2 s, like many small motors running down. The rest is nearly silent.

### `power_back` (1.6 s, 2 takes)

The electricity of a whole street coming back. At 0 s a heavy switch clunk, then the hum of a transformer jumps in, lamps tick and flicker on one after the other, and it settles into a soft steady hum that fades out by the end.

## Voices: Voicebox

Attach this file and paste this:

> Record the 29 lines in the table "Lines" of STORM_SOUND_PROMPTS.md for SABIT with the Voicebox MCP server. Follow the rules and the voice in blender-kit/handoff/prompts/announcer_voices.md. For the `announcer_` files use the voice `SABIT Announcer`, or make it first with step 1 of that file. For the `taunt_enemy_` files use an invented fighter: rough, fast, light Filipino accent, clearly a different person from the announcer. Never clone a real person. Two takes each, choose the better one, say every line exactly as written, at most 3.5 seconds. Save them as OGG at 48 kHz mono under the names in the table: `announcer_` files in public/audio/announcer, `taunt_enemy_` files in public/audio/taunts. Do not change any manifest or any file that is already there. Commit only the new files to a new branch called gemini/storm-voices and push that branch.

### Lines

| File | When it plays | Line | How to say it |
| --- | --- | --- | --- |
| `announcer_typhoon_1.ogg` | The storm starts | Typhoon coming in! Hold on to something! | Shouted against the wind, thrilled |
| `announcer_typhoon_2.ogg` | The storm starts | Signal number three! Nobody is going home! | Shouted against the wind, thrilled |
| `announcer_typhoon_3.ogg` | The storm starts | Here comes the storm! Keep your hooks dry! | Shouted against the wind, thrilled |
| `announcer_flood_1.ogg` | The streets fill with water | The streets are flooding! Get up high! | Quick, half laughing |
| `announcer_flood_2.ogg` | The streets fill with water | Water is rising! Hope you brought slippers! | Quick, half laughing |
| `announcer_brownout_1.ogg` | The power fails | Brownout! Who forgot to pay the bill? | Surprised, then amused |
| `announcer_brownout_2.ogg` | The power fails | Lights out! Watch for the muzzle flash! | Surprised, then amused |
| `announcer_brownout_3.ogg` | The power fails | And there goes the power! Mind your step! | Surprised, then amused |
| `announcer_power_back_1.ogg` | The lights return | And we have power! Everybody cheers! | Bright and relieved |
| `announcer_power_back_2.ogg` | The lights return | Lights are back! Now they can see you! | Bright and relieved |
| `announcer_storm_over_1.ogg` | The storm ends | The storm is moving on. You are not! | Calmer, then a sting in the tail |
| `announcer_storm_over_2.ogg` | The storm ends | Skies are clearing. Back to the bullets! | Calmer, then a sting in the tail |
| `announcer_demo_attack_1.ogg` | Your team attacks the building | Bring that building down! Rockets, everybody! | A foreman giving orders to a stadium |
| `announcer_demo_attack_2.ogg` | Your team attacks the building | See that building? I do not want to see that building! | A foreman giving orders to a stadium |
| `announcer_demo_defend_1.ogg` | Your team protects it | Your turn to protect it! Not one brick! | Urgent, proud |
| `announcer_demo_defend_2.ogg` | Your team protects it | They want it flat. You want it standing. Go! | Urgent, proud |
| `announcer_demo_half_1.ogg` | Half the damage is done | Half of it is gone! Keep hitting it! | Rising, tense |
| `announcer_demo_half_2.ogg` | Half the damage is done | It is leaning! Can it take much more? | Rising, tense |
| `announcer_demo_felled_1.ogg` | The building falls | Timber! Down it goes! | Full roar |
| `announcer_demo_felled_2.ogg` | The building falls | That building has left the conversation! | Full roar |
| `announcer_demo_held_1.ogg` | Time runs out and it stands | It still stands! What a defence! | Triumphant |
| `announcer_demo_held_2.ogg` | Time runs out and it stands | Time! And the roof is still on! | Triumphant |
| `taunt_enemy_rocket_1.ogg` | An enemy shoulders a launcher | RPG! Fire in the hole! | Fighter shouting to his own side |
| `taunt_enemy_rocket_2.ogg` | An enemy shoulders a launcher | Rocket coming up! Clear out! | Fighter shouting to his own side |
| `taunt_enemy_rocket_3.ogg` | An enemy shoulders a launcher | I have a clean shot! Launching! | Fighter shouting to his own side |
| `taunt_enemy_rocket_4.ogg` | An enemy shoulders a launcher | Eat this one! | Fighter shouting to his own side |
| `taunt_enemy_flee_1.ogg` | A building is about to fall | It is coming down! Run! | Fighter in real alarm |
| `taunt_enemy_flee_2.ogg` | A building is about to fall | Out! Get out from under it! | Fighter in real alarm |
| `taunt_enemy_flee_3.ogg` | A building is about to fall | The building! Move, move! | Fighter in real alarm |

When the branches are pushed, tell Claude: it checks the files and connects them to the game.
