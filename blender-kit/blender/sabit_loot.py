"""SABIT loot: armour plate and carrier, ammunition, enemies that fall when killed, and what they drop.

    import sabit_loot as sl
    p = sl.plate(hits=2)                       # ceramic plate; hits adds impact craters
    v = sl.carrier()                           # plate carrier with pouches
    c = sl.ammo_can(open=True)                 # also sl.magazine(), sl.cartridge()
    e = sl.fighter("enforcer")                 # rigged copy: enforcer, marksman or raider
    sl.kill(e, "armor", start=10)              # falls and drops "armor", "grenade" or "ammo"
    sl.equip(start=1)                          # first-person armour animation

Metres, Z up. Fighters face -Y. Everything here is a solid visual prop with nothing inside.
"""
import json
import math
import os
import random

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

import sabit_blast as sb
import sabit_gear as sg
import sabit_kit as sk
import sabit_weapons as sw

HERE = os.path.dirname(os.path.abspath(__file__))
ACCENT = {'armor': '#d9d5c8', 'grenade': '#ff6b3d', 'ammo': '#56c8ff'}
DROPS = {'enforcer': 'armor', 'raider': 'grenade', 'marksman': 'ammo'}
sw.FINISH.update({'copper': ('#9c5a35', '#c98a5e', 1.0, 0.30, 0.6, 'brushed')})


# ------------------------------------------------------------------ materials
def cloth(tint=(1, 1, 1), scale=1.0, name='cordura_weave'):
    """Pack cloth on UVs, multiplied by a tint. Folds and seams are darker, raised edges a little faded."""
    key = f'SABIT cloth {name} {tint} {scale:g}'
    old = bpy.data.materials.get(key)
    if old:
        return old
    m = sg.skin(name, 'UV', weather=0.0).copy()
    m.name = key
    g = sk.Graph(m.node_tree)
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    base = b.inputs['Base Color'].links[0].from_socket
    p = g.node('ShaderNodeNewGeometry').outputs['Position']
    # The picture gives the weave; the colour comes from the tint alone, so every part of the vest is dyed alike.
    grey = g.node('ShaderNodeRGBToBW', Color=base).outputs[0]
    weave = g.m('MULTIPLY_ADD', grey, 2.2, 0.62, True)
    base = g.mix((0, 0, 0, 1), (*tint, 1), weave)
    cav = g.node('ShaderNodeAmbientOcclusion', {'samples': 8}, Distance=0.010).outputs['AO']
    base = g.mix(base, tuple(c * 0.42 for c in tint) + (1,), g.smooth(cav, 0.80, 0.35, 0.0, 0.8))
    bev = g.node('ShaderNodeBevel', {'samples': 6}, Radius=0.0016).outputs[0]
    edge = g.smooth(g.m('SUBTRACT', 1.0, g.v('DOT_PRODUCT', bev, g.node('ShaderNodeNewGeometry').outputs['True Normal'])), 0.02, 0.16)
    base = g.mix(base, tuple(min(1, c * 1.7 + 0.02) for c in tint) + (1,), g.m('MULTIPLY', edge, 0.45))
    base = g.mix(base, (0.30, 0.25, 0.18, 1), g.m('MULTIPLY', g.smooth(g.noise(p, 9.0, 6.0, 0.6), 0.5, 0.8, 0.0, 0.10), g.smooth(cav, 0.95, 0.6)))
    g.feed(b, 'Base Color', base)
    g.feed(b, 'Roughness', g.m('MULTIPLY_ADD', grey, -0.15, 0.92, True))
    g.feed(b, 'Sheen Weight', 0.12)
    g.feed(b, 'Sheen Roughness', 0.5)
    return m


def coat():
    """Sprayed armour coating: matte graphite with a fine pebble, rubbed grey at the edges, scuffed, dust in the low spots."""
    key = 'SABIT armour coat'
    old = bpy.data.materials.get(key)
    if old:
        return old
    m, g, b, _ = sk._material(key)
    p = g.node('ShaderNodeTexCoord').outputs['Object']
    big, mid, fine = g.noise(p, 14.0, 5.0, 0.55), g.noise(p, 130.0, 5.0, 0.6), g.noise(p, 900.0, 3.0, 0.5)
    base = g.mix((0.040, 0.041, 0.040, 1), (0.066, 0.066, 0.062, 1), g.smooth(big, 0.3, 0.7))
    # Rubs from sliding in and out of the pocket run up and down.
    rub = g.noise(g.v('MULTIPLY', p, (420.0, 420.0, 16.0)), 1.0, 5.0, 0.62)
    where = g.smooth(g.noise(p, 22.0, 4.0, 0.6), 0.48, 0.66)
    scuff = g.m('MULTIPLY', g.smooth(rub, 0.60, 0.72), where)
    base = g.mix(base, (0.20, 0.195, 0.18, 1), g.m('MULTIPLY', scuff, 0.6))
    base = g.mix(base, (0.15, 0.13, 0.10, 1), g.smooth(g.noise(p, 30.0, 8.0, 0.68), 0.52, 0.74, 0.0, 0.30))     # dried dust, thin
    nrm = g.node('ShaderNodeNewGeometry').outputs['True Normal']
    bev = g.node('ShaderNodeBevel', {'samples': 8}, Radius=0.0022).outputs[0]
    edge = g.smooth(g.m('SUBTRACT', 1.0, g.v('DOT_PRODUCT', bev, nrm)), 0.015, 0.12)
    worn = g.smooth(g.m('ADD', g.m('MULTIPLY', edge, 0.6), g.m('MULTIPLY', mid, 0.7)), 0.70, 0.80)
    base = g.mix(base, (0.30, 0.29, 0.27, 1), g.m('MULTIPLY', worn, 0.85))
    cav = g.node('ShaderNodeAmbientOcclusion', {'samples': 8}, Distance=0.006).outputs['AO']
    base = g.mix(base, (0.13, 0.115, 0.09, 1), g.smooth(cav, 0.8, 0.35, 0.0, 0.5))
    g.feed(b, 'Base Color', base)
    g.feed(b, 'Roughness', g.m('ADD', g.m('MULTIPLY_ADD', big, 0.16, 0.55), g.m('MULTIPLY', scuff, -0.10), True))
    g.feed(b, 'Metallic', 0.0)
    h = g.m('ADD', g.m('MULTIPLY', fine, 0.5), g.m('MULTIPLY', mid, 0.7))
    g.feed(b, 'Normal', g.node('ShaderNodeBump', Height=g.m('SUBTRACT', h, g.m('MULTIPLY', worn, 0.5)), Distance=0.0005, Strength=0.7).outputs[0])
    return m


def tone(name, color, rough=0.6, metal=0.0, emit=0.0):
    key = f'SABIT loot {name}'
    old = bpy.data.materials.get(key)
    if old:
        return old
    m, g, b, _ = sk._material(key)
    p = g.node('ShaderNodeTexCoord').outputs['Object']
    n = g.noise(p, 90.0, 6.0, 0.6)
    g.feed(b, 'Base Color', g.mix(tuple(c * 0.72 for c in sk.lin(color)[:3]) + (1,), sk.lin(color), n))
    g.feed(b, 'Roughness', g.m('MULTIPLY_ADD', n, 0.2, rough - 0.1, True))
    g.feed(b, 'Metallic', metal)
    if emit:
        g.feed(b, 'Emission Color', sk.lin(color))
        g.feed(b, 'Emission Strength', emit)
    return m


def _hit_material(hits, size):
    """The strike face with impact marks: burnt rim, bare ceramic, torn aramid."""
    m = coat().copy()
    m.name = 'SABIT plate struck'
    g = sk.Graph(m.node_tree)
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    obj = g.node('ShaderNodeTexCoord').outputs['Object']
    flat = g.v('MULTIPLY', obj, (1, 0, 1))
    base, rough = (b.inputs[k].links[0].from_socket for k in ('Base Color', 'Roughness'))
    wob = g.m('MULTIPLY_ADD', g.noise(obj, 110.0, 6.0, 0.65), 0.012, -0.006)
    for x, z in hits:
        d = g.m('ADD', g.v('LENGTH', g.v('SUBTRACT', flat, (x, 0, z))), wob)
        base = g.mix(base, (0.025, 0.022, 0.02, 1), g.smooth(d, size * 2.6, size * 0.9, 0.0, 0.9))
        base = g.mix(base, (0.42, 0.30, 0.09, 1), g.smooth(d, size * 1.15, size * 0.98))
        base = g.mix(base, (0.66, 0.65, 0.60, 1), g.smooth(d, size * 0.82, size * 0.7))
        base = g.mix(base, (0.05, 0.045, 0.045, 1), g.smooth(d, size * 0.28, size * 0.16))
    g.feed(b, 'Base Color', base)
    g.feed(b, 'Roughness', rough)
    return m


# ------------------------------------------------------------------ curved panels
class Surf:
    """A panel wrapped around the body. side -1 is the chest, +1 the back. x and z are measured along the cloth."""

    def __init__(self, radius, y, side=-1, bow=None):
        self.r, self.y, self.s, self.bow = radius, y, side, bow

    def at(self, x, z, off=0.0):
        a = x / self.r
        y = self.y - self.r * (1 - math.cos(a)) + off * math.cos(a) - (z * z / (2 * self.bow) if self.bow else 0)
        return Vector(((self.r + 0) * math.sin(a) + off * math.sin(a), self.s * y, z))

    def out(self, x):
        a = x / self.r
        return Vector((math.sin(a), self.s * math.cos(a), 0))


def panel(name, surf, half, z0, z1, thick, mat, parent=None, off=0.0, nx=44, nz=56, puff=6.0, tile=0.05, x0=0.0, dent=None):
    """A padded panel. half(z) is its half width. Rounded rims come from the puff exponent."""
    s = np.sin(np.linspace(-1, 1, nx) * math.pi / 2)
    t = np.sin(np.linspace(-1, 1, nz) * math.pi / 2)
    v, uv = [], []
    for face in (1, -1):
        for b in t:
            z = z0 + (z1 - z0) * (b + 1) / 2
            w = half(z) if callable(half) else half
            for a in s:
                h = thick / 2 * max(0.0, (1 - abs(a) ** puff) * (1 - abs(b) ** puff)) ** (1 / 2.2)
                x = x0 + a * w
                d = dent(x, z) if dent and face == 1 else 0.0
                v.append(surf.at(x, z, off + face * h + d))
                uv.append((x / tile, z / tile))
    f = []
    k = nx * nz
    for j in range(nz - 1):
        for i in range(nx - 1):
            a = j * nx + i
            f.append((a, a + 1, a + nx + 1, a + nx))
            f.append((k + a, k + a + nx, k + a + nx + 1, k + a + 1))
    return _uvmesh(name, v, f, uv, mat, parent)


def _uvmesh(name, v, f, uv, mat, parent=None, smooth=50.0):
    ob = sg._obj(name, ([tuple(p) for p in v], [], f), mat, parent, smooth=smooth)
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    lay = bm.loops.layers.uv.new('UVMap')
    for face in bm.faces:
        for l in face.loops:
            l[lay].uv = uv[l.vert.index]
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return ob


