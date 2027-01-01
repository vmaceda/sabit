"""SABIT: Manila Zoo. Winding paths of stamped concrete between empty enclosures: made rock, thick glass, timber viewing decks under thatch, big trees.

    python sabit_manila_zoo.py --props all DIR
    python sabit_manila_zoo.py --block NAME DIR

No animal is in a pen: the signs say where they went. Y up, north is -Z, metres.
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
import sabit_malls as ml  # noqa: E402
import sabit_mall_props as mp  # noqa: E402
import sabit_sealife as sl  # noqa: E402
import sabit_treetops as tt  # noqa: E402
import sabit_wild as w  # noqa: E402
import sabit_landmarks as lm  # noqa: E402
from sabit_wild import PLANK, COGON, LEAF, RICE, METAL, PAINT, CLOTH, DARK, RUBBER, GLOW, WATER, I3, STEEL, BLACK, lin, rnd, coarse, board, stick  # noqa: E402

PATH, LITTER, ROCK, LIME, BARK, GLASS, LAWN = 'zoo_path', 'jungle_litter', 'rockwork', 'lime_plaster', 'bark_giant', 'glass', 'promenade_lawn'
w.TILES.update({PATH: 3.0, LITTER: 2.0, ROCK: 4.0, LIME: 3.0, BARK: 2.0, LAWN: 2.0})
LIMIT, BIG, MOST_SETS = 42000, 66000, 10
TILE = w.tiles(PATH, LITTER, LAWN, ROCK, LIME, BARK, PLANK, COGON, LEAF, RICE)
SMALL = ()
STAND_IN = {LEAF: 'leaf_cards_fine'}
NEUTRAL = {ROCK: (0.30, 0.56)}                                            # the grey of sprayed concrete, not brown clay
COBBLE = 'none'
KEEP_LIME = True                        # its houses are plastered, and it brings no wall of its own
STREET = True
WALL_SETS = (LIME, ROCK)
LEAN_FROM = 3
SHARE = (1.0, 0.30, 0.10)
PI = math.pi
WOOD = np.array((0.74, 0.66, 0.56))
GREENS = {'leaf': (0.60, 0.72, 0.10), 'leaf_dark': (0.42, 0.56, 0.08)}
WHITE = np.array((0.80, 0.78, 0.72))
SIGN = lin('#24492f')
CREAM = np.array((1.0, 0.93, 0.80))
FRAME = np.array((0.055, 0.075, 0.06))

CANE = np.array((1.30, 1.02, 0.58))                                    # seasoned bamboo, laid over the plank picture
PALE = np.array((0.98, 0.97, 0.94))                                    # fair-faced concrete
PENS = {'tiger': ('BENGAL TIGER', 'Panthera tigris'), 'white_tiger': ('WHITE TIGER', 'Panthera tigris'), 'lion': ('AFRICAN LION', 'Panthera leo'), 'zebra': ('ZEBRA', 'Equus quagga'),
        'crocodile': ('CROCODILE', 'Crocodylus porosus'), 'deer': ('PHILIPPINE DEER', 'Rusa marianna'), 'ostrich': ('OSTRICH', 'Struthio camelus'), 'macaque': ('MACAQUE', 'Macaca fascicularis'),
        'capybara': ('CAPYBARA', 'Hydrochoerus hydrochaeris'), 'peacock': ('PEAFOWL', 'Pavo cristatus')}
HOUSES = {'dense-a': ('REPTILE HOUSE', 'ANIMAL MUSEUM', 'SNAKES', 'LIZARDS'), 'dense-b': ('BUTTERFLY GARDEN', 'ORCHID ROOM', 'COCOON ROOM', 'NECTAR BAR'), 'dense-c': ('FERN HOUSE', 'PALM HOUSE', 'HERB ROOM', 'SEED ROOM'),
          'base': ('KINDER ZOO', 'FEED STORE', 'ANIMAL CLINIC', 'NURSERY')}


def manila_zoo_material(name):
    if name == GLASS:
        return ml.material(name, 'manila_zoo')
    return w.material(name)


class ZooModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return manila_zoo_material(name)


rect = tt.rect


def block3(m, mat, x0, x1, y0, y1, z0, z1, tint, **k):
    m.box(mat, x1 - x0, y1 - y0, z1 - z0, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), tint=tint, **k)


def words(m, text, x, y, z, wide, tall, tint=WHITE, font='light'):
    """Painted words in a real typeface: only the fronts of the letters."""
    L = coarse(m)
    if L < 2:
        V, F = lm._glyphs(text, font, 0.1, 1 - L)
        k = min(tall, wide / V[:, 0].max())
        F = [f for f in F if min(V[i][2] for i in f) > 0.09]
        V = V * (k, k, 0) + (x - V[:, 0].max() * k / 2, y - k / 2, z + 0.012)      # clear of its board: a file's coordinates are rounded to a few millimetres
        was, m.dear = getattr(m, 'dear', False), True
        m.add(PAINT, V, F, tint=tint, normal=(0, 0, 1))
        m.dear = was


# ------------------------------------------------------------------ ground
def ground(m, i, soil, wet=()):
    """Stamped concrete: darker along the beds and in the hollows where water stands."""
    x0, x1, z0, z1 = rect(i)
    y = i['y'] + i['h'] / 2
    s = (1.6, 4.0, 16.0)[coarse(m)]
    n, k = max(1, round((x1 - x0) / s)), max(1, round((z1 - z0) / s))
    X, Z = np.meshgrid(np.linspace(x0, x1, n + 1), np.linspace(z0, z1, k + 1))
    v = np.stack([X, np.full_like(X, y), Z], -1).reshape(-1, 3)
    c = 0.80 + 0.32 * w.noise(X * 0.22 + 3, 1.5, Z * 0.22 + 7).reshape(-1) + 0.10 * w.noise(X * 0.9, 4.0, Z * 0.9).reshape(-1)
    for q in soil:
        a0, a1, b0, b1 = rect(q)
        d = np.hypot(np.maximum(0, np.maximum(a0 - v[:, 0], v[:, 0] - a1)), np.maximum(0, np.maximum(b0 - v[:, 2], v[:, 2] - b1)))
        c *= 1 - 0.28 * np.exp(-d / 0.8)
    m.add(PATH, v, [(b * (n + 1) + a, (b + 1) * (n + 1) + a, (b + 1) * (n + 1) + a + 1, b * (n + 1) + a + 1) for b in range(k) for a in range(n)], tint=c[:, None] * np.array((1.16, 1.19, 1.20)), normal=(0, 1, 0))


def bed(m, i, half, rock=()):
    """Leaf litter behind a low edge of stones. Where the edge meets the path ferns lean over it."""
    x0, x1, z0, z1 = rect(i)
    y, L = i['y'] + i['h'] / 2, coarse(m)
    s = (1.7, 4.0, 16.0)[L]
    n, k = max(1, round((x1 - x0) / s)), max(1, round((z1 - z0) / s))
    X, Z = np.meshgrid(np.linspace(x0, x1, n + 1), np.linspace(z0, z1, k + 1))
    t = 0.62 + 0.7 * w.noise(X * 0.5, 2.0, Z * 0.5).reshape(-1)
    v = np.stack([X, np.full_like(X, y), Z], -1).reshape(-1, 3)
    m.add(LITTER, v, [(b * (n + 1) + a, (b + 1) * (n + 1) + a, (b + 1) * (n + 1) + a + 1, b * (n + 1) + a + 1) for b in range(k) for a in range(n)], tint=t[:, None] * np.array((1.0, 0.97, 0.90)), normal=(0, 1, 0))
    for a, b, c, d, face in ((x0, x1, z0, z0, '-z'), (x0, x1, z1, z1, '+z'), (x0, x0, z0, z1, '-x'), (x1, x1, z0, z1, '+x')):
        at = a if 'x' in face else c
        if abs(at) > half['x' not in face] - 0.05:
            continue
        s = 1 if face[0] == '+' else -1
        if 'x' in face:
            block3(m, ROCK, *sorted((a, a - s * 0.22)), 0, y + 0.05, c, d, (0.86, 0.84, 0.80), skip=('-y',))
        else:
            block3(m, ROCK, a, b, 0, y + 0.05, *sorted((c, c - s * 0.22)), (0.86, 0.84, 0.80), skip=('-y',))


def gateway(m, i, names, seed):
    along, half = i['w'] > i['d'], max(i['w'], i['d']) / 2
    out = 0 if i['z'] > 1 else PI if i['z'] < -1 else PI / 2 if i['x'] > 0 else -PI / 2
    m.push(i['x'], 0, i['z'], out)
    w_ = half - 0.5
    for z in (-0.16, 0.16):
        stick(m, (-half, i['y'], z), (half, i['y'], z), 0.10, sides=7, tint=WOOD * 0.9, seed=z)
    if coarse(m) < 2:
        for e in (-1, 1):
            stick(m, (e * w_, 5.7, 0), (e * (w_ - 0.9), i['y'] - 0.05, 0), 0.07, sides=6, tint=WOOD * 0.8, seed=e)
        name = 'MANILA ZOO' if w_ > 4 else ('AVIARY', 'LAGOON', 'GARDENS')[int(seed * 7) % 3]
        half_b = 1.9 if w_ > 4 else 1.15
        board(m, 2 * half_b, 0.5, 0.06, (0, 6.02, 0), tint=(0.60, 0.54, 0.46))
        for e in (-1, 1):
            m.tube(METAL, [(e * half_b * 0.8, 6.25, 0), (e * half_b * 0.8, 6.75, 0)], 0.012, 4, STEEL * 0.6)
            m.push(0, 0, 0, 0 if e > 0 else PI)
            words(m, name, 0, 6.02, 0.035, half_b * 1.7, 0.27, np.array((0.86, 0.74, 0.46)))
            m.pop()
    m.pop()


def growth(m, half, beds, solid, seed, count):
    """Ferns, grass and broad leaves on the beds, thick along the walls."""
    L = coarse(m)
    if L == 2:
        return
    g = np.random.default_rng(int(seed * 997) + 5)
    inside = lambda q, x, z, r: abs(x - q['x']) < abs(q['w']) / 2 + r and abs(z - q['z']) < abs(q['d']) / 2 + r
    done = 0
    for _ in range(count * 6):
        if done >= (count, count // 3)[L]:
            break
        x, z = g.uniform(-half[0] + 0.5, half[0] - 0.5), g.uniform(-half[1] + 0.5, half[1] - 0.5)
        if not any(inside(q, x, z, -0.45) for q in beds) or any(inside(q, x, z, 0.12) for q in solid):
            continue
        done += 1
        near = any(inside(q, x, z, 0.9) for q in solid)
        if near and done % 4 == 0:                                            # shrubs with big dark leaves against the walls
            h = g.uniform(0.9, 1.7)
            m.leaves(x, h * 0.55, z, 0.62, h * 0.5, (16, 8)[L], np.array((0.30, 0.50, 0.17)) * g.uniform(0.7, 1.25), done + seed, size=0.72)
            continue
        if done % 11 == 5:
            blossom(m, x, 0.1, z, g.uniform(0.55, 0.95), done * 0.37 + seed)
            continue
        if done % 5 == 0 and L == 0:
            m.push(x, 0.12, z, g.uniform(0, 6))
            broad(m, g.uniform(0.5, 0.95), done + seed)
            m.pop()
        else:
            w.fern(m, x, 0.12, z, g.uniform(0.26, 0.5) * (1.15 if near else 0.75), done * 0.7 + seed, np.array((0.74, 0.95, 0.5)) * g.uniform(0.65, 1.1))


def blossom(m, x, y, z, h, seed):
    """A bush in flower: bougainvillea or hibiscus."""
    hue = np.array(((0.62, 0.05, 0.26), (0.70, 0.10, 0.05), (0.78, 0.42, 0.06), (0.72, 0.62, 0.60))[int(seed * 7) % 4])
    m.leaves(x, y + h * 0.55, z, h * 0.62, h * 0.45, (20, 9)[min(1, coarse(m))], np.array(GREENS['leaf']) * 0.9, seed, size=0.55)
    for q in range((22, 8)[min(1, coarse(m))]):
        a, e = q * 2.4 + seed, 0.25 + 1.1 * rnd(q, seed)
        p = np.array((x + math.sin(a) * math.cos(e * 0.8) * h * 0.66, y + h * 0.5 + math.sin(e) * h * 0.55, z + math.cos(a) * math.cos(e * 0.8) * h * 0.66))
        u, v, s = np.array((math.cos(a), 0.2, -math.sin(a))), np.array((math.sin(a) * 0.5, 0.8, math.cos(a) * 0.5)), 0.05 + 0.03 * rnd(q, 4)
        m.add(PAINT, [p + u * s, p + v * s, p - u * s, p - v * s], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=hue * (0.7 + 0.6 * rnd(q, seed, 2)))


def broad(m, h, seed):
    """A clump of gabi: heart-shaped leaves on long stems."""
    out = ((0.0, 0.0), (0.13, -0.09), (0.17, 0.06), (0.10, 0.22), (0.0, 0.34), (-0.10, 0.22), (-0.17, 0.06), (-0.13, -0.09))
    for q in range(6):
        a, L = q * 2.4 + seed, h * (0.45 + 0.3 * rnd(q, seed))
        hh, k = h * (0.7 + 0.4 * rnd(q, seed, 1)), h / 0.55
        d, s = np.array((math.sin(a), 0, math.cos(a))), np.array((math.cos(a), 0, -math.sin(a)))
        tip = d * L + (0, hh, 0)
        m.tube(PAINT, [(0, 0, 0), d * L * 0.35 + (0, hh * 0.7, 0), tip], 0.012, 3, (0.10, 0.16, 0.05))
        V = [tip + (s * u + d * v * 0.9 + np.array((0, 0.05 * abs(u) / 0.17 - 0.5 * max(0, v) ** 1.5, 0))) * k for u, v in out]
        c = np.array((0.075, 0.18, 0.04)) * (0.7 + 0.6 * rnd(q, seed, 2))
        f = [(0, i, i + 1) for i in range(1, 7)]
        m.add(PAINT, V, f + [t[::-1] for t in f], tint=np.array([c * 1.3] + [c * (0.8 + 0.3 * rnd(i, q)) for i in range(7)]))


# ------------------------------------------------------------------ made rock
def rockwall(m, i, seed, moss=True):
    """Sprayed concrete carved into ledges, along a box of the plan. It leaves the box by a hand's breadth at most."""
    L = coarse(m)
    long, thick, y0, h = max(i['w'], i['d']), min(i['w'], i['d']), i['y'] - i['h'] / 2, i['h']
    m.push(i['x'], y0, i['z'], 0.0 if i['w'] >= i['d'] else PI / 2)
    n = max(1, round(long / (1.15, 2.6, 8.0)[L]))
    up = [(1.1, 0.0), (0.92, 0.42), (1.05, 0.62), (0.60, 1.0)] if L == 0 else [(1.05, 0.0), (0.95, 0.6), (0.62, 1.0)] if L == 1 else [(1.0, 0.0), (0.9, 1.0)]
    ring = [(a, b) for a, b in up] + [(-a, b) for a, b in up[::-1]]
    k = len(ring)
    V, C = [], []
    for q in range(n + 1):
        x = -long / 2 + long * q / n
        for j, (a, b) in enumerate(ring):
            wob = (w.noise(x * 1.3 + seed * 7, b * h * 1.6 + 3, (1 if a > 0 else 5) + seed) - 0.5) * (0 if L == 2 else 1)
            top = (w.noise(x * 0.9 + seed * 3, 9.0, seed) - 0.6) * 0.22 * b * (L < 2) * min(1, h)
            V.append((x, b * h + top, a * thick / 2 + (0.16 * wob * np.sign(a) if 0 < b < 1 else 0)))
            green = min(1, 1.4 * w.noise(x * 0.7 + seed, b * 2.0, 4.0 + (a > 0)) * (1 - b))
            C.append(np.array((1.0, 0.98, 0.94)) * (0.72 + 0.4 * b) * (1 - np.array((0.42, 0.18, 0.5)) * green * moss))
    F = [(q * k + j, (q + 1) * k + j, (q + 1) * k + j + 1, q * k + j + 1) for q in range(n) for j in range(k - 1)]
    F += [tuple(range(k)), tuple(range(n * k, n * k + k))[::-1]]
    m.add(ROCK, V, F, tint=np.array(C), smooth=True)
    m.pop()


