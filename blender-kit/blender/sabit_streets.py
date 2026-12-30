"""SABIT Binondo: the shophouses along the streets of Manila's Chinatown, and what hangs over them.

Reads the plain boxes of a block (houses, shutters, awnings) and dresses them: open shops and shutters on the ground floor
(shop_front, a picture of sixteen), windows under concrete hoods (window_wall, sixteen more), air conditioners, balconies with
washing, water tanks, bundles of cable from house to house, strings of lanterns across the road and poles with transformers.
Nothing here changes a wall, a roof or an opening of the plan.
"""
import math
import random

import numpy as np

import sabit_chinatown as sc
from sabit_chinatown import GLOW, GLOW_RED, GOLD, I3, IRON, METAL, PAINT, STONE, turn_x, turn_y

DECO, SHUTTER, CLOTH, GLAZED, TIMBER = 'deco_plaster', 'painted_shutter', 'cloth', 'glazed_tile', 'dark_timber'
SHOP, WINDOW = 'shop_front', 'window_wall'
HALF = math.pi / 2


def lin(s):
    v = [int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return np.array([c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v])


# faded house paint, over the plaster's own #b9a58a
PAINTS = [np.minimum(lin(c) / lin('#b9a58a'), 2.1) for c in ('#d8c8a4', '#dcc070', '#a9cdb0', '#dba08a', '#9fbdcb', '#e2d8c0', '#bdb2a6', '#d6b05c', '#b5cfb8', '#e0b2a0')]
TRIM = [np.minimum(lin(c) / lin('#b9a58a'), 1.28) for c in ('#d2c8b0', '#7f3a2e', '#3f6a5a', '#c9c0ac', '#5d6b78', '#8d7a5a')]
CONCRETE = (0.62, 0.60, 0.56)
WASH = ['#d9d5ca', '#35639c', '#b84a3a', '#d8b64a', '#4e8a66', '#8d4a78', '#e8e4da', '#303a48']


def _mat(i):
    return i['material'].split('#')[0]


def _seed(*k):
    return random.Random(int(abs(sum(q * w for q, w in zip(k, (7919.1, 104729.7, 1299709.3, 15485863.9)))) * 10) % (2 ** 31))


def big(i):
    return _mat(i) == DECO and i['h'] >= 5 and min(abs(i['w']), abs(i['d'])) >= 2.5


def paint_of(h):
    r = _seed(h['x'], h['z'], h['h'])
    return PAINTS[r.randrange(len(PAINTS))], TRIM[r.randrange(len(TRIM))]


def _hit(items, x, y, z, but=None):
    return any(b is not but and abs(x - b['x']) < abs(b['w']) / 2 and abs(z - b['z']) < abs(b['d']) / 2 and abs(y - b['y']) < abs(b['h']) / 2 for b in items)


class Face:
    """One side of a house. P(u, y, n): u to the right as one looks at it, y from the ground, n out of the wall."""

    def __init__(self, h, axis, s):
        self.h, self.axis, self.s = h, axis, s
        w, d = abs(h['w']), abs(h['d'])
        self.L, off = (d, w / 2) if axis == 'x' else (w, d / 2)
        self.H = h['y'] + h['h'] / 2
        self.low = h['y'] - h['h'] / 2
        self.R = turn_y(s * HALF if axis == 'x' else (0 if s > 0 else math.pi))
        self.o = np.array([h['x'], 0.0, h['z']], float) + self.R @ (0, 0, off)
        self.plane = self.o[0 if axis == 'x' else 2]
        self.mid = self.o[2 if axis == 'x' else 0]

    def P(self, u, y, n=0.0):
        return self.o + self.R @ np.array([u, y, n], float)


def faces(items):
    """Street fronts, by their shutters, and the other sides that can be seen."""
    houses = [i for i in items if big(i)]
    fronts, sides = [], []
    for h in houses:
        seen = set()
        for q in items:
            if _mat(q) == SHUTTER and q['h'] > 2 and min(q['w'], q['d']) < 0.12:
                axis = 'x' if q['w'] < q['d'] else 'z'
                other = 'z' if axis == 'x' else 'x'
                half = abs(h['w' if axis == 'x' else 'd']) / 2
                if abs(abs(q[axis] - h[axis]) - half) < 0.1 and abs(q[other] - h[other]) < 0.3:
                    seen.add((axis, 1 if q[axis] > h[axis] else -1))
        for axis in 'xz':
            for s in (-1, 1):
                f = Face(h, axis, s)
                (fronts if (axis, s) in seen else sides).append(f)
    return houses, fronts, sides


# ------------------------------------------------------------------ parts of a wall
def _cell(n, h=1.0):
    e = 0.0015
    x, y = n % 4 / 4, n // 4 / 4
    return x + e, 1 - y - 0.25 * h + e, x + 0.25 - e, 1 - y - e


def _quad(m, mat, f, u, y, n, w, h, cell, tint=1.0):
    a, b, c, d = cell
    m.add(mat, [f.P(u - w / 2, y - h / 2, n), f.P(u + w / 2, y - h / 2, n), f.P(u + w / 2, y + h / 2, n), f.P(u - w / 2, y + h / 2, n)], [(0, 1, 2, 3)], tint=(tint,) * 3, uv=[(a, b), (c, b), (c, d), (a, d)])


def _box(m, mat, f, w, h, d, u, y, n, tint, **k):
    m.box(mat, w, h, d, f.P(u, y, n), f.R, tint, **k)


def aircon(m, f, u, y, r):
    """A window unit or a condenser on a bracket, with its drip."""
    c = lin(r.choice(['#c9c4b4', '#b5ae9a', '#d5d2c8', '#a8a294']))
    _box(m, PAINT, f, 0.78, 0.52, 0.36, u, y, 0.24, c, skip=('-z',))
    m.lathe(METAL, [(0.19, 0.0), (0.0, 0.006)], 9, f.P(u - 0.13, y, 0.42), f.R @ turn_x(HALF), (0.05, 0.05, 0.05), caps=(False, False))
    for e in (-0.28, 0.28):
        _box(m, METAL, f, 0.04, 0.04, 0.44, u + e, y - 0.28, 0.22, IRON)
    m.tube(PAINT, [f.P(u + 0.3, y - 0.2, 0.08), f.P(u + 0.31, y - 0.9, 0.03), f.P(u + 0.28, y - 1.7, 0.03)], 0.012, 3, (0.5, 0.5, 0.46))


def cage(m, f, u, y, w, h, r):
    """A grille that stands out from the window, with room for pots."""
    c = [(0.58, 0.56, 0.50), (0.03, 0.10, 0.08), (0.05, 0.05, 0.055)][r.randrange(3)]
    D = 0.42
    for k in range(7):
        a = u - w / 2 + w * k / 6
        _box(m, PAINT, f, 0.018, h, 0.018, a, y, D, c, skip=('-y', '+y'))
    for yy in (y - h / 2, y, y + h / 2):
        _box(m, PAINT, f, w, 0.02, 0.02, u, yy, D, c)
        for e in (-1, 1):
            _box(m, PAINT, f, 0.02, 0.02, D, u + e * w / 2, yy, D / 2, c)
    _box(m, METAL, f, w, 0.015, D, u, y - h / 2 + 0.01, D / 2, (0.20, 0.17, 0.14))
    pots(m, f, u, y - h / 2 + 0.02, 0.26, w * 0.7, r, r.randrange(1, 4))


def pots(m, f, u, y, n, wide, r, count):
    for k in range(count):
        x = u - wide / 2 + wide * (k + 0.5) / count + r.uniform(-0.05, 0.05)
        s = r.uniform(0.85, 1.25)
        m.lathe(PAINT, [(0.075 * s, 0.0), (0.105 * s, 0.17 * s)], 7, f.P(x, y, n), I3, lin(r.choice(['#9a4a2a', '#8a8a84', '#d8d4c8', '#2f5f8a'])), caps=(False, False))
        for q in range(5):                                       # leaves, bent outwards
            a, L = q * 1.26 + r.random(), r.uniform(0.22, 0.42) * s
            d = np.array([math.cos(a), 0, math.sin(a)])
            o = f.P(x, y + 0.16 * s, n)
            e = np.array([-d[2], 0, d[0]]) * 0.035 * s
            m.add(CLOTH, [o - e * 0.3, o + e * 0.3, o + d * L * 0.4 + (0, L * 0.8, 0) + e, o + d * L * 0.4 + (0, L * 0.8, 0) - e, o + d * L * 0.85 + (0, L * 0.75, 0)], [(0, 1, 2, 3), (3, 2, 4)], tint=lin(r.choice(['#3f6a2c', '#2c5224', '#5a7f34'])))


def washing(m, f, u, y, n, w, r):
    m.tube(METAL, [f.P(u - w / 2, y, n), f.P(u, y - 0.04, n), f.P(u + w / 2, y, n)], 0.007, 3, (0.4, 0.4, 0.4))
    a = u - w / 2 + 0.12
    while a < u + w / 2 - 0.35:
        ww, h = r.uniform(0.28, 0.55), r.uniform(0.45, 0.85)
        c = lin(r.choice(WASH))
        t = r.uniform(-0.06, 0.06)
        m.add(CLOTH, [f.P(a, y - 0.02, n), f.P(a + ww, y - 0.02, n), f.P(a + ww * 0.96, y - h, n + 0.05 + t), f.P(a + ww * 0.5, y - h * 0.98, n - 0.04), f.P(a + ww * 0.04, y - h, n + 0.04 - t), f.P(a + ww * 0.5, y - 0.04, n)],
              [(0, 4, 3, 5), (5, 3, 2, 1)], tint=c)
        a += ww + r.uniform(0.04, 0.25)


def balcony(m, f, u, y, w, r, trim):
    """A concrete shelf with a steel railing."""
    D = 0.72
    _box(m, DECO, f, w, 0.13, D, u, y, D / 2, trim, bevel=0.015)
    for e in (-1, 1):
        _box(m, DECO, f, 0.14, 0.30, D * 0.7, u + e * (w / 2 - 0.2), y - 0.2, D * 0.35, trim)
    c = [(0.03, 0.09, 0.075), (0.05, 0.05, 0.055), (0.50, 0.48, 0.42)][r.randrange(3)]
    n = max(6, round(w / 0.22))
    for k in range(n + 1):
        _box(m, PAINT, f, 0.018, 0.86, 0.018, u - w / 2 + 0.03 + (w - 0.06) * k / n, y + 0.5, D - 0.04, c, skip=('-y', '+y'))
    for yy, t in ((y + 0.94, 0.045), (y + 0.16, 0.022)):
        _box(m, PAINT, f, w, t, t, u, yy, D - 0.04, c)
        for e in (-1, 1):
            _box(m, PAINT, f, t, t, D - 0.04, u + e * (w / 2 - 0.02), yy, D / 2, c)
    pots(m, f, u, y + 0.07, D - 0.2, w * 0.85, r, r.randrange(1, 4))
    if r.random() < 0.6:
        washing(m, f, u, y + 1.95, 0.42, w * 0.9, r)


def window(m, f, u, y, w, h, n, trim, r, hood=True):
    """n: which of the sixteen pictures."""
    _quad(m, WINDOW, f, u, y, 0.03, w, h, _cell(n))
    for e in (-1, 1):
        _box(m, DECO, f, 0.11, h + 0.16, 0.10, u + e * (w / 2 + 0.045), y, 0.05, trim, skip=('-z',))
    _box(m, DECO, f, w + 0.34, 0.09, 0.20, u, y - h / 2 - 0.045, 0.10, trim, skip=('-z',))
    if hood:
        _box(m, DECO, f, w + 0.44, 0.09, 0.46, u, y + h / 2 + 0.10, 0.23, trim, skip=('-z',))
    else:
        _box(m, DECO, f, w + 0.30, 0.12, 0.12, u, y + h / 2 + 0.06, 0.06, trim, skip=('-z',))


# ------------------------------------------------------------------ whole fronts
def street_front(m, f, houses, serial):
    r = _seed(f.o[0], f.o[2], f.H)
    paint, trim = paint_of(f.h)
    L, H = f.L, f.H
    bays = max(1, round(L / 2.75))
    bw = L / bays
    # ground floor: shops between tiled piers, on a step
    _box(m, STONE, f, L, 0.17, 0.30, 0, 0.20, 0.15, (0.55, 0.53, 0.50), skip=('-y', '-z'))
    shops = [(serial * 5 + k * 7) % 12 for k in range(bays)]
    pier = [lin(c) for c in ('#7f1f1a', '#c8c0ac', '#2f5a4c', '#8d8a80', '#a88a5a')][r.randrange(5)]
    for k in range(bays):
        u = -L / 2 + (k + 0.5) * bw
        n = shops[k] if r.random() < 0.68 else 12 + r.randrange(4)
        _quad(m, SHOP, f, u, 0.29 + 1.35, 0.095, bw - 0.26, 2.70, _cell(n))
        if n < 12 and r.random() < 0.75:
            goods(m, f, u, bw - 0.3, r)
    for k in range(bays + 1):
        u = -L / 2 + k * bw
        w = 0.28 if 0 < k < bays else 0.20
        u += 0 if 0 < k < bays else (0.10 if k == 0 else -0.10)
        _box(m, PAINT, f, w, 2.86, 0.20, u, 1.57, 0.10, pier, skip=('-z', '-y'))
        _box(m, PAINT, f, w + 0.03, 0.22, 0.23, u, 0.36, 0.115, pier * 0.45, skip=('-z', '-y'))
    _box(m, DECO, f, L, 0.16, 0.24, 0, 3.07, 0.12, trim, skip=('-z',))
    if r.random() < 0.7:                                         # meters and their pipes
        u = (-1 if r.random() < 0.5 else 1) * (L / 2 - 0.55)
        for k in range(r.randrange(2, 5)):
            m.lathe(METAL, [(0.085, 0.0), (0.085, 0.09), (0.05, 0.12)], 8, f.P(u + 0.21 * (k - 1), 3.55, 0.0), f.R @ turn_x(HALF), (0.45, 0.46, 0.46), caps=(False, True))
            _box(m, METAL, f, 0.025, 0.9, 0.025, u + 0.21 * (k - 1), 4.05, 0.03, (0.3, 0.3, 0.3))
    # the floors above
    floors = [y for y in (3.5 + 3.2 * k for k in range(4)) if y + 2.75 < H]
    kinds = [r.randrange(8), r.randrange(8)]
    for q, y in enumerate(floors):
        if q:
            _box(m, DECO, f, L, 0.16, 0.14, 0, y - 0.10, 0.07, trim, skip=('-z',))
        porch = q > 0 and r.random() < 0.55
        u0 = 0.0
        if porch:
            span = r.randrange(1, bays + 1)
            u0 = -L / 2 + bw * (span / 2 + r.randrange(0, bays - span + 1))
            balcony(m, f, u0, y, span * bw - 0.25, r, trim)
        for k in range(bays):
            u = -L / 2 + (k + 0.5) * bw
            w, h = min(1.95, bw * 0.70), 1.62
            n = kinds[q % 2] if r.random() < 0.75 else r.randrange(8)
            on = porch and abs(u - u0) < span * bw / 2
            window(m, f, u, y + 1.62, w, h, n + (8 if r.random() < 0.42 else 0), trim, r, hood=not on)
            t = r.random()
            if on:
                continue
            if t < 0.34 and y + 0.45 > 3.9:
                aircon(m, f, u + r.uniform(-0.3, 0.3), y + 0.42, r)
            elif t < 0.60:
                cage(m, f, u, y + 1.62, w + 0.06, h + 0.05, r)
    for e in (-1, 1):                                            # the house next door is another colour: a pier marks the seam
        _box(m, DECO, f, 0.16, H - 3.1, 0.10, e * (L / 2 - 0.08), 3.1 + (H - 3.1) / 2, 0.05, trim * 0.95, skip=('-z', '-y'))
    if L > 3:                                                    # a strip of cloth hangs from the awning
        a, b = lin(r.choice(['#a8261c', '#1f5f4c', '#24548a', '#b8862a'])), lin('#cfc6ae')
        n = round(L / 0.45)
        for k in range(n):
            p, q = -L / 2 + 0.1 + (L - 0.2) * k / n, -L / 2 + 0.1 + (L - 0.2) * (k + 1) / n
            m.add(CLOTH, [f.P(p, 3.16, 1.27), f.P(q, 3.16, 1.27), f.P(q, 2.86, 1.29), f.P((p + q) / 2, 2.80, 1.29), f.P(p, 2.86, 1.29)], [(0, 4, 3, 2, 1), (1, 2, 3, 4, 0)], tint=a if k % 2 else b)
    u = L / 2 - 0.36
    m.tube(PAINT, [f.P(u, H - 0.2, 0.09), f.P(u, 3.3, 0.09)], 0.05, 6, (0.40, 0.39, 0.35))
    # what crowns it
    kind = r.randrange(4)
    if kind == 0:                                                # stepped, with fins, as in the 1930s
        for w, h in ((L * 0.62, 1.25), (L * 0.40, 1.65), (L * 0.18, 2.05)):
            _box(m, DECO, f, w, h, 0.26, 0, H + h / 2, 0.02, paint, skip=('-y',))
        for k in (-1, 0, 1):
            _box(m, DECO, f, 0.14, 2.3, 0.18, k * L * 0.06, H + 0.95, 0.20, trim)
    elif kind == 1:                                              # a row of balusters
        for k in range(int(L / 0.4)):
            m.lathe(DECO, [(0.05, 0.0), (0.085, 0.16), (0.045, 0.45)], 5, f.P(-L / 2 + 0.2 + k * 0.4, H + 0.9, 0.0), I3, trim, caps=(False, False))
        _box(m, DECO, f, L, 0.12, 0.24, 0, H + 1.40, 0.0, trim)
    elif kind == 2:                                              # a lean-to of iron sheet added on the roof
        w = L * 0.7
        _box(m, SHUTTER, f, w, 1.9, 2.6, -L * 0.1, H + 0.95, -2.2, (0.75, 0.62, 0.55), skip=('-y',))
        m.box(SHUTTER, w + 0.5, 0.06, 3.3, f.P(-L * 0.1, H + 2.06, -2.1), f.R @ turn_x(0.10), (0.85, 0.55, 0.42))
        _quad(m, WINDOW, f, -L * 0.1, H + 1.05, -0.88, 1.5, 1.2, _cell(9))
    _box(m, DECO, f, L + 0.04, 0.10, 0.36, 0, H + 0.92, 0.02, trim)
    if r.random() < 0.75:                                        # a steel tank on legs
        c = f.P(L * 0.25, H, -2.6)
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            m.box(METAL, 0.06, 1.2, 0.06, c + (a * 0.42, 0.6, b * 0.42), I3, IRON)
        m.lathe(METAL, [(0.55, 1.2), (0.60, 1.25), (0.60, 1.7), (0.615, 1.72), (0.60, 1.74), (0.60, 2.5), (0.40, 2.66), (0.10, 2.70)], 12, c, I3, (0.50, 0.53, 0.55) if r.random() < 0.6 else (0.05, 0.13, 0.30), caps=(True, True))
    if r.random() < 0.6:                                         # an old aerial
        c = f.P(-L * 0.3, H, -1.6)
        m.tube(METAL, [c, c + (0, 3.4, 0)], 0.018, 4, (0.35, 0.35, 0.35))
        for k in range(5):
            m.box(METAL, 0.5 - 0.05 * k, 0.012, 0.012, c + (0, 3.3, -0.35 + 0.14 * k), I3, (0.4, 0.4, 0.4))
        m.box(METAL, 0.014, 0.014, 0.9, c + (0, 3.3, 0), I3, (0.4, 0.4, 0.4))
    # a second, smaller sign higher up
    if H > 10 and r.random() < 0.75:
        u, w, h, y = (L / 2 - 0.45) * r.choice((-1, 1)), 0.72, 1.75, r.uniform(8.6, H - 1.6)
        c = f.P(u, y, 0.62)
        T = f.R @ turn_y(HALF)
        m.box(METAL, w, h, 0.14, c, T, (0.10, 0.10, 0.105))
        for e in (-1, 1):
            F = T @ turn_y(0 if e > 0 else math.pi)
            sc._face(m, w - 0.05, h - 0.05, c + F @ (0, 0, 0.078), F, sc._cell((serial * 3 + 7) % 8 * 256, (serial + q) % 2 * 604, 256, 604))
        for yy in (-0.6, 0.6):
            _box(m, METAL, f, 0.05, 0.05, 0.30, u, y + yy, 0.13, IRON)


def side_wall(m, f, houses, serial):
    """The back or the side of a house: fewer windows, pipes, machines."""
    r = _seed(f.o[2], f.o[0], f.H, 3)
    paint, trim = paint_of(f.h)
    if f.L < 2.5 or f.low > 1:
        return
    bays = max(1, round(f.L / 3.6))
    any_ = False
    for y in (0.4, 3.5, 6.7, 9.9):
        if y + 2.7 > f.H:
            break
        for k in range(bays):
            u = -f.L / 2 + (k + 0.5) * f.L / bays
            p = f.P(u, y + 1.6, 0.35)
            if max(abs(p[0]), abs(p[2])) > 40 or _hit(houses, *p, but=f.h) or f.edge(p):
                continue
            any_ = True
            if y < 1:
                if r.random() < 0.45:
                    _quad(m, SHOP, f, u, 0.02 + 1.2, 0.03, 2.1, 2.4, _cell(12 + r.randrange(4)))
                    _box(m, DECO, f, 2.4, 0.12, 0.5, u, 2.52, 0.25, trim, skip=('-z',))
                continue
            if r.random() < 0.78:
                window(m, f, u, y + 1.62, 1.35, 1.25, r.randrange(8) + (8 if r.random() < 0.35 else 0), trim, r)
                if r.random() < 0.45:
                    aircon(m, f, u, y + 0.55, r)
    if any_:
        for e in range(r.randrange(1, 4)):
            u = f.L / 2 - 0.3 - e * 0.16
            m.tube(PAINT, [f.P(u, f.H - 0.1, 0.07), f.P(u, 0.1, 0.07)], 0.045, 5, [(0.42, 0.41, 0.37), (0.20, 0.09, 0.05), (0.10, 0.12, 0.13)][e])


# ------------------------------------------------------------------ over the street
def cable(m, a, b, sag, r=0.012, n=6, tint=(0.018, 0.018, 0.02)):
    a, b = np.asarray(a, float), np.asarray(b, float)
    m.tube(PAINT, [a + (b - a) * t - (0, sag * 4 * t * (1 - t), 0) for t in np.linspace(0, 1, n + 1)], r, 3, tint)


def small_lantern(m, c, s=1.0):
    ball = [(0.10, -0.19), (0.20, -0.11), (0.235, 0.0), (0.20, 0.11), (0.10, 0.19)]
    m.lathe(GLOW_RED, [(a * s, b * s) for a, b in ball], 7, c, I3, (0.80, 0.09, 0.05), caps=(False, False))
    for e in (-1, 1):
        m.lathe(METAL, [(0.105 * s, -0.025), (0.105 * s, 0.025)], 7, np.asarray(c) + (0, e * 0.20 * s, 0), I3, GOLD)
    m.box(PAINT, 0.05 * s, 0.24 * s, 0.05 * s, np.asarray(c) + (0, -0.34 * s, 0), I3, (0.42, 0.03, 0.02))


def lantern_string(m, a, b, r):
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    sag = 0.045 * L
    cable(m, a, b, sag, 0.010, 8)
    n = max(2, round(L / 1.9))
    for k in range(n):
        t = (k + 0.5) / n
        small_lantern(m, a + (b - a) * t - (0, sag * 4 * t * (1 - t) + 0.30, 0), 1.0)


def overhead(m, fronts, name):
    lines = {}
    for f in fronts:
        lines.setdefault((f.axis, f.s, round(f.plane)), []).append(f)
    for (axis, s, plane), fs in lines.items():
        fs.sort(key=lambda f: f.mid)
        cuts = [fs[0].mid - fs[0].L / 2]
        for f, g in zip(fs, fs[1:] + [None]):
            e = f.mid + f.L / 2
            cuts.append(e)
            if g is None or g.mid - g.L / 2 > e + 1.5:           # the run ends here
                run_, cuts = cuts, ([g.mid - g.L / 2] if g else [])
                R = _seed(plane, run_[0], 5)
                at = lambda t, y, n: np.array([plane + s * n, y, t] if axis == 'x' else [t, y, plane + s * n])
                y0 = min(7.55, min(q.H for q in fs) - 0.1)
                for t in run_:                                   # brackets with insulators
                    t = min(max(t, run_[0] + 0.15), run_[-1] - 0.15)
                    c = at(t, y0, 0.45)
                    m.box(METAL, *((0.9, 0.05, 0.05) if axis == 'x' else (0.05, 0.05, 0.9)), c, I3, IRON)
                    for q in (0.3, 0.55, 0.8):
                        m.lathe(PAINT, [(0.035, 0.0), (0.045, 0.05), (0.02, 0.10)], 4, at(t, y0 + 0.02, q), I3, (0.30, 0.12, 0.06), caps=(False, True))
                for t0, t1 in zip(run_, run_[1:]):
                    for q in range(4):
                        n = 0.28 + 0.16 * q
                        cable(m, at(t0, y0 + 0.10 - 0.05 * (q % 3), n), at(t1, y0 + 0.10 - 0.05 * ((q + 1) % 3), n), R.uniform(0.10, 0.62), R.choice((0.010, 0.014, 0.022, 0.030)), 4)
                    if R.random() < 0.6:                         # a coil nobody took away
                        c = at(t0 + 0.4, y0 - 0.25, 0.5)
                        a = np.linspace(0, 4 * math.pi, 17)
                        ring = [c + (np.array([0.03 * k / 16, math.cos(q) * 0.24, math.sin(q) * 0.24]) if axis == 'x' else np.array([math.sin(q) * 0.24, math.cos(q) * 0.24, 0.03 * k / 16])) for k, q in enumerate(a)]
                        m.tube(PAINT, ring, 0.016, 3, (0.02, 0.02, 0.022))
    # across, from house to house
    R = _seed(len(fronts), sum(map(ord, name)))
    for f in fronts:
        if f.s < 0:
            continue
        for g in fronts:
            if g.axis != f.axis or g.s > 0 or not 3 < g.plane - f.plane < 19:
                continue
            lo, hi = max(f.mid - f.L / 2, g.mid - g.L / 2) + 0.6, min(f.mid + f.L / 2, g.mid + g.L / 2) - 0.6
            if hi - lo < 1.8:
                continue
            t = (lo + hi) / 2 + R.uniform(-0.3, 0.3)
            if name == 'high' and abs(t) < 3 or name == 'landmark' and f.axis == 'z' and -24.5 < t < -7.5:
                continue
            at = lambda q, y: np.array([q, y, t]) if f.axis == 'x' else np.array([t, y, q])
            y = min(f.H, g.H, 9.2) - 0.45
            lantern_string(m, at(f.plane, y), at(g.plane, y - 0.3), R)
            for k in range(2):
                d = np.array([0, 0, 0.5 + 0.2 * k]) if f.axis == 'x' else np.array([0.5 + 0.2 * k, 0, 0])
                cable(m, at(f.plane, y + 0.2 - 0.1 * k) + d, at(g.plane, y + 0.1 * k) + d, R.uniform(0.4, 1.0), 0.013, 6)


def pole(m, i):
    """A concrete pole of the power company: cross-arms, a transformer, cables wound round it."""
    c = np.array([i['x'], 0.0, i['z']], float)
    r = _seed(i['x'], i['z'], 9)
    H = i['y'] + i['h'] / 2
    m.lathe(STONE, [(0.165, 0.0), (0.155, 2.0), (0.14, 5.0), (0.115, H)], 10, c, I3, (0.66, 0.64, 0.60))
    along = abs(i['x']) > abs(i['z'])
    T = turn_y(HALF if along else 0)
    for y, w in ((H - 0.35, 1.7), (H - 1.05, 1.3)):
        m.box(TIMBER, w, 0.10, 0.09, c + (0, y, 0) + T @ (0, 0, 0.13), T, (0.8, 0.8, 0.8))
        for k in (-0.44, -0.16, 0.16, 0.44):
            m.lathe(PAINT, [(0.03, 0.0), (0.055, 0.04), (0.04, 0.08), (0.055, 0.12), (0.02, 0.16)], 6, c + T @ (w * k, y + 0.05, 0.13), I3, (0.33, 0.13, 0.07), caps=(False, True))
    p = c + T @ np.array([0, H - 2.3, 0.44])
    m.lathe(METAL, [(0.26, -0.45), (0.28, -0.42), (0.28, 0.40), (0.24, 0.46)], 12, p, I3, (0.34, 0.37, 0.37))
    for a in range(5):
        m.box(METAL, 0.03, 0.66, 0.10, p + turn_y(a * 0.55 - 1.1) @ (0, -0.02, 0.31), turn_y(a * 0.55 - 1.1), (0.30, 0.33, 0.33))
    for k in (-0.1, 0.1):
        m.lathe(PAINT, [(0.03, 0.0), (0.05, 0.05), (0.03, 0.10), (0.045, 0.15), (0.02, 0.22)], 6, p + (k, 0.46, 0), I3, (0.33, 0.13, 0.07), caps=(False, True))
    for k in range(2):                                           # wound cable, junction boxes, a tag or two
        a = np.linspace(0, 2 * math.pi, 9)
        y = 4.6 + 0.35 * k + r.uniform(-0.1, 0.1)
        m.tube(PAINT, [c + (0.17 * math.cos(q), y + 0.10 * math.sin(q * 2), 0.17 * math.sin(q)) for q in a], 0.03, 3, (0.02, 0.02, 0.022))
    m.box(METAL, 0.30, 0.42, 0.16, c + T @ (0, 3.6, 0.22), T, (0.42, 0.43, 0.42), bevel=0.015)
    m.box(PAINT, 0.26, 0.36, 0.012, c + T @ (0, 1.65, 0.165), T, lin('#d8b32a'))


def bodies(m, items):
    """The houses themselves."""
    houses, fronts, sides = faces(items)
    W = max((abs(i['x']) + abs(i['w']) / 2 for i in items if _mat(i) == 'asphalt'), default=16)
    D = max((abs(i['z']) + abs(i['d']) / 2 for i in items if _mat(i) == 'asphalt'), default=16)
    Face.edge = lambda self, p: abs(p[0]) > W - 0.1 or abs(p[2]) > D - 0.1
    for h in houses:
        paint, trim = paint_of(h)
        m.box(DECO, abs(h['w']), abs(h['h']), abs(h['d']), (h['x'], h['y'], h['z']), I3, paint, skip=('-y',))
    return houses, fronts, sides


def dress(m, data):
    items = data['items']
    name = data.get('name', '')
    houses, fronts, sides = bodies(m, items)
    first = sum(map(ord, name))
    for n, f in enumerate(fronts):
        street_front(m, f, houses, first + n)
    for n, f in enumerate(sides):
        side_wall(m, f, houses, first + n)
    overhead(m, fronts, name)
    for i in items:
        if _mat(i) == 'pole':
            pole(m, i)


def house_near(items, i):
    """The house a parapet belongs to."""
    hs = [h for h in items if big(h)]
    return min(hs, key=lambda h: abs(h['x'] - i['x']) + abs(h['z'] - i['z']) + 3 * abs(h['y'] + h['h'] / 2 - (i['y'] - i['h'] / 2)), default=None)


# ------------------------------------------------------------------ what stands in the street
FRUIT = ['#d9861c', '#b8281c', '#8aa42c', '#d8b028', '#c85a24', '#7a2440']


def heap(m, x, y, z, w, d, colour, r, s=0.052):
    """Round fruit in rows, a second layer on top."""
    nx, nz = max(2, int(w / (2 * s))), max(2, int(d / (2 * s)))
    for layer in range(2):
        for i in range(nx - layer):
            for k in range(nz - layer):
                c = (x + (i - (nx - layer - 1) / 2) * 2 * s, y + s * (0.6 + 1.4 * layer), z + (k - (nz - layer - 1) / 2) * 2 * s)
                m.lathe(PAINT, [(0.0, -s), (s * 0.95, -s * 0.2), (s * 0.75, s * 0.62), (0.0, s * 0.95)][1 if layer == 0 else 0:], 5, c, turn_y(r.random() * 6), colour * r.uniform(0.75, 1.1), caps=(False, False))


def parasol(m, c, R, y, a, b, n=8):
    """A vendor's umbrella in two colours, with a hanging edge."""
    c = np.asarray(c, float)
    P = lambda k, r, h: c + (r * math.cos(k * 2 * math.pi / n), y + h, r * math.sin(k * 2 * math.pi / n))
    for k in range(n):
        t = a if k % 2 else b
        top, p, q = c + (0, y + 0.36, 0), P(k, R, 0), P(k + 1, R, 0)
        e, f = P(k, R * 0.55, 0.22), P(k + 1, R * 0.55, 0.22)
        m.add(CLOTH, [top, e, f, p, q, P(k, R * 0.99, -0.13), P(k + 1, R * 0.99, -0.13)], [(0, 2, 1), (1, 2, 4, 3), (3, 4, 6, 5)], tint=t)
        m.add(CLOTH, [top - (0, 0.01, 0), e - (0, 0.01, 0), f - (0, 0.01, 0), p - (0, 0.01, 0), q - (0, 0.01, 0), P(k, R * 0.98, -0.13), P(k + 1, R * 0.98, -0.13)], [(0, 1, 2), (1, 3, 4, 2), (3, 5, 6, 4)], tint=np.asarray(t) * 0.8)
    m.tube(METAL, [c + (0, 0.02, 0), c + (0, y + 0.42, 0)], 0.02, 6, (0.5, 0.5, 0.5))


def p_stall(m):
    """2.0 x 1.5 x 1.2 m: a fruit and dumpling cart, umbrella over it."""
    import sabit_intramuros as si
    r = random.Random(4)
    wood, teal = lin('#7a5230') / lin('#6d4429') * 0.8, lin('#1f6a66')
    m.box(METAL, 1.80, 0.05, 0.98, (0, 0.80, 0), tint=(0.45, 0.46, 0.46), bevel=0.008)
    for s in (-1, 1):
        m.box(PAINT, 1.78, 0.46, 0.03, (0, 0.55, s * 0.47), tint=teal)
        m.box(PAINT, 1.78, 0.07, 0.036, (0, 0.72, s * 0.472), tint=lin('#c9a23a'))
        m.box(PAINT, 0.03, 0.46, 0.94, (s * 0.88, 0.55, 0), tint=teal)
        si.spoked(m, 0.34, (0.35, 0.34, s * 0.52), turn_y(HALF), (0.05, 0.05, 0.055), n=12, width=0.04)
        m.box(METAL, 0.05, 0.34, 0.05, (-0.72, 0.17, s * 0.40), tint=IRON)
        m.tube(METAL, [(0.85, 0.74, s * 0.36), (0.98, 0.86, s * 0.36), (0.98, 0.86, 0)], 0.018, 5, (0.4, 0.4, 0.4))
    for i in range(3):                                           # sloping boxes of fruit to the front
        for k in range(2):
            x, z = -0.62 + 0.40 * i, -0.24 + 0.42 * k
            m.box(TIMBER, 0.38, 0.10, 0.38, (x, 0.88 + 0.05 * k, z), tint=wood * 1.2)
            heap(m, x, 0.93 + 0.05 * k, z, 0.36, 0.36, lin(FRUIT[(i * 2 + k) % 6]), r)
    for k, (y, rr) in enumerate(((0.86, 0.2), (1.0, 0.2), (1.14, 0.2))):   # bamboo steamers
        m.lathe(TIMBER, [(rr, 0.0), (rr + 0.01, 0.02), (rr, 0.12), (rr - 0.03, 0.12)], 14, (0.64, y, -0.05), I3, (2.2, 1.7, 1.1), caps=(False, False))
    m.lathe(TIMBER, [(0.2, 0.0), (0.17, 0.05), (0.03, 0.08), (0.03, 0.12)], 14, (0.64, 1.27, -0.05), I3, (2.0, 1.5, 0.95), caps=(False, True))
    parasol(m, (0.12, 0.0, 0.40), 1.12, 2.02, lin('#b3261c'), lin('#d9d0ba'))
    m.tube(PAINT, [(0.12, 2.0, 0.38), (-0.1, 1.86, 0.1)], 0.006, 3, (0.02, 0.02, 0.02))
    m.lathe(GLOW, [(0.02, 0.05), (0.045, 0.0), (0.03, -0.05)], 8, (-0.1, 1.82, 0.1), I3, (1.0, 0.85, 0.6))
    sc.lantern(m, (0.95, 1.72, 0.40), 0.14)
    m.box(PAINT, 0.62, 0.30, 0.012, (-0.45, 0.52, -0.49), tint=(0.66, 0.62, 0.52))
    sc._face(m, 0.60, 0.16, np.array([-0.45, 0.52, -0.499]), turn_y(math.pi), sc._cell(0, 1216 + 270 * 2, 1024, 268))


def p_charms(m):
    """1.0 x 1.8 x 0.3 m: a rack of red knots, coins and charms on a grid."""
    r = random.Random(7)
    for s in (-1, 1):
        m.box(METAL, 0.03, 1.76, 0.03, (s * 0.47, 0.90, 0), tint=(0.35, 0.35, 0.35))
        m.box(METAL, 0.04, 0.03, 0.30, (s * 0.47, 0.015, 0), tint=IRON)
    for k in range(5):
        m.box(METAL, 0.94, 0.012, 0.012, (0, 0.20 + 0.385 * k, 0), tint=(0.4, 0.4, 0.4))
    for k in range(6):
        m.box(METAL, 0.010, 1.54, 0.010, (-0.36 + k * 0.144, 0.97, 0), tint=(0.4, 0.4, 0.4))
    m.box(CLOTH, 0.92, 1.52, 0.008, (0, 0.97, -0.012), tint=lin('#6f1512'))
    for i in range(6):
        for k in range(4):
            x, y = -0.37 + i * 0.148, 1.60 - k * 0.385
            t = r.randrange(3)
            red, gold = lin('#c0201a') * r.uniform(0.8, 1.15), np.array(GOLD)
            for s in (-1, 1):
                if t == 0:
                    m.box(PAINT, 0.075, 0.075, 0.02, (x, y, s * 0.03), np.array([[0.7071, -0.7071, 0], [0.7071, 0.7071, 0], [0, 0, 1.0]]), red)
                elif t == 1:
                    m.lathe(METAL, [(0.045, 0.0), (0.045, 0.012)], 10, (x, y, s * 0.03), turn_x(HALF * s), gold, caps=(False, True))
                else:
                    m.lathe(PAINT, [(0.0, -0.05), (0.04, 0.0), (0.0, 0.05)], 6, (x, y, s * 0.03), I3, red, caps=(False, False))
                m.box(PAINT, 0.028, 0.13, 0.012, (x, y - 0.12, s * 0.03), tint=red if t != 1 else gold * 0.8)
    m.box(PAINT, 0.94, 0.20, 0.03, (0, 1.70, 0), tint=lin('#b3201a'))


def p_fish(m):
    """1.0 x 0.6 x 1.0 m: a tub of ice and fish, two basins on it."""
    r = random.Random(2)
    m.lathe(PAINT, [(0.38, 0.0), (0.46, 0.46), (0.50, 0.50), (0.50, 0.54), (0.46, 0.54), (0.45, 0.46)], 16, tint=lin('#2a5f9a'), caps=(False, False))
    m.lathe(PAINT, [(0.45, 0.45), (0.25, 0.50), (0.0, 0.52)], 14, tint=(0.62, 0.70, 0.74), caps=(False, False))
    for k in range(13):
        a, q = k * 2.4, 0.09 + 0.24 * math.sqrt(k / 13)
        T = turn_y(a + r.uniform(-0.4, 0.4))
        at = np.array([math.cos(a) * q, 0.54 + 0.012 * (k % 4), math.sin(a) * q])
        c = lin(r.choice(['#9aa7ae', '#7d8c96', '#b8756a', '#a8b0b0']))
        pts = [(-0.17, 0, 0), (-0.05, 0.028, 0.032), (0.07, 0.02, 0.022), (0.13, 0.0, 0.0), (0.19, 0.0, 0.045), (0.19, 0.0, -0.045), (-0.05, 0.028, -0.032), (0.07, 0.02, -0.022)]
        m.add(PAINT, [at + T @ np.array(p) for p in pts], [(0, 1, 6), (1, 2, 7, 6), (2, 3, 7), (3, 4, 5)], tint=c)
    for s in (-1, 1):
        m.box(PAINT, 0.05, 0.05, 0.20, (s * 0.49, 0.44, 0), tint=lin('#1c426e'))


def p_trike(m):
    """1.3 x 1.7 x 2.6 m: a motorcycle with a covered side car, as they run in Manila. Front to +z."""
    import sabit_intramuros as si
    chrome, black, red = (0.62, 0.64, 0.66), (0.02, 0.02, 0.022), lin('#a01f1a')
    white, blue = lin('#d8d2c2'), lin('#1f4f86')
    bx = -0.42                                                    # the motorcycle, on the left
    for z in (0.92, -0.42):
        si.tyre(m, 0.29, 0.09, (bx, 0.29, z), I3)
        m.lathe(METAL, [(0.05, -0.06), (0.06, 0.0), (0.05, 0.06)], 8, (bx, 0.29, z), turn_y(HALF) @ turn_x(HALF), chrome)
        a = np.linspace(0.25, math.pi - (0.6 if z > 0 else 0.0), 7)
        for q0, q1 in zip(a, a[1:]):
            p = [(bx + s * 0.055, 0.29 + 0.335 * math.sin(q), z + 0.335 * math.cos(q)) for q in (q0, q1) for s in (-1, 1)]
            m.add(PAINT, p, [(0, 1, 3, 2), (2, 3, 1, 0)], tint=red)
    for s in (-1, 1):
        m.tube(METAL, [(bx + s * 0.075, 0.29, 0.92), (bx + s * 0.075, 0.98, 0.66)], 0.022, 6, chrome)
        m.tube(METAL, [(bx, 1.02, 0.64), (bx + s * 0.2, 1.10, 0.62), (bx + s * 0.33, 1.06, 0.50)], 0.013, 5, chrome)
        m.tube(PAINT, [(bx + s * 0.24, 1.09, 0.58), (bx + s * 0.34, 1.055, 0.49)], 0.021, 6, black)
        m.tube(METAL, [(bx + s * 0.09, 0.30, -0.42), (bx + s * 0.09, 0.66, -0.30)], 0.026, 6, chrome)
        m.lathe(PAINT, [(0.0, -0.01), (0.055, 0.0), (0.05, 0.015), (0.0, 0.02)], 8, (bx + s * 0.24, 1.27, 0.60), turn_x(HALF), black, caps=(False, False))
        m.tube(METAL, [(bx + s * 0.22, 1.09, 0.61), (bx + s * 0.24, 1.25, 0.60)], 0.006, 3, chrome)
    m.tube(METAL, [(bx, 0.95, 0.62), (bx, 0.40, 0.46), (bx, 0.28, 0.0), (bx, 0.60, -0.36)], 0.028, 6, black)
    m.lathe(METAL, [(0.10, -0.12), (0.13, -0.08), (0.13, 0.10), (0.09, 0.15)], 10, (bx, 0.42, 0.20), turn_x(0.5), (0.30, 0.31, 0.32))
    for k in range(4):
        m.box(METAL, 0.27, 0.012, 0.25, (bx, 0.46 + k * 0.03, 0.23), turn_x(0.5), (0.36, 0.37, 0.38))
    m.box(PAINT, 0.23, 0.20, 0.50, (bx, 0.80, 0.30), turn_x(-0.10), red, bevel=0.07)
    m.box(CLOTH, 0.26, 0.09, 0.72, (bx, 0.82, -0.28), tint=black, bevel=0.035)
    m.tube(METAL, [(bx + 0.13, 0.35, 0.30), (bx + 0.15, 0.24, 0.05), (bx + 0.14, 0.33, -0.70)], 0.032, 7, chrome)
    m.lathe(METAL, [(0.05, -0.07), (0.095, 0.0), (0.10, 0.03)], 10, (bx, 0.93, 0.78), turn_x(HALF), chrome)
    m.lathe(GLOW, [(0.0, 0.01), (0.088, 0.0)], 10, (bx, 0.93, 0.815), turn_x(HALF), (1.0, 0.92, 0.76), caps=(False, False))
    m.box(PAINT, 0.05, 0.10, 0.04, (bx, 0.72, -0.72), tint=red)
    # side car
    x0, x1, z0, z1 = -0.20, 0.62, -0.95, 0.62
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    si.tyre(m, 0.24, 0.10, (x1 - 0.08, 0.24, -0.34), I3)
    m.box(METAL, x1 - x0, 0.05, z1 - z0, (cx, 0.34, cz), tint=IRON)
    m.box(PAINT, x1 - x0, 0.42, 0.03, (cx, 0.58, z1), turn_x(-0.12), blue, bevel=0.012)
    m.box(PAINT, x1 - x0, 0.62, 0.03, (cx, 0.68, z0), tint=blue, bevel=0.012)
    m.box(PAINT, 0.03, 0.34, 0.90, (x1, 0.54, z0 + 0.45), tint=blue, bevel=0.012)
    m.box(PAINT, 0.034, 0.05, 0.90, (x1 + 0.002, 0.62, z0 + 0.45), tint=lin('#d8a62a'))
    m.box(PAINT, x1 - x0 + 0.004, 0.05, 0.034, (cx, 0.70, z1 - 0.01), turn_x(-0.12), lin('#d8a62a'))
    m.box(CLOTH, x1 - x0 - 0.08, 0.13, 0.46, (cx, 0.62, -0.62), tint=lin('#6f1a16'), bevel=0.03)
    m.box(CLOTH, x1 - x0 - 0.08, 0.46, 0.10, (cx, 0.90, -0.87), turn_x(0.12), lin('#6f1a16'), bevel=0.03)
    for x in (x0, x1):
        m.tube(METAL, [(x, 0.36, z0), (x, 1.50, z0), (x, 1.58, z0 + 0.10), (x, 1.62, cz), (x, 1.56, z1 - 0.05), (x, 1.46, z1 + 0.05), (x, 0.36, z1)], 0.016, 6, chrome)
    rows = [(1.50, z0 - 0.06), (1.62, z0 + 0.12), (1.665, cz), (1.62, z1 - 0.12), (1.48, z1 + 0.16)]
    for (ya, za), (yb, zb) in zip(rows, rows[1:]):                # the roof reaches over the rider
        p = [(bx - 0.20, ya, za), (x1 + 0.04, ya, za), (x1 + 0.04, yb, zb), (bx - 0.20, yb, zb)]
        m.add(PAINT, p, [(0, 3, 2, 1)], tint=white)
        m.add(PAINT, [(a, b - 0.02, c) for a, b, c in p], [(0, 1, 2, 3)], tint=white * 0.6)
        for x in (bx - 0.20, x1 + 0.04):
            m.add(PAINT, [(x, ya, za), (x, yb, zb), (x, yb - 0.07, zb), (x, ya - 0.07, za)], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=red)
    g = [(x0, 0.80, z1), (x1, 0.80, z1), (x1, 1.40, z1 + 0.02), (x0, 1.40, z1 + 0.02)]
    m.add('dark', g, [(0, 1, 2, 3), (3, 2, 1, 0)], tint=(0.4, 0.45, 0.45))
    m.box(PAINT, 0.44, 0.13, 0.012, (cx, 1.50, z1 + 0.15), tint=lin('#d8a62a'))


def goods(m, f, u, w, r):
    """What a shop puts out on its step, close against the front."""
    a = u - w / 2 + 0.10
    n0 = 0.36
    while a < u + w / 2 - 0.35:
        t = r.randrange(5)
        if t == 0:                                               # plastic crates, stacked
            c = lin(r.choice(['#b3261c', '#1f5f9a', '#2f7a44', '#c9a02a']))
            for k in range(r.randrange(1, 4)):
                _box(m, PAINT, f, 0.42, 0.19, 0.30, a + 0.21, 0.24 + 0.20 * k, n0, c * r.uniform(0.75, 1.0), skip=('-y',))
                _box(m, PAINT, f, 0.45, 0.03, 0.33, a + 0.21, 0.33 + 0.20 * k, n0, c * 0.6)
            a += 0.50
        elif t == 1:                                             # open sacks
            for k in range(2):
                p = f.P(a + 0.17, 0.14, n0)
                m.lathe(CLOTH, [(0.15, 0.0), (0.18, 0.16), (0.165, 0.34), (0.185, 0.40), (0.16, 0.42)], 8, p, I3, lin('#a08a5e'), caps=(False, False))
                m.lathe(PAINT, [(0.165, 0.37), (0.0, 0.43)], 8, p, I3, lin(r.choice(['#d8cfb4', '#6a3418', '#b88a30', '#3a4a22'])), caps=(False, False))
                a += 0.38
        elif t == 2:                                             # a box of fruit on another box
            _box(m, TIMBER, f, 0.52, 0.30, 0.32, a + 0.26, 0.29, n0, (1.1, 1.1, 1.1), skip=('-y',))
            _box(m, TIMBER, f, 0.52, 0.12, 0.34, a + 0.26, 0.52, n0, (1.5, 1.5, 1.5), skip=('-y',))
            c = lin(r.choice(FRUIT))
            for i in range(5):
                for k in range(3):
                    m.lathe(PAINT, [(0.052, 0.0), (0.0, 0.052)], 5, f.P(a + 0.06 + i * 0.1, 0.575, n0 - 0.10 + k * 0.1), I3, c * r.uniform(0.75, 1.1), caps=(False, False))
            a += 0.60
        elif t == 3:                                             # basins one in the other, buckets
            c = lin(r.choice(['#c23a5a', '#2a7ab0', '#2f8a5a', '#d8762a']))
            for k in range(3):
                m.lathe(PAINT, [(0.12, 0.0), (0.18, 0.13), (0.19, 0.135)], 10, f.P(a + 0.2, 0.14 + 0.07 * k, n0), I3, c, caps=(False, False))
            a += 0.46
        else:
            a += r.uniform(0.5, 1.0)