def band(name, path, across, width, thick, mat, parent=None, tile=0.05, power=3.5, close=False):
    """A strap: a flat, round-edged section swept along a path. across is the width direction, one vector or one per point."""
    p = np.asarray([tuple(q) for q in path], float)
    k = len(p)
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    w = np.broadcast_to(np.asarray(across, float), p.shape).copy()
    w -= t * (w * t).sum(1, keepdims=True)
    w /= np.linalg.norm(w, axis=1, keepdims=True)
    n = np.cross(t, w)
    m = 20
    a = np.arange(m) / m * math.tau
    c, s = np.cos(a), np.sin(a)
    cu, cv = np.sign(c) * np.abs(c) ** (2 / power), np.sign(s) * np.abs(s) ** (2 / power)
    wide = np.broadcast_to(np.asarray(width, float), (k,))
    v = p[:, None] + (wide[:, None] / 2 * cu)[..., None] * w[:, None] + (thick / 2 * cv)[None, :, None] * n[:, None]
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    uv = [(d[i] / tile, wide[i] / 2 * cu[j] / tile) for i in range(k) for j in range(m)]
    f = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(k - 1) for j in range(m)]
    f += [tuple(range(m))[::-1], tuple(range((k - 1) * m, k * m))]
    return _uvmesh(name, v.reshape(-1, 3), f, uv, mat, parent)


