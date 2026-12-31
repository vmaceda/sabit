"""Texture sets for Vigan: hand-made brick, oiled narra wood, peeling whitewash over brick, and dry river cobbles.

    python generate_vigan_textures.py OUT_DIR [set ...]
    blender -b --python blender/generate_vigan_textures.py -- --swatches SWATCH_DIR [set ...]
    python generate_vigan_textures.py --boards OUT_DIR SWATCH_DIR [set ...]

Uses the noise, erosion and export helpers in generate_textures.py (needs numpy, scipy, pillow).
Down the picture is down the wall or along the street.
"""
import json
import os
import sys

META = {
    'vigan_brick': ('Vigan brick', 'Hand-made brick in lime mortar, 26 x 6 cm faces, salt bloom at the base, rounded by rain.'),
    'narra_wood': ('Narra wood', 'Oiled narra boards 18 cm wide, raised grain, split ends, dark water marks.'),
    'whitewash_peeling': ('Whitewash peeling', 'Many coats of lime wash peeling in curled flakes over brick, rain channels under ledges.'),
    'cobble_dry': ('Dry cobbles', 'River cobbles 12 to 22 cm in sandy joints, polished along the wheel tracks, dry leaves in corners.'),
}


def run_down(src, length):
    """Lets a mark run down the picture from wherever `src` is set, fading over `length` of a tile."""
    k = np.exp(-np.arange(N) / (length * N)).astype(F)
    a = np.fft.irfft(np.fft.rfft(src, axis=0) * np.fft.rfft(k)[:, None], n=N, axis=0)
    return (a / (0.02 * N)).astype(F)


def bonded(seed, rows, across, wobble):
    """Blocks laid in bond. Returns signed metres to the nearest joint, block id, and place in the block (-1..1 across and down)."""
    r = np.random.default_rng(seed)
    cut = np.cumsum(r.uniform(0.88, 1.12, rows))
    cut = np.r_[0, cut / cut[-1]]
    x = (xx + (spectral(seed + 1, 2.4, 2, 60) - 0.5) * wobble) % 1
    y = (yy + (spectral(seed + 2, 2.4, 2, 60) - 0.5) * wobble) % 1
    row = np.clip(np.searchsorted(cut, y, 'right') - 1, 0, rows - 1)
    fy = (y - cut[row]) / (cut[row + 1] - cut[row])
    dy = np.minimum(y - cut[row], cut[row + 1] - y)
    dx, fx, bid = np.zeros_like(xx), np.zeros_like(xx), np.zeros_like(row)
    for j in range(rows):
        e = np.cumsum(r.uniform(0.84, 1.16, across))
        e = np.r_[0, e / e[-1]]
        s = (x + (j % 2) * 0.5 / across + r.uniform(-0.025, 0.025)) % 1
        c = np.clip(np.searchsorted(e, s, 'right') - 1, 0, across - 1)
        m = row == j
        dx[m] = np.minimum(s - e[c], e[c + 1] - s)[m]
        fx[m] = ((s - e[c]) / (e[c + 1] - e[c]))[m]
        bid[m] = (j * across + c)[m]
    return dx * t.TILE, dy * t.TILE, bid, fx * 2 - 1, fy * 2 - 1


