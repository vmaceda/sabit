"""SABIT marks: bullet holes for every surface, and blood.      python blender-kit/gore/marks.py <folder>      (numpy, scipy, Pillow)

Two 4 x 4 sheets of 384-pixel cells. marks.webp: colour, and how much of the wall it hides. For the holes the colour is a factor on the wall
behind (128 = leave as it is), with the shading of the relief baked in for light from above; for the blood it is the blood itself.
marks_relief.webp: surface direction in red and green, gloss in blue. Row 1 plaster and concrete, row 2 sheet metal, row 3 two of
wood, one of asphalt, one of glass, row 4 blood: spatter, splash, pool, drops.
"""
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

N = 384
Y, X = np.mgrid[0:N, 0:N]
X = (X + 0.5) / N * 2 - 1
Y = 1 - (Y + 0.5) / N * 2                 # up is up
R = np.hypot(X, Y)
A = np.arctan2(Y, X)


def noise(rng, *sizes):
    out = np.zeros((N, N))
    for k, s in enumerate(sizes):
        g = gaussian_filter(rng.standard_normal((N, N)), s, mode='wrap')
        out += g / g.std() * 0.6 ** k
    return out / sum(0.6 ** k for k in range(len(sizes)))


def around(rng, n, sharp=1.0):
    """A closed random line round the circle, -1..1 or so."""
    a = np.zeros_like(A)
    for k in range(1, n):
        a += rng.normal() * np.cos(k * A + rng.uniform(0, 6.28)) / k ** sharp
    return a / 1.6


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def relief(h, strength):
    gy, gx = np.gradient(h * N / 2)
    nx, ny = -gx * strength, gy * strength
    k = 1 / np.sqrt(nx ** 2 + ny ** 2 + 1)
    return nx * k, ny * k, k


def lit(h, strength):
    """Light from above and a little to the left, against the same light on the flat wall."""
    x, y, z = relief(h, strength)
    l = np.array([-0.35, 0.75, 0.62])
    l /= np.linalg.norm(l)
    return np.clip(0.35 + 0.65 * np.clip(x * l[0] + y * l[1] + z * l[2], 0, 1) / l[2], 0.12, 2)


def concrete(seed, dark=False):
    """Paint and plaster knocked off in flakes, a rough grey bowl, the hole itself, fine cracks, dust round it."""
    rng = np.random.default_rng(seed)
    w = around(rng, 14, 0.8)
    flat = np.round((A + rng.uniform(0, 6)) * 9 / 6.283)
    facet = np.interp(flat % 9, range(9), rng.uniform(-1, 1, 9))
    edge = 0.40 + 0.11 * w + 0.045 * facet
    inner = 0.20 + 0.05 * around(rng, 9)
    rough = noise(rng, 1.2, 3, 8)
    chip = 1 - step(edge - 0.012, edge + 0.012, R + rough * 0.012)
    bowl = 1 - step(inner * 0.5, inner * 1.5, R + rough * 0.03)
    hole = 1 - step(0.055, 0.085, R + rough * 0.008)
    h = -0.045 * chip - 0.10 * bowl - 0.10 * hole + 0.010 * rough * chip
    base = 0.86 if dark else 1.16                                  # raw cement under paint is paler than the street, the road's inside is not
    grit = 1 + 0.10 * rough + 0.10 * noise(rng, 0.7)
    col = np.where(chip > 0.01, base * grit, 1.0)
    crack = np.zeros_like(R)
    for _ in range(rng.integers(5, 8)):
        a = rng.uniform(0, 6.28)
        wob = noise(rng, 14) * 0.10
        d = np.abs(np.angle(np.exp(1j * (A - a - wob * R * 2)))) * R
        reach = rng.uniform(0.55, 0.92)
        crack = np.maximum(crack, (1 - step(0.003, 0.012, d)) * (1 - step(reach * 0.7, reach, R)) * step(0.2, 0.3, R))
    dust = np.exp(-((R - 0.3) / 0.24) ** 2) * (1 - chip) * (0.5 + 0.5 * step(-1, 1, noise(rng, 5, 14)))
    m = col * lit(h, 1.0)
    m = m * (1 - 0.9 * hole) * (1 - 0.35 * bowl * (R < inner))
    m = m * chip + (1 - chip) * (1 + (0.18 if not dark else -0.12) * dust)
    m *= 1 - 0.62 * crack * (1 - chip * 0.7)
    a = np.clip(np.maximum.reduce([chip, crack * 0.9, dust * 0.8]), 0, 1) * (1 - step(0.85, 0.99, R))
    tint = np.stack([m * 1.015, m, m * 0.98], -1)
    return tint, a, relief(h, 1.0), 0.05 * np.ones_like(R)


