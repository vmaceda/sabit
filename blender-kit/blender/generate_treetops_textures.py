"""Texture sets for Treetops: bark_giant, deck_plank, balete_root, woven_bamboo.

    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_treetops_textures.py textures
    blender -b --python blender/generate_treetops_textures.py -- --swatches <scratch_dir>
    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_treetops_textures.py --boards <scratch_dir>

Uses generate_textures.py helpers (spectral, worley, erosion, ramp, save) so every map tiles seamlessly.
"""
import json
import os
import sys
import numpy as np

PI2 = 2 * np.pi
HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
TEX_ROOT = os.path.join(KIT, 'textures')

if '--swatches' not in sys.argv:
    from PIL import Image
    import generate_textures as t
    from generate_textures import F, N, xx, yy, spectral, worley, smooth, blur, warp, erosion, hexc, mix, ramp, save


def bark_giant(out):
    """Bark of an old lauan: grey-brown, long vertical plates and cracks, thin moss on one side, pale lichen spots."""
    t.small_tile(3.0)
    # Long vertical fissures & plates (tall vertical strips: high X freq, low Y freq)
    broad = spectral(701, 2.3, 1, 20, (1.0, 4.0))
    fissure_n = spectral(702, 2.0, 4, 120, (1.0, 8.0))
    mid = spectral(703, 1.8, 10, 260, (1.0, 5.0))
    fine = spectral(704, 1.0, 80, 900)

    # Create vertical bark plates by warping X with vertical noise and slicing into ~14-18 vertical strips
    wx = (xx + (spectral(705, 2.2, 2, 35, (1.0, 4.0)) - 0.5) * 0.09) % 1.0
    n_plates = 16
    px = (wx * n_plates) % 1.0
    pid = (wx * n_plates).astype(int) % n_plates
    r = np.random.default_rng(706).random((n_plates, 3)).astype(F)[pid]

    # Occasional horizontal/diagonal bark plate cracks
    wy = (yy + r[..., 0] * 0.6 + (mid - 0.5) * 0.08) % 1.0
    cross_crack = smooth(0.035, 0.005, np.minimum(wy, 1.0 - wy)) * (r[..., 1] > 0.35)

    # Deep vertical fissures between long plates
    v_dist = np.minimum(px, 1.0 - px) + (fissure_n - 0.5) * 0.14
    deep_crack = np.maximum(smooth(0.16, 0.02, v_dist), cross_crack * 0.85)
    plate = smooth(0.04, 0.24, v_dist) * (1.0 - cross_crack * 0.65)

    # Fine vertical fibrous bark grain
    striation = spectral(707, 1.5, 24, 420, (1.0, 14.0))
    _, carve = erosion(broad * 0.6 + fissure_n * 0.4, 4, 8, 0.25, 708)

    # Height field (~80 mm relief)
    h = (
        plate * (0.048 + 0.012 * r[..., 2] + 0.010 * striation)
        + broad * 0.014
        - deep_crack * 0.030
        + carve * 0.006
        + fine * 0.0025
    ).astype(F)
    h = (h - h.min()) / max(float(h.max() - h.min()), 1e-6) * 0.080

    t_col = np.clip(plate * 0.52 + r[..., 0] * 0.25 + mid * 0.23, 0, 1)
    col = ramp(t_col, (0.0, '#3e3226'), (0.45, '#6a5542'), (0.82, '#84715a'), (1.0, '#93856c'))
    col = mix(col, hexc('#282018'), deep_crack * 0.80)

    # Thin moss on one side (sinusoidal band + noise)
    moss_side = smooth(0.45, 0.84, 0.5 + 0.45 * np.sin(PI2 * xx) + (spectral(709, 2.0, 2, 100) - 0.5) * 0.65)
    moss = moss_side * smooth(0.48, 0.78, 0.55 * mid + 0.45 * (1 - deep_crack))
    col = mix(col, ramp(fine, (0.0, '#3b4a24'), (1.0, '#627838')), moss * 0.68)

    # Pale lichen spots
    lc, lcid = worley(710, 420, 0.02)
    lr = np.random.default_rng(711).random(420).astype(F)[lcid]
    lichen = smooth(0.26, 0.12, lc[..., 0] + (fine - 0.5) * 0.16) * (lr > 0.82) * plate
    col = mix(col, ramp(fine, (0.0, '#8e8d76'), (1.0, '#b5b296')), lichen * 0.75)

    rough = np.clip(0.84 + fine * 0.10 + deep_crack * 0.06 - lichen * 0.04 + moss * 0.03, 0.78, 0.96).astype(F)
    save(out, 'bark_giant', h.astype(F), col, rough, np.zeros_like(h),
         'Bark of an old lauan: grey-brown, long vertical plates and cracks, thin moss on one side, pale lichen spots.',
         1.4, 0.06, {'moss_mask': moss})


