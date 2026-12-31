"""SABIT stage Treetops: decks, nests and rope walks in the crowns of giant rainforest trees.

    python sabit_treetops.py --block straight-a,landmark OUT_DIR [level]
    python sabit_treetops.py --props all OUT_DIR

Height 0 is the main deck; the forest floor lies 26 m below in the mist. Trunks grow from the plan's cylinders with flutes and buttresses, limbs from its
beams, and the great balete from a ring of roots. Y up, north is -Z, metres, as everywhere.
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
from sabit_wild import PLANK, COGON, SAWALI, KARST, LEAF, RICE, METAL, PAINT, CLOTH, DARK, RUBBER, GLOW, I3, BAMBOO, STEEL, BLACK, lin, rnd, coarse, board, stick, cane  # noqa: E402

BARK, ROOT = 'bark_giant', 'balete_root'
w.TILES.update({BARK: 3.0, ROOT: 1.2})
LIMIT = 48000
BIG = 64000
TILE = w.tiles(BARK, ROOT, PLANK, COGON, SAWALI, KARST, LEAF, RICE)
SMALL = (SAWALI,)
MOST_SETS = 8
COBBLE = 'none'
STREET = False                          # nothing to stand on in front of the outer trunks: the drop
WALL_SETS = (SAWALI, PLANK)
LEAN_FROM = 3
SHARE = (1.0, 0.36, 0.12)
FLOOR, CROWN = -26.0, 21.0
ROPE = np.array((0.30, 0.235, 0.14))
WOOD = np.array((0.62, 0.56, 0.49))
GREENS = {'leaf': (0.40, 0.56, 0.27), 'leaf_dark': (0.27, 0.42, 0.20), 'leaf_light': (0.56, 0.70, 0.34)}
treetops_material = w.material


class TreetopsModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return treetops_material(name)


# ------------------------------------------------------------------ what grows
def skin(m, mat, path, radii, sides, tint, fold=0.0, folds=5, seed=0.0, along=None, cap=False):
    """A living limb: a tube along `path`, its section folded into sinews. The texture runs along it."""
    path, radii = np.asarray(path, float), np.asarray(radii, float)
    n, t = len(path), w.TILES[mat]
    d = np.gradient(path, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    x = np.cross(d[0], (0, 0, 1) if abs(d[0][2]) < 0.9 else (1, 0, 0))
    round_ = max(1, round(2 * math.pi * float(radii.max()) / t))                # whole pictures round the stem, so there is no seam
    V, U, C, N = [], [], [], []
    tint = np.asarray(tint, float)
    for j in range(n):
        x = x - d[j] * (x @ d[j])
        x /= np.linalg.norm(x)
        z = np.cross(x, d[j])
        f = fold[j] if np.ndim(fold) else fold
        for i in range(sides + 1):
            a = i / sides * 2 * math.pi
            e = math.sin(a * folds + seed * 6 + 0.35 * math.sin(far[j] * 0.35 + seed))
            q = radii[j] * (1 + f * e)
            o = x * math.sin(a) + z * math.cos(a)
            V.append(path[j] + o * q)
            N.append(o - (x * math.cos(a) - z * math.sin(a)) * f * folds * math.cos(a * folds + seed * 6) * 0.6)
            U.append((i / sides * round_ + seed, far[j] / t + seed * 3))
            up = 0.5 + 0.5 * o[1]
            C.append((tint[j] if tint.ndim == 2 else tint) * (0.86 + 0.14 * e) * (1 - 0.10 * (1 - up)))
    k = sides + 1
    F = [(j * k + i, j * k + i + 1, (j + 1) * k + i + 1, (j + 1) * k + i) for j in range(n - 1) for i in range(sides)]
    m.add(mat, V, F, tint=np.array(C), uv=U, normal=np.array(N))
    if cap:
        m.add(mat, V[-k:-1], [tuple(range(sides))], tint=tint[-1] if tint.ndim == 2 else tint, uv=[(0.1 * math.sin(i), 0.1 * math.cos(i)) for i in range(sides)])


def curve(a, b, n, sag=0.0, side=0.0, seed=0.0):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    s = np.cross(d, (0, 1, 0))
    s /= max(np.linalg.norm(s), 1e-6)
    t = np.linspace(0, 1, n)[:, None]
    return a + d * t + np.array((0, 1, 0)) * (-sag * 4 * t * (1 - t)) + s * side * np.sin(math.pi * t * 2 + seed) * t


def giant(m, x, z, r, y1, r1, seed, foot=FLOOR):
    """One trunk: buttresses at the foot, flutes that fade upwards, a slight lean far below, moss on its north side."""
    k = coarse(m)
    ys = [[-26, -23.5, -20.5, -16, -10, -5, -2.2, 0.0, 2.4, 5, 8, 11.5, 15, 18, y1], [-26, -21, -14, -5, 0, 6, 13, y1], [-26, -16, 0, y1]][k]
    sides = (22, 12, 7)[k]
    folds = 5 + int(rnd(seed, 1) * 3)
    path, R, F, C = [], [], [], []
    for y in ys:
        t = (y + 26) / (y1 + 26)
        off = 0.55 * max(0, -y - 5) / 21
        path.append((x + math.sin(seed * 9) * off, y, z + math.cos(seed * 9) * off))
        flare = 1 + 1.5 * math.exp(-(y + 26) / 2.6) + 0.12 * math.exp(-(y + 26) / 12)
        q = r * 1.04 if y < 2 else r + (r1 - r) * (y - 2) / (y1 - 2)
        R.append(q * flare)
        F.append(min(0.34, 0.05 + 0.4 * math.exp(-(y + 26) / 3.4)) if k < 2 else 0.05)
        c = np.array((1.0, 0.97, 0.93)) * (0.84 + 0.26 * rnd(seed, 3))
        low = min(1, max(0, (-y - 1) / 16))
        C.append(c * (1 - 0.55 * low) * (1 - 0.18 * low, 1, 1 - 0.1 * low))
    skin(m, BARK, path, R, sides, np.array(C), F, folds, seed)
    if k == 0:                                                              # climbing plants and shelf fungi hold on to the bark
        g = np.random.default_rng(int(seed * 9973))
        for q in range(4):
            a, y = g.uniform(0, 6.28), g.uniform(-3.5, 15)
            rr = r * 1.02
            m.leaves(x + math.sin(a) * rr, y, z + math.cos(a) * rr, 0.42, 0.9, 7, np.array(GREENS['leaf']) * g.uniform(0.6, 1.1), seed + q, size=0.42)
        if rnd(seed, 8) < 0.6:
            a = g.uniform(0, 6.28)
            for q in range(4):
                b, y = a + g.uniform(-0.35, 0.35), 1.0 + 0.32 * q + g.uniform(0, 0.2)
                e = 0.13 + 0.09 * g.random()
                m.lathe(PAINT, [(0.0, -0.03), (e, 0.0), (e * 0.9, 0.025), (0.0, 0.04)], 8, (x + math.sin(b) * r * 1.02, y, z + math.cos(b) * r * 1.02), tint=(0.42, 0.30, 0.16), caps=(False, False))


def limb_ends(i):
    """The two ends of a slanting beam of the plan; the upper one is out in the air."""
    c, s = math.cos(i['rx']), math.sin(i['rx'])
    d = np.array((math.sin(i['yaw']) * c, -s, math.cos(i['yaw']) * c)) * i['d'] / 2
    p = np.array((i['x'], i['y'], i['z']))
    return p - d, p + d


def limb(m, i, mat, seed, hue, trunk=0.0):
    """A limb strong enough to swing from. Its leaves start a metre past the hook, which hangs at nine tenths."""
    k = coarse(m)
    a, b = limb_ends(i)
    d = (b - a) / np.linalg.norm(b - a)
    side = np.cross(d, (0, 1, 0))
    r = i['w'] * 0.5
    end = b + d * 1.9 + side * (rnd(seed, 2) - 0.5) * 1.2 + (0, 0.5, 0)
    n = (9, 5, 3)[k]
    P = np.vstack([curve(a, b, n - 2 if n > 4 else 2, sag=0.10), [b + (end - b) * 0.55, end][-(2 if n > 4 else 1):]])
    R = np.interp(np.linspace(0, 1, len(P)), (0, 0.2, 0.75, 1), (r * 1.55, r * 1.08, r * 0.92, r * 0.28))
    skin(m, mat, P, R, (9, 6, 4)[k], (0.95, 0.93, 0.88), 0.07, 3, seed)
    if k < 2:
        for q in range(3 if k == 0 else 2):                                # the twigs that carry the leaves
            e = end + side * (q - 1) * 1.1 + d * 0.7 * rnd(seed, q) + (0, 0.5 + 0.5 * rnd(q, seed), 0)
            stick(m, b + (end - b) * 0.6, e, r * 0.26, r * 0.1, (0.55, 0.47, 0.38), 5, BARK, caps=(False, False))
            m.leaves(e[0], e[1] + 0.1, e[2], 1.0, 0.62, 8, np.array(hue) * (0.8 + 0.4 * rnd(seed, q, 4)), seed + q, size=0.8)
    if k == 0:
        up = lambda t: a + (b - a) * t + (0, r * 1.0 - 0.10 * 4 * t * (1 - t), 0)
        for t in (0.30, 0.42) if trunk < 1.4 else (0.52, 0.62):            # a garden on top, near the trunk
            p = up(t)
            w.fern(m, *p, 0.42, seed + t, (0.7, 0.95, 0.5))
        for q in range(3):                                                 # moss and threads that hang
            p = up(0.4 + 0.12 * q) - (0, 2 * r, 0)
            h = 0.5 + 0.9 * rnd(seed, q, 7)
            m.add(CLOTH, [p - side * 0.05, p + side * 0.05, p + side * 0.01 - (0, h, 0)], [(0, 1, 2), (2, 1, 0)], tint=np.array((0.15, 0.20, 0.08)) * (0.7 + 0.5 * rnd(q, seed)))


def crown(m, i, seed, trunk):
    """Branches rise out of the top of the trunk and fan out; leaves sit on their ends, dense at the rim, with holes for the light."""
    k = coarse(m)
    r, hue = max(2.4, i['w']), np.array(GREENS[i['material']])
    x, z, y = i['x'], i['z'], i['y']
    n = (7, 5, 4)[k]
    for q in range(n):
        a = seed * 6 + q / n * 2 * math.pi + 0.5 * (rnd(seed, q) - 0.5)
        far = r * (0.62 + 0.26 * rnd(seed, q, 2))
        tip = np.array((x + math.sin(a) * far, y + 0.2 + 1.5 * rnd(seed, q, 3), z + math.cos(a) * far))
        if trunk and k < 2:
            P = curve((x + math.sin(a) * trunk * 0.4, CROWN - 2.4 + 2.0 * rnd(q, seed), z + math.cos(a) * trunk * 0.4), tip, (5, 3)[k], sag=0.5)
            skin(m, BARK, P, np.linspace(trunk * 0.36, 0.07, len(P)), (6, 4)[k], (0.8, 0.77, 0.72), 0.0, 3, seed + q)
        f = hue * (0.72 + 0.5 * rnd(seed, q, 5))
        m.leaves(*tip, r * 0.42, i['h'] * 0.34, (32, 34, 28)[k], f, seed + q, size=1.36)
    m.leaves(x, y + 1.6, z, r * 0.6, i['h'] * 0.4, (38, 38, 32)[k], hue * 1.05, seed + 0.7, size=1.45)


def understory(m, half, seed, count):
    """The tops of younger trees far below, and the floor under them: something for the eye to fall through."""
    k = coarse(m)
    X, Z = half
    n = (6, 3, 1)[k] * max(1, round(X / 16)) if Z > 6 else 1
    d = max(1, round(Z / 5.4)) if k == 0 else 1
    gx, gz = np.meshgrid(np.linspace(-X, X, n + 1), np.linspace(-Z, Z, d + 1))
    v = np.stack([gx.ravel(), np.full(gx.size, FLOOR), gz.ravel()], 1)
    c = np.array([np.array((0.035, 0.050, 0.022)) * (0.7 + 0.6 * float(w.noise(p[0] * 0.3 + 9, 1.0, p[2] * 0.3 + 9))) for p in v])
    m.add(PAINT, v, [(j * (n + 1) + i, (j + 1) * (n + 1) + i, (j + 1) * (n + 1) + i + 1, j * (n + 1) + i + 1) for j in range(d) for i in range(n)], tint=c, normal=(0, 1, 0))
    for q in range((count, count * 2 // 3, count // 3)[k]):
        x, z = (rnd(seed, q, 1) * 2 - 1) * (X - 2.5), (rnd(seed, q, 2) * 2 - 1) * max(0.5, Z - 2.5)
        y, r = -20 + 9 * rnd(seed, q, 3), 1.7 + 1.8 * rnd(seed, q, 4)
        hue = np.array(GREENS[('leaf_dark', 'leaf')[q % 2]]) * (0.45 + 0.35 * rnd(seed, q, 5))
        m.leaves(x, y, z, r, r * 0.55, (16, 14, 10)[k], hue, seed + q, size=1.7)
        if k == 0:
            stick(m, (x, FLOOR, z), (x, y, z), 0.13, 0.07, (0.35, 0.32, 0.27), 5, BARK, caps=(False, False))


# ------------------------------------------------------------------ what is built
def lash(m, at, r, axis='y', turns=3):
    """Rope wound round a joint."""
    if coarse(m):
        return
    R = {'y': I3, 'x': np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]]), 'z': np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]])}[axis]
    p = []
    for q in range(turns):
        y = (q - turns / 2) * 0.035
        p += [(r, y), (r + 0.016, y + 0.0175)]
    p.append((r, (turns / 2) * 0.035))
    m.lathe(PAINT, p, 6, at, R, ROPE * 0.8, caps=(False, False))


def rect(i):
    return i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2


def rims(i, floors, half):
    """The stretches of a deck's edge with nothing beyond them. The rim of the cell is left open where a walk goes on."""
    x0, x1, z0, z1 = rect(i)
    out = []
    for lo, hi, at, other, sgn in ((x0, x1, z0, 'z', -1), (x0, x1, z1, 'z', 1), (z0, z1, x0, 'x', -1), (z0, z1, x1, 'x', 1)):
        if abs(at) > half[0 if other == 'x' else 1] - 0.3:
            continue
        free = [(lo, hi)]
        for o in floors:
            if o is i or abs(o['y'] - i['y']) > 0.3:
                continue
            a0, a1, b0, b1 = rect(o)
            s, e, c0, c1 = (a0, a1, b0, b1) if other == 'z' else (b0, b1, a0, a1)
            if c0 - 0.12 <= at + sgn * 0.1 <= c1 + 0.12:
                free = [p for f in free for p in ((f[0], min(f[1], s)), (max(f[0], e), f[1])) if p[1] - p[0] > 0.3]
        out += [((f[0], at, f[1], at) if other == 'z' else (at, f[0], at, f[1])) + (other, sgn) for f in free]
    return out


