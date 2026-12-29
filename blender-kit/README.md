# SABIT Blender kit

Character sheets, PBR textures, depth maps, parallax plates and a Blender script for the look of SABIT. The images were rendered in Blender Cycles from geometry and noise. No AI image model or stock photo was used.

Start with `gemini/GEMINI_PROMPTS.md` for Blender, or `gemini/SOUND_PROMPTS.md` for sound effects.

| Folder | What is in it |
| --- | --- |
| `characters/` | A 4K sheet per fighter, clean transparent views (front, three-quarter, side, back) and the three fighters in the street |
| `textures/` | Twelve seamless 2K sets, plus a labelled board for each. Eight street and armour sets repeat every 2 m; the four `weapon_` sets repeat every 6 or 12 cm |
| `weapons/` | A 4K sheet per gun (Kestrel 9, AR-15, Volk, Summit), clean transparent views, all four in one scene, and a `.glb` model of each. `hands_left.glb` and `hands_right.glb` are the gloved hands, with a bone for every finger joint |
| `depth/` | Depth for each turnaround and gun, the street and the group shots (16-bit PNG and 8-bit JPG; white is near), plus turnaround normals |
| `parallax/` | Five layers with alpha, `plates.json` with their distances, the flat composite and a moving preview |
| `sky/` | A 4K panorama as HDR and JPG |
| `blender/` | `sabit_kit.py` (materials, erosion, waves, atmosphere, parallax), `sabit_fighters.py` (character shaders), `sabit_weapons.py` (gun loader and finishes), both groups as `.blend` files, and `generate_textures.py` |

## Maps in each set

| File | Colour space | Use |
| --- | --- | --- |
| `basecolor.jpg` | sRGB | Base Color |
| `normal_gl.png` | Non-Color | Normal Map node. OpenGL, green up |
| `roughness.jpg`, `metallic.jpg`, `ao.jpg` | Non-Color | Principled inputs. AO multiplies base colour |
| `orm.jpg` | Non-Color | The same three packed as R = AO, G = roughness, B = metallic |
| `height.png` | Non-Color, 16-bit | Displacement or parallax. `info.json` gives the real height in metres and the midlevel |

Some sets add a mask: `paint_mask`, `water_mask` or `foam_mask`.

## The four effects

- **Erosion noise.** `generate_textures.py` carves gullies along the fall line of a height field, over several octaves. The node group *SABIT Erosion Noise* does the same live in Blender and drives stains on every material.
- **PBR materials.** `sk.pbr(name, coords, scale, relief)`. Relief is `displace`, `parallax` (shifts UVs along the view ray) or `bump`.
- **Wave shader.** The node group *SABIT Wave Shader* sums six Gerstner waves with deep-water dispersion and is driven by the scene clock. `flood_water` is a still wave tile made from an ocean spectrum.
- **Atmospheric scattering.** `sk.atmosphere()` builds a physical sky, a matching sun and a fog volume that thins with height.

Quick look at everything, in Blender's Scripting tab:

```python
import sys
sys.path.append(r"/PATH/TO/sabit/blender-kit/blender")
import sabit_kit as sk
sk.demo()
```

The guns load with their finishes, and their slide, bolt, magazine and trigger stay separate for animation:

```python
import sabit_weapons as sw
gun = sw.load("ar15")       # kestrel, ar15, volk or summit
sw.explode(gun, 0.6)        # 0 puts it back together
sw.explode(gun, 0)
sw.first_person_camera(gun)
sw.reload(gun, empty=True)  # or empty=False to keep the magazine
```

Blender 4.5 LTS or newer. Displacement, edge wear and fog look best in Cycles.

The guns are the game's own models: metres, muzzle along +Y, origin at the top of the grip. They are visual props with no working internals.

The fighters are static sculpts for reference and rendering: no rig, no UVs, and too dense for a game engine as they are.
