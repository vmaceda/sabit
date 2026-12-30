"""SABIT Laot (stilt village over the open sea): finished blocks, props, vinta/motorboat, looks, and GLB export.

    import sabit_stage as ss, sabit_laot as sl
    mods = ss.load("stages/laot/blockout/modules.json")
    sl.block(ss.module(mods, "straight-a"))
    sl.prop("vinta", (4, 0, 0), turn=0.4)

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
        'driftwood_plank': 2.0,
        'nipa_wall': 1.6,
        'sail_striped': 3.0,
        'barnacle_post': 1.0,
        'dark_timber': 2.0,
        'rusted_yero': 2.0,
        'flood_water': 4.0,
    })
else:
    si = sk = ss = None

LIMIT = 25000

PLANK = 'driftwood_plank'
NIPA = 'nipa_wall'
POST = 'barnacle_post'
SAIL = 'sail_striped'
TIMBER = 'dark_timber'
YERO = 'rusted_yero'
SEA = 'flood_water'
ROPE = 'rope'

TILE = {
    PLANK: 2.0,
    NIPA: 1.6,
    SAIL: 3.0,
    POST: 1.0,
    TIMBER: 2.0,
    YERO: 2.0,
    SEA: 4.0,
}

I3 = np.eye(3)
NIPA_WALL_TINTS = ['#a5834e', '#9c7c48', '#b08e58', '#8f7041']


def lin(h):
    return si.lin(h)


def _rnd(*k):
    return si._rnd(*k)


def _turn_y(a):
    return si._turn_y(a)


def laot_material(name):
    """Creates or returns a Laot PBR material named literally `name`."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name in TILE:
        weather = {PLANK: 0.15, NIPA: 0.10, POST: 0.0, SAIL: 0.05, TIMBER: 0.20, YERO: 0.20, SEA: 0.0}.get(name, 0.15)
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

    if name == ROPE:
        b.inputs['Roughness'].default_value = 0.88
        b.inputs['Metallic'].default_value = 0.0
    elif name == SEA:
        b.inputs['Roughness'].default_value = 0.08
        b.inputs['Metallic'].default_value = 0.0
        b.inputs['IOR'].default_value = 1.333
    return m


