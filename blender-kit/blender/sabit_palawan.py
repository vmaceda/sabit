"""SABIT: Palawan Cove. Limestone cliffs over white sand, a lagoon under a stone arch, huts between the palms.

    python sabit_palawan.py --props all DIR
    python sabit_palawan.py --block NAME DIR

The plan (stages/palawan/blockout/modules.json) says where rocks, huts and palms stand; this file says what they look like.
"""
import math
import os
import sys

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import sabit_divisoria as sd  # noqa: E402
import sabit_intramuros as si  # noqa: E402
import sabit_wild as w  # noqa: E402
from sabit_wild import PLANK, NIPA, SAWALI, KARST, SAND, LEAF, HULL, METAL, PAINT, CLOTH, WATER, I3, BAMBOO, STEEL, lin, rnd, coarse, board, stick, cane  # noqa: E402

SACK = sd.SACK
LIMIT = 30000
TILE = {**w.tiles(KARST, SAND, NIPA, SAWALI, PLANK, HULL, LEAF), SACK: 0.6}
SMALL = (SAWALI, SACK)
MOST_SETS = 8
COBBLE = SAND
STREET = False
WALL_SETS = (KARST, KARST)
LEAN_FROM = 3
SHARE = (1.0, 0.36, 0.12)
BIG = 52000
SEA = -0.4
palawan_material = w.material


class PalawanModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return palawan_material(name)


# ------------------------------------------------------------------ sand and water
def sand(m, i, pools, rocks):
    """Coral sand, wind-rippled, a little higher against the rocks. At a pool it slopes under the water."""
    x0, x1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
    X = [x0 + 1e-6, x1 - 1e-6]
    slope = 1.5
    west = any(abs(p['x'] + p['w'] / 2 - x0) < 0.4 and abs(p['z'] - i['z']) < (p['d'] + i['d']) / 2 - 1 for p in pools)
    east = any(abs(p['x'] - p['w'] / 2 - x1) < 0.4 and abs(p['z'] - i['z']) < (p['d'] + i['d']) / 2 - 1 for p in pools)
    north = any(abs(p['z'] + p['d'] / 2 - z0) < 0.4 and abs(p['x'] - i['x']) < (p['w'] + i['w']) / 2 - 1 for p in pools)
    south = any(abs(p['z'] - p['d'] / 2 - z1) < 0.4 and abs(p['x'] - i['x']) < (p['w'] + i['w']) / 2 - 1 for p in pools)
    step = 0.95

    def cuts(a, b, lo, hi):
        q = list(np.linspace(a, b, max(2, round((b - a) / step) + 1)))
        return np.array(([a - slope, a - 0.6] if lo else []) + q + ([b + 0.6, b + slope] if hi else []))
    xs, zs = cuts(x0, x1, west, east), cuts(z0, z1, north, south)
    rim = lambda X, Z: np.maximum(np.maximum(np.where(west, x0 - X, -9), np.where(east, X - x1, -9)), np.maximum(np.where(north, z0 - Z, -9), np.where(south, Z - z1, -9)))
    half = m.reach

    def height(X, Z):
        n = 0.09 * (w.noise(X * 0.55 + 20, 1.0, Z * 0.55 + 20) - 0.5) + 0.05 * (w.noise(X * 1.7, 2.0, Z * 1.7) - 0.5)
        for b in rocks:
            d = np.maximum(np.maximum(np.abs(X - b['x']) - b['w'] / 2, np.abs(Z - b['z']) - b['d'] / 2), 0)
            n = np.maximum(n, 0.22 * np.exp(-(d / 0.7) ** 2) + n * 0.6)
        flat = np.clip(np.minimum(half[0] - np.abs(X), half[1] - np.abs(Z)) / 1.2, 0, 1)      # neighbours meet at 0
        r = rim(X, Z)
        return np.where(r > 0, -0.02 - 0.62 * np.clip(r / slope, 0, 1) ** 0.8, n * flat * np.clip(-r / 0.8, 0.0, 1) + 0.0)

    def tint(X, Z):
        n = w.noise(X * 0.3 + 7, 3.0, Z * 0.3 + 7)
        c = np.array((1.0, 0.955, 0.88)) * (0.80 + 0.22 * n)[..., None]
        shade = np.zeros_like(X)
        for b in rocks:
            d = np.maximum(np.maximum(np.abs(X - b['x']) - b['w'] / 2, np.abs(Z - b['z']) - b['d'] / 2), 0)
            shade = np.maximum(shade, np.exp(-(d / 0.8) ** 2))
        c = c * (1 - 0.35 * shade)[..., None]
        wet = np.clip((rim(X, Z) + 0.9) / 1.1, 0, 1)[..., None]
        return c * (1 - wet * np.array((0.42, 0.47, 0.52)))
    w.field(m, SAND, xs, zs, height, tint)


