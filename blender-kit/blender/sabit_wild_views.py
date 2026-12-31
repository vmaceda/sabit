"""Quick pictures of the blocks and props of Laot, Palawan and Terraces.

    python sabit_laot.py --block landmark,base OUT_DIR [level]     # from above and at eye height
    python sabit_laot.py --props all OUT_DIR
"""
import importlib
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))


def scene(sun=(0.35, 0.55, 0.75), strength=4.2, size=(900, 560), samples=12):
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.samples, s.cycles.use_denoising, s.cycles.max_bounces, s.cycles.transparent_max_bounces = samples, True, 4, 24
    s.render.resolution_x, s.render.resolution_y = size
    s.render.image_settings.file_format, s.render.image_settings.quality = 'JPEG', 88
    s.view_settings.view_transform = 'AgX'
    s.world = bpy.data.worlds.new('sky')
    s.world.use_nodes = True
    s.world.node_tree.nodes['Background'].inputs[0].default_value = (0.42, 0.55, 0.72, 1)
    s.world.node_tree.nodes['Background'].inputs[1].default_value = 0.9
    l = bpy.data.lights.new('sun', 'SUN')
    l.energy, l.angle, l.color = strength, 0.01, (1, 0.93, 0.82)
    o = bpy.data.objects.new('sun', l)
    s.collection.objects.link(o)
    o.rotation_euler = Vector(sun).to_track_quat('Z', 'Y').to_euler()
    return s


def shot(s, eye, to, lens, path):
    """eye and to in the game's axes."""
    c = bpy.data.cameras.new('cam')
    c.lens, c.clip_end = lens, 3000
    o = bpy.data.objects.new('cam', c)
    s.collection.objects.link(o)
    g = lambda p: Vector((p[0], -p[2], p[1]))
    o.location = g(eye)
    o.rotation_euler = (g(to) - g(eye)).to_track_quat('-Z', 'Y').to_euler()
    s.camera = o
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main(P, place):
    a = sys.argv
    out = a[3]
    os.makedirs(out, exist_ok=True)
    level = int(a[4]) if len(a) > 4 else 0
    P.__dict__.get('LaotModel')
    getattr(P, P.MODEL).level = level
    M = json.load(open(os.path.join(HERE, '..', 'stages', place, 'blockout', 'modules.json')))
    if a[1] == '--block':
        for n in a[2].split(','):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            m = next(q for q in M['modules'] if q['name'] == n)
            r = P.block(m, n)
            print('VIEW', n, r['triangles'], {}, flush=True)
            s = scene()
            hx, hz = m['size'][0] / 2, m['size'][1] / 2
            shot(s, (hx * 0.8, 17, hz * 1.75), (0, 0.5, 0), 30 if hx < 20 else 26, f'{out}/{n}_a.jpg')
            for i, (e, t, l) in enumerate(getattr(P, 'EYES', {}).get(n, [((1.2, 1.75, 15), (-1, 2.0, 0), 22), ((-1.6, 1.75, -4.5), (6, 2.0, 7), 22)])):
                shot(s, e, t, l, f'{out}/{n}_{"bcde"[i]}.jpg')
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        names = list(P.PROPS) if a[2] == 'all' else a[2].split(',')
        s = scene(size=(520, 420), samples=24)
        for i, n in enumerate(names):
            m = getattr(P, P.MODEL)()
            P.PROPS[n][1](m)
            o = m.objects(n)
            o.location = (i * 60, 0, 0)
            bpy.context.view_layer.update()
            v = np.array([o.matrix_world.inverted() @ c.matrix_world @ Vector(b) for c in o.children for b in c.bound_box])
            lo, hi = v.min(0), v.max(0)
            print('VIEW', n, m.triangles(), 'w h d', np.round((hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1]), 2), 'low', round(float(lo[2]), 2), flush=True)
            bpy.ops.mesh.primitive_plane_add(size=50, location=(i * 60, 0, -0.001 if n not in getattr(P, 'AFLOAT', ()) else 0))
            g = bpy.data.materials.get('floor') or bpy.data.materials.new('floor')
            g.use_nodes = True
            g.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (0.24, 0.23, 0.21, 1)
            bpy.context.object.data.materials.append(g)
            c, size = (lo + hi) / 2, float(max(hi - lo))
            d = size * 1.75 + 0.3
            shot(s, (i * 60 + d * 0.62, c[2] + d * 0.42, d * 0.68), (i * 60, float(c[2]), -float(c[1])), 40, f'{out}/{n}.jpg')
