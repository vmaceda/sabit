"""Game models of a SABIT location, made from the finished blocks in sabit_<location>.py.

    node --experimental-strip-types blender/export_kit.mjs intramuros kit.json 100      # the plans, from the game itself
    python build_kit.py kit.json street,arcade        # blocks by name; "props", "pieces" and "textures" do the rest
    python build_kit.py kit.json pack                 # stage.json, once everything else is there

    python build_kit.py vigan blocks                  # another location: its plan is read from blockout/modules.json

Each .glb has three levels of detail (<name>_LOD0 to _LOD2), collision shapes (COL_<surface>_<n>) and named empties.
Metres, Y up, ground at 0. The textures lie beside the models in textures/, so a location loads each one once.
"""
import importlib
import json
import math
import os
import re
import struct
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sabit_intramuros as si  # noqa: E402
import sabit_stage as ss  # noqa: E402
import sabit_vehicles as sv  # noqa: E402

SHARE = (1.0, 0.5, 0.15)                      # of the triangles, near to far
NEAR, PROP = 25000, 3000
VEHICLES = {'city_bus': 24000, 'sedan': 14000, **{k: 24000 for k in ('supply_truck', 'tour_van', 'delivery_truck', 'canal_barge', 'bus')}, 'gas_tank_trailer': 14000, 'buried_car': 9500, 'display_car': 14000, 'old_sedan': 14000, 'food_truck': 18000, 'service_cart': 12000, 'pump_unit': 10000, 'tram_cart': 12000}
# Tints go above 1 in Blender. In the game they may not, so the textures are made brighter by this much and the tints darker.
GAIN = {'adobe_block': 1.25, 'lime_plaster': 1.0, 'dark_timber': 2.6, 'capiz_shell': 1.0, 'clay_roof_tile': 1.35, 'cobble_wet': 1.0, 'rampart_grass': 1.0, 'leaf_cards': 1.0}
CARDS = (si.LEAF, 'rice_seedling')               # pictures of leaves with holes
GAINS = {'laot': {'driftwood_plank': 1.2, 'nipa_wall': 1.1}, 'palawan': {'karst_limestone': 1.2, 'driftwood_plank': 1.15, 'nipa_wall': 1.1},
         'megamall': {'wood_veneer': 1.7, 'narra_wood': 2.1}, 'ali_mall': {'narra_wood': 1.5}, 'glorietta': {'narra_wood': 2.1, 'plaster_sand': 1.05}, 'mall_of_asia': {'narra_wood': 2.1, 'stucco_cream': 1.05},
         'terraces': {'rice_seedling': 1.2, 'driftwood_plank': 1.15, 'thatch_cogon': 1.1, 'leaf_cards': 1.1},
         'abo': {'scorched_plaster': 1.6, 'adobe_block': 1.25, 'volcanic_ash': 1.1, 'lava_rock': 1.5, 'dark_timber': 2.6}, 'binondo': {'deco_plaster': 1.3, 'glazed_tile': 1.1}, 'divisoria': {'viaduct_concrete': 1.0}, 'vigan': {'narra_wood': 1.7, 'clay_roof_tile': 1.35, 'whitewash_peeling': 1.05}}     # the same for other locations; `survey` prints what they need
SETS = list(GAIN)
SIDE = 'NESW'
SAME = {'capiz_unlit': 'capiz_shell'}         # materials that differ in Blender and share a texture set in the game
LIT = {si.GLOW: [1, 0.72, 0.4], 'glow_red': [1, 0.13, 0.07], 'lava': [1, 0.35, 0.08]}      # what shines by itself
UNLIT = ('lit', 'mall_shops')                 # shown in the colour of their corners, times their picture: lamps, and lit rooms behind glass
SURVEY = None
P, NAMES = si, ('Model', 'material')          # the location's own module, and what its mesh builder and material function are called


def use(location):
    """Points everything here at one location. The first one has its plan in the game; the others were built by hand from theirs."""
    global P, NAMES, GAIN, SETS
    if location == 'intramuros':
        return
    P = importlib.import_module(f'sabit_{location}')
    own = [n for n, c in vars(P).items() if isinstance(c, type) and issubclass(c, si.Model) and c is not si.Model]
    NAMES = (own[0] if own else 'Model', next(n for n in (f'{location}_material', 'material') if hasattr(P, n)))
    brief = json.load(open(os.path.join(HERE, '..', 'stages', location, 'brief.json')))
    have = [s for s in P.TILE if os.path.isdir(os.path.join(HERE, '..', 'textures', s))]
    mine = [s['name'] for s in brief['textures']]
    # Eight sets at most, unless a location says otherwise: the location's own first. lime_plaster stands in for nothing once a location brings its own wall.
    order = [s for s in have if s in mine] + [s for s in have if s not in mine and (s != 'lime_plaster' or getattr(P, 'KEEP_LIME', False))]
    SETS = order[:getattr(P, 'MOST_SETS', 8)] + list(getattr(P, 'PICTURES', {}))      # a picture has one sheet of its own and no relief
    GAIN = GAINS.get(location, {})


NIGHT = ('binondo',)                          # locations played after dark, whose signs and lanterns light the street
LAMP = [[1.0, 0.66, 0.30], [0.20, 0.85, 0.62], [1.0, 0.27, 0.18]]


def sign_lights(m):
    """A few lights per block under its shop signs, well apart, so a game can afford them. Power is in candela."""
    at = [(i['x'], i['y'] - i['h'] / 2 - 0.35, i['z']) for i in m['items'] if i['material'].split('#')[0] == 'sign']
    out = []
    while at and len(out) < 4 * max(1, m['cells']):
        far = lambda q: min([math.dist(q, o) for o in out] or [100 - abs(q[0]) - abs(q[2])])
        q = max(at, key=far)
        if far(q) < 8:
            break
        out.append(q)
    out = [dict(x=x, y=y, z=z, color=LAMP[k % 3], power=38, reach=14) for k, (x, y, z) in enumerate(out)]
    for i in m['items']:                                     # and two that light the faces of a painted gate
        if i['material'].split('#')[0] == 'lantern' and i['w'] > 15 and i['h'] < 1:
            out += [dict(x=i['x'], y=5.3, z=i['z'] + s * 2.6, color=[1.0, 0.70, 0.40], power=60, reach=15) for s in (-1, 1)]
    return out