def curve(points, n=60):
    """Smooth path through a few points."""
    p = np.asarray([tuple(q) for q in points], float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for u in np.linspace(0, len(p) - 3 - 1e-6, n):
        i = int(u)
        t = u - i
        a, b, c, d = p[i:i + 4]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


def text_on(surf, text, size, x, z, off, mat, parent=None, depth=0.0006, bold=True):
    """Raised letters that follow a panel."""
    cu = bpy.data.curves.new(text, 'FONT')
    cu.body, cu.size, cu.extrude, cu.align_x, cu.align_y = text, size, depth, 'CENTER', 'CENTER'
    # Thickening folds the narrow notch of an M over itself, so lines with an M stay at their normal weight.
    cu.offset = size * 0.016 if bold and 'M' not in text else 0
    tmp = bpy.data.objects.new(text, cu)
    bpy.context.scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    flip = -surf.s                                      # reads the right way round from outside
    for v in me.vertices:
        v.co = surf.at(x + v.co.x * flip, z + v.co.y, off + v.co.z)
    me.materials.append(mat)
    ob = bpy.data.objects.new(f'text {text}', me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    if flip < 0:
        me.flip_normals()
    return ob


# ------------------------------------------------------------------ armour
PLATE_W, PLATE_H, PLATE_T = 0.250, 0.300, 0.024


def _plate_half(z):
    """Shooter's cut: square below, shoulders cut away above."""
    if z > 0.035:
        return 0.125 - (z - 0.035) / 0.115 * 0.057
    if z < -0.125:
        return 0.125 - (-0.125 - z) / 0.025 * 0.018
    return 0.125


def _rim(half, z0, z1, pull=0.0):
    """Points round the edge of a plate, corners softened, starting at the lower left."""
    q = [(-half(z) + pull, z) for z in np.linspace(z0 + pull, z1 - pull, 70)] + [(x, z1 - pull) for x in np.linspace(-half(z1) + pull, half(z1) - pull, 30)]
    q += [(half(z) - pull, z) for z in np.linspace(z1 - pull, z0 + pull, 70)] + [(x, z0 + pull) for x in np.linspace(half(z0) - pull, -half(z0) + pull, 40)]
    return q


def _dash(surf, pts, off, mat, parent, stitch=0.0042, gap=0.0020, r=0.00042):
    """A sewn line of separate stitches along points on a panel."""
    p = np.array([tuple(surf.at(x, z, off)) for x, z in pts])
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    parts = []
    for a in np.arange(0, d[-1] - stitch, stitch + gap):
        s = np.array([[np.interp(a + stitch * u, d, p[:, i]) for i in range(3)] for u in (0, 0.5, 1)])
        v, f, uv = sg._tube(s, r, 5)
        parts.append((v, f, uv, 0))
    return sg._mesh('bar tacks', parts, [mat], parent)


def _card(name, surf, w, h, x, z, off, mat, parent):
    """A flat printed area that follows a panel."""
    v = [surf.at(x + w * a, z + h * c, off) for c in np.linspace(-1, 1, 10) for a in np.linspace(-1, 1, 20)]
    return sg._obj(name, (v, [], [(j * 20 + i, j * 20 + i + 1, (j + 1) * 20 + i + 1, (j + 1) * 20 + i) for j in range(9) for i in range(19)]), mat, parent)


def _print(q, text, size, x, z, off, mat, parent, bold=True):
    """Letters on the body side of the plate, which is seen from behind."""
    o = text_on(q, text, size, 0, z, off, mat, parent, 0.0002, bold)
    for v in o.data.vertices:
        v.co.x *= -1
        s = q.at(math.asin(max(-1, min(1, v.co.x / q.r))) * q.r - x, v.co.z, off)
        v.co.x, v.co.y = s.x, s.y
    return o


def plate(hits=0, color=None):
    """A curved hard armour plate, 25 by 30 cm, centred on its middle. The strike face looks along -Y. Nothing on it glows."""
    r = sg._root('SABIT armour plate')
    r['sabit_loot'] = 'armor'
    s = Surf(0.33, 0.0, -1, bow=1.1)
    spots = [(-0.042, 0.052), (0.051, -0.043), (-0.030, -0.092)][:hits]
    size = 0.017

    def dent(x, z):
        d = 0.0
        for a, b in spots:
            q = math.hypot(x - a, z - b)
            jag = 1 + 0.16 * math.sin(7 * math.atan2(z - b, x - a) + a * 90) + 0.09 * math.sin(13 * math.atan2(z - b, x - a))
            u = q / (size * jag)
            d += -0.0075 * max(0.0, 1 - u * u) ** 0.6 + 0.0024 * math.exp(-((u - 1.12) / 0.16) ** 2)
        return d
    skin = coat()
    n = 150 if spots else 70
    panel('strike face', s, _plate_half, -0.15, 0.15, 0.015, _hit_material(spots, size) if spots else skin, r, off=0.0050, nx=n, nz=n, puff=22, tile=0.12, dent=dent if spots else None)
    # A lighter backer, set in by 2 mm, with a pressed seam between the two.
    panel('backer', s, lambda z: _plate_half(z) - 0.0020, -0.1480, 0.1480, 0.014, skin, r, off=-0.0075, nx=60, nz=60, puff=22)
    rim = np.array([tuple(s.at(x, z, -0.0018)) for x, z in _rim(_plate_half, -0.15, 0.15, 0.0014)])
    v, f, uv = sg._tube(np.vstack([rim, rim[:2]]), 0.0017, 8)
    sg._mesh('seam', [(v, f, uv, 0)], [tone('seam sealant', '#0e0f10', 0.5)], r)
    ink = tone('stencil grey', color or '#8d8c84', 0.75)
    text_on(s, 'STRIKE FACE', 0.0165, 0, 0.098, 0.0127, ink, r, 0.00015)
    text_on(s, 'SABIT', 0.0300, 0, -0.098, 0.0127, ink, r, 0.00015)
    text_on(s, 'III+  25 X 30  LOT 0426', 0.0074, 0, -0.121, 0.0127, ink, r, 0.00015, False)
    # Body side: a sewn pull loop and a big printed label, which is what the player reads in the hand.
    q = Surf(0.33, 0.0, -1, bow=1.1)
    lab = sg._root('label')
    lab.parent = r
    web = cloth((0.105, 0.098, 0.072))
    for x in (-0.030, 0.030):
        band('pull tab leg', [q.at(x, z, -0.0156) for z in np.linspace(0.105, 0.146, 12)], (1, 0, 0), 0.022, 0.0016, web, lab)
        for k in (0.1085, 0.1210):
            band('bar tacks', [q.at(x + a, k, -0.0167) for a in np.linspace(-0.009, 0.009, 8)], (0, 0, 1), 0.0016, 0.0009, tone('stitch', '#101210', 0.9), lab)
    band('pull tab', curve([q.at(-0.030, 0.140, -0.0156), q.at(-0.027, 0.158, -0.012), q.at(0, 0.166, -0.008), q.at(0.027, 0.158, -0.012), q.at(0.030, 0.140, -0.0156)], 40), (0, 1, 0.2), 0.020, 0.0022, web, lab)
    paper, black = tone('label', '#bfc2c4', 0.62), tone('ink', '#17181a', 0.7)
    _card('label card', q, 0.072, 0.054, 0, 0.018, -0.01475, paper, lab)
    _card('label head', q, 0.072, 0.0115, 0, 0.0605, -0.01490, black, lab)
    _print(q, 'BODY SIDE', 0.0150, 0, 0.0602, -0.01590, paper, lab)
    _print(q, 'SABIT', 0.0200, -0.041, 0.0360, -0.0150, black, lab)
    for i, line in enumerate(('HARD ARMOUR PLATE', 'SIZE M   250 X 300', 'WEIGHT 2.6 KG', 'LOT 0426-117')):
        _print(q, line, 0.0062, 0.026, 0.0420 - i * 0.0098, -0.0150, black, lab, False)
    _card('label rule', q, 0.066, 0.0004, 0, 0.0040, -0.01490, black, lab)
    rng = random.Random(7)
    x = -0.064
    while x < -0.008:                                   # a bar pattern that means nothing
        w = rng.choice((0.0004, 0.0006, 0.0011))
        _card('label bar', q, w, 0.0100, -x, -0.0100, -0.01490, black, lab)
        x += 2 * w + rng.choice((0.0008, 0.0013, 0.0019))
    _print(q, 'THIS SIDE', 0.0088, 0.034, -0.0050, -0.0150, black, lab)
    _print(q, 'TO WEARER', 0.0088, 0.034, -0.0160, -0.0150, black, lab)
    _print(q, 'HANDLE WITH CARE. REPLACE AFTER A HIT.', 0.0045, 0, -0.0290, -0.0150, black, lab, False)
    return r


RANGER = (0.058, 0.062, 0.043)                        # dull green-grey, as dyed pack cloth


def _front_half(z):
    return 0.142 if z < 0.02 else 0.142 - (z - 0.02) / 0.15 * 0.052


def _webbing(surf, z, w, off, parent, mat, cell=0.0381, width=0.025):
    """One MOLLE row: 25 mm tape sewn down every 38 mm, standing proud between."""
    n = max(2, int(2 * w / cell))
    edge = n * cell / 2
    xs = np.linspace(-edge, edge, n * 14 + 1)
    lift = np.abs(np.sin(np.pi * (xs + edge) / cell)) ** 0.6 * 0.0022
    band('molle row', [surf.at(x, z, off + 0.0010 + h) for x, h in zip(xs, lift)], (0, 0, 1), width, 0.0016, mat, parent)
    bar = [tone('stitch', '#101210', 0.9)]
    parts = []
    base = 0
    for i in range(n + 1):
        x = -edge + i * cell
        p = np.array([tuple(surf.at(x + (0.0007 if j % 2 else -0.0007), z - 0.0105 + 0.021 * j / 14, off + 0.0022)) for j in range(15)])
        v, f, uv = sg._tube(p, 0.00045, 5)
        parts.append((v, f, uv, 0))
    sg._mesh('bar tacks', parts, bar, parent)


def carrier(front_plate=False, pouches=True):
    """The plate carrier the player wears. Origin at the middle of the chest, front along -Y. front_plate puts a plate in the pocket."""
    r = sg._root('SABIT plate carrier')
    r['sabit_loot'] = 'carrier'
    body, tape = cloth(RANGER), cloth(tuple(c * 1.16 for c in RANGER), 1.01)
    dark, pad, loop, thread = tone('pocket lining', '#0b0c0b', 0.95), cloth(tuple(c * 0.62 for c in RANGER)), tone('loop field', '#23261d', 0.98), tone('thread', '#2a2d22', 0.9)
    for side, tag in ((-1, 'front'), (1, 'back')):
        s = Surf(0.25, 0.128, side)
        panel(f'{tag} liner', s, lambda z: _front_half(z) - 0.004, -0.180, 0.168, 0.014, pad, r, off=-0.004, puff=8)
        panel(f'{tag} bag', s, _front_half, -0.185, 0.158, 0.034, body, r, off=0.018, puff=7)
        rim = [(-_front_half(z) + 0.0015, z) for z in np.linspace(0.150, -0.176, 50)] + [(x, -0.1845) for x in np.linspace(-0.132, 0.132, 40)] + [(_front_half(z) - 0.0015, z) for z in np.linspace(-0.176, 0.150, 50)]
        band(f'{tag} binding', [s.at(x, z, 0.018) for x, z in rim], [tuple(s.out(x)) for x, _ in rim], 0.015, 0.0042, tape, r)
        # The mouth of the plate pocket: two taped lips and a dark gap.
        w = _front_half(0.152) - 0.008
        for o, m, wd, th in ((0.0335, tape, 0.022, 0.0035), (0.0035, tape, 0.022, 0.0035)):
            band(f'{tag} pocket lip', [s.at(x, 0.152 + 0.004 * math.cos(x / w * math.pi / 2), o) for x in np.linspace(-w, w, 30)], (0, 0, 1), wd, th, m, r)
        band(f'{tag} pocket gap', [s.at(x, 0.1585, 0.0185) for x in np.linspace(-w, w, 30)], [tuple(s.out(x)) for x in np.linspace(-w, w, 30)], 0.027, 0.002, dark, r)
        rows = ((0.052, 0.110), (0.001, 0.138), (-0.050, 0.138)) if side < 0 and pouches else ((0.052, 0.110), (0.001, 0.138), (-0.050, 0.138), (-0.101, 0.138), (-0.152, 0.138))
        for z, wd in rows:
            _webbing(s, z, wd, 0.0345, r, tape)
        if side > 0:
            band('drag handle', curve([s.at(-0.045, 0.118, 0.036), s.at(-0.036, 0.142, 0.052), s.at(0, 0.152, 0.060), s.at(0.036, 0.142, 0.052), s.at(0.045, 0.118, 0.036)]), (0, 0.3, 1), 0.026, 0.006, tape, r)
        else:
            panel('loop field', s, 0.062, 0.079, 0.131, 0.0022, loop, r, off=0.0358, nx=24, nz=12, puff=14)
            _dash(s, [(x, z) for x, z in _rim(lambda z: 0.060, 0.081, 0.129)], 0.0374, thread, r)
            panel('name patch', s, 0.044, 0.090, 0.120, 0.0022, tone('patch', '#4a4d3c', 0.95), r, off=0.0380, nx=24, nz=12, puff=14)
            text_on(s, 'SABIT', 0.019, 0, 0.105, 0.0392, tone('patch ink', '#131512', 0.9), r, 0.0004)
        for u in (0.0085, 0.0125):                      # twin seam beside the binding
            _dash(s, [(-_front_half(z) + 0.008 + u, z) for z in np.linspace(0.140, -0.170, 60)], 0.0352, thread, r)
            _dash(s, [(_front_half(z) - 0.008 - u, z) for z in np.linspace(0.140, -0.170, 60)], 0.0352, thread, r)
        for x in (-1, 1):                               # adjusters where the straps meet the bag
            q = Vector((x * 0.074, side * 0.1660, 0.131))
            for dz in (-0.0095, 0.0, 0.0095):           # a ladder lock: three bars between two rails, on top of the strap
                sg.box('buckle bar', (0.048, 0.0050, 0.0042), q + Vector((0, 0, dz)), 'polymer', r, 0.0014)
            for dx in (-0.0245, 0.0245):
                sg.box('buckle rail', (0.0046, 0.0066, 0.0245), q + Vector((dx, 0, 0)), 'polymer', r, 0.0016)
    for x in (-1, 1):
        path = curve([(x * 0.074, -0.160, 0.118), (x * 0.078, -0.148, 0.165), (x * 0.086, -0.105, 0.212), (x * 0.092, -0.045, 0.238), (x * 0.092, 0.025, 0.240), (x * 0.086, 0.095, 0.216), (x * 0.078, 0.146, 0.166), (x * 0.074, 0.160, 0.118)], 80)
        u = np.linspace(0, 1, 80)
        band('shoulder strap', path, (1, 0, -x * 0.18), 0.040 + 0.018 * np.sin(np.pi * u) ** 0.5, 0.0045, tape, r)
        mid = path[17:63] + np.array([0, 0, -0.0100])
        band('shoulder pad', mid, (1, 0, -x * 0.18), 0.066, 0.013, pad, r)
        tan = np.gradient(path, axis=0)
        nrm = np.cross(tan, np.array([-1.0, 0, 0]))
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
        for k in (20, 34, 48):                          # keepers that hold cables on the strap
            band('strap keeper', [path[k] + np.array([a, 0, 0]) + nrm[k] * (0.0062 - 0.019 * max(0.0, (abs(a) - 0.024) / 0.0115) ** 2) - np.array([0, 0, x * a * 0.18]) for a in np.linspace(-0.0355, 0.0355, 28)], np.gradient(path, axis=0)[k], 0.016, 0.0018, tape, r)
        for z, wd in ((-0.012, 0.030), (-0.062, 0.030), (-0.112, 0.030), (-0.158, 0.026)):
            side_path = curve([(x * 0.120, -0.146, z), (x * 0.158, -0.105, z), (x * 0.176, -0.045, z), (x * 0.180, 0.02, z), (x * 0.172, 0.075, z), (x * 0.152, 0.118, z), (x * 0.118, 0.148, z)], 90)
            arch = 0.0022 * np.abs(np.sin(np.linspace(0, 9 * np.pi, 90)))[:, None] * np.c_[np.full(90, x), np.zeros(90), np.zeros(90)]
            band('cummerbund', side_path + arch, (0, 0, 1), wd, 0.0055, tape, r)
        band('cummerbund stay', curve([(x * 0.1835, -0.005, 0.004), (x * 0.1845, -0.005, -0.08), (x * 0.1835, -0.005, -0.172)], 30), (0, 1, 0), 0.030, 0.004, body, r)
    radio = curve([(-0.166, -0.070, -0.020), (-0.152, -0.120, 0.005), (-0.128, -0.160, 0.045), (-0.108, -0.178, 0.090), (-0.098, -0.170, 0.140), (-0.100, -0.142, 0.190), (-0.102, -0.095, 0.228), (-0.104, -0.040, 0.252), (-0.104, 0.030, 0.252)], 90)
    v, f, uv = sg._tube(radio, 0.0024, 10)
    sg._mesh('shoulder cable', [(v, f, uv, 0)], [tone('cord', '#17191a', 0.6)], r)
    sg.box('shoulder button', (0.026, 0.016, 0.052), (-0.101, -0.172, 0.118), 'polymer', r, 0.004)
    sg.box('shoulder button face', (0.016, 0.004, 0.022), (-0.101, -0.181, 0.124), 'black', r, 0.002)
    if pouches:
        s = Surf(0.25, 0.128, -1)
        for x in (-0.088, 0.0, 0.088):
            panel('magazine pouch', s, 0.039, -0.172, -0.052, 0.034, body, r, off=0.050, nx=30, nz=36, puff=5, x0=x)
            band('pouch tape', [s.at(x + a, -0.112, 0.0685) for a in np.linspace(-0.034, 0.034, 16)], (0, 0, 1), 0.025, 0.0016, tape, r)
            band('pouch lip', [s.at(x + a, -0.055, 0.0655 - 0.004 * (a / 0.036) ** 2) for a in np.linspace(-0.035, 0.035, 16)], (0, 0, 1), 0.012, 0.0024, tape, r)
            cord = curve([s.at(x - 0.024, -0.075, 0.0675), s.at(x - 0.020, -0.030, 0.0655), s.at(x, -0.010, 0.052), s.at(x + 0.020, -0.030, 0.0655), s.at(x + 0.024, -0.075, 0.0675)], 40)
            v, f, uv = sg._tube(cord, 0.0017, 8, 40)
            sg._mesh('shock cord', [(v, f, uv, 0)], [tone('cord', '#17191a', 0.8)], r)
            band('pull tab', [s.at(x, z, 0.055 + 0.010 * math.sin((z + 0.012) * 60)) for z in np.linspace(-0.012, 0.014, 8)], (1, 0, 0), 0.012, 0.0022, tape, r)
            tilt = s.out(x)
            sg.box('magazine', (0.062, 0.022, 0.105), s.at(x, -0.078, 0.046), 'polymer', r, 0.003, Matrix.Rotation(math.atan2(tilt.x, -tilt.y), 3, 'Z'))
    if front_plate:
        p = plate()
        p.parent = r
        p.location = PLATE_HOME
    return r


PLATE_HOME = Vector((0, -0.142, -0.018))                  # where a plate rests inside the front pocket


def bust(parent=None):
    """A plain cloth torso to show the carrier on."""
    z = np.array([-0.34, -0.26, -0.16, -0.05, 0.05, 0.13, 0.185, 0.215, 0.235, 0.255, 0.30, 0.335])
    a = np.array([0.158, 0.152, 0.148, 0.158, 0.170, 0.178, 0.165, 0.118, 0.075, 0.060, 0.055, 0.052])
    b = np.array([0.112, 0.108, 0.108, 0.114, 0.117, 0.108, 0.090, 0.072, 0.060, 0.056, 0.055, 0.052])
    zz = np.linspace(z[0], z[-1], 90)
    from numpy import interp
    A, B = (np.convolve(np.pad(interp(zz, z, q), 4, 'edge'), np.ones(9) / 9, 'valid') for q in (a, b))
    m = 96
    t = np.arange(m) / m * math.tau
    c, s = np.cos(t), np.sin(t)
    v = [(A[i] * np.sign(c[j]) * abs(c[j]) ** 0.8, B[i] * np.sign(s[j]) * abs(s[j]) ** 0.8 + 0.006, zz[i]) for i in range(90) for j in range(m)]
    f = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(89) for j in range(m)] + [tuple(range(m))[::-1], tuple(range(89 * m, 90 * m))]
    uv = [(t[j] * 0.14 / 0.05, zz[i] / 0.05) for i in range(90) for j in range(m)]
    o = _uvmesh('bust', v, f, uv, cloth((0.035, 0.038, 0.044)), parent)
    return o


# ------------------------------------------------------------------ ammunition
def cartridge(parent=None, at=(0, 0, 0), axis='Z'):
    """One rifle round, 57 mm long. Solid prop."""
    r = sg._root('SABIT cartridge')
    r['sabit_loot'] = 'ammo'
    r.parent = parent
    brass = sg.skin('cartridge_brass', scale=1.0)
    case = [(0.0040, 0.0), (0.0048, 0.0004), (0.0048, 0.0012), (0.0042, 0.0016), (0.0042, 0.0026), (0.0048, 0.0034), (0.0047, 0.0355), (0.0045, 0.0365), (0.0032, 0.0395), (0.0032, 0.0445), (0.0029, 0.0447)]
    sg.lathe('case', case, brass, r, 'Z', 40)
    sg.lathe('primer', [(0.0022, -0.0001), (0.0022, 0.0003)], 'copper', r, 'Z', 24)
    og = [(0.00285, 0.0440)] + [(0.00285 * math.cos(u * 1.40) ** 0.75 + 0.0002, 0.0470 + 0.0102 * u) for u in np.linspace(0, 1, 14)]
    sg.lathe('bullet', og, 'copper', r, 'Z', 40)
    r.location = at
    if axis != 'Z':
        r.rotation_euler = {'X': (0, math.pi / 2, 0), 'Y': (-math.pi / 2, 0, 0)}[axis]
    return r


def magazine():
    """The AR-15's magazine on its own, standing on its base."""
    before = set(bpy.data.objects)
    gun = sw.load('ar15')
    bpy.context.view_layer.update()
    keep = []
    mag = next(o for o in gun.children_recursive if o.name.split('.')[0].split('_')[0] == 'mag')
    meshes = [o for o in (mag, *mag.children_recursive) if o.type == 'MESH' and 'brass' not in o.name.lower() and not any('brass' in m.name.lower() for m in o.data.materials if m)]
    r = sg._root('SABIT magazine')
    r['sabit_loot'] = 'ammo'
    P = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo, hi = (Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max))
    base = Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)))
    for o in meshes:
        w = o.matrix_world.copy()
        o.parent = r
        o.matrix_parent_inverse = Matrix()
        o.matrix_basis = base @ w
        keep.append(o)
    for o in set(bpy.data.objects) - before - set(keep) - {r}:
        bpy.data.objects.remove(o)
    for x, z in ((0.0045, 0.0005), (-0.0045, -0.0075)):
        cartridge(r, (x, -0.027, hi.z - lo.z + z), 'Y')
    return r


