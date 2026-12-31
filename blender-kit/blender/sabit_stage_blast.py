"""SABIT explosions that belong to a place. Intramuros: a generator cart and a supply truck beside a house of adobe and lime.
Vigan: a tour van beside a brick and whitewash house, and a timber stack in the pottery yard (see `vigan`).
Binondo: a delivery truck beside a wet shophouse, and a barge in the canal (see `binondo`).
Abo: an evacuation bus and a gas tank trailer in the ash (see `abo`).

    import sabit_stage as ss, sabit_intramuros as si, sabit_stage_blast as sp
    si.block(ss.module(ss.load('stages/intramuros/blockout/modules.json'), 'street'))
    sp.intramuros('supply_truck', (-4.7, -5, 0), house=math.pi / 2, start=4, eave=((-7.0, -12, 7.56), (-7.0, 1.8, 7.56)))

`house` is the turn from +Y, anticlockwise, to the wall the blast throws dust off (pi/2 is -X). One call keys everything at 24 frames
a second: fire, lime dust, burning wreck, stone chips, roof tiles that slide off the eave and break, wall scars and the ground mark.
Visual effects only.
"""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

import sabit_blast as sb
import sabit_gear as sg
import sabit_intramuros as si
import sabit_kit as sk
import sabit_vehicles as sv

KIND = {'supply_truck': 'truck', 'genset': 'genset', 'tour_van': 'van', 'timber_stack': 'kiln', 'delivery_truck': 'lorry', 'canal_barge': 'barge', 'bus': 'coach', 'gas_tank_trailer': 'tanker'}
LOOK = {                                                  # the props' own materials, with a burnt twin
    'metal': dict(rough=0.45, metal=0.7), 'lime_plaster': dict(rough=0.42, coat=0.35, grime=0.35), 'dark': dict(rough=0.18, grime=0.1, dark=0.85),
    'rubber': dict(rough=0.8, dark=0.85), 'cloth': dict(rough=0.9, dark=0.9, gone=True), 'glow': dict(rough=0.4, emit=0.3), 'dark_timber': dict(rough=0.75, base='#6b4d33', dark=0.85),
    'glow_red': dict(rough=0.4, emit=0.3), 'viaduct_concrete': dict(rough=0.8),
    'narra_wood': dict(rough=0.65, base='#6e452b', dark=0.85), 'paint': dict(rough=0.40, coat=0.4, grime=0.3), 'clay_roof_tile': dict(rough=0.8),
    'volcanic_ash': dict(rough=0.95, dark=0.9, gone=True),
    'car_paint': dict(rough=0.32, coat=0.9, grime=0.3), 'chrome': dict(rough=0.18, metal=1.0, grime=0.2), 'car_glass': dict(rough=0.08, dark=0.85, gone=True),
}


def _maker(name):
    """The module that builds this prop."""
    if name in si.PROPS:
        return si
    import importlib
    for place in ('vigan', 'binondo', 'abo'):
        m = importlib.import_module(f'sabit_{place}')
        if name in m.PROPS:
            return m
    raise KeyError(name)


def target(name, location=(0, 0, 0), turn=0.0):
    """An Intramuros prop that can burn, with its long side along x and its middle on the origin."""
    sv.INNER = False
    try:
        p = _maker(name).prop(name)
    finally:
        sv.INNER = True
    root = bpy.data.objects.new(f'SABIT {name}', None)
    bpy.context.scene.collection.objects.link(root)
    p.parent = root
    maker = _maker(name)
    m = si.Model() if maker is si else maker.ViganModel() if hasattr(maker, 'ViganModel') else maker.AboModel() if hasattr(maker, 'AboModel') else maker.BinondoModel()   # what shows once the skin is off
    if name == 'supply_truck':
        p.rotation_euler[2] = -math.pi / 2
        for q in range(5):
            m.tube(si.METAL, [(x * 0.97, y - 0.03, -2.45 + q * 0.72) for x, y in ((-1.0, 1.1), (-1.0, 1.68), (-0.98, 2.1), (-0.8, 2.42), (-0.4, 2.56), (0, 2.6), (0.4, 2.56), (0.8, 2.42), (0.98, 2.1), (1.0, 1.68), (1.0, 1.1))], 0.022, 5, (0.05, 0.05, 0.05))
        m.box(si.RUBBER, 1.5, 0.5, 0.45, (0, 1.05, 0.95), tint=(0.03, 0.03, 0.03), bevel=0.05)      # bench seat
        m.box(si.RUBBER, 1.5, 0.55, 0.14, (0, 1.5, 0.75), tint=(0.03, 0.03, 0.03), bevel=0.04)
        m.box(si.METAL, 0.62, 0.55, 0.7, (0, 0.98, 2.0), tint=(0.09, 0.09, 0.09), bevel=0.04)
    elif name == 'tour_van':
        p.rotation_euler[2] = -math.pi / 2
        for q in range(4):
            m.tube(si.METAL, [(x, y, -1.75 + q * 0.85) for x, y in ((-0.93, 0.5), (-0.93, 1.2), (-0.82, 1.78), (0, 1.84), (0.82, 1.78), (0.93, 1.2), (0.93, 0.5))], 0.025, 5, (0.05, 0.05, 0.05))
            m.box(si.RUBBER, 1.45, 0.42, 0.40, (0, 0.72, -1.55 + q * 0.85), tint=(0.03, 0.03, 0.03), bevel=0.05)
            m.box(si.RUBBER, 1.45, 0.60, 0.12, (0, 1.15, -1.75 + q * 0.85), tint=(0.03, 0.03, 0.03), bevel=0.04)
    elif name == 'delivery_truck':
        _tear(p, 'car_paint', (-1.08, -0.93, 0.88), (1.08, 2.80, 2.88), [(1, -0.05), (1, 0.62), (1, 1.35), (1, 2.05), (2, 1.75), (0, 0.1)])
        p.rotation_euler[2] = -math.pi / 2
        for q in range(6):                                                  # the box's ribs, the bench and the engine
            m.tube(si.METAL, [(x, y, -2.55 + q * 0.62) for x, y in ((-0.98, 0.95), (-0.98, 2.76), (0.98, 2.76), (0.98, 0.95), (-0.98, 0.95))], 0.03, 5, (0.05, 0.05, 0.05))
        m.box(si.RUBBER, 1.5, 0.45, 0.45, (0, 1.10, 1.35), tint=(0.03, 0.03, 0.03), bevel=0.05)
        m.box(si.METAL, 0.62, 0.55, 0.7, (0, 0.80, 2.1), tint=(0.09, 0.09, 0.09), bevel=0.04)
    elif name == 'canal_barge':
        _tear(p, 'car_paint', (-1.1, 2.0, 0.85), (1.1, 4.3, 1.6), [(1, 3.1), (0, 0.0)])
        p.rotation_euler[2] = -math.pi / 2
        for q in range(9):                                                  # frames of the hull
            m.box(si.METAL, 3.0, 0.10, 0.08, (0, 0.30, -4.2 + q * 1.05), tint=(0.05, 0.05, 0.05))
    elif name == 'bus':
        _tear(p, 'car_paint', (-1.3, -5.2, 1.3), (1.3, 5.2, 3.1), [(1, y) for y in (-3.6, -1.9, -0.3, 1.3, 2.9)] + [(2, 2.62), (0, 0.0)])
        p.rotation_euler[2] = -math.pi / 2
        for q in range(8):                                                  # hoops of the body, and the seats
            z = -4.75 + q * 1.27
            m.tube(si.METAL, [(x, y, z) for x, y in ((-1.17, 0.6), (-1.17, 1.6), (-1.1, 2.6), (-0.8, 2.94), (0.8, 2.94), (1.1, 2.6), (1.17, 1.6), (1.17, 0.6))], 0.03, 5, (0.05, 0.05, 0.05))
        for q in range(9):
            for s in (-1, 1):
                m.box(si.RUBBER, 0.86, 0.10, 0.40, (s * 0.66, 0.98, -4.3 + q * 0.95), tint=(0.03, 0.03, 0.03), bevel=0.03)
                m.box(si.METAL, 0.86, 0.62, 0.05, (s * 0.66, 1.32, -4.5 + q * 0.95), tint=(0.045, 0.045, 0.045))
        m.box(si.METAL, 2.2, 0.06, 9.9, (0, 0.72, 0), tint=(0.05, 0.05, 0.05))
        m.box(si.METAL, 1.1, 0.6, 0.9, (0, 0.95, -4.6), tint=(0.09, 0.09, 0.09), bevel=0.04)
    elif name == 'gas_tank_trailer':
        _tear(p, 'car_paint', (-1.05, -4.0, 1.5), (1.05, 4.0, 3.1), [(1, y) for y in (-2.2, -0.7, 0.8, 2.3)] + [(2, 2.35), (0, 0.0)])
        p.rotation_euler[2] = -math.pi / 2
        for z in (-3.0, -1.0, 1.0, 3.0):                                    # the rings inside the tank
            a = np.linspace(0, 2 * math.pi, 17)
            m.tube(si.METAL, [(0.92 * math.cos(q), 1.92 + 0.92 * math.sin(q), z) for q in a], 0.04, 5, (0.05, 0.05, 0.05))
    elif name == 'timber_stack':
        pass
    else:
        _panels(p)
        grey, X = (0.10, 0.10, 0.10), np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.]])
        m.box(si.METAL, 0.56, 0.42, 0.36, (-0.30, 0.66, 0), tint=grey, bevel=0.03)
        for q in range(3):
            m.box(si.METAL, 0.13, 0.22, 0.26, (-0.48 + q * 0.18, 0.95, 0), tint=(0.16, 0.15, 0.14), bevel=0.02)
        m.lathe(si.METAL, [(0.10, -0.32), (0.21, -0.28), (0.21, 0.22), (0.14, 0.28)], 14, (0.36, 0.68, 0), X, (0.14, 0.13, 0.12))
        m.lathe(si.METAL, [(0.24, -0.02), (0.24, 0.02)], 12, (-0.66, 0.74, 0), X, (0.05, 0.05, 0.05))
        for a in (-1, 1):
            m.box(si.METAL, 1.45, 0.05, 0.05, (0, 0.42, a * 0.3), tint=(0.03, 0.03, 0.03))
            for x in (-0.70, 0.70):
                m.box(si.METAL, 0.04, 0.72, 0.04, (x, 0.78, a * 0.36), tint=(0.05, 0.05, 0.05))
    if m.parts:
        inner = m.objects(f'{name} insides')
        inner.parent = p
    for o in [p, *p.children_recursive]:
        for s in getattr(o, 'material_slots', ()):
            k = s.material.name.split()[-1].split('.')[0] if s.material else ''
            if k in LOOK:
                s.material = sb._burnable(f'prop {k}', layer='Tint', **LOOK[k])
    root.location, root.rotation_euler = location, (0, 0, turn)
    return root


