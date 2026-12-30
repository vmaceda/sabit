"""Texture sets for Laot (stilt village over open sea): driftwood_plank, nipa_wall, sail_striped, barnacle_post.

    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_laot_textures.py textures
    blender --background --python-exit-code 1 --python blender/generate_laot_textures.py -- --swatches <scratch_dir>
    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_laot_textures.py --boards <scratch_dir>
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


def driftwood_plank(out):
    """Silver-grey 20 cm planks with raised grain, nail heads with black tannin tears, and dark gaps."""
    set_tile(2.0)
    planks = 10  # 2.0 m / 10 = 20 cm per plank
    wob = (spectral(5101, 2.2, 2, 40) - 0.5) * 0.008
    py = (yy + wob) * planks
    pid = np.floor(py).astype(int) % planks
    fy = py - np.floor(py)
    dist_y = np.minimum(fy, 1.0 - fy) * (2.0 / planks)

    # Butt joints staggered per plank
    r = np.random.default_rng(5102).random((planks, 4)).astype(F)[pid]
    px = (xx + r[..., 0]) % 1.0
    dist_x = np.minimum(px, 1.0 - px) * 2.0
    gap = np.maximum(smooth(0.011, 0.002, dist_y), smooth(0.009, 0.002, dist_x))

    # Raised wood grain along X
    grain_warp = spectral(5103, 2.2, 2, 32)
    grain = spectral(5104, 1.5, 16, 420, (1, 12)) * 0.65 + np.sin(PI2 * (py * 7.0 + grain_warp * 4.5 + r[..., 1] * 3.0)) * 0.18 + 0.17
    fine = spectral(5105, 1.0, 90, 1000)

    # Nail heads near butt joints & mid-plank, with black iron-tannin tears running along grain
    nail_x = (xx * 2.0 + r[..., 2] * 0.25) % 1.0
    nail_mask = np.zeros_like(xx)
    tear_mask = np.zeros_like(xx)
    for off_y in (0.25, 0.75):
        dy_n = (fy - off_y) * (2.0 / planks)
        dx_n = (nail_x - 0.5) * 1.0
        d_n = np.hypot(dx_n, dy_n)
        nail_mask = np.maximum(nail_mask, smooth(0.011, 0.005, d_n))
        # Black tannin bleed streak along X
        streak = smooth(0.010, 0.002, np.abs(dy_n)) * smooth(0.14, 0.0, np.abs(dx_n)) * smooth(0.35, 0.75, fine)
        tear_mask = np.maximum(tear_mask, streak)

    h = (
        (1.0 - gap) * (0.012 + r[..., 3] * 0.003 + grain * 0.0045 + fine * 0.001)
        + nail_mask * 0.0025
    ).astype(F)

    val = np.clip(0.30 + r[..., 1] * 0.25 + grain * 0.30 + fine * 0.15, 0, 1)
    col = ramp(val, (0.0, '#6d6252'), (0.55, '#9b8a72'), (1.0, '#bfb39c'))
    col = mix(col, hexc('#27231e'), gap * 0.88)
    col = mix(col, hexc('#2c2722'), tear_mask * 0.78)
    col = mix(col, hexc('#46423d'), nail_mask * 0.85)

    rough = np.clip(0.66 + grain * 0.14 + gap * 0.20 + tear_mask * 0.08 - nail_mask * 0.18, 0.58, 0.94).astype(F)
    met = np.clip(nail_mask * 0.75, 0.0, 0.80).astype(F)
    save(out, 'driftwood_plank', h, col, rough, met,
         'Weathered silver-grey 20 cm driftwood planks with raised grain, nail heads, iron-tannin tears, and dark gaps.',
         2.0, 0.02)


def nipa_wall(out):
    """Folded nipa palm leaf panels stitched on bamboo slats, 30 cm horizontal overlaps, torn edges."""
    set_tile(1.6)
    rows = 5  # ~32 cm overlap courses
    wob_y = (spectral(5201, 2.0, 3, 50) - 0.5) * 0.055
    py = (yy + wob_y) * rows
    row_id = np.floor(py).astype(int) % rows
    fy = py - np.floor(py)  # 0 at top of course, 1 at torn bottom edge

    # Bamboo slat strip near top of each course
    slat = smooth(0.20, 0.13, np.abs(fy - 0.18))
    # Torn leaf edge at bottom of each shingle course
    tear_noise = spectral(5202, 1.6, 18, 300, (10, 1))
    edge_lip = smooth(0.96, 0.82, fy + (tear_noise - 0.5) * 0.16)
    under_shadow = smooth(0.18, 0.0, fy)

    # Fine vertical leaf veins & midribs
    vein = spectral(5203, 1.4, 24, 650, (16, 1))
    broad = spectral(5204, 2.2, 2, 24)
    fine = spectral(5205, 1.0, 90, 1000)
    r = np.random.default_rng(5206).random((rows, 3)).astype(F)[row_id]

    h = (
        (1.0 - fy) * 0.015 * edge_lip
        + slat * 0.007
        + vein * 0.006
        + fine * 0.0015
    ).astype(F)

    val = np.clip(0.30 + r[..., 0] * 0.22 + vein * 0.28 + broad * 0.20 - under_shadow * 0.35, 0, 1)
    col = ramp(val, (0.0, '#7d6238'), (0.55, '#a5834e'), (1.0, '#c8aa72'))
    col = mix(col, hexc('#bda168'), slat * 0.45)
    col = mix(col, hexc('#5c4727'), under_shadow * 0.65)

    rough = np.clip(0.76 + (1.0 - slat) * 0.10 + fine * 0.05 + under_shadow * 0.05, 0.74, 0.93).astype(F)
    met = np.zeros_like(h)
    save(out, 'nipa_wall', h, col, rough, met,
         'Folded nipa palm thatch panels stitched on bamboo slats with ~30 cm overlaps and torn leaf edges.',
         1.6, 0.03)


def sail_striped(out):
    """Cotton vinta sail in original vertical stripes (red, yellow, blue, green, cream) with hand-sewn seams."""
    set_tile(3.0)
    # Original stripe layout across 3.0 m
    palette_hex = ['#d0402f', '#e2b53a', '#2a6ea8', '#3c7d4d', '#d8cdb4', '#d0402f', '#2a6ea8', '#e2b53a']
    n_stripes = len(palette_hex)
    wob = (spectral(5301, 2.2, 2, 30) - 0.5) * 0.005
    sx = (xx + wob) * n_stripes
    sid = np.floor(sx).astype(int) % n_stripes
    fx = sx - np.floor(sx)
    seam_x = smooth(0.025, 0.004, np.minimum(fx, 1.0 - fx))

    # Horizontal cloth panel seam
    fy = (yy * 3.0) % 1.0
    seam_y = smooth(0.015, 0.003, np.minimum(fy, 1.0 - fy))
    seams = np.maximum(seam_x, seam_y)

    # Cotton weave & sun-faded bleach patches
    weave = (0.5 + 0.5 * np.sin(PI2 * xx * 340.0)) * (0.5 + 0.5 * np.sin(PI2 * yy * 340.0))
    fade = spectral(5302, 2.2, 2, 36)
    fine = spectral(5303, 1.0, 90, 900)

    h = (0.0018 + seams * 0.0016 + weave * 0.0005 + fine * 0.0003).astype(F)

    col = np.zeros((N, N, 3), dtype=F)
    for idx, hx in enumerate(palette_hex):
        c = hexc(hx)
        mask = (sid == idx)[..., None]
        col = np.where(mask, c, col)

    # Sun-fade toward bleached cotton & darken seams slightly
    col = mix(col, hexc('#ded5be'), fade * 0.32)
    col = mix(col, hexc('#52483c'), seams * 0.28)
    col = col * (0.94 + 0.08 * weave[..., None])

    rough = np.clip(0.81 + weave * 0.06 + fade * 0.04 + seams * 0.03, 0.78, 0.93).astype(F)
    met = np.zeros_like(h)
    save(out, 'sail_striped', h, col, rough, met,
         'Sun-faded cotton vinta sail in original vertical stripes with hand-sewn panel seams.',
         3.0, 0.004)


def barnacle_post(out):
    """Round post texture (tiles U only): bare weathered wood on top, marine weed line in middle, barnacle crust below."""
    set_tile(1.0)
    # yy = 0 at top (deck), yy = 1 at bottom (sea bed)
    wob = (spectral(5401, 2.0, 2, 36) - 0.5) * 0.06
    v = np.clip(yy + wob, 0.0, 1.0)

    # Wood grain along vertical post axis (V)
    grain = spectral(5402, 1.5, 14, 360, (10, 1))
    fine = spectral(5403, 1.0, 90, 1000)

    # Weed zone: 0.36..0.64, Barnacle crust zone: 0.58..1.0
    weed_zone = smooth(0.30, 0.44, v) * smooth(0.76, 0.54, v)
    barnacle_zone = smooth(0.52, 0.68, v)

    # Calcareous volcano-cone barnacles
    bd, bid = worley(5404, 1800, 0.02)
    br = np.random.default_rng(5405).random((1800, 3)).astype(F)[bid]
    b_rad = 0.22 + 0.24 * br[..., 0]
    cone = smooth(b_rad, b_rad * 0.35, bd[..., 0]) * (br[..., 1] < 0.75) * barnacle_zone
    crater = smooth(b_rad * 0.42, b_rad * 0.12, bd[..., 0]) * cone
    barnacle_h = (cone * 0.032 - crater * 0.024)

    # Stringy marine algae / moss in tide band
    weed_strand = smooth(0.35, 0.78, spectral(5406, 1.8, 8, 220, (3, 1))) * weed_zone

    h = (
        0.008
        + grain * 0.005 * (1.0 - barnacle_zone * 0.6)
        + barnacle_h
        + weed_strand * 0.004
        + fine * 0.0012
    ).astype(F)

    wood_col = ramp(np.clip(grain * 0.65 + fine * 0.35, 0, 1), (0.0, '#443e34'), (0.55, '#5e5648'), (1.0, '#786e5c'))
    # Darker wet wood below tide line
    wet_wood = smooth(0.32, 0.48, v)
    col = mix(wood_col, hexc('#302c25'), wet_wood * 0.45)
    # Green-brown marine weed line
    weed_col = ramp(fine, (0.0, '#2d3724'), (0.6, '#3f4a35'), (1.0, '#556144'))
    col = mix(col, weed_col, weed_strand * 0.88)
    # Pale calcareous barnacle shells with dark central apertures
    shell_col = ramp(br[..., 2] * 0.5 + fine * 0.5, (0.0, '#96907e'), (0.6, '#b9b3a0'), (1.0, '#d2ccb8'))
    col = mix(col, shell_col, cone * 0.92)
    col = mix(col, hexc('#3b372f'), crater * 0.85)

    rough = np.clip(0.84 - wet_wood * 0.44 + cone * 0.38 - weed_strand * 0.10 + fine * 0.04, 0.32, 0.94).astype(F)
    met = np.zeros_like(h)
    save(out, 'barnacle_post', h, col, rough, met,
         'Timber piling (tiles U only): bare weathered wood above, wet marine weed tide line, calcareous barnacle crust below.',
         1.0, 0.04)


SETS = {
    'driftwood_plank': driftwood_plank,
    'nipa_wall': nipa_wall,
    'sail_striped': sail_striped,
    'barnacle_post': barnacle_post,
}


def render_swatches(scratch_dir):
    import bpy
    from mathutils import Vector
    import sabit_kit as sk

    os.makedirs(scratch_dir, exist_ok=True)
    for name in SETS:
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
        sun.data.energy = 2.8
        sun.rotation_euler = (Vector((0, 0, 0)) - Vector((4, -4, 6))).to_track_quat('-Z', 'Y').to_euler()

        w = bpy.context.scene.world or bpy.data.worlds.new('SwatchWorld')
        bpy.context.scene.world = w
        w.use_nodes = True
        bg = w.node_tree.nodes.get('Background')
        if bg:
            bg.inputs['Color'].default_value = (0.35, 0.37, 0.40, 1.0)
            bg.inputs['Strength'].default_value = 0.6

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
    from PIL import Image, ImageDraw, ImageFont
    boards_dir = os.path.join(TEX_ROOT, 'boards')
    os.makedirs(boards_dir, exist_ok=True)

    def font(sz, bold=False):
        for p in ([r'C:\Windows\Fonts\arialbd.ttf'] if bold else [r'C:\Windows\Fonts\arial.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    f_h1 = font(52, bold=True)
    f_sub = font(24, bold=False)
    f_lbl = font(20, bold=True)

    for name in SETS:
        d = os.path.join(TEX_ROOT, name)
        info = json.load(open(os.path.join(d, f'{name}_info.json')))
        board = Image.new('RGB', (1920, 1080), (34, 37, 42))
        draw = ImageDraw.Draw(board)

        draw.text((54, 36), f"LAOT TEXTURE: {name}", fill=(238, 240, 244), font=f_h1)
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
        draw.text((690, 778), "Cycles GPU Lit Slab (Displaced)", fill=(205, 210, 216), font=f_lbl)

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