CAN = Vector((0.280, 0.100, 0.165))


def ammo_can(open=False, filled=True):
    """Pressed-steel ammunition can, 28 by 10 by 19 cm, base at Z = 0. open swings the lid up and shows the rounds."""
    r = sg._root('SABIT ammo can')
    r['sabit_loot'] = 'ammo'
    paint = sg.skin('ammo_can_paint', scale=1.0, wear=0.35)
    L, W, H = CAN

    def tub(name, l, w, z0, z1, t, rad, parent):
        """Open box with round corners and a real wall."""
        m = 10
        ring = []
        for cx, cy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for i in range(m + 1):
                a = math.radians(a0 + 90 * i / m)
                ring.append((cx, cy, math.cos(a), math.sin(a)))
        n = len(ring)
        loop = lambda q, rr, z: [(cx * (l / 2 - q - rr) + rr * c, cy * (w / 2 - q - rr) + rr * s, z) for cx, cy, c, s in ring]
        rows = [loop(0.004, rad, z0), loop(0.0012, rad, z0 + 0.0012), loop(0, rad, z0 + 0.004), loop(0, rad, z1), loop(t, max(rad - t, 0.001), z1), loop(t, max(rad - t, 0.001), z0 + 0.004)]
        v = [p for row in rows for p in row]
        f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(rows) - 1) for i in range(n)]
        f += [tuple(range(n))[::-1], tuple(range((len(rows) - 1) * n, len(rows) * n))]
        return sg._obj(name, (v, [], f), paint, parent, bevel=0.0008)
    tub('tub', L, W, 0, H, 0.0012, 0.011, r)
    for s in (-1, 1):                                    # pressed ribs and a raised field on the long sides
        for z in (0.022, H - 0.030):
            band('rib', [(x, s * (W / 2 + 0.0002), z) for x in np.linspace(-L / 2 + 0.022, L / 2 - 0.022, 12)], (0, 0, 1), 0.007, 0.0036, paint, r)
        sg.box('side field', (L - 0.060, 0.0028, H - 0.076), (0, s * (W / 2 + 0.0002), (H - 0.008) / 2), paint, r, 0.0013)
        z = H / 2 + 0.010
        flat = Surf(1e3, W / 2, s)
        yellow = tone('stencil yellow', '#d8a13a', 0.65)
        text_on(flat, '5.56 MM BALL', 0.0215, 0, z, 0.0018, yellow, r, 0.0002)
        text_on(flat, '200 ROUNDS   LOT SBT-26', 0.0105, 0, z - 0.024, 0.0018, yellow, r, 0.0002)
        glow = tone('ammo accent', ACCENT['ammo'], 0.45)
        sg.box('accent bar', (L - 0.090, 0.0012, 0.006), (0, s * (W / 2 + 0.0018), 0.041), glow, r, 0.0004)
    lid = sg._root('lid')
    lid.parent = r
    lid.location = (0, W / 2 + 0.002, H)
    y = -W / 2 - 0.002
    sg.box('lid top', (L + 0.008, W + 0.008, 0.010), (0, y, 0.006), paint, lid, 0.003)
    sg.box('lid skirt', (L + 0.009, W + 0.009, 0.013), (0, y, -0.0035), paint, lid, 0.0016)
    sg.box('lid field', (L - 0.050, W - 0.034, 0.003), (0, y, 0.0115), paint, lid, 0.0012)
    grip = curve([(-0.056, y, 0.012), (-0.058, y, 0.026), (-0.046, y, 0.031), (0, y, 0.032), (0.046, y, 0.031), (0.058, y, 0.026), (0.056, y, 0.012)], 60)
    v, f, uv = sg._tube(grip, 0.0026, 10)
    sg._mesh('handle', [(v, f, uv, 0)], [sg.fin('steel')], lid)
    band('handle grip', grip[15:45], (0, 1, 0), 0.022, 0.0085, cloth((0.5, 0.52, 0.5)), lid)
    for x in (-0.056, 0.056):
        sg.box('handle foot', (0.012, 0.026, 0.004), (x, y, 0.0135), paint, lid, 0.001)
    for x in (-0.085, 0.085):
        sg.lathe('hinge', [(0.0035, -0.018), (0.0035, 0.018)], 'steel', lid, 'X', 20, (x, 0.0035, -0.001))
    latch = sg._root('latch')
    latch.parent = r
    latch.location = (0, -W / 2 - 0.0035, H - 0.034)
    sg.box('latch lever', (0.046, 0.0035, 0.042), (0, -0.002, 0.004), paint, latch, 0.001)
    sg.box('latch lip', (0.046, 0.010, 0.0035), (0, -0.006, -0.0165), paint, latch, 0.001)
    sg.lathe('latch pin', [(0.0028, -0.028), (0.0028, 0.028)], 'steel', latch, 'X', 20, (0, -0.001, 0.022))
    for x in (-0.027, 0.027):
        sg.box('latch arm', (0.004, 0.004, 0.042), (x, -0.0005, 0.017), 'steel', latch, 0.0008)
    if open:
        lid.rotation_euler = (math.radians(-112), 0, 0)
        latch.rotation_euler = (math.radians(68), 0, 0)
        if filled:
            rng = random.Random(3)
            one = cartridge(r)
            kids = list(one.children)
            for j in range(3):
                for i in range(24):
                    e = one if not (i or j) else sg._root('round')
                    if e is not one:
                        e.parent = r
                        for k in kids:
                            c = k.copy()
                            bpy.context.scene.collection.objects.link(c)
                            c.parent = e
                    e.location = (-L / 2 + 0.018 + i * 0.01062, -0.030 + j * 0.0295, H - 0.076 + rng.uniform(-0.0015, 0.0015))
                    e.rotation_euler = (0.03 * rng.uniform(-1, 1), 0.03 * rng.uniform(-1, 1), rng.uniform(0, 6))
            sg.box('packing', (L - 0.010, W - 0.010, 0.004), (0, 0, H - 0.080), tone('card', '#6b5a41', 0.9), r, 0.0005)
    return r


# ------------------------------------------------------------------ fighters that can fall
BONES = {                                                # name: head, tail, parent
    'pelvis': ((0, 0.01, 0.95), (0, 0.01, 1.08), None), 'spine': ((0, 0.01, 1.08), (0, 0.01, 1.30), 'pelvis'), 'chest': ((0, 0.01, 1.30), (0, 0.01, 1.52), 'spine'),
    'head': ((0, 0.01, 1.54), (0, 0.0, 1.80), 'chest'), 'pack': ((0, 0.20, 1.20), (0, 0.20, 1.45), 'chest'),
}
for _s, _n in ((1, 'L'), (-1, 'R')):
    BONES.update({
        f'arm.{_n}': ((_s * 0.205, 0.015, 1.465), (_s * 0.365, 0.025, 1.215), 'chest'), f'fore.{_n}': ((_s * 0.365, 0.025, 1.215), (_s * 0.455, -0.02, 1.005), f'arm.{_n}'),
        f'hand.{_n}': ((_s * 0.455, -0.02, 1.005), (_s * 0.50, -0.05, 0.85), f'fore.{_n}'), f'thigh.{_n}': ((_s * 0.105, 0.005, 0.94), (_s * 0.115, -0.005, 0.52), 'pelvis'),
        f'shin.{_n}': ((_s * 0.115, -0.005, 0.52), (_s * 0.125, 0.02, 0.12), f'thigh.{_n}'), f'foot.{_n}': ((_s * 0.125, 0.02, 0.12), (_s * 0.13, -0.17, 0.03), f'shin.{_n}'),
    })
RIGID = (('Pauldron', 'arm'), ('Antenna|Radio|Pack|Case|Jump|Wing|Turbine', 'pack'), ('Back Plate|Chest|Plate Carrier|Status|Neck Guard', 'chest'), ('Abdomen|Magazine', 'spine'), ('Belt|Hip', 'pelvis'),
         ('Balaclava|Helmet|Visor|Ear|Filter|Respirator|Mask|Scope|Cheek|Crest|Hose', 'head'), ('Elbow|Bracer', 'fore'), ('Glove|Knuckle', 'hand'),
         ('Thigh', 'thigh'), ('Knee|Shin', 'shin'), ('Boot|Sole', 'foot'))


def _segment(p, a, b):
    ab = b - a
    t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)


