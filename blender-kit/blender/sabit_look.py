"""SABIT looks: sky, sun, haze, cloud shadows, wet ground, motion blur and grade for a stage, from stages/<place>/looks.json.

    import sabit_stage as ss, sabit_intramuros as si, sabit_look as sl
    si.block(ss.load('stages/intramuros/blockout/stage_2.json'))
    sl.look('intramuros', 'late_gold')

Call it after the stage is built, because it also wets the ground materials. Calling it again swaps the look.
The sky panorama, the ground shadows and clouds() all come from the same cloud field, so they agree.
The .cube table goes on top of the finished AgX picture: python grade.py apply intramuros late_gold in.png out.png
"""
import json
import math
import os

import bpy
from mathutils import Vector

import sabit_kit as sk

STAGES = os.path.join(sk.ROOT, 'stages')
TAG = 'SABIT Look'


def preset(place, time):
    return json.load(open(os.path.join(STAGES, place, 'looks.json')))['times'][time]


def sun_vector(p):
    e, a = math.radians(p['sky']['sun_height']), math.radians(p['sky']['sun_from'])
    return Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))


def clear():
    for o in [o for o in bpy.data.objects if o.name.startswith(TAG)]:
        bpy.data.objects.remove(o)


def look(place, time, shadow_shift=None, fog=True, extent=1000.0, center=(0, 0)):
    """Sets the whole look. shadow_shift slides the cloud shadows over the ground, in metres; the preset's own puts the stage in the sun."""
    p = preset(place, time)
    shadow_shift = shadow_shift or p['clouds'].get('shift', (0, 0))
    clear()
    sky(place, time)
    sun(p)
    cloud_shadows(place, time, shadow_shift)
    horizon(z=-2.7 if place == 'binondo' else -0.2)                          # under the bed of the canal
    if fog:
        air(p, extent, center)
    wet(p)
    blur(p)
    v = bpy.context.scene.view_settings
    v.view_transform, v.look, v.exposure = 'AgX', 'AgX - Medium High Contrast', p['grade']['exposure']
    return p


# ------------------------------------------------------------------ light and air
def sky(place, time):
    w = bpy.data.worlds.new(f'{TAG} {place} {time}')
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    g = sk.Graph(w.node_tree)
    img = bpy.data.images.load(os.path.join(STAGES, place, 'sky', f'{time}_sky.hdr'), check_existing=True)
    turn = g.node('ShaderNodeMapping', {'vector_type': 'POINT'}, Vector=g.node('ShaderNodeTexCoord').outputs['Generated'], Rotation=(0, 0, -math.pi / 2))
    tex = g.node('ShaderNodeTexEnvironment', {'image': img}, Vector=turn.outputs[0])
    w.node_tree.links.new(g.node('ShaderNodeBackground', Color=tex.outputs[0], Strength=1.0).outputs[0], g.node('ShaderNodeOutputWorld').inputs['Surface'])
    return w


def sun(p):
    l = bpy.data.lights.new(f'{TAG} Sun', 'SUN')
    l.energy, l.angle, l.color = p['sky']['sun_light'], math.radians(0.7), p['sky']['sun_color']
    o = bpy.data.objects.new(f'{TAG} Sun', l)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = sun_vector(p).to_track_quat('Z', 'Y').to_euler()
    return o


def _plate(name, size, z):
    me = bpy.data.meshes.new(name)
    s = size / 2
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location.z = z
    return o


