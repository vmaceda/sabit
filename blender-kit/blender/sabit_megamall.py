"""SABIT: Megamall. Long halls of white galleries with upright fins, a deep skylight, a blue lift tower, an ice rink under a black ceiling of light strips; outside the avenue with dark glass, a tilted canopy and a wall of striped grey metal.

    python sabit_megamall.py --props all DIR
    python sabit_megamall.py --block NAME DIR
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
from sabit_malls import METAL, PAINT, GLASS, GLOW, BLACK, WHITE, STEEL, WARM, COOL, block3, coarse, lin, rnd  # noqa: E402

SMALL, LARGE = (), (ml.SHOPS, 'barcode_panel')
TILE = ml.tiles('porcelain', 'barcode_panel', 'curtain_glass', 'ice_rink', 'granite_paver', 'city_asphalt', 'timber_slat', 'wood_veneer', 'narra_wood', ml.LEAF)
PLASTER = np.array((0.80, 0.795, 0.78))
NAVY, RED = lin('#1d3f9c'), lin('#b3211c')
LETTER = lin('#2f5cff')


def flank(m, wide, y0, y1, S, seed, face):
    """A wall without shops: striped metal with one big lit picture, the slats and coloured bands of the food hall, a red board with white letters, or a blue one."""
    L, F, H = coarse(m), S['floors'], S['storey']
    kind = 0 if wide < 4.5 else int(abs(seed)) % 4
    a, b = -wide / 2, wide / 2
    ml.quad(m, 'barcode_panel' if kind == 0 else PAINT, a, b, y0, y1, 0.0, (1, 1, 1) if kind == 0 else PLASTER)
    if L == 2:
        return
    block3(m, METAL, a, b, y0, y0 + 0.2, 0, 0.04, STEEL * 0.5, skip=('-z', '-y', '-x', '+x'))
    for f in range(1, F + 1):                                                # the galleries carried round the corner
        h = f * H
        if h < y1 - 0.1:
            block3(m, PAINT, a, b, h - 0.62, h, 0, 0.12, PLASTER * 1.02, skip=('-z', '-x', '+x'))
            ml.quad(m, GLOW, a, b, h - 0.67, h - 0.63, 0.02, S['lamp'] * 0.6)
    for f in range(F):
        h = f * H
        if h + 3.6 > y1:
            break
        open_ = face.clear(-1.7, 1.7, h + 0.9, h + 3.2)
        if f == 0 and kind == 1 and wide > 4:                                # the food hall
            C = [lin(c) for c in ('#3a7a34', '#c9a23c', '#26424c', '#d8d6cc', '#2a6f86', '#20282c', '#4c8f3e')]
            y = 0.02
            for q in range(13):
                t_ = 0.05 + 0.06 * rnd(q, 3.1)
                block3(m, PAINT, a + 0.1, b - 0.1, y, y + t_, 0, 0.10 + 0.02 * (q % 2), C[(q * 3) % 7], skip=('-z', '-y', '-x', '+x') if L else ('-z', '-y'))
                y += t_
            block3(m, PAINT, a + 0.1, b - 0.1, y, y + 0.05, 0, 0.16, WHITE, skip=('-z',))
            block3(m, 'timber_slat', a + 0.1, b - 0.1, y + 0.05, 3.1, 0, 0.06, (1, 1, 1), skip=('-z', '-y'))
            if open_:
                lm.letters(m, 'FOOD HALL', 0, 3.22, 0.05, 0.48, RED * 0.5, deep=0.08, lit=lin('#ff4a38') * 1.5)
                if wide > 7:
                    for u in (-2.2, 2.2):
                        ml.poster(m, u, 2.0, 0.06, 1.9, 1.3, int(seed + u) % 6 + 2, frame=STEEL * 1.2)
            continue
        if not open_:
            continue
        if f == 0 and kind in (2, 3) and wide > 4.4:
            c = RED if kind == 2 else NAVY
            w_ = min(wide - 0.5, 7.0) / 2
            block3(m, PAINT, -w_, w_, 2.75, 3.7, 0, 0.12, c, skip=('-z',))
            lm.letters(m, 'TRADE HALL' if kind == 2 else 'ICE RINK', 0, 2.95, 0.12, 0.52, WHITE, font='serif' if kind == 2 else 'sans', deep=0.07, lit=np.array((1.0, 0.98, 0.94)) * 0.9)
            for u in (-w_ * 0.5, w_ * 0.5) if wide > 5.5 else (0,):
                ml.poster(m, u, 1.62, 0.02, min(2.6, w_ * 0.9), min(2.6, w_ * 0.9) * 0.66, int(seed * 3 + u) % 6 + 2, frame=STEEL * 1.3)
            continue
        if (f + kind) % 2 == 0 and wide > 4:                                 # one big light box, not a row of small ones
            t_ = min(wide - 1.2, 3.9)
            ml.poster(m, 0, h + 2.05, 0.03, t_, t_ * 0.66, int(seed + f * 3) % 6 + 2, frame=STEEL * 1.3)
        elif L == 0 and kind:
            for q in range(int(wide / 0.5)):                                 # blades
                u = a + 0.3 + q * 0.5
                if rnd(q, seed) > 0.35:
                    block3(m, PAINT, u, u + 0.1 + 0.12 * (q % 3 == 0), h + 0.1, h + H - 0.66, 0, 0.09, PLASTER * 0.94, skip=('-z', '-y', '+y'))


def ceiling(P, m, W, half, S):
    """White plaster a storey's knee below the roof, a deep long skylight down the middle of each hall, round lamps in rows. Over the rink: black, with strips of light at odd angles."""
    y, L, drop, step = S['lid'], coarse(m), 1.1, 4.0
    rink = half[0] > 20
    deep = PLASTER * 1.08
    for x in np.arange(-half[0] + step / 2, half[0], step):
        for z in np.arange(-half[1] + step / 2, half[1], step):
            hz = min(step, 2 * half[1]) / 2
            z = 0.0 if half[1] < step / 2 else z
            if sd._inside(W, (x, y - 0.4, z)) and all(sd._inside(W, (x + a * 1.9, y - 0.4, z + b * 1.9)) for a in (-1, 1) for b in (-1, 1)):
                continue
            if rink and abs(x + 2) < 20:
                ml.flat(m, PAINT, x - 2, x + 2, z - hz, z + hz, y - 0.1, BLACK * 1.4, up=False)
                continue
            sky = lambda x_, z_: min(abs(x_), abs(z_)) < 2.1 and not (rink and abs(x_ + 2) < 20)
            if sky(x, z):
                ml.flat(m, GLASS, x - 2, x + 2, z - hz, z + hz, y, S['sky_tint'], up=False)
                m.box(PAINT, 0.10, 0.22, 2 * hz, (x - 2, y - 0.11, z), tint=WHITE, skip=('-z', '+z', '+y'))
                m.box(PAINT, 4, 0.22, 0.10, (x, y - 0.11, z - hz), tint=WHITE, skip=('-x', '+x', '+y'))
                if L < 2:
                    m.box(PAINT, 0.05, 0.12, 2 * hz, (x, y - 0.07, z), tint=WHITE, skip=('-z', '+z', '+y'))
                    m.box(PAINT, 4, 0.12, 0.05, (x, y - 0.07, z), tint=WHITE, skip=('-x', '+x', '+y'))
                continue
            ml.flat(m, PAINT, x - 2, x + 2, z - hz, z + hz, y - drop, deep, up=False)
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):                # the sides of the skylight, a lip with light behind it
                nx, nz = x + dx * step, z + dz * step
                inside = abs(nx) < half[0] and abs(nz) < half[1]
                if inside and (sky(nx, nz) or rink and abs(nx + 2) < 20):
                    m.push(x + dx * 2, 0, z + dz * 2, math.atan2(dx, dz))
                    ml.quad(m, PAINT, -2, 2, y - drop, y, 0.0, WHITE)
                    if L < 2:
                        block3(m, PAINT, -2, 2, y - drop - 0.06, y - drop + 0.10, 0, 0.2, WHITE, skip=('-z',))
                        ml.flat(m, GLOW, -2, 2, 0.02, 0.15, y - drop + 0.105, S['lamp'] * 1.1)
                    m.pop()
            if L < 2:
                for a, b in ((-1, -1), (1, 1), (-1, 1), (1, -1)) if L == 0 else ((-1, -1), (1, 1)):
                    ml.lampshade(m, x + a, y - drop, z + b * hz * 0.5, 0.13, 1.0, S['lamp'])
    if rink:
        for k, e in ((-1, -22.0), (1, 18.0)):                                # where the white ceiling ends
            m.push(e, 0, 0, -math.pi / 2 if k > 0 else math.pi / 2)
            m.pop()
        for q in range((23, 12, 0)[L]):                                      # an open grid of black bars
            m.box(METAL, 0.06, 0.12, 24.8, (-21.5 + q * 39 / (22 if L == 0 else 11), y - 1.15, 0), tint=BLACK * 2.5, skip=('-z', '+z'))
        for q in range((14, 8, 0)[L]):
            m.box(METAL, 39.6, 0.12, 0.06, (-2, y - 1.05, -12 + q * 24 / (13 if L == 0 else 7)), tint=BLACK * 2.5, skip=('-x', '+x'))
        for i in range((13, 13, 13)[L]):                                     # strips of light, each at its own slant, with silver panels between
            for j in range(7):
                if L == 2 and (i + j) % 2:
                    continue
                x, z = -20.2 + i * 3.02 + 0.7 * (rnd(i, j) - 0.5), -10.8 + j * 3.6 + 0.6 * (rnd(i, j, 1) - 0.5)
                turn_, slant = (0.5 if (i + j) % 2 else -0.5) + 0.3 * (rnd(i, j, 2) - 0.5), 0.16 * (rnd(i, j, 3) - 0.5) * 2
                R = ml.turn(turn_) @ np.array([[math.cos(slant), -math.sin(slant), 0], [math.sin(slant), math.cos(slant), 0], [0, 0, 1.0]])
                m.box(METAL, 2.5, 0.05, 0.16, (x, y - 1.42, z), R, tint=STEEL * 0.7)
                m.box(GLOW, 2.44, 0.03, 0.10, (x, y - 1.46, z), R, tint=np.array((1.0, 0.99, 0.95)) * 1.5, skip=('+y',))
                if L == 0 and (i * 3 + j) % 4 == 0:
                    m.box(METAL, 1.9, 0.03, 0.8, (x + 0.9, y - 1.0, z + 1.0), R, tint=STEEL * 1.2)