def curb(m, x0, z0, x1, z1, y, inward, seed, posts=True):
    """A pale pole lashed along the edge, on stubs: the line nobody should step over."""
    ix, iz = inward
    a, b = np.array((x0 + ix * 0.13, y + 0.15, z0 + iz * 0.13)), np.array((x1 + ix * 0.13, y + 0.15, z1 + iz * 0.13))
    L = np.linalg.norm(b - a)
    n = max(1, round(L / 3.6))
    ax = 'x' if abs(x1 - x0) > abs(z1 - z0) else 'z'
    for q in range(n):
        p, e = a + (b - a) * q / n, a + (b - a) * (q + 1) / n
        cane(m, p + (0, 0.02 * (q % 2), 0), e + (0, 0.02 * (q % 2), 0), 0.055, BAMBOO * 1.25, 6, plain=True)
    if coarse(m) < 2 and posts:
        for q in range(n + 1):
            p = a + (b - a) * min(0.985, max(0.015, q / n))
            stick(m, (p[0], y - 0.5, p[2]), (p[0], y + 0.27, p[2]), 0.055, tint=WOOD, sides=5)
            lash(m, (p[0], y + 0.15, p[2]), 0.066, ax, 3)


def bearers(m, items, trunks, seed):
    """Round logs under a deck, lashed, with braces down to the nearest trunk."""
    k = coarse(m)
    for q, i in enumerate(items):
        x0, x1, z0, z1 = rect(i)
        along = i['w'] > i['d']
        a, b = ((x0 + 0.05, i['y'] - 0.02, i['z']), (x1 - 0.05, i['y'] - 0.02, i['z'])) if along else ((i['x'], i['y'] - 0.02, z0 + 0.05), (i['x'], i['y'] - 0.02, z1 - 0.05))
        stick(m, a, b, 0.17, 0.15, WOOD * 0.8, 7, seed=seed + q)
        if k == 2:
            continue
        for p in (a, b):
            near = min(trunks, key=lambda t: math.hypot(t[0] - p[0], t[1] - p[2]), default=None)
            if near is None:
                continue
            x, z, r = near
            d = math.hypot(x - p[0], z - p[2])
            if r < d < 7.5:
                t = r * 0.9 / d
                e = (x + (p[0] - x) * t, p[1] - 0.75 * d - 0.6, z + (p[2] - z) * t)
                s = (p[0] + (x - p[0]) * 0.08, p[1] - 0.1, p[2] + (z - p[2]) * 0.08)
                stick(m, e, s, 0.12, 0.09, WOOD * 0.72, 6, seed=seed + q)


