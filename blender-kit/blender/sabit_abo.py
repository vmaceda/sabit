"""SABIT Abo (Bicol under the volcano): finished blocks, props, vehicles, looks, and GLB export.

    import sabit_stage as ss, sabit_abo as sa
    mods = ss.load("stages/abo/blockout/modules.json")
    sa.block(ss.module(mods, "straight-a"))
    sa.prop("buried_car", (4, 0, 0), turn=0.4)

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
        'volcanic_ash': 3.0,
        'lava_rock': 3.0,
        'ash_dusted_yero': 2.0,
        'scorched_plaster': 2.0,
        'viaduct_concrete': 2.0,
        'dark_timber': 2.0,
        'rusted_yero': 2.0,
        'jeepney_paint': 2.0,
    })
else:
    si = sk = ss = None

LIMIT = 25000

ASH = 'volcanic_ash'
LAVA_ROCK = 'lava_rock'
YERO = 'ash_dusted_yero'
PLASTER = 'scorched_plaster'
CONCRETE = 'viaduct_concrete'
TIMBER = 'dark_timber'
LAVA = 'lava'
STEEL = 'steel'
TENT = 'tent'
PAINT = 'jeepney_paint'
DARK = 'dark'
RUBBER = 'rubber'
GLASS = 'glass'

TILE = {
    ASH: 3.0,
    LAVA_ROCK: 3.0,
    YERO: 2.0,
    PLASTER: 2.0,
    CONCRETE: 2.0,
    TIMBER: 2.0,
    PAINT: 2.0,
}

I3 = np.eye(3)
PLASTER_TINTS = ['#8a8178', '#7d756d', '#968d83', '#736c65', '#8f867c']


def lin(h):
    return si.lin(h)


def _rnd(*k):
    return si._rnd(*k)


def _turn_y(a):
    return si._turn_y(a)


def abo_material(name):
    """Creates or returns an Abo PBR material named literally `name`."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name in TILE:
        weather = {ASH: 0.0, LAVA_ROCK: 0.05, YERO: 0.15, PLASTER: 0.25, CONCRETE: 0.30, TIMBER: 0.35}.get(name, 0.20)
        m = sk.pbr(name, relief='bump', weather=weather)
        m.name = name
    elif name == LAVA:
        m = sk.pbr(LAVA_ROCK, relief='bump', weather=0.0)
        m.name = LAVA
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

    if name == LAVA:
        ember_path = os.path.join(_KIT, 'textures', 'lava_rock', 'lava_rock_ember_mask.jpg')
        if os.path.exists(ember_path):
            uv = t.nodes.new('ShaderNodeTexCoord').outputs['UV']
            mp = t.nodes.new('ShaderNodeMapping')
            mp.vector_type = 'POINT'
            mp.inputs['Scale'].default_value = (1.0 / 3.0, 1.0 / 3.0, 1.0)
            t.links.new(uv, mp.inputs['Vector'])
            img = bpy.data.images.load(ember_path, check_existing=True)
            img.colorspace_settings.name = 'Non-Color'
            tex = t.nodes.new('ShaderNodeTexImage')
            tex.image = img
            t.links.new(mp.outputs['Vector'], tex.inputs['Vector'])
            ramp = t.nodes.new('ShaderNodeValToRGB')
            ramp.color_ramp.elements[0].position = 0.25
            ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
            ramp.color_ramp.elements[1].position = 0.85
            ramp.color_ramp.elements[1].color = (1.0, 0.24, 0.02, 1.0)
            t.links.new(tex.outputs['Color'], ramp.inputs['Fac'])
            t.links.new(ramp.outputs['Color'], b.inputs['Emission Color'])
            b.inputs['Emission Strength'].default_value = 4.5
        else:
            b.inputs['Emission Color'].default_value = (1.0, 0.24, 0.02, 1.0)
            b.inputs['Emission Strength'].default_value = 2.0
    elif name == STEEL:
        b.inputs['Roughness'].default_value = 0.48
        b.inputs['Metallic'].default_value = 0.82
    elif name == TENT:
        b.inputs['Roughness'].default_value = 0.86
        b.inputs['Metallic'].default_value = 0.0
    elif name == DARK:
        b.inputs['Roughness'].default_value = 0.14
        b.inputs['Metallic'].default_value = 0.05
    elif name == RUBBER:
        b.inputs['Roughness'].default_value = 0.88
        b.inputs['Metallic'].default_value = 0.0
    elif name == GLASS:
        b.inputs['Roughness'].default_value = 0.28
        b.inputs['Metallic'].default_value = 0.05
        if 'Transmission Weight' in b.inputs:
            b.inputs['Transmission Weight'].default_value = 0.55
    return m