def deck_plank(out):
    """Hand-sawn planks 22 cm wide with rope lashings, damp dark edges, green algae in the grain."""
    t.small_tile(2.0)
    # 9 planks across 2.0 m (~22.2 cm each)
    n_planks = 9
    py = (yy * n_planks) % 1.0
    pid = (yy * n_planks).astype(int) % n_planks
    r = np.random.default_rng(721).random((n_planks, 4)).astype(F)[pid]

    # End joints staggered per plank
    end_x = (xx + r[..., 0] * 0.75) % 1.0
    gap_y = np.minimum(py, 1.0 - py) * (2.0 / n_planks)
    gap_x = np.minimum(end_x, 1.0 - end_x) * 2.0
    seam_dist = np.minimum(gap_y, gap_x)
    plank_mask = smooth(0.004, 0.011, seam_dist)

    # Wood grain along X with slight wobble
    grain_warp = spectral(722, 2.0, 2, 40, (1.0, 4.0))
    grain = spectral(723, 1.6, 12, 360, (1.0, 14.0))
    fine = spectral(724, 1.0, 60, 900)
    saw = 0.5 + 0.5 * np.sin(PI2 * (xx * 42 + (grain - 0.5) * 2.0)) * 0.4

    # Rope lashings across planks near x = 0.25 and x = 0.75
    lash_dist = np.minimum(np.abs(xx - 0.25), np.abs(xx - 0.75)) * 2.0
    rope_cord = 0.5 + 0.5 * np.cos(PI2 * yy * 45)
    lashing = smooth(0.042, 0.022, lash_dist + (grain - 0.5) * 0.006) * (0.65 + 0.35 * rope_cord)

    # Height field (~20 mm relief)
    h = (
        plank_mask * (0.011 + r[..., 1] * 0.003 + grain * 0.0022 + saw * 0.0007 + fine * 0.0006)
        + lashing * 0.0075
    ).astype(F)
    h = (h - h.min()) / max(float(h.max() - h.min()), 1e-6) * 0.020

    # Color: warm weathered timber, damp dark edges, green algae in grain, pale rope lashings
    t_wood = np.clip(r[..., 2] * 0.35 + grain * 0.45 + fine * 0.20, 0, 1)
    col = ramp(t_wood, (0.0, '#5a4833'), (0.5, '#8c7352'), (1.0, '#b09a78'))
    damp_edge = smooth(0.055, 0.006, gap_y) * plank_mask
    col = mix(col, hexc('#3b3022'), damp_edge * 0.58)
    col = mix(col, hexc('#221b13'), (1.0 - plank_mask) * 0.85)

    algae = smooth(0.55, 0.82, 0.55 * spectral(725, 2.0, 2, 140) + 0.45 * grain) * plank_mask * (0.4 + 0.6 * damp_edge)
    col = mix(col, ramp(fine, (0.0, '#445929'), (1.0, '#627a39')), algae * 0.65)
    col = mix(col, ramp(rope_cord, (0.0, '#786848'), (1.0, '#b3a078')), np.clip(lashing * 1.15, 0, 1))

    rough = np.clip(0.70 + fine * 0.14 - damp_edge * 0.15 + algae * 0.10 + lashing * 0.12, 0.55, 0.90).astype(F)
    save(out, 'deck_plank', h.astype(F), col, rough, np.zeros_like(h),
         'Hand-sawn planks 22 cm wide with rope lashings, damp dark edges, green algae in the grain.',
         1.2, 0.03)