def pool(m, i, deep):
    """The lagoon: pale over the sand near the shore, blue where it is deep."""
    x0, x1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
    half = m.reach

    def tint(X, Z):
        d = np.full_like(X, 9.0)
        for edge, at in ((x0, X), (x1, X), (z0, Z), (z1, Z)):
            if abs(abs(edge) - half[0 if at is X else 1]) > 0.3:
                d = np.minimum(d, np.abs(at - edge))
        n = w.noise(X * 0.22 + 3, 5.0, Z * 0.22 + 3)
        t = np.clip(d / (4.5 if deep else 7.5) + (n - 0.5) * 0.7, 0, 1)[..., None]
        a, b, c = np.array((0.30, 0.47, 0.38)), np.array((0.035, 0.36, 0.345)), np.array((0.008, 0.145, 0.19))
        return np.where(t < 0.4, a + (b - a) * t / 0.4, b + (c - b) * (t - 0.4) / 0.6)
    w.sea(m, x0, x1, z0, z1, SEA, tint, (1.0, 2.0, 5.0)[coarse(m)])


def reef(m, i):
    """Coral heads and rubble just under and above the water. Scenery."""
    for q in range(16 if coarse(m) == 0 else 7):
        x, z = i['x'] + (rnd(q, 1) - 0.5) * (i['w'] - 2), i['z'] + (rnd(q, 2) - 0.5) * (i['d'] - 2)
        w.boulder(m, (x, SEA - 0.05, z), 0.18 + 0.3 * rnd(q, 3), q + 0.2, KARST, 0.5, (0.62, 0.56, 0.45), 1)


# ------------------------------------------------------------------ cliffs, huts, green
def rocks(m, items, half, seed, plan):
    thin = [i for i in items if min(i['w'], i['d']) < 1.2]
    mass = [i for i in items if min(i['w'], i['d']) >= 1.2]
    for q, i in enumerate(thin):
        w.cliff(m, [i], None, (0.34, 0.6, 1.0), 0.35, seed + q * 3.1, notch=0.12, rough=0.42)
    if not mass:
        return
    # one mass per group of touching rocks, so the grids stay small
    left, groups = list(mass), []
    while left:
        g = [left.pop()]
        grew = True
        while grew:
            grew = False
            for o in list(left):
                if any(abs(o['x'] - b['x']) < (o['w'] + b['w']) / 2 + 0.6 and abs(o['z'] - b['z']) < (o['d'] + b['d']) / 2 + 0.6 for b in g):
                    g.append(o)
                    left.remove(o)
                    grew = True
        groups.append(g)
    big = plan == 'landmark'
    for q, g in enumerate(groups):
        V, N = w.cliff(m, g, half, (0.78 if big else 0.7, 1.1, 1.9), 0.9 if big else 2.0, seed + q * 5.3, foot=-1.0 if plan in ('landmark', 'plaza') else -0.4)
        area = sum(b['w'] * b['d'] for b in g if b['y'] - b['h'] / 2 < 1)
        w.growth(m, V, N, seed + q, count=int(min(34, 6 + area / 6)))


