"""SABIT: Manila Ocean Park. Dark blue halls whose walls are tanks, one tank 32 m wide with a tunnel under its water, an open touch pool.

    python sabit_ocean_park.py --props all DIR
    python sabit_ocean_park.py --block NAME DIR
"""
import math
import os
import sys

import bpy
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import make_tanks  # noqa: E402
import sabit_divisoria as sd  # noqa: E402
import sabit_malls as ml  # noqa: E402
import sabit_mall_props as mp  # noqa: E402
import sabit_sealife as sl  # noqa: E402
from sabit_malls import METAL, PAINT, CLOTH, GLASS, GLOW, WATER, DARK, RUBBER, BLACK, WHITE, STEEL, block3, coarse, lin, rnd, rod, quad, flat  # noqa: E402

WALL, FLOOR, ROCK, SAND, HAZE, FISH = 'aquarium_wall', 'aquarium_floor', 'rockwork', 'coral_sand', 'tank_water', sl.FISH
SMALL, LARGE = (WALL,), (ml.SHOPS,)
TILE = ml.tiles(WALL, FLOOR, ROCK, SAND, 'narra_wood', ml.LEAF)
BLUE = np.array((0.50, 0.80, 1.0))
NIGHT = np.array((0.020, 0.034, 0.050))
PI = math.pi


# ------------------------------------------------------------------ walls that are tanks
KINDS = {'straight-a': ['river', 'river', 'eels', 'river', 'seagrass'], 'straight-b': ['reef', 'anemones', 'shoal', 'reef', 'seagrass'], 'corner-a': ['kelp', 'kelp', 'reef'], 'corner-b': ['rays', 'shoal', 'rays'], 'tee-b': ['ice', 'deep', 'ice'],
         'dense-a': ['jellies', 'jellies', 'deep', 'jellies'], 'dense-b': ['pump', 'eels', 'pump', 'river'], 'dense-c': ['deep', 'eels', 'jellies', 'wreck'], 'base': ['gift', 'snack', 'reef', 'shoal'], 'landmark': ['reef', 'deep', 'wreck', 'shoal', 'anemones'], 'plaza': ['snack', 'reef', 'gift', 'seagrass']}
MIX = ['reef', 'deep', 'kelp', 'shoal', 'anemones', 'wreck', 'rays', 'seagrass', 'river', 'eels']
SWIM = {'reef': (1, 3, 1), 'deep': (4, 0, 3), 'kelp': (0, 0, 4), 'shoal': (0, 0, 0), 'anemones': (2, 2, 3), 'wreck': (1, 4, 0), 'rays': (0, 1, 0), 'seagrass': (0, 1, 0), 'river': (0, 4, 0), 'eels': (3, 3, 0)}


def tank(P, m, x0, x1, y0, n, ground, S):
    """One tank window: thick clear acrylic in a dark steel frame, the lit water behind it, a rail and a label in front. z is 0 at the wall."""
    S['count'] += 1
    kinds = KINDS.get(S['plan'], MIX)
    kind = kinds[(S['count'] + S['first']) % len(kinds)]
    if kind in ('gift', 'snack') and ground:
        S['force'] = (kind, P.WHERE['rooms'][kind])
        ml.unit(P, m, x0, x1, y0, n, ground, S)
        S['force'] = None
        return kind
    if kind in ('gift', 'snack'):
        kind = 'reef'
    L, wide = coarse(m), x1 - x0
    lo, hi, st = y0 + 0.5, y0 + 3.45, S['storey']
    pier = min(0.45, wide * 0.08)
    a, b = x0 + pier, x1 - pier
    # the wall round it
    quad(m, WALL, x0, x1, y0, lo, 0.0, (0.8, 0.8, 0.8))
    quad(m, WALL, x0, x1, hi, y0 + st, 0.0)
    for u0, u1 in ((x0, a), (b, x1)):
        quad(m, WALL, u0, u1, lo, hi, 0.0)
    if L < 2:
        block3(m, METAL, x0, x1, y0, y0 + 0.12, 0, 0.03, BLACK * 3, skip=('-z', '-y', '-x', '+x'))
    if kind == 'pump':
        pumps(m, a, b, lo - 0.5, hi, n)
    else:
        sea, _, sun = make_tanks.WATER[kind]
        sea, deep = np.array(sea) * (0.55 + 0.45 * sun), 1.35
        P_ = P.WHERE['rooms'][kind]
        dim = 0.95 + 0.12 * rnd(n, 7.1)
        ml.picture(m, a, b, lo, hi, -deep, P_, (dim,) * 3, min(1.0, (b - a) / (7.0 * (hi - lo) / 2.95)))
        up, down = np.minimum(sea * 1.5 + 0.02, 1), sea * 0.30
        for u, f in ((a, (0, 1, 2, 3)), (b, (3, 2, 1, 0))):
            m.add(GLOW, [(u, lo, 0), (u, lo, -deep), (u, hi, -deep), (u, hi, 0)], [f], tint=np.array([down * 0.6, down, up, up * 0.7]))
        bed = {'river': '#6b5434', 'ice': '#c8dce6', 'jellies': '#0a0c18', 'eels': '#4a4640', 'deep': '#4a4a48'}.get(kind, '#cbb88e')
        c = lin(bed) * (0.10 + 0.24 * sun)
        m.add(GLOW, [(a, lo, 0), (b, lo, 0), (b, lo + 0.04, -deep), (a, lo + 0.04, -deep)], [(0, 1, 2, 3)], tint=np.array([c * 0.6, c * 0.6, c, c]))
        flat(m, GLOW, a, b, -deep, 0, hi, up * 1.6 + 0.10 * sun, up=False)
        if L < 2 and kind in SWIM:                                           # they come out of the picture, pass the glass and swim back into it
            g = np.random.default_rng(n * 7 + 3)
            for q in range((4 if ground else 3, 2)[L]):
                k = SWIM[kind][q % 3]
                r = g.uniform(1.6, 2.6)
                x = (a + b) / 2 + g.uniform(-0.28, 0.28) * (b - a)
                z = -deep * g.uniform(0.35, 0.7) - r
                size = {0: 0.34, 1: 0.27, 2: 0.16, 3: 0.24, 4: 0.55}[k] * g.uniform(0.8, 1.2)
                t = g.uniform(0, 2 * PI)
                m.level, keep = max(L, 1), L
                sl.fish(m, (x + math.sin(t) * r, g.uniform(lo + 0.7, hi - 0.5), z + math.cos(t) * r), t + PI / 2, size, k, (x, z), None, -0.2)
                m.level = keep
        quad(m, GLASS, a, b, lo, hi, 0.0, (0.55, 0.80, 0.90))
        if L < 2:                                                            # the cut edge of the acrylic catches the light
            quad(m, GLOW, a, b, lo, lo + 0.035, 0.004, up * 1.2)
            quad(m, GLOW, a, b, hi - 0.03, hi, 0.004, up * 1.4)
    c = np.array((0.075, 0.085, 0.095))
    if L < 2:
        for y, h in ((lo - 0.1, 0.1), (hi, 0.12)):
            block3(m, METAL, a - 0.11, b + 0.11, y, y + h, 0, 0.09, c, skip=('-z',))
        for u in (a - 0.11, b):
            block3(m, METAL, u, u + 0.11, lo, hi, 0, 0.09, c, skip=('-z', '-y', '+y'))
        if L == 0:
            for u in np.linspace(a, b, 6):                                   # bolts
                for y in (lo - 0.05, hi + 0.06):
                    m.lathe(METAL, [(0.022, 0.09), (0.018, 0.105)], 6, (u, y, 0), ml.LYING, STEEL)
        # a rail to lean on, with a lit label
        z = 0.34
        m.tube(METAL, [(a, y0 + 0.98, z), (b, y0 + 0.98, z)], 0.026, (8, 5)[L], STEEL * 1.2)
        for u in np.linspace(a + 0.15, b - 0.15, max(2, round((b - a) / 2.2))):
            m.tube(METAL, [(u, y0 + 0.98, z), (u, y0 + 0.86, z - 0.05), (u, y0 + 0.36, 0.0)], 0.017, (6, 4)[L], STEEL)
        u, k = a + (b - a) * (0.22 if n % 2 else 0.78), (4, 5, 6, 7, 2)[n % 5]
        m.push(u, y0 + 1.0, z + 0.04)
        t = 0.62
        turn = np.array([[1, 0, 0], [0, math.cos(t), math.sin(t)], [0, -math.sin(t), math.cos(t)]])
        m.box(METAL, 0.66, 0.46, 0.03, (0, 0.10, -0.03), turn, c)
        m.add(ml.SHOPS, *label(k), at=(0, 0.10, -0.012), turn=turn, tint=(0.75,) * 3, uv=label_uv(k))
        m.pop()
    # the name over it
    s0, s1 = y0 + 3.68, y0 + 4.16
    if y0 + st - 0.35 < s1:
        s1 = y0 + st - 0.35
    sw = min(b - a, (s1 - s0) * 9.14)
    u = (a + b) / 2
    if kind in P.WHERE['signs']:
        if L < 2:
            block3(m, METAL, u - sw / 2 - 0.03, u + sw / 2 + 0.03, s0 - 0.03, s1 + 0.03, 0, 0.085, c, skip=('-z',))
        ml.picture(m, u - sw / 2, u + sw / 2, s0, s1, 0.10, P.WHERE['signs'][kind], (0.9,) * 3)
    return kind


