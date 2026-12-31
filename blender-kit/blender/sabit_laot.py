"""SABIT: Laot, the village on stilts over the reef. Blocks, props, boats and the sea around them.

    python sabit_laot.py --props DIR       # a picture of every prop
    python sabit_laot.py --block NAME OUT  # a picture of one block

The plan (stages/laot/blockout/modules.json) says where decks, houses and posts stand; this file says what they look like.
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
from sabit_wild import PLANK, NIPA, COGON, SAWALI, BARNACLE, SAIL, YERO, METAL, PAINT, CLOTH, DARK, RUBBER, GLOW, WATER, HULL, I3, BAMBOO, STEEL, BLACK, lin, rnd, coarse, board, stick, cane  # noqa: E402

LIMIT = 28500
TILE = w.tiles(PLANK, NIPA, SAWALI, YERO, BARNACLE, HULL, SAIL)
SMALL = (SAWALI, BARNACLE, SAIL)
MOST_SETS = 8
COBBLE = WATER
STREET = False                          # nothing to walk on in front of the outer houses: the sea
WALL_SETS = (SAWALI, PLANK)
LEAN_FROM = 3
SHARE = (1.0, 0.34, 0.12)
BIG = 44000
SEA = -2.4
laot_material = w.material
HUES = ['#6fb0ab', '#d79a5b', '#8fb6d0', '#c8736a', '#a7b87c', '#d9c987']      # what is left of the paint on plank walls


class LaotModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return laot_material(name)


# ------------------------------------------------------------------ the village
def depth(x, z, half=None):
    """Sand and reef show through in patches; it is dark where the channel runs. half: a block, whose rim is the same
    everywhere so that any other block, however turned, and the open sea go on from it."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    n = w.noise(x * 0.085 + 40, 2.0, z * 0.085 + 40)
    t = np.clip((n - 0.32) / 0.36, 0, 1)
    in_ = np.zeros_like(t) if half is None else np.clip(np.minimum(half[0] - np.abs(x), half[1] - np.abs(z)) / 7.0, 0, 1)
    t = (0.32 + (t - 0.32) * in_ * in_ * (3 - 2 * in_))[..., None]
    return np.array((0.012, 0.075, 0.092)) * (1 - t) + np.array((0.045, 0.235, 0.215)) * t


def post(m, i, tint=(0.62, 0.58, 0.54)):
    """A pile of the village: bare wood that turns to weed and barnacles where the tide reaches."""
    x, z, r = i['x'], i['z'], i['w']
    top, k = i['y'] + i['h'] / 2, coarse(m)
    s = rnd(x, z)
    split = SEA + 0.95
    dx, dz = (rnd(x, z, 2) - 0.5) * 0.10, (rnd(x, z, 3) - 0.5) * 0.10
    if top > split + 0.2:
        stick(m, (x + dx * 0.3, split - 0.02, z + dz * 0.3), (x, top, z), r, r * 0.94, np.asarray(tint) * (0.8 + 0.35 * s), 6, caps=(False, top > 0.3), seed=s)
    sides = (6, 5, 4)[k]
    ring = [(r * 1.2, SEA - 0.1), (r * 1.2, SEA + 0.3), (r * 1.06, SEA + 0.6), (r * 1.0, split)] if k == 0 else [(r * 1.12, SEA - 0.1), (r, split)]
    v, uv = [], []
    for q, y in ring:
        for a in range(sides + 1):
            t = a / sides * 2 * math.pi
            v.append((x + dx + math.sin(t) * q, y, z + dz + math.cos(t) * q))
            uv.append((a / sides + s, (y - SEA + 0.3) / 1.28))
    n = sides + 1
    m.add(BARNACLE, v, [(j * n + a, j * n + a + 1, (j + 1) * n + a + 1, (j + 1) * n + a) for j in range(len(ring) - 1) for a in range(sides)], tint=(0.9, 0.9, 0.88), uv=uv, smooth=True)


def house(m, b, r, boxes, seed, limit):
    """One home: its walls differ, its roof is nipa or tin, and somebody lives in it."""
    k = coarse(m)
    q = rnd(seed, 21)
    kind = NIPA if q < 0.34 else SAWALI if q < 0.68 else PLANK
    tint = {NIPA: np.array((0.92, 0.86, 0.76)), SAWALI: np.array((0.92, 0.88, 0.8)), PLANK: np.array((0.9, 0.86, 0.8))}[kind]
    if kind == PLANK and rnd(seed, 22) < 0.7:
        tint = (lin(w.pick(HUES, seed, 23)) * 0.62 + 0.13) / 0.36
    y0, y1 = b['y'] - b['h'] / 2, b['y'] + b['h'] / 2
    front, F = w.hut(m, b, y0, kind, y1, seed, limit, boxes, tint)
    if r:
        at = (r['x'], r['y'] - r['h'] / 2, r['z'])
        end = {NIPA: SAWALI, SAWALI: SAWALI, PLANK: PLANK}[kind]
        inset = (r['w'] - (b['w'] if abs(math.sin(r['yaw'])) < 0.5 else b['d'])) / 2
        if rnd(seed, 24) < 0.27:
            w.tin_roof(m, r['w'], r['d'], r['h'] * 0.8, at, r['yaw'], seed, end=end, end_tint=tint * 0.8, wall=inset)
        else:
            w.gable(m, r['w'], r['d'], r['h'], at, r['yaw'], seed, NIPA, np.array((1.0, 0.95, 0.87)) * (0.85 + 0.3 * rnd(seed, 25)), end=end, end_tint=tint * 0.8, wall=inset)
        if k == 0:                                                         # things under the eaves
            m.push(*F.at, F.yaw)
            x = F.w / 2 - 0.5
            if rnd(seed, 26) < 0.5:
                for n in range(5):
                    w.fish(m, (x - n * 0.16, y1 - 0.18, 0.12), w.turn_y((rnd(seed, n) - 0.5)), 0.24 + 0.08 * rnd(n, seed), np.array((0.42, 0.36, 0.27)))
                cane(m, (x - 0.8, y1 - 0.16, 0.12), (x + 0.15, y1 - 0.16, 0.12), 0.014, sides=4, plain=True)
            else:
                for n in range(3):
                    sd.ball(m, PAINT, 0.10, (x - n * 0.17, y1 - 0.45 - 0.16 * (n % 2), 0.12), [(0.55, 0.20, 0.03), (0.05, 0.16, 0.30), (0.5, 0.5, 0.45)][n], sides=8)
                    m.tube(PAINT, [(x - n * 0.17, y1 - 0.08, 0.08), (x - n * 0.17, y1 - 0.37 - 0.16 * (n % 2), 0.12)], 0.006, 3, (0.1, 0.09, 0.07))
            m.pop()


