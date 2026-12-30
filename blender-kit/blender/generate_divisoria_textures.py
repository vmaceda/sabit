"""Texture sets for Divisoria: tarp_blue, market_floor_wet, jute_sack, corrugated_painted.

    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_divisoria_textures.py textures
    blender.exe -b --factory-startup --python blender/generate_divisoria_textures.py -- --swatches <scratch_dir>
    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_divisoria_textures.py --boards <scratch_dir>
"""
import json
import os
import sys

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

try:
    import generate_textures as t
    from generate_textures import F, N, xx, yy, spectral, worley, smooth, blur, hexc, mix, ramp, save
except ImportError:
    t = None
    F = N = xx = yy = spectral = worley = smooth = blur = hexc = mix = ramp = save = None

PI2 = 2 * np.pi
TEX_ROOT = os.path.join(os.path.dirname(_HERE), 'textures')


def _set_tile(tile_m):
    t.TILE = float(tile_m)
    t.PX = float(tile_m) / N


def _run_down(src, length):
    """Lets rust or moisture streak down the picture over `length` of a tile."""
    k = np.exp(-np.arange(N) / (length * N)).astype(F)
    a = np.fft.irfft(np.fft.rfft(src, axis=0) * np.fft.rfft(k)[:, None], n=N, axis=0)
    return np.clip(a / max(0.02 * N, 1e-6), 0, 1).astype(F)


def tarp_blue(out):
    """Woven plastic tarp: 3 mm weave, folds, sun-faded stripes, hemmed edge & eyelets every 50 cm."""
    _set_tile(2.0)
    broad = spectral(701, 2.3, 1, 18)
    mid = spectral(702, 1.8, 8, 160)
    fine = spectral(703, 1.0, 90, 900)

    # 3 mm woven polyethylene strips (~666 per 2.0 m)
    wx = np.sin(PI2 * xx * 320.0)
    wy = np.sin(PI2 * yy * 320.0)
    weave = 0.5 + 0.25 * wx + 0.25 * wy

    # Periodic soft folds & sun-faded stripes
    fold = 0.5 + 0.5 * np.sin(PI2 * (xx * 2.0 + yy * 1.0 + (broad - 0.5) * 0.6))
    stripe = 0.5 + 0.5 * np.cos(PI2 * xx * 6.0)
    fade = smooth(0.42, 0.78, broad * 0.6 + mid * 0.4)

    # Periodic hemmed border & eyelets every 50 cm (4 per 2.0 m) along yy~0/1 band
    hem = smooth(0.05, 0.02, np.minimum(yy, 1.0 - yy))
    ex = ((xx * 4.0 + 0.5) % 1.0) - 0.5
    ey = np.minimum(yy, 1.0 - yy) - 0.025
    er = np.hypot(ex / 4.0, ey) * 2.0
    eyelet_ring = smooth(0.018, 0.013, er) * smooth(0.007, 0.011, er)

    h = (0.0032 * fold + 0.0014 * weave + 0.0010 * hem + 0.0008 * eyelet_ring + 0.0004 * fine).astype(F)

    col = ramp(np.clip(0.5 * broad + 0.3 * stripe + 0.2 * fine, 0, 1),
               (0.0, '#17406f'), (0.5, '#2560a8'), (1.0, '#5d8dc4'))
    col = mix(col, hexc('#5d8dc4'), fade * 0.45)
    col = mix(col, hexc('#17406f'), (1.0 - weave) * 0.18)
    col = mix(col, hexc('#8e949a'), eyelet_ring * 0.90)

    rough = np.clip(0.36 + 0.14 * fade + 0.08 * (1.0 - weave) + 0.04 * mid - 0.12 * eyelet_ring, 0.28, 0.62).astype(F)
    metal = np.clip(eyelet_ring * 0.85, 0.0, 0.90).astype(F)
    save(out, 'tarp_blue', h, col, rough, metal,
         'Woven plastic tarp, 3 mm weave, folds, sun-faded stripes, hemmed edge with eyelets every 50 cm.',
         extra={'eyelet_mask': eyelet_ring})


