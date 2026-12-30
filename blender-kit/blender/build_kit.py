"""Game models of a SABIT location, made from the finished blocks in sabit_intramuros.py.

    node --experimental-strip-types blender/export_kit.mjs intramuros kit.json 100      # the plans, from the game itself
    python build_kit.py kit.json street,arcade        # blocks by name; "props", "pieces" and "textures" do the rest
    python build_kit.py kit.json pack                 # stage.json, once everything else is there

Each .glb has three levels of detail (<name>_LOD0 to _LOD2), collision shapes (COL_<surface>_<n>) and named empties.
Metres, Y up, ground at 0. The textures lie beside the models in textures/, so a location loads each one once.
"""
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

SHARE = (1.0, 0.5, 0.15)                      # of the triangles, near to far
NEAR, PROP = 25000, 3000
# Tints go above 1 in Blender. In the game they may not, so the textures are made brighter by this much and the tints darker.
GAIN = {'adobe_block': 1.25, 'lime_plaster': 1.0, 'dark_timber': 2.6, 'capiz_shell': 1.0, 'clay_roof_tile': 1.35, 'cobble_wet': 1.0, 'rampart_grass': 1.0, 'leaf_cards': 1.0}
SETS = list(GAIN)
SIDE = 'NESW'


class Lod(si.Model):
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
        self.log.append((area / max(tris, 1) * (1 + 3 * min(1, size[1] / 2)), tris, mat, n3, len(p.f3), n4, len(p.f4)))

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
                if (mat == si.COBBLE and tris > 100) or have - tris < max(4, 0.6 * self.limit):      # never past the mark by much, never to nothing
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
            g = GAIN.get(mat, 1.0)
            p.c3, p.c4 = [[np.clip(c / g, 0, 1) for c in l] for l in (p.c3, p.c4)]
            if mat == si.COBBLE:                                   # dry and wet patches, so the pattern does not repeat
                for f, c in ((p.f4, p.c4),):
                    V = np.vstack(p.v)
                    for i, q in enumerate(f):
                        w = V[q]
                        n = 0.5 + 0.25 * np.sin(w[..., 0] * 0.39 + 1.7 * np.sin(w[..., 2] * 0.196)) + 0.25 * np.sin(w[..., 2] * 0.589 + 1.3 * np.sin(w[..., 0] * 0.196))
                        c[i] = np.clip(c[i] * (0.66 + 0.34 * n)[..., None], 0, 1)
        self.final = self.triangles()
        Lod.count = self.final
        return super().objects(name, parent)


def flat_roof(m, w, d, at, R, tint, eave=True, lean=False):
    """From far away a tiled slope is a flat one with the tiles in its texture."""
    v = [(x, 0.08, z) for z in (-d / 2, d / 2) for x in (-w / 2, w / 2)]
    m.add(si.ROOF, v, [(0, 2, 3, 1)], at, R, tint, uv=[(x / 2, -z / 2) for x, _, z in v], normal=(0, 1, 0))
    if eave:
        m.box(si.TIMBER, w, 0.16, d, at, R, (0.8, 0.8, 0.8), skip=('+y',))