def market(m, items):
    """The market hall: two floors open to the sea under one great nipa roof."""
    k = coarse(m)
    roof = next(i for i in items if i['material'] == 'nipa_roof')
    y = roof['y'] - roof['h'] / 2
    w.gable(m, roof['w'], roof['d'], roof['h'], (roof['x'], y, roof['z']), roof['yaw'], 0.37, NIPA, (0.95, 0.9, 0.82), thick=0.26, end=SAWALI, wall=0.7)
    x0, x1 = roof['x'] - roof['w'] / 2 + 0.6, roof['x'] + roof['w'] / 2 - 0.6
    for z in (-8.6, -4, 4, 8.6):                                          # plates on the posts, ties across
        stick(m, (x0, y - 0.08 + (0.0 if abs(z) > 5 else 0.02), z), (x1, y - 0.08, z), 0.13, tint=(0.62, 0.56, 0.5), sides=6)
    xs = sorted({i['x'] for i in items if i['material'] == 'timber' and i['shape'] == 'cylinder'})
    if k < 2:
        for x in xs:
            stick(m, (x, y + 0.08, -8.8), (x, y + 0.08, 8.8), 0.11, tint=(0.6, 0.54, 0.48), sides=6)
            stick(m, (x, y + 0.1, 0), (x, y + roof['h'] - 0.15, 0), 0.09, tint=(0.55, 0.5, 0.44), sides=5)
            for s in (1, -1):
                stick(m, (x, y + 0.12, s * 8.6), (x, y + roof['h'] - 0.2, 0), 0.08, tint=(0.55, 0.5, 0.44), sides=5)
                for z in (4, 8.6):
                    stick(m, (x, y - 1.2, s * z), (x, y - 0.05, s * z - s * 1.0), 0.055, tint=(0.55, 0.5, 0.44), sides=5)
    # stalls below the galleries, goods on them
    if k == 2:
        return
    g = np.random.default_rng(5)
    for n, (x, z) in enumerate([(-7.2, -7.4), (2.4, -7.6), (7.2, -7.6), (16.6, -7.6), (21.1, -7.4), (-7.2, 7.6), (-2.4, 7.6), (7.2, 7.6), (21.1, 7.6), (25.5, 7.6)]):
        wide = 2.6
        m.push(x, 0, z, 0 if z < 0 else math.pi)
        for a in (-1, 1):
            for c in (-0.35, 0.35):
                stick(m, (a * (wide / 2 - 0.08), 0, c), (a * (wide / 2 - 0.08), 0.76, c), 0.035, tint=(0.7, 0.64, 0.56), sides=5)
        w.deck(m, -wide / 2, wide / 2, -0.45, 0.45, 0.82, 0.3 + n, 'x', 0.15, (0.95, 0.88, 0.78), 0.03)
        kind = n % 4
        for q in range(5 if k == 0 else 3):
            a = -wide / 2 + 0.32 + q * 0.49
            if kind == 0:
                w.basket(m, 0.21, 0.14, (a, 0.82, 0.05), full=w.pick([(0.34, 0.36, 0.38), (0.30, 0.17, 0.12), (0.4, 0.4, 0.36)], n, q), sides=9)
            elif kind == 1:
                w.basket(m, 0.21, 0.2, (a, 0.82, 0.0), full=w.pick([(0.42, 0.27, 0.04), (0.14, 0.22, 0.04), (0.36, 0.06, 0.03), (0.22, 0.10, 0.05)], n, q), sides=9)
            elif kind == 2:
                m.push(a, 0.82, 0, g.uniform(-0.3, 0.3))
                m.box(CLOTH, 0.4, 0.05 + 0.18 * g.random(), 0.55, (0, 0.09, 0), tint=lin(w.pick(['#b0483a', '#2f6d85', '#c99a36', '#4d7a55', '#7a4a78'], n, q)) * 0.8, bevel=0.02)
                m.pop()
            else:
                w.jar(m, 0.34, 0.14, w.pick([(0.24, 0.105, 0.06), (0.10, 0.075, 0.05)], n, q), (a, 0.82, 0.0))
        if n % 2 == 0:                                                    # a cloth against the sun
            hue = lin(w.pick(['#b5523f', '#3b7d92', '#c9a24a', '#5c8a62'], n, 3)) * 0.8
            m.sheet(CLOTH, wide + 0.3, 1.5, 6 if k == 0 else 2, 3 if k == 0 else 1, lambda s, t: np.array((0, -0.12 * math.sin(math.pi * s) * math.sin(math.pi * t), 1.5 * t - 0.75)) + (0, 1.5 * t * 0.86, 0), (0, 2.42, 0), I3, hue)
            for a in (-1, 1):
                for c, h in ((-0.75, 2.42), (0.75, 2.22)):
                    cane(m, (a * (wide / 2 + 0.1), 0, c), (a * (wide / 2 + 0.1), h + 0.08, c), 0.028, sides=5, plain=True)
        m.pop()


