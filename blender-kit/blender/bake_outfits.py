"""Bakes a location's outfit onto the game's own fighter models (src/assets/fighters.glb), using their UVs as they are.

    blender -b -P bake_outfits.py -- enforcer intramuros [size]          (or: python bake_outfits.py enforcer intramuros)

Writes stages/<place>/characters/maps/<kind>_{base,team,normal,orm}.webp.
    colour = base + team x (the team's colour, linear)       base is sRGB, the other three are plain data
    orm    = ambient occlusion, roughness, metalness          normal is OpenGL (green up)
The low parts are held against the sculpt by POSE. No mesh, UV or joint is changed.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy                                                                # noqa: E402
import numpy as np                                                        # noqa: E402
from mathutils import Matrix                                              # noqa: E402

import sabit_outfits as so                                                # noqa: E402

GAME = os.path.join(HERE, '..', '..', 'src', 'assets', 'fighters.glb')


# where each game joint sits on the sculpt (left side, metres) and how far that limb is swung out (degrees)
POSE = {'torso': ((0, 0, 0.95), 0), 'head': ((0, 0, 1.51), 0), 'arm': ((0.231, 0, 1.430), 24.9), 'fore': ((0.350, 0, 1.166), 24.9),
        'leg': ((0.111, 0, 0.970), 0), 'shin': ((0.111, 0, 0.510), 0)}
JOINTS = ['torso', 'head'] + [a + b for a in ('arm', 'fore', 'leg', 'shin') for b in 'LR']


def pose(joint):
    side = -1 if joint.endswith('R') else 1
    at, swing = POSE.get(joint) or POSE[joint[:-1]]
    return Matrix.Translation((at[0] * side, at[1], at[2])) @ Matrix.Rotation(math.radians(-swing * side), 4, 'Y') @ Matrix.Rotation(math.pi, 4, 'Z')


def low_model(kind):
    """The game's ten parts, posed on the sculpt and joined."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=GAME)
    parts = []
    for o in set(bpy.data.objects) - before:
        joint = o.name[len(kind) + 1:] if o.name.startswith(kind + '_') else ''
        if o.type == 'MESH' and joint in JOINTS:
            o.parent = None
            o.matrix_world = pose(joint)
            parts.append(o)
        else:
            o.hide_render = o.hide_viewport = True
    assert len(parts) == len(JOINTS), 'fighters.glb has other parts than expected'
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    low = bpy.context.view_layer.objects.active
    low.name = f'{kind} game model'
    return low


