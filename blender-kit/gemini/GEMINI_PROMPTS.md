# Gemini prompts for the SABIT kit

> **Still rendering:** the vehicle and train explosion sheets, their later stages, the "in scene" pictures of the hook and both explosions with their depth maps, parts of the vehicle blast parallax set, and the `rope_kernmantle` board. Prompts that name one of those files will work once it has been added.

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

### A9. Photoreal grappling hook and launcher
Attach `gear/hook_sheet.jpg` and `depth/hook_views_depth.jpg`. Ask for 16:9 at 4K. Repeat with `gear/launcher_sheet.jpg` and `depth/launcher_views_depth.jpg`.

> Image 1 is an orthographic sheet for a fictional grappling hook, a film prop. Image 2 is the depth map of its side, front and top views. Redraw the sheet as studio photographs of the real prop. Keep every silhouette, claw curve, barb and proportion exactly where image 1 has it. Materials: drop-forged steel with dark mill scale, rubbed bright on edges and claw tips; rust that follows thin branching channels, not round blotches; a knurled black collar; galvanised wire rope with grease between the strands; one burnt orange band. Large softbox above, one narrow rim light, plain light grey background. No logos, no added parts.

### A10. Hook in action
Attach `gear/hook_in_scene.jpg`, `depth/hook_in_scene_depth.jpg` and `gear/hook_hero.png`.

> Image 1 is the shot, image 2 is its depth map with white near, and image 3 is the hook up close. Turn image 1 into a macro film still taken the instant the hook bites. Keep the camera and layout. Concrete dust and small chips fly from the claw tips, and the taut cable throws off a fine mist of rainwater as it snaps straight. Sharp focus on the claws; the city behind falls into warm, humid haze that gets paler with distance.

### A11. Rope and cable textures
Attach `textures/boards/rope_kernmantle_board.jpg` and `gear/ropes_sheet.jpg`. Ask for 1:1. Repeat with `steel_cable`.

> Make a seamless square base colour texture of the climbing rope sheath in image 1, covering 4 by 4 cm. Keep the two-over-two braid, the yarn direction and the black tracer pattern exactly. Show individual nylon filaments, light fuzz and grey city grime in the valleys. Flat, even light, no cast shadows, no highlights. Left must continue on right and top on bottom.

### A12. Photoreal grenades
Attach `gear/grenades_sheet.jpg` and `depth/sabog_views_depth.jpg`. Ask for 16:9 at 4K.

> Image 1 is a sheet of three fictional game props: Sabog, Usok and Kidlat. Image 2 is a depth map of the first one. Redraw the sheet as photographs of solid resin film props with a hand-painted finish. Keep every outline, groove, port and ring in place. Olive, grey and black paint chips through a red primer to bare metal on the raised edges; dust sits in the recesses. Soft studio light, plain grey background. Outside surfaces only, no cutaways, no added text.

### A13. Vehicle explosion, film still
Attach `effects/vehicle_explosion_in_scene.jpg`, `depth/vehicle_explosion_in_scene_depth.jpg` and `effects/vehicle_explosion_sheet.jpg`.

> Image 1 is the shot, image 2 is its depth map with white near, and image 3 shows how the blast develops. Turn image 1 into a frame from an action film, shot on location with practical effects. Keep the camera, the fireball outline and every flying panel. The fire is thick petrol flame: near white in the core, deep orange at the edges, folding into black soot with crisp cauliflower detail. Firelight falls on wet asphalt, nearby walls and the other jeepney. Ring waves spread through the flood water. Smoke scatters the low sun warm on one side and stays cool in shade. No people.

### A14. Train explosion, film still
Attach `effects/train_explosion_in_scene.jpg`, `depth/train_explosion_in_scene_depth.jpg` and `effects/train_explosion_sheet.jpg`.

> Same rules as before: image 1 is the shot, image 2 its depth, image 3 the sequence. Turn image 1 into a film still of an empty LRT train going up on a viaduct in Metro Manila, in three blasts from left to right. The newest fire is bright and clean; the oldest is already black smoke. Fluted steel sheets are torn, buckled and blued by heat. The city below fades into golden haze with distance. No people.

### A15. One stage of a blast
Attach two neighbours, such as `effects/stages/vehicle_03.jpg` and `effects/stages/vehicle_04.jpg`. The numbers run 01 to 08; there are `train_` and `grenade_` sets too.

> These are two moments of the same explosion, a quarter of a second apart. Draw the moment exactly halfway between them. Same camera, same ground, same light. Each lobe of fire must sit between its two positions, and each panel must be halfway along its path.

### A16. Repaint a blast plate
Attach `parallax_vehicle_blast/composite.jpg` and `parallax_vehicle_blast/03_fire_and_smoke.png`, or the same files from `parallax_train_blast`.

