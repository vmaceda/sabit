"""Texture sets for Palawan cove: karst_limestone, coral_sand, bangka_paint, reef_shallow.

    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_palawan_textures.py textures
    blender --background --python-exit-code 1 --python blender/generate_palawan_textures.py -- --swatches <scratch_dir>
    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_palawan_textures.py --boards <scratch_dir>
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


def karst_limestone(out):
    """Fluted karst limestone: vertical solution grooves (5-30 cm), razor ridges, pits, black algae streaks, ochre drips."""
    set_tile(4.0)
    broad = spectral(7101, 2.2, 1, 18)
    mid = spectral(7102, 1.8, 8, 220)
    fine = spectral(7103, 1.0, 90, 1000)

    # Vertical solution flutes (rillenkarren) at two scales (~25 cm & ~8 cm)
    wob_x = (spectral(7104, 2.0, 2, 32) - 0.5) * 0.04
    flute_coarse = np.abs(np.sin(PI2 * (xx * 16.0 + wob_x * 6.0)))  # 0 in groove, 1 on sharp ridge
    flute_fine = np.abs(np.sin(PI2 * (xx * 48.0 + (mid - 0.5) * 0.6)))
    razor = (1.0 - flute_coarse) ** 2.2 * 0.7 + (1.0 - flute_fine) ** 2.0 * 0.3

    # Dissolution pits
    pd, pid = worley(7105, 3800, 0.02)
    pr = np.random.default_rng(7106).random((3800, 2)).astype(F)[pid]
    pit = smooth(0.32, 0.12, pd[..., 0]) * (pr[..., 0] < 0.35)

    # Black algae streaks & ochre mineral drips running vertically (periodic in Y)
    streak_x = spectral(7107, 1.6, 6, 180, (1, 16))
    algae = smooth(0.45, 0.80, streak_x * 0.7 + (1.0 - razor) * 0.3)
    ochre = smooth(0.55, 0.85, spectral(7108, 1.7, 4, 120, (1, 10)) * 0.65 + (0.5 + 0.5 * np.cos(PI2 * yy)) * 0.35) * (1.0 - algae * 0.5)

    h = (
        broad * 0.11
        + razor * 0.18
        + mid * 0.04
        - pit * 0.028
        + fine * 0.008
    ).astype(F)

    rock_col = ramp(np.clip(razor * 0.55 + broad * 0.25 + fine * 0.20, 0, 1),
                    (0.0, '#6e726b'), (0.5, '#8f938c'), (1.0, '#b5b8b0'))
    col = mix(rock_col, hexc('#c2b594'), ochre * 0.65)
    col = mix(col, hexc('#4d504c'), algae * 0.78)
    col = mix(col, hexc('#3b3d39'), pit * 0.65)

    rough = np.clip(0.74 + razor * 0.12 + fine * 0.06 - algae * 0.05, 0.70, 0.93).astype(F)
    met = np.zeros_like(h)
    save(out, 'karst_limestone', h, col, rough, met,
         'Fluted Palawan karst limestone with vertical solution grooves, razor ridges, pits, black algae, and ochre drips.',
         4.0, 0.35)


def coral_sand(out):
    """Bright coral sand with 8 cm wind ripples, broken shell & coral bits, and a damp_mask extra."""
    set_tile(2.0)
    broad = spectral(7201, 2.3, 1, 16)
    mid = spectral(7202, 1.8, 10, 220)
    fine = spectral(7203, 1.0, 120, 1000)

    # Wind ripples ~8 cm apart (2.0 m / 0.08 = 25 cycles)
    phase = (xx * 22.0 + yy * 11.0) + (broad - 0.5) * 2.0 + (mid - 0.5) * 0.5
    ripples = (0.5 + 0.5 * np.sin(PI2 * phase)) ** 1.35

    # Broken shell & coral fragments
    sd, sid = worley(7204, 11000, 0.01)
    sr = np.random.default_rng(7205).random((11000, 3)).astype(F)[sid]
    shell = smooth(0.24, 0.08, sd[..., 0]) * (sr[..., 0] < 0.22)

    h = (broad * 0.008 + ripples * 0.009 + shell * 0.003 + fine * 0.0012).astype(F)
    damp_mask = np.clip(smooth(0.010, 0.002, h) * 0.65 + (1.0 - broad) * 0.35, 0, 1).astype(F)

    col = ramp(np.clip(0.35 + ripples * 0.30 + broad * 0.20 + fine * 0.15, 0, 1),
               (0.0, '#c7b48c'), (0.5, '#e2d3b0'), (1.0, '#efe7d1'))
    col = mix(col, hexc('#f2ece0'), shell * 0.75)

    rough = np.clip(0.76 + (1.0 - ripples) * 0.08 + fine * 0.08 - shell * 0.10, 0.70, 0.94).astype(F)
    met = np.zeros_like(h)
    save(out, 'coral_sand', h, col, rough, met,
         'Bright coral sand with 8 cm wind ripples, crushed shell and coral bits, and a damp_mask extra.',
         2.0, 0.02, {'damp_mask': damp_mask})


def bangka_paint(out):
    """Hand-painted marine ply: cream hull with turquoise stripe, brush strokes, chipped grey wood, salt bloom."""
    set_tile(2.0)
    broad = spectral(7301, 2.2, 2, 24)
    mid = spectral(7302, 1.8, 12, 260)
    fine = spectral(7303, 1.0, 90, 1000)

    brush = spectral(7304, 1.5, 24, 520, (1, 14))
    stripe = smooth(0.34, 0.36, yy) * smooth(0.56, 0.54, yy)
    chip = smooth(0.68, 0.77, broad * 0.55 + mid * 0.45)
    salt = smooth(0.62, 0.85, spectral(7305, 2.0, 3, 100) * 0.6 + (1.0 - yy) * 0.0 + mid * 0.4) * (1.0 - chip * 0.5)

    h = ((1.0 - chip) * (0.002 + brush * 0.0008) + fine * 0.0003).astype(F)

    paint_col = mix(hexc('#d9d3c2'), hexc('#2f7f9a'), stripe)
    paint_col = paint_col * (0.94 + 0.10 * brush[..., None])
    wood_col = ramp(fine, (0.0, '#6e6759'), (1.0, '#8d8474'))
    col = mix(paint_col, wood_col, chip)
    col = mix(col, hexc('#e6e2d8'), salt * 0.32)

    rough = np.clip(0.45 + brush * 0.08 + chip * 0.25 + salt * 0.14, 0.40, 0.78).astype(F)
    met = np.zeros_like(h)
    save(out, 'bangka_paint', h, col, rough, met,
         'Hand-painted marine ply: cream with turquoise stripe, brush marks, chipped grey wood, and salt bloom.',
         2.0, 0.003)


def reef_shallow(out):
    """Shallow coral sea bed: white sand channels weaving between bumpy coral heads and seagrass beds."""
    set_tile(4.0)
    broad = spectral(7401, 2.2, 1, 18)
    mid = spectral(7402, 1.8, 8, 220)
    fine = spectral(7403, 1.0, 90, 1000)

    # Coral heads clustered via worley + broad mask
    cd, cid = worley(7404, 180, 0.05)
    cr = np.random.default_rng(7405).random((180, 3)).astype(F)[cid]
    coral_zone = smooth(0.42, 0.65, broad)
    head = smooth(0.48, 0.18, cd[..., 0]) * coral_zone * (cr[..., 0] > 0.30)

    # Brain/staghorn bump detail on coral heads
    coral_detail = spectral(7406, 1.5, 24, 480)
    seagrass = smooth(0.55, 0.78, spectral(7407, 1.9, 4, 180) * 0.6 + (1.0 - coral_zone) * 0.45) * (1.0 - head)

    h = (
        broad * 0.04
        + head * (0.16 + coral_detail * 0.05)
        + seagrass * 0.015
        + fine * 0.005
    ).astype(F)

    sand_col = ramp(np.clip(broad * 0.5 + fine * 0.5, 0, 1), (0.0, '#b5aa86'), (1.0, '#d7cca8'))
    coral_col = ramp(np.clip(cr[..., 1] * 0.5 + coral_detail * 0.5, 0, 1), (0.0, '#806856'), (0.5, '#9a7b66'), (1.0, '#baa088'))
    col = mix(sand_col, hexc('#586b48'), seagrass * 0.75)
    col = mix(col, coral_col, head)

    rough = np.clip(0.72 + head * 0.15 + seagrass * 0.08 - (1.0 - head) * 0.05, 0.60, 0.92).astype(F)
    met = np.zeros_like(h)
    save(out, 'reef_shallow', h, col, rough, met,
         'Shallow lagoon seabed: sand channels between coral heads and dark seagrass patches.',
         4.0, 0.25)


SETS = {
    'karst_limestone': karst_limestone,
    'coral_sand': coral_sand,
    'bangka_paint': bangka_paint,
    'reef_shallow': reef_shallow,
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
        sun.data.energy = 2.6
        sun.rotation_euler = (Vector((0, 0, 0)) - Vector((4, -4, 6))).to_track_quat('-Z', 'Y').to_euler()

        w = bpy.context.scene.world or bpy.data.worlds.new('SwatchWorld')
        bpy.context.scene.world = w
        w.use_nodes = True
        bg = w.node_tree.nodes.get('Background')
        if bg:
            bg.inputs['Color'].default_value = (0.35, 0.38, 0.42, 1.0)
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

        draw.text((54, 36), f"PALAWAN TEXTURE: {name}", fill=(238, 240, 244), font=f_h1)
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