def plan_of(location):
    """The same kind of file as export_kit.mjs writes, from the hand-made plan and the street nets the game lays out."""
    root = os.path.join(HERE, '..', 'stages')
    M = json.load(open(os.path.join(root, location, 'blockout', 'modules.json')))
    nets = json.load(open(os.path.join(root, 'intramuros', 'stage.json')))['stages']
    often = {'road': 3, 'dense': 3, 'plaza': 1, 'high': 2}
    for m in M['modules']:
        m['solids'] = [s for s in m['solids'] if s['hx'] < 80]
        if m['role'] in often:
            m['weight'] = often[m['role']] * (0.7 if m['name'].startswith('crossing') else 1)
        if not m['lights'] and hasattr(P, 'lights'):
            m['lights'] = P.lights(m)
        elif not m['lights'] and location in NIGHT:
            m['lights'] = sign_lights(m)
    pool = [m for m in M['modules'] if m['role'] in often]
    times = list(json.load(open(os.path.join(root, location, 'looks.json')))['times'])
    stages = {}
    for seed, n in nets.items():
        rng = np.random.default_rng(int(seed) * 7919 + sum(map(ord, location)))
        used, cells = {}, []
        for i, (was, need) in enumerate(n['cells']):
            if was in ('gate', 'postern', 'base'):
                cells.append([was, need])
                continue
            pick = []
            for m in pool:
                fit = ss.turned(m['sides'], need)
                if fit:
                    pick.append((m['name'], m['weight'] / (1 + 2 * used.get(m['name'], 0)) / (1 + 1.5 * len(fit[1])) ** 2))
            w = np.array([q[1] for q in pick])
            name = pick[rng.choice(len(pick), p=w / w.sum())][0]
            used[name] = used.get(name, 0) + 1
            cells.append([name, need])
        stages[seed] = dict(built=int(seed), look=times[int(seed) % len(times)], gate=n['gate'], postern=n['postern'], baseA=n['baseA'], baseB=n['baseB'], cells=cells, props=[], vehicles=[], wires=[], lamps=[])
    return dict(location=location, name=M['name'], cell=M['cell'], footprint={**M['footprint'], **M.get('vehicle_size', {})}, proven=[], far=[], modules=M['modules'], stages=stages)


def lod_class(Base):
    class Lod(Base):
        """The same shapes with fewer sides; then the pieces that show least are left out until the count fits."""
        level, limit, count = 0, None, None

        def add(self, mat, v, faces, *a, **k):
            part = self.parts.get(mat)
            n3, n4 = (len(part.f3), len(part.f4)) if part else (0, 0)
            super().add(mat, v, faces, *a, **k)
            p = self.parts[mat]
            w = p.v[-1]
            area = tris = 0
            for lst, was, kk in ((p.f3, n3, 3), (p.f4, n4, 4)):
                for f in lst[was:]:
                    q = w[f - (p.n - len(w))]
                    area += np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1).sum() / (2 if kk == 3 else 1)
                    tris += len(f) * (1 if kk == 3 else 2)
            if not hasattr(self, 'log'):
                self.log = []
            size = np.sort(np.ptp(w, axis=0))
            # What matters from afar: how large it looks, and that walls and roofs stay whole.
            # `dear`: lettering and what people come to see is not for thinning.
            self.log.append((1e9 if getattr(self, 'dear', False) else area / max(tris, 1) * (1 + 3 * min(1, size[1] / 2)), tris, mat, n3, len(p.f3), n4, len(p.f4)))

        def box(self, mat, w, h, d, at=(0, 0, 0), turn=si.I3, tint=(1, 1, 1), bevel=0.0, uv=None, skip=()):
            super().box(mat, w, h, d, at, turn, tint, 0.0 if self.level else bevel, uv, skip)

        def lathe(self, mat, rings, sides, *a, **k):
            if self.level:
                sides = max(5 if self.level == 2 else 6, round(sides * (0.6 if self.level == 1 else 0.4)))
                if len(rings) > 5 and self.level == 2:
                    rings = rings[::2] + ([rings[-1]] if len(rings) % 2 == 0 else [])
            super().lathe(mat, rings, sides, *a, **k)

        def tube(self, mat, pts, r, sides=5, tint=(1, 1, 1)):
            super().tube(mat, pts, r, sides if not self.level else 3, tint)

        def leaves(self, x, y, z, r, h, n, tint, seed=0, size=None):
            size = size or max(0.22, min(1.05, r * 0.56))
            keep = (1, 0.5, 0.16)[self.level]
            super().leaves(x, y, z, r, h, max(4, round(n * keep)), tint, seed, size * (1, 1.35, 2.1)[self.level])

        def _part_planes(self, gap=0.004, least=0.01):
            super()._part_planes(gap, least)                            # wide enough to survive the rounding when the file is packed

        def objects(self, name, parent=None):
            have = self.triangles()
            if self.limit and have > self.limit:
                drop = {}
                for _, tris, mat, a3, b3, a4, b4 in sorted(self.log, key=lambda l: l[0]):
                    if have <= self.limit:
                        break
                    if (mat == getattr(P, 'COBBLE', None) and tris > 100) or have - tris < max(4, 0.6 * self.limit):      # never past the mark by much, never to nothing
                        continue
                    have -= tris
                    drop.setdefault(mat, (set(), set()))
                    drop[mat][0].update(range(a3, b3))
                    drop[mat][1].update(range(a4, b4))
                for mat, (d3, d4) in drop.items():
                    p = self.parts[mat]
                    for names, d in ((('f3', 'u3', 'n3', 'c3'), d3), (('f4', 'u4', 'n4', 'c4'), d4)):
                        for s in names:
                            setattr(p, s, [v for i, v in enumerate(getattr(p, s)) if i not in d])
                self.parts = {m: p for m, p in self.parts.items() if p.f3 or p.f4}
            for mat, p in self.parts.items():
                g = GAIN.get(SAME.get(mat, mat), 1.0)
                if SURVEY is not None and p.c3 + p.c4:
                    c = np.concatenate([q.reshape(-1, 3) for q in p.c3 + p.c4]).max(1)
                    SURVEY.setdefault(SAME.get(mat, mat), []).append(float(np.quantile(c, 0.98)))
                p.c3, p.c4 = [[np.clip(c / g, 0, 1) for c in l] for l in (p.c3, p.c4)]
                if mat == getattr(P, 'COBBLE', None):                  # dry and wet patches, so the pattern does not repeat
                    for f, c in ((p.f4, p.c4),):
                        V = np.vstack(p.v)
                        for i, q in enumerate(f):
                            w = V[q]
                            n = 0.5 + 0.25 * np.sin(w[..., 0] * 0.39 + 1.7 * np.sin(w[..., 2] * 0.196)) + 0.25 * np.sin(w[..., 2] * 0.589 + 1.3 * np.sin(w[..., 0] * 0.196))
                            c[i] = np.clip(c[i] * (0.66 + 0.34 * n)[..., None], 0, 1)
            self.final = self.triangles()
            Lod.count = self.final
            return super().objects(name, parent)
    return Lod


