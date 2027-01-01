"""SABIT Binondo: the painted gate, the bridges and the Chinese shop signs.

Used by sabit_binondo.py, in the game's axes: metres, Y up, north is -Z. Everything stays round the boxes of the plan
(blockout/modules.json), so cover, hook points and collision still fit. Three texture sets go with it, all made by
generate_binondo_textures.py: sign_board (a picture of 22 signs), gate_paint (bands) and bridge_steel (riveted plate).
The raised letters of the gate are outlines in binondo_glyphs.json, taken from Ma Shan Zheng and Noto Serif TC (SIL Open Font License).
"""
import json
import math
import os

import numpy as np

SIGN, GATE, STEEL = 'sign_board', 'gate_paint', 'bridge_steel'
TILES, STONE, METAL, PAINT = 'glazed_tile', 'viaduct_concrete', 'metal', 'paint'
GLOW, GLOW_RED = 'glow', 'glow_red'
I3 = np.eye(3)
GOLD, IRON, DARK = (0.62, 0.38, 0.10), (0.035, 0.037, 0.04), (0.012, 0.018, 0.03)
ROWS = {'beam': (0, 320), 'second': (320, 576), 'fret': (576, 704), 'petal': (704, 896), 'lattice': (896, 1280), 'red': (1280, 2048)}
GRANITE = (0.80, 0.78, 0.74)
_glyphs = {}


def turn_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def turn_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def _frame(a, b, up=(0, 1, 0)):
    """Middle, length and turn of a bar from a to b: its own x runs along it."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    x = b - a
    n = np.linalg.norm(x)
    x = x / n
    z = np.cross(x, up if abs(np.dot(x, up)) < 0.95 else (1, 0, 0))
    z /= np.linalg.norm(z)
    return (a + b) / 2, n, np.stack([x, np.cross(z, x), z], 1)


def glyph(ch):
    if not _glyphs:
        _glyphs.update(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'binondo_glyphs.json'))))
    return _glyphs[ch]


def letters(m, words, size, at, turn=I3, down=False, step=1.12, tint=(0.92, 0.60, 0.17)):
    """Raised letters in gold leaf looking along the frame's +z. Leaf is laid on matt, so it stays bright when nothing shines on it."""
    was = getattr(m, 'dear', False)
    m.dear = was or getattr(m, 'level', 0) < 2                   # thinned out last: a sign without its words is a blank board
    for n, ch in enumerate(words):
        v, f = glyph(ch)
        o = (n - (len(words) - 1) / 2) * step * size
        m.add(PAINT, [(x * size + (0 if down else o), y * size - (o if down else 0), 0) for x, y in v], [tuple(q) for q in f], at, turn, tint)
    m.dear = was


FACES = (((0, 1, 2), 1), ((0, 1, 2), -1), ((0, 2, 1), 1), ((0, 2, 1), -1), ((2, 1, 0), 1), ((2, 1, 0), -1))      # along, across, out


def panel_box(m, mat, size, at, turn, tint, uv_of, skip=()):
    """A box whose every side gets its own piece of the picture. uv_of(along 0-1, across 0-1, length, width) with the longer side along."""
    s = np.asarray(size, float) / 2
    for (i, j, k), sg in FACES:
        if ('+' if sg > 0 else '-') + 'xyz'[k] in skip:
            continue
        a, b = (i, j) if s[i] >= s[j] else (j, i)
        v, uv = [], []
        for p, q in ((0, 0), (1, 0), (1, 1), (0, 1)):
            c = np.zeros(3)
            c[a], c[b], c[k] = (p * 2 - 1) * s[a], (q * 2 - 1) * s[b], sg * s[k]
            v.append(c)
            uv.append(uv_of(p, q, 2 * s[a], 2 * s[b]))
        n = np.cross(v[1] - v[0], v[2] - v[0])
        f = (0, 1, 2, 3) if n[k] * sg > 0 else (3, 2, 1, 0)
        m.add(mat, v, [f], at, turn, tint, uv)


# ------------------------------------------------------------------ steel
def plate(m, w, h, d, at, turn=I3, tint=1.0, rivets=True, skip=()):
    """Riveted plate: the rivet rows run along each side's upper edge. Without rivets it shows the plain part of the picture."""
    at = np.asarray(at, float)
    off = float(np.abs(np.sin(at @ (12.9, 78.2, 37.7)) * 43758.5) % 1)

    def uv(p, q, long, wide):
        top = 1.0 if rivets and wide > 0.09 else 0.80 - 0.4 * off
        return off + p * long / 2, top - (1 - q) * min(wide, 1.6 if rivets else 0.9) / 2
    panel_box(m, STEEL, (w, h, d), at, turn, (tint,) * 3, uv, skip)


def bar(m, a, b, wide, thick, tint=0.92, up=(0, 1, 0), rivets=False):
    at, n, R = _frame(a, b, up)
    plate(m, n, wide, thick, at, R, tint, rivets, skip=('-x', '+x'))


