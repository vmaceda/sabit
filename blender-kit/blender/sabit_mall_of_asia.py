"""SABIT: Mall of Asia. Open-air shops by the bay: a great curved front of pale panels, blue steel, coloured walls, date palms, a great globe, a wheel, the sea wall.

    python sabit_mall_of_asia.py --props all DIR
    python sabit_mall_of_asia.py --block NAME DIR
"""
import math
import os
import sys

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import sabit_divisoria as sd  # noqa: E402
import sabit_malls as ml  # noqa: E402
import sabit_mall_props as mp  # noqa: E402
import sabit_wild as w  # noqa: E402
import sabit_landmarks as lm  # noqa: E402
from sabit_malls import METAL, PAINT, GLASS, GLOW, BLACK, WHITE, STEEL, WARM, COOL, block3, coarse, lin, rnd  # noqa: E402

SMALL, LARGE = ('globe_steel', 'ceiling_grid'), (ml.SHOPS,)
TILE = ml.tiles('bay_paver', 'stucco_cream', 'facade_panel', 'globe_steel', 'granite_paver', 'ceiling_grid', 'narra_wood', ml.LEAF)
STYLE = dict(wall='mall_wall', storey=4.5, floors=2, roofed=False, lid=99, ground='bay_paver', ground_tint=np.array((1.0, 1.0, 1.0)), side='stucco_cream', side_tint=(1.0, 1.0, 1.0), band='stucco_cream', band_tint=(1.0, 1.0, 1.0),
             pier='stucco_cream', pier_tint=(1.05, 1.03, 1.0), skirt=PAINT, skirt_tint=(0.32, 0.28, 0.24), edge=np.array((0.82, 0.81, 0.78)), bar=STEEL * 0.8, wood='narra_wood', wood_tint=(1.9, 1.6, 1.3), sign_mat=METAL, sign_tint=np.array((0.07, 0.08, 0.10)),
             ceil='narra_wood', ceil_tint=(1.7, 1.45, 1.2), lamp=WARM, lamp_r=0.10, room=np.array((1.0, 0.93, 0.8)), rail='glass', sky_tint=(0.8, 0.9, 0.95), frame=WHITE, light=(1.0, 0.84, 0.62), top='stucco_cream', top_tint=(0.62, 0.61, 0.6), sail=np.array((0.86, 0.85, 0.81)))
BLUE, YELLOW, TERRA, PALE, CREAM = np.array((0.10, 0.44, 0.66)), np.array((1.16, 0.83, 0.34)), np.array((0.86, 0.36, 0.20)), np.array((1.0, 1.0, 1.0)), np.array((1.12, 1.06, 0.92))
SKY = np.array((0.52, 0.86, 1.10))


def paint(b, seed):
    """The buildings along the walks are yellow, terracotta, sky blue and pale grey, one beside the other."""
    c = (YELLOW, PALE, TERRA, CREAM, SKY, CREAM)[int(abs(b['x'] * 1.7 + b['z'] * 0.9 + seed) * 1.31) % 6]
    if c is PALE:
        return dict(side='facade_panel', side_tint=PALE, band='stucco_cream', band_tint=CREAM * 0.95, pier='stucco_cream', pier_tint=CREAM * 0.95)
    return dict(side='stucco_cream', side_tint=c, band='stucco_cream', band_tint=c, pier='stucco_cream', pier_tint=c if c is CREAM else c * 0.92)


def flank(m, wide, y0, y1, S, seed, face):
    """The end of a building: a stone foot, a frame of deep joints, a lit picture, wall lamps, a grey cap."""
    L, t = coarse(m), np.asarray(S['side_tint'])
    quad = ml.quad
    quad(m, S['side'], -wide / 2, wide / 2, y0, y1, 0.0, t)
    if L == 2:
        quad(m, PAINT, -wide / 2, wide / 2, y1 - 0.7, y1, 0.03, (0.30, 0.30, 0.31))
        return
    block3(m, 'granite_paver', -wide / 2, wide / 2, y0, y0 + 0.62, 0, 0.05, (0.42, 0.40, 0.38), skip=('-z', '-y', '-x', '+x'))
    block3(m, PAINT, -wide / 2, wide / 2, y1 - 0.7, y1, 0, 0.10, (0.30, 0.30, 0.31), skip=('-z', '-x', '+x'))
    for h in (4.15, 4.35):
        block3(m, PAINT, -wide / 2, wide / 2, h, h + 0.07, 0, 0.05, (0.62, 0.61, 0.58), skip=('-z', '-x', '+x'))
    k = max(1, round(wide / 3.4))
    for q in range(1, k):                                                    # joints
        u = -wide / 2 + wide * q / k
        quad(m, PAINT, u - 0.02, u + 0.02, y0 + 0.62, y1 - 0.7, 0.004, t * 0.25)
    if face.clear(-1.7, 1.7, 1.2, 3.9):
        ml.poster(m, 0, 2.45, 0.0, min(3.6, wide - 1.2), min(3.6, wide - 1.2) * 0.6, int(seed) % 6 + 2, frame=WHITE * 0.9)
    if y1 > 8 and face.clear(-1.5, 1.5, 5, 8):                               # a square of coloured louvres above
        a = min(1.8, wide / 2 - 0.7)
        block3(m, PAINT, -a - 0.1, a + 0.1, 5.1, 7.9, 0, 0.06, WHITE, skip=('-z',))
        for q in range(12 if L == 0 else 6):
            h = 5.2 + 2.6 * q / (12 if L == 0 else 6)
            block3(m, METAL, -a, a, h, h + 0.10, 0.06, 0.13, np.asarray(BLUE) * 1.2 if q % 2 else STEEL * 1.2, skip=('-z', '-x', '+x'))
    if L == 0:
        for u in (-wide / 2 + 0.6, wide / 2 - 0.6):                          # lamps that wash the wall
            block3(m, METAL, u - 0.07, u + 0.07, 2.5, 2.85, 0, 0.12, BLACK * 3, skip=('-z',))
            ml.flat(m, GLOW, u - 0.05, u + 0.05, 0.02, 0.11, 2.852, WARM * 2)
            ml.flat(m, GLOW, u - 0.05, u + 0.05, 0.02, 0.11, 2.498, WARM * 2, up=False)