def nest(m, x, z, r, parts, roof, seed):
    """A look-out built round a trunk: four decks, struts below, a rail of rope, perhaps a thatched roof."""
    k = coarse(m)
    y = parts[0]['y'] + 0.08
    e = max(max(abs(i['x'] - x) + i['w'] / 2 for i in parts), max(abs(i['z'] - z) + i['d'] / 2 for i in parts))
    for q, i in enumerate(parts):
        w.deck(m, *rect(i), y, seed + q * 0.13, tint=(0.95, 0.90, 0.82), wide=0.24, ends=False)
    for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        px, pz = sz, sx
        for s in (-1, 1):
            c = s * (r * 0.92)
            stick(m, (x + sx * (r * 0.6) + px * c, y - 0.17, z + sz * (r * 0.6) + pz * c), (x + sx * e + px * c, y - 0.17, z + sz * e + pz * c), 0.085, tint=WOOD * 0.75, sides=6)
            if k < 2:
                stick(m, (x + sx * r * 0.9 + px * c * 0.55, y - 1.0 - (e - r) * 1.1, z + sz * r * 0.9 + pz * c * 0.55), (x + sx * (e - 0.25) + px * c, y - 0.22, z + sz * (e - 0.25) + pz * c), 0.075, tint=WOOD * 0.7, sides=5)
        b = e - 0.10
        if k < 2:
            cane(m, (x + sx * b - px * e, y - 0.10, z + sz * b - pz * e), (x + sx * b + px * e, y - 0.10, z + sz * b + pz * e), 0.05, plain=True)
    top = y + (0.95 if not roof else roof['y'] - roof['h'] / 2 - y + 0.12)
    c = e - 0.14
    for sx in (-1, 1):
        for sz in (-1, 1):
            stick(m, (x + sx * c, y - 0.35, z + sz * c), (x + sx * c, top, z + sz * c), 0.06, tint=WOOD, sides=6)
            lash(m, (x + sx * c, y - 0.08, z + sz * c), 0.072)
    if k == 0:
        for up in (0.42, 0.82):
            for a, b in (((-c, -c), (c, -c)), ((c, -c), (c, c)), ((c, c), (-c, c)), ((-c, c), (-c, -c))):
                sd.rope(m, (x + a[0], y + up, z + a[1]), (x + b[0], y + up, z + b[1]), 0.05, 4, 0.016, ROPE)
    if roof:
        nest_roof(m, x, z, r, max(roof['w'], roof['d']) / 2, roof['y'] - roof['h'] / 2, roof['h'], seed)


def roots_ring(m, items, seed):
    """The great balete. Each root of the plan is a bundle of sinews; between them thinner ones cross and have grown together."""
    k = coarse(m)
    P = sorted(items, key=lambda i: math.atan2(i['x'] - 2.0, i['z']))
    n = len(P)
    for q, i in enumerate(P):
        y0, y1 = i['y'] - i['h'] / 2, i['y'] + i['h'] / 2
        s = rnd(q, 3)
        a = math.atan2(i['x'] - 2.0, i['z'])
        out = np.array((math.sin(a), 0, math.cos(a)))
        side = np.array((math.cos(a), 0, -math.sin(a)))
        c = np.array((i['x'], 0, i['z']))
        ys = np.linspace(y0, y1 + 2.0, (13, 7, 4)[k])
        path = [c + (0, y, 0) + side * 0.12 * math.sin(y * 0.33 + q) + out * (0.10 * math.sin(y * 0.21 + q * 2) - 0.09 * max(0, y - 14)) for y in ys]
        R = np.interp(ys, (y0, y0 + 4, 4, y1 + 2), (0.72 if y0 > 0 else 1.3, 0.72, 0.68, 0.46))
        if y0 > 0:                                                         # nothing is sawn off: it narrows to a tip where it splits
            R *= np.clip(0.16 + 0.84 * (ys - y0) / 2.2, 0.16, 1)
        skin(m, ROOT, path, R, (12, 7, 5)[k], np.array((0.98, 0.95, 0.9)) * (0.82 + 0.25 * s), 0.13, 4, s)
        if k == 0:
            for h in range(2):                                             # sinews that wind round it
                p = [c + (0, y, 0) + (side * math.sin(y * 0.42 + h * 3 + q) + out * math.cos(y * 0.42 + h * 3 + q)) * 0.66 for y in np.linspace(max(y0 + 2, -4), y1, 11)]
                skin(m, ROOT, p, np.full(11, 0.13), 4, (0.92, 0.89, 0.83), 0, 3, s + h)
        # one over to its neighbour, above head height
        o = P[(q + 1) % n]
        e = np.array((o['x'], 0, o['z']))
        for h, up in enumerate(((5.2, 8.6, 12.4, 16.6), (6, 13), (10,))[k]):
            up += 1.4 * rnd(q, h)
            rise = (1.3 + rnd(q, h, 2)) * (1 if h % 2 else -1)
            bow = c * 0.5 + e * 0.5 + out * 0.35
            p = [c + (0, up, 0), c * 0.7 + bow * 0.3 + (0, up + rise * 0.3, 0), bow + (0, up + rise * 0.5, 0), e * 0.7 + bow * 0.3 + (0, up + rise * 0.7, 0), e + (0, up + rise, 0)]
            skin(m, ROOT, p, (0.30, 0.2, 0.17, 0.2, 0.3), (6, 4, 4)[k], (0.9, 0.87, 0.8), 0, 3, s + h)
        if y0 > 0:                                                         # over a door it splits and leans on the two beside it
            for g in (-1, 1):
                e = P[(q + g) % n]
                e = np.array((e['x'], 0, e['z']))
                p = [c + (0, y0 + 1.6, 0), c * 0.75 + e * 0.25 + (0, y0 + 0.75, 0), c * 0.45 + e * 0.55 + (0, y0 + 0.55, 0), c * 0.1 + e * 0.9 + (0, y0 + 0.2, 0)]
                skin(m, ROOT, p, (0.5, 0.42, 0.34, 0.26), (7, 5, 4)[k], (0.92, 0.89, 0.83), 0.08, 3, s + g)
            if k == 0:
                for g in range(3):                                         # air roots that have not reached the deck
                    p = c + side * (g - 1) * 0.4
                    L = 0.4 + 0.5 * rnd(q, g)
                    skin(m, ROOT, [p + (0, y0 + 0.3, 0), p + side * 0.05 + (0, y0 - L * 0.5, 0), p + (0, y0 - L, 0)], (0.06, 0.035, 0.012), 4, (0.75, 0.7, 0.62), 0, 3, g)