def cells(seed, count, relax=5, wobble=0.0):
    """Evenly spread cells on a torus. Returns distance to border, distance to middle, id, and cell offset."""
    r = np.random.default_rng(seed)
    p = r.random((count, 2))
    s = np.stack(np.meshgrid(np.arange(256), np.arange(256)), -1).reshape(-1, 2) / 256 + 0.002
    for _ in range(relax):
        _, i = cKDTree(p, boxsize=1.0).query(s % 1)
        off = (s - p[i] + 0.5) % 1 - 0.5
        n = np.maximum(np.bincount(i, minlength=count), 1)
        p = (p + np.stack([np.bincount(i, off[:, k], count) / n for k in (0, 1)], 1)) % 1
    q = np.stack([xx, yy], -1).reshape(-1, 2).astype(np.float64)
    if wobble:
        q = q + np.stack([spectral(seed + 1, 2.2, 3, 120), spectral(seed + 2, 2.2, 3, 120)], -1).reshape(-1, 2) * wobble
    q %= 1.0
    d, i = cKDTree(p, boxsize=1.0).query(q, k=4, workers=-1)
    wrap = lambda a: (a + 0.5) % 1 - 0.5
    a = wrap(p[i[:, 0]] - q)
    best = np.full(len(q), 9.0)
    for k in (1, 2, 3):
        b = wrap(p[i[:, k]] - q)
        n = b - a
        best = np.minimum(best, ((a + b) / 2 * n).sum(1) / np.maximum(np.linalg.norm(n, axis=1), 1e-9))
    shp = lambda v: v.reshape(N, N).astype(F)
    return shp(best), shp(d[:, 0]), i[:, 0].reshape(N, N), shp(a[:, 0]), shp(a[:, 1])


def _brick_field(seed=701):
    """28 x 7 running bond of 26 x 6 cm Vigan bricks on a 2 m tile."""
    rows, across = 28, 7
    dx, dy, bid, fx, fy = bonded(seed, rows, across, 0.008)
    r = np.random.default_rng(seed + 10).random((rows * across, 5)).astype(F)[bid]
    broad = spectral(seed + 1, 2.4, 1, 24)
    mid = spectral(seed + 2, 1.9, 8, 220)
    fine = spectral(seed + 3, 1.0, 90, 1000)
    q = 0.012 + 0.010 * r[..., 0]
    corner = q - np.hypot(np.clip(q - dx, 0, None), np.clip(q - dy, 0, None))
    edge = np.minimum(np.minimum(dx, dy), corner) + (mid - 0.5) * 0.0045 + (fine - 0.5) * 0.0012
    brick = smooth(0.003, 0.011, edge)
    return brick, edge, dx, dy, fx, fy, r, broad, mid, fine


