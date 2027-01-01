"""What the four malls share: shop fronts with lit interiors behind glass, galleries, rails, escalators, skylights, props and cars.

The plan of a mall (stages/<mall>/blockout/modules.json) says where walls, galleries and beams stand. A small module per mall
(sabit_megamall.py, sabit_ali_mall.py, sabit_glorietta.py, sabit_mall_of_asia.py) holds its style and its own landmark.
The interiors and signs are one picture per mall, made by make_mall_shops.py. All names are invented.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import sabit_divisoria as sd  # noqa: E402
import sabit_intramuros as si  # noqa: E402
import sabit_kit as sk  # noqa: E402
import sabit_vehicles as sv  # noqa: E402
import sabit_wild as w  # noqa: E402
from sabit_wild import coarse, rnd  # noqa: E402

lin = si.lin
I3 = np.eye(3)
METAL, PAINT, CLOTH, DARK, RUBBER, GLOW, WATER, LEAF = 'metal', 'paint', 'cloth', 'dark', 'rubber', 'lit', 'water', 'leaf_cards'      # 'lit' shines in the colour of its corners
CHROME, GLASS, SHOPS = 'chrome', 'glass', 'mall_shops'
SETS = {'terrazzo': 3.0, 'barcode_panel': 6.0, 'ice_rink': 4.0, 'ceiling_grid': 2.4, 'terrazzo_brown': 3.0, 'tile_orange': 1.2, 'ramp_concrete': 4.0, 'wood_veneer': 2.4,
        'marble_inlay': 4.0, 'timber_slat': 2.0, 'green_wall': 2.0, 'plaster_sand': 3.0, 'bay_paver': 3.0, 'shop_glass': 4.0, 'globe_steel': 2.0, 'stucco_cream': 3.0, 'narra_wood': 2.0, LEAF: 1.0,
        'facade_panel': 6.0, 'porcelain': 3.2, 'vigan_brick': 2.0, 'city_asphalt': 4.0, 'granite_paver': 3.0, 'curtain_glass': 7.8, 'mural_paint': 8.0, 'promenade_lawn': 2.0,
        'aquarium_wall': 3.0, 'aquarium_floor': 4.0, 'rockwork': 4.0, 'coral_sand': 4.0}      # office floors are 3.9 m, the picture of the glass has 3
STEEL = np.array((0.42, 0.43, 0.44))
WHITE = np.array((0.78, 0.77, 0.74))
BLACK = np.array((0.015, 0.015, 0.016))
WARM, COOL = np.array((1.0, 0.94, 0.80)), np.array((0.95, 1.0, 1.0))
PW, PH, ROOM_W, ROOM_H = 2048, 4096, 1024, 432
LYING = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]])                          # turns a lathe's axis to look along +z
ACROSS = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]])                          # and along x


def turn(a):
    return si._turn_y(a)


# ------------------------------------------------------------------ materials
def material(name, place):
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name not in SETS and name not in (GLASS, SHOPS, GLOW) or name == LEAF:
        return w.material(name)
    if name in (GLASS, SHOPS, GLOW):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        t = m.node_tree
        b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
        tint = t.nodes.new('ShaderNodeVertexColor')
        tint.layer_name = 'Tint'
        if name == GLASS:
            t.links.new(tint.outputs[0], b.inputs['Base Color'])
            b.inputs['Roughness'].default_value, b.inputs['Alpha'].default_value = 0.03, 0.16
            return m
        if name == GLOW:
            t.links.new(tint.outputs[0], b.inputs['Emission Color'])
            b.inputs['Emission Strength'].default_value, b.inputs['Base Color'].default_value = 1.6, (0, 0, 0, 1)
            return m
        p = t.nodes.new('ShaderNodeTexImage')
        p.image = bpy.data.images.load(os.path.join(_HERE, '..', 'textures', f'{SHOPS}_{place}', f'{SHOPS}_{place}_basecolor.jpg'), check_existing=True)
        c = p.outputs['Color']
        b.inputs['Roughness'].default_value = 0.9
    else:
        m = sk.pbr(name, relief='bump', weather=0.0)
        m.name = name
        t = m.node_tree
        b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
        c = b.inputs['Base Color'].links[0].from_socket
        tint = t.nodes.new('ShaderNodeVertexColor')
        tint.layer_name = 'Tint'
    x = t.nodes.new('ShaderNodeMix')
    x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
    x.inputs[0].default_value = 1.0
    t.links.new(c, x.inputs[6])
    t.links.new(tint.outputs[0], x.inputs[7])
    if name == SHOPS:
        t.links.new(x.outputs[2], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value, b.inputs['Base Color'].default_value = 1.0, (0, 0, 0, 1)
    else:
        t.links.new(x.outputs[2], b.inputs['Base Color'])
    return m


# ------------------------------------------------------------------ small shapes
def quad(m, mat, x0, x1, y0, y1, z, tint=(1, 1, 1)):
    sd.quad(m, mat, x0, x1, y0, y1, z, tint) if mat not in SETS else m.add(mat, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)], tint=tint)


def flat(m, mat, x0, x1, z0, z1, y, tint=(1, 1, 1), up=True):
    m.add(mat, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [(0, 3, 2, 1) if up else (0, 1, 2, 3)], tint=tint)


def block3(m, mat, x0, x1, y0, y1, z0, z1, tint=(1, 1, 1), bevel=0.0, skip=()):
    m.box(mat, x1 - x0, y1 - y0, z1 - z0, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), tint=tint, bevel=bevel, skip=skip)


def picture(m, x0, x1, y0, y1, z, rect, tint=(1, 1, 1), crop=1.0, inset=4):
    """A piece of the shop picture, upright and looking along +z. crop: how much of its width shows."""
    X, Y, W, H = rect
    X, W = X + W * (1 - crop) / 2, W * crop
    u0, u1, v0, v1 = (X + inset) / PW, (X + W - inset) / PW, 1 - (Y + H - inset) / PH, 1 - (Y + inset) / PH
    m.add(SHOPS, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)], tint=tint, uv=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def rod(m, a, b, r, tint=STEEL, sides=8, mat=METAL):
    m.tube(mat, [a, b], r, max(3, sides - 3 * coarse(m)), tint)


def lampshade(m, x, y, z, r=0.09, power=1.0, c=WARM):
    """A round lamp let into a ceiling."""
    if coarse(m) < 2:
        m.lathe(GLOW, [(r, 0), (r * 0.9, 0.006)], (12, 6)[coarse(m)], (x, y - 0.006, z), np.diag([1, -1, -1.0]), c * power)
        if coarse(m) == 0:
            m.lathe(PAINT, [(r * 1.25, 0.0), (r * 1.2, 0.012), (r * 0.98, 0.012)], 12, (x, y, z), np.diag([1, -1, -1.0]), WHITE, caps=(False, False))


def poster(m, x, y, z, wide, tall, k, frame=BLACK):
    """A lit frame with one of the eight small posters."""
    picture(m, x - wide / 2, x + wide / 2, y - tall / 2, y + tall / 2, z + 0.07, ((k % 8) * 256, 7 * ROOM_H + 8 * 112, 256, 176), (0.85, 0.85, 0.85))
    t = 0.05
    if coarse(m) < 2:
        for a, b, c, d in ((-1, 1, 1, 1), (-1, 1, -1, -1)):
            block3(m, METAL, x - wide / 2 - t, x + wide / 2 + t, y + c * tall / 2 - (0 if c > 0 else t), y + c * tall / 2 + (t if c > 0 else 0), z, z + 0.09, frame, skip=('-z',))
        for s in (-1, 1):
            block3(m, METAL, x + s * wide / 2 - (0 if s > 0 else t), x + s * wide / 2 + (t if s > 0 else 0), y - tall / 2, y + tall / 2, z, z + 0.09, frame, skip=('-z', '-y', '+y'))


def dummy(m, x, z, yaw, seed, y=0.0, cloth=None):
    """A shop-window figure without a face."""
    F = [lin(c) for c in ('#ded6c8', '#22262c', '#8a3a30', '#3f5a7a', '#c0a070', '#6a7a5a', '#b88a90', '#4a4038')]
    a, b = cloth or (F[int(rnd(seed, 1) * 8)], F[int(rnd(seed, 2) * 8)])
    n = (12, 7, 5)[coarse(m)]
    skin, skirt = (0.70, 0.67, 0.62), rnd(seed, 3) < 0.5
    m.push(x, y, z, yaw)
    m.lathe(METAL, [(0.17, 0), (0.17, 0.015)], n, tint=STEEL)
    for s in (-1, 1):
        m.lathe(PAINT if skirt else CLOTH, [(0.03, 0.05), (0.042, 0.25), (0.05, 0.42), (0.07, 0.75), (0.08, 0.88)], n - 2, (s * 0.085, 0, 0), tint=skin if skirt else b, caps=(False, False))
        m.box(PAINT, 0.07, 0.06, 0.2, (s * 0.085, 0.04, 0.04), tint=b * 0.4, bevel=0.02)
    if skirt:
        m.lathe(CLOTH, [(0.26, 0.50), (0.20, 0.75), (0.135, 1.02)], n + 2, tint=b, squash=0.8, caps=(False, False))
    m.lathe(CLOTH, [(0.16, 0.84), (0.135, 1.02), (0.165, 1.25), (0.175, 1.36), (0.11, 1.43), (0.05, 1.46)], n + 2, tint=a, squash=0.62)
    m.lathe(PAINT, [(0.045, 1.44), (0.045, 1.52), (0.07, 1.56), (0.085, 1.65), (0.07, 1.75), (0, 1.79)], n, tint=skin, squash=1.15)
    for s in (-1, 1):
        e = 0.05 + 0.12 * rnd(seed, s)
        m.tube(CLOTH, [(s * 0.17, 1.36, 0), (s * 0.235, 1.22, -0.01), (s * 0.25, 1.08, 0)], 0.043, max(4, n - 4), a * 0.92)
        m.tube(PAINT, [(s * 0.25, 1.08, 0), (s * 0.255, 0.96, 0.02 + e * 0.5), (s * 0.24, 0.82, e)], 0.03, max(4, n - 5), skin)
    m.pop()


# ------------------------------------------------------------------ the shop front
def unit(P, m, x0, x1, y0, n, ground, S):
    """One shop: pilasters, a lit room behind glass, doors, a sign. The frame's z is 0 at the wall."""
    L, wide = coarse(m), x1 - x0
    top, sign0, sign1 = y0 + 3.18, y0 + 3.3, y0 + min(4.0, S['storey'] - 0.32)
    rooms, signs = list(P.WHERE['rooms'].items()), P.WHERE['signs']
    S['count'] += 1
    kind, rect = S.get('force') or rooms[(S['count'] * 5 + S['first']) % len(rooms)]        # every kind once before any comes again
    pier = min(0.42, wide * 0.07)
    a, b = x0 + pier, x1 - pier
    deep = 0.06 if kind == 'shut' else 1.15 if ground else 0.75             # a shutter is right at the front
    # pilasters, and the wall between the openings
    for u0, u1 in ((x0, a), (b, x1)):
        if L < 2:
            block3(m, S['pier'], u0, u1, y0, top + 0.12, -0.1, 0.14, S['pier_tint'], skip=('-z', '-y', '+y'))
        else:
            quad(m, S['pier'], u0, u1, y0, top + 0.12, 0.05, S['pier_tint'])
    quad(m, S['band'], x0, x1, top, y0 + S['storey'], 0.0, S['band_tint'])
    # the room: picture at the back, plain sides
    span = min(1.0, (b - a) / (7.0 * (top - y0) / 2.95))
    dim = 0.92 + 0.16 * rnd(n, 7.1)
    picture(m, a, b, y0 + 0.02, top, -deep, rect, (dim, dim, dim), span)
    side = S['room'] * (0.35 if kind in ('arcade', 'cinema') else 1.0)
    for u, f in ((a, (0, 1, 2, 3)), (b, (3, 2, 1, 0))):
        m.add(GLOW, [(u, y0, 0), (u, y0, -deep), (u, top, -deep), (u, top, 0)], [f], tint=side * 0.17)
    flat(m, GLOW, a, b, -deep, 0, y0 + 0.02, side * 0.12)
    flat(m, GLOW, a, b, -deep, 0, top, side * 0.22, up=False)
    if L == 0:
        for q in range(max(2, int((b - a) / 1.3))):
            lampshade(m, a + (q + 0.5) * (b - a) / max(2, int((b - a) / 1.3)), top - 0.01, -deep * 0.5, 0.07)
    # what stands in the window
    if ground and L < 2 and kind != 'shut':
        spots = [a + 0.55, a + 1.15, b - 1.15, b - 0.55] if b - a > 4.6 else [a + 0.5, b - 0.5]
        if kind in ('clothes', 'uniforms', 'sport', 'bags', 'fabrics'):
            block3(m, S['wood'], a + 0.05, a + 1.6, y0, y0 + 0.14, -0.95, -0.12, S['wood_tint'], skip=('-y', '-x'))
            block3(m, S['wood'], b - 1.6, b - 0.05, y0, y0 + 0.14, -0.95, -0.12, S['wood_tint'], skip=('-y', '+x'))
            for q, u in enumerate(spots):
                dummy(m, u, -0.5 - 0.1 * (q % 2), 0.5 * (rnd(n, q) - 0.5), n * 7 + q, y0 + 0.14)
        else:
            for q, u in enumerate(spots):
                h = 0.45 + 0.35 * rnd(n, q, 2)
                block3(m, S['wood'], u - 0.24, u + 0.24, y0, y0 + h, -0.78, -0.3, S['wood_tint'], skip=('-y',))
                c = lin(('#c8342c', '#24539a', '#e0a02c', '#2f8a5a', '#d8d0c0', '#8a5a34')[int(rnd(n, q, 3) * 6)])
                if q % 2:
                    m.lathe(PAINT, [(0.07, 0), (0.11, 0.08), (0.09, 0.2), (0.05, 0.27)], 12, (u, y0 + h, -0.54), tint=c)
                else:
                    m.box(PAINT, 0.3, 0.2, 0.16, (u, y0 + h + 0.1, -0.54), turn(0.4 * rnd(n, q)), c, bevel=0.02)
    # glass, bars, doors
    if kind != 'shut':
        quad(m, GLASS, a, b, y0 + 0.1, top, 0.0, (0.75, 0.86, 0.86))
        for h in (1.02, 1.42):                                               # the stripes that keep people from walking into it
            quad(m, PAINT, a, b, y0 + h, y0 + h + 0.05, 0.006, WHITE * 0.9)
        if L == 2:
            k = max(2, round((b - a) / 1.9))
            for i in range(k + 1):
                u = a + 0.04 + (b - a - 0.08) * i / k
                quad(m, METAL, u - 0.04, u + 0.04, y0, top, 0.03, S['bar'])
            quad(m, METAL, a, b, y0, y0 + 0.12, 0.03, S['bar'])
        if L < 2:
            c = S['bar']
            block3(m, METAL, a, b, y0, y0 + 0.1, -0.03, 0.05, c, skip=('-z', '-y', '-x', '+x'))
            block3(m, METAL, a, b, top - 0.06, top + 0.02, -0.03, 0.05, c, skip=('-z', '-x', '+x'))
            door = (a + b) / 2 if b - a > 3 else None
            cuts = [a, b] if door is None else [a, door - 0.95, door + 0.95, b]
            for q in range(len(cuts) - 1):
                k = max(1, round((cuts[q + 1] - cuts[q]) / 1.9)) if q != 1 or door is None else 2
                for i in range(k + 1):
                    u = cuts[q] + (cuts[q + 1] - cuts[q]) * i / k
                    block3(m, METAL, u - 0.035, u + 0.035, y0 + 0.1, top - 0.06, -0.02, 0.055, c, skip=('-z', '-y', '+y'))
            if door is not None:
                block3(m, METAL, door - 0.95, door + 0.95, y0 + 2.2, y0 + 2.26, -0.02, 0.05, c, skip=('-z', '-x', '+x'))
                if L == 0:
                    for s in (-1, 1):
                        m.tube(METAL, [(door + s * 0.09, y0 + 0.9, 0.05), (door + s * 0.09, y0 + 0.92, 0.10), (door + s * 0.09, y0 + 1.33, 0.10), (door + s * 0.09, y0 + 1.35, 0.05)], 0.014, 5, STEEL * 1.4)
                    if n % 3 == 0:
                        poster(m, a + 0.62, y0 + 1.3, -0.07, 0.8, 0.55, n % 6 + 2)
    if S.get('round') and L < 2:                                             # rounded upper corners, as they built them then
        r = 0.5
        for s, u in ((1, a), (-1, b)):
            A = np.linspace(0, math.pi / 2, 6 if L == 0 else 3)
            v = [(u, top, 0.02)] + [(u + s * (r - r * math.sin(t)), top - r + r * math.cos(t), 0.02) for t in A]
            f = [(0, i, i + 1) if s > 0 else (0, i + 1, i) for i in range(1, len(v) - 1)]
            m.add(S['band'], v, f, tint=S['band_tint'])
    # the sign
    sw = min(b - a, (sign1 - sign0) * 9.14)
    c = (a + b) / 2
    z = 0.17
    if L < 2:
        block3(m, S['sign_mat'], c - sw / 2 - 0.04, c + sw / 2 + 0.04, sign0 - 0.04, sign1 + 0.04, 0, z - 0.012, S['sign_tint'], skip=('-z',))
    k = min(1.0, sw / ((sign1 - sign0) * 9.14))
    # narrow shops squeeze the letters a little rather than lose any
    X, Y, W, H = signs[kind]
    picture(m, c - sw / 2, c + sw / 2, sign0, sign1, z, (X, Y, W, H), (0.95,) * 3)
    return kind


