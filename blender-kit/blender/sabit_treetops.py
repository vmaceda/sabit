"""SABIT: Treetops — a village of decks, nests and rope bridges in the crowns of giant rainforest trees.

    import sabit_stage as ss, sabit_treetops as st
    mods = ss.load("stages/treetops/blockout/modules.json")
    st.block(ss.module(mods, "straight-a"))
    st.prop("lantern_post", (2, 0, 0), turn=0.3)

    blender -b --python blender/sabit_treetops.py -- --block straight-a out.jpg
    blender -b --python blender/sabit_treetops.py -- --export

Metres, Z up in Blender (Model builds in game axes Y up, north -Z, then converts).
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
    import sabit_divisoria as sd  # noqa: E402
    import sabit_intramuros as si  # noqa: E402
    import sabit_kit as sk  # noqa: E402
    import sabit_stage as ss  # noqa: E402
    import sabit_vehicles as sv  # noqa: E402
    import sabit_wild as w  # noqa: E402
    from sabit_wild import I3, lin, rnd, turn_y, coarse, board, stick, cane  # noqa: E402
    TIMBER, LEAF, GRASS, METAL, GLOW, DARK = si.TIMBER, si.LEAF, si.GRASS, si.METAL, si.GLOW, si.DARK
else:
    I3 = np.eye(3)
    TIMBER, LEAF, GRASS, METAL, GLOW, DARK = 'dark_timber', 'leaf_cards', 'rampart_grass', 'metal', 'glow', 'dark'
    si = None

KIT = os.path.dirname(_HERE)
BARK = 'bark_giant'
DECK = 'deck_plank'
BALETE = 'balete_root'
BAMBOO_MAT = 'woven_bamboo'
MUD = 'eroded_mud'

LIMIT = 25000
BIG = 50000
SHARE = (1.0, 0.50, 0.15)
TILES = {
    BARK: 3.0, DECK: 2.0, BALETE: 2.0, BAMBOO_MAT: 1.2,
    TIMBER: 2.0, LEAF: 1.0, GRASS: 2.0, MUD: 3.0,
}
if si is not None:
    si.TILE.update(TILES)

SHEET = dict(
    title='TREETOPS',
    under='Two times of day in the rainforest canopy: misty dawn and firefly night.',
    times=dict(
        misty_dawn='Dawn sun low through mist, shafts of light between giant crowns',
        firefly_night='Moonlit canopy with dim fireflies, lanterns and glowing fungi',
    ),
    layout=[
        ('landmark', 0, 0),
        ('straight-a', -16, 32),
        ('crossing-a', -16, -32),
        ('dense-a', 16, 32),
        ('dense-b', 16, -32),
    ],
    views=dict(
        wide=((-44, -52, 30), (0, 4, 3), 30),
        street=((-16, -15, 1.7), (-15, 8, 4.5), 24),
        roof=((-21, -13, 9.6), (6, 4, 4), 26),
    ),
    close_time='misty_dawn',
    close=[
        ('Lauan bark, moss and lichen', (-10.0, -12.0, 2.0), (-5.5, -8.5, 2.2), 32),
        ('Lashed deck planks and braces', (-16.0, -8.0, 1.8), (-16.0, 0.0, 0.1), 30),
        ('Great balete strangler fig roots', (-5.0, -6.0, 3.0), (2.0, 0.0, 3.2), 30),
    ],
)


def treetops_material(name):
    """A Blender material named `name` with Tint vertex color multiply."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name in (METAL, GLOW, DARK, si.CLOTH, si.WATER, sv.SURFACES.get(name, '')):
        return si.material(name)
    if name == LEAF:
        return si.material(LEAF)
    m = sk.pbr(name, relief='bump', weather=0.0)
    m.name = name
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    c = b.inputs['Base Color'].links[0].from_socket
    tint = t.nodes.new('ShaderNodeVertexColor')
    tint.layer_name = 'Tint'
    x = t.nodes.new('ShaderNodeMix')
    x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
    x.inputs[0].default_value = 1.0
    t.links.new(c, x.inputs[6])
    t.links.new(tint.outputs[0], x.inputs[7])
    t.links.new(x.outputs[2], b.inputs['Base Color'])
    return m


class TreetopsModel(sd.DivisoriaModel if bpy is not None else object):
    @staticmethod
    def material(name):
        return treetops_material(name)


def _lod_detail(m):
    """0 = full, 1 = medium, 2 = coarse."""
    return coarse(m)