def sweep(m, path, rects, tint=0.95):
    """Plates that follow a curve in the y-z plane. path: (z, y). rects: (x0, x1, n0, n1), n upwards from the curve."""
    path = np.asarray(path, float)
    t = np.gradient(path, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    nrm = np.stack([-t[:, 1], t[:, 0]], 1)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]) / 2
    for x0, x1, n0, n1 in rects:
        ring = [(x0, n0), (x1, n0), (x1, n1), (x0, n1)]
        for k in range(4):
            (xa, na), (xb, nb) = ring[k], ring[(k + 1) % 4]
            wide = math.hypot(xb - xa, nb - na) / 2
            v, uv = [], []
            for j, (p, n) in enumerate(zip(path, nrm)):
                for (x, q, w) in ((xa, na, wide if k != 3 else 0), (xb, nb, 0 if k != 3 else wide)):
                    c = p + n * q
                    v.append((x, c[1], c[0]))
                    uv.append((run[j], 1 - w))
            f = [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(len(path) - 1)]
            q = np.array([v[i] for i in f[len(f) // 2]])
            out = np.cross(q[1] - q[0], q[2] - q[0])
            mid = path[len(path) // 2] + nrm[len(path) // 2] * (n0 + n1) / 2
            if out @ (q.mean(0) - np.array([(x0 + x1) / 2, mid[1], mid[0]])) < 0:
                f = [g[::-1] for g in f]
            m.add(STEEL, v, f, tint=(tint,) * 3, uv=uv)


def lattice_girder(m, x0, x1, y, z, h, d, pitch=0.62):
    """Four angles joined by zigzag flats."""
    n = max(2, round((x1 - x0) / pitch))
    for sy in (-1, 1):
        for sz in (-1, 1):
            plate(m, x1 - x0, 0.10, 0.018, ((x0 + x1) / 2, y + sy * (h / 2 - 0.05), z + sz * d / 2), tint=0.95)
            plate(m, x1 - x0, 0.018, 0.10, ((x0 + x1) / 2, y + sy * h / 2, z + sz * (d / 2 - 0.05)), tint=0.90)
    for k in range(n):
        a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        s = 1 if k % 2 else -1
        for e in (-1, 1):
            bar(m, (a, y - s * (h / 2 - 0.05), z + e * d / 2), (b, y + s * (h / 2 - 0.05), z + e * d / 2), 0.055, 0.014)
            bar(m, (a, y + e * h / 2, z - s * (d / 2 - 0.05)), (b, y + e * h / 2, z + s * (d / 2 - 0.05)), 0.014, 0.055)


def globe(m, at, r=0.15):
    """An old street globe on its cup."""
    x, y, z = at
    m.lathe(GLOW, [(0.05, -r * 0.95), (r * 0.8, -r * 0.6), (r, 0), (r * 0.8, r * 0.6), (0.0, r)], 9, at, I3, (1.0, 0.80, 0.52), caps=(False, False))
    m.lathe(METAL, [(0.03, -r - 0.10), (0.09, -r - 0.02), (0.10, -r * 0.72)], 8, at, I3, IRON)


def arch_bridge(m):
    """The steel tied arch over the estero: x -22 to -10, seen from the plan's own numbers."""
    rise = lambda z: 8.2 * (1 - (z / 9.6) ** 2)
    path = [(z, rise(z)) for z in np.linspace(-9.62, 9.62, 31)]
    at_z = [-6.4 + 1.6 * k for k in range(9)]
    for x in (-22.0, -10.0):
        into = 1 if x < -16 else -1                              # towards the road
        sweep(m, path, [(x - 0.27, x + 0.27, 0.26, 0.30), (x - 0.20, x - 0.165, -0.26, 0.26), (x + 0.165, x + 0.20, -0.26, 0.26), (x - 0.27, x + 0.27, -0.30, -0.26)])
        for z in np.arange(-8.0, 8.01, 1.6):                     # splice plates on the webs, a stiffener between the flanges
            a = math.atan2(-2 * 8.2 * z / 9.6 ** 2, 1)
            R = turn_x(-a)
            for s in (-1, 1):
                plate(m, 0.022, 0.50, 0.50, (x + s * 0.213, rise(z), z), R, 0.88)
                plate(m, 0.05, 0.50, 0.025, np.array([x + s * 0.225, rise(z + 0.42), z + 0.42]), turn_x(-math.atan2(-2 * 8.2 * (z + 0.42) / 9.6 ** 2, 1)), 0.92, False)
        for z in at_z:                                           # hangers: two flanges and a web, with gussets at both ends
            y1 = rise(z) - 0.28
            for s in (-1, 1):
                plate(m, 0.014, y1, 0.13, (x + s * 0.06, y1 / 2, z), tint=0.95)
            plate(m, 0.11, y1, 0.012, (x, y1 / 2, z), tint=0.86, rivets=False)
            for s in (-1, 1):
                plate(m, 0.016, 0.42, 0.40, (x + s * 0.078, 0.24, z), tint=0.9)
        plate(m, 0.16, 0.05, 18.0, (x, 1.03, 0), tint=0.98)      # the railing: channel, foot rail and crossed flats
        plate(m, 0.05, 0.10, 18.0, (x, 0.95, 0), tint=0.9, rivets=False)
        plate(m, 0.06, 0.08, 17.4, (x, 0.22, 0), tint=0.9, rivets=False)
        for z in np.arange(-6.4, 6.39, 0.8):
            for a, b in ((0.26, 0.92), (0.92, 0.26)):
                bar(m, (x, a, z), (x, b, z + 0.8), 0.045, 0.012, up=(1, 0, 0))
        for z in (-9.0, 9.0):
            plate(m, 0.16, 1.05, 0.16, (x, 0.52, z), tint=0.9)
        for sz in (-1, 1):                                       # the arch stands on a shoe on a block of stone
            m.box(STONE, 1.05, 0.34, 1.25, (x, 0.17, sz * 9.62), I3, GRANITE, bevel=0.03, skip=('-y',))
            plate(m, 0.80, 0.07, 0.95, (x, 0.375, sz * 9.62), tint=0.8)
            for s in (-1, 1):
                plate(m, 0.03, 0.55, 0.60, (x + s * 0.24, 0.62, sz * 9.50), tint=0.85)
        # the edge of the deck, seen from the canal
        e = x - into * 0.42
        plate(m, 0.03, 0.80, 12.9, (e, -0.42, 0), tint=0.95)
        for y in (-0.03, -0.81):
            plate(m, 0.20, 0.025, 12.9, (e, y, 0), tint=0.9)
        for z in np.arange(-6.4, 6.41, 1.6):
            plate(m, 0.09, 0.76, 0.02, (e - into * 0.05, -0.42, z), tint=0.88, rivets=False)
        plate(m, 0.24, 0.16, 12.8, (x, 0.08, 0), tint=0.8, rivets=False)
        for z in (-4.8, 4.8):                                    # lamps on arms
            y = 3.35
            m.tube(METAL, [(x + into * 0.06, y - 0.35, z), (x + into * 0.22, y - 0.12, z), (x + into * 0.42, y - 0.12, z), (x + into * 0.50, y - 0.02, z)], 0.02, 5, IRON)
            globe(m, (x + into * 0.50, y + 0.22, z))
    for z in np.arange(-5.6, 5.61, 1.6):                         # floor beams
        plate(m, 12.4, 0.42, 0.16, (-16, -0.70, z), tint=0.7)
    for z in (-6.42, 6.42):                                      # joint in the road at both ends
        for s in (-0.07, 0.07):
            m.box(METAL, 12.8, 0.03, 0.10, (-16, 0.006, z + s), I3, (0.16, 0.15, 0.14), skip=('-y',))
    for z, y, h in ((-3.2, 7.1, 0.40), (3.2, 7.1, 0.40), (0.0, 8.16, 0.34)):
        lattice_girder(m, -21.8, -10.2, y, z, h, 0.36)
        for x, s in ((-21.8, 1), (-10.2, -1)):                   # knees
            plate(m, 0.55, 0.50, 0.016, (x + s * 0.24, y - 0.02, z), tint=0.88)
            bar(m, (x, y - 1.05, z), (x + s * 1.05, y - h / 2, z), 0.12, 0.05, rivets=False)
    for s in (-1, 1):                                            # crossed flats in the crown
        for x0, x1 in ((-21.7, -16), (-16, -10.3)):
            bar(m, (x0, 8.12, 0), (x1, 7.20, s * 3.2), 0.09, 0.02)
            bar(m, (x1, 8.12, 0), (x0, 7.20, s * 3.2), 0.09, 0.02)
        F = turn_y(0 if s > 0 else math.pi)                      # its name, cast: Moon River Bridge
        m.box(METAL, 2.1, 0.56, 0.05, (-16, 7.1, s * 3.44), F, (0.05, 0.075, 0.07), bevel=0.012)
        for y in (-0.245, 0.245):
            m.box(METAL, 2.0, 0.025, 0.02, (-16, 7.1 + y, s * 3.475), I3, GOLD)
        letters(m, '月河橋', 0.38, (-16, 7.1, s * 3.47), F, step=1.45)


def stone_bridge(m):
    """The footbridge: a low masonry arch with a balustrade. x 13.6 to 18.4."""
    dark = tuple(0.72 * g for g in GRANITE)
    zs = np.linspace(-5.7, 5.7, 15)
    under = lambda z: -0.62 - 1.0 * (abs(z) / 5.7) ** 2.2
    for x, s in ((13.6, -1), (18.4, 1)):
        o = x + s * 0.02
        v = [(o, y, z) for z in zs for y in (under(z), 0.02)]
        f = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(zs) - 1)]
        m.add(STONE, v, f if s < 0 else [q[::-1] for q in f], tint=dark)
        for k in range(len(zs) - 1):                             # the ring of cut stones
            z = (zs[k] + zs[k + 1]) / 2
            a = math.atan2(under(zs[k + 1]) - under(zs[k]), zs[k + 1] - zs[k])
            L = math.hypot(zs[k + 1] - zs[k], under(zs[k + 1]) - under(zs[k]))
            g = 0.86 + 0.14 * math.sin(k * 5.1 + x)
            m.box(STONE, 0.10, 0.30, L * 0.965, (x + s * 0.03, under(z) + 0.15, z), turn_x(-a), tuple(g * q for q in GRANITE), bevel=0.012)
        m.box(STONE, 0.42, 0.12, 12.8, (x - s * 0.13, 0.06, 0), I3, GRANITE, bevel=0.015, skip=('-y',))
        c = x - s * 0.13
        for k in range(8):                                       # posts with round heads, and carved panels between
            z = -6.3 + 1.8 * k
            m.box(STONE, 0.24, 0.98, 0.24, (c, 0.55, z), I3, GRANITE, bevel=0.02, skip=('-y',))
            m.lathe(STONE, [(0.09, 0.0), (0.07, 0.04), (0.12, 0.10), (0.135, 0.18), (0.10, 0.27), (0.0, 0.32)], 9, (c, 1.04, z), I3, GRANITE, caps=(False, False))
            if k < 7:
                m.box(STONE, 0.12, 0.50, 1.56, (c, 0.37, z + 0.9), I3, tuple(0.9 * g for g in GRANITE), skip=('-y', '-z', '+z'))
                m.box(STONE, 0.16, 0.10, 1.56, (c, 0.86, z + 0.9), I3, GRANITE, bevel=0.02, skip=('-z', '+z'))
                for y in (0.17, 0.57):
                    m.box(STONE, 0.15, 0.07, 1.56, (c, y, z + 0.9), I3, GRANITE, skip=('-z', '+z'))
                for q in (0.6, 1.2):
                    m.lathe(STONE, [(0.045, 0.0), (0.06, 0.09), (0.045, 0.20)], 5, (c, 0.61, z + q), I3, GRANITE, caps=(False, False))
    v = [(x, under(z), z) for z in zs for x in (13.6, 18.4)]
    m.add(STONE, v, [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(zs) - 1)], tint=tuple(0.6 * q for q in dark))


def pipe_bridge(m):
    """The high way across the block: a riveted trough on posts, water mains slung below. x -16 to 16."""
    plate(m, 32, 0.05, 2.9, (0, 6.975, 0), tint=0.80, rivets=False, skip=('-x', '+x'))
    for s in (-1, 1):
        plate(m, 32, 1.24, 0.03, (0, 7.36, s * 1.45), tint=0.97, skip=('-x', '+x'))
        plate(m, 32, 0.03, 0.22, (0, 7.99, s * 1.45), tint=0.95, skip=('-x', '+x'))
        plate(m, 32, 0.03, 0.26, (0, 6.735, s * 1.45), tint=0.88, skip=('-x', '+x'))
        for x in np.arange(-15.2, 15.21, 1.6):
            for q in (-1, 1):
                plate(m, 0.018, 1.20, 0.085, (x, 7.36, s * 1.45 + q * 0.055), tint=0.9, rivets=False)
    for x in np.arange(-15.2, 15.21, 3.2):
        plate(m, 0.14, 0.22, 2.7, (x, 6.83, 0), tint=0.75, rivets=False)
    for z, r in ((-0.62, 0.20), (0.02, 0.12), (0.55, 0.16)):
        m.tube(PAINT, [(-16, 6.42, z), (16, 6.42, z)], r, 10, (0.10, 0.16, 0.15) if r > 0.18 else (0.20, 0.07, 0.04) if r < 0.13 else (0.17, 0.18, 0.18))
        for x in np.arange(-13.6, 13.7, 5.44):
            m.lathe(METAL, [(r + 0.055, -0.045), (r + 0.055, 0.045)], 10, (x + z, 6.42, z), np.array([[0, 1, 0], [1, 0, 0], [0, 0, -1.0]]), (0.16, 0.15, 0.14))
        for x in np.arange(-15.2, 15.21, 3.2):
            m.box(METAL, 0.05, 0.50, 0.02, (x, 6.52, z + r + 0.015), I3, IRON)
            m.box(METAL, 0.05, 0.02, 2 * r + 0.05, (x, 6.42 - r - 0.012, z), I3, IRON)
    for x in (-7.2, 7.2):
        for z in (-1.4, 1.4):
            for s in (-1, 1):
                plate(m, 0.20, 6.7, 0.018, (x, 3.35, z + s * 0.09), tint=0.95)
            plate(m, 0.016, 6.7, 0.17, (x, 3.35, z), tint=0.85, rivets=False)
            m.box(STONE, 0.55, 0.22, 0.55, (x, 0.11, z), I3, GRANITE, bevel=0.03, skip=('-y',))
            plate(m, 0.40, 0.03, 0.40, (x, 0.235, z), tint=0.8)
            for s in (-1, 1):
                bar(m, (x, 5.75, z), (x + s * 0.95, 6.72, z), 0.10, 0.05)
        for a, b in ((2.6, 6.5), (6.5, 2.6)):
            bar(m, (x, a, -1.35), (x, b, 1.35), 0.08, 0.02, up=(1, 0, 0))
        plate(m, 0.10, 0.16, 2.7, (x, 6.6, 0), tint=0.85)
        plate(m, 0.10, 0.14, 2.7, (x, 2.5, 0), tint=0.85)


# ------------------------------------------------------------------ the gate
def painted(m, row, w, h, d, at, turn=I3, tint=1.0, skip=()):
    """A beam with one of the painted bands along its long sides, plain red elsewhere."""
    a, b = ROWS[row]
    top, low = 1 - (a + 2) / 2048, 1 - (b - 2) / 2048

    def uv(p, q, long, wide):
        if row != 'red' and long > 0.6 and wide > min(h, d) * 0.8:
            return 0.25 + (p - 0.5) * long / 3.2, low + q * (top - low)
        return 0.1 + p * long / 3.2, 0.02 + q * min(0.32, wide / 3.2)
    panel_box(m, GATE, (w, h, d), at, turn, (tint,) * 3, uv, skip)


def horn(m, mat, pts, radii, sides=6, tint=(1, 1, 1), uv=(0.0625, 0.03)):
    """A tube that gets thinner or thicker along its way."""
    pts = np.asarray(pts, float)
    t = np.gradient(pts, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    side = np.cross(t[0], pts[-1] - pts[0] + (0.01, 0.02, 0.013))
    side /= max(np.linalg.norm(side), 1e-6)
    v, U, run = [], [], 0.0
    for j, p in enumerate(pts):
        x = side - t[j] * (side @ t[j])
        x /= np.linalg.norm(x)
        y = np.cross(t[j], x)
        run += np.linalg.norm(p - pts[j - 1]) if j else 0
        for i in range(sides + 1):
            a = i / sides * 2 * math.pi
            v.append(p + radii[j] * (math.cos(a) * x + math.sin(a) * y))
            U.append((uv[0] + uv[1] * math.cos(a), run / 2))
    s = sides + 1
    f = [(j * s + i, j * s + i + 1, (j + 1) * s + i + 1, (j + 1) * s + i) for j in range(len(pts) - 1) for i in range(sides)]
    m.add(mat, v, f, tint=tint, uv=U, smooth=True)
    for j, up in ((0, False), (len(pts) - 1, True)):
        if radii[j] > 0.02:
            ring = [j * s + i for i in range(sides)]
            m.add(mat, v, [tuple(ring if up else ring[::-1])], tint=tint, uv=U)


def tiled_roof(m, W, y0, y1, zi, zo):
    """Two concave slopes of barrel tile with corners that sweep up. W: half its length."""
    pitch = 0.25

    def at(x, s, up=0.0):
        t = max(0.0, (abs(x) - (W - 2.4)) / 2.4)
        z = zo + (zi - zo) * s + 0.20 * t ** 2 * (1 - s)
        y = y0 + (y1 - y0) * (0.55 * s + 0.45 * s * s) + 0.62 * t ** 2.3 * (1 - s) ** 1.4 + up
        return x + math.copysign(0.10 * t ** 2 * (1 - s), x), y, z
    S = np.linspace(0, 1, 5)
    ends = np.linspace(W - 2.4, W, 6)
    X = np.concatenate([-ends[::-1], np.linspace(-(W - 2.4), W - 2.4, max(3, round(W)))[1:-1], ends])
    n, k = len(X), len(S)
    n_ribs = int(W / pitch)
    for side in (1, -1):
        q = lambda p: (p[0] * side, p[1], p[2] * side)            # half a turn about the middle, so faces keep their outside
        v = [q(at(x, s)) for s in S for x in X]
        uv = [(x / 2.0, s * 0.55) for s in S for x in X]
        f = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(k - 1) for i in range(n - 1)]
        m.add(TILES, v, f, tint=(0.62, 0.60, 0.58), uv=uv, smooth=True)
        v = [q(at(x, s, -0.13)) for s in S for x in X]            # the red boards below
        m.add(GATE, v, [g[::-1] for g in f], tint=(0.75, 0.7, 0.7), uv=[(x / 3.2, 0.03 + s * 0.3) for s in S for x in X])
        v = [q(at(x, 0, h)) for x in X for h in (-0.13, 0.01)]
        m.add(GATE, v, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n - 1)], tint=(0.9, 0.9, 0.9), uv=[(x / 3.2, 0.1 + 0.04 * h) for x in X for h in (0, 1)])
        for r in range(-n_ribs, n_ribs):
            x = (r + 0.5) * pitch
            v, uv = [], []
            for s in S:
                c = np.array(at(x, s))
                for i in range(4):
                    a = math.pi * i / 3
                    v.append(q(c + (0.068 * math.cos(a), 0.012 + 0.075 * math.sin(a), 0)))
                    uv.append(((r + 0.5) / 8 - 0.035 * math.cos(a), s * 0.55))
            m.add(TILES, v, [(j * 4 + i, j * 4 + i + 1, (j + 1) * 4 + i + 1, (j + 1) * 4 + i)[::-1] for j in range(k - 1) for i in range(3)], tint=(0.95, 0.92, 0.90), uv=uv, smooth=True)
            c = np.array(at(x, 0))
            ring = [q(c + (0.082 * math.cos(a), 0.030 + 0.082 * math.sin(a), 0.022)) for a in np.arange(7) / 7 * 2 * math.pi]
            m.add(METAL, ring, [tuple(range(7))], tint=(0.42, 0.24, 0.07))                          # the round tile at the eave
            e = np.array(at(x + pitch / 2, 0))
            m.add(TILES, [q(e + d) for d in ((-0.085, 0.0, 0.012), (0.0, -0.115, 0.012), (0.085, 0.0, 0.012))], [(0, 1, 2)], tint=(0.9, 0.85, 0.8), uv=[(0.05, 0.1), (0.0625, 0.03), (0.075, 0.1)])
            a, b = np.array(at(x, 0.02, -0.17)), np.array(at(x, 0.62, -0.17))
            mid, L, R = _frame(q(a), q(b))
            painted(m, 'red', L, 0.07, 0.075, mid, R, 0.85, skip=('+x', '+y'))
        for ex in (-1, 1):                                       # ridges down the two ends, out past the corner and up
            x = ex * (W - 0.10)
            P = [q(np.array(at(x, s, 0.10))) for s in (1.0, 0.75, 0.5, 0.25, 0.0)]
            c = np.array(at(x, 0, 0.10))
            P += [q(c + (ex * 0.10, 0.10, 0.22)), q(c + (ex * 0.20, 0.30, 0.38)), q(c + (ex * 0.25, 0.52, 0.42))]
            horn(m, TILES, P, [0.11, 0.11, 0.11, 0.11, 0.105, 0.085, 0.055, 0.015], 6, (0.95, 0.9, 0.88))
            for s in (0.12, 0.30, 0.48):
                m.lathe(TILES, [(0.06, 0.0), (0.045, 0.08), (0.075, 0.15), (0.0, 0.26)], 6, q(np.array(at(x, s, 0.17))), I3, (0.9, 0.85, 0.8), caps=(False, False))
    for ex in (-1, 1):                                           # the gable boards
        x = ex * (W - 0.22)
        prof = [at(abs(x), s, -0.06) for s in S]
        v = [(x, p[1], p[2]) for p in prof] + [(x, p[1], -p[2]) for p in prof[::-1]]
        f = tuple(range(len(v)))
        m.add(GATE, v, [f if ex < 0 else f[::-1]], tint=(0.9, 0.9, 0.9), uv=[(p[2] / 3.2 + 0.4, 0.03 + (p[1] - y0) * 0.25) for p in v])
    # the main ridge, with a tail that curls up at each end and a pearl in the middle
    L = 2 * W - 0.5
    painted(m, 'fret', L, 0.26, 2 * zi - 0.16, (0, y1 + 0.13, 0))
    horn(m, TILES, [(-L / 2, y1 + 0.28, 0), (0, y1 + 0.28, 0), (L / 2, y1 + 0.28, 0)], [0.13] * 3, 8, (0.95, 0.9, 0.88))
    for ex in (-1, 1):
        c = np.array([ex * (L / 2 - 0.15), y1 + 0.24, 0])
        horn(m, TILES, [c + (ex * a, b, 0) for a, b in ((-0.25, 0.0), (0.05, 0.03), (0.27, 0.18), (0.33, 0.42), (0.22, 0.63), (0.02, 0.66), (-0.08, 0.53), (0.02, 0.44))],
             [0.17, 0.20, 0.18, 0.14, 0.11, 0.085, 0.06, 0.02], 7, (1.0, 0.92, 0.88))
        for a, b, g in ((0.43, 0.25, 0.5), (0.47, 0.50, 0.9), (0.30, 0.76, 1.5)):
            horn(m, METAL, [c + (ex * a, b, 0), c + (ex * (a + 0.16 * math.cos(g)), b + 0.16 * math.sin(g), 0)], [0.045, 0.004], 4, GOLD)