def balete_root(out):
    """Strangler fig roots grown into each other: smooth grey cords as thick as an arm, merged at the crossings, dark hollows between."""
    t.small_tile(2.0)
    fine = spectral(731, 1.0, 60, 900)
    mid = spectral(732, 1.8, 8, 180)
    w_u = (spectral(733, 2.2, 2, 16) - 0.5) * 0.06

    # Distinct arm-thick braided root cords (8-12 cm wide in a 2.0 m tile) with clear dark hollows between
    cords = np.zeros_like(xx)
    rng = np.random.default_rng(735)
    for k in range(11):
        x0 = (k + rng.uniform(-0.25, 0.25)) / 11.0
        slope = rng.choice([-1, 0, 0, 1])
        amp = rng.uniform(0.03, 0.07)
        phase = rng.uniform(0, PI2)
        radius = rng.uniform(0.032, 0.052)  # 6.4 - 10.4 cm radius (arm-thick!)
        cx = (x0 + slope * yy + amp * np.sin(PI2 * yy + phase) + w_u) % 1.0
        dx = np.abs(xx - cx)
        dx = np.minimum(dx, 1.0 - dx)
        cord = np.sqrt(np.clip(1.0 - (dx / radius) ** 2, 0, 1))
        # Smooth union at crossings
        s_diff = np.abs(cords - cord)
        cords = np.maximum(cords, cord) + np.maximum(0.18 - s_diff, 0.0) ** 2 / (4.0 * 0.18)

    cords = np.clip(cords, 0, 1.1)
    hollow = smooth(0.32, 0.02, cords)
    bark = spectral(736, 1.6, 14, 240, (1.0, 6.0))
    h = (cords * 0.112 + bark * 0.006 * (1 - hollow) + fine * 0.0018).astype(F)
    h = (h - h.min()) / max(float(h.max() - h.min()), 1e-6) * 0.120

    t_col = np.clip(cords * 0.68 + mid * 0.22 + fine * 0.10, 0, 1)
    col = ramp(t_col, (0.0, '#40362a'), (0.45, '#7d6a54'), (0.85, '#998972'), (1.0, '#a89a80'))
    col = mix(col, hexc('#1e1812'), hollow * 0.90)
    moss = smooth(0.62, 0.86, 0.5 * spectral(737, 2.0, 2, 120) + 0.5 * (1 - hollow)) * (1 - hollow)
    col = mix(col, hexc('#556b32'), moss * 0.42)

    rough = np.clip(0.72 + fine * 0.12 + hollow * 0.14 - cords * 0.07, 0.65, 0.90).astype(F)
    save(out, 'balete_root', h.astype(F), col, rough, np.zeros_like(h),
         'Strangler fig roots grown into each other: smooth grey cords as thick as an arm, merged at crossings, dark hollows between.',
         1.5, 0.08)


