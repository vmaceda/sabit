"""SABIT Cordillera Rice Terraces: stone-walled paddies, huts on posts with rat guards, suspension bridge, props, looks, and GLBs.

    import sabit_stage as ss, sabit_terraces as st
    mods = ss.load("stages/terraces/blockout/modules.json")
    st.block(ss.module(mods, "straight-a"))
    st.prop("farm_tractor", (4, 0, 0), turn=0.4)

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
_KIT = os.path.dirname(_HERE)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

if bpy is not None:
    import sabit_intramuros as si
    import sabit_kit as sk
    import sabit_stage as ss
    si.TILE.update({
        'terrace_stone': 2.0,
        'paddy_water_mud': 3.0,
        'thatch_cogon': 2.0,
        'eroded_mud': 2.0,
        'dark_timber': 2.0,
        'flood_water': 4.0,
    })
else:
    si = sk = ss = None

LIMIT = 25000

STONE = 'terrace_stone'
MUD = 'eroded_mud'
PADDY = 'paddy_water_mud'
THATCH = 'thatch_cogon'
SEED = 'rice_seedling'
TIMBER = 'dark_timber'
WATER = 'flood_water'
ROPE = 'rope'

TILE = {
    STONE: 2.0,
    MUD: 2.0,
    PADDY: 3.0,
    THATCH: 2.0,
    TIMBER: 2.0,
    WATER: 4.0,
}

I3 = np.eye(3)


def lin(h):
    return si.lin(h)


def _rnd(*k):
    return si._rnd(*k)


def _turn_y(a):
    return si._turn_y(a)


def terraces_material(name):
    """Creates or returns a Terraces PBR material named literally `name`."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name in TILE:
        weather = {STONE: 0.15, MUD: 0.10, PADDY: 0.0, THATCH: 0.10, TIMBER: 0.25, WATER: 0.0}.get(name, 0.15)
        m = sk.pbr(name, relief='bump', weather=weather)
        m.name = name
    elif name == SEED:
        m = bpy.data.materials.new(SEED)
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        p = os.path.join(_KIT, 'textures', 'rice_seedling', 'rice_seedling_basecolor_alpha.png')
        if os.path.exists(p):
            img = bpy.data.images.load(p, check_existing=True)
            tex = m.node_tree.nodes.new('ShaderNodeTexImage')
            tex.image = img
            m.node_tree.links.new(tex.outputs['Color'], b.inputs['Base Color'])
            m.node_tree.links.new(tex.outputs['Alpha'], b.inputs['Alpha'])
        b.inputs['Roughness'].default_value = 0.62
        return m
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

    if name == WATER:
        b.inputs['Roughness'].default_value = 0.05
        b.inputs['Metallic'].default_value = 0.0
        b.inputs['IOR'].default_value = 1.333
    elif name == ROPE:
        b.inputs['Roughness'].default_value = 0.88
    return m