STYLE = dict(wall='mall_wall', storey=4.5, floors=3, roofed=True, lid=15.7, open=('straight-b',), ceiling=ceiling, flank=flank, fins=np.array((0.80, 0.80, 0.79)), ground='porcelain', ground_tint=np.array((0.80, 0.755, 0.69)), side=PAINT, side_tint=PLASTER, band=PAINT, band_tint=PLASTER * 0.98,
             pier=PAINT, pier_tint=PLASTER, skirt=METAL, skirt_tint=STEEL * 0.6, edge=np.array((0.80, 0.80, 0.79)), bar=STEEL * 0.95, wood='wood_veneer', wood_tint=(1.7, 1.55, 1.3), sign_mat=METAL, sign_tint=np.array((0.09, 0.09, 0.095)),
             ceil=PAINT, ceil_tint=PLASTER * 0.98, lamp=WARM, lamp_r=0.12, room=np.array((1.0, 0.95, 0.86)), rail='glass', sky_tint=(0.80, 0.88, 0.93), frame=WHITE, light=(1.0, 0.94, 0.85), top=PAINT, top_tint=(0.4, 0.4, 0.4))


def megamall_material(name):
    return ml.material(name, 'megamall')


class MegamallModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return megamall_material(name)                     # looked up each time: the kit builder puts bare materials here


