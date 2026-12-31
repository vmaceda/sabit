"""Texture sets for Intramuros: tuff block, wet cobbles, shell windows, clay roof tiles, lime plaster, dark timber, turf and leaf cards.

    python generate_intramuros_textures.py OUT_DIR [set ...]

Uses the noise, erosion and export helpers in generate_textures.py (needs numpy, scipy, pillow).
Down the picture is down the wall or the roof slope: rain marks run that way.
"""
import json
import os
import sys
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
import generate_textures as t
from generate_textures import F, N, xx, yy, spectral, worley, smooth, blur, warp, erosion, hexc, mix, ramp, save

PI2 = 2 * np.pi


def run_down(src, length):
    """Lets a mark run down the picture from wherever `src` is set, fading over `length` of a tile."""
    k = np.exp(-np.arange(N) / (length * N)).astype(F)
    a = np.fft.irfft(np.fft.rfft(src, axis=0) * np.fft.rfft(k)[:, None], n=N, axis=0)
    return (a / (0.02 * N)).astype(F)


def bonded(seed, rows, across, wobble):
    """Blocks laid in bond. Returns signed metres to the nearest joint, block id, and place in the block (-1..1 across and down)."""
    r = np.random.default_rng(seed)
    cut = np.cumsum(r.uniform(0.82, 1.18, rows)); cut = np.r_[0, cut / cut[-1]]
    x = (xx + (spectral(seed + 1, 2.4, 2, 60) - 0.5) * wobble) % 1
    y = (yy + (spectral(seed + 2, 2.4, 2, 60) - 0.5) * wobble) % 1
    row = np.clip(np.searchsorted(cut, y, 'right') - 1, 0, rows - 1)
    fy = (y - cut[row]) / (cut[row + 1] - cut[row])
    dy = np.minimum(y - cut[row], cut[row + 1] - y)
    dx, fx, bid = np.zeros_like(xx), np.zeros_like(xx), np.zeros_like(row)
    for j in range(rows):
        e = np.cumsum(r.uniform(0.7, 1.3, across)); e = np.r_[0, e / e[-1]]
        s = (x + (j % 2) * 0.5 / across + r.uniform(-0.05, 0.05)) % 1
        c = np.clip(np.searchsorted(e, s, 'right') - 1, 0, across - 1)
        m = row == j
        dx[m] = np.minimum(s - e[c], e[c + 1] - s)[m]
        fx[m] = ((s - e[c]) / (e[c + 1] - e[c]))[m]
        bid[m] = (j * across + c)[m]
    return dx * t.TILE, dy * t.TILE, bid, fx * 2 - 1, fy * 2 - 1


def adobe_block(out):
    """Volcanic tuff, which Manila masons call adobe: soft, pitted, laid with lime."""
    rows, across = 5, 3
    dx, dy, bid, fx, fy = bonded(501, rows, across, 0.012)
    r = np.random.default_rng(5).random((rows * across, 5)).astype(F)[bid]
    broad, mid, fine = spectral(503, 2.4, 1, 24), spectral(504, 1.9, 6, 200), spectral(505, 1.0, 90, 1000)
    # Corners go first: distance to the joint is rounded off more where two joints meet, and more on weak blocks.
    q = 0.030 + 0.05 * r[..., 0]
    corner = q - np.hypot(np.clip(q - dx, 0, None), np.clip(q - dy, 0, None))
    edge = np.minimum(np.minimum(dx, dy), corner) + (mid - 0.5) * 0.022 + (fine - 0.5) * 0.003
    block = smooth(0.005, 0.017, edge)
    spall = smooth(0.62, 0.70, 0.55 * spectral(506, 2.2, 2, 90) + 0.30 * mid + 0.22 * (1 - np.clip(edge / 0.09, 0, 1)) + 0.10 * r[..., 1])
    # Rain comes off each ledge and cuts channels that fork as they go down.
    _, carve = erosion(broad * 0.7 + 0.5 * spectral(507, 2.0, 2, 40, (3, 1)), 5, 9, 0.34, 508)
    gully = np.clip(-carve * 3.2, 0, 1)
    ledge = smooth(0.030, 0.004, dy) * smooth(0.42, 0.75, spectral(509, 1.6, 4, 200, (1, 14)))
    drip = np.clip(run_down(ledge, 0.10), 0, 1) * (0.35 + 0.65 * spectral(510, 1.4, 6, 400, (1, 18)))
    d, ids = worley(511, 5200, 0.012)
    keep = np.random.default_rng(6).random((5200, 2)).astype(F)[ids]
    size = 0.16 + 0.34 * keep[..., 1] ** 2
    pit = smooth(size, size * 0.45, d[..., 0]) * (keep[..., 0] < 0.38)                # gas pockets and lost pumice
    lump = smooth(size * 1.1, size * 0.7, d[..., 0]) * (keep[..., 0] > 0.86)          # pumice still in place
    tool = (0.5 + 0.5 * np.cos(PI2 * (xx * 74 + yy * 50 + (mid - 0.5) * 3))) * smooth(0.45, 0.7, r[..., 2]) * (1 - spall)
    h = block * (0.024 + r[..., 3] * 0.010 + fx * (r[..., 4] - 0.5) * 0.006 + fy * (r[..., 1] - 0.5) * 0.005)
    h = h - spall * block * (0.008 + 0.008 * mid) - gully * 0.006 * block - drip * 0.0025 * block + broad * 0.004
    h = h - pit * 0.0036 * block + lump * 0.0012 * block + fine * 0.0014 + tool * 0.0009 * block
    mortar = smooth(0.75, 0.25, block)
    shade = smooth(0.030, 0.008, edge) * block                                        # dirt gathers against the joint
    h = h + mortar * (0.004 + 0.005 * mid)
    col = ramp(np.clip(r[..., 0] * 0.55 + mid * 0.30 + fine * 0.15, 0, 1), (0, '#6f6656'), (0.35, '#8f836d'), (0.7, '#a89a80'), (1, '#b9aa8c'))
    col = mix(col, ramp(fine, (0, '#a5977b'), (1, '#bdaf92')), spall * 0.42)
    col = mix(col, hexc('#5d5446'), pit * 0.7)
    col = mix(col, hexc('#cfc6b0'), lump * 0.7)
    col = mix(col, ramp(mid, (0, '#8f8674'), (1, '#c2b8a2')), mortar * 0.8)
    col = mix(col, hexc('#4b4437'), shade * (0.25 + 0.45 * mid))
    salt = smooth(0.55, 0.85, 0.6 * spectral(512, 2.0, 2, 120) + 0.4 * (fy * 0.5 + 0.5)) * (0.5 + 0.5 * fine)
    col = mix(col, hexc('#ddd8cb'), salt * 0.30)
    soot = np.clip(drip * 0.9 + gully * 0.45, 0, 1) * (1 - spall * 0.6)
    col = mix(col, hexc('#2e2c27'), soot * 0.62)
    moss = smooth(0.62, 0.80, 0.5 * spectral(513, 2.0, 2, 200) + 0.3 * mortar + 0.3 * soot)
    col = mix(col, ramp(fine, (0, '#394225'), (1, '#66703c')), moss * 0.7)
    save(out, 'adobe_block', h.astype(F), col, np.clip(0.84 + fine * 0.10 - soot * 0.04 + moss * 0.05, 0.75, 0.97), np.zeros_like(h),
         'Volcanic tuff blocks in lime mortar: pumice pits, spalled corners, rain channels running off each ledge, salt bloom and a little moss.', 1.3, 0.05, {'moss_mask': moss})