def _tear(root, end, lo, hi, cuts):
    """Cuts the faces of one part, those inside the box lo to hi in the prop's space, into loose sheets that a blast can throw.
    end is the end of the object's name, cuts the planes as (axis, place)."""
    import bmesh
    for o in root.children_recursive:
        if o.type != 'MESH' or not o.name.split('.')[0].endswith(end):
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        inside = lambda f: all(lo[a] - 0.01 < q.co[a] < hi[a] + 0.01 for q in f.verts for a in range(3))
        for axis, at in cuts:
            f = [q for q in bm.faces if inside(q)]
            n = Vector([float(a == axis) for a in range(3)])
            bmesh.ops.bisect_plane(bm, geom=list({x for q in f for x in (q, *q.edges, *q.verts)}), dist=0.001, plane_co=n * at, plane_no=n)
        cell = lambda f: tuple(sum(f.calc_center_median()[a] > at for a_, at in cuts if a_ == a) for a in range(3)) + (tuple(round(q) for q in f.normal),)
        part = {f: cell(f) for f in bm.faces if inside(f)}
        edges = [e for e in bm.edges if len({part.get(f) for f in e.link_faces}) > 1]
        bmesh.ops.split_edges(bm, edges=edges)
        done = set()
        for f in part:                                                      # 1.5 mm in from every edge, or they are welded again
            for q in f.verts:
                if q in done:
                    continue
                done.add(q)
                near = sum((g.calc_center_median() for g in q.link_faces), Vector()) / len(q.link_faces) - q.co
                q.co += near.normalized() * 0.0015 if near.length > 0.002 else Vector()
        bm.to_mesh(o.data)
        bm.free()


def planks(location=(0, 0, 0), turn=0.0, start=1, length=70, power=1.0, floor=0.0, wall=None, seed=12):
    """A timber stack as loose planks: the top ones are thrown, the bottom ones shift and burn. Returns the planks."""
    import bmesh
    root = target('timber_stack', location, turn)
    bpy.context.view_layer.update()
    rng = np.random.default_rng(seed)
    mid = np.array(location, float) + [0, 0, 0.35]
    made, lying = [], []
    for o in [q for q in root.children_recursive if q.type == 'MESH']:
        me = o.data.copy()
        me.transform(o.matrix_world)
        if any('metal' in s.name for s in me.materials):                   # the straps snap and are gone
            q = bpy.data.objects.new('straps', me)
            bpy.context.scene.collection.objects.link(q)
            _show(q, start - 1000, start + 1)
            continue
        bm = bmesh.new()                                                   # every plank is one closed box
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
        bm.to_mesh(me)
        bm.free()
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        isle = sb._islands(n, np.array([tuple(e.vertices) for e in me.edges]))
        for g in range(isle.max() + 1):
            keep = isle == g
            bm = bmesh.new()
            bm.from_mesh(me)
            bm.verts.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.flatnonzero(~keep)], context='VERTS')
            q = bpy.data.meshes.new('SABIT plank')
            bm.to_mesh(q)
            bm.free()
            for s in me.materials:
                q.materials.append(s)
            v = co[keep]
            c = (v.min(0) + v.max(0)) / 2
            q.transform(Matrix.Translation(-Vector(c.tolist())))
            b = bpy.data.objects.new('plank', q)
            bpy.context.scene.collection.objects.link(b)
            size = float(np.linalg.norm(v.max(0) - v.min(0)))
            up = np.clip((c[2] - location[2]) / 1.0, 0, 1)
            d = (c - mid) / (np.linalg.norm(c - mid) + 0.2) + rng.normal(0, 0.45, 3)
            vel = d * [1, 1, 0] * (0.5 + 6.5 * up) * power + [0, 0, (0.4 + 7.5 * up ** 1.5 * rng.uniform(0.5, 1)) * power]
            axis = rng.normal(size=3) * [1, 1, 0.6]
            at = sb._fly(b, c, vel, axis, rng.uniform(0.6, 1.4) + 4.5 * up, start, start + length, floor, 0.10, wall=wall)
            if size > 0.8:
                rest = np.array(b.location)[:2]                             # later ones come to rest on those already there
                layer = min(3, sum(np.linalg.norm(rest - r) < 1.0 for r in lying))
                lying.append(rest)
                sb._lie(b, v - c, at[1], start + length, (floor(b.location) if callable(floor) else floor) + layer * 0.17)
            for f, burn, heat in ((start, 0.0, 0.0), (start + 5, 0.45, 1.0), (start + length * 0.4, 1.0, 0.9), (start + length, 1.0, 0.45)):
                b['burn'], b['heat'] = burn, heat
                b.keyframe_insert('["burn"]', frame=f)
                b.keyframe_insert('["heat"]', frame=f)
            made.append(b)
    for o in [root, *root.children_recursive]:
        bpy.data.objects.remove(o)
    return made


