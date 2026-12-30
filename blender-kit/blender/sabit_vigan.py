"""SABIT Vigan: finished blocks and props, built on the game's own plan.

    import sabit_stage as ss, sabit_vigan as sv
    mods = ss.load("stages/vigan/blockout/modules.json")
    sv.block(ss.module(mods, "straight-a"))
    sv.prop("burnay_jar", (4, 0, 0), turn=0.4)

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
        'vigan_brick': 2.0,
        'whitewash_peeling': 2.0,
        'narra_wood': 1.6,
        'cobble_dry': 2.0,
        'clay_roof_tile': 2.0,
        'capiz_shell': 0.64,
        'lime_plaster': 2.0,
        'leaf_cards': 1.0,
    })
    si.TIMBER = 'narra_wood'
    si.PLASTER = 'whitewash_peeling'
else:
    si = sk = ss = None

CELL = 32.0
LIMIT = 25000

BRICK = 'vigan_brick'
WHITEWASH = 'whitewash_peeling'
NARRA = 'narra_wood'
COBBLE = 'cobble_dry'
ROOF = 'clay_roof_tile'
SHELL = 'capiz_shell'
CAPIZ_UNLIT = 'capiz_unlit'
PLASTER = 'lime_plaster'
LEAF = 'leaf_cards'
METAL = 'metal'
PAINT = 'paint'
DARK = 'dark'
RUBBER = 'rubber'
CLOTH = 'cloth'
GLOW = 'glow'
CLAY = 'clay'

TILE = {
    BRICK: 2.0,
    WHITEWASH: 2.0,
    NARRA: 1.6,
    COBBLE: 2.0,
    ROOF: 2.0,
    SHELL: 0.64,
    PLASTER: 2.0,
    LEAF: 1.0,
}
if si is not None:
    si.TILE.update(TILE)
    si.TIMBER = NARRA
    si.PLASTER = WHITEWASH

IRON = (0.025, 0.027, 0.030)
I3 = np.eye(3)

# Warm lime-wash tints so neighbouring houses vary subtly in noon light
WALL_TINTS = ['#efe8d8', '#e8dec8', '#f2ebdc', '#e2d5bc', '#ebe2cf']
BRICK_TINTS = ['#ffffff', '#f4ebe4', '#efe2d8', '#fae8de']


def lin(h):
    return si.lin(h)


def _rnd(*k):
    return si._rnd(*k)


def _turn_y(a):
    return si._turn_y(a)


def vigan_material(name):
    """Creates or returns a Vigan PBR material named literally `name` (matches texture set folder)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name in TILE and name != LEAF:
        weather = {SHELL: 0.0, COBBLE: 0.0, BRICK: 0.28, WHITEWASH: 0.24, NARRA: 0.14}.get(name, 0.20)
        m = sk.pbr(name, relief='bump', weather=weather)
        m.name = name
    elif name == CAPIZ_UNLIT:
        m = sk.pbr(SHELL, relief='bump', weather=0.0)
        m.name = CAPIZ_UNLIT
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

    if name == LEAF:
        img = t.nodes.new('ShaderNodeTexImage')
        img.image = bpy.data.images.load(os.path.join(sk.TEX, LEAF, f'{LEAF}_basecolor.png'), check_existing=True)
        t.links.new(times(img.outputs[0], tint.outputs[0]).outputs[2], colour)
        t.links.new(img.outputs[1], b.inputs['Alpha'])
        b.inputs['Roughness'].default_value = 0.55
    elif name == METAL:
        b.inputs['Roughness'].default_value = 0.42
        b.inputs['Metallic'].default_value = 1.0
    elif name == PAINT:
        b.inputs['Roughness'].default_value = 0.24
        b.inputs['Metallic'].default_value = 0.14
        if 'Coat Weight' in b.inputs:
            b.inputs['Coat Weight'].default_value = 0.45
            b.inputs['Coat Roughness'].default_value = 0.10
    elif name == DARK:
        b.inputs['Roughness'].default_value = 0.06
        b.inputs['Metallic'].default_value = 0.10
        if 'Coat Weight' in b.inputs:
            b.inputs['Coat Weight'].default_value = 0.70
            b.inputs['Coat Roughness'].default_value = 0.04
    elif name == RUBBER:
        b.inputs['Roughness'].default_value = 0.82
        b.inputs['Metallic'].default_value = 0.0
    elif name == CLOTH:
        b.inputs['Roughness'].default_value = 0.84
        b.inputs['Metallic'].default_value = 0.0
    elif name == GLOW:
        b.inputs['Roughness'].default_value = 0.12
        b.inputs['Metallic'].default_value = 0.0
        t.links.new(tint.outputs[0], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = 1.6
    elif name == CLAY:
        b.inputs['Roughness'].default_value = 0.38
        b.inputs['Metallic'].default_value = 0.0
        noise = t.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 28.0
        noise.inputs['Detail'].default_value = 3
        bump = t.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.12
        bump.inputs['Distance'].default_value = 0.002
        t.links.new(noise.outputs[0], bump.inputs['Height'])
        t.links.new(bump.outputs[0], b.inputs['Normal'])
    elif name == WHITEWASH:
        # Subtle large-scale world variation so repeated peeling patches do not tile visibly
        pos = t.nodes.new('ShaderNodeNewGeometry')
        noise = t.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 0.14
        noise.inputs['Detail'].default_value = 4
        t.links.new(pos.outputs['Position'], noise.inputs['Vector'])
        tone = t.nodes.new('ShaderNodeMapRange')
        tone.inputs[1].default_value, tone.inputs[2].default_value = 0.35, 0.72
        tone.inputs[3].default_value, tone.inputs[4].default_value = 0.92, 1.06
        t.links.new(noise.outputs[0], tone.inputs[0])
        x = times(colour.links[0].from_socket, (1.0, 0.99, 0.97, 1.0))
        x.clamp_result = False
        t.links.new(tone.outputs[0], x.inputs[0])
        t.links.new(x.outputs[2], colour)
    return m


class ViganModel(si.Model if si else object):
    """si.Model subclass that writes Vigan materials instead of Intramuros materials."""

    def objects(self, name, parent=None):
        self._part_planes()
        self._part_planes()
        root = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(root)
        root.parent = parent
        for mat, p in self.parts.items():
            mat_name = WHITEWASH if mat == PLASTER else mat
            v = np.vstack(p.v)
            v = np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)
            f3 = np.vstack(p.f3) if p.f3 else np.zeros((0, 3), int)
            f4 = np.vstack(p.f4) if p.f4 else np.zeros((0, 4), int)
            join = lambda a, b, k: np.vstack([np.concatenate(q).reshape(-1, k) for q in (a, b) if q])
            uv, nn, col = join(p.u3, p.u4, 2), join(p.n3, p.n4, 3), join(p.c3, p.c4, 3)
            me = bpy.data.meshes.new(f'{name} {mat_name}')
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
            me.materials.append(vigan_material(mat_name))
            o = bpy.data.objects.new(f'{name} {mat_name}', me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
        return root


# ------------------------------------------------------------------ geometry helpers
def _box_bounds(i):
    t = abs(math.sin(i.get('yaw', 0.0))) > 0.7
    w, d = (i['d'], i['w']) if t else (i['w'], i['d'])
    return (i['x'] - w / 2, i['x'] + w / 2, i['y'] - i['h'] / 2, i['y'] + i['h'] / 2, i['z'] - d / 2, i['z'] + d / 2)


def _blocked_fn(items):
    boxes = []
    for i in items:
        mat = i['material'].partition('#')[0]
        if i['shape'] == 'box' and mat in (BRICK, WHITEWASH, 'stone', 'adobe') and i['h'] > 2.0 and not i['rx'] and not i['rz']:
            boxes.append(_box_bounds(i))
    b = np.array(boxes).reshape(-1, 6) if boxes else np.zeros((0, 6))

    def test(p, out, wall):
        k = 0 if abs(out[0]) > 0.5 else 2
        if abs((wall[k] + CELL / 2) % CELL - CELL / 2) < 0.14:
            return True
        if not len(b):
            return False
        return bool(((b[:, 0] < p[0]) & (p[0] < b[:, 1]) & (b[:, 2] < p[1]) & (p[1] < b[:, 3]) & (b[:, 4] < p[2]) & (p[2] < b[:, 5])).any())
    return test


def _carriage_doors(items):
    """Collect narrow narra_wood door slabs on the ground floor so the brick wall carves arches for them."""
    doors = []
    for i in items:
        mat = i['material'].partition('#')[0]
        if i['shape'] == 'box' and mat == NARRA and 2.5 <= i['h'] <= 3.6 and min(i['w'], i['d']) < 0.35 and max(i['w'], i['d']) >= 2.2:
            doors.append(i)
    return doors


def _capiz_bands(items):
    """Collect upper-floor capiz window bands so the whitewash wall carves deep recessed galleries."""
    bands = []
    for i in items:
        mat = i['material'].partition('#')[0]
        if i['shape'] == 'box' and mat == 'capiz' and 1.2 <= i['h'] <= 2.6 and min(i['w'], i['d']) < 0.35:
            bands.append(i)
    return bands


def _overlaps_face(pos, normal, candidates):
    """True if any candidate box lies near the wall surface `pos` (with outward normal)."""
    for c in candidates:
        x0, x1, y0, y1, z0, z1 = _box_bounds(c)
        if not (y0 <= pos[1] <= y1):
            continue
        if abs(normal[0]) > 0.5:
            if abs(pos[0] - (x0 + x1) / 2) < 0.9 and z0 <= pos[2] <= z1:
                return c
        else:
            if abs(pos[2] - (z0 + z1) / 2) < 0.9 and x0 <= pos[0] <= x1:
                return c
    return None


def _vigan_ground_floor(m, i, blocked, doors, lean=False):
    """Brick ground storey with wide arched carriage doors, barred windows, pilasters and plinth."""
    pick = _rnd(i['x'], i['z'], i['w'])
    brick_tint = lin(BRICK_TINTS[int(pick * 37) % len(BRICK_TINTS)])
    trim = (WHITEWASH, lin('#e5dac4'))
    door_tint = lin(['#5a3521', '#4b2d1b', '#663c24', '#3f2618'][int(pick * 97) % 4]) / lin('#5a3521')

    for at, R, a0, a1, h, open_, k in si._bays(i, blocked):
        w = a1 - a0
        r = _rnd(at[0] + a0, at[2] + a1, k)
        P = lambda s, y, n: np.asarray(at) + R @ np.array([s, y, n])
        c = (a0 + a1) / 2

        if not open_ or w < 1.7:
            si._rects(m, BRICK, brick_tint, at, R, [(a0, a1, 0, h)])
            continue

        mid_p = P(c, 1.6, 0)
        door_item = _overlaps_face(mid_p, np.round(R[:, 2]), doors)
        has_door = door_item is not None or (r < 0.30 and w > 3.1)

        if has_door and w > 2.8:
            # Wide Vigan carriage door (3.0 m wide arch)
            half = min(1.38, w * 0.40)
            spring = 2.05
            dep = 0.38
            si._arch(m, BRICK, brick_tint, at, R, a0, a1, h, half, spring, dep, 8, trim)
            arc = [(-half, 0)] + [(-math.cos(q / 8 * math.pi) * half, spring + math.sin(q / 8 * math.pi) * half) for q in range(9)] + [(half, 0)]
            m.add(NARRA, [(a, y, 0) for a, y in arc], [tuple(range(len(arc)))[::-1]], P(c, 0, -0.28), R, door_tint, uv=[(a / 1.6, y / 1.6) for a, y in arc])
            for s in (-1, 1):
                for y, hh in ((0.18, 0.22), (1.05, 0.14), (1.92, 0.14)):
                    m.box(NARRA, half - 0.10, hh, 0.06, P(c + s * half * 0.5, y, -0.24), R, door_tint, skip=('-z',))
                m.box(NARRA, 0.10, spring, 0.07, P(c + s * 0.055, spring / 2, -0.235), R, door_tint, skip=('-z', '-y'))
                # Iron ring pull & carriage studs
                m.box(METAL, 0.06, 0.16, 0.05, P(c + s * 0.18, 1.15, -0.19), R, IRON)
                if not lean:
                    for ry in (0.45, 1.50):
                        for rx in (0.28, 0.72):
                            m.box(METAL, 0.04, 0.04, 0.02, P(c + s * rx * half, ry, -0.21), R, IRON, skip=('-z',))
            # Side plinth strips around the arch
            for s in (-1, 1):
                pw = (w - (2 * half + 0.52)) / 2
                if pw > 0.1:
                    m.box(PLASTER, pw, 0.38, 0.06, P(c + s * (w / 2 - pw / 2), 0.19, 0.03), R, trim[1] * 0.88, skip=('-z', '-y'))
        elif r < 0.84:
            # Barred ground-floor window (rejas)
            o, y0, y1 = min(1.36, w - 0.8) / 2, 1.10, 2.75
            si._hole(m, BRICK, brick_tint, at, R, a0, a1, h, c - o, c + o, y0, y1, 0.28)
            for s in (-1, 1):
                m.box(trim[0], 0.16, y1 - y0 + 0.34, 0.09, P(c + s * (o + 0.08), (y0 + y1) / 2, 0.025), R, trim[1], skip=('-z',))
            m.box(trim[0], 2 * o + 0.48, 0.18, 0.20, P(c, y1 + 0.16, 0.06), R, trim[1], skip=('-z',))
            m.box(trim[0], 2 * o + 0.48, 0.14, 0.24, P(c, y0 - 0.07, 0.08), R, trim[1], skip=('-z',))
            # Recessed dark interior + wooden shuttered backing
            m.add(NARRA, [(-o, y0, 0), (o, y0, 0), (o, y1, 0), (-o, y1, 0)], [(0, 1, 2, 3)], P(c, 0, -0.25), R, (0.04, 0.03, 0.025))
            si._panes(m, P(c, y0, -0.21), R, 2 * o * 0.92, y1 - y0)
            bars = 4 if lean else 5
            for b in range(bars):
                m.box(METAL, 0.028, y1 - y0, 0.028, P(c - o + (b + 0.5) / bars * 2 * o, (y0 + y1) / 2, -0.05), R, IRON, skip=('-y', '+y', '-z'))
            for y in (y0 + 0.42, y1 - 0.42):
                m.box(METAL, 2 * o, 0.034, 0.022, P(c, y, -0.035), R, IRON, skip=('-x', '+x', '-z'))
            m.box(PLASTER, w, 0.38, 0.06, P(c, 0.19, 0.03), R, trim[1] * 0.88, skip=('-z', '-y'))
        else:
            # Blank brick bay with subtle pilaster & plinth
            si._rects(m, BRICK, brick_tint, at, R, [(a0, a1, 0, h)])
            m.box(PLASTER, w, 0.38, 0.06, P(c, 0.19, 0.03), R, trim[1] * 0.88, skip=('-z', '-y'))

        # Brick pilaster between bays
        if not lean:
            m.box(BRICK, 0.24, h, 0.07, P(a0 + 0.12, h / 2, 0.035), R, brick_tint * 0.92, skip=('-z', '-y', '+y'))


def _vigan_upper_floor(m, i, blocked, capiz_bands, lean=False):
    """Whitewash-over-brick upper storey with sliding capiz window gallery, ventanillas & persianas."""
    pick = _rnd(i['z'], i['x'], 7)
    wash = lin(WALL_TINTS[int(pick * 47) % len(WALL_TINTS)]) / lin('#efe8d8')
    wood_tint = lin('#6b4229') / lin('#5a3521')

    for at, R, a0, a1, h, open_, k in si._bays(i, blocked):
        w = a1 - a0
        P = lambda s, y, n: np.asarray(at) + R @ np.array([s, y, n])
        c = (a0 + a1) / 2
        if not open_ or w < 1.8:
            si._rects(m, WHITEWASH, wash, at, R, [(a0, a1, 0, h)])
            continue

        # Check if this bay faces a capiz gallery band (or open street bay)
        has_band = _overlaps_face(P(c, 2.1, 0), np.round(R[:, 2]), capiz_bands) is not None
        o = w / 2 - 0.30
        lo, hi = 1.15, 2.95
        v0, v1 = 0.22, 0.92

        if not has_band and _rnd(at[0], c, k) > 0.72:
            si._rects(m, WHITEWASH, wash, at, R, [(a0, a1, 0, h)])
            m.box(NARRA, 0.18, h, 0.06, P(a0 + 0.09, h / 2, 0.03), R, wood_tint, skip=('-z', '-y', '+y'))
            continue

        # Whitewash wall around main window + ventanilla opening
        si._rects(m, WHITEWASH, wash, at, R, [
            (a0, c - o, 0, h),
            (c + o, a1, 0, h),
            (c - o, c + o, 0, v0),
            (c - o, c + o, v1, lo),
            (c - o, c + o, hi, h),
        ])
        for y0, y1 in ((lo, hi), (v0, v1)):
            si._reveal(m, NARRA, wood_tint, at, R, [(c - o, y0), (c - o, y1), (c + o, y1), (c + o, y0), (c - o, y0)][::-1], 0.32)

        # Dark interior plane recessed inside the gallery
        m.add(NARRA, [(-o, v0, 0), (o, v0, 0), (o, hi, 0), (-o, hi, 0)], [(0, 1, 2, 3)], P(c, 0, -0.34), R, (0.035, 0.028, 0.022))

        # Sliding capiz-shell sashes
        n_panes = max(2, round(2 * o / 0.72))
        pw = 2 * o / n_panes
        gap = int(_rnd(at[0], c, k) * (n_panes + 2))
        for q in range(n_panes):
            s = c - o + (q + 0.5) * pw
            if q == gap:
                continue
            z_off = -0.09 - 0.05 * (q % 2)
            si._panes(m, P(s, lo, z_off), R, pw - 0.02, hi - lo)
            m.box(NARRA, 0.055, hi - lo, 0.045, P(s - pw / 2 + 0.028, (lo + hi) / 2, z_off + 0.02), R, wood_tint, skip=('-y', '+y', '-z'))

        # Upper/lower sliding sill & lintel rails
        m.box(NARRA, 2 * o + 0.12, 0.10, 0.22, P(c, lo - 0.02, -0.04), R, wood_tint, skip=('-x', '+x', '-z'))
        m.box(NARRA, 2 * o + 0.12, 0.09, 0.18, P(c, hi + 0.02, -0.06), R, wood_tint, skip=('-x', '+x', '-z'))

        # Ventanilla turned balusters
        nb = max(3, round(2 * o / (0.65 if lean else 0.42)))
        for q in range(nb):
            m.lathe(NARRA, [(0.028, 0), (0.044, 0.20), (0.024, v1 - v0)], 4 if lean else 6, P(c - o + (q + 0.5) / nb * 2 * o, v0, -0.09), R, wood_tint * 1.1, caps=(False, False), phase=math.pi / 4)

        # Calado transom frieze under eaves
        m.box(NARRA, 2 * o, 0.30, 0.05, P(c, hi + 0.38, 0.015), R, wood_tint * 0.9, skip=('-z',))
        # Vertical narra corner/bay post
        m.box(NARRA, 0.18, h, 0.06, P(a0 + 0.09, h / 2, 0.03), R, wood_tint, skip=('-z', '-y', '+y'))


def _vigan_roof(m, i, bounds=None, lean=False):
    """Deep-eave Vigan clay tile roof with exposed narra rafter tails, collar beam, and enclosed gables."""
    turn = _turn_y(i['yaw'])
    at = np.array([i['x'], i['y'] - i['h'] / 2, i['z']])
    h = i['h']
    roof_tint = lin('#9e523a') / lin('#8f4a33')
    gable_tint = lin(WALL_TINTS[int(_rnd(i['x'], i['z'], 11) * 43) % len(WALL_TINTS)]) / lin('#efe8d8')

    # Keep outer cell edges within <= 0.25 m overhang so block bounds stay inside brief size + 0.9 m
    over_x, over_z = 0.65, 0.85
    if bounds is not None:
        bx, bz = bounds
        turned = abs(math.sin(i['yaw'])) > 0.7
        span_x = (i['d'] if turned else i['w']) / 2
        span_z = (i['w'] if turned else i['d']) / 2
        if abs(i['x']) + span_x >= bx - 0.35:
            over_x = 0.20
        if abs(i['z']) + span_z >= bz - 0.35:
            over_z = 0.20
        if turned:
            over_r, over_s = over_z, over_x
        else:
            over_r, over_s = over_x, over_z
    else:
        over_r, over_s = over_x, over_z

    ridge_len = i['w'] + 2 * over_r
    half_span = i['d'] / 2 + over_s
    slope_len = math.hypot(half_span, h)
    ang = math.atan2(h, half_span)

    for s in (-1, 1):
        R_slope = turn @ _turn_y(0 if s > 0 else math.pi) @ np.array([[1, 0, 0], [0, math.cos(ang), -math.sin(ang)], [0, math.sin(ang), math.cos(ang)]])
        mid_slope = at + turn @ np.array([0, h / 2, s * half_span / 2])
        si.roof(m, ridge_len, slope_len, mid_slope, R_slope, roof_tint, eave=True, lean=lean)

    si.ridge(m, ridge_len, at + np.array([0, h + 0.04, 0]), turn, roof_tint * 0.92, step=0.45)

    wall_half = i['d'] / 2
    wall_end = i['w'] / 2
    wood_tint = lin('#6b4229') / lin('#5a3521')
    for sx in (-1, 1):
        v_tri = [
            (sx * wall_end, 0, -wall_half),
            (sx * wall_end, 0, wall_half),
            (sx * wall_end, h, 0),
        ]
        face = (0, 1, 2) if sx > 0 else (2, 1, 0)
        m.add(WHITEWASH, v_tri, [face], at, turn, gable_tint)
        # Narra collar tie-beam & louvered attic vent on gable triangle
        if h > 1.2 and not lean:
            m.box(NARRA, 0.08, 0.14, wall_half * 1.15, at + turn @ np.array([sx * (wall_end + 0.02), h * 0.42, 0]), turn, wood_tint, skip=('-y',))
            m.box(NARRA, 0.08, 0.55, 0.65, at + turn @ np.array([sx * (wall_end + 0.03), h * 0.64, 0]), turn, wood_tint * 0.85, skip=('-y',))
        for sz in (-1, 1):
            p0 = np.array([sx * (wall_end + min(0.30, over_r * 0.5)), h, 0])
            p1 = np.array([sx * (wall_end + min(0.30, over_r * 0.5)), 0, sz * wall_half])
            mid = (p0 + p1) / 2
            m.box(NARRA, 0.12, 0.15, math.hypot(h, wall_half), at + turn @ mid, turn @ np.array([[1, 0, 0], [0, math.cos(ang), -sz * math.sin(ang)], [0, sz * math.sin(ang), math.cos(ang)]]), skip=('-y',))


def _volada_cornice(m, i, lean=False):
    """Cantilevered narra wood cornice belt with carved corbel brackets (canecillos)."""
    turn = _turn_y(i['yaw'])
    at = np.array([i['x'], i['y'], i['z']])
    w, h, d = i['w'], i['h'], i['d']
    wood_tint = lin('#6b4229') / lin('#5a3521')
    m.box(NARRA, w + 0.06, h, d + 0.08, at, turn, wood_tint, bevel=0.012)
    if lean:
        return
    # Brackets along the longer side facing the street
    length = max(w, d)
    n_brk = max(2, round(length / 1.35))
    along_z = d > w
    for k in range(n_brk):
        off = -length / 2 + (k + 0.5) / n_brk * length
        loc = np.array([0, -h / 2 - 0.16, off]) if along_z else np.array([off, -h / 2 - 0.16, 0])
        bw, bd = (w * 0.72, 0.11) if along_z else (0.11, d * 0.72)
        m.box(NARRA, bw, 0.30, bd, at + turn @ loc, turn, wood_tint * 0.85, skip=('+y',))


# ------------------------------------------------------------------ props & vehicles
def p_wood_cart(m):
    """2.0 x 1.2 x 1.3 m detailed wooden cargo handcart (kariton)."""
    wood = lin('#7a4b2c') / lin('#5a3521')
    m.box(NARRA, 1.36, 0.08, 1.06, (-0.18, 0.50, 0), tint=wood, bevel=0.01)
    # Slatted stake side rails & rear gate
    for s in (-1, 1):
        for y in (0.72, 1.02):
            m.box(NARRA, 1.34, 0.09, 0.05, (-0.18, y, s * 0.50), tint=wood, bevel=0.006)
        for sx in (-0.80, -0.38, 0.04, 0.46):
            m.box(NARRA, 0.06, 0.66, 0.06, (sx, 0.85, s * 0.50), tint=wood * 0.9, skip=('-y',))
        # Front pulling shafts reaching x = +1.05 -> total width ~2.0 m
        m.box(NARRA, 0.95, 0.06, 0.06, (0.62, 0.50, s * 0.36), tint=wood)
        si.spoked(m, 0.44, (-0.18, 0.44, s * 0.60), _turn_y(math.pi / 2), wood * 0.9, n=10, width=0.06)
    m.box(NARRA, 0.05, 0.58, 0.96, (-0.84, 0.82, 0), tint=wood, bevel=0.008)
    m.box(METAL, 0.05, 0.05, 1.28, (-0.18, 0.44, 0), tint=IRON)
    # Cargo: small crate & burnay jar
    m.box(NARRA, 0.48, 0.36, 0.44, (-0.42, 0.72, -0.18), tint=wood * 1.1, bevel=0.01)
    m.lathe(CLAY, [(0.11, 0.54), (0.21, 0.74), (0.22, 0.88), (0.14, 1.00), (0.16, 1.06)], 10, (0.14, 0, 0.16), I3, lin('#7b3d28'), caps=(True, False))


def p_wood_bench(m):
    """1.6 x 0.9 x 0.5 m heritage slatted narra bench with armrests & spindles."""
    wood = lin('#6b4229') / lin('#5a3521')
    for sx in (-0.70, 0.70):
        for sz in (-0.19, 0.19):
            m.box(NARRA, 0.07, 0.44, 0.07, (sx, 0.22, sz), tint=wood)
        m.box(NARRA, 0.07, 0.46, 0.07, (sx, 0.67, -0.19), tint=wood)
        m.box(NARRA, 0.07, 0.20, 0.06, (sx, 0.54, 0.18), tint=wood)
        m.box(NARRA, 0.08, 0.05, 0.44, (sx, 0.64, 0.0), tint=wood, bevel=0.008)
    m.box(NARRA, 1.56, 0.06, 0.44, (0, 0.45, 0), tint=wood, bevel=0.01)
    m.box(NARRA, 1.56, 0.07, 0.06, (0, 0.865, -0.19), tint=wood, bevel=0.008)
    for k in range(9):
        m.box(NARRA, 0.045, 0.36, 0.035, (-0.56 + k * 0.14, 0.66, -0.19), tint=wood * 1.08)


def p_timber_stack(m):
    """2.4 x 1.1 x 1.0 m cross-stickered stack of oiled narra planks."""
    wood = lin('#7a4b2c') / lin('#5a3521')
    for sx in (-0.85, 0.0, 0.85):
        m.box(NARRA, 0.12, 0.08, 0.98, (sx, 0.04, 0), tint=wood * 0.75)
    for row in range(4):
        y = 0.20 + row * 0.24
        for col in range(3):
            z = -0.32 + col * 0.32
            t = wood * (0.85 + 0.25 * _rnd(row, col))
            m.box(NARRA, 2.34 - row * 0.04, 0.18, 0.28, ((_rnd(col, row) - 0.5) * 0.08, y, z), tint=t, bevel=0.008)
        if row < 3:
            for sx in (-0.75, 0.75):
                m.box(NARRA, 0.08, 0.05, 0.96, (sx, y + 0.115, 0), tint=wood * 0.8)
    for sx in (-0.65, 0.65):
        m.box(METAL, 0.04, 1.06, 1.00, (sx, 0.55, 0), tint=IRON, skip=('-y', '+y'))


def p_capiz_screen(m):
    """1.6 x 1.9 x 0.15 m two-panel folding capiz-shell biombo screen."""
    wood = lin('#5a3521') / lin('#5a3521')
    for s in (-1, 1):
        px = s * 0.39
        m.push(px, 0, 0, s * 0.07)
        m.box(NARRA, 0.78, 0.07, 0.05, (0, 0.035, 0), tint=wood)
        m.box(NARRA, 0.78, 0.07, 0.05, (0, 1.865, 0), tint=wood)
        m.box(NARRA, 0.74, 0.48, 0.04, (0, 0.30, 0), tint=wood * 0.9)
        for sx in (-0.37, 0.37):
            m.box(NARRA, 0.05, 1.88, 0.05, (sx, 0.94, 0), tint=wood)
        m.box(CAPIZ_UNLIT, 0.68, 1.28, 0.014, (0, 1.20, 0), tint=(1.0, 0.98, 0.92))
        m.pop()
    for hy in (0.35, 1.55):
        m.box(METAL, 0.04, 0.08, 0.06, (0, hy, 0), tint=IRON)


def p_iron_lamp(m):
    """0.4 x 3.2 x 0.4 m Vigan wrought-iron street lamp post."""
    m.lathe(METAL, [(0.19, 0), (0.17, 0.32), (0.09, 0.42), (0.06, 2.55), (0.11, 2.66), (0.05, 2.75)], 8, tint=IRON, caps=(True, False))
    m.box(METAL, 0.18, 0.05, 0.05, (0.08, 2.72, 0), tint=IRON)
    # Hexagonal lantern cage & warm capiz panes reaching y = 3.20
    m.box(SHELL, 0.24, 0.34, 0.24, (0.0, 2.94, 0), tint=lin('#f6dfb0'))
    m.lathe(METAL, [(0.19, 3.10), (0.08, 3.18), (0.02, 3.22)], 6, tint=IRON, caps=(True, True))


def p_burnay_jar(m):
    """0.8 x 1.0 x 0.8 m Ilocos burnay earthenware jar with lug handles."""
    clay = lin('#7b3d28')
    rings = [(0.18, 0.0), (0.36, 0.34), (0.40, 0.60), (0.30, 0.82), (0.21, 0.90), (0.25, 0.98), (0.22, 1.00)]
    m.lathe(CLAY, rings, 14, tint=clay, caps=(True, False))
    for s in (-1, 1):
        m.box(CLAY, 0.07, 0.14, 0.08, (s * 0.34, 0.76, 0), tint=clay * 0.9, bevel=0.015)


def p_jar_row(m):
    """2.0 x 0.8 x 0.7 m row of three burnay jars on a narra display pallet."""
    wood = lin('#5a3521') / lin('#5a3521')
    m.box(NARRA, 1.98, 0.06, 0.68, (0, 0.03, 0), tint=wood, bevel=0.008)
    for dx, sc, hue in ((-0.64, 0.76, '#7b3d28'), (0.0, 0.84, '#8d4730'), (0.64, 0.74, '#6c3422')):
        m.push(dx, 0.06, 0)
        clay = lin(hue)
        rings = [(0.16 * sc, 0.0), (0.33 * sc, 0.28 * sc), (0.36 * sc, 0.54 * sc), (0.23 * sc, 0.74 * sc), (0.25 * sc, 0.88 * sc)]
        m.lathe(CLAY, rings, 12, tint=clay, caps=(True, False))
        m.pop()


def p_stone_planter(m):
    """2.4 x 1.05 x 1.0 m brick/stone street planter box with foliage."""
    m.box(BRICK, 2.36, 0.62, 0.96, (0, 0.31, 0), tint=lin('#f4ebe4'), bevel=0.02)
    m.box(WHITEWASH, 2.42, 0.10, 1.02, (0, 0.66, 0), tint=lin('#d9cfbb'), bevel=0.015)
    m.box(NARRA, 2.20, 0.06, 0.82, (0, 0.64, 0), tint=(0.08, 0.06, 0.04))
    for dx in (-0.65, 0.0, 0.65):
        m.leaves(dx, 0.86, 0, 0.42, 0.22, 12, lin('#4e6e34') * 1.25, int(dx * 10) + 3, 0.30)


def p_brick_wall(m):
    """2.6 x 1.1 x 0.5 m low brick cover wall with pilasters and coping."""
    m.box(BRICK, 2.56, 0.98, 0.44, (0, 0.49, 0), bevel=0.015)
    for sx in (-1.12, 1.12):
        m.box(BRICK, 0.34, 1.00, 0.48, (sx, 0.50, 0), bevel=0.012)
    m.box(WHITEWASH, 2.60, 0.12, 0.50, (0, 1.04, 0), tint=lin('#d9cfbb'), bevel=0.015)


def p_hanging_plant(m):
    """0.6 x 0.8 x 0.6 m hanging terracotta fern pot with chains."""
    m.lathe(BRICK, [(0.12, 0.04), (0.20, 0.26), (0.22, 0.30)], 10, tint=lin('#9c4f36') / lin('#9c4f36'), caps=(True, False))
    for k in range(3):
        a = k * 2 * math.pi / 3
        m.tube(METAL, [(math.cos(a) * 0.19, 0.28, math.sin(a) * 0.19), (0, 0.78, 0)], 0.01, 4, IRON)
    m.leaves(0, 0.36, 0, 0.30, 0.18, 14, lin('#4e6e34') * 1.2, 5, 0.26)


def p_kalesa(m):
    """1.6 x 2.2 x 2.6 m Vigan heritage kalesa carriage."""
    wood = lin('#5a3521') / lin('#5a3521')
    body = lin('#6d2922')
    # Carriage body, floorboard & seats
    m.box(NARRA, 1.04, 0.10, 1.18, (0, 0.68, -0.25), tint=wood, bevel=0.01)
    m.box(BRICK, 1.02, 0.62, 0.92, (0, 0.98, -0.35), tint=body, bevel=0.02)
    m.box(NARRA, 0.98, 0.12, 0.44, (0, 0.96, 0.08), tint=wood)
    # Folding dark canopy hood reaching y = 2.18
    for z, y in ((-0.84, 1.62), (-0.66, 2.08), (-0.22, 2.18), (0.14, 1.98)):
        m.box(NARRA, 1.08, 0.08, 0.22, (0, y, z), tint=(0.05, 0.04, 0.04), bevel=0.01)
    m.box(NARRA, 1.06, 0.20, 0.78, (0, 2.10, -0.32), tint=(0.05, 0.04, 0.04), bevel=0.02)
    for sx in (-0.52, 0.52):
        m.box(METAL, 0.035, 0.95, 0.035, (sx, 1.56, -0.68), tint=IRON)
        m.box(METAL, 0.035, 0.88, 0.035, (sx, 1.52, 0.06), tint=IRON)
        # 12-spoke wheels in YZ plane (I3); width across hubs ~1.52 m
        si.spoked(m, 0.58, (sx * 1.38, 0.58, -0.26), I3, wood * 0.95, n=12, width=0.07)
        # Front hitch shafts reaching z = +1.65 -> total depth ~2.60 m
        m.box(NARRA, 0.055, 0.055, 1.65, (sx * 0.72, 0.76, 0.84), tint=wood)
        m.box(SHELL, 0.12, 0.18, 0.12, (sx * 1.08, 1.24, 0.18), tint=lin('#f6dfb0'))
    m.box(METAL, 1.48, 0.05, 0.05, (0, 0.58, -0.26), tint=IRON)


def _arch_fender(m, mat, r_in, r_out, y0, z0, x_lo, x_hi, a0, a1, tint, seg=8):
    """Extruded curved wheel-arch / mudguard hugging a wheel in the YZ plane."""
    ang = np.linspace(a0, a1, seg + 1)
    v = []
    for x in (x_lo, x_hi):
        for a in ang:
            v.append((x, y0 + r_in * math.sin(a), z0 + r_in * math.cos(a)))
        for a in ang:
            v.append((x, y0 + r_out * math.sin(a), z0 + r_out * math.cos(a)))
    n = seg + 1
    f = []
    for j in range(seg):
        f.append((j, j + 1, n + j + 1, n + j))
        f.append((2 * n + j, 3 * n + j, 3 * n + j + 1, 2 * n + j + 1))
        f.append((n + j, n + j + 1, 3 * n + j + 1, 3 * n + j))
        f.append((j, 2 * n + j, 2 * n + j + 1, j + 1))
    f.append((0, n, 3 * n, 2 * n))
    f.append((seg, 2 * n + seg, 3 * n + seg, n + seg))
    m.add(mat, v, f, tint=tint, smooth=False)


def p_tricycle(m):
    """1.9 x 1.9 x 1.9 m authentic Philippine commuter tricycle (motorcycle + enclosed sidecar)."""
    teal = lin('#1d5c78')
    cream = lin('#e4dfd2')
    red = lin('#8f201a')
    chrome = (0.72, 0.74, 0.76)
    steel = (0.16, 0.17, 0.19)
    saddle = (0.04, 0.04, 0.045)
    rx_fwd = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)

    # --- 1. Motorcycle (left side, x = -0.54) ---
    mx = -0.54
    for pz in (0.64, -0.60):
        si.tyre(m, 0.30, 0.11, (mx, 0.30, pz), I3)
    _arch_fender(m, PAINT, 0.345, 0.375, 0.30, 0.64, mx - 0.075, mx + 0.075, 0.35, 2.25, red)
    _arch_fender(m, PAINT, 0.345, 0.375, 0.30, -0.60, mx - 0.075, mx + 0.075, 0.80, 2.75, red)

    # Twin telescopic front forks + triple tree + handlebars + grips + mirrors
    for s in (-1, 1):
        m.tube(METAL, [(mx + s * 0.085, 0.30, 0.64), (mx + s * 0.08, 1.00, 0.40)], 0.022, 6, chrome)
        m.tube(METAL, [(mx + s * 0.11, 1.05, 0.38), (mx + s * 0.14, 1.18, 0.37), (mx + s * 0.18, 1.24, 0.35)], 0.008, 4, chrome)
        m.box(RUBBER, 0.08, 0.05, 0.02, (mx + s * 0.19, 1.25, 0.34), tint=(0.03, 0.03, 0.035), bevel=0.006)
        m.tube(METAL, [(mx + s * 0.08, 0.72, -0.26), (mx + s * 0.08, 0.32, -0.60)], 0.018, 5, chrome)
    m.box(METAL, 0.21, 0.04, 0.07, (mx, 1.00, 0.40), tint=chrome)
    m.tube(METAL, [(mx - 0.26, 1.09, 0.34), (mx - 0.16, 1.10, 0.39), (mx, 1.05, 0.40), (mx + 0.16, 1.10, 0.39), (mx + 0.26, 1.09, 0.34)], 0.014, 5, chrome)
    for s in (-1, 1):
        m.tube(RUBBER, [(mx + s * 0.19, 1.10, 0.37), (mx + s * 0.28, 1.09, 0.33)], 0.018, 5, (0.025, 0.025, 0.028))

    # Round chrome headlight + lens facing +Z
    m.lathe(METAL, [(0.082, -0.05), (0.090, 0.02), (0.078, 0.04)], 12, (mx, 0.94, 0.54), rx_fwd, chrome, caps=(True, False))
    m.lathe(GLOW, [(0.074, 0.038), (0.04, 0.052), (0.001, 0.055)], 10, (mx, 0.94, 0.54), rx_fwd, (1.0, 0.92, 0.75), caps=(False, False))

    # Engine block, finned cylinder, tubular cradle frame & chrome exhaust pipe
    m.box(METAL, 0.24, 0.22, 0.32, (mx, 0.42, 0.04), tint=steel, bevel=0.015)
    m.box(METAL, 0.18, 0.20, 0.20, (mx, 0.60, 0.14), tint=(0.24, 0.25, 0.27), bevel=0.01)
    m.tube(METAL, [(mx, 0.94, 0.38), (mx, 0.72, 0.14), (mx, 0.36, 0.04), (mx, 0.68, -0.32)], 0.018, 5, steel)
    m.tube(METAL, [(mx - 0.10, 0.62, 0.22), (mx - 0.14, 0.34, 0.16), (mx - 0.14, 0.30, -0.24), (mx - 0.14, 0.34, -0.74)], 0.024, 6, chrome)

    # Sculpted teardrop fuel tank + stepped rider saddle + rear taillight
    tank = [(0.04, 0.76), (0.42, 0.78), (0.44, 0.90), (0.32, 0.98), (0.12, 0.95), (0.02, 0.84)]
    v_tk = [(mx + sx * 0.13 * (0.72 if j in (1, 2) else 1.0), y, z) for sx in (-1, 1) for j, (z, y) in enumerate(tank)]
    nt = len(tank)
    f_tk = [tuple(range(nt))[::-1], tuple(range(nt, 2 * nt))] + [(j, (j + 1) % nt, nt + (j + 1) % nt, nt + j) for j in range(nt)]
    m.add(PAINT, v_tk, f_tk, tint=red, smooth=False)
    m.box(CLOTH, 0.23, 0.12, 0.56, (mx, 0.80, -0.28), tint=saddle, bevel=0.025)
    m.box(CLOTH, 0.21, 0.07, 0.24, (mx, 0.87, -0.44), tint=saddle, bevel=0.02)
    m.box(GLOW, 0.10, 0.07, 0.05, (mx, 0.72, -0.76), tint=lin('#c8221c'))

    # --- 2. Enclosed Sidecar (right side, x = -0.06..+0.88) ---
    # Steel cross-mounts bolting sidecar to motorcycle
    for pz in (-0.34, 0.34):
        m.tube(METAL, [(mx, 0.34, pz), (0.0, 0.30, pz), (0.58, 0.30, pz)], 0.020, 5, steel)

    # Sidecar wheel + curved arch fender
    si.tyre(m, 0.28, 0.12, (0.86, 0.28, -0.18), I3)
    _arch_fender(m, PAINT, 0.325, 0.360, 0.28, -0.18, 0.78, 0.94, 0.25, 2.85, teal)

    # Sidecar floor pan, slanted nose prow, rear trunk, left wall & right rear quarter (open doorway at z=-0.06..+0.52)
    m.box(METAL, 0.90, 0.06, 1.54, (0.41, 0.32, -0.02), tint=steel)
    # Slanted nose prow profile (x = -0.04 .. +0.86)
    prow = [(0.44, 0.35), (0.84, 0.38), (0.86, 0.68), (0.68, 0.98), (0.44, 0.98)]
    v_pr = [(x, y, z) for x in (-0.04, 0.86) for z, y in prow]
    npw = len(prow)
    f_pr = [tuple(range(npw))[::-1], tuple(range(npw, 2 * npw))] + [(j, (j + 1) % npw, npw + (j + 1) % npw, npw + j) for j in range(npw)]
    m.add(PAINT, v_pr, f_pr, tint=teal, smooth=False)
    m.box(PAINT, 0.88, 0.10, 0.38, (0.41, 0.98, 0.60), tint=cream, bevel=0.015)

    # Left inner wall (full length) + rear panel + right rear panel (leaving open entry on right front)
    m.box(PAINT, 0.06, 0.66, 1.24, (-0.01, 0.68, -0.18), tint=teal, bevel=0.01)
    m.box(PAINT, 0.06, 0.14, 1.24, (-0.01, 0.98, -0.18), tint=cream, bevel=0.008)
    m.box(PAINT, 0.90, 0.68, 0.06, (0.41, 0.68, -0.78), tint=teal, bevel=0.01)
    m.box(PAINT, 0.90, 0.14, 0.06, (0.41, 0.98, -0.78), tint=cream, bevel=0.008)
    m.box(PAINT, 0.06, 0.66, 0.66, (0.83, 0.68, -0.46), tint=teal, bevel=0.01)
    m.box(PAINT, 0.06, 0.14, 0.66, (0.83, 0.98, -0.46), tint=cream, bevel=0.008)

    # Interior passenger cushion & backrest
    m.box(CLOTH, 0.78, 0.14, 0.48, (0.41, 0.42, -0.46), tint=(0.11, 0.12, 0.14), bevel=0.02)
    m.box(CLOTH, 0.78, 0.56, 0.12, (0.41, 0.72, -0.68), tint=(0.11, 0.12, 0.14), bevel=0.02)

    # Brushed stainless front bumper bar
    m.tube(METAL, [(0.02, 0.44, 0.80), (0.02, 0.44, 0.92), (0.80, 0.44, 0.92), (0.80, 0.44, 0.80)], 0.018, 5, chrome)

    # Sloped windshield framed in chrome
    m.add(DARK, [(0.02, 1.02, 0.64), (0.80, 1.02, 0.64), (0.78, 1.54, 0.42), (0.04, 1.54, 0.42)], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=(0.04, 0.06, 0.08))
    m.tube(METAL, [(0.01, 1.02, 0.64), (0.03, 1.54, 0.42), (0.79, 1.54, 0.42), (0.81, 1.02, 0.64)], 0.014, 5, chrome)

    # Canopy roof spanning sidecar + motorcycle rider, with roof rail & thin pillars
    m.box(PAINT, 1.46, 0.07, 1.44, (0.14, 1.66, -0.08), tint=cream, bevel=0.02)
    m.box(PAINT, 1.48, 0.05, 1.46, (0.14, 1.62, -0.08), tint=teal, bevel=0.01)
    m.tube(METAL, [(-0.02, 1.72, -0.74), (-0.02, 1.72, 0.56), (0.80, 1.72, 0.56), (0.80, 1.72, -0.74), (-0.02, 1.72, -0.74)], 0.012, 4, chrome)
    for px, py0, pz in ((-0.01, 1.02, -0.76), (0.83, 1.02, -0.76), (0.83, 1.02, -0.14), (0.01, 1.02, 0.62), (0.81, 1.02, 0.62)):
        m.tube(METAL, [(px, py0, pz), (px, 1.62, pz - (0.14 if pz > 0.4 else 0.0))], 0.015, 5, steel)
    # Cantilever diagonal brace over motorcycle rider
    m.tube(METAL, [(-0.01, 1.02, -0.76), (-0.54, 1.62, -0.74)], 0.014, 5, steel)

    # Sidecar front amber light & rear red taillight
    m.box(GLOW, 0.08, 0.06, 0.06, (0.84, 0.64, 0.30), tint=lin('#e89224'))
    m.box(GLOW, 0.14, 0.07, 0.05, (0.68, 0.72, -0.80), tint=lin('#c8221c'))