> Image 1 is the finished view. Image 2 is only its fire layer. Redraw that layer with finer curls, thin flame sheets and sooty edges. Keep its outline, position and brightness. Put it on a flat pure blue background, with no ground and no shadow.

Key out the blue and save it as a PNG with alpha under the same file name.

### A17. Photoreal armour plate and carrier
Attach: `loot/armor_sheet.jpg`, `loot/plate_carrier_loading.png`, `textures/boards/plate_ceramic_board.jpg`.

> Product photograph of the plate carrier and ceramic plate in the attached sheet, on a plain cloth torso. Keep the exact shapes: shooter-cut plate, three magazine pouches, four webbing straps at the waist, violet markers on the plate rim and pouch tabs. Coarse nylon weave with dust in the seams, sewn webbing, chipped glaze showing pale ceramic. 85 mm lens, soft key light from the left, warm rim light. Do not add logos, flags or other text.

### A18. Armour equip, one frame
Attach: `loot/stages/equip_04.jpg`, `depth/armor_equip_depth.jpg`.

> Make this first-person frame photoreal. Keep the camera, the hand pose, the plate and the rifle exactly where they are, and use the depth image for position. Left glove holds the plate by its upper left edge, body side towards the viewer. Set it in a rainy Manila street under an LRT viaduct at sunrise, background slightly out of focus.

Use any file in `loot/stages/`. For a sequence, do the first frame, then attach your result with the next one and ask for the same gloves, plate and light.

### A19. Loot on the ground
Attach: `loot/loot_in_scene.jpg`, `depth/loot_in_scene_depth.jpg`, and one of `loot/armor_drop_close.jpg`, `grenade_drop_close.jpg` or `ammo_drop_close.jpg`.

> Repaint the attached scene as a film still. Keep every object in place. Flood water two centimetres deep with ring waves around the dropped items, low sun through haze, wet reflections. Keep the thin glowing ring around each item: violet for armour, orange for grenades, blue for ammunition. The fallen fighters are fully armoured and lie still. No blood.

### A20. Loot texture variants
Attach one board: `plate_ceramic`, `cordura_weave`, `molle_webbing`, `ammo_can_paint` or `cartridge_brass`.

