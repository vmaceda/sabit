# Putting SABIT on itch.io

Everything for the store page is here. The game itself is `sabit-itch-v1.0.N.zip` on the newest [release](https://github.com/vmaceda/sabit/releases/latest). Every push to `main` makes a new one.

## First time

1. On itch.io, choose **Upload new project**.
2. **Title:** SABIT. **Short description:** Two zip-line hooks, bullet time and falling buildings in a shooter set across the Philippines.
3. **Classification:** Games. **Kind of project:** HTML.
4. **Pricing:** No payments, or donations. itch.io does not sell games that play in the browser.
5. **Uploads:** add the zip as it is, without unpacking it. Tick **This file will be played in the browser**.
6. **Embed options:** choose **Click to launch in fullscreen**, or embed at 1280 x 720 with the fullscreen button on. Tick **Mobile friendly**, orientation **Landscape**. Leave SharedArrayBuffer support off.
7. **Description:** paste `description.md`.
8. **Genre:** Shooter. **Tags:** fps, 3d, first-person, fast-paced, destruction, parkour, singleplayer, arena-shooter, philippines, gore.
9. **AI disclosure:** answer yes. Graphics, sound, text and code were made with AI tools.
10. **Cover image:** `cover.jpg`. **Screenshots:** the seven in `screenshots/`.
11. **Trailer:** itch.io takes a YouTube or Vimeo link.
12. Save as **Draft**, press **View page** and play a match. Then set it to **Public**.

## Updates

On the project's edit page, delete the old zip, upload the new one and tick **This file will be played in the browser** again.

## Making the zip by hand

```bash
npm ci
node tools/release/itch.mjs v1.0.0-test
```

It lands in `release/`. The script stops if itch.io would refuse the build: over 1,000 files, over 500 MB, or one file over 200 MB.