def cells(seed, count, relax=6, wobble=0.0):
    """Evenly spread cells on a torus. Returns distance to the border, distance to the middle, and id, all in tiles."""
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


def cobble_wet(out):
    """River stones set by hand, worn flat on top, after rain. Water stands in the low joints."""
    count = 190
    border, middle, ids, ax, ay = cells(521, count, 5, 0.018)
    border, middle, ax, ay = (v * t.TILE for v in (border, middle, ax, ay))
    r = np.random.default_rng(7).random((count, 6)).astype(F)[ids]
    broad, mid, fine = spectral(523, 2.4, 1, 14), spectral(524, 1.9, 8, 220), spectral(525, 1.0, 90, 1000)
    e = border + (mid - 0.5) * 0.008
    dome = np.sqrt(np.clip(1 - (1 - np.clip((e - 0.005) / 0.040, 0, 1)) ** 2, 0, 1))
    stone = smooth(0.003, 0.009, e)
    _, carve = erosion(broad, 5, 11, 0.32, 526)
    gully = np.clip(-carve * 3, 0, 1)
    crack = np.exp(-(((lambda w: w[..., 1] - w[..., 0])(worley(527, 420, 0.06)[0])) / 0.03) ** 2) * (r[..., 0] > 0.80) * stone
    chip = smooth(0.72, 0.78, 0.6 * mid + 0.4 * spectral(528, 1.8, 10, 300)) * stone * smooth(0.05, 0.015, e)
    h = dome * (0.017 + 0.006 * r[..., 1]) + stone * (ax * (r[..., 2] - 0.5) + ay * (r[..., 3] - 0.5)) * 0.10
    h = h + (broad - 0.5) * 0.034 + stone * (mid - 0.5) * 0.0032 + fine * 0.0009 - crack * 0.003 - chip * 0.004 - gully * 0.003
    grit = (1 - stone) * (0.004 * mid + 0.003 * fine)
    h = (h + grit).astype(F)
    level = np.percentile(h, 33)
    ripple = (spectral(529, 1.8, 6, 60) - 0.5) * 0.0004
    pool = smooth(0.0012, -0.0012, h - level)
    damp = np.clip(smooth(0.012, 0.0, h - level) + 0.25 * gully, 0, 1)
    kind = r[..., 4]
    col = ramp(np.clip(kind * 0.75 + mid * 0.17 + fine * 0.08, 0, 1), (0, '#3e4143'), (0.3, '#565654'), (0.55, '#6d6759'), (0.8, '#7d7568'), (1, '#8d8a83'))
    speck = smooth(0.72, 0.80, fine) * stone
    col = mix(col, hexc('#a7a299'), speck * 0.35)
    col = mix(col, hexc('#a39d90'), smooth(0.7, 1.0, dome) * 0.18)                    # feet and wheels polish the tops
    col = mix(col, ramp(mid * 0.6 + fine * 0.4, (0, '#2a251d'), (1, '#5b4f3d')), (1 - stone) * 0.9)
    moss = smooth(0.58, 0.74, 0.7 * spectral(530, 2.0, 2, 120) + 0.3 * fine) * smooth(0.016, 0.004, e)
    col = mix(col, ramp(fine, (0, '#2c3a1a'), (1, '#5a6b30')), moss * 0.8)
    col = mix(col, hexc('#24262a'), crack * 0.7)
    col = col * (1 - 0.42 * damp)[..., None]                                          # wet stone is darker
    col = mix(col, hexc('#27251f'), pool * 0.60)
    rough = 0.34 + fine * 0.10 + (1 - stone) * 0.25 + moss * 0.2 - smooth(0.7, 1.0, dome) * 0.05 - damp * 0.14
    rough = np.where(pool > 0, rough * (1 - pool) + 0.05 * pool, rough)
    h = np.where(h < level, level + ripple * pool, h).astype(F)
    save(out, 'cobble_wet', h, col, np.clip(rough, 0.05, 0.9), np.zeros_like(h),
         'Hand-set river stones after rain: worn tops, sand and moss in the joints, standing water in the low spots.', 1.5, 0.05, {'puddle_mask': pool})


