"""Windows of the ocean park: twelve tanks rendered once, and the picture that holds them with the signs (the layout of make_mall_shops.py).

    python make_tanks.py tank KIND OUT.png [samples]     # needs bpy
    python make_mall_shops.py sheet ocean_park DIR       # with OUT.png as DIR/ocean_park_KIND.png

Fish are shapes that look away; nothing is hurt, and there are no mammals.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
W, H, DEEP = 7.0, 2.95, 5.6
# water, how thick, light from above
WATER = {'reef': ((0.03, 0.26, 0.42), 0.20, 1.0), 'deep': ((0.008, 0.07, 0.17), 0.30, 0.45), 'kelp': ((0.04, 0.22, 0.17), 0.24, 0.9), 'jellies': ((0.012, 0.02, 0.10), 0.22, 0.10), 'rays': ((0.05, 0.30, 0.42), 0.17, 1.1),
         'shoal': ((0.015, 0.16, 0.33), 0.20, 0.9), 'wreck': ((0.02, 0.15, 0.20), 0.27, 0.7), 'anemones': ((0.05, 0.28, 0.44), 0.16, 1.1), 'river': ((0.13, 0.17, 0.06), 0.26, 0.9), 'eels': ((0.02, 0.07, 0.12), 0.26, 0.5),
         'seagrass': ((0.06, 0.32, 0.36), 0.18, 1.1), 'ice': ((0.16, 0.36, 0.48), 0.12, 1.3)}


def tank(kind, path, samples=40):
    import bpy
    import sabit_intramuros as si
    import sabit_sealife as sl
    from sabit_intramuros import lin
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sea, thick, sun = WATER[kind]
    g = np.random.default_rng(sum(map(ord, kind)))

    def material(name):
        m = bpy.data.materials.get(name)
        if m:
            return m
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        t, N, K = m.node_tree, m.node_tree.nodes, m.node_tree.links
        b, out = N['Principled BSDF'], N['Material Output']
        c = N.new('ShaderNodeVertexColor')
        c.layer_name = 'Tint'
        geo = N.new('ShaderNodeNewGeometry')
        caus = N.new('ShaderNodeTexVoronoi')                                # bright nets of light on what looks up
        caus.feature, caus.inputs['Scale'].default_value = 'DISTANCE_TO_EDGE', 3.2
        warp = N.new('ShaderNodeTexNoise')
        warp.inputs['Scale'].default_value, warp.inputs['Detail'].default_value = 2.6, 3.0
        mixv = N.new('ShaderNodeVectorMath')
        mixv.operation = 'ADD'
        K.new(geo.outputs['Position'], warp.inputs['Vector'])
        K.new(geo.outputs['Position'], mixv.inputs[0])
        K.new(warp.outputs['Color'], mixv.inputs[1])
        K.new(mixv.outputs[0], caus.inputs['Vector'])
        r = N.new('ShaderNodeMapRange')
        r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = 0.0, 0.16, 1.0 + (0.55 if name == 'sand' else 0.30) * min(1, sun), 0.92
        K.new(caus.outputs['Distance'], r.inputs[0])
        x = N.new('ShaderNodeMix')
        x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
        x.inputs[0].default_value = 1.0
        K.new(c.outputs[0], x.inputs[6])
        K.new(r.outputs[0], x.inputs[7])
        K.new(x.outputs[2], b.inputs['Base Color'])
        b.inputs['Roughness'].default_value = {'fish': 0.3, 'cloth': 0.6}.get(name, 0.75)
        n = N.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = 14.0, 6.0
        u = N.new('ShaderNodeBump')
        u.inputs['Strength'].default_value, u.inputs['Distance'].default_value = {'fish': 0.0, 'cloth': 0.0}.get(name, 0.6), 0.05
        K.new(n.outputs[0], u.inputs['Height'])
        K.new(u.outputs[0], b.inputs['Normal'])
        surf = b.outputs[0]
        if name == 'lit':
            e = N.new('ShaderNodeEmission')
            K.new(c.outputs[0], e.inputs[0])
            e.inputs[1].default_value = 2.2
            surf = e.outputs[0]
        depth = N.new('ShaderNodeCameraData')                                # water between the eye and the thing
        f = N.new('ShaderNodeMath')
        f.operation = 'SUBTRACT'
        f.inputs[1].default_value = 6.5
        K.new(depth.outputs['View Z Depth'], f.inputs[0])
        p = N.new('ShaderNodeMath')
        p.operation, p.inputs[0].default_value = 'POWER', math.exp(-thick)
        q = N.new('ShaderNodeMath')
        q.operation = 'MAXIMUM'
        q.inputs[1].default_value = 0.0
        K.new(f.outputs[0], q.inputs[0])
        K.new(q.outputs[0], p.inputs[1])
        fog = N.new('ShaderNodeEmission')
        up = N.new('ShaderNodeSeparateXYZ')
        K.new(geo.outputs['Position'], up.inputs[0])
        lit = N.new('ShaderNodeMapRange')
        lit.inputs[1].default_value, lit.inputs[2].default_value, lit.inputs[3].default_value, lit.inputs[4].default_value = 0.0, H, 0.18, 1.25
        K.new(up.outputs[2], lit.inputs[0])
        fog.inputs[0].default_value = (*sea, 1)
        K.new(lit.outputs[0], fog.inputs[1])
        s = N.new('ShaderNodeMixShader')
        K.new(p.outputs[0], s.inputs[0])
        K.new(fog.outputs[0], s.inputs[1])
        K.new(surf, s.inputs[2])
        K.new(s.outputs[0], out.inputs[0])
        return m

    old, si.material = si.material, material
    def crust(m_):                                                           # stone grown over: patches of pink, ochre and green
        t = m_.node_tree
        N, K = t.nodes, t.links
        n = N.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Roughness'].default_value = 3.4, 9.0, 0.68
        geo = N.new('ShaderNodeNewGeometry')
        K.new(geo.outputs['Position'], n.inputs['Vector'])
        r = N.new('ShaderNodeValToRGB')
        r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.30, 0.74
        r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (0.25, 0.2, 0.2, 1), (1.7, 1.5, 1.2, 1)
        for p, c in ((0.42, (0.75, 0.62, 0.5, 1)), (0.50, (1.35, 0.62, 0.75, 1)), (0.56, (0.7, 0.8, 0.5, 1)), (0.63, (1.5, 1.0, 0.55, 1))):
            e = r.color_ramp.elements.new(p)
            e.color = c
        K.new(n.outputs[0], r.inputs[0])
        b = N['Principled BSDF']
        was = b.inputs['Base Color'].links[0].from_socket
        x = N.new('ShaderNodeMix')
        x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
        x.inputs[0].default_value = 0.0 if kind in ('ice', 'river') else 1.0
        K.new(was, x.inputs[6])
        K.new(r.outputs[0], x.inputs[7])
        K.new(x.outputs[2], b.inputs['Base Color'])
        bump = next(q for q in N if q.type == 'BUMP')
        bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 1.0, 0.16
        K.new(n.outputs[0], bump.inputs['Height'])
    m = si.Model()
    X, back = W / 2 + 1.0, -DEEP - 5
    nx, nz = 70, 70                                                          # the bed
    xs, zs = np.linspace(-X - 2, X + 2, nx), np.linspace(back, 1.5, nz)
    sand = {'river': '#6b5434', 'deep': '#5c5a58', 'wreck': '#8a8060', 'ice': '#c8dce6', 'eels': '#4a4640', 'jellies': '#0a0c18'}.get(kind, '#cbb88e')
    V = [(x, 0.10 * math.sin(x * 1.3 + 2 * math.sin(z * 0.8)) + 0.04 * math.sin(z * 7 + 2 * math.sin(x * 2.1)) - 0.03 * z, z) for z in zs for x in xs]
    m.add('sand', V, [(j * nx + i, (j + 1) * nx + i, (j + 1) * nx + i + 1, j * nx + i + 1) for j in range(nz - 1) for i in range(nx - 1)], tint=lin(sand), smooth=True)
    m.box('paint', 2 * X + 14, 9, 0.1, (0, 3, back - 0.2), tint=(0.02, 0.03, 0.04))
    def bend(P, n=14):                                                       # a smooth way through the points
        P = np.array([2 * np.array(P[0]) - P[1], *P, 2 * np.array(P[-1]) - P[-2]], float)
        out = []
        for t in np.linspace(0, len(P) - 3 - 1e-6, n):
            i, f = int(t), t % 1
            a, b, c, d = P[i:i + 4]
            out.append(tuple(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)))
        return out
    away = lambda: g.choice((-1, 1)) * g.uniform(1.75, 2.5)                   # headings that turn a little away
    F = lambda n, kind_, size, y0=0.8, y1=2.6, z0=-4.8, z1=-0.8: [sl.fish(m, (g.uniform(-X, X), g.uniform(y0, y1), g.uniform(z0, z1)), away(), size * 1.45 * g.uniform(0.75, 1.25), kind_, None, 'fish', g.uniform(-0.6, 0.6)) for _ in range(n)]
    if kind == 'reef':
        sl.reef(m, -X, X, -5.0, -1.0, 0.05, 3, 2.2, 'stone', 1.35, many=3)
        F(22, 1, 0.24), F(18, 3, 0.22), F(5, 2, 0.16, 0.5, 1.2)
    elif kind == 'deep':
        sl.reef(m, -X, X, -5.0, -1.6, 0.05, 8, 1.6, 'stone', 1.8, (0.12, 0.12, 0.15), 2)
        F(4, 4, 0.9, 0.7, 1.9), F(22, 0, 0.28, 1.4, 2.8, -6, -3)
    elif kind == 'kelp':
        for i in range(30):
            sl.kelp(m, (g.uniform(-X, X), 0, g.uniform(-5.5, -0.7)), g.uniform(2.4, 3.6), i)
        sl.reef(m, -X, X, -3.4, -1.0, 0.05, 5, 1.2, 'stone', many=2)
        F(9, 0, 0.42), F(5, 4, 0.5)
    elif kind == 'jellies':
        for i in range(30):
            z = g.uniform(-5.0, -0.6)
            sl.jelly(m, (g.uniform(-X, X), g.uniform(0.9, 2.8), z), g.uniform(0.10, 0.26), [lin('#7a9cff'), lin('#d88ae0'), lin('#8ae0f0'), lin('#f0a070')][i % 4], i, 'lit', 0.30)
    elif kind == 'rays':
        for x, y, z, a, w, r in ((-1.9, 1.75, -1.9, 1.9, 2.0, -0.55), (1.5, 1.05, -1.5, -1.8, 1.7, 0.6), (0.2, 2.35, -3.6, 2.5, 1.8, 0.35), (3.3, 2.0, -3.2, 1.2, 1.6, -0.4)):
            sl.ray(m, (x, y, z), a, w, 'fish', 0.35, '#4c4e4a', roll=r)
        sl.reef(m, -X, X, -5.4, -3.8, 0.05, 4, 1.5, 'stone', 1.2, many=3)
        F(10, 0, 0.24, 0.5, 2.4)
    elif kind == 'shoal':
        for i in range(210):
            t = g.uniform(0, 2 * math.pi)
            q = 1.45 + g.normal() * 0.34
            sl.fish(m, (0.3 + math.sin(t) * q * 1.75, 1.5 + math.cos(t) * q * 0.68, -3.0 + g.normal() * 0.6), 1.57 + (0.5 if math.cos(t) > 0 else 3.6) + g.normal() * 0.1, g.uniform(0.2, 0.29), 0, None, 'fish', 0.1)
        sl.reef(m, -X, X, -5.0, -3.2, 0.0, 12, 1.4, 'stone', 1.1, many=3)
    elif kind == 'wreck':
        rust = (0.17, 0.085, 0.045)
        for i in range(9):                                                   # ribs of an old wooden boat
            x = -2.9 + i * 0.72
            s = 1 - abs(i - 4) / 7
            m.tube('paint', [(x, 0.0, -3.2), (x, 0.35 * s, -3.2 - 0.9 * s), (x + 0.05, 1.1 * s + 0.2, -3.2 - 1.35 * s), (x + 0.1, 1.9 * s + 0.2, -3.2 - 1.3 * s)], 0.055, 6, rust)
            m.tube('paint', [(x, 0.0, -3.2), (x, 0.3 * s, -3.2 + 0.8 * s), (x + 0.05, 0.7 * s + 0.1, -3.2 + 1.15 * s)], 0.055, 6, rust)
        for y, z in ((0.45, -4.0), (0.85, -4.35), (1.3, -4.5)):
            m.tube('paint', [(-2.6, y * 0.8, z + 0.3), (0, y, z), (2.7, y * 0.8, z + 0.3)], 0.07, 5, np.array(rust) * 1.2)
        m.box('paint', 0.16, 3.2, 0.16, (0.2, 1.3, -3.3), si._turn_y(0.3), rust)
        sl.reef(m, -X, X, -2.4, -1.0, 0.0, 21, 1.2, 'stone', 0.8, many=3)
        F(12, 1, 0.24), F(3, 4, 0.7, 0.5, 1.2), F(16, 0, 0.25, 1.4, 2.7, -5, -3)
    elif kind == 'anemones':
        for i in range(26):
            z = g.uniform(-3.4, -0.7)
            sl.anemone(m, (g.uniform(-X, X), 0.05, z), g.uniform(0.22, 0.42), [lin('#c88ab0'), lin('#d8c08a'), lin('#8ab08a'), lin('#b090d8')][i % 4], i)
        sl.reef(m, -X, X, -5.0, -2.8, 0.0, 9, 1.9, 'stone', 1.2, many=3)
        F(18, 2, 0.2, 0.5, 1.7, -3.6, -0.7), F(8, 3, 0.22, 1.2, 2.6)
    elif kind == 'river':
        for i in range(12):                                                  # roots
            x = g.uniform(-X, X)
            z = g.uniform(-4.6, -1.4)
            m.tube('paint', bend([(x, 3.4, z), (x + g.normal() * 0.2, 2.0, z + 0.2), (x + g.normal() * 0.35, 0.9, z + 0.3), (x + g.normal() * 0.8, -0.15, z + 0.5)]), g.uniform(0.04, 0.10), 9, (0.13, 0.085, 0.05))
        for i in range(16):
            sl.kelp(m, (g.uniform(-X, X), 0, g.uniform(-4, -0.8)), g.uniform(0.5, 1.3), i, hue='#5a8a30')
        for i in range(14):
            sl.rock(m, (g.uniform(-X, X), -0.04, g.uniform(-4, -0.7)), (g.uniform(0.12, 0.4), g.uniform(0.1, 0.28), g.uniform(0.12, 0.3)), i, 'paint', (0.17, 0.14, 0.10))
        F(26, 0, 0.17, 0.7, 2.3), F(3, 4, 0.95, 0.6, 1.8)
    elif kind == 'eels':
        for i in range(9):
            sl.rock(m, (-X + i * 1.05, -0.1, g.uniform(-3.9, -2.4)), (0.9, g.uniform(1.2, 2.7), 0.8), i, 'stone', (0.13, 0.11, 0.11))
        for i in range(5):
            x, z, s = -3.0 + i * 1.5, -1.7 - 0.3 * (i % 2), 1 if i % 2 else -1
            P = [(x, 0.5 + 0.2 * i % 0.7, z - 0.5), (x + s * 0.2, 0.75 + 0.2 * i % 0.7, z), (x + s * 0.55, 0.80 + 0.2 * i % 0.7, z + 0.25), (x + s * 0.85, 1.0 + 0.2 * i % 0.7, z + 0.2)]
            m.tube('fish', bend(P, 18), 0.065, 10, lin(('#7a7a34', '#8a5a2a', '#4a5a6a')[i % 3]))
        sl.reef(m, -X, X, -2.0, -1.0, 0.0, 30, 1.0, 'stone', 0.7, many=2)
        F(8, 3, 0.2)
    elif kind == 'seagrass':
        for i in range(900):
            x, z, h, a = g.uniform(-X, X), g.uniform(-5.4, -0.5), g.uniform(0.35, 0.85), g.uniform(0, 3.1)
            c, s = math.cos(a) * 0.014, math.sin(a) * 0.014
            b = 0.25 * h * math.sin(x * 1.4 + z)
            v = [(x - c, 0, z - s), (x + c, 0, z + s), (x + c + b * 0.4, h * 0.6, z + s), (x - c + b * 0.4, h * 0.6, z - s), (x + b, h, z)]
            m.add('cloth', v, [(0, 1, 2, 3), (3, 2, 4), (3, 2, 1, 0), (4, 2, 3)], tint=lin('#5f9a3c') * g.uniform(0.6, 1.2))
        F(34, 0, 0.2, 0.6, 2.3), F(6, 1, 0.24, 0.6, 1.8)
        sl.ray(m, (1.2, 1.5, -2.8), 2.4, 1.1, 'fish', 0.3, '#6a6048')
    else:                                                                    # ice: a cold hall with nobody in it
        for i in range(24):
            z = g.uniform(-5, -1.0)
            sl.rock(m, (g.uniform(-X, X), -0.08, z), (g.uniform(0.4, 1.2), g.uniform(0.3, 1.5) * (0.4 - z * 0.25), g.uniform(0.4, 0.9)), i + 40, 'paint', (0.62, 0.76, 0.84))
        for i in range(40):
            x, z, l = g.uniform(-X, X), g.uniform(-5, -0.4), g.uniform(0.2, 0.8)
            m.lathe('paint', [(0, -l), (0.05, 0)], 7, (x, 3.05, z), tint=(0.7, 0.85, 0.92))
    m.objects('tank')
    si.material = old
    if 'stone' in bpy.data.materials:
        crust(bpy.data.materials['stone'])
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.samples, s.cycles.use_denoising, s.cycles.max_bounces, s.cycles.sample_clamp_indirect = samples, True, 3, 3.0
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1024, 432, 100
    s.view_settings.view_transform = 'AgX'
    s.view_settings.look = 'AgX - Medium High Contrast'
    s.view_settings.exposure = 0.45
    s.render.image_settings.file_format = 'PNG'
    s.world = bpy.data.worlds.new('w')
    s.world.use_nodes = True
    s.world.node_tree.nodes['Background'].inputs[0].default_value = (*[0.3 + 0.7 * v for v in sea], 1)
    s.world.node_tree.nodes['Background'].inputs[1].default_value = 0.35 * min(1, sun)
    for z, x in ((-1.2, -1.8), (-3.4, 1.6), (-5.4, -0.6)):
        l = bpy.data.lights.new('a', 'AREA')
        l.energy, l.size, l.size_y, l.shape, l.color = 230 * sun, 5.0, 1.2, 'RECTANGLE', (0.86, 0.97, 1.0)
        o = bpy.data.objects.new('a', l)
        o.location = (x, -z, 3.6)
        s.collection.objects.link(o)
    cam = bpy.data.cameras.new('c')
    d, eye = 6.5, 1.62
    cam.sensor_width, cam.lens = 36.0, 36.0 * d / W
    cam.shift_y = (H / 2 - eye) / W
    o = bpy.data.objects.new('c', cam)
    o.location, o.rotation_euler = (0, -d, eye), (math.pi / 2, 0, 0)
    s.collection.objects.link(o)
    s.camera = o
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    tank(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 40)
