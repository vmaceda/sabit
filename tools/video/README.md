# Filming the game

Records the real game frame by frame on its own clock, so the picture never stutters and the sound stays in step, however slow the computer is.

- `film.cjs` films a scene, `core.js` is the clock and the offline sound, `pilot.js` plays through the game's keys and mouse.
- `scenes.cjs` holds the scenes: stage, seeds, what is set up (`setup`, `stageNow`) and what happens each frame (`step`).
- `titles.cjs` draws the captions, `cut.json` is the cut, `edit.py` puts it together.

## Use

Needs Node with Playwright and its Chromium, ffmpeg, and Python with numpy, scipy, soundfile and pyloudnorm. Start the game with `npx vite --port 5173 --strictPort`, then:

```
node tools/video/film.cjs focus dry 0 7        # no pictures: speed, position and kills each second
node tools/video/film.cjs focus prev 0 7       # a picture every 15 frames
node tools/video/film.cjs focus rec 0 6.9      # out/focus.mp4 and out/focus.wav
node tools/video/titles.cjs
python tools/video/edit.py                     # out/sabit_gameplay.mp4
```

`HOOK=0 node film.cjs sharks rec 1.2 7.9` is how the shark scene of the gameplay video was filmed; `swing2` was filmed with the tag `b`.

Size, speed and quality: `W=3840 H=2160 FPS=60 QUALITY=ultra`. `GPU=1` uses the graphics card and opens a browser window; without it the processor draws.

A free camera: set `window.CAM=(t,dt,camera)=>{ camera.position.set(...); camera.lookAt(...); return 35 }` in a scene. It returns the field of view, and hides the weapon; hide the HUD with the scene's `css`.

Two runs with the same seed can differ a little. Look at every clip before using it.

## The long trailer

`trailer.cjs` holds its scenes, `hero.js` the outside view of the player, the cameras and slow motion (`window.RATE=t=>0.2` slows the game while the camera keeps its speed), `trailer_shots.txt` what to film (scene, from, to), `trailer.json` the cut in bars of the music.

```
W=1920 H=1080 node tools/video/film_all.cjs 2     # two at a time; films what is missing, name scenes to film them again
W=1920 node tools/video/trailer_titles.cjs
python tools/video/trailer_edit.py draft      # out/draft.mp4, small and quick
python tools/video/trailer_edit.py            # out/sabit_trailer.mp4
```

Film and edit with the same `W`, `H` and `FPS`. To get them wrong is the usual reason for a clip that is too short.