def market_floor_wet(out):
    """Trowelled concrete floor with wet film, fish scale glitter, vegetable stains, drain groove, puddle mask."""
    _set_tile(2.0)
    broad = spectral(711, 2.3, 1, 24)
    mid = spectral(712, 1.8, 10, 200)
    fine = spectral(713, 1.0, 90, 900)

    # Seamless drain groove running vertically around xx = 0.5
    groove = smooth(0.032, 0.008, np.abs(xx - 0.5))
    # Trowel sweep arc + standing puddle mask
    trowel = 0.5 + 0.5 * np.sin(PI2 * (xx * 3.0 + yy * 2.0 + mid * 0.35))
    puddle = smooth(0.44, 0.62, 0.55 * broad + 0.25 * (1.0 - groove) + 0.20 * groove + 0.15 * mid)

    # Vegetable / organic market stains
    veg_stain = smooth(0.58, 0.78, spectral(714, 2.1, 3, 60) * 0.65 + mid * 0.35)

    # Tiny iridescent/pale fish-scale specks
    d_sc, id_sc = worley(715, 2200, 0.01)
    keep = np.random.default_rng(716).random((2200, 2)).astype(F)[id_sc]
    scale = smooth(0.22, 0.09, d_sc[..., 0]) * (keep[..., 0] < 0.14)

    h = (0.005 * broad + 0.002 * mid + 0.0012 * fine + 0.0008 * trowel - 0.008 * groove).astype(F)

    col = ramp(np.clip(0.45 * broad + 0.35 * mid + 0.20 * fine, 0, 1),
               (0.0, '#3a3b3a'), (0.5, '#5a5a56'), (1.0, '#77736a'))
    col = mix(col, hexc('#455238'), veg_stain * 0.35)
    col = mix(col, hexc('#2a2c2b'), puddle * 0.42)
    col = mix(col, hexc('#9ea6a8'), scale * 0.75)

    rough = np.clip(0.76 - 0.60 * puddle + 0.08 * fine - 0.35 * scale, 0.10, 0.85).astype(F)
    metal = np.zeros_like(h)
    save(out, 'market_floor_wet', h, col, rough, metal,
         'Trowelled concrete floor with wet film, fish scale glitter, vegetable stains and a drain groove.',
         extra={'puddle_mask': puddle})


def jute_sack(out):
    """Coarse jute weave: 2.5 mm threads (240 per 0.6 m), broken fibres, dusty flour patches."""
    _set_tile(0.6)
    broad = spectral(721, 2.2, 1, 18)
    mid = spectral(722, 1.8, 12, 220)
    fine = spectral(723, 1.0, 90, 900)

    # Coarse basketweave: 120 warp & weft pairs per 0.6 m tile
    wx = np.sin(PI2 * xx * 120.0 + (mid - 0.5) * 0.4)
    wy = np.sin(PI2 * yy * 120.0 + (broad - 0.5) * 0.4)
    over = 0.5 + 0.5 * np.sin(PI2 * (xx * 60.0 + yy * 60.0))
    thread = np.maximum(wx * over, wy * (1.0 - over)) * 0.5 + 0.5
    fuzz = smooth(0.55, 0.85, fine) * (0.4 + 0.6 * mid)
    flour = smooth(0.58, 0.76, 0.6 * broad + 0.4 * mid)

    h = (0.0024 * thread + 0.0009 * broad + 0.0005 * fuzz).astype(F)

    col = ramp(np.clip(0.45 * thread + 0.35 * broad + 0.20 * mid, 0, 1),
               (0.0, '#7c6240'), (0.55, '#a98a5c'), (1.0, '#cbb68c'))
    col = mix(col, hexc('#cbb68c'), flour * 0.58)
    col = mix(col, hexc('#6b5336'), (1.0 - thread) * 0.35)

    rough = np.clip(0.86 + 0.06 * fine + 0.04 * flour - 0.03 * thread, 0.82, 0.96).astype(F)
    metal = np.zeros_like(h)
    save(out, 'jute_sack', h, col, rough, metal,
         'Coarse jute weave, 2.5 mm threads, broken fibres, dusty flour patches.')


