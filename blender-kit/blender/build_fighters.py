"""Builds the game's three fighters from the sculpts in sabit_fighters.blend: src/assets/fighters_near.glb, which the
game shows close by, and src/assets/fighters.glb, a lighter copy with the same UV layout for further away and for phones.

    python build_fighters.py

Every piece of armour and clothing is thinned by itself, so straps, pads and fingers keep their shape. Jacket and trousers
are cut at the joints with a lap on both sides, what can never be seen is left out, and each fighter gets one UV layout.
The visors and lights (`*_glow`) are taken over from the file as it is. Afterwards every outfit has to be baked again
with bake_outfits.py. Needs the package xatlas for the UV layout.
"""
import itertools
import json
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy                                                                # noqa: E402
import bmesh                                                              # noqa: E402
import numpy as np                                                        # noqa: E402
import xatlas                                                             # noqa: E402
from mathutils import Matrix, Vector                                      # noqa: E402
from mathutils.bvhtree import BVHTree                                     # noqa: E402

import bake_outfits as bo                                                 # noqa: E402
import sabit_outfits as so                                                # noqa: E402

#: glTF has Y up, Blender Z: pose() expects the points as the glTF import turns them
UP = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
HEAD = r'Helmet|Balaclava|Respirator|Filter|Ear |Mask|Scope|Cheek|Cowl'
ARM, FORE, LEG, SHIN = r'Pauldron', r'Bracer|Elbow|Glove|Knuckle', r'Thigh|Leg Strap', r'Knee|Shin|Boot|Sole'
#: pieces that need more, or less, than their size says
RICH = {'Glove': 2.3, 'Helmet': 1.5, 'Mask': 1.6, 'Respirator': 1.7, 'Boot': 1.3, 'Balaclava': 0.6, 'Antenna': 0.3, 'Plate Carrier': 1.3, 'Sole': 0.7, 'Elbow': 0.9, 'Belt Buckle': 0.6, 'Filter': 0.8, 'Cowl': 1.2}
DETAIL = float(os.environ.get('DETAIL', 1150))
#: how far a thinned piece may be off the sculpt, and how deep a lap is tucked in, in metres
FAR, TUCK = float(os.environ.get('FAR', 0.0035)), 0.005
#: heights between which the trousers' parts lap over each other
HIP, KNEE = (0.80, 0.955), (0.46, 0.56)
LIGHT = float(os.environ.get('LIGHT', 0.36))
NEAR = bo.GAME.replace('fighters.glb', 'fighters_near.glb')


def frame(joint):
    return bo.pose(joint) @ UP


def lies(joint, P):
    """The same points in a joint's own space."""
    M = np.array(frame(joint).inverted())
    return P @ M[:3, :3].T + M[:3, 3]


def joints_of(part, side):
    if part in ('Jacket', 'Trousers', 'Leg Strap'):
        return None
    for name, what in (('head', HEAD), ('arm', ARM), ('fore', FORE), ('leg', LEG), ('shin', SHIN)):
        if re.match(what, part):
            return [name if name == 'head' else name + side]
    return ['torso']


