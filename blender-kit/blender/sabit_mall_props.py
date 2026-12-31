"""Props, carts and cars of the four malls. Each function builds one, standing on the ground at the origin, front towards +z."""
import math

import numpy as np

import sabit_divisoria as sd
import sabit_vehicles as sv
import sabit_wild as w
from sabit_malls import ACROSS, BLACK, CHROME, CLOTH, DARK, GLASS, GLOW, I3, LYING, METAL, PAINT, PH, PW, ROOM_H, RUBBER, STEEL, WARM, WHITE, block3, dummy, fern, flat, lin, picture, quad, rod, turn
from sabit_wild import rnd, coarse

WOOD = 'narra_wood'
OAK, WALNUT = (2.1, 1.85, 1.5), (1.25, 1.05, 0.9)
GOODS = [lin(c) for c in ('#c8342c', '#24539a', '#e0a02c', '#2f8a5a', '#ece6d8', '#d9738f', '#5a8fb8', '#8a5a34')]
pick = lambda *k: GOODS[int(rnd(*k) * 8) % 8]
LACQUER = 'car_paint'


def n_(m, a, b=None, c=None):
    return (a, b or max(5, round(a * 0.6)), c or max(4, round(a * 0.4)))[coarse(m)]


def disc(m, mat, r, t, at, tint, n=18, R=LYING):
    m.lathe(mat, [(r, 0), (r, t)], n_(m, n), at, R, tint)


def words(m, text, x, y, z, wide, tall, tint, mat=PAINT):
    m.push(x, y, z)
    sd.write(m, mat, text, (0, 0, 0), wide, tall, tint)
    m.pop()


def small_poster(m, x0, x1, y0, y1, z, k):
    picture(m, x0, x1, y0, y1, z, ((k % 8) * 256, 7 * ROOM_H + 8 * 112, 256, 176), (0.9,) * 3)


def castor(m, x, z, r=0.05):
    m.lathe(RUBBER, [(r, -0.018), (r, 0.018)], n_(m, 10), (x, r, z), ACROSS, BLACK * 2)
    m.box(METAL, 0.05, 0.05, 0.05, (x, 2 * r + 0.01, z), tint=STEEL * 0.7)


# ------------------------------------------------------------------ stands and benches
def _kiosk(m, wood, tint, accent, top, name):
    """2.4 x 1.2 x 1.4: a sales stand with counters all round, glass cases on top, goods inside."""
    block3(m, wood, -1.16, 1.16, 0.08, 0.78, -0.66, 0.66, tint, bevel=0.012)
    block3(m, DARK, -1.1, 1.1, 0, 0.08, -0.6, 0.6, BLACK)
    block3(m, PAINT, -1.2, 1.2, 0.78, 0.83, -0.7, 0.7, top, bevel=0.012)
    block3(m, PAINT, -1.17, 1.17, 0.58, 0.7, -0.67, 0.67, accent)
    for s in (0, 1):
        m.push(0, 0, 0, s * math.pi)
        words(m, name, 0, 0.64, 0.673, 2.0, 0.085, WHITE)
        block3(m, GLOW, -1.1, 1.1, 0.1, 0.125, 0.665, 0.672, WARM * 0.5, skip=('-z',))
        for q in range(n_(m, 15, 8, 1)):
            x = -1.08 + q * 2.16 / max(1, n_(m, 15, 8, 1) - 1)
            block3(m, wood, x - 0.02, x + 0.02, 0.14, 0.56, 0.655, 0.685, np.asarray(tint) * 0.8, skip=('-z', '-y', '+y'))
        m.pop()
    for x0, x1 in ((-1.15, -0.05), (0.05, 1.15)):                            # cases
        quad(m, GLASS, x0, x1, 0.83, 1.17, 0.64, (0.8, 0.9, 0.9))
        m.push(0, 0, 0, math.pi)
        quad(m, GLASS, -x1, -x0, 0.83, 1.17, 0.64, (0.8, 0.9, 0.9))
        m.pop()
        block3(m, PAINT, x0, x1, 1.17, 1.195, -0.65, 0.65, top)
        for x in (x0 + 0.012, x1 - 0.012):
            for z in (-0.635, 0.635):
                block3(m, METAL, x - 0.012, x + 0.012, 0.83, 1.17, z - 0.012, z + 0.012, STEEL * 1.4, skip=('-y', '+y'))
        if coarse(m) == 0:
            for q in range(6):
                for z in (-0.38, 0.0, 0.38):
                    x, c = x0 + 0.12 + q * 0.172, pick(q, z, x0)
                    if (q + (z > 0)) % 3 == 0:
                        m.lathe(PAINT, [(0.04, 0), (0.045, 0.12), (0.02, 0.15), (0.02, 0.19)], 8, (x, 0.84, z), tint=c)
                    elif q % 3 == 1:
                        m.box(PAINT, 0.12, 0.10, 0.09, (x, 0.89, z), turn(rnd(q, z)), c, bevel=0.012)
                    else:
                        m.lathe(PAINT, [(0.05, 0), (0.06, 0.03), (0.045, 0.09), (0, 0.10)], 9, (x, 0.84, z), tint=c)
        else:
            block3(m, PAINT, x0 + 0.1, x1 - 0.1, 0.84, 0.94, -0.45, 0.45, pick(x0))


def kiosk(wood, tint, accent, top, name):
    return lambda m: _kiosk(m, wood, tint, lin(accent), np.asarray(top), name)


def bench(m, base, base_tint, seat, seat_tint, back=True, h=0.45):
    """2.4 m: a slab on two blocks with a low back between two boxes of plants."""
    for s in (-1, 1):
        block3(m, base, s * 1.2 - (0.42 if s > 0 else 0), s * 1.2 + (0.42 if s < 0 else 0), 0, 0.62, -0.42, 0.42, base_tint, bevel=0.02)
        block3(m, PAINT, s * 0.99 - 0.17, s * 0.99 + 0.17, 0.6, 0.625, -0.38, 0.38, (0.04, 0.03, 0.02))
        for q in range((4, 3, 2)[coarse(m)]):
            fern(m, s * 0.99 + (rnd(q, s) - 0.5) * 0.18, 0.6, -0.24 + 0.16 * q, 0.34, q + 3 * s)
    block3(m, base, -0.6, 0.6, 0, h - 0.07, -0.2, 0.2, np.asarray(base_tint) * 0.7)
    k = 5
    for q in range(k):
        z = -0.32 + q * 0.16
        block3(m, seat, -0.79, 0.79, h - 0.06, h, z - 0.07, z + 0.07, seat_tint, bevel=0.012)
    if back:
        for q in range(3):
            block3(m, seat, -0.79, 0.79, 0.58 + q * 0.13, 0.68 + q * 0.13, -0.41 - 0.0, -0.375, seat_tint, bevel=0.01)
        for s in (-0.55, 0.55):
            block3(m, METAL, s - 0.02, s + 0.02, 0.3, 0.94, -0.375, -0.35, BLACK * 3)


def planter_box(base, tint, rim):
    def f(m):
        """2.2 x 1.1 x 1.0, leaves included."""
        block3(m, base, -1.1, 1.1, 0.05, 0.62, -0.5, 0.5, tint, bevel=0.03)
        block3(m, DARK, -1.04, 1.04, 0, 0.05, -0.44, 0.44, BLACK)
        block3(m, PAINT, -1.1, 1.1, 0.62, 0.66, -0.5, 0.5, rim, bevel=0.012)
        block3(m, PAINT, -1.02, 1.02, 0.655, 0.665, -0.42, 0.42, (0.04, 0.03, 0.02))
        n = (11, 8, 4)[coarse(m)]
        for q in range(n):
            x, z = -0.86 + 1.72 * q / (n - 1), (0.22 if q % 2 else -0.2) + 0.1 * (rnd(q) - 0.5)
            fern(m, x, 0.62, z, 0.40 + 0.12 * rnd(q, 2), q)
        if coarse(m) == 0:
            for q in range(26):
                x, z = (rnd(q, 4) - 0.5) * 1.95, (rnd(q, 5) - 0.5) * 0.78
                m.lathe(CLOTH, [(0, 0), (0.05, 0.03), (0.035, 0.07), (0, 0.06)], 6, (x, 0.72 + 0.1 * rnd(q, 6), z), tint=lin(('#d8dce0', '#e0a0a8', '#e8c860')[q % 3]) * 0.8)
    return f