# ------------------------------------------------------------------ geometry builders
def _trunk(m, i, hooks, clamp_r=None, bounds=None):
    """Giant dipterocarp trunk with buttress roots at the bottom (-26m), bark taper, and slight lean."""
    x, y, z = i['x'], i['y'], i['z']
    r_bot = i['w'] * 0.52
    r_top = max(i.get('top', i['w'] * 0.44) * 0.5, r_bot * 0.68)
    h = i['h']
    y0, y1 = y - h / 2, y + h / 2
    k = _lod_detail(m)
    sides = (12, 8, 6)[k]
    segs = (6, 3, 2)[k]
    seed = rnd(x, z, 11)
    lean_x = (rnd(x, z, 12) - 0.5) * (0.15 if clamp_r else min(0.8, h * 0.025))
    lean_z = (rnd(x, z, 13) - 0.5) * (0.15 if clamp_r else min(0.8, h * 0.025))
    tint = np.array((0.92, 0.88, 0.84)) * (0.85 + 0.25 * seed)

    # Trunk rings with flute/buttress modulation at bottom
    rings = []
    for s_idx in range(segs + 1):
        t = s_idx / segs
        yy = y0 + t * h
        rad_base = r_bot * (1.0 - t) + r_top * t
        flute_amp = 0.26 * max(0.0, 1.0 - t * 2.2) ** 1.4
        ox = lean_x * (t ** 1.3)
        oz = lean_z * (t ** 1.3)
        ring_v = []
        for a_idx in range(sides + 1):
            a = a_idx / sides * 2 * math.pi
            flute = 1.0 + flute_amp * (0.6 * math.cos(5 * a + seed * 6.28) + 0.4 * math.sin(3 * a - seed * 3.14))
            rr = rad_base * flute
            ring_v.append((x + ox + math.sin(a) * rr, yy, z + oz + math.cos(a) * rr))
        rings.append((ring_v, yy))

    v, uv = [], []
    for ring_v, yy in rings:
        for a_idx, pt in enumerate(ring_v):
            v.append(pt)
            uv.append((a_idx / sides * (2 * math.pi * r_bot / 3.0), (yy - y0) / 3.0))
    n = sides + 1
    faces = [(j * n + a, j * n + a + 1, (j + 1) * n + a + 1, (j + 1) * n + a)
             for j in range(segs) for a in range(sides)]
    # Cap top of trunk and add forked crown limbs with leaf clusters
    top_center_idx = len(v)
    cx_top = x + lean_x
    cz_top = z + lean_z
    v.append((cx_top, y1, cz_top))
    uv.append((0.5, 0.5))
    top_ring_start = segs * n
    for a_idx in range(sides):
        faces.append((top_ring_start + a_idx, top_ring_start + a_idx + 1, top_center_idx))
    m.add(BARK, v, faces, tint=tint, uv=uv, smooth=True)

    if k <= 1 and y1 > 10.0 and not clamp_r:
        n_b = 3 if k == 0 else 2
        for b_idx in range(n_b):
            ba = b_idx / n_b * 2 * math.pi + seed * 6.28
            blen = r_top * 3.2
            bx = cx_top + math.sin(ba) * blen
            bz = cz_top + math.cos(ba) * blen
            if bounds:
                bx = max(-bounds[0] + 1.5, min(bounds[0] - 1.5, bx))
                bz = max(-bounds[1] + 1.5, min(bounds[1] - 1.5, bz))
            p_end = (bx, y1 + blen * 0.45, bz)
            stick(m, (cx_top, y1 - 0.8, cz_top), p_end, r_top * 0.52, r_top * 0.14, tint * 0.92,
                  sides=5 if k == 0 else 4, caps=(False, True), seed=seed + b_idx + 3)
            _canopy(m, {'x': p_end[0], 'y': p_end[1], 'z': p_end[2], 'w': r_top * 3.2, 'h': 2.2, 'material': 'leaf'}, hooks, bounds=bounds)

    # Buttress root fins at the base (y0 up to y0 + 7m) on LOD0/1
    if k <= 1 and y0 < -10.0 and r_bot > 0.45 and not clamp_r:
        n_fins = 5 if k == 0 else 3
        for f_idx in range(n_fins):
            ang = f_idx / n_fins * 2 * math.pi + seed * 6.28
            ca, sa = math.sin(ang), math.cos(ang)
            fin_h = min(7.5, h * 0.35)
            fin_out = r_bot * (1.85 + 0.35 * rnd(x, z, f_idx + 20))
            p0 = (x + ca * r_bot * 0.65, y0 + fin_h, z + sa * r_bot * 0.65)
            p1 = (x + ca * fin_out, y0 - 0.3, z + sa * fin_out)
            stick(m, p0, p1, r_bot * 0.28, r_bot * 0.16, tint * 0.9, sides=4, caps=(False, False), seed=seed + f_idx)