def penwall(m, i, seed, pens):
    """The wall of a pen: sprayed rock to the animals, and to the visitors fair concrete behind a screen of bamboo, with green hanging over the top."""
    L = coarse(m)
    along = i['w'] >= i['d']
    long, thick, h = max(i['w'], i['d']), min(i['w'], i['d']), i['h']

    def wild(px, pz):
        for x, _, z, nx, nz, wide, free, *_ in pens:
            a, c = (px - x) * nx + (pz - z) * nz, abs((px - x) * nz + (pz - z) * nx)
            if -0.3 < a < free + 3.2 and c < wide / 2 + 0.4:
                return True
        return False
    for e in (-1, 1):
        yaw = (0 if e > 0 else PI) if along else (PI / 2 if e > 0 else -PI / 2)
        sx, sz = math.sin(yaw), math.cos(yaw)
        inside = wild(i['x'] + sx * (thick / 2 + 0.3), i['z'] + sz * (thick / 2 + 0.3))
        m.push(i['x'], 0, i['z'], yaw)
        z = thick / 2
        if inside:
            n, k = max(1, round(long / (2.0, 3.2, 9)[L])), (3, 2, 1)[L]
            V, C = [], []
            for a in range(n + 1):
                for b in range(k + 1):
                    u = -long / 2 + long * a / n
                    V.append((u, h * b / k, z + (0.16 * (w.noise(u * 1.1 + seed * 7, b * 1.9, seed) - 0.35) if L < 2 and 0 < a < n else 0)))
                    C.append(np.array((1.0, 0.98, 0.94)) * (0.62 + 0.42 * b / k))
            m.add(ROCK, V, [(a * (k + 1) + b, (a + 1) * (k + 1) + b, (a + 1) * (k + 1) + b + 1, a * (k + 1) + b + 1) for a in range(n) for b in range(k)], tint=np.array(C), smooth=True)
        else:
            n = max(1, round(long / (2.4 if L < 2 else 20)))
            for q in range(n):
                u0, u1 = -long / 2 + long * q / n, -long / 2 + long * (q + 1) / n
                c = PALE * (0.80 + 0.10 * rnd(q, seed))
                m.add(LIME, [(u0, 0, z), (u1, 0, z), (u1, h, z), (u0, h, z)], [(0, 1, 2, 3)], tint=np.array([c * 0.72, c * 0.72, c, c]))
                if L < 2 and q:
                    block3(m, DARK, u0 - 0.012, u0 + 0.012, 0.1, h, z, z + 0.004, BLACK * 3, skip=('-z', '-y', '+y'))
                if L < 2 and (q + int(seed * 10)) % 2 == 0 and u1 - u0 > 1.4:      # a screen of canes on two rails
                    k = int((u1 - u0 - 0.3) / (0.165, 0.34)[L])
                    for j in range(k):
                        u = u0 + 0.2 + (j + 0.5) * (u1 - u0 - 0.4) / k
                        y1 = h + 0.10 + 0.22 * rnd(j, q, seed)
                        m.tube(PLANK, [(u, 0.25, z + 0.06), (u, y1, z + 0.06)], (0.082, 0.16)[L], 3, CANE * (0.70 + 0.45 * rnd(j, seed, q)))
                    for y in (0.7, h - 0.5):
                        m.tube(PLANK, [(u0 + 0.1, y, z + 0.13), (u1 - 0.1, y, z + 0.13)], 0.04, 5, CANE * 0.6)
                elif L < 2:                                                       # a creeper over the edge
                    for j in range((3, 2)[L]):
                        u = u0 + (u1 - u0) * (j + 0.3 + 0.4 * rnd(j, q, seed)) / (3, 2)[L]
                        m.leaves(u, h - 0.35 - 0.5 * rnd(q, j, seed), z + 0.05, 0.6, 0.75, (13, 7)[L], np.array((0.32, 0.52, 0.18)) * (0.75 + 0.5 * rnd(j, q)), q * 3 + j + seed, size=0.5)
        m.pop()
    x0, x1, z0, z1 = rect(i)
    block3(m, LIME, x0 - 0.04, x1 + 0.04, h - 0.02, h + 0.10, z0 - 0.04, z1 + 0.04, PALE * 0.78, skip=())
    for x, yaw in (((x0, -PI / 2), (x1, PI / 2)) if along else ((z0, PI), (z1, 0))):
        m.push(x if along else i['x'], 0, i['z'] if along else x, yaw)
        m.add(LIME, [(-thick / 2, 0, 0), (thick / 2, 0, 0), (thick / 2, h, 0), (-thick / 2, h, 0)], [(0, 1, 2, 3)], tint=PALE * 0.75)
        m.pop()


def outcrop(m, i, seed):
    """The high rocks at the back of a pen: three stones that lean on each other, with a dry ledge."""
    r, h = i['w'], i['h']
    keep, m.level = m.level, max(1, m.level)
    c = (0.98, 0.96, 0.92)
    sl.rock(m, (i['x'], -0.05, i['z']), (r, h, r), int(seed * 90), ROCK, c)
    for q in range((3, 2, 0)[coarse(m)]):
        a = seed * 6 + q * 2.1
        s = 0.45 + 0.15 * rnd(seed, q)
        sl.rock(m, (i['x'] + math.sin(a) * r * 0.72, -0.05, i['z'] + math.cos(a) * r * 0.72), (r * s, h * (0.22 + 0.24 * rnd(q, seed)), r * s), int(seed * 50) + q, ROCK, np.array(c) * 0.92)
    m.level = keep


# ------------------------------------------------------------------ trees
def shade(m, at, r, h, hue):
    """The dark inside of a crown, so that the sky does not shine through the leaves."""
    n = (7, 5, 4)[coarse(m)]
    m.lathe(CLOTH, [(0.02, -h * 0.7), (r * 0.8, -h * 0.5), (r, 0.0), (r * 0.6, h * 0.7), (0.02, h)], n, tuple(at), tint=np.array(hue) * 0.16, caps=(False, False))


def tree(m, x, z, h, r, hue, seed, trunk=0.24, y=0.0):
    """A rain tree: a flared trunk that forks at half height, five limbs, a wide layered crown."""
    L = coarse(m)
    ys = np.array((0, 0.08, 0.3, 0.55, 0.78)) if L < 2 else np.array((0, 0.78))
    P = [(x + 0.18 * math.sin(seed * 8 + t * 4) * t, y - 0.1 + h * t, z + 0.18 * math.cos(seed * 5 + t * 5) * t) for t in ys]
    R = trunk * (np.array((1.75, 1.1, 0.95, 0.85, 0.6)) if L < 2 else np.array((1.2, 0.7)))
    tt.skin(m, BARK, P, R, (12, 7, 4)[L], (1.05, 1.0, 0.92), 0.07 if L < 2 else 0, 5, round(seed, 2))
    n = (6, 5, 3)[L]
    hue = np.array(GREENS[hue])
    for q in range(n):
        a = seed * 6 + q / n * 2 * PI + 0.5 * (rnd(seed, q) - 0.5)
        far = r * (0.62 + 0.3 * rnd(seed, q, 2))
        tip = np.array((x + math.sin(a) * far, y + h * (0.93 + 0.14 * rnd(seed, q, 3)), z + math.cos(a) * far))
        if L < 2:
            b = np.array(P[3]) + (0, h * 0.05 * (q % 3), 0)
            tt.skin(m, BARK, tt.curve(b, tip, (5, 3)[L], sag=-0.25), np.linspace(trunk * 0.42, trunk * 0.12, (5, 3)[L]), (6, 4)[L], (0.9, 0.86, 0.78), 0.0, 3, round(seed + q, 2))
        shade(m, tip, r * 0.34, r * 0.17, hue)
        m.leaves(*tip, r * 0.58, r * 0.30, (74, 34, 15)[L], hue * (0.72 + 0.5 * rnd(seed, q, 5)), seed + q, size=(0.80, 1.0, 1.4)[L])
    shade(m, (x, y + h * 1.08, z), r * 0.52, r * 0.2, hue)
    m.leaves(x, y + h * 1.08, z, r * 0.78, r * 0.34, (96, 40, 16)[L], hue * 1.1, seed + 0.7, size=(0.84, 1.05, 1.5)[L])


# ------------------------------------------------------------------ pens
def cane(m, a, b, r, tint=1.0, seed=0.0, sides=7):
    """A pole of bamboo with its joints."""
    L = coarse(m)
    a, b = np.asarray(a, float), np.asarray(b, float)
    stick(m, a, b, r, tint=CANE * tint * (0.86 + 0.28 * rnd(seed, a[0], a[2])), sides=sides, seed=seed)
    long = np.linalg.norm(b - a)
    if L == 0 and r > 0.045 and abs((b - a)[1]) > 0.9 * long:
        for y in np.arange(0.35, long - 0.1, 0.84):
            p = a + (b - a) * y / long
            m.lathe(PLANK, [(r * 1.0, -0.03), (r * 1.16, 0), (r * 1.0, 0.03)], 5, tuple(p), tint=CANE * tint * 0.62, caps=(False, False))


def glazing(m, i, seed, kind):
    """Clear sheets as high as a storey between slim posts, on a low kerb, and the board that says who lives here."""
    L = coarse(m)
    long, y0, y1 = max(i['w'], i['d']), i['y'] - i['h'] / 2, i['y'] + i['h'] / 2
    out = (0 if i['z'] < 0 else PI) if i['w'] > i['d'] else (PI / 2 if i['x'] < 0 else -PI / 2)
    m.push(i['x'], 0, i['z'], out)
    m.add(GLASS, [(-long / 2, y0, 0), (long / 2, y0, 0), (long / 2, y1, 0), (-long / 2, y1, 0)], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=(0.80, 0.92, 0.90))
    n = max(1, round(long / 2.6))
    for q in range(n + 1):
        x = -long / 2 + long * q / n
        block3(m, METAL, x - 0.03, x + 0.03, y0 - 0.1, y1, -0.05, 0.05, FRAME * 1.6, skip=('-y',))
    for y, h in ((y0, 0.04), (y1, 0.05)):
        block3(m, METAL, -long / 2, long / 2, y - h, y + h, -0.06, 0.06, FRAME * 1.6, skip=('-x', '+x'))
    if L < 2:                                                                 # a steel rail to lean on, and the board on two legs before the kerb
        m.tube(METAL, [(-long / 2 + 0.1, 1.02, 0.30), (long / 2 - 0.1, 1.02, 0.30)], 0.022, 6, STEEL * 1.1)
        for x in np.linspace(-long / 2 + 0.1, long / 2 - 0.1, n + 1):
            m.tube(METAL, [(x, 0.3, 0.30), (x, 1.02, 0.30)], 0.018, 5, STEEL)
        name, latin = PENS[kind]
        x = -long / 2 + long * (0.5 / n + math.floor(n * rnd(seed, 3)) / n)
        for e in (-0.6, 0.6):
            cane(m, (x + e, 0.1, 0.52), (x + e, 1.50, 0.42), 0.035, seed=e)
        m.push(x, 1.16, 0.50, 0, )
        block3(m, PLANK, -0.80, 0.80, -0.30, 0.30, -0.04, 0.0, CANE * 0.7)
        block3(m, PAINT, -0.75, 0.75, -0.26, 0.26, 0.0, 0.012, SIGN, skip=('-z',))
        words(m, name, 0, 0.08, 0.014, 1.36, 0.17)
        words(m, latin, 0, -0.12, 0.014, 0.95, 0.075, lin('#e0b45a'))
        m.pop()
    m.pop()


