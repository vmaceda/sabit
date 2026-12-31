"""Life for the tanks of the ocean park: fish, jellies, rays, corals, kelp, rocks. Own shapes, no pictures.

Used twice: by make_tanks.py for the windows (rendered once), and by sabit_ocean_park.py in the open tanks.
Fish that swim are of the material `fish`: their texture coordinates are not a picture but the way from the middle of the round they swim, in metres.
"""
import math

import numpy as np

import sabit_divisoria as sd
import sabit_intramuros as si
from sabit_malls import coarse, lin

PAINT, CLOTH, GLOW = 'paint', 'cloth', 'lit'
FISH = 'fish'
PI = math.pi
HUES = [lin(c) for c in ('#e8862a', '#f0c23a', '#3a7fd0', '#c8d4dc', '#7a4aa8', '#e0588a', '#2f9a8a', '#f2ede0')]


def _hash(v, s=0.0):
    a = np.sin(np.asarray(v, float) @ np.array((127.1, 311.7, 74.7)) + s) * 43758.5453
    return a - np.floor(a)


def lumps(P, k, s=0.0):
    """Soft noise from a few waves."""
    P = np.asarray(P, float) * k
    return (np.sin(P[..., 0] * 1.7 + 1.3 * np.sin(P[..., 1] * 1.1 + s)) + np.sin(P[..., 1] * 2.1 + 1.7 * np.sin(P[..., 2] * 0.9 + s * 2)) + np.sin(P[..., 2] * 1.9 + 1.1 * np.sin(P[..., 0] * 1.3 + s * 3))) / 3


def fish(m, at, yaw, size, kind=0, centre=None, mat=None, bend=0.0):
    """kind: 0 slim and silver, 1 tall and striped, 2 orange with white bands, 3 blue with a yellow tail, 4 a grouper, 5 a reef shark. yaw 0 swims to +z. centre: the middle (x, z) of its round."""
    L = coarse(m)
    n, k = (10, 6, 4)[L], (9, 5, 4)[L]
    T = np.linspace(0, 1, k)
    tall, wide = ((0.17, 0.09), (0.40, 0.10), (0.27, 0.13), (0.30, 0.10), (0.27, 0.19), (0.17, 0.14))[kind]
    prof = np.interp(T, (0, 0.06, 0.2, 0.42, 0.7, 0.9, 1.0), (0.04, 0.42, 0.85, 1.0, 0.62, 0.24, 0.20))
    V, C = [], []
    curve = lambda t: bend * (t - 0.35) ** 2 * np.sign(t - 0.35)
    for t, p in zip(T, prof):
        for a in np.arange(n) / n * 2 * PI:
            x, y = math.sin(a) * wide / 2 * p, math.cos(a) * tall / 2 * p
            V.append((x * size + curve(t) * size, y * size, (0.42 - t * 0.84) * size))
            up = math.cos(a)
            c = colour(kind, t, up)
            C.append(c)
    F = [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(k - 1) for i in range(n)]
    F += [tuple(range(n)), tuple(range((k - 1) * n, k * n))[::-1]]
    put(m, mat or FISH, V, F, C, at, yaw, centre, True)
    fins = []                                                                # tail, back, belly, sides
    e = curve(1.0)
    q = 0.42
    fins.append(((e, 0.02, -q), (e * 1.5, tall * 0.55, -q - 0.17), (e * 1.3, 0.0, -q - 0.09), (e * 1.5, -tall * 0.55, -q - 0.17), (e, -0.02, -q)))
    if kind == 5:
        fins[0] = ((e, 0.02, -q), (e * 1.6, 0.17, -q - 0.15), (e * 1.3, 0.02, -q - 0.06), (e * 1.5, -0.08, -q - 0.09), (e, -0.02, -q))
        fins.append(((0, 0.07, 0.10), (0, 0.19, -0.04), (0, 0.17, -0.055), (0, 0.075, -0.05)))
        for s in (-1, 1):
            fins.append(((s * 0.06, -0.03, 0.14), (s * 0.22, -0.10, -0.03), (s * 0.20, -0.10, -0.05), (s * 0.06, -0.045, 0.03)))
    else:
        fins.append(((0, tall * 0.44, 0.18), (0, tall * 0.74, 0.02), (0, tall * 0.60, -0.2), (curve(0.72), tall * 0.28, -0.2)))
        fins.append(((0, -tall * 0.36, -0.04), (0, -tall * 0.66, -0.14), (curve(0.72), -tall * 0.26, -0.2)))
    if L < 2 and kind != 5:
        for s in (-1, 1):
            fins.append(((s * wide * 0.46, -0.01, 0.16), (s * (wide * 0.5 + 0.09), -0.05, 0.03), (s * (wide * 0.5 + 0.03), -0.07, 0.05)))
    for i, P in enumerate(fins):
        P = [(x * size, y * size, z * size) for x, y, z in P]
        c = colour(kind, 1.05 if i == 0 else 0.5, 1.4)
        f = tuple(range(len(P)))
        put(m, mat or FISH, P, [f, f[::-1]], [c] * len(P), at, yaw, centre, False)
    if L == 0:
        for s in (-1, 1):
            r = 0.022 * size
            P = [(s * (wide * 0.36 * size) + s * r * 0.3, 0.02 * size + math.cos(a) * r, 0.30 * size + math.sin(a) * r) for a in np.arange(6) / 6 * 2 * PI]
            f = tuple(range(6))
            put(m, mat or FISH, P, [f if s < 0 else f[::-1], f[::-1] if s < 0 else f], [(0.01, 0.01, 0.012)] * 6, at, yaw, centre, False)