def fighter(kind='enforcer'):
    """A fighter from sabit_fighters.blend with a 17-bone skeleton. Returns the armature. Poses are plain bone rotations, so they can be edited."""
    import re
    path = os.path.join(HERE, 'sabit_fighters.blend')
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [kind.title()]
    col = dst.collections[0]
    bpy.context.scene.collection.children.link(col)
    top = next(o for o in col.objects if o.type == 'EMPTY')
    top.location = (0, 0, 0)
    arm = bpy.data.armatures.new(f'{kind.title()} rig')
    rig = bpy.data.objects.new(f'{kind.title()} rig', arm)
    deep = 0.17                                          # how far the pack stands off the back
    bpy.context.scene.collection.objects.link(rig)
    rig['sabit_fighter'] = kind
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for n, (h, t, up) in BONES.items():
        b = arm.edit_bones.new(n)
        b.head, b.tail = h, t
        b.roll = 0
        if up:
            b.parent = arm.edit_bones[up]
    bpy.ops.object.mode_set(mode='OBJECT')
    names = list(BONES)
    seg = {n: (np.array(BONES[n][0]), np.array(BONES[n][1])) for n in names}
    for o in [o for o in col.objects if o.type == 'MESH']:
        n = len(o.data.vertices)
        co = np.empty(n * 3, np.float32)
        o.data.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3).astype(float)
        part = o.name.split('.')[0].replace(kind.title(), '').strip()
        bone = next((b for pat, b in RIGID if re.search(pat, part)), None)
        if bone in ('arm', 'fore', 'hand', 'thigh', 'shin', 'foot'):
            bone += '.L' if co[:, 0].mean() > 0 else '.R'
        if bone == 'pack':
            deep = max(deep, co[:, 1].max())
        W = np.zeros((n, len(names)))
        if part in ('Leg Strap', 'Pauldron') or bone:
            if part == 'Leg Strap':
                sd = '.L' if co[:, 0].mean() > 0 else '.R'
                k = np.clip((co[:, 2] - 0.49) / 0.06, 0, 1)
                W[:, names.index('thigh' + sd)], W[:, names.index('shin' + sd)] = k, 1 - k
            elif bone.startswith('arm'):               # shoulder shells follow half of the arm swing
                W[:, names.index(bone)], W[:, names.index('chest')] = 0.6, 0.4
            else:
                W[:, names.index(bone)] = 1
        else:
            x, z = co[:, 0], co[:, 2]
            if part == 'Trousers':
                use = ['pelvis', 'thigh.L', 'shin.L', 'thigh.R', 'shin.R']
            elif part == 'Poncho':
                use = ['spine', 'chest', 'arm.L', 'arm.R', 'pelvis']
            elif part in ('Scarf', 'Cowl'):
                use = ['chest', 'head']
            else:
                use = ['pelvis', 'spine', 'chest', 'arm.L', 'fore.L', 'arm.R', 'fore.R']
            D = np.stack([_segment(co, *seg[b]) for b in use], 1)
            for j, b in enumerate(use):                  # keep each limb on its own side
                if b.endswith('.L'):
                    D[x < -0.005, j] = 9
                if b.endswith('.R'):
                    D[x > 0.005, j] = 9
                if b.startswith('arm') and part != 'Poncho':
                    D[np.abs(x) < 0.15, j] += 0.10
                if b in ('spine', 'chest', 'pelvis') and part == 'Jacket':
                    D[:, j] = np.maximum(D[:, j] - 0.10, 0.004) + np.clip(np.abs(x) - 0.19, 0, 1) * 3
                if b == 'pelvis' and part == 'Trousers':
                    D[:, j] = np.maximum(D[:, j] - 0.07, 0.004) + np.clip(0.90 - z, 0, 1) * 2.2
            w = 1 / (D + 0.012) ** (4 if part != 'Poncho' else 2.2)
            w /= w.sum(1, keepdims=True)
            for j, b in enumerate(use):
                W[:, names.index(b)] = w[:, j]
        for j, b in enumerate(names):
            q = np.round(W[:, j], 2)
            if q.max() <= 0.01:
                continue
            vg = o.vertex_groups.new(name=b)
            for val in np.unique(q[q > 0.01]):
                vg.add(np.nonzero(q == val)[0].tolist(), float(val), 'REPLACE')
        world = o.matrix_world.copy()
        o.parent = rig
        o.matrix_parent_inverse = Matrix()
        o.matrix_basis = Matrix.Translation((0, 0, 0))
        m = o.modifiers.new('Rig', 'ARMATURE')
        m.object = rig
    bpy.data.objects.remove(top)
    rig['pack_depth'] = deep - 0.17
    for pb in rig.pose.bones:
        pb.rotation_mode = 'XYZ'
    return rig


def _bend(rig, bone, rx=0.0, ry=0.0, rz=0.0):
    """Turns a bone about the world axes through its joint, from the standing pose. rx < 0 tips forward (towards -Y is positive)."""
    pb = rig.pose.bones[bone]
    rest = pb.bone.matrix_local.to_3x3()
    q = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), 'XYZ').to_matrix()
    pb.rotation_mode = 'QUATERNION'
    new = (rest.inverted() @ q @ rest).to_quaternion()
    if pb.rotation_quaternion.dot(new) < 0:
        new = -new
    pb.rotation_quaternion = new


# Time in seconds, tilt of the whole body, slide, then joints. Positive x turns the front of the body up, so a fall backwards is positive on the root.
FALL = (
    (0.00, 0, 0.00, {}),
    (0.10, 4, 0.02, {'chest': (14, 0, 10), 'head': (-20, 0, 8), 'arm.L': (-28, -14, 0), 'arm.R': (-34, 18, 0), 'fore.L': (-30, 0, 0), 'fore.R': (-36, 0, 0)}),
    (0.30, 10, 0.10, {'spine': (10, 0, 4), 'chest': (16, 0, 16), 'head': (-6, 0, -10), 'thigh.L': (-32, 0, 0), 'shin.L': (58, 0, 0), 'thigh.R': (-14, 0, 0), 'shin.R': (34, 0, 0), 'arm.L': (-52, -34, 0), 'arm.R': (-46, 38, 0), 'fore.L': (-42, 0, 0), 'fore.R': (-34, 0, 0)}),
    (0.50, 30, 0.24, {'spine': (4, 0, 4), 'chest': (6, 0, 12), 'head': (-14, 0, -6), 'thigh.L': (-62, 0, 8), 'shin.L': (88, 0, 0), 'thigh.R': (-48, 0, -6), 'shin.R': (76, 0, 0), 'arm.L': (-34, -44, 0), 'arm.R': (-52, 54, 0), 'fore.L': (-52, 0, 0), 'fore.R': (-30, 0, 0)}),
    (0.72, 68, 0.42, {'spine': (-6, 0, 2), 'chest': (-4, 0, 6), 'head': (-22, 0, 4), 'thigh.L': (-66, 0, 12), 'shin.L': (80, 0, 0), 'thigh.R': (-40, 0, -10), 'shin.R': (62, 0, 0), 'arm.L': (-34, -64, 0), 'arm.R': (-24, 66, 0), 'fore.L': (-30, 0, 0), 'fore.R': (-22, 0, 0)}),
    (0.86, 90, 0.52, {'spine': (0, 0, 0), 'chest': (2, 0, 0), 'head': (14, 0, 8), 'thigh.L': (-46, 0, 16), 'shin.L': (62, 0, 0), 'thigh.R': (-20, 0, -14), 'shin.R': (34, 0, 0), 'arm.L': (6, -58, 0), 'arm.R': (6, 60, 0), 'fore.L': (-10, 0, 0), 'fore.R': (-8, 0, 0)}),
    (1.02, 87, 0.54, {'spine': (-3, 0, 0), 'chest': (-5, 0, 0), 'head': (-10, 0, 16), 'thigh.L': (-34, 0, 20), 'shin.L': (52, 0, 0), 'thigh.R': (-10, 0, -16), 'shin.R': (18, 0, 0), 'arm.L': (-8, -50, 0), 'arm.R': (-10, 52, 0), 'fore.L': (-22, 0, 0), 'fore.R': (-20, 0, 0)}),
    (1.25, 90, 0.55, {'spine': (0, 0, 0), 'chest': (0, 0, 0), 'head': (4, 0, 24), 'thigh.L': (-26, 0, 26), 'shin.L': (46, 0, 0), 'thigh.R': (-4, 0, -18), 'shin.R': (8, 0, 0), 'arm.L': (4, -46, 0), 'arm.R': (3, 50, 0), 'fore.L': (-8, 0, 0), 'fore.R': (-12, 0, 0)}),
)


def _lowest(rig, only=None):
    dg = bpy.context.evaluated_depsgraph_get()
    lo = 1e9
    for o in rig.children:
        if o.type != 'MESH' or 'Antenna' in o.name or 'Poncho' in o.name or (only and not any(k in o.name for k in only)):
            continue
        e = o.evaluated_get(dg)
        n = len(e.data.vertices)
        c = np.empty(n * 3, np.float32)
        e.data.vertices.foreach_get('co', c)
        m = np.array(e.matrix_world)
        lo = min(lo, float((c.reshape(-1, 3) @ m[2, :3] + m[2, 3]).min()))
    return lo


def _settle(rig, joints, tilt, turn_root, z, amount):
    """Finds the lean and limb angles that let a body lie on its pack with hips, hands and heels on the floor. amount 0..1 fades it in."""
    joints = {k: list(v) for k, v in joints.items()}

    def ground():
        bpy.context.view_layer.update()
        rig.location.z += z - _lowest(rig)
        bpy.context.view_layer.update()

    def solve(lo, hi, put, parts):
        """Bisects an angle until the named parts are just on the floor. lo is clear of it, hi is through it."""
        for _ in range(8):
            m = (lo + hi) / 2
            put(m)
            bpy.context.view_layer.update()
            lo, hi = (lo, m) if _lowest(rig, parts) < z + 0.004 else (m, hi)
        put(lo)
        return lo
    for s, legs in (('L', 0), ('R', 0)):                 # legs out of the way while the trunk settles
        _bend(rig, f'thigh.{s}', -40, 0, joints[f'thigh.{s}'][2])
    best = None
    for a in np.linspace(tilt, tilt - 16, 9):           # lean back until the hips rest too
        turn_root(a)
        ground()
        gap = _lowest(rig, ('Belt',)) - z
        if best is None or gap < best[0]:
            best = (gap, a)
        if gap < 0.03:
            break
    lean = tilt + (best[1] - tilt) * amount
    turn_root(best[1])
    ground()
    for s in 'LR':
        th, sh, ar, fo = (joints.setdefault(f'{b}.{s}', [0, 0, 0]) for b in ('thigh', 'shin', 'arm', 'fore'))
        a = solve(-60, 40, lambda v: _bend(rig, f'thigh.{s}', v, th[1], th[2]), (f'Boot.{s}', f'Sole.{s}'))
        th[0] += (a - th[0]) * amount
        a = solve(-60, 80, lambda v: _bend(rig, f'arm.{s}', v, ar[1], ar[2]), (f'Glove.{s}', f'Elbow Pad.{s}', f'Bracer.{s}', f'Knuckle Guard.{s}'))
        ar[0] += (a - ar[0]) * amount
        a = solve(-60, 60, lambda v: _bend(rig, f'fore.{s}', v, fo[1], fo[2]), (f'Glove.{s}', f'Bracer.{s}'))
        fo[0] += (max(a, -35) - fo[0]) * amount
    return joints, lean