def capiz_shell(out):
    """Sliding window sash: squares of windowpane oyster shell in a narrow wooden lattice."""
    t.small_tile(0.64)
    n = 8
    ix, iy = np.floor(xx * n).astype(int), np.floor(yy * n).astype(int)
    u, v = (xx * n) % 1 - 0.5, (yy * n) % 1 - 0.5
    r = np.random.default_rng(8).random((n * n, 8)).astype(F)[iy * n + ix]
    broad, mid, fine = spectral(541, 2.4, 1, 24), spectral(542, 1.9, 6, 240), spectral(543, 1.0, 90, 1000)
    cell = 0.64 / n
    wob = (spectral(544, 2.0, 2, 50) - 0.5) * 0.0012
    ex, ey = (0.5 - np.abs(u)) * cell + wob * 0.8, (0.5 - np.abs(v)) * cell + wob           # metres to the middle of each bar
    half = 0.0058
    upright = smooth(half + 0.0005, half - 0.0005, ex)
    rail = smooth(half + 0.0005, half - 0.0005, ey) * (1 - upright)
    wood = np.clip(upright + rail, 0, 1)
    lip = np.clip(np.where(upright > 0.5, 1 - (ex / half) ** 4, 1 - (ey / half) ** 4), 0, 1)
    # Shell: growth rings about a hinge off one corner, thin radial flaws, and a cloudy pearl layer.
    hx = np.where(r[..., 0] < 0.5, -1, 1) * (0.45 + 0.5 * r[..., 1]); hy = np.where(r[..., 2] < 0.5, -1, 1) * (0.45 + 0.5 * r[..., 3])
    rad, ang = np.hypot(u - hx, v - hy), np.arctan2(v - hy, u - hx)
    ring = 0.5 + 0.5 * np.sin(PI2 * ((rad ** 1.35) * (6 + 5 * r[..., 4]) + (broad - 0.5) * 1.2 + (mid - 0.5) * 0.5))
    ring = ring * (0.35 + 0.65 * smooth(0.3, 0.7, spectral(551, 1.8, 6, 90)))
    ray = 0.5 + 0.5 * np.sin(ang * (70 + 40 * r[..., 5]) + (mid - 0.5) * 8)
    cloud = np.clip(0.5 * mid + 0.3 * broad + 0.2 * ring, 0, 1)
    w = worley(545, 260, 0.05)[0]
    crack = np.exp(-((w[..., 1] - w[..., 0]) / 0.022) ** 2) * (r[..., 6] > 0.90) * (1 - wood)
    _, carve = erosion(broad * 0.6 + 0.4 * spectral(546, 2.0, 2, 40, (4, 1)), 5, 9, 0.32, 547)
    gully = np.clip(-carve * 3, 0, 1)
    grain_v, grain_h = spectral(548, 1.3, 8, 900, (1, 26)), spectral(549, 1.3, 8, 900, (26, 1))
    grain = np.where(upright > 0.5, grain_v, grain_h)
    paint = smooth(0.50, 0.58, 0.5 * spectral(550, 1.9, 4, 400) + 0.3 * grain + 0.25 * (1 - gully))
    h = wood * (0.0052 + lip * 0.0010 + upright * 0.0003 + paint * 0.0002 - (1 - paint) * grain * 0.0005)
    h = h + (1 - wood) * (0.0006 + (r[..., 7] - 0.5) * 0.0005 + (u * (r[..., 1] - 0.5) + v * (r[..., 3] - 0.5)) * 0.0010 + ring * 0.00010 + ray * 0.00004 + mid * 0.0003 - crack * 0.0004)
    shell = ramp(np.clip(cloud * 0.75 + r[..., 4] * 0.35 - 0.05, 0, 1), (0, '#b5a88a'), (0.4, '#cfc6ad'), (0.75, '#dedaca'), (1, '#e6e6dd'))
    shell = mix(shell, ramp(ring, (0, '#c9b48f'), (0.5, '#d5d9d2'), (1, '#dccfd0')), 0.08 + 0.18 * mid + 0.08 * ray)          # pearl shifts pink to green
    old = smooth(0.74, 0.95, r[..., 5])
    shell = mix(shell, hexc('#a98f60'), old * 0.45)
    seam = smooth(0.0135, 0.006, np.minimum(ex, ey)) * (1 - wood)
    shell = mix(shell, hexc('#5a4c37'), np.clip(seam * 0.55 + gully * 0.35 * (0.4 + 0.6 * mid), 0, 0.8))
    shell = mix(shell, hexc('#5f5340'), crack * 0.8)
    timber = mix(ramp(grain, (0, '#43301f'), (1, '#8a6b49')), ramp(grain * 0.4 + mid * 0.6, (0, '#33251a'), (1, '#513a28')), paint)
    col = mix(shell, timber, wood)
    rough = np.where(wood > 0.5, 0.52 + (1 - paint) * 0.24 + grain * 0.08, 0.22 + mid * 0.12 + ring * 0.04 + seam * 0.35 + gully * 0.15 + crack * 0.2)
    light = np.clip((1 - wood) * (0.62 + 0.30 * cloud - 0.22 * old - 0.55 * seam - 0.30 * gully - crack * 0.4), 0, 1)
    save(out, 'capiz_shell', h.astype(F), col, np.clip(rough, 0.15, 0.9), np.zeros_like(h),
         'Windowpane oyster in a wooden lattice: growth rings, pearl sheen, a few cracked and yellowed panes, rain grime at the seams.', 1.4, 0.012, {'light_mask': light})