def corrugated_painted(out):
    """Painted corrugated steel sheet: 76 mm pitch, screws every third ridge with rust runs, dents."""
    _set_tile(2.0)
    broad = spectral(731, 2.2, 1, 22)
    mid = spectral(732, 1.8, 10, 200)
    fine = spectral(733, 1.0, 90, 900)

    # 27 corrugations across 2.0 m (~74 mm pitch)
    ridge = 0.5 + 0.5 * np.sin(PI2 * xx * 27.0)
    dent = smooth(0.66, 0.82, spectral(734, 2.0, 3, 28)) * (broad - 0.5) * 0.006

    # Screws every 3rd ridge (9 per 2.0 m) across 3 horizontal purlin rows
    sx = ((xx * 9.0 + 0.75) % 1.0) - 0.5
    sy = ((yy * 3.0 + 0.5) % 1.0) - 0.5
    screw = smooth(0.020, 0.008, np.hypot(sx / 9.0, sy / 3.0) * 2.0)
    rust_run = np.clip(_run_down(screw * 1.4, 0.22), 0, 1) * (0.45 + 0.55 * mid)
    peel = smooth(0.56, 0.74, 0.55 * broad + 0.45 * mid)

    h = (0.015 * ridge + 0.002 * screw + 0.0012 * rust_run * fine + dent).astype(F)

    paint = ramp(np.clip(0.5 * broad + 0.3 * mid + 0.2 * fine, 0, 1),
                 (0.0, '#3e5e70'), (0.5, '#4f7488'), (1.0, '#6a8d9e'))
    steel = ramp(fine, (0.0, '#869094'), (1.0, '#a3adb0'))
    rust = ramp(mid, (0.0, '#5a3420'), (0.6, '#7a4a30'), (1.0, '#965c3b'))

    col = mix(paint, steel, peel * 0.55)
    col = mix(col, rust, np.clip(rust_run * 0.85 + smooth(0.66, 0.82, mid) * peel * 0.4, 0, 1))
    col = mix(col, hexc('#a3adb0'), screw * 0.85)

    rough = np.clip(0.46 + 0.14 * peel + 0.24 * rust_run + 0.06 * fine - 0.12 * screw, 0.38, 0.84).astype(F)
    metal = np.clip(0.25 + 0.55 * peel * (1.0 - rust_run * 0.7) + 0.65 * screw, 0.0, 0.90).astype(F)
    save(out, 'corrugated_painted', h, col, rough, metal,
         'Painted corrugated sheet, 76 mm pitch, screws every third ridge with rust runs, dents.')


SETS = {
    'tarp_blue': tarp_blue,
    'market_floor_wet': market_floor_wet,
    'jute_sack': jute_sack,
    'corrugated_painted': corrugated_painted,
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
        slab.data.materials.append(sk.pbr(name, relief='displace', weather=0.0, relief_scale=1.0))

        bpy.ops.object.light_add(type='SUN', location=(4, -4, 6))
        sun = bpy.context.object
        sun.data.energy = 3.8
        sun.rotation_euler = (Vector((0, 0, 0)) - Vector((4, -4, 6))).to_track_quat('-Z', 'Y').to_euler()

        w = bpy.context.scene.world or bpy.data.worlds.new('SwatchWorld')
        bpy.context.scene.world = w
        w.use_nodes = True
        bg = w.node_tree.nodes.get('Background')
        if bg:
            bg.inputs['Color'].default_value = (0.35, 0.38, 0.42, 1.0)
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
    from PIL import Image, ImageDraw, ImageFont

    boards_dir = os.path.join(TEX_ROOT, 'boards')
    os.makedirs(boards_dir, exist_ok=True)

    def font(sz, bold=False):
        for p in ([r'C:\Windows\Fonts\arialbd.ttf'] if bold else [r'C:\Windows\Fonts\arial.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    f_h1, f_sub, f_lbl = font(52, True), font(24), font(20, True)

    for name in SETS:
        d = os.path.join(TEX_ROOT, name)
        info = json.load(open(os.path.join(d, f'{name}_info.json')))
        board = Image.new('RGB', (1920, 1080), (34, 37, 42))
        draw = ImageDraw.Draw(board)

        draw.text((54, 36), f"DIVISORIA TEXTURE: {name}", fill=(238, 240, 244), font=f_h1)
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
            im = Image.open(os.path.join(d, fname))
            if im.mode.startswith('I'):
                arr = np.asarray(im, dtype=np.float32)
                arr = np.clip((arr - arr.min()) / max(arr.max() - arr.min(), 1e-6) * 255, 0, 255).astype(np.uint8)
                im = Image.fromarray(arr).convert('RGB')
            else:
                im = im.convert('RGB')
            board.paste(im.resize((sz, sz), Image.Resampling.LANCZOS), (px, py))
            draw.text((px, py + sz + 8), lbl, fill=(195, 200, 208), font=f_lbl)

        out_board = os.path.join(boards_dir, f'{name}_board.jpg')
        board.save(out_board, quality=94, subsampling=0)
        print('Saved:', out_board, flush=True)


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--' in args:
        args = args[args.index('--') + 1:]
    if args and args[0] == '--swatches':
        render_swatches(args[1])
    elif args and args[0] == '--boards':
        make_boards(args[1])
    else:
        out_dir = args[0] if args else TEX_ROOT
        which = args[1:] if len(args) > 1 else list(SETS)
        for name in which:
            print(f'Generating {name}...', flush=True)
            SETS[name](out_dir)