def front(P, m, b, face, S, seed, glasses):
    """All floors of one wall that has shops in it."""
    wide = face.w
    k = max(1, round(wide / 7.4))
    m.push(*face.world(0, 0, 0), face.yaw)
    top = b['y'] + b['h'] / 2
    floors = 1 if S.get('low') and S['low'](b, face) else max(1, round((min(top, S['storey'] * S['floors'])) / S['storey']))      # low: something of its own stands over the shops
    for f in range(floors):
        for q in range(k):
            S.get('unit', unit)(P, m, -wide / 2 + wide * q / k, -wide / 2 + wide * (q + 1) / k, f * S['storey'], seed * 3 + f * 4 + q * 2 + f, f == 0, S)
    y = floors * S['storey']
    if top - y > 0.3:                                                        # up to the roof: a plain band with a hidden lamp
        quad(m, S['band'], -wide / 2, wide / 2, y, top, 0.0, S['band_tint'])
        if coarse(m) < 2:
            block3(m, PAINT, -wide / 2, wide / 2, y + 0.02, y + 0.14, 0, 0.22, WHITE, skip=('-z', '-x', '+x'))
            quad(m, GLOW, -wide / 2, wide / 2, y + 0.15, y + 0.19, 0.03, S['lamp'] * 0.8)
        if coarse(m) == 0:
            for u in np.arange(-wide / 2 + 1.4, wide / 2 - 1, 2.8):           # air grilles
                block3(m, METAL, u - 0.55, u + 0.55, y + 0.85, y + 1.25, 0, 0.03, WHITE * 0.7, skip=('-z',))
                for h in (0.93, 1.02, 1.11):
                    quad(m, DARK, u - 0.5, u + 0.5, y + h, y + h + 0.05, 0.032, BLACK)
    m.pop()


