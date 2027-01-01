"""Texture sets for the four malls.

    python blender/generate_mall_textures.py textures [set ...]        # needs numpy, scipy, pillow
    python blender/generate_mall_textures.py --boards [set ...]

Megamall: terrazzo, barcode_panel, ice_rink, ceiling_grid. Ali Mall: terrazzo_brown, tile_orange, ramp_concrete, wood_veneer.
Glorietta: marble_inlay, timber_slat, green_wall, plaster_sand. Mall of Asia: bay_paver, facade_panel, porcelain, shop_glass, globe_steel, stucco_cream.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate_textures as t  # noqa: E402
import generate_wild_textures as gw  # noqa: E402
from generate_textures import F, N, blur, hexc, mix, ramp, save, smooth, spectral, warp, worley, xx, yy  # noqa: E402

ZERO = np.zeros((N, N), F)


def tile(m):
    t.TILE = float(m)
    t.PX = t.TILE / N


def line(u, n, wide):
    """1 on the joints of n equal fields along u, `wide` in fractions of the picture."""
    d = np.abs((u * n + 0.5) % 1 - 0.5) / n
    return smooth(wide, wide * 0.55, d).astype(F)


def field(n, seed, k=4):
    """Random numbers per square of an n x n grid."""
    i, j = (yy * n).astype(int) % n, (xx * n).astype(int) % n
    return np.random.default_rng(seed).random((n, n, k)).astype(F)[i, j]


def chips(seed, count, size, edge=0.1):
    """Stone chips: polygons with a gap between them. Returns the mask and four random numbers per chip."""
    d, i = worley(seed, count)
    r = np.random.default_rng(seed + 9).random((count, 4)).astype(F)[i]
    gap = d[..., 1] - d[..., 0]
    return smooth(edge, edge + 0.08, gap - (1 - size) * r[..., 0]), r


def scratches(seed, count, long, wide, curve=0.0, dark=(0.3, 1.0)):
    """Fine lines that wrap round, straight or bent. 0..1."""
    from PIL import Image, ImageDraw
    r = np.random.default_rng(seed)
    im = Image.new('L', (N, N), 0)
    d = ImageDraw.Draw(im)
    for _ in range(count):
        x, y, a, l = r.random() * N, r.random() * N, r.random() * 6.283, long * N * (0.3 + r.random())
        k = curve * (r.random() - 0.5) * 2
        P, s = [], 14
        for q in range(s + 1):
            P.append((x, y))
            x, y, a = x + math.cos(a) * l / s, y + math.sin(a) * l / s, a + k / s
        v = int(255 * r.uniform(*dark))
        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                if any(-9 < p[0] + ox < N + 9 and -9 < p[1] + oy < N + 9 for p in P):
                    d.line([(p[0] + ox, p[1] + oy) for p in P], fill=v, width=max(1, round(wide * (0.6 + 0.8 * r.random()))))
    return blur(np.asarray(im, F) / 255, 0.6)


# ------------------------------------------------------------------ Megamall
def _terrazzo(seed, base, stone, count=(9000, 26000)):
    col = np.ones((N, N, 3), F) * hexc(base)
    n = spectral(seed, 2.2, 2, 120)
    col = col * (0.93 + 0.12 * n)[..., None]
    mask = ZERO.copy()
    for k, c in enumerate(count):
        a, r = chips(seed + 5 + k, c, 0.55 if k == 0 else 0.5, 0.12)
        pick = np.array([hexc(s) for s in stone], F)[(r[..., 1] * len(stone)).astype(int) % len(stone)]
        a = a * (r[..., 2] > (0.35 if k == 0 else 0.45))
        col = mix(col, pick * (0.85 + 0.3 * r[..., 3])[..., None], a * 0.92)
        mask = np.maximum(mask, a)
    return col, mask


def terrazzo(out):
    tile(3.0)
    col, a = _terrazzo(701, '#d3d0c8', ['#8f8b82', '#e8e5dd', '#b8a888', '#6f6d68', '#c8c2b4', '#a89878'])
    brass = np.maximum(line(xx, 2, 0.0016), line(yy, 2, 0.0016))
    seam = np.maximum(line(xx, 2, 0.0024), line(yy, 2, 0.0024))
    f = field(2, 702)
    col = col * (0.95 + 0.08 * f[..., 0])[..., None]
    wear = smooth(0.35, 0.75, spectral(703, 2.6, 1, 7))
    s = scratches(704, 520, 0.05, 1.0, 0.7)
    col = mix(col, hexc('#8c877c') * np.ones_like(col), 0.10 * wear + 0.10 * s)
    col = mix(col, np.ones_like(col) * hexc('#6a675f'), seam * 0.7)
    col = mix(col, np.ones_like(col) * hexc('#b8924e'), brass)
    h = 0.0004 * a - 0.0009 * seam + 0.0008 * brass - 0.00012 * s + 0.0002 * spectral(705, 2, 1, 30)
    rough = 0.13 + 0.17 * wear + 0.10 * s + 0.06 * spectral(706, 1.6, 8, 300) + 0.12 * seam
    save(out, 'terrazzo', h, col, np.clip(rough, 0.1, 0.45), brass * 0.9, 'Polished pale terrazzo, grey, cream and gold chips, brass strips every 1.5 m, the wax worn along the walking lines.', 0.5)


def terrazzo_brown(out):
    tile(3.0)
    col, a = _terrazzo(711, '#a98a6c', ['#6e5540', '#cbb596', '#8a6a4c', '#e0d0b0', '#4c3a2c', '#b87a4c'], (7000, 22000))
    i, j = (yy * 4).astype(int), (xx * 4).astype(int)
    pale = ((i + j) % 2).astype(F)
    f = field(4, 712)
    col = mix(col * 0.80, np.clip(col * 0.55 + hexc('#cbb596') * 0.55, 0, 1), pale)
    repair = (f[..., 1] > 0.88).astype(F)
    col = mix(col, col.mean(-1, keepdims=True) * np.array([1.18, 1.0, 0.82], F) * 1.05, repair * 0.6)
    col = col * (0.88 + 0.2 * f[..., 0])[..., None]
    zinc = np.maximum(line(xx, 4, 0.0016), line(yy, 4, 0.0016))
    seam = np.maximum(line(xx, 4, 0.0034), line(yy, 4, 0.0034))
    d, _ = worley(713, 90, 0.05)
    crack = smooth(0.03, 0.008, d[..., 1] - d[..., 0]) * smooth(0.6, 0.8, spectral(714, 2.4, 1, 9))
    wear = smooth(0.3, 0.75, spectral(715, 2.6, 1, 8))
    s = scratches(716, 700, 0.05, 1.2, 0.6)
    wax = blur(seam, 14) * 2.2 * spectral(717, 2, 3, 60)
    col = mix(col, np.ones_like(col) * hexc('#2c221a'), np.clip(crack * 0.8 + wax * 0.5 + seam * 0.5 + s * 0.12, 0, 1))
    col = mix(col, np.ones_like(col) * hexc('#8c8a84'), zinc * 0.9)
    h = 0.0004 * a - 0.0011 * seam + 0.0008 * zinc - 0.0012 * crack - 0.0002 * s + 0.0006 * f[..., 2]
    rough = 0.24 + 0.2 * wear + 0.15 * crack + 0.10 * s + 0.08 * spectral(718, 1.6, 8, 300)
    save(out, 'terrazzo_brown', h, col, np.clip(rough, 0.18, 0.6), zinc * 0.7, 'Old terrazzo in brown and cream squares with zinc strips, cracked corners, wax in the joints and repairs that do not match.', 0.6)


def barcode_panel(out):
    tile(6.0)
    r = np.random.default_rng(721)
    cuts, x = [0.0], 0.0
    while x < 0.97:
        x += r.choice([0.012, 0.02, 0.03, 0.045, 0.06, 0.085])
        cuts.append(min(x, 1.0))
    cuts[-1] = 1.0
    k = np.clip(np.searchsorted(np.array(cuts), xx[0], side='right') - 1, 0, len(cuts) - 2)
    lo, hi = np.array(cuts)[k], np.array(cuts)[k + 1]
    n = len(cuts) - 1
    tone = r.random((n, 3)).astype(F)
    tone[-1, 0] = 0.9 if tone[0, 0] < 0.5 else 0.1
    T = np.broadcast_to(tone[k][None], (N, N, 3))
    edge = np.minimum(xx - lo[None], hi[None] - xx).astype(F)
    silver = (T[..., 0] > 0.55).astype(F)
    raised = 0.022 * T[..., 1] + 0.004
    joint = smooth(0.0016, 0.0006, edge)
    cross = line((yy + 0.5 * T[..., 2]) % 1, 1, 0.0012)
    j = np.maximum(joint, cross)
    brush = spectral(722, 1.2, 40, 1000, (1, 24))
    pale, dark = hexc('#c4c8ca'), hexc('#70767b')
    col = mix(np.ones((N, N, 3), F) * pale, np.ones((N, N, 3), F) * hexc('#90959a'), silver)
    col = mix(col, np.ones((N, N, 3), F) * dark, (T[..., 0] > 0.86).astype(F)) * (0.92 + 0.14 * brush)[..., None]
    dots = smooth(0.30, 0.22, np.hypot((xx * 240) % 1 - 0.5, (yy * 240) % 1 - 0.5)) * silver                # fine holes punched in the grey ones
    col = col * (1 - 0.16 * dots)[..., None]
    v = (yy + 0.5 * T[..., 2]) % 1
    run = np.exp(-v * 9) * smooth(0.5, 0.85, spectral(723, 1.6, 6, 400, (1, 14)))
    col = mix(col, np.ones_like(col) * hexc('#7c7a72'), np.clip(run * 0.25 + 0.06 * spectral(724, 2.2, 1, 20), 0, 1))
    u = np.minimum(np.abs(xx - lo[None] - 0.008), np.abs(hi[None] - xx - 0.008))
    w = np.minimum(np.abs(((yy * 8) % 1) - 0.5) / 8, 1)
    screw = smooth(0.0022, 0.0015, np.hypot(u, w)) * (hi - lo > 0.04)[None]
    col = mix(col, np.ones_like(col) * hexc('#55585a'), np.clip(j * 0.9 + screw * 0.6, 0, 1))
    h = raised * (1 - 0.3 * j) - 0.012 * j - 0.0015 * screw + 0.0006 * spectral(725, 2.4, 1, 10)
    rough = mix(np.ones((N, N, 1), F) * 0.42, np.ones((N, N, 1), F) * 0.27, silver)[..., 0] + 0.1 * brush * silver + 0.2 * run
    save(out, 'barcode_panel', h, col, np.clip(rough, 0.2, 0.7), silver * 0.75 * (1 - run * 0.5), 'Grey, dark and pale silver metal panels in upright stripes of uneven width, finely punched, with faint water marks. The pattern is our own.', 0.8)


def ice_rink(out):
    tile(4.0)
    n = spectral(731, 2.4, 1, 60)
    a, b = scratches(732, 2600, 0.12, 1.3, 1.6, (0.2, 1)), scratches(733, 900, 0.25, 2.0, 2.4, (0.4, 1))
    s = np.clip(a * 0.8 + b, 0, 1)
    snow = smooth(0.62, 0.9, spectral(734, 1.8, 3, 200)) * 0.6 + blur(s, 3) * 0.5
    col = ramp(n, (0, '#b4d2de'), (0.5, '#cbe2ea'), (1, '#e0f0f4'))
    bub = spectral(735, 1.0, 100, 900)
    col = col * (0.95 + 0.07 * bub)[..., None]
    col = mix(col, np.ones_like(col) * hexc('#f6fbfc'), np.clip(s * 0.65 + snow * 0.6, 0, 1))
    h = -0.0012 * s + 0.0006 * snow + 0.0012 * n
    save(out, 'ice_rink', h, col, np.clip(0.07 + 0.35 * snow + 0.28 * s + 0.05 * n, 0.05, 0.55), ZERO, 'Skating ice: pale blue white, thousands of curved scratches with snow dust in them.', 0.3)


def ceiling_grid(out):
    tile(2.4)
    n = 4
    f = field(n, 741)
    u, v = (xx * n) % 1, (yy * n) % 1
    e = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v)) / n * 2.4             # metres to the nearest bar
    bar = smooth(0.014, 0.011, e)
    pore = smooth(0.62, 0.8, spectral(742, 0.4, 150, 900)) * (1 - bar)
    hole, _ = worley(743, 9000)
    pin = smooth(0.24, 0.14, hole[..., 0]) * (1 - bar)
    vent = (f[..., 0] > np.sort(f[::512, ::512, 0].ravel())[-2]).astype(F) * (1 - bar)
    slot = ((v * 14) % 1 < 0.45).astype(F) * vent * (e > 0.05)
    miss = ZERO
    stain = smooth(0.55, 0.75, spectral(744, 2.6, 1, 14)) * (f[..., 1] > 0.72)
    ring = np.exp(-((spectral(744, 2.6, 1, 14) - 0.58) / 0.03) ** 2) * (f[..., 1] > 0.72)
    col = np.ones((N, N, 3), F) * hexc('#e2e0da') * (0.93 + 0.09 * f[..., 2])[..., None]
    col = mix(col, np.ones_like(col) * hexc('#b99c6a'), np.clip(stain * 0.10 + ring * 0.14, 0, 1))
    col = col * (1 - 0.35 * pore - 0.4 * pin)[..., None]
    col = mix(col, np.ones_like(col) * hexc('#f0efec'), bar)
    col = mix(col, np.ones_like(col) * hexc('#1a1a1a'), np.clip(slot + miss * 0.95, 0, 1))
    h = 0.008 * bar - 0.0016 * pore - 0.0022 * pin - 0.012 * slot - 0.016 * miss + 0.0015 * f[..., 3] * (1 - bar)
    save(out, 'ceiling_grid', h, col, np.clip(0.86 - 0.35 * bar + 0.05 * pore, 0.4, 0.94), ZERO, 'Ceiling tiles 60 cm wide in a metal grid: pinholes, a vent, faint water stains.', 1.0)


# ------------------------------------------------------------------ Ali Mall
def tile_orange(out):
    tile(1.2)
    n = 12
    f = field(n, 751)
    u, v = (xx * n) % 1, (yy * n) % 1
    e = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v)) * 0.1
    grout = smooth(0.0026, 0.0016, e)
    dome = np.clip(e / 0.012, 0, 1) ** 0.5
    glaze = spectral(752, 2.0, 3, 120)
    col = ramp(np.clip(0.25 + 0.4 * f[..., 0] + 0.35 * glaze - 0.3 * (1 - dome), 0, 1), (0, '#7a3d1a'), (0.45, '#bd6530'), (0.8, '#d2823f'), (1, '#e6ab70'))
    dark = (f[..., 1] > 0.7).astype(F)
    col = mix(col, col * np.array([0.62, 0.55, 0.52], F), dark * 0.8)
    d, _ = worley(753, 6000, 0.01)
    crackle = smooth(0.035, 0.01, d[..., 1] - d[..., 0]) * (f[..., 2] > 0.35)
    chip = smooth(0.70, 0.76, spectral(754, 1.9, 6, 160) + 0.25 * (1 - dome)) * (f[..., 3] > 0.72)
    col = mix(col, col * 0.55, crackle * 0.45)
    col = mix(col, np.ones_like(col) * hexc('#9a5a40') * (0.8 + 0.3 * glaze)[..., None], chip)
    dirt = spectral(755, 2.0, 2, 200)
    col = mix(col, np.ones_like(col) * hexc('#a09788') * (0.55 + 0.6 * dirt)[..., None], grout)
    h = 0.0045 * dome * (1 - grout) + 0.0006 * glaze - 0.0022 * chip - 0.0002 * crackle + 0.001 * f[..., 0]
    save(out, 'tile_orange', h, col, np.clip(0.13 + 0.12 * glaze + 0.55 * grout + 0.55 * chip + 0.05 * crackle, 0.1, 0.9), ZERO, 'Glazed 10 cm tiles in burnt orange and brown, fine crackle, some chipped to the clay, grey joints.', 0.8)


def ramp_concrete(out):
    tile(4.0)
    n = spectral(761, 2.4, 1, 80)
    fine = spectral(762, 1.1, 60, 1000)
    rib = 0.5 + 0.5 * np.cos((yy + (spectral(763, 2.4, 1, 6) - 0.5) * 0.004) * 2 * np.pi * 40)
    rib = rib ** 1.6
    worn = smooth(0.4, 0.8, spectral(764, 2.4, 1, 10))
    band = lambda c, w: np.exp(-(((xx - c + 0.5) % 1 - 0.5 + (spectral(765, 2.4, 1, 5, (4, 1)) - 0.5) * 0.02) / w) ** 4)
    tyre = np.clip(band(0.29, 0.055) + band(0.73, 0.055), 0, 1) * (0.55 + 0.45 * spectral(766, 1.6, 2, 200, (1, 0.2)))
    oil = 0.45 * smooth(0.70, 0.95, spectral(767, 2.0, 2, 40)) * np.exp(-(((xx - 0.51)) / 0.09) ** 2)
    yellow = smooth(0.016, 0.013, np.abs(xx - 0.035)) * smooth(0.45, 0.6, spectral(768, 1.6, 3, 300) + 0.2)
    pit = smooth(0.70, 0.80, spectral(769, 0.9, 80, 700))
    col = ramp(np.clip(0.2 + 0.55 * n + 0.2 * fine + 0.1 * rib, 0, 1), (0, '#6c675f'), (0.5, '#989188'), (1, '#bcb6aa'))
    col = mix(col, np.ones_like(col) * hexc('#1f1e1c'), np.clip(tyre * 0.68 + oil * 0.75, 0, 0.92))
    col = mix(col, np.ones_like(col) * hexc('#c39a2c') * (0.7 + 0.4 * fine)[..., None], yellow * 0.85)
    col = col * (1 - 0.3 * pit)[..., None]
    h = 0.008 * rib * (1 - 0.6 * worn) * (1 - 0.35 * tyre) + 0.002 * n + 0.0008 * fine - 0.0016 * pit + 0.0004 * yellow
    save(out, 'ramp_concrete', h, col, np.clip(0.82 + 0.08 * fine - 0.22 * tyre - 0.4 * oil - 0.1 * yellow, 0.3, 0.95), ZERO, 'Car park ramp: ribs across the slope, two black tyre bands, oil down the middle, a worn yellow edge line.', 1.0)


def wood_veneer(out):
    tile(2.4)
    n = 4
    k = (xx * n).astype(int) % n
    r = np.random.default_rng(771).random((n, 4)).astype(F)[k]
    u = (xx * n) % 1
    shift = r[..., 0]
    # flame grain: contours of a tall cone, book-matched from panel to panel
    m = np.where(k % 2 == 0, u, 1 - u) - 0.5
    wob = spectral(772, 2.4, 1, 14, (1, 0.35))
    cone = np.sqrt((m * 1.6) ** 2 + 0.02) * 1.6 + 0.30 * np.cos(2 * np.pi * (yy + shift)) * np.exp(-(m * 2.6) ** 2) + 0.16 * (wob - 0.5)
    ring = 0.5 + 0.5 * np.sin(cone * 95)
    fibre = spectral(773, 1.1, 20, 1000, (1, 30))
    pore = smooth(0.70, 0.84, spectral(774, 0.8, 120, 1000, (1, 18)))
    tone = np.clip(0.22 + 0.34 * ring ** 1.6 + 0.26 * fibre + 0.25 * (r[..., 1] - 0.5), 0, 1)
    col = ramp(tone, (0, '#40291a'), (0.4, '#6d4a2f'), (0.75, '#916442'), (1, '#b48a60'))
    col = col * (1 - 0.35 * pore)[..., None]
    e = np.minimum(u, 1 - u) / n * 2.4
    joint = smooth(0.006, 0.004, e)
    lift = np.exp(-e / 0.02) * smooth(0.55, 0.8, spectral(775, 1.8, 2, 60, (1, 1)))
    label = np.zeros((N, N), F)
    q = np.random.default_rng(776)
    for _ in range(5):
        a, b, w, h = q.random(), q.random(), 0.02 + 0.03 * q.random(), 0.015 + 0.03 * q.random()
        dx, dy = np.abs((xx - a + 0.5) % 1 - 0.5), np.abs((yy - b + 0.5) % 1 - 0.5)
        label = np.maximum(label, smooth(0.0015, 0.0, np.maximum(dx - w, dy - h)) * smooth(0.35, 0.6, spectral(777, 1.8, 6, 300)))
    col = mix(col, col * 1.35 + 0.06, label * 0.7)
    col = mix(col, np.ones_like(col) * hexc('#c4a47c'), lift * 0.6)
    col = mix(col, np.ones_like(col) * hexc('#0f0b08'), joint)
    h = 0.0016 * (1 - joint) - 0.0002 * pore + 0.0008 * lift + 0.0001 * fibre + 0.0001 * label
    save(out, 'wood_veneer', h, col, np.clip(0.38 + 0.12 * fibre + 0.25 * label + 0.2 * lift + 0.3 * joint, 0.3, 0.8), ZERO, 'Walnut veneer panels 60 cm wide, mirrored in pairs, a black joint between, edges lifting, marks of old stickers.', 0.6)


# ------------------------------------------------------------------ Glorietta
def _marble(seed, a, b, c, vein):
    w1, w2 = spectral(seed, 2.4, 1, 20), spectral(seed + 1, 2.4, 1, 20)
    n = warp(spectral(seed + 2, 2.2, 1, 40), w1, w2, 0.16)
    v = np.exp(-(np.abs(warp(spectral(seed + 3, 2.6, 1, 16), w2, w1, 0.12) - 0.5) / 0.012)) * smooth(0.3, 0.6, spectral(seed + 4, 2.2, 1, 12))
    v2 = np.exp(-(np.abs(warp(spectral(seed + 5, 2.4, 3, 40), w1, w2, 0.08) - 0.5) / 0.010)) * smooth(0.45, 0.7, spectral(seed + 6, 2.2, 2, 14)) * 0.6
    col = ramp(n, (0, a), (0.5, b), (1, c))
    return mix(col, np.ones_like(col) * hexc(vein), np.clip(v * 0.7 + v2 * 0.6, 0, 0.85)), n


def marble_inlay(out):
    tile(4.0)
    pale, n = _marble(781, '#d2c5ac', '#dfd3bd', '#ebe3d2', '#8f7650')
    dark, _ = _marble(791, '#5c4630', '#7a6044', '#94785a', '#d8c4a0')
    rose, _ = _marble(801, '#a07a5a', '#b8906c', '#c8a684', '#6a4a34')
    f = field(4, 782)
    pale = pale * (0.94 + 0.10 * f[..., 0])[..., None]
    X, Y = (xx * 1 - 0.5), (yy * 1 - 0.5)
    r = np.hypot(X, Y) * 4                                                   # metres from the middle of the tile
    X2, Y2 = (xx + 0.5) % 1 - 0.5, (yy + 0.5) % 1 - 0.5
    r2 = np.hypot(X2, Y2) * 4
    band = lambda d, a, b: smooth(a - 0.003, a + 0.003, d) * smooth(b + 0.003, b - 0.003, d)
    ring = np.clip(band(r, 1.42, 1.56) + band(r, 0.60, 0.66), 0, 1)
    col = mix(pale, dark, ring)
    a = np.arctan2(Y, X)
    star = band(r, 0.0, 0.59) * (0.5 + 0.5 * np.sign(np.cos(a * 8)))
    col = mix(col, rose, star)
    col = mix(col, dark, band(r2, 0.0, 0.34))
    col = mix(col, rose, band(r2, 0.0, 0.20))
    cut = np.zeros((N, N), F)
    for q, d in ((r, 1.42), (r, 1.56), (r, 0.60), (r, 0.66), (r2, 0.34), (r2, 0.20)):
        cut = np.maximum(cut, smooth(0.004, 0.002, np.abs(q - d)))
    joint = np.maximum(line(xx, 4, 0.0007), line(yy, 4, 0.0007)) * (1 - np.clip(ring + star, 0, 1))
    cut = np.maximum(cut, joint)
    wear = smooth(0.35, 0.75, spectral(783, 2.6, 1, 7))
    s = scratches(784, 420, 0.05, 1.0, 0.6)
    col = mix(col, np.ones_like(col) * hexc('#5c5040'), cut * 0.7 + s * 0.08)
    save(out, 'marble_inlay', -0.0008 * cut - 0.0001 * s + 0.0003 * n, col, np.clip(0.12 + 0.16 * wear + 0.08 * s + 0.2 * cut + 0.04 * n, 0.1, 0.45), ZERO, 'Cream marble slabs of 1 m with brown veins, inlaid rings and stars in darker stone, dull along the walking lines.', 0.4)


def timber_slat(out):
    tile(2.0)
    n = 25                                                                   # 6 cm slats, 2 cm gaps
    k = (xx * n).astype(int) % n
    r = np.random.default_rng(811).random((n, 4)).astype(F)[k]
    u = (xx * n) % 1
    e = np.minimum(u, 0.75 - u) / n * 2.0
    slat = smooth(-0.0005, 0.0012, e)
    grain = gw.grain(812, 'y')
    # every slat has its own piece of the grain
    roll = (r[..., 1] * N).astype(int)
    grain = grain[(yy * N).astype(int) - roll, (xx * N).astype(int)]
    ringy = 0.5 + 0.5 * np.sin((grain * 7 + u * 3 + r[..., 2] * 9) * 3)
    col = ramp(np.clip(0.15 + 0.35 * r[..., 0] + 0.3 * grain + 0.2 * ringy, 0, 1), (0, '#4c301d'), (0.45, '#7f5635'), (0.8, '#a37a52'), (1, '#bd976d'))
    end = line((yy + r[..., 3]) % 1, 1, 0.0008)
    deep = smooth(0.0, 0.010, e)
    col = col * (0.06 + 0.94 * slat)[..., None] * (0.72 + 0.28 * deep)[..., None]
    col = mix(col, col * 0.2, end)
    h = 0.026 * slat * (0.9 + 0.1 * deep) + 0.0006 * grain * slat - 0.004 * end
    save(out, 'timber_slat', h, col, np.clip(0.5 + 0.18 * grain + 0.25 * (1 - slat), 0.4, 0.95), ZERO, 'Upright hardwood slats 6 cm wide with dark gaps of 2 cm, oiled.', 1.0)


def green_wall(out):
    from PIL import Image, ImageDraw
    tile(2.0)
    r = np.random.default_rng(821)
    M = N
    H = np.full((M, M), 0.0, F)
    C = np.ones((M, M, 3), F) * hexc('#15180f') * (0.6 + 0.8 * spectral(822, 1.4, 20, 600))[..., None]
    kinds = [('#5c8f3c', '#2f5a26', 0.085, 0.5), ('#7fae4a', '#4a7a2c', 0.06, 0.62), ('#3f7a40', '#1f4a28', 0.12, 0.2), ('#9ab85a', '#5f8a34', 0.045, 0.8), ('#6f7f4a', '#4a4a34', 0.07, 0.45)]
    zone = (spectral(823, 2.4, 1, 6) * 4.99).astype(int)
    for layer in range(3):
        for _ in range(2300):
            cx, cy = r.random() * M, r.random() * M
            z = int(zone[int(cy) % M, int(cx) % M])
            if r.random() < 0.16:
                z = int(r.integers(0, 5))
            light, dark, size, plump = kinds[z]
            L = size / 2.0 * M * r.uniform(0.6, 1.25)
            ang = np.pi / 2 + r.normal() * 0.75                               # leaves hang
            n = int(L * 1.25) + 3
            gy, gx = np.mgrid[-n:n + 1, -n:n + 1].astype(F)
            s, q = (gx * math.cos(ang) + gy * math.sin(ang)) / L, (-gx * math.sin(ang) + gy * math.cos(ang)) / L
            T = np.clip((s + 1) / 2, 0, 1)
            half = 0.62 * plump * np.sqrt(np.clip(T, 0, 1)) * (1 - T) ** 0.6 * 1.9 + 1e-4
            if z == 2:
                half = half * 1.7 * (0.45 + 0.55 * np.abs(np.sin(T * 34)))    # fern: a blade cut into fingers
            inside = (np.abs(q) < half) & (np.abs(s) < 1)
            if not inside.any():
                continue
            y, x = (np.arange(-n, n + 1) + int(cy)) % M, (np.arange(-n, n + 1) + int(cx)) % M
            ix = np.ix_(y, x)
            rib = np.exp(-(q / 0.03) ** 2)
            hh = 0.02 + 0.035 * layer + r.random() * 0.03 + 0.03 * T * (1 - T) * 4 * 0.6 - 0.018 * (np.abs(q) / half) ** 2 - 0.004 * rib
            up = inside & (hh > H[ix])
            tone = r.random() * 0.6 + 0.3 * (1 - np.abs(q) / half) + 0.1
            col = hexc(dark) + (hexc(light) - hexc(dark)) * np.clip(tone, 0, 1)[..., None]
            if r.random() < 0.04:
                col = col * 0.3 + hexc('#8a6a3a') * 0.7
            col = col * (1 + 0.25 * rib)[..., None] * (0.55 + 0.2 * layer + 0.1 * r.random())
            a, b = H[ix], C[ix]
            a[up], b[up] = hh[up], col[up]
            H[ix], C[ix] = a, b
    C = mix(C, C.mean(-1, keepdims=True) * np.ones_like(C), ZERO + 0.22) * 0.9
    leaf = (H > 0).astype(F)
    H = blur(H, 0.8)
    save(out, 'green_wall', H, C, np.clip(0.48 * leaf + 0.92 * (1 - leaf) + 0.1 * spectral(824, 1.5, 10, 400) * leaf, 0, 0.95), ZERO, 'Living wall: fern, pothos and small creepers in patches, a few brown leaves, wet felt behind.', 1.4, 0.06)


def plaster_sand(out):
    tile(3.0)
    n = spectral(831, 2.4, 1, 40)
    tr = warp(spectral(832, 1.6, 3, 300, (1, 3.4)), spectral(833, 2.2, 1, 12), spectral(834, 2.2, 1, 12), 0.09)
    fine = spectral(835, 0.8, 120, 1000)
    col = ramp(np.clip(0.2 + 0.4 * n + 0.35 * tr + 0.1 * fine, 0, 1), (0, '#cdbd9f'), (0.5, '#dfd3bd'), (1, '#eee5d3'))
    s = scratches(836, 60, 0.05, 1.4, 0.3)
    col = mix(col, np.ones_like(col) * hexc('#8f8370'), s * 0.3)
    save(out, 'plaster_sand', 0.0026 * tr + 0.0012 * n + 0.0004 * fine - 0.0004 * s, col, np.clip(0.76 + 0.1 * fine + 0.05 * tr, 0, 0.93), ZERO, 'Fine sand-coloured plaster with soft trowel marks and a few scuffs.', 0.8)


# ------------------------------------------------------------------ Mall of Asia
def bay_paver(out):
    """Dark clay-grey bricks of 10 x 20 cm laid in herringbone."""
    tile(2.0)
    n = 20
    u, v = xx * n, yy * n
    i, j = u.astype(int) % n, v.astype(int) % n
    s = (i - j) % 4                                              # 0, 1: the halves of a lying brick; 3, 2: of a standing one
    lie = s < 2
    bi, bj = np.where(s == 1, i - 1, i) % n, np.where(s == 2, j - 1, j) % n
    a = np.where(lie, (u % 1 + (s == 1)) / 2, u % 1)
    b = np.where(lie, v % 1, (v % 1 + (s == 2)) / 2)
    e = np.minimum(np.minimum(a, 1 - a) * np.where(lie, 2, 1), np.minimum(b, 1 - b) * np.where(lie, 1, 2)) * 0.1        # metres to the edge
    r = np.random.default_rng(841).random((n, n, 4)).astype(F)[bj, bi]
    fine, mid, big = spectral(843, 0.8, 100, 1000), spectral(844, 1.8, 6, 200), spectral(842, 2.2, 1, 8)
    joint = smooth(0.0042, 0.0022, e + (fine - 0.5) * 0.002)
    tone = np.array([hexc('#6f6863'), hexc('#7d746c'), hexc('#625d5b'), hexc('#857468'), hexc('#74655c')], F)[(r[..., 0] * 5).astype(int)]
    col = tone * (0.66 + 0.24 * fine + 0.26 * mid + 0.12 * r[..., 1])[..., None]
    d, k = worley(845, 50)
    gum = smooth(0.07, 0.05, d[..., 0] + 0.03 * mid) * (np.random.default_rng(846).random(50)[k] > 0.66)
    col = mix(col, np.ones_like(col) * hexc('#3a3633'), gum * 0.5)
    col = mix(col, col * np.array([1.12, 1.08, 1.0], F) * 1.12, smooth(0.5, 0.8, big) * 0.6)
    col = mix(col, np.ones_like(col) * hexc('#55493c') * (0.5 + 0.5 * fine)[..., None], joint)
    edge = smooth(0.0, 0.007, e)
    h = 0.006 * edge * (1 - joint) + 0.0010 * fine + 0.0012 * mid + 0.0014 * r[..., 2] + 0.0006 * gum
    save(out, 'bay_paver', h, col, np.clip(0.66 + 0.16 * fine - 0.14 * gum + 0.08 * joint - 0.08 * r[..., 3], 0.42, 0.93), ZERO, 'Clay-grey paving bricks of 10 x 20 cm in herringbone, worn paler where people walk, gum spots, earth in the joints.', 1.0)


def facade_panel(out):
    """Long precast panels in level courses, as on a great curved front."""
    tile(6.0)
    rows, n = 8, 2
    row = (yy * rows).astype(int) % rows
    u = (xx * n + (row % 2) * 0.5 + 0.13 * (row % 3)) % n
    k = u.astype(int) % n
    r = np.random.default_rng(861).random((rows, n, 4)).astype(F)[row, k]
    a, b = u % 1, (yy * rows) % 1
    e = np.minimum(np.minimum(a, 1 - a) * 3.0, np.minimum(b, 1 - b) * 0.75)
    joint = smooth(0.011, 0.007, e)
    fine, mid, big = spectral(862, 0.9, 90, 1000), spectral(863, 1.8, 5, 120), spectral(864, 2.3, 1, 9)
    run = np.exp(-b * 3.2) * smooth(0.52, 0.86, spectral(865, 1.5, 8, 600, (1, 14)))
    col = ramp(np.clip(0.34 + 0.26 * mid + 0.22 * fine + 0.2 * big, 0, 1), (0, '#c3c1b8'), (0.5, '#d6d4cb'), (1, '#e4e2da'))
    col = col * (0.965 + 0.05 * r[..., 0])[..., None] * (1 + (r[..., 1:] - 0.5) * 0.008)
    col = mix(col, np.ones_like(col) * hexc('#8c887d'), np.clip(run * 0.30, 0, 1))
    col = mix(col, np.ones_like(col) * hexc('#4d4b47'), joint * 0.85)
    h = -0.010 * joint + 0.0007 * fine + 0.0008 * mid + 0.0012 * r[..., 2] * (1 - joint)
    save(out, 'facade_panel', h, col, np.clip(0.60 + 0.14 * fine + 0.06 * mid - 0.05 * run, 0.4, 0.9), ZERO, 'Pale precast panels of 3 x 0.75 m in level courses with open joints, faint runs of rain, each panel a shade of its own.', 1.0)


def porcelain(out):
    """Big polished cream tiles with hair joints, as on the floors of today's malls."""
    tile(3.2)
    n = 4
    r = field(n, 881)
    fine, mid, big = spectral(882, 1.0, 60, 900), spectral(883, 2.0, 3, 60), spectral(884, 2.4, 1, 10)
    j = np.maximum(line(xx, n, 0.0011), line(yy, n, 0.0011))
    vein = np.exp(-np.abs(spectral(885, 2.2, 2, 40) - 0.5 + 0.06 * (r[..., 0] - 0.5)) * 46) * smooth(0.45, 0.8, big + 0.2 * r[..., 1])
    col = ramp(np.clip(0.36 + 0.3 * mid + 0.16 * fine + 0.1 * (r[..., 2] - 0.5), 0, 1), (0, '#cfc4ae'), (0.5, '#ddd4c1'), (1, '#e9e2d3'))
    col = mix(col, np.ones_like(col) * hexc('#b9a98c'), vein * 0.14)
    wear = scratches(886, 260, 0.05, 1.0, 1.2, (0.2, 0.7))
    col = mix(col, np.ones_like(col) * hexc('#877c68'), np.clip(j * 0.8 + 0.06 * wear, 0, 1))
    save(out, 'porcelain', -0.0012 * j + 0.00015 * mid, col, np.clip(0.13 + 0.05 * fine + 0.06 * mid + 0.10 * wear + 0.35 * j, 0.1, 0.6), ZERO, 'Polished cream porcelain tiles of 80 cm with hair joints, soft veins, fine scratches of a million soles.', 0.6)