MODEL = 'MegamallModel'


def rink(m, items, ice):
    """The ice, its lines, the boards."""
    i, L = ice[0], coarse(m)
    boards = [b for b in items if b['material'] == 'rail_glass' and min(b['w'], b['d']) > 0.1]
    x0, x1, z0, z1, y = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2, i['y'] + i['h'] / 2 + 0.004
    cx, cz, r = (x0 + x1) / 2, (z0 + z1) / 2, 5.0
    n = (8, 4, 2)[L]
    rim = [(qx + r * math.sin(a), y, qz + r * math.cos(a)) for qx, qz, turn in ((x1 - r, z1 - r, 0), (x1 - r, z0 + r, 1), (x0 + r, z0 + r, 2), (x0 + r, z1 - r, 3))
           for a in ((turn + k / n) * math.pi / 2 for k in range(n + 1))]
    m.add('ice_rink', [(cx, y, cz)] + rim, [(0, k + 1, (k + 1) % len(rim) + 1) for k in range(len(rim))], tint=(1, 1, 1))
    red, blue = lin('#b8322c') * 0.7 + 0.15, lin('#2c5a9a') * 0.7 + 0.15
    third = (x1 - x0) / 6
    for x, w, c in ((cx, 0.3, red), (cx - third, 0.3, blue), (cx + third, 0.3, blue)):
        ml.flat(m, PAINT, x - w / 2, x + w / 2, z0 + 0.1, z1 - 0.1, y + 0.004, c)
    for x in (x0 + 3.0, x1 - 3.0):                                          # goal lines stop at the curve of the boards
        e = (z1 - z0) / 2 - r + math.sqrt(r * r - 4) - 0.1
        ml.flat(m, PAINT, x - 0.03, x + 0.03, cz - e, cz + e, y + 0.004, red)
    ml.annulus(m, PAINT, cx, cz, 2.9, 2.98, y + 0.005, (48, 24, 12)[L], blue)
    for x in (x0 + 7.0, x1 - 7.0):
        for z in (cz - 5.0, cz + 5.0):
            ml.annulus(m, PAINT, x, z, 2.9, 2.98, y + 0.005, (48, 24, 12)[L], red)
            ml.annulus(m, PAINT, x, z, 0.0, 0.3, y + 0.005, (16, 10, 6)[L], red)
    signs, keys = WHERE['signs'], list(WHERE['signs'])
    for n_, b in enumerate(boards):                                          # white boards with a yellow kick strip, adverts, glass between steel posts
        long_x = b['w'] > b['d']
        n = max(b['w'], b['d'])
        m.push(b['x'], 0, b['z'], b['yaw'] if long_x else math.pi / 2)
        block3(m, PAINT, -n / 2, n / 2, 0, 0.98, -0.08, 0.08, WHITE * 1.05, bevel=0.012 if L == 0 else 0)
        block3(m, PAINT, -n / 2 - 0.004, n / 2 + 0.004, 0.02, 0.2, -0.085, 0.085, lin('#d9a51f'))
        block3(m, PAINT, -n / 2, n / 2, 0.98, 1.03, -0.10, 0.10, lin('#d9a51f'), bevel=0.01 if L == 0 else 0)
        ml.quad(m, GLASS, -n / 2, n / 2, 1.03, 2.1, 0, (0.8, 0.92, 0.95))
        if L < 2:
            k = max(1, round(n / 1.8))
            for q in range(k + 1):
                u = -n / 2 + n * q / k
                block3(m, METAL, u - 0.03, u + 0.03, 1.03, 2.16, -0.035, 0.035, STEEL * 1.4)
            block3(m, METAL, -n / 2, n / 2, 2.1, 2.14, -0.02, 0.02, STEEL * 1.4)
            for q in range(max(1, round(n / 3.6))) if n > 3 else ():
                X, Y, W_, H_ = signs[keys[(n_ * 3 + q) % 14]]
                h = 0.52
                wide = min(h * W_ / H_, n / max(1, round(n / 3.6)) - 0.3)
                h = wide * H_ / W_
                u = -n / 2 + n * (q + 0.5) / max(1, round(n / 3.6))
                for f in (0, 1):
                    m.push(0, 0, 0, f * math.pi)
                    ml.picture(m, (u if f == 0 else -u) - wide / 2, (u if f == 0 else -u) + wide / 2, 0.59 - h / 2, 0.59 + h / 2, 0.0815, (X, Y, W_, H_), (0.8, 0.8, 0.8))
                    m.pop()
        m.pop()
    return [*ice, *boards]


