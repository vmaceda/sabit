"""Texture sets for Binondo and Escolta: deco_plaster, painted_shutter, canal_mud, glazed_tile, sign_board, gate_paint, bridge_steel.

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


# ------------------------------------------------------------------ signs, the painted gate and the bridge
FONTS = os.environ.get('SABIT_FONTS', '')      # a folder with NotoSerifTC_900Black.ttf, NotoSansTC_900Black.ttf (both SIL Open Font License)
# Invented shops: poetic names and a trade. (name, line underneath, ground, letters, face)
TALL = [('雲山麵館', '手工拉麵', '#f2e6c4', '#8c1712', 'Serif'), ('青禾藥材', '草本良方', '#1f6b4c', '#f6edcf', 'Serif'), ('海月珍珠', '養珠首飾', '#e9eef0', '#1b3f78', 'Sans'), ('晨星餅家', '新鮮出爐', '#c4231b', '#ffe9b0', 'Sans'),
        ('細針裁縫', '度身訂做', '#f3efe2', '#22242a', 'Sans'), ('墨海印刷', '名片請柬', '#e8b52c', '#7c1410', 'Sans'), ('長日鐘錶', '修理買賣', '#ece6d4', '#0f5a55', 'Serif'), ('翠石玉器', '天然翡翠', '#0f6d5a', '#f4e3a4', 'Serif'),
        ('靜夜香燭', '金紙蠟燭', '#a51a16', '#f7d274', 'Serif'), ('山霧茶莊', '烏龍普洱', '#efe3bd', '#1e4a2a', 'Serif'), ('月窗旅館', '冷氣房間', '#dfe8ec', '#b01d1a', 'Sans'), ('流雲綢緞', '布匹批發', '#8e1a3c', '#f6e2c0', 'Serif'),
        ('小舟餃子', '鮮肉韭菜', '#f0c43a', '#a3160f', 'Sans'), ('鐵牛五金', '工具螺絲', '#1d4a86', '#f4f1e6', 'Sans'), ('金穗米行', '白米雜糧', '#f1ead3', '#7b3a0c', 'Serif'), ('星河燈籠', '節慶裝飾', '#c01f18', '#ffd977', 'Serif')]
WIDE = [('東風雜貨行', '油鹽醬醋・南北乾貨', '#6d1512', '#e6b84a', 'Serif'), ('百味小吃店', '春捲・粥品・燒賣', '#d8a92c', '#74120e', 'Sans'), ('青瓷碗碟店', '批發零售', '#e6e6da', '#1f4d86', 'Serif'),
        ('老街咖啡室', '咖啡・奶茶・多士', '#17483b', '#efe0b2', 'Sans'), ('南窗書局', '文具・字典・紙張', '#23262c', '#dcb65c', 'Serif'), ('四季鮮果店', '芒果・香蕉・鳳梨', '#b3201a', '#fbeed0', 'Sans')]
TALL_CELL, WIDE_CELL, WIDE_TOP = (256, 604), (1024, 268), 1216      # pixels of the 2048 picture: eight tall signs a row, two wide ones


def _words(size, lines):
    """White words on black: (text, face, height of a letter, centre x, centre y, downwards?)."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('L', size)
    d = ImageDraw.Draw(im)
    for text, face, px, cx, cy, down in lines:
        f = ImageFont.truetype(os.path.join(FONTS, f'Noto{face}TC_900Black.ttf'), px)
        step = px * 1.12
        for n, ch in enumerate(text):
            o = (n - (len(text) - 1) / 2) * step
            d.text((cx, cy + o) if down else (cx + o, cy), ch, 255, font=f, anchor='mm')
    return np.asarray(im, F) / 255