def _panels(root):
    """Lets the sheet-metal sides of a casing come off one by one."""
    import bmesh
    for o in [root, *root.children_recursive]:
        if o.type != 'MESH' or 'lime_plaster' not in ' '.join(x.name for x in o.data.materials if x):
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
        bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.6])
        done = set()
        for v in list(bm.verts):
            if v in done:
                continue
            part, queue = [], [v]
            done.add(v)
            while queue:
                a = queue.pop()
                part.append(a)
                for e in a.link_edges:
                    w = e.other_vert(a)
                    if w not in done:
                        done.add(w)
                        queue.append(w)
            c = sum((a.co for a in part), Vector()) / len(part)
            for a in part:
                a.co = c + (a.co - c) * 0.997
        bm.to_mesh(o.data)
        bm.free()


# ------------------------------------------------------------------ loose pieces
def _mesh(name, v, f, mat, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, p)) for p in v], [], [tuple(map(int, q)) for q in f])
    me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons))
    me.materials.append(mat)
    me.update()
    return me


def _tile(a0=0.0, a1=math.pi, z0=0.0, z1=1.0, seed=None):
    """A half-round clay tile 42 cm long, 21 cm wide and 14 mm thick, or a piece of one."""
    r, n = 0.105, 7
    rng = np.random.default_rng(seed)
    A = np.linspace(a0, a1, n)
    ends = [np.full(n, z0) + (rng.uniform(-0.09, 0.09, n) if seed is not None else 0), np.full(n, z1) + (rng.uniform(-0.09, 0.09, n) if seed is not None else 0)]
    v = [(math.cos(a) * q, (e[i] - 0.5) * 0.42, math.sin(a) * q * 0.72) for q in (r, r - 0.014) for e in ends for i, a in enumerate(A)]
    k = lambda s, e, i: (s * 2 + e) * n + i
    f = []
    for i in range(n - 1):
        f += [(k(0, 0, i), k(0, 0, i + 1), k(0, 1, i + 1), k(0, 1, i)), (k(1, 0, i), k(1, 1, i), k(1, 1, i + 1), k(1, 0, i + 1)),
              (k(0, 0, i), k(1, 0, i), k(1, 0, i + 1), k(0, 0, i + 1)), (k(0, 1, i), k(0, 1, i + 1), k(1, 1, i + 1), k(1, 1, i))]
    f += [(k(0, 0, 0), k(0, 1, 0), k(1, 1, 0), k(1, 0, 0)), (k(0, 0, n - 1), k(1, 0, n - 1), k(1, 1, n - 1), k(0, 1, n - 1))]
    return v, f


def _show(o, a, b=None):
    for f, off in ((a - 1, True), (a, False)) + (((b, True),) if b else ()):
        o.hide_render = off
        o.keyframe_insert('hide_render', frame=int(f))


def tiles(a, b, slope=27.5, start=1, rows=4, power=1.0, floor=0.0, centre=None, length=80, seed=1, wall=None):
    """Clay tiles that come loose along the eave from a to b, slide down, drop and break. The roof rises to the left of a to b.

    slope is in degrees. Bare boards show where they lay. Returns the collection."""
    rng = np.random.default_rng(seed)
    a, b = np.array(a, float), np.array(b, float)
    along = (b - a) / np.linalg.norm(b - a)
    out = np.array([along[1], -along[0], 0.0])                                # away from the house
    s = math.radians(slope)
    down = out * math.cos(s) - np.array([0, 0, math.sin(s)])
    up = np.cross(along, down)
    up = up if up[2] > 0 else -up
    clay, boards = sg.skin('clay_roof_tile', scale=3.0), sg.skin('dark_timber')
    whole = _mesh('SABIT roof tile', *_tile(), clay)
    bits = [_mesh(f'SABIT tile piece {i}', *_tile(*q, seed=i), clay) for i, q in enumerate(((0, 1.7, 0, 0.55), (1.4, 3.14, 0, 0.7), (0.2, 3.0, 0.5, 1), (0.9, 2.4, 0.2, 0.7)))]
    patch = _mesh('SABIT bare boards', [(-0.112, -0.205, 0), (0.112, -0.205, 0), (0.112, 0.205, 0), (-0.112, 0.205, 0)], [(0, 1, 2, 3)], boards)
    col = bpy.data.collections.new('SABIT roof tiles')
    bpy.context.scene.collection.children.link(col)
    R = Matrix((along, -down, up)).transposed()                              # tile x along the eave, y up the slope
    if R.determinant() < 0:
        R = Matrix((-along, -down, up)).transposed()
    pitch, step = 2 / 9, 0.40
    n = int(np.linalg.norm(b - a) / pitch)
    mid = (a + b) / 2 if centre is None else np.array(centre, float)
    fps = bpy.context.scene.render.fps
    wob = rng.normal(size=3)
    for c in range(n):
        p0 = a + along * (c + 0.5) * pitch
        far = abs((p0 - mid) @ along) / (np.linalg.norm(b - a) / 2)
        depth = rows * power * (1.15 - far ** 2 * 1.1) + math.sin(c * 0.9 + wob[0]) * 0.7 + math.sin(c * 2.3 + wob[1]) * 0.6
        for r in range(int(max(0, round(depth)))):
            home = p0 - down * (0.22 + r * step) + up * 0.075
            o = bpy.data.objects.new('roof tile', whole)
            col.objects.link(o)
            o.rotation_mode = 'QUATERNION'
            o.rotation_quaternion = (R @ Matrix.Rotation(rng.normal(0, 0.03), 3, 'Z')).to_quaternion()
            q = bpy.data.objects.new('bare boards', patch)
            col.objects.link(q)
            q.rotation_mode = 'QUATERNION'
            q.rotation_quaternion = R.to_quaternion()
            q.location = Vector(home + up * 0.030)
            t0 = start + 3 + far * 8 + r * 3.5 + rng.uniform(0, 9)
            _show(q, t0 + 4)
            # Slide: gravity along the slope less rubbing, after a kick from below.
            pull = max(0.8, 9.81 * (math.sin(s) - rng.uniform(0.12, 0.34) * math.cos(s)))
            run, v = 0.22 + r * step, rng.uniform(0.2, 1.3) * power
            drift = rng.normal(0, 0.10)
            o.location = Vector(home)
            o.keyframe_insert('location', frame=start)
            o.keyframe_insert('location', frame=t0)
            o.keyframe_insert('rotation_quaternion', frame=t0)
            T = (-v + math.sqrt(v * v + 2 * pull * run)) / pull
            m = max(2, int(T * fps / 3))
            for j in range(1, m + 1):
                u = T * j / m
                hop = 0.05 * math.sin(math.pi * j / m) * (1 + r * 0.4)
                o.location = Vector(home + down * (v * u + pull * u * u / 2) + along * drift * u + up * (hop + 0.045 * j / m))
                o.keyframe_insert('location', frame=t0 + u * fps)
            leave = t0 + T * fps
            o.keyframe_insert('rotation_quaternion', frame=leave)
            e = np.array(o.location)
            speed = v + pull * T
            end = start + length
            if leave > end - 4:
                sb._linear(o)
                continue
            at, when, _ = _fall(o, e, down * speed + along * drift, along + rng.normal(0, 0.35, 3), rng.uniform(2, 5), leave, end, floor, 0.05, wall)
            if rng.random() < 0.72 and when < end:                          # breaks where it lands
                _show(o, start, when)
                for k in rng.permutation(4)[:3]:
                    g = bpy.data.objects.new('tile piece', bits[k])
                    col.objects.link(g)
                    g.rotation_mode = 'QUATERNION'
                    g.rotation_quaternion = o.rotation_quaternion
                    ang = rng.uniform(0, math.tau)
                    sb._fly(g, np.array(at) + rng.normal(0, 0.04, 3) * [1, 1, 0], (math.cos(ang) * rng.uniform(0.6, 2.4), math.sin(ang) * rng.uniform(0.6, 2.4), rng.uniform(0.8, 2.6)),
                            rng.normal(size=3), rng.uniform(4, 14), when, min(when + 26, end), floor, 0.025, wall=wall)
                    _show(g, when)
    return col


