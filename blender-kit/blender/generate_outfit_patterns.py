"""Draws the pattern images used by sabit_outfits.py. Own designs, from geometry only.

    python generate_outfit_patterns.py

Each is a seamless 1024 PNG in textures/outfit_patterns/: red and green are masks, blue is height.
"""
import os

import numpy as np
from PIL import Image
from scipy import ndimage as nd

N, S = 1024, 2
M = N * S
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'textures', 'outfit_patterns')
Y, X = np.mgrid[0:M, 0:M]
U, V = (X + .5) / M, 1 - (Y + .5) / M                                     # V goes up, as in Blender
E = 1.2 / M


def cut(d, soft=1.0):
    """1 where a distance is negative."""
    return np.clip(0.5 - d / (2 * E * soft), 0, 1)


def wrap(a):
    return (a + 0.5) % 1 - 0.5


def save(name, r, g, b):
    a = np.stack([np.clip(np.broadcast_to(c, (M, M)), 0, 1) for c in (r, g, b)], -1)
    a = a.reshape(N, S, N, S, 3).mean((1, 3))
    os.makedirs(OUT, exist_ok=True)
    Image.fromarray((a * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, name + '.png'), optimize=True)
    print(name)


def blur(a, s):
    return nd.gaussian_filter(a.astype(np.float32), s * M, mode='wrap')


def floor_tile():
    """An eight-pointed star in a ring, with quarter flowers at the corners."""
    x, y = U - .5, V - .5
    r, t = np.hypot(x, y), np.arctan2(y, x)
    star = np.maximum(np.minimum(np.abs(x) + np.abs(y) - .30, np.maximum(np.abs(x), np.abs(y)) - .212), -9)
    hole = np.hypot(x, y) - .115
    a = cut(star) * (1 - cut(hole))
    ring = np.abs(r - .375) - .018
    cx, cy = np.abs(x) - .5, np.abs(y) - .5
    cr, ct = np.hypot(cx, cy), np.arctan2(cy, cx)
    petal = cr - .20 * (0.62 + .38 * np.abs(np.cos(2 * ct)))
    a = np.maximum(a, cut(ring))
    b = np.maximum(cut(petal) * (1 - cut(cr - .055)), cut(r - .06))
    joint = cut(np.minimum(.5 - np.abs(x), .5 - np.abs(y)) - .012)
    save('floor_tile', a * (1 - joint), b * (1 - joint), (1 - joint) * (.75 + .1 * blur(np.random.default_rng(1).random((M, M)) > .5, .004)))


def cane_weave():
    """Chair-cane weave: pairs of strands upright and level, single strands on both diagonals."""
    k = 4
    u, v = U * k, V * k
    h = np.zeros((M, M))
    m = np.zeros((M, M))

    def strand(d, w, level):
        nonlocal h, m
        c = np.clip(1 - (d / w) ** 2, 0, 1)
        z = np.sqrt(c) * .35 + level
        on = c > 0
        h = np.where(on & (z > h), z, h)
        m = np.maximum(m, cut((np.abs(d) - w) / k))
    over = .10 * np.sign(np.sin(2 * np.pi * u) * np.sin(2 * np.pi * v))
    for o in (-.13, .13):
        strand(wrap(u + o), .075, .35 + over)
        strand(wrap(v + o), .075, .35 - over)
    strand(wrap(u + v + .5) / np.sqrt(2) * 1.0, .06, .18)
    strand(wrap(u - v + .5) / np.sqrt(2) * 1.0, .06, .12)
    save('cane_weave', m, np.clip((.45 - h) / .4, 0, 1), h)


def roof_tiles():
    """Four rows of round-ended roof tiles, each row half a tile along. Red is each tile's own tint."""
    rows, cols = 4, 4
    v = V * rows

    def row(k):
        """Tile under a point in row k: its tint, the place across it, and how far above its round end the point is."""
        q = U * cols + (k % 2) * .5
        c = np.floor(q)
        x = q - c - .5
        tint = np.modf(np.abs(np.sin((k % rows) * 12.9898 + (c % cols) * 78.233 + 3)) * 43758.5453)[0]
        return tint, x, v - k + .42 * np.sqrt(np.clip(1 - (x / .5) ** 2, 0, 1))
    k = np.floor(v)
    t0, x0, d0 = row(k)
    t1, x1, d1 = row(k + 1)                                               # the row above lies on top
    top = d1 > 0
    tint = np.where(top, t1, t0)
    shade = np.where(top, np.clip(1 - d1 / .10, 0, 1) * .55, np.clip(1 + d1 / .16, 0, 1))
    h = np.where(top, .75 - d1 * .25 + .22 * np.cos(x1 * np.pi), .60 - d0 * .25 + .22 * np.cos(x0 * np.pi))
    save('roof_tiles', .15 + .7 * tint, blur(shade, .0008), blur(h, .001))