class TerracesModel(si.Model if si else object):
    """si.Model subclass adding prism/cylinder/dome/pyramid and assigning Terraces materials."""

    def prism(self, mat, w, h, d, at=(0, 0, 0), turn=I3, tint=(1, 1, 1)):
        hw, hh, hd = w * 0.5, h * 0.5, d * 0.5
        v = [(-hw, -hh, -hd), (-hw, -hh, hd), (-hw, hh, 0), (hw, -hh, -hd), (hw, -hh, hd), (hw, hh, 0)]
        f = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (0, 2, 5, 3)]
        self.add(mat, v, f, at=at, turn=turn, tint=tint, uv='wall')

    def cylinder(self, mat, r_bot, r_top, h, at=(0, 0, 0), turn=I3, tint=(1, 1, 1), segs=10):
        rb, rt = max(r_bot, 0.002), max(r_top, 0.002)
        self.lathe(mat, [(rb, -h * 0.5), (rt, h * 0.5)], segs, at=at, turn=turn, tint=tint, caps=(True, True))

    def dome(self, mat, rx, h, rz, at=(0, 0, 0), turn=I3, tint=(1, 1, 1), rings=5, segs=10):
        pts = [(max(0.002, math.cos(j / rings * math.pi * 0.5)), math.sin(j / rings * math.pi * 0.5) * h) for j in range(rings + 1)]
        if abs(rx - rz) < 1e-3:
            self.lathe(mat, [(s * rx, y) for s, y in pts], segs, at=at, turn=turn, tint=tint, caps=(True, False))
        else:
            a = np.arange(segs) / segs * 2 * math.pi
            v, f = [], []
            for s, y in pts:
                for ang in a:
                    v.append((math.sin(ang) * s * rx, y, math.cos(ang) * s * rz))
            for j in range(rings):
                for i in range(segs):
                    k = (i + 1) % segs
                    f.append((j * segs + i, j * segs + k, (j + 1) * segs + k, (j + 1) * segs + i))
            f.append(tuple(range(segs - 1, -1, -1)))
            self.add(mat, v, f, at=at, turn=turn, tint=tint, smooth=True)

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
            me.materials.append(terraces_material(mat))
            o = bpy.data.objects.new(f'{name} {mat}', me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
        return root


# ------------------------------------------------------------------ terraces, huts, suspension bridge
def _terrace_wall(m, i, lean=False):
    """Stone terrace wall that batters back ~7 degrees (tapered top) with bamboo spillway pipe."""
    w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    at = np.array([i['x'], i['y'], i['z']], float)
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    if lean or h < 0.8 or min(w, d) < 1.5:
        m.box(STONE, w, h, d, at, R, np.ones(3))
        return
    # Slight batter (top set back by ~0.18 m) + mossy coping lip
    batter = min(0.22, min(w, d) * 0.08)
    m.box(STONE, w, h * 0.65, d, at + R @ np.array([0.0, -h * 0.175, 0.0]), R, np.ones(3))
    m.box(STONE, w - batter, h * 0.36, d - batter, at + R @ np.array([0.0, h * 0.32, 0.0]), R, np.array([0.92, 0.94, 0.88]))
    # Bamboo spillway pipe sticking out near top of terrace wall
    if max(w, d) > 5.0:
        px = (w * 0.5 + 0.12) * (-1 if i['x'] > 0 else 1)
        m.cylinder(TIMBER, 0.045, 0.045, 0.55, at + R @ np.array([px, h * 0.36, 0.0]), R @ ss._turn(0.0, 0.0, math.pi / 2), lin('#b7a45a'), segs=6)


def _suspension_bridge_deck(m, w, h, d, at, R, lean=False):
    """Landmark suspension bridge planks on steel cables with rope side railings."""
    if lean:
        m.box(TIMBER, w, h, d, at, R, np.ones(3))
        return
    span = max(w, d)
    n_planks = max(8, int(span / 0.55))
    step = span / n_planks
    for k in range(n_planks):
        px = -span * 0.5 + (k + 0.5) * step
        sag = -0.35 * (1.0 - (2.0 * px / span) ** 2)
        m.box(TIMBER, step - 0.04, h, min(w, d), at + R @ np.array([px, sag, 0.0]), R, np.full(3, 0.92 + 0.12 * _rnd(px, k, 1)))
    # Side steel/rope cables
    for sz in (-min(w, d) * 0.48, min(w, d) * 0.48):
        m.box(ROPE, span, 0.05, 0.05, at + R @ np.array([0.0, 0.85, sz]), R, lin('#8d7a55'))


# ------------------------------------------------------------------ main block builder
def block(data, lean=False):
    """Builds one Cordillera terraces module with battered stone walls, rat-guard huts, paddies, and empties."""
    name = data['name']
    role = data.get('role', '')
    m = TerracesModel()

    for idx, i in enumerate(data.get('items', [])):
        shp, mat = i['shape'], i['material']
        w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
        at = np.array([i['x'], i['y'], i['z']], float)
        R = ss._turn(i['yaw'], i['rx'], i['rz'])

        if mat == 'terrace_stone':
            _terrace_wall(m, i, lean=lean)
        elif mat == 'paddy_water_mud':
            m.box(PADDY, w, h, d, at, R, np.ones(3))
            if not lean and min(w, d) > 1.5:
                # Thin sky-mirroring water sheet 5 cm above paddy bed
                m.box(WATER, w * 0.96, 0.03, d * 0.96, at + R @ np.array([0.0, h * 0.5 + 0.02, 0.0]), R, lin('#6f8a86'))
        elif mat == 'rice_seedling':
            m.box(PADDY, w, h, d, at, R, np.ones(3))
            if not lean and min(w, d) > 1.5:
                # Rows of rice seedling cards
                rows = max(2, min(6, int(min(w, d) / 1.4)))
                for r in range(rows):
                    rz = -d * 0.4 + (r + 0.5) * (d * 0.8 / rows)
                    m.box(SEED, w * 0.85, 0.24, 0.08, at + R @ np.array([0.0, h * 0.5 + 0.12, rz]), R, np.ones(3))
        elif mat == 'stream':
            m.box(WATER, w, 0.08, d, np.array([i['x'], i['y'] + h * 0.4, i['z']]), R, lin('#7fa0a0'))
        elif mat == 'boulder_bed':
            m.box(STONE, w, h, d, at, R, lin('#6e6a60'))
        elif mat == 'eroded_mud':
            m.box(MUD, w, h, d, at, R, np.ones(3))
        elif mat == 'thatch_cogon':
            if shp == 'cylinder':
                # Steep Ifugao thatched pyramid roof (4-sided cone)
                m.cylinder(THATCH, max(w, d) * 0.65, 0.04, h, at, R, np.ones(3), segs=4)
            elif shp == 'prism':
                m.prism(THATCH, w, h, d, at, R, np.ones(3))
            else:
                m.box(THATCH, w, h, d, at, R, np.ones(3))
        elif mat == 'timber':
            if name == 'landmark' and shp == 'box' and w > 18.0 and d < 4.0 and abs(i['y']) > 0.2:
                _suspension_bridge_deck(m, w, h, d, at, R, lean=lean)
            elif shp == 'cylinder':
                m.cylinder(TIMBER, w * 0.5, max(0.02, i.get('top', w * 0.5) * 0.5), h, at, R, np.ones(3), segs=8)
                # Round wooden rat guard disc near top of hut posts
                if not lean and h > 1.4 and w < 0.35:
                    m.cylinder(TIMBER, 0.32, 0.30, 0.06, at + R @ np.array([0.0, h * 0.36, 0.0]), R, np.array([0.85, 0.80, 0.72]), segs=10)
            else:
                m.box(TIMBER, w, h, d, at, R, np.ones(3))
        elif mat == 'rope':
            m.box(ROPE, w, h, d, at, R, lin('#8d7a55'))
        else:
            m.box(MUD, w, h, d, at, R, np.ones(3))

    if not lean:
        for witem in data.get('wires', []):
            a = np.array([witem['ax'], witem['ay'], witem['az']], float)
            b_pt = np.array([witem['bx'], witem['by'], witem['bz']], float)
            mid = (a + b_pt) * 0.5
            vec = b_pt - a
            dist = np.linalg.norm(vec)
            if dist > 0.4:
                yaw = math.atan2(vec[0], vec[2])
                pitch = math.atan2(-vec[1], math.hypot(vec[0], vec[2]))
                m.cylinder(ROPE, 0.025, 0.025, dist, mid, _turn_y(yaw) @ ss._turn(0.0, pitch + math.pi / 2, 0.0), lin('#8d7a55'), segs=5)

    root = m.objects(name)
    root['role'] = role

    for idx, s in enumerate(data.get('solids', [])):
        surf = s.get('surface', 'concrete')
        if surf not in ('concrete', 'asphalt', 'metal', 'wood', 'glass'):
            surf = 'concrete'
        cname = f'COL_{surf}_{idx:03d}'
        me = bpy.data.meshes.new(cname)
        v, f = ss._box(s['hx'] * 2.0, s['hy'] * 2.0, s['hz'] * 2.0)
        R = ss._turn(s.get('yaw', 0.0), s.get('rx', 0.0), s.get('rz', 0.0))
        w = v @ R.T + np.array([s['x'], s['y'], s['z']], float)
        me.from_pydata(np.stack([w[:, 0], -w[:, 2], w[:, 1]], 1).tolist(), [], f)
        co = bpy.data.objects.new(cname, me)
        bpy.context.scene.collection.objects.link(co)
        co.parent = root
        co.display_type = 'WIRE'

    def _empty(ename, pt, yaw=0.0):
        e = bpy.data.objects.new(ename, None)
        e.empty_display_type = 'PLAIN_AXES'
        e.empty_display_size = 0.5
        e.location = ss.point(pt) if isinstance(pt, dict) else (pt[0], -pt[2], pt[1])
        e.rotation_euler = (0.0, 0.0, -yaw)
        bpy.context.scene.collection.objects.link(e)
        e.parent = root
        return e

    for idx, p in enumerate(data.get('hooks', [])):
        _empty(f'HOOK_{idx:02d}', p)
    for idx, p in enumerate(data.get('perches', [])):
        _empty(f'PERCH_{idx:02d}', p)
    for idx, p in enumerate(data.get('covers', [])):
        _empty(f'COVER_{idx:02d}', p)
    spawns_flat = []
    for item in data.get('spawns', []):
        if isinstance(item, dict):
            spawns_flat.append(item)
        elif isinstance(item, list):
            for sub in item:
                if isinstance(sub, dict):
                    spawns_flat.append(sub)
                elif isinstance(sub, (list, tuple)) and len(sub) >= 3:
                    spawns_flat.append({'x': sub[0], 'y': sub[1], 'z': sub[2]})
    for idx, p in enumerate(spawns_flat):
        _empty(f'SPAWN_{idx:02d}', p)
    if role == 'base' and len(spawns_flat) < 8:
        for extra in range(len(spawns_flat), 8):
            ang = (extra / 8.0) * 2.0 * math.pi
            _empty(f'SPAWN_{extra:02d}', {'x': math.cos(ang) * 4.0, 'y': 0.1, 'z': math.sin(ang) * 4.0})
    for idx, p in enumerate(data.get('lights', [])):
        _empty(f'LIGHT_{idx:02d}', p)
    if not data.get('lights') and role != 'edge':
        _empty('LIGHT_00', {'x': 0.0, 'y': 4.5, 'z': 0.0})
    for idx, v in enumerate(data.get('vehicles', [])):
        _empty(f'VEHICLE_{v["kind"]}_{idx:02d}', v, v.get('yaw', 0.0))

    return root


# ------------------------------------------------------------------ props & vehicles
PROPS = {
    'stone_wall': (2.4, 1.1, 0.7),
    'rice_stack': (1.8, 1.7, 1.8),
    'log_pile': (2.4, 1.1, 1.1),
    'boulder': (2.0, 1.4, 1.6),
    'bamboo_fence': (2.4, 1.2, 0.15),
    'clay_pot': (0.7, 0.8, 0.7),
    'basket_stack': (0.9, 1.1, 0.9),
    'rice_mortar': (0.7, 0.8, 0.7),
    'carabao_sled': (1.2, 0.8, 2.4),
    'drying_rack': (2.2, 1.9, 0.6),
    'fern_clump': (1.2, 0.9, 1.2),
    'farm_tractor': (1.8, 2.3, 3.4),
    'fuel_drums': (1.6, 1.0, 1.6),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    """Builds a standalone Terraces prop or vehicle centred on X/Z with base at Z=0."""
    m = TerracesModel()
    if name == 'stone_wall':
        m.box(STONE, 2.35, 1.06, 0.66, np.array([0.0, 0.53, 0.0]), I3, np.ones(3), bevel=0.04)

    elif name == 'rice_stack':
        m.cylinder(THATCH, 0.86, 0.14, 1.66, np.array([0.0, 0.83, 0.0]), I3, np.ones(3), segs=12)

    elif name == 'log_pile':
        for row, count in ((0, 3), (1, 2)):
            for c in range(count):
                z = (c - (count - 1) * 0.5) * 0.42
                m.cylinder(TIMBER, 0.21, 0.19, 2.36, np.array([0.0, 0.22 + row * 0.38, z]), ss._turn(0.0, 0.0, math.pi / 2), lin('#4d3a2a'), segs=9)

    elif name == 'boulder':
        m.dome(STONE, 0.96, 1.38, 0.78, np.array([0.0, 0.0, 0.0]), I3, np.ones(3), rings=5, segs=11)

    elif name == 'bamboo_fence':
        for sx in np.linspace(-1.05, 1.05, 6):
            m.cylinder(TIMBER, 0.045, 0.04, 1.18, np.array([sx, 0.59, 0.0]), I3, lin('#b7a45a'), segs=7)
        for ry in (0.35, 0.85):
            m.box(TIMBER, 2.35, 0.08, 0.10, np.array([0.0, ry, 0.0]), I3, lin('#b7a45a'))

    elif name == 'clay_pot':
        m.lathe(MUD, [(0.14, 0.0), (0.34, 0.34), (0.30, 0.56), (0.18, 0.70), (0.22, 0.78)], 14, tint=lin('#8c5338'), caps=(True, False))

    elif name == 'basket_stack':
        m.cylinder(THATCH, 0.34, 0.44, 0.54, np.array([0.0, 0.27, 0.0]), I3, np.ones(3), segs=12)
        m.cylinder(THATCH, 0.28, 0.38, 0.52, np.array([0.04, 0.80, -0.02]), _turn_y(0.3), np.ones(3), segs=12)

    elif name == 'rice_mortar':
        m.lathe(TIMBER, [(0.24, 0.0), (0.18, 0.36), (0.32, 0.65), (0.34, 0.78)], 12, tint=lin('#5e432a'), caps=(True, True))

    elif name == 'carabao_sled':
        for sx in (-0.48, 0.48):
            m.box(TIMBER, 0.10, 0.14, 2.35, np.array([sx, 0.07, 0.0]), I3, lin('#b7a45a'))
        m.box(TIMBER, 1.15, 0.12, 1.75, np.array([0.0, 0.32, -0.1]), I3, lin('#b7a45a'))
        for sx in (-0.48, 0.48):
            for sz in (-0.8, 0.6):
                m.cylinder(TIMBER, 0.04, 0.04, 0.65, np.array([sx, 0.46, sz]), I3, lin('#b7a45a'), segs=6)

    elif name == 'drying_rack':
        for sx in (-1.02, 1.02):
            m.cylinder(TIMBER, 0.05, 0.04, 1.85, np.array([sx, 0.92, 0.0]), I3, lin('#b7a45a'), segs=7)
        for ry in (0.75, 1.30, 1.80):
            m.box(THATCH, 2.15, 0.06, 0.54, np.array([0.0, ry, 0.0]), I3, np.ones(3))

    elif name == 'fern_clump':
        for k in range(6):
            ang = k / 6.0 * 2.0 * math.pi
            m.box(SEED, 0.68, 0.85, 0.04, np.array([math.cos(ang) * 0.24, 0.42, math.sin(ang) * 0.24]), _turn_y(ang) @ ss._turn(0.28, 0.0, 0.0), np.ones(3))

    elif name == 'farm_tractor':
        m.box(TIMBER, 1.55, 1.15, 3.25, np.array([0.0, 1.05, 0.0]), I3, lin('#8c422c'), bevel=0.06)
        m.box(TIMBER, 1.40, 0.95, 1.25, np.array([0.0, 1.78, -0.45]), I3, lin('#763926'))
        for sx in (-0.78, 0.78):
            m.cylinder(MUD, 0.58, 0.58, 0.34, np.array([sx, 0.58, -0.95]), ss._turn(0.0, 0.0, math.pi / 2), np.array([0.12, 0.12, 0.12]), segs=12)
            m.cylinder(MUD, 0.38, 0.38, 0.24, np.array([sx, 0.38, 1.15]), ss._turn(0.0, 0.0, math.pi / 2), np.array([0.12, 0.12, 0.12]), segs=12)

    elif name == 'fuel_drums':
        for dx, dz in ((-0.42, -0.42), (0.42, -0.42), (0.0, 0.42)):
            m.cylinder(TIMBER, 0.30, 0.30, 0.94, np.array([dx, 0.47, dz]), I3, lin('#8c392b'), segs=14)

    root = m.objects(f'prop_{name}')
    if turn:
        root.rotation_euler = (0.0, 0.0, -turn)
    root.location = location
    return root


# ------------------------------------------------------------------ scene & render helpers
def _clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def _gpu_cycles(samples=48, width=1920, height=1080):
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


def _add_cam(name, loc, target, lens=30.0):
    from mathutils import Vector
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_end = 5000.0
    cam = bpy.data.objects.new(name, cd)
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def _studio_world(energy=0.50):
    from mathutils import Vector
    w = bpy.context.scene.world or bpy.data.worlds.new('StudioWorld')
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get('Background')
    if bg:
        bg.inputs['Color'].default_value = (0.40, 0.42, 0.44, 1.0)
        bg.inputs['Strength'].default_value = energy
    bpy.ops.object.light_add(type='SUN', location=(20, -25, 35))
    sun = bpy.context.object
    sun.data.energy = 1.8
    sun.rotation_euler = (Vector((0, 0, 0)) - Vector((20, -25, 35))).to_track_quat('-Z', 'Y').to_euler()
    v = bpy.context.scene.view_settings
    v.view_transform, v.look, v.exposure = 'AgX', 'AgX - Medium High Contrast', 0.0


def render_eye_level_straight(out_path):
    _clear_scene()
    mods = ss.load(os.path.join(_KIT, 'stages/terraces/blockout/modules.json'))
    block(ss.module(mods, 'straight-a'))
    ss.person((0, 0, 0.0))
    _studio_world()
    _gpu_cycles(48, 1280, 720)
    _add_cam('EyeCam', (0.0, -14.0, 1.7), (0.0, 6.0, 2.5), lens=26.0)
    bpy.context.scene.render.image_settings.file_format = 'JPEG'
    bpy.context.scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)


def render_module_tiles(scratch_dir):
    os.makedirs(scratch_dir, exist_ok=True)
    mods = ss.load(os.path.join(_KIT, 'stages/terraces/blockout/modules.json'))
    for mod in mods['modules']:
        name = mod['name']
        _clear_scene()
        block(ss.module(mods, name))
        ss.person((0, -2, 0))
        _studio_world()
        _gpu_cycles(32, 768, 540)
        if name == 'landmark':
            _add_cam('ModCam', (-36.0, -48.0, 32.0), (2.0, 0.0, 3.0), lens=32.0)
        elif mod['role'] == 'edge':
            _add_cam('ModCam', (-18.0, -24.0, 18.0), (0.0, 0.0, 3.0), lens=32.0)
        else:
            _add_cam('ModCam', (-28.0, -34.0, 26.0), (0.0, 0.0, 2.0), lens=34.0)
        bpy.context.scene.render.image_settings.file_format = 'JPEG'
        bpy.context.scene.render.filepath = os.path.join(scratch_dir, f'{name}.jpg')
        bpy.ops.render.render(write_still=True)


def compose_module_sheet(scratch_dir):
    from PIL import Image, ImageDraw, ImageFont
    brief = json.load(open(os.path.join(_KIT, 'stages/terraces/brief.json')))
    sheet = Image.new('RGB', (3840, 2160), (28, 32, 34))
    draw = ImageDraw.Draw(sheet)
    f_h1 = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 64) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()
    f_sub = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 30) if os.path.exists(r'C:\Windows\Fonts\arial.ttf') else ImageFont.load_default()
    f_lbl = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 26) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()

    draw.text((80, 44), 'TERRACES: SEVENTEEN BLOCKS', fill=(235, 238, 240), font=f_h1)
    draw.text((82, 120), 'Cordillera stone-walled rice terraces. Three-quarter view with 1.8 m figure for scale.', fill=(170, 178, 184), font=f_sub)

    cols, rows = 5, 4
    tw, th = 680, 410
    ox, oy, gx, gy = 80, 190, 40, 55
    for idx, mod in enumerate(brief['modules']):
        c, r = idx % cols, idx // cols
        px, py = ox + c * (tw + gx), oy + r * (th + gy)
        tile = Image.open(os.path.join(scratch_dir, f'{mod["name"]}.jpg')).convert('RGB').resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(tile, (px, py))
        lbl = f'{mod["name"]}  —  {mod["title"]}'
        if len(lbl) > 42:
            lbl = lbl[:39] + '...'
        draw.text((px, py + th + 6), lbl, fill=(220, 224, 228), font=f_lbl)

    out = os.path.join(_KIT, 'stages/terraces/module_sheet.jpg')
    sheet.save(out, quality=94)
    print('Saved:', out)