def woven_bamboo(out):
    """Split bamboo in a flat over-two-under-two weave, golden to grey, frayed at the edges."""
    t.small_tile(1.2)
    # 2/2 twill weave (over-two-under-two)
    strips = 16
    sx = xx * strips
    sy = yy * strips
    ix = np.floor(sx).astype(int)
    iy = np.floor(sy).astype(int)
    fx = sx - ix
    fy = sy - iy

    r_x = np.random.default_rng(741).random(strips).astype(F)[ix % strips]
    r_y = np.random.default_rng(742).random(strips).astype(F)[iy % strips]
    fine = spectral(743, 1.0, 80, 900)
    fiber_x = spectral(744, 1.5, 24, 400, (1.0, 12.0))
    fiber_y = spectral(745, 1.5, 24, 400, (12.0, 1.0))

    # Over-two-under-two twill pattern: (ix + iy) % 4 < 2 => X strip is on top
    phase = (ix + iy) % 4
    x_on_top = (phase < 2).astype(F)
    # Smooth arch across each strip and along the weave transition
    arch_x = np.sqrt(np.clip(1.0 - ((fx - 0.5) / 0.48) ** 2, 0, 1))
    arch_y = np.sqrt(np.clip(1.0 - ((fy - 0.5) / 0.48) ** 2, 0, 1))
    # Undulation along strip
    wave_x = 0.5 + 0.5 * np.sin(PI2 * (sy / 4.0 + ix / 4.0))
    wave_y = 0.5 + 0.5 * np.cos(PI2 * (sx / 4.0 + iy / 4.0))

    gap_x = smooth(0.02, 0.08, np.minimum(fx, 1.0 - fx))
    gap_y = smooth(0.02, 0.08, np.minimum(fy, 1.0 - fy))
    h_x = gap_x * (0.006 * arch_x + 0.004 * wave_x + 0.0012 * fiber_x)
    h_y = gap_y * (0.006 * arch_y + 0.004 * wave_y + 0.0012 * fiber_y)
    # Pick whichever strip is higher
    use_x = (h_x >= h_y).astype(F)
    h = np.maximum(h_x, h_y) + fine * 0.0004
    h = (h - h.min()) / max(float(h.max() - h.min()), 1e-6) * 0.015

    strip_var = use_x * r_x + (1 - use_x) * r_y
    fiber = use_x * fiber_x + (1 - use_x) * fiber_y
    fray = (1.0 - np.maximum(gap_x * use_x, gap_y * (1 - use_x))) * fine
    t_col = np.clip(strip_var * 0.55 + fiber * 0.30 + fine * 0.15, 0, 1)
    col = ramp(t_col, (0.0, '#75633c'), (0.5, '#a8925c'), (1.0, '#cdb884'))
    col = mix(col, hexc('#4b4129'), smooth(0.006, 0.001, h) * 0.72)
    col = mix(col, hexc('#d9c99e'), fray * 0.55)

    rough = np.clip(0.58 + fine * 0.16 + fray * 0.12 + (1 - use_x) * 0.04, 0.50, 0.85).astype(F)
    save(out, 'woven_bamboo', h.astype(F), col, rough, np.zeros_like(h),
         'Split bamboo in a flat over-two-under-two weave, golden to grey, frayed at the edges.',
         1.2, 0.02)


SETS = dict(
    bark_giant=bark_giant,
    deck_plank=deck_plank,
    balete_root=balete_root,
    woven_bamboo=woven_bamboo,
)