def flank(P, m, b, face, S, seed):
    """A wall without shops: the end of a row, a partition, a column."""
    wide, y0, y1 = face.w, b['y'] - b['h'] / 2, b['y'] + b['h'] / 2
    if S.get('flank') and wide > 3 and y1 > 3:
        m.push(*face.world(0, 0, 0), face.yaw)
        S['flank'](m, wide, y0, y1, S, seed, face)
        m.pop()
        return
    m.push(*face.world(0, 0, 0), face.yaw)
    L = coarse(m)
    side, tint = S['side'], S['side_tint']
    quad(m, side, -wide / 2, wide / 2, y0, y1, 0.0, tint)
    if wide > 1.6 and L < 2 and y1 > 3:
        block3(m, S['skirt'], -wide / 2, wide / 2, y0, y0 + 0.16, 0, 0.03, S['skirt_tint'], skip=('-z', '-y', '-x', '+x'))
        for f in range(1, S['floors'] + 1):                                  # lines that carry the floors round the corner
            if f * S['storey'] < y1 - 0.2:
                block3(m, PAINT, -wide / 2, wide / 2, f * S['storey'] - 0.3, f * S['storey'], 0, 0.05, S['edge'], skip=('-z', '-x', '+x'))
        if S.get('green') and wide > 3.4:
            for f in range(S['floors']):
                h0, h1 = f * S['storey'] + 0.35, (f + 1) * S['storey'] - 0.55
                block3(m, 'green_wall', -wide / 2 + 0.7, wide / 2 - 0.7, h0, h1, 0, 0.12, (0.85, 0.85, 0.85), skip=('-z',))
                for s in (-1, 1):
                    block3(m, METAL, s * (wide / 2 - 0.68) - 0.04, s * (wide / 2 - 0.68) + 0.04, h0 - 0.05, h1 + 0.05, 0, 0.15, S['bar'], skip=('-z',))
        elif wide > 3:
            k = max(1, int(wide / 3.4))
            for f in range(S['floors']):
                y = f * S['storey'] + 1.95
                if y + 1 > y1 or S.get('sparse') and f:
                    break
                for q in range(k):
                    u = (q + 0.5) * wide / k - wide / 2
                    if S.get('sparse') and q % 2 != int(seed) % 2:
                        continue
                    if face.clear(u - 1.1, u + 1.1, y - 0.8, y + 0.8):
                        poster(m, u, y, 0.0, 2.0, 1.375, int(seed + q + f * 3) % 5 + 3 if S.get('sparse') else int(seed + q + f * 3) % 6 + 2)
    m.pop()


def bare(m, b, face, S):
    """A wall on the border of a block: plain, nothing that sticks out far."""
    y0, y1, w = b['y'] - b['h'] / 2, b['y'] + b['h'] / 2, face.w
    m.push(*face.world(0, 0, 0), face.yaw)
    quad(m, S['side'], -w / 2, w / 2, y0, y1, 0.0, S['side_tint'])
    if coarse(m) < 2 and y1 > 3:
        quad(m, S['skirt'], -w / 2, w / 2, y0, y0 + 0.16, 0.006, S['skirt_tint'])
        for f in range(1, S['floors'] + 1):
            if f * S['storey'] < y1 - 0.2:
                quad(m, PAINT, -w / 2, w / 2, f * S['storey'] - 0.3, f * S['storey'], 0.006, S['edge'])
    m.pop()