def _drape(rig, cloth_ob, z):
    """Adds a 'draped' shape key: the cloth sinks onto whatever lies under it in the current pose."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    V, F = [], []
    for o in rig.children:
        if o is cloth_ob or o.type != 'MESH' or any(k in o.name for k in ('Scarf', 'Cowl', 'Case', 'Scope')):
            continue
        e = o.evaluated_get(dg)
        b = len(V)
        V += [e.matrix_world @ v.co for v in e.data.vertices]
        F += [tuple(b + i for i in p.vertices) for p in e.data.polygons]
    tree = BVHTree.FromPolygons(V, F)
    e = cloth_ob.evaluated_get(dg)
    now = np.array([tuple(e.matrix_world @ v.co) for v in e.data.vertices])
    goal = now.copy()
    for i, p in enumerate(now):
        hit = tree.ray_cast(Vector(p), Vector((0, 0, -1)))[0]
        goal[i, 2] = max(z, hit.z if hit else z) + 0.014
        if p[2] < goal[i, 2]:
            goal[i, 2] = max(p[2], z + 0.006)
    me = cloth_ob.data
    ed = np.array([tuple(x.vertices) for x in me.edges])
    d = goal - now
    n = np.bincount(ed.ravel(), minlength=len(d))[:, None]
    for _ in range(14):                                  # share the drop between neighbours, so it folds instead of tearing
        s = np.zeros_like(d)
        np.add.at(s, ed[:, 0], d[ed[:, 1]])
        np.add.at(s, ed[:, 1], d[ed[:, 0]])
        d = 0.45 * d + 0.55 * s / np.maximum(n, 1)
    after = now + d
    after[:, 2] = np.maximum(after[:, 2], z + 0.006)
    d = after - now
    world = np.array(rig.matrix_world)
    names = {g.index: g.name for g in cloth_ob.vertex_groups}
    mats = {k: (world @ np.array(rig.pose.bones[v].matrix @ rig.data.bones[v].matrix_local.inverted()))[:3, :3] for k, v in names.items()}
    base = cloth_ob.shape_key_add(name='Basis')
    key = cloth_ob.shape_key_add(name='draped')
    for i, v in enumerate(me.vertices):
        M = sum(g.weight * mats[g.group] for g in v.groups) / max(1e-6, sum(g.weight for g in v.groups))
        key.data[i].co = v.co + Vector(np.linalg.lstsq(M, d[i], rcond=0.2)[0])
    return key


def fall(rig, start=1, floor=None):
    """Hit in the chest, knees give, lands on the back and settles. Every key is lowered or raised until the body touches the floor. Returns the last frame."""
    fps = bpy.context.scene.render.fps
    base = rig.matrix_world.copy()
    z = base.translation.z if floor is None else floor
    rig.rotation_mode = 'QUATERNION'
    keep = bpy.context.scene.frame_current
    last = None
    for t, tilt, slide, joints in FALL:
        f = start + t * fps

        def lean(a):                                     # tips about the heels, sliding a little the way the shot was going
            rig.rotation_quaternion = base.to_quaternion() @ Quaternion((1, 0, 0), math.radians(-a))
            rig.location = base @ Vector((0, slide, 0))

        def pose(j):
            for b in BONES:
                _bend(rig, b, *j.get(b, (0, 0, 0)))
        pose(joints)
        pack = rig.pose.bones['pack']
        pack.location = pack.bone.matrix_local.to_3x3().inverted() @ Vector((0, -rig['pack_depth'] * {0.86: 0.7, 1.02: 0.85, 1.25: 1.0}.get(t, 0.0), 0))      # straps give when the body lands on it
        pack.keyframe_insert('location', frame=f)
        amount = {0.86: 0.4, 1.02: 0.75, 1.25: 1.0}.get(t, 0.0)
        if amount:
            lean(tilt)
            joints, tilt = _settle(rig, joints, 90, lean, z, amount)
            pose(joints)
        lean(tilt)
        if last is not None and last.dot(rig.rotation_quaternion) < 0:
            rig.rotation_quaternion = -rig.rotation_quaternion
        last = rig.rotation_quaternion.copy()
        bpy.context.view_layer.update()
        rig.location.z += z - _lowest(rig)
        rig.keyframe_insert('location', frame=f)
        rig.keyframe_insert('rotation_quaternion', frame=f)
        for pb in rig.pose.bones:
            pb.keyframe_insert('rotation_quaternion', frame=f)
    bpy.context.view_layer.update()
    for o in rig.children:                               # loose cloth settles over the body
        if o.type == 'MESH' and 'Poncho' in o.name:
            k = _drape(rig, o, z)
            for t, v in ((0.62, 0.0), (0.86, 0.75), (1.25, 0.95), (1.5, 1.0)):
                k.value = v
                k.keyframe_insert('value', frame=start + t * fps)
    bpy.context.scene.frame_set(keep)
    return int(start + FALL[-1][0] * fps)


# ------------------------------------------------------------------ drops
def _bottom(ob, rot):
    """Half height of a prop below its middle, for a rotation."""
    lo = 0.0
    for v in ob['hull']:
        lo = min(lo, (rot @ Vector(v)).z)
    return -lo


def _centre(root, size=1.0):
    """Wraps a prop in an empty at its middle, so it tumbles properly."""
    bpy.context.view_layer.update()
    P = [o.matrix_world @ Vector(c) for o in root.children_recursive if o.type == 'MESH' for c in o.bound_box]
    lo, hi = (Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max))
    mid = (lo + hi) / 2
    e = sg._root(root.name + ' drop')
    e['hull'] = [tuple((p - mid) * size) for p in P]
    root.parent = e
    root.location = root.location - mid
    e.scale = (size,) * 3
    return e


def toss(prop, origin, velocity, rest, start=1, floor=0.0, spin=(9, 4, 2), bounce=0.34, show=True):
    """Throws a prop, bounces it and lays it down in its rest rotation. Keys every frame. Returns (landing frame, last frame, resting place)."""
    fps = bpy.context.scene.render.fps
    e = prop if 'hull' in prop else _centre(prop)
    rest = Euler(rest).to_quaternion()
    p, v = Vector(origin), Vector(velocity)
    dt = 1 / fps / 4
    path, hits = [p.copy()], []
    speed = Vector(spin)
    ang = [0.0]
    a = 0.0
    k = 1.0
    size = _bottom(e, rest.to_matrix())
    n = 0
    while n < 4 * fps * 3:
        n += 1
        v.z -= 9.81 * dt
        p = p + v * dt
        a += k * dt
        lift = size * (1.0 if len(hits) > 1 else 1.12)
        if p.z < floor + lift and v.z < 0:
            hits.append(n)
            p.z = floor + lift
            v = Vector((v.x * 0.55, v.y * 0.55, -v.z * bounce))
            k *= 0.45
            if v.z < 0.28:
                break
        path.append(p.copy())
        ang.append(a)
    end, total = path[-1].copy(), ang[-1]
    end.z = floor + size
    e.rotation_mode = 'QUATERNION'
    last = None
    count = math.ceil(len(path) / 4)
    for i in range(count + 4):
        j = min(i * 4, len(path) - 1)
        u = min(1.0, i / count)
        left = total - ang[j]                            # unwinds to nothing as it settles, so it always lands flat
        q = (Euler([s * left for s in speed]).to_quaternion() @ rest) if i < count else rest
        if last and last.dot(q) < 0:
            q = -q
        last = q
        at = path[j].copy() if i < count else end
        at.z = max(at.z, floor + _bottom(e, q.to_matrix()))
        e.location, e.rotation_quaternion = at, q
        e.keyframe_insert('location', frame=start + i)
        e.keyframe_insert('rotation_quaternion', frame=start + i)
    if show and start > 1:
        for f, on in ((start - 1, False), (start, True)):
            for c in e.children_recursive:
                c.hide_render = c.hide_viewport = not on
                c.keyframe_insert('hide_render', frame=f)
                c.keyframe_insert('hide_viewport', frame=f)
    return int(start + (hits[0] if hits else 0) / 4), start + count, end


def ring(at, color, start=1, radius=0.42, name='pickup ring'):
    """The game's pick-up light: a ring on the ground that opens and then breathes."""
    key = f'SABIT ring {color}'
    mat = bpy.data.materials.get(key)
    if not mat:
        mat = bpy.data.materials.new(key)
        mat.use_nodes = True
        mat.node_tree.nodes.clear()
        g = sk.Graph(mat.node_tree)
        pw = g.node('ShaderNodeAttribute', {'attribute_name': 'power', 'attribute_type': 'OBJECT'}).outputs['Fac']
        r = g.v('LENGTH', g.v('MULTIPLY', g.node('ShaderNodeTexCoord').outputs['Object'], (1, 1, 0)))
        line = g.m('MULTIPLY', g.smooth(r, 0.895, 0.93), g.smooth(r, 1.0, 0.965))
        halo = g.m('MULTIPLY', g.smooth(r, 0.45, 0.95, 0.0, 0.03), g.smooth(r, 1.0, 0.93))
        glow = g.node('ShaderNodeEmission', Color=sk.lin(color), Strength=g.m('MULTIPLY', pw, 7.0)).outputs[0]
        mx = g.node('ShaderNodeMixShader', Fac=g.m('MINIMUM', g.m('MULTIPLY', g.m('ADD', line, halo), pw), 1.0))
        mat.node_tree.links.new(g.node('ShaderNodeBsdfTransparent').outputs[0], mx.inputs[1])
        mat.node_tree.links.new(glow, mx.inputs[2])
        mat.node_tree.links.new(mx.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Surface'])
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=1.0, segments=96)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(f'SABIT {name}', me)
    bpy.context.scene.collection.objects.link(o)
    o.location = Vector((at[0], at[1], at[2] + 0.006))
    o.visible_shadow = False
    lamp = bpy.data.objects.new('ring light', bpy.data.lights.new('ring light', 'POINT'))
    bpy.context.scene.collection.objects.link(lamp)
    lamp.parent, lamp.location, lamp.data.color, lamp.data.shadow_soft_size = o, (0, 0, 0.12 / radius), sk.lin(color)[:3], 0.15
    fps = bpy.context.scene.render.fps
    for t, s, w in ((-0.02, 0.05, 0.0), (0.0, 0.2, 1.4), (0.16, 1.08, 1.2), (0.26, 1.0, 0.9), (0.9, 1.0, 0.7), (1.5, 1.0, 0.95), (2.1, 1.0, 0.7), (2.7, 1.0, 0.95)):
        f = start + t * fps
        o.scale = (radius * s,) * 3
        o['power'] = w
        lamp.data.energy = w * 1.6
        o.keyframe_insert('scale', frame=f)
        o.keyframe_insert('["power"]', frame=f)
        lamp.data.keyframe_insert('energy', frame=f)
    return o