def clay_roof_tile(out):
    """Half-round clay tiles, laid as pans with covers over the gaps. The slope runs down the picture."""
    cols, rows = 9, 6
    broad, mid, fine = spectral(561, 2.4, 1, 20), spectral(562, 1.9, 6, 220), spectral(563, 1.0, 90, 1000)
    rng = np.random.default_rng(9)
    R = rng.random((2, cols, rows, 7)).astype(F)

    def course(kind, shift):
        """One layer: surface height, tile numbers, place along and across. Each tile laps over the one below it."""
        x = xx * cols + shift
        c = np.floor(x).astype(int) % cols
        slide = rng.uniform(-0.05, 0.05, (cols, rows)).astype(F)
        y = yy * rows + (0.5 if kind else 0)
        k = np.floor(y).astype(int) % rows
        fy = y - np.floor(y)
        over = fy < slide[c, k] + 0.05 + (warped - 0.5) * 0.05                         # the foot of the tile above still covers this strip
        k, fy = np.where(over, (k - 1) % rows, k), np.where(over, fy + 1, fy)
        r = R[kind, c, k]
        a = (x - np.floor(x) - 0.5) + (r[..., 0] - 0.5) * 0.05 + (r[..., 1] - 0.5) * 0.06 * (fy - 0.5)
        return a, fy, r, c * rows + k + kind * cols * rows

    warped = spectral(564, 1.6, 10, 400)
    pitch = t.TILE / cols                                                               # 22 cm from cover to cover
    a0, f0, r0, i0 = course(0, 0.0)
    a1, f1, r1, i1 = course(1, 0.5)
    pan = 0.028 * (np.clip(np.abs(a0) / 0.5, 0, 1) ** 2) + 0.016 * f0 + r0[..., 2] * 0.005
    wide = 0.36 + 0.035 * f1                                                            # covers are wider at the foot
    arch = np.sqrt(np.clip(1 - (a1 / wide) ** 2, 0, 1))
    cover = np.where(np.abs(a1) < wide, 0.022 + arch * 0.056 + 0.016 * f1 + r1[..., 2] * 0.006, -1)
    top = cover > pan
    pick = lambda p, q: np.where(top, p, q)
    fy, ids = pick(f1, f0), pick(i1, i0)
    r = np.where(top[..., None], r1, r0)
    foot = smooth(0.90, 1.03, fy)
    _, carve = erosion(broad * 0.6 + 0.5 * spectral(565, 2.0, 2, 40, (4, 1)), 5, 9, 0.32, 566)
    gully = np.clip(-carve * 3, 0, 1)
    chip = smooth(0.66, 0.73, 0.45 * mid + 0.30 * warped + 0.38 * foot + 0.12 * r[..., 3] - 0.03)
    ridge = 0.5 + 0.5 * np.sin(PI2 * fy * 16 + (mid - 0.5) * 3)                        # finger marks across the wet clay
    h = np.maximum(cover, pan) - chip * 0.0045 - gully * 0.002 + mid * 0.0022 + fine * 0.0009 + ridge * 0.0004
    h = blur(h.astype(F), 0.8)
    tone = np.clip(r[..., 4] * 0.62 + mid * 0.24 + broad * 0.14, 0, 1)
    col = ramp(tone, (0, '#6d4538'), (0.3, '#875544'), (0.6, '#9f6a53'), (0.85, '#b18068'), (1, '#b9977f'))
    burnt = smooth(0.80, 0.95, r[..., 5])
    col = mix(col, hexc('#4c3a35'), burnt * 0.6)
    col = mix(col, hexc('#4a443c'), smooth(0.45, 0.85, broad * 0.6 + mid * 0.4) * 0.38)  # a hundred years of city soot
    col = mix(col, ramp(fine, (0, '#a87057'), (1, '#c4937a')), chip * 0.6)
    side = np.where(top, 0, smooth(0.30, 0.08, np.abs(a0)))                            # water and leaves collect in the pans
    under = run_down((foot * (fine > 0.35)).astype(F), 0.05)
    grime = np.clip(gully * 0.55 + side * 0.45 * smooth(0.35, 0.65, broad + (mid - 0.5) * 0.5) + np.clip(under, 0, 1) * 0.35, 0, 0.9)
    col = mix(col, ramp(fine, (0, '#231f1b'), (1, '#4a4239')), grime * 0.75)
    lichen = smooth(0.66, 0.76, 0.50 * spectral(567, 1.3, 14, 420) + 0.32 * spectral(568, 2.2, 1, 20) + 0.18 * r[..., 6]) * (0.35 + 0.65 * fine)
    col = mix(col, ramp(fine, (0, '#8d8f7a'), (1, '#c3c3ad')), lichen * 0.6)
    moss = smooth(0.60, 0.72, 0.5 * spectral(569, 2.0, 2, 160) + 0.35 * side + 0.25 * foot * (1 - top)) * (1 - chip)
    col = mix(col, ramp(fine, (0, '#2e331f'), (1, '#5d6340')), moss * 0.75)
    h = h + moss * 0.003 * (0.5 + fine) + lichen * 0.0006
    save(out, 'clay_roof_tile', h.astype(F), col, np.clip(0.74 + fine * 0.12 + grime * 0.05 + moss * 0.08 - burnt * 0.12, 0.5, 0.97), np.zeros_like(h),
         'Half-round clay tiles, pans with covers over the gaps: kiln colours from salmon to burnt, chipped feet, soot, lichen, and moss in the pans.', 1.2, 0.08, {'moss_mask': moss})


def lime_plaster(out):
    """Hand-trowelled lime wash. Kept pale and even, so models can tint it to any house colour."""
    broad, mid, fine = spectral(571, 2.4, 1, 20), spectral(572, 1.9, 5, 200), spectral(573, 1.0, 90, 1000)
    sweep = 0.6 * spectral(574, 1.8, 4, 160, (1, 5)) + 0.4 * spectral(575, 1.8, 4, 160, (5, 1))       # trowel strokes, two ways
    _, carve = erosion(broad * 0.6 + 0.5 * spectral(576, 2.0, 2, 40, (4, 1)), 5, 9, 0.32, 577)
    gully = np.clip(-carve * 3, 0, 1)
    flake = 0.45 * spectral(578, 2.0, 3, 300) + 0.30 * mid + 0.22 * gully + 0.10 * fine
    lost = smooth(0.660, 0.672, flake)                                                                  # top coat gone
    rim = smooth(0.630, 0.660, flake) * (1 - lost)
    w = worley(579, 90, 0.10)[0]
    crack = np.exp(-((w[..., 1] - w[..., 0]) / 0.012) ** 2) * smooth(0.45, 0.65, broad) * (1 - lost)
    h = (sweep - 0.5) * 0.0022 + (broad - 0.5) * 0.004 + fine * 0.0004 + rim * 0.0008 - lost * (0.0030 - mid * 0.0014) - crack * 0.0012 - gully * 0.0006
    col = ramp(np.clip(0.5 * broad + 0.3 * sweep + 0.2 * fine, 0, 1), (0, '#cfcabf'), (0.5, '#dcd8ce'), (1, '#e6e3da'))
    col = mix(col, ramp(mid, (0, '#a39a89'), (1, '#beb5a2')), lost * 0.85)
    col = mix(col, hexc('#8d8677'), np.clip(gully * 0.45 * (0.4 + 0.6 * mid), 0, 1))
    col = mix(col, hexc('#6f685b'), crack * 0.6)
    save(out, 'lime_plaster', h.astype(F), col, np.clip(0.80 + fine * 0.08 + lost * 0.06 + gully * 0.03, 0.75, 0.95), np.zeros_like(h),
         'Trowelled lime wash: hairline cracks, small lost flakes and thin rain streaks. Pale on purpose, for tinting to any house colour.', 1.2, 0.02, {'flake_mask': lost})


