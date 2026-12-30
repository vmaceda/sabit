"""SABIT gear: grappling hook, harness launcher, ropes and grenades, built from code.

    import sabit_gear as sg
    h = sg.hook(claws=1.0)              # 1 open, 0 folded for launch
    l = sg.launcher()                   # hip unit: drum, barrel, gas bottle
    r = sg.rope([(0,0,3),(4,0,3)], kind="steel_cable", slack=0.4)
    sg.whip(r)                          # travelling wave down the rope, driven by the scene clock
    c = sg.coil("rope_kernmantle")
    g = sg.grenade("sabog")             # sabog (blast), usok (smoke) or kidlat (flash)
    sg.explode(g, 1.0)                  # 0 puts it back together

Metres. The hook flies along +Y. Grenades stand on Z. They are film-style props: solid shells with nothing inside.
"""
import json
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import sabit_kit as sk
import sabit_weapons as sw

GRENADES = {'sabog': 'Sabog', 'usok': 'Usok', 'kidlat': 'Kidlat'}
sw.FINISH.update({
    'orange': ('#c8480f', '#8d9498', 0.0, 0.46, 1.15, 'blasted'),
    'olive': ('#474e33', '#7a3a22', 0.0, 0.58, 1.0, 'cast'),
    'grey': ('#6d7675', '#3a3f41', 0.0, 0.55, 1.0, 'cast'),
    'yellow': ('#d8a013', '#6b6f70', 0.0, 0.50, 1.0, 'blasted'),
    'violet': ('#5b2d91', '#6b6f70', 0.0, 0.50, 1.0, 'blasted'),
    'white': ('#cfd0c8', '#5c6060', 0.0, 0.55, 0.9, 'blasted'),
    'galvanised': ('#9aa1a4', '#d2d6d8', 1.0, 0.36, 1.0, 'brushed'),
})


# ------------------------------------------------------------------ materials
def skin(name, coords='Object', scale=1.0, weather=0.3, wear=0.0):
    """A texture set on object coordinates, so it stays put when the part moves. coords='UV' for ropes."""
    key = f'SABIT skin {name} {coords} {scale:g} {wear:g}'
    old = bpy.data.materials.get(key)
    if old:
        return old
    info = json.load(open(os.path.join(sk.TEX, name, f'{name}_info.json')))
    mat, g, b, _ = sk._material(key)
    tc = g.node('ShaderNodeTexCoord')
    obj = tc.outputs['Object']
    uv = g.v('SCALE', obj, scale=scale / info['tile_m']) if coords == 'Object' else tc.outputs['UV']

    def tex(m, ext, color=False):
        props = {'image': sk._image(name, m, ext, color)}
        if coords == 'Object':
            props.update(projection='BOX', projection_blend=0.3)
        return g.node('ShaderNodeTexImage', props, Vector=uv).outputs[0]

    base = g.mix(tex('basecolor', 'jpg', True), tex('ao', 'jpg'), 0.6, 'MULTIPLY')
    er = g.group(sk.erosion_group(), Vector=obj, Scale=0.9 / info['tile_m'], Erosion=1.0, Gully_Frequency=2.4).outputs['Height']
    base = g.mix(base, (0.30, 0.26, 0.21, 1), g.m('MULTIPLY', g.smooth(er, 0.6, 0.34), weather), 'MULTIPLY')
    rough, metal = tex('roughness', 'jpg'), tex('metallic', 'jpg')
    if wear:
        bev = g.node('ShaderNodeBevel', {'samples': 6}, Radius=0.0014).outputs[0]
        edge = g.smooth(g.m('SUBTRACT', 1.0, g.v('DOT_PRODUCT', bev, g.node('ShaderNodeNewGeometry').outputs['True Normal'])), 0.012, 0.13)
        worn = g.smooth(g.m('ADD', g.m('MULTIPLY', edge, 0.75), g.m('MULTIPLY', g.noise(obj, 60.0, 6.0, 0.65), 0.5)), 0.62, 0.74)
        cav = g.node('ShaderNodeAmbientOcclusion', {'samples': 6}, Distance=0.006).outputs['AO']
        worn = g.m('MULTIPLY', worn, g.smooth(cav, 0.55, 0.85))      # rub the raised edges only, never the grooves
        base = g.mix(base, (0.50, 0.52, 0.53, 1), g.m('MULTIPLY', worn, wear))
        metal, rough = g.m('MAXIMUM', metal, g.m('MULTIPLY', worn, wear)), g.m('SUBTRACT', rough, g.m('MULTIPLY', worn, 0.2 * wear))
        base = g.mix(base, (0.05, 0.043, 0.035, 1), g.smooth(cav, 0.7, 0.25, 0.0, 0.75))
    g.feed(b, 'Base Color', base)
    g.feed(b, 'Roughness', rough)
    g.feed(b, 'Metallic', metal)
    if name == 'rope_kernmantle':
        g.feed(b, 'Sheen Weight', 0.35)
        g.feed(b, 'Sheen Roughness', 0.5)
    if coords == 'UV':
        g.feed(b, 'Normal', g.node('ShaderNodeNormalMap', Color=tex('normal_gl', 'png'), Strength=1.0).outputs[0])
    else:
        g.feed(b, 'Normal', g.node('ShaderNodeBump', Height=tex('height', 'png'), Distance=info['height_m'], Strength=1.0).outputs[0])
    return mat


def fin(name):
    """Any finish: a weapon finish name, or 'forged', 'enamel', 'core', 'glow'."""
    if name == 'forged':
        return skin('hook_forged', wear=0.9)
    if name == 'enamel':
        return skin('grenade_enamel', wear=0.04)
    if name in ('core', 'glow'):
        old = bpy.data.materials.get(f'SABIT gear {name}')
        if old:
            return old
        mat, g, b, _ = sk._material(f'SABIT gear {name}')
        if name == 'core':
            p = g.node('ShaderNodeTexCoord').outputs['Object']
            g.feed(b, 'Base Color', g.mix(sk.lin('#d9d2c2'), sk.lin('#a89c86'), g.noise(p, 300.0, 5.0)))
            g.feed(b, 'Roughness', 0.85)
            g.feed(b, 'Sheen Weight', 0.4)
        else:
            g.feed(b, 'Base Color', (0.02, 0.1, 0.12, 1))
            g.feed(b, 'Emission Color', sk.lin('#22dcff'))
            g.feed(b, 'Emission Strength', 6.0)
        return mat
    return sw.finish(name)


