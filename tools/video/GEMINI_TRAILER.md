# Task: film and edit the 5-minute SABIT trailer on this PC

You are on Windows, in the `sabit` repo. Everything needed is in `tools/video`. The scenes, the cut, the titles and the sound mix are already written. Your job is to run them at high quality, look at every clip, fix what is weak, and hand over the finished video. Do not ask questions; make the best choice and keep going.

Use PowerShell. Read `tools/video/README.md` first.

## 1. Get ready

```powershell
git pull
npm install
npm install -g playwright
npx playwright install chromium
python -m pip install numpy scipy soundfile pyloudnorm
ffmpeg -version
```

If ffmpeg is missing: `winget install Gyan.FFmpeg`, then open a new terminal.
Keep 60 GB of disk space free. Plug the PC in and turn sleep off.

## 2. Settings, in every new terminal

```powershell
$env:NODE_PATH = (npm root -g)
$env:GPU = "1"
$env:QUALITY = "ultra"
$env:W = "3840"; $env:H = "2160"; $env:FPS = "60"
$env:OUT = "$PWD\tools\video\out4k"
```

## 3. Test one scene first

```powershell
node tools/video/film_all.cjs 1 r1
```

- The line must say `ok`, and `DRAWN BY` must name the real graphics card. If it says SwiftShader, Basic Render or an integrated chip, set Chromium to "High performance" in Windows graphics settings and try again.
- Open `tools/video/out4k/r1.mp4`. It must be sharp, 3840x2160, with a moving weapon.
- Note the seconds it took. `r1` is 2.6 of about 325 seconds of film, so multiply by 125 for the total. If that is over 12 hours, use 2560x1440, then 1920x1080, then 30 fps. Use a new `OUT` folder when you change size or frame rate, and keep W, H and FPS the same for filming, titles and editing.

Browser windows will open and close. Leave them alone, do not minimise them.

## 4. Film everything

```powershell
node tools/video/film_all.cjs 2
```

The number is how many scenes run at once; use 1 if the card runs out of memory. It skips scenes already filmed, so run the same command again after a stop or a failure until it says ALL FILMED. To film scenes again, name them: `node tools/video/film_all.cjs 1 tower sharks`.

Do not change or pull files in `src` while it films: the game would reload in the middle of a scene.

## 5. Look at every clip

Make a contact sheet of each (one picture a second) and look at it:

```powershell
New-Item -ItemType Directory -Force "$env:OUT\look" | Out-Null
Get-ChildItem "$env:OUT\*.mp4" | ForEach-Object { ffmpeg -y -v error -i $_.FullName -vf "fps=1,scale=480:-1,tile=4x4" -frames:v 1 "$env:OUT\look\$($_.BaseName).jpg" }
```

A computer with another frame rate plays the scenes a little differently, so check what happens in them:

| Scene | Must show |
|---|---|
| dawn | the fighter on a high platform, turning camera, then the jump |
| ak2, volk, kestrel, swing, focus, stormRun, dark | enemies hit, no long stare at a wall |
| summit, summit2, final | the scope and a kill; `final` ends in the slow-motion kill cam and VICTORY |
| tower, towerOut | the tower coming down |
| burst, sharks | the tank bursts, water floods in, sharks attack |
| frag | one large explosion among the enemies |
| drone_* | a clear flight down the street, not through a wall |

If one fails, change its `seed` in `tools/video/trailer.cjs` and film it again. Preview quickly with:

```powershell
$env:SCENES = "$PWD\tools\video\trailer.cjs"
node tools/video/film.cjs tower prev 0 10
```

Previews are saved as `pv_<scene>_*.jpg` in the OUT folder. The game must be running for this: `npx vite --port 5173 --strictPort` in another terminal. If the good moment comes earlier or later than before, move the clip's start time in `tools/video/trailer.json` (second value, in seconds of the clip).

## 6. Edit

```powershell
node tools/video/trailer_titles.cjs
python tools/video/trailer_edit.py draft
```

Watch `draft.mp4` from start to end. Any line starting with SHORT means a clip ends too early: film that scene longer (its last number in `tools/video/trailer_shots.txt`) or start it earlier.
These moments must land together with the music: the jump at 0:11, the explosion at 1:41, the tank at 2:26, the fast finale at 4:15, the last hit at 4:55. Then make the real one:

```powershell
$env:CRF = "18"
python tools/video/trailer_edit.py
```

Result: `sabit_trailer.mp4` in the OUT folder, plus separate music, game and effects sound in `stem_*.flac`.

## 7. Check before you hand it over

- Watch all of it at full size, once muted and once with sound.
- `ffmpeg -i sabit_trailer.mp4 -vf "blackdetect=d=0.5,freezedetect=d=1" -af ebur128=peak=true -f null -` : black only at the start, before the blackout fight and at the very end; loudness about -14 LUFS; true peak below -1 dBTP.
- No cut-off titles, floating objects, stuck movement or repeated shots next to each other.
- No web address and no "play free" line anywhere.

## Rules

- Change only files in `tools/video`. Do not change the game.
- No stock footage, downloaded models, real brands, real people or cloned voices.
- Do not commit the videos: `out4k` can be many gigabytes. Commit only fixes to the scenes and the cut, after `git pull`.

## Then report

The path and size of the video, its resolution and frame rate, the card that drew it, the scenes you filmed again and why, the loudness and peak you measured, and anything unfinished. Say so plainly if something failed.