def label(k):
    return [(-0.3, -0.2, 0), (0.3, -0.2, 0), (0.3, 0.2, 0), (-0.3, 0.2, 0)], [(0, 1, 2, 3)]


def label_uv(k):
    x, y, w, h = k * 256 + 5, 7 * ml.ROOM_H + 8 * 112 + 5, 246, 166
    return [(x / ml.PW, 1 - (y + h) / ml.PH), ((x + w) / ml.PW, 1 - (y + h) / ml.PH), ((x + w) / ml.PW, 1 - y / ml.PH), (x / ml.PW, 1 - y / ml.PH)]


def pumps(m, a, b, lo, hi, n):
    """Behind the scenes: two sand filters, pipes with valves, gauges, behind a steel mesh."""
    L, deep = coarse(m), 1.6
    quad(m, PAINT, a, b, lo, hi, -deep, (0.16, 0.18, 0.19))
    for u, f in ((a, (0, 1, 2, 3)), (b, (3, 2, 1, 0))):
        m.add(PAINT, [(u, lo, 0), (u, lo, -deep), (u, hi, -deep), (u, hi, 0)], [f], tint=(0.13, 0.15, 0.16))
    flat(m, PAINT, a, b, -deep, 0, lo + 0.01, (0.10, 0.11, 0.12))
    flat(m, PAINT, a, b, -deep, 0, hi, (0.10, 0.11, 0.12), up=False)
    block3(m, GLOW, a + 0.4, b - 0.4, hi - 0.1, hi - 0.04, -0.75, -0.65, np.array((0.95, 1.0, 0.95)) * 0.9)
    w = b - a
    k = max(1, int(w / 2.1))
    for q in range(k):
        x, r = a + (q + 0.5) * w / k, min(0.62, w / k * 0.36)
        top = lo + 2.0
        m.lathe(PAINT, [(r * 0.7, lo), (r * 0.7, lo + 0.12), (r, lo + 0.3), (r, top - 0.45), (r * 0.8, top - 0.15), (r * 0.25, top), (0, top)], (18, 10, 6)[L], (x, 0, -0.85), tint=lin('#2f6f94') * 0.8)
        if L < 2:
            for y in (lo + 0.55, top - 0.6):
                m.lathe(METAL, [(r + 0.012, y), (r + 0.012, y + 0.07)], (18, 10)[L], (x, 0, -0.85), tint=STEEL)
            c = lin(('#3f8a5a', '#c8a02a')[q % 2]) * 0.8
            m.tube(PAINT, [(x, top, -0.85), (x, top + 0.28, -0.85), (x + 0.12, top + 0.4, -0.85), (x + w / k * 0.5, top + 0.4, -0.85)], 0.075, (8, 5)[L], c)
            m.tube(PAINT, [(x + r + 0.12, lo, -0.6), (x + r + 0.12, lo + 1.25, -0.6), (x + r * 0.8, lo + 1.4, -0.7)], 0.06, (8, 5)[L], c)
            m.lathe(METAL, [(0.13, -0.012), (0.13, 0.012)], 12, (x + r + 0.12, lo + 0.9, -0.47), ml.LYING, lin('#c8322a'))
            m.lathe(PAINT, [(0.075, 0), (0.075, 0.03)], 12, (x, lo + 1.3, -0.85 + r), ml.LYING, WHITE)
            rod(m, (x, lo + 1.3, -0.815 + r), (x + 0.03, lo + 1.345, -0.815 + r), 0.006, BLACK, 4)
    if L < 2:
        n_ = max(4, int(w / (0.22 if L == 0 else 0.5)))
        for q in range(n_ + 1):
            u = a + w * q / n_
            m.box(METAL, 0.012, hi - lo, 0.012, (u, (lo + hi) / 2, -0.02), tint=STEEL * 0.8, skip=('-y', '+y', '-z'))
        for y in np.arange(lo + 0.3, hi, 0.45):
            m.box(METAL, w, 0.014, 0.014, ((a + b) / 2, y, -0.02), tint=STEEL * 0.8, skip=('-x', '+x', '-z'))


def ceiling(P, m, W, half, S):
    """A low dark lid: black ducts, spots on rails, and lines of blue light that wander like the light under a boat."""
    if S['open']:
        for i in W:
            if i['h'] > 1:
                flat(m, PAINT, i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2, i['y'] + i['h'] / 2, (0.25, 0.27, 0.28))
        return
    y, L = S['lid'], coarse(m)
    flat(m, PAINT, -half[0], half[0], -half[1], half[1], y, NIGHT, up=False)
    flat(m, PAINT, -half[0], half[0], -half[1], half[1], y + 0.02, (0.2, 0.2, 0.2))
    free = lambda x, z: not sd._inside(W, (x, y - 0.4, z))
    if half[1] < 6:
        return
    X = np.arange(-half[0], half[0] + 0.01, (0.8, 1.6, 4.0)[L])
    for q, z0 in enumerate(np.arange(-half[1] + 2, half[1], 4.0)):
        way = lambda x: z0 + 0.8 * math.sin(x * PI / 8 + q * 1.3) * math.sin((x + half[0]) * PI / (2 * half[0])) + 0.35 * math.sin(x * PI / 4 + q) * math.sin((x + half[0]) * PI / (2 * half[0]))
        for x0, x1 in zip(X, X[1:]):
            za, zb = way(x0), way(x1)
            if free(x0, za) and free(x1, zb):
                m.add(GLOW, [(x0, y - 0.05, za - 0.05), (x1, y - 0.05, zb - 0.05), (x1, y - 0.05, zb + 0.05), (x0, y - 0.05, za + 0.05)], [(0, 1, 2, 3)], tint=BLUE * (0.62 if q % 2 else 0.42))
    if L < 2:
        for x in np.arange(-half[0] + 4, half[0], 8.0):                      # ducts and spots
            for a, b in ml.spans([dict(i, x=i['z'], z=i['x'], w=i['d'], d=i['w']) for i in W], x, half[1], y - 0.4):
                m.tube(METAL, [(x, y - 0.42, a), (x, y - 0.42, b)], 0.24, (12, 6)[L], BLACK * 4)
                for z in np.arange(a + 1.5, b, 3.0):
                    m.lathe(METAL, [(0.27, -0.03), (0.27, 0.03)], (12, 6)[L], (x, y - 0.42, z), ml.LYING, BLACK * 6)
                    m.lathe(PAINT, [(0.07, 0), (0.07, 0.17)], 8, (x + 0.55, y - 0.36, z), tint=BLACK * 3)
                    m.lathe(GLOW, [(0.055, 0), (0, 0.001)], 8, (x + 0.55, y - 0.362, z), np.diag([1, -1, -1.0]), BLUE * 1.4 + 0.3)


STYLE = dict(wall='aquarium_wall', glass='tank_glass', unit=tank, ceiling=ceiling, open=False, plan='', storey=4.8, floors=2, roofed=True, lid=11.8, ground=FLOOR, ground_tint=np.array((1.0, 1.0, 1.0)), side=WALL, side_tint=(1.0, 1.0, 1.0), band=WALL, band_tint=(1.0, 1.0, 1.0),
             pier=WALL, pier_tint=(0.9, 0.9, 0.9), skirt=METAL, skirt_tint=BLACK * 3, edge=np.array((0.10, 0.14, 0.17)), bar=np.array((0.12, 0.13, 0.14)), wood='narra_wood', wood_tint=(1.3, 1.1, 0.95), sign_mat=METAL, sign_tint=np.array((0.03, 0.04, 0.05)),
             ceil=PAINT, ceil_tint=NIGHT * 1.6, lamp=BLUE, lamp_r=0.06, room=np.array((0.8, 0.92, 1.0)), rail='glass', sky_tint=(0.6, 0.8, 0.9), frame=np.array((0.14, 0.17, 0.19)), light=(0.60, 0.82, 1.0), top=PAINT, top_tint=(0.22, 0.24, 0.25))