def banner(m, i, kind, seed):
    """The cross pole between two tall canes, with a cloth that bears the name."""
    along = i['w'] > i['d']
    long = max(i['w'], i['d'])
    m.push(i['x'], 0, i['z'], 0 if along else PI / 2)
    for y in (i['y'] + 0.04, i['y'] - 0.07):
        cane(m, (-long / 2, y, 0), (long / 2, y, 0), 0.05, seed=seed)
    if coarse(m) < 2:
        V, k = [], 9
        for r in range(4):
            for q in range(k):
                x = -1.25 + 2.5 * q / (k - 1)
                V.append((x, i['y'] - 0.12 - 1.0 * r / 3, 0.05 * math.sin(x * 3 + r + seed * 9) * r / 3))
        F = [(r * k + q, (r + 1) * k + q, (r + 1) * k + q + 1, r * k + q + 1) for r in range(3) for q in range(k - 1)]
        m.add(CLOTH, V, F + [f[::-1] for f in F], tint=np.array(((0.055, 0.20, 0.10), (0.10, 0.28, 0.34), (0.42, 0.20, 0.05))[int(seed * 30) % 3]))
        for yaw in (0, PI):
            m.push(0, 0, 0, yaw)
            words(m, PENS[kind][0], 0, i['y'] - 0.52, 0.075, 2.2, 0.30)
            m.pop()
    m.pop()


def lookout(m, plate, posts, rails, roof, seed):
    """The viewing deck over the front of a pen: boards on beams, braced log posts, rails, thatch."""
    L = coarse(m)
    x0, x1, z0, z1 = rect(plate)
    top, along = plate['y'] + plate['h'] / 2, plate['d'] > plate['w']
    block3(m, PATH, x0, x1, top - 0.04, top, z0, z1, np.array((1.25, 1.28, 1.30)), skip=('-y',))
    block3(m, LIME, x0 + 0.02, x1 - 0.02, top - 0.20, top - 0.04, z0 + 0.02, z1 - 0.02, PALE * 0.86, skip=('+y',))
    for e in (-1, 1):                                                         # two beams below, and a cane along each edge
        u = 0.95 * e
        if along:
            block3(m, LIME, plate['x'] + u - 0.1, plate['x'] + u + 0.1, top - 0.42, top - 0.2, z0 + 0.03, z1 - 0.03, PALE * 0.8, skip=('+y',))
        else:
            block3(m, LIME, x0 + 0.03, x1 - 0.03, top - 0.42, top - 0.2, plate['z'] + u - 0.1, plate['z'] + u + 0.1, PALE * 0.8, skip=('+y',))
    for p in posts:
        m.lathe(LIME, [(0.17, 0.0), (0.155, 0.15), (0.155, top - 0.42)], (12, 8, 5)[L], (p['x'], 0, p['z']), tint=PALE * 0.82, caps=(False, False))
        if L < 2:                                                             # above the deck three canes tied together
            for q in range(3):
                a = q * 2.09 + 0.5
                cane(m, (p['x'] + 0.06 * math.sin(a), top, p['z'] + 0.06 * math.cos(a)), (p['x'] + 0.10 * math.sin(a), 6.62, p['z'] + 0.10 * math.cos(a)), 0.050, seed=q + p['x'], sides=6)
            for y in (top + 0.9, 5.9):
                m.lathe(CLOTH, [(0.125, -0.06), (0.13, 0.06)], 8, (p['x'], y, p['z']), tint=(0.10, 0.07, 0.04), caps=(False, False))
        else:
            stick(m, (p['x'], top, p['z']), (p['x'], 6.62, p['z']), 0.11, tint=CANE * 0.9, sides=4)
    for i in rails:
        balustrade(m, i)
    if roof:                                                                  # the shade: canes side by side on two bearers
        a0, a1, b0, b1 = rect(roof)
        y, long = roof['y'], max(roof['w'], roof['d'])
        for e in (-0.95, 0.95):
            a, b = ((roof['x'] + e, y - 0.05, b0), (roof['x'] + e, y - 0.05, b1)) if along else ((a0, y - 0.05, roof['z'] + e), (a1, y - 0.05, roof['z'] + e))
            cane(m, a, b, 0.065, 0.85, seed=e)
        n = round(long / (0.25, 0.5, 1.6)[L])
        for q in range(n):
            u = (q + 0.5) / n
            over = 0.10 + 0.10 * rnd(q, seed)
            a, b = ((a0 - over, y + 0.05, b0 + long * u), (a1 + over, y + 0.05, b0 + long * u)) if along else ((a0 + long * u, y + 0.05, b0 - over), (a0 + long * u, y + 0.05, b1 + over))
            if L < 2:
                m.tube(PLANK, [a, b], (0.085, 0.14)[L], (4, 3)[L], CANE * (0.75 + 0.4 * rnd(q, seed, 2)))
            else:
                c, h = long / n * 0.48, 0.03
                m.box(PLANK, *((a1 - a0, h, 2 * c) if along else (2 * c, h, b1 - b0)), (((a0 + a1) / 2, y + 0.05, a[2]) if along else (a[0], y + 0.05, (b0 + b1) / 2)), tint=CANE * 0.85)


def balustrade(m, i):
    """Posts, a broad top rail, and upright slats as close together as the rules ask."""
    L = coarse(m)
    x0, x1, z0, z1 = rect(i)
    y0, y1, long, along = i['y'] - i['h'] / 2, i['y'] + i['h'] / 2, max(i['w'], i['d']), i['w'] >= i['d']
    m.push(i['x'], 0, i['z'], 0 if along else PI / 2)
    board(m, long, 0.05, 0.12, (0, y1 - 0.025, 0), tint=CANE)
    board(m, long, 0.07, 0.05, (0, y0 + 0.14, 0), tint=WOOD * 0.85)
    if L == 2:
        board(m, long, 0.7, 0.02, (0, (y0 + y1) / 2, 0), tint=WOOD * 0.55)
    else:
        for q in range(max(2, round(long / 2.0)) + 1):
            t = -long / 2 + 0.05 + (long - 0.1) * q / max(2, round(long / 2.0))
            board(m, 0.09, y1 - y0 - 0.05, 0.09, (t, (y0 + y1) / 2 - 0.025, 0), tint=WOOD * 0.9)
        n = round(long / (0.20, 0.55)[L])
        for q in range(n):
            t = -long / 2 + long * (q + 0.5) / n
            m.box(PLANK, 0.045 * (1, 2)[L], y1 - y0 - 0.22, 0.035, (t, (y0 + y1) / 2 + 0.04, 0), tint=CANE * (0.75 + 0.4 * rnd(q, t)), skip=('-y', '+y'))
    m.pop()


