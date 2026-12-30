"""SABIT blasts: simulated fire, wrecked vehicles, flying debris, shock ring, water ripple and scorch.

    import sabit_blast as sb
    car = sb.vehicle("jeepney")                       # or sb.train(cars=2)
    sb.explosion("vehicle", (0, 0, 0), start=10, target=car)
    sb.explosion("grenade", (6, 0, 0), start=60)

One call keys everything on the timeline at 24 frames a second. Use Cycles. Pieces are visual only.
"""
import json
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import sabit_gear as sg
import sabit_kit as sk

FX = os.path.join(sk.ROOT, 'effects')
KINDS = {
    # frames in the volume sequence, light watts and height, debris throw in m/s, scorch size in metres
    'vehicle': dict(frames=72, watts=60000, height=3.2, throw=18.0, scorch=9.0, reach=26.0, sparks=130),
    'train': dict(frames=80, watts=110000, height=4.5, throw=20.0, scorch=0.0, reach=36.0, sparks=220),
    'grenade': dict(frames=48, watts=9000, height=0.8, throw=9.0, scorch=2.6, reach=11.0, sparks=110),
    # Simulated beside a house: the wall stands on the +Y side, 3.2 m and 1.9 m from the middle, and gives off lime dust.
    'truck': dict(frames=96, watts=60000, height=3.2, throw=17.0, scorch=8.0, reach=17.0, front=14, vapour=0.8, sparks=130, wall=3.2, big=0.32, settle=(0.45, 0.66), box=(8.2, 7.1, 17.2), dust=('#d8cfbd', '#f1eada')),
    'genset': dict(frames=76, watts=26000, height=1.7, throw=11.0, scorch=4.2, reach=11.0, front=12, vapour=0.8, sparks=90, wall=1.9, big=0.9, hold=0.25, settle=(0.40, 0.66), box=(5.3, 4.6, 9.6), core=((-0.72, -0.26, 0.4), (0.70, 0.26, 1.12)), dust=('#d8cfbd', '#f1eada')),
}
# The same two fires with the dust of another place. `like` names the simulation they use.
KINDS['van'] = dict(KINDS['truck'], like='truck', dust=('#d9d0c0', '#efe7d8'))              # Vigan: peeling whitewash
KINDS['kiln'] = dict(KINDS['genset'], like='genset', core=None, big=0.6, scorch=3.6, dust=('#cf977b', '#e3ae90'))   # Vigan: red brick dust
KINDS['lorry'] = dict(KINDS['truck'], like='truck', scorch=6.5, hold=0.3, big=0.5, core=((-2.8, -0.3, 0.4), (2.75, 0.3, 2.4)), dust=('#8f9699', '#c9d0d3'))                     # Binondo: wet steam off the street
KINDS['coach'] = dict(KINDS['truck'], like='truck', hold=0.3, big=0.5, core=((-4.9, -0.3, 0.5), (4.9, 0.3, 2.5)), dust=('#7d7872', '#a39c93'))                    # Abo: ash off the street and the roofs
KINDS['tanker'] = dict(KINDS['truck'], like='truck', throw=20.0, hold=0.22, big=0.5, core=((-3.4, -0.4, 1.3), (3.4, 0.4, 2.5)), dust=('#7d7872', '#a39c93'))
KINDS['barge'] = dict(KINDS['vehicle'], like='vehicle', scorch=0.0, throw=15.0, hold=0.3, dust=('#8b9596', '#c4cccd'))      # Binondo: spray and steam off the canal
LIKE = {'truck': 'vehicle', 'genset': 'vehicle', 'van': 'vehicle', 'kiln': 'vehicle', 'lorry': 'vehicle', 'barge': 'vehicle', 'coach': 'vehicle', 'tanker': 'vehicle'}         # which fire a new kind is lit like