def vigan_brick(out):
    """Hand-made brick in lime mortar, 26 x 6 cm faces, salt bloom at the base, rounded by rain."""
    t.small_tile(2.0)
    brick, edge, _, dy, fx, fy, r, broad, mid, fine = _brick_field(701)
    spall = smooth(0.66, 0.74, 0.50 * spectral(704, 2.1, 3, 110) + 0.32 * mid + 0.22 * (1 - np.clip(edge / 0.03, 0, 1)) + 0.10 * r[..., 1])
    _, carve = erosion(broad * 0.7 + 0.45 * spectral(705, 2.0, 2, 40, (3, 1)), 5, 9, 0.30, 706)
    gully = np.clip(-carve * 3.0, 0, 1)
    ledge = smooth(0.014, 0.003, dy) * smooth(0.45, 0.78, spectral(707, 1.6, 5, 220, (1, 14)))
    drip = np.clip(run_down(ledge, 0.12), 0, 1) * (0.35 + 0.65 * spectral(708, 1.4, 6, 380, (1, 18)))

    d, ids = worley(709, 4600, 0.012)
    keep = np.random.default_rng(710).random((4600, 2)).astype(F)[ids]
    size = 0.15 + 0.28 * keep[..., 1] ** 2
    pit = smooth(size, size * 0.42, d[..., 0]) * (keep[..., 0] < 0.30)

    h = brick * (0.022 + r[..., 2] * 0.0045 + fx * (r[..., 3] - 0.5) * 0.003 + fy * (r[..., 4] - 0.5) * 0.0025)
    h = h - spall * brick * (0.004 + 0.003 * mid) - gully * 0.0035 * brick - drip * 0.0014 * brick + broad * 0.0035
    h = h - pit * 0.0022 * brick + fine * 0.0009 + (1 - brick) * (0.0035 + 0.0030 * mid)

    tone = np.clip(r[..., 0] * 0.58 + mid * 0.26 + fine * 0.16, 0, 1)
    col = ramp(tone, (0.0, '#5f3a2f'), (0.3, '#7d4a3a'), (0.6, '#935c48'), (0.85, '#a9755c'), (1.0, '#bd947a'))
    odd = (r[..., 0] * 37.7 + r[..., 3] * 11.3) % 1
    # A few came out of the kiln nearly black, a few too pale
    col = mix(col, ramp(mid, (0, '#3a2a27'), (1, '#5a423a')), smooth(0.90, 0.93, odd) * 0.8)
    col = mix(col, ramp(mid, (0, '#b08a68'), (1, '#cdb08c')), smooth(0.08, 0.05, odd) * 0.7)
    col = mix(col, ramp(fine, (0, '#9c6650'), (1, '#bc8a70')), spall * 0.45)
    col = mix(col, hexc('#5c2d1f'), pit * 0.65)
    mortar = smooth(0.75, 0.25, brick)
    col = mix(col, ramp(mid, (0, '#b5a284'), (1, '#cdb99a')), mortar * 0.90)
    # Salt bloom along damp mortar joints and lower-band washes
    salt = smooth(0.56, 0.84, 0.55 * spectral(711, 2.0, 2, 120) + 0.30 * mortar + 0.20 * (fy * 0.5 + 0.5)) * (0.45 + 0.55 * fine)
    col = mix(col, hexc('#ddd1bc'), salt * 0.36)
    soot = np.clip(drip * 0.75 + gully * 0.45, 0, 1) * (1 - spall * 0.5)
    col = mix(col, hexc('#3b2a22'), soot * 0.48)

    rough = np.clip(0.84 + fine * 0.09 + mortar * 0.04 - soot * 0.03 + salt * 0.03, 0.78, 0.96)
    save(out, 'vigan_brick', h.astype(F), col, rough, np.zeros_like(h),
         'Hand-made brick in lime mortar, 26 x 6 cm faces, salt bloom at the base, rounded by rain.', 1.3, 0.035)


def narra_wood(out):
    """Oiled narra boards 18 cm wide, raised grain, split ends, dark water marks."""
    t.small_tile(1.6)
    n = 9
    broad = spectral(721, 2.4, 1, 24)
    mid = spectral(722, 1.9, 5, 200)
    fine = spectral(723, 1.0, 90, 1000)

    x = xx * n + (spectral(724, 2.4, 1, 10, (1, 6)) - 0.5) * 0.015
    b = np.floor(x).astype(int) % n
    fx = x - np.floor(x)
    r = np.random.default_rng(725).random((n, 5)).astype(F)[b]

    # Staggered horizontal butt joints across boards
    butt_shift = r[..., 4]
    vy = (yy * 1.0 + butt_shift) % 1.0
    butt_dist = np.minimum(vy, 1.0 - vy)
    butt_gap = smooth(0.004, 0.001, butt_dist)
    end_zone = smooth(0.14, 0.0, butt_dist)

    gap = np.maximum(smooth(0.024, 0.006, np.minimum(fx, 1 - fx)), butt_gap)
    wave = spectral(726, 2.2, 2, 55, (1, 10))
    ring = 0.5 + 0.5 * np.sin(PI2 * ((fx - 0.5) * (4.5 + 5.5 * r[..., 0]) + wave * 4.5 + r[..., 1] * 7))
    grain = 0.55 * spectral(727, 1.2, 8, 950, (1, 38)) + 0.45 * ring

    _, carve = erosion(0.4 * broad + 0.6 * spectral(728, 2.0, 2, 40, (6, 1)), 5, 9, 0.30, 729)
    gully = np.clip(-carve * 2.8, 0, 1)
    split = smooth(0.76, 0.84, spectral(730, 1.5, 6, 480, (1, 34)) + 0.28 * end_zone) * smooth(0.40, 0.72, broad + 0.35 * end_zone)
    water_mark = np.clip(run_down(smooth(0.68, 0.82, spectral(731, 1.9, 3, 90)), 0.16) * (0.4 + 0.6 * gully), 0, 1)

    h = grain * 0.0013 + broad * 0.0010 - gully * 0.0007 - split * 0.0020 - gap * 0.0038 + r[..., 2] * 0.0011 + fine * 0.00025
    col = ramp(np.clip(grain * 0.55 + r[..., 3] * 0.35 + mid * 0.10, 0, 1),
               (0.0, '#3c2316'), (0.45, '#5a3521'), (0.85, '#7c4e30'), (1.0, '#8a5a38'))
    col = mix(col, hexc('#351f14'), np.clip(water_mark * 0.58, 0, 0.70))
    col = mix(col, hexc('#301c12'), np.clip(gap * 0.78 + split * 0.68, 0, 0.85))

    rough = np.clip(0.54 + (1 - grain) * 0.10 + water_mark * 0.12 + split * 0.18 + gap * 0.22 + fine * 0.04, 0.45, 0.84)
    save(out, 'narra_wood', h.astype(F), col, rough, np.zeros_like(h),
         'Oiled narra boards 18 cm wide, raised grain, split ends, dark water marks.', 1.2, 0.015)