def brackets(m, y, x, reach):
    """One set of interlocking bracket arms on a beam, painted blue and green in turn."""
    blue, green, edge = (0.018, 0.065, 0.24), (0.015, 0.16, 0.105), (0.50, 0.42, 0.28)
    c = blue if round(x * 10) % 2 else green
    o = green if c is blue else blue
    m.box(PAINT, 0.24, 0.12, 0.24, (x, y + 0.06, 0), I3, o)
    for n in range(3):
        yy, out = y + 0.16 + 0.135 * n, reach * (0.42 + 0.29 * n)
        m.box(PAINT, 0.095, 0.10, 2 * out, (x, yy, 0), I3, c)
        for s in (-1, 1):
            m.box(PAINT, 0.097, 0.102, 0.03, (x, yy, s * (out - 0.01)), I3, edge)
            w = 0.62 - 0.08 * n
            m.box(PAINT, w, 0.085, 0.085, (x, yy + 0.02, s * out * 0.78), I3, o)
            for e in (-1, 1):
                m.box(PAINT, 0.11, 0.055, 0.12, (x + e * (w / 2 - 0.055), yy + 0.085, s * out * 0.78), I3, c)


def lantern(m, at, r=0.33):
    x, y, z = at                                                 # y: where the cord is tied
    m.tube(METAL, [(x, y, z), (x, y - 0.24, z)], 0.009, 3, IRON)
    c = (x, y - 0.24 - r * 0.86, z)
    prof = [(0.46, -0.80), (0.80, -0.55), (0.98, -0.20), (0.98, 0.20), (0.80, 0.55), (0.46, 0.80)]
    n = 12
    v = [(r * a * (1.0 if i % 2 else 0.93) * math.sin(i / n * 2 * math.pi), r * b, r * a * (1.0 if i % 2 else 0.93) * math.cos(i / n * 2 * math.pi)) for a, b in prof for i in range(n)]
    shade = np.array([[0.78 - 0.30 * abs(b)] * 3 for a, b in prof for i in range(n)]) * (0.95, 0.10, 0.06)
    m.add(GLOW_RED, v, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(5) for i in range(n)], c, I3, shade, smooth=True)
    for s in (-1, 1):
        m.lathe(METAL, [(0.50 * r, -0.05), (0.52 * r, 0.05)], 10, (x, c[1] + s * r * 0.84, z), I3, GOLD)
    m.lathe(PAINT, [(0.055, -0.36), (0.035, -0.06), (0.018, 0.0)], 6, (x, c[1] - r * 0.86, z), I3, (0.42, 0.03, 0.02))