def home(m, b, r, floor, boxes, seed, half):
    """A beach hut on short stilts: woven walls, nipa roof, a ladder at the door."""
    y0, y1 = floor['y'] + floor['h'] / 2, b['y'] + b['h'] / 2
    w.platform(m, floor, boxes, seed)
    kind = SAWALI if rnd(seed, 31) < 0.7 else NIPA
    tint = np.array((0.95, 0.9, 0.82)) * (0.9 + 0.2 * rnd(seed, 32))
    front, F = w.hut(m, b, y0, kind, y1, seed, half, boxes, tint)
    inset = (r['w'] - (b['w'] if abs(math.sin(r['yaw'])) < 0.5 else b['d'])) / 2
    w.gable(m, r['w'], r['d'], r['h'], (r['x'], r['y'] - r['h'] / 2, r['z']), r['yaw'], seed, NIPA, np.array((1.05, 0.97, 0.86)) * (0.85 + 0.3 * rnd(seed, 33)), end=kind, end_tint=tint * 0.8, wall=inset)
    if coarse(m) < 2:                                                       # ladder
        out = 0.5 if front % 2 == 0 else 0.5
        m.push(*F.at, F.yaw)
        for s in (-0.3, 0.3):
            stick(m, (s, 0.0, out + 0.55), (s, y0 + 0.05, out + 0.05), 0.035, sides=5, tint=(0.7, 0.64, 0.56))
        for q in range(3):
            t = (q + 0.6) / 3.3
            cane(m, (-0.36, t * y0, out + 0.55 - 0.5 * t), (0.36, t * y0, out + 0.55 - 0.5 * t), 0.024, plain=True)
        m.pop()


def litter(m, data, blocked):
    """Shells, driftwood, stones and fallen fronds, where nothing stands in the way."""
    if coarse(m):
        return
    hx, hz = data['size'][0] / 2 - 0.6, data['size'][1] / 2 - 0.6
    g = np.random.default_rng(sum(map(ord, data['name'])))
    free = lambda x, z, r: not any(abs(x - b['x']) < b['w'] / 2 + r and abs(z - b['z']) < b['d'] / 2 + r for b in blocked)
    for q in range(60 if data['cells'] == 1 else 90):
        x, z = g.uniform(-hx, hx), g.uniform(-hz, hz)
        if not free(x, z, 0.2):
            continue
        k = q % 6
        if k < 3:
            w.boulder(m, (x, 0.0, z), g.uniform(0.05, 0.17), q, KARST, 0.6, np.array((0.95, 0.93, 0.88)) * g.uniform(0.7, 1.1), 0)
        elif k == 3:
            L, a = g.uniform(0.5, 1.4), g.uniform(0, 3)
            stick(m, (x, 0.03, z), (x + math.cos(a) * L, 0.07, z + math.sin(a) * L), 0.035, 0.018, (1.1, 1.05, 0.98), 5)
        elif k == 4:                                                         # a fallen frond
            a, L = g.uniform(0, 6), 1.7
            d, s = np.array((math.cos(a), 0, math.sin(a))), np.array((-math.sin(a), 0, math.cos(a)))
            V, F = [], []
            for j in range(9):
                p = np.array((x, 0.05, z)) + d * L * j / 9
                for sg in (1, -1):
                    b = len(V)
                    V += [p, p + d * 0.05, p + s * sg * 0.42 * math.sin(0.4 + j * 0.3) + d * 0.3 + (0, 0.02, 0)]
                    F.append((b, b + 1, b + 2) if sg < 0 else (b + 1, b, b + 2))
            m.add(CLOTH, V, F, tint=(0.26, 0.18, 0.08))
        else:
            sd.ball(m, PAINT, 0.11, (x, 0.07, z), (0.20, 0.12, 0.055), sides=6, tall=1.15)
    for q in range(40):                                                      # low green at the foot of the rocks
        x, z = g.uniform(-hx, hx), g.uniform(-hz, hz)
        if free(x, z, 0.25) and not free(x, z, 0.95):
            m.leaves(x, 0.12, z, g.uniform(0.3, 0.6), 0.28, 10, np.array((0.62, 0.85, 0.42)) * g.uniform(0.7, 1.1), q, size=0.42)


# ------------------------------------------------------------------ props
def p_rock(m):
    w.boulder(m, (0, 0.5, 0), 0.98, 0.7, KARST, 0.72, (0.95, 0.94, 0.9), 2, 0.12)
    w.boulder(m, (0.62, 0.22, 0.42), 0.42, 2.7, KARST, 0.75, (0.9, 0.88, 0.84), 1)
    w.boulder(m, (-0.7, 0.16, -0.4), 0.34, 4.1, KARST, 0.75, (0.9, 0.88, 0.84), 1)


