"""SABIT stages in Blender, from the game's own plan.

    import sabit_stage as ss
    data = ss.load("stages/intramuros/blockout/stage_2.json")
    root = ss.blockout(data)                       # one stage as plain shapes
    mods = ss.load("stages/intramuros/blockout/modules.json")
    ss.blockout(ss.module(mods, "arcade"))         # one block, centred on the origin
    ss.person((0, -6, 0))                          # 1.8 m, for scale

    ss.build("intramuros", seed=7, time="late_gold")   # a whole stage from the game models and stage.json, sky and all

Make new files with `node blender-kit/blender/export_stage.mjs intramuros <seed> out.json`; `make_plans.py` writes the other seven stages' blocks.
Metres, Z up, north is +Y. The files keep the game's axes (Y up, north is -Z); this module turns them.
"""
import json
import math
import os

import bpy
import numpy as np

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLAY = np.array([0.52, 0.50, 0.47])
# What a shape is for, by game material, so a plain model still reads.
ROLE = {
    'tile': (0.62, 0.30, 0.20), 'grass': (0.30, 0.42, 0.20), 'leaf': (0.27, 0.42, 0.19), 'adobe': (0.60, 0.53, 0.41), 'stoneface': (0.62, 0.57, 0.48),
    'cobble': (0.36, 0.36, 0.37), 'paver': (0.46, 0.45, 0.43), 'wood': (0.33, 0.23, 0.16), 'capiz': (0.74, 0.69, 0.56), 'concrete': (0.55, 0.53, 0.49),
}
PROP = {'barrier': (0.70, 0.55, 0.18), 'crate': (0.55, 0.38, 0.22), 'stall': (0.55, 0.38, 0.22), 'lpg': (0.65, 0.12, 0.10), 'jar': (0.55, 0.30, 0.20),
        'kalesa': (0.50, 0.13, 0.10), 'planter': (0.45, 0.40, 0.33), 'genset': (0.65, 0.12, 0.10)}
VEHICLE = {'jeepney': (2.0, 2.6, 6.0), 'tricycle': (1.9, 1.9, 1.9)}


def load(path):
    return json.load(open(path if os.path.isabs(path) else os.path.join(KIT, path)))


def module(data, name):
    """One block out of a modules file."""
    m = next(m for m in data['modules'] if m['name'] == name)
    return {**m, **{k: data[k] for k in ('footprint', 'vehicle_size', 'colors') if k in data}}


def point(p):
    """Game position to Blender position."""
    return (p['x'], -p['z'], p['y'])


def _turn(yaw, rx=0.0, rz=0.0):
    c, s = math.cos, math.sin
    y = np.array([[c(yaw), 0, s(yaw)], [0, 1, 0], [-s(yaw), 0, c(yaw)]])
    x = np.array([[1, 0, 0], [0, c(rx), -s(rx)], [0, s(rx), c(rx)]])
    z = np.array([[c(rz), -s(rz), 0], [s(rz), c(rz), 0], [0, 0, 1]])
    return y @ x @ z


def _box(w, h, d):
    v = np.array([[x, y, z] for x in (-w / 2, w / 2) for y in (-h / 2, h / 2) for z in (-d / 2, d / 2)])
    return v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def _cylinder(r, top, h, n):
    a = np.arange(n) / n * 2 * math.pi
    ring = lambda q, y: np.stack([np.sin(a) * q, np.full(n, y), np.cos(a) * q], 1)
    f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return np.vstack([ring(r, -h / 2), ring(max(top, 0.001), h / 2)]), f + [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]


def _ball(r, h, n, half):
    rows = 5 if half else 8
    v, f = [], []
    for j in range(rows + 1):
        e = (j / rows) * math.pi / 2 if half else (j / rows - 0.5) * math.pi
        for i in range(n):
            a = i / n * 2 * math.pi
            v.append((math.sin(a) * math.cos(e) * r, math.sin(e) * h, math.cos(a) * math.cos(e) * r))
    for j in range(rows):
        for i in range(n):
            k = (i + 1) % n
            f.append((j * n + i, j * n + k, (j + 1) * n + k, (j + 1) * n + i))
    return np.array(v), f