def inhabit(m, pen, seed):
    """Lawn, water and what its lodger likes. Across the pen is x, into it is z."""
    x, y, z, nx, nz, wide, free, kind, _ = pen
    L = coarse(m)
    m.push(x, 0, z, math.atan2(nx, nz))
    deep = free + 2.6
    dry, bare = {'lion': (0.85, 0.5), 'zebra': (0.7, 0.45), 'ostrich': (0.9, 0.6), 'crocodile': (0.3, 0.75), 'macaque': (0.2, 0.35)}.get(kind, (0.15, 0.25))
    g = (0.75, 1.6, 5.0)[L]
    n, k = max(2, round((wide + 0.5) / g)), max(2, round(deep / g))
    X, Z = np.meshgrid(np.linspace(-wide / 2 - 0.25, wide / 2 + 0.25, n + 1), np.linspace(0.05, deep, k + 1))
    f = w.noise(X * 0.55 + seed * 9, 2.0, Z * 0.55).reshape(-1)
    Y = np.full_like(X, y - 0.005)
    V = np.stack([X, Y, Z], -1).reshape(-1, 3)
    green = np.array((1.0, 1.05, 0.85)) * (1 - dry) + np.array((1.9, 1.35, 0.62)) * dry
    C = (0.62 + 0.55 * f)[:, None] * green
    worn = np.exp(-((Z - 0.9) / 0.5) ** 2).reshape(-1) * 0.7 + bare * np.clip((f - 0.55) * 4, 0, 1)     # a beaten track along the glass
    C = C * (1 - 0.65 * worn[:, None]) + np.array((0.95, 0.62, 0.36)) * 0.65 * worn[:, None]
    m.add(LAWN, V, [(b * (n + 1) + a, (b + 1) * (n + 1) + a, (b + 1) * (n + 1) + a + 1, b * (n + 1) + a + 1) for b in range(k) for a in range(n)], tint=C)
    e = 1 if seed > 0.5 else -1
    if kind in ('crocodile', 'capybara', 'tiger', 'white_tiger'):             # a pool with a stone rim, level with the lawn
        a, b = (wide * 0.34, free * 0.40) if kind == 'crocodile' else (min(2.0, wide * 0.24), free * 0.28)
        cx, cz = -e * (wide / 2 - a - 0.4), 0.9 + b
        q = np.arange((28, 16, 8)[L]) / (28, 16, 8)[L] * 2 * PI
        r = 1 + 0.10 * np.sin(q * 3 + seed * 6)
        edge = [(cx + a * u * math.sin(v), y + 0.012, cz + b * u * math.cos(v)) for u, v in zip(r, q)]
        m.add(WATER, edge + [(cx, y + 0.012, cz)], [(i, (i + 1) % len(q), len(q)) for i in range(len(q))], tint=(0.045, 0.085, 0.070), normal=(0, 1, 0))
        if L < 2:
            keep, m.level = L, 2
            for i, p in enumerate(edge[::(2, 2)[L]]):
                s = 0.20 + 0.14 * rnd(i, seed)
                sl.rock(m, (cx + (p[0] - cx) * 1.05, y - 0.06, cz + (p[2] - cz) * 1.06), (s * 1.3, s * 0.75, s), i, ROCK, (0.95, 0.92, 0.84))
            m.level = keep
    if L < 2:
        m.push(e * min(wide / 2 - 1.5, 3.2), y - 0.02, free + 0.2, 0.3 * e)
        if kind in ('tiger', 'white_tiger', 'lion', 'macaque', 'peacock'):    # a fallen trunk to climb
            P = tt.curve((-1.4, 0.2, 0), (1.2, 0.85, 0.3), 6, sag=0.1, side=0.12)
            tt.skin(m, BARK, P, np.linspace(0.20, 0.13, 6), 8, (1.0, 0.95, 0.86), 0.06, 4, 0.3, cap=True)
            tt.skin(m, BARK, tt.curve(P[3], P[3] + (0.3, 0.8, 0.1), 3), (0.08, 0.06, 0.03), 5, (0.95, 0.9, 0.82), 0, 3, 0.1)
        if kind == 'macaque':                                                 # a frame of canes with ropes
            for q in (-1.2, 1.2):
                cane(m, (q, 0, 0.5), (q, 3.1, 0.5), 0.06, seed=q)
            for h in (1.5, 2.9):
                cane(m, (-1.5, h, 0.5), (1.5, h, 0.5), 0.05, seed=h)
            m.tube(CLOTH, [(-0.5, 2.9, 0.5), (-0.42, 2.0, 0.46), (-0.5, 1.0, 0.5)], 0.022, 5, (0.42, 0.33, 0.20))
            m.tube(RUBBER, [(0.5 + 0.32 * math.sin(q * 0.7854), 2.2 + 0.32 * math.cos(q * 0.7854), 0.5) for q in range(9)], 0.085, 6, BLACK * 1.6)
        if kind in ('zebra', 'deer', 'ostrich'):                              # a hay rack
            for q in (-0.7, 0.7):
                for s in (-1, 1):
                    stick(m, (q, 0, 0.35 * s), (q, 1.15, -0.25 * s), 0.035, tint=WOOD, sides=5)
            for s in (-1, 1):
                stick(m, (-0.8, 1.05, 0.22 * s), (0.8, 1.05, 0.22 * s), 0.03, tint=WOOD, sides=5)
            sl.rock(m, (0, 0.5, 0), (0.72, 0.52, 0.26), 5, COGON, (1.25, 1.10, 0.55))
        m.pop()
        for q in range((18, 7)[L]):                                           # tufts along the walls
            a = rnd(q, seed, 7)
            u, v = ((a - 0.5) * (wide - 0.4), deep - 0.25 - 0.9 * rnd(q, seed, 8)) if q % 2 else (((q // 2) % 2 * 2 - 1) * (wide / 2 - 0.1 - 0.35 * rnd(q, seed, 5)), 0.4 + (deep - 0.6) * a)
            w.fern(m, u, y - 0.02, v, 0.24 + 0.26 * rnd(q, seed, 9), q * 0.7 + seed, np.array((0.74, 0.95, 0.5)) * (0.7 + 0.5 * rnd(q, 3)) * (1 - 0.0 * dry))
    m.pop()


def entrance(m, items, seed):
    """The way in: a round white roof with the sky in its middle, boards below, columns that fork like trees, a crown of bamboo, cut letters on the edge."""
    L = coarse(m)
    of = lambda k: [i for i in items if i['material'] == k]
    P = of('canopy')
    cx, cz = sum(i['x'] for i in P) / 4, sum(i['z'] for i in P) / 4
    y0, y1, R, r = P[0]['y'] - P[0]['h'] / 2, P[0]['y'] + P[0]['h'] / 2, 5.5, 2.0
    n = (64, 32, 16)[L]
    ml.hoop(m, PAINT, cx, cz, R, y0, y1, n, WHITE * 1.08)
    ml.hoop(m, PAINT, cx, cz, r, y0, y1, n, WHITE * 1.08, True)
    ml.annulus(m, LIME, cx, cz, r, R, y1, n, PALE * 0.85)
    ml.annulus(m, PLANK, cx, cz, r + 0.15, R - 0.25, y0, n, np.array((1.15, 0.86, 0.58)), up=False)
    for a, b in ((r, r + 0.15), (R - 0.25, R)):
        ml.annulus(m, PAINT, cx, cz, a, b, y0 - 0.02, n, WHITE, up=False)
    ml.hoop(m, PAINT, cx, cz, R - 0.25, y0 - 0.02, y0, n, WHITE, True)
    ml.hoop(m, PAINT, cx, cz, r + 0.15, y0 - 0.02, y0, n, WHITE)
    if L < 2:
        for q in range(16):
            t = q * PI / 8 + 0.2
            ml.lampshade(m, cx + math.sin(t) * 3.9, y0, cz + math.cos(t) * 3.9, 0.10)
        ml.hoop(m, GLOW, cx, cz, R + 0.004, y0 + 0.03, y0 + 0.07, n, np.array((1.0, 0.72, 0.38)))
    m.dear = L < 2                                                           # the thinning must not eat the branches
    for i in of('fork'):
        x, z = i['x'], i['z']
        T = np.array((1.25, 0.95, 0.66))
        m.lathe(LIME, [(0.42, 0), (0.40, 0.28), (0.30, 0.34)], (14, 9, 6)[L], (x, 0, z), tint=PALE * 0.7, caps=(False, False))
        stick(m, (x, 0.3, z), (x, 2.7, z), 0.20, 0.17, T, (12, 8, 5)[L], seed=x + z)
        for q in range(5 if L < 2 else 3):
            t = q / (5 if L < 2 else 3) * 2 * PI + x
            d = np.array((math.sin(t), 0, math.cos(t)))
            tip = np.array((x, y0, z)) + d * 1.15
            out = tip - (cx, y0, cz)
            k = np.hypot(out[0], out[2])
            tip = np.array((cx, y0, cz)) + out * np.clip(k, r + 0.3, R - 0.35) / k
            V = tt.curve((x, 2.5, z), tip, (5, 3, 2)[L], sag=-0.12) if L < 2 else [(x, 2.5, z), tip]
            for a, b in zip(V, V[1:]):
                stick(m, a, b, 0.095, 0.085, T * (0.85 + 0.2 * rnd(q, x)), (8, 5, 3)[L], seed=q)
    g = np.random.default_rng(3)
    for i in of('crown'):                                                    # canes that stand like a bamboo grove
        for q in range((9, 5, 2)[L]):
            a, e = g.uniform(0, 6.28), g.uniform(0.05, 0.75)
            x, z = i['x'] + math.sin(a) * e, i['z'] + math.cos(a) * e
            h = y1 + g.uniform(1.5, 3.1)
            stick(m, (x, y1 - 0.02, z), (x + (x - cx) * 0.06, h, z + (z - cz) * 0.06), (0.06, 0.09, 0.22)[L], tint=CANE * g.uniform(0.75, 1.15), sides=(6, 4, 3)[L], seed=q)
    m.dear = False
    if L < 2:
        for yaw, text in ((0, 'MANILA ZOO'), (PI, 'MANILA ZOO')):            # letters of steel, bent along the edge
            m.push(cx, 0, cz, yaw)
            V, F = lm._glyphs(text, 'sans', 0.10, 3 - L)
            tall = 0.78
            wide = V[:, 0].max() * tall
            A = (V[:, 0] * tall - wide / 2) / R
            rr = R - 0.12 + V[:, 2]
            m.dear = True
            m.add(PAINT, np.stack([np.sin(A) * rr, y1 + 0.10 + V[:, 1] * tall, np.cos(A) * rr], -1), F, tint=np.array((0.10, 0.085, 0.07)))
            m.dear = False
            for t in np.linspace(-wide / 2 / R, wide / 2 / R, 9):
                m.tube(METAL, [(math.sin(t) * (R - 0.1), y1, math.cos(t) * (R - 0.1)), (math.sin(t) * (R - 0.1), y1 + 0.2, math.cos(t) * (R - 0.1))], 0.014, 4, STEEL * 0.6)
            m.pop()
    return {id(i) for k in ('canopy', 'fork', 'crown') for i in of(k)}


def elephant(m, items):
    """A cast elephant on a plinth, in memory of the old one."""
    L = coarse(m)
    low, body = sorted((i for i in items if i['material'] == 'statue'), key=lambda i: i['y'])
    x0, x1, z0, z1 = rect(low)
    for q in range(3):                                                       # a stepped plinth
        e = (2 - q) * 0.16
        block3(m, LIME, x0 - e, x1 + e, low['h'] * q / 3, low['h'] * (q + 1) / 3, z0 - e, z1 + e, PALE * (0.66 + 0.08 * q), skip=('-y',))
    d = np.load(os.path.join(_HERE, '..', 'stages', 'manila_zoo', 'animals', 'elephant.npz'))
    P, N, F = (d[f'{k}{L}'] for k in 'PNF')
    s = 0.86
    V = P * s + (low['x'], low['h'], low['z'] - 0.35)
    c = np.array((0.30, 0.285, 0.265)) * (0.62 + 0.5 * np.clip(0.5 + 0.5 * N[:, 1:2], 0, 1)) * (0.85 + 0.3 * w.noise(P[:, 0] * 3, P[:, 1] * 3, P[:, 2] * 3).reshape(-1, 1))
    m.dear = L < 2
    m.add(PAINT, V, [tuple(f) for f in F], tint=c, smooth=True)
    m.dear = False
    if L < 2:
        for e in (-1, 1):
            m.push(x1 + 0.005 if e > 0 else x0 - 0.005, 0.32, low['z'], e * PI / 2)
            block3(m, METAL, -0.8, 0.8, 0.30, 0.56, 0, 0.02, lin('#6b4f28'), skip=('-z',))
            words(m, 'OUR GENTLE GIANT', 0, 0.44, 0.022, 1.45, 0.16, lin('#e8cf94'))
            m.pop()


def falls(m, i):
    """A cliff of made rock in the water, with a lip that the falls come over."""
    L = coarse(m)
    x0, x1, z0, z1 = rect(i)
    for q in range((9, 6, 3)[L]):
        k = (9, 6, 3)[L]
        z = z0 + 0.5 + (z1 - z0 - 1.0) * q / (k - 1)
        mid = abs(z - i['z']) < 1.7
        sl.rock(m, ((x0 + x1) / 2 + 0.15, -1.6, z), (0.80, (4.25 if mid else 3.6) + 0.5 * rnd(q, 2) * (not mid), 0.95), q + 3, ROCK, (0.92, 0.89, 0.80))
    block3(m, ROCK, x0 + 0.02, x1, -1.6, 2.66, z0 + 0.6, z1 - 0.6, (0.70, 0.70, 0.62), skip=('-y',))
    if L < 2:
        for q in range(14):
            w.fern(m, x1 - 0.3 - 0.5 * rnd(q, 1), 2.6, z0 + 0.3 + (z1 - z0 - 0.6) * rnd(q, 2), 0.3 + 0.2 * rnd(q, 3), q, np.array((0.7, 0.95, 0.45)))


# ------------------------------------------------------------------ houses
def house(m, b, g, roof, name, seed):
    """A plastered house on a foot of made rock; its front is a row of lit glass cases, each a small landscape."""
    L = coarse(m)
    x0, x1, z0, z1 = rect(b)
    H = b['h']
    side = g['w'] < g['d']
    yaw = (PI / 2 if g['x'] > b['x'] else -PI / 2) if side else (0 if g['z'] > b['z'] else PI)
    W, D = (b['d'], b['w']) if side else (b['w'], b['d'])
    m.push(b['x'], 0, b['z'], yaw)
    m.push(0, 0, D / 2)
    wash = CREAM * (0.86 + 0.16 * rnd(seed, 1))
    low, high, deep = 0.72, 3.0, 1.0
    foot = lambda y: np.array(wash) * (0.55 + 0.45 * min(1, y / 1.2))
    # the other three walls, damp at the foot
    for a, c, f in (((-W / 2, 0), (-W / 2, -D), 1), ((W / 2, -D), (W / 2, 0), 1), ((-W / 2, -D), (W / 2, -D), 1)):
        (ax, az), (cx, cz) = a, c
        for p, q in ((0, 1.2), (1.2, H)):
            v = [(ax, p, az), (cx, p, cz), (cx, q, cz), (ax, q, az)]
            m.add(LIME, v, [(3, 2, 1, 0)], tint=np.array([foot(p), foot(p), foot(q), foot(q)]))
    block3(m, LIME, -W / 2 + 0.01, W / 2 - 0.01, H - 0.05, H + 0.30, -D + 0.30, -0.30, wash * 0.9, skip=('-y', '+y'))   # closes the eaves
    # front: piers, sill, head
    n = max(1, round(W / 2.7))
    door = int(rnd(seed, 4) * n) if n > 2 else -1
    bay = W / n
    block3(m, LIME, -W / 2, W / 2, high, H, -0.3, 0, wash, skip=('-z', '-x', '+x'))
    if L < 2:
        block3(m, PAINT, -W / 2, W / 2, high + 0.02, high + 0.12, 0, 0.05, SIGN * 0.8, skip=('-z',))
    for q in range(n + 1):
        x = -W / 2 + bay * q
        a, c = max(-W / 2, x - 0.22), min(W / 2, x + 0.22)
        block3(m, LIME, a, c, low, high, -0.3, 0, wash * 0.96, skip=('-z', '-y', '+y'))
    for q in range(n):
        a, c = -W / 2 + bay * q + 0.22, -W / 2 + bay * (q + 1) - 0.22
        if q == door:
            block3(m, PAINT, a, c, 0, high, -0.12, -0.06, (0.05, 0.10, 0.07), skip=('-z',))
            mid = (a + c) / 2
            block3(m, PLANK, mid - 0.5, mid + 0.5, 0.1, 2.25, -0.06, -0.02, (0.62, 0.72, 0.6), skip=('-z',))
            for y in (0.12, 1.1, 2.12):
                block3(m, PLANK, mid - 0.5, mid + 0.5, y, y + 0.12, -0.02, 0.0, (0.5, 0.6, 0.5), skip=('-z',))
            m.tube(METAL, [(mid + 0.38, 1.0, 0.0), (mid + 0.38, 1.0, 0.05), (mid + 0.24, 1.0, 0.05)], 0.012, 5, STEEL)
            words(m, 'KEEPERS ONLY', mid, 2.62, -0.05, 1.3, 0.13)
            continue
        case(m, a, c, low, high, deep, round(rnd(seed, q, 7), 3), L)
    gap = (-W / 2 + bay * door + 0.2, -W / 2 + bay * (door + 1) - 0.2) if door >= 0 else None
    for a, c in ((-W / 2, gap[0]), (gap[1], W / 2)) if gap else ((-W / 2, W / 2),):       # the foot of rock stops at the door
        if c - a > 0.3:
            rockwall(m, dict(x=(a + c) / 2, z=-0.10, y=low / 2, w=c - a, d=0.24, h=low), seed + a)
    if L < 2:                                                                # the name over the glass
        wide = min(W - 1.0, 0.30 * len(name) + 0.6)
        board(m, wide, 0.62, 0.07, (0, 3.72, 0.09), tint=(0.60, 0.54, 0.46))
        words(m, name, 0, 3.72, 0.13, wide - 0.4, 0.36, np.array((0.86, 0.74, 0.46)))
        for x in (-wide / 2 + 0.2, wide / 2 - 0.2):
            m.tube(METAL, [(x, 4.02, 0.09), (x, 4.42, 0.02)], 0.012, 4, STEEL * 0.6)
    m.pop()
    m.pop()
    w.gable(m, roof['w'], roof['d'], roof['h'], (roof['x'], roof['y'] - roof['h'] / 2, roof['z']), roof['yaw'], seed, COGON, (1.0, 0.93, 0.80), end=LIME, end_tint=tuple(wash * 0.9), wall=0.03)


def case(m, a, c, y0, y1, deep, seed, L):
    """One lit case behind glass, from a to c."""
    kind = int(seed * 40) % 4
    sky = np.array(((0.045, 0.085, 0.040), (0.135, 0.105, 0.062), (0.035, 0.070, 0.080), (0.075, 0.090, 0.042))[kind])
    dark, z = sky * 0.35, -deep
    m.add(GLOW, [(a, y0, z), (c, y0, z), (c, y1, z), (a, y1, z)], [(0, 1, 2, 3)], tint=np.array([dark, dark, sky * 1.5, sky * 1.5]))
    for u, f in ((a, (0, 1, 2, 3)), (c, (3, 2, 1, 0))):
        m.add(GLOW, [(u, y0, 0), (u, y0, z), (u, y1, z), (u, y1, 0)], [f], tint=np.array([dark * 0.7, dark, sky * 1.4, sky]))
    m.add(LITTER, [(a, y0 + 0.02, 0), (c, y0 + 0.02, 0), (c, y0 + 0.2, z), (a, y0 + 0.2, z)], [(0, 1, 2, 3)], tint=(1.3, 1.2, 1.05))
    m.add(GLOW, [(a, y1 - 0.01, 0), (c, y1 - 0.01, 0), (c, y1 - 0.01, z), (a, y1 - 0.01, z)], [(3, 2, 1, 0)], tint=(0.85, 0.80, 0.62))
    if L < 2:
        w_, mid = c - a, (a + c) / 2
        keep, m.level = L, max(1, L)
        sl.rock(m, (a + w_ * (0.25 + 0.5 * seed), y0, z + 0.35), (w_ * 0.26, 0.5 + 0.5 * rnd(seed, 2), 0.3), int(seed * 99), ROCK, (1.1, 1.05, 0.95))
        tt.skin(m, BARK, tt.curve((a + 0.1, y0 + 0.1, z + 0.4), (c - 0.1, y0 + 1.3 + 0.6 * rnd(seed, 3), z + 0.25), 5, side=0.15), np.linspace(0.075, 0.03, 5), 6, (1.3, 1.2, 1.05), 0.05, 3, 0.4)
        for q in range((5, 2)[L]):
            t = rnd(seed, q, 4)
            w.fern(m, a + 0.25 + (w_ - 0.5) * t, y0 + 0.08, z + 0.25 + 0.5 * rnd(q, seed), 0.24 + 0.16 * rnd(q, 2), q + seed, np.array((1.0, 1.25, 0.62)))
        if kind in (0, 3):
            m.leaves(mid + 0.3 * (seed - 0.5), y1 - 0.3, z + 0.3, w_ * 0.4, 0.22, 12, (0.6, 0.85, 0.38), seed, size=0.34)
        m.level = keep
        for x, y, ww, hh in ((mid, y0 + 0.03, w_, 0.06), (mid, y1 - 0.03, w_, 0.06), (a + 0.03, (y0 + y1) / 2, 0.06, y1 - y0), (c - 0.03, (y0 + y1) / 2, 0.06, y1 - y0)):
            m.box(METAL, ww, hh, 0.07, (x, y, -0.05), tint=FRAME, skip=('-z',))
    m.add(GLASS, [(a, y0, -0.06), (c, y0, -0.06), (c, y1, -0.06), (a, y1, -0.06)], [(0, 1, 2, 3)], tint=(0.75, 0.88, 0.84))


def flyover(m, b, glass, seed):
    """A covered walk from house to house over the path."""
    x0, x1, z0, z1 = rect(b)
    y0, y1 = b['y'] - b['h'] / 2, b['y'] + b['h'] / 2
    block3(m, LIME, x0, x1, y0, y1, z0, z1, CREAM * 0.9)
    if coarse(m) < 2:
        for z in np.linspace(z0 + 0.4, z1 - 0.4, 7):
            stick(m, (x0, y0 - 0.06, z), (x1, y0 - 0.06, z), 0.09, sides=6, tint=WOOD * 0.8, seed=z)
        for s in (-1, 1):
            m.push(0, 0, z1 if s > 0 else z0, 0 if s > 0 else PI)
            block3(m, PAINT, -1.5, 1.5, y0 + 0.62, y0 + 1.18, 0, 0.03, SIGN, skip=('-z',))
            words(m, 'MIND YOUR HEAD', 0, y0 + 0.9, 0.034, 2.7, 0.22)
            m.pop()
    if glass:
        a0, a1, b0, b1 = rect(glass)
        top = glass['y'] + glass['h'] / 2
        m.add(GLASS, [(a0 + 0.1, top, b0 + 0.1), (a1 - 0.1, top, b0 + 0.1), (a1 - 0.1, top, b1 - 0.1), (a0 + 0.1, top, b1 - 0.1)], [(3, 2, 1, 0)], tint=(0.72, 0.88, 0.84))
        for z in np.linspace(b0, b1, 8 if coarse(m) < 2 else 2):
            m.box(METAL, a1 - a0, 0.06, 0.06, (glass['x'], top - 0.01, z), tint=FRAME, skip=('-y',))
        for x in (a0 + 0.05, a1 - 0.05):
            block3(m, METAL, x - 0.05, x + 0.05, top - 0.2, top + 0.03, b0, b1, FRAME, skip=('-y',))


def canopy_net(m, half):
    """The net of the butterfly garden, over the roofs, on steel hoops."""
    if coarse(m) == 2:
        return
    for x in (-9.0, 0.0, 9.0):
        P = [(x, 7.2 + 2.0 * math.sin(t * PI), -15.6 + 31.2 * t) for t in np.linspace(0, 1, 13)]
        m.tube(METAL, P, 0.05, 6, FRAME * 2)
    n = (26, 10)[coarse(m)]
    V, F = [], []
    way = lambda u, t: (u, 7.2 + 2.0 * math.sin(t * PI) - 0.25 * math.sin((u + 9) / 9 * PI) ** 2, -15.6 + 31.2 * t)
    for q in range(n * 2 + 1):                                               # two families of threads, drawn as thin ribbons
        t = q / (n * 2)
        for a, b in zip(np.linspace(-15.6, 15.6, 9), np.linspace(-15.6, 15.6, 9)[1:]):
            p, r = np.array(way(a, t)), np.array(way(b, t))
            k = len(V)
            V += [p + (0, 0, 0.012), p - (0, 0, 0.012), r - (0, 0, 0.012), r + (0, 0, 0.012)]
            F.append((k, k + 1, k + 2, k + 3))
    for u in np.linspace(-15.6, 15.6, n * 2 + 1):
        T = np.linspace(0, 1, 9)
        for a, b in zip(T, T[1:]):
            p, r = np.array(way(u, a)), np.array(way(u, b))
            k = len(V)
            V += [p + (0.012, 0, 0), p - (0.012, 0, 0), r - (0.012, 0, 0), r + (0.012, 0, 0)]
            F.append((k, k + 1, k + 2, k + 3))
    m.add(CLOTH, V, F + [f[::-1] for f in F], tint=(0.10, 0.13, 0.10))


# ------------------------------------------------------------------ the lagoon and the fountain
def lagoon(m, items, seed):
    L = coarse(m)
    of = lambda mat, shape=None: [i for i in items if i['material'] == mat and shape in (None, i['shape'])]
    water = of('lagoon')[0]
    x0, x1, z0, z1 = rect(water)
    top = water['y'] + water['h'] / 2
    floor = next(i for i in of('zoo_soil') if i['y'] < -1)
    v = [(x0, floor['y'] + 0.15, z0), (x1, floor['y'] + 0.15, z0), (x1, floor['y'] + 0.15, z1), (x0, floor['y'] + 0.15, z1)]
    m.add(LITTER, v, [(3, 2, 1, 0)], tint=(0.35, 0.40, 0.28))
    deep = lambda X, Z: np.stack([0.022 + 0.012 * w.noise(X * 0.2, 1, Z * 0.2), 0.036 + 0.016 * w.noise(X * 0.2, 1, Z * 0.2), 0.018 + 0 * X], -1)
    w.sea(m, x0, x1, z0, z1, top, deep, (2.2, 5.0, 12.0)[L])
    for i in of(ROCK, 'box'):                                                # the steps out of the water
        if i['w'] > 15 and i['y'] < 0.1:
            a0, a1, b0, b1 = rect(i)
            y = i['y'] + i['h'] / 2
            block3(m, ROCK, a0, a1, y - 0.42, y, b0, b1, np.array((1.0, 0.98, 0.94)) * (0.55 if y < top + 0.1 else 1.0), skip=('-y', '-x', '+x'))
    for z, s in ((z0, 1), (z1, -1)):                                         # the cut edge of the path above the first step
        m.add(ROCK, [(x0, -0.6, z), (x1, -0.6, z), (x1, 0, z), (x0, 0, z)], [(0, 1, 2, 3)[::s]], tint=(0.9, 0.88, 0.8))
    for x, s in ((x0, 1), (x1, -1)):                                         # the banks: boulders set in mortar
        m.add(ROCK, [(x, -1.6, z0), (x, -1.6, z1), (x, 0, z1), (x, 0, z0)], [(0, 1, 2, 3)[::-s]], tint=np.array([(0.42, 0.46, 0.36)] * 2 + [(0.95, 0.92, 0.85)] * 2))
        if L < 2:
            keep, m.level = m.level, 1
            g = np.random.default_rng(int(x + 50))
            for q in range((13, 7)[L]):
                z = z0 + 1.2 + (z1 - z0 - 2.4) * q / (13, 7)[L] + g.uniform(-0.3, 0.3)
                if abs(z) > 1.9:
                    sl.rock(m, (x + s * 0.12, -0.75, z), (g.uniform(0.35, 0.6), g.uniform(0.65, 0.95), g.uniform(0.4, 0.7)), q + int(x), ROCK, (1.05, 1.03, 0.98))
            m.level = keep
    isle = of(ROCK, 'cylinder')[0]
    r, cx = isle['w'], isle['x']
    n = (30, 16, 9)[L]
    m.lathe(ROCK, [(r, -1.6), (r * 0.99, -0.7), (r * 0.965, -0.35), (r * 0.92, 0.02)], n, (cx, 0, 0), tint=(0.86, 0.84, 0.78), caps=(False, False), smooth=False)
    a = np.arange(n) / n * 2 * PI
    m.add(LITTER, [(cx + math.sin(t) * r * 0.925, 0.05 + 0.04 * rnd(q, 3), math.cos(t) * r * 0.925) for q, t in enumerate(a)] + [(cx, 0.14, 0)], [(q, (q + 1) % n, n) for q in range(n)], tint=(0.9, 0.88, 0.78))
    for i in of(ROCK, 'dome'):
        if abs(i['x']) < 8:
            sl.rock(m, (i['x'], -0.05, i['z']), (i['w'], i['h'], i['w']), 5, ROCK, (0.96, 0.93, 0.85))
    # the old fig
    t = next(i for i in of('bark', 'cylinder') if abs(i['z']) < 0.1 and abs(i['x'] - cx) < 0.1)
    h = t['h']
    if L < 2:
        for q in range((9, 5)[L]):                                           # roots
            b = q * 0.7 + 0.2
            P = tt.curve((cx + math.sin(b) * 0.3, 1.2, math.cos(b) * 0.3), (cx + math.sin(b) * (1.6 + rnd(q)), 0.02, math.cos(b) * (1.6 + rnd(q))), 5, sag=0.22, side=0.2, seed=q)
            tt.skin(m, BARK, P, np.linspace(0.20, 0.05, 5), 6, (0.95, 0.9, 0.82), 0.0, 3, q * 0.3)
    tt.skin(m, BARK, [(cx, -0.1, 0), (cx + 0.05, 1.2, 0.05), (cx, 4.0, 0), (cx, 7.4, 0), (cx, h, 0)], (0.62, 0.40, 0.33, 0.30, 0.12), (16, 9, 5)[L], (1.05, 1.0, 0.92), 0.14, 6, 0.4)
    hue = np.array(GREENS['leaf_dark'])
    for q, i in enumerate(x for x in of('bark', 'box')):
        tt.limb(m, i, BARK, 0.2 + q * 0.3, tuple(hue), 0.3)
    for q in range((11, 8, 5)[L]):
        b, f = q * 2.4, 1.2 + 2.6 * math.sqrt((q + 0.5) / 11)
        m.leaves(cx + math.sin(b) * f, h + 1.0 - 0.16 * f * f * 0.5, math.cos(b) * f, 1.6, 0.75, (52, 34, 20)[L], hue * (0.8 + 0.5 * rnd(q, 8)), q + 0.3, size=(0.85, 1.1, 1.5)[L])
    if L == 0:
        for q in range(16):                                                  # air roots
            b, f = q * 2.1, 0.9 + 2.2 * rnd(q, 6)
            x, z = cx + math.sin(b) * f, math.cos(b) * f
            m.tube(BARK, [(x, 8.6, z), (x + 0.05, 6.5, z + 0.04), (x, 4.2 + 2.0 * rnd(q, 2), z)], 0.018, 4, (0.8, 0.72, 0.6))
    # water lilies and reeds
    if L < 2:
        g = np.random.default_rng(12)
        for q in range((34, 14)[L]):
            b = g.uniform(0, 6.28)
            x, z = (x0 + g.uniform(0.9, 3.4), g.uniform(-9.5, 9.5)) if q % 2 else (x1 - g.uniform(0.9, 3.6), g.uniform(-9.5, 9.5))
            if abs(z) < 1.8:
                z += 3.0 * np.sign(z or 1)
            s, k = g.uniform(0.16, 0.34), 9
            V = [(x, top + 0.02, z)] + [(x + math.sin(b + 0.3 + j / (k - 1) * 5.7) * s, top + 0.028, z + math.cos(b + 0.3 + j / (k - 1) * 5.7) * s) for j in range(k)]
            c = np.array((0.075, 0.17, 0.045)) * g.uniform(0.7, 1.3)
            m.add(PAINT, V, [(0, j, j + 1) for j in range(1, k)], tint=np.array([c * 1.4] + [c] * k), normal=(0, 1, 0))
            if q % 6 == 0:
                for j in range(8):
                    e = j * 0.785
                    p = np.array((x + 0.1, top + 0.10, z))
                    d, o = np.array((math.sin(e), 0.7, math.cos(e))), np.array((math.cos(e), 0, -math.sin(e)))
                    m.add(PAINT, [p, p + d * 0.08 + o * 0.03, p + d * 0.16, p + d * 0.08 - o * 0.03], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=(0.72, 0.36, 0.48))
        for q in range((26, 10)[L]):
            x, z = (x0 + 0.55 if q % 2 else x1 - 0.55), g.uniform(-9.6, 9.6)
            if abs(z) > 2.2:
                w.fern(m, x, top - 0.1, z, g.uniform(0.5, 0.8), q, (0.72, 0.95, 0.42))
    # the bridge in two halves
    m.dear = L < 2
    for i in of('timber', 'box'):
        if abs(i['z']) < 0.01 and i['h'] == 0.2:
            a0, a1, b0, b1 = rect(i)
            w.deck(m, a0, a1, b0, b1, i['y'] + i['h'] / 2, 0.3, 'z', tint=(0.96, 0.90, 0.80))
            for z in (b0 + 0.25, b1 - 0.25):
                stick(m, (a0, -0.18, z), (a1, -0.18, z), 0.13, sides=7, tint=WOOD * 0.8)
            for x in (a0 + 0.9, (a0 + a1) / 2, a1 - 0.6):
                for z in (b0 + 0.05, b1 - 0.05):
                    stick(m, (x, -1.6, z), (x, 1.12, z), 0.075, sides=(8, 5, 4)[L], tint=WOOD * 0.9, seed=x)
        elif i['h'] == 0.1 and i['w'] > 5:
            a0, a1, _, _ = rect(i)
            stick(m, (a0, i['y'], i['z']), (a1, i['y'], i['z']), 0.055, sides=6, tint=CANE * 1.15)
            if L < 2:
                sd.rope(m, (a0 + 0.9, 0.62, i['z']), ((a0 + a1) / 2, 0.62, i['z']), 0.07, 5, 0.018, tt.ROPE)
                sd.rope(m, ((a0 + a1) / 2, 0.62, i['z']), (a1 - 0.6, 0.62, i['z']), 0.07, 5, 0.018, tt.ROPE)
    m.dear = False
    T = [i for i in of('timber', 'cylinder') if i['h'] > 8]
    for i in T:
        stick(m, (i['x'], 0, i['z']), (i['x'], i['h'], i['z']), 0.2, 0.15, WOOD, (10, 7, 4)[L], seed=i['x'])
        s = -1 if i['x'] > cx else 1
        stick(m, (i['x'] - s * 0.3, 8.0, i['z']), (i['x'] + s * 0.95, 8.0, i['z']), 0.09, sides=6, tint=WOOD * 0.85)
        if L < 2:
            for y in (2.0, 5.0, 7.7):
                m.lathe(PAINT, [(0.215, y), (0.215, y + 0.16)], 9, (i['x'], 0, i['z']), tint=tt.ROPE * 0.8, caps=(False, False))
            stick(m, (i['x'], 7.2, i['z']), (i['x'] + s * 0.7, 7.95, i['z']), 0.05, sides=5, tint=WOOD * 0.8)
    if L < 2:
        for a_, b_ in ((T[0], T[1]), (T[2], T[3])):                          # a rope with flags from tower to tower
            A, B = (a_['x'], 7.85, a_['z']), (b_['x'], 7.85, b_['z'])
            sd.rope(m, A, B, 0.9, 12, 0.02, tt.ROPE)
            for q in range(1, 24):
                t = q / 24
                p = np.array(A) * (1 - t) + np.array(B) * t - (0, 0.9 * 4 * t * (1 - t), 0)
                c = lin(('#c8502e', '#e0b03a', '#2f7a58', '#efe6d2')[q % 4]) * 0.85
                m.add(CLOTH, [p + (0, 0, -0.17), p + (0, 0, 0.17), p + (0.06 * math.sin(q), -0.36, 0)], [(0, 1, 2), (2, 1, 0)], tint=c)
    return {id(i) for i in (*of('lagoon'), floor, isle, t, *of('bark', 'box'), *T)} | {id(i) for i in of(ROCK, 'box') if i['w'] > 15 and i['y'] < 0.1} | {id(i) for i in of(ROCK, 'dome') if abs(i['x']) < 8} \
        | {id(i) for i in of('timber', 'box') if i['y'] < 1.5} | {id(i) for i in items if i['shape'] == 'leaves' and abs(i['x'] - cx) < 0.1 and abs(i['z']) < 0.1}


def fountain(m, items, jets):
    L = coarse(m)
    n = (44, 20, 10)[L]
    m.lathe(LIME, [(3.4, 0), (3.38, 0.42), (3.46, 0.44), (3.46, 0.52), (3.0, 0.52), (2.98, 0.1)], n, tint=PALE * 0.9, caps=(False, False), smooth=False)
    a = np.arange(n) / n * 2 * PI
    m.add(WATER, [(math.sin(t) * 3.0, 0.42, math.cos(t) * 3.0) for t in a] + [(0, 0.42, 0)], [(q, (q + 1) % n, n) for q in range(n)], tint=(0.05, 0.14, 0.15), normal=(0, 1, 0))
    for x, y, z, vx, vz, high, part, turn in jets if L < 2 else ():
        m.lathe(METAL, [(0.06, -0.12), (0.05, 0.0), (0.03, 0.05)], 7, (x, y, z), tint=STEEL, caps=(False, True))


# ------------------------------------------------------------------ props
def p_rock(m):
    """2.0 x 1.3 x 1.6"""
    sl.rock(m, (-0.12, -0.04, 0), (0.86, 1.32, 0.74), 8, ROCK, (0.98, 0.95, 0.87))
    sl.rock(m, (0.52, -0.04, 0.22), (0.46, 0.66, 0.48), 3, ROCK, (0.9, 0.88, 0.8))
    if coarse(m) < 2:
        for q in range(4):
            w.fern(m, -0.8 + q * 0.5, 0, 0.62 - 0.2 * (q % 2), 0.22, q + 0.2, (0.7, 0.95, 0.45))


def p_log_bench(m):
    """2.4 x 1.05 x 0.8: half a trunk to sit on, half a trunk to lean on."""
    k = coarse(m)
    side = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]])
    for x in (-0.85, 0.85):
        tt.skin(m, BARK, [(x, 0, 0.05), (x, 0.36, 0.05)], (0.24, 0.23), (12, 8, 5)[k], (1.0, 0.95, 0.86), 0.04, 4, 0.2)
        stick(m, (x, 0.2, -0.26), (x, 1.0, -0.33), 0.07, tint=WOOD * 0.9, sides=7)
    n = (9, 6, 4)[k]
    for y, z, r, up in ((0.40, 0.08, 0.30, 0), (0.80, -0.22, 0.19, -PI / 2 + 0.2)):
        t = np.linspace(-PI, 0, n)
        V = [(x, y + math.sin(a) * r * 0.6 if not up else y + math.cos(a) * r, z + math.cos(a) * r if not up else z + math.sin(a) * r * 0.55) for x in (-1.2, 1.2) for a in t]
        F = [(q, q + 1, n + q + 1, n + q) for q in range(n - 1)]
        m.add(BARK, V, F + [f[::-1] for f in F], tint=(1.0, 0.94, 0.85))
        if not up:
            board(m, 2.4, 0.05, 2 * r, (0, y + 0.012, z), tint=(1.05, 0.95, 0.80))
        else:
            board(m, 2.4, 2 * r, 0.05, (0, y, z + 0.015), tint=(1.05, 0.95, 0.80))


