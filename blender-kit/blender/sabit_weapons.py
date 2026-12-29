"""Weapon loader and finishes for the four SABIT guns. Procedural, scaled for parts a few millimetres wide.

    import sabit_weapons as sw
    root = sw.load("ar15")              # kestrel, ar15, volk, summit: muzzle towards +Y, Z up, metres
    sw.explode(root, 1.0)               # 0 = assembled, 1 = parts pulled apart

The slide, bolt, mag and trigger are separate empties under the root, ready to animate.
"""
import os

import bpy
from mathutils import Vector
from sabit_kit import ROOT, _material, erosion_group, lin

NAMES = {'kestrel': 'Kestrel 9', 'ar15': 'AR-15', 'volk': 'Volk', 'summit': 'Summit'}
# base colour, bare metal under it, metallic, roughness, wear, surface
FINISH = {
    'gunmetal': ('#454a50', '#a9afb4', 1.0, 0.30, 0.8, 'brushed'),
    'black': ('#1d2023', '#9aa0a4', 0.85, 0.44, 1.0, 'blasted'),
    'anodized': ('#30363c', '#a3a9ad', 0.85, 0.42, 1.0, 'blasted'),
    'bronze': ('#8a5a2f', '#c9b08c', 0.85, 0.40, 1.0, 'blasted'),
    'steel': ('#a9afb4', '#e0e3e5', 1.0, 0.24, 0.5, 'brushed'),
    'brass': ('#c8963c', '#f0d28a', 1.0, 0.22, 0.4, 'brushed'),
    'knurl': ('#33373b', '#b5babd', 0.95, 0.36, 1.2, 'knurled'),
    'polymer': ('#1c1e20', '#4b4e50', 0.0, 0.66, 0.8, 'stippled'),
    'tan': ('#9c8159', '#34353a', 0.0, 0.58, 1.1, 'blasted'),
    'accent': ('#ff7a12', '#ffb070', 0.1, 0.40, 0.5, 'blasted'),
}