def p_tour_van(m):
    """1.9 x 2.1 x 4.8 m sleek Philippine commuter / heritage tour van (no brand logos)."""
    ivory = lin('#ece8df')
    burgundy = lin('#782e22')
    bumper = (0.03, 0.032, 0.036)
    glass = (0.025, 0.035, 0.042)
    chrome = (0.72, 0.74, 0.76)

    # 1. Four tyres & dark wheel-well backing + curved rubber arch flares
    for sx in (-1, 1):
        for sz in (-1, 1):
            wz = sz * 1.42
            si.tyre(m, 0.36, 0.22, (sx * 0.78, 0.36, wz), I3)
            m.box(RUBBER, 0.28, 0.44, 0.86, (sx * 0.77, 0.56, wz), tint=(0.012, 0.012, 0.014))
            _arch_fender(m, RUBBER, 0.42, 0.47, 0.36, wz, sx * 0.86 - 0.06, sx * 0.86 + 0.06, -0.15, math.pi + 0.15, bumper, seg=10)

    # 2. Tapered unibody shell extruded from side silhouette with upper tumblehome
    # Lower body (burgundy skirt, y = 0.36..0.92)
    lower = [(-2.34, 0.36), (2.34, 0.36), (2.37, 0.52), (2.37, 0.92), (-2.34, 0.92)]
    nl = len(lower)
    v_lo = [(x, y, z) for x in (-0.93, 0.93) for z, y in lower]
    f_lo = [tuple(range(nl)), tuple(range(nl, 2 * nl))[::-1]] + [(j, nl + j, nl + (j + 1) % nl, (j + 1) % nl) for j in range(nl)]
    m.add(PAINT, v_lo, f_lo, tint=burgundy, smooth=False)

    # Upper cabin (pearl-ivory metallic, tapering from ±0.93 at y=0.92 to ±0.82 at y=1.96, crowned roof)
    # Stations along Z: (z, y_bot, y_top, half_w_top)
    upper = [
        (-2.34, 0.92, 1.94, 0.82),
        (-2.22, 0.92, 1.98, 0.82),
        (1.36, 0.92, 1.98, 0.82),
        (1.48, 0.92, 1.92, 0.82),
        (1.98, 0.92, 1.24, 0.89),
        (2.35, 0.92, 1.04, 0.90),
        (2.37, 0.92, 0.92, 0.93),
    ]
    # Build clean 8-station lofted upper shell (4 corners per Z station: BL, BR, TR, TL)
    v_up = []
    for z, yb, yt, wt in upper:
        v_up.extend([(-0.93, yb, z), (0.93, yb, z), (wt, yt, z), (-wt, yt, z)])
    f_up = []
    for k in range(len(upper) - 1):
        a, b = k * 4, (k + 1) * 4
        for s in range(4):
            s2 = (s + 1) % 4
            f_up.append((a + s, a + s2, b + s2, b + s))
    f_up.append((0, 3, 2, 1))
    f_up.append((len(upper) * 4 - 4, len(upper) * 4 - 3, len(upper) * 4 - 2, len(upper) * 4 - 1))
    m.add(PAINT, v_up, f_up, tint=ivory, smooth=False)

    # 3. Flush raked front windshield + rear tailgate glass + continuous side windows with A/B/C/D pillars
    m.add(DARK, [(-0.80, 1.27, 1.97), (0.80, 1.27, 1.97), (0.74, 1.88, 1.51), (-0.74, 1.88, 1.51)], [(0, 1, 2, 3)], tint=glass)
    m.add(DARK, [(-0.68, 1.26, -2.345), (-0.68, 1.82, -2.345), (0.68, 1.82, -2.345), (0.68, 1.26, -2.345)], [(0, 1, 2, 3)], tint=glass)
    m.box(METAL, 0.36, 0.03, 0.02, (-0.14, 1.29, -2.35), tint=bumper)

    # Side tinted greenhouse panels + black pillars
    for sx in (-1, 1):
        xb, xt = sx * 0.916, sx * 0.844
        if sx > 0:
            w_quad = [(xb, 1.24, -2.14), (xb, 1.24, 1.84), (xt, 1.84, 1.48), (xt, 1.84, -2.14)]
        else:
            w_quad = [(xb, 1.24, 1.84), (xb, 1.24, -2.14), (xt, 1.84, -2.14), (xt, 1.84, 1.48)]
        m.add(DARK, w_quad, [(0, 1, 2, 3)], tint=glass)
        # B, C, D window pillars + front door handle + mirror
        for pz, pw in ((-1.05, 0.12), (0.05, 0.12), (0.98, 0.11)):
            m.box(PAINT, 0.04, 0.64, pw, (sx * 0.885, 1.54, pz), tint=bumper)
        m.box(METAL, 0.03, 0.04, 0.14, (sx * 0.94, 1.04, 1.18), tint=chrome)
        m.tube(METAL, [(sx * 0.92, 1.24, 1.72), (sx * 1.02, 1.28, 1.76)], 0.014, 4, bumper)
        m.box(RUBBER, 0.06, 0.16, 0.09, (sx * 1.01, 1.32, 1.76), tint=bumper, bevel=0.015)

    # 4. Front & rear wrap-around bumpers, radiator grille, headlights, taillights & license plates
    for sz in (-2.36, 2.38):
        m.box(RUBBER, 1.88, 0.18, 0.12, (0, 0.44, sz), tint=bumper, bevel=0.025)
    m.box(METAL, 1.02, 0.30, 0.04, (0, 0.76, 2.37), tint=(0.04, 0.04, 0.045))
    for k in range(3):
        m.box(METAL, 0.96, 0.028, 0.05, (0, 0.66 + k * 0.09, 2.375), tint=chrome)
    for sx in (-0.70, 0.70):
        m.box(GLOW, 0.30, 0.16, 0.05, (sx, 0.80, 2.365), tint=(1.0, 0.95, 0.84), bevel=0.012)
        m.box(GLOW, 0.12, 0.16, 0.05, (sx * 1.20, 0.80, 2.360), tint=lin('#e89224'), bevel=0.01)
        m.box(GLOW, 0.16, 0.40, 0.05, (sx * 1.14, 0.92, -2.345), tint=lin('#c8221c'), bevel=0.01)
        m.box(GLOW, 0.16, 0.12, 0.05, (sx * 1.14, 0.66, -2.345), tint=lin('#e08818'), bevel=0.01)
    for sz in (-2.355, 2.405):
        m.box(PAINT, 0.38, 0.13, 0.02, (0, 0.56 if sz > 0 else 0.78, sz), tint=(0.92, 0.92, 0.90))

    # 5. Low-profile roof rack & slim roof AC pod
    m.box(PAINT, 0.92, 0.12, 1.18, (0, 2.02, -0.10), tint=ivory * 0.95, bevel=0.03)
    for sx in (-0.64, 0.64):
        m.box(METAL, 0.045, 0.08, 2.85, (sx, 2.02, -0.35), tint=bumper)
    for sz in (-1.65, -0.85, 0.65, 1.05):
        m.box(METAL, 1.30, 0.045, 0.045, (0, 2.03, sz), tint=bumper)