def p_concrete_planter(m):
    """2.4 x 1.1 x 1.0"""
    v0, v1 = (1.12, 0.42), (1.2, 0.5)
    for a, b, y0, y1, c in ((v0, v1, 0.0, 0.62, 0.40), (v1, v1, 0.62, 0.72, 0.46)):
        V = [(sx * p[0], y, sz * p[1]) for p, y in ((a, y0), (b, y1)) for sx, sz in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        m.add(PAINT, V, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], tint=np.array((1.0, 0.95, 0.85)) * c)
    for s in (-1, 1):
        block3(m, PAINT, -1.2, 1.2, 0.60, 0.72, *sorted((s * 0.5, s * 0.40)), np.array((1.0, 0.95, 0.85)) * 0.48)
        block3(m, PAINT, *sorted((s * 1.2, s * 1.1)), 0.60, 0.72, -0.4, 0.4, np.array((1.0, 0.95, 0.85)) * 0.48)
    m.add(LITTER, [(-1.1, 0.64, -0.4), (1.1, 0.64, -0.4), (1.1, 0.64, 0.4), (-1.1, 0.64, 0.4)], [(3, 2, 1, 0)], tint=(0.8, 0.78, 0.7))
    if coarse(m) < 2:
        for s in (-1, 1):                                                    # leaves pressed into the face
            for q in range(4):
                m.push(-0.84 + q * 0.56, 0.33, s * 0.462, 0 if s > 0 else PI)
                V = [(0, -0.15, 0.004), (0.10, 0.0, 0.004), (0, 0.17, 0.02), (-0.10, 0.0, 0.004)]
                m.add(PAINT, V, [(0, 1, 2, 3)], tint=np.array((0.20, 0.30, 0.16)) * (1.0 + 0.3 * (q % 2)))
                m.pop()
    for q in range((9, 6, 3)[coarse(m)]):
        x = -0.95 + 1.9 * (q + 0.5) / (9, 6, 3)[coarse(m)]
        if q % 3 == 1:
            m.push(x, 0.62, 0, q)
            broad(m, 0.42, q * 0.4)
            m.pop()
        w.fern(m, x, 0.62, 0.12 * math.sin(q * 3), 0.40, q * 0.6, (0.72, 1.0, 0.5))


