# Gemini prompts for the SABIT kit

Two separate jobs, two kinds of Gemini:

- **Part A, Gemini image generation** (the Gemini app or API): attach the listed images, paste the prompt.
- **Part B, Gemini connected to Blender through MCP**: it runs code in Blender using the files in this kit.

Keep the kit's own maps for shading. Images that Gemini redraws are good for concepts and base colour, but they will not line up pixel for pixel with a height or normal map.

## Part A: image prompts

### A1. Photoreal character sheet
Attach `characters/enforcer_sheet.jpg` and `depth/enforcer_turnaround_depth.jpg`. Ask for 16:9 at 4K. Repeat with `marksman` and `raider`.

> Image 1 is an orthographic character sheet for the Enforcer. Image 2 is the depth map of the same four views. Redraw the sheet as a photograph of a real costume built for a film. Keep every silhouette, proportion, panel line, pouch and strap exactly where image 1 has it, and use image 2 to judge form. Keep the order front, three-quarter, side, back, with feet on one baseline and no perspective. Materials: cast composite plate with burnt orange paint chipped to dark metal on the edges; a charcoal ripstop undersuit with real tension folds at the knees and elbows; grained rubber respirator and gloves; amber light behind a glossy visor. Dust gathers at the boots and rain has left thin vertical streaks. Soft overcast studio light, plain light grey background, no added gear, no logos.

### A2. Consistent new pose
Attach `characters/raider_front.png`, `raider_side.png`, `raider_back.png` and `characters/fighters_in_scene.jpg`.

> The first three images are the same character, the Raider: front, side and back. Image 4 shows the location and light. Show the Raider dropping from an LRT viaduct in Metro Manila with both turbines lit, one knee drawn up, one hand reaching for a cable. Armour, colours and proportions must match the first three images. Low golden sun from behind, humid haze that gets paler with distance, wet asphalt below. 35 mm lens, eye level with the character, slight motion blur on the background only.

### A3. New seamless texture from one of these sets
Attach `textures/boards/viaduct_concrete_board.jpg` and `textures/viaduct_concrete/viaduct_concrete_basecolor.jpg`. Ask for 1:1.

> Make a seamless square base colour texture of a Manila LRT pier, seen straight on, covering 2 by 2 metres. Match the scale and palette of image 2. Rain has eroded branching channels down the face; the binder has washed out so the aggregate shows; soot follows the channels; two patches have spalled down to rusted rebar. Flat, even light with no cast shadows, no highlights and no vignette. The left edge must continue on the right edge and the top on the bottom.

Then ask for the height map as its own image:

> Convert that texture to a greyscale height map with identical framing. White is the outer face, mid grey is worn cement, black is the deepest crack. Follow relief only: stains, soot and rust must not change the height.

### A4. Extend a parallax plate
Attach `parallax/composite.jpg` and one plate, such as `parallax/03_junction.png`.

> Image 1 is the finished view. Image 2 is one layer of it on a transparent background. Redraw only that layer with more detail: laundry, air-conditioner boxes, tangled cables, hand-painted signs. Keep the horizon, camera height, scale and outline of image 2. Put it on a flat pure magenta background with clean edges and no shadow on the background.

Key out the magenta, save it as a PNG with alpha under the same file name, and the Blender rig will pick it up.

### A5. Paint-over that respects depth
Attach `characters/fighters_in_scene.jpg` and `depth/fighters_in_scene_depth.jpg`.

> Image 2 is the depth map of image 1; white is near. Turn image 1 into a photograph taken ten minutes after heavy rain. Keep the camera, layout and characters. Use the depth map for atmosphere: air is clear where it is white and thickens to warm haze where it is dark, scattering most strongly towards the sun. Add standing water on the road with small wind ripples and broken reflections of the signs.

### A6. Photoreal weapon sheet
Attach `weapons/ar15_sheet.jpg` and `depth/ar15_views_depth.jpg`. Ask for 16:9 at 4K. Repeat with `volk`, `summit` and `kestrel`.

> Image 1 is an orthographic sheet for a fictional game prop rifle. Image 2 is the depth map of its right, left and top views. Redraw the sheet as studio photographs of a hero film prop. Keep every silhouette, slot, rail tooth, screw and proportion exactly where image 1 has it. Finishes: bead-blasted black anodising rubbed to bare alloy on the edges; bronze anodised handguard; laser-stippled polymer with dust between the dots; brushed steel with fine directional scratches. Grime sits in the recesses only. Large softbox above, one narrow rim light, plain light grey background. No brand names, no serial numbers, no added parts.

### A7. Weapon in a fighter's hands
Attach `weapons/volk_right.png`, `weapons/volk_hero.png`, `characters/raider_front.png` and `characters/raider_side.png`.