def shape(i):
    """Corner points and faces of one drawn shape, in its own frame."""
    kind = i['shape']
    if kind == 'cylinder':
        return _cylinder(i['w'], i['top'], i['h'], max(6, min(16, i['sides'])))
    if kind == 'dome':
        return _ball(i['w'], i['h'], 14, True)
    if kind == 'leaves':
        return _ball(i['w'], i['h'], 12, False)
    if kind == 'prism':
        w, h, d = i['w'] / 2, i['h'] / 2, i['d'] / 2
        return np.array([(-w, -h, -d), (-w, -h, d), (-w, h, 0), (w, -h, -d), (w, -h, d), (w, h, 0)]), [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (0, 2, 5, 3)]
    return _box(i['w'], i['h'], i['d'])


class _Mesh:
    def __init__(self):
        self.v, self.f, self.c, self.n = [], [], [], 0

    def add(self, v, f, at, turn, color):
        w = v @ turn.T + np.array(at)
        self.v.append(np.stack([w[:, 0], -w[:, 2], w[:, 1]], 1))
        self.f += [tuple(k + self.n for k in q) for q in f]
        self.c += [color] * len(f)
        self.n += len(v)

    def object(self, name, parent):
        me = bpy.data.meshes.new(name)
        me.from_pydata(np.vstack(self.v).tolist(), [], self.f)
        layer = me.color_attributes.new('Clay', 'FLOAT_COLOR', 'CORNER')
        size = np.array([len(q) for q in self.f])
        layer.data.foreach_set('color', np.repeat(np.array([(*c, 1.0) for c in self.c]), size, 0).ravel())
        me.materials.append(clay())
        me.validate()
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        o.parent = parent
        return o


def clay():
    m = bpy.data.materials.get('SABIT clay')
    if m:
        return m
    m = bpy.data.materials.new('SABIT clay')
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value = 0.85
    a = m.node_tree.nodes.new('ShaderNodeVertexColor')
    a.layer_name = 'Clay'
    m.node_tree.links.new(a.outputs['Color'], b.inputs['Base Color'])
    return m


def _hex(h):
    """'#rrggbb' to linear light."""
    return [(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))]