def p_feed_crates(m):
    """1.4 x 1.4 x 1.2: greens, roots and fruit for the kitchens."""
    for q, (x, y, z, yaw, c) in enumerate(((-0.34, 0, 0, 0.03, '#6a8a3a'), (0.35, 0, 0.02, -0.04, '#c87a2a'), (-0.28, 0.48, 0.0, -0.06, '#d8b040'), (0.38, 0.48, -0.02, 0.08, '#5a7a30'), (0.0, 0.94, 0.0, 0.12, '#b8542a'))):
        w.crate(m, 0.66, 0.46, 1.06 - 0.12 * (y > 0.9), (x, y, z), w.turn_y(yaw), (0.95, 0.86, 0.72), lid=y < 0.4)
        if y > 0.4 and coarse(m) < 2 and (y > 0.9 or q == 3):
            for j in range((22, 9)[coarse(m)]):
                sd.ball(m, PAINT, 0.055 + 0.025 * rnd(j, q), (x + 0.24 * (rnd(j, 1, q) * 2 - 1), y + 0.42 + 0.03 * rnd(j, 5), z + 0.40 * (rnd(j, 2, q) * 2 - 1)), lin(c) * (0.7 + 0.5 * rnd(j, 3)), 7)


def p_ticket_box(m):
    """1.2 x 2.0 x 1.2: a booth of boards under a small thatch."""
    for s, t in ((0, 0.52), (PI / 2, 0.52), (PI, 0.52), (-PI / 2, 0.52)):
        m.push(0, 0, 0, s)
        for q in range(4):
            board(m, 1.04, 0.24, 0.03, (0, 0.13 + q * 0.245, t), tint=(0.72, 0.84, 0.66))
        if s != PI:
            m.add(GLASS, [(-0.46, 1.02, t), (0.46, 1.02, t), (0.46, 1.56, t), (-0.46, 1.56, t)], [(0, 1, 2, 3)], tint=(0.72, 0.88, 0.84))
        else:
            board(m, 1.04, 0.55, 0.03, (0, 1.29, t), tint=(0.72, 0.84, 0.66))
        m.pop()
    for x in (-0.5, 0.5):
        for z in (-0.5, 0.5):
            board(m, 0.08, 1.62, 0.08, (x, 0.81, z), tint=WOOD * 0.9)
    board(m, 1.14, 0.04, 0.24, (0, 1.0, 0.56), tint=WOOD * 1.2)
    m.box(DARK, 0.98, 0.02, 0.98, (0, 0.98, 0), tint=BLACK * 3)
    w.pyramid(m, 0.80, 0.42, (0, 1.58, 0), 0.0, 0.4, COGON, (1.0, 0.92, 0.78), eave=0.10) if coarse(m) < 2 else m.lathe(COGON, [(0.82, 1.56), (0.05, 2.0)], 4, tint=(0.9, 0.82, 0.7), phase=PI / 4)
    block3(m, PAINT, -0.44, 0.44, 0.52, 0.80, 0.535, 0.55, SIGN, skip=('-z',))
    words(m, 'TICKETS', 0, 0.66, 0.553, 0.78, 0.17)


def p_drink_cooler(m):
    """1.0 x 1.2 x 0.8: a chest cooler for drinks, on wheels, lid ajar."""
    c = lin('#d84a34') * 0.85
    m.box(PAINT, 0.96, 0.72, 0.72, (0, 0.52, 0), tint=c, bevel=0.03)
    for x in (-0.36, 0.36):
        for z in (-0.26, 0.26):
            m.lathe(RUBBER, [(0.08, -0.03), (0.08, 0.03)], 10, (x, 0.08, z), ml.ACROSS, BLACK * 2)
    m.box(METAL, 1.0, 0.05, 0.76, (0, 0.90, 0), tint=STEEL * 1.4, bevel=0.01)
    for s in (-1, 1):
        m.box(PAINT, 0.46, 0.05, 0.70, (s * 0.245, 0.945, 0), tint=WHITE, bevel=0.015)
        m.tube(METAL, [(s * 0.13, 0.97, 0.22), (s * 0.13, 1.02, 0.22), (s * 0.36, 1.02, 0.22), (s * 0.36, 0.97, 0.22)], 0.012, 5, STEEL)
    for q in range(4 if coarse(m) < 2 else 0):
        m.lathe(GLASS, [(0.034, 0.97), (0.036, 1.09), (0.014, 1.15), (0.014, 1.18)], 9, (-0.36 + q * 0.09, 0, -0.18), tint=lin(('#e8a23a', '#7ab04a', '#c84a30', '#e0d08a')[q]))
    for s in (-1, 1):
        m.push(0, 0, 0, 0 if s > 0 else PI)
        words(m, 'COLD COCONUT', 0, 0.58, 0.364, 0.82, 0.16)
        words(m, 'JUICE', 0, 0.36, 0.364, 0.5, 0.12, lin('#f0c85a'))
        m.pop()