def _balete_pillar(m, i):
    """Braided strangler fig root column/archway."""
    x, y, z = i['x'], i['y'], i['z']
    w_, h, d = i['w'], i['h'], i['d']
    k = _lod_detail(m)
    seed = rnd(x, z, y)
    tint = np.array((0.92, 0.88, 0.84)) * (0.85 + 0.25 * seed)
    if i['shape'] == 'cylinder':
        r = w_ * 0.5
        n_strands = (3, 2, 1)[k]
        if n_strands == 1:
            stick(m, (x, y - h / 2, z), (x, y + h / 2, z), r, r * 0.95, tint, sides=5, caps=(False, False), seed=seed)
        else:
            for s in range(n_strands):
                a0 = s / n_strands * 2 * math.pi + seed * 6.28
                a1 = a0 + 0.8
                off = r * 0.38
                p0 = (x + math.sin(a0) * off, y - h / 2, z + math.cos(a0) * off)
                p1 = (x + math.sin(a1) * off, y + h / 2, z + math.cos(a1) * off)
                stick(m, p0, p1, r * 0.58, r * 0.55, tint * (0.9 + 0.15 * (s % 2)), sides=5 if k == 0 else 4, caps=(False, False), seed=seed + s)
    else:
        m.box(BALETE, w_, h, d, (x, y, z), turn_y(i.get('yaw', 0.0)), tint=tint, bevel=0.04 if k == 0 else 0.0)


def _deck(m, i, trunks):
    """Timber deck platform with edge trim, rope lashings, and diagonal braces to nearest trunk."""
    x, y, z = i['x'], i['y'], i['z']
    w_ = min(abs(i['w']), 4.0) if i['w'] < 0 else i['w']
    d = min(abs(i['d']), 3.8) if i['d'] < 0 else i['d']
    if (i['w'] < 0 or i['d'] < 0) and (abs(x) > 30.0 or abs(z) > 15.0):
        return
    h = abs(i['h'])
    yaw = i.get('yaw', 0.0)
    k = _lod_detail(m)
    R = turn_y(yaw)
    seed = rnd(x, z, y)
    tint = np.array((0.94, 0.90, 0.85)) * (0.88 + 0.18 * seed)

    # Main deck slab
    m.box(DECK, w_, h, d, (x, y, z), R, tint=tint, bevel=0.015 if k == 0 else 0.0)

    # Paler edge marker planks only on narrow bridges/walkways (<= 4.6 m) so joined deck slabs stay flush
    if k <= 1 and 1.2 <= min(w_, d) <= 4.6 and h >= 0.12:
        rim_tint = np.array((1.12, 1.06, 0.94))
        for s in (-1, 1):
            if w_ >= d:
                m.box(DECK, w_ + 0.04, 0.04, 0.16, np.array((x, y, z)) + R @ np.array((0, h / 2 + 0.02, s * (d / 2 - 0.08))), R, tint=rim_tint)
            else:
                m.box(DECK, 0.16, 0.04, d + 0.04, np.array((x, y, z)) + R @ np.array((s * (w_ / 2 - 0.08), h / 2 + 0.02, 0)), R, tint=rim_tint)

    # Diagonal support braces down to nearest giant trunk on LOD0 so nothing floats
    if k == 0 and y >= -0.5 and max(w_, d) >= 3.5 and trunks:
        valid = [tr for tr in trunks if (tr['y'] - tr['h'] / 2) <= y - 2.0 and (tr['y'] + tr['h'] / 2) >= y]
        if valid:
            best = min(valid, key=lambda tr: (tr['x'] - x) ** 2 + (tr['z'] - z) ** 2)
            dist = math.hypot(best['x'] - x, best['z'] - z)
            if 1.0 < dist < 8.5:
                p_deck = (x, y - h / 2, z)
                p_trunk = (best['x'], y - min(3.8, dist * 0.60), best['z'])
                stick(m, p_deck, p_trunk, 0.12, 0.15, (0.85, 0.78, 0.70), sides=5, caps=(False, False), seed=seed)