def p_driftwood_log(m):
    """A bleached trunk with the stubs of its roots."""
    tone = (1.25, 1.2, 1.12)
    pts = [(-1.36, 0.34, 0.0), (-0.7, 0.31, 0.05), (0.1, 0.29, -0.03), (0.9, 0.25, 0.04), (1.38, 0.22, 0.0)]
    R = (0.34, 0.31, 0.27, 0.22, 0.16)
    stick(m, pts[0], pts[-1], R[0], R[-1], tone, 13, bow=0.05)
    for q in range(6):
        a = q * 1.05
        stick(m, (-1.24, 0.34, 0), (-1.36, 0.36 + 0.44 * math.sin(a) * (1 if math.sin(a) > 0 else 0.6), 0.38 * math.cos(a)), 0.10, 0.035, tone, 6)
    stick(m, (0.2, 0.42, 0), (0.5, 0.86, 0.16), 0.08, 0.03, tone, 6)
    stick(m, (0.75, 0.38, 0), (1.0, 0.6, -0.3), 0.06, 0.02, tone, 6)


def p_beached_hull(m):
    """A small dugout pulled up on the sand, lying a little on its side."""
    a = 0.20
    R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.0]])
    w.hull(m, 3.55, 0.9, 0.6, (0.06, 0.05, 0), tint=lin('#8fb3b5') / 0.42, sheer=0.26, sharp=2.1, stripe=lin('#d8cfb8') / 0.5, seats=3, R=R)
    stick(m, (0.44, 0.0, 0.7), (0.4, 0.5, 0.7), 0.04, sides=6)
    m.tube(PAINT, [(0.1, 0.92, 1.72), (0.3, 0.4, 1.9), (0.5, 0.03, 1.5), (0.35, 0.03, 1.1), (0.52, 0.03, 0.9)], 0.016, 5, (0.32, 0.27, 0.17))


def p_sandbags(m):
    """Rice sacks filled with sand."""
    for row, (n, y) in enumerate(((4, 0.15), (4, 0.41), (3, 0.67), (3, 0.92))):
        for d in ((-0.21, 0.21) if row < 2 else (0.0,)):
            for k in range(n):
                x = np.clip((k - (n - 1) / 2) * 0.55 + (0.12 if row == 1 else 0), -0.83, 0.83)
                sd.pillow(m, 0.6, 0.29, 0.44, (x, y, d + 0.03 * math.sin(k * 3 + row)), 0.09 * math.sin(k * 5 + row * 2), np.array((1.0, 0.95, 0.84)) * (0.6 + 0.3 * rnd(k, row, d)))


def p_fish_crate(m):
    w.crate(m, 0.98, 0.42, 0.76, tint=(0.95, 0.86, 0.72), lid=False)
    m.box(PAINT, 0.9, 0.02, 0.68, (0, 0.40, 0), tint=(0.5, 0.56, 0.6))
    for i in range(12):
        R = w.turn_y(rnd(i, 3) * 6) @ np.array([[1, 0, 0], [0, 0.2, -0.98], [0, 0.98, 0.2]])
        w.fish(m, ((rnd(i, 1) - 0.5) * 0.5, 0.47 + 0.02 * (i % 3), (rnd(i, 2) - 0.5) * 0.3), R, 0.34, w.pick([(0.42, 0.46, 0.5), (0.38, 0.2, 0.15), (0.5, 0.5, 0.44)], i, 1))
    w.crate(m, 0.7, 0.3, 0.6, (-0.1, 0.48, 0.02), w.turn_y(0.15), (0.75, 0.82, 0.86))


def p_glass_floats(m):
    """Old glass floats in their nets."""
    for i, (x, z, r, y, hue) in enumerate(((-0.2, -0.16, 0.2, 0, '#2f7f73'), (0.22, -0.18, 0.19, 0, '#2c6f8f'), (0.0, 0.23, 0.2, 0, '#5a8f4f'), (0.02, -0.02, 0.17, 0.27, '#2f8f8a'), (-0.32, 0.22, 0.12, 0, '#9a7a3a'))):
        c = (x, r + y, z)
        sd.ball(m, si.DARK, r, c, lin(hue) * 1.1, sides=14)
        if not coarse(m):
            for q in range(5):
                a = q * math.pi / 5
                m.tube(PAINT, [(c[0] + math.cos(a) * math.sin(t) * r * 1.03, c[1] + math.cos(t) * r * 1.03, c[2] + math.sin(a) * math.sin(t) * r * 1.03) for t in np.linspace(0, 2 * math.pi, 11)], 0.007, 3, (0.30, 0.24, 0.14))
            m.tube(PAINT, [(c[0] + math.cos(a) * r * 1.03, c[1], c[2] + math.sin(a) * r * 1.03) for a in np.linspace(0, 2 * math.pi, 13)], 0.007, 3, (0.30, 0.24, 0.14))