def awning(m, i, S):
    """A thin flat roof with a white nose, timber below with small lamps."""
    L, out = coarse(m), i['w'] < i['d']
    a, b = max(i['w'], i['d']) / 2, min(i['w'], i['d']) / 2
    m.push(i['x'], i['y'], i['z'], math.pi / 2 if out else 0)
    block3(m, PAINT, -a, a, -0.12, 0.16, -b, b, (0.74, 0.74, 0.72), skip=('-y',))
    ml.flat(m, 'narra_wood', -a, a, -b, b, -0.12, (1.9, 1.6, 1.3), up=False)
    if L < 2:
        for q in range(max(1, round(a / 1.1))):
            ml.lampshade(m, -a + (q + 0.5) * 2 * a / max(1, round(a / 1.1)), -0.121, 0, 0.07)
        for s in (-1, 1):
            ml.quad(m, GLOW, -a, a, -0.06, -0.035, b + 0.002, WARM * 0.5) if s > 0 else None
    m.pop()


STYLE.update(paint=paint, flank=flank, awning=awning, palm=lm.date_palm)


def mall_of_asia_material(name):
    return ml.material(name, 'mall_of_asia')


class MallOfAsiaModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return mall_of_asia_material(name)                     # looked up each time: the kit builder puts bare materials here


MODEL = 'MallOfAsiaModel'

# land, much simplified, as (longitude, latitude) in degrees
LANDS = [
    [(-165, 62), (-140, 70), (-95, 72), (-62, 60), (-55, 50), (-70, 42), (-81, 27), (-97, 27), (-88, 16), (-80, 8), (-95, 15), (-106, 22), (-117, 33), (-125, 45), (-135, 58)],
    [(-80, 8), (-62, 10), (-35, -6), (-40, -22), (-56, -37), (-68, -54), (-73, -40), (-71, -18), (-81, -5)],
    [(-9, 37), (-10, 50), (5, 60), (20, 70), (45, 67), (75, 72), (110, 74), (150, 70), (178, 66), (160, 58), (140, 52), (130, 42), (121, 38), (121, 26), (108, 17), (105, 9), (98, 14), (90, 22), (80, 10), (72, 20), (58, 25), (52, 14), (43, 13), (35, 30), (28, 38), (15, 40)],
    [(-16, 14), (-8, 34), (10, 37), (32, 31), (43, 12), (51, 11), (40, -5), (36, -22), (20, -35), (13, -18), (9, 3), (-8, 5)],
    [(114, -22), (130, -12), (142, -11), (153, -27), (146, -39), (130, -32), (115, -34)],
    [(96, 5), (104, -3), (106, -6), (99, 1)], [(109, 1), (117, 7), (118, 1), (114, -4), (110, -2)], [(120, 18), (122, 18), (124, 12), (120, 14)], [(122, 8), (126, 9), (126, 6), (122, 6)], [(131, 33), (141, 43), (141, 36)],
    [(-50, 60), (-25, 70), (-20, 80), (-55, 80), (-55, 68)],
]