def reef(m, i):
    """Coral heads that break the surface along the edge."""
    k = coarse(m)
    if i['y'] + i['h'] / 2 < SEA - 0.1:
        top = SEA + 0.12
    else:
        top = i['y'] + i['h'] / 2
    n = (9, 4, 2)[k]
    for q in range(n):
        a = q * 2.4 + i['x']
        r = i['w'] * (0.75 * math.sqrt(q / n))
        w.boulder(m, (i['x'] + math.sin(a) * r, SEA - 0.05, i['z'] + math.cos(a) * r), i['w'] * (0.42 - 0.02 * q), rnd(q, i['x']), BARNACLE, 0.6, (0.75, 0.72, 0.66), 1)


# ------------------------------------------------------------------ props
def p_water_tank(m):
    """A blue plastic tank on a low timber stand."""
    for x in (-0.55, 0.55):
        for z in (-0.55, 0.55):
            stick(m, (x, 0, z), (x, 0.24, z), 0.06, sides=6, tint=(0.7, 0.64, 0.57))
    w.deck(m, -0.7, 0.7, -0.7, 0.7, 0.3, 0.2, 'x', 0.17, (0.8, 0.75, 0.68), 0.05)
    prof = [(0.60, 0.3), (0.62, 0.34), (0.62, 0.50), (0.60, 0.53), (0.60, 0.58), (0.62, 0.61), (0.62, 0.82), (0.60, 0.85), (0.60, 0.90), (0.62, 0.93), (0.62, 1.14), (0.60, 1.17), (0.60, 1.22), (0.62, 1.25), (0.60, 1.32), (0.42, 1.46), (0.25, 1.51), (0.25, 1.56), (0.28, 1.57), (0.28, 1.6), (0.0, 1.61)]
    m.lathe(PAINT, prof, 28, tint=lin('#2a6fa0') * 0.85, caps=(False, False))
    m.tube(PAINT, [(0.6, 0.42, 0.1), (0.68, 0.42, 0.1), (0.68, 0.36, 0.1)], 0.022, 6, (0.5, 0.5, 0.5))
    m.tube(PAINT, [(0, 1.5, -0.4), (0, 1.58, -0.62), (0, 1.2, -0.66), (0, 0.05, -0.66)], 0.018, 6, (0.62, 0.62, 0.58))


def p_crate_stack(m):
    """Fish crates, stacked by hand."""
    w.crate(m, 0.68, 0.5, 1.12, (-0.35, 0, 0), w.turn_y(0.03), (0.92, 0.84, 0.72))
    w.crate(m, 0.66, 0.5, 1.1, (0.35, 0, 0.02), w.turn_y(-0.04), (0.8, 0.76, 0.7))
    w.crate(m, 0.7, 0.48, 1.05, (-0.28, 0.52, 0.01), w.turn_y(-0.07), (0.78, 0.86, 0.9))
    w.crate(m, 0.62, 0.42, 0.9, (0.4, 0.52, -0.05), w.turn_y(0.11), (0.95, 0.84, 0.7))
    w.crate(m, 0.64, 0.42, 0.95, (-0.18, 1.02, 0.02), w.turn_y(0.2), (0.9, 0.84, 0.76))
    net = [(0.05 * math.sin(q), 0.0, 0.0) for q in range(3)]
    m.tube(PAINT, [(0.12, 0.96, 0.5), (0.5, 0.95, 0.42), (0.62, 0.99, 0.0), (0.4, 0.96, -0.35), (0.2, 1.0, 0.0), (0.45, 1.0, 0.2)], 0.018, 5, (0.05, 0.2, 0.33))


def p_boat_hull_upturned(m):
    """A small boat keel up on two trestles, its paint worn through."""
    c, s = -1.0, 0.0
    R = np.array([[c, 0, 0], [0, c, 0], [0, 0, 1.0]])
    for z in (-1.0, 1.0):
        board(m, 1.0, 0.09, 0.1, (0, 0.3, z), tint=(0.7, 0.64, 0.56))
        for x in (-0.42, 0.42):
            stick(m, (x * 1.15, 0, z), (x, 0.28, z), 0.035, sides=5)
    w.hull(m, 3.35, 1.02, 0.45, (0, 0.80, 0), tint=lin('#d9d2c0') / 0.55, sheer=0.12, sharp=2.0, stripe=lin('#2f7f9a') / 0.4, R=R, keel=0, seats=2)
    board(m, 0.05, 0.07, 2.6, (0, 0.83, 0), tint=(0.6, 0.54, 0.47))