def _canopy(m, i, hooks, trunks=(), bounds=None):
    """Tree crown with real twigs and crossed leaf-card clusters, keeping 1 m clear around hooks."""
    x, y, z = i['x'], i['y'], i['z']
    r = max(2.0, abs(i['w']) * 0.5)
    if bounds:
        r = min(r, max(1.0, bounds[0] - abs(x) - 0.3), max(1.0, bounds[1] - abs(z) - 0.3))
    h = abs(i['h'])
    mat = i['material']
    k = _lod_detail(m)
    seed = rnd(x, y, z)
    hue = {
        'leaf': np.array((0.88, 0.96, 0.80)),
        'leaf_dark': np.array((0.68, 0.82, 0.64)),
        'leaf_light': np.array((1.05, 1.08, 0.82)),
    }.get(mat, np.array((0.90, 0.95, 0.82)))

    # Skip leaves too close (< 1.1 m) to any hook point
    for hk in hooks:
        if math.hypot(hk['x'] - x, hk['z'] - z) < 1.1 and abs(hk['y'] - y) < 1.4:
            return

    # Supporting branch/limb back to nearest giant trunk so leaf clusters never float
    n_cards = (6, 3, 2)[k]
    if k == 0 and r > 1.0 and trunks:
        valid = [tr for tr in trunks if (tr['y'] - tr['h'] / 2) <= y - 0.5 and (tr['y'] + tr['h'] / 2) >= y - 3.0]
        if valid:
            best = min(valid, key=lambda tr: (tr['x'] - x) ** 2 + (tr['z'] - z) ** 2)
            dist = math.hypot(best['x'] - x, best['z'] - z)
            if 0.8 < dist < 10.5:
                stick(m, (best['x'], y - min(1.8, dist * 0.25), best['z']), (x, y, z),
                      0.14, 0.05, (0.75, 0.68, 0.58), sides=4, caps=(False, False), seed=seed)

    # Crossed/angled leaf card quads
    for c_idx in range(n_cards):
        ang = c_idx / n_cards * math.pi + seed * 3.14
        pitch = ((c_idx % 3) - 1) * 0.35 + (rnd(seed, c_idx, 1) - 0.5) * 0.25
        cw = r * (1.25 + 0.35 * rnd(seed, c_idx, 2))
        ch = h * (0.85 + 0.25 * rnd(seed, c_idx, 3))
        ox = (rnd(seed, c_idx, 4) - 0.5) * r * 0.45
        oy = (rnd(seed, c_idx, 5) - 0.5) * h * 0.25
        oz = (rnd(seed, c_idx, 6) - 0.5) * r * 0.45
        # Keep individual card clear of hooks
        px, py, pz = x + ox, y + oy, z + oz
        if bounds:
            cw = min(cw, max(0.6, bounds[0] - abs(px) - 0.2), max(0.6, bounds[1] - abs(pz) - 0.2))
        if any(math.hypot(hk['x'] - px, hk['z'] - pz) < 1.0 and abs(hk['y'] - py) < 1.1 for hk in hooks):
            continue
        R = turn_y(ang) @ np.array([
            [1, 0, 0],
            [0, math.cos(pitch), -math.sin(pitch)],
            [0, math.sin(pitch), math.cos(pitch)],
        ])
        pts = [(-cw, -ch * 0.5, 0), (cw, -ch * 0.5, 0), (cw, ch * 0.5, 0), (-cw, ch * 0.5, 0)]
        m.add(LEAF, pts, [(0, 1, 2, 3)], (px, py, pz), R, tint=hue * (0.85 + 0.25 * rnd(c_idx, seed)),
              uv=[(0, 0), (1, 0), (1, 1), (0, 1)], smooth=False)


def _thatch_roof(m, i):
    """Pitched thatch/bamboo roof prism with ridge beam and eave rafters."""
    x, y, z = i['x'], i['y'], i['z']
    w_ = min(abs(i['w']), 6.0) if i['w'] < 0 else i['w']
    d = min(abs(i['d']), 6.0) if i['d'] < 0 else i['d']
    h = abs(i['h'])
    R = turn_y(i.get('yaw', 0.0))
    k = _lod_detail(m)
    seed = rnd(x, z, y)
    tint = np.array((0.82, 0.72, 0.54)) * (0.88 + 0.20 * seed)
    hw, hh, hd = w_ / 2, h / 2, d / 2
    pts = [(-hw, -hh, -hd), (-hw, -hh, hd), (-hw, hh, 0), (hw, -hh, -hd), (hw, -hh, hd), (hw, hh, 0)]
    faces = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (0, 2, 5, 3)]
    m.add(BAMBOO_MAT, pts, faces, (x, y, z), R, tint=tint, smooth=False)
    if k == 0:
        # Ridge pole
        m.box(TIMBER, w_ + 0.28, 0.10, 0.10, np.array((x, y, z)) + R @ np.array((0, hh, 0)), R, tint=(0.78, 0.72, 0.65))


