"""SABIT: Ali Mall. The oldest mall, done over: cream porcelain, white ceilings with a long skylight, glass rails; outside the pale wall with its neon, the white wedge over a brick terrace, royal palms and wires.

    python sabit_ali_mall.py --props all DIR
    python sabit_ali_mall.py --block NAME DIR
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
import sabit_landmarks as lm  # noqa: E402
from sabit_malls import METAL, PAINT, GLASS, GLOW, BLACK, WHITE, STEEL, WARM, block3, coarse, lin, rnd  # noqa: E402

SMALL, LARGE = ('ceiling_grid',), (ml.SHOPS,)
TILE = ml.tiles('porcelain', 'stucco_cream', 'facade_panel', 'vigan_brick', 'city_asphalt', 'ceiling_grid', 'narra_wood', 'ramp_concrete')
COOLW = np.array((1.0, 0.97, 0.90))
GREEN, RED, AMBER, CYAN = lin('#8fae2e'), lin('#e8331c'), lin('#ff9a2e'), lin('#39c6ee')


def flank(m, wide, y0, y1, S, seed, face):
    """A wall without shops: a dark stone foot, smooth warm paint, a wide band of brick with lit pictures, white nosings, upright fins."""
    L = coarse(m)
    hue = (np.array((0.80, 0.76, 0.68)), np.array((0.62, 0.27, 0.16)), np.array((0.42, 0.50, 0.20)), np.array((0.80, 0.76, 0.68)))[int(abs(seed)) % 4]
    cream = np.array((0.80, 0.76, 0.68))
    ml.quad(m, PAINT, -wide / 2, wide / 2, y0, y1, 0.0, cream)
    F = S['floors']
    mid = min(wide * 0.5, 5.2) / 2
    if L == 2:
        ml.quad(m, 'vigan_brick', -mid, mid, y0, min(y1, 3.5), 0.03, (1.05, 0.95, 0.9))
        return
    block3(m, METAL, -wide / 2, wide / 2, y0, y0 + 0.22, 0, 0.04, STEEL * 0.35, skip=('-z', '-y', '-x', '+x'))
    block3(m, PAINT, -wide / 2, wide / 2, y0 + 0.95, y0 + 1.05, 0, 0.05, WHITE, skip=('-z', '-x', '+x'))           # a rail that keeps the trolleys off
    for f in range(F):
        a, b = f * S['storey'], min((f + 1) * S['storey'] - 0.5, y1)
        if b - a < 2:
            continue
        mat, t = ('vigan_brick', (1.05, 0.95, 0.9)) if f == 0 else (PAINT, hue)
        ml.quad(m, mat, -mid, mid, a + (0.22 if f == 0 else 0.05), b, 0.012, t)
        for u in (-mid, mid):
            block3(m, 'narra_wood', u - 0.05, u + 0.05, a, b, 0, 0.09, (1.5, 1.2, 0.95), skip=('-z', '-y'))
        if L == 0 and f:                                                     # fins across the coloured field
            for q in range(int(mid * 2 / 0.3)):
                u = -mid + 0.2 + q * 0.3
                if abs(u) > 1.45 or not face.clear(-1.3, 1.3, a + 1.1, a + 3.0):
                    block3(m, PAINT, u - 0.03, u + 0.03, a + 0.05, b, 0.012, 0.09, hue * 0.85, skip=('-z', '-y', '+y'))
        if face.clear(-1.3, 1.3, a + 1.1, a + 3.0):
            ml.poster(m, 0, a + 2.05, 0.03, min(2.6, mid * 1.8), min(2.6, mid * 1.8) * 0.66, int(seed + f * 3) % 6 + 2, frame=STEEL * 1.3)
            if L == 0 and f == 0:
                for u in (-0.8, 0.8):
                    block3(m, METAL, u - 0.05, u + 0.05, a + 3.15, a + 3.22, 0, 0.35, BLACK * 3, skip=('-z',))
                    ml.flat(m, GLOW, u - 0.04, u + 0.04, 0.22, 0.34, a + 3.148, WARM * 2, up=False)
    for f in range(1, F + 1):
        h = f * S['storey']
        if h < y1 - 0.1:
            block3(m, PAINT, -wide / 2, wide / 2, h - 0.36, h, 0, 0.10, WHITE * 1.05, skip=('-z', '-x', '+x'))
            ml.quad(m, GLOW, -wide / 2, wide / 2, h - 0.42, h - 0.37, 0.02, S['lamp'] * 0.7)


def ceiling(P, m, W, half, S):
    """White plaster with a long skylight down the middle, hidden light round it, rows of round lamps, grilles."""
    y, L = S['lid'], coarse(m)
    step = 4.0
    for x in np.arange(-half[0] + step / 2, half[0], step):
        for z in np.arange(-half[1] + step / 2, half[1], step):
            hz = min(step, 2 * half[1]) / 2
            z = 0.0 if half[1] < step / 2 else z
            if sd._inside(W, (x, y - 0.4, z)) and all(sd._inside(W, (x + a * 1.9, y - 0.4, z + b * 1.9)) for a in (-1, 1) for b in (-1, 1)):
                continue
            if min(abs(x), abs(z)) < 2.1:                                    # sky
                ml.flat(m, GLASS, x - 2, x + 2, z - hz, z + hz, y, S['sky_tint'], up=False)
                if L < 2:
                    for q in (-1.0, 1.0):
                        m.box(PAINT, 0.07, 0.14, 2 * hz, (x + q, y - 0.08, z), tint=WHITE, skip=('-z', '+z', '+y'))
                        m.box(PAINT, 4, 0.14, 0.07, (x, y - 0.08, z + q), tint=WHITE, skip=('-x', '+x', '+y'))
                m.box(PAINT, 0.16, 0.3, 2 * hz, (x - 2, y - 0.15, z), tint=WHITE, skip=('-z', '+z', '+y'))
                m.box(PAINT, 4, 0.3, 0.16, (x, y - 0.15, z - hz), tint=WHITE, skip=('-x', '+x', '+y'))
                continue
            ml.flat(m, PAINT, x - 2, x + 2, z - hz, z + hz, y - 0.5, (0.80, 0.79, 0.76), up=False)
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):                # the step up to the skylight, lit from behind a lip
                nx, nz = x + dx * step, z + dz * step
                if min(abs(nx), abs(nz)) < 2.1 and abs(nx) < half[0] and abs(nz) < half[1]:
                    m.push(x + dx * 2, 0, z + dz * 2, math.atan2(dx, dz))
                    ml.quad(m, PAINT, -2, 2, y - 0.5, y, 0.0, WHITE)
                    if L < 2:
                        block3(m, PAINT, -2, 2, y - 0.56, y - 0.42, 0, 0.22, WHITE, skip=('-z',))
                        ml.flat(m, GLOW, -2, 2, 0.02, 0.16, y - 0.415, S['lamp'] * 1.1)
                    m.pop()
            if L < 2:
                for a, b in ((-1, -1), (1, 1)) if (round(x) + round(z)) % 8 else ((0, 0),):
                    ml.lampshade(m, x + a, y - 0.5, z + b * hz * 0.5, 0.16, 1.0, S['lamp'])
                if L == 0 and (round(x / 4) + round(z / 4)) % 3 == 0:
                    block3(m, METAL, x - 0.9, x + 0.9, y - 0.53, y - 0.5, z + hz - 0.5, z + hz - 0.2, WHITE * 0.75, skip=('+y',))
                    for q in range(3):
                        ml.flat(m, ml.DARK, x - 0.85, x + 0.85, z + hz - 0.47 + q * 0.09, z + hz - 0.43 + q * 0.09, y - 0.532, BLACK, up=False)


STYLE = dict(wall='mall_wall', storey=4.0, floors=3, roofed=True, lid=14.2, open=('landmark',), ceiling=ceiling, flank=flank, palm=lm.royal_palm, ground='porcelain', ground_tint=np.array((0.80, 0.78, 0.74)), side=PAINT, side_tint=(0.80, 0.76, 0.68), band=PAINT, band_tint=(0.80, 0.78, 0.73),
             pier=PAINT, pier_tint=(0.82, 0.79, 0.72), skirt='vigan_brick', skirt_tint=(0.9, 0.85, 0.8), edge=np.array((0.80, 0.79, 0.76)), bar=STEEL * 0.9, wood='narra_wood', wood_tint=(1.5, 1.2, 0.95), sign_mat=PAINT, sign_tint=np.array((0.05, 0.05, 0.055)),
             ceil=PAINT, ceil_tint=(0.80, 0.79, 0.76), lamp=COOLW, lamp_r=0.14, room=np.array((1.0, 0.94, 0.82)), rail='glass', sky_tint=(0.80, 0.88, 0.92), frame=WHITE, light=(1.0, 0.93, 0.80), top=PAINT, top_tint=(0.45, 0.44, 0.42))


def ali_mall_material(name):
    return ml.material(name, 'ali_mall')


class AliMallModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return ali_mall_material(name)                     # looked up each time: the kit builder puts bare materials here


MODEL = 'AliMallModel'


def glove_picture(m, i):
    """A tall picture in coloured glass: a pair of boxing gloves hung on a nail, rays behind. No person, no name."""
    L = coarse(m)
    side = 1 if i['x'] < 0 else -1
    m.push(i['x'] + side * i['w'] / 2, i['y'], i['z'], side * math.pi / 2)
    W, H = i['d'] / 2, i['h'] / 2
    block3(m, 'narra_wood', -W - 0.12, W + 0.12, -H - 0.12, H + 0.12, -i['w'], 0.02, (0.8, 0.65, 0.5))
    n = 24
    at, C = (0, 1.5), [lin(c) for c in ('#e0a83a', '#c86a24', '#8a2f1c', '#d8c070')]

    def rim(a):
        dx, dy = math.sin(a), math.cos(a)
        t = min((W * (1 if dx > 0 else -1) - at[0]) / dx if abs(dx) > 1e-6 else 99, (H * (1 if dy > 0 else -1) - at[1]) / dy if abs(dy) > 1e-6 else 99)
        return at[0] + dx * t, at[1] + dy * t
    A = sorted([k * 2 * math.pi / n for k in range(n)] + [math.atan2(sx * W - at[0], sy * H - at[1]) % (2 * math.pi) for sx in (-1, 1) for sy in (-1, 1)])
    for k in range(len(A)):
        a, b = rim(A[k]), rim(A[(k + 1) % len(A)])
        c = C[(int(A[k] / (2 * math.pi) * n + 0.01)) % 4]
        m.add(GLOW, [(*at, 0.03), (*b, 0.03), (*a, 0.03)], [(0, 1, 2)], tint=c * 0.55)
        if L < 2:
            m.tube(METAL, [(*at, 0.035), (*a, 0.035)], 0.018, 4, BLACK * 2)

    def shape(pts, c, z):
        cx, cy = np.mean(pts, 0)
        m.add(GLOW, [(cx, cy, z)] + [(x, y, z) for x, y in pts], [(0, 1 + k, 1 + (k + 1) % len(pts)) for k in range(len(pts))], tint=c)
        if L < 2:
            m.tube(METAL, [(x, y, z) for x, y in (*pts, pts[0])], 0.022, 4, BLACK * 2)
    for s in (-1, 1):                                                        # one glove each side, thumbs inwards
        X = lambda q: [(s * (0.95 + x), y - 0.75) for x, y in q][::s]
        m.tube(METAL, [(0, 2.05, 0.05), (s * 0.5, 1.2, 0.05), (s * 0.85, 0.45, 0.05)], 0.03, 5, lin('#e8dcc0'))
        shape(X([(-0.42, 0.55), (0.42, 0.55), (0.45, 1.15), (-0.45, 1.15)]), lin('#e8d8b0') * 0.7, 0.045)
        red = lin('#c8201c') * 0.75
        shape(X([(-0.42, 0.55), (-0.62, 0.1), (-0.72, -0.5), (-0.6, -1.05), (-0.2, -1.35), (0.3, -1.3), (0.66, -0.95), (0.74, -0.4), (0.6, 0.15), (0.42, 0.55)]), red, 0.045)
        shape(X([(-0.5, 0.2), (-0.82, 0.02), (-0.98, -0.35), (-0.86, -0.68), (-0.6, -0.66), (-0.5, -0.3)]), red * 1.35, 0.06)
        shape(X([(-0.1, -1.05), (0.35, -0.95), (0.5, -0.55), (0.2, -0.75)]), lin('#f08a6a') * 0.8, 0.062)
    m.pop()


def tube_sign(m, pts, r, c):
    """A neon tube on small feet."""
    L = coarse(m)
    m.tube(GLOW, pts, r, (7, 5, 3)[L], c)


def front(m, F, cap, wing):
    """The tall pale wall: panels, a round window and a slot edged with neon, a long arc of light, fins with red words, doors of glass below."""
    L = coarse(m)
    x0, x1, zf, top = -24.2, 20.4, -12.4, 17.0
    PINK = (1.08, 1.0, 0.98)
    lower = [i for i in F if i['y'] < 7]
    m.push(0, 0, zf)
    hole, r = (-3.4, 12.6), 1.5
    n = (40, 24, 12)[L]
    ring = [(hole[0] + math.cos(a) * r, hole[1] + math.sin(a) * r) for a in np.linspace(0, 2 * math.pi, n + 1)]
    box = (-6.4, -0.4, 9.6, 15.6)

    def onto(p):                                                             # from the middle of the hole to the square round it
        dx, dy = p[0] - hole[0], p[1] - hole[1]
        k = 3.0 / max(abs(dx), abs(dy))
        return hole[0] + dx * k, hole[1] + dy * k
    ml.quad(m, 'facade_panel', x0, box[0], 7.8, top, 0, PINK)
    ml.quad(m, 'facade_panel', box[1], x1, 7.8, top, 0, PINK)
    ml.quad(m, 'facade_panel', box[0], box[1], 7.8, box[2], 0, PINK)
    ml.quad(m, 'facade_panel', box[0], box[1], box[3], top, 0, PINK)
    v = [(x, y, 0) for x, y in ring] + [(*onto(p), 0) for p in ring]
    f = [(q, n + 1 + q, n + 2 + q, q + 1) for q in range(n)]
    m.add('facade_panel', v, f, tint=PINK, normal=(0, 0, 1))
    for cx_, cy_ in ((box[0], box[2]), (box[1], box[2]), (box[0], box[3]), (box[1], box[3])):      # corners the fan leaves open
        near = sorted((onto(p) for p in ring[:-1]), key=lambda p: math.dist(p, (cx_, cy_)))[:2]
        if math.dist(near[0], (cx_, cy_)) > 0.01:
            a, b = near
            s = (a[0] - cx_) * (b[1] - cy_) - (a[1] - cy_) * (b[0] - cx_)
            t = [(cx_, cy_, 0), (*a, 0), (*b, 0)]
            m.add('facade_panel', t, [(0, 1, 2) if s > 0 else (0, 2, 1)], tint=PINK, normal=(0, 0, 1))
    v = [(x, y, z) for z in (0, -0.9) for x, y in ring]
    m.add(PAINT, v, [(q, q + 1, q + n + 2, q + n + 1) for q in range(n)], tint=np.array((0.62, 0.36, 0.34)), smooth=True)
    m.add(PAINT, [(*hole, -0.9)] + [(x, y, -0.9) for x, y in ring], [(0, q + 1, q + 2) for q in range(n)], tint=(0.72, 0.42, 0.40), normal=(0, 0, 1))
    tube_sign(m, [(x, y, 0.06) for x, y in [(hole[0] + math.cos(a) * 1.58, hole[1] + math.sin(a) * 1.58) for a in np.linspace(0, 2 * math.pi, n + 1)]], 0.085, CYAN * 1.8)
    block3(m, PAINT, -7.9, -7.2, 9.4, 15.4, 0, 0.02, (0.10, 0.10, 0.11), skip=('-z',))                                  # the slot
    tube_sign(m, [(-8.0, 9.3, 0.06), (-7.1, 9.3, 0.06), (-7.1, 15.5, 0.06), (-8.0, 15.5, 0.06), (-8.0, 9.3, 0.06)], 0.085, CYAN * 1.8)
    A = np.linspace(0, math.pi / 2, (30, 14, 7)[L])
    tube_sign(m, [(-7.0 + 15.5 * math.sin(a), 8.4 + 7.9 * math.cos(a), 0.07) for a in A] + [(20.3, 8.4, 0.07)], 0.10, lin('#35e0a0') * 1.8)
    for a, b in ((-7.8, 13.8), (18.2, 20.4)):                                # below the canopy and above the doors
        ml.quad(m, 'facade_panel', a, b, 5.1 if a < 0 else 4.0, 7.8, 0, PINK)
    for a, b in ((-24.2, -7.8), (13.8, 18.2)):                               # the two ways in
        k = -3.6
        ml.flat(m, PAINT, a, b, k, 0, 7.8, (0.8, 0.79, 0.76), up=False)
        for x, s in ((a, 1), (b, -1)):
            if x > -24:
                m.add('facade_panel', [(x, 0, k), (x, 0, 0), (x, 7.8, 0), (x, 7.8, k)], [(0, 1, 2, 3)[::s]], tint=PINK)
        if L < 2:
            for q in range(round((b - a) / 2.1)):
                for z in (-0.9, -2.6):
                    ml.lampshade(m, a + (q + 0.5) * (b - a) / round((b - a) / 2.1), 7.8, z, 0.15, 1.0, COOLW)
            block3(m, PAINT, a + 0.02, b - 0.02, 7.3, 7.8, 0, 0.35, WHITE, skip=('-z',))
            ml.quad(m, GLOW, a + 0.3, b - 0.3, 7.34, 7.40, 0.352, AMBER)
    for a, b, k in ((-7.8, 13.8, 3), (18.2, 20.4, 1)):
        for q in range(k):
            u0, u1 = a + (b - a) * q / k, a + (b - a) * (q + 1) / k
            m.push((u0 + u1) / 2, 0, 0.02)
            ml.unit(sys.modules[__name__], m, -(u1 - u0) / 2, (u1 - u0) / 2, 0.0, 7 + q * 3 + k, True, dict(STYLE, storey=4.4, count=q * 4 + 1, first=3, pier='vigan_brick', pier_tint=(1.0, 0.9, 0.85)))
            m.pop()
    for q, t in enumerate(('CINEMAS', 'FOOD', 'FASHION', 'LEISURE')):        # fins with words of red light
        y = 15.0 - q * 1.35
        block3(m, METAL, 12.0, 21.4, y - 0.32, y - 0.2, 0, 0.9, STEEL * 1.2, skip=('-z',))
        lm.letters(m, t, 12.4, y - 0.2, 0.35, 0.82, np.array((0.16, 0.02, 0.01)), deep=0.12, lit=RED * 1.3, centre=False)
    if L < 2:
        for x in (12.3, 15.4, 18.5, 21.2):
            m.box(METAL, 0.08, 5.6, 0.08, (x, 12.6, 0.94), tint=STEEL * 1.1)
    lm.letters(m, 'Thrilla', -3.6, 5.45, 2.1, 1.05, WHITE, font='serif', deep=0.12, lit=lin('#dfe9ff') * 1.2, centre=False)     # over the doors, on the canopy
    lm.letters(m, 'MALL', 2.2, 5.45, 2.1, 0.95, np.array((0.3, 0.2, 0.0)), deep=0.12, lit=lin('#ffd23a') * 1.2, centre=False)
    m.pop()
    for y0, y1, z in ((7.8, top, -16.0),):                                   # its back, over the halls
        m.push(0, 0, z, math.pi)
        ml.quad(m, 'stucco_cream', -x1, -x0, y0, y1, 0, (1, 1, 1))
        m.pop()
    for x, a in ((x1, math.pi / 2), (x0, -math.pi / 2)):
        m.push(x, 0, (zf - 16) / 2, a)
        ml.quad(m, 'facade_panel', -1.8, 1.8, 7.8, top, 0, PINK)
        m.pop()
    for i, glow in ((cap, WARM), (wing, lin('#2f6cff'))):                    # the canopy, and the roof that leans out with blue light under it
        a, b, y0, y1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['y'] - i['h'] / 2, i['y'] + i['h'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
        block3(m, PAINT, a, b, y0, y1, z0, z1, WHITE * 1.05)
        if L < 2:
            for q in range(round((b - a) / 2.2)):
                ml.lampshade(m, a + 1.1 + q * 2.2, y0, z1 - 1.0, 0.12)
            if glow is not WARM:
                block3(m, PAINT, a, b, y0 - 0.5, y0, -12.4, -12.0, WHITE, skip=('-z', '+y'))
                ml.flat(m, GLOW, a, b, -12.0, -11.3, y0 - 0.006, glow * 0.9, up=False)
                ml.flat(m, GLOW, a, b, -11.3, -10.5, y0 - 0.006, glow * 0.35, up=False)
    sx = -1.0                                                                # the name on the roof
    for x in (sx + 0.5, sx + 4, sx + 8, sx + 12.5):
        m.tube(METAL, [(x, 17.4, -10.6), (x, 18.0, -10.6)], 0.05, (6, 4, 3)[L], STEEL)
        m.tube(METAL, [(x, 17.4, -12.0), (x, 19.4, -10.75)], 0.035, (5, 3, 3)[L], STEEL)
    m.add(PAINT, [(sx - 0.3, 17.7, -10.72), (sx + 2.2, 17.7, -10.72), (sx + 3.3, 21.0, -10.72), (sx + 1.3, 21.0, -10.72)], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=GREEN * 0.55)
    if L < 2:
        tube_sign(m, [(sx - 0.3, 17.7, -10.68), (sx + 2.2, 17.7, -10.68), (sx + 3.3, 21.0, -10.68), (sx + 1.3, 21.0, -10.68), (sx - 0.3, 17.7, -10.68)], 0.05, lin('#39ff6a'))
    _, e = lm.letters(m, 'Thrilla', sx + 0.4, 18.1, -10.64, 2.0, np.array((0.2, 0.2, 0.25)), font='serif', deep=0.16, lit=lin('#cfe0ff') * 1.2, centre=False)
    lm.letters(m, 'MALL', e + 0.5, 18.1, -10.64, 1.7, np.array((0.25, 0.1, 0.0)), deep=0.16, lit=AMBER * 1.3, centre=False)


def corner(m, of):
    """The terrace across the street: blue-grey wall, red kerb, steps, brick behind glass, and the deep white wedge above it."""
    L = coarse(m)
    for i in of('terrace'):
        a, b, y1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['y'] + i['h'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
        big = i['w'] > 5
        block3(m, PAINT if big else 'vigan_brick', a, b, 0, y1, z0, z1, (0.22, 0.26, 0.32) if big else (1.1, 0.9, 0.85), skip=('-y', '+y'))
        ml.flat(m, 'porcelain' if big else 'vigan_brick', a, b, z0, z1, y1, (0.85, 0.8, 0.75) if big else (1.1, 0.9, 0.85))
        if big and L < 2:
            block3(m, PAINT, a - 0.05, b + 0.05, y1 - 0.06, y1 + 0.005, z0 - 0.05, z0 + 0.15, WHITE, skip=('-y',))
            block3(m, PAINT, a - 0.3, b + 0.3, 0, 0.14, z0 - 0.3, z0, lin('#b02a22'), skip=('-y', '+z'))
    for i in of('terrace_wall'):
        a, b, z0 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2
        m.push(0, 0, z0, math.pi)
        for q in range(3):
            u0, u1 = -b + (b - a) * q / 3, -b + (b - a) * (q + 1) / 3
            m.push((u0 + u1) / 2, 0, 0.0)
            ml.unit(sys.modules[__name__], m, -(u1 - u0) / 2, (u1 - u0) / 2, 1.2, 21 + q * 5, True, dict(STYLE, storey=4.0, count=q * 5 + 4, first=8, pier='vigan_brick', pier_tint=(1.1, 0.95, 0.9), sign_tint=np.array((0.10, 0.03, 0.02))))
            m.pop()
        m.pop()
        for x, t in ((a, -math.pi / 2), (b, math.pi / 2)):
            m.push(x, 0, i['z'], t)
            ml.quad(m, 'vigan_brick', -i['d'] / 2, i['d'] / 2, 1.2, 5.2, 0, (1.0, 0.9, 0.85))
            m.pop()
    for i in of('wedge'):
        a, b, y0, y1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['y'] - i['h'] / 2, i['y'] + i['h'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
        block3(m, 'facade_panel', a, b, y0, y1, z0, z1, (1.08, 1.06, 1.02), skip=('-y', '+y'))
        ml.flat(m, PAINT, a, b, z0, z1, y1, (0.5, 0.49, 0.47))
        ml.flat(m, PAINT, a, b, z0, z1, y0, (0.82, 0.78, 0.73), up=False)
        if L < 2:
            block3(m, PAINT, a - 0.05, b + 0.05, y1 - 0.12, y1 + 0.06, z0 - 0.06, z0 + 0.1, WHITE, skip=('-y',))
            for q in range(round((b - a) / 2.2)):
                for z in (z0 + 1.0, z0 + 3.2):
                    ml.lampshade(m, a + 1.1 + q * 2.2, y0, z, 0.12)
        m.push(0, 0, z0, math.pi)
        m.add(PAINT, [(-4.6, y0 + 0.15, 0.06), (-2.6, y0 + 0.15, 0.06), (-1.8, y1 + 0.35, 0.06), (-3.3, y1 + 0.35, 0.06)], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=GREEN * 0.5)
        _, e = lm.letters(m, 'Thrilla', -4.0, y0 + 0.55, 0.08, 1.35, WHITE, font='serif', deep=0.12, face=lin('#a03428'), centre=False)
        lm.letters(m, 'MALL', e + 0.35, y0 + 0.55, 0.08, 1.15, WHITE, deep=0.12, face=lin('#a03428'), centre=False)
        m.pop()
    for i in of('front_post'):
        m.lathe(METAL, [(i['w'], i['y'] - i['h'] / 2), (i['w'], i['y'] + i['h'] / 2)], (16, 9, 6)[L], (i['x'], 0, i['z']), tint=STEEL * 1.3, caps=(False, False))


def street(m, i):
    """The crossing: patched asphalt, walks of pale concrete, red and white kerbs, zebra bars, yellow lines."""
    ml.floor(m, i, dict(ground='city_asphalt', ground_tint=np.array((0.9, 0.9, 0.9))))
    y = 0.006
    for z0, z1, s in ((-16, -5.4, 1), (5.8, 16, -1)):
        for a, b in ((-24.2, 20.4),):
            n = (12, 6, 3)[coarse(m)]
            for q in range(n):
                u0, u1 = a + (b - a) * q / n, a + (b - a) * (q + 1) / n
                ml.flat(m, 'ramp_concrete', u0, u1, z0, z1, y, np.array((1.1, 1.08, 1.04)) * (0.92 + 0.12 * rnd(q, z0)))
        if coarse(m) < 2:
            e = z1 if s > 0 else z0
            for q in range(36):
                u = -24.2 + q * 44.6 / 36
                ml.flat(m, PAINT, u, u + 44.6 / 36, e - 0.1, e + 0.1, y + 0.005, lin('#a8281e') if q % 2 else np.array((0.6, 0.6, 0.57)))
    if coarse(m) < 2:
        lm.zebra(m, -21.4, -10.6, -5.2, 5.6, y, 'z')
        lm.zebra(m, 14.0, 18.0, -5.2, 5.6, y, 'z')
        for q in range(7):
            ml.flat(m, PAINT, -8.6 + q * 3.1, -7.0 + q * 3.1, 0.13, 0.27, y, lin('#c89a1c') * 0.8)


def wires(m, of):
    """The tangle every old street in the city has."""
    P = of('pole')
    for p in P:
        lm.pole(m, p['x'], p['z'], p['y'] + p['h'] / 2)
    if len(P) == 2:
        a, b = sorted(P, key=lambda p: p['x'])
        A, B = (a['x'], 8.1, a['z']), (b['x'], 8.1, b['z'])
        lm.cables(m, A, B, 16, 0.5, 3)
        lm.cables(m, (a['x'], 7.0, a['z']), (b['x'], 7.0, b['z']), 12, 0.8, 4, 0.35)
        lm.cables(m, A, (-24.1, 9.6, -6.0), 10, 0.5, 5)
        lm.cables(m, B, (20.3, 9.6, -6.0), 8, 0.3, 6)
        lm.cables(m, B, (13.3, 7.7, 8.7), 4, 0.4, 7, 0.2)


def own(m, data, items, plan):
    of = lambda k: [i for i in items if i['material'] == k]
    used = []
    if of('front'):
        for i in of('asphalt'):
            street(m, i)
        front(m, of('front'), of('front_cap')[0], of('front_wing')[0])
        corner(m, of)
        wires(m, of)
        for k in ('front', 'asphalt', 'front_cap', 'front_wing', 'terrace', 'terrace_wall', 'wedge', 'front_post', 'pole'):
            used += of(k)
    L = coarse(m)
    for i in of('stage'):                                                    # the round stage under the skylight
        y1, y0 = i['y'] + i['h'] / 2, i['y'] - i['h'] / 2
        n = (48, 26, 14)[L]
        ml.annulus(m, 'narra_wood', i['x'], i['z'], 0, i['w'], y1, n, (1.5, 1.2, 0.95))
        ml.hoop(m, PAINT, i['x'], i['z'], i['w'], y0, y1, n, WHITE)
        ml.hoop(m, GLOW, i['x'], i['z'], i['w'] + 0.004, y1 - 0.09, y1 - 0.05, n, AMBER * 0.9)
        used.append(i)
    if of('light_ring'):
        n, y = (48, 26, 14)[L], 9.85
        for r, inward in ((2.75, False), (2.2, True)):
            ml.hoop(m, PAINT, 0, 0, r, y - 0.15, y + 0.15, n, WHITE, inward)
        ml.annulus(m, PAINT, 0, 0, 2.2, 2.75, y + 0.15, n, WHITE)
        ml.annulus(m, GLOW, 0, 0, 2.2, 2.75, y - 0.15, n, COOLW * 1.3, up=False)
        for q in range(4):
            a = q * math.pi / 2 + 0.78
            ml.rod(m, (math.sin(a) * 2.47, y, math.cos(a) * 2.47), (math.sin(a) * 1.9, STYLE['lid'], math.cos(a) * 1.9), 0.015, STEEL)
        used += of('light_ring')
    for i in items:
        if i['material'] == 'sign' and i['h'] > 4:
            glove_picture(m, i)
            used.append(i)
    return {id(i) for i in used}


PROPS = {
    'kiosk': ('solid', mp.kiosk('narra_wood', (1.5, 1.2, 0.95), '#8fae2e', (0.8, 0.78, 0.72), 'LOCKETS   WATCH STRAPS')),
    'concrete_planter': ('solid', mp.planter_box('ramp_concrete', (1.05, 1.03, 0.98), (0.7, 0.68, 0.63))),
    'ticket_booth': ('solid', mp.p_ticket_booth),
    'concrete_block': ('solid', sd.p_concrete_block),
    'phone_booth': ('breaks', mp.p_phone_booth), 'arcade_cabinet': ('breaks', mp.arcade('SPACE RAIDER')), 'record_bin': ('breaks', mp.p_record_bin), 'shoe_rack': ('breaks', mp.p_shoe_rack),
    'neon_sign': ('hangs', mp.p_neon_sign), 'wire_tangle': ('hangs', mp.p_wire_tangle),
    'old_sedan': ('explodes', mp.car('#a8641c', 'PKB 176', old=True)), 'food_cart': ('explodes', mp.food_cart('BANANA CUE', '#8a3a1c', '#e8c878')),
}
EYES = dict(landmark=[((-13.5, 1.7, -9.3), (3, 6.0, 1), 18), ((-1.5, 1.7, 0.5), (6, 7, -5), 16)])
SHEET = dict(title='ALI MALL', under='Two times of day: a rainy noon, and a power cut.', times=dict(rainy_noon='Rain on the skylights, warm round lamps', power_cut='The lamps are out'),
             layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32)], views=dict(wide=((-46, -54, 34), (0, 6, 4), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), hall=((-14, -2, 1.8), (6, 1, 4.0), 22)), gain=dict(), close_time='rainy_noon', close=[
                 ('The spiral ramp', (-14, -6, 1.7), (4, 2, 3.0), 26), ('Shop fronts', (-12, 24, 1.7), (-24, 30, 2.4), 28), ('Terrazzo and tile', (-14, 36, 1.7), (-8, 20, 1.0), 30)])
ml.setup(globals(), 'ali_mall')
block, lights, stopper, prop, horizon = (globals()[k] for k in ('block', 'lights', 'stopper', 'prop', 'horizon'))

if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'ali_mall')
