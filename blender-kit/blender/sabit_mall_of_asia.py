"""SABIT: Mall of Asia. Open-air shops by the bay: cream stucco, white sails, a great steel globe, a wheel, the sea wall.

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
from sabit_malls import METAL, PAINT, GLASS, GLOW, BLACK, WHITE, STEEL, WARM, COOL, block3, coarse, lin, rnd  # noqa: E402

SMALL, LARGE = ('globe_steel', 'ceiling_grid'), (ml.SHOPS,)
TILE = ml.tiles('bay_paver', 'stucco_cream', 'globe_steel', 'marble_inlay', 'ceiling_grid', 'narra_wood', ml.LEAF)
STYLE = dict(wall='mall_wall', storey=4.5, floors=2, roofed=False, lid=99, ground='bay_paver', ground_tint=np.array((1.0, 1.0, 1.0)), side='stucco_cream', side_tint=(1.0, 1.0, 1.0), band='stucco_cream', band_tint=(1.0, 1.0, 1.0),
             pier='stucco_cream', pier_tint=(1.05, 1.03, 1.0), skirt=PAINT, skirt_tint=(0.32, 0.28, 0.24), edge=np.array((0.82, 0.81, 0.78)), bar=STEEL * 0.8, wood='narra_wood', wood_tint=(1.9, 1.6, 1.3), sign_mat=METAL, sign_tint=np.array((0.07, 0.08, 0.10)),
             ceil='ceiling_grid', ceil_tint=(1, 1, 1), lamp=WARM, lamp_r=0.10, room=np.array((1.0, 0.93, 0.8)), rail='glass', sky_tint=(0.8, 0.9, 0.95), frame=WHITE, light=(1.0, 0.84, 0.62), top='stucco_cream', top_tint=(0.62, 0.61, 0.6), sail=np.array((0.86, 0.85, 0.81)))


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
    m.add('globe_steel', v, f, tint=(0.16, 0.30, 0.46), smooth=True)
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
        m.add('globe_steel', R, [tuple(q) for q in F], tint=(1.0, 0.95, 0.82), smooth=True)
        if L < 2:
            E = [at(math.radians(x - 121), math.radians(y), r * k_) for k_ in (1.012, 0.97) for x, y in edge]
            c = len(edge)
            for flip in (0, 1):
                g = [(q, (q + 1) % c, (q + 1) % c + c, q + c) for q in range(c)]
                m.add(METAL, E, [q[::-1] for q in g] if flip else g, tint=STEEL * 0.8)
    if rings:                                                                # the walkway
        y, r0, r1, c = rings[0]['y'] + rings[0]['h'] / 2, 5.42, 6.3, (56, 28, 16)[L]
        ml.annulus(m, 'globe_steel', cx, cz, r0, r1, y, c, (0.9, 0.9, 0.92))
        ml.annulus(m, METAL, cx, cz, r0, r1, y - 0.3, c, STEEL * 0.6, up=False)
        for q, inward in ((r0, True), (r1, False)):
            ml.hoop(m, METAL, cx, cz, q, y - 0.3, y, c, STEEL * 1.1, inward)
        ml.hoop(m, GLOW, cx, cz, r1 + 0.005, y - 0.2, y - 0.12, c, COOL * 0.7)
        if L < 2:
            for q in range(16):
                a = q * math.pi / 8
                ml.rod(m, (cx + math.sin(a) * r0, y - 0.15, cz + math.cos(a) * r0), (cx + math.sin(a) * r * 0.97, y - 0.15, cz + math.cos(a) * r * 0.97), 0.03, STEEL)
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
        ml.annulus(m, 'marble_inlay', i['x'], i['z'], inner, i['w'], y, n, (0.95, 0.95, 0.95))
        ml.hoop(m, 'marble_inlay', i['x'], i['z'], i['w'] - 0.03, y0, y - 0.06, n, (0.7, 0.7, 0.7))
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


def own(m, data, items, plan):
    done = sea_wall(m, items, m.reach)
    G = [i for i in items if i['material'] == 'globe']
    if G:
        rings = [i for i in items if i['material'] == 'steel' and i['shape'] == 'box' and abs(i['y'] - 8) < 0.01 and abs(i['yaw']) > 0]
        posts = [i for i in items if i['material'] == 'steel' and i['shape'] == 'cylinder']
        discs = [i for i in items if i['material'] == 'planter' and i['shape'] == 'cylinder']
        globe(m, G[0], rings, posts)
        steps(m, discs)
        done |= {id(i) for i in (*G, *rings, *posts, *discs)}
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
    'stone_bench': ('solid', lambda m: mp.bench(m, 'marble_inlay', (0.9, 0.9, 0.9), 'marble_inlay', (1, 1, 1), back=False)),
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