def root_arch(m, z, seed):
    """Fig roots that close over the walk, from the plan's two posts and lintel: opening 4.6 m wide, 3.6 m high."""
    k = coarse(m)
    for q, (dz, r, grow) in enumerate(((-0.26, 0.30, 0.0), (0.24, 0.27, 0.12), (0.0, 0.22, 0.42))[:(3, 2, 1)[k]]):
        t = np.linspace(0, math.pi, (15, 9, 7)[k])
        P = []
        for a in t:
            c, s = math.cos(a), math.sin(a)
            x = 2.66 * np.sign(c) * abs(c) ** 0.42
            y = (3.98 + grow) * abs(s) ** 0.5
            P.append((x * (1 + grow * 0.10), y - 0.25 * (s < 0.03), z + dz + 0.14 * math.sin(a * 3 + seed * 9 + q)))
        R = r * (1 + 0.55 * np.exp(-np.minimum(t, math.pi - t) * 4))
        skin(m, ROOT, P, R, (9, 6, 5)[k], np.array((0.96, 0.93, 0.87)) * (0.8 + 0.25 * rnd(seed, q)), 0.10, 3, seed + q)
    if k == 0:
        for q in range(9):
            x = -2.0 + q * 0.5 + 0.2 * rnd(seed, q)
            L = 0.25 + 0.75 * rnd(seed, q, 2) * (0.4 + abs(x) / 2.2)
            p = np.array((x, 3.75, z + 0.3 * (rnd(q, seed) - 0.5)))
            skin(m, ROOT, [p, p + (0.03, -L * 0.6, 0.02), p - (0, L, 0)], (0.05, 0.03, 0.01), 4, (0.75, 0.7, 0.62), 0, 3, seed + q)
        m.leaves(-1.6, 4.75, z, 0.9, 0.35, 12, np.array(GREENS['leaf']) * 0.9, seed, size=0.6)
        m.leaves(1.5, 4.7, z + 0.2, 0.8, 0.35, 10, np.array(GREENS['leaf_dark']), seed + 1, size=0.6)


def rock(m, i, seed):
    """The face the water comes down: limestone, wet and mossy, up from the floor of the forest."""
    k = coarse(m)
    x0, x1, z0, z1 = rect(i)
    y1 = i['y'] + i['h'] / 2
    n, h = ((14, 40), (6, 16), (3, 6))[k]
    V, C, U = [], [], []
    for j in range(h + 1):
        y = FLOOR + (y1 - FLOOR) * j / h
        for a in range(n + 1):
            t = a / n
            x = x0 + (x1 - x0) * t
            e = min(t, 1 - t) * n
            bulge = 0.9 * float(w.noise(x * 0.5, y * 0.35, 3.0)) + 0.4 * float(w.noise(x * 1.3, y * 1.1, 8.0)) - 0.55
            z = z0 + 0.02 if a in (0, n) else z1 + bulge * 0.7 - 0.25 * (e < 1.5)
            V.append((x + (0.25 * bulge if 0 < a < n else 0), y + (0.8 * bulge if j == h and 0 < a < n else 0), min(z, z1 + 0.35)))
            wet = math.exp(-((x - (x0 + x1) / 2) / 1.7) ** 2)
            C.append(np.array((0.62, 0.66, 0.50)) * (0.75 + 0.5 * float(w.noise(x, y, 1.0))) * (1 - 0.45 * wet) * (1 - 0.4 * max(0, -y) / 26))
            U.append((x / 4, y / 4))
    q = n + 1
    F = [(j * q + a, j * q + a + 1, (j + 1) * q + a + 1, (j + 1) * q + a) for j in range(h) for a in range(n)]
    m.add(KARST, V, F, tint=np.array(C), uv=U, smooth=True)
    m.add(KARST, [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], [(3, 2, 1, 0)], tint=(0.4, 0.5, 0.25), uv=[(0, 0), (1.5, 0), (1.5, 0.3), (0, 0.3)])
    for a in range((12, 7, 3)[k]):
        x = x0 + (x1 - x0) * rnd(a, 1)
        y = y1 + 0.2 if a % 3 == 0 else y1 - 20 * rnd(a, 2)
        if abs(x - (x0 + x1) / 2) < 1.5 and y < y1:
            x += 2.0 * (1 if x > (x0 + x1) / 2 else -1)
        m.leaves(min(x1, max(x0, x)), y, z1 + 0.15, 0.8, 0.6, 12, np.array(GREENS['leaf']) * (0.7 + 0.5 * rnd(a, 3)), a + 0.3, size=0.7)


def fall(m, i, seed):
    """Water: a dark wet sheet behind, and in front many strands that tear into tails and drops on the way down."""
    k = coarse(m)
    top, x, z, W = i['y'] + i['h'] / 2, i['x'], i['z'], i['w']
    H = top - FLOOR
    back = [(x - W * 0.42, top, z - 0.02), (x + W * 0.42, top, z - 0.02), (x + W * 0.72, FLOOR, z + 0.25), (x - W * 0.72, FLOOR, z + 0.25)]
    m.add(PAINT, back, [(3, 2, 1, 0)], tint=np.array([(0.30, 0.36, 0.37)] * 2 + [(0.44, 0.50, 0.50)] * 2), normal=(0, 0.4, 0.9))
    g = np.random.default_rng(12)
    for q in range((150, 60, 14)[k]):
        u = g.uniform(-1, 1)
        t0 = g.random() ** 1.3 * 0.9
        L = g.uniform(0.10, 0.34) * (1.6 if k == 2 else 1)
        e = W * g.uniform(0.018, 0.055) * (1, 1.5, 3)[k]
        V, C = [], []
        c0 = np.array((0.66, 0.72, 0.73)) * g.uniform(0.62, 1.1)
        for n, h in enumerate((0.0, 0.25, 0.7, 1.0)):
            t = min(1.0, t0 + L * h)
            c = x + u * W / 2 * (0.86 + 0.75 * t) + 0.04 * math.sin(t * 40 + q)
            d = z + 0.05 + 0.42 * math.sqrt(t) + 0.05 * math.sin(q * 5.1)
            s = e * (0.15, 1.0, 0.8, 0.05)[n] * (0.8 + 0.9 * t)
            V += [(c - s, top - H * t, d), (c + s, top - H * t, d)]
            C += [c0 * (0.8 + 0.3 * h)] * 2
        m.add(PAINT, V, [(2 * j + 2, 2 * j + 3, 2 * j + 1, 2 * j) for j in range(3)], tint=np.array(C), normal=(0, 0.5, 0.8))


def lantern(m, at, hang=0.25):
    x, y, z = at
    w.lamp(m, dict(x=x, y=y, z=z))
    m.tube(PAINT, [(x, y + 0.28, z), (x, y + 0.28 + hang, z)], 0.008, 3, ROPE)


def nest_roof(m, x, z, r, half, y, h, seed):
    """Four slopes of thatch in thick courses from square eaves up to a collar tied round the trunk."""
    k = coarse(m)
    rows, n = ((6, 9), (3, 3), (1, 1))[k]
    t = w.TILES[COGON]
    tint = np.array((1.0, 0.94, 0.80)) * (0.85 + 0.25 * rnd(seed, 6))
    V, F, U, C = [], [], [], []
    for q in range(4):
        c, s = math.cos(q * math.pi / 2), math.sin(q * math.pi / 2)
        turn = lambda a, up, b: (x + a * c + b * s, y + up, z - a * s + b * c)
        for j in range(rows):
            t0, t1 = j / rows, min(1.0, (j + 1) / rows + 0.10 * (k == 0))
            b = len(V)
            for e, (f, lift) in enumerate(((t0, 0.075 if k == 0 else 0.03), (t1, 0.0), (t0, -0.02))):
                e0 = half + (r * 0.92 - half) * f
                for i in range(n + 1):
                    u = i / n * 2 - 1
                    rag = (rnd(i, j, q, seed) - 0.5) * 0.11 * (e != 1) * (k == 0) * (0 < i < n)
                    V.append(turn(u * (e0 + rag * 0.4), h * f + lift + rag * (e != 1), e0 + rag * 0.4))
                    U.append((u * e0 / t + q * 0.3, f * math.hypot(half, h) / t))
                    C.append(tint * ((0.78, 1.0, 0.30)[e] * (0.84 + 0.3 * rnd(i, j, q, 5))))
            o = n + 1
            F += [(b + i, b + i + 1, b + o + i + 1, b + o + i) for i in range(n)]
            F += [(b + 2 * o + i, b + 2 * o + i + 1, b + i + 1, b + i) for i in range(n)]
        b = len(V)                                                          # underside, dark, with its rafters
        V += [turn(-half, 0, half), turn(half, 0, half), turn(r * 0.9, h - 0.12, r * 0.9), turn(-r * 0.9, h - 0.12, r * 0.9)]
        U += [(0, 0), (half * 2 / t, 0), (half * 1.4 / t, 1), (0.4, 1)]
        C += [tint * 0.34] * 4
        F.append((b + 3, b + 2, b + 1, b))
        if k == 0:
            for a in (-0.9, -0.3, 0.3, 0.9):
                stick(m, turn(a * half, -0.03, half - 0.05), turn(a * r * 0.8, h - 0.18, r * 0.8), 0.035, tint=WOOD * 0.8, sides=5)
        cane(m, turn(-half + 0.06, -0.04, half - 0.12), turn(half - 0.06, -0.04, half - 0.12), 0.045, plain=True)
    m.add(COGON, V, F, tint=np.array(C), uv=U)
    if k == 0:
        lash(m, (x, y + h + 0.03, z), r * 1.02, turns=5)