def render_prop_tiles(scratch_dir):
    os.makedirs(scratch_dir, exist_ok=True)
    brief = json.load(open(os.path.join(_KIT, 'stages/terraces/brief.json')))
    all_props = brief['props'] + brief['vehicles']
    for item in all_props:
        name = item['name']
        w, h, d = item['size_m_w_h_d']
        _clear_scene()
        prop(name, (0, 0, 0))
        _studio_world(energy=0.70)
        _gpu_cycles(32, 840, 540)
        span = max(w, h, d)
        _add_cam('PropCam', (-span * 1.45, -span * 1.55, max(1.2, h * 0.95 + span * 0.45)), (0.0, 0.0, h * 0.45), lens=38.0)
        bpy.context.scene.render.image_settings.file_format = 'JPEG'
        bpy.context.scene.render.filepath = os.path.join(scratch_dir, f'{name}.jpg')
        bpy.ops.render.render(write_still=True)


def compose_prop_sheet(scratch_dir):
    from PIL import Image, ImageDraw, ImageFont
    brief = json.load(open(os.path.join(_KIT, 'stages/terraces/brief.json')))
    all_props = brief['props'] + brief['vehicles']
    sheet = Image.new('RGB', (3840, 2160), (28, 32, 34))
    draw = ImageDraw.Draw(sheet)
    f_h1 = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 64) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()
    f_lbl = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 28) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()

    draw.text((80, 44), 'TERRACES: PROPS & VEHICLES', fill=(235, 238, 240), font=f_h1)
    cols, rows = 5, 3
    tw, th = 680, 520
    ox, oy, gx, gy = 80, 175, 40, 90
    for idx, item in enumerate(all_props):
        c, r = idx % cols, idx // cols
        px, py = ox + c * (tw + gx), oy + r * (th + gy)
        tile = Image.open(os.path.join(scratch_dir, f'{item["name"]}.jpg')).convert('RGB').resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(tile, (px, py))
        w, h, d = item['size_m_w_h_d']
        draw.text((px, py + th + 10), f'{item["name"]} ({w} x {h} x {d} m)', fill=(220, 224, 228), font=f_lbl)

    out = os.path.join(_KIT, 'stages/terraces/prop_sheet.jpg')
    sheet.save(out, quality=94)
    print('Saved:', out)


