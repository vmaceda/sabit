"""Clothes with a body: shirts on wire hangers, trousers and towels on pegs. The game moves them in its wind.

The same garments as src/world/Laundry.ts. The material is called `laundry`; its texture coordinates are not a picture:
u is a whole number (the beat it moves to) plus the way the garment faces / 7, v is how far a point hangs below the line.
"""
import math

import numpy as np

import sabit_intramuros as si

lin = si.lin
LAUNDRY = 'laundry'
DYES = ['#d6d0c2', '#e4e0d6', '#2f4d70', '#8f4438', '#b08c3c', '#4a6d60', '#6a4a68', '#26303c', '#7d9aae', '#c98a86', '#5f6f3e', '#a8a49a']
DENIM = ['#33465f', '#4a5f7a', '#23293a', '#6d6250', '#3c3f3a']
PI = math.pi
sin, cos = math.sin, math.cos


def _y(a):
    return np.array([[cos(a), 0, sin(a)], [0, 1, 0], [-sin(a), 0, cos(a)]])


def _mix(table, v):
    k = 1
    while k < len(table) - 1 and table[k][0] < v:
        k += 1
    a, b = np.array(table[k - 1], float), np.array(table[k], float)
    return a + (b - a) * min(1, max(0, (v - a[0]) / (b[0] - a[0])))


def _dyes(g, base):
    c, kind = lin(base) * g.uniform(0.8, 1.1), g.random()
    other = lin(DYES[g.integers(len(DYES))]) if kind < 0.25 else c * 0.72
    if kind < 0.2:
        return lambda u, v: c if int(v * 11) % 2 else other
    if kind < 0.3:
        return lambda u, v: c if int(u * 16) % 2 else other
    return lambda u, v: other if v > 0.93 else c


def _grid(m, nu, nv, at, dye, p, yaw, beat, top, sway=1.0):
    """Cloth in a grid. Each row's colour belongs to its faces, so stripes stay sharp."""
    P = np.array([[at(i / nu, j / nv) for i in range(nu + 1)] for j in range(nv + 1)])
    turn = _y(yaw)
    all_ = m.stack[-1][1] @ turn                                                # the way it faces in its block, not in its shop
    face = (math.atan2(all_[0, 2], all_[0, 0]) % (2 * PI)) / 7
    V, F, C, U = [], [], [], []
    for j in range(nv):
        for i in range(nu):
            q = [P[j, i], P[j + 1, i], P[j + 1, i + 1], P[j, i + 1]]
            F.append(tuple(range(len(V), len(V) + 4)))
            V += q
            C += [dye((i + 0.5) / nu, (j + 0.5) / nv)] * 4
            U += [(beat + face, 1 - min(1.0, max(0.0, (top - w[1]) * sway))) for w in q]
    # Normals shared by neighbours, or the folds would be flat strips.
    d = np.zeros_like(P)
    a, b = np.gradient(P, axis=1), np.gradient(P, axis=0)
    if np.allclose(P[1:, 0], P[1:, -1], atol=1e-6):                           # a tube: its long edges are one
        a[:, 0] = a[:, -1] = (P[:, 1] - P[:, -2]) / 2
    d = np.cross(b, a)
    d /= np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-9)
    N = [d[y, x] for j in range(nv) for i in range(nu) for y, x in ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))]
    m.add(LAUNDRY, V, F, p, turn, np.array(C), uv=U, smooth=True, normal=np.array(N))


def shirt(m, g, p, yaw, beat, kind='tee', fine=0):
    """On a hanger. p: the line; the shirt hangs 7.5 cm lower."""
    p = np.asarray(p, float) - (0, 0.075, 0)
    dye, size = _dyes(g, DYES[g.integers(len(DYES))]), g.uniform(0.86, 1.1)
    long, hem = (0.98 if kind == 'dress' else 0.66) * size, 0.3 if kind == 'dress' else 0.225
    ph, n = g.uniform(0, 6), int(g.integers(4, 7))
    body = [(0, 0.07, 0.015, 0.035), (0.1, 0.135, 0.04, 0.04), (0.2, 0.2, 0.075, 0.045), (0.34, 0.2, 0.2, 0.06), (0.62, 0.185 if kind == 'dress' else 0.205, 0.45, 0.06), (1, hem, 1, 0.075)]

    def trunk(u, v):
        _, w, y, d = _mix(body, v)
        a, o = u * 2 * PI, max(0, v - 0.28) / 0.72
        f = sin(a * n + ph + v * 1.3) * 0.026 * o + sin(a * 3 - ph + v * 7) * 0.007
        drop = y * size if v <= 0.34 else 0.2 * size + (long - 0.2 * size) * ((v - 0.34) / 0.66)
        return cos(a) * (w * size + f * 0.5), -drop - (0.03 * max(0, sin(a)) if v < 0.05 else 0) - 0.012 * o * sin(a * 2 + ph), sin(a) * d + f * (1 if sin(a) >= 0 else -0.8)
    _grid(m, (16, 8)[fine], (7, 4)[fine], trunk, dye, p, yaw, beat, 0.075)
    if kind != 'dress' or g.random() > 0.5:
        arm = (0.52 if kind == 'long' else 0.2) * size
        for s in (-1, 1):
            out = g.uniform(0.32, 0.52)

            def sleeve(u, v, s=s, out=out):
                a = u * 2 * PI
                w = 0.075 - 0.02 * v + 0.006 * sin(a * 3 + v * 9 + ph)
                x = 0.17 * size + arm * v * (out * (1 - 0.45 * v) if kind == 'long' else out + 0.25) + cos(a) * w * 0.55
                return s * x, -0.115 * size - arm * v * 0.93 + cos(a) * w * 0.8 * (1 - v * 0.4), sin(a) * (0.04 + 0.008 * v) + 0.01 * sin(v * 8 + ph)
            _grid(m, (8, 5)[fine], ((5, 2) if kind == 'long' else (2, 1))[fine], sleeve, dye, p, yaw, beat, 0.075)
    if fine == 0:
        t = _y(yaw)
        m.tube(si.METAL, [p + t @ np.array(q) for q in ((0.016, 0.068, 0), (0, 0.082, 0), (-0.016, 0.066, 0), (0, 0.045, 0), (0, 0.005, 0), (0.19, -0.06, 0))], 0.003, 3, (0.45, 0.46, 0.47))
        m.tube(si.METAL, [p + t @ np.array(q) for q in ((0, 0.005, 0), (-0.19, -0.06, 0))], 0.003, 3, (0.45, 0.46, 0.47))


