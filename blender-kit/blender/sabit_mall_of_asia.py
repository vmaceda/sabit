"""SABIT: Mall of Asia — open-air seaside mall, elevated walkways, and the great globe on Manila Bay.

    blender -b --python blender/sabit_mall_of_asia.py -- --export
"""
import math
import os
import shutil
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
    TIMBER, LEAF, METAL, GLOW, DARK, WATER = si.TIMBER, si.LEAF, si.METAL, si.GLOW, si.DARK, si.WATER
else:
    I3 = np.eye(3)
    TIMBER, LEAF, METAL, GLOW, DARK, WATER = 'dark_timber', 'leaf_cards', 'metal', 'glow', 'dark', 'water'
    si = None

KIT = os.path.dirname(_HERE)
PAVER = 'bay_paver'
GLASS = 'shop_glass'
GLOBE = 'globe_steel'
STUCCO = 'stucco_cream'

TILES = {PAVER: 3.0, GLASS: 4.0, GLOBE: 2.0, STUCCO: 3.0, TIMBER: 2.0, LEAF: 1.0}
if si is not None:
    si.TILE.update(TILES)

SHEET = dict(
    title='MALL OF ASIA',
    under='Open-air seaside mall on Manila Bay: sunset and neon night after rain.',
    times=dict(
        bay_sunset='Low orange sun over Manila Bay, warm light on cream stucco and shop glass',
        neon_night='Wet pavers reflecting neon signs and the lit globe after rain',
    ),
    layout=[
        ('landmark', 0, 0),
        ('straight-a', -16, 32),
        ('crossing-a', -16, -32),
        ('dense-a', 16, 32),
        ('plaza', 16, -32),
    ],
    views=dict(
        wide=((-44, -52, 30), (0, 4, 3), 30),
        street=((-16, -15, 1.7), (-15, 8, 4.5), 24),
        roof=((-21, -13, 9.6), (6, 4, 4), 26),
    ),
    close_time='bay_sunset',
    close=[
        ('Bay pavers in three sand tones', (-16.0, -10.0, 1.6), (-16.0, 0.0, 0.0), 32),
        ('Shop front glass and cream stucco', (-8.0, -6.0, 2.2), (6.0, 4.0, 2.8), 30),
        ('The great steel-lattice globe', (-14.0, -10.0, 3.0), (2.0, 0.0, 6.0), 30),
    ],
)


def moa_material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name in (METAL, GLOW, DARK, si.CLOTH, WATER, sv.SURFACES.get(name, '')) or name == LEAF:
        return si.material(name)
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


class MoaModel(sd.DivisoriaModel if bpy is not None else object):
    @staticmethod
    def material(name):
        return moa_material(name)


def _globe(m, i):
    """The great steel-lattice globe on its roundabout."""
    x, y, z = i['x'], i['y'], i['z']
    r = abs(i['w'])
    h = abs(i['h'])
    k = coarse(m)
    segs = (16, 10, 6)[k]
    rows = (10, 6, 4)[k]
    v, f, uv = [], [], []
    for j in range(rows + 1):
        e = (j / rows - 0.5) * math.pi
        for a_i in range(segs + 1):
            a = a_i / segs * 2 * math.pi
            v.append((x + math.sin(a) * math.cos(e) * r, y + math.sin(e) * h, z + math.cos(a) * math.cos(e) * r))
            uv.append((a_i / segs * 6.0, j / rows * 3.0))
    n = segs + 1
    for j in range(rows):
        for a_i in range(segs):
            f.append((j * n + a_i, j * n + a_i + 1, (j + 1) * n + a_i + 1, (j + 1) * n + a_i))
    m.add(GLOBE, v, f, tint=(0.95, 0.98, 1.02), uv=uv, smooth=True)
    if k == 0:
        # Equatorial LED ring
        m.lathe(GLOW, [(r * 1.03, -0.18), (r * 1.03, 0.18)], 18, (x, y, z), tint=(0.35, 0.72, 1.0), caps=(False, False))


