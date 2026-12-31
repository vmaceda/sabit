# Announcer voices: prompt for Gemini with Voicebox MCP

Start Voicebox on the PC, then paste everything below the line into a new Antigravity conversation opened in the `sabit` folder.

---

Record 92 new lines for the announcer of SABIT, a first-person shooter set in the Philippines. You have the Voicebox MCP server and a terminal.

Read `blender-kit/handoff/voices/LINES.md` first: every line, when it plays, how to say it, and how long it may last. `lines.json` beside it is the same list with an `id` for each line.

## Rules

- Work on the branch `gemini/voices`, made from `origin/main`. Write only new `public/audio/announcer/*.ogg` files and `blender-kit/handoff/voices/takes.json`. Do not touch `manifest.json`, the game code or any recording that is already there: Claude connects the new files.
- It is an invented voice. Never clone a real person, a known announcer, a film or another game. The only clips you may use as a reference are the game's own recordings named below, which are synthetic.
- Say each line exactly as written. Do not add words, music, crowd, echo or radio noise. Keep `personality` off, or Voicebox rewrites the text.
- These lines are about a game. Loud, funny and cheeky is right. Cruel or hateful is not.

## The voice

An excited stadium commentator, a man in his forties, speaking English with a light Filipino accent. Bright chest voice, quick, a smile in it, big vowels on names, clear last consonants. He must cut through gunfire.

## Steps

**Stop after steps 1 and 2 and wait for my answer.**

### 1. Match the voice

1. Call `voicebox_health`. If a speech model is missing, tell me which one to download.
2. Join these into one clip of up to 30 s, with 0.3 s of silence between them, saved outside the repo: `announcer_match_start_1.ogg`, `announcer_match_start_3.ogg`, `announcer_first_blood_1.ogg`, `announcer_victory_1.ogg`, `announcer_stage_binondo_1.ogg`, `announcer_wave_clear_2.ogg`, all from `public/audio/announcer/`. Their words are in `src/audio/CommentatorSystem.ts`, under `LINES`: file 1 is the first line of its cue.
3. Call `voicebox_clone_voice` with the name `SABIT Announcer`, that file as `audio_path` and the exact words as `ref_text`.
4. Speak three test lines with `voicebox_speak`: `headshot_0`, `stage_mall_of_asia_0`, `defeat_2`. Try the engines that are ready and keep the one that sounds closest and most alive.
5. If no clone is good enough, call `voicebox_design_voice` with the description above instead, and say so. Then all 67 old lines would need this voice too, so ask me first.

Play me the three lines next to an old recording.

### 2. The stage names

Make the 24 lines of the group "Stage names", since they are the longest and the hardest. Three takes each. Choose the best by listening, or if you cannot hear, by `voicebox_transcribe` (all words right) and length, and say that you did not listen.

How to say the names: Intramuros *in-tra-MOO-ros*, Binondo *bee-NON-do*, Divisoria *dee-vee-SOR-ya*, Vigan *BEE-gan*, Abo *ah-BO*, Palawan *pa-LAH-wan*, Glorietta *glo-ree-ET-ta*, Ali Mall *AH-lee mall*, BGC as three letters. If the engine gets one wrong, change the spelling you send, not the list.

### 3. The rest

Make the groups "New calls" and "More takes", two takes each, and choose. If a line runs over its limit, take it again a little faster. Never speed up a recording.

### 4. The files

1. Write `blender-kit/handoff/voices/takes.json`: `{"headshot_0": "<generation_id of the chosen take>", ...}` for all 92. A path to a `.wav` file works too.
2. In `blender-kit/handoff/voices`, with Voicebox running:

```bash
uv run --no-project --with numpy --with soundfile --with pyloudnorm python voices.py fetch
```

This gets each take from Voicebox, cuts the silence, sets the loudness of the old recordings and writes the game's files. Do not level or filter them yourself.

```bash
uv run --no-project --with numpy --with soundfile --with pyloudnorm python voices.py check
```

### Before you say it is done

Show me the whole output of `check`: 92 passed. Transcribe every finished file and list each one whose words differ from the list. Tell me which takes you are least happy with. Then ask me before you push `gemini/voices`.