class AboModel(si.Model if si else object):
    """si.Model subclass that assigns Abo materials, adds prism/cylinder/dome/arch/quad, and merges per material."""

    def quad(self, mat, p0, p1, p2, p3, tint=(1, 1, 1)):
        self.add(mat, [p0, p1, p2, p3], [(0, 1, 2, 3)], tint=tint, uv='wall', smooth=True)

    def prism(self, mat, w, h, d, at=(0, 0, 0), turn=I3, tint=(1, 1, 1)):
        hw, hh, hd = w * 0.5, h * 0.5, d * 0.5
        v = [(-hw, -hh, -hd), (-hw, -hh, hd), (-hw, hh, 0), (hw, -hh, -hd), (hw, -hh, hd), (hw, hh, 0)]
        f = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (0, 2, 5, 3)]
        self.add(mat, v, f, at=at, turn=turn, tint=tint, uv='wall')

    def cylinder(self, mat, r_bot, r_top, h, at=(0, 0, 0), turn=I3, tint=(1, 1, 1), segs=12):
        rb, rt = max(r_bot, 0.002), max(r_top, 0.002)
        rings = [(rb, -h * 0.5), (rt, h * 0.5)]
        self.lathe(mat, rings, segs, at=at, turn=turn, tint=tint, caps=(True, True))

    def dome(self, mat, rx, h, rz, at=(0, 0, 0), turn=I3, tint=(1, 1, 1), rings=5, segs=12):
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

    def arch(self, mat, span, rise, depth, at=(0, 0, 0), turn=I3, tint=(1, 1, 1), segs=8):
        """Arch spandrel header spanning [-span/2, span/2] with semicircular cutout up to `rise`."""
        hw, hd = span * 0.5, depth * 0.5
        v, f = [], []
        for iz, z in enumerate((-hd, hd)):
            for k in range(segs + 1):
                ang = math.pi * k / segs
                ax = -math.cos(ang) * hw
                ay = math.sin(ang) * rise - rise * 0.5
                v.append((ax, ay, z))
                v.append((ax, rise * 0.5, z))
        stride = (segs + 1) * 2
        for k in range(segs):
            i0, i1 = k * 2, (k + 1) * 2
            f.append((i0, i1, i1 + 1, i0 + 1))
            f.append((stride + i0, stride + i0 + 1, stride + i1 + 1, stride + i1))
            f.append((i0, stride + i0, stride + i1, i1))
            f.append((i0 + 1, i1 + 1, stride + i1 + 1, stride + i0 + 1))
        self.add(mat, v, f, at=at, turn=turn, tint=tint, uv='wall')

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
            me.materials.append(abo_material(mat))
            o = bpy.data.objects.new(f'{name} {mat}', me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
        return root


# ------------------------------------------------------------------ ash accumulation helper
def add_ash_on_surface(m, w, d, at, R=I3, normal_y=1.0, height_y=0.0, under_eave=False, depth=0.14, round_shape=False):
    """Places volcanic ash accumulation from face normal and height; none under eaves."""
    if under_eave or normal_y < 0.45 or w < 0.25 or d < 0.25:
        return
    slope_factor = max(0.25, min(1.0, (normal_y - 0.35) / 0.65))
    height_factor = 1.0 if height_y < 2.0 else (0.78 if height_y < 8.0 else 0.55)
    t = max(0.03, min(0.26, depth * slope_factor * height_factor))
    inset = min(0.18, min(w, d) * 0.10)
    if round_shape:
        m.dome(ASH, (w - inset) * 0.5, t * 1.15, (d - inset) * 0.5, at, R, np.ones(3), rings=3, segs=12)
    else:
        m.box(ASH, w - inset, t, d - inset, at + R @ np.array([0.0, t * 0.45, 0.0]), R, np.ones(3), bevel=min(0.05, t * 0.45), skip=('-y',))


def _ash_mound(m, w, h, d, at, R=I3, seed=1.0, segs=10):
    """Sculpted volcanic ash drift mound (used for wind drifts and buried bases)."""
    m.dome(ASH, w * 0.5, h, d * 0.5, at, R, np.ones(3), rings=max(4, segs // 2), segs=segs)


# ------------------------------------------------------------------ building & landmark builders
def _building_box(m, i, lean=False):
    """Scorched plaster house/shopfront with blown ledges, soot-rimmed recessed windows, and ash on flat roofs."""
    w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    at = np.array([i['x'], i['y'], i['z']], float)
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    tint = lin(PLASTER_TINTS[int(_rnd(i['x'], i['z'], 7) * 53) % len(PLASTER_TINTS)]) / lin('#8a8178')
    m.box(PLASTER, w, h, d, at, R, tint, bevel=0.02 if min(w, d) > 0.5 else 0.0)

    if lean or h < 2.8 or min(w, d) < 2.0:
        return

    # Flat roof parapet & ash layer on top if no pitched roof covers it
    for sx in (-w / 2.0 + 0.14, w / 2.0 - 0.14):
        m.box(PLASTER, 0.22, 0.28, d, at + R @ np.array([sx, h / 2.0 + 0.14, 0.0]), R, tint * 0.88, skip=('-y',))
    for sz in (-d / 2.0 + 0.14, d / 2.0 - 0.14):
        m.box(PLASTER, w - 0.44, 0.28, 0.22, at + R @ np.array([0.0, h / 2.0 + 0.14, sz]), R, tint * 0.88, skip=('-y',))

    floors = max(1, min(3, round(h / 3.2)))
    faces = [
        (0.0, d, w / 2.0, abs(i['x'] + w / 2.0)),
        (math.pi, d, w / 2.0, abs(i['x'] - w / 2.0)),
        (math.pi / 2, w, d / 2.0, abs(i['z'] + d / 2.0)),
        (-math.pi / 2, w, d / 2.0, abs(i['z'] - d / 2.0)),
    ]
    for ang, span, half_n, edge_dist in faces:
        if edge_dist > 15.6:
            continue
        fR = R @ _turn_y(ang)
        cols = max(1, min(3, int(span / 2.8)))
        step = span / (cols + 0.4)
        for fl in range(floors):
            fy = -h / 2.0 + 1.5 + fl * 3.1
            if fy + 1.0 > h / 2.0:
                continue
            # Continuous belt ledge with thin ash catch
            m.box(CONCRETE, 0.16, 0.14, span * 0.96, at + fR @ np.array([half_n + 0.04, fy - 0.72, 0.0]), fR, np.array([0.85, 0.83, 0.80]), skip=('-x',))
            add_ash_on_surface(m, 0.16, span * 0.92, at + fR @ np.array([half_n + 0.04, fy - 0.65, 0.0]), fR, normal_y=1.0, height_y=at[1] + fy, depth=0.06)
            for c in range(cols):
                fz = (c - (cols - 1) * 0.5) * step
                # Dark scorched window recess + timber/yero shutter frame
                m.box(DARK, 0.10, 1.35, 1.05, at + fR @ np.array([half_n - 0.01, fy + 0.05, fz]), fR, np.array([0.16, 0.15, 0.14]), skip=('-x',))
                m.box(TIMBER, 0.14, 1.45, 0.10, at + fR @ np.array([half_n + 0.03, fy + 0.05, fz - 0.55]), fR, np.array([0.45, 0.36, 0.28]), skip=('-x',))
                m.box(TIMBER, 0.14, 1.45, 0.10, at + fR @ np.array([half_n + 0.03, fy + 0.05, fz + 0.55]), fR, np.array([0.45, 0.36, 0.28]), skip=('-x',))
                m.box(CONCRETE, 0.18, 0.16, 1.28, at + fR @ np.array([half_n + 0.04, fy + 0.78, fz]), fR, np.array([0.75, 0.73, 0.70]), skip=('-x',))


def _pitched_yero_roof(m, i, lean=False):
    """Ash-dusted corrugated yero gable roof with ridge cap and light ash drift."""
    w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    at = np.array([i['x'], i['y'], i['z']], float)
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    m.prism(YERO, w, h, d, at, R, np.ones(3))
    if not lean and min(w, d) > 2.5:
        m.box(YERO, w + 0.12, 0.10, 0.24, at + R @ np.array([0.0, h / 2.0 + 0.03, 0.0]), R, np.array([0.85, 0.82, 0.79]))
        # Thin ash drift on roof slopes (normal_y < 1 -> thin)
        slope = math.atan2(h, d * 0.5)
        sR = R @ ss._turn(0.0, slope, 0.0)
        add_ash_on_surface(m, w * 0.9, d * 0.44, at + R @ np.array([0.0, h * 0.12, d * 0.23]), sR, normal_y=math.cos(slope), height_y=at[1] + h, depth=0.08)


def _watchtower_tier(m, at, R, w, h, d, stone_tint, arch_cols=2, lean=False):
    """Civic stone watchtower tier with open arches, corner quoins, and cornice ledge (NOT a church)."""
    if lean:
        m.box(CONCRETE, w, h, d, at, R, stone_tint)
        return
    pil_w = max(0.75, w * 0.16)
    wall_t = max(0.65, w * 0.14)
    # 4 corner stone piers
    for sx in (-1, 1):
        for sz in (-1, 1):
            px = sx * (w / 2.0 - pil_w / 2.0)
            pz = sz * (d / 2.0 - pil_w / 2.0)
            m.box(CONCRETE, pil_w, h, pil_w, at + R @ np.array([px, 0.0, pz]), R, stone_tint, bevel=0.03)
    # Upper spandrel / lintel ring above open arches
    lintel_h = max(0.75, h * 0.24)
    arch_h = h - lintel_h
    for ang, span, half_n in ((0.0, d, w / 2.0), (math.pi, d, w / 2.0), (math.pi / 2, w, d / 2.0), (-math.pi / 2, w, d / 2.0)):
        fR = R @ _turn_y(ang)
        m.box(CONCRETE, wall_t, lintel_h, span - pil_w * 1.4, at + fR @ np.array([half_n - wall_t / 2.0, h / 2.0 - lintel_h / 2.0, 0.0]), fR, stone_tint * 0.94)
        # Central pier if wide enough for double open arches
        if arch_cols >= 2 and span > 5.8:
            m.box(CONCRETE, wall_t * 0.9, arch_h, pil_w * 0.85, at + fR @ np.array([half_n - wall_t / 2.0, -h / 2.0 + arch_h / 2.0, 0.0]), fR, stone_tint * 0.96, bevel=0.02)
            for side in (-1, 1):
                az = side * (span - pil_w * 2.0) * 0.25
                aw = (span - pil_w * 2.8) * 0.45
                if aw > 0.7:
                    m.arch(CONCRETE, aw, arch_h * 0.34, wall_t * 0.85, at + fR @ np.array([half_n - wall_t / 2.0, h / 2.0 - lintel_h - arch_h * 0.17, az]), fR @ _turn_y(math.pi / 2), stone_tint * 0.90)
        else:
            aw = span - pil_w * 2.0
            if aw > 0.8:
                m.arch(CONCRETE, aw, arch_h * 0.36, wall_t * 0.85, at + fR @ np.array([half_n - wall_t / 2.0, h / 2.0 - lintel_h - arch_h * 0.18, 0.0]), fR @ _turn_y(math.pi / 2), stone_tint * 0.90)
    # Interior floor slab inside the watchtower
    m.box(CONCRETE, w - wall_t * 1.4, 0.24, d - wall_t * 1.4, at + R @ np.array([0.0, -h / 2.0 + 0.12, 0.0]), R, stone_tint * 0.82)


def _edge_ash_slope(m, w, d, lean=False):
    """Steep volcanic ash slope in natural stepped benches with branching gullies (not a flat wall)."""
    nx = 18 if (not lean and w > 12) else 7
    nz = 14 if not lean else 6
    xs = np.linspace(-w * 0.5, w * 0.5, nx)
    zs = np.linspace(-d * 0.5, d * 0.5, nz)
    grid = np.zeros((nz, nx, 3), float)
    for iz, z in enumerate(zs):
        t = (d * 0.5 - z) / max(d, 1e-6)  # 0 at south (+z), 1 at north (-z)
        for ix, x in enumerate(xs):
            # Stepped natural benches + gully channels
            step = t * 9.5 + 0.55 * math.sin(t * 4.0 * math.pi)
            gully = -0.65 * (0.5 + 0.5 * math.sin(x * 0.55 + t * 2.1)) * math.sin(t * math.pi)
            y = max(-0.08, step + gully)
            grid[iz, ix] = (x, y, z)
    for iz in range(nz - 1):
        for ix in range(nx - 1):
            p00, p10, p11, p01 = grid[iz, ix], grid[iz, ix + 1], grid[iz + 1, ix + 1], grid[iz + 1, ix]
            mat = LAVA_ROCK if ((iz % 3 == 1) and ((ix + iz) % 4 == 0) and not lean) else ASH
            m.quad(mat, p00, p10, p11, p01, np.ones(3))
    # Close base skirt
    m.box(ASH, w, 0.20, d, np.array([0.0, -0.10, 0.0]), I3, np.ones(3))


# ------------------------------------------------------------------ main block builder
def block(data, lean=False):
    """Builds one Abo module with ash accumulation, architectural detail, COL_ boxes, and empties."""
    name = data['name']
    role = data.get('role', '')
    m = AboModel()

    if role == 'edge':
        w, d = data['size']
        _edge_ash_slope(m, w, d, lean=lean)
    else:
        tower_tier = 0
        for idx, i in enumerate(data.get('items', [])):
            shp, mat = i['shape'], i['material']
            w, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
            at = np.array([i['x'], i['y'], i['z']], float)
            R = ss._turn(i['yaw'], i['rx'], i['rz'])

            if name == 'landmark' and mat == 'stone' and shp == 'box' and h > 1.2:
                _watchtower_tier(m, at, R, w, h, d, lin('#77706a'), arch_cols=2 if tower_tier < 2 else 1, lean=lean)
                tower_tier += 1
            elif name == 'landmark' and mat == 'stone' and shp == 'box' and h <= 1.2:
                m.box(CONCRETE, w, h, d, at, R, lin('#77706a') * 0.9, bevel=0.03)
                add_ash_on_surface(m, w, d, at + R @ np.array([0.0, h / 2.0, 0.0]), R, normal_y=1.0, height_y=at[1], depth=0.14)
            elif mat == 'scorched_plaster' and shp == 'box':
                _building_box(m, i, lean=lean)
            elif mat == 'ash_dusted_yero' and shp == 'prism':
                _pitched_yero_roof(m, i, lean=lean)
            elif mat == 'lava':
                m.box(LAVA, w, h, d, at, R, np.ones(3))
            elif mat == 'lava_rock':
                if shp == 'box':
                    m.box(LAVA_ROCK, w, h, d, at, R, np.ones(3), bevel=0.04 if min(w, h, d) > 0.3 else 0.0)
                elif shp == 'dome':
                    m.dome(LAVA_ROCK, w * 0.5, h, d * 0.5, at, R, np.ones(3), rings=4 if lean else 6, segs=8 if lean else 12)
                else:
                    m.cylinder(LAVA_ROCK, w * 0.5, i.get('top', w * 0.5), h, at, R, np.ones(3), segs=10)
            elif mat == 'tent':
                if shp == 'prism':
                    m.prism(TENT, w, h, d, at, R, lin('#6f7a5a'))
                    if not lean:
                        # Tent ridge & guy-line poles
                        for sx in (-w * 0.45, 0.0, w * 0.45):
                            m.cylinder(STEEL, 0.04, 0.04, h + 1.8, at + R @ np.array([sx, -h * 0.35, 0.0]), R, lin('#6d6f70'), segs=6)
                else:
                    m.box(TENT, w, h, d, at, R, lin('#6f7a5a'))
            elif mat == 'steel':
                if shp == 'cylinder':
                    m.cylinder(STEEL, w * 0.5, max(0.02, i.get('top', w * 0.5) * 0.5), h, at, R, lin('#6d6f70'), segs=8 if lean else 12)
                else:
                    m.box(STEEL, w, h, d, at, R, lin('#6d6f70'), bevel=0.02 if min(w, h, d) > 0.25 else 0.0)
            elif mat == 'timber':
                m.box(TIMBER, w, h, d, at, R, np.ones(3), bevel=0.015 if min(w, h, d) > 0.15 else 0.0)
            elif mat == 'stone':
                m.box(CONCRETE, w, h, d, at, R, lin('#77706a'), bevel=0.02)
            else:
                # volcanic_ash
                if shp == 'cylinder':
                    m.cylinder(ASH, w * 0.5, max(0.05, i.get('top', w * 0.5) * 0.5), h, at, R, np.ones(3), segs=10 if lean else 18)
                elif shp == 'dome':
                    _ash_mound(m, w, h, d, at, R, seed=idx + 1, segs=8 if lean else 12)
                elif shp == 'prism':
                    m.prism(ASH, w, h, d, at, R, np.ones(3))
                else:
                    m.box(ASH, w, h, d, at, R, np.ones(3))

    # Add suspended wires from plan if present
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
                m.cylinder(DARK, 0.025, 0.025, dist, mid, _turn_y(yaw) @ ss._turn(0.0, pitch + math.pi / 2, 0.0), np.array([0.08, 0.08, 0.08]), segs=5)

    root = m.objects(name)
    root['role'] = role

    # Collision boxes COL_<surface>_<n>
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
    # Base module requires at least 8 SPAWN_ points
    if role == 'base' and len(spawns_flat) < 8:
        for extra in range(len(spawns_flat), 8):
            ang = (extra / 8.0) * 2.0 * math.pi
            _empty(f'SPAWN_{extra:02d}', {'x': math.cos(ang) * 4.0, 'y': 0.1, 'z': math.sin(ang) * 4.0})
    for idx, p in enumerate(data.get('lights', [])):
        _empty(f'LIGHT_{idx:02d}', p)
    if not data.get('lights') and role != 'edge':
        _empty('LIGHT_00', {'x': 0.0, 'y': 4.8, 'z': 0.0})
    for idx, v in enumerate(data.get('vehicles', [])):
        _empty(f'VEHICLE_{v["kind"]}_{idx:02d}', v, v.get('yaw', 0.0))

    return root


# ------------------------------------------------------------------ props & vehicles
PROPS = {
    'sandbags': (2.2, 1.1, 0.9),
    'lava_boulder': (2.0, 1.5, 1.7),
    'buried_car': (1.9, 1.1, 4.2),
    'concrete_block': (2.4, 1.1, 0.7),
    'school_desk': (0.7, 0.8, 0.6),
    'water_drum': (0.6, 0.9, 0.6),
    'window_frame': (1.4, 1.4, 0.12),
    'relief_boxes': (1.2, 1.0, 1.0),
    'hanging_wire': (6.0, 0.8, 0.4),
    'dead_tree': (1.6, 4.5, 1.6),
    'bus': (2.5, 3.1, 10.5),
    'gas_tank_trailer': (2.4, 3.0, 8.0),
    'jeepney': (2.0, 2.6, 6.0),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    """Builds a standalone Abo prop or vehicle centred on X/Z with base at Z=0 (Blender up)."""
    m = AboModel()
    if name == 'sandbags':
        for row in range(4):
            y = 0.14 + row * 0.23
            cols = 4 if row % 2 == 0 else 3
            for c in range(cols):
                x = (c - (cols - 1) * 0.5) * 0.54
                m.box(TENT, 0.50, 0.22, 0.42, np.array([x, y, -0.18 + (row % 2) * 0.10]), I3, lin('#8b8375'), bevel=0.07)
                m.box(TENT, 0.50, 0.22, 0.42, np.array([x, y, 0.20 - (row % 2) * 0.10]), I3, lin('#837b6d'), bevel=0.07)
        add_ash_on_surface(m, 2.0, 0.75, np.array([0.0, 0.94, 0.0]), depth=0.08)

    elif name == 'lava_boulder':
        m.dome(LAVA_ROCK, 0.98, 1.45, 0.84, np.array([0.0, 0.0, 0.0]), I3, np.ones(3), rings=5, segs=12)
        m.dome(LAVA_ROCK, 0.65, 0.95, 0.62, np.array([0.32, 0.0, 0.18]), I3, np.array([0.9, 0.88, 0.86]), rings=4, segs=8)
        add_ash_on_surface(m, 0.95, 0.80, np.array([0.0, 1.32, 0.0]), depth=0.07, round_shape=True)

    elif name == 'buried_car':
        R = ss._turn(0.0, 0.12, -0.10)
        # Half-buried sedan: lower body, sloped hood/trunk, cabin with angled windshield, wind-scoop ash berm
        m.box(PAINT, 1.78, 0.52, 4.10, np.array([0.0, 0.36, 0.0]), R, lin('#6f7478'), bevel=0.07)
        m.box(PAINT, 1.46, 0.44, 1.75, np.array([0.0, 0.78, -0.20]), R, lin('#666b6f'), bevel=0.08)
        m.box(GLASS, 1.40, 0.32, 1.50, np.array([0.0, 0.78, -0.20]), R, np.array([0.16, 0.18, 0.20]), bevel=0.02)
        m.box(STEEL, 1.80, 0.12, 0.18, np.array([0.0, 0.26, 2.02]), R, lin('#585a5c'))
        m.box(STEEL, 1.80, 0.12, 0.18, np.array([0.0, 0.26, -2.02]), R, lin('#585a5c'))
        add_ash_on_surface(m, 1.35, 1.65, np.array([0.0, 0.98, -0.20]), R, normal_y=0.98, height_y=1.0, depth=0.06, round_shape=True)
        # Wind-scoured ash scoop around buried lower chassis
        m.dome(ASH, 0.95, 0.28, 2.05, np.array([0.0, 0.0, 0.0]), I3, np.ones(3), rings=3, segs=12)

    elif name == 'concrete_block':
        m.box(CONCRETE, 2.38, 0.98, 0.68, np.array([0.0, 0.49, 0.0]), I3, lin('#77706a'), bevel=0.04)
        m.box(CONCRETE, 1.90, 0.14, 0.48, np.array([0.0, 1.01, 0.0]), I3, lin('#6f6963'), bevel=0.02)
        add_ash_on_surface(m, 1.9, 0.48, np.array([0.0, 1.06, 0.0]), depth=0.06)

    elif name == 'school_desk':
        # Tilted half-buried school desk with ash scoop
        R = ss._turn(0.0, 0.08, 0.12)
        m.box(TIMBER, 0.68, 0.05, 0.56, np.array([0.0, 0.72, 0.0]), R, np.ones(3), bevel=0.01)
        m.box(TIMBER, 0.64, 0.18, 0.48, np.array([0.0, 0.58, 0.0]), R, np.array([0.85, 0.82, 0.78]))
        for lx in (-0.28, 0.28):
            for lz in (-0.22, 0.22):
                m.box(STEEL, 0.04, 0.70, 0.04, np.array([lx, 0.35, lz]), R, lin('#6d6f70'))
        add_ash_on_surface(m, 0.66, 0.54, np.array([0.0, 0.75, 0.0]), R, depth=0.05)

    elif name == 'water_drum':
        m.cylinder(STEEL, 0.29, 0.29, 0.88, np.array([0.0, 0.44, 0.0]), I3, lin('#586a76'), segs=16)
        for ry in (0.28, 0.60, 0.86):
            m.cylinder(STEEL, 0.30, 0.30, 0.03, np.array([0.0, ry, 0.0]), I3, lin('#4e5d67'), segs=16)
        add_ash_on_surface(m, 0.50, 0.50, np.array([0.0, 0.87, 0.0]), depth=0.04, round_shape=True)

    elif name == 'window_frame':
        m.box(TIMBER, 1.38, 0.10, 0.11, np.array([0.0, 0.05, 0.0]), I3, np.ones(3))
        m.box(TIMBER, 1.38, 0.10, 0.11, np.array([0.0, 1.33, 0.0]), I3, np.ones(3))
        m.box(TIMBER, 0.10, 1.36, 0.11, np.array([-0.64, 0.69, 0.0]), I3, np.ones(3))
        m.box(TIMBER, 0.10, 1.36, 0.11, np.array([0.64, 0.69, 0.0]), I3, np.ones(3))
        m.box(TIMBER, 0.05, 1.24, 0.07, np.array([0.0, 0.69, 0.0]), I3, np.ones(3))
        m.box(TIMBER, 1.24, 0.05, 0.07, np.array([0.0, 0.69, 0.0]), I3, np.ones(3))

    elif name == 'relief_boxes':
        m.box(TIMBER, 0.58, 0.48, 0.54, np.array([-0.28, 0.24, -0.20]), I3, lin('#a89378'), bevel=0.015)
        m.box(TIMBER, 0.54, 0.46, 0.50, np.array([0.30, 0.23, 0.22]), I3, lin('#9e896f'), bevel=0.015)
        m.box(TIMBER, 0.56, 0.44, 0.52, np.array([-0.02, 0.72, 0.04]), _turn_y(0.24), lin('#b39e82'), bevel=0.015)
        add_ash_on_surface(m, 0.54, 0.50, np.array([-0.02, 0.94, 0.04]), _turn_y(0.24), depth=0.05)

    elif name == 'hanging_wire':
        segs = 10
        for s in range(segs):
            t0, t1 = s / segs, (s + 1) / segs
            x0, x1 = (t0 - 0.5) * 5.9, (t1 - 0.5) * 5.9
            y0 = 0.76 - 0.68 * (1.0 - (2.0 * t0 - 1.0) ** 2)
            y1 = 0.76 - 0.68 * (1.0 - (2.0 * t1 - 1.0) ** 2)
            z0 = 0.24 * math.sin(t0 * math.pi) - 0.12
            z1 = 0.24 * math.sin(t1 * math.pi) - 0.12
            mid = np.array([(x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5])
            dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
            ang_z = math.atan2(dy, dx)
            ang_y = math.atan2(dz, math.hypot(dx, dy))
            m.cylinder(DARK, 0.03, 0.03, math.sqrt(dx * dx + dy * dy + dz * dz) + 0.02, mid, _turn_y(-ang_y) @ ss._turn(0.0, 0.0, ang_z + math.pi / 2), np.array([0.1, 0.1, 0.1]), segs=6)

    elif name == 'dead_tree':
        m.cylinder(TIMBER, 0.20, 0.11, 2.7, np.array([0.0, 1.35, 0.0]), I3, lin('#3a332c'), segs=8)
        branches = [((0.0, 2.3, 0.0), 0.7, 0.5, 1.6), ((0.0, 2.6, 0.0), -0.6, 2.6, 1.5), ((0.0, 2.5, 0.0), 0.5, 4.4, 1.4), ((0.0, 2.7, 0.0), 0.15, 1.2, 1.8)]
        for base_pt, tilt, yaw, blen in branches:
            bR = _turn_y(yaw) @ ss._turn(0.0, tilt, 0.0)
            m.cylinder(TIMBER, 0.09, 0.03, blen, np.array(base_pt) + bR @ np.array([0.0, blen * 0.5, 0.0]), bR, lin('#3a332c'), segs=6)

    elif name == 'bus':
        # Half-buried provincial bus with wind scoop
        m.box(PAINT, 2.46, 2.55, 10.35, np.array([0.0, 1.65, 0.0]), I3, lin('#8c7a62'), bevel=0.10)
        m.box(GLASS, 2.48, 0.85, 8.80, np.array([0.0, 2.15, 0.35]), I3, np.array([0.18, 0.20, 0.22]))
        m.box(STEEL, 2.48, 0.28, 10.40, np.array([0.0, 0.48, 0.0]), I3, lin('#4d4d4d'))
        for wx in (-1.10, 1.10):
            for wz in (-3.2, 3.1):
                m.cylinder(RUBBER, 0.44, 0.44, 0.26, np.array([wx, 0.44, wz]), ss._turn(0.0, 0.0, math.pi / 2), np.array([0.1, 0.1, 0.1]), segs=12)
        add_ash_on_surface(m, 2.35, 10.1, np.array([0.0, 2.93, 0.0]), depth=0.16)
        _ash_mound(m, 2.4, 0.40, 10.0, np.array([0.0, 0.0, 0.0]), segs=10)

    elif name == 'gas_tank_trailer':
        m.box(STEEL, 2.35, 0.35, 7.90, np.array([0.0, 0.88, 0.0]), I3, lin('#585a5c'))
        m.cylinder(STEEL, 1.02, 1.02, 7.40, np.array([0.0, 1.98, 0.0]), ss._turn(0.0, math.pi / 2, 0.0), lin('#8b8680'), segs=16)
        for wx in (-1.05, 1.05):
            for wz in (-2.6, -1.5, 2.4):
                m.cylinder(RUBBER, 0.46, 0.46, 0.28, np.array([wx, 0.46, wz]), ss._turn(0.0, 0.0, math.pi / 2), np.array([0.1, 0.1, 0.1]), segs=12)
        add_ash_on_surface(m, 1.5, 7.0, np.array([0.0, 2.94, 0.0]), depth=0.10)

    elif name == 'jeepney':
        m.box(PAINT, 1.94, 1.48, 4.35, np.array([0.0, 1.38, -0.55]), I3, lin('#76828b'), bevel=0.06)
        m.box(PAINT, 1.78, 0.92, 1.65, np.array([0.0, 1.02, 2.10]), I3, lin('#6f7982'), bevel=0.06)
        m.box(STEEL, 1.96, 0.16, 4.45, np.array([0.0, 2.22, -0.55]), I3, lin('#7a7875'))
        m.box(GLASS, 1.66, 0.48, 0.08, np.array([0.0, 1.68, 1.45]), ss._turn(0.0, -0.18, 0.0), np.array([0.20, 0.22, 0.24]))
        for wx in (-0.88, 0.88):
            for wz in (-1.65, 1.75):
                m.cylinder(RUBBER, 0.38, 0.38, 0.24, np.array([wx, 0.38, wz]), ss._turn(0.0, 0.0, math.pi / 2), np.array([0.1, 0.1, 0.1]), segs=12)
        add_ash_on_surface(m, 1.88, 4.3, np.array([0.0, 2.30, -0.55]), depth=0.14)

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
    w = bpy.context.scene.world or bpy.data.worlds.new('StudioWorld')
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get('Background')
    if bg:
        bg.inputs['Color'].default_value = (0.38, 0.38, 0.39, 1.0)
        bg.inputs['Strength'].default_value = energy
    bpy.ops.object.light_add(type='SUN', location=(20, -25, 35))
    sun = bpy.context.object
    sun.data.energy = 1.8
    from mathutils import Vector
    sun.rotation_euler = (Vector((0, 0, 0)) - Vector((20, -25, 35))).to_track_quat('-Z', 'Y').to_euler()
    v = bpy.context.scene.view_settings
    v.view_transform, v.look, v.exposure = 'AgX', 'AgX - Medium High Contrast', 0.0


def _volcano_backdrop(bearing_deg=20.0, dist=750.0):
    """Adds a far smoking volcano cone in its own collection for look renders only."""
    col = bpy.data.collections.new('VolcanoBackdrop')
    bpy.context.scene.collection.children.link(col)
    rad = math.radians(bearing_deg)
    vx, vy = math.sin(rad) * dist, math.cos(rad) * dist
    m = AboModel()
    # Stratovolcano cone: wide base skirt, mid flank, glowing crater summit (let sky clouds form the plume)
    m.cylinder(LAVA_ROCK, 340.0, 150.0, 140.0, np.array([vx, 70.0, -vy]), I3, lin('#322e2d'), segs=24)
    m.cylinder(LAVA_ROCK, 150.0, 42.0, 130.0, np.array([vx, 205.0, -vy]), I3, lin('#2a2625'), segs=24)
    m.cylinder(LAVA, 34.0, 42.0, 14.0, np.array([vx, 268.0, -vy]), I3, np.ones(3), segs=18)
    obj = m.objects('VolcanoCone')
    for ch in [obj] + list(obj.children):
        for c in list(ch.users_collection):
            c.objects.unlink(ch)
        col.objects.link(ch)
    return col


def render_eye_level_straight(out_path):
    _clear_scene()
    mods = ss.load(os.path.join(_KIT, 'stages/abo/blockout/modules.json'))
    block(ss.module(mods, 'straight-a'))
    ss.person((0, 0, 0.0))
    _studio_world()
    _gpu_cycles(48, 1280, 720)
    _add_cam('EyeCam', (0.0, -14.0, 1.7), (0.0, 6.0, 2.8), lens=26.0)
    bpy.context.scene.render.image_settings.file_format = 'JPEG'
    bpy.context.scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)


def render_module_tiles(scratch_dir):
    os.makedirs(scratch_dir, exist_ok=True)
    mods = ss.load(os.path.join(_KIT, 'stages/abo/blockout/modules.json'))
    for mod in mods['modules']:
        name = mod['name']
        _clear_scene()
        block(ss.module(mods, name))
        ss.person((0, -2, 0))
        _studio_world()
        _gpu_cycles(32, 768, 540)
        if name == 'landmark':
            _add_cam('ModCam', (-36.0, -48.0, 32.0), (2.0, 0.0, 4.5), lens=32.0)
        elif mod['role'] == 'edge':
            _add_cam('ModCam', (-18.0, -26.0, 18.0), (0.0, 0.0, 3.0), lens=32.0)
        else:
            _add_cam('ModCam', (-28.0, -34.0, 26.0), (0.0, 0.0, 2.5), lens=34.0)
        bpy.context.scene.render.image_settings.file_format = 'JPEG'
        bpy.context.scene.render.filepath = os.path.join(scratch_dir, f'{name}.jpg')
        bpy.ops.render.render(write_still=True)


def compose_module_sheet(scratch_dir):
    from PIL import Image, ImageDraw, ImageFont
    brief = json.load(open(os.path.join(_KIT, 'stages/abo/brief.json')))
    sheet = Image.new('RGB', (3840, 2160), (30, 32, 35))
    draw = ImageDraw.Draw(sheet)
    f_h1 = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 64) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()
    f_sub = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 30) if os.path.exists(r'C:\Windows\Fonts\arial.ttf') else ImageFont.load_default()
    f_lbl = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 26) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()

    draw.text((80, 44), 'ABO: SEVENTEEN BLOCKS', fill=(235, 236, 238), font=f_h1)
    draw.text((82, 120), 'Bicol town under the volcano. Three-quarter view with 1.8 m figure for scale.', fill=(170, 174, 180), font=f_sub)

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
        draw.text((px, py + th + 6), lbl, fill=(220, 222, 226), font=f_lbl)

    out = os.path.join(_KIT, 'stages/abo/module_sheet.jpg')
    sheet.save(out, quality=94)
    print('Saved:', out)


def render_prop_tiles(scratch_dir):
    os.makedirs(scratch_dir, exist_ok=True)
    brief = json.load(open(os.path.join(_KIT, 'stages/abo/brief.json')))
    all_props = brief['props'] + brief['vehicles']
    for item in all_props:
        name = item['name']
        w, h, d = item['size_m_w_h_d']
        _clear_scene()
        prop(name, (0, 0, 0))
        _studio_world(energy=1.0)
        _gpu_cycles(32, 840, 540)
        span = max(w, h, d)
        _add_cam('PropCam', (-span * 1.45, -span * 1.55, max(1.2, h * 0.95 + span * 0.45)), (0.0, 0.0, h * 0.45), lens=38.0)
        bpy.context.scene.render.image_settings.file_format = 'JPEG'
        bpy.context.scene.render.filepath = os.path.join(scratch_dir, f'{name}.jpg')
        bpy.ops.render.render(write_still=True)


def compose_prop_sheet(scratch_dir):
    from PIL import Image, ImageDraw, ImageFont
    brief = json.load(open(os.path.join(_KIT, 'stages/abo/brief.json')))
    all_props = brief['props'] + brief['vehicles']
    sheet = Image.new('RGB', (3840, 2160), (30, 32, 35))
    draw = ImageDraw.Draw(sheet)
    f_h1 = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 64) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()
    f_lbl = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 28) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()

    draw.text((80, 44), 'ABO: PROPS & VEHICLES', fill=(235, 236, 238), font=f_h1)
    cols, rows = 5, 3
    tw, th = 680, 520
    ox, oy, gx, gy = 80, 175, 40, 90
    for idx, item in enumerate(all_props):
        c, r = idx % cols, idx // cols
        px, py = ox + c * (tw + gx), oy + r * (th + gy)
        tile = Image.open(os.path.join(scratch_dir, f'{item["name"]}.jpg')).convert('RGB').resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(tile, (px, py))
        w, h, d = item['size_m_w_h_d']
        draw.text((px, py + th + 10), f'{item["name"]} ({w} x {h} x {d} m)', fill=(220, 222, 226), font=f_lbl)

    out = os.path.join(_KIT, 'stages/abo/prop_sheet.jpg')
    sheet.save(out, quality=94)
    print('Saved:', out)