class LaotModel(si.Model if si else object):
    """si.Model subclass with prism, cylinder, dome, quad, and Laot material assignment."""

    def quad(self, mat, p0, p1, p2, p3, tint=(1, 1, 1)):
        self.add(mat, [p0, p1, p2, p3], [(0, 1, 2, 3)], tint=tint, uv='wall', smooth=True)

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
            me.materials.append(laot_material(mat))
            o = bpy.data.objects.new(f'{name} {mat}', me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
        return root


# ------------------------------------------------------------------ deck planks, stilt braces, houses
def _plank_deck(m, w, h, d, at, R, lean=False):
    """Lays weathered planks varying +-1.5cm width and +-0.5cm height with visible gaps over the sea."""
    if lean or min(w, d) < 1.2 or h > 0.35:
        m.box(PLANK, w, h, d, at, R, np.ones(3))
        return

    # Lay planks across the shorter span (so walkways have planks running transversely)
    along_z = (d >= w)
    span_len = d if along_z else w
    plank_len = w if along_z else d
    # Sub-beams underneath
    for b_off in (-plank_len * 0.34, 0.0, plank_len * 0.34):
        b_at = at + R @ (np.array([b_off, -h * 0.7, 0.0]) if along_z else np.array([0.0, -h * 0.7, b_off]))
        bw, bd = (0.14, span_len * 0.96) if along_z else (span_len * 0.96, 0.14)
        m.box(TIMBER, bw, 0.14, bd, b_at, R, np.array([0.75, 0.70, 0.65]))

    # Keep triangle budget tight on huge decks by grouping 2-3 planks into ~0.44m strips with 3cm gaps
    step = 0.44 if span_len > 14.0 else 0.30
    n_planks = max(2, int(span_len / step))
    actual_step = span_len / n_planks
    for k in range(n_planks):
        pos = -span_len * 0.5 + (k + 0.5) * actual_step
        rnd = _rnd(at[0] + pos, at[2] - pos, k)
        # Missing edge-only plank segments on walkways (never in middle 2.4 m of road or 1.2 m of path)
        pw = actual_step - 0.025 + (rnd - 0.5) * 0.03
        py_off = (rnd - 0.5) * 0.01  # +-0.5 cm height variation
        tint = np.full(3, 0.90 + 0.18 * rnd)
        if along_z:
            m.box(PLANK, plank_len, h, pw, at + R @ np.array([0.0, py_off, pos]), R, tint)
        else:
            m.box(PLANK, pw, h, plank_len, at + R @ np.array([pos, py_off, 0.0]), R, tint)


def _stilt_post_with_braces(m, at, R, w, h, d, lean=False):
    """Barnacle-crusted timber piling with rope lashing ring and diagonal cross-braces."""
    r = max(0.08, min(w, d) * 0.5)
    m.cylinder(POST, r, r * 0.95, h, at, R, np.ones(3), segs=6 if lean else 10)
    if not lean and h > 1.8:
        # Rope lashing collar just under the deck
        m.cylinder(ROPE, r * 1.18, r * 1.18, 0.14, at + R @ np.array([0.0, h * 0.42, 0.0]), R, lin('#a08f68'), segs=8)


def _nipa_house(m, i, lean=False):
    """Nipa palm-wall stilt house on timber frame with window shutters and small porch."""
    w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    at = np.array([i['x'], i['y'], i['z']], float)
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    tint = lin(NIPA_WALL_TINTS[int(_rnd(i['x'], i['z'], 11) * 47) % len(NIPA_WALL_TINTS)]) / lin('#a5834e')
    m.box(NIPA, w, h, d, at, R, tint)

    if lean or h < 2.2 or min(w, d) < 2.0:
        return

    # Corner & mid timber frame posts + horizontal sill/eave rails
    for sx in (-w * 0.5, 0.0, w * 0.5):
        for sz in (-d * 0.5, d * 0.5):
            m.box(TIMBER, 0.12, h + 0.08, 0.12, at + R @ np.array([sx, 0.0, sz]), R, np.array([0.75, 0.70, 0.65]))
    for sz in (-d * 0.5, d * 0.5):
        m.box(TIMBER, w + 0.12, 0.12, 0.12, at + R @ np.array([0.0, h * 0.48, sz]), R, np.array([0.72, 0.68, 0.62]))
    for sx in (-w * 0.5, w * 0.5):
        m.box(TIMBER, 0.12, 0.12, d + 0.12, at + R @ np.array([sx, h * 0.48, 0.0]), R, np.array([0.72, 0.68, 0.62]))

    # Nipa/timber window shutters & propped-open awnings on exterior faces
    faces = [
        (0.0, d, w * 0.5, abs(i['x'] + w * 0.5)),
        (math.pi, d, w * 0.5, abs(i['x'] - w * 0.5)),
        (math.pi / 2, w, d * 0.5, abs(i['z'] + d * 0.5)),
        (-math.pi / 2, w, d * 0.5, abs(i['z'] - d * 0.5)),
    ]
    for ang, span, half_n, edge_dist in faces:
        if edge_dist > 15.6 or span < 3.0:
            continue
        fR = R @ _turn_y(ang)
        cols = max(1, min(2, int(span / 3.4)))
        step = span / (cols + 0.4)
        for c in range(cols):
            fz = (c - (cols - 1) * 0.5) * step
            # Propped-open nipa window shutter angled outward
            m.box(TIMBER, 0.08, 1.05, 0.95, at + fR @ np.array([half_n + 0.03, 0.15, fz]), fR, np.array([0.55, 0.50, 0.44]))
            m.box(NIPA, 0.55, 0.06, 0.98, at + fR @ np.array([half_n + 0.25, 0.58, fz]), fR @ ss._turn(0.0, 0.0, -0.35), tint * 0.92)


def _laot_roof(m, i, mat_name, lean=False):
    """Overhanging nipa thatch or rusted yero pitched roof with ridge cap."""
    w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    at = np.array([i['x'], i['y'], i['z']], float)
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    if mat_name == 'nipa_roof':
        tint = lin('#7d6238') / lin('#a5834e')
        m.prism(NIPA, w + 0.35, h, d + 0.35, at, R, tint)
        if not lean:
            m.box(NIPA, w + 0.42, 0.12, 0.26, at + R @ np.array([0.0, h * 0.5 + 0.03, 0.0]), R, tint * 0.85)
    else:
        tint = lin('#8b6a55')
        m.prism(YERO, w + 0.25, h, d + 0.25, at, R, tint)
        if not lean:
            m.box(YERO, w + 0.30, 0.10, 0.22, at + R @ np.array([0.0, h * 0.5 + 0.03, 0.0]), R, tint * 0.9)


# ------------------------------------------------------------------ main block builder
def block(data, lean=False):
    """Builds one Laot stilt-village module with planks, barnacle posts, nipa houses, COL_ boxes, and empties."""
    name = data['name']
    role = data.get('role', '')
    m = LaotModel()

    # Track post locations to add diagonal cross-bracing under decks
    posts = []
    for idx, i in enumerate(data.get('items', [])):
        shp, mat = i['shape'], i['material']
        w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
        at = np.array([i['x'], i['y'], i['z']], float)
        R = ss._turn(i['yaw'], i['rx'], i['rz'])

        if mat == 'sea':
            m.box(SEA, w, 0.08, d, np.array([i['x'], -2.44, i['z']]), R, lin('#1f5f86'))
        elif mat == 'driftwood_plank' and shp == 'box':
            _plank_deck(m, w, h, d, at, R, lean=lean)
        elif mat == 'barnacle_post':
            if shp == 'cylinder':
                _stilt_post_with_braces(m, at, R, w, h, d, lean=lean)
                posts.append((i['x'], i['y'], i['z'], h))
            elif shp == 'dome':
                # Reef rocks in edge modules
                m.dome(POST, w * 0.5, h, d * 0.5, at, R, lin('#5e5648'), rings=4 if lean else 6, segs=7 if lean else 11)
            else:
                m.box(POST, w, h, d, at, R, np.ones(3))
        elif mat == 'nipa_wall' and shp == 'box':
            _nipa_house(m, i, lean=lean)
        elif mat in ('nipa_roof', 'yero') and shp == 'prism':
            _laot_roof(m, i, mat, lean=lean)
        elif mat == 'timber':
            m.box(TIMBER, w, h, d, at, R, np.ones(3), bevel=0.01 if min(w, h, d) > 0.15 else 0.0)
        elif mat == 'rope':
            m.box(ROPE, w, h, d, at, R, lin('#a08f68'))
        else:
            if shp == 'cylinder':
                m.cylinder(TIMBER, w * 0.5, i.get('top', w * 0.5) * 0.5, h, at, R, np.ones(3), segs=8)
            else:
                m.box(TIMBER, w, h, d, at, R, np.ones(3))

    # Diagonal cross-braces between adjacent stilt posts under the deck
    if not lean and len(posts) >= 2:
        braced = 0
        for a_idx in range(len(posts)):
            x0, y0, z0, h0 = posts[a_idx]
            if h0 < 2.5 or y0 > 0.0:
                continue
            for b_idx in range(a_idx + 1, len(posts)):
                x1, y1, z1, h1 = posts[b_idx]
                dist = math.hypot(x1 - x0, z1 - z0)
                if 3.2 <= dist <= 6.5 and (abs(x1 - x0) < 0.2 or abs(z1 - z0) < 0.2):
                    mid = np.array([(x0 + x1) * 0.5, -1.15, (z0 + z1) * 0.5])
                    yaw = math.atan2(x1 - x0, z1 - z0)
                    diag = math.hypot(dist, 1.8)
                    m.box(TIMBER, 0.09, 0.09, diag, mid, _turn_y(yaw) @ ss._turn(0.0, 0.34, 0.0), np.array([0.75, 0.70, 0.65]))
                    braced += 1
                    if braced >= 16:
                        break
            if braced >= 16:
                break

    # Landmark: two-level open-middle market stair & upper gallery railings
    if name == 'landmark' and not lean:
        # Timber stair on south-west side of market deck up to 2nd floor
        for st in range(12):
            sy = 0.25 + st * 0.32
            sz = -6.0 + st * 0.42
            m.box(PLANK, 2.2, 0.10, 0.38, np.array([-4.5, sy, sz]), I3, np.ones(3))
        # Upper floor railings around open center
        for rx in (-6.0, 18.0):
            m.box(TIMBER, 0.12, 0.95, 22.0, np.array([rx, 4.4, 0.0]), I3, np.ones(3))

    # Suspended ropes / drying lines from plan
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
                m.cylinder(ROPE, 0.025, 0.025, dist, mid, _turn_y(yaw) @ ss._turn(0.0, pitch + math.pi / 2, 0.0), lin('#a08f68'), segs=5)

    root = m.objects(name)
    root['role'] = role

    # Collision boxes COL_<surface>_<n>
    for idx, s in enumerate(data.get('solids', [])):
        surf = s.get('surface', 'wood')
        if surf not in ('concrete', 'asphalt', 'metal', 'wood', 'glass'):
            surf = 'wood'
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


# ------------------------------------------------------------------ props & boats
PROPS = {
    'water_tank': (1.4, 1.6, 1.4),
    'crate_stack': (1.4, 1.5, 1.2),
    'boat_hull_upturned': (1.2, 0.9, 3.4),
    'plank_stack': (2.6, 1.0, 1.0),
    'fish_basket': (0.8, 0.7, 0.8),
    'clay_jar': (0.7, 0.9, 0.7),
    'drying_rack': (2.2, 1.7, 0.6),
    'bamboo_screen': (1.8, 1.8, 0.15),
    'hanging_fish': (2.4, 0.8, 0.3),
    'hanging_net': (3.0, 2.0, 0.2),
    'seaweed_line': (4.0, 0.6, 0.3),
    'motorboat': (2.0, 1.4, 6.0),
    'vinta': (4.6, 6.0, 7.5),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    """Builds a standalone Laot prop or boat centred on X/Z with base at Z=0."""
    m = LaotModel()
    if name == 'water_tank':
        m.cylinder(YERO, 0.66, 0.66, 1.45, np.array([0.0, 0.72, 0.0]), I3, lin('#58768c'), segs=16)
        m.cylinder(YERO, 0.68, 0.60, 0.12, np.array([0.0, 1.50, 0.0]), I3, lin('#4d687a'), segs=16)

    elif name == 'crate_stack':
        m.box(PLANK, 0.72, 0.68, 0.68, np.array([-0.32, 0.34, -0.22]), I3, np.ones(3), bevel=0.02)
        m.box(PLANK, 0.68, 0.66, 0.64, np.array([0.34, 0.33, 0.24]), _turn_y(0.18), np.array([0.9, 0.88, 0.85]), bevel=0.02)
        m.box(PLANK, 0.66, 0.66, 0.66, np.array([0.0, 1.02, 0.02]), _turn_y(-0.22), np.ones(3), bevel=0.02)

    elif name == 'boat_hull_upturned':
        m.dome(TIMBER, 0.58, 0.85, 1.65, np.array([0.0, 0.02, 0.0]), I3, np.array([0.75, 0.65, 0.55]), rings=5, segs=12)
        m.box(PLANK, 0.10, 0.16, 3.30, np.array([0.0, 0.82, 0.0]), I3, np.ones(3))

    elif name == 'plank_stack':
        for row in range(4):
            for col in (-0.28, 0.0, 0.28):
                m.box(PLANK, 2.52, 0.16, 0.26, np.array([0.0, 0.12 + row * 0.22, col]), _turn_y((row % 2 - 0.5) * 0.04), np.full(3, 0.88 + row * 0.04))

    elif name == 'fish_basket':
        m.cylinder(NIPA, 0.28, 0.38, 0.66, np.array([0.0, 0.33, 0.0]), I3, np.ones(3), segs=12)
        m.cylinder(ROPE, 0.39, 0.39, 0.06, np.array([0.0, 0.66, 0.0]), I3, lin('#a08f68'), segs=12)

    elif name == 'clay_jar':
        m.lathe(NIPA, [(0.16, 0.0), (0.34, 0.36), (0.32, 0.60), (0.20, 0.78), (0.24, 0.88)], 14, tint=lin('#8c5338'), caps=(True, False))

    elif name == 'drying_rack':
        for sx in (-1.02, 1.02):
            m.cylinder(TIMBER, 0.05, 0.04, 1.65, np.array([sx, 0.82, 0.0]), I3, np.ones(3), segs=7)
        for ry in (0.65, 1.15, 1.60):
            m.box(TIMBER, 2.15, 0.06, 0.55, np.array([0.0, ry, 0.0]), I3, np.ones(3))
            m.box(NIPA, 2.05, 0.04, 0.48, np.array([0.0, ry + 0.04, 0.0]), I3, np.ones(3))

    elif name == 'bamboo_screen':
        m.box(NIPA, 1.74, 1.72, 0.08, np.array([0.0, 0.90, 0.0]), I3, np.ones(3))
        for sx in (-0.84, 0.84):
            m.cylinder(TIMBER, 0.04, 0.04, 1.78, np.array([sx, 0.89, 0.0]), I3, np.ones(3), segs=7)

    elif name == 'hanging_fish':
        m.cylinder(ROPE, 0.02, 0.02, 2.35, np.array([0.0, 0.74, 0.0]), ss._turn(0.0, 0.0, math.pi / 2), lin('#a08f68'), segs=6)
        for fx in (-0.85, -0.42, 0.0, 0.45, 0.88):
            m.box(PLANK, 0.14, 0.48, 0.06, np.array([fx, 0.42, 0.0]), _turn_y(0.25), np.array([0.85, 0.88, 0.90]), bevel=0.02)

    elif name == 'hanging_net':
        m.box(ROPE, 2.95, 1.95, 0.06, np.array([0.0, 1.0, 0.0]), I3, lin('#8d8265'))
        m.cylinder(TIMBER, 0.04, 0.04, 2.98, np.array([0.0, 1.96, 0.0]), ss._turn(0.0, 0.0, math.pi / 2), np.ones(3), segs=7)

    elif name == 'seaweed_line':
        m.cylinder(ROPE, 0.02, 0.02, 3.95, np.array([0.0, 0.54, 0.0]), ss._turn(0.0, 0.0, math.pi / 2), lin('#a08f68'), segs=6)
        for sx in np.linspace(-1.6, 1.6, 7):
            m.box(POST, 0.24, 0.42, 0.14, np.array([sx, 0.30, 0.0]), _turn_y(sx), lin('#3f4a35'))

    elif name == 'motorboat':
        # Wooden pumpboat / bangka hull + canopy + outrigger poles
        m.box(PLANK, 1.15, 0.65, 5.85, np.array([0.0, 0.36, 0.0]), I3, np.array([0.9, 0.88, 0.84]), bevel=0.08)
        m.box(TIMBER, 1.10, 0.12, 3.20, np.array([0.0, 1.32, -0.35]), I3, np.ones(3))
        for sx in (-0.52, 0.52):
            for sz in (-1.6, 0.9):
                m.cylinder(TIMBER, 0.03, 0.03, 0.72, np.array([sx, 0.98, sz]), I3, np.ones(3), segs=6)
        # Outrigger cross-beams & floats
        for sz in (-1.2, 1.2):
            m.cylinder(TIMBER, 0.04, 0.04, 1.95, np.array([0.0, 0.42, sz]), ss._turn(0.0, 0.0, math.pi / 2), np.ones(3), segs=6)
        for sx in (-0.95, 0.95):
            m.cylinder(TIMBER, 0.05, 0.04, 4.2, np.array([sx, 0.22, 0.0]), ss._turn(0.0, math.pi / 2, 0.0), np.ones(3), segs=6)

    elif name == 'vinta':
        # Vinta hull + bamboo outriggers (katig) + tilted mast + bright striped sail
        m.box(TIMBER, 1.05, 0.68, 7.35, np.array([0.0, 0.36, 0.0]), I3, np.ones(3), bevel=0.08)
        # Bamboo outrigger booms & floats spanning ~4.5 m wide
        for sz in (-1.5, 1.5):
            m.cylinder(TIMBER, 0.05, 0.05, 4.50, np.array([0.0, 0.45, sz]), ss._turn(0.0, 0.0, math.pi / 2), np.ones(3), segs=7)
        for sx in (-2.22, 2.22):
            m.cylinder(TIMBER, 0.07, 0.05, 5.4, np.array([sx, 0.20, 0.0]), ss._turn(0.0, math.pi / 2, 0.0), np.ones(3), segs=7)
        # Tall bamboo mast & yardarm
        m.cylinder(TIMBER, 0.07, 0.04, 5.65, np.array([0.0, 3.05, 0.2]), I3, np.ones(3), segs=8)
        m.cylinder(TIMBER, 0.05, 0.04, 4.20, np.array([0.0, 4.65, 0.2]), ss._turn(0.0, math.pi / 2, 0.0), np.ones(3), segs=7)
        # Bright striped cotton sail
        m.box(SAIL, 0.08, 3.45, 3.95, np.array([0.0, 3.05, 0.2]), I3, np.ones(3))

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
        bg.inputs['Color'].default_value = (0.40, 0.42, 0.45, 1.0)
        bg.inputs['Strength'].default_value = energy
    bpy.ops.object.light_add(type='SUN', location=(20, -25, 35))
    sun = bpy.context.object
    sun.data.energy = 1.8
    sun.rotation_euler = (Vector((0, 0, 0)) - Vector((20, -25, 35))).to_track_quat('-Z', 'Y').to_euler()
    v = bpy.context.scene.view_settings
    v.view_transform, v.look, v.exposure = 'AgX', 'AgX - Medium High Contrast', 0.0


def render_eye_level_straight(out_path):
    _clear_scene()
    mods = ss.load(os.path.join(_KIT, 'stages/laot/blockout/modules.json'))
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
    mods = ss.load(os.path.join(_KIT, 'stages/laot/blockout/modules.json'))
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
            _add_cam('ModCam', (-18.0, -24.0, 16.0), (0.0, 0.0, -1.0), lens=32.0)
        else:
            _add_cam('ModCam', (-28.0, -34.0, 26.0), (0.0, 0.0, 2.0), lens=34.0)
        bpy.context.scene.render.image_settings.file_format = 'JPEG'
        bpy.context.scene.render.filepath = os.path.join(scratch_dir, f'{name}.jpg')
        bpy.ops.render.render(write_still=True)


def compose_module_sheet(scratch_dir):
    from PIL import Image, ImageDraw, ImageFont
    brief = json.load(open(os.path.join(_KIT, 'stages/laot/brief.json')))
    sheet = Image.new('RGB', (3840, 2160), (28, 32, 36))
    draw = ImageDraw.Draw(sheet)
    f_h1 = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 64) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()
    f_sub = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 30) if os.path.exists(r'C:\Windows\Fonts\arial.ttf') else ImageFont.load_default()
    f_lbl = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 26) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()

    draw.text((80, 44), 'LAOT: SEVENTEEN BLOCKS', fill=(235, 238, 242), font=f_h1)
    draw.text((82, 120), 'Stilt village over the open sea. Three-quarter view with 1.8 m figure for scale.', fill=(170, 178, 188), font=f_sub)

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
        draw.text((px, py + th + 6), lbl, fill=(220, 224, 230), font=f_lbl)

    out = os.path.join(_KIT, 'stages/laot/module_sheet.jpg')
    sheet.save(out, quality=94)
    print('Saved:', out)