def gate(m):
    """The painted gate over the road: x -23.2 to -8.8 between its columns, standing on z = -14.1."""
    m.push(-16, 0, -14.1)
    for sx in (-1, 1):
        x = sx * 7.2
        for w, h, y in ((1.16, 0.18, 0.09), (1.02, 0.16, 0.26), (0.92, 0.50, 0.59), (1.04, 0.12, 0.90), (1.12, 0.12, 1.02)):
            m.box(STONE, w, h, w, (x, y, 0), I3, tuple(g * (0.92 if w < 1 else 1.0) for g in GRANITE), bevel=0.025, skip=('-y',))
        for a in range(4):                                       # a sunk panel with a flower on each side of the base
            F = turn_y(a * math.pi / 2)
            m.lathe(STONE, [(0.17, 0.0), (0.15, 0.03), (0.06, 0.02), (0.0, 0.045)], 8, np.array([x, 0.59, 0]) + F @ (0, 0, 0.455), F @ turn_x(math.pi / 2), GRANITE, caps=(False, False))
        n, r = 18, 0.43                                          # the lacquered column; the red band goes up it, every other time upside down
        ys = [1.08 + 1.224 * k for k in range(6)]
        v = [(x + r * math.sin(i / n * 2 * math.pi), y, r * math.cos(i / n * 2 * math.pi)) for y in ys for i in range(n + 1)]
        nn = [(math.sin(i / n * 2 * math.pi), 0, math.cos(i / n * 2 * math.pi)) for y in ys for i in range(n + 1)]
        uv = [(i / n + 0.3 * sx, 0.36 if k % 2 else 0.01) for k in range(6) for i in range(n + 1)]
        s = n + 1
        m.add(GATE, v, [(j * s + i, j * s + i + 1, (j + 1) * s + i + 1, (j + 1) * s + i) for j in range(5) for i in range(n)], uv=uv, normal=nn)
        for y, h in ((1.13, 0.10), (5.42, 0.07), (5.96, 0.07)):
            m.lathe(METAL, [(r + 0.01, -h / 2), (r + 0.035, -h / 4), (r + 0.035, h / 4), (r + 0.01, h / 2)], n, (x, y, 0), I3, GOLD, caps=(False, False))
        a, b = ROWS['petal']                                     # a painted collar below the beams
        v = [(x + (r + 0.008) * math.sin(i / n * 2 * math.pi), y, (r + 0.008) * math.cos(i / n * 2 * math.pi)) for y in (5.45, 5.93) for i in range(n + 1)]
        m.add(GATE, v, [(i, i + 1, s + i + 1, s + i) for i in range(n)], uv=[(i / n * 0.75, 1 - q / 2048) for q in (b - 3, a + 3) for i in range(n + 1)], smooth=True)
        for sz in (-1, 1):                                       # a couplet on each column: 'sun and moon share their light', 'hills and waters have feeling'
            F, z = turn_y(0 if sz > 0 else math.pi), sz * 0.47
            m.box(PAINT, 0.50, 2.95, 0.05, (x, 3.45, z), I3, DARK, bevel=0.012)
            for e in (-1, 1):
                m.box(METAL, 0.035, 2.95, 0.03, (x + e * 0.232, 3.45, z + sz * 0.02), I3, GOLD)
                m.box(METAL, 0.50, 0.035, 0.03, (x, 3.45 + e * 1.457, z + sz * 0.02), I3, GOLD)
            letters(m, '日月同光' if sx * sz > 0 else '山水有情', 0.41, (x, 3.45, z + sz * 0.032), F, down=True, step=1.62)
            for y in (2.3, 4.6):
                m.box(METAL, 0.10, 0.06, 0.10, (x, y, z - sz * 0.05), I3, GOLD)
        for k, (w, h) in enumerate(((1.35, 0.16), (0.95, 0.16), (0.55, 0.16))):      # carved brackets in the corners under the beam
            painted(m, 'fret', w, h, 0.16, (sx * (6.78 - w / 2), 6.02 - 0.16 * k, 0), tint=0.95)
        for y, h in ((6.35, 0.44), (6.99, 0.34)):                # where the beams come through
            painted(m, 'red', 0.55, h, 0.30, (sx * 7.80, y, 0))
            m.box(METAL, 0.03, h * 0.8, 0.22, (sx * 8.085, y, 0), I3, GOLD)
    painted(m, 'beam', 13.7, 0.50, 0.46, (0, 6.35, 0))
    painted(m, 'lattice', 13.7, 0.21, 0.20, (0, 6.70, 0))
    painted(m, 'second', 13.7, 0.40, 0.42, (0, 7.00, 0))
    painted(m, 'red', 16.2, 0.09, 0.62, (0, 7.24, 0))
    for x in np.linspace(-7.6, 7.6, 15):
        brackets(m, 7.28, x, 0.98)
    painted(m, 'red', 15.9, 0.50, 0.12, (0, 7.55, 0), tint=0.7)
    tiled_roof(m, 8.75, 7.78, 8.50, 0.24, 1.42)
    painted(m, 'petal', 11.2, 0.30, 0.40, (0, 8.80, 0))          # the upper storey
    painted(m, 'red', 11.5, 0.08, 0.56, (0, 8.97, 0))
    for x in np.linspace(-5.2, 5.2, 11):
        brackets(m, 8.96, x, 0.92)
    painted(m, 'red', 11.0, 0.50, 0.12, (0, 9.22, 0), tint=0.7)
    tiled_roof(m, 6.05, 9.44, 10.08, 0.20, 1.36)
    c = np.array([0, 10.55, 0])                                  # a gilded pearl on the ridge
    m.lathe(METAL, [(0.16, -0.22), (0.10, -0.12), (0.13, -0.08)], 8, c, I3, GOLD)
    m.lathe(METAL, [(0.0, -0.16), (0.13, -0.10), (0.18, 0.03), (0.13, 0.16), (0.0, 0.22)], 10, c + (0, 0.10, 0), I3, GOLD, caps=(False, False))
    for sz, words in ((1, '四海同春'), (-1, '天下太平')):          # the board: 'spring over the four seas', and on the far side 'peace under heaven'
        F = turn_y(0 if sz > 0 else math.pi)
        T = F @ turn_x(0.10)
        at = np.array([0, 6.72, 0]) + F @ (0, 0, 0.42)
        m.box(PAINT, 4.0, 1.12, 0.09, at, T, DARK, bevel=0.02)
        for e in (-1, 1):
            m.box(METAL, 4.16, 0.11, 0.14, at + T @ (0, e * 0.56, 0.01), T, GOLD, bevel=0.03)
            m.box(METAL, 0.11, 1.22, 0.14, at + T @ (e * 2.03, 0, 0.01), T, GOLD, bevel=0.03)
            m.box(METAL, 3.7, 0.02, 0.02, at + T @ (0, e * 0.44, 0.05), T, GOLD)
        letters(m, words, 0.72, at + T @ (0, 0, 0.058), T, step=1.26)
    for x in (-4.6, -2.75, 2.75, 4.6):
        lantern(m, (x, 6.10, 0))
    m.pop()