def p_plank_stack(m):
    """Sawn boards for the next deck."""
    for x in (-0.9, 0.0, 0.9):
        board(m, 0.1, 0.1, 0.98, (x, 0.05, 0), tint=(0.7, 0.64, 0.57))
    y = 0.1
    for q in range(9):
        n, t = 4, 0.085
        for i in range(n):
            if q == 8 and i > 1:
                continue
            L = 2.35 + 0.22 * rnd(q, i)
            board(m, L, t - 0.008, 0.215, ((rnd(q, i, 3) - 0.5) * 0.10, y + t / 2, -0.36 + i * 0.24 + 0.02 * (rnd(i, q) - 0.5)), w.turn_y((rnd(q, i, 5) - 0.5) * 0.02), np.array((1.15, 1.02, 0.86)) * (0.8 + 0.3 * rnd(i, q, 2)))
        y += t
        if q in (2, 5):
            for x in (-0.8, 0.8):
                board(m, 0.06, 0.03, 0.95, (x, y + 0.015, 0), tint=(0.8, 0.72, 0.62))
            y += 0.03


def p_fish_basket(m):
    w.basket(m, 0.38, 0.5, full=(0.34, 0.36, 0.38), sides=22)
    for i in range(9 if not coarse(m) else 4):
        a = i * 2.4
        r = 0.28 * math.sqrt((i + 0.5) / 9)
        c, s = math.cos(a * 1.7), math.sin(a * 1.7)
        R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]) @ np.array([[1, 0, 0], [0, 0.35, -0.94], [0, 0.94, 0.35]])
        w.fish(m, (math.sin(a) * r, 0.66 - 0.35 * r, math.cos(a) * r), R, 0.32, w.pick([(0.42, 0.46, 0.5), (0.34, 0.22, 0.17), (0.5, 0.5, 0.44)], i, 1))
    for s in (1, -1):
        m.tube(PAINT, [(0.12, 0.48, s * 0.36), (0.1, 0.6, s * 0.4), (-0.1, 0.6, s * 0.4), (-0.12, 0.48, s * 0.36)], 0.014, 5, BAMBOO * 0.7)


def p_bamboo_screen(m):
    """1.8 m square: split bamboo woven over a frame, on feet."""
    t = TILE[SAWALI]
    for s in (1, -1):
        v = [(-0.86, 0.14, 0.012 * s), (0.86, 0.14, 0.012 * s), (0.86, 1.74, 0.012 * s), (-0.86, 1.74, 0.012 * s)]
        m.add(SAWALI, v, [(0, 1, 2, 3)[::s]], tint=(0.95, 0.9, 0.8), uv=[(p[0] / t, p[1] / t) for p in v])
    for x in (-0.86, 0, 0.86):
        cane(m, (x, 0, 0.02), (x, 1.8, 0.02), 0.026)
    for y in (0.14, 0.95, 1.74):
        cane(m, (-0.9, y, 0), (0.9, y, 0), 0.022)
    for x in (-0.7, 0.7):
        cane(m, (x, 0.5, 0), (x, 0.0, 0.07), 0.018)


def p_hanging_fish(m):
    """2.4 m of split fish on a cane, from the top (0.8) down."""
    cane(m, (-1.2, 0.76, 0), (1.2, 0.76, 0), 0.022)
    for x in (-1.0, 1.0):
        m.tube(PAINT, [(x, 0.76, 0), (x, 0.8, 0)], 0.008, 4, (0.1, 0.09, 0.07))
    n = 14 if not coarse(m) else 7
    for i in range(n):
        x = -1.08 + 2.16 * i / (n - 1)
        w.fish(m, (x, 0.75, 0), w.turn_y((rnd(i, 5) - 0.5) * 1.8), 0.34 + 0.3 * rnd(i, 3), np.array((0.44, 0.38, 0.29)) * (0.7 + 0.5 * rnd(i, 4)))


def p_seaweed_line(m):
    """4 m of seaweed drying on a rope."""
    f = sd.rope(m, (-2, 0.58, 0), (2, 0.58, 0), 0.05, 8, 0.012, (0.16, 0.13, 0.08))
    n = (46, 18, 8)[coarse(m)]
    V, F, C = [], [], []
    for i in range(n):
        t = 0.02 + 0.96 * i / (n - 1)
        p = f(t)
        a, h, wd = rnd(i, 2) * 3, 0.24 + 0.26 * rnd(i, 7), (0.05, 0.12, 0.25)[coarse(m)]
        d = np.array((math.cos(a), 0, math.sin(a))) * wd
        hue = np.array(w.pick([(0.13, 0.16, 0.035), (0.20, 0.09, 0.05), (0.09, 0.13, 0.03), (0.24, 0.20, 0.07)], i, 9))
        b = len(V)
        for q in range(4):
            o = np.array((0.03 * math.sin(q * 2 + i), -h * q / 3, 0.04 * math.sin(q * 1.6 + i * 2)))
            s = (1.0, 1.3, 1.0, 0.25)[q]
            V += [p + o - d * s, p + o + d * s]
            C += [hue * (0.6 + 0.25 * q)] * 2
        F += [(b + 2 * q, b + 2 * q + 2, b + 2 * q + 3, b + 2 * q + 1) for q in range(3)]
    m.add(CLOTH, V, F, tint=np.array(C))