def metal(seed):
    """A clean dark hole with its lip pushed in, a ring of bare bright steel, paint cracked off in a star, a dent round it."""
    rng = np.random.default_rng(seed)
    w = around(rng, 10, 0.7)
    hole = 1 - step(0.150, 0.172, R * (1 + 0.05 * w))
    lip = np.exp(-((R - 0.195) / 0.028) ** 2)
    dent = -0.13 * np.exp(-(R / 0.42) ** 2)
    star = 0.34 + 0.09 * around(rng, 26, 0.35)
    n = noise(rng, 1, 2.5)
    bare = (1 - step(star - 0.012, star + 0.012, R + 0.010 * n)) * (1 - hole)
    h = dent + 0.030 * lip - 0.05 * hole
    brush = 1 + 0.10 * n + 0.09 * np.sin(A * 40 + 6 * noise(rng, 5)) * bare
    soot = np.exp(-(R / 0.36) ** 2)
    m = lit(h, 1.25)
    col = np.stack([m, m, m], -1)
    steel = np.stack([1.52 * brush, 1.55 * brush, 1.60 * brush], -1) * m[..., None]
    col = col * (1 - bare[..., None]) + steel * bare[..., None]
    col *= (1 - 0.35 * soot * (1 - bare))[..., None] * (1 - 0.96 * hole)[..., None]
    rust = step(0.2, 1.3, noise(rng, 3, 7)) * np.exp(-((R - star) / 0.05) ** 2) * 0.5
    col = col * (1 - rust[..., None]) + np.array([0.75, 0.42, 0.24]) * rust[..., None]
    a = np.clip(np.maximum(hole, np.maximum(bare, np.exp(-(R / 0.5) ** 4) * 0.85)), 0, 1) * (1 - step(0.7, 0.95, R))
    return col, a, relief(h, 1.25), 0.75 * bare + 0.2


def wood(seed):
    """The grain runs up. Fibres torn out above and below, pale splinters, a ragged dark hole."""
    rng = np.random.default_rng(seed)
    grain = gaussian_filter(rng.standard_normal((N, N)), (26, 1.1), mode='wrap')
    grain /= grain.std()
    comb = gaussian_filter(rng.standard_normal((1, N)), (0, 4), mode='wrap')
    comb = np.repeat(comb / comb.std(), N, 0)
    half = 0.36 + 0.17 * comb
    side = 0.15 + 0.02 * grain
    torn = (1 - step(side - 0.03, side + 0.02, np.abs(X))) * (1 - step(half - 0.05, half + 0.03, np.abs(Y + 0.03 * grain)))
    hole = 1 - step(0.075, 0.11, np.hypot(X * 1.15, Y * 0.72) + 0.012 * grain)
    h = -0.05 * torn - 0.10 * hole + 0.016 * grain * torn
    m = lit(h, 1.1)
    pale = np.stack([1.62 + 0.18 * grain, 1.38 + 0.16 * grain, 1.02 + 0.12 * grain], -1)
    col = np.where(torn[..., None] > 0.02, pale, 1.0) * m[..., None]
    split = np.zeros_like(R)
    for _ in range(4):
        x0 = rng.uniform(-0.12, 0.12)
        up = rng.choice([-1, 1])
        line = np.abs(X - x0 - 0.02 * np.sin(Y * 7 + rng.uniform(0, 6)))
        split = np.maximum(split, (1 - step(0.003, 0.011, line)) * step(0.1, 0.2, Y * up) * (1 - step(0.55, 0.9, Y * up)))
    col *= (1 - 0.72 * split)[..., None] * (1 - 0.93 * hole)[..., None]
    a = np.clip(np.maximum.reduce([torn, hole, split * 0.9]), 0, 1)
    return col, a, relief(h, 1.1), 0.05 * np.ones_like(R)