def cloud_shadows(place, time, shift=(0, 0), z=120.0, wind=(9.0, 3.0)):
    """A sheet high above the stage that only sunlight can see. It moves with the wind, in metres a second."""
    p = preset(place, time)
    side = json.load(open(os.path.join(STAGES, place, 'sky', f'{time}_sky.json')))['shadow_side_m']
    s = sun_vector(p)
    o = _plate(f'{TAG} Cloud Shadows', 6000, z)
    m = bpy.data.materials.new(o.name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    g = sk.Graph(m.node_tree)
    img = bpy.data.images.load(os.path.join(STAGES, place, 'sky', f'{time}_cloud_shadow.png'), check_existing=True)
    img.colorspace_settings.name = 'Non-Color'
    t = sk._clock(m.node_tree)
    pos = g.v('ADD', g.node('ShaderNodeNewGeometry').outputs['Position'], (shift[0] - s.x / s.z * z, shift[1] - s.y / s.z * z, 0))
    pos = g.v('SUBTRACT', pos, g.xyz(g.m('MULTIPLY', t, wind[0]), g.m('MULTIPLY', t, wind[1])))
    lit = g.node('ShaderNodeTexImage', {'image': img, 'interpolation': 'Cubic'}, Vector=g.v('SCALE', pos, scale=1 / side)).outputs[0]
    m.node_tree.links.new(g.node('ShaderNodeBsdfTransparent', Color=lit).outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Surface'])
    o.data.materials.append(m)
    for k in ('camera', 'diffuse', 'glossy', 'transmission', 'volume_scatter'):
        setattr(o, f'visible_{k}', False)
    return o


def horizon(size=3000.0, z=-0.2):
    """Open grass and trees around the walls, melting into the sky's own horizon."""
    o = _plate(f'{TAG} Horizon', size, z)
    m = bpy.data.materials.new(o.name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    g = sk.Graph(m.node_tree)
    pos = g.node('ShaderNodeNewGeometry').outputs['Position']
    trees = g.smooth(g.noise(pos, 0.022, 7.0, 0.62), 0.47, 0.56)
    base = g.mix(g.mix((0.075, 0.095, 0.030, 1), (0.13, 0.125, 0.05, 1), g.noise(pos, 0.05, 4.0)), (0.022, 0.036, 0.014, 1), trees)
    b = g.node('ShaderNodeBsdfPrincipled', Base_Color=base, Roughness=0.95)
    b.inputs['Specular IOR Level'].default_value = 0.1
    away = g.smooth(g.v('LENGTH', pos), 160.0, 900.0)
    mix = g.node('ShaderNodeMixShader', Fac=away)
    g.feed(mix, 1, b.outputs[0])
    g.feed(mix, 2, g.node('ShaderNodeBsdfTransparent').outputs[0])
    m.node_tree.links.new(mix.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Surface'])
    o.data.materials.append(m)
    return o


def air(p, extent=1000.0, center=(0, 0)):
    """Haze that thins with height and is brightest towards the sun."""
    f = p['fog']
    top = f['height'] * 5
    bpy.ops.mesh.primitive_cube_add(size=1, location=(*center, top / 2 - 1))
    o = bpy.context.object
    o.name, o.scale, o.display_type = f'{TAG} Haze', (extent, extent, top), 'WIRE'
    m = bpy.data.materials.new(o.name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    g = sk.Graph(m.node_tree)
    z = g.split(g.node('ShaderNodeNewGeometry').outputs['Position'])[2]
    fall = g.m('EXPONENT', g.m('DIVIDE', g.m('MAXIMUM', z, 0.0), -f['height']))
    v = g.node('ShaderNodeVolumePrincipled', Color=(*f['color'], 1), Anisotropy=f['toward_sun'], Density=g.m('MULTIPLY', fall, f['density']))
    m.node_tree.links.new(v.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Volume'])
    o.data.materials.append(m)
    return o


def clouds(place, time, tiles=1):
    """The real cloud volumes, from sky/<time>_clouds.vdb: 8 km across, centred on the origin, base at 900 m.
    For views from above or among them. The panorama has its own clouds, so use a plain sky behind these."""
    p = preset(place, time)
    vol = bpy.data.volumes.new(f'{TAG} Clouds')
    vol.filepath = os.path.join(STAGES, place, 'sky', f'{time}_clouds.vdb')
    m = bpy.data.materials.new(vol.name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    g = sk.Graph(m.node_tree)
    d = g.node('ShaderNodeAttribute', {'attribute_name': 'density'}).outputs['Fac']
    pos = g.node('ShaderNodeNewGeometry').outputs['Position']
    fine = g.noise(pos, 0.012, 5.0, 0.6)
    d = g.smooth(g.m('SUBTRACT', d, g.m('MULTIPLY', g.m('SUBTRACT', 1.0, fine), 0.35)), 0.0, 0.45)      # wear the edges away
    v = g.node('ShaderNodeVolumePrincipled', Color=(0.995, 0.995, 0.995, 1), Anisotropy=0.6, Density=g.m('MULTIPLY', d, p['clouds']['extinction']))
    m.node_tree.links.new(v.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Volume'])
    vol.materials.append(m)
    out = []
    for i in range(tiles):
        for j in range(tiles):
            o = bpy.data.objects.new(vol.name, vol)
            bpy.context.scene.collection.objects.link(o)
            o.location = (8192 * (i - (tiles - 1) / 2), 8192 * (j - (tiles - 1) / 2), 0)
            out.append(o)
    return out


# ------------------------------------------------------------------ wet ground
def wet(p):
    """Rain on every surface that faces up, and puddles with small waves on the cobbles."""
    w = p['ground']['wet']
    for m in bpy.data.materials:
        if 'rain_asphalt' in m.name and m.use_nodes and not m.get('look') and 'burn' not in m.name:
            _asphalt(m, p)
            m['look'] = True
            continue
        if not m.name.startswith('SABIT Intramuros ') or not m.use_nodes:
            continue
        kind = m.name.split()[-1].split('.')[0]
        b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if b is None or m.get('look'):
            continue
        g = sk.Graph(m.node_tree)
        base, rough = b.inputs['Base Color'], b.inputs['Roughness']
        if kind == 'cobble_wet':
            _puddles(m, g, b, p)
        elif kind in ('adobe_block', 'clay_roof_tile', 'lime_plaster', 'dark_timber', 'rampart_grass') and base.links and rough.links:
            up = g.smooth(g.split(g.node('ShaderNodeNewGeometry').outputs['Normal'])[2], 0.15, 0.75)
            pos = g.node('ShaderNodeNewGeometry').outputs['Position']
            damp = g.m('MULTIPLY', g.m('MAXIMUM', up, 0.22), g.smooth(g.noise(pos, 0.35, 4.0), 0.30, 0.62, 0.45, 1.0))
            damp = g.m('MULTIPLY', damp, w * {'lime_plaster': 0.55, 'rampart_grass': 0.5}.get(kind, 1.0))
            g.feed(b, 'Base Color', g.mix(base.links[0].from_socket, (0.62, 0.62, 0.64, 1), damp, 'MULTIPLY'))
            g.feed(b, 'Roughness', g.m('MULTIPLY', rough.links[0].from_socket, g.m('SUBTRACT', 1.0, g.m('MULTIPLY', damp, 0.62))))
        m['look'] = True


def _asphalt(m, p):
    """The asphalt's puddles are painted into a 2 m tile. Drains some and joins others into street-sized pools, so that no rows show."""
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if b is None or not b.inputs['Roughness'].links or not b.inputs['Normal'].links:
        return
    g, q = sk.Graph(m.node_tree), p['ground']
    pos = g.node('ShaderNodeNewGeometry').outputs['Position']
    r, n = b.inputs['Roughness'].links[0].from_socket, b.inputs['Normal'].links[0].from_socket
    drained = g.smooth(g.noise(g.v('ADD', pos, (11.0, 3.0, 0)), 0.21, 4.0), 0.36, 0.50)
    pool = g.smooth(g.noise(g.v('ADD', pos, (31.0, 7.0, 0)), 0.27, 5.0, 0.55), 0.60 - 0.09 * q['wet'], 0.64 - 0.09 * q['wet'])
    flat = g.smooth(g.split(g.node('ShaderNodeNewGeometry').outputs['True Normal'])[2], 0.8, 0.95)
    pool = g.m('MULTIPLY', pool, flat)
    rough = g.m('MAXIMUM', r, g.m('MULTIPLY', drained, g.m('MULTIPLY_ADD', g.noise(pos, 3.1, 4.0), 0.22, 0.24)))
    waves = g.group(sk.wave_group(), Vector=pos, Time=sk._clock(m.node_tree), Amplitude=q['waves'], Wavelength=q['wavelength'], Steepness=0.6, Wind_Angle=q['wind'])
    up = g.node('ShaderNodeBump', Height=waves.outputs['Height'], Distance=1.0, Strength=0.12, Normal=(0, 0, 1)).outputs[0]
    mix = g.node('ShaderNodeMix', {'data_type': 'VECTOR'})
    for k, v in (('Factor_Float', pool), ('A_Vector', n), ('B_Vector', up)):
        g.feed(mix, k, v)
    g.feed(b, 'Normal', next(o for o in mix.outputs if o.identifier == 'Result_Vector'))
    g.feed(b, 'Roughness', g.m('ADD', g.m('MULTIPLY', rough, g.m('SUBTRACT', 1.0, pool)), g.m('MULTIPLY', pool, 0.025)))


def _puddles(m, g, b, p):
    q = p['ground']
    t = m.node_tree
    pool = next(n for n in t.nodes if n.type == 'TEX_IMAGE' and n.image and 'puddle_mask' in n.image.name)
    dry = next(n for n in t.nodes if n.type == 'MAP_RANGE' and n.inputs[0].links and n.inputs[0].links[0].from_node.type == 'TEX_NOISE')
    a = 0.34 + 0.24 * q['wet']                                               # more rain, fewer dry patches
    dry.inputs[1].default_value, dry.inputs[2].default_value = a, a + 0.12
    pos = g.node('ShaderNodeNewGeometry').outputs['Position']
    low = g.smooth(g.noise(g.v('ADD', pos, (31.0, 7.0, 0)), 0.16, 3.0), 0.60 - 0.15 * q['wet'], 0.72 - 0.15 * q['wet'])
    deep = g.m('MAXIMUM', g.smooth(pool.outputs[0], 0.25, 0.75), g.m('MULTIPLY', low, 0.0 + 1.0 * q['wet'] if q['wet'] > 0.8 else 0.75))
    water = g.m('MULTIPLY', deep, g.m('SUBTRACT', 1.0, dry.outputs[0]), clamp=True)
    waves = g.group(sk.wave_group(), Vector=pos, Time=sk._clock(t), Amplitude=q['waves'], Wavelength=q['wavelength'], Steepness=0.6, Wind_Angle=q['wind'])
    gust = g.smooth(g.noise(g.v('ADD', pos, (5.0, 3.0, 0)), 0.5, 2.0), 0.35, 0.75, 0.05, 0.45)      # wind touches a puddle in patches
    up = g.node('ShaderNodeBump', Height=waves.outputs['Height'], Distance=1.0, Strength=gust, Normal=(0, 0, 1)).outputs[0]
    n = b.inputs['Normal'].links[0].from_socket
    mix = g.node('ShaderNodeMix', {'data_type': 'VECTOR'})
    for k, v in (('Factor_Float', water), ('A_Vector', n), ('B_Vector', up)):
        g.feed(mix, k, v)
    g.feed(b, 'Normal', next(o for o in mix.outputs if o.identifier == 'Result_Vector'))
    g.feed(b, 'Base Color', g.mix(b.inputs['Base Color'].links[0].from_socket, (0.42, 0.40, 0.36, 1), g.m('MULTIPLY', water, 0.85), 'MULTIPLY'))
    r = b.inputs['Roughness'].links[0].from_socket
    g.feed(b, 'Roughness', g.m('ADD', g.m('MULTIPLY', r, g.m('SUBTRACT', 1.0, water)), g.m('MULTIPLY', water, 0.025)))


# ------------------------------------------------------------------ camera
def blur(p, on=True):
    """180 degree shutter at 24 frames a second."""
    r = bpy.context.scene.render
    r.use_motion_blur = on
    r.motion_blur_shutter, r.fps, r.fps_base = p['motion_blur']['shutter'], p['motion_blur']['fps'], 1.0