def colour(kind, t, up):
    silver = np.array((0.42, 0.50, 0.56))
    if kind == 0:
        return silver * (0.35 if up > 0.55 else 1.25 if up < -0.1 else 0.9) * (1.0 if t < 1 else 0.5)
    if kind == 1:
        band = (t * 7) % 1 < 0.42 and 0.08 < t < 0.95
        return np.array((0.02, 0.022, 0.03)) if band else lin('#f0d264') * 0.9 if t < 1 else lin('#f0d264') * 0.6
    if kind == 2:
        white = abs(t - 0.24) < 0.055 or abs(t - 0.55) < 0.06 or abs(t - 0.88) < 0.04
        return np.array((0.85, 0.85, 0.82)) if white else lin('#ea6a1e') * (0.9 if up < 1.2 else 0.7)
    if kind == 3:
        return lin('#f2c422') if t > 0.86 else lin('#2458c8') * (0.6 if up > 0.5 else 1.0)
    if kind == 5:
        return np.array((0.20, 0.22, 0.24)) * (0.8 if up > 0.2 else 1.0) if up > -0.25 else np.array((0.62, 0.64, 0.64))
    return lin('#6d5a44') * (0.7 + 0.5 * (math.sin(t * 31) * math.cos(up * 7) > 0.2)) * (0.8 if up > 0 else 1.2)


def put(m, mat, V, F, C, at, yaw, centre, smooth):
    turn = si._turn_y(yaw)
    uv = 'wall'
    if mat == FISH:
        q = np.asarray(V, float) @ turn.T + np.asarray(at, float)
        c = centre or (at[0], at[2])
        uv = np.stack([q[:, 0] - c[0], q[:, 2] - c[1]], 1)
        R = m.stack[-1][1]                                                   # as the block has it, not the shop inside it
        uv = np.stack([uv[:, 0] * R[0, 0] + uv[:, 1] * R[0, 2], uv[:, 0] * R[2, 0] + uv[:, 1] * R[2, 2]], 1)
        uv[:, 1] = 1 - uv[:, 1]                                              # files count that one from the other end
        uv = [tuple(p) for p in uv]
    m.add(mat, V, F, at, turn, np.array(C, float), uv=uv, smooth=smooth)


def shoal(m, centre, r, y, count, size, kind, seed, spread=(0.8, 0.5), mat=None, arc=2 * PI):
    """Fish on a round, all the same way, with elbow room."""
    g = np.random.default_rng(seed)
    for i in range(count):
        a, q = g.uniform(0, arc), r + g.uniform(-1, 1) * spread[0]
        s = size * g.uniform(0.75, 1.2)
        fish(m, (centre[0] + math.sin(a) * q, y + g.uniform(-1, 1) * spread[1], centre[1] + math.cos(a) * q), a + PI / 2 + g.uniform(-0.12, 0.12), s, kind, centre, mat, g.uniform(-0.5, 0.2))