# ------------------------------------------------------------------ modelling helpers
def _obj(name, bm_or_data, mat, parent=None, smooth=35.0, bevel=0.0, seg=3):
    me = bpy.data.meshes.new(name)
    if isinstance(bm_or_data, bmesh.types.BMesh):
        bm_or_data.to_mesh(me)
        bm_or_data.free()
    else:
        me.from_pydata(*bm_or_data)
    me.materials.append(fin(mat) if isinstance(mat, str) else mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(smooth))
    if bevel:
        m = ob.modifiers.new('Bevel', 'BEVEL')
        m.width, m.segments, m.limit_method, m.angle_limit, m.harden_normals = bevel, seg, 'ANGLE', math.radians(32), True
    return ob


def _root(name):
    r = bpy.data.objects.new(name, None)
    r.empty_display_size = 0.05
    bpy.context.scene.collection.objects.link(r)
    return r


def lathe(name, prof, mat, parent=None, axis='Y', n=64, at=(0, 0, 0), radius=None, bevel=0.0, closed=True):
    """Revolves (radius, height) pairs. radius(angle, r, h) can reshape the section, for flats, grooves or knurling."""
    v, f = [], []
    for r, h in prof:
        for i in range(n):
            a = i / n * math.tau
            q = radius(a, r, h) if radius else r
            v.append((q * math.cos(a), q * math.sin(a), h))
    for j in range(len(prof) - 1):
        for i in range(n):
            k = (i + 1) % n
            f.append((j * n + i, j * n + k, (j + 1) * n + k, (j + 1) * n + i))
    if closed:
        f += [tuple(range(n))[::-1], tuple(range((len(prof) - 1) * n, len(prof) * n))]
    rot = {'Z': Matrix(), 'Y': Matrix.Rotation(-math.pi / 2, 4, 'X'), 'X': Matrix.Rotation(math.pi / 2, 4, 'Y')}[axis]
    m = Matrix.Translation(at) @ rot
    ob = _obj(name, ([tuple(m @ Vector(p)) for p in v], [], f), mat, parent, bevel=bevel)
    return ob


def box(name, size, at, mat, parent=None, bevel=0.0015, rot=None, taper=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        s = Vector([a * b for a, b in zip(v.co, size)])
        if taper and v.co.y > 0:
            s.x, s.z = s.x * taper[0], s.z * taper[1]
        v.co = ((rot @ s) if rot else s) + Vector(at)
    return _obj(name, bm, mat, parent, bevel=bevel)


def plate(name, outline, thick, mat, parent=None, axis='X', at=0.0, bevel=0.0008):
    """Extrudes a 2D outline. axis is the thickness direction; the outline uses the other two axes in order."""
    n = len(outline)
    put = {'X': lambda a, b, t: (t, a, b), 'Y': lambda a, b, t: (a, t, b), 'Z': lambda a, b, t: (a, b, t)}[axis]
    v = [put(a, b, at - thick / 2) for a, b in outline] + [put(a, b, at + thick / 2) for a, b in outline]
    f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    ob = _obj(name, (v, [], f), mat, parent, bevel=bevel)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def _frames(p):
    """Tangents plus a twist-free normal for each point."""
    p = np.asarray(p, float)
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
    n = np.zeros_like(p)
    a = np.array([0, 0, 1.0]) if abs(t[0][2]) < 0.9 else np.array([1.0, 0, 0])
    n[0] = np.cross(t[0], np.cross(a, t[0]))
    n[0] /= np.linalg.norm(n[0])
    for i in range(1, len(p)):
        m = n[i - 1] - t[i] * np.dot(n[i - 1], t[i])
        n[i] = m / (np.linalg.norm(m) + 1e-12)
    return p, t, n, np.cross(t, n)


def _resample(p, step):
    p = np.asarray(p, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    k = max(3, int(d[-1] / step) + 1)
    s = np.linspace(0, d[-1], k)
    return np.stack([np.interp(s, d, p[:, i]) for i in range(3)], 1), d[-1]


def _tube(p, r, sides, u_per_m=None, r_of=None, base=0, phase=0.0):
    """Tube vertices, faces and UVs (u along in tiles, v once around)."""
    p, t, n, b = _frames(p)
    k = len(p)
    a = np.arange(sides) / sides * math.tau + phase
    rr = np.full(k, r) if r_of is None else r_of(np.linspace(0, 1, k)) * r
    v = p[:, None] + rr[:, None, None] * (np.cos(a)[None, :, None] * n[:, None] + np.sin(a)[None, :, None] * b[:, None])
    v = np.concatenate([np.repeat(p[:1, None], sides, 1), v, np.repeat(p[-1:, None], sides, 1)])       # close both ends
    i, j = np.meshgrid(np.arange(k + 1), np.arange(sides), indexing='ij')
    q = (j + 1) % sides
    f = np.stack([i * sides + j, i * sides + q, (i + 1) * sides + q, (i + 1) * sides + j], -1).reshape(-1, 4) + base
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))] * (u_per_m or 1.0)
    d = np.r_[d[0], d, d[-1]]
    uv = np.stack([np.stack([d[i], j / sides], -1), np.stack([d[i], (j + 1) / sides], -1), np.stack([d[i + 1], (j + 1) / sides], -1), np.stack([d[i + 1], j / sides], -1)], 2).reshape(-1, 2)
    return v.reshape(-1, 3), f, uv