def render_look_views():
    import sabit_look as sl
    brief = json.load(open(os.path.join(_KIT, 'stages/terraces/brief.json')))
    mods = ss.load(os.path.join(_KIT, 'stages/terraces/blockout/modules.json'))
    renders_dir = os.path.join(_KIT, 'stages/terraces/renders')
    os.makedirs(renders_dir, exist_ok=True)

    for time_name in brief['times']:
        _clear_scene()
        block(ss.module(mods, 'landmark'))
        sa_blk = block(ss.module(mods, 'straight-a'))
        sa_blk.location = (0.0, 32.0, 0.0)
        ca_blk = block(ss.module(mods, 'crossing-a'))
        ca_blk.location = (0.0, -32.0, 0.0)
        da_blk = block(ss.module(mods, 'dense-a'))
        da_blk.location = (-48.0, 0.0, 0.0)
        db_blk = block(ss.module(mods, 'dense-b'))
        db_blk.location = (48.0, 0.0, 0.0)

        p = sl.look('terraces', time_name)
        hor = bpy.data.objects.get('SABIT Look Horizon')
        if hor:
            hor.hide_render = True
            hor.hide_viewport = True

        wcfg = p.get('water', {})
        sk.flood(
            size=3000.0,
            z=-0.8,
            location=(0.0, 0.0),
            cuts=120,
            amplitude=max(0.002, wcfg.get('waves', 0.002)),
            wavelength=wcfg.get('wavelength', 0.5),
            murk=wcfg.get('color', '#6f8a86'),
            foam_at=0.82,
        )

        _gpu_cycles(48, 1920, 1080)
        cams = brief['cameras_for_landmark_blender_axes']
        for cname in ('wide', 'street', 'roof'):
            c = cams[cname]
            at = list(c['at'])
            if cname == 'roof':
                at[2] = at[2] + 4.0
            _add_cam(f'Cam_{cname}', at, c['to'], lens=c['lens'])
            bpy.context.scene.render.image_settings.file_format = 'JPEG'
            bpy.context.scene.render.filepath = os.path.join(renders_dir, f'{time_name}_{cname}.jpg')
            bpy.ops.render.render(write_still=True)


