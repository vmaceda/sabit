"""Texture sets for Cordillera rice terraces: terrace_stone, paddy_water_mud, thatch_cogon, rice_seedling.

    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_terraces_textures.py textures
    blender --background --python-exit-code 1 --python blender/generate_terraces_textures.py -- --swatches <scratch_dir>
    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_terraces_textures.py --boards <scratch_dir>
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
    from PIL import Image, ImageDraw
    from scipy import ndimage as nd
    import generate_textures as t
    from generate_textures import F, N, xx, yy, spectral, worley, smooth, blur, warp, erosion, hexc, mix, ramp, save

PI2 = 2 * math.pi


def set_tile(m):
    t.TILE = float(m)
    t.PX = t.TILE / N


def terrace_stone(out):
    """Dry-stacked rounded river stone (15-40 cm), moss on top faces, fine ferns in joints, seepage streaks."""
    set_tile(2.0)
    d, ids = worley(6101, 56, 0.045)
    r = np.random.default_rng(6102).random((56, 4)).astype(F)[ids]
    broad = spectral(6103, 2.2, 1, 20)
    mid = spectral(6104, 1.8, 8, 220)
    fine = spectral(6105, 1.0, 90, 1000)

    # Rounded river cobble cushions with deep dry-stacked joints
    edge = d[..., 1] - d[..., 0] + (mid - 0.5) * 0.08
    stone = smooth(0.03, 0.16, edge)
    dome = np.sqrt(np.clip(edge / 0.35, 0.0, 1.0)) * stone

    # Seepage streaks running down the wall from joints
    joint = 1.0 - stone
    seep_src = joint * smooth(0.45, 0.80, spectral(6106, 1.6, 4, 160, (1, 10)))
    k = np.exp(-np.arange(N) / (0.14 * N)).astype(F)
    seep = np.clip((np.fft.irfft(np.fft.rfft(seep_src, axis=0) * np.fft.rfft(k)[:, None], n=N, axis=0) / (0.025 * N)), 0, 1).astype(F)

    # Moss & fine fern tufts tucked in joints and upper stone shoulders
    moss = smooth(0.48, 0.78, joint * 0.55 + spectral(6107, 2.0, 3, 180) * 0.55 + seep * 0.35)

    h = (
        dome * (0.068 + r[..., 0] * 0.018)
        + mid * 0.008 * stone
        + moss * 0.005
        + fine * 0.002
    ).astype(F)

    stone_col = ramp(np.clip(r[..., 1] * 0.5 + mid * 0.3 + fine * 0.2, 0, 1),
                     (0.0, '#6c6659'), (0.5, '#8b8372'), (1.0, '#a59c88'))
    col = mix(hexc('#3d382e'), stone_col, stone)
    col = mix(col, hexc('#454a34'), seep * 0.55)
    col = mix(col, ramp(fine, (0.0, '#445032'), (1.0, '#6e7b4f')), moss * 0.85)

    rough = np.clip(0.84 - seep * 0.42 + moss * 0.08 + fine * 0.06 - stone * 0.08, 0.36, 0.94).astype(F)
    met = np.zeros_like(h)
    save(out, 'terrace_stone', h, col, rough, met,
         'Dry-stacked rounded Cordillera river stone with mossy joints, seepage streaks, and weathered faces.',
         2.0, 0.09)


def paddy_water_mud(out):
    """Flooded paddy bed: soft mud with foot holes, water rills, algae film, and water_mask extra."""
    set_tile(3.0)
    broad = spectral(6201, 2.4, 1, 16)
    mid = spectral(6202, 1.9, 6, 160)
    fine = spectral(6203, 1.0, 80, 900)
    er, carve = erosion(broad * 0.75 + 0.3 * mid, 4, 7, 0.32, 6204)
    rill = np.clip(-carve * 2.4, 0, 1)

    # Boot/foot depressions in mud
    fp = np.zeros_like(xx)
    rng = np.random.default_rng(6205)
    for _ in range(10):
        cx, cy = rng.uniform(0.08, 0.92), rng.uniform(0.08, 0.92)
        dx = ((xx - cx + 0.5) % 1.0 - 0.5) * 3.0
        dy = ((yy - cy + 0.5) % 1.0 - 0.5) * 3.0
        fp = np.maximum(fp, smooth(0.11, 0.05, np.hypot(dx * 1.4, dy)))

    h = (broad * 0.014 - rill * 0.008 - fp * 0.010 + mid * 0.004 + fine * 0.001).astype(F)
    water_mask = np.clip(smooth(0.012, 0.003, h) + fp * 0.7 + rill * 0.5, 0, 1).astype(F)
    algae = smooth(0.55, 0.80, spectral(6206, 2.0, 3, 140) * 0.65 + water_mask * 0.45)

    mud_col = ramp(np.clip(broad * 0.4 + mid * 0.4 + fine * 0.2, 0, 1),
                   (0.0, '#4c4a34'), (0.5, '#6f5c44'), (1.0, '#8c7a5c'))
    col = mix(mud_col, hexc('#495c3a'), algae * 0.65)
    col = mix(col, hexc('#3b372b'), water_mask * 0.35)

    # Very smooth where water stands, rougher on exposed mud ridges
    rough = np.clip(0.76 - water_mask * 0.62 + algae * 0.08 + fine * 0.04, 0.12, 0.84).astype(F)
    met = np.zeros_like(h)
    save(out, 'paddy_water_mud', h, col, rough, met,
         'Flooded rice paddy bed: soft mud with foot holes, rills, algae film, and standing water mask.',
         3.0, 0.025, {'water_mask': water_mask})


def thatch_cogon(out):
    """Cogon grass thatch in overlapping 25 cm courses with bent stems and grey weathered tips."""
    set_tile(2.0)
    rows = 8  # 2.0 m / 8 = 25 cm courses
    wob = (spectral(6301, 2.0, 3, 60) - 0.5) * 0.045
    py = (yy + wob) * rows
    rid = np.floor(py).astype(int) % rows
    fy = py - np.floor(py)

    stems = spectral(6302, 1.3, 28, 700, (18, 1))
    bent = spectral(6303, 1.8, 10, 180, (6, 1))
    fine = spectral(6304, 1.0, 90, 1000)
    r = np.random.default_rng(6305).random((rows, 2)).astype(F)[rid]

    tip = smooth(0.65, 0.98, fy)
    under = smooth(0.18, 0.0, fy)
    h = ((1.0 - fy * 0.65) * 0.028 + stems * 0.016 + bent * 0.004 + fine * 0.002).astype(F)

    val = np.clip(0.28 + r[..., 0] * 0.20 + stems * 0.34 + fine * 0.18 - under * 0.35, 0, 1)
    col = ramp(val, (0.0, '#7b6640'), (0.55, '#a88a52'), (1.0, '#c9b27a'))
    # Grey weathered tips
    col = mix(col, hexc('#9e9584'), tip * 0.45)
    col = mix(col, hexc('#4d4129'), under * 0.65)

    rough = np.clip(0.86 + stems * 0.05 + fine * 0.04, 0.84, 0.95).astype(F)
    met = np.zeros_like(h)
    save(out, 'thatch_cogon', h, col, rough, met,
         'Thick cogon grass thatch in 25 cm overlapping courses with bent stems and grey weathered tips.',
         2.0, 0.05)


def rice_seedling(out):
    """Leaf cards with alpha: 8 clumps of 20 cm rice seedlings on a 2K image (alpha=true, tiles=false)."""
    set_tile(2.0)
    im = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    rng = np.random.default_rng(6401)
    cols_pal = [np.array([91, 131, 48]), np.array([127, 166, 63]), np.array([181, 200, 106])]

    # 8 clump variants arranged in 4x2 grid
    for ci in range(8):
        gx, gy = ci % 4, ci // 4
        cx = int((gx + 0.5) * (N / 4))
        cy = int((gy + 0.88) * (N / 2))
        for _ in range(26):
            ang = rng.uniform(-0.62, 0.62)
            length = rng.uniform(0.28, 0.42) * (N / 2)
            bend = rng.uniform(-0.35, 0.35)
            w0 = rng.uniform(5, 9)
            base_c = cols_pal[rng.integers(0, 3)] * rng.uniform(0.85, 1.12)
            pts_l, pts_r = [], []
            for s in range(10):
                u = s / 9.0
                px = cx + math.sin(ang + bend * u) * length * u
                py = cy - math.cos(ang * 0.6) * length * u
                hw = w0 * (1.0 - 0.82 * u)
                pts_l.append((px - hw, py))
                pts_r.append((px + hw, py))
            poly = pts_l + pts_r[::-1]
            c_tup = tuple(np.clip(base_c, 30, 235).astype(int)) + (255,)
            draw.polygon(poly, fill=c_tup)

    arr = np.asarray(im).copy()
    alpha = arr[..., 3].astype(F) / 255.0
    ok = arr[..., 3] > 180
    idx = nd.distance_transform_edt(~ok, return_distances=False, return_indices=True)
    arr[..., :3] = arr[idx[0], idx[1], :3]

    d = os.path.join(out, 'rice_seedling')
    os.makedirs(d, exist_ok=True)
    Image.fromarray(arr).save(os.path.join(d, 'rice_seedling_basecolor_alpha.png'))
    Image.fromarray(arr[..., :3]).save(os.path.join(d, 'rice_seedling_basecolor.jpg'), quality=94)
    rough = np.clip(0.56 + spectral(6402, 1.8, 12, 300) * 0.12, 0.50, 0.70).astype(F)
    Image.fromarray((rough * 255).astype(np.uint8)).save(os.path.join(d, 'rice_seedling_roughness.jpg'), quality=94)
    Image.fromarray(np.full((N, N), 240, dtype=np.uint8)).save(os.path.join(d, 'rice_seedling_ao.jpg'), quality=94)
    Image.fromarray(np.zeros((N, N), dtype=np.uint8)).save(os.path.join(d, 'rice_seedling_metallic.jpg'), quality=94)
    Image.fromarray(np.full((N, N), 32768, dtype=np.uint16)).save(os.path.join(d, 'rice_seedling_height.png'))
    n_gl = np.dstack([np.full((N, N), 128, dtype=np.uint8),
                      np.clip(128 + (alpha - 0.5) * 28, 100, 155).astype(np.uint8),
                      np.full((N, N), 255, dtype=np.uint8)])
    Image.fromarray(n_gl).save(os.path.join(d, 'rice_seedling_normal_gl.png'))
    json.dump({'tile_m': 2.0, 'height_m': 0.0, 'alpha': True, 'tiles': False,
               'note': 'Rice seedling cards with alpha (8 clump variants).'},
              open(os.path.join(d, 'rice_seedling_info.json'), 'w'), indent=2)
    print('rice_seedling cover', round(float((arr[..., 3] > 127).mean()), 2), 'rough', round(float(rough.mean()), 2))


SETS = {
    'terrace_stone': terrace_stone,
    'paddy_water_mud': paddy_water_mud,
    'thatch_cogon': thatch_cogon,
    'rice_seedling': rice_seedling,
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
        if name == 'rice_seedling':
            mat = bpy.data.materials.new(name)
            mat.use_nodes = True
            b = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
            img = bpy.data.images.load(os.path.join(TEX_ROOT, name, f'{name}_basecolor_alpha.png'), check_existing=True)
            tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
            tex.image = img
            mat.node_tree.links.new(tex.outputs['Color'], b.inputs['Base Color'])
            mat.node_tree.links.new(tex.outputs['Alpha'], b.inputs['Alpha'])
        else:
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

        draw.text((54, 36), f"TERRACES TEXTURE: {name}", fill=(238, 240, 244), font=f_h1)
        draw.text((56, 100), f"Tile: {info['tile_m']} m  |  Relief: {info['height_m'] * 1000:.0f} mm  |  {info['note']}", fill=(176, 182, 190), font=f_sub)

        bc = Image.open(os.path.join(d, f'{name}_basecolor.jpg')).convert('RGB').resize((200, 200), Image.Resampling.LANCZOS)
        tile3 = Image.new('RGB', (600, 600))
        for r in range(3):
            for c in range(3):
                tile3.paste(bc, (c * 200, r * 200))
        board.paste(tile3, (54, 165))
        draw.text((54, 778), "3x3 Tiling / Card Sheet (Base Color)", fill=(205, 210, 216), font=f_lbl)

        sw = Image.open(os.path.join(scratch_dir, f'{name}_swatch.jpg')).convert('RGB').resize((600, 600), Image.Resampling.LANCZOS)
        board.paste(sw, (690, 165))
        draw.text((690, 778), "Cycles GPU Lit Slab", fill=(205, 210, 216), font=f_lbl)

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