def walls(P, m, items, limit, S, seed):
    W = [i for i in items if i['material'] == S['wall'] and i['shape'] == 'box' and not abs(i['rx']) > 0.01]
    G = [i for i in items if i['material'] == S.get('glass', 'shop_glass')]
    plain = {k: S[k] for k in S}
    for n, b in enumerate(W):
        y1 = b['y'] + b['h'] / 2
        if 'paint' in S:                                                     # every building its own colours
            S.update({k: v for k, v in plain.items() if k != 'count'})
            S.update(S['paint'](b, seed + n))
        if b['h'] < 0.6:                                                     # a floor between columns
            slab(P, m, b, S, W)
            continue
        for k in range(4):
            face = sd.Face(b, k, limit, W)
            nx, nz = face.n
            hit = [g for g in G if abs(g['x'] - face.at[0]) * abs(nx) + abs(g['z'] - face.at[2]) * abs(nz) < 0.12 and abs((g['x'] - b['x']) * nz + (g['z'] - b['z']) * nx) < 0.3 and (g['w'] < 0.1) == bool(nx)]
            ys = (b['y'], min(y1 - 0.3, 1.0), y1 - 0.6)
            if not any(face.open(x, y) for x in np.linspace(-face.w / 2 + 0.1, face.w / 2 - 0.1, 7) for y in ys):
                if abs(face.at[0]) * abs(nx) > limit[0] - 0.3 or abs(face.at[2]) * abs(nz) > limit[1] - 0.3:
                    bare(m, b, face, S)                                      # the next block may be open there: it stops you, so it shows
                continue
            if hit:
                front(P, m, b, face, S, seed + n * 3 + k, hit)
            else:
                flank(P, m, b, face, S, seed + n + k)
        if y1 < S['lid'] - 0.5 or not S['roofed']:                            # seen from above
            x0, x1, z0, z1 = b['x'] - b['w'] / 2, b['x'] + b['w'] / 2, b['z'] - b['d'] / 2, b['z'] + b['d'] / 2
            flat(m, S['top'], x0, x1, z0, z1, y1, S['top_tint'])
            if y1 > 6 and coarse(m) < 2:
                rooftop(m, x0, x1, z0, z1, y1, seed + n, W, S)
    if 'paint' in S:
        S.update({k: v for k, v in plain.items() if k != 'count'})
    return W


def rooftop(m, x0, x1, z0, z1, y, seed, W, S):
    """What stands on a flat roof: a low wall round it, coolers, pipes."""
    b = dict(x=(x0 + x1) / 2, z=(z0 + z1) / 2, y=y - 1, w=x1 - x0, d=z1 - z0, h=2)
    for k in range(4):
        f = sd.Face(b, k, (999, 999), [q for q in W if q['y'] + q['h'] / 2 > y - 1])
        if f.open(0, y - 0.6):
            m.push(*f.world(0, 0, 0), f.yaw)
            block3(m, S['band'], -f.w / 2, f.w / 2, y, y + 0.34, -0.2, 0, S['band_tint'], skip=('-y',))
            m.pop()
    if x1 - x0 > 5 and z1 - z0 > 5 and coarse(m) == 0:
        for q in range(2):
            x, z = b['x'] + (rnd(seed, q) - 0.5) * (b['w'] - 3.4), b['z'] + (rnd(seed, q, 1) - 0.5) * (b['d'] - 3.4)
            m.box(PAINT, 1.4, 0.9, 1.0, (x, y + 0.6, z), tint=WHITE * 0.8, bevel=0.03)
            m.lathe(DARK, [(0.36, 0), (0.36, 0.02)], 14, (x - 0.28, y + 1.05, z), tint=BLACK)
            for s in (-1, 1):
                m.box(METAL, 0.08, 0.16, 1.0, (x + s * 0.6, y + 0.08, z), tint=STEEL * 0.6)


# ------------------------------------------------------------------ floors, rails, roof
def slab(P, m, i, S, W):
    """A gallery or a bridge: polished on top, a pale edge with a line of light, lamps below."""
    x0, x1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
    y0, y1, L = i['y'] - i['h'] / 2, i['y'] + i['h'] / 2, coarse(m)
    flat(m, S['ground'], x0, x1, z0, z1, y1, S['ground_tint'])
    flat(m, S['ceil'], x0, x1, z0, z1, y0, S['ceil_tint'], up=False)
    others = [q for q in P._slabs if q is not i and abs(q['y'] - i['y']) < 0.1] + W
    for k in range(4):
        f = sd.Face(i, k, P._limit, others)
        c = [u for u in np.linspace(-f.w / 2 + 0.05, f.w / 2 - 0.05, 9) if f.open(u, i['y'], 0.06)]
        if not c and (abs(f.at[0]) * abs(f.n[0]) > P._limit[0] - 0.3 or abs(f.at[2]) * abs(f.n[1]) > P._limit[1] - 0.3):
            m.push(*f.world(0, 0, 0), f.yaw)                                 # its end on the border, for where the next block has none
            quad(m, PAINT, -f.w / 2, f.w / 2, y0, y1, 0.0, S['edge'])
            m.pop()
        if not c:
            continue
        step = (f.w - 0.1) / 8
        a, b = max(-f.w / 2, min(c) - step / 2), min(f.w / 2, max(c) + step / 2)
        m.push(*f.world(0, 0, 0), f.yaw)
        if L < 2:
            block3(m, PAINT, a, b, y0 - 0.06, y1 + 0.03, 0, 0.06, S['edge'], skip=('-z', '-x', '+x'))
            quad(m, METAL, a, b, y0 + 0.05, y0 + 0.08, 0.063, S['bar'])
            quad(m, GLOW, a, b, y0 - 0.02, y0 + 0.012, 0.063, S['lamp'] * 0.55)
        else:
            quad(m, PAINT, a, b, y0, y1, 0.02, S['edge'])
        m.pop()
    if L < 2:
        nx, nz = max(1, round(i['w'] / 2.4)), max(1, round(i['d'] / 2.4))
        for a in range(nx):
            for b in range(nz):
                x, z = x0 + (a + 0.5) * i['w'] / nx, z0 + (b + 0.5) * i['d'] / nz
                lampshade(m, x, y0, z, S['lamp_r'], 0.9, S['lamp'])


def rail(m, i, S):
    """A glass rail with a round handrail, or bars under a wooden one."""
    long_x = i['w'] > i['d']
    n, y0, y1, L = max(i['w'], i['d']), i['y'] - i['h'] / 2, i['y'] + i['h'] / 2, coarse(m)
    m.push(i['x'], 0, i['z'], 0 if long_x else math.pi / 2)
    if S['rail'] == 'glass':
        for s in (1, -1):
            v = [(-n / 2, y0 + 0.06, 0.0), (n / 2, y0 + 0.06, 0.0), (n / 2, y1 - 0.08, 0.0), (-n / 2, y1 - 0.08, 0.0)]
            if s > 0:
                m.add(GLASS, v, [(0, 1, 2, 3)], tint=(0.62, 0.82, 0.80))
        if L < 2:
            block3(m, METAL, -n / 2, n / 2, y0, y0 + 0.07, -0.035, 0.035, S['bar'], skip=('-y',))
            m.tube(METAL, [(-n / 2, y1, 0), (n / 2, y1, 0)], 0.03, (8, 5)[L], STEEL * 1.3)
            k = max(1, round(n / 1.5))
            for q in range(k + 1):
                u = -n / 2 + 0.03 + (n - 0.06) * q / k
                block3(m, METAL, u - 0.02, u + 0.02, y0, y1, -0.014, 0.014, S['bar'], skip=('-y', '+y'))
            if 'fins' in S and y0 > 1:                                         # upright blades in front, no two gaps alike
                u, q = -n / 2 + 0.25, 0
                while u < n / 2 - 0.2:
                    r_ = rnd(q, i['x'], i['z'])
                    h = 0.10 + 0.16 * (r_ > 0.55)
                    block3(m, PAINT, u, min(n / 2, u + h), y0 - 0.5, y1 + 0.03, -0.15, 0.15, S['fins'], skip=())
                    u, q = u + h + (0.55, 0.85, 1.25)[int(r_ * 29) % 3], q + 1
        else:
            m.box(METAL, n, 0.05, 0.05, (0, y1, 0), tint=STEEL)
    else:
        m.box('narra_wood', n, 0.07, 0.11, (0, y1, 0), tint=(1.5, 1.2, 1.0), bevel=0.02 if L == 0 else 0)
        if L < 2:
            m.box(METAL, n, 0.04, 0.03, (0, y0 + 0.12, 0), tint=BLACK * 2.2, skip=('-x', '+x'))
            k = max(1, round(n / (0.16 if L == 0 else 0.4)))
            for q in range(k + 1):
                u = -n / 2 + 0.02 + (n - 0.04) * q / k
                big = q % 9 == 0
                m.box(METAL, 0.045 if big else 0.016, y1 - y0 - 0.03, 0.045 if big else 0.016, (u, (y0 + y1) / 2 - 0.02, 0), tint=BLACK * 2.2, skip=('-y', '+y'))
        else:
            quad(m, METAL, -n / 2, n / 2, y0 + 0.1, y0 + 0.5, 0, BLACK * 2)
    m.pop()