# ------------------------------------------------------------------ props
def p_log_barrier(m):
    """Three logs stacked and staked, moss on the top one."""
    for q, (y, z, r, L) in enumerate(((0.21, -0.19, 0.21, 2.36), (0.20, 0.20, 0.20, 2.4), (0.55, 0.0, 0.21, 2.2), (0.90, 0.0, 0.19, 2.3))):
        P = curve((-L / 2, y, z), (L / 2, y, z), 6, side=0.03, seed=q)
        skin(m, BARK, P, r * (1 + 0.05 * np.sin(np.arange(6) * 2.0 + q)), 11 if not coarse(m) else 7, np.array((1.15, 1.08, 0.98)) * (0.85 + 0.2 * rnd(q, 3)), 0.04, 4, 0.2 + q * 0.17)
        for s in (-1, 1):
            m.lathe(PLANK, [(r * 0.99, 0), (0, 0.004)], 11, (s * L / 2, y, z), np.array([[0, s, 0], [-s, 0, 0], [0, 0, 1.0]]), (1.0, 0.86, 0.66), caps=(False, False))
    for x in (-0.8, 0.8):
        for z in (-0.36, 0.36):
            stick(m, (x, 0, z), (x, 1.08, z * 0.72), 0.05, tint=WOOD, sides=6)
        m.tube(PAINT, [(x, 1.0, -0.3), (x, 1.1, 0), (x, 1.0, 0.3)], 0.022, 5, ROPE)
    if not coarse(m):
        for q in range(3):
            w.fern(m, -0.6 + q * 0.55, 1.02, 0.02, 0.2, q + 0.4, (0.6, 0.9, 0.42))


def p_crate_stack(m):
    """Stores hauled up by rope."""
    w.crate(m, 0.68, 0.5, 1.12, (-0.35, 0, 0), w.turn_y(0.03), (0.92, 0.82, 0.66))
    w.crate(m, 0.66, 0.5, 1.1, (0.35, 0, 0.02), w.turn_y(-0.04), (0.8, 0.74, 0.64))
    w.crate(m, 0.7, 0.48, 1.05, (-0.28, 0.52, 0.01), w.turn_y(-0.07), (0.85, 0.78, 0.66))
    w.crate(m, 0.62, 0.42, 0.9, (0.4, 0.52, -0.05), w.turn_y(0.11), (0.95, 0.84, 0.7))
    w.crate(m, 0.64, 0.42, 0.95, (-0.18, 1.02, 0.02), w.turn_y(0.2), (0.9, 0.82, 0.7))
    m.box(CLOTH, 0.5, 0.12, 0.6, (0.42, 1.0, -0.04), w.turn_y(0.3), lin('#5a6a42') * 0.8, bevel=0.04)


def coil(m, x, z, y, r, turns, thick, seed):
    P = [(x + math.sin(a) * (r + 0.02 * math.sin(a * 1.7 + seed)), y + thick * (0.9 + 1.75 * a / 2 / math.pi), z + math.cos(a) * (r + 0.02 * math.cos(a * 1.3 + seed))) for a in np.linspace(0, turns * 2 * math.pi, turns * (11, 7, 4)[coarse(m)] + 1)]
    m.tube(PAINT, P, thick, (5, 4, 3)[coarse(m)], ROPE * (0.85 + 0.3 * rnd(seed, 1)))


def p_rope_coil_stack(m):
    """Coils of climbing and bridge rope round posts."""
    w.deck(m, -0.78, 0.78, -0.68, 0.68, 0.12, 0.4, 'x', 0.18, (0.85, 0.78, 0.68), 0.04)
    for x in (-0.6, 0, 0.6):
        board(m, 0.1, 0.08, 1.3, (x, 0.04, 0), tint=WOOD)
    coil(m, -0.36, 0.22, 0.12, 0.33, 11, 0.022, 0.1)
    coil(m, 0.40, 0.26, 0.12, 0.29, 9, 0.024, 0.4)
    coil(m, 0.06, -0.34, 0.12, 0.27, 14, 0.022, 0.7)
    for x, z, h in ((-0.36, 0.22, 1.05), (0.40, 0.26, 0.95), (0.06, -0.34, 1.1)):
        stick(m, (x, 0.1, z), (x, h, z), 0.05, tint=WOOD, sides=6)
    m.tube(PAINT, [(0.3, 0.55, 0.0), (0.55, 0.35, -0.2), (0.62, 0.16, -0.5), (0.4, 0.16, -0.6)], 0.022, 6, ROPE)


def p_root_knot(m):
    """Fig roots grown into a hump, as hard as rock."""
    k = coarse(m)
    g = np.random.default_rng(4)
    for q in range((15, 10, 6)[k]):
        a = q / 15 * 2 * math.pi + g.uniform(-0.2, 0.2)
        far, up = g.uniform(0.55, 0.95), g.uniform(0.75, 1.08)
        b = a + math.pi + g.uniform(-0.8, 0.8)
        P = [(math.sin(a) * far * 1.0, -0.02, math.cos(a) * far * 0.68), (math.sin(a) * far * 0.72, up * 0.55, math.cos(a) * far * 0.5), (math.sin(a) * 0.2, up, math.cos(a) * 0.15), (math.sin(b) * 0.45, up * 0.75, math.cos(b) * 0.33), (math.sin(b) * 0.85, 0.0, math.cos(b) * 0.6)]
        t, s = np.linspace(0, 4, (11, 7, 5)[k]), np.arange(5)
        P = np.stack([np.interp(t, s, np.array(P)[:, c]) for c in range(3)], 1)
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        r = g.uniform(0.10, 0.19)
        skin(m, ROOT, P, r * (1 + 0.5 * np.abs(np.linspace(-1, 1, len(P))) ** 2), (8, 6, 4)[k], np.array((0.98, 0.94, 0.88)) * g.uniform(0.75, 1.05), 0.08, 3, q * 0.13)
    w.boulder(m, (0, 0.3, 0), 0.62, 0.3, ROOT, 0.9, (0.35, 0.32, 0.27), 1)
    if k == 0:
        w.fern(m, 0.35, 0.95, 0.1, 0.24, 0.2, (0.6, 0.9, 0.4))
        w.fern(m, -0.6, 0.35, 0.45, 0.24, 0.7, (0.6, 0.9, 0.4))


def bloom(m, at, seed, hue):
    """An orchid spray: an arching stem with a row of flowers."""
    x, y, z = at
    a = seed * 5
    P = [np.array((x + math.sin(a) * 0.21 * t, y + 0.45 * t - 0.30 * t * t * t, z + math.cos(a) * 0.21 * t)) for t in np.linspace(0, 1.25, 6)]
    m.tube(PAINT, P, 0.007, 3, (0.10, 0.16, 0.05))
    for q in range(2, 6):
        for f in range(5):
            b = f * 1.257 + q
            d = np.array((math.cos(b), math.sin(b), 0.3))
            e = np.array((-math.sin(b), math.cos(b), 0))
            p = P[q]
            m.add(CLOTH, [p, p + d * 0.035 + e * 0.02, p + d * 0.062, p + d * 0.035 - e * 0.02], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=np.array(hue) * (0.8 + 0.1 * f))