def whitewash_peeling(out):
    """Many coats of lime wash peeling in curled flakes over brick, rain channels under ledges."""
    t.small_tile(2.0)
    brick, edge, _, _, fx, fy, r, broad, mid, fine = _brick_field(741)
    _, carve = erosion(broad * 0.65 + 0.45 * spectral(742, 2.0, 2, 40, (4, 1)), 5, 9, 0.34, 743)
    gully = np.clip(-carve * 3.2, 0, 1)

    # Peel field: broader patches plus smaller flakes along rain gullies
    peel_field = 0.52 * spectral(744, 2.2, 2, 160) + 0.26 * mid + 0.24 * gully + 0.10 * fine
    exposed = smooth(0.59, 0.62, peel_field)
    curl_lip = smooth(0.55, 0.59, peel_field) * (1 - exposed)

    w = worley(745, 110, 0.09)[0]
    crack = np.exp(-((w[..., 1] - w[..., 0]) / 0.014) ** 2) * smooth(0.42, 0.68, broad) * (1 - exposed)

    brick_h = brick * (0.0065 + r[..., 2] * 0.0015) + (1 - brick) * (0.002 + 0.001 * mid)
    plaster_h = 0.0125 + (broad - 0.5) * 0.0020 + (mid - 0.5) * 0.0010 + curl_lip * 0.0022 - crack * 0.0015 - gully * 0.0012 + fine * 0.0003
    h = brick_h * exposed + plaster_h * (1 - exposed)

    brick_col = ramp(np.clip(r[..., 0] * 0.55 + mid * 0.28 + fine * 0.17, 0, 1),
                     (0.0, '#783a28'), (0.5, '#9c4f36'), (1.0, '#b26145'))
    brick_col = mix(brick_col, ramp(mid, (0, '#b09e82'), (1, '#cbb798')), smooth(0.75, 0.25, brick) * 0.85)

    lime_col = ramp(np.clip(0.52 * broad + 0.30 * mid + 0.18 * fine, 0, 1),
                    (0.0, '#cfc3ae'), (0.5, '#d9cfbb'), (1.0, '#efe8d8'))
    lime_col = mix(lime_col, hexc('#efe8d8'), curl_lip * 0.55)
    lime_col = mix(lime_col, hexc('#a69b86'), np.clip(gully * 0.55 * (0.45 + 0.55 * mid), 0, 0.7))
    lime_col = mix(lime_col, hexc('#706658'), crack * 0.55)

    col = mix(lime_col, brick_col, exposed)
    rough = np.clip(0.84 + fine * 0.08 + exposed * 0.03 + gully * 0.03, 0.78, 0.95)
    save(out, 'whitewash_peeling', h.astype(F), col, rough, np.zeros_like(h),
         'Many coats of lime wash peeling in curled flakes over brick, rain channels under ledges.', 1.25, 0.025, {'brick_mask': exposed})


