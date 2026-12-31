"""Texture sets for the three stages without streets: Laot (sea village), Palawan (karst cove), Terraces (rice country).

    python blender/generate_wild_textures.py textures [set ...]        # needs numpy, scipy, pillow

driftwood_plank, barnacle_post, nipa_wall, thatch_cogon, sawali_weave, karst_limestone, terrace_stone, rice_seedling.
All tile, but for barnacle_post (round the post only) and rice_seedling (cards with alpha: rice above, wild grass and fern below).
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate_textures as t  # noqa: E402
from generate_textures import F, N, blur, hexc, mix, ramp, save, smooth, spectral, srgb, u8, warp, worley, xx, yy  # noqa: E402

ZERO = np.zeros((N, N), F)


def tile(m):
    t.TILE = float(m)
    t.PX = t.TILE / N


def cells(seed, count, tall, wobble=0.0, k=2):
    """Cellular noise whose cells are `tall` times as high as they are wide. Distances in cells."""
    r = np.random.default_rng(seed)
    p = np.stack([xx, yy], -1).reshape(-1, 2).astype(np.float64)
    if wobble:
        p = p + (np.stack([spectral(seed + 1, 2.2, 3, 60), spectral(seed + 2, 2.2, 3, 60)], -1).reshape(-1, 2) - 0.5) * wobble
    box = np.array([1.0, 1.0 / tall])
    pts = r.random((count, 2))
    for _ in range(3):                                                     # even them out, or some stones are giants
        q = r.random((30000, 2))
        near = cKDTree(pts * box, boxsize=box).query(q * box)[1]
        d = (q - pts[near] + 0.5) % 1 - 0.5
        n = np.maximum(np.bincount(near, minlength=count), 1)
        pts = (pts + np.stack([np.bincount(near, d[:, i], count) / n for i in (0, 1)], 1)) % 1
    d, i = cKDTree(pts * box, boxsize=box).query((p % 1) * box * 0.9999999, k=k, workers=-1)
    return (d * math.sqrt(count * tall)).reshape(N, N, k).astype(F), i[:, 0].reshape(N, N)


def per(ids, seed, n):
    return np.random.default_rng(seed).random((n, 4)).astype(F)[ids]


def grain(seed, along):
    """Wood fibres that run along x or y, slightly wavy."""
    s = (22, 1) if along == 'x' else (1, 22)
    a = spectral(seed, 1.5, 6, 900, s)
    w = spectral(seed + 1, 2.4, 1, 14)
    return warp(a, w if along == 'y' else ZERO + 0.5, w if along == 'x' else ZERO + 0.5, 0.03)


def driftwood_plank(out):
    tile(2.0)
    b = (yy * 10).astype(int) % 10
    v = (yy * 10) % 1
    r = np.random.default_rng(601).random((10, 8)).astype(F)
    g = grain(602, 'x')
    fine = spectral(604, 1.0, 40, 1000, (16, 1))
    shift = (r[b, 0] * N).astype(int)
    at = lambda a: a[np.arange(N)[:, None], (np.arange(N)[None] + shift) % N]
    g, fine = at(g), at(fine)
    seam = np.minimum(v, 1 - v) + (spectral(605, 2, 2, 60, (3, 1)) - 0.5) * 0.02
    gap = smooth(0.045, 0.012, seam)
    end = np.abs((xx - r[b, 1] + 0.5) % 1 - 0.5)
    gap = np.maximum(gap, smooth(0.004, 0.0012, end))
    crack = smooth(0.80, 0.93, at(spectral(606, 1.7, 5, 500, (30, 1)))) * smooth(0.42, 0.66, spectral(607, 2.2, 1, 9))
    # knots
    knot, ring = ZERO.copy(), ZERO.copy()
    rng = np.random.default_rng(608)
    for _ in range(17):
        cx, cy, s = rng.random(), (rng.integers(10) + rng.uniform(0.3, 0.7)) / 10, rng.uniform(0.006, 0.012)
        dx, dy = (xx - cx + 0.5) % 1 - 0.5, yy - cy
        d = np.hypot(dx / 1.5, dy) / s
        knot = np.maximum(knot, smooth(1.15, 0.7, d))
        ring = np.maximum(ring, np.exp(-((d - 1.4) / 0.9) ** 2))
    nail, bleed = ZERO.copy(), ZERO.copy()
    for i in range(10):
        for x in ((r[i, 1] + 0.018) % 1, (r[i, 1] - 0.018) % 1, (r[i, 1] + 0.5) % 1):
            for y in (0.27, 0.73):
                dx, dy = (xx - x + 0.5) % 1 - 0.5, yy - (i + y) / 10
                nail = np.maximum(nail, smooth(0.0026, 0.0019, np.hypot(dx, dy)))
                bleed = np.maximum(bleed, np.exp(-(dy / 0.0035) ** 2 - np.abs(dx) / 0.02))
    cup = (v - 0.5) ** 2 * 4
    h = 0.0022 * g + 0.0010 * fine + 0.0016 * cup - 0.013 * gap - 0.004 * crack - 0.002 * knot + 0.0015 * ring + 0.0012 * nail + 0.002 * r[b, 2]
    tone = np.clip(0.15 + 0.5 * g + 0.2 * fine + 0.32 * (r[b, 3] - 0.5) + 0.2 * (spectral(609, 2.4, 1, 12) - 0.5), 0, 1)
    col = ramp(tone, (0, '#4e463b'), (0.35, '#7c7263'), (0.7, '#a1978a'), (1, '#c4bcb0'))
    warm = smooth(0.45, 0.85, r[b, 4] * 0.55 + 0.5 * spectral(610, 2.2, 1, 8))
    col = mix(col, col * np.array([1.12, 0.94, 0.74], F), warm * 0.75)
    col = mix(col, hexc('#3a2a1c'), np.clip(knot * 0.8 + ring * 0.25, 0, 1))
    col = mix(col, hexc('#2a2019'), np.clip(crack * 0.75 + bleed * 0.55, 0, 1))
    col = mix(col, hexc('#4c3a30'), nail)
    col = mix(col, hexc('#0e0b08'), gap * 0.96)
    rough = np.clip(0.82 + 0.12 * fine - 0.05 * warm + 0.05 * gap, 0.55, 0.96)
    save(out, 'driftwood_plank', h, col, rough, nail * 0.5, 'Silver-grey planks 20 cm wide: fibres and splits along the board, knots, nails with black tears, dark gaps.', 1.3)


def barnacle_post(out):
    tile(1.0)
    g = grain(621, 'y')
    fine = spectral(623, 1.0, 40, 1000, (1, 14))
    split = smooth(0.80, 0.95, spectral(624, 1.8, 4, 400, (1, 26)))
    wob = (spectral(625, 2.2, 2, 40) - 0.5) * 0.16
    down = np.clip(yy + wob * smooth(0.02, 0.2, yy) * smooth(1.0, 0.9, yy), 0, 1)
    weed = smooth(0.34, 0.46, down) * smooth(0.86, 0.70, down) * smooth(0.25, 0.55, spectral(626, 1.7, 3, 200, (1, 4)))
    crust = smooth(0.46, 0.66, down)
    d, ids = worley(627, 2300, 0.004)
    q = per(ids, 628, 2300)
    size = 0.30 + 0.34 * q[..., 0]
    on = (q[..., 1] < 0.35 + 0.75 * crust) * (crust > 0.12)
    e = d[..., 0] / size
    ang = spectral(629, 1.0, 60, 500)
    cone = np.clip(1 - e * (0.9 + 0.2 * ang), 0, 1) * on
    hole = smooth(0.34, 0.2, e) * on
    h = 0.003 * g + 0.001 * fine - 0.005 * split + 0.010 * np.minimum(cone * 1.7, 0.8) - 0.006 * hole + 0.004 * weed * spectral(630, 1.2, 30, 600, (1, 5))
    tone = np.clip(0.2 + 0.55 * g + 0.25 * fine, 0, 1)
    col = ramp(tone, (0, '#3b3329'), (0.5, '#6b6052'), (1, '#988d7c'))
    col = col * (1 - 0.55 * smooth(0.25, 0.5, down))[..., None]
    col = mix(col, hexc('#120f0b'), split * 0.8)
    col = mix(col, ramp(spectral(631, 1.4, 12, 500, (1, 5)), (0, '#141a0a'), (0.6, '#39431a'), (1, '#6a7030')), weed * 0.9)
    shell = ramp(np.clip(q[..., 2] * 0.6 + 0.4 * ang, 0, 1), (0, '#6d6a5c'), (0.5, '#a5a18f'), (1, '#d2cdbd'))
    col = mix(col, shell, smooth(0.02, 0.25, cone))
    col = mix(col, hexc('#1a1812'), hole * 0.85)
    rough = np.clip(0.86 - 0.5 * smooth(0.3, 0.5, down) + 0.25 * (cone > 0.05) + 0.08 * fine, 0.2, 0.95)
    save(out, 'barnacle_post', h, col, rough, ZERO, 'Round post: weathered wood, then the weed of the tide line, then barnacles. Runs from top to bottom and does not tile that way.', 1.4)


def courses(seed, rows, strands, ragged, wide, lean=0.012):
    """Bundles laid like shingles. Gives where in its bundle a pixel is (0 at the top, 1 at the ragged ends), which bundle, and the fibres."""
    r = np.random.default_rng(seed)
    x = xx + (spectral(seed + 1, 2.4, 1, 5) - 0.5) * lean
    s = (x * strands).astype(int) % strands
    edge = r.random((rows, strands)).astype(F)
    for k, a in ((wide, 1.6), (wide * 4, 1.3)):                             # neighbours hang about equally low
        w = np.fft.rfft(r.standard_normal((rows, strands)), axis=1)
        f = np.arange(w.shape[1])
        n = np.fft.irfft(w * np.exp(-(f / k) ** 2), strands, axis=1)
        edge += (n / n.std() * 0.32 * a).astype(F)
    edge = (edge - edge.mean()) * ragged
    c = (yy * rows).astype(int) % rows
    f = (yy * rows) % 1
    over = f < np.clip(edge[c, s] + ragged, 0.0, 0.8)                       # still under the bundle from above
    c2 = np.where(over, (c - 1) % rows, c)
    low = np.where(over, f + 1, f)
    end = np.where(over, 1 + np.clip(edge[c, s] + ragged, 0, 0.8), 1 + np.clip(edge[(c + 1) % rows, s] + ragged, 0, 0.8))
    return low / end, c2, s, (end - low), r


def thatch_cogon(out):
    tile(2.0)
    p, c, s, left, r = courses(641, 8, 700, 0.17, 26)
    roll = (np.random.default_rng(642).random(8) * N).astype(int)[c]
    g = spectral(643, 1.1, 20, 1000, (1, 9))
    g = g[np.arange(N)[:, None], (np.arange(N)[None] + roll) % N]
    fib = r.random((8, 700)).astype(F)[c, s]
    clump = spectral(644, 1.8, 6, 60, (1, 3))
    shade = np.exp(-p * (2.0 / 8 / 0.05) * 0.9)                              # shadow under the ends of the bundle above
    h = 0.030 * p ** 1.3 + 0.006 * g + 0.004 * fib + 0.006 * clump
    tone = np.clip(0.12 + 0.34 * g + 0.24 * fib + 0.22 * clump + 0.12 * p, 0, 1)
    col = ramp(tone, (0, '#3d3120'), (0.35, '#7a6743'), (0.7, '#a89468'), (1, '#cdbb90'))
    grey = np.clip(0.25 + 0.75 * smooth(0.45, 0.95, p) * smooth(0.25, 0.7, spectral(645, 2.0, 1, 14)), 0, 1)
    col = mix(col, (col.mean(-1, keepdims=True) * np.array([1.02, 0.99, 0.92], F)), grey * 0.7)
    moss = smooth(0.62, 0.85, spectral(646, 2.0, 1, 24)) * smooth(0.3, 0.8, p)
    col = mix(col, hexc('#55582c') * (0.6 + 0.8 * tone[..., None]), moss * 0.35)
    col = col * (1 - 0.72 * shade)[..., None] * (0.75 + 0.25 * smooth(0.0, 0.05, left))[..., None]
    save(out, 'thatch_cogon', h, col, np.clip(0.88 + 0.08 * g, 0, 0.97), ZERO, 'Cogon grass in bundles 25 cm deep: straws run down the slope, ends uneven and weathered grey.', 1.2)


def nipa_wall(out):
    tile(1.6)
    p, c, s, left, r = courses(661, 5, 46, 0.16, 5, 0.012)
    u = ((xx + (spectral(662, 2.4, 1, 5) - 0.5) * 0.012) * 46) % 1
    leaf = r.random((5, 46, 4)).astype(F)[c, s]
    g = spectral(663, 1.1, 30, 1000, (1, 16))
    fold = np.abs(u - 0.5) * 2                                               # each leaflet is folded along its rib
    taper = 1 - 0.45 * np.clip(p - 0.72, 0, 1) / 0.28                        # they run out to a point
    side = smooth(taper, taper - 0.12, fold)
    split = (np.abs(u - 0.25 - 0.5 * leaf[..., 1]) < 0.05 * np.clip(p - 0.45, 0, 1)) * (leaf[..., 3] > 0.5)
    shade = np.exp(-p * (1.6 / 5 / 0.05) * 0.85)
    h = 0.024 * p + 0.004 * (1 - fold) + 0.004 * leaf[..., 0] + 0.0016 * g - 0.006 * (1 - side) - 0.006 * split
    tone = np.clip(0.12 + 0.55 * leaf[..., 1] + 0.3 * g + 0.10 * (1 - fold), 0, 1)
    col = ramp(tone, (0, '#473a28'), (0.4, '#7d6a4b'), (0.75, '#a38f6c'), (1, '#c0b08e'))
    grey = smooth(0.35, 0.8, spectral(664, 2.0, 1, 12)) * 0.6 + leaf[..., 2] * 0.35
    col = mix(col, col.mean(-1, keepdims=True) * np.array([1.03, 0.99, 0.92], F), grey)
    col = col * (1 - 0.7 * shade)[..., None] * (0.3 + 0.7 * side)[..., None] * (1 - 0.7 * split)[..., None]
    spot = smooth(0.7, 0.9, spectral(665, 1.5, 12, 200))
    col = mix(col, hexc('#33281a'), spot * 0.4)
    save(out, 'nipa_wall', h, col, np.clip(0.76 + 0.14 * g, 0, 0.95), ZERO, 'Nipa palm shingles: leaflets folded over a slat hang down side by side, 32 cm to a course.', 1.3)


def sawali_weave(out):
    tile(1.2)
    n = 40
    i, j = (xx * n).astype(int), (yy * n).astype(int)
    u, v = (xx * n) % 1, (yy * n) % 1
    turn = np.where((i // 10) % 2 == 0, i, -i)                               # twill that changes direction: herringbone
    up = ((turn + j) % 4) < 2                                                # the upright strip lies on top
    R = np.random.default_rng(681).random((2, n, 4)).astype(F)
    strip = np.where(up[..., None], R[0][i], R[1][j])
    across = np.where(up, u, v)
    along = np.where(up, ((turn + j) % 2) + 0, ((turn + j) % 2) + 0)
    gx, gy = spectral(682, 1.2, 30, 1000, (1, 18)), spectral(683, 1.2, 30, 1000, (18, 1))
    g = np.where(up, gx, gy)
    e = np.minimum(across, 1 - across)
    gap = smooth(0.07, 0.02, e)
    low = np.where(up, np.minimum(np.where(((turn + j) % 4) == 0, v if True else v, 1), 1), 1)
    bend = np.where(up, np.where(((turn + j) % 4) == 0, v, 1 - v), np.where(((turn + j) % 4) == 2, u if True else u, 1 - u))
    h = 0.0022 * smooth(0, 0.35, e) + 0.0014 * smooth(0, 0.4, bend) + 0.0004 * g - 0.002 * gap
    tone = np.clip(0.2 + 0.4 * strip[..., 0] + 0.3 * g + (0.16 * up - 0.03), 0, 1)
    col = ramp(tone, (0, '#7d6238'), (0.45, '#b0935c'), (1, '#dac695'))
    wide = spectral(684, 2.2, 1, 8)
    col = col * (0.78 + 0.34 * wide)[..., None]
    col = mix(col, hexc('#6e5f49') * (0.6 + 0.6 * g[..., None]), smooth(0.55, 0.85, spectral(685, 2, 1, 20)) * 0.45)
    col = col * (0.55 + 0.45 * smooth(0, 0.3, bend))[..., None]
    col = mix(col, hexc('#1b130a'), gap * 0.8)
    save(out, 'sawali_weave', h, col, np.clip(0.55 + 0.25 * g + 0.15 * wide, 0, 0.92), ZERO, 'Sawali: split bamboo 3 cm wide, woven over two and under two in a herringbone.', 1.4)


def karst_limestone(out):
    tile(4.0)
    w1, w2 = spectral(701, 2.8, 1, 9), spectral(702, 2.8, 1, 9)
    ridge = lambda a: 1 - np.abs(a * 2 - 1)
    flute = ridge(warp(spectral(703, 2.0, 2, 22, (1, 3.2)), w1, w2, 0.09))
    rill = ridge(warp(spectral(704, 1.6, 8, 90, (1, 3)), w2, w1, 0.05))
    lump = spectral(705, 2.2, 1, 26)
    fine = spectral(706, 1.2, 80, 1000)
    d, ids = worley(707, 900, 0.03)
    q = per(ids, 708, 900)
    pit = smooth(0.5, 0.1, d[..., 0] / (0.25 + 0.6 * q[..., 0])) * (q[..., 1] > 0.45)
    d2, id2 = worley(709, 9000, 0.01)
    q2 = per(id2, 710, 9000)
    pock = smooth(0.42, 0.12, d2[..., 0]) * (q2[..., 0] > 0.5) * smooth(0.35, 0.7, spectral(711, 2, 2, 30))
    bed = ridge(warp(spectral(712, 1.9, 2, 14, (6, 1)), w1, w2, 0.06))
    crack = smooth(0.93, 0.99, bed) * smooth(0.4, 0.6, spectral(713, 2, 1, 10))
    h = 0.16 * lump + 0.10 * flute ** 1.5 + 0.02 * spectral(718, 1.7, 12, 300) + 0.012 * rill ** 2 - 0.05 * pit - 0.012 * pock + 0.004 * fine - 0.05 * crack
    tone = np.clip(0.02 + 0.32 * lump + 0.36 * flute + 0.08 * rill + 0.22 * fine, 0, 1)
    col = ramp(tone, (0, '#4b4c48'), (0.4, '#85857d'), (0.72, '#acaaa0'), (1, '#cfccc0'))
    run = warp(spectral(714, 1.5, 3, 120, (1, 14)), w1, ZERO + 0.5, 0.06)
    algae = smooth(0.52, 0.82, run) * smooth(0.30, 0.65, spectral(715, 2.1, 1, 9))
    col = mix(col, hexc('#2c2e2b'), algae * 0.78)
    warm = smooth(0.62, 0.88, spectral(716, 2.0, 1, 14, (1, 2.2))) * (1 - algae)
    col = mix(col, ramp(tone, (0, '#7a5c38'), (1, '#dcc49a')), warm * 0.55)
    moss = smooth(0.66, 0.86, spectral(717, 1.8, 2, 90)) * smooth(0.5, 0.2, flute)
    col = mix(col, hexc('#4b5530'), moss * 0.6)
    col = col * (1 - 0.6 * pit - 0.5 * pock - 0.75 * crack - 0.35 * smooth(0.3, 0.0, flute))[..., None]
    rough = np.clip(0.82 + 0.12 * fine - 0.12 * algae, 0.5, 0.95)
    save(out, 'karst_limestone', h, col, rough, ZERO, 'Limestone eaten by rain: flutes of uneven width, pits and pockets, black algae in the runs, ochre where it is fresh.', 1.1, 0.14)


def trodden_earth(out):
    """Packed clay of a village path: scuffs, dents of feet and hooves, pebbles, bits of straw. No large marks that would show the repeat."""
    tile(3.0)
    r = np.random.default_rng(811)
    w1, w2 = spectral(801, 2.2, 3, 30), spectral(802, 2.2, 3, 30)
    lump, mid, fine = spectral(803, 1.6, 5, 60), spectral(804, 1.3, 30, 300), spectral(805, 0.9, 200, 1000)
    scuff = warp(spectral(806, 1.5, 8, 260, (1, 2.4)), w1, w2, 0.06)
    d, ids = worley(807, 420, 0.03)                                            # dents
    q = per(ids, 808, 420)
    dent = smooth(0.55, 0.15, d[..., 0]) * (q[..., 0] > 0.62)
    lip = smooth(0.12, 0.0, np.abs(d[..., 0] - 0.55)) * (q[..., 0] > 0.62)
    d2, id2 = worley(809, 5200, 0.0)                                           # pebbles
    q2 = per(id2, 810, 5200)
    size = 0.16 + 0.26 * q2[..., 1]
    peb = np.sqrt(np.clip(1 - (d2[..., 0] / size) ** 2, 0, 1)) * (q2[..., 0] > 0.72)
    im = Image.new('L', (N, N), 0)
    dr = ImageDraw.Draw(im)
    for _ in range(900):                                                       # straw
        x, y, a, L = r.random() * N, r.random() * N, r.random() * math.pi, r.uniform(14, 70) * N / 2048
        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                if -80 < x + ox < N + 80 and -80 < y + oy < N + 80:
                    dr.line([(x + ox, y + oy), (x + ox + L * math.cos(a), y + oy + L * math.sin(a))], fill=int(r.uniform(120, 255)), width=max(1, round(r.uniform(1.4, 3) * N / 2048)))
    straw = np.asarray(im, np.float32) / 255
    h = 0.030 * lump + 0.012 * mid + 0.008 * scuff + 0.0025 * fine - 0.020 * dent + 0.007 * lip + 0.013 * peb + 0.002 * straw
    tone = np.clip(0.18 + 0.30 * mid + 0.28 * scuff + 0.24 * fine, 0, 1)
    col = ramp(tone, (0, '#4a3a2a'), (0.45, '#77604a'), (0.8, '#977d5e'), (1, '#ad9676'))
    damp = smooth(0.35, 0.75, lump) * 0.0 + dent * 0.45
    col = col * (1 - 0.6 * damp)[..., None]
    stone = ramp(q2[..., 2], (0, '#5c5a55'), (0.5, '#8b857a'), (1, '#a99a84'))
    col = np.where((peb > 0.05)[..., None], stone * (0.6 + 0.4 * peb[..., None]), col)
    col = mix(col, hexc('#b39a62'), straw * 0.7)
    save(out, 'trodden_earth', h, col, np.clip(0.88 + 0.08 * fine - 0.25 * damp, 0.4, 0.97), ZERO, 'Packed clay of a village path, with pebbles, dents and bits of straw.', 1.0, 0.06)


def terrace_stone(out):
    tile(2.0)
    n = 150
    d, ids = cells(731, n, 0.66, 0.035)
    q = per(ids, 732, n)
    gap = d[..., 1] - d[..., 0]
    body = smooth(0.02, 0.42, gap)
    joint = smooth(0.11, 0.02, gap + (spectral(733, 1.6, 10, 200) - 0.5) * 0.06)
    lump, fine = spectral(734, 1.9, 4, 90), spectral(735, 1.1, 60, 1000)
    small, sid = worley(736, 5200)
    chip = smooth(0.5, 0.2, small[..., 0]) * joint
    h = 0.055 * body ** 0.7 + 0.016 * (q[..., 0] - 0.3) * body + 0.008 * lump + 0.0018 * fine + 0.010 * chip
    tone = np.clip(0.06 + 0.42 * q[..., 1] + 0.26 * lump + 0.22 * fine, 0, 1)
    col = ramp(tone, (0, '#4a463e'), (0.4, '#7d776a'), (0.75, '#a39b8b'), (1, '#c2bbab'))
    col = mix(col, col * np.array([1.16, 0.97, 0.76], F), smooth(0.5, 0.9, q[..., 2]) * 0.8)
    wet = smooth(0.55, 0.85, spectral(737, 1.6, 2, 60, (1, 8)) * 0.6 + 0.4 * spectral(738, 2, 1, 5))
    col = col * (1 - 0.42 * wet)[..., None]
    mossy = spectral(739, 1.9, 1, 16)
    top = np.roll(body, 26, 0) - body                                         # the upper side of a stone catches seeds
    moss = np.clip(smooth(0.40, 0.75, mossy * 0.6 + 0.4 * spectral(740, 1.3, 20, 500)) * (0.35 + 0.65 * smooth(0.6, 0.15, gap)) + smooth(0.1, 0.5, top) * 0.4 * mossy, 0, 1)
    green = ramp(spectral(741, 1.0, 40, 900), (0, '#28331a'), (0.5, '#4d5c2c'), (1, '#7b8a45'))
    col = mix(col, hexc('#171310'), joint * 0.88)
    col = mix(col, green, moss * 0.72)
    h = h + 0.006 * moss * fine
    rough = np.clip(0.80 + 0.14 * fine - 0.38 * wet + 0.1 * moss, 0.25, 0.96)
    save(out, 'terrace_stone', h, col, rough, ZERO, 'Dry-stacked river stone, 12 to 25 cm, with dark joints, moss on top and seepage from the paddies behind.', 1.4, 0.07)


def rice_seedling(out):
    """Upper half: rice, 60 cm high and 1.2 m wide. Lower half: wild grass with ferns. Both run on sideways."""
    S, W = 2, N
    big = Image.new('RGBA', (W * S, W * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(big)
    r = np.random.default_rng(761)
    px = lambda c: tuple(int(v) for v in u8(srgb(c)))

    def blade(x, y0, h, lean, wide, c0, c1, curl, top):
        n = 11
        P, Q = [], []
        for k in range(n + 1):
            f = k / n
            cx, cy = x + lean * f ** 1.7, y0 - h * (f - curl * f ** 3)
            w = wide * (0.55 + 0.45 * f) * (1 - f ** 3.2) + 0.3
            P.append((cx - w, max(cy, top)))
            Q.append((cx + w, max(cy, top)))
        for off in (-W * S, 0, W * S):
            for k in range(n):
                f = k / n
                c = px(c0 + (c1 - c0) * min(1, f * 1.15))
                dr.polygon([(p[0] + off, p[1]) for p in (P[k], Q[k], Q[k + 1], P[k + 1])], fill=c + (255,))
            dr.line([((P[k][0] + Q[k][0]) / 2 + off, P[k][1]) for k in range(n)], fill=px((c0 + c1) * 0.36) + (255,), width=2)
    H = W * S // 2
    for layer in range(3):                                                    # back to front
        for q in range(11):                                                   # tufts planted by hand, about 11 cm apart
            cx = (q + 0.5 + r.uniform(-0.22, 0.22) + layer * 0.33) / 11 * W * S
            for _ in range(24):
                a = r.normal(0, 1)
                k = r.random()
                dark = (0.42, 0.68, 1.0)[layer]
                c1 = (hexc('#5f9130') * (1 - k) + hexc('#a3bd52') * k) * dark * r.uniform(0.75, 1.1)
                if r.random() < 0.05:
                    c1 = hexc('#b9a95a') * dark
                blade(cx + r.normal(0, 20), H - 6, r.uniform(0.62, 1.02) * H * 0.93, a * 125, r.uniform(7, 13), hexc('#33521a') * dark * 0.7, c1, r.uniform(0.0, 0.30), 8)
    for layer in range(3):
        for _ in range(150):
            k, dark = r.random(), (0.4, 0.65, 0.95)[layer]
            c1 = (hexc('#4d6b28') * (1 - k) + hexc('#93994a') * k) * dark * r.uniform(0.7, 1.1)
            blade(r.random() * W * S, 2 * H - 4, r.uniform(0.25, 0.8) * H * 0.95 * (0.7 + 0.15 * layer), r.normal(0, 210), r.uniform(5, 11), hexc('#2b3714') * dark, c1, r.uniform(0.0, 0.42), H + 40)
        for _ in range(7):                                                    # ferns
            x0, lean, h = r.random() * W * S, r.normal(0, 420), r.uniform(0.45, 0.85) * H
            c = hexc('#3f6b2a') * (0.45, 0.7, 1.05)[layer] * r.uniform(0.8, 1.15)
            for k in range(26):
                f = k / 26
                x, y = x0 + lean * f ** 1.5, 2 * H - 6 - h * (f - 0.28 * f ** 3)
                for s in (-1, 1):
                    L = 120 * math.sin(math.pi * min(1, f * 0.85 + 0.14)) + 8
                    for off in (-W * S, 0, W * S):
                        dr.polygon([(x + off, y - 9), (x + off + s * L, y - 28 - L * 0.12), (x + off + s * L * 0.5, y + 7), (x + off, y + 9)], fill=px(c * (0.8 + 0.4 * f)) + (255,))
    im = big.resize((W, W), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    A = a[..., 3:] / 255
    col, w = a[..., :3] * A, A.copy()
    C, Wt = col.copy(), w.copy()                                              # spread the colour outwards, or the edges would turn black
    for s in (2, 6, 20, 80):
        b, bw = np.dstack([blur(col[..., i], s) for i in range(3)]), blur(w[..., 0], s)[..., None]
        fill = np.clip(1 - Wt, 0, 1)
        C, Wt = C + b / np.maximum(bw, 1e-4) * fill * (bw > 1e-3), np.where(bw > 1e-3, 1.0, Wt)
    d = os.path.join(out, 'rice_seedling')
    os.makedirs(d, exist_ok=True)
    img = np.dstack([np.clip(C / np.maximum(Wt, 1e-3), 0, 255), a[..., 3]]).astype(np.uint8)
    for f in os.listdir(d):
        os.remove(os.path.join(d, f))
    Image.fromarray(img, 'RGBA').save(os.path.join(d, 'rice_seedling_basecolor.png'), compress_level=9)
    print('rice_seedling covered', round(float((img[..., 3] > 115).mean()), 2))


SETS = [trodden_earth, driftwood_plank, barnacle_post, nipa_wall, thatch_cogon, sawali_weave, karst_limestone, terrace_stone, rice_seedling]
def boards(names):
    """One picture per set for looking at: 3 x 3 tiles, lit from the side, and every map."""
    import json
    from PIL import Image, ImageDraw, ImageFont
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'textures')

    def font(size, bold=False):
        p = f"/usr/share/fonts/truetype/liberation/LiberationSans-{'Bold' if bold else 'Regular'}.ttf"
        return ImageFont.truetype(p, size) if os.path.exists(p) else ImageFont.load_default(size)

    def grey(im):
        if not im.mode.startswith('I'):
            return im
        a = np.asarray(im, np.float32)
        return Image.fromarray(((a - a.min()) / max(1, a.max() - a.min()) * 255).astype(np.uint8))
    for name in names:
        d = os.path.join(root, name)
        about = os.path.join(d, f'{name}_info.json')
        info = json.load(open(about)) if os.path.exists(about) else {}
        load = lambda m: grey(Image.open(os.path.join(d, f'{name}_{m}')))
        card = os.path.exists(os.path.join(d, f'{name}_basecolor.png'))
        board = Image.new('RGB', (1920, 1080), (34, 37, 42))
        draw = ImageDraw.Draw(board)
        draw.text((54, 36), name, fill=(238, 240, 244), font=font(52, True))
        draw.text((56, 100), (f"Tile: {info['tile_m']} m" if info else 'One picture with cut-outs') + (f"  |  Relief: {info['height_m'] * 1000:.0f} mm" if 'height_m' in info else ''), fill=(176, 182, 190), font=font(24))
        base = load('basecolor.png' if card else 'basecolor.jpg')
        if card:
            back = Image.new('RGB', base.size, (70, 74, 80))
            back.paste(base, (0, 0), base.getchannel('A'))
            board.paste(back.resize((600, 600), Image.LANCZOS), (54, 165))
            draw.text((54, 778), 'Cut-out cards: rice seedlings above, grass and ferns below', fill=(205, 210, 216), font=font(20, True))
        else:
            for k in range(9):
                board.paste(base.convert('RGB').resize((200, 200), Image.LANCZOS), (54 + k % 3 * 200, 165 + k // 3 * 200))
            draw.text((54, 778), '3 x 3 tiles', fill=(205, 210, 216), font=font(20, True))
        if os.path.exists(os.path.join(d, f'{name}_normal_gl.png')):
            c = (np.asarray(base.convert('RGB').resize((600, 600), Image.LANCZOS), np.float32) / 255) ** 2.2
            n = np.asarray(load('normal_gl.png').convert('RGB').resize((600, 600), Image.LANCZOS), np.float32) / 127.5 - 1
            light = np.array((-0.62, 0.45, 0.64))
            lit = np.clip((n * light).sum(-1), 0, 1)[..., None] * 1.55 + 0.16
            board.paste(Image.fromarray((np.clip(c * lit, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)), (690, 165))
            draw.text((690, 778), 'One tile, lit from the upper left', fill=(205, 210, 216), font=font(20, True))
        maps = [(m, l) for m, l in (('basecolor.jpg', 'Base colour'), ('normal_gl.png', 'Normal (OpenGL)'), ('roughness.jpg', 'Roughness'), ('ao.jpg', 'Ambient occlusion'), ('height.png', 'Height (16-bit)'), ('metallic.jpg', 'Metallic')) if os.path.exists(os.path.join(d, f'{name}_{m}'))]
        for i, (m, label) in enumerate(maps):
            x, y = 1330 + i % 2 * 278, 165 + i // 2 * 302
            board.paste(load(m).convert('RGB').resize((250, 250), Image.LANCZOS), (x, y))
            draw.text((x, y + 256), label, fill=(205, 210, 216), font=font(20, True))
        board.save(os.path.join(root, 'boards', f'{name}_board.jpg'), quality=92)
        print('board', name)


if __name__ == '__main__' and sys.argv[1:2] == ['--boards']:
    boards(sys.argv[2:] or [f.__name__ for f in SETS])
elif __name__ == '__main__':
    pick = sys.argv[2:]
    for f in SETS:
        if not pick or f.__name__ in pick:
            f(sys.argv[1])