def p_orchid_basket(m):
    """A woven basket of orchids and ferns."""
    w.basket(m, 0.30, 0.42, full=(0.06, 0.045, 0.03), sides=18)
    for q in range(5 if not coarse(m) else 2):
        a = q * 1.26
        w.fern(m, 0.13 * math.sin(a), 0.36, 0.13 * math.cos(a), 0.26, q * 0.21, (0.55, 0.85, 0.4))
    if coarse(m) < 2:
        for q in range(5):
            bloom(m, (0.06 * math.sin(q * 1.3), 0.5, 0.10 * math.cos(q * 1.3)), q * 0.25 + 0.1, w.pick([(0.62, 0.22, 0.45), (0.75, 0.68, 0.62), (0.70, 0.36, 0.10)], q, 2))


def p_bamboo_screen(m):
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


def p_lantern_post(m):
    """A bent sapling in a block, with a pressure lamp."""
    m.lathe(PLANK, [(0.19, 0), (0.19, 0.16), (0.15, 0.18)], 12, tint=WOOD, caps=(False, True))
    P = [(0, 0.1, 0), (0.0, 1.2, 0.0), (0.0, 1.9, 0.02), (0.0, 2.16, 0.09), (0, 2.14, 0.17)]
    skin(m, BARK, P, (0.045, 0.04, 0.034, 0.028, 0.02), 7, (1.1, 1.0, 0.9), 0, 3, 0.3)
    lantern(m, (0, 1.72, 0.165), 0.12)
    for y in (0.55, 0.62):
        m.lathe(PAINT, [(0.045, 0), (0.058, 0.02), (0.045, 0.04)], 8, (0, y, 0), tint=ROPE, caps=(False, False))


def p_fern_clump(m):
    k = coarse(m)
    for q in range((9, 6, 3)[k]):                                          # broad leaves of a gabi above, feathery fern below
        a, L = q * 2.4, 0.30 + 0.16 * rnd(q, 1)
        h = 0.42 + 0.30 * rnd(q, 3)
        d, s = np.array((math.sin(a), 0, math.cos(a))), np.array((math.cos(a), 0, -math.sin(a)))
        tip = d * L + (0, h, 0)
        m.tube(PAINT, [(0, 0, 0), d * L * 0.35 + (0, h * 0.7, 0), tip], 0.010, 3, (0.10, 0.16, 0.05))
        out = ((0.0, 0.0), (0.13, -0.09), (0.17, 0.06), (0.10, 0.22), (0.0, 0.34), (-0.10, 0.22), (-0.17, 0.06), (-0.13, -0.09))
        V = [tip + s * u + d * v * 0.8 + np.array((0, 0.05 * abs(u) / 0.17 - 0.55 * max(0, v) ** 1.5 - 0.02, 0)) for u, v in out] + [tip + d * 0.12 + (0, -0.015, 0)]
        c = np.array((0.085, 0.19, 0.045)) * (0.7 + 0.5 * rnd(q, 2))
        f = [(8, i, i % 7 + 1 if i else 1) for i in range(1, 8)] + [(8, 0, 1), (8, 7, 0)]
        f = [t for t in f if len(set(t)) == 3]
        m.add(PAINT, V, f + [t[::-1] for t in f], tint=np.array([c * (0.75 if i == 0 else 1.0) for i in range(8)] + [c * 1.35]))
    for q in range((8, 5, 2)[k]):
        w.fern(m, 0.16 * math.sin(q * 2.1), 0.0, 0.16 * math.cos(q * 2.1), 0.46, q * 0.3, (0.75, 1.0, 0.55))


def p_hanging_vine(m):
    """2 m wide, 3 m long, from the top down."""
    for q in range(7 if coarse(m) < 2 else 4):
        x = -0.9 + q * 0.3
        L = 1.4 + 1.5 * rnd(q, 5)
        P = [(x + 0.08 * math.sin(t * 5 + q), 3.0 - L * t, 0.06 * math.cos(t * 4 + q)) for t in np.linspace(0, 1, 6)]
        m.tube(PAINT, P, 0.016, 4, (0.09, 0.075, 0.04))
        for t in np.linspace(0.15, 1, 4):
            p = P[min(5, int(t * 5))]
            m.leaves(*p, 0.16, 0.24, 5, np.array(GREENS['leaf']) * (0.7 + 0.5 * rnd(q, t)), q + t, size=0.3)


def p_hanging_moss(m):
    n = (60, 26, 10)[coarse(m)]
    V, F, C = [], [], []
    for q in range(n):
        x, z = -0.78 + 1.56 * rnd(q, 1), (rnd(q, 2) - 0.5) * 0.22
        L, e = 0.5 + 0.88 * rnd(q, 3), (0.03, 0.06, 0.14)[coarse(m)]
        a, b = rnd(q, 4) * 3, len(V)
        d = np.array((math.cos(a), 0, math.sin(a))) * e
        c = np.array((0.24, 0.29, 0.14)) * (0.55 + 0.6 * rnd(q, 5))
        p = np.array((x, 1.4, z))
        V += [p - d, p + d, p + d * 1.4 - (0.03, L * 0.5, 0), p - d * 1.2 - (0.03, L * 0.5, 0), p - (0, L, 0.02)]
        C += [c * 0.7, c * 0.7, c, c, c * 1.15]
        F += [(b, b + 1, b + 2, b + 3), (b + 3, b + 2, b + 4), (b + 3, b + 2, b + 1, b), (b + 4, b + 2, b + 3)]
    m.add(CLOTH, V, [f for f in F if len(f) == 4], tint=np.array(C))
    m.add(CLOTH, V, [f for f in F if len(f) == 3], tint=np.array(C))
    cane(m, (-0.8, 1.38, 0), (0.8, 1.38, 0), 0.02, plain=True)


def p_winch_engine(m):
    """A diesel winch on a skid that hauls stores up from the forest floor."""
    k = coarse(m)
    for x in (-0.66, 0.66):
        stick(m, (x, 0.13, -1.08), (x, 0.13, 1.08), 0.13, tint=WOOD, sides=8)
    for z in (-0.8, 0.1, 0.85):
        board(m, 1.6, 0.10, 0.2, (0, 0.30, z), tint=WOOD * 1.1)
    red, dark = lin('#7c2f22'), np.array((0.05, 0.05, 0.048))
    m.push(0, 0.35, -0.45)                                                 # engine: crankcase, finned cylinder, tank, flywheel
    m.box(PAINT, 0.62, 0.42, 0.78, (0, 0.21, 0), tint=red, bevel=0.05)
    for q in range(7 if k == 0 else 3):
        m.box(METAL, 0.44 - 0.01 * q, 0.022, 0.42, (0, 0.46 + q * 0.045, -0.10), tint=STEEL * 0.8)
    m.box(METAL, 0.34, 0.32, 0.32, (0, 0.58, -0.10), tint=STEEL * 0.55, bevel=0.02)
    m.lathe(PAINT, [(0.0, -0.32), (0.15, -0.31), (0.17, -0.28), (0.17, 0.28), (0.15, 0.31), (0, 0.32)], 16, (0, 0.92, -0.05), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]]), lin('#8a8f86') * 0.7, caps=(False, False))
    m.lathe(METAL, [(0.05, 0), (0.33, 0.0), (0.345, 0.02), (0.345, 0.08), (0.33, 0.10), (0.24, 0.07), (0.05, 0.09)], 24, (0.34, 0.30, 0.0), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]]), STEEL * 0.7, caps=(False, False))
    m.tube(METAL, [(-0.2, 0.62, -0.1), (-0.40, 0.66, -0.1), (-0.44, 0.8, -0.1), (-0.44, 1.18, -0.1)], 0.035, 8, (0.12, 0.07, 0.045))
    m.lathe(METAL, [(0.035, 0), (0.075, 0.03), (0.075, 0.30), (0.035, 0.33)], 10, (-0.44, 0.84, -0.1), tint=(0.14, 0.08, 0.05), caps=(False, False))
    m.box(DARK, 0.2, 0.2, 0.12, (0.12, 0.62, 0.22), tint=dark, bevel=0.02)
    m.pop()
    side = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]])                  # drum with its rope, between two cheeks
    for x in (-0.52, 0.52):
        m.lathe(METAL, [(0.04, -0.012), (0.40, -0.012), (0.41, 0), (0.40, 0.012), (0.04, 0.012)], 24, (x, 0.83, 0.52), side, lin('#6a6a62') * 0.6, caps=(False, False))
        for z in (-1, 1):
            board(m, 0.07, 0.62, 0.09, (x * 1.12, 0.60, 0.52 + z * 0.24), np.array([[1, 0, 0], [0, math.cos(z * 0.36), math.sin(z * 0.36)], [0, -math.sin(z * 0.36), math.cos(z * 0.36)]]), WOOD * 0.9)
    m.lathe(METAL, [(0.05, -0.68), (0.05, 0.68)], 10, (0, 0.83, 0.52), side, STEEL)
    n = 17 if k == 0 else 1
    for q in range(n):
        x = -0.46 + 0.92 * (q + 0.5) / n
        h = 0.92 / n / 2
        m.lathe(PAINT, [(0.27, -h), (0.27 + h * (k == 0), 0), (0.27, h)], 18, (x, 0.83, 0.52), side, ROPE * (0.85 + 0.25 * rnd(q, 1)), caps=(False, False))
    m.tube(PAINT, [(0.2, 1.10, 0.55), (0.2, 1.08, 0.8), (0.2, 0.75, 1.02), (0.2, 0.36, 1.08)], 0.024, 6, ROPE)
    m.tube(METAL, [(-0.74, 0.35, 0.05), (-0.74, 1.05, 0.0), (-0.70, 1.22, -0.03)], 0.018, 6, STEEL)
    sd.ball(m, PAINT, 0.04, (-0.70, 1.24, -0.03), BLACK * 3, 8)