def _item(m, i, trunks, hooks, clamp_r=None, bounds=None):
    shape, mat = i['shape'], i['material']
    x, y, z = i['x'], i['y'], i['z']
    w_, h, d = i['w'], i['h'], i['d']
    R = turn_y(i.get('yaw', 0.0))
    k = _lod_detail(m)
    seed = rnd(x, z, y)

    if mat == 'mist':
        # Forest floor 26 m below; simple single quad so it doesn't waste triangles
        m.add(MUD, [(-w_ / 2, 0, -d / 2), (w_ / 2, 0, -d / 2), (w_ / 2, 0, d / 2), (-w_ / 2, 0, d / 2)],
              [(0, 1, 2, 3)], (x, y + h / 2, z), R, tint=(0.45, 0.48, 0.42),
              uv=[(0, 0), (w_ / 3, 0), (w_ / 3, d / 3), (0, d / 3)], smooth=False)
    elif mat == 'bark_giant' and shape == 'cylinder':
        _trunk(m, i, hooks, clamp_r=clamp_r, bounds=bounds)
    elif mat == 'bark_giant' and shape == 'box':
        # Giant fallen trunk as a road or log beam
        m.box(BARK, abs(w_), abs(h), abs(d), (x, y, z), R, tint=(0.90, 0.86, 0.82), bevel=0.06 if k == 0 else 0.0)
    elif mat == 'balete_root':
        _balete_pillar(m, i)
    elif mat == 'deck_plank':
        _deck(m, i, trunks)
    elif mat == 'woven_bamboo':
        m.box(BAMBOO_MAT, abs(w_), abs(h), abs(d), (x, y, z), R, tint=(0.95, 0.90, 0.80) * np.array((0.9 + 0.15 * seed, 0.9, 0.9)), bevel=0.01 if k == 0 else 0.0)
    elif mat == 'thatch' or shape == 'prism':
        _thatch_roof(m, i)
    elif mat == 'moss':
        m.box(GRASS, abs(w_), abs(h), abs(d), (x, y, z), R, tint=(0.78, 0.90, 0.58), bevel=0.02 if k == 0 else 0.0)
    elif mat in ('leaf', 'leaf_dark', 'leaf_light') or shape == 'leaves':
        _canopy(m, i, hooks, trunks, bounds=bounds)
    elif mat == 'timber':
        if shape == 'cylinder':
            stick(m, (x, y - h / 2, z), (x, y + h / 2, z), abs(w_) * 0.5, abs(i.get('top', w_)) * 0.5, (0.85, 0.78, 0.70), sides=6 if k == 0 else 4, caps=(False, False), seed=seed)
        else:
            m.box(TIMBER, abs(w_), abs(h), abs(d), (x, y, z), R, tint=(0.86, 0.80, 0.72), bevel=0.015 if k == 0 else 0.0)


def _rope_railings(m, data):
    """Adds subtle lashed rope lines along open deck drop edges on LOD0."""
    if _lod_detail(m) > 0:
        return
    for item in data['items']:
        if item['material'] == 'deck_plank' and min(item['w'], item['d']) >= 3.0 and abs(item['y']) < 0.3:
            # Corner posts on raised lookout nests
            pass


# ------------------------------------------------------------------ props & vehicles
def _p_log_barrier(m):
    """2.4 x 1.1 x 0.8 m lashed log barrier for cover."""
    for row, yy, z_off in ((0, 0.22, -0.14), (1, 0.56, 0.02), (2, 0.88, 0.14)):
        stick(m, (-1.18, yy, z_off), (1.18, yy, z_off), 0.18, 0.17, (0.88 - row * 0.05, 0.82, 0.76), sides=8, seed=row)
    for sx in (-0.85, 0.85):
        stick(m, (sx, 0.0, -0.32), (sx, 1.08, 0.22), 0.06, 0.05, (0.75, 0.68, 0.58), sides=6, seed=sx)
        stick(m, (sx, 0.0, 0.32), (sx, 1.05, -0.18), 0.06, 0.05, (0.75, 0.68, 0.58), sides=6, seed=sx + 1)


def _p_crate_stack(m):
    """1.4 x 1.5 x 1.2 m stacked wooden supply crates."""
    m.box(DECK, 1.36, 0.78, 1.16, (0, 0.39, 0), tint=(0.90, 0.84, 0.76), bevel=0.02)
    m.box(TIMBER, 1.40, 0.08, 1.20, (0, 0.76, 0), tint=(0.82, 0.75, 0.65))
    m.box(DECK, 0.92, 0.70, 0.86, (-0.12, 1.14, 0.05), turn_y(0.18), tint=(0.96, 0.90, 0.80), bevel=0.02)


def _p_rope_coil_stack(m):
    """1.6 x 1.1 x 1.4 m stacked hemp rope coils on a timber pallet."""
    m.box(DECK, 1.56, 0.14, 1.36, (0, 0.07, 0), tint=(0.88, 0.82, 0.72), bevel=0.015)
    for idx, (cx, cy, cz, r, h) in enumerate(((-0.32, 0.42, -0.15, 0.42, 0.56), (0.34, 0.36, 0.18, 0.38, 0.44), (-0.05, 0.86, 0.04, 0.34, 0.42))):
        m.lathe(BAMBOO_MAT, [(r * 0.65, -h / 2), (r, -h / 2 + 0.04), (r, h / 2 - 0.04), (r * 0.65, h / 2)], 12, (cx, cy, cz), tint=(1.0, 0.94, 0.82))