def _fall(o, p, v, axis, spin, start, end, floor, size, wall):
    o.location = Vector(p)
    return sb._fly(o, p, v, axis, spin, math.floor(start), end, floor, size, 0.05, wall=wall)


def chips(origin, out, start=1, count=170, speed=12.0, reach=5.0, floor=0.0, length=60, seed=4, wall=None, top=6.5, sets=('adobe_block', 'lime_plaster', 'viaduct_concrete')):
    """Splinters of adobe, lime and loose cobbles. origin is the wall point nearest the blast; out points away from the wall."""
    rng = np.random.default_rng(seed)
    stone, lime, cobble = (sg.skin(q, scale=2.0) for q in sets)
    shapes = []
    for i in range(9):
        q = rng.normal(size=(9, 3))
        q = q / np.linalg.norm(q, axis=1)[:, None] * rng.uniform(0.7, 1.15, (9, 1)) * [1.2, 0.9, 0.35 if i % 3 == 1 else 0.7]
        import bmesh
        bm = bmesh.new()
        for w in q:
            bm.verts.new(w)
        bmesh.ops.convex_hull(bm, input=bm.verts)
        me = bpy.data.meshes.new(f'SABIT chip {i}')
        bm.to_mesh(me)
        bm.free()
        me.materials.append((stone, lime, cobble)[i % 3])
        shapes.append(me)
    col = bpy.data.collections.new('SABIT stone chips')
    bpy.context.scene.collection.children.link(col)
    o0, n = np.array(origin, float), np.array(out, float)
    n /= np.linalg.norm(n)
    side = np.array([-n[1], n[0], 0.0])
    for i in range(count):
        k = i % 9
        size = rng.uniform(0.012, 0.045) * (3.0 if rng.random() < 0.10 else 1)
        o = bpy.data.objects.new('stone chip', shapes[k])
        col.objects.link(o)
        o.scale = (size,) * 3
        r = abs(rng.normal(0, 0.42)) * reach
        a = rng.uniform(0, math.tau)
        fade = math.exp(-r / reach)
        if k % 3 == 2:                                                       # a cobble, out of the road
            p = o0 + n * rng.uniform(1.4, 4.2) + side * rng.normal(0, 1.4)
            p[2] = o0[2] + 0.05
            v = n * rng.normal(0.8, 2.5) + side * rng.normal(0, 3.5) + np.array([0, 0, rng.uniform(3, 8)])
            size = o.scale[0] * 1.5
            o.scale = (size,) * 3
        else:
            p = o0 + side * math.cos(a) * r + np.array([0, 0, min(top, abs(1.2 + math.sin(a) * r))]) + n * 0.12
            v = (n * rng.uniform(0.3, 1.0) + side * (math.cos(a) * 0.35 + rng.normal(0, 0.22)) + np.array([0, 0, rng.uniform(-0.1, 0.5)])) * speed * fade
        s = start + int(1 + r * 1.1)
        sb._fly(o, p, v, rng.normal(size=3), rng.uniform(5, 25), s, start + length, floor, size * 0.5, 0.25, wall=wall)
        _show(o, s)
    return col


def scars(origin, out, start=1, count=60, reach=6.5, seed=6, top=6.0):
    """Fresh stone where the lime has gone: decals dropped on whatever wall is really there."""
    rng = np.random.default_rng(seed)
    d = os.path.join(sk.TEX, 'wall_spall_decal')
    mat, g, b, _ = sk._material('SABIT wall spall')
    uv = g.node('ShaderNodeTexCoord').outputs['UV']
    im = lambda m, e, c=False: g.node('ShaderNodeTexImage', {'image': sk._image('wall_spall_decal', m, e, c), 'extension': 'CLIP'}, Vector=uv)
    t = im('basecolor_alpha', 'png', True)
    g.feed(b, 'Base Color', g.mix(t.outputs[0], (0.72, 0.63, 0.46, 1), 0.45))         # fresh stone is paler than the old face
    g.feed(b, 'Alpha', t.outputs[1])
    g.feed(b, 'Roughness', 0.92)
    g.feed(b, 'Normal', g.node('ShaderNodeNormalMap', Color=im('normal_gl', 'png').outputs[0], Strength=1.3).outputs[0])
    dg = bpy.context.evaluated_depsgraph_get()
    n = Vector(out).normalized()
    side = Vector((-n.y, n.x, 0))
    made = []
    for i in range(count):
        r = abs(rng.normal(0, 0.45)) * reach
        a = rng.uniform(0, math.tau)
        z = abs(1.3 + math.sin(a) * r)
        if z > top:
            continue
        p = Vector(origin) + side * math.cos(a) * r + Vector((0, 0, z)) + n * 1.6
        hit, at, nn, _, ob, _ = bpy.context.scene.ray_cast(dg, p, -n)
        if not hit or nn.dot(n) < 0.95 or (at - p).length > 2.6:
            continue
        w = rng.uniform(0.25, 0.85) * max(0.4, 1.3 - 0.6 * r / reach)
        turn = rng.uniform(0, math.tau)
        q = [at + n * 0.006 + (side * math.cos(turn + k * math.pi / 2 + math.pi / 4) + Vector((0, 0, 1)) * math.sin(turn + k * math.pi / 2 + math.pi / 4)) * w * 0.7071 for k in range(4)]
        # Only where all four corners lie on the same face, so nothing hangs over an edge.
        ok = all((lambda h: h[0] and abs((h[1] - at).dot(n)) < 0.03)(bpy.context.scene.ray_cast(dg, c + n * 0.5, -n)) for c in q)
        if not ok:
            continue
        me = _mesh('SABIT wall scar', q, [(0, 1, 2, 3)], mat)
        u = me.uv_layers.new(name='UVMap')
        for k, c in enumerate(((1, 1), (0, 1), (0, 0), (1, 0))):
            u.data[k].uv = c
        o = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(o)
        _show(o, start + 2 + int(r))
        made.append(o)
    return made


