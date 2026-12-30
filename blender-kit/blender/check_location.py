"""Checks a finished location before it is handed over. Plain Python: needs numpy and pillow, not Blender.

    python check_location.py binondo            # everything
    python check_location.py binondo textures   # one part: textures, blocks, sheets, look, scope

It reads stages/<location>/brief.json and prints PASS or FAIL for each rule. It cannot judge how a picture looks: open the pictures yourself.
"""
import json
import math
import os
import struct
import subprocess
import sys

import numpy as np
from PIL import Image

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
results = []


def say(ok, what, more=''):
    results.append(ok)
    print('PASS' if ok else 'FAIL', what, '' if ok else more)


def picture(path):
    Image.MAX_IMAGE_PIXELS = None
    return np.asarray(Image.open(path)).astype(np.float32)


def seam(a, axis):
    """How much the jump across the edge stands out from the jumps inside. About 1 is seamless."""
    a = a if axis == 0 else a.swapaxes(0, 1)
    a = a.mean(-1) if a.ndim == 3 else a
    edge = np.abs(a[0] - a[-1]).mean()
    inner = np.abs(np.diff(a, axis=0)).mean(1)
    return edge / max(np.quantile(inner, 0.98), 1e-6)


def textures(b):
    for t in b['textures']:
        n, d = t['name'], os.path.join(KIT, 'textures', t['name'])
        need = ['roughness.jpg', 'normal_gl.png'] + (['basecolor_alpha.png'] if t.get('alpha') else ['basecolor.jpg', 'metallic.jpg', 'ao.jpg', 'orm.jpg', 'height.png', 'info.json'])
        lost = [m for m in need if not os.path.exists(os.path.join(d, f'{n}_{m}'))]
        say(not lost, f'{n}: all maps are there', f'missing {lost}')
        if lost:
            continue
        for m in need:
            if m.endswith('json'):
                info = json.load(open(os.path.join(d, f'{n}_{m}')))
                say(abs(info['tile_m'] - t['tile_m']) < 0.01, f'{n}: tile size is {t["tile_m"]} m', f'is {info["tile_m"]}')
                say(0.3 * t['height_m'] <= info['height_m'] <= 2.5 * t['height_m'], f'{n}: relief is near {t["height_m"]} m', f'is {info["height_m"]}')
                continue
            a = picture(os.path.join(d, f'{n}_{m}'))
            if a.shape[:2] != (2048, 2048):
                say(False, f'{n}_{m} is 2048 x 2048', str(a.shape))
            if t.get('tiles', True):
                s = [seam(a, k) for k in ((0, 1) if t.get('tiles', True) is True else (1,))]
                if max(s) > 1.6:
                    say(False, f'{n}_{m} tiles', f'edge jump {max(s):.1f} times the inner detail')
        if not t.get('alpha'):
            c = picture(os.path.join(d, f'{n}_basecolor.jpg'))
            lo, hi = np.quantile(c, 0.002), np.quantile(c, 0.998)
            say(lo >= 18 and hi <= 246, f'{n}: base colour stays off pure black and white', f'{lo:.0f} to {hi:.0f}')
            h = Image.open(os.path.join(d, f'{n}_height.png'))
            say(h.mode.startswith('I'), f'{n}: height is 16 bit', h.mode)
            say(np.std(picture(os.path.join(d, f'{n}_normal_gl.png'))[..., :2]) > 3, f'{n}: normal map has detail')
        r = picture(os.path.join(d, f'{n}_roughness.jpg')) / 255
        say(t['roughness'][0] - 0.12 <= r.mean() <= t['roughness'][1] + 0.12, f'{n}: mean roughness fits {t["roughness"]}', f'{r.mean():.2f}')
        say(os.path.exists(os.path.join(KIT, 'textures', 'boards', f'{n}_board.jpg')), f'{n}: has a board')