def dark_timber(out):
    """Oiled hardwood boards. Grain runs up the picture; ten boards to a repeat."""
    n = 10
    broad, mid, fine = spectral(581, 2.4, 1, 24), spectral(582, 1.9, 5, 200), spectral(583, 1.0, 90, 1000)
    x = xx * n + (spectral(584, 2.4, 1, 12, (1, 6)) - 0.5) * 0.02
    b = np.floor(x).astype(int) % n
    fx = x - np.floor(x)
    r = np.random.default_rng(10).random((n, 4)).astype(F)[b]
    gap = smooth(0.030, 0.008, np.minimum(fx, 1 - fx))
    wave = spectral(585, 2.2, 2, 60, (1, 10))
    ring = 0.5 + 0.5 * np.sin(PI2 * ((fx - 0.5) * (5 + 6 * r[..., 0]) + wave * 5 + r[..., 1] * 7))
    grain = 0.55 * spectral(586, 1.2, 8, 1000, (1, 40)) + 0.45 * ring
    _, carve = erosion(0.4 * broad + 0.6 * spectral(587, 2.0, 2, 40, (6, 1)), 5, 9, 0.32, 588)
    gully = np.clip(-carve * 3, 0, 1)                                                                    # rain opens the soft wood
    split = smooth(0.80, 0.86, spectral(589, 1.5, 6, 500, (1, 34))) * smooth(0.45, 0.75, broad)
    grey = smooth(0.45, 0.85, 0.6 * broad + 0.4 * gully)
    h = grain * 0.0011 - gully * 0.0009 - split * 0.0022 - gap * 0.0045 + r[..., 2] * 0.0012 + fine * 0.0002
    col = ramp(np.clip(grain * 0.55 + r[..., 3] * 0.45, 0, 1), (0, '#4b3321'), (0.5, '#6b4a30'), (1, '#8a6544'))
    col = mix(col, ramp(grain, (0, '#5f564a'), (1, '#8b8172')), grey * 0.45)
    col = mix(col, hexc('#2b2019'), np.clip(gap * 0.85 + split * 0.7, 0, 1))
    save(out, 'dark_timber', h.astype(F), col, np.clip(0.52 + grain * 0.10 + grey * 0.12 + gap * 0.1, 0.45, 0.85), np.zeros_like(h),
         'Oiled hardwood boards: raised grain, silvering and splits where rain runs, dark gaps between boards.', 1.2, 0.02)


def rampart_grass(out):
    """Mown turf on old earth: thousands of blades, bare patches along the wash lines."""
    from PIL import Image, ImageDraw
    broad, mid, fine = spectral(591, 2.3, 1, 20), spectral(592, 1.9, 6, 200), spectral(593, 1.0, 90, 1000)
    _, carve = erosion(broad, 5, 11, 0.32, 594)
    gully = np.clip(-carve * 3, 0, 1)
    bare = smooth(0.62, 0.74, 0.5 * spectral(595, 2.0, 2, 160) + 0.25 * mid + 0.35 * gully)
    rng = np.random.default_rng(11)
    top, tone = Image.new('L', (N, N)), Image.new('L', (N, N))
    a, b = ImageDraw.Draw(top), ImageDraw.Draw(tone)
    k = 52000
    X, Y, A, L, T = rng.random(k) * N, rng.random(k) * N, rng.random(k) * PI2, rng.uniform(14, 40, k), rng.integers(20, 256, k)
    for i in range(k):
        x, y = X[i], Y[i]
        if bare[int(y), int(x)] > rng.random():
            continue
        p = [(x, y), (x + np.cos(A[i]) * L[i] * 0.5, y + np.sin(A[i]) * L[i] * 0.5), (x + np.cos(A[i] + 0.4) * L[i], y + np.sin(A[i] + 0.4) * L[i])]
        for ox in ((0, N) if x < 44 else (0, -N) if x > N - 44 else (0,)):
            for oy in ((0, N) if y < 44 else (0, -N) if y > N - 44 else (0,)):
                q = [(u + ox, v + oy) for u, v in p]
                a.line(q, fill=int(60 + 195 * i / k), width=3)
                b.line(q, fill=int(T[i]), width=3)
    blade, tint = np.asarray(top).astype(F) / 255, np.asarray(tone).astype(F) / 255
    on = (blade > 0).astype(F)
    h = broad * 0.012 + blade * 0.014 + (1 - on) * (mid * 0.005 + fine * 0.002) - gully * 0.004
    col = ramp(np.clip(tint * 0.7 + broad * 0.3, 0, 1), (0, '#3c4a22'), (0.45, '#5c6b2f'), (0.8, '#7f8443'), (1, '#a39a5f'))
    col = col * (0.45 + 0.55 * blade)[..., None]
    col = mix(ramp(mid * 0.6 + fine * 0.4, (0, '#4b3d2b'), (1, '#7a6850')), col, on)
    save(out, 'rampart_grass', h.astype(F), np.maximum(col, 0.013), np.clip(0.80 + fine * 0.1, 0.75, 0.95), np.zeros_like(h),
         'Mown turf over old earth: single blades, dry tips, and bare soil where rain washes through.', 1.3, 0.02)