def _p_root_knot(m):
    """2.0 x 1.3 x 1.4 m tangled balete root mound."""
    for idx, (dx, dz, rad, h) in enumerate(((-0.45, -0.2, 0.42, 1.25), (0.1, 0.15, 0.48, 1.30), (0.55, -0.15, 0.38, 1.10), (-0.15, 0.35, 0.36, 0.95))):
        stick(m, (dx - 0.25, 0.0, dz - 0.18), (dx + 0.2, h, dz + 0.15), rad, rad * 0.72, (0.90, 0.86, 0.82), sides=7, seed=idx)


def _p_orchid_basket(m):
    """0.8 x 1.0 x 0.8 m woven bamboo orchid basket."""
    m.lathe(BAMBOO_MAT, [(0.24, 0.0), (0.38, 0.45), (0.35, 0.48), (0.22, 0.05)], 10, (0, 0, 0), tint=(0.95, 0.90, 0.78))
    for k in range(5):
        a = k / 5 * 2 * math.pi
        m.add(LEAF, [(-0.18, 0, 0), (0.18, 0, 0), (0.15, 0.55, 0.12), (-0.15, 0.55, 0.12)],
              [(0, 1, 2, 3)], (math.sin(a) * 0.12, 0.45, math.cos(a) * 0.12), turn_y(a), tint=(0.95, 1.05, 0.82),
              uv=[(0, 0), (1, 0), (1, 1), (0, 1)], smooth=False)


def _p_clay_jar(m):
    """0.7 x 0.9 x 0.7 m terracotta water jar."""
    m.lathe(BARK, [(0.18, 0.0), (0.34, 0.38), (0.32, 0.65), (0.21, 0.78), (0.25, 0.88), (0.19, 0.90)], 12, (0, 0, 0), tint=(1.15, 0.78, 0.58))


def _p_bamboo_screen(m):
    """1.8 x 1.8 x 0.15 m framed woven bamboo screen."""
    m.box(BAMBOO_MAT, 1.68, 1.68, 0.06, (0, 0.90, 0), tint=(0.98, 0.92, 0.82))
    for sx in (-0.86, 0.86):
        stick(m, (sx, 0.0, 0.0), (sx, 1.80, 0.0), 0.055, 0.05, (0.82, 0.74, 0.60), sides=6, seed=sx)
    for sy in (0.12, 1.74):
        stick(m, (-0.90, sy, 0.0), (0.90, sy, 0.0), 0.05, 0.05, (0.82, 0.74, 0.60), sides=6, seed=sy)


def _p_lantern_post(m):
    """0.4 x 2.2 x 0.4 m timber post with hanging oil lantern."""
    stick(m, (0, 0, 0), (0, 2.15, 0), 0.06, 0.05, (0.82, 0.74, 0.62), sides=6, seed=1)
    stick(m, (0, 1.98, 0), (0, 1.98, 0.28), 0.035, 0.03, (0.82, 0.74, 0.62), sides=5, seed=2)
    m.box(METAL, 0.18, 0.04, 0.18, (0, 1.86, 0.24), tint=si.IRON)
    m.box(GLOW, 0.14, 0.20, 0.14, (0, 1.74, 0.24), tint=(1.0, 0.72, 0.28))
    m.box(METAL, 0.18, 0.04, 0.18, (0, 1.62, 0.24), tint=si.IRON)


def _p_fern_clump(m):
    """1.2 x 0.9 x 1.2 m forest fern clump."""
    for k in range(6):
        a = k / 6 * 2 * math.pi
        m.add(LEAF, [(-0.26, 0, 0), (0.26, 0, 0), (0.22, 0.85, 0.35), (-0.22, 0.85, 0.35)],
              [(0, 1, 2, 3)], (math.sin(a) * 0.14, 0.05, math.cos(a) * 0.14), turn_y(a), tint=(0.82, 0.98, 0.70),
              uv=[(0, 0), (1, 0), (1, 1), (0, 1)], smooth=False)


def _p_hanging_vine(m):
    """2.0 x 3.0 x 0.4 m hanging rainforest vines."""
    for k, x_off in enumerate((-0.75, -0.25, 0.25, 0.75)):
        stick(m, (x_off, 0.0, 0.0), (x_off + 0.08 * ((k % 2) * 2 - 1), 2.95, 0.05), 0.03, 0.025, (0.65, 0.72, 0.48), sides=5, seed=k)
        for yy in (0.6, 1.4, 2.2):
            m.add(LEAF, [(-0.24, -0.35, 0), (0.24, -0.35, 0), (0.24, 0.35, 0), (-0.24, 0.35, 0)],
                  [(0, 1, 2, 3)], (x_off, yy, 0.04), turn_y(k * 0.7), tint=(0.80, 0.94, 0.68),
                  uv=[(0, 0), (1, 0), (1, 1), (0, 1)], smooth=False)


