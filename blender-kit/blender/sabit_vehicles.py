"""SABIT vehicles with real bodywork: curved shells with doors, windows, lamps and wheel arches cut into them.

    import sabit_vehicles as sv
    sv.light_truck(m); sv.canvas_truck(m); sv.van(m); sv.barge(m); sv.bus(m); sv.gas_trailer(m)          # m: the Model of any location

Every vehicle stands on y = 0 with its nose at +z. No real makes or badges. A Shell is the outline of a body seen from above, a rounded
rectangle that changes with height; places on it are (c, v): metres along the outline from the middle of the nose, and height.
"""
import math

import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

METAL, DARK, RUBBER, CLOTH, GLOW, GLOW_RED, PAINT = 'metal', 'dark', 'rubber', 'cloth', 'glow', 'glow_red', 'paint'
LACQUER, CHROME, GLASS = 'car_paint', 'chrome', 'car_glass'
SURFACES = {LACQUER: (0.30, 0.0, 1.0), CHROME: (0.14, 1.0, 0.0), GLASS: (0.05, 0.0, 0.0)}          # roughness, metal, clear coat
I3 = np.eye(3)
BLACK, STEEL, SILVER = (0.018, 0.018, 0.02), (0.16, 0.165, 0.17), (0.62, 0.63, 0.65)
MUD = np.array([0.105, 0.082, 0.060])

INNER = True                                              # the dark inside of a body; off for wrecks, which show their frame


def lin(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def surface(b, name):
    """Sets a Principled shader up as one of SURFACES. True if it is one."""
    if name not in SURFACES:
        return False
    rough, metal, coat = SURFACES[name]
    b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value = rough, metal
    if 'Coat Weight' in b.inputs:
        b.inputs['Coat Weight'].default_value, b.inputs['Coat Roughness'].default_value = coat, 0.06
    return True


def noise(p, f):
    """Soft unevenness from 0 to 1."""
    q = np.asarray(p) * f
    return 0.5 + 0.25 * np.sin(q[..., 0] * 1.7 + 2.1 * np.sin(q[..., 2] * 0.9) + q[..., 1]) + 0.25 * np.sin(q[..., 2] * 2.3 + 1.7 * np.sin(q[..., 1] * 1.9 + q[..., 0] * 1.1))


def dusty(colour, top=0.95, most=0.75):
    """Paint with road dirt thrown up from below."""
    colour = np.asarray(colour, float)

    def f(p):
        p = np.asarray(p, float)
        k = np.clip((top - p[..., 1]) / (top - 0.25), 0, 1) ** 1.6 * most * (0.55 + 0.45 * noise(p, 5.0))
        return colour * (1 - k[..., None]) * (0.94 + 0.06 * noise(p, 2.2))[..., None] + MUD * k[..., None]
    return f


# ------------------------------------------------------------------ outlines
def rounded(poly, r):
    """A polygon with its corners rounded. r: one radius, or one per corner."""
    n, out = len(poly), []
    rr = r if hasattr(r, '__len__') else [r] * n
    for i in range(n):
        p, a, b = (np.array(poly[j % n], float) for j in (i, i - 1, i + 1))
        u, w = a - p, b - p
        lu, lw = np.linalg.norm(u), np.linalg.norm(w)
        k = min(rr[i], lu * 0.48, lw * 0.48)
        if k < 1e-4:
            out.append(tuple(p))
            continue
        s, e = p + u / lu * k, p + w / lw * k
        for t in np.linspace(0, 1, 4):
            out.append(tuple((1 - t) ** 2 * s + 2 * t * (1 - t) * p + t * t * e))
    return out


def grown(poly, d):
    """The polygon moved outwards by d metres."""
    P = np.array(poly, float)
    if np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]) < 0:
        P = P[::-1]
    e1, e2 = P - np.roll(P, 1, 0), np.roll(P, -1, 0) - P
    n1, n2 = (np.stack([e[:, 1], -e[:, 0]], 1) / np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9) for e in (e1, e2))
    n = n1 + n2
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    return [tuple(q) for q in P + n * (d / np.maximum((n * n1).sum(1, keepdims=True), 0.4))]


def inside(P, poly):
    x, y = np.asarray(P, float).T
    A = np.array(poly, float)
    B = np.roll(A, -1, 0)
    hit = np.zeros(len(x), bool)
    for (ax, ay), (bx, by) in zip(A, B):
        if ay != by:
            hit ^= ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
    return hit


def arc(z, y, r, a0=-8, a1=188, n=15):
    """A wheel arch as seen from the side, closed far below."""
    p = [(z + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))) for a in np.linspace(a0, a1, n)]
    return p + [(p[-1][0], -1.0), (p[0][0], -1.0)]


class Shell:
    """hw: half the width; zf, zr: nose and tail. front, side, rear: how far the wall leans in, as (height, metres) from bottom to eaves.
    roll: size of the rounded roof edge. nose, tail: (how far across, how far along) the corners are rounded."""

    def __init__(self, hw, zf, zr, front, side, rear, roll=0.12, crown=0.05, nose=(0.5, 0.16), tail=(0.12, 0.12)):
        self.hw, self.zf, self.zr, self.nose, self.tail, self.crown = hw, zf, zr, nose, tail, crown
        self.y0, self.y1 = front[0][0], front[-1][0]
        self.curves = [self._curve(q) for q in (front, side, rear)]
        self.roll = roll
        self.top = self.y1 + roll * math.pi / 2
        self.arcs = [self._arc(*q) for q in (nose, tail)]
        # where the flats and corners begin along the outline: the same at every height, so a mesh line stays on its corner
        self.marks = np.cumsum([hw - nose[0], self.arcs[0][2], (zf - nose[1]) - (zr + tail[1]), self.arcs[1][2], hw - tail[0]])
        self.seam = float(self.marks[-1])

    @staticmethod
    def _curve(pts):
        """Smooth, without overshoot."""
        x, y = np.array(pts, float).T
        d = np.diff(y) / np.diff(x)
        m = np.concatenate([[d[0]], np.where(d[:-1] * d[1:] > 0, 2 * d[:-1] * d[1:] / np.where(d[:-1] + d[1:] == 0, 1, d[:-1] + d[1:]), 0), [d[-1]]])

        def f(q):
            q = np.asarray(q, float)
            i = np.clip(np.searchsorted(x, q) - 1, 0, len(x) - 2)
            h = x[i + 1] - x[i]
            t = np.clip((q - x[i]) / h, 0, 1)
            return (2 * t ** 3 - 3 * t ** 2 + 1) * y[i] + (t ** 3 - 2 * t ** 2 + t) * h * m[i] + (3 * t ** 2 - 2 * t ** 3) * y[i + 1] + (t ** 3 - t ** 2) * h * m[i + 1]
        f.end = float(m[-1])
        return f

    @staticmethod
    def _arc(rx, rz):
        a = np.linspace(0, math.pi / 2, 65)
        s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(rx * np.sin(a)), np.diff(rz * np.cos(a))))])
        return a, s, s[-1]

    def section(self, v):
        """Half width, nose, tail and height there."""
        v = np.asarray(v, float)
        t = np.clip((v - self.y1) / self.roll, 0, math.pi / 2)
        y = np.where(v > self.y1, self.y1 + self.roll * np.sin(t), v)
        lean = self.roll * (1 - np.cos(t))
        f, s, r = (c(np.minimum(v, self.y1)) + lean * (1 + 0.0 * c.end) + (y - np.minimum(v, self.y1)) * c.end for c in self.curves)
        return self.hw - s, self.zf - f, self.zr + r, y

    def at(self, c, v):
        c, v = np.broadcast_arrays(np.asarray(c, float), np.asarray(v, float))
        W, F, B, y = self.section(v)
        (rx, rz), (qx, qz) = self.nose, self.tail
        (a1, s1, L1), (a2, s2, L2) = self.arcs
        sign, k = np.where(c < 0, -1.0, 1.0), np.abs(c)
        e1, e2, e3, e4, e5 = self.marks
        over = k > e5
        k = np.where(over, 2 * e5 - k, k)
        t1, t2 = np.interp(k - e1, s1, a1), np.interp(k - e3, s2, a2)
        flat = np.maximum(W - rx, 0.12 * W)                                                 # a narrow roof gets a tighter corner, not a fold
        rx = W - flat
        back, zc, zb = W - qx, F - rz, B + qz
        where = [k <= e1, k <= e2, k <= e3, k <= e4]
        x = np.select(where, [k / e1 * flat, flat + rx * np.sin(t1), W, back + qx * np.cos(t2)], (e5 - k) / (e5 - e4) * back)
        z = np.select(where, [F, zc + rz * np.cos(t1), zc + (zb - zc) * (k - e2) / (e3 - e2), zb - qz * np.sin(t2)], B)
        return np.stack([x * sign * np.where(over, -1, 1), y, z], -1)

    def normal(self, c, v, h=0.004):
        n = np.cross(self.at(np.add(c, h), v) - self.at(np.subtract(c, h), v), self.at(c, np.add(v, h)) - self.at(c, np.subtract(v, h)))
        n = n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)
        return n

    # places on the outline, from ordinary views
    def side(self, z, v, s=1):
        W, F, B, _ = self.section(v)
        (rx, rz), (qx, qz) = self.nose, self.tail
        (a1, s1, _), (a2, s2, _) = self.arcs
        e1, e2, e3, e4, e5 = self.marks
        zc, zb = F - rz, B + qz
        if z > zc:
            c = e1 + np.interp(math.acos(min(1, (z - zc) / rz)), a1, s1)
        elif z < zb:
            c = e3 + np.interp(math.asin(min(1, (zb - z) / qz)), a2, s2)
        else:
            c = e2 + (e3 - e2) * (zc - z) / (zc - zb)
        return float(c) * s, v

    def front(self, x, v):
        W, k, e1 = float(self.section(v)[0]), abs(x), self.marks[0]
        flat = max(W - self.nose[0], 0.12 * W)
        c = k / flat * e1 if k <= flat else e1 + np.interp(math.asin(min(1, (k - flat) / (W - flat))), self.arcs[0][0], self.arcs[0][1])
        return float(math.copysign(c, x)), v

    def rear(self, x, v):
        """x runs through zero without a jump: the outline goes on past the seam in the middle of the tail."""
        back, k = float(self.section(v)[0]) - self.tail[0], abs(x)
        e3, e4, e5 = self.marks[2:]
        d = k / back * (e5 - e4) if k <= back else (e5 - e3) - np.interp(math.acos(min(1, (k - back) / self.tail[0])), self.arcs[1][0], self.arcs[1][1])
        return float(e5 - math.copysign(d, x)), v

    def shape(self, view, pts, r=0.0, s=None, step=0.12):
        """An outline drawn in an ordinary view, 'side', 'front' or 'rear', with rounded corners. Its straight edges stay straight on the body."""
        f = getattr(self, view)
        pts, out = rounded(pts, r), []
        for i, a in enumerate(pts):
            b = pts[(i + 1) % len(pts)]
            n = max(1, math.ceil(math.dist(a, b) / step))
            for k in range(n):
                q = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                out.append(f(*q, s) if s else f(*q))
        return out

    def half(self, s, v0=None, v1=None):
        """One half of the body from nose to tail."""
        a, b = self.y0 if v0 is None else v0, self.top - 1e-3 if v1 is None else v1
        return [(0, a), (self.seam * s, a), (self.seam * s, b), (0, b)]

    def other(self, poly, s):
        """An outline round the middle of the tail, as half s sees it."""
        return [(a if s > 0 else a - 2 * self.seam, b) for a, b in poly]

    def _split(self, a, b, turn, depth=0):
        """Points from a up to b, close enough together to follow the curve."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        n = self.normal(*np.stack([a, (a + b) / 2, b], 1))
        bend = min(n[0] @ n[1], n[1] @ n[2], n[0] @ n[2])
        if depth < 6 and (bend < math.cos(math.radians(turn)) or np.linalg.norm(b - a) > 0.9):
            m = (a + b) / 2
            return self._split(a, m, turn, depth + 1) + self._split(m, b, turn, depth + 1)
        return [tuple(a)]

    def skin(self, m, mat, poly, tint, cut=(), lines=(), out=0.0, skirt=0.016, turn=11.0, gap=0.009, shade=None):
        """One sheet of the body: poly less everything in cut. lines are the shut lines of doors: closed outlines, or open ones as ('open', points)."""
        level = getattr(m, 'level', 0)
        turn *= (1, 1.9, 3.2)[level]
        rings = []
        if level == 0:
            for l in lines:
                rings.append((grown(l, gap / 2), grown(l, -gap / 2)))
        V, E = [], []
        for loop in [poly, *cut, *[q for r in rings for q in r]]:
            pts = [p for i in range(len(loop)) for p in self._split(loop[i], loop[(i + 1) % len(loop)], turn)]
            k = len(V)
            V += pts
            E += [(k + i, k + (i + 1) % len(pts)) for i in range(len(pts))]
        P = np.array(poly)
        lo, hi = P.min(0), P.max(0)
        mid = np.linspace(lo, hi, 5)[1:4]
        steps = [set(), set()]
        for axis in (0, 1):
            for w in mid[:, 1 - axis]:
                a, b = ((lo[0], w), (hi[0], w)) if axis == 0 else ((w, lo[1]), (w, hi[1]))
                steps[axis].update(round(q[axis], 3) for q in self._split(a, b, turn * 1.2))
        # long flat sides still need columns, or their triangles cut the roof's curve short
        for axis, far in ((0, (0.28, 0.6, 1.2)), (1, (0.12, 0.3, 0.8))):
            marks = sorted(steps[axis] | {round(float(hi[axis]), 3)})
            for a, b in zip(marks, marks[1:]):
                steps[axis].update(round(q, 3) for q in np.linspace(a, b, max(2, math.ceil((b - a) / far[level]) + 1))[1:-1])
        thin = [[], []]
        for axis in (0, 1):
            for q in sorted(steps[axis])[1:]:
                if not thin[axis] or q - thin[axis][-1] > (0.045, 0.03)[axis] * (1, 1.8, 3)[level]:
                    thin[axis].append(q)
        if thin[0] and thin[1]:
            G = np.array([(a, b) for a in thin[0] for b in thin[1]])
            ok = inside(G, poly)
            A = np.array(V)
            ok &= np.array([np.min(np.abs(A - g).sum(1)) > 0.02 for g in G])
            V += [tuple(g) for g in G[ok]]
        co, _, tri, *_ = delaunay_2d_cdt([Vector(p) for p in V], E, [], 0, 1e-5)
        co = np.array([tuple(p) for p in co])
        tri = np.array([t for t in tri if len(t) == 3])
        mids = co[tri].mean(1)
        keep = inside(mids, poly)
        for h in cut:
            keep &= ~inside(mids, h)
        for a, b in rings:
            keep &= ~(inside(mids, a) & ~inside(mids, b))
        u, w = co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]]
        area = u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]
        tri = tri[keep & (np.abs(area) > 1e-8)]
        if not len(tri):
            return
        used = np.unique(tri)
        tri = np.searchsorted(used, tri)
        co = co[used]
        at, n = self.at(co[:, 0], co[:, 1]), self.normal(co[:, 0], co[:, 1])
        at = at + n * out
        f = np.cross(at[tri[:, 1]] - at[tri[:, 0]], at[tri[:, 2]] - at[tri[:, 0]])
        flip = (f * n[tri[:, 0]]).sum(1) < 0
        tri[flip] = tri[flip][:, ::-1]
        colour = tint(at) if callable(tint) else np.broadcast_to(np.asarray(tint, float), at.shape)
        m.add(mat, at, [tuple(t) for t in tri], tint=colour, normal=n, uv=co)
        if skirt and level < 2:                                                             # the folded edge that gives the sheet its thickness
            edges = {}
            for t in tri:
                for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                    edges[(a, b)] = 1
            rim = [(a, b) for a, b in edges if (b, a) not in edges]
            ids = {q: i for i, q in enumerate(sorted({q for e in rim for q in e}))}
            I = list(ids)
            k = len(I)
            m.add(shade or mat, np.vstack([at[I], at[I] - n[I] * skirt]), [(ids[b], ids[a], ids[a] + k, ids[b] + k) for a, b in rim], tint=np.vstack([colour[I] * 0.45, colour[I] * 0.12]))

    def ring(self, m, mat, poly, width, tint, out=0.004, turn=11.0):
        """A rubber seal round an opening."""
        self.skin(m, mat, grown(poly, width / 2), tint, cut=[grown(poly, -width / 2)], out=out, skirt=0.008, turn=turn)

    def band(self, m, mat, c0, c1, v, h, tint, out=0.006, skirt=0.012, turn=10.0):
        """A moulding along the body."""
        self.skin(m, mat, [(c0, v - h / 2), (c1, v - h / 2), (c1, v + h / 2), (c0, v + h / 2)], tint, out=out, skirt=skirt, turn=turn)

    def roof(self, m, mat, tint, ribs=0):
        level = getattr(m, 'level', 0)
        full = self.seam
        cs = [q[0] for q in self._split((0, self.top - 1e-3), (full, self.top - 1e-3), (12, 20, 34)[level])] + [full]
        cs = np.array([-q for q in cs[::-1]][:-1] + cs[:-1])
        edge = self.at(cs, np.full(len(cs), self.top - 1e-6))
        zm = (edge[:, 2].max() + edge[:, 2].min()) / 2
        long = (edge[:, 2].max() - edge[:, 2].min()) / 2 - edge[:, 0].max()
        spine = np.stack([edge[:, 0] * 0, edge[:, 1], zm + np.clip(edge[:, 2] - zm, -max(long, 0), max(long, 0))], 1)
        V, N, k = [], [], len(cs)
        S = (1.0, 0.92, 0.7, 0.38, 0.0)
        for s in S:
            p = spine + (edge - spine) * s
            p[:, 1] += self.crown * (1 - s * s)
            d = (edge - spine) * 2 * s * self.crown / np.maximum(((edge - spine) ** 2).sum(1, keepdims=True), 1e-6)
            n = d + (0, 1, 0)
            V.append(p)
            N.append(n / np.linalg.norm(n, axis=1, keepdims=True))
        F = [(j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k, (j + 1) * k + i) for j in range(len(S) - 1) for i in range(k)]
        V, N = np.vstack(V), np.vstack(N)
        if sum(np.cross(V[q[1]] - V[q[0]], V[q[2]] - V[q[0]])[1] for q in F) < 0:            # all of them: one alone can be folded
            F = [f[::-1] for f in F]
        m.add(mat, V, F, tint=tint(V) if callable(tint) else tint, normal=N, uv=V[:, [0, 2]])

    def arch(self, m, z, y, r, s, tint, flare=0.05, deep=0.36, lip=0.012, mat=RUBBER):
        """The lining of a wheel arch and the lip round it."""
        a = np.radians(np.linspace(-8, 188, 13))
        zy = np.stack([z + r * np.cos(a), y + r * np.sin(a)], 1)
        P = np.array([self.at(*self.side(p, max(q, self.y0 + 0.01), s)) for p, q in zy])
        P[:, 1] = np.maximum(zy[:, 1], self.y0 - 0.05)
        far = P * 1.0
        far[:, 0] = s * (self.hw - deep)
        n = len(P)
        f = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
        m.add(RUBBER, np.vstack([P, far]), f if s < 0 else [q[::-1] for q in f], tint=(0.02, 0.019, 0.018), smooth=True)
        mid = np.array([[s * (self.hw - deep), y, z]])
        g = [(i, i + 1, n) for i in range(n - 1)]
        m.add(RUBBER, np.vstack([far, mid]), g if s > 0 else [q[::-1] for q in g], tint=(0.012, 0.012, 0.012))
        m.add(RUBBER, np.vstack([far, mid]), g if s < 0 else [q[::-1] for q in g], tint=(0.012, 0.012, 0.012))
        if flare:
            outer = [self.side(z + (r + flare) * math.cos(q), max(self.y0 + 0.005, y + (r + flare) * math.sin(q)), s) for q in a]
            inner = [self.side(z + (r - 0.004) * math.cos(q), max(self.y0 + 0.005, y + (r - 0.004) * math.sin(q)), s) for q in a]
            self.skin(m, mat, outer + inner[::-1], tint, out=lip, skirt=lip + 0.012, turn=14)


# ------------------------------------------------------------------ parts every vehicle has
def _lie(s):
    """Turns a lathe's axis to point out of side s."""
    return np.array([[0, s, 0], [-s, 0, 0], [0, 0, 1.0]])