def jelly(m, at, r, hue, seed, mat=GLOW, power=0.55):
    """A bell with a frilled rim, four arms and fine threads."""
    L = coarse(m)
    g = np.random.default_rng(seed)
    n, k = (22, 12, 7)[L], (7, 5, 3)[L]
    hue = np.asarray(hue)
    V, C = [], []
    for j, t in enumerate(np.linspace(0.02, 1, k)):
        for a in np.arange(n) / n * 2 * PI:
            q = math.sin(t * PI * 0.56) * r * (1 + 0.05 * math.cos(a * 8) * t)
            V.append((math.sin(a) * q, math.cos(t * PI * 0.56) * r * 0.75, math.cos(a) * q))
            C.append(hue * power * (0.35 + 0.65 * t ** 2 + 0.35 * (math.cos(a * 4) > 0.6) * (t < 0.6)))
    F = [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(k - 1) for i in range(n)] + [tuple(range(n))]
    m.add(mat, V, F, at, tint=np.array(C), smooth=True)
    m.add(mat, V, [f[::-1] for f in F], at, tint=np.array(C) * 0.5, smooth=True)
    if L < 2:
        for i in range(4):
            a = i * PI / 2 + g.uniform(-0.3, 0.3)
            P = [(math.sin(a) * r * 0.22 + 0.07 * r * math.sin(s * 5 + i), -s * r * 2.0, math.cos(a) * r * 0.22 + 0.07 * r * math.cos(s * 4 + i)) for s in np.linspace(0, 1, 7)]
            m.push(*at)
            m.tube(mat, P, r * 0.05, 4, hue * power * 0.6)
            m.pop()
        for i in range(14 if L == 0 else 6):
            a, l = i * 2 * PI / (14 if L == 0 else 6), g.uniform(1.6, 3.0) * r
            m.push(*at)
            m.tube(mat, [(math.sin(a) * r * 0.93 + 0.08 * r * math.sin(s * 6 + i), -0.12 * r - s * l, math.cos(a) * r * 0.93 + 0.08 * r * math.cos(s * 5 + i)) for s in np.linspace(0, 1, 6)], 0.004 + r * 0.008, 3, hue * power * 0.35)
            m.pop()


def ray(m, at, yaw, wide, mat=PAINT, lift=0.25, top='#4a5560', under='#d8d6cc', dots=True, centre=None, roll=0.0):
    """A manta seen from below or above: wide wings with a bend in them, a thin tail, two horns."""
    L = coarse(m)
    n, k = (17, 11, 7)[L], (9, 6, 4)[L]
    a, b = lin(top), lin(under)
    V, C, D = [], [], []
    for j in range(k):
        t = j / (k - 1)
        for i in range(n):
            u = i / (n - 1) * 2 - 1
            chord = 0.40 * (1 - abs(u) ** 1.35) + 0.015
            mid = 0.10 - 0.18 * abs(u) ** 1.6
            z = mid + chord * (0.5 - t) * 1.15
            y = lift * abs(u) ** 1.7 * 0.5 + 0.045 * math.sin(t * PI) * (1 - abs(u)) ** 1.5
            V.append((u * 0.5 * wide, y * wide * 0.6, z * wide))
            p = V[-1]
            spot = dots and _hash(np.round(np.array(p) / (0.05 * wide))) > 0.90
            C.append(a * (0.8 + 0.3 * t) + (0.5 if spot else 0))
            D.append(b * (1.0 if abs(u) < 0.7 else 0.55))
    def lean(P):                                                             # banked, as they fly
        c, s = math.cos(roll), math.sin(roll)
        return [(x * c - y * s, x * s + y * c, z) for x, y, z in P]
    F = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(k - 1) for i in range(n - 1)]
    low = [(x, y - 0.05 * wide * (1 - min(1, abs(x) / (0.5 * wide))) ** 1.2 - 0.004, z) for x, y, z in V]
    V, low = lean(V), lean(low)
    put(m, mat, V, [f[::-1] for f in F], C, at, yaw, centre, True)
    put(m, mat, low, F, D, at, yaw, centre, True)
    if L < 2:
        rim = [i for i in range(n)] + [(j + 1) * n - 1 for j in range(1, k)] + [(k - 1) * n + i for i in range(n - 2, -1, -1)] + [j * n for j in range(k - 2, 0, -1)]
        E = [V[i] for i in rim] + [low[i] for i in rim]
        c = len(rim)
        put(m, mat, E, [(i, (i + 1) % c, (i + 1) % c + c, i + c) for i in range(c)], [a * 0.8] * (2 * c), at, yaw, centre, False)
    s5 = (6, 5, 3)[L]
    tail = [(0, 0.0, -0.13 * wide - 0.62 * wide * t) for t in np.linspace(0, 1, 5)]
    for i in range(4):
        r0, r1 = 0.010 * wide * (1 - i / 4.4), 0.010 * wide * (1 - (i + 1) / 4.4)
        P = [(math.sin(q) * r + p[0], math.cos(q) * r + p[1], p[2]) for p, r in ((tail[i], r0), (tail[i + 1], r1)) for q in np.arange(s5) / s5 * 2 * PI]
        put(m, mat, P, [(q, (q + 1) % s5, (q + 1) % s5 + s5, q + s5)[::-1] for q in range(s5)], [a * 0.7] * (2 * s5), at, yaw, centre, True)
    for s in (-1, 1):
        P = lean([(s * 0.05 * wide, -0.01 * wide, 0.29 * wide), (s * 0.085 * wide, -0.01 * wide, 0.28 * wide), (s * 0.062 * wide, -0.03 * wide, 0.375 * wide)])
        put(m, mat, P, [(0, 1, 2), (2, 1, 0)], [a] * 3, at, yaw, centre, False)