def _p_hanging_moss(m):
    """1.6 x 1.4 x 0.3 m hanging moss curtain."""
    for k, x_off in enumerate((-0.55, -0.18, 0.18, 0.55)):
        m.add(LEAF, [(-0.24, 0.0, 0), (0.24, 0.0, 0), (0.20, 1.38, 0), (-0.20, 1.38, 0)],
              [(0, 1, 2, 3)], (x_off, 0.0, (k % 2) * 0.06), turn_y(0.15 * (k - 1.5)), tint=(0.72, 0.88, 0.55),
              uv=[(0, 0), (1, 0), (1, 1), (0, 1)], smooth=False)


def _v_fuel_drums(m):
    """1.6 x 1.0 x 1.6 m strapped steel fuel drums on timber skid."""
    m.box(DECK, 1.56, 0.12, 1.56, (0, 0.06, 0), tint=(0.86, 0.80, 0.72), bevel=0.015)
    for cx, cz, col in ((-0.36, -0.28, (0.58, 0.14, 0.10)), (0.36, -0.28, (0.58, 0.14, 0.10)), (0.0, 0.36, (0.18, 0.34, 0.22))):
        m.lathe(METAL, [(0.30, 0.12), (0.31, 0.42), (0.30, 0.55), (0.31, 0.68), (0.30, 0.98)], 12, (cx, 0.0, cz), tint=col)


def _v_winch_engine(m):
    """1.8 x 1.6 x 2.2 m diesel winch engine on timber skids."""
    m.box(DECK, 1.76, 0.16, 2.16, (0, 0.08, 0), tint=(0.85, 0.78, 0.68), bevel=0.02)
    m.box(METAL, 1.35, 0.92, 1.55, (0, 0.62, -0.15), tint=(0.24, 0.28, 0.24), bevel=0.03)
    m.lathe(BAMBOO_MAT, [(0.38, -0.45), (0.38, 0.45)], 12, (0, 0.72, 0.78), turn_y(math.pi / 2), tint=(0.90, 0.82, 0.68))
    stick(m, (-0.45, 1.05, -0.55), (-0.45, 1.58, -0.55), 0.07, 0.06, si.IRON, sides=8, seed=1)


PROPS = {
    'log_barrier': ('Log barrier', _p_log_barrier),
    'crate_stack': ('Crate stack', _p_crate_stack),
    'rope_coil_stack': ('Rope coil stack', _p_rope_coil_stack),
    'root_knot': ('Root knot', _p_root_knot),
    'orchid_basket': ('Orchid basket', _p_orchid_basket),
    'clay_jar': ('Clay jar', _p_clay_jar),
    'bamboo_screen': ('Bamboo screen', _p_bamboo_screen),
    'lantern_post': ('Lantern post', _p_lantern_post),
    'fern_clump': ('Fern clump', _p_fern_clump),
    'hanging_vine': ('Hanging vine', _p_hanging_vine),
    'hanging_moss': ('Hanging moss', _p_hanging_moss),
    'fuel_drums': ('Fuel drums', _v_fuel_drums),
    'winch_engine': ('Winch engine', _v_winch_engine),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    m = TreetopsModel()
    m.push(location[0], location[2], -location[1], turn)
    PROPS[name][1](m)
    m.pop()
    r = m.objects(name)
    r['triangles'] = m.triangles()
    return r


def lights(data):
    """Warm oil lanterns and dim firefly clusters for firefly_night."""
    warm = [1.0, 0.72, 0.34]
    firefly = [0.68, 0.95, 0.38]
    n = data.get('name', '')
    spots = {
        'landmark': [(-16.0, 2.5, -8.0), (-16.0, 2.5, 8.0), (2.0, 5.8, -2.0), (2.0, 10.8, 2.0), (16.0, 2.5, 0.0)],
        'straight-a': [(-4.0, 2.5, -8.0), (4.0, 2.5, 8.0)],
        'crossing-a': [(-6.0, 2.5, -6.0), (6.0, 2.5, 6.0)],
        'dense-a': [(0.0, 2.5, -6.0), (0.0, 2.5, 6.0)],
        'dense-b': [(-5.0, 2.5, 0.0), (5.0, 2.5, 0.0)],
    }
    out = [dict(x=x, y=y, z=z, color=warm, power=28, reach=12) for x, y, z in spots.get(n, [])]
    if n == 'landmark':
        for fx, fy, fz in ((-8.0, 3.5, 4.0), (6.0, 7.2, -3.0), (10.0, 4.0, 5.0)):
            out.append(dict(x=fx, y=fy, z=fz, color=firefly, power=6, reach=6))
    return out


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False, lod=0):
    """Builds one treetops block (or stage) in Blender."""
    name = name or data.get('name', 'Block')
    m = TreetopsModel()
    m.level = lod
    edge = data.get('role') == 'edge'
    items = data['items']
    trunks = [i for i in items if i['material'] == 'bark_giant' and i['shape'] == 'cylinder']
    hooks = data.get('hooks', [])
    sz = data.get('size') or data.get('size_m')
    bounds = (sz[0] / 2 + 0.4, sz[1] / 2 + 0.4) if sz else None
    for i in items:
        if i['material'] == 'mist' and (not floor or lod > 0):
            continue
        _item(m, i, trunks, hooks, clamp_r=edge, bounds=bounds)
    _rope_railings(m, data)
    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = TreetopsModel()
        q.level = lod
        for p in data.get('props', []):
            if p['id'] in PROPS:
                q.push(p['x'], p['y'], p['z'], p['yaw'])
                PROPS[p['id']][1](q)
                q.pop()
        if q.parts:
            q.objects(f'{name} props', root)
    return root