PROPS = {
    'stone_planter': ('solid', p_stone_planter),
    'brick_wall': ('solid', p_brick_wall),
    'wood_cart': ('solid', p_wood_cart),
    'timber_stack': ('solid', p_timber_stack),
    'burnay_jar': ('breaks', p_burnay_jar),
    'jar_row': ('breaks', p_jar_row),
    'wood_bench': ('breaks', p_wood_bench),
    'capiz_screen': ('breaks', p_capiz_screen),
    'hanging_plant': ('plant', p_hanging_plant),
    'iron_lamp': ('light', p_iron_lamp),
    'kalesa': ('scenery', p_kalesa),
    'tour_van': ('explodes', p_tour_van),
    'tricycle': ('explodes', p_tricycle),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    m = ViganModel()
    PROPS[name][1](m)
    o = m.objects(name)
    o.location, o.rotation_euler = location, (0, 0, turn)
    o['triangles'] = m.triangles()
    return o


# ------------------------------------------------------------------ specialty Vigan structures
def _tower_tier(m, i, lean=False):
    """Freestanding civic watch tower tier: open arched lookout bays, pilasters, no cross or bell."""
    mat = BRICK if i['material'].partition('#')[0] == BRICK else WHITEWASH
    tint = lin('#ffffff') if mat == BRICK else lin('#e9dfc9') / lin('#efe8d8')
    trim = lin('#d6cbb4')
    w, h, d = i['w'], i['h'], i['d']
    cx, cy, cz = i['x'], i['y'] - h / 2, i['z']
    is_base = cy < 1.0

    for k, (n, off, length) in enumerate((
        ((0, 0, 1), d / 2, w),
        ((0, 0, -1), d / 2, w),
        ((1, 0, 0), w / 2, d),
        ((-1, 0, 0), w / 2, d),
    )):
        out = np.array(n, float)
        R = si._side(out)
        at = np.array([cx, cy, cz]) + out * off
        P = lambda s, y, z: at + R @ np.array([s, y, z])

        # Corner pilasters
        if not lean:
            for sx in (-1, 1):
                m.box(mat, 0.42, h, 0.14, P(sx * (length / 2 - 0.21), h / 2, 0.06), R, tint * 0.92, skip=('-z', '-y', '+y'))

        if is_base:
            if k in (0, 1):
                # Civic arched doorway on north/south faces
                half, spring, dep = 1.25, 2.25, 0.55
                si._arch(m, mat, tint, at, R, -length / 2, length / 2, h, half, spring, dep, 8, (WHITEWASH, trim))
                m.add(NARRA, [(-half, 0, 0), (half, 0, 0), (half, spring + half, 0), (-half, spring + half, 0)], [(0, 1, 2, 3)], P(0, 0, -0.45), R, (0.04, 0.03, 0.025))
            else:
                # Narrow watch slits on east/west faces
                o, y0, y1 = 0.45, 2.0, 4.4
                si._hole(m, mat, tint, at, R, -length / 2, length / 2, h, -o, o, y0, y1, 0.45)
                m.add(NARRA, [(-o, y0, 0), (o, y0, 0), (o, y1, 0), (-o, y1, 0)], [(0, 1, 2, 3)], P(0, 0, -0.40), R, (0.035, 0.028, 0.022))
        else:
            # Open arched lookout bay on every face
            half = min(1.35, length * 0.24)
            sill = 0.65
            spring = h - half - 0.75
            si._rects(m, mat, tint, at, R, [(-length / 2, -half, 0, h), (half, length / 2, 0, h), (-half, half, 0, sill)])
            arc = [(-math.cos(q / 8 * math.pi) * half, spring + math.sin(q / 8 * math.pi) * half) for q in range(9)]
            v = [p for a, y in arc for p in ((a, y, 0), (a, h, 0))]
            m.add(mat, v, [(2 * q, 2 * q + 2, 2 * q + 3, 2 * q + 1) for q in range(8)], at, R, tint)
            si._reveal(m, mat, tint, at, R, ([(-half, sill)] + arc + [(half, sill)])[::-1], 0.45)
            # Shadowed interior bay & low safety parapet
            m.add(NARRA, [(-half, sill, 0), (half, sill, 0), (half, spring + half, 0), (-half, spring + half, 0)], [(0, 1, 2, 3)], P(0, 0, -0.42), R, (0.035, 0.028, 0.022))
            m.box(WHITEWASH, half * 2 + 0.3, 0.14, 0.22, P(0, sill, 0.04), R, trim, skip=('-z',))


def _tower_cornice(m, i, lean=False):
    """Heavy walkable watch-tower cornice ledge with dentil brackets."""
    w, h, d = i['w'], i['h'], i['d']
    at = (i['x'], i['y'], i['z'])
    tint = lin('#d6cbb4')
    m.box(WHITEWASH, w, h, d, at, I3, tint, bevel=0.02)
    m.box(WHITEWASH, w + 0.18, 0.12, d + 0.18, (i['x'], i['y'] + h / 2 - 0.06, i['z']), I3, tint * 0.96, bevel=0.015)
    if lean:
        return
    for side_x, side_z, length in ((0, d / 2 - 0.12, w), (0, -d / 2 + 0.12, w), (w / 2 - 0.12, 0, d), (-w / 2 + 0.12, 0, d)):
        along_x = side_x == 0
        n = max(4, round(length / 0.85))
        for q in range(n):
            p = -length / 2 + (q + 0.5) / n * length
            loc = (i['x'] + (p if along_x else side_x), i['y'] - h / 2 - 0.10, i['z'] + (side_z if along_x else p))
            m.box(WHITEWASH, 0.16, 0.20, 0.16, loc, I3, tint * 0.88, skip=('+y',))


def _tower_dome(m, i):
    """Ribbed clay-tile civic cupola dome with a plain terracotta orb finial (strictly no cross)."""
    w, h = i['w'], i['h']
    at = (i['x'], i['y'], i['z'])
    roof_tint = lin('#9c4f36') / lin('#8f4a33')
    rings = [(w * math.cos(a), h * math.sin(a) - h / 2) for a in np.linspace(0, math.pi / 2, 8)]
    m.lathe(ROOF, rings, 14, at, I3, roof_tint, caps=(True, False))
    # Plain stone/brick drum & terracotta finial orb (no cross!)
    m.lathe(WHITEWASH, [(w * 1.04, -h / 2 - 0.25), (w * 1.04, -h / 2 + 0.05)], 14, at, I3, lin('#d6cbb4'), caps=(False, True))
    orb_y = i['y'] + h / 2 + 0.24
    m.lathe(ROOF, [(0.02, -0.24), (0.24, -0.02), (0.26, 0.10), (0.14, 0.24), (0.01, 0.30)], 10, (i['x'], orb_y, i['z']), I3, roof_tint, caps=(False, False))


def _kiln_yard(m, lean=False):
    """Vigan burnayan pottery yard in dense-b NW lot: long low brick dragon kiln, chimney, timber shed, burnay jars."""
    # Brick kiln yard pad already placed by blockout item 0; build shed + dragon kiln + drying jars inside (-16..-2.5, -16..-2.5)
    brick_tint = lin('#ffffff')
    wood_tint = lin('#6b4229') / lin('#5a3521')
    roof_tint = lin('#9e523a') / lin('#8f4a33')

    # Long low vaulted brick dragon kiln running along X (-14.5 .. -4.2, z = -10.8)
    kx0, kx1, kz = -14.2, -4.6, -10.8
    half_kw, spring, crown = 1.45, 0.95, 2.25
    # Kiln side walls & vaulted arch tunnel
    seg = 8 if lean else 10
    arc = [(-half_kw, 0), (-half_kw, spring)] + [(-math.cos(a) * half_kw, spring + math.sin(a) * (crown - spring)) for a in np.linspace(0, math.pi, seg + 1)] + [(half_kw, spring), (half_kw, 0)]
    v = [(x, y, z) for x in (kx0, kx1) for z, y in arc]
    k = len(arc)
    m.add(BRICK, v, [(j, j + 1, k + j + 1, k + j) for j in range(k - 1)], (0, 0, kz), I3, brick_tint)
    # Front fire-mouth arch & rear wall
    si._arch(m, BRICK, brick_tint, (kx1, 0, kz), _turn_y(math.pi / 2), -half_kw, half_kw, spring + 0.95, 0.72, 0.75, 0.45, 6)
    m.add(NARRA, [(-0.72, 0, 0), (0.72, 0, 0), (0.72, 1.45, 0), (-0.72, 1.45, 0)], [(0, 1, 2, 3)], (kx1 - 0.35, 0, kz), _turn_y(math.pi / 2), (0.025, 0.02, 0.018))
    m.box(BRICK, 0.55, crown, half_kw * 2, (kx0 + 0.25, crown / 2, kz), I3, brick_tint * 0.85)
    # Tapered brick chimney at west end of kiln
    m.lathe(BRICK, [(0.82, 0), (0.68, 2.6), (0.46, 5.2), (0.54, 5.45), (0.42, 5.55)], 8, (kx0 - 0.2, 0, kz), I3, brick_tint * 0.88, caps=(True, True))

    # Open-sided narra timber kiln shed shelter overhead (y = 3.5..4.9)
    shed_x, shed_z, sw, sd = -9.2, -9.2, 12.4, 9.6
    for sx in (-sw / 2 + 0.4, 0.0, sw / 2 - 0.4):
        for sz in (-sd / 2 + 0.4, sd / 2 - 0.4):
            m.box(NARRA, 0.22, 3.55, 0.22, (shed_x + sx, 1.775, shed_z + sz), I3, wood_tint, skip=('-y', '+y'))
            m.box(BRICK, 0.38, 0.32, 0.38, (shed_x + sx, 0.16, shed_z + sz), I3, brick_tint * 0.9, skip=('-y',))
    # Shed pitched clay-tile roof
    rh = 1.6
    half_s = sd / 2 + 0.6
    ang = math.atan2(rh, half_s)
    slope_len = math.hypot(half_s, rh)
    for s in (-1, 1):
        R_s = _turn_y(0 if s > 0 else math.pi) @ np.array([[1, 0, 0], [0, math.cos(ang), -math.sin(ang)], [0, math.sin(ang), math.cos(ang)]])
        si.roof(m, sw + 0.8, slope_len, (shed_x, 3.55 + rh / 2, shed_z + s * half_s / 2), R_s, roof_tint, eave=True, lean=lean)
    si.ridge(m, sw + 0.8, (shed_x, 3.55 + rh + 0.04, shed_z), I3, roof_tint * 0.92, step=0.45)

    # Stacked burnay jars drying in the yard (clear of paths)
    for jx, jz in ((-13.2, -5.2), (-11.6, -5.2), (-10.0, -5.2), (-7.8, -5.4), (-6.2, -5.4), (-4.6, -5.4)):
        m.push(jx, 0.14, jz)
        p_burnay_jar(m)
        m.pop()


def _gallery_bridge(m, i, lean=False):
    """Covered timber gallery bridge (high block) spanning the 12 m road at y = 6.85."""
    w, d = i['w'], i['d']
    y = i['y']
    wood_tint = lin('#6b4229') / lin('#5a3521')
    roof_tint = lin('#9e523a') / lin('#8f4a33')
    # Deck & heavy longitudinal girders
    m.box(NARRA, w, 0.34, d, (0, y, 0), I3, wood_tint, bevel=0.015)
    for sz in (-1, 1):
        m.box(NARRA, w, 0.30, 0.24, (0, y - 0.26, sz * (d / 2 - 0.16)), I3, wood_tint * 0.85)
        # Angled knee braces to the 4 timber posts at x = +-7.2
        for sx in (-1, 1):
            p0 = np.array([sx * 7.2, y - 1.9, sz * (d / 2 - 0.14)])
            p1 = np.array([sx * 5.2, y - 0.15, sz * (d / 2 - 0.14)])
            mid = (p0 + p1) / 2
            ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
            m.box(NARRA, math.hypot(2.0, 1.75), 0.18, 0.16, mid, np.array([[math.cos(ang), -sx * math.sin(ang), 0], [sx * math.sin(ang), math.cos(ang), 0], [0, 0, 1]]), wood_tint * 0.85)
        # Waist-high balustrade & gallery roof posts
        m.box(NARRA, w, 0.12, 0.14, (0, y + 1.05, sz * (d / 2 - 0.10)), I3, wood_tint)
        m.box(NARRA, w, 0.12, 0.14, (0, y + 0.22, sz * (d / 2 - 0.10)), I3, wood_tint)
        n_posts = 7 if lean else 11
        for k in range(n_posts):
            px = -w / 2 + 1.0 + k / (n_posts - 1) * (w - 2.0)
            m.box(NARRA, 0.14, 2.35, 0.14, (px, y + 1.25, sz * (d / 2 - 0.10)), I3, wood_tint, skip=('-y', '+y'))
        if not lean:
            for k in range(28):
                bx = -w / 2 + 1.2 + k / 27 * (w - 2.4)
                m.box(NARRA, 0.06, 0.78, 0.06, (bx, y + 0.62, sz * (d / 2 - 0.10)), I3, wood_tint * 1.1, skip=('-y', '+y'))

    # Covered pitched clay-tile gallery roof overhead (y = 9.2..10.35)
    rh = 1.15
    half_s = d / 2 + 0.45
    ang = math.atan2(rh, half_s)
    slope_len = math.hypot(half_s, rh)
    for s in (-1, 1):
        R_s = _turn_y(0 if s > 0 else math.pi) @ np.array([[1, 0, 0], [0, math.cos(ang), -math.sin(ang)], [0, math.sin(ang), math.cos(ang)]])
        si.roof(m, w, slope_len, (0, y + 2.40 + rh / 2, s * half_s / 2), R_s, roof_tint, eave=True, lean=lean)
    si.ridge(m, w, (0, y + 2.40 + rh + 0.04, 0), I3, roof_tint * 0.92, step=0.45)


def _stable_veranda(m, i, lean=False):
    """Open timber stable veranda along north courtyard of base block."""
    w, d = i['w'], i['d']
    cx, cy, cz = i['x'], i['y'], i['z']
    wood_tint = lin('#6b4229') / lin('#5a3521')
    roof_tint = lin('#9e523a') / lin('#8f4a33')
    # Sloped clay-tile lean-to roof dropping from north (-10.65) to south (-3.9)
    rh = 1.35
    ang = math.atan2(rh, d)
    slope_len = math.hypot(d, rh)
    R_s = np.array([[1, 0, 0], [0, math.cos(ang), -math.sin(ang)], [0, math.sin(ang), math.cos(ang)]])
    si.roof(m, w, slope_len, (cx, cy + rh / 2 - 0.15, cz), R_s, roof_tint, eave=True, lean=lean)
    # Hitching rail & feed trough inside stable bay
    m.box(NARRA, w * 0.78, 0.10, 0.10, (cx, 1.05, cz - d * 0.30), I3, wood_tint)


def _passage_bridge(m, i, lean=False):
    """Upper-storey covered carriage-passage bridge in dense-a."""
    w, h, d = i['w'], i['h'], i['d']
    cx, cy, cz = i['x'], i['y'], i['z']
    wash = lin('#efe8d8') / lin('#efe8d8')
    wood_tint = lin('#6b4229') / lin('#5a3521')
    roof_tint = lin('#9e523a') / lin('#8f4a33')
    # Main bridge box + underside timber joists + side capiz windows
    m.box(WHITEWASH, w, h, d, (cx, cy, cz), I3, wash, bevel=0.015)
    for kz in (-d / 2, d / 2):
        si._panes(m, (cx, cy - 0.45, cz + kz + (0.04 if kz > 0 else -0.04)), _turn_y(0 if kz > 0 else math.pi), w * 0.75, 1.55)
        m.box(NARRA, w + 0.12, 0.22, 0.14, (cx, cy - h / 2, cz + kz), I3, wood_tint)
    # Pitched roof over the passage
    rh = 1.4
    half_s = d / 2 + 0.4
    ang = math.atan2(rh, half_s)
    slope_len = math.hypot(half_s, rh)
    for s in (-1, 1):
        R_s = _turn_y(0 if s > 0 else math.pi) @ np.array([[1, 0, 0], [0, math.cos(ang), -math.sin(ang)], [0, math.sin(ang), math.cos(ang)]])
        si.roof(m, w + 0.4, slope_len, (cx, cy + h / 2 + rh / 2, cz + s * half_s / 2), R_s, roof_tint, eave=True, lean=lean)
    si.ridge(m, w + 0.4, (cx, cy + h / 2 + rh + 0.04, cz), I3, roof_tint * 0.92, step=0.45)


def _fountain(m, at, radius=1.5, tall=2.4):
    """Colonial stone basin fountain with fluted pedestal and upper bowl."""
    stone = lin('#cfc4ae')
    # Outer basin rim & water surface
    rings_basin = [(radius * 0.92, 0.0), (radius, 0.08), (radius, 0.56), (radius * 0.86, 0.56), (radius * 0.82, 0.18), (0.05, 0.18)]
    m.lathe(WHITEWASH, rings_basin, 10, at, I3, stone, caps=(True, False), smooth=False)
    m.lathe(COBBLE, [(radius * 0.80, 0.44), (0.05, 0.44)], 10, at, I3, (0.14, 0.22, 0.24), caps=(False, True))
    # Pedestal & upper scalloped bowl
    rings_col = [(0.36, 0.18), (0.28, 0.55), (0.20, 1.35), (radius * 0.48, 1.55), (radius * 0.52, 1.72), (0.16, 1.78), (0.12, tall - 0.25), (0.22, tall - 0.10), (0.02, tall)]
    m.lathe(WHITEWASH, rings_col, 10, at, I3, stone * 1.04, caps=(False, False))


def _block_extras(m, data, lean=False):
    """Signature block extras where the brief title adds detail not in raw blockout items."""
    bname = data.get('name', '')
    if bname == 'dense-b':
        _kiln_yard(m, lean)
    elif bname == 'tee-b':
        # Compact colonial fountain tucked in the west sidewalk niche
        _fountain(m, (-7.2, 0.0, 0.0), radius=0.95, tall=1.95)
    elif bname == 'crossing-b':
        # Four wrought-iron Vigan street lamps on sidewalk corners
        for sx, sz in ((-7.2, -7.2), (7.2, -7.2), (-7.2, 7.2), (7.2, 7.2)):
            m.push(sx, 0.14, sz, math.atan2(-sx, -sz))
            p_iron_lamp(m)
            m.pop()
    elif bname == 'corner-b':
        # Decorative brick & peeling-whitewash courtyard garden wall crest along north yard
        m.box(BRICK, 14.4, 1.05, 0.36, (0.0, 0.525, -7.2), I3, lin('#ffffff'), bevel=0.015)
        m.box(WHITEWASH, 14.6, 0.16, 0.44, (0.0, 1.12, -7.2), I3, lin('#e5dac4'), bevel=0.012)


# ------------------------------------------------------------------ block builder
def _item(m, i, blocked, doors, capiz_bands, block_name='', bounds=None, lean=False):
    mat = i['material'].partition('#')[0]
    shape = i['shape']
    w, h, d = i['w'], i['h'], i['d']
    at = (i['x'], i['y'], i['z'])
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    c = lin(i['color'])

    # Specialty overrides per block
    if block_name == 'landmark':
        if shape == 'box' and mat == 'stone' and h < 0.5 and w > 15.0:
            m.box(COBBLE, w, h, d, at, R, lin('#c4b9a6'), bevel=0.02, skip=('-y',))
            return
        if abs(i['x'] - 2.0) < 1.0 and abs(i['z']) < 1.0:
            if shape == 'box' and mat in (BRICK, WHITEWASH) and h >= 3.0:
                _tower_tier(m, i, lean)
                return
            if shape == 'box' and mat == 'stone' and h < 0.6 and w < 12.0:
                _tower_cornice(m, i, lean)
                return
            if shape == 'dome' and mat == 'roof_tile':
                _tower_dome(m, i)
                return
    if block_name == 'dense-b' and i['x'] < -2.4 and i['z'] < -2.4 and i['y'] > 0.3:
        return  # replaced by _kiln_yard()
    if block_name == 'high':
        if mat == NARRA and w >= 20.0 and abs(i['y'] - 6.85) < 0.4:
            _gallery_bridge(m, i, lean)
            return
        if mat == NARRA and w >= 20.0 and abs(i['y'] - 7.5) < 0.4:
            return  # railings built inside _gallery_bridge()
    if block_name == 'base' and mat == WHITEWASH and w >= 15.0 and h < 0.6:
        _stable_veranda(m, i, lean)
        return
    if block_name == 'dense-a' and abs(i['x']) < 1.0 and abs(i['z']) < 1.0 and i['y'] > 4.0:
        _passage_bridge(m, i, lean)
        return
    if block_name == 'plaza' and abs(i['x']) < 1.0 and abs(i['z']) < 1.0:
        if shape == 'cylinder' and i['y'] < 0.5:
            _fountain(m, (0, 0, 0), radius=1.5, tall=2.6)
        return

    if shape == 'prism' and mat == 'roof_tile':
        _vigan_roof(m, i, bounds=bounds, lean=lean)
        return
    if shape == 'leaves':
        m.leaves(i['x'], i['y'], i['z'], w / 2 * 1.35, h / 2 * 1.2, 24 if lean else 44, lin('#4e6e34') * 1.15, int(abs(i['x'] * 13 + i['z'] * 7)), 0.72)
        return
    if shape == 'dome':
        rings = [(w * math.cos(a), h * math.sin(a) - h / 2) for a in np.linspace(0, math.pi / 2, 7)]
        m.lathe(ROOF, rings, 12, at, R, c / lin('#8f4a33'), caps=(True, False))
        return
    if shape == 'cylinder':
        top = i.get('top', w)
        if mat in ('bark', 'timber'):
            m.lathe(NARRA, [(w / 2, -h / 2), (top / 2, h / 2)], 8, at, R, lin('#4d3a2a') / lin('#5a3521'), caps=(False, False))
        else:
            bmat = BRICK if mat == 'stone' else (WHITEWASH if mat == 'whitewash_peeling' else NARRA)
            m.lathe(bmat, [(w / 2, -h / 2), (top / 2, h / 2)], 10, at, R, c, caps=(True, True))
        return

    # Boxes
    if mat == COBBLE and h < 0.35 and max(w, d) >= 8.0:
        return  # handled smoothly by ground()
    if mat == BRICK and h < 0.35 and max(w, d) >= 3.0:
        m.box(BRICK, w, h, d, at, R, lin('#ebe1d8'), bevel=0.015, skip=('-y',))
        return
    if mat == BRICK and h >= 2.4 and i['y'] - h / 2 < 1.0:
        _vigan_ground_floor(m, i, blocked, doors, lean)
        return
    if mat == WHITEWASH and h >= 2.4 and i['y'] >= 3.0:
        _vigan_upper_floor(m, i, blocked, capiz_bands, lean)
        return
    if mat == NARRA and h <= 0.35 and min(w, d) <= 1.2 and max(w, d) >= 2.5:
        _volada_cornice(m, i, lean)
        return
    if mat == NARRA and 2.5 <= h <= 3.6 and min(w, d) < 0.35 and max(w, d) >= 2.2:
        return  # built recessed inside _vigan_ground_floor arch
    if mat == 'capiz' and 1.2 <= h <= 2.6 and min(w, d) < 0.35:
        return  # built recessed inside _vigan_upper_floor gallery

    # Fallback mapped boxes — stay inside the 8-material block palette (no lime_plaster)
    mat_map = {'stone': WHITEWASH, 'capiz': SHELL, 'timber': NARRA, 'roof_tile': ROOF}
    bmat = mat_map.get(mat, mat if mat in TILE and mat != PLASTER else WHITEWASH)
    m.box(bmat, w, h, d, at, R, c, bevel=0.015 if min(w, h, d) > 0.25 else 0.0)


def ground(m, half_x, half_z, step=2.0):
    """Dry river-cobble street with gentle crown, returning strictly to y=0 along edges."""
    nx, nz = round(2 * half_x / step), round(2 * half_z / step)
    v = []
    for j in range(nz + 1):
        for i in range(nx + 1):
            x, z = -half_x + i * step, -half_z + j * step
            edge = min(1.0, (half_x - abs(x)) / 3.0, (half_z - abs(z)) / 3.0)
            crown = 0.025 * max(0.0, 1.0 - (abs(x) / 6.0) ** 2) * edge
            v.append((x, crown - 0.018 * edge * _rnd(x, z, 2), z))
    m.add(COBBLE, v, [(j * (nx + 1) + i, (j + 1) * (nx + 1) + i, (j + 1) * (nx + 1) + i + 1, j * (nx + 1) + i + 1) for j in range(nz) for i in range(nx)], smooth=True)


def drains(m, data):
    """Iron gutter grates near road mouths."""
    for k, s in enumerate(data.get('sides', [])):
        if s != 'road' or data.get('cells') != 1:
            continue
        dx, dz = [(0, -1), (1, 0), (0, 1), (-1, 0)][k]
        for e in (-1, 1):
            m.push(dx * 12.2 - dz * e * 5.65, 0, dz * 12.2 + dx * e * 5.65, math.pi / 2 if dx else 0)
            for q in range(7):
                m.box(METAL, 0.38, 0.022, 0.035, (0, 0.006, -0.3 + q * 0.1), tint=IRON, skip=('-y',))
            for q in (-1, 1):
                m.box(METAL, 0.05, 0.026, 0.80, (q * 0.19, 0.006, 0), tint=IRON, skip=('-y',))
            m.pop()


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False):
    """Builds a finished Vigan block (or stage). Returns root object with root['triangles']."""
    name = name or data.get('name', 'Block')
    items = [i for i in data['items'] if far or not (i['material'].startswith('facade') or max(abs(i['x']), abs(i['z'])) > 92)]
    m = ViganModel()
    blocked = _blocked_fn(items)
    doors = _carriage_doors(items)
    capiz_bands = _capiz_bands(items)
    size = data.get('size')
    bounds = (size[0] / 2, size[1] / 2) if size else None

    for i in items:
        _item(m, i, blocked, doors, capiz_bands, name, bounds, lean)

    _block_extras(m, data, lean)

    if detail:
        drains(m, data)
    if floor:
        if size and data.get('cells'):
            ground(m, size[0] / 2, size[1] / 2)
        elif 'layout' in data:
            ground(m, 80, 80)

    limit = 50000 if data.get('cells', 1) > 1 else LIMIT
    if data.get('cells') and m.triangles() > limit and not lean:
        return block(data, name, props, floor, far, detail, True)

    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = ViganModel()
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


