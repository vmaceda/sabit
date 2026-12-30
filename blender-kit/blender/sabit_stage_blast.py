"""SABIT explosions that belong to a place. Intramuros: a generator cart and a supply truck beside a house of adobe and lime.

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

KIND = {'supply_truck': 'truck', 'genset': 'genset'}
LOOK = {                                                  # the props' own materials, with a burnt twin
    'metal': dict(rough=0.45, metal=0.7), 'lime_plaster': dict(rough=0.42, coat=0.35, grime=0.35), 'dark': dict(rough=0.18, grime=0.1, dark=0.85),
    'rubber': dict(rough=0.8, dark=0.85), 'cloth': dict(rough=0.9, dark=0.9, gone=True), 'glow': dict(rough=0.4, emit=0.3), 'dark_timber': dict(rough=0.75, base='#6b4d33', dark=0.85),
}


def target(name, location=(0, 0, 0), turn=0.0):
    """An Intramuros prop that can burn, with its long side along x and its middle on the origin."""
    p = si.prop(name)
    root = bpy.data.objects.new(f'SABIT {name}', None)
    bpy.context.scene.collection.objects.link(root)
    p.parent = root
    m = si.Model()                                         # what shows once the skin is off
    if name == 'supply_truck':
        p.rotation_euler[2] = -math.pi / 2
        for q in range(5):
            m.tube(si.METAL, [(x * 0.97, y - 0.03, -2.45 + q * 0.72) for x, y in ((-1.0, 1.1), (-1.0, 1.68), (-0.98, 2.1), (-0.8, 2.42), (-0.4, 2.56), (0, 2.6), (0.4, 2.56), (0.8, 2.42), (0.98, 2.1), (1.0, 1.68), (1.0, 1.1))], 0.022, 5, (0.05, 0.05, 0.05))
        m.box(si.RUBBER, 1.5, 0.5, 0.45, (0, 1.05, 0.95), tint=(0.03, 0.03, 0.03), bevel=0.05)      # bench seat
        m.box(si.RUBBER, 1.5, 0.55, 0.14, (0, 1.5, 0.75), tint=(0.03, 0.03, 0.03), bevel=0.04)
        m.box(si.METAL, 0.62, 0.55, 0.7, (0, 0.98, 2.0), tint=(0.09, 0.09, 0.09), bevel=0.04)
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
    inner = m.objects(f'{name} insides')
    inner.parent = p
    for o in [p, *p.children_recursive]:
        for s in getattr(o, 'material_slots', ()):
            k = s.material.name.split()[-1].split('.')[0] if s.material else ''
            if k in LOOK:
                s.material = sb._burnable(f'prop {k}', layer='Tint', **LOOK[k])
    root.location, root.rotation_euler = location, (0, 0, turn)
    return root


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
            pull = 9.81 * (math.sin(s) - rng.uniform(0.12, 0.34) * math.cos(s))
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


def chips(origin, out, start=1, count=170, speed=12.0, reach=5.0, floor=0.0, length=60, seed=4, wall=None, top=6.5):
    """Splinters of adobe, lime and loose cobbles. origin is the wall point nearest the blast; out points away from the wall."""
    rng = np.random.default_rng(seed)
    stone, lime, cobble = sg.skin('adobe_block', scale=2.0), sg.skin('lime_plaster', scale=2.0), sg.skin('viaduct_concrete', scale=2.0)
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


# ------------------------------------------------------------------ what is left, for a game
def export_wreck(name, path, triangles=9000, pieces=5, image=1024):
    """Writes the burnt-out hull and its biggest torn panels, lying where they fell, as one .glb with a single material."""
    bpy.context.scene.render.fps = 24
    kind = KIND[name]
    K = sb.KINDS[kind]
    root = target(name)
    hull, bits = sb.wreck(root, None, 1.0, 1, K['frames'], K['throw'] * 0.3, 0.0, wall=(0, 1, 0, K['wall']), hold=K.get('hold', 0.45), big=K.get('big', 0.42), core=K.get('core'))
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
    keep = [(f'{name}_hull', hull[0], triangles)] + [(f'{name}_panel_{i + 1}', o, 700) for i, o in enumerate(sorted(bits, key=size, reverse=True)[:pieces])]
    out = bpy.data.objects.new(f'{name}_wreck', None)
    bpy.context.scene.collection.objects.link(out)
    total = 0
    for label, o, limit in keep:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        me.transform(root.matrix_world.inverted() @ o.matrix_world)
        import bmesh
        names = [x.name if x else '' for x in me.materials]
        soft = [any(k in x for k in ('rubber', 'dark', 'timber', 'cloth')) for x in names]
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.delete(bm, geom=[p for p in bm.faces if 'cloth' in names[p.material_index]], context='FACES')      # burnt away
        for p in bm.faces:
            p.material_index = int(soft[p.material_index])
        bm.to_mesh(me)
        bm.free()
        me.materials.clear()
        me.materials.append(steel)
        me.materials.append(char)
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