def p_bamboo_rack(m):
    w.p_drying_rack(m, 2.0, 1.7, 0.6)


def p_net_pile(m):
    """A heap of folded net with its floats."""
    N, K = ((26, 9), (14, 5), (8, 3))[coarse(m)]
    V, C, F = [(0, 0.62, 0)], [(0.05, 0.17, 0.16)], []
    for j in range(1, K + 1):
        for i in range(N):
            a, t = i / N * 2 * math.pi, j / K
            fold = w.noise(math.cos(a) * 2.6 * t + 5, t * 1.4, math.sin(a) * 2.6 * t + 5) - 0.5
            r = t * (0.92 + 0.10 * math.sin(5 * a + 1))
            y = 0.62 * (1 - t ** 2.2) * (1 + 0.5 * fold) + 0.16 * fold * (j < K) + 0.03 * math.sin(i * 2.4 + j * 2)
            V.append((math.cos(a) * r * 0.78, max(0.0, y) if j < K else 0.0, math.sin(a) * r * 0.68))
            C.append(np.array((0.045, 0.16, 0.15)) * (0.55 + 1.3 * (fold + 0.4) + 0.3 * rnd(i, j)))
    F = [(0, 1 + (i + 1) % N, 1 + i) for i in range(N)] + [(1 + (j - 1) * N + i, 1 + (j - 1) * N + (i + 1) % N, 1 + j * N + (i + 1) % N, 1 + j * N + i) for j in range(1, K) for i in range(N)]
    m.add(CLOTH, V, F, tint=np.array(C), smooth=True)
    for q in range(6):
        a = q * 0.7
        m.tube(PAINT, [(math.cos(t + a) * (0.30 + 0.07 * q), 0.70 - 0.07 * q + 0.03 * math.sin(t * 5), math.sin(t + a) * (0.26 + 0.06 * q)) for t in np.linspace(0, 5.2, 14)], 0.013, 4, (0.05, 0.22, 0.2) if q % 2 else (0.32, 0.27, 0.16))
    for q in range(11):
        a = q * 2.4
        sd.ball(m, PAINT, 0.055, (0.62 * math.cos(a) * (0.5 + 0.04 * q), 0.58 - 0.035 * q, 0.55 * math.sin(a) * (0.5 + 0.04 * q)), (0.55, 0.22, 0.04), sides=6)


def p_shrub(m):
    m.leaves(0, 0.55, 0, 0.78, 0.55, 70, (0.72, 0.95, 0.5), 3, size=0.5)
    m.leaves(0.3, 0.3, 0.25, 0.5, 0.3, 24, (0.6, 0.8, 0.42), 5, size=0.42)


def p_bangka(m):
    """An outrigger boat with a canopy. The waterline is at 0.35."""
    w.hull(m, 7.8, 1.15, 0.78, tint=lin('#ece6d6') / 0.55, sheer=0.62, rise=0.4, sharp=2.0, stern=0.25, stripe=lin('#1f6f9f') / 0.33, seats=5)
    w.outriggers(m, 7.6, 4.1, 0.82, arms=4, drop=0.45, r=0.06, tint=np.array((0.6, 0.56, 0.44)))
    for x in (-0.52, 0.52):
        for z in (-1.7, 0.0, 1.5):
            cane(m, (x, 0.74, z), (x * 1.05, 1.52, z), 0.022)
    m.sheet(CLOTH, 1.4, 3.7, 5, 8, lambda s, t: np.array((0, 0.10 * math.sin(math.pi * s) - 0.03 * math.sin(math.pi * t * 3) ** 2, 3.7 * t - 1.85)) + (0, 3.7 * t, 0), (0, 1.5, -0.1), I3, lin('#3f86a0') * 0.9)
    w_engine(m, (0, 0.5, -2.6))
    for q, (x, z, hue) in enumerate(((0.16, 2.1, '#b8322a'), (-0.17, 2.0, '#2a5d8f'), (0.0, 2.45, '#b8322a'))):
        m.box(PAINT, 0.2, 0.34, 0.28, (x, 0.42, z), w.turn_y(q * 0.4), lin(hue), bevel=0.03)
    m.tube(PAINT, [(0.0, 1.35, 3.8), (0.1, 0.9, 3.2), (-0.1, 0.5, 2.9), (0.12, 0.45, 2.75)], 0.018, 5, (0.32, 0.27, 0.17))