def spans(W, z, half, y, step=0.5):
    """Where along x a line at this z runs free of the shops."""
    out, start = [], None
    X = np.arange(-half, half + 0.01, step)
    for x in X:
        free = not sd._inside(W, (float(np.clip(x, -half + 0.01, half - 0.01)), y, z))
        if free and start is None:
            start = x
        if start is not None and (not free or x == X[-1]):
            if x - start > 1.0:
                out.append((max(-half, start - (step if start > -half else 0)), min(half, x)))
            start = None
    return out


def skylight(P, m, W, half, S):
    """Trusses, glazing bars and glass over the halls."""
    y, L = S['lid'], coarse(m)
    flat(m, GLASS, -half[0], half[0], -half[1], half[1], y, S['sky_tint'], up=False)
    zs = [z for z in (-12, -4, 4, 12) if abs(z) < half[1]] or [0.0]
    for z in zs:
        for a, b in spans(W, z, half[0], y - 0.4):
            m.box(PAINT, b - a, 0.14, 0.16, ((a + b) / 2, y - 0.08, z), tint=S['frame'], skip=('-x', '+x'))
            if L < 2:
                n = max(2, round((b - a) / 1.6))
                m.tube(PAINT, [(a, y - 0.95, z), (b, y - 0.95, z)], 0.055, (7, 4)[L], S['frame'])
                P_ = [(a + (b - a) * q / (2 * n), y - (0.95 if q % 2 == 0 else 0.12), z) for q in range(2 * n + 1)]
                for q in range(2 * n):
                    m.tube(PAINT, [P_[q], P_[q + 1]], 0.028, (5, 3)[L], S['frame'])
            else:
                m.box(PAINT, b - a, 0.1, 0.1, ((a + b) / 2, y - 0.95, z), tint=S['frame'], skip=('-x', '+x'))
    if L < 2:
        for z in np.arange(-half[1] + 2, half[1], 2.0 if L == 0 else 4.0):
            if min(abs(z - q) for q in zs) > 0.5:
                for a, b in spans(W, z, half[0], y - 0.4):
                    m.box(PAINT, b - a, 0.09, 0.07, ((a + b) / 2, y - 0.06, z), tint=S['frame'], skip=('-x', '+x', '+y'))
        T = [dict(q, x=q['z'], z=q['x'], w=q['d'], d=q['w']) for q in W]      # the same, the other way
        for x in np.arange(-half[0] + 1, half[0], 2.0 if L == 0 else 4.0):
            for a, b in spans(T, x, half[1], y - 0.4):
                m.box(PAINT, 0.06, 0.09, b - a, (x, y - 0.06, (a + b) / 2), tint=S['frame'], skip=('-z', '+z', '+y'))


def coffers(P, m, W, half, S):
    """The low seventies answer: square coffers with round lamps, and a strip of glass down the middle."""
    y, L, c = S['lid'], coarse(m), 4.0
    for x in np.arange(-half[0] + c / 2, half[0], c):
        for z in np.arange(-half[1] + c / 2, half[1], c):
            hz = min(c, 2 * half[1])
            z = 0.0 if half[1] < c / 2 else z
            if sd._inside(W, (x, y - 0.4, z)) and all(sd._inside(W, (x + a * 1.9, y - 0.4, z + b * 1.9)) for a in (-1, 1) for b in (-1, 1)):
                continue
            lit = (round((x + half[0]) / c) + round((z + half[1]) / c)) % 2 == 0
            glass = min(abs(x), abs(z)) < 2.1 and lit
            if glass:
                flat(m, GLASS, x - 1.8, x + 1.8, z - hz * 0.45, z + hz * 0.45, y - 0.02, S['sky_tint'], up=False)
                if L < 2:
                    for q in (-0.6, 0.6):
                        m.box(METAL, 0.05, 0.08, hz * 0.9, (x + q, y - 0.05, z), tint=S['bar'], skip=('-z', '+z', '+y'))
                        m.box(METAL, 3.6, 0.08, 0.05, (x, y - 0.05, z + q), tint=S['bar'], skip=('-x', '+x', '+y'))
            else:
                flat(m, S['ceil'], x - 1.8, x + 1.8, z - hz * 0.45, z + hz * 0.45, y - 0.12, S['ceil_tint'], up=False)
                if L < 2:
                    m.lathe(GLOW, [(0.42, 0), (0.40, 0.09), (0.25, 0.15), (0, 0.17)], (18, 8)[L], (x, y - 0.13, z), np.diag([1, -1, -1.0]), S['lamp'] * 0.75, caps=(False, False))
                    m.lathe(PAINT, [(0.5, 0), (0.5, 0.06), (0.42, 0.06)], (18, 8)[L], (x, y - 0.12, z), np.diag([1, -1, -1.0]), lin('#b8733a'), caps=(False, False))
            for a in (-1, 1):                                                # the ribs between them
                m.box(S['rib'], 0.2, 0.55, hz, (x + a * (c / 2 - 0.1), y - 0.275, z), tint=S['rib_tint'], skip=('-z', '+z', '+y'))
                m.box(S['rib'], c - 0.4, 0.55, 0.2, (x, y - 0.275, z + a * (hz / 2 - 0.1)), tint=S['rib_tint'], skip=('-x', '+x', '+y'))


