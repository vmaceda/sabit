"""SABIT: pieces shared by the stages that stand for a real place: cut letters, great curved fronts, date palms, a giant wheel far off."""
import math
import os

import numpy as np

import sabit_malls as ml
import sabit_wild  # noqa: F401
import sabit_bgc as bg
from sabit_malls import METAL, PAINT, CLOTH, GLOW, GLASS, BLACK, WHITE, STEEL, WARM, block3, coarse, flat, lin, quad, rnd

FONTS = {'sans': ('/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf', r'C:\Windows\Fonts\arialbd.ttf'), 'serif': ('/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf', r'C:\Windows\Fonts\georgiaz.ttf'),
         'light': ('/usr/share/fonts/opentype/inter/Inter-SemiBold.otf', r'C:\Windows\Fonts\arial.ttf')}
_cut = {}


def _glyphs(text, font, deep, fine):
    """The letters of a word as one mesh, one metre tall, starting at x = 0."""
    import bpy
    key = (text, font, deep, fine)
    if key not in _cut:
        c = bpy.data.curves.new('letters', 'FONT')
        for p in FONTS[font]:
            if os.path.exists(p):
                c.font = bpy.data.fonts.load(p, check_existing=True)
                break
        c.body, c.extrude, c.resolution_u = text, deep / 2, fine + 1
        o = bpy.data.objects.new('letters', c)
        bpy.context.scene.collection.objects.link(o)
        g = bpy.context.evaluated_depsgraph_get()
        me = o.evaluated_get(g).to_mesh()
        V = np.array([v.co[:] for v in me.vertices])
        F = [tuple(p.vertices) for p in me.polygons]
        o.evaluated_get(g).to_mesh_clear()
        bpy.data.objects.remove(o)
        caps = V[:, 1].max()
        V = V - (V[:, 0].min(), 0, 0)
        V[:, :2] /= caps
        V[:, 2] += deep / 2
        _cut[key] = V, F
    return _cut[key]


def letters(m, text, x, y, z, tall, tint, font='sans', deep=0.16, face=None, mat=PAINT, lit=None, bend=None, centre=True, spread=1.0):
    """Cut letters that stand on y. face: the colour of their fronts. lit: fronts that shine. bend(x): moves each point in z."""
    L = coarse(m)
    V, F = _glyphs(text, font, deep, (3, 1, 0)[L])
    V = V * (tall * spread, tall, 1) + (x, y, z)
    if centre:
        V[:, 0] -= (V[:, 0].max() - x) / 2
    front = [f for f in F if min(V[i][2] for i in f) > z + deep * 0.9]
    rest = [f for f in F if f not in set(front) and max(V[i][2] for i in f) > z + deep * 0.1]
    if bend:
        V = V + np.array([(0, 0, bend(v[0])) for v in V])
    m.add(mat, V, rest, tint=tint)
    m.add(GLOW if lit is not None else mat, V, front, tint=lit if lit is not None else face if face is not None else tint)
    return V[:, 0].min(), V[:, 0].max()