def w_engine(m, at):
    x, y, z = at
    m.box(METAL, 0.34, 0.1, 0.5, (x, y + 0.05, z), tint=STEEL * 0.6, bevel=0.02)
    m.box(PAINT, 0.28, 0.28, 0.36, (x, y + 0.24, z), tint=lin('#2f6a45'), bevel=0.03)
    m.lathe(METAL, [(0.14, 0), (0.15, 0.03), (0.15, 0.06), (0.1, 0.08)], 14, (x + 0.14, y + 0.22, z), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]]), STEEL * 0.5)
    m.tube(METAL, [(x - 0.1, y + 0.36, z), (x - 0.1, y + 0.62, z), (x - 0.1, y + 0.66, z - 0.1)], 0.03, 7, STEEL * 0.4)
    m.tube(METAL, [(x, y + 0.1, z - 0.25), (x, y - 0.3, z - 1.35)], 0.022, 6, STEEL)


PROPS = {
    'rock': ('solid', p_rock),
    'driftwood_log': ('solid', p_driftwood_log),
    'beached_hull': ('solid', p_beached_hull),
    'sandbags': ('solid', p_sandbags),
    'fish_crate': ('breaks', p_fish_crate),
    'glass_floats': ('breaks', p_glass_floats),
    'bamboo_rack': ('breaks', p_bamboo_rack),
    'clay_jar': ('breaks', w.p_clay_jar),
    'net_pile': ('scenery', p_net_pile),
    'hanging_net': ('hangs', w.p_hanging_net),
    'shrub': ('plant', p_shrub),
    'bangka': ('explodes', p_bangka),
    'fuel_drums': ('explodes', w.p_fuel_drums),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    return w.stage_props(PROPS, PalawanModel, name, location, turn)


# ------------------------------------------------------------------ a whole block
def lights(data):
    warm = [1.0, 0.70, 0.38]
    spots = {'base': [(-4.5, 2.8, -4.2), (4.5, 2.8, -4.2)], 'dense-a': [(-1.6, 2.6, 0)], 'plaza': [(-3.4, 2.2, 1.3)], 'dense-b': [(0.0, 2.6, -1.4)]}
    return [dict(x=x, y=y, z=z, color=warm, power=30, reach=12) for x, y, z in spots.get(data['name'], [])]


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False):
    name = name or data.get('name', 'Block')
    plan = data.get('name', name)
    m = PalawanModel()
    half = (data['size'][0] / 2, data['size'][1] / 2)
    m.reach = half
    items = [i for i in data['items'] if i['w'] < 80]
    of = lambda *mats: [i for i in items if i['material'] in mats]
    seed = sum(map(ord, plan)) * 0.137 % 20
    pools = of('lagoon', 'reef_shallow')
    rock = of(KARST)
    feet = [i for i in rock if i['shape'] == 'box' and i['y'] - i['h'] / 2 < 0.5]
    for i in of(SAND):
        if i['y'] > -1:
            sand(m, i, pools, feet)
    for i in pools:
        pool(m, i, i['material'] == 'lagoon')
    for i in of('reef_shallow'):
        reef(m, i)
    if rock:
        rocks(m, rock, half, seed, plan)
    homes, roofs, floors = of('bamboo'), of('nipa'), [i for i in of('timber') if i['shape'] == 'box' and i['h'] < 0.19 and i['w'] < 13]
    near = lambda l, b: next((q for q in l if abs(q['x'] - b['x']) < 0.06 and abs(q['z'] - b['z']) < 0.06), None)
    for b in homes:
        home(m, b, near(roofs, b), near(floors, b), homes, round(rnd(b['x'], b['z'], 1.7), 4), half)
    for r in roofs:                                                          # an open shelter
        if not near(homes, r):
            w.gable(m, r['w'], r['d'], r['h'], (r['x'], r['y'] - r['h'] / 2, r['z']), r['yaw'], 0.4, NIPA, (1.0, 0.93, 0.83), end=SAWALI, wall=0.4)
    for i in of('timber'):
        x0, x1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
        s = round(rnd(i['x'], i['z'], 3), 3)
        if i['shape'] == 'cylinder':
            if i['h'] > 7 and plan not in ('high', 'landmark'):
                w.mast(m, i, plan)
            else:
                stick(m, (i['x'], i['y'] - i['h'] / 2, i['z']), (i['x'], i['y'] + i['h'] / 2, i['z']), i['w'], i['top'] or None, np.array((0.72, 0.66, 0.59)) * (0.85 + 0.25 * s), 7, seed=s)
        elif i['w'] > 25 and i['d'] > 1:
            w.high_walk(m, i, s)
        elif i['w'] > 25:                                                    # ropes for a rail
            y = i['y'] - i['h'] / 2
            for q in range(17):
                x = x0 + i['w'] * q / 16
                stick(m, (x, y - 0.1, i['z']), (x, y + i['h'] + 0.03, i['z']), 0.045, sides=5, tint=(0.66, 0.6, 0.53))
                if q < 16:
                    for up in (0.96, 0.5):
                        sd.rope(m, (x, y + up, i['z']), (x + i['w'] / 16, y + up, i['z']), 0.10, 4 if coarse(m) == 0 else 1, 0.022, (0.36, 0.30, 0.19))
        elif i['h'] < 0.19 and i['w'] > 9:                                   # the jetty
            w.deck(m, x0, x1, z0, z1, i['y'] + i['h'] / 2, s, 'z', tint=(1.0, 0.95, 0.88))
            for z in (z0 + 0.15, z1 - 0.15):
                board(m, i['w'], 0.16, 0.1, (i['x'], i['y'] - 0.13, z), tint=(0.55, 0.5, 0.44))
        elif i['w'] > 15:                                                    # plates and rafters of the shelter
            for z in (z0 + 0.3, i['z'], z1 - 0.3):
                stick(m, (x0 + 0.1, i['y'], z), (x1 - 0.1, i['y'], z), 0.09, sides=6, tint=(0.66, 0.6, 0.53))
            if coarse(m) < 2:
                for x in np.arange(x0 + 0.4, x1, 2.6):
                    stick(m, (x, i['y'] + 0.1, z0 + 0.1), (x, i['y'] + 0.1, z1 - 0.1), 0.06, sides=5, tint=(0.62, 0.56, 0.5))
    for i in of('bark'):
        x, z = [math.copysign(min(abs(i[k]), half[n] - 0.45), i[k]) for n, k in ((0, 'x'), (1, 'z'))]
        w.palm(m, x, z, i['h'], round(rnd(i['x'], i['z']), 3))
    for i in of('rope'):
        c, s = math.cos(i['rz']) * i['w'] / 2, math.sin(i['rz']) * i['w'] / 2
        sd.rope(m, (i['x'] - c, i['y'] - s, i['z']), (i['x'] + c, i['y'] + s, i['z']), 0.1, 10, 0.03, (0.36, 0.30, 0.19))
    if data['role'] != 'edge':
        litter(m, data, feet + homes + pools)
        for l in lights(data):
            w.lamp(m, l)
            if plan in ('dense-a', 'dense-b'):
                pass
    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = PalawanModel()
        for p in data.get('props', []) + [dict(v, id=v['kind']) for v in data.get('vehicles', [])]:
            if p['id'] in PROPS:
                q.push(p['x'], p['y'], p['z'], p['yaw'])
                PROPS[p['id']][1](q)
                q.pop()
        if q.parts:
            q.objects(f'{name} props', root)
    return root