def _setup_cycles_gpu(samples=64, width=1920, height=1080):
    sk.cycles(samples=samples, width=width, height=height)
    sc = bpy.context.scene
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for dev_type in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = dev_type
            prefs.get_devices()
            if any(d.type == dev_type for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == dev_type)
                sc.cycles.device = 'GPU'
                break
        except Exception:
            pass


def preview_straight_a():
    import sabit_look as sl
    from mathutils import Vector

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    mods = ss.load('stages/vigan/blockout/modules.json')
    sa = ss.module(mods, 'straight-a')
    root = block(sa, name='straight-a', props=True, floor=True)
    person = ss.person()
    person.location = (-2.5, 0, 0)
    person.parent = root

    sl.look('vigan', 'noon')
    horizon = bpy.data.objects.get('SABIT Look Horizon')
    if horizon:
        horizon.hide_render = True
        horizon.hide_viewport = True

    _setup_cycles_gpu(samples=64, width=1920, height=1080)
    sc = bpy.context.scene
    out_dir = os.path.join(sk.ROOT, 'stages', 'vigan', 'renders')
    os.makedirs(out_dir, exist_ok=True)

    mats = set()
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.parent == root:
            for m in o.data.materials:
                mats.add(m.name)
    print(f"straight-a triangles: {root['triangles']} | materials ({len(mats)}): {sorted(mats)}", flush=True)

    cams = [
        ('straight_a_eye.jpg', Vector((0.0, -14.5, 1.7)), Vector((0.0, 12.0, 4.2)), 26),
        ('straight_a_3q.jpg', Vector((-26.0, -28.0, 22.0)), Vector((0.0, 0.0, 3.5)), 35),
    ]
    for fname, loc, target, lens in cams:
        cam_data = bpy.data.cameras.new(fname)
        cam_data.lens = lens
        cam = bpy.data.objects.new(fname, cam_data)
        cam.location = loc
        cam.rotation_euler = (target - loc).to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(cam)
        sc.camera = cam
        sc.render.image_settings.file_format = 'JPEG'
        sc.render.image_settings.quality = 94
        sc.render.filepath = os.path.join(out_dir, fname)
        bpy.ops.render.render(write_still=True)