> Images 1 and 2 are the Volk, a prop submachine gun with a tan shell and a round drum magazine. Images 3 and 4 are the Raider. Show the Raider crouched on an LRT viaduct ledge holding the Volk in both hands, trigger finger along the frame. Match the gun and the armour exactly. The gun is 49 cm long and the Raider is 1.83 m tall, so keep that scale. Low golden sun through humid haze, wet concrete, 50 mm lens.

### A8. New skin for a gun
Attach `weapons/kestrel_right.png` and `textures/boards/weapon_cerakote_board.jpg`.

> Repaint the pistol in image 1 with the finish in image 2, on the slide only. Keep the shape, camera and lighting unchanged. Chips cluster on the slide's front edges and around the ports. Add thin hand-painted jeepney pinstripes in red and yellow along the slide, worn through in places.

## Part B: Gemini with Blender MCP

### Set-up
1. Install uv, then install the Blender add-on with `uvx mcp-for-blender setup`. The project used to be called `blender-mcp`; that older command still works.
2. For Gemini CLI, add this to `~/.gemini/settings.json`:

```json
{ "mcpServers": { "blender": { "command": "uvx", "args": ["mcp-for-blender"] } } }
```

3. Open Blender 4.5 or newer, restart Gemini CLI and check it with `/mcp list`.
4. If you have switched on `BLENDER_MCP_SAFE_MODE`, it may block the kit from reading its files. In that case run the B1 code once yourself in Blender's Scripting tab.

Replace `/PATH/TO/sabit/blender-kit` in every prompt. On Windows write it with forward slashes.

### B1. Load the kit
> Use execute_blender_code to run this, then tell me the list it returns:
>
> ```python
> import sys
> sys.path.append(r"/PATH/TO/sabit/blender-kit/blender")
> import sabit_kit as sk, sabit_fighters as sf, sabit_weapons as sw
> print(sk.sets())
> ```

### B2. Dress a scene
> With sabit_kit loaded as sk: list the mesh objects in my scene. Put `sk.apply(obj, "viaduct_concrete", coords="BOX", relief="bump")` on walls and columns, `"rain_asphalt"` on the ground and `"rusted_yero"` on roofs. Then run `sk.atmosphere(sun_elevation=9, sun_rotation=205, fog=0.008, extent=300)` and `sk.cycles(128)`. Show me the viewport before changing anything else.

### B3. Moving flood water
> Run `sk.flood(size=40, z=0.15, amplitude=0.035, wavelength=2.6, steepness=0.8)`. It animates from the scene clock, so do not add keyframes. If crests look pinched, lower steepness. If the water looks like open sea, halve amplitude and wavelength together.

### B4. Real displacement from a height map
> Add a 2 m grid with 500 by 500 cuts and run `sk.apply(obj, "eroded_mud", relief="displace")`. The height map is already scaled in metres, so leave Scale and Midlevel alone. Render in Cycles.

### B5. Parallax backdrop
> Run `cam, cards = sk.parallax_plates()`. Animate only the camera: move it 1.2 m sideways along its local X over 120 frames with easing. Do not move or rescale the cards. Set the view transform to Standard so the plates keep their colours.

### B6. Fighters
> Append the collection "Enforcer" from /PATH/TO/sabit/blender-kit/blender/sabit_fighters.blend. Leave its materials as they are, because they use object coordinates and need no UVs. Place its parent empty at the origin and frame it with an 85 mm camera at chest height.

### B7. Weapons
> Run `gun = sw.load("ar15")`. Leave its finishes as they are. Rotate the returned root empty so the gun lies on its left side, rest it on the ground, and frame it with a 100 mm camera. Moving parts are in `sw.parts(gun)`.

### B8. Reload animation
> With the gun from B7 upright at chest height, run `cam = sw.first_person_camera(gun)` and then `end = sw.reload(gun, empty=True)`. That keyframes the whole reload at the scene's frame rate: both hands, the magazine, the slide or bolt, powder smoke, sparks and the empty magazine falling. Do not move the gun afterwards. Turn on motion blur, set the end frame to `end + 10` and play it once.
>
> Each hand is an armature with a bone per finger joint, so you can adjust a pose afterwards. `sw.add_hands(gun)` on its own adds the hands holding the gun, for a still.
>
> Use `empty=False` for the quicker version that keeps the magazine. Pass `floor=0.0` if the ground is at Z = 0.

### B9. Weapon finish on my own model
> Give the selected object `sw.finish("anodized")`. Other finishes are gunmetal, black, bronze, steel, brass, knurl, polymer, tan and accent. They expect real-world scale, so apply the object's scale first. For a tiling texture instead, use `sk.apply(obj, "weapon_steel", coords="BOX", relief="bump")`.

### B10. Model something new from a Gemini image
> I am attaching a front and a side view of one character at the same scale. Add each as an image empty: front facing -Y, side facing +X, 1.83 m tall, feet at Z = 0. Block out the armour as separate closed meshes, one per plate, then give them `sf.armor("#c4491d")` and the cloth `sf.fabric("#3a3f3a")`. Work in stages and show me the viewport after each one.