def escalator(m, i, S):
    """A running stair that has stopped: grooved steps, steel skirts, glass sides, black handrails."""
    L = coarse(m)
    run, rise = i['d'] * math.cos(i['rx']), i['d'] * math.sin(abs(i['rx']))
    y0 = i['y'] - rise / 2 + i['h'] / 2 * 1.0
    m.push(i['x'], 0, i['z'], i['yaw'] if i['rx'] < 0 else i['yaw'] + math.pi)
    # the frame looks up the stairs along +z
    z0, z1 = -run / 2, run / 2
    y = lambda z: y0 + (z - z0) / run * rise
    n = round(run / 0.42) if L == 0 else round(run / 0.84) if L == 1 else 0
    for q in range(n):
        a, b = z0 + run * q / n, z0 + run * (q + 1) / n
        top = y((a + b) / 2) + 0.05
        block3(m, METAL, -0.5, 0.5, top - rise / n - 0.02, top, a, b + 0.02, (0.16, 0.16, 0.17), skip=('-y', '+z', '-x', '+x'))
        if L == 0:
            quad(m, PAINT, 0.5, -0.5, top - 0.035, top, a - 0.003, (0.75, 0.52, 0.05))
            for g in np.arange(-0.46, 0.47, 0.092):
                block3(m, DARK, g - 0.012, g + 0.012, top, top + 0.004, a + 0.03, b, BLACK, skip=('-y', '-x', '+x', '-z', '+z'))
    if not n:
        m.add(METAL, [(-0.5, y(z0), z0), (0.5, y(z0), z0), (0.5, y(z1), z1), (-0.5, y(z1), z1)], [(0, 3, 2, 1)], tint=(0.2, 0.2, 0.2))
    for s in (-1, 1):
        for x0, x1, mat, lo, hi, c in ((s * 0.5, s * 0.72, METAL, -0.45, 0.22, STEEL),):
            x0, x1 = min(x0, x1), max(x0, x1)
            v = [(x, y(z) + h, z) for z in (z0, z1) for h in (lo, hi) for x in (x0, x1)]
            m.add(mat, v, [(0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5), (0, 2, 3, 1), (4, 5, 7, 6)], tint=c)
        x = s * 0.64
        g = [(x, y(z) + h, z) for z, h in ((z0, 0.2), (z1, 0.2), (z1, 0.95), (z0, 0.95))]
        m.add(GLASS, g, [(0, 1, 2, 3)], tint=(0.62, 0.82, 0.80))
        if L < 2:
            hand = [(x, y(z0) + 0.25, z0 - 0.45), (x, y(z0) + 0.55, z0 - 0.62), (x, y(z0) + 0.88, z0 - 0.5), (x, y(z0) + 0.97, z0 - 0.15), (x, y(z0) + 1.0, z0), (x, y(z1) + 1.0, z1), (x, y(z1) + 1.0, z1 + 0.25), (x, y(z1) + 0.85, z1 + 0.5), (x, y(z1) + 0.5, z1 + 0.55)]
            m.tube(RUBBER, hand, 0.04, (7, 4)[L], BLACK * 1.4)
    m.add(METAL, [(-0.72, y(z0) - 0.45, z0), (0.72, y(z0) - 0.45, z0), (0.72, y(z1) - 0.45, z1), (-0.72, y(z1) - 0.45, z1)], [(0, 1, 2, 3)], tint=S['edge'] * 0.8)
    if L < 2:
        block3(m, METAL, -0.7, 0.7, 0.0, 0.03, z0 - 1.0, z0 + 0.15, (0.3, 0.3, 0.31), skip=('-y',))
    m.pop()


def floor(m, i, S):
    """The hall floor in 4 m fields, a little different in tone, so the eye finds no repeat."""
    x0, x1, z0, z1, y = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2, i['y'] + i['h'] / 2
    step = (4.0, 8.0, 16.0)[coarse(m)]
    nx, nz = max(1, round((x1 - x0) / step)), max(1, round((z1 - z0) / step))
    X, Z = np.linspace(x0, x1, nx + 1), np.linspace(z0, z1, nz + 1)
    v = [(x, y, z) for z in Z for x in X]
    c = [S['ground_tint'] * (0.90 + 0.10 * math.sin(x * 0.61 + 2 * math.sin(z * 0.37)) * (abs(x) < x1 - 0.1) * (abs(z) < z1 - 0.1)) for z in Z for x in X]
    f = [(j * (nx + 1) + q, (j + 1) * (nx + 1) + q, (j + 1) * (nx + 1) + q + 1, j * (nx + 1) + q + 1) for j in range(nz) for q in range(nx)]
    m.add(S['ground'], v, f, tint=np.array(c), normal=(0, 1, 0))


def planter(m, x, z, r, h, S, plan):
    """A round bed with a bench round it, broad leaves in it."""
    L = coarse(m)
    n = (36, 18, 10)[L]
    m.lathe(S['pier'], [(r * 0.86, 0), (r * 0.86, h - 0.12)], n, (x, 0, z), tint=S['pier_tint'], caps=(False, False))
    m.lathe(S['wood'], [(r * 0.8, h - 0.12), (r, h - 0.12), (r, h - 0.03), (r - 0.02, h), (r * 0.8, h)], n, (x, 0, z), tint=S['wood_tint'], caps=(False, False))
    m.lathe(PAINT, [(r * 0.8, h - 0.08), (0, h - 0.04)], n, (x, 0, z), tint=(0.045, 0.033, 0.022), caps=(False, False))
    for q in range((26, 12, 5)[L]):
        a, d = q * 2.4, r * 0.7 * math.sqrt(rnd(q, 5.3))
        if d > 0.35:
            fern(m, x + math.sin(a) * d, h - 0.05, z + math.cos(a) * d, 0.55 + 0.3 * rnd(q, 1), q)


def fern(m, x, y, z, k, seed, tint=(1, 1, 1)):
    """Long arching leaves from one root."""
    n, s = (12, 7, 4)[coarse(m)], (5, 3, 3)[coarse(m)]
    g = lin(('#3f7a34', '#5a8f3a', '#2f6a3c')[int(rnd(seed, 9) * 3)]) * np.asarray(tint)
    for i in range(n):
        a, t, l = i * 2.4 + seed, 0.45 + 0.55 * rnd(seed, i), (0.7 + 0.5 * rnd(seed, i, 1)) * k
        T = np.linspace(0, 1, s)
        P = np.array([x, y, z]) + np.stack([math.sin(a) * t * l * T, l * 1.25 * T - t * l * 0.95 * T * T, math.cos(a) * t * l * T], 1)
        side = np.array([math.cos(a), 0.0, -math.sin(a)]) * 0.06 * k
        wd = np.sin(np.pi * np.clip(T * 0.9 + 0.08, 0, 1)) ** 0.7
        # Folded along the middle, so each half takes the light its own way.
        dip = np.array([0, -0.45 * 0.06 * k, 0])
        v = [p - side * q for p, q in zip(P, wd)] + [p + dip * q for p, q in zip(P, wd)] + [p + side * q for p, q in zip(P, wd)]
        f = [(r + j, r + j + 1, r + j + s + 1, r + j + s) for r in (0, s) for j in range(s - 1)]
        c = np.array([g * (0.40 + 0.70 * q) * w for w in (1.0, 0.62, 1.0) for q in T]) * (0.65 + 0.6 * rnd(seed, i, 2))
        c = c * (1 - 0.55 * (rnd(seed, i, 4) > 0.86)) + np.array((0.16, 0.11, 0.03)) * 0.55 * (rnd(seed, i, 4) > 0.86)      # one in seven has dried
        m.add(CLOTH, v, f, tint=c)


def column(m, x, z, r, y0, y1, S):
    n = (20, 12, 7)[coarse(m)]
    m.lathe(S['pier'], [(r, y0), (r, y1)], n, (x, 0, z), tint=S['pier_tint'], caps=(False, False))
    if coarse(m) < 2:
        m.lathe(METAL, [(r + 0.04, y0), (r + 0.04, y0 + 0.18), (r, y0 + 0.2)], n, (x, 0, z), tint=S['bar'], caps=(False, False))


def sign_ring(P, m, items, S):
    """The signs that hang round the mast of the court."""
    for q, i in enumerate(items):
        m.push(i['x'], 0, i['z'], i['yaw'])
        y0, y1 = i['y'] - i['h'] / 2, i['y'] + i['h'] / 2
        hw = i['w'] / 2
        block3(m, METAL, -hw, hw, y0, y1, -0.12, 0.12, S['bar'], skip=())
        for s in (0, 1):
            m.push(0, 0, 0, s * math.pi)
            picture(m, -hw + 0.03, hw - 0.03, y0 + 0.03, y1 - 0.03, 0.125, ((2 + (q + s) % 6) * 256, 7 * ROOM_H + 8 * 112, 256, 176), (0.95,) * 3)
            m.pop()
        m.pop()
    if items and coarse(m) < 2:
        y = items[0]['y'] + 0.5
        for q in range(6):
            a = q * math.pi / 3
            rod(m, (0, y + 0.5, 0), (math.sin(a) * 2.2, y - 0.02, math.cos(a) * 2.2), 0.02, S['bar'])


