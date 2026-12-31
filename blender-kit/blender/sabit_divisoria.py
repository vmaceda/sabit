"""SABIT Divisoria night market: finished blocks and props, built on the game's own plan.

    import sabit_stage as ss, sabit_divisoria as sd
    mods = ss.load("stages/divisoria/blockout/modules.json")
    sd.block(ss.module(mods, "straight-a"))
    sd.prop("stall_table", (4, 0, 0), turn=0.4)

Every wall, roof and opening stays where the game has it, so cover, hook points and collision still fit.
Metres, Z up (built internally in game axes Y up, north -Z, then converted on output).
"""
import json
import math
import os
import sys

try:
    import bpy
except ImportError:
    bpy = None
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

if bpy is not None:
    import sabit_intramuros as si
    import sabit_kit as sk
    import sabit_stage as ss
    si.TILE.update({
        'tarp_blue': 2.0,
        'market_floor_wet': 2.0,
        'jute_sack': 0.6,
        'corrugated_painted': 2.0,
        'viaduct_concrete': 2.0,
        'dark_timber': 2.0,
        'jeepney_paint': 2.0,
    })
else:
    si = sk = ss = None

LIMIT = 25000

CORRUGATED = 'corrugated_painted'
FLOOR = 'market_floor_wet'
TARP = 'tarp_blue'
SACK = 'jute_sack'
CONCRETE = 'viaduct_concrete'
TIMBER = 'dark_timber'
METAL = 'metal'
CLOTH = 'cloth'
PAINT = 'paint'
DARK = 'dark'
RUBBER = 'rubber'
GLOW = 'glow'

TILE = {
    CORRUGATED: 2.0,
    FLOOR: 2.0,
    TARP: 2.0,
    SACK: 0.6,
    CONCRETE: 2.0,
}
SMALL = (SACK,)                       # half the size is enough for these in the game

IRON = (0.032, 0.035, 0.038)
STEEL_COL = (0.28, 0.30, 0.33)
I3 = np.eye(3)

COBBLE = FLOOR                        # what build_kit.py treats as the street
WALL_SETS = (CORRUGATED, CONCRETE)    # the walls that close an opening
HORIZON = 'city'
LEAN_FROM = 3                         # every level keeps its windows; the smallest pieces go first
# These sheets come in many colours: their texture is used without its own, (how much colour stays, brightness), and the tint is the paint.
NEUTRAL = {CORRUGATED: (0.12, 3.4), TARP: (0.05, 2.3)}
BULB = np.array([1.0, 0.62, 0.30]) * 2.8      # what the game shines the 'glow' material with at night

WALL_TINTS = ['#8d8a82', '#9b968c', '#7f7d76', '#948e82']
CORR_TINTS = ['#4f7488', '#5f8792', '#4d6f62', '#8b4d3c', '#b3a88e', '#878f93', '#3f5d78', '#a07a4a']


def lin(h):
    return si.lin(h)


def _rnd(*k):
    return si._rnd(*k)


def _turn_y(a):
    return si._turn_y(a)