def shop_glass(out):
    tile(4.0)
    post = np.maximum(line(xx, 2, 0.007), line(yy, 1, 0.007))
    dust = np.exp(-yy[::-1] * 7) * spectral(851, 1.8, 3, 200)
    refl = 0.4 * spectral(852, 2.8, 1, 5, (1, 3)) + 0.3
    d, i = worley(853, 420)
    prints = smooth(0.35, 0.1, d[..., 0]) * np.exp(-((yy - 0.62) / 0.07) ** 2) * (0.5 + 0.5 * np.sin(d[..., 0] * 160))
    col = ramp(np.clip(0.2 + 0.5 * refl + 0.2 * spectral(854, 2.2, 1, 8), 0, 1), (0, '#23363f'), (0.5, '#45636f'), (1, '#8aa6b0'))
    col = mix(col, np.ones_like(col) * hexc('#b8b2a4'), np.clip(dust * 0.5 + prints * 0.12, 0, 1))
    col = mix(col, np.ones_like(col) * hexc('#9aa0a4'), post)
    save(out, 'shop_glass', 0.002 * post, col, np.clip(0.07 + 0.25 * dust + 0.2 * prints + 0.2 * post, 0.05, 0.5), post * 0.9, 'Glass with steel bars every 2 m, faint reflections, finger marks at hand height, dust along the bottom. For far-off fronts.', 0.6)