def desk(m, i, ring):
    """Where skates are hired: a round steel counter, and a drum of dark steel over it with blue letters."""
    L, n = coarse(m), (40, 22, 12)[coarse(m)]
    x, z, r, h = i['x'], i['z'], i['w'], i['h']
    m.lathe(METAL, [(r - 0.08, 0), (r - 0.08, 0.1), (r, 0.12), (r, h - 0.06)], n, (x, 0, z), tint=STEEL * 1.1, caps=(False, False))
    m.lathe(PAINT, [(r + 0.03, h - 0.06), (r + 0.03, h), (0, h)], n, (x, 0, z), tint=(0.55, 0.55, 0.54), caps=(False, False))
    if L < 2:
        for a in (0.4, 1.9, 3.6):
            m.push(x + math.sin(a) * 0.6, h, z + math.cos(a) * 0.6, a)
            block3(m, METAL, -0.24, 0.24, 0.10, 0.42, -0.02, 0.02, BLACK * 2)
            block3(m, METAL, -0.05, 0.05, 0, 0.12, -0.03, 0.03, BLACK * 2)
            ml.quad(m, GLOW, -0.22, 0.22, 0.12, 0.40, 0.022, lin('#4a8fd0') * 0.6)
            m.pop()
    r, y0, y1 = ring['w'], ring['y'] - ring['h'] / 2, ring['y'] + ring['h'] / 2
    ml.hoop(m, METAL, x, z, r, y0, y1, n, STEEL * 0.28)
    ml.hoop(m, METAL, x, z, r - 0.06, y0, y1, n, STEEL * 0.6, inward=True)
    ml.annulus(m, METAL, x, z, r - 0.06, r, y0, n, STEEL * 1.2, up=False)
    ml.annulus(m, METAL, x, z, 0, r, y1, n, STEEL * 0.3)
    ml.annulus(m, GLOW, x, z, 0, r - 0.06, y1 - 0.25, n, WARM * 0.55, up=False)
    for a in range(4):
        q = a * math.pi / 2 + 0.6
        ml.rod(m, (x + math.sin(q) * 1.2, y1, z + math.cos(q) * 1.2), (x + math.sin(q) * 1.2, 4.3 if x + math.sin(q) * 1.2 < -22 else 4.3, z + math.cos(q) * 1.2), 0.025, STEEL * 1.3)
    for a in (math.pi / 2, -0.52, math.pi + 0.52):                                    # the name, bent round the drum
        m.push(x, 0, z, a)
        lm.letters(m, 'ICE RINK', 0, y0 + 0.30, r, 0.38, NAVY * 0.5, deep=0.05, lit=LETTER * 1.7, bend=lambda u: math.sqrt(max(0, r * r - u * u)) - r)
        m.pop()


def lift(m, i):
    """A lift tower: blue steel frame, a glass shaft, cars with a lit ceiling, doors on every floor."""
    L, hw = coarse(m), i['w'] / 2
    top, blue, H = i['y'] + i['h'] / 2, lin('#2a5e9e'), STYLE['storey']
    m.push(i['x'], 0, i['z'])
    for sx in (-1, 1):
        for sz in (-1, 1):
            block3(m, PAINT, sx * hw - (0.3 if sx > 0 else 0), sx * hw + (0.3 if sx < 0 else 0), 0, top, sz * hw - (0.3 if sz > 0 else 0), sz * hw + (0.3 if sz < 0 else 0), blue, skip=('-y', '+y'))
    for k in range(4):
        m.push(0, 0, 0, k * math.pi / 2)
        ml.quad(m, METAL, -hw + 0.3, hw - 0.3, 0, top, hw - 0.28, blue * 0.35)
        for f in range(4):
            y = f * H
            block3(m, PAINT, -hw + 0.3, hw - 0.3, max(0, y - 0.55), y + 0.02, hw - 0.28, hw - 0.02, blue * 1.15, skip=('-z', '-x', '+x'))
        ml.quad(m, GLASS, -hw + 0.3, hw - 0.3, 0.02, top, hw - 0.05, (0.55, 0.75, 0.95))
        if L < 2:
            for f in range(3):
                y = f * H
                for u in (-0.44, 0.44):                                      # two leaves of steel
                    block3(m, METAL, u - 0.43, u + 0.43, y + 0.03, y + 2.25, hw - 0.26, hw - 0.08, STEEL * 1.15, skip=('-z', '-y'))
                block3(m, PAINT, -0.5, 0.5, y + 2.45, y + 2.8, hw - 0.2, hw - 0.03, BLACK, skip=('-z',))
                lm.letters(m, f'{f + 1}', 0, y + 2.51, hw - 0.03, 0.22, BLACK, deep=0.012, lit=lin('#ff8a3a') * 1.2)
            for y in np.arange(3.4, top, 1.1):
                block3(m, METAL, -hw + 0.3, hw - 0.3, y, y + 0.06, hw - 0.24, hw - 0.16, blue * 1.4, skip=('-z', '-x', '+x'))
        m.pop()
    ml.annulus(m, GLOW, 0, 0, 0, 0.7, top - 0.6, 10, WARM * 0.7, up=False)
    m.pop()