def divisoria_material(name):
    """Creates or returns a Divisoria PBR material named literally `name`."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name in TILE:
        weather = {FLOOR: 0.0, TARP: 0.08, SACK: 0.08, CORRUGATED: 0.14, CONCRETE: 0.22}.get(name, 0.15)
        m = sk.pbr(name, relief='bump', weather=weather)
        m.name = name
        if name in NEUTRAL:
            keep, gain = NEUTRAL[name]
            for n in [n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image and 'basecolor' in n.image.filepath]:
                h = m.node_tree.nodes.new('ShaderNodeHueSaturation')
                h.inputs['Saturation'].default_value, h.inputs['Value'].default_value = keep, gain
                ends = [l.to_socket for l in n.outputs['Color'].links]
                m.node_tree.links.new(n.outputs['Color'], h.inputs['Color'])
                for e in ends:
                    m.node_tree.links.new(h.outputs['Color'], e)
    else:
        m = bpy.data.materials.new(name)
        m.use_nodes = True

    t = m.node_tree
    b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    tint = t.nodes.new('ShaderNodeVertexColor')
    tint.layer_name = 'Tint'
    colour = b.inputs['Base Color']

    def times(a, c, fac=1.0, mode='MULTIPLY'):
        x = t.nodes.new('ShaderNodeMix')
        x.data_type, x.blend_type = 'RGBA', mode
        x.inputs[0].default_value = fac
        for s, q in ((x.inputs[6], a), (x.inputs[7], c)):
            if isinstance(q, tuple):
                s.default_value = q
            else:
                t.links.new(q, s)
        return x

    if colour.links:
        t.links.new(times(colour.links[0].from_socket, tint.outputs[0]).outputs[2], colour)
    else:
        t.links.new(tint.outputs[0], colour)

    if name == METAL:
        b.inputs['Roughness'].default_value = 0.42
        b.inputs['Metallic'].default_value = 0.88
    elif name == PAINT:
        b.inputs['Roughness'].default_value = 0.26
        b.inputs['Metallic'].default_value = 0.12
        if 'Coat Weight' in b.inputs:
            b.inputs['Coat Weight'].default_value = 0.40
            b.inputs['Coat Roughness'].default_value = 0.12
    elif name == DARK:
        b.inputs['Roughness'].default_value = 0.08
        b.inputs['Metallic'].default_value = 0.08
    elif name == RUBBER:
        b.inputs['Roughness'].default_value = 0.82
        b.inputs['Metallic'].default_value = 0.0
    elif name in (CLOTH, TARP):
        if name == CLOTH:
            b.inputs['Roughness'].default_value = 0.55
            b.inputs['Metallic'].default_value = 0.0
        if 'Subsurface Weight' in b.inputs:
            b.inputs['Subsurface Weight'].default_value = 0.24
    elif name == GLOW:
        b.inputs['Roughness'].default_value = 0.22
        b.inputs['Metallic'].default_value = 0.0
        t.links.new(times(tint.outputs[0], (*BULB / 2.8, 1)).outputs[2], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = 0.9
    return m


class DivisoriaModel(si.Model if si else object):
    """si.Model subclass that assigns Divisoria materials."""

    @staticmethod
    def material(name):
        return divisoria_material(name)

    def add(self, mat, v, faces, at=(0, 0, 0), turn=I3, tint=(1, 1, 1), uv='wall', smooth=False, normal=None):
        """Faces with a back get corner points of their own for it: a mesh may not hold the same face twice."""
        seen, back, front = set(), [], []
        for f in faces:
            k = tuple(sorted(f))
            (back if k in seen else front).append(tuple(f))
            seen.add(k)
        if back and normal is None:
            v = np.asarray(v, float)
            n = len(v)
            front += [tuple(i + n for i in f) for f in back]
            v, tint = np.vstack([v, v]), np.asarray(tint, float)
            tint = tint if tint.ndim == 1 else np.vstack([tint, tint])
            uv = uv if isinstance(uv, str) else list(uv) * 2
        super().add(mat, v, front if normal is None else faces, at, turn, tint, uv, smooth, normal)

    def objects(self, name, parent=None):
        self._part_planes()
        self._part_planes()
        root = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(root)
        root.parent = parent
        for mat, p in self.parts.items():
            v = np.vstack(p.v)
            v = np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)
            f3 = np.vstack(p.f3) if p.f3 else np.zeros((0, 3), int)
            f4 = np.vstack(p.f4) if p.f4 else np.zeros((0, 4), int)
            join = lambda a, b, k: np.vstack([np.concatenate(q).reshape(-1, k) for q in (a, b) if q])
            uv, nn, col = join(p.u3, p.u4, 2), join(p.n3, p.n4, 3), join(p.c3, p.c4, 3)
            me = bpy.data.meshes.new(f'{name} {mat}')
            me.vertices.add(len(v))
            me.vertices.foreach_set('co', v.ravel())
            me.loops.add(f3.size + f4.size)
            me.loops.foreach_set('vertex_index', np.concatenate([f3.ravel(), f4.ravel()]))
            me.polygons.add(len(f3) + len(f4))
            me.polygons.foreach_set('loop_start', np.concatenate([np.arange(len(f3)) * 3, f3.size + np.arange(len(f4)) * 4]))
            me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.ravel())
            me.color_attributes.new('Tint', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', np.hstack([col, np.ones((len(col), 1))]).ravel())
            me.update(calc_edges=True)
            me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
            me.normals_split_custom_set(np.stack([nn[:, 0], -nn[:, 2], nn[:, 1]], 1).tolist())
            me.materials.append(self.material(mat))
            o = bpy.data.objects.new(f'{name} {mat}', me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
        return root


# ------------------------------------------------------------------ small things
SIGNS = {
    'cloth': ['LUCKY CLOTH', 'RIBBON HOUSE', 'GOOD CUT', 'LACE & BUTTONS', 'BOLT & NEEDLE'],
    'fruit': ['MANGO ROW', 'SWEET CORNER', 'GREEN BASKET', 'SUNRISE FRUIT', 'COCO STAND'],
    'bread': ['MORNING BREAD', 'WARM OVEN', 'HOT ROLLS', 'SUGAR CRUST'],
    'sacks': ['BULK RICE', 'TWO STAR RICE', 'GRAIN DEPOT', 'SALT & SUGAR'],
    'basins': ['BASIN CITY', 'PAIL & TUB', 'BRIGHT PLASTIC', 'HOME WARES'],
    'bags': ['BAG CORNER', 'EASY LUGGAGE', 'SCHOOL BAGS', 'CARRY ALL'],
    'shoes': ['SUNNY SLIPPERS', 'HAPPY FEET ROW', 'SHOE LANE'],
    'lamps': ['STAR LANTERNS', 'BRIGHT NIGHT', 'LIGHTS & WIRE'],
    'store': ['STORAGE 12', 'WAREHOUSE B', 'BAY 7', 'NORTH DEPOT', 'CARGO DESK', 'FREIGHT 24'],
}
BLADES = ['OPEN LATE', 'WHOLESALE', 'BARGAIN', 'TAILOR', 'REPAIRS', 'BUTTONS', 'NOODLES', 'PAWN', 'KEYS CUT', 'TOYS']
MIXED = ['cloth', 'fruit', 'basins', 'bags', 'shoes', 'sacks', 'lamps', 'bread']
THEME = {
    'straight-a': MIXED, 'straight-b': ['store', 'sacks', 'store', 'basins'], 'corner-a': ['basins', 'bags', 'cloth'], 'corner-b': ['bread', 'bread', 'fruit'],
    'tee-a': ['cloth', 'cloth', 'bags'], 'tee-b': ['fruit', 'fruit', 'sacks'], 'crossing-a': MIXED, 'crossing-b': ['lamps', 'shoes', 'bags', 'bread'],
    'dense-a': ['cloth', 'bags', 'shoes', 'lamps'], 'dense-b': ['store', 'sacks', 'store'], 'dense-c': MIXED, 'plaza': ['bread', 'bags', 'fruit', 'shoes'],
    'high': ['shoes', 'lamps', 'cloth', 'basins'], 'base': ['store'], 'edge': ['store', 'sacks'], 'edge-corner': ['store'],
}
GOODS = ['#c8322a', '#2560a8', '#e0862c', '#3f8f4a', '#e2bd38', '#e6dfd0', '#8f3f8a', '#2a8f96', '#e07aa0']
PAINTS = ['#a8322a', '#1f4f8a', '#e2b23a', '#2f7a4a', '#d8d2c4', '#c8672a', '#5a2f6a']
_letters = {}


def pick(seq, *k):
    return seq[int(_rnd(*k) * 7919) % len(seq)]


def sheet_tint(h):
    """Tint that gives a neutral sheet the colour h: its own mean is about half grey."""
    return lin(h) / 0.5


def shine(h, k):
    """Tint for the 'glow' material that comes out near the colour h, k times as bright as paper in daylight."""
    return np.clip(lin(h) * k / BULB, 0, 1)


def _letter(ch):
    """One flat capital, 1 high and centred: (points, triangles, width)."""
    if ch not in _letters:
        c = bpy.data.curves.new('letter', 'FONT')
        c.body, c.align_x, c.align_y, c.resolution_u, c.size, c.offset = ch, 'CENTER', 'CENTER', 1, 1.0, 0.025
        o = bpy.data.objects.new('letter', c)
        bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        me.calc_loop_triangles()
        v = np.array([p.co[:] for p in me.vertices])
        lo, hi = v.min(0), v.max(0)
        v = (v - (lo + hi) / 2) / 0.72
        _letters[ch] = (v[:, :2], [tuple(q.vertices) for q in me.loop_triangles], (hi[0] - lo[0]) / 0.72)
        bpy.data.objects.remove(o)
        bpy.data.curves.remove(c)
    return _letters[ch]


def write(m, mat, words, at, wide, tall, tint, down=False):
    """Words in the plane of the current frame, looking along +z, as large as they fit."""
    L = [None if ch == ' ' else _letter(ch) for ch in words]
    if down:
        L = [q for q in L if q]
        step = tall / len(L)
        size = min(step * 0.8, wide * 0.8)
        for n, (v, f, _) in enumerate(L):
            m.add(mat, [(x * size, y * size + ((len(L) - 1) / 2 - n) * step, 0) for x, y in v], f, at, tint=tint)
        return
    gap = 0.16
    run = sum((0.42 if q is None else q[2] + gap) for q in L) - gap
    size = min(tall, wide / run)
    x0, v, f = -run * size / 2, [], []
    for q in L:
        if q is None:
            x0 += 0.42 * size
            continue
        f += [tuple(i + len(v) for i in t) for t in q[1]]
        v += [(x0 + (q[2] / 2 + x) * size, y * size, 0) for x, y in q[0]]
        x0 += (q[2] + gap) * size
    m.add(mat, v, f, at, tint=tint)


def quad(m, mat, x0, x1, y0, y1, z, tint, turn=False, both=False):
    """An upright panel looking along +z. turn: the texture lies on its side."""
    v = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    t = TILE.get(mat, 1.0)
    uv = [((y if turn else x) / t, (x if turn else y) / t) for x, y, _ in v]
    m.add(mat, v, [(0, 1, 2, 3)] + ([(3, 2, 1, 0)] if both else []), tint=tint, uv=uv)


def flat(m, mat, x0, x1, z0, z1, y, tint, up=True):
    f = (0, 3, 2, 1) if up else (0, 1, 2, 3)
    m.add(mat, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [f], tint=tint)


def ball(m, mat, r, at, tint, sides=5, tall=1.0):
    """The cheapest thing that still looks round."""
    m.lathe(mat, [(0.0, -r * tall), (r, 0.0), (0.0, r * tall)] if sides < 6 else [(0.0, -r * tall), (r * 0.8, -r * 0.6 * tall), (r, 0.0), (r * 0.8, r * 0.6 * tall), (0.0, r * tall)], sides, at, I3, tint, caps=(False, False))


def rope(m, a, b, sag, n=8, r=0.012, tint=(0.02, 0.02, 0.022)):
    a, b = np.asarray(a, float), np.asarray(b, float)
    P = [a + (b - a) * f - np.array([0, sag * 4 * f * (1 - f), 0]) for f in np.linspace(0, 1, n + 1)]
    m.tube(PAINT, P, r, 3, tint)
    return lambda f: a + (b - a) * f - np.array([0, sag * 4 * f * (1 - f), 0])


def star(m, at, r, hue, yaw=0.0):
    """A parol: five points and two tails, lit from inside."""
    pts = [(math.sin(k * math.pi / 5) * (r if k % 2 == 0 else r * 0.42), math.cos(k * math.pi / 5) * (r if k % 2 == 0 else r * 0.42)) for k in range(10)]
    v = [(x, y, 0) for x, y in pts] + [(0, 0, r * 0.3), (0, 0, -r * 0.3)]
    c = np.array([shine(hue, 1.6) if k % 2 == 0 else shine('#ffd890', 1.0) for k in range(10)] + [shine(hue, 2.2) * 0.7 + shine('#fff0c8', 0.8) * 0.3] * 2)
    f = [(10, (k + 1) % 10, k) for k in range(10)] + [(11, k, (k + 1) % 10) for k in range(10)]
    m.add(GLOW, v, f, at, _turn_y(yaw), c)
    for s in (-1, 1):
        for q in range(3):
            w, y = 0.03 + 0.02 * q, -r * 0.85 - q * r * 0.2
            tail = [(s * r * 0.55 - w, y, 0), (s * r * 0.55 + w, y, 0), (s * r * 0.55 + w, y - r * 0.17, 0), (s * r * 0.55 - w, y - r * 0.17, 0)]
            m.add(PAINT, tail, [(0, 3, 2, 1), (0, 1, 2, 3)], at, _turn_y(yaw), lin(hue if q % 2 else '#f0e6c8'))


def shirt(m, mat, x, y, z, k, tint, yaw=0.0):
    p = [(-0.17, 0), (-0.32, -0.13), (-0.24, -0.23), (-0.17, -0.17), (-0.17, -0.6), (0.17, -0.6), (0.17, -0.17), (0.24, -0.23), (0.32, -0.13), (0.17, 0)]
    f = [(0, 3, 6, 9), (3, 4, 5, 6), (0, 1, 2, 3), (6, 7, 8, 9)]
    m.add(mat, [(a * k, b * k, 0) for a, b in p], f + [q[::-1] for q in f], (x, y, z), _turn_y(yaw), tint)


# ------------------------------------------------------------------ what the shops sell
def wares(m, kind, w, seed):
    """Goods in an open front w wide: on a counter, on shelves behind it and hanging above. Local frame: z = 0 is the wall, the back is at -0.5."""
    g = np.random.default_rng(int(seed * 1e6) % 2 ** 31)
    hue = lambda k=0.42: shine(GOODS[g.integers(len(GOODS))], k * g.uniform(0.7, 1.2))
    shelf = lin('#5c4630')
    levels = (1.16, 1.62, 2.08)
    if kind in ('cloth', 'basins', 'bread', 'shoes', 'lamps', 'sacks'):
        for y in levels:
            m.box(PAINT, w, 0.035, 0.24, (0, y, -0.36), tint=shelf, skip=('-x', '+x', '-z'))
    # the counter, with a cloth or boards in front
    front = lin(PAINTS[g.integers(len(PAINTS))]) * 0.8
    if kind != 'cloth':
        m.box(PAINT, w, 0.7, 0.34, (0, 0.49, -0.18), tint=front, skip=('-y', '-x', '+x', '-z'))
        for x in np.arange(-w / 2 + 0.2, w / 2, 0.4):
            quad(m, PAINT, x - 0.09, x + 0.09, 0.2, 0.8, -0.006, front * 1.5 if kind != 'bread' else lin('#d8c8a8'))
    n = max(3, int(w / 0.24))
    xs = (np.arange(n) + 0.5) / n * (w - 0.1) - (w - 0.1) / 2
    if kind == 'cloth':
        for x in xs:                                               # bolts standing on end, then folded stacks
            m.lathe(GLOW, [(0.085, 0.16), (0.085, g.uniform(0.95, 1.12))], 6, (x, 0, -0.17 + g.uniform(-0.03, 0.03)), I3, hue(0.36))
        for y in levels:
            for x in xs[::1]:
                for q in range(g.integers(2, 4)):
                    m.box(GLOW, 0.2, 0.075, 0.2, (x, y + 0.06 + q * 0.08, -0.35), tint=hue(0.4), skip=('-y', '-z'))
    elif kind == 'fruit':
        for k, x in enumerate(np.linspace(-w / 2 + 0.28, w / 2 - 0.28, max(2, int(w / 0.55)))):
            c = ['#e08a24', '#d8b22c', '#5f9a34', '#c23a26', '#7a2f5a', '#c8c04a'][(k + g.integers(6)) % 6]
            m.box(SACK, 0.5, 0.12, 0.34, (x, 0.88, -0.18), tint=(0.55, 0.42, 0.3), skip=('-y', '-z'))
            for i in range(4):
                for j in range(3):
                    ball(m, GLOW, 0.066, (x - 0.18 + i * 0.12 + (j % 2) * 0.03, 0.98 + (2 - j) * 0.05, -0.07 - (2 - j) * 0.1), shine(c, 0.55 * g.uniform(0.75, 1.15)))
        for x in np.linspace(-w / 2 + 0.25, w / 2 - 0.25, max(2, int(w / 0.5))):       # bananas and nets on hooks
            c = '#d8b22c' if g.random() < 0.6 else '#c23a26'
            for q in range(3):
                ball(m, GLOW, 0.09 - q * 0.015, (x + g.uniform(-0.03, 0.03), 2.25 - q * 0.15, -0.3), shine(c, 0.5 * g.uniform(0.8, 1.1)), tall=1.3)
    elif kind == 'basins':
        for x in np.linspace(-w / 2 + 0.24, w / 2 - 0.24, max(2, int(w / 0.46))):
            for q in range(g.integers(3, 6)):
                m.lathe(GLOW, [(0.13, 0.85 + q * 0.055), (0.2, 0.97 + q * 0.055)], 7, (x, 0, -0.2), I3, hue(0.45), caps=(False, True))
        for y in levels:
            for x in xs:
                t = g.uniform(0.18, 0.32)
                m.lathe(GLOW, [(0.07, y + 0.02), (0.095, y + t)], 6, (x, 0, -0.35), I3, hue(0.42), caps=(False, True))
    elif kind == 'bags':
        for row, (y, z) in enumerate(((2.3, -0.12), (1.75, -0.3), (1.2, -0.38))):
            for x in xs[row % 2::2]:
                c, h = hue(0.42), g.uniform(0.3, 0.42)
                m.box(GLOW, 0.27, h, 0.12, (x, y - h / 2, z), tint=c, bevel=0.03)
                m.box(GLOW, 0.2, h * 0.4, 0.03, (x, y - h * 0.68, z + 0.07), tint=c * 0.6, skip=('-z',))
        for x in xs[::2]:
            m.box(GLOW, 0.34, 0.26, 0.24, (x, 0.98, -0.2), tint=hue(0.4), bevel=0.03)
    elif kind == 'shoes':
        for y in (0.85,) + levels:
            for x in xs:
                c = hue(0.45)
                for s in (-0.048, 0.048):
                    m.box(GLOW, 0.075, 0.05, 0.22, (x + s, y + 0.05, -0.33 if y > 1 else -0.18), tint=c, skip=('-y', '-z'))
    elif kind == 'bread':
        for y in (0.85,) + levels:
            for x in xs:
                c = ['#c98a42', '#b56f2c', '#d8a860', '#8f5526'][g.integers(4)]
                m.box(GLOW, 0.19, g.uniform(0.09, 0.15), 0.2, (x, y + 0.08, -0.33 if y > 1 else -0.18), tint=shine(c, 0.62 * g.uniform(0.8, 1.15)), bevel=0.04)
    elif kind == 'lamps':
        for y in levels:
            for x in xs[::2]:
                m.box(GLOW, 0.24, 0.26, 0.18, (x, y + 0.15, -0.36), tint=hue(0.3), skip=('-y', '-z'))
        for k, x in enumerate(np.linspace(-w / 2 + 0.35, w / 2 - 0.35, max(2, int(w / 0.75)))):
            star(m, (x, 2.2 - 0.35 * (k % 2), -0.12), 0.27, GOODS[g.integers(len(GOODS))])
        for x in xs:
            ball(m, GLOW, 0.06, (x, 0.92, -0.16), shine('#fff0c8', 2.0))
    else:                                                          # sacks, opened, with scoops, and full ones behind
        for x in np.linspace(-w / 2 + 0.3, w / 2 - 0.3, max(2, int(w / 0.58))):
            m.lathe(SACK, [(0.2, 0.84), (0.24, 1.0), (0.22, 1.1)], 8, (x, 0, -0.2), I3, (0.95, 0.9, 0.85), caps=(False, False))
            m.lathe(GLOW, [(0.215, 1.07), (0.0, 1.17)], 8, (x, 0, -0.2), I3, shine(['#e8e0cc', '#c89a5a', '#7a3a22', '#d8c890'][g.integers(4)], 0.5), caps=(False, False))
        for y in levels[1:]:
            for x in xs[::2]:
                m.box(SACK, 0.42, 0.2, 0.22, (x, y + 0.12, -0.35), tint=np.array([1, 0.95, 0.88]) * g.uniform(0.7, 1.0), bevel=0.06)


def bay(m, w, kind, seed, h=2.72):
    """One shop front: an opening w wide in a wall whose face is z = 0. The back of the opening is at -0.52."""
    g = np.random.default_rng(int(seed * 1e6) % 2 ** 31)
    y0, x = 0.14, w / 2
    roll = g.random()
    shut = roll < (0.62 if kind == 'store' else 0.2)
    half = not shut and roll > 0.86
    metal = sheet_tint(pick(CORR_TINTS, seed, 5)) * g.uniform(0.8, 1.05)
    m.box(METAL, w, 0.26, 0.3, (0, h - 0.1, -0.02), tint=STEEL_COL, skip=('-x', '+x', '-z'))         # the box the shutter rolls into
    for s in (-1, 1):
        m.box(METAL, 0.06, h - y0, 0.1, (s * (x - 0.03), (h + y0) / 2, -0.02), tint=STEEL_COL * np.array(0.8), skip=('-y', '-z'))
    if shut:
        quad(m, CORRUGATED, -x, x, y0, h, -0.05, metal, turn=True)
        m.box(METAL, w - 0.1, 0.1, 0.06, (0, y0 + 0.06, -0.03), tint=STEEL_COL)
        m.box(METAL, 0.12, 0.09, 0.05, (0, y0 + 0.16, 0.0), tint=(0.5, 0.42, 0.2))
        if kind == 'store':
            word = str(int(g.integers(1, 40)))
            write(m, PAINT, word, (0, 1.75, -0.042), 1.0, 0.72, lin('#e6dfd0') * 0.8)
            for q in range(int(w / 0.3)):                          # hazard stripes along the foot
                a = -x + 0.05 + q * 0.3
                m.add(PAINT, [(a, y0 + 0.24, -0.044), (a + 0.15, y0 + 0.24, -0.044), (a + 0.3, y0 + 0.44, -0.044), (a + 0.15, y0 + 0.44, -0.044)], [(0, 1, 2, 3)], tint=lin('#e2b23a') * 0.8)
        elif g.random() < 0.7:                                     # bills pasted on it
            for q in range(g.integers(1, 5)):
                a, b2 = g.uniform(-x + 0.2, x - 0.55), g.uniform(0.7, 1.6)
                c = lin(PAINTS[g.integers(len(PAINTS))])
                quad(m, PAINT, a, a + 0.36, b2, b2 + 0.5, -0.044, lin('#d8d2c4') * 0.8)
                quad(m, PAINT, a + 0.04, a + 0.32, b2 + 0.24, b2 + 0.46, -0.040, c)
        return False
    warm = shine('#c8a67a', 0.34 * g.uniform(0.8, 1.2))
    d = -0.52
    quad(m, GLOW, -x, x, y0, h, d, warm)
    m.add(GLOW, [(-x, y0, d), (-x, y0, 0), (-x, h, 0), (-x, h, d)], [(3, 2, 1, 0)], tint=warm * 0.8)
    m.add(GLOW, [(x, y0, d), (x, y0, 0), (x, h, 0), (x, h, d)], [(0, 1, 2, 3)], tint=warm * 0.8)
    flat(m, GLOW, -x, x, d, 0, h - 0.23, warm * 1.2, up=False)
    m.box(GLOW, w * 0.62, 0.05, 0.05, (0, h - 0.28, -0.2), tint=shine('#fff2dc', 3.0))
    if half:
        quad(m, CORRUGATED, -x, x, 1.7, h, -0.05, metal, turn=True)
        m.box(METAL, w - 0.1, 0.09, 0.06, (0, 1.7, -0.03), tint=STEEL_COL)
    if kind == 'store':                                            # an open bay: crates and sacks inside
        for q in range(max(2, int(w / 0.6))):
            a = -x + 0.35 + q * 0.6
            for l in range(g.integers(1, 4)):
                t = np.array([0.62, 0.5, 0.36]) * g.uniform(0.6, 1.0)
                m.box(SACK, 0.52, 0.42, 0.36, (a, y0 + 0.22 + l * 0.44, -0.3), tint=t, bevel=0.02 if g.random() < 0.5 else 0.08)
    else:
        wares(m, kind, w - 0.12, seed)
    return True


# ------------------------------------------------------------------ houses
def _inside(boxes, p, skip=None):
    return any(b is not skip and abs(p[0] - b['x']) < b['w'] / 2 - 0.02 and abs(p[2] - b['z']) < b['d'] / 2 - 0.02 and abs(p[1] - b['y']) < b['h'] / 2 - 0.02 for b in boxes)


class Face:
    """One side of a house, as a frame with x along it, y up and z out."""

    def __init__(self, b, k, limit, boxes):
        nx, nz = ((0, -1), (1, 0), (0, 1), (-1, 0))[k]
        self.n, self.b, self.boxes, self.limit = (nx, nz), b, boxes, limit
        self.yaw = math.atan2(nx, nz)
        self.at = (b['x'] + nx * b['w'] / 2, 0, b['z'] + nz * b['d'] / 2)
        self.w = b['d'] if nx else b['w']

    def world(self, x, y, z):
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        return self.at[0] + x * c + z * s, y, self.at[2] - x * s + z * c

    def open(self, x, y, out=0.3):
        """Whether somebody could see this spot of the wall."""
        p = self.world(x, y, out)
        return abs(p[0]) < self.limit[0] - 0.02 and abs(p[2]) < self.limit[1] - 0.02 and not _inside(self.boxes, p, self.b)

    def clear(self, x0, x1, y0, y1):
        return all(self.open(x, y) for x in (x0, (x0 + x1) / 2, x1) for y in (y0, y1))


def panels(m, face, mat, y0, y1, tint, wide=1.9, high=1.8, z=0.0, seed=0, rough=0.16):
    """A wall of sheets, each a little different, without those nobody sees."""
    nx, ny = max(1, round(face.w / wide)), max(1, round((y1 - y0) / high))
    v, f, c, uv = [], [], [], []
    t = TILE.get(mat, 1.0)
    for i in range(nx):
        for j in range(ny):
            a, b = -face.w / 2 + face.w * i / nx, -face.w / 2 + face.w * (i + 1) / nx
            p, q = y0 + (y1 - y0) * j / ny, y0 + (y1 - y0) * (j + 1) / ny
            if not any(face.open(x, y) for x in (a + 0.1, (a + b) / 2, b - 0.1) for y in (p + 0.1, (p + q) / 2, q - 0.1)):
                continue
            k = len(v)
            v += [(a, p, z), (b, p, z), (b, q, z), (a, q, z)]
            f.append((k, k + 1, k + 2, k + 3))
            r = _rnd(face.at[0] + i, face.at[2] + j, seed)
            hue = np.asarray(tint, float) * (1 - rough + 2 * rough * r)
            if mat == CORRUGATED and r > 0.9:
                hue = sheet_tint('#7d5138') * (0.6 + 0.4 * _rnd(i, j, seed))                     # a rusty one
            low = 0.62 if y0 < 0.5 and j == 0 else 1.0                                          # splashed foot
            c += [hue * low * 0.8, hue * low * 0.8, hue, hue]
            su, sv = _rnd(i, j, face.at[0]), _rnd(j, i, face.at[2])
            step = 0.456 if mat == CORRUGATED else 1.0                                          # whole ribs, so sheets meet
            uv += [((x + round(su * 6) * step) / t, (y + sv * 2) / t) for x, y in ((a, p), (b, p), (b, q), (a, q))]
    if v:
        m.add(mat, v, f, tint=np.array(c), uv=uv)


def window(m, x, y, w, h, lit, seed):
    """A steel window with a sill, in a wall at z = 0."""
    quad(m, GLOW if lit else PAINT, x - w / 2, x + w / 2, y, y + h, 0.012, shine('#d8a86a', 0.55 + 0.5 * _rnd(seed, 1)) if lit else np.array([0.018, 0.024, 0.03]))
    if lit and _rnd(seed, 3) > 0.4:                                # a curtain half drawn
        a = x - w / 2 if _rnd(seed, 4) > 0.5 else x + w * 0.08
        quad(m, GLOW, a, a + w * 0.42, y, y + h, 0.016, shine(pick(GOODS, seed, 7), 0.4))
    c = lin(pick(['#8b9296', '#4a5a5e', '#c8c0ae', '#3a4a40'], seed, 9))
    for s in (-1, 1):
        m.box(PAINT, 0.07, h + 0.1, 0.09, (x + s * w / 2, y + h / 2, 0.03), tint=c, skip=('-z',))
    m.box(PAINT, w, 0.07, 0.09, (x, y + h, 0.03), tint=c, skip=('-z', '-x', '+x'))
    m.box(PAINT, w + 0.2, 0.08, 0.2, (x, y - 0.03, 0.09), tint=c * 0.8, skip=('-z',))
    for q in (1 / 3, 2 / 3):
        m.box(PAINT, 0.035, h, 0.04, (x - w / 2 + w * q, y + h / 2, 0.02), tint=c, skip=('-z', '-y', '+y'))
    m.box(PAINT, w, 0.035, 0.04, (x, y + h * 0.62, 0.02), tint=c, skip=('-z', '-x', '+x'))


def aircon(m, x, y):
    m.box(PAINT, 0.72, 0.46, 0.38, (x, y, 0.2), tint=lin('#b8b5a8'), skip=('-z',), bevel=0.02)
    quad(m, PAINT, x - 0.28, x + 0.1, y - 0.17, y + 0.17, 0.396, np.array([0.03, 0.03, 0.032]))
    for q in range(4):
        m.box(PAINT, 0.38, 0.012, 0.012, (x - 0.09, y - 0.13 + q * 0.085, 0.4), tint=lin('#8f8c80'), skip=('-z',))
    for s in (-0.28, 0.28):
        m.box(METAL, 0.04, 0.04, 0.4, (x + s, y - 0.25, 0.2), tint=IRON, skip=('-z',))


def upper(m, face, y0, y1, seed, main, bright):
    """Windows, coolers, washing and pipes on the sheet metal, wherever there is room."""
    floors = max(1, round((y1 - y0) / 3.6))
    n = max(1, round(face.w / 2.5))
    for fl in range(floors):
        base = y0 + (y1 - y0) * fl / floors
        if fl:
            m.box(METAL, face.w, 0.12, 0.1, (0, base, 0.02), tint=STEEL_COL, skip=('-z',)) if face.clear(-face.w / 2 + 0.2, face.w / 2 - 0.2, base, base) else None
        for i in range(n):
            x = -face.w / 2 + face.w * (i + 0.5) / n
            r = _rnd(face.at[0] + x, base + face.at[2], seed + 1)
            if not face.clear(x - 0.95, x + 0.95, base + 0.5, base + 2.9):
                continue
            if r < (0.66 if main else 0.4):
                window(m, x, base + 1.15, 1.3, 1.25, _rnd(x, base, seed + 2) < bright, r)
                if _rnd(x, base, seed + 3) > 0.62:
                    aircon(m, x + 0.1, base + 0.72)
                elif main and _rnd(x, base, seed + 4) > 0.72:          # washing on a pole
                    m.tube(METAL, [(x - 0.9, base + 1.0, 0.45), (x + 0.9, base + 1.0, 0.45)], 0.014, 3, STEEL_COL)
                    for s in (-0.8, 0.8):
                        m.box(METAL, 0.03, 0.03, 0.46, (x + s, base + 1.0, 0.23), tint=IRON, skip=('-z',))
                    for q in range(4):
                        shirt(m, PAINT, x - 0.62 + q * 0.42, base + 0.99, 0.45, 0.62, lin(pick(GOODS, x, q, seed)) * 0.8)
            elif r < 0.74:                                          # louvres
                m.box(METAL, 1.2, 0.9, 0.06, (x, base + 1.8, 0.03), tint=IRON, skip=('-z',))
                for q in range(6):
                    m.box(METAL, 1.1, 0.05, 0.08, (x, base + 1.45 + q * 0.14, 0.07), tint=STEEL_COL, skip=('-z', '-x', '+x'))
    if face.clear(face.w / 2 - 0.4, face.w / 2 - 0.2, 1.0, y1 - 0.4):
        m.box(METAL, 0.11, y1 - 0.2, 0.11, (face.w / 2 - 0.3, (y1 + 0.2) / 2, 0.07), tint=STEEL_COL * np.array(0.9), skip=('-z', '-y'))


def awning(m, i, hue, seed, stand):
    """A tarp on a frame, sagging between its posts, with a hem in front and bulbs under it."""
    n = np.array([-math.sin(i['rz']), 0, math.sin(i['rx'])])       # which way is down is the way out
    n = n / max(np.linalg.norm(n), 1e-9)
    yaw = math.atan2(n[0], n[2])
    L, D = (i['d'], i['w']) if abs(n[0]) > 0.5 else (i['w'], i['d'])
    m.push(i['x'], i['y'], i['z'], yaw)
    L -= 0.12
    drop = math.tan(0.16) * D / 2
    strips, posts = max(4, round(L / 0.5)), max(1, round(L / 2.5))
    stripes = _rnd(seed, 21) < 0.5
    pale = sheet_tint('#d8d2c4')
    v, c, uv = [], [], []
    for a in range(strips):
        t = hue if a % 2 or not stripes else pale
        for j in range(5):
            for s in (a / strips, (a + 1) / strips):
                k = j / 4
                sag = 0.13 * math.sin(math.pi * k) * (0.6 + 0.4 * math.sin(5 * s * L + seed * 9)) + 0.07 * abs(math.sin(math.pi * s * posts)) * k
                v.append(((s - 0.5) * L, drop - 2 * drop * k - sag, -D / 2 + D * k))
                c.append(t * (1 - 0.2 * k))
                uv.append((s * L / 2, k * D / 2))
        e = [np.array(v[-2]), np.array(v[-1])]
        low = 0.2 + 0.07 * (a % 2)
        v += [e[0], e[1], e[1] - (0, low, -0.02), e[0] - (0, low, -0.02)]
    sheet, hem = [], []
    for a in range(strips):
        sheet += v[a * 14:a * 14 + 10]
        hem += v[a * 14 + 10:a * 14 + 14]
    m.add(TARP, sheet, [(a * 10 + j * 2, a * 10 + j * 2 + 2, a * 10 + j * 2 + 3, a * 10 + j * 2 + 1) for a in range(strips) for j in range(4)], tint=np.array(c), uv=uv, smooth=True)
    hc = np.repeat(np.array([(hue if a % 2 or not stripes else pale) * 0.85 for a in range(strips)]), 4, 0)
    m.add(TARP, hem, [(a * 4 + 3, a * 4 + 2, a * 4 + 1, a * 4) for a in range(strips)], tint=hc, uv=[(p[0] / 2, p[1] / 2) for p in hem])
    for q in range(posts + 1):
        x = -L / 2 + 0.05 + (L - 0.1) * q / posts
        m.tube(METAL, [(x, drop - 0.02, -D / 2), (x, -drop - 0.02, D / 2)], 0.02, 4, STEEL_COL)
        if stand:                                                  # in an alley they would be in the way: there the frame hangs from the wall
            m.box(METAL, 0.05, i['y'] - drop, 0.05, (x, -(i['y'] + drop) / 2, D / 2 - 0.02), tint=STEEL_COL, skip=('-y',))
    m.tube(METAL, [(-L / 2, -drop, D / 2 - 0.02), (L / 2, -drop, D / 2 - 0.02)], 0.022, 4, STEEL_COL)
    P = rope(m, (-L / 2, -drop - 0.16, D / 2 - 0.12), (L / 2, -drop - 0.16, D / 2 - 0.12), 0.1, 6, 0.008)
    for q in range(max(2, round(L / 1.05))):
        ball(m, GLOW, 0.055, P((q + 0.5) / max(2, round(L / 1.05))) - (0, 0.05, 0), shine('#ffe2b0', 3.2), tall=1.2)
    m.pop()


def house(m, low, high, front, tarp, name, boxes, limit):
    """A shop with goods in front, sheet metal rooms above, and what hangs on them."""
    x, z = low['x'], low['z']
    seed = round(_rnd(x, z, 1.7), 4)
    top = high['y'] + high['h'] / 2
    whole = {**low, 'y': top / 2, 'h': top}
    away = [b for b in boxes if (b['x'], b['z']) != (x, z)] + [whole]
    paint = sheet_tint(pick(CORR_TINTS, x, z, 3)) * (0.85 + 0.25 * seed)
    wall = lin(pick(['#c9c0ae', '#b6b2a6', '#9fb0a8', '#c8b48e', '#a9a49a'], x, z, 5)) / lin('#c9c4b8')
    kinds = THEME.get(name, MIXED)
    kind = kinds[int(_rnd(x, z, 8) * 997) % len(kinds)]
    lit_up = 0.45
    side = int(np.argmin([math.hypot(front['x'] - (x + nx * low['w'] / 2), front['z'] - (z + nz * low['d'] / 2)) for nx, nz in ((0, -1), (1, 0), (0, 1), (-1, 0))]))
    for k in range(4):
        F = Face(whole, k, limit, away)
        m.push(*F.at, F.yaw)
        panels(m, F, CORRUGATED, 4.0, top, paint, seed=seed)
        if abs(F.at[0]) > limit[0] - 0.3 and F.n[0] or abs(F.at[2]) > limit[1] - 0.3 and F.n[1]:
            # The next block starts here. Its houses may be lower, and whoever stands on them would look into a hollow one.
            B = Face(whole, k, (999, 999), away)
            panels(m, B, CONCRETE, 0.0, 4.0, wall * 0.8, wide=16, high=4, seed=seed)
            panels(m, B, CORRUGATED, 4.0, top, paint * 0.9, wide=6, high=9, seed=seed)
        if k == side:
            n = max(1, round(F.w / 2.55))
            bw, pillar = F.w / n, 0.34
            m.box(CONCRETE, F.w, 1.28, 0.55, (0, 3.36, -0.275), tint=wall, skip=('-x', '+x', '-z', '+y'))
            for q in range(n + 1):
                a = -F.w / 2 + q * bw
                a += pillar / 2 if q == 0 else -pillar / 2 if q == n else 0
                m.box(CONCRETE, pillar, 2.72, 0.62, (a, 1.36, -0.25), tint=wall * (0.8 + 0.2 * _rnd(a, x, z)), skip=('-y', '-z'))
                m.box(CONCRETE, pillar + 0.04, 0.42, 0.66, (a, 0.35, -0.24), tint=wall * 0.45, skip=('-y', '-z'))
            for q in range(n):
                a = -F.w / 2 + (q + 0.5) * bw
                m.push(a, 0, 0.04)
                bay(m, bw - pillar - (pillar / 2 if n == 1 else 0), kind, round(_rnd(x + a, z, q + 2), 4) + 1e-4)
                m.pop()
            # the name above the awning
            words = pick(SIGNS[kind], x, z, 11)
            sw, back = min(F.w - 0.5, 0.42 * len(words) + 0.8), pick(PAINTS, x, z, 12)
            bright = _rnd(x, z, 13) < 0.55 and lin(back).mean() < 0.2
            m.box(METAL, sw + 0.1, 0.78, 0.14, (0, 3.98, 0.1), tint=IRON, skip=('-z',))
            quad(m, GLOW if bright else PAINT, -sw / 2, sw / 2, 3.64, 4.32, 0.178, shine('#f0dcb0', 1.1) if bright else lin(back))
            write(m, PAINT if bright else GLOW, words, (0, 3.98, 0.19), sw - 0.35, 0.42, lin(back) * 0.6 if bright else shine('#ffe6b8', 1.6))
            for q in range(3):                                     # cables along the front
                y = 4.62 + q * 0.09
                rope(m, (-F.w / 2, y, 0.1 + q * 0.03), (F.w / 2, y + 0.05, 0.1 + q * 0.03), 0.12 + 0.07 * q, 6, 0.014)
            m.box(METAL, 0.3, 0.42, 0.16, (F.w / 2 - 0.8, 4.75, 0.08), tint=STEEL_COL, skip=('-z',))
            if top > 9 and _rnd(x, z, 14) < 0.8:                   # a tall sign that sticks out over the walk
                s = -1 if _rnd(x, z, 15) < 0.5 else 1
                if F.open(s * (F.w / 2 - 0.5), 7, 1.0):
                    word, hue = pick(BLADES, x, z, 16), pick(['#c8322a', '#2a8f96', '#e2bd38', '#e07aa0'], x, z, 17)
                    m.push(s * (F.w / 2 - 0.5), 7.3, 0.62)
                    m.box(METAL, 0.2, 3.3, 0.86, tint=IRON)
                    for t in (-1, 1):
                        m.push(t * 0.105, 0, 0, t * math.pi / 2)
                        quad(m, GLOW, -0.39, 0.39, -1.6, 1.6, 0, shine(hue, 0.75))
                        write(m, GLOW, word, (0, 0, 0.012), 0.62, 3.0, shine('#fff4dc', 2.6), down=True)
                        m.pop()
                    for y in (-1.2, 1.2):
                        m.box(METAL, 0.05, 0.05, 0.4, (0, y, -0.5), tint=IRON)
                    m.pop()
            upper(m, F, 4.0, top, seed + k, True, lit_up)
        else:
            panels(m, F, CONCRETE, 0.0, 4.0, wall, 2.6, 4.0, seed=seed + 1, rough=0.08)
            upper(m, F, 4.0, top, seed + k, False, lit_up * 0.7)
            if F.clear(-1.2, 1.2, 0.4, 3.4):                       # a plain side: posters, a meter, a pipe
                for q in range(int(F.w / 1.5)):
                    a = -F.w / 2 + 0.8 + q * 1.5
                    if F.clear(a - 0.4, a + 0.4, 1.0, 2.2) and _rnd(a, x, z) > 0.45:
                        c = lin(pick(PAINTS, a, x, z)) * 0.8
                        quad(m, PAINT, a - 0.3, a + 0.3, 1.15, 2.0, 0.008, lin('#cfc8b6') * 0.75)
                        quad(m, PAINT, a - 0.26, a + 0.26, 1.5, 1.96, 0.012, c)
                        write(m, PAINT, pick(['SALE', 'FIESTA', 'RAFFLE', 'WANTED: HELP', 'BASKETBALL'], a, z), (a, 1.33, 0.012), 0.5, 0.11, c * 0.5)
        if any(F.open(a, top - 0.2) for a in (-F.w / 2 + 0.2, 0, F.w / 2 - 0.2)):
            m.box(METAL, F.w + 0.16, 0.22, 0.16, (0, top - 0.02, 0.02), tint=STEEL_COL * np.array(0.85))
        m.pop()
    # the roof: sheets, a tank, vents
    w, d = low['w'], low['d']
    nx, nz = max(1, round(w / 1.9)), max(1, round(d / 1.9))
    v, f, c = [], [], []
    for a in range(nx):
        for b in range(nz):
            k = len(v)
            t = sheet_tint('#7d5138') * 0.7 if _rnd(x + a, z + b, 4) > 0.86 else sheet_tint('#878f93') * (0.55 + 0.3 * _rnd(x + a, z + b, 5))
            for p, q in ((0, 0), (0, 1), (1, 1), (1, 0)):
                v.append((x - w / 2 + w * (a + p) / nx, top, z - d / 2 + d * (b + q) / nz))
                c.append(t)
            f.append((k, k + 1, k + 2, k + 3))
    m.add(CORRUGATED, v, f, tint=np.array(c))
    ox, oz = (-1 if _rnd(x, z, 31) < 0.5 else 1) * (w / 2 - 1.0), (-1 if _rnd(x, z, 32) < 0.5 else 1) * (d / 2 - 1.0)
    if _rnd(x, z, 33) < 0.65:
        for s in (-0.35, 0.35):
            m.box(METAL, 0.08, 0.5, 0.9, (x + ox + s, top + 0.25, z + oz), tint=IRON)
        m.lathe(PAINT, [(0.5, 0.5), (0.52, 0.8), (0.5, 1.1), (0.52, 1.4), (0.5, 1.6), (0.18, 1.78), (0.16, 1.86)], 12, (x + ox, top, z + oz), I3, lin(pick(['#1f4f8a', '#20262a', '#b8b5a8'], x, z, 34)), caps=(False, True))
    m.lathe(METAL, [(0.12, 0), (0.12, 0.5), (0.24, 0.52), (0.26, 0.62), (0.05, 0.8)], 8, (x - ox * 0.8, top, z + oz * 0.7), I3, STEEL_COL, caps=(False, True))
    m.tube(METAL, [(x - ox, top, z - oz), (x - ox, top + 2.2, z - oz)], 0.02, 3, STEEL_COL)
    for q in range(4):
        m.box(METAL, 0.9 - q * 0.16, 0.02, 0.02, (x - ox, top + 2.1 - q * 0.16, z - oz), tint=STEEL_COL)
    awning(m, tarp, sheet_tint('#c8672a' if 'orange' in tarp['material'] else pick(['#2560a8', '#2560a8', '#2a7a5a', '#b8322a'], x, z, 22)), seed, abs(front['x']) > 5 if front['w'] < front['d'] else abs(front['z']) > 5 or name.startswith('edge'))


# ------------------------------------------------------------------ over the street
def garland(m, a, b, sag, kind, seed):
    long = math.dist(a, b)
    P = rope(m, a, b, sag, max(6, round(long / 1.6)), 0.01)
    yaw = math.atan2(-(b[2] - a[2]), b[0] - a[0])
    if kind == 'bulbs':
        n = round(long / 0.85)
        for q in range(1, n):
            ball(m, GLOW, 0.06, P(q / n) - (0, 0.07, 0), shine(['#ffe2b0', '#ffe2b0', '#ff9a5a', '#a8e0c0'][q % 4], 3.0), tall=1.25)
    elif kind == 'flags':
        n = round(long / 0.5)
        v, f, c = [], [], []
        for q in range(1, n):
            p, t = P(q / n), 0.5 * (_rnd(q, *a[:2]) - 0.5)
            u, k = np.array([math.cos(yaw), 0, -math.sin(yaw)]) * 0.16, len(v)
            v += [p - u, p + u, p + (t * math.sin(yaw) * 0.4, -0.42, t * math.cos(yaw) * 0.4)]
            f += [(k, k + 2, k + 1), (k, k + 1, k + 2)]
            c += [lin(GOODS[q % len(GOODS)])] * 3
        m.add(PAINT, v, f, tint=np.array(c))
    else:
        n = max(2, round(long / 3.2))
        for q in range(1, n):
            p = P(q / n)
            star(m, p - (0, 0.72, 0), 0.52, GOODS[(q + int(seed * 50)) % len(GOODS)], yaw)
            m.box(PAINT, 0.012, 0.24, 0.012, p - (0, 0.12, 0), tint=IRON)


def overhead(m, name, fronts, poles):
    """Strings between fronts that look at each other, and from pole to pole."""
    n = 0
    for a in fronts:
        for b in fronts:
            if a['n'][0] + b['n'][0] or a['n'][1] + b['n'][1] or (a['n'][0] or a['n'][1]) < 0:
                continue
            k = 2 if a['n'][0] else 0
            gap = abs(a['at'][2 - k] - b['at'][2 - k])
            lo, hi = max(a['lo'], b['lo']) + 0.6, min(a['hi'], b['hi']) - 0.6
            if hi - lo < 0.6 or gap < 3 or gap > 20:
                continue
            for q in np.linspace(lo + 0.4, hi - 0.4, 2 if hi - lo > 4 else 1):
                y = 6.5 + 0.7 * _rnd(q, a['at'][0], n)
                p, r = [0, y, 0], [0, y + 0.3, 0]
                p[k], r[k] = q, q + 0.8 * (_rnd(q, 3) - 0.5)
                p[2 - k], r[2 - k] = a['at'][2 - k], b['at'][2 - k]
                kind = ['bulbs', 'flags', 'bulbs', 'stars'][n % 4]
                garland(m, p, r, min(0.9, gap * 0.06), kind, _rnd(q, n))
                n += 1
    for p, r in zip(poles, poles[1:]):
        garland(m, (p['x'], 6.95, p['z']), (r['x'], 6.95, r['z']), 0.9, 'bulbs', 0.5)
        garland(m, (p['x'], 6.3, p['z']), (r['x'], 6.3, r['z']), 0.8, 'stars', 0.3)
    for p in poles:                                                # service wires from the pole to the nearest houses
        near = sorted(fronts, key=lambda q: math.hypot(q['at'][0] - p['x'], q['at'][2] - p['z']))[:3]
        for q, f in enumerate(near):
            for s in (0, 0.25):
                rope(m, (p['x'], 6.6 - s, p['z']), (f['at'][0], 5.5 + 0.3 * q - s, f['at'][2]), 0.45 + s, 6, 0.013)


def pole(m, i, name):
    x, z, h = i['x'], i['z'], i['y'] + i['h'] / 2
    m.lathe(CONCRETE, [(0.17, -0.02), (0.12, h)], 10, (x, 0, z), I3, lin('#8a8880') / lin('#c9c4b8') * 1.2, caps=(False, True))
    m.box(PAINT, 0.36, 0.5, 0.012, (x, 1.7, z + 0.165), tint=lin('#e2b23a'))
    if name == 'crossing-b':                                       # the light mast: a frame of floodlights, turned to the middle
        m.push(x, h, z, math.atan2(-x, -z))
        for y in (-0.25, 0.35):
            m.box(METAL, 2.3, 0.08, 0.08, (0, y, 0.1), tint=STEEL_COL)
            for q in (-0.85, 0, 0.85):
                R = np.array([[1, 0, 0], [0, math.cos(0.6), -math.sin(0.6)], [0, math.sin(0.6), math.cos(0.6)]])
                m.box(METAL, 0.62, 0.44, 0.18, (q, y, 0.3), R, IRON, bevel=0.03)
                m.box(GLOW, 0.52, 0.34, 0.02, np.array((q, y, 0.3)) + R @ np.array([0, 0, 0.095]), R, np.clip(shine('#f4f0e8', 5), 0, 1))
        m.pop()
        return
    m.box(METAL, 1.9, 0.1, 0.1, (x, h - 0.35, z), tint=IRON)
    m.box(METAL, 1.3, 0.1, 0.1, (x, h - 0.85, z), tint=IRON)
    for q in (-0.85, -0.45, 0.45, 0.85):
        m.lathe(PAINT, [(0.05, 0), (0.07, 0.05), (0.04, 0.1), (0.06, 0.15), (0.03, 0.2)], 6, (x + q, h - 0.3, z), I3, lin('#6a3a2a'))
    m.lathe(METAL, [(0.24, 0), (0.26, 0.05), (0.26, 0.72), (0.2, 0.8)], 10, (x + 0.42, h - 1.95, z), I3, STEEL_COL)
    m.box(METAL, 0.3, 0.06, 0.06, (x + 0.2, h - 1.5, z), tint=IRON)
    for q in range(3):                                             # a coil of spare cable
        a = np.linspace(0, 2 * math.pi, 9)
        m.tube(PAINT, [(x + math.sin(t) * (0.3 + 0.03 * q), h - 2.5 + math.cos(t) * (0.3 + 0.03 * q), z + 0.15 + 0.03 * q) for t in a], 0.014, 3, (0.02, 0.02, 0.022))


def litter(m, data):
    """Flattened boxes, leaves and bags, and the covers of the drain. All flat: nothing to trip over."""
    g = np.random.default_rng(sum(map(ord, data['name'])))
    X, Z = data['size'][0] / 2 - 0.6, data['size'][1] / 2 - 0.6
    walls = [i for i in data['items'] if i['h'] > 0.5 and i['y'] - i['h'] / 2 < 1]
    walks = [i for i in data['items'] if i['material'] == FLOOR and i['y'] > 0]
    for _ in range(46 * data['cells']):
        x, z = g.uniform(-X, X), g.uniform(-Z, Z)
        if _inside([{**w, 'y': 0, 'h': 9, 'w': w['w'] + 0.9, 'd': w['d'] + 0.9} for w in walls], (x, 0, z)):
            continue
        y = 0.012 + max([w['y'] + w['h'] / 2 for w in walks if abs(x - w['x']) < w['w'] / 2 and abs(z - w['z']) < w['d'] / 2] or [0])
        if any(abs(abs(x - w['x']) - w['w'] / 2) < 0.5 or abs(abs(z - w['z']) - w['d'] / 2) < 0.5 for w in walks):
            continue
        k, R = g.random(), _turn_y(g.uniform(0, 6.28))
        s, t, c, mat = (g.uniform(0.25, 0.45), g.uniform(0.2, 0.35), np.array([0.7, 0.55, 0.38]) * g.uniform(0.5, 0.9), SACK) if k < 0.4 else (0.09, 0.06, lin('#5f8a34') * g.uniform(0.5, 1), PAINT) if k < 0.8 else (0.12, 0.1, lin(GOODS[g.integers(9)]) * 0.7, PAINT)
        m.add(mat, [(-s, 0, -t), (-s * 0.9, 0, t), (s, 0, t * 0.9), (s * 0.85, 0, -t)], [(0, 1, 2, 3)], (x, y, z), R, c)


def street(m, i, walk):
    """The floor as a 2 m grid, so its wear can vary, and a kerb round the raised parts."""
    x0, x1, z0, z1, y = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2, i['y'] + i['h'] / 2
    nx, nz = max(1, round((x1 - x0) / 2)), max(1, round((z1 - z0) / 2))
    t = np.array([1.0, 0.98, 0.94]) if walk else np.array([0.6, 0.6, 0.62])
    v = [(x0 + (x1 - x0) * a / nx, y, z0 + (z1 - z0) * b / nz) for b in range(nz + 1) for a in range(nx + 1)]
    m.add(FLOOR, v, [(b * (nx + 1) + a, (b + 1) * (nx + 1) + a, (b + 1) * (nx + 1) + a + 1, b * (nx + 1) + a + 1) for b in range(nz) for a in range(nx)], tint=t)
    if walk:
        for w, d, x, z in ((x1 - x0, 0.16, i['x'], z0 + 0.08), (x1 - x0, 0.16, i['x'], z1 - 0.08), (0.16, z1 - z0, x0 + 0.08, i['z']), (0.16, z1 - z0, x1 - 0.08, i['z'])):
            if max(abs(x), abs(z)) < 15.8 or min(w, d) > 0.2:
                m.box(CONCRETE, w, y + 0.012, d, (x, (y + 0.012) / 2, z), tint=(0.85, 0.85, 0.82), skip=('-y',))


def hung(m, i, seed):
    """A tarp stretched over an alley, tied at its corners."""
    w, d, n = i['w'], i['d'], 6
    hue = sheet_tint(pick(['#2560a8', '#c8672a', '#2a7a5a', '#d8b040', '#b8322a'], i['x'], i['z'], 41))
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    v, uv = [], []
    for b in range(5):
        for a in range(n + 1):
            s, t = a / n - 0.5, b / 4 - 0.5
            v.append((s * w, -0.32 * (1 - 4 * s * s) * (1 - 0.6 * (2 * t) ** 2) + 0.04 * math.sin(9 * s + 7 * t), t * d * (1 - 0.1 * (1 - 4 * s * s))))
            uv.append((s * w / 2, t * d / 2))
    f = [(b * (n + 1) + a, (b + 1) * (n + 1) + a, (b + 1) * (n + 1) + a + 1, b * (n + 1) + a + 1) for b in range(4) for a in range(n)]
    m.add(TARP, v, f, (i['x'], i['y'], i['z']), R, hue, uv, smooth=True)
    P = rope(m, (i['x'] - w / 2, i['y'] - 0.1, i['z'] + d / 2), (i['x'] + w / 2, i['y'] - 0.1, i['z'] + d / 2), 0.35, 6, 0.01)
    for q in range(5):
        ball(m, GLOW, 0.055, P((q + 0.5) / 5) - (0, 0.06, 0), shine('#ffe2b0', 3.2), tall=1.2)


def railing(m, i):
    """A waist-high guard: sheet between posts, a rail on top, cloths and a sign over it."""
    along_x = i['w'] >= i['d']
    L, h = (i['w'], i['h']) if along_x else (i['d'], i['h'])
    m.push(i['x'], i['y'] - h / 2, i['z'], 0 if along_x else math.pi / 2)
    n = max(2, round(L / 2))
    for s in (0, math.pi):
        m.push(0, 0, 0, s)
        for q in range(n):
            a = -L / 2 + L * q / n
            t = sheet_tint(pick(['#4f7488', '#5f8792', '#878f93'], i['x'] + q, i['z'], i['y'])) * (0.75 + 0.3 * _rnd(q, i['y'], s))
            quad(m, CORRUGATED, a + 0.05, a + L / n - 0.05, 0.1, h - 0.12, 0.018, t)
        for q in range(max(1, int(L / 5))):
            r = _rnd(q, i['x'] + i['y'], i['z'] + s)
            a = -L / 2 + 1.5 + q * 5 + r * 2
            if a < L / 2 - 1.2 and r > 0.3:                        # cloth thrown over the rail
                quad(m, PAINT, a - 0.45, a + 0.45, h - 0.62 - 0.2 * r, h + 0.03, 0.06, lin(pick(GOODS, r, q, 2)) * 0.85)
        m.pop()
    for q in range(n + 1):
        m.box(METAL, 0.06, h, 0.06, (-L / 2 + L * q / n, h / 2, 0), tint=STEEL_COL, skip=('-y',))
    m.box(METAL, L, 0.06, 0.09, (0, h, 0), tint=STEEL_COL * np.array(1.2))
    m.pop()


def stairs(m, i):
    """Steps on two strings, on the slope the plan has."""
    w, d = i['w'], i['d']
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    a, b = np.array((i['x'], i['y'], i['z'])) + R @ np.array([-w / 2, i['h'] / 2, 0]), np.array((i['x'], i['y'], i['z'])) + R @ np.array([w / 2, i['h'] / 2, 0])
    n = max(4, round(abs(b[1] - a[1]) / 0.19))
    for q in range(n):
        p = a + (b - a) * (q + 0.5) / n
        m.box(CONCRETE, abs(b[0] - a[0]) / n + 0.03, 0.2, d - 0.2, p - (0, 0.09, 0), tint=(0.8, 0.79, 0.76))
        m.box(METAL, 0.04, 0.03, d - 0.2, p + (math.copysign(abs(b[0] - a[0]) / n / 2, a[1] - b[1]), 0.012, 0), tint=STEEL_COL, skip=('-y',))
    for s in (-1, 1):
        m.box(PAINT, w, 0.34, 0.1, np.array((i['x'], i['y'], i['z'])) + (0, 0, s * (d / 2 - 0.05)), R, lin('#8b4d3c'))
        P = lambda f, y: a + (b - a) * f + (0, y, s * (d / 2 - 0.05))
        m.tube(METAL, [P(0, 0.95), P(1, 0.95)], 0.03, 5, STEEL_COL)
        for q in np.linspace(0.02, 0.98, 7):
            m.tube(METAL, [P(q, 0), P(q, 0.95)], 0.018, 4, STEEL_COL)


def container(m, i, seed):
    """The screens in front of a base: freight boxes, as wide as the plan has them."""
    w, h, d = i['w'], i['h'], i['d']
    hue = sheet_tint(pick(['#8b4d3c', '#3f5d78', '#4d6f62', '#a07a4a'], i['x'], i['z'], 51))
    m.push(i['x'], 0, i['z'])
    m.box(METAL, w - 0.06, 0.05, d - 0.06, (0, h - 0.04, 0), tint=STEEL_COL, skip=('-y',))
    for k, (L, D) in enumerate(((w, d), (d, w), (w, d), (d, w))):
        m.push(0, 0, 0, k * math.pi / 2)
        n = max(1, round(L / 2.4))
        for q in range(n):
            a = -L / 2 + L * q / n
            quad(m, CORRUGATED, a, a + L / n, 0.05, h, D / 2 - 0.05, hue * (0.8 + 0.25 * _rnd(q, k, i['x'])))
        for y in (0.12, h - 0.1):
            m.box(METAL, L, 0.2, 0.1, (0, y, D / 2 - 0.05), tint=hue * 0.35, skip=('-z',))
        for s in (-1, 1):
            m.box(METAL, 0.16, h, 0.12, (s * (L / 2 - 0.08), h / 2, D / 2 - 0.06), tint=hue * 0.35, skip=('-z', '-y'))
        if L > 2:
            word = pick(['NIGHT FREIGHT', 'PORT 9 CARGO', 'BLUE WAVE LINE'], i['x'], i['z'], k)
            write(m, PAINT, word, (0, h * 0.62, D / 2 - 0.044), L * 0.66, 0.5, lin('#d8d2c4') * 0.8)
        m.pop()
    m.pop()


def canopy(m, i, name):
    """A sheet roof on beams with lamps under it."""
    w, h, d = i['w'], i['h'], i['d']
    x, y, z = i['x'], i['y'], i['z']
    F = [('#4f7488', 0), ('#5f8792', 1), ('#878f93', 2)]
    n = max(2, round(max(w, d) / 1.9))
    for up in (True, False):
        for q in range(n):
            t = sheet_tint(F[int(_rnd(q, x, up) * 30) % 3][0]) * 0.85
            a, b = (q / n - 0.5) * max(w, d), ((q + 1) / n - 0.5) * max(w, d)
            r = (a + x, b + x, z - d / 2, z + d / 2) if w > d else (x - w / 2, x + w / 2, a + z, b + z)
            flat(m, CORRUGATED, *r, y + (h / 2 if up else -h / 2), t * (1 if up else 0.6), up)
    m.box(METAL, w + 0.08, h + 0.06, 0.08, (x, y, z - d / 2), tint=STEEL_COL)
    m.box(METAL, w + 0.08, h + 0.06, 0.08, (x, y, z + d / 2), tint=STEEL_COL)
    m.box(METAL, 0.08, h + 0.06, d, (x - w / 2, y, z), tint=STEEL_COL)
    m.box(METAL, 0.08, h + 0.06, d, (x + w / 2, y, z), tint=STEEL_COL)
    k = max(2, round(max(w, d) / 3))
    for q in range(k + 1):
        t = (q / k - 0.5) * (max(w, d) - 0.3)
        m.box(METAL, *((0.1, 0.2, d) if w > d else (w, 0.2, 0.1)), ((x + t, y - h / 2 - 0.1, z) if w > d else (x, y - h / 2 - 0.1, z + t)), tint=IRON, skip=('+y',))
    for q in range(k):
        t = ((q + 0.5) / k - 0.5) * (max(w, d) - 0.3)
        p = (x + t, y - h / 2 - 0.16, z) if w > d else (x, y - h / 2 - 0.16, z + t)
        m.box(GLOW, *((0.12, 0.05, 1.3) if w > d else (1.3, 0.05, 0.12)), p, tint=shine('#fff2dc', 3.4))
    if name == 'plaza':
        for s in (-1, 1):
            m.push(x, y + 0.42, z + s * (d / 2 + 0.03), 0 if s > 0 else math.pi)
            m.box(METAL, 3.6, 0.7, 0.1, tint=IRON)
            quad(m, GLOW, -1.74, 1.74, -0.3, 0.3, 0.056, shine('#2a62a8', 0.9))
            write(m, GLOW, 'BUS BAY', (0, 0, 0.064), 3.0, 0.4, shine('#fff4dc', 2.6))
            m.pop()
        for s in (-1, 1):                                          # route boards on both sides
            m.push(x + s * (w / 2 + 0.05), y - 0.02, z, s * math.pi / 2)
            for q, word in enumerate(('NORTH LOOP', 'PORT ROAD', 'HILL STATION')):
                quad(m, PAINT, -5.4 + q * 3.7, -2 + q * 3.7, -0.02, 0.46, 0.03, lin('#1f2a30'))
                write(m, GLOW, word, (-3.7 + q * 3.7, 0.22, 0.038), 3.0, 0.27, shine('#ffd070', 1.8))
            m.pop()


def footbridge(m, deck, name):
    w, d, y = deck['w'], deck['d'], deck['y']
    m.box(METAL, w, deck['h'], d, (deck['x'], y, deck['z']), tint=STEEL_COL)
    n = max(2, round(w / 2))
    for q in range(n):
        x = deck['x'] - w / 2 + w * (q + 0.5) / n
        m.box(METAL, 0.12, 0.26, d - 0.1, (x, y - 0.27, deck['z']), tint=IRON, skip=('+y',))
        flat(m, CONCRETE, x - w / n / 2 + 0.02, x + w / n / 2 - 0.02, deck['z'] - d / 2 + 0.06, deck['z'] + d / 2 - 0.06, y + deck['h'] / 2 + 0.006, np.array([0.8, 0.8, 0.78]) * (0.85 + 0.15 * _rnd(q, 2)))
    for s in (-1, 1):
        m.box(METAL, w, 0.42, 0.1, (deck['x'], y - 0.02, deck['z'] + s * d / 2), tint=lin('#4d6f62'))
        P = rope(m, (deck['x'] - w / 2, y - 0.25, deck['z'] + s * (d / 2 + 0.05)), (deck['x'] + w / 2, y - 0.25, deck['z'] + s * (d / 2 + 0.05)), 0.0, 2, 0.008)
        for q in range(round(w / 0.9)):
            ball(m, GLOW, 0.055, P((q + 0.5) / round(w / 0.9)) - (0, 0.06, 0), shine('#ffe2b0', 3.0), tall=1.2)
        if name == 'high':
            m.push(deck['x'], y + 0.72, deck['z'] + s * 1.56, 0 if s > 0 else math.pi)
            m.box(METAL, 7.6, 0.95, 0.12, tint=IRON)
            quad(m, GLOW, -3.7, 3.7, -0.42, 0.42, 0.066, shine('#c8322a', 0.8))
            write(m, GLOW, 'NIGHT MARKET THIS WAY', (0, 0, 0.074), 7.0, 0.5, shine('#fff0c8', 2.6))
            m.pop()


# ------------------------------------------------------------------ the market hall
def hall(m, data):
    items = data['items']
    for i in items:
        mat, w, h, d = i['material'], i['w'], i['h'], i['d']
        x, y, z = i['x'], i['y'], i['z']
        if mat == FLOOR:
            street(m, i, False)
        elif i['shape'] == 'prism':
            hall_roof(m, i)
        elif i['rz']:
            stairs(m, i)
        elif mat == 'steel':
            railing(m, i)
        elif mat == 'corrugated_painted':                          # shop walls between the gates: fronts on both sides
            for s in (0, math.pi):
                m.push(x, 0, z + (d / 2 if s == 0 else -d / 2), s)
                n = max(1, round(w / 2.6))
                for q in range(n):
                    a, bw = -w / 2 + w * (q + 0.5) / n, w / n
                    k = _rnd(x + a, z, s)
                    quad(m, CORRUGATED, a - bw / 2 + 0.12, a + bw / 2 - 0.12, 0.05, 2.7, 0.0, sheet_tint(pick(CORR_TINTS, a, z, s)) * (0.8 + 0.3 * k), turn=True)
                    m.box(METAL, 0.24, 4.2, 0.12, (a - bw / 2, 2.1, 0.02), tint=STEEL_COL, skip=('-z', '-y'))
                    m.box(METAL, bw - 0.24, 0.26, 0.2, (a, 2.8, 0.06), tint=STEEL_COL, skip=('-z', '-x', '+x'))
                    m.box(METAL, bw - 0.3, 0.09, 0.06, (a, 0.1, 0.02), tint=IRON, skip=('-z',))
                    lit = k > 0.35
                    quad(m, GLOW if lit else PAINT, a - bw / 2 + 0.16, a + bw / 2 - 0.16, 3.05, 3.75, 0.05, shine(pick(['#f0dcb0', '#e2bd38', '#c8322a', '#2a8f96'], a, z, 6), 0.9) if lit else lin(pick(PAINTS, a, z, 7)))
                    words = pick(sum((SIGNS[t] for t in MIXED), []), a, z, 8 + s)
                    write(m, PAINT, words, (a, 3.4, 0.058), bw - 0.6, 0.36, np.array([0.03, 0.02, 0.02]) if lit else lin('#e6dfd0'))
                    quad(m, CORRUGATED, a - bw / 2 + 0.12, a + bw / 2 - 0.12, 3.8, 4.2, 0.0, sheet_tint('#878f93') * 0.7)
                    if k > 0.6:                                    # shirts hung out in front
                        for t in range(4):
                            shirt(m, PAINT, a - 0.75 + t * 0.5, 2.62, 0.2, 0.8, lin(pick(GOODS, a, t, z)) * 0.9)
                m.box(METAL, 0.24, 4.2, 0.12, (w / 2 - 0.12, 2.1, 0.02), tint=STEEL_COL, skip=('-z', '-y'))
                m.pop()
        elif h > 5:                                                # pillars: painted foot, collar, a number
            t = lin(pick(['#c9c0ae', '#b6b2a6'], x, z)) / lin('#c9c4b8')
            m.box(CONCRETE, w, h, d, (x, y, z), tint=t, bevel=0.03, skip=('-y', '+y'))
            m.box(PAINT, w + 0.02, 1.2, d + 0.02, (x, 0.6, z), tint=lin('#2a6a5a') * 0.8, bevel=0.03, skip=('-y', '+y'))
            m.box(PAINT, w + 0.03, 0.08, d + 0.03, (x, 1.24, z), tint=lin('#e2b23a'), skip=('-y', '+y'))
            for k in range(4):
                m.push(x, 0, z, k * math.pi / 2)
                write(m, PAINT, pick('ABCDEFGH', x) + str(1 + int(_rnd(z, x) * 8)), (0, 1.75, w / 2 + 0.006), 0.42, 0.3, lin('#a8322a'))
                m.pop()
            for y2 in (4.55, 8.75, 12.2):
                m.box(CONCRETE, w + 0.24, 0.16, d + 0.24, (x, y2 - 0.45, z), tint=t * 0.9)
        else:                                                      # the galleries: a slab on beams
            m.box(CONCRETE, w, h, d, (x, y, z), tint=(0.82, 0.8, 0.77), skip=('-y',))
            flat(m, CONCRETE, x - w / 2, x + w / 2, z - d / 2, z + d / 2, y - h / 2, (0.6, 0.58, 0.55), up=False)
            if w > 20:
                for q in range(12):
                    a = x - w / 2 + w * (q + 0.5) / 12
                    m.box(CONCRETE, 0.26, 0.28, d - 0.1, (a, y - h / 2 - 0.13, z), tint=(0.66, 0.64, 0.61), skip=('+y',))
                    m.box(GLOW, 0.1, 0.05, 1.3, (a + w / 24, y - h / 2 - 0.06, z), tint=shine('#fff2dc', 3.2 if _rnd(a, y, z) > 0.2 else 0.3))
                s = 1 if z > 0 else -1                             # a hem of tarp and bulbs along the outer edge
                n = round(w / 0.9)
                hue = [sheet_tint(q) for q in ('#2560a8', '#d8d2c4', '#c8672a', '#d8d2c4')]
                v, f, c = [], [], []
                for q in range(n):
                    a, b, k = x - w / 2 + w * q / n, x - w / 2 + w * (q + 1) / n, len(v)
                    low = 0.55 + 0.14 * (q % 2)
                    v += [(a, y - h / 2, z + s * (d / 2 + 0.03)), (b, y - h / 2, z + s * (d / 2 + 0.03)), (b, y - h / 2 - low, z + s * (d / 2 + 0.08)), (a, y - h / 2 - low, z + s * (d / 2 + 0.08))]
                    f.append((k, k + 1, k + 2, k + 3) if s < 0 else (k + 3, k + 2, k + 1, k))
                    c += [hue[q % 4] * 0.9] * 4
                m.add(TARP, v, f, tint=np.array(c), uv=[(p[0] / 2, p[1] / 2) for p in v])
                m.box(METAL, w, 0.1, 0.06, (x, y + h / 2 + 0.95, z + s * (d / 2 - 0.05)), tint=STEEL_COL)
                for q in range(round(w / 2.4) + 1):
                    m.box(METAL, 0.05, 1.0, 0.05, (x - w / 2 + 0.05 + (w - 0.1) * q / round(w / 2.4), y + h / 2 + 0.5, z + s * (d / 2 - 0.05)), tint=STEEL_COL, skip=('-y',))
    for x0, words, wide in ((-16, 'DIVISORIA NIGHT MARKET', 10.4), (16, 'EAST GATE', 6.4)):      # the names over the gates
        for s in (-1, 1):
            m.push(x0, 5.35, s * 11.72, 0 if s > 0 else math.pi)
            m.box(METAL, wide, 1.25, 0.2, tint=IRON)
            quad(m, GLOW, -wide / 2 + 0.08, wide / 2 - 0.08, -0.55, 0.55, 0.106, shine('#1f4f8a', 0.55))
            write(m, GLOW, words, (0, 0, 0.12), wide - 0.7, 0.78, shine('#fff0c8', 3.0))
            for q in range(round(wide / 0.5)):
                for y in (-0.62, 0.62):
                    ball(m, GLOW, 0.05, (-wide / 2 + 0.25 + q * 0.5, y, 0.13), shine('#ffd890', 3.2))
            m.pop()
    for k, x in enumerate(np.arange(-18, 19, 6.0)):                # strings across the open middle
        garland(m, (x, 8.15, -5.6), (x, 8.15, 5.6), 0.7, ['bulbs', 'flags', 'stars'][k % 3], 0.2 * k)
        garland(m, (x + 3, 12.2, -5.6), (x + 3, 12.2, 5.6), 1.0, 'bulbs' if k % 2 else 'flags', 0.1 * k) if x < 17 else None
    star(m, (0, 10.4, 0), 1.5, '#c8322a', math.pi / 2)
    m.box(METAL, 0.03, 2.2, 0.03, (0, 12.9, 0), tint=IRON)
    for k in range(8):                                             # long cloth banners from the upper rail
        x, s = -17.5 + k * 5, -1 if k % 2 else 1
        if True:
            v = [(x + a * 0.55, 8.7 - 2.1 * t, s * (5.62 - 0.1 * math.sin(3 * t))) for t in (0, 0.5, 1) for a in (-1, 1)]
            f = [(0, 2, 3, 1), (2, 4, 5, 3)]
            m.add(PAINT, v, f + [q[::-1] for q in f], tint=lin(pick(GOODS, x, 3)) * 0.9)


def hall_roof(m, i):
    """Two slopes of sheet with clear strips, seen from both sides, on steel trusses."""
    W, H, D, x0, y0 = i['w'], i['h'], i['d'] / 2, i['x'], i['y'] - i['h'] / 2
    n, k = round(W / 1.9), 4
    v, f, c = [], [], []
    clear_v, clear_f = [], []
    for s in (-1, 1):
        for a in range(n):
            for b in range(k):
                p = [(x0 - W / 2 + W * (a + u) / n, y0 + H * (1 - (b + t) / k), s * D * (b + t) / k) for u, t in ((0, 0), (0, 1), (1, 1), (1, 0))]
                if s < 0:
                    p = p[::-1]
                r = _rnd(a, b, s)
                if a % 5 == 2 and b in (1, 2):
                    j = len(clear_v)
                    clear_v += p + [(q[0], q[1] - 0.05, q[2]) for q in p]
                    clear_f += [(j, j + 1, j + 2, j + 3), (j + 7, j + 6, j + 5, j + 4)]
                    continue
                j = len(v)
                v += p + [(q[0], q[1] - 0.05, q[2]) for q in p]
                f += [(j, j + 1, j + 2, j + 3), (j + 7, j + 6, j + 5, j + 4)]
                t = sheet_tint('#7d5138') * 0.8 if r > 0.9 else sheet_tint('#4f7488') * (0.75 + 0.35 * r)
                c += [t] * 4 + [t * 0.55] * 4
    m.add(CORRUGATED, v, f, tint=np.array(c), uv=[(p[0] / 2, p[2] / 2) for p in v])
    m.add(PAINT, clear_v, clear_f, tint=lin('#b8c4bc') * 0.8)
    m.box(METAL, W, 0.12, 0.7, (x0, y0 + H + 0.05, 0), tint=STEEL_COL)
    m.box(METAL, W - 4, 0.5, 1.2, (x0, y0 + H + 0.4, 0), tint=sheet_tint('#5f8792') * 0.3, skip=('-y',))
    m.box(METAL, W - 3.4, 0.08, 1.8, (x0, y0 + H + 0.7, 0), tint=STEEL_COL)
    for s in (-1, 1):
        m.box(METAL, W, 0.22, 0.22, (x0, y0 - 0.04, s * (D + 0.06)), tint=STEEL_COL * np.array(0.8))
        for e in (0.35, 0.7):                                      # purlins
            m.box(METAL, W - 0.4, 0.12, 0.08, (x0, y0 + H * (1 - e) - 0.14, s * D * e), tint=IRON)
        # gable: sheet above the beam
        x = x0 + s * (W / 2 - 0.35)
        tri = [(x, y0, -D * 0.98), (x, y0, D * 0.98), (x, y0 + H * 0.98, 0)]
        m.add(CORRUGATED, tri, [(0, 1, 2), (2, 1, 0)], tint=sheet_tint('#5f8792') * 0.8, uv=[(p[2] / 2, p[1] / 2) for p in tri])
    for x in (-26.6, -21.6, -16, -10.4, -5, 0, 5, 10.4, 16, 21.6, 26.6):
        m.box(METAL, 0.12, 0.16, 2 * D - 1, (x, y0 - 0.05, 0), tint=STEEL_COL)
        for s in (-1, 1):
            m.tube(METAL, [(x, y0 + H - 0.2, 0), (x, y0 + 0.08, s * (D - 0.4))], 0.06, 4, STEEL_COL)
            for a, b in ((0.0, 0.3), (0.3, 0.3), (0.3, 0.6), (0.6, 0.6)):
                m.tube(METAL, [(x, y0, s * D * a), (x, y0 + H * (1 - b) - 0.2, s * D * b)], 0.035, 3, STEEL_COL)
        for z in (-8.4, 8.4):                                      # hall lamps
            m.box(METAL, 0.02, 0.8, 0.02, (x, y0 - 0.45, z), tint=IRON)
            m.lathe(METAL, [(0.42, -1.12), (0.12, -0.82), (0.1, -0.7)], 10, (x, y0, z), I3, STEEL_COL, caps=(False, True))
            m.lathe(GLOW, [(0.36, -1.1), (0.37, -1.09)], 10, (x, y0, z), I3, np.clip(shine('#fff2dc', 4), 0, 1))


# ------------------------------------------------------------------ props
WOOD = np.array([0.62, 0.46, 0.32])                # boards and cardboard, on the jute texture


def goods_on(m, w, d, y, seed, n=26, glow=False):
    g = np.random.default_rng(seed)
    for k in range(n):
        x, z = g.uniform(-w / 2 + 0.12, w / 2 - 0.12), g.uniform(-d / 2 + 0.1, d / 2 - 0.1)
        c, R = lin(GOODS[g.integers(len(GOODS))]), _turn_y(g.uniform(-0.4, 0.4))
        r = g.random()
        if r < 0.45:
            for q in range(g.integers(2, 5)):
                m.box(PAINT, 0.24, 0.035, 0.18, (x, y + 0.02 + q * 0.038, z), R, lin(GOODS[g.integers(len(GOODS))]) * 0.9, skip=('-y',))
        elif r < 0.75:
            for s in (-0.05, 0.05):
                m.box(PAINT, 0.085, 0.04, 0.23, (x + s, y + 0.02, z), R, c, skip=('-y',))
        else:
            m.lathe(PAINT, [(0.08, y), (0.12, y + 0.13)], 8, (x, 0, z), I3, c, caps=(False, True))


def p_stall_table(m):
    """A market table under a cloth, piled with goods in trays."""
    m.box(SACK, 2.4, 0.05, 1.18, (0, 0.76, 0), tint=WOOD * 0.8, bevel=0.01)
    for sx in (-1.12, 1.12):
        for sz in (-0.52, 0.52):
            m.box(METAL, 0.05, 0.74, 0.05, (sx, 0.37, sz), tint=IRON, skip=('-y', '+y'))
        m.box(METAL, 0.04, 0.04, 1.04, (sx, 0.16, 0), tint=IRON)
    n = 24                                                          # the cloth hangs in folds
    path = [(-1.21, 0.6), (1.21, 0.6), (1.21, -0.6), (-1.21, -0.6)]
    for k in range(4):
        a, b = np.array(path[k]), np.array(path[(k + 1) % 4])
        out = np.array([b[1] - a[1], a[0] - b[0]]) * -1
        out = out / np.linalg.norm(out)
        c = n if k % 2 == 0 else n // 2
        v, t = [], []
        for q in range(c + 1):
            p = a + (b - a) * q / c
            f = p + out * 0.022 * (1 + math.sin(q * 2.1 + k))
            v += [(p[0], 0.79, p[1]), (f[0], 0.17 + 0.03 * math.sin(q * 1.3), f[1])]
            t += [sheet_tint('#2560a8') * 0.95, sheet_tint('#2560a8') * (0.62 + 0.14 * math.sin(q * 2.1 + k))]
        m.add(TARP, v, [(q * 2, q * 2 + 1, q * 2 + 3, q * 2 + 2) for q in range(c)], tint=np.array(t), uv=[(p[0] / 2 + p[2] / 2, p[1] / 2) for p in v], smooth=True)
    for x in (-0.8, 0, 0.8):
        m.box(PAINT, 0.74, 0.03, 1.06, (x, 0.80, 0), tint=lin('#d8d2c4'), skip=('-y',))
        for s in (-1, 1):
            m.box(PAINT, 0.74, 0.09, 0.025, (x, 0.83, s * 0.53), tint=lin('#b8322a'), skip=('-y',))
        m.push(x, 0, 0)
        goods_on(m, 0.72, 1.0, 0.815, int(x * 10) + 20, 9)
        m.pop()
    m.box(PAINT, 0.4, 0.2, 0.015, (0.3, 0.93, 0.56), tint=lin('#e2bd38'))
    write(m, PAINT, 'SALE', (0.3, 0.93, 0.569), 0.32, 0.12, lin('#8a1c14'))


def pillow(m, w, h, d, at, yaw, tint):
    """A full sack: fat in the middle, pinched at the ends, tied ears at the corners."""
    v, nx, a = [], 6, 8
    for i in range(nx + 1):
        s = i / nx * 2 - 1
        k = (1 - abs(s) ** 4) * 0.72 + 0.28
        for j in range(a):
            t = j / a * 2 * math.pi
            c, q = math.cos(t), math.sin(t)
            v.append((s * w / 2, math.copysign(abs(q) ** 0.7, q) * h / 2 * k, math.copysign(abs(c) ** 0.6, c) * d / 2 * (0.86 + 0.14 * k)))
    f = [(i * a + j, i * a + (j + 1) % a, (i + 1) * a + (j + 1) % a, (i + 1) * a + j) for i in range(nx) for j in range(a)]
    f += [tuple(range(a))[::-1], tuple(nx * a + j for j in range(a))]
    m.add(SACK, v, f, at, _turn_y(yaw), tint, smooth=True)
    R = _turn_y(yaw)
    for sx in (-1, 1):
        m.box(SACK, 0.05, 0.07, d * 0.8, np.array(at) + R @ np.array([sx * (w / 2 + 0.005), 0, 0]), R, np.array(tint) * 0.7)


def p_sack_pile(m):
    """Rice and flour sacks on a pallet, the top one stencilled."""
    for z in (-0.5, 0, 0.5):
        m.box(SACK, 1.78, 0.07, 0.12, (0, 0.035, z), tint=WOOD * 0.6)
    for k in range(7):
        m.box(SACK, 0.2, 0.03, 1.18, (-0.78 + k * 0.26, 0.085, 0), tint=WOOD * (0.65 + 0.2 * _rnd(k)))
    rows = [(0.24, [(-0.44, -0.3, 0), (0.44, -0.3, 0.05), (-0.44, 0.3, -0.04), (0.44, 0.3, 0)]), (0.5, [(-0.3, -0.28, 1.5), (0.32, -0.28, 1.6), (-0.42, 0.28, 0.03), (0.42, 0.26, -0.06)]), (0.75, [(-0.2, -0.05, 0.12), (0.46, 0.05, 1.45)]), (0.98, [(-0.02, 0.0, -0.1)])]
    for y, l in rows:
        for k, (x, z, yaw) in enumerate(l):
            s = 0.62 if yaw > 1 else 0.86
            pillow(m, s, 0.29, 0.56 if yaw < 1 else 0.5, (x, y, z), yaw, np.array([1, 0.96, 0.9]) * (0.78 + 0.22 * _rnd(x, y, z)))
    m.push(-0.02, 1.128, 0, -0.1)
    for q, ch in enumerate('RICE'):
        v, f, _ = _letter(ch)
        m.add(PAINT, [(x * 0.13 - 0.21 + q * 0.14, 0.002, -y * 0.13) for x, y in v], f, tint=lin('#1f3f6a'))
    m.pop()


def slatted(m, w, h, d, at, yaw, tint, n=4):
    """A crate of boards with gaps, and something dark inside."""
    m.push(*at, yaw)
    m.box(PAINT, w - 0.06, h - 0.04, d - 0.06, tint=np.array([0.03, 0.022, 0.016]))
    for q in range(n):
        y = -h / 2 + h * (q + 0.5) / n
        for s in (-1, 1):
            c = np.array(tint) * (0.8 + 0.3 * _rnd(q, s, at[0]))
            m.box(SACK, w, h / n * 0.76, 0.022, (0, y, s * (d / 2 - 0.011)), tint=c)
            m.box(SACK, 0.022, h / n * 0.76, d - 0.04, (s * (w / 2 - 0.011), y, 0), tint=c * 0.92)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box(SACK, 0.05, h, 0.05, (sx * (w / 2 - 0.03), 0, sz * (d / 2 + 0.008)), tint=np.array(tint) * 0.7)
    for q in range(4):
        m.box(SACK, w / 4 - 0.02, 0.022, d, (-w / 2 + w * (q + 0.5) / 4, h / 2, 0), tint=np.array(tint) * (0.85 + 0.25 * _rnd(q, at[2])))
    m.pop()


def plastic_crate(m, w, h, d, at, yaw, hue):
    m.push(*at, yaw)
    c = lin(hue)
    m.box(PAINT, w - 0.05, h - 0.02, d - 0.05, tint=c * 0.35)
    for y, t in ((-h / 2 + 0.05, 0.1), (h / 2 - 0.04, 0.08), (0, 0.05)):
        m.box(PAINT, w, t, d, (0, y, 0), tint=c, skip=() if y > 0.05 else ('+y', '-y'))
    for k, (L, D) in enumerate(((w, d), (d, w), (w, d), (d, w))):
        m.push(0, 0, 0, k * math.pi / 2)
        for q in range(6):
            m.box(PAINT, 0.03, h - 0.1, 0.03, (-L / 2 + 0.03 + (L - 0.06) * q / 5, 0, D / 2 - 0.015), tint=c * 0.9, skip=('-y', '+y', '-z'))
        m.pop()
    m.pop()


def p_crate_stack(m):
    """Fruit crates of board and of plastic on a pallet."""
    for z in (-0.5, 0, 0.5):
        m.box(SACK, 1.38, 0.07, 0.12, (0, 0.035, z), tint=WOOD * 0.6)
    for k in range(6):
        m.box(SACK, 0.18, 0.03, 1.18, (-0.6 + k * 0.24, 0.085, 0), tint=WOOD * 0.7)
    slatted(m, 0.7, 0.44, 0.56, (-0.33, 0.33, -0.28), 0.03, WOOD * 1.3)
    slatted(m, 0.7, 0.44, 0.52, (-0.32, 0.33, 0.29), -0.04, WOOD * 1.1)
    slatted(m, 0.68, 0.44, 0.56, (-0.3, 0.79, -0.2), 0.1, WOOD * 1.2)
    for q, hue in enumerate(('#1f4f8a', '#1f4f8a', '#c8672a', '#2f7a4a')):
        plastic_crate(m, 0.58, 0.3, 0.44, (0.37, 0.25 + q * 0.31, -0.28 + 0.02 * (q % 2)), 0.05 * (q % 2 - 0.5), hue)
    for q, hue in enumerate(('#a8322a', '#c8672a', '#1f4f8a')):
        plastic_crate(m, 0.58, 0.3, 0.44, (0.36, 0.25 + q * 0.31, 0.3), -0.06 * (q % 2), hue)
    slatted(m, 0.62, 0.4, 0.5, (-0.28, 1.22, -0.16), -0.12, WOOD * 1.3)
    slatted(m, 0.6, 0.36, 0.46, (-0.3, 0.75, 0.32), 0.06, WOOD * 1.25)
    for k in range(9):
        ball(m, PAINT, 0.075, (0.18 + (k % 3) * 0.17, 1.13, 0.16 + (k // 3) * 0.14), lin('#d88924') * (0.8 + 0.3 * _rnd(k)), 7)


def p_concrete_block(m):
    """A road barrier with worn stripes and lifting eyes."""
    prof = [(-0.35, 0.0), (0.35, 0.0), (0.35, 0.18), (0.16, 0.42), (0.12, 1.06), (0.09, 1.09), (-0.09, 1.09), (-0.12, 1.06), (-0.16, 0.42), (-0.35, 0.18)]
    k = len(prof)
    v = [(x, y, z) for x in (-1.2, 1.2) for z, y in prof]
    m.add(CONCRETE, v, [tuple(range(k))[::-1], tuple(range(k, 2 * k))] + [(j, (j + 1) % k, k + (j + 1) % k, k + j) for j in range(k)], tint=(0.95, 0.94, 0.9))
    for s in (-1, 1):                                              # slanted stripes on both faces, lying on the slope
        for q in range(6):
            a = -1.12 + q * 0.38
            p = [(a, 0.5), (a + 0.19, 0.5), (a + 0.37, 0.94), (a + 0.18, 0.94)]
            z = lambda y: 0.16 - (y - 0.42) / 0.64 * 0.04 + 0.004
            w = [(x, y, s * z(y)) for x, y in p]
            m.add(PAINT, w, [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], tint=lin('#d8a62a' if q % 2 else '#1c1c1c') * (0.7 + 0.3 * _rnd(q, s)))
    for x in (-0.7, 0.7):
        a = np.linspace(0, math.pi, 7)
        m.tube(METAL, [(x + math.cos(t) * 0.08, 1.07 + math.sin(t) * 0.09, 0) for t in a], 0.014, 5, IRON)


def p_egg_trays(m):
    """Trays of eggs, stacked and tied, on a crate."""
    slatted(m, 0.86, 0.42, 0.64, (0, 0.22, 0), 0, WOOD * 1.2)
    for s in (-0.21, 0.21):
        for k in range(8):
            y = 0.47 + k * 0.066
            R = _turn_y(0.05 * (_rnd(k, s) - 0.5))
            m.box(PAINT, 0.38, 0.05, 0.56, (s, y, 0), R, lin('#9a8f7c') * (0.8 + 0.25 * _rnd(k, s, 2)), bevel=0.012)
        for a in range(5):
            for b in range(7):
                ball(m, PAINT, 0.031, (s - 0.144 + a * 0.072, 0.975, -0.225 + b * 0.075), lin('#e6d8c2' if _rnd(a, b, s) > 0.4 else '#c89a6a'), 6, tall=1.3)
        m.box(PAINT, 0.012, 0.56, 0.58, (s, 0.74, 0), tint=lin('#c8322a'), skip=('-y',))


def p_glass_case(m):
    """A lit counter case with watches and trinkets."""
    m.box(PAINT, 1.26, 0.4, 0.56, (0, 0.22, 0), tint=lin('#6a2f22'), bevel=0.015)
    m.box(METAL, 1.3, 0.05, 0.6, (0, 0.44, 0), tint=STEEL_COL)
    for sx in (-0.63, 0.63):
        for sz in (-0.28, 0.28):
            m.box(METAL, 0.03, 0.62, 0.03, (sx, 0.77, sz), tint=STEEL_COL)
    m.box(METAL, 1.3, 0.035, 0.03, (0, 1.08, 0.285), tint=STEEL_COL)
    m.box(METAL, 1.3, 0.035, 0.03, (0, 1.08, -0.285), tint=STEEL_COL)
    for sx in (-0.635, 0.635):
        m.box(METAL, 0.03, 0.035, 0.6, (sx, 1.08, 0), tint=STEEL_COL)
    m.box(GLOW, 1.22, 0.02, 0.54, (0, 0.475, 0), tint=shine('#e8dcc4', 0.7))
    m.box(GLOW, 1.16, 0.02, 0.02, (0, 1.05, 0.26), tint=shine('#fff4e4', 3.2))
    m.box(PAINT, 1.22, 0.016, 0.34, (0, 0.76, -0.08), tint=(0.5, 0.56, 0.56))
    g = np.random.default_rng(5)
    for y, z0, n in ((0.49, 0.18, 2), (0.49, 0.0, 2), (0.49, -0.18, 2), (0.775, 0.0, 1), (0.775, -0.17, 1)):
        for k in range(8):
            c, x = GOODS[g.integers(9)], -0.53 + k * 0.15
            if g.random() < 0.5:
                m.box(GLOW, 0.1, 0.055, 0.09, (x, y + 0.03, z0), tint=shine(c, 0.6), skip=('-y',))
            else:
                m.lathe(GLOW, [(0.03, y), (0.036, y + 0.05), (0.02, y + 0.1)], 7, (x, 0, z0), I3, shine(c if g.random() < 0.5 else '#e2bd38', 0.7), caps=(False, True))


def p_basin_stack(m):
    """Plastic basins one in the other, a pail and ladles beside them."""
    for k, hue in enumerate(('#2560a8', '#c8322a', '#2f8a58', '#e2bd38', '#e07aa0', '#c8672a')):
        y = k * 0.09
        m.lathe(PAINT, [(0.24, y), (0.35, y + 0.23), (0.385, y + 0.24), (0.385, y + 0.262), (0.34, y + 0.262)] + ([(0.24, y + 0.05), (0.0, y + 0.05)] if k == 5 else []), 20, (0, 0, 0), I3, lin(hue), caps=(k == 0, False))
    for q, hue in enumerate(('#2a8f96', '#8f3f8a')):
        m.lathe(PAINT, [(0.12, 0.52 + q * 0.07), (0.16, 0.8 + q * 0.07), (0.17, 0.81 + q * 0.07), (0.15, 0.81 + q * 0.07), (0.115, 0.56 + q * 0.07), (0.0, 0.56 + q * 0.07)], 14, (0.02, 0, -0.02), I3, lin(hue), caps=(True, False))


def p_gas_stove(m):
    """A street kitchen: steel cart, two burners, a wok and a pot, and the cylinder underneath."""
    for sx in (-0.52, 0.52):
        for sz in (-0.31, 0.31):
            m.box(METAL, 0.04, 0.78, 0.04, (sx, 0.39, sz), tint=STEEL_COL, skip=('-y', '+y'))
    m.box(METAL, 1.1, 0.04, 0.68, (0, 0.8, 0), tint=STEEL_COL * np.array(1.6), bevel=0.01)
    m.box(METAL, 1.06, 0.03, 0.64, (0, 0.14, 0), tint=STEEL_COL)
    quad(m, CORRUGATED, -0.5, 0.5, 0.2, 0.76, 0.325, sheet_tint('#b8322a') * 0.8, turn=True, both=True)
    m.box(METAL, 1.1, 0.2, 0.02, (0, 0.92, -0.33), tint=STEEL_COL * np.array(1.4))
    m.lathe(PAINT, [(0.13, 0.16), (0.155, 0.2), (0.155, 0.5), (0.12, 0.58), (0.05, 0.6)], 14, (-0.3, 0, -0.08), I3, lin('#2a6aa8'))
    m.lathe(METAL, [(0.09, 0.6), (0.09, 0.67)], 10, (-0.3, 0, -0.08), I3, STEEL_COL)
    m.tube(PAINT, [(-0.3, 0.66, -0.08), (-0.1, 0.55, 0), (0.05, 0.6, 0), (0.1, 0.77, 0)], 0.012, 5, lin('#c8672a'))
    for x in (-0.27, 0.27):
        m.lathe(METAL, [(0.13, 0.82), (0.14, 0.85), (0.1, 0.86)], 12, (x, 0, 0), I3, IRON, caps=(False, False))
        m.lathe(GLOW, [(0.1, 0.835), (0.085, 0.87)], 10, (x, 0, 0), I3, np.array([0.05, 0.3, 1.0]), caps=(False, False))
    m.lathe(METAL, [(0.08, 0.86), (0.2, 0.92), (0.26, 0.985), (0.25, 0.985), (0.19, 0.935), (0.0, 0.89)], 18, (0.27, 0, 0), I3, IRON, caps=(True, False))
    m.lathe(PAINT, [(0.19, 0.945), (0.0, 0.955)], 12, (0.27, 0, 0), I3, lin('#a8621c'), caps=(False, False))
    m.tube(SACK, [(0.44, 0.98, 0.1), (0.53, 1.0, 0.18)], 0.018, 5, WOOD)
    m.lathe(METAL, [(0.17, 0.86), (0.18, 0.88), (0.18, 0.98), (0.19, 0.99), (0.17, 0.99), (0.0, 1.0)], 16, (-0.27, 0, 0), I3, STEEL_COL * np.array(1.8), caps=(True, False))


def p_clothes_rail(m):
    """A rail on wheels full of shirts and dresses."""
    for sx in (-0.97, 0.97):
        m.box(METAL, 0.04, 0.04, 0.56, (sx, 0.1, 0), tint=STEEL_COL)
        m.tube(METAL, [(sx, 0.1, 0), (sx, 1.74, 0)], 0.018, 6, STEEL_COL * np.array(1.6))
        for sz in (-0.25, 0.25):
            m.lathe(PAINT, [(0.04, -0.015), (0.04, 0.015)], 8, (sx, 0.045, sz), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]]), (0.02, 0.02, 0.02))
    m.tube(METAL, [(-0.97, 1.74, 0), (0.97, 1.74, 0)], 0.018, 6, STEEL_COL * np.array(1.6))
    m.box(METAL, 1.94, 0.03, 0.03, (0, 0.14, 0), tint=STEEL_COL)
    g = np.random.default_rng(3)
    for k in range(20):
        x, c = -0.88 + k * 0.093, lin(GOODS[g.integers(9)]) * g.uniform(0.7, 1.0)
        long, wide, yaw = g.uniform(0.62, 1.15), g.uniform(0.2, 0.25), math.pi / 2 + g.uniform(-0.25, 0.25)
        m.tube(METAL, [(x, 1.76, 0), (x, 1.69, 0)], 0.006, 3, STEEL_COL)
        out = [(-0.07, 0), (-wide, -0.07), (-wide - 0.03, -0.27), (-wide + 0.05, -0.28), (-wide + 0.04, -long), (wide - 0.04, -long), (wide - 0.05, -0.28), (wide + 0.03, -0.27), (wide, -0.07), (0.07, 0)]
        v = [(a, b, s * 0.022) for s in (-1, 1) for a, b in out]
        n = len(out)
        f = [(0, 1, 2, 3), (0, 3, 6, 9), (3, 4, 5, 6), (6, 7, 8, 9)]
        F = [tuple(n + q for q in r) for r in f]
        f = [r[::-1] for r in f]
        rim = [(q, (q + 1) % n, n + (q + 1) % n, n + q) for q in range(n)]
        m.add(PAINT, v, f[::1] + F + rim, (x, 1.7, 0), _turn_y(yaw), c, smooth=False)


def p_parol(m):
    """A star lantern of bamboo and paper, with tails."""
    star(m, (0, 0.52, 0), 0.4, '#c8322a')
    pts = [(math.sin(k * math.pi / 5) * (0.41 if k % 2 == 0 else 0.172), 0.52 + math.cos(k * math.pi / 5) * (0.41 if k % 2 == 0 else 0.172), 0) for k in range(11)]
    m.tube(SACK, pts, 0.012, 4, WOOD)
    a = np.linspace(0, 2 * math.pi, 21)
    m.tube(SACK, [(math.sin(t) * 0.43, 0.52 + math.cos(t) * 0.43, 0) for t in a], 0.01, 4, WOOD)


def p_delivery_truck(m):
    import sabit_binondo
    sabit_binondo.p_delivery_truck(m)


PROPS = {
    'stall_table': ('solid', p_stall_table),
    'sack_pile': ('solid', p_sack_pile),
    'crate_stack': ('solid', p_crate_stack),
    'concrete_block': ('solid', p_concrete_block),
    'egg_trays': ('breaks', p_egg_trays),
    'glass_case': ('breaks', p_glass_case),
    'basin_stack': ('breaks', p_basin_stack),
    'gas_stove': ('breaks', p_gas_stove),
    'clothes_rail': ('hangs', p_clothes_rail),
    'parol': ('hangs', p_parol),
    'delivery_truck': ('explodes', p_delivery_truck),
}
# The jeepney is the one the game already has: vehicles/jeepney.glb.


def prop(name, location=(0, 0, 0), turn=0.0):
    if name == 'jeepney':
        o = _jeepney()
    else:
        m = DivisoriaModel()
        PROPS[name][1](m)
        o = m.objects(name)
        o['triangles'] = m.triangles()
    o.location, o.rotation_euler = location, (0, 0, turn)
    return o


def _jeepney():
    was = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(_HERE, '..', 'vehicles', 'jeepney.glb'))
    new = [o for o in bpy.data.objects if o not in was]
    root = bpy.data.objects.new('jeepney', None)
    bpy.context.scene.collection.objects.link(root)
    for o in new:
        if o.parent is None:
            o.parent = root
    root['triangles'] = sum(len(o.data.loop_triangles) or sum(len(p.vertices) - 2 for p in o.data.polygons) for o in new if o.type == 'MESH')
    return root


def lights(data):
    """Where bulbs light the street: a few per block, well apart. Power is in candela. build_kit.py asks for them."""
    if data['role'] == 'edge':
        return []
    if data['name'] == 'landmark':
        return [dict(x=x, y=y, z=z, color=[1.0, 0.7, 0.4], power=70 if y < 9 else 90, reach=18 if y < 9 else 22) for x, y, z in ((-16, 3.7, -8), (-16, 3.7, 8), (0, 3.7, -7), (0, 3.7, 7), (16, 3.7, 0), (-24, 7.6, 0), (24, 7.6, 0), (0, 10.4, 0))]
    at = []
    for i in data['items']:
        if i['material'].startswith('tarp') and abs(i['w'] - 4.6) > 0.01:
            nx, nz = -math.sin(i['rz']), math.sin(i['rx'])
            k = math.hypot(nx, nz)
            at.append((i['x'] + nx / k * 1.1, 2.75, i['z'] + nz / k * 1.1))
    out = []
    while at and len(out) < 4:
        far = lambda q: min([math.dist(q, o) for o in out] or [100 - abs(q[0]) - abs(q[2])])
        q = max(at, key=far)
        if far(q) < 7:
            break
        out.append(q)
    return [dict(x=x, y=y, z=z, color=[1.0, 0.68, 0.36] if k % 3 else [1.0, 0.8, 0.58], power=46, reach=15) for k, (x, y, z) in enumerate(out)]


# ------------------------------------------------------------------ a whole block
def groups(items):
    """The plan's shapes as houses (base, rooms, front, awning) and the rest."""
    out, rest, k = [], [], 0
    while k < len(items):
        q = items[k:k + 4]
        names = [i['material'] for i in q]
        if len(q) == 4 and names[:3] == ['concrete', 'corrugated_painted', 'steel'] and names[3].startswith('tarp') and q[0]['x'] == q[1]['x'] and q[0]['z'] == q[1]['z'] and abs(q[1]['y'] - q[1]['h'] / 2 - 4) < 0.01:
            out.append(q)
            k += 4
        else:
            rest.append(items[k])
            k += 1
    return out, rest