def flat_roof(m, w, d, at, R, tint, eave=True, lean=False):
    """From far away a tiled slope is a flat one with the tiles in its texture."""
    v = [(x, 0.08, z) for z in (-d / 2, d / 2) for x in (-w / 2, w / 2)]
    m.add(si.ROOF, v, [(0, 2, 3, 1)], at, R, tint, uv=[(x / 2, -z / 2) for x, _, z in v], normal=(0, 1, 0))
    if eave:
        m.box(si.TIMBER, w, 0.16, d, at, R, (0.8, 0.8, 0.8), skip=('+y',))


def plain(name):
    """A bare material: name, colour, roughness. The textures are written into the file afterwards."""
    name = SAME.get(name, name)
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    rough, metal = {'paint': (0.45, 0.0), 'clay': (0.8, 0.0), si.METAL: (0.42, 1.0), si.CLOTH: (0.88, 0.0), si.DARK: (0.25, 0.0), si.WATER: (0.04, 0.0), si.RUBBER: (0.75, 0.0), si.TOWER: (0.8, 0.0), **{k: v[:2] for k, v in sv.SURFACES.items()}}.get(name, (1.0, 1.0 if name in SETS else 0.0))
    b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value = rough, metal
    if name in LIT:
        b.inputs['Emission Color'].default_value, b.inputs['Emission Strength'].default_value = (*LIT[name], 1), 1.0
    sv.surface(b, name)
    m.use_backface_culling = name not in (*CARDS, si.CLOTH, 'glass')
    return m


def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def empty(name, at, yaw=0.0, parent=None, **extra):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = 0.4
    o.location, o.rotation_euler = (at[0], -at[2], at[1]), (0, 0, yaw)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    for k, v in extra.items():
        o[k] = v
    return o


def collision(solids, parent):
    """Boxes and round pillars, all sharing two meshes."""
    unit = {}
    for kind in ('box', 'round'):
        v, f = ss._box(2, 2, 2) if kind == 'box' else ss._cylinder(1, 1, 2, 12)
        me = bpy.data.meshes.new(f'COL {kind}')
        me.from_pydata([(p[0], -p[2], p[1]) for p in v], [], f)
        unit[kind] = me
    count = {}
    for s in solids:
        k = s['surface']
        count[k] = count.get(k, 0) + 1
        o = bpy.data.objects.new(f'COL_{k}_{count[k]}', unit['round' if s['round'] else 'box'])
        bpy.context.scene.collection.objects.link(o)
        o.parent = parent
        R = ss._turn(s['yaw'], s['rx'], s['rz'])
        C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
        from mathutils import Matrix, Vector
        o.matrix_local = Matrix.Translation(Vector((s['x'], -s['z'], s['y']))) @ Matrix((C @ R @ C.T).tolist()).to_4x4() @ Matrix.Diagonal((s['hx'], s['hz'], s['hy'], 1))
        o.display_type = 'WIRE'
    return sum(count.values())


def levels(name, build, limit, parent):
    """Calls build(level name) three times, each with fewer triangles."""
    keep = (getattr(P, NAMES[0]), getattr(P, NAMES[1]), si.roof)
    Lod = lod_class(keep[0])
    setattr(P, NAMES[0], Lod)
    setattr(P, NAMES[1], plain)
    out = []
    try:
        for n, share in enumerate(SHARE if name == 'skyline' else getattr(P, 'SHARE', SHARE)):      # the far city is always seen at its middle level
            Lod.level, Lod.limit = n, limit if n == 0 else int(out[0] * share)
            si.roof = flat_roof if n == 2 else keep[2]
            r = build(f'{name}_LOD{n}', n)
            r.parent = parent
            out.append(Lod.count)
    finally:
        setattr(P, NAMES[0], keep[0])
        setattr(P, NAMES[1], keep[1])
        si.roof = keep[2]
    return out


def join(root):
    """One mesh with a slot per material: a level of detail is one thing to show or hide."""
    kids = [o for o in root.children if o.type == 'MESH']
    name, parent = root.name, root.parent
    bpy.context.view_layer.update()
    with bpy.context.temp_override(active_object=kids[0], selected_editable_objects=kids, object=kids[0], selected_objects=kids):
        bpy.ops.object.join()
    o = kids[0]
    bpy.data.objects.remove(root)
    o.name = name
    o.data.name = name
    o.parent = parent
    return o