def p_info_board(m):
    """1.6 x 1.8 x 0.2: a map of the paths under a little roof."""
    for x in (-0.72, 0.72):
        board(m, 0.10, 1.66, 0.10, (x, 0.83, 0), tint=WOOD * 0.9)
    m.box(PAINT, 1.36, 0.92, 0.04, (0, 1.10, 0), tint=lin('#dfe3c0') * 0.8)
    for s in (-1, 1):
        board(m, 1.7, 0.025, 0.17, (0, 1.72, s * 0.06), np.array([[1, 0, 0], [0, math.cos(s * 0.6), -math.sin(s * 0.6)], [0, math.sin(s * 0.6), math.cos(s * 0.6)]]), WOOD * 0.8)
        m.push(0, 0, 0, 0 if s > 0 else PI)
        block3(m, PAINT, -0.68, 0.68, 1.40, 1.56, 0.02, 0.026, SIGN, skip=('-z',))
        words(m, 'WALK THIS WAY', 0, 1.48, 0.029, 1.2, 0.09)
        if coarse(m) < 2:
            for q, (x, y, r, c) in enumerate(((-0.42, 1.15, 0.13, '#6a9a4a'), (-0.05, 1.22, 0.10, '#8ab05a'), (0.40, 1.12, 0.16, '#5a8a4a'), (0.05, 0.88, 0.12, '#4f8f9a'), (-0.40, 0.82, 0.10, '#c89a4a'))):
                m.lathe(PAINT, [(r, 0.021), (0, 0.022)], 11, (x, y, 0), ml.LYING, lin(c) * 0.8, caps=(False, False))
            m.tube(PAINT, [(-0.6, 0.98, 0.023), (-0.25, 1.02, 0.023), (0.05, 1.06, 0.023), (0.2, 0.98, 0.023), (0.35, 0.80, 0.023), (0.6, 0.78, 0.023)], 0.014, 4, lin('#c8a878'))
            sd.ball(m, PAINT, 0.03, (0.2, 0.98, 0.03), lin('#d02a1c'), 7)
        m.pop()


def p_glass_terrarium(m):
    """1.4 x 1.5 x 0.6: a case on a cabinet, a branch and ferns in it."""
    for x in (-0.66, 0.66):
        for z in (-0.26, 0.26):
            board(m, 0.06, 0.70, 0.06, (x, 0.35, z), tint=WOOD * 0.8)
    board(m, 1.4, 0.5, 0.56, (0, 0.42, 0), tint=(0.56, 0.62, 0.5), skip=('-y',))
    board(m, 1.4, 0.05, 0.6, (0, 0.70, 0), tint=WOOD)
    m.add(LITTER, [(-0.66, 0.80, -0.26), (0.66, 0.80, -0.26), (0.66, 0.76, 0.26), (-0.66, 0.76, 0.26)], [(3, 2, 1, 0)], tint=(1.0, 0.95, 0.85))
    m.box(GLASS, 1.36, 0.70, 0.56, (0, 1.08, 0), tint=(0.75, 0.9, 0.85), skip=('-y', '+y'))
    m.box(METAL, 1.4, 0.06, 0.6, (0, 1.46, 0), tint=FRAME)
    for x in (-0.69, 0.69):
        for z in (-0.29, 0.29):
            m.box(METAL, 0.025, 0.74, 0.025, (x, 1.09, z), tint=FRAME)
    m.box(GLOW, 1.1, 0.015, 0.1, (0, 1.42, 0), tint=(1.0, 0.95, 0.75))
    if coarse(m) < 2:
        sl.rock(m, (0.35, 0.76, -0.02), (0.22, 0.26, 0.17), 5, ROCK, (1, 0.96, 0.88))
        tt.skin(m, BARK, tt.curve((-0.55, 0.80, 0.1), (0.45, 1.28, -0.1), 5, side=0.1), np.linspace(0.04, 0.018, 5), 6, (1.2, 1.1, 0.95), 0.05, 3, 0.4)
        for q in range(4):
            w.fern(m, -0.45 + q * 0.28, 0.78, 0.08 * (-1) ** q, 0.17, q, (0.85, 1.1, 0.55))


def p_tram_cart(m):
    """1.6 x 2.1 x 4.6: the zoo's electric tram, three benches under a canvas roof. Front to +z."""
    n = lambda k: mp.n_(m, k)
    c, trim, dark = lin('#2f7a4c') * 0.95, lin('#efe3c2') * 0.9, BLACK * 3
    for x in (-0.66, 0.66):
        for z in (-1.42, 1.38):
            m.lathe(RUBBER, [(0.19, -0.09), (0.27, -0.085), (0.285, 0), (0.27, 0.085), (0.19, 0.09)], n(22), (x, 0.285, z), ml.ACROSS, BLACK * 1.6)
            m.lathe(METAL, [(0.17, -0.09), (0.12, 0.0), (0.17, 0.09)], n(14), (x, 0.285, z), ml.ACROSS, trim)
    m.box(DARK, 1.24, 0.16, 4.2, (0, 0.38, 0), tint=dark)
    m.box('car_paint', 1.56, 0.16, 2.3, (0, 0.50, -0.02), tint=c, bevel=0.03)
    m.box('car_paint', 1.56, 0.16, 0.42, (0, 0.50, -2.02), tint=c, bevel=0.03)
    # nose: a rounded cowl, screen, lamps, bumper
    prof = [(2.20, 0.42), (2.27, 0.62), (2.22, 0.86), (2.02, 1.02), (1.72, 1.06), (1.60, 1.04), (1.60, 0.42)]
    k = len(prof)
    V = [(s * hw * (1 if j not in (0, 1, 2) else 0.94), y, z) for s, hw in ((-1, 0.78), (1, 0.78)) for j, (z, y) in enumerate(prof)]
    m.add('car_paint', V, [(j, j + 1, k + j + 1, k + j) for j in range(k - 1)][::1] + [tuple(range(k))[::-1], tuple(range(k, 2 * k))], tint=c)
    for x in (-0.50, 0.50):
        m.lathe(METAL, [(0.115, -0.02), (0.115, 0.03), (0.10, 0.035)], n(16), (x, 0.74, 2.24), ml.LYING, STEEL * 1.8, caps=(False, False))
        m.lathe(GLOW, [(0.10, 0.03), (0.06, 0.05), (0, 0.055)], n(16), (x, 0.74, 2.24), ml.LYING, np.array((1.0, 0.95, 0.8)) * 0.8, caps=(False, False))
        m.box(GLOW, 0.10, 0.05, 0.02, (x * 1.28, 0.56, 2.235), tint=(0.9, 0.35, 0.05))
        m.box(GLOW, 0.10, 0.14, 0.02, (x * 1.3, 0.56, -2.24), tint=(0.55, 0.02, 0.01))
    m.box(METAL, 1.5, 0.10, 0.08, (0, 0.40, 2.27), tint=STEEL * 1.5, bevel=0.02)
    m.box(METAL, 1.5, 0.10, 0.08, (0, 0.40, -2.26), tint=STEEL * 1.5, bevel=0.02)
    m.box(PAINT, 0.62, 0.11, 0.012, (0, 0.72, 2.262), tint=trim)
    mp.words(m, 'TRAM 3', 0, 0.72, 2.27, 0.5, 0.075, SIGN)
    m.add(GLASS, [(-0.70, 1.06, 1.74), (0.70, 1.06, 1.74), (0.68, 1.92, 1.52), (-0.68, 1.92, 1.52)], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=(0.75, 0.88, 0.85))
    # floor, dash, wheel
    m.box(DARK, 1.46, 0.04, 3.9, (0, 0.60, -0.25), tint=dark * 1.6)
    m.box(DARK, 1.42, 0.40, 0.10, (0, 0.84, 1.56), tint=dark)
    m.tube(METAL, [(-0.36, 0.90, 1.52), (-0.36, 1.10, 1.24)], 0.02, 6, STEEL)
    m.tube(RUBBER, [(-0.36 + math.sin(a) * 0.17, 1.12 + math.cos(a) * 0.14, 1.22 + math.cos(a) * 0.08) for a in np.linspace(0, 2 * PI, n(18) + 1)], 0.015, n(6), BLACK * 2)
    # benches of slats on steel frames
    for z in (0.72, -0.36, -1.44):
        for q in range(4):
            board(m, 1.36, 0.028, 0.10, (0, 1.02, z + 0.16 - q * 0.112), tint=(1.05, 0.85, 0.6))
        for q in range(3):
            board(m, 1.36, 0.10, 0.025, (0, 1.17 + q * 0.125, z - 0.27 - q * 0.03), tint=(1.05, 0.85, 0.6))
        for x in (-0.60, 0.60):
            m.tube(METAL, [(x, 0.62, z + 0.18), (x, 1.0, z + 0.18), (x, 1.0, z - 0.22), (x, 1.46, z - 0.34)], 0.018, 5, SIGN)
            m.tube(METAL, [(x, 0.62, z - 0.2), (x, 1.0, z - 0.2)], 0.018, 5, SIGN)
    # posts and the canvas roof with a scalloped edge
    for x in (-0.72, 0.72):
        for z in (1.56, 0.36, -0.86, -2.06):
            m.tube(METAL, [(x, 0.58 if z < 1.5 else 1.04, z + (0.16 if z > 1.5 else 0)), (x, 1.93, z)], 0.022, n(7), trim)
    L = coarse(m)
    stripes = (14, 7, 1)[L]
    cross = [(-0.80, 1.90), (-0.66, 2.0), (-0.35, 2.07), (0, 2.09), (0.35, 2.07), (0.66, 2.0), (0.80, 1.90)]
    for q in range(stripes):
        a, b = -2.28 + 4.1 * q / stripes, -2.28 + 4.1 * (q + 1) / stripes
        hue = (lin('#d8542e') * 0.9 if q % 2 else trim) if L < 2 else lin('#d8542e') * 0.5 + trim * 0.4
        V = [(x, y, z) for z in (a, b) for x, y in cross]
        j = len(cross)
        F = [(i, i + 1, j + i + 1, j + i)[::-1] for i in range(j - 1)]
        m.add(CLOTH, V, F + [f[::-1] for f in F], tint=hue)
        for s in (0, j - 1):
            x, y = cross[s]
            V = [(x, y, a), (x, y, b), (x, y - 0.11, b - 0.05 * (b - a)), (x, y - 0.15, (a + b) / 2), (x, y - 0.11, a + 0.05 * (b - a))]
            m.add(CLOTH, V, [(0, 1, 2, 3, 4), (4, 3, 2, 1, 0)], tint=hue)
    for s in (-1, 1):
        m.push(s * 0.783, 0, -0.02, s * PI / 2)
        mp.words(m, 'ROUND THE PARK', 0, 0.50, 0.004, 1.5, 0.09, trim)
        m.pop()