def p_sale_bin(m):
    """1.6 x 1.0 x 1.2: a wire bin heaped with folded clothes, SALE on the side."""
    for x in (-0.76, 0.76):
        for z in (-0.56, 0.56):
            block3(m, METAL, x - 0.02, x + 0.02, 0.1, 0.92, z - 0.02, z + 0.02, STEEL * 1.4)
            castor(m, x, z)
    for y in (0.34, 0.92):
        for z in (-0.56, 0.56):
            rod(m, (-0.76, y, z), (0.76, y, z), 0.012, STEEL * 1.4)
        for x in (-0.76, 0.76):
            rod(m, (x, y, -0.56), (x, y, 0.56), 0.012, STEEL * 1.4)
    if coarse(m) < 2:
        k = (22, 10)[coarse(m)]
        for q in range(k + 1):
            x = -0.76 + 1.52 * q / k
            for z in (-0.56, 0.56):
                m.box(METAL, 0.006, 0.58, 0.006, (x, 0.63, z), tint=STEEL * 1.5, skip=('-y', '+y'))
        for q in range(int(k * 0.75) + 1):
            z = -0.56 + 1.12 * q / int(k * 0.75)
            for x in (-0.76, 0.76):
                m.box(METAL, 0.006, 0.58, 0.006, (x, 0.63, z), tint=STEEL * 1.5, skip=('-y', '+y'))
    block3(m, PAINT, -0.74, 0.74, 0.35, 0.72, -0.54, 0.54, (0.5, 0.47, 0.42), skip=('-y',))
    for q in range((46, 20, 8)[coarse(m)]):
        x, z = (rnd(q, 1) - 0.5) * 1.2, (rnd(q, 2) - 0.5) * 0.85
        y = 0.72 + 0.17 * (1 - abs(x) / 0.8) * (0.5 + rnd(q, 3))
        a, b = rnd(q, 4) * 6.3, (rnd(q, 5) - 0.5) * 0.7
        R = turn(a) @ np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
        m.box(CLOTH, 0.34, 0.05, 0.26, (x, y, z), R, pick(q, 6) * (0.7 + 0.4 * rnd(q, 7)), bevel=0.02)
    for s in (0, 1):
        m.push(0, 0, 0, s * math.pi)
        block3(m, PAINT, -0.42, 0.42, 0.42, 0.8, 0.565, 0.58, lin('#c8241c'))
        words(m, 'SALE', 0, 0.61, 0.583, 0.7, 0.24, WHITE)
        m.pop()


# ------------------------------------------------------------------ what breaks
def p_mannequin_group(m):
    block3(m, PAINT, -0.7, 0.7, 0, 0.1, -0.4, 0.4, WHITE, bevel=0.01)
    block3(m, GLOW, -0.68, 0.68, 0.005, 0.02, 0.39, 0.403, WARM * 0.5)
    for q, (x, z, a) in enumerate(((-0.42, 0.02, 0.25), (0.02, -0.08, -0.1), (0.44, 0.05, -0.35))):
        dummy(m, x, z, a, 11 + q * 3, 0.1)


def p_perfume_case(m):
    block3(m, PAINT, -0.6, 0.6, 0.05, 0.62, -0.3, 0.3, (0.05, 0.045, 0.05), bevel=0.01)
    block3(m, METAL, -0.6, 0.6, 0, 0.05, -0.28, 0.28, (0.7, 0.55, 0.3))
    for y in (0.62, 0.95, 1.38):
        block3(m, PAINT if y != 0.95 else GLASS, -0.6, 0.6, y, y + 0.02, -0.3, 0.3, WHITE)
    for z in (0.295, -0.295):
        m.push(0, 0, 0, 0 if z > 0 else math.pi)
        quad(m, GLASS, -0.6, 0.6, 0.64, 1.38, 0.295, (0.8, 0.88, 0.88))
        m.pop()
    for x in (-0.59, 0.59):
        for z in (-0.29, 0.29):
            block3(m, METAL, x - 0.01, x + 0.01, 0.62, 1.4, z - 0.01, z + 0.01, (0.75, 0.6, 0.32), skip=('-y', '+y'))
    block3(m, GLOW, -0.56, 0.56, 1.36, 1.375, -0.25, 0.25, WARM * 0.8)
    if coarse(m) < 2:
        for y in (0.64, 0.97):
            for q in range((9, 5)[coarse(m)]):
                for z in (-0.13, 0.12):
                    x, c, h = -0.5 + q * 1.0 / ((9, 5)[coarse(m)] - 1), pick(q, y, z) * 0.7 + 0.2, 0.09 + 0.09 * rnd(q, y, z)
                    if q % 2:
                        m.box(PAINT, 0.07, h, 0.04, (x, y + h / 2, z), tint=c, bevel=0.012)
                    else:
                        m.lathe(PAINT, [(0.03, 0), (0.042, h * 0.5), (0.02, h)], 8, (x, y, z), tint=c)
                    m.lathe(METAL, [(0.013, h), (0.013, h + 0.035)], 6, (x, y, z), tint=(0.8, 0.65, 0.35))