# ------------------------------------------------------------------ writing the file
def save(path, up='../'):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True, export_apply=False, export_extras=True, export_materials='EXPORT', export_vertex_color='ACTIVE',
                              export_all_vertex_colors=False, export_image_format='NONE', export_animations=False, export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                              export_draco_position_quantization=15, export_draco_normal_quantization=8, export_draco_texcoord_quantization=12, export_draco_color_quantization=8)
    raw = open(path, 'rb').read()
    n = struct.unpack('<I', raw[12:16])[0]
    j, rest = json.loads(raw[20:20 + n]), raw[20 + n:]
    images, textures = [], []

    def tex(file):
        if file not in images:
            images.append(file)
            textures.append({'sampler': 0, 'extensions': {'EXT_texture_webp': {'source': len(images) - 1}}})
        return images.index(file)
    for m in j.get('materials', []):
        s = m['name'].split('.')[0]
        m['name'] = s
        pbr = m.setdefault('pbrMetallicRoughness', {})
        pbr['baseColorFactor'] = [1, 1, 1, 1]
        if s in SETS:
            pbr['baseColorTexture'] = {'index': tex(f'{up}textures/{s}_base.webp')}
            if s in UNLIT:
                m['extensions'] = {'KHR_materials_unlit': {}}
                continue
            if s in CARDS:
                m.update(alphaMode='MASK', alphaCutoff=0.45, doubleSided=True)
                pbr.update(roughnessFactor=0.6, metallicFactor=0)
                continue
            pbr.update(metallicRoughnessTexture={'index': tex(f'{up}textures/{s}_orm.webp')}, roughnessFactor=1, metallicFactor=1)
            m['occlusionTexture'] = {'index': tex(f'{up}textures/{s}_orm.webp')}
            m['normalTexture'] = {'index': tex(f'{up}textures/{s}_normal.webp')}
        if s in LIT:
            m['emissiveFactor'] = LIT[s]
        if s in UNLIT:
            m['extensions'] = {'KHR_materials_unlit': {}}
        if s == 'glass':
            m.update(alphaMode='BLEND', doubleSided=True)
            pbr.update(baseColorFactor=[1, 1, 1, 0.16], roughnessFactor=0.04, metallicFactor=0)
    if any('KHR_materials_unlit' in m.get('extensions', {}) for m in j.get('materials', [])):
        j.setdefault('extensionsUsed', []).append('KHR_materials_unlit')
    if images:
        j['images'] = [{'uri': f, 'mimeType': 'image/webp'} for f in images]
        j['textures'] = textures
        j['samplers'] = [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}]
        for key in ('extensionsUsed', 'extensionsRequired'):
            j.setdefault(key, []).append('EXT_texture_webp')
    text = json.dumps(j, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    with open(path, 'wb') as o:
        o.write(struct.pack('<4sII', b'glTF', 2, 20 + len(text) + len(rest)) + struct.pack('<I4s', len(text), b'JSON') + text + rest)
    return os.path.getsize(path)


def _named(d, name, level):
    """One level of a block. Some builders look at the block's name, so it keeps that one until it is built."""
    street = None
    if P is not si and d['role'] == 'edge' and getattr(P, 'STREET', True):                    # the strip in front of the outer houses, level with the street
        x, z = d['size'][0] / 2, d['size'][1] / 2
        m = getattr(P, NAMES[0])()
        m.add(P.COBBLE, [(-x, -0.01, -z), (x, -0.01, -z), (x, -0.01, z), (-x, -0.01, z)], [(3, 2, 1, 0)])
        street = m.objects(f'{name} street')
    r = P.block(d, None if P is not si else name, props=False, lean=level >= getattr(P, 'LEAN_FROM', 1))
    r.name = name
    if street:
        for o in list(street.children):
            o.parent = r
        bpy.data.objects.remove(street)
    return r


def block(K, name, folder):
    m = next(m for m in K['modules'] if m['name'] == name)
    d = {**m, 'footprint': K['footprint']}
    clean()
    root = empty(name, (0, 0, 0))
    tris = levels(name, lambda n, k: _named(d, n, k), getattr(P, 'BIG', NEAR * m['cells']) if m['cells'] > 1 else max(NEAR, getattr(P, 'LIMIT', NEAR)), root)
    for o in [o for o in root.children if '_LOD' in o.name]:
        join(o)
    cols = collision(m['solids'], root)
    for i, p in enumerate(m['hooks']):
        empty(f'HOOK_{i + 1}', (p['x'], p['y'], p['z']), parent=root)
    for i, p in enumerate(m['perches']):
        empty(f'PERCH_{i + 1}', (p['x'], p['y'], p['z']), parent=root)
    for i, p in enumerate(m['covers']):
        empty(f'COVER_{i + 1}', (p['x'], p['y'], p['z']), parent=root)
    for t, l in zip('AB', m['spawns']):
        for i, p in enumerate(l):
            empty(f'SPAWN_{t}_{i + 1}', (p['x'], p['y'], p['z']), parent=root)
    for i, p in enumerate(m['lights']):
        empty(f'LIGHT_{i + 1}', (p['x'], p['y'], p['z']), parent=root, color=p['color'], power=p['power'], reach=p['reach'])
    n = 0
    step = [(0, -1), (1, 0), (0, 1), (-1, 0)]
    halves = [(-16, m['sides']), (16, m['postern'])] if m['cells'] == 2 else [(0, m['sides'])] if m['sides'] else []
    for cx, sides in halves:
        for k, s in enumerate(sides):
            if m['cells'] == 2 and k % 2 and (cx > 0) != (k == 1):
                continue                                                  # the two halves share this side
            dx, dz = step[k]
            tag = '' if m['cells'] == 1 else '_gate' if cx < 0 else '_postern'
            empty(f'SOCKET_{SIDE[k]}_{s}{tag}', (cx + dx * 16, 0, dz * 16), -k * math.pi / 2, root)
            if s == 'road' and m['role'] not in ('base', 'landmark') and not m['vehicles']:      # a parking space on the right of every road mouth
                n += 1
                empty(f'VEHICLE_{n}', (cx + dx * 9.5 - dz * 4.2, 0, dz * 9.5 + dx * 4.2), math.atan2(-dx, -dz), root)
    for i, v in enumerate(m['vehicles']):
        empty(f'VEHICLE_{i + 1}', (v['x'], v['y'], v['z']), v['yaw'], root, kind=v['kind'])
    size = save(os.path.join(folder, f'{name}.glb'), '')
    v = np.concatenate([np.array([o.matrix_world @ c for c in map(lambda q: q.co, o.data.vertices)]) for o in root.children if o.name.endswith('_LOD0')])
    return dict(triangles=tris, collision=cols, bytes=size, low=v.min(0).round(2).tolist(), high=v.max(0).round(2).tolist())


def simple_pieces(K, folder):
    """Walls that close an opening and the land around the stage, for a location without its own."""
    wall, cap = getattr(P, 'WALL_SETS', None) or [s for s in SETS if s not in ('leaf_cards', 'capiz_shell', 'clay_roof_tile', getattr(P, 'COBBLE', ''))][:2]
    facts = {}

    def made(name, build, solids):
        clean()
        root = empty(name, (0, 0, 0))

        def one(n, k):
            m = getattr(P, NAMES[0])()
            build(m, k)
            return m.objects(n)
        tris = levels(name, one, NEAR, root)
        for o in [o for o in root.children if '_LOD' in o.name]:
            join(o)
        facts[name] = dict(triangles=tris, collision=collision(solids, root), bytes=save(os.path.join(folder, f'{name}.glb'), ''))

    def stretch(spans, h=4.6):
        def build(m, k):
            for x0, x1 in spans:
                w, x = x1 - x0, (x0 + x1) / 2
                m.box(wall, w, h, 0.9, (x, h / 2, -15.5), bevel=0.02)
                m.box(cap, w, 0.7, 1.0, (x, 0.35, -15.5), bevel=0.02)
                m.box(cap, w, 0.24, 1.2, (x, h + 0.12, -15.5), bevel=0.03)
                m.box(cap, w, 0.14, 1.0, (x, h * 0.72, -15.5), bevel=0.02)
                for i in range(max(1, round(w / 3.2)) + 1):
                    a = x0 + 0.25 + (w - 0.5) * i / max(1, round(w / 3.2))
                    m.box(cap, 0.5, h + 0.5, 1.14, (a, (h + 0.5) / 2, -15.5), bevel=0.03)
        return build, [dict(round=False, x=(a + b) / 2, y=h / 2, z=-15.5, hx=(b - a) / 2, hy=h / 2, hz=0.5, yaw=0, rx=0, rz=0, surface='concrete') for a, b in spans]
    if hasattr(P, 'stopper'):
        def closing(spans, h=4.6):
            return (lambda m, k: P.stopper(m, spans, h)), stretch(spans, h)[1]
    else:
        closing = stretch
    for name, spans in (('stopper_path', [(-2.3, 2.3)]), ('stopper_road', [(-8.1, 8.1)]), ('narrow_road', [(-8.1, -2.2), (2.2, 8.1)])):
        made(name, *closing(spans))

    def land(m, k):
        """Fields to the foot of a ring of hills."""
        n, rings = (96, 48, 24)[k], [(88, -0.15), (170, -0.6), (320, 0.0), (460, 0.32), (640, 0.72), (820, 1.0), (1000, 0.0)]
        a = np.arange(n) / n * 2 * math.pi
        top = 46 + 22 * np.sin(3 * a + 0.6) + 13 * np.sin(7 * a + 2.1) + 7 * np.sin(17 * a + 1.0) + 4 * np.sin(29 * a)
        v, c = [], []
        for j, (r, up) in enumerate(rings):
            for i in range(n):
                rr = r / max(abs(math.cos(a[i])), abs(math.sin(a[i]))) if j == 0 else r * (1 + 0.07 * math.sin(5 * a[i] + j) * (j > 1))
                y = up * top[i] * (1 + 0.16 * math.sin(11 * a[i] + 2.3 * j)) if up > 0 else up
                v.append((math.sin(a[i]) * rr, y, math.cos(a[i]) * rr))
                k2 = 0.8 + 0.3 * si._rnd(i, j, 3)
                c.append(np.array([0.10, 0.135, 0.045] if up <= 0 else [0.055, 0.085, 0.04]) * k2)
        m.add(si.TOWER, v, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)[::-1] for j in range(len(rings) - 1) for i in range(n)], tint=np.array(c), smooth=True)

    def city(m, k):
        """Low roofs close by, towers further out, all in one colour with bands of windows, some lit."""
        for x, z, w, d in ((0, -290, 1100, 402), (0, 290, 1100, 402), (-320, 0, 462, 178), (320, 0, 462, 178)):
            m.box(si.TOWER, w, 0.4, d, (x, -0.35, z), tint=(0.055, 0.056, 0.06), skip=('-y', '-x', '+x', '-z', '+z'))
        r = np.random.default_rng(23)
        for ring, count, tall in ((112, 40, (9, 19)), (150, 40, (12, 30)), (215, 34, (20, 70)), (310, 30, (45, 150))):
            for i in range(count):
                a = (i + r.uniform(-0.3, 0.3)) / count * 2 * math.pi
                reach = ring / max(abs(math.cos(a)), abs(math.sin(a)))
                w, d, h = r.uniform(12, 20) * (1 + ring / 400), r.uniform(12, 18) * (1 + ring / 400), r.uniform(*tall)
                c, lit = np.array([0.30, 0.27, 0.23]) * r.uniform(0.45, 1.0), r.random(64)
                at = np.array([math.sin(a) * reach, h / 2 - 0.3, math.cos(a) * reach])
                m.box(si.TOWER, w, h, d, at, si.I3, c, skip=('-y',))
                if k < 2:
                    rows = max(1, int(h / (3.6 if k == 0 else 7.2)))
                    for q in range(rows):
                        glass = np.array([0.03, 0.036, 0.045]) + (lit[q] > 0.78) * np.array([0.5, 0.33, 0.16])
                        m.box(si.TOWER, w * 0.86, h / rows * 0.42, d + 0.3, at + (0, -h / 2 + h * (q + 0.55) / rows, 0), si.I3, glass, skip=('-y', '+y', '-x', '+x'))
                        m.box(si.TOWER, w + 0.3, h / rows * 0.42, d * 0.86, at + (0, -h / 2 + h * (q + 0.55) / rows, 0), si.I3, glass, skip=('-y', '+y', '-z', '+z'))
    made('skyline', getattr(P, 'horizon', None) or (city if getattr(P, 'HORIZON', '') == 'city' else land), [])
    return facts


