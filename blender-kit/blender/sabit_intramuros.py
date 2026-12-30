"""SABIT Intramuros: finished blocks and props, built on the game's own plan.

    import sabit_stage as ss, sabit_intramuros as si
    mods = ss.load("stages/intramuros/blockout/modules.json")
    si.block(ss.module(mods, "arcade"))            # one finished block, centred on the origin
    si.block(ss.load("stages/intramuros/blockout/stage_2.json"))    # a whole stage
    si.prop("kalesa", (4, 0, 0), turn=0.4)         # one prop; si.PROPS lists them all

Every wall, roof and step stays where the game has it, so cover, hook points and collision still fit.
Metres, Z up. One material per texture set. Colour comes from the `Tint` vertex colour, which .glb files keep.
"""
import json
import math
import os

import bpy
import numpy as np

import sabit_kit as sk
import sabit_stage as ss

CELL = 32.0
LIMIT = 25000                    # triangles in a block, seen from near
TILE = {'adobe_block': 2.0, 'cobble_wet': 2.0, 'clay_roof_tile': 2.0, 'capiz_shell': 0.64, 'lime_plaster': 2.0, 'dark_timber': 2.0, 'rampart_grass': 2.0, 'leaf_cards': 1.0}
ADOBE, PLASTER, TIMBER, SHELL, ROOF, COBBLE, GRASS, LEAF = 'adobe_block', 'lime_plaster', 'dark_timber', 'capiz_shell', 'clay_roof_tile', 'cobble_wet', 'rampart_grass', 'leaf_cards'
METAL, CLOTH, GLOW, DARK, WATER, RUBBER, TOWER = 'metal', 'cloth', 'glow', 'dark', 'water', 'rubber', 'tower'
IRON = (0.022, 0.024, 0.026)
CREAM = (0.80, 0.72, 0.55)
I3 = np.eye(3)


def lin(h):
    v = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def _rnd(*k):
    """The same number between 0 and 1 for the same place, every time."""
    s = math.sin(sum(round(float(v), 2) * m for v, m in zip(k, (12.9898, 78.233, 37.719, 54.13)))) * 43758.5453
    return s - math.floor(s)


# ------------------------------------------------------------------ mesh builder
class _Part:
    def __init__(self):
        self.v, self.f3, self.f4, self.u3, self.u4, self.n3, self.n4, self.c3, self.c4, self.n = [], [], [], [], [], [], [], [], [], 0


def _turn_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def _orient(v, faces):
    """Faces of a convex solid, turned outwards."""
    mid = v.mean(0)
    out = []
    for f in faces:
        p = v[list(f)]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        out.append(tuple(f) if n @ (p.mean(0) - mid) > 0 else tuple(f[::-1]))
    return out


_CORNER = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
_BOX = _orient(_CORNER, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])


def _bevel_faces():
    v = np.array([c - 0.2 * np.where(np.arange(3) == k, 0, c) for c in _CORNER for k in range(3)])
    at = lambda c, k: c * 3 + k
    f = [tuple(at(c, k) for c in q) for q, k in (((0, 1, 3, 2), 0), ((4, 5, 7, 6), 0), ((0, 1, 5, 4), 1), ((2, 3, 7, 6), 1), ((0, 2, 6, 4), 2), ((1, 3, 7, 5), 2))]
    for a in range(8):
        for b in range(a + 1, 8):
            d = np.nonzero(_CORNER[a] != _CORNER[b])[0]
            if len(d) == 1:
                j, k = [i for i in range(3) if i != d[0]]
                f.append((at(a, j), at(b, j), at(b, k), at(a, k)))
    f += [(at(c, 0), at(c, 1), at(c, 2)) for c in range(8)]
    return _orient(v, f)


_BEVEL = _bevel_faces()