def lights(P, data):
    """A few lamps under the galleries and in the hall, well apart: a game can afford about this many."""
    S = P.STYLE
    if data['role'] == 'edge':
        return []
    W = [i for i in data['items'] if i['material'] == S['wall'] and i['h'] > 0.6]
    out = []
    for i in data['items']:
        if i['material'] == 'gallery' and i['y'] < S['storey'] + 0.2:
            out.append((i['x'], i['y'] - 0.6, i['z']))
    pick = []
    while out and len(pick) < 4 * max(1, data.get('cells', 1)):
        q = max(out, key=lambda o: min([math.dist(o, p) for p in pick] or [50 - abs(o[0]) - abs(o[2])]))
        if pick and min(math.dist(q, p) for p in pick) < 6:
            break
        pick.append(q)
    c = [float(v) for v in S['light']]
    far = [dict(x=x, y=y, z=z, color=c, power=42, reach=13) for x, y, z in pick]
    hall = [(0, 0)] if data.get('cells', 1) == 1 else [(-12, 0), (2, 0), (16, 0)]
    return far + [dict(x=x, y=S['storey'] * 1.5, z=z, color=c, power=110, reach=20) for x, z in hall if not sd._inside(W, (x, S['storey'] * 1.5, z))]


# ------------------------------------------------------------------ a whole block
def block(P, data, name=None, props=True, floor_=True, far=False, detail=True, lean=False):
    S = P.STYLE
    name = name or data.get('name', 'Block')
    plan = data.get('name', name)
    m = getattr(P, P.MODEL)()
    half = (data['size'][0] / 2, data['size'][1] / 2)
    m.reach = half
    items = [i for i in data['items'] if i['w'] < 80]
    seed = sum(map(ord, plan))
    S['first'], S['count'] = seed % 14, 0
    P._limit = half
    P._slabs = [i for i in items if i['material'] == 'gallery'] + [i for i in items if i['material'] == S['wall'] and i['h'] < 0.6]
    done = P.own(m, data, items, plan) or set()                              # what this mall builds in its own way
    rest = [i for i in items if id(i) not in done]
    of = lambda mat: [i for i in rest if i['material'] == mat]
    for i in of(S['ground']):
        floor(m, i, S)
    W = walls(P, m, rest, half, S, seed)
    for i in of('gallery'):
        slab(P, m, i, S, W)
    for i in of('rail_glass'):
        if abs(i['rx']) < 0.01:
            rail(m, i, S)
    if S['roofed'] and plan not in S.get('open', ()):
        (S.get('ceiling') or (coffers if S.get('coffers') else skylight))(P, m, W, half, S)
    for i in of('canopy'):
        S.get('awning', canopy)(m, i, S)
    for i in of('steel'):
        if abs(i['rx']) > 0.1 and 1.2 < i['w'] < 1.6:
            escalator(m, i, S)
        elif i['shape'] == 'cylinder':
            column(m, i['x'], i['z'], i['w'], i['y'] - i['h'] / 2, i['y'] + i['h'] / 2, S)
    for i in of('planter'):
        if i['shape'] == 'cylinder':
            planter(m, i['x'], i['z'], i['w'], i['h'], S, plan)
    ring = [i for i in of('sign') if abs(math.hypot(i['x'], i['z']) - 2.2) < 0.3 and i['h'] > 0.9]
    if ring:
        sign_ring(P, m, ring, S)
    for i in of('bark'):
        x, z = [math.copysign(min(abs(i[k]), half[n] - 0.45), i[k]) for n, k in ((0, 'x'), (1, 'z'))]
        S.get('palm', w.palm)(m, x, z, i['h'], round(rnd(i['x'], i['z']), 3))
        if coarse(m) < 2 and not any(abs(q['x'] - x) < q['w'] / 2 and abs(q['z'] - z) < q['d'] / 2 for q in items if q['material'] == 'bed'):
            m.lathe(S['pier'], [(0.75, 0), (0.75, 0.42), (0.66, 0.42), (0.66, 0.36), (0, 0.36)], (24, 12)[coarse(m)], (x, 0, z), tint=S['pier_tint'], caps=(False, False))
    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = getattr(P, P.MODEL)()
        for p in data.get('props', []) + [dict(v, id=v['kind']) for v in data.get('vehicles', [])]:
            if p['id'] in P.PROPS:
                q.push(p['x'], p['y'], p['z'], p['yaw'])
                P.PROPS[p['id']][1](q)
                q.pop()
        if q.parts:
            q.objects(f'{name} props', root)
    return root


def stopper(P, m, spans_, h):
    """Boards round a shop that is being fitted out: they close the way."""
    S = P.STYLE
    for n, (x0, x1) in enumerate(spans_):
        block3(m, S['side'], x0, x1, 0, h, -16, -15, S['side_tint'], skip=('-y',))
        for z, a in ((-15, 0.0), (-16, math.pi)):
            m.push((x0 + x1) / 2, 0, z, a)
            hw = (x1 - x0) / 2
            block3(m, S['skirt'], -hw, hw, 0, 0.18, 0, 0.04, S['skirt_tint'], skip=('-z', '-y'))
            block3(m, METAL, -hw, hw, h - 0.1, h, 0, 0.05, S['bar'], skip=('-z',))
            k = max(1, int(2 * hw / 2.6))
            for q in range(k):
                poster(m, (q + 0.5) * 2 * hw / k - hw, 1.9, 0.0, min(2.0, 2 * hw / k - 0.4), min(2.0, 2 * hw / k - 0.4) * 0.6875, 2 + (q + n * 2 + (a > 0)) % 6)
            if hw > 4:
                X, Y, W_, H = P.WHERE['signs']['hall_1']
                picture(m, -3.2, 3.2, 3.2, 3.9, 0.06, (X, Y, W_, H))
            m.pop()


def city(m, k, seed=23, near=80, bay=False, grow=1.0, light=0.14):
    """Blocks of the city round the mall, seen through the roof or over the walls."""
    for x, z, wd, d in ((0, -290, 1100, 402), (0, 290, 1100, 402), (-320, 0, 462, 178), (320, 0, 462, 178)):
        if not (bay and z > 0):
            m.box(si.TOWER, wd, 0.4, d, (x, -0.35, z), tint=(0.10, 0.10, 0.10), skip=('-y', '-x', '+x', '-z', '+z'))
    r = np.random.default_rng(seed)
    for ring, count, tall in ((118, 34, (14, 30)), (160, 34, (22, 60)), (225, 30, (30, 100)), (310, 26, (45, 150))):
        for i in range(count):
            a = (i + r.uniform(-0.3, 0.3)) / count * 2 * math.pi
            reach = ring / max(abs(math.cos(a)), abs(math.sin(a)))
            wd, d, h = r.uniform(12, 20) * (1 + ring / 400), r.uniform(12, 18) * (1 + ring / 400), r.uniform(*tall) * (1 + (grow - 1) * min(1, 200 / ring))
            c, lit = np.array([0.42, 0.41, 0.40]) * r.uniform(0.5, 1.1) * np.array([1, r.uniform(0.94, 1.02), r.uniform(0.86, 1.08)]), r.random(64)
            at = np.array([math.sin(a) * reach, h / 2 - 0.3, math.cos(a) * reach])
            if bay and at[2] > -30:
                continue
            if (i * 7 + ring) % 5 < 2:                                       # flats of today: white ribs, dark bays, a coloured crown
                c = np.array([0.20, 0.22, 0.25]) * (0.8 + 0.5 * lit[0])
                n = (6, 4, 0)[k]
                for q in range(n + 1 if n else 0):
                    u = (q / n - 0.5) * 0.86
                    wide = wd * (0.10 if q % 2 else 0.05)
                    m.box(si.TOWER, wide, h + 1.0, d + 0.9, at + (u * wd, 0.5, 0), I3, np.array([0.62, 0.62, 0.61]), skip=('-y',))
                    m.box(si.TOWER, wd + 0.9, h + 1.0, d * (0.10 if q % 2 else 0.05), at + (0, 0.5, u * d), I3, np.array([0.60, 0.60, 0.59]), skip=('-y',))
                m.box(si.TOWER, wd + 1.4, 1.2, d + 1.4, at + (0, h / 2 + 1.2, 0), I3, (lin('#b03a32'), lin('#2f8fa8'), np.array([0.55, 0.55, 0.53]))[i % 3] * 0.8)
            m.box(si.TOWER, wd, h, d, at, I3, c, skip=('-y',))
            if k < 2:
                rows = max(1, min(22, int(h / (3.6 if k == 0 else 7.2))))
                for q in range(rows):
                    glass = np.array([0.05, 0.07, 0.09]) + (lit[q] > 1 - light) * np.array([0.35, 0.26, 0.15])
                    m.box(si.TOWER, wd * 0.88, h / rows * 0.5, d + 0.3, at + (0, -h / 2 + h * (q + 0.55) / rows, 0), I3, glass, skip=('-y', '+y', '-x', '+x'))
                    m.box(si.TOWER, wd + 0.3, h / rows * 0.5, d * 0.88, at + (0, -h / 2 + h * (q + 0.55) / rows, 0), I3, glass, skip=('-y', '+y', '-z', '+z'))