def ocean_park_material(name):
    m = bpy.data.materials.get(name)
    if m or name not in (FISH, HAZE):
        return m or ml.material(name, 'ocean_park')
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes['Principled BSDF']
    c = t.nodes.new('ShaderNodeVertexColor')
    c.layer_name = 'Tint'
    t.links.new(c.outputs[0], b.inputs['Base Color'])
    if name == HAZE:
        t.links.new(c.outputs[0], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value, b.inputs['Alpha'].default_value, b.inputs['Roughness'].default_value = 0.8, 0.22, 1.0
    else:
        b.inputs['Roughness'].default_value = 0.35
    return m


class OceanParkModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return ocean_park_material(name)                     # looked up each time: the kit builder puts bare materials here


MODEL = 'OceanParkModel'


# ------------------------------------------------------------------ the great tank
def great_tank(m, items):
    L = coarse(m)
    x0, x1, z0, z1, h = -9.4, 23.0, -12.2, 12.2, 7.6
    c, foot = np.array((0.075, 0.085, 0.095)), 0.55
    sea = np.array(make_tanks.WATER['deep'][0]) * 0.5 + np.array(make_tanks.WATER['reef'][0]) * 0.5
    ways = ((x0, 13.2), (18.8, x1))
    # bed
    for a, b in ways:
        nx, nz = [max(2, int(v / (0.9, 1.8, 6)[L])) for v in (b - a, z1 - z0)]
        X, Z = np.linspace(a, b, nx + 1), np.linspace(z0, z1, nz + 1)
        v = [(x, 0.42 + 0.10 * math.sin(x * 1.1 + 2 * math.sin(z * 0.6)) + 0.05 * math.sin(z * 2.3 + x), z) for z in Z for x in X]
        m.add(SAND, v, [(j * (nx + 1) + i, (j + 1) * (nx + 1) + i, (j + 1) * (nx + 1) + i + 1, j * (nx + 1) + i + 1) for j in range(nz) for i in range(nx)], tint=(0.62, 0.80, 0.92), smooth=True)
    # glass, frames, a plinth of rock
    faces = [(0, z1, (x0 + 13.2) / 2, 13.2 - x0, h, 0), (PI, z0, (x0 + 13.2) / 2, 13.2 - x0, h, 0), (0, z1, 20.9, 4.2, h, 0), (PI, z0, 20.9, 4.2, h, 0), (0, z1, 16.0, 5.6, h, 3.6), (PI, z0, 16.0, 5.6, h, 3.6)]
    for yaw, z, x, w, top, low in faces:
        m.push(x, 0, z, yaw)
        pane(m, w, low if low else foot, top, sea, c, low == 0)
        m.pop()
    for x, yaw, top in ((x0, -PI / 2, h), (x1, PI / 2, h), (13.2, PI / 2, 2.4), (18.8, -PI / 2, 2.4)):
        m.push(x, 0, 0, yaw)
        pane(m, z1 - z0, foot, top, sea, c, True, frame=top > 5)
        m.pop()
    # the arch of the tunnel
    A = [(13.2, 2.4)] + [(16 - 2.8 * math.cos(t), 2.4 + 1.2 * math.sin(t)) for t in np.linspace(0, PI, (13, 8, 5)[L])[1:-1]] + [(18.8, 2.4)]
    for (ax, ay), (bx, by) in zip(A, A[1:]):
        m.add(GLASS, [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)], [(0, 1, 2, 3)], tint=(0.55, 0.82, 0.92))
        m.add(HAZE, [(ax, ay + 0.03, z0), (bx, by + 0.03, z0), (bx, by + 0.03, z1), (ax, ay + 0.03, z1)], [(0, 1, 2, 3)], tint=sea * 1.4)
    if L < 2:
        for z in np.linspace(z0, z1, 9):
            m.tube(METAL, [(x, y - 0.02, z) for x, y in A], 0.055 if abs(z) < 12 else 0.10, (7, 4)[L], c * 1.4)
        for x in (13.2, 18.8):
            block3(m, METAL, x - 0.06, x + 0.06, 2.34, 2.46, z0, z1, c * 1.4)
            block3(m, GLOW, x - (0.10 if x > 16 else -0.02), x + (0.10 if x < 16 else -0.02), foot - 0.06, foot - 0.02, z0 + 0.1, z1 - 0.1, BLUE * 0.7)
    for s, z in ((0, z1), (PI, z0)):                                         # the mouths: a frame, and its name over it
        m.push(16, 0, z, s)
        if L < 2:
            for u in (-2.98, 2.80):
                block3(m, ROCK, u, u + 0.18, 0, 3.6, -0.2, 0.22, (0.55, 0.6, 0.65))
        ml.picture(m, -2.4, 2.4, 3.95, 3.95 + 4.8 * 112 / 1024, 0.16, WHERE['signs']['hall_1'], (0.95,) * 3)
        if L < 2:
            block3(m, METAL, -2.46, 2.46, 3.89, 4.53, 0.05, 0.145, c, skip=('-z',))
        m.pop()
    # the lid, with bright water under it
    block3(m, METAL, x0 - 0.1, x1 + 0.1, h, h + 0.34, z0 - 0.1, z1 + 0.1, c, skip=())
    flat(m, GLOW, x0 + 0.1, x1 - 0.1, z0 + 0.1, z1 - 0.1, h - 0.02, np.array((0.10, 0.36, 0.50)) * 0.8, up=False)
    if L < 2:
        g = np.random.default_rng(5)
        for x in np.arange(x0 + 2.5, x1, 4.1):
            for z in np.arange(-9.5, 10, 4.75):
                m.lathe(GLOW, [(0.75, 0), (0, 0.001)], 10, (x, h - 0.03, z), np.diag([1, -1, -1.0]), np.array((0.75, 0.95, 1.0)) * 1.1)
                if L == 0:                                                   # shafts of light
                    for q in range(2):
                        a, w, d = g.uniform(0, PI), g.uniform(0.3, 0.6), g.uniform(4.0, 5.6)
                        cx, cz = math.cos(a) * w, math.sin(a) * w
                        if abs(x - 16) < 3.6:
                            d = 3.2
                        v = [(x - cx, h - 0.05, z - cz), (x + cx, h - 0.05, z + cz), (x + cx * 2 + 0.6, h - d, z + cz * 2), (x - cx * 2 + 0.6, h - d, z - cz * 2)]
                        m.add(HAZE, v, [(0, 1, 2, 3)], tint=np.array([(0.30, 0.50, 0.58)] * 2 + [tuple(sea * 0.8)] * 2))
    for q, x in enumerate(np.arange(x0 + 4, 13, 4.6) if L < 2 else (2.0,)):  # the water itself: thin sheets one behind the other
        for s in (-1, 1):
            m.push(x, 0, 0, PI / 2)
            m.pop()
    for z in ((-6, 0, 6) if L < 2 else (0,)):
        for a, b, low in ((x0 + 0.2, 13.0, 0.45), (13.0, 19.0, 3.75), (19.0, x1 - 0.2, 0.45)):
            v = [(a, low, z), (b, low, z), (b, h - 0.05, z), (a, h - 0.05, z)]
            m.add(HAZE, v, [(0, 1, 2, 3)], tint=np.array([sea * 0.55] * 2 + [sea * 1.5] * 2))
    for x in ((-2, 6) if L < 2 else ()):
        v = [(x, 0.45, z0 + 0.2), (x, 0.45, z1 - 0.2), (x, h - 0.05, z1 - 0.2), (x, h - 0.05, z0 + 0.2)]
        m.add(HAZE, v, [(0, 1, 2, 3)], tint=np.array([sea * 0.55] * 2 + [sea * 1.5] * 2))
    # rocks, corals, kelp
    stone = (0.62, 0.66, 0.72)
    m.level = max(L, 1)                                                      # seen through metres of water: half the detail does
    for i in items:
        if i['material'] == 'coral':
            r = i['w']
            sl.rock(m, (i['x'], 0.3, i['z']), (r, r * 1.05, r), 11 + int(i['x']), ROCK, stone)
    for q, (cx, cz, a, w) in enumerate(((-4.6, 8.6, 0.0, 3.6), (7.6, 8.9, 0.0, 4.2), (-3.0, -8.8, PI, 4.6), (8.2, -8.6, PI, 3.4), (2.2, 0.2, 0.9, 3.2))):
        m.push(cx, 0, cz, a)                                                 # banks of coral, the low side to the glass
        sl.reef(m, -w, w, -1.7, 2.2, 0.42, 31 + q * 9, (0.34, 0.30, 0.2)[L], ROCK, 1.9, stone, 3 if L < 2 else 1)
        m.pop()
    m.push(20.9, 0, 0, PI / 2)
    sl.reef(m, -10.5, 10.5, -1.1, 1.1, 0.42, 88, (0.30, 0.25, 0.15)[L], ROCK, 1.35, stone, 3 if L < 2 else 1)
    m.pop()
    m.level = L
    # what swims
    keep = L
    if L < 2:
        mid = (2.0, 0.0)
        m.level = max(L, 1)
        m.level = 2                                                          # a wall of trevallies turning as one
        sl.shoal(m, mid, 7.6, 4.7, (150, 60)[L], 0.62, 0, 3, (1.7, 1.1))
        m.level = max(L, 1)
        sl.shoal(m, (4.5, 2.5), 6.6, 2.8, (26, 10)[L], 0.42, 3, 4, (1.2, 0.7))
        sl.shoal(m, (-2.0, -2.5), 5.4, 2.6, (18, 8)[L], 0.42, 1, 5, (1.0, 0.7))
        sl.shoal(m, (6.0, -5.0), 3.4, 2.4, 4, 1.05, 4, 7, (0.5, 0.4))
        m.level = keep
        for q, (t, r, y, s) in enumerate(((0.4, 8.8, 3.6, 1.9), (3.6, 9.2, 5.0, 1.6))):
            sl.fish(m, (mid[0] + math.sin(t) * r, y, math.cos(t) * r), t + PI / 2, s, 5, mid, None, -0.25)
        for t, r, y, w, cx in ((1.0, 6.4, 5.3, 2.6, 13.5), (4.0, 6.0, 6.0, 2.0, 13.0), (2.4, 5.5, 3.6, 1.7, 1.0)):
            sl.ray(m, (cx + math.sin(t) * r, y, math.cos(t) * r), t + PI / 2, w, FISH, 0.3, '#3a4248', centre=(cx, 0.0), roll=-0.18)