def glass(seed):
    """A small hole, a frosted ring, long cracks out of it and a few rings between them."""
    rng = np.random.default_rng(seed)
    hole = 1 - step(0.05, 0.065, R)
    frost = np.exp(-((R - 0.09) / 0.05) ** 2) * (0.7 + 0.3 * step(-1, 1, noise(rng, 1.2)))
    lines = np.zeros_like(R)
    rays = np.sort(rng.uniform(0, 6.283, 13))
    for a in rays:
        d = np.abs(np.angle(np.exp(1j * (A - a - 0.05 * np.sin(R * 9 + a * 5))))) * R
        lines = np.maximum(lines, (1 - step(0.002, 0.008, d)) * (1 - step(0.5, rng.uniform(0.6, 1.0), R)))
    for r0 in (0.22, 0.37, 0.58):
        wob = r0 * (1 + 0.10 * np.interp(A % 6.283, np.linspace(0, 6.283, 14), rng.uniform(-1, 1, 14)))
        on = np.interp(A % 6.283, np.linspace(0, 6.283, 14), rng.uniform(0, 1, 14)) > 0.38
        lines = np.maximum(lines, (1 - step(0.002, 0.008, np.abs(R - wob))) * on)
    v = np.clip(lines * 0.9 + frost, 0, 1)
    col = np.stack([1.75 * np.ones_like(R), 1.85 * np.ones_like(R), 1.85 * np.ones_like(R)], -1) * (1 - 0.95 * hole)[..., None]
    return col, np.clip(np.maximum(v, hole * 0.8), 0, 1) * (1 - step(0.9, 1, R)), relief(-0.02 * lines, 1), 0.9 * np.ones_like(R)


def blood(kind, seed):
    rng = np.random.default_rng(seed)
    f = np.zeros((N, N))                                          # thickness; where it passes one there is blood

    def drop(x, y, r, stretch=1.0, ang=0.0):
        c, s = np.cos(ang), np.sin(ang)
        u, v = (X - x) * c + (Y - y) * s, -(X - x) * s + (Y - y) * c
        f[:] += np.exp(-((u / (r * stretch)) ** 2 + (v / r) ** 2) * 1.2) * 1.8

    if kind == 'spatter':                                          # thrown at the wall: a dense heart, long drops flying out of it, runs
        for _ in range(26):
            a, d = rng.uniform(0, 6.28), abs(rng.normal(0, 0.15))
            drop(np.cos(a) * d, np.sin(a) * d + 0.12, rng.uniform(0.03, 0.085))
        for _ in range(230):
            a, d = rng.uniform(0, 6.28), 0.14 + rng.exponential(0.21)
            if d < 0.9:
                drop(np.cos(a) * d, np.sin(a) * d + 0.12, rng.uniform(0.004, 0.020) * (1.25 - d), rng.uniform(1.2, 3.8), a)
        for _ in range(7):
            x, y0, ln = rng.normal(0, 0.16), rng.uniform(-0.05, 0.12), rng.uniform(0.25, 0.78)
            wide = rng.uniform(0.010, 0.019)
            path = x + 0.012 * np.sin(Y * 9 + rng.uniform(0, 6))
            y1 = max(y0 - ln, -0.93)
            f += np.exp(-((X - path) / wide) ** 2) * step(y1 - 0.01, y1 + 0.02, Y) * (1 - step(y0, y0 + 0.05, Y)) * 1.6
            drop(x, y1 + 0.01, wide * 1.35, 1.5, 1.57)
    elif kind == 'splash':                                         # on the ground: ragged, with fingers all round
        for _ in range(34):
            a, d = rng.uniform(0, 6.28), abs(rng.normal(0, 0.20))
            drop(np.cos(a) * d, np.sin(a) * d, rng.uniform(0.04, 0.11), rng.uniform(1, 1.7), a)
        for _ in range(30):                                        # fingers, thinner outwards, each with a bead at its end
            a, d1 = rng.uniform(0, 6.28), rng.uniform(0.38, 0.80)
            wide = rng.uniform(0.012, 0.030)
            for d in np.linspace(0.15, d1, 12):
                drop(np.cos(a) * d, np.sin(a) * d, wide * (1.3 - d), 2.6, a)
            drop(np.cos(a) * d1, np.sin(a) * d1, wide * 1.1, 1.5, a)
        for _ in range(210):
            a, d = rng.uniform(0, 6.28), 0.30 + rng.exponential(0.20)
            if d < 0.93:
                drop(np.cos(a) * d, np.sin(a) * d, rng.uniform(0.005, 0.026) * (1.2 - d), rng.uniform(1.0, 3.2), a)
    elif kind == 'pool':                                           # spreads slowly: smooth thick edge
        w = around(rng, 8, 1.0)
        f += 3.0 * (1 - step(0.45, 0.86, R - 0.12 * w + 0.03 * noise(rng, 22)))
    else:                                                          # drops from a falling limb
        for _ in range(70):
            a, d = rng.uniform(0, 6.28), rng.uniform(0, 0.85) ** 1.0
            drop(np.cos(a) * d, np.sin(a) * d, 0.010 + 0.040 * rng.random() ** 3, rng.uniform(1, 1.4), a)
    edge = noise(rng, 1.5, 4) * 0.10
    cover = step(0.86, 1.02, f + edge)
    thick = np.clip((f - 0.9) / 1.6, 0, 1) ** 0.6
    skin = gaussian_filter(np.clip(f, 0, 1.6), 1.6)
    h = 0.03 * skin + 0.0012 * noise(rng, 5, 12) * cover
    thin, deep = np.array([0.46, 0.014, 0.010]), np.array([0.20, 0.004, 0.004])
    col = thin * (1 - thick[..., None]) + deep * thick[..., None]
    rim = cover * (1 - step(1.0, 1.35, f + edge))                  # dries darker at the edge
    col *= (1 - 0.35 * rim)[..., None]
    smear = 0.0
    if kind in ('spatter', 'splash'):                              # finest mist, too small to draw drop by drop
        smear = 0.28 * np.exp(-(np.hypot(X, Y - (0.12 if kind == 'spatter' else 0)) / 0.45) ** 2) * step(0.1, 1.6, noise(rng, 1.0, 3))
    a = np.clip(np.maximum(cover * (0.80 + 0.20 * thick), smear), 0, 1) * (1 - step(0.93, 1.0, np.maximum(np.abs(X), np.abs(Y))))
    return col * 2, a, relief(h, 1.6), 0.55 + 0.4 * thick