def leaf_cards(out):
    """A spray of leaves with alpha, for trees, pots and hanging plants. Pale, so models can tint it. Not seamless."""
    import os
    from scipy import ndimage as nd
    S = 2048
    rng = np.random.default_rng(12)
    col = np.zeros((S, S, 3), np.float32)
    alpha = np.zeros((S, S), np.float32)
    cloud = nd.zoom(rng.random((64, 64)), S / 64, order=3).astype(np.float32)
    grit = nd.gaussian_filter(rng.random((S, S)).astype(np.float32), 1.6)
    grit = (grit - grit.mean()) / grit.std()

    def stroke(x0, y0, x1, y1, w, c):
        """One piece of twig or stalk, round and lit from the upper left."""
        pad = int(w + 3)
        ax, bx = max(0, int(min(x0, x1)) - pad), min(S, int(max(x0, x1)) + pad)
        ay, by = max(0, int(min(y0, y1)) - pad), min(S, int(max(y0, y1)) + pad)
        if ax >= bx or ay >= by:
            return
        Y, X = np.mgrid[ay:by, ax:bx].astype(np.float32)
        dx, dy = x1 - x0, y1 - y0
        n = np.hypot(dx, dy) + 1e-6
        f = np.clip(((X - x0) * dx + (Y - y0) * dy) / n ** 2, 0, 1)
        off = ((X - x0) * -dy + (Y - y0) * dx) / n
        d = np.hypot(X - x0 - f * dx, Y - y0 - f * dy)
        m = np.clip(w / 2 - d + 0.5, 0, 1)
        side = np.sign(-dy * -0.6 + dx * -0.8) or 1
        lit = 0.72 + 0.34 * side * off / (w / 2) + 0.07 * grit[ay:by, ax:bx]
        col[ay:by, ax:bx] = col[ay:by, ax:bx] * (1 - m[..., None]) + np.array(c, np.float32) * lit[..., None] * m[..., None]
        alpha[ay:by, ax:bx] = np.maximum(alpha[ay:by, ax:bx], m)

    def leaf(x, y, a, l, depth):
        """One blade: midrib, side veins, the bulge between them, a fold, a sheen and the marks of a season outdoors."""
        r = int(l * 1.12) + 24
        ax, bx, ay, by = max(0, int(x) - r), min(S, int(x) + r), max(0, int(y) - r), min(S, int(y) + r)
        Y, X = np.mgrid[ay:by, ax:bx].astype(np.float32)
        c, s = np.cos(a), np.sin(a)
        t = ((X - x) * c + (Y - y) * s) / l
        bow = rng.uniform(-0.11, 0.11)
        v = (-(X - x) * s + (Y - y) * c) / l - bow * np.sin(np.pi * np.clip(t, 0, 1))
        tt = np.clip(t, 0.0, 1.0)
        broad = rng.uniform(0.185, 0.235)
        half = broad * np.sin(np.pi * tt ** 0.74) ** 0.9 * (1 - 0.35 * tt ** 6)
        half = half * (1 + 0.022 * np.sin(tt * rng.uniform(34, 44) + rng.uniform(0, 6))) + 1e-5
        q = v / half
        inside = np.clip((half - np.abs(v)) * l + 0.5, 0, 1) * (t > 0) * (t < 1)
        cl, gr = cloud[ay:by, ax:bx], grit[ay:by, ax:bx]
        # Side veins leave the midrib in pairs and sweep towards the tip.
        n = rng.integers(8, 11)
        u = np.abs(q)
        ph = tt * n - u * 0.95 * (0.6 + 0.5 * tt) + 0.12 * u * u + (q > 0) * 0.35
        away = np.abs((ph + 0.5) % 1 - 0.5)
        wide = 0.075 * (1 - 0.6 * u)
        vein = np.exp(-(away / wide) ** 2) * (1 - u ** 3)
        rib = np.exp(-(v * l / (3.4 * (1 - 0.72 * tt) + 0.8)) ** 2)
        bulge = np.sin(np.pi * (ph % 1))
        # Light from the upper left, on a blade that is folded along the rib and rolled at its rim.
        fold = rng.uniform(0.12, 0.32)
        across = np.sign(q) * fold + q * 0.28 + np.cos(np.pi * (ph % 1)) * 0.16 * (1 - u) + rng.uniform(-0.2, 0.2)
        length = (tt - 0.45) * rng.uniform(0.1, 0.7) + rng.uniform(-0.15, 0.15)
        gx, gy = c * length - s * across, s * length + c * across
        nz = 1 / np.sqrt(1 + gx * gx + gy * gy)
        lit = np.clip((-0.42 * gx - 0.52 * gy + 0.74) * nz, 0, 1.4) / 0.74
        shine = np.clip((-0.30 * gx - 0.38 * gy + 0.87) * nz, 0, 1) ** 26
        hue = rng.random()
        base = (1 - hue) * np.array([0.62, 0.72, 0.44]) + hue * np.array([0.78, 0.84, 0.50])
        if rng.random() < 0.02:
            base = np.array([0.90, 0.82, 0.46])                                                  # one going yellow
        tone = lit * (0.80 + 0.10 * bulge + 0.22 * (cl - 0.5) + 0.035 * gr)
        c3 = base[None, None] * tone[..., None]
        pale = np.array([0.90, 0.96, 0.66])
        c3 = c3 * (1 - (0.34 * vein)[..., None]) + pale * (0.34 * vein * (0.55 + 0.45 * lit))[..., None]
        c3 = c3 * (1 - (0.75 * rib)[..., None]) + pale * (0.75 * rib * (0.6 + 0.4 * lit))[..., None]
        c3 += (shine * 0.22 * (0.7 + 0.3 * gr.clip(-1, 1)))[..., None]
        # Dry rims and tips, and spots.
        dry = smooth(0.80, 1.02, u + 0.30 * (cl - 0.5) + 0.22 * smooth(0.8, 1, tt)) * rng.uniform(0, 1) ** 2 * 0.6
        spot = smooth(2.1, 2.7, gr + 1.2 * (cl - 0.5)) * rng.uniform(0, 1) ** 2 * 0.8
        for m, k in ((dry, (0.58, 0.42, 0.22)), (spot, (0.40, 0.27, 0.14))):
            c3 = c3 * (1 - m[..., None]) + np.array(k) * (0.7 + 0.3 * lit)[..., None] * m[..., None]
        if rng.random() < 0.16:                                                                  # nibbled
            for _ in range(rng.integers(1, 4)):
                ht, hq, hr = rng.uniform(0.3, 0.8), rng.choice([-1, 1]) * rng.uniform(0.5, 1.05), rng.uniform(0.02, 0.045)
                d = np.hypot(t - ht, v - hq * broad * 0.85) + 0.008 * (cl - 0.5)
                inside = inside * smooth(hr, hr + 0.006, d)
                rim = np.exp(-((d - hr) / 0.012) ** 2)[..., None] * 0.7
                c3 = c3 * (1 - rim) + np.array((0.42, 0.29, 0.15)) * rim
        c3 *= depth
        # It shades what lies behind it.
        shade = nd.gaussian_filter(nd.shift(inside, (l * 0.055, l * 0.035), order=1), l * 0.035)
        col[ay:by, ax:bx] *= (1 - 0.62 * shade)[..., None]
        col[ay:by, ax:bx] = col[ay:by, ax:bx] * (1 - inside[..., None]) + c3 * inside[..., None]
        alpha[ay:by, ax:bx] = np.maximum(alpha[ay:by, ax:bx], inside)

    bark = (0.46, 0.38, 0.27)
    leaves = []
    for a, l in ((0, 0.82), (-0.50, 0.72), (0.50, 0.72), (-0.95, 0.46), (0.95, 0.46)):
        a, l = -np.pi / 2 + a, S * l
        px, py = S * 0.5, S * 0.985
        n = 15
        for j in range(1, n + 1):
            a2 = a + 0.22 * np.sin(j * 0.5) * np.sign(a + np.pi / 2 + 0.01) + rng.normal(0, 0.05)
            nx, ny = px + np.cos(a2) * l / n, py + np.sin(a2) * l / n
            stroke(px, py, nx, ny, max(5, 19 - j), bark)
            for s in (-1, 1, rng.choice([-1, 1])):
                if j > 1 and rng.random() < 0.95:
                    size = rng.uniform(0.088, 0.146) * S * (1 - 0.25 * (j / n) ** 3)
                    leaves.append((nx, ny, a2 + s * rng.uniform(0.35, 1.3), size))
            px, py = nx, ny
        for s in (-0.45, 0.1, 0.5):
            leaves.append((px, py, a + s, rng.uniform(0.10, 0.145) * S))
    order = rng.permutation(len(leaves))
    for k, i in enumerate(order):
        x, y, a, l = leaves[i]
        sx, sy = x + np.cos(a) * l * 0.09, y + np.sin(a) * l * 0.09
        depth = 0.50 + 0.50 * (k / len(order)) ** 0.8
        stroke(x, y, sx + np.cos(a) * 4, sy + np.sin(a) * 4, 6, np.array((0.62, 0.66, 0.36)) * depth)
        leaf(sx, sy, a, l * 0.95, depth)
    # The middle colour the models' tints were chosen for.
    seen = alpha > 0.5
    col *= np.array([0.612, 0.645, 0.501]) / col[seen].mean(0)
    im = Image.fromarray(np.dstack([np.clip(col, 0, 1), alpha]).__mul__(255).round().astype(np.uint8)).resize((1024, 1024), Image.LANCZOS)
    a = np.asarray(im).copy()
    ok = a[..., 3] > 200
    idx = nd.distance_transform_edt(~ok, return_distances=False, return_indices=True)
    a[..., :3] = a[idx[0], idx[1], :3]                                       # bleed colour outwards, so edges have no pale rim
    os.makedirs(os.path.join(out, 'leaf_cards'), exist_ok=True)
    Image.fromarray(a).save(os.path.join(out, 'leaf_cards', 'leaf_cards_basecolor.png'))
    print('leaf_cards', 'cover', round(float((a[..., 3] > 127).mean()), 2), flush=True)