def globe_steel(out):
    tile(2.0)
    n = 4
    # triangles: three families of lines
    a, b, c = xx * n, (yy * n), (xx + yy) * n
    d = [np.abs((q + 0.5) % 1 - 0.5) / n * 2.0 for q in (a, b)] + [np.abs((c + 0.5) % 1 - 0.5) / n * 2.0 / math.sqrt(2)]
    e = np.minimum(np.minimum(d[0], d[1]), d[2])
    bar = smooth(0.030, 0.026, e)
    knot = np.hypot(np.abs((a + 0.5) % 1 - 0.5), np.abs((b + 0.5) % 1 - 0.5)) / n * 2.0
    lamp, seat = smooth(0.030, 0.027, knot), smooth(0.062, 0.058, knot)
    ix = (a.astype(int) % n) * n + b.astype(int) % n
    f = np.random.default_rng(861).random((n * n * 2, 3)).astype(F)[ix * 2 + ((a % 1 + b % 1) > 1)]
    noise = spectral(862, 1.8, 3, 200)
    col = ramp(np.clip(0.15 + 0.45 * f[..., 0] + 0.35 * noise, 0, 1), (0, '#1d3f63'), (0.5, '#2f659c'), (1, '#5a92c4'))
    grime = smooth(0.055, 0.03, e) * spectral(863, 1.6, 6, 200)
    col = mix(col, np.ones_like(col) * hexc('#1c242c'), grime * 0.6)
    col = mix(col, np.ones_like(col) * hexc('#a9afb3') * (0.8 + 0.3 * noise)[..., None], np.maximum(bar, seat))
    rust = smooth(0.13, 0.05, knot) * smooth(0.45, 0.75, spectral(864, 1.8, 6, 300)) * np.maximum(bar, seat)
    col = mix(col, np.ones_like(col) * hexc('#7a4526'), rust * 0.75)
    col = mix(col, np.ones_like(col) * hexc('#fff0cc'), lamp)
    h = 0.014 * np.maximum(bar, seat) * np.sqrt(np.clip(1 - (e / 0.034) ** 2, 0.2, 1)) + 0.006 * lamp + 0.003 * f[..., 1]
    save(out, 'globe_steel', h, col, np.clip(0.34 + 0.12 * noise + 0.35 * rust - 0.1 * lamp, 0.2, 0.85), np.maximum(bar, seat) * (1 - rust) * (1 - lamp) * 0.8 + 0.15 * (1 - bar), 'Steel lattice in triangles, a small round lamp at every knot, blue panels behind, rust at the welds.', 1.0)