def render_module_sheet(scratch_dir):
    """Renders all 17 Vigan blocks in Cycles GPU from a consistent 3/4 angle + saves stats.json."""
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    mods = ss.load('stages/vigan/blockout/modules.json')['modules']
    stats = []

    for m_data in mods:
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        for me in list(bpy.data.meshes):
            bpy.data.meshes.remove(me)
        for mat in list(bpy.data.materials):
            bpy.data.materials.remove(mat)

        bname = m_data['name']
        is_edge = m_data['role'] == 'edge'
        root = block(m_data, name=bname, props=not is_edge, floor=not is_edge)

        # Place 1.8 m scale figure cleanly in front / center
        person = ss.person()
        if bname == 'landmark':
            person.location = (-16.0, 2.0, 0.0)
        elif bname in ('edge', 'edge-corner'):
            person.location = (0.0, -5.8, 0.0)
        elif bname == 'plaza':
            person.location = (4.0, -3.5, 0.0)
        else:
            person.location = (-2.2, 0.0, 0.0)
        person.parent = root

        # Measure block mesh stats (excluding person & props)
        mats = set()
        lo = np.array([np.inf, np.inf, np.inf])
        hi = np.array([-np.inf, -np.inf, -np.inf])
        for o in bpy.data.objects:
            if o.type == 'MESH' and o.parent == root and 'props' not in o.name and 'person' not in o.name.lower():
                for m in o.data.materials:
                    mats.add(m.name)
                for v in o.data.vertices:
                    co = o.matrix_world @ v.co
                    lo = np.minimum(lo, [co.x, co.z, -co.y])
                    hi = np.maximum(hi, [co.x, co.z, -co.y])

        sl.look('vigan', 'noon')
        horizon = bpy.data.objects.get('SABIT Look Horizon')
        if horizon:
            horizon.hide_render = True
            horizon.hide_viewport = True

        # Clean light-grey studio background for module sheet cards
        w = bpy.context.scene.world
        if w and w.use_nodes:
            bg = w.node_tree.nodes.get('Background')
            if bg:
                for lnk in list(bg.inputs['Color'].links):
                    w.node_tree.links.remove(lnk)
                bg.inputs['Color'].default_value = (0.78, 0.78, 0.79, 1.0)
                bg.inputs['Strength'].default_value = 1.0

        is_wide = bname == 'landmark'
        rw, rh = (1200, 620) if is_wide else (600, 620)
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

        info = {
            'name': bname,
            'title': m_data.get('title', bname),
            'size': m_data.get('size', [32, 32]),
            'hooks': len(m_data.get('hooks', [])),
            'triangles': int(root['triangles']),
            'materials': sorted(mats),
            'lo': [round(float(x), 2) for x in lo],
            'hi': [round(float(x), 2) for x in hi],
        }
        stats.append(info)
        print(f"{bname:12s} | tris={info['triangles']:5d} | mats={len(mats)} | x=[{info['lo'][0]},{info['hi'][0]}] z=[{info['lo'][2]},{info['hi'][2]}]", flush=True)

    json.dump(stats, open(os.path.join(scratch_dir, 'stats.json'), 'w'), indent=1)


