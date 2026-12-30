"""Texture sets for Binondo and Escolta: deco_plaster, painted_shutter, canal_mud, glazed_tile.

    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_binondo_textures.py textures
    blender.exe -b --factory-startup --python blender/generate_binondo_textures.py -- --swatches <scratch_dir>
    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_binondo_textures.py --boards <scratch_dir>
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
    from generate_textures import F, N, xx, yy, spectral, worley, smooth, blur, erosion, hexc, mix, ramp, save
except ImportError:
    t = None
    F = N = xx = yy = spectral = worley = smooth = blur = erosion = hexc = mix = ramp = save = None

PI2 = 2 * np.pi
TEX_ROOT = os.path.join(os.path.dirname(_HERE), 'textures')


def _set_tile(tile_m):
    t.TILE = float(tile_m)
    t.PX = float(tile_m) / N


def _run_down(src, length):
    """Lets moisture/soot streaks run down the picture over `length` of a tile."""
    k = np.exp(-np.arange(N) / (length * N)).astype(F)
    a = np.fft.irfft(np.fft.rfft(src, axis=0) * np.fft.rfft(k)[:, None], n=N, axis=0)
    return np.clip(a / max(0.02 * N, 1e-6), 0, 1).astype(F)


def deco_plaster(out):
    """1930s Escolta painted art deco render: fluted bands, hairline cracks, soot under ledges, chipped coats."""
    _set_tile(3.0)
    broad = spectral(601, 2.3, 1, 24)
    mid = spectral(602, 1.9, 8, 180)
    fine = spectral(603, 1.1, 80, 900)

    # Vertical art-deco fluting (24 flutes per 3 m = 12.5 cm pitch) + stepped horizontal dado band
    flute = 0.5 + 0.5 * np.cos(PI2 * xx * 24.0)
    flute_mask = smooth(0.18, 0.24, yy) * smooth(0.88, 0.82, yy)
    ledge = smooth(0.15, 0.17, yy) * smooth(0.20, 0.18, yy)

    # Hairline stucco cracks from Worley cell boundaries
    d_crack, _ = worley(604, 140, 0.035)
    crack_dist = np.abs(d_crack[..., 1] - d_crack[..., 0])
    crack = smooth(0.028, 0.004, crack_dist) * smooth(0.45, 0.72, spectral(605, 1.8, 3, 60))

    # Chipped outer paint revealing two older coats beneath (#d2c3a6 cream over #8f7d66 warm taupe)
    chip_field = 0.55 * spectral(606, 2.1, 4, 90) + 0.45 * mid
    chip_outer = smooth(0.66, 0.71, chip_field)
    chip_deep = smooth(0.76, 0.80, chip_field)

    # Soot & rain drip below the horizontal ledge
    drip_src = ledge * smooth(0.35, 0.78, spectral(607, 1.6, 5, 180, (1, 10)))
    drip = _run_down(drip_src, 0.18) * (0.4 + 0.6 * spectral(608, 1.5, 8, 320, (1, 14)))

    h = (
        0.0055 * flute * flute_mask
        + 0.0030 * ledge
        + 0.0020 * broad
        + 0.0009 * fine
        - 0.0028 * crack
        - 0.0018 * chip_outer
        - 0.0016 * chip_deep
    ).astype(F)

    col = ramp(np.clip(0.45 * broad + 0.35 * mid + 0.20 * fine, 0, 1),
               (0.0, '#a69277'), (0.45, '#b9a58a'), (0.85, '#c7b599'), (1.0, '#d2c3a6'))
    col = mix(col, hexc('#d2c3a6'), chip_outer * 0.75)
    col = mix(col, hexc('#8f7d66'), chip_deep * 0.85)
    col = mix(col, hexc('#5f5242'), np.clip(crack * 0.65 + drip * 0.55, 0, 1))

    rough = np.clip(0.76 + 0.10 * mid + 0.06 * fine + 0.05 * chip_outer - 0.04 * (1 - chip_outer) * flute, 0.72, 0.94).astype(F)
    metal = np.zeros_like(h)
    save(out, 'deco_plaster', h, col, rough, metal,
         'Painted art deco render, 1930s: shallow fluted bands, hairline cracks, soot under ledges, two old paint coats showing at chips.')


def painted_shutter(out):
    """Roll-down steel shutter, 8 cm slats, jade paint worn to primer at hand height, rust from bottom rail up."""
    _set_tile(2.0)
    broad = spectral(611, 2.2, 2, 30)
    mid = spectral(612, 1.8, 10, 220)
    fine = spectral(613, 1.0, 90, 1000)

    # 25 interlocking 8 cm slats across 2.0 m
    slat_phase = (yy * 25.0) % 1.0
    slat_crown = np.sin(np.pi * np.clip((slat_phase - 0.08) / 0.84, 0, 1))
    slat_seam = smooth(0.09, 0.02, slat_phase) + smooth(0.91, 0.98, slat_phase)
    # Subtle vertical lock-seam ribs
    rib = smooth(0.015, 0.003, np.minimum(np.abs(xx - 0.04), np.abs(xx - 0.96)))

    # Periodic wear & rust bands so top/bottom edges (yy=0 and yy=1) wrap seamlessly
    hand_band = (0.5 - 0.5 * np.cos(PI2 * (yy - 0.08))) ** 2
    wear_noise = 0.6 * mid + 0.4 * broad
    primer_mask = smooth(0.52, 0.66, wear_noise + 0.35 * hand_band)
    bare_steel = smooth(0.68, 0.80, wear_noise + 0.40 * hand_band + 0.15 * slat_crown)
    rust_band = (0.5 - 0.5 * np.cos(PI2 * (yy + 0.05))) ** 3
    bottom_rust = smooth(0.45, 0.75, rust_band * 0.75 + 0.35 * mid + 0.25 * slat_seam)

    h = (
        0.022 * slat_crown
        - 0.006 * slat_seam
        + 0.004 * rib
        + 0.0012 * mid * (1 - bare_steel * 0.5)
        + 0.0018 * bottom_rust * fine
    ).astype(F)

    jade = ramp(np.clip(0.5 * broad + 0.3 * mid + 0.2 * fine, 0, 1),
                (0.0, '#23564b'), (0.5, '#2f6d5f'), (1.0, '#3e8474'))
    primer = ramp(mid, (0.0, '#5a3b2c'), (0.6, '#6f4a38'), (1.0, '#855b46'))
    steel = ramp(fine, (0.0, '#727674'), (0.5, '#8c8f8d'), (1.0, '#a7aaa8'))
    rust = ramp(mid, (0.0, '#4f2c1c'), (0.5, '#733e25'), (1.0, '#925132'))

    col = mix(jade, primer, primer_mask * 0.85)
    col = mix(col, steel, bare_steel * 0.88)
    col = mix(col, rust, bottom_rust * 0.85)
    col = mix(col, hexc('#1d2724'), np.clip(slat_seam * 0.55, 0, 1))

    rough = np.clip(0.48 + 0.12 * mid - 0.14 * bare_steel + 0.26 * bottom_rust + 0.10 * primer_mask, 0.34, 0.86).astype(F)
    metal = np.clip(0.12 + 0.75 * bare_steel * (1 - bottom_rust * 0.7), 0.0, 0.92).astype(F)
    save(out, 'painted_shutter', h, col, rough, metal,
         'Roll-down steel shutter, 8 cm slats, jade paint worn to primer at hand height, rust from the bottom rail up.')


def canal_mud(out):
    """Tidal silt on the canal wall: slick below the water mark, cracked above it, rill channels, small shells."""
    _set_tile(2.0)
    broad = spectral(621, 2.3, 1, 24)
    mid = spectral(622, 1.8, 8, 180)
    fine = spectral(623, 1.0, 80, 900)

    # Periodic tidal silt wetness band so top/bottom edges tile seamlessly
    tidal = 0.5 - 0.5 * np.cos(PI2 * yy) + (broad - 0.5) * 0.35 + (mid - 0.5) * 0.12
    wet_mask = smooth(0.38, 0.62, tidal)
    dry_mask = 1.0 - wet_mask

    # Mud desiccation cracks above the waterline
    d_mud, _ = worley(624, 190, 0.04)
    crack = smooth(0.055, 0.012, d_mud[..., 1] - d_mud[..., 0]) * dry_mask

    # Vertical rill channels carved by receding tidal water
    _, carve = erosion(broad * 0.65 + 0.35 * spectral(625, 2.0, 3, 45, (3, 1)), 4, 8, 0.30, 626)
    rill = np.clip(-carve * 2.8, 0, 1)

    # Small embedded shell specks
    d_sh, id_sh = worley(627, 1600, 0.015)
    keep = np.random.default_rng(628).random((1600, 2)).astype(F)[id_sh]
    shell = smooth(0.24, 0.10, d_sh[..., 0]) * (keep[..., 0] < 0.22) * (0.4 + 0.6 * wet_mask)

    h = (
        0.016 * broad
        + 0.008 * mid
        + 0.003 * fine
        - 0.011 * rill
        - 0.009 * crack
        + 0.0025 * shell
    ).astype(F)

    col_dry = ramp(np.clip(0.5 * broad + 0.3 * mid + 0.2 * fine, 0, 1),
                   (0.0, '#4d4435'), (0.5, '#5b5140'), (0.85, '#726650'), (1.0, '#857a5f'))
    col_wet = ramp(np.clip(0.5 * mid + 0.5 * fine, 0, 1),
                   (0.0, '#2e2c23'), (0.5, '#3d3a2e'), (1.0, '#4d4738'))
    col = mix(col_dry, col_wet, wet_mask)
    col = mix(col, hexc('#29261e'), np.clip(crack * 0.7 + rill * 0.35, 0, 1))
    col = mix(col, hexc('#9f947c'), shell * 0.85)

    rough = np.clip(0.76 - 0.54 * wet_mask + 0.10 * crack + 0.08 * fine, 0.18, 0.88).astype(F)
    metal = np.zeros_like(h)
    save(out, 'canal_mud', h, col, rough, metal,
         'Tidal silt on the canal wall: slick below the water mark, cracked above it, rill channels, small shells.')


def glazed_tile(out):
    """Glazed oxblood barrel roof tile, crazed on the crowns with moss in the valleys."""
    _set_tile(1.6)
    broad = spectral(631, 2.2, 2, 28)
    mid = spectral(632, 1.7, 10, 200)
    fine = spectral(633, 1.0, 90, 900)

    # 8 barrel columns across 1.6 m (20 cm pitch), 6 stepped courses down 1.6 m (~26.7 cm course)
    u = (xx * 8.0 + (mid - 0.5) * 0.03) % 1.0
    v = (yy * 6.0 + (broad - 0.5) * 0.02) % 1.0
    barrel = np.sin(np.pi * u) ** 1.5
    valley = 1.0 - barrel
    course_lip = smooth(0.04, 0.12, v) * smooth(0.26, 0.12, v)
    step_slope = smooth(0.04, 0.16, v) * (1.0 - smooth(0.16, 0.96, v)) * 0.38

    # Glaze crazing hairline network
    d_cr, _ = worley(634, 420, 0.02)
    craze = smooth(0.03, 0.005, d_cr[..., 1] - d_cr[..., 0])

    # Worn glaze on exposed crowns + damp moss in shaded valleys
    crown_wear = smooth(0.55, 0.85, barrel) * smooth(0.45, 0.72, broad * 0.6 + mid * 0.4)
    moss = smooth(0.48, 0.82, valley * 0.75 + 0.35 * mid + 0.25 * course_lip)

    h = (
        0.034 * barrel
        + 0.014 * step_slope
        - 0.005 * course_lip
        + 0.0018 * mid * moss
        - 0.0012 * craze
    ).astype(F)

    glaze = ramp(np.clip(0.5 * broad + 0.3 * mid + 0.2 * fine, 0, 1),
                 (0.0, '#6e231d'), (0.45, '#8f2c23'), (0.85, '#a3352b'), (1.0, '#b54135'))
    worn = hexc('#78342a')
    col = mix(glaze, worn, crown_wear * 0.65)
    col = mix(col, hexc('#4b1a15'), craze * 0.45)
    col = mix(col, ramp(mid, (0.0, '#3e4c2b'), (1.0, '#51603a')), moss * 0.78)

    rough = np.clip(0.14 + 0.08 * craze + 0.16 * crown_wear + 0.48 * moss + 0.04 * fine, 0.10, 0.76).astype(F)
    metal = np.zeros_like(h)
    save(out, 'glazed_tile', h, col, rough, metal,
         'Barrel roof tile, oxblood glaze crazed and lost on the crowns, moss in the valleys.')


SETS = {
    'deco_plaster': deco_plaster,
    'painted_shutter': painted_shutter,
    'canal_mud': canal_mud,
    'glazed_tile': glazed_tile,
}


def render_swatches(scratch_dir):
    """Renders 640x640 Cycles GPU lit slab swatches for each Binondo texture set."""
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
    """Composes 1920x1080 dark-slate boards in textures/boards/<name>_board.jpg."""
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

        draw.text((54, 36), f"BINONDO TEXTURE: {name}", fill=(238, 240, 244), font=f_h1)
        draw.text((56, 100), f"Tile: {info['tile_m']} m  |  Relief: {info['height_m'] * 1000:.0f} mm  |  {info['note']}", fill=(176, 182, 190), font=f_sub)

        # Left: 3x3 tiled basecolor (600x600)
        bc = Image.open(os.path.join(d, f'{name}_basecolor.jpg')).convert('RGB').resize((200, 200), Image.Resampling.LANCZOS)
        tile3 = Image.new('RGB', (600, 600))
        for r in range(3):
            for c in range(3):
                tile3.paste(bc, (c * 200, r * 200))
        board.paste(tile3, (54, 165))
        draw.text((54, 778), "3x3 Seamless Tiling (Base Color)", fill=(205, 210, 216), font=f_lbl)

        # Center: Lit Cycles swatch (600x600)
        sw = Image.open(os.path.join(scratch_dir, f'{name}_swatch.jpg')).convert('RGB').resize((600, 600), Image.Resampling.LANCZOS)
        board.paste(sw, (690, 165))
        draw.text((690, 778), "Cycles GPU Lit Slab (Displaced)", fill=(205, 210, 216), font=f_lbl)

        # Right: 6 separate maps (2x3 grid)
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
