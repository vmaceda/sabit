"""Texture sets for Abo (Bicol town under the volcano): volcanic_ash, lava_rock, ash_dusted_yero, scorched_plaster.

    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_abo_textures.py textures
    blender --background --python blender/generate_abo_textures.py -- --swatches <scratch_dir>
    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_abo_textures.py --boards <scratch_dir>
"""
import json
import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
KIT_ROOT = os.path.dirname(SCRIPT_DIR)
TEX_ROOT = os.path.join(KIT_ROOT, 'textures')
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

if '--swatches' not in sys.argv:
    import numpy as np
    from PIL import Image
    import generate_textures as t
    from generate_textures import F, N, xx, yy, spectral, worley, smooth, blur, warp, erosion, hexc, mix, ramp, save

PI2 = 2 * math.pi


def set_tile(m):
    t.TILE = float(m)
    t.PX = t.TILE / N


def volcanic_ash(out):
    """Fine grey ash with wind ripples, branching rain gullies, coarse grit fans, and a few footprints."""
    set_tile(3.0)
    broad = spectral(4101, 2.3, 1, 18)
    mid = spectral(4102, 1.9, 6, 160)
    fine = spectral(4103, 1.0, 90, 1000)

    # Wind ripples oriented diagonally across the tile, modulated by broad dunes
    wind_phase = (xx * 18.0 + yy * 11.0) + (broad - 0.5) * 2.2 + (mid - 0.5) * 0.65
    ripples = 0.5 + 0.5 * np.sin(PI2 * wind_phase)
    ripples = ripples ** 1.4

    # Branching rain gullies flowing down the tile
    er_h, carve = erosion(broad * 0.75 + 0.35 * spectral(4104, 2.0, 2, 40, (3, 1)), 5, 8, 0.36, 4105, sharp=1.2)
    gully = np.clip(-carve * 3.0, 0, 1)

    # Coarse grit fans at gully outlets / low spots
    grit_n, gid = worley(4106, 8500, 0.015)
    gr = np.random.default_rng(4107).random((8500, 2)).astype(F)[gid]
    fan_zone = smooth(0.45, 0.78, gully * 0.7 + (1 - broad) * 0.45)
    grit = smooth(0.32, 0.10, grit_n[..., 0]) * fan_zone * (gr[..., 0] > 0.42)

    # A few scattered boot footprints pressed into the ash
    fp_mask = np.zeros_like(xx)
    rng = np.random.default_rng(4108)
    for _ in range(7):
        cx, cy = rng.uniform(0.1, 0.9), rng.uniform(0.1, 0.9)
        ang = rng.uniform(-0.4, 0.4)
        dx = ((xx - cx + 0.5) % 1.0 - 0.5) * 3.0
        dy = ((yy - cy + 0.5) % 1.0 - 0.5) * 3.0
        lx = dx * np.cos(ang) + dy * np.sin(ang)
        ly = -dx * np.sin(ang) + dy * np.cos(ang)
        # Boot silhouette: sole + heel
        ell = np.hypot(lx / 0.055, ly / 0.135)
        sole = smooth(1.05, 0.78, ell)
        fp_mask = np.maximum(fp_mask, sole)

    h = (
        broad * 0.022
        + ripples * 0.009 * (1.0 - gully * 0.65)
        - gully * 0.018
        + grit * 0.004 * gr[..., 1]
        - fp_mask * 0.012
        + fine * 0.0025
    ).astype(F)

    # Colour driven by height/gullies/ripples
    base_val = np.clip(0.35 + ripples * 0.25 + broad * 0.22 + fine * 0.18 - gully * 0.28 - fp_mask * 0.15, 0, 1)
    col = ramp(base_val, (0.0, '#4b4845'), (0.5, '#6b6763'), (1.0, '#8d8883'))
    col = mix(col, hexc('#3f3c39'), gully * 0.45)
    col = mix(col, hexc('#99948e'), grit * 0.45)

    rough = np.clip(0.89 + (1.0 - ripples) * 0.03 + gully * 0.03 + fine * 0.04 - grit * 0.04, 0.86, 0.97).astype(F)
    met = np.zeros_like(h)
    save(out, 'volcanic_ash', h, col, rough, met,
         'Fine grey volcanic ash with wind ripples, branching rain gullies, coarse grit fans and scattered footprints.',
         3.0, 0.05)


