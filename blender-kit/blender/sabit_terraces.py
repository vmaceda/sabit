"""SABIT: the rice terraces of the Cordillera. Stone walls, flooded fields, houses on four posts under steep thatch.

    python sabit_terraces.py --props all DIR
    python sabit_terraces.py --block NAME DIR

The plan (stages/terraces/blockout/modules.json) says where walls, fields and houses stand; this file says what they look like.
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
from sabit_wild import PLANK, COGON, SAWALI, KARST, STONE, MUD, GRASS, RICE, LEAF, METAL, PAINT, CLOTH, RUBBER, WATER, I3, BAMBOO, STEEL, BLACK, lin, rnd, coarse, board, stick, cane  # noqa: E402

LIMIT = 32000
TILE = w.tiles(STONE, MUD, GRASS, RICE, COGON, PLANK, SAWALI, LEAF, KARST)
SMALL = (SAWALI, KARST)
MOST_SETS = 9
COBBLE = MUD
STREET = False
WALL_SETS = (STONE, STONE)
LEAN_FROM = 3
SHARE = (1.0, 0.36, 0.13)
BIG = 52000
terraces_material = w.material
GREEN = np.array((0.95, 1.0, 0.75))
PADDY = np.array((0.050, 0.052, 0.036))


class TerracesModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return terraces_material(name)


rim = lambda i: (i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2)


def less(r, cut):
    """What is left of a rectangle (x0, x1, z0, z1) without another."""
    a0, a1, b0, b1 = r
    c0, c1, d0, d1 = max(a0, cut[0]), min(a1, cut[1]), max(b0, cut[2]), min(b1, cut[3])
    if c0 >= c1 or d0 >= d1:
        return [r]
    return [q for q in ((a0, c0, b0, b1), (c1, a1, b0, b1), (c0, c1, b0, d0), (c0, c1, d1, b1)) if q[1] - q[0] > 0.12 and q[3] - q[2] > 0.12]


# ------------------------------------------------------------------ the ground
def ground(m, i, walls, gap=None):
    """Trodden mud with wheel ruts and puddles, grass where nobody walks."""
    x0, x1, z0, z1 = rim(i)
    half = m.reach
    xs, zs = [np.linspace(a, b, max(2, round((b - a) / 1.0) + 1)) for a, b in ((x0, x1), (z0, z1))]

    def near(X, Z):
        d = np.full_like(X, 9.0)
        for b in walls:
            d = np.minimum(d, np.hypot(np.maximum(np.abs(X - b['x']) - b['w'] / 2, 0), np.maximum(np.abs(Z - b['z']) - b['d'] / 2, 0)))
        return d

    def height(X, Z):
        n = 0.10 * (w.noise(X * 0.6 + 11, 1.0, Z * 0.6 + 11) - 0.55) + 0.04 * (w.noise(X * 1.9, 2.0, Z * 1.9) - 0.5)
        flat = np.clip(np.minimum(half[0] - np.abs(X), half[1] - np.abs(Z)) / 1.2, 0, 1)
        return n * flat + 0.07 * np.exp(-(near(X, Z) / 0.5) ** 2) * flat

    def tint(X, Z):
        n = w.noise(X * 0.35 + 3, 6.0, Z * 0.35 + 3)
        d = near(X, Z)
        c = np.array((0.82, 0.76, 0.66)) * (0.72 + 0.4 * n)[..., None]
        g = np.clip(1.15 - d / 1.3 + (n - 0.5) * 1.5, 0, 0.75)[..., None]
        return c * (1 - g) + np.array((0.42, 0.50, 0.22)) * g
    w.field(m, MUD, xs, zs, height, tint)


def verge(m, i, walls):
    """The paved edge along the foot of the walls: flat stones with grass between them."""
    parts = [rim(i)]
    for b in walls:
        parts = [q for p in parts for q in less(p, rim(b))]
    top = i['y'] + i['h'] / 2
    for a0, a1, b0, b1 in parts:
        nx, nz = [max(1, round((q - p) / (1.6, 4, 40)[coarse(m)])) for p, q in ((a0, a1), (b0, b1))]
        X, Z = np.meshgrid(np.linspace(a0, a1, nx + 1), np.linspace(b0, b1, nz + 1))
        v = np.stack([X, np.full_like(X, top), Z], -1).reshape(-1, 3)
        n = w.noise(X * 0.8, 3.0, Z * 0.8)[..., None]
        c = (np.array((0.80, 0.80, 0.72)) * (0.65 + 0.4 * n) * (1 - 0.35 * n) + np.array((0.25, 0.33, 0.10)) * 0.35 * n).reshape(-1, 3)
        k = nx + 1
        m.add(STONE, v, [(q * k + p, (q + 1) * k + p, (q + 1) * k + p + 1, q * k + p + 1) for q in range(nz) for p in range(nx)], tint=c)
        lo = [(a0, top, b0), (a1, top, b0), (a1, top, b1), (a0, top, b1)]
        lo += [(x, -0.05, z) for x, _, z in lo]
        m.add(STONE, lo, [(0, 1, 5, 4)[::-1], (1, 2, 6, 5)[::-1], (2, 3, 7, 6)[::-1], (3, 0, 4, 7)[::-1]], tint=(0.5, 0.5, 0.44))


# ------------------------------------------------------------------ terraces
def terrace(m, i, above, others, seed, half):
    """One step: a wall of fitted stones that bulges a little, and a lip of mud and grass round the field on top."""
    x0, x1, z0, z1 = rim(i)
    y0, y1 = i['y'] - i['h'] / 2, i['y'] + i['h'] / 2
    k = coarse(m)
    step = (0.9, 2.4, 8.0)[k]
    lip = 0.38
    m.add(MUD, [(x0 + 0.05, y1 - 0.06, z0 + 0.05), (x1 - 0.05, y1 - 0.06, z0 + 0.05), (x1 - 0.05, y1 - 0.06, z1 - 0.05), (x0 + 0.05, y1 - 0.06, z1 - 0.05)], [(3, 2, 1, 0)], tint=(0.3, 0.32, 0.2))
    for side, (a, b, at, nrm) in enumerate(((x0, x1, z1, (0, 1)), (x0, x1, z0, (0, -1)), (z0, z1, x1, (1, 0)), (z0, z1, x0, (-1, 0)))):
        P = lambda s, o: (s, at + nrm[1] * o) if nrm[0] == 0 else (at + nrm[0] * o, s)
        mid = P((a + b) / 2, 0.3)
        edge = abs(mid[0]) > half[0] or abs(mid[1]) > half[1]
        if any(q is not i and abs(mid[0] - q['x']) < q['w'] / 2 and abs(mid[1] - q['z']) < q['d'] / 2 and q['y'] + q['h'] / 2 > y1 - 0.1 and q['y'] - q['h'] / 2 < y0 + 0.1 for q in others):
            continue
        n = max(1, round((b - a) / step)) if not edge else 1
        rows = (3, 1, 1)[k] if not edge else 1
        V, C = [], []
        for j in range(rows + 1):
            for s in np.linspace(a, b, n + 1):
                t = j / rows
                w0 = w.noise(s * 0.7 + seed, side * 3.0, t * 1.4 + y0)
                ends = min(1.0, min(s - a, b - s) / 0.8)
                o = (0.10 * (1 - t) + 0.16 * (w0 - 0.5) * ends * (0 < t)) * (not edge)
                x, z = P(s + (-0.10 * (1 - t) if s == a else 0.10 * (1 - t) if s == b else 0) * (not edge), o)
                V.append((x, y0 - 0.06 + (y1 - y0 + 0.06) * t, z))
                moss = max(0, min(1, (w.noise(s * 0.4 + 5, y0, side + seed) - 0.35) * 2 + 0.5 * (t - 0.6)))
                c = np.array((0.95, 0.94, 0.88)) * (0.55 + 0.4 * w0 + 0.12 * t) * (0.7 if j == 0 else 1)
                C.append(c * (1 - 0.6 * moss) + np.array((0.34, 0.42, 0.17)) * 0.6 * moss)
        q = n + 1
        f = [(j * q + e, j * q + e + 1, (j + 1) * q + e + 1, (j + 1) * q + e) for j in range(rows) for e in range(n)]
        if side in (1, 2):
            f = [e[::-1] for e in f]
        t = TILE[STONE]
        m.add(STONE, V, f, tint=np.array(C), uv=[((v[0] if nrm[0] == 0 else v[2]) / t + side * 0.37 + seed, v[1] / t) for v in V], smooth=True)
        # the lip, higher than the water, with a soft ragged edge
        prof = [(0.03, -0.16), (0.09, 0.00), (0.02, 0.10), (-0.16, 0.13), (-lip, 0.02), (-lip - 0.12, -0.10)] if k == 0 else [(0.06, -0.10), (0.0, 0.10), (-lip - 0.08, -0.04)] if k == 1 else [(0.0, 0.04), (-lip, 0.0)]
        V, C = [], []
        for s in np.linspace(a, b, n + 1):
            wob = (w.noise(s * 0.9 + seed * 3, side, y0) - 0.5) * 2 * min(1.0, min(s - a, b - s) / 0.8)
            for o, up in prof:
                inner = o < -0.2
                s2 = min(max(s, a + max(0, -o)), b - max(0, -o))                     # mitred corners
                x, z = P(s2, o + 0.09 * wob * (1 if not inner else 0.7))
                V.append((x, y1 + up + 0.03 * wob * (up > 0), z))
                C.append(GREEN * (0.62, 0.72, 0.45) * (0.65 + 0.35 * w.noise(x * 0.9, 4.0, z * 0.9)) * (0.6 if up < 0.01 else 1))
        q = len(prof)
        f = [(e * q + j, e * q + j + 1, (e + 1) * q + j + 1, (e + 1) * q + j) for e in range(n) for j in range(q - 1)]
        if side in (0, 3):
            f = [e[::-1] for e in f]
        m.add(GRASS, V, f, tint=np.array(C), smooth=True)
        if k == 2 or edge:
            continue
        long = 1.15
        for e in range(round((b - a) / long)):                                       # grass and ferns that hang over the wall
            r = rnd(e, side, y0, seed)
            if r < (0.25 if k == 0 else 0.55):
                continue
            s = a + (e + 0.5) * long
            p, q2 = P(max(a, s - 0.62), 0.03), P(min(b, s + 0.62), 0.03)
            h = 0.30 + 0.32 * rnd(e, side, 5)
            c = np.array((0.85, 0.95, 0.55)) * (0.6 + 0.5 * rnd(e, y0, 2))
            if r > 0.62:                                                             # hanging down the stones
                u = rnd(e, 3)
                v = [(p[0], y1 + 0.08, p[1]), (q2[0], y1 + 0.08, q2[1])]
                g0, g1 = P(max(a, s - 0.62), 0.24), P(min(b, s + 0.62), 0.24)
                v += [(g1[0], y1 - h, g1[1]), (g0[0], y1 - h, g0[1])]
                m.add(RICE, v, [(0, 1, 2, 3)], tint=np.array([c * 0.6, c * 0.6, c, c]), uv=[(u, 0.01), (u + 1, 0.01), (u + 1, 0.495), (u, 0.495)], normal=(nrm[0] * 0.6, 0.8, nrm[1] * 0.6))
            else:
                w.cards(m, *p, *q2, y1 + 0.08, h, e + seed, c, wild=True, lean=-0.1)


def paddy(m, i, upper, seed, rice):
    """A flooded field: water like a mirror, seedlings in rows, or mud and stubble just under the surface."""
    top = i['y'] + i['h'] / 2 - 0.01
    parts = [rim(i)]
    for b in upper:
        parts = [q for p in parts for q in less(p, rim(b))]
    for n, (a0, a1, b0, b1) in enumerate(parts):
        def tint(X, Z):
            t = w.noise(X * 0.5 + seed, 2.0, Z * 0.5)
            return PADDY * (0.7 + 0.7 * t)[..., None] + np.array((0.012, 0.022, 0.004)) * np.clip(t * 2 - 1, 0, 1)[..., None]
        w.sea(m, a0, a1, b0, b1, top, tint, (1.6, 4.0, 20)[coarse(m)])
        if rice:
            age = rnd(seed, 7)
            w.rice(m, a0 + 0.12, a1 - 0.12, b0 + 0.12, b1 - 0.12, top - 0.02, seed + n * 0.21, 0.40 + 0.28 * age, np.array((0.95, 1.0, 0.62)) * (0.85 + 0.25 * age))
        elif coarse(m) == 0:
            for q in range(int((a1 - a0) * (b1 - b0) * 0.22)):                       # clods and tufts left in the water
                x, z = a0 + 0.3 + (a1 - a0 - 0.6) * rnd(q, seed, 1), b0 + 0.3 + (b1 - b0 - 0.6) * rnd(q, seed, 2)
                if q % 3:
                    w.cards(m, x - 0.14, z - 0.05, x + 0.14, z + 0.05, top - 0.03, 0.22, q, (0.75, 0.85, 0.42))
                else:
                    w.boulder(m, (x, top - 0.03, z), 0.10 + 0.1 * rnd(q, 5), q, MUD, 0.4, (0.5, 0.45, 0.38), 0)


# ------------------------------------------------------------------ houses
def house(m, b, posts, r, seed, under=lambda x, z: 0.0):
    """A granary house: four posts with wooden collars against rats, a box of heavy planks, a thatched pyramid over it."""
    k = coarse(m)
    x, z, hw, hd = b['x'], b['z'], b['w'] / 2, b['d'] / 2
    y0, y1 = b['y'] - b['h'] / 2, b['y'] + b['h'] / 2
    foot = max(p['y'] - p['h'] / 2 for p in posts)
    old = np.array((0.60, 0.52, 0.45)) * (0.85 + 0.3 * rnd(seed, 2))
    for p in posts:
        low = p['y'] - p['h'] / 2
        w.boulder(m, (p['x'], low + 0.06, p['z']), 0.34, p['x'], KARST, 0.45, (0.8, 0.8, 0.75), 1)
        stick(m, (p['x'], low + 0.1, p['z']), (p['x'], y0 - 0.1, p['z']), 0.17, 0.15, old * 1.05, 9)
        if k < 2:
            m.lathe(PLANK, [(0.17, 0), (0.40, 0.03), (0.42, 0.11), (0.17, 0.16)], 14, (p['x'], y0 - 0.55, p['z']), tint=old * 0.9, caps=(False, False))
    for s in (1, -1):                                                                # girders and joists
        board(m, b['w'] + 0.5, 0.2, 0.17, (x, y0 - 0.20, z + s * 1.3), tint=old * 0.9)
        if k < 2:
            board(m, 0.15, 0.15, b['d'] + 0.4, (x + s * 1.3, y0 - 0.05, z), tint=old * 0.85)
    m.box(PLANK, b['w'], 0.1, b['d'], (x, y0 + 0.02, z), tint=old * 0.7)
    for q in range(4):                                                               # walls of upright planks, leaning out a little
        m.push(x, 0, z, q * math.pi / 2)
        n = 7 if k == 0 else 1
        door = q == int(rnd(seed, 4) * 4)
        for e in range(n):
            a0, a1 = -hw + b['w'] * e / n, -hw + b['w'] * (e + 1) / n
            if door and k == 0 and e == 3:
                sd.quad(m, PAINT, a0, a1, y0 + 0.3, y1 - 0.2, hw - 0.18, BLACK)
                continue
            g = 0.006 if k == 0 else 0
            flare = 0.10
            v = [(a0 + g, y0, hw - flare), (a1 - g, y0, hw - flare), (a1 * 1.03 - g, y1 + 0.2, hw), (a0 * 1.03 + g, y1 + 0.2, hw)]
            row = int(rnd(e, q, seed) * 10)
            uv = [(p[1] / 2 + row * 0.17, 1 - (row + (0.08 if j in (0, 3) else 0.92)) / 10) for j, p in enumerate(v)] if k == 0 else [(p[1] / 2, p[0] / 2) for p in v]
            c = old * (0.8 + 0.35 * rnd(e, seed, q, 3))
            m.add(PLANK, v, [(0, 1, 2, 3)], tint=np.array([c * 0.8, c * 0.8, c * 0.55, c * 0.55]), uv=uv)
        if k < 2:
            board(m, b['w'] + 0.12, 0.16, 0.10, (0, y0 + 0.12, hw - 0.06), tint=old * 0.95)
            board(m, b['w'] + 0.16, 0.12, 0.08, (0, y0 + 0.95, hw - 0.02), tint=old * 0.9)
        if door and k == 0:
            board(m, 0.44, 1.05, 0.05, (0.52, y0 + 0.78, hw + 0.04), tint=old * 1.1)
            out = hw + 0.75
            a = q * math.pi / 2
            low = under(x + math.sin(a) * out, z + math.cos(a) * out)
            if low > foot + 0.05:
                low = foot
            for s in (-0.17, 0.17):                                                  # its ladder, let down to the step below
                stick(m, (s, low + 0.05, out), (s, y0 + 0.3, hw + 0.02), 0.03, sides=5, tint=old * 1.2)
            rungs = round((y0 + 0.25 - low) / 0.43)
            for e in range(rungs):
                t = (e + 0.5) / rungs
                stick(m, (-0.22, low + 0.05 + (y0 + 0.25 - low) * t, out - 0.73 * t), (0.22, low + 0.05 + (y0 + 0.25 - low) * t, out - 0.73 * t), 0.022, sides=4, tint=old * 1.2)
        m.pop()
    w.pyramid(m, r['w'], r['h'], (r['x'], r['y'] - r['h'] / 2, r['z']), 0.0, seed, COGON, np.array((0.98, 0.92, 0.82)) * (0.8 + 0.3 * rnd(seed, 6)), eave=0.62)


def bamboo(m, x, z, y, seed, tall=7.5):
    """A clump of bamboo: many canes that lean out and nod."""
    k = coarse(m)
    n = (11, 6, 3)[k]
    for q in range(n):
        a, h = q * 2.4 + seed, tall * (0.65 + 0.4 * rnd(q, seed))
        d = np.array((math.cos(a), 0, math.sin(a)))
        lean = 0.5 + 1.3 * rnd(q, seed, 2)
        pts = [np.array((x, y - 0.1, z)) + d * (0.12 + 0.2 * rnd(q, 3) + lean * t ** 2.4) + (0, h * (t - 0.10 * t ** 4), 0) for t in np.linspace(0, 1, (6, 4, 3)[k])]
        m.tube(PAINT, pts, 0.032 if k < 2 else 0.05, 5, np.array((0.20, 0.24, 0.07)) * (0.7 + 0.5 * rnd(q, seed, 4)))
        for e in range((4, 3, 2)[k]):
            t = 0.42 + 0.56 * e / max(1, (4, 3, 2)[k] - 1)
            p = np.array([np.interp(t, np.linspace(0, 1, len(pts)), [c[i] for c in pts]) for i in range(3)])
            m.leaves(*p, 0.62, 0.42, (7, 6, 9)[k], np.array((0.44, 0.60, 0.22)) * (0.75 + 0.4 * rnd(q, e, seed)), q + e, size=0.66)


# ------------------------------------------------------------------ the bridge
def bridge(m, decks, ropes, towers):
    """A footbridge of planks hung from two ropes over the valley."""
    k = coarse(m)
    for i in decks:
        c, s = math.cos(i['rz']), math.sin(i['rz'])
        R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
        n = max(1, round(i['w'] / (0.27, 1.0, 3.0)[k]))
        for q in range(n):
            t = i['w'] * ((q + 0.5) / n - 0.5)
            at = np.array((i['x'], i['y'], i['z'])) + R @ np.array((t, 0, 0))
            board(m, i['w'] / n - (0.03 if k == 0 else 0), 0.045, i['d'] * (0.96 + 0.06 * rnd(q, i['x'])), at, R, np.array((0.95, 0.88, 0.78)) * (0.7 + 0.45 * rnd(q, i['x'], 2)))
        for z in (-0.72, 0.72):
            stick(m, np.array((i['x'], i['y'] - 0.07, z)) - R @ np.array((i['w'] / 2, 0, 0)), np.array((i['x'], i['y'] - 0.07, z)) + R @ np.array((i['w'] / 2, 0, 0)), 0.035, sides=5, tint=(0.6, 0.52, 0.42), caps=(False, False))
    for i in ropes:
        long = max(i['w'], i['h'])
        c, s = math.cos(i['rz']), math.sin(i['rz'])
        d = np.array((c, s, 0)) if i['w'] > i['h'] else np.array((-s, c, 0))
        at = np.array((i['x'], i['y'], i['z']))
        if k == 2 and i['h'] > i['w']:
            continue
        m.tube(PAINT, [at - d * long / 2, at + d * long / 2], 0.034 if i['w'] > i['h'] else 0.014, 5 if i['w'] > i['h'] else 4, (0.27, 0.215, 0.13))
    if k < 2:
        for z in (-0.86, 0.86):                                                      # a hand rope halfway
            pts = []
            for i in sorted(decks, key=lambda q: q['x']):
                pts.append((i['x'], i['y'] + 1.0, z))
            m.tube(PAINT, pts, 0.02, 4, (0.27, 0.215, 0.13))
    for i in towers:
        stick(m, (i['x'], i['y'] - i['h'] / 2, i['z']), (i['x'], i['y'] + i['h'] / 2, i['z']), i['w'], i['w'] * 0.8, (0.62, 0.55, 0.47), 10)
    for x in sorted({i['x'] for i in towers}):
        for y in (12.2, 8.6, 5.4, 2.6):
            stick(m, (x, y, -1.75), (x, y, 1.75), 0.12, tint=(0.58, 0.51, 0.44), sides=7)
        for y in (2.6, 5.4):
            stick(m, (x, y, -1.2), (x, y + 2.9, 1.2), 0.07, tint=(0.56, 0.5, 0.43), sides=5)
            stick(m, (x, y, 1.2), (x, y + 2.9, -1.2), 0.07, tint=(0.56, 0.5, 0.43), sides=5)
        far = math.copysign(31.6, x)
        for z in (-0.9, 0.9):
            m.tube(PAINT, [(x, 12.4, z), (far, 6.5, z * 1.4)], 0.036, 5, (0.27, 0.215, 0.13))


def stream(m, water, bed, half):
    """Quick shallow water between boulders, the banks cut by floods."""
    x0, x1, z0, z1 = rim(water)
    y = water['y'] + water['h'] / 2
    k = coarse(m)

    def tint(X, Z):
        t = w.noise(X * 0.7, 1.0, Z * 0.35)
        foam = np.clip(w.noise(X * 1.3 + 4, 8.0, Z * 0.7) * 3.2 - 2.1, 0, 1)
        return (np.array((0.030, 0.052, 0.045)) + np.array((0.03, 0.05, 0.035)) * t[..., None]) + foam[..., None] * 0.30
    w.sea(m, x0 - 0.4, x1 + 0.4, z0, z1, y, tint, (0.7, 2.0, 7.0)[k])
    for s, x in ((1, x0), (-1, x1)):                                                 # banks
        zs = np.linspace(z0, z1, (33, 13, 4)[k])
        V, C = [], []
        for z in zs:
            wob = (w.noise(z * 0.5, s * 3.0, 1.0) - 0.5) * 0.9 * min(1, (half[1] - abs(z)) / 1.5 + 0.0)
            for o, up, c in ((0.0, 0.0, (0.55, 0.52, 0.38)), (0.18, -0.12, (0.62, 0.55, 0.44)), (0.36, y - 0.02, (0.4, 0.35, 0.28)), (0.95, y - 0.2, (0.3, 0.27, 0.22))):
                V.append((x + s * (o + (wob if o else 0) * (1 if o > 0.2 else 0.4)), up, z))
                C.append(np.array(c) * (0.8 + 0.4 * rnd(z, o)))
        q = 4
        f = [(e * q + j, e * q + j + 1, (e + 1) * q + j + 1, (e + 1) * q + j) for e in range(len(zs) - 1) for j in range(3)]
        m.add(MUD, V, f if s < 0 else [e[::-1] for e in f], tint=np.array(C), smooth=True)
    g = np.random.default_rng(6)
    for q in range((70, 30, 10)[k]):
        side = q % 3
        x = g.uniform(x0 + 0.5, x1 - 0.5) if side == 2 else (x0 + g.uniform(0.0, 1.1) if side else x1 - g.uniform(0.0, 1.1))
        r = g.uniform(0.18, 0.62)
        w.boulder(m, (x, y - 0.05, g.uniform(z0 + 0.6, z1 - 0.6)), r, q * 1.3, KARST, 0.66, np.array((0.88, 0.88, 0.85)) * g.uniform(0.6, 1.05), 1)


# ------------------------------------------------------------------ props
def p_stone_wall(m):
    """A stretch of dry wall."""
    y, row = 0.0, 0
    while y < 0.98:
        h = 0.2 + 0.05 * rnd(row, 1)
        x = -1.2
        while x < 1.1:
            wd = min(1.2 - x, 0.32 + 0.24 * rnd(row, x))
            if 1.2 - x - wd < 0.12:
                wd = 1.2 - x
            for s in (1, -1):
                w.boulder(m, (x + wd / 2, y + h / 2, s * (0.17 - 0.03 * row / 4)), wd * 0.60, x * 3 + row + s, KARST, h / wd * 0.98, np.array((0.95, 0.94, 0.9)) * (0.75 + 0.3 * rnd(x, row, s)), 1, 0.1)
            x += wd
        y += h
        row += 1
    for q in range(3):
        w.cards(m, -0.8 + q * 0.7, 0.05, -0.3 + q * 0.7, -0.05, 0.98, 0.16, q, (0.8, 0.9, 0.5), wild=True)


def p_rice_stack(m):
    """Bundles of cut rice, stacked round a pole."""
    prof = [(0.86, 0), (0.9, 0.35), (0.84, 0.8), (0.62, 1.2), (0.3, 1.52), (0.05, 1.68)]
    m.lathe(COGON, prof, (22, 12, 7)[coarse(m)], tint=(1.0, 0.88, 0.62), caps=(False, False))
    if coarse(m) < 2:
        n = (64, 24)[coarse(m)]
        for q in range(n):
            t = (q + 0.5) / n
            a, y = q * 2.39996, 1.45 * t ** 1.1
            r = np.interp(y, [p[1] for p in prof], [p[0] for p in prof])
            d = np.array((math.cos(a), 0, math.sin(a)))
            p = d * (r - 0.1) + (0, y + 0.14, 0)
            stick(m, p, p + d * 0.24 - (0, 0.16, 0), 0.045, 0.10, np.array((1.5, 1.25, 0.8)) * (0.7 + 0.45 * rnd(q, 2)), 6, COGON)
    stick(m, (0, 1.4, 0), (0, 1.72, 0), 0.03, sides=5)


def p_log_pile(m):
    for x in (-0.95, 0.95):
        for z in (-0.5, 0.5):
            stick(m, (x, 0, z), (x, 1.05, z), 0.04, sides=6, tint=(0.8, 0.7, 0.6))
    rows = [(4, 0.13), (3, 0.36), (4, 0.59), (3, 0.82)]
    for j, (n, y) in enumerate(rows):
        for i in range(n):
            r = 0.115 + 0.012 * rnd(i, j)
            L = 1.12 + 0.07 * rnd(j, i)
            z = (i - (n - 1) / 2) * 0.235
            stick(m, (-L, y, z), (L, y + 0.02 * (rnd(i, j, 4) - 0.5), z), r, r * 0.93, np.array((0.62, 0.5, 0.4)) * (0.75 + 0.4 * rnd(i, j, 3)), 9)
            if coarse(m) < 2:
                for s in (1, -1):                                                    # pale cut ends
                    m.lathe(PAINT, [(r * 0.9, 0), (0, 0.004)], 9, (s * L, y, z), np.array([[0, s, 0], [-s, 0, 0], [0, 0, 1.0]]), np.array((0.42, 0.29, 0.16)) * (0.8 + 0.3 * rnd(i, j, 6)), caps=(False, False))


def p_boulder(m):
    w.boulder(m, (0, 0.52, 0), 0.92, 1.9, KARST, 0.80, (0.92, 0.92, 0.88), 2, 0.12)
    w.boulder(m, (0.66, 0.18, 0.4), 0.33, 3.2, KARST, 0.75, (0.85, 0.85, 0.8), 1)
    for q in range(3):
        w.cards(m, -0.7 + q * 0.5, 0.66, -0.2 + q * 0.5, 0.6, 0.0, 0.3, q, (0.8, 0.9, 0.5), wild=True, lean=0.1)


def p_bamboo_fence(m):
    for x in (-1.1, -0.37, 0.37, 1.1):
        cane(m, (x, 0, 0), (x, 1.2, 0), 0.036)
    for y in (0.3, 0.68, 1.05):
        cane(m, (-1.2, y, 0.035), (1.2, y + 0.02, 0.035), 0.026)
    for q in range(13):
        x = -1.12 + q * 0.187
        cane(m, (x, 0.05, -0.03), (x + 0.02, 1.02 + 0.14 * rnd(q, 2), -0.03), 0.017, sides=5)


def p_clay_pot(m):
    w.jar(m, 0.74, 0.33, (0.20, 0.085, 0.045))
    m.lathe('clay', [(0.2, 0.73), (0.21, 0.76), (0.05, 0.8), (0.04, 0.83)], 14, tint=(0.18, 0.08, 0.045), caps=(False, True))


def p_basket_stack(m):
    w.basket(m, 0.42, 0.42, full=(0.42, 0.33, 0.13), sides=20)
    w.basket(m, 0.33, 0.34, (0.03, 0.42, 0.0), sides=18, tint=(0.8, 0.72, 0.6), full=(0.5, 0.44, 0.3))
    w.basket(m, 0.26, 0.28, (-0.03, 0.78, 0.02), sides=16, tint=(1.0, 0.95, 0.85))
    m.lathe(SAWALI, [(0.27, 1.06), (0.18, 1.11), (0.0, 1.14)], 16, (-0.03, 0, 0.02), tint=(0.9, 0.82, 0.7), caps=(False, False))


def p_rice_mortar(m):
    """A mortar cut from a trunk, with two pestles."""
    m.lathe(PLANK, [(0.30, 0), (0.31, 0.06), (0.2, 0.18), (0.19, 0.26), (0.31, 0.42), (0.33, 0.58), (0.28, 0.6), (0.2, 0.46), (0.0, 0.38)], 18, tint=(0.75, 0.62, 0.5), caps=(False, False))
    m.lathe(PAINT, [(0.21, 0.5), (0.0, 0.53)], 12, tint=(0.5, 0.42, 0.24), caps=(False, False))
    stick(m, (0.05, 0.48, 0), (0.26, 0.8, 0.1), 0.045, 0.03, (0.95, 0.85, 0.72), 8)


def p_carabao_sled(m):
    """A sled of poles with bamboo sides, for sacks and stones."""
    for x in (-0.46, 0.46):
        stick(m, (x, 0.07, -1.15), (x, 0.07, 0.75), 0.06, tint=(0.75, 0.65, 0.55), sides=7)
        stick(m, (x, 0.07, 0.72), (x * 0.9, 0.42, 1.2), 0.055, 0.045, (0.75, 0.65, 0.55), 7)
        for z in (-0.95, -0.2, 0.5):
            stick(m, (x, 0.08, z), (x, 0.78, z), 0.035, sides=6, tint=(0.75, 0.65, 0.55))
        for y in (0.45, 0.72):
            cane(m, (x, y, -1.05), (x, y, 0.6), 0.026)
    stick(m, (-0.55, 0.38, 1.12), (0.55, 0.38, 1.12), 0.04, sides=6, tint=(0.75, 0.65, 0.55))
    w.deck(m, -0.46, 0.46, -1.1, 0.6, 0.2, 0.7, 'x', 0.16, (0.95, 0.85, 0.75), 0.03)
    for q, z in enumerate((-0.75, -0.2)):
        sd.pillow(m, 0.75, 0.3, 0.5, (0.02, 0.34, z), 0.1 * q, (0.6, 0.55, 0.42))


def p_drying_rack(m):
    """Sheaves of rice over bamboo rails."""
    for s in (-1, 1):
        cane(m, (s * 1.0, 0, -0.26), (s * 1.0, 1.88, 0.02), 0.03)
        cane(m, (s * 1.0, 0, 0.26), (s * 1.0, 1.88, -0.02), 0.03)
    for y in (0.95, 1.80):
        cane(m, (-1.1, y, 0), (1.1, y, 0), 0.026)
        n = (15, 8, 4)[coarse(m)]
        for q in range(n):
            x = -0.92 + 1.84 * q / (n - 1)
            c = np.array((1.9, 1.6, 0.95)) * (0.7 + 0.45 * rnd(q, y))
            for s in (1, -1):
                stick(m, (x, y + 0.05, 0), (x + 0.03, y - 0.5 - 0.1 * rnd(q, y, 3), s * 0.15), 0.025, 0.075 if n > 4 else 0.2, c, 6, COGON)


def p_fern_clump(m):
    for q in range(5):
        a = q * 1.257
        w.fern(m, 0.25 * math.cos(a), 0, 0.25 * math.sin(a), 0.42 + 0.12 * rnd(q, 1), q, (0.85, 1.0, 0.6))
    m.leaves(0, 0.35, 0, 0.42, 0.3, 26, (0.5, 0.66, 0.32), 2, size=0.42)


def wheel(m, at, r, wide, lugs):
    """A farm tyre with raised bars on a painted rim. Its axle runs along x."""
    k = coarse(m)
    R = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]])
    h = wide / 2
    m.lathe(RUBBER, [(r * 0.55, -h * 0.8), (r * 0.85, -h), (r * 0.94, -h * 0.75), (r * 0.94, h * 0.75), (r * 0.85, h), (r * 0.55, h * 0.8)], (26, 14, 9)[k], at, R, (0.04, 0.038, 0.036), caps=(False, False))
    for s in (1, -1):
        m.lathe(PAINT, [(r * 0.56, 0), (r * 0.5, -0.05), (r * 0.2, -0.06), (r * 0.16, 0.0), (0, 0.0)][::1], 18, (at[0] + s * h * 0.8, at[1], at[2]), R * np.array([[1], [1], [1]]) if s > 0 else np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]]), lin('#d9a42c') * 0.9, caps=(False, False))
    if k == 0:
        for q in range(lugs):
            for s in (1, -1):
                a = (q + 0.25 * s) / lugs * 2 * math.pi
                c, sn = math.cos(a), math.sin(a)
                T = np.array([[1, 0, 0], [0, c, -sn], [0, sn, c]]) @ w.turn_y(s * 0.6)
                m.box(RUBBER, h * 1.05, r * 0.10, r * 0.07, (at[0] + s * h * 0.5, at[1] + c * r * 0.95, at[2] + sn * r * 0.95), T, (0.05, 0.047, 0.044))


def p_farm_tractor(m):
    """A small field tractor with a canopy, muddy to the axles. Its nose points to +z."""
    red, dirt = lin('#a3301f'), np.array((0.12, 0.085, 0.055))
    for x in (-0.66, 0.66):
        wheel(m, (x, 0.62, -0.95), 0.62, 0.32, 15)
        wheel(m, (x * 0.88, 0.36, 1.08), 0.36, 0.2, 13)
    m.box(METAL, 0.34, 0.34, 2.0, (0, 0.62, 0.0), tint=STEEL * 0.5, bevel=0.04)                 # gearbox and chassis
    m.tube(METAL, [(-0.62, 0.62, -0.95), (0.62, 0.62, -0.95)], 0.08, 9, STEEL * 0.5)
    m.tube(METAL, [(-0.56, 0.38, 1.08), (0, 0.5, 1.08), (0.56, 0.38, 1.08)], 0.05, 8, STEEL * 0.5)
    prof = [(-0.24, 0.72), (-0.27, 1.08), (-0.18, 1.2), (0.18, 1.2), (0.27, 1.08), (0.24, 0.72)]   # hood
    zs = [(0.18, 1.0, 0.0), (0.9, 0.98, -0.02), (1.38, 0.95, -0.05), (1.52, 0.86, -0.09)]
    V = [(x * s, 0.72 + (y - 0.72) * s + dy * (y > 0.8), z) for z, s, dy in zs for x, y in prof]
    n = len(prof)
    m.add(PAINT, V, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i)[::-1] for j in range(3) for i in range(n - 1)], tint=np.array([red * (0.75 + 0.3 * (v[1] > 0.9)) * (1 - 0.3 * rnd(v[0], v[2])) for v in V]))
    m.add(PAINT, V, [tuple(3 * n + i for i in range(n))[::-1], tuple(range(n))], tint=red * 0.6)
    m.box(si.DARK, 0.34, 0.36, 0.02, (0, 0.94, 1.525), tint=(0.02, 0.02, 0.02))                   # grille
    for q in range(6):
        m.box(METAL, 0.33, 0.014, 0.02, (0, 0.80 + q * 0.055, 1.54), tint=STEEL)
    for s in (1, -1):
        m.lathe(si.GLASS if hasattr(si, 'GLASS') else METAL, [(0.075, 0), (0.06, 0.03), (0, 0.04)], 12, (s * 0.24, 1.13, 1.46), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]]), (0.7, 0.68, 0.6), caps=(False, False))
        for q in range(3):
            m.box(si.DARK, 0.01, 0.03, 0.36, (s * 0.262, 0.86 + q * 0.07, 0.85), tint=(0.02, 0.02, 0.02))
        # mudguards over the rear wheels
        a = np.linspace(-0.25, 2.2, 8)
        P = [(0.62 + 0.70 * math.sin(t), -0.95 + 0.70 * math.cos(t)) for t in a]
        v = [(s * x, y, z) for y, z in P for x in (0.44, 0.84)] + [(s * x, y - 0.02, z) for y, z in P for x in (0.44, 0.84)]
        f = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2)[::s] for i in range(7)] + [(16 + 2 * i, 16 + 2 * i + 1, 16 + 2 * i + 3, 16 + 2 * i + 2)[::-s] for i in range(7)]
        m.add(PAINT, v, f, tint=np.array([red * 0.9] * 16 + [dirt * 0.5] * 16))
        for z in (-1.35, 0.0):
            m.tube(METAL, [(s * 0.52, 1.0 if z else 0.75, z), (s * 0.52, 2.18, z)], 0.022, 6, STEEL * 0.8)
        m.box(METAL, 0.3, 0.03, 0.5, (s * 0.36, 0.58, 0.05), tint=STEEL * 0.6)                    # footplates
    m.box(PAINT, 0.44, 0.08, 0.4, (0, 1.02, -0.72), tint=(0.03, 0.03, 0.032), bevel=0.03)         # seat
    m.box(PAINT, 0.42, 0.34, 0.07, (0, 1.24, -0.94), tint=(0.03, 0.03, 0.032), bevel=0.03)
    m.box(METAL, 0.2, 0.25, 0.3, (0, 0.86, -0.74), tint=STEEL * 0.5)
    m.tube(METAL, [(0, 1.05, 0.2), (0, 1.32, -0.18)], 0.02, 6, STEEL)
    c, sn = math.cos(0.95), math.sin(0.95)
    m.tube(RUBBER, [(0.19 * math.cos(t), 1.33 + 0.19 * math.sin(t) * c, -0.19 + 0.19 * math.sin(t) * sn) for t in np.linspace(0, 2 * math.pi, 15)], 0.014, 5, (0.03, 0.03, 0.03))
    m.tube(METAL, [(0.17, 1.1, 0.55), (0.17, 1.72, 0.55), (0.17, 1.80, 0.47)], 0.032, 8, (0.13, 0.08, 0.05))   # exhaust
    v = [(x, 2.2 + 0.08 * math.cos(x * 2.1) - 0.02 * abs(z + 0.65), z) for z in (-1.55, -0.65, 0.25) for x in np.linspace(-0.72, 0.72, 6)]
    f = [(j * 6 + i, (j + 1) * 6 + i, (j + 1) * 6 + i + 1, j * 6 + i + 1) for j in range(2) for i in range(5)]
    m.add(PAINT, v, f, tint=lin('#d8c9a4') * 0.8)
    m.add(PAINT, [(x, y - 0.025, z) for x, y, z in v], [q[::-1] for q in f], tint=lin('#d8c9a4') * 0.4)
    m.box(METAL, 0.8, 0.1, 0.1, (0, 0.5, -1.55), tint=STEEL * 0.5)                               # drawbar and plough
    for s in (-0.28, 0.28):
        m.add(METAL, [(s, 0.5, -1.6), (s + 0.16, 0.12, -1.66), (s - 0.04, 0.05, -1.5), (s - 0.06, 0.45, -1.5)], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=STEEL * 0.9)


PROPS = {
    'stone_wall': ('solid', p_stone_wall),
    'rice_stack': ('solid', p_rice_stack),
    'log_pile': ('solid', p_log_pile),
    'boulder': ('solid', p_boulder),
    'bamboo_fence': ('breaks', p_bamboo_fence),
    'clay_pot': ('breaks', p_clay_pot),
    'basket_stack': ('breaks', p_basket_stack),
    'rice_mortar': ('breaks', p_rice_mortar),
    'carabao_sled': ('scenery', p_carabao_sled),
    'drying_rack': ('plant', p_drying_rack),
    'fern_clump': ('plant', p_fern_clump),
    'farm_tractor': ('explodes', p_farm_tractor),
    'fuel_drums': ('explodes', w.p_fuel_drums),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    return w.stage_props(PROPS, TerracesModel, name, location, turn)


# ------------------------------------------------------------------ a whole block
def lights(data):
    warm = [1.0, 0.68, 0.36]
    spots = {'base': [(-3.1, 2.8, -4.4), (3.9, 2.8, -4.4)], 'dense-a': [(-1.5, 2.4, 0)], 'dense-c': [(1.5, 2.4, 3.0)]}
    return [dict(x=x, y=y, z=z, color=warm, power=28, reach=12) for x, y, z in spots.get(data['name'], [])]


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False):
    name = name or data.get('name', 'Block')
    plan = data.get('name', name)
    m = TerracesModel()
    half = (data['size'][0] / 2, data['size'][1] / 2)
    m.reach = half
    items = [i for i in data['items'] if i['w'] < 80]
    of = lambda *mats: [i for i in items if i['material'] in mats]
    seed = sum(map(ord, plan)) * 0.137 % 20
    stones = [i for i in of(STONE)]
    steps = [i for i in stones if i['h'] > 1 and min(i['w'], i['d']) > 1.2 and i['h'] < 2]
    flags = [i for i in stones if i['h'] <= 0.3]
    walls = [i for i in stones if i not in steps and i not in flags]
    feet = [i for i in steps if i['y'] < 1.2] + walls
    for i in of('eroded_mud'):
        ground(m, i, feet)
    for i in flags:
        verge(m, i, [f for f in feet if f in steps])
    for i in steps:
        above = [q for q in steps if abs(q['y'] - i['y'] - i['h']) < 0.1]
        terrace(m, i, above, steps, round(seed + i['x'] * 0.11 + i['z'] * 0.07, 3), half)
    for i in of('paddy_water_mud', RICE):
        top = i['y'] + i['h'] / 2
        upper = [q for q in steps if abs(q['y'] - q['h'] / 2 - top) < 0.12]
        if any(abs(i['x'] - q['x']) < 0.02 and abs(i['z'] - q['z']) < 0.02 and q['y'] > i['y'] for q in upper):
            continue
        if top < 0.8:                                                                # a field in the middle of the way
            a0, a1, b0, b1 = rim(i)
        paddy(m, i, upper, round(rnd(i['x'], i['y'], i['z']), 3), i['material'] == RICE)
    for i in walls:                                                                  # a free-standing wall
        x0, x1, z0, z1 = rim(i)
        long_x = i['w'] > i['d']
        terrace(m, i, [], [], seed + i['x'], (99, 99))
        lo = [(x0 + 0.3, i['y'] + i['h'] / 2 + 0.03, z0 + 0.3), (x1 - 0.3, i['y'] + i['h'] / 2 + 0.03, z0 + 0.3), (x1 - 0.3, i['y'] + i['h'] / 2 + 0.03, z1 - 0.3), (x0 + 0.3, i['y'] + i['h'] / 2 + 0.03, z1 - 0.3)]
        if min(i['w'], i['d']) > 0.7:
            m.add(GRASS, lo, [(3, 2, 1, 0)], tint=GREEN * (0.6, 0.7, 0.45))
    boxes, cones = [i for i in of('timber') if i['shape'] == 'box' and i['h'] > 1.2 and i['w'] < 5], [i for i in of(COGON) if i['shape'] != 'prism']
    posts = [i for i in of('timber') if i['shape'] == 'cylinder']
    used = set()
    under = lambda x, z: max([i['y'] + i['h'] / 2 for i in steps if abs(x - i['x']) < i['w'] / 2 and abs(z - i['z']) < i['d'] / 2], default=0.0)
    for b in boxes:
        mine = [p for p in posts if abs(p['x'] - b['x']) < b['w'] / 2 and abs(p['z'] - b['z']) < b['d'] / 2 and p['y'] < b['y']]
        used.update(id(p) for p in mine)
        house(m, b, mine, min(cones, key=lambda c: abs(c['x'] - b['x']) + abs(c['z'] - b['z'])), round(rnd(b['x'], b['z'], seed), 3), under)
    for i in of(COGON):
        if i['shape'] == 'prism':
            w.gable(m, i['w'], i['d'], i['h'], (i['x'], i['y'] - i['h'] / 2, i['z']), i['yaw'], round(rnd(i['x']), 3), COGON, (1.0, 0.93, 0.82), end=SAWALI, wall=0.35)
    rest = [p for p in posts if id(p) not in used]
    if plan == 'landmark':
        bridge(m, [i for i in of('timber') if i['shape'] == 'box' and i['h'] < 0.3], of('rope'), rest)
    else:
        for i in rest:
            stick(m, (i['x'], i['y'] - i['h'] / 2, i['z']), (i['x'], i['y'] + i['h'] / 2, i['z']), i['w'], i['top'] or None, (0.7, 0.62, 0.54), 8, seed=i['x'])
        for i in of('timber'):
            if i['shape'] != 'box' or i in boxes:
                continue
            x0, x1, z0, z1 = rim(i)
            if i['w'] > 25 and i['d'] > 1:
                w.high_walk(m, i, 0.6)
            elif i['w'] > 25:
                w.rail(m, x0, i['z'], x1, i['z'], i['y'] - i['h'] / 2, i['h'] - 0.04, 2.0)
            elif i['d'] > 5:                                                          # plates and rafters of the shed
                for z in (z0 + 0.3, i['z'], z1 - 0.3):
                    stick(m, (x0, i['y'], z), (x1, i['y'], z), 0.09, sides=6, tint=(0.66, 0.58, 0.5))
                if coarse(m) < 2:
                    for x in np.arange(x0 + 0.4, x1, 2.6):
                        stick(m, (x, i['y'] + 0.1, z0 + 0.1), (x, i['y'] + 0.1, z1 - 0.1), 0.06, sides=5, tint=(0.62, 0.55, 0.47))
            else:                                                                     # two logs and planks across the lane
                w.deck(m, x0, x1, z0, z1, i['y'] + i['h'] / 2, 0.4, 'z', tint=(0.9, 0.82, 0.72))
                for z in (z0 + 0.3, z1 - 0.3):
                    stick(m, (x0, i['y'] - 0.12, z), (x1, i['y'] - 0.12, z), 0.12, sides=7, tint=(0.62, 0.54, 0.46))
                for z in (z0 + 0.05, z1 - 0.05):
                    w.rail(m, x0 + 0.1, z, x1 - 0.1, z, i['y'] + i['h'] / 2, 0.95, 2.6)
    for i in of('stream'):
        stream(m, i, None, half)
    if data['role'] != 'edge':
        k = coarse(m)
        g = np.random.default_rng(sum(map(ord, plan)) + 1)
        free = lambda x, z, r: not any(abs(x - b['x']) < b['w'] / 2 + r and abs(z - b['z']) < b['d'] / 2 + r for b in feet + of('stream'))
        for q in range((130, 50, 0)[k]):                                              # tufts and ferns at the foot of the walls
            x, z = g.uniform(-half[0] + 0.6, half[0] - 0.6), g.uniform(-half[1] + 0.6, half[1] - 0.6)
            if free(x, z, 0.15) and not free(x, z, 0.75):
                w.fern(m, x, 0.05, z, g.uniform(0.22, 0.42), q * 0.7, np.array((0.8, 0.95, 0.5)) * g.uniform(0.7, 1.1))
            elif k == 0 and q % 3 == 0 and free(x, z, 0.3):
                w.boulder(m, (x, 0.0, z), g.uniform(0.06, 0.16), q, KARST, 0.6, (0.8, 0.8, 0.76), 0)
        top = sorted(steps, key=lambda q: -q['y'])[:4]                                 # bamboo behind the highest fields
        for q, i in enumerate(top[:2]):
            x0, x1, z0, z1 = rim(i)
            y = i['y'] + i['h'] / 2
            cx, cz = (x0 + 0.7 if i['x'] < 0 else x1 - 0.7), (z0 + 0.8 if q % 2 else z1 - 0.8)
            if not any(math.hypot(cx - b['x'], cz - b['z']) < 3.2 for b in boxes):
                bamboo(m, cx, cz, y, q + seed)
    for l in lights(data):
        w.lamp(m, l)
        if plan.startswith('dense'):
            cane(m, (l['x'], 0, l['z']), (l['x'], l['y'] + 0.4, l['z']), 0.03, plain=True)
    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = TerracesModel()
        for p in data.get('props', []) + [dict(v, id=v['kind']) for v in data.get('vehicles', [])]:
            if p['id'] in PROPS:
                q.push(p['x'], p['y'], p['z'], p['yaw'])
                PROPS[p['id']][1](q)
                q.pop()
        if q.parts:
            q.objects(f'{name} props', root)
    return root


def stopper(m, spans, h):
    """A high dry-stone wall closes the way."""
    for n, (x0, x1) in enumerate(spans):
        i = dict(x=(x0 + x1) / 2, z=-15.5, y=h / 2, w=x1 - x0, h=h, d=0.95)
        terrace(m, i, [], [], 0.7 + n + x1, (99, 99))
        m.add(GRASS, [(x0 + 0.3, h + 0.03, -15.75), (x1 - 0.3, h + 0.03, -15.75), (x1 - 0.3, h + 0.03, -15.25), (x0 + 0.3, h + 0.03, -15.25)], [(3, 2, 1, 0)], tint=GREEN * (0.6, 0.7, 0.45))


def horizon(m, k):
    """Mountains cut into steps from the valley to the clouds, forest on their tops."""
    n = (240, 96, 40)[k]
    a = np.arange(n) / n * 2 * math.pi
    radii = {0: [84, 94, 104, 114, 125, 137, 150, 164, 180, 198, 218, 242, 270, 304, 345, 395, 455, 530, 620, 730, 860, 1010], 1: [84, 104, 125, 150, 180, 218, 270, 345, 455, 620, 860, 1010], 2: [84, 130, 200, 330, 600, 1010]}[k]
    V, C, F = [], [], []
    ridge = 0.55 + 0.25 * np.sin(2 * a + 0.8) + 0.18 * np.sin(5 * a + 2.0) + 0.10 * np.sin(11 * a + 0.5)

    def level(r, i):
        t = max(0, (r - 84) / 926)
        x, z = math.sin(a[i]) * r, math.cos(a[i]) * r
        h = 260 * t ** 0.85 * ridge[i] + 34 * (w.noise(x * 0.012, 1.0, z * 0.012) - 0.45) * min(1, t * 6) + 14 * t
        return max(-0.4, float(h))
    rows = []
    for j, r in enumerate(radii):
        P = []
        for i in range(n):
            rr = r / max(abs(math.cos(a[i])), abs(math.sin(a[i]))) if j < 3 else r
            h = level(rr, i)
            step = 1.7 if r < 200 else 3.4 if r < 400 else 7.0
            P.append((math.sin(a[i]) * rr, h, math.cos(a[i]) * rr, math.floor(h / step) * step, step, r))
        rows.append(P)
    fields = [np.array(c) for c in ((0.105, 0.150, 0.045), (0.075, 0.125, 0.035), (0.135, 0.165, 0.055), (0.16, 0.18, 0.17), (0.12, 0.14, 0.13))]
    for j in range(len(radii) - 1):                                                   # a flat field, then a wall up to the next
        for i in range(n):
            q = (i + 1) % n
            A, B, C2, D = rows[j][i], rows[j][q], rows[j + 1][q], rows[j + 1][i]
            r = A[5]
            far = min(1, r / 900)
            wild = A[3] > 95 + 40 * math.sin(i * 0.2) or r > 640
            hue = fields[int(rnd(i // 5, j) * 5)] if not wild else np.array((0.045, 0.075, 0.028)) * (0.7 + 0.6 * rnd(i, j))
            hue = hue * (1 - far * 0.55) + np.array((0.20, 0.25, 0.27)) * far * 0.55
            y0, y1 = (A[3], B[3], C2[3], D[3]) if not wild else (A[1], B[1], C2[1], D[1]), None
            b = len(V)
            edge = 0.86 if not wild else 1.0
            e0, e1 = [(np.array((A[0], 0, A[2])) * (1 - edge) + np.array((D[0], 0, D[2])) * edge), (np.array((B[0], 0, B[2])) * (1 - edge) + np.array((C2[0], 0, C2[2])) * edge)]
            V += [(A[0], y0[0], A[2]), (B[0], y0[1], B[2]), (e1[0], y0[1] if not wild else y0[2], e1[2]), (e0[0], y0[0] if not wild else y0[3], e0[2])]
            C += [hue] * 4
            F.append((b + 3, b + 2, b + 1, b))
            if not wild:
                b = len(V)
                V += [(e0[0], y0[0], e0[2]), (e1[0], y0[1], e1[2]), (C2[0], y0[2], C2[2]), (D[0], y0[3], D[2])]
                C += [(np.array((0.115, 0.11, 0.09)) * (0.7 + 0.5 * rnd(i, j, 3))) * (1 - far * 0.55) + np.array((0.20, 0.25, 0.27)) * far * 0.55] * 4
                F.append((b + 3, b + 2, b + 1, b))
    m.add(si.TOWER, V, F, tint=np.array(C))
    if k < 2:                                                                         # a plain slope under the steps, so no sky shows between them
        flat = [p for P in rows for p in P]
        far = [min(1, p[5] / 900) * 0.55 for p in flat]
        m.add(si.TOWER, [(p[0], p[1] - p[4] * 1.15, p[2]) for p in flat], [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)[::-1] for j in range(len(rows) - 1) for i in range(n)],
              tint=np.array([np.array((0.075, 0.09, 0.05)) * (1 - e) + np.array((0.20, 0.25, 0.27)) * e for e in far]), smooth=True)
    if k < 2:
        g = np.random.default_rng(3)
        for q in range(46 if k == 0 else 20):                                          # small houses among the fields
            t, r = g.uniform(0, 6.28), g.uniform(110, 300)
            i = int(t / (2 * math.pi) * n) % n
            y = level(r, i)
            x, z, s = math.sin(t) * r, math.cos(t) * r, g.uniform(2.4, 3.2)
            m.box(si.TOWER, s, 5, s, (x, y - 0.3, z), tint=(0.10, 0.075, 0.055), skip=('-y',))
            m.lathe(si.TOWER, [(s * 1.05, y + 1.6), (0.1, y + 5.6)], 6, (x, 0, z), tint=np.array((0.20, 0.155, 0.095)) * g.uniform(0.7, 1.2), caps=(False, False))
            for e in range(3):
                b = g.uniform(0, 6)
                sd.ball(m, si.TOWER, g.uniform(1.6, 3.4), (x + 7 * math.cos(b), y + 1.5, z + 7 * math.sin(b)), np.array((0.055, 0.09, 0.03)) * g.uniform(0.7, 1.2), sides=6)


MODEL = 'TerracesModel'
GROUND = MUD
SHEET = dict(
    title='TERRACES', under='Two times of day in the rice country: a misty morning, and a storm over the valley.',
    times=dict(misty_morning='Low sun through valley fog, fields like mirrors', storm='Dark cloud, rain and lightning'),
    layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32), ('crossing-b', -16, 64)],
    views=dict(wide=((-46, -54, 34), (0, 6, 4), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), bridge=((-14, -10, 1.8), (6, 1, 7.0), 22)),
    gain=dict(storm=0.5), close_time='misty_morning', close=[
        ('Fitted stones, ferns, a lip of grass', (-13.5, 27, 1.7), (-22, 24, 1.4), 30), ('A house on four posts', (-14, 36, 3.0), (-28, 41, 7.5), 30), ('The stream under the bridge', (-6, -8, 1.7), (0, 2, 0.0), 26)],
)

if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'terraces')
