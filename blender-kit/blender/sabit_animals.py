"""SABIT: the animals of the zoo. Every body is one skin over smoothly joined shapes, with a skeleton to move it.

    python sabit_animals.py OUT.glb [STATUE.npz]

Needs numpy and scikit-image, fast-simplification. Nose to +Z, feet at 0, metres, colours linear.
Two levels of each: tiger_0 (near) and tiger_1 (far). The coat itself (stripes, hair, scales) is painted by the game from
where a point lies on the resting body.
"""
import json
import struct
import sys

import numpy as np

V = lambda *a: np.array(a, float)


def hexa(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


class Animal:
    def __init__(s, name, step, blend):
        s.name, s.step, s.blend = name, step, blend
        s.bones, s.shapes, s.extras, s.eyes, s.mane = {}, [], [], [], []                    # name: (parent, place); (bone, a, b, ra, rb, flat, blend)

    def bone(s, name, parent, at):
        s.bones[name] = (parent, V(*at))

    def rod(s, bone, a, b, ra, rb, flat=1.0, blend=None):
        """A round cone from a to b. flat: how wide it is for its height."""
        s.shapes.append((bone, V(*a), V(*b), ra, rb, flat, s.blend if blend is None else blend))

    def chain(s, bones, points, radii, flat=1.0, blend=None):
        for k in range(len(points) - 1):
            s.rod(bones[min(k, len(bones) - 1)], points[k], points[k + 1], radii[k], radii[k + 1], flat, blend)

    def ball(s, bone, at, size, color, rough=0.1):
        """Eyes, horns and what else has its own colour."""
        s.extras.append(('ball', bone, V(*at), size, hexa(color)))

    def eye(s, bone, at, r, iris=None):
        """Set into the skin where the line from the middle of the head comes out."""
        p = V(*at)
        for _ in range(40):
            f = s.field(np.array([p, p + (1e-4, 0, 0), p + (0, 1e-4, 0), p + (0, 0, 1e-4)]))
            g = f[1:] - f[0]
            g /= np.linalg.norm(g)
            p = p - g * (f[0] + 0.30 * r) * 0.7
        s.eyes.append((p, r))
        s.extras.append(('ball', bone, p, r, hexa(iris or '#0a0605')))
        if iris:
            look = g + V(0, 0, 0.7)
            s.extras.append(('ball', bone, p + look / np.linalg.norm(look) * r * 0.62, r * 0.5, hexa('#040302')))

    def field(s, P):
        f = np.full(len(P), 9.0)
        for sh in s.shapes:
            d, k = s.dist(P, sh), sh[6]
            h = np.clip(0.5 + 0.5 * (f - d) / k, 0, 1)
            f = f * (1 - h) + d * h - k * h * (1 - h)
        return f

    def horn(s, bone, points, radii, color):
        s.extras.append(('horn', bone, [V(*p) for p in points], radii, hexa(color)))

    def dist(s, P, shape):
        _, a, b, ra, rb, flat, _ = shape
        k = V(1 / flat, 1, 1)
        p, a, b = P * k, a * k, b * k
        d = b - a
        t = np.clip(((p - a) @ d) / max(d @ d, 1e-9), 0, 1)
        q = np.linalg.norm(p - a - t[:, None] * d, axis=1) - (ra + (rb - ra) * t)
        return q * min(1, flat)

    def skin(s, faces):
        from skimage.measure import marching_cubes
        import fast_simplification
        pts = np.array([p for sh in s.shapes for p in (sh[1], sh[2])])
        r = max(max(sh[3], sh[4]) * max(1, sh[5]) for sh in s.shapes) + 0.05
        lo, hi = pts.min(0) - r, pts.max(0) + r
        n = np.ceil((hi - lo) / s.step).astype(int) + 1
        ax = [lo[i] + np.arange(n[i]) * s.step for i in range(3)]
        G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
        f = np.full(len(G), 9.0)
        for sh in s.shapes:                                          # polynomial smooth union, near each shape only
            reach = max(sh[3], sh[4]) * max(1, sh[5]) + 3 * s.blend + 0.08
            lo_, hi_ = np.minimum(sh[1], sh[2]) - reach, np.maximum(sh[1], sh[2]) + reach
            near = np.all((G > lo_) & (G < hi_), axis=1)
            d, k = s.dist(G[near], sh), sh[6]
            h = np.clip(0.5 + 0.5 * (f[near] - d) / k, 0, 1)
            f[near] = f[near] * (1 - h) + d * h - k * h * (1 - h)
        v, t, _, _ = marching_cubes(f.reshape(n), 0.0, spacing=(s.step,) * 3)
        v, t = (v + lo).astype(np.float32), t[:, ::-1].astype(np.int32)
        out = []
        for want in faces:
            a, b = fast_simplification.simplify(v, t, max(0.0, 1 - want / len(t)))
            n_ = normals(a, b)
            if (n_ * (a - a.mean(0))).sum() < 0:
                b = b[:, ::-1]
            out.append((a.astype(float), b))
        return out

    def weights(s, v):
        names = list(s.bones)
        D = np.full((len(v), len(names)), 9.0)
        for sh in s.shapes:
            i = names.index(sh[0])
            D[:, i] = np.minimum(D[:, i], s.dist(v, sh))
        w = np.exp(-(D - D.min(1, keepdims=True)) / (s.blend * 0.42))
        top = np.argsort(-w, axis=1)[:, :4]
        w = np.take_along_axis(w, top, 1)
        return top, w / w.sum(1, keepdims=True)


def normals(v, t):
    n = np.zeros_like(v)
    f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    for k in range(3):
        np.add.at(n, t[:, k], f)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def sphere(at, r, n=7, m=10):
    V_ = [at + r * np.array((np.sin(a) * np.cos(b), np.cos(a), np.sin(a) * np.sin(b))) for a in np.linspace(0, np.pi, n) for b in np.linspace(0, 2 * np.pi, m, endpoint=False)]
    F = [q for i in range(n - 1) for j in range(m) for q in ((i * m + j, i * m + (j + 1) % m, (i + 1) * m + j), (i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j))]
    return np.array(V_), np.array(F)


def tube(P, R, m=7):
    V_, F = [], []
    for k, p in enumerate(P):
        d = P[min(k + 1, len(P) - 1)] - P[max(k - 1, 0)]
        d = d / np.linalg.norm(d)
        u = np.cross(d, (0.3, 0.2, 0.93))
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        V_ += [p + R[k] * (u * np.cos(a) + w * np.sin(a)) for a in np.linspace(0, 2 * np.pi, m, endpoint=False)]
    for k in range(len(P) - 1):
        F += [q for j in range(m) for q in ((k * m + j, (k + 1) * m + j, k * m + (j + 1) % m), (k * m + (j + 1) % m, (k + 1) * m + j, (k + 1) * m + (j + 1) % m))]
    return np.array(V_), np.array(F)


# ------------------------------------------------------------------ bodies
def legs(a, kind, x, top, mid, low, toe, tip, radii, blend=None, body='chest'):
    """A pair of legs: shoulder or hip, elbow or knee, wrist or hock, ball of the foot, end of the toes."""
    for s, e in (('L', 1), ('R', -1)):
        at = lambda p: (e * p[0], p[1], p[2])
        P = [at((x * k, *p)) for k, p in zip((1, 1.04, 1.0, 1.0, 1.0), (top, mid, low, toe, tip))]
        n = [f'{kind}{s}{q}' for q in 'ULF']
        a.bone(n[0], body, P[0]); a.bone(n[1], n[0], P[1]); a.bone(n[2], n[1], P[2])
        a.rod(n[0], P[0], P[1], radii[0], radii[1], 0.8, blend)
        a.rod(n[1], P[1], P[2], radii[1], radii[2], 0.9, a.blend * 0.5)
        a.rod(n[2], P[2], P[3], radii[2], radii[3], 1, a.blend * 0.4)
        a.rod(n[2], P[3], P[4], radii[3], radii[4], 1.15, a.blend * 0.4)


def spine(a, hips, chest, neck, head, nose):
    a.bone('hips', None, hips); a.bone('chest', 'hips', chest); a.bone('neck', 'chest', neck); a.bone('head', 'neck', head)


def cat(name, lion=False):
    a = Animal(name, 0.014, 0.07)
    spine(a, (0, 0.72, -0.30), (0, 0.72, 0.18), (0, 0.80, 0.52), (0, 0.93, 0.74), None)
    a.chain(['hips', 'hips', 'chest', 'chest'], [(0, 0.72, -0.48), (0, 0.69, -0.18), (0, 0.67, 0.12), (0, 0.72, 0.40), (0, 0.78, 0.52)], [0.19, 0.205, 0.215, 0.235, 0.18], 0.78, 0.10)
    a.rod('chest', (0, 0.86, 0.34), (0, 0.84, -0.1), 0.10, 0.08, 0.8)                     # withers
    a.rod('neck', (0, 0.79, 0.50), (0, 0.92, 0.74), 0.165, 0.135, 0.9)
    a.rod('head', (0, 0.95, 0.78), (0, 0.935, 0.86), 0.135, 0.115, 1.0, 0.05)             # skull
    a.rod('head', (0, 0.905, 0.90), (0, 0.885, 1.00), 0.082, 0.066, 1.12, 0.05)           # muzzle
    a.rod('head', (0, 0.845, 0.84), (0, 0.835, 0.97), 0.055, 0.045, 1.1, 0.03)            # chin
    for e in (1, -1):
        a.rod('head', (e * 0.085, 0.885, 0.84), (e * 0.06, 0.875, 0.92), 0.06, 0.05, 1, 0.05)   # cheeks
        a.rod('head', (e * 0.088, 1.045, 0.765), (e * 0.108, 1.095, 0.765), 0.042, 0.026, 1.1, 0.02)   # round ears
        a.eye('head', (e * 0.060, 0.968, 0.945), 0.0185, '#b98a2c' if name != 'white_tiger' else '#6f9ab8')
    a.ball('head', (0, 0.918, 1.058), 0.021, '#b06a5c' if not lion else '#2a1a14')
    legs(a, 'F', 0.135, (0.66, 0.40), (0.43, 0.33), (0.20, 0.39), (0.055, 0.41), (0.045, 0.50), (0.135, 0.085, 0.060, 0.056, 0.050))
    legs(a, 'H', 0.130, (0.66, -0.44), (0.42, -0.34), (0.25, -0.56), (0.055, -0.52), (0.045, -0.42), (0.165, 0.10, 0.052, 0.050, 0.046), body='hips')
    tail(a, [(0, 0.76, -0.64), (0, 0.60, -0.86), (0, 0.42, -1.02), (0, 0.34, -1.24), (0, 0.40, -1.44)], [0.050, 0.038, 0.033, 0.030, 0.026])
    if lion:
        a.rod('tail3', (0, 0.385, -1.40), (0, 0.44, -1.52), 0.048, 0.028)
        g, first = np.random.default_rng(4), len(a.shapes)
        for q in range(120):                                                               # the mane, in locks, as much on one side as on the other
            t, r, e = (q // 2 + g.uniform(0, 1)) / 60, 0.25 + 2.55 * ((q // 2) * 0.618 % 1), 1 if q % 2 else -1
            c = V(0, 0.78, 0.44) * (1 - t) + V(0, 0.95, 0.80) * t
            o = V(e * np.sin(r), np.cos(r), 0)
            k = (0.205 if t < 0.6 else 0.150) * (1 + 0.25 * (np.cos(r) < -0.2))
            a.rod('neck' if t < 0.75 else 'head', c + o * k * 0.80, c + o * k * (1.42 if t < 0.9 else 1.25) + V(0, -0.050, -0.085), 0.050, 0.012, 1, 0.022)
        a.mane = a.shapes[first:]
        a.rod('chest', (0, 0.58, 0.55), (0, 0.50, 0.50), 0.11, 0.04)
    return a


def tail(a, P, R, body='hips', flat=1.0):
    n = len(P) - 1
    for k in range(n):
        if k < 4:
            a.bone(f'tail{k}', body if k == 0 else f'tail{k - 1}', P[k])
        a.rod(f'tail{min(k, 3)}', P[k], P[k + 1], R[k], R[k + 1], flat, a.blend * 0.5)


def hoofed(name, H, kind):
    """Zebra and deer: H is the height of the shoulder."""
    a = Animal(name, 0.0105 * H, 0.055 * H)
    z = kind == 'zebra'
    s = lambda *p: tuple(H * q for q in p)
    thick = 1.0 if z else 0.86
    nk, hd = ((0, 0.98, 0.50), (0, 1.33, 0.80)) if z else ((0, 0.96, 0.46), (0, 1.33, 0.66))
    spine(a, s(0, 0.84, -0.28), s(0, 0.82, 0.16), s(*nk), s(*hd), None)
    a.chain(['hips', 'hips', 'chest', 'chest'], [s(0, 0.85, -0.40), s(0, 0.76, -0.16), s(0, 0.75, 0.10), s(0, 0.80, 0.34)], [H * r * thick for r in (0.19, 0.215, 0.215, 0.195)], 0.82, 0.09 * H)
    a.rod('chest', s(0, 0.92, 0.30), s(0, 0.90, -0.1), 0.08 * H, 0.07 * H, 0.8)
    a.chain(['neck'], [s(0, 0.84, 0.38), s(0, 1.07, 0.56 if z else 0.50), s(hd[0], hd[1] - 0.01, hd[2] - 0.02)], [H * r * thick for r in (0.165, 0.115, 0.085)], 0.66, 0.07 * H)
    n = [(0, hd[1], hd[2]), (0, hd[1] - 0.09, hd[2] + 0.13), (0, hd[1] - 0.22, hd[2] + 0.28 if z else hd[2] + 0.25)]
    a.chain(['head'], [s(*q) for q in n], [H * r for r in ((0.098, 0.083, 0.058) if z else (0.082, 0.062, 0.037))], 0.72, 0.035 * H)
    a.rod('head', s(0, n[0][1] - 0.07, n[0][2] + 0.01), s(0, n[2][1] - 0.01, n[2][2] - 0.05), 0.055 * H, 0.032 * H, 0.7, 0.03 * H)
    for e in (1, -1):
        ear = (0.13, 0.19) if z else (0.17, 0.13)
        a.rod('head', s(e * 0.045, n[0][1] + 0.075, n[0][2] - 0.02), s(e * (0.045 + ear[0] * 0.45), n[0][1] + 0.07 + ear[1], n[0][2] - 0.03), 0.030 * H, 0.016 * H, 1, 0.012 * H)
        a.eye('head', s(e * (0.075 if z else 0.062), n[0][1] - 0.015, n[0][2] + 0.065), 0.0175 * H)
    L = (0.70, 0.30), (0.50, 0.27), (0.265, 0.30), (0.05, 0.30), (0.018, 0.335)
    legs(a, 'F', 0.085 * H, *[(H * p, H * q) for p, q in L], [H * r * (1 if z else 0.86) for r in (0.110, 0.062, 0.040, 0.032, 0.036)])
    L = (0.76, -0.38), (0.53, -0.26), (0.34, -0.45), (0.05, -0.41), (0.018, -0.375)
    legs(a, 'H', 0.085 * H, *[(H * p, H * q) for p, q in L], [H * r * (1 if z else 0.86) for r in (0.150, 0.082, 0.040, 0.032, 0.036)], body='hips')
    if z:
        for q in range(9):                                                                 # an upright mane
            t = q / 8
            c = V(*s(0, 0.99, 0.37)) * (1 - t) + V(*s(0, 1.43, 0.80)) * t + V(0, -0.045 * H * np.sin(np.pi * t), 0.035 * H * np.sin(np.pi * t))
            a.rod('neck' if t < 0.85 else 'head', c, c + V(0, 0.065, -0.042) * H, 0.030 * H, 0.022 * H, 0.45, 0.012 * H)
        tail(a, [s(0, 0.95, -0.58), s(0, 0.78, -0.66), s(0, 0.60, -0.68), s(0, 0.40, -0.68)], [H * r for r in (0.026, 0.018, 0.034, 0.012)])
    else:
        tail(a, [s(0, 0.94, -0.56), s(0, 0.84, -0.64), s(0, 0.74, -0.65)], [H * r for r in (0.035, 0.032, 0.012)])
        for e in (1, -1):                                                                  # antlers with three points
            b = [(0.035, 1.40, 0.64), (0.10, 1.56, 0.57), (0.17, 1.74, 0.56), (0.15, 1.95, 0.64)]
            a.horn('head', [s(e * p[0], *p[1:]) for p in b], [H * r for r in (0.020, 0.017, 0.013, 0.004)], '#6b543c')
            a.horn('head', [s(e * 0.05, 1.45, 0.62), s(e * 0.07, 1.55, 0.74), s(e * 0.08, 1.66, 0.77)], [H * r for r in (0.014, 0.010, 0.003)], '#7a6246')
            a.horn('head', [s(e * 0.17, 1.74, 0.56), s(e * 0.24, 1.84, 0.50), s(e * 0.27, 1.93, 0.50)], [H * r for r in (0.012, 0.008, 0.003)], '#7a6246')
    return a


def capybara():
    a = Animal('capybara', 0.010, 0.05)
    spine(a, (0, 0.34, -0.22), (0, 0.34, 0.12), (0, 0.42, 0.34), (0, 0.50, 0.46), None)
    a.chain(['hips', 'hips', 'chest', 'chest'], [(0, 0.35, -0.34), (0, 0.33, -0.10), (0, 0.34, 0.12), (0, 0.38, 0.30)], [0.175, 0.20, 0.195, 0.155], 0.88, 0.08)
    a.rod('neck', (0, 0.40, 0.28), (0, 0.49, 0.46), 0.145, 0.105, 0.85)
    a.rod('head', (0, 0.50, 0.46), (0, 0.475, 0.66), 0.098, 0.076, 0.78, 0.04)
    a.rod('head', (0, 0.435, 0.50), (0, 0.43, 0.64), 0.060, 0.056, 0.85, 0.03)
    for e in (1, -1):
        a.rod('head', (e * 0.062, 0.585, 0.43), (e * 0.072, 0.615, 0.42), 0.024, 0.016, 1, 0.01)
        a.eye('head', (e * 0.072, 0.545, 0.535), 0.0125)
    legs(a, 'F', 0.095, (0.28, 0.24), (0.19, 0.21), (0.10, 0.24), (0.028, 0.25), (0.022, 0.30), (0.085, 0.052, 0.034, 0.028, 0.024))
    legs(a, 'H', 0.105, (0.29, -0.30), (0.19, -0.22), (0.11, -0.34), (0.026, -0.31), (0.022, -0.24), (0.115, 0.066, 0.034, 0.028, 0.024), body='hips')
    return a


def macaque():
    a = Animal('macaque', 0.0075, 0.035)
    spine(a, (0, 0.34, -0.16), (0, 0.36, 0.06), (0, 0.41, 0.18), (0, 0.48, 0.25), None)
    a.chain(['hips', 'hips', 'chest'], [(0, 0.35, -0.20), (0, 0.34, -0.06), (0, 0.36, 0.08), (0, 0.40, 0.17)], [0.085, 0.085, 0.095, 0.075], 0.85)
    a.rod('neck', (0, 0.40, 0.16), (0, 0.475, 0.24), 0.065, 0.055, 0.9)
    a.rod('head', (0, 0.495, 0.245), (0, 0.490, 0.275), 0.068, 0.060, 0.92, 0.02)
    a.rod('head', (0, 0.455, 0.305), (0, 0.447, 0.335), 0.034, 0.027, 1.05, 0.02)
    for e in (1, -1):
        a.rod('head', (e * 0.064, 0.495, 0.245), (e * 0.083, 0.503, 0.238), 0.019, 0.015, 0.8, 0.008)
        a.eye('head', (e * 0.024, 0.495, 0.331), 0.0088, '#5a3416')
    legs(a, 'F', 0.060, (0.36, 0.12), (0.235, 0.10), (0.095, 0.13), (0.022, 0.135), (0.016, 0.185), (0.046, 0.028, 0.020, 0.018, 0.014))
    legs(a, 'H', 0.060, (0.33, -0.19), (0.20, -0.10), (0.095, -0.215), (0.022, -0.20), (0.016, -0.13), (0.060, 0.035, 0.021, 0.018, 0.014), body='hips')
    tail(a, [(0, 0.39, -0.27), (0, 0.46, -0.37), (0, 0.52, -0.47), (0, 0.50, -0.60), (0, 0.40, -0.72)], [0.021, 0.017, 0.015, 0.013, 0.010])
    return a


def bird(name):
    """Ostrich and peacock: two legs (the H pair) and a long neck."""
    o = name == 'ostrich'
    k = 1.0 if o else 0.34
    a = Animal(name, 0.0125 * k if o else 0.0065, 0.06 * k)
    s = lambda *p: tuple(k * q for q in p)
    if o:
        spine(a, (0, 1.22, -0.08), (0, 1.26, 0.20), (0, 1.36, 0.42), (0, 2.16, 0.62), None)
        a.chain(['hips', 'chest'], [(0, 1.24, -0.36), (0, 1.24, -0.04), (0, 1.27, 0.26)], [0.22, 0.31, 0.21], 0.86, 0.12)
        for q, (x, y, z_) in enumerate(((0.16, 1.22, -0.42), (-0.16, 1.22, -0.42), (0, 1.36, -0.46), (0.1, 1.08, -0.38), (-0.1, 1.08, -0.38))):
            a.rod('hips', (x, y, z_), (x * 1.5, y - 0.12, z_ - 0.26), 0.11, 0.045, 1, 0.05)
        a.bone('neck2', 'neck', (0, 1.74, 0.58))
        a.bones['head'] = ('neck2', V(0, 2.16, 0.62))
        a.chain(['neck', 'neck', 'neck2', 'neck2'], [(0, 1.32, 0.38), (0, 1.48, 0.54), (0, 1.74, 0.58), (0, 1.98, 0.58), (0, 2.16, 0.62)], [0.11, 0.058, 0.044, 0.040, 0.045], 0.95, 0.03)
        a.rod('head', (0, 2.19, 0.63), (0, 2.18, 0.70), 0.064, 0.050, 0.85, 0.02)
        a.rod('head', (0, 2.165, 0.74), (0, 2.150, 0.83), 0.032, 0.020, 1.5, 0.02)
        for e in (1, -1):
            a.ball('head', (e * 0.052, 2.205, 0.672), 0.021, '#0b0705')
        P = (1.10, 0.02), (0.86, 0.12), (0.46, -0.12), (0.05, 0.02), (0.03, 0.16)
        legs(a, 'H', 0.145, *P, (0.155, 0.080, 0.034, 0.034, 0.030), body='hips')
    else:
        spine(a, (0, 0.40, -0.04), (0, 0.42, 0.06), (0, 0.48, 0.14), (0, 0.76, 0.21), None)
        a.chain(['hips', 'chest'], [(0, 0.41, -0.13), (0, 0.405, 0), (0, 0.44, 0.11)], [0.075, 0.105, 0.078], 0.86, 0.04)
        a.bone('neck2', 'neck', (0, 0.62, 0.19))
        a.bones['head'] = ('neck2', V(0, 0.76, 0.21))
        a.chain(['neck', 'neck2', 'neck2'], [(0, 0.46, 0.12), (0, 0.55, 0.18), (0, 0.66, 0.19), (0, 0.76, 0.21)], [0.066, 0.038, 0.026, 0.024], 0.95, 0.02)
        a.rod('head', (0, 0.775, 0.215), (0, 0.770, 0.240), 0.030, 0.022, 0.9, 0.01)
        a.rod('head', (0, 0.764, 0.258), (0, 0.757, 0.288), 0.012, 0.005, 1, 0.008)
        for e in (1, -1):
            a.ball('head', (e * 0.024, 0.782, 0.236), 0.0062, '#050303')
        for q in range(7):                                                                  # a crest of pins
            x = (q - 3) * 0.008
            a.horn('head', [V(x, 0.80, 0.205), V(x * 2.6, 0.855 - abs(x), 0.185 - abs(x))], [0.0016, 0.0016], '#183a5c')
            a.ball('head', (x * 2.6, 0.857 - abs(x), 0.185 - abs(x)), 0.0065, '#1f5f9a')
        # the train: long plumes that lie one over the other
        for i, z_ in enumerate((-0.16, -0.45, -0.80, -1.15)):
            a.bone(f'tail{i}', 'hips' if i == 0 else f'tail{i - 1}', (0, 0.40 - 0.085 * i, z_))
        P, R = [(0, 0.415, -0.12), (0, 0.34, -0.45), (0, 0.235, -0.80), (0, 0.13, -1.15), (0, 0.07, -1.50)], [0.060, 0.050, 0.044, 0.040, 0.018]
        for i in range(4):
            a.rod(f'tail{i}', P[i], P[i + 1], R[i], R[i + 1], (1.5, 2.6, 3.6, 4.2)[i], 0.025)
        P = (0.36, 0.0), (0.27, 0.03), (0.15, -0.035), (0.016, 0.0), (0.010, 0.065)
        legs(a, 'H', 0.048, *P, (0.052, 0.026, 0.012, 0.010, 0.007), body='hips')
    return a


def crocodile():
    a = Animal('crocodile', 0.014, 0.05)
    spine(a, (0, 0.23, -0.45), (0, 0.24, 0.15), (0, 0.24, 0.62), (0, 0.24, 0.84), None)
    a.chain(['hips', 'hips', 'chest', 'chest'], [(0, 0.22, -0.62), (0, 0.22, -0.20), (0, 0.22, 0.20), (0, 0.23, 0.56)], [0.125, 0.165, 0.165, 0.115], 1.45, 0.07)
    a.rod('neck', (0, 0.23, 0.55), (0, 0.235, 0.84), 0.115, 0.100, 1.35)
    a.rod('head', (0, 0.245, 0.84), (0, 0.235, 1.02), 0.090, 0.060, 1.45, 0.03)
    a.rod('head', (0, 0.222, 1.02), (0, 0.205, 1.42), 0.050, 0.034, 1.7, 0.03)
    a.rod('head', (0, 0.222, 1.38), (0, 0.222, 1.43), 0.040, 0.036, 1.3, 0.02)
    a.bone('jaw', 'head', (0, 0.19, 0.86))
    a.rod('jaw', (0, 0.175, 0.88), (0, 0.155, 1.40), 0.046, 0.022, 1.9, 0.012)
    for e in (1, -1):
        a.rod('head', (e * 0.058, 0.305, 0.93), (e * 0.054, 0.303, 1.00), 0.034, 0.026, 1, 0.015)
        a.ball('head', (e * 0.082, 0.312, 0.972), 0.014, '#a89a3a')
        a.ball('head', (e * 0.0925, 0.3125, 0.9745), 0.0065, '#050402')
        for q in range(11):
            z_ = 1.06 + q * 0.033
            w = 0.085 * (1 - 0.28 * q / 10)
            a.horn('head', [V(e * w, 0.202, z_), V(e * w * 1.03, 0.160 - 0.008 * (q % 3), z_)], [0.0085, 0.001], '#d8cfae')
        for z_ in np.arange(-0.60, 0.60, 0.085):                                            # shields down the back
            for x in (0.045, 0.115):
                y = 0.22 + 0.165 * (1 - 0.35 * abs(z_ / 0.62) ** 2) * np.sqrt(max(0, 1 - (x / 0.24) ** 2))
                a.rod('hips' if z_ < -0.12 else 'chest', (e * x, y - 0.006, z_ + 0.02), (e * x, y + 0.016, z_ - 0.02), 0.014, 0.007, 1, 0.008)
    for q in range(15):                                                                     # the comb of the tail
        t = q / 14
        z_ = -0.72 - 1.42 * t
        for e in ((1, -1) if t < 0.45 else (0,)):
            a.rod(f'tail{min(3, int(t * 4))}', (e * 0.05 * (1 - t), 0.30 - 0.115 * t, z_), (e * 0.055 * (1 - t), 0.355 - 0.10 * t, z_ - 0.035), 0.020, 0.007, 0.6, 0.012)
    tail(a, [(0, 0.22, -0.66), (0, 0.205, -1.05), (0, 0.17, -1.45), (0, 0.13, -1.85), (0, 0.10, -2.24)], [0.125, 0.105, 0.078, 0.050, 0.016], flat=0.9)
    for kind, z_, body in (('F', 0.42, 'chest'), ('H', -0.48, 'hips')):                     # sprawling legs
        for s_, e in (('L', 1), ('R', -1)):
            P = [(e * 0.17, 0.19, z_), (e * 0.34, 0.17, z_ - 0.05), (e * 0.40, 0.055, z_ + 0.07), (e * 0.45, 0.022, z_ + 0.17)]
            n = [f'{kind}{s_}{q}' for q in 'ULF']
            a.bone(n[0], body, P[0]); a.bone(n[1], n[0], P[1]); a.bone(n[2], n[1], P[2])
            r = (0.075, 0.054, 0.036, 0.016) if kind == 'F' else (0.095, 0.064, 0.040, 0.018)
            for q in range(3):
                a.rod(n[q], P[q], P[q + 1], r[q], r[q + 1], 1, 0.03)
            for t in (-0.07, 0.07):
                a.rod(n[2], P[2], (P[3][0] + t * 0.8, 0.018, P[3][2] - abs(t) * 0.3), 0.022, 0.011, 1, 0.012)
    return a


def elephant():
    a = Animal('elephant', 0.030, 0.14)
    spine(a, (0, 1.55, -0.6), (0, 1.6, 0.3), (0, 1.85, 0.95), (0, 2.05, 1.3), None)
    a.chain(['hips', 'hips', 'chest', 'chest'], [(0, 1.62, -0.85), (0, 1.60, -0.35), (0, 1.58, 0.25), (0, 1.70, 0.80)], [0.56, 0.70, 0.70, 0.56], 0.84, 0.25)
    a.rod('neck', (0, 1.78, 0.8), (0, 2.05, 1.25), 0.50, 0.42, 0.85)
    a.rod('head', (0, 2.20, 1.32), (0, 1.95, 1.50), 0.40, 0.33, 0.9, 0.12)
    for e in (1, -1):
        a.rod('head', (e * 0.17, 2.48, 1.28), (e * 0.13, 2.38, 1.42), 0.17, 0.15, 1, 0.12)
        a.chain(['head'], [(e * 0.40, 2.25, 1.15), (e * 0.66, 2.10, 0.98), (e * 0.72, 1.72, 0.96), (e * 0.55, 1.42, 1.06)], [0.10, 0.16, 0.13, 0.05], 0.42, 0.10)
        a.rod('head', (e * 0.48, 2.05, 1.06), (e * 0.52, 1.70, 1.04), 0.14, 0.12, 0.4, 0.14)
        a.ball('head', (e * 0.315, 2.07, 1.60), 0.035, '#0c0906')
        a.horn('head', [V(e * 0.19, 1.70, 1.66), V(e * 0.22, 1.48, 1.86), V(e * 0.20, 1.42, 2.08), V(e * 0.15, 1.50, 2.28)], [0.062, 0.055, 0.042, 0.010], '#d8cfb4')
    a.chain(['head'], [(0, 1.95, 1.58), (0, 1.60, 1.82), (0, 1.20, 1.92), (0, 0.85, 1.98), (0, 0.72, 2.18), (0, 0.84, 2.36)], [0.25, 0.175, 0.135, 0.108, 0.090, 0.075], 1, 0.08)
    a.rod('head', (0, 1.62, 1.52), (0, 1.50, 1.68), 0.16, 0.09, 0.8, 0.1)
    legs(a, 'F', 0.33, (1.45, 0.62), (0.95, 0.60), (0.48, 0.64), (0.14, 0.64), (0.12, 0.70), (0.34, 0.235, 0.19, 0.20, 0.17))
    legs(a, 'H', 0.33, (1.45, -0.82), (0.95, -0.72), (0.48, -0.86), (0.14, -0.84), (0.12, -0.78), (0.40, 0.255, 0.185, 0.20, 0.17), body='hips')
    tail(a, [(0, 1.85, -1.38), (0, 1.45, -1.52), (0, 1.05, -1.52), (0, 0.78, -1.52)], [0.07, 0.045, 0.035, 0.05])
    return a


# ------------------------------------------------------------------ colours
def noise(p, k):
    q = p * k
    return (np.sin(q[:, 0] * 1.7 + q[:, 1] * 2.3) + np.sin(q[:, 1] * 3.1 - q[:, 2] * 1.9 + 1.3) + np.sin(q[:, 2] * 2.7 + q[:, 0] * 3.3 + 2.1)) / 6 + 0.5


def paint(a, v, n):
    """The ground colour of the coat; markings come in the game."""
    c = coat(a, v, n)
    for p, r in a.eyes:                                             # dark lids
        d = np.linalg.norm(v - p, axis=1)[:, None]
        c = c * (1 - 0.8 * np.clip((r * 2.1 - d) / (r * 0.8), 0, 1))
    grey = c.mean(1, keepdims=True)
    return (c * 0.84 + grey * 0.16) * {'tiger': 0.66, 'white_tiger': 0.62, 'lion': 0.62, 'zebra': 0.62, 'deer': 1.25, 'capybara': 0.95, 'macaque': 1.05, 'crocodile': 0.95}.get(a.name, 0.75)


def coat(a, v, n):
    bone = np.array(list(a.bones))[a.weights(v)[0][:, 0]]
    low, t = np.clip(0.5 - n[:, 1] * 0.9, 0, 1)[:, None], noise(v, 6 if a.name != 'elephant' else 2)[:, None]
    mix = lambda x, y, k: x * (1 - k) + y * k
    on = lambda *names: np.array([any(b.startswith(q) for q in names) for b in bone])[:, None]
    hi, name = v[:, 1:2], a.name
    if name in ('tiger', 'white_tiger'):
        top, under = (hexa('#b8621e'), hexa('#e8dcc4')) if name == 'tiger' else (hexa('#d8d2c4'), hexa('#f0ece4'))
        belly = np.clip((low - 0.62) * 4, 0, 1) * ~on('FL', 'FR', 'HL', 'HR')
        face = on('head') * np.clip((v[:, 2:3] - 0.90) * 9, 0, 1) * np.clip((0.95 - hi) * 14, 0, 1)
        c = mix(mix(top, under, np.clip(belly + face, 0, 1)), under, 0.12 * t)
        return mix(c, hexa('#1a100c'), on('head') * (v[:, 2:3] > 0.93) * np.clip(1 - np.abs(hi - 0.863) / 0.007, 0, 1))
    if name == 'lion':
        c = mix(hexa('#b98a50'), hexa('#d9bd8c'), np.clip((low - 0.6) * 3, 0, 1))
        lock = np.min([a.dist(v, q) for q in a.mane], axis=0)
        skin = np.min([a.dist(v, q) for q in a.shapes if not any(q is m for m in a.mane)], axis=0)
        mane = np.clip((skin - lock)[:, None] * 60 + 0.6, 0, 1)
        c = mix(c, hexa('#1a100c'), on('head') * (v[:, 2:3] > 0.93) * np.clip(1 - np.abs(hi - 0.863) / 0.007, 0, 1))
        tuft = (v[:, 2:3] < -1.38)
        return mix(c, mix(hexa('#5a3418'), hexa('#8c5a28'), t), np.clip(mane + tuft, 0, 1))
    if name == 'zebra':
        c = np.tile(hexa('#e2dccd'), (len(v), 1))
        nose = on('head') * np.clip((v[:, 2:3] - 1.25) * 12, 0, 1)
        hoof = hi < 0.055
        return mix(c, hexa('#1c1815'), np.clip(nose + hoof, 0, 1))
    if name == 'deer':
        c = mix(hexa('#5f4127'), hexa('#8f7050'), np.clip((low - 0.55) * 3, 0, 1))
        return mix(c, hexa('#1a130e'), (hi < 0.03) | (on('head') & (v[:, 2:3] > 0.62)))
    if name == 'capybara':
        return mix(mix(hexa('#7a5632'), hexa('#9c7a50'), t), hexa('#3a2818'), np.clip(on('head') * (v[:, 2:3] - 0.62) * 12, 0, 1) + (hi < 0.05) * 0.7)
    if name == 'macaque':
        c = mix(hexa('#6e5a42'), hexa('#a8987c'), np.clip((low - 0.5) * 3, 0, 1))
        face = on('head') * np.clip((v[:, 2:3] - 0.292) * 60, 0, 1)
        return mix(mix(c, hexa('#b08a72'), face), hexa('#3c2c22'), (hi < 0.03) * 0.8)
    if name == 'ostrich':
        skin, black, white = hexa('#a98b7a'), hexa('#12100e'), hexa('#e4ddd0')
        body = ~(on('neck', 'head', 'HL', 'HR')) | ((hi > 1.02) & (hi < 1.42))
        plume = body * np.clip((-v[:, 2:3] - 0.50) * 12, 0, 1)
        return mix(mix(skin, mix(black, hexa('#2c2824'), t), body), white, plume)
    if name == 'peacock':
        blue, green, brown = hexa('#0c3f9c'), hexa('#1c6a3c'), hexa('#6a5638')
        leg = on('HL', 'HR') & (hi < 0.26)
        c = mix(blue, mix(green, hexa('#7a7a2c'), t * 0.6), on('tail') * 1.0)
        wing = on('hips') * np.clip((np.abs(v[:, 0:1]) - 0.05) * 40, 0, 1)
        return mix(mix(c, mix(brown, hexa('#8a7654'), t), wing), hexa('#6e6258'), leg)
    if name == 'crocodile':
        return mix(mix(hexa('#4a4a30'), hexa('#6e6a46'), t), hexa('#b0a67c'), np.clip((low - 0.72) * 5, 0, 1))
    return mix(hexa('#6b6660'), hexa('#857d74'), t)


BODIES = [(lambda: cat('tiger'), 7200), (lambda: cat('white_tiger'), 0), (lambda: cat('lion', True), 8200), (lambda: hoofed('zebra', 1.26, 'zebra'), 7000), (lambda: hoofed('deer', 0.74, 'deer'), 6200),
          (capybara, 4800), (macaque, 6000), (lambda: bird('ostrich'), 6400), (lambda: bird('peacock'), 6000), (crocodile, 9000), (elephant, 9000)]


def whole(a, v, t, far):
    """The skin with the eyes and horns on it: places, normals, colours, joints, weights, faces."""
    n = normals(v, t)
    j, w = a.weights(v)
    # Hollows are darker: how far the skin stands out from its own smoothed self.
    n[np.linalg.norm(n, axis=1) < 0.5] = (0, 1, 0)
    P, N, C, J, W, F = [v], [n], [paint(a, v, n)], [j], [w], [t]
    size, names = len(v), list(a.bones)
    for kind, bone, at, r, c in a.extras:
        if far and (kind == 'horn' and a.name in ('crocodile', 'peacock')):
            continue
        q, f = sphere(at, r, *((7, 10) if not far else (4, 5))) if kind == 'ball' else tube(at, r, 7 if not far else 4)
        m = q - at if kind == 'ball' else normals(q, f)
        m = m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
        if kind == 'ball' and np.einsum('ij,ij->i', normals(q, f), m).sum() < 0:
            f = f[:, ::-1]
        P.append(q); N.append(m); C.append(np.tile(c, (len(q), 1)))
        J.append(np.tile((names.index(bone), 0, 0, 0), (len(q), 1))); W.append(np.tile((1.0, 0, 0, 0), (len(q), 1)))
        F.append(f + size)
        size += len(q)
    return [np.concatenate(x) for x in (P, N, C, J, W, F)]


def write(path, animals):
    nodes, meshes, skins, access, views, blob = [], [], [], [], [], bytearray()

    def put(data, kind, comp, norm=False, target=None):
        while len(blob) % 4:
            blob.append(0)
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=data.nbytes, **(dict(target=target) if target else {})))
        blob.extend(data.tobytes())
        e = dict(bufferView=len(views) - 1, componentType=comp, count=len(data) if kind != 'SCALAR' else data.size, type=kind)
        if norm:
            e['normalized'] = True
        if kind == 'VEC3' and comp == 5126:
            e.update(min=data.min(0).tolist(), max=data.max(0).tolist())
        access.append(e)
        return len(access) - 1

    top = []
    for a, levels in animals:
        names = list(a.bones)
        first = len(nodes)
        for n in names:
            parent, at = a.bones[n]
            nodes.append(dict(name=f'{a.name}_{n}', translation=[round(float(q), 5) for q in (at - (a.bones[parent][1] if parent else 0))]))
        for i, n in enumerate(names):
            kids = [first + k for k, q in enumerate(names) if a.bones[q][0] == n]
            if kids:
                nodes[first + i]['children'] = kids
        inv = np.tile(np.eye(4, dtype=np.float32), (len(names), 1, 1))
        for i, n in enumerate(names):
            inv[i, 3, :3] = -a.bones[n][1]
        skins.append(dict(joints=list(range(first, first + len(names))), skeleton=first, inverseBindMatrices=put(inv.reshape(-1, 16), 'MAT4', 5126)))
        group = [first]
        for k, (P, N, C, J, W, F) in enumerate(levels):
            c = (np.clip(np.concatenate([C, np.ones((len(C), 1))], 1), 0, 1) * 65535).round().astype(np.uint16)
            w8 = (W * 255).round().astype(int)
            w8[:, 0] += 255 - w8.sum(1)
            meshes.append(dict(name=f'{a.name}_{k}', primitives=[dict(material=0, indices=put(F.astype(np.uint16).reshape(-1), 'SCALAR', 5123, target=34963), attributes=dict(
                POSITION=put(P.astype(np.float32), 'VEC3', 5126, target=34962), NORMAL=put(N.astype(np.float32), 'VEC3', 5126, target=34962),
                COLOR_0=put(c, 'VEC4', 5123, True, 34962), JOINTS_0=put(J.astype(np.uint8), 'VEC4', 5121, target=34962), WEIGHTS_0=put(w8.astype(np.uint8), 'VEC4', 5121, True, 34962)))]))
            nodes.append(dict(name=f'{a.name}_{k}', mesh=len(meshes) - 1, skin=len(skins) - 1))
            group.append(len(nodes) - 1)
        nodes.append(dict(name=a.name, children=group))
        top.append(len(nodes) - 1)
    doc = dict(asset=dict(version='2.0', generator='sabit_animals'), scene=0, scenes=[dict(nodes=top)], nodes=nodes, meshes=meshes, skins=skins, accessors=access, bufferViews=views,
               materials=[dict(name='coat', pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=0.8))], buffers=[dict(byteLength=len(blob))])
    text = json.dumps(doc, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    blob.extend(b'\0' * (-len(blob) % 4))
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(blob)) + struct.pack('<I4s', len(text), b'JSON') + text + struct.pack('<I4s', len(blob), b'BIN\0') + blob)


def main(out, statue=None):
    done, last = [], None
    for make, faces in BODIES:
        a = make()
        skins = last if faces == 0 else a.skin((faces, faces // 5) if a.name != 'elephant' else (5600, 1800, 400))
        last = skins
        if a.name == 'elephant':
            if statue:
                np.savez_compressed(statue, **{f'{k}{i}': x for i, s in enumerate(skins) for k, x in zip('PNF', [whole(a, *s, i > 0)[q] for q in (0, 1, 5)])})
            continue
        done.append((a, [whole(a, v, t, k > 0) for k, (v, t) in enumerate(skins)]))
        print(a.name, [len(x[1][k][5]) for x in done[-1:] for k in (0, 1)], 'size', (skins[0][0].max(0) - skins[0][0].min(0)).round(2).tolist(), flush=True)
    write(out, done)


if __name__ == '__main__':
    main(*sys.argv[1:])