# ------------------------------------------------------------------ the whole event
def intramuros(name='supply_truck', location=(0, 0, 0), house=0.0, start=1, eave=None, slope=27.5, floor=None, wall=None, front=True):
    """Blows up a generator cart or supply truck beside a house. eave is the roof edge as (from, to), or None for no tiles."""
    kind = KIND[name]
    K = sb.KINDS[kind]
    wall = wall or K['wall']
    loc = Vector(location)
    ground = floor if floor is not None else loc.z
    flat = min(ground(np.array(loc)), loc.z) if callable(ground) else ground
    out = Vector((math.sin(house), -math.cos(house), 0))                     # away from the wall
    # Put the scars on first, while the wall is still in plain view.
    foot = loc - out * wall
    big = kind == 'truck'
    made = {'scars': scars((foot.x, foot.y, flat), out, start, 34 if big else 16, 4.6 if big else 2.4)}
    t = target(name, loc, house)
    made['target'] = t
    made.update(sb.explosion(kind, loc, start, t, floor=flat, wall=wall, front=front, decal='cobble_crater_decal'))
    side = (-out.x, -out.y, 0, (-out).dot(foot))
    made['chips'] = chips((foot.x, foot.y, flat), out, start, 230 if big else 120, 12.0 if big else 8.5, 5.0 if big else 2.6, ground, K['frames'] - 6, wall=side)
    if eave:
        made['tiles'] = tiles(*eave, slope=slope, start=start, rows=4 if big else 2, floor=ground, length=K['frames'], centre=(foot.x, foot.y, 0), wall=side)
    return made


# ------------------------------------------------------------------ Vigan
def shutters(spots, out, blast, start=1, power=1.0, floor=0.0, length=80, seed=8, wall=None):
    """Louvred narra shutters, hung at `spots` on the wall, that are torn off and tumble into the street."""
    rng = np.random.default_rng(seed)
    n = np.array(out, float)
    n /= np.linalg.norm(n)
    m = si.Model()
    w, h, wood = 0.66, 1.76, np.array([0.80, 0.72, 0.66])
    for x in (-1, 1):
        m.box('narra_wood', 0.07, h, 0.045, (x * (w - 0.07) / 2, 0, 0), tint=wood, bevel=0.006)
    for y in (-h / 2 + 0.05, 0, h / 2 - 0.05):
        m.box('narra_wood', w - 0.14, 0.10, 0.04, (0, y, 0), tint=wood)
    tilt = np.array([[1, 0, 0], [0, math.cos(0.6), -math.sin(0.6)], [0, math.sin(0.6), math.cos(0.6)]])
    for k in range(20):
        y = -h / 2 + 0.14 + k * (h - 0.28) / 19
        if abs(y) > 0.06:
            m.box('narra_wood', w - 0.14, 0.062, 0.012, (0, y, 0), tilt, wood * (0.85 + 0.03 * (k % 6)))
    first = m.objects('SABIT shutter')
    me = first.children[0].data
    me.materials.clear()
    me.materials.append(sg.skin('narra_wood', scale=1.6))
    bpy.data.objects.remove(first.children[0])
    bpy.data.objects.remove(first)
    col = bpy.data.collections.new('SABIT shutters')
    bpy.context.scene.collection.children.link(col)
    face = Matrix.Rotation(math.atan2(-n[0], n[1]) + math.pi, 4, 'Z').to_quaternion()
    b = np.array(blast, float)
    for p in spots:
        p = np.array(p, float)
        o = bpy.data.objects.new('shutter', me)
        col.objects.link(o)
        o.rotation_mode = 'QUATERNION'
        o.rotation_quaternion = face
        o.location = Vector(p)
        o.keyframe_insert('location', frame=start)
        o.keyframe_insert('rotation_quaternion', frame=start)
        d = p - b
        far = np.linalg.norm(d)
        d[2] = 0
        side = d - n * (d @ n)
        v = (n * rng.uniform(2.8, 5.0) + side / max(far, 1) * rng.uniform(2.5, 5.0) + np.array([0, 0, rng.uniform(1.5, 4.0)])) * power * 5.5 / max(4.5, far)
        sb._fly(o, p, v, rng.normal(size=3), rng.uniform(3, 7), int(start + 1 + far * 0.35), start + length, floor, 0.05, 0.25, wall=wall)
    return col


def jars(spots, blast, start=1, floor=0.0, length=60, seed=9, wall=None):
    """Burnay jars that burst into curved shards. They stand at `spots` until the blast reaches them."""
    import sabit_vigan as sv
    rng = np.random.default_rng(seed)
    clay = _skin_clay()
    shapes = []
    for i in range(8):                                                     # pieces of a round wall 14 mm thick
        a, u = rng.uniform(0.5, 1.1), rng.uniform(0.35, 0.8)
        n = 5
        A, r = np.linspace(-a / 2, a / 2, n), 0.33
        edge = [(-u / 2 + rng.uniform(-0.08, 0.08, n), u / 2 + rng.uniform(-0.08, 0.08, n))][0]
        v = [(math.cos(t) * q - r, math.sin(t) * q, edge[e][j] * 0.42) for q in (r, r - 0.014) for e in (0, 1) for j, t in enumerate(A)]
        k = lambda s, e, j: (s * 2 + e) * n + j
        f = []
        for j in range(n - 1):
            f += [(k(0, 0, j), k(0, 0, j + 1), k(0, 1, j + 1), k(0, 1, j)), (k(1, 0, j), k(1, 1, j), k(1, 1, j + 1), k(1, 0, j + 1)), (k(0, 0, j), k(1, 0, j), k(1, 0, j + 1), k(0, 0, j + 1)), (k(0, 1, j), k(0, 1, j + 1), k(1, 1, j + 1), k(1, 1, j))]
        f += [(k(0, 0, 0), k(0, 1, 0), k(1, 1, 0), k(1, 0, 0)), (k(0, 0, n - 1), k(1, 0, n - 1), k(1, 1, n - 1), k(0, 1, n - 1))]
        shapes.append(_mesh(f'SABIT jar shard {i}', v, f, clay))
    col = bpy.data.collections.new('SABIT jar shards')
    bpy.context.scene.collection.children.link(col)
    b = np.array(blast, float)
    for p in spots:
        p = np.array(p, float)
        r = sv.prop('burnay_jar', tuple(p), rng.uniform(0, 6))
        far = np.linalg.norm(p[:2] - b[:2])
        when = int(start + 1 + far * 0.6)
        for o in r.children_recursive:
            _show(o, start - 1000, when)
        away = np.array([*(p[:2] - b[:2]), 0]) / max(far, 0.1)
        for k in range(26):
            o = bpy.data.objects.new('jar shard', shapes[k % 8])
            col.objects.link(o)
            o.scale = (rng.uniform(0.45, 1.1),) * 3
            a, y = rng.uniform(0, math.tau), rng.uniform(0.1, 0.95)
            d = np.array([math.cos(a), math.sin(a), 0])
            o.rotation_mode = 'QUATERNION'
            o.rotation_quaternion = Matrix.Rotation(a, 4, 'Z').to_quaternion()
            v = (away * rng.uniform(2, 6.5) + d * rng.uniform(0.8, 3.0) + np.array([0, 0, rng.uniform(0.8, 4.5)])) * 4 / max(3.0, far + 1)
            sb._fly(o, p + d * 0.32 * (1 - abs(y - 0.55)) + [0, 0, y], v, rng.normal(size=3), rng.uniform(4, 16), when, start + length, floor, 0.03, 0.2, wall=wall)
            _show(o, when)
    return col