class Model:
    """Collects shapes by material, in the game's axes (Y up, north is -Z), and writes one Blender object per material."""

    def __init__(self):
        self.parts, self.stack = {}, [(np.zeros(3), I3)]

    # -- placing
    def push(self, x, y, z, yaw=0.0):
        at, t = self.stack[-1]
        self.stack.append((at + t @ np.array([x, y, z], float), t @ _turn_y(yaw)))

    def pop(self):
        self.stack.pop()

    # -- raw faces
    def add(self, mat, v, faces, at=(0, 0, 0), turn=I3, tint=(1, 1, 1), uv='wall', smooth=False, normal=None):
        """v: corner points. faces: lists of 3 or more. uv: 'wall' (metres), 'grain' (along the longest side) or one pair per corner point."""
        base, t0 = self.stack[-1]
        v = np.asarray(v, float)
        R = t0 @ turn
        w = v @ R.T + base + t0 @ np.asarray(at, float)
        part = self.parts.setdefault(mat, _Part())
        tile = TILE.get(mat, 1.0)
        square = np.allclose(np.abs(R).max(0), 1, atol=1e-3)
        tint = np.asarray(tint, float)
        groups = {3: [], 4: []}
        for f in faces:
            if len(f) <= 4:
                groups[len(f)].append(f)
            else:
                groups[3] += [(f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1)]
        vn = None
        if smooth:
            vn = np.zeros_like(w)
            for k, fs in groups.items():
                if fs:
                    q = np.array(fs)
                    n = np.cross(w[q[:, 1]] - w[q[:, 0]], w[q[:, 2]] - w[q[:, 0]]) + (np.cross(w[q[:, 2]] - w[q[:, 0]], w[q[:, 3]] - w[q[:, 0]]) if k == 4 else 0)
                    for j in range(k):
                        np.add.at(vn, q[:, j], n)
            vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
        for k, fs in groups.items():
            if not fs:
                continue
            q = np.array(fs)
            src = w if square else v
            fn = np.cross(w[q[:, 1]] - w[q[:, 0]], w[q[:, 2]] - w[q[:, 0]])
            if k == 4:
                fn = fn + np.cross(w[q[:, 2]] - w[q[:, 0]], w[q[:, 3]] - w[q[:, 0]])
            fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
            if isinstance(uv, str):
                if uv == 'grain':
                    src = v
                    order = np.argsort(np.ptp(v, axis=0))
                    p = src[q]
                    ln = np.abs(fn @ R)
                    flat = ln.argmax(1)
                    U = np.where((flat == order[0])[:, None], p[..., order[1]], p[..., order[0]])
                    V = np.where((flat == order[2])[:, None], p[..., order[1]], p[..., order[2]])
                    shift = _rnd(*at) if len(at) == 3 else 0
                    uvs = np.stack([U + shift * 2, V + shift * 3.7], -1) / tile
                else:
                    ln = fn if square else fn @ R
                    p = src[q]
                    axis = np.abs(ln).argmax(1)
                    sg = np.sign(np.take_along_axis(ln, axis[:, None], 1))
                    X, Y, Z = p[..., 0], p[..., 1], p[..., 2]
                    a = axis[:, None]
                    uvs = np.stack([np.where(a == 0, -Z * sg, np.where(a == 1, X, X * sg)), np.where(a == 1, -Z, Y)], -1) / tile
            else:
                uvs = np.asarray(uv, float)[q]
            if normal is not None:
                nn = np.asarray(normal, float) @ R.T
                ns = np.broadcast_to(nn, (len(q), k, 3)) if nn.ndim == 1 else nn[q]
            elif smooth:
                ns = vn[q]
            else:
                ns = np.broadcast_to(fn[:, None], (len(q), k, 3))
            c = np.broadcast_to(tint if tint.ndim == 1 else tint[q], (len(q), k, 3))
            for lst, val in zip((part.f3, part.u3, part.n3, part.c3) if k == 3 else (part.f4, part.u4, part.n4, part.c4), (q + part.n, uvs, ns, c)):
                lst.append(np.array(val))
        part.v.append(w)
        part.n += len(w)

    # -- solids
    def box(self, mat, w, h, d, at=(0, 0, 0), turn=I3, tint=(1, 1, 1), bevel=0.0, uv=None, skip=()):
        """skip: sides nobody sees, out of '-x -y -z +x +y +z'."""
        uv = uv or ('grain' if mat == TIMBER else 'wall')
        s = np.array([w, h, d]) / 2
        if bevel:
            b = min(bevel, s.min() * 0.45)
            v = np.array([c * (s - np.where(np.arange(3) == k, 0, b)) for c in _CORNER for k in range(3)])
            self.add(mat, v, _BEVEL, at, turn, tint, uv)
            return
        faces = _BOX
        if skip:
            keep = []
            for f in _BOX:
                m = _CORNER[list(f)].mean(0)
                k = int(np.abs(m).argmax())
                if ('+' if m[k] > 0 else '-') + 'xyz'[k] not in skip:
                    keep.append(f)
            faces = keep
        self.add(mat, _CORNER * s, faces, at, turn, tint, uv)

    def lathe(self, mat, rings, sides, at=(0, 0, 0), turn=I3, tint=(1, 1, 1), caps=(True, True), smooth=True, phase=0.0, squash=1.0):
        """rings: (radius, height) from the bottom up."""
        a = np.arange(sides + 1) / sides * 2 * math.pi + phase
        v, uv, f = [], [], []
        tile = TILE.get(mat, 1.0)
        run = 0.0
        big = max(r for r, _ in rings)
        around = max(1, round(2 * math.pi * big / tile)) if big > 0.5 else 2 * math.pi * big / tile
        for j, (r, y) in enumerate(rings):
            if j:
                run += math.hypot(r - rings[j - 1][0], y - rings[j - 1][1])
            for i in range(sides + 1):
                v.append((math.sin(a[i]) * r, y, math.cos(a[i]) * r * squash))
                uv.append((i / sides * around, run / tile))
        for j in range(len(rings) - 1):
            for i in range(sides):
                p, q = j * (sides + 1) + i, (j + 1) * (sides + 1) + i
                if rings[j][0] < 1e-4:
                    f.append((p, q + 1, q))
                elif rings[j + 1][0] < 1e-4:
                    f.append((p, p + 1, q))
                else:
                    f.append((p, p + 1, q + 1, q))
        v = np.array(v)
        n = None
        if smooth:
            pr = np.array(rings, float)
            d = np.gradient(pr, axis=0) if len(pr) > 2 else np.repeat(pr[1:] - pr[:1], 2, 0)
            nr, ny = d[:, 1], -d[:, 0]
            m = np.maximum(np.hypot(nr, ny), 1e-9)
            n = np.array([(math.sin(t) * nr[j] / m[j], ny[j] / m[j], math.cos(t) * nr[j] / m[j]) for j in range(len(pr)) for t in a])
        self.add(mat, v, f, at, turn, tint, uv, normal=n)
        for k, up in ((0, False), (len(rings) - 1, True)):
            if caps[int(up)] and rings[k][0] > 1e-3:
                ring = [k * (sides + 1) + i for i in range(sides)]
                self.add(mat, v, [tuple(ring if up else ring[::-1])], at, turn, tint)

    def tube(self, mat, pts, r, sides=5, tint=(1, 1, 1)):
        pts = np.asarray(pts, float)
        d = np.gradient(pts, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        v, uv = [], []
        run = 0
        for j, (p, t) in enumerate(zip(pts, d)):
            x = np.cross(t, (0, 1, 0) if abs(t[1]) < 0.9 else (1, 0, 0))
            x /= np.linalg.norm(x)
            y = np.cross(x, t)
            run += np.linalg.norm(p - pts[j - 1]) if j else 0
            for i in range(sides + 1):
                a = i / sides * 2 * math.pi
                v.append(p + r * (math.cos(a) * x + math.sin(a) * y))
                uv.append((i / sides * 0.2, run))
        f = [(j * (sides + 1) + i, (j + 1) * (sides + 1) + i, (j + 1) * (sides + 1) + i + 1, j * (sides + 1) + i + 1) for j in range(len(pts) - 1) for i in range(sides)]
        f = [q[::-1] for q in f] if self._inside(v, f, pts) else f
        self.add(mat, v, f, tint=tint, uv=uv, smooth=True)

    @staticmethod
    def _inside(v, f, pts):
        p = np.array([v[i] for i in f[0]])
        return np.cross(p[1] - p[0], p[2] - p[0]) @ (p.mean(0) - (pts[0] + pts[1]) / 2) < 0

    def sheet(self, mat, w, h, nx, ny, bend, at=(0, 0, 0), turn=I3, tint=(1, 1, 1)):
        """Hanging or stretched cloth. bend(s, t) moves each point out of the flat; s, t run 0..1 across and down."""
        v = [((s - 0.5) * w, -t * h, 0) for t in np.linspace(0, 1, ny + 1) for s in np.linspace(0, 1, nx + 1)]
        v = [np.array(p) + bend(p[0] / w + 0.5, -p[1] / h) for p in v]
        k = nx + 1
        self.add(mat, v, [(j * k + i, (j + 1) * k + i, (j + 1) * k + i + 1, j * k + i + 1) for j in range(ny) for i in range(nx)], at, turn, tint, smooth=True)

    def leaves(self, x, y, z, r, h, n, tint, seed=0, size=None):
        """A ball of leaf cards that face outwards."""
        g = np.random.default_rng(int(abs(x * 71 + y * 13 + z * 37 + seed) * 100) % 2 ** 31)
        size = size or max(0.22, min(1.05, r * 0.56))
        out = g.normal(size=(n, 3))
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        depth = 0.45 + 0.5 * np.sqrt(g.random(n))
        c = np.array([x, y, z]) + out * depth[:, None] * np.array([r, h, r])
        up = out * 0.7 + g.normal(size=(n, 3)) * 0.55
        up /= np.linalg.norm(up, axis=1, keepdims=True)
        side = np.cross(up, g.normal(size=(n, 3)))
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        v = np.stack([c - side * size / 2 - up * size * 0.4, c + side * size / 2 - up * size * 0.4, c + side * size / 2 + up * size * 0.6, c - side * size / 2 + up * size * 0.6], 1).reshape(-1, 3)
        uv = np.tile([(0, 0), (1, 0), (1, 1), (0, 1)], (n, 1))
        tone = (0.55 + 0.45 * depth * (0.6 + 0.4 * out[:, 1])) * g.uniform(0.75, 1.2, n)
        nrm = out * np.array([1, 0.6, 1]) + np.array([0, 0.4, 0])
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
        self.add(LEAF, v, [tuple(range(i * 4, i * 4 + 4)) for i in range(n)], tint=np.repeat(np.asarray(tint)[None] * tone[:, None], 4, 0), uv=uv, normal=np.repeat(nrm, 4, 0))

    # -- result
    def triangles(self):
        return sum(sum(len(q) for q in p.f3) + 2 * sum(len(q) for q in p.f4) for p in self.parts.values())

    def _part_planes(self, gap=0.0012, least=0.01):
        """Faces that lie in the same plane and overlap render black or flicker. The smaller one is set a millimetre proud."""
        V = {k: np.vstack(p.v) for k, p in self.parts.items()}
        found = {}
        for mat, p in self.parts.items():
            if not p.f4:
                continue
            f = np.vstack(p.f4)
            q = V[mat][f]
            lo, hi = q.min(1), q.max(1)
            n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
            size = np.linalg.norm(n, axis=1)
            axis = np.abs(n).argmax(1)
            rows = np.arange(len(f))
            flat = (hi - lo)[rows, axis] < 1e-3
            sign = np.sign(n[rows, axis])
            for r in np.nonzero(flat & (size > least * least))[0]:
                k = int(axis[r])
                o = [x for x in range(3) if x != k]
                d = (hi - lo)[r, o]
                if d.min() < least or abs(size[r] - d[0] * d[1]) > 0.02 * d[0] * d[1] or (k == 1 and sign[r] < 0):
                    continue
                found.setdefault((k, sign[r]), []).append((size[r], lo[r, k], *lo[r, o], *hi[r, o], mat, f[r]))
        for (k, sign), L in found.items():
            L.sort(key=lambda x: -x[0])
            P = np.array([x[1:6] for x in L])
            for i in range(1, len(L)):
                w = np.minimum(P[:i, 3:], P[i, 3:]) - np.maximum(P[:i, 1:3], P[i, 1:3])
                near = P[:i, 0][(w > least).all(1) & (np.abs(P[:i, 0] - P[i, 0]) < gap * 12)]
                at, step = P[i, 0], 0
                while step < 12 and near.size and np.abs(near - at).min() < gap * (0.5 if step == 0 else 0.75):
                    step += 1
                    at = P[i, 0] + sign * gap * step
                if step:
                    V[L[i][6]][L[i][7], k] += sign * gap * step
                    P[i, 0] = at
        for mat, p in self.parts.items():
            p.v = [V[mat]]

    def objects(self, name, parent=None):
        self._part_planes()
        self._part_planes()                                                   # again, for faces moved onto a new neighbour
        root = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(root)
        root.parent = parent
        for mat, p in self.parts.items():
            v = np.vstack(p.v)
            v = np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)
            f3 = np.vstack(p.f3) if p.f3 else np.zeros((0, 3), int)
            f4 = np.vstack(p.f4) if p.f4 else np.zeros((0, 4), int)
            join = lambda a, b, k: np.vstack([np.concatenate(q).reshape(-1, k) for q in (a, b) if q])
            uv, nn, col = join(p.u3, p.u4, 2), join(p.n3, p.n4, 3), join(p.c3, p.c4, 3)
            me = bpy.data.meshes.new(f'{name} {mat}')
            me.vertices.add(len(v))
            me.vertices.foreach_set('co', v.ravel())
            me.loops.add(f3.size + f4.size)
            me.loops.foreach_set('vertex_index', np.concatenate([f3.ravel(), f4.ravel()]))
            me.polygons.add(len(f3) + len(f4))
            me.polygons.foreach_set('loop_start', np.concatenate([np.arange(len(f3)) * 3, f3.size + np.arange(len(f4)) * 4]))
            me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.ravel())
            me.color_attributes.new('Tint', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', np.hstack([col, np.ones((len(col), 1))]).ravel())
            me.update(calc_edges=True)
            me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
            me.normals_split_custom_set(np.stack([nn[:, 0], -nn[:, 2], nn[:, 1]], 1).tolist())
            me.materials.append(material(mat))
            o = bpy.data.objects.new(f'{name} {mat}', me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
        return root


# ------------------------------------------------------------------ materials
def material(name):
    key = f'SABIT Intramuros {name}'
    m = bpy.data.materials.get(key)
    if m:
        return m
    if name in TILE and name != LEAF:
        m = sk.pbr(name, relief='bump', weather={SHELL: 0.0, COBBLE: 0.0, ADOBE: 0.55}.get(name, 0.22))
    else:
        m = bpy.data.materials.new(key)
        m.use_nodes = True
    m.name = key
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    tint = t.nodes.new('ShaderNodeVertexColor')
    tint.layer_name = 'Tint'
    colour = b.inputs['Base Color']

    def times(a, c, fac=1.0, mode='MULTIPLY'):
        x = t.nodes.new('ShaderNodeMix')
        x.data_type, x.blend_type = 'RGBA', mode
        x.inputs[0].default_value = fac
        for s, q in ((x.inputs[6], a), (x.inputs[7], c)):
            if isinstance(q, tuple):
                s.default_value = q
            else:
                t.links.new(q, s)
        return x
    if colour.links:
        t.links.new(times(colour.links[0].from_socket, tint.outputs[0]).outputs[2], colour)
    else:
        t.links.new(tint.outputs[0], colour)
    if name == COBBLE:
        # Some of the street has dried, so the puddles do not come back every two metres.
        pos = t.nodes.new('ShaderNodeNewGeometry')
        noise = t.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 0.11
        noise.inputs['Detail'].default_value = 5
        t.links.new(pos.outputs['Position'], noise.inputs['Vector'])
        dry = t.nodes.new('ShaderNodeMapRange')
        dry.inputs[1].default_value, dry.inputs[2].default_value = 0.40, 0.52
        t.links.new(noise.outputs[0], dry.inputs[0])
        x = times(colour.links[0].from_socket, (1.55, 1.45, 1.3, 1))
        x.clamp_result = False
        t.links.new(dry.outputs[0], x.inputs[0])
        t.links.new(x.outputs[2], colour)
        pool = t.nodes.new('ShaderNodeTexImage')
        pool.image = sk._image(COBBLE, 'puddle_mask', 'jpg')
        both = t.nodes.new('ShaderNodeMath')
        both.operation = 'MULTIPLY'
        t.links.new(dry.outputs[0], both.inputs[0])
        t.links.new(pool.outputs[0], both.inputs[1])
        z = times(colour.links[0].from_socket, (2.3, 2.2, 2.0, 1))
        t.links.new(both.outputs[0], z.inputs[0])
        t.links.new(z.outputs[2], colour)
        r = b.inputs['Roughness']
        y = times(r.links[0].from_socket, (0.72, 0.72, 0.72, 1), mode='MIX')
        t.links.new(dry.outputs[0], y.inputs[0])
        t.links.new(y.outputs[2], r)
    if name == LEAF:
        img = t.nodes.new('ShaderNodeTexImage')
        img.image = bpy.data.images.load(os.path.join(sk.TEX, LEAF, f'{LEAF}_basecolor.png'), check_existing=True)
        t.links.new(times(img.outputs[0], tint.outputs[0]).outputs[2], colour)
        t.links.new(img.outputs[1], b.inputs['Alpha'])
        b.inputs['Roughness'].default_value = 0.55
        if 'Transmission Weight' in b.inputs:
            b.inputs['Subsurface Weight'].default_value = 0.0
    look = {METAL: (0.42, 1.0), CLOTH: (0.88, 0.0), DARK: (0.25, 0.0), WATER: (0.04, 0.0), RUBBER: (0.75, 0.0)}.get(name)
    if look:
        b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value = look
    if name == TOWER:
        # The modern city far away: floors and windows from position alone.
        g = sk.Graph(t)
        geo = g.node('ShaderNodeNewGeometry')
        x, y, z = g.split(geo.outputs['Position'])
        n = g.split(geo.outputs['Normal'])
        along = g.m('ADD', g.m('MULTIPLY', x, g.m('ABSOLUTE', n[1])), g.m('MULTIPLY', y, g.m('ABSOLUTE', n[0])))
        cell = lambda v, k: g.m('FRACT', g.m('DIVIDE', v, k))
        win = g.m('MULTIPLY', g.m('LESS_THAN', cell(z, 3.4), 0.56), g.m('LESS_THAN', cell(along, 2.7), 0.72))
        win = g.m('MULTIPLY', win, g.m('LESS_THAN', g.m('ABSOLUTE', n[2]), 0.5))
        rand = g.node('ShaderNodeTexWhiteNoise', {'noise_dimensions': '2D'}, Vector=g.xyz(g.m('FLOOR', g.m('DIVIDE', along, 2.7)), g.m('FLOOR', g.m('DIVIDE', z, 3.4)))).outputs[0]
        g.feed(b, 'Base Color', g.mix(g.mix(tint.outputs[0], (0.50, 0.49, 0.47, 1), 1.0, 'MULTIPLY'), (0.05, 0.065, 0.08, 1), g.m('MULTIPLY', win, 0.9)))
        g.feed(b, 'Roughness', g.m('SUBTRACT', 0.85, g.m('MULTIPLY', win, 0.70)))
        g.feed(b, 'Emission Color', (1.0, 0.72, 0.40, 1))
        g.feed(b, 'Emission Strength', g.m('MULTIPLY', win, g.m('GREATER_THAN', rand, 0.86)))
    if name == GLOW:
        t.links.new(tint.outputs[0], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = 2.4
    return m


# ------------------------------------------------------------------ walls with openings
def _side(n):
    """Frame of a wall: s to the right, y up, n out of it."""
    n = np.asarray(n, float)
    return np.stack([np.cross((0, 1, 0), n), (0, 1, 0), n], 1)


def _rects(m, mat, tint, at, R, rects):
    v, f = [], []
    for a0, a1, y0, y1 in rects:
        if a1 - a0 > 0.005 and y1 - y0 > 0.005:
            k = len(v)
            v += [(a0, y0, 0), (a1, y0, 0), (a1, y1, 0), (a0, y1, 0)]
            f.append((k, k + 1, k + 2, k + 3))
    if f:
        m.add(mat, v, f, at, R, tint)


def _reveal(m, mat, tint, at, R, line, depth):
    """Inside faces of an opening. line goes round it with the hole on its left."""
    v = [(a, y, z) for a, y in line for z in (0, -depth)]
    m.add(mat, v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(line) - 1)], at, R, tint)


def _hole(m, mat, tint, at, R, a0, a1, h, o0, o1, p0, p1, depth):
    _rects(m, mat, tint, at, R, [(a0, o0, 0, h), (o1, a1, 0, h), (o0, o1, 0, p0), (o0, o1, p1, h)])
    _reveal(m, mat, tint, at, R, [(o0, p0), (o0, p1), (o1, p1), (o1, p0), (o0, p0)][::-1], depth)


def _arch(m, mat, tint, at, R, a0, a1, h, half, spring, depth, seg=8, trim=None):
    """Wall with a round-headed doorway in its middle."""
    c = (a0 + a1) / 2
    _rects(m, mat, tint, at, R, [(a0, c - half, 0, h), (c + half, a1, 0, h)])
    arc = [(c - math.cos(i / seg * math.pi) * half, spring + math.sin(i / seg * math.pi) * half) for i in range(seg + 1)]
    v = [p for a, y in arc for p in ((a, y, 0), (a, h, 0))]
    m.add(mat, v, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(seg)], at, R, tint)
    _reveal(m, mat, tint, at, R, ([(c - half, 0)] + arc + [(c + half, 0)])[::-1], depth)
    if trim:
        for i in range(seg):
            a = (i + 0.5) / seg * math.pi
            r = half + 0.13
            t = np.array([[math.sin(a), -math.cos(a), 0], [math.cos(a), math.sin(a), 0], [0, 0, 1]])
            big = i in (seg // 2, seg // 2 - 1)
            m.box(*trim[:1], math.pi * r / seg + 0.01, 0.26 + 0.06 * big, 0.12 + 0.04 * big, at=np.asarray(at) + R @ np.array([c - math.cos(a) * r, spring + math.sin(a) * r, 0.02]), turn=R @ t, tint=trim[1], skip=('-z',))
        for s in (-1, 1):
            m.box(trim[0], 0.26, spring, 0.12, at=np.asarray(at) + R @ np.array([c + s * (half + 0.13), spring / 2, 0.02]), turn=R, tint=trim[1], skip=('-z', '-y'))
            m.box(trim[0], 0.36, 0.14, 0.18, at=np.asarray(at) + R @ np.array([c + s * (half + 0.13), spring, 0.03]), turn=R, tint=trim[1], skip=('-z',))
    return c


DOORS = ['#4e3322', '#35524a', '#2f4a5c', '#6a3226']


def ground_floor(m, i, blocked):
    """Stone storey: carriage doors, barred windows and plain wall, one per bay."""
    pick = _rnd(i['x'], i['z'], i['w'])
    stone = pick < 0.55
    mat = ADOBE if stone else PLASTER
    tint = lin(i['color']) / lin('#f2ead9') * (1.12 if stone else 0.86)
    trim = (PLASTER, lin('#cfc3ab') * 1.1)
    door = lin(DOORS[int(pick * 97) % len(DOORS)])
    for at, R, a0, a1, h, open_, k in _bays(i, blocked):
        w = a1 - a0
        r = _rnd(at[0] + a0, at[2] + a1, k)
        P = lambda s, y, n: np.asarray(at) + R @ np.array([s, y, n])
        c = (a0 + a1) / 2
        if not open_ or w < 1.7 or r > 0.84:
            _rects(m, mat, tint, at, R, [(a0, a1, 0, h)])
        elif r < 0.36 and w > 2.9:
            half, spring, dep = 1.0, 1.85, 0.34
            _arch(m, mat, tint, at, R, a0, a1, h, half, spring, dep, 8, trim)
            arc = [(-half, 0)] + [(-math.cos(q / 8 * math.pi) * half, spring + math.sin(q / 8 * math.pi) * half) for q in range(9)] + [(half, 0)]
            m.add(TIMBER, [(a, y, 0) for a, y in arc], [tuple(range(len(arc)))[::-1]], P(c, 0, -0.26), R, door / lin('#5d4029') * 0.9, uv=[(a / 2, y / 2) for a, y in arc])
            for s in (-1, 1):
                for y, hh in ((0.18, 0.2), (1.0, 0.14), (1.78, 0.14)):
                    m.box(TIMBER, 0.86, hh, 0.06, P(c + s * 0.5, y, -0.235), R, door / lin('#5d4029'), skip=('-z',))
                m.box(TIMBER, 0.09, 1.9, 0.07, P(c + s * 0.055, 0.95, -0.23), R, door / lin('#5d4029'), skip=('-z', '-y'))
                m.box(METAL, 0.05, 0.16, 0.05, P(c + s * 0.14, 1.12, -0.18), R, IRON)
        else:
            o, y0, y1 = min(1.3, w - 0.8) / 2, 1.15, 2.75
            _hole(m, mat, tint, at, R, a0, a1, h, c - o, c + o, y0, y1, 0.24)
            for s in (-1, 1):
                m.box(trim[0], 0.16, y1 - y0 + 0.36, 0.09, P(c + s * (o + 0.08), (y0 + y1) / 2, 0.025), R, trim[1], skip=('-z',))
            m.box(trim[0], 2 * o + 0.5, 0.18, 0.2, P(c, y1 + 0.16, 0.06), R, trim[1], skip=('-z',))
            m.box(trim[0], 2 * o + 0.5, 0.14, 0.24, P(c, y0 - 0.07, 0.08), R, trim[1], skip=('-z',))
            _panes(m, P(c, y0, -0.2), R, 2 * o, y1 - y0)
            for b in range(5):
                m.box(METAL, 0.026, y1 - y0, 0.026, P(c - o + (b + 0.5) / 5 * 2 * o, (y0 + y1) / 2, -0.06), R, IRON, skip=('-y', '+y', '-z'))
            for y in (y0 + 0.4, y1 - 0.4):
                m.box(METAL, 2 * o, 0.034, 0.022, P(c, y, -0.045), R, IRON, skip=('-x', '+x', '-z'))
        if open_:
            m.box(trim[0], w, 0.42, 0.07, P(c, 0.21, 0.03), R, trim[1] * 0.8, skip=('-z', '-y', '-x', '+x')) if not (r < 0.36 and w > 2.9) else [
                m.box(trim[0], (w - 2.52) / 2, 0.42, 0.07, P(c + s * (w + 2.52) / 4, 0.21, 0.03), R, trim[1] * 0.8, skip=('-z', '-y')) for s in (-1, 1)]


def _panes(m, at, R, w, h):
    """Shell panes that always come out whole."""
    nx, ny = max(1, round(w / 0.08)), max(1, round(h / 0.08))
    o = int(_rnd(*at) * 8)
    m.add(SHELL, [(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, h, 0), (-w / 2, h, 0)], [(0, 1, 2, 3)], at, R, uv=[((o + a) / 8, (o + b) / 8) for a, b in ((0, 0), (nx, 0), (nx, ny), (0, ny))])


def upper_floor(m, i, blocked, lean=False):
    """Timber storey: sliding shell windows over a row of balusters."""
    wash = lin(i['color']) / 0.80
    dark = np.array([1.0, 1.0, 1.0])
    panel = _rnd(i['z'], i['x'], 3) < 0.45                       # some houses are boarded, some plastered
    mat, tint = (TIMBER, np.array([1.25, 1.2, 1.1])) if panel else (PLASTER, wash)
    for at, R, a0, a1, h, open_, k in _bays(i, blocked):
        w = a1 - a0
        P = lambda s, y, n: np.asarray(at) + R @ np.array([s, y, n])
        c = (a0 + a1) / 2
        if not open_ or w < 1.8:
            _rects(m, PLASTER, wash, at, R, [(a0, a1, 0, h)])
            continue
        o = w / 2 - 0.32
        lo, hi, v0, v1 = 1.08, 2.66, 0.26, 0.92
        _rects(m, mat, tint, at, R, [(a0, c - o, 0, h), (c + o, a1, 0, h), (c - o, c + o, 0, v0), (c - o, c + o, v1, lo), (c - o, c + o, hi, h)])
        for y0, y1 in ((lo, hi), (v0, v1)):
            _reveal(m, TIMBER, dark, at, R, [(c - o, y0), (c - o, y1), (c + o, y1), (c + o, y0), (c - o, y0)][::-1], 0.3)
        m.add(DARK, [(-o, v0, 0), (o, v0, 0), (o, hi, 0), (-o, hi, 0)], [(0, 1, 2, 3)], P(c, 0, -0.42), R, (0.012, 0.010, 0.009))
        n = max(2, round(2 * o / 0.75))
        pw = 2 * o / n
        gap = int(_rnd(at[0], c, k) * (n + 2))                    # which leaf stands open, if any
        for q in range(n):
            s = c - o + (q + 0.5) * pw
            if q == gap:
                continue
            _panes(m, P(s, lo, -0.10 - 0.05 * (q % 2)), R, pw - 0.02, hi - lo)
            m.box(TIMBER, 0.06, hi - lo, 0.05, P(s - pw / 2 + 0.03, (lo + hi) / 2, -0.08 - 0.05 * (q % 2)), R, dark, skip=('-y', '+y', '-z'))
        for y in (lo + 0.03, hi - 0.03):
            m.box(TIMBER, 2 * o, 0.07, 0.16, P(c, y, -0.08), R, dark, skip=('-x', '+x', '-z'))
        nb = max(3, round(2 * o / (0.8 if lean else 0.5)))
        for q in range(nb):
            m.lathe(TIMBER, [(0.030, 0), (0.046, 0.22), (0.026, v1 - v0)], 3 if lean else 4, P(c - o + (q + 0.5) / nb * 2 * o, v0, -0.09), R, dark * 1.15, caps=(False, False), phase=math.pi / 4)
        # Fretwork over the window: air gets in even when it is shut.
        m.box(TIMBER, 2 * o, 0.34, 0.05, P(c, hi + 0.42, 0.015), R, dark * 0.9, skip=('-z',))
        nf = 0 if lean else max(3, round(2 * o / 0.36))
        for q in range(nf):
            m.add(DARK, [(0, -0.11, 0), (0.09, 0, 0), (0, 0.11, 0), (-0.09, 0, 0)], [(0, 1, 2, 3)], P(c - o + (q + 0.5) / nf * 2 * o, hi + 0.42, 0.043), R, (0.015, 0.012, 0.01))


def _bays(i, blocked):
    turn = ss._turn(i['yaw'])
    at = np.array([i['x'], i['y'] - i['h'] / 2, i['z']])
    for k, (n, off, length) in enumerate((((0, 0, 1), i['d'] / 2, i['w']), ((0, 0, -1), i['d'] / 2, i['w']), ((1, 0, 0), i['w'] / 2, i['d']), ((-1, 0, 0), i['w'] / 2, i['d']))):
        out = np.round(turn @ np.array(n, float))
        R = _side(out)
        o = at + out * off
        count = max(1, round(length / 4))
        for b in range(count):
            a0, a1 = -length / 2 + b * length / count, -length / 2 + (b + 1) * length / count
            mid = o + R @ np.array([(a0 + a1) / 2, i['h'] / 2, 0.5])
            yield o, R, a0, a1, i['h'], not blocked(mid, out, o), k


def _blocked(items):
    """Says whether a wall looks into another building, or stands on the edge of its cell."""
    boxes = []
    for i in items:
        mat = i['material'].partition('#')[0]
        if i['shape'] in ('box', 'facade') and mat in ('adobe', 'capiz', 'stoneface', 'concrete') and i['h'] > 2 and not i['rx'] and not i['rz']:
            t = abs(math.sin(i['yaw'])) > 0.7
            w, d = (i['d'], i['w']) if t else (i['w'], i['d'])
            boxes.append((i['x'] - w / 2, i['x'] + w / 2, i['y'] - i['h'] / 2, i['y'] + i['h'] / 2, i['z'] - d / 2, i['z'] + d / 2))
    b = np.array(boxes).reshape(-1, 6)

    def test(p, out, wall):
        k = 0 if abs(out[0]) > 0.5 else 2
        if abs((wall[k] + CELL / 2 + CELL / 2) % CELL - CELL / 2) < 0.12:
            return True
        return bool(((b[:, 0] < p[0]) & (p[0] < b[:, 1]) & (b[:, 2] < p[1]) & (p[1] < b[:, 3]) & (b[:, 4] < p[2]) & (p[2] < b[:, 5])).any())
    return test


# ------------------------------------------------------------------ roofs
def roof(m, w, d, at, R, tint, eave=True, lean=False):
    """Tiled slope. Local x runs along the ridge, z down the slope, y out of it. Covers sit where the texture has them."""
    p = 2 / 9
    k0, k1 = math.ceil((-w / 2) / p - 0.36), math.floor((w / 2) / p + 0.36)
    prof = [(-0.42, 0.010), (-0.20, 0.068), (0.20, 0.068), (0.42, 0.010)]
    xs = [(max(-w / 2, min(w / 2, (k + a) * p)), y) for k in range(k0, k1 + 1) for a, y in prof] + [(w / 2, 0.010)]
    xs = [q for j, q in enumerate(xs) if j == 0 or q[0] > xs[j - 1][0] + 1e-4]
    top = 0.03
    n = len(xs)
    v = [(x, y + top, z) for z in (-d / 2, d / 2) for x, y in xs]
    uv = [(x / 2, -z / 2) for z in (-d / 2, d / 2) for x, _ in xs]
    m.add(ROOF, v, [(j, n + j, n + j + 1, j + 1) for j in range(n - 1)], at, R, tint, uv=uv, normal=(0, 1, 0))
    if not eave:
        return
    # Mortar behind the open ends of the tiles, then the boards and rafters that carry them.
    m.add(PLASTER, [(-w / 2, -0.02, d / 2 - 0.04), (w / 2, -0.02, d / 2 - 0.04), (w / 2, top + 0.066, d / 2 - 0.04), (-w / 2, top + 0.066, d / 2 - 0.04)], [(0, 1, 2, 3)], at, R, (0.10, 0.07, 0.055))
    put = lambda x, y, z: np.asarray(at) + R @ np.array([x, y, z])
    m.box(TIMBER, w, 0.05, d, put(0, -0.01, 0), R, (0.8, 0.8, 0.8), skip=('+y', '+z'))
    m.box(TIMBER, w, 0.15, 0.05, put(0, -0.09, d / 2 - 0.05), R, (0.9, 0.9, 0.9), skip=('+y',))
    k = 0 if lean else max(2, round(w / 1.5))
    for q in range(k):
        m.box(TIMBER, 0.09, 0.12, 0.75, put(-w / 2 + (q + 0.5) / k * w, -0.09, d / 2 - 0.46), R, (0.75, 0.75, 0.75), skip=('+y', '-z'))


def ridge(m, length, at, R, tint, step=0.42):
    """Overlapping half-round caps along x."""
    n = max(1, round(length / step))
    s = length / n
    for q in range(n):
        x = -length / 2 + q * s
        pts = [(math.cos(a) * r, math.sin(a) * r * 0.8, xx) for xx, r in ((x - 0.03, 0.17), (x + s + 0.02, 0.205)) for a in np.linspace(math.pi, 0, 5)]
        v = [(xx, y - 0.02, z) for z, y, xx in pts]
        uv = [((a / 4 - 0.5) * 0.6 / 9, (0.02 + e * 0.13) + (q % 6) / 6) for e in (1, 0) for a in range(5)]
        m.add(ROOF, v, [(j, j + 1, 5 + j + 1, 5 + j) for j in range(4)], at, R, np.asarray(tint) * (0.85 + 0.3 * _rnd(q, *at[:2])), uv=uv, smooth=True)


# ------------------------------------------------------------------ small parts
def lantern(m, x, y, z, w=0.3, h=0.42):
    m.box(GLOW, w * 0.74, h * 0.82, w * 0.74, (x, y, z), tint=lin('#ffcf86'))
    for a in (-1, 1):
        for b in (-1, 1):
            m.box(METAL, 0.025, h, 0.025, (x + a * w * 0.42, y, z + b * w * 0.42), tint=IRON, skip=('-y', '+y'))
    m.lathe(METAL, [(w * 0.78, h / 2), (w * 0.2, h / 2 + 0.13), (0.03, h / 2 + 0.2)], 4, (x, y, z), tint=IRON, phase=math.pi / 4, smooth=False)
    m.box(METAL, w * 0.95, 0.03, w * 0.95, (x, y - h / 2, z), tint=IRON)


def cannon_barrel(m, at, R, k=1.0):
    q = [(0.05, -1.52), (0.085, -1.47), (0.06, -1.40), (0.19, -1.33), (0.265, -1.28), (0.265, -1.20), (0.235, -1.18), (0.225, -0.62), (0.25, -0.60), (0.25, -0.54), (0.215, -0.52), (0.165, 1.02), (0.19, 1.05), (0.215, 1.18), (0.215, 1.27), (0.10, 1.28)]
    m.lathe(METAL, [(r * k, y * k) for r, y in q], 12, at, R, (0.055, 0.058, 0.055), caps=(False, False))
    m.lathe(DARK, [(0.10 * k, 1.281 * k), (0.095 * k, 1.0 * k)], 10, at, R @ np.diag([1., 1, 1]), (0.004, 0.004, 0.004), caps=(False, False))
    m.lathe(METAL, [(0.075 * k, -0.42 * k), (0.075 * k, 0.42 * k)], 8, np.asarray(at) + R @ np.array([0, -0.1 * k, 0]), R @ np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.]]), (0.055, 0.058, 0.055))