def glb(path):
    """Triangles, box and node names of a .glb, from its header."""
    with open(path, 'rb') as f:
        magic, _, _ = struct.unpack('<III', f.read(12))
        assert magic == 0x46546C67, 'not a glb'
        n, _ = struct.unpack('<II', f.read(8))
        g = json.loads(f.read(n))
    nodes, acc = g.get('nodes', []), g.get('accessors', [])

    def matrix(q):
        if 'matrix' in q:
            return np.array(q['matrix'], float).reshape(4, 4).T
        x, y, z, w = q.get('rotation', (0, 0, 0, 1))
        r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        m = np.eye(4)
        m[:3, :3] = r * np.array(q.get('scale', (1, 1, 1)))
        m[:3, 3] = q.get('translation', (0, 0, 0))
        return m
    tris, lo, hi, names, mats = 0, np.full(3, np.inf), np.full(3, -np.inf), {}, set()

    def walk(i, m):
        nonlocal tris, lo, hi
        q = nodes[i]
        m = m @ matrix(q)
        name = q.get('name', '')
        names[name] = m[:3, 3]
        if 'mesh' in q and not name.startswith('COL_'):
            for p in g['meshes'][q['mesh']]['primitives']:
                a = acc[p['attributes']['POSITION']]
                tris += (acc[p['indices']]['count'] if 'indices' in p else a['count']) // 3
                mats.add(p.get('material'))
                for c in range(8):
                    v = m @ np.array([(a['max'] if c >> k & 1 else a['min'])[k] for k in range(3)] + [1])
                    lo, hi = np.minimum(lo, v[:3]), np.maximum(hi, v[:3])
        for k in q.get('children', ()):
            walk(k, m)
    for r in g['scenes'][g.get('scene', 0)]['nodes']:
        walk(r, np.eye(4))
    return dict(tris=tris, lo=lo, hi=hi, names=names, materials=[x for x in mats if x is not None])


def blocks(b):
    root = os.path.join(KIT, 'stages', b['location'])
    plan = {m['name']: m for m in json.load(open(os.path.join(KIT, b['module_file'])))['modules']}
    total = 0
    for m in b['modules']:
        name = m['name']
        near = None
        for lod, share in ((0, 1.0), (1, 0.6), (2, 0.25)):
            p = os.path.join(root, 'glb', f'{name}_lod{lod}.glb')
            if not os.path.exists(p):
                say(False, f'{name}_lod{lod}.glb exists')
                continue
            total += os.path.getsize(p)
            try:
                g = glb(p)
            except Exception as e:
                say(False, f'{name}_lod{lod}.glb opens', repr(e))
                continue
            near = near or g
            say(0 < g['tris'] <= m['max_triangles'] * share, f'{name} lod{lod}: {g["tris"]} triangles', f'limit {m["max_triangles"] * share:.0f}')
            if lod:
                continue
            w, d = (v / 2 for v in m['size_m'])
            say(g['lo'][0] >= -w - 0.9 and g['hi'][0] <= w + 0.9 and g['lo'][2] >= -d - 0.9 and g['hi'][2] <= d + 0.9, f'{name}: stays inside {m["size_m"]} m', f'{g["lo"].round(1)} to {g["hi"].round(1)}')
            tall = max(i['y'] + i['h'] / 2 for i in plan[name]['items'])
            say(0.7 * tall <= g['hi'][1] <= 1.3 * tall + 1, f'{name}: about {tall:.0f} m tall, Y up', f'{g["hi"][1]:.1f} m')
            count = lambda k: sum(n.startswith(k) for n in g['names'])
            say(count('HOOK_') >= len(plan[name]['hooks']), f'{name}: hook points', f'{count("HOOK_")} of {len(plan[name]["hooks"])}')
            if m['role'] != 'edge':
                say(count('COL_') > 0, f'{name}: has collision shapes')
            bad = [n for n in g['names'] if n.startswith('COL_') and n.split('_')[1] not in ('concrete', 'asphalt', 'metal', 'wood', 'glass')]
            say(not bad, f'{name}: collision surfaces are known', str(bad[:3]))
            say(len(g['materials']) <= 8, f'{name}: at most 8 materials', str(len(g['materials'])))
            if m['role'] == 'base':
                say(count('SPAWN_') >= 8, f'{name}: eight start points', str(count('SPAWN_')))
    for q in b['props'] + b['vehicles']:
        p = os.path.join(root, 'glb', f'prop_{q["name"]}.glb')
        if not os.path.exists(p):
            say(False, f'prop_{q["name"]}.glb exists')
            continue
        total += os.path.getsize(p)
        g = glb(p)
        size, want = g['hi'] - g['lo'], np.array(q['size_m_w_h_d'])
        say(np.all(np.abs(size - want) <= 0.25 * want + 0.15), f'{q["name"]}: size is near {q["size_m_w_h_d"]}', str(size.round(2)))
        say(g['tris'] <= q['max_triangles'], f'{q["name"]}: {g["tris"]} triangles', f'limit {q["max_triangles"]}')
    say(total < 8e6, f'whole location is under 8 MB: {total / 1e6:.1f} MB')


