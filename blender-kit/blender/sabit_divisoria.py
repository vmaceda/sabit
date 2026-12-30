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
    TIMBER: 2.0,
}

IRON = (0.032, 0.035, 0.038)
STEEL_COL = (0.28, 0.30, 0.33)
I3 = np.eye(3)

WALL_TINTS = ['#8d8a82', '#9b968c', '#7f7d76', '#948e82']
CORR_TINTS = ['#4f7488', '#5b7f92', '#47687a', '#647d88']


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
        t.links.new(tint.outputs[0], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = 1.0
    return m


class DivisoriaModel(si.Model if si else object):
    """si.Model subclass that assigns Divisoria materials."""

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
            me.materials.append(divisoria_material(mat))
            o = bpy.data.objects.new(f'{name} {mat}', me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
        return root


# ------------------------------------------------------------------ block & stall helpers
def _sagging_tarp(m, i, is_orange=False, lean=False):
    """Catenary-sagging plastic tarp canopy with hemmed edges and support ropes."""
    w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    at = np.array([i['x'], i['y'], i['z']], float)
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    mat = CLOTH if is_orange else TARP
    tint = lin('#c8672a') if is_orange else (1.0, 1.0, 1.0)
    if lean:
        m.box(mat, w, max(h, 0.04), d, at, R, tint)
        return
    nx, nz = (5, 4) if max(w, d) >= 3.0 else (3, 3)
    sag = min(0.22, min(w, d) * 0.08)
    at_sheet = at + R @ np.array([0.0, 0.0, -d / 2.0])
    m.sheet(mat, w, d, nx, nz, lambda s, t: np.array([0.0, 0.0, -sag * 4.0 * s * (1.0 - s) * 0.7 - sag * 0.3 * math.sin(math.pi * t)]), at_sheet, R @ np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float), tint)
    # Corner tie ropes
    for sx in (-w / 2, w / 2):
        m.box(METAL, 0.025, 0.025, d, at + R @ np.array([sx, 0.0, 0.0]), R, IRON)


def _corrugated_upper(m, i, lean=False):
    """Upper warehouse / market hall corrugated steel cladding with sign boards & vents."""
    w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    at = np.array([i['x'], i['y'], i['z']], float)
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    tint = lin(CORR_TINTS[int(_rnd(i['x'], i['z'], 3) * 31) % len(CORR_TINTS)]) / lin('#4f7488')
    m.box(CORRUGATED, w, h, d, at, R, tint, bevel=0.02 if min(w, d) > 0.4 else 0.0)
    if lean or h < 3.0 or min(w, d) < 2.0:
        return
    # Add painted steel roof edge trim + English market signboard on street face
    m.box(METAL, w + 0.08, 0.16, d + 0.08, at + R @ np.array([0.0, h / 2.0, 0.0]), R, STEEL_COL)
    if max(w, d) >= 5.0 and _rnd(i['x'], i['z'], 11) > 0.40:
        along_z = d > w
        ssign = -1.0 if (i['x'] > 0 if along_z else i['z'] > 0) else 1.0
        n_off = (w / 2.0 + 0.08) if along_z else (d / 2.0 + 0.08)
        pos = at + R @ np.array([ssign * n_off if along_z else 0.0, -h * 0.25, 0.0 if along_z else ssign * n_off])
        sw, sd = (0.10, min(3.4, d * 0.5)) if along_z else (min(3.4, w * 0.5), 0.10)
        m.box(GLOW, sw, 0.72, sd, pos, R, lin('#ffcf7a'))


def _bulb_positions(data):
    """Deterministic bare-bulb wire positions (game coords) along road/path stalls at 2.9–3.3 m."""
    bname = data.get('name', '')
    pts = list(data.get('lights', []))
    if pts:
        return pts
    role = data.get('role', '')
    if role == 'edge':
        return []
    if bname == 'landmark':
        return [
            {'x': -14.0, 'y': 3.2, 'z': -4.0}, {'x': 0.0, 'y': 3.2, 'z': -4.0}, {'x': 14.0, 'y': 3.2, 'z': -4.0},
            {'x': -14.0, 'y': 3.2, 'z': 4.0}, {'x': 0.0, 'y': 3.2, 'z': 4.0}, {'x': 14.0, 'y': 3.2, 'z': 4.0},
        ]
    return [{'x': -6.2, 'y': 3.05, 'z': -7.5}, {'x': 6.2, 'y': 3.05, 'z': 7.5}, {'x': -6.2, 'y': 3.05, 'z': 7.5}, {'x': 6.2, 'y': 3.05, 'z': -7.5}]


def _block_extras(m, data, lean=False):
    """Bare hanging bulbs on wires at 2.8–3.5 m."""
    if lean:
        return
    for pt in _bulb_positions(data):
        px, py, pz = pt['x'], pt['y'], pt['z']
        m.box(METAL, 0.02, 0.55, 0.02, (px, py + 0.28, pz), I3, IRON)
        m.lathe(GLOW, [(0.03, -0.05), (0.06, 0.0), (0.04, 0.06), (0.02, 0.08)], 8, (px, py, pz), I3, lin('#ffcf7a'), caps=(True, True))


def _item(m, i, bname, lean=False):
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
        bmat = METAL if mat == 'steel' else (TIMBER if mat == 'timber' else CONCRETE)
        m.lathe(bmat, [(w / 2, -h / 2), (top / 2, h / 2)], 10 if lean else 14, at, R, c, caps=(True, True))
        return

    if shape == 'prism':
        # Open-atrium market hall roof truss / gable
        hw, hh, hd = w / 2, h / 2, d / 2
        v = [(-hw, -hh, -hd), (-hw, -hh, hd), (-hw, hh, 0), (hw, -hh, -hd), (hw, -hh, hd), (hw, hh, 0)]
        f = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (0, 2, 5, 3)]
        m.add(CORRUGATED, v, f, at, R, (1.0, 1.0, 1.0))
        return

    if mat == 'market_floor_wet':
        m.box(FLOOR, w, h, d, at, R, (0.95, 0.95, 0.96), bevel=0.012 if h > 0.1 else 0.0, skip=('-y',))
        return
    if mat in ('tarp_blue', 'tarp_orange'):
        _sagging_tarp(m, i, is_orange=(mat == 'tarp_orange'), lean=lean)
        return
    if mat == 'corrugated_painted':
        _corrugated_upper(m, i, lean)
        return
    if mat == 'concrete':
        tint = lin(WALL_TINTS[int(_rnd(i['x'], i['z'], 5) * 29) % len(WALL_TINTS)]) / lin('#8d8a82')
        m.box(CONCRETE, w, h, d, at, R, tint, bevel=0.018 if min(w, d) > 0.4 else 0.0)
        return
    if mat == 'steel':
        m.box(METAL, w, h, d, at, R, STEEL_COL, bevel=0.01 if min(w, h, d) > 0.08 else 0.0)
        return
    if mat == 'timber':
        m.box(TIMBER, w, h, d, at, R, lin('#6b462c'), bevel=0.01)
        return
    m.box(CONCRETE, w, h, d, at, R, c)