def spoked(m, r, at, turn=I3, tint=(1, 1, 1), n=10, width=0.07):
    """Wooden wheel, axle along x, with an iron tyre."""
    R = turn @ np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.]])
    s = 18
    m.lathe(METAL, [(r - 0.012, -width / 2), (r, -width / 2), (r, width / 2), (r - 0.012, width / 2)], s, at, R, (0.05, 0.045, 0.04), caps=(False, False), smooth=False)
    m.lathe(TIMBER, [(r - 0.012, -width / 2), (r - 0.012, width / 2), (r - 0.085, width / 2), (r - 0.085, -width / 2), (r - 0.012, -width / 2)], s, at, R, tint, caps=(False, False), smooth=False)
    m.lathe(TIMBER, [(0.05, -0.13), (0.085, -0.08), (0.085, 0.08), (0.05, 0.13)], 8, at, R, tint)
    for i in range(n):
        a = i / n * 2 * math.pi
        t = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
        m.box(TIMBER, 0.035, r - 0.14, 0.045, np.asarray(at) + turn @ t @ np.array([0, (r + 0.0) / 2, 0]), turn @ t, tint, skip=('-y', '+y'))


def tyre(m, r, w, at, turn=I3, hub=(0.35, 0.35, 0.36)):
    R = turn @ np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.]])
    m.lathe(RUBBER, [(r * 0.58, -w / 2), (r * 0.94, -w / 2), (r, -w * 0.32), (r, w * 0.32), (r * 0.94, w / 2), (r * 0.58, w / 2)], 16, at, R, (0.018, 0.018, 0.019), caps=(False, False))
    m.lathe(METAL, [(r * 0.58, -w * 0.40), (r * 0.30, -w * 0.2), (r * 0.14, -w * 0.48), (r * 0.14, w * 0.48), (r * 0.30, w * 0.2), (r * 0.58, w * 0.40)], 12, at, R, hub)