def stucco_cream(out):
    tile(3.0)
    n, fine = spectral(871, 2.3, 1, 60), spectral(872, 0.9, 80, 1000)
    joint = np.maximum(line(xx, 1, 0.0022), line(yy, 2, 0.0022))
    v = (yy * 2) % 1
    run = np.exp(-v * 4.5) * smooth(0.5, 0.85, spectral(873, 1.5, 6, 500, (1, 12)))
    patch = smooth(0.70, 0.73, spectral(874, 2.6, 1, 7))
    col = ramp(np.clip(0.3 + 0.4 * n + 0.2 * fine, 0, 1), (0, '#cfc6b3'), (0.5, '#e0d9ca'), (1, '#efe9dd'))
    col = mix(col, col * np.array([1.03, 1.02, 0.99], F) * 1.06, patch)
    col = mix(col, np.ones_like(col) * hexc('#8f8674'), np.clip(run * 0.45 + joint * 0.6, 0, 1))
    save(out, 'stucco_cream', 0.0012 * n + 0.0009 * fine - 0.004 * joint + 0.0006 * patch, col, np.clip(0.78 + 0.1 * fine - 0.05 * run, 0, 0.93), ZERO, 'Smooth cream render with joints every 1.5 m, rain streaks below them and patches of repair.', 0.8)


SETS = [terrazzo, barcode_panel, ice_rink, ceiling_grid, terrazzo_brown, tile_orange, ramp_concrete, wood_veneer, marble_inlay, timber_slat, green_wall, plaster_sand, bay_paver, facade_panel, porcelain, shop_glass, globe_steel, stucco_cream]
if __name__ == '__main__' and sys.argv[1:2] == ['--boards']:
    gw.boards(sys.argv[2:] or [f.__name__ for f in SETS])
elif __name__ == '__main__':
    for f in SETS:
        if not sys.argv[2:] or f.__name__ in sys.argv[2:]:
            f(sys.argv[1])