def engine(m, at, prop=1.4):
    """A small petrol engine with its long shaft, the way these boats carry it."""
    x, y, z = at
    m.push(x, y, z)
    m.box(METAL, 0.30, 0.10, 0.36, (0, 0.05, 0), tint=STEEL * 0.6, bevel=0.02)
    m.box(PAINT, 0.24, 0.22, 0.26, (0, 0.2, 0.02), tint=lin('#a8281f'), bevel=0.03)
    m.box(PAINT, 0.28, 0.13, 0.2, (0, 0.38, 0.0), tint=lin('#d8d3c6'), bevel=0.04)
    m.lathe(METAL, [(0.10, 0), (0.115, 0.02), (0.115, 0.05), (0.08, 0.07)], 14, (0.12, 0.2, 0.02), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]]), STEEL * 0.5)
    m.tube(METAL, [(-0.12, 0.24, 0.1), (-0.2, 0.3, 0.12), (-0.2, 0.42, 0.08)], 0.028, 7, STEEL * 0.4)
    m.tube(METAL, [(0, 0.15, -0.12), (0, 0.02, -0.12 - prop * 0.5), (0, -0.28, -0.12 - prop)], 0.022, 7, STEEL)
    for q in range(3):
        a = q * 2.09
        m.add(METAL, [(0, -0.28, -0.12 - prop), (0.09 * math.sin(a), -0.28 + 0.09 * math.cos(a), -0.14 - prop), (0.09 * math.sin(a + 0.6), -0.28 + 0.09 * math.cos(a + 0.6), -0.1 - prop)], [(0, 1, 2), (2, 1, 0)], tint=(0.4, 0.3, 0.12))
    m.pop()


def p_motorboat(m):
    """A narrow plank boat with an engine amidships, an awning and fuel cans. The waterline is at 0.28."""
    f = w.hull(m, 5.9, 1.36, 0.62, tint=lin('#e6dcc4') / 0.55, sheer=0.42, sharp=2.1, stern=0.45, stripe=lin('#1f7f8c') / 0.36, seats=4)
    engine(m, (0, 0.42, -1.75), 1.25)
    for x in (-0.6, 0.6):
        for z in (-0.9, 0.9):
            cane(m, (x, 0.55, z), (x * 0.98, 1.36, z), 0.02)
    m.sheet(CLOTH, 1.35, 2.0, 5, 6, lambda s, t: np.array((0, 0.10 * math.sin(math.pi * s) - 0.03 * math.sin(math.pi * t * 2) ** 2, 2.0 * t - 1.0)) + (0, 2.0 * t, 0), (0, 1.33, 0), I3, lin('#c8773a') * 0.8)
    for q, (x, z, hue) in enumerate(((0.2, 1.5, '#b8322a'), (-0.22, 1.45, '#2a5d8f'))):
        m.box(PAINT, 0.2, 0.34, 0.3, (x, 0.42, z), w.turn_y(q * 0.3), lin(hue), bevel=0.03)
        m.lathe(PAINT, [(0.03, 0), (0.03, 0.05)], 8, (x, 0.59, z + 0.08), tint=(0.03, 0.03, 0.03))
    w.basket(m, 0.24, 0.26, (0, 0.25, 0.45), full=(0.32, 0.34, 0.36), sides=12)
    m.tube(PAINT, [(0.1, 0.95, 2.6), (0.15, 0.6, 2.2), (-0.1, 0.32, 2.0), (0.12, 0.3, 1.9), (0.05, 0.33, 2.15)], 0.018, 5, (0.32, 0.27, 0.17))


def p_vinta(m):
    """An outrigger sailing boat: dugout hull with raised planks, tripod mast, a square sail with stripes of our own order."""
    w.hull(m, 7.3, 0.94, 0.60, tint=lin('#9a5a34') / 0.33, sheer=0.62, rise=0.5, sharp=2.0, stripe=lin('#e2b23c') / 0.42, seats=4)
    w.outriggers(m, 7.0, 4.5, 0.66, arms=3, drop=0.42)
    for z in (-1.0, 1.05):                                                  # a slatted platform over the hull
        w.deck(m, -0.75, 0.75, z - 0.4, z + 0.4, 0.74, 0.5 + z, 'x', 0.13, (1.0, 0.88, 0.7), 0.03)
    top = np.array((0, 5.35, 0.55))
    for p in ((0.36, 0.7, 0.9), (-0.36, 0.7, 0.9), (0, 0.72, -0.2)):
        cane(m, p, top, 0.034)
    # sail: a leaning rectangle between two bamboo spars
    a, b, c, d = np.array((-1.55, 1.45, 0.75)), np.array((1.65, 1.15, 0.75)), np.array((1.95, 5.2, 0.62)), np.array((-1.35, 5.92, 0.62))
    n, k = ((12, 10), (6, 4), (3, 2))[coarse(m)]
    V, U = [], []
    for j in range(k + 1):
        for i in range(n + 1):
            s, t = i / n, j / k
            p = (a * (1 - s) + b * s) * (1 - t) + (d * (1 - s) + c * s) * t
            belly = 0.42 * math.sin(math.pi * s) ** 0.8 * math.sin(math.pi * min(1, 0.12 + t * 0.85))
            V.append(p + (0, 0, belly))
            U.append((s, t))
    F = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(k) for i in range(n)]
    m.add(SAIL, V, F, tint=(1, 1, 1), uv=U, smooth=True)
    m.add(SAIL, [p - np.array((0, 0, 0.012)) for p in V], [f[::-1] for f in F], tint=(0.8, 0.8, 0.8), uv=U, smooth=True)
    cane(m, a + (-0.12, 0.02, -0.04), b + (0.12, -0.02, -0.04), 0.034)
    cane(m, d + (-0.12, 0.03, -0.04), c + (0.12, -0.03, -0.04), 0.034)
    sd.rope(m, tuple(top), tuple(d * 0.45 + c * 0.55 + (0, 0, -0.04)), 0.0, 2, 0.01, (0.2, 0.16, 0.1))
    sd.rope(m, tuple(b), (0.3, 0.85, -2.4), 0.2, 5, 0.01, (0.2, 0.16, 0.1))
    sd.rope(m, tuple(a), (-0.3, 0.85, -2.2), 0.2, 5, 0.01, (0.2, 0.16, 0.1))
    for s, z in ((0.2, -1.9), (-0.15, -1.6)):
        stick(m, (s, 0.42, z), (s * 2.2, 0.8, z + 2.0), 0.02, sides=5, tint=(1, 0.9, 0.75))
    for x, z, hue in ((0.1, -2.3, '#b8322a'), (-0.14, -2.05, '#2a5d8f')):
        m.box(PAINT, 0.18, 0.32, 0.26, (x, 0.38, z), tint=lin(hue), bevel=0.03)
    w.basket(m, 0.24, 0.24, (0, 0.76, 1.05), full=(0.32, 0.34, 0.36), sides=12)