def render_prop_tiles(scratch_dir):
    os.makedirs(scratch_dir, exist_ok=True)
    brief = json.load(open(os.path.join(_KIT, 'stages/laot/brief.json')))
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
    brief = json.load(open(os.path.join(_KIT, 'stages/laot/brief.json')))
    all_props = brief['props'] + brief['vehicles']
    sheet = Image.new('RGB', (3840, 2160), (28, 32, 36))
    draw = ImageDraw.Draw(sheet)
    f_h1 = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 64) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()
    f_lbl = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 28) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()

    draw.text((80, 44), 'LAOT: PROPS & BOATS', fill=(235, 238, 242), font=f_h1)
    cols, rows = 5, 3
    tw, th = 680, 520
    ox, oy, gx, gy = 80, 175, 40, 90
    for idx, item in enumerate(all_props):
        c, r = idx % cols, idx // cols
        px, py = ox + c * (tw + gx), oy + r * (th + gy)
        tile = Image.open(os.path.join(scratch_dir, f'{item["name"]}.jpg')).convert('RGB').resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(tile, (px, py))
        w, h, d = item['size_m_w_h_d']
        draw.text((px, py + th + 10), f'{item["name"]} ({w} x {h} x {d} m)', fill=(220, 224, 230), font=f_lbl)

    out = os.path.join(_KIT, 'stages/laot/prop_sheet.jpg')
    sheet.save(out, quality=94)
    print('Saved:', out)