def render_swatches(scratch_dir):
    """Renders 600x600 displaced lit swatches in Blender Cycles for each texture set."""
    import bpy
    import mathutils
    os.makedirs(scratch_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'CUDA'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        scene.cycles.device = 'GPU'
    except Exception:
        pass
    scene.render.resolution_x = 600
    scene.render.resolution_y = 600
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 94

    # Clean scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    # Sun + fill
    sun = bpy.data.lights.new('Sun', 'SUN')
    sun.energy = 3.6
    sun_o = bpy.data.objects.new('Sun', sun)
    sun_o.rotation_euler = (0.75, 0.25, 0.65)
    scene.collection.objects.link(sun_o)

    world = bpy.data.worlds.new('SwatchWorld')
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (0.35, 0.38, 0.42, 1.0)
    bg.inputs[1].default_value = 0.7

    cam_d = bpy.data.cameras.new('Cam')
    cam_d.lens = 50
    cam_o = bpy.data.objects.new('Cam', cam_d)
    cam_o.location = (0.0, -2.2, 1.85)
    direction = mathutils.Vector((0.0, 0.0, 0.0)) - cam_o.location
    cam_o.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    for name in SETS:
        d = os.path.join(TEX_ROOT, name)
        info = json.load(open(os.path.join(d, f'{name}_info.json')))
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=128, y_subdivisions=128, size=info['tile_m'])
        plane = bpy.context.active_object
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_n = nt.nodes.new('ShaderNodeOutputMaterial')
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
        nt.links.new(bsdf.outputs['BSDF'], out_n.inputs['Surface'])

        def img_node(fname, cs='sRGB'):
            n = nt.nodes.new('ShaderNodeTexImage')
            im = bpy.data.images.load(os.path.join(d, fname))
            im.colorspace_settings.name = cs
            n.image = im
            return n

        bc = img_node(f'{name}_basecolor.jpg', 'sRGB')
        nt.links.new(bc.outputs['Color'], bsdf.inputs['Base Color'])
        rg = img_node(f'{name}_roughness.jpg', 'Non-Color')
        nt.links.new(rg.outputs['Color'], bsdf.inputs['Roughness'])
        nm = img_node(f'{name}_normal_gl.png', 'Non-Color')
        nmap = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(nm.outputs['Color'], nmap.inputs['Color'])
        nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
        ht = img_node(f'{name}_height.png', 'Non-Color')
        disp = nt.nodes.new('ShaderNodeDisplacement')
        disp.inputs['Scale'].default_value = info['height_m']
        disp.inputs['Midlevel'].default_value = info['mid']
        nt.links.new(ht.outputs['Color'], disp.inputs['Height'])
        nt.links.new(disp.outputs['Displacement'], out_n.inputs['Displacement'])
        mat.displacement_method = 'BOTH'
        plane.data.materials.append(mat)

        scene.render.filepath = os.path.join(scratch_dir, f'{name}_swatch.jpg')
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(plane, do_unlink=True)


def make_boards(scratch_dir):
    """Composes 1920x1080 dark-slate boards in textures/boards/<name>_board.jpg."""
    from PIL import ImageDraw, ImageFont
    boards_dir = os.path.join(TEX_ROOT, 'boards')
    os.makedirs(boards_dir, exist_ok=True)

    def font(sz, bold=False):
        for p in (r'C:\Windows\Fonts\arial%s.ttf' % ('bd' if bold else ''),
                  '/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf' % ('Bold' if bold else 'Regular')):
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

        draw.text((54, 36), f"TREETOPS TEXTURE: {name}", fill=(238, 240, 244), font=f_h1)
        draw.text((56, 100), f"Tile: {info['tile_m']} m  |  Relief: {info['height_m'] * 1000:.0f} mm  |  {info['note']}",
                  fill=(176, 182, 190), font=f_sub)

        bc = Image.open(os.path.join(d, f'{name}_basecolor.jpg')).convert('RGB').resize((200, 200), Image.Resampling.LANCZOS)
        tile3 = Image.new('RGB', (600, 600))
        for r in range(3):
            for c in range(3):
                tile3.paste(bc, (c * 200, r * 200))
        board.paste(tile3, (54, 165))
        draw.text((54, 778), "3x3 Seamless Tiling (Base Color)", fill=(205, 210, 216), font=f_lbl)

        sw_path = os.path.join(scratch_dir, f'{name}_swatch.jpg')
        if os.path.exists(sw_path):
            sw = Image.open(sw_path).convert('RGB').resize((600, 600), Image.Resampling.LANCZOS)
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

        out_path = os.path.join(boards_dir, f'{name}_board.jpg')
        board.save(out_path, quality=94)
        print('Saved board:', out_path, flush=True)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    if len(args) >= 2 and args[0] == '--swatches':
        render_swatches(args[1])
    elif len(args) >= 2 and args[0] == '--boards':
        make_boards(args[1])
    else:
        target = args[0] if args else TEX_ROOT
        for s in (args[1:] or SETS):
            SETS[s](target)