def pieces(K):
    """What stands between and around the blocks: walls that close an opening, the city wall, the city behind it."""
    I = lambda shape, material, x, y, z, w, h, d, color, **k: dict(dict(shape=shape, material=material, x=x, y=y, z=z, w=w, h=h, d=d, yaw=0, rx=0, rz=0, color=color, sides=0, top=0), **k)
    S = lambda x, y, z, w, h, d: dict(round=False, x=x, y=y, z=z, hx=w / 2, hy=h / 2, hz=d / 2, yaw=0, rx=0, rz=0, surface='concrete')
    stone, cope = '#d9ccb2', '#cfc3aa'

    def wall(x0, x1, h, arches):
        """Along the north side of a cell, its face 0.6 m in. Put it in place with the cell's middle as the origin."""
        w, x = x1 - x0, (x0 + x1) / 2
        out = [I('box', 'adobe', x, h / 2, -15.5, w, h, 1.0, stone), I('box', 'concrete', x, h + 0.1, -15.45, w, 0.22, 1.3, cope)]
        for i in range(arches):
            a = x0 + w * (i + 0.5) / arches
            out.append(I('box', 'stoneface#nocast', a, 1.55, -14.97, 2.2, 3.1, 0.06, '#8d8372'))
        return out, [S(x, h / 2, -15.5, w, h, 1.0)]
    a, sa = wall(-2.05, 2.05, 5.2, 1)
    b, sb = wall(-7.6, 7.6, 5.2, 3)
    c, sc = wall(-7.6, -2, 5.2, 1)
    e, se = wall(2, 7.6, 5.2, 1)
    out = {'stopper_path': (a, sa), 'stopper_road': (b, sb), 'narrow_road': (c + e, sc + se)}
    # 32 m of city wall, middle on the origin, stage to the south; and the corner that joins two of them.
    out['city_wall'] = ([
        I('box', 'adobe', 0, 4.6, 0, 32, 9.2, 9, stone), I('box', 'concrete', 0, 8.6, 4.58, 32, 0.4, 0.5, cope), I('box', 'grass', 0, 9.25, -0.5, 32, 0.12, 7, '#ffffff'),
        I('box', 'adobe', 0, 9.5, 4, 32, 0.7, 0.9, stone), *[I('box', 'adobe', -14.4 + 3.2 * i, 9.9, 4, 1.6, 1.4, 0.9, stone) for i in range(10)]], [S(0, 4.6, 0, 32, 9.2, 9)])
    out['city_wall_corner'] = ([
        I('box', 'adobe', 0, 4.6, 0, 9, 9.2, 9, stone), I('box', 'grass', 0, 9.25, 0, 7.5, 0.12, 7.5, '#ffffff'),
        I('cylinder', 'adobe', -3, 10.6, 3, 1.5, 3.6, 1.5, stone, sides=14, top=1.5), I('dome', 'concrete', -3, 12.4, 3, 1.7, 1.7, 1.7, '#d8c9ab', sides=18)], [S(0, 4.6, 0, 9, 9.2, 9)])
    return out