def _pt(p):
    return (p[0], -p[2], p[1]) if isinstance(p, (list, tuple)) else ss.point(p)


def _add_empties_and_cols(root, data):
    """Adds COL_<surface>_<n> collision boxes and HOOK_/SPAWN_/COVER_/LIGHT_/VEHICLE_ empties in Blender space."""
    # Solids -> COL_<surface>_<n>
    for idx, s in enumerate(data.get('solids', [])):
        surf = s.get('surface', 'wood')
        if surf not in ('concrete', 'asphalt', 'metal', 'wood', 'glass'):
            surf = 'wood'
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=_pt(s))
        c = bpy.context.active_object
        c.name = f'COL_{surf}_{idx}'
        c.scale = (s['hx'] * 2, s['hz'] * 2, s['hy'] * 2)
        c.rotation_euler = (s.get('rx', 0.0), s.get('rz', 0.0), s.get('yaw', 0.0))
        c.parent = root
        c.display_type = 'WIRE'
    # Empties
    for prefix, key in (('HOOK_', 'hooks'), ('SPAWN_', 'spawns'), ('COVER_', 'covers'), ('LIGHT_', 'lights'), ('PERCH_', 'perches')):
        pts = []
        for entry in data.get(key, []):
            if isinstance(entry, list):
                pts.extend(entry)
            elif isinstance(entry, dict):
                pts.append(entry)
        for idx, pt in enumerate(pts):
            e = bpy.data.objects.new(f'{prefix}{idx}', None)
            e.empty_display_size = 0.4
            e.location = _pt(pt)
            e.parent = root
            bpy.context.scene.collection.objects.link(e)
    for idx, v in enumerate(data.get('vehicles', [])):
        e = bpy.data.objects.new(f'VEHICLE_{v["kind"]}_{idx}', None)
        e.empty_display_size = 0.5
        e.location = _pt(v)
        e.rotation_euler = (0.0, 0.0, v.get('yaw', 0.0))
        e.parent = root
        bpy.context.scene.collection.objects.link(e)


def _export_glb(root, filepath):
    """Exports `root` and its children to GLB without embedded images."""
    bpy.ops.object.select_all(action='DESELECT')
    objs = [root] + list(root.children_recursive)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        use_selection=True,
        export_format='GLB',
        export_yup=True,
        export_apply=True,
        export_extras=True,
        export_materials='EXPORT',
        export_image_format='NONE',
        export_vertex_color='ACTIVE',
        export_animations=False,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
        export_draco_color_quantization=10,
    )


def export_all():
    """Exports all 17 blocks (_lod0/1/2) and 13 props/vehicles to stages/treetops/glb/."""
    plan = ss.load('stages/treetops/blockout/modules.json')
    glb_dir = os.path.join(KIT, 'stages', 'treetops', 'glb')
    os.makedirs(glb_dir, exist_ok=True)
    for m in plan['modules']:
        n = m['name']
        edge = m['role'] == 'edge'
        for lod in (0, 1, 2):
            sd._clear_scene()
            r = block(m, n, props=False, floor=not edge and lod == 0, lod=lod)
            if lod == 0:
                _add_empties_and_cols(r, m)
            _export_glb(r, os.path.join(glb_dir, f'{n}_lod{lod}.glb'))
            print(f'Exported {n}_lod{lod}.glb ({r["triangles"]} tris)', flush=True)
    for pname in PROPS:
        sd._clear_scene()
        r = prop(pname)
        _export_glb(r, os.path.join(glb_dir, f'prop_{pname}.glb'))
        print(f'Exported prop_{pname}.glb', flush=True)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    if len(args) >= 3 and args[0] == '--block':
        plan = ss.load('stages/treetops/blockout/modules.json')
        m = ss.module(plan, args[1])
        sd._clear_scene()
        block(m, args[1], props=True, floor=True, lod=0)
        ss.person((0, -6, 0))
        import stage_sheets as sh
        sh.studio()
        sh.shot(args[2], (0.0, -14.0, 2.2), (0.0, 2.0, 1.8), 26, 1280, 720)
    elif len(args) >= 1 and args[0] == '--export':
        export_all()