def wire(m, a, b, sag, flags='none'):
    a, b = np.asarray(a, float), np.asarray(b, float)
    P = lambda f: a + (b - a) * f - np.array([0, sag * 4 * f * (1 - f), 0])
    m.tube(RUBBER, [P(f) for f in np.linspace(0, 1, 9)], 0.012, 3, (0.012, 0.011, 0.010))
    long = np.linalg.norm(b - a)
    yaw = math.atan2(-(b - a)[2], (b - a)[0])
    if flags == 'fiesta':
        n = round(long / 0.55)
        for i in range(1, n):
            c = lin(('#c9281f', '#f2b51f', '#1f5fb0', '#1f8a55', '#df4f86', '#efe4c8')[i % 6])
            tilt = (_rnd(i, *a[:2]) - 0.5) * 0.9
            m.add(CLOTH, [(-0.15, 0, 0), (0.15, 0, 0), (0.02, -0.40, 0.05)], [(0, 2, 1)], P(i / n), _turn_y(yaw) @ np.array([[1, 0, 0], [0, math.cos(tilt), -math.sin(tilt)], [0, math.sin(tilt), math.cos(tilt)]]), c)
    if flags == 'lanterns':
        n = max(2, round(long / 2.4))
        for i in range(1, n):
            star(m, P(i / n) - np.array([0, 0.62, 0]), yaw, 0.34, i)


def star(m, at, yaw, r=0.34, k=0):
    """Five-pointed shell star lantern with two tails."""
    R = _turn_y(yaw)
    ring = [(math.sin(i * math.pi / 5) * r * (1 if i % 2 == 0 else 0.45), math.cos(i * math.pi / 5) * r * (1 if i % 2 == 0 else 0.45), 0) for i in range(10)]
    v = np.array(ring + [(0, 0, 0.12), (0, 0, -0.12)])
    c = np.array([lin('#ffe2b0') if i % 2 else lin(('#ff9a4a', '#ffd27a', '#ff7a62')[k % 3]) for i in range(10)] + [lin('#fff0cf')] * 2)
    m.add(GLOW, v, [(i, 10, (i + 1) % 10) for i in range(10)] + [((i + 1) % 10, 11, i) for i in range(10)], at, R, c * c * 0.55)
    for s in (-1, 1):
        m.sheet(CLOTH, 0.05, 0.36, 1, 3, lambda a, t, s=s: np.array([s * 0.05 * t, 0, 0.03 * math.sin(t * 6)]), np.asarray(at) + R @ np.array([s * r * 0.55, -r * 0.8, 0]), R, lin('#e8d9b0'))
    m.tube(RUBBER, [np.asarray(at) + [0, r, 0], np.asarray(at) + [0, r + 0.14, 0], np.asarray(at) + [0, r + 0.29, 0]], 0.006, 3, (0.01, 0.01, 0.01))


def text(m, words, at, yaw, size, tint, depth=0.03):
    """Raised letters, centred."""
    c = bpy.data.curves.new('letters', 'FONT')
    c.body, c.align_x, c.align_y, c.size, c.extrude, c.resolution_u = words, 'CENTER', 'CENTER', size, depth / 2, 2
    o = bpy.data.objects.new('letters', c)
    me = o.to_mesh()
    v = np.array([p.co[:] for p in me.vertices])
    f = [tuple(p.vertices) for p in me.polygons]
    o.to_mesh_clear()
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(c)
    m.add(PLASTER, v, f, at, _turn_y(yaw), tint)


# ------------------------------------------------------------------ props
def p_barrier(m):
    q = [(-0.36, 0), (0.36, 0), (0.36, 0.1), (0.17, 0.42), (0.11, 1.05), (0.08, 1.08), (-0.08, 1.08), (-0.11, 1.05), (-0.17, 0.42), (-0.36, 0.1)]
    grey, amber = lin('#b9b4a8'), lin('#d09a3a')
    n = 6
    for j in range(n):
        x0, x1 = -1.5 + j * 0.5, -1.0 + j * 0.5
        v = [(x, y, z) for x in (x0, x1) for z, y in q]
        for k in range(1, 9):
            m.add(PLASTER, v, [(k, k + 1, 10 + k + 1, 10 + k)][:1], tint=amber if j % 2 and k in (3, 7) else grey, uv='wall')
    for s in (-1, 1):
        m.add(PLASTER, [(s * 1.5, y, z) for z, y in q], [tuple(range(10))[::-s]], tint=grey)
        m.tube(METAL, [(s * 0.8, 1.05, 0.05), (s * 0.8, 1.16, 0.04), (s * 0.8, 1.16, -0.04), (s * 0.8, 1.05, -0.05)], 0.014, 4, (0.16, 0.09, 0.05))


def p_crate(m):
    for y in range(6):
        for s in (-1, 1):
            t = np.full(3, 1.25 + 0.5 * _rnd(y, s))
            m.box(TIMBER, 1.12, 0.175, 0.03, (0, 0.15 + y * 0.182, s * 0.565), tint=t, skip=('-z' if s > 0 else '+z',))
            m.box(TIMBER, 0.03, 0.175, 1.12, (s * 0.565, 0.15 + y * 0.182, 0), tint=t * 0.95, skip=('-x' if s > 0 else '+x',))
    for x in range(6):
        m.box(TIMBER, 0.18, 0.03, 1.16, (-0.475 + x * 0.19, 1.17, 0), tint=np.full(3, 1.3 + 0.5 * _rnd(x, 9)), skip=('-y',))
    m.box(TIMBER, 1.1, 0.03, 1.1, (0, 0.05, 0))
    for s in (-1, 1):
        for e in (-1, 1):
            m.box(TIMBER, 0.1, 1.2, 0.1, (s * 0.55, 0.6, e * 0.55), tint=(1.1, 1.1, 1.1), bevel=0.008)
            m.box(TIMBER, 1.0, 0.09, 0.035, (0, 0.6 + e * 0.52, s * 0.585), tint=(1.1, 1.1, 1.1))
            m.box(TIMBER, 0.035, 0.09, 1.0, (s * 0.585, 0.6 + e * 0.52, 0), tint=(1.1, 1.1, 1.1))
        a = 0.8
        t = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        m.box(TIMBER, 1.32, 0.09, 0.03, (0, 0.6, s * 0.585), t, (1.1, 1.1, 1.1))
        for x in (-0.55, 0.55):
            for y in (0.12, 1.08):
                m.box(METAL, 0.12, 0.12, 0.012, (x, y, s * 0.606), tint=(0.10, 0.08, 0.07))


def p_jar(m):
    clay = lin('#8a4f36') * 1.15
    m.lathe(PLASTER, [(0.17, 0), (0.24, 0.06), (0.33, 0.24), (0.355, 0.42), (0.33, 0.58), (0.23, 0.72), (0.175, 0.77), (0.175, 0.81), (0.22, 0.86), (0.215, 0.885), (0.165, 0.86), (0.15, 0.6)], 20, tint=clay, caps=(True, False))
    m.lathe(PLASTER, [(0.356, 0.46), (0.366, 0.475), (0.349, 0.50)], 20, tint=clay * 0.6, caps=(False, False))
    m.lathe(DARK, [(0.16, 0.6), (0.001, 0.6)], 12, tint=(0.01, 0.008, 0.007), caps=(False, False))
    for a in (0.5, 0.5 + math.pi):
        c, s = math.sin(a), math.cos(a)
        m.tube(PLASTER, [(c * 0.25, 0.71, s * 0.25), (c * 0.34, 0.73, s * 0.34), (c * 0.37, 0.66, s * 0.37), (c * 0.325, 0.59, s * 0.325)], 0.02, 5, clay)


def p_kalesa(m):
    red, gold, wood = lin('#8a1f18'), lin('#c9973a'), np.array([1.2, 1.15, 1.05])
    for s in (-1, 1):
        spoked(m, 0.62, (s * 0.76, 0.62, 0.1), tint=lin('#a8792f') / lin('#5d4029') * 0.8, n=12)
        m.box(TIMBER, 0.07, 0.075, 2.9, (s * 0.42, 0.78, 1.1), tint=wood, bevel=0.012)                      # shafts for the pony
        m.tube(METAL, [(s * 0.5, 0.62, -0.42), (s * 0.5, 0.52, -0.15), (s * 0.5, 0.50, 0.1), (s * 0.5, 0.52, 0.35), (s * 0.5, 0.62, 0.62)], 0.022, 4, IRON)
        # Side panels sweep down to the step.
        side = [(-0.55, 0.80), (0.72, 0.80), (0.80, 0.92), (0.40, 1.06), (0.12, 1.32), (-0.45, 1.42), (-0.62, 1.10)]
        x = s * 0.60
        v = [(x + e * 0.02, y, z) for e in (-1, 1) for z, y in side]
        m.add(PLASTER, v, [tuple(range(7))[::-1], tuple(range(7, 14))], tint=red)
        m.tube(METAL, [(x + s * 0.025, y, z) for z, y in side[2:] ], 0.014, 4, gold)
        for z in (-0.5, 0.55):
            m.lathe(METAL, [(0.016, 0), (0.016, 0.95 if z > 0 else 0.8)], 6, (s * 0.6, 1.3 if z < 0 else 1.0, z), tint=gold, caps=(False, False))
        lantern(m, s * 0.70, 1.36, 0.66, 0.13, 0.2)
        m.tube(METAL, [(s * 0.5, 0.8, 0.75), (s * 0.55, 0.5, 0.92), (s * 0.55, 0.42, 1.0)], 0.014, 4, IRON)
        m.box(METAL, 0.22, 0.02, 0.16, (s * 0.55, 0.42, 1.0), tint=IRON)
    m.lathe(METAL, [(0.03, -0.76), (0.03, 0.76)], 6, (0, 0.62, 0.1), np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.]]), IRON)
    m.box(TIMBER, 1.2, 0.06, 1.35, (0, 0.80, 0.1), tint=wood)
    seat = lin('#3b1511')
    m.box(CLOTH, 1.12, 0.16, 0.5, (0, 1.12, -0.28), tint=seat, bevel=0.05)
    m.box(PLASTER, 1.14, 0.26, 0.46, (0, 0.95, -0.28), tint=red)
    m.box(CLOTH, 1.12, 0.55, 0.12, (0, 1.45, -0.52), np.array([[1, 0, 0], [0, 0.985, 0.17], [0, -0.17, 0.985]]), seat, bevel=0.045)
    m.box(PLASTER, 1.2, 0.36, 0.05, (0, 0.98, 0.76), np.array([[1, 0, 0], [0, 0.96, -0.28], [0, 0.28, 0.96]]), red)
    # Leather hood on hoops.
    n = 7
    arc = [(-0.72 + 1.5 * q / (n - 1), 1.98 + 0.24 * math.sin(math.pi * (0.15 + 0.75 * q / (n - 1)))) for q in range(n)]
    v = [(x, y - (0.09 if abs(x) > 0.6 else 0), z) for z, y in arc for x in (-0.68, -0.45, 0, 0.45, 0.68)]
    f = [(j * 5 + i, (j + 1) * 5 + i, (j + 1) * 5 + i + 1, j * 5 + i + 1) for j in range(n - 1) for i in range(4)]
    m.add(CLOTH, v, f, tint=(0.03, 0.026, 0.024), smooth=True)
    m.add(CLOTH, np.array(v) - [0, 0.02, 0], [q[::-1] for q in f], tint=(0.12, 0.09, 0.06), smooth=True)
    m.add(CLOTH, [(-0.68, v[0][1], -0.72), (0.68, v[0][1], -0.72), (0.6, 1.40, -0.64), (-0.6, 1.40, -0.64)], [(0, 1, 2, 3), (3, 2, 1, 0)], tint=(0.03, 0.026, 0.024))
    for q in range(9):
        x = -0.64 + q * 0.16
        m.add(CLOTH, [(x - 0.07, arc[-1][1] - 0.02, 0.785), (x + 0.07, arc[-1][1] - 0.02, 0.785), (x, arc[-1][1] - 0.15, 0.79)], [(0, 2, 1), (0, 1, 2)], tint=gold)