def pane(m, w, lo, hi, sea, c, foot, frame=True):
    """One face of the great tank, looking along +z. Panels of 4 m, glued so that only a thin line shows."""
    L = coarse(m)
    quad(m, GLASS, -w / 2, w / 2, lo, hi, 0.0, (0.55, 0.80, 0.90))
    quad(m, HAZE, -w / 2, w / 2, lo, hi, -0.06, np.array(sea) * 0.9)
    if foot:
        quad(m, ROCK, -w / 2, w / 2, 0, lo, 0.05, (0.55, 0.60, 0.65))
        if L < 2:
            block3(m, METAL, -w / 2, w / 2, lo - 0.05, lo + 0.03, -0.1, 0.10, c, skip=('-z',))
            quad(m, GLOW, -w / 2, w / 2, lo - 0.075, lo - 0.05, 0.09, BLUE * 0.8)
    if L < 2:
        n = max(1, round(w / 4))
        for q in range(1, n):
            u = -w / 2 + w * q / n
            quad(m, GLOW, u - 0.008, u + 0.008, lo, hi, 0.004, BLUE * 0.16)
        if frame:
            block3(m, METAL, -w / 2 - 0.1, w / 2 + 0.1, hi - 0.16, hi, -0.05, 0.14, c, skip=('-z',))
            for u in (-w / 2 - 0.1, w / 2 - 0.05):
                block3(m, METAL, u, u + 0.15, lo - 0.5 if foot else lo, hi, -0.05, 0.14, c, skip=('-z',))


# ------------------------------------------------------------------ the open pool
def pool(m, r0, r1, h, top):
    """A round pool of made rock to walk along: starfish, urchins and small fish in clear water."""
    L = coarse(m)
    n = (44, 24, 14)[L]
    A = np.linspace(0, 2 * PI, n + 1)
    rough = lambda a, k: 0.06 * math.sin(a * 7 + k) + 0.05 * math.sin(a * 13 + 2 * k) + 0.03 * math.sin(a * 23 + k)
    rings = [(r1 + 0.10, 0.0), (r1 + 0.02, h * 0.45), (r1 - 0.03, h * 0.88), ((r0 + r1) / 2, h + 0.03), (r0 + 0.02, h * 0.9), (r0 - 0.08, h * 0.4), (r0 - 0.2, 0.1)]
    v = []
    for j, (r, y) in enumerate(rings):
        for i, a in enumerate(A):
            a_ = a if i < n else 0.0
            q = r + rough(a_, j) * (0.8 if j not in (0, 6) else 0.3)
            v.append((math.sin(a) * q, y + (rough(a_ + 1, j) * 0.5 if 0 < j < 6 else 0), math.cos(a) * q))
    m.add(ROCK, v, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(6) for i in range(n)], tint=(0.95, 0.93, 0.90), smooth=True)
    ml.annulus(m, SAND, 0, 0, 0, r0, 0.10, n, (0.75, 0.88, 0.95))
    ml.annulus(m, WATER, 0, 0, 0, r0 + 0.02, top, n, np.array((0.10, 0.30, 0.36))) if L == 2 else ml.annulus(m, GLASS, 0, 0, 0, r0 + 0.02, top, n, (0.50, 0.82, 0.90))
    if L < 2:
        ml.annulus(m, HAZE, 0, 0, 0, r0, top - 0.05, n, (0.05, 0.22, 0.28))
        g = np.random.default_rng(3)
        for q in range((9, 4)[L]):
            a, r = q * 2.4, r0 * math.sqrt((q + 0.5) / 9) * 0.85
            x, z = math.sin(a) * r, math.cos(a) * r
            sl.rock(m, (x, 0.08, z), (g.uniform(0.2, 0.42), g.uniform(0.14, 0.36), g.uniform(0.2, 0.36)), q, ROCK, (0.8, 0.8, 0.8))
            star(m, (x + 0.42, 0.11, z), 0.13, lin(('#d8582c', '#2f6fc0', '#c8406a')[q % 3]) * 0.9, a)
        for q in range((5, 2)[L]):
            a = q * 1.3 + 0.5
            sl.antler(m, (math.sin(a) * 1.4, 0.1, math.cos(a) * 1.4), 0.3, lin(('#d8b84a', '#c8607a', '#8a5ab0')[q % 3]), q)
        keep, m.level = L, max(L, 1)
        sl.shoal(m, (0, 0), 1.5, 0.42, (14, 6)[keep], 0.15, 3, 8, (0.45, 0.10))
        sl.shoal(m, (0, 0), 0.9, 0.40, (6, 3)[keep], 0.14, 2, 9, (0.35, 0.10))
        m.level = keep
        ml.pipe_ring(m, METAL, 0, 0, r1 + 0.42, 0.62, 0.022, n, STEEL * 1.2)
        for q in range(16):
            a = q * PI / 8
            rod(m, (math.sin(a) * (r1 + 0.42), 0, math.cos(a) * (r1 + 0.42)), (math.sin(a) * (r1 + 0.42), 0.62, math.cos(a) * (r1 + 0.42)), 0.018, STEEL)


def star(m, at, r, c, yaw=0.0):
    m.push(*at, yaw)
    v = [(0, r * 0.32, 0)]
    for q in range(10):
        a, k = q * PI / 5, r if q % 2 == 0 else r * 0.38
        v.append((math.sin(a) * k, 0.012, math.cos(a) * k))
    m.add(PAINT, v, [(0, 1 + q, 1 + (q + 1) % 10) for q in range(10)], tint=np.array([c * 1.2] + [c * (0.7 if q % 2 else 1.0) for q in range(10)]))
    m.pop()