PROPS = {
    'rock': ('solid', p_rock), 'log_bench': ('solid', p_log_bench), 'concrete_planter': ('solid', p_concrete_planter), 'feed_crates': ('solid', p_feed_crates),
    'ticket_box': ('breaks', p_ticket_box), 'drink_cooler': ('breaks', p_drink_cooler), 'info_board': ('breaks', p_info_board), 'glass_terrarium': ('breaks', p_glass_terrarium),
    'fern_clump': ('hangs', tt.p_fern_clump), 'hanging_vine': ('hangs', tt.p_hanging_vine),
    'tram_cart': ('explodes', p_tram_cart), 'food_truck': ('explodes', mp.p_food_truck),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    return w.stage_props(PROPS, ZooModel, name, location, turn)


# ------------------------------------------------------------------ a whole block
def lights(data):
    """Lamps under the decks and over the glass cases. Power is in candela."""
    if data['role'] == 'edge':
        return []
    out = []
    for i in data['items']:
        if i['material'] == 'timber' and i['shape'] == 'box' and abs(i['y'] - 3.4) < 0.02:
            out.append((i['x'], 3.05, i['z']))
        if i['material'] == 'viewing_glass' and abs(i['y'] - 1.85) < 0.01 and 2 < i['h'] < 2.5:
            d = (0.7 * np.sign(i['x'] - 0) * -1, 0) if i['w'] < i['d'] else (0, 0.7 if i['z'] < 0 else -0.7)
            out.append((round(i['x'] + d[0], 2), 4.25, round(i['z'] + d[1], 2)))
    return [dict(x=x, y=y, z=z, color=[1.0, 0.80, 0.50], power=34, reach=11) for x, y, z in out[:5 * data.get('cells', 1)]]


def lamp(m, l, hang):
    x, y, z = l['x'], l['y'], l['z']
    m.lathe(METAL, [(0.16, 0.0), (0.05, 0.10), (0.03, 0.14)], (10, 7, 4)[coarse(m)], (x, y, z), tint=FRAME, caps=(False, True))
    m.lathe(GLOW, [(0.06, -0.05), (0.075, 0.01), (0.05, 0.05)], (9, 6, 4)[coarse(m)], (x, y, z), tint=sd.shine('#ffd58a', 2.2))
    if hang and coarse(m) < 2:
        m.tube(METAL, [(x, y + 0.13, z), (x, y + hang, z)], 0.008, 3, FRAME)


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False):
    name = name or data.get('name', 'Block')
    plan = data.get('name', name)
    m = ZooModel()
    L = coarse(m)
    half = (data['size'][0] / 2, data['size'][1] / 2)
    m.reach = half
    items = [i for i in data['items'] if i['w'] < 80]
    of = lambda mat, shape=None: [i for i in items if i['material'] == mat and shape in (None, i['shape'])]
    seed = round(sum(map(ord, plan)) * 0.137 % 20, 3)
    near = lambda i, q, r: abs(i['x'] - q['x']) < abs(q['w']) / 2 + r and abs(i['z'] - q['z']) < abs(q['d']) / 2 + r
    done = set()
    soil = [i for i in of('zoo_soil') if i['y'] > -1]
    for i in of(PATH):
        ground(m, i, soil)
    if plan == 'landmark':
        done |= lagoon(m, items, seed)
        done |= entrance(m, items, seed)
        elephant(m, items)
        cliff = next(i for i in of(ROCK, 'box') if abs(i['w'] - 1.6) < 0.01 and i['h'] > 4)
        falls(m, cliff)
        done |= {id(cliff), *(id(i) for i in of('statue'))}
    if plan == 'plaza':
        fountain(m, items, data.get('jets', []))
        done |= {id(i) for i in items if math.hypot(i['x'], i['z']) < 0.1 and i['material'] in (ROCK, 'lagoon')}
    for i in soil:
        if data['role'] == 'edge':
            i = dict(i, h=0.0, y=0.02)
        bed(m, i, half)
    # houses
    names = HOUSES.get(plan, HOUSES['base'])
    homes = [i for i in of('plaster') if i['y'] - i['h'] / 2 < 0.1 and min(i['w'], i['d']) > 1]
    glass = [i for i in of('viewing_glass') if 2 < i['h'] < 2.5]
    for q, b in enumerate(homes):
        g = min(glass, key=lambda i: max(abs(i['x'] - b['x']) - b['w'] / 2, abs(i['z'] - b['z']) - b['d'] / 2, 0) * 9 + math.hypot(i['x'] - b['x'], i['z'] - b['z']))
        roof = min(of('thatch', 'prism'), key=lambda i: math.hypot(i['x'] - b['x'], i['z'] - b['z']))
        done |= {id(b), id(g), id(roof)}
        house(m, b, g, roof, names[q % len(names)], round(rnd(b['x'], b['z'], seed), 3))
    for b in of('plaster'):
        if id(b) in done:
            continue
        done.add(id(b))
        if b['y'] > 3:
            top = next((i for i in of('viewing_glass') if abs(i['h'] - 0.2) < 0.01), None)
            flyover(m, b, top, seed)
        else:                                                                 # the outer wall
            x0, x1, z0, z1 = rect(b)
            H = b['h']
            n = max(1, round(b['w'] / (3.2, 8, 32)[L]))
            for s, z in ((-1, z0), (1, z1)):
                for y0, y1, a, c in ((0, 1.3, 0.55, 0.95), (1.3, H, 0.95, 1.0)):
                    for q in range(n):
                        a0, a1 = x0 + b['w'] * q / n, x0 + b['w'] * (q + 1) / n
                        m.add(LIME, [(a0, y0, z), (a1, y0, z), (a1, y1, z), (a0, y1, z)], [(0, 1, 2, 3)[::s]], tint=np.array([CREAM * a, CREAM * a, CREAM * c, CREAM * c]) * (0.82 + 0.12 * rnd(q, s)))
            block3(m, ROCK, x0, x1, H - 0.02, H + 0.14, z0 - 0.08, z1 + 0.08, (0.85, 0.83, 0.78), skip=('-y',))
            for q in range(n + 1 if L < 2 else 0):
                x = min(x1 - 0.2, max(x0 + 0.2, x0 + b['w'] * q / n))
                block3(m, LIME, x - 0.2, x + 0.2, 0, H + 0.1, z0 - 0.10, z1 + 0.10, CREAM * 0.85, skip=('-y', '+y'))
    if plan == 'dense-b':
        canopy_net(m, half)
    # pens
    decks = [i for i in of('timber', 'box') if abs(i['y'] - 3.4) < 0.02 and abs(i['h'] - 0.2) < 0.01]
    posts, slats, roofs = [i for i in of('timber', 'cylinder') if abs(i['h'] - 6.6) < 0.1], [i for i in of('timber', 'box') if abs(i['h'] - 1.0) < 0.01 and i['y'] < 5], [i for i in of('bamboo', 'box') if abs(i['h'] - 0.14) < 0.01]
    for q, d in enumerate(decks):
        P, R = [i for i in posts if near(i, d, 0.02)], [i for i in slats if near(i, d, 0.05)]
        roof = min(roofs, key=lambda i: math.hypot(i['x'] - d['x'], i['z'] - d['z']))
        done |= {id(i) for i in (d, roof, *P, *R)}
        m.dear = L < 2                                                       # the thinning must not eat its posts
        lookout(m, d, P, R, roof, round(rnd(d['x'], d['z']), 3))
        m.dear = False
    pens = data.get('pens', [])
    lodger = lambda i: min(pens, key=lambda p: math.hypot(p[0] - i['x'], p[2] - i['z']))[7]
    for i in (i for i in of('viewing_glass') if abs(i['h'] - 2.65) < 0.01):
        m.dear = L < 2
        glazing(m, i, round(rnd(i['x'], i['z'], 3), 3), lodger(i))
        m.dear = False
        done.add(id(i))
    for p in pens:
        inhabit(m, p, round(rnd(p[0], p[2], 4), 3))
    for i in of('bamboo'):
        if id(i) in done:
            continue
        if i['shape'] == 'cylinder':
            cane(m, (i['x'], 0, i['z']), (i['x'], i['y'] + i['h'] / 2, i['z']), i['w'] * 0.8, seed=i['x'])
        else:
            banner(m, i, lodger(i), round(rnd(i['x'], i['z']), 3))
    for q, i in enumerate(of(ROCK)):
        if id(i) in done:
            continue
        s = round(rnd(i['x'], i['z'], i['w']), 3)
        if i['shape'] == 'dome':
            outcrop(m, i, s)
        elif i['shape'] == 'box':
            (penwall(m, i, s, pens) if i['h'] > 2.4 else rockwall(m, i, s))
            if i['h'] > 3 and i['w'] > 5 and L < 2:                           # the wall before the keepers' yard
                for e in (-1, 1):
                    m.push(i['x'], 0, i['z'] + e * (i['d'] / 2 + 0.10), 0 if e > 0 else PI)
                    block3(m, PLANK, -1.9, 1.9, 1.35, 2.45, 0, 0.06, (0.62, 0.56, 0.48), skip=('-z',))
                    words(m, 'KEEPER YARD', 0, 2.05, 0.065, 3.3, 0.40, np.array((0.86, 0.74, 0.46)))
                    words(m, 'NO VISITORS PAST THIS WALL', 0, 1.60, 0.065, 3.2, 0.14)
                    m.pop()
    # trees
    crowns = [i for i in items if i['shape'] == 'leaves' and id(i) not in done]
    for i in crowns:
        t = min(of('bark', 'cylinder'), key=lambda t: math.hypot(t['x'] - i['x'], t['z'] - i['z']))
        done.add(id(t))
        s = round(rnd(i['x'], i['z'], 8), 3)
        tree(m, i['x'], i['z'], t['h'], i['w'] * (1.25 if data['role'] != 'edge' else 1.5), i['material'], s)
    # the keepers' shelter, the high walk
    for i in of('timber'):
        if id(i) in done:
            continue
        x0, x1, z0, z1 = rect(i)
        if i['shape'] == 'cylinder':
            stick(m, (i['x'], 0, i['z']), (i['x'], i['y'] + i['h'] / 2, i['z']), i['w'], tint=WOOD * 0.95, sides=(9, 6, 4)[L], seed=i['x'])
        elif abs(i['h'] - 0.25) < 0.01 and i['y'] > 6.5:                      # the gateway: a double beam, braces and the name board
            gateway(m, i, names, seed)
        elif i['w'] > 25 and i['d'] > 1:
            w.high_walk(m, i, 0.6)
        elif i['w'] > 25:
            balustrade(m, dict(i, w=i['w'] - 0.02))
        elif i['w'] > 15:                                                     # rafters and plates of the shelter
            for z in (z0 + 0.2, i['z'], z1 - 0.3):
                stick(m, (x0 + 0.1, i['y'], z), (x1 - 0.1, i['y'], z), 0.10, sides=6, tint=WOOD * 0.85)
            for x in np.arange(x0 + 0.5, x1, 2.3) if L < 2 else ():
                stick(m, (x, i['y'] + 0.1, z0 + 0.1), (x, i['y'] + 0.1, z1 - 0.1), 0.06, sides=5, tint=WOOD * 0.8)
            r = next(q for q in of('thatch', 'prism') if q['w'] > 15)
            w.gable(m, r['w'], r['d'], r['h'], (r['x'], r['y'] - r['h'] / 2, r['z']), r['yaw'], 0.31, COGON, (1.0, 0.93, 0.80), end=COGON, end_tint=(0.7, 0.62, 0.5), wall=0.2)
    solid = [i for i in items if i['shape'] == 'box' and i['material'] in (ROCK, 'plaster') and i['y'] < 3] + [dict(i, w=2 * i['w'], d=2 * i['w']) for i in of(ROCK, 'dome')]
    for x, _, z, nx, nz, wide, free, *_ in pens:
        r, o = free + 2.6, 0.15
        solid.append(dict(x=x + nx * (r / 2 - o), z=z + nz * (r / 2 - o), w=r if nx else wide, d=r if nz else wide))
    growth(m, half, soil, solid, seed, (120 if plan != 'landmark' else 130) if data['role'] != 'edge' else 60)
    for l in lights(data):
        lamp(m, l, 0.25 if l['y'] < 3.1 else 0.0)
        if l['y'] > 4 and L < 2:                                              # a swan neck from the wall
            g = min(glass, key=lambda i: math.hypot(i['x'] - l['x'], i['z'] - l['z']))
            m.tube(METAL, [(l['x'], l['y'] + 0.13, l['z']), (l['x'] * 0.6 + g['x'] * 0.4, l['y'] + 0.27, l['z'] * 0.6 + g['z'] * 0.4), (g['x'], l['y'] + 0.12, g['z'])], 0.014, 5, FRAME)
    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = ZooModel()
        for p in data.get('props', []) + [dict(v, id=v['kind']) for v in data.get('vehicles', [])]:
            if p['id'] in PROPS:
                q.push(p['x'], p['y'], p['z'], p['yaw'])
                PROPS[p['id']][1](q)
                q.pop()
        if q.parts:
            q.objects(f'{name} props', root)
    return root


def stopper(m, spans, h):
    """A wall of made rock closes the way."""
    for n, (x0, x1) in enumerate(spans):
        rockwall(m, dict(x=(x0 + x1) / 2, z=-15.5, y=h / 2, w=x1 - x0, h=h, d=0.9), 0.3 + n)


def horizon(m, k):
    """A belt of park trees, and the city above it."""
    ml.city(m, k, seed=71)
    g = np.random.default_rng(8)
    for q in range((90, 60, 30)[k]):                                         # outside the wall, which stands 85 m from the middle
        a, r = (q + g.uniform(-0.3, 0.3)) / (90, 60, 30)[k] * 2 * PI, g.uniform(95, 118)
        rr = r / max(abs(math.cos(a)), abs(math.sin(a)))
        x, z, h = math.sin(a) * rr, math.cos(a) * rr, g.uniform(8, 13)
        green = np.array(GREENS['leaf_dark']) * g.uniform(0.75, 1.25)
        m.lathe(si.TOWER, [(0.4, 0), (0.25, h)], 5, (x, 0, z), tint=(0.09, 0.07, 0.05), caps=(False, False))
        for e in range(3):
            c = q * 2.4 + e * 2.1
            m.leaves(x + 2.4 * math.sin(c), h + 0.8 * (e % 2), z + 2.4 * math.cos(c), 3.4, 1.9, (16, 12, 8)[k], green * (0.8 + 0.15 * e), q + e * 0.3, size=2.6)


MODEL = 'ZooModel'
GROUND = PATH
EYES = {'landmark': [((-14, 1.75, 11), (3, 3.0, 0), 20), ((-8.5, 1.75, 0.3), (3, 3.5, 0), 20)], 'plaza': [((-4.5, 1.75, 9), (1, 1.6, 0), 22), ((8, 1.75, -9), (-2, 1.8, 2), 22)],
        'dense-a': [((0.4, 1.75, 15), (-0.6, 1.9, 0), 20), ((1.2, 1.75, 4), (-3, 1.9, -2), 20)], 'dense-b': [((1.2, 1.75, 15), (-1, 3.0, 0), 20), ((1.2, 1.75, 4), (-3, 2.6, -2), 20)]}
SHEET = dict(
    title='MANILA ZOO', under='Two times of day: a humid morning, and a hard noon.', times=dict(humid_morning='Low sun through wet air', hard_noon='White light, short shadows'),
    layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32), ('crossing-b', -16, 64)],
    views=dict(wide=((-46, -54, 34), (0, 6, 4), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), lagoon=((-13, -10, 1.8), (3, 1, 3.0), 22)),
    gain=dict(), close_time='humid_morning', close=[
        ('Made rock and thick glass', (-13.5, 27, 1.7), (-23, 24, 1.4), 28), ('A lookout under thatch', (-14, 36, 1.8), (-24, 41, 4.5), 26), ('The lagoon and the old fig', (-9, -6, 1.7), (2, 0, 2.0), 24)],
)

if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'manila_zoo')