def cobble_dry(out):
    """River cobbles 12 to 22 cm in sandy joints, polished along the wheel tracks, dry leaves in corners."""
    t.small_tile(2.0)
    count = 148
    border, _, ids, ax, ay = cells(761, count, 5, 0.015)
    border, ax, ay = (v * t.TILE for v in (border, ax, ay))
    r = np.random.default_rng(762).random((count, 6)).astype(F)[ids]
    broad = spectral(763, 2.4, 1, 14)
    mid = spectral(764, 1.9, 8, 220)
    fine = spectral(765, 1.0, 90, 1000)

    e = border + (mid - 0.5) * 0.007
    dome = np.sqrt(np.clip(1 - (1 - np.clip((e - 0.005) / 0.045, 0, 1)) ** 2, 0, 1))
    stone = smooth(0.003, 0.010, e)

    # Wheel tracks worn smoother and slightly depressed along two vertical lanes
    track_d = np.minimum(np.abs(((xx - 0.26 + 0.5) % 1) - 0.5), np.abs(((xx - 0.74 + 0.5) % 1) - 0.5))
    track = smooth(0.11, 0.02, track_d + (broad - 0.5) * 0.025)

    # Subtle cracks on a few cobbles
    w = worley(766, 340, 0.05)[0]
    crack = np.exp(-((w[..., 1] - w[..., 0]) / 0.03) ** 2) * (r[..., 0] > 0.84) * stone

    h = dome * (0.026 + 0.008 * r[..., 1]) + stone * (ax * (r[..., 2] - 0.5) + ay * (r[..., 3] - 0.5)) * 0.12
    h = h + (broad - 0.5) * 0.014 - track * 0.004 * stone + stone * (mid - 0.5) * 0.0025 + fine * 0.0008 - crack * 0.0025
    sand_h = (1 - stone) * (0.0035 * mid + 0.0025 * fine)

    # Scattered dry leaves nestled in low sandy joints/corners
    ld, lids = worley(767, 160, 0.04)
    lr = np.random.default_rng(768).random((160, 3)).astype(F)[lids]
    leaf = smooth(0.32, 0.18, ld[..., 0]) * (lr[..., 0] > 0.86) * (1 - stone) * (1 - track * 0.8)
    h = (h + sand_h + leaf * 0.0022).astype(F)

    col = ramp(np.clip(r[..., 4] * 0.70 + mid * 0.20 + fine * 0.10, 0, 1),
               (0.0, '#625c52'), (0.35, '#6f685d'), (0.7, '#8f877a'), (1.0, '#a39b8d'))
    col = mix(col, hexc('#aea698'), smooth(0.55, 1.0, dome) * (0.12 + 0.22 * track))
    sand_col = ramp(mid * 0.65 + fine * 0.35, (0.0, '#96876f'), (1.0, '#b3a58b'))
    col = mix(sand_col, col, stone)
    col = mix(col, ramp(lr[..., 1], (0.0, '#6e5633'), (1.0, '#9b7b4b')), leaf * 0.85)
    col = mix(col, hexc('#464139'), crack * 0.6)

    rough = np.clip(0.76 + fine * 0.08 + (1 - stone) * 0.14 - track * stone * 0.22 - smooth(0.65, 1.0, dome) * 0.06, 0.48, 0.94)
    save(out, 'cobble_dry', h, col, rough, np.zeros_like(h),
         'River cobbles 12 to 22 cm in sandy joints, polished along the wheel tracks, dry leaves in corners.', 1.4, 0.05)


SETS = dict(vigan_brick=vigan_brick, narra_wood=narra_wood, whitewash_peeling=whitewash_peeling, cobble_dry=cobble_dry)