def drawn_thread():
    """A climbing stem with leaves and open flowers, between two ladders of drawn thread. Twice as tall as wide."""
    x, y = U - .5, V                                                     # y repeats once; one unit is twice the width
    yy = y * 2
    m = np.zeros((M, M))
    stem = np.abs(x - .13 * np.sin(np.pi * yy)) * .85 - .011
    m = np.maximum(m, cut(stem))
    for k in range(-1, 5):
        cy = k * .5 + .25
        s = 1 if k % 2 == 0 else -1
        dx, dy = x + s * .10, yy - cy
        r, t = np.hypot(dx, dy), np.arctan2(dy, dx)
        flower = r - .105 * (.60 + .40 * np.abs(np.cos(3 * t)))
        f = cut(flower) * (1 - cut(np.abs(r - .045) - .010))
        m = np.maximum(m, f)
        for a in (.75, 2.4):                                             # leaves on the other side
            lx, ly = x - s * .20, yy - cy - (a - 1.57) * .13
            c, n = np.cos(a * s), np.sin(a * s)
            p, q = c * lx + n * ly, -n * lx + c * ly
            leaf = np.hypot(p / .085, q / .034) - 1
            m = np.maximum(m, cut(leaf * .034) * (1 - cut(np.abs(q) - .004)))
    hole = np.zeros((M, M))
    for e in (-.40, .40):
        lad = np.abs(x - e) - .048
        bars = np.abs(wrap(yy * 12)) / 12 - .016
        rail = np.abs(np.abs(x - e) - .048) - .009
        m = np.maximum(m, np.maximum(cut(rail), cut(np.maximum(lad, bars))))
        hole = np.maximum(hole, cut(lad) * (1 - cut(np.maximum(lad, bars))))
    thread = .5 + .5 * np.sin((U * 260 + V * 260) * 2 * np.pi)
    save('drawn_thread', m, hole * (1 - m), blur(m, .002) * (.8 + .2 * thread))


def shell_window():
    """Three by three shell panes between wooden bars. Red is each pane's own tint."""
    k = 3
    u, v = U * k, V * k
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    d = np.minimum(np.minimum(u - i, 1 - u + i), np.minimum(v - j, 1 - v + j)) / k
    t = np.modf(np.abs(np.sin(i * 12.99 + j * 78.23 + 1) * 43758.55))[0]
    rings = .5 + .5 * np.sin(np.hypot(u - i - .2, v - j + .1) * 60 + t * 9)
    bar = cut(d - .0165)
    save('shell_window', (.25 + .6 * t + .15 * rings), bar, np.where(bar > .5, .95, .10 + .30 * np.clip((d - .0165) / .022, 0, 1) + .06 * rings))


def studs():
    x, y = wrap(U * 2 + .5) / 2, wrap(V * 2 + .5) / 2
    r = np.hypot(x, y) / .17
    save('studs', cut((r - 1) * .17), 0 * r, np.sqrt(np.clip(1 - r ** 2, 0, 1)) * .8 + .1)


def loom_bands():
    """A loom-woven band across: stepped lozenges in a row, checks either side, thin weft lines at the edges."""
    n = 32
    i, j = np.floor(U * n), np.floor(V * n)                                # woven, so every shape is made of steps
    x, y = np.abs((i + .5) % (n / 2) - n / 4), np.abs(j + .5 - n / 2)
    d = x + y
    a = ((d < 7) & (d > 4)) | (d < 2)
    b = (d > 9) & (y < 8) & ((i + j) % 2 == 0)
    edge = (y > 9) & (y < 11)
    check = (y > 12) & (y < 15) & ((np.floor(i / 2) + np.floor(j / 1.5)) % 2 == 0)
    warp = .5 + .5 * np.sin(U * n * 4 * 2 * np.pi)
    save('loom_bands', a | edge, b | check, .45 + .35 * blur(a | b | edge | check, .002) + .2 * warp)