def piece(name, items, solids, folder):
    clean()
    root = empty(name, (0, 0, 0))
    d = dict(items=items, props=[], footprint={}, name=name)
    tris = levels(name, lambda n, k: si.block(d, n, props=False, floor=False, lean=k > 0), NEAR, root)
    for o in [o for o in root.children if '_LOD' in o.name]:
        join(o)
    return dict(triangles=tris, collision=collision(solids, root), bytes=save(os.path.join(folder, f'{name}.glb'), ''))


def skyline(far, folder):
    """The modern city in the haze. Windows are bands, so it needs no texture of its own."""
    clean()
    root = empty('skyline', (0, 0, 0))

    def build(n, k):
        m = si.Model()
        for x, z, w, d in ((0, -164.5, 500, 151), (0, 164.5, 500, 151), (-169.5, 0, 161, 178), (169.5, 0, 161, 178)):
            m.box(si.GRASS, w, 0.4, d, (x, -0.2, z), tint=(0.62, 0.70, 0.45), skip=('-y', '-x', '+x', '-z', '+z'))
        for i in far:
            c = si.lin(i['color']) * 0.55
            at, R = (i['x'], i['y'], i['z']), ss._turn(i['yaw'])
            m.box(si.TOWER, i['w'], i['h'], i['d'], at, R, c, skip=('-y',))
            if i['material'].startswith('facade') and k < 2:
                rows = int(i['h'] / (4.2 if k == 0 else 8.4))
                for q in range(rows):
                    y = -i['h'] / 2 + i['h'] * (q + 0.55) / rows
                    lit = 1.0 if si._rnd(i['x'], q) > 0.8 else 0.0
                    m.box(si.TOWER, i['w'] + 0.3, i['h'] / rows * 0.45, i['d'] + 0.3, np.array(at) + (0, y, 0), R, np.array([0.05, 0.065, 0.08]) + lit * np.array([0.5, 0.33, 0.16]), skip=('-y', '+y'))
        r = m.objects(n)
        return r
    tris = levels('skyline', build, 17000, root)
    for o in [o for o in root.children if '_LOD' in o.name]:
        join(o)
    return dict(triangles=tris, collision=0, bytes=save(os.path.join(folder, 'skyline.glb'), ''))


def props(K, folder):
    out = {}
    for name, (does, build) in P.PROPS.items():
        clean()
        root = empty(name, (0, 0, 0))

        def make(n, k):
            m = getattr(P, NAMES[0])()
            build(m)
            return m.objects(n)
        tris = levels(name, make, VEHICLES.get(name, 6000 if does == 'explodes' and P is not si else PROP), root)
        for o in [o for o in root.children if '_LOD' in o.name]:
            join(o)
        o = next(o for o in root.children if o.name.endswith('_LOD0'))
        v = np.array([c[:] for c in o.bound_box])
        lo, hi = v.min(0), v.max(0)
        foot = K['footprint'].get(name)
        surface = {'fuel_drums': 'metal', 'farm_tractor': 'metal', 'rock': 'concrete', 'boulder': 'concrete', 'stone_wall': 'concrete', 'clay_jar': 'concrete', 'clay_pot': 'concrete', 'bus': 'metal', 'gas_tank_trailer': 'metal', 'buried_car': 'metal', 'water_drum': 'metal', 'concrete_block': 'concrete', 'lava_boulder': 'concrete', 'cannon': 'metal', 'genset': 'metal', 'supply_truck': 'metal', 'lpg': 'metal', 'street_lamp': 'metal', 'well': 'concrete', 'broken_wall': 'concrete', 'barrier': 'concrete', 'planter': 'concrete', 'jar': 'concrete'}.get(name, 'wood')
        s = []
        if name in ('fire_tree', 'street_lamp', 'dead_tree'):
            h, r = {'fire_tree': (3.4, 0.3), 'dead_tree': (3.0, 0.22)}.get(name, (3.8, 0.1))
            s = [dict(round=True, x=0, y=h / 2, z=0, hx=r, hy=h / 2, hz=r, yaw=0, rx=0, rz=0, surface=surface)]
        elif does not in ('hangs', 'plant'):
            w, h, d = foot or (hi[0] - lo[0], hi[2], hi[1] - lo[1])
            x, z = (0, 0) if foot else ((hi[0] + lo[0]) / 2, -(hi[1] + lo[1]) / 2)
            s = [dict(round=False, x=x, y=h / 2, z=z, hx=w / 2, hy=h / 2, hz=d / 2, yaw=0, rx=0, rz=0, surface=surface)]
        n = collision(s, root)
        out[name] = dict(does=does, triangles=tris, collision=n, size=[round(float(q), 2) for q in (hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1])], bytes=save(os.path.join(folder, 'props', f'{name}.glb'), '../'))
    return out