def render_swatches(swatch_dir, names):
    """Run inside Blender (`blender -b --python ... -- --swatches SWATCH_DIR [names...]`)."""
    import bpy
    import math
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import sabit_kit as sk

    os.makedirs(swatch_dir, exist_ok=True)
    sk.cycles(samples=64, width=900, height=780)
    sc = bpy.context.scene
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for dev_type in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = dev_type
            prefs.get_devices()
            if any(d.type == dev_type for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == dev_type)
                sc.cycles.device = 'GPU'
                break
        except Exception:
            pass

    for name in names:
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        for mat in list(bpy.data.materials):
            bpy.data.materials.remove(mat)
        for img in list(bpy.data.images):
            bpy.data.images.remove(img)
        sc = bpy.context.scene
        sk.cycles(samples=64, width=900, height=780)
        for dev_type in ('OPTIX', 'CUDA'):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                if any(d.type == dev_type for d in prefs.devices):
                    sc.cycles.device = 'GPU'
                    break
            except Exception:
                pass

        # Studio grey world
        w = bpy.data.worlds.new('Studio')
        sc.world = w
        w.use_nodes = True
        bg = w.node_tree.nodes['Background']
        bg.inputs['Color'].default_value = (0.16, 0.17, 0.19, 1.0)
        bg.inputs['Strength'].default_value = 1.4

        # Key sun light at raking angle
        sun_data = bpy.data.lights.new('KeySun', 'SUN')
        sun_data.energy = 3.6
        sun_data.angle = math.radians(3.0)
        sun = bpy.data.objects.new('KeySun', sun_data)
        sun.rotation_euler = (math.radians(48), math.radians(15), math.radians(-38))
        sc.collection.objects.link(sun)

        slab = sk.swatch(name, location=(0, 0, 0), size=2.0, cuts=400)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=0.42, location=(0.35, 0.15, 0.42))
        sphere = bpy.context.object
        for p in sphere.data.polygons:
            p.use_smooth = True
        tile = json.load(open(os.path.join(sk.TEX, name, f'{name}_info.json')))['tile_m']
        sk.apply(sphere, name, relief_scale=2.0 / tile)

        cam_data = bpy.data.cameras.new('Cam')
        cam_data.lens = 42
        cam = bpy.data.objects.new('Cam', cam_data)
        cam.location = (0.0, -2.55, 1.65)
        direction = slab.location - cam.location
        direction.z -= 0.1
        cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(cam)
        sc.camera = cam

        sc.render.image_settings.file_format = 'JPEG'
        sc.render.image_settings.quality = 95
        sc.render.filepath = os.path.join(swatch_dir, f'{name}.jpg')
        bpy.ops.render.render(write_still=True)