def _decal(out, name, size, h, col, alpha, rough, note, ember=None):
    """Writes a decal that does not tile: colour with alpha, normal, 16-bit height, roughness and an ember mask."""
    d = os.path.join(out, name)
    os.makedirs(d, exist_ok=True)
    p = lambda m, e: os.path.join(d, f'{name}_{m}.{e}')
    Image.fromarray(np.dstack([t.u8(t.srgb(np.clip(col, 0, 1))), t.u8(np.clip(alpha, 0, 1))])).save(p('basecolor_alpha', 'png'))
    Image.fromarray(t.u8(t.normal(h) * 0.5 + 0.5)).save(p('normal_gl', 'png'))
    lo, hi = float(h.min()), float(h.max())
    Image.fromarray(((h - lo) / (hi - lo) * 65535).astype(np.uint16)).save(p('height', 'png'))
    Image.fromarray(t.u8(np.clip(rough, 0, 1))).save(p('roughness', 'jpg'), quality=95)
    if ember is not None:
        Image.fromarray(t.u8(np.clip(ember, 0, 1))).save(p('ember_mask', 'jpg'), quality=95)
    json.dump({'name': name, 'size_m': size, 'height_m': round(hi - lo, 4), 'mid': round(-lo / (hi - lo), 4), 'note': note}, open(p('info', 'json'), 'w'), indent=1)
    print(name, 'alpha', round(float(alpha.mean()), 2), 'relief', round(hi - lo, 3), 'm', flush=True)


def _burst(seed, count=70):
    """Distance from the middle and soot thrown outward in tapering rays."""
    x, y = xx * 2 - 1, yy * 2 - 1
    rad, ang = np.hypot(x, y), np.arctan2(y, x)
    rng = np.random.default_rng(seed)
    ray = np.zeros_like(rad)
    for _ in range(count):
        a0, w, l, k = rng.uniform(-np.pi, np.pi), rng.uniform(0.015, 0.08), rng.uniform(0.45, 0.98), rng.uniform(0.3, 1)
        da = np.abs((ang - a0 + np.pi) % (2 * np.pi) - np.pi)
        ray = np.maximum(ray, k * np.exp(-(da / (w * (0.4 + rad))) ** 2) * smooth(l, l * 0.4, rad))
    return rad, ray


def cobble_crater_decal(out):
    """A 6 m blast mark in a cobbled street: stones torn out of the middle, tipped at the rim, soot and lime dust around."""
    t.small_tile(6.0)
    rad, ray = _burst(611)
    count = 1710
    border, middle, ids, ax, ay = (cells(612, count, 5, 0.006))
    border, ax, ay = (v * 6.0 for v in (border, ax, ay))
    r = np.random.default_rng(13).random((count, 6)).astype(F)[ids]
    n1, mid, fine = spectral(613, 2.2, 2, 160), spectral(614, 1.9, 20, 500), spectral(615, 1.0, 100, 1000)
    wob = rad + (n1 - 0.5) * 0.26
    lost = smooth(0.36, 0.30, wob + (r[..., 0] - 0.5) * 0.24)                # whole stones go, not parts of them
    stone = smooth(0.004, 0.012, border + (mid - 0.5) * 0.008) * (1 - lost)
    dome = np.sqrt(np.clip(1 - (1 - np.clip(border / 0.045, 0, 1)) ** 2, 0, 1)) * (1 - lost)
    tipped = smooth(0.62, 0.30, wob)
    er, _ = erosion(spectral(616, 2.6, 2, 30), 5, 9, 0.4, 617)
    bowl = -np.exp(-(wob / 0.19) ** 2) * 0.16 + 0.055 * np.exp(-((wob - 0.33) / 0.08) ** 2)
    c, cid = worley(618, 9000)
    pr = np.random.default_rng(14).random(9000).astype(F)[cid]
    rub = smooth(0.10, 0.34, c[..., 1] - c[..., 0] - (mid - 0.5) * 0.25) * (pr > 0.42 + rad * 0.62)       # angular grit
    b2, bid = worley(621, 900, 0.03)
    br = np.random.default_rng(16).random(900).astype(F)[bid]
    lump = smooth(0.16, 0.30, b2[..., 1] - b2[..., 0]) * (br > 0.70 + 0.30 * np.abs(rad - 0.34) * 2)           # and broken stones
    pr = np.where(lump > rub, 0.45 + 0.5 * (br * 37 % 1), pr)
    rub = np.maximum(rub, lump)
    h = bowl + dome * 0.022 + stone * (ax * (r[..., 2] - 0.5) + ay * (r[..., 3] - 0.5)) * (0.12 + 0.75 * tipped) + (er - 0.5) * 0.05 * lost + rub * 0.014 * pr + lump * 0.045 + fine * 0.002
    fade = smooth(0.98, 0.68, rad)
    h = (h * fade).astype(F)
    earth = ramp(er * 0.6 + fine * 0.4, (0, '#2a2119'), (0.6, '#54452f'), (1, '#7d6a4b'))
    rock = ramp(np.clip(r[..., 4] * 0.75 + mid * 0.25, 0, 1), (0, '#3e4143'), (0.5, '#6d6759'), (1, '#8d8a83'))
    col = mix(earth, rock, stone)
    col = mix(col, ramp(pr, (0.35, '#4f473c'), (0.8, '#94866c'), (0.97, '#a99b80'), (1, '#8f4a33')), rub * 0.85)
    soot = np.clip(smooth(0.60, 0.22, wob) * 0.85 + ray * (0.4 + 0.5 * n1), 0, 1) * smooth(1.0, 0.8, rad)
    col = mix(col, hexc('#0b0a09'), soot * (0.86 - 0.40 * lost * smooth(0.25, 0.05, wob)) * (1 - 0.35 * rub))
    lime = smooth(0.52, 0.75, 0.6 * spectral(619, 1.9, 3, 260) + 0.4 * er) * smooth(0.30, 0.62, wob)
    col = mix(col, ramp(fine, (0, '#a89f8e'), (1, '#d9d0bd')), lime * 0.55)
    ember = smooth(0.66, 0.86, spectral(620, 1.7, 8, 400)) * smooth(0.38, 0.14, wob)
    alpha = np.clip(np.maximum(np.maximum(soot * 1.1, smooth(0.66, 0.52, wob)), np.maximum(rub * 1.4, lime * 0.75)), 0, 1) * smooth(1.0, 0.86, rad)
    _decal(out, 'cobble_crater_decal', 6.0, h, col, alpha, 0.88 + fine * 0.08 - stone * 0.08, 'Crater in a cobbled street, for a 6 m plane. Does not tile. Fades to nothing at the edge.', ember)


