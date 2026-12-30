"""SABIT Binondo and Escolta: finished blocks and props, built on the game's own plan.

    import sabit_stage as ss, sabit_binondo as sb
    mods = ss.load("stages/binondo/blockout/modules.json")
    sb.block(ss.module(mods, "straight-a"))
    sb.prop("fruit_cart", (4, 0, 0), turn=0.4)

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
        'deco_plaster': 3.0,
        'painted_shutter': 2.0,
        'canal_mud': 2.0,
        'glazed_tile': 1.6,
        'rain_asphalt': 2.0,
        'dark_timber': 2.0,
        'viaduct_concrete': 2.0,
        'rusted_yero': 2.0,
    })
else:
    si = sk = ss = None

LIMIT = 25000

DECO = 'deco_plaster'
SHUTTER = 'painted_shutter'
MUD = 'canal_mud'
GLAZED = 'glazed_tile'
ASPHALT = 'rain_asphalt'
TIMBER = 'dark_timber'
CONCRETE = 'viaduct_concrete'
METAL = 'metal'
PAINT = 'paint'
DARK = 'dark'
RUBBER = 'rubber'
CLOTH = 'cloth'
GLOW = 'glow'
GLOW_RED = 'glow_red'
WATER = 'water'
COBBLE = ASPHALT                      # what build_kit.py treats as the street
WALL_SETS = (DECO, CONCRETE)          # the walls that close an opening
HORIZON = 'city'
LEAN_FROM = 3                         # every level keeps its windows; the smallest pieces go first

TILE = {
    DECO: 3.0,
    SHUTTER: 2.0,
    MUD: 2.0,
    GLAZED: 1.6,
    ASPHALT: 2.0,
    TIMBER: 2.0,
    CONCRETE: 2.0,
}

IRON = (0.032, 0.035, 0.038)
STEEL_COL = (0.20, 0.24, 0.27)
I3 = np.eye(3)

SHOP_TINTS = ['#b9a58a', '#c9b89c', '#9e927e', '#b59d84', '#c2b39b', '#a89f8d']


def lin(h):
    return si.lin(h)


def _rnd(*k):
    return si._rnd(*k)


def _turn_y(a):
    return si._turn_y(a)


WOOD = 1 / lin('#6d4d33') if si else 1        # the wood texture has this colour itself: a tint is what comes on top of it


def binondo_material(name):
    """Creates or returns a Binondo PBR material named literally `name`."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name in TILE:
        weather = {MUD: 0.15, GLAZED: 0.10, SHUTTER: 0.12, DECO: 0.22, ASPHALT: 0.0}.get(name, 0.18)
        m = sk.pbr(name, relief='bump', weather=weather)
        m.name = name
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
    elif name == CLOTH:
        b.inputs['Roughness'].default_value = 0.85
        b.inputs['Metallic'].default_value = 0.0
    elif name == WATER:
        b.inputs['Roughness'].default_value = 0.06
        b.inputs['Metallic'].default_value = 0.0
        b.inputs['IOR'].default_value = 1.333
    elif name in (GLOW, GLOW_RED):
        b.inputs['Roughness'].default_value = 0.22
        b.inputs['Metallic'].default_value = 0.0
        t.links.new(tint.outputs[0], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = 0.35
    return m


class BinondoModel(si.Model if si else object):
    """si.Model subclass that assigns Binondo materials and merges cleanly per material."""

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
            me.materials.append(binondo_material(mat))
            o = bpy.data.objects.new(f'{name} {mat}', me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
        return root


# ------------------------------------------------------------------ shophouse & bridge builders
def _shophouse_body(m, i, lean=False, bname=''):
    """Art deco / Ongpin shophouse volume with recessed upper window bays, deco fins, AC boxes, and pipes."""
    w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    at = np.array([i['x'], i['y'], i['z']], float)
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    tint = lin(SHOP_TINTS[int(_rnd(i['x'], i['z'], 7) * 53) % len(SHOP_TINTS)]) / lin('#b9a58a')
    m.box(DECO, w, h, d, at, R, tint, bevel=0.02 if min(w, d) > 0.5 else 0.0)

    if lean or h < 5.0 or min(w, d) < 3.0:
        return

    floors = max(2, min(4, round(h / 3.4)))
    # Detail all exterior faces that are not flush against an outer 32 m block edge
    faces = [
        (0.0, d, w / 2.0, i['x'] + w / 2.0),
        (math.pi, d, w / 2.0, -(i['x'] - w / 2.0)),
        (math.pi / 2, w, d / 2.0, i['z'] + d / 2.0),
        (-math.pi / 2, w, d / 2.0, -(i['z'] - d / 2.0)),
    ]
    # Add rooftop parapet rim + metal water tank / AC penthouse
    for sx in (-w / 2.0 + 0.14, w / 2.0 - 0.14):
        m.box(DECO, 0.24, 0.36, d, at + R @ np.array([sx, h / 2.0 + 0.18, 0.0]), R, tint * 0.9, skip=('-y',))
    for sz in (-d / 2.0 + 0.14, d / 2.0 - 0.14):
        m.box(DECO, w, 0.36, 0.24, at + R @ np.array([0.0, h / 2.0 + 0.18, sz]), R, tint * 0.9, skip=('-y',))
    if w >= 5.0 and d >= 5.0 and _rnd(i['x'], i['z'], 19) > 0.35:
        m.box(DECO, min(2.4, w * 0.32), 1.05, min(2.2, d * 0.32), at + R @ np.array([w * 0.18, h / 2.0 + 0.52, -d * 0.16]), R, tint * 0.85, skip=('-y',))
        m.lathe(METAL, [(0.48, 0.0), (0.50, 0.95), (0.45, 1.05)], 10, at + R @ np.array([-w * 0.20, h / 2.0, d * 0.16]), R, STEEL_COL, caps=(True, True))

    for yaw_f, face_len, half_thick, edge_pos in faces:
        if face_len < 3.2 or abs(edge_pos) >= 15.85:
            continue
        R_face = R @ _turn_y(yaw_f + math.pi / 2 if yaw_f in (0.0, math.pi) else yaw_f - math.pi / 2)
        if yaw_f == 0.0:
            R_face = R @ _turn_y(math.pi / 2)
        elif yaw_f == math.pi:
            R_face = R @ _turn_y(-math.pi / 2)
        elif yaw_f == math.pi / 2:
            R_face = R
        else:
            R_face = R @ _turn_y(math.pi)

        def P(u, y, n_off):
            return at + R_face @ np.array([u, y - h / 2.0, half_thick + n_off], float)

        n_bays = max(1, round(face_len / 5.2))
        bay_w = face_len / n_bays
        for k in range(n_bays + 1):
            u = -face_len / 2.0 + k * bay_w
            m.box(DECO, 0.22, h, 0.12, P(u, h / 2.0, 0.04), R_face, tint * 0.92, skip=('-z',))

        for fl in range(1, floors):
            fy = 3.5 + (fl - 1) * 3.2
            if fy + 2.0 > h:
                continue
            m.box(DECO, face_len + 0.06, 0.15, 0.22, P(0.0, fy - 0.15, 0.07), R_face, tint * 0.88, skip=('-z',))
            for k in range(n_bays):
                uc = -face_len / 2.0 + (k + 0.5) * bay_w
                ww = bay_w * 0.60
                m.box(METAL, ww, 1.50, 0.04, P(uc, fy + 1.05, 0.015), R_face, (0.04, 0.045, 0.055), skip=('-z',))
                mull_mat = METAL if bname == 'landmark' else TIMBER
                for mu in (-ww * 0.25, 0.0, ww * 0.25):
                    m.box(mull_mat, 0.06, 1.54, 0.06, P(uc + mu, fy + 1.05, 0.03), R_face, (0.8, 0.75, 0.7))
                if _rnd(i['x'], fy, k + yaw_f) > 0.45:
                    ac_u = uc + (bay_w * 0.25 if k % 2 == 0 else -bay_w * 0.25)
                    m.box(METAL, 0.60, 0.42, 0.32, P(ac_u, fy + 0.32, 0.16), R_face, (0.62, 0.64, 0.62), bevel=0.01)
                    m.box(METAL, 0.30, 0.30, 0.04, P(ac_u - 0.10, fy + 0.32, 0.325), R_face, (0.04, 0.04, 0.04))
        m.box(METAL, 0.09, h - 0.4, 0.09, P(-face_len / 2.0 + 0.22, h / 2.0, 0.06), R_face, STEEL_COL)


def _painted_shutter_item(m, i, lean=False):
    """Roll-down jade steel shutter bay with top hood housing and bottom lock rail."""
    w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    at = np.array([i['x'], i['y'], i['z']], float)
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    m.box(SHUTTER, w, h, d, at, R, (1.0, 1.0, 1.0), bevel=0.01 if min(w, d) > 0.25 else 0.0)
    if not lean and h > 1.8 and min(w, d) < 0.3:
        m.box(METAL, w + 0.08, 0.24, d + 0.16, at + R @ np.array([0, h / 2.0 + 0.05, 0]), R, STEEL_COL)


def _archway_landmark(m, i, lean=False):
    """Binondo painted Welcome Archway (paifang): red columns, two-tier glazed oxblood roofs, geometric panels."""
    w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    at = np.array([i['x'], i['y'], i['z']], float)
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    mat = i['material'].partition('#')[0]
    if mat == GLAZED:
        # Upturned Chinese-Filipino glazed barrel roof tier
        m.box(GLAZED, w + 0.25, h * 0.72, d + 0.35, at - np.array([0, h * 0.10, 0]), R, (1.0, 1.0, 1.0), bevel=0.03)
        m.box(GLAZED, w * 0.88, h * 0.45, d * 0.55, at + np.array([0, h * 0.24, 0]), R, (1.1, 0.95, 0.85), bevel=0.02)
        if not lean:
            m.box(GLOW, w * 0.92, 0.10, 0.18, at + R @ np.array([0, h * 0.48, 0]), R, lin('#c99a35'))
    else:
        # Painted red column or beam with geometric gold/jade panel bands. Paint, not tinted shutter: a game cannot tint above 1
        col = lin('#a32a22') if mat == 'lantern' else lin('#8f2820')
        m.box(PAINT, w, h, d, at, R, col, bevel=0.02)
        if not lean and w > 4.0 and h > 0.6:
            m.box(GLOW, w * 0.72, h * 0.42, d + 0.06, at, R, lin('#c99a35'))


def _steel_bridge_item(m, i, lean=False):
    """Riveted steel arch bridge rib, hanger, or cross-bracing."""
    w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    at = np.array([i['x'], i['y'], i['z']], float)
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    m.box(METAL, w, h, d, at, R, STEEL_COL, bevel=0.012 if min(w, h, d) > 0.08 else 0.0)


SHOPS = ['NOODLES', 'HERBS', 'PEARLS', 'BAKERY', 'TAILOR', 'PRINTS', 'CLOCKS', 'JADE', 'INCENSE', 'TEAS', 'HOTEL', 'SILKS', 'DUMPLING', 'TOOLS', 'RICE', 'LANTERNS']
_letters = {}


def _letter(ch):
    """One flat capital, 1 high and centred: (points, triangles)."""
    if ch not in _letters:
        c = bpy.data.curves.new('letter', 'FONT')
        c.body, c.align_x, c.align_y, c.resolution_u, c.size, c.offset = ch, 'CENTER', 'CENTER', 1, 1.0, 0.03
        o = bpy.data.objects.new('letter', c)
        bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        me.calc_loop_triangles()
        v = np.array([p.co[:] for p in me.vertices])
        lo, hi = v.min(0), v.max(0)
        v = (v - (lo + hi) / 2) / (hi[1] - lo[1])
        _letters[ch] = (v[:, :2], [tuple(q.vertices) for q in me.loop_triangles])
        bpy.data.objects.remove(o)
        bpy.data.curves.remove(c)
    return _letters[ch]


def _lit_sign(m, i, at, R, w, h, d):
    """A lit shop sign with its trade spelled out on both faces, downwards when it is tall. Every third one is red."""
    k = int(_rnd(round(i['x'], 1), round(i['z'], 1), 3) * 997)
    red = k % 3 == 0
    m.box(METAL, w + 0.08, h + 0.08, d + 0.04, at, R, IRON)
    m.box(GLOW_RED if red else GLOW, w * 0.88, h * 0.94, d + 0.06, at, R, lin('#a8231c') if red else lin('#d9a73e'))
    word, mat, tint = SHOPS[k % len(SHOPS)], GLOW if red else PAINT, lin('#e8c27a') if red else lin('#5a0f0c')
    along = w >= d                                        # which way the wide face looks
    wide, tall = (w if along else d) * 0.88, h * 0.94
    down = tall > wide
    step = min(0.62 if down else 0.9, (tall if down else wide) * 0.94 / len(word))
    size = min(step * (0.80 if down else 1.15), (wide if down else tall) * 0.66)
    for face in (0, math.pi) if along else (math.pi / 2, -math.pi / 2):
        F = R @ _turn_y(face)
        out = (d if along else w) / 2 + 0.045
        for n, ch in enumerate(word):
            v, f = _letter(ch)
            o = ((len(word) - 1) / 2 - n) * step
            p = np.array([[x * size + (0 if down else -o), y * size + (o if down else 0), out] for x, y in v])
            m.add(mat, p, f, np.array(at, float), F, tint)


def _block_extras(m, data, lean=False):
    """Signature extras: canal steps on plaza, pipe hangers on high, lantern/wire hooks."""
    bname = data.get('name', '')
    if bname == 'landmark' and not lean:
        # Riveted cross-bracing tie bars across the twin steel arch ribs (x = -22 and -10, y ~ 6..7.5)
        for sz in (-3.2, 0.0, 3.2):
            m.box(METAL, 12.2, 0.22, 0.22, (-16.0, 7.1 - abs(sz) * 0.22, sz), I3, STEEL_COL)
    elif bname == 'plaza' and not lean:
        # Stepped concrete descent along the east sidewalk
        for step_i in range(4):
            m.box(ASPHALT, 0.45, 0.14, 5.2, (2.2 + step_i * 0.42, 0.07 + step_i * 0.02, 0.0), I3, lin('#b5ab98'))


def _item(m, i, bname, bounds, lean=False):
    mat = i['material'].partition('#')[0]
    shape = i['shape']
    w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    if min(w, h, d) < 1e-4:
        return
    at = (i['x'], i['y'], i['z'])
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    c = lin(i['color'])

    if shape == 'cylinder':
        top = abs(i.get('top', w))
        bmat = METAL if mat == 'steel' else (PAINT if mat == 'lantern' else DECO)
        c = lin('#a32a22') if mat == 'lantern' else c
        m.lathe(bmat, [(w / 2, -h / 2), (top / 2, h / 2)], 10 if lean else 14, at, R, c, caps=(True, True))
        return

    if mat == 'asphalt':
        # The roadway as a 2 m grid, so wear can vary across it; sides stay, for the kerb of the canal
        m.box(ASPHALT, w, h, d, at, R, (0.95, 0.95, 0.96), skip=('-y', '+y'))
        nx, nz = max(1, round(w / 2)), max(1, round(d / 2))
        v = [(i['x'] - w / 2 + w * a / nx, i['y'] + h / 2, i['z'] - d / 2 + d * c2 / nz) for c2 in range(nz + 1) for a in range(nx + 1)]
        m.add(ASPHALT, v, [(j * (nx + 1) + a, (j + 1) * (nx + 1) + a, (j + 1) * (nx + 1) + a + 1, j * (nx + 1) + a + 1) for j in range(nz) for a in range(nx)], tint=(0.95, 0.95, 0.96))
        return
    if mat == 'paver':
        # Raised concrete/paver sidewalk (reuses rain_asphalt with concrete tint cleanly within 8-mat limit)
        m.box(ASPHALT, w, h, d, at, R, lin('#aba496'), bevel=0.015, skip=('-y',))
        return
    if mat == 'canal_mud':
        m.box(MUD, w, h, d, at, R, (1.0, 1.0, 1.0), skip=('-y',))
        return
    if mat == 'canal_water':
        # Water surface at top of water box (y = i['y'] + h/2 = -1.5 m)
        m.box(WATER, w, 0.04, d, (i['x'], i['y'] + h / 2.0, i['z']), R, lin('#3b4a3c'), skip=('-y',))
        return
    if mat == 'steel':
        _steel_bridge_item(m, i, lean)
        return
    if mat == 'glazed_tile' or (bname == 'landmark' and mat == 'lantern' and h > 0.5):
        _archway_landmark(m, i, lean)
        return
    if mat == 'painted_shutter':
        _painted_shutter_item(m, i, lean)
        return
    if mat == 'deco_plaster':
        _shophouse_body(m, i, lean, bname)
        return
    if mat == 'sign':
        _lit_sign(m, i, at, R, w, h, d)
        return
    if mat == 'lantern':
        m.box(GLOW_RED, w, h, d, at, R, lin('#d8352a'), bevel=0.02)
        return
    if mat == 'timber':
        m.box(TIMBER, w, h, d, at, R, (1.0, 1.0, 1.0), bevel=0.01)
        return

    m.box(DECO, w, h, d, at, R, c)


# ------------------------------------------------------------------ props & vehicles (13)
def p_fruit_cart(m):
    """2.0 x 1.5 x 1.2 m wooden street vendor fruit cart with awning and fruit crates."""
    wood = lin('#6d4429') * WOOD
    canvas = lin('#b8392b')
    # Cart bed, pulling handles & spoked wheels (total width ~2.0 m)
    m.box(TIMBER, 1.36, 0.08, 1.06, (-0.18, 0.48, 0), tint=wood, bevel=0.01)
    for s in (-1, 1):
        m.box(TIMBER, 1.34, 0.24, 0.05, (-0.18, 0.62, s * 0.50), tint=wood)
        m.box(TIMBER, 0.88, 0.06, 0.06, (0.58, 0.48, s * 0.34), tint=wood)
        si.spoked(m, 0.42, (-0.18, 0.42, s * 0.56), _turn_y(math.pi / 2), wood * 0.95, n=10, width=0.055)
        for sx in (-0.82, 0.46):
            m.box(METAL, 0.035, 0.92, 0.035, (sx, 0.94, s * 0.48), tint=IRON)
    m.box(TIMBER, 0.05, 0.24, 0.96, (-0.84, 0.62, 0), tint=wood)
    m.box(METAL, 0.05, 0.05, 1.18, (-0.18, 0.42, 0), tint=IRON)
    # Slanted awning roof reaching y = 1.50
    m.box(CLOTH, 1.48, 0.05, 1.18, (-0.18, 1.44, 0), _turn_y(0.0) @ np.array([[1, 0, 0], [0, 0.985, -0.17], [0, 0.17, 0.985]]), canvas, bevel=0.01)
    # Tropical fruit crates on bed
    for dx, dz, col in ((-0.50, -0.22, '#d88924'), (-0.02, -0.22, '#5a8f34'), (-0.50, 0.22, '#c84a28'), (-0.02, 0.22, '#d8a62a')):
        m.box(TIMBER, 0.42, 0.16, 0.38, (dx, 0.60, dz), tint=wood * 1.1)
        m.box(PAINT, 0.36, 0.12, 0.32, (dx, 0.72, dz), tint=lin(col), bevel=0.02)


def p_concrete_block(m):
    """2.4 x 1.1 x 0.7 m Jersey-profile precast concrete road barrier."""
    grey = lin('#949088')
    # Tapered Jersey profile extruded along X (-1.2 .. +1.2)
    prof = [(-0.35, 0.0), (0.35, 0.0), (0.35, 0.18), (0.16, 0.42), (0.12, 1.08), (-0.12, 1.08), (-0.16, 0.42), (-0.35, 0.18)]
    npf = len(prof)
    v = [(x, y, z) for x in (-1.20, 1.20) for z, y in prof]
    f = [tuple(range(npf))[::-1], tuple(range(npf, 2 * npf))] + [(j, (j + 1) % npf, npf + (j + 1) % npf, npf + j) for j in range(npf)]
    m.add(CONCRETE, v, f, tint=grey, smooth=False)
    for sx in (-0.85, 0.0, 0.85):
        m.box(PAINT, 0.28, 0.16, 0.26, (sx, 0.92, 0.0), tint=lin('#c99a35'))


def p_crate_stack(m):
    """1.4 x 1.5 x 1.2 m stacked timber cargo crates on a shipping pallet."""
    wood = lin('#7a5132') * WOOD
    m.box(TIMBER, 1.38, 0.10, 1.18, (0, 0.05, 0), tint=wood * 0.8)
    crates = [
        (-0.30, 0.44, -0.22, 0.74, 0.68, 0.68, 0.03),
        (0.36, 0.40, 0.20, 0.64, 0.60, 0.64, -0.05),
        (-0.24, 1.08, -0.10, 0.68, 0.60, 0.62, 0.08),
        (0.32, 0.98, 0.14, 0.56, 0.56, 0.56, -0.04),
    ]
    for cx, cy, cz, cw, ch, cd, yaw in crates:
        m.box(TIMBER, cw, ch, cd, (cx, cy, cz), _turn_y(yaw), wood * (0.9 + 0.2 * _rnd(cx, cz)), bevel=0.012)
        m.box(METAL, cw + 0.02, 0.04, cd + 0.02, (cx, cy, cz), _turn_y(yaw), IRON)


def p_steel_drums(m):
    """1.4 x 1.0 x 1.0 m cluster of 3 ribbed 200L steel drums."""
    specs = [(-0.34, 0.0, -0.20, '#245878'), (0.34, 0.0, -0.18, '#8f2c22'), (0.0, 0.0, 0.34, '#5a6264')]
    for dx, dy, dz, hue in specs:
        rings = [(0.28, 0.0), (0.29, 0.04), (0.28, 0.30), (0.295, 0.32), (0.28, 0.34), (0.28, 0.60), (0.295, 0.62), (0.28, 0.64), (0.28, 0.92), (0.29, 0.96), (0.26, 0.96)]
        m.lathe(PAINT, rings, 14, (dx, dy, dz), I3, lin(hue), caps=(True, True))


def p_jar_shelf(m):
    """1.6 x 1.7 x 0.5 m timber apothecary shelf stocked with glass & ceramic jars."""
    wood = lin('#5a3521') * WOOD
    for sx in (-0.76, 0.76):
        m.box(TIMBER, 0.06, 1.70, 0.48, (sx, 0.85, 0), tint=wood)
    m.box(TIMBER, 1.56, 1.66, 0.04, (0, 0.85, -0.22), tint=wood * 0.8)
    for sy in (0.14, 0.62, 1.12, 1.62):
        m.box(TIMBER, 1.56, 0.05, 0.46, (0, sy, 0), tint=wood)
        if sy < 1.5:
            for k in range(5):
                jx = -0.56 + k * 0.28
                hue = ('#a3352b', '#2f6d5f', '#c99a35', '#d2c3a6', '#7b3d28')[(k + int(sy * 3)) % 5]
                m.lathe(PAINT, [(0.08, 0), (0.10, 0.14), (0.07, 0.26), (0.08, 0.30)], 10, (jx, sy + 0.025, 0.04), I3, lin(hue), caps=(True, True))


def p_mirror_stand(m):
    """1.0 x 1.8 x 0.3 m framed street-side glass mirror on steel stand."""
    m.box(METAL, 0.98, 0.06, 0.30, (0, 0.03, 0), tint=IRON)
    for sx in (-0.46, 0.46):
        m.box(METAL, 0.05, 1.76, 0.06, (sx, 0.90, 0), tint=IRON)
    m.box(TIMBER, 0.94, 1.54, 0.07, (0, 1.02, 0), tint=lin('#5a3521') * WOOD, bevel=0.01)
    m.box(DARK, 0.82, 1.40, 0.09, (0, 1.02, 0), tint=(0.68, 0.72, 0.74))


def p_fish_tub(m):
    """1.0 x 0.6 x 1.0 m wide galvanized/plastic market fish tub with rim & handles."""
    m.lathe(PAINT, [(0.36, 0.0), (0.48, 0.52), (0.50, 0.56), (0.46, 0.58), (0.44, 0.46), (0.05, 0.46)], 14, tint=lin('#2c637d'), caps=(True, True))
    for s in (-1, 1):
        m.box(METAL, 0.08, 0.06, 0.18, (s * 0.49, 0.50, 0), tint=IRON)


def p_plastic_stools(m):
    """0.9 x 1.0 x 0.9 m stack of moulded plastic monoblock street stools."""
    for idx, (dx, dz, hue) in enumerate(((0.0, 0.0, '#b83228'), (0.0, 0.0, '#245878'), (0.0, 0.0, '#b83228'), (0.44, 0.34, '#c99a35'))):
        y = 0.0 if idx == 3 else idx * 0.18
        m.push(dx, y, dz, idx * 0.25)
        for sx in (-0.15, 0.15):
            for sz in (-0.15, 0.15):
                m.box(PAINT, 0.045, 0.44, 0.045, (sx, 0.22, sz), tint=lin(hue))
        m.box(PAINT, 0.38, 0.05, 0.38, (0, 0.45, 0), tint=lin(hue), bevel=0.015)
        m.pop()


def p_lantern_string(m):
    """6.0 x 0.5 x 0.4 m festive string of red & gold paper lanterns."""
    pts = [(-3.0 + 6.0 * f, 0.24 - 0.18 * 4 * f * (1 - f), 0.0) for f in np.linspace(0, 1, 11)]
    m.tube(METAL, pts, 0.01, 4, IRON)
    for k in range(7):
        f = 0.1 + k * 0.8 / 6.0
        lx = -3.0 + 6.0 * f
        ly = 0.24 - 0.18 * 4 * f * (1 - f) - 0.18
        col = '#d8352a' if k % 2 == 0 else '#d89a2c'
        m.lathe(GLOW_RED if k % 2 == 0 else GLOW, [(0.05, -0.15), (0.17, -0.06), (0.19, 0.0), (0.17, 0.06), (0.05, 0.15)], 10, (lx, ly, 0), I3, lin(col), caps=(True, True))


def p_wire_tangle(m):
    """8.0 x 0.8 x 0.5 m Manila overhead tangled bundle of drooping telecom cables."""
    for idx in range(5):
        sag = 0.25 + idx * 0.11
        z_off = (idx - 2) * 0.08
        pts = [(-4.0 + 8.0 * f, 0.72 - sag * 4 * f * (1 - f), z_off + 0.05 * math.sin(f * 8 + idx)) for f in np.linspace(0, 1, 12)]
        m.tube(RUBBER, pts, 0.012, 4, (0.02, 0.02, 0.022))
    m.box(METAL, 0.42, 0.22, 0.20, (-1.2, 0.62, 0.0), tint=IRON)


def p_delivery_truck(m):
    """2.1 x 2.9 x 5.6 m forward-cab Philippine box delivery truck (no brand logos)."""
    cab = lin('#245674')
    box_col = lin('#dcd6c8')
    bumper = (0.03, 0.032, 0.035)
    chrome = (0.72, 0.74, 0.76)
    for sx in (-1, 1):
        m.box(METAL, 0.10, 0.18, 5.20, (sx * 0.42, 0.62, -0.08), tint=IRON)
        for sz in (-1.52, 1.72):
            si.tyre(m, 0.42, 0.25, (sx * 0.86, 0.42, sz), I3)
    # Forward cab extruded side profile
    cab_p = [(0.82, 0.72), (0.82, 2.28), (1.02, 2.38), (1.92, 2.36), (2.36, 1.56), (2.68, 1.38), (2.74, 0.72)]
    nc = len(cab_p)
    v_c = [(x, y, z) for x in (-0.98, 0.98) for z, y in cab_p]
    f_c = [tuple(range(nc)), tuple(range(nc, 2 * nc))[::-1]] + [(j, nc + j, nc + (j + 1) % nc, (j + 1) % nc) for j in range(nc)]
    m.add(PAINT, v_c, f_c, tint=cab, smooth=False)
    m.add(DARK, [(-0.84, 2.26, 1.98), (0.84, 2.26, 1.98), (0.84, 1.62, 2.33), (-0.84, 1.62, 2.33)], [(3, 2, 1, 0)], tint=(0.03, 0.04, 0.05))
    for sx in (-1, 1):
        m.box(DARK, 0.04, 0.56, 0.76, (sx * 0.97, 1.92, 1.38), tint=(0.03, 0.04, 0.05))
        m.tube(METAL, [(sx * 0.98, 1.68, 2.02), (sx * 1.06, 1.74, 2.08)], 0.014, 4, IRON)
        m.box(RUBBER, 0.07, 0.22, 0.10, (sx * 1.05, 1.82, 2.08), tint=bumper)
        m.box(GLOW, 0.24, 0.14, 0.05, (sx * 0.70, 0.96, 2.74), tint=(1.0, 0.94, 0.80))
    m.box(RUBBER, 1.98, 0.18, 0.14, (0, 0.56, 2.76), tint=bumper, bevel=0.02)
    m.box(METAL, 1.04, 0.28, 0.05, (0, 1.02, 2.74), tint=chrome)
    # Corrugated insulated cargo box reaching y = 2.88, z = -2.76
    m.box(PAINT, 2.06, 1.98, 3.52, (0, 1.88, -1.00), tint=box_col, bevel=0.03)
    m.box(METAL, 2.08, 0.12, 3.54, (0, 0.92, -1.00), tint=STEEL_COL)
    m.box(RUBBER, 2.02, 0.18, 0.14, (0, 0.60, -2.78), tint=bumper)
    for sx in (-0.76, 0.76):
        m.box(GLOW_RED, 0.24, 0.12, 0.05, (sx, 0.76, -2.76), tint=lin('#c8221c'))


def p_canal_barge(m):
    """3.4 x 1.6 x 10.0 m steel/timber casco canal barge with cargo hold and wheelhouse."""
    hull = lin('#4c5456')
    rust = lin('#6d3b29')
    # Tapered flat-bottomed barge hull (total depth 10.0 m, width 3.4 m)
    m.box(METAL, 3.26, 0.86, 8.20, (0, 0.43, 0.0), tint=hull, bevel=0.04)
    for sz in (-1, 1):
        m.box(METAL, 2.90, 0.72, 1.10, (0, 0.52, sz * 4.45), tint=rust, bevel=0.06)
    # Cargo coaming + timber hatch covers
    m.box(METAL, 2.68, 0.42, 5.40, (0, 0.98, 0.55), tint=hull * 0.9)
    m.box(TIMBER, 2.52, 0.10, 5.10, (0, 1.20, 0.55), tint=lin('#6d4429') * WOOD, bevel=0.015)
    # Rear wheelhouse cabin reaching y = 1.60
    m.box(PAINT, 2.04, 0.74, 1.85, (0, 1.22, -2.85), tint=lin('#d9cfbb'), bevel=0.03)
    m.box(PAINT, 2.18, 0.08, 2.02, (0, 1.58, -2.85), tint=lin('#2f6d5f'), bevel=0.02)
    m.box(DARK, 1.76, 0.36, 1.88, (0, 1.30, -2.85), tint=(0.03, 0.04, 0.05))
    # Tyre fenders along both sides
    for sx in (-1.66, 1.66):
        for sz in (-2.8, 0.0, 2.8):
            m.box(RUBBER, 0.12, 0.34, 0.34, (sx, 0.56, sz), tint=(0.02, 0.02, 0.024), bevel=0.04)


def p_delivery_trike(m):
    """1.3 x 1.7 x 2.6 m Philippine three-wheeled cargo delivery trike (kuliglig)."""
    blue = lin('#1f5675')
    wood = lin('#6d4429') * WOOD
    chrome = (0.72, 0.74, 0.76)
    # Front steerable wheel + twin rear wheels
    si.tyre(m, 0.28, 0.12, (0.0, 0.28, 0.98), I3)
    for sx in (-0.56, 0.56):
        si.tyre(m, 0.30, 0.13, (sx, 0.30, -0.78), I3)
    # Motorcycle front forks, handlebars, headlight & rider seat
    for sx in (-0.08, 0.08):
        m.tube(METAL, [(sx, 0.28, 0.98), (sx, 0.98, 0.72)], 0.022, 5, chrome)
    m.tube(METAL, [(-0.28, 1.06, 0.68), (0.0, 1.02, 0.72), (0.28, 1.06, 0.68)], 0.015, 5, chrome)
    m.box(GLOW, 0.14, 0.14, 0.10, (0.0, 0.90, 0.88), tint=(1.0, 0.92, 0.76))
    m.box(PAINT, 0.32, 0.36, 0.92, (0.0, 0.62, 0.32), tint=lin('#8f201a'), bevel=0.03)
    m.box(CLOTH, 0.26, 0.12, 0.48, (0.0, 0.84, 0.12), tint=(0.04, 0.04, 0.045), bevel=0.02)
    # Rear cargo box + slatted side rails + canopy roof reaching y = 1.68, z = -1.28
    m.box(METAL, 1.24, 0.48, 1.38, (0.0, 0.66, -0.58), tint=blue, bevel=0.02)
    m.box(TIMBER, 1.20, 0.06, 1.34, (0.0, 0.44, -0.58), tint=wood)
    for sx in (-0.58, 0.58):
        for sz in (-1.20, 0.04):
            m.box(METAL, 0.04, 0.74, 0.04, (sx, 1.26, sz), tint=IRON)
    m.box(PAINT, 1.28, 0.06, 1.44, (0.0, 1.65, -0.58), tint=lin('#dcd6c8'), bevel=0.015)


PROPS = {
    'fruit_cart': ('solid', p_fruit_cart),
    'concrete_block': ('solid', p_concrete_block),
    'crate_stack': ('solid', p_crate_stack),
    'steel_drums': ('solid', p_steel_drums),
    'jar_shelf': ('breaks', p_jar_shelf),
    'mirror_stand': ('breaks', p_mirror_stand),
    'fish_tub': ('breaks', p_fish_tub),
    'plastic_stools': ('breaks', p_plastic_stools),
    'lantern_string': ('hangs', p_lantern_string),
    'wire_tangle': ('hangs', p_wire_tangle),
    'delivery_truck': ('explodes', p_delivery_truck),
    'canal_barge': ('explodes', p_canal_barge),
    'delivery_trike': ('explodes', p_delivery_trike),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    m = BinondoModel()
    PROPS[name][1](m)
    o = m.objects(name)
    o.location, o.rotation_euler = location, (0, 0, turn)
    o['triangles'] = m.triangles()
    return o


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False):
    """Builds a finished Binondo block (or stage). Returns root object with root['triangles']."""
    name = name or data.get('name', 'Block')
    items = [i for i in data['items'] if far or not (i['material'].startswith('facade') or max(abs(i['x']), abs(i['z'])) > 92)]
    m = BinondoModel()
    for i in items:
        _item(m, i, name, None, lean)
    _block_extras(m, data, lean)

    if data.get('cells') and m.triangles() > (50000 if data.get('cells', 1) > 1 else LIMIT) and not lean:
        return block(data, name, props, floor, far, detail, True)

    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = BinondoModel()
        for p in data.get('props', []):
            if p['id'] in PROPS:
                q.push(p['x'], p['y'], p['z'], p['yaw'])
                PROPS[p['id']][1](q)
                q.pop()
        for v in data.get('vehicles', []):
            if v['kind'] in PROPS:
                q.push(v['x'], v['y'], v['z'], v['yaw'])
                PROPS[v['kind']][1](q)
                q.pop()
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


def _setup_cycles_gpu(samples=64, width=1920, height=1080):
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


def render_module_sheet(scratch_dir):
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    mods = ss.load('stages/binondo/blockout/modules.json')['modules']
    stats = []
    for m_data in mods:
        _clear_scene()
        bname = m_data['name']
        is_edge = m_data['role'] == 'edge'
        root = block(m_data, name=bname, props=not is_edge, floor=not is_edge)
        person = ss.person()
        person.location = (-16.0, 2.0, 0.0) if bname == 'landmark' else ((0.0, -5.8, 0.0) if is_edge else (-2.2, 0.0, 0.0))
        person.parent = root

        sl.look('binondo', 'blue_hour')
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
        _setup_cycles_gpu(samples=64, width=rw, height=rh)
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
    json.dump(stats, open(os.path.join(scratch_dir, 'stats.json'), 'w'), indent=1)


def compose_module_sheet(scratch_dir):
    from PIL import Image, ImageDraw, ImageFont

    stats = json.load(open(os.path.join(scratch_dir, 'stats.json')))
    by_name = {s['name']: s for s in stats}
    sheet = Image.new('RGB', (3840, 2160), (226, 226, 227))
    draw = ImageDraw.Draw(sheet)

    def font(sz, bold=False):
        for p in ([r'C:\Windows\Fonts\arialbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'] if bold else [r'C:\Windows\Fonts\arial.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    f_h1, f_sub, f_name, f_meta = font(84, True), font(32), font(22, True), font(21)
    draw.text((88, 48), 'BINONDO AND ESCOLTA: FINISHED BLOCKS', fill=(30, 32, 36), font=f_h1)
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

    out_path = os.path.join(os.path.dirname(_HERE), 'stages', 'binondo', 'module_sheet.jpg')
    sheet.save(out_path, quality=94, subsampling=0)
    print('Saved:', out_path, flush=True)


def render_prop_sheet(scratch_dir):
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    brief = json.load(open(os.path.join(os.path.dirname(_HERE), 'stages', 'binondo', 'brief.json')))
    items = brief['props'] + brief['vehicles']
    stats = []
    for item in items:
        _clear_scene()
        pname = item['name']
        root = prop(pname, location=(0, 0, 0), turn=0.0)
        lo = np.array([np.inf, np.inf, np.inf])
        hi = np.array([-np.inf, -np.inf, -np.inf])
        for o in bpy.data.objects:
            if o.type == 'MESH' and o.parent == root:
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

        sl.look('binondo', 'blue_hour')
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

        _setup_cycles_gpu(samples=64, width=720, height=620)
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
    json.dump(stats, open(os.path.join(scratch_dir, 'prop_stats.json'), 'w'), indent=1)


def compose_prop_sheet(scratch_dir):
    from PIL import Image, ImageDraw, ImageFont

    stats = json.load(open(os.path.join(scratch_dir, 'prop_stats.json')))
    sheet = Image.new('RGB', (3840, 2160), (226, 226, 227))
    draw = ImageDraw.Draw(sheet)

    def font(sz, bold=False):
        for p in ([r'C:\Windows\Fonts\arialbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'] if bold else [r'C:\Windows\Fonts\arial.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    f_h1, f_sub, f_name, f_meta = font(84, True), font(32), font(28, True), font(21)
    draw.text((88, 48), 'BINONDO AND ESCOLTA: PROPS & VEHICLES', fill=(30, 32, 36), font=f_h1)
    draw.text((92, 148), 'Thirteen props and vehicles. Sizes in metres: width x height x depth.', fill=(72, 74, 78), font=f_sub)

    cat_color = {'cover, solid': (62, 108, 152), 'breaks': (194, 118, 42), 'can explode': (184, 52, 46), 'hanging or plant': (68, 128, 66)}
    margin_x, top_y, gap_x, gap_y, cols = 88, 224, 28, 28, 5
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

    out_path = os.path.join(os.path.dirname(_HERE), 'stages', 'binondo', 'prop_sheet.jpg')
    sheet.save(out_path, quality=94, subsampling=0)
    print('Saved:', out_path, flush=True)


def _set_binondo_lamps(placed_blocks, time_name, looks):
    for obj in list(bpy.data.objects):
        if obj.name.startswith('BINONDO_LAMP_') or obj.name.startswith('SABIT Flood'):
            bpy.data.objects.remove(obj, do_unlink=True)

    glow = bpy.data.materials.get(GLOW)
    if glow and glow.use_nodes:
        bsdf = next((n for n in glow.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf:
            bsdf.inputs['Emission Strength'].default_value = 4.2 if time_name == 'rainy_night' else 2.2

    # Canal flood water at y = -1.5 m (spanning the 64x12 m canal on landmark)
    wcfg = looks['times'][time_name]['water']
    flood = sk.flood(size=64, z=-1.5, cuts=180, amplitude=wcfg['waves'], wavelength=wcfg['wavelength'], murk=wcfg['color'])
    flood.scale = (1.0, 12.0 / 64.0, 1.0)

    idx = 0
    colors = [(1.0, 0.25, 0.18), (0.18, 0.85, 0.62), (1.0, 0.72, 0.30)]
    for bdata, bx, by in placed_blocks:
        pts = list(bdata.get('lights', []))
        if not pts:
            # Place shopfront & street lights along the road axis
            pts = [{'x': -7.5, 'y': 5.2, 'z': -8.0}, {'x': 7.5, 'y': 5.2, 'z': 8.0}]
        for pt in pts:
            ld = bpy.data.lights.new(f'BINONDO_LAMP_{idx}', 'POINT')
            ld.color = colors[idx % 3]
            ld.energy = 680.0 if time_name == 'rainy_night' else 360.0
            ld.shadow_soft_size = 0.35
            lo = bpy.data.objects.new(f'BINONDO_LAMP_{idx}', ld)
            lo.location = (bx + pt['x'], by - pt['z'], max(pt.get('y', 4.5), 4.2))
            bpy.context.scene.collection.objects.link(lo)
            idx += 1

    # Archway & steel bridge uplights on landmark
    for lx, ly, lz, col in ((-16.0, 0.0, 5.5, (1.0, 0.30, 0.22)), (16.0, 11.0, 5.8, (1.0, 0.75, 0.30)), (0.0, 0.0, 4.5, (0.20, 0.85, 0.65))):
        ld = bpy.data.lights.new(f'BINONDO_LAMP_{idx}', 'POINT')
        ld.color = col
        ld.energy = 850.0 if time_name == 'rainy_night' else 420.0
        ld.shadow_soft_size = 0.45
        lo = bpy.data.objects.new(f'BINONDO_LAMP_{idx}', ld)
        lo.location = (lx, ly, lz)
        bpy.context.scene.collection.objects.link(lo)
        idx += 1


def render_look(scratch_dir):
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    _clear_scene()
    mods = ss.load('stages/binondo/blockout/modules.json')
    brief = json.load(open(os.path.join(os.path.dirname(_HERE), 'stages', 'binondo', 'brief.json')))
    looks = json.load(open(os.path.join(os.path.dirname(_HERE), 'stages', 'binondo', 'looks.json')))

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

    out_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'binondo', 'renders')
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new('LookCam')
    cam = bpy.data.objects.new('LookCam', cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam

    cams = brief['cameras_for_landmark_blender_axes']
    for time_name in ('blue_hour', 'rainy_night'):
        sl.look('binondo', time_name)
        horizon = bpy.data.objects.get('SABIT Look Horizon')
        if horizon:
            horizon.hide_render = True
            horizon.hide_viewport = True
        _set_binondo_lamps(placed, time_name, looks)
        _setup_cycles_gpu(samples=64, width=1920, height=1080)
        sc.render.image_settings.file_format = 'JPEG'
        sc.render.image_settings.quality = 94

        for cam_name in ('wide', 'street', 'roof'):
            cfg = cams[cam_name]
            loc, tgt = Vector(cfg['at']), Vector(cfg['to'])
            if cam_name == 'roof':
                # Original [-27, -13, 11] sits inside a 14.2 m corner shophouse; shift +4.0 m in Z above roof
                loc = Vector((cfg['at'][0], cfg['at'][1], cfg['at'][2] + 4.0))
            cam_data.lens = cfg['lens']
            cam.location = loc
            cam.rotation_euler = (tgt - loc).to_track_quat('-Z', 'Y').to_euler()
            sc.render.filepath = os.path.join(out_dir, f'{time_name}_{cam_name}.jpg')
            bpy.ops.render.render(write_still=True)

    # 3 material closeups under blue_hour
    sl.look('binondo', 'blue_hour')
    horizon = bpy.data.objects.get('SABIT Look Horizon')
    if horizon:
        horizon.hide_render = True
        horizon.hide_viewport = True
    _set_binondo_lamps(placed, 'blue_hour', looks)
    _setup_cycles_gpu(samples=64, width=960, height=640)
    closeups = [
        ('close_shophouse.jpg', Vector((-17.5, 22.0, 3.6)), Vector((-24.5, 28.0, 4.2)), 42),
        ('close_shutter.jpg', Vector((-16.5, 24.0, 1.5)), Vector((-23.8, 29.0, 1.6)), 40),
        ('close_canal.jpg', Vector((-4.0, -7.5, 1.2)), Vector((6.0, 0.0, -1.2)), 38),
    ]
    for fname, loc, tgt, lens in closeups:
        cam_data.lens = lens
        cam.location = loc
        cam.rotation_euler = (tgt - loc).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(scratch_dir, fname)
        bpy.ops.render.render(write_still=True)


def compose_env_sheet(scratch_dir):
    from PIL import Image, ImageDraw, ImageFont

    stage_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'binondo')
    brief = json.load(open(os.path.join(stage_dir, 'brief.json')))
    sheet = Image.new('RGB', (3840, 2160), (226, 226, 227))
    draw = ImageDraw.Draw(sheet)

    def font(sz, bold=False):
        for p in ([r'C:\Windows\Fonts\arialbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'] if bold else [r'C:\Windows\Fonts\arial.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    f_h1, f_sub, f_sec, f_cap, f_pal = font(78, True), font(30), font(28, True), font(21), font(20, True)
    draw.text((84, 38), 'BINONDO AND ESCOLTA ENVIRONMENT', fill=(28, 30, 34), font=f_h1)
    draw.text((88, 126), 'Two times of day: Blue hour (2 deg sun, damp asphalt) and Rainy night (wet asphalt with red & jade reflections).', fill=(70, 72, 76), font=f_sub)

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

    draw.text((mx, 178), 'Blue hour   Sun 2 deg WNW, damp street, canal flood water', fill=(32, 34, 38), font=f_sec)
    for idx, (cn, lbl) in enumerate((('wide', 'Blue hour — Wide'), ('street', 'Blue hour — Street'), ('roof', 'Blue hour — Roof'))):
        paste_fit(os.path.join(stage_dir, 'renders', f'blue_hour_{cn}.jpg'), mx + idx * (w3 + gap), 216, w3, h_main, lbl)

    draw.text((mx, 870), 'Rainy night   Wet asphalt reflections, glowing shop signs & lanterns', fill=(32, 34, 38), font=f_sec)
    for idx, (cn, lbl) in enumerate((('wide', 'Rainy night — Wide'), ('street', 'Rainy night — Street'), ('roof', 'Rainy night — Roof'))):
        paste_fit(os.path.join(stage_dir, 'renders', f'rainy_night_{cn}.jpg'), mx + idx * (w3 + gap), 908, w3, h_main, lbl)

    w5 = (3840 - 2 * mx - 4 * gap) // 5
    row3 = [
        (os.path.join(scratch_dir, 'close_shophouse.jpg'), 'Deco plaster & AC units'),
        (os.path.join(scratch_dir, 'close_shutter.jpg'), 'Jade steel shutter & asphalt'),
        (os.path.join(scratch_dir, 'close_canal.jpg'), 'Canal mud & tidal water'),
        (os.path.join(stage_dir, 'sky', 'blue_hour_sky.jpg'), 'Blue hour sky panorama'),
        (os.path.join(stage_dir, 'sky', 'rainy_night_sky.jpg'), 'Rainy night sky panorama'),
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
        DECO: lin('#b9a58a'),
        SHUTTER: lin('#2f6d5f'),
        MUD: lin('#5b5140'),
        GLAZED: lin('#a3352b'),
        ASPHALT: lin('#4a4b4e'),
        TIMBER: lin('#5a3b28'),
        CONCRETE: lin('#9e978b'),
        METAL: lin('#5a6a72'),
        GLOW: lin('#c99a35'),
        GLOW_RED: lin('#d8352a'),
        WATER: lin('#3b4a3c'),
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
                    RUBBER: (0.82, 0.0), CLOTH: (0.85, 0.0), GLOW: (0.22, 0.0), GLOW_RED: (0.22, 0.0),
                    WATER: (0.06, 0.0), DECO: (0.84, 0.0), SHUTTER: (0.55, 0.2),
                    MUD: (0.52, 0.0), GLAZED: (0.28, 0.0), ASPHALT: (0.68, 0.0),
                    TIMBER: (0.65, 0.0), CONCRETE: (0.82, 0.0),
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
    for idx, p in enumerate(m_data.get('lights', [])):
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
    stage_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'binondo')
    glb_dir = os.path.join(stage_dir, 'glb')
    os.makedirs(glb_dir, exist_ok=True)
    mods = ss.load('stages/binondo/blockout/modules.json')['modules']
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


def save_binondo_blend():
    _clear_scene()
    stage_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'binondo')
    mods = ss.load('stages/binondo/blockout/modules.json')['modules']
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
        rp = prop(item['name'], location=((idx - 6) * 6.5, -34.0, 0.0), turn=0.0)
        move_to_col(rp, col_props)

    out_blend = os.path.join(stage_dir, 'binondo.blend')
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
    print(f"Saved: {out_blend} ({os.path.getsize(out_blend) / 1e6:.2f} MB)", flush=True)


def verify_glbs(scratch_dir):
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    glb_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'binondo', 'glb')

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
    import_glb_root('prop_delivery_trike.glb', (-16.0, -12.0, 0.0))
    import_glb_root('prop_delivery_truck.glb', (-12.0, -18.0, 0.0))
    sl.look('binondo', 'blue_hour')
    horizon = bpy.data.objects.get('SABIT Look Horizon')
    if horizon:
        horizon.hide_render = True
        horizon.hide_viewport = True
    bpy.context.scene.view_settings.exposure = 1.6
    _setup_cycles_gpu(samples=64, width=1600, height=900)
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
    sl.look('binondo', 'blue_hour')
    horizon = bpy.data.objects.get('SABIT Look Horizon')
    if horizon:
        horizon.hide_render = True
        horizon.hide_viewport = True
    bpy.context.scene.view_settings.exposure = 1.6
    _setup_cycles_gpu(samples=64, width=1600, height=900)
    cam_data = bpy.data.cameras.new('JointCam')
    cam_data.lens = 32
    cam = bpy.data.objects.new('JointCam', cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = Vector((-3.5, -24.0, 1.65))
    cam.rotation_euler = (Vector((1.5, -13.0, 1.2)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(scratch_dir, 'joint_check.jpg')
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--' in args:
        args = args[args.index('--') + 1:]
    if args and args[0] == '--module-sheet':
        render_module_sheet(args[1])
    elif args and args[0] == '--compose-module-sheet':
        compose_module_sheet(args[1])
    elif args and args[0] == '--prop-sheet':
        render_prop_sheet(args[1])
    elif args and args[0] == '--compose-prop-sheet':
        compose_prop_sheet(args[1])
    elif args and args[0] == '--render-look':
        render_look(args[1])
    elif args and args[0] == '--compose-env-sheet':
        compose_env_sheet(args[1])
    elif args and args[0] == '--export-glbs':
        export_glbs()
    elif args and args[0] == '--save-blend':
        save_binondo_blend()
    elif args and args[0] == '--verify-glbs':
        verify_glbs(args[1])