# ------------------------------------------------------------------ the whale
def whale(m, y, long_=13.0):
    """The bones of a whale as a museum hangs them: skull and jaws, a spine, ribs, small hands. Along z, head to +z."""
    L = coarse(m)
    bone = np.array((0.66, 0.60, 0.48))
    way = lambda t: np.array((0.0, y + 0.45 * math.sin(t * PI * 0.9) - 0.9 * max(0, t - 0.62) ** 1.4, long_ * (0.26 - t * 0.76)))      # t: 0 at the neck, 1 at the tail
    k = (30, 15, 7)[L]
    for q in range(k):                                                       # vertebrae
        t = (q + 0.5) / k
        p, s = way(t), 0.21 * (1 - 0.72 * t)
        m.lathe(PAINT, [(s, -0.36 * long_ * 0.76 / k), (s * 0.8, 0), (s, 0.36 * long_ * 0.76 / k)], (9, 6, 4)[L], tuple(p), ml.LYING, bone * (0.9 + 0.15 * rnd(q)))
        if L < 2:
            m.box(PAINT, 0.035, s * 2.0, 0.12 * (1 - t * 0.5), (0, p[1] + s * 1.7, p[2] - 0.04), tint=bone * 0.92)
            if t < 0.8:
                m.box(PAINT, s * 4.4, 0.035, 0.12, tuple(p), tint=bone * 0.92)
    for q in range((13, 9, 5)[L]):                                           # ribs
        t = 0.035 + q * 0.036 * 13 / (13, 9, 5)[L]
        p, w = way(t), 1.12 * math.sin(PI * (0.30 + 0.62 * q / (13, 9, 5)[L]))
        for s in (-1, 1):
            P = [(s * w * math.sin(a) * 1.0, p[1] + 0.05 - w * 0.95 * (1 - math.cos(a)), p[2] - 0.35 * a / 2.3) for a in np.linspace(0.12, 2.25, (9, 6, 4)[L])]
            m.tube(PAINT, P, 0.05 if q else 0.065, (6, 4, 3)[L], bone)
    n0 = way(0)
    z0, z1 = n0[2] + 0.15, n0[2] + long_ * 0.27
    X = np.linspace(0, 1, (12, 8, 5)[L])                                     # skull: a broad back and a long narrow beam that bends down
    ring = (8, 6, 4)[L]
    V = []
    for t in X:
        w, h = np.interp(t, (0, 0.14, 0.3, 0.45, 1), (0.36, 0.86, 0.62, 0.34, 0.05)), np.interp(t, (0, 0.14, 0.3, 0.45, 1), (0.30, 0.46, 0.34, 0.16, 0.04))
        for a in np.arange(ring) / ring * 2 * PI + PI / ring:
            V.append((math.sin(a) * w, n0[1] + 0.05 + 0.25 * math.sin(t * PI) - 0.55 * t * t + math.cos(a) * h, z0 + (z1 - z0) * t))
    m.add(PAINT, V, [(j * ring + i, (j + 1) * ring + i, (j + 1) * ring + (i + 1) % ring, j * ring + (i + 1) % ring) for j in range(len(X) - 1) for i in range(ring)] + [tuple(range(ring)), tuple(range((len(X) - 1) * ring, len(X) * ring))[::-1]], tint=bone, smooth=True)
    for s in (-1, 1):                                                        # the two bows of the lower jaw, and the hands
        P = [(s * (0.72 * math.sin(PI * (0.12 + 0.80 * t)) + 0.05), n0[1] - 0.5 - 0.42 * math.sin(t * PI * 0.7), z0 + 0.2 + (z1 - z0 - 0.1) * t) for t in np.linspace(0, 1, (12, 7, 4)[L])]
        m.tube(PAINT, P, 0.085, (7, 5, 3)[L], bone * 0.95)
        h = way(0.06)
        m.tube(PAINT, [(s * 0.75, h[1] - 0.7, h[2]), (s * 1.2, h[1] - 1.05, h[2] - 0.15), (s * 1.6, h[1] - 1.35, h[2] - 0.45)], 0.075, (7, 4, 3)[L], bone)
        if L < 2:
            for q in range(4):
                m.tube(PAINT, [(s * 1.6, h[1] - 1.35, h[2] - 0.40 - q * 0.05), (s * (1.95 - 0.03 * q), h[1] - 1.62, h[2] - 0.55 - q * 0.17), (s * (2.15 - 0.10 * q), h[1] - 1.80, h[2] - 0.75 - q * 0.27)], 0.026, (5, 3)[L], bone)
    for t in (-0.16, 0.12, 0.42, 0.78):                                      # wires
        p = way(max(t, 0)) if t >= 0 else np.array((0, n0[1] + 0.2, z0 + 1.2))
        for s in (-1, 1):
            rod(m, (s * 0.06, p[1] + 0.2, p[2]), (s * 0.9, 11.7, p[2] + 0.2), 0.008, STEEL, 4)


# ------------------------------------------------------------------ a block
def own(m, data, items, plan):
    STYLE['plan'] = plan
    STYLE['open'] = not any(i['material'] == 'glass_roof' for i in items)
    done = set()
    if plan == 'landmark':
        great_tank(m, items)
        done |= {id(i) for i in items if i['material'] in ('tank_water', 'coral') or i['material'] == 'tank_glass' and min(i['w'], i['h'], i['d']) > 0.1 or i['material'] == 'steel' and i['y'] < 9}
    if plan == 'crossing-a':
        whale(m, 9.5)
    ring = [i for i in items if i['material'] == 'rock']
    if ring:
        disc = next(i for i in items if i['material'] == 'tank_water')
        pool(m, 2.5, 2.95, 1.0, disc['y'] + disc['h'] / 2)
        done |= {id(i) for i in (*ring, disc)}
    return done


def horizon(m, k):
    ml.city(m, k, seed=57, bay=True)
    m.box(WATER, 2600, 0.5, 1400, (0, -1.4, 785), tint=np.array((0.045, 0.075, 0.09)), skip=('-y', '-x', '+x', '-z', '+z'))


# ------------------------------------------------------------------ props
def stone_edge(m, w, h, d, tint=(0.9, 0.9, 0.9), seed=1, inner=0.16):
    """A tub of made rock: rough outside, hollow on top."""
    n = mp.n_(m, 28)
    A = np.linspace(0, 2 * PI, n + 1)
    sq = lambda a: 1 / max(abs(math.cos(a)), abs(math.sin(a))) ** 0.72
    rings = [(1.0, 0.0), (0.97, h * 0.5), (0.95, h * 0.9), (0.95 - inner / 2, h), (0.95 - inner, h * 0.92), (0.92 - inner, h * 0.6)]
    v = []
    for j, (r, y) in enumerate(rings):
        for i, a in enumerate(A):
            q = 0 if i == n else i
            e = 1 + (0.035 * math.sin(q * 1.9 + j * 1.3 + seed) + 0.025 * math.sin(q * 3.7 + j)) * (j not in (0,))
            s = min(sq(a), 1.32) * r * e
            v.append((max(-w / 2, min(w / 2, math.sin(a) * s * w / 2)), y + (0.02 * math.sin(q * 2.7 + seed) if 0 < j else 0), max(-d / 2, min(d / 2, math.cos(a) * s * d / 2))))
    m.add(ROCK, v, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(5) for i in range(n)], tint=tint, smooth=True)


def p_rock_planter(m):
    """2.4 x 1.1 x 1.2: a tub of made rock with ferns."""
    stone_edge(m, 2.4, 0.62, 1.2, (0.85, 0.85, 0.85), 2)
    m.box(PAINT, 2.0, 0.05, 0.85, (0, 0.5, 0), tint=(0.04, 0.03, 0.02), skip=('-y',))
    for q, (x, z) in enumerate(((-0.72, 0.05), (-0.2, -0.12), (0.32, 0.12), (0.8, -0.05))):
        ml.fern(m, x, 0.5, z, 0.62 + 0.1 * (q % 2), q + 3, lin('#4f8a44') * 1.6)