def arcade(name='STAR CHASER'):
    def f(m):
        """0.8 x 1.8 x 0.9: a cabinet with a lit screen, stick and buttons."""
        P = [(-0.44, 0), (0.36, 0), (0.36, 0.82), (0.44, 0.92), (0.20, 1.06), (0.08, 1.5), (0.30, 1.6), (0.30, 1.8), (-0.44, 1.8)]
        c = lin('#2a3f8f')
        for s in (-1, 1):
            v = [(s * 0.40, y, z) for z, y in P] + [(s * 0.36, y, z) for z, y in P]
            f_ = [tuple(range(9)), tuple(range(9, 18))[::-1]] + [(j, (j + 1) % 9, (j + 1) % 9 + 9, j + 9) for j in range(9)]
            m.add(PAINT, v, f_ if s < 0 else [q[::-1] for q in f_], tint=c)
            m.push(s * 0.402, 0, 0, s * math.pi / 2)
            m.add(PAINT, [(-0.28, 0.35, 0), (0.05, 0.35, 0), (0.25, 1.35, 0), (0.1, 1.35, 0)], [(0, 1, 2, 3)], tint=lin('#e8a02c'))
            m.add(PAINT, [(-0.36, 0.35, 0), (-0.31, 0.35, 0), (0.07, 1.35, 0), (0.02, 1.35, 0)], [(0, 1, 2, 3)], tint=lin('#d8432f'))
            m.pop()
        block3(m, DARK, -0.36, 0.36, 0.02, 0.84, -0.42, 0.33, BLACK * 1.5)
        block3(m, DARK, -0.36, 0.36, 0.84, 1.78, -0.42, 0.06, BLACK * 1.5)
        R = np.array([[1, 0, 0], [0, 0.965, 0.262], [0, -0.262, 0.965]])
        m.push(0, 0, 0)
        for x0, x1, y0, y1, d, mat, t in [(-0.29, 0.29, -0.2, 0.2, 0.0, GLOW, lin('#10204a') * 1.2)]:
            m.box(mat, x1 - x0, y1 - y0, 0.01, (0, 1.29, 0.145), R, t)
        for q in range(16 if coarse(m) == 0 else 5):                         # what is on the screen
            x, y = (rnd(q, 1) - 0.5) * 0.48, (rnd(q, 2) - 0.5) * 0.32
            m.box(GLOW, 0.03 + 0.06 * rnd(q, 3), 0.02 + 0.03 * rnd(q, 4), 0.004, tuple(np.array((0, 1.29, 0.145)) + R @ np.array((x, y, 0.008))), R, pick(q, 5) * 1.6)
        m.pop()
        m.box(PAINT, 0.72, 0.03, 0.30, (0, 0.99, 0.30), np.array([[1, 0, 0], [0, 0.87, -0.5], [0, 0.5, 0.87]]).T, BLACK * 3)
        rod(m, (-0.18, 0.97, 0.31), (-0.18, 1.09, 0.35), 0.009, STEEL * 1.5)
        m.lathe(PAINT, [(0, -0.03), (0.022, -0.02), (0.03, 0), (0.022, 0.02), (0, 0.03)], n_(m, 10), (-0.18, 1.11, 0.355), tint=lin('#c8241c'))
        for q in range(6):
            m.lathe(PAINT, [(0.022, 0), (0.018, 0.018)], n_(m, 9), (0.02 + 0.075 * (q % 3), 1.0 + 0.03 * (q // 3), 0.33 - 0.05 * (q // 3)), tint=pick(q, 9))
        block3(m, GLOW, -0.355, 0.355, 1.6, 1.79, 0.29, 0.305, lin('#e8a02c') * 0.9)
        words(m, name, 0, 1.695, 0.309, 0.62, 0.09, lin('#7a1210'), GLOW)
        block3(m, METAL, -0.12, 0.12, 0.35, 0.65, 0.33, 0.345, STEEL * 0.6)
        for x in (-0.05, 0.05):
            block3(m, GLOW, x - 0.012, x + 0.012, 0.52, 0.56, 0.345, 0.35, lin('#e02818'))
    return f


def cart_frame(m, wide, deep, y0, colour, wheels=True):
    """A tray on two spoked wheels and two feet."""
    block3(m, PAINT, -wide / 2, wide / 2, y0, y0 + 0.08, -deep / 2, deep / 2, colour, bevel=0.012)
    if wheels:
        r = 0.27
        for s in (-1, 1):
            at = (s * (wide / 2 - 0.02), r, -0.0)
            P = [(at[0], r + math.sin(a) * r, math.cos(a) * r) for a in np.linspace(0, 2 * math.pi, n_(m, 24) + 1)]
            m.tube(RUBBER, P, 0.022, n_(m, 6), BLACK * 2)
            for q in range(n_(m, 10)):
                a = q * 2 * math.pi / n_(m, 10)
                rod(m, at, (at[0], r + math.sin(a) * r * 0.95, math.cos(a) * r * 0.95), 0.008, lin('#a8842c'), 4)
            m.lathe(METAL, [(0.045, -0.05), (0.045, 0.05)], n_(m, 10), at, ACROSS, lin('#a8842c'))
        rod(m, (-wide / 2, r, 0), (wide / 2, r, 0), 0.02, BLACK * 3)


def p_popcorn_cart(m):
    """1.2 x 1.7 x 0.8"""
    red = lin('#a81e1a')
    cart_frame(m, 1.1, 0.6, 0.5, red)
    block3(m, PAINT, -0.5, 0.5, 0.56, 0.78, -0.32, 0.32, red, bevel=0.012)
    words(m, 'POPCORN', 0, 0.67, 0.323, 0.8, 0.12, lin('#f0d27a'))
    for x in (-0.46, 0.46):
        for z in (-0.3, 0.3):
            block3(m, METAL, x - 0.015, x + 0.015, 0.78, 1.42, z - 0.015, z + 0.015, lin('#c89a3c'), skip=('-y', '+y'))
    for a in range(4):
        m.push(0, 0, 0, a * math.pi / 2)
        hw, z = (0.46, 0.3) if a % 2 == 0 else (0.3, 0.46)
        quad(m, GLASS, -hw, hw, 0.79, 1.42, z, (0.85, 0.9, 0.9))
        m.pop()
    m.lathe(PAINT, [(0.62, 1.42), (0.6, 1.47), (0.36, 1.6), (0.1, 1.68), (0, 1.7)], n_(m, 4, 4, 4), (0, 0, 0), tint=red, phase=math.pi / 4, squash=0.66, smooth=False)
    m.box(GLOW, 0.7, 0.015, 0.4, (0, 1.41, 0), tint=WARM)
    m.lathe(METAL, [(0.12, 1.12), (0.15, 1.2), (0.15, 1.27), (0, 1.29)], n_(m, 14), (0.12, 0, 0), tint=STEEL * 1.4)
    c = lin('#f2dc98')
    m.add(PAINT, *_heap(m, 0.44, 0.28, 0.79, 0.24, 9), tint=c * 0.85)
    for q in range((90, 24, 0)[coarse(m)]):
        x, z = (rnd(q, 1) - 0.5) * 0.8, (rnd(q, 2) - 0.5) * 0.5
        y = 0.79 + 0.24 * (1 - (x / 0.5) ** 2) * (1 - (z / 0.34) ** 2) * 0.9
        m.lathe(PAINT, [(0, -0.018), (0.022, 0), (0, 0.02)], 5, (x, y + 0.02, z), tint=c * (0.8 + 0.3 * rnd(q, 3)))
    m.tube(METAL, [(-0.5, 0.72, -0.3), (-0.5, 0.86, -0.42), (0.5, 0.86, -0.42), (0.5, 0.72, -0.3)], 0.014, n_(m, 7), lin('#c89a3c'))


def _heap(m, a, b, y, h, n):
    n = (n, 5, 3)[coarse(m)]
    X, Z = np.linspace(-a, a, n), np.linspace(-b, b, n)
    v = [(x, y + h * (1 - (x / a) ** 2 * 0.95) * (1 - (z / b) ** 2 * 0.95), z) for z in Z for x in X]
    return v, [(j * n + i, (j + 1) * n + i, (j + 1) * n + i + 1, j * n + i + 1) for j in range(n - 1) for i in range(n - 1)]


def p_phone_booth(m):
    """0.9 x 2.1 x 0.9, orange, 1970s."""
    c = lin('#c8541e')
    block3(m, METAL, -0.45, 0.45, 0, 0.06, -0.45, 0.45, STEEL * 0.6)
    block3(m, PAINT, -0.45, 0.45, 1.88, 2.1, -0.45, 0.45, c, bevel=0.05)
    block3(m, PAINT, -0.45, 0.45, 0.06, 1.88, -0.45, -0.41, c)
    for s in (0, 1, 3):
        m.push(0, 0, 0, s * math.pi / 2)
        words(m, 'TELEPHONE', 0, 1.99, 0.452, 0.72, 0.09, WHITE)
        m.pop()
    for s in (-1, 1):
        block3(m, PAINT, s * 0.45 - (0.03 if s > 0 else 0), s * 0.45 + (0.03 if s < 0 else 0), 0.06, 0.75, -0.42, 0.42, c * 0.9)
        m.push(0, 0, 0, s * math.pi / 2)
        quad(m, GLASS, -0.4, 0.4, 0.75, 1.88, 0.44, (0.8, 0.86, 0.8))
        m.pop()
        block3(m, PAINT, s * 0.43 - 0.025, s * 0.43 + 0.025, 0.06, 1.88, 0.38, 0.44, c, bevel=0.01)
        block3(m, PAINT, s * 0.43 - 0.025, s * 0.43 + 0.025, 0.06, 1.88, -0.44, -0.38, c)
    block3(m, GLOW, -0.3, 0.3, 1.86, 1.878, -0.3, 0.3, WARM * 0.7)
    block3(m, PAINT, -0.16, 0.16, 1.1, 1.55, -0.41, -0.26, BLACK * 2, bevel=0.02)
    m.lathe(METAL, [(0.075, 0), (0.075, 0.012)], n_(m, 16), (0, 1.32, -0.26), LYING, STEEL * 1.3)
    for q in range(10 if coarse(m) == 0 else 0):
        a = q * 0.55
        m.lathe(DARK, [(0.011, 0), (0.011, 0.004)], 7, (math.sin(a) * 0.052, 1.32 + math.cos(a) * 0.052, -0.247), LYING, BLACK)
    m.tube(PAINT, [(-0.24, 1.22, -0.30), (-0.26, 1.28, -0.27), (-0.26, 1.42, -0.27), (-0.24, 1.48, -0.30)], 0.024, n_(m, 8), BLACK * 2)
    m.tube(DARK, [(-0.24, 1.22, -0.3), (-0.22, 0.95, -0.24), (-0.1, 0.9, -0.24), (-0.05, 1.1, -0.28)], 0.008, 4, BLACK * 2)
    block3(m, METAL, -0.38, 0.38, 0.9, 0.93, -0.41, -0.1, STEEL)


def p_record_bin(m):
    """1.4 x 1.0 x 0.7: sleeves to leaf through."""
    block3(m, WOOD, -0.7, 0.7, 0.28, 0.72, -0.35, 0.35, WALNUT, skip=('+y',))
    block3(m, WOOD, -0.68, 0.68, 0.34, 0.36, -0.33, 0.33, WALNUT)
    for x in (-0.66, 0.66):
        for z in (-0.31, 0.31):
            block3(m, WOOD, x - 0.03, x + 0.03, 0, 0.28, z - 0.03, z + 0.03, np.array(WALNUT) * 0.7)
    R = np.array([[1, 0, 0], [0, 0.96, -0.28], [0, 0.28, 0.96]])
    for a in range(4):
        n = (13, 6, 3)[coarse(m)]
        for q in range(n):
            x, z = -0.51 + a * 0.34, -0.26 + 0.5 * q / (n - 1)
            c = pick(a, q, 3) * (0.5 + 0.6 * rnd(a, q))
            m.box(PAINT, 0.31, 0.31, 0.008, (x, 0.79 + 0.025 * rnd(q, a), z), R, c)
            if q == n - 1 and coarse(m) == 0:
                p = np.array((x, 0.79 + 0.025 * rnd(q, a), z)) + R @ np.array((0, -0.01, 0.006))
                m.lathe(PAINT, [(0.09, 0), (0.09, 0.002)], 18, tuple(p), R @ LYING, pick(a, 5))
                m.lathe(PAINT, [(0.045, 0), (0.045, 0.004)], 14, tuple(p), R @ LYING, pick(a, 6))
    block3(m, PAINT, -0.4, 0.4, 0.4, 0.6, 0.351, 0.36, lin('#e0a83a'))
    words(m, 'ANY THREE', 0, 0.5, 0.363, 0.7, 0.1, lin('#5a1f14'))


def p_shoe_rack(m):
    """1.6 x 1.6 x 0.4"""
    for x in (-0.78, 0, 0.78):
        block3(m, WOOD, x - 0.02, x + 0.02, 0, 1.6, -0.2, 0.18, WALNUT)
    block3(m, WOOD, -0.78, 0.78, 0, 1.6, -0.2, -0.185, np.array(WALNUT) * 0.7)
    for f in range(6):
        y = 0.1 + f * 0.27
        block3(m, WOOD, -0.78, 0.78, y - 0.02, y, -0.19, 0.2, WALNUT)
        if coarse(m) < 2:
            for q in range((10, 6)[coarse(m)]):
                x, c = -0.68 + q * 1.36 / ((10, 6)[coarse(m)] - 1) , pick(f, q // 2, 1) * 0.6
                shoe(m, x, y, 0.0, 0.15 if q % 2 else -0.05, c)
    block3(m, WOOD, -0.8, 0.8, 1.58, 1.61, -0.2, 0.2, WALNUT)


def shoe(m, x, y, z, yaw, c):
    m.push(x, y, z, yaw)
    m.box(PAINT, 0.09, 0.03, 0.27, (0, 0.015, 0), tint=np.asarray(c) * 0.3 + 0.03, bevel=0.0)
    P = [(-0.13, 0.03, 0.045), (-0.13, 0.12, 0.036), (-0.05, 0.13, 0.034), (0.02, 0.085, 0.036), (0.09, 0.06, 0.040), (0.13, 0.035, 0.030)]
    v = [(s * a, yy, zz) for zz, yy, a in P for s in (-1, 1)] + [(s * a * 1.15, 0.028, zz) for zz, yy, a in P for s in (-1, 1)]
    f = []
    for i in range(1, 5):
        a, b = 2 * i, 2 * i + 2
        f += [(a, b, b + 1, a + 1), (a + 12, b + 12, b, a), (a + 1, b + 1, b + 13, a + 13)]
    f += [(0, 2, 3, 1)]
    m.add(PAINT, v, f, tint=c)
    m.pop()


def cafe_set(c, wood=OAK):
    def f(m):
        """1.4 x 1.0 x 1.4: a round table with two chairs, cups and a cake."""
        m.lathe(PAINT, [(0.36, 0.72), (0.37, 0.735), (0.36, 0.75)], n_(m, 26), tint=WHITE)
        m.lathe(METAL, [(0.22, 0), (0.22, 0.015), (0.03, 0.04), (0.03, 0.72)], n_(m, 14), tint=BLACK * 3)
        for s in (-1, 1):
            m.push(s * 0.47, 0, 0.12 * s, -s * math.pi / 2)
            m.box(WOOD, 0.4, 0.035, 0.4, (0, 0.45, 0), tint=wood, bevel=0.012)
            for q in range(3):
                m.box(WOOD, 0.38, 0.06, 0.02, (0, 0.64 + q * 0.12, -0.2 - 0.012 * q), tint=wood, bevel=0.008)
            for a in (-1, 1):
                rod(m, (a * 0.18, 0, -0.22), (a * 0.18, 0.98, -0.215), 0.012, lin(c), 7)
                rod(m, (a * 0.18, 0, 0.2), (a * 0.18, 0.44, 0.17), 0.012, lin(c), 7)
            m.pop()
        for x, z in ((-0.17, 0.08), (0.18, -0.06)):
            m.lathe(PAINT, [(0.07, 0.752), (0.08, 0.762)], n_(m, 14), (x, 0, z), tint=WHITE)
            m.lathe(PAINT, [(0.025, 0.762), (0.04, 0.80), (0.042, 0.83), (0.036, 0.825), (0.03, 0.80)], n_(m, 12), (x, 0, z), tint=WHITE, caps=(True, False))
            m.lathe(PAINT, [(0.036, 0.815), (0, 0.816)], n_(m, 10), (x, 0, z), tint=(0.09, 0.04, 0.02), caps=(False, False))
        m.lathe(PAINT, [(0.05, 0.752), (0.05, 0.80), (0, 0.805)], n_(m, 12), (0.02, 0, 0.2), tint=lin('#c88a4a'))
    return f


def p_book_table(m):
    """1.6 x 0.9 x 0.9"""
    block3(m, WOOD, -0.8, 0.8, 0.68, 0.73, -0.45, 0.45, OAK, bevel=0.01)
    for x in (-0.74, 0.74):
        for z in (-0.39, 0.39):
            block3(m, WOOD, x - 0.035, x + 0.035, 0, 0.68, z - 0.035, z + 0.035, OAK)
    block3(m, WOOD, -0.74, 0.74, 0.2, 0.23, -0.39, 0.39, OAK)
    if coarse(m) < 2:
        for q in range(5):
            for j in range(3):
                n = 1 + int(rnd(q, j) * 5)
                x, z = -0.62 + q * 0.31, -0.28 + j * 0.28
                if coarse(m):
                    m.box(PAINT, 0.2, 0.03 * n, 0.26, (x, 0.73 + 0.015 * n, z), tint=pick(q, j, 1))
                    continue
                for k in range(n):
                    a = turn((rnd(q, j, k) - 0.5) * 0.16)
                    m.box(PAINT, 0.19, 0.022, 0.25, (x, 0.744 + k * 0.03, z), a, (0.72, 0.68, 0.58))
                    m.box(PAINT, 0.195, 0.004, 0.256, (x, 0.757 + k * 0.03, z), a, pick(q, j, k, 1) * 0.8)
                m.box(PAINT, 0.12, 0.002, 0.06, (x, 0.761 + (n - 1) * 0.03, z + 0.04), tint=(0.8, 0.77, 0.7))
        for j in range(12 if coarse(m) == 0 else 0):
            m.box(PAINT, 0.03 + 0.03 * rnd(j), 0.24, 0.17, (-0.62 + j * 0.11, 0.35, 0), tint=pick(j, 5) * 0.8)


def p_grocery_shelf(m):
    """2.0 x 1.7 x 0.6: tins, boxes and bottles on both sides."""
    block3(m, PAINT, -1, 1, 0, 0.12, -0.3, 0.3, BLACK * 3)
    block3(m, PAINT, -1, 1, 0.12, 1.7, -0.015, 0.015, WHITE * 0.9)
    for x in (-0.985, 0.985):
        block3(m, PAINT, x - 0.015, x + 0.015, 0.12, 1.7, -0.28, 0.28, WHITE)
    for f in range(4):
        y = 0.14 + f * 0.4
        block3(m, PAINT, -0.98, 0.98, y - 0.025, y, -0.29, 0.29, WHITE)
        for s in (0, 1):
            m.push(0, 0, 0, s * math.pi)
            quad(m, PAINT, -0.98, 0.98, y - 0.045, y + 0.0, 0.295, lin('#e0b83a'))
            if coarse(m) < 2:
                x, q = -0.93, 0
                while x < 0.86:
                    q += 1
                    c = pick(f, s, q // 3, 2)
                    kind = int(rnd(f, s, q // 3) * 3)
                    if kind == 0 and coarse(m) == 0:
                        m.lathe(PAINT, [(0.042, 0), (0.042, 0.13)], 9, (x + 0.045, y, 0.2), tint=c)
                        m.lathe(PAINT, [(0.043, 0.035), (0.043, 0.09)], 9, (x + 0.045, y, 0.2), tint=pick(q // 3, 8), caps=(False, False))
                        x += 0.095
                    elif kind == 1 and coarse(m) == 0:
                        m.lathe(PAINT, [(0.038, 0), (0.04, 0.15), (0.015, 0.21), (0.015, 0.26)], 8, (x + 0.045, y, 0.2), tint=c)
                        x += 0.095
                    else:
                        h = 0.18 + 0.12 * rnd(q // 3, f)
                        m.box(PAINT, 0.13, h, 0.12, (x + 0.07, y + h / 2, 0.19), tint=c)
                        quad(m, PAINT, x + 0.025, x + 0.115, y + h * 0.35, y + h * 0.75, 0.252, pick(q // 3, 7))
                        x += 0.145
            m.pop()


def p_balloon_cart(m):
    """1.0 x 1.8 x 0.8"""
    cart_frame(m, 0.86, 0.56, 0.45, lin('#2f6fa8'))
    block3(m, PAINT, -0.4, 0.4, 0.52, 0.85, -0.26, 0.26, lin('#e8d8a8'), bevel=0.02)
    words(m, 'BALLOONS', 0, 0.69, 0.263, 0.66, 0.1, lin('#c8342c'))
    rod(m, (0, 0.85, 0), (0, 1.3, 0), 0.012, STEEL)
    for q in range((15, 11, 7)[coarse(m)]):
        a, r = q * 2.4, 0.33 * math.sqrt((q + 0.5) / 15)
        x, z, y = math.sin(a) * r, math.cos(a) * r, 1.62 - r * 0.6
        m.lathe(PAINT, [(0, -0.15), (0.06, -0.11), (0.115, 0.0), (0.10, 0.075), (0.05, 0.12), (0, 0.13)], n_(m, 12), (x, y, z), tint=GOODS[(q * 3) % 7] * 0.95 + 0.02)
        rod(m, (0, 0.95, 0), (x, y - 0.15, z), 0.003, WHITE, 3)


def p_ice_box(m):
    """1.1 x 1.0 x 0.7: a cooler with ice and bottles."""
    c = lin('#c8302a')
    block3(m, PAINT, -0.55, 0.55, 0.12, 0.82, -0.35, 0.35, c, bevel=0.05)
    block3(m, PAINT, -0.55, 0.55, 0.74, 0.82, -0.355, 0.355, WHITE, bevel=0.02)
    for x in (-0.48, 0.48):
        for z in (-0.28, 0.28):
            castor(m, x, z)
    words(m, 'ICE COLD', 0, 0.45, 0.352, 0.8, 0.16, WHITE)
    m.add(PAINT, *_heap(m, 0.5, 0.3, 0.8, 0.07, 7), tint=(0.62, 0.75, 0.82))
    for q in range((26, 10, 0)[coarse(m)]):
        m.box(PAINT, 0.05, 0.05, 0.05, ((rnd(q, 1) - 0.5) * 0.9, 0.85, (rnd(q, 2) - 0.5) * 0.5), turn(q) @ np.array([[1, 0, 0], [0, 0.8, -0.6], [0, 0.6, 0.8]]), (0.7, 0.82, 0.88), bevel=0.01)
    for q in range((9, 6, 3)[coarse(m)]):
        x, z = -0.42 + q * 0.105, (0.14 if q % 2 else -0.12)
        m.lathe(PAINT, [(0.035, 0), (0.035, 0.11), (0.014, 0.16), (0.014, 0.21)], n_(m, 9), (x, 0.8, z), tint=lin(('#2f8a5a', '#e08a24', '#5a3018')[q % 3]))
        m.lathe(METAL, [(0.018, 0.205), (0.018, 0.222)], n_(m, 8), (x, 0.8, z), tint=STEEL * 1.3)


def p_parasol(m):
    """2.2 x 2.4 x 2.2"""
    m.lathe(PAINT, [(0.3, 0), (0.3, 0.08), (0.05, 0.12)], n_(m, 18), tint=WHITE * 0.7)
    rod(m, (0, 0.08, 0), (0, 2.35, 0), 0.025, (0.6, 0.55, 0.45), 9, PAINT)
    n = 8
    for q in range(n):
        a, b = q * 2 * math.pi / n, (q + 1) * 2 * math.pi / n
        A, B = np.array((math.sin(a), 0, math.cos(a))), np.array((math.sin(b), 0, math.cos(b)))
        c = lin('#d8742c') if q % 2 else WHITE
        v = [(0, 2.38, 0), tuple(A * 1.1 + (0, 1.98, 0)), tuple(B * 1.1 + (0, 1.98, 0)), tuple(A * 1.1 + (0, 1.84, 0)), tuple(B * 1.1 + (0, 1.84, 0))]
        m.add(CLOTH, v, [(0, 1, 2), (2, 1, 0), (1, 3, 4, 2), (2, 4, 3, 1)], tint=c)
        rod(m, (0, 1.7, 0), tuple(A * 0.7 + (0, 2.1, 0)), 0.008, STEEL, 4)
    m.lathe(PAINT, [(0.5, 0.7), (0.5, 0.73)], n_(m, 24), tint=WHITE)


def p_stage_case(m):
    """1.4 x 1.1 x 0.8: a road case."""
    block3(m, PAINT, -0.68, 0.68, 0.14, 1.08, -0.38, 0.38, BLACK * 2.4)
    for y in (0.14, 0.72, 1.08):
        for z in (-0.38, 0.38):
            m.box(METAL, 1.4, 0.05, 0.05, (0, y, z), tint=STEEL * 1.3, bevel=0.008)
        for x in (-0.68, 0.68):
            m.box(METAL, 0.05, 0.05, 0.8, (x, y, 0), tint=STEEL * 1.3, bevel=0.008)
    for x in (-0.68, 0.68):
        for z in (-0.38, 0.38):
            m.box(METAL, 0.05, 0.96, 0.05, (x, 0.61, z), tint=STEEL * 1.3)
            for y in (0.14, 1.08):
                m.lathe(METAL, [(0, -0.045), (0.045, 0), (0, 0.045)], n_(m, 8), (x, y, z), tint=STEEL * 1.4)
            castor(m, x * 0.85, z * 0.8, 0.055)
    for s in (0, 1):
        m.push(0, 0, 0, s * math.pi)
        words(m, 'STAGE CREW', 0, 0.45, 0.382, 0.9, 0.1, WHITE)
        for x in (-0.4, 0.4):
            m.box(METAL, 0.12, 0.1, 0.02, (x, 0.72, 0.4), tint=STEEL * 1.2, bevel=0.01)
        m.box(DARK, 0.2, 0.1, 0.012, (0, 0.88, 0.382), tint=BLACK)
        m.pop()


def p_ticket_booth(m):
    """1.6 x 1.5 x 1.2 with a low roof: a window, a slot, SOLD OUT."""
    block3(m, 'wood_veneer', -0.8, 0.8, 0, 0.8, -0.6, 0.6, (1.1, 1.1, 1.1))
    block3(m, 'tile_orange', -0.81, 0.81, 0, 0.3, -0.61, 0.61, (1, 1, 1))
    block3(m, PAINT, -0.82, 0.82, 0.8, 0.85, -0.62, 0.62, WHITE, bevel=0.012)
    block3(m, PAINT, -0.8, 0.8, 1.36, 1.5, -0.6, 0.6, lin('#7a2418'), bevel=0.02)
    for a in range(4):
        m.push(0, 0, 0, a * math.pi / 2)
        hw, z = (0.78, 0.58) if a % 2 == 0 else (0.58, 0.78)
        quad(m, GLASS, -hw, hw, 0.85, 1.36, z, (0.8, 0.88, 0.85))
        for s in (-1, 1):
            block3(m, METAL, s * hw - 0.02, s * hw + 0.02, 0.85, 1.36, z - 0.02, z + 0.02, STEEL)
        if a % 2 == 0:
            words(m, 'TICKETS', 0, 1.43, z + 0.023, 1.0, 0.1, lin('#f0d27a'), GLOW)
            m.lathe(METAL, [(0.09, 0), (0.09, 0.01)], n_(m, 14), (0, 1.05, z), LYING, STEEL * 0.8)
        m.pop()
    block3(m, GLOW, -0.6, 0.6, 1.345, 1.357, -0.4, 0.4, WARM * 0.7)
    m.box(PAINT, 0.3, 0.16, 0.25, (0.3, 0.93, 0.1), tint=BLACK * 3, bevel=0.02)


# ------------------------------------------------------------------ what hangs
def p_sale_banner(m):
    """2.4 x 3.0: hangs from its top, which is at 0."""
    for s in (0, 1):
        m.push(0, 0, 0, s * math.pi)
        c = lin('#b8241c')
        quad(m, CLOTH, -1.2, 1.2, -3.0, 0, 0.012, c)
        quad(m, CLOTH, -1.08, 1.08, -2.88, -2.74, 0.016, lin('#f0c23a'))
        words(m, 'GRAND', 0, -0.75, 0.02, 1.9, 0.5, WHITE, CLOTH)
        words(m, 'SALE', 0, -1.45, 0.02, 1.9, 0.75, lin('#f0c23a'), CLOTH)
        words(m, 'UP TO HALF OFF', 0, -2.2, 0.02, 1.9, 0.2, WHITE, CLOTH)
        m.pop()
    rod(m, (-1.25, 0, 0), (1.25, 0, 0), 0.025, STEEL)
    rod(m, (-1.25, -3.0, 0), (1.25, -3.0, 0), 0.02, STEEL)


def p_hanging_sign(m):
    block3(m, METAL, -1.0, 1.0, -0.8, -0.1, -0.08, 0.08, BLACK * 3, bevel=0.01)
    for s in (0, 1):
        m.push(0, 0, 0, s * math.pi)
        quad(m, GLOW, -0.96, 0.96, -0.76, -0.14, 0.082, lin('#1f4f86'))
        words(m, 'SHOPS   CINEMA', 0, -0.32, 0.086, 1.6, 0.16, (0.9, 0.9, 0.9), GLOW)
        words(m, 'RINK   PARKING', 0, -0.58, 0.086, 1.6, 0.16, (0.9, 0.9, 0.9), GLOW)
        m.pop()
        rod(m, ((s - 0.5) * 1.6, -0.1, 0), ((s - 0.5) * 1.6, 0.0, 0), 0.01, STEEL)


def p_neon_sign(m):
    """1.8 x 0.8: OPEN, half of it dead."""
    block3(m, DARK, -0.9, 0.9, -0.8, -0.05, -0.05, 0.03, BLACK * 1.5, bevel=0.02)
    P = [(math.copysign(min(0.82, 1.1 * abs(math.cos(a))), math.cos(a)), -0.42 + math.copysign(min(0.3, 0.4 * abs(math.sin(a))), math.sin(a)), 0.055) for a in np.linspace(0, 2 * math.pi, n_(m, 40) + 1)]
    m.tube(GLOW, P, 0.012, 5, lin('#ff4a1c') * 1.5)
    words(m, 'OP N', 0, -0.42, 0.05, 1.1, 0.34, lin('#4fd8c8') * 1.5, GLOW)
    words(m, 'E', 0.075, -0.42, 0.045, 0.24, 0.34, (0.12, 0.14, 0.14), PAINT)
    for x in (-0.6, 0.6):
        rod(m, (x, -0.05, 0), (x, 0, 0), 0.008, STEEL)


def p_wire_tangle(m):
    """8 m of cable that hangs out of the ceiling."""
    for q in range((9, 6, 3)[coarse(m)]):
        z, s = (rnd(q, 1) - 0.5) * 0.3, 0.25 + 0.4 * rnd(q, 2)
        P = [(-4 + 8 * t, -4 * s * t * (1 - t) - 0.05 - 0.07 * math.sin(t * 17 + q), z + 0.06 * math.sin(t * 9 + q * 2)) for t in np.linspace(0, 1, (26, 14, 8)[coarse(m)])]
        m.tube(PAINT, P, 0.008 + 0.006 * rnd(q, 3), 4, (BLACK * 2, lin('#5a1a14'), lin('#c8c2b0'))[q % 3])
    for q in range(3):
        x = -2.4 + q * 2.2
        m.tube(PAINT, [(x, -0.3, 0), (x + 0.05, -0.5, 0.02), (x + 0.12, -0.62, 0)], 0.008, 4, BLACK * 2)


def p_holiday_lights(m):
    """6 m of green garland with lamps and paper stars."""
    P = lambda t: np.array((-3 + 6 * t, -4 * 0.5 * t * (1 - t), 0.0))
    n = (90, 40, 14)[coarse(m)]
    for q in range(n):
        t = (q + 0.5) / n
        p, a = P(t), q * 2.4
        d = np.array((0.25 * (rnd(q) - 0.5), math.sin(a), math.cos(a))) * 0.10
        s = np.array((0.1, 0, 0))
        m.add(CLOTH, [p, p + d + s, p + d * 1.5, p + d - s], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=lin('#2a5a2c') * (0.6 + 0.8 * rnd(q, 2)))
    m.tube(CLOTH, [P(t) for t in np.linspace(0, 1, 13)], 0.045, 5, lin('#1f4422'))
    for q in range((30, 16, 8)[coarse(m)]):
        t = (q + 0.5) / (30, 16, 8)[coarse(m)]
        a = q * 1.9
        m.lathe(GLOW, [(0, -0.022), (0.02, 0), (0, 0.022)], 6, tuple(P(t) + (0, 0.09 * math.sin(a), 0.09 * math.cos(a))), tint=(lin('#ffd890'), lin('#ff5a3a'), lin('#ffd890'), lin('#6ad08a'))[q % 4] * 1.5)
    for t in (0.2, 0.5, 0.8):
        sd.star(m, tuple(P(t) - (0, 0.3, 0)), 0.2, '#e8a83a')


def p_light_garland(m):
    P = lambda t: np.array((-3 + 6 * t, -4 * 0.42 * t * (1 - t), 0.0))
    m.tube(PAINT, [P(t) for t in np.linspace(0, 1, 15)], 0.01, 4, BLACK * 2)
    for q in range(13):
        p = P((q + 0.5) / 13)
        m.lathe(DARK, [(0.018, -0.06), (0.018, 0)], 6, tuple(p), tint=BLACK)
        m.lathe(GLOW, [(0, -0.17), (0.035, -0.14), (0.04, -0.105), (0.018, -0.06)], n_(m, 9), tuple(p), tint=lin('#ffd08a') * 1.5)


def p_hanging_plant(m):
    """A basket with trailing leaves, hung at 0."""
    for q in range(3):
        a = q * 2.09
        rod(m, (0, 0, 0), (math.sin(a) * 0.24, -0.45, math.cos(a) * 0.24), 0.005, STEEL, 3)
    m.lathe(PAINT, [(0.12, -0.68), (0.23, -0.6), (0.26, -0.45)], n_(m, 16), tint=lin('#6a4a30'))
    fern(m, 0, -0.5, 0, 0.36, 3)
    n = (16, 9, 5)[coarse(m)]
    for q in range(n):                                                       # what trails
        a, l = q * 2.4, 0.25 + 0.3 * rnd(q)
        for k in range((6, 4, 2)[coarse(m)]):
            y = -0.45 - l * k / 5
            r = 0.27 + 0.05 * math.sin(k + q)
            p, s = np.array((math.sin(a) * r, y, math.cos(a) * r)), np.array((math.cos(a), 0, -math.sin(a))) * 0.05
            o = np.array((math.sin(a), -0.9, math.cos(a))) * 0.07
            m.add(CLOTH, [p, p + s + o * 0.6, p + o * 1.3, p - s + o * 0.6], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=lin('#4f8a3c') * (0.6 + 0.6 * rnd(q, k)))


def p_palm_pot(m):
    """1.2 x 2.6 x 1.2"""
    m.lathe(PAINT, [(0.26, 0), (0.36, 0.5), (0.36, 0.55), (0.32, 0.55), (0.31, 0.5), (0, 0.5)], n_(m, 22), tint=lin('#c8b89a'), caps=(True, False))
    for q in range((9, 7, 4)[coarse(m)]):
        a = q * 2.4
        b = np.array((math.sin(a) * 0.08, 0.5, math.cos(a) * 0.08))
        n, l = (8, 5, 3)[coarse(m)], 1.75 + 0.35 * rnd(q)
        S = [b + np.array((math.sin(a) * 0.5 * t * t * l * 0.6, l * t - 0.35 * t ** 3, math.cos(a) * 0.5 * t * t * l * 0.6)) for t in np.linspace(0, 1, n)]
        m.tube(PAINT, S, 0.012, 4, lin('#6a8a3a') * 0.8)
        for i in range(n - 4 if coarse(m) == 0 else 1, n):
            for k in range(3 if coarse(m) == 0 else 1):
                p = S[i - 1] + (S[i] - S[i - 1]) * k / 3
                for s in (-1, 1):
                    o = np.array((math.cos(a) * s, -0.35, -math.sin(a) * s)) * (0.34 - 0.03 * i)
                    u = (S[i] - S[i - 1]) * 0.2
                    m.add(CLOTH, [p, p + o * 0.5 + u, p + o + u * 2, p + o * 0.5 - u * 0.4], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=lin('#4a8038') * (0.6 + 0.6 * rnd(q, i, k)))


# ------------------------------------------------------------------ carts and cars: they blow up
def food_cart(name='HOT CORN', c='#d8602a', roof='#efe6d2'):
    def f(m):
        """1.6 x 1.9 x 1.1: a snack cart with a gas bottle under the counter."""
        c_, r_ = lin(c), lin(roof)
        cart_frame(m, 1.46, 0.86, 0.42, STEEL * 0.8)
        block3(m, METAL, -0.72, 0.72, 0.5, 0.98, -0.42, 0.42, STEEL * 1.25, bevel=0.012)
        block3(m, PAINT, -0.73, 0.73, 0.56, 0.86, 0.41, 0.43, c_)
        words(m, name, 0, 0.71, 0.434, 1.2, 0.17, WHITE)
        block3(m, METAL, -0.8, 0.8, 0.98, 1.01, -0.5, 0.5, STEEL * 1.4, bevel=0.01)
        for x in (-0.7, 0.7):
            for z in (-0.42, 0.42):
                rod(m, (x, 1.0, z), (x, 1.76, z), 0.014, STEEL * 1.2)
        n = 9
        for q in range(n):                                                   # a striped roof with a scalloped edge
            x0, x1 = -0.8 + 1.6 * q / n, -0.8 + 1.6 * (q + 1) / n
            t = c_ if q % 2 else r_
            m.add(CLOTH, [(x0, 1.9, 0), (x1, 1.9, 0), (x1, 1.74, 0.55), (x0, 1.74, 0.55), (x1, 1.74, -0.55), (x0, 1.74, -0.55)], [(0, 3, 2, 1), (1, 2, 3, 0), (0, 1, 4, 5), (5, 4, 1, 0)], tint=t)
            for z in (0.55, -0.55):
                for e, g in ((0.002, (0, 1, 2, 3, 4)), (-0.002, (4, 3, 2, 1, 0))):
                    m.add(CLOTH, [(x0, 1.74, z + e), (x0, 1.62, z + e), ((x0 + x1) / 2, 1.58, z + e), (x1, 1.62, z + e), (x1, 1.74, z + e)], [g], tint=t)
        block3(m, GLASS, -0.7, 0.0, 1.01, 1.36, 0.3, 0.31, (0.8, 0.9, 0.9))
        quad(m, GLASS, -0.7, 0.0, 1.01, 1.36, 0.31, (0.8, 0.9, 0.9))
        for q in range((6, 4, 2)[coarse(m)]):
            m.lathe(PAINT, [(0.028, 0), (0.034, 0.05), (0.03, 0.17), (0.008, 0.2)], n_(m, 9), (-0.62 + q * 0.11, 1.05, 0.12), LYING, lin('#e8b43a'))
        m.lathe(METAL, [(0.19, 1.01), (0.2, 1.25), (0.19, 1.26)], n_(m, 20), (0.42, 0, 0.05), tint=STEEL * 1.3)
        m.lathe(METAL, [(0.2, 1.26), (0.06, 1.31), (0, 1.32)], n_(m, 20), (0.42, 0, 0.05), tint=STEEL * 1.1)
        for q in range(4):
            m.lathe(PAINT, [(0.03, 0), (0.03, 0.12), (0.01, 0.17)], n_(m, 8), (0.05 + q * 0.07, 1.01, -0.3), tint=(lin('#c8241c'), lin('#e0a82c'))[q % 2])
        # the gas bottle
        m.lathe(PAINT, [(0.12, 0.08), (0.14, 0.13), (0.14, 0.36), (0.1, 0.42), (0.03, 0.44)], n_(m, 16), (-0.2, 0, -0.2), tint=lin('#2f6fa8'))
        m.tube(RUBBER, [(-0.2, 0.44, -0.2), (-0.1, 0.5, -0.3), (0.2, 0.52, -0.43), (0.4, 0.7, -0.44)], 0.012, 5, lin('#c8541e'))
        rod(m, (-0.72, 0.9, -0.42), (-0.72, 0.98, -0.62), 0.016, BLACK * 3)
        rod(m, (0.72, 0.9, -0.42), (0.72, 0.98, -0.62), 0.016, BLACK * 3)
        rod(m, (-0.72, 0.98, -0.62), (0.72, 0.98, -0.62), 0.018, BLACK * 3)
    return f


def car(colour, plate='SBT 2042', old=False, second=None):
    """A saloon car 4.4 m long. New: 1.9 x 1.5. Old: 1.8 x 1.4, square lamps and a chrome bumper."""
    def f(m):
        paint = lin(colour)
        if old:
            hw, fr, side, re = 0.86, [(0.30, 0.10), (0.45, 0.0), (0.72, 0.0), (0.80, 0.05), (0.86, 1.00), (0.90, 1.22), (1.05, 1.36), (1.33, 1.60)], [(0.30, 0.06), (0.48, 0.0), (0.72, 0.01), (0.88, 0.05), (1.05, 0.10), (1.33, 0.22)], [(0.30, 0.10), (0.45, 0.0), (0.74, 0.02), (0.84, 0.08), (0.88, 0.80), (1.05, 0.92), (1.33, 1.10)]
            r, belt, eave, crown, nose, tail = 0.31, 0.86, 1.33, 0.035, (0.35, 0.10), (0.3, 0.10)
        else:
            hw, fr, side, re = 0.905, [(0.24, 0.16), (0.40, 0.02), (0.55, 0.0), (0.70, 0.06), (0.82, 0.28), (0.93, 0.98), (0.97, 1.14), (1.10, 1.34), (1.40, 1.72)], [(0.24, 0.09), (0.45, 0.02), (0.62, 0.0), (0.85, 0.03), (0.98, 0.08), (1.40, 0.27)], [(0.24, 0.14), (0.40, 0.02), (0.60, 0.0), (0.86, 0.06), (0.97, 0.14), (1.02, 0.44), (1.15, 0.64), (1.40, 0.98)]
            r, belt, eave, crown, nose, tail = 0.335, 0.94, 1.40, 0.05, (0.66, 0.24), (0.50, 0.20)
        S = sv.Shell(hw, 2.19, -2.19, fr, side, re, roll=0.10, crown=crown, nose=nose, tail=tail)
        za, zb, y0 = 1.36, -1.34, S.y0
        body = sv.dusty(paint, 0.7, 0.18 if not old else 0.55)
        glass = (0.018, 0.024, 0.027)
        zf = lambda v: float(S.section(v)[1]) - S.nose[1]
        zr = lambda v: float(S.section(v)[2]) + S.tail[1] if len(S.section(v)) > 2 else -2.19
        w0, w1 = float(S.section(belt + 0.07)[0]) - 0.10, float(S.section(eave)[0]) - 0.07
        screen = S.shape('front', [(-w0, belt + 0.10), (w0, belt + 0.10), (w1, eave - 0.02), (-w1, eave - 0.02)], 0.05)
        back = S.shape('rear', [(-w0 + 0.03, belt + 0.13), (w0 - 0.03, belt + 0.13), (w1 - 0.02, eave - 0.03), (-w1 + 0.02, eave - 0.03)], 0.05)
        if old:
            mouth = S.shape('front', [(-0.42, 0.50), (0.42, 0.50), (0.42, 0.70), (-0.42, 0.70)], 0.015)
            lamps = [S.shape('front', [(s * 0.46, 0.50), (s * 0.76, 0.50), (s * 0.76, 0.70), (s * 0.46, 0.70)], 0.02) for s in (-1, 1)]
            tails = [S.shape('rear', [(s * 0.44, 0.52), (s * 0.78, 0.52), (s * 0.78, 0.68), (s * 0.44, 0.68)], 0.02) for s in (-1, 1)]
        else:
            mouth = S.shape('front', [(-0.46, 0.34), (0.46, 0.34), (0.56, 0.62), (-0.56, 0.62)], 0.05)
            lamps = [S.shape('front', [(s * 0.62, 0.66), (s * 0.90, 0.68), (s * 0.90, 0.78), (s * 0.55, 0.73)], 0.03) for s in (-1, 1)]
            tails = [S.shape('rear', [(s * 0.50, 0.78), (s * 0.88, 0.76), (s * 0.88, 0.90), (s * 0.52, 0.86)], 0.025) for s in (-1, 1)]
        top = S.top - 1e-3
        z_front, z_mid, z_back = zf(belt + 0.1) - (0.10 if old else 0.12), 0.02 if old else -0.05, -1.05 if old else -1.02
        for s in (-1, 1):
            o = (s + 1) // 2
            A = [[S.side(z, max(y, y0 - 0.02), s) for z, y in sv.arc(q, r, r + 0.05)[:-2]] for q in (za, zb)]
            A = [a + [(a[-1][0], y0 - 0.2), (a[0][0], y0 - 0.2)] for a in A]
            e = eave - 0.05
            zt = zf(e) - 0.04
            win1 = S.shape('side', [(z_mid + 0.05, belt + 0.05), (z_front - 0.12, belt + 0.05), (zt - 0.10, e), (z_mid + 0.05, e)], (0.03, 0.03, 0.04, 0.03), s)
            win2 = S.shape('side', [(z_back + 0.05, belt + 0.05), (z_mid - 0.04, belt + 0.05), (z_mid - 0.04, e), (z_back + 0.42, e)], (0.03, 0.03, 0.03, 0.05), s)
            d1 = S.shape('side', [(z_mid, 0.36), (za - r - 0.09, 0.36), (za - r - 0.07, 0.6), (z_front, belt), (zt - 0.05, eave), (z_mid, eave)], (0.04, 0.05, 0.06, 0.02, 0.05, 0.02), s)
            d2 = S.shape('side', [(zb + r + 0.30, 0.36), (z_mid, 0.36), (z_mid, eave), (z_back + 0.36, eave), (z_back - 0.02, belt), (zb + r + 0.09, 0.62)], (0.04, 0.03, 0.02, 0.04, 0.03, 0.06), s)
            other = lambda q: S.other(q, s)
            cut = [screen, other(back), mouth, lamps[o], other(tails[o]), win1, win2, *A]
            hood = S.shape('front', [(-0.74, 0.80 if not old else 0.80), (0.74, 0.80 if not old else 0.80), (w0, belt + 0.02 if not old else belt + 0.03), (-w0, belt + 0.02 if not old else belt + 0.03)], 0.05)
            S.skin(m, LACQUER, S.half(s, y0, top), body, cut=cut, lines=[d1, d2, hood], skirt=0.012, turn=9)
            if sv.INNER:
                S.skin(m, DARK, S.half(s, None, 0.72), (0.010, 0.010, 0.011), cut=A, out=-0.045, skirt=0, turn=14)
            for q in (win1, win2):
                S.skin(m, sv.GLASS, sv.grown(q, 0.006), glass, out=-0.006, skirt=0)
                S.ring(m, CHROME if old else PAINT, q, 0.022, (0.5, 0.5, 0.5) if old else BLACK, out=0.003)
            for q in (za, zb):
                S.arch(m, q, r, r + 0.05, s, body, flare=0.025, lip=0.01, mat=LACQUER, deep=0.26)
                sv.wheel(m, r, 0.19, (s * (hw - 0.105), r, q), s, rim='cap' if old else 'steel', colour=(0.5, 0.5, 0.51))
            for z in (0.18, -0.86):
                sv.handle(m, S, z, belt - 0.10, s, sv.SILVER if old else paint, CHROME if old else LACQUER)
            c = S.at(*S.side(z_front - 0.16, belt + 0.07, s))
            sv.mirror(m, (s * (S.hw + 0.085), belt + 0.10, c[2] + 0.02), s, 0.13, 0.18, arm=((0, -0.05, 0.0),))
            L = lamps[o]
            S.skin(m, CHROME, sv.grown(L, 0.004), (0.46, 0.48, 0.51), out=-0.012, skirt=0, turn=14)
            S.ring(m, PAINT if not old else CHROME, L, 0.012, BLACK if not old else (0.6, 0.6, 0.6), out=0.002)
            P = np.array(L)
            q = S.front(float(np.mean([S.at(*p)[0] for p in L])), float(P[:, 1].mean()))
            sv.lamp(m, S.at(*q) - S.normal(*q) * 0.012, S.normal(*q) + (0, 0, 1.6), 0.075 if old else 0.04, np.array((0.55, 0.51, 0.44)) * 0.5, deep=0.004)
            S.skin(m, sv.GLOW_RED, sv.grown(tails[o], 0.003), (0.32, 0.20, 0.20), out=0.003, skirt=0.014, turn=14)
        S.roof(m, LACQUER, body)
        for q in (screen, back):
            S.skin(m, sv.GLASS, sv.grown(q, 0.006), glass, out=-0.006, skirt=0)
            S.ring(m, CHROME if old else PAINT, q, 0.028, (0.5, 0.5, 0.5) if old else BLACK, out=0.002)
        S.skin(m, DARK, sv.grown(mouth, 0.004), (0.008, 0.008, 0.009), out=-0.03, skirt=0, turn=25)
        P = np.array(mouth)
        for k in range(4 if old else 5):
            v = P[:, 1].min() + np.ptp(P[:, 1]) * (k + 0.5) / (4 if old else 5)
            S.band(m, CHROME if old else PAINT, P[:, 0].min() + 0.03, P[:, 0].max() - 0.03, v, 0.012, (0.5, 0.5, 0.5) if old else (0.03, 0.03, 0.032), out=-0.006, skirt=0.018, turn=14)
        if old:
            for z, a in ((2.23, 0.0), (-2.23, math.pi)):
                m.push(0, 0, 0, a)
                m.box(CHROME, 1.62, 0.10, 0.07, (0, 0.42, 2.22), tint=(0.62, 0.62, 0.62), bevel=0.025)
                for x in (-0.45, 0.45):
                    m.box(RUBBER, 0.06, 0.15, 0.05, (x, 0.42, 2.26), tint=BLACK * 2, bevel=0.015)
                m.pop()
        sv.wiper(m, S, -0.55, belt + 0.09, -0.10, belt + 0.14)
        sv.wiper(m, S, 0.06, belt + 0.09, 0.48, belt + 0.14)
        q = S.at(*S.front(0, 0.44 if not old else 0.36))
        sv.plate(m, (0, 0.27 if old else 0.44, 2.20), plate, w=0.36, h=0.13)
        sv.plate(m, (0, 0.60, -2.205), plate, back=True, w=0.36, h=0.13)
        m.box(PAINT, 1.2, 0.08, 3.9, (0, 0.27, 0), tint=(0.015, 0.015, 0.016))
        for z in (za, zb):
            m.tube(METAL, [(-0.7, r, z), (0.7, r, z)], 0.035, 7, (0.045, 0.042, 0.04))
        m.tube(METAL, [(0.4, 0.24, -0.6), (0.42, 0.24, -1.9), (0.42, 0.25, -2.2)], 0.024, 8, (0.2, 0.18, 0.17))
    return f


def p_food_truck(m):
    """2.1 x 2.8 x 5.4: the light truck with an open hatch and a striped awning."""
    was = m.stack[-1]
    k = np.diag([1.0, 0.965, 0.965])
    m.stack.append((was[0], was[1] @ k))
    sv.light_truck(m, '#e8e2d2', '#d8602a', ('SEASIDE SNACKS', 'FRIED TO ORDER'), '#1f6f8c')
    x = 1.052
    m.push(x, 0, -0.9, math.pi / 2)
    quad(m, DARK, -1.2, 1.2, 1.25, 2.3, 0.004, BLACK)
    for y in (1.25, 2.3):
        block3(m, METAL, -1.24, 1.24, y - 0.03, y + 0.03, 0, 0.04, STEEL * 1.3)
    for u in (-1.24, 1.24):
        block3(m, METAL, u - 0.03, u + 0.03, 1.25, 2.3, 0, 0.04, STEEL * 1.3)
    quad(m, GLOW, -1.1, 1.1, 2.16, 2.22, 0.008, WARM * 0.8)
    for q in range(9):
        m.lathe(PAINT, [(0.05, 1.27), (0.06, 1.45), (0.02, 1.55)], n_(m, 8), (-1.0 + q * 0.25, 0, 0.02), tint=pick(q, 3))
    m.pop()
    m.stack.pop()