def p_stall(m):
    green = lin('#4f7f6c')
    m.box(TIMBER, 2.8, 0.06, 0.8, (0, 1.05, 0.65), tint=(1.3, 1.25, 1.15), bevel=0.01)
    for x in range(14):
        m.box(PLASTER, 0.19, 0.95, 0.03, (-1.3 + x * 0.2, 0.52, 0.99), tint=green * (0.85 + 0.3 * _rnd(x, 2)), skip=('-z',))
    for s in (-1, 1):
        m.box(PLASTER, 0.03, 0.95, 0.68, (s * 1.385, 0.52, 0.65), tint=green * 0.9)
        m.box(TIMBER, 0.09, 2.45, 0.09, (s * 1.36, 1.22, 0.95), bevel=0.012)
        m.box(TIMBER, 0.09, 2.6, 0.09, (s * 1.36, 1.3, -0.82), bevel=0.012)
    for x in range(12):
        m.box(TIMBER, 0.225, 2.2, 0.025, (-1.265 + x * 0.23, 1.12, -0.85), tint=np.full(3, 1.1 + 0.4 * _rnd(x, 5)))
    for y in (1.35, 1.75):
        m.box(TIMBER, 2.66, 0.035, 0.34, (0, y, -0.64), tint=(1.2, 1.15, 1.1))
    for j in range(8):
        c = lin('#a8482f') if j % 2 else lin('#efe4c8')
        m.sheet(CLOTH, 0.41, 2.3, 1, 5, lambda s, t: np.array([0, 0, -0.10 * math.sin(math.pi * t)]), (-1.435 + j * 0.41, 2.72, -1.05), np.array([[1, 0, 0], [0, 0.11, 0.994], [0, -0.994, 0.11]]), c)
        m.add(CLOTH, [(-1.64 + j * 0.41, 2.46, 1.236), (-1.23 + j * 0.41, 2.46, 1.236), (-1.23 + j * 0.41, 2.28, 1.24), (-1.435 + j * 0.41, 2.22, 1.25), (-1.64 + j * 0.41, 2.28, 1.24)], [(0, 4, 3, 2, 1), (0, 1, 2, 3, 4)], tint=c)
    fruit = [('#d9a02a', 0.06), ('#b5371f', 0.05), ('#5f8a2c', 0.065), ('#e07a2e', 0.055)]
    for j, (c, r) in enumerate(fruit):
        x = -0.98 + j * 0.65
        m.lathe(TIMBER, [(0.2, 0), (0.27, 0.13), (0.24, 0.13), (0.2, 0.05)], 10, (x, 1.08, 0.66), tint=(1.8, 1.6, 1.2), caps=(True, True))
        for q in range(11):
            a, d = q * 2.4, 0.055 * math.sqrt(q)
            m.lathe(PLASTER, [(0.0, -r), (r * 0.85, -r * 0.5), (r * 0.85, r * 0.5), (0.0, r)], 6, (x + math.cos(a) * d, 1.23 - 0.016 * math.sqrt(q) * 1.5, 0.66 + math.sin(a) * d), tint=lin(c) * (0.9 + 0.3 * _rnd(q, j)), caps=(False, False))
    for j in range(5):
        m.push(-1.0 + j * 0.5, 1.37 if j % 2 else 1.77, -0.64)
        m.lathe(PLASTER, [(0.05, 0), (0.09, 0.07), (0.085, 0.14), (0.05, 0.19), (0.065, 0.22)], 10, tint=lin('#8a4f36') * (1 + 0.2 * j / 4))
        m.pop()


def p_lpg(m, tint=None):
    c = lin('#b5371f') if tint is None else tint
    m.lathe(PLASTER, [(0.19, 0), (0.2, 0.05), (0.19, 0.09)], 14, tint=c * 0.6)
    m.lathe(PLASTER, [(0.10, 0.06), (0.22, 0.11), (0.26, 0.2), (0.26, 0.4), (0.268, 0.41), (0.268, 0.43), (0.26, 0.44), (0.26, 0.62), (0.22, 0.71), (0.09, 0.77)], 16, tint=c, caps=(False, True))
    m.lathe(METAL, [(0.03, 0.76), (0.035, 0.82), (0.02, 0.83), (0.02, 0.87)], 8, tint=(0.55, 0.42, 0.2))
    for a in (0.0, 2.09, 4.19):
        m.box(PLASTER, 0.05, 0.16, 0.012, (math.sin(a) * 0.14, 0.81, math.cos(a) * 0.14), _turn_y(a), c * 0.8)
    m.lathe(PLASTER, [(0.13, 0.88), (0.15, 0.88), (0.15, 0.9), (0.13, 0.9), (0.13, 0.88)], 14, tint=c * 0.8, caps=(False, False), smooth=False)


def p_planter(m):
    stone, cap = lin('#cfc3ab') / 0.72, lin('#ddd3bf') * 1.15
    for s in (-1, 1):
        m.box(ADOBE, 2.4, 0.86, 0.16, (0, 0.43, s * 0.395), tint=stone, skip=('-y',))
        m.box(ADOBE, 0.16, 0.86, 0.64, (s * 1.12, 0.43, 0), tint=stone, skip=('-y',))
        m.box(PLASTER, 2.6, 0.13, 0.26, (0, 0.92, s * 0.445), tint=cap, bevel=0.025)
        m.box(PLASTER, 0.26, 0.13, 0.64, (s * 1.17, 0.92, 0), tint=cap, bevel=0.025)
    m.box(PLASTER, 2.5, 0.12, 1.05, (0, 0.06, 0), tint=cap * 0.8, bevel=0.02)
    m.box(ADOBE, 2.1, 0.02, 0.66, (0, 0.86, 0), tint=(0.22, 0.16, 0.11))
    for j in range(5):
        m.leaves(-0.86 + j * 0.43, 1.16, 0, 0.36, 0.34, 26, lin(('#4f7a35', '#5d8a3a', '#c23a6b', '#6f9440', '#3f6b33')[j]) * 2.2, j)


def p_genset(m):
    """Generator on a two-wheel cart."""
    yellow, black = lin('#c98a16'), (0.02, 0.02, 0.022)
    m.box(METAL, 1.7, 0.08, 0.9, (0, 0.34, 0), tint=black, bevel=0.015)
    m.box(PLASTER, 1.5, 0.78, 0.8, (0, 0.79, 0), tint=yellow, bevel=0.05)
    m.box(PLASTER, 1.54, 0.06, 0.84, (0, 1.2, 0), tint=yellow * 0.85, bevel=0.02)
    for s in (-1, 1):
        m.box(DARK, 0.62, 0.46, 0.02, (-0.34, 0.82, s * 0.401), tint=(0.01, 0.01, 0.01))
        for q in range(8):
            m.box(METAL, 0.62, 0.03, 0.03, (-0.34, 0.62 + q * 0.057, s * 0.414), np.array([[1, 0, 0], [0, 0.8, -0.6 * s], [0, 0.6 * s, 0.8]]), (0.12, 0.12, 0.12))
        tyre(m, 0.25, 0.13, (-0.3, 0.25, s * 0.5), _turn_y(math.pi / 2), (0.5, 0.1, 0.06))
        m.box(METAL, 0.06, 0.3, 0.06, (0.66, 0.15, s * 0.34), tint=black)
        m.tube(METAL, [(-0.72, 1.22, s * 0.3), (-0.72, 1.32, s * 0.3), (0, 1.33, s * 0.3), (0.72, 1.32, s * 0.3), (0.72, 1.22, s * 0.3)], 0.016, 5, (0.35, 0.35, 0.36))
        m.tube(METAL, [(0.8, 0.36, s * 0.26), (1.05, 0.42, s * 0.24), (1.28, 0.58, s * 0.14)], 0.018, 5, black)
    m.tube(METAL, [(1.28, 0.58, -0.18), (1.28, 0.58, 0), (1.28, 0.58, 0.18)], 0.02, 5, black)
    m.box(METAL, 0.42, 0.34, 0.02, (0.44, 0.9, 0.405), tint=(0.05, 0.055, 0.06))
    for q in range(3):
        m.lathe(METAL, [(0.045, 0), (0.045, 0.02)], 10, (0.32 + q * 0.12, 0.99, 0.415), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float), (0.75, 0.74, 0.7))
        m.lathe(RUBBER, [(0.03, 0), (0.03, 0.025)], 8, (0.32 + q * 0.12, 0.82, 0.415), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float), (0.35, 0.03, 0.02) if q == 0 else (0.02, 0.02, 0.02))
    m.tube(METAL, [(0.55, 1.22, -0.2), (0.55, 1.42, -0.2), (0.6, 1.50, -0.2), (0.7, 1.53, -0.2)], 0.035, 7, (0.16, 0.09, 0.06))
    m.tube(RUBBER, [(0.55, 0.8, 0.43), (0.62, 0.5, 0.56), (0.5, 0.1, 0.7), (0.1, 0.03, 0.85), (-0.5, 0.03, 0.8), (-0.9, 0.03, 0.95)], 0.02, 5, (0.02, 0.02, 0.02))