def p_touch_pool(m):
    """2.4 x 1.0 x 1.4: a low basin with sea stars, at the height of a child's hands."""
    stone_edge(m, 2.4, 0.92, 1.4, (0.9, 0.9, 0.88), 5, 0.2)
    m.box(SAND, 2.0, 0.04, 1.02, (0, 0.62, 0), tint=(0.85, 0.95, 1.0), skip=('-y',))
    for q, (x, z, c) in enumerate(((-0.6, 0.12, '#d8582c'), (-0.1, -0.22, '#2f6fc0'), (0.35, 0.18, '#c8406a'), (0.72, -0.14, '#e0a23a'))):
        star(m, (x, 0.645, z), 0.13, lin(c), q)
    if coarse(m) < 2:
        for q, x in enumerate((-0.85, 0.12, 0.9)):
            sl.rock(m, (x, 0.62, 0.22 - 0.2 * q), (0.13, 0.12, 0.11), q, ROCK, (0.8, 0.8, 0.8))
        sl.anemone(m, (-0.32, 0.63, 0.24), 0.10, lin('#c88ab0'), 2)
    m.box(GLASS, 2.0, 0.004, 1.04, (0, 0.82, 0), tint=(0.5, 0.85, 0.92), skip=('-x', '+x', '-z', '+z'))
    m.push(0, 0, 0.705)
    m.pop()


def p_concrete_block(m):
    """2.4 x 1.1 x 0.7: a wave-shaped bench of cast concrete with a lit foot."""
    prof = [(-0.35, 0.06), (0.35, 0.06), (0.35, 0.44), (0.05, 0.47), (-0.12, 0.62), (-0.18, 1.02), (-0.24, 1.10), (-0.33, 1.08), (-0.35, 0.95)]
    k = len(prof)
    v = [(x, y, z) for x in (-1.2, 1.2) for z, y in prof]
    c = (0.42, 0.45, 0.47)
    m.add(PAINT, v, [tuple(range(k))[::-1], tuple(range(k, 2 * k))] + [(j, (j + 1) % k, k + (j + 1) % k, k + j) for j in range(k)], tint=c)
    m.box(DARK, 2.3, 0.06, 0.6, (0, 0.03, 0), tint=BLACK)
    for z in (0.351, -0.351):
        m.push(0, 0, 0, 0 if z > 0 else PI)
        quad(m, GLOW, -1.15, 1.15, 0.065, 0.085, 0.351, BLUE * 0.9)
        m.pop()
    if coarse(m) < 2:
        for x in np.arange(-0.96, 1.0, 0.12):
            m.box('narra_wood', 0.09, 0.03, 0.34, (x, 0.475, 0.17), tint=(1.5, 1.25, 1.0), bevel=0.006)


def p_ticket_desk(m):
    """2.2 x 1.15 x 0.9: a counter with a ribbed front, a screen, a scanner and leaflets."""
    m.box(WALL, 2.1, 1.0, 0.7, (0, 0.55, 0), tint=(1.2, 1.2, 1.2), skip=('-y',))
    m.box(DARK, 2.0, 0.06, 0.62, (0, 0.03, 0), tint=BLACK)
    m.box('narra_wood', 2.2, 0.05, 0.9, (0, 1.075, 0), tint=(1.5, 1.25, 1.0), bevel=0.01)
    quad(m, GLOW, -1.05, 1.05, 1.02, 1.04, 0.36, BLUE)
    mp.words(m, 'TICKETS', 0, 0.62, 0.356, 1.0, 0.18, WHITE, GLOW)
    m.box(DARK, 0.42, 0.02, 0.3, (-0.6, 1.11, -0.12), tint=BLACK * 2)
    m.push(0.62, 1.10, -0.1, PI + 0.3)
    m.box(DARK, 0.2, 0.015, 0.14, (0, 0.008, 0), tint=BLACK * 2)
    m.pop()
    for q, c in enumerate(('#2f8aa8', '#e8a23a', '#d8582c')):
        m.box(PAINT, 0.12, 0.035, 0.2, (-0.2 + q * 0.15, 1.118, 0.24), tint=lin(c))


def p_jelly_tube(m):
    """1.0 x 2.6 x 1.0: a column of clear acrylic with jellies that rise and sink."""
    n = mp.n_(m, 32)
    m.lathe(METAL, [(0.5, 0), (0.5, 0.5), (0.47, 0.54)], n, tint=BLACK * 4)
    m.lathe(METAL, [(0.47, 2.36), (0.5, 2.4), (0.5, 2.6), (0, 2.6)], n, tint=BLACK * 4)
    m.lathe(GLOW, [(0.44, 0.541), (0, 0.542)], n, tint=np.array((0.25, 0.35, 1.0)) * 0.9)
    m.lathe(GLOW, [(0.44, 0), (0, 0.001)], n, (0, 2.36, 0), np.diag([1, -1, -1.0]), np.array((0.5, 0.4, 1.0)) * 0.8)
    m.lathe(GLASS, [(0.46, 0.54), (0.46, 2.36)], n, tint=(0.6, 0.7, 1.0), caps=(False, False))
    m.lathe(HAZE, [(0.44, 0.55), (0.44, 2.35)], n, tint=(0.03, 0.06, 0.30), caps=(False, False))
    for q, (x, y, z, r) in enumerate(((-0.12, 1.95, 0.08, 0.15), (0.16, 1.45, -0.1, 0.12), (-0.08, 1.1, -0.05, 0.10), (0.12, 2.1, 0.16, 0.08))):
        sl.jelly(m, (x, y, z), r, lin(('#d88ae0', '#7a9cff', '#f0a070', '#8ae0f0')[q]), q, GLOW, 0.8)


def p_info_stand(m):
    """0.9 x 1.5 x 0.4: a leaning lit panel on a steel foot."""
    m.box(METAL, 0.8, 0.03, 0.4, (0, 0.015, 0), tint=BLACK * 4)
    m.box(METAL, 0.10, 0.9, 0.06, (0, 0.45, -0.05), tint=BLACK * 4)
    t = 0.35
    T = np.array([[1, 0, 0], [0, math.cos(t), math.sin(t)], [0, -math.sin(t), math.cos(t)]])
    m.box(METAL, 0.9, 0.66, 0.05, (0, 1.17, 0.0), T, BLACK * 5, bevel=0.01)
    v, f = label(3)
    m.add(ml.SHOPS, [(x * 1.38, y * 1.45, 0.028) for x, y, _ in v], f, (0, 1.17, 0.0), T, (0.9,) * 3, uv=label_uv(3))


def plush(m, x, y, z, c, s=1.0, yaw=0.0):
    """A soft toy fish."""
    sl.fish(m, (x, y + 0.075 * s, z), yaw, 0.26 * s, 1 if s > 1 else 3, None, CLOTH)


def p_gift_shelf(m):
    """1.6 x 1.7 x 0.5: soft fish, mugs and snow globes."""
    for x in (-0.78, 0.78):
        m.box('narra_wood', 0.04, 1.7, 0.5, (x, 0.85, 0), tint=(1.5, 1.25, 1.0))
    m.box(WALL, 1.52, 1.64, 0.02, (0, 0.84, -0.23), tint=(1.6, 1.6, 1.6))
    L = coarse(m)
    for k, y in enumerate((0.12, 0.62, 1.12, 1.66)):
        m.box('narra_wood', 1.54, 0.035, 0.48, (0, y, 0), tint=(1.5, 1.25, 1.0))
        if k == 3 or L == 2:
            continue
        for q in range(7):
            x = -0.64 + q * 0.21
            if k == 0:
                sl.fish(m, (x, y + 0.12, 0.05), 0.9 + 0.2 * rnd(q), 0.30, (1, 2, 3)[q % 3], None, CLOTH)
            elif k == 1:
                c = lin(('#2f8aa8', '#e8a23a', '#d8582c', '#efe6d2')[q % 4])
                m.lathe(PAINT, [(0.042, 0), (0.045, 0.1), (0.038, 0.1), (0.036, 0.02)], 10, (x, y + 0.018, 0.06), tint=c, caps=(True, True))
                m.tube(PAINT, [(x + 0.044, y + 0.09, 0.06), (x + 0.08, y + 0.075, 0.06), (x + 0.076, y + 0.045, 0.06), (x + 0.044, y + 0.035, 0.06)], 0.007, 4, c)
            else:
                m.lathe('narra_wood', [(0.055, 0), (0.05, 0.04)], 10, (x, y + 0.018, 0.04), tint=(1.2, 1.0, 0.8))
                m.lathe(GLASS, [(0.04, 0.04), (0.066, 0.09), (0.05, 0.145), (0, 0.165)], 12, (x, y + 0.018, 0.04), tint=(0.7, 0.9, 1.0))
                sl.antler(m, (x, y + 0.055, 0.04), 0.07, lin(('#c8607a', '#d8b84a')[q % 2]), q) if L == 0 else None
    mp.words(m, 'DEEP BLUE', 0, 1.60, 0.255, 0.7, 0.07, WHITE)