# ------------------------------------------------------------------ fire and smoke
def fire_material(kind='vehicle', detail=0.6):
    """Soot and flame for the simulated grids. detail adds a fine octave for close shots; 0 renders fastest."""
    name = f'SABIT fire {kind}'
    fine = {'genset': 7.5, 'kiln': 7.5}.get(kind)
    dusty, box = KINDS[kind].get('dust'), KINDS[kind].get('box')
    kind = LIKE.get(kind, kind)
    old = bpy.data.materials.get(name)
    if old:
        return old
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    g = sk.Graph(mat.node_tree)
    at = lambda n: g.node('ShaderNodeAttribute', {'attribute_name': n}).outputs['Fac']
    left = g.node('ShaderNodeAttribute', {'attribute_name': 'left', 'attribute_type': 'OBJECT'}).outputs['Fac']      # 1, less as it clears
    d, t, dust = at('density'), at('temperature'), at('dust')
    whole = g.m('ADD', d, dust)
    cut, hot = whole, t                        # erosion noise is already carved into the grids
    if detail:                                 # one cheap octave for close shots
        p = g.node('ShaderNodeTexCoord').outputs['Object']
        n = g.noise(p, fine or {'vehicle': 5.0, 'train': 4.0, 'grenade': 14.0}[kind], 2.0, 0.6)
        cut = g.m('MULTIPLY', whole, g.smooth(n, 0.15, 0.75, 1.0 - 0.75 * detail, 1.0 + 0.6 * detail))
    if box:                                    # thin out before the end of the simulated space, or it shows a flat side
        q = g.node('ShaderNodeTexCoord').outputs['Object']
        s = g.node('ShaderNodeSeparateXYZ', Vector=q).outputs
        near = g.m('MINIMUM', g.m('MINIMUM', g.m('SUBTRACT', box[0], g.m('ABSOLUTE', s[0])), g.m('SUBTRACT', box[1], g.m('ABSOLUTE', s[1]))), g.m('SUBTRACT', box[2], s[2]))
        near = g.m('MULTIPLY_ADD', g.noise(q, 6.0 / box[0], 4.0, 0.6), 0.42 * box[0], g.m('SUBTRACT', near, 0.21 * box[0]))
        cut = g.m('MULTIPLY', cut, g.smooth(near, 0.0, 0.20 * box[0]))
    flame = g.m('POWER', g.smooth(g.m('MULTIPLY', hot, g.smooth(n, 0.2, 0.7, 0.72, 1.12)) if detail else hot, 0.10, 1.3), 2.2)
    kelvin = g.m('MULTIPLY_ADD', hot, 820.0, 1180.0)
    soot = g.mix(sk.lin('#8d837a'), sk.lin(dusty[1] if dusty else '#c9b79e'), g.m('DIVIDE', dust, g.m('ADD', whole, 0.001), clamp=True))
    k = {'vehicle': 15.0, 'train': 11.0, 'grenade': 16.0}[kind]
    vol = g.node('ShaderNodeVolumePrincipled', Color=soot, Density=g.m('MULTIPLY', g.m('MULTIPLY', cut, left), k), Anisotropy=0.25,
                 Emission_Strength=g.m('MULTIPLY', flame, {'vehicle': 11.0, 'train': 7.5, 'grenade': 45.0}[kind]),
                 Emission_Color=g.node('ShaderNodeBlackbody', Temperature=kelvin).outputs[0])
    for i in vol.inputs:                       # we read the grids ourselves
        if i.name in ('Density Attribute', 'Temperature Attribute', 'Color Attribute'):
            i.default_value = ''
    mat.node_tree.links.new(vol.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Volume'])
    return mat


def fire(kind='vehicle', location=(0, 0, 0), start=1, folder=None, light=True):
    """Loads the simulated volume sequence and keys a flickering light inside it."""
    folder = folder or os.path.join(FX, 'vdb', KINDS[kind].get('like', kind))
    files = sorted(f for f in os.listdir(folder) if f.endswith('.vdb'))
    vol = bpy.data.volumes.new(f'SABIT fire {kind}')
    vol.filepath = os.path.join(folder, files[0])
    vol.is_sequence = True
    vol.frame_start, vol.frame_duration, vol.frame_offset, vol.sequence_mode = int(start), len(files), int(files[0][:4]) - 1, 'CLIP'
    vol.materials.append(fire_material(kind))
    ob = bpy.data.objects.new(vol.name, vol)
    ob.location = location
    ob['left'] = 1.0
    if KINDS[kind].get('dust'):                # the dust settles before the sequence ends
        n = len(files)
        a, z = KINDS[kind].get('settle', (0.60, 0.80))
        for f, v in ((start + n * a, 1.0), (start + n * z, 0.35 if z > 0.7 else 0.15), (start + n - 1, 0.05)):
            ob['left'] = v
            ob.keyframe_insert('["left"]', frame=round(f))
    bpy.context.scene.collection.objects.link(ob)
    if light:
        K = KINDS[kind]
        lamp = bpy.data.lights.new(f'SABIT blast light {kind}', 'POINT')
        lamp.color, lamp.shadow_soft_size = (1.0, 0.46, 0.14), K['height'] * 0.45
        lo = bpy.data.objects.new(lamp.name, lamp)
        lo.location = Vector(location) + Vector((0, 0, K['height']))
        bpy.context.scene.collection.objects.link(lo)
        rng = np.random.default_rng(3)
        n = len(files)
        for f in range(-1, n, 1 if n < 60 else 2):
            s = f / n
            e = 0 if f < 0 else (min(1, (f + 1) / 3) * math.exp(-max(0, s - 0.08) * (5.5 if kind != 'grenade' else 16)) + (0.07 if kind != 'grenade' else 0)) * rng.uniform(0.82, 1.1)
            if K.get('dust'):
                e *= max(0.0, 1 - 1.25 * s) ** 2
            lamp.energy = K['watts'] * e
            lamp.keyframe_insert('energy', frame=start + f)
    return ob


# ------------------------------------------------------------------ vehicle materials that can burn
def _burnable(name, base=None, **kw):
    """A material with a burnt twin, blended by the 'burn' value on each object (0 clean, 1 burnt out)."""
    key = f'SABIT burn {name}'
    old = bpy.data.materials.get(key)
    if old:
        return old
    mat, g, b, _ = sk._material(key)
    p = g.node('ShaderNodeTexCoord').outputs['Object']
    burn = g.node('ShaderNodeAttribute', {'attribute_name': 'burn', 'attribute_type': 'OBJECT'}).outputs['Fac']
    vcol = g.node('ShaderNodeVertexColor', {'layer_name': kw.get('layer', 'Color')}).outputs[0]

    def tex(s, m, ext, color=False, scale=1.0):
        tile = json.load(open(os.path.join(sk.TEX, s, f'{s}_info.json')))['tile_m']
        return g.node('ShaderNodeTexImage', {'image': sk._image(s, m, ext, color), 'projection': 'BOX', 'projection_blend': 0.25}, Vector=g.v('SCALE', p, scale=scale / tile)).outputs[0]

    rough, metal, coat, trans, emit = (kw.get(k, d) for k, d in (('rough', 0.5), ('metal', 0.0), ('coat', 0.0), ('trans', 0.0), ('emit', 0.0)))
    if kw.get('set'):
        s = kw['set']
        c = g.mix(tex(s, 'basecolor', 'jpg', True), tex(s, 'ao', 'jpg'), 0.6, 'MULTIPLY')
        rough, metal = tex(s, 'roughness', 'jpg'), tex(s, 'metallic', 'jpg')
        height = tex(s, 'height', 'png')
        dist = json.load(open(os.path.join(sk.TEX, s, f'{s}_info.json')))['height_m']
    else:
        if kw.get('image'):
            c = g.node('ShaderNodeTexImage', {'image': kw['image']}, Vector=g.node('ShaderNodeTexCoord').outputs['UV']).outputs[0]
        else:
            c = sk.lin(base) if base else vcol
        er = g.group(sk.erosion_group(), Vector=g.v('MULTIPLY', p, (1, 1, 0.3)), Scale=1.6, Erosion=1.0, Gully_Frequency=2.4).outputs['Height']
        c = g.mix(c, (0.35, 0.29, 0.22, 1), g.m('MULTIPLY', g.smooth(er, 0.6, 0.3), kw.get('grime', 0.5)), 'MULTIPLY')
        rough = g.m('MULTIPLY_ADD', g.noise(p, 5.0, 8.0, 0.65), 0.4, rough - 0.18, True)
        height, dist = g.noise(p, 60.0, 5.0), 0.0015
    # flame front: burns through in patches, hottest edge glows while 'heat' is up
    heat = g.node('ShaderNodeAttribute', {'attribute_name': 'heat', 'attribute_type': 'OBJECT'}).outputs['Fac']
    n = g.noise(p, 1.7, 8.0, 0.62)
    front = g.smooth(g.m('SUBTRACT', g.m('MULTIPLY_ADD', burn, 1.35, -0.18), n), -0.05, 0.07)
    bb = tex('burnt_panel', 'basecolor', 'jpg', True, 1.0)
    dark = kw.get('dark', 0.55)
    bb = g.mix(bb, (0.012, 0.011, 0.010, 1), dark)
    g.feed(b, 'Base Color', g.mix(c, bb, front))
    lerp = lambda x, y: g.m('ADD', g.m('MULTIPLY', x, g.m('SUBTRACT', 1.0, front)), g.m('MULTIPLY', y, front))
    g.feed(b, 'Roughness', lerp(rough, tex('burnt_panel', 'roughness', 'jpg')))
    g.feed(b, 'Metallic', lerp(metal, tex('burnt_panel', 'metallic', 'jpg')))
    if coat:
        g.feed(b, 'Coat Weight', lerp(coat, 0.0))
        g.feed(b, 'Coat Roughness', 0.06)
    if trans:
        g.feed(b, 'Transmission Weight', lerp(trans, 0.0))
    ember = g.m('MULTIPLY', g.m('MULTIPLY', g.smooth(g.noise(p, 14.0, 8.0, 0.75), 0.56, 0.74), g.smooth(g.noise(p, 1.3, 3.0), 0.50, 0.68)), g.m('MULTIPLY', front, heat))
    if kw.get('gone'):                         # cloth and canvas burn away
        g.feed(b, 'Alpha', g.m('SUBTRACT', 1.0, g.smooth(g.m('SUBTRACT', g.m('MULTIPLY_ADD', burn, 1.5, -0.42), g.noise(p, 2.4, 8.0, 0.62)), -0.02, 0.02)))
    if emit:
        g.feed(b, 'Emission Color', g.mix(c, (1.0, 0.16, 0.02, 1), front))
        g.feed(b, 'Emission Strength', g.m('ADD', g.m('MULTIPLY', ember, 14.0), g.m('MULTIPLY', emit, g.m('SUBTRACT', 1.0, front))))
    else:
        g.feed(b, 'Emission Color', (1.0, 0.16, 0.02, 1))
        g.feed(b, 'Emission Strength', g.m('MULTIPLY', ember, 14.0))
    hh = lerp(height, tex('burnt_panel', 'height', 'png'))
    g.feed(b, 'Normal', g.node('ShaderNodeBump', Height=hh, Distance=dist if not kw.get('set') else dist, Strength=0.8).outputs[0])
    return mat


LOOK = {
    'autoPaint': dict(rough=0.4, coat=0.8), 'paint': dict(rough=0.55), 'chrome': dict(rough=0.22, metal=1.0, grime=0.3), 'steel': dict(rough=0.4, metal=0.8),
    'rubber': dict(rough=0.75, dark=0.85), 'cloth': dict(rough=0.9, dark=0.85), 'vinyl': dict(rough=0.5, dark=0.85), 'glass': dict(rough=0.12, trans=0.92, grime=0.1, dark=0.8),
    'darkGlass': dict(rough=0.15, grime=0.1, dark=0.8), 'glow': dict(rough=0.5, emit=1.6, grime=0.0), 'wood': dict(rough=0.75, dark=0.8),
}


def vehicle(name='jeepney'):
    """Imports a vehicle from vehicles/ with materials that can burn. Origin on the road, nose along -X."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(sk.ROOT, 'vehicles', f'{name}.glb'))
    new = [o for o in bpy.data.objects if o not in before]
    root = next(o for o in new if o.parent not in new)
    for o in new:
        for s in getattr(o, 'material_slots', ()):
            k = s.material.name.split('.')[0] if s.material else ''
            if k in LOOK:
                s.material = _burnable(k, **LOOK[k])
            elif k:                                          # hand-painted panels and route boards
                pic = next((n.image for n in s.material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image), None)
                if pic:
                    s.material = _burnable(f'{name} {s.material.name}', image=pic, rough=0.38, coat=0.6, grime=0.35)
    root.name = f'SABIT {name}'
    return root


# ------------------------------------------------------------------ the train
def train(cars=2, driver_end=True):
    """LRT cars built panel by panel, so a blast can peel them. 15.4 m each, along X, wheels at Z = 0."""
    root = sg._root('SABIT train')
    L, W, FLOOR, TOP = 15.4, 1.36, 1.02, 3.62
    shell = _burnable('train shell', set='train_shell', dark=0.45)
    M = {'shell': shell, 'white': _burnable('train white', '#d5d8d8', rough=0.42, coat=0.4), 'purple': _burnable('train purple', '#5b2d91', rough=0.4, coat=0.5),
         'yellow': _burnable('train yellow', '#e2a816', rough=0.42, coat=0.4), 'door': _burnable('train door', '#aab0b4', rough=0.34, metal=0.7),
         'glass': _burnable('train glass', '#27343a', rough=0.08, trans=0.55, grime=0.1, dark=0.8), 'dark': _burnable('train dark', '#1c1f21', rough=0.6),
         'under': _burnable('train under', '#33363a', rough=0.62, metal=0.6), 'wheel': _burnable('train wheel', '#6d7275', rough=0.35, metal=1.0),
         'seat': _burnable('train seat', '#3b6aa8', rough=0.5, dark=0.85), 'lamp': _burnable('train lamp', '#fff1d0', rough=0.3, emit=9.0, grime=0.0), 'cabin': _burnable('train cabin light', '#ffe3b0', rough=0.4, emit=5.0, grime=0.0),
         'rubber': _burnable('train rubber', '#121314', rough=0.8, dark=0.85)}

    def B(n, size, at, m, bevel=0.012, cx=0.0, **k):
        o = sg.box(n, size, (at[0] + cx, at[1], at[2]), M[m], root, bevel, **k)
        o.modifiers[0].segments = 2
        return o
    for c in range(cars):
        x0 = (c - (cars - 1) / 2) * (L + 0.9)
        P = lambda n, s, at, m, b=0.012, **k: B(n, s, at, m, b, x0, **k)
        doors = [-L / 2 + 2.3 + i * 3.6 for i in range(4)]
        P('floor', (L - 0.1, 2.6, 0.16), (0, 0, FLOOR), 'dark')
        for s in (-1, 1):
            y = s * W
            edges = [-L / 2] + [d + o for d in doors for o in (-0.78, 0.78)] + [L / 2]
            for i in range(0, len(edges), 2):                # wall bays between the doors
                a, b = edges[i], edges[i + 1]
                m, w = (a + b) / 2, b - a - 0.012
                P('sill', (w, 0.05, 0.62), (m, y, FLOOR + 0.28), 'shell', 0.006)
                P('stripe', (w, 0.056, 0.20), (m, y, FLOOR + 0.70), 'purple', 0.006)
                P('stripe', (w, 0.056, 0.055), (m, y, FLOOR + 0.835), 'yellow', 0.004)
                P('upper', (w, 0.05, 0.34), (m, y, TOP - 0.35), 'white', 0.006)
                for o in (a + 0.09, b - 0.09):
                    P('post', (0.18, 0.05, 1.10), (o, y, FLOOR + 1.42), 'white', 0.01)
                if w > 0.7:
                    P('window', (w - 0.38, 0.016, 1.02), (m, y - s * 0.004, FLOOR + 1.42), 'glass', 0.004)
                    for z in (FLOOR + 0.885, FLOOR + 1.955):
                        P('seal', (w - 0.34, 0.030, 0.035), (m, y + s * 0.012, z), 'rubber', 0.006)
                    P('transom', (w - 0.38, 0.022, 0.028), (m, y + s * 0.008, FLOOR + 1.62), 'dark', 0.004)
                    P('seat', (w - 0.2, 0.44, 0.08), (m, s * (W - 0.28), FLOOR + 0.48), 'seat', 0.03)
                    P('seat back', (w - 0.2, 0.07, 0.42), (m, s * (W - 0.08), FLOOR + 0.70), 'seat', 0.03)
            for d in doors:
                for o in (-0.385, 0.385):
                    dx = d + o
                    P('door low', (0.755, 0.038, 1.02), (dx, y + s * 0.012, FLOOR + 0.52), 'door', 0.01)
                    P('door top', (0.755, 0.038, 0.20), (dx, y + s * 0.012, FLOOR + 2.06), 'door', 0.01)
                    for e in (-0.30, 0.30):
                        P('door rail', (0.155, 0.038, 0.94), (dx + e, y + s * 0.012, FLOOR + 1.49), 'door', 0.01)
                    P('door glass', (0.46, 0.014, 0.94), (dx, y + s * 0.012, FLOOR + 1.49), 'glass', 0.004)
                P('door gap', (0.018, 0.046, 2.12), (d, y + s * 0.012, FLOOR + 1.10), 'rubber', 0.003)
                P('header', (1.55, 0.07, 0.12), (d, y, TOP - 0.24), 'dark', 0.01)
            for z in (0.0, 0.055):                           # rounded cant rail
                P('cant', (L - 0.04, 0.10, 0.075), (0, s * (W - 0.05 - z), TOP - 0.13 + z), 'white', 0.03)
            P('rain gutter', (L - 0.06, 0.03, 0.03), (0, s * (W + 0.018), TOP - 0.17), 'door', 0.006)
            P('handrail', (L - 1.2, 0.03, 0.03), (0, s * 0.55, TOP - 0.42), 'wheel', 0.012)
            P('cabin light', (L - 1.6, 0.16, 0.02), (0, s * 0.72, TOP - 0.12), 'cabin', 0.004)
        for i in range(7):                                   # roof in sheets
            w = L / 7
            P('roof', (w - 0.02, 2.36, 0.045), (-L / 2 + w * (i + 0.5), 0, TOP), 'shell', 0.01)
            P('roof rib', (0.05, 2.40, 0.03), (-L / 2 + w * i + 0.03, 0, TOP + 0.03), 'door', 0.008)
        for x in (-4.3, 4.3):                                # air conditioners
            P('ac', (3.0, 1.66, 0.30), (x, 0, TOP + 0.19), 'white', 0.05)
            for e in (-0.8, 0, 0.8):
                fan = sg.lathe('ac fan', [(0.02, 0.0), (0.30, 0.0), (0.33, 0.012), (0.33, 0.028), (0.29, 0.03), (0.28, 0.012), (0.02, 0.012)], M['dark'], root, 'Z', 40, (x0 + x + e, 0, TOP + 0.335))
                for b in range(5):
                    P('blade', (0.24, 0.07, 0.008), (x + e + 0.14 * math.cos(b * 1.2566), 0.14 * math.sin(b * 1.2566), TOP + 0.355), 'under', 0.002, rot=Matrix.Rotation(b * 1.2566, 3, 'Z') @ Matrix.Rotation(0.5, 3, 'X'))
            for k in range(8):
                for s in (-1, 1):
                    P('ac slot', (0.26, 0.012, 0.13), (x - 1.25 + k * 0.357, s * 0.832, TOP + 0.19), 'dark', 0.004)
        if c == 0:                                           # pantograph
            for s in (-1, 1):
                P('arm', (1.45, 0.045, 0.045), (0.32, s * 0.36, TOP + 0.42), 'under', 0.01, rot=Matrix.Rotation(math.radians(-24), 3, 'Y'))
                P('arm', (1.35, 0.035, 0.035), (0.36, s * 0.28, TOP + 1.00), 'under', 0.01, rot=Matrix.Rotation(math.radians(24), 3, 'Y'))
                sg.lathe('insulator', [(0.02, 0), (0.05, 0.0), (0.03, 0.03), (0.055, 0.05), (0.03, 0.08), (0.055, 0.10), (0.03, 0.13), (0.03, 0.16)], M['seat'], root, 'Z', 24, (x0 - 0.45, s * 0.5, TOP + 0.02))
            P('shoe', (0.10, 1.70, 0.045), (-0.20, 0, TOP + 1.28), 'wheel', 0.015)
            P('shoe', (0.10, 1.70, 0.045), (-0.48, 0, TOP + 1.28), 'wheel', 0.015)
        P('solebar', (L - 0.2, 0.14, 0.24), (0, 1.22, FLOOR - 0.18), 'under')
        P('solebar', (L - 0.2, 0.14, 0.24), (0, -1.22, FLOOR - 0.18), 'under')
        for x, w in ((-1.9, 1.5), (0.1, 1.9), (2.1, 1.3)):
            P('equipment', (w, 2.1, 0.44), (x, 0, FLOOR - 0.36), 'under', 0.03)
            for k in range(6):
                P('grille', (w * 0.7, 0.02, 0.022), (x, 1.06, FLOOR - 0.24 - k * 0.045), 'dark', 0.003)
        for bx in (-5.2, 5.2):                               # bogies
            for s in (-1, 1):
                P('bogie side', (2.7, 0.14, 0.22), (bx, s * 0.98, 0.52), 'under', 0.04)
                for wx in (-0.95, 0.95):
                    P('axle box', (0.30, 0.18, 0.30), (bx + wx, s * 0.99, 0.43), 'under', 0.04)
                    sg.lathe('wheel', [(0.05, -0.065), (0.40, -0.065), (0.425, -0.055), (0.425, -0.035), (0.395, -0.03), (0.385, 0.06), (0.34, 0.065), (0.30, 0.035), (0.13, 0.03), (0.12, 0.07), (0.05, 0.07)][::1],
                             M['wheel'], root, 'Y', 56, (x0 + bx + wx, s * 0.74, 0.40)).data.transform(Matrix.Translation((0, 0, 0)))
                sg.lathe('air spring', [(0.10, 0.0), (0.24, 0.0), (0.27, 0.05), (0.24, 0.10), (0.27, 0.15), (0.24, 0.20), (0.10, 0.20)], M['rubber'], root, 'Z', 40, (x0 + bx, s * 0.98, 0.64))
            for wx in (-0.95, 0.95):
                sg.lathe('axle', [(0.07, -0.95), (0.07, 0.95)], M['wheel'], root, 'Y', 24, (x0 + bx + wx, 0, 0.40))
            P('bolster', (0.5, 1.9, 0.18), (bx, 0, 0.62), 'under', 0.03)
        for e in (-1, 1):
            x = e * (L / 2)
            front = driver_end and ((e > 0 and c == cars - 1) or (e < 0 and c == 0))
            if front:                                        # raked cab
                rk = Matrix.Rotation(math.radians(-e * 9), 3, 'Y')
                P('cab low', (0.10, 2.66, 0.86), (x + e * 0.05, 0, FLOOR + 0.36), 'purple', 0.04)
                P('cab band', (0.11, 2.68, 0.09), (x + e * 0.055, 0, FLOOR + 0.84), 'yellow', 0.02)
                P('windshield', (0.03, 2.36, 1.22), (x - e * 0.02, 0, FLOOR + 1.52), 'glass', 0.01, rot=rk)
                P('cab brow', (0.16, 2.60, 0.34), (x - e * 0.12, 0, TOP - 0.22), 'white', 0.05)
                P('sign', (0.05, 1.20, 0.20), (x - e * 0.02, 0, TOP - 0.23), 'cabin', 0.01)
                for s in (-1, 1):
                    P('pillar', (0.09, 0.16, 1.28), (x - e * 0.02, s * 1.24, FLOOR + 1.50), 'white', 0.03, rot=rk)
                    sg.lathe('headlamp', [(0.01, 0.0), (0.095, 0.0), (0.11, 0.012), (0.11, 0.03), (0.01, 0.03)], M['lamp'], root, 'X', 40, (x0 + x + e * (0.105 if e > 0 else 0.13), s * 0.92, FLOOR + 0.42))
                    P('wiper', (0.02, 0.02, 0.72), (x + e * 0.035, s * 0.5, FLOOR + 1.28), 'dark', 0.004, rot=Matrix.Rotation(s * 0.5, 3, 'X'))
                P('skirt', (0.12, 2.3, 0.36), (x + e * 0.03, 0, FLOOR - 0.28), 'dark', 0.05)
                P('coupler', (0.62, 0.20, 0.20), (x + e * 0.30, 0, 0.62), 'under', 0.03)
            else:
                P('end wall', (0.06, 0.78, 2.5), (x, 0.94, FLOOR + 1.28), 'white')
                P('end wall', (0.06, 0.78, 2.5), (x, -0.94, FLOOR + 1.28), 'white')
                P('end header', (0.06, 1.1, 0.42), (x, 0, TOP - 0.2), 'white')
                for k in range(5):
                    P('bellows', (0.045, 1.24, 2.15), (x + e * (0.05 + k * 0.085), 0, FLOOR + 1.10), 'rubber', 0.02)
    return root


# ------------------------------------------------------------------ wrecking
def _noise3(v, seed, scale, octaves=3):
    rng = np.random.default_rng(seed)
    out = np.zeros((len(v), 3), np.float32)
    for o in range(octaves):
        for _ in range(6):
            k = rng.normal(size=3)
            k *= scale * 2 ** o * rng.uniform(0.7, 1.4) / np.linalg.norm(k)
            a = rng.normal(size=3) * 0.5 ** o
            out += np.sin(v @ k + rng.uniform(0, 6.283))[:, None] * a
    return out / 3.2


def _islands(nv, edges):
    lab = np.arange(nv)
    while True:
        m = np.minimum(lab[edges[:, 0]], lab[edges[:, 1]])
        new = lab.copy()
        np.minimum.at(new, edges[:, 0], m)
        np.minimum.at(new, edges[:, 1], m)
        np.minimum.at(new, lab[edges[:, 0]], m)
        np.minimum.at(new, lab[edges[:, 1]], m)
        new = new[new]
        if (new == lab).all():
            return np.unique(lab, return_inverse=True)[1]
        lab = new


def shatter(root, centres, chunks=48, hold=0.45, seed=1, grid=0.22, big=0.42, core=None):
    """Joins a vehicle, then splits it into a hull that stays and chunks that fly. Returns (hull objects, chunk objects).

    hold is the share of pieces that stay on the hull; so does anything longer than big times the whole, or centred in the box core. The originals are replaced.
    """
    rng = np.random.default_rng(seed)
    dg = bpy.context.evaluated_depsgraph_get()
    src = [o for o in [root, *root.children_recursive] if o.type == 'MESH']
    bm = bmesh.new()
    mats = []
    inv = root.matrix_world.inverted()
    for o in src:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        me.transform(inv @ o.matrix_world)
        remap = []
        for m in me.materials:
            if m not in mats:
                mats.append(m)
            remap.append(mats.index(m))
        idx = np.zeros(len(me.polygons), np.int32)
        me.polygons.foreach_get('material_index', idx)
        me.polygons.foreach_set('material_index', np.array(remap or [0])[np.clip(idx, 0, max(len(remap) - 1, 0))].astype(np.int32))
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
    for _ in range(5):                                       # enough points to bend
        long = [e for e in bm.edges if e.calc_length() > grid * 1.6]
        if not long:
            break
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    whole = bpy.data.meshes.new('whole')
    bm.to_mesh(whole)
    bm.free()
    v = np.empty(len(whole.vertices) * 3, np.float32)
    whole.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3)
    e = np.empty(len(whole.edges) * 2, np.int32)
    whole.edges.foreach_get('vertices', e)
    isl = _islands(len(v), e.reshape(-1, 2))
    n = isl.max() + 1
    cnt = np.bincount(isl, minlength=n)[:, None]
    ctr = np.stack([np.bincount(isl, v[:, i], n) for i in range(3)], 1) / cnt
    lo, hi = v.min(0), v.max(0)
    seeds = lo + (hi - lo) * rng.random((chunks, 3))
    near = np.argmin(((ctr[:, None] - seeds[None]) ** 2).sum(-1), 1)
    ext = np.zeros(n)
    for i in range(3):
        a, b = np.full(n, 1e9), np.full(n, -1e9)
        np.minimum.at(a, isl, v[:, i])
        np.maximum.at(b, isl, v[:, i])
        ext = np.maximum(ext, b - a)
    rel = (seeds - lo) / (hi - lo)
    c0 = np.asarray(centres, float)
    d = np.sqrt((((seeds[:, None] - c0[None]) / np.maximum(hi - lo, 1)) ** 2).sum(-1)).min(1)
    score = d + rng.uniform(0, 0.35, chunks) - 0.5 * rel[:, 2]                 # near the blast and high up goes first
    stays = np.zeros(chunks, bool)
    stays[np.argsort(-score)[:int(chunks * hold)]] = True
    stay = stays[near] | ((ctr[:, 2] - lo[2]) / (hi[2] - lo[2]) < 0.26)
    stay |= ext > big * (hi - lo).max()
    if core:
        stay |= ((ctr > core[0]) & (ctr < core[1])).all(1)
    group = np.where(stay, -1, near)
    fl = np.empty(len(whole.loops), np.int32)
    whole.loops.foreach_get('vertex_index', fl)
    ls = np.empty(len(whole.polygons), np.int32)
    whole.polygons.foreach_get('loop_start', ls)
    face_group = group[isl[fl[ls]]]
    made = {}
    for k in np.unique(face_group):
        bm = bmesh.new()
        bm.from_mesh(whole)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(face_group != k)[0]], context='FACES')
        me = bpy.data.meshes.new('hull' if k < 0 else f'chunk {k}')
        bm.to_mesh(me)
        bm.free()
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
        me.set_sharp_from_angle(angle=math.radians(35))
        ob = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = root
        ob['burn'], ob['heat'] = 0.0, 0.0
        made[int(k)] = ob
    bpy.data.meshes.remove(whole)
    for o in src:
        if o is not root:
            bpy.data.objects.remove(o)
    return [made.pop(-1)] if -1 in made else [], list(made.values())


def _crumple(ob, centres, power, start, seed, grow=5, delay=None):
    me = ob.data
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3)
    lo, hi = v.min(0), v.max(0)
    c = np.asarray(centres, np.float32)
    dd = v[:, None] - c[None]
    r = np.linalg.norm(dd, axis=2)
    i = np.argmin(r, 1)
    d, r = dd[np.arange(len(v)), i], r.min(1)
    push = (d / np.maximum(r, 0.35)[:, None]) * (0.62 * power * np.exp(-(r / 1.5) ** 2))[:, None]
    push[:, 2] = np.where(v[:, 2] < lo[2] + 0.2 * (hi[2] - lo[2]), push[:, 2] * 0.15, push[:, 2])
    fold = _noise3(v, seed, 2.3, 4) * (0.16 * power * np.exp(-(r / 3.0) ** 2) + 0.012)[:, None]
    ridge = np.abs(_noise3(v, seed + 5, 5.0, 2)) - 0.25
    w = v + push + fold + ridge * (0.10 * power * np.exp(-(r / 2.2) ** 2))[:, None]
    up = np.clip((v[:, 2] - lo[2]) / max(hi[2] - lo[2], 0.3), 0, 1)
    keep = np.clip(up * 5, 0.05, 1)[:, None] if hi[2] - lo[2] > 1.5 else 1.0      # wheels stay on the ground
    w = v + (w - v) * keep
    ob.shape_key_add(name='Clean')
    k = ob.shape_key_add(name='Blast')
    k.data.foreach_set('co', w.astype(np.float32).ravel())
    for f, val in ((start, 0.0), (start + grow, 1.0)):
        k.value = val
        k.keyframe_insert('value', frame=f)
    return w


def _linear(ob):
    a = ob.animation_data and ob.animation_data.action
    for fc in _curves(a):
        for q in fc.keyframe_points:
            q.interpolation = 'LINEAR'


def _curves(action):
    if not action:
        return []
    if not len(getattr(action, 'layers', ())):                 # before 4.4
        return list(action.fcurves)
    return [fc for l in action.layers for s in l.strips for b in s.channelbags for fc in b.fcurves]


def _fly(ob, p0, vel, spin_axis, spin, start, end, floor, size, drag=0.12, every=2, wall=None):
    """Keys a thrown body: gravity, air drag, bounces and a stop. floor is a height or a function of the position.
    wall is (x, y, z, distance): a plane it cannot pass. Returns where and when it first landed."""
    landed = None
    ground = floor if callable(floor) else lambda q: floor
    fps = bpy.context.scene.render.fps
    p, v, a = np.array(p0, float), np.array(vel, float), 0.0
    ob.rotation_mode = 'QUATERNION'
    base = ob.matrix_basis.to_quaternion()
    ob.location = p
    ob.keyframe_insert('location', frame=start)
    ob.keyframe_insert('rotation_quaternion', frame=start)
    dt = 1 / fps / 4
    for f in range(int(start) + 1, int(end) + 1):
        for _ in range(4):
            v = v * (1 - drag * dt)
            v[2] -= 9.81 * dt
            p = p + v * dt
            a += spin * dt
            if wall is not None and p @ wall[:3] > wall[3] - size:
                n = np.array(wall[:3])
                p = p - n * (p @ n - wall[3] + size)
                v = (v - n * (v @ n) * 1.25) * 0.7 if v @ n > 0 else v
            low = ground(p) + size
            if p[2] < low and v[2] < 0:
                landed = landed or (tuple(p), f, tuple(v))
                p[2] = low
                v = np.array([v[0] * 0.55, v[1] * 0.55, -v[2] * 0.26 if v[2] < -1.2 else 0.0])
                spin *= 0.45
        if (f - int(start)) % every == 0 or f == int(end):
            ob.location = p
            ob.rotation_quaternion = Quaternion(Vector(spin_axis).normalized(), a) @ base
            ob.keyframe_insert('location', frame=f)
            ob.keyframe_insert('rotation_quaternion', frame=f)
    _linear(ob)
    return landed or (tuple(p), int(end), (0, 0, 0))


def _lie(ob, v, landed, end, floor):
    """Lets a thrown piece topple onto its flat side once it has landed, instead of standing on a corner."""
    v = np.asarray(v, float)
    if landed >= end - 2 or len(v) < 4:
        return
    thin = np.linalg.eigh(np.cov((v - v.mean(0)).T))[1][:, 0]
    sc = bpy.context.scene
    c = _curves(ob.animation_data.action)
    get = lambda path, n, f: [next(q for q in c if q.data_path == path and q.array_index == i).evaluate(f) for i in range(n)]
    q0 = Quaternion(get('rotation_quaternion', 4, landed)).normalized()
    up = q0 @ Vector(thin)
    rest = up.rotation_difference(Vector((0, 0, 1 if up.z >= 0 else -1))) @ q0
    low = lambda q: float((v @ np.array(q.to_matrix())[2]).min())
    where = {f: get('location', 3, f) for f in range(int(landed), int(end) + 1)}
    fall = max(4, int(sc.render.fps * 0.4))
    for f in range(int(landed), int(end) + 1):
        a = min(1.0, (f - landed) / fall) ** 2
        q = q0.slerp(rest, a)
        x, y, z = where[f]
        ob.location = (x, y, max(z * (1 - a) + (floor - low(rest)) * a, floor - low(q)))
        ob.rotation_quaternion = q
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_quaternion', frame=f)
    _linear(ob)


def wreck(root, centres=None, power=1.0, start=1, length=72, throw=11.0, floor=None, chunks=48, hold=0.45, delays=None, seed=1, wall=None, big=0.42, core=None):
    """Blows a vehicle apart. centres are blast points in the vehicle's own space; delays are frames after start for each."""
    bpy.context.view_layer.update()
    pts = [root.matrix_world.inverted() @ (o.matrix_world @ Vector(c)) for o in root.children_recursive if o.type == 'MESH' for c in o.bound_box]
    lo, hi = np.min(pts, 0), np.max(pts, 0)
    centres = centres or [((lo + hi) / 2 * [1, 1, 0] + [0, 0, lo[2] + 0.35 * (hi[2] - lo[2])]).tolist()]
    delays = delays or [0] * len(centres)
    floor = lo[2] if floor is None else floor
    hull, bits = shatter(root, centres, chunks, hold, seed, big=big, core=core)
    rng = np.random.default_rng(seed + 9)
    cs = np.asarray(centres, float)
    for h in hull:
        _crumple(h, centres, power, start, seed)
        for f, b, t in ((start, 0.0, 0.0), (start + 5, 0.36, 1.0), (start + length * 0.45, 1.0, 0.75), (start + length, 1.0, 0.35)):
            h['burn'], h['heat'] = b, t
            h.keyframe_insert('["burn"]', frame=f)
            h.keyframe_insert('["heat"]', frame=f)
    for i, o in enumerate(bits):
        n = len(o.data.vertices)
        v = np.empty(n * 3, np.float32)
        o.data.vertices.foreach_get('co', v)
        v = v.reshape(-1, 3)
        c = (v.min(0) + v.max(0)) / 2
        o.data.transform(Matrix.Translation(-Vector(c)))
        size = float(np.linalg.norm(v.max(0) - v.min(0)))
        k = int(np.argmin(np.linalg.norm(cs - c, axis=1)))
        s = start + delays[k]
        d = c - cs[k]
        d[2] = abs(d[2]) * 0.7 + 0.55
        d = d / (np.linalg.norm(d) + 1e-6) + rng.normal(0, 0.28, 3)
        speed = throw * power * rng.uniform(0.35, 1.0) / (1 + 0.22 * size)
        vel = d * speed
        vel[2] = abs(vel[2]) + 1.5
        o.location = c
        bent = _crumple(o, [(cs[k] - c).tolist()], 0.55 * power, s, seed + i, 3)
        at = _fly(o, c, vel, rng.normal(size=3), rng.uniform(2, 11) / (0.5 + size * 0.5), s, start + length, floor, min(0.12 * size, 0.25), wall=wall)
        if wall is not None:
            _lie(o, bent, at[1], start + length, floor)
        for f, b, t in ((s, 0.0, 0.0), (s + 4, rng.uniform(0.35, 0.9), 1.0), (start + length, 1.0, 0.1)):
            o['burn'], o['heat'] = b, t
            o.keyframe_insert('["burn"]', frame=f)
            o.keyframe_insert('["heat"]', frame=f)
    return hull, bits


# ------------------------------------------------------------------ sparks, shards, shock, scorch, ripple
def _glow(name, color, strength):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, g, b, _ = sk._material(name)
    g.feed(b, 'Base Color', (0.02, 0.015, 0.01, 1))
    g.feed(b, 'Emission Color', color)
    g.feed(b, 'Emission Strength', strength)
    return m


def sparks(location, start=1, count=130, speed=16.0, length=60, floor=0.0, seed=2, shards=True, wall=None):
    """Burning fragments and dark shards. Turn on motion blur and the fragments draw their own streaks."""
    rng = np.random.default_rng(seed)
    hot, dark = _glow('SABIT hot fragment', (1.0, 0.34, 0.05, 1), 60.0), sg.skin('viaduct_concrete', scale=2.0)
    shapes = []
    for i in range(6):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
        for v in bm.verts:
            v.co = Vector((v.co.x * rng.uniform(0.5, 1.3), v.co.y * rng.uniform(0.4, 1.0), v.co.z * rng.uniform(0.2, 0.7)))
        me = bpy.data.meshes.new(f'fragment {i}')
        bm.to_mesh(me)
        bm.free()
        me.materials.append(hot if i < 3 or not shards else dark)
        shapes.append(me)
    col = bpy.data.collections.new('SABIT fragments')
    bpy.context.scene.collection.children.link(col)
    for i in range(count):
        me = shapes[i % 6]
        o = bpy.data.objects.new('fragment', me)
        col.objects.link(o)
        glow = i % 6 < 3
        s = rng.uniform(0.008, 0.022) if glow else rng.uniform(0.02, 0.09) ** 1.0 * (1.5 if rng.random() < 0.12 else 1)
        o.scale = (s, s, s)
        a, e = rng.uniform(0, math.tau), rng.uniform(0.1, 1.45)
        u = speed * rng.uniform(0.35, 1.0)
        _fly(o, np.array(location, float) + rng.normal(0, 0.25, 3) + [0, 0, 0.3], (math.cos(a) * math.cos(e) * u, math.sin(a) * math.cos(e) * u, math.sin(e) * u), rng.normal(size=3), rng.uniform(5, 30),
             start + int(rng.integers(0, 3)), start + (min(length, 46) if glow else length), floor, s * 0.5, 0.9 if glow else 0.35, wall=wall)
        for f, on in ((start - 1, True), (start, False)) + (((start + int(rng.integers(14, 44)), True),) if glow else ()):
            o.hide_render = on
            o.keyframe_insert('hide_render', frame=f)
    return col


def shock(location, radius=14.0, start=1, frames=9, vapour=0.0):
    """The pressure front: a thin refracting shell that races outward and fades. vapour whitens its rim, as in damp air."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1, location=location)
    o = bpy.context.object
    o.name = 'SABIT shock front'
    for p in o.data.polygons:
        p.use_smooth = True
    mat = bpy.data.materials.new('SABIT shock front')
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    g = sk.Graph(mat.node_tree)
    fade = g.node('ShaderNodeAttribute', {'attribute_name': 'fade', 'attribute_type': 'OBJECT'}).outputs['Fac']
    lw = g.node('ShaderNodeLayerWeight', Blend=0.12).outputs['Facing']
    rim = g.m('MULTIPLY', g.smooth(lw, 0.55, 0.97), fade)
    ref = g.node('ShaderNodeBsdfRefraction', Roughness=0.0, IOR=g.m('MULTIPLY_ADD', rim, 0.055, 1.0), Color=(1, 1, 1, 1))
    mx = g.node('ShaderNodeMixShader', Fac=g.m('MULTIPLY', rim, 0.95))
    mat.node_tree.links.new(g.node('ShaderNodeBsdfTransparent').outputs[0], mx.inputs[1])
    mat.node_tree.links.new(ref.outputs[0], mx.inputs[2])
    last = mx
    if vapour:
        mist = g.m('MULTIPLY', g.m('MULTIPLY', g.smooth(g.node('ShaderNodeLayerWeight', Blend=0.5).outputs['Facing'], 0.62, 0.97), fade), g.m('MULTIPLY', g.noise(g.node('ShaderNodeTexCoord').outputs['Object'], 5.0, 5.0, 0.6), vapour * 2))
        last = g.node('ShaderNodeMixShader', Fac=g.m('MINIMUM', mist, 0.85))
        mat.node_tree.links.new(mx.outputs[0], last.inputs[1])
        mat.node_tree.links.new(g.node('ShaderNodeEmission', Color=(0.86, 0.92, 1.0, 1), Strength=1.1).outputs[0], last.inputs[2])
    mat.node_tree.links.new(last.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Surface'])
    o.data.materials.append(mat)
    o.visible_shadow = o.visible_diffuse = False
    for i in range(frames + 1):
        s = radius * (i / frames) ** 0.62 + 0.05
        o.scale = (s, s, s)
        o['fade'] = (1 - i / frames) ** 0.8
        o.keyframe_insert('scale', frame=start + i)
        o.keyframe_insert('["fade"]', frame=start + i)
    for f, h in ((start - 1, True), (start, False), (start + frames, True)):
        o.hide_render = o.hide_viewport = h
        o.keyframe_insert('hide_render', frame=f)
    o.hide_viewport = False
    return o


def scorch(location, size=9.0, start=1, relief=True, name='crater_decal', turn=0.0):
    """A crater decal, appearing with the blast and glowing for a second."""
    d = os.path.join(sk.TEX, name)
    info = json.load(open(os.path.join(d, f'{name}_info.json')))
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=220, y_subdivisions=220, size=size, location=Vector(location) + Vector((0, 0, 0.012)))
    o = bpy.context.object
    o.name = 'SABIT scorch'
    o.rotation_euler[2] = turn
    mat, g, b, out = sk._material(f'SABIT {name}')
    im = lambda m, e, c=False: g.node('ShaderNodeTexImage', {'image': sk._image(name, m, e, c), 'extension': 'CLIP'})
    t = im('basecolor_alpha', 'png', True)
    heat = g.node('ShaderNodeAttribute', {'attribute_name': 'heat', 'attribute_type': 'OBJECT'}).outputs['Fac']
    g.feed(b, 'Base Color', t.outputs[0])
    g.feed(b, 'Alpha', t.outputs[1] if name == 'crater_decal' else g.m('MINIMUM', g.m('MULTIPLY', t.outputs[1], 1.4), 1.0))
    g.feed(b, 'Roughness', im('roughness', 'jpg').outputs[0])
    g.feed(b, 'Emission Color', (1.0, 0.18, 0.02, 1))
    g.feed(b, 'Emission Strength', g.m('MULTIPLY', im('ember_mask', 'jpg').outputs[0], g.m('MULTIPLY', heat, 9.0)))
    if relief:
        h, low, k = im('height', 'png').outputs[0], info['mid'] * 0.35, info['height_m'] * size / info['size_m'] * 0.5
        if name != 'crater_decal':
            # Laid on real paving: the rim stands up, the bowl is shaded only, or the road would cover it.
            h, low, k = g.m('MULTIPLY', g.m('MAXIMUM', g.m('SUBTRACT', h, info['mid']), 0.0), g.smooth(t.outputs[1], 0.0, 0.5)), 0.0, min(k, 0.12)
            g.feed(b, 'Normal', g.node('ShaderNodeNormalMap', Color=im('normal_gl', 'png').outputs[0], Strength=1.0).outputs[0])
        ds = g.node('ShaderNodeDisplacement', Height=h, Midlevel=low, Scale=k)
        mat.node_tree.links.new(ds.outputs[0], out.inputs['Displacement'])
        mat.displacement_method = 'BOTH'
    o.data.materials.append(mat)
    for f, h in ((start, 1.0), (start + 60, 0.15)):
        o['heat'] = h
        o.keyframe_insert('["heat"]', frame=f)
    for f, h in ((start - 1, True), (start + 1, False)):
        o.hide_render = h
        o.keyframe_insert('hide_render', frame=f)
    return o


def ripple(water, location, start=1, height=0.10, speed=7.0, wavelength=1.1):
    """Adds the blast's ring wave to a sk.flood() surface, on top of its wind waves."""
    mat = water.active_material
    t = mat.node_tree
    g = sk.Graph(t)
    out = next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL')
    src = out.inputs['Displacement'].links[0].from_socket
    fps = bpy.context.scene.render.fps
    val = g.node('ShaderNodeValue')
    dr = val.outputs[0].driver_add('default_value').driver
    dr.expression = f'max(0, frame - {start}) / {fps}'
    age = val.outputs[0]
    d = g.v('SUBTRACT', g.node('ShaderNodeNewGeometry').outputs['Position'], tuple(location))
    r = g.v('LENGTH', g.v('MULTIPLY', d, (1, 1, 0)))
    x = g.m('SUBTRACT', r, g.m('MULTIPLY', age, speed))
    env = g.m('EXPONENT', g.m('MULTIPLY', g.m('POWER', g.m('DIVIDE', x, wavelength * 1.6), 2.0), -1.0))
    h = g.m('MULTIPLY', g.m('MULTIPLY', g.m('COSINE', g.m('MULTIPLY', x, math.tau / wavelength)), env), g.m('MULTIPLY', g.m('DIVIDE', height * 2.0, g.m('SQRT', g.m('MAXIMUM', r, 1.0))), g.smooth(age, 0.0, 0.1)))
    add = g.v('ADD', src, g.xyz(0.0, 0.0, h))
    t.links.new(add, out.inputs['Displacement'])
    return water


def explosion(kind='vehicle', location=(0, 0, 0), start=1, target=None, power=1.0, floor=None, water=None, fragments=True, front=True, decal='crater_decal', turn=None, wall=None):
    """The whole event. target is a vehicle or train root to wreck; water is a sk.flood() object to ripple.
    turn is the way the blast faces, taken from the target if left out; wall is how far away the house on its +Y side stands."""
    K = KINDS[kind]
    sc = bpy.context.scene
    loc = Vector(location)
    ground = loc.z if floor is None else floor
    made = {'fire': fire(kind, loc, start)}
    if target is not None and turn is None:    # turn the fire with the vehicle
        bpy.context.view_layer.update()
        turn = target.matrix_world.to_euler()[2]
    turn = turn or 0.0
    made['fire'].rotation_euler[2] = turn
    side = near = None
    if wall is not None:
        n = Vector((-math.sin(turn), math.cos(turn), 0))
        side, near = (*n, n.dot(loc) + wall), (0, 1, 0, wall)
    if K['scorch']:
        made['scorch'] = scorch(loc, K['scorch'], start, name=decal, turn=turn)
    if front:
        made['shock'] = shock(loc + Vector((0, 0, K['height'] * 0.5)), K['reach'], start, K.get('front', 9), K.get('vapour', 0.0))
    if fragments:
        made['fragments'] = sparks(loc + Vector((0, 0, K['height'] * 0.4)), start, int(K['sparks'] * power), 20.0 if kind != 'grenade' else 17.0, K['frames'], ground, wall=side)
    if target is not None:
        bpy.context.view_layer.update()
        z = target.matrix_world.translation.z
        if kind == 'train':
            made['hull'], made['chunks'] = wreck(target, [(-8.0, 0, 2.0), (0.2, 0, 2.0), (8.4, 0, 2.0)], power, start, K['frames'], K['throw'], ground - z, 150, 0.42, [0, 8, 17])
        else:
            made['hull'], made['chunks'] = wreck(target, None, power, start, K['frames'], K['throw'], ground - z, wall=near, hold=K.get('hold', 0.45), big=K.get('big', 0.42), core=K.get('core'))
    if water is not None:
        ripple(water, loc, start)
    sc.frame_end = max(sc.frame_end, start + K['frames'])
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.cycles.volume_step_rate = 2.0
    sc.cycles.volume_max_steps = 512
    return made


def flipbook(kind='vehicle', location=(0, 0, 0), start=1, camera=None):
    """The same blast as an animated card: far cheaper than the volume, good for backgrounds and Eevee."""
    p = os.path.join(sk.ROOT, 'effects', 'flipbooks', KINDS[kind].get('like', kind))
    with open(p + '.json') as f:
        s = json.load(f)
    w, h = s['cell_m']
    b = -h * s['ground_from_bottom']
    me = bpy.data.meshes.new(f'SABIT flipbook {kind}')
    me.from_pydata([(-w / 2, 0, b), (w / 2, 0, b), (w / 2, 0, b + h), (-w / 2, 0, b + h)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name='UVMap')
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    ob = bpy.data.objects.new(me.name, me)
    ob.location = location
    bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.new(me.name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    new, link = t.nodes.new, t.links.new
    mp, im = new('ShaderNodeMapping'), new('ShaderNodeTexImage')
    link(new('ShaderNodeTexCoord').outputs['UV'], mp.inputs['Vector'])
    link(mp.outputs[0], im.inputs[0])
    im.image = bpy.data.images.load(p + '_color_alpha.png', check_existing=True)
    im.extension = 'CLIP'
    n, cols, rows = s['cells'], s['columns'], s['rows']
    mp.inputs['Scale'].default_value = (1 / cols, 1 / rows, 1)
    cell = f"min(max(floor((frame-{start})*{s['fps'] / bpy.context.scene.render.fps:.5f}),0),{n - 1})"
    for ax, ex in ((0, f'({cell}%{cols})/{cols}'), (1, f'1-(floor({cell}/{cols})+1)/{rows}')):
        mp.inputs['Location'].driver_add('default_value', ax).driver.expression = ex
    em, tr, mx, out = new('ShaderNodeEmission'), new('ShaderNodeBsdfTransparent'), new('ShaderNodeMixShader'), new('ShaderNodeOutputMaterial')
    link(im.outputs['Color'], em.inputs['Color'])
    link(im.outputs['Alpha'], mx.inputs[0])
    link(tr.outputs[0], mx.inputs[1])
    link(em.outputs[0], mx.inputs[2])
    link(mx.outputs[0], out.inputs[0])
    me.materials.append(m)
    ob.hide_render = ob.hide_viewport = False
    for f, v in ((start - 1, True), (start, False), (start + int(s['duration_s'] * bpy.context.scene.render.fps), True)):
        ob.hide_render = v
        ob.keyframe_insert('hide_render', frame=f)
    if camera:
        c = ob.constraints.new('LOCKED_TRACK')
        c.target, c.track_axis, c.lock_axis = camera, 'TRACK_NEGATIVE_Y', 'LOCK_Z'
    return ob