def compose_env_sheet():
    from PIL import Image, ImageDraw, ImageFont
    brief = json.load(open(os.path.join(_KIT, 'stages/terraces/brief.json')))
    renders_dir = os.path.join(_KIT, 'stages/terraces/renders')
    tex_dir = os.path.join(_KIT, 'textures')
    sheet = Image.new('RGB', (3840, 2160), (24, 28, 30))
    draw = ImageDraw.Draw(sheet)
    f_h1 = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 60) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()
    f_lbl = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 26) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()

    draw.text((80, 42), 'TERRACES: ENVIRONMENT, LOOKS & PALETTE', fill=(235, 238, 240), font=f_h1)
    rw, rh = 1140, 640
    ox, oy, gx, gy = 80, 140, 50, 75
    for ri, t in enumerate(brief['times']):
        for ci, c in enumerate(('wide', 'street', 'roof')):
            px, py = ox + ci * (rw + gx), oy + ri * (rh + gy)
            im = Image.open(os.path.join(renders_dir, f'{t}_{c}.jpg')).convert('RGB').resize((rw, rh), Image.Resampling.LANCZOS)
            sheet.paste(im, (px, py))
            draw.text((px, py + rh + 8), f'{t} — {c}', fill=(215, 220, 224), font=f_lbl)

    by = 1580
    for idx, tname in enumerate(('terrace_stone', 'paddy_water_mud', 'thatch_cogon')):
        px = 80 + idx * 420
        im = Image.open(os.path.join(tex_dir, tname, f'{tname}_basecolor.jpg')).convert('RGB').resize((360, 360), Image.Resampling.LANCZOS)
        sheet.paste(im, (px, by))
        draw.text((px, by + 370), tname, fill=(215, 220, 224), font=f_lbl)

    pal_x = 1420
    for idx, (k, hx) in enumerate(brief['palette'].items()):
        c, r = idx % 6, idx // 6
        sx, sy = pal_x + c * 390, by + r * 210
        draw.rectangle([sx, sy, sx + 140, sy + 130], fill=hx, outline=(220, 220, 220), width=2)
        draw.text((sx + 152, sy + 40), f'{k}\n{hx}', fill=(225, 225, 228), font=f_lbl)

    out = os.path.join(_KIT, 'stages/terraces/environment_sheet.jpg')
    sheet.save(out, quality=94)
    print('Saved:', out)