# ------------------------------------------------------------------ props & vehicles (12)
def p_stall_table(m):
    """2.4 x 1.0 x 1.2 m Divisoria market stall table packed with ~25 seeded small goods."""
    wood = lin('#6b462c')
    # Timber & steel frame legs + tabletop (y = 0.72)
    m.box(TIMBER, 2.38, 0.06, 1.18, (0, 0.72, 0), tint=wood, bevel=0.01)
    m.box(CLOTH, 2.34, 0.46, 1.14, (0, 0.46, 0), tint=lin('#2560a8'))
    for sx in (-1.12, 1.12):
        for sz in (-0.52, 0.52):
            m.box(METAL, 0.05, 0.72, 0.05, (sx, 0.36, sz), tint=IRON)
    # 25 seeded small goods: basins, folded cloth bolts, slippers, fruit piles, buckets
    rng = np.random.default_rng(168)
    cols = ['#c8322a', '#2560a8', '#c8672a', '#4e8a38', '#d8b236', '#d8d2c4', '#7a3b7a']
    for k in range(25):
        gx = -0.98 + (k % 5) * 0.48 + rng.uniform(-0.05, 0.05)
        gz = -0.40 + (k // 5) * 0.20 + rng.uniform(-0.03, 0.03)
        c = lin(cols[k % len(cols)])
        kind = k % 4
        if kind == 0:
            # Plastic basin / bucket
            m.lathe(PAINT, [(0.11, 0.75), (0.15, 0.87), (0.13, 0.88)], 8, (gx, 0.0, gz), I3, c, caps=(True, True))
        elif kind == 1:
            # Folded cloth stack
            for s in range(3):
                m.box(CLOTH, 0.24, 0.05, 0.16, (gx, 0.775 + s * 0.052, gz), _turn_y(rng.uniform(-0.2, 0.2)), c * (0.9 + s * 0.08), bevel=0.008)
        elif kind == 2:
            # Slippers / packaged goods
            for side in (-0.05, 0.05):
                m.box(RUBBER, 0.08, 0.03, 0.20, (gx + side, 0.765, gz), _turn_y(rng.uniform(-0.3, 0.3)), c, bevel=0.008)
        else:
            # Fruit / vegetable mound
            m.box(PAINT, 0.22, 0.12, 0.18, (gx, 0.81, gz), _turn_y(rng.uniform(-0.2, 0.2)), c, bevel=0.03)


def p_sack_pile(m):
    """1.8 x 1.1 x 1.2 m stacked plump jute rice/flour sacks on a wooden pallet."""
    m.box(TIMBER, 1.78, 0.10, 1.18, (0, 0.05, 0), tint=lin('#6b462c'), bevel=0.01)
    sacks = [
        (-0.42, 0.24, -0.26, 0.84, 0.28, 0.56, 0.04),
        (0.44, 0.24, -0.24, 0.82, 0.28, 0.56, -0.05),
        (-0.40, 0.24, 0.28, 0.84, 0.28, 0.56, -0.03),
        (0.42, 0.24, 0.26, 0.82, 0.28, 0.56, 0.06),
        (-0.38, 0.52, 0.0, 0.82, 0.28, 0.62, 0.10),
        (0.40, 0.52, 0.02, 0.80, 0.28, 0.60, -0.08),
        (0.0, 0.80, 0.0, 0.86, 0.28, 0.64, 0.03),
        (0.02, 1.00, 0.04, 0.72, 0.20, 0.50, -0.14),
    ]
    for sx, sy, sz, sw, sh, sd, yaw in sacks:
        m.box(SACK, sw, sh, sd, (sx, sy, sz), _turn_y(yaw), (1.0 - _rnd(sx, sy) * 0.15, 0.96, 0.92), bevel=0.07)


def p_crate_stack(m):
    """1.4 x 1.5 x 1.2 m stacked timber & plastic wholesale crates."""
    wood = lin('#7a5132')
    m.box(TIMBER, 1.38, 0.10, 1.18, (0, 0.05, 0), tint=wood * 0.85)
    for cx, cy, cz, cw, ch, cd, yaw, col in (
        (-0.32, 0.44, -0.22, 0.72, 0.68, 0.68, 0.03, '#7a5132'),
        (0.36, 0.40, 0.20, 0.64, 0.60, 0.64, -0.05, '#2560a8'),
        (-0.22, 1.08, -0.10, 0.68, 0.60, 0.62, 0.08, '#7a5132'),
        (0.30, 0.98, 0.14, 0.56, 0.56, 0.56, -0.04, '#c8672a'),
    ):
        mat = TIMBER if col == '#7a5132' else PAINT
        m.box(mat, cw, ch, cd, (cx, cy, cz), _turn_y(yaw), lin(col), bevel=0.015)


def p_concrete_block(m):
    """2.4 x 1.1 x 0.7 m Jersey-profile precast concrete road barrier."""
    prof = [(-0.35, 0.0), (0.35, 0.0), (0.35, 0.18), (0.16, 0.42), (0.12, 1.08), (-0.12, 1.08), (-0.16, 0.42), (-0.35, 0.18)]
    npf = len(prof)
    v = [(x, y, z) for x in (-1.20, 1.20) for z, y in prof]
    f = [tuple(range(npf))[::-1], tuple(range(npf, 2 * npf))] + [(j, (j + 1) % npf, npf + (j + 1) % npf, npf + j) for j in range(npf)]
    m.add(CONCRETE, v, f, tint=lin('#949088'), smooth=False)
    for sx in (-0.85, 0.0, 0.85):
        m.box(PAINT, 0.28, 0.16, 0.26, (sx, 0.92, 0.0), tint=lin('#d8a62a'))


def p_egg_trays(m):
    """0.9 x 1.1 x 0.7 m stacked pulp egg trays on a wooden crate."""
    m.box(TIMBER, 0.88, 0.46, 0.68, (0, 0.23, 0), tint=lin('#6b462c'), bevel=0.01)
    for k in range(6):
        y = 0.50 + k * 0.095
        m.box(SACK, 0.72, 0.05, 0.56, (0, y, 0), _turn_y(0.03 * (k % 2 - 0.5)), lin('#9e927a'), bevel=0.01)
        for ex in (-0.22, 0.0, 0.22):
            m.box(PAINT, 0.16, 0.04, 0.46, (ex, y + 0.035, 0), tint=lin('#ede4d2'), bevel=0.015)


def p_glass_case(m):
    """1.3 x 1.1 x 0.6 m vendor glass display cabinet with aluminium frame & wares."""
    m.box(METAL, 1.28, 0.34, 0.58, (0, 0.17, 0), tint=STEEL_COL, bevel=0.01)
    m.box(DARK, 1.24, 0.72, 0.54, (0, 0.70, 0), tint=(0.45, 0.55, 0.58))
    for sx in (-0.63, 0.63):
        for sz in (-0.28, 0.28):
            m.box(METAL, 0.035, 1.08, 0.035, (sx, 0.54, sz), tint=IRON)
    m.box(METAL, 1.28, 0.04, 0.58, (0, 1.08, 0), tint=STEEL_COL)
    for dx in (-0.36, 0.0, 0.36):
        m.box(PAINT, 0.24, 0.14, 0.28, (dx, 0.42, 0), tint=lin('#c8672a'), bevel=0.01)


def p_basin_stack(m):
    """0.8 x 0.9 x 0.8 m nested stack of colourful plastic batya laundry basins."""
    cols = ['#2560a8', '#c8322a', '#2f8a58', '#d8a62a', '#c8672a']
    for k, hue in enumerate(cols):
        y = k * 0.13
        m.lathe(PAINT, [(0.26, y), (0.39, y + 0.24), (0.40, y + 0.26), (0.36, y + 0.26), (0.34, y + 0.18), (0.04, y + 0.18)], 12, (0, 0, 0), I3, lin(hue), caps=(True, True))


def p_gas_stove(m):
    """1.1 x 1.0 x 0.7 m street carinderia stove cart with LPG cylinder and wok."""
    m.box(METAL, 1.08, 0.76, 0.68, (0, 0.38, 0), tint=STEEL_COL, bevel=0.01)
    m.lathe(PAINT, [(0.16, 0.12), (0.17, 0.62), (0.09, 0.68)], 10, (-0.28, 0, 0), I3, lin('#c8322a'), caps=(True, True))
    m.lathe(METAL, [(0.08, 0.76), (0.28, 0.94), (0.29, 0.96), (0.25, 0.96), (0.06, 0.80)], 12, (0.22, 0, 0), I3, IRON, caps=(True, True))


def p_clothes_rail(m):
    """2.0 x 1.8 x 0.6 m rolling steel garment rack hung with colourful market shirts."""
    for sx in (-0.98, 0.98):
        m.box(METAL, 0.05, 0.06, 0.58, (sx, 0.06, 0), tint=IRON)
        m.box(METAL, 0.04, 1.68, 0.04, (sx, 0.90, 0), tint=STEEL_COL)
    m.box(METAL, 1.98, 0.04, 0.04, (0, 1.74, 0), tint=STEEL_COL)
    cols = ['#c8322a', '#2560a8', '#d8b236', '#3d8a50', '#c8672a', '#e2dcd0', '#8f347a', '#2a7b8c']
    for k in range(8):
        gx = -0.78 + k * 0.22
        m.box(CLOTH, 0.12, 0.74, 0.44, (gx, 1.32, 0), _turn_y(0.08 * (k % 2 - 0.5)), lin(cols[k]), bevel=0.02)


def p_parol(m):
    """0.9 x 0.9 x 0.3 m Philippine bamboo-frame 5-pointed star lantern."""
    pts = []
    for k in range(10):
        ang = k * math.pi / 5.0 + math.pi / 2.0
        r = 0.45 if k % 2 == 0 else 0.19
        pts.append((r * math.cos(ang), 0.45 + r * math.sin(ang)))
    v = [(x, y, z) for z in (-0.11, 0.11) for x, y in pts]
    v.extend([(0.0, 0.45, -0.15), (0.0, 0.45, 0.15)])
    c0, c1 = 20, 21
    f = []
    for k in range(10):
        kn = (k + 1) % 10
        f.append((c0, kn, k))
        f.append((c1, 10 + k, 10 + kn))
        f.append((k, kn, 10 + kn, 10 + k))
    m.add(GLOW, v, f, tint=lin('#ffcf7a'), smooth=False)
    for k in range(10):
        kn = (k + 1) % 10
        m.tube(TIMBER, [(pts[k][0], pts[k][1], 0.0), (pts[kn][0], pts[kn][1], 0.0)], 0.012, 4, lin('#6b462c'))


def p_jeepney(m):
    """2.0 x 2.6 x 6.0 m iconic Philippine passenger jeepney (no real brands)."""
    body = lin('#2560a8')
    stripe = lin('#c8672a')
    chrome = (0.76, 0.78, 0.80)
    bumper = (0.04, 0.04, 0.045)
    for sx in (-1, 1):
        for sz in (-1.75, 1.85):
            si.tyre(m, 0.40, 0.24, (sx * 0.84, 0.40, sz), I3)
    # Long engine hood & front cab + open passenger rear body
    m.box(PAINT, 1.84, 0.86, 1.75, (0, 0.96, 2.02), tint=body, bevel=0.05)
    m.box(PAINT, 1.96, 0.82, 3.85, (0, 0.94, -0.78), tint=body, bevel=0.04)
    m.box(PAINT, 1.98, 0.16, 5.65, (0, 1.18, 0.05), tint=stripe)
    # Chrome front grille, bumper, twin headlights & hood ornament
    m.box(METAL, 1.98, 0.18, 0.14, (0, 0.48, 2.94), tint=chrome, bevel=0.02)
    m.box(METAL, 1.24, 0.38, 0.06, (0, 0.96, 2.90), tint=chrome)
    for sx in (-0.70, 0.70):
        m.box(GLOW, 0.22, 0.16, 0.05, (sx, 0.96, 2.90), tint=(1.0, 0.94, 0.80))
        m.box(GLOW, 0.16, 0.22, 0.05, (sx * 1.12, 0.84, -2.72), tint=lin('#c8221c'))
    # Raked split windshield + open side pillars + roof canopy & luggage rack
    m.add(DARK, [(-0.84, 1.38, 1.24), (0.84, 1.38, 1.24), (0.80, 2.18, 0.96), (-0.80, 2.18, 0.96)], [(0, 1, 2, 3)], tint=(0.03, 0.04, 0.05))
    for sx in (-0.90, 0.90):
        for sz in (-2.55, -1.25, 0.05, 1.05):
            m.box(METAL, 0.06, 0.96, 0.06, (sx, 1.84, sz), tint=chrome)
        m.box(CLOTH, 0.44, 0.12, 3.30, (sx * 0.74, 0.86, -0.80), tint=lin('#6d2922'))
    m.box(PAINT, 1.96, 0.14, 3.90, (0, 2.38, -0.82), tint=lin('#e4dfd2'), bevel=0.04)
    m.box(METAL, 1.56, 0.14, 3.10, (0, 2.52, -0.82), tint=chrome)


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
    m.box(PAINT, 2.06, 1.98, 3.52, (0, 1.88, -1.00), tint=box_col, bevel=0.03)
    m.box(METAL, 2.08, 0.12, 3.54, (0, 0.92, -1.00), tint=STEEL_COL)
    m.box(RUBBER, 2.02, 0.18, 0.14, (0, 0.60, -2.78), tint=bumper)
    for sx in (-0.76, 0.76):
        m.box(GLOW, 0.24, 0.12, 0.05, (sx, 0.76, -2.76), tint=lin('#c8221c'))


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
    'jeepney': ('explodes', p_jeepney),
    'delivery_truck': ('explodes', p_delivery_truck),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    m = DivisoriaModel()
    PROPS[name][1](m)
    o = m.objects(name)
    o.location, o.rotation_euler = location, (0, 0, turn)
    o['triangles'] = m.triangles()
    return o


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False):
    name = name or data.get('name', 'Block')
    items = [i for i in data['items'] if far or not (i['material'].startswith('facade') or max(abs(i['x']), abs(i['z'])) > 92)]
    m = DivisoriaModel()
    for i in items:
        _item(m, i, name, lean)
    _block_extras(m, data, lean)

    if data.get('cells') and m.triangles() > (50000 if data.get('cells', 1) > 1 else LIMIT) and not lean:
        return block(data, name, props, floor, far, detail, True)

    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = DivisoriaModel()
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
    mods = ss.load('stages/divisoria/blockout/modules.json')['modules']
    stats = []
    for m_data in mods:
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
        for p in ([r'C:\Windows\Fonts\arialbd.ttf'] if bold else [r'C:\Windows\Fonts\arial.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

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


def render_prop_sheet(scratch_dir):
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    brief = json.load(open(os.path.join(os.path.dirname(_HERE), 'stages', 'divisoria', 'brief.json')))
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
        for p in ([r'C:\Windows\Fonts\arialbd.ttf'] if bold else [r'C:\Windows\Fonts\arial.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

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
            bsdf.inputs['Emission Strength'].default_value = 3.6 * strength

    idx = 0
    for bdata, bx, by in placed_blocks:
        for pt in _bulb_positions(bdata):
            ld = bpy.data.lights.new(f'DIVISORIA_LAMP_{idx}', 'POINT')
            ld.color = (1.0, 0.78, 0.42)
            ld.energy = 380.0 * strength
            ld.shadow_soft_size = 0.25
            lo = bpy.data.objects.new(f'DIVISORIA_LAMP_{idx}', ld)
            lo.location = (bx + pt['x'], by - pt['z'], pt['y'])
            bpy.context.scene.collection.objects.link(lo)
            idx += 1


def render_look(scratch_dir):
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
    for time_name in ('night', 'dawn'):
        sl.look('divisoria', time_name)
        horizon = bpy.data.objects.get('SABIT Look Horizon')
        if horizon:
            horizon.hide_render = True
            horizon.hide_viewport = True
        _set_divisoria_lamps(placed, looks['times'][time_name].get('lamps', 1.0))
        _setup_cycles_gpu(samples=64, width=1920, height=1080)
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
    _setup_cycles_gpu(samples=64, width=960, height=640)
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
        for p in ([r'C:\Windows\Fonts\arialbd.ttf'] if bold else [r'C:\Windows\Fonts\arial.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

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
    for idx, p in enumerate(_bulb_positions(m_data)):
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
    sl.look('divisoria', 'dawn')
    horizon = bpy.data.objects.get('SABIT Look Horizon')
    if horizon:
        horizon.hide_render = True
        horizon.hide_viewport = True
    bpy.context.scene.view_settings.exposure = 1.0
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
        save_divisoria_blend()
    elif args and args[0] == '--verify-glbs':
        verify_glbs(args[1])