def stopper(m, spans, h):
    """A slab of rock closes the way."""
    for n, (x0, x1) in enumerate(spans):
        V, N = w.cliff(m, [dict(shape='box', x=(x0 + x1) / 2, z=-15.5, y=h / 2, w=x1 - x0 + 0.4, h=h, d=1.0, yaw=0)], None, (0.45, 0.8, 1.4), 0.6, 3.7 + n + (x1 - x0), notch=0.15, rough=0.7)
        w.growth(m, V, N, n + 0.3, 5)


def horizon(m, k):
    """Open sea with limestone islands, sheer and green on top."""
    n = (96, 48, 24)[k]
    a = np.arange(n) / n * 2 * math.pi
    v, c = [], []
    R = (84, 100, 130, 190, 420, 1400, 3000)
    ramp = [(0.36, 0.45, 0.34), (0.05, 0.36, 0.33), (0.018, 0.21, 0.24), (0.010, 0.11, 0.16), (0.008, 0.07, 0.115), (0.008, 0.06, 0.10), (0.01, 0.07, 0.11)]
    for j, r in enumerate(R):
        for i in range(n):
            rr = r / max(abs(math.cos(a[i])), abs(math.sin(a[i]))) if j < 3 else r
            v.append((math.sin(a[i]) * rr, SEA - 0.1, math.cos(a[i]) * rr))
            c.append(np.array(ramp[j]) * (0.85 + 0.3 * rnd(i, j)))
    m.add(WATER, v, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(len(R) - 1) for i in range(n)], tint=np.array(c), normal=(0, 1, 0))
    g = np.random.default_rng(8)
    for q in range(26):
        b = q * 2.39996 + g.uniform(-0.2, 0.2)
        r = g.uniform(170, 420) if q % 2 else g.uniform(420, 1000)
        H, W = g.uniform(38, 85) * (1 + r / 900), g.uniform(24, 60) * (1 + r / 700)
        cx, cz = math.sin(b) * r, math.cos(b) * r
        s, rows = ((34, 11), (24, 8), (8, 4))[k]
        V, C, th = [], [], g.uniform(0, 6)
        far = min(1, r / 1300)
        for j in range(rows + 1):
            t = j / rows
            for i in range(s):
                u = i / s * 2 * math.pi
                lobe = 1 + 0.22 * math.sin(2 * u + th) + 0.14 * math.sin(3 * u + th * 2) + 0.07 * math.sin(7 * u + t * 2)
                rad = W * lobe * (1 - t ** 3.2) ** 0.75 * (0.9 + 0.12 * math.sin(t * 9 + i)) * (0.94 if j == 0 else 1) * (0.88 + 0.24 * rnd(i, j, q, 2))
                y = H * t * (0.72 + 0.28 * math.sin(u * 2 + th) * math.sin(u * 3 + th))
                V.append((cx + math.sin(u) * rad, SEA - 0.6 + y, cz + math.cos(u) * rad * 0.8))
                rockish = 0.5 + 0.5 * math.sin(i * 1.9 + j * 0.8 + th)
                stone, green = np.array((0.25, 0.25, 0.235)) * (0.35 + 0.75 * rockish) * (0.7 + 0.5 * rnd(i, q, 5)), np.array((0.030, 0.055, 0.018)) * (0.7 + 0.6 * rnd(i, j, q))
                f = min(1, max(0, t * 1.7 - 0.55 + 1.5 * (rnd(i, j, q) - 0.45))) if j else 0
                C.append((stone * (1 - f) + green * f) * (1 - far * 0.65) + np.array((0.17, 0.23, 0.27)) * far * 0.65)
        m.add(si.TOWER, V, [(j * s + i, j * s + (i + 1) % s, (j + 1) * s + (i + 1) % s, (j + 1) * s + i) for j in range(rows) for i in range(s)], tint=np.array(C), smooth=True)


MODEL = 'PalawanModel'
GROUND = SAND
SHEET = dict(
    title='PALAWAN', under='Two times of day in the cove: white midday, and sunset under the arch.',
    times=dict(midday='High sun on white sand and turquoise water', sunset='A low red sun, the cliffs in silhouette'),
    layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32), ('crossing-b', -16, 64)],
    views=dict(wide=((-46, -54, 34), (0, 6, 4), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), arch=((-14, -8, 1.8), (16, 1, 7.0), 22)),
    gain=dict(sunset=0.9), close_time='midday', close=[
        ('Rain-cut limestone and creepers', (-14.5, -2, 1.7), (-23, 3, 3.0), 30), ('The shore of the lagoon', (-10.5, -10, 1.7), (0, -3, 0.0), 28), ('A hut on stilts', (8, 24, 1.7), (12, 19, 2.0), 28)],
)

if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'palawan')