# ------------------------------------------------------------------ the bottom
def rock(m, at, size, seed, mat=PAINT, tint=(0.20, 0.17, 0.15)):
    """size: half width, height, half depth. Rough, wider at the foot."""
    L = coarse(m)
    n, k = (20, 11, 7)[L], (10, 6, 4)[L]
    V = []
    for j in range(k):
        t = j / (k - 1)
        for i in range(n):
            a = i / n * 2 * PI
            q = (1 - t ** 2.6) ** 0.5 if j < k - 1 else 0.0
            V.append((math.sin(a) * q, t, math.cos(a) * q))
    V = np.array(V)
    b = lumps(V * np.array(size), 1.5 / max(size) + 0.6, seed) * 0.26 + lumps(V * np.array(size), 4.0, seed + 3) * 0.09
    P = V * np.array(size) * (1 + b)[:, None]
    P[:, 1] = np.maximum(P[:, 1], -0.02)
    c = np.asarray(tint)[None] * (0.55 + 0.75 * np.clip(0.5 + lumps(P, 2.1, seed + 9) * 0.6 + 0.35 * V[:, 1:2].T[0] - 0.2, 0, 1.1))[:, None]
    m.add(mat, P, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(k - 1) for i in range(n)], at, tint=c, smooth=True)


def antler(m, at, h, hue, seed, mat=PAINT):
    """Branching coral."""
    L, g, hue = coarse(m), np.random.default_rng(seed), np.asarray(hue)

    def grow(p, d, l, r, depth):
        q = p + d * l
        m.tube(mat, [tuple(p), tuple(p + d * l * 0.55 + g.normal(size=3) * l * 0.05), tuple(q)], r, (6, 4, 3)[L], hue * (0.55 + 0.22 * (3 - depth)))
        if depth == 0:
            if L == 0:
                m.lathe(mat, [(r, -r * 0.2), (r * 0.8, r * 0.8), (0, r * 1.2)], 5, tuple(q), tint=hue * 1.5)
            return
        for _ in range(2 + (g.random() > 0.5)):
            e = d + g.normal(size=3) * 0.55
            e[1] = abs(e[1]) + 0.25
            grow(q, e / np.linalg.norm(e), l * g.uniform(0.62, 0.86), r * 0.76, depth - 1)
    for i in range(3):
        a = i * 2.1 + g.random()
        d = np.array((math.sin(a) * 0.6, 1.0, math.cos(a) * 0.6))
        grow(np.asarray(at, float), d / np.linalg.norm(d), h * 0.42, h * 0.07, (2, 1, 1)[L])


def brain(m, at, r, hue, mat=PAINT):
    """A dome with winding grooves."""
    L, hue = coarse(m), np.asarray(hue)
    n, k = (34, 14, 8)[L], (12, 6, 4)[L]
    V, C = [], []
    for j in range(k):
        t = j / (k - 1) * PI / 2
        for i in range(n):
            a = i / n * 2 * PI
            d = np.array((math.cos(t) * math.sin(a), math.sin(t) * 0.8, math.cos(t) * math.cos(a)))
            w = math.sin(d[0] * 17 + 3 * math.sin(d[2] * 6)) * math.sin(d[2] * 15 + 3 * math.sin(d[0] * 5 + d[1] * 4))
            V.append(d * r * (1 + 0.035 * w))
            C.append(hue * (0.75 + 0.5 * w))
    m.add(mat, V, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(k - 1) for i in range(n)], at, tint=np.array(C), smooth=True)