# ------------------------------------------------------------------ game GLB export & blend
def _export_glb_root(root, path, decimate_ratio=1.0, keep_extras=True):
    for o in list(bpy.data.objects):
        o.select_set(False)
    objs = [root] + list(root.children)
    for o in objs:
        if not keep_extras and (o.name.startswith('COL_') or o.type == 'EMPTY'):
            continue
        if decimate_ratio < 0.99 and o.type == 'MESH' and not o.name.startswith('COL_'):
            mod = o.modifiers.new('Decimate', 'DECIMATE')
            mod.ratio = decimate_ratio
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.modifier_apply(modifier=mod.name)
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format='GLB',
        use_selection=True,
        export_apply=True,
        export_materials='PLACEHOLDER',
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_extras=True,
    )


def export_glbs():
    glb_dir = os.path.join(_KIT, 'stages/terraces/glb')
    os.makedirs(glb_dir, exist_ok=True)
    brief = json.load(open(os.path.join(_KIT, 'stages/terraces/brief.json')))
    mods = ss.load(os.path.join(_KIT, 'stages/terraces/blockout/modules.json'))

    for mod in mods['modules']:
        name = mod['name']
        for lod, ratio, lean, extras in ((0, 1.0, False, True), (1, 0.45, True, False), (2, 0.14, True, False)):
            _clear_scene()
            root = block(ss.module(mods, name), lean=lean)
            _export_glb_root(root, os.path.join(glb_dir, f'{name}_lod{lod}.glb'), decimate_ratio=ratio, keep_extras=extras)
            print('Exported:', f'{name}_lod{lod}.glb')

    for item in brief['props'] + brief['vehicles']:
        name = item['name']
        _clear_scene()
        root = prop(name, (0, 0, 0))
        _export_glb_root(root, os.path.join(glb_dir, f'prop_{name}.glb'), decimate_ratio=1.0, keep_extras=True)
        print('Exported:', f'prop_{name}.glb')