def compose_module_sheet(scratch_dir):
    """Composes 3840x2160 stages/vigan/module_sheet.jpg from rendered block cards."""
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

    f_h1 = font(84, bold=True)
    f_sub = font(32, bold=False)
    f_name = font(26, bold=True)
    f_meta = font(21, bold=False)

    draw.text((88, 48), 'VIGAN: FINISHED BLOCKS', fill=(30, 32, 36), font=f_h1)
    draw.text((92, 148), 'Every block on the 32 m grid, all from the same angle. The figure is 1.8 m tall.', fill=(72, 74, 78), font=f_sub)

    rows = [
        [('landmark', 2), ('base', 1), ('straight-a', 1), ('straight-b', 1), ('corner-a', 1)],
        [('corner-b', 1), ('tee-a', 1), ('tee-b', 1), ('crossing-a', 1), ('crossing-b', 1), ('dense-a', 1)],
        [('dense-b', 1), ('dense-c', 1), ('plaza', 1), ('high', 1), ('edge', 1), ('edge-corner', 1)],
    ]
    margin_x, top_y = 88, 224
    gap_x, gap_y = 26, 26
    col_w = (3840 - 2 * margin_x - 5 * gap_x) // 6
    row_h = (2160 - top_y - 68 - 2 * gap_y) // 3

    for r_idx, row in enumerate(rows):
        cx = margin_x
        cy = top_y + r_idx * (row_h + gap_y)
        for bname, span in row:
            cw = span * col_w + (span - 1) * gap_x
            draw.rounded_rectangle((cx, cy, cx + cw, cy + row_h), radius=14, fill=(238, 238, 239), outline=(204, 204, 206), width=2)
            im = Image.open(os.path.join(scratch_dir, f'{bname}.jpg')).convert('RGB')
            pad = 12
            img_w, img_h = cw - 2 * pad, row_h - 92
            im_r = im.resize((img_w, img_h), Image.Resampling.LANCZOS)
            sheet.paste(im_r, (cx + pad, cy + 52))
            st = by_name[bname]
            draw.text((cx + 20, cy + 16), f"{bname}  —  {st['title']}", fill=(32, 34, 38), font=f_name)
            sw, sd = st['size']
            draw.text((cx + 20, cy + row_h - 36), f"{sw} × {sd} m, {st['hooks']} hooks, {st['triangles'] / 1000:.1f}k triangles", fill=(85, 88, 92), font=f_meta)
            cx += cw + gap_x

    out_path = os.path.join(os.path.dirname(_HERE), 'stages', 'vigan', 'module_sheet.jpg')
    sheet.save(out_path, quality=94, subsampling=0)
    print('Saved:', out_path, flush=True)