def lava_rock(out):
    """Blocky basalt lava with sharp vesicles, cooling cracks, and an ember_mask extra for glowing cracks."""
    set_tile(3.0)
    broad = spectral(4201, 2.2, 1, 20)
    mid = spectral(4202, 1.8, 8, 220)
    fine = spectral(4203, 1.0, 120, 1000)

    # Blocky Voronoi plates & deep cooling cracks
    d_blk, bid = worley(4204, 48, 0.06)
    br = np.random.default_rng(4205).random((48, 4)).astype(F)[bid]
    crack_dist = d_blk[..., 1] - d_blk[..., 0] + (mid - 0.5) * 0.07
    crack = smooth(0.11, 0.02, crack_dist)
    secondary_d, _ = worley(4206, 220, 0.04)
    sec_crack = smooth(0.065, 0.015, secondary_d[..., 1] - secondary_d[..., 0] + (fine - 0.5) * 0.03)

    # Sharp vesicles (gas bubbles in cooled basalt)
    ves_d, vid = worley(4207, 6500, 0.01)
    vr = np.random.default_rng(4208).random((6500, 2)).astype(F)[vid]
    v_sz = 0.14 + 0.30 * vr[..., 1] ** 2
    vesicle = smooth(v_sz, v_sz * 0.40, ves_d[..., 0]) * (vr[..., 0] < 0.46) * (1.0 - crack * 0.8)

    # Block relief
    block_tilt = (br[..., 0] - 0.5) * 0.08 * broad + br[..., 1] * 0.05
    h = (
        (1.0 - crack) * (0.16 + block_tilt + mid * 0.06)
        - sec_crack * 0.055
        - crack * 0.14
        - vesicle * 0.016
        + fine * 0.008
    ).astype(F) * F(0.3)                                           # 15 cm from crack to crust

    # Colour: dark charcoal basalt with warm oxidized/ash-dusted tops
    val = np.clip(0.30 + (1.0 - crack) * 0.25 + mid * 0.25 + br[..., 2] * 0.20 - vesicle * 0.25, 0, 1)
    col = ramp(val, (0.0, '#221f1f'), (0.55, '#3a3534'), (1.0, '#5a4a42'))
    col = mix(col, hexc('#1b1818'), crack * 0.65)
    col = mix(col, hexc('#1f1c1c'), vesicle * 0.55)

    # Ember mask: hot orange glow deep inside primary cooling cracks
    ember_pulse = smooth(0.35, 0.78, spectral(4209, 1.8, 3, 60))
    ember = np.clip(smooth(0.055, 0.005, crack_dist) * (0.55 + 0.45 * ember_pulse), 0, 1).astype(F)

    rough = np.clip(0.76 + fine * 0.12 + vesicle * 0.07 + crack * 0.05, 0.74, 0.96).astype(F)
    met = np.zeros_like(h)
    save(out, 'lava_rock', h, col, rough, met,
         'Blocky basalt lava crust with sharp vesicles, deep cooling cracks, and an ember_mask for glowing cracks.',
         3.0, 0.15, {'ember_mask': ember})