def _rest(m, i, name):
    mat, big = i['material'], max(i['w'], i['d'])
    if mat == FLOOR:
        street(m, i, i['y'] > 0)
    elif mat.startswith('tarp'):
        hung(m, i, 1)
    elif mat == 'timber':
        pole(m, i, name)
    elif i['shape'] == 'cylinder':
        m.lathe(METAL, [(i['w'], -i['h'] / 2), (i['w'], i['h'] / 2)], 12, (i['x'], i['y'], i['z']), I3, STEEL_COL)
        m.lathe(CONCRETE, [(i['w'] + 0.16, 0), (i['w'] + 0.12, 0.3)], 10, (i['x'], i['y'] - i['h'] / 2, i['z']), I3, (0.9, 0.9, 0.86))
        m.lathe(PAINT, [(i['w'] + 0.006, 0.4), (i['w'] + 0.006, 1.1)], 12, (i['x'], i['y'] - i['h'] / 2, i['z']), I3, lin('#e2b23a') * 0.85, caps=(False, False))
    elif mat == 'steel' and min(i['w'], i['d']) < 0.2:
        railing(m, i)
    elif mat == 'steel':
        footbridge(m, i, name)
    elif mat == 'corrugated_painted' and i['h'] < 0.5:
        canopy(m, i, name)
    elif mat == 'corrugated_painted' and big > 1:
        container(m, i, 1)
    elif mat == 'corrugated_painted':
        m.box(METAL, 0.3, i['h'], 0.3, (i['x'], i['y'], i['z']), tint=STEEL_COL)
        m.box(CONCRETE, i['w'], 1.0, i['d'], (i['x'], 0.5, i['z']), tint=(0.9, 0.9, 0.86), bevel=0.03)
        for q in range(3):
            m.box(PAINT, i['w'] + 0.01, 0.14, i['d'] + 0.01, (i['x'], 0.24 + q * 0.28, i['z']), tint=lin('#e2b23a' if q % 2 == 0 else '#1c1c1c'), skip=('-y', '+y'))
    else:                                                          # the platform of the bus bay
        m.box(CONCRETE, i['w'], i['h'], i['d'], (i['x'], i['y'], i['z']), tint=(0.95, 0.94, 0.9), bevel=0.02, skip=('-y',))
        for s in (-1, 1):
            m.box(PAINT, 0.14, 0.012, i['d'] - 0.2, (i['x'] + s * (i['w'] / 2 - 0.1), i['y'] + i['h'] / 2, i['z']), tint=lin('#e2b23a') * 0.85, skip=('-y',))


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False):
    name = name or data.get('name', 'Block')
    plan = data.get('name', name)
    m = DivisoriaModel()
    if plan == 'landmark':
        hall(m, data)
    else:
        items = [i for i in data['items'] if i['w'] < 80]
        houses, rest = groups(items)
        boxes = [{**l, 'y': (h['y'] + h['h'] / 2) / 2, 'h': h['y'] + h['h'] / 2} for l, h, _, _ in houses]
        limit = (data['size'][0] / 2, data['size'][1] / 2) if data.get('role') != 'edge' else (data['size'][0] / 2, 99)
        fronts = []
        for l, h, f, t in houses:
            house(m, l, h, f, t, plan, boxes, limit)
            nx, nz = np.sign(round(f['x'] - l['x'], 2)), np.sign(round(f['z'] - l['z'], 2))
            c, half = (l['z'], l['d'] / 2) if nx else (l['x'], l['w'] / 2)
            fronts.append(dict(n=(nx, nz), at=(l['x'] + nx * l['w'] / 2, 0, l['z'] + nz * l['d'] / 2), lo=c - half, hi=c + half))
        for i in rest:
            _rest(m, i, plan)
        if data.get('role') != 'edge':
            overhead(m, plan, fronts, [i for i in rest if i['material'] == 'timber'])
    if data.get('role') != 'edge':
        litter(m, data)
    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = DivisoriaModel()
        for p in data.get('props', []) + [dict(v, id=v['kind']) for v in data.get('vehicles', [])]:
            if p['id'] in PROPS:
                q.push(p['x'], p['y'], p['z'], p['yaw'])
                PROPS[p['id']][1](q)
                q.pop()
            elif p['id'] == 'jeepney':
                o = _jeepney()
                o.parent, o.location, o.rotation_euler = root, (p['x'], -p['z'], p['y']), (0, 0, p['yaw'])
        if q.parts:
            q.objects(f'{name} props', root)
    return root