def finish(name):
    """A worn gun finish: rubbed edges, holster scratches, dust in the recesses, erosion-noise grime."""
    old = bpy.data.materials.get(f'SABIT gun {name}')
    if old:
        return old
    if name in ('glass', 'reticle'):
        mat, g, b, _ = _material(f'SABIT gun {name}')
        for k, v in {'Base Color': (0.55, 0.75, 0.85, 1), 'Roughness': 0.02, 'IOR': 1.5, 'Transmission Weight': 0.96, 'Coat Weight': 1.0, 'Coat Tint': (0.6, 0.5, 1, 1)}.items():
            g.feed(b, k, v)
        return mat
    base, bare, metallic, rough, wear, surface = FINISH[name]
    mat, g, b, _ = _material(f'SABIT gun {name}')
    p = g.node('ShaderNodeTexCoord').outputs['Object']
    fine, broad = g.noise(p, 900.0, 4.0, 0.6), g.noise(p, 34.0, 7.0, 0.66)
    bev = g.node('ShaderNodeBevel', {'samples': 6}, Radius=0.0011).outputs[0]
    true = g.node('ShaderNodeNewGeometry').outputs['True Normal']
    edge = g.smooth(g.m('SUBTRACT', 1.0, g.v('DOT_PRODUCT', bev, true)), 0.012, 0.16)
    rub = g.m('ADD', g.m('MULTIPLY', edge, 0.70 * wear), g.m('MULTIPLY_ADD', broad, 0.55, g.m('MULTIPLY', fine, 0.2)))
    worn = g.smooth(rub, 0.56, 0.68)
    scr = g.node('ShaderNodeTexNoise', Vector=g.v('MULTIPLY', p, (1500, 70, 900)), Scale=1.0, Detail=2.0, Roughness=0.5).outputs[0]
    scratch = g.m('MULTIPLY', g.smooth(scr, 0.68, 0.73), g.smooth(broad, 0.42, 0.62))
    ao = g.node('ShaderNodeAmbientOcclusion', {'samples': 6}, Distance=0.006).outputs['AO']
    er = g.group(erosion_group(), Vector=p, Scale=42.0, Erosion=1.0, Gully_Frequency=2.4).outputs['Height']
    dust = g.m('MULTIPLY', g.smooth(ao, 0.75, 0.25), g.smooth(er, 0.62, 0.35))
    c = g.mix(lin(base), g.mix(lin(base), (0, 0, 0, 1), 0.4), g.smooth(broad, 0.4, 0.75))
    c = g.mix(c, lin(bare), g.m('MAXIMUM', g.m('MULTIPLY', worn, 0.9), g.m('MULTIPLY', scratch, 0.55)))
    c = g.mix(c, lin('#6f604c'), g.m('MULTIPLY', dust, 0.6))
    g.feed(b, 'Base Color', c)
    g.feed(b, 'Metallic', g.m('SUBTRACT', g.m('MAXIMUM', metallic, g.m('MULTIPLY', worn, 0.7)) if name == 'tan' else metallic, g.m('MULTIPLY', dust, 0.8), clamp=True))
    g.feed(b, 'Roughness', g.m('ADD', g.m('MULTIPLY_ADD', broad, 0.24, rough - 0.12), g.m('SUBTRACT', g.m('MULTIPLY', dust, 0.35), g.m('MULTIPLY', worn, 0.1)), clamp=True))
    if surface == 'stippled':
        v = g.node('ShaderNodeTexVoronoi', {'feature': 'F1'}, Vector=p, Scale=720.0, Randomness=0.35).outputs['Distance']
        height, depth = g.smooth(v, 0.55, 0.2), 0.00022
    elif surface == 'brushed':
        height, depth = g.node('ShaderNodeTexNoise', Vector=g.v('MULTIPLY', p, (2600, 90, 2600)), Scale=1.0, Detail=3.0).outputs[0], 0.00003
    else:
        height, depth = g.noise(p, 3200.0, 2.0), 0.00004 if surface == 'blasted' else 0.00008
    g.feed(b, 'Normal', g.node('ShaderNodeBump', Height=g.m('SUBTRACT', height, g.m('MULTIPLY', worn, 0.35)), Distance=depth, Strength=0.8).outputs[0])
    if name == 'accent':
        g.feed(b, 'Emission Color', lin('#ff6a00'))
        g.feed(b, 'Emission Strength', 0.25)
    return mat


def load(name):
    """Imports a gun, applies the finishes and returns its root empty."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'weapons', f'{name}.glb'))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        for s in getattr(o, 'material_slots', ()):
            if s.material:
                s.material = finish(s.material.name.split('.')[0])
    # glTF brings a stand-in material for each finish; drop the ones nothing uses now.
    for m in [m for m in bpy.data.materials if m.users == 0 and not m.name.startswith('SABIT')]:
        bpy.data.materials.remove(m)
    tops = [o for o in new if o.parent not in new]
    root = tops[0]
    if len(tops) > 1:
        root = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(root)
        for o in tops:
            o.parent = root
    root.name = f'SABIT {NAMES[name]}'
    return root


def parts(root):
    """Moving groups by name: body, slide, bolt, mag, trigger."""
    found = {}
    for o in root.children_recursive:
        key = o.name.split('.')[0]
        if key in ('body', 'slide', 'bolt', 'mag', 'trigger') and key not in found:
            found[key] = o
    return found


def explode(root, amount=1.0):
    """Pulls the moving parts away from the body. Offsets are in metres, in the gun's own space."""
    move = {'slide': (0, 0, 0.07), 'bolt': (0.0, -0.16, 0.09), 'mag': (0, 0, -0.10), 'trigger': (0, 0.0, -0.075)}
    p = parts(root)
    for k, o in p.items():
        if k in move:
            o.rotation_mode = o.rotation_mode
            v = Vector(move[k]) * amount
            o.location = o.parent.matrix_world.to_quaternion().inverted() @ (root.matrix_world.to_quaternion() @ v) if o.parent != root else v
    return p