def _facing(n):
    """Turns a lathe's axis along n."""
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.cross(n, (0, 1, 0) if abs(n[1]) < 0.9 else (1, 0, 0))
    a /= np.linalg.norm(a)
    return np.stack([np.cross(n, a), n, a], 1) if np.linalg.det(np.stack([np.cross(n, a), n, a], 1)) > 0 else np.stack([a, n, np.cross(a, n)], 1)


def wheel(m, r, w, at, s, rim='steel', colour=(0.42, 0.43, 0.44), sides=24):
    """A tyre with shoulders and grooves on a pressed steel wheel. s: the side it looks to."""
    R = _lie(s)
    q, h = w / 2, r * 0.60
    tread = [(r - 0.012, q * 0.80), (r, q * 0.70), (r, q * 0.44), (r - 0.011, q * 0.42), (r - 0.011, q * 0.34), (r, q * 0.32), (r, -q * 0.32), (r - 0.011, -q * 0.34), (r - 0.011, -q * 0.42), (r, -q * 0.44), (r, -q * 0.70), (r - 0.012, -q * 0.80)]
    prof = [(h, q * 0.80), (h + 0.02, q * 0.96), (r * 0.82, q * 1.02), (r * 0.93, q * 0.96)] + tread + [(r * 0.93, -q * 0.96), (r * 0.82, -q * 1.02), (h, -q * 0.80)]
    if rim == 'inner':                                                                      # of a pair: only its tread shows
        prof = prof[2:4] + [(r, q * 0.70), (r, -q * 0.70)] + prof[-3:-1]
        m.lathe(RUBBER, prof[::-1], sides, at, R, (0.021, 0.021, 0.022), caps=(True, True))
        return
    m.lathe(RUBBER, prof[::-1], sides, at, R, (0.021, 0.021, 0.022), caps=(False, False))
    m.lathe(RUBBER, [(r * 0.845, q * 1.018), (r * 0.80, q * 1.04), (r * 0.775, q * 1.02)][::-1], sides, at, R, (0.032, 0.032, 0.033), caps=(False, False))
    dish = 0.02 if rim == 'dual' else q * 0.45
    m.lathe(METAL, [(h * 0.30, dish), (h * 0.42, dish), (h * 0.62, dish - 0.014), (h * 0.80, dish - 0.03), (h * 0.88, dish + 0.0), (h * 0.93, q * 0.72), (h * 1.03, q * 0.86), (h * 1.035, q * 0.78)][::-1], sides, at, R, colour, caps=(False, False))
    m.lathe(RUBBER, [(h * 1.02, -q * 0.5), (0.0, -q * 0.5)], 12, at, R, BLACK, caps=(False, False))
    at = np.asarray(at, float)
    if rim == 'cap':                                                                        # a plastic cover with swept slots
        m.lathe(CHROME, [(h * 0.97, q * 0.80), (h * 0.90, q * 0.86), (h * 0.55, q * 0.93), (h * 0.22, q * 0.99), (0.0, q * 1.0)], 24, at, R, (0.50, 0.51, 0.53), caps=(False, False))
        for k in range(9):
            a = k / 9 * 2 * math.pi
            P = [(h * a_ * math.cos(a + b), q * (0.955 - 0.10 * (a_ - 0.5)), h * a_ * math.sin(a + b)) for a_, b in ((0.50, -0.05), (0.84, 0.10), (0.84, 0.36), (0.50, 0.12))]
            for f in ((0, 1, 2, 3), (3, 2, 1, 0)):
                m.add(DARK, P, [f], at, R, (0.012, 0.012, 0.013))
        return
    holes = 8 if rim == 'steel' else 10
    for k in range(holes):                                                                  # hand holes and nuts
        a = (k + 0.5) / holes * 2 * math.pi
        c = np.array([math.cos(a), 0, math.sin(a)])
        t = np.array([-math.sin(a), 0, math.cos(a)])
        ring = [c * h * 0.72 + t * h * 0.115 * math.cos(b) + c * h * 0.075 * math.sin(b) + (0, dish - 0.017, 0) for b in np.linspace(0, 2 * math.pi, 9)[:-1]]
        m.add(DARK, ring, [tuple(range(8)), tuple(range(8))[::-1]], at, R, (0.006, 0.006, 0.006))
    for k in range(6):
        a = k / 6 * 2 * math.pi
        m.lathe(METAL, [(0.013, 0.0), (0.013, 0.018), (0.007, 0.024)], 6, at + R @ np.array([h * 0.40 * math.cos(a), dish, h * 0.40 * math.sin(a)]), R, (0.3, 0.3, 0.31), caps=(False, True))
    m.lathe(METAL, [(h * 0.30, dish - 0.01), (h * 0.27, dish + 0.035), (h * 0.20, dish + 0.055), (0, dish + 0.06)], 14, at, R, np.array(colour) * 0.7, caps=(False, False))


def lamp(m, at, n, r, tint=(0.30, 0.275, 0.23), mat=GLOW, rim=CHROME, deep=0.02):
    """A round lamp: bright ring, domed lens."""
    R = _facing(n)
    m.lathe(rim, [(r * 1.18, -deep), (r * 1.18, 0.006), (r * 1.08, 0.014), (r, 0.004)], 20, at, R, SILVER, caps=(False, False))
    m.lathe(mat, [(r, 0.004), (r * 0.8, 0.013), (r * 0.45, 0.02), (0, 0.022)], 20, at, R, tint, caps=(False, False))