def render_look_views():
    import sabit_look as sl
    brief = json.load(open(os.path.join(_KIT, 'stages/abo/brief.json')))
    mods = ss.load(os.path.join(_KIT, 'stages/abo/blockout/modules.json'))
    renders_dir = os.path.join(_KIT, 'stages/abo/renders')
    os.makedirs(renders_dir, exist_ok=True)

    for time_name in brief['times']:
        _clear_scene()
        # Landmark at origin, straight-a to north (+32 Y), crossing-a to south (-32 Y), dense blocks flanking
        lm = block(ss.module(mods, 'landmark'))
        sa_blk = block(ss.module(mods, 'straight-a'))
        sa_blk.location = (0.0, 32.0, 0.0)
        ca_blk = block(ss.module(mods, 'crossing-a'))
        ca_blk.location = (0.0, -32.0, 0.0)
        da_blk = block(ss.module(mods, 'dense-a'))
        da_blk.location = (-48.0, 0.0, 0.0)
        db_blk = block(ss.module(mods, 'dense-b'))
        db_blk.location = (48.0, 0.0, 0.0)

        p = sl.look('abo', time_name)
        _volcano_backdrop(p.get('glow_from', 20.0))

        # Recolour horizon grass plain to dark volcanic ash
        hor = bpy.data.objects.get('SABIT Look Horizon')
        if hor and hor.data.materials:
            hm = hor.data.materials[0]
            hb = next((n for n in hm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if hb:
                for ln in list(hb.inputs['Base Color'].links):
                    hm.node_tree.links.remove(ln)
                hb.inputs['Base Color'].default_value = (*lin('#4b4845'), 1.0)
                hb.inputs['Roughness'].default_value = 0.94

        # Place warm lamps at LIGHT_ empties + volcano rim glow for glowing_night
        lamp_level = p.get('lamps', 0.25 if time_name == 'ash_noon' else 0.7)
        if lamp_level > 0:
            for obj in list(bpy.data.objects):
                if obj.name.startswith('LIGHT_'):
                    ld = bpy.data.lights.new(f'Lamp_{obj.name}', 'POINT')
                    ld.energy = 1400.0 * lamp_level
                    ld.color = (1.0, 0.44, 0.14)
                    ld.shadow_soft_size = 0.4
                    lo = bpy.data.objects.new(f'Lamp_{obj.name}', ld)
                    lo.location = obj.matrix_world.translation
                    bpy.context.scene.collection.objects.link(lo)

        _gpu_cycles(48, 1920, 1080)
        cams = brief['cameras_for_landmark_blender_axes']
        for cname in ('wide', 'street', 'roof'):
            c = cams[cname]
            at = list(c['at'])
            if cname == 'roof':
                at[2] = at[2] + 4.0  # clear parapet/roofline
            _add_cam(f'Cam_{cname}', at, c['to'], lens=c['lens'])
            bpy.context.scene.render.image_settings.file_format = 'JPEG'
            bpy.context.scene.render.filepath = os.path.join(renders_dir, f'{time_name}_{cname}.jpg')
            bpy.ops.render.render(write_still=True)


def compose_env_sheet():
    from PIL import Image, ImageDraw, ImageFont
    brief = json.load(open(os.path.join(_KIT, 'stages/abo/brief.json')))
    renders_dir = os.path.join(_KIT, 'stages/abo/renders')
    tex_dir = os.path.join(_KIT, 'textures')
    sheet = Image.new('RGB', (3840, 2160), (26, 28, 30))
    draw = ImageDraw.Draw(sheet)
    f_h1 = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 60) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()
    f_lbl = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 26) if os.path.exists(r'C:\Windows\Fonts\arialbd.ttf') else ImageFont.load_default()

    draw.text((80, 42), 'ABO: ENVIRONMENT, LOOKS & PALETTE', fill=(235, 236, 238), font=f_h1)
    rw, rh = 1140, 640
    ox, oy, gx, gy = 80, 140, 50, 75
    for ri, t in enumerate(brief['times']):
        for ci, c in enumerate(('wide', 'street', 'roof')):
            px, py = ox + ci * (rw + gx), oy + ri * (rh + gy)
            im = Image.open(os.path.join(renders_dir, f'{t}_{c}.jpg')).convert('RGB').resize((rw, rh), Image.Resampling.LANCZOS)
            sheet.paste(im, (px, py))
            draw.text((px, py + rh + 8), f'{t} — {c}', fill=(215, 218, 222), font=f_lbl)

    # Bottom strip: 3 material close-ups + palette hex swatches
    by = 1580
    for idx, tname in enumerate(('volcanic_ash', 'lava_rock', 'scorched_plaster')):
        px = 80 + idx * 420
        im = Image.open(os.path.join(tex_dir, tname, f'{tname}_basecolor.jpg')).convert('RGB').resize((360, 360), Image.Resampling.LANCZOS)
        sheet.paste(im, (px, by))
        draw.text((px, by + 370), tname, fill=(215, 218, 222), font=f_lbl)

    pal_x = 1420
    for idx, (k, hx) in enumerate(brief['palette'].items()):
        c, r = idx % 5, idx // 5
        sx, sy = pal_x + c * 460, by + r * 210
        draw.rectangle([sx, sy, sx + 160, sy + 140], fill=hx, outline=(220, 220, 220), width=2)
        draw.text((sx + 175, sy + 45), f'{k}\n{hx}', fill=(225, 225, 228), font=f_lbl)

    out = os.path.join(_KIT, 'stages/abo/environment_sheet.jpg')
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
    # Export without images: clear image links from BSDFs temporarily or export material_mode='PLACEHOLDER'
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
    glb_dir = os.path.join(_KIT, 'stages/abo/glb')
    os.makedirs(glb_dir, exist_ok=True)
    brief = json.load(open(os.path.join(_KIT, 'stages/abo/brief.json')))
    mods = ss.load(os.path.join(_KIT, 'stages/abo/blockout/modules.json'))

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
    brief = json.load(open(os.path.join(_KIT, 'stages/abo/brief.json')))
    mods = ss.load(os.path.join(_KIT, 'stages/abo/blockout/modules.json'))
    for idx, mod in enumerate(mods['modules']):
        c, r = idx % 5, idx // 5
        rt = block(ss.module(mods, mod['name']))
        rt.location = (c * 45.0, r * 45.0, 0.0)
    for idx, item in enumerate(brief['props'] + brief['vehicles']):
        rt = prop(item['name'], (idx * 12.0, -35.0, 0.0))
    bpy.ops.file.make_paths_relative()
    out = os.path.join(_KIT, 'stages/abo/abo.blend')
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print('Saved:', out)


def verify_glbs():
    glb_dir = os.path.join(_KIT, 'stages/abo/glb')
    _clear_scene()
    for idx, gname in enumerate(('landmark_lod0.glb', 'prop_bus.glb', 'prop_jeepney.glb')):
        bpy.ops.import_scene.gltf(filepath=os.path.join(glb_dir, gname))
        bpy.context.selected_objects[0].location = (idx * 40.0, 0.0, 0.0)
    _studio_world()
    _gpu_cycles(32, 1280, 720)
    _add_cam('VerCam', (40.0, -55.0, 26.0), (40.0, 0.0, 3.0), lens=32.0)
    bpy.context.scene.render.image_settings.file_format = 'JPEG'
    bpy.context.scene.render.filepath = os.path.join(_KIT, 'stages/abo/glb_three.jpg')
    bpy.ops.render.render(write_still=True)

    # Joint check: straight-a and crossing-a side by side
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
    bpy.context.scene.render.filepath = os.path.join(_KIT, 'stages/abo/joint_check.jpg')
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