def ash_dusted_yero(out):
    """Corrugated roof sheet under 1-3 cm of ash that slid off the ridges, with rust where bare."""
    set_tile(2.0)
    broad = spectral(4301, 1.0, 4, 24)                              # nothing wider than half a metre: one big rust spot would show the repeat
    mid = spectral(4302, 1.6, 8, 200)
    fine = spectral(4303, 1.0, 90, 1000)

    # Corrugated ribs running vertically (down the roof slope)
    ribs = 14.0
    rib_x = xx * ribs + (broad - 0.5) * 0.08
    corrug = 0.5 + 0.5 * np.cos(PI2 * rib_x)  # 1.0 on ridge, 0.0 in trough

    # Sheet lap seam horizontally
    lap = smooth(0.018, 0.004, np.abs((yy * 2.0 + 0.15) % 1.0 - 0.5))

    # Ash settles in the troughs and slides off the ridges
    ash_drift = smooth(0.28, 0.75, (1.0 - corrug) * 0.72 + (broad - 0.5) * 0.35 + mid * 0.25)
    rust = smooth(0.45, 0.74, broad * 0.55 + mid * 0.45) * (1.0 - ash_drift * 0.85)

    h = (
        corrug * 0.013
        + ash_drift * (1.0 - corrug * 0.5) * 0.010
        + lap * 0.003
        + rust * 0.0018
        + fine * 0.0010
    ).astype(F)

    bare_metal = ramp(np.clip(mid * 0.5 + fine * 0.5, 0, 1), (0.0, '#6a6561'), (0.5, '#8a857f'), (1.0, '#a39d96'))
    rust_col = ramp(np.clip(mid * 0.6 + fine * 0.4, 0, 1), (0.0, '#4f2b1b'), (0.5, '#6b3f2a'), (1.0, '#855138'))
    ash_col = ramp(np.clip(broad * 0.4 + fine * 0.6, 0, 1), (0.0, '#6b6763'), (0.5, '#7d7772'), (1.0, '#9a948d'))

    col = mix(bare_metal, rust_col, rust * 0.88)
    col = mix(col, ash_col, ash_drift)

    rough = np.clip(0.58 + rust * 0.28 + ash_drift * 0.32 + fine * 0.05, 0.56, 0.96).astype(F)
    met = np.clip((1.0 - ash_drift) * (1.0 - rust * 0.82) * 0.78, 0.0, 0.80).astype(F)
    save(out, 'ash_dusted_yero', h, col, rough, met,
         'Corrugated galvanized yero roof with volcanic ash settled in troughs and rusted bare ridges.',
         2.0, 0.02)


def scorched_plaster(out):
    """Heat-crazed plaster, soot fans, blown patches down to hollow block, ash caught on ledges."""
    set_tile(2.0)
    broad = spectral(4401, 1.0, 4, 24)                              # as on the roofs: nothing wide, or a big wall shows the repeat
    mid = spectral(4402, 1.8, 8, 220)
    fine = spectral(4403, 1.0, 100, 1000)

    # Heat-crazing hairline cracks
    d_crk, _ = worley(4404, 140, 0.04)
    craze = smooth(0.055, 0.010, d_crk[..., 1] - d_crk[..., 0] + (fine - 0.5) * 0.02)

    # Blown patches revealing masonry block behind plaster
    patch_field = spectral(4407, 1.3, 5, 90) * 0.7 + mid * 0.3
    q = float(np.quantile(patch_field, 0.975))                      # small ones, a fortieth of the wall
    blown = smooth(q, q + 0.05, patch_field)
    # Faint block courses inside blown patches
    bx = np.abs((xx * 4.0 + (yy * 8.0).astype(int) * 0.5) % 1.0 - 0.5)
    by = np.abs((yy * 8.0) % 1.0 - 0.5)
    mortar = np.maximum(smooth(0.46, 0.49, bx), smooth(0.44, 0.49, by)) * blown

    # Soot fans rising up the wall (periodic in yy so the tile wraps seamlessly)
    soot_wave = 0.5 + 0.5 * np.cos(PI2 * (yy * 2.0 + spectral(4406, 2.0, 1, 10) * 0.6))
    soot = smooth(0.46, 0.80, spectral(4405, 1.2, 4, 40, (2, 1)) * 0.88 + soot_wave * 0.12) * (1.0 - blown * 0.4)
    # Ash caught on horizontal micro-ledges / top of blown plaster lips
    ash_ledge = smooth(q - 0.05, q, patch_field) * (1.0 - blown) * 0.7 + smooth(0.75, 0.90, mid) * 0.25

    h = (
        0.015 * (1.0 - blown)
        + blown * (0.004 - mortar * 0.003 + mid * 0.003)
        - craze * 0.0025 * (1.0 - blown)
        + ash_ledge * 0.003
        + fine * 0.0012
    ).astype(F)

    plaster_col = ramp(np.clip(broad * 0.45 + mid * 0.35 + fine * 0.20, 0, 1),
                       (0.0, '#726960'), (0.5, '#8a8178'), (1.0, '#a79c8f'))
    block_col = ramp(np.clip(mid * 0.6 + fine * 0.4, 0, 1),
                     (0.0, '#4f4b47'), (0.6, '#65605b'), (1.0, '#7a746d'))
    col = mix(plaster_col, block_col, blown)
    col = mix(col, hexc('#4a443f'), soot * 0.3)
    col = mix(col, hexc('#292522'), craze * 0.55)
    col = mix(col, hexc('#76726d'), ash_ledge * 0.55)

    rough = np.clip(0.81 + blown * 0.09 + soot * 0.05 + fine * 0.05, 0.79, 0.96).astype(F)
    met = np.zeros_like(h)
    save(out, 'scorched_plaster', h, col, rough, met,
         'Heat-crazed plaster with soot fans, blown masonry patches, and volcanic ash caught on ledges.',
         2.0, 0.02)


