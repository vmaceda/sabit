"""Loads every game model of a location into an empty scene and measures it. Prints what is wrong, or that nothing is.

    python check_kit.py intramuros                    # or any other location with a stage.json
"""
import json
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sabit_stage as ss  # noqa: E402

folder = os.path.join(HERE, '..', 'stages', sys.argv[1])
D = json.load(open(os.path.join(folder, 'stage.json')))
bad, seen = [], {}
say = lambda ok, text: ok or bad.append(text)
SURFACE = {'concrete', 'asphalt', 'metal', 'wood', 'glass'}


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


rims = {}
for kind in ('modules', 'pieces', 'props'):
    for m in D[kind]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=os.path.join(folder, m['file']))
        O = {o.name: o for o in bpy.data.objects}
        n = m['name']
        lod = [O.get(f'{n}_LOD{i}') for i in range(3)]
        if not all(lod):
            bad.append(f'{n}: a level of detail is missing')
            continue
        T = [tris(o) for o in lod]
        say(T[0] <= (3000 if kind == 'props' else 25000 * max(1, m.get('size_m', [32])[0] // 32)), f'{n}: {T[0]} triangles')
        say(all(abs(a - b) <= max(4, 0.03 * b) for a, b in zip(T, m['triangles'])), f'{n}: {T} triangles, stage.json says {m["triangles"]}')
        say(T[1] <= 0.52 * T[0] or kind == 'props' and T[1] < 0.9 * T[0], f'{n}: middle level has {T[1] / T[0]:.0%}')
        say(T[2] <= 0.17 * T[0] or T[0] < 2000 and T[2] < 0.3 * T[0] or T[2] < 40, f'{n}: far level has {T[2] / T[0]:.0%}')
        v = np.array([lod[0].matrix_world @ c.co for c in lod[0].data.vertices])
        if kind == 'modules':
            w, d = m['size_m']
            say(abs(np.ptp(v[:, 0]) - w) < 1.5 and abs(np.ptp(v[:, 1]) - d) < 1.5, f'{n}: measures {np.ptp(v, axis=0).round(1)}')
            say(abs(v[:, :2].mean()) < 4 and (-3 if n == 'landmark' else -0.3) < v[:, 2].min() <= 0, f'{n}: is not centred, or its ground is not at 0')
            # direction: the openings must be where the sockets say. Count wall between 1 and 1.6 m up, inside the opening.
            for e in (o for o in O.values() if o.name.startswith('SOCKET_')):
                p = e.matrix_world.translation
                out = (0, 1) if '_N_' in e.name else (1, 0) if '_E_' in e.name else (0, -1) if '_S_' in e.name else (-1, 0)
                q = p - __import__('mathutils').Vector((out[0] * 0.5, out[1] * 0.5, 0))
                say(p.length > 0.1 and p.xy.dot(out) > 15.9, f'{n}: {e.name} is not on its edge')
                hit = lod[0].ray_cast(lod[0].matrix_world.inverted() @ (q + __import__('mathutils').Vector((0, 0, 1.3))), (0, 0, -1))
                solid = any(c.name.startswith('COL_') and all(abs(x) <= 1 for x in c.matrix_world.inverted() @ (q + __import__('mathutils').Vector((0, 0, 1.3)))) for c in O.values())
                if '_wall' not in e.name:
                    say(not solid, f'{n}: {e.name} is blocked')
                    z = (lod[0].matrix_world @ hit[1]).z if hit[0] else None
                    say(z is not None and abs(z) < 0.07, f'{n}: ground at {e.name} is at {z}')
                    t = e.name.split('_')[2]
                    rims.setdefault(t, []).append(round(z or 9, 3))
        for o in O.values():
            if o.name.startswith('COL_'):
                p = o.name.split('_')
                say(p[1] in SURFACE and p[2].split('.')[0].isdigit(), f'{n}: {o.name}')
                say(len(o.data.vertices) in (8, 24, 26, 12, 14, 72, 48, 50) or len(o.data.vertices) <= 80, f'{n}: {o.name} is not a simple shape')
        for s in lod[0].material_slots:
            k = s.material.name.split('.')[0]
            pics = [x.image for x in s.material.node_tree.nodes if x.type == 'TEX_IMAGE']
            seen[k] = max(seen.get(k, 0), len({i.filepath for i in pics}))
            say(all(i and i.size[0] in (512, 1024) for i in pics), f'{n}: {k} has a picture that did not load')
        say(lod[0].data.color_attributes, f'{n}: no colours on the mesh')
sets = {t['name'] for t in D['textures']}
say(all(seen.get(s, 0) == (1 if s == 'leaf_cards' else 3) or s == 'leaf_cards' and seen.get(s) for s in sets), f'pictures per set: {seen}')
print('ground at the openings, metres:', {k: (min(v), max(v), len(v)) for k, v in rims.items()})
mods = {m['name']: m for m in D['modules']}
shut = {}
for seed, s in D['stages'].items():
    say(len(s['cells']) == 25, f'seed {seed}: {len(s["cells"])} cells')
    for i, (name, need) in enumerate(s['cells']):
        for k in range(4):
            c, r = i % 5 + (0, 1, 0, -1)[k], i // 5 + (-1, 0, 1, 0)[k]
            say(need[k] == (s['cells'][r * 5 + c][1][(k + 2) % 4] if 0 <= c < 5 and 0 <= r < 5 else 'w'), f'seed {seed}: cell {i} does not meet its neighbour')
        if name in ('gate', 'postern'):
            continue
        fit = ss.turned(list(mods[('base-b' if i < 5 else 'base-a') if name == 'base' and 'base' not in mods else name]['sockets'].values()), need)
        say(fit is not None, f'seed {seed}: {name} cannot meet {need}')
        for q in (fit or (0, {}))[1].values():
            shut[q] = shut.get(q, 0) + 1
    ids = {p['name'] for p in D['props']}
    say(all(p[0] in ids for p in s['props']), f'seed {seed}: unknown prop')
print(len(D['stages']), 'stages fit together; openings closed:', shut)
print('texture pictures per material:', seen)
print('PROBLEMS' if bad else 'All good', *bad, sep='\n  ')
sys.exit(bool(bad))