def p_truck(m):
    """Supply truck, 5.4 m long. Front points to +z, as the other vehicles do."""
    blue, cream, black = lin('#2f5f78'), lin('#d8ccb0'), (0.02, 0.02, 0.022)
    for s in (-1, 1):
        m.box(METAL, 0.1, 0.18, 5.0, (s * 0.42, 0.62, -0.1), tint=black)
        for z in (1.62, -1.45):
            tyre(m, 0.42, 0.26, (s * 0.86, 0.42, z))
        # Mudguards.
        arc = [(0.42 + 0.52 * math.sin(a), 1.62 + 0.52 * math.cos(a)) for a in np.linspace(0.15, math.pi - 0.15, 7)]
        v = [(s * x, y, z) for y, z in arc for x in (0.70, 1.02)]
        f = [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(6)]
        m.add(PLASTER, v, f + [q[::-1] for q in f], tint=blue * 0.8, smooth=False)
    # Cab: one outline, pulled across.
    cab = [(0.62, 0.72), (0.62, 2.18), (0.78, 2.32), (1.62, 2.30), (1.98, 1.52), (2.50, 1.34), (2.56, 0.72)]
    v = [(x, y, z) for x in (-0.94, 0.94) for z, y in cab]
    n = len(cab)
    m.add(PLASTER, v, [tuple(range(n)), tuple(range(n, 2 * n))[::-1]] + [(j, n + j, n + (j + 1) % n, (j + 1) % n) for j in range(n)], tint=blue)
    glass = (0.03, 0.045, 0.05)
    m.add(DARK, [(-0.82, 2.22, 1.675), (0.82, 2.22, 1.675), (0.82, 1.60, 1.955), (-0.82, 1.60, 1.955)], [(3, 2, 1, 0)], tint=glass)
    for s in (-1, 1):
        x = s * 0.946
        w = [(x, 1.52, 0.80), (x, 1.52, 1.82), (x, 2.14, 1.54), (x, 2.14, 0.80)]
        m.add(DARK, w, [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)], tint=glass)
        m.box(METAL, 0.02, 0.03, 0.13, (s * 0.952, 1.36, 0.92), tint=(0.5, 0.5, 0.5))
        for z in (0.70, 1.86):
            m.box(DARK, 0.004, 0.76, 0.012, (s * 0.946, 1.12, z), tint=(0.005, 0.005, 0.005))
        m.tube(METAL, [(s * 0.94, 1.6, 1.78), (s * 1.10, 1.66, 1.86), (s * 1.12, 1.80, 1.86)], 0.012, 4, black)
        m.box(METAL, 0.12, 0.26, 0.04, (s * 1.12, 1.88, 1.86), tint=black, bevel=0.015)
        m.lathe(METAL, [(0.13, 0), (0.13, 0.04), (0.105, 0.05)], 12, (s * 0.68, 1.06, 2.53), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float), (0.6, 0.6, 0.6))
        m.lathe(GLOW, [(0.10, 0.045), (0.05, 0.07), (0.001, 0.075)], 10, (s * 0.68, 1.06, 2.53), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float), np.array([0.12, 0.11, 0.09]), caps=(False, False))
        m.box(PLASTER, 0.14, 0.09, 0.03, (s * 0.88, 1.06, 2.55), tint=lin('#d9791f'))
        m.box(PLASTER, 0.12, 0.16, 0.03, (s * 0.92, 0.86, -2.56), tint=lin('#9c1c14'))
    for q in range(5):
        m.box(METAL, 0.92, 0.035, 0.03, (0, 0.86 + q * 0.085, 2.555), tint=black)
    m.box(METAL, 1.96, 0.2, 0.12, (0, 0.62, 2.64), tint=(0.3, 0.3, 0.3), bevel=0.03)
    m.box(PLASTER, 0.42, 0.14, 0.01, (0, 0.62, 2.705), tint=cream)
    # Bed with slatted sides, canvas over hoops, and the load.
    m.box(TIMBER, 2.0, 0.1, 3.1, (0, 0.98, -1.0), tint=(1.2, 1.15, 1.1))
    for s in (-1, 1):
        for y in range(3):
            m.box(PLASTER, 0.035, 0.17, 3.1, (s * 1.0, 1.14 + y * 0.2, -1.0), tint=cream * 0.85)
        for q in range(4):
            m.box(TIMBER, 0.06, 0.66, 0.07, (s * 1.035, 1.32, -2.45 + q * 0.97))
    for y in range(3):
        m.box(PLASTER, 2.0, 0.17, 0.035, (0, 1.14 + y * 0.2, -2.55), tint=cream * 0.85)
    arc = [(-1.0, 1.68), (-0.98, 2.1), (-0.8, 2.42), (-0.4, 2.56), (0, 2.6), (0.4, 2.56), (0.8, 2.42), (0.98, 2.1), (1.0, 1.68)]
    zs = np.linspace(-2.5, 0.5, 7)
    v = [(x, y - (0.035 if j % 2 else 0) * (1 if y > 2 else 0.4), z) for j, z in enumerate(zs) for x, y in arc]
    f = [(j * 9 + i, (j + 1) * 9 + i, (j + 1) * 9 + i + 1, j * 9 + i + 1) for j in range(6) for i in range(8)]
    canvas = lin('#7a7452')
    m.add(CLOTH, v, f, tint=canvas, smooth=True)
    m.add(CLOTH, np.array(v) * [0.985, 0.992, 1], [q[::-1] for q in f], tint=canvas * 0.45, smooth=True)
    m.add(CLOTH, [(x, y, 0.5) for x, y in arc], [tuple(range(9))[::-1]], tint=canvas * 0.9)
    for q in range(4):
        m.push(-0.55 + 0.58 * (q % 3), 1.03, -2.1 + 0.62 * (q // 2) * 1.2)
        m.box(TIMBER, 0.52, 0.46, 0.56, (0, 0.23, 0), tint=(1.4, 1.3, 1.15), bevel=0.012)
        m.pop()


def p_well(m):
    stone = np.array([1.05, 1.0, 0.92])
    m.lathe(ADOBE, [(1.05, 0), (1.05, 0.10), (0.92, 0.14), (0.90, 0.80)], 14, tint=stone, caps=(False, False), smooth=False)
    m.lathe(PLASTER, [(0.90, 0.80), (1.0, 0.82), (1.0, 0.94), (0.96, 0.97), (0.66, 0.97), (0.66, 0.4)], 14, tint=lin('#ddd3bf') * 1.1, caps=(False, False), smooth=False)
    m.lathe(WATER, [(0.66, 0.42), (0.001, 0.42)], 14, tint=(0.012, 0.02, 0.02), caps=(False, False))
    for s in (-1, 1):
        m.box(TIMBER, 0.13, 1.9, 0.13, (s * 0.8, 1.85, 0), bevel=0.015)
    R = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.]])
    m.lathe(TIMBER, [(0.075, -0.78), (0.075, 0.78)], 9, (0, 2.0, 0), R, (1.2, 1.2, 1.1))
    m.lathe(CLOTH, [(0.105, -0.2), (0.11, 0), (0.105, 0.2)], 9, (0, 2.0, 0), R, lin('#a08a60'))
    m.tube(CLOTH, [(0.1, 2.0, 0.09), (0.1, 1.6, 0.1), (0.1, 1.25, 0.1)], 0.013, 4, lin('#a08a60'))
    m.lathe(TIMBER, [(0.12, 0.96), (0.15, 1.2), (0.13, 1.2), (0.11, 1.0)], 10, (0.1, 0, 0.1), tint=(1.3, 1.2, 1.1))
    m.tube(METAL, [(0.78, 2.0, 0), (1.0, 2.0, 0), (1.0, 1.8, 0), (1.14, 1.8, 0)], 0.016, 5, IRON)
    for s in (-1, 1):
        t = math.atan2(0.42, 0.72)
        roof(m, 2.1, 0.86, (0, 2.94, s * 0.36), ss._turn(0 if s > 0 else math.pi, t), np.array([0.95, 0.9, 0.85]), eave=False)
        m.box(TIMBER, 2.1, 0.05, 0.86, (0, 2.93, s * 0.36), ss._turn(0 if s > 0 else math.pi, t), skip=('+y',))
    ridge(m, 2.1, np.array([0, 3.13, 0]), I3, (0.95, 0.9, 0.85))
    m.box(TIMBER, 1.76, 0.1, 0.1, (0, 2.72, 0))


def p_cannon(m):
    for s in (-1, 1):
        cheek = [(-1.15, 0.12), (-1.15, 0.34), (-0.5, 0.62), (0.05, 0.86), (0.52, 0.86), (0.6, 0.62), (0.42, 0.40), (-0.6, 0.12)]
        v = [(s * 0.29 + e * 0.05, y, z) for e in (-1, 1) for z, y in cheek]
        n = len(cheek)
        m.add(TIMBER, v, [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)], tint=(1.0, 0.95, 0.9), uv=[(y / 2, z / 2) for _, y, z in v])
        spoked(m, 0.56, (s * 0.55, 0.56, 0.2), tint=(1.05, 1.0, 0.95), n=12, width=0.09)
        m.box(METAL, 0.012, 0.09, 0.6, (s * 0.348, 0.83, 0.28), tint=IRON)
    m.box(TIMBER, 0.95, 0.12, 0.14, (0, 0.56, 0.2))
    m.box(TIMBER, 0.5, 0.14, 0.2, (0, 0.26, -0.95), bevel=0.015)
    cannon_barrel(m, (0, 0.98, 0.34), ss._turn(0, math.pi / 2 - 0.10))
    for q, (x, z) in enumerate(((0.95, -0.55), (1.14, -0.55), (1.045, -0.39), (1.045, -0.5))):
        m.lathe(METAL, [(0.0, -0.09), (0.064, -0.064), (0.09, 0), (0.064, 0.064), (0.0, 0.09)], 9, (x, 0.09 if q < 3 else 0.24, z), tint=(0.05, 0.045, 0.042), caps=(False, False))


def p_bench(m):
    c = lin('#ddd3bf') * 1.1
    m.box(PLASTER, 2.2, 0.13, 0.55, (0, 0.48, 0), tint=c, bevel=0.03)
    for s in (-1, 1):
        m.box(ADOBE, 0.3, 0.42, 0.46, (s * 0.75, 0.21, 0), bevel=0.02)
        m.box(PLASTER, 0.4, 0.1, 0.54, (s * 0.75, 0.05, 0), tint=c * 0.85, bevel=0.02)


def p_wall(m):
    """Broken end of a garden wall: chest-high cover that stays put."""
    r = np.random.default_rng(4)
    top = [1.5, 1.5, 1.32, 1.36, 1.05, 0.98, 0.62, 0.38]
    for j, h in enumerate(top):
        x = -1.4 + j * 0.4
        d = 0.56 + r.uniform(-0.02, 0.02)
        rows = max(1, round(h / 0.4))
        for y in range(rows):
            m.box(ADOBE, 0.4, h / rows, d + r.uniform(-0.05, 0.02), (x, (y + 0.5) * h / rows, r.uniform(-0.015, 0.015)), tint=np.full(3, r.uniform(0.88, 1.1)), bevel=0.018)
    m.box(PLASTER, 0.86, 0.12, 0.72, (-1.2, 1.56, 0), tint=lin('#ddd3bf') * 1.1, bevel=0.03)
    for j in range(13):
        s = r.uniform(0.1, 0.3)
        a, b, c = r.uniform(0, 3, 3)
        m.box(ADOBE if j % 3 else PLASTER, s * 1.3, s, s, (r.uniform(0.6, 2.1), s * 0.4, r.uniform(-0.75, 0.75)), ss._turn(a, b * 0.2, c * 0.2), np.array([0.95, 0.88, 0.76]) * (1 if j % 3 else 0.7), bevel=0.03)
    for x, z in ((-1.5, 0.36), (-0.6, -0.37), (0.4, 0.38)):
        m.leaves(x, 0.14, z, 0.2, 0.16, 12, lin('#5d8a3a') * 1.5, 1, 0.26)


def p_pot(m):
    c = lin('#a9603f') * 1.15
    m.lathe(PLASTER, [(0.17, 0), (0.24, 0.38), (0.285, 0.38), (0.285, 0.47), (0.25, 0.48), (0.23, 0.42)], 16, tint=c, caps=(True, False), smooth=False)
    m.lathe(ADOBE, [(0.24, 0.42), (0.001, 0.43)], 12, tint=(0.2, 0.15, 0.1), caps=(False, False))
    for a in (0, 2.1, 4.2):
        m.tube(TIMBER, [(0, 0.4, 0), (math.sin(a) * 0.06, 0.7, math.cos(a) * 0.06), (math.sin(a) * 0.2, 1.0, math.cos(a) * 0.2)], 0.014, 4, (1.3, 1.2, 1.1))
    m.leaves(0, 1.05, 0, 0.5, 0.42, 60, lin('#4f7a35') * 2.4, 1, 0.34)
    m.leaves(0, 1.18, 0, 0.52, 0.40, 40, lin('#c23a7b') * 2.0, 2, 0.26)


def tree(m, x, z, k=1.0, blossom=True, green='#4f7a35', seed=1):
    r = np.random.default_rng(seed)
    m.push(x, 0, z)
    bark = (1.25, 1.2, 1.15)
    m.tube(TIMBER, [(0, -0.1, 0), (0.03 * k, 0.9 * k, 0.02), (-0.05 * k, 2.0 * k, 0.05 * k), (0.02 * k, 3.5 * k, 0)], 0.24 * k, 8, bark)
    m.lathe(TIMBER, [(0.46 * k, 0), (0.30 * k, 0.22 * k), (0.25 * k, 0.6 * k)], 9, tint=bark, caps=(False, False))
    for i in range(5):
        a = i / 5 * 2 * math.pi + r.random()
        c, s = math.cos(a), math.sin(a)
        m.tube(TIMBER, [(0, 2.6 * k, 0), (c * 0.7 * k, 3.6 * k, s * 0.7 * k), (c * 1.6 * k, 4.4 * k, s * 1.6 * k)], 0.09 * k, 5, bark)
        m.leaves(c * 1.6 * k, (4.7 + r.uniform(-0.3, 0.3)) * k, s * 1.6 * k, 1.75 * k, 1.05 * k, 110, lin('#d8452e' if blossom and i % 2 else green) * 2.4, i)
    m.leaves(0, 5.5 * k, 0, 1.6 * k, 0.95 * k, 110, lin(green) * 2.4, 9)
    m.pop()


def p_tree(m):
    tree(m, 0, 0)


def p_lamp(m):
    m.lathe(METAL, [(0.2, 0), (0.2, 0.08), (0.14, 0.12), (0.12, 0.42), (0.15, 0.46), (0.07, 0.56), (0.055, 1.5), (0.08, 1.53), (0.055, 1.57), (0.045, 3.4), (0.09, 3.46), (0.04, 3.55), (0.04, 3.78)], 10, tint=IRON)
    for s in (-1, 1):
        m.tube(METAL, [(0, 3.2, 0), (s * 0.18, 3.32, 0), (s * 0.3, 3.24, 0), (s * 0.28, 3.12, 0), (s * 0.2, 3.13, 0)], 0.014, 4, IRON)
    lantern(m, 0, 4.0, 0, 0.32, 0.42)


def p_stars(m):
    wire(m, (-1.9, 3.0, 0), (1.9, 3.0, 0), 0.16)
    for i in range(3):
        f = 0.5 + (i - 1) * 0.3
        star(m, np.array([-1.9 + 3.8 * f, 3.0 - 0.16 * 4 * f * (1 - f) - 0.62, 0]), 0, 0.34, i)


def p_bunting(m):
    wire(m, (-2.6, 3.0, 0), (2.6, 3.0, 0), 0.3, 'fiesta')


# name: (what it does in a match, how to build it)
PROPS = {
    'cannon': ('solid', p_cannon), 'well': ('solid', p_well), 'broken_wall': ('solid', p_wall), 'bench': ('solid', p_bench),
    'barrier': ('breaks', p_barrier), 'crate': ('breaks', p_crate), 'jar': ('breaks', p_jar), 'planter': ('breaks', p_planter), 'stall': ('breaks', p_stall), 'kalesa': ('breaks', p_kalesa),
    'genset': ('explodes', p_genset), 'supply_truck': ('explodes', p_truck), 'lpg': ('explodes', p_lpg),
    'fire_tree': ('plant', p_tree), 'potted_flowers': ('plant', p_pot), 'star_lanterns': ('hangs', p_stars), 'bunting': ('hangs', p_bunting), 'street_lamp': ('light', p_lamp),
}