def plates(m, at, r, hue, seed, mat=PAINT):
    """Table coral: ragged plates on short stems."""
    L, g, hue = coarse(m), np.random.default_rng(seed), np.asarray(hue)
    n = (24, 12, 7)[L]
    for j in range(3 if L < 2 else 1):
        y, q = r * (0.35 + 0.33 * j), r * (1 - 0.24 * j)
        x, z = at[0] + g.uniform(-0.25, 0.25) * r * j, at[2] + g.uniform(-0.25, 0.25) * r * j
        A = np.arange(n) / n * 2 * PI
        R = q * (0.86 + 0.14 * np.sin(A * 5 + j * 2 + seed) * np.sin(A * 3 + 1))
        ring = [(math.sin(a) * w, y + 0.10 * w, math.cos(a) * w) for a, w in zip(A, R)]
        V = [(0, y, 0)] + ring + [(0, y - 0.05 * r, 0)] + [(p[0], p[1] - 0.045 * r, p[2]) for p in ring]
        F = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [(n + 1, n + 2 + (i + 1) % n, n + 2 + i) for i in range(n)] + [(1 + i, n + 2 + i, n + 2 + (i + 1) % n, 1 + (i + 1) % n) for i in range(n)]
        C = [hue * 0.6] + [hue * 1.15] * n + [hue * 0.3] * (n + 1)
        m.add(mat, V, F, (x, at[1], z), tint=np.array(C))
        m.tube(mat, [(x, at[1] + (y - r * 0.4 if j else 0), z), (x, at[1] + y, z)], r * 0.09, (7, 4, 3)[L], hue * 0.5)


def tubes(m, at, h, hue, seed, mat=PAINT):
    """A clump of tube sponges."""
    L, g, hue = coarse(m), np.random.default_rng(seed), np.asarray(hue)
    for i in range((7, 5, 3)[L]):
        a, d = i * 2.4, 0.16 * h * math.sqrt(i)
        l, r = h * g.uniform(0.55, 1.0), h * g.uniform(0.07, 0.11)
        m.lathe(mat, [(r * 0.8, 0), (r, l * 0.5), (r * 1.15, l), (r * 0.8, l), (r * 0.6, l * 0.75)], (10, 6, 4)[L], (at[0] + math.sin(a) * d, at[1], at[2] + math.cos(a) * d), tint=hue * g.uniform(0.75, 1.15), caps=(False, True))


def fan(m, at, h, hue, yaw, seed, mat=PAINT):
    """A sea fan: flat, many thin twigs."""
    L, g, hue = coarse(m), np.random.default_rng(seed), np.asarray(hue)
    m.push(*at, yaw)
    for i in range((13, 7, 4)[L]):
        a = -1.05 + 2.1 * i / max(1, (13, 7, 4)[L] - 1)
        l = h * (0.72 + 0.28 * math.cos(a)) * g.uniform(0.9, 1.05)
        P = [(math.sin(a * t ** 0.7) * l * t, math.cos(a * t ** 0.8) * l * t, 0.02 * math.sin(t * 5 + i)) for t in (0, 0.3, 0.6, 1.0)]
        m.tube(mat, P, h * 0.012, 3, hue)
        if L == 0:
            for t in (0.4, 0.6, 0.8):
                p, q = np.array(P[1]) * 0, np.array((math.sin(a * t ** 0.7) * l * t, math.cos(a * t ** 0.8) * l * t, 0))
                for s in (-1, 1):
                    b = a + s * 0.7
                    m.tube(mat, [tuple(q), tuple(q + np.array((math.sin(b), math.cos(b), 0)) * h * 0.14)], h * 0.008, 3, hue * 1.1)
    m.pop()