def textures(folder):
    from PIL import Image
    os.makedirs(os.path.join(folder, 'textures'), exist_ok=True)
    total = 0
    for s in SETS:
        if s in getattr(P, 'PICTURES', {}):
            f = os.path.join(folder, 'textures', f'{s}_base.webp')
            Image.open(os.path.join(HERE, '..', 'textures', P.PICTURES[s], f'{P.PICTURES[s]}_basecolor.jpg')).convert('RGB').save(f, quality=80, method=6)
            total += os.path.getsize(f)
            print('KIT', s, os.path.getsize(f), flush=True)
            continue
        side = (512, 512) if s in getattr(P, 'SMALL', ()) else (1024, 1024)
        full = 2048 if s in getattr(P, 'LARGE', ()) else 1024                                    # a sheet of lettering keeps its colours sharp
        src = os.path.join(HERE, '..', 'textures', *[getattr(P, 'STAND_IN', {}).get(s, s)] * 2)               # a place may lay another picture on a set
        out = os.path.join(folder, 'textures', s)
        base = Image.open(f'{src}_basecolor.{"png" if s in CARDS else "jpg"}')
        alpha = base.getchannel('A') if base.mode == 'RGBA' else None
        a = np.asarray(base.convert('RGB').resize((full, full), Image.LANCZOS), np.float32) / 255
        a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4) * GAIN.get(s, 1.0)
        if os.path.exists(f"{src}_puddle_mask.jpg"):                                         # dark puddles every two metres would show from the roofs: they keep their shine and lose most of the dark
            pool = np.asarray(Image.open(f'{src}_puddle_mask.jpg').convert('L').resize((1024, 1024), Image.LANCZOS), np.float32)[..., None] / 255
            dry = (a * (1 - pool)).sum((0, 1)) / (1 - pool).sum((0, 1))
            wet = (a * pool).sum((0, 1)) / pool.sum((0, 1))
            a = a * (1 + pool * (0.85 * dry / wet - 1))
        if s in getattr(P, 'NEUTRAL', {}):                                                    # sheets of many colours: only light and dark stay, without the large patches that would show the repeat
            keep, gain = P.NEUTRAL[s]
            grey = a.max(-1, keepdims=True)
            a = (grey + (a - grey) * keep) * gain
            wide = a.mean(-1)
            for axis in (0, 1):                                                               # what is left after a wide blur that runs round the edges
                f = np.fft.fftfreq(1024) * 1024
                k = np.exp(-(f / 5.0) ** 2)
                wide = np.fft.ifft(np.fft.fft(wide, axis=axis) * (k[:, None] if axis == 0 else k), axis=axis).real
            a = a * (0.5 / np.maximum(wide, 0.05))[..., None] ** 0.8 * (0.5 / wide.mean()) ** 0.2
        over = float((a > 1).mean())
        a = np.clip(a, 0, 1)
        a = np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)
        im = Image.fromarray((a * 255 + 0.5).astype(np.uint8))
        im = im.resize((full, full) if full > 1024 else side, Image.LANCZOS)
        if alpha:
            im.putalpha(alpha.resize(side, Image.LANCZOS))
        im.save(f'{out}_base.webp', quality=62 if s == si.GRASS else 80, method=6)
        if s not in CARDS:
            Image.open(f'{src}_normal_gl.png').convert('RGB').resize(side, Image.LANCZOS).save(f'{out}_normal.webp', quality=60 if s == si.GRASS else 76, method=6)
            Image.open(f'{src}_orm.jpg').convert('RGB').resize(side, Image.LANCZOS).save(f'{out}_orm.webp', quality=50 if s == si.GRASS else 68, method=6)
        size = sum(os.path.getsize(f'{out}_{k}.webp') for k in ('base', 'normal', 'orm') if os.path.exists(f'{out}_{k}.webp'))
        total += size
        print('KIT', s, size, 'too bright', round(over, 4), flush=True)
    print('KIT textures', total)