PROPS = {
    'log_barrier': ('solid', p_log_barrier),
    'crate_stack': ('solid', p_crate_stack),
    'rope_coil_stack': ('solid', p_rope_coil_stack),
    'root_knot': ('solid', p_root_knot),
    'orchid_basket': ('breaks', p_orchid_basket),
    'clay_jar': ('breaks', w.p_clay_jar),
    'bamboo_screen': ('breaks', p_bamboo_screen),
    'lantern_post': ('breaks', p_lantern_post),
    'fern_clump': ('hangs', p_fern_clump),
    'hanging_vine': ('hangs', p_hanging_vine),
    'hanging_moss': ('hangs', p_hanging_moss),
    'fuel_drums': ('explodes', w.p_fuel_drums),
    'winch_engine': ('explodes', p_winch_engine),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    return w.stage_props(PROPS, TreetopsModel, name, location, turn)


# ------------------------------------------------------------------ a whole block
def lights(data):
    """Pressure lamps under the nests and along the walks. Power is in candela."""
    warm = [1.0, 0.70, 0.38]
    n = data['name']
    if data['role'] == 'edge':
        return []
    if n == 'landmark':
        spots = [(2.0, 3.6, 0.9), (2.0, 8.6, 0.9), (2.0, 13.6, -0.9), (-13.2, 2.9, -9), (-18.8, 2.9, 6), (16.0, 2.9, -7.5), (16.0, 2.9, 9)]
    elif n == 'base':
        spots = [(-4.7, 2.7, -5.4), (4.7, 2.7, -5.4)]
    else:                                                                 # one under the inner edge of every second nest
        T = trunks_of(data)
        spots = []
        for q, (x, z, r) in enumerate(T):
            if q % 2 == 0 and r > 0.9 and len(spots) < 3:
                d = math.hypot(x, z) or 1
                spots.append((round(x - x / d * (r + 1.0), 2), 3.0, round(z - z / d * (r + 1.0), 2)))
    return [dict(x=x, y=y, z=z, color=warm, power=36, reach=13) for x, y, z in spots]


def trunks_of(data):
    return [(i['x'], i['z'], i['w']) for i in data['items'] if i['material'] == BARK and i['shape'] == 'cylinder' and i['y'] + i['h'] / 2 > 10]


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False):
    name = name or data.get('name', 'Block')
    plan = data.get('name', name)
    m = TreetopsModel()
    k = coarse(m)
    half = (data['size'][0] / 2, data['size'][1] / 2)
    m.reach = half
    items = [i for i in data['items'] if i['w'] < 80]
    kind = lambda mat, shape=None: [i for i in items if i['material'] == mat and shape in (None, i['shape'])]
    trunks = trunks_of(data)
    decks = kind('deck_plank')
    main = [i for i in decks if i['h'] > 0.17 and i['y'] < 1]
    inside = [i for i in decks if i['h'] > 0.17 and i['y'] > 1]
    ring = [i for i in decks if i['h'] < 0.17]
    roofs = kind('thatch')
    # trunks and what they carry
    for i in kind(BARK, 'cylinder'):
        if i['y'] + i['h'] / 2 > 10:
            s = round(rnd(i['x'], i['z'], 5), 4)
            giant(m, i['x'], i['z'], i['w'], i['y'] + i['h'] / 2 + 1.5, i['top'] * 0.92, s)
    for i in items:
        if i['shape'] == 'leaves':
            t = min(trunks, key=lambda t: math.hypot(t[0] - i['x'], t[1] - i['z']), default=(0, 0, 0))
            near = math.hypot(t[0] - i['x'], t[1] - i['z']) < 0.5
            s = round(rnd(i['x'], i['z'], 6), 4)
            if data['role'] == 'edge':
                for q, t in enumerate(trunks):
                    crown(m, dict(i, x=t[0], z=t[1], y=22 + 2 * rnd(q, 9), w=3.4, h=4.4), s + q * 0.1, 0)
            else:
                crown(m, i, s, t[2] * 0.7 if near else 0)
    for i in items:
        if i['shape'] == 'box' and i['material'] in (BARK, ROOT) and i['rx']:
            s = round(rnd(i['x'], i['y'], i['z']), 4)
            a, _ = limb_ends(i)
            t = min(trunks, key=lambda t: math.hypot(t[0] - a[0], t[1] - a[2]), default=(0, 0, 0))
            limb(m, i, i['material'], s, GREENS[('leaf', 'leaf_dark', 'leaf_light')[int(s * 3)]], t[2] if i['material'] == BARK else 0.7)
    # decks
    for q, i in enumerate(main):
        w.deck(m, *rect(i), i['y'] + 0.09, round(rnd(i['x'], i['z'], 1), 4), tint=np.array((0.92, 0.88, 0.82)) * (0.9 + 0.16 * rnd(i['x'], i['z'])), wide=0.30, thick=0.07, ends=False)
        if k == 0:                                                         # joists close the gaps between the boards
            x0, x1, z0, z1 = rect(i)
            m.add(PAINT, [(x0 + 0.06, i['y'] - 0.03, z1 - 0.06), (x1 - 0.06, i['y'] - 0.03, z1 - 0.06), (x1 - 0.06, i['y'] - 0.03, z0 + 0.06), (x0 + 0.06, i['y'] - 0.03, z0 + 0.06)], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=(0.035, 0.028, 0.02))
    bearers(m, [i for i in kind('timber', 'box') if i['y'] < 0 and i['h'] > 0.4], [t for t in trunks if t[2] > 0.8], 0.2)
    if k < 2 and data['role'] != 'edge':
        for q, i in enumerate(main):
            for x0, z0, x1, z1, other, sgn in rims(i, main, half):
                if other == 'z':
                    a, b, c, d = x0, z0, z1, 0
                    curb(m, x0, z0, x1, z1, 0.0, (0, -sgn), q)
                else:
                    curb(m, x0, z0, x1, z1, 0.0, (-sgn, 0), q)
    for i in inside:
        w.platform(m, i, [], round(rnd(i['x'], i['y']), 4))
    done = set()
    for x, z, r in trunks:                                                 # the nests: four decks round one trunk
        own = [i for i in ring if id(i) not in done and ((abs(i['x'] - x) < 0.02 and abs(i['z'] - z) < 6) or (abs(i['z'] - z) < 0.02 and abs(i['x'] - x) < 6))]
        if own:
            y = own[0]['y']
            own = [i for i in own if abs(i['y'] - y) < 0.01][:4]
            done |= {id(i) for i in own}
            nest(m, x, z, r, own, next((o for o in roofs if abs(o['x'] - x) < 0.05 and abs(o['z'] - z) < 0.05), None), round(rnd(x, z, 4), 4))
    # the great fig, and its roots over a walk
    R = kind(ROOT, 'cylinder')
    if R:
        roots_ring(m, R, 0.3)
    for i in kind(ROOT, 'box'):
        if not i['rx'] and i['w'] > 5:
            root_arch(m, i['z'], round(rnd(i['z'], 7), 4))
    for i in kind(KARST_PLAN):
        rock(m, i, 0.2)
    for i in kind('mist'):
        if i['h'] > 10:
            fall(m, i, 0.4)
    # camp, screens, high walk
    for i in kind(SAWALI_PLAN):
        w.screen(m, i)
    for i in kind('timber'):
        x0, x1, z0, z1 = rect(i)
        if i['shape'] == 'cylinder':
            stick(m, (i['x'], i['y'] - i['h'] / 2, i['z']), (i['x'], i['y'] + i['h'] / 2, i['z']), i['w'], tint=WOOD, sides=8, seed=i['x'])
        elif i['h'] == 0.2 and i['w'] > 15:
            for z in (z0 + 0.9, i['z'], z1 - 0.2):
                stick(m, (x0 + 0.1, i['y'], z), (x1 - 0.1, i['y'], z), 0.1, sides=6, tint=WOOD)
            if k < 2:
                for x in np.arange(x0 + 0.4, x1, 2.35):
                    stick(m, (x, i['y'] + 0.1, z0 + 0.1), (x, i['y'] + 0.1, z1 - 0.1), 0.06, sides=5, tint=WOOD * 0.95)
        elif i['w'] > 20 and i['d'] > 1 and i['y'] > 1:
            w.high_walk(m, i, 0.3)
        elif i['w'] > 20 and i['y'] > 1:
            y = i['y'] - i['h'] / 2
            n = 10 if k < 2 else 5
            for q in range(n):                                             # rails of rope, sagging from post to post
                a, b = x0 + i['w'] * q / n, x0 + i['w'] * (q + 1) / n
                stick(m, (a, y - 0.1, i['z']), (a, y + i['h'], i['z']), 0.05, tint=WOOD, sides=5)
                for up in (0.5, 0.95):
                    sd.rope(m, (a, y + up, i['z']), (b, y + up, i['z']), 0.06, 4 if k == 0 else 2, 0.022, ROPE)
    if plan == 'base':
        o = next(i for i in roofs if i['w'] > 12)
        w.gable(m, o['w'], o['d'], o['h'], (o['x'], o['y'] - o['h'] / 2, o['z']), 0.0, 0.31, COGON, (0.95, 0.9, 0.8), end=SAWALI, wall=0.4)
    if data['role'] != 'edge':
        for l in lights(data):
            lantern(m, (l['x'], l['y'], l['z']), 0.9 if plan not in ('base',) else 0.3)
    understory(m, half, round(rnd(len(plan), len(items)), 4), (3 if half[1] < 6 else 9) * max(1, round(half[0] / 16)))
    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = TreetopsModel()
        for p in data.get('props', []) + [dict(v, id=v['kind']) for v in data.get('vehicles', [])]:
            if p['id'] in PROPS:
                q.push(p['x'], p['y'], p['z'], p['yaw'])
                PROPS[p['id']][1](q)
                q.pop()
        if q.parts:
            q.objects(f'{name} props', root)
    return root