> Create a new seamless square texture in the style of the attached board: [for example sand-coloured pack cloth]. Flat, even light, straight from above, no shadows, no perspective, edges that tile. Same real-world scale as the board.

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
> import sabit_gear as sg, sabit_blast as sb, sabit_loot as sl
> print(sk.sets())
> ```

### B2. Dress a scene
> With sabit_kit loaded as sk: list the mesh objects in my scene. Put `sk.apply(obj, "viaduct_concrete", coords="BOX", relief="bump")` on walls and columns, `"rain_asphalt"` on the ground and `"rusted_yero"` on roofs. Then run `sk.atmosphere(sun_elevation=9, sun_rotation=205, fog=0.008, extent=300)` and `sk.cycles(128)`. Show me the viewport before changing anything else.

### B3. Moving flood water
> Run `sk.flood(size=40, z=0.15, amplitude=0.035, wavelength=2.6, steepness=0.8)`. It animates from the scene clock, so do not add keyframes. If crests look pinched, lower steepness. If the water looks like open sea, halve amplitude and wavelength together.

### B4. Real displacement from a height map
> Add a 2 m grid with 500 by 500 cuts and run `sk.apply(obj, "eroded_mud", relief="displace")`. The height map is already scaled in metres, so leave Scale and Midlevel alone. Render in Cycles.

### B5. Parallax backdrop
For an explosion, pass a folder: `sk.parallax_plates(r"/PATH/TO/sabit/blender-kit/parallax_vehicle_blast")` or `parallax_train_blast`.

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

### B11. Grappling hook shot
> Run `hook = sg.hook(claws=1.0)`. Its tip points along +Y and the cable leaves at the back. Key the claws with `sg.set_claws(hook, 0, frame=1)` and `sg.set_claws(hook, 1, frame=8)`. Move the returned root empty from my camera to the edge of the wall between frames 1 and 14, then hold it there. Do not move the parts one by one. Frame it with a 90 mm camera and show me frames 1, 8 and 14.
>
> For the hip unit use `sg.launcher(loaded=True)`; `loaded=False` leaves the muzzle empty.

### B12. Ropes and cables
> Run `line = sg.rope([(0, 0, 8), (12, 0, 3)], "steel_cable", slack=0.4)`, using my anchor points. slack is the extra length in metres, and 0 makes it taut. Then run `sg.whip(line, amplitude=0.08, waves=3, speed=1.6)` for a travelling wave. Key the custom property "amount" on the rope from 1 to 0 over 20 frames so it settles.
>
> For orange climbing rope use `"rope_kernmantle"`. Also available: `sg.coil()`, `sg.knot()` and `sg.cut_end()`.

### B13. Grenades
> Run `g = sg.grenade("sabog")`, or `"usok"` for the smoke canister and `"kidlat"` for the flash. It stands on Z = 0. Run `end = sg.pull_pin(g, start=10)`, then key the root empty along an arc for the throw, turning about once every 12 frames. Where it lands, hide it and run `sb.explosion("grenade", landing_point, start=landing_frame)`.

### B14. Vehicle explosion
> Set the scene to 24 frames a second. Run `car = sb.vehicle("jeepney")` and move the returned root to where I want it, on the ground. Then run:
>
> ```python
> water = sk.flood(size=60, z=0.12, amplitude=0.02, wavelength=1.8)   # leave this out on dry ground
> fx = sb.explosion("vehicle", tuple(car.location), start=10, target=car, water=water)
> ```
>
> Place the car before the call, not after, because the panels are keyed in place. Turn on motion blur, set the end frame to 82, and render frame 24 in Cycles at 25% size. Show me that before you render the sequence.

### B15. Train explosion
> Run `lrt = sb.train(cars=2)`. It lies along X with its wheels at Z = 0. Put its root on the viaduct rails, then run `sb.explosion("train", tuple(lrt.location), start=10, target=lrt)`. Three blasts go off in a chain. The fire is about 27 m long, so keep the camera at least 25 m back. The end frame is 90.

### B16. Sharper fire for a still
> The blast is in `fx["fire"]`. For one still, turn off its sequence and load a detailed frame: `v = fx["fire"].data; v.is_sequence = False; v.filepath = r"/PATH/TO/sabit/blender-kit/effects/vdb/vehicle_hires/0020.vdb"`. Go to scene frame 29 so the wreck matches. Other kinds and frames are in the folders ending in `_hires`: file number plus start, minus 1, is the matching scene frame.

### B17. Many blasts, cheaply
> For background explosions run `sb.flipbook("vehicle", (30, 40, 0), start=20, camera=bpy.context.scene.camera)`. It is an animated card that turns to face the camera and works in Eevee. Use real volumes only within 40 m of the camera.

### B18. Burnt and blasted surfaces
> Put `sk.apply(obj, "burnt_panel", coords="BOX", relief="bump")` on wrecks, `"blast_scorch"` on road that has been hit and `"train_shell"` on clean LRT steel. For a single mark on the ground, run `sb.scorch((x, y, 0.01), size=6)`.

### B19. Armour equip animation
> Set the scene to 24 frames a second and run `e = sl.equip(start=1)`. It keys everything for 1.95 seconds: the rifle, both hands, the plate, the vest and the camera, which it makes active. Do not move the parts one by one. To place it in my street, pass the eye position and the direction, for example `sl.equip(1, location=(2, 10, 1.65), turn=3.14)`. Turn on motion blur, set the end frame to `e["end"]`, and show me frames 9, 15, 24 and 31.
>
> `gun="kestrel"` changes the weapon and `struck=2` shows a plate that has been hit. To change the speed, scale all keys in time.

### B20. Enemy falls and drops loot
> Set the scene to 24 frames a second. Run `enemy = sl.fighter("enforcer")`, move and turn the returned armature to where I want it, update the view layer, then run `d = sl.kill(enemy, start=10)`. The Enforcer drops armour. `"raider"` drops three grenades and `"marksman"` drops ammunition; a second argument of `"armor"`, `"grenade"` or `"ammo"` overrides that. Turn on motion blur and show me frames 13, 22, 31 and 58.
>
> Call `kill` only once for each fighter, and place it first, because the fall is solved against the ground under its feet.

### B21. Loot in flood water
> Run `w = sk.flood(size=12, z=0.012, cuts=900, amplitude=0.002, wavelength=0.55, steepness=0.6)` and put the enemy on the road at Z = 0. Then run `sl.kill(enemy, start=10, floor=0.0, water=w)`. The body and the item each send a ring wave through the water. Keep the surface dense, because the rings are only 13 cm apart.

### B22. Only the item
> Run `sl.drop("grenade", at=(0, 0, 0), start=10)` for loot without a body. `at` is where the enemy stood; items land about a metre in front, towards -Y. For a still on a table use `sl.plate(hits=3)`, `sl.carrier()`, `sl.ammo_can(open=True)`, `sl.magazine()` or `sl.cartridge()`.

### B23. Loot and first-person parallax
> Run `sk.parallax_plates(r"/PATH/TO/sabit/blender-kit/parallax_loot")`, or `parallax_equip` for the plate held up in first person. Animate only the camera. Slide it at most 0.12 m sideways for the loot scene and 0.03 m for the first-person one, because their front plates are close to the lens. Set the view transform to Standard.

### B24. Cloth, webbing and plate materials on my own model
> Give the vest `sk.apply(obj, "cordura_weave", coords="BOX", relief="bump")`, sewn rows `"molle_webbing"`, hard plates `"plate_ceramic"`, metal boxes `"ammo_can_paint"` and cases `"cartridge_brass"`. They are true to size, so apply the object's scale first.