def make_boards(tex_root, swatch_dir, names):
    """Compose 1920x1080 dark-slate boards matching adobe_block_board.jpg."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    boards_dir = os.path.join(tex_root, 'boards')
    os.makedirs(boards_dir, exist_ok=True)
    bg_col = (35, 38, 43)
    fg_col = (232, 232, 234)
    sub_col = (182, 185, 190)

    def load_font(size, bold=False):
        candidates = [
            r'C:\Windows\Fonts\arialbd.ttf' if bold else r'C:\Windows\Fonts\arial.ttf',
            r'C:\Windows\Fonts\seguisb.ttf' if bold else r'C:\Windows\Fonts\segoeui.ttf',
        ]
        for c in candidates:
            if os.path.exists(c):
                return ImageFont.truetype(c, size)
        return ImageFont.load_default()

    f_title = load_font(44, bold=True)
    f_body = load_font(20, bold=False)
    f_lbl = load_font(18, bold=False)

    for name in names:
        d = os.path.join(tex_root, name)
        info = json.load(open(os.path.join(d, f'{name}_info.json')))
        title, desc = META[name]
        board = Image.new('RGB', (1920, 1080), bg_col)
        draw = ImageDraw.Draw(board)

        # Left swatch render
        sw_path = os.path.join(swatch_dir, f'{name}.jpg')
        sw = Image.open(sw_path).convert('RGB').resize((880, 760), Image.Resampling.LANCZOS)
        board.paste(sw, (36, 48))

        draw.text((36, 845), title, fill=fg_col, font=f_title)
        # Wrap description cleanly
        words, lines, cur = desc.split(), [], ''
        for w in words:
            test = f'{cur} {w}'.strip()
            if len(test) > 74:
                lines.append(cur)
                cur = w
            else:
                cur = test
        if cur:
            lines.append(cur)
        for idx, line in enumerate(lines[:3]):
            draw.text((36, 912 + idx * 28), line, fill=sub_col, font=f_body)

        # Right top: 2x3 map thumbnails
        h_mm = round(info['height_m'] * 1000)
        maps = [
            ('basecolor.jpg', 'Base color'),
            ('height.png', f'Height, {h_mm} mm'),
            ('normal_gl.png', 'Normal, OpenGL'),
            ('roughness.jpg', 'Roughness'),
            ('metallic.jpg', 'Metallic'),
            ('ao.jpg', 'Ambient occlusion'),
        ]
        thumb = 290
        gap_x, gap_y = 24, 48
        ox, oy = 948, 48
        for idx, (fname, label) in enumerate(maps):
            col_i, row_i = idx % 3, idx // 3
            px = ox + col_i * (thumb + gap_x)
            py = oy + row_i * (thumb + gap_y)
            im = Image.open(os.path.join(d, f'{name}_{fname}'))
            if im.mode.startswith('I'):
                arr = np.asarray(im, dtype=np.float32)
                lo, hi = float(arr.min()), float(arr.max())
                arr = ((arr - lo) / max(hi - lo, 1e-6) * 255).clip(0, 255).astype(np.uint8)
                im = Image.fromarray(arr).convert('RGB')
            else:
                im = im.convert('RGB')
            board.paste(im.resize((thumb, thumb), Image.Resampling.LANCZOS), (px, py))
            draw.text((px, py + thumb + 8), label, fill=fg_col, font=f_lbl)

        # Right bottom: 3x1 tiled strip proving seamlessness
        base = Image.open(os.path.join(d, f'{name}_basecolor.jpg')).convert('RGB')
        tile_sz = 306
        strip = Image.new('RGB', (tile_sz * 3, tile_sz))
        base_r = base.resize((tile_sz, tile_sz), Image.Resampling.LANCZOS)
        for k in range(3):
            strip.paste(base_r, (k * tile_sz, 0))
        strip = strip.crop((0, 0, 918, 250))
        board.paste(strip, (948, 748))
        tile_str = f'{info["tile_m"]:g}'
        draw.text((948, 1008), f'Repeats every {tile_str} m without a seam', fill=sub_col, font=f_lbl)

        out_path = os.path.join(boards_dir, f'{name}_board.jpg')
        board.save(out_path, quality=94, subsampling=0)
        print('board:', out_path, flush=True)


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--' in args:
        args = args[args.index('--') + 1:]
    if args and args[0] == '--swatches':
        sw_dir = args[1]
        names = args[2:] or list(SETS)
        render_swatches(sw_dir, names)
    elif args and args[0] == '--boards':
        tex_root = args[1]
        sw_dir = args[2]
        names = args[3:] or list(SETS)
        make_boards(tex_root, sw_dir, names)
    else:
        import numpy as np
        from scipy.spatial import cKDTree
        import generate_textures as t
        from generate_textures import F, N, xx, yy, spectral, worley, smooth, blur, erosion, hexc, mix, ramp, save
        PI2 = 2 * np.pi
        globals().update(locals())
        target = args[0] if args else 'textures'
        for s in args[1:] or SETS:
            t.small_tile(2.0)
            SETS[s](target)