def render_look_views():
    import sabit_look as sl
    brief = json.load(open(os.path.join(_KIT, 'stages/laot/brief.json')))
    mods = ss.load(os.path.join(_KIT, 'stages/laot/blockout/modules.json'))
    renders_dir = os.path.join(_KIT, 'stages/laot/renders')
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

        # Place a bright vinta boat moored near the landmark deck
        prop('vinta', (-22.0, -24.0, -2.4), turn=0.4)

        p = sl.look('laot', time_name)

        # Hide the grass horizon plain (-0.2 m) so open sea reaches the horizon
        hor = bpy.data.objects.get('SABIT Look Horizon')
        if hor:
            hor.hide_render = True
            hor.hide_viewport = True

        # Open sea plane to the horizon via sk.flood() using looks.json water settings
        wcfg = p.get('water', {})
        sk.flood(
            size=3000.0,
            z=-2.4,
            location=(0.0, 0.0),
            cuts=180,
            amplitude=wcfg.get('waves', 0.25) * 0.22,
            wavelength=wcfg.get('wavelength', 7.0),
            murk=wcfg.get('color', '#2b7f9c'),
            foam_at=max(0.35, 0.85 - wcfg.get('foam', 0.4) * 0.35),
        )

        # Subtle warm lanterns under market/porches during squall
        if time_name == 'squall':
            for obj in list(bpy.data.objects):
                if obj.name.startswith('LIGHT_'):
                    ld = bpy.data.lights.new(f'Lamp_{obj.name}', 'POINT')
                    ld.energy = 450.0
                    ld.color = (1.0, 0.72, 0.42)
                    lo = bpy.data.objects.new(f'Lamp_{obj.name}', ld)
                    lo.location = obj.matrix_world.translation
                    bpy.context.scene.collection.objects.link(lo)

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
    brief = json.load(open(os.path.join(_KIT, 'stages/laot/brief.json')))
    renders_dir = os.path.join(_KIT, 'stages/laot/renders')
    tex_dir = os.path.join(_KIT, 'textures')
    sheet = Image.new('RGB', (3840, 2160), (24, 28, 32))
    draw = ImageDraw.Draw(sheet)
    f_h1 = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 60) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()
    f_lbl = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 26) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()

    draw.text((80, 42), 'LAOT: ENVIRONMENT, LOOKS & PALETTE', fill=(235, 238, 242), font=f_h1)
    rw, rh = 1140, 640
    ox, oy, gx, gy = 80, 140, 50, 75
    for ri, t in enumerate(brief['times']):
        for ci, c in enumerate(('wide', 'street', 'roof')):
            px, py = ox + ci * (rw + gx), oy + ri * (rh + gy)
            im = Image.open(os.path.join(renders_dir, f'{t}_{c}.jpg')).convert('RGB').resize((rw, rh), Image.Resampling.LANCZOS)
            sheet.paste(im, (px, py))
            draw.text((px, py + rh + 8), f'{t} — {c}', fill=(215, 220, 226), font=f_lbl)

    by = 1580
    for idx, tname in enumerate(('driftwood_plank', 'nipa_wall', 'barnacle_post')):
        px = 80 + idx * 420
        im = Image.open(os.path.join(tex_dir, tname, f'{tname}_basecolor.jpg')).convert('RGB').resize((360, 360), Image.Resampling.LANCZOS)
        sheet.paste(im, (px, by))
        draw.text((px, by + 370), tname, fill=(215, 220, 226), font=f_lbl)

    pal_x = 1420
    for idx, (k, hx) in enumerate(brief['palette'].items()):
        c, r = idx % 5, idx // 5
        sx, sy = pal_x + c * 460, by + r * 210
        draw.rectangle([sx, sy, sx + 160, sy + 140], fill=hx, outline=(220, 220, 220), width=2)
        draw.text((sx + 175, sy + 45), f'{k}\n{hx}', fill=(225, 225, 228), font=f_lbl)

    out = os.path.join(_KIT, 'stages/laot/environment_sheet.jpg')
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
    glb_dir = os.path.join(_KIT, 'stages/laot/glb')
    os.makedirs(glb_dir, exist_ok=True)
    brief = json.load(open(os.path.join(_KIT, 'stages/laot/brief.json')))
    mods = ss.load(os.path.join(_KIT, 'stages/laot/blockout/modules.json'))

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
    brief = json.load(open(os.path.join(_KIT, 'stages/laot/brief.json')))
    mods = ss.load(os.path.join(_KIT, 'stages/laot/blockout/modules.json'))
    for idx, mod in enumerate(mods['modules']):
        c, r = idx % 5, idx // 5
        rt = block(ss.module(mods, mod['name']))
        rt.location = (c * 45.0, r * 45.0, 0.0)
    for idx, item in enumerate(brief['props'] + brief['vehicles']):
        rt = prop(item['name'], (idx * 12.0, -35.0, 0.0))
    bpy.ops.file.make_paths_relative()
    out = os.path.join(_KIT, 'stages/laot/laot.blend')
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print('Saved:', out)


def verify_glbs():
    glb_dir = os.path.join(_KIT, 'stages/laot/glb')
    _clear_scene()
    for idx, gname in enumerate(('landmark_lod0.glb', 'prop_vinta.glb', 'prop_motorboat.glb')):
        bpy.ops.import_scene.gltf(filepath=os.path.join(glb_dir, gname))
        for o in bpy.context.selected_objects:
            if o.parent is None:
                o.location = (idx * 40.0, 0.0, 0.0)
    _studio_world()
    _gpu_cycles(32, 1280, 720)
    _add_cam('VerCam', (40.0, -55.0, 26.0), (40.0, 0.0, 3.0), lens=32.0)
    bpy.context.scene.render.image_settings.file_format = 'JPEG'
    bpy.context.scene.render.filepath = os.path.join(_KIT, 'stages/laot/glb_three.jpg')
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
    bpy.context.scene.render.filepath = os.path.join(_KIT, 'stages/laot/joint_check.jpg')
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