def grow(a, hit, steps=24):
    """Spreads colours past the edges of the UV islands."""
    a, hit = a.copy(), hit.copy()
    for _ in range(steps):
        total, n = np.zeros_like(a), np.zeros(hit.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            h = np.roll(hit, (dy, dx), (0, 1))
            total += np.roll(a, (dy, dx), (0, 1)) * h[..., None]
            n += h
        new = ~hit & (n > 0)
        a[new] = total[new] / n[new][:, None]
        hit |= new
    a[~hit] = a[hit].mean(0)
    return a


def bake(kind, place='intramuros', size=2048, out=None):
    out = out or os.path.join(HERE, '..', 'stages', place, 'characters', 'maps')
    os.makedirs(out, exist_ok=True)
    root = so.sculpt(kind)
    mats = {m.name: m for m in so.dress(root, place, '#000000').values()}.values()
    high = [o for o in root.children_recursive if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in high:
        o.select_set(True)
    bpy.context.view_layer.objects.active = high[0]
    bpy.ops.object.join()                                                 # one piece bakes many times faster than thirty
    high = [bpy.context.view_layer.objects.active]
    low = low_model(kind)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.use_denoising = False
    target = bpy.data.materials.new('bake target')
    target.use_nodes = True
    slot = target.node_tree.nodes.new('ShaderNodeTexImage')
    target.node_tree.nodes.active = slot
    low.data.materials.clear()
    low.data.materials.append(target)
    for p in low.data.polygons:
        p.material_index = 0
    wires = {}
    for m in mats:
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        o = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        shine = o.inputs['Surface'].links[0].from_socket
        em = nt.nodes.new('ShaderNodeEmission')
        ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
        ao.inputs['Distance'].default_value, ao.samples = 0.12, 8
        mix = nt.nodes.new('ShaderNodeCombineColor')

        def feed(src, dst, nt=nt):
            if src.links:
                nt.links.new(src.links[0].from_socket, dst)
            elif dst.type == 'RGBA':
                dst.default_value = src.default_value
            else:
                dst.default_value = src.default_value
        nt.links.new(ao.outputs['AO'], mix.inputs[0])
        feed(b.inputs['Roughness'], mix.inputs[1])
        feed(b.inputs['Metallic'], mix.inputs[2])
        wires[m.name] = (nt, b, o, em, mix, shine, feed)

    def show(what):
        for nt, b, o, em, mix, shine, feed in wires.values():
            for link in list(em.inputs['Color'].links):
                nt.links.remove(link)
            if what == 'colour':
                feed(b.inputs['Base Color'], em.inputs['Color'])
            elif what == 'orm':
                nt.links.new(mix.outputs[0], em.inputs['Color'])
            nt.links.new(shine if what == 'normal' else em.outputs[0], o.inputs['Surface'])

    def run(name, kind_, samples):
        img = bpy.data.images.new(name, size, size, alpha=True, float_buffer=True)
        img.colorspace_settings.name = 'Non-Color'
        whole = None
        for reach, ray in ((0.010, 0.024), (0.026, 0.060)):               # a second, longer look for what the first missed
            img.generated_color = (0, 0, 0, 0)
            img.pixels.foreach_set(np.zeros(size * size * 4, np.float32))
            slot.image = img
            sc.cycles.samples = samples if whole is None else 1
            bpy.ops.object.select_all(action='DESELECT')
            for o in high:
                o.select_set(True)
            low.select_set(True)
            bpy.context.view_layer.objects.active = low
            bpy.ops.object.bake(type=kind_, use_selected_to_active=True, cage_extrusion=reach, max_ray_distance=ray, margin=0, use_clear=False)
            a = np.empty(size * size * 4, np.float32)
            img.pixels.foreach_get(a)
            a = a.reshape(size, size, 4)
            got = a[..., 3] > 0.5
            if whole is None:
                whole, hit = a[..., :3].copy(), got
            else:
                late = got & ~hit
                whole[late] = a[..., :3][late]
                hit = hit | got
            print('BAKE', kind, name, reach, round(float(got.mean()), 4), flush=True)
        return whole, hit

    def paint(hex_):
        for nt, *_ in wires.values():
            n = nt.nodes.get('Team colour')
            if n:
                n.outputs[0].default_value = so.lin(hex_)

    def store(name, a, srgb=False, quality=92):
        a = np.clip(a, 0, 1).copy()
        if kind == 'marksman':                                             # five cape triangles have all their UVs on the corner (0, 0)
            q, c = lambda f: int(f * size), size // 51
            cape = a[q(0.02):q(0.13), q(0.05):q(0.11)].reshape(-1, 3)
            bins = np.minimum((cape.mean(1) ** 0.45 * 7).astype(int), 6)         # the commonest shade is the plain cloth, not its print
            plain = cape[bins == np.bincount(bins).argmax()].mean(0)
            fill = {'team': 0.0, 'normal': (0.5, 0.5, 1.0), 'orm': (1.0, 0.92, 0.0)}.get(name, plain)      # matte: flat triangles glare
            e = size // 256                                                # a lookup at exactly (0, 0) blends all four corners
            a[:c, :c] = a[:e, -e:] = a[-e:, :e] = a[-e:, -e:] = fill
        if srgb:
            a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.maximum(a, 1e-9) ** (1 / 2.4) - 0.055)
        img = bpy.data.images.new('save', size, size, alpha=False)
        img.colorspace_settings.name = 'Non-Color'
        img.pixels.foreach_set(np.concatenate([a, np.ones((size, size, 1), np.float32)], -1).astype(np.float32).ravel())
        img.filepath_raw = os.path.join(out, f'{kind}_{name}.webp')
        img.file_format = 'WEBP'
        img.save(quality=quality)

    show('colour')
    black, hit = run('base', 'EMIT', 4)
    paint('#ffffff')
    white, hit2 = run('team', 'EMIT', 4)
    store('base', grow(black, hit), True)
    store('team', np.repeat(grow(np.clip(white - black, 0, 1), hit).mean(-1, keepdims=True), 3, -1))
    show('orm')
    a, h = run('orm', 'EMIT', 8)
    store('orm', grow(a, h))
    show('normal')
    a, h = run('normal', 'NORMAL', 4)
    n = grow(a, h) * 2 - 1
    n = np.where(n[..., 2:] < -0.3, -n, n)                                # the ray met the inner side of a thin part
    n[..., 2] = np.maximum(n[..., 2], 0.05)
    store('normal', n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6) * 0.5 + 0.5, quality=96)
    return low


if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bake(a[0], a[1] if len(a) > 1 else 'intramuros', int(a[2]) if len(a) > 2 else 2048)