def plain(name):
    """A bare material: name, colour, roughness. The textures are written into the file afterwards."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    rough, metal = {si.METAL: (0.42, 1.0), si.CLOTH: (0.88, 0.0), si.DARK: (0.25, 0.0), si.WATER: (0.04, 0.0), si.RUBBER: (0.75, 0.0), si.TOWER: (0.8, 0.0)}.get(name, (1.0, 1.0 if name in SETS else 0.0))
    b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value = rough, metal
    if name == si.GLOW:
        b.inputs['Emission Color'].default_value, b.inputs['Emission Strength'].default_value = (1.0, 0.72, 0.4, 1), 1.0
    m.use_backface_culling = name not in (si.LEAF, si.CLOTH)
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
    si.Model, si.material, keep = Lod, plain, (si.Model, si.material, si.roof)
    out = []
    try:
        for n, share in enumerate(SHARE):
            Lod.level, Lod.limit = n, limit if n == 0 else int(out[0] * share)
            si.roof = flat_roof if n == 2 else keep[2]
            r = build(f'{name}_LOD{n}', n)
            r.parent = parent
            out.append(Lod.count)
    finally:
        si.Model, si.material, si.roof = keep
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
            if s == si.LEAF:
                m.update(alphaMode='MASK', alphaCutoff=0.45, doubleSided=True)
                pbr.update(roughnessFactor=0.6, metallicFactor=0)
                continue
            pbr.update(metallicRoughnessTexture={'index': tex(f'{up}textures/{s}_orm.webp')}, roughnessFactor=1, metallicFactor=1)
            m['occlusionTexture'] = {'index': tex(f'{up}textures/{s}_orm.webp')}
            m['normalTexture'] = {'index': tex(f'{up}textures/{s}_normal.webp')}
        if s == si.GLOW:
            m['emissiveFactor'] = [1, 0.72, 0.4]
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


def block(K, name, folder):
    m = next(m for m in K['modules'] if m['name'] == name)
    d = {**m, 'footprint': K['footprint']}
    clean()
    root = empty(name, (0, 0, 0))
    tris = levels(name, lambda n, k: si.block(d, n, props=False, lean=k > 0), NEAR, root)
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
    halves = [(-16, m['sides']), (16, m['postern'])] if m['cells'] == 2 else [(0, m['sides'])]
    for cx, sides in halves:
        for k, s in enumerate(sides):
            if m['cells'] == 2 and k % 2 and (cx > 0) != (k == 1):
                continue                                                  # the two halves share this side
            dx, dz = step[k]
            tag = '' if m['cells'] == 1 else '_gate' if cx < 0 else '_postern'
            empty(f'SOCKET_{SIDE[k]}_{s}{tag}', (cx + dx * 16, 0, dz * 16), -k * math.pi / 2, root)
            if s == 'road' and m['role'] not in ('base', 'landmark'):      # a parking space on the right of every road mouth
                n += 1
                empty(f'VEHICLE_{n}', (cx + dx * 9.5 - dz * 4.2, 0, dz * 9.5 + dx * 4.2), math.atan2(-dx, -dz), root)
    size = save(os.path.join(folder, f'{name}.glb'), '')
    v = np.concatenate([np.array([o.matrix_world @ c for c in map(lambda q: q.co, o.data.vertices)]) for o in root.children if o.name.endswith('_LOD0')])
    return dict(triangles=tris, collision=cols, bytes=size, low=v.min(0).round(2).tolist(), high=v.max(0).round(2).tolist())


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
    tris = levels('skyline', build, 12000, root)
    for o in [o for o in root.children if '_LOD' in o.name]:
        join(o)
    return dict(triangles=tris, collision=0, bytes=save(os.path.join(folder, 'skyline.glb'), ''))


def props(K, folder):
    out = {}
    for name, (does, build) in si.PROPS.items():
        clean()
        root = empty(name, (0, 0, 0))

        def make(n, k):
            m = si.Model()
            build(m)
            return m.objects(n)
        tris = levels(name, make, PROP, root)
        for o in [o for o in root.children if '_LOD' in o.name]:
            join(o)
        o = next(o for o in root.children if o.name.endswith('_LOD0'))
        v = np.array([c[:] for c in o.bound_box])
        lo, hi = v.min(0), v.max(0)
        foot = K['footprint'].get(name)
        surface = {'cannon': 'metal', 'genset': 'metal', 'supply_truck': 'metal', 'lpg': 'metal', 'street_lamp': 'metal', 'well': 'concrete', 'broken_wall': 'concrete', 'barrier': 'concrete', 'planter': 'concrete', 'jar': 'concrete'}.get(name, 'wood')
        s = []
        if name in ('fire_tree', 'street_lamp'):
            h, r = (3.4, 0.3) if name == 'fire_tree' else (3.8, 0.1)
            s = [dict(round=True, x=0, y=h / 2, z=0, hx=r, hy=h / 2, hz=r, yaw=0, rx=0, rz=0, surface=surface)]
        elif does != 'hangs' and name != 'potted_flowers':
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
        src = os.path.join(HERE, '..', 'textures', s, s)
        out = os.path.join(folder, 'textures', s)
        base = Image.open(f'{src}_basecolor.{"png" if s == si.LEAF else "jpg"}')
        alpha = base.getchannel('A') if base.mode == 'RGBA' else None
        a = np.asarray(base.convert('RGB').resize((1024, 1024), Image.LANCZOS), np.float32) / 255
        a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4) * GAIN[s]
        if s == si.COBBLE:                                         # dark puddles every two metres would show from the roofs: they keep their shine and lose most of the dark
            pool = np.asarray(Image.open(f'{src}_puddle_mask.jpg').convert('L').resize((1024, 1024), Image.LANCZOS), np.float32)[..., None] / 255
            dry = (a * (1 - pool)).sum((0, 1)) / (1 - pool).sum((0, 1))
            wet = (a * pool).sum((0, 1)) / pool.sum((0, 1))
            a = a * (1 + pool * (0.85 * dry / wet - 1))
        over = float((a > 1).mean())
        a = np.clip(a, 0, 1)
        a = np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)
        im = Image.fromarray((a * 255 + 0.5).astype(np.uint8))
        if alpha:
            im.putalpha(alpha.resize((1024, 1024), Image.LANCZOS))
        im.save(f'{out}_base.webp', quality=62 if s == si.GRASS else 80, method=6)
        if s != si.LEAF:
            Image.open(f'{src}_normal_gl.png').convert('RGB').resize((1024, 1024), Image.LANCZOS).save(f'{out}_normal.webp', quality=60 if s == si.GRASS else 76, method=6)
            Image.open(f'{src}_orm.jpg').convert('RGB').resize((1024, 1024), Image.LANCZOS).save(f'{out}_orm.webp', quality=50 if s == si.GRASS else 68, method=6)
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
        o = dict(name=m['name'], file=f'{m["name"]}.glb', role=m['role'], size_m=m['size'], sockets=dict(zip(SIDE, m['sides'])), triangles=f['triangles'], collision_shapes=f['collision'], bytes=f['bytes'])
        if 'postern' in m:
            o['sockets'], o['sockets_east_half'] = {**o['sockets'], 'E': 'path'}, {**dict(zip(SIDE, m['postern'])), 'W': 'path'}
            o['sockets_east_half']['E'] = 'wall'
        o['often'] = dict(weight=m['weight'], again='divide by 1 + 2 x times used already') if 'weight' in m else dict(exactly=1)
        if m['role'] == 'base':
            o['often'] = dict(exactly=1)
        o['props'] = at(m['props'], 'id', 'x', 'y', 'z', 'yaw')
        mods.append(o)
    colour = {}
    for m in K['modules']:
        for i in m['items']:
            n = i['material'].split('#')[0]
            c = colour.setdefault({'adobe': 'stone', 'stoneface': 'stone', 'plaster': 'walls', 'tile': 'roofs', 'wood': 'timber', 'concrete': 'trim', 'leaf': 'leaves', 'cloth': 'cloth', 'paint': 'paint', 'steel': 'iron', 'glow': 'lamps'}.get(n, ''), {})
            c[i['color'].lower()] = c.get(i['color'].lower(), 0) + 1
    out = dict(
        location=K['location'], name=K['name'], units='metres, Y up, north is -Z, yaw in radians, anticlockwise from above', cell_m=K['cell'], cells=[5, 5],
        textures=[dict(name=s, size=1024, tile_m=si.TILE[s], files=[f'textures/{s}_{k}.webp' for k in (('base',) if s == si.LEAF else ('base', 'normal', 'orm'))]) for s in SETS],
        modules=mods, pieces=[dict(name=n, file=f'{n}.glb', triangles=f['triangles'], collision_shapes=f['collision'], bytes=f['bytes']) for n, f in facts['pieces'].items()],
        props=[dict(name=n, file=f'props/{n}.glb', does=f['does'], size_m=f['size'], footprint_m=K['footprint'].get(n), triangles=f['triangles'], bytes=f['bytes']) for n, f in facts['props'].items()],
        vehicles=[dict(name=n, file=f'../../vehicles/{n}.glb', size_m=s) for n, s in (('jeepney', [2.0, 2.6, 6.0]), ('tricycle', [1.9, 1.9, 1.9]))],
        looks={t: dict(file=f'looks.json', sky=f'sky/{t}_sky.hdr', grade=f'sky/{t}.cube', sun_height=p['sky']['sun_height'], sun_from=p['sky']['sun_from'], fog=p.get('fog')) for t, p in looks['times'].items()},
        palette={k: [c for c, _ in sorted(v.items(), key=lambda x: -x[1])[:8]] for k, v in colour.items() if k}, checked_seeds=K['proven'],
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
    K = json.load(open(sys.argv[1]))
    folder = os.path.join(HERE, '..', 'stages', K['location'])
    what, facts = sys.argv[2], {}
    if what == 'pack':
        pack(K, folder, sys.argv[1])
    elif what == 'textures':
        textures(folder)
    elif what == 'props':
        facts = props(K, folder)
    elif what == 'pieces':
        facts = {n: piece(n, i, s, folder) for n, (i, s) in pieces(K).items()}
        facts['skyline'] = skyline(K['far'], folder)
    else:
        for name in (what.split(',') if what != 'blocks' else [m['name'] for m in K['modules']]):
            facts[name] = block(K, name, folder)
            print('KIT', name, json.dumps(facts[name]), flush=True)
    if facts:
        for n, f in facts.items():
            if what in ('props', 'pieces'):
                print('KIT', n, json.dumps(f))
        json.dump(facts, open(sys.argv[1].replace('.json', f'_{what}.json'), 'w'))
