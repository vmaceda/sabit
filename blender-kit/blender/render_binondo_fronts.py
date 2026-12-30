"""Shop interiors and windows for Binondo's streets, modelled here and rendered straight on, one picture each.

    SABIT_FONTS=<folder with NotoSerifTC_900Black.ttf> python blender/render_binondo_fronts.py <folder> glyphs      (needs Pillow as well)
    python blender/render_binondo_fronts.py <folder> shop|window [first] [last]          (SABIT_ENGLISH=1: without the Chinese lettering)

Then `generate_binondo_textures.py textures shop_front window_wall` (SABIT_FRONTS=<folder>) puts them together as two texture sets.
Everything is made of plain shapes built below: no photographs, no brands. Metres, Z up; the opening lies in the plane y = 0, the room behind it.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

R = random.Random(1)
MATS = {}
W, H, D = 2.7, 2.7, 3.2


def mat(col, rough=0.6, metal=0.0, glow=0.0, clear=0.0):
    key = (tuple(col), rough, metal, glow, clear)
    if key not in MATS:
        m = MATS[key] = bpy.data.materials.new('m')
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        b.inputs['Base Color'].default_value = (*col, 1)
        b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value = rough, metal
        b.inputs['Transmission Weight'].default_value = clear
        if glow:
            b.inputs['Emission Color'].default_value, b.inputs['Emission Strength'].default_value = (*col, 1), glow
    return MATS[key]


def hexc(s):
    v = [int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v)


def _mesh(name):
    if name not in bpy.data.meshes:
        if name == 'cube':
            bpy.ops.mesh.primitive_cube_add(size=1)
        elif name == 'can':
            bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=1, vertices=20)
        elif name == 'ball':
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, segments=20, ring_count=12)
        elif name == 'hoop':
            bpy.ops.mesh.primitive_torus_add(major_radius=0.46, minor_radius=0.022, major_segments=28, minor_segments=6)
        elif name == 'ring':
            bpy.ops.mesh.primitive_torus_add(major_radius=0.4, minor_radius=0.1, major_segments=20, minor_segments=8)
        o = bpy.context.object
        for p in o.data.polygons:
            p.use_smooth = name in ('ball', 'ring', 'hoop') or name == 'can' and len(p.vertices) == 4
        o.data.name = name
        bpy.data.objects.remove(o)
    return bpy.data.meshes[name]


def put(kind, at, size, m, turn=(0, 0, 0)):
    o = bpy.data.objects.new(kind, _mesh(kind).copy() if not _mesh(kind).materials else _mesh(kind))
    if not o.data.materials:
        o.data.materials.append(m)
    o.location, o.scale, o.rotation_euler = at, size, turn
    o.material_slots[0].link = 'OBJECT'
    o.material_slots[0].material = m
    bpy.context.scene.collection.objects.link(o)
    return o


box = lambda at, size, m, turn=(0, 0, 0): put('cube', at, size, m, turn)
can = lambda at, r, h, m, turn=(0, 0, 0): put('can', at, (2 * r, 2 * r, h), m, turn)
ball = lambda at, r, m, sz=1.0: put('ball', at, (2 * r, 2 * r, 2 * r * sz), m)


def _glyph(ch, m):
    """A material that shows one character of the glyph sheet (see glyph_sheet), clear all round it."""
    key = ('glyph', ch, m.name)
    if key not in MATS:
        q = MATS[key] = m.copy()
        nt = q.node_tree
        img, bsdf = nt.nodes.new('ShaderNodeTexImage'), next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        img.image = bpy.data.images.load(os.path.join(sys.argv[1], 'glyphs', f'{ord(ch):x}.png'), check_existing=True)
        img.image.colorspace_settings.name = 'Non-Color'
        nt.links.new(img.outputs['Color'], bsdf.inputs['Alpha'])
    return MATS[key]


ENGLISH = {'請勿停車': 'NO PARKING', '休息': 'CLOSED', '出租': 'FOR RENT'}


def words(text, at, size, m, turn=(math.pi / 2, 0, 0), down=False):
    if os.environ.get('SABIT_ENGLISH'):                           # the same shops for streets outside Chinatown: plain notices only
        if text in ENGLISH:
            q = bpy.data.curves.new('t', 'FONT')
            q.body, q.align_x, q.align_y, q.size = ENGLISH[text], 'CENTER', 'CENTER', size * (0.68 if len(ENGLISH[text]) > 6 else 0.8)
            q.materials.append(m)
            o = bpy.data.objects.new('t', q)
            o.location, o.rotation_euler = at, turn
            bpy.context.scene.collection.objects.link(o)
        return
    if 'sheet' not in bpy.data.meshes:
        q = bpy.data.meshes.new('sheet')
        q.from_pydata([(-0.5, -0.5, 0), (0.5, -0.5, 0), (0.5, 0.5, 0), (-0.5, 0.5, 0)], [], [(0, 1, 2, 3)])
        for l, uv in zip(q.uv_layers.new().data, ((0, 0), (1, 0), (1, 1), (0, 1))):
            l.uv = uv
        q.materials.append(None)
    for n, ch in enumerate(text):
        o = bpy.data.objects.new('t', bpy.data.meshes['sheet'])
        off = (n - (len(text) - 1) / 2) * size * 1.08
        o.location = Vector(at) + (Vector((0, 0, -off)) if down else Vector((off, 0, 0)))
        o.rotation_euler, o.scale = turn, (size, size, size)
        o.material_slots[0].link = 'OBJECT'
        o.material_slots[0].material = _glyph(ch, m)
        bpy.context.scene.collection.objects.link(o)


def light(at, size, power, col=(1, 0.9, 0.75), turn=(0, 0, 0)):
    q = bpy.data.lights.new('l', 'AREA')
    q.shape, q.size, q.size_y, q.energy, q.color = 'RECTANGLE', size[0], size[1], power, col
    o = bpy.data.objects.new('l', q)
    o.location, o.rotation_euler = at, turn
    bpy.context.scene.collection.objects.link(o)


WOOD, DARKWOOD, STEEL, GOLD = mat((0.22, 0.10, 0.045), 0.5), mat((0.07, 0.03, 0.015), 0.45), mat((0.55, 0.56, 0.57), 0.35, 1), mat((0.9, 0.55, 0.14), 0.25, 1)
REDP, CREAM = mat((0.55, 0.025, 0.018), 0.55), mat((0.75, 0.68, 0.52), 0.7)
GOODS = ['#c8261c', '#e3b32a', '#1f6f4f', '#2456a0', '#efe7d2', '#d9722a', '#8c1a3a', '#3b9aa0', '#f0d24a', '#7a4a24', '#ffffff', '#5a2a74']


def room(wall, floor=(0.32, 0.30, 0.27), glow=1.0, col=(1, 0.90, 0.74)):
    w = mat(wall, 0.8)
    box((0, D, H / 2), (W, 0.05, H), w)
    for s in (-1, 1):
        box((s * (W / 2 + 0.025), D / 2, H / 2), (0.05, D, H), w)
    box((0, D / 2, -0.025), (W, D, 0.05), mat(floor, 0.25))
    for k in range(9):                                            # joints of the floor tiles
        box((-W / 2 + k * 0.33, D / 2, 0.001), (0.006, D, 0.002), mat((0.1, 0.09, 0.08)))
        box((0, k * 0.36, 0.001), (W, 0.006, 0.002), mat((0.1, 0.09, 0.08)))
    box((0, D / 2, H + 0.025), (W, D, 0.05), mat((0.6, 0.58, 0.53)))
    for x in (-0.62, 0.62):
        box((x, 1.6, H - 0.05), (0.07, 1.25, 0.05), mat((1, 0.95, 0.86), 0.4, 0, 9 * glow))
        light((x, 1.6, H - 0.09), (0.1, 1.25), 26 * glow, col)
    light((0, 0.35, H - 0.05), (W * 0.9, 0.2), 15 * glow, col)


def shelves(x0, x1, z0, z1, n, y, fill, deep=0.32, side=0, frame=WOOD):
    """A rack; side -1 or 1 puts it along that wall, running backwards from x0 to x1."""
    def P(a, d, z):
        return (a, y - d, z) if not side else (side * (W / 2 - d), a, z)

    def B(a, d, z, w, dd, h, m):
        box(P(a, d, z), (w, dd, h) if not side else (dd, w, h), m)
    mid = (x0 + x1) / 2
    for k in range(n + 1):
        B(mid, deep / 2, z0 + (z1 - z0) * k / n, x1 - x0, deep, 0.025, frame)
    for a in (x0, mid, x1):
        B(a, deep / 2, (z0 + z1) / 2, 0.03, deep, z1 - z0, frame)
    for k in range(n):
        a, z, room_ = x0 + 0.05, z0 + (z1 - z0) * k / n + 0.015, (z1 - z0) / n - 0.05
        while a < x1 - 0.06:
            a += fill(P, a, deep * 0.62, z, room_, k)


def packets(P, a, d, z, h, k, tones=None):
    w = R.uniform(0.07, 0.15)
    c = mat(hexc(R.choice(tones or GOODS)), 0.4)
    t = h * R.uniform(0.6, 0.98)
    p = P(a + w / 2, d, z + t / 2)
    o = box(p, (w * 0.94, 0.16, t) if P(0, 1, 0)[1] != 0 else (0.16, w * 0.94, t), c)
    o.rotation_euler.z = R.uniform(-0.06, 0.06)
    return w


def jars(P, a, d, z, h, k, tones=None):
    r = min(0.062, h * 0.36)
    c = mat(hexc(R.choice(tones or ['#7a4a24', '#c98a2e', '#5b2a14', '#e8dcc0', '#8f3018', '#3f5a2a'])), 0.12)
    can(P(a + r, d, z + h * 0.40), r, h * 0.78, c)
    can(P(a + r, d, z + h * 0.84), r * 0.92, h * 0.12, mat(hexc('#b3201a'), 0.4))
    return r * 2.15


def counter(y=0.55, w=2.3, h=0.98, goods=None, base=WOOD, x=0.0):
    """A glass case on a base, lit inside."""
    box((x, y + 0.25, 0.25), (w, 0.5, 0.5), base)
    for z in (0.52, 0.76, h):
        box((x, y + 0.25, z), (w, 0.5, 0.018), mat((0.6, 0.62, 0.62), 0.2, 1) if z < h else mat((0.75, 0.86, 0.84), 0.05))
    for s in (-1, 0, 1):
        for q in (0.0, 0.5):
            box((x + s * w / 2, y + q, (0.5 + h) / 2), (0.022, 0.022, h - 0.5), STEEL)
    light((x, y + 0.08, h - 0.03), (w * 0.9, 0.04), 5)
    if goods:
        for z in (0.535, 0.775):
            a = x - w / 2 + 0.08
            while a < x + w / 2 - 0.1:
                a += goods(a, y + 0.12, z)


def strips(texts, y, z, x0, step, size=0.105):
    for n, t in enumerate(texts):
        x = x0 + n * step
        box((x, y, z), (size * 1.5, 0.006, size * 1.2 * len(t) + 0.06), REDP)
        words(t, (x, y - 0.006, z), size, mat((0.95, 0.75, 0.25), 0.4), down=True)


def paper_lantern(at, r):
    ball(at, r, mat((0.9, 0.05, 0.02), 0.5, 0, 1.6), 0.82)
    for s in (-1, 1):
        can((at[0], at[1], at[2] + s * r * 0.78), r * 0.42, r * 0.14, GOLD)
    can((at[0], at[1], at[2] - r * 1.35), r * 0.10, r * 0.9, REDP)


def duck(at):
    m = mat((0.33, 0.075, 0.018), 0.16)
    ball(at, 0.085, m, 1.5)
    ball((at[0], at[1], at[2] + 0.17), 0.035, m, 2.2)
    can((at[0], at[1], at[2] + 0.28), 0.004, 0.12, STEEL)
    for s in (-1, 1):
        ball((at[0] + s * 0.05, at[1], at[2] - 0.15), 0.024, m, 2.4)


# ------------------------------------------------------------------ twelve shops and four closed fronts
def shop(n):
    if n == 0:                                                    # medicine hall: a wall of drawers, jars on top
        room((0.36, 0.24, 0.13))
        for i in range(11):
            for k in range(7):
                p = (-1.2 + i * 0.24, D - 0.16, 0.95 + k * 0.17)
                box(p, (0.225, 0.2, 0.155), WOOD)
                can((p[0], p[1] - 0.115, p[2]), 0.014, 0.03, GOLD, (math.pi / 2, 0, 0))
        shelves(-1.25, 1.25, 2.18, 2.55, 1, D - 0.05, jars)
        for s in (-1, 1):
            shelves(0.9, 2.9, 0.9, 2.4, 4, 0, jars, side=s)
        counter(0.6, 2.2, goods=lambda a, y, z: (can((a + 0.04, y, z + 0.06), 0.04, 0.12, mat(hexc(R.choice(['#8f3018', '#e8dcc0', '#c98a2e'])), 0.2)), 0.1)[1])
        words('藥', (0, 0.585, 0.26), 0.3, GOLD)
    elif n == 1:                                                  # jeweller: red velvet and gold
        room((0.42, 0.02, 0.03), (0.5, 0.45, 0.4), 1.25)
        for i in range(6):
            for k in range(3):
                p = (-1.05 + i * 0.42, D - 0.10, 1.25 + k * 0.42)
                box(p, (0.36, 0.05, 0.36), mat((0.75, 0.72, 0.66), 0.8))
                for q in range(5):
                    a = math.pi * (0.15 + 0.7 * q / 4)
                    ball((p[0] + 0.12 * math.cos(a), p[1] - 0.04, p[2] + 0.07 - 0.15 * math.sin(a)), 0.018, GOLD)
        words('金玉滿堂', (0, D - 0.07, 2.47), 0.24, GOLD)

        def gold(a, y, z):
            box((a + 0.06, y, z + 0.02), (0.11, 0.12, 0.03), REDP)
            put('ring', (a + 0.06, y - 0.01, z + 0.065), (0.09, 0.09, 0.09), GOLD, (math.pi / 2 - 0.5, 0, 0))
            return 0.135
        counter(0.35, 2.5, 1.02, gold, mat((0.5, 0.45, 0.38), 0.3))
        light((0, 0.3, 2.3), (2, 0.1), 14, (1, 0.85, 0.6), (0.5, 0, 0))
    elif n == 2:                                                  # bakery: round cakes in rows, red boxes
        room((0.62, 0.52, 0.34))
        red = ['#b3201a', '#d8402a', '#e8b52c', '#f2e6c4']
        shelves(-1.25, 1.25, 1.0, 2.5, 4, D - 0.05, lambda *a: packets(*a, tones=red))
        for s in (-1, 1):
            shelves(0.9, 2.9, 0.3, 2.3, 5, 0, lambda *a: packets(*a, tones=red), side=s)

        def cakes(a, y, z):
            for q in range(2):
                for r in range(3):
                    can((a + 0.05, y + q * 0.12, z + 0.022 + r * 0.04), 0.046, 0.038, mat(hexc(R.choice(['#c98a3a', '#e0b060', '#a8642a'])), 0.45))
            return 0.108
        counter(0.4, 2.5, 1.02, cakes, mat((0.6, 0.55, 0.45), 0.3))
        strips(['杏仁餅', '綠豆餅', '老婆餅'], D - 0.45, 2.2, -0.5, 0.5)
    elif n == 3:                                                  # roast ducks hang in the window, tables behind
        room((0.45, 0.52, 0.42), (0.45, 0.42, 0.36))
        strips(['牛肉麵', '雲吞麵', '燒鴨飯', '炒河粉', '豆腐湯'], D - 0.04, 1.95, -1.0, 0.5, 0.15)
        for x, y in ((-0.7, 2.2), (0.75, 2.4)):
            can((x, y, 0.74), 0.45, 0.04, mat((0.6, 0.08, 0.04), 0.3))
            can((x, y, 0.37), 0.05, 0.74, STEEL)
            for q in range(4):
                can((x + 0.62 * math.cos(q * 1.57 + 0.5), y + 0.62 * math.sin(q * 1.57 + 0.5), 0.23), 0.15, 0.46, mat(hexc(['#b3201a', '#2456a0'][q % 2]), 0.4))
        box((-0.55, 0.35, 0.45), (1.5, 0.6, 0.9), STEEL)
        box((-0.55, 0.35, 1.98), (1.5, 0.04, 0.03), STEEL)
        for k in range(8):
            duck((-1.18 + k * 0.18, 0.35, 1.62 + 0.02 * (k % 2)))
        for k in range(3):
            can((-1.0 + k * 0.42, 0.35, 0.99), 0.16, 0.18, STEEL)
        light((-0.55, 0.15, 2.2), (1.4, 0.08), 22, (1, 0.72, 0.42), (0.25, 0, 0))
    elif n == 4:                                                  # grocery: packed to the ceiling
        room((0.55, 0.55, 0.48))
        shelves(-1.25, 1.25, 0.2, 2.5, 7, D - 0.05, packets)
        for s in (-1, 1):
            shelves(0.3, 2.9, 0.2, 2.5, 7, 0, packets, side=s, frame=STEEL)
        for k in range(5):                                        # open sacks along the front
            x = -1.0 + k * 0.42
            can((x, 0.38, 0.24), 0.19, 0.48, mat((0.62, 0.5, 0.33), 0.95))
            ball((x, 0.38, 0.47), 0.175, mat(hexc(R.choice(['#efe7d2', '#7a3a1c', '#d8b24a', '#4c6a2c'])), 0.8), 0.45)
        for k in range(9):
            box((-1.1 + k * 0.275, 0.25, 2.42), (0.16, 0.05, 0.32), mat(hexc(R.choice(GOODS)), 0.3))
    elif n == 5:                                                  # lanterns and knots
        room((0.5, 0.06, 0.04))
        for k in range(26):
            paper_lantern((R.uniform(-1.15, 1.15), R.uniform(0.5, 2.8), R.uniform(1.65, 2.5)), R.uniform(0.09, 0.18))
        for i in range(5):
            for k in range(3):
                p = (-1.0 + i * 0.5, D - 0.05, 0.6 + k * 0.45)
                box(p, (0.28, 0.02, 0.28), mat((0.7, 0.03, 0.02), 0.4), (0, math.pi / 4, 0))
                words('福春喜吉安'[(i + k) % 5], (p[0], p[1] - 0.02, p[2]), 0.19, GOLD)
        counter(0.55, 2.2, goods=lambda a, y, z: (box((a + 0.05, y, z + 0.06), (0.09, 0.08, 0.12), mat(hexc(R.choice(['#b3201a', '#e3b32a'])), 0.4)), 0.11)[1])
    elif n == 6:                                                  # cloth: rolls on end and on racks
        room((0.6, 0.56, 0.5))
        tones = ['#c8261c', '#e3b32a', '#1f6f4f', '#2456a0', '#8c1a3a', '#3b9aa0', '#d06a9a', '#efe7d2', '#5a2a74', '#e08a3a']
        for k in range(17):
            can((-1.2 + k * 0.15, D - 0.2, 1.0 + 0.1 * (k % 3)), 0.068, 1.5, mat(hexc(tones[k % 10]), 0.75))
        for s in (-1, 1):
            for i in range(9):
                for k in range(8):
                    can((s * (W / 2 - 0.3), 0.8 + i * 0.24, 0.3 + k * 0.17), 0.075, 0.55, mat(hexc(R.choice(tones)), 0.75), (0, math.pi / 2, 0))
        box((0, 1.1, 0.42), (1.3, 0.7, 0.84), WOOD)
        for k in range(6):
            box((-0.45 + 0.18 * k, 1.05, 0.88 + 0.02 * (k % 3)), (0.17, 0.5, 0.08), mat(hexc(tones[(k * 3) % 10]), 0.8))
    elif n == 7:                                                  # hardware
        room((0.42, 0.44, 0.42), glow=0.9)
        box((0, D - 0.05, 1.7), (2.5, 0.03, 1.5), mat((0.40, 0.27, 0.15), 0.8))
        for k in range(40):
            x, z = R.uniform(-1.15, 1.15), R.uniform(1.1, 2.35)
            box((x, D - 0.09, z), (0.03, 0.03, R.uniform(0.12, 0.3)), R.choice([STEEL, REDP, mat(hexc('#e3b32a'), 0.4)]), (0, R.uniform(-0.5, 0.5), 0))
            box((x, D - 0.10, z + 0.1), (0.1, 0.03, 0.035), STEEL)
        for s in (-1, 1):
            shelves(0.6, 2.9, 0.2, 2.4, 6, 0, lambda *a: packets(*a, tones=['#2456a0', '#d9722a', '#888888', '#e3b32a', '#555555']), side=s, frame=STEEL)
        for k in range(6):
            for q in range(2 + k % 3):
                can((-1.0 + k * 0.4, 0.5, 0.14 + q * 0.12), 0.15, 0.22, mat(hexc(['#2456a0', '#c8261c', '#1f6f4f'][k % 3]), 0.35))
        for k in range(5):
            put('ring', (-0.9 + k * 0.45, 0.45, 2.2), (0.36, 0.36, 0.5), mat(hexc(['#e3b32a', '#222222', '#c8261c', '#2456a0', '#dddddd'][k]), 0.4), (math.pi / 2, 0, 0))
    elif n == 8:                                                  # tea: tins on dark wood
        room((0.10, 0.055, 0.03), (0.16, 0.10, 0.06), 0.9)
        tins = ['#1f4a33', '#b08a3a', '#7c1a14', '#20304a', '#c9b98a']
        shelves(-1.25, 1.25, 0.8, 2.55, 6, D - 0.05, lambda *a: jars(*a, tones=tins), frame=DARKWOOD)
        for s in (-1, 1):
            shelves(0.8, 2.9, 0.5, 2.4, 6, 0, lambda *a: jars(*a, tones=tins), side=s, frame=DARKWOOD)
        box((0, 1.2, 0.38), (1.7, 0.7, 0.08), WOOD)
        for s in (-0.7, 0.7):
            box((s, 1.2, 0.18), (0.1, 0.6, 0.36), DARKWOOD)
        ball((0, 1.1, 0.50), 0.09, mat((0.25, 0.08, 0.04), 0.3), 0.8)
        for k in range(5):
            can((-0.5 + k * 0.25, 0.98, 0.44), 0.03, 0.05, mat((0.8, 0.8, 0.75), 0.2))
        paper_lantern((-0.85, 0.8, 2.25), 0.2)
        paper_lantern((0.85, 0.8, 2.25), 0.2)
    elif n == 9:                                                  # fruit on slopes under bulbs
        room((0.40, 0.46, 0.38))
        shelves(-1.25, 1.25, 1.35, 2.5, 3, D - 0.05, packets)
        kinds = ['#e8a020', '#c8261c', '#7da02c', '#f0c830', '#d9602a', '#8a2a4a']
        for r in range(4):
            for i in range(5):
                x, y, z = -1.04 + i * 0.52, 0.35 + r * 0.42, 0.35 + r * 0.22
                box((x, y, z), (0.48, 0.40, 0.14), WOOD, (0.4, 0, 0))
                c = mat(hexc(kinds[(i * 2 + r) % 6]), 0.35)
                for a in range(5):
                    for b in range(4):
                        ball((x - 0.18 + a * 0.09 + R.uniform(-0.01, 0.01), y - 0.14 + b * 0.09, z + 0.06 + b * 0.038 + R.uniform(0, 0.02)), 0.046, c)
        for k in range(4):
            ball((-0.9 + k * 0.6, 0.6, 2.05), 0.05, mat((1, 0.75, 0.4), 0.3, 0, 25))
            can((-0.9 + k * 0.6, 0.6, 2.38), 0.005, 0.6, DARKWOOD)
        light((0, 0.3, 2.2), (2.2, 0.2), 24, (1, 0.8, 0.5), (0.3, 0, 0))
    elif n == 10:                                                 # books and paper
        room((0.5, 0.46, 0.38), glow=0.9)

        def books(P, a, d, z, h, k):
            w = R.uniform(0.025, 0.05)
            t = h * R.uniform(0.7, 0.96)
            box(P(a + w / 2, d, z + t / 2), (w * 0.95, 0.17, t) if P(0, 1, 0)[1] != 0 else (0.17, w * 0.95, t), mat(hexc(R.choice(GOODS)), 0.6))
            return w
        shelves(-1.25, 1.25, 0.15, 2.5, 7, D - 0.05, books)
        for s in (-1, 1):
            shelves(1.2, 2.9, 0.15, 2.4, 7, 0, books, side=s)
        box((0, 1.0, 0.4), (1.7, 0.8, 0.8), WOOD)
        for i in range(6):
            for q in range(2):
                box((-0.68 + i * 0.27, 0.80 + q * 0.32, 0.82 + 0.03 * R.randrange(1, 4)), (0.22, 0.28, 0.1), mat(hexc(R.choice(GOODS)), 0.6), (0, 0, R.uniform(-0.1, 0.1)))
        strips(['文房四寶'], D - 0.4, 2.0, 0, 0.5, 0.13)
    elif n == 11:                                                 # clocks
        room((0.30, 0.36, 0.34), glow=1.0)
        for i in range(6):
            for k in range(4):
                p, r = (-1.05 + i * 0.42, D - 0.05, 0.98 + k * 0.42), R.uniform(0.12, 0.18)
                can(p, r, 0.06, R.choice([GOLD, REDP, DARKWOOD, STEEL]), (math.pi / 2, 0, 0))
                can((p[0], p[1] - 0.035, p[2]), r * 0.86, 0.01, mat((0.85, 0.83, 0.76)), (math.pi / 2, 0, 0))
                for l, t in ((r * 0.5, R.uniform(0, 6)), (r * 0.7, R.uniform(0, 6))):
                    box((p[0] + math.sin(t) * l / 2, p[1] - 0.045, p[2] + math.cos(t) * l / 2), (0.012, 0.006, l), DARKWOOD, (0, t, 0))
        counter(0.4, 2.4, 1.0, lambda a, y, z: (can((a + 0.05, y, z + 0.07), 0.045, 0.02, R.choice([GOLD, STEEL]), (math.pi / 2 - 0.3, 0, 0)), 0.12)[1])
    elif n in (12, 13, 14):                                       # rolling shutters: shut, shut with papers on it, half up
        tone = {12: '#5f7f74', 13: '#8f918c', 14: '#3f5f86'}[n]
        low = 1.25 if n == 14 else 0.0
        if low:
            room((0.5, 0.5, 0.45), glow=0.7)
            shelves(-1.25, 1.25, 0.2, 2.5, 6, D - 0.05, packets)
            counter(0.9, 2.0, goods=lambda a, y, z: (box((a + 0.05, y, z + 0.05), (0.08, 0.08, 0.1), mat(hexc(R.choice(GOODS)), 0.4)), 0.11)[1])
        z = low + 0.04
        while z < H - 0.18:
            g = 0.86 + 0.14 * R.random()
            c = tuple(q * g for q in hexc(tone))
            can((0, 0.05, z), 0.045, W, mat(c, 0.42, 0.25), (0, math.pi / 2, 0))
            z += 0.078
        box((0, 0.03, low + 0.02), (W, 0.09, 0.07), STEEL)
        box((0, -0.01, H - 0.10), (W, 0.16, 0.22), mat(tuple(q * 0.7 for q in hexc(tone)), 0.5, 0.3))
        for s in (-1, 1):
            box((s * (W / 2 - 0.04), 0, H / 2), (0.08, 0.10, H), mat((0.25, 0.26, 0.26), 0.5, 0.5))
        if n == 13:
            for x, z, t, turn in ((-0.6, 1.5, '休息', 0.03), (0.35, 1.7, '出租', -0.05)):
                box((x, -0.005, z), (0.42, 0.006, 0.55), CREAM, (0, turn, 0))
                words(t, (x, -0.02, z), 0.2, mat((0.5, 0.02, 0.02)), (math.pi / 2, turn, 0), down=True)
            box((0.95, -0.005, 1.35), (0.33, 0.006, 0.33), REDP, (0, math.pi / 4, 0))
            words('福', (0.95, -0.02, 1.35), 0.22, GOLD)
        if n == 12:
            box((0.1, -0.005, 1.5), (0.8, 0.01, 0.32), mat((0.7, 0.68, 0.6)))
            words('請勿停車', (0.1, -0.02, 1.5), 0.17, mat((0.5, 0.02, 0.02)))
    else:                                                         # a stair door behind a folding steel gate, letter boxes
        room((0.36, 0.42, 0.36), glow=0.45)
        for k in range(9):
            box((-0.3, 1.0 + k * 0.24, 0.09 + k * 0.18), (1.3, 0.25, 0.18), mat((0.42, 0.40, 0.36), 0.7))
        for i in range(4):
            for k in range(3):
                box((0.62 + i * 0.18, 1.2, 1.2 + k * 0.24), (0.16, 0.1, 0.21), mat((0.12, 0.25, 0.20), 0.4))
        for k in range(23):
            box((-W / 2 + 0.06 + k * 0.117, 0.03, H / 2), (0.016, 0.02, H), mat((0.10, 0.24, 0.20), 0.5, 0.3))
        for k in range(22):
            for z in (0.35, 0.95, 1.55, 2.15):
                for s in (-1, 1):
                    box((-W / 2 + 0.118 + k * 0.117, 0.045, z), (0.012, 0.008, 0.36), mat((0.10, 0.24, 0.20), 0.5, 0.3), (0, s * 0.33, 0))


# ------------------------------------------------------------------ windows: 1.9 wide, 1.6 high
WW, WH = 1.9, 1.6


def window(n):
    kind, lit = n % 8, n >= 8
    warm = [(1, 0.62, 0.30), (1, 0.80, 0.55), (0.75, 0.90, 1.0), (1, 0.70, 0.38)][n % 4]
    wall = mat(hexc(['#c9b48a', '#a8b8a0', '#c89a80', '#9fb0b8'][n % 4]), 0.8)
    for x, w in ((0, WW),):
        box((x, 1.6, WH / 2), (3.4, 0.05, 2.6), wall)
        box((x, 0.8, 1.95), (3.4, 1.7, 0.05), mat((0.5, 0.48, 0.42)))
        for s in (-1, 1):
            box((s * 1.6, 0.8, 0.8), (0.05, 1.7, 2.6), wall)
    if lit:
        light((0, 0.9, 1.85), (1.6, 0.8), 34, warm)
        can((0.3, 1.0, 1.82), 0.012, 0.3, DARKWOOD)
        ball((0.3, 1.0, 1.62), 0.09, mat(warm, 0.3, 0, 8))
    alu, white, green, wood = mat((0.45, 0.46, 0.46), 0.4, 0.8), mat((0.62, 0.60, 0.53), 0.55), mat((0.06, 0.20, 0.15), 0.5), mat((0.17, 0.075, 0.035), 0.6)
    frost = mat((0.42, 0.50, 0.48), 0.25)
    pane = mat((0.035, 0.05, 0.055), 0.06)
    f = [white, green, alu, wood, white, alu, green, wood][kind]

    def frame(cols, rows, t=0.05, y=0.0):
        for k in range(cols + 1):
            box((-WW / 2 + WW * k / cols, y, WH / 2), (t * (1.5 if k in (0, cols) else 1), 0.07, WH), f)
        for k in range(rows + 1):
            box((0, y, WH * k / rows), (WW, 0.07, t * (1.5 if k in (0, rows) else 1)), f)

    def curtain(x0, x1, col, y=0.22, z0=0.05):
        for k in range(int((x1 - x0) / 0.055)):
            can((x0 + 0.03 + k * 0.055, y + 0.02 * math.sin(k * 1.9), (z0 + WH) / 2), 0.034, WH - z0, mat(hexc(col), 0.9))
    if kind in (0, 4):                                            # glass louvres in three bays
        frame(3, 1)
        for c in range(3):
            for k in range(14):
                a = 0.5 if (c + n) % 3 else 1.1
                box((-WW / 3 + c * WW / 3, 0.01, 0.10 + k * 0.108), (WW / 3 - 0.07, 0.012, 0.115), frost if not lit or k % 5 else white, (a if kind == 0 else 0.35, 0, 0))
        curtain(-0.9, -0.35, ['#c8a070', '#8fa0b0'][lit])
    elif kind == 1:                                               # old steel casement with odd panes
        frame(6, 4, 0.03)
        for c in range(6):
            for k in range(4):
                m = R.choice([frost, frost, pane] if not lit else [frost, mat((0.7, 0.6, 0.4), 0.3, 0, 0.5), mat((0.5, 0.65, 0.5), 0.3, 0, 0.3)])
                if (c, k) == (4, 1):
                    m = mat((0.36, 0.24, 0.13), 0.9)
                if not lit or R.random() < 0.7:
                    box((-WW / 2 + WW * (c + 0.5) / 6, 0.03, WH * (k + 0.5) / 4), (WW / 6, 0.01, WH / 4), m)
    elif kind == 2:                                               # sliding aluminium, curtains
        frame(2, 1, 0.06)
        curtain(-0.9, 0.1 if not lit else -0.3, ['#7d8c98', '#d0b070'][lit])
        curtain(0.55, 0.92, ['#7d8c98', '#d0b070'][lit])
        if not lit:
            box((0, 0.05, WH / 2), (WW, 0.006, WH), mat((0.10, 0.13, 0.14), 0.05, 0, 0, 0.0)) if n == 99 else None
    elif kind in (3, 7):                                          # sliding shell windows of the old houses
        frame(3 if kind == 3 else 4, 1, 0.07)
        shell = mat((0.62, 0.58, 0.47), 0.35, 0, 0.55 if lit else 0.0)
        for c in range(24):
            for k in range(20):
                if kind == 7 and 9 <= c < 15:
                    continue
                g = R.uniform(0.75, 1.0)
                box((-WW / 2 + WW * (c + 0.5) / 24, 0.02, WH * (k + 0.5) / 20), (WW / 24 - 0.014, 0.01, WH / 20 - 0.014), shell if g > 0.8 else mat((0.45, 0.41, 0.31), 0.4, 0, 0.35 if lit else 0.0))
        for c in range(25):
            box((-WW / 2 + WW * c / 24, 0.0, WH / 2), (0.014, 0.03, WH), wood)
        for k in range(21):
            box((0, 0.0, WH * k / 20), (WW, 0.03, 0.014), wood)
    elif kind == 5:                                               # an air conditioner set in the window, plywood round it
        frame(3, 2, 0.045)
        box((0, -0.10, 0.30), (0.62, 0.42, 0.42), mat((0.60, 0.58, 0.50), 0.55))
        for k in range(9):
            box((0, -0.315, 0.14 + k * 0.04), (0.54, 0.01, 0.014), mat((0.16, 0.16, 0.15), 0.6))
        for s in (-1, 1):
            box((s * 0.64, 0.02, 0.4), (0.60, 0.012, 0.76), mat((0.34, 0.22, 0.12), 0.9) if s < 0 else frost)
        curtain(-0.9, 0.9, '#b8a888', 0.25, 0.8)
    else:                                                         # wide louvres in green timber, half shut
        frame(4, 1, 0.06)
        for c in range(4):
            if lit and c == 2:
                curtain(-WW / 2 + c * WW / 4 + 0.03, -WW / 2 + (c + 1) * WW / 4 - 0.03, '#c86a50')
                continue
            for k in range(17):
                box((-WW / 2 + WW * (c + 0.5) / 4, 0.0, 0.08 + k * 0.09), (WW / 4 - 0.06, 0.012, 0.10), green, (0.7, 0, 0))
    if n in (2, 4, 9, 12, 14):                                    # wrought grille
        g = mat((0.55, 0.54, 0.49), 0.5) if n % 4 == 0 else mat((0.03, 0.035, 0.04), 0.5)
        for k in range(12):
            box((-WW / 2 + 0.03 + k * (WW - 0.06) / 11, -0.07, WH / 2), (0.014, 0.014, WH), g)
        for z in (0.1, WH / 2, WH - 0.1):
            box((0, -0.07, z), (WW, 0.016, 0.016), g)
        for k in range(5):
            put('hoop', (-0.72 + k * 0.36, -0.075, WH / 2), (0.36, 0.36, 0.36), g, (math.pi / 2, 0, 0))
    if n in (4, 6, 11):                                           # washing on hangers
        for k in range(5):                                        # shirts: a body, two sleeves, folds
            x, z, c, e = -0.7 + k * 0.34, 0.92 + 0.03 * (k % 2), mat(hexc(['#b9b4a6', '#2c4a6c', '#8a4236', '#a8904a', '#48685a'][(k + n) % 5]), 0.95), R.uniform(-0.05, 0.05)
            for q in range(6):
                can((x - 0.095 + q * 0.038, -0.13, z - 0.01 * (q % 2)), 0.024, 0.50, c, (0, e, 0))
            for s in (-1, 1):
                box((x + s * 0.145, -0.13, z + 0.15), (0.08, 0.03, 0.20), c, (0, s * -0.45 + e, 0))
            can((x, -0.13, z + 0.28), 0.006, 0.09, alu)
        box((0, -0.13, 1.24), (WW, 0.01, 0.01), alu)
    for k in range(3 if n % 3 == 0 else 0):                       # pots on the sill
        x = -0.5 + k * 0.5
        can((x, -0.10, 0.09), 0.07, 0.16, mat((0.42, 0.15, 0.07), 0.8))
        for q in range(16):
            ball((x + R.gauss(0, 0.07), -0.10 + R.gauss(0, 0.03), 0.28 + R.gauss(0, 0.07)), 0.032, mat((0.05, R.uniform(0.12, 0.28), 0.04), 0.6), 1.6)


def glyph_sheet(folder):
    """One small picture for every character used in this file."""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(os.path.join(os.environ['SABIT_FONTS'], 'NotoSerifTC_900Black.ttf'), 118)
    os.makedirs(os.path.join(folder, 'glyphs'), exist_ok=True)
    for ch in {c for c in open(__file__, encoding='utf-8').read() if '\u4e00' <= c <= '\u9fff'}:
        im = Image.new('L', (128, 128))
        ImageDraw.Draw(im).text((64, 64), ch, 255, font, 'mm')
        im.save(os.path.join(folder, 'glyphs', f'{ord(ch):x}.png'))


def main():
    folder, what = sys.argv[1], sys.argv[2]
    if what == 'glyphs':
        return glyph_sheet(folder)
    first, last = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 15)
    os.makedirs(folder, exist_ok=True)
    for n in range(first, last + 1):
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        R.seed(n * 7 + (0 if what == 'shop' else 500))
        (shop if what == 'shop' else window)(n)
        sc = bpy.context.scene
        w, h = (W, H) if what == 'shop' else (WW, WH)
        c = bpy.data.cameras.new('c')
        o = bpy.data.objects.new('c', c)
        sc.collection.objects.link(o)
        far = 4.6 if what == 'shop' else 6.0
        o.location, o.rotation_euler = (0, -far, h / 2 + (0.0 if what == 'shop' else 0)), (math.pi / 2, 0, 0)
        c.sensor_fit, c.sensor_width, c.lens = 'HORIZONTAL', 36, 36 * far / w
        sc.camera = o
        sc.render.engine = 'CYCLES'
        sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = 48, True, 5
        sc.render.resolution_x, sc.render.resolution_y = 512, round(512 * h / w)
        sc.view_settings.view_transform = 'Standard'
        if sc.world is None:
            sc.world = bpy.data.worlds.new('w')
        sc.world.use_nodes = True
        bg = next(q for q in sc.world.node_tree.nodes if q.type == 'BACKGROUND')
        bg.inputs[0].default_value, bg.inputs[1].default_value = (0.75, 0.85, 1.0, 1), 0.45 if what == 'shop' else 0.8
        light((-2.5, -5, 6), (4, 4), 260 if what == 'shop' else 420, (1, 0.96, 0.9), (0.75, 0, -0.4))
        sc.render.image_settings.file_format = 'PNG'
        sc.render.filepath = os.path.join(folder, f'{what}_{n:02d}.png')
        bpy.ops.render.render(write_still=True)
        print('FRONT', what, n, flush=True)


if __name__ == '__main__':
    main()