def p_dive_rack(m):
    """1.8 x 1.6 x 0.6: air bottles below, suits and fins above."""
    for x in (-0.86, 0.86):
        for z in (-0.26, 0.26):
            rod(m, (x, 0, z), (x, 1.58, z * 0.1), 0.022, STEEL)
    for y, z in ((1.57, 0.0), (0.72, 0.16), (0.10, 0.26), (0.10, -0.26)):
        rod(m, (-0.88, y, z), (0.88, y, z), 0.02, STEEL)
    for q in range(6):
        x, c = -0.7 + q * 0.28, lin(('#e0b02a', '#c8d0d4', '#e0b02a', '#2f6fa8', '#c8d0d4', '#e0b02a')[q]) * 0.85
        m.lathe(PAINT, [(0.085, 0.04), (0.09, 0.08), (0.09, 0.52), (0.06, 0.60), (0.028, 0.63)], mp.n_(m, 14), (x, 0, 0.10), tint=c)
        m.lathe(METAL, [(0.025, 0.63), (0.025, 0.70), (0.035, 0.70), (0.035, 0.74)], 8, (x, 0, 0.10), tint=STEEL)
        m.lathe(RUBBER, [(0.095, 0.03), (0.095, 0.10)], mp.n_(m, 14), (x, 0, 0.10), tint=BLACK * 2)
    for q, x in enumerate((-0.55, 0.0, 0.55)):                               # suits on hangers
        c = (BLACK * 2.5, lin('#1f3a54'), BLACK * 2.5)[q]
        s = [(0.05, 1.50), (0.21, 1.43), (0.205, 1.30), (0.15, 1.05), (0.165, 0.82)]
        n = mp.n_(m, 14)
        v = [(x + math.sin(a) * w, y, -0.06 + math.cos(a) * (0.055 if y < 1.48 else 0.03)) for w, y in s for a in np.arange(n) / n * 2 * PI]
        m.add(CLOTH, v, [((j + 1) * n + i, j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n)[::-1] for j in range(4) for i in range(n)], tint=c, smooth=True)
        m.tube(METAL, [(x, 1.50, -0.05), (x, 1.56, -0.03), (x, 1.60, 0.0)], 0.005, 4, STEEL)
        for e in (-1, 1):
            m.tube(CLOTH, [(x + e * 0.19, 1.41, -0.06), (x + e * 0.245, 1.22, -0.05), (x + e * 0.25, 0.98, -0.04)], 0.042, mp.n_(m, 7), c)
            m.box(CLOTH, 0.012, 0.5, 0.012, (x + e * 0.15, 1.14, 0.0), tint=lin('#2fa0c0'))


def p_hanging_ray(m):
    """3.0 x 0.8 x 2.4: a ray made of cloth over ribs, lit from inside. It hangs from the roof."""
    sl.ray(m, (0, 0.3, 0.1), 0.0, 2.9, CLOTH, 0.42, '#5f90aa', '#d8e6e8', dots=False)
    for x, z in ((-0.7, 0.1), (0.7, 0.1), (0, 0.6)):
        rod(m, (x, 0.42, z), (x * 0.3, 1.0, z * 0.4), 0.004, STEEL, 4)
    for s in (-1, 1):
        m.tube(GLOW, [(s * 0.15, 0.20, 0.55), (s * 0.7, 0.22, 0.35), (s * 1.2, 0.36, 0.12)], 0.012, 4, BLUE * 0.8)


def p_coral_cluster(m):
    """1.6 x 1.0 x 1.4: a model of a piece of reef."""
    sl.rock(m, (0, 0, 0), (0.75, 0.5, 0.62), 4, ROCK, (0.9, 0.9, 0.9))
    for q, (x, y, z) in enumerate(((-0.35, 0.36, 0.1), (0.3, 0.38, -0.1), (0.0, 0.44, 0.2))):
        (sl.antler, sl.plates, sl.tubes)[q](m, (x, y, z), 0.4, lin(('#c8607a', '#5a9a8a', '#d8b84a')[q]), q)


def p_pump_unit(m):
    """1.8 x 1.7 x 2.6: a sea-water pump on a steel skid: motor, pump, filter drum, valves, a panel."""
    n = lambda k: mp.n_(m, k)
    c, blue = lin('#d8a62a') * 0.85, lin('#2f6f94') * 0.9
    for x in (-0.8, 0.8):
        m.box(PAINT, 0.12, 0.16, 2.6, (x, 0.12, 0), tint=c, bevel=0.01)
    for z in (-1.2, -0.4, 0.4, 1.2):
        m.box(PAINT, 1.5, 0.10, 0.10, (0, 0.13, z), tint=c)
    m.box(METAL, 1.5, 0.02, 2.4, (0, 0.20, 0), tint=STEEL * 0.8)
    LY = ml.LYING
    m.lathe(PAINT, [(0.30, 0), (0.33, 0.04), (0.33, 0.78), (0.24, 0.86), (0.20, 0.94), (0, 0.94)], n(24), (-0.35, 0.62, 0.22), LY, blue)      # motor
    for q in range(n(18)):
        a = q * 2 * PI / n(18)
        m.box(PAINT, 0.012, 0.045, 0.66, (-0.35 + math.sin(a) * 0.345, 0.62 + math.cos(a) * 0.345, 0.64), ml_roll(a), blue * 0.85)
    m.box(PAINT, 0.22, 0.14, 0.26, (-0.35, 1.0, 0.62), tint=blue, bevel=0.015)
    m.box(METAL, 0.5, 0.22, 0.7, (-0.35, 0.31, 0.6), tint=STEEL * 0.7)
    m.lathe(METAL, [(0.05, 0), (0.05, 0.35)], 10, (-0.35, 0.62, -0.1), LY, STEEL)
    m.lathe(PAINT, [(0.12, 0), (0.36, 0.05), (0.40, 0.14), (0.36, 0.26), (0.18, 0.32), (0.18, 0.44), (0.24, 0.44), (0.24, 0.48), (0, 0.48)], n(28), (-0.35, 0.62, -0.58), LY, lin('#3f8a5a') * 0.8)      # pump
    m.tube(PAINT, [(-0.62, 0.75, -0.45), (-0.66, 1.1, -0.45), (-0.60, 1.32, -0.45), (-0.40, 1.42, -0.45), (0.10, 1.42, -0.45), (0.30, 1.36, -0.45)], 0.10, n(12), lin('#3f8a5a') * 0.8)
    m.lathe(PAINT, [(0.18, 0.20), (0.34, 0.34), (0.36, 0.40), (0.36, 1.32), (0.30, 1.46), (0.12, 1.54), (0.12, 1.60), (0, 1.60)], n(26), (0.44, 0, -0.45), tint=WHITE * 0.9)      # drum
    for y in (0.46, 1.24):
        m.lathe(METAL, [(0.372, y), (0.372, y + 0.05)], n(26), (0.44, 0, -0.45), tint=STEEL)
    for a in (0.6, 2.7, 4.8):
        m.box(METAL, 0.06, 0.24, 0.06, (0.44 + math.sin(a) * 0.3, 0.3, -0.45 + math.cos(a) * 0.3), tint=STEEL)
    for z, col in ((-1.05, '#c8322a'), (0.15, '#c8322a')):                   # hand wheels
        x = 0.35 if z > 0 else -0.35
        m.tube(METAL, [(x + math.sin(a) * 0.15, 1.26 if z < 0 else 0.95, z + math.cos(a) * 0.15) for a in np.linspace(0, 2 * PI, n(18) + 1)], 0.016, n(6), lin(col))
        rod(m, (x, 0.62 if z < 0 else 0.4, z), (x, 1.26 if z < 0 else 0.95, z), 0.018, STEEL)
        for a in (0, PI / 2):
            rod(m, (x - math.sin(a) * 0.15, 1.26 if z < 0 else 0.95, z - math.cos(a) * 0.15), (x + math.sin(a) * 0.15, 1.26 if z < 0 else 0.95, z + math.cos(a) * 0.15), 0.01, lin(col), 5)
    m.tube(PAINT, [(0.44, 0.40, -0.1), (0.44, 0.36, 0.1), (0.36, 0.36, 0.3), (0.36, 0.36, 1.25)], 0.09, n(12), lin('#3f8a5a') * 0.8)
    m.lathe(METAL, [(0.15, 0), (0.15, 0.05)], n(16), (0.36, 0.36, 1.22), LY, STEEL)
    m.box(PAINT, 0.62, 0.95, 0.24, (0.42, 1.12, 0.92), tint=(0.42, 0.44, 0.45), bevel=0.015)       # panel
    for s in (-1, 1):
        rod(m, (0.42 + s * 0.25, 0.2, 0.92), (0.42 + s * 0.25, 0.7, 0.92), 0.025, STEEL)
    m.push(0.42, 0, 1.042)
    for q in range(3):
        m.lathe(PAINT, [(0.07, 0), (0.07, 0.02)], n(14), (-0.18 + q * 0.18, 1.42, 0), LY, WHITE)
        rod(m, (-0.18 + q * 0.18, 1.42, 0.022), (-0.15 + q * 0.18, 1.46, 0.022), 0.004, (0.5, 0.02, 0.02), 4)
        m.lathe(GLOW, [(0.022, 0), (0.018, 0.02)], 8, (-0.18 + q * 0.18, 1.24, 0), LY, np.array(((0.1, 1.2, 0.2), (1.2, 0.7, 0.1), (1.2, 0.1, 0.05))[q]))
    quad(m, PAINT, -0.22, 0.22, 0.82, 1.08, 0.004, lin('#e8c02a'))
    mp.words(m, 'SEA WATER PUMP 3', 0, 0.95, 0.008, 0.38, 0.05, BLACK)
    m.pop()