def prop(name, location=(0, 0, 0), turn=0.0):
    m = Model()
    PROPS[name][1](m)
    o = m.objects(name)
    o.location, o.rotation_euler = location, (0, 0, turn)
    o['triangles'] = m.triangles()
    return o


# ------------------------------------------------------------------ the plan, finished
def _vault(m, i, tint):
    """One round tunnel in place of the plan's stepped courses."""
    turn = ss._turn(i['yaw'])
    half, long = i['w'] / 2, i['d']
    crown = i['y'] - i['h'] / 2
    spring = crown - half
    at = np.array([i['x'], 0, i['z']])
    seg = 16
    arc = [(-math.cos(a) * half, spring + math.sin(a) * half) for a in np.linspace(0, math.pi, seg + 1)]
    v = [(x, y, z) for z in (-long / 2, long / 2) for x, y in arc]
    k = seg + 1
    n = [(-x / half, -(y - spring) / half, 0) for _ in (0, 1) for x, y in arc]
    m.add(ADOBE, v, [(j, j + 1, k + j + 1, k + j) for j in range(seg)], at, turn, np.asarray(tint) * 0.9, uv=[(z / 2, j / seg * math.pi * half / 2) for z in (-long / 2, long / 2) for j in range(k)], normal=n)
    for s in (-1, 1):
        R = turn @ _side((0, 0, s))
        v = [p for x, y in arc for p in ((x, y, 0), (x, i['y'] + i['h'] / 2, 0))]
        m.add(ADOBE, v, [(2 * j, 2 * j + 2, 2 * j + 3, 2 * j + 1) for j in range(seg)], at + turn @ np.array([0, 0, s * long / 2]), R, tint)


def _ramp(m, i, mat, c):
    turn = ss._turn(i['yaw'])
    a = i['rz']
    x = i['w'] / 2 * math.cos(a)
    y = x * math.tan(a)
    t = i['h'] / 2 / math.cos(a)
    lo = [-i['y'], -i['y']] if mat == 'paver' else [-y - t, y - t]            # the walkway goes down to the ground, its wall does not
    q = [(-x, lo[0]), (x, lo[1]), (x, y + t), (-x, -y + t)]
    out = i['d'] / 2 + (0.02 if mat == 'adobe' else 0)
    v = [(px, py, z) for z in (-out, out) for px, py in q]
    at = (i['x'], i['y'], i['z'])
    m.add(ADOBE, v, [(4, 5, 6, 7), (3, 2, 1, 0), (1, 2, 6, 5), (0, 4, 7, 3)], at, turn, (0.95, 0.94, 0.92))
    m.add(ADOBE if mat == 'paver' else PLASTER, v, [(7, 6, 2, 3)], at, turn, (0.62, 0.62, 0.62) if mat == 'paver' else lin('#ddd3bf'))


def _exact(i):
    return i['material'] == 'adobe' and (14 in (i['w'], i['d']) or (i['w'], i['d']) == (2, 3.2))


def _trims(items, step=0.0016, most=12):
    """Pieces that share a surface would flicker or go black. Shaves each one just enough to clear all it touches."""
    lo, hi, out = np.zeros((len(items), 3)), np.zeros((len(items), 3)), [0.0] * len(items)
    n = 0
    for j in sorted(range(len(items)), key=lambda j: not _exact(items[j])):      # the big fixed walls first: the rest gives way
        i = items[j]
        if i['shape'] != 'box' or i['rx'] or i['rz'] or min(i['w'], i['h'], i['d']) < 0.05:
            continue
        t = abs(math.sin(i['yaw'])) > 0.7
        c, s = np.array([i['x'], i['y'], i['z']]), np.array([i['d'] if t else i['w'], i['h'], i['w'] if t else i['d']]) / 2
        near = np.nonzero(((lo[:n] < c + s + 0.01) & (hi[:n] > c - s - 0.01)).all(1))[0]
        for k in range(1 if _exact(i) else most):
            e = k * step / 2
            a, b = c - s + e, c + s - e
            same = (np.abs(lo[near] - a) < step * 0.45) | (np.abs(hi[near] - b) < step * 0.45)
            if not same.any():
                break
        lo[n], hi[n] = a, b
        n += 1
        out[j] = k * step
    return out


def _wood(c):
    return np.clip(lin(c) / lin('#5d4029'), 0.55, 1.9)


def _item(m, i, blocked, state):
    mat, _, _ = i['material'].partition('#')
    kind, w, h, d = i['shape'], i['w'], i['h'], i['d']
    at = (i['x'], i['y'], i['z'])
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    c = lin(i['color']) if i['color'].startswith('#') else np.ones(3)
    small = min(w, h, d)
    if kind == 'box' and mat in ('paver', 'adobe') and abs(i['rz']) > 0.2:
        _ramp(m, i, mat, c)
    elif mat.startswith('facade') and kind == 'box':
        m.box(TOWER, w, h, d, at, R, c, skip=('-y',))
    elif kind == 'facade':
        (ground_floor(m, i, blocked) if mat == 'stoneface' else upper_floor(m, i, blocked, state))
    elif kind == 'leaves':
        big = w > 1.5
        m.leaves(*at, w, h, int(i['sides'] * (0.7 if big else 0.8)), c * 2.5, size=min(1.15, w * 0.62) if big else None)
    elif kind == 'prism':
        q = np.array([(-w / 2, -h / 2, -d / 2), (-w / 2, -h / 2, d / 2), (-w / 2, h / 2, 0), (w / 2, -h / 2, -d / 2), (w / 2, -h / 2, d / 2), (w / 2, h / 2, 0)])
        m.add(PLASTER, q, [(0, 1, 2), (3, 5, 4)], at, R, c * 1.1)
        if w < 2:                                                  # pediment over the gate
            a = math.atan2(h, d / 2)
            for s in (-1, 1):
                m.box(PLASTER, w + 0.35, 0.22, math.hypot(h, d / 2) + 0.2, np.array(at) + R @ np.array([0, 0.1, s * d / 4]), R @ ss._turn(0, s * a), lin('#ddd3bf') * 1.1, bevel=0.03)
        else:                                                      # louvred vent in the gable
            for s in (-1, 1):
                T = R @ _side((s, 0, 0))
                put = lambda a, y, n: np.array(at) + R @ np.array([s * (w / 2), 0, 0]) + T @ np.array([a, y, n])
                if blocked(put(0, 0, 0.5), R @ np.array([s, 0, 0]), put(0, 0, 0)):
                    continue
                m.box(DARK, 0.8, 0.5, 0.03, put(0, -h * 0.12, 0.0), T, (0.01, 0.01, 0.01), skip=('-z',))
                for y in range(4):
                    m.box(TIMBER, 0.8, 0.09, 0.03, put(0, -h * 0.12 - 0.18 + y * 0.12, 0.03), T @ ss._turn(0, 0.5), skip=('-z',))
                for e in (-1, 1):
                    m.box(TIMBER, 0.08, 0.62, 0.06, put(e * 0.42, -h * 0.12, 0.03), T, skip=('-z',))
                    m.box(TIMBER, 0.92, 0.07, 0.07, put(0, -h * 0.12 + e * 0.29, 0.03), T, skip=('-z',))
    elif kind == 'dome':
        rings = [(math.cos(a) * w, math.sin(a) * h) for a in np.linspace(0, math.pi / 2, 7)]
        rings[-1] = (0.08, h)
        m.lathe(PLASTER, rings + [(0.05, h + 0.08), (0.12, h + 0.18), (0.1, h + 0.28), (0.0, h + 0.4)], 16, at, R, c * 1.05, caps=(False, False))
    elif kind == 'cylinder':
        _round(m, i, mat, at, R, c)
    elif mat == 'tile':
        tint = np.clip(lin(i['color']) / lin('#a96a50'), 0.6, 1.5) * [1.08, 0.98, 0.84]
        if i['rx']:                                                # a slope
            roof(m, w, d, at, R if i['rx'] > 0 else R @ np.diag([-1., 1, -1]), tint, lean=state)
        elif abs(small - 0.22) < 0.01 and min(w, d) < 0.5:         # the ridge
            ridge(m, max(w, d), np.array(at) + [0, -0.05, 0], R if w > d else R @ _turn_y(math.pi / 2), tint, 0.9 if state else 0.42)
        elif h > 0.12:
            along = R if w > d else R @ _turn_y(math.pi / 2)
            long, wide = max(w, d), min(w, d)
            if wide < 4.5:                                          # over the walkway: a low gable
                p = 0.22
                for s in (-1, 1):
                    roof(m, long, wide / 2 / math.cos(p), np.array(at) + along @ np.array([0, 0.22, s * wide / 4]), along @ ss._turn(0 if s > 0 else math.pi, p), tint)
                ridge(m, long, np.array(at) + [0, 0.42, 0], along, tint)
            else:
                roof(m, long, wide, at, along @ _turn_y(math.pi), tint)
        else:
            m.box(ADOBE, w, h, d, at, R, np.array([1.05, 0.66, 0.48]), skip=('-y',))
    elif mat == 'adobe':
        turned = abs(math.sin(i['yaw'])) > 0.7
        if h < 0.5 and max(w, d) == 14 and min(w, d) < 3.6:
            return                                                  # stepped courses: the vault replaces them
        if w == 2 and d == 3.2 and h < 8:
            return                                                  # steps under the ramp: the ramp is solid
        if d == 14 and w in (4, 7) and i['y'] - h / 2 > 2:
            _vault(m, i, c / lin('#e2d6bd'))
            return
        m.box(ADOBE, w, h, d, at, R, c / lin('#e2d6bd'), bevel=0.05 if max(w, h, d) < 6.5 and small > 0.3 else 0, skip=('-y',))
    elif mat == 'paver':
        m.box(ADOBE, w, h, d, at, R, np.array([0.62, 0.62, 0.62]), skip=('-y',))
        if h < 0.2 and not i['rz']:
            k = lin('#bdb29c')
            for s in (-1, 1):
                m.box(PLASTER, w, h + 0.02, 0.24, np.array(at) + R @ np.array([0, 0, s * (d / 2 - 0.11)]), R, k, skip=('-y',))
                m.box(PLASTER, 0.24, h + 0.02, d - 0.44, np.array(at) + R @ np.array([s * (w / 2 - 0.11), 0, 0]), R, k, skip=('-y',))
    elif mat == 'grass':
        m.box(GRASS, w, h, d, at, R, skip=('-y',))
    elif mat == 'cobble':
        if w < 100:
            m.box(COBBLE, w, h, d, at, R, skip=('-y',))
    elif mat == 'wood':
        if 0.85 < h < 0.95 and small < 0.11 and max(w, d) > 10 and i['y'] > 7:                                # rail of the high walkway
            along = R if w > d else R @ _turn_y(math.pi / 2)
            long = max(w, d)
            for y in (-0.38, 0.40):
                m.box(TIMBER, long, 0.09, 0.1, np.array(at) + [0, y, 0], along, _wood(i['color']))
            for q in range(round(long / 0.3)):
                m.box(TIMBER, 0.05, 0.72, 0.05, np.array(at) + along @ np.array([-long / 2 + (q + 0.5) * 0.3, 0, 0]), along, _wood(i['color']), skip=('-y', '+y'))
        else:
            m.box(TIMBER, w, h, d, at, R, _wood(i['color']), bevel=0.02 if small > 0.3 else 0)
    elif mat == 'concrete':
        m.box(PLASTER, w, h + (0.035 if abs(w - 0.72) < 0.01 and i['rz'] else 0), d, at, R, c * 1.08, bevel=0.03 if small > 0.09 and max(w, h, d) < 14 else 0)
    elif mat == 'stoneface':                                        # blind arch in a garden wall
        T = R @ _side((0, 0, 1) if w > d else (1, 0, 0))
        half = max(w, d) / 2
        seg = 8
        arc = [(-half, 0)] + [(-math.cos(a) * half, h - half + math.sin(a) * half) for a in np.linspace(0, math.pi, seg + 1)] + [(half, 0)]
        for s in (-1, 1):
            U = T @ np.diag([s, 1., s])
            m.add(ADOBE, [(a, y, 0) for a, y in arc], [tuple(range(len(arc)))[::-1]], np.array(at) + U @ np.array([0, -h / 2, small / 2]), U, (0.55, 0.52, 0.48))
            for q in range(seg):
                a = (q + 0.5) / seg * math.pi
                t = np.array([[math.sin(a), -math.cos(a), 0], [math.cos(a), math.sin(a), 0], [0, 0, 1]])
                m.box(PLASTER, math.pi * half / seg, 0.18, 0.08, np.array(at) + U @ np.array([-math.cos(a) * half, h / 2 - half + math.sin(a) * half, small / 2 + 0.02]), U @ t, lin('#cfc3ab') * 1.05, skip=('-z',))
    elif mat == 'cloth':
        _cloth(m, i, at, R, c)
    elif mat == 'glow':
        if h < 0.15:
            m.box(GLOW, w, h, d, at, R, c * 0.6)
        else:
            lantern(m, *at, w=max(0.24, min(w, 0.42)), h=max(0.3, h))
    elif mat == 'steel':
        if i['material'].endswith('nocast') and max(w, h, d) > 6 and i['rx'] + i['rz'] != 0:
            return                                                  # only there for its collider
        m.box(METAL, w, max(h, 0.02), d, at, R, np.minimum(c, 0.1))
    elif mat == 'darkGlass':
        m.box(DARK, w, h, d, at, R, (0.012, 0.012, 0.014))
    elif mat == 'paint':
        if h < 1.2 and d > 1:                                       # bandstand rail
            for y in (-0.38, 0.4):
                m.box(PLASTER, 0.07, 0.07, d, np.array(at) + [0, y, 0], R, c)
            for q in range(7):
                m.lathe(PLASTER, [(0.03, -0.36), (0.055, -0.18), (0.028, 0.05), (0.035, 0.37)], 6, np.array(at) + R @ np.array([0, 0, -d / 2 + (q + 0.5) / 7 * d]), R, c, caps=(False, False))
        else:
            m.lathe(PLASTER, [(0.13, -h / 2), (0.13, -h / 2 + 0.2), (0.08, -h / 2 + 0.26), (0.065, h / 2 - 0.3), (0.12, h / 2 - 0.16), (0.12, h / 2)], 10, at, R, c)