def mirror(m, at, s, h=0.32, w=0.19, arm=((0, -0.2, 0.0), (0, 0.24, 0.0))):
    """A door mirror: a rounded case looking back, on two arms. at: the middle of the case."""
    at = np.asarray(at, float)
    k = [(math.copysign(abs(math.cos(a)) ** 0.5, math.cos(a)) * w / 2, math.copysign(abs(math.sin(a)) ** 0.5, math.sin(a)) * h / 2) for a in np.linspace(0, 2 * math.pi, 17)[:-1]]
    rings = [(1.0, -0.035), (1.0, 0.02), (0.86, 0.055), (0.5, 0.075), (0.0, 0.08)]
    n = len(k)
    V = [(x * q, y * q, z) for q, z in rings for x, y in k]
    m.add(PAINT, V, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(rings) - 1) for i in range(n)], at, tint=BLACK, smooth=True)
    m.add(CHROME, [(x * 0.92, y * 0.94, -0.034) for x, y in k], [tuple(range(n))[::-1]], at, tint=(0.55, 0.58, 0.62))
    m.add(PAINT, [(x * q, y * q, -0.035) for q in (1.0, 0.92) for x, y in k], [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], at, tint=BLACK)
    for a in arm:
        a = np.array(a)
        root = at + (-s * (w / 2 + 0.13), a[1] * 0.8, a[2] - 0.04)
        m.tube(PAINT, [at + (-s * w * 0.4, a[1] * 0.55, 0.0), at + (-s * (w / 2 + 0.06), a[1] * 0.75, -0.01), root], 0.012, 6, BLACK)


def plate(m, at, words, back=False, w=0.40, h=0.15):
    from sabit_divisoria import write
    m.push(*at, math.pi if back else 0.0)
    m.box(METAL, w + 0.02, h + 0.02, 0.012, (0, 0, -0.007), tint=STEEL)
    m.box(PAINT, w, h, 0.004, (0, 0, 0.0), tint=lin('#e4e0d2'))
    if getattr(m, 'level', 0) == 0:
        write(m, PAINT, words, (0, 0, 0.0035), w * 0.86, h * 0.56, lin('#1c2a24'))
    m.pop()


def chassis(m, z0, z1, axles, track=0.40, y=0.60, r=0.40):
    """Rails, cross members, axles with springs, a drive shaft, a tank and a silencer."""
    for s in (-1, 1):
        m.box(METAL, 0.07, 0.17, z1 - z0, (s * track, y, (z0 + z1) / 2), tint=(0.03, 0.03, 0.032))
        for z in axles:
            a = np.linspace(-1, 1, 7)
            for q in range(3):
                m.tube(METAL, [(s * (track + 0.09), r + 0.05 + 0.10 * t * t + q * 0.016, z + t * (0.55 - q * 0.13)) for t in a], 0.013, 4, (0.05, 0.045, 0.04))
    for z in np.linspace(z0 + 0.15, z1 - 0.3, 5):
        m.box(METAL, track * 2, 0.12, 0.06, (0, y, z), tint=(0.03, 0.03, 0.032))
    for k, z in enumerate(axles):
        m.tube(METAL, [(-0.78, r, z), (0.78, r, z)], 0.045, 8, (0.045, 0.042, 0.04))
        if k:
            m.lathe(METAL, [(0.0, -0.13), (0.13, -0.10), (0.16, 0.0), (0.13, 0.10), (0.0, 0.13)], 10, (0, r, z), _lie(1), (0.05, 0.045, 0.042), caps=(False, False))
    m.tube(METAL, [(0, r + 0.04, axles[1]), (0, y - 0.04, axles[0] - 0.4)], 0.035, 8, (0.06, 0.055, 0.05))


def under(m, z, s, y=0.56):
    """A fuel tank with straps and a cap on one side, a battery box and air bottle on the other."""
    if s > 0:
        m.box(METAL, 0.40, 0.36, 0.78, (0.70, y, z), tint=(0.34, 0.35, 0.36), bevel=0.05)
        for q in (-0.22, 0.22):
            m.box(METAL, 0.415, 0.375, 0.04, (0.70, y, z + q), tint=(0.05, 0.05, 0.05), bevel=0.05)
        m.lathe(PAINT, [(0.045, 0), (0.045, 0.03), (0.03, 0.036)], 10, (0.86, y + 0.10, z + 0.30), _lie(1), BLACK)
    else:
        m.box(PAINT, 0.36, 0.28, 0.42, (-0.70, y, z + 0.16), tint=BLACK, bevel=0.025)
        m.box(PAINT, 0.38, 0.05, 0.44, (-0.70, y + 0.15, z + 0.16), tint=(0.03, 0.03, 0.033), bevel=0.015)
        m.lathe(METAL, [(0.0, -0.27), (0.09, -0.24), (0.11, -0.18), (0.11, 0.18), (0.09, 0.24), (0.0, 0.27)], 12, (-0.72, y - 0.02, z - 0.36), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float), (0.10, 0.10, 0.105), caps=(False, False))


def tail_lamp(m, at, w=0.34, h=0.13, stand=False):
    """Stop, turn and reversing lamp in one black tray, looking back."""
    m.push(*at, math.pi, )
    m.box(PAINT, *((h, w) if stand else (w, h)), 0.05, tint=BLACK, bevel=0.014)
    for k, (mat, c) in enumerate(((GLOW_RED, (0.5, 0.30, 0.28)), (PAINT, lin('#d9791f')), (PAINT, lin('#d8d6cc')))):
        o = (k - 1) * w / 3.15
        m.box(mat, *((h * 0.78, w / 3.7) if stand else (w / 3.7, h * 0.78)), 0.03, ((0, -o, 0.02) if stand else (o, 0, 0.02)), tint=c, bevel=0.012)
    m.pop()


def wiper(m, S, x0, v0, x1, v1, out=0.012):
    P = [S.at(*S.front(x0 + (x1 - x0) * t, v0 + (v1 - v0) * t)) + S.normal(*S.front(x0 + (x1 - x0) * t, v0 + (v1 - v0) * t)) * (out + 0.012 * (1 - t)) for t in np.linspace(0, 1, 5)]
    m.tube(PAINT, P, 0.007, 5, BLACK)
    d = np.array([x1 - x0, v1 - v0])
    d /= np.linalg.norm(d)
    b = [S.at(*S.front(x1 + d[0] * t, v1 + d[1] * t)) + S.normal(*S.front(x1 + d[0] * t, v1 + d[1] * t)) * out for t in np.linspace(-0.42, 0.10, 6)]
    m.tube(RUBBER, b, 0.009, 4, (0.01, 0.01, 0.01))


def handle(m, S, z, v, s, tint=BLACK, mat=PAINT):
    """A pull handle over a hollow in the door."""
    q = rounded([S.side(z - 0.10, v - 0.04, s), S.side(z + 0.10, v - 0.04, s), S.side(z + 0.10, v + 0.04, s), S.side(z - 0.10, v + 0.04, s)], 0.03)
    S.skin(m, DARK, q, (0.02, 0.02, 0.022), out=0.002, skirt=0, turn=30)
    p = [S.at(*S.side(z + t * 0.095, v, s)) + S.normal(*S.side(z + t * 0.095, v, s)) * o for t, o in ((-1, 0.004), (-0.8, 0.028), (0.8, 0.028), (1, 0.004))]
    m.tube(mat, p, 0.013, 6, tint)


def crown_words(m, words, at, wide, tall, tint, yaw=0.0, mat=PAINT):
    if getattr(m, 'level', 0):
        return
    from sabit_divisoria import write
    m.push(*at, yaw)
    write(m, mat, words, (0, 0, 0), wide, tall, tint)
    m.pop()