def date_palm(m, x, z, h, seed, y=0.0):
    """A stout date palm: a trunk of cut leaf bases, a full round head of fine stiff feathers."""
    k = coarse(m)
    g = np.random.default_rng(int(abs(seed) * 9973 + abs(x) * 7 + abs(z) * 13) % 2 ** 31)
    r0 = 0.24
    n, sides = ((16, 9), (7, 6), (2, 5))[k]
    P = []
    for j in range(n + 1):                                                   # zigzag: the stumps of old leaves
        t = j / n
        P.append((r0 * (1.25 - 0.3 * t + 0.25 * math.exp(-t * 9) + (0.05 if j % 2 else -0.04) * (k < 2)), h * t))
    m.lathe(PAINT, P, sides, (x, y, z), tint=np.array((0.13, 0.095, 0.065)), caps=(False, False))
    if k == 0:
        for j in range(int(h / 0.22)):
            for q in range(5):
                a, yy = q * 1.2566 + j * 0.6283, y + 0.25 + j * 0.22
                m.box(PAINT, 0.11, 0.13, 0.07, (x + math.sin(a) * r0 * 1.06, yy, z + math.cos(a) * r0 * 1.06), ml.turn(a), np.array((0.17, 0.122, 0.082)) * (0.75 + 0.45 * rnd(j, q, seed)), skip=('-z', '-y'))
    crown = np.array((x, y + h, z))
    V, F, C = [], [], []
    count, ns, nl = ((34, 6, 15), (24, 4, 8), (13, 3, 4))[k]
    for i in range(count):
        t0 = i / count
        a = i * 2.39996 + g.uniform(-0.15, 0.15)
        D = 1.32 - 2.0 * t0 ** 1.15 + g.uniform(-0.08, 0.08)
        L = g.uniform(2.5, 3.0) * (0.75 if i < 4 else 1)
        old = t0 > 0.93
        hue = np.array((0.26, 0.19, 0.08)) if old else np.array((0.085, 0.145, 0.045)) * g.uniform(0.8, 1.3)
        s, c = math.sin(a), math.cos(a)
        Q = [crown + np.array((s * 0.12, 0, c * 0.12))]
        for j in range(ns):
            Q.append(Q[-1] + np.array((s * math.cos(D), math.sin(D), c * math.cos(D))) * L / ns)
            D -= 0.95 / ns * (1 + 0.7 * j / ns)
        Q = np.array(Q)
        across = np.array((c, 0, -s))
        b = len(V)
        for j in range(ns + 1):
            wd = 0.03 * (1 - j / ns) + 0.005
            V += [Q[j] - across * wd, Q[j] + across * wd]
            C += [hue * 1.9] * 2
        F += [(b + 2 * j, b + 2 * j + 1, b + 2 * j + 3, b + 2 * j + 2) for j in range(ns)]
        at = lambda t: np.array([np.interp(t * ns, range(ns + 1), Q[:, q]) for q in range(3)])
        for j in range(nl):
            t = 0.12 + 0.87 * (j + 0.5) / nl
            p = at(t)
            d = at(min(1, t + 0.06)) - at(max(0, t - 0.06))
            d /= max(np.linalg.norm(d), 1e-6)
            up = np.cross(d, across)
            up *= 1 if up[1] > 0 else -1
            long = 0.52 * math.sin(math.pi * min(1, 0.22 + t * 0.74)) ** 0.6 + 0.06
            wd = d * (0.045, 0.085, 0.19)[k]
            for sg in (1, -1):
                tip = p + across * sg * long * 0.78 + d * long * 0.6 + up * long * 0.22 - np.array((0, long * 0.12, 0))
                b = len(V)
                V += [p - wd, p + wd, tip]
                sh = 0.7 + 0.6 * rnd(i, j, seed + sg)
                C += [hue * 0.7 * sh] * 2 + [hue * 1.5 * sh]
                F.append((b, b + 1, b + 2))
    m.add(CLOTH, V, F, tint=np.array(C), smooth=True)
    if k < 2:
        m.lathe(PAINT, [(0.16, -0.5), (0.34, -0.15), (0.2, 0.25)], 8, tuple(crown), tint=(0.17, 0.12, 0.07), caps=(False, False))


def shade_tree(m, x, z, h, seed):
    bg.tree(m, x, z, h, seed, bed=False)


def bed(m, i, stone, tint, plants=True):
    """A raised bed with a seat-wide rim, full of low leaves."""
    L = coarse(m)
    x0, x1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
    h = i['y'] + i['h'] / 2
    block3(m, stone, x0 + 0.06, x1 - 0.06, 0, h - 0.08, z0 + 0.06, z1 - 0.06, tint, skip=('-y', '+y'))
    t = np.asarray(tint) * 0.9
    for a, b, c, d in ((x0, x1, z0, z0 + 0.3), (x0, x1, z1 - 0.3, z1), (x0, x0 + 0.3, z0 + 0.3, z1 - 0.3), (x1 - 0.3, x1, z0 + 0.3, z1 - 0.3)):
        block3(m, stone, a, b, h - 0.08, h, c, d, t, bevel=0)
    flat(m, PAINT, x0 + 0.3, x1 - 0.3, z0 + 0.3, z1 - 0.3, h - 0.05, (0.045, 0.033, 0.022))
    if not plants:
        return
    n = max(3, round((x1 - x0) * (z1 - z0) * (3.2, 1.6, 0.5)[L]))
    for q in range(n):
        u, v = rnd(q, x0, 1), rnd(q, z0, 2)
        ml.fern(m, x0 + 0.4 + u * (x1 - x0 - 0.8), h - 0.06, z0 + 0.4 + v * (z1 - z0 - 0.8), 0.45 + 0.35 * rnd(q, 3), q + x0, (1, 1, 1) if q % 4 else (1.3, 0.55, 0.9))


def big_wheel(m, x, z, yaw, r, k, colours=('#d8dde0',), lit=None):
    """A giant wheel far off: two rims, cables, 36 cabins, a leaning leg on each side."""
    T = ml.si.TOWER
    m.push(x, 0, z, yaw)
    cy = r + 5
    n = (72, 36, 18)[k]
    white = np.array((0.62, 0.63, 0.64))
    P = lambda a, q, d: (math.cos(a) * q, cy + math.sin(a) * q, d)
    for d in (-1.1, 1.1):
        for q, t in ((r, 0.28), (r * 0.93, 0.18)):
            m.tube(T, [P(a, q, d) for a in np.linspace(0, 2 * math.pi, n + 1)], t, (5, 4, 3)[k], white)
    for q in range((36, 18, 9)[k]):
        a = q * 2 * math.pi / (36, 18, 9)[k]
        for d in (-1.1, 1.1) if k == 0 else (0,):
            m.tube(T, [P(a, 1.0, d * 1.6), P(a, r * 0.93, d)], 0.07 if k == 0 else 0.12, 3, white * 0.9)
        if k == 0:
            m.tube(T, [P(a, r * 0.93, 1.1), P(a + 0.087, r, 1.1), P(a + 0.1745, r * 0.93, 1.1)], 0.08, 3, white)
    for q in range(36 if k < 2 else 18):
        a = q * 2 * math.pi / (36 if k < 2 else 18)
        c = lin(colours[q % len(colours)])
        m.lathe(T, [(0, -1.25), (0.95, -0.9), (1.05, 0), (0.95, 0.75), (0, 1.05)], (8, 6, 5)[k], P(a, r + 1.5, 0), tint=c)
    m.lathe(T, [(1.5, -2.6), (1.5, 2.6)], (14, 8, 6)[k], (0, cy, 0), ml.LYING, white * 0.8)
    for s in (-1, 1):
        for e in (-1, 1):
            m.tube(T, [(e * r * 0.52, -1, s * 7.5), (0, cy, s * 2.2)], 0.6, (8, 5, 4)[k], white)
    m.pop()