def render_prop_sheet(scratch_dir):
    """Renders all 13 Vigan props & vehicles individually + saves prop_stats.json."""
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    brief = json.load(open(os.path.join(os.path.dirname(_HERE), 'stages', 'vigan', 'brief.json')))
    items = brief['props'] + brief['vehicles']
    stats = []

    for item in items:
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        for me in list(bpy.data.meshes):
            bpy.data.meshes.remove(me)
        for mat in list(bpy.data.materials):
            bpy.data.materials.remove(mat)

        pname = item['name']
        root = prop(pname, location=(0, 0, 0), turn=0.0)

        # Measure exact bounds in game Y-up axes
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

        # Studio shadow catcher plane
        bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0, 0, 0))
        floor = bpy.context.object
        fm = bpy.data.materials.new('PropStudioFloor')
        fm.use_nodes = True
        bsdf = next(n for n in fm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        bsdf.inputs['Base Color'].default_value = (0.78, 0.78, 0.79, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.9
        floor.data.materials.append(fm)

        sl.look('vigan', 'noon')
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

        _setup_cycles_gpu(samples=64, width=720, height=620)
        sc = bpy.context.scene
        cam_data = bpy.data.cameras.new('PropCam')
        cam_data.lens = 42
        cam = bpy.data.objects.new('PropCam', cam_data)
        span = max(float(size[0]), float(size[1]), float(size[2]), 0.8)
        center = Vector((float((lo[0] + hi[0]) / 2), -float((lo[2] + hi[2]) / 2), float((lo[1] + hi[1]) / 2)))
        dist = span * 2.05 + 0.45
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
    """Composes 3840x2160 stages/vigan/prop_sheet.jpg from rendered prop cards."""
    from PIL import Image, ImageDraw, ImageFont

    stats = json.load(open(os.path.join(scratch_dir, 'prop_stats.json')))
    sheet = Image.new('RGB', (3840, 2160), (226, 226, 227))
    draw = ImageDraw.Draw(sheet)

    def font(sz, bold=False):
        for p in ([r'C:\Windows\Fonts\arialbd.ttf'] if bold else [r'C:\Windows\Fonts\arial.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    f_h1 = font(84, bold=True)
    f_sub = font(32, bold=False)
    f_name = font(28, bold=True)
    f_meta = font(21, bold=False)

    draw.text((88, 48), 'VIGAN: PROPS & VEHICLES', fill=(30, 32, 36), font=f_h1)
    draw.text((92, 148), 'Thirteen props and vehicles. Sizes in metres: width x height x depth.', fill=(72, 74, 78), font=f_sub)

    cat_color = {
        'cover, solid': (62, 108, 152),
        'breaks': (194, 118, 42),
        'can explode': (184, 52, 46),
        'hanging or plant': (68, 128, 66),
        'scenery': (68, 128, 66),
    }

    margin_x, top_y = 88, 224
    gap_x, gap_y = 28, 28
    cols = 5
    col_w = (3840 - 2 * margin_x - (cols - 1) * gap_x) // cols
    row_h = (2160 - top_y - 68 - 2 * gap_y) // 3

    for idx, st in enumerate(stats):
        r_idx, c_idx = idx // cols, idx % cols
        cx = margin_x + c_idx * (col_w + gap_x)
        cy = top_y + r_idx * (row_h + gap_y)
        draw.rounded_rectangle((cx, cy, cx + col_w, cy + row_h), radius=14, fill=(238, 238, 239), outline=(204, 204, 206), width=2)
        bar = cat_color.get(st['use'], (90, 95, 100))
        draw.rectangle((cx + 14, cy + 4, cx + col_w - 14, cy + 12), fill=bar)
        im = Image.open(os.path.join(scratch_dir, f"{st['name']}.jpg")).convert('RGB')
        pad = 12
        img_w, img_h = col_w - 2 * pad, row_h - 98
        sheet.paste(im.resize((img_w, img_h), Image.Resampling.LANCZOS), (cx + pad, cy + 56))
        draw.text((cx + 20, cy + 20), st['name'], fill=(32, 34, 38), font=f_name)
        sw, sh, sd = st['size']
        draw.text((cx + 20, cy + row_h - 36), f"{sw:.2f} x {sh:.2f} x {sd:.2f} m  |  {st['triangles']} triangles", fill=(85, 88, 92), font=f_meta)

    out_path = os.path.join(os.path.dirname(_HERE), 'stages', 'vigan', 'prop_sheet.jpg')
    sheet.save(out_path, quality=94, subsampling=0)
    print('Saved:', out_path, flush=True)


def _set_vigan_lamps(placed_blocks, strength):
    """Configures warm amber street lamps, tower arch uplights, and capiz window glow for dusk."""
    for obj in list(bpy.data.objects):
        if obj.name.startswith('VIGAN_LAMP_'):
            bpy.data.objects.remove(obj, do_unlink=True)

    capiz = bpy.data.materials.get(SHELL)
    if capiz and capiz.use_nodes:
        bsdf = next((n for n in capiz.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf:
            if strength > 0:
                bsdf.inputs['Emission Color'].default_value = (1.0, 0.68, 0.30, 1.0)
                bsdf.inputs['Emission Strength'].default_value = 0.55 * strength
            else:
                bsdf.inputs['Emission Strength'].default_value = 0.0

    if strength <= 0:
        return

    idx = 0
    for bdata, bx, by in placed_blocks:
        pts = list(bdata.get('lights', []))
        for p in bdata.get('props', []):
            if p.get('id') == 'iron_lamp':
                pts.append({'x': p['x'], 'y': p.get('y', 0.0) + 2.95, 'z': p['z']})
        for pt in pts:
            ld = bpy.data.lights.new(f'VIGAN_LAMP_{idx}', 'POINT')
            ld.color = (1.0, 0.72, 0.36)
            ld.energy = 260.0 * strength
            ld.shadow_soft_size = 0.22
            lo = bpy.data.objects.new(f'VIGAN_LAMP_{idx}', ld)
            lo.location = (bx + pt['x'], by - pt['z'], max(pt.get('y', 3.0), 2.95))
            bpy.context.scene.collection.objects.link(lo)
            idx += 1

    # Architectural uplights inside the 4 tiers of landmark's civic watch tower
    for tz in (4.8, 8.8, 12.6, 16.0):
        ld = bpy.data.lights.new(f'VIGAN_LAMP_{idx}', 'POINT')
        ld.color = (1.0, 0.70, 0.34)
        ld.energy = 320.0 * strength
        ld.shadow_soft_size = 0.35
        lo = bpy.data.objects.new(f'VIGAN_LAMP_{idx}', ld)
        lo.location = (2.0, 0.0, tz)
        bpy.context.scene.collection.objects.link(lo)
        idx += 1


def render_look(scratch_dir):
    """Renders noon & dusk (wide, street, roof) + 3 material closeups on the assembled Vigan district."""
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

    mods = ss.load('stages/vigan/blockout/modules.json')
    brief = json.load(open(os.path.join(os.path.dirname(_HERE), 'stages', 'vigan', 'brief.json')))
    looks = json.load(open(os.path.join(os.path.dirname(_HERE), 'stages', 'vigan', 'looks.json')))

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

    out_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'vigan', 'renders')
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new('LookCam')
    cam = bpy.data.objects.new('LookCam', cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam

    cams = brief['cameras_for_landmark_blender_axes']
    for time_name in ('noon', 'dusk'):
        sl.look('vigan', time_name)
        horizon = bpy.data.objects.get('SABIT Look Horizon')
        if horizon:
            horizon.hide_render = True
            horizon.hide_viewport = True
        strength = looks['times'][time_name].get('lamps', 0.0)
        _set_vigan_lamps(placed, strength)
        _setup_cycles_gpu(samples=64, width=1920, height=1080)
        sc.render.image_settings.file_format = 'JPEG'
        sc.render.image_settings.quality = 94

        for cam_name in ('wide', 'street', 'roof'):
            cfg = cams[cam_name]
            loc = Vector(cfg['at'])
            tgt = Vector(cfg['to'])
            cam_data.lens = cfg['lens']
            cam.location = loc
            cam.rotation_euler = (tgt - loc).to_track_quat('-Z', 'Y').to_euler()
            sc.render.filepath = os.path.join(out_dir, f'{time_name}_{cam_name}.jpg')
            bpy.ops.render.render(write_still=True)

    # 3 material closeups under noon lighting
    sl.look('vigan', 'noon')
    horizon = bpy.data.objects.get('SABIT Look Horizon')
    if horizon:
        horizon.hide_render = True
        horizon.hide_viewport = True
    _set_vigan_lamps(placed, 0.0)
    _setup_cycles_gpu(samples=64, width=960, height=640)
    sc.render.image_settings.quality = 92

    closeups = [
        ('close_facade.jpg', Vector((-17.5, -6.5, 4.2)), Vector((-24.5, 1.5, 4.8)), 42),
        ('close_cobble.jpg', Vector((-15.0, -2.5, 1.2)), Vector((-19.5, 4.5, 0.2)), 38),
        ('close_roof.jpg', Vector((-14.5, 10.0, 9.2)), Vector((-22.8, 16.5, 8.2)), 44),
    ]
    for fname, loc, tgt, lens in closeups:
        cam_data.lens = lens
        cam.location = loc
        cam.rotation_euler = (tgt - loc).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(scratch_dir, fname)
        bpy.ops.render.render(write_still=True)


def compose_env_sheet(scratch_dir):
    """Composes 3840x2160 stages/vigan/environment_sheet.jpg from 6 renders, 3 closeups, skies, and palette."""
    from PIL import Image, ImageDraw, ImageFont

    stage_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'vigan')
    brief = json.load(open(os.path.join(stage_dir, 'brief.json')))
    sheet = Image.new('RGB', (3840, 2160), (226, 226, 227))
    draw = ImageDraw.Draw(sheet)

    def font(sz, bold=False):
        for p in ([r'C:\Windows\Fonts\arialbd.ttf'] if bold else [r'C:\Windows\Fonts\arial.ttf']):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    f_h1 = font(78, bold=True)
    f_sub = font(30, bold=False)
    f_sec = font(28, bold=True)
    f_cap = font(21, bold=False)
    f_pal = font(20, bold=True)

    draw.text((84, 38), 'VIGAN ENVIRONMENT', fill=(28, 30, 34), font=f_h1)
    draw.text((88, 126), 'Two times of day: Noon (62 deg sun, hard eave shadows) and Dusk (5 deg golden sun, warm amber street lamps).', fill=(70, 72, 76), font=f_sub)

    mx = 84
    gap = 22
    w3 = (3840 - 2 * mx - 2 * gap) // 3
    h_main = 610

    def paste_fit(path, x, y, w, h, label):
        im = Image.open(path).convert('RGB')
        iw, ih = im.size
        scale = max(w / iw, h / ih)
        nw, nh = round(iw * scale), round(ih * scale)
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        left, top = (nw - w) // 2, (nh - h) // 2
        sheet.paste(im.crop((left, top, left + w, top + h)), (x, y))
        draw.text((x + 4, y + h + 6), label, fill=(58, 60, 64), font=f_cap)

    # Row 1: Noon
    draw.text((mx, 178), 'Noon   Sun 62 deg SSW, clear sky, crisp shadows', fill=(32, 34, 38), font=f_sec)
    for idx, (cam_name, lbl) in enumerate((('wide', 'Noon — Wide'), ('street', 'Noon — Street'), ('roof', 'Noon — Roof'))):
        paste_fit(os.path.join(stage_dir, 'renders', f'noon_{cam_name}.jpg'), mx + idx * (w3 + gap), 216, w3, h_main, lbl)

    # Row 2: Dusk
    draw.text((mx, 870), 'Dusk   Sun 5 deg W, warm horizon haze, street lamps & capiz glow', fill=(32, 34, 38), font=f_sec)
    for idx, (cam_name, lbl) in enumerate((('wide', 'Dusk — Wide'), ('street', 'Dusk — Street'), ('roof', 'Dusk — Roof'))):
        paste_fit(os.path.join(stage_dir, 'renders', f'dusk_{cam_name}.jpg'), mx + idx * (w3 + gap), 908, w3, h_main, lbl)

    # Row 3: 3 material closeups + 2 sky panoramas
    w5 = (3840 - 2 * mx - 4 * gap) // 5
    h_sub = 330
    row3_items = [
        (os.path.join(scratch_dir, 'close_facade.jpg'), 'Brick, whitewash & capiz'),
        (os.path.join(scratch_dir, 'close_cobble.jpg'), 'Dry river cobble & curb'),
        (os.path.join(scratch_dir, 'close_roof.jpg'), 'Clay roof tile & narra eaves'),
        (os.path.join(stage_dir, 'sky', 'noon_sky.jpg'), 'Noon sky panorama'),
        (os.path.join(stage_dir, 'sky', 'dusk_sky.jpg'), 'Dusk sky panorama'),
    ]
    for idx, (path, lbl) in enumerate(row3_items):
        paste_fit(path, mx + idx * (w5 + gap), 1580, w5, h_sub, lbl)

    # Bottom palette strip (9 swatches)
    pal = list(brief['palette'].items())
    pw = (3840 - 2 * mx - (len(pal) - 1) * 14) // len(pal)
    py = 1978
    for idx, (pname, hex_col) in enumerate(pal):
        x0 = mx + idx * (pw + 14)
        rgb = tuple(int(hex_col[k:k + 2], 16) for k in (1, 3, 5))
        draw.rounded_rectangle((x0, py, x0 + pw, py + 76), radius=6, fill=rgb, outline=(160, 160, 162), width=1)
        draw.text((x0 + 4, py + 84), f'{pname}  {hex_col}', fill=(42, 44, 48), font=f_pal)

    out_path = os.path.join(stage_dir, 'environment_sheet.jpg')
    sheet.save(out_path, quality=94, subsampling=0)
    print('Saved:', out_path, flush=True)


def render_dusk_only(scratch_dir):
    """Fast re-render of the 3 dusk cameras + recomposes environment_sheet.jpg."""
    import sabit_look as sl
    from mathutils import Vector

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

    mods = ss.load('stages/vigan/blockout/modules.json')
    brief = json.load(open(os.path.join(os.path.dirname(_HERE), 'stages', 'vigan', 'brief.json')))
    looks = json.load(open(os.path.join(os.path.dirname(_HERE), 'stages', 'vigan', 'looks.json')))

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

    out_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'vigan', 'renders')
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new('LookCam')
    cam = bpy.data.objects.new('LookCam', cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam

    sl.look('vigan', 'dusk')
    horizon = bpy.data.objects.get('SABIT Look Horizon')
    if horizon:
        horizon.hide_render = True
        horizon.hide_viewport = True
    _set_vigan_lamps(placed, looks['times']['dusk'].get('lamps', 0.6))
    _setup_cycles_gpu(samples=64, width=1920, height=1080)
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 94

    cams = brief['cameras_for_landmark_blender_axes']
    for cam_name in ('wide', 'street', 'roof'):
        cfg = cams[cam_name]
        loc = Vector(cfg['at'])
        tgt = Vector(cfg['to'])
        cam_data.lens = cfg['lens']
        cam.location = loc
        cam.rotation_euler = (tgt - loc).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(out_dir, f'dusk_{cam_name}.jpg')
        bpy.ops.render.render(write_still=True)


# ------------------------------------------------------------------ Step 5: GLB & .blend export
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


def _export_material(name):
    """Lightweight image-free Principled BSDF material named literally `name` with Tint vertex color."""
    if name == CAPIZ_UNLIT:
        name = SHELL
    key = f'__EXP_{name}'
    m = bpy.data.materials.get(key)
    if m:
        return m
    # Rename any conflicting existing material so the export material owns the exact name
    old = bpy.data.materials.get(name)
    if old:
        old.name = f'__OLD_{name}'
    m = bpy.data.materials.new(name)
    m.name = name
    m.use_nodes = True
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    tint = t.nodes.new('ShaderNodeVertexColor')
    tint.layer_name = 'Tint'
    t.links.new(tint.outputs[0], b.inputs['Base Color'])
    rough, metal = {
        METAL: (0.42, 1.0),
        PAINT: (0.24, 0.14),
        DARK: (0.06, 0.10),
        RUBBER: (0.82, 0.0),
        CLOTH: (0.84, 0.0),
        GLOW: (0.12, 0.0),
        CLAY: (0.38, 0.0),
        NARRA: (0.60, 0.0),
        COBBLE: (0.76, 0.0),
        BRICK: (0.86, 0.0),
        WHITEWASH: (0.86, 0.0),
        ROOF: (0.82, 0.0),
        SHELL: (0.45, 0.0),
        LEAF: (0.55, 0.0),
    }.get(name, (0.75, 0.0))
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m


def _make_export_materials(root):
    """Replaces all materials on non-COL meshes under `root` with image-free export materials."""
    orig_names = {}
    for o in [root] + list(root.children_recursive):
        if o.type != 'MESH' or o.name.startswith('COL_'):
            continue
        for mat in o.data.materials:
            if mat is not None and id(mat) not in orig_names:
                base = mat.name.split('.')[0]
                orig_names[id(mat)] = SHELL if base == CAPIZ_UNLIT else base

    for mat in list(bpy.data.materials):
        if not mat.name.startswith('__SRC_'):
            mat.name = f'__SRC_{mat.name}'

    palette = {
        BRICK: lin('#9c4f36'),
        WHITEWASH: lin('#d9cfbb'),
        NARRA: lin('#5a3521'),
        COBBLE: lin('#8f877a'),
        ROOF: lin('#8f4a33'),
        SHELL: lin('#d9d3c2'),
        LEAF: lin('#4e6e34'),
        METAL: lin('#4a4e52'),
        CLAY: lin('#7b3d28'),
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
                    METAL: (0.42, 1.0), PAINT: (0.24, 0.14), DARK: (0.06, 0.10),
                    RUBBER: (0.82, 0.0), CLOTH: (0.84, 0.0), GLOW: (0.12, 0.0),
                    CLAY: (0.38, 0.0), NARRA: (0.60, 0.0), COBBLE: (0.76, 0.0),
                    BRICK: (0.86, 0.0), WHITEWASH: (0.86, 0.0), ROOF: (0.82, 0.0),
                    SHELL: (0.45, 0.0), LEAF: (0.55, 0.0),
                }.get(base, (0.75, 0.0))
                b.inputs['Roughness'].default_value = rough
                b.inputs['Metallic'].default_value = metal
                cache[base] = em
            o.data.materials[idx] = cache[base]


def _add_lod0_metadata(m_data, root):
    """Adds COL_<surface>_<n> collision boxes and HOOK/PERCH/COVER/SPAWN/LIGHT/VEHICLE empties under `root`."""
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

    lt_pts = list(m_data.get('lights', []))
    for p in m_data.get('props', []):
        if p.get('id') == 'iron_lamp':
            lt_pts.append({'x': p['x'], 'y': p.get('y', 0.0) + 2.95, 'z': p['z']})
    for idx, p in enumerate(lt_pts):
        add_empty(f'LIGHT_{idx}', p)

    for idx, v in enumerate(m_data.get('vehicles', [])):
        add_empty(f"VEHICLE_{v['kind']}_{idx}", v, yaw=v.get('yaw', 0.0))


def _mesh_tris(root):
    total = 0
    for o in [root] + list(root.children_recursive):
        if o.type == 'MESH' and not o.name.startswith('COL_'):
            total += sum(max(1, len(p.vertices) - 2) for p in o.data.polygons)
    return total


def _decimate_root(root, target_tris):
    """Collapses mesh children of `root` down to at most `target_tris` triangles."""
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
    """Exports all 17 block LODs (51 files) and 13 prop/vehicle GLBs into stages/vigan/glb/."""
    stage_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'vigan')
    glb_dir = os.path.join(stage_dir, 'glb')
    os.makedirs(glb_dir, exist_ok=True)
    mods = ss.load('stages/vigan/blockout/modules.json')['modules']
    brief = json.load(open(os.path.join(stage_dir, 'brief.json')))
    limits = {m['name']: int(m['max_triangles']) for m in brief['modules']}

    total_bytes = 0
    for m_data in mods:
        bname = m_data['name']
        is_edge = m_data['role'] == 'edge'
        lim = limits[bname]

        # LOD0
        _clear_scene()
        root0 = block(m_data, name=bname, props=False, floor=not is_edge, detail=True, lean=False)
        tris0 = int(root0['triangles'])
        _add_lod0_metadata(m_data, root0)
        _make_export_materials(root0)
        p0 = os.path.join(glb_dir, f'{bname}_lod0.glb')
        _export_selected_glb(root0, p0)
        total_bytes += os.path.getsize(p0)

        # LOD1 (~50%)
        _clear_scene()
        root1 = block(m_data, name=bname, props=False, floor=not is_edge, detail=False, lean=True)
        t1_target = min(max(100, int(tris0 * 0.50)), int(lim * 0.56))
        tris1 = _decimate_root(root1, t1_target)
        _make_export_materials(root1)
        p1 = os.path.join(glb_dir, f'{bname}_lod1.glb')
        _export_selected_glb(root1, p1)
        total_bytes += os.path.getsize(p1)

        # LOD2 (~15%)
        _clear_scene()
        root2 = block(m_data, name=bname, props=False, floor=not is_edge, detail=False, lean=True)
        t2_target = min(max(120, int(tris0 * 0.16)), int(lim * 0.22))
        tris2 = _decimate_root(root2, t2_target)
        _make_export_materials(root2)
        p2 = os.path.join(glb_dir, f'{bname}_lod2.glb')
        _export_selected_glb(root2, p2)
        total_bytes += os.path.getsize(p2)

        print(f"{bname:12s} | lod0={tris0:5d} lod1={tris1:5d} lod2={tris2:5d} | KB=({os.path.getsize(p0)//1024}, {os.path.getsize(p1)//1024}, {os.path.getsize(p2)//1024})", flush=True)

    for item in brief['props'] + brief['vehicles']:
        pname = item['name']
        _clear_scene()
        rootp = prop(pname, location=(0, 0, 0), turn=0.0)
        _make_export_materials(rootp)
        pp = os.path.join(glb_dir, f'prop_{pname}.glb')
        _export_selected_glb(rootp, pp)
        total_bytes += os.path.getsize(pp)
        print(f"prop_{pname:14s} | tris={int(rootp['triangles']):4d} | KB={os.path.getsize(pp)//1024}", flush=True)

    print(f"TOTAL GLB SIZE: {total_bytes / 1e6:.2f} MB across {len(mods) * 3 + len(brief['props']) + len(brief['vehicles'])} files", flush=True)


def save_vigan_blend():
    """Saves stages/vigan/vigan.blend with all 17 blocks and 13 props using relative texture paths."""
    _clear_scene()
    stage_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'vigan')
    mods = ss.load('stages/vigan/blockout/modules.json')['modules']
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
        is_edge = m_data['role'] == 'edge'
        root = block(m_data, name=bname, props=True, floor=not is_edge)
        if bname == 'landmark':
            root.location = (0.0, 0.0, 0.0)
        else:
            k = idx - 1
            root.location = ((k % 4) * 48.0 - 48.0, 48.0 + (k // 4) * 48.0, 0.0)
        move_to_col(root, col_blocks)

    for idx, item in enumerate(brief['props'] + brief['vehicles']):
        pname = item['name']
        rp = prop(pname, location=((idx - 6) * 6.0, -34.0, 0.0), turn=0.0)
        move_to_col(rp, col_props)

    out_blend = os.path.join(stage_dir, 'vigan.blend')
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
    print(f"Saved: {out_blend} ({os.path.getsize(out_blend) / 1e6:.2f} MB)", flush=True)


def verify_glbs(scratch_dir):
    """Imports 3 GLBs and renders glb_three.jpg, plus straight-a + crossing-a joint_check.jpg."""
    import sabit_look as sl
    from mathutils import Vector

    os.makedirs(scratch_dir, exist_ok=True)
    glb_dir = os.path.join(os.path.dirname(_HERE), 'stages', 'vigan', 'glb')

    def import_glb_root(fname, loc=(0, 0, 0)):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(glb_dir, fname))
        added = [o for o in bpy.data.objects if o not in before]
        roots = [o for o in added if o.parent is None]
        for o in added:
            if o.name.startswith('COL_'):
                o.hide_render = True
                o.hide_viewport = True
        for r in roots:
            r.location = loc
        return roots

    # 1. Import 3 GLBs into an empty scene
    _clear_scene()
    import_glb_root('landmark_lod0.glb', (0.0, 0.0, 0.0))
    import_glb_root('prop_tricycle.glb', (-16.0, -12.0, 0.0))
    import_glb_root('prop_tour_van.glb', (-12.0, -16.0, 0.0))

    sl.look('vigan', 'noon')
    horizon = bpy.data.objects.get('SABIT Look Horizon')
    if horizon:
        horizon.hide_render = True
        horizon.hide_viewport = True
    _setup_cycles_gpu(samples=64, width=1600, height=900)
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new('VerifyCam')
    cam_data.lens = 28
    cam = bpy.data.objects.new('VerifyCam', cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = Vector((-30.0, -32.0, 14.0))
    cam.rotation_euler = (Vector((-6.0, -4.0, 3.5)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 94
    sc.render.filepath = os.path.join(scratch_dir, 'glb_three.jpg')
    bpy.ops.render.render(write_still=True)

    # 2. straight-a + crossing-a side-by-side eye-level joint check (seam at y = -16.0)
    _clear_scene()
    import_glb_root('straight-a_lod0.glb', (0.0, 0.0, 0.0))
    import_glb_root('crossing-a_lod0.glb', (0.0, -32.0, 0.0))

    sl.look('vigan', 'noon')
    horizon = bpy.data.objects.get('SABIT Look Horizon')
    if horizon:
        horizon.hide_render = True
        horizon.hide_viewport = True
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
    if args and args[0] == '--preview-straight-a':
        preview_straight_a()
    elif args and args[0] == '--module-sheet':
        render_module_sheet(args[1])
    elif args and args[0] == '--compose-module-sheet':
        compose_module_sheet(args[1])
    elif args and args[0] == '--prop-sheet':
        render_prop_sheet(args[1])
    elif args and args[0] == '--compose-prop-sheet':
        compose_prop_sheet(args[1])
    elif args and args[0] == '--render-look':
        render_look(args[1])
    elif args and args[0] == '--render-dusk':
        render_dusk_only(args[1])
    elif args and args[0] == '--compose-env-sheet':
        compose_env_sheet(args[1])
    elif args and args[0] == '--export-glbs':
        export_glbs()
    elif args and args[0] == '--save-blend':
        save_vigan_blend()
    elif args and args[0] == '--verify-glbs':
        verify_glbs(args[1])