def _skin_clay():
    mat, g, b, _ = sk._material('SABIT burnay clay')
    p = g.node('ShaderNodeTexCoord').outputs['Object']
    g.feed(b, 'Base Color', g.mix(sk.lin('#4a2a1d'), sk.lin('#7a4630'), g.noise(p, 9.0, 6.0, 0.6)))
    g.feed(b, 'Roughness', 0.55)
    return mat


def vigan(name='tour_van', location=(0, 0, 0), house=0.0, start=1, eave=None, slope=27.8, floor=None, wall=None, front=True, hang=(), pots=()):
    """Blows up the tour van or a timber stack in Vigan. hang lists where shutters hang on the wall, pots where burnay jars stand."""
    kind = KIND[name]
    K = sb.KINDS[kind]
    wall = wall or K['wall']
    loc = Vector(location)
    ground = floor if floor is not None else loc.z
    flat = min(ground(np.array(loc)), loc.z) if callable(ground) else ground
    out = Vector((math.sin(house), -math.cos(house), 0))
    foot = loc - out * wall
    big = kind == 'van'
    side = (-out.x, -out.y, 0, (-out).dot(foot))
    t = target(name, loc, house) if big else None
    made = {'target': t if big else planks(loc, house, start, K['frames'], 1.0, ground, side)}
    made.update(sb.explosion(kind, loc, start, t, power=0.8, floor=flat, wall=wall, front=front, decal='cobble_crater_decal', turn=house))
    made['chips'] = chips((foot.x, foot.y, flat), out, start, 230 if big else 260, 12.0 if big else 8.5, 5.0 if big else 2.8, ground, K['frames'] - 6, wall=side,
                          sets=('vigan_brick', 'whitewash_peeling', 'viaduct_concrete') if big else ('vigan_brick', 'vigan_brick', 'viaduct_concrete'))
    if hang:
        made['shutters'] = shutters(hang, out, loc + Vector((0, 0, 1)), start, 1.0, ground, K['frames'], wall=side)
    if len(pots):
        made['jars'] = jars(pots, loc, start, ground, K['frames'] - 4, wall=side)
    if eave:
        made['tiles'] = tiles(*eave, slope=slope, start=start, rows=4 if big else 2, floor=ground, length=K['frames'], centre=(foot.x, foot.y, 0) if big else (loc.x, loc.y, 0), wall=side)
    return made


def swing(lanterns, blast, start=1, length=90, seed=3):
    """Hanging things kick away from the blast and swing back, slower each time. Each turns about its own top line (its local x)."""
    rng = np.random.default_rng(seed)
    for o in lanterns:
        o.rotation_mode = 'XYZ'
        turn = o.rotation_euler[2]
        d = o.matrix_world.translation - Vector(blast)
        push = -math.sin(turn) * d.x + math.cos(turn) * d.y                 # along its local y
        far = max(d.length, 2.0)
        late, size, period = d.length / 60.0, min(1.25, 7.0 / far) * (1 if push >= 0 else -1), rng.uniform(1.25, 1.6)
        for f in range(0, length + 1, 2):
            s = max(0.0, f / 24 - late)
            o.rotation_euler[0] = size * math.exp(-0.75 * s) * math.sin(math.tau * s / period) + 0.02 * math.sin(0.11 * f + turn)
            o.keyframe_insert('rotation_euler', index=0, frame=start + f)
        sb._linear(o)


def drips(line, start=1, count=140, length=60, floor=0.0, out=(1, 0, 0), seed=5, up=(-0.4, 2.2), spread=0.5, size=0.010, wait=7, foam=0.0):
    """Rainwater shaken off an awning: line is its outer edge, (a, b). Falls as streaks and is gone when it lands."""
    rng = np.random.default_rng(seed)
    a, b, out = Vector(line[0]), Vector(line[1]), Vector(out)
    mat = bpy.data.materials.get(f'SABIT drip {foam}') or bpy.data.materials.new(f'SABIT drip {foam}')
    mat.use_nodes = True
    n = next(q for q in mat.node_tree.nodes if q.type == 'BSDF_PRINCIPLED')
    n.inputs['Base Color'].default_value, n.inputs['Roughness'].default_value, n.inputs['Transmission Weight'].default_value, n.inputs['IOR'].default_value = (0.9, 0.95, 1, 1), 0.02 + 0.4 * foam, 1.0 - foam, 1.33
    v, f = [], []
    for y, r in ((-1.0, 0.0), (-0.7, 0.7), (0.1, 1.0), (0.8, 0.7), (1.2, 0.0)):
        v += [(math.cos(q * math.tau / 6) * r, math.sin(q * math.tau / 6) * r, y) for q in range(6)]
    f = [(j * 6 + q, j * 6 + (q + 1) % 6, j * 6 + 6 + (q + 1) % 6, j * 6 + 6 + q) for j in range(4) for q in range(6)]
    drop = _mesh('SABIT drip', v, f, mat, True)
    made = []
    for i in range(count):
        o = bpy.data.objects.new('SABIT drip', drop)
        bpy.context.scene.collection.objects.link(o)
        p = a.lerp(b, rng.random()) - out * rng.uniform(0, 0.5)
        vel = out * rng.uniform(0.3, 3.2) + Vector((*rng.normal(0, spread, 2), rng.uniform(*up)))
        go = start + 2 + int(rng.exponential(wait))
        o.scale = (size * min(3.5, rng.lognormal(0, 0.55)),) * 3
        _show(o, go)
        for k in range(0, length, 2):
            s = k / 24
            q = p + vel * s + Vector((0, 0, -4.905 * s * s))
            o.location = q
            o.keyframe_insert('location', frame=go + k)
            if q.z < floor:
                o.hide_render = o.hide_viewport = True
                o.keyframe_insert('hide_render', frame=go + k)
                break
        sb._linear(o)
        made.append(o)
    return made


def binondo(name='delivery_truck', location=(0, 0, 0), house=0.0, start=1, floor=None, wall=None, front=True, awning=None, lanterns=(), water=None):
    """Blows up the delivery truck beside a shophouse, or the barge in the canal.
    awning is the outer edge its rain falls from, lanterns the hanging strings that swing, water the canal, from sk.flood()."""
    kind = KIND[name]
    K = sb.KINDS[kind]
    loc = Vector(location)
    ground = floor if floor is not None else loc.z
    flat = min(ground(np.array(loc)), loc.z) if callable(ground) else ground
    t = target(name, loc, house)
    made = {'target': t}
    if name == 'canal_barge':
        made.update(sb.explosion(kind, loc, start, t, power=0.9, floor=flat, front=front, turn=house))
        if water is not None:                                               # the ring runs down the canal, and spray goes up round the hull
            sb.ripple(water, loc, start, height=0.42, speed=6.0, wavelength=2.4)
        c, s = math.cos(house + math.pi / 2), math.sin(house + math.pi / 2)
        made['spray'] = [q for e in (-1, 1) for q in drips(((loc.x - 4.5 * s - e * 1.8 * c, loc.y + 4.5 * c - e * 1.8 * s, loc.z + 0.1), (loc.x + 4.5 * s - e * 1.8 * c, loc.y - 4.5 * c - e * 1.8 * s, loc.z + 0.1)),
                                                           start, 1100, 70, loc.z, (-e * c, -e * s, 0), 6 + e, (3.0, 11.5), 1.3, 0.016, 2, 0.6)]
    else:
        wall = wall or K['wall']
        out = Vector((math.sin(house), -math.cos(house), 0))
        foot = loc - out * wall
        side = (-out.x, -out.y, 0, (-out).dot(foot))
        made.update(sb.explosion(kind, loc, start, t, power=0.8, floor=flat, wall=wall, front=front, decal='crater_decal', turn=house))
        made['chips'] = chips((foot.x, foot.y, flat), out, start, 200, 11.0, 4.0, ground, K['frames'] - 6, wall=side, sets=('deco_plaster', 'deco_plaster', 'viaduct_concrete'))
        if awning:
            made['drips'] = drips(awning, start, floor=flat, out=out)
    if lanterns:
        swing(lanterns, loc, start, K['frames'])
    return made