KARST_PLAN, SAWALI_PLAN = 'karst', 'woven_bamboo'


def stopper(m, spans, h):
    """A screen of woven bamboo closes a walk."""
    for x0, x1 in spans:
        w.screen(m, dict(x=(x0 + x1) / 2, z=-15.5, y=h / 2, w=x1 - x0, h=h, d=0.9))


def horizon(m, k):
    """The forest goes on: rows of trunks that pale into the mist, a floor of crowns below, wooded ridges far away."""
    T = si.TOWER
    n = (72, 40, 20)[k]
    a = np.arange(n) / n * 2 * math.pi
    R = (80, 105, 140, 190, 270, 400, 620, 950, 1500, 2400)
    V, C = [], []
    for j, r in enumerate(R):
        t = min(1, j / 9)
        for i in range(n):
            q = r / max(abs(math.cos(a[i])), abs(math.sin(a[i]))) if j < 2 else r
            x, z = math.sin(a[i]) * q, math.cos(a[i]) * q
            ridge = 0.5 + 0.3 * math.sin(2 * a[i] + 0.4) + 0.2 * math.sin(5 * a[i] + 1.7) + 0.08 * math.sin(13 * a[i])
            y = FLOOR + (0 if j == 0 else 5 * rnd(i, j)) + 330 * max(0, t - 0.45) ** 1.6 * max(0.12, ridge)
            V.append((x, y, z))
            C.append((np.array((0.030, 0.055, 0.020)) * (0.6 + 0.8 * rnd(i, j, 2))) * (1 - 0.75 * t) + np.array((0.20, 0.26, 0.26)) * 0.75 * t)
    m.add(T, V, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(len(R) - 1) for i in range(n)], tint=np.array(C), smooth=True)
    g = np.random.default_rng(5)
    for q in range((150, 90, 40)[k]):
        r = 80 + 210 * g.random() ** 1.5
        b = g.uniform(0, 2 * math.pi)
        rr = r / max(abs(math.cos(b)), abs(math.sin(b))) if r < 110 else r
        x, z = math.sin(b) * rr, math.cos(b) * rr
        far = min(1, (r - 70) / 260)
        bark = np.array((0.11, 0.085, 0.062)) * g.uniform(0.7, 1.2) * (1 - far) + np.array((0.22, 0.27, 0.27)) * far
        leaf = np.array((0.055, 0.095, 0.032)) * g.uniform(0.6, 1.3) * (1 - far * 0.8) + np.array((0.20, 0.26, 0.25)) * far * 0.8
        t, top = g.uniform(0.9, 1.9), g.uniform(17, 27)
        m.lathe(T, [(t * 1.7, FLOOR), (t * 1.05, FLOOR + 5), (t * 0.7, top)], (7, 5, 4)[k], (x, 0, z), tint=bark, caps=(False, False))
        for h in range((4, 2, 1)[k]):
            e = g.uniform(3.4, 6.5) * (1 if k < 2 else 1.4)
            at = np.array((x + g.uniform(-4, 4) * (k < 2), top + g.uniform(-2.5, 2.5), z + g.uniform(-4, 4) * (k < 2)))
            U, F = sd_ball(k)
            v = U * (1 + 0.28 * np.sin(U[:, :1] * 7 + q) * np.cos(U[:, 2:] * 6 + h)) * e * (1, 0.5, 1)
            m.add(T, v, F, at, tint=np.clip(leaf * (0.65 + 0.5 * np.clip(U[:, 1:2], -0.6, 1)), 0, 1), smooth=True)


def sd_ball(k):
    import sabit_abo as sa
    return sa.ball((1, 1, 0)[k])


MODEL = 'TreetopsModel'
GROUND = 'none'
EYES = {
    'landmark': [((-15, 1.75, 11), (2, 6.0, 0), 20), ((-7, 1.75, 0.8), (6, 4.5, 0), 20)],
    'plaza': [((-1.2, 1.75, 12), (9, 3.0, -12), 22), ((5, 1.75, 5), (12.5, 1.0, -14), 24)],
    'dense-a': [((0.6, 1.75, 15), (-0.2, 2.2, 0), 22), ((0, 1.75, 2.5), (0, 3.0, -8), 20)],
}
SHEET = dict(
    title='TREETOPS', under='Two times of day in the crowns: a misty dawn, and a night of lamps.',
    times=dict(misty_dawn='Low sun through the trunks, mist on the forest floor', firefly_night='Moonlight, lamps under the nests'),
    layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32), ('crossing-b', -16, 64)],
    views=dict(wide=((-46, -54, 30), (0, 6, 2), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), balete=((-14, -7, 1.8), (2, 1, 6.5), 20)),
    gain=dict(), close_time='misty_dawn', close=[
        ('The great fig from the main deck', (-9, 2.0, 1.7), (1, 0, 3.2), 26), ('A nest round a trunk', (-14, 27, 1.7), (-25, 23, 5.0), 26), ('Lashed decks above the drop', (-11.5, -6, 1.7), (-3, 2, -2.5), 28)],
)

if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'treetops')