def main():
    out = sys.argv[1]
    cells = [concrete(1), concrete(2), concrete(7), concrete(11), metal(1), metal(2), metal(3), metal(4), wood(1), wood(5), concrete(23, True), glass(3),
             blood('spatter', 4), blood('splash', 5), blood('pool', 6), blood('drops', 7)]
    color, rel = np.zeros((N * 4, N * 4, 4), np.uint8), np.zeros((N * 4, N * 4, 3), np.uint8)
    for i, (c, a, (nx, ny, _), g) in enumerate(cells):
        y, x = i // 4 * N, i % 4 * N
        color[y:y + N, x:x + N, :3] = np.clip(c / 2, 0, 1) ** (1 / 2.2) * 255 + 0.5
        color[y:y + N, x:x + N, 3] = a * 255 + 0.5
        rel[y:y + N, x:x + N] = np.stack([nx * 127 + 128, ny * 127 + 128, np.clip(g, 0, 1) * 255], -1)
    Image.fromarray(color).save(f'{out}/marks.webp', quality=88, alpha_quality=90, method=6, exact=True)
    Image.fromarray(rel).save(f'{out}/marks_relief.webp', quality=82, method=6)
    # how it looks on a wall, for people
    wall = np.full((N * 4, N * 4, 3), 0.0)
    for i, tone in enumerate([(0.52, 0.47, 0.38), (0.10, 0.25, 0.30), (0.26, 0.15, 0.08), (0.42, 0.40, 0.37)]):
        wall[i * N:(i + 1) * N] = tone
    wall[2 * N:3 * N, 2 * N:3 * N] = 0.09
    a = color[..., 3:] / 255
    f = (color[..., :3] / 255.0) ** 2.2 * 2
    lin = wall * f
    lin[3 * N:] = f[3 * N:] / 2 * 0.75
    v = wall * (1 - a) + lin * a
    Image.fromarray((np.clip(v, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).save(f'{out}/marks_preview.png')


main()