def where(place):
    return json.load(open(os.path.join(_HERE, '..', 'textures', f'{SHOPS}_{place}', f'{SHOPS}_{place}_map.json')))


def tiles(*names):
    own = {n: SETS[n] for n in names}
    si.TILE.update(own)
    sd.TILE.update(own)
    return {**own, SHOPS: 1.0}


def setup(P, place):
    """Gives a mall's module everything the kit builder asks for."""
    P.setdefault('own', lambda m, data, items, plan: set())
    ns = sys.modules[P['__name__']]
    P['WHERE'] = where(place)
    P['PICTURES'] = {SHOPS: f'{SHOPS}_{place}'}
    P.update(STREET=False, MOST_SETS=8, LIMIT=36000, BIG=64000, LEAN_FROM=3, SHARE=(1.0, 0.42, 0.13), GROUND=P['STYLE']['ground'], WALL_SETS=(P['STYLE']['side'], P['STYLE']['band']), COBBLE=None)
    P['block'] = lambda data, name=None, props=True, floor=True, far=False, detail=True, lean=False: block(ns, data, name, props, floor, far, detail, lean)
    P['lights'] = lambda data: lights(ns, data)
    P['stopper'] = lambda m, s, h: stopper(ns, m, s, h)
    P.setdefault('horizon', lambda m, k: city(m, k))
    P['prop'] = lambda name, location=(0, 0, 0), turn=0.0: w.stage_props(P['PROPS'], P[P['MODEL']], name, location, turn)


# ------------------------------------------------------------------ round things
def annulus(m, mat, cx, cz, r0, r1, y, n, tint, up=True):
    a = np.linspace(0, 2 * math.pi, n + 1)
    v = [(cx + math.sin(q) * r, y, cz + math.cos(q) * r) for r in (r0, r1) for q in a]
    f = [(i, i + n + 1, i + n + 2, i + 1) for i in range(n)]
    m.add(mat, v, f if up else [q[::-1] for q in f], tint=tint)


def hoop(m, mat, cx, cz, r, y0, y1, n, tint, inward=False, wave=None):
    """An upright band round a circle."""
    a = np.linspace(0, 2 * math.pi, n + 1)
    v = [(cx + math.sin(q) * r, y, cz + math.cos(q) * r) for y in (y0, y1) for q in a]
    f = [(i, i + 1, i + n + 2, i + n + 1) for i in range(n)]
    m.add(mat, v, [q[::-1] for q in f] if inward else f, tint=tint, smooth=True)


def pipe_ring(m, mat, cx, cz, r, y, thick, n, tint, sides=6):
    m.tube(mat, [(cx + math.sin(q) * r, y, cz + math.cos(q) * r) for q in np.linspace(0, 2 * math.pi, n + 1)], thick, max(3, sides - 2 * coarse(m)), tint)


def ring_gallery(m, cx, cz, r0, r1, y, S, gaps=(), rail_out=False):
    """A round gallery: floor, ceiling, edge, glass rail inside (and outside, but for the gaps: angles that stay open)."""
    L = coarse(m)
    n = (64, 32, 16)[L]
    annulus(m, S['ground'], cx, cz, r0, r1, y, n, S['ground_tint'])
    annulus(m, S['ceil'], cx, cz, r0, r1, y - 0.3, n, S['ceil_tint'], up=False)
    for r, inward in ((r0, True), (r1, False)):
        e = r + (-0.05 if inward else 0.05)
        hoop(m, PAINT, cx, cz, e, y - 0.36, y + 0.03, n, S['edge'], inward)
        annulus(m, PAINT, cx, cz, min(r, e), max(r, e), y + 0.03, n, S['edge'])
        if L < 2:
            annulus(m, PAINT, cx, cz, min(r, e), max(r, e), y - 0.36, n, S['edge'], up=False)
            hoop(m, GLOW, cx, cz, e + (-0.003 if inward else 0.003), y - 0.33, y - 0.295, n, S['lamp'] * 0.55, inward)
    r = r0 + 0.02
    for inward in (True, False):
        hoop(m, GLASS, cx, cz, r, y + 0.07, y + 0.98, n, (0.62, 0.82, 0.80), inward) if inward else None
    pipe_ring(m, METAL, cx, cz, r, y + 1.05, 0.03, n, STEEL * 1.3)
    if L < 2:
        pipe_ring(m, METAL, cx, cz, r, y + 0.05, 0.03, n, S['bar'], 4)
        for q in range(n // 2):
            a = q * 4 * math.pi / n
            m.box(METAL, 0.04, 1.0, 0.03, (cx + math.sin(a) * r, y + 0.52, cz + math.cos(a) * r), turn(a), S['bar'], skip=('-y', '+y'))
        for q in range(n // 4):
            a = (q + 0.5) * 8 * math.pi / n
            lampshade(m, cx + math.sin(a) * (r0 + r1) / 2, y - 0.3, cz + math.cos(a) * (r0 + r1) / 2, S['lamp_r'], 0.9, S['lamp'])


def canopy(m, i, S):
    """A white sail on steel arms over the upper shops."""
    L, out = coarse(m), 1 if i['w'] < i['d'] else 0
    n = max(1, round(max(i['w'], i['d']) / 3.8))
    long_, wide = max(i['w'], i['d']), min(i['w'], i['d'])
    m.push(i['x'], i['y'], i['z'], math.pi / 2 if out else 0)
    for q in range(n):
        x0, x1 = -long_ / 2 + long_ * q / n + 0.06, -long_ / 2 + long_ * (q + 1) / n - 0.06
        k = (7, 5, 3)[L]
        X, Z = np.linspace(x0, x1, k), np.linspace(-wide / 2, wide / 2, k)
        v = [(x, 0.32 * (1 - ((2 * (x - x0) / (x1 - x0)) - 1) ** 2) * (0.6 + 0.4 * (2 * z / wide) ** 2) - 0.1, z) for z in Z for x in X]
        f = [(a * k + b, (a + 1) * k + b, (a + 1) * k + b + 1, a * k + b + 1) for a in range(k - 1) for b in range(k - 1)]
        m.add(CLOTH, v, f, tint=S['sail'], smooth=True)
        m.add(CLOTH, [(a, b - 0.012, c) for a, b, c in v], [g[::-1] for g in f], tint=S['sail'] * 0.8, smooth=True)
    if L < 2:
        for q in range(n + 1):
            x = -long_ / 2 + 0.05 + (long_ - 0.1) * q / n
            m.tube(PAINT, [(x, -0.1, -wide / 2), (x, -0.1, wide / 2)], 0.035, (7, 4)[L], S['edge'])
        for z in (-wide / 2, wide / 2):
            m.tube(PAINT, [(-long_ / 2, -0.1, z), (long_ / 2, -0.1, z)], 0.03, (7, 4)[L], S['edge'])
    m.pop()
