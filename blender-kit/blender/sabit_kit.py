"""SABIT Blender kit: PBR materials, erosion noise, wave shader, atmosphere and parallax plates.

Blender 4.5 LTS or newer. In the Scripting tab, or through Blender MCP's execute_blender_code:

    import sys; sys.path.append(r"/path/to/sabit/blender-kit/blender")
    import sabit_kit as sk
    sk.demo()                                # everything in a new scene
    sk.apply(obj, "viaduct_concrete")        # one PBR set on one object
    sk.flood(size=40)                        # animated water
    sk.atmosphere(sun_elevation=9)           # sky and height fog
    sk.parallax_plates()                     # layered Manila backdrop

Nothing in your scene is deleted by any of these functions.
"""
import json
import math
import os

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(ROOT, 'textures')


# ------------------------------------------------------------------ node helpers
class Graph:
    """Thin wrapper that keeps node building short. Values, sockets and tuples can be mixed freely as inputs."""

    def __init__(self, tree):
        self.t = tree
        self.n = 0

    def node(self, kind, props=None, **inputs):
        nd = self.t.nodes.new(kind)
        nd.location = ((self.n // 6) * 210 - 1500, 500 - (self.n % 6) * 190)
        self.n += 1
        for k, v in (props or {}).items():
            setattr(nd, k, v)
        for k, v in inputs.items():
            self.feed(nd, k.replace('_', ' '), v)
        return nd

    def feed(self, nd, key, v):
        s = nd.inputs[key] if not isinstance(key, str) else next((i for i in nd.inputs if i.name == key or i.identifier == key), None)
        if s is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, s)
        else:
            s.default_value = v

    def m(self, op, a, b=0.0, c=0.0, clamp=False):
        nd = self.node('ShaderNodeMath', {'operation': op, 'use_clamp': clamp})
        for i, v in enumerate((a, b, c)):
            self.feed(nd, i, v)
        return nd.outputs[0]

    def v(self, op, a, b=(0, 0, 0), scale=None):
        nd = self.node('ShaderNodeVectorMath', {'operation': op})
        self.feed(nd, 0, a)
        if len(nd.inputs) > 1:
            self.feed(nd, 1, b)
        if scale is not None:
            self.feed(nd, 'Scale', scale)
        return nd.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else nd.outputs[0]

    def smooth(self, x, a, b, lo=0.0, hi=1.0):
        nd = self.node('ShaderNodeMapRange', {'interpolation_type': 'SMOOTHSTEP'})
        for i, val in enumerate((x, a, b, lo, hi)):
            self.feed(nd, i, val)
        return nd.outputs[0]

    def mix(self, a, b, f, mode='MIX'):
        nd = self.node('ShaderNodeMix', {'data_type': 'RGBA', 'blend_type': mode})
        self.feed(nd, 'Factor_Float', f)
        self.feed(nd, 'A_Color', a)
        self.feed(nd, 'B_Color', b)
        return next(o for o in nd.outputs if o.identifier == 'Result_Color')

    def noise(self, vec, scale, detail=4.0, rough=0.55):
        return self.node('ShaderNodeTexNoise', Vector=vec, Scale=scale, Detail=detail, Roughness=rough).outputs[0]

    def xyz(self, x, y, z=0.0):
        nd = self.node('ShaderNodeCombineXYZ')
        for i, val in enumerate((x, y, z)):
            self.feed(nd, i, val)
        return nd.outputs[0]

    def split(self, vec):
        return self.node('ShaderNodeSeparateXYZ', Vector=vec).outputs

    def group(self, tree, **inputs):
        nd = self.node('ShaderNodeGroup', {'node_tree': tree})
        for k, v in inputs.items():
            self.feed(nd, k.replace('_', ' '), v)
        return nd


def lin(h, a=1.0):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (a,)


def _new_group(name, ins, outs):
    old = bpy.data.node_groups.get(name)
    if old:
        return old, None, None, None
    t = bpy.data.node_groups.new(name, 'ShaderNodeTree')
    for n, kind, default in ins:
        s = t.interface.new_socket(n, in_out='INPUT', socket_type=f'NodeSocket{kind}')
        if default is not None:
            s.default_value = default
    for n, kind in outs:
        t.interface.new_socket(n, in_out='OUTPUT', socket_type=f'NodeSocket{kind}')
    g = Graph(t)
    return t, g, g.node('NodeGroupInput').outputs, g.node('NodeGroupOutput')


def _material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    g = Graph(mat.node_tree)
    out = g.node('ShaderNodeOutputMaterial')
    bsdf = g.node('ShaderNodeBsdfPrincipled')
    mat.node_tree.links.new(bsdf.outputs[0], out.inputs['Surface'])
    return mat, g, bsdf, out


# ------------------------------------------------------------------ erosion noise
def erosion_group():
    """Gullies that follow the fall line of a base noise. Four octaves; works on any vector, in world units."""
    t, g, i, o = _new_group('SABIT Erosion Noise',
                            [('Vector', 'Vector', None), ('Scale', 'Float', 1.0), ('Erosion', 'Float', 0.35), ('Gully Frequency', 'Float', 3.0)],
                            [('Height', 'Float'), ('Gullies', 'Float')])
    if g is None:
        return t
    p = g.v('SCALE', i['Vector'], scale=i['Scale'])
    e = 0.04
    base = g.noise(p, 1.0, 2.0, 0.45)
    hx = g.noise(g.v('ADD', p, (e, 0, 0)), 1.0, 2.0, 0.45)
    hy = g.noise(g.v('ADD', p, (0, e, 0)), 1.0, 2.0, 0.45)
    gx, gy = g.m('DIVIDE', g.m('SUBTRACT', hx, base), e), g.m('DIVIDE', g.m('SUBTRACT', hy, base), e)
    grad = g.xyz(gx, gy)
    slope = g.smooth(g.v('LENGTH', grad), 0.05, 0.7)
    side = g.v('NORMALIZE', g.xyz(g.m('MULTIPLY', gy, -1.0), gx))
    freq, amp, total = i['Gully Frequency'], 0.5, 0.0
    q = p
    for k in range(4):
        s = g.v('SCALE', q, scale=freq)
        f1 = g.node('ShaderNodeTexVoronoi', {'feature': 'F1'}, Vector=s, Scale=1.0)
        f2 = g.node('ShaderNodeTexVoronoi', {'feature': 'F2'}, Vector=s, Scale=1.0)
        off = g.v('SUBTRACT', s, f1.outputs['Position'])
        crest = g.m('COSINE', g.m('MULTIPLY', g.v('DOT_PRODUCT', off, side), 2 * math.pi))
        fade = g.smooth(g.m('SUBTRACT', f2.outputs['Distance'], f1.outputs['Distance']), 0.0, 0.45)
        cut = g.m('MULTIPLY', crest, fade)
        total = g.m('MULTIPLY_ADD', cut, amp, total)
        # Each octave shifts the next one sideways, so small gullies branch off big ones.
        q = g.v('ADD', q, g.v('SCALE', side, scale=g.m('DIVIDE', g.m('MULTIPLY', cut, 0.12), freq)))
        freq, amp = g.m('MULTIPLY', freq, 2.03), amp * 0.5
    gully = g.m('MULTIPLY', total, slope)
    g.feed(o, 'Gullies', gully)
    g.feed(o, 'Height', g.m('MULTIPLY_ADD', g.m('MULTIPLY', gully, i['Erosion']), 0.5, base))
    return t


# ------------------------------------------------------------------ parallax
def parallax_uv(g, img, uv, depth_uv, steps=5):
    """Iterative parallax mapping for EEVEE or cheap surfaces: shifts UVs along the view ray into the height map."""
    geo = g.node('ShaderNodeNewGeometry')
    tan = g.node('ShaderNodeTangent', {'direction_type': 'UV_MAP'}).outputs[0]
    nor, view = geo.outputs['Normal'], geo.outputs['Incoming']
    bit = g.v('CROSS_PRODUCT', nor, tan)
    vz = g.m('MAXIMUM', g.v('DOT_PRODUCT', view, nor), 0.25)
    ray = g.v('SCALE', g.xyz(g.v('DOT_PRODUCT', view, tan), g.v('DOT_PRODUCT', view, bit)), scale=g.m('DIVIDE', depth_uv, vz))
    cur = uv
    for k in range(steps):
        h = g.node('ShaderNodeTexImage', {'image': img, 'interpolation': 'Linear'}, Vector=cur).outputs[0]
        want = g.v('SUBTRACT', uv, g.v('SCALE', ray, scale=g.m('SUBTRACT', 1.0, h)))
        cur = want if k == 0 else g.v('SCALE', g.v('ADD', cur, want), scale=0.5)
    return cur


# ------------------------------------------------------------------ PBR sets
def _image(name, m, ext, color=False):
    path = os.path.join(TEX, name, f'{name}_{m}.{ext}')
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = 'sRGB' if color else 'Non-Color'
    return img


def sets():
    return sorted(d for d in os.listdir(TEX) if os.path.isfile(os.path.join(TEX, d, f'{d}_info.json')))


def pbr(name, coords='UV', scale=1.0, relief='displace', weather=0.35, relief_scale=1.0):
    """Material from a texture set.

    coords: 'UV', or 'BOX' to project in world metres when the mesh has no useful UVs.
    relief: 'displace' (true displacement, needs a dense or adaptively subdivided mesh), 'parallax' (UV only) or 'bump'.
    weather: strength of the erosion-noise stain that breaks up tiling.
    """
    info = json.load(open(os.path.join(TEX, name, f'{name}_info.json')))
    if coords == 'BOX' and relief == 'parallax':
        relief = 'bump'
    mat, g, b, out = _material(f'SABIT {name}')
    tc = g.node('ShaderNodeTexCoord')
    pos = g.node('ShaderNodeNewGeometry').outputs['Position']
    uv = g.v('SCALE', pos, scale=scale / info['tile_m']) if coords == 'BOX' else g.v('SCALE', tc.outputs['UV'], scale=scale)
    height = _image(name, 'height', 'png')
    if relief == 'parallax':
        uv = parallax_uv(g, height, uv, info['height_m'] / info['tile_m'] * relief_scale)

    def tex(m, ext, color=False):
        props = {'image': _image(name, m, ext, color)}
        if coords == 'BOX':
            props.update(projection='BOX', projection_blend=0.25)
        return g.node('ShaderNodeTexImage', props, Vector=uv).outputs[0]

    base = tex('basecolor', 'jpg', True)
    rough, metal, ao = tex('roughness', 'jpg'), tex('metallic', 'jpg'), tex('ao', 'jpg')
    if weather:
        er = g.group(erosion_group(), Vector=pos, Scale=0.45, Erosion=1.0, Gully_Frequency=2.2)
        stain = g.smooth(er.outputs['Height'], 0.62, 0.36)
        base = g.mix(base, (0.36, 0.32, 0.28, 1), g.m('MULTIPLY', stain, weather), 'MULTIPLY')
    base = g.mix(base, ao, 0.55, 'MULTIPLY')
    g.feed(b, 'Base Color', base)
    g.feed(b, 'Roughness', rough)
    g.feed(b, 'Metallic', metal)
    if name == 'jeepney_paint':
        g.feed(b, 'Coat Weight', g.m('MULTIPLY', tex('paint_mask', 'jpg'), 0.6))
        g.feed(b, 'Coat Roughness', 0.06)
    if name == 'ripstop_fabric':
        g.feed(b, 'Sheen Weight', 0.3)
    if name in ('flood_water', 'rain_asphalt', 'cobble_wet'):
        g.feed(b, 'IOR', 1.33)
    if relief == 'displace':
        d = g.node('ShaderNodeDisplacement', Height=tex('height', 'png'), Midlevel=info['mid'], Scale=info['height_m'] * relief_scale)
        mat.node_tree.links.new(d.outputs[0], out.inputs['Displacement'])
        mat.displacement_method = 'BOTH'
    elif coords == 'BOX':
        bump = g.node('ShaderNodeBump', Height=tex('height', 'png'), Distance=info['height_m'] * relief_scale, Strength=1.0)
        g.feed(b, 'Normal', bump.outputs[0])
    else:
        nm = g.node('ShaderNodeNormalMap', Color=tex('normal_gl', 'png'), Strength=1.0)
        g.feed(b, 'Normal', nm.outputs[0])
    return mat


def apply(obj, name, **kw):
    mat = pbr(name, **kw)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return mat


# ------------------------------------------------------------------ wave shader
def wave_group():
    """Six summed Gerstner waves. Outputs an object-space displacement vector, its height and a crest mask for foam."""
    t, g, i, o = _new_group('SABIT Wave Shader',
                            [('Vector', 'Vector', None), ('Time', 'Float', 0.0), ('Amplitude', 'Float', 0.05), ('Wavelength', 'Float', 3.0),
                             ('Steepness', 'Float', 0.7), ('Wind Angle', 'Float', 0.6)],
                            [('Displacement', 'Vector'), ('Height', 'Float'), ('Crest', 'Float')])
    if g is None:
        return t
    x, y, _ = g.split(i['Vector'])
    warp = g.noise(g.v('SCALE', i['Vector'], scale=0.35), 1.0, 2.0)
    dx = dy = dz = crest = 0.0
    for wl, amp, turn, phase in ((1, 1, 0, 0), (0.62, 0.6, 0.55, 1.3), (0.41, 0.42, -0.7, 4.1), (0.23, 0.22, 1.1, 2.2), (0.13, 0.12, -1.3, 5.2), (0.071, 0.06, 0.3, 0.7)):
        ang = g.m('ADD', i['Wind Angle'], turn)
        cx, cy = g.m('COSINE', ang), g.m('SINE', ang)
        k = g.m('DIVIDE', 2 * math.pi, g.m('MULTIPLY', i['Wavelength'], wl))
        w = g.m('SQRT', g.m('MULTIPLY', k, 9.81))     # deep-water dispersion: long waves travel faster
        along = g.m('MULTIPLY_ADD', x, cx, g.m('MULTIPLY', y, cy))
        th = g.m('ADD', g.m('SUBTRACT', g.m('MULTIPLY', k, along), g.m('MULTIPLY', w, i['Time'])), g.m('MULTIPLY_ADD', warp, 5.0, phase))
        a = g.m('MULTIPLY', i['Amplitude'], amp)
        c, s = g.m('COSINE', th), g.m('SINE', th)
        q = g.m('MULTIPLY', g.m('MULTIPLY', a, i['Steepness']), c)
        dx, dy = g.m('MULTIPLY_ADD', q, cx, dx), g.m('MULTIPLY_ADD', q, cy, dy)
        dz = g.m('MULTIPLY_ADD', a, s, dz)
        crest = g.m('MULTIPLY_ADD', g.m('MULTIPLY', g.m('MULTIPLY', k, a), s), i['Steepness'], crest)
    g.feed(o, 'Displacement', g.xyz(dx, dy, dz))
    g.feed(o, 'Height', dz)
    g.feed(o, 'Crest', crest)
    return t


def _clock(tree):
    """A Value node driven by scene time in seconds."""
    n = tree.nodes.new('ShaderNodeValue')
    n.label = n.name = 'Time (s)'
    drv = n.outputs[0].driver_add('default_value').driver
    drv.type = 'SCRIPTED'
    var = drv.variables.new()
    var.name = 'fps'
    var.targets[0].id_type = 'SCENE'
    var.targets[0].id = bpy.context.scene
    var.targets[0].data_path = 'render.fps'
    drv.expression = 'frame / fps'
    return n.outputs[0]


def water_material(amplitude=0.035, wavelength=2.6, steepness=0.8, wind=0.6, murk='#3b3a26', foam_at=0.62):
    mat, g, b, out = _material('SABIT Wave Water')
    pos = g.node('ShaderNodeTexCoord').outputs['Object']
    w = g.group(wave_group(), Vector=pos, Time=_clock(mat.node_tree), Amplitude=amplitude, Wavelength=wavelength, Steepness=steepness, Wind_Angle=wind)
    vd = g.node('ShaderNodeVectorDisplacement', {'space': 'OBJECT'}, Vector=w.outputs['Displacement'], Midlevel=0.0, Scale=1.0)
    mat.node_tree.links.new(vd.outputs[0], out.inputs['Displacement'])
    mat.displacement_method = 'BOTH'
    foam = 0.0
    if os.path.isfile(os.path.join(TEX, 'flood_water', 'flood_water_foam_mask.jpg')):
        img = g.node('ShaderNodeTexImage', {'image': _image('flood_water', 'foam_mask', 'jpg')}, Vector=g.v('SCALE', pos, scale=0.5)).outputs[0]
        foam = g.m('MULTIPLY', img, g.smooth(w.outputs['Crest'], foam_at * 0.35, foam_at))
    silt = g.noise(pos, 0.5, 5.0)
    g.feed(b, 'Base Color', g.mix(g.mix(lin(murk), lin('#5a553c'), silt), lin('#d8d4c4'), foam))
    g.feed(b, 'Roughness', g.m('MULTIPLY_ADD', foam, 0.5, 0.035))
    g.feed(b, 'IOR', 1.333)
    g.feed(b, 'Transmission Weight', 0.25)
    ripple = g.node('ShaderNodeBump', Height=g.noise(pos, 26.0, 3.0), Distance=0.004, Strength=0.25)
    g.feed(b, 'Normal', ripple.outputs[0])
    return mat


def flood(size=30.0, z=0.0, location=(0, 0), cuts=400, **kw):
    """An animated water plane, sized in metres."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=cuts, y_subdivisions=cuts, size=size, location=(*location, z))
    ob = bpy.context.object
    ob.name = 'SABIT Flood'
    ob.data.materials.append(water_material(**kw))
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


# ------------------------------------------------------------------ atmospheric scattering
def atmosphere(sun_elevation=9.0, sun_rotation=140.0, fog=0.006, fog_height=14.0, anisotropy=0.62, extent=600.0, haze='#ffd9b0', strength=0.12,
               center=(0, 0), sun_lamp=3.2, clouds=0.6):
    """Physical sky, matching sun and a fog volume that thins with height.

    fog is extinction per metre at ground level: 0.002 clear, 0.006 humid evening, 0.02 smoky.
    """
    sc = bpy.context.scene
    world = bpy.data.worlds.new('SABIT Atmosphere')
    world.use_nodes = True
    sc.world = world
    wt = world.node_tree
    wt.nodes.clear()
    g = Graph(wt)
    sky = g.node('ShaderNodeTexSky')
    kinds = [e.identifier for e in sky.bl_rna.properties['sky_type'].enum_items]
    sky.sky_type = next(k for k in ('MULTIPLE_SCATTERING', 'NISHITA') if k in kinds)
    sky.sun_elevation, sky.sun_rotation = math.radians(sun_elevation), math.radians(sun_rotation)
    sky.sun_disc = False
    sky.altitude = 5
    sky.air_density = 1.6
    for attr, val in (('dust_density', 4.0), ('aerosol_density', 3.0), ('ozone_density', 1.4)):
        if hasattr(sky, attr):
            setattr(sky, attr, val)
    air = sky.outputs[0]
    if clouds > 0:
        # Clouds on a flat ceiling: project the view direction, then light the side facing the sun.
        d = g.node('ShaderNodeTexCoord').outputs['Generated']
        dz = g.split(d)[2]
        ceil = g.v('SCALE', d, scale=g.m('DIVIDE', 1.0, g.m('MAXIMUM', g.m('ADD', dz, 0.06), 0.03)))
        ceil = g.v('MULTIPLY', ceil, (0.55, 0.8, 0.0))
        az_ = math.radians(sun_rotation)
        n1 = g.noise(ceil, 1.0, 9.0, 0.6)
        n2 = g.noise(g.v('ADD', ceil, (0.09 * math.sin(az_), 0.09 * math.cos(az_), 0)), 1.0, 9.0, 0.6)
        body = g.m('MULTIPLY', g.smooth(n1, 0.64 - 0.2 * clouds, 0.82 - 0.2 * clouds), g.smooth(dz, 0.0, 0.10))
        lit = g.smooth(g.m('SUBTRACT', n1, n2), -0.04, 0.07)
        air = g.mix(air, g.mix(lin('#8a8794'), lin('#ffd2a2'), lit), g.m('MULTIPLY', body, 0.85))
    bg = g.node('ShaderNodeBackground', Color=air, Strength=strength)
    wt.links.new(bg.outputs[0], g.node('ShaderNodeOutputWorld').inputs['Surface'])

    lamp = bpy.data.lights.new('SABIT Sun', 'SUN')
    lamp.energy, lamp.angle, lamp.color = sun_lamp, math.radians(0.9), lin('#ffc48a')[:3]
    sun = bpy.data.objects.new('SABIT Sun', lamp)
    sc.collection.objects.link(sun)
    el, az = math.radians(sun_elevation), math.radians(sun_rotation)
    to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    sun.rotation_euler = to_sun.to_track_quat('Z', 'Y').to_euler()

    if fog <= 0:
        return sun
    top = fog_height * 6
    bpy.ops.mesh.primitive_cube_add(size=1, location=(*center, top / 2 - 2))
    box = bpy.context.object
    box.name, box.scale, box.display_type = 'SABIT Fog', (extent, extent, top), 'WIRE'
    mat = bpy.data.materials.new('SABIT Height Fog')
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    g = Graph(mat.node_tree)
    pos = g.node('ShaderNodeNewGeometry').outputs['Position']
    z = g.split(pos)[2]
    fall = g.m('EXPONENT', g.m('DIVIDE', g.m('MAXIMUM', z, 0.0), -fog_height))
    drift = g.smooth(g.noise(g.v('MULTIPLY', pos, (0.02, 0.02, 0.06)), 1.0, 3.0), 0.25, 0.75, 0.55, 1.45)
    vol = g.node('ShaderNodeVolumePrincipled', Color=lin(haze), Anisotropy=anisotropy, Density=g.m('MULTIPLY', g.m('MULTIPLY', fall, drift), fog))
    mat.node_tree.links.new(vol.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Volume'])
    box.data.materials.append(mat)
    return sun


# ------------------------------------------------------------------ parallax plates
def parallax_plates(folder=None, camera=None):
    """Builds the layered backdrop as emissive cards, each scaled so the stack lines up from the camera's start point."""
    folder = folder or os.path.join(ROOT, 'parallax')
    spec = json.load(open(os.path.join(folder, 'plates.json')))
    sc = bpy.context.scene
    if camera is None:
        cam = bpy.data.cameras.new('SABIT Parallax Camera')
        cam.angle_x = math.radians(spec['fov_x_deg'])
        cam.clip_end = max(5000, 1.5 * max(l['distance_m'] for l in spec['layers']))
        camera = bpy.data.objects.new('SABIT Parallax Camera', cam)
        camera.rotation_euler = (math.pi / 2, 0, 0)
        sc.collection.objects.link(camera)
        sc.camera = camera
    bpy.context.view_layer.update()      # a new or just-moved camera has no world matrix until this runs
    root = bpy.data.objects.new('SABIT Parallax', None)
    root.matrix_world = camera.matrix_world.copy()
    sc.collection.objects.link(root)
    made = []
    for layer in spec['layers']:
        d = layer['distance_m']
        w = 2 * d * math.tan(math.radians(spec['fov_x_deg']) / 2) * spec['overscan']
        h = w * spec['height'] / spec['width']
        me = bpy.data.meshes.new(layer['name'])
        me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new()
        for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            uv.data[i].uv = c
        ob = bpy.data.objects.new('SABIT ' + layer['name'], me)
        ob.location = (0, 0, -d)
        ob.parent = root
        sc.collection.objects.link(ob)
        mat = bpy.data.materials.new('SABIT ' + layer['name'])
        mat.use_nodes = True
        mat.node_tree.nodes.clear()
        g = Graph(mat.node_tree)
        img = bpy.data.images.load(os.path.join(folder, layer['file']), check_existing=True)
        tx = g.node('ShaderNodeTexImage', {'image': img, 'extension': 'CLIP'})
        mx = g.node('ShaderNodeMixShader', Fac=tx.outputs['Alpha'])
        em = g.node('ShaderNodeEmission', Color=tx.outputs['Color'], Strength=1.0)
        mat.node_tree.links.new(g.node('ShaderNodeBsdfTransparent').outputs[0], mx.inputs[1])
        mat.node_tree.links.new(em.outputs[0], mx.inputs[2])
        mat.node_tree.links.new(mx.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Surface'])
        me.materials.append(mat)
        made.append(ob)
    return camera, made


# ------------------------------------------------------------------ render set-up and demo
def cycles(samples=128, width=1920, height=1080):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = width, height, 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'


def swatch(name, location=(0, 0, 0), size=2.0, cuts=500):
    """A displaced sample tile of a texture set."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=cuts, y_subdivisions=cuts, size=size, location=location)
    ob = bpy.context.object
    ob.name = f'SABIT swatch {name}'
    for p in ob.data.polygons:
        p.use_smooth = True
    tile = json.load(open(os.path.join(TEX, name, f'{name}_info.json')))['tile_m']
    apply(ob, name, relief_scale=size / tile)      # one repeat fills the tile, so relief grows with it
    return ob


def demo():
    """A new scene with every material as a displaced tile, moving water, sky and fog."""
    sc = bpy.context.scene
    if bpy.context.window:
        sc = bpy.data.scenes.new('SABIT Demo')
        bpy.context.window.scene = sc
    cycles(96)
    names = [n for n in sets() if n != 'flood_water']
    for i, n in enumerate(names):
        swatch(n, ((i % 4) * 2.3 - 3.45, (i // 4) * 2.3, 0.12))
    flood(size=60, z=0.0, location=(0, 10))
    atmosphere(center=(0, 0), extent=200, sun_rotation=-25, sun_elevation=12)
    cam = bpy.data.cameras.new('SABIT Demo Camera')
    ob = bpy.data.objects.new('SABIT Demo Camera', cam)
    cam.lens = 30
    ob.location = (0, -6.2, 5.0)
    ob.rotation_euler = (math.radians(53), 0, 0)
    sc.collection.objects.link(ob)
    sc.camera = ob
    return sc


if __name__ == '__main__':
    demo()