def royal_palm(m, x, z, h, seed, y=0.0):
    """A royal palm of the avenues: a smooth pale trunk that swells in the middle, a green neck, a plume of long feathers."""
    k = coarse(m)
    T = [(0.30, 0), (0.24, 0.3), (0.20, h * 0.12), (0.24, h * 0.42), (0.19, h * 0.72), (0.14, h * 0.84)]
    m.lathe(PAINT, T, (14, 9, 5)[k], (x, y, z), tint=(0.40, 0.38, 0.34), caps=(False, False))
    if k == 0:
        for j in range(1, int(h * 0.82 / 0.32)):
            t = j * 0.32
            r = float(np.interp(t, [b for _, b in T], [a for a, _ in T]))
            m.lathe(PAINT, [(r, 0), (r + 0.006, 0.012), (r, 0.024)], 12, (x, y + t, z), tint=(0.22, 0.20, 0.17), caps=(False, False))
    m.lathe(PAINT, [(0.15, h * 0.84), (0.17, h * 0.87), (0.12, h * 0.97), (0.05, h * 1.02)], (12, 8, 5)[k], (x, y, z), tint=(0.10, 0.20, 0.05), caps=(False, False))
    ml.w.palm(Crown(m, h * 0.96 + y), x, z, 0.02, seed, y=h * 0.96 + y, lean=0.001, fronds=15, nuts=False)


class Crown:
    """Passes everything on to the model but the palm's own trunk."""

    def __init__(s, m, y):
        s.m, s.y = m, y

    def __getattr__(s, n):
        return getattr(s.m, n)

    def add(s, mat, *a, **k):
        if mat != ml.w.PLANK:
            s.m.add(mat, *a, **k)


def cables(m, a, b, n, sag, seed, spread=0.5):
    """A bundle of black service cables that hang between two poles."""
    L = coarse(m)
    g = np.random.default_rng(seed)
    for q in range((n, max(2, n // 2), 2)[L]):
        o, e, s = g.uniform(-spread, spread, 3) * (0.25, 1, 0.25), g.uniform(-spread, spread, 3) * (0.25, 1, 0.25), sag * g.uniform(0.6, 1.5)
        A, B = np.array(a) + o, np.array(b) + e
        m.tube(CLOTH, [tuple(A + (B - A) * t - (0, s * 4 * t * (1 - t), 0)) for t in np.linspace(0, 1, (11, 7, 4)[L])], g.choice((0.012, 0.018, 0.026)), (4, 3, 3)[L], BLACK * 1.3)


def pole(m, x, z, h, arms=True):
    """A round concrete pole of the power company with its cross arms and a transformer can."""
    L = coarse(m)
    m.lathe(PAINT, [(0.20, 0), (0.13, h)], (12, 8, 5)[L], (x, 0, z), tint=(0.34, 0.33, 0.31))
    if L < 2 and arms:
        for y in (h - 0.5, h - 1.3):
            m.box(PAINT, 1.9, 0.1, 0.1, (x, y, z), tint=(0.20, 0.17, 0.14))
            for u in (-0.85, -0.45, 0.45, 0.85):
                m.lathe(PAINT, [(0.05, 0), (0.06, 0.06), (0.03, 0.16)], 7, (x + u, y + 0.05, z), tint=(0.25, 0.14, 0.09))
        m.lathe(METAL, [(0.24, 0), (0.26, 0.05), (0.26, 0.75), (0.2, 0.82)], (14, 8)[L], (x + 0.42, h - 2.7, z), tint=STEEL * 0.8)


def zebra(m, x0, x1, z0, z1, y, along='z'):
    """White bars of a crossing, worn."""
    a, b = (x0, x1) if along == 'z' else (z0, z1)
    n = max(2, round((b - a) / 1.0))
    for q in range(n):
        u = a + (q + 0.25) * (b - a) / n
        v = u + (b - a) / n * 0.5
        t = np.array((0.55, 0.55, 0.52)) * (0.75 + 0.3 * rnd(q, x0, z0))
        flat(m, PAINT, *((u, v, z0, z1) if along == 'z' else (x0, x1, u, v)), y, t)