def cloth(part, V, F):
    """Jacket and trousers: for each joint its triangles, chosen by their middles, and its points. The parts lap over
    each other; past the joint a lap is tucked in, so that the two layers never lie in the same place."""
    C, out = V[F].mean(1), {}
    if part == 'Leg Strap':                                               # one round the thigh, one or two round the shin
        for s, sign in (('L', 1), ('R', -1)):
            own = C[:, 0] * sign > 0
            out['leg' + s], out['shin' + s] = (own & (C[:, 2] > 0.51), V), (own & (C[:, 2] <= 0.51), V)
        return out
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.zeros_like(V)
    for k in range(3):
        np.add.at(N, F[:, k], n)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)

    def tuck(*past):
        """`past`: how far each point lies beyond the joint, in metres."""
        return V - N * (np.clip(np.max(past, 0) / 0.02, 0, 1) * TUCK)[:, None]
    for s, sign in (('L', 1), ('R', -1)):
        own = C[:, 0] * sign > 0
        if part == 'Jacket':
            a, f, pa, pf = lies('arm' + s, C), lies('fore' + s, C), lies('arm' + s, V), lies('fore' + s, V)
            near, pnear = np.hypot(a[:, 0], a[:, 2]) < 0.115, np.hypot(pa[:, 0], pa[:, 2]) < 0.115
            fore = own & (np.hypot(f[:, 0], f[:, 2]) < 0.115) & (f[:, 1] < 0.035)
            out['arm' + s] = own & near & (a[:, 1] < 0.075) & (f[:, 1] > -0.035), tuck(pa[:, 1] - 0.0275, -pf[:, 1])
            out['fore' + s] = fore, tuck(pf[:, 1])
            t, q = out.get('torso', (np.ones(len(C), bool), V))
            out['torso'] = t & ~(own & near & (a[:, 1] < -0.02)) & ~fore, np.where((pnear & (V[:, 0] * sign > 0))[:, None], tuck(0.0275 - pa[:, 1]), q)
        else:
            out['leg' + s] = own & (C[:, 2] < HIP[1]) & (C[:, 2] > KNEE[0]), tuck(V[:, 2] - 0.905, 0.51 - V[:, 2])
            out['shin' + s] = own & (C[:, 2] < KNEE[1]), tuck(V[:, 2] - 0.51)
            out['torso'] = C[:, 2] > HIP[0], tuck(0.905 - V[:, 2])
    return out


def slit(part, V, F):
    """Cuts the cloth along the edges of its laps, so that they end in a clean line."""
    if part == 'Trousers':
        cuts = [((0, 0, z), (0, 0, 1)) for z in HIP + KNEE]
    elif part == 'Jacket':
        cuts = [(M @ Vector((0, y, 0)), M.to_3x3() @ Vector((0, 1, 0))) for j, ys in (('arm', (0.075, -0.02)), ('fore', (0.035, -0.035))) for y in ys for M in (frame(j + 'L'), frame(j + 'R'))]
    else:
        return V, F
    me = bpy.data.meshes.new('slit')
    me.from_pydata(V.tolist(), [], F.tolist())
    b = bmesh.new()
    b.from_mesh(me)
    for at, up in cuts:
        bmesh.ops.bisect_plane(b, geom=[*b.verts, *b.edges, *b.faces], dist=1e-4, plane_co=at, plane_no=up)
    bmesh.ops.triangulate(b, faces=b.faces)
    b.verts.index_update()
    return np.array([v.co[:] for v in b.verts]), np.array([[v.index for v in f.verts] for f in b.faces])


