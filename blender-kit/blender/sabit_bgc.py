"""SABIT: Bonifacio Global City. Granite pavements, two floors of lit shops, office and flat towers over them, murals, a bowl with a fountain.

    python sabit_bgc.py --props all DIR
    python sabit_bgc.py --block NAME DIR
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
import sabit_vehicles as sv  # noqa: E402
import sabit_wild as w  # noqa: E402
from sabit_malls import METAL, PAINT, CLOTH, GLASS, GLOW, WATER, DARK, RUBBER, LEAF, BLACK, WHITE, STEEL, WARM, COOL, block3, coarse, lin, rnd, rod, quad, flat  # noqa: E402

PAVER, ASPHALT, TOWER, MURAL, LAWN, STONE, SLAT = 'granite_paver', 'city_asphalt', 'curtain_glass', 'mural_paint', 'promenade_lawn', 'stucco_cream', 'timber_slat'
SMALL, LARGE = (TOWER, SLAT), (ml.SHOPS,)
TILE = ml.tiles(PAVER, ASPHALT, TOWER, MURAL, LAWN, STONE, SLAT, LEAF)
PODIUM, FLOOR = 8.4, 3.9
PALE = np.array((0.90, 0.90, 0.89))
BRONZE = np.array((0.10, 0.085, 0.07))
STYLE = dict(sparse=True, wall='pale_concrete', storey=4.2, floors=2, roofed=False, lid=99, ground=PAVER, ground_tint=np.array((1.0, 1.0, 1.0)), side=STONE, side_tint=PALE, band=STONE, band_tint=PALE,
             pier=STONE, pier_tint=PALE * 0.92, skirt=PAINT, skirt_tint=(0.10, 0.10, 0.10), edge=np.array((0.60, 0.60, 0.58)), bar=BRONZE, wood=SLAT, wood_tint=(1, 1, 1), sign_mat=METAL, sign_tint=np.array((0.05, 0.05, 0.055)),
             ceil=SLAT, ceil_tint=(0.9, 0.9, 0.9), lamp=WARM, lamp_r=0.08, room=np.array((1.0, 0.92, 0.8)), rail='glass', sky_tint=(0.8, 0.9, 0.95), frame=BRONZE, light=(1.0, 0.86, 0.66), top=STONE, top_tint=(0.55, 0.55, 0.54))


def bgc_material(name):
    return ml.material(name, 'bgc')


class BgcModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return bgc_material(name)                     # looked up each time: the kit builder puts bare materials here


MODEL = 'BgcModel'


# ------------------------------------------------------------------ the street
def ground(m, items, sides, half):
    """Asphalt where cars go, granite where people walk, a kerb between them, lines and crossings."""
    L = coarse(m)
    wide = [i for i in items if i['y'] < 0]
    raised = [i for i in items if i['y'] > 0]
    road = [k for k in range(4) if sides and sides[k] == 'road']
    for i in wide:
        x0, x1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
        lanes = []
        if half[0] > 20:                                                     # the landmark: its road runs through x = -16
            lanes = [(-22, -10, -16, 16)]
        elif road:
            lanes = [(-6, 6, -6, 6)] + [[(-6, 6, -16, -6), (6, 16, -6, 6), (-6, 6, 6, 16), (-16, -6, -6, 6)][k] for k in road]
        inside = lambda x, z: any(a < x < b and c < z < d for a, b, c, d in lanes)
        cuts = lambda a, b, own: sorted({a, b, *[round(v, 3) for v in own if a < v < b], *[float(v) for v in np.arange(math.ceil(a / 4) * 4, b, (4, 8, 16)[L]) if a < v < b]})
        X, Z = cuts(x0, x1, (-22, -10, -6, 6)), cuts(z0, z1, (-6, 6))
        for a, b in zip(X, X[1:]):
            for c, d in zip(Z, Z[1:]):
                tar = inside((a + b) / 2, (c + d) / 2)
                P = [(a, i['y'] + i['h'] / 2, c), (a, i['y'] + i['h'] / 2, d), (b, i['y'] + i['h'] / 2, d), (b, i['y'] + i['h'] / 2, c)]
                T = np.array([np.ones(3) * ((0.80 if tar else 0.92) + 0.10 * math.sin(p[0] * 0.61 + 2 * math.sin(p[2] * 0.37)) * (abs(p[0]) < half[0] - 0.1) * (abs(p[2]) < half[1] - 0.1)) for p in P])
                m.add(ASPHALT if tar else PAVER, P, [(0, 1, 2, 3)], tint=T, normal=(0, 1, 0))
        if L < 2:
            paint = np.array((0.52, 0.52, 0.49))
            for k in road:
                m.push(0, 0, 0, (math.pi, math.pi / 2, 0, -math.pi / 2)[k])   # the arm lies along +z
                for z in np.arange(9.0, 15.6, 2.4):
                    flat(m, PAINT, -0.06, 0.06, z, z + 1.3, 0.006, paint)
                for s in (-1, 1):
                    flat(m, PAINT, s * 5.62 - 0.05, s * 5.62 + 0.05, 8.6, 16, 0.006, np.array((0.50, 0.38, 0.08)))
                if len(road) > 2:
                    for u in np.arange(-5.2, 5.3, 1.04):                     # a zebra crossing
                        flat(m, PAINT, u - 0.26, u + 0.26, 6.3, 8.1, 0.006, paint)
                m.pop()
            if lanes and half[0] > 20:
                for z in np.arange(-15.5, 15, 2.6):
                    flat(m, PAINT, -16.06, -15.94, z, z + 1.4, 0.006, paint)
    for i in raised:
        x0, x1, z0, z1, y = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2, i['y'] + i['h'] / 2
        flat(m, PAVER, x0, x1, z0, z1, y, (0.97, 0.97, 0.97))
        for k in range(4):                                                   # the kerb stone
            f = sd.Face(i, k, half, raised)
            if f.open(0, 0.05) or f.open(f.w / 2 - 0.3, 0.05) or f.open(0.3 - f.w / 2, 0.05):
                m.push(*f.world(0, 0, 0), f.yaw)
                quad(m, PAINT, -f.w / 2, f.w / 2, 0, y, 0.0, (0.34, 0.34, 0.33))
                if L < 2:
                    flat(m, PAINT, -f.w / 2, f.w / 2, -0.16, 0.0, y + 0.004, (0.42, 0.42, 0.41))
                m.pop()


def awning(m, i):
    """The slatted canopy over the shop windows: thin steel edge, timber below, small lamps."""
    L, along = coarse(m), i['w'] > i['d']
    n, d = max(i['w'], i['d']), min(i['w'], i['d'])
    y0, y1 = i['y'] - i['h'] / 2, i['y'] + i['h'] / 2
    x0, x1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
    flat(m, SLAT, x0, x1, z0, z1, y0 + 0.02, (1.0, 1.0, 1.0), up=False)
    flat(m, PAINT, x0, x1, z0, z1, y1, (0.30, 0.30, 0.30))
    m.push(i['x'], 0, i['z'], 0 if along else math.pi / 2)
    if L < 2:
        for s in (-1, 1):
            block3(m, METAL, -n / 2, n / 2, y0, y1 + 0.03, s * d / 2 - (0.05 if s > 0 else 0), s * d / 2 + (0.05 if s < 0 else 0), BRONZE * 1.2)
        for s in (-1, 1):
            block3(m, METAL, s * n / 2 - (0.05 if s > 0 else 0), s * n / 2 + (0.05 if s < 0 else 0), y0, y1 + 0.03, -d / 2, d / 2, BRONZE * 1.2)
        k = max(2, round(n / 2.2))
        for q in range(k):
            ml.lampshade(m, (q + 0.5) * n / k - n / 2, y0 + 0.02, 0, 0.055, 1.2)
    else:
        m.box(METAL, n, i['h'], d, (0, i['y'], 0), tint=BRONZE * 1.2, skip=('-y', '+y'))
    m.pop()


# ------------------------------------------------------------------ towers
def tower(m, i, seed, half, site=False):
    """Office glass, flats with balconies, or sun blades. Its rooms are lit here and there."""
    L = coarse(m)
    x0, x1, z0, z1, y0, y1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2, i['y'] - i['h'] / 2, i['y'] + i['h'] / 2
    floors = round((y1 - max(y0, 4.4)) / FLOOR)
    low = y1 - floors * FLOOR
    kind = int(rnd(seed, 3) * 3)
    glass = np.array([(1.0, 1.0, 1.0), (0.80, 0.92, 0.90), (0.74, 0.80, 0.95), (0.98, 0.90, 0.80)][int(rnd(seed, 5) * 4)])
    frame = [PALE * 0.85, np.array((0.50, 0.48, 0.45)), np.array((0.30, 0.31, 0.32))][int(rnd(seed, 7) * 3)]
    if site:
        return skeleton(m, x0, x1, z0, z1, y0, floors, seed)
    if y0 < 1:
        lobby(m, x0, x1, z0, z1, 4.4, -1 if i['z'] > 0 else 1)
    for k in range(4):
        f = sd.Face(i, k, (999, 999), [])
        rim = abs(f.at[0]) > half[0] - 0.05 and f.n[0] or abs(f.at[2]) > half[1] - 0.05 and f.n[1]      # stands against the next block
        m.push(*f.world(0, 0, 0), f.yaw)
        W = f.w
        shift = rnd(seed, k) * 4
        a, b = shift // 1 * 0.25, (W / 7.8) + shift // 1 * 0.25
        q0 = 0 if L == 2 else 0
        m.add(TOWER, [(-W / 2, low, 0), (W / 2, low, 0), (W / 2, y1, 0), (-W / 2, y1, 0)], [(0, 1, 2, 3)], tint=glass, uv=[(a, q0), (b, q0), (b, floors / 2), (a, floors / 2)])
        if low - y0 > 0.05 and y0 > 1:
            quad(m, STONE, -W / 2, W / 2, y0, low, 0, PALE * 0.8)
        if L < 2 and not rim:
            n = max(1, round(W / 1.95))
            for q in range(floors):                                          # lit rooms
                for c in range(n):
                    if rnd(seed * 3 + k, q, c) > 0.80:
                        u = -W / 2 + (c + 0.5) * W / n
                        hue, e = (WARM if rnd(q, c) > 0.3 else COOL), 0.018 + 0.035 * rnd(q, c, 4)
                        top = low + (q + 1) * FLOOR - 0.6
                        m.add(GLOW, [(u - W / n * 0.42, top - 2.1, 0.012), (u + W / n * 0.42, top - 2.1, 0.012), (u + W / n * 0.42, top, 0.012), (u - W / n * 0.42, top, 0.012)], [(0, 1, 2, 3)], tint=np.array([hue * e * 0.35] * 2 + [hue * e * 1.8] * 2))
                        if L == 0:
                            quad(m, GLOW, u - W / n * 0.3, u + W / n * 0.3, top - 0.16, top - 0.08, 0.016, hue * e * 7)      # the lamps on its ceiling
            if kind == 0:                                                    # upright fins
                n = max(2, round(W / (2.93 if L == 0 else 5.85)))
                for c in range(n + 1):
                    u = -W / 2 + 0.05 + (W - 0.1) * c / n
                    block3(m, METAL, u - 0.05, u + 0.05, low, y1 + 1.1, 0, 0.26, frame * 0.9, skip=('-z', '-y'))
                for q in range(0, floors + 1, 3):
                    block3(m, METAL, -W / 2, W / 2, low + q * FLOOR - 0.12, low + q * FLOOR + 0.12, 0, 0.12, frame * 0.7, skip=('-z', '-x', '+x'))
            elif kind == 1:                                                  # flats: floor plates and balconies
                n = max(1, int(W / 4.2))
                for q in range(floors + 1):
                    y = low + q * FLOOR
                    block3(m, STONE, -W / 2, W / 2, y - 0.17, y + 0.17, 0, 0.16, frame, skip=('-z', '-x', '+x'))
                    if q == floors or q == 0:
                        continue
                    for c in range(n):
                        if (c + (q if rnd(seed, 9) > 0.5 else 0)) % 2 and n > 1:
                            continue
                        u, h = -W / 2 + (c + 0.5) * W / n, min(1.5, W / n / 2 - 0.2)
                        block3(m, STONE, u - h, u + h, y - 0.12, y + 0.08, 0.16, 1.25, frame, skip=('-z',))
                        if L == 0:
                            quad(m, GLASS, u - h, u + h, y + 0.1, y + 1.05, 1.2, (0.7, 0.85, 0.86))
                            block3(m, METAL, u - h, u + h, y + 1.05, y + 1.1, 1.17, 1.23, STEEL, skip=('-y',))
                            for s in (-1, 1):
                                block3(m, METAL, u + s * h - 0.02, u + s * h + 0.02, y + 1.05, y + 1.1, 0.1, 1.2, STEEL, skip=('-y', '-z', '+z'))
                                block3(m, METAL, u + s * h - 0.02, u + s * h + 0.02, y + 0.08, y + 1.05, 1.17, 1.23, STEEL, skip=('-y', '+y'))
                for s in (-1, 1):
                    block3(m, STONE, s * W / 2 - (0.5 if s > 0 else 0), s * W / 2 + (0.5 if s < 0 else 0), low, y1, 0, 0.17, frame, skip=('-z', '-y', '+y'))
            else:                                                            # sun blades
                for q in range(floors):
                    for h in (0.55, 3.35) if L == 0 else (3.35,):
                        block3(m, METAL, -W / 2, W / 2, low + q * FLOOR + h, low + q * FLOOR + h + 0.07, 0, 0.42, frame, skip=('-z',))
                u = (rnd(seed, 11) - 0.5) * W * 0.5
                block3(m, PAINT, u - 0.7, u + 0.7, low, y1 + 1.4, 0, 0.46, lin(('#c0582c', '#2f6f78', '#d8a53a')[int(rnd(seed, 13) * 3)]) * 0.8, skip=('-z', '-y'))
        block3(m, STONE, -W / 2, W / 2, y1, y1 + 0.9, -0.25, 0.05, frame, skip=('-y',))
        m.pop()
    flat(m, STONE, x0, x1, z0, z1, y1, (0.5, 0.5, 0.5))
    if L < 2:                                                                # the plant room and a red lamp
        cx, cz, a, b = i['x'], i['z'], i['w'] * 0.28, i['d'] * 0.28
        block3(m, STONE, cx - a, cx + a, y1, y1 + 2.8, cz - b, cz + b, frame * 0.8, skip=('-y',))
        rod(m, (cx, y1 + 2.8, cz), (cx, y1 + 6.5, cz), 0.05, STEEL)
        m.lathe(GLOW, [(0, -0.12), (0.12, 0), (0, 0.12)], 8, (cx, y1 + 6.55, cz), tint=(1.3, 0.05, 0.03))


def lobby(m, x0, x1, z0, z1, h, d):
    """The foot of an office tower: a tall lit hall behind glass. d: the way it faces along z."""
    m.push((x0 + x1) / 2, 0, z1 if d > 0 else z0, 0 if d > 0 else math.pi)
    W, D = (x1 - x0) / 2, 2.6
    quad(m, SLAT, -W, W, 0.0, h, -D, (0.9, 0.9, 0.9))
    quad(m, GLOW, -W, W, h - 0.5, h - 0.34, -D + 0.02, WARM * 1.1)
    flat(m, PAVER, -W, W, -D, 0, 0.03, (1.0, 1.0, 1.0))
    flat(m, GLOW, -W, W, -D, 0, h - 0.05, WARM * 0.35, up=False)
    for s in (-1, 1):
        m.add(STONE, [(s * (W - 0.05), 0, -0.02), (s * (W - 0.05), 0, -D), (s * (W - 0.05), h, -D), (s * (W - 0.05), h, -0.02)], [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)], tint=PALE)
    if coarse(m) < 2:
        block3(m, STONE, -1.4, 1.4, 0.03, 1.1, -D + 0.3, -D + 1.0, PALE * 0.6, bevel=0.02)       # the desk
        block3(m, SLAT, -1.5, 1.5, 1.1, 1.16, -D + 0.25, -D + 1.05, (0.8, 0.8, 0.8))
        X, Y, a, b = STYLE_SIGN()
        ml.picture(m, -2.4, 2.4, 2.3, 2.3 + 4.8 * 112 / 1024, -D + 0.05, (X, Y, a, b), (0.9,) * 3)
        n = max(2, round(2 * W / 2.0))
        for q in range(n + 1):
            u = -W + 0.04 + (2 * W - 0.08) * q / n
            block3(m, METAL, u - 0.035, u + 0.035, 0, h, -0.08, 0.06, BRONZE, skip=('-y', '+y'))
        block3(m, METAL, -W, W, 2.5, 2.58, -0.06, 0.05, BRONZE, skip=('-x', '+x'))
        block3(m, METAL, -W, W, 0, 0.1, -0.06, 0.06, BRONZE, skip=('-y', '-x', '+x'))
    quad(m, GLASS, -W, W, 0.1, h, 0.0, (0.75, 0.86, 0.86))
    m.pop()
    m.push((x0 + x1) / 2, 0, (z0 + z1) / 2)                                   # its ends, in stone
    for s in (-1, 1):
        m.push(s * W, 0, 0, s * math.pi / 2)
        quad(m, STONE, -(z1 - z0) / 2, (z1 - z0) / 2, 0, h, 0.0, PALE)
        m.pop()
    m.pop()


def STYLE_SIGN():
    return globals()['WHERE']['signs']['hall_2']


def skeleton(m, x0, x1, z0, z1, y0, floors, seed):
    """A tower that is being built: floor plates, columns, a green net, and a crane over it."""
    L = coarse(m)
    raw, W, D = np.array((0.62, 0.61, 0.58)), x1 - x0, z1 - z0
    nx, nz = max(1, round(W / 4)), max(1, round(D / 4))
    flat(m, STONE, x0, x1, z0, z1, y0 + 0.01, raw * 0.7)
    for q in range(1, floors + 1):
        y = y0 + q * FLOOR
        block3(m, STONE, x0, x1, y - 0.24, y, z0, z1, raw)
        if L < 2 and q > floors - 3:                                         # guard rails near the top
            for zz in (z0 + 0.05, z1 - 0.05):
                rod(m, (x0, y + 1.0, zz), (x1, y + 1.0, zz), 0.03, lin('#d8a62a'), 5)
            for xx in (x0 + 0.05, x1 - 0.05):
                rod(m, (xx, y + 1.0, z0), (xx, y + 1.0, z1), 0.03, lin('#d8a62a'), 5)
    for a in range(nx + 1):
        for b in range(nz + 1):
            if a in (0, nx) or b in (0, nz) or L == 0:
                x, z = x0 + 0.3 + (W - 0.6) * a / nx, z0 + 0.3 + (D - 0.6) * b / nz
                m.box(STONE, 0.5, floors * FLOOR, 0.5, (x, y0 + floors * FLOOR / 2, z), tint=raw * 0.92, skip=('-y', '+y'))
                if L == 0:
                    for s in ((-0.15, -0.15), (0.15, 0.15), (-0.15, 0.15), (0.15, -0.15)):
                        rod(m, (x + s[0], y0 + floors * FLOOR, z + s[1]), (x + s[0], y0 + floors * FLOOR + 1.2, z + s[1]), 0.016, (0.16, 0.07, 0.04), 4)
    core = (x0 + W * 0.35, x0 + W * 0.65, z0 + D * 0.35, z0 + D * 0.65)
    block3(m, STONE, core[0], core[1], y0, y0 + floors * FLOOR + 2.4, core[2], core[3], raw * 0.85, skip=('-y',))
    net = lin('#2f7a4c') * 0.7
    top = y0 + (floors - 2) * FLOOR
    for (ax, az), (bx, bz), (ox, oz) in (((x0, z1), (x1, z1), (0, 1)), ((x1, z1), (x1, z0), (1, 0)), ((x1, z0), (x0, z0), (0, -1)), ((x0, z0), (x0, z1), (-1, 0))):
        k = (20, 6, 1)[L]
        T = np.linspace(0, 1, k + 1)
        H = np.linspace(y0 + 0.2, top, (floors - 2 if L == 0 else 2) + 1)
        v = [(ax + (bx - ax) * t + ox * (0.28 + 0.10 * math.sin(i * 2.1 + j)), h, az + (bz - az) * t + oz * (0.28 + 0.10 * math.sin(i * 2.1 + j))) for j, h in enumerate(H) for i, t in enumerate(T)]
        F = [(j * (k + 1) + i, j * (k + 1) + i + 1, (j + 1) * (k + 1) + i + 1, (j + 1) * (k + 1) + i) for j in range(len(H) - 1) for i in range(k) if L == 2 or rnd(seed, i // 4 + int(ax), j + int(az)) > 0.10]
        shade = np.array([net * (0.85 + 0.30 * math.sin((i % (k + 1)) * 2.1 + i // (k + 1) + 0.8) + 0.10 * rnd(i, seed)) for i in range(len(v))])
        m.add(CLOTH, v, F, tint=shade)
        m.add(CLOTH, v, [q[::-1] for q in F], tint=shade * 0.6)
    # the crane
    c, base, high = lin('#d9a62e'), y0 + floors * FLOOR, y0 + floors * FLOOR + 15
    X, Z = x0 + W * 0.2, z0 + D * 0.2
    e = 0.7
    for sx in (-e, e):
        for sz in (-e, e):
            m.box(PAINT, 0.14, high - base, 0.14, (X + sx, (base + high) / 2, Z + sz), tint=c, skip=('-y',))
    if L < 2:
        n = 10 if L == 0 else 5
        for q in range(n):
            a, b = base + (high - base) * q / n, base + (high - base) * (q + 1) / n
            for p, r_ in (((-e, -e), (e, -e)), ((e, -e), (e, e)), ((e, e), (-e, e)), ((-e, e), (-e, -e))):
                rod(m, (X + p[0], a, Z + p[1]), (X + r_[0], b, Z + r_[1]), 0.045, c, 4, PAINT)
    m.push(X, high, Z, 0.6 + seed % 5)
    m.box(PAINT, 1.5, 1.8, 1.6, (1.0, -0.6, 0.6), tint=WHITE, bevel=0.05)
    m.box(DARK, 1.3, 0.8, 0.02, (1.0, -0.4, 1.41), tint=(0.03, 0.04, 0.05))
    for z in (-0.5, 0.5):                                                    # the arm and its counterweight
        m.box(PAINT, 0.12, 0.12, 33, (z, 0.5, 9), tint=c)
    m.box(PAINT, 0.12, 0.12, 24, (0, 1.6, 13), tint=c)
    if L < 2:
        n = 16 if L == 0 else 8
        for q in range(n):
            a, b = 1.2 + 23 * q / n, 1.2 + 23 * (q + 0.5) / n
            for s in (-0.5, 0.5):
                rod(m, (s, 0.5, a), (0, 1.6, b), 0.035, c, 4, PAINT)
                rod(m, (0, 1.6, b), (s, 0.5, a + 23 / n), 0.035, c, 4, PAINT)
        rod(m, (0, 0.5, 0), (0, 5.2, 0), 0.10, c, 5, PAINT)
        rod(m, (0, 5.2, 0), (0, 1.6, 16), 0.03, BLACK * 3, 4)
        rod(m, (0, 5.2, 0), (0, 0.6, -7), 0.03, BLACK * 3, 4)
        rod(m, (0, 0.4, 14), (0, -7, 14), 0.02, BLACK * 3, 4)
        m.box(PAINT, 0.4, 0.7, 0.3, (0, -7.2, 14), tint=lin('#c8322a'), bevel=0.03)
    m.box(STONE, 1.6, 2.2, 1.4, (0, -0.4, -6.6), tint=raw * 0.8)
    m.pop()


# ------------------------------------------------------------------ smaller things
def tree(m, x, z, h, seed, bed=True):
    """A rain tree kept small: one trunk, a wide flat crown, a square of soil with a steel edge."""
    r, L = np.random.default_rng(int(abs(seed) * 100) + 3), coarse(m)
    bark = np.array((0.11, 0.085, 0.06))
    m.push(x, 0, z, r.random() * 6)
    m.tube(PAINT, [(0, -0.05, 0), (0.05, h * 0.25, 0.03), (-0.04, h * 0.5, 0.02), (0.02, h * 0.78, 0)], 0.13, (8, 5, 3)[L], bark)
    for i in range((6, 4, 0)[L]):
        a = i * 2.4 + r.random()
        c, s = math.cos(a), math.sin(a)
        m.tube(PAINT, [(0, h * (0.5 + 0.04 * i), 0), (c * 0.7, h * 0.74, s * 0.7), (c * 1.5, h * 0.92, s * 1.5)], 0.045, (5, 3, 3)[L], bark)
    green = lin(('#4c7f3a', '#5a8a36', '#3f7440')[int(r.integers(3))]) * 2.0
    for i in range(6):
        a = i * 2.4 + 0.4
        m.leaves(math.cos(a) * 1.15, h * (0.97 + 0.06 * (i % 3)), math.sin(a) * 1.15, 1.05, 0.55, 62, green, i + seed)
    m.leaves(0, h * 1.13, 0, 1.25, 0.6, 70, green, seed)
    m.pop()
    if bed and L < 2:
        flat(m, PAINT, x - 0.62, x + 0.62, z - 0.62, z + 0.62, 0.15, (0.05, 0.036, 0.024))
        for s in (-1, 1):
            block3(m, METAL, x - 0.66, x + 0.66, 0.12, 0.18, z + s * 0.64 - 0.02, z + s * 0.64 + 0.02, BRONZE)
            block3(m, METAL, x + s * 0.64 - 0.02, x + s * 0.64 + 0.02, 0.12, 0.18, z - 0.66, z + 0.66, BRONZE)


def lamp_post(m, i):
    """7 m of dark steel with two flat lamps."""
    top, x, z = i['y'] + i['h'] / 2, i['x'], i['z']
    m.push(x, 0, z, math.pi / 4)
    m.lathe(METAL, [(0.16, 0), (0.16, 0.5), (0.09, 0.56), (0.06, top)], (12, 7, 4)[coarse(m)], tint=BRONZE * 1.3)
    for s, y in ((-1, top - 0.15), (1, top - 0.9)):
        m.box(METAL, 1.2, 0.05, 0.07, (s * 0.6, y, 0), tint=BRONZE * 1.3)
        m.box(METAL, 0.75, 0.07, 0.2, (s * 1.35, y, 0), tint=BRONZE * 1.3)
        flat(m, GLOW, s * 1.35 - 0.34, s * 1.35 + 0.34, -0.08, 0.08, y - 0.037, WARM * 2.0, up=False)
    if coarse(m) < 2:
        m.push(-0.52, top - 3.6, 0)
        p_street_banner(m)
        m.pop()
    m.pop()


def bowl(m, steps, disc):
    """Rings of granite steps round a dry fountain."""
    L = coarse(m)
    for i in steps:
        top = i['y'] + i['h'] / 2
        m.push(i['x'], 0, i['z'], i['yaw'])
        a, b = i['w'] / 2, i['d'] / 2
        block3(m, PAVER, -a, a, 0, top, -b, b, (0.93, 0.93, 0.92), skip=('-y',))
        if L < 2:
            s = 1 if i['x'] * math.sin(i['yaw']) + i['z'] * math.cos(i['yaw']) < 2 * math.sin(i['yaw']) else -1     # the side that looks at the water
            z = s * (b if a > b else 0)
            if a > b:
                block3(m, PAINT, -a, a, top - 0.05, top + 0.005, *sorted((z, z - s * 0.09)), (0.5, 0.5, 0.49), skip=('-y',))
                quad_y = top - 0.075
                m.push(0, 0, z + s * 0.004, 0 if s > 0 else math.pi)
                quad(m, GLOW, -a, a, quad_y - 0.02, quad_y + 0.01, 0, WARM * 0.8)
                m.pop()
        m.pop()
    for i in disc:
        n, x, z, r = (40, 20, 12)[L], i['x'], i['z'], i['w']
        ml.annulus(m, WATER, x, z, 0, r - 0.25, 0.09, n, np.array((0.05, 0.09, 0.10)))
        ml.annulus(m, PAINT, x, z, r - 0.25, r, 0.12, n, (0.32, 0.32, 0.31))
        ml.hoop(m, PAINT, x, z, r, 0, 0.12, n, (0.26, 0.26, 0.25))
        for q in range((12, 6, 0)[L]):                                       # jets with a lamp at the foot of each
            a = q * 2 * math.pi / (12, 6, 1)[L]
            px, pz, h = x + math.sin(a) * 1.9, z + math.cos(a) * 1.9, 1.1 + 0.5 * (q % 2)
            m.lathe(METAL, [(0.07, 0.09), (0.07, 0.13), (0.03, 0.14)], 8, (px, 0, pz), tint=STEEL)
            m.lathe(GLASS, [(0.02, 0.13), (0.035, h * 0.7), (0.06, h), (0.02, h + 0.06)], 6, (px, 0, pz), tint=(0.95, 1.0, 1.0), caps=(False, False))
            m.lathe(GLOW, [(0.12, 0.10), (0.09, 0.105)], 8, (px, 0, pz), tint=COOL * 0.9)


def arch(m, beams):
    """The sculpture over the bowl: a folded band of painted steel."""
    red = lin('#c0402a') * 0.8
    L = coarse(m)
    top = max(beams, key=lambda i: i['w'])
    x0, x1, y0, y1, d = top['x'] - top['w'] / 2, top['x'] + top['w'] / 2, top['y'] - top['h'] / 2, top['y'] + top['h'] / 2, top['d'] / 2
    block3(m, PAINT, x0, x1, y0, y1, -d, d, red, bevel=0.03)
    if L < 2:
        n = 14 if L == 0 else 7
        for q in range(n):                                                   # ribs under it, each turned a little further
            t = (q + 0.5) / n
            m.push(x0 + (x1 - x0) * t, y0, 0, -0.9 + 1.8 * t)
            block3(m, PAINT, -0.05, 0.05, -0.55 - 0.5 * math.sin(t * math.pi), 0, -0.75, 0.75, red * 0.75)
            m.pop()
        for z in (-0.5, 0.5):
            block3(m, GLOW, x0 + 0.6, x1 - 0.6, y0 - 0.015, y0, z - 0.03, z + 0.03, WARM * 1.1, skip=('+y',))
    for i in beams:
        if i is not top:
            x, h = i['x'], i['y'] + i['h'] / 2
            v = [(x - 0.4, 0, -0.9), (x + 0.4, 0, -0.9), (x + 0.4, 0, 0.9), (x - 0.4, 0, 0.9), (x - 0.4, h, -0.6), (x + 0.4, h, -0.6), (x + 0.4, h, 0.6), (x - 0.4, h, 0.6)]
            m.add(PAINT, v, [(0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], tint=red)
            block3(m, METAL, x - 0.55, x + 0.55, 0, 0.05, -1.05, 1.05, BRONZE)


def lawn(m, i):
    L = coarse(m)
    x0, x1, z0, z1, y = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2, i['y'] + i['h'] / 2
    flat(m, LAWN, x0 + 0.2, x1 - 0.2, z0 + 0.2, z1 - 0.2, y, (1, 1, 1))
    for a, b, c, d in ((x0, x1, z0, z0 + 0.2), (x0, x1, z1 - 0.2, z1), (x0, x0 + 0.2, z0 + 0.2, z1 - 0.2), (x1 - 0.2, x1, z0 + 0.2, z1 - 0.2)):
        block3(m, PAINT, a, b, 0, y + 0.03, c, d, (0.40, 0.40, 0.39), skip=('-y',))
    if L == 0:                                                               # longer blades along the edge
        g = np.random.default_rng(4)
        for q in range(150):
            x, z = (g.uniform(x0 + 0.25, x1 - 0.25), (z0 + 0.3, z1 - 0.3)[q % 2]) if q % 3 else ((x0 + 0.3, x1 - 0.3)[q // 3 % 2], g.uniform(z0 + 0.3, z1 - 0.3))
            a, h = g.uniform(0, 3.1), g.uniform(0.06, 0.13)
            c, s = math.cos(a) * 0.06, math.sin(a) * 0.06
            m.add(CLOTH, [(x - c, y, z - s), (x + c, y, z + s), (x + c * 0.2 + s, y + h, z + s * 0.2)], [(0, 1, 2), (2, 1, 0)], tint=lin('#6f9a48') * g.uniform(0.5, 1.0))


def sculpture(m, items):
    """Curved painted plates in a ring on the lawn."""
    hues = [lin(c) * 0.85 for c in ('#d8582c', '#e8a23a', '#2f7f86', '#26506e', '#e6dcc6')]
    for q, i in enumerate(sorted(items, key=lambda i: math.atan2(i['x'], i['z']))):
        m.push(i['x'], 0, i['z'], i['yaw'])
        y0, y1 = i['y'] - i['h'] / 2, i['y'] + i['h'] / 2 - 0.5 * rnd(q, 2)
        long_ = i['w'] > i['d']
        a, b = (i['w'] / 2, i['d'] / 2) if long_ else (i['d'] / 2, i['w'] / 2)
        if not long_:
            m.push(0, 0, 0, math.pi / 2)
        block3(m, MURAL if q % 2 else PAINT, -a * 0.94, a * 0.94, y0, y1, -min(b, 0.09), min(b, 0.09), (1, 1, 1) if q % 2 else hues[q % 5], bevel=0.02)
        block3(m, METAL, -a, a, y0, y0 + 0.08, -b, b, BRONZE)
        if not long_:
            m.pop()
        m.pop()


def shelter(m, roof, posts):
    """A flat steel roof over the sculpture and the bus stop."""
    x0, x1, z0, z1, y0, y1 = roof['x'] - roof['w'] / 2, roof['x'] + roof['w'] / 2, roof['z'] - roof['d'] / 2, roof['z'] + roof['d'] / 2, roof['y'] - roof['h'] / 2, roof['y'] + roof['h'] / 2
    block3(m, METAL, x0, x1, y0, y1, z0, z1, BRONZE * 1.4, skip=('-y',), bevel=0.02)
    flat(m, SLAT, x0 + 0.05, x1 - 0.05, z0 + 0.05, z1 - 0.05, y0 + 0.003, (1, 1, 1), up=False)
    if coarse(m) < 2:
        for x in np.linspace(x0 + 1, x1 - 1, 4):
            ml.lampshade(m, x, y0, (z0 + z1) / 2, 0.08, 1.2)
    for p in posts:
        ml.column(m, p['x'], p['z'], p['w'], p['y'] - p['h'] / 2, p['y'] + p['h'] / 2, dict(STYLE, pier=METAL, pier_tint=BRONZE * 1.4))


def bridge(m, items):
    """The footbridge: a granite walk between glass rails, under a light steel roof."""
    L = coarse(m)
    deck = max(items, key=lambda i: i['d'] if i['h'] < 0.5 else 0)
    x0, x1, z0, z1, y0, y1 = deck['x'] - deck['w'] / 2, deck['x'] + deck['w'] / 2, deck['z'] - deck['d'] / 2, deck['z'] + deck['d'] / 2, deck['y'] - deck['h'] / 2, deck['y'] + deck['h'] / 2
    flat(m, PAVER, x0, x1, z0, z1, y1)
    flat(m, SLAT, x0, x1, z0, z1, y0, up=False)
    for s in (-1, 1):
        z = s * deck['d'] / 2
        block3(m, METAL, x0, x1, y0 - 0.22, y1 + 0.04, *sorted((z, z - s * 0.12)), WHITE * 0.8, skip=('-x', '+x'))
        ml.rail(m, dict(x=0, z=z - s * 0.05, w=x1 - x0, d=0.08, y=y1 + 0.5, h=1.0), STYLE)
        k = 8 if L < 2 else 4
        for q in range(k + 1):
            x = x0 + 0.1 + (x1 - x0 - 0.2) * q / k
            m.box(PAINT, 0.09, 2.9, 0.09, (x, y1 + 1.45, z), tint=WHITE, skip=('-y',))
            if L < 2:
                rod(m, (x, y1 + 2.3, z), (x, y1 + 2.95, z * 0.45), 0.03, WHITE, 5, PAINT)
    block3(m, PAINT, x0, x1, y1 + 2.9, y1 + 3.02, z0 - 0.35, z1 + 0.35, WHITE, skip=('-x', '+x'))
    if L < 2:
        quad(m, GLOW, x0, x1, 0, 0, 0) if False else flat(m, GLOW, x0 + 0.3, x1 - 0.3, -0.04, 0.04, y1 + 2.895, WARM * 1.3, up=False)
    for p in items:
        if p['shape'] == 'cylinder':
            ml.column(m, p['x'], p['z'], p['w'], 0, y0, dict(STYLE, pier=PAINT, pier_tint=WHITE * 0.9))


def own(m, data, items, plan):
    half = m.reach
    sides = data.get('sides') or []
    of = lambda mat: [i for i in items if i['material'] == mat]
    stone = of(PAVER)
    base = [i for i in stone if abs(i['yaw']) < 1e-6 and (i['y'] < 0 or i['h'] < 0.15)]
    ground(m, base, sides, half)
    done = {id(i) for i in base}
    steps, disc = [i for i in stone if id(i) not in done], of('fountain')
    if disc:
        bowl(m, steps, disc)
    done |= {id(i) for i in (*steps, *disc)}
    for i in of(SLAT):
        awning(m, i)
        done.add(id(i))
    T = sorted(of(TOWER), key=lambda i: -i['h'])
    for n, i in enumerate(T):
        tower(m, i, sum(map(ord, plan)) + n * 7, half, site=plan == 'dense-b' and n == 0)
        done.add(id(i))
    panels = [i for i in of('mural') if abs(i['yaw']) < 1e-6 and i['y'] > 5]
    ring = [i for i in of('mural') if i['y'] < 5]
    STYLE['low'] = lambda b, f: any(abs(i['x'] - f.at[0]) * abs(f.n[0]) + abs(i['z'] - f.at[2]) * abs(f.n[1]) < 0.15 and abs((i['x'] - b['x']) * f.n[1] + (i['z'] - b['z']) * f.n[0]) < 0.3 and (i['w'] < 0.2) == bool(f.n[0]) for i in panels)
    for n, i in enumerate(panels):                                           # painted walls
        side = i['w'] < i['d']
        L = i['d'] if side else i['w']
        # which way it looks: away from the house behind it
        house = min(of('pale_concrete'), key=lambda b: max(0, abs(b['x'] - i['x']) - b['w'] / 2) + max(0, abs(b['z'] - i['z']) - b['d'] / 2))
        yaw = (math.pi / 2 if i['x'] > house['x'] else -math.pi / 2) if side else (0 if i['z'] > house['z'] else math.pi)
        m.push(i['x'], 0, i['z'], yaw)
        u0, v0 = rnd(n, len(plan)) * 0.9, (n * 3 + len(plan)) % 2 * 0.5
        y0, y1 = 4.62, PODIUM - 0.08
        m.add(MURAL, [(-L / 2, y0, 0.06), (L / 2, y0, 0.06), (L / 2, y1, 0.06), (-L / 2, y1, 0.06)], [(0, 1, 2, 3)], uv=[(u0, v0), (u0 + L / 7.6, v0), (u0 + L / 7.6, v0 + 0.49), (u0, v0 + 0.49)])
        if coarse(m) < 2:
            block3(m, STONE, -L / 2, L / 2, PODIUM - 0.1, PODIUM + 0.02, 0, 0.14, PALE, skip=('-x', '+x'))
            for q in range(max(1, int(L / 3.4))):                            # lamps on arms that light the wall
                u = -L / 2 + (q + 0.5) * L / max(1, int(L / 3.4))
                m.tube(METAL, [(u, PODIUM - 0.05, 0.1), (u, PODIUM + 0.14, 0.45), (u, PODIUM + 0.05, 0.72)], 0.014, 4, BRONZE)
                m.box(METAL, 0.3, 0.05, 0.1, (u, PODIUM + 0.03, 0.74), tint=BRONZE)
                flat(m, GLOW, u - 0.13, u + 0.13, 0.70, 0.78, PODIUM + 0.003, WARM * 1.5, up=False)
        m.pop()
        done.add(id(i))
    if ring:
        sculpture(m, ring)
        done |= {id(i) for i in ring}
    for i in of('lawn'):
        lawn(m, i)
        done.add(id(i))
        for x, z in ((-4.6, 3.2), (4.6, -3.2)):                              # two small trees on the grass; nothing solid
            tree(m, x, z, 4.6, 2 + x, bed=False)
    steel = of('steel')
    if plan == 'high':
        bridge(m, steel)
    elif plan == 'plaza':
        shelter(m, next(i for i in steel if i['shape'] == 'box'), [i for i in steel if i['shape'] != 'box'])
    elif plan == 'landmark':
        arch(m, steel)
    else:
        for i in steel:
            if i['shape'] == 'cylinder':
                lamp_post(m, i)
    done |= {id(i) for i in steel}
    for i in of('bark'):
        tree(m, i['x'], i['z'], i['h'], rnd(i['x'], i['z']) * 50)
        done.add(id(i))
    done |= {id(i) for i in of('leaf')}
    return done


def horizon(m, k):
    """The rest of the district: glass and concrete up to 220 m, with rooms lit here and there."""
    ml.city(m, k, seed=41, grow=2.6, light=0.24)


# ------------------------------------------------------------------ props
def p_granite_bench(m):
    mp.bench(m, PAVER, (0.95, 0.95, 0.95), SLAT, (1, 1, 1))


def p_art_block(m):
    """1.8 x 1.4 x 1.4: a faceted boulder of folded steel, painted, on a low foot."""
    m.box(PAVER, 1.7, 0.16, 1.3, (0, 0.08, 0), tint=(0.8, 0.8, 0.8), bevel=0.015, skip=('-y',))
    g = np.random.default_rng(6)
    n = 7
    a = np.arange(n) / n * 2 * math.pi
    R = [[(math.cos(t) * r * 0.86 * g.uniform(0.86, 1.0), y + g.uniform(-0.07, 0.07), math.sin(t) * r * 0.64 * g.uniform(0.86, 1.0)) for t in a + s] for r, y, s in ((0.72, 0.18, 0), (1.0, 0.62, 0.4), (0.78, 1.08, 0.8))]
    top = (0.08, 1.36, -0.05)
    hues = [lin(c) for c in ('#d8582c', '#c84a28', '#e8a23a', '#2f7f86', '#26606a', '#e07a4a')]
    q = 0
    for lo, hi in ((R[0], R[1]), (R[1], R[2])):
        for i in range(n):
            j = (i + 1) % n
            for t in ((lo[i], hi[i], lo[j]), (lo[j], hi[i], hi[j])):
                m.add(PAINT, t, [(0, 1, 2)], tint=hues[q * 5 % 6] * (0.8 + 0.3 * rnd(q)))
                q += 1
    for i in range(n):
        m.add(PAINT, (R[2][i], top, R[2][(i + 1) % n]), [(0, 1, 2)], tint=hues[(i * 2 + 1) % 6])
    ps = [(R[1][i], R[1][(i + 1) % n]) for i in range(n)]
    for a_, b_ in ps:
        rod(m, a_, b_, 0.012, WHITE * 0.7, 5, PAINT)


def p_road_barrier(m):
    """2.4 x 1.1 x 0.6: an orange plastic barrier filled with water, with a reflecting stripe and a lamp."""
    prof = [(-0.3, 0.0), (0.3, 0.0), (0.3, 0.16), (0.17, 0.42), (0.13, 0.94), (0.10, 0.98), (-0.10, 0.98), (-0.13, 0.94), (-0.17, 0.42), (-0.3, 0.16)]
    for q, c in enumerate(('#e0621f', '#e8e4da')):
        x0, x1 = -1.2 + q * 1.2 + 0.015, q * 1.2 - 0.015
        k, col = len(prof), lin(c) * 0.85
        v = [(x, y, z) for x in (x0, x1) for z, y in prof]
        m.add(PAINT, v, [tuple(range(k))[::-1], tuple(range(k, 2 * k))] + [(j, (j + 1) % k, k + (j + 1) % k, k + j) for j in range(k)], tint=col)
        for s in (-1, 1):
            for u in (-0.36, 0, 0.36):                                       # moulded pockets
                m.box(PAINT, 0.2, 0.26, 0.03, ((x0 + x1) / 2 + u, 0.60, s * 0.153), tint=col * 0.75, bevel=0.01)
            for u in (-0.4, -0.13, 0.13, 0.4):
                m.box(GLOW if False else PAINT, 0.13, 0.09, 0.012, ((x0 + x1) / 2 + u, 0.84, s * 0.140), tint=lin('#f2f0e6' if q == 0 else '#c8281e'))
        m.lathe(PAINT, [(0.06, 0.97), (0.06, 1.0), (0.04, 1.01)], 10, ((x0 + x1) / 2 - 0.3, 0, 0), tint=BLACK * 4)
    m.box(RUBBER, 0.16, 0.05, 0.12, (0.62, 1.0, 0), tint=BLACK * 2)
    m.lathe(GLOW, [(0.05, 1.02), (0.055, 1.07), (0.03, 1.10)], 10, (0.62, 0, 0), tint=(1.4, 0.55, 0.08))


def p_bike_rack(m):
    """1.8 x 1.0 x 0.6: three hoops and a bicycle leaning on them."""
    for x in (-0.7, 0, 0.7):
        m.tube(METAL, [(x, 0, -0.22), (x, 0.62, -0.22), (x, 0.76, -0.12), (x, 0.8, 0), (x, 0.76, 0.12), (x, 0.62, 0.22), (x, 0, 0.22)], 0.024, 8, STEEL * 1.2)
        for z in (-0.22, 0.22):
            m.lathe(METAL, [(0.06, 0), (0.06, 0.012)], 10, (x, 0, z), tint=STEEL)
    c, z = lin('#2f7f86') * 0.9, 0.09
    n = 22
    for x in (-0.50, 0.52):                                                  # wheels
        a = np.linspace(0, 2 * math.pi, n + 1)
        m.tube(RUBBER, [(x + math.cos(t) * 0.33, 0.345 + math.sin(t) * 0.33, z) for t in a], 0.017, 6, BLACK * 1.5)
        m.tube(METAL, [(x + math.cos(t) * 0.30, 0.345 + math.sin(t) * 0.30, z) for t in a], 0.009, 4, STEEL * 1.4)
        for q in range(12):
            t = q * math.pi / 6
            m.tube(METAL, [(x, 0.345, z), (x + math.cos(t) * 0.3, 0.345 + math.sin(t) * 0.3, z)], 0.0028, 3, STEEL * 1.4)
        m.tube(METAL, [(x, 0.345, z - 0.05), (x, 0.345, z + 0.05)], 0.018, 7, STEEL)
    bb, seat, head, fork = (-0.08, 0.30, z), (-0.22, 0.80, z), (0.36, 0.80, z), (0.40, 0.68, z)
    for a, b in ((bb, seat), (seat, head), (bb, fork), ((-0.50, 0.345, z), bb), ((-0.50, 0.345, z), (-0.20, 0.72, z))):
        rod(m, a, b, 0.016, c, 8, PAINT)
    rod(m, (0.34, 0.90, z), (0.52, 0.345, z), 0.015, c, 8, PAINT)
    rod(m, seat, (-0.245, 0.90, z), 0.012, STEEL)
    m.box(RUBBER, 0.24, 0.045, 0.12, (-0.25, 0.92, z), tint=BLACK * 2, bevel=0.02)
    m.tube(METAL, [(0.40, 0.95, z - 0.21), (0.36, 0.95, z - 0.08), (0.335, 0.92, z), (0.36, 0.95, z + 0.08), (0.40, 0.95, z + 0.21)], 0.011, 6, STEEL * 1.3)
    m.lathe(METAL, [(0.09, -0.004), (0.09, 0.004)], 18, (bb[0], bb[1], z + 0.05), ml.FACING if hasattr(ml, 'FACING') else np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]]), STEEL)


def p_bin_pair(m):
    """1.0 x 1.1 x 0.6: two steel bins, green and blue flaps, the words cut in."""
    for s, c, t in ((-1, '#3f7a4a', 'GREEN'), (1, '#2f5f8a', 'PAPER')):
        x = s * 0.25
        m.box(METAL, 0.47, 0.98, 0.52, (x, 0.55, 0), tint=STEEL * 0.8, bevel=0.02)
        m.box(DARK, 0.43, 0.06, 0.46, (x, 0.03, 0), tint=BLACK)
        m.box(PAINT, 0.47, 0.05, 0.53, (x, 1.06, 0), tint=lin(c), bevel=0.015)
        for z, a in ((0.262, 0), (-0.262, math.pi)):
            m.push(x, 0, z, a)
            quad(m, DARK, -0.17, 0.17, 0.80, 0.95, 0.0, BLACK)
            block3(m, PAINT, -0.18, 0.18, 0.78, 0.80, 0, 0.012, lin(c))
            quad(m, PAINT, -0.19, 0.19, 0.50, 0.68, 0.0, lin(c))
            sd.write(m, PAINT, t, (0, 0.59, 0.003), 0.32, 0.09, WHITE)
            m.pop()


def p_glass_poster_stand(m):
    """1.2 x 1.9 x 0.3: a lit case with a poster on each side."""
    m.box(METAL, 1.1, 0.06, 0.3, (0, 0.03, 0), tint=BRONZE)
    m.box(METAL, 1.2, 1.72, 0.12, (0, 1.02, 0), tint=BRONZE, bevel=0.012)
    for a, k in ((0, 4), (math.pi, 6)):
        m.push(0, 0, 0, a)
        ml.picture(m, -0.54, 0.54, 1.03, 1.03 + 1.08 * 176 / 256, 0.063, (k * 256, 7 * ml.ROOM_H + 8 * 112, 256, 176), (0.95,) * 3)
        ml.picture(m, -0.54, 0.54, 0.26, 0.26 + 1.08 * 176 / 256, 0.063, ((k + 1) * 256, 7 * ml.ROOM_H + 8 * 112, 256, 176), (0.95,) * 3)
        quad(m, GLASS, -0.56, 0.56, 0.22, 1.82, 0.072, (0.8, 0.9, 0.9))
        m.pop()


def p_street_banner(m):
    """0.8 x 2.4: a cloth banner on two arms, printed with shapes."""
    n, g = 9, np.linspace(0, 1, 9)
    hues = [lin(c) for c in ('#2f6f78', '#e8a23a', '#d8582c', '#efe6d2')]
    for y in (0.04, 2.36):
        m.tube(METAL, [(-0.42, y, 0), (0.42, y, 0)], 0.018, 7, STEEL)
    X = np.linspace(-0.38, 0.38, 15)
    bend = lambda x, y: 0.03 * math.sin(y * 2.4 + x * 2) * math.sin(math.pi * y / 2.4)
    Y = np.linspace(0.05, 2.35, 33)
    for s in (0, 1):
        for a in range(32):
            for b in range(14):
                x, y = (X[b] + X[b + 1]) / 2, (Y[a] + Y[a + 1]) / 2
                c = 1 if (x / 0.3) ** 2 + ((y - 1.62) / 0.36) ** 2 < 1 else 2 if y < 0.75 and abs(x) < (0.75 - y) * 0.6 else 3 if 0.86 < y < 1.0 else 0
                P = [(X[b], Y[a]), (X[b + 1], Y[a]), (X[b + 1], Y[a + 1]), (X[b], Y[a + 1])]
                v = [(u, h, bend(u, h) + (0.003 if s == 0 else -0.003)) for u, h in P]
                m.add(CLOTH, v, [(0, 1, 2, 3) if s == 0 else (3, 2, 1, 0)], tint=hues[c])


def p_shrub(m):
    """1.6 x 1.2 x 1.6: a clipped round bush in a low steel ring."""
    m.lathe(METAL, [(0.55, 0), (0.55, 0.22), (0.52, 0.22), (0.52, 0.18), (0, 0.18)], 24, tint=BRONZE)
    for q in range(5):
        a = q * 1.26
        m.tube(PAINT, [(0, 0.15, 0), (math.cos(a) * 0.2, 0.45, math.sin(a) * 0.2)], 0.02, 5, (0.10, 0.075, 0.05))
    m.leaves(0, 0.68, 0, 0.72, 0.5, 330, lin('#4c7f3a') * 1.9, 3, 0.26)


def p_city_bus(m):
    """A city bus, 2.5 x 3.1 x 10.5 m."""
    sv.bus(m, colour='#e6e6e0', stripe='#2f7f86', second='#e8a23a', words='CITY LOOP', going='BOWL  VIA MARKET')


PROPS = {
    'granite_bench': ('solid', p_granite_bench),
    'planter_box': ('solid', mp.planter_box(PAVER, (0.95, 0.95, 0.95), (0.40, 0.40, 0.39))),
    'art_block': ('solid', p_art_block),
    'road_barrier': ('solid', p_road_barrier),
    'cafe_set': ('breaks', mp.cafe_set('#2a2a2a')), 'bike_rack': ('breaks', p_bike_rack), 'bin_pair': ('breaks', p_bin_pair), 'glass_poster_stand': ('breaks', p_glass_poster_stand),
    'street_banner': ('hangs', p_street_banner), 'shrub': ('breaks', p_shrub),
    'sedan': ('explodes', mp.car('#8f9aa0', 'BGC 0217')), 'city_bus': ('explodes', p_city_bus),
}
EYES = dict(landmark=[((-13.0, 1.7, -11.0), (3, 6.6, 1), 18), ((12, 1.8, 6), (-6, 8, -4), 18)], edge=[((-9, 3, 13), (3, 6, -13), 18)])
SHEET = dict(title='BONIFACIO GLOBAL CITY', under='Two times of day between the towers.', times=dict(golden_hour='Low sun down the avenue', rain_night='Rain has just stopped, shops lit'),
             layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32)], views=dict(wide=((-46, -54, 34), (0, 6, 4), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), hall=((-14, -2, 1.8), (6, 1, 4.0), 22)), gain=dict(rain_night=-1.3), close_time='golden_hour', close=[
                 ('The bowl', (-12, -6, 1.7), (2, 0, 3.0), 26), ('Shop fronts', (-12, 24, 1.7), (-24, 30, 2.4), 28), ('Granite and kerb', (-14, 36, 1.7), (-8, 20, 0.6), 30)])
ml.setup(globals(), 'bgc')
MOST_SETS = 9
block, lights, stopper, prop = (globals()[k] for k in ('block', 'lights', 'stopper', 'prop'))

if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'bgc')