PROPS = {
    'water_tank': ('solid', p_water_tank),
    'crate_stack': ('solid', p_crate_stack),
    'boat_hull_upturned': ('solid', p_boat_hull_upturned),
    'plank_stack': ('solid', p_plank_stack),
    'fish_basket': ('breaks', p_fish_basket),
    'clay_jar': ('breaks', w.p_clay_jar),
    'drying_rack': ('breaks', w.p_drying_rack),
    'bamboo_screen': ('breaks', p_bamboo_screen),
    'hanging_fish': ('hangs', p_hanging_fish),
    'hanging_net': ('hangs', w.p_hanging_net),
    'seaweed_line': ('hangs', p_seaweed_line),
    'motorboat': ('explodes', p_motorboat),
    'vinta': ('explodes', p_vinta),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    return w.stage_props(PROPS, LaotModel, name, location, turn)


# ------------------------------------------------------------------ a whole block
def lights(data):
    """Pressure lamps along the walks. Power is in candela."""
    warm = [1.0, 0.70, 0.38]
    n = data['name']
    spots = {'landmark': [(-9.6, 2.9, -3.7), (0, 2.9, 3.7), (13.4, 2.9, -3.7), (23.4, 2.9, 3.7), (4.8, 7.0, -6.0), (18.8, 7.0, 6.0)], 'base': [(-4.7, 2.9, -5.0), (4.7, 2.9, -5.0), (0, 2.9, 6.3)],
             'dense-a': [(0, 3.2, -2.4), (0, 3.2, 2.4)], 'high': [(-7.2, 2.6, 1.7), (7.2, 2.6, -1.7)], 'plaza': [(-6.1, 2.9, 0.4), (6.0, 2.9, -5.8)]}
    return [dict(x=x, y=y, z=z, color=warm, power=34, reach=12) for x, y, z in spots.get(n, [])]


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False):
    name = name or data.get('name', 'Block')
    plan = data.get('name', name)
    m = LaotModel()
    half = (data['size'][0] / 2, data['size'][1] / 2)
    m.reach = half
    items = [i for i in data['items'] if i['w'] < 80]
    homes, roofs, used = [], [i for i in items if i['material'] == 'nipa_roof'], set()
    for i in items:
        if i['material'] == 'nipa_wall' and min(i['w'], i['d']) > 2:
            r = next((r for r in roofs if abs(r['x'] - i['x']) < 0.05 and abs(r['z'] - i['z']) < 0.05 and r['y'] > i['y']), None)
            homes.append((i, r))
            used.add(id(r))
    boxes = [b for b, _ in homes]
    for i in items:
        mat, s = i['material'], round(rnd(i['x'], i['z'], i['w']), 4)
        x0, x1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
        if mat == 'sea':
            w.sea(m, x0, x1, z0, z1, SEA, lambda x, z: depth(x, z, half), (2.0, 4.0, 8.0)[coarse(m)])
        elif mat == PLANK:
            w.platform(m, i, boxes, s)
            if plan == 'landmark' and i['y'] > 3 and coarse(m) < 2:
                pass
        elif mat == BARNACLE and i['shape'] == 'cylinder':
            post(m, i)
            if data['role'] == 'edge' and coarse(m) < 2:
                m.tube(PAINT, [(i['x'], 0.43 + dy, i['z']) for dy in (-0.05, 0.05)], i['w'] * 1.15, 7, (0.3, 0.25, 0.16))
        elif mat == BARNACLE:
            reef(m, i)
        elif mat == 'nipa_wall' and min(i['w'], i['d']) <= 2:
            w.screen(m, i)
        elif mat == 'timber' and i['shape'] == 'cylinder':
            if plan == 'landmark' or plan in ('base', 'high'):
                stick(m, (i['x'], i['y'] - i['h'] / 2, i['z']), (i['x'], i['y'] + i['h'] / 2, i['z']), i['w'], tint=np.array((0.7, 0.64, 0.57)) * (0.85 + 0.25 * s), sides=8, seed=s)
            else:
                w.mast(m, i, plan)
        elif mat == 'rope':
            n = max(1, round(i['w'] / 3.93))
            for q in range(n):
                a, b = x0 + i['w'] * q / n, x0 + i['w'] * (q + 1) / n
                sd.rope(m, (a, i['y'], i['z']), (b, i['y'], i['z']), 0.16, 6, 0.022, (0.34, 0.28, 0.18))
        elif mat == 'yero':                                                # the shelter of a base
            w.tin_roof(m, i['w'], i['d'], i['h'] * 0.8, (i['x'], i['y'] - i['h'] / 2, i['z']), i['yaw'], 0.3, end=SAWALI, wall=0.3)
        elif mat == 'timber' and i['h'] == 0.2 and i['w'] > 15:
            for z in (z0 + 0.9, i['z'], z1 - 0.2):
                stick(m, (x0 + 0.1, i['y'], z), (x1 - 0.1, i['y'], z), 0.1, sides=6, tint=(0.66, 0.6, 0.53))
            if coarse(m) < 2:
                for x in np.arange(x0 + 0.4, x1, 2.35):
                    stick(m, (x, i['y'] + 0.1, z0 + 0.1), (x, i['y'] + 0.1, z1 - 0.1), 0.06, sides=5, tint=(0.62, 0.56, 0.5))
        elif mat == 'timber' and i['h'] == 0.1:                            # a rail of the galleries
            w.rail(m, x0, i['z'], x1, i['z'], 4.16, 0.94, 2.3)
        elif mat == 'timber' and i['rz']:                                  # the ramp up
            c, sn = math.cos(i['rz']), math.sin(i['rz'])
            at = lambda t, up, z: (i['x'] + c * t - sn * up, i['y'] + sn * t + c * up, i['z'] + z)
            R = np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1.0]])
            for z in (-0.6, 0.6):
                board(m, i['w'], 0.16, 0.09, at(0, -0.02, z), R, (0.6, 0.55, 0.48))
            n = round(i['w'] / (0.21 if coarse(m) == 0 else 0.6))
            for q in range(n):
                t = i['w'] * ((q + 0.5) / n - 0.5)
                board(m, i['w'] / n - 0.015, 0.035, i['d'], at(t, 0.075, 0), R, np.array((0.95, 0.88, 0.78)) * (0.8 + 0.3 * rnd(q, 3)))
                if q % 2 == 0 and coarse(m) == 0:
                    board(m, 0.035, 0.03, i['d'] - 0.1, at(t, 0.105, 0), R, (0.7, 0.64, 0.56))
            for z in (-0.76, 0.76):
                a, b = at(-i['w'] / 2 + 0.2, 1.0, z), at(i['w'] / 2 - 0.2, 1.0, z)
                cane(m, a, b, 0.034, plain=True)
                for q in range(6):
                    t = i['w'] * (q / 5 - 0.5) * 0.94
                    p = at(t, 0, z)
                    stick(m, p, (p[0], p[1] + 1.1, p[2]), 0.035, sides=5, tint=(0.66, 0.6, 0.53))
        elif mat == 'timber' and i['w'] > 20 and i['d'] > 1:               # the high walk
            w.high_walk(m, i, s)
        elif mat == 'timber' and i['w'] > 20:
            w.rail(m, x0, i['z'], x1, i['z'], i['y'] - i['h'] / 2, i['h'] - 0.04, 2.0)
    for b, r in homes:
        if b['y'] > 4:                                                     # a room built over the lane
            y = b['y'] - b['h'] / 2
            w.deck(m, b['x'] - b['w'] / 2 - 0.1, b['x'] + b['w'] / 2 + 0.1, b['z'] - b['d'] / 2 - 0.1, b['z'] + b['d'] / 2 + 0.1, y + 0.02, 0.4, 'x', tint=(0.7, 0.66, 0.6))
            for z in np.linspace(b['z'] - b['d'] / 2, b['z'] + b['d'] / 2, 5):
                stick(m, (b['x'] - b['w'] / 2 - 0.3, y - 0.12, z), (b['x'] + b['w'] / 2 + 0.3, y - 0.12, z), 0.09, sides=6, tint=(0.62, 0.56, 0.5))
        house(m, b, r, boxes, round(rnd(b['x'], b['z'], 1.7), 4), half)
    if plan == 'landmark':
        market(m, items)
    if data['role'] in ('dense',) and coarse(m) < 2:                       # lines between the houses
        for q, z in enumerate((-7.5, 7.2)):
            if plan != 'dense-b' or z > 0:
                w.washing(m, (-2.4, 3.0, z), (2.4, 3.1, z + 0.4), 0.3 + q + len(plan))
    if data['role'] != 'edge':
        for l in lights(data):
            w.lamp(m, l)
    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = LaotModel()
        for p in data.get('props', []) + [dict(v, id=v['kind']) for v in data.get('vehicles', [])]:
            if p['id'] in PROPS:
                q.push(p['x'], p['y'], p['z'], p['yaw'])
                PROPS[p['id']][1](q)
                q.pop()
        if q.parts:
            q.objects(f'{name} props', root)
    return root