# ------------------------------------------------------------------ shop signs
def _side(items, i, axis):
    """Which way along an axis the nearest wall lies."""
    best = (9.0, 1)
    for w in items:
        if not w['material'].startswith('deco_plaster') or w['h'] < 2.5:
            continue
        dx, dz = abs(w['x'] - i['x']) - w['w'] / 2, abs(w['z'] - i['z']) - w['d'] / 2
        gap, other = (dx, dz) if axis == 'x' else (dz, dx)
        if other < 0.3 and -0.5 < gap < best[0]:
            best = (gap, 1 if w[axis] > i[axis] else -1)
    return best


def _cell(x, y, w, h):
    return x / 2048, 1 - (y + h) / 2048, (x + w) / 2048, 1 - y / 2048


def _face(m, w, h, at, turn, cell, tint=1.0):
    u0, v0, u1, v1 = cell
    m.add(SIGN, [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [(0, 1, 2, 3)], at, turn, (tint,) * 3, uv=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def hanging_sign(m, i, items, n):
    """A light box square to the wall, read from both sides, on two arms with a stay."""
    w, h, d = i['w'], i['h'], i['d']
    along = w >= d
    wide, thick = (w, d) if along else (d, w)
    at = np.array([i['x'], i['y'], i['z']], float)
    R = turn_y(0 if along else math.pi / 2)
    axis = 'x' if along else 'z'
    gap, s = _side(items, i, axis)
    out = np.array([s, 0, 0]) if along else np.array([0, 0, s])
    m.box(METAL, wide, h, thick * 0.92, at, R, (0.10, 0.10, 0.105))
    for e in (-1, 1):                                            # a folded rim round each face
        for sx in (-1, 1):
            m.box(METAL, 0.05, h + 0.03, 0.03, at + R @ (sx * (wide / 2 - 0.01), 0, e * thick / 2), R, (0.30, 0.31, 0.32), skip=('-y', '+y'))
        for sy in (-1, 1):
            m.box(METAL, wide + 0.03, 0.05, 0.03, at + R @ (0, sy * (h / 2 - 0.01), e * thick / 2), R, (0.30, 0.31, 0.32))
        F = R @ turn_y(0 if e > 0 else math.pi)
        _face(m, wide - 0.05, h - 0.05, at + R @ (0, 0, e * (thick * 0.46 + 0.006)), F, _cell(n % 8 * 256, n // 8 % 2 * 604, 256, 604))
    if gap < 1.6:
        reach = max(0.10, gap - wide / 2 + 0.05)
        for y in (-h * 0.36, h * 0.36):
            c = at + out * (wide / 2 + reach / 2) + (0, y, 0)
            m.box(METAL, reach if along else 0.06, 0.06, 0.06 if along else reach, c, I3, IRON)
            c = at + out * (wide / 2 + reach - 0.01) + (0, y, 0)
            m.box(METAL, 0.02 if along else 0.20, 0.20, 0.20 if along else 0.02, c, I3, IRON)
        m.tube(METAL, [at + (0, h / 2, 0) - out * wide * 0.3, at + out * (wide / 2 + reach) + (0, h / 2 + 0.55, 0)], 0.012, 3, IRON)


def shop_board(m, i, items, n):
    """A painted board along the front of an awning."""
    along = i['w'] >= i['d']
    long, deep = (i['w'], i['d']) if along else (i['d'], i['w'])
    if long < 3.6 or deep > 2.0:
        return
    gap, s = _side(items, i, 'z' if along else 'x')
    if gap > 3:
        return
    F = turn_y((math.pi if s > 0 else 0) if along else (-math.pi / 2 if s > 0 else math.pi / 2))
    at = np.array([i['x'], i['y'] + 0.42, i['z']]) + F @ (0, 0, deep / 2 + 0.01)
    w = min(long * 0.82, 4.2)
    h = w * 268 / 1024
    h = min(h, 0.95)
    at[1] += (h - 0.7) / 2
    m.box('dark_timber', w + 0.10, h + 0.10, 0.06, at, F, (1.0, 1.0, 1.0))
    _face(m, w, h, at + F @ (0, 0, 0.036), F, _cell(n % 2 * 1024, 1216 + n // 2 % 3 * 270, 1024, 268), 0.95)
    for e in (-1, 1):
        a = at + F @ (e * w * 0.38, 0, -0.03)
        bar_at, L, R = _frame(a + (0, h * 0.3, 0), a + F @ (0, -h / 2 - 0.02, -0.55))
        m.box(METAL, L, 0.035, 0.035, bar_at, R, IRON)
    if n % 2 == 0:                                               # two gooseneck lamps over it
        for e in (-0.28, 0.28):
            a = at + F @ (e * w, h / 2 + 0.05, -0.02)
            m.tube(METAL, [a, a + (0, 0.20, 0), a + F @ (0, 0.27, 0.14), a + F @ (0, 0.20, 0.30)], 0.013, 4, IRON)
            m.lathe(METAL, [(0.10, -0.07), (0.04, 0.02), (0.015, 0.05)], 8, a + F @ (0, 0.17, 0.31), I3, (0.03, 0.10, 0.07), caps=(False, True))
            m.lathe(GLOW, [(0.0, -0.05), (0.05, -0.03), (0.04, 0.0)], 6, a + F @ (0, 0.13, 0.31), I3, (1.0, 0.8, 0.5), caps=(False, False))