# ------------------------------------------------------------------ cabs
def cab(m, S, paint, z_back, wheel_z, r, sill, belt, old=False, second=None):
    """Doors, glass, lamps, grille, mirrors and wipers of a cab over the engine."""
    y0 = S.y0
    glass = (0.022, 0.030, 0.034)
    body = dusty(paint)
    eave = S.y1 - 0.02
    zf = lambda v: float(S.section(v)[1])
    lean = lambda v: zf(v) - S.nose[1]
    # windscreen
    e = 0.10 if old else 0.075
    ws = float(S.section(belt)[0]) - e
    wt = float(S.section(eave)[0]) - e
    screen = S.shape('front', [(-ws, belt + 0.03), (ws, belt + 0.03), (wt, eave - 0.05), (-wt, eave - 0.05)], 0.06)
    if old:
        halves = [S.shape('front', [(a * 0.022, belt + 0.03), (a * ws, belt + 0.03), (a * wt, eave - 0.05), (a * 0.022, eave - 0.05)], (0.03, 0.11, 0.11, 0.03)) for a in (-1, 1)]
    else:
        halves = [screen]
    arches, doors, panes, _ = [], [], [], []
    for s in (-1, 1):
        A = [S.side(z, max(y, y0 - 0.02), s) for z, y in arc(wheel_z, r, r + 0.09)[:-2]]
        A += [(A[-1][0], y0 - 0.2), (A[0][0], y0 - 0.2)]
        arches.append(A)
        zd = z_back + 0.12
        front = lambda v: lean(v) + (0.02 if v < belt + 0.1 else 0.00)
        doors.append(S.shape('side', [(zd, sill), (front(sill) - 0.03, sill), (front(belt) - 0.03, belt), (front(eave), eave), (zd, eave)], (0.07, 0.10, 0.02, 0.09, 0.07), s))
        panes.append(S.shape('side', [(zd + 0.09, belt + 0.02), (front(belt) - 0.12, belt + 0.02), (front(eave) - 0.08, eave - 0.07), (zd + 0.09, eave - 0.07)], (0.06, 0.05, 0.08, 0.06), s))
    back = S.shape('rear', [(-0.62, belt + 0.10), (0.62, belt + 0.10), (0.62, eave - 0.10), (-0.62, eave - 0.10)], 0.07)
    g0, g1 = (y0 + 0.24, belt - 0.24) if old else (y0 + 0.30, belt - 0.16)
    gw = 0.46 if old else 0.52
    grille = S.shape('front', [(-gw, g0), (gw, g0), (gw * (0.92 if old else 1.06), g1), (-gw * (0.92 if old else 1.06), g1)], 0.05)
    lamps = []
    if not old:                                                                             # lamps that wrap round the corners
        for s in (-1, 1):
            lamps.append(S.shape('front', [(s * (gw + 0.09), g0 + 0.01), (s * (S.hw - 0.075), g0 + 0.05), (s * (S.hw - 0.055), g1 - 0.02), (s * (gw + 0.13), g1)], 0.035))
    for s in (-1, 1):
        half, rear_pane = S.half(s), S.other(back, s)
        cut = halves + [arches[(s + 1) // 2], panes[(s + 1) // 2], grille, rear_pane] + ([lamps[(s + 1) // 2]] if lamps else [])
        S.skin(m, LACQUER, half, body, cut=cut, lines=[doors[(s + 1) // 2]])
        # behind the shut lines and the glass
        if INNER:
            S.skin(m, DARK, S.half(s, None, S.y1), (0.010, 0.010, 0.011), cut=[arches[(s + 1) // 2]], out=-0.042, skirt=0, turn=12)
        S.skin(m, GLASS, grown(panes[(s + 1) // 2], 0.006), glass, out=-0.008, skirt=0)
        S.ring(m, RUBBER, panes[(s + 1) // 2], 0.022, BLACK)
        S.arch(m, wheel_z, r, r + 0.09, s, BLACK if not old else dusty(np.asarray(paint) * 0.8), flare=0.045)
        z = z_back + 0.26
        handle(m, S, z, belt - 0.12, s, tint=BLACK if not old else SILVER, mat=PAINT if not old else CHROME)
        c = S.at(*S.side(lean(belt) - 0.02, belt + 0.28, s))
        mirror(m, (s * (S.hw + 0.17), belt + 0.34, c[2] + 0.12), s, 0.34, 0.19)
        # the step into the cab
        m.box(METAL, 0.16, 0.03, 0.34, (s * (S.hw - 0.13), y0 - 0.05, wheel_z - r - 0.30), tint=STEEL)
        # turn lamp on the corner
        k = S.side(lean(belt - 0.18) - 0.06, belt - 0.20, s)
        S.skin(m, PAINT, rounded([(k[0] - 0.045, k[1] - 0.022), (k[0] + 0.045, k[1] - 0.022), (k[0] + 0.045, k[1] + 0.022), (k[0] - 0.045, k[1] + 0.022)], 0.012), lin('#d9791f'), out=0.012, skirt=0.014)
    S.skin(m, GLASS, grown(back, 0.006), glass, out=-0.008, skirt=0)
    S.ring(m, RUBBER, back, 0.024, BLACK)
    for h in halves:
        S.skin(m, GLASS, grown(h, 0.006), glass, out=-0.007, skirt=0)
        S.ring(m, RUBBER, h, 0.026, BLACK)
    S.roof(m, LACQUER, body)
    wiper(m, S, -0.55, belt + 0.005, -0.18, belt + 0.12)
    wiper(m, S, 0.08, belt + 0.005, 0.45, belt + 0.12)
    # the grille: bars in front of the dark
    S.skin(m, DARK, grown(grille, 0.004), (0.008, 0.008, 0.009), out=-0.03, skirt=0, turn=25)
    S.ring(m, CHROME if old else PAINT, grille, 0.026, SILVER if old else (0.03, 0.03, 0.032), out=0.008)
    n = 6 if old else 4
    for k in range(n):
        v = g0 + (g1 - g0) * (k + 0.5) / n
        S.band(m, CHROME if old or k == n - 1 else PAINT, S.front(-gw + 0.01, v)[0], S.front(gw - 0.01, v)[0], v, 0.022 if old else 0.034, SILVER if old or k == n - 1 else (0.05, 0.052, 0.055), out=0.002, skirt=0.018, turn=16)
    if old:
        for s in (-1, 1):
            q = S.front(s * 0.70, g0 + 0.13)
            lamp(m, S.at(*q) + S.normal(*q) * 0.012, S.normal(*q) + (0, 0, 1.2), 0.095)
    else:
        for s, L in zip((-1, 1), lamps):
            S.skin(m, CHROME, grown(L, 0.004), (0.50, 0.52, 0.55), out=-0.014, skirt=0, turn=16)
            S.ring(m, PAINT, L, 0.016, BLACK, out=0.003)
            P = np.array(L)
            a, b = P.min(0), P.max(0)
            for t, rr, mat, c in ((0.27, 0.062, GLOW, (0.34, 0.31, 0.26)), (0.60, 0.056, GLOW, (0.20, 0.185, 0.16))):
                u = a[0] + (b[0] - a[0]) * (t if s > 0 else 1 - t)
                w = (a[1] + b[1]) / 2
                lamp(m, S.at(u, w) - S.normal(u, w) * 0.012, S.normal(u, w) + (0, 0, 1.5), rr, c, mat, deep=0.006)
            u0, u1 = sorted((a[0] + (b[0] - a[0]) * (0.80 if s > 0 else 0.20), a[0] + (b[0] - a[0]) * (0.97 if s > 0 else 0.03)))
            S.skin(m, PAINT, rounded([(u0, a[1] + 0.05), (u1, a[1] + 0.07), (u1, b[1] - 0.04), (u0, b[1] - 0.03)], 0.02), lin('#e08a28'), out=-0.006, skirt=0.006)


def bumper(m, hw, zf, y0, y1, colour, mat=PAINT, nose=(0.5, 0.17), back=0.55, plate_words=None, lamps=True):
    """A moulded front bumper that goes round the corners."""
    h = y1 - y0
    B = Shell(hw, zf, zf - back - 0.4, [(y0, 0.035), (y0 + h * 0.3, 0.004), (y0 + h * 0.75, 0.0), (y1, 0.012)], [(y0, 0.02), (y1, 0.0)], [(y0, 0), (y1, 0)], roll=0.028, nose=nose)
    e = lambda v, s: B.side(zf - back, v, s)
    poly = [e(y0, -1), e(y0, 1), e(y1, 1), e(B.top - 1e-3, 1), e(B.top - 1e-3, -1), e(y1, -1)]
    slot = rounded([B.front(-0.42, y0 + h * 0.18), B.front(0.42, y0 + h * 0.18), B.front(0.42, y0 + h * 0.50), B.front(-0.42, y0 + h * 0.50)], 0.03)
    fogs = [rounded([B.front(s * 0.58, y0 + h * 0.2), B.front(s * 0.82, y0 + h * 0.22), B.front(s * 0.82, y0 + h * 0.66), B.front(s * 0.58, y0 + h * 0.66)], 0.03) for s in (-1, 1)] if lamps else []
    B.skin(m, mat, poly, dusty(colour, 0.85, 0.8), cut=[slot, *fogs], skirt=0.03)
    for q in (slot, *fogs):
        B.skin(m, DARK, grown(q, 0.004), (0.008, 0.008, 0.009), out=-0.03, skirt=0, turn=30)
    for s in (-1, 1) if lamps else ():
        q = B.front(s * 0.70, y0 + h * 0.43)
        lamp(m, B.at(*q) - B.normal(*q) * 0.018, (0, 0, 1), 0.045, (0.22, 0.21, 0.18))
    if plate_words:
        plate(m, (0, y0 + h * 0.62, zf + 0.012), plate_words)
    # the shelf behind it
    m.box(PAINT, hw * 1.7, 0.03, 0.30, (0, y1 + 0.01, zf - 0.20), tint=BLACK)
    return B


# ------------------------------------------------------------------ the vehicles
def light_truck(m, cab_colour='#e9e6de', box='#d5d8da', sign=('TALA EXPRESS', 'MOVING ALL NIGHT'), accent='#1f6f8c'):
    """A modern light delivery truck, 2.1 x 2.9 x 5.6 m, with an aluminium van body."""
    paint = lin(cab_colour)
    S = Shell(0.985, 2.70, 1.02, [(0.52, 0.05), (0.72, 0.012), (0.98, 0.0), (1.22, 0.012), (1.40, 0.055), (1.75, 0.20), (2.10, 0.375)], [(0.52, 0.02), (0.80, 0.0), (1.30, 0.004), (1.70, 0.045), (2.10, 0.115)],
              [(0.52, 0.0), (1.4, 0.0), (2.10, 0.05)], roll=0.13, crown=0.045, nose=(0.55, 0.20), tail=(0.10, 0.10))
    cab(m, S, paint, 1.02, 1.74, 0.385, 0.66, 1.40)
    bumper(m, 1.0, 2.76, 0.40, 0.66, (0.045, 0.047, 0.05), plate_words='NVT 2071')
    chassis(m, -2.68, 2.3, (1.74, -1.42))
    for s in (-1, 1):
        wheel(m, 0.385, 0.21, (s * 0.84, 0.385, 1.74), s)
        wheel(m, 0.385, 0.20, (s * 0.88, 0.385, -1.42), s, rim='dual')
        if getattr(m, 'level', 0) == 0:
            wheel(m, 0.385, 0.20, (s * 0.65, 0.385, -1.42), -s, rim='inner', sides=16)
        # mudguards and flaps over the pair
        a = np.linspace(0.15, math.pi - 0.15, 9)
        v = [(s * x, 0.40 + 0.47 * math.sin(q), -1.42 + 0.47 * math.cos(q)) for q in a for x in (0.54, 1.02)]
        f = [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(8)]
        for q in (f, [g[::-1] for g in f]):
            m.add(PAINT, v, q, tint=(0.03, 0.03, 0.032), smooth=True)
        m.box(RUBBER, 0.44, 0.42, 0.012, (s * 0.78, 0.42, -2.0), tint=(0.02, 0.02, 0.021))
        under(m, 0.32, s)
        # side guard
        for y in (0.52, 0.70):
            m.box(METAL, 0.03, 0.07, 0.95, (s * 0.99, y, -0.42), tint=(0.36, 0.37, 0.38), bevel=0.008)
        for z in (-0.78, -0.1):
            m.box(METAL, 0.04, 0.42, 0.05, (s * 0.965, 0.70, z), tint=STEEL)
    # the van body: ribbed sheets between extrusions
    z0, z1, y0, y1, X = -2.74, 0.90, 0.90, 2.84, 1.03
    alloy, rail = lin(box), (0.46, 0.47, 0.49)
    grime = dusty(alloy, 1.5, 0.45)
    for z in np.linspace(z0 + 0.1, z1 - 0.1, 8):
        m.box(METAL, 1.96, 0.08, 0.07, (0, y0 - 0.06, z), tint=STEEL)
    m.box(METAL, 2 * X - 0.02, 0.05, z1 - z0 - 0.02, (0, y0 + 0.02, (z0 + z1) / 2), tint=(0.05, 0.05, 0.052))
    step, deep = 0.13, 0.011
    for s in (-1, 1):
        zs, xs = [], []
        n = round((z1 - z0 - 0.16) / step)
        for k in range(n):
            a = z0 + 0.08 + (z1 - z0 - 0.16) * k / n
            zs += [a, a + step * 0.10, a + step * 0.22, a + step * 0.32]
            xs += [0, deep, deep, 0]
        zs.append(z1 - 0.08)
        xs.append(0)
        rows = (y0 + 0.09, y0 + 0.62, y0 + 1.25, y1 - 0.09)
        k = len(zs)
        v = np.array([(s * (X - 0.004 + x), y, z) for y in rows for z, x in zip(zs, xs)])
        f = [(j * k + i, j * k + i + 1, (j + 1) * k + i + 1, (j + 1) * k + i) for j in range(3) for i in range(k - 1)]
        m.add(LACQUER, v, f if s < 0 else [q[::-1] for q in f], tint=grime(v))
        for y, h in ((y0 + 0.05, 0.11), (y1 - 0.05, 0.11)):
            m.box(METAL, 0.05, h, z1 - z0, (s * (X + 0.005), y, (z0 + z1) / 2), tint=rail, bevel=0.012)
        for z in (z0 + 0.04, z1 - 0.04):
            m.box(METAL, 0.06, y1 - y0, 0.09, (s * X, (y0 + y1) / 2, z), tint=rail, bevel=0.02)
        for z in np.linspace(z0 + 0.35, z1 - 0.35, 5):                                      # reflectors and marker lamps
            m.box(PAINT, 0.008, 0.05, 0.30, (s * (X + 0.031), y0 + 0.05, z), tint=lin('#c8322a' if round(z * 10) % 2 else '#e6e0d0'))
        for z in (z0 + 0.12, z1 - 0.12):
            m.box(PAINT, 0.03, 0.04, 0.09, (s * (X + 0.03), y1 - 0.05, z), tint=lin('#e08a28'), bevel=0.008)
        # the painted board with the name
        zc = (z0 + z1) / 2
        q = rounded([(-1.35, 1.58), (1.35, 1.58), (1.35, 2.36), (-1.35, 2.36)], 0.10)
        m.push(s * (X + deep + 0.004), 0, zc, s * math.pi / 2)
        m.add(PAINT, [(a, b, 0) for a, b in q], [tuple(range(len(q)))], tint=lin('#eceae2'))
        w = [(-1.35, 1.58), (0.25, 1.58), (0.05, 1.70), (-1.35, 1.80)]
        m.add(PAINT, [(a, b, 0.002) for a, b in w], [(0, 1, 2, 3)], tint=lin(accent))
        w = [(0.32, 1.58), (0.52, 1.58), (0.30, 1.72), (0.12, 1.70)]
        m.add(PAINT, [(a, b, 0.002) for a, b in w], [(0, 1, 2, 3)], tint=lin('#e2a12c'))
        crown_words(m, sign[0], (0, 2.10, 0.003), 2.4, 0.30, lin(accent))
        crown_words(m, sign[1], (0.38, 1.80, 0.003), 1.5, 0.13, lin('#3a4246'))
        m.pop()
    m.box(LACQUER, 2 * X - 0.02, 0.05, z1 - z0 - 0.02, (0, y1 - 0.005, (z0 + z1) / 2), tint=alloy * 0.85, bevel=0.015)
    for z in np.linspace(z0 + 0.3, z1 - 0.3, 6):
        m.box(METAL, 2 * X - 0.1, 0.012, 0.05, (0, y1 + 0.022, z), tint=rail)
    m.box(LACQUER, 2 * X - 0.04, y1 - y0 - 0.04, 0.03, (0, (y0 + y1) / 2, z1 - 0.01), tint=alloy * 0.9)
    m.box(METAL, 2 * X, 0.07, 0.07, (0, y1 - 0.02, z1 - 0.02), tint=rail, bevel=0.02)
    m.box(PAINT, 1.0, 0.45, 0.16, (0, y1 - 0.42, z1 + 0.07), tint=lin('#d8d8d2'), bevel=0.05)      # the cooler above the cab
    # back doors: two leaves, hinges, lock bars
    for s in (-1, 1):
        m.box(LACQUER, X - 0.10, y1 - y0 - 0.22, 0.03, (s * (X / 2 - 0.035), (y0 + y1) / 2, z0 - 0.012), tint=alloy * 0.96, bevel=0.008)
        for x in (0.20, 0.66):
            m.tube(METAL, [(s * x, y0 + 0.10, z0 - 0.055), (s * x, y1 - 0.10, z0 - 0.055)], 0.014, 7, (0.5, 0.5, 0.52))
            for y in (y0 + 0.14, y0 + 0.75, y1 - 0.75, y1 - 0.14):
                m.box(METAL, 0.09, 0.06, 0.035, (s * x, y, z0 - 0.04), tint=(0.3, 0.3, 0.31), bevel=0.008)
            m.box(METAL, 0.26, 0.035, 0.018, (s * (x - 0.10), y0 + 0.62 + x * 0.1, z0 - 0.075), tint=(0.5, 0.5, 0.52), bevel=0.006)
        for y in (y0 + 0.2, y0 + 0.75, y1 - 0.75, y1 - 0.2):
            m.box(METAL, 0.12, 0.07, 0.02, (s * (X - 0.08), y, z0 - 0.036), tint=(0.3, 0.3, 0.31), bevel=0.006)
        for q in range(4):
            m.box(PAINT, 0.20, 0.05, 0.004, (s * (0.15 + q * 0.21), y0 + 0.17, z0 - 0.030), tint=lin('#c8322a' if q % 2 else '#e6e0d0'))
        tail_lamp(m, (s * 0.74, 0.68, z0 - 0.02))
        m.box(METAL, 0.07, 0.30, 0.05, (s * 0.44, 0.66, z0 + 0.03), tint=STEEL)
    m.box(METAL, 2 * X, 0.10, 0.07, (0, y1 - 0.05, z0 - 0.0), tint=rail, bevel=0.012)
    m.box(METAL, 2 * X, 0.10, 0.07, (0, y0 + 0.03, z0 - 0.0), tint=rail, bevel=0.012)
    m.box(METAL, 1.9, 0.11, 0.09, (0, 0.50, z0 + 0.02), tint=(0.30, 0.31, 0.32), bevel=0.015)
    plate(m, (0, 0.68, z0 - 0.02), 'NVT 2071', back=True)
    if getattr(m, 'level', 0) == 0:
        crown_words(m, sign[0], (0, 2.32, z0 - 0.030), 1.4, 0.16, lin(accent), math.pi)
    # exhaust behind the cab, spare wheel under the tail
    m.lathe(METAL, [(0.0, -0.30), (0.08, -0.28), (0.09, 0.28), (0.0, 0.30)], 10, (-0.30, 0.46, -0.45), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float), (0.16, 0.13, 0.11), caps=(False, False))
    m.lathe(RUBBER, [(0.22, -0.09), (0.36, -0.09), (0.38, 0), (0.36, 0.09), (0.22, 0.09)], 16, (0, 0.50, -2.28), I3, (0.02, 0.02, 0.021), caps=(True, True))


def canvas_truck(m, colour='#2f5f78', cream='#d8ccb0', wood='dark_timber'):
    """An old round-nosed supply truck, 2.1 x 2.6 x 5.3 m: split windscreen, round lamps, stake sides and a canvas tilt."""
    paint, cream = lin(colour), lin(cream)
    S = Shell(0.96, 2.52, 0.60, [(0.56, 0.07), (0.78, 0.015), (1.02, 0.0), (1.24, 0.03), (1.42, 0.10), (1.72, 0.185), (1.98, 0.28)], [(0.56, 0.03), (0.86, 0.0), (1.28, 0.012), (1.66, 0.06), (1.98, 0.13)],
              [(0.56, 0.0), (1.4, 0.0), (1.98, 0.07)], roll=0.22, crown=0.07, nose=(0.72, 0.36), tail=(0.18, 0.18))
    cab(m, S, paint, 0.60, 1.62, 0.41, 0.68, 1.42, old=True)
    # cream flash round the nose
    for s in (-1, 1):
        S.band(m, LACQUER, *sorted((S.front(s * 0.56, 1.33)[0], S.side(0.74, 1.33, s)[0])), 1.335, 0.05, cream, out=0.005, skirt=0.008)
    B = Shell(0.99, 2.66, 1.7, [(0.50, 0.03), (0.60, 0.0), (0.70, 0.03)], [(0.50, 0.03), (0.60, 0.0), (0.70, 0.03)], [(0.50, 0), (0.70, 0)], roll=0.02, nose=(0.6, 0.22))
    B.skin(m, CHROME, [B.side(2.05, 0.50, -1), B.side(2.05, 0.50, 1), B.side(2.05, B.top - 1e-3, 1), B.side(2.05, B.top - 1e-3, -1)], (0.42, 0.42, 0.42), skirt=0.05)
    for s in (-1, 1):
        m.box(METAL, 0.07, 0.10, 0.34, (s * 0.42, 0.60, 2.46), tint=(0.03, 0.03, 0.03))
        m.lathe(CHROME, [(0.05, 0), (0.05, 0.04), (0.02, 0.055)], 10, (s * 0.42, 0.60, 2.655), _facing((0, 0, 1)), SILVER)
    plate(m, (0, 0.62, 2.68), 'SBT 1571', w=0.36, h=0.14)
    chassis(m, -2.55, 2.2, (1.62, -1.45), y=0.64, r=0.41)
    for s in (-1, 1):
        wheel(m, 0.41, 0.21, (s * 0.83, 0.41, 1.62), s, colour=cream * 0.7)
        wheel(m, 0.41, 0.20, (s * 0.87, 0.41, -1.45), s, rim='dual', colour=cream * 0.7)
        if getattr(m, 'level', 0) == 0:
            wheel(m, 0.41, 0.20, (s * 0.64, 0.41, -1.45), -s, rim='inner', sides=16)
        a = np.linspace(0.1, math.pi - 0.1, 10)
        v = [(s * x, 0.43 + 0.49 * math.sin(q), -1.45 + 0.49 * math.cos(q)) for q in a for x in (0.54, 1.0)]
        f = [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(9)]
        for q in (f, [g[::-1] for g in f]):
            m.add(LACQUER, v, q, tint=paint * 0.7, smooth=True)
        m.box(RUBBER, 0.44, 0.38, 0.012, (s * 0.77, 0.42, -2.0), tint=(0.02, 0.02, 0.021))
        under(m, 0.16, s, 0.60)
        tail_lamp(m, (s * 0.78, 0.76, -2.58), 0.30, 0.12)
        q = S.front(s * 0.70, S.top - 0.05)
        lamp(m, S.at(*q) + (0, 0.03, 0.0), (0, 0.15, 1), 0.035, (0.45, 0.28, 0.10))
    # the bed: planks on bearers, stakes with irons, three boards a side
    z0, z1 = -2.56, 0.46
    for k in range(9):
        m.box(wood, 0.205, 0.045, z1 - z0, (-0.84 + k * 0.21, 0.985, (z0 + z1) / 2), tint=np.array([1.15, 1.1, 1.05]) * (0.8 + 0.35 * noise((k, 1, 2), 3.1)), uv='grain')
    for z in np.linspace(z0 + 0.15, z1 - 0.15, 6):
        m.box(METAL, 1.92, 0.10, 0.06, (0, 0.90, z), tint=(0.035, 0.035, 0.037))
    board = lambda k: dusty(cream * (0.62 + 0.2 * noise((k, 3, 1), 2.7)), 1.5, 0.35)

    def plank(w, h, d, at, k):
        v, t = np.array([(x * w / 2, y * h / 2, z * d / 2) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) + at, board(k)
        m.box(LACQUER, w, h, d, at, tint=t(v).mean(0), bevel=0.008)
    for s in (-1, 1):
        for y in range(3):
            plank(0.03, 0.17, z1 - z0, (s * 1.0, 1.12 + y * 0.2, (z0 + z1) / 2), y + s)
        for z in np.linspace(z0 + 0.10, z1 - 0.10, 5):
            m.box(wood, 0.05, 0.72, 0.075, (s * 1.035, 1.28, z), tint=(0.85, 0.8, 0.75), uv='grain', bevel=0.006)
            for y in range(3):
                m.lathe(METAL, [(0.012, 0), (0.010, 0.008)], 6, (s * 1.060, 1.12 + y * 0.2, z), _lie(s), (0.35, 0.33, 0.3))
        m.box(METAL, 0.03, 0.05, z1 - z0, (s * 1.0, 0.985, (z0 + z1) / 2), tint=(0.05, 0.05, 0.05))
    for y in range(3):
        plank(1.96, 0.17, 0.03, (0, 1.12 + y * 0.2, z0), y + 5)
        plank(1.96, 0.17, 0.03, (0, 1.12 + y * 0.2, z1), y + 9)
    for x in (-0.6, 0.6):
        m.box(METAL, 0.05, 0.62, 0.012, (x, 1.28, z0 - 0.022), tint=(0.05, 0.05, 0.05))
    m.box(METAL, 1.8, 0.10, 0.08, (0, 0.70, -2.56), tint=(0.05, 0.05, 0.05))
    plate(m, (0, 0.80, -2.60), 'SBT 1571', back=True, w=0.36, h=0.14)
    # canvas pulled over five hoops: it sags between them and is laced along the boards
    canvas = lin('#7a7452')
    A = [(-1.02, 1.42), (-1.015, 1.75), (-0.985, 2.06), (-0.88, 2.33), (-0.66, 2.48), (-0.34, 2.555), (0, 2.58), (0.34, 2.555), (0.66, 2.48), (0.88, 2.33), (0.985, 2.06), (1.015, 1.75), (1.02, 1.42)]
    zs = np.linspace(z0 + 0.02, z1 - 0.04, 21)
    v, c, w = [], [], len(A)
    for j, z in enumerate(zs):
        t = abs(math.sin(math.pi * j / 5))                                                  # 0 on a hoop
        for i, (x, y) in enumerate(A):
            up = max(0, y - 1.75) / 0.83
            fold = 0.010 * math.sin(i * 2.4 + j * 1.9)
            v.append((x * (1 - 0.022 * t * (1 - up * 0.5)) + fold * 0.4, y - 0.052 * t * up + fold * up - (0.03 * abs(math.sin(j * 1.57)) if i in (0, w - 1) else 0), z))
            c.append(canvas * (0.80 + 0.30 * noise((x, y, z), 2.6)) * (1.12 if t < 0.1 else 1.0) * (0.72 if i in (0, w - 1) else 1))
    f = [(j * w + i, (j + 1) * w + i, (j + 1) * w + i + 1, j * w + i + 1) for j in range(len(zs) - 1) for i in range(w - 1)]
    m.add(CLOTH, v, f, tint=np.array(c), smooth=True)
    m.add(CLOTH, np.array(v) * [0.985, 0.992, 1], [q[::-1] for q in f], tint=canvas * 0.4, smooth=True)
    n = len(A)
    m.add(CLOTH, [(x, y, z1 - 0.04) for x, y in A], [tuple(range(n))[::-1]], tint=canvas * 0.9)
    for s in (-1, 1):                                                                       # the back flaps, rolled aside
        m.tube(CLOTH, [(s * 0.96, 1.45, z0 + 0.02), (s * 0.97, 1.9, z0 + 0.0), (s * 0.86, 2.28, z0 + 0.02)], 0.055, 7, canvas * 0.85)
        for z in np.linspace(z0 + 0.15, z1 - 0.2, 8):
            m.tube(PAINT, [(s * 1.03, 1.50, z), (s * 1.062, 1.36, z + 0.05), (s * 1.03, 1.24, z + 0.02)], 0.006, 4, (0.35, 0.3, 0.2))
    for k, (x, z, h) in enumerate(((-0.5, -2.05, 0.55), (0.35, -2.0, 0.42), (-0.1, -1.4, 0.62), (0.55, -1.2, 0.5), (-0.55, -0.7, 0.5))):       # the load
        m.box(wood, 0.72, h, 0.52, (x, 1.01 + h / 2, z), tint=np.array([1.5, 1.35, 1.15]) * (0.8 + 0.1 * k), bevel=0.01)
        for y in (0.12, h - 0.12):
            m.box(METAL, 0.735, 0.04, 0.535, (x, 1.01 + y, z), tint=(0.10, 0.095, 0.09))


def van(m, colour='#e9e6dd', lower='#782e22', words='OLD TOWN TOURS'):
    """A commuter van, 1.9 x 2.1 x 4.8 m."""
    paint, second = lin(colour), lin(lower)
    S = Shell(0.935, 2.36, -2.36, [(0.40, 0.05), (0.56, 0.0), (0.80, 0.012), (0.96, 0.07), (1.08, 0.20), (1.18, 0.385), (1.45, 0.62), (1.70, 0.83), (1.90, 1.02)],
              [(0.40, 0.035), (0.62, 0.004), (0.92, 0.0), (1.15, 0.010), (1.55, 0.060), (1.90, 0.125)], [(0.40, 0.03), (0.70, 0.0), (1.10, 0.012), (1.55, 0.05), (1.90, 0.12)],
              roll=0.115, crown=0.045, nose=(0.74, 0.34), tail=(0.20, 0.15))
    r, za, zb, y0 = 0.345, 1.50, -1.44, S.y0
    glass = (0.020, 0.028, 0.031)

    upper, under_ = dusty(paint, 0.9, 0.5), dusty(second, 0.8, 0.8)
    # the lower colour sweeps up towards the tail
    sweep = [(c, 0.80 + 0.07 * (c / S.seam) ** 1.5) for c in np.linspace(0, S.seam, 15)]
    eave = S.y1 - 0.005
    zf = lambda v: float(S.section(v)[1]) - S.nose[1]
    ws, wt = float(S.section(1.21)[0]) - 0.085, float(S.section(eave)[0]) - 0.085
    screen = S.shape('front', [(-ws, 1.21), (ws, 1.21), (wt, eave - 0.015), (-wt, eave - 0.015)], 0.055)
    lamps = [rounded([S.front(s * 0.50, 0.80), S.front(s * 0.90, 0.86), S.side(zf(1.0) - 0.05, 1.02, s), S.front(s * 0.70, 1.02)], (0.03, 0.03, 0.04, 0.04)) for s in (-1, 1)]
    mouth = S.shape('front', [(-0.44, 0.81), (0.44, 0.81), (0.54, 0.93), (-0.54, 0.93)], 0.03)
    intake = S.shape('front', [(-0.60, 0.50), (0.60, 0.50), (0.54, 0.665), (-0.54, 0.665)], 0.045)
    fogs = [S.shape('front', [(s * 0.66, 0.50), (s * 0.84, 0.53), (s * 0.84, 0.64), (s * 0.66, 0.65)], 0.03) for s in (-1, 1)]
    hatch = S.shape('rear', [(-0.74, 0.70), (0.74, 0.70), (0.66, eave), (-0.66, eave)], 0.08)
    hatch_glass = S.shape('rear', [(-0.68, 1.22), (0.68, 1.22), (0.60, eave - 0.07), (-0.60, eave - 0.07)], 0.08)
    tails = [S.shape('rear', [(s * 0.79, 0.84), (s * 0.915, 0.84), (s * 0.90, 1.34), (s * 0.775, 1.34)], 0.03) for s in (-1, 1)]
    hood = S.shape('front', [(-0.66, 0.985), (0.66, 0.985), (0.74, 1.175), (-0.74, 1.175)], 0.04)
    top = S.top - 1e-3
    for s in (-1, 1):
        o = (s + 1) // 2
        A = [[S.side(z, max(y, y0 - 0.02), s) for z, y in arc(w, r, r + 0.055)[:-2]] for w in (za, zb)]
        A = [a + [(a[-1][0], y0 - 0.2), (a[0][0], y0 - 0.2)] for a in A]
        door = S.shape('side', [(0.62, 0.50), (1.02, 0.50), (1.10, 0.62), (1.44, 0.86), (zf(1.17) - 0.16, 1.17), (zf(eave) + 0.0, eave), (0.62, eave)], (0.05, 0.03, 0.05, 0.05, 0.02, 0.06, 0.05), s)
        slide = S.shape('side', [(-0.86, 0.50), (0.60, 0.50), (0.60, eave), (-0.86, eave)], 0.06, s)
        w1 = S.shape('side', [(0.70, 1.17), (zf(1.17) - 0.22, 1.17), (zf(1.80) - 0.05, 1.80), (0.70, 1.80)], (0.04, 0.03, 0.05, 0.04), s)
        w2 = S.shape('side', [(-0.78, 1.17), (0.54, 1.17), (0.54, 1.80), (-0.78, 1.80)], 0.05, s)
        w3 = S.shape('side', [(-2.06, 1.17), (-0.94, 1.17), (-0.94, 1.80), (-2.00, 1.80)], 0.06, s)
        half = S.half(s)
        back = lambda q: S.other(q, s)
        # what is behind the tail's middle shows on this half as well
        cut = [screen, mouth, intake, *A, w1, w2, w3, back(hatch_glass), lamps[o], fogs[o]]
        T = tails[0] if s < 0 else tails[1]
        cut.append(back(T))
        line = [(c * s, v) for c, v in sweep]
        for poly, tint in (([(0, y0), (S.seam * s, y0)] + line[::-1], under_), (line + [(S.seam * s, top), (0, top)], upper)):
            S.skin(m, LACQUER, poly, tint, cut=cut, lines=[door, slide, back(hatch), hood], skirt=0.012)
        if INNER:
            S.skin(m, DARK, S.half(s, None, S.y1), (0.010, 0.010, 0.011), cut=A, out=-0.045, skirt=0, turn=12)
        for w in (w1, w2, w3):
            S.skin(m, GLASS, grown(w, 0.006), glass, out=-0.006, skirt=0)
            S.ring(m, PAINT, w, 0.030, BLACK, out=0.002)
        # black posts between the panes, so the glass reads as one band
        for a, b in ((-0.93, -0.79), (0.55, 0.69)):
            S.skin(m, PAINT, S.shape('side', [(a, 1.17), (b, 1.17), (b, 1.80), (a, 1.80)], 0.0, s), BLACK, out=0.006, skirt=0.008, turn=3)
        for w in (za, zb):
            S.arch(m, w, r, r + 0.055, s, dusty(second * 0.9, 0.8, 0.8), flare=0.035, lip=0.010, mat=LACQUER, deep=0.30)
        # the rail the sliding door runs on, sill, handles, moulding
        S.band(m, DARK, *sorted((S.side(-0.90, 1.075, s)[0], S.side(-2.02, 1.075, s)[0])), 1.075, 0.022, (0.01, 0.01, 0.01), out=0.001, skirt=0)
        S.band(m, PAINT, *sorted((S.side(1.02, 0.44, s)[0], S.side(-0.98, 0.44, s)[0])), 0.445, 0.07, (0.04, 0.04, 0.042), out=0.012, skirt=0.03)
        handle(m, S, 0.76, 1.03, s, SILVER, CHROME)
        handle(m, S, 0.44, 1.03, s, SILVER, CHROME)
        c = S.at(*S.side(zf(1.2) - 0.18, 1.24, s))
        mirror(m, (s * (S.hw + 0.105), 1.29, c[2] + 0.03), s, 0.19, 0.20, arm=((0, -0.10, 0.0),))
        wheel(m, r, 0.20, (s * 0.815, r, za), s, rim='cap')
        wheel(m, r, 0.20, (s * 0.815, r, zb), s, rim='cap')
        crown_words(m, words, (s * (float(S.section(0.95)[0]) + 0.004), 0.955, -0.24), 1.02, 0.10, second, s * math.pi / 2)
        # headlamp: reflector, two lamps, turn lamp at the corner
        L = lamps[o]
        S.skin(m, CHROME, grown(L, 0.004), (0.46, 0.48, 0.51), out=-0.012, skirt=0, turn=14)
        S.ring(m, PAINT, L, 0.014, BLACK, out=0.002)
        for x, v, rr, k in ((0.66, 0.915, 0.058, 0.6), (0.80, 0.935, 0.050, 0.36)):
            q = S.front(s * x, v)
            lamp(m, S.at(*q) - S.normal(*q) * 0.016, S.normal(*q) + (0, 0, 1.6), rr, np.array((0.55, 0.51, 0.44)) * k, deep=0.004)
        q = [S.front(s * 0.90, 0.89), S.side(zf(0.98) - 0.02, 0.92, s), S.side(zf(0.98) - 0.02, 0.99, s), S.front(s * 0.90, 0.99)]
        S.skin(m, PAINT, rounded(q, 0.02), lin('#e08a28'), out=-0.004, skirt=0.005)
        S.skin(m, DARK, grown(fogs[o], 0.004), (0.01, 0.01, 0.01), out=-0.025, skirt=0, turn=30)
        q = S.front(s * 0.75, 0.58)
        lamp(m, S.at(*q) - S.normal(*q) * 0.014, (0, 0, 1), 0.04, (0.36, 0.34, 0.3))
        # tail lamp: red, amber, clear
        for a, b, mat, c in ((0.84, 1.03, GLOW_RED, (0.42, 0.26, 0.25)), (1.04, 1.18, PAINT, lin('#d9791f')), (1.19, 1.34, GLOW_RED, (0.30, 0.2, 0.2))):
            S.skin(m, mat, S.shape('rear', [(s * 0.788, a), (s * 0.918, a), (s * 0.912, b), (s * 0.780, b)], 0.02), c, out=0.002, skirt=0.014, turn=14)
    S.roof(m, LACQUER, upper)
    S.skin(m, GLASS, grown(screen, 0.006), glass, out=-0.006, skirt=0)
    S.ring(m, PAINT, screen, 0.034, BLACK, out=0.002)
    S.skin(m, GLASS, grown(hatch_glass, 0.006), glass, out=-0.006, skirt=0)
    S.ring(m, PAINT, hatch_glass, 0.034, BLACK, out=0.002)
    wiper(m, S, -0.62, 1.195, -0.20, 1.26)
    wiper(m, S, 0.02, 1.195, 0.44, 1.26)
    for q, n in ((mouth, 2), (intake, 3)):
        S.skin(m, DARK, grown(q, 0.004), (0.008, 0.008, 0.009), out=-0.03, skirt=0, turn=25)
        P = np.array(q)
        for k in range(n):
            v = P[:, 1].min() + np.ptp(P[:, 1]) * (k + 0.5) / n
            S.band(m, CHROME if q is mouth else PAINT, P[:, 0].min() + 0.03, P[:, 0].max() - 0.03, v, 0.020, SILVER if q is mouth else (0.035, 0.035, 0.037), out=-0.004, skirt=0.018, turn=14)
    S.ring(m, CHROME, mouth, 0.014, SILVER, out=0.004)
    plate(m, (0, 0.725, 2.372), 'VGN 7788', w=0.36, h=0.13)
    # back bumper, plate in its hollow, handle, high stop lamp
    a, b = S.side(-2.0, 0.42, 1)[0], S.side(-2.0, 0.66, 1)[0]
    S.skin(m, LACQUER, [(a, 0.42), (2 * S.seam - a, 0.42), (2 * S.seam - b, 0.66), (b, 0.66)], dusty(second, 0.8, 0.85), out=0.045, skirt=0.055)
    q = S.at(*S.rear(0, 0.98))
    m.box(DARK, 0.52, 0.17, 0.01, (0, 0.98, q[2] - 0.002), tint=(0.02, 0.02, 0.02))
    plate(m, (0, 0.98, q[2] - 0.016), 'VGN 7788', back=True, w=0.36, h=0.13)
    m.box(CHROME, 0.60, 0.035, 0.03, (0, 1.10, q[2] - 0.004), tint=SILVER, bevel=0.01)
    q = S.at(*S.rear(0, eave - 0.02))
    m.box(GLOW_RED, 0.30, 0.03, 0.02, (0, eave - 0.02, q[2] - 0.004), tint=(0.3, 0.2, 0.2))
    # what shows underneath
    m.box(PAINT, 1.30, 0.10, 4.2, (0, 0.36, 0), tint=(0.015, 0.015, 0.016))
    for z in (za, zb):
        m.tube(METAL, [(-0.75, r, z), (0.75, r, z)], 0.04, 7, (0.045, 0.042, 0.04))
    m.tube(METAL, [(-0.45, 0.27, -0.6), (-0.48, 0.26, -1.9), (-0.48, 0.28, -2.42)], 0.028, 8, (0.2, 0.18, 0.17))
    for x in (-0.55, 0.55):                                                                 # gutters along the roof
        m.box(LACQUER, 0.025, 0.012, 2.9, (x, S.section(S.top)[3] + 0.033, -0.75), tint=paint * 0.8, bevel=0.005)


def barge(m, hull='#4c5a60', wood='dark_timber'):
    """A steel canal lighter, 3.4 x 1.6 x 10 m: raked ends, rubbing strakes, hatch boards, a low wheelhouse aft."""
    steel, red, deck = lin(hull), lin('#7a2c20'), lin('#5b5f58')
    # half the hull's section at stations along it: width at the bilge and at the deck, height of the keel and of the deck
    Z = np.array([-5.0, -4.7, -4.2, -3.4, -2.0, 0.0, 2.0, 3.2, 4.0, 4.6, 5.0])
    top = np.interp(Z, [-5, -4.2, -2, 0, 2, 4, 5], [1.25, 1.42, 1.58, 1.62, 1.60, 1.42, 1.02])
    low = np.interp(Z, [-5, -4.2, -3.4, 3.2, 4.2, 5], [1.05, 1.25, 1.42, 1.42, 1.12, 0.62])
    keel = np.interp(Z, [-5, -4.7, -4.2, -3.4, 3.2, 4.0, 4.6, 5], [0.62, 0.40, 0.16, 0.0, 0.0, 0.16, 0.42, 0.68])
    sheer = 0.86 + 0.14 * (np.abs(Z) / 5) ** 2.2 + 0.05 * np.clip(Z / 5, 0, 1) ** 2
    prof = []
    for t, b, k, h in zip(top, low, keel, sheer):
        side = [(0, k), (b * 0.7, k), (b * 0.90, k + 0.03), (b * 0.98, k + 0.10), *[(b + (t - b) * f, k + 0.10 + (h - k - 0.10) * f) for f in ((max(k + 0.11, 0.36) - k - 0.10) / (h - k - 0.10), (max(k + 0.11, 0.36) - k - 0.095) / (h - k - 0.10))], (b + (t - b) * 0.7, k + 0.10 + (h - k - 0.10) * 0.7), (t, h)]
        prof.append(side)
    prof = np.array(prof)
    n = prof.shape[1]
    for s in (-1, 1):
        v = np.array([(s * x, y, z) for z, p in zip(Z, prof) for x, y in p])
        f = [(j * n + i, (j + 1) * n + i, (j + 1) * n + i + 1, j * n + i + 1) for j in range(len(Z) - 1) for i in range(n - 1)]
        rust = noise(v, 1.7) * np.clip(1.1 - v[:, 1], 0, 1)
        water = (v[:, 1] < 0.3625).astype(float)[:, None]
        c = steel * (1 - rust[:, None] * 0.55) + lin('#6d3b29') * rust[:, None] * 0.55
        m.add(LACQUER, v, f if s < 0 else [q[::-1] for q in f], tint=c * (1 - water) + red * water * (0.7 + 0.3 * noise(v, 3)[:, None]), smooth=True)
        # rubbing strakes and the rail along the deck's edge
        for h, r in ((0.98, 0.055), (0.62, 0.04)):
            P = []
            for j, z in enumerate(Z):
                y = prof[j, 3, 1] + (prof[j, -1, 1] - prof[j, 3, 1]) * h
                P.append((s * (np.interp(y, prof[j, 3:, 1], prof[j, 3:, 0]) + 0.01), y, z))
            m.tube(METAL, P, r, 7, np.array((0.09, 0.075, 0.065)))
        P = [(s * (t - 0.05), h + 0.11, z) for t, h, z in zip(top, sheer, Z)]
        m.tube(METAL, P, 0.022, 6, steel * 0.8)
        for p in P[1:-1]:
            m.tube(METAL, [(p[0], p[1] - 0.12, p[2]), p], 0.014, 5, steel * 0.7)
        for z in (-4.2, -1.2, 1.6, 4.1):                                                    # bollards
            x, h = np.interp(z, Z, top) - 0.20, np.interp(z, Z, sheer)
            for q in (-0.13, 0.13):
                m.lathe(METAL, [(0.055, 0), (0.05, 0.17), (0.075, 0.19), (0.07, 0.22), (0.0, 0.225)], 10, (s * x, h, z + q), I3, (0.05, 0.05, 0.052), caps=(False, False))
            m.box(METAL, 0.16, 0.025, 0.42, (s * x, h + 0.01, z), tint=(0.05, 0.05, 0.052))
        for z in (-3.3, -1.7, 0.1, 1.9, 3.4):                                               # old tyres as fenders, on their ropes
            x, h = np.interp(z, Z, top), np.interp(z, Z, sheer)
            at = (s * (x + 0.075), h - 0.42, z)
            a = np.linspace(0, 2 * math.pi, 9)[:-1]
            m.lathe(RUBBER, [(0.17, -0.07), (0.27, -0.085), (0.31, -0.05), (0.32, 0.0), (0.31, 0.05), (0.27, 0.085), (0.17, 0.07), (0.155, 0.0), (0.17, -0.07)], 18, at, _lie(s), (0.026, 0.026, 0.027), caps=(False, False))
            for q in (-0.05, 0.05):
                m.tube(PAINT, [(s * (x - 0.05), h + 0.10, z + q), (s * (x + 0.09), h - 0.02, z + q), (s * (x + 0.09), h - 0.16, z + q)], 0.012, 5, lin('#a08a5c'))
    for end in (0, -1):                                                                     # the flat ends
        p = prof[end]
        v = [(x, y, Z[end]) for x, y in p] + [(-x, y, Z[end]) for x, y in p[::-1]]
        m.add(LACQUER, v, [tuple(range(len(v)))[::-1] if end == 0 else tuple(range(len(v)))], tint=steel * 0.85)
    v = [(s * t, h - 0.02, z) for t, h, z in zip(top, sheer, Z) for s in (-1, 1)]
    m.add(PAINT, v, [(2 * j, 2 * j + 2, 2 * j + 3, 2 * j + 1) for j in range(len(Z) - 1)], tint=np.array([deck * (0.6 + 0.5 * noise(p, 2.4)) for p in v]))
    # hold: coaming, boards, a tarpaulin thrown over the middle
    y = 0.86
    for s in (-1, 1):
        m.box(LACQUER, 0.05, 0.38, 5.6, (s * 1.20, y + 0.19, 0.75), tint=steel * 0.9, bevel=0.01)
        m.box(LACQUER, 2.44, 0.38, 0.05, (0, y + 0.19, 0.75 + s * 2.80), tint=steel * 0.9, bevel=0.01)
        m.tube(METAL, [(s * 1.23, y + 0.38, -2.05), (s * 1.23, y + 0.38, 3.55)], 0.03, 6, steel * 0.7)
        for z in np.linspace(-1.9, 3.4, 9):
            m.box(METAL, 0.10, 0.34, 0.02, (s * 1.26, y + 0.17, z), tint=steel * 0.7)
    for k in range(20):
        t = noise((k * 1.3, 0.2, k * 0.7), 2.0)
        m.box(wood, 2.34, 0.05, 0.27, (0.02 * math.sin(k * 5), y + 0.385 + 0.006 * math.sin(k * 3), -1.92 + k * 0.281), tint=np.array([1.45, 1.35, 1.2]) * (0.65 + 0.5 * t), uv='grain', bevel=0.008)
    nx, nz = 17, 15
    v, c = [], []
    for j in range(nz):
        for i in range(nx):
            x, z = -1.42 + 2.84 * i / (nx - 1), 0.30 + 2.6 * j / (nz - 1)
            over = max(0, abs(x) - 1.27)
            h = 0.045 + 0.10 * max(0, math.sin(z * 2.2 + 0.6)) * math.exp(-(x * 0.9) ** 2) + 0.014 * math.sin(7 * x + 3 * z) + 0.012 * math.sin(9 * z - 2 * x)
            v.append((math.copysign(min(abs(x), 1.285 + 0.012 * math.sin(z * 9)), x), y + 0.41 + h - over * 2.0, z))
            c.append(lin('#3f5f74') * (0.75 + 0.45 * noise((x, 0, z), 3.0)))
    f = [(j * nx + i, (j + 1) * nx + i, (j + 1) * nx + i + 1, j * nx + i + 1) for j in range(nz - 1) for i in range(nx - 1)]
    m.add(CLOTH, v, f, tint=np.array(c), smooth=True)
    for z in (0.75, 1.6, 2.45):
        m.tube(PAINT, [(-1.31, y + 0.28, z), (-1.27, y + 0.45, z), (0, y + 0.52 + 0.10 * max(0, math.sin(z * 2.2 + 0.6)), z), (1.27, y + 0.45, z), (1.31, y + 0.28, z)], 0.011, 5, lin('#a08a5c'))
    # wheelhouse: a real shell with panes all round
    cream, green = lin('#dcd3bd'), lin('#2f6d5f')
    S = Shell(0.98, -2.22, -4.12, [(0.88, 0.0), (1.12, 0.0), (1.40, 0.05)], [(0.88, 0.0), (1.12, 0.0), (1.40, 0.04)], [(0.88, 0.0), (1.12, 0.0), (1.40, 0.03)], roll=0.05, crown=0.035, nose=(0.22, 0.16), tail=(0.12, 0.12))
    panes = [S.shape('front', [(a, 1.12), (b, 1.12), (b * 0.97, 1.37), (a * 0.97, 1.37)], 0.03) for a, b in ((-0.80, -0.30), (-0.25, 0.25), (0.30, 0.80))]
    panes += [S.shape('side', [(a, 1.12), (b, 1.12), (b, 1.37), (a, 1.37)], 0.03, s) for s in (-1, 1) for a, b in ((-3.05, -2.50), (-3.80, -3.20))]
    for s in (-1, 1):
        half = S.half(s)
        S.skin(m, LACQUER, half, lambda p: dusty(cream, 1.25, 0.5)(p), cut=panes, turn=11)
        if INNER:
            S.skin(m, DARK, S.half(s, None, S.y1), (0.01, 0.01, 0.011), out=-0.03, skirt=0, turn=14)
        S.band(m, LACQUER, *sorted((0.0, S.side(-3.98, 0.95, s)[0])), 0.965, 0.10, green, out=0.004, skirt=0.006)
    for p in panes:
        S.skin(m, GLASS, grown(p, 0.005), (0.022, 0.03, 0.034), out=-0.007, skirt=0)
        S.ring(m, RUBBER, p, 0.02, BLACK)
    R = Shell(1.07, -2.10, -4.22, [(1.445, 0.0), (1.475, 0.0)], [(1.445, 0.0), (1.475, 0.0)], [(1.445, 0.0), (1.475, 0.0)], roll=0.03, crown=0.05, nose=(0.26, 0.20), tail=(0.16, 0.16))
    R.skin(m, LACQUER, [(-R.seam, 1.445), (R.seam, 1.445), (R.seam, R.top - 1e-3), (-R.seam, R.top - 1e-3)], green, skirt=0.06, turn=11)
    R.roof(m, LACQUER, lambda p: green * (0.75 + 0.35 * noise(p, 2.5))[..., None])
    m.tube(METAL, [(0, 1.5, -3.9), (0, 2.45, -3.9)], 0.022, 6, (0.4, 0.4, 0.4))
    m.box(METAL, 0.5, 0.02, 0.02, (0, 2.25, -3.9), tint=(0.4, 0.4, 0.4))
    m.lathe(GLOW, [(0.03, 0), (0.04, 0.03), (0.03, 0.08), (0, 0.09)], 9, (0, 2.45, -3.9), I3, (0.8, 0.75, 0.6), caps=(False, False))
    m.lathe(METAL, [(0.06, 0), (0.06, 0.42), (0.075, 0.44), (0.05, 0.50)], 10, (0.62, 1.5, -3.85), I3, (0.10, 0.08, 0.07))
    for s, z in ((-1, -2.8), (1, -3.5)):                                                    # lifebuoys on the walls
        a = np.linspace(0, 2 * math.pi, 17)
        for k in range(8):
            q = np.linspace(a[2 * k], a[2 * k + 2], 4)
            m.tube(PAINT, [(s * 1.035, 1.04 + 0.13 * math.sin(b), z + 0.13 * math.cos(b)) for b in q], 0.032, 7, lin('#d9622a' if k % 2 else '#e8e2d2'))
    # coils of rope and the anchor on the fore deck
    h = np.interp(4.2, Z, sheer)
    for k in range(4):
        a = np.linspace(0, 2 * math.pi, 15)
        m.tube(PAINT, [(0.62 + (0.24 - 0.02 * k) * math.cos(b), h + 0.02 + 0.035 * k, 4.05 + (0.24 - 0.02 * k) * math.sin(b)) for b in a], 0.022, 5, lin('#a08a5c') * (0.8 + 0.1 * k))
    m.lathe(METAL, [(0.0, -0.22), (0.13, -0.22), (0.13, -0.17), (0.07, -0.15), (0.07, 0.15), (0.13, 0.17), (0.13, 0.22), (0.0, 0.22)], 12, (-0.25, h + 0.17, 4.15), _lie(1), (0.09, 0.085, 0.08), caps=(False, False))
    for s in (-1, 1):
        m.box(METAL, 0.05, 0.30, 0.22, (-0.25 + s * 0.25, h + 0.13, 4.15), tint=(0.07, 0.07, 0.07), bevel=0.02)
    # rudder and post
    m.box(METAL, 0.05, 0.62, 0.42, (0, 0.42, -5.12), tint=red * 0.8, bevel=0.015)
    m.tube(METAL, [(0, 0.15, -4.98), (0, 1.12, -4.92)], 0.03, 7, (0.08, 0.08, 0.08))


def bus(m, colour='#b9b3a2', stripe='#2f6a5a', second='#c08a2c', words='NORTH STAR LINER', going='EVACUATION'):
    """A provincial bus, 2.5 x 3.1 x 10.5 m."""
    paint, s1, s2 = lin(colour), lin(stripe), lin(second)
    S = Shell(1.22, 5.14, -5.14, [(0.42, 0.07), (0.62, 0.0), (1.10, 0.0), (1.45, 0.03), (2.20, 0.14), (2.70, 0.26)], [(0.42, 0.03), (0.70, 0.0), (1.40, 0.0), (2.70, 0.09)], [(0.42, 0.05), (0.9, 0.0), (1.6, 0.0), (2.70, 0.13)],
              roll=0.20, crown=0.06, nose=(0.62, 0.26), tail=(0.30, 0.22))
    r, za, zb, y0, glass = 0.50, 3.15, -2.75, S.y0, (0.020, 0.026, 0.028)
    eave = S.y1 - 0.02
    low, high = dusty(paint, 1.2, 0.8), dusty(paint, 0.9, 0.4)
    screen = S.shape('front', [(-1.03, 1.42), (1.03, 1.42), (0.95, 2.36), (-0.95, 2.36)], 0.08)
    board = S.shape('front', [(-0.80, 2.42), (0.80, 2.42), (0.76, 2.66), (-0.76, 2.66)], 0.04)
    grill = S.shape('front', [(-0.62, 0.86), (0.62, 0.86), (0.66, 1.16), (-0.66, 1.16)], 0.04)
    lamps = [S.shape('front', [(q * 0.72, 0.82), (q * 1.06, 0.84), (q * 1.06, 1.08), (q * 0.72, 1.08)], 0.05) for q in (-1, 1)]
    back = S.shape('rear', [(-0.86, 1.60), (0.86, 1.60), (0.80, 2.42), (-0.80, 2.42)], 0.08)
    vents = S.shape('rear', [(-0.80, 0.72), (0.80, 0.72), (0.80, 1.24), (-0.80, 1.24)], 0.04)
    tails = [S.shape('rear', [(q * 0.92, 0.80), (q * 1.10, 0.80), (q * 1.10, 1.34), (q * 0.92, 1.34)], 0.03) for q in (-1, 1)]
    top = S.top - 1e-3
    for s in (-1, 1):
        o = (s + 1) // 2
        A = [[S.side(z, max(y, y0 - 0.02), s) for z, y in arc(w, r, r + 0.08)[:-2]] for w in (za, zb)]
        A = [a + [(a[-1][0], y0 - 0.2), (a[0][0], y0 - 0.2)] for a in A]
        wins = []
        for k in range(7):
            z1 = 4.05 - k * 1.27
            if s < 0 or k:                                                             # the door is on the right, at the front
                wins.append(S.shape('side', [(z1 - 1.17, 1.50), (z1, 1.50), (z1, 2.34), (z1 - 1.17, 2.34)], 0.07, s))
        door = S.shape('side', [(3.86, 0.46), (4.72, 0.46), (4.72, 2.36), (3.86, 2.36)], 0.05, s)
        lines = [door] if s > 0 else []
        for z in (1.9, 0.9, -0.1, -1.1):                                               # luggage doors
            lines.append(S.shape('side', [(z - 0.92, 0.52), (z, 0.52), (z, 1.06), (z - 0.92, 1.06)], 0.03, s))
        wide = lambda q: S.other(q, s)
        cut = [screen, board, grill, lamps[o], *A, *wins, wide(back), wide(vents), wide(tails[0] if s < 0 else tails[1])]
        if s > 0:
            cut += [S.shape('side', [(3.92 + q * 0.42, 0.62), (4.26 + q * 0.42, 0.62), (4.26 + q * 0.42, 2.28), (3.92 + q * 0.42, 2.28)], 0.04, s) for q in (0, 1)]
        e = S.seam * s
        for poly, tint in (([(0, y0), (e, y0), (e, 1.16), (0, 1.16)], low), ([(0, 1.16), (e, 1.16), (e, 1.28), (0, 1.28)], s1), ([(0, 1.28), (e, 1.28), (e, 1.33), (0, 1.33)], s2), ([(0, 1.33), (e, 1.33), (e, top), (0, top)], high)):
            S.skin(m, LACQUER, poly, tint, cut=cut, lines=lines, skirt=0.012)
        if INNER:
            S.skin(m, DARK, S.half(s, None, S.y1), (0.010, 0.010, 0.011), cut=A, out=-0.06, skirt=0, turn=12)
        for k, w in enumerate(cut[6:6 + len(wins)] + (cut[-2:] if s > 0 else [])):
            S.skin(m, GLASS, grown(w, 0.006), glass, out=-0.008, skirt=0)
            S.ring(m, PAINT, w, 0.032, BLACK, out=0.003)
        for k in range(7):                                                             # the bar where a window slides
            z1 = 4.05 - k * 1.27
            if s < 0 or k:
                S.band(m, METAL, *sorted((S.side(z1 - 0.02, 1.95, s)[0], S.side(z1 - 1.15, 1.95, s)[0])), 1.96, 0.025, (0.3, 0.3, 0.31), out=0.002)
        for w in (za, zb):
            S.arch(m, w, r, r + 0.08, s, dusty(paint * 0.8, 1.1, 0.8), flare=0.03, lip=0.012, mat=LACQUER, deep=0.42)
        wheel(m, r, 0.26, (s * 1.05, r, za), s)
        wheel(m, r, 0.26, (s * 1.07, r, zb), s, rim='dual')
        mirror(m, (s * 1.33, 2.05, 5.12), s, 0.42, 0.2, arm=((0, 0.24, -0.06),))
        S.skin(m, DARK, grown(lamps[o], 0.004), (0.02, 0.02, 0.021), out=-0.02, skirt=0, turn=20)
        for x in (0.80, 0.97):
            q = S.front(s * x, 0.95)
            lamp(m, S.at(*q) - S.normal(*q) * 0.012, S.normal(*q) + (0, 0, 1), 0.075, (0.28, 0.26, 0.22))
        T = tails[0] if s < 0 else tails[1]
        S.skin(m, GLOW_RED, T, (0.36, 0.22, 0.21), out=0.004, skirt=0.012, turn=16)
        x = float(S.section(1.1)[0])
        crown_words(m, words, (s * (x + 0.006), 0.80, 0.42), 2.9, 0.27, s1, s * math.pi / 2)
    S.roof(m, LACQUER, high)
    for w, n in ((screen, 'front'), (back, 'rear')):
        S.skin(m, GLASS, grown(w, 0.006), glass, out=-0.008, skirt=0)
        S.ring(m, PAINT, w, 0.045, BLACK, out=0.003)
    S.skin(m, PAINT, S.shape('front', [(-0.03, 1.42), (0.03, 1.42), (0.03, 2.36), (-0.03, 2.36)], 0.0), BLACK, out=0.004, skirt=0.01)
    S.skin(m, DARK, grown(board, 0.004), (0.012, 0.012, 0.012), out=-0.01, skirt=0)
    q = S.at(*S.front(0, 2.54))
    crown_words(m, going, (0, 2.54, q[2] + 0.02), 1.35, 0.15, lin('#d9a23a'))
    for g, n in ((grill, 5), (vents, 8)):
        S.skin(m, DARK, grown(g, 0.004), (0.008, 0.008, 0.009), out=-0.03, skirt=0, turn=25)
        P = np.array(g)
        for k in range(n):
            v = P[:, 1].min() + np.ptp(P[:, 1]) * (k + 0.5) / n
            S.band(m, METAL, P[:, 0].min() + 0.03, P[:, 0].max() - 0.03, v, 0.026, (0.25, 0.25, 0.26), out=-0.004, skirt=0.018, turn=14)
    wiper(m, S, -0.7, 1.40, -0.12, 1.50)
    wiper(m, S, 0.2, 1.40, 0.78, 1.50)
    bumper(m, 1.23, 5.24, 0.40, 0.72, (0.16, 0.16, 0.165), nose=(0.62, 0.26), plate_words='LRT 4410', lamps=False)
    m.box(PAINT, 2.36, 0.26, 0.14, (0, 0.55, -5.17), tint=(0.12, 0.12, 0.125), bevel=0.04)
    plate(m, (0, 0.60, -5.25), 'LRT 4410', back=True)
    m.box(PAINT, 1.7, 0.10, 9.6, (0, 0.44, 0), tint=(0.015, 0.015, 0.016))
    for z in (za, zb):
        m.tube(METAL, [(-0.95, r, z), (0.95, r, z)], 0.06, 8, (0.045, 0.042, 0.04))
    for x in (-0.62, 0.62):                                                            # rack rails and the hatch
        m.tube(METAL, [(x, 3.02, z) for z in np.linspace(-4.2, 0.4, 5)], 0.02, 5, (0.3, 0.3, 0.31))


def gas_trailer(m, colour='#c9c6bc', band='#a8382c', words='MORNING GAS CO', warn='FLAMMABLE'):
    """A parked tank trailer, 2.4 x 3.0 x 8.0 m, on its landing legs."""
    white, red = lin(colour), lin(band)
    L, R, y = 3.62, 0.98, 1.92
    T = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)                              # a lathe lying along z
    tone = dusty(white, 1.5, 0.5)
    head = [(0.0, -L - 0.30), (R * 0.45, -L - 0.265), (R * 0.75, -L - 0.17), (R * 0.93, -L - 0.05), (R, -L + 0.08)]
    prof = head + [(R, z) for z in (-2.4, -1.2, 0.0, 1.2, 2.4)] + [(a, -b) for a, b in head[::-1]]
    m.lathe(LACQUER, prof, 32, (0, y, 0), T, tone(np.array([[0, 1.6, 0]]))[0], caps=(False, False))
    for z in (-3.0, -1.0, 1.0, 3.0):                                                    # weld bands, saddles
        m.lathe(METAL, [(R + 0.004, z - 0.035), (R + 0.014, z - 0.02), (R + 0.014, z + 0.02), (R + 0.004, z + 0.035)], 32, (0, y, 0), T, white * 0.7, caps=(False, False))
        m.box(METAL, 1.3, 0.34, 0.1, (0, y - R + 0.05, z), tint=(0.05, 0.05, 0.052))
    for s in (-1, 1):                                                                   # the stripe follows the tank
        a = np.linspace(-0.16, 0.10, 5)
        v = [(s * (R + 0.006) * math.cos(q), y + (R + 0.006) * math.sin(q), z) for z in np.linspace(-L + 0.1, L - 0.1, 5) for q in a]
        f = [(i * 5 + j, i * 5 + j + 1, i * 5 + j + 6, i * 5 + j + 5) for i in range(4) for j in range(4)]
        m.add(LACQUER, v, f if s < 0 else [q[::-1] for q in f], tint=red, smooth=True)
        lift = 0.36
        crown_words(m, words, (s * (R * math.cos(lift) + 0.095), y + R * math.sin(lift), 0.35), 3.6, 0.32, red, s * math.pi / 2)
        m.push(s * (R + 0.03), y - 0.42, -2.3, s * math.pi / 2)
        q = [(0, 0.26), (0.26, 0), (0, -0.26), (-0.26, 0)]
        m.add(PAINT, [(a * 1.12, b * 1.12, 0) for a, b in q], [(3, 2, 1, 0)], tint=lin('#e6e2d6'))
        m.add(PAINT, [(a, b, 0.004) for a, b in q], [(3, 2, 1, 0)], tint=red)
        m.pop()
        crown_words(m, warn, (s * (R + 0.036), y - 0.42, -2.3), 0.36, 0.07, lin('#f0ece0'), s * math.pi / 2)
        m.box(METAL, 0.12, 0.26, 7.3, (s * 0.46, 0.86, -0.05), tint=(0.045, 0.045, 0.047))
        # landing legs
        m.box(METAL, 0.14, 0.80, 0.14, (s * 0.72, 0.52, 2.1), tint=(0.12, 0.12, 0.122))
        m.box(METAL, 0.10, 0.5, 0.10, (s * 0.72, 0.28, 2.1), tint=(0.25, 0.25, 0.26))
        m.box(METAL, 0.36, 0.04, 0.32, (s * 0.72, 0.02, 2.1), tint=(0.10, 0.10, 0.10))
        for z in (-1.75, -2.85):
            wheel(m, 0.48, 0.25, (s * 1.02, 0.48, z), s, rim='dual')
            if getattr(m, 'level', 0) == 0:
                wheel(m, 0.48, 0.25, (s * 0.74, 0.48, z), -s, rim='inner', sides=16)
        a = np.linspace(0.1, math.pi - 0.1, 9)
        for z in (-1.75, -2.85):
            v = [(s * x, 0.48 + 0.56 * math.sin(q), z + 0.55 * math.cos(q)) for q in a for x in (0.6, 1.18)]
            f = [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(8)]
            for g in (f, [q[::-1] for q in f]):
                m.add(PAINT, v, g, tint=(0.05, 0.05, 0.052), smooth=True)
        m.box(RUBBER, 0.5, 0.46, 0.014, (s * 0.88, 0.45, -3.52), tint=(0.02, 0.02, 0.021))
        tail_lamp(m, (s * 0.86, 0.86, -3.86))
        for z in np.linspace(-1.0, 3.3, 6):
            m.box(PAINT, 0.02, 0.06, 0.3, (s * 0.53, 0.93, z), tint=lin('#c8322a' if round(z * 7) % 2 else '#e6e0d0'))
        m.tube(METAL, [(s * 0.42, y + R + 0.02, z) for z in np.linspace(-2.9, 2.9, 7)], 0.018, 5, (0.3, 0.3, 0.31))
    m.box(METAL, 1.9, 0.14, 0.12, (0, 0.72, -3.84), tint=(0.14, 0.14, 0.145), bevel=0.02)
    plate(m, (0, 0.72, -3.92), 'TRL 1186', back=True)
    for z in (-1.75, -2.85):
        m.tube(METAL, [(-0.95, 0.48, z), (0.95, 0.48, z)], 0.07, 8, (0.045, 0.042, 0.04))
    m.box(METAL, 1.2, 0.08, 1.5, (0, 0.98, 3.0), tint=(0.06, 0.055, 0.05))                 # the plate that rides on a tractor
    m.lathe(METAL, [(0.05, 0.72), (0.05, 0.96)], 10, (0, 0, 3.1), I3, (0.2, 0.2, 0.2))
    # man lid, valves, ladder at the tail, valve box
    for z in (0.0, 1.5):
        m.lathe(METAL, [(0.24, 0.0), (0.24, 0.10), (0.28, 0.10), (0.28, 0.13), (0.05, 0.16), (0.0, 0.16)], 16, (0, y + R - 0.03, z), I3, white * 0.6, caps=(False, False))
    for x in (-0.24, 0.24):
        m.tube(METAL, [(x, 0.8, -L - 0.36), (x, y + 0.55, -L - 0.33), (x, y + R + 0.04, -L + 0.1)], 0.02, 6, (0.35, 0.35, 0.36))
    for k in range(8):
        m.tube(METAL, [(-0.24, 0.95 + k * 0.2, -L - 0.355), (0.24, 0.95 + k * 0.2, -L - 0.355)], 0.013, 5, (0.35, 0.35, 0.36))
    m.box(METAL, 0.8, 0.5, 0.5, (0.62, 0.92, 0.6), tint=white * 0.6, bevel=0.02)
    for k in range(3):
        m.lathe(METAL, [(0.05, 0), (0.05, 0.1), (0.075, 0.1), (0.075, 0.16), (0.0, 0.17)], 10, (1.02, 0.86, 0.42 + k * 0.18), _lie(1), (0.42, 0.30, 0.12), caps=(False, False))
    m.box(PAINT, 0.42, 0.42, 0.03, (0.0, 1.92, -L - 0.34), tint=red)
    crown_words(m, 'NO FIRE', (0, 1.92, -L - 0.358), 0.36, 0.09, lin('#f0ece0'), math.pi)