def _mesh(name, parts, mats, parent=None):
    """One object from several (v, f, uv, material index) pieces."""
    v = np.concatenate([p[0] for p in parts]).astype(np.float32)
    off = np.cumsum([0] + [len(p[0]) for p in parts[:-1]])
    f = np.concatenate([p[1] + o for p, o in zip(parts, off)]).astype(np.int32)
    uv = np.concatenate([p[2] for p in parts]).astype(np.float32)
    mi = np.concatenate([np.full(len(p[1]), p[3], np.int32) for p in parts])
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set('co', v.ravel())
    me.loops.add(f.size)
    me.loops.foreach_set('vertex_index', f.ravel())
    me.polygons.add(len(f))
    me.polygons.foreach_set('loop_start', np.arange(0, f.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.ravel())
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', mi)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    return ob


# ------------------------------------------------------------------ ropes
def sag(a, b, slack=0.0, n=200):
    """Points of a rope hung between a and b. slack is the extra length in metres; gravity shapes it as a catenary."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    s = np.linspace(0, 1, n)
    p = a + (b - a) * s[:, None]
    span = np.linalg.norm((b - a)[:2])
    if slack <= 0 or span < 1e-3:
        return p
    chord = np.linalg.norm(b - a)
    want = math.sqrt(max((chord + slack) ** 2 - (b[2] - a[2]) ** 2, 1e-9)) / span      # sinh(x)/x for x = span / 2c
    lo, hi = 1e-4, 30.0
    for _ in range(80):
        x = (lo + hi) / 2
        lo, hi = (x, hi) if math.sinh(x) / x < want else (lo, x)
    c = span / 2 / x
    x0 = span / 2 - c * math.asinh((b[2] - a[2]) / (2 * c * math.sinh(x)))
    X = s * span
    p[:, 2] = a[2] + c * (np.cosh((X - x0) / c) - math.cosh(x0 / c))
    return p


def rope(points, kind='rope_kernmantle', radius=None, slack=0.0, strands=True, step=None, parent=None, name=None, ends=True):
    """A rope along points. kind: 'rope_kernmantle' (11 mm climbing rope) or 'steel_cable' (6 mm wire rope).

    With strands=True the wire rope is six real helical strands; turn it off for long distant spans.
    """
    steel = kind == 'steel_cable'
    r = radius or (0.003 if steel else 0.0055)
    pts = sag(points[0], points[1], slack) if len(points) == 2 else points
    tile = json.load(open(os.path.join(sk.TEX, kind, f'{kind}_info.json')))['tile_m']
    mat = skin(kind, 'UV', weather=0.15)
    if steel and strands:
        p, L = _resample(pts, step or r * 0.9)
        p, t, n, b = _frames(p)
        lay = r * 13.0
        s = np.linspace(0, L, len(p))
        parts = [(*_tube(p, r * 0.42, 6, 1 / tile), 0)]
        for k in range(6):
            a = k / 6 * math.tau + s / lay * math.tau
            q = p + r * 0.665 * (np.cos(a)[:, None] * n + np.sin(a)[:, None] * b)
            v, f, uv = _tube(q, r * 0.345, 10, 1.0)
            uv[:, 0] = uv[:, 0] / (r * 4)                  # five wires show on each strand
            parts.append((v, f, uv, 0))
        return _mesh(name or 'Steel cable', parts, [fin_wire()], parent)
    p, L = _resample(pts, step or max(r * 0.8, 0.002))
    v, f, uv = _tube(p, r, 24, 1 / tile)
    return _mesh(name or ('Steel cable' if steel else 'Rope'), [(v, f, uv, 0)], [mat], parent)


def fin_wire():
    """Galvanised wires drawn on each strand, with grease in the grooves and rust along erosion lines."""
    old = bpy.data.materials.get('SABIT wire strand')
    if old:
        return old
    mat, g, b, _ = sk._material('SABIT wire strand')
    tc = g.node('ShaderNodeTexCoord')
    u, v, _w = g.split(tc.outputs['UV'])
    w = g.m('FRACT', g.m('ADD', g.m('MULTIPLY', v, 9.0), g.m('MULTIPLY', u, -0.55)))
    ridge = g.m('SQRT', g.m('SUBTRACT', 1.0, g.m('POWER', g.m('ABSOLUTE', g.m('MULTIPLY_ADD', w, 2.0, -1.0)), 2.0), clamp=True))
    p = tc.outputs['Object']
    er = g.group(sk.erosion_group(), Vector=p, Scale=22.0, Erosion=1.0, Gully_Frequency=2.4).outputs['Height']
    ao = g.node('ShaderNodeAmbientOcclusion', {'samples': 6}, Distance=0.002).outputs['AO']
    grease = g.m('MAXIMUM', g.smooth(ridge, 0.5, 0.05), g.smooth(ao, 0.6, 0.2))
    rust = g.m('MULTIPLY', g.smooth(er, 0.46, 0.34), g.smooth(g.noise(p, 90.0, 6.0), 0.4, 0.6))
    c = g.mix(sk.lin('#8d9396'), sk.lin('#c3c8ca'), g.noise(p, 400.0, 3.0))
    c = g.mix(c, sk.lin('#6e3a1c'), g.m('MULTIPLY', rust, 0.85))
    g.feed(b, 'Base Color', g.mix(c, sk.lin('#14120f'), g.m('MULTIPLY', grease, 0.9)))
    g.feed(b, 'Metallic', g.m('SUBTRACT', 1.0, g.m('MAXIMUM', g.m('MULTIPLY', rust, 0.85), g.m('MULTIPLY', grease, 0.8)), clamp=True))
    g.feed(b, 'Roughness', g.m('ADD', 0.28, g.m('MULTIPLY', rust, 0.45)))
    g.feed(b, 'Normal', g.node('ShaderNodeBump', Height=ridge, Distance=0.0003, Strength=1.0).outputs[0])
    return mat


def whip(ob, amplitude=0.06, waves=3.0, speed=1.6, axis=(0, 0, 1), fade=(0.12, 0.12)):
    """Sends a travelling wave down a rope: two shape keys a quarter-wave apart, mixed by the scene clock.

    waves is how many crests fit on the rope and speed is crests per second. Key 'amount' on the object to calm it.
    """
    me = ob.data
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3)
    d = v.max(0) - v.min(0)
    i = int(np.argmax(d))
    s = (v[:, i] - v[:, i].min()) / d[i]
    env = np.clip(s / max(fade[0], 1e-3), 0, 1) * np.clip((1 - s) / max(fade[1], 1e-3), 0, 1)
    env = env * env * (3 - 2 * env) * amplitude
    ob.shape_key_add(name='Rest')
    ob['amount'] = 1.0
    fps = bpy.context.scene.render.fps
    w = math.tau * speed / fps
    for nm, fn, ex in (('Wave A', np.sin, f'k*cos(frame*{w:.5f})'), ('Wave B', np.cos, f'-k*sin(frame*{w:.5f})')):
        key = ob.shape_key_add(name=nm)
        key.slider_min, key.slider_max = -10, 10
        key.data.foreach_set('co', (v + (env * fn(math.tau * waves * s))[:, None] * np.asarray(axis, np.float32)).astype(np.float32).ravel())
        dr = key.driver_add('value').driver
        q = dr.variables.new()
        q.name, q.targets[0].id, q.targets[0].data_path = 'k', ob, '["amount"]'
        dr.expression = ex
    return ob


def coil(kind='rope_kernmantle', turns=9, size=0.17, wrap=True, seed=4, tail=0.35, parent=None):
    """A hand coil lying flat, with a wrapped neck."""
    rng = np.random.default_rng(seed)
    r = 0.003 if kind == 'steel_cable' else 0.0055
    m = turns * 160
    a = np.linspace(0, turns * math.tau, m)
    k = np.linspace(0, turns, m)
    wob = lambda s: np.interp(k, np.arange(turns + 2), rng.normal(0, s, turns + 2))
    lay = np.interp(k % 1, [0, 1], [0, 1])
    level = np.floor(k)
    ring = size + r * 2.15 * (np.interp(k, np.arange(turns + 1), [(i % 3) - 1 for i in range(turns + 1)])) + wob(r * 0.6)
    z = r * 1.05 + r * 1.8 * np.interp(k, np.arange(turns + 1), [i // 3 for i in range(turns + 1)]) + np.abs(wob(r * 0.25)) + 0 * lay * level
    p = np.stack([np.cos(a) * ring * 1.12 + wob(r), np.sin(a) * ring + wob(r), z], 1)
    n = 60
    s = np.linspace(0, 1, n)[1:]
    d0 = p[-1] - p[-2]
    d0 /= np.linalg.norm(d0)
    end = p[-1] + tail * (s[:, None] * d0 + np.stack([0.35 * s ** 2, 0.1 * np.sin(s * 5), 0 * s], 1))
    end[:, 2] = p[-1, 2] + (r * 1.02 - p[-1, 2]) * np.clip(s * 4, 0, 1) ** 1.5
    root = _root('Coil')
    root.parent = parent
    rope(np.r_[p, end], kind, parent=root, step=0.004 if kind != 'steel_cable' else None)
    if wrap:
        t = np.linspace(0, 6 * math.tau, 500)
        top = z.max() + r
        w, hgt = r * 5.2, top / 2 + r
        c = np.stack([-size * 1.12 + np.cos(t) * w, (t / t[-1] - 0.5) * r * 13, np.maximum(r, top / 2 + np.sin(t) * hgt)], 1)
        rope(c, kind, parent=root, step=0.003)
    return root


def knot(kind='rope_kernmantle', length=0.55, parent=None):
    """An overhand stopper knot, tightened by a small contact solver (stored in gear/knot.json)."""
    p = np.array(json.load(open(os.path.join(sk.ROOT, 'gear', 'knot.json'))))
    r = 0.003 if kind == 'steel_cable' else 0.0055
    return rope(p * r, kind, parent=parent, step=r * 0.5, name='Knot')


def cut_end(length=0.16, seed=3, parent=None):
    """A severed climbing rope: braided sheath, twisted white core and stray fibres. Points along +Y."""
    rng = np.random.default_rng(seed)
    root = _root('Cut rope')
    root.parent = parent
    y = np.linspace(-length, 0, 60)
    bend = lambda q: np.stack([0 * q, q, -0.5 * np.clip(q + length, 0, None) ** 2 * 0.4], 1)
    rope(bend(y), 'rope_kernmantle', parent=root, name='Sheath')
    parts = []
    for i in range(9):
        a0 = i / 8 * math.tau
        rr = 0.0 if i == 8 else 0.0031
        L = 0.030 + rng.uniform(-0.006, 0.010)
        s = np.linspace(-0.012, L, 70)
        fl = np.clip(s, 0, None) / L
        a = a0 + s * 210
        rad = rr + fl ** 1.7 * (0.008 + 0.006 * rng.random()) * (0.3 if i == 8 else 1)
        c = bend(s)
        p = c + np.stack([np.cos(a0 + (a - a0) * (1 - fl * 0.5)) * rad, 0 * s, np.sin(a0 + (a - a0) * (1 - fl * 0.5)) * rad], 1)
        for k in range(3):                                   # each core strand is three plied yarns
            b = k / 3 * math.tau + s * 900
            q = p + 0.00085 * (1 + fl[:, None] ** 3 * 1.2) * np.stack([np.cos(b), 0 * s, np.sin(b)], 1)
            parts.append((*_tube(q, 0.00095, 8, 1.0, lambda x: 1 - 0.55 * x ** 6), 0))
    for i in range(420):                                     # stray fibres from core and sheath
        a, sheath = rng.uniform(0, math.tau), i % 3 == 0
        r0 = 0.0053 if sheath else rng.uniform(0.0, 0.006)
        L = rng.uniform(0.004, 0.012) if sheath else rng.uniform(0.008, 0.02)
        y0 = -0.001 if sheath else rng.uniform(0.012, 0.03)
        s = np.linspace(0, 1, 9)
        dirn = np.array([math.cos(a), 0, math.sin(a)])
        curl = rng.normal(0, 0.003, (3, 3))
        p = bend(np.full(9, y0) + s * L * rng.uniform(0.4, 1)) + dirn * (r0 + s[:, None] ** 1.5 * L * 0.7) + (curl[0] * np.sin(s * 4)[:, None] + curl[1] * (s ** 2)[:, None]) * 0.8
        parts.append((*_tube(p, 0.00007, 4, 1.0, lambda x: 1 - 0.7 * x), 1 if sheath else 0))
    yarn, _g, b, _o = sk._material('SABIT sheath yarn')
    _g.feed(b, 'Base Color', sk.lin('#d4581a'))
    _g.feed(b, 'Roughness', 0.7)
    _mesh('Core', parts, [fin('core'), yarn], root)
    return root


# ------------------------------------------------------------------ grappling hook
def _claw(parent, k, open_):
    """One forged claw in its radial plane, hinged at the crown."""
    hinge = bpy.data.objects.new(f'claw {k}', None)
    hinge.empty_display_size = 0.02
    bpy.context.scene.collection.objects.link(hinge)
    hinge.parent = parent
    hinge['claw'] = k
    n = 34
    s = np.linspace(0, 1, n)
    ctrl = np.array([(-0.004, -0.012), (0.004, 0.012), (0.030, 0.031), (0.064, 0.024), (0.086, -0.012), (0.094, -0.058)])
    B = lambda t: sum(math.comb(5, i) * (1 - t) ** (5 - i) * t ** i * ctrl[i] for i in range(6))
    p = np.array([B(t) for t in s])
    tan = np.gradient(p, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    nor = np.stack([-tan[:, 1], tan[:, 0]], 1)
    wide = np.interp(s, [0, 0.12, 0.5, 0.85, 1], [0.0105, 0.0100, 0.0080, 0.0062, 0.0008])
    deep = np.interp(s, [0, 0.10, 0.35, 0.8, 1], [0.0085, 0.0095, 0.0085, 0.0060, 0.0006])
    sec = [(-1, -0.55), (-0.62, -1), (0.62, -1), (1, -0.55), (1, 0.15), (0.16, 1), (-0.16, 1), (-1, 0.15)]    # flat back, ridge inside
    v = []
    for i in range(n):
        for w, d in sec:
            q = p[i] - nor[i] * d * deep[i] * 0.55
            v.append((q[0], q[1], w * wide[i] * 0.5))
    m = len(sec)
    f = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n - 1) for j in range(m)]
    f += [tuple(range(m))[::-1], tuple(range((n - 1) * m, n * m))]
    bm = bmesh.new()
    vs = [bm.verts.new(q) for q in v]
    for q in f:
        bm.faces.new([vs[i] for i in q])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _obj('claw', bm, 'forged', hinge, smooth=28, bevel=0.0007, seg=2)
    for i in (20, 25):                                       # biting teeth on the inner face
        q, d = p[i] + nor[i] * -deep[i] * 0.45, p[i]
        o = plate('tooth', [tuple(q + tan[i] * 0.0045), tuple(q - tan[i] * 0.005), tuple(q - nor[i] * 0.0062 + tan[i] * 0.004)], 0.0032, 'steel', hinge, 'Z', bevel=0.0003)
        o['near'] = float(d[0])
    lathe('pin', [(0.0001, -0.0095), (0.0034, -0.0095), (0.0034, 0.0095), (0.0001, 0.0095)], 'steel', hinge, 'Z', 24, bevel=0.0005)
    hinge.rotation_mode = 'XYZ'
    return hinge


def set_claws(root, amount, frame=None):
    """0 swept back over the muzzle for launch, 1 locked open. Give a frame to key it."""
    fold = math.radians(-50) * (1 - amount)
    for h in root.children:
        if 'claw' in h:
            k = h['claw']
            turn = Matrix.Rotation(k * math.pi / 2 + math.pi / 4, 4, 'Y')
            m = turn @ Matrix.Translation((0.0165, 0.055, 0)) @ Matrix.Rotation(fold, 4, 'Z')
            h.location, h.rotation_euler = m.to_translation(), m.to_euler('XYZ', h.rotation_euler)
            if frame is not None:
                h.keyframe_insert('location', frame=frame)
                h.keyframe_insert('rotation_euler', frame=frame)
    return root


def hook(claws=1.0, cable=0.0):
    """The harness hook. Tip along +Y, 27 cm long with its tail, 22 cm across with its claws open and 13 cm swept back. cable adds that much wire rope behind."""
    r = _root('SABIT Hook')
    knurl = lambda a, q, h: q * (1 + 0.022 * max(math.sin(a * 24 + h * 2600), math.sin(a * 24 - h * 2600)))
    lathe('tip', [(0.0002, 0.158), (0.0022, 0.150), (0.0062, 0.126), (0.0078, 0.114), (0.0078, 0.108), (0.0060, 0.106)], 'steel', r, n=6 * 8,
          radius=lambda a, q, h: q * (1 - 0.13 * (0.5 + 0.5 * math.cos(a * 3)) * (h > 0.11)))
    lathe('shaft', [(0.006, 0.112), (0.0092, 0.1105), (0.0098, 0.108), (0.0098, 0.097), (0.0082, 0.095), (0.0082, 0.092), (0.0098, 0.090), (0.0098, 0.074), (0.012, 0.071), (0.012, 0.0)], 'gunmetal', r, bevel=0.0004)
    lathe('band', [(0.0098, 0.0895), (0.01035, 0.0890), (0.01035, 0.0775), (0.0098, 0.077)], 'orange', r, closed=False)
    lathe('crown', [(0.012, 0.070), (0.0165, 0.068), (0.0180, 0.064), (0.0180, 0.045), (0.0160, 0.041), (0.012, 0.040)], 'forged', r, bevel=0.0006,
          radius=lambda a, q, h: q * (1 - 0.16 * max(0, math.cos(4 * (a - math.pi / 4)) - 0.55) / 0.45 * (q > 0.013)))
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        turn = Matrix.Rotation(a, 3, 'Y')
        for s in (-1, 1):
            o = plate('lug', [(0.010, 0.043), (0.021, 0.047), (0.0235, 0.055), (0.021, 0.063), (0.010, 0.067)], 0.0034, 'forged', r, 'Z', s * 0.0073, bevel=0.0006)
            o.data.transform(turn.to_4x4())
        _claw(r, k, claws)
    lathe('spring', [(0.0128, 0.040), (0.0128, 0.014)], 'black', r, closed=False)
    t = np.linspace(0, 1, 420)
    p = np.stack([0.0142 * np.cos(t * 7 * math.tau), 0.0395 - t * 0.025, 0.0142 * np.sin(t * 7 * math.tau)], 1)
    _mesh('coil spring', [(*_tube(p, 0.0013, 10, 1.0), 0)], [fin('steel')], r)
    lathe('collar', [(0.012, 0.015), (0.0175, 0.0145), (0.0185, 0.013), (0.0185, 0.001), (0.0172, -0.001), (0.010, -0.001)], 'knurl', r, n=192, radius=lambda a, q, h: knurl(a, q, h) if q > 0.018 else q)
    lathe('swivel', [(0.0095, -0.001), (0.0095, -0.006), (0.0125, -0.0075), (0.0125, -0.016), (0.0100, -0.019), (0.004, -0.019)], 'steel', r, bevel=0.0005)
    t = np.linspace(0, 1, 80)
    eye = np.stack([0.0095 * np.sin(t * math.tau), -0.0275 - 0.0105 * np.cos(t * math.tau), 0 * t], 1)
    _mesh('eye', [(*_tube(eye, 0.0031, 16, 1.0), 0)], [fin('forged')], r)
    # thimble and swaged loop of the cable
    a = np.linspace(-2.45, 2.45, 90)
    loop = np.stack([0 * a, -0.0405 + 0.0085 * np.cos(a), 0.0085 * np.sin(a)], 1)
    legs = np.linspace(1, 0, 24)[:, None]
    top, bot = loop[-1], loop[0]
    e1, e0 = np.array([0, -0.064, 0.0028]), np.array([0, -0.064, -0.0028])
    path = np.r_[e0 + (bot - e0) * (1 - legs), loop[1:-1], top + (e1 - top) * (1 - legs)]
    rope(path, 'steel_cable', radius=0.0028, parent=r, name='loop')
    lathe('ferrule', [(0.0040, -0.058), (0.0066, -0.059), (0.0072, -0.061), (0.0072, -0.081), (0.0062, -0.083), (0.0035, -0.083)], 'galvanised', r, bevel=0.0005,
          radius=lambda a, q, h: q * (0.80 + 0.20 * abs(math.sin(a)) ** 0.7) * (1 - 0.06 * (0.5 + 0.5 * math.cos(h * 1570))))
    rope([(0, -0.080, 0), (0, -0.115 - cable, 0)], 'steel_cable', radius=0.0028, parent=r, name='tail')
    r['sabit_gear'] = 'hook'
    return set_claws(r, claws)


# ------------------------------------------------------------------ harness launcher
def launcher(loaded=True):
    """Hip launcher. Barrel along +Y, belt plate on -X. Drum with wound cable, gas bottle, motor and a folded hook in the muzzle."""
    r = _root('SABIT Launcher')
    box('body', (0.050, 0.190, 0.074), (0, 0.0, 0), 'polymer', r, 0.005)
    box('spine', (0.030, 0.205, 0.012), (0, 0.004, 0.041), 'black', r, 0.002)
    for i in range(9):
        box('rib', (0.034, 0.006, 0.006), (0, -0.075 + i * 0.0185, 0.0485), 'black', r, 0.0012)
    for i in range(6):
        box('vent', (0.0045, 0.0055, 0.030), (0.0245, 0.030 + i * 0.0105, 0.010), 'black', r, 0.0012, Matrix.Rotation(math.radians(18), 3, 'X'))
    box('cheek', (0.006, 0.074, 0.050), (0.0265, -0.050, 0.006), 'orange', r, 0.0022)
    box('light', (0.002, 0.046, 0.0035), (0.0300, -0.050, 0.024), 'glow', r, 0.0008)
    for y, z in ((-0.080, -0.012), (-0.020, -0.012), (-0.080, 0.024), (-0.020, 0.024), (0.085, -0.028), (0.085, 0.028)):
        bolt = lathe('bolt', [(0.0001, 0.0040), (0.0030, 0.0040), (0.0036, 0.0030), (0.0036, 0.0)], 'steel', r, 'X', 24, (0.0290 if y < 0.05 else 0.0245, y, z), bevel=0.0003)
        bolt['fixed'] = True
    # barrel, shroud and muzzle ring
    lathe('barrel', [(0.0225, 0.090), (0.0225, 0.215), (0.0220, 0.218), (0.0204, 0.218), (0.0198, 0.216), (0.0198, 0.09)], 'gunmetal', r, at=(0, 0, 0.012), bevel=0.0005)
    lathe('shroud', [(0.0225, 0.095), (0.0268, 0.097), (0.0268, 0.150), (0.0240, 0.154), (0.0225, 0.154)], 'polymer', r, at=(0, 0, 0.012), n=96, bevel=0.0006,
          radius=lambda a, q, h: q * (1 - 0.055 * (math.cos(a * 12) > 0.35) * (q > 0.024)))
    lathe('muzzle', [(0.0225, 0.198), (0.0255, 0.199), (0.0268, 0.202), (0.0268, 0.213), (0.0250, 0.216), (0.0225, 0.2165)], 'orange', r, at=(0, 0, 0.012), bevel=0.0005)
    # drum with real wound cable
    at = Vector((0.004, -0.045, -0.062))
    for s in (-1, 1):
        lathe('flange', [(0.006, s * 0.019 - 0.0018), (0.0465, s * 0.019 - 0.0018), (0.0480, s * 0.019), (0.0465, s * 0.019 + 0.0018), (0.006, s * 0.019 + 0.0018)], 'gunmetal', r, 'X', 96, at, bevel=0.0003,
              radius=lambda a, q, h: q * (1 - 0.055 * (math.cos(a * 10) > 0.75) * (q > 0.04)))
        for k in range(5):
            a = k / 5 * math.tau
            lathe('spoke', [(0.0001, s * 0.0212 - 0.0008), (0.0075, s * 0.0212 - 0.0008), (0.0075, s * 0.0212 + 0.0008), (0.0062, s * 0.0212 + 0.0008), (0.0060, s * 0.0205), (0.0001, s * 0.0205)], 'black', r, 'X', 32, at + Vector((0, math.cos(a) * 0.028, math.sin(a) * 0.028)))
    lathe('hub', [(0.001, -0.026), (0.0105, -0.026), (0.0125, -0.024), (0.0125, 0.024), (0.0105, 0.026), (0.001, 0.026)], 'steel', r, 'X', 6 * 8, at, bevel=0.0005)
    turns = 11 * 2
    t = np.linspace(0, turns, turns * 90)
    x = 0.0158 * (2 * np.abs((t / 11) % 2 - 1) - 1)
    rad = 0.036 + 0.0024 * np.floor(t / 11) + 0.0009 * np.clip((t % 11), 0, 1)
    wind = np.stack([x, np.cos(t * math.tau) * rad, np.sin(t * math.tau) * rad], 1) + np.array(at)
    rope(wind, 'steel_cable', radius=0.0014, parent=r, step=0.0022, name='wound cable')
    lathe('wound core', [(0.0345, -0.0172), (0.0345, 0.0172)], 'black', r, 'X', 48, at, closed=False)
    box('yoke', (0.0065, 0.030, 0.085), (0.0285, -0.045, -0.040), 'gunmetal', r, 0.002)
    box('yoke', (0.0065, 0.030, 0.085), (-0.0215, -0.045, -0.040), 'gunmetal', r, 0.002)
    # motor and cable guide
    lathe('motor', [(0.004, -0.003), (0.0185, -0.003), (0.0205, 0.0), (0.0205, 0.030), (0.0180, 0.033), (0.004, 0.033)], 'black', r, 'X', 96, (0.030, -0.045, -0.062), bevel=0.0006,
          radius=lambda a, q, h: q * (1 - 0.07 * (math.cos(a * 18) > 0) * (0.001 < h < 0.029 and q > 0.02)))
    lathe('motor cap', [(0.001, 0.0332), (0.0120, 0.0332), (0.0130, 0.0345), (0.0120, 0.0360), (0.001, 0.0360)], 'orange', r, 'X', 48, (0.030, -0.045, -0.062))
    for z in (-0.024, -0.036):
        lathe('roller', [(0.0045, -0.014), (0.0065, -0.013), (0.0045, 0.0), (0.0065, 0.013), (0.0045, 0.014)], 'steel', r, 'X', 32, (0.004, 0.045, z))
    box('guide', (0.040, 0.014, 0.030), (0.004, 0.056, -0.042), 'gunmetal', r, 0.0015)
    # gas bottle under the barrel
    lathe('bottle', [(0.0002, 0.166), (0.008, 0.165), (0.0150, 0.160), (0.0185, 0.150), (0.0190, 0.145), (0.0190, 0.050), (0.0170, 0.040), (0.0095, 0.033), (0.0095, 0.022), (0.002, 0.022)], 'grey', r, at=(0.0, 0.0, -0.040 - 0.020))
    lathe('bottle band', [(0.0190, 0.118), (0.01945, 0.1175), (0.01945, 0.1005), (0.0190, 0.100)], 'yellow', r, at=(0, 0, -0.060), closed=False)
    lathe('valve', [(0.004, 0.036), (0.0120, 0.035), (0.0125, 0.033), (0.0125, 0.024), (0.0115, 0.022), (0.004, 0.022)], 'brass', r, at=(0, 0, -0.060), n=6 * 6, bevel=0.0004, radius=lambda a, q, h: q * 0.93 / max(math.cos((a % (math.pi / 3)) - math.pi / 6), 0.88) if q > 0.01 else q)
    for y in (0.066, 0.140):
        lathe('clamp', [(0.0193, y - 0.0045), (0.0212, y - 0.004), (0.0212, y + 0.004), (0.0193, y + 0.0045)], 'steel', r, at=(0, 0, -0.060), closed=False)
        box('clamp post', (0.010, 0.008, 0.022 if y < 0.1 else 0.034), (0, y, -0.034 if y < 0.1 else -0.028), 'steel', r, 0.001)
    p = np.array([(0.0, 0.022, -0.060), (0.012, 0.012, -0.060), (0.026, 0.014, -0.052), (0.032, 0.030, -0.034), (0.031, 0.052, -0.020), (0.024, 0.066, -0.014)])
    u = np.linspace(0, 1, 60)
    hose = np.array([sum(math.comb(5, i) * (1 - q) ** (5 - i) * q ** i * p[i] for i in range(6)) for q in u])
    o = _mesh('hose', [(*_tube(hose, 0.0036, 16, 1 / 0.02), 0)], [fin('black')], r)
    o['fixed'] = True
    # belt plate
    box('belt plate', (0.005, 0.110, 0.082), (-0.031, -0.018, 0.010), 'gunmetal', r, 0.004)
    for z in (0.036, -0.016):
        box('belt loop', (0.007, 0.090, 0.008), (-0.038, -0.018, z), 'black', r, 0.0024)
    if loaded:
        h = hook(0.0)
        h.parent, h.location = r, (0, 0.200, 0.012)
        for o in list(h.children_recursive):
            if o.name.split('.')[0] in ('tail',):
                bpy.data.objects.remove(o)
    r['sabit_gear'] = 'launcher'
    return r


# ------------------------------------------------------------------ grenades
def _wrap_text(body, text, size, radius, z, mat, parent, facing=-90.0):
    """Stencil lettering bent round a cylinder."""
    cu = bpy.data.curves.new('stencil', 'FONT')
    cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = text, size, 'CENTER', 'CENTER', 4
    tmp = bpy.data.objects.new('stencil', cu)
    bpy.context.scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    bm = bmesh.new()
    bm.from_mesh(me)
    for _ in range(3):
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > size * 0.12], cuts=1)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    a0 = math.radians(facing)
    for v in bm.verts:
        a = a0 + v.co.x / radius
        v.co = ((radius + 0.00012) * math.cos(a), (radius + 0.00012) * math.sin(a), z + v.co.y)
    o = _obj('stencil', bm, mat, parent)
    bpy.data.meshes.remove(me)
    return o


def _fuse(r, z, reach, drop):
    """Fuse head, lever, split pin and ring, shared by all three. reach: lever stand-off from the axis; drop: its length."""
    f = _root('fuse')
    f.parent = r
    lathe('neck', [(0.0135, z - 0.001), (0.0142, z), (0.0142, z + 0.006), (0.0125, z + 0.0075)], 'steel', f, 'Z', 6 * 8, bevel=0.0004,
          radius=lambda a, q, h: q * 0.94 / max(math.cos((a % (math.pi / 3)) - math.pi / 6), 0.88))
    lathe('head', [(0.0110, z + 0.0075), (0.0118, z + 0.009), (0.0118, z + 0.021), (0.0105, z + 0.0235), (0.004, z + 0.0245)], 'gunmetal', f, 'Z', bevel=0.0005)
    box('block', (0.0175, 0.013, 0.013), (0.0055, 0, z + 0.0170), 'gunmetal', f, 0.0012)
    lever = _root('lever')
    lever.parent = r
    # pressed strip: over the head, out, then down the side
    c = [(-0.0125, z + 0.0205), (-0.0085, z + 0.0262), (0.004, z + 0.0268), (0.0145, z + 0.0262), (0.0210, z + 0.0215), (reach * 0.93, z + 0.006), (reach, z - 0.010), (reach + 0.0004, z - drop * 0.6), (reach + 0.0025, z - drop)]
    s = np.linspace(0, len(c) - 1, 90)
    path = np.stack([np.interp(s, range(len(c)), [q[i] for q in c]) for i in (0, 1)], 1)
    for _ in range(14):
        path[1:-1] = 0.25 * path[:-2] + 0.5 * path[1:-1] + 0.25 * path[2:]
    tn = np.gradient(path, axis=0)
    tn /= np.linalg.norm(tn, axis=1, keepdims=True)
    no = np.stack([-tn[:, 1], tn[:, 0]], 1)
    half = np.interp(np.linspace(0, 1, 90), [0, 0.08, 0.3, 0.42, 0.9, 1], [0.0045, 0.0078, 0.0078, 0.0056, 0.0060, 0.0035])
    prof = [(-1, -0.0016), (-1, 0.0), (-0.72, 0.0011), (0.72, 0.0011), (1, 0.0), (1, -0.0016), (0.85, -0.0016), (0.66, 0.0001), (-0.66, 0.0001), (-0.85, -0.0016)]
    v = [(path[i, 0] - (-no[i, 0]) * d, w * half[i], path[i, 1] - (-no[i, 1]) * d) for i in range(90) for w, d in prof]
    m = len(prof)
    fc = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(89) for j in range(m)] + [tuple(range(m))[::-1], tuple(range(89 * m, 90 * m))]
    bm = bmesh.new()
    vs = [bm.verts.new(q) for q in v]
    for q in fc:
        bm.faces.new([vs[i] for i in q])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _obj('strip', bm, 'olive' if r['sabit_gear'] == 'sabog' else 'galvanised', lever, smooth=40, bevel=0.0002, seg=2)
    lathe('hinge', [(0.0001, -0.0085), (0.0018, -0.0085), (0.0018, 0.0085), (0.0001, 0.0085)], 'steel', f, 'Y', 20, (-0.0105, 0, z + 0.0205))
    pin = _root('pin')
    pin.parent = r
    px, pz = 0.0110, z + 0.0185
    lathe('split pin', [(0.0001, -0.0170), (0.0010, -0.0170), (0.0010, 0.0135), (0.0001, 0.0135)], 'galvanised', pin, 'Y', 16, (px, 0, pz))
    t = np.linspace(0, 1, 120)
    R = 0.0125
    tilt = Matrix.Rotation(math.radians(24), 3, 'Y') @ Matrix.Rotation(math.radians(12), 3, 'X')
    ring = []
    for j in (0, 1):                                         # a split key ring has two turns
        q = np.stack([R * np.sin((t + j) * math.tau), 0 * t + (t + j - 1) * 0.0018, -R * np.cos((t + j) * math.tau)], 1)
        ring.append(q)
    ring = np.concatenate([ring[0][:-1], ring[1]])
    ring = np.array([tilt @ Vector(q) for q in ring]) + np.array([px, -0.0172, pz - R + 0.0016])
    _mesh('ring', [(*_tube(ring, 0.00085, 12, 1.0), 0)], [fin('steel')], pin)
    return f, lever, pin


def _sabog(r):
    body = _root('body')
    body.parent = r
    n, rows, cols, H, R = 260, 150, 10, 0.074, 0.0305
    prof = []
    for i in range(rows + 1):
        q = i / rows
        z = q * H
        e = abs(q * 2 - 1)
        prof.append((R * (1 - e ** 3.4) ** (1 / 2.3) if e < 1 else 0.0, z))
    prof = [(max(q, 0.010), z) for q, z in prof]

    def cut(a, q, h):
        u = (a / math.tau * cols + 0.5 * (int(h / H * 5.999) % 2) * 0) % 1
        w = (h / H * 6) % 1
        g = lambda x: math.exp(-((min(x, 1 - x)) / 0.085) ** 2)
        inside = min(1, max(0, (h - 0.006) / 0.004)) * min(1, max(0, (H - 0.007 - h) / 0.004))
        return q - 0.0026 * max(g(u), g(w)) * inside
    lathe('shell', prof, 'enamel', body, 'Z', n, radius=cut)
    lathe('mark', [(0.0150, H - 0.0035), (0.0185, H - 0.0045), (0.0185, H - 0.0028), (0.0150, H - 0.0010)], 'yellow', body, 'Z', closed=False)
    _fuse(r, H - 0.002, 0.0345, 0.058)
    return body


def _usok(r):
    body = _root('body')
    body.parent = r
    H, R = 0.112, 0.0295
    lathe('can', [(0.0265, 0.0012), (0.0290, 0.0), (0.0308, 0.0012), (0.0308, 0.0036), (R, 0.0052), (R, H - 0.0052), (0.0308, H - 0.0036), (0.0308, H - 0.0012), (0.0290, H), (0.0268, H - 0.0014), (0.0262, H - 0.0040), (0.010, H - 0.0030)], 'grey', body, 'Z', 128)
    lathe('base', [(0.001, 0.0030), (0.0266, 0.0030), (0.0266, 0.0012)], 'grey', body, 'Z', 64, closed=False)
    lathe('band', [(R + 0.0001, 0.078), (R + 0.0001, 0.094)], 'orange', body, 'Z', 128, closed=False)
    lathe('band', [(R + 0.0001, 0.0735), (R + 0.0001, 0.0760)], 'orange', body, 'Z', 128, closed=False)
    for k in range(4):
        a = k / 4 * math.tau + math.pi / 4
        lathe('port', [(0.0001, H - 0.0024), (0.0031, H - 0.0024), (0.0040, H - 0.0014), (0.0045, H - 0.0024), (0.0045, H - 0.0045)], 'black', body, 'Z', 32, (0.0195 * math.cos(a), 0.0195 * math.sin(a), 0))
    _wrap_text(body, 'USOK', 0.0155, R, 0.055, 'white', body)
    _wrap_text(body, 'SMOKE / ORANGE', 0.0050, R, 0.0435, 'white', body)
    _wrap_text(body, 'SB-LOT 09', 0.0050, R, 0.036, 'white', body)
    _fuse(r, H - 0.0035, 0.0335, 0.088)
    return body


def _kidlat(r):
    body = _root('body')
    body.parent = r
    H, R = 0.104, 0.0225
    hexa = lambda a, q, h: q * 0.90 / max(math.cos((a % (math.pi / 3)) - math.pi / 6), 0.87)
    tube = lathe('sleeve', [(R, 0.010), (R, H - 0.010), (R - 0.0024, H - 0.010), (R - 0.0024, 0.010), (R, 0.010)], 'black', body, 'Z', 96, closed=False)
    bm = bmesh.new()
    for j in range(4):
        for k in range(6):
            a = (k + 0.5 * (j % 2)) / 6 * math.tau
            m = Matrix.Rotation(a, 4, 'Z') @ Matrix.Translation((R, 0, 0.024 + j * 0.0187)) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
            bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=0.0061, radius2=0.0061, depth=0.014, matrix=m)
    cut = _obj('cutter', bm, 'black')
    md = tube.modifiers.new('Ports', 'BOOLEAN')
    md.operation, md.object, md.solver = 'DIFFERENCE', cut, 'EXACT'
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tube.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    tube.modifiers.clear()
    tube.data = me
    me.set_sharp_from_angle(angle=math.radians(35))
    m = tube.modifiers.new('Bevel', 'BEVEL')
    m.width, m.segments, m.limit_method, m.angle_limit = 0.0005, 2, 'ANGLE', math.radians(40)
    bpy.data.objects.remove(cut)
    lathe('inner', [(0.0165, 0.010), (0.0165, H - 0.010)], 'galvanised', body, 'Z', 64, closed=False)
    lathe('inner band', [(0.0167, 0.047), (0.0167, 0.057)], 'violet', body, 'Z', 64, closed=False)
    for z0, s in ((0.0, 1), (H, -1)):
        lathe('cap', [(0.004, z0), (0.0262, z0), (0.0275, z0 + s * 0.0015), (0.0275, z0 + s * 0.0100), (0.0258, z0 + s * 0.0125), (0.0195, z0 + s * 0.0125)][::s], 'gunmetal', body, 'Z', 6 * 16, radius=hexa, bevel=0.0005)
    _fuse(r, H - 0.001, 0.0315, 0.080)
    return body


def grenade(kind='sabog'):
    """sabog: segmented blast shell. usok: smoke canister. kidlat: ported flash tube. Returns the root empty, base at Z = 0."""
    r = _root(f'SABIT {GRENADES[kind]}')
    r['sabit_gear'] = kind
    {'sabog': _sabog, 'usok': _usok, 'kidlat': _kidlat}[kind](r)
    return r


def explode(root, amount=1.0):
    """Lifts the fuse, lever and pin away from a grenade. 0 puts it back together."""
    move = {'fuse': (0, 0, 0.032), 'lever': (0.030, 0, 0.034), 'pin': (0.006, -0.034, 0.040)}
    for o in root.children:
        k = o.name.split('.')[0]
        if k in move:
            o.location = Vector(move[k]) * amount
    return root


def pull_pin(root, start=1):
    """Keys the ring and pin sliding out, then the lever springing off. Returns the last frame."""
    fps = bpy.context.scene.render.fps
    p = {o.name.split('.')[0]: o for o in root.children}
    for k, t, loc, rot in (('pin', 0, (0, 0, 0), (0, 0, 0)), ('pin', 0.18, (0, -0.045, 0.004), (0.2, 0, 0.3)), ('pin', 0.45, (0.02, -0.16, 0.03), (0.9, 0.4, 1.2)),
                           ('lever', 0.40, (0, 0, 0), (0, 0, 0)), ('lever', 0.52, (0.03, 0, 0.05), (0, 0.9, 0)), ('lever', 0.95, (0.35, 0.02, 0.02), (0.6, 5.5, 0.4))):
        o, f = p[k], start + t * fps
        o.rotation_mode = 'XYZ'
        o.location, o.rotation_euler = loc, rot
        o.keyframe_insert('location', frame=f)
        o.keyframe_insert('rotation_euler', frame=f)
    return int(start + 0.95 * fps)