def dust(at, start=1, size=0.35, seed=1, amount=1.0, life=0.9, color=(0.50, 0.44, 0.36, 1)):
    """A low puff where something lands: a small volume carved with erosion noise."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1)
    o = bpy.context.object
    o.name = 'SABIT landing dust'
    m = bpy.data.materials.new('SABIT landing dust')
    m.use_nodes = True
    m.node_tree.nodes.clear()
    g = sk.Graph(m.node_tree)
    p = g.node('ShaderNodeTexCoord').outputs['Object']
    fade = g.node('ShaderNodeAttribute', {'attribute_name': 'fade', 'attribute_type': 'OBJECT'}).outputs['Fac']
    e = g.group(sk.erosion_group(), Vector=g.v('ADD', p, (seed * 3.7, seed * 1.3, 0)), Scale=1.5, Erosion=1.0, Gully_Frequency=2.2).outputs['Height']
    r = g.v('LENGTH', p)
    shape = g.m('MULTIPLY', g.smooth(r, 1.0, 0.45), g.smooth(e, 0.42, 0.68))
    vol = g.node('ShaderNodeVolumePrincipled', Color=color, Density=g.m('MULTIPLY', g.m('MULTIPLY', shape, fade), 9.0 * amount / size * 0.5), Anisotropy=0.35)
    m.node_tree.links.new(vol.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Volume'])
    o.data.materials.append(m)
    fps = bpy.context.scene.render.fps
    for i in range(13):
        t = i / 12
        s = size * (0.25 + 0.95 * t ** 0.45)
        o.location = Vector(at) + Vector((0, 0, s * 0.22 + 0.10 * t * size))
        o.scale = (s, s, s * 0.42)
        o['fade'] = (1 - t) ** 1.5 * min(1.0, t * 9 + 0.2)
        f = start + t * life * fps
        o.keyframe_insert('location', frame=f)
        o.keyframe_insert('scale', frame=f)
        o.keyframe_insert('["fade"]', frame=f)
    for f, h in ((start - 1, True), (start, False), (start + life * fps + 1, True)):
        o.hide_render = o.hide_viewport = h
        o.keyframe_insert('hide_render', frame=f)
        o.keyframe_insert('hide_viewport', frame=f)
    return o


def _items(what):
    """(prop, start offset from the hip, velocity, rest rotation, spin) for one kind of drop. Forward is -Y."""
    h = math.pi / 2
    if what == 'armor':
        return [(plate(hits=0), (0.04, -0.24, 1.22), (0.20, -1.25, 1.5), (-h + 0.0, 0, 0.35), (6.5, 2.0, 1.2))]
    if what == 'grenade':
        return [(sg.grenade('sabog'), (0.20, -0.16, 0.98), (0.10, -1.25, 1.7), (h, 0, 0.7), (11, 3, 2)), (sg.grenade('usok'), (-0.20, -0.14, 0.98), (-0.42, -0.95, 1.5), (h, 0, -0.5), (8, -4, 3)),
                (sg.grenade('kidlat'), (0.05, -0.20, 1.02), (0.52, -0.80, 1.9), (h, 0, 1.9), (9, 5, -3))]
    if what == 'ammo':
        rng = random.Random(8)
        out = [(ammo_can(), (-0.02, -0.24, 0.98), (0.02, -1.05, 1.1), (0, 0, 0.45), (3.0, 1.6, 0.6)), (magazine(), (0.18, -0.20, 1.08), (0.62, -0.90, 1.6), (0, h, 0.5), (8, 3, 2)), (magazine(), (-0.16, -0.20, 1.08), (-0.55, -1.15, 1.5), (0, -h, -0.8), (7, -4, 2))]
        for i in range(7):
            out.append((cartridge(), (rng.uniform(-0.1, 0.1), -0.22, 1.05), (rng.uniform(-0.8, 0.8), rng.uniform(-1.5, -0.5), rng.uniform(1.2, 2.3)), (h, 0, rng.uniform(0, 6)), (rng.uniform(9, 16), 6, 3)))
        return out
    raise ValueError(f'unknown drop: {what}')


def drop(what, at=(0, 0, 0), start=1, turn=0.0, floor=None, water=None, light=True, puff=True):
    """Throws the items out of a body standing at `at`. water is a sk.flood() surface: every landing sends a ring wave through it."""
    at = Vector(at)
    z = at.z if floor is None else floor
    rot = Matrix.Rotation(turn, 3, 'Z')
    made, main = [], None
    for i, (prop, off, vel, rest, spin) in enumerate(_items(what)):
        e = _centre(prop)
        rq = (Matrix.Rotation(turn, 3, 'Z') @ Euler(rest).to_matrix()).to_euler()
        land, end, place = toss(e, at + rot @ Vector(off), rot @ Vector(vel), rq, start + (i % 4), z, spin)
        made.append(e)
        big = i == 0 or what != 'ammo' or i < 3
        if puff and big and water is None:
            dust((place.x, place.y, z), land, 0.34 if what != 'grenade' else 0.2, i + 1, 0.8)
        if water is not None and i < 3:
            sb.ripple(water, (place.x, place.y, z), land, height=0.010 if big else 0.004, speed=0.9, wavelength=0.13)
        if main is None:
            main = (place, end)
    out = {'props': made, 'rest': main[0], 'end': main[1]}
    if light:
        spots = [main] if what != 'grenade' else [(Vector(e.location), main[1] + 2 * k) for k, e in enumerate(made)]
        out['rings'] = [ring((p.x, p.y, z), ACCENT[what], f, 0.34 if what != 'grenade' else 0.16) for p, f in spots]
    return out


def kill(rig, what=None, start=1, floor=None, water=None, light=True):
    """The whole event: the enemy is hit, falls on its back, and the item breaks loose a moment later."""
    what = what or DROPS[rig['sabit_fighter']]
    place, turn = rig.matrix_world.translation.copy(), rig.matrix_world.to_euler().z
    end = fall(rig, start, floor)
    fps = bpy.context.scene.render.fps
    d = drop(what, place, int(start + 0.22 * fps), turn, floor, water, light)
    z = place.z if floor is None else floor
    back = Matrix.Rotation(turn, 3, 'Z') @ Vector((0, 1.35, 0))
    hit = (place.x + back.x, place.y + back.y, z)
    if water is None:
        dust(hit, int(start + 0.84 * fps), 0.75, 9, 0.7, 1.1)
    else:
        sb.ripple(water, hit, int(start + 0.84 * fps), height=0.018, speed=1.6, wavelength=0.34)
    d['end'] = max(end, d['end'])
    return d


# ------------------------------------------------------------------ putting armour on, first person
J = ('thumb0', 'thumb1', 'thumb2') + tuple(f'{f}{k}' for f in ('index', 'middle', 'ring', 'pinky') for k in (1, 2, 3))
OPEN = [0.10, 0.10, 0.10, 0.20, 0.20, 0.16, 0.04, 0.24, 0.14, 0.18, 0.00, 0.26, 0.16, 0.22, -0.01, 0.30, 0.18, 0.28, -0.03, 0.34, 0.20]
RELAX = [0.10, 0.10, 0.10, 0.40, 0.35, 0.42, 0.03, 0.55, 0.32, 0.50, 0.00, 0.62, 0.36, 0.56, -0.01, 0.68, 0.40, 0.62, -0.03, 0.72, 0.42]


def _hand_values(hand, wrist, fingers, back, elbow, a):
    """Wrist place, finger direction, back of the hand and elbow in game axes (x right, y up, -z forward), plus 21 bend angles, as Hand.pose() values."""
    z = -Vector(fingers).normalized()
    y = Vector(back)
    y = (y - z * y.dot(z)).normalized()
    x = y.cross(z)
    q = Matrix((x, y, z)).transposed().to_quaternion()
    fz = (Vector(elbow) - Vector(wrist)).normalized()
    fy = (y - fz * y.dot(fz)).normalized()
    fq = q.inverted() @ Matrix((fy.cross(fz), fy, fz)).transposed().to_quaternion()
    s = 1 if hand.side == 'left' else -1
    out = [*wrist, q.x, q.y, q.z, q.w, fq.x, fq.y, fq.z, fq.w]

    def add(n, rx, ry=0.0, rz=0.0):
        r = hand.rest[n].to_quaternion() @ (Matrix.Rotation(rx, 3, 'X') @ Matrix.Rotation(ry * s, 3, 'Y') @ Matrix.Rotation(rz * s, 3, 'Z')).to_quaternion()
        out.extend((r.x, r.y, r.z, r.w))
    add('thumb0', a[0], a[1], a[2])
    add('thumb1', -a[3])
    add('thumb2', -a[4])
    for i in range(4):
        k = 5 + i * 4
        for j, (m, sp) in enumerate(((a[k], a[k + 1]), (a[k + 2], 0), (a[k + 3], 0))):
            add(J[3 + i * 3 + j], -m, sp)
    return out


def _mixkeys(keys, t):
    """Smooth interpolation through rows of numbers. Runs through inner keys, rests at the ends."""
    T = [k[0] for k in keys]
    t = min(max(t, T[0]), T[-1])
    i = min(max(0, sum(1 for x in T if x <= t) - 1), len(T) - 2)
    a, b, z, c = keys[i], keys[i + 1], keys[max(0, i - 1)], keys[min(len(keys) - 1, i + 2)]
    d = b[0] - a[0]
    u = (t - a[0]) / d
    A, B, Z, C = (np.array(k[1], float) for k in (a, b, z, c))
    va = np.zeros_like(A) if i == 0 else (B - Z) / (b[0] - z[0]) * d
    vb = np.zeros_like(A) if i + 2 == len(keys) else (C - A) / (c[0] - a[0]) * d
    # Two equal neighbours mean a hold: no overshoot.
    va, vb = np.where(np.abs(B - A) < 1e-6, 0, va), np.where(np.abs(B - A) < 1e-6, 0, vb)
    return (2 * u ** 3 - 3 * u * u + 1) * A + (u ** 3 - 2 * u * u + u) * va + (3 * u * u - 2 * u ** 3) * B + (u ** 3 - u * u) * vb


# Left hand holding a plate by its upper left edge, solved against the model. Plate turned so its body side faces the player.
PLATE_GRIP = {'p': [-0.1907, 0.058, 0.0023], 'q': [-0.3185, -0.2394, 0.69, 0.6043],
              'a': [0.178, -0.403, 0.208, 0.448, 0.317, 1.048, 0.039, 0.536, 0.232, 0.956, -0.004, 0.494, 0.21, 0.874, 0.0, 0.386, 0.201, 0.847, -0.033, 0.337, 0.187]}
VEST = Vector((0, -0.470, -0.140))                        # chest middle seen from the eye, game axes
LIP = VEST.y + 0.160
# time: plate x, y, z, then pitch, yaw, roll (game axes, from the eye)
PLATE_KEYS = (
    (0.30, (-0.30, -0.60, -0.26, 0.35, 0.55, 0.50)), (0.42, (-0.19, -0.36, -0.38, 0.15, 0.62, 0.30)), (0.56, (-0.055, -0.145, -0.47, -0.12, 0.40, 0.04)), (0.68, (-0.040, -0.125, -0.46, -0.16, 0.26, 0.00)),
    (0.84, (-0.004, -0.150, -0.335, 0.10, 0.05, -0.02)), (0.92, (0.000, -0.205, -0.290, 0.03, 0.0, 0.0)), (1.02, (0.000, -0.338, -0.284, 0.0, 0.0, 0.0)), (1.08, (0.000, -0.352, -0.283, 0.0, 0.0, 0.0)),
    (1.17, (0.000, -0.352, -0.283, 0.0, 0.0, 0.0)), (1.24, (0.000, -0.488, -0.282, 0.0, 0.0, 0.0)), (1.95, (0.000, -0.488, -0.282, 0.0, 0.0, 0.0)))
# time: elbow while holding
ELBOW_KEYS = ((0.30, (-0.42, -0.74, 0.02)), (0.56, (-0.36, -0.46, -0.12)), (0.68, (-0.36, -0.44, -0.12)), (0.92, (-0.44, -0.33, -0.10)), (1.10, (-0.45, -0.36, -0.08)))
# time: wrist, fingers, back of hand, elbow while the hand is free
FREE_KEYS = (
    (0.00, (-0.24, -0.40, -0.26, 0.2, -0.5, -0.8, -0.6, 0.6, -0.3, -0.36, -0.70, 0.02)), (0.22, (-0.33, -0.60, -0.16, 0.1, -0.8, -0.5, -0.8, 0.3, -0.4, -0.42, -0.72, 0.06)),
    (1.02, (-0.17, -0.27, -0.26, 0.75, -0.2, -0.6, -0.6, 0.3, -0.7, -0.45, -0.34, -0.08)), (1.10, (-0.105, -0.155, -0.235, 0.80, -0.25, -0.55, -0.15, 0.96, -0.2, -0.42, -0.30, -0.06)),
    (1.17, (-0.072, -0.168, -0.232, 0.84, -0.12, -0.52, -0.05, 0.99, -0.1, -0.41, -0.32, -0.05)), (1.24, (-0.070, LIP + 0.030, -0.238, 0.86, -0.06, -0.50, -0.02, 1.0, -0.06, -0.41, -0.42, -0.05)),
    (1.33, (-0.085, LIP + 0.070, -0.240, 0.80, -0.20, -0.55, -0.15, 0.97, -0.1, -0.41, -0.40, -0.05)), (1.41, (-0.068, LIP + 0.031, -0.240, 0.86, -0.04, -0.50, -0.02, 1.0, -0.04, -0.41, -0.42, -0.05)),
    (1.50, (-0.095, LIP + 0.060, -0.300, 0.60, -0.10, -0.78, -0.45, 0.85, -0.1, -0.38, -0.44, -0.06)), (1.95, (-0.10, -0.30, -0.40, 0.4, 0.0, -0.9, -0.8, 0.5, 0.0, -0.32, -0.52, -0.10)))
# time: gun shift x, y, z and turn x, y, z
GUN_KEYS = (
    (0.00, (0, 0, 0, 0, 0, 0)), (0.20, (0.060, -0.075, 0.020, -0.16, 0.10, -0.42)), (0.60, (0.075, -0.095, 0.030, -0.22, 0.12, -0.50)), (1.02, (0.078, -0.100, 0.032, -0.22, 0.12, -0.50)),
    (1.24, (0.080, -0.112, 0.034, -0.25, 0.12, -0.53)), (1.36, (0.077, -0.098, 0.032, -0.21, 0.12, -0.49)), (1.55, (0.055, -0.070, 0.020, -0.14, 0.08, -0.36)), (1.80, (-0.002, 0.004, 0.0, 0.02, 0.0, 0.03)), (1.95, (0, 0, 0, 0, 0, 0)))
# time: head pitch, yaw, roll in degrees, and dip
HEAD_KEYS = (
    (0.00, (0, 0, 0, 0)), (0.35, (-5, 3, 0.5, 0)), (0.60, (-11, 2, 1.2, 0)), (0.86, (-24, 0, 0.6, -0.004)), (1.16, (-27, 0, 0, -0.004)), (1.24, (-29.5, 0, -0.8, -0.016)), (1.34, (-26, 0, 0, -0.005)),
    (1.41, (-27, 0, -0.5, -0.010)), (1.60, (-12, 1, 0, 0)), (1.85, (0, 0, 0, 0)), (1.95, (0, 0, 0, 0)))
EQUIP_SECONDS = 1.95
EQUIP_CUES = {'hand leaves gun': 0.05, 'plate drawn': 0.34, 'plate shown': 0.60, 'over the pocket': 0.84, 'edge enters': 0.94, 'hand lets go': 1.05, 'pushed home': 1.24, 'pat': 1.41, 'hand on gun': 1.80}


def _game(v, e):
    """Position and pitch, yaw, roll in game axes to a Blender matrix."""
    r = (Matrix.Rotation(e[1], 3, 'Y') @ Matrix.Rotation(e[0], 3, 'X') @ Matrix.Rotation(e[2], 3, 'Z')).to_4x4()
    return Matrix.Translation(sw._vec(v)) @ (sw.SWAP @ r @ sw.SWAP.inverted())


def equip(start=1, gun='ar15', location=(0, 0, 1.65), turn=0.0, struck=0, fov=54.0):
    """First-person armour animation: gun drops aside, the left hand draws a plate, slides it into the carrier, pushes it home and pats it.

    location is the eye. Keys every frame for 1.95 s. Returns the parts, the camera and the last frame.
    """
    sc = bpy.context.scene
    fps = sc.render.fps
    you = sg._root('SABIT player')
    data = json.load(open(os.path.join(sw.ROOT, 'weapons', f'{gun}_reload.json')))
    first = data['clips']['tactical']['frames'][0]
    G = sw.load(gun)
    G.parent = you
    vest = carrier()
    vest.parent = you
    vest.location, vest.rotation_euler = sw._vec(VEST), (0, 0, math.pi)
    body = bust(vest)
    for v in body.data.vertices:                         # no neck in front of the camera
        if v.co.z > 0.175:
            v.co.z = 0.175 + (v.co.z - 0.175) * 0.05
    P = plate(struck)
    P.parent = you
    hands = {'right': sw.Hand(G, 'right'), 'left': sw.Hand(you, 'left')}
    for k, h in hands.items():
        h.side = k
    hands['right'].pose(first['right'], data['bones'])
    cam = bpy.data.cameras.new('SABIT First Person')
    eye = bpy.data.objects.new('SABIT First Person', cam)
    sc.collection.objects.link(eye)
    eye.parent = you
    cam.sensor_fit, cam.angle_y, cam.clip_start = 'VERTICAL', math.radians(fov), 0.02
    sc.camera = eye
    eye.rotation_mode = 'QUATERNION'
    hip = Vector(data['hip'])
    H = hands['left']
    zero = Vector((0, 0, 0))
    turned = Matrix.Rotation(math.pi, 4, 'Z')            # plate model to body side towards the player
    grip_q = Quaternion((PLATE_GRIP['q'][3], *PLATE_GRIP['q'][:3])).to_matrix()

    def blend(a, b, k):
        a, b = np.array(a, float), np.array(b, float)
        out = a * (1 - k) + b * k
        for i in [3] + list(range(7, len(a), 4)):
            s = 1 if a[i:i + 4] @ b[i:i + 4] >= 0 else -1
            q = a[i:i + 4] * (1 - k) + s * b[i:i + 4] * k
            out[i:i + 4] = q / np.linalg.norm(q)
        return out
    ease = lambda a, b, x: (lambda u: u * u * (3 - 2 * u))(min(1.0, max(0.0, (x - a) / (b - a))))
    n = int(round(EQUIP_SECONDS * fps))
    for i in range(n + 1):
        t, f = i / fps, start + i
        g = _mixkeys(GUN_KEYS, t)
        m = _game(hip + Vector(g[:3]), g[3:])
        sw._key(G, m.translation, m.to_quaternion(), f)
        pk = _mixkeys(PLATE_KEYS, t)
        pm = _game(pk[:3], pk[3:])
        loc, rot, _ = (pm @ turned).decompose()
        sw._key(P, loc, rot, f)
        # On the gun
        gm = (Matrix.Rotation(g[4], 3, 'Y') @ Matrix.Rotation(g[3], 3, 'X') @ Matrix.Rotation(g[5], 3, 'Z'))
        on = list(first['left'])
        w = hip + Vector(g[:3]) + gm @ Vector(on[:3])
        q = gm.to_quaternion() @ Quaternion((on[6], *on[3:6]))
        on[:7] = [*w, q.x, q.y, q.z, q.w]
        # Free
        fk = _mixkeys(FREE_KEYS, t)
        a = np.array(OPEN) if t > 1.0 else np.array(RELAX)
        if t > 1.0:
            a = np.array(OPEN) * 0.6 + np.array(RELAX) * 0.4 * (0.4 + 0.6 * ease(1.42, 1.6, t)) + np.array(OPEN) * 0.4 * (0.6 - 0.6 * ease(1.42, 1.6, t))
        free = _hand_values(H, fk[:3], fk[3:6], fk[6:9], fk[9:12], a)
        # Holding the plate
        pr = (Matrix.Rotation(pk[4], 3, 'Y') @ Matrix.Rotation(pk[3], 3, 'X') @ Matrix.Rotation(pk[5], 3, 'Z'))
        hr = pr @ grip_q
        hold = _hand_values(H, Vector(pk[:3]) + pr @ Vector(PLATE_GRIP['p']), -(hr @ Vector((0, 0, 1))), hr @ Vector((0, 1, 0)), _mixkeys(ELBOW_KEYS, t), PLATE_GRIP['a'])
        v = blend(on, free, ease(0.03, 0.20, t))
        v = blend(v, hold, ease(0.24, 0.32, t))
        v = blend(v, free, ease(1.02, 1.12, t))
        v = blend(v, on, ease(1.50, 1.80, t))
        H.pose([float(x) for x in v], data['bones'], f)
        h = _mixkeys(HEAD_KEYS, t)
        eye.location = sw._vec((0, h[3], 0))
        q = Euler((math.radians(90 + h[0]), math.radians(0), math.radians(h[1])), 'XYZ').to_quaternion() @ Quaternion((0, 0, 1), math.radians(h[2]))
        eye.rotation_quaternion = q
        eye.keyframe_insert('location', frame=f)
        eye.keyframe_insert('rotation_quaternion', frame=f)
    show = start + int(0.30 * fps)
    for f, on in ((start, False), (show, True)):
        for c in P.children_recursive:
            c.hide_render = c.hide_viewport = not on
            c.keyframe_insert('hide_render', frame=f)
            c.keyframe_insert('hide_viewport', frame=f)
    you.location, you.rotation_euler = location, (0, 0, turn)
    return {'player': you, 'gun': G, 'plate': P, 'carrier': vest, 'hands': hands, 'camera': eye, 'end': start + n}


if __name__ == '__main__':
    print(__doc__)