def trousers(m, g, p, yaw, beat, short=False, fine=0):
    base = DENIM[g.integers(len(DENIM))]
    c = lin(base) * g.uniform(0.85, 1.1)
    dye = _dyes(g, base) if short else (lambda u, v: c * (0.72 if v > 0.93 else 1))
    long, ph = 0.46 if short else 0.98, g.uniform(0, 6)
    _grid(m, (14, 8)[fine], (2, 1)[fine], lambda u, v: (cos(u * 2 * PI) * (0.2 + 0.02 * v), -0.26 * v - 0.018 * (1 - v) * abs(sin(u * 2 * PI)), sin(u * 2 * PI) * (0.022 + 0.045 * v) + 0.006 * sin(u * 10 * PI + ph)), dye, p, yaw, beat, 0)
    for s in (-1, 1):
        def leg(u, v, s=s):
            a = u * 2 * PI
            w = (0.108 if short else 0.105 - 0.022 * v) + 0.009 * sin(a * 3 + v * 11 + ph + s)
            return s * (0.108 + 0.012 * v) + cos(a) * w, -0.24 - (long - 0.24) * v, sin(a) * (0.05 + 0.012 * sin(v * 6 + ph)) + 0.018 * s * v * sin(ph)
        _grid(m, (8, 5)[fine], ((2, 1) if short else (5, 2))[fine], leg, dye, p, yaw, beat, 0)


def towel(m, g, p, yaw, beat, wide, long, fine=0, over=0.0):
    """over: half the thickness of a rail it lies on; with a rail behind it, it moves less."""
    dye, back, ph = _dyes(g, DYES[g.integers(len(DYES))]), long * g.uniform(0.55, 0.9), g.uniform(0, 6)
    n, total = max(2, round(wide * 5)), long + back

    def at(u, v):
        s = v * total - long
        down = abs(s)
        deep = min(1, down / 0.35)
        f = sin(u * n * 2 * PI + ph) * 0.034 * deep + sin(u * n * 4 * PI + ph * 2 + down * 5) * 0.009 * deep
        return (u - 0.5) * wide * (1 - 0.05 * deep), -down - 0.014 * sin(u * PI * 3) ** 2 * (1 - deep), (1 if s < 0 else -1) * (0.008 + over * min(1, down / 0.03) + 0.03 * deep) + f
    _grid(m, max(6, round(wide * (12, 6)[fine])), (9, 5)[fine], at, dye, p, yaw, beat, 0, 0.3 if over else 1.0)


def hang(m, at, long, yaw, seed, fine=0, reach=1.0):
    """Fills a line. at(f): the line from 0 to 1. reach: the lowest a garment may hang, for lines over a balcony rail."""
    g = np.random.default_rng(int(abs(seed) * 1000) + 7)
    s, beat = g.uniform(0.15, 0.3), int(g.integers(28))
    while s < long - 0.3:
        k = g.random()
        half = 0.13 if k < 0.5 else 0.24 if k < 0.74 else g.uniform(0.24, 0.34)
        if s + 2 * half > long - 0.12:
            break
        p = np.asarray(at((s + half) / long), float)
        if k < 0.5:
            shirt(m, g, p, yaw + PI / 2 + g.uniform(-0.5, 0.5), beat, 'tee' if k < 0.32 else 'long' if k < 0.42 or reach < 0.95 else 'dress', fine)
        else:
            if k < 0.74:
                trousers(m, g, p, yaw, beat, k > 0.65 or reach < 0.95, fine)
            else:
                towel(m, g, p, yaw, beat, half * 2 - 0.04, min(reach, g.uniform(0.6, 0.8)), fine)
            if fine == 0:
                for x in (-half + 0.07, half - 0.07):
                    m.box(si.PAINT if hasattr(si, 'PAINT') else 'paint', 0.012, 0.07, 0.022, p + _y(yaw) @ np.array((x, -0.012, 0)), _y(yaw), lin(['#b89a68', '#3f7fae', '#b8433a'][g.integers(3)]))
        s += 2 * half + g.uniform(0.05, 0.2)
        beat = (beat + 1 + int(g.integers(5))) % 30