def brick_course():
    """Four courses of flat brick in bond. Red is each brick's own tint, green the lime joint."""
    row = np.floor(V * 4)
    u = U * 2 + (row % 2) * .5
    i = np.floor(u) % 2
    d = np.minimum(np.minimum(u % 1, 1 - u % 1) / 2, np.minimum(V * 4 % 1, 1 - V * 4 % 1) / 4)
    t = np.modf(np.abs(np.sin(i * 12.99 + row * 78.23 + 4) * 43758.55))[0]
    grain = blur(np.random.default_rng(5).random((M, M)), .003)
    grain = (grain - grain.min()) / np.ptp(grain)
    joint = cut(d - .013 - .008 * (grain - .5))
    save('brick_course', .2 + .6 * t + .2 * grain, joint, (1 - joint) * (.7 + .3 * grain) * np.clip(d / .03, .6, 1))


def slats():
    """Five rolled shutter slats, one above the other. Red is each slat's own tint, green where paint wears off its crown."""
    k = 5
    j, f = np.floor(V * k), V * k % 1
    t = np.modf(np.abs(np.sin(j * 12.99 + 7) * 43758.55))[0]
    grain = blur(np.random.default_rng(8).random((M, M)), .004)
    grain = (grain - grain.min()) / np.ptp(grain)
    h = np.where(f < .12, .10, np.sin(np.clip((f - .12) / .88, 0, 1) * np.pi) ** .55)
    save('slats', .2 + .6 * t, np.clip((h - .93) / .05, 0, 1) * (grain > .52), .08 + .85 * h)


def fretwork():
    """A window lattice of squares joined by short bars. Red is the lattice, green the small squares at the middle."""
    x, y = np.abs(U - .5), np.abs(V - .5)
    r, w = np.maximum(x, y), .022
    bar = lambda d: d - w
    d = bar(np.abs(r - .22))
    d = np.minimum(d, np.maximum(bar(np.minimum(x, y)), .22 - r))         # bars from the square to the edge
    ox, oy = .5 - x, .5 - y
    c = np.maximum(ox, oy)
    d = np.minimum(d, bar(np.abs(c - .14)))                               # and a square round each corner
    d = np.minimum(d, np.maximum(bar(np.minimum(ox, oy)), c - .14))
    a, b = cut(d), cut(np.maximum(x, y) - .085)
    save('fretwork', a, b * (1 - a), .3 + .5 * blur(np.maximum(a, b), .003))


def deco_fan():
    """Art deco fans in staggered rows: rays inside a double rim. Red is the line work, green each fan's own tint."""
    lines, tint, h = np.zeros((M, M)), np.zeros((M, M)), np.zeros((M, M))
    for row in range(8, -3, -1):                                          # from the top down: each row covers the one above
        for col in range(-1, 4):
            cx, cy = (col + (row % 2) * .5) / 2, row * .125
            x, y = U - cx, V - cy
            r, a = np.hypot(x, y) / .25, np.arctan2(y, x)
            on = (r < 1) & (y > 0)
            ray = np.abs((a / np.pi * 9) % 1 - .5) / 9 * np.pi * r * .25 - .0035
            l = np.maximum(cut(np.maximum(ray, (np.abs(r - .52) - .24) * .25)), np.maximum(cut((np.abs(r - .95) - .035) * .25), cut((np.abs(r - .84) - .022) * .25)))
            l = np.maximum(l, cut((r - .16) * .25))
            lines, h = np.where(on, l, lines), np.where(on, .3 + .3 * r, h)
            tint = np.where(on, np.modf(np.abs(np.sin((col % 2) * 12.99 + (row % 8) * 78.23 + 2) * 43758.55))[0], tint)
    save('deco_fan', lines, tint, h + .3 * blur(lines, .0015))


if __name__ == '__main__':
    for f in (floor_tile, cane_weave, roof_tiles, drawn_thread, shell_window, studs, loom_bands, brick_course, slats, fretwork, deco_fan):
        f()