# ------------------------------------------------------------------ rendering & export CLI
def _clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for ld in list(bpy.data.lights):
        bpy.data.lights.remove(ld)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)
    for img in list(bpy.data.images):
        if img.users == 0:
            bpy.data.images.remove(img)


def _setup_cycles_gpu(samples=32, width=1920, height=1080):
    sk.cycles(samples=samples, width=width, height=height)
    sc = bpy.context.scene
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for dt in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = dt
            prefs.get_devices()
            if any(d.type == dt for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == dt)
                sc.cycles.device = 'GPU'
                break
        except Exception:
            pass


def render_module_sheet(scratch_dir, only=None):
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    mods = ss.load('stages/divisoria/blockout/modules.json')['modules']
    stats = []
    for m_data in [m for m in mods if not only or m['name'] in only.split(',')]:
        _clear_scene()
        bname = m_data['name']
        is_edge = m_data['role'] == 'edge'
        root = block(m_data, name=bname, props=not is_edge, floor=not is_edge)
        person = ss.person()
        person.location = (-16.0, 2.0, 0.0) if bname == 'landmark' else ((0.0, -5.8, 0.0) if is_edge else (-2.2, 0.0, 0.0))
        person.parent = root

        sl.look('divisoria', 'dawn')
        horizon = bpy.data.objects.get('SABIT Look Horizon')
        if horizon:
            horizon.hide_render = True
            horizon.hide_viewport = True
        w = bpy.context.scene.world
        if w and w.use_nodes:
            bg = w.node_tree.nodes.get('Background')
            if bg:
                for lnk in list(bg.inputs['Color'].links):
                    w.node_tree.links.remove(lnk)
                bg.inputs['Color'].default_value = (0.78, 0.78, 0.79, 1.0)
                bg.inputs['Strength'].default_value = 1.0
        bpy.context.scene.view_settings.exposure = 0.0

        rw, rh = (1200, 620) if bname == 'landmark' else (600, 620)
        _setup_cycles_gpu(samples=32, width=rw, height=rh)
        sc = bpy.context.scene
        cam_data = bpy.data.cameras.new('CardCam')
        cam_data.lens = 35
        cam = bpy.data.objects.new('CardCam', cam_data)
        if bname == 'landmark':
            loc, tgt = Vector((-42.0, -48.0, 34.0)), Vector((0.0, 0.0, 6.0))
        elif bname == 'edge':
            loc, tgt = Vector((-24.0, -32.0, 20.0)), Vector((0.0, 0.0, 4.0))
        elif bname == 'edge-corner':
            loc, tgt = Vector((-16.0, -20.0, 14.0)), Vector((0.0, 0.0, 3.8))
        else:
            loc, tgt = Vector((-30.0, -34.0, 26.0)), Vector((0.0, 0.0, 4.2))
        cam.location = loc
        cam.rotation_euler = (tgt - loc).to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(cam)
        sc.camera = cam
        sc.render.image_settings.file_format = 'JPEG'
        sc.render.image_settings.quality = 92
        sc.render.filepath = os.path.join(scratch_dir, f'{bname}.jpg')
        bpy.ops.render.render(write_still=True)

        stats.append({
            'name': bname,
            'title': m_data.get('title', bname),
            'size': m_data.get('size', [32, 32]),
            'hooks': len(m_data.get('hooks', [])),
            'triangles': int(root['triangles']),
        })
        print(f"{bname:12s} | tris={root['triangles']:5d}", flush=True)
    json.dump(stats, open(os.path.join(scratch_dir, f"stats{'_' + only if only else ''}.json"), 'w'), indent=1)