def cobble_scorch_decal(out):
    """Soot alone, flat, for a small fire or a blast above the road. The cobbles underneath show through."""
    t.small_tile(6.0)
    rad, ray = _burst(631, 110)
    n1, mid, fine = spectral(632, 2.3, 2, 200), spectral(633, 1.8, 20, 500), spectral(634, 1.0, 100, 1000)
    er, carve = erosion(n1, 5, 9, 0.36, 635)
    wob = rad + (n1 - 0.5) * 0.36
    soot = np.clip(smooth(0.66, 0.16, wob) + ray * (0.35 + 0.6 * n1), 0, 1)
    ash = smooth(0.60, 0.80, 0.6 * mid + 0.4 * er) * smooth(0.42, 0.10, wob)
    col = mix(ramp(fine, (0, '#070606'), (1, '#1d1916')), ramp(fine, (0, '#7c766d'), (1, '#bdb6a9')), ash * 0.6)
    alpha = np.clip(soot * (0.62 + 0.5 * mid) , 0, 0.96) * smooth(1.0, 0.8, rad)
    h = ((ash * 0.004 + fine * 0.001) * smooth(0.98, 0.7, rad)).astype(F)
    ember = smooth(0.70, 0.88, spectral(636, 1.6, 8, 400)) * smooth(0.36, 0.10, wob)
    _decal(out, 'cobble_scorch_decal', 6.0, h, col, alpha, 0.93 + fine * 0.05, 'Soot on cobbles, for a 6 m plane. Does not tile. Fades to nothing at the edge.', ember)


def wall_spall_decal(out):
    """A 1 m patch where the lime has burst off and shows raw adobe stone."""
    t.small_tile(1.0)
    x, y = xx * 2 - 1, yy * 2 - 1
    rad, ang = np.hypot(x, y), np.arctan2(y, x)
    n1, mid, fine = spectral(641, 2.0, 2, 80), spectral(642, 1.8, 10, 400), spectral(643, 1.0, 80, 1000)
    d, ids = worley(644, 70, 0.05)
    q = np.random.default_rng(15).random((70, 3)).astype(F)[ids]
    edge = rad + (n1 - 0.5) * 0.75 + (q[..., 0] - 0.5) * 0.22                 # breaks along flakes
    pit = smooth(0.60, 0.53, edge)
    deep = smooth(0.40, 0.05, edge)
    er, _ = erosion(n1, 5, 10, 0.4, 645)
    h = (-pit * 0.010 - deep * 0.018 + pit * ((x * (q[..., 1] - 0.5) + y * (q[..., 2] - 0.5)) * 0.03 + (er - 0.5) * 0.010 + mid * 0.004) + fine * 0.0006 * pit).astype(F)
    raw = ramp(np.clip(er * 0.5 + mid * 0.35 + q[..., 0] * 0.15, 0, 1), (0, '#8d7752'), (0.5, '#b99f72'), (1, '#d8c39a'))
    lip = smooth(0.66, 0.60, edge) - pit
    crack = np.exp(-((d[..., 1] - d[..., 0]) / 0.02) ** 2) * smooth(0.85, 0.6, edge)
    halo = smooth(0.92, 0.60, edge) * (1 - pit)
    col = mix(mix(hexc('#2b2621'), hexc('#efe8d8'), np.clip(lip * 1.5, 0, 1)), raw, pit)
    col = mix(col, hexc('#4c3f2c'), crack * 0.6)
    alpha = np.clip(np.maximum(np.maximum(pit, lip), np.maximum(crack * 0.8, halo * 0.28 * n1)), 0, 1) * smooth(1.0, 0.9, np.maximum(np.abs(x), np.abs(y)))
    _decal(out, 'wall_spall_decal', 1.0, h, col, alpha, 0.92 + fine * 0.05, 'Burst lime over raw adobe, for a 1 m plane. Does not tile.')


SETS = dict(adobe_block=adobe_block, cobble_wet=cobble_wet, capiz_shell=capiz_shell, clay_roof_tile=clay_roof_tile, lime_plaster=lime_plaster, dark_timber=dark_timber,
            rampart_grass=rampart_grass, leaf_cards=leaf_cards,
            cobble_crater_decal=cobble_crater_decal, cobble_scorch_decal=cobble_scorch_decal, wall_spall_decal=wall_spall_decal)

if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv) > 1 else 'textures'
    for s in sys.argv[2:] or SETS:
        t.small_tile(2.0)
        SETS[s](target)