def _round(m, i, mat, at, R, c):
    r, h, top, n = i['w'], i['h'], i['top'], i['sides']
    y = h / 2
    if mat == 'steel':
        if 2.4 < h < 2.8:
            cannon_barrel(m, at, R)
        elif h > 3:
            m.push(at[0], 0, at[2])
            m.lathe(METAL, [(0.09, 0.4), (0.055, 0.6), (0.055, 1.5), (0.08, 1.53), (0.055, 1.57), (0.045, 3.4), (0.09, 3.46), (0.04, 3.55), (0.04, 3.8)], 8, tint=IRON, caps=(False, False))
            m.pop()
        else:
            m.lathe(METAL, [(r, -y), (r, -y + 0.1), (r * 0.7, -y + 0.15), (r * 0.6, y)], 8, at, R, IRON)
    elif mat == 'tile':
        if r > 1:                                                   # bandstand roof: eight tiled slopes
            for q in range(8):
                a0, a1 = [(q + e) / 8 * 2 * math.pi for e in (0, 1)]
                p = [(math.sin(a) * rr, yy, math.cos(a) * rr) for rr, yy in ((r + 0.2, -y - 0.09), (top, y)) for a in (a0, a1)]
                wd, sl = 2 * r * math.sin(math.pi / 8), math.hypot(r - top, h)
                m.add(ROOF, p, [(0, 1, 3, 2)], at, R, c / lin('#a96a50'), uv=[(-wd / 4, 0), (wd / 4, 0), (-top / 6, sl / 2), (top / 6, sl / 2)])
                m.tube(ROOF, [np.array(at) + R @ (np.array(p[0]) + [0, 0.05, 0]), np.array(at) + R @ ((np.array(p[0]) + p[2]) / 2 + [0, 0.05, 0]), np.array(at) + R @ (np.array(p[2]) + [0, 0.05, 0])], 0.09, 6, c / lin('#a96a50') * 0.9)
            m.lathe(TIMBER, [(r + 0.18, -y - 0.10), (0.3, -y + 0.1)][::-1], 8, at, R, caps=(False, False), smooth=False)
            m.lathe(PLASTER, [(top, y), (0.3, y + 0.2), (0.1, y + 0.3), (0.16, y + 0.5), (0.0, y + 0.75)], 10, at, R, lin('#e9e6da'), caps=(False, False))
        else:
            m.push(at[0], at[1] - y, at[2])
            t = c * 1.2
            m.lathe(PLASTER, [(r * 0.8, 0), (top * 0.92, h * 0.78), (top * 1.08, h * 0.78), (top * 1.08, h), (top * 0.9, h), (top * 0.85, h * 0.85)], 9, tint=t, caps=(False, False), smooth=False)
            m.lathe(ADOBE, [(top * 0.9, h * 0.88), (0.001, h * 0.9)], 8, tint=(0.2, 0.15, 0.1), caps=(False, False))
            m.pop()
    elif mat == 'wood':
        if h > 3:
            bend = _rnd(at[0], at[2]) * 6
            k = r / 0.3
            m.push(at[0], at[1] - y, at[2])
            m.tube(TIMBER, [(0, -0.1, 0), (0.05 * k * math.cos(bend), h * 0.3, 0.05 * k * math.sin(bend)), (-0.05 * k, h * 0.65, 0.03 * k), (0, h, 0)], (r + top) / 2, 9, (1.25, 1.2, 1.15))
            m.lathe(TIMBER, [(r * 1.6, 0), (r * 1.1, 0.22 * k), (r * 0.9, 0.6 * k)], 9, tint=(1.25, 1.2, 1.15), caps=(False, False))
            m.pop()
        else:
            m.lathe(TIMBER, [(r * 0.94, -y), (r, -y * 0.6), (r, y * 0.6), (r * 0.94, y)], 14, at, R)
            m.lathe(METAL, [(0.07, -y - 0.05), (0.07, y + 0.05)], 8, at, R, IRON)
    elif mat == 'darkGlass':
        m.lathe(WATER, [(r + 0.1, 0), (0.001, 0)], 20, (at[0], at[1] - 0.1, at[2]), tint=(0.02, 0.035, 0.035), caps=(False, False))
    elif mat == 'concrete' and r > 1.5 and top == r and 0.7 < h < 0.9:   # fountain basin
        m.lathe(PLASTER, [(r + 0.1, -y), (r + 0.1, -y + 0.12), (r - 0.1, -y + 0.2), (r - 0.1, y - 0.14), (r + 0.05, y - 0.08), (r + 0.05, y), (r - 0.28, y), (r - 0.28, -y + 0.2)], n, at, R, c * 1.05, caps=(False, False), smooth=False)
    elif mat == 'concrete' and h > 6 and n > 8:                          # columns of the gate
        q = [(r * 1.25, -y), (r * 1.25, -y + 0.12), (r * 1.1, -y + 0.2), (r, -y + 0.3), (r, -y + h * 0.35), (top, y - 0.45), (top * 1.15, y - 0.42), (top, y - 0.34), (top * 1.35, y - 0.1), (top * 1.35, y)]
        m.lathe(PLASTER, q, 14, at, R, c * 1.05, caps=(False, False))
    else:
        if abs(r - 0.62) < 0.01 and i['rx']:
            for q in range(16):
                a = q / 16 * 2 * math.pi
                t = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
                m.box(PLASTER, 0.07, 0.1, 0.20 if q % 2 else 0.3, np.array(at) + R @ t @ np.array([0, y - 0.05, 0.74]), R @ t, lin('#c9b48c'))
        flat = n < 10
        m.lathe(ADOBE if mat == 'adobe' else PLASTER, [(r, -y), (top, y)], n if flat else min(n, 18), at, R, c / lin('#e2d6bd') if mat == 'adobe' else c * 1.08, caps=(False, top > 0.05), smooth=not flat, phase=math.pi / 4 if n == 4 else 0)


def _cloth(m, i, at, R, c):
    w, h, d = i['w'], i['h'], i['d']
    if h < 0.1:                                                     # canvas over a door
        long_x = w > d
        T = R @ (np.stack([(0, 0, 1), (-1, 0, 0), (0, -1, 0)], 1).astype(float) if long_x else np.stack([(1, 0, 0), (0, 0, 1), (0, -1, 0)], 1).astype(float))
        if long_x and i['rz'] > 0 or not long_x and i['rx'] < 0:    # always hang from the wall outwards
            T = T @ np.diag([-1., -1, 1])
        long, wide = max(w, d), min(w, d)
        m.sheet(CLOTH, wide, long, 1, 4, lambda s, t: np.array([0, 0, 0.09 * math.sin(math.pi * t)]), np.array(at) + T @ np.array([0, long / 2, 0]), T, c)
        edge = np.array(at) + T @ np.array([0, -long / 2, 0])
        m.sheet(CLOTH, wide, 0.24, 2, 1, lambda s, t: np.array([0, 0 if t == 0 or s == 0.5 else 0.07, 0]), edge, _side(np.array([0, 0, 1.0]) if not long_x else np.array([1.0, 0, 0])) if i['yaw'] == 0 else ss._turn(i['yaw']) @ _side((0, 0, 1) if not long_x else (1, 0, 0)), c)
    elif h < 1:                                                     # washing
        T = R if w > d else R @ _turn_y(math.pi / 2)
        k = _rnd(*at) * 6
        m.sheet(CLOTH, max(w, d) * 0.95, h, 5, 3, lambda s, t: np.array([0, 0.03 * math.cos(s * 6.28), 0.07 * t * math.sin(s * 9 + k)]), np.array(at) + [0, h / 2, 0], T, c)
    else:                                                           # team banner
        T = R if w > d else R @ _turn_y(math.pi / 2)
        wide = max(w, d)
        for s in (-1, 1):
            U = T @ np.diag([s, 1., s])
            m.sheet(CLOTH, wide, h, 6, 8, lambda a, t: np.array([0, 0.30 * abs(a - 0.5) * (1 if t > 0.99 else 0) * -1, 0.05 * t * math.sin(a * 8 * s + 1) * s + 0.012]), np.array(at) + [0, h / 2, 0], U, c)
        m.lathe(TIMBER, [(0.03, -wide / 2 - 0.12), (0.03, wide / 2 + 0.12)], 7, np.array(at) + [0, h / 2, 0], T @ np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.]]))


def ground(m, half_x, half_z, step=2.0):
    """Cobbles with a gentle, uneven lie that comes back to level at the edges."""
    nx, nz = round(2 * half_x / step), round(2 * half_z / step)
    v = []
    for j in range(nz + 1):
        for i in range(nx + 1):
            x, z = -half_x + i * step, -half_z + j * step
            e = min(1, (half_x - abs(x)) / 3, (half_z - abs(z)) / 3)
            v.append((x, -0.012 - 0.03 * e * _rnd(x, z, 1), z))
    m.add(COBBLE, v, [(j * (nx + 1) + i, (j + 1) * (nx + 1) + i, (j + 1) * (nx + 1) + i + 1, j * (nx + 1) + i + 1) for j in range(nz) for i in range(nx)], smooth=True)


def drains(m, data):
    """Iron gratings in the gutter at each road mouth."""
    for k, s in enumerate(data.get('sides', [])):
        if s != 'road' or data.get('cells') != 1:
            continue
        dx, dz = [(0, -1), (1, 0), (0, 1), (-1, 0)][k]
        for e in (-1, 1):
            m.push(dx * 12.2 - dz * e * 5.65, 0, dz * 12.2 + dx * e * 5.65, math.pi / 2 if dx else 0)
            m.box(DARK, 0.36, 0.012, 0.86, (0, 0.002, 0), tint=(0.004, 0.004, 0.004), skip=('-y',))
            for q in range(9):
                m.box(METAL, 0.40, 0.022, 0.035, (0, 0.006, -0.4 + q * 0.1), tint=(0.09, 0.07, 0.06), skip=('-y',))
            for q in (-1, 1):
                m.box(METAL, 0.05, 0.026, 0.92, (q * 0.2, 0.006, 0), tint=(0.09, 0.07, 0.06), skip=('-y',))
            m.pop()


def weeds(m, items):
    for i in items:
        if i['material'] == 'adobe' and i['shape'] == 'box' and i['y'] - i['h'] / 2 < 0.05 and i['h'] > 1 and max(i['w'], i['d']) > 3 and not i['rz']:
            turned = abs(math.sin(i['yaw'])) > 0.7
            w, d = (i['d'], i['w']) if turned else (i['w'], i['d'])
            for q in range(min(5, int(max(w, d) / 3))):
                r, s = _rnd(i['x'], i['z'], q), 1 if _rnd(q, i['x'], i['z']) > 0.5 else -1
                x, z = ((r - 0.5) * w * 0.94, s * (d / 2 + 0.06)) if w > d else (s * (w / 2 + 0.06), (r - 0.5) * d * 0.94)
                m.leaves(i['x'] + x, 0.13, i['z'] + z, 0.17, 0.13, 7, lin('#6f8a40') * 1.4, q, 0.24)


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False):
    """A finished block, or a whole stage. Returns the root; root['triangles'] has the count without props and vehicles."""
    name = name or data.get('name', 'Block')
    items = [i for i in data['items'] if far or not (i['material'].startswith('facade') or max(abs(i['x']), abs(i['z'])) > 92)]
    m, blocked = Model(), _blocked(items)
    for i, e in zip(items, _trims(items)):
        _item(m, {**i, 'h': i['h'] - e, 'w': i['w'] - e, 'd': i['d'] - e} if e else i, blocked, lean)
    for s in data.get('signs', []):
        n = _turn_y(s['yaw']) @ np.array([0, 0, 1.0])
        p = np.array([s['x'], s['y'], s['z']])
        m.box(TIMBER, s['w'] + 0.2, s['h'] + 0.2, 0.08, p, _turn_y(s['yaw']), bevel=0.02)
        m.box(PLASTER, s['w'], s['h'], 0.03, p + n * 0.05, _turn_y(s['yaw']), lin(s['bg'] if s['bg'] != '#efe4c8' else s['fg']), skip=('-z',))
        text(m, s['lines'][0], p + n * 0.08, s['yaw'], s['h'] * 0.95, lin('#efe4c8'))
    for w in data.get('wires', []):
        wire(m, *[(w[k]['x'], w[k]['y'], w[k]['z']) for k in 'ab'], w['sag'], w['flags'])
    if detail and not lean:
        weeds(m, items)
    if detail:
        drains(m, data)
    if floor:
        size = data.get('size')
        if size and data.get('cells'):
            ground(m, size[0] / 2, size[1] / 2)
        elif 'layout' in data:
            ground(m, 80, 80)
    if data.get('cells') and m.triangles() > LIMIT and not lean:
        return block(data, name, props, floor, far, detail, True)             # crowded block: simpler balusters and no rafters
    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = Model()
        for p in data['props']:
            q.push(p['x'], p['y'], p['z'], p['yaw'])
            PROPS[p['id']][1](q)
            q.pop()
        if q.parts:
            q.objects(f'{name} props', root)
    return root
