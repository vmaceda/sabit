# The missing audio: prompt for Gemini with Voicebox and audio-studio

33 spoken lines and 40 sounds (116 files) that SABIT still lacks. The game already knows all of them: each one plays as soon as its file is in and the branch is merged. Until then the game keeps quiet or makes its own simple sound.

## Before you start

1. Open Voicebox on the PC. Check that Antigravity lists both servers, `voicebox` and `audio-studio`. If only one is there, Gemini does that half.
2. In the `sabit` folder, get the newest files:

```bash
git pull
```

```bash
git sparse-checkout add public/audio src/audio blender-kit/handoff
```

If the second command says this is not a sparse checkout, you have every file already: go on.

3. Start a new Antigravity conversation in the `sabit` folder and paste everything below the line.

---

Make the missing audio for SABIT, a first-person shooter set in the Philippines: 33 spoken lines with the Voicebox MCP server and 40 sounds with the audio-studio MCP server. You also have a terminal. I am away from the computer, so do not wait for my answer at any point: decide small things yourself and report at the end.

Read `blender-kit/handoff/missing_audio/LISTS.md` first. `voices.json` and `sounds.json` beside it are the same lists for scripts. Everything happens in that folder.

## Rules

- Work on the branch `gemini/missing-audio`, made from `origin/main`. Change only `blender-kit/handoff/missing_audio/takes.json` and what `finish.py make` writes in `public/audio/`. Do not edit a manifest by hand, do not rename a file, do not touch the game code. Do not commit the `wav` folder.
- **Never clone or imitate a real person, a known voice actor, or a character from a film, a series or another game.** No politicians, no celebrities, no film villains, not even as a joke, and no voice profile made from such a recording. An earlier batch of enemy taunts could not be used because of this. Every voice here is invented.
- Do not use recordings, samples or music that belong to somebody else.
- Say each line exactly as written. Add no words, music, crowd, echo or radio noise. Keep `personality` off, or Voicebox rewrites the text.
- If one of the two servers is missing, do the other half completely and say so.

## Part 1: spoken lines (Voicebox)

Call `voicebox_health` first. If a speech model is missing, download it if you can.

| Voice in the list | Which voice to use |
| --- | --- |
| `stadium` | The profile `SABIT Announcer` that made the last announcer lines. If it is gone, make it again with step 1 of `blender-kit/handoff/prompts/announcer_voices.md`: its reference is the game's own artificial recordings. An excited stadium commentator in his forties, light Filipino accent, bright, quick, a smile in it. |
| `titan` | The profile `SABIT Titan`. If it is gone, design it with `voicebox_design_voice`: "A huge, ancient fighting-pit master. Very deep, slow chest voice, gravel at the edges, every consonant like a door closing. No accent from anywhere real. Never shouts." |
| `siren` | The profile `SABIT Siren`. If it is gone, design it: "The machine that runs the arena, and enjoys it. A cold, low, precise woman, perfectly even, with a smile you only hear on the last word. No accent from anywhere real. Never shouts." |
| `enemy A` | Design a new one, `SABIT Enemy A`: "A street fighter in his thirties, hoarse and fast, light Filipino accent, out of breath, shouting over gunfire." |
| `enemy B` | Design a new one, `SABIT Enemy B`: "A heavy, slower fighter in his forties, dark rough voice, light Filipino accent, mocking, shouting through a helmet." |

1. Record every line **dry**: no echo, no reverb, no effects. `finish.py` adds the deep layers and the hall of Titan and Siren, and the game adds the radio sound to the enemies.
2. Two takes of each line, three for the lines marked AGAIN. Choose by listening. If you cannot hear, choose by `voicebox_transcribe` (every word right) and length, and say that you did not listen.
3. Lines marked AGAIN replace recordings in which a word was hard to understand. Every sound of the word must be clear: "Slaughter", "Pathetic", "The wall holds", "Victory".
4. Ali Mall is said *AH-lee mall*. If the engine gets a word wrong, change the spelling you send, not the list.
5. If a line is over its limit, take it again a little faster. Never speed up a recording.
6. Write the chosen takes into `blender-kit/handoff/missing_audio/takes.json`, with the ids of the list: `{"stadium/sharks_0": "<generation id, or path to a .wav>", ...}`. Save it after every ten lines.

## Part 2: sounds (audio-studio)

1. Work through `sounds.json` from the top. Send the `style` at the head of the file together with each `prompt`. `seconds` is the length, `takes` the number of versions: the same character, with small differences.
2. Save each take as a WAV in `blender-kit/handoff/missing_audio/wav/`, named `<key>_<number>.wav`, counting from 1: `tank_leak_1.wav`, `tank_leak_2.wav`. Create the folder. No other names, or the script does not find them.
3. Times inside a prompt are fixed. One-shots start at once, with no silence in front.
4. Sounds marked as a loop run without end in the game. Make them even from start to finish, with no fade in, no fade out and no single event that stands out. If the tool cannot make 30 seconds, make the longest it can, at least 24 seconds, without repeating a shorter piece. The script joins the ends.
5. Animals: the real call of the real animal. No cartoon, no film monster. Sharks have no voice.
6. Listen to each file, or if you cannot, look at its waveform: one clear event, no voices, no music, no clipping. Make a bad one again, at most three times, then note it and go on.

If you are short of credits, do the groups in this order: Aquarium, Bullets and steps, Places, Zoo, Fire and blood, Loot.

## Part 3: finish and check

In `blender-kit/handoff/missing_audio`, with Voicebox running:

```bash
uv run --no-project --with numpy --with soundfile --with pyloudnorm python finish.py make
```

It cuts silence, sets the loudness, writes the OGG files under the right names and adds them to the game's lists. Do not level, filter or convert anything yourself. You can run it again at any time. Then:

```bash
uv run --no-project --with numpy --with soundfile --with pyloudnorm python finish.py check
```

Every line should say PASS. Make whatever fails again, at most three times each. Commit and push `gemini/missing-audio` after Part 1 and again after Part 2, so that nothing is lost. Do not push to `main`.

## Report

Show the whole output of the check. Then tell me: every line or sound that is missing or failed, every line whose transcription differs from the list, the three takes you are least happy with, which voice profiles you used and whether you made them new, and whether you listened or only measured.

## If it stops early

> Continue with the missing audio for SABIT: read `blender-kit/handoff/missing_audio/PROMPT.md` again, run `finish.py check` and go on with the first line that says FAIL. Same rules, and do not wait for my answer.