def ml_roll(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, s, 0], [-s, c, 0], [0, 0, 1.0]])


def p_service_cart(m):
    """1.5 x 1.9 x 2.8: a small electric cart with crates of ice and buckets. Front to +z."""
    n = lambda k: mp.n_(m, k)
    c, dark = lin('#e4e8e8') * 0.9, BLACK * 3
    for x in (-0.62, 0.62):
        for z in (-0.86, 0.90):
            m.lathe(RUBBER, [(0.17, -0.09), (0.24, -0.08), (0.25, 0), (0.24, 0.08), (0.17, 0.09)], n(20), (x, 0.25, z), ml.ACROSS, BLACK * 1.6)
            m.lathe(METAL, [(0.15, -0.085), (0.12, 0.0), (0.15, 0.085)], n(14), (x, 0.25, z), ml.ACROSS, STEEL)
    m.box(DARK, 1.2, 0.14, 2.5, (0, 0.36, 0), tint=dark)
    v = [(-0.72, 0.42, 1.28), (0.72, 0.42, 1.28), (0.72, 0.72, 1.36), (-0.72, 0.72, 1.36), (-0.66, 0.98, 1.02), (0.66, 0.98, 1.02), (0.72, 0.42, 0.62), (-0.72, 0.42, 0.62), (0.72, 0.75, 0.72), (-0.72, 0.75, 0.72)]
    m.add('car_paint', v, [(0, 1, 2, 3), (3, 2, 5, 4), (1, 6, 8, 2), (2, 8, 5), (7, 0, 3, 9), (9, 3, 4), (4, 5, 8, 9)], tint=c)
    for x in (-0.5, 0.5):
        m.lathe(GLOW, [(0.07, 0), (0.05, 0.02)], n(12), (x, 0.60, 1.335), ml.LYING, np.array((1.0, 0.97, 0.85)) * 0.7)
    m.box(DARK, 1.36, 0.05, 0.85, (0, 0.44, 0.42), tint=dark)
    m.box(RUBBER, 1.24, 0.16, 0.48, (0, 0.74, 0.02), tint=lin('#26323a'), bevel=0.04)
    m.box(PAINT, 1.2, 0.26, 0.42, (0, 0.55, 0.02), tint=c * 0.8)
    m.box(RUBBER, 1.24, 0.46, 0.12, (0, 1.05, -0.24), tint=lin('#26323a'), bevel=0.04)
    m.tube(METAL, [(-0.3, 0.92, 0.98), (-0.3, 1.10, 0.62)], 0.02, 7, STEEL)
    m.tube(RUBBER, [(-0.3 + math.sin(a) * 0.17, 1.12 + math.cos(a) * 0.15, 0.60 + math.cos(a) * 0.07) for a in np.linspace(0, 2 * PI, n(18) + 1)], 0.014, n(6), BLACK * 2)
    m.box('car_paint', 1.46, 0.34, 1.12, (0, 0.62, -0.84), tint=c, bevel=0.03)
    m.box(DARK, 1.30, 0.02, 0.98, (0, 0.80, -0.84), tint=dark)
    for x in (-0.66, 0.66):
        for z, z2 in ((0.96, 0.62), (-0.34, -0.34), (-1.34, -1.34)):
            rod(m, (x, 0.78, z), (x, 1.84, z2), 0.022, STEEL * 0.8, n(8))
    m.box(PAINT, 1.5, 0.06, 2.16, (0, 1.86, -0.34), tint=lin('#2f8aa8') * 0.9, bevel=0.025)
    for q, (x, z) in enumerate(((-0.4, -0.62), (0.05, -0.62), (-0.38, -1.08))):
        m.lathe(PAINT, [(0.13, 0.81), (0.17, 1.12), (0.16, 1.12), (0.13, 0.86)], n(16), (x, 0, z), tint=lin(('#2f6fa8', '#e8a23a', '#efe6d2')[q]))
        m.tube(METAL, [(x - 0.165, 1.12, z), (x - 0.10, 1.27, z), (x + 0.10, 1.27, z), (x + 0.165, 1.12, z)], 0.006, 4, STEEL)
    m.box(PAINT, 0.5, 0.34, 0.62, (0.36, 0.98, -0.98), tint=WHITE, bevel=0.03)
    m.box(PAINT, 0.52, 0.05, 0.64, (0.36, 1.17, -0.98), tint=lin('#2f8aa8'), bevel=0.02)
    for s in (-1, 1):
        m.push(s * 0.732, 0, -0.84, s * PI / 2)
        mp.words(m, 'CREW ONLY', 0, 0.64, 0.004, 0.7, 0.10, lin('#2f6f94'))
        m.pop()


PROPS = {
    'rock_planter': ('solid', p_rock_planter), 'touch_pool': ('solid', p_touch_pool), 'concrete_block': ('solid', p_concrete_block), 'ticket_desk': ('solid', p_ticket_desk),
    'jelly_tube': ('breaks', p_jelly_tube), 'info_stand': ('breaks', p_info_stand), 'gift_shelf': ('breaks', p_gift_shelf), 'dive_rack': ('breaks', p_dive_rack), 'coral_cluster': ('breaks', p_coral_cluster),
    'hanging_ray': ('hangs', p_hanging_ray),
    'pump_unit': ('explodes', p_pump_unit), 'service_cart': ('explodes', p_service_cart),
}
EYES = {'landmark': [((-15.0, 1.7, 9.0), (2, 3.4, -3), 18), ((16, 1.7, 14.5), (16, 2.6, -4), 17), ((-18, 5.8, -13), (4, 3.6, 3), 20)], 'crossing-a': [((1.2, 1.75, 15), (0, 7.0, 0), 18), ((-4.6, 5.9, -11), (2, 8.6, 2), 18)]}
SHEET = dict(title='MANILA OCEAN PARK', under='Two times of day: calm water, and a storm on the bay.', times=dict(deep_blue='Lit tanks in dark halls', storm='The lamps fail, the tanks glow'),
             layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32)], views=dict(wide=((-46, -54, 34), (0, 6, 4), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), hall=((-14, -2, 1.8), (6, 1, 4.0), 22)), gain=dict(storm=-0.4), close_time='deep_blue', close=[
                 ('The great tank', (-14, -6, 1.7), (4, 2, 3.0), 26), ('Tank windows', (-12, 24, 1.7), (-24, 30, 2.4), 28), ('Polished floor', (-14, 36, 1.7), (-8, 20, 0.6), 30)])
ml.setup(globals(), 'ocean_park')
MOST_SETS = 9
PICTURES = dict(PICTURES)  # noqa: F821
block, stopper, prop = (globals()[k] for k in ('block', 'stopper', 'prop'))
_lights = globals()['lights']


def lights(data):
    out = _lights(data)
    if data['name'] == 'landmark':                                           # lamps in the water, not in the glass
        out = [l for l in out if not (-10 < l['x'] < 24 and abs(l['z']) < 12.5)][:8]
        out += [dict(x=x, y=6.6, z=z, color=[0.62, 0.90, 1.0], power=150, reach=17) for x, z in ((-3, 4), (7, -4), (16, 0))]
    return out


if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'ocean_park')