def compose_module_sheet(scratch_dir):
    from PIL import Image, ImageDraw, ImageFont

    stats = json.load(open(os.path.join(scratch_dir, 'stats.json')))
    by_name = {s['name']: s for s in stats}
    sheet = Image.new('RGB', (3840, 2160), (226, 226, 227))
    draw = ImageDraw.Draw(sheet)

    def font(sz, bold=False):
        for p in ([r'C:\Windows\Fonts\arialbd.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'] if bold
                  else [r'C:\Windows\Fonts\arial.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default(sz)

    f_h1, f_sub, f_name, f_meta = font(84, True), font(32), font(22, True), font(21)
    draw.text((88, 48), 'DIVISORIA NIGHT MARKET: FINISHED BLOCKS', fill=(30, 32, 36), font=f_h1)
    draw.text((92, 148), 'Every block on the 32 m grid, all from the same angle. The figure is 1.8 m tall.', fill=(72, 74, 78), font=f_sub)

    rows = [
        [('landmark', 2), ('base', 1), ('straight-a', 1), ('straight-b', 1), ('corner-a', 1)],
        [('corner-b', 1), ('tee-a', 1), ('tee-b', 1), ('crossing-a', 1), ('crossing-b', 1), ('dense-a', 1)],
        [('dense-b', 1), ('dense-c', 1), ('plaza', 1), ('high', 1), ('edge', 1), ('edge-corner', 1)],
    ]
    margin_x, top_y, gap_x, gap_y = 88, 224, 26, 26
    col_w = (3840 - 2 * margin_x - 5 * gap_x) // 6
    row_h = (2160 - top_y - 68 - 2 * gap_y) // 3

    for r_idx, row in enumerate(rows):
        cx, cy = margin_x, top_y + r_idx * (row_h + gap_y)
        for bname, span in row:
            cw = span * col_w + (span - 1) * gap_x
            draw.rounded_rectangle((cx, cy, cx + cw, cy + row_h), radius=14, fill=(238, 238, 239), outline=(204, 204, 206), width=2)
            im = Image.open(os.path.join(scratch_dir, f'{bname}.jpg')).convert('RGB')
            sheet.paste(im.resize((cw - 24, row_h - 92), Image.Resampling.LANCZOS), (cx + 12, cy + 52))
            st = by_name[bname]
            draw.text((cx + 20, cy + 16), f"{bname}  —  {st['title']}", fill=(32, 34, 38), font=f_name)
            sw, sd = st['size']
            draw.text((cx + 20, cy + row_h - 36), f"{sw} × {sd} m, {st['hooks']} hooks, {st['triangles'] / 1000:.1f}k triangles", fill=(85, 88, 92), font=f_meta)
            cx += cw + gap_x

    out_path = os.path.join(os.path.dirname(_HERE), 'stages', 'divisoria', 'module_sheet.jpg')
    sheet.save(out_path, quality=94, subsampling=0)
    print('Saved:', out_path, flush=True)


def render_prop_sheet(scratch_dir, only=None):
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    brief = json.load(open(os.path.join(os.path.dirname(_HERE), 'stages', 'divisoria', 'brief.json')))
    items = brief['props'] + brief['vehicles']
    stats = []
    for item in [i for i in items if not only or i['name'] in only.split(',')]:
        _clear_scene()
        pname = item['name']
        root = prop(pname, location=(0, 0, 0), turn=0.0)
        lo = np.array([np.inf, np.inf, np.inf])
        hi = np.array([-np.inf, -np.inf, -np.inf])
        for o in bpy.data.objects:
            if o.type == 'MESH' and o in root.children_recursive:
                for v in o.data.vertices:
                    co = o.matrix_world @ v.co
                    lo = np.minimum(lo, [co.x, co.z, -co.y])
                    hi = np.maximum(hi, [co.x, co.z, -co.y])
        size = hi - lo
        want = np.array(item['size_m_w_h_d'], float)
        size_ok = bool(np.all(np.abs(size - want) <= 0.25 * want + 0.15))

        bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0, 0, 0))
        floor = bpy.context.object
        fm = bpy.data.materials.new('PropStudioFloor')
        fm.use_nodes = True
        bsdf = next(n for n in fm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        bsdf.inputs['Base Color'].default_value = (0.78, 0.78, 0.79, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.9
        floor.data.materials.append(fm)

        sl.look('divisoria', 'dawn')
        horizon = bpy.data.objects.get('SABIT Look Horizon')
        if horizon:
            horizon.hide_render = True
            horizon.hide_viewport = True
        w = bpy.context.scene.world
        if w and w.use_nodes:
            bg = w.node_tree.nodes.get('Background')
            if bg:
                for lnk in list(bg.inputs['Color'].links):
                    w.node_tree.links.remove(lnk)
                bg.inputs['Color'].default_value = (0.82, 0.82, 0.83, 1.0)
                bg.inputs['Strength'].default_value = 1.0
        bpy.context.scene.view_settings.exposure = 0.0

        _setup_cycles_gpu(samples=32, width=720, height=620)
        sc = bpy.context.scene
        cam_data = bpy.data.cameras.new('PropCam')
        cam_data.lens = 42
        cam = bpy.data.objects.new('PropCam', cam_data)
        span = max(float(size[0]), float(size[1]), float(size[2]), 0.8)
        center = Vector((float((lo[0] + hi[0]) / 2), -float((lo[2] + hi[2]) / 2), float((lo[1] + hi[1]) / 2)))
        dist = span * 1.95 + 0.45
        cam.location = center + Vector((-dist * 0.76, -dist * 0.76, dist * 0.46))
        cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(cam)
        sc.camera = cam
        sc.render.image_settings.file_format = 'JPEG'
        sc.render.image_settings.quality = 92
        sc.render.filepath = os.path.join(scratch_dir, f'{pname}.jpg')
        bpy.ops.render.render(write_still=True)

        info = {
            'name': pname,
            'use': item['use'],
            'size': [round(float(x), 2) for x in size],
            'want': item['size_m_w_h_d'],
            'size_ok': size_ok,
            'triangles': int(root['triangles']),
            'max_triangles': int(item['max_triangles']),
        }
        stats.append(info)
        print(f"{pname:14s} | size={info['size']} want={info['want']} ok={size_ok} | tris={info['triangles']:4d}/{info['max_triangles']}", flush=True)
    json.dump(stats, open(os.path.join(scratch_dir, f"prop_stats{'_' + only if only else ''}.json"), 'w'), indent=1)


def compose_prop_sheet(scratch_dir):
    from PIL import Image, ImageDraw, ImageFont

    stats = json.load(open(os.path.join(scratch_dir, 'prop_stats.json')))
    sheet = Image.new('RGB', (3840, 2160), (226, 226, 227))
    draw = ImageDraw.Draw(sheet)

    def font(sz, bold=False):
        for p in ([r'C:\Windows\Fonts\arialbd.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'] if bold
                  else [r'C:\Windows\Fonts\arial.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default(sz)

    f_h1, f_sub, f_name, f_meta = font(84, True), font(32), font(28, True), font(21)
    draw.text((88, 48), 'DIVISORIA NIGHT MARKET: PROPS & VEHICLES', fill=(30, 32, 36), font=f_h1)
    draw.text((92, 148), 'Twelve props and vehicles. Sizes in metres: width x height x depth.', fill=(72, 74, 78), font=f_sub)

    cat_color = {'cover, solid': (62, 108, 152), 'breaks': (194, 118, 42), 'can explode': (184, 52, 46), 'hanging or plant': (68, 128, 66)}
    margin_x, top_y, gap_x, gap_y, cols = 88, 224, 28, 28, 4
    col_w = (3840 - 2 * margin_x - (cols - 1) * gap_x) // cols
    row_h = (2160 - top_y - 68 - 2 * gap_y) // 3

    for idx, st in enumerate(stats):
        r_idx, c_idx = idx // cols, idx % cols
        cx, cy = margin_x + c_idx * (col_w + gap_x), top_y + r_idx * (row_h + gap_y)
        draw.rounded_rectangle((cx, cy, cx + col_w, cy + row_h), radius=14, fill=(238, 238, 239), outline=(204, 204, 206), width=2)
        draw.rectangle((cx + 14, cy + 4, cx + col_w - 14, cy + 12), fill=cat_color.get(st['use'], (90, 95, 100)))
        im = Image.open(os.path.join(scratch_dir, f"{st['name']}.jpg")).convert('RGB')
        sheet.paste(im.resize((col_w - 24, row_h - 98), Image.Resampling.LANCZOS), (cx + 12, cy + 56))
        draw.text((cx + 20, cy + 20), st['name'], fill=(32, 34, 38), font=f_name)
        sw, sh, sd = st['size']
        draw.text((cx + 20, cy + row_h - 36), f"{sw:.2f} x {sh:.2f} x {sd:.2f} m  |  {st['triangles']} triangles", fill=(85, 88, 92), font=f_meta)

    out_path = os.path.join(os.path.dirname(_HERE), 'stages', 'divisoria', 'prop_sheet.jpg')
    sheet.save(out_path, quality=94, subsampling=0)
    print('Saved:', out_path, flush=True)


def _set_divisoria_lamps(placed_blocks, strength):
    for obj in list(bpy.data.objects):
        if obj.name.startswith('DIVISORIA_LAMP_'):
            bpy.data.objects.remove(obj, do_unlink=True)

    glow = bpy.data.materials.get(GLOW)
    if glow and glow.use_nodes:
        bsdf = next((n for n in glow.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf:
            bsdf.inputs['Emission Strength'].default_value = 1.0 * strength

    idx = 0
    for bdata, bx, by in placed_blocks:
        for pt in lights(bdata):
            ld = bpy.data.lights.new(f'DIVISORIA_LAMP_{idx}', 'POINT')
            ld.color = pt['color']
            ld.energy = 7.0 * pt['power'] * strength
            ld.shadow_soft_size = 0.25
            lo = bpy.data.objects.new(f'DIVISORIA_LAMP_{idx}', ld)
            lo.location = (bx + pt['x'], by - pt['z'], pt['y'])
            bpy.context.scene.collection.objects.link(lo)
            idx += 1


def render_look(scratch_dir, only=None):
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    _clear_scene()
    mods = ss.load('stages/divisoria/blockout/modules.json')
    brief = json.load(open(os.path.join(os.path.dirname(_HERE), 'stages', 'divisoria', 'brief.json')))
    looks = json.load(open(os.path.join(os.path.dirname(_HERE), 'stages', 'divisoria', 'looks.json')))

    layout = [
        ('landmark', 0.0, 0.0),
        ('straight-a', -16.0, 32.0),
        ('crossing-a', -16.0, -32.0),
        ('dense-b', 16.0, 32.0),
        ('dense-c', 16.0, -32.0),
    ]
    placed = []
    for bname, bx, by in layout:
        m_data = ss.module(mods, bname)
        root = block(m_data, name=bname, props=True, floor=True)
        root.location = (bx, by, 0.0)
        placed.append((m_data, bx, by))

    out_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'divisoria', 'renders')
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new('LookCam')
    cam = bpy.data.objects.new('LookCam', cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam

    cams = brief['cameras_for_landmark_blender_axes']
    for time_name in [only] if only else ('night', 'dawn'):
        sl.look('divisoria', time_name)
        horizon = bpy.data.objects.get('SABIT Look Horizon')
        if horizon:
            horizon.hide_render = True
            horizon.hide_viewport = True
        _set_divisoria_lamps(placed, looks['times'][time_name].get('lamps', 1.0))
        _setup_cycles_gpu(samples=32, width=1920, height=1080)
        sc.render.image_settings.file_format = 'JPEG'
        sc.render.image_settings.quality = 94

        for cam_name in ('wide', 'street', 'roof'):
            cfg = cams[cam_name]
            loc, tgt = Vector(cfg['at']), Vector(cfg['to'])
            if cam_name == 'roof':
                # Shift +4.0 m in Z above roof parapet if obstructed
                loc = Vector((cfg['at'][0], cfg['at'][1], cfg['at'][2] + 4.0))
            cam_data.lens = cfg['lens']
            cam.location = loc
            cam.rotation_euler = (tgt - loc).to_track_quat('-Z', 'Y').to_euler()
            sc.render.filepath = os.path.join(out_dir, f'{time_name}_{cam_name}.jpg')
            bpy.ops.render.render(write_still=True)

    sl.look('divisoria', 'dawn')
    horizon = bpy.data.objects.get('SABIT Look Horizon')
    if horizon:
        horizon.hide_render = True
        horizon.hide_viewport = True
    _set_divisoria_lamps(placed, 0.5)
    _setup_cycles_gpu(samples=32, width=960, height=640)
    closeups = [
        ('close_tarp.jpg', Vector((-17.5, 22.0, 3.6)), Vector((-24.5, 28.0, 3.2)), 42),
        ('close_floor.jpg', Vector((-15.0, 24.0, 1.3)), Vector((-19.0, 30.0, 0.2)), 40),
        ('close_wall.jpg', Vector((-14.0, 26.0, 6.2)), Vector((-24.5, 32.0, 6.5)), 40),
    ]
    for fname, loc, tgt, lens in closeups:
        cam_data.lens = lens
        cam.location = loc
        cam.rotation_euler = (tgt - loc).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(scratch_dir, fname)
        bpy.ops.render.render(write_still=True)


def compose_env_sheet(scratch_dir):
    from PIL import Image, ImageDraw, ImageFont

    stage_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'divisoria')
    brief = json.load(open(os.path.join(stage_dir, 'brief.json')))
    sheet = Image.new('RGB', (3840, 2160), (226, 226, 227))
    draw = ImageDraw.Draw(sheet)

    def font(sz, bold=False):
        for p in ([r'C:\Windows\Fonts\arialbd.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'] if bold
                  else [r'C:\Windows\Fonts\arial.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default(sz)

    f_h1, f_sub, f_sec, f_cap, f_pal = font(78, True), font(30), font(28, True), font(21), font(20, True)
    draw.text((84, 38), 'DIVISORIA NIGHT MARKET ENVIRONMENT', fill=(28, 30, 34), font=f_h1)
    draw.text((88, 126), 'Two times of day: Night (warm islands of stall bulbs) and Dawn (4 deg low sun, damp market floor).', fill=(70, 72, 76), font=f_sub)

    mx, gap, h_main = 84, 22, 610
    w3 = (3840 - 2 * mx - 2 * gap) // 3

    def paste_fit(path, x, y, w, h, label):
        im = Image.open(path).convert('RGB')
        iw, ih = im.size
        scale = max(w / iw, h / ih)
        nw, nh = round(iw * scale), round(ih * scale)
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        sheet.paste(im.crop(((nw - w) // 2, (nh - h) // 2, (nw + w) // 2, (nh + h) // 2)), (x, y))
        draw.text((x + 4, y + h + 6), label, fill=(58, 60, 64), font=f_cap)

    draw.text((mx, 178), 'Night   Bare hanging bulbs, glowing tarps, wet concrete floor', fill=(32, 34, 38), font=f_sec)
    for idx, (cn, lbl) in enumerate((('wide', 'Night — Wide'), ('street', 'Night — Street'), ('roof', 'Night — Roof'))):
        paste_fit(os.path.join(stage_dir, 'renders', f'night_{cn}.jpg'), mx + idx * (w3 + gap), 216, w3, h_main, lbl)

    draw.text((mx, 870), 'Dawn   Sun 4 deg E, warm mist, lamps at 0.5', fill=(32, 34, 38), font=f_sec)
    for idx, (cn, lbl) in enumerate((('wide', 'Dawn — Wide'), ('street', 'Dawn — Street'), ('roof', 'Dawn — Roof'))):
        paste_fit(os.path.join(stage_dir, 'renders', f'dawn_{cn}.jpg'), mx + idx * (w3 + gap), 908, w3, h_main, lbl)

    w5 = (3840 - 2 * mx - 4 * gap) // 5
    row3 = [
        (os.path.join(scratch_dir, 'close_tarp.jpg'), 'Sagging tarps & bare bulbs'),
        (os.path.join(scratch_dir, 'close_floor.jpg'), 'Wet concrete market floor'),
        (os.path.join(scratch_dir, 'close_wall.jpg'), 'Painted corrugated upper wall'),
        (os.path.join(stage_dir, 'sky', 'night_sky.jpg'), 'Night sky panorama'),
        (os.path.join(stage_dir, 'sky', 'dawn_sky.jpg'), 'Dawn sky panorama'),
    ]
    for idx, (path, lbl) in enumerate(row3):
        paste_fit(path, mx + idx * (w5 + gap), 1580, w5, 330, lbl)

    pal = list(brief['palette'].items())
    pw = (3840 - 2 * mx - (len(pal) - 1) * 14) // len(pal)
    for idx, (pname, hex_col) in enumerate(pal):
        x0 = mx + idx * (pw + 14)
        rgb = tuple(int(hex_col[k:k + 2], 16) for k in (1, 3, 5))
        draw.rounded_rectangle((x0, 1978, x0 + pw, 2054), radius=6, fill=rgb, outline=(160, 160, 162), width=1)
        draw.text((x0 + 4, 2062), f'{pname}  {hex_col}', fill=(42, 44, 48), font=f_pal)

    out_path = os.path.join(stage_dir, 'environment_sheet.jpg')
    sheet.save(out_path, quality=94, subsampling=0)
    print('Saved:', out_path, flush=True)


def _make_export_materials(root):
    orig_names = {}
    for o in [root] + list(root.children_recursive):
        if o.type != 'MESH' or o.name.startswith('COL_'):
            continue
        for mat in o.data.materials:
            if mat is not None and id(mat) not in orig_names:
                orig_names[id(mat)] = mat.name.split('.')[0]

    for mat in list(bpy.data.materials):
        if not mat.name.startswith('__SRC_'):
            mat.name = f'__SRC_{mat.name}'

    palette = {
        CORRUGATED: lin('#4f7488'),
        FLOOR: lin('#45474a'),
        TARP: lin('#2560a8'),
        SACK: lin('#a98a5c'),
        CONCRETE: lin('#8d8a82'),
        TIMBER: lin('#5a3b28'),
        METAL: lin('#6a6f73'),
        CLOTH: lin('#c8672a'),
        GLOW: lin('#ffcf7a'),
    }
    cache = {}
    for o in [root] + list(root.children_recursive):
        if o.type != 'MESH' or o.name.startswith('COL_'):
            continue
        for idx, mat in enumerate(o.data.materials):
            if mat is None:
                continue
            base = orig_names[id(mat)]
            if base not in cache:
                em = bpy.data.materials.new(base)
                em.name = base
                em.use_nodes = True
                t = em.node_tree
                b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
                tint = t.nodes.new('ShaderNodeVertexColor')
                tint.layer_name = 'Tint'
                if base in palette:
                    mx = t.nodes.new('ShaderNodeMix')
                    mx.data_type, mx.blend_type = 'RGBA', 'MULTIPLY'
                    mx.inputs[0].default_value = 1.0
                    c = palette[base]
                    mx.inputs[7].default_value = (float(c[0]), float(c[1]), float(c[2]), 1.0)
                    t.links.new(tint.outputs[0], mx.inputs[6])
                    t.links.new(mx.outputs[2], b.inputs['Base Color'])
                else:
                    t.links.new(tint.outputs[0], b.inputs['Base Color'])
                rough, metal = {
                    METAL: (0.42, 0.88), PAINT: (0.26, 0.12), DARK: (0.08, 0.08),
                    RUBBER: (0.82, 0.0), CLOTH: (0.55, 0.0), GLOW: (0.22, 0.0),
                    CORRUGATED: (0.55, 0.25), FLOOR: (0.36, 0.0), TARP: (0.45, 0.0),
                    SACK: (0.88, 0.0), CONCRETE: (0.82, 0.0), TIMBER: (0.65, 0.0),
                }.get(base, (0.75, 0.0))
                b.inputs['Roughness'].default_value = rough
                b.inputs['Metallic'].default_value = metal
                cache[base] = em
            o.data.materials[idx] = cache[base]


def _add_lod0_metadata(m_data, root):
    for idx, s in enumerate(m_data.get('solids', [])):
        surf = s.get('surface', 'concrete')
        v = si._CORNER * np.array([s['hx'], s['hy'], s['hz']], float)
        R = ss._turn(s.get('yaw', 0.0), s.get('rx', 0.0), s.get('rz', 0.0))
        w = v @ R.T + np.array([s['x'], s['y'], s['z']], float)
        vb = np.stack([w[:, 0], -w[:, 2], w[:, 1]], 1)
        cname = f'COL_{surf}_{idx}'
        me = bpy.data.meshes.new(cname)
        me.from_pydata(vb.tolist(), [], si._BOX)
        co = bpy.data.objects.new(cname, me)
        bpy.context.scene.collection.objects.link(co)
        co.parent = root

    def add_empty(ename, pt, yaw=0.0):
        eo = bpy.data.objects.new(ename, None)
        eo.location = ss.point(pt)
        if yaw:
            eo.rotation_euler = (0.0, 0.0, yaw)
        bpy.context.scene.collection.objects.link(eo)
        eo.parent = root

    for idx, p in enumerate(m_data.get('hooks', [])):
        add_empty(f'HOOK_{idx}', p)
    for idx, p in enumerate(m_data.get('perches', [])):
        add_empty(f'PERCH_{idx}', p)
    for idx, p in enumerate(m_data.get('covers', [])):
        add_empty(f'COVER_{idx}', p)
    sp_idx = 0
    for team in m_data.get('spawns', []):
        for p in team:
            add_empty(f'SPAWN_{sp_idx}', p)
            sp_idx += 1
    for idx, p in enumerate(lights(m_data)):
        add_empty(f'LIGHT_{idx}', p)
    for idx, v in enumerate(m_data.get('vehicles', [])):
        add_empty(f"VEHICLE_{v['kind']}_{idx}", v, yaw=v.get('yaw', 0.0))


def _mesh_tris(root):
    return sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons)
               for o in [root] + list(root.children_recursive)
               if o.type == 'MESH' and not o.name.startswith('COL_'))


def _decimate_root(root, target_tris):
    for _pass in range(3):
        cur = _mesh_tris(root)
        if cur <= target_tris or cur == 0:
            return cur
        ratio = max(0.06, (target_tris / cur) * 0.94)
        for o in [root] + list(root.children_recursive):
            if o.type != 'MESH' or o.name.startswith('COL_') or len(o.data.polygons) < 24:
                continue
            bpy.context.view_layer.objects.active = o
            mod = o.modifiers.new('Decimate', 'DECIMATE')
            mod.decimate_type = 'COLLAPSE'
            mod.ratio = ratio
            mod.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=mod.name)
    return _mesh_tris(root)


def _export_selected_glb(root, path):
    bpy.ops.object.select_all(action='DESELECT')
    for o in [root] + list(root.children_recursive):
        o.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.gltf(
        filepath=path,
        use_selection=True,
        export_format='GLB',
        export_yup=True,
        export_image_format='NONE',
        export_materials='EXPORT',
        export_vertex_color='ACTIVE',
        export_animations=False,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
        export_draco_color_quantization=10,
    )


def export_glbs():
    stage_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'divisoria')
    glb_dir = os.path.join(stage_dir, 'glb')
    os.makedirs(glb_dir, exist_ok=True)
    mods = ss.load('stages/divisoria/blockout/modules.json')['modules']
    brief = json.load(open(os.path.join(stage_dir, 'brief.json')))
    limits = {m['name']: int(m['max_triangles']) for m in brief['modules']}

    total_bytes = 0
    for m_data in mods:
        bname = m_data['name']
        is_edge = m_data['role'] == 'edge'
        lim = limits[bname]

        _clear_scene()
        root0 = block(m_data, name=bname, props=False, floor=not is_edge, detail=True, lean=False)
        tris0 = int(root0['triangles'])
        _add_lod0_metadata(m_data, root0)
        _make_export_materials(root0)
        p0 = os.path.join(glb_dir, f'{bname}_lod0.glb')
        _export_selected_glb(root0, p0)
        total_bytes += os.path.getsize(p0)

        _clear_scene()
        root1 = block(m_data, name=bname, props=False, floor=not is_edge, detail=False, lean=True)
        tris1 = _decimate_root(root1, min(max(100, int(tris0 * 0.50)), int(lim * 0.56)))
        _make_export_materials(root1)
        p1 = os.path.join(glb_dir, f'{bname}_lod1.glb')
        _export_selected_glb(root1, p1)
        total_bytes += os.path.getsize(p1)

        _clear_scene()
        root2 = block(m_data, name=bname, props=False, floor=not is_edge, detail=False, lean=True)
        tris2 = _decimate_root(root2, min(max(120, int(tris0 * 0.16)), int(lim * 0.22)))
        _make_export_materials(root2)
        p2 = os.path.join(glb_dir, f'{bname}_lod2.glb')
        _export_selected_glb(root2, p2)
        total_bytes += os.path.getsize(p2)
        print(f"{bname:12s} | lod0={tris0:5d} lod1={tris1:5d} lod2={tris2:5d}", flush=True)

    for item in brief['props'] + brief['vehicles']:
        pname = item['name']
        _clear_scene()
        rootp = prop(pname, location=(0, 0, 0), turn=0.0)
        _make_export_materials(rootp)
        pp = os.path.join(glb_dir, f'prop_{pname}.glb')
        _export_selected_glb(rootp, pp)
        total_bytes += os.path.getsize(pp)
        print(f"prop_{pname:14s} | tris={int(rootp['triangles']):4d}", flush=True)

    print(f"TOTAL GLB SIZE: {total_bytes / 1e6:.2f} MB", flush=True)


def save_divisoria_blend():
    _clear_scene()
    stage_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'divisoria')
    mods = ss.load('stages/divisoria/blockout/modules.json')['modules']
    brief = json.load(open(os.path.join(stage_dir, 'brief.json')))
    col_blocks = bpy.data.collections.new('Blocks')
    col_props = bpy.data.collections.new('Props')
    bpy.context.scene.collection.children.link(col_blocks)
    bpy.context.scene.collection.children.link(col_props)

    def move_to_col(obj, col):
        for o in [obj] + list(obj.children_recursive):
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)

    for idx, m_data in enumerate(mods):
        bname = m_data['name']
        root = block(m_data, name=bname, props=True, floor=m_data['role'] != 'edge')
        if bname == 'landmark':
            root.location = (0.0, 0.0, 0.0)
        else:
            k = idx - 1
            root.location = ((k % 4) * 48.0 - 48.0, 48.0 + (k // 4) * 48.0, 0.0)
        move_to_col(root, col_blocks)

    for idx, item in enumerate(brief['props'] + brief['vehicles']):
        rp = prop(item['name'], location=((idx - 5) * 6.5, -34.0, 0.0), turn=0.0)
        move_to_col(rp, col_props)

    out_blend = os.path.join(stage_dir, 'divisoria.blend')
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
    print(f"Saved: {out_blend} ({os.path.getsize(out_blend) / 1e6:.2f} MB)", flush=True)


def verify_glbs(scratch_dir):
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    glb_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'divisoria', 'glb')

    def import_glb_root(fname, loc=(0, 0, 0)):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(glb_dir, fname))
        added = [o for o in bpy.data.objects if o not in before]
        for o in added:
            if o.name.startswith('COL_'):
                o.hide_render = True
                o.hide_viewport = True
        for r in [o for o in added if o.parent is None]:
            r.location = loc

    _clear_scene()
    import_glb_root('landmark_lod0.glb', (0.0, 0.0, 0.0))
    import_glb_root('prop_stall_table.glb', (-16.0, -12.0, 0.0))
    import_glb_root('prop_jeepney.glb', (-12.0, -18.0, 0.0))
    sl.look('divisoria', 'dawn')
    horizon = bpy.data.objects.get('SABIT Look Horizon')
    if horizon:
        horizon.hide_render = True
        horizon.hide_viewport = True
    bpy.context.scene.view_settings.exposure = 1.0
    _setup_cycles_gpu(samples=32, width=1600, height=900)
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new('VerifyCam')
    cam_data.lens = 28
    cam = bpy.data.objects.new('VerifyCam', cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = Vector((-30.0, -34.0, 14.0))
    cam.rotation_euler = (Vector((-6.0, -4.0, 3.5)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 94
    sc.render.filepath = os.path.join(scratch_dir, 'glb_three.jpg')
    bpy.ops.render.render(write_still=True)

    _clear_scene()
    import_glb_root('straight-a_lod0.glb', (0.0, 0.0, 0.0))
    import_glb_root('crossing-a_lod0.glb', (0.0, -32.0, 0.0))
    sl.look('divisoria', 'dawn')
    horizon = bpy.data.objects.get('SABIT Look Horizon')
    if horizon:
        horizon.hide_render = True
        horizon.hide_viewport = True
    bpy.context.scene.view_settings.exposure = 1.0
    _setup_cycles_gpu(samples=32, width=1600, height=900)
    cam_data = bpy.data.cameras.new('JointCam')
    cam_data.lens = 32
    cam = bpy.data.objects.new('JointCam', cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = Vector((-3.5, -24.0, 1.65))
    cam.rotation_euler = (Vector((1.5, -13.0, 1.2)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(scratch_dir, 'joint_check.jpg')
    bpy.ops.render.render(write_still=True)


# for stage_sheets.py: python stage_sheets.py divisoria look DIR night:roof
SHEET = dict(
    layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('dense-c', 16, -32)],
    views=dict(roof=((-26, -31, 10.5), (4, -13, 4.5), 26)), close_time='', close=[])


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--' in args:
        args = args[args.index('--') + 1:]
    if args and args[0] == '--module-sheet':
        render_module_sheet(*args[1:3])
    elif args and args[0] == '--compose-module-sheet':
        compose_module_sheet(args[1])
    elif args and args[0] == '--prop-sheet':
        render_prop_sheet(*args[1:3])
    elif args and args[0] == '--compose-prop-sheet':
        compose_prop_sheet(args[1])
    elif args and args[0] == '--render-look':
        render_look(*args[1:3])
    elif args and args[0] == '--compose-env-sheet':
        compose_env_sheet(args[1])
    elif args and args[0] == '--export-glbs':
        export_glbs()
    elif args and args[0] == '--save-blend':
        save_divisoria_blend()
    elif args and args[0] == '--verify-glbs':
        verify_glbs(args[1])
