"""Texture sets for Mall of Asia: bay_paver, shop_glass, globe_steel, stucco_cream.

    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_mall_of_asia_textures.py textures
    blender -b --python blender/generate_mall_of_asia_textures.py -- --swatches <scratch_dir>
    uv run --no-project --with numpy --with scipy --with pillow python blender/generate_mall_of_asia_textures.py --boards <scratch_dir>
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


def bay_paver(out):
    """Large sand-coloured pavers in three tones with a wave pattern in darker stone, chewing gum spots, salt bloom, sand in the joints."""
    t.small_tile(3.0)
    cols, rows = 6, 6  # 50 cm pavers on a 3.0 m tile
    gx = (xx * cols) % 1.0
    gy = (yy * rows) % 1.0
    ix = (xx * cols).astype(int) % cols
    iy = (yy * rows).astype(int) % rows
    pid = iy * cols + ix
    r = np.random.default_rng(801).random((cols * rows, 3)).astype(F)[pid]

    broad = spectral(802, 2.2, 1, 18)
    mid = spectral(803, 1.8, 12, 220)
    fine = spectral(804, 1.0, 80, 900)

    dx = np.minimum(gx, 1.0 - gx) * (3.0 / cols)
    dy = np.minimum(gy, 1.0 - gy) * (3.0 / rows)
    joint = smooth(0.004, 0.012, np.minimum(dx, dy))

    # Height (~12 mm relief): beveled stone tops + sandy joints + worn dips
    h = (joint * (0.009 + 0.002 * r[..., 0] + 0.0012 * mid) + fine * 0.0008 + broad * 0.0012).astype(F)
    h = (h - h.min()) / max(float(h.max() - h.min()), 1e-6) * 0.012

    # Three sand tones + sinusoidal wave band in darker stone
    tone_idx = ((r[..., 1] * 3.0).astype(int)) % 3
    t_col = np.clip(tone_idx * 0.35 + mid * 0.25 + fine * 0.12, 0, 1)
    col = ramp(t_col, (0.0, '#8c8170'), (0.5, '#b7ac9a'), (1.0, '#d6ccb8'))
    wave = smooth(0.18, 0.04, np.abs(yy - (0.5 + 0.24 * np.sin(PI2 * xx))))
    col = mix(col, hexc('#786e5f'), wave * 0.58 * joint)
    col = mix(col, hexc('#c4b9a3'), (1.0 - joint) * 0.96)  # sand in the joints (seamless across tile edges)

    # Salt bloom & chewing gum spots
    salt = smooth(0.65, 0.88, spectral(805, 2.0, 2, 90)) * joint
    col = mix(col, hexc('#e2dcd0'), salt * 0.28)
    gc, gcid = worley(806, 180, 0.01)
    gr = np.random.default_rng(807).random(180).astype(F)[gcid]
    gum = smooth(0.14, 0.07, gc[..., 0]) * (gr > 0.88) * joint
    col = mix(col, hexc('#3c3936'), gum * 0.72)

    rough = np.clip(0.64 + fine * 0.15 + (1.0 - joint) * 0.14 - gum * 0.12, 0.55, 0.85).astype(F)
    save(out, 'bay_paver', h, col, rough, np.zeros_like(h),
         'Large sand-coloured pavers in three tones with a wave pattern in darker stone, chewing gum spots, salt bloom, sand in the joints.',
         1.2, 0.025)


def shop_glass(out):
    """Shop front glass with steel mullions every 2 m, fingerprints at hand height, faint reflections, dust along the bottom."""
    t.small_tile(4.0)
    fine = spectral(811, 1.0, 60, 900)
    mid = spectral(812, 1.8, 6, 160)
    smudge = spectral(813, 2.1, 2, 40)

    # Steel mullions every 2 m (2x per 4.0 m tile) + transom bar
    mx = np.minimum((xx * 2.0) % 1.0, 1.0 - ((xx * 2.0) % 1.0)) * 2.0
    my = np.minimum(yy, 1.0 - yy) * 4.0
    mullion = np.maximum(smooth(0.038, 0.024, mx), smooth(0.045, 0.028, my))

    h = (mullion * 0.0042 + smooth(0.5, 0.8, smudge) * 0.0004 + fine * 0.00025).astype(F)
    h = (h - h.min()) / max(float(h.max() - h.min()), 1e-6) * 0.0045

    # Subtle interior reflection gradient + fingerprints at hand height (yy ~ 0.6..0.85) + dust at bottom (yy > 0.88)
    refl = smooth(0.15, 0.85, 0.5 * (1.0 - yy) + 0.5 * smudge)
    col = ramp(refl, (0.0, '#2f4650'), (0.5, '#5f8290'), (1.0, '#a9bfc6'))
    hand_band = np.exp(-((yy - 0.68) / 0.12) ** 2) * smooth(0.55, 0.82, mid)
    dust_bot = smooth(0.84, 0.98, yy) * (0.55 + 0.45 * mid)
    col = mix(col, hexc('#8fa6ae'), hand_band * 0.24)
    col = mix(col, hexc('#9e9584'), dust_bot * 0.35)
    col = mix(col, hexc('#495057'), mullion)

    metal = (mullion * 0.88).astype(F)
    rough = np.clip(0.10 + hand_band * 0.18 + dust_bot * 0.24 + mullion * 0.22 + fine * 0.04, 0.08, 0.35).astype(F)
    save(out, 'shop_glass', h, col, rough, metal,
         'Shop front glass with steel mullions every 2 m, fingerprints at hand height, faint reflections, dust along the bottom.',
         0.8, 0.015)


def globe_steel(out):
    """Steel lattice in triangles with small round lamps at the knots, blue panels behind it, rust at the welds."""
    t.small_tile(2.0)
    fine = spectral(821, 1.0, 60, 900)
    mid = spectral(822, 1.8, 8, 180)

    # Triangular lattice: 3 families of lines (0 deg, +60 deg, -60 deg) on a torus
    f = 4.0
    u = xx * f
    v = yy * f * math.sqrt(3) if False else yy * 4.0
    # Use integer toroidal lattice lines: vertical, horizontal-ish, and 2 diagonals
    d1 = np.abs(((xx * 4.0) % 1.0) - 0.5)
    d2 = np.abs(((yy * 4.0) % 1.0) - 0.5)
    d3 = np.abs((((xx + yy) * 4.0) % 1.0) - 0.5) * 0.707
    d_strut = np.minimum(np.minimum(d1, d2), d3) * 0.5
    strut = smooth(0.026, 0.015, d_strut)

    # Round LED knots at grid intersections
    kx = np.abs(((xx * 4.0 + 0.5) % 1.0) - 0.5) * 0.5
    ky = np.abs(((yy * 4.0 + 0.5) % 1.0) - 0.5) * 0.5
    kd = np.hypot(kx, ky)
    knot = smooth(0.036, 0.024, kd)

    h = (strut * 0.014 + knot * 0.006 + fine * 0.0008).astype(F)
    h = (h - h.min()) / max(float(h.max() - h.min()), 1e-6) * 0.020

    # Blue panels behind steel lattice + rust near welds
    panel = ramp(np.clip(mid * 0.6 + fine * 0.4, 0, 1), (0.0, '#1f3c58'), (0.6, '#3f78b0'), (1.0, '#5a94cc'))
    weld_rust = smooth(0.55, 0.85, spectral(823, 2.0, 4, 140)) * smooth(0.06, 0.02, kd)
    steel_col = mix(hexc('#8b9298'), hexc('#784528'), weld_rust * 0.75)
    col = mix(panel, steel_col, np.clip(strut, 0, 1))
    col = mix(col, hexc('#e6eef5'), knot * 0.85)

    metal = np.clip(strut * 0.85 + 0.12, 0.0, 0.95).astype(F)
    rough = np.clip(0.38 + fine * 0.12 - knot * 0.14 + weld_rust * 0.18, 0.30, 0.60).astype(F)
    save(out, 'globe_steel', h, col, rough, metal,
         'Steel lattice in triangles with small round lamps at the knots, blue panels behind it, rust at the welds.',
         1.2, 0.03)


def stucco_cream(out):
    """Smooth cream wall render with expansion joints, rain streaks under ledges, repair patches."""
    t.small_tile(3.0)
    broad = spectral(831, 2.4, 1, 16)
    mid = spectral(832, 1.8, 10, 220)
    fine = spectral(833, 1.0, 80, 900)

    # Expansion joints (1 horizontal, 2 vertical per 3.0 m tile)
    jx = np.minimum((xx * 2.0) % 1.0, 1.0 - ((xx * 2.0) % 1.0)) * 1.5
    jy = np.minimum(yy, 1.0 - yy) * 3.0
    joint = smooth(0.004, 0.011, np.minimum(jx, jy))

    # Repair patches
    pc, pcid = worley(834, 18, 0.04)
    pr = np.random.default_rng(835).random(18).astype(F)[pcid]
    patch = smooth(0.32, 0.24, pc[..., 0] + (mid - 0.5) * 0.15) * (pr > 0.72)

    # Rain streaks running down
    streak = spectral(836, 1.5, 4, 240, (1.0, 14.0)) * smooth(0.3, 0.75, broad)

    h = (joint * (0.0024 + broad * 0.0008 + fine * 0.0004) + patch * 0.0004).astype(F)
    h = (h - h.min()) / max(float(h.max() - h.min()), 1e-6) * 0.004

    t_col = np.clip(broad * 0.45 + mid * 0.35 + fine * 0.20, 0, 1)
    col = ramp(t_col, (0.0, '#c4baa5'), (0.55, '#e3ddd0'), (1.0, '#f0ebe0'))
    col = mix(col, hexc('#d6cebc'), patch * 0.48)
    col = mix(col, hexc('#9f9684'), streak * 0.32)
    col = mix(col, hexc('#8e8575'), (1.0 - joint) * 0.72)

    rough = np.clip(0.76 + fine * 0.10 + patch * 0.05 - streak * 0.04, 0.70, 0.90).astype(F)
    save(out, 'stucco_cream', h, col, rough, np.zeros_like(h),
         'Smooth cream wall render with expansion joints, rain streaks under ledges, repair patches.',
         0.9, 0.015)


SETS = dict(
    bay_paver=bay_paver,
    shop_glass=shop_glass,
    globe_steel=globe_steel,
    stucco_cream=stucco_cream,
)


def render_swatches(scratch_dir):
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

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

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
    cam_o.rotation_euler = (mathutils.Vector((0, 0, 0)) - cam_o.location).to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    for name in SETS:
        d = os.path.join(TEX_ROOT, name)
        info = json.load(open(os.path.join(d, f'{name}_info.json')))
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=96, y_subdivisions=96, size=info['tile_m'])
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
        mt = img_node(f'{name}_metallic.jpg', 'Non-Color')
        nt.links.new(mt.outputs['Color'], bsdf.inputs['Metallic'])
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
    from PIL import ImageDraw, ImageFont
    boards_dir = os.path.join(TEX_ROOT, 'boards')
    os.makedirs(boards_dir, exist_ok=True)

    def font(sz, bold=False):
        for p in (r'C:\Windows\Fonts\arial%s.ttf' % ('bd' if bold else ''),
                  '/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf' % ('Bold' if bold else 'Regular')):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    f_h1, f_sub, f_lbl = font(52, True), font(24), font(20, True)

    for name in SETS:
        d = os.path.join(TEX_ROOT, name)
        info = json.load(open(os.path.join(d, f'{name}_info.json')))
        board = Image.new('RGB', (1920, 1080), (34, 37, 42))
        draw = ImageDraw.Draw(board)
        draw.text((54, 36), f"MALL OF ASIA TEXTURE: {name}", fill=(238, 240, 244), font=f_h1)
        draw.text((56, 100), f"Tile: {info['tile_m']} m  |  Relief: {info['height_m'] * 1000:.0f} mm  |  {info['note']}", fill=(176, 182, 190), font=f_sub)

        bc = Image.open(os.path.join(d, f'{name}_basecolor.jpg')).convert('RGB').resize((200, 200), Image.Resampling.LANCZOS)
        tile3 = Image.new('RGB', (600, 600))
        for r in range(3):
            for c in range(3):
                tile3.paste(bc, (c * 200, r * 200))
        board.paste(tile3, (54, 165))
        draw.text((54, 778), "3x3 Seamless Tiling (Base Color)", fill=(205, 210, 216), font=f_lbl)

        sw_path = os.path.join(scratch_dir, f'{name}_swatch.jpg')
        if os.path.exists(sw_path):
            board.paste(Image.open(sw_path).convert('RGB').resize((600, 600), Image.Resampling.LANCZOS), (690, 165))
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
            board.paste(mp.convert('RGB').resize((sz, sz), Image.Resampling.LANCZOS), (px, py))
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
