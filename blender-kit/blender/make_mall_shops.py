"""Shop windows for the four malls: lit interiors rendered once, signs drawn once, all in one picture per mall.

    python make_mall_shops.py room KIND STYLE OUT.png [samples]     # one interior (needs bpy)
    python make_mall_shops.py rooms PLACE DIR                       # the fourteen of a mall
    python make_mall_shops.py sheet PLACE DIR                       # signs and posters too: textures/mall_shops_<place>/ (needs pillow)

The picture is 2048 x 4096. From the top: 7 rows of two interiors (1024 x 432), 8 rows of two signs (1024 x 112), one row of eight posters (256 x 176).
Every name, sign and poster is invented.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
KIT = os.path.join(HERE, '..')
W, H, DEEP = 7.0, 2.95, 5.6                                      # the opening, and how far back a shop goes

ROOMS = {
    'megamall': ['clothes', 'shoes', 'phones', 'cafe', 'books', 'cosmetics', 'toys', 'sport', 'bags', 'arcade', 'food', 'home', 'jewels', 'cinema'],
    'glorietta': ['clothes', 'books', 'cafe', 'cosmetics', 'jewels', 'home', 'grocer', 'flowers', 'bags', 'food', 'optics', 'shoes', 'phones', 'bakery'],
    'mall_of_asia': ['food', 'cafe', 'sport', 'clothes', 'toys', 'bakery', 'phones', 'shoes', 'bags', 'arcade', 'cosmetics', 'home', 'ice', 'books'],
    'bgc': ['cafe', 'clothes', 'food', 'books', 'sport', 'bakery', 'home', 'flowers', 'jewels', 'grocer', 'phones', 'cosmetics', 'optics', 'shoes'],
    'ocean_park': ['reef', 'deep', 'kelp', 'jellies', 'rays', 'shoal', 'wreck', 'anemones', 'river', 'eels', 'seagrass', 'ice', 'gift', 'snack'],      # tanks: make_tanks.py
    'ali_mall': ['repair', 'barber', 'records', 'uniforms', 'keys', 'noodles', 'pawn', 'shoes', 'arcade', 'fabrics', 'toys', 'optics', 'shut', 'bakery'],
}
NAMES = {
    'megamall': {'clothes': 'LUMA THREAD', 'shoes': 'STRIDEFOLK', 'phones': 'CELLHAUS', 'cafe': 'Kape Amihan', 'books': 'PAGEHARBOR', 'cosmetics': 'velvet & dew', 'toys': 'TUMBLE TOWN', 'sport': 'PACELINE', 'bags': 'Marikit Bags', 'arcade': 'PIXEL ALLEY', 'food': 'SIZZLE STREET', 'home': 'nestwise', 'jewels': 'AURELLE', 'cinema': 'CINEMA 1-12'},
    'glorietta': {'clothes': 'Habi & Linen', 'books': 'The Reading Tree', 'cafe': 'Verandah Coffee', 'cosmetics': 'PETAL BAR', 'jewels': 'Luzviminda Gems', 'home': 'CASA TAHANAN', 'grocer': 'GREEN CRATE MARKET', 'flowers': 'Sampaguita Florist', 'bags': 'CARRYWELL', 'food': 'Terrace Kitchen', 'optics': 'CLEARVUE EYES', 'shoes': 'SOLE GARDEN', 'phones': 'signal & co.', 'bakery': 'Butter Moon'},
    'mall_of_asia': {'food': 'BAYSIDE GRILL', 'cafe': 'Sunset Brew', 'sport': 'WAVE & RUN', 'clothes': 'SEABREEZE WEAR', 'toys': 'BIG BALLOON', 'bakery': 'Pandan Bakehouse', 'phones': 'DIALTONE', 'shoes': 'FLIPSIDE', 'bags': 'TIDE TOTES', 'arcade': 'GAME PIER', 'cosmetics': 'coral & co.', 'home': 'Balay Living', 'ice': 'HALO ICE BAR', 'books': 'LIGHTHOUSE BOOKS'},
    'bgc': {'cafe': 'Third Pour Coffee', 'clothes': 'NORTHLOOM', 'food': 'BRICKLANE GRILL', 'books': 'CORNER CHAPTER', 'sport': 'LONG RUN CO.', 'bakery': 'Little Crumb', 'home': 'STILL HOUSE', 'flowers': 'Wild Stem', 'jewels': 'KINTAB', 'grocer': 'DAILY HARVEST', 'phones': 'HELLO DEVICE', 'cosmetics': 'dew room', 'optics': 'FRAME & FOCUS', 'shoes': 'PAVEMENT'},
    'ocean_park': {'reef': 'REEF EDGE', 'deep': 'THE DROP-OFF', 'kelp': 'KELP FOREST', 'jellies': 'Drifters', 'rays': 'WING HALL', 'shoal': 'SILVER SHOAL', 'wreck': 'THE OLD BANCA', 'anemones': 'Clown Garden', 'river': 'RAINFOREST RIVER', 'eels': 'CREVICE DWELLERS', 'seagrass': 'SEAGRASS MEADOW', 'ice': 'THE ICE HALL', 'gift': 'DEEP BLUE GIFTS', 'snack': 'Tidepool Cafe'},
    'ali_mall': {'repair': 'QUICK SOLE SHOE REPAIR', 'barber': 'GENTLEMEN BARBER', 'records': 'GROOVE RECORD BAR', 'uniforms': 'SCHOOL & OFFICE UNIFORMS', 'keys': 'KEYS WHILE YOU WAIT', 'noodles': 'Lucky Bowl Noodles', 'pawn': 'GOLDEN SCALE PAWNSHOP', 'shoes': 'MODERN SHOE PALACE', 'arcade': 'STAR GAMES', 'fabrics': 'TEXTILE CORNER', 'toys': 'HAPPY HOBBY', 'optics': 'VISTA OPTICAL', 'shut': 'FOR RENT', 'bakery': 'Merry Bakeshop'},
}
#        wall, back wall, wood tint, accent, floor tint, floor set, lamp colour, bright
STYLE = {
    'megamall': dict(wall='#dcdcd8', back='#c9ccce', wood='#b98d5e', accent='#2f6fa8', floor='#c9c4ba', lamp=(1.0, 0.93, 0.84), old=0),
    'glorietta': dict(wall='#e2d8c6', back='#c8b79a', wood='#a3703f', accent='#5d7a4a', floor='#c8b79c', lamp=(1.0, 0.86, 0.68), old=0),
    'mall_of_asia': dict(wall='#e6e1d6', back='#b9d0d2', wood='#c29a68', accent='#e08a3a', floor='#cfc4ae', lamp=(1.0, 0.92, 0.80), old=0),
    'bgc': dict(wall='#d9d7d1', back='#b9bcbc', wood='#a87a4c', accent='#2f6f78', floor='#b9b5ac', lamp=(1.0, 0.90, 0.76), old=0),
    'ocean_park': dict(wall='#26323c', back='#22485c', wood='#8a6a48', accent='#2f8aa8', floor='#3a444c', lamp=(0.8, 0.93, 1.0), old=0),
    'ali_mall': dict(wall='#e2dccf', back='#c2a884', wood='#94683f', accent='#c8602a', floor='#cfc4ae', lamp=(1.0, 0.95, 0.80), old=1),
}


# ------------------------------------------------------------------ the rooms
def room(kind, place, path, samples=40):
    import bpy
    from mathutils import Vector
    import sabit_intramuros as si
    import sabit_kit as sk
    S = STYLE[place]
    lin = si.lin
    rng = np.random.default_rng(sum(map(ord, kind)) * 31 + sum(map(ord, place)))
    r = rng.random
    I3 = np.eye(3)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    GOODS = [lin(c) for c in (['#c8342c', '#24539a', '#e0a02c', '#2f8a5a', '#ece6d8', '#1f2328', '#d9738f', '#5a8fb8', '#8a5a34', '#b8b2a6'] if not S['old'] else ['#b8402a', '#2c5f7a', '#d89a2c', '#5a7a3a', '#e6d8b4', '#3a2618', '#c87850', '#7a3a4a', '#8a6034', '#c8b890'])]
    FASHION = [lin(c) for c in ['#ded6c8', '#22262c', '#8a3a30', '#3f5a7a', '#c0a070', '#6a7a5a', '#b88a90', '#4a4038', '#e8e4dc', '#7a8a98']]
    WOOD = lin(S['wood']) * (2.1 if not S['old'] else 1.7)
    any_ = lambda seq: seq[int(r() * len(seq)) % len(seq)]

    def material(name):
        m = bpy.data.materials.get(name)
        if m:
            return m
        if name == 'narra_wood':
            m = sk.pbr(name, relief='bump', weather=0.0)
            m.name = name
        else:
            m = bpy.data.materials.new(name)
            m.use_nodes = True
        t = m.node_tree
        b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
        c = t.nodes.new('ShaderNodeVertexColor')
        c.layer_name = 'Tint'
        base = b.inputs['Base Color']
        if base.links:
            x = t.nodes.new('ShaderNodeMix')
            x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
            x.inputs[0].default_value = 1.0
            t.links.new(base.links[0].from_socket, x.inputs[6])
            t.links.new(c.outputs[0], x.inputs[7])
            t.links.new(x.outputs[2], base)
        else:
            t.links.new(c.outputs[0], base)
        rough, metal = {'metal': (0.25, 1.0), 'gloss': (0.12, 0.0), 'cloth': (0.9, 0.0), 'floor': (0.18, 0.0), 'dark': (0.1, 0.0)}.get(name, (0.5, 0.0))
        if name != 'narra_wood':
            b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value = rough, metal
        if name in ('lamp', 'screen'):
            t.links.new(c.outputs[0], b.inputs['Emission Color'])
            b.inputs['Emission Strength'].default_value = 9.0 if name == 'lamp' else 1.5
        if name == 'clear':
            b.inputs['Roughness'].default_value, b.inputs['Alpha'].default_value = 0.03, 0.07
        return m

    class Shop(si.Model):
        pass
    old, si.material = si.material, material
    m = Shop()
    box = lambda mat, x0, x1, y0, y1, z0, z1, tint, bevel=0.0, turn=I3: m.box(mat, x1 - x0, y1 - y0, z1 - z0, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), turn, tint, bevel)
    Ry = si._turn_y

    # ---------------- things
    def fold(x, y, z, k=1.0):
        c = any_(FASHION)
        n = 2 + int(r() * 4)
        for i in range(n):
            m.box('cloth', 0.27 * k, 0.035, 0.24, (x + (r() - 0.5) * 0.015, y + 0.02 + i * 0.038, z), tint=c * (0.85 + 0.25 * r()), bevel=0.014)

    def shoe(x, y, z, yaw=0.0, c=None, heel=False):
        c = any_(GOODS + FASHION) if c is None else c
        m.push(x, y, z, yaw)
        m.box('paint', 0.095, 0.03, 0.27, (0, 0.015, 0), tint=(0.8, 0.78, 0.74) if not heel else c * 0.4, bevel=0.012)
        P = [(-0.13, 0.03, 0.045), (-0.13, 0.12, 0.036), (-0.05, 0.13, 0.034), (0.02, 0.085, 0.036), (0.09, 0.06, 0.040), (0.13, 0.035, 0.030)]
        v = [(s * w, yy, zz) for zz, yy, w in P for s in (-1, 1)] + [(s * w * 1.15, 0.028, zz) for zz, yy, w in P for s in (-1, 1)]
        f = []
        for i in range(5):
            a, b = 2 * i, 2 * i + 2
            f += [(a, b, b + 1, a + 1), (a + 12, b + 12, b, a), (a + 1, b + 1, b + 13, a + 13)]
        m.add('gloss', v, f + [q[::-1] for q in f], tint=c, smooth=False)
        m.pop()

    def bottle(x, y, z, k=1.0, c=None, mat='gloss'):
        c = any_(GOODS) if c is None else c
        w, h = 0.03 * k * (0.8 + 0.5 * r()), 0.16 * k * (0.8 + 0.5 * r())
        m.lathe(mat, [(w, 0), (w, h * 0.7), (w * 0.4, h * 0.82), (w * 0.4, h)], 10, (x, y, z), tint=c)
        m.lathe('metal', [(w * 0.5, h), (w * 0.5, h * 1.12)], 8, (x, y, z), tint=(0.7, 0.6, 0.4))

    def bag(x, y, z, k=1.0):
        c = any_(FASHION + GOODS)
        w, h, d = 0.30 * k * (0.8 + 0.4 * r()), 0.23 * k, 0.12 * k
        m.box('gloss', w, h, d, (x, y + h / 2, z), tint=c, bevel=0.03)
        m.box('gloss', w * 1.02, h * 0.45, 0.012, (x, y + h * 0.75, z + d / 2 + 0.004), tint=c * 0.8, bevel=0.004)
        m.box('metal', 0.04, 0.03, 0.02, (x, y + h * 0.55, z + d / 2 + 0.012), tint=(0.8, 0.62, 0.3))
        m.tube('gloss', [(x + math.cos(a) * w * 0.3, y + h + math.sin(a) * 0.13 * k, z) for a in np.linspace(0, math.pi, 9)], 0.008, 6, c * 0.7)

    def item(what, x, y, z, gap):
        """Puts one article on a shelf; returns the room it takes."""
        if what == 'books':
            w, h = 0.02 + 0.035 * r(), 0.19 + 0.09 * r()
            m.box('paint', w, h, 0.16, (x + w / 2, y + h / 2, z), tint=any_(GOODS) * (0.6 + 0.6 * r()), bevel=0.003)
            if r() < 0.7:
                m.box('paint', w * 0.6, h * 0.12, 0.002, (x + w / 2, y + h * (0.55 + 0.3 * r()), z + 0.082), tint=(0.8, 0.75, 0.6))
            return w + 0.002
        if what == 'folds':
            fold(x + 0.15, y, z)
            return 0.33
        if what == 'shoes':
            c = any_(GOODS + FASHION)
            shoe(x + 0.07, y, z, 0.35, c)
            shoe(x + 0.19, y, z - 0.02, 0.15, c)
            return 0.36
        if what == 'bags':
            bag(x + 0.19, y, z)
            return 0.42
        if what == 'bottles':
            bottle(x + 0.05, y, z)
            return 0.085 + 0.02 * r()
        if what == 'toys':
            q = r()
            c = any_(GOODS)
            if q < 0.5:
                w, h = 0.16 + 0.12 * r(), 0.16 + 0.14 * r()
                m.box('paint', w, h, 0.14, (x + w / 2, y + h / 2, z), tint=c, bevel=0.004)
                m.box('gloss', w * 0.7, h * 0.5, 0.004, (x + w / 2, y + h * 0.55, z + 0.073), tint=any_(GOODS))
                m.box('paint', w * 0.8, h * 0.13, 0.004, (x + w / 2, y + h * 0.18, z + 0.073), tint=(0.85, 0.8, 0.7))
                return w + 0.015
            if q < 0.8:                                                      # a stuffed bear
                for rr, yy, xx in ((0.075, 0.075, 0), (0.055, 0.185, 0), (0.02, 0.24, -0.04), (0.02, 0.24, 0.04), (0.03, 0.03, -0.06), (0.03, 0.03, 0.06)):
                    m.lathe('cloth', [(0, -rr), (rr * 0.7, -rr * 0.7), (rr, 0), (rr * 0.7, rr * 0.7), (0, rr)], 10, (x + 0.09 + xx, y + yy, z), tint=c * 0.8 + 0.08)
                return 0.2
            m.lathe('gloss', [(0, -0.09), (0.064, -0.064), (0.09, 0), (0.064, 0.064), (0, 0.09)], 14, (x + 0.1, y + 0.09, z), tint=c)
            return 0.21
        if what == 'pots':
            c = any_(FASHION)
            w = 0.05 + 0.05 * r()
            h = 0.1 + 0.16 * r()
            m.lathe('gloss', [(w * 0.7, 0), (w, h * 0.4), (w * 0.8, h * 0.8), (w * 0.5, h)], 14, (x + w, y, z), tint=c)
            return 2 * w + 0.05 + 0.08 * r()
        if what == 'loaves':
            c = lin('#b8742e') * (0.7 + 0.6 * r())
            m.lathe('paint', [(0, 0), (0.07, 0.005), (0.075, 0.03), (0.05, 0.065), (0, 0.075)], 10, (x + 0.08, y, z), tint=c, squash=1.3)
            return 0.17
        if what == 'records':
            c = any_(GOODS)
            m.box('paint', 0.30, 0.30, 0.012, (x + 0.16, y + 0.15, z), tint=c * (0.5 + 0.6 * r()))
            m.box('gloss', 0.16 + 0.1 * r(), 0.08 + 0.12 * r(), 0.004, (x + 0.16 + 0.03 * (r() - 0.5), y + 0.14, z + 0.008), tint=any_(GOODS))
            m.box('paint', 0.22, 0.025, 0.004, (x + 0.16, y + 0.265, z + 0.008), tint=(0.8, 0.75, 0.6))
            return 0.335
        if what == 'cans':
            w, c = 0.036, any_(GOODS)
            for k in range(1 + int(r() * 2)):
                m.lathe('gloss', [(w, 0), (w, 0.11)], 10, (x + w, y + k * 0.112, z), tint=c)
                m.lathe('paint', [(w * 1.01, 0.035), (w * 1.01, 0.075)], 10, (x + w, y + k * 0.112, z), tint=any_(GOODS))
            return 0.078
        if what == 'phones':
            m.box('dark', 0.075, 0.15, 0.01, (x + 0.05, y + 0.08, z), tint=(0.02, 0.02, 0.022), bevel=0.004)
            m.box('screen', 0.066, 0.135, 0.002, (x + 0.05, y + 0.08, z + 0.006), tint=np.array(any_(GOODS)) * 0.6 + 0.15)
            return 0.14
        if what == 'cloth':
            c = any_(GOODS + FASHION)
            m.lathe('cloth', [(0.05, 0), (0.05, 0.5)], 10, (x + 0.055, y, z), tint=c)
            return 0.115
        if what == 'glasses':
            for s in (-1, 1):
                m.tube('dark', [(x + 0.08 + s * 0.033 + math.cos(a) * 0.026, y + 0.03 + math.sin(a) * 0.02, z) for a in np.linspace(0, 2 * math.pi, 11)], 0.004, 5, any_(FASHION) * 0.6)
            return 0.17
        if what == 'fruit':
            c = lin(['#c8302a', '#e08a24', '#e6c83a', '#5f9a3a', '#7a2a4a'][int((x * 1.7 + 50 + y * 3)) % 5])
            for k in range(3):
                m.lathe('gloss', [(0, -0.04), (0.03, -0.028), (0.042, 0), (0.03, 0.028), (0, 0.04)], 8, (x + 0.045, y + 0.03 + k * 0.012, z + 0.09 * (1 - k)), tint=c * (0.8 + 0.4 * r()))
            return 0.088
        raise KeyError(what)

    def run(what, x0, x1, y, z, fill=0.94):
        x = x0
        while x < x1 - 0.08:
            if r() > fill:
                x += 0.12 + 0.2 * r()
                continue
            x += item(what, x, y, z, 0)

    def shelves(what, x0, x1, z, rows=(0.35, 0.8, 1.25, 1.7, 2.15), top=2.6, deep=0.34, wood=True, glow=True, side=0):
        """A wall of shelves. side: -1 / 1 along the left or right wall."""
        if side:
            m.push(side * (W / 2 + 0.35 - 0.02), 0, (x0 + x1) / 2, -side * math.pi / 2)
            a, b, z = -(x1 - x0) / 2, (x1 - x0) / 2, 0
        else:
            a, b = x0, x1
        mat, c = ('narra_wood', WOOD * 1.6) if wood else ('paint', lin('#e8e6e0'))
        box(mat, a, b, 0, top, z, z + 0.03, c * 0.8)
        n = max(1, round((b - a) / 1.3))
        for i in range(n + 1):
            x = a + (b - a) * i / n
            box(mat, x - 0.02, x + 0.02, 0, top, z, z + deep, c)
        box(mat, a - 0.02, b + 0.02, top, top + 0.05, z, z + deep + 0.02, c)
        box(mat, a, b, 0, 0.1, z, z + deep - 0.03, c * 0.7)
        for y in rows:
            box(mat, a, b, y - 0.03, y, z, z + deep, c)
            for i in range(n):
                u0, u1 = a + (b - a) * i / n + 0.04, a + (b - a) * (i + 1) / n - 0.04
                run(what, u0, u1, y, z + deep * 0.55)
                if glow:
                    box('lamp', u0, u1, y - 0.045, y - 0.032, z + deep - 0.05, z + deep - 0.03, np.array(S['lamp']) * 0.5)
        if side:
            m.pop()

    def rack(x, z, w, yaw=0.0):
        m.push(x, 0, z, yaw)
        for s in (-1, 1):
            m.tube('metal', [(s * w / 2, 0, 0), (s * w / 2, 1.45, 0)], 0.014, 8, (0.75, 0.74, 0.72))
            m.box('metal', 0.03, 0.03, 0.5, (s * w / 2, 0.015, 0), tint=(0.7, 0.69, 0.67), bevel=0.005)
        m.tube('metal', [(-w / 2, 1.45, 0), (w / 2, 1.45, 0)], 0.014, 8, (0.75, 0.74, 0.72))
        n = int(w / 0.062)
        c = any_(FASHION)
        for i in range(n):
            if r() < 0.25:
                c = any_(FASHION)
            xx, l, d = -w / 2 + 0.06 + (w - 0.12) * i / max(1, n - 1), 0.62 + 0.35 * r(), 0.21
            P = [(0, 1.38), (d, 1.30), (d * 1.25, 1.02), (d * 0.95, 1.0), (d * 0.95, 1.38 - l), (-d * 0.95, 1.38 - l), (-d * 0.95, 1.0), (-d * 1.25, 1.02), (-d, 1.30)]
            t = 0.02
            v = [(xx - t, y, zz) for zz, y in P] + [(xx + t, y, zz) for zz, y in P]
            k = len(P)
            f = [tuple(range(k)), tuple(range(k, 2 * k))[::-1]] + [(j, (j + 1) % k, (j + 1) % k + k, j + k)[::-1] for j in range(k)]
            m.add('cloth', v, f + [q[::-1] for q in f], tint=c * (0.8 + 0.3 * r()))
            m.tube('metal', [(xx, 1.38, 0), (xx, 1.45, 0)], 0.004, 4, (0.7, 0.7, 0.7))
        m.pop()

    def mannequin(x, z, yaw=0.0, y=0.0):
        a, b = any_(FASHION), any_(FASHION)
        skin = (0.80, 0.78, 0.74)
        m.push(x, y, z, yaw)
        m.lathe('metal', [(0.17, 0), (0.17, 0.015)], 20, tint=(0.7, 0.7, 0.7))
        skirt = r() < 0.5
        for s in (-1, 1):
            m.lathe('gloss' if skirt else 'cloth', [(0.032, 0.05), (0.042, 0.25), (0.05, 0.42), (0.07, 0.75), (0.08, 0.88)], 12, (s * 0.085, 0, 0), tint=skin if skirt else b)
            m.box('gloss', 0.07, 0.06, 0.2, (s * 0.085, 0.04, 0.04), tint=b * 0.4, bevel=0.02)
        if skirt:
            m.lathe('cloth', [(0.26, 0.50), (0.20, 0.75), (0.135, 1.02)], 16, tint=b, squash=0.8)
        m.lathe('cloth', [(0.16, 0.84), (0.135, 1.02), (0.165, 1.25), (0.175, 1.36), (0.11, 1.43), (0.05, 1.46)], 16, tint=a, squash=0.62)
        m.lathe('gloss', [(0.045, 1.44), (0.045, 1.52), (0.07, 1.56), (0.085, 1.65), (0.07, 1.75), (0, 1.79)], 14, tint=skin, squash=1.15)
        for s in (-1, 1):
            bend = 0.05 + 0.12 * r()
            m.tube('cloth', [(s * 0.17, 1.36, 0), (s * 0.235, 1.22, -0.01), (s * 0.25, 1.08, 0)], 0.043, 10, a * 0.92)
            m.tube('gloss', [(s * 0.25, 1.08, 0), (s * 0.255, 0.96, 0.02 + bend * 0.5), (s * 0.24, 0.82, bend)], 0.03, 9, skin)
        m.pop()

    def table(x, z, w, d, h, c=None, legs=True, mat='narra_wood'):
        c = WOOD * 1.6 if c is None else c
        m.box(mat, w, 0.05, d, (x, h - 0.025, z), tint=c, bevel=0.008)
        for a in (-1, 1):
            for b in (-1, 1):
                if legs:
                    m.box('metal', 0.035, h - 0.05, 0.035, (x + a * (w / 2 - 0.05), (h - 0.05) / 2, z + b * (d / 2 - 0.05)), tint=(0.1, 0.1, 0.1))
        if not legs:
            m.box(mat, w - 0.08, h - 0.05, d - 0.08, (x, (h - 0.05) / 2, z), tint=c * 0.85)

    def counter(x, z, w, h=1.02, d=0.65, front=None, top=(0.75, 0.73, 0.7)):
        m.box('gloss', w, 0.05, d + 0.06, (x, h, z), tint=top, bevel=0.012)
        m.box('narra_wood', w - 0.04, h, d - 0.06, (x, h / 2, z), tint=WOOD * 1.4)
        front = lin(S['accent']) if front is None else front
        m.box('paint', w - 0.02, 0.2, 0.02, (x, h - 0.16, z + d / 2 - 0.02), tint=front)
        for i in range(int(w / 0.12)):
            m.box('narra_wood', 0.05, h - 0.36, 0.03, (x - w / 2 + 0.09 + i * 0.12, (h - 0.3) / 2 + 0.03, z + d / 2 - 0.02), tint=WOOD * 1.8)

    def glass_case(what, x, z, w, h=1.0, d=0.55, rows=(0.45, 0.72)):
        m.box('narra_wood', w, 0.4, d, (x, 0.2, z), tint=WOOD * 1.3)
        for y in rows:
            m.box('gloss', w - 0.04, 0.01, d - 0.05, (x, y, z), tint=(0.8, 0.82, 0.82))
            run(what, x - w / 2 + 0.06, x + w / 2 - 0.06, y + 0.006, z)
        m.box('clear', w, h - 0.4, 0.01, (x, (h + 0.4) / 2, z + d / 2), tint=(0.9, 0.95, 0.95))
        m.box('gloss', w + 0.02, 0.03, d + 0.02, (x, h, z), tint=(0.7, 0.72, 0.72), bevel=0.005)
        m.box('lamp', w - 0.1, 0.02, 0.02, (x, h - 0.03, z + d / 2 - 0.05), tint=np.array(S['lamp']) * 0.7)

    def pendant(x, y, z, c=None, rr=0.17):
        c = lin('#22201e') if c is None else c
        m.tube('dark', [(x, y + 0.2, z), (x, H + 0.2, z)], 0.006, 5, (0.02, 0.02, 0.02))
        m.lathe('gloss', [(rr, 0), (rr * 0.85, rr * 0.5), (rr * 0.25, rr * 0.95), (0.02, rr * 1.1)], 18, (x, y, z), tint=c, caps=(False, False))
        m.lathe('lamp', [(0, -0.02), (rr * 0.45, 0.0), (rr * 0.45, 0.03), (0, 0.05)], 12, (x, y + 0.02, z), tint=np.array(S['lamp']))

    def chair(x, z, yaw, c=None):
        c = lin(S['accent']) if c is None else c
        m.push(x, 0, z, yaw)
        m.box('gloss', 0.42, 0.04, 0.42, (0, 0.45, 0), tint=c, bevel=0.015)
        m.box('gloss', 0.42, 0.36, 0.035, (0, 0.72, -0.2), tint=c, bevel=0.015)
        for a in (-1, 1):
            for b in (-1, 1):
                m.tube('metal', [(a * 0.17, 0.44, b * 0.17), (a * 0.2, 0, b * 0.21)], 0.012, 6, (0.12, 0.12, 0.12))
        m.pop()

    def picture(x, y, z, w, h, glow=False, yaw=0.0):
        """A framed poster: shapes and colours, nobody on it."""
        m.push(x, y, z, yaw)
        c = [any_(GOODS) for _ in range(4)]
        mat = 'screen' if glow else 'paint'
        m.box('dark', w + 0.06, h + 0.06, 0.03, (0, 0, -0.01), tint=(0.03, 0.03, 0.03))
        m.box(mat, w, h, 0.01, (0, 0, 0.012), tint=c[0] * 0.7 + 0.1)
        for i in range(5):
            ww, hh = w * (0.2 + 0.5 * r()), h * (0.1 + 0.3 * r())
            xx, yy = (r() - 0.5) * (w - ww), (r() - 0.5) * (h - hh)
            if r() < 0.5:
                m.box(mat, ww, hh, 0.004, (xx, yy, 0.02 + i * 0.003), tint=c[1 + i % 3])
            else:
                m.lathe(mat, [(hh * 0.8, 0), (hh * 0.8, 0.003)], 24, (xx * 0.5, yy * 0.5, 0.02 + i * 0.003), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]]), tint=c[1 + i % 3])
        m.box(mat, w * 0.7, h * 0.05, 0.004, (0, -h * 0.36, 0.04), tint=(0.9, 0.87, 0.8))
        m.pop()

    def plant(x, z, k=1.0, y=0.0):
        m.lathe('gloss', [(0.13 * k, 0), (0.18 * k, 0.32 * k), (0.16 * k, 0.32 * k)], 16, (x, y, z), tint=(0.75, 0.72, 0.66))
        for i in range(26):
            a, t, l = r() * 6.28, 0.3 + 0.7 * r(), (0.45 + 0.4 * r()) * k
            P = [np.array([x, y + 0.3 * k, z]) + np.array([math.sin(a) * t * l * s, l * 1.3 * s - t * l * 0.8 * s * s, math.cos(a) * t * l * s]) for s in np.linspace(0, 1, 6)]
            side = np.array([math.cos(a), 0, -math.sin(a)]) * 0.035 * k
            wd = [0.2, 0.8, 1.0, 0.8, 0.45, 0.02]
            v = [p - side * q for p, q in zip(P, wd)] + [p + side * q for p, q in zip(P, wd)]
            f = [(j, j + 1, j + 7, j + 6) for j in range(5)]
            m.add('gloss', v, f + [q[::-1] for q in f], tint=lin('#3f7a34') * (0.5 + 0.7 * r()))

    def words(text, x, y, z, tall, tint, mat='screen', wide=4.0):
        import sabit_divisoria as sd
        m.push(x, y, z)
        sd.write(m, mat, text, (0, 0, 0), wide, tall, tint)
        m.pop()

    # ---------------- the shell
    old_shop = S['old']
    side = W / 2 + 0.35
    box('floor', -side, side, -0.05, 0, -DEEP, 0.6, lin(S['floor']))
    step = 0.6 if old_shop else 1.2
    for x in np.arange(-side, side, step):
        box('dark', x - 0.002, x + 0.002, 0, 0.0008, -DEEP, 0.6, lin(S['floor']) * 0.45)
    for z in np.arange(-DEEP, 0.6, step):
        box('dark', -side, side, 0, 0.0008, z - 0.002, z + 0.002, lin(S['floor']) * 0.45)
    top = 3.3
    wall, back = lin(S['wall']), lin(S['back'])
    accent = lin(S['accent'])
    box('paint', -side - 0.1, -side, 0, top, -DEEP, 0.5, wall)
    box('paint', side, side + 0.1, 0, top, -DEEP, 0.5, wall)
    box('paint', -side, side, 0, top, -DEEP - 0.1, -DEEP, back)
    box('paint', -side, side, top, top + 0.1, -DEEP, 0.6, (0.75, 0.74, 0.71) if kind not in ('arcade', 'cinema') else (0.03, 0.03, 0.035))
    box('paint', -side, side, 0, 0.12, -DEEP, -DEEP + 0.02, back * 0.5)
    dark = kind in ('arcade', 'cinema')
    if old_shop:                                                             # tubes in open boxes
        for z in (-1.3, -3.2, -4.8):
            for x in (-2.1, 0, 2.1):
                m.box('paint', 1.3, 0.07, 0.2, (x, top - 0.04, z), tint=(0.8, 0.79, 0.75))
                m.lathe('lamp', [(0.018, -0.6), (0.018, 0.6)], 8, (x, top - 0.1, z), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]]), tint=np.array(S['lamp']) * (1.0 if not dark else 0.15))
    else:
        for z in np.arange(-0.6, -DEEP, -1.25):
            for x in np.arange(-3, 3.1, 1.2):
                m.lathe('metal', [(0.085, 0), (0.085, 0.02)], 16, (x, top - 0.02, z), tint=(0.8, 0.8, 0.8))
                m.lathe('lamp', [(0.06, 0), (0.06, 0.004)], 14, (x, top - 0.026, z), tint=np.array(S['lamp']) * (1.0 if not dark else 0.12))
        for s in (-1, 1):                                                    # a hidden strip along the walls
            box('lamp', s * (side - 0.14) - 0.02, s * (side - 0.14) + 0.02, top - 0.12, top - 0.1, -DEEP + 0.1, 0.2, np.array(S['lamp']) * (0.5 if not dark else 0.1))

    # ---------------- what is sold
    if kind == 'clothes':
        shelves('folds', -DEEP + 0.4, -0.7, 0, side=-1)
        shelves('folds', -1.2, 3.2, -DEEP, rows=(0.4, 0.85, 1.3, 1.75))
        rack(2.7, -3.0, 2.4, math.pi / 2)
        rack(1.6, -1.9, 1.6, 0.0)
        rack(-1.9, -3.6, 1.8, 0.2)
        table(-0.2, -2.4, 1.5, 0.8, 0.8)
        for i in range(8):
            fold(-0.75 + (i % 4) * 0.36, 0.8, -2.6 + (i // 4) * 0.36)
        box('narra_wood', -3.3, 3.3, 0, 0.14, -0.95, 0.0, WOOD * 1.5)
        for x, y in ((-2.6, 0.2), (-1.9, -0.2), (2.0, 0.1), (2.7, -0.25)):
            mannequin(x, -0.5, y, 0.14)
        picture(-2.3, 1.9, -DEEP + 0.03, 1.2, 1.6)
    elif kind == 'shoes':
        shelves('shoes', -3.3, 3.3, -DEEP, rows=(0.4, 0.72, 1.04, 1.36, 1.68, 2.0, 2.32), top=2.7)
        shelves('shoes', -DEEP + 0.4, -0.9, 0, rows=(0.4, 0.72, 1.04, 1.36, 1.68, 2.0), side=-1)
        shelves('shoes', -DEEP + 0.4, -0.9, 0, rows=(0.4, 0.72, 1.04, 1.36, 1.68, 2.0), side=1)
        for x in (-1.3, 1.3):
            m.box('cloth', 1.5, 0.22, 0.55, (x, 0.36, -2.8), tint=accent * 0.8, bevel=0.06)
            m.box('metal', 1.3, 0.25, 0.4, (x, 0.125, -2.8), tint=(0.2, 0.2, 0.2))
        for k, x in enumerate((-2.2, -0.75, 0.75, 2.2)):
            m.box('gloss', 0.55, 0.5 + 0.15 * (k % 2), 0.45, (x, 0.25 + 0.075 * (k % 2), -0.55), tint=(0.8, 0.78, 0.74), bevel=0.01)
            c = any_(GOODS)
            shoe(x - 0.09, 0.5 + 0.15 * (k % 2), -0.55, 0.5, c)
            shoe(x + 0.1, 0.5 + 0.15 * (k % 2), -0.58, 0.2, c)
    elif kind == 'phones':
        for x in (-2.2, 0, 2.2):
            table(x, -1.7, 1.5, 0.75, 0.92, (0.8, 0.8, 0.78), mat='gloss')
            for i in range(5):
                m.push(x - 0.55 + i * 0.275, 0.92, -1.6, 0)
                m.box('dark', 0.08, 0.15, 0.012, (0, 0.09, 0), np.array([[1, 0, 0], [0, 0.94, -0.34], [0, 0.34, 0.94]]).T, tint=(0.02, 0.02, 0.02), bevel=0.004)
                m.box('screen', 0.07, 0.135, 0.003, (0, 0.092, 0.008), np.array([[1, 0, 0], [0, 0.94, -0.34], [0, 0.34, 0.94]]).T, tint=any_(GOODS) * 0.8 + 0.1)
                m.pop()
        for x in (-2.3, 0, 2.3):
            picture(x, 1.85, -DEEP + 0.05, 1.9, 1.05, True)
        for s in (-1, 1):
            shelves('phones', -DEEP + 0.4, -0.9, 0, rows=(0.9, 1.25, 1.6, 1.95), wood=False, side=s)
        counter(0, -4.4, 3.2)
    elif kind in ('cafe', 'ice'):
        counter(0.6, -3.6, 4.6)
        m.box('metal', 0.85, 0.42, 0.5, (1.9, 1.24, -3.7), tint=(0.75, 0.74, 0.72), bevel=0.04)
        for i in range(3):
            m.lathe('gloss', [(0.05, 0), (0.045, 0.02), (0.05, 0.1)], 12, (1.7 + 0.2 * i, 1.47, -3.7), tint=(0.85, 0.83, 0.78))
        glass_case('loaves' if kind == 'cafe' else 'pots', -0.7, -3.45, 1.6, 1.32, 0.6, (0.62, 0.95))
        for i in range(3):
            box('dark', -1.6 + i * 1.6, -0.15 + i * 1.6, 2.0, 2.75, -DEEP + 0.02, -DEEP + 0.05, (0.025, 0.025, 0.024))
            for j in range(6):
                l = 0.5 + 0.5 * r()
                box('paint', -1.5 + i * 1.6, -1.5 + i * 1.6 + l, 2.6 - j * 0.1, 2.63 - j * 0.1, -DEEP + 0.052, -DEEP + 0.056, (0.75, 0.72, 0.65))
        shelves('pots', -1.2, 3.2, -DEEP, rows=(1.25, 1.6), top=1.9, glow=False)
        for i, x in enumerate(np.linspace(-1.2, 2.4, 5)):
            pendant(x, 2.15, -3.4, accent if i % 2 else None)
        for x, z in ((-2.3, -1.2), (0.1, -1.0), (2.3, -1.4), (-2.5, -2.9)):
            m.lathe('gloss', [(0.36, 0.72), (0.36, 0.75)], 24, (x, 0, z), tint=(0.8, 0.78, 0.74))
            m.lathe('metal', [(0.22, 0), (0.03, 0.03), (0.03, 0.72)], 14, (x, 0, z), tint=(0.1, 0.1, 0.1))
            chair(x - 0.55, z, math.pi / 2)
            chair(x + 0.55, z + 0.05, -math.pi / 2)
            m.lathe('gloss', [(0.03, 0), (0.042, 0.09)], 12, (x + 0.1, 0.75, z + 0.05), tint=(0.85, 0.82, 0.76))
        plant(3.2, -0.6, 1.1)
        plant(-3.3, -3.9, 1.2)
        if kind == 'ice':
            for i in range(5):
                m.lathe('gloss', [(0.0, 0), (0.05, 0.16), (0.09, 0.2), (0.08, 0.3), (0, 0.36)], 14, (-1.35 + 0.33 * i, 1.35, -3.45), tint=any_(GOODS) * 0.7 + 0.2)
    elif kind == 'books':
        rows = (0.36, 0.72, 1.08, 1.44, 1.80, 2.16)
        shelves('books', -3.3, 3.3, -DEEP, rows=rows, top=2.55, deep=0.28)
        for s in (-1, 1):
            shelves('books', -DEEP + 0.4, -0.7, 0, rows=rows, top=2.55, deep=0.28, side=s)
        for x in (-1.6, 1.3):
            shelves('books', x - 0.9, x + 0.9, -3.6, rows=(0.36, 0.72, 1.08), top=1.4, deep=0.3)
        table(-1.4, -1.6, 1.9, 0.9, 0.78)
        table(1.5, -1.4, 1.6, 0.9, 0.78)
        for x0 in (-2.2, 0.85):
            for i in range(5):
                for j in range(2):
                    c = any_(GOODS)
                    for k in range(1 + int(r() * 6)):
                        m.box('paint', 0.2, 0.028, 0.27, (x0 + i * 0.32, 0.795 + k * 0.03, -1.75 + j * 0.36), Ry((r() - 0.5) * 0.1), c * (0.9 + 0.1 * r()))
                    m.box('gloss', 0.12, 0.002, 0.1, (x0 + i * 0.32, 0.812 + k * 0.03, -1.77 + j * 0.36), tint=any_(GOODS))
        for x in (-1.4, 1.5):
            pendant(x, 2.1, -1.5)
    elif kind in ('cosmetics', 'jewels', 'optics'):
        what = {'cosmetics': 'bottles', 'jewels': 'pots', 'optics': 'glasses'}[kind]
        for s in (-1, 1):
            shelves(what, -DEEP + 0.4, -0.7, 0, rows=(0.85, 1.15, 1.45, 1.75, 2.05), side=s, wood=kind != 'cosmetics')
        shelves(what, -3.0, -0.9, -DEEP, rows=(0.85, 1.15, 1.45, 1.75, 2.05), wood=kind != 'cosmetics')
        shelves(what, 0.9, 3.0, -DEEP, rows=(0.85, 1.15, 1.45, 1.75, 2.05), wood=kind != 'cosmetics')
        picture(0, 1.8, -DEEP + 0.04, 1.4, 1.5, True)
        for x in (-2.0, 0, 2.0):
            glass_case(what, x, -1.5, 1.6)
            if kind == 'jewels':
                for i in range(4):                                           # busts with chains
                    q = x - 0.55 + i * 0.36
                    m.lathe('cloth', [(0.08, 0), (0.09, 0.08), (0.035, 0.2), (0.03, 0.25)], 14, (q, 1.015, -1.5), tint=(0.02, 0.02, 0.025), squash=0.6)
                    m.tube('metal', [(q + math.sin(a) * 0.055, 1.14 - math.cos(a) * 0.04, -1.42) for a in np.linspace(-2, 2, 11)], 0.006, 5, (0.95, 0.7, 0.25))
            else:
                run(what, x - 0.7, x + 0.7, 1.02, -1.5, 0.7)
        counter(0, -3.6, 3.4)
        for x in (-1.2, 0, 1.2):
            pendant(x, 2.25, -2.6, (0.7, 0.55, 0.3), 0.11)
    elif kind == 'toys':
        for s in (-1, 1):
            shelves('toys', -DEEP + 0.4, -0.7, 0, rows=(0.35, 0.8, 1.25, 1.7), side=s, wood=False)
        shelves('toys', -3.2, 3.2, -DEEP, rows=(0.35, 0.8, 1.25, 1.7, 2.15), wood=False)
        for x in (-1.7, 0.2, 2.0):
            m.lathe('gloss', [(0.55, 0), (0.55, 0.5), (0.5, 0.5)], 24, (x, 0, -2.0), tint=any_(GOODS[:4]))
            for i in range(10):
                a = i * 0.63
                item('toys', x - 0.09 + math.sin(a) * 0.33, 0.5, -2 + math.cos(a) * 0.33, 0)
        for i in range(16):
            x, y, z = (r() - 0.5) * 6, 2.75 + 0.2 * r(), -1 - 3.5 * r()
            m.lathe('gloss', [(0, -0.17), (0.09, -0.1), (0.14, 0.02), (0.1, 0.12), (0, 0.17)], 14, (x, y, z), tint=any_(GOODS[:5]))
            m.tube('paint', [(x, y - 0.17, z), (x + 0.02, y - 0.7, z)], 0.003, 4, (0.8, 0.8, 0.8))
        m.box('paint', 0.9, 1.1, 0.7, (-2.6, 0.55, -0.7), tint=GOODS[2])
        m.box('paint', 0.7, 0.5, 0.02, (-2.6, 0.7, -0.34), tint=GOODS[1])
    elif kind == 'sport':
        rack(-2.6, -2.4, 2.4, math.pi / 2)
        rack(-1.0, -3.3, 1.8)
        shelves('shoes', 0.2, 3.3, -DEEP, rows=(0.4, 0.75, 1.1, 1.45, 1.8, 2.15))
        shelves('toys', -DEEP + 0.4, -0.8, 0, side=1, rows=(0.4, 0.8, 1.2, 1.6))
        picture(-1.8, 1.8, -DEEP + 0.04, 2.4, 1.5, True)
        for x in (-2.4, -1.5, 2.6):
            mannequin(x, -0.55, 0.2)
        m.push(1.2, 0, -1.9, 0.5)                                            # a bicycle
        for z in (-0.52, 0.52):
            m.tube('dark', [(0, 0.34 + math.sin(a) * 0.33, z + math.cos(a) * 0.33) for a in np.linspace(0, 2 * math.pi, 33)], 0.018, 7, (0.02, 0.02, 0.02))
            for a in np.arange(0, 6.28, 0.42):
                m.tube('metal', [(0, 0.34, z), (0, 0.34 + math.sin(a) * 0.32, z + math.cos(a) * 0.32)], 0.0015, 3, (0.7, 0.7, 0.7))
        c = GOODS[0]
        for a, b in (((0, 0.34, -0.52), (0, 0.34, -0.08)), ((0, 0.34, -0.08), (0, 0.85, -0.2)), ((0, 0.8, -0.19), (0, 0.8, 0.36)), ((0, 0.34, -0.08), (0, 0.76, 0.37)), ((0, 0.34, 0.52), (0, 0.92, 0.33)), ((0, 0.34, -0.52), (0, 0.8, -0.19))):
            m.tube('gloss', [a, b], 0.018, 8, c)
        m.tube('dark', [(-0.25, 0.95, 0.42), (-0.2, 0.95, 0.33), (0.2, 0.95, 0.33), (0.25, 0.95, 0.42)], 0.014, 7, (0.03, 0.03, 0.03))
        m.box('dark', 0.14, 0.05, 0.25, (0, 0.9, -0.21), tint=(0.02, 0.02, 0.02), bevel=0.02)
        m.pop()
    elif kind == 'bags':
        for s in (-1, 1):
            shelves('bags', -DEEP + 0.4, -0.7, 0, rows=(0.5, 1.0, 1.5, 2.0), side=s)
        shelves('bags', -3.2, 3.2, -DEEP, rows=(0.5, 1.0, 1.5, 2.0))
        for k, x in enumerate((-2.4, -1.0, 1.0, 2.4)):
            h = 0.6 + 0.25 * (k % 2)
            m.box('gloss', 0.6, h, 0.5, (x, h / 2, -0.7), tint=(0.8, 0.77, 0.72), bevel=0.01)
            bag(x, h, -0.65, 1.35)
        table(0, -2.5, 2.4, 0.8, 0.8)
        for i in range(5):
            bag(-0.9 + 0.45 * i, 0.8, -2.5)
        for i in range(4):                                                   # suitcases
            c = any_(GOODS)
            m.box('gloss', 0.42, 0.62, 0.25, (-2.2 + i * 0.5, 0.38, -3.8), tint=c, bevel=0.04)
            m.tube('metal', [(-2.33 + i * 0.5, 0.68, -3.8), (-2.33 + i * 0.5, 1.0, -3.8), (-2.07 + i * 0.5, 1.0, -3.8), (-2.07 + i * 0.5, 0.68, -3.8)], 0.01, 6, (0.6, 0.6, 0.6))
    elif kind == 'arcade':
        for row, z in enumerate((-1.5, -3.2, -4.9)):
            for i in range(8 if row else 6):
                x = -3.2 + i * 0.9 + (0.5 if not row else 0)
                c = any_(GOODS)
                P = [(-0.4, 0), (0.35, 0), (0.35, 0.85), (0.42, 0.95), (0.18, 1.08), (0.06, 1.55), (0.3, 1.65), (0.3, 1.85), (-0.4, 1.85)]
                for s in (-1, 1):
                    v = [(x + s * 0.34, y, z + zz) for zz, y in P]
                    m.add('gloss', v, [tuple(range(9)), tuple(range(9))[::-1]], tint=c * 0.6)
                box('dark', x - 0.33, x + 0.33, 0, 0.85, z - 0.3, z + 0.32, (0.02, 0.02, 0.022))
                box('dark', x - 0.33, x + 0.33, 0.85, 1.8, z - 0.38, z + 0.05, (0.02, 0.02, 0.022))
                q = any_(GOODS)
                m.box('screen', 0.52, 0.42, 0.01, (x, 1.31, z + 0.13), np.array([[1, 0, 0], [0, 0.97, 0.24], [0, -0.24, 0.97]]), tint=q * 1.6 + 0.12)
                for k in range(7):
                    m.box('screen', 0.05 + 0.1 * r(), 0.03 + 0.05 * r(), 0.01, (x + (r() - 0.5) * 0.4, 1.31 + (r() - 0.5) * 0.3, z + 0.145), tint=any_(GOODS) * 3)
                m.box('screen', 0.62, 0.17, 0.02, (x, 1.75, z + 0.3), tint=c * 2.2 + 0.1)
                m.box('gloss', 0.6, 0.03, 0.26, (x, 1.0, z + 0.28), np.array([[1, 0, 0], [0, 0.95, 0.3], [0, -0.3, 0.95]]), tint=(0.05, 0.05, 0.06))
                for k in range(4):
                    m.lathe('screen', [(0.018, 0), (0.014, 0.012)], 8, (x + 0.03 + k * 0.06, 1.02, z + 0.29), tint=any_(GOODS) * 3)
                m.tube('metal', [(x - 0.17, 1.0, z + 0.3), (x - 0.17, 1.1, z + 0.31)], 0.008, 5, (0.7, 0.7, 0.7))
                m.lathe('gloss', [(0, -0.025), (0.025, 0), (0, 0.025)], 8, (x - 0.17, 1.12, z + 0.31), tint=(0.7, 0.03, 0.03))
        for k, c in enumerate(('#ff3fa0', '#3fd0ff', '#ffc83f')):
            m.tube('screen', [(-3.5, 2.5 + 0.12 * k, -DEEP + 0.1), (3.5, 2.5 + 0.12 * k, -DEEP + 0.1)], 0.018, 6, lin(c) * 4)
        for s, c in ((-1, '#8a4fff'), (1, '#ff5f3f')):
            m.tube('screen', [(s * 3.75, 2.6, -DEEP), (s * 3.75, 2.6, 0)], 0.018, 6, lin(c) * 4)
    elif kind in ('food', 'noodles'):
        counter(0, -4.0, 6.6)
        for i in range(4):
            x = -2.5 + i * 1.65
            m.box('screen', 1.5, 0.75, 0.03, (x, 2.35, -4.35), tint=lin('#f6ead0') * 0.9)
            for j in range(3):
                m.lathe('screen', [(0.12, 0), (0.12, 0.003)], 18, (x - 0.5 + j * 0.42, 2.43, -4.33), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]]), tint=lin(['#b8562a', '#d8a03a', '#7a9a3a'][j]))
                box('screen', x - 0.65 + j * 0.42, x - 0.38 + j * 0.42, 2.2, 2.225, -4.33, -4.328, (0.1, 0.05, 0.03))
                box('screen', x - 0.65 + j * 0.42, x - 0.45 + j * 0.42, 2.13, 2.15, -4.33, -4.328, lin('#c0392b'))
        for i in range(3):
            m.lathe('metal', [(0.2, 0), (0.21, 0.3), (0.2, 0.31)], 20, (-2.4 + i * 0.55, 1.03, -4.1), tint=(0.75, 0.74, 0.72))
        box('metal', -3.4, 3.4, 0.9, 0.95, -DEEP + 0.05, -DEEP + 0.7, (0.7, 0.7, 0.68))
        box('metal', -3.0, 3.0, 2.3, 2.9, -DEEP, -DEEP + 0.8, (0.6, 0.6, 0.58))
        run('pots', -3.2, 3.2, 0.95, -DEEP + 0.35)
        glass_case('loaves', 1.6, -3.75, 2.2, 1.3, 0.6, (0.7, 0.98))
        for x in (-2.4, 0, 2.4):
            for z in (-0.9, -2.3):
                table(x, z, 1.1, 0.7, 0.74, accent if (x + z) % 2 < 1 else None, mat='gloss')
                for s in (-1, 1):
                    chair(x - 0.27, z + s * 0.52, 0 if s < 0 else math.pi, GOODS[int(r() * 3)])
                    chair(x + 0.27, z + s * 0.52, 0 if s < 0 else math.pi, GOODS[int(r() * 3)])
                m.lathe('gloss', [(0.05, 0), (0.1, 0.06), (0.095, 0.06)], 16, (x + 0.2, 0.74, z), tint=(0.85, 0.83, 0.78))
                bottle(x - 0.05, 0.74, z, 0.9, GOODS[0])
            pendant(x, 2.0, -1.6, GOODS[0] if kind == 'noodles' else accent, 0.2)
    elif kind == 'home':
        m.box('cloth', 2.1, 0.42, 0.85, (-1.5, 0.28, -2.6), tint=FASHION[9], bevel=0.08)
        m.box('cloth', 2.1, 0.5, 0.24, (-1.5, 0.6, -2.95), tint=FASHION[9], bevel=0.08)
        for s in (-1, 1):
            m.box('cloth', 0.22, 0.6, 0.85, (-1.5 + s * 1.05, 0.35, -2.6), tint=FASHION[9], bevel=0.08)
            m.box('cloth', 0.42, 0.4, 0.16, (-1.5 + s * 0.6, 0.68, -2.72), Ry(s * 0.2), GOODS[int(r() * 5)], bevel=0.06)
        table(-1.5, -1.5, 1.1, 0.6, 0.4)
        table(2.0, -1.9, 1.8, 0.9, 0.75)
        for s in (-1, 1):
            chair(1.6, -1.9 + s * 0.7, 0 if s < 0 else math.pi, WOOD)
            chair(2.4, -1.9 + s * 0.7, 0 if s < 0 else math.pi, WOOD)
        shelves('pots', -3.2, 3.2, -DEEP, rows=(0.5, 0.95, 1.4, 1.85))
        shelves('folds', -DEEP + 0.4, -3.0, 0, side=1)
        for x, y in ((1.7, 1.9), (2.3, 1.75), (-1.5, 2.1)):
            pendant(x, y, -1.9, any_(FASHION), 0.24)
        for x in (-3.1, 0.4):
            plant(x, -2.9, 1.2)
        picture(-3.8, 1.7, -2.6, 1.6, 1.1, yaw=math.pi / 2)
        m.box('cloth', 2.8, 0.012, 2.0, (-1.5, 0.007, -1.9), tint=FASHION[4] * 0.8)
        run('pots', 1.3, 2.7, 0.75, -1.9, 0.5)
    elif kind == 'cinema':
        counter(0, -3.9, 5.6, front=GOODS[0])
        for i in range(5):
            picture(-2.8 + i * 1.4, 1.85, -DEEP + 0.05, 1.0, 1.45, True)
        for i in range(3):
            m.box('screen', 1.4, 0.32, 0.05, (-1.7 + i * 1.7, 2.75, -3.7), tint=(0.9, 0.45, 0.12))
            for j in range(3):
                box('dark', -2.25 + i * 1.7, -2.25 + i * 1.7 + 0.5 + 0.5 * r(), 2.66 + j * 0.08, 2.69 + j * 0.08, -3.672, -3.668, (0.02, 0.02, 0.02))
        m.box('clear', 0.8, 0.8, 0.6, (1.9, 1.45, -3.9), tint=(0.95, 0.95, 0.95))
        for i in range(260):
            m.lathe('paint', [(0, -0.022), (0.022, 0), (0, 0.022)], 5, (1.9 + (r() - 0.5) * 0.7, 1.08 + r() * 0.35, -3.9 + (r() - 0.5) * 0.5), tint=lin('#f0dc9a'))
        m.box('gloss', 0.9, 0.1, 0.7, (1.9, 1.9, -3.9), tint=GOODS[0])
        m.box('lamp', 0.7, 0.02, 0.5, (1.9, 1.83, -3.9), tint=(1, 0.8, 0.5))
        for x in np.arange(-2.4, 2.5, 1.2):
            for z in (-1.2, -2.4):
                m.lathe('metal', [(0.17, 0), (0.17, 0.02), (0.025, 0.03), (0.025, 0.95), (0.04, 1.0)], 14, (x, 0, z), tint=(0.85, 0.62, 0.25))
                if x < 2.3:
                    m.tube('cloth', [(x + 1.2 * t, 0.9 - 0.8 * t * (1 - t), z) for t in np.linspace(0, 1, 10)], 0.022, 7, lin('#8a1f22'))
        for i in range(40):
            m.lathe('lamp', [(0.0, -0.03), (0.03, 0), (0, 0.03)], 8, (-3.4 + i * 0.175, 2.95, -0.3), tint=(1, 0.7, 0.35))
    elif kind == 'grocer':
        for s in (-1, 1):
            shelves('cans', -DEEP + 0.4, -0.7, 0, rows=(0.3, 0.65, 1.0, 1.35, 1.7, 2.05), side=s, wood=False)
        shelves('cans', -3.2, 3.2, -DEEP, rows=(0.3, 0.65, 1.0, 1.35, 1.7, 2.05), wood=False)
        for x in (-1.8, 0.2, 2.1):
            for k in range(3):
                y, z = 0.55 + 0.16 * k, -1.2 - 0.36 * k
                m.box('narra_wood', 1.5, 0.12, 0.36, (x, y - 0.02, z), tint=WOOD * 1.7)
                run('fruit', x - 0.7, x + 0.7, y + 0.05, z - 0.09, 1.0)
            m.box('narra_wood', 1.5, 0.5, 1.1, (x, 0.25, -1.55), tint=WOOD * 1.2)
            m.box('paint', 0.5, 0.16, 0.02, (x, 0.35, -0.98), tint=(0.03, 0.04, 0.03))
            pendant(x, 2.0, -1.5, lin('#3f5a34'), 0.2)
        shelves('bottles', -1.6, 1.6, -3.4, rows=(0.35, 0.7, 1.05), top=1.35, wood=False)
    elif kind == 'flowers':
        for k in range(3):
            box('narra_wood', -3.2, 3.2, 0, 0.25 + 0.3 * k, -1.0 - 0.6 * (k + 1), -1.0 - 0.6 * k, WOOD * (1.6 - 0.2 * k))
            for i in range(13):
                x, z, y = -3.0 + i * 0.5, -1.3 - 0.6 * k, 0.25 + 0.3 * k
                m.lathe('metal', [(0.09, 0), (0.12, 0.28)], 14, (x, y, z), tint=(0.55, 0.57, 0.55))
                c = any_([lin(q) for q in ('#e8e2d8', '#d84a5a', '#e8a0b0', '#e8c83a', '#8a4aa0', '#e87a2a', '#c8202a')])
                for q in range(16):
                    a, t = r() * 6.28, 0.16 * math.sqrt(r())
                    p = (x + math.sin(a) * t, y + 0.42 + 0.14 * r() - t * 0.4, z + math.cos(a) * t)
                    m.lathe('cloth', [(0, -0.02), (0.035, 0.0), (0.028, 0.025), (0, 0.02)], 7, p, tint=c * (0.75 + 0.4 * r()))
                    m.tube('paint', [(x, y + 0.2, z), p], 0.004, 3, lin('#3f6a2a'))
        counter(1.5, -4.2, 2.6)
        for x in (-3.0, -2.2, -1.2, -0.3):
            plant(x, -4.6, 1.5)
        shelves('pots', -1.0, 3.2, -DEEP, rows=(1.3, 1.7, 2.1))
        for x in (-1.5, 1.5):
            pendant(x, 2.3, -2.5, WOOD, 0.24)
    elif kind == 'bakery':
        for x in (-1.8, 1.0):
            glass_case('loaves', x, -1.9, 2.6, 1.25, 0.7, (0.5, 0.72, 0.96))
        shelves('loaves', -3.2, 3.2, -DEEP, rows=(0.5, 0.85, 1.2, 1.55, 1.9), top=2.3)
        shelves('loaves', -DEEP + 0.5, -0.9, 0, rows=(0.5, 0.85, 1.2, 1.55, 1.9), side=-1)
        counter(2.9, -1.9, 1.1)
        for i in range(5):                                                   # cakes on stands
            x = -2.7 + i * 0.75
            m.lathe('gloss', [(0.1, 0), (0.02, 0.02), (0.02, 0.12), (0.17, 0.13), (0.17, 0.14)], 18, (x, 1.27, -1.9), tint=(0.85, 0.84, 0.8))
            c = [lin('#f0e2c8'), lin('#5a2f1c'), lin('#e8a8a8'), lin('#d8e0b8')][i % 4]
            m.lathe('paint', [(0.13, 0.14), (0.135, 0.17), (0.135, 0.25), (0.12, 0.265)], 22, (x, 1.27, -1.9), tint=c)
            for q in range(8):
                m.lathe('gloss', [(0, 0), (0.016, 0.012), (0, 0.03)], 7, (x + math.sin(q * 0.785) * 0.1, 1.535, -1.9 + math.cos(q * 0.785) * 0.1), tint=lin('#b8202a'))
        for x in (-2, 0, 2):
            pendant(x, 2.1, -1.9, lin('#c8a060'), 0.18)
    elif kind == 'repair':
        counter(0, -2.2, 6.2)
        shelves('shoes', -3.3, 3.3, -DEEP, rows=(0.4, 0.75, 1.1, 1.45, 1.8, 2.15), deep=0.4, glow=False)
        shelves('shoes', -DEEP + 0.4, -2.8, 0, rows=(0.4, 0.75, 1.1, 1.45, 1.8), side=-1, glow=False)
        for i in range(5):
            shoe(-2.4 + 0.5 * i, 1.05, -2.1, 0.5 * r(), GOODS[5 if i % 2 else 8])
        m.box('paint', 0.5, 0.35, 0.35, (1.3, 1.22, -2.2), tint=lin('#4a5a4a'), bevel=0.03)        # stitching machine
        m.lathe('metal', [(0.16, 0), (0.16, 0.03)], 18, (1.6, 1.3, -2.2), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]]), tint=(0.5, 0.5, 0.5))
        for i in range(9):
            bottle(2.1 + 0.1 * i, 1.05, -2.3, 0.7, GOODS[(i * 3) % 6])
        for i in range(14):
            m.box('cloth', 0.12, 0.3, 0.02, (-2.8 + i * 0.42, 2.45, -2.6), tint=[GOODS[5], GOODS[8], GOODS[0]][i % 3])
        words('REPAIR', -1.9, 0.55, -1.83, 0.26, lin('#f0dca0'), 'paint', 2.2)
    elif kind == 'barber':
        for i in range(3):
            x = -2.2 + i * 2.2
            m.box('gloss', 1.3, 1.1, 0.03, (x, 1.75, -DEEP + 0.04), tint=(0.6, 0.62, 0.62))
            m.box('metal', 1.2, 1.0, 0.03, (x, 1.75, -DEEP + 0.05), tint=(0.9, 0.9, 0.9))
            for q in range(7):
                m.lathe('lamp', [(0, -0.035), (0.035, 0), (0, 0.035)], 10, (x - 0.55 + q * 0.183, 2.36, -DEEP + 0.1), tint=(1, 0.8, 0.5))
            box('gloss', x - 0.75, x + 0.75, 0.85, 0.9, -DEEP, -DEEP + 0.42, (0.8, 0.78, 0.74))
            for q in range(6):
                bottle(x - 0.6 + q * 0.12, 0.9, -DEEP + 0.2, 1.1)
            m.push(x, 0, -3.3, math.pi + 0.35 * (i - 1))                     # the chair
            m.lathe('metal', [(0.32, 0), (0.3, 0.05), (0.07, 0.09), (0.07, 0.45)], 20, tint=(0.8, 0.8, 0.8))
            c = lin('#8a2a22')
            m.box('gloss', 0.55, 0.14, 0.55, (0, 0.55, 0), tint=c, bevel=0.05)
            m.box('gloss', 0.5, 0.65, 0.13, (0, 0.95, -0.28), tint=c, bevel=0.05)
            m.box('gloss', 0.26, 0.16, 0.1, (0, 1.4, -0.3), tint=c, bevel=0.04)
            for s in (-1, 1):
                m.box('metal', 0.07, 0.05, 0.45, (s * 0.33, 0.78, 0), tint=(0.85, 0.85, 0.85), bevel=0.02)
                m.box('metal', 0.03, 0.25, 0.03, (s * 0.33, 0.65, 0.05), tint=(0.8, 0.8, 0.8))
            m.box('metal', 0.4, 0.03, 0.25, (0, 0.2, 0.45), tint=(0.75, 0.75, 0.75), bevel=0.01)
            m.pop()
        for s in (-1, 1):                                                    # poles that used to turn
            m.lathe('gloss', [(0.09, 1.2), (0.09, 2.1)], 20, (s * 3.1, 0, -0.35), tint=(0.85, 0.83, 0.8))
            for q in range(3):
                P = [(s * 3.1 + math.sin(a * 5 + q * 2.09) * 0.093, 1.2 + 0.9 * a, -0.35 + math.cos(a * 5 + q * 2.09) * 0.093) for a in np.linspace(0, 1, 30)]
                m.tube('gloss', P, 0.022, 5, lin(['#b8202a', '#24539a', '#b8202a'][q]))
            m.lathe('metal', [(0.11, 2.1), (0.1, 2.2), (0, 2.28)], 18, (s * 3.1, 0, -0.35), tint=(0.8, 0.8, 0.8))
            m.lathe('metal', [(0.1, 1.1), (0.11, 1.2)], 18, (s * 3.1, 0, -0.35), tint=(0.8, 0.8, 0.8))
        for i in range(4):
            chair(-1.8 + i * 0.62, -0.9, math.pi, lin('#c8602a'))
    elif kind == 'records':
        for x in (-2.1, 0, 2.1):
            for z in (-1.6, -3.2):
                m.box('narra_wood', 1.7, 0.75, 0.9, (x, 0.375, z), tint=WOOD * 1.7, bevel=0.01)
                for a in range(4):
                    for b in range(9):
                        m.box('paint', 0.34, 0.3, 0.008, (x - 0.6 + a * 0.4, 0.86 + 0.02 * r(), z + 0.36 - b * 0.085), np.array([[1, 0, 0], [0, 0.94, 0.34], [0, -0.34, 0.94]]).T, any_(GOODS) * (0.5 + 0.7 * r()))
        shelves('records', -3.3, 3.3, -DEEP, rows=(0.55, 0.95, 1.35, 1.75, 2.15), deep=0.2, glow=False)
        for s in (-1, 1):
            shelves('records', -DEEP + 0.4, -0.6, 0, rows=(0.95, 1.35, 1.75, 2.15), deep=0.16, side=s, glow=False)
        for i in range(9):
            x = -3 + i * 0.75
            m.lathe('dark', [(0.15, 0), (0.15, 0.006)], 24, (x, 2.75, -1.2), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]]), tint=(0.012, 0.012, 0.012))
            m.lathe('paint', [(0.05, 0), (0.05, 0.009)], 18, (x, 2.75, -1.2), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]]), tint=any_(GOODS))
            m.tube('dark', [(x, 2.9, -1.2), (x, top, -1.2)], 0.004, 4, (0.1, 0.1, 0.1))
    elif kind in ('uniforms', 'fabrics'):
        if kind == 'uniforms':
            FASHION[:] = [lin(c) for c in ('#e8e6e0', '#24365a', '#e8e6e0', '#7a2a2a', '#3a5a3a', '#e8e6e0')]
            shelves('folds', -3.3, 3.3, -DEEP, rows=(0.4, 0.8, 1.2, 1.6, 2.0), glow=False)
            for z in (-2.0, -3.4):
                rack(-1.8, z, 2.6)
                rack(1.6, z, 2.6)
            for x in (-2.6, -1.3, 1.3, 2.6):
                mannequin(x, -0.6, 0.0)
        else:
            shelves('cloth', -3.3, 3.3, -DEEP, rows=(0.3, 0.95, 1.6, 2.25), top=2.85, glow=False)
            for s in (-1, 1):
                shelves('cloth', -DEEP + 0.4, -0.7, 0, rows=(0.3, 0.95, 1.6, 2.25), top=2.85, side=s, glow=False)
            for x in (-1.6, 1.6):
                table(x, -2.0, 2.4, 1.1, 0.85, legs=False)
                for i in range(9):
                    m.lathe('cloth', [(0.07, -0.5), (0.07, 0.5)], 12, (x - 0.95 + i * 0.23, 0.92 + (0.12 if i % 2 else 0), -2.0), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]]), tint=any_(GOODS + FASHION))
    elif kind == 'keys':
        counter(0, -1.7, 6.0)
        box('narra_wood', -3.4, 3.4, 0.9, 2.8, -DEEP + 2.0, -DEEP + 2.05, WOOD * 1.3)
        for j in range(9):
            for i in range(46):
                x, y = -3.25 + i * 0.143, 1.05 + j * 0.195
                c = (0.85, 0.65, 0.3) if (i // 5 + j) % 3 else (0.75, 0.75, 0.74)
                m.box('metal', 0.012, 0.07, 0.006, (x, y, -DEEP + 2.08), tint=c)
                m.lathe('metal', [(0.018, 0), (0.018, 0.006)], 8, (x, y + 0.045, -DEEP + 2.076), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]]), tint=c)
        for x in (-1.8, 0.2):
            m.box('paint', 0.5, 0.28, 0.35, (x, 1.18, -1.7), tint=lin('#3a5a78'), bevel=0.03)
            m.lathe('metal', [(0.07, 0), (0.07, 0.1)], 14, (x + 0.28, 1.25, -1.7), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]]), tint=(0.7, 0.7, 0.7))
            m.lathe('lamp', [(0, -0.05), (0.05, 0), (0, 0.05)], 10, (x, 1.62, -1.65), tint=(1, 0.8, 0.5))
        for i in range(12):
            m.lathe('metal', [(0.035, 0), (0.035, 0.05)], 10, (1.0 + i * 0.16, 1.05, -1.6), tint=(0.8, 0.62, 0.28))
        k = lin('#e0a82c')
        m.lathe('screen', [(0.28, 0), (0.28, 0.05)], 24, (-2.2, 2.45, -0.7), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]]), tint=k)
        box('screen', -1.95, -0.6, 2.38, 2.52, -0.72, -0.68, k)
        box('screen', -0.95, -0.82, 2.18, 2.4, -0.72, -0.68, k)
        box('screen', -0.72, -0.6, 2.18, 2.4, -0.72, -0.68, k)
    elif kind == 'pawn':
        counter(0, -2.6, 6.8, 1.1)
        for i in range(24):                                                  # bars over the counter
            m.tube('metal', [(-3.4 + i * 0.296, 1.12, -2.45), (-3.4 + i * 0.296, 2.75, -2.45)], 0.012, 6, (0.75, 0.6, 0.3))
        for y in (1.7, 2.3, 2.75):
            m.box('metal', 6.9, 0.04, 0.03, (0, y, -2.45), tint=(0.75, 0.6, 0.3))
        shelves('toys', -3.3, 3.3, -DEEP, rows=(0.5, 0.95, 1.4, 1.85), glow=False)
        for x in (-2.2, 0, 2.2):
            glass_case('pots', x, -1.0, 1.7)
        m.lathe('metal', [(0.3, 0), (0.05, 0.05), (0.03, 0.5)], 16, (-1.5, 1.12, -2.6), tint=(0.85, 0.65, 0.3))
        picture(0, 2.6, -DEEP + 0.4, 2.2, 0.5)
    elif kind == 'shut':
        n = 34
        v = [(x, H * j / (2 * n), -0.12 + (0.025 if j % 2 else 0)) for j in range(2 * n + 1) for x in (-W / 2 - 0.4, W / 2 + 0.4)]
        c = np.repeat([lin('#8a8478') * (0.5 + 0.5 * min(1, j / 14)) for j in range(2 * n + 1)], 2, 0)
        f = [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(2 * n)]
        m.add('paint', v, f, tint=c)
        for i in range(6):
            m.box('paint', 0.3 + 0.2 * r(), 0.4, 0.004, (-2.4 + i * 0.9 + 0.2 * r(), 1.3 + 0.3 * r(), -0.06), si._turn_y(0), tint=any_(GOODS) * 0.4 + 0.3)
        m.box('metal', 0.16, 0.12, 0.06, (0, 0.15, -0.05), tint=(0.7, 0.6, 0.3))
        l = bpy.data.lights.new('front', 'AREA')
        l.energy, l.size, l.size_y, l.shape = 60, 6, 0.6, 'RECTANGLE'
        o = bpy.data.objects.new('front', l)
        o.location, o.rotation_euler = (0, -1.8, 3.4), (math.radians(35), 0, 0)
        bpy.context.scene.collection.objects.link(o)

    # tags and tickets on the glass side
    m.objects('shop')
    si.material = old
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.samples, s.cycles.use_denoising, s.cycles.max_bounces, s.cycles.sample_clamp_indirect = samples, True, 5, 3.0
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1024, 432, 100
    s.view_settings.view_transform = 'AgX'
    s.view_settings.look = 'AgX - Medium High Contrast'
    s.view_settings.exposure = 0.4 if not dark else 0.8
    s.render.image_settings.file_format = 'PNG'
    s.world = bpy.data.worlds.new('w')
    s.world.use_nodes = True
    s.world.node_tree.nodes['Background'].inputs[0].default_value = (0.8, 0.85, 0.9, 1)
    s.world.node_tree.nodes['Background'].inputs[1].default_value = 0.10
    if not dark:
        for z in (-1.0, -3.0, -4.7):
            l = bpy.data.lights.new('a', 'AREA')
            l.energy, l.size, l.size_y, l.shape, l.color = 75, 6.2, 0.7, 'RECTANGLE', S['lamp']
            o = bpy.data.objects.new('a', l)
            o.location = (0, -z, top - 0.14)
            s.collection.objects.link(o)
    cam = bpy.data.cameras.new('c')
    d = 6.5
    cam.sensor_width, cam.lens = 36.0, 36.0 * d / W
    eye = 1.62
    cam.shift_y = (H / 2 - eye) / W
    o = bpy.data.objects.new('c', cam)
    o.location, o.rotation_euler = (0, -d, eye), (math.pi / 2, 0, 0)
    s.collection.objects.link(o)
    s.camera = o
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    a = sys.argv
    if a[1] == 'room':
        room(a[2], a[3], a[4], int(a[5]) if len(a) > 5 else 40)
    elif a[1] == 'rooms':
        os.makedirs(a[3], exist_ok=True)
        for k in ROOMS[a[2]]:
            f = os.path.join(a[3], f'{a[2]}_{k}.png')
            if not os.path.exists(f):
                room(k, a[2], f)
                print('ROOM', k, flush=True)
        print('ALL', flush=True)
    else:
        import mall_signs
        mall_signs.sheet(a[2], a[3])