def scraps(origin, start=1, count=70, length=95, floor=0.0, seed=8, reach=7.0, wall=None):
    """Market cloth and tarp torn loose: thrown up, slowed by the air, then it sinks, turning over, with its edges on fire."""
    rng = np.random.default_rng(seed)
    wall_ = None if wall is None else np.array(wall, float)
    shapes = []
    for i, c in enumerate(('#2f6f9c', '#c9542f', '#d8a63a', '#e4dccb', '#7a3f6b', '#3f7a52')):
        mat, g, b, _ = sk._material(f'SABIT burning cloth {i}')
        q = g.node('ShaderNodeTexCoord').outputs['Object']
        rim = g.m('ADD', g.node('ShaderNodeVectorMath', {'operation': 'LENGTH'}, Vector=q).outputs['Value'], g.m('MULTIPLY', g.noise(q, 3.0, 5.0, 0.7), 0.7))
        g.feed(b, 'Base Color', g.mix(sk.lin(c), (0.012, 0.010, 0.009, 1), g.smooth(rim, 0.95, 1.15)))
        g.feed(b, 'Roughness', 0.9)
        g.feed(b, 'Emission Color', g.mix((1.0, 0.10, 0.01, 1), (1.0, 0.45, 0.10, 1), g.smooth(rim, 1.18, 1.35)))
        g.feed(b, 'Emission Strength', g.m('MULTIPLY', g.smooth(rim, 1.12, 1.24), 14.0))
        n, v, f = 7, [], []
        bend = rng.uniform(-0.5, 0.5, 4)
        for y in range(n):
            for x in range(n):
                a, d = x / (n - 1) * 2 - 1, y / (n - 1) * 2 - 1
                edge = 1 - 0.16 * rng.random() if x in (0, n - 1) or y in (0, n - 1) else 1
                v.append((a * edge, d * edge * 0.8, bend[0] * a * a + bend[1] * d * d + bend[2] * a * d + 0.12 * math.sin(4 * a + bend[3] * 9)))
        f = [(y * n + x, y * n + x + 1, y * n + n + x + 1, y * n + n + x) for y in range(n - 1) for x in range(n - 1)]
        shapes.append(_mesh(f'SABIT cloth scrap {i}', v, f, mat, True))
    made = []
    for i in range(count):
        o = bpy.data.objects.new('SABIT cloth scrap', shapes[i % 6])
        bpy.context.scene.collection.objects.link(o)
        o.scale = (rng.uniform(0.07, 0.30),) * 3
        a, r = rng.uniform(0, math.tau), rng.uniform(0.3, 1.6)
        p = np.array(origin, float) + [math.cos(a) * r, math.sin(a) * r, rng.uniform(0.6, 2.2)]
        v = np.array([math.cos(a) * rng.uniform(1, reach), math.sin(a) * rng.uniform(1, reach), rng.uniform(9, 24)])
        turn, spin, sway, go = rng.uniform(0, 6.28, 3), rng.normal(0, 3.0, 3), rng.uniform(0, 6.28), start + int(rng.integers(1, 5))
        _show(o, go)
        for k in range(0, length, 2):
            o.location, o.rotation_euler = Vector(p), tuple(turn)
            o.keyframe_insert('location', frame=go + k)
            o.keyframe_insert('rotation_euler', frame=go + k)
            for _ in range(4):                                             # air holds cloth back hard: it hangs, then sinks slowly
                v = v + (np.array([0, 0, -9.81]) - v * (0.9 + 0.55 * np.linalg.norm(v))) / 48
                p = p + v / 48
            p = p + np.array([math.sin(k * 0.17 + sway), math.cos(k * 0.13 + sway), 0]) * 0.025
            turn = turn + spin / 12
            if wall_ is not None and p @ wall_[:3] + wall_[3] < 0.1:
                p = p + wall_[:3] * (0.1 - p @ wall_[:3] - wall_[3])
            if p[2] <= floor + 0.03:
                p[2], v, spin, turn = floor + 0.03, v * 0, spin * 0, turn * [0, 0, 1]
        sb._linear(o)
        made.append(o)
    return made


def divisoria(name='delivery_truck', location=(0, 0, 0), house=0.0, start=1, floor=None, wall=None, front=True, lanterns=()):
    """Blows up the delivery truck beside the market stalls. Burning cloth goes up with it; lanterns are the hanging things that swing."""
    K = sb.KINDS[KIND[name]]
    loc = Vector(location)
    ground = floor if floor is not None else loc.z
    flat = min(ground(np.array(loc)), loc.z) if callable(ground) else ground
    wall = wall or K['wall']
    out = Vector((math.sin(house), -math.cos(house), 0))
    foot = loc - out * wall
    side = (-out.x, -out.y, 0, (-out).dot(foot))
    t = target(name, loc, house)
    made = {'target': t}
    made.update(sb.explosion(KIND[name], loc, start, t, power=0.8, floor=flat, wall=wall, front=front, decal='crater_decal', turn=house))
    made['chips'] = chips((foot.x, foot.y, flat), out, start, 170, 11.0, 4.0, ground, K['frames'] - 6, wall=side, sets=('viaduct_concrete', 'viaduct_concrete', 'viaduct_concrete'))
    made['scraps'] = scraps(loc, start, 80, K['frames'] - 4, flat, wall=(*out, -out.dot(foot)))
    if lanterns:
        swing(lanterns, loc, start, K['frames'])
    return made


def hot_rocks(origin, start=1, count=46, length=95, floor=0.0, seed=9, wall=None):
    """Lava rock out of the ground, still glowing in its cracks, on high arcs."""
    rng = np.random.default_rng(seed)
    mat, g, b, _ = sk._material('SABIT hot rock')
    q = g.node('ShaderNodeTexCoord').outputs['Object']
    e = g.node('ShaderNodeTexVoronoi', {'feature': 'DISTANCE_TO_EDGE'}, Vector=q, Scale=2.2).outputs['Distance']
    g.feed(b, 'Base Color', g.mix((0.030, 0.026, 0.024, 1), (0.10, 0.09, 0.085, 1), g.noise(q, 6.0, 6.0)))
    g.feed(b, 'Roughness', 0.9)
    g.feed(b, 'Emission Color', g.mix((1.0, 0.32, 0.05, 1), (0.9, 0.06, 0.005, 1), g.smooth(e, 0.0, 0.10)))
    g.feed(b, 'Emission Strength', g.m('MULTIPLY', g.smooth(e, 0.14, 0.02), 18.0))
    import bmesh
    shapes = []
    for i in range(6):
        w = rng.normal(size=(14, 3))
        bm = bmesh.new()
        for c in w / np.linalg.norm(w, axis=1)[:, None] * rng.uniform(0.75, 1.1, (14, 1)):
            bm.verts.new(c)
        bmesh.ops.convex_hull(bm, input=bm.verts)
        me = bpy.data.meshes.new(f'SABIT hot rock {i}')
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        shapes.append(me)
    made = []
    for i in range(count):
        o = bpy.data.objects.new('SABIT hot rock', shapes[i % 6])
        bpy.context.scene.collection.objects.link(o)
        size, a = min(0.32, 0.07 * rng.lognormal(0, 0.55)), rng.uniform(0, math.tau)
        o.scale = (size,) * 3
        out = rng.uniform(1.5, 9.0)
        go = start + 1 + int(rng.integers(0, 4))
        sb._fly(o, np.array(origin, float) + [math.cos(a) * 0.8, math.sin(a) * 0.8, 0.4], (math.cos(a) * out, math.sin(a) * out, rng.uniform(6, 15)), rng.normal(size=3), rng.uniform(3, 12), go, start + length, floor, size * 0.7, 0.2, wall=wall)
        _show(o, go)
        made.append(o)
    return made