def blockout(data, name='Blockout', smallest=0.3, far=False, props=True):
    """Plain shapes for a stage or a block. Leaves out anything thinner than `smallest` metres, and the far city unless asked."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    parts, own = {}, data.get('colors', {})
    for n, i in enumerate(data['items']):
        material, _, flag = i['material'].partition('#')
        if (flag == 'nocast' or material.startswith('facade') and i['shape'] == 'box') and not far:
            continue
        if not far and max(abs(i['x']), abs(i['z'])) > 92 and i['w'] < 100:      # trees beyond the wall
            continue
        if sorted((i['w'], i['h'], i['d']))[1] < smallest:
            continue
        c = np.array(_hex(own[material]) if material in own else ROLE.get(material, CLAY)) * 0.9 + CLAY * 0.1
        v, f = shape(i)
        # Walls that share a surface would flicker or go black: each shape is a hair smaller than the last.
        v = v * (1 - 0.004 * (n % 23) / 23 / np.maximum(np.abs(v).max(0), 0.004))
        parts.setdefault(material, _Mesh()).add(v, f, (i['x'], i['y'], i['z']), _turn(i['yaw'], i['rx'], i['rz']), tuple(c))
    if props:
        put = parts.setdefault('props', _Mesh())
        for p in data['props']:
            w, h, d = data['footprint'].get(p['id'], (1, 1, 1))
            put.add(*_box(w, h, d), (p['x'], p['y'] + h / 2, p['z']), _turn(p['yaw']), PROP.get(p['id'], (0.5, 0.4, 0.3)))
        for p in data['vehicles']:
            w, h, d = {**VEHICLE, **data.get('vehicle_size', {})}[p['kind']]
            put.add(*_box(w, h * 0.72, d), (p['x'], h * 0.55, p['z']), _turn(p['yaw']), (0.10, 0.27, 0.50))
    for key, mesh in parts.items():
        if mesh.n:
            mesh.object(f'{name} {key}', root)
    return root


def person(at=(0, 0, 0), color=(0.85, 0.25, 0.05)):
    """A plain figure, 1.8 m tall."""
    m = _Mesh()
    for w, h, d, x, y in ((0.17, 0.85, 0.2, -0.11, 0.425), (0.17, 0.85, 0.2, 0.11, 0.425), (0.46, 0.62, 0.26, 0, 1.16)):
        m.add(*_box(w, h, d), (at[0] + x, at[2] + y, -at[1]), np.eye(3), color)
    m.add(*_ball(0.13, 0.15, 12, False), (at[0], at[2] + 1.65, -at[1]), np.eye(3), color)
    return m.object('Person 1.8 m', None)


# ------------------------------------------------------------------ a stage out of the game models
def _template(path, detail):
    """A .glb as a hidden collection, showing one level of detail. Loaded once, however often it stands in the stage."""
    key = f'SABIT {os.path.relpath(path, KIT)} LOD{detail}'
    c = bpy.data.collections.get(key)
    if c:
        return c
    had = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in had]
    c = bpy.data.collections.new(key)
    for o in new:
        for u in list(o.users_collection):
            u.objects.unlink(o)
        name = o.name.split('.')[0]
        if name.startswith('COL_') or '_LOD' in name and not name.endswith(f'_LOD{detail}'):
            o.hide_render = o.hide_viewport = True
        c.objects.link(o)
        for s in o.material_slots:
            _tinted(s.material)
    return c


def _tinted(m):
    """Colours painted on the mesh multiply the texture, as they do in the game. Blender leaves that link out on import."""
    if not m or not m.use_nodes or m.get('tinted'):
        return
    m['tinted'] = True
    t = m.node_tree
    b = next((n for n in t.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not b or any(n.type in ('VERTEX_COLOR', 'ATTRIBUTE') for n in t.nodes):
        return
    a = t.nodes.new('ShaderNodeVertexColor')
    x = t.nodes.new('ShaderNodeMix')
    x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
    x.inputs[0].default_value = 1.0
    s = b.inputs['Base Color']
    if s.links:
        t.links.new(s.links[0].from_socket, x.inputs[6])
    else:
        x.inputs[6].default_value = s.default_value
    t.links.new(a.outputs[0], x.inputs[7])
    t.links.new(x.outputs[2], s)


def _put(c, name, at, yaw, parent):
    o = bpy.data.objects.new(name, None)
    o.instance_type, o.instance_collection = 'COLLECTION', c
    o.empty_display_size = 0.5
    o.location, o.rotation_euler = (at[0], -at[2], at[1]), (0, 0, yaw)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    return o


def turned(have, need):
    """Quarter turns clockwise that make a block fit, and what has to be closed: (turns, {side: piece}). None when it cannot."""
    close = {'pw': 'stopper_path', 'rw': 'stopper_road', 'rp': 'narrow_road'}
    best = None
    for q in range(4):
        shut = {}
        for k in range(4):
            h, n = have[(k - q) % 4][0], need[k]
            if h != n:
                if h + n not in close:
                    break
                shut[k] = close[h + n]
        else:
            if best is None or len(shut) < len(best[1]):
                best = (q, shut)
    return best


def build(location='intramuros', seed=2, time=None, detail=0, props=True, vehicles=True, sky=True, city=True):
    """One random stage from stages/<location>/stage.json. The same seed gives the same stage as in the game.

    time: a look from looks.json; left out, the seed decides. detail: 0 near, 1 middle, 2 far.
    House colours and doors are those of the shared blocks, so they differ from the game's own one-off houses.
    """
    here = os.path.join(KIT, 'stages', location)
    data = json.load(open(os.path.join(here, 'stage.json')))
    S = data['stages']
    if str(seed) not in S:
        print(f'stage.json holds seeds 1 to {len(S)}: using {(seed - 1) % len(S) + 1} for {seed}')
        seed = (seed - 1) % len(S) + 1
    S = S[str(seed)]
    time = time or S['look'].replace('-', '_')
    lamps = json.load(open(os.path.join(here, 'looks.json')))['times'][time].get('lamps', 0)
    mods = {m['name']: m for m in data['modules']}
    root = bpy.data.objects.new(f'{data["name"]} {seed}', None)
    bpy.context.scene.collection.objects.link(root)
    glb = lambda f: _template(os.path.normpath(os.path.join(here, f)), detail)
    q90 = math.pi / 2
    todo, cars = [(p[0], p[1:4], p[4]) for p in S['props']], [v[:4] for v in S['vehicles']]
    wall, end = ('city_wall', 'city_wall_corner') if 'edge' not in mods else ('edge', 'edge-corner')

    def place(name, x, z, q):
        _put(glb(mods[name]['file']), name, (x, 0, z), -q * q90, root)
        c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][q]
        todo.extend((p[0], (x + p[1] * c - p[3] * s, p[2], z + p[1] * s + p[3] * c), p[4] - q * q90) for p in mods[name]['props'])
        cars.extend((v[0], x + v[1] * c - v[2] * s, z + v[1] * s + v[2] * c, v[3] - q * q90, *v[4:]) for v in mods[name].get('vehicles', []))
        for l in mods[name].get('lights', []) if lamps else []:
            a, b, e = l['at']
            d = bpy.data.lights.new('street light', 'POINT')
            d.color, d.energy, d.shadow_soft_size = l['color'], l['candela'] * 4 * math.pi * lamps, 0.3
            o = bpy.data.objects.new('street light', d)
            o.location = (x + a * c - e * s, -(z + a * s + e * c), b)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root

    mid = lambda i: (i - 2) * data['cell_m']
    place('landmark', (mid(S['gate']) + mid(S['postern'])) / 2, 0, 0 if S['gate'] < S['postern'] else 2)
    for i, (name, need) in enumerate(S['cells']):
        x, z = mid(i % 5), mid(i // 5)
        if name in ('gate', 'postern'):
            continue
        if name not in mods:                                              # a base of its own for each team
            name = 'base-b' if i < 5 else 'base-a'
        fit = turned(list(mods[name]['sockets'].values()), need)
        if fit is None:
            raise ValueError(f'{name} cannot meet {need} at cell {i}')
        place(name, x, z, fit[0])
        for k, shut in fit[1].items():
            _put(glb(f'{shut}.glb'), shut, (x, 0, z), -k * q90, root)
    if city:
        for k in range(4):
            dx, dz = [(0, -1), (1, 0), (0, 1), (-1, 0)][k]
            for i in range(5):
                a = mid(i)
                _put(glb(f'{wall}.glb'), 'city wall', (dx * 84.5 - dz * a, 0, dz * 84.5 + dx * a), -k * q90, root)
            _put(glb(f'{end}.glb'), 'city wall corner', (84.5 * (dx - dz), 0, 84.5 * (dz + dx)), -k * q90, root)
        _put(glb('skyline.glb'), 'skyline', (0, 0, 0), 0, root)
    if props:
        for name, at, yaw in todo:
            _put(glb(f'props/{name}.glb'), name, at, yaw, root)
        for x, z in S['lamps']:
            _put(glb('props/street_lamp.glb'), 'street lamp', (x, 0, z), 0, root)
        if location == 'intramuros':
            import sabit_intramuros as si
            m = si.Model()
            for w in S['wires']:
                si.wire(m, w[:3], w[3:6], w[6], w[7])
            if m.parts:
                m.objects('wires', root)
    if vehicles:
        for v in cars:
            f = next(q['file'] for q in data['vehicles'] if q['name'] == v[0])
            if os.path.exists(os.path.join(here, f)):
                _put(glb(f), v[0], (v[1], v[4] if len(v) > 4 else 0, v[2]), v[3], root)
    if sky:
        import sabit_look as sl
        sl.look(location, time)
    root['seed'], root['time'] = seed, time
    return root
