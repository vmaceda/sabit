# Arena announcers: prompt for Gemini with Voicebox MCP

Two extra announcers for SABIT in the spirit of the old arena shooters: few words, a giant voice, a big hall. **Titan** is a deep pit master, **Siren** is the cold machine that runs the arena. Each says the same 116 short lines. The game shows a choice "Announcer voice" in the settings as soon as one of them has recordings. Until then nothing changes.

Start Voicebox on the PC, pull the latest `main`, then paste everything below the line into a new Antigravity conversation opened in the `sabit` folder.

---

Record two new announcers for SABIT, a first-person shooter set in the Philippines: 116 short lines in two voices. You have the Voicebox MCP server and a terminal. I am away from the computer, so do not wait for my answer at any point: decide small things yourself and report at the end.

Read `blender-kit/handoff/voices/arena/LINES.md` first: every line, when it plays, how to say it, and how long the words may last. `lines.json` beside it is the same list with an `id` for each line.

## Rules

- Work on the branch `gemini/arena-voices`, made from `origin/main`. Write only files in `public/audio/announcer/titan/`, `public/audio/announcer/siren/` and `blender-kit/handoff/voices/arena/takes_titan.json` and `takes_siren.json`. Touch nothing else.
- Both voices are invented. Never clone or imitate a real person, a known voice actor, or the announcer of Unreal Tournament or any other game or film. Use `voicebox_design_voice` with the descriptions below, not a recording.
- Say each line exactly as written. A full stop is a real pause. Do not add words, music or crowd. Keep `personality` off, or Voicebox rewrites the text.
- Record the voices **dry**: no echo, no reverb, no effects. The script adds the deep layers and the hall, the same for every line.

## The voices

- **Titan**: A huge, ancient fighting-pit master. Very deep, slow chest voice, gravel at the edges, every consonant like a door closing. No accent from anywhere real. Never shouts: he is louder than you by being lower.
- **Siren**: The machine that runs the arena, and enjoys it. A cold, low, precise woman, perfectly even, with a smile you only hear on the last word. No accent from anywhere real. Never shouts.

## Steps

### 1. Design the voices

1. Call `voicebox_health`. If a speech model is missing, download it if you can, otherwise stop and tell me which one.
2. For each voice call `voicebox_design_voice` with its description, as `SABIT Titan` and `SABIT Siren`. Make three versions of each. Let each say `double_0`, `multi_0`, `stage_binondo_0` and `victory_0`.
3. Keep the version that is deepest and clearest and sounds the same in all four lines. If you cannot hear, choose by `voicebox_transcribe` (all words right) and by the lowest steady pitch, and say that you did not listen.

### 2. Titan

Work through `lines.json` from the top. Two takes of each line with `voicebox_speak`, three for the groups "Kills" and "Stages". Keep the better one. Write its generation id, or the path to its `.wav`, into `takes_titan.json` as `{"firstBlood_0": "...", ...}`. Save that file after every ten lines, so nothing is lost if you are cut off.

How to say the names: Intramuros *in-tra-MOO-ros*, Binondo *bee-NON-do*, Divisoria *dee-vee-SOR-ya*, Vigan *BEE-gan*, Abo *ah-BO*, Palawan *pa-LAH-wan*, Glorietta *glo-ree-ET-ta*, Ali Mall *AH-lee mall*, B. G. C. as three letters. If the engine gets one wrong, change the spelling you send, not the list.

If a line runs over its limit, take it again a little faster. Never speed up a recording. Then, in `blender-kit/handoff/voices/arena`, with Voicebox running:

```bash
uv run --no-project --with numpy --with soundfile --with pyloudnorm python arena.py make titan
```

```bash
uv run --no-project --with numpy --with soundfile --with pyloudnorm python arena.py check titan
```

Do not level or filter anything yourself. Take every line that fails again, at most three times. Commit and push `gemini/arena-voices` when Titan is done.

### 3. Siren

The same with `SABIT Siren`, `takes_siren.json`, `make siren` and `check siren`. Commit and push again.

### 4. Before you say it is done

Show the whole output of both checks: 116 passed each. Transcribe every dry take and list each one whose words differ from the list. Tell me which takes you are least happy with, and whether you listened or only measured. Do not push to `main`.

## If it stops early

> Continue with the first line in `lines.json` that has no entry in `takes_titan.json`, then `takes_siren.json`. Same rules, and do not wait for my answer.