def sheets(b):
    root = os.path.join(KIT, 'stages', b['location'])
    for n in ('module_sheet.jpg', 'prop_sheet.jpg', 'environment_sheet.jpg'):
        p = os.path.join(root, n)
        say(os.path.exists(p) and Image.open(p).size == (3840, 2160), f'{n} is there, 3840 x 2160')
    for t in b['times']:
        for c in ('wide', 'street', 'roof'):
            p = os.path.join(root, 'renders', f'{t}_{c}.jpg')
            if not os.path.exists(p):
                say(False, f'renders/{t}_{c}.jpg exists')
                continue
            a = picture(p)
            say(min(a.shape[1], 1600) == 1600 and a.std() > 8 and (a.max(-1) < 2).mean() < 0.35, f'{t}_{c}.jpg is full size and not black or empty')


def look(b):
    root = os.path.join(KIT, 'stages', b['location'], 'sky')
    for t in b['times']:
        for e in ('_sky.hdr', '_sky.jpg', '_cloud_shadow.png', '_cloud_map.png', '_sky.json'):
            say(os.path.exists(os.path.join(root, t + e)), f'sky/{t}{e} exists')


def scope(b):
    """Only this location's own files have changed since main."""
    r = subprocess.run(['git', 'diff', '--name-only', 'origin/main...HEAD'], cwd=KIT, capture_output=True, text=True)
    if r.returncode:
        return say(False, 'git can compare with origin/main', r.stderr.strip()[:200])
    w = subprocess.run(['git', 'status', '--porcelain', '-uall'], cwd=KIT, capture_output=True, text=True).stdout.splitlines()
    n, own = b['location'], [t['name'] for t in b['textures']]
    allowed = [f'blender-kit/stages/{n}/', f'blender-kit/blender/sabit_{n}.py', f'blender-kit/blender/generate_{n}_textures.py'] + [f'blender-kit/textures/{t}/' for t in own] + [f'blender-kit/textures/boards/{t}_board' for t in own]
    fixed = [f'blender-kit/stages/{n}/{q}' for q in ('brief.json', 'looks.json', 'blockout/modules.json')]
    files = set(r.stdout.split('\n')) | {x[3:].strip('"') for x in w}
    bad = sorted(f for f in files if f and (f in fixed or not any(f.startswith(a) for a in allowed)))
    say(not bad, 'only this location\'s files changed', str(bad[:8]))
    big = [f for f in files if f and os.path.isfile(os.path.join(KIT, '..', f)) and os.path.getsize(os.path.join(KIT, '..', f)) > 50e6]
    say(not big, 'no file over 50 MB', str(big))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    brief = json.load(open(os.path.join(KIT, 'stages', sys.argv[1], 'brief.json')))
    parts = dict(textures=textures, blocks=blocks, sheets=sheets, look=look, scope=scope)
    for p in sys.argv[2:] or parts:
        print(f'--- {p}')
        parts[p](brief)
    print(f'{sum(results)} passed, {len(results) - sum(results)} failed')
    sys.exit(not all(results))