def pack(K, folder, notes):
    """stage.json: everything a program needs to put a stage together, and to check that it has all the files."""
    looks = json.load(open(os.path.join(folder, 'looks.json')))
    facts = {k: json.load(open(notes.replace('.json', f'_{k}.json'))) for k in ('blocks', 'pieces', 'props')}
    at = lambda l, *k: [[q[i] for i in k] for q in l]
    mods = []
    for m in K['modules']:
        f = facts['blocks'][m['name']]
        o = dict(name=m['name'], file=f'{m["name"]}.glb', role=m['role'], size_m=m['size'], sockets=dict(zip(SIDE, m['sides'] or ['wall'] * 4)), triangles=f['triangles'], collision_shapes=f['collision'], bytes=f['bytes'])
        if m.get('postern'):
            o['sockets'], o['sockets_east_half'] = {**o['sockets'], 'E': 'path'}, {**dict(zip(SIDE, m['postern'])), 'W': 'path'}
            o['sockets_east_half']['E'] = 'wall'
        o['often'] = dict(weight=m['weight'], again='divide by 1 + 2 x times used already') if 'weight' in m else dict(exactly=1)
        if m['role'] == 'base':
            o['often'] = dict(exactly=1)
        o['props'] = at(m['props'], 'id', 'x', 'y', 'z', 'yaw')
        if m['vehicles']:
            o['vehicles'] = [[v['kind'], v['x'], v['z'], v['yaw']] + ([v['y']] if abs(v['y']) > 0.05 else []) for v in m['vehicles']]
        if m['lights'] and P is not si:
            o['lights'] = [dict(at=[round(l[q], 2) for q in 'xyz'], color=l['color'], candela=l['power'], reach_m=l['reach']) for l in m['lights']]
        mods.append(o)
    colour = {}
    for m in K['modules']:
        for i in m['items']:
            n = i['material'].split('#')[0]
            c = colour.setdefault({'adobe': 'stone', 'stoneface': 'stone', 'plaster': 'walls', 'tile': 'roofs', 'wood': 'timber', 'concrete': 'trim', 'leaf': 'leaves', 'cloth': 'cloth', 'paint': 'paint', 'steel': 'iron', 'glow': 'lamps'}.get(n, ''), {})
            c[i['color'].lower()] = c.get(i['color'].lower(), 0) + 1
    out = dict(
        location=K['location'], name=K['name'], units='metres, Y up, north is -Z, yaw in radians, anticlockwise from above. A vehicle is kind, x, z, yaw, and its height where that is not 0', cell_m=K['cell'], cells=[5, 5],
        textures=[dict(name=s, size=1024, tile_m=P.TILE[s], files=[f'textures/{s}_{k}.webp' for k in (('base',) if s == si.LEAF or s in UNLIT else ('base', 'normal', 'orm'))]) for s in SETS],
        modules=mods, pieces=[dict(name=n, file=f'{n}.glb', triangles=f['triangles'], collision_shapes=f['collision'], bytes=f['bytes']) for n, f in facts['pieces'].items()],
        props=[dict(name=n, file=f'props/{n}.glb', does=f['does'], size_m=f['size'], footprint_m=K['footprint'].get(n), triangles=f['triangles'], bytes=f['bytes']) for n, f in facts['props'].items()],
        vehicles=[dict(name=n, file=f'../../vehicles/{n}.glb', size_m=s) for n, s in (('jeepney', [2.0, 2.6, 6.0]), ('tricycle', [1.9, 1.9, 1.9]))] if P is si else
                 [dict(name=n, file=f'props/{n}.glb', size_m=f['size']) for n, f in facts['props'].items() if f['does'] == 'explodes'] +
                 [dict(name='jeepney', file='../../vehicles/jeepney.glb', size_m=[2.0, 2.6, 6.0])] * any(v['kind'] == 'jeepney' and 'jeepney' not in P.PROPS for m in K['modules'] for v in m['vehicles']),
        looks={t: dict(file='looks.json', sky=f'sky/{t}_sky.hdr', **({'grade': f'sky/{t}.cube'} if os.path.exists(os.path.join(folder, 'sky', f'{t}.cube')) else {}), sun_height=p['sky']['sun_height'], sun_from=p['sky']['sun_from'], fog=p.get('fog')) for t, p in looks['times'].items()},
        palette=json.load(open(os.path.join(folder, 'brief.json')))['palette'] if P is not si else {k: [c for c, _ in sorted(v.items(), key=lambda x: -x[1])[:8]] for k, v in colour.items() if k}, checked_seeds=K['proven'],
        rules=dict(openings='Every block has all the openings it can have. Turn it until its roads match, then close what is left over: stopper_path over a path, stopper_road over a road, narrow_road where a road meets a path.',
                   stage='cells run west to east, then north to south: [block, what it meets to the north, east, south, west]. r road, p path, w wall. gate and postern are the two halves of landmark.glb.'),
        stages={n: {k: v for k, v in s.items() if k != 'report'} for n, s in K['stages'].items()})
    with open(os.path.join(folder, 'stage.json'), 'w') as f:
        json.dump(out, f, separators=(',', ':'))
    need = [t for s in out['textures'] for t in s['files']] + [q['file'] for k in ('modules', 'pieces', 'props', 'vehicles') for q in out[k]] + [v for l in out['looks'].values() for k, v in l.items() if k in ('file', 'sky', 'grade')]
    lost = [n for n in need if not os.path.exists(os.path.join(folder, n))]
    size = sum(os.path.getsize(os.path.join(folder, n)) for n in need if n.endswith(('.glb', '.webp')) and not n.startswith('..')) + os.path.getsize(os.path.join(folder, 'stage.json'))
    print('KIT files', len(need), 'missing', lost, 'location', round(size / 1e6, 2), 'MB')


if __name__ == '__main__':
    first, what, facts = sys.argv[1], sys.argv[2], {}
    if first.endswith('.json'):
        K, notes = json.load(open(first)), first
    else:
        use(first)
        import tempfile
        K, notes = plan_of(first), os.path.join(tempfile.gettempdir(), f'sabit_kit_{first}.json')
    folder = os.path.join(HERE, '..', 'stages', K['location'])
    if what == 'pack':
        pack(K, folder, notes)
    elif what == 'textures':
        textures(folder)
    elif what == 'props':
        facts = props(K, folder)
    elif what == 'pieces' and P is not si:
        facts = simple_pieces(K, folder)
    elif what == 'pieces':
        facts = {n: piece(n, i, s, folder) for n, (i, s) in pieces(K).items()}
        facts['skyline'] = skyline(K['far'], folder)
    else:
        SURVEY = {} if what == 'survey' else None
        for name in (what.split(',') if what not in ('blocks', 'survey') else [m['name'] for m in K['modules']]):
            facts[name] = block(K, name, folder)
            print('KIT', name, json.dumps(facts[name]), flush=True)
        if SURVEY:
            print('KIT brightest tints', {k: round(max(v), 2) for k, v in SURVEY.items()})
    if facts:
        for n, f in facts.items():
            if what in ('props', 'pieces'):
                print('KIT', n, json.dumps(f))
        json.dump(facts, open(notes.replace('.json', f'_{what}.json'), 'w'))