def sign_board(out):
    """Shop signs of Chinatown, all in one picture: sixteen tall light boxes and six wide painted boards."""
    _set_tile(1.0)
    fine, mid, broad = spectral(651, 1.1, 60, 900), spectral(652, 1.8, 8, 160), spectral(653, 2.2, 2, 20)
    streak = spectral(654, 1.5, 10, 420, (1, 16))
    col, h, rough = np.zeros((N, N, 3), F) + 0.05, np.zeros((N, N), F), np.full((N, N), 0.35, F)

    def put(x, y, w, hh, entry, lit, n):
        name, under, ground, ink, face = entry
        s = (slice(y, y + hh), slice(x, x + w))
        u, v = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(hh) + 0.5) / hh)
        u, v = u.astype(F), v.astype(F)
        if w < hh:
            big, small = _words((w, hh), [(name, face, 124, w * 0.55, hh * 0.47, True)]), _words((w, hh), [(under, 'Sans', 26, w * 0.135, hh * 0.47, True)])
            line = ((np.abs(u - 0.225) < 0.006) & (np.abs(v - 0.47) < 0.36)).astype(F)
        else:
            px = 158 if len(name) < 5 else 146
            big, small = _words((w, hh), [(name, face, px, w * 0.5, hh * 0.42, False)]), _words((w, hh), [(under, 'Sans', 36, w * 0.5, hh * 0.86, False)])
            line = np.zeros_like(u)
        edge = np.minimum(np.minimum(u, 1 - u) * w, np.minimum(v, 1 - v) * hh)
        border = ((edge > 9) & (edge < 14)).astype(F)
        ink_mask = np.clip(big + small + line + border, 0, 1)
        worn = smooth(0.70, 0.80, 0.6 * mid[s] + 0.4 * fine[s]) * (0.35 if lit else 0.8)
        base = mix(np.broadcast_to(hexc(ground), (hh, w, 3)).astype(F), hexc(ink), ink_mask * (1 - worn))
        base = base * (0.86 + 0.20 * broad[s] + 0.06 * fine[s])[..., None]
        grime = np.clip(smooth(16, 0, edge) * 0.55 + smooth(0.55, 0.9, streak[s]) * (1 - v) * 0.30 + smooth(0.86, 1.0, v) * 0.45, 0, 0.85)
        if lit:                                                  # tubes behind acrylic: brighter down two lines, dark at the ends, and here and there one that is dying
            tubes = sum(np.exp(-((u - c) / 0.17) ** 2) for c in (0.30, 0.72))
            if n % 5 == 3:
                tubes = np.exp(-((u - 0.30) / 0.17) ** 2) + 0.25 * np.exp(-((u - 0.72) / 0.17) ** 2)
            base = base * (0.52 + 0.55 * np.clip(tubes, 0, 1) * smooth(0.0, 0.07, v) * smooth(1.0, 0.93, v))[..., None]
        base = mix(base, hexc('#33291d'), grime * (0.55 if lit else 0.8))
        col[s], h[s], rough[s] = base, 0.0016 * ink_mask * (1 - worn), np.clip((0.22 if lit else 0.48) + 0.4 * grime + 0.2 * worn, 0, 1)

    for n, e in enumerate(TALL):
        put(n % 8 * 256, n // 8 * 604, *TALL_CELL, e, True, n)
    for n, e in enumerate(WIDE):
        put(n % 2 * 1024, WIDE_TOP + n // 2 * 270, *WIDE_CELL, e, False, n)
    save(out, 'sign_board', h, np.clip(col, 0, 1), rough, np.zeros_like(h), 'Chinese shop signs with invented names: 16 tall light boxes, 6 wide painted boards. One picture, not a repeating texture.')


GATE_ROWS = {'beam': (0, 320), 'second': (320, 576), 'fret': (576, 704), 'petal': (704, 896), 'lattice': (896, 1280), 'red': (1280, 2048)}      # pixels from the top


def gate_paint(out):
    """Painted woodwork of a Chinese gate: bands that repeat along the beam, all under one coat of weather."""
    _set_tile(3.2)
    fine, mid, broad = spectral(661, 1.1, 80, 900), spectral(662, 1.8, 10, 200), spectral(663, 2.2, 2, 24)
    X, Y = xx * N, yy * N                                         # pixels: 640 to a metre
    col, h, gold = np.zeros((N, N, 3), F), np.zeros((N, N), F), np.zeros((N, N), F)
    red, blue, green, white, gilt = (hexc(c) for c in ('#8f1d16', '#1f3f82', '#1c6a52', '#e4dcc6', '#c9973a'))

    def ink(where, c, lift=0.0, metal=0.0):
        nonlocal col
        where = np.clip(where, 0, 1).astype(F)
        col = mix(col, c, where)
        h[:] = h * (1 - where) + lift * where
        gold[:] = gold * (1 - where) + metal * where

    def row(k):
        a, b = GATE_ROWS[k]
        return ((Y >= a) & (Y < b)).astype(F), (Y - a) / (b - a), b - a

    def line(d, w):                                               # a line where the distance d (pixels) is nought
        return smooth(w + 1.2, w - 1.2, np.abs(d))
    ink(np.ones((N, N), F), red)

    # -- the big beam: pointed panels, nested in blue and green, with clouds inside and gilded raised lines
    on, v, H = row('beam')
    c = np.abs(((xx * 2) % 1) - 0.5) * 1024                       # distance from the middle of a panel, two panels along
    y = np.abs(v - 0.5) * H
    tip = c + np.maximum(y - 20, 0) * 0.75                        # its pointed end
    ink(on, blue)
    for k, (at, paint) in enumerate(((430, green), (385, white), (376, blue), (330, white), (321, green), (285, white))):
        ink(on * smooth(at + 1, at - 1, tip), paint)
    ink(on * smooth(277, 275, tip), hexc('#a8261b'))
    for at in (430, 376, 321, 277):
        ink(on * line(tip - at, 3), gilt, 0.0022, 1)
    s = ((xx * 16) % 1 - 0.5) * 128
    for sign, off in ((1, 0), (-1, 64)):                         # scrolls of cloud
        q = ((X + off) % 128) - 64
        r = np.hypot(q, (v - 0.5) * H - sign * 34)
        a = np.arctan2((v - 0.5) * H - sign * 34, q * sign)
        ink(on * smooth(272, 262, tip) * line((r - 8 - (a + np.pi) * 5.2), 3.2) * (r < 46), gilt, 0.0020, 1)
    r = np.hypot(np.minimum(X % 1024, 1024 - X % 1024) * 1.0, (v - 0.5) * H)      # a flower of rings where two panels meet
    a = np.arctan2((v - 0.5) * H, ((X + 512) % 1024) - 512)
    lobes = r * (1 - 0.10 * np.cos(a * 8))
    for at, paint in ((96, white), (90, green), (64, white), (58, blue), (34, white), (29, hexc('#a8261b'))):
        ink(on * smooth(at + 1, at - 1, lobes), paint)
    ink(on * (line(lobes - 90, 2.5) + line(lobes - 58, 2.5) + smooth(13, 11, r)), gilt, 0.0022, 1)
    ink(on * smooth(H / 2 - 18, H / 2 - 16, y), green)
    ink(on * line(y - (H / 2 - 18), 3), gilt, 0.0022, 1)

    # -- the second beam: red ground, long key pattern between two lines
    def key(k, ground, unit):
        on, v, H = row(k)
        ink(on, ground)
        cell = np.floor(((X % unit) / unit) * 8), np.floor(np.clip((v - 0.2) / 0.6, 0, 0.999) * 6)
        art = ('########', '#......#', '#.####.#', '#.#..#.#', '#.#.##.#', '..#....#')
        g = np.array([[ch == '#' for ch in line_] for line_ in art], F)[cell[1].astype(int), cell[0].astype(int)]
        ink(on * g * (np.abs(v - 0.5) < 0.3), gilt, 0.0016, 1)
        ink(on * (np.abs(np.abs(v - 0.5) - 0.40) < 0.028), gilt, 0.0018, 1)
    key('second', green, 256)
    key('fret', red, 128)

    # -- a row of lotus petals
    on, v, H = row('petal')
    q = np.abs((X % 128) - 64)
    petal = q - 58 * np.sqrt(np.clip(1 - (1 - v) ** 3, 0, 1))
    ink(on, blue)
    ink(on * smooth(1, -1, petal), white)
    ink(on * smooth(1, -1, petal + 9), np.where(((X // 128) % 2 > 0)[..., None], green, hexc('#a8261b')))
    ink(on * line(petal, 3), gilt, 0.0020, 1)
    ink(on * smooth(1, -1, q - 14 * np.clip(v * 2 - 0.5, 0, 1)), gilt, 0.0016, 1)

    # -- pierced lattice: gilded bars over the dark behind
    on, v, H = row('lattice')
    ink(on, hexc('#1a0d0a'), -0.02)
    y = v * H
    a1, a2 = (X + y) % 64, (X - y) % 64
    ink(on * np.maximum(line(a1 - 32, 6), line(a2 - 32, 6)), hexc('#7a1c14'), 0.004)
    ink(on * smooth(15, 12, np.hypot((X % 64) - 32, ((y + 32) % 64) - 32)), gilt, 0.007, 1)
    ink(on * (np.abs(v - 0.5) > 0.44), red, 0.008)

    # -- weather over all of it: crazing, flakes down to the primer, faded crowns, soot that ran down
    d, _ = worley(664, 260, 0.03)
    craze = smooth(0.03, 0.006, np.abs(d[..., 1] - d[..., 0])) * smooth(0.35, 0.65, mid)
    flake = smooth(0.665, 0.70, 0.50 * mid + 0.25 * broad + 0.25 * fine)
    bare = smooth(0.72, 0.76, 0.50 * mid + 0.25 * broad + 0.25 * fine)
    soot = _run_down(smooth(0.55, 0.85, spectral(665, 1.5, 6, 260, (1, 8))), 0.10) * (0.5 + 0.5 * broad)
    col = col * (0.80 + 0.30 * broad + 0.10 * (fine - 0.5))[..., None]
    col = mix(col, hexc('#b8543c'), flake * (1 - bare) * 0.75)
    col = mix(col, hexc('#6b5641'), bare * 0.9)
    col = mix(col, hexc('#2a1c15'), np.clip(craze * 0.55 + soot * 0.55, 0, 0.8))
    worn = np.clip(flake, 0, 1)
    h2 = h - 0.0010 * flake - 0.0012 * bare - 0.0006 * craze + 0.0003 * fine
    rough = np.clip(0.36 + 0.12 * mid + 0.30 * worn + 0.25 * soot - 0.06 * gold, 0.25, 0.92).astype(F)
    save(out, 'gate_paint', h2.astype(F), np.clip(col, 0, 1), rough, np.clip(gold * (1 - worn) * 0.85, 0, 1).astype(F),
         'Painted beams of a Chinatown gate in bands: panels with gilded raised lines, key patterns, lotus petals, pierced lattice, red lacquer. Crazed, flaked and sooty.')


def bridge_steel(out):
    """Riveted plate of an old steel bridge: many coats of grey-green paint, rust at the rivets and running from them."""
    _set_tile(2.0)
    fine, mid, broad = spectral(671, 1.1, 80, 900), spectral(672, 1.8, 10, 220), spectral(673, 2.2, 2, 24)
    # the top quarter metre holds two rows of rivets, 12.5 cm apart; a plate seam runs under them
    X, Y = xx * 2.0, yy * 2.0
    dome, ring = np.zeros((N, N), F), np.zeros((N, N), F)
    for y0, off in ((0.065, 0.0), (0.185, 0.0625)):
        r = np.hypot(((X + off) % 0.125) - 0.0625, Y - y0)
        dome = np.maximum(dome, np.sqrt(np.clip(1 - (r / 0.019) ** 2, 0, 1)))
        ring = np.maximum(ring, smooth(0.040, 0.018, r))
    seam = smooth(0.006, 0.001, np.abs(Y - 0.25)) + smooth(0.006, 0.001, np.minimum(Y, 2 - Y))
    chips = 0.45 * mid + 0.25 * broad + 0.30 * fine
    rust = np.clip(smooth(0.64, 0.70, chips + 0.10 * ring * smooth(0.4, 0.7, broad) + 0.10 * np.clip(seam, 0, 1)), 0, 1)
    blister = smooth(0.54, 0.62, chips) * (1 - rust)
    run = _run_down(np.clip(rust * 0.6 + ring * smooth(0.45, 0.7, mid) * 0.7, 0, 1), 0.11) * (0.35 + 0.65 * spectral(674, 1.4, 20, 500, (1, 12)))
    h = (0.0105 * dome + 0.0008 * blister - 0.0009 * rust * (1 - dome) - 0.004 * np.clip(seam, 0, 1) + 0.0007 * mid + 0.0003 * fine).astype(F)
    paint = ramp(np.clip(0.55 * broad + 0.30 * mid + 0.15 * fine, 0, 1), (0.0, '#46555a'), (0.5, '#5a6a6e'), (1.0, '#74827f'))
    iron = ramp(np.clip(0.5 * fine + 0.5 * mid, 0, 1), (0.0, '#3d1f12'), (0.5, '#6e3518'), (1.0, '#96532a'))
    col = mix(paint, hexc('#7b5236'), np.clip(run * 0.9, 0, 0.6))
    col = mix(col, iron, rust)
    col = mix(col, hexc('#23282a'), np.clip(seam, 0, 1) * 0.6)
    rough = np.clip(0.44 + 0.10 * mid + 0.38 * rust + 0.22 * np.clip(run, 0, 1), 0.3, 0.95).astype(F)
    save(out, 'bridge_steel', h, np.clip(col, 0, 1), rough, (0.10 * rust).astype(F), 'Riveted bridge plate under old grey-green paint, rust at chips and rivets with streaks below. Two rivet rows in the top 25 cm of the tile.')


def _fronts(out, what, seed, rough0, note):
    """Sixteen pictures from render_binondo_fronts.py in one, under dust, rain marks and grime in the corners."""
    from PIL import Image
    folder = os.environ['SABIT_FRONTS']
    _set_tile(1.0)
    fine, mid, broad = spectral(seed, 1.1, 60, 900), spectral(seed + 1, 1.8, 8, 200), spectral(seed + 2, 2.2, 2, 24)
    streak = spectral(seed + 3, 1.5, 12, 500, (1, 14))
    im = Image.new('RGB', (N, N))
    c = N // 4
    for n in range(16):
        im.paste(Image.open(os.path.join(folder, f'{what}_{n:02d}.png')).convert('RGB').resize((c, c), Image.LANCZOS), (n % 4 * c, n // 4 * c))
    a = np.asarray(im, F) / 255
    col = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4).astype(F)
    u, v = (xx * 4) % 1, (yy * 4) % 1
    edge = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
    grime = np.clip(smooth(0.05, 0.0, edge) * 0.45 + smooth(0.55, 0.88, streak) * (1 - 0.6 * v) * 0.22 + smooth(0.90, 1.0, v) * 0.35 + smooth(0.6, 0.8, mid) * 0.12, 0, 0.75)
    col = mix(col * (0.90 + 0.14 * broad + 0.05 * fine)[..., None], hexc('#3a3024'), grime)
    save(out, what_name[what], (0.0006 * mid + 0.0004 * fine).astype(F), np.clip(col, 0, 1), np.clip(rough0 + 0.35 * grime + 0.1 * mid, 0, 1).astype(F), np.zeros((N, N), F), note)


what_name = {'shop': 'shop_front', 'window': 'window_wall'}


def shop_front(out):
    _fronts(out, 'shop', 681, 0.34, 'Sixteen ground floors of Chinatown shops, 2.7 m square: twelve open and lit, three rolling shutters, one gated stair. One picture, not a repeating texture.')


def window_wall(out):
    _fronts(out, 'window', 691, 0.30, 'Sixteen windows, 1.9 by 1.6 m: glass louvres, casements, shell, timber louvres, air conditioners; the first eight dark, the last eight lit. One picture, not a repeating texture.')


SETS = {
    'deco_plaster': deco_plaster,
    'painted_shutter': painted_shutter,
    'canal_mud': canal_mud,
    'glazed_tile': glazed_tile,
    'sign_board': sign_board,
    'gate_paint': gate_paint,
    'bridge_steel': bridge_steel,
    'shop_front': shop_front,
    'window_wall': window_wall,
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