def save_blend():
    _clear_scene()
    brief = json.load(open(os.path.join(_KIT, 'stages/terraces/brief.json')))
    mods = ss.load(os.path.join(_KIT, 'stages/terraces/blockout/modules.json'))
    for idx, mod in enumerate(mods['modules']):
        c, r = idx % 5, idx // 5
        rt = block(ss.module(mods, mod['name']))
        rt.location = (c * 45.0, r * 45.0, 0.0)
    for idx, item in enumerate(brief['props'] + brief['vehicles']):
        rt = prop(item['name'], (idx * 12.0, -35.0, 0.0))
    bpy.ops.file.make_paths_relative()
    out = os.path.join(_KIT, 'stages/terraces/terraces.blend')
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print('Saved:', out)


def verify_glbs():
    glb_dir = os.path.join(_KIT, 'stages/terraces/glb')
    _clear_scene()
    for idx, gname in enumerate(('landmark_lod0.glb', 'prop_farm_tractor.glb', 'prop_carabao_sled.glb')):
        bpy.ops.import_scene.gltf(filepath=os.path.join(glb_dir, gname))
        for o in bpy.context.selected_objects:
            if o.parent is None:
                o.location = (idx * 40.0, 0.0, 0.0)
    _studio_world()
    _gpu_cycles(32, 1280, 720)
    _add_cam('VerCam', (40.0, -55.0, 26.0), (40.0, 0.0, 3.0), lens=32.0)
    bpy.context.scene.render.image_settings.file_format = 'JPEG'
    bpy.context.scene.render.filepath = os.path.join(_KIT, 'stages/terraces/glb_three.jpg')
    bpy.ops.render.render(write_still=True)

    _clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(glb_dir, 'straight-a_lod0.glb'))
    for o in bpy.context.selected_objects:
        if o.parent is None:
            o.location = (0.0, 0.0, 0.0)
    bpy.ops.import_scene.gltf(filepath=os.path.join(glb_dir, 'crossing-a_lod0.glb'))
    for o in bpy.context.selected_objects:
        if o.parent is None:
            o.location = (0.0, 32.0, 0.0)
    _studio_world()
    _gpu_cycles(32, 1280, 720)
    _add_cam('JointCam', (-4.0, 8.0, 1.7), (2.0, 22.0, 1.2), lens=28.0)
    bpy.context.scene.render.image_settings.file_format = 'JPEG'
    bpy.context.scene.render.filepath = os.path.join(_KIT, 'stages/terraces/joint_check.jpg')
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    cmd = args[0] if args else ''
    if cmd == '--eye-level-straight':
        render_eye_level_straight(args[1])
    elif cmd == '--module-sheet':
        render_module_tiles(args[1])
    elif cmd == '--compose-module-sheet':
        compose_module_sheet(args[1])
    elif cmd == '--prop-sheet':
        render_prop_tiles(args[1])
    elif cmd == '--compose-prop-sheet':
        compose_prop_sheet(args[1])
    elif cmd == '--render-look':
        render_look_views()
    elif cmd == '--compose-env-sheet':
        compose_env_sheet()
    elif cmd == '--export-glbs':
        export_glbs()
    elif cmd == '--save-blend':
        save_blend()
    elif cmd == '--verify-glbs':
        verify_glbs()