def globe(m, i, rings, posts):
    """An open ball of steel hoops with plates of land on it, dark blue inside, a lit walkway round it."""
    L = coarse(m)
    cx, cy, cz, r = i['x'], i['y'], i['z'], i['w']
    at = lambda lon, lat, q: (cx + math.cos(lat) * math.sin(lon) * q, cy + math.sin(lat) * q, cz + math.cos(lat) * math.cos(lon) * q)
    n = (28, 18, 12)[L]
    T = np.linspace(-math.pi / 2, math.pi / 2, n // 2 + 1)
    v = [at(a, t, r * 0.955) for t in T for a in np.linspace(0, 2 * math.pi, n + 1)]
    f = [(j * (n + 1) + k, j * (n + 1) + k + 1, (j + 1) * (n + 1) + k + 1, (j + 1) * (n + 1) + k) for j in range(n // 2) for k in range(n)]
    m.add('globe_steel', v, f, tint=(0.30, 0.62, 1.15), smooth=True)
    k = (24, 12, 8)[L]
    for q in range(k // 2 * 2 // 2):                                          # meridians
        a = q * 2 * math.pi / k
        m.tube(METAL, [at(a, t, r) for t in np.linspace(0, 2 * math.pi, (48, 24, 14)[L] + 1)], 0.045, (6, 4, 3)[L], STEEL * 1.4)
    for d in (-60, -40, -20, 0, 20, 40, 60) if L < 2 else (-45, 0, 45):
        t = math.radians(d)
        ml.pipe_ring(m, METAL, cx, cz, math.cos(t) * r, cy + math.sin(t) * r, 0.07 if d == 0 else 0.04, (48, 24, 14)[L], STEEL * 1.4)
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    step = (9, 14, 24)[L]
    for land in LANDS:
        edge = []
        for a, b in zip(land, land[1:] + land[:1]):
            c = max(1, round(math.dist(a, b) / step))
            edge += [(a[0] + (b[0] - a[0]) * q / c, a[1] + (b[1] - a[1]) * q / c) for q in range(c)]
        P = np.array(edge)
        inner = [(x, y) for x in np.arange(P[:, 0].min(), P[:, 0].max(), step) for y in np.arange(P[:, 1].min(), P[:, 1].max(), step)
                 if sum((P[q, 1] > y) != (P[q - 1, 1] > y) and x < (P[q - 1, 0] - P[q, 0]) * (y - P[q, 1]) / (P[q - 1, 1] - P[q, 1] + 1e-9) + P[q, 0] for q in range(len(P))) % 2 and min(math.dist((x, y), e) for e in edge) > step * 0.5]
        V, _, F, *_ = delaunay_2d_cdt([Vector(q) for q in edge + inner], [], [list(range(len(edge)))[::(1 if sum(edge[q - 1][0] * edge[q][1] - edge[q][0] * edge[q - 1][1] for q in range(len(edge))) > 0 else -1)]], 1, 1e-6)
        R = [at(math.radians(q.x - 121), math.radians(q.y), r * 1.012) for q in V]
        R = np.array([tuple(q) for q in R], float)
        out = R - (cx, cy, cz)
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        F = [q if np.dot(np.cross(R[q[1]] - R[q[0]], R[q[2]] - R[q[0]]), out[q[0]]) > 0 else q[::-1] for q in map(tuple, F)]
        m.add(PAINT, R, F, tint=(0.72, 0.68, 0.52), normal=out)
        if L < 2:
            E = [at(math.radians(x - 121), math.radians(y), r * k_) for k_ in (1.012, 0.97) for x, y in edge]
            c = len(edge)
            for flip in (0, 1):
                g = [(q, (q + 1) % c, (q + 1) % c + c, q + c) for q in range(c)]
                m.add(METAL, E, [q[::-1] for q in g] if flip else g, tint=STEEL * 0.8)
    if rings:                                                                # the walkway
        y, r0, r1, c = rings[0]['y'] + rings[0]['h'] / 2, r + 0.42, r + 1.38, (56, 28, 16)[L]
        ml.annulus(m, 'globe_steel', cx, cz, r0, r1, y, c, (0.9, 0.9, 0.92))
        ml.annulus(m, METAL, cx, cz, r0, r1, y - 0.3, c, STEEL * 0.6, up=False)
        for q, inward in ((r0, True), (r1, False)):
            ml.hoop(m, METAL, cx, cz, q, y - 0.3, y, c, STEEL * 1.1, inward)
        ml.hoop(m, GLOW, cx, cz, r1 + 0.005, y - 0.2, y - 0.12, c, COOL * 0.7)
        if L < 2:
            for q in range(16):
                a = q * math.pi / 8
                ml.rod(m, (cx + math.sin(a) * r0, y - 0.15, cz + math.cos(a) * r0), (cx + math.sin(a) * r * 0.97, y - 0.15, cz + math.cos(a) * r * 0.97), 0.03, STEEL)
    if L < 2:                                                                # the net of small lamps all over it
        for q in range(180 if L == 0 else 60):
            t = math.asin(1 - 2 * (q + 0.5) / (180 if L == 0 else 60))
            m.lathe(GLOW, [(0, -0.045), (0.045, 0), (0, 0.045)], 5, at(q * 2.39996, t, r * 1.02), tint=(COOL if q % 3 else WARM) * 1.1)
    for p in posts:                                                          # the foot
        ml.column(m, p['x'], p['z'], p['w'], p['y'] - p['h'] / 2, p['y'] + p['h'] / 2 + 0.6, dict(STYLE, pier='globe_steel', pier_tint=(0.7, 0.7, 0.72)))
        ml.hoop(m, GLOW, p['x'], p['z'], p['w'] + 0.03, p['y'] - p['h'] / 2 + 0.25, p['y'] - p['h'] / 2 + 0.31, 24, WARM * 0.8)


def steps(m, D):
    """Round steps of pale stone with a lamp line under each nosing."""
    n = (56, 28, 16)[coarse(m)]
    D = sorted(D, key=lambda i: -i['w'])
    for q, i in enumerate(D):
        y = i['y'] + i['h'] / 2
        y0 = 0 if q == 0 else D[q - 1]['y'] + D[q - 1]['h'] / 2
        inner = D[q + 1]['w'] - 0.1 if q + 1 < len(D) else 0
        ml.annulus(m, 'granite_paver', i['x'], i['z'], inner, i['w'], y, n, (0.95, 0.95, 0.95))
        ml.hoop(m, 'granite_paver', i['x'], i['z'], i['w'] - 0.03, y0, y - 0.06, n, (0.7, 0.7, 0.7))
        ml.hoop(m, PAINT, i['x'], i['z'], i['w'], y - 0.06, y, n, (0.62, 0.6, 0.55))
        ml.annulus(m, PAINT, i['x'], i['z'], i['w'] - 0.04, i['w'], y - 0.06, n, (0.4, 0.4, 0.38), up=False)
        ml.hoop(m, GLOW, i['x'], i['z'], i['w'] - 0.025, y - 0.095, y - 0.065, n, WARM * 0.7)


def wheel(m, rims, legs):
    """The big wheel: two rims, spokes, ten cabins, two A-shaped legs."""
    L = coarse(m)
    cy, r = float(np.mean([i['y'] for i in rims])), 5.5
    X = sorted({round(i['x'], 2) for i in rims})
    n = (60, 30, 20)[L]
    P = lambda x, a, q: (x, cy + math.cos(a) * q, math.sin(a) * q)
    for x in X:
        for q, t in ((r, 0.085), (r - 0.55, 0.05)):
            m.tube(PAINT, [P(x, a, q) for a in np.linspace(0, 2 * math.pi, n + 1)], t, (8, 5, 3)[L], WHITE)
        for k in range(20 if L < 2 else 10):
            a = k * 2 * math.pi / (20 if L < 2 else 10)
            m.tube(PAINT, [P(x * 0.35, a, 0.4), P(x, a, r - 0.55)], 0.022, (5, 3, 3)[L], WHITE * 0.9)
            if L == 0:
                m.tube(PAINT, [P(x, a, r - 0.55), P(x, a + 0.157, r), P(x, a + 0.314, r - 0.55)], 0.022, 4, WHITE * 0.9)
        if L < 2:                                                            # lamps on the rim, in colours
            for k in range(60 // (1 + L)):
                a = k * 2 * math.pi / (60 // (1 + L))
                c = (lin('#ff5a3a'), lin('#ffd070'), lin('#5ad0c8'), lin('#ffd070'))[k % 4]
                m.lathe(GLOW, [(0, -0.05), (0.05, 0), (0, 0.05)], 6, P(x + math.copysign(0.09, x), a, r), tint=c * 1.3)
    m.lathe(PAINT, [(0.42, -0.95), (0.42, 0.95)], (18, 10, 7)[L], (0, cy, 0), ml.ACROSS, WHITE * 0.8)
    colours = [lin(c) for c in ('#d8432f', '#e8a02c', '#2f8a7a', '#24639a')]
    for k in range(8):
        a = k * 2 * math.pi / 8 + 0.2                                        # where the plan has them
        _, y, z = P(0, a, r)
        c = colours[k % 4]
        m.tube(METAL, [(X[0], y, z), (X[-1], y, z)], 0.03, (6, 4, 3)[L], STEEL)
        q = (14, 8, 5)[L]
        m.lathe(PAINT, [(0, -1.42), (0.38, -1.38), (0.5, -1.2), (0.5, -0.86)], q, (0, y, z), tint=c)
        m.lathe(GLASS, [(0.49, -0.86), (0.49, -0.32)], q, (0, y, z), tint=(0.7, 0.85, 0.9), caps=(False, False))
        m.lathe(PAINT, [(0.54, -0.32), (0.5, -0.22), (0.2, -0.08), (0, -0.05)], q, (0, y, z), tint=c)
        if L < 2:
            for j in range(4):
                b = j * math.pi / 2 + 0.78
                ml.rod(m, (math.sin(b) * 0.49, y - 0.86, z + math.cos(b) * 0.49), (math.sin(b) * 0.49, y - 0.32, z + math.cos(b) * 0.49), 0.02, c)
    for i in legs:                                                           # tubes along the planned beams
        half = i['d'] / 2
        d = np.array((math.sin(i['yaw']) * math.cos(i['rx']), -math.sin(i['rx']), math.cos(i['yaw']) * math.cos(i['rx']))) * half
        c = np.array((i['x'], i['y'], i['z']))
        a, b = (c + d, c - d) if d[1] > 0 else (c - d, c + d)
        m.tube(PAINT, [tuple(b), tuple(a)], 0.15, (12, 7, 4)[L], WHITE)
        m.lathe(PAINT, [(0.45, 0), (0.45, 0.1), (0.2, 0.16)], (14, 8, 5)[L], (b[0], 0, b[2]), tint=STEEL)


def sea_wall(m, items, half):
    """The promenade's end: a low wall to sit on, rocks, the bay."""
    done = set()
    for i in items:
        if i['material'] == 'planter' and i['shape'] == 'box':
            x0, x1, top = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['y'] + i['h'] / 2
            z0, z1 = i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
            block3(m, 'stucco_cream', x0, x1, i['y'] - i['h'] / 2, top - 0.1, z0, z1, (0.9, 0.88, 0.84), skip=('-y', '-x', '+x'))
            block3(m, PAINT, x0, x1, top - 0.1, top, z0 - 0.05, z1 + 0.05, (0.66, 0.63, 0.57), skip=('-x', '+x'), bevel=0)
            if coarse(m) < 2:
                n = round(i['w'] / 4)
                for q in range(n):
                    x = x0 + (q + 0.5) * i['w'] / n
                    ml.quad(m, GLOW, x - 0.25, x + 0.25, 0.32, 0.40, z1 + 0.004, WARM * 0.8)
                    ml.quad(m, METAL, x - 0.3, x + 0.3, 0.27, 0.45, z1 + 0.002, STEEL * 0.5)
            done.add(id(i))
        elif i['material'] == 'planter' and i['shape'] == 'dome':
            sd.ball(m, 'stucco_cream', i['w'], (i['x'], i['y'] + 0.1, i['z']), np.array((0.34, 0.33, 0.31)) * (0.7 + 0.5 * rnd(i['x'])), sides=(8, 6, 4)[coarse(m)], tall=0.75)
            done.add(id(i))
        elif i['material'] == 'bay_water':
            w.sea(m, i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2 - 0.0, i['z'] + i['d'] / 2, i['y'] + i['h'] / 2, BAY)
            done.add(id(i))
    return done


BAY = np.array((0.035, 0.075, 0.085))


def front(m, F):
    """The long curved front: pale panels in level courses, a dark band above with a sweeping lower edge, letters, shops under the deck."""
    L = coarse(m)
    upper = sorted((i for i in F if i['y'] > 9), key=lambda i: i['x'])
    lower = sorted((i for i in F if i['y'] < 9), key=lambda i: i['x'])
    bow = lambda x: -12.2 - 3.1 * (x / 32) ** 2
    edge = lambda x: 12.9 + 2.0 * ((x + 32) / 64) ** 2.2                     # where the dark band begins
    top = 16.0

    def sheet(x0, x1, lo, hi, tint, off=0.0, n=None):
        n = n or max(1, round((x1 - x0) / (1.6, 3.2, 8.0)[L]))
        X = np.linspace(x0, x1, n + 1)
        v = [(x, h(x) if callable(h) else h, bow(x) + off) for h in (lo, hi) for x in X]
        m.add('facade_panel', v, [(q, q + 1, q + n + 2, q + n + 1) for q in range(n)], tint=tint, smooth=True)
        return X
    sheet(-32, 32, 9.0, edge, (1, 1, 1))
    X = sheet(-32, 32, edge, top, (0.27, 0.275, 0.285), 0.12)
    n = len(X) - 1
    for h, t in ((edge, (0.20, 0.20, 0.21)),):                               # the lower lip of the band, lit
        v = [(x, h(x), bow(x) + o) for o in (0.12, 0.0) for x in X]
        m.add(PAINT, v, [(q, q + n + 1, q + n + 2, q + 1) for q in range(n)], tint=t)
        if L < 2:
            v = [(x, h(x) + y, bow(x) + 0.125) for y in (0.02, 0.07) for x in X]
            m.add(GLOW, v, [(q, q + 1, q + n + 2, q + n + 1) for q in range(n)], tint=WARM * 0.6)
    v = [(x, top, z) for z in (None, -16) for x in X]
    v = [(x, y, bow(x) + 0.12 if z is None else z) for x, y, z in v]
    m.add('stucco_cream', v, [(q, q + 1, q + n + 2, q + n + 1) for q in range(n)], tint=(0.6, 0.6, 0.6), normal=(0, 1, 0))
    for x, s in ((-32, 1), (32, -1)):                                        # its two ends, over the roofs beside it
        z = bow(x) + 0.12
        m.add('facade_panel', [(x, 9, -16), (x, 9, z), (x, top, z), (x, top, -16)], [(0, 1, 2, 3)[::s]], tint=(0.55, 0.55, 0.56), normal=(-s, 0, 0))
    gates = []
    for i, j in zip(lower, lower[1:]):
        if j['x'] - j['w'] / 2 - (i['x'] + i['w'] / 2) > 1:
            gates.append((i['x'] + i['w'] / 2, j['x'] - j['w'] / 2))
    gates = [(-24.2, -7.8)] + [g for g in gates if g[0] > 0]
    for a, b in gates:                                                       # the tall ways through it
        k = (8, 4, 2)[L]
        Q = np.linspace(a, b, k + 1)
        v = [(x, 9.0, z) for z in (0, 1) for x in Q]
        v = [(x, y, bow(x) if z else -16) for x, y, z in v]
        m.add('narra_wood', v, [(q, q + 1, q + k + 2, q + k + 1) for q in range(k)], tint=(1.9, 1.6, 1.3), normal=(0, -1, 0))
        for x, s in ((a, 1), (b, -1)):
            if abs(x) < 20:
                m.add('facade_panel', [(x, 0, -16), (x, 0, bow(x)), (x, 9, bow(x)), (x, 9, -16)], [(0, 1, 2, 3)[::s]], tint=(0.95, 0.95, 0.95))
        if L < 2:
            for q in range(round((b - a) / 2.2)):
                x = a + (q + 0.5) * (b - a) / round((b - a) / 2.2)
                ml.lampshade(m, x, 8.998, (bow(x) - 16) / 2, 0.16)
    mid = lower[0]['x'], lower[-1]['x']
    walls = [(-7.8, 13.8), (18.2, 20.4)]
    for a, b in walls:
        sheet(a, b, 4.5, 9.0, (1, 1, 1))
    m.push(0, 0, -16, math.pi)                                               # the back, over the halls
    ml.quad(m, 'facade_panel', -32, 32, 9.0, top, 0.0, (0.9, 0.9, 0.9))
    m.pop()
    for x0, x1, k in ((-7.8, 13.8, 3), (18.2, 20.4, 1)):                     # shops under the deck
        for q in range(k):
            a, b = x0 + (x1 - x0) * q / k, x0 + (x1 - x0) * (q + 1) / k
            m.push((a + b) / 2, 0, max(bow(a), bow(b)) + 0.02)
            ml.unit(sys.modules[__name__], m, -(b - a) / 2, (b - a) / 2, 0.0, 11 + q * 3 + k, True, dict(STYLE, storey=4.05, count=q * 3 + 2, first=5, band='stucco_cream', band_tint=CREAM, pier='granite_paver', pier_tint=(0.5, 0.48, 0.46)))
            m.pop()
    if L < 2:
        for q, x in enumerate((-5.2, -1.0, 7.2, 11.4)):                      # tall lit banners over the deck
            m.push(x, 0, bow(x) + 0.05, math.atan(0.0061 * x))
            ml.block3(m, METAL, -0.95, 0.95, 5.2, 8.6, 0, 0.08, BLACK * 3, skip=('-z',))
            ml.picture(m, -0.88, 0.88, 5.27, 8.53, 0.085, (((q * 3 + 1) % 8) * 256, 7 * ml.ROOM_H + 8 * 112, 256, 176), (0.95,) * 3, crop=0.37)
            m.pop()
    bend = lambda x: bow(x) + 0.16
    _, e = lm.letters(m, 'MALL', -11.5, 9.75, 0, 2.3, np.array((0.05, 0.03, 0.16)), deep=0.28, lit=lin('#3b22c8') * 1.1, bend=bend, centre=False, spread=1.0)
    _, e = lm.letters(m, 'BY THE', e + 1.0, 9.75, 0, 1.25, np.array((0.05, 0.03, 0.16)), deep=0.24, lit=lin('#3b22c8') * 1.1, bend=bend, centre=False)
    lm.letters(m, 'BAY', e + 1.0, 9.75, 0, 2.9, np.array((0.20, 0.03, 0.01)), deep=0.32, lit=lin('#f2462a') * 1.1, bend=bend, centre=False)


def deck(m, i):
    """The wide canopy over the doors, which is a terrace above: a deep pale nose, timber and lamps below."""
    L = coarse(m)
    x0, x1, z0, z1, y0, y1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2, i['y'] - i['h'] / 2, i['y'] + i['h'] / 2
    ml.flat(m, 'bay_paver', x0, x1, z0, z1, y1, (1.1, 1.05, 1.0))
    ml.flat(m, 'narra_wood', x0, x1, z0, z1, y0, (1.9, 1.6, 1.3), up=False)
    ml.quad(m, 'facade_panel', x0, x1, y0, y1, z1, (1, 1, 1))
    if L < 2:
        block3(m, PAINT, x0, x1, y0 - 0.05, y0 + 0.05, z1, z1 + 0.06, (0.25, 0.25, 0.26), skip=('-z',))
        ml.quad(m, GLOW, x0, x1, y0 + 0.07, y0 + 0.11, z1 + 0.004, WARM * 0.8)
        for q in range(round((x1 - x0) / 2.4)):
            for z in (z1 - 0.9, z1 - 2.3):
                ml.lampshade(m, x0 + 1.2 + q * 2.4, y0, z, 0.1)


def tower(m, P, rings):
    """The open blue drum of steel over the east row: posts, rings, thin braces, a stair inside."""
    L = coarse(m)
    cx, cz = np.mean([p['x'] for p in P]), np.mean([p['z'] for p in P])
    for p in P:
        m.lathe(PAINT, [(p['w'], p['y'] - p['h'] / 2), (p['w'], p['y'] + p['h'] / 2)], (14, 8, 5)[L], (p['x'], 0, p['z']), tint=BLUE, caps=(False, True))
    H = sorted({round(i['y'] + i['h'] / 2, 2) for i in rings})
    n = (50, 20, 10)[L]
    for h in H:
        for r, inward in ((4.9, False), (4.3, True)):
            ml.hoop(m, PAINT, cx, cz, r, h - 0.55, h, n, BLUE, inward)
        ml.annulus(m, PAINT, cx, cz, 4.3, 4.9, h, n, BLUE * 1.1)
        ml.annulus(m, PAINT, cx, cz, 4.3, 4.9, h - 0.55, n, BLUE * 0.8, up=False)
    if L < 2:
        A = [(math.atan2(p['x'] - cx, p['z'] - cz)) for p in P]
        lv = [9.0] + H
        for q, a in enumerate(A):
            b = a + 2 * math.pi / len(P)
            for k in range(len(lv) - 1):
                if (q + k) % 2 == 0:
                    lm.ml.rod(m, (cx + math.sin(a) * 4.6, lv[k], cz + math.cos(a) * 4.6), (cx + math.sin(b) * 4.6, lv[k + 1] - 0.5, cz + math.cos(b) * 4.6), 0.045, BLUE * 1.3, mat=PAINT)


def footbridge(m, items):
    """The covered bridge: a white floor and roof, blue frames, glass."""
    L = coarse(m)
    done = []
    for i in items:
        x0, x1, z0, z1, y0, y1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2, i['y'] - i['h'] / 2, i['y'] + i['h'] / 2
        k = i['material']
        if k == 'bridge':
            ml.flat(m, 'bay_paver', x0, x1, z0, z1, y1, (1.1, 1.05, 1.0))
            ml.flat(m, PAINT, x0, x1, z0, z1, y0, (0.6, 0.6, 0.6), up=False)
            for z, a in ((z1, 0), (z0, math.pi)):
                m.push((x0 + x1) / 2, 0, z, a)
                if abs(z) < 15.9:
                    ml.quad(m, PAINT, -(x1 - x0) / 2, (x1 - x0) / 2, y0, y1, 0, BLUE)
                m.pop()
            for x, a in ((x1, math.pi / 2), (x0, -math.pi / 2)):
                m.push(x, 0, (z0 + z1) / 2, a)
                ml.quad(m, PAINT, -(z1 - z0) / 2, (z1 - z0) / 2, y0, y1, 0, BLUE)
                m.pop()
        elif k == 'bridge_side':
            z = (z0 + z1) / 2
            ml.quad(m, GLASS, x0, x1, y0 + 0.08, y1 - 0.05, z, (0.55, 0.8, 0.95))
            m.box(PAINT, x1 - x0, 0.1, 0.1, ((x0 + x1) / 2, y1 - 0.05, z), tint=BLUE)
            m.box(PAINT, x1 - x0, 0.1, 0.1, ((x0 + x1) / 2, y0 + 0.05, z), tint=BLUE)
            n = round((x1 - x0) / (2.0 if L < 2 else 4.0))
            for q in range(n + 1):
                x = x0 + 0.05 + (x1 - x0 - 0.1) * q / n
                m.box(PAINT, 0.1, 7.3 - y0, 0.1, (x, (7.3 + y0) / 2, z), tint=BLUE, skip=('-y', '+y'))
                if q < n and L == 0:
                    ml.rod(m, (x, y1, z), (x + (x1 - x0 - 0.1) / n, 7.25, z) if q % 2 else (x + (x1 - x0 - 0.1) / n, y1, z), 0.03, BLUE * 1.2, mat=PAINT)
        elif k == 'bridge_roof':
            block3(m, PAINT, x0, x1, y0, y1, z0, z1, WHITE, skip=('-y',))
            ml.flat(m, PAINT, x0, x1, z0, z1, y0, WHITE * 0.9, up=False)
            if L < 2:
                for q in range(round((x1 - x0) / 3)):
                    block3(m, GLOW, x0 + 1.2 + q * 3, x0 + 1.9 + q * 3, y0 - 0.03, y0, (z0 + z1) / 2 - 0.08, (z0 + z1) / 2 + 0.08, COOL * 1.1, skip=('+y',))
        elif k == 'bridge_post':
            m.lathe(PAINT, [(i['w'], y0), (i['w'], y1)], (16, 9, 6)[L], (i['x'], 0, i['z']), tint=BLUE, caps=(False, False))
            if L < 2:
                m.lathe(PAINT, [(0.42, 0), (0.42, 0.5), (i['w'], 0.56)], (16, 9)[L], (i['x'], 0, i['z']), tint=(0.5, 0.5, 0.48), caps=(False, False))
        else:
            continue
        done.append(i)
    return done


def own(m, data, items, plan):
    done = sea_wall(m, items, m.reach)
    of = lambda k: [i for i in items if i['material'] == k]
    used = []
    G = of('globe')
    if G:
        globe(m, G[0], of('globe_ring'), of('globe_post'))
        steps(m, of('globe_step'))
        front(m, of('facade'))
        for i in of('deck'):
            deck(m, i)
        L_ = of('lattice')
        tower(m, [i for i in L_ if i['shape'] == 'cylinder'], [i for i in L_ if i['shape'] == 'box'])
        used += G + of('globe_ring') + of('globe_post') + of('globe_step') + of('facade') + of('deck') + L_ + footbridge(m, items)
    for i in of('bed'):
        lm.bed(m, i, 'granite_paver', (0.80, 0.77, 0.72))
        used.append(i)
    for i in items:                                                          # the shade trees: a trunk with a crown in the plan
        if i['shape'] == 'leaves' and i['material'] == 'leaf':
            t = [q for q in of('bark') if abs(q['x'] - i['x']) < 0.1 and abs(q['z'] - i['z']) < 0.1]
            lm.shade_tree(m, i['x'], i['z'], t[0]['h'] if t else 5, i['x'] + i['z'] + 3)
            used += t + [i]
    done |= {id(i) for i in used}
    rims = [i for i in items if i['material'] == 'steel' and i['w'] < 0.2 and abs(i['d'] - 2.95) < 0.1]
    if rims:
        legs = [i for i in items if i['material'] == 'steel' and abs(i['w'] - 0.3) < 0.01]
        wheel(m, rims, legs)
        done |= {id(i) for i in (*rims, *legs)}
    return done


def horizon(m, k):
    """The bay to the edge of the sky, a breakwater, a few boats, the city on the far shore and blue hills across the water."""
    n = (96, 48, 24)[k]
    a = np.arange(n) / n * 2 * math.pi
    R = (78, 120, 200, 380, 800, 1700, 3200)
    v, c = [], []
    for j, r in enumerate(R):
        for i in range(n):
            q = r / max(abs(math.cos(a[i])), abs(math.sin(a[i]))) if j < 2 else r
            v.append((math.sin(a[i]) * q, -1.66, math.cos(a[i]) * q))
            c.append(BAY * (1 - min(1, r / 900)) + np.array((0.03, 0.06, 0.08)) * min(1, r / 900))
    m.add('water', v, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(len(R) - 1) for i in range(n)], tint=np.array(c), normal=(0, 1, 0))
    g, T = np.random.default_rng(8), ml.si.TOWER
    for q in range((90, 60, 34)[k]):                                          # towers along the shore, two thirds of the way round
        b, r = -2.1 + 4.2 * g.random(), g.uniform(420, 720)
        x, z, wd, h = math.sin(b) * r, math.cos(b) * r, g.uniform(18, 38), g.uniform(18, 60) * (1 + 1.6 * (g.random() > 0.75))
        far = 0.35 + 0.3 * r / 720
        t = np.array((0.42, 0.41, 0.40)) * g.uniform(0.5, 1.0) * (1 - far) + np.array((0.24, 0.27, 0.31)) * far
        m.box(T, wd, h, wd * 0.8, (x, h / 2 - 1, z), ml.turn(b), t, skip=('-y',))
        if k == 0:
            for f in range(max(1, int(h / 9))):
                lit = g.random() > 0.7
                m.box(T, wd * 0.86, 3.4, wd * 0.8 + 0.6, (x, 3 + f * 9, z), ml.turn(b), t * 0.45 + (np.array((0.25, 0.18, 0.1)) if lit else 0), skip=('-y', '+y', '-x', '+x'))
    for q in range(26 if k < 2 else 13):                                      # the shore itself, low and green
        b = -2.2 + 4.4 * (q + 0.5) / (26 if k < 2 else 13)
        m.box(T, 4.6 * 420 / (26 if k < 2 else 13), 5, 30, (math.sin(b) * 405, -0.5, math.cos(b) * 405), ml.turn(b), np.array((0.10, 0.12, 0.09)) * g.uniform(0.8, 1.2) + 0.02, skip=('-y',))
    s = (40, 20, 12)[k]
    for q, (b, r, H) in enumerate(((math.pi, 2600, 210), (math.pi + 0.55, 2900, 300), (math.pi - 0.6, 2800, 160))):      # hills over the bay
        V = []
        for i in range(s + 1):
            t = 2 * i / s - 1
            h = H * (1 - t * t) * (0.6 + 0.3 * math.sin(i * 0.5 + q * 2) * math.sin(i * 0.23) + 0.1 * math.sin(i * 1.7))
            x, z = math.sin(b) * r + math.cos(b) * t * 1500, math.cos(b) * r - math.sin(b) * t * 1500
            V += [(x, -3, z), (x, h, z)]
        f = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(s)]
        for w_ in (f, [e[::-1] for e in f]):
            m.add(T, V, w_, tint=np.array((0.17, 0.21, 0.27)))
    m.box(ml.si.TOWER, 150, 3.4, 52, (-58, -2.0, -128), tint=(0.20, 0.18, 0.16))
    lm.big_wheel(m, -58, -128, 0.35, 27.5, k, ('#e8e6e0', '#d8dde4', '#4a86c8', '#e8e6e0', '#d85a3a'))      # the giant wheel on the promenade
    if k < 2:
        for q in range(5):                                                    # boats at anchor
            b, r = math.pi + (q - 2) * 0.42 + g.uniform(-0.1, 0.1), g.uniform(140, 260)
            m.push(math.sin(b) * r, -1.6, math.cos(b) * r, g.uniform(0, 6))
            t = g.choice(['#e8e4da', '#2f5f8a', '#b8442c'])
            m.add(PAINT, [(-1.2, 1.1, -4.5), (1.2, 1.1, -4.5), (1.3, 1.2, 1.5), (0, 1.7, 5.5), (-1.3, 1.2, 1.5), (-0.8, -0.3, -4.2), (0.8, -0.3, -4.2), (0.8, -0.3, 1.5), (0, -0.3, 4.6), (-0.8, -0.3, 1.5)],
                  [(0, 1, 6, 5), (1, 2, 7, 6), (2, 3, 8, 7), (3, 4, 9, 8), (4, 0, 5, 9), (4, 3, 2, 1, 0)][::1], tint=lin(t))
            m.box(PAINT, 1.7, 1.4, 3.0, (0, 1.9, -1.6), tint=WHITE, bevel=0.1)
            m.box(PAINT, 1.74, 0.5, 2.6, (0, 2.1, -1.6), tint=BLACK * 2)
            m.tube(PAINT, [(0, 2.6, -1.4), (0, 7.5, -1.4)], 0.06, 5, WHITE)
            m.pop()


PROPS = {
    'seawall_block': ('solid', sd.p_concrete_block),
    'planter_box': ('solid', mp.planter_box('stucco_cream', (1, 1, 1), (0.66, 0.63, 0.57))),
    'food_stall': ('solid', mp.kiosk('narra_wood', (1.9, 1.6, 1.3), '#1f6f8c', (0.8, 0.79, 0.75), 'SHELLS   HATS   KITES')),
    'stone_bench': ('solid', lambda m: mp.bench(m, 'granite_paver', (0.9, 0.9, 0.9), 'granite_paver', (1, 1, 1), back=False)),
    'cafe_set': ('breaks', mp.cafe_set('#e8e4da')), 'parasol': ('breaks', mp.p_parasol), 'balloon_cart': ('breaks', mp.p_balloon_cart), 'ice_box': ('breaks', mp.p_ice_box),
    'light_garland': ('hangs', mp.p_light_garland), 'palm_pot': ('breaks', mp.p_palm_pot),
    'food_truck': ('explodes', mp.p_food_truck),
}
EYES = dict(landmark=[((-13.0, 1.7, -11.0), (3, 6.6, 1), 18), ((14, 6.2, 12), (0, 6, -2), 20)], edge=[((-9, 3, 13), (3, 0, -13), 20)])
SHEET = dict(title='MALL OF ASIA', under='Two times of day by the bay.', times=dict(bay_sunset='Low sun over the water', neon_night='Dark, the globe and the wheel lit'),
             layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32)], views=dict(wide=((-46, -54, 34), (0, 6, 4), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), hall=((-14, -2, 1.8), (6, 1, 4.0), 22)), gain=dict(neon_night=-1.3), close_time='bay_sunset', close=[
                 ('The globe', (-14, -6, 1.7), (2, 0, 5.0), 26), ('Shop fronts', (-12, 24, 1.7), (-24, 30, 2.4), 28), ('Paving by the bay', (-14, 36, 1.7), (-8, 20, 0.6), 30)])
ml.setup(globals(), 'mall_of_asia')
block, lights, stopper, prop = (globals()[k] for k in ('block', 'lights', 'stopper', 'prop'))

if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'mall_of_asia')