def wall_x(z):
    """Where the striped wall stands: it bends away from the road."""
    return 8.2 + 1.15 * max(0.0, (z - 3) / 13) ** 1.6


def avenue(m, of):
    """The front of the mall on its road."""
    L, me = coarse(m), sys.modules[__name__]
    DARKG = np.array((0.50, 0.53, 0.58))
    # the road
    for i in of('asphalt'):
        ml.floor(m, i, dict(ground='city_asphalt', ground_tint=np.array((0.9, 0.9, 0.9))))
    for a, b, e in ((-8.2, -3.9, -3.9), (4.2, 9.6, 4.2)):
        s = 1 if e < 0 else -1
        m.add('granite_paver', [(e, -0.11, -16), (e, -0.11, 16), (e, 0.06, 16), (e, 0.06, -16)], [(3, 2, 1, 0) if s > 0 else (0, 1, 2, 3)], tint=(0.9, 0.9, 0.88))
        for z in (-16, 16):
            m.add('granite_paver', [(a, 0, z), (b, 0, z), (b, 0.06, z), (a, 0.06, z)], [(0, 1, 2, 3) if z > 0 else (3, 2, 1, 0)], tint=(0.9, 0.9, 0.88))
        for q in range((8, 4, 2)[L]):
            z0, z1 = -16 + 32 * q / (8, 4, 2)[L], -16 + 32 * (q + 1) / (8, 4, 2)[L]
            ml.flat(m, 'granite_paver', a, b, z0, z1, 0.06, np.array((0.78, 0.77, 0.75)) * (0.92 + 0.14 * rnd(q, a)))
    for z in (-16, 16):                                                      # the lip where the hall floor ends
        m.add(METAL, [(-3.9, -0.1, z), (4.2, -0.1, z), (4.2, 0.0, z), (-3.9, 0.0, z)], [(0, 1, 2, 3) if z < 0 else (3, 2, 1, 0)], tint=STEEL)
    m.add('granite_paver', [(-16, 0, -2.2), (-16, 0, 2.2), (-16, 0.06, 2.2), (-16, 0.06, -2.2)], [(0, 1, 2, 3)], tint=(0.9, 0.9, 0.88))
    ml.flat(m, 'granite_paver', -16, -8.2, -2.2, 2.2, 0.06, (0.72, 0.71, 0.69))
    if L < 2:
        for e in (-3.9, 4.2):
            for q in range(20):
                ml.flat(m, PAINT, e - 0.1, e + 0.1, -16 + q * 1.6, -14.4 + q * 1.6, 0.064, lin('#c99a1a') if q % 2 else np.array((0.5, 0.5, 0.48)))
        lm.zebra(m, -3.7, 4.0, -1.7, 1.7, -0.094, 'z')
        for q in range(5):
            for s in (-1, 1):
                ml.flat(m, PAINT, 0.1, 0.22, s * (3.2 + q * 2.6), s * (3.2 + q * 2.6) + 1.4, -0.094, WHITE * 0.8)
    # the glass box
    m.push(8.2, 0, 0, -math.pi / 2)                                          # x along the road, z towards it
    for q, (u0, u1) in enumerate(((-16, -9.7), (-9.7, -3.4), (-3.4, 3.0))):
        m.push((u0 + u1) / 2, 0, 0.02)
        ml.unit(me, m, -(u1 - u0) / 2, (u1 - u0) / 2, 0.0, 11 + q * 3, True, dict(STYLE, storey=4.4, count=q * 4 + 2, first=1, pier=METAL, pier_tint=STEEL * 0.5))
        m.pop()
    ml.quad(m, 'curtain_glass', -16, 3, 4.2, 17, 0.02, DARKG)
    for u in np.arange(-16, 3.01, 19 / 10 if L < 2 else 19 / 5):
        block3(m, METAL, max(-16, u - 0.05), min(3, u + 0.05), 4.5, 17, 0.02, 0.16, STEEL * 1.1, skip=('-z', '-y'))
    for y in (6.9, 9.6, 12.1, 14.6):
        block3(m, METAL, -16, 3, y - 0.05, y + 0.05, 0.02, 0.13, STEEL * 1.0, skip=('-z', '-x', '+x'))
    block3(m, METAL, -16, 3.06, 16.7, 17.25, -0.4, 0.3, STEEL * 1.25)
    block3(m, METAL, 2.86, 3.06, 0, 17, 0, 0.3, STEEL * 1.25, skip=('-y',))
    _, e = lm.letters(m, 'MEGA', -15.0, 17.35, -0.5, 1.9, NAVY * 0.6, deep=0.3, lit=LETTER * 0.9, centre=False)
    lm.letters(m, 'HALLS', e + 0.9, 17.35, -0.5, 1.9, NAVY * 0.6, deep=0.3, lit=LETTER * 0.9, centre=False)
    m.pop()
    # the canopy
    for i in of('front_canopy'):
        x0, x1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
        lo, hi = 8.80, 9.16                                                  # it rises towards the road
        for a, b, up in ((lo, hi, True), (lo - 0.07, hi - 0.07, False)):
            v = [(x0, b, z0), (x0, b, z1), (x1, a, z1), (x1, a, z0)]
            m.add('barcode_panel' if up else PAINT, v, [(0, 1, 2, 3) if up else (3, 2, 1, 0)], tint=(1.1, 1.1, 1.1) if up else PLASTER)
        block3(m, METAL, x0 - 0.1, x0 + 0.06, hi - 0.24, hi + 0.06, z0, z1, STEEL * 1.3)
        for z in (z0, z1):
            m.add(METAL, [(x0, hi - 0.2, z), (x1, lo - 0.3, z), (x1, lo + 0.05, z), (x0, hi + 0.05, z)], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=STEEL * 1.2)
        k = 7
        for q in range(k):
            z = z0 + 0.5 + (z1 - z0 - 1) * q / (k - 1)
            if L < 2:
                m.tube(METAL, [(x0 + 0.1, hi - 0.16, z), (x1, lo - 0.2, z)], 0.07, (8, 5)[L], STEEL * 1.2)
                m.tube(METAL, [(x0 + 0.5, hi, z), (x1, 11.9, z)], 0.035, (6, 4)[L], STEEL * 1.3)
                if q < k - 1:
                    for u in (5.3, 7.0):
                        ml.lampshade(m, u, lo - 0.08 + (x1 - u) * 0.09, z + 1.4, 0.12)
    # the striped wall
    Z = np.linspace(3.06, 16, (14, 8, 4)[L])
    for a, b in zip(Z, Z[1:]):
        m.add('barcode_panel', [(wall_x(a), 0, a), (wall_x(b), 0, b), (wall_x(b), 17, b), (wall_x(a), 17, a)], [(0, 1, 2, 3)], tint=(1, 1, 1))
        m.add(METAL, [(wall_x(a) - 0.12, 17.0, a), (wall_x(b) - 0.12, 17.0, b), (wall_x(b) - 0.12, 17.3, b), (wall_x(a) - 0.12, 17.3, a)], [(0, 1, 2, 3)], tint=STEEL * 1.2)
        m.add(METAL, [(wall_x(a) - 0.12, 17.3, a), (wall_x(b) - 0.12, 17.3, b), (16, 17.3, b), (16, 17.3, a)], [(0, 1, 2, 3)], tint=STEEL * 0.5)
        m.add(METAL, [(wall_x(a) - 0.12, 17.0, a), (wall_x(a), 17.0, a), (wall_x(b), 17.0, b), (wall_x(b) - 0.12, 17.0, b)], [(0, 1, 2, 3)], tint=STEEL * 0.4)
    m.push(8.75, 0, 9.6, -math.pi / 2 + 0.09)
    lm.letters(m, 'CINEMA', 0, 12.6, 0.1, 1.5, lin('#0c5a60'), deep=0.18, lit=lin('#28d8d0') * 1.1)
    m.pop()
    ml.flat(m, PAINT, 8.2, 16, -16, 3, 17.0, (0.5, 0.5, 0.5))
    # steps against the wall
    for i in sorted(of('front_step'), key=lambda q: q['h']):
        x0, x1, y1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['y'] + i['h'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
        block3(m, 'granite_paver', x0, x1, 0, y1, z0, z1, (0.80, 0.79, 0.77), skip=('-y', '+x'))
        if L < 2:
            block3(m, PAINT, x0 - 0.004, x0 + 0.06, y1 - 0.004, y1 + 0.004, z0, z1, BLACK * 4, skip=('-y',))
    if L < 2:
        for z in (4.7, 11.5):                                                # steel handrails
            m.tube(METAL, [(6.5, 0, z), (6.5, 1.0, z), (7.7, 1.75, z), (7.7, 0.8, z)], 0.025, (7, 4)[L], STEEL * 1.4)
    # the office block across the road: almost black, with upright slits of pale glass
    INK = np.array((0.030, 0.034, 0.045))
    m.push(-8.2, 0, 0, math.pi / 2)
    ml.quad(m, PAINT, -16, 16, 4.2, 17, 0, INK)
    for row in range(5):
        y0 = 4.9 + row * 2.4
        for q in range(0, 42, 1 if L < 2 else 2):
            u, r_ = -15.7 + q * 0.75, rnd(q, row, 5)
            if r_ > 0.34:
                lit = r_ > 0.86
                h = 2.25 if r_ > 0.6 else 1.3
                ml.quad(m, GLOW if lit else METAL, u, u + 0.28, y0, y0 + h, 0.012, np.array((0.95, 0.9, 0.78)) * 0.55 if lit else np.array((0.48, 0.53, 0.58)))
            if L == 0:
                block3(m, METAL, u - 0.24, u - 0.18, y0, y0 + 2.35, 0, 0.1, INK * 2.2, skip=('-z', '-y', '+y'))
        block3(m, METAL, -16, 16, y0 - 0.1, y0 - 0.02, 0, 0.12, INK * 3, skip=('-z', '-x', '+x'))
    block3(m, METAL, -16, 16, 16.9, 17.3, -0.3, 0.14, STEEL * 0.5)
    for u0, u1 in ((-16, -9.1), (-9.1, -2.2), (2.2, 9.1), (9.1, 16)):
        m.push((u0 + u1) / 2, 0, 0.0)
        ml.unit(me, m, -(u1 - u0) / 2, (u1 - u0) / 2, 0.0, int(31 + u0), True, dict(STYLE, storey=4.4, count=int(u0 + 20), first=6, pier='granite_paver', pier_tint=(0.7, 0.7, 0.7)))
        m.pop()
    X, Y, W_, H_ = (5 * 256, 7 * ml.ROOM_H + 8 * 112, 256, 176)              # a big screen over the way through
    block3(m, METAL, -3.3, 3.3, 9.6, 14.2, 0, 0.3, BLACK * 2)
    ml.picture(m, -3.2, 3.2, 9.7, 14.1, 0.305, (X, Y, W_, H_), (0.6, 0.6, 0.6))
    m.pop()
    for s in (-1, 1):                                                        # the way through under it
        m.push(-12.1, 0, s * 2.2, math.pi if s > 0 else 0)
        ml.quad(m, PAINT, -3.9, 3.9, 0, 4.2, 0, PLASTER)
        block3(m, 'timber_slat', -3.7, 3.7, 0.15, 3.0, 0, 0.05, (1, 1, 1), skip=('-z', '-y'))
        for u in (-1.9, 1.9):
            ml.poster(m, u, 1.75, 0.05, 2.1, 1.4, int(4 + u + s) % 6 + 2, frame=STEEL * 1.2)
        m.pop()
    ml.flat(m, PAINT, -16, -8.2, -2.2, 2.2, 4.2, PLASTER, up=False)
    for x in (-14.6, -12.1, -9.6):
        ml.lampshade(m, x, 4.2, 0, 0.16)
    ml.flat(m, PAINT, -16, -8.2, -16, 16, 17.0, (0.3, 0.3, 0.3))
    for x, a, y0 in ((-16, -math.pi / 2, 4.2), (16, math.pi / 2, 0)):        # the backs, seen from the next halls
        m.push(x, 0, 0, a)
        ml.quad(m, PAINT, -16, 16, y0, 17, 0, PLASTER * 0.8)
        m.pop()
    for z, a in ((-16, math.pi), (16, 0)):
        m.push(0, 0, z, a)
        for u0, u1 in ((-16, -8.2), (8.2, 16)):
            ml.quad(m, PAINT, u0, u1, 0, 17, 0, PLASTER * 0.8)
        m.pop()
    # the decks, their posts
    for i in of('front_deck'):
        ml.slab(me, m, i, STYLE, [q for k in ('front_glass', 'annex') for q in of(k)])
    for i in of('front_post'):
        m.lathe(METAL, [(i['w'], 0.01), (i['w'], i['y'] + i['h'] / 2)], (16, 9, 6)[L], (i['x'], 0, i['z']), tint=STEEL * 1.3, caps=(False, False))
    # the glazed ends: a red board over the way into each hall
    for s, name in ((-1, 'MEGA HALL A'), (1, 'MEGA HALL B')):
        for inner in (True, False):
            z = s * (15.2 if inner else 16.0)
            m.push(0, 0, z, (0 if s < 0 else math.pi) + (0 if inner else math.pi))
            top = 17 if inner else 15.7
            ml.quad(m, PAINT, -8.2, 8.2, 12.6, 14.5, 0, RED if inner else PLASTER)
            ml.quad(m, 'curtain_glass' if inner else PAINT, -8.2, 8.2, 14.5, 17, 0, DARKG if inner else PLASTER)
            for x0, x1 in ((-8.2, -6.0), (6.0, 8.2)):
                ml.quad(m, GLASS, x0, x1, 8.7, 12.6, -0.3, (0.6, 0.75, 0.8))
                for u in (x0, (x0 + x1) / 2, x1):
                    block3(m, METAL, max(x0, u - 0.05), min(x1, u + 0.05), 8.7, 12.6, -0.4, 0, STEEL * 1.2, skip=('-z',))
                for y in (8.7, 10.0):
                    block3(m, METAL, x0, x1, y, y + 0.12, -0.4, 0, STEEL * 1.2, skip=('-z', '-x', '+x'))
                e = x1 if x0 < 0 else x0
                m.add(METAL, [(e, 8.7, 0), (e, 8.7, -0.4), (e, 12.6, -0.4), (e, 12.6, 0)], [(0, 1, 2, 3) if x0 < 0 else (3, 2, 1, 0)], tint=STEEL)
            if inner:
                lm.letters(m, name, 0, 13.0, 0.0, 1.05, WHITE, font='serif', deep=0.16, lit=np.array((1, 0.97, 0.9)) * 0.9)
                block3(m, METAL, -8.2, 8.2, 16.8, 17.3, -0.8, 0.14, STEEL * 1.2)
                for u in np.arange(-6.56, 8, 1.64):
                    block3(m, METAL, u - 0.04, u + 0.04, 14.5, 16.8, 0, 0.1, STEEL * 1.1, skip=('-z', '-y', '+y'))
            else:
                lm.letters(m, 'AVENUE', 0, 13.1, 0.0, 0.8, NAVY, deep=0.08, face=NAVY)
            ml.flat(m, PAINT, -8.2, 8.2, -0.4, 0, 12.6, PLASTER, up=False)
            m.pop()
    for t_ in of('bark'):
        lm.shade_tree(m, t_['x'], t_['z'], t_['h'], round(rnd(t_['x'], t_['z']), 3))
        if L < 2:
            ml.flat(m, METAL, t_['x'] - 0.7, t_['x'] + 0.7, t_['z'] - 0.7, t_['z'] + 0.7, 0.066, STEEL * 0.3)
            ml.annulus(m, PAINT, t_['x'], t_['z'], 0, 0.5, 0.07, 12, np.array((0.045, 0.033, 0.022)))


def own(m, data, items, plan):
    of = lambda k: [i for i in items if i['material'] == k]
    used = []
    if of('ice'):
        used += rink(m, items, of('ice'))
        desk(m, of('counter')[0], of('ring_sign')[0])
        used += of('counter') + of('ring_sign')
    for i in of('lift'):
        lift(m, i)
        used.append(i)
    if of('front_glass'):
        avenue(m, of)
        for k in ('asphalt', 'pavement', 'front_glass', 'front_wall', 'front_deck', 'front_canopy', 'front_step', 'front_post', 'annex', 'portal', 'bark', 'leaf'):
            used += of(k)
    return {id(i) for i in used}


def p_road_barrier(m):
    """An orange road barrier of hollow plastic, 2.0 x 1.0 x 0.5, with slots and a pale reflector."""
    L, c = coarse(m), lin('#d8561a')
    P = [(-0.25, 0), (0.25, 0), (0.25, 0.14), (0.12, 0.42), (0.09, 0.98), (-0.09, 0.98), (-0.12, 0.42), (-0.25, 0.14)]
    n = len(P)
    v = [(x, y, z) for x in (-1, 1) for z, y in P]
    f = [(k, (k + 1) % n, (k + 1) % n + n, k + n) for k in range(n)]
    m.add(PAINT, v, [g[::-1] for g in f] + [tuple(range(n)), tuple(range(n, 2 * n))[::-1]], tint=c)
    if L < 2:
        for s in (0, 1):
            m.push(0, 0, 0, s * math.pi)
            for u in (-0.6, 0.0, 0.6):
                block3(m, PAINT, u - 0.2, u + 0.2, 0.60, 0.72, 0.09, 0.125, c * 0.45, skip=('-z',))
                block3(m, PAINT, u - 0.16, u + 0.16, 0.02, 0.10, 0.24, 0.255, BLACK * 2, skip=('-z',))
            for u in (-0.9, -0.3, 0.3, 0.9):
                block3(m, PAINT, u - 0.03, u + 0.03, 0.44, 0.96, 0.09, 0.135, c * 1.1, skip=('-z',))
            ml.quad(m, METAL, -0.9, 0.9, 0.80, 0.88, 0.137, np.array((0.8, 0.78, 0.7)))
            m.pop()


PROPS = {
    'kiosk': ('solid', mp.kiosk(PAINT, (0.8, 0.79, 0.76), '#24539a', (0.85, 0.85, 0.83), 'PHONE CASES AND CHARMS')),
    'marble_bench': ('solid', lambda m: mp.bench(m, PAINT, (0.72, 0.71, 0.69), mp.WOOD, mp.OAK, back=False)),
    'planter_box': ('solid', mp.planter_box(PAINT, (0.78, 0.775, 0.76), STEEL * 1.2)),
    'sale_bin': ('solid', mp.p_sale_bin), 'road_barrier': ('solid', p_road_barrier),
    'mannequin_group': ('breaks', mp.p_mannequin_group), 'perfume_case': ('breaks', mp.p_perfume_case), 'arcade_cabinet': ('breaks', mp.arcade()), 'popcorn_cart': ('breaks', mp.p_popcorn_cart),
    'sale_banner': ('hangs', mp.p_sale_banner), 'hanging_sign': ('hangs', mp.p_hanging_sign),
    'display_car': ('explodes', mp.car('#8f1512')), 'food_cart': ('explodes', mp.food_cart()),
}
EYES = dict(landmark=[((-15, 7.0, -9.5), (6, 0.5, 2), 20), ((9, 6.3, 9.6), (-6, 1, -4), 20)])
SHEET = dict(title='MEGAMALL', under='Two times of day: a busy open day, and closing time.', times=dict(open_day='Daylight down the long skylight', closing_time='Half the lamps out, shops shutting'),
             layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32)], views=dict(wide=((-46, -54, 34), (0, 6, 4), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), hall=((-14, -2, 1.8), (6, 1, 4.0), 22)), gain=dict(open_day=-0.35), close_time='open_day', close=[
                 ('The rink and its rail', (-14, -6, 1.7), (4, 2, 1.0), 28), ('Shop fronts', (-15.5, 21, 1.7), (-24, 30, 2.6), 26), ('Column panels', (-14, 36, 1.7), (-8, 20, 3.0), 30)])
ml.setup(globals(), 'megamall')
MOST_SETS, STAND_IN = 10, {ml.LEAF: 'leaf_cards_fine'}
block, lights, stopper, prop, horizon = (globals()[k] for k in ('block', 'lights', 'stopper', 'prop', 'horizon'))

if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'megamall')