def thin(o, part):
    """A lighter copy of one piece: points and triangles in the sculpt's space. It keeps as many triangles as it takes
    to stay within FAR of the sculpt."""
    me = o.data.copy()
    w = bpy.data.objects.new('thin', me)
    bpy.context.collection.objects.link(w)
    w.matrix_world = o.matrix_world
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    area = sum(p.area for p in me.polygons) * abs(o.matrix_world.to_scale().x) ** 2
    rich = next((v for k, v in RICH.items() if part.startswith(k)), 1.0)
    w.modifiers.new('t', 'TRIANGULATE')
    d = w.modifiers.new('d', 'DECIMATE')
    d.ratio = min(1.0, (90 + DETAIL * area ** 0.75) * rich / n)
    full = [o.matrix_world @ v.co for v in list(me.vertices)[::max(1, len(me.vertices) // 1500)]]
    while True:
        bpy.context.view_layer.update()
        e = w.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = e.to_mesh()
        V = np.array([(o.matrix_world @ v.co)[:] for v in m.vertices])
        F = np.array([p.vertices[:] for p in m.polygons])
        e.to_mesh_clear()
        tree = BVHTree.FromPolygons([Vector(v) for v in V], F.tolist())
        off = np.percentile([tree.find_nearest(p)[3] for p in full], 97)
        if off < FAR or d.ratio > 0.45:
            break
        d.ratio *= 1.25
    print('PIECE', part, n, '->', len(F), 'off by', round(off * 1000, 1), 'mm', flush=True)
    bpy.data.objects.remove(w)
    return V, F


def seen(V, F, tree):
    """Which triangles can be seen from anywhere outside their own part."""
    i = np.arange(48) + 0.5
    z, a = 1 - 2 * i / 48, i * 2.399963
    S = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    N = np.cross(B - A, C - A)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    out = np.zeros(len(F), bool)
    for q in range(len(F)):
        ways = S[S @ N[q] > 0.12]
        for w in ((1 / 3, 1 / 3, 1 / 3), (0.8, 0.1, 0.1), (0.1, 0.8, 0.1), (0.1, 0.1, 0.8)):
            p = Vector(A[q] * w[0] + B[q] * w[1] + C[q] * w[2] + N[q] * 0.0015)
            if any(tree.ray_cast(p, Vector(d), 0.6)[0] is None for d in ways):
                out[q] = True
                break
    return out


def shape(kind):
    """All triangles of a fighter in the sculpt's space, each with its joint."""
    root = so.sculpt(kind)
    bpy.context.view_layer.update()
    parts = {}
    for o in root.children_recursive:
        if o.type != 'MESH' or 'Visor' in o.data.materials[0].name:
            continue
        name = re.sub(r'\.\d+$', '', o.name[len(kind) + 1:])
        part, side = (name[:-2], name[-1]) if name[-2:] in ('.L', '.R') else (name, '')
        V, F = slit(part, *thin(o, part))
        where = joints_of(part, side)
        for j, (take, P) in ({w: (np.ones(len(F), bool), V) for w in where} if where else cloth(part, V, F)).items():
            if take.any():
                parts.setdefault(j, []).append((P, F[take], o.name))
    for o in [root, *root.children_recursive]:
        o.hide_render = o.hide_viewport = True
    assert set(parts) == set(bo.JOINTS), set(bo.JOINTS) ^ set(parts)
    Vs, Fs, Js, base, whose = [], [], [], 0, {}
    for j in bo.JOINTS:
        V, F, k, own = [], [], 0, []
        for v, f, name in parts[j]:
            own += [name] * len(f)
            V.append(v)
            F.append(f + k)
            k += len(v)
        V, F = np.concatenate(V), np.concatenate(F)
        keep = seen(V, F, BVHTree.FromPolygons([Vector(v) for v in V], F.tolist()))
        print('PART', kind, j, len(F), '-> seen', int(keep.sum()), flush=True)
        whose[j] = [[name, len(list(g))] for name, g in itertools.groupby(np.array(own)[keep].tolist())]
        used, F = np.unique(F[keep], return_inverse=True)
        Vs.append(V[used])
        Fs.append(F.reshape(-1, 3) + base)
        Js += [bo.JOINTS.index(j)] * int(keep.sum())
        base += len(used)
    return np.concatenate(Vs), np.concatenate(Fs), np.array(Js), whose


def lay_out(V, F, J):
    """One UV layout for the whole fighter. The head gets more room, being looked at most."""
    me = bpy.data.meshes.new('low')
    me.from_pydata(V.tolist(), [], F.tolist())
    me.validate()
    assert len(me.polygons) == len(F), 'doubled triangles'
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(58))
    o = bpy.data.objects.new('low', me)
    bpy.context.collection.objects.link(o)
    bigger = np.ones(len(V))
    bigger[F[J == bo.JOINTS.index('head')]] = 1.45
    atlas, how = xatlas.Atlas(), xatlas.PackOptions()
    atlas.add_mesh((V * bigger[:, None]).astype(np.float32), F.astype(np.uint32))
    how.resolution, how.padding, how.bilinear = 2048, 5, True
    atlas.generate(xatlas.ChartOptions(), how)
    _, ids, uv = atlas[0]
    uv_ = uv[ids.reshape(-1)].astype(np.float32)
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv_.ravel())
    n = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get('vector', n)
    uv_, n = uv_.reshape(-1, 3, 2), n.reshape(-1, 3, 3)
    a, b = uv_[:, 1] - uv_[:, 0], uv_[:, 2] - uv_[:, 0]
    print('UV islands', atlas.chart_count, 'filled', round(float(np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2), 3), 'from', uv_.min().round(3), 'to', uv_.max().round(3), flush=True)
    far = lighter(o, J, V, F, n)
    bpy.data.objects.remove(o)
    return (uv_, n), far


def lighter(o, J, V, F, n):
    """A copy with LIGHT times the triangles and the same UV layout. It borrows its normals from the full one, because
    the normal maps are baked for those. Returns corner positions, normals and UVs, and the joint of each triangle."""
    me = o.data
    for j in bo.JOINTS:
        me.materials.append(bpy.data.materials.new(j))
    me.polygons.foreach_set('material_index', J.astype(np.int32))
    d = o.modifiers.new('d', 'DECIMATE')
    d.ratio = LIGHT
    d.use_collapse_triangulate = True
    bpy.context.view_layer.update()
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m = e.to_mesh()
    f = np.array([p.vertices[:] for p in m.polygons])
    P = np.array([v.co[:] for v in m.vertices])[f]
    q = np.array([p.material_index for p in m.polygons])
    t = np.array([x.uv[:] for x in m.uv_layers[0].data]).reshape(-1, 3, 2)
    e.to_mesh_clear()
    N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    ok = np.linalg.norm(N, axis=1) > 1e-9
    P, q, t, N = P[ok], q[ok], t[ok], N[ok]
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    G = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    G /= np.maximum(np.linalg.norm(G, axis=1, keepdims=True), 1e-12)
    out = np.repeat(N[:, None], 3, 1)
    for j in range(len(bo.JOINTS)):
        ids = np.flatnonzero(J == j)
        tree = BVHTree.FromPolygons([Vector(v) for v in V], F[ids].tolist())
        for i in np.flatnonzero(q == j):
            for k in range(3):
                p = P[i, k] * 0.9 + P[i].mean(0) * 0.1
                near = [(h[3], ids[h[2]], h[0]) for h in tree.find_nearest_range(Vector(p), 0.03) if G[ids[h[2]]] @ N[i] > 0.4]
                if near:
                    _, g, at = min(near, key=lambda h: h[0])
                    w = barycentric(np.array(at), *V[F[g]])
                    out[i, k] = w @ n[g]
    out /= np.maximum(np.linalg.norm(out, axis=2, keepdims=True), 1e-9)
    return P, out, t, q


def barycentric(p, a, b, c):
    u, v, w = b - a, c - a, p - a
    uu, uv, vv, wu, wv = u @ u, u @ v, v @ v, w @ u, w @ v
    d = max(uu * vv - uv * uv, 1e-18)
    y, z = (vv * wu - uv * wv) / d, (uu * wv - uv * wu) / d
    r = np.clip([1 - y - z, y, z], 0, 1)
    return r / r.sum()


def glows(path):
    """The visor and light meshes of the file as it is."""
    b = open(path, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    j, blob = json.loads(b[20:20 + n]), b[28 + n:]

    def get(i):
        a, w = j['accessors'][i], {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}
        v = j['bufferViews'][a['bufferView']]
        t, k = np.dtype({5126: '<f4', 5125: '<u4', 5123: '<u2', 5120: 'i1'}[a['componentType']]), w[a['type']]
        step = v.get('byteStride', t.itemsize * k)
        raw = np.frombuffer(blob, np.uint8, step * (a['count'] - 1) + t.itemsize * k, v.get('byteOffset', 0) + a.get('byteOffset', 0))
        rows = np.lib.stride_tricks.as_strided(raw, (a['count'], t.itemsize * k), (step, 1)).copy().reshape(-1).view(t).reshape(-1, k)
        return rows / 127 if a.get('normalized') else rows
    out = {}
    for nd in j['nodes']:
        if nd.get('name', '').endswith('_glow'):
            p = j['meshes'][nd['mesh']]['primitives'][0]
            out[nd['name']] = (get(p['attributes']['POSITION']).astype(float), get(p['attributes']['NORMAL']).astype(float), None, get(p['indices']).reshape(-1, 3).astype(int))
    return out


def write(path, parts):
    j = {'asset': {'version': '2.0', 'generator': 'build_fighters.py'}, 'scene': 0, 'scenes': [{'nodes': []}], 'nodes': [], 'meshes': [], 'accessors': [], 'bufferViews': [], 'extensionsUsed': ['KHR_mesh_quantization'], 'extensionsRequired': ['KHR_mesh_quantization']}
    blob = bytearray()

    def put(a, kind, type_, norm=False, stride=None, target=34962):
        while len(blob) % 4:
            blob.append(0)
        v = {'buffer': 0, 'byteOffset': len(blob), 'byteLength': a.nbytes, 'target': target}
        if stride:
            v['byteStride'] = stride
        blob.extend(a.tobytes())
        j['bufferViews'].append(v)
        j['accessors'].append({'bufferView': len(j['bufferViews']) - 1, 'componentType': kind, 'count': a.size if type_ == 'SCALAR' else len(a), 'type': type_, **({'normalized': True} if norm else {})})
        return len(j['accessors']) - 1
    for name, (P, N, T, F) in parts.items():
        at = {'POSITION': put(P.astype('<f4'), 5126, 'VEC3')}
        j['accessors'][at['POSITION']].update(min=P.astype('<f4').min(0).tolist(), max=P.astype('<f4').max(0).tolist())
        at['NORMAL'] = put(np.concatenate([np.round(N * 127), np.zeros((len(N), 1))], 1).astype('i1'), 5120, 'VEC3', True, 4)
        if T is not None:
            at['TEXCOORD_0'] = put(np.round(np.clip(T, 0, 1) * 65535).astype('<u2'), 5123, 'VEC2', True, 4)
        ids = put(F.astype('<u2').reshape(-1), 5123, 'SCALAR', target=34963)
        j['meshes'].append({'name': name, 'primitives': [{'attributes': at, 'indices': ids}]})
        j['nodes'].append({'name': name, 'mesh': len(j['meshes']) - 1})
        j['scenes'][0]['nodes'].append(len(j['nodes']) - 1)
    while len(blob) % 4:
        blob.append(0)
    j['buffers'] = [{'byteLength': len(blob)}]
    t = json.dumps(j, separators=(',', ':')).encode()
    t += b' ' * (-len(t) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sIII4s', b'glTF', 2, 28 + len(t) + len(blob), len(t), b'JSON') + t + struct.pack('<I4s', len(blob), b'BIN\0') + blob)


def add(parts, kind, P, N, T, J):
    """Splits a fighter by joint, each in its joint's own space, and joins the corners that are alike."""
    for q, joint in enumerate(bo.JOINTS):
        M = np.array(frame(joint).inverted())
        pick = J == q
        p = P[pick].reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        n = N[pick].reshape(-1, 3) @ M[:3, :3].T
        t = T[pick].reshape(-1, 2)
        rows = np.concatenate([np.round(p, 6), np.round(n, 2), np.round(t, 5)], 1)
        _, first, ids = np.unique(rows, axis=0, return_index=True, return_inverse=True)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        parts[f'{kind}_{joint}'] = (p[first], n[first], t[first], ids.reshape(-1, 3))


def main():
    glow = glows(bo.GAME)
    near, far, pieces = {}, dict(glow), {}
    for kind in ('enforcer', 'marksman', 'raider'):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        V, F, J, whose = shape(kind)
        pieces.update({f'{kind}_{j}': w for j, w in whose.items()})
        (uv, n), light = lay_out(V, F, J)
        add(near, kind, V[F], n, uv, J)
        add(far, kind, *light)
        print('FIGHTER', kind, len(F), 'triangles, light', len(light[0]), flush=True)
    for path, parts in ((NEAR, near), (bo.GAME, far)):
        write(path, dict(sorted(parts.items())))
        print('SIZE', os.path.basename(path), os.path.getsize(path) // 1024, 'KB')
    with open(bo.PIECES, 'w') as f:                                       # which triangles came from which piece: bake_outfits.py asks
        json.dump(pieces, f, separators=(',', ':'))


if __name__ == '__main__':
    main()