def stopper(m, spans, h):
    """A screen of woven bamboo on piles closes a walk."""
    for x0, x1 in spans:
        w.screen(m, dict(x=(x0 + x1) / 2, z=-15.5, y=h / 2, w=x1 - x0, h=h, d=0.9))


def horizon(m, k):
    """The sea to the edge of the sky, low islands, sandbars with palms, and other villages on stilts."""
    n = (96, 48, 24)[k]
    a = np.arange(n) / n * 2 * math.pi
    rings = [(80, 0), (120, 0), (190, 0), (330, 0), (620, 0), (1400, 0), (3000, 0)]
    v, c = [], []
    for j, (r, _) in enumerate(rings):
        for i in range(n):
            rr = r / max(abs(math.cos(a[i])), abs(math.sin(a[i]))) if j < 2 else r
            x, z = math.sin(a[i]) * rr, math.cos(a[i]) * rr
            v.append((x, SEA - 0.06, z))
            t = min(1, max(0, (r - 100) / 160))
            near = depth(np.array(x), np.array(z)).reshape(3)
            c.append(near * (1 - t) + np.array((0.010, 0.055, 0.085)) * t)
    m.add(WATER, v, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(len(rings) - 1) for i in range(n)], tint=np.array(c), normal=(0, 1, 0))
    g = np.random.default_rng(12)
    T = si.TOWER
    for q in range(9):                                                      # islands, blue with distance
        b, r = q * 0.7 + g.uniform(-0.2, 0.2), g.uniform(560, 1100)
        L, H = g.uniform(120, 330), g.uniform(18, 75)
        cx, cz = math.sin(b) * r, math.cos(b) * r
        ax, az = math.cos(b), -math.sin(b)
        s = (22, 12, 7)[k]
        V, C = [], []
        for j, up in enumerate((0, 0.45, 0.85, 1.0, 0.0)):
            for i in range(s + 1):
                t = 2 * i / s - 1
                h = H * max(0, 1 - t * t) ** 0.9 * (0.65 + 0.35 * math.sin(i * 0.9 + q) * math.sin(i * 0.37 + q * 2) + 0.12 * math.sin(i * 2.3)) * up
                off = (-38, -22, -8, 0, 40)[j]
                V.append((cx + ax * t * L / 2 + math.sin(b) * off, SEA - 0.5 + h, cz + az * t * L / 2 + math.cos(b) * off))
                far = min(1, r / 1300)
                C.append((np.array((0.05, 0.09, 0.045)) * (1 - far) + np.array((0.12, 0.17, 0.2)) * far) * (0.8 + 0.3 * w.rnd(i, j, q)))
        f = [(j * (s + 1) + i, (j + 1) * (s + 1) + i, (j + 1) * (s + 1) + i + 1, j * (s + 1) + i + 1) for j in range(4) for i in range(s)]
        m.add(T, V, f, tint=np.array(C), smooth=True)
        m.add(T, V, [e[::-1] for e in f], tint=np.array(C), smooth=True)
    if k == 2:
        return
    for q in range(5):                                                      # neighbours: rows of small houses over the water
        b, r = q * 1.3 + 0.5, g.uniform(150, 260)
        for i in range(9 if k == 0 else 5):
            x, z = math.sin(b) * r + math.cos(b) * (i - 4) * 11, math.cos(b) * r - math.sin(b) * (i - 4) * 11 + g.uniform(-5, 5)
            wd, d, h = g.uniform(6, 8.5), g.uniform(5, 7), g.uniform(2.6, 3.2)
            m.push(x, 0, z, b + g.uniform(-0.2, 0.2))
            m.box(T, wd, h, d, (0, h / 2, 0), tint=np.array((0.20, 0.15, 0.10)) * g.uniform(0.7, 1.2))
            m.add(T, [(-wd / 2 - 0.6, h, -d / 2 - 0.7), (wd / 2 + 0.6, h, -d / 2 - 0.7), (wd / 2 + 0.6, h, d / 2 + 0.7), (-wd / 2 - 0.6, h, d / 2 + 0.7), (-wd / 2 - 0.4, h + 2.5, 0), (wd / 2 + 0.4, h + 2.5, 0)], [(1, 0, 4, 5), (3, 2, 5, 4), (0, 3, 4), (2, 1, 5)], tint=np.array((0.24, 0.185, 0.12)) * g.uniform(0.8, 1.2))
            for px in (-wd / 2 + 0.3, 0, wd / 2 - 0.3):
                for pz in (-d / 2 + 0.3, d / 2 - 0.3):
                    m.box(T, 0.25, 2.6, 0.25, (px, -1.3, pz), tint=(0.07, 0.055, 0.04), skip=('-y', '+y'))
            m.box(T, wd + 1.6, 0.2, d + 1.6, (0, -0.1, 0), tint=(0.17, 0.13, 0.09))
            m.pop()


MODEL = 'LaotModel'
GROUND = WATER
SHEET = dict(
    title='LAOT', under='Two times of day in the village on stilts: sunrise over still water, and a squall.',
    times=dict(sunrise='A low sun over calm water, long shadows of posts', squall='Rain, wind and lamps in the market'),
    layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32), ('crossing-b', -16, 64)],
    views=dict(wide=((-46, -54, 30), (0, 6, 2), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), market=((-14, -2, 1.8), (6, 1, 3.6), 22)),
    gain=dict(squall=1.7), ground_tint=(0.018, 0.10, 0.12), ground_y=SEA, close_time='sunrise', close=[
        ('Piles, weed and barnacles', (-9.0, 13.5, -1.2), (-4, 8, -1.6), 32), ('A house of nipa and woven bamboo', (-20.5, -3, 1.7), (-25, -6, 2.0), 28), ('Stalls below the gallery', (-10, 0, 1.7), (2, 7.5, 1.4), 30)],
)

if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'laot')