def _item(m, i, bounds=None):
    shape, mat = i['shape'], i['material']
    x, y, z = i['x'], i['y'], i['z']
    w_, h, d = abs(i['w']), abs(i['h']), abs(i['d'])
    R = turn_y(i.get('yaw', 0.0))
    k = coarse(m)
    seed = rnd(x, z, y)

    if mat == 'globe' or shape == 'leaves':
        _globe(m, i)
    elif mat == 'bay_paver':
        m.box(PAVER, w_, h, d, (x, y, z), R, tint=(0.96, 0.95, 0.93), bevel=0.01 if k == 0 else 0.0)
    elif mat in ('mall_wall', 'gallery', 'canopy', 'planter'):
        tint = {
            'mall_wall': np.array((0.96, 0.94, 0.90)),
            'gallery': np.array((0.86, 0.82, 0.75)),
            'canopy': np.array((0.98, 0.97, 0.94)),
            'planter': np.array((0.68, 0.64, 0.58)),
        }[mat]
        if shape == 'cylinder':
            m.lathe(STUCCO, [(w_ * 0.5, -h / 2), (max(0.05, abs(i.get('top', w_)) * 0.5), h / 2)], 12 if k == 0 else 6, (x, y, z), R, tint=tint)
        elif shape == 'dome':
            m.lathe(STUCCO, [(w_ * 0.5, 0.0), (w_ * 0.35, h * 0.6), (0.02, h)], 12 if k == 0 else 6, (x, y, z), R, tint=tint)
        else:
            m.box(STUCCO, w_, h, d, (x, y, z), R, tint=tint, bevel=0.015 if k == 0 else 0.0)
    elif mat in ('shop_glass', 'rail_glass'):
        tint = (0.92, 0.98, 1.0) if mat == 'shop_glass' else (0.78, 0.92, 0.96)
        m.box(GLASS, w_, h, d, (x, y, z), R, tint=tint)
    elif mat == 'steel':
        if shape == 'cylinder':
            stick(m, (x, y - h / 2, z), (x, y + h / 2, z), w_ * 0.5, abs(i.get('top', w_)) * 0.5, (0.72, 0.76, 0.80), sides=8 if k == 0 else 5, seed=seed)
        else:
            m.box(METAL, w_, h, d, (x, y, z), R, tint=(0.68, 0.72, 0.76), bevel=0.01 if k == 0 else 0.0)
    elif mat == 'sign':
        m.box(STUCCO, w_, h, d, (x, y, z), R, tint=(0.95, 0.52, 0.22))
    elif mat == 'bay_water':
        m.box(WATER, w_, h, d, (x, y, z), R, tint=(0.18, 0.44, 0.52))
    elif mat == 'bark':
        stick(m, (x, y - h / 2, z), (x, y + h / 2, z), w_ * 0.5, abs(i.get('top', w_)) * 0.42, (0.78, 0.70, 0.60), sides=7 if k == 0 else 5, seed=seed)
    elif mat == 'leaf':
        # Palm frond cluster
        n_f = (6, 4, 2)[k]
        for f_i in range(n_f):
            a = f_i / n_f * 2 * math.pi + seed * 3.14
            cw = w_ * 0.5
            ch = max(0.8, h)
            if bounds:
                cw = min(cw, max(0.4, bounds[0] - abs(x) - 0.2), max(0.4, bounds[1] - abs(z) - 0.2))
            m.add(LEAF, [(-cw, -ch * 0.3, 0), (cw, -ch * 0.3, 0), (cw, ch * 0.7, 0), (-cw, ch * 0.7, 0)],
                  [(0, 1, 2, 3)], (x, y, z), turn_y(a), tint=(0.75, 0.94, 0.62), uv=[(0, 0), (1, 0), (1, 1), (0, 1)], smooth=False)


# ------------------------------------------------------------------ props & vehicles
def _p_seawall_block(m):
    m.box(STUCCO, 2.36, 1.06, 0.76, (0, 0.53, 0), tint=(0.82, 0.78, 0.72), bevel=0.03)
    m.box(STUCCO, 2.40, 0.14, 0.82, (0, 1.03, 0), tint=(0.90, 0.86, 0.78), bevel=0.02)


def _p_planter_box(m):
    m.box(STUCCO, 2.16, 0.68, 0.96, (0, 0.34, 0), tint=(0.72, 0.68, 0.62), bevel=0.02)
    for px in (-0.65, 0.0, 0.65):
        for k in range(3):
            a = k / 3 * math.pi + px
            m.add(LEAF, [(-0.28, 0, 0), (0.28, 0, 0), (0.24, 0.55, 0), (-0.24, 0.55, 0)],
                  [(0, 1, 2, 3)], (px, 0.62, 0), turn_y(a), tint=(0.78, 0.95, 0.65), uv=[(0, 0), (1, 0), (1, 1), (0, 1)], smooth=False)


def _p_food_stall(m):
    m.box(STUCCO, 2.16, 0.96, 1.36, (0, 0.48, 0), tint=(0.92, 0.88, 0.80), bevel=0.02)
    m.box(METAL, 2.20, 0.08, 1.40, (0, 0.98, 0), tint=(0.70, 0.74, 0.78))
    m.box(STUCCO, 2.0, 0.32, 0.12, (0, 1.16, -0.58), tint=(0.95, 0.52, 0.22))