def anemone(m, at, r, hue, seed, mat=PAINT):
    L, g, hue = coarse(m), np.random.default_rng(seed), np.asarray(hue)
    m.lathe(mat, [(r * 0.5, 0), (r * 0.62, r * 0.35), (0, r * 0.42)], (12, 7, 5)[L], at, tint=hue * 0.4)
    for i in range((46, 18, 7)[L]):
        a, q = i * 2.4, math.sqrt((i + 0.5) / (46, 18, 7)[L])
        p = np.array((math.sin(a) * q * r * 0.55, r * 0.36, math.cos(a) * q * r * 0.55)) + np.asarray(at)
        e = np.array((math.sin(a) * q * r * 0.6 + g.normal() * 0.06 * r, r * g.uniform(0.6, 0.85) * (1.1 - 0.5 * q), math.cos(a) * q * r * 0.6 + g.normal() * 0.06 * r))
        m.tube(mat, [tuple(p), tuple(p + e * 0.6), tuple(p + e)], r * 0.05, (4, 3, 3)[L], hue * g.uniform(0.7, 1.2))


def kelp(m, at, h, seed, mat=CLOTH, hue='#6a7a2a'):
    """A stem with long waving blades."""
    L, g, hue = coarse(m), np.random.default_rng(seed), lin(hue)
    way = lambda t: np.array((0.18 * math.sin(t * h * 0.9 + seed) * t, t * h, 0.14 * math.sin(t * h * 0.7 + seed * 2) * t)) + np.asarray(at)
    m.tube(mat, [tuple(way(t)) for t in np.linspace(0, 1, (9, 5, 3)[L])], 0.02, (5, 3, 3)[L], hue * 0.5)
    n = max(3, int(h * (5, 3, 1.5)[L]))
    for i in range(n):
        p, a, l = way((i + 0.7) / n), i * 2.4 + g.random(), g.uniform(0.35, 0.65)
        k = (6, 4, 3)[L]
        V = []
        for t in np.linspace(0, 1, k):
            c = p + np.array((math.sin(a) * t * l, 0.25 * t * l - 0.35 * t * t * l + 0.03 * math.sin(t * 9 + i), math.cos(a) * t * l))
            w = 0.055 * math.sin(PI * min(1, t * 0.9 + 0.08)) ** 0.6
            s = np.array((math.cos(a), 0.3 * math.sin(t * 8 + i), -math.sin(a))) * w
            V += [c - s, c + s]
        F = [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(k - 1)]
        m.add(mat, V, F + [f[::-1] for f in F], tint=hue * g.uniform(0.7, 1.3))


def reef(m, x0, x1, z0, z1, y, seed, thick=1.0, rock_mat=PAINT, big=1.0, rock_tint=(0.20, 0.17, 0.15), many=1):
    """Rocks with corals on and between them, higher towards z0."""
    g = np.random.default_rng(seed)
    pinks = [lin(c) for c in ('#c8607a', '#d88a4a', '#8a5ab0', '#d8b84a', '#5a9a8a', '#c04a4a', '#e0c8a8')]
    n = max(2, int((x1 - x0) * 0.75 * thick))
    tops = []
    for i in range(n):
        x, z = x0 + (i + g.uniform(0.2, 0.8)) * (x1 - x0) / n, g.uniform(z0, z1)
        d = 1 - (z - z0) / max(0.01, z1 - z0)
        r, h = g.uniform(0.45, 0.95) * big, g.uniform(0.35, 0.8) * big * (0.6 + 1.1 * d)
        rock(m, (x, y - 0.05, z), (r, h, r * g.uniform(0.6, 0.9)), seed + i, rock_mat, rock_tint)
        tops += [(x + g.uniform(-0.5, 0.5) * r, y + h * g.uniform(0.62, 0.86), z + g.uniform(-0.2, 0.45) * r) for _ in range(2 * many)]
    low = [(g.uniform(x0, x1), y, g.uniform(z0 + (z1 - z0) * 0.4, z1)) for _ in range(max(1, int(n * 0.9 * many)))]
    for i, p in enumerate(tops + low):
        c, q, k = pinks[g.integers(7)] * 0.85, g.random(), big * g.uniform(0.7, 1.15)
        if q < 0.30:
            antler(m, p, 0.34 * k, c, seed * 7 + i)
        elif q < 0.46:
            brain(m, (p[0], p[1] - 0.06, p[2]), 0.21 * k, c)
        elif q < 0.62:
            plates(m, p, 0.32 * k, c, seed + i)
        elif q < 0.76:
            tubes(m, p, 0.36 * k, c, seed + i)
        elif q < 0.88:
            fan(m, p, 0.5 * k, c, g.uniform(-0.6, 0.6), seed + i)
        else:
            anemone(m, p, 0.2 * k, c, seed + i)