SETS = {
    'volcanic_ash': volcanic_ash,
    'lava_rock': lava_rock,
    'ash_dusted_yero': ash_dusted_yero,
    'scorched_plaster': scorched_plaster,
}


def render_swatches(scratch_dir):
    """Renders 640x640 Cycles GPU lit slab swatches for each Abo texture set."""
    import bpy
    from mathutils import Vector
    import sabit_kit as sk

    os.makedirs(scratch_dir, exist_ok=True)
    for name in sys.argv[sys.argv.index('--swatches') + 2:] or SETS:
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        for me in list(bpy.data.meshes):
            bpy.data.meshes.remove(me)
        for mat in list(bpy.data.materials):
            bpy.data.materials.remove(mat)

        bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0, 0, 0))
        slab = bpy.context.object
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.subdivide(number_cuts=64)
        bpy.ops.object.mode_set(mode='OBJECT')
        mat = sk.pbr(name, relief='displace', weather=0.0, relief_scale=1.0)
        slab.data.materials.append(mat)

        bpy.ops.object.light_add(type='SUN', location=(4, -4, 6))
        sun = bpy.context.object
        sun.data.energy = 3.8
        sun.rotation_euler = (Vector((0, 0, 0)) - Vector((4, -4, 6))).to_track_quat('-Z', 'Y').to_euler()

        w = bpy.context.scene.world or bpy.data.worlds.new('SwatchWorld')
        bpy.context.scene.world = w
        w.use_nodes = True
        bg = w.node_tree.nodes.get('Background')
        if bg:
            bg.inputs['Color'].default_value = (0.35, 0.36, 0.38, 1.0)
            bg.inputs['Strength'].default_value = 0.7

        sk.cycles(samples=64, width=640, height=640)
        sc = bpy.context.scene
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for dt in ('OPTIX', 'CUDA'):
            try:
                prefs.compute_device_type = dt
                prefs.get_devices()
                if any(d.type == dt for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = (d.type == dt)
                    sc.cycles.device = 'GPU'
                    break
            except Exception:
                pass

        cam_data = bpy.data.cameras.new('SwatchCam')
        cam_data.lens = 45
        cam = bpy.data.objects.new('SwatchCam', cam_data)
        cam.location = Vector((0.0, -2.1, 1.75))
        cam.rotation_euler = (Vector((0.0, 0.0, 0.0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(cam)
        sc.camera = cam
        sc.render.image_settings.file_format = 'JPEG'
        sc.render.image_settings.quality = 94
        sc.render.filepath = os.path.join(scratch_dir, f'{name}_swatch.jpg')
        bpy.ops.render.render(write_still=True)


def make_boards(scratch_dir):
    """Composes 1920x1080 dark-slate boards in textures/boards/<name>_board.jpg."""
    from PIL import Image, ImageDraw, ImageFont
    boards_dir = os.path.join(TEX_ROOT, 'boards')
    os.makedirs(boards_dir, exist_ok=True)

    def font(sz, bold=False):
        for p in (r'C:\Windows\Fonts\arial%s.ttf' % ('bd' if bold else ''), '/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf' % ('Bold' if bold else 'Regular')):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    f_h1 = font(52, bold=True)
    f_sub = font(24, bold=False)
    f_lbl = font(20, bold=True)

    for name in [n for n in SETS if os.path.exists(os.path.join(scratch_dir, f'{n}_swatch.jpg'))]:
        d = os.path.join(TEX_ROOT, name)
        info = json.load(open(os.path.join(d, f'{name}_info.json')))
        board = Image.new('RGB', (1920, 1080), (34, 37, 42))
        draw = ImageDraw.Draw(board)

        draw.text((54, 36), f"ABO TEXTURE: {name}", fill=(238, 240, 244), font=f_h1)
        draw.text((56, 100), f"Tile: {info['tile_m']} m  |  Relief: {info['height_m'] * 1000:.0f} mm  |  {info['note']}", fill=(176, 182, 190), font=f_sub)

        bc = Image.open(os.path.join(d, f'{name}_basecolor.jpg')).convert('RGB').resize((200, 200), Image.Resampling.LANCZOS)
        tile3 = Image.new('RGB', (600, 600))
        for r in range(3):
            for c in range(3):
                tile3.paste(bc, (c * 200, r * 200))
        board.paste(tile3, (54, 165))
        draw.text((54, 778), "3x3 Seamless Tiling (Base Color)", fill=(205, 210, 216), font=f_lbl)

        sw = Image.open(os.path.join(scratch_dir, f'{name}_swatch.jpg')).convert('RGB').resize((600, 600), Image.Resampling.LANCZOS)
        board.paste(sw, (690, 165))
        draw.text((690, 778), "Lit slab, displaced (Cycles)", fill=(205, 210, 216), font=f_lbl)

        maps = [
            (f'{name}_basecolor.jpg', 'Base Color'),
            (f'{name}_normal_gl.png', 'Normal (OpenGL)'),
            (f'{name}_roughness.jpg', 'Roughness'),
            (f'{name}_ao.jpg', 'Ambient Occlusion'),
            (f'{name}_height.png', 'Height (16-bit)'),
            (f'{name}_metallic.jpg', 'Metallic'),
        ]
        ox, oy, sz, gx, gy = 1330, 165, 250, 28, 52
        for idx, (fname, lbl) in enumerate(maps):
            ci, ri = idx % 2, idx // 2
            px, py = ox + ci * (sz + gx), oy + ri * (sz + gy)
            mp = Image.open(os.path.join(d, fname))
            if mp.mode.startswith('I'):
                arr = np.asarray(mp, dtype=np.float32)
                lo, hi = arr.min(), max(arr.max(), arr.min() + 1)
                mp = Image.fromarray(((arr - lo) / (hi - lo) * 255).astype(np.uint8))
            mp = mp.convert('RGB').resize((sz, sz), Image.Resampling.LANCZOS)
            board.paste(mp, (px, py))
            draw.text((px, py + sz + 6), lbl, fill=(205, 210, 216), font=f_lbl)

        board.save(os.path.join(boards_dir, f'{name}_board.jpg'), quality=94)
        print('Saved board:', os.path.join(boards_dir, f'{name}_board.jpg'))


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    if args and args[0] == '--swatches':
        render_swatches(args[1])
    elif args and args[0] == '--boards':
        make_boards(args[1])
    else:
        target = args[0] if args else TEX_ROOT
        for s in args[1:] or SETS:
            SETS[s](target)