def _p_stone_bench(m):
    for sx in (-0.82, 0.82):
        m.box(STUCCO, 0.28, 0.42, 0.72, (sx, 0.21, 0), tint=(0.75, 0.71, 0.65), bevel=0.02)
    m.box(STUCCO, 2.36, 0.14, 0.78, (0, 0.48, 0), tint=(0.86, 0.82, 0.74), bevel=0.02)
    m.box(STUCCO, 2.36, 0.44, 0.12, (0, 0.76, -0.32), tint=(0.84, 0.80, 0.72), bevel=0.02)


def _p_cafe_set(m):
    m.lathe(METAL, [(0.28, 0.0), (0.04, 0.06), (0.04, 0.72), (0.48, 0.74), (0.48, 0.77)], 12, (0, 0, 0), tint=(0.55, 0.58, 0.62))
    for sx in (-0.54, 0.54):
        m.box(STUCCO, 0.38, 0.44, 0.38, (sx, 0.22, 0), tint=(0.88, 0.84, 0.76), bevel=0.02)
        m.box(METAL, 0.38, 0.44, 0.05, (sx, 0.66, -0.16 if sx < 0 else 0.16), tint=(0.65, 0.68, 0.72))


def _p_parasol(m):
    stick(m, (0, 0, 0), (0, 2.35, 0), 0.035, 0.03, (0.65, 0.68, 0.72), sides=8, seed=1)
    m.lathe(STUCCO, [(1.08, 1.92), (0.55, 2.24), (0.02, 2.40)], 8, (0, 0, 0), tint=(0.98, 0.96, 0.92), caps=(False, False))


def _p_balloon_cart(m):
    m.box(STUCCO, 0.96, 0.88, 0.76, (0, 0.44, 0), tint=(0.92, 0.62, 0.28), bevel=0.02)
    stick(m, (0.35, 0.88, 0), (0.35, 1.55, 0), 0.02, 0.02, (0.7, 0.7, 0.72), sides=6, seed=2)
    for dx, dy, dz, col in ((0.2, 1.68, 0.1, (0.95, 0.25, 0.22)), (0.48, 1.62, -0.08, (0.25, 0.62, 0.95)), (0.34, 1.78, 0.0, (0.95, 0.82, 0.22))):
        m.lathe(STUCCO, [(0.02, -0.14), (0.14, 0.0), (0.02, 0.14)], 8, (dx, dy, dz), tint=col)


def _p_ice_box(m):
    m.box(STUCCO, 1.06, 0.86, 0.66, (0, 0.43, 0), tint=(0.24, 0.54, 0.78), bevel=0.025)
    m.box(STUCCO, 1.10, 0.14, 0.70, (0, 0.92, 0), tint=(0.94, 0.94, 0.92), bevel=0.02)


def _p_light_garland(m):
    stick(m, (-2.95, 0.35, 0), (2.95, 0.35, 0), 0.02, 0.02, (0.15, 0.15, 0.16), sides=5, seed=3)
    for k in range(7):
        lx = -2.4 + k * 0.8
        m.box(GLOW, 0.14, 0.18, 0.14, (lx, 0.18, 0), tint=(1.0, 0.78, 0.35))


def _p_palm_pot(m):
    m.lathe(STUCCO, [(0.34, 0.0), (0.48, 0.78), (0.44, 0.80)], 10, (0, 0, 0), tint=(0.76, 0.70, 0.62))
    stick(m, (0, 0.75, 0), (0, 2.25, 0), 0.14, 0.10, (0.72, 0.64, 0.54), sides=7, seed=4)
    for k in range(6):
        a = k / 6 * 2 * math.pi
        m.add(LEAF, [(-0.35, 0, 0), (0.35, 0, 0), (0.28, 0.75, 0.25), (-0.28, 0.75, 0.25)],
              [(0, 1, 2, 3)], (0, 2.15, 0), turn_y(a), tint=(0.76, 0.95, 0.62), uv=[(0, 0), (1, 0), (1, 1), (0, 1)], smooth=False)


def _v_food_truck(m):
    m.box(STUCCO, 2.06, 2.10, 5.30, (0, 1.38, 0), tint=(0.94, 0.90, 0.82), bevel=0.04)
    m.box(STUCCO, 2.10, 0.68, 5.34, (0, 0.68, 0), tint=(0.88, 0.42, 0.18), bevel=0.03)
    m.box(GLASS, 1.85, 0.72, 0.06, (0, 1.82, 2.66), tint=(0.85, 0.95, 1.0))
    for wx in (-0.92, 0.92):
        for wz in (-1.65, 1.65):
            m.lathe(DARK, [(0.36, -0.14), (0.38, 0.0), (0.36, 0.14)], 10, (wx, 0.36, wz), turn_y(math.pi / 2), tint=(0.12, 0.12, 0.14))