def abo(name='bus', location=(0, 0, 0), house=0.0, start=1, floor=None, wall=None, front=True):
    """Blows up the evacuation bus or the gas tank trailer beside a scorched house. The blast lifts the ash off the street."""
    kind = KIND[name]
    K = sb.KINDS[kind]
    loc = Vector(location)
    ground = floor if floor is not None else loc.z
    flat = min(ground(np.array(loc)), loc.z) if callable(ground) else ground
    t = target(name, loc, house)
    made = {'target': t}
    wall = wall or K['wall']
    out = Vector((math.sin(house), -math.cos(house), 0))
    foot = loc - out * wall
    side = (-out.x, -out.y, 0, (-out).dot(foot))
    made.update(sb.explosion(kind, loc, start, t, power=0.8, floor=flat, wall=wall, front=front, decal='crater_decal', turn=house))
    made['chips'] = chips((foot.x, foot.y, flat), out, start, 200, 11.0, 4.0, ground, K['frames'] - 6, wall=side, sets=('scorched_plaster', 'scorched_plaster', 'viaduct_concrete'))
    if kind == 'tanker':
        made['rocks'] = hot_rocks((loc.x, loc.y, flat), start, 46, K['frames'] - 6, flat, wall=side)
    return made


# ------------------------------------------------------------------ what is left, for a game
def export_wreck(name, path, triangles=9000, pieces=5, image=1024):
    """Writes the burnt-out hull and its biggest torn panels, lying where they fell, as one .glb with a single material."""
    bpy.context.scene.render.fps = 24
    kind = KIND[name]
    K = sb.KINDS[kind]
    loose = planks(length=K['frames'], wall=(0, 1, 0, K['wall'])) if name == 'timber_stack' else []
    root = target(name)
    hull, bits = ([], []) if loose else sb.wreck(root, None, 0.8 if name in ('tour_van', 'delivery_truck', 'bus', 'gas_tank_trailer') else 1.0, 1, K['frames'], K['throw'] * 0.3, 0.0, wall=(0, 1, 0, K['wall']) if K.get('wall') else None, hold=K.get('hold', 0.45), big=K.get('big', 0.42), core=K.get('core'))
    bpy.context.scene.frame_set(1 + K['frames'])
    dg = bpy.context.evaluated_depsgraph_get()

    def material(label, shade, metal):
        mat = bpy.data.materials.new(label)
        mat.use_nodes = True
        t = mat.node_tree
        b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')

        def tex(m, ext, colour=False):
            n = t.nodes.new('ShaderNodeTexImage')
            im = bpy.data.images.load(os.path.join(sk.TEX, 'burnt_panel', f'burnt_panel_{m}.{ext}'), check_existing=False)
            im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
            im.scale(image, image)
            if colour:                                                      # soot over the oxide
                v = np.empty(image * image * 4, np.float32)
                im.pixels.foreach_get(v)
                v = v.reshape(-1, 4)
                grey = v[:, :3].mean(1, keepdims=True)
                v[:, :3] = (v[:, :3] * 0.72 + grey * 0.28) * shade
                im.pixels.foreach_set(v.ravel())
                im.update()
            im.name = f'{label}_{m}'
            im.pack()
            n.image = im
            return n.outputs[0]
        t.links.new(tex('basecolor', 'jpg', True), b.inputs['Base Color'])
        b.inputs['Roughness'].default_value = 0.8
        b.inputs['Metallic'].default_value = metal
        if metal:
            t.links.new(tex('roughness', 'jpg'), b.inputs['Roughness'])
            nm = t.nodes.new('ShaderNodeNormalMap')
            t.links.new(tex('normal_gl', 'png'), nm.inputs['Color'])
            t.links.new(nm.outputs[0], b.inputs['Normal'])
        return mat
    steel, char = material('burnt_steel', 0.62, 0.3), material('charred', 0.13, 0.0)
    size = lambda o: Vector(o.dimensions).length
    if loose:                                                               # thrown planks end where they fell; the pile stays together
        bpy.data.objects.remove(root.children[0])
        root.matrix_world = Matrix()
    keep = [(f'{name}_plank_{i + 1}', o, 300) for i, o in enumerate(o for o in loose if size(o) > 0.8)] if loose else [(f'{name}_hull', hull[0], triangles)] + [(f'{name}_panel_{i + 1}', o, 700) for i, o in enumerate(sorted(bits, key=size, reverse=True)[:pieces])]
    out = bpy.data.objects.new(f'{name}_wreck', None)
    bpy.context.scene.collection.objects.link(out)
    total = 0
    for label, o, limit in keep:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        me.transform(root.matrix_world.inverted() @ o.matrix_world)
        import bmesh
        names = [x.name if x else '' for x in me.materials]
        soft = [any(k in x for k in ('rubber', 'dark', 'timber', 'narra', 'cloth')) for x in names]
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.delete(bm, geom=[p for p in bm.faces if 'cloth' in names[p.material_index] or 'glass' in names[p.material_index]], context='FACES')      # burnt away
        for p in bm.faces:
            p.material_index = int(soft[p.material_index])
        bm.to_mesh(me)
        bm.free()
        slot = [p.material_index for p in me.polygons]
        me.materials.clear()
        me.materials.append(steel)
        me.materials.append(char)
        me.polygons.foreach_set('material_index', slot)
        if not me.polygons:
            continue
        for a in list(me.color_attributes):
            me.color_attributes.remove(a)
        for a in list(me.uv_layers):
            me.uv_layers.remove(a)
        q = bpy.data.objects.new(label, me)
        bpy.context.scene.collection.objects.link(q)
        q.parent = out
        n = sum(len(p.vertices) - 2 for p in me.polygons)
        if n > limit:
            d = q.modifiers.new('fewer', 'DECIMATE')
            d.ratio = limit / n
            bpy.context.view_layer.update()
            me = bpy.data.meshes.new_from_object(q.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            q.modifiers.clear()
            q.data = me
        me.name = label
        u = me.uv_layers.new(name='UVMap')
        for p in me.polygons:                                               # box projection, 2 m to a tile
            k = max(range(3), key=lambda i: abs(p.normal[i]))
            for l in p.loop_indices:
                c = me.vertices[me.loops[l].vertex_index].co
                u.data[l].uv = ((c[1] if k == 0 else c[0]) / 2, (c[1] if k == 2 else c[2]) / 2)
        total += sum(len(p.vertices) - 2 for p in me.polygons)
    bpy.ops.object.select_all(action='DESELECT')
    for o in [out, *out.children]:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format='GLB', export_image_format='JPEG', export_jpeg_quality=85, export_animations=False)
    return total, out