def _v_jeepney(m):
    """2.0 x 2.6 x 6.0 m Manila jeepney for cover/explosion."""
    m.box(STUCCO, 1.96, 1.15, 5.80, (0, 0.92, 0), tint=(0.88, 0.24, 0.18), bevel=0.04)
    m.box(STUCCO, 1.90, 0.85, 4.10, (0, 1.92, -0.65), tint=(0.94, 0.88, 0.72), bevel=0.03)
    m.box(METAL, 1.88, 0.12, 4.30, (0, 2.48, -0.55), tint=(0.72, 0.75, 0.78))
    m.box(GLASS, 1.72, 0.55, 0.06, (0, 1.82, 1.42), tint=(0.82, 0.94, 1.0))
    for wx in (-0.90, 0.90):
        for wz in (-1.85, 1.85):
            m.lathe(DARK, [(0.38, -0.14), (0.40, 0.0), (0.38, 0.14)], 10, (wx, 0.38, wz), turn_y(math.pi / 2), tint=(0.12, 0.12, 0.14))


PROPS = {
    'seawall_block': ('Seawall block', _p_seawall_block),
    'planter_box': ('Planter box', _p_planter_box),
    'food_stall': ('Food stall', _p_food_stall),
    'stone_bench': ('Stone bench', _p_stone_bench),
    'cafe_set': ('Cafe set', _p_cafe_set),
    'parasol': ('Parasol', _p_parasol),
    'balloon_cart': ('Balloon cart', _p_balloon_cart),
    'ice_box': ('Ice box', _p_ice_box),
    'light_garland': ('Light garland', _p_light_garland),
    'palm_pot': ('Palm pot', _p_palm_pot),
    'food_truck': ('Food truck', _v_food_truck),
    'jeepney': ('Jeepney', _v_jeepney),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    m = MoaModel()
    m.push(location[0], location[2], -location[1], turn)
    PROPS[name][1](m)
    m.pop()
    r = m.objects(name)
    r['triangles'] = m.triangles()
    return r


def lights(data):
    warm = [1.0, 0.74, 0.42]
    neon = [0.45, 0.78, 1.0]
    n = data.get('name', '')
    spots = {
        'landmark': [(-16.0, 3.5, -8.0), (-16.0, 3.5, 8.0), (2.0, 7.0, 0.0), (16.0, 3.5, 0.0)],
        'straight-a': [(-4.0, 3.2, -8.0), (4.0, 3.2, 8.0)],
        'crossing-a': [(-6.0, 3.5, -6.0), (6.0, 3.5, 6.0)],
        'dense-a': [(0.0, 3.2, -6.0), (0.0, 3.2, 6.0)],
        'plaza': [(-4.0, 3.2, 0.0), (6.0, 3.2, 0.0)],
    }
    out = [dict(x=x, y=y, z=z, color=warm, power=32, reach=14) for x, y, z in spots.get(n, [])]
    if n == 'landmark':
        out.append(dict(x=2.0, y=9.5, z=0.0, color=neon, power=45, reach=18))
    return out


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False, lod=0):
    name = name or data.get('name', 'Block')
    m = MoaModel()
    m.level = lod
    sz = data.get('size') or data.get('size_m')
    bounds = (sz[0] / 2 + 0.4, sz[1] / 2 + 0.4) if sz else None
    for i in data['items']:
        _item(m, i, bounds=bounds)
    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = MoaModel()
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
    for idx, s in enumerate(data.get('solids', [])):
        surf = s.get('surface', 'concrete')
        if surf not in ('concrete', 'asphalt', 'metal', 'wood', 'glass'):
            surf = 'concrete'
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=_pt(s))
        c = bpy.context.active_object
        c.name = f'COL_{surf}_{idx}'
        c.scale = (s['hx'] * 2, s['hz'] * 2, s['hy'] * 2)
        c.rotation_euler = (s.get('rx', 0.0), s.get('rz', 0.0), s.get('yaw', 0.0))
        c.parent = root
        c.display_type = 'WIRE'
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
    bpy.ops.object.select_all(action='DESELECT')
    for o in [root] + list(root.children_recursive):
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
    plan = ss.load('stages/mall_of_asia/blockout/modules.json')
    glb_dir = os.path.join(KIT, 'stages', 'mall_of_asia', 'glb')
    os.makedirs(glb_dir, exist_ok=True)
    for m in plan['modules']:
        n = m['name']
        for lod in (0, 1, 2):
            sd._clear_scene()
            r = block(m, n, props=False, lod=lod)
            if lod == 0:
                _add_empties_and_cols(r, m)
            _export_glb(r, os.path.join(glb_dir, f'{n}_lod{lod}.glb'))
    for pname in PROPS:
        sd._clear_scene()
        r = prop(pname)
        _export_glb(r, os.path.join(glb_dir, f'prop_{pname}.glb'))


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    if len(args) >= 1 and args[0] == '--export':
        export_all()
