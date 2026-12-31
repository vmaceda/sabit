"""SABIT: what the stages without streets share. Laot (sea village), Palawan (karst cove) and Terraces (rice country) are built from these.

Cliffs grow out of the plan's boxes (`cliff`), roofs are laid course by course (`gable`, `pyramid`), huts have real openings with propped shutters
(`hut`), decks are single boards (`deck`), boats are lofted from their ribs (`hull`). Everything works in the game's axes: Y up, north is -Z, metres.
"""
import math
import os
import sys

import bpy
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import sabit_abo as sa  # noqa: E402
import sabit_divisoria as sd  # noqa: E402
import sabit_intramuros as si  # noqa: E402
import sabit_kit as sk  # noqa: E402
import sabit_vehicles as sv  # noqa: E402

PLANK, NIPA, COGON, SAWALI, BARNACLE, SAIL, YERO = 'driftwood_plank', 'nipa_wall', 'thatch_cogon', 'sawali_weave', 'barnacle_post', 'sail_striped', 'rusted_yero'
KARST, SAND, STONE, MUD, GRASS, RICE, LEAF, HULL = 'karst_limestone', 'coral_sand', 'terrace_stone', 'trodden_earth', 'rampart_grass', 'rice_seedling', 'leaf_cards', 'bangka_paint'
METAL, PAINT, CLOTH, DARK, RUBBER, GLOW, WATER = 'metal', 'paint', 'cloth', 'dark', 'rubber', 'glow', 'water'
TILES = {PLANK: 2.0, NIPA: 1.6, COGON: 2.0, SAWALI: 1.2, BARNACLE: 1.0, SAIL: 3.0, YERO: 2.0, KARST: 4.0, SAND: 2.0, STONE: 2.0, MUD: 3.0, GRASS: 2.0, RICE: 1.2, LEAF: 1.0, HULL: 2.0}
CARDS = (LEAF, RICE)

I3 = np.eye(3)
lin, rnd, turn_y, Face, lumps, coarse, field = si.lin, si._rnd, si._turn_y, sd.Face, sa.lumps, sa.coarse, sa.field
BAMBOO = np.array((0.42, 0.30, 0.13))
STEEL = np.array((0.24, 0.235, 0.23))
BLACK = np.array((0.008, 0.007, 0.006))
pick = sd.pick


def tiles(*names):
    own = {n: TILES[n] for n in names}
    si.TILE.update(own)
    return own


def material(name):
    """A Blender material called literally `name`, with the vertex colour laid over its picture."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name not in TILES or name == LEAF:
        return si.material(name) if name == LEAF or sv.SURFACES.get(name) or name in (WATER, si.TOWER) else sd.divisoria_material(name)
    if name == RICE:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        t = m.node_tree
        b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
        p = t.nodes.new('ShaderNodeTexImage')
        p.image = bpy.data.images.load(os.path.join(_HERE, '..', 'textures', RICE, f'{RICE}_basecolor.png'), check_existing=True)
        cut = t.nodes.new('ShaderNodeMath')
        cut.operation, cut.inputs[1].default_value = 'GREATER_THAN', 0.45
        t.links.new(p.outputs['Alpha'], cut.inputs[0])
        t.links.new(cut.outputs[0], b.inputs['Alpha'])
        c, b.inputs['Roughness'].default_value = p.outputs['Color'], 0.6
    else:
        m = sk.pbr(name, relief='bump', weather=0.0)
        m.name = name
        t = m.node_tree
        b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
        c = b.inputs['Base Color'].links[0].from_socket
    tint = t.nodes.new('ShaderNodeVertexColor')
    tint.layer_name = 'Tint'
    x = t.nodes.new('ShaderNodeMix')
    x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
    x.inputs[0].default_value = 1.0
    t.links.new(c, x.inputs[6])
    t.links.new(tint.outputs[0], x.inputs[7])
    t.links.new(x.outputs[2], b.inputs['Base Color'])
    return m


# ------------------------------------------------------------------ noise
_vol = np.random.default_rng(77).random((32, 32, 32))


def noise(x, y, z):
    """Smooth noise from 0 to 1, about one hump per metre. Takes whole arrays."""
    x, y, z = np.broadcast_arrays(*[np.asarray(q, float) for q in (x, y, z)])
    ix, iy, iz = [np.floor(q).astype(int) for q in (x, y, z)]
    fx, fy, fz = [(q - i) ** 2 * (3 - 2 * (q - i)) for q, i in ((x, ix), (y, iy), (z, iz))]
    g = lambda a, b, c: _vol[(ix + a) & 31, (iy + b) & 31, (iz + c) & 31]
    lo = (g(0, 0, 0) * (1 - fx) + g(1, 0, 0) * fx) * (1 - fy) + (g(0, 1, 0) * (1 - fx) + g(1, 1, 0) * fx) * fy
    hi = (g(0, 0, 1) * (1 - fx) + g(1, 0, 1) * fx) * (1 - fy) + (g(0, 1, 1) * (1 - fx) + g(1, 1, 1) * fx) * fy
    return lo * (1 - fz) + hi * fz


# ------------------------------------------------------------------ rock
def nets(f, lo, hi, step):
    """The surface where f is 0, as four-sided faces (naive surface nets). f takes arrays of x, y, z and is negative inside."""
    ax = [np.arange(a, b + s * 1.001, s) for a, b, s in zip(lo, hi, np.broadcast_to(step, 3))]
    G = np.meshgrid(*ax, indexing='ij')
    D = f(*G)
    inside = D < 0
    n = np.array(D.shape) - 1
    corner = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
    cut = lambda A, k: A[k[0]:n[0] + k[0], k[1]:n[1] + k[1], k[2]:n[2] + k[2]]
    count = sum(cut(inside, k).astype(int) for k in corner)
    live = (count > 0) & (count < 8)
    ids = np.full(tuple(n), -1)
    ids[live] = np.arange(live.sum())
    P, W = np.zeros((live.sum(), 3)), np.zeros(live.sum())
    val = {k: cut(D, k)[live] for k in corner}
    for k in corner:
        for a in range(3):
            if k[a]:
                continue
            q = tuple(1 if i == a else v for i, v in enumerate(k))
            d0, d1 = val[k], val[q]
            on = (d0 < 0) != (d1 < 0)
            t = np.where(on, d0 / np.where(on, d0 - d1, 1), 0)
            for i in range(3):
                P[:, i] += np.where(on, k[i] + (t if i == a else 0), 0)
            W += on
    P /= W[:, None]
    base = np.stack(np.nonzero(live), 1)
    V = np.stack([ax[i][0] + (base[:, i] + P[:, i]) * (ax[i][1] - ax[i][0]) for i in range(3)], 1)
    F = []
    for a in range(3):
        u, w = (a + 1) % 3, (a + 2) % 3
        s0 = [slice(1, -1)] * 3
        s1 = [slice(1, -1)] * 3
        s0[a], s1[a] = slice(0, -1), slice(1, None)
        A, B = inside[tuple(s0)], inside[tuple(s1)]
        for flip, on in ((False, A & ~B), (True, ~A & B)):
            e = np.stack(np.nonzero(on), 1)
            if not len(e):
                continue
            e[:, u] += 1
            e[:, w] += 1
            c = []
            for du, dw in ((0, 0), (-1, 0), (-1, -1), (0, -1)):
                q = e.copy()
                q[:, u] += du
                q[:, w] += dw
                c.append(ids[q[:, 0], q[:, 1], q[:, 2]])
            c = np.stack(c, 1)
            F.append(c[:, ::-1] if flip else c)
    F = np.vstack(F)
    return V, F[(F >= 0).all(1)]


def _box_sd(x, y, z, b, r):
    if b.get('rz'):
        c, s = math.cos(b['rz']), math.sin(b['rz'])
        x, y = b['x'] + (x - b['x']) * c + (y - b['y']) * s, b['y'] - (x - b['x']) * s + (y - b['y']) * c
    r = min(r, min(b['w'], b['d'], b['h']) * 0.4)
    q = [np.abs(p - b[k]) - b[s] / 2 + r for p, k, s in ((x, 'x', 'w'), (y, 'y', 'h'), (z, 'z', 'd'))]
    out = np.sqrt(sum(np.maximum(v, 0) ** 2 for v in q))
    return out + np.minimum(np.maximum(np.maximum(q[0], q[1]), q[2]), 0) - r


def cliff(m, blocks, limit=None, step=(0.5, 0.85, 1.5), spikes=1.5, seed=0.0, foot=-0.5, notch=0.35, rough=1.0):
    """Karst: the plan's boxes and stumps melted into one mass, fluted by the rain, sharp on top and undercut at the foot.
    limit: half sizes of the cell. Blocks that touch its rim are drawn on a little, so that the next cell's rock meets them."""
    B = []
    for b in blocks:
        b = dict(b)
        if b['shape'] == 'cylinder':
            r = b['w']
            b.update(w=r * 1.7, d=r * 1.7)
        if limit:
            for k, s, half in (('x', 'w', limit[0]), ('z', 'd', limit[1])):
                a, e = b[k] - b[s] / 2, b[k] + b[s] / 2
                a, e = (a - 0.8 if a < -half + 0.25 else a), (e + 0.8 if e > half - 0.25 else e)
                b[k], b[s] = (a + e) / 2, e - a
        if b['y'] - b['h'] / 2 < 0.3:
            top = b['y'] + b['h'] / 2
            b['y'], b['h'] = (top + foot - 1) / 2, top - foot + 1
        if b.get('rz'):
            c, q = abs(math.cos(b['rz'])), abs(math.sin(b['rz']))
            b['W'], b['H'] = b['w'] * c + b['h'] * q, b['w'] * q + b['h'] * c
        B.append(b)
    s = step[coarse(m)]

    def f(x, y, z):
        jag = noise(x * 0.9 + seed, 3.3, z * 0.9) * 0.6 + noise(x * 2.1, 9.1 + seed, z * 2.1) * 0.4
        up = np.clip((y - 3.2) / 3.0, 0, 1)
        yy = y - spikes * up * (np.abs(2 * jag - 1) ** 0.8 * -1.3 + 0.75)
        d = None
        for b in B:
            q = _box_sd(x, yy, z, b, 0.7)
            if d is None:
                d = q
            else:                                                             # melt them together
                h = np.clip(0.5 + 0.5 * (q - d) / 0.9, 0, 1)
                d = q * (1 - h) + d * h - 0.9 * h * (1 - h)
        wx, wz = x + 1.1 * noise(x * 0.4, y * 0.25, z * 0.4 + 5), z + 1.1 * noise(x * 0.4 + 9, y * 0.25, z * 0.4)
        flute = 1 - np.abs(2 * noise(wx * 0.85 + seed, y * 0.12, wz * 0.85) - 1)
        rill = 1 - np.abs(2 * noise(wx * 1.9, y * 0.22 + seed, wz * 1.9) - 1)
        ledge = noise(x * 0.16, y * 0.75 + seed, z * 0.16)
        low = np.exp(-((y - 0.75) / 0.6) ** 2)
        return d - rough * (0.62 * flute ** 1.5 - 0.30 + 0.2 * rill ** 2 + 0.3 * (ledge - 0.5)) + notch * low
    reach = lambda b, q: b.get({'w': 'W', 'h': 'H'}.get(q), b[q]) / 2
    lo = [min(b[k] - reach(b, q) for b in B) - 1.1 for k, q in (('x', 'w'), ('y', 'h'), ('z', 'd'))]
    hi = [max(b[k] + reach(b, q) for b in B) + 1.1 + (spikes if k == 'y' else 0) for k, q in (('x', 'w'), ('y', 'h'), ('z', 'd'))]
    lo[1] = foot
    if limit:                                                                 # never further than the overlap
        lo[0], hi[0], lo[2], hi[2] = max(lo[0], -limit[0] - 0.55), min(hi[0], limit[0] + 0.55), max(lo[2], -limit[1] - 0.55), min(hi[2], limit[1] + 0.55)
        g = f

        def f(x, y, z):
            return np.maximum(np.maximum(g(x, y, z), np.abs(x) - limit[0] - 0.4), np.abs(z) - limit[1] - 0.4)
        lo[0], hi[0], lo[2], hi[2] = lo[0] - s, hi[0] + s, lo[2] - s, hi[2] + s
    V, F = nets(f, lo, hi, (s, s * 1.1, s))
    e = 0.35                                                                  # hollow places stay dark, edges bleach
    here = f(V[:, 0], V[:, 1], V[:, 2])
    N = np.stack([f(*(V + np.eye(3)[i] * e).T) - f(*(V - np.eye(3)[i] * e).T) for i in range(3)], 1)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-6)
    open_ = np.clip(f(*(V + N * 0.8).T) / 0.8, 0, 1.2) + np.clip(f(*(V + N * 0.8 + (0, 0.9, 0)).T) / 1.7, -0.5, 1) * 0.5
    shade = 0.42 + 0.44 * np.clip(open_, 0, 1.4)
    wide = noise(V[:, 0] * 0.23, V[:, 1] * 0.3 + seed, V[:, 2] * 0.23)
    c = np.array((1.0, 0.99, 0.95)) * (shade * (0.78 + 0.45 * wide))[:, None]
    wet = np.clip(1 - (V[:, 1] - 0.1) / 1.1, 0, 1)
    c *= (1 - 0.5 * wet)[:, None]
    green = np.clip(N[:, 1] * 1.6 - 0.35, 0, 1) * np.clip((V[:, 1] - 2) / 2, 0, 1) * np.clip(0.4 + 1.2 * noise(V[:, 0] * 0.7, 1.7, V[:, 2] * 0.7), 0, 1)
    c = c * (1 - green[:, None] * 0.75) + np.array((0.30, 0.42, 0.12)) * (green * 0.75 * (0.6 + 0.7 * wide))[:, None]
    m.add(KARST, V, F, tint=c, smooth=True)
    return V, N


def growth(m, V, N, seed, count=26, tint=(0.46, 0.60, 0.33)):
    """Bushes on the ledges and tops of a cliff, and creepers that hang over the edge."""
    g = np.random.default_rng(int(seed * 1000) + 3)
    top = np.nonzero((N[:, 1] > 0.45) & (V[:, 1] > 3.0))[0]
    if not len(top):
        return
    count = (count, count * 2 // 3, count // 3)[coarse(m)]
    for i in g.choice(top, min(count, len(top)), replace=False):
        x, y, z = V[i]
        r = g.uniform(0.6, 1.5)
        k = np.asarray(tint) * g.uniform(0.6, 1.1) * (1, g.uniform(0.88, 1.08), 1)
        m.leaves(x, y + r * 0.35, z, r, r * g.uniform(0.6, 0.95), int(17 * r), k, seed + i, size=0.76 + 0.3 * r)
    side = np.nonzero((np.abs(N[:, 1]) < 0.35) & (V[:, 1] > 3.4))[0]
    if coarse(m) or not len(side):
        return
    for i in g.choice(side, min(count // 2, len(side)), replace=False):       # strands of leaves down the face
        p, n = V[i], N[i] * (1, 0, 1)
        long = g.uniform(0.8, 2.4)
        w = 0.32
        s = np.cross((0, 1, 0), n)
        s /= max(np.linalg.norm(s), 1e-6)
        k = np.asarray(tint) * g.uniform(0.5, 0.95)
        v, uv, f = [], [], []
        for q in range(max(2, round(long / 0.45))):
            c = p + n * (0.22 + 0.05 * q) - np.array((0, q * 0.42, 0)) + s * 0.12 * math.sin(q * 2 + i)
            b = len(v)
            v += [c - s * w - (0, 0.3, 0), c + s * w - (0, 0.3, 0), c + s * w + (0, 0.3, 0), c - s * w + (0, 0.3, 0)]
            uv += [(0, 0), (1, 0), (1, 1), (0, 1)]
            f.append((b, b + 1, b + 2, b + 3))
        m.add(LEAF, v, f, tint=k, uv=uv, normal=n + (0, 0.4, 0))


def boulder(m, at, r, seed, mat=KARST, squash=0.72, tint=(0.8, 0.79, 0.76), detail=2, rough=0.2):
    """One loose rock, lying a little in the ground."""
    if coarse(m) == 2 and r < 0.35:
        return
    V, F = sa.ball(max(0, detail - coarse(m)))
    n = 1 + rough * np.sin(V[:, 0] * 3.1 + seed * 5) * np.sin(V[:, 1] * 2.7 + seed * 3) + rough * 0.8 * np.sin(V[:, 2] * 4.3 + seed * 7 + V[:, 0] * 2)
    if detail > 1:
        n += 0.5 * (noise(V[:, 0] * 2.6 + seed, V[:, 1] * 2.6, V[:, 2] * 2.6 + seed) - 0.5)
    for k in range(4 if detail else 0):
        d = np.array((math.sin(seed * 7 + k * 2.1), 0.6 * math.cos(seed * 3 + k * 1.7), math.cos(seed * 7 + k * 2.1)))
        d /= np.linalg.norm(d)
        n = np.minimum(n, 0.86 / np.maximum(V @ d, 0.05))
    v = V * n[:, None] * r * (1, squash, 1)
    c = np.asarray(tint, float) * (0.62 + 0.38 * np.clip(0.5 + 0.7 * V[:, 1:2], 0, 1))
    t = TILES[mat]
    m.add(mat, v, F, at, turn_y(seed), c, uv=np.stack([v[:, 0] + v[:, 1] * 0.6 + seed, v[:, 2] * 0.8 + v[:, 1]], 1) / t * 1.6, smooth=True)


# ------------------------------------------------------------------ sticks and boards
def frame(a, b):
    """Turns the y axis along a to b."""
    y = np.asarray(b, float) - np.asarray(a, float)
    y /= max(np.linalg.norm(y), 1e-9)
    x = np.cross(y, (0, 0, 1) if abs(y[2]) < 0.9 else (1, 0, 0))
    x /= np.linalg.norm(x)
    return np.stack([x, y, np.cross(x, y)], 1)


def stick(m, a, b, r, r1=None, tint=(0.8, 0.78, 0.74), sides=7, mat=PLANK, caps=(True, True), bow=0.0, seed=0.0):
    """A round pole of wood. The grain of the plank texture runs along it."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    r1 = r if r1 is None else r1
    sides = max(4, sides - (r < 0.06, 2, 3)[coarse(m)])
    R, L = frame(a, b), np.linalg.norm(b - a)
    n = 1 if coarse(m) or (L < 2.5 and not bow) else max(2, round(L / 1.5))
    row = int(rnd(a[0], a[2], seed + 1) * 97) % 10
    v, uv, c, f = [], [], [], []
    for j in range(n + 1):
        t = j / n
        q = (r + (r1 - r) * t) * (1 + 0.07 * math.sin(j * 2.4 + a[0] + a[2]) * (n > 1))
        off = bow * math.sin(math.pi * t)
        for i in range(sides + 1):
            w = i / sides * 2 * math.pi
            v.append((math.sin(w) * q + off, L * t, math.cos(w) * q))
            uv.append((L * t / 2 + row * 0.13, 1 - (row + 0.06 + 0.88 * abs(1 - 2 * i / sides)) / 10))
            c.append(np.asarray(tint, float) * (0.92 + 0.12 * math.sin(w * 2 + row)))
    k = sides + 1
    f = [(j * k + i, j * k + i + 1, (j + 1) * k + i + 1, (j + 1) * k + i) for j in range(n) for i in range(sides)]
    nrm = [(math.sin(i / sides * 2 * math.pi), 0, math.cos(i / sides * 2 * math.pi)) for _ in range(n + 1) for i in range(k)]
    if mat != PLANK:
        uv = [(u * 2 / TILES.get(mat, 1), w * 2) for u, w in uv]
    m.add(mat, v, f, a, R, np.array(c), uv=uv, normal=np.array(nrm))
    for on, j, flip in ((caps[0], 0, True), (caps[1], n, False)):
        if on and coarse(m) < 2:
            ring = [j * k + i for i in range(sides)]
            m.add(mat, v, [tuple(ring[::-1] if flip else ring)], a, R, np.asarray(tint, float) * 0.8, uv=[(p[0] * 0.5, 0.045 + p[2] * 0.2) for p in v] if mat == PLANK else 'wall')


def cane(m, a, b, r, tint=BAMBOO, sides=6, r1=None, plain=False):
    """Bamboo: a smooth stem with a ring at every joint. plain: without the rings, for the many canes of a house."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    n = max(1, round(L / 0.42)) if not coarse(m) and not plain else 1
    sides = max(3, sides - (2 * plain, 2, 3)[coarse(m)])
    r1 = r * 0.85 if r1 is None else r1
    v, c, nrm = [], [], []
    age = np.asarray(tint, float) * (0.8 + 0.4 * rnd(a[0], b[1], a[2]))
    rows = []
    for j in range(n + 1):
        t = j / n
        q = r + (r1 - r) * t
        rows += [(t * L, q * 1.0, 1.0)] if n == 1 else [(max(0, t * L - 0.022), q, 0.95), (t * L, q * 1.13, 0.5), (min(L, t * L + 0.022), q, 1.15)]
    for y, q, k in rows:
        for i in range(sides):
            w = i / sides * 2 * math.pi
            v.append((math.sin(w) * q, y, math.cos(w) * q))
            nrm.append((math.sin(w), 0, math.cos(w)))
            c.append(age * k)
    f = [(j * sides + i, j * sides + (i + 1) % sides, (j + 1) * sides + (i + 1) % sides, (j + 1) * sides + i) for j in range(len(rows) - 1) for i in range(sides)]
    m.add(PAINT, v, f, a, frame(a, b), np.array(c), normal=np.array(nrm))
    if not coarse(m) and not plain:
        m.add(PAINT, v, [tuple(range(sides))[::-1], tuple((len(rows) - 1) * sides + i for i in range(sides))], a, frame(a, b), age * 0.5)


def board(m, w, h, d, at, turn=I3, tint=(1, 1, 1), row=None, skip=()):
    """One sawn board: its longest side follows the grain, and each face is cut from one plank of the picture."""
    row = int(rnd(*at, 3) * 97) % 10 if row is None else row % 10
    S = np.array((w, h, d))
    k = int(S.argmax())
    o = [i for i in range(3) if i != k]
    V, F, U = [], [], []
    thin = coarse(m) and sorted(S)[1] < 0.25                                    # its ends are a few pixels from here
    for a in range(3):
        for s in (1, -1):
            if thin and a == k:
                continue
            if ('+' if s > 0 else '-') + 'xyz'[a] in skip:
                continue
            u, t = (a + 1) % 3, (a + 2) % 3
            b = len(V)
            for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                c = np.zeros(3)
                c[a], c[u], c[t] = s, p * s, q
                x = c * S / 2
                V.append(x)
                along = x[k] if a != k else x[o[0]] * 0.3
                across = next(x[i] / S[i] for i in range(3) if i not in (a, k)) if a != k else x[o[1]] / S[o[1]]
                wide = min(1.0, max(0.12, (S[[i for i in range(3) if i not in (a, k)][0]] if a != k else 0.1) / 0.2))
                U.append((along / 2 + row * 0.27 + a * 0.1, 1 - (row + 0.5 + across * 0.86 * wide) / 10))
            F.append((b, b + 1, b + 2, b + 3))
    m.add(PLANK, V, F, at, turn, np.asarray(tint, float) * (0.86 + 0.28 * rnd(at[0], at[2], row)), uv=U)


def deck(m, x0, x1, z0, z1, top, seed, along=None, wide=0.235, tint=(1, 1, 1), thick=0.05, ends=True):
    """A floor of loose boards with gaps the water shows through. From further off one picture of boards does."""
    w, d = x1 - x0, z1 - z0
    along = along or ('x' if w <= d else 'z')                                  # boards lie across the way one walks
    A, B = (w, d) if along == 'x' else (d, w)
    n = max(1, round(B / (wide * (1.45 if w * d > 60 else 1.1))))
    if coarse(m):
        v = [(x0, top, z0), (x1, top, z0), (x1, top, z1), (x0, top, z1)]
        uv = [((x if along == 'x' else z) / 2, (z if along == 'x' else x) / 2 * 0.85 + seed) for x, _, z in v]
        lo = [(x, top - 0.14, z) for x, _, z in v]
        m.add(PLANK, v, [(3, 2, 1, 0)], tint=np.asarray(tint, float) * 0.86, uv=uv)
        m.add(PLANK, lo, [(0, 1, 2, 3)], tint=np.asarray(tint, float) * 0.25, uv=uv)
        m.add(PLANK, v + lo, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], tint=np.asarray(tint, float) * 0.6, uv=[(p[0] / 2 + p[2] / 2, 1 - (0.012 if p[1] == top else 0.085)) for p in v + lo])
        return
    V, F, U, C = [], [], [], []
    for i in range(n):
        b0, b1 = B * i / n + 0.008, B * (i + 1) / n - 0.008
        cuts = [0.0]
        while A - cuts[-1] > 5.2:
            cuts.append(cuts[-1] + 2.4 + 2.4 * rnd(i, seed, len(cuts)))
        cuts.append(A)
        for j, (a0, a1) in enumerate(zip(cuts, cuts[1:])):
            r = [rnd(i, j, seed, q) for q in range(6)]
            a0 += 0.006 if j else (r[0] - 0.5) * 0.10 * (A > 2)
            a1 += -0.006 if j < len(cuts) - 2 else (r[1] - 0.5) * 0.10 * (A > 2)
            y = top - 0.006 - 0.012 * r[2]
            tip = (r[3] - 0.5) * 0.012
            row, u0 = int(r[4] * 97) % 10, r[5] * 3
            c = np.asarray(tint, float) * (0.68 + 0.42 * r[3]) * (1, 0.985 + 0.02 * r[0], 0.95 + 0.06 * r[1])
            k = len(V)
            for yy, dy in ((y, 0), (y - thick, 1)):
                for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1)):
                    q = yy + (tip if b == b0 else -tip)
                    V.append((x0 + a, q, z0 + b) if along == 'x' else (x0 + b, q, z0 + a))
                    U.append((a / 2 + u0, 1 - (row + (0.07 if b == b0 else 0.93) + (0.0 if not dy else 0.0)) / 10))
                    C.append(c * (1 if not dy else 0.35))
            # The long edges between two boards are never seen, only those at the rim.
            q = [(3, 2, 1, 0)] if not ends else [(3, 2, 1, 0)] + [(0, 1, 5, 4)] * (i == 0) + [(2, 3, 7, 6)] * (i == n - 1) + [(1, 2, 6, 5)] * (j == len(cuts) - 2) + [(3, 0, 4, 7)] * (j == 0)
            F += [tuple(k + e for e in (f if along == 'x' else f[::-1])) for f in q]
    m.add(PLANK, V, F, tint=np.array(C), uv=U)
    if not ends:                                                               # one strip round the rim stands for all their ends
        lo = top - 0.02 - thick
        r = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        m.add(PLANK, [(x, y, z) for y in (top - 0.012, lo) for x, z in r], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], tint=np.asarray(tint, float) * 0.6, uv=[((x + z) / 2, 1 - (row + (0.1 if y > lo else 0.9)) / 10) for y in (top - 0.012, lo) for x, z in r])
    if top > 2:                                                                # somebody walks below
        v = [(x0, top - thick - 0.02, z0), (x1, top - thick - 0.02, z0), (x1, top - thick - 0.02, z1), (x0, top - thick - 0.02, z1)]
        m.add(PLANK, v, [(0, 1, 2, 3)], tint=np.asarray(tint, float) * 0.5, uv=[((p[0] if along == 'x' else p[2]) / 2, (p[2] if along == 'x' else p[0]) / 2) for p in v])


# ------------------------------------------------------------------ thatch
def gable(m, w, d, h, at, yaw, seed, mat=NIPA, tint=(1, 1, 1), thick=0.2, end=SAWALI, end_tint=(0.85, 0.8, 0.72), over=0.12, wall=None):
    """A pitched roof, ridge along x, its box w x h x d standing on `at`. Laid in courses, a little sagged, ragged at the eaves.
    wall: how far the gable wall stands in from the end of the roof."""
    k = coarse(m)
    m.push(*at, yaw)
    tint = np.asarray(tint, float)
    L = math.hypot(d / 2, h)
    rows = max(3, round(L / (0.5, 1.2, 9)[k])) if k < 2 else 1
    cols = max(2, round(w / ((0.75 if w < 12 else 1.2), 2.2, 99)[k])) if k < 2 else 1
    t = TILES[mat]
    xs = np.linspace(-w / 2, w / 2, cols + 1)
    n = np.array((0, d / 2 / L, h / L))                                        # out of the slope that faces +z
    sag = lambda x, s: -0.10 * (1 - (2 * x / w) ** 2) * (0.4 + 0.6 * s) + 0.05 * (rnd(round(x, 2), seed) - 0.5)
    for side in (1, -1):
        V, U, C, F = [], [], [], []
        for j in range(rows):
            s0, s1 = j / rows, (j + 1) / rows
            for i, x in enumerate(xs):
                for s, up in ((s0, 0.052 if k == 0 else 0.0), (min(1.0, s1 + 0.02), 0.0)):
                    rag = (rnd(i, j, seed) - 0.5) * (0.14 if s == s0 and k == 0 else 0)
                    e = s * L + rag - (0.12 if j == 0 and s == s0 else 0)
                    p = np.array((x + (rnd(j, i, seed + 1) - 0.5) * 0.06 * (0 < i < cols), h * e / L + sag(x, s) * (k < 2), side * (d / 2 * (1 - e / L))))
                    p += n * (1, 1, side) * (thick + up)
                    V.append(p)
                    U.append((side * x / t + seed, e / t + seed * 3))
                    wear = 0.72 + 0.35 * noise(x * 0.8 + seed * 9, j * 0.7, side * 2 + seed)
                    C.append(tint * wear * (0.8 if s == s0 and k == 0 and j else 1))
            b = len(V) - 2 * (cols + 1)
            F += [(b + 2 * i, b + 2 * i + 2, b + 2 * i + 3, b + 2 * i + 1)[::side] for i in range(cols)]
            if k == 0 and j:                                                    # the thickness of the course that lies on top
                a = len(V)
                for i, x in enumerate(xs):
                    p = V[b + 2 * i]
                    V += [p, p - n * (1, 1, side) * 0.06]
                    U += [(side * x / t, s0 * L / t), (side * x / t, s0 * L / t - 0.03)]
                    C += [tint * 0.30, tint * 0.2]
                F += [(a + 2 * i + 1, a + 2 * i + 3, a + 2 * i + 2, a + 2 * i)[::side] for i in range(cols)]
        m.add(mat, V, F, tint=np.array(C), uv=U)
        # cut ends along the eaves, and the dark side below
        e0 = V[0:2 * (cols + 1):2]
        a = [p - n * (1, 1, side) * (thick + 0.02) + (0, 0.02, 0) for p in e0]
        v = list(e0) + a
        q = cols + 1
        m.add(mat, v, [(q + i, q + i + 1, i + 1, i)[::side] for i in range(cols)], tint=np.array([tint * 0.62] * q + [tint * 0.22] * q), uv=[(side * p[0] / t, p[1] / t * 0.5) for p in v])
        lo = [(-w / 2, 0, side * d / 2), (w / 2, 0, side * d / 2), (w / 2, h, 0), (-w / 2, h, 0)]
        m.add(mat, lo, [(0, 1, 2, 3)[::-side]], tint=tint * 0.3, uv=[(p[0] / t, (p[1] + p[2]) / t) for p in lo])
        for x in (-w / 2, w / 2):                                               # verge: the layers seen from the end
            v = [(x, 0, side * d / 2), (x, h, 0), np.array((x, h, 0)) + n * (1, 1, side) * (thick + 0.03), np.array((x, 0, side * d / 2)) + n * (1, 1, side) * (thick + 0.03)]
            m.add(mat, v, [(0, 1, 2, 3)[::(1 if (x > 0) == (side < 0) else -1)]], tint=tint * 0.45, uv=[(0, 0), (L / t, 0), (L / t, 0.1), (0, 0.1)])
            if k < 2:
                stick(m, (x * 1.005, -0.05, side * (d / 2 + 0.02)), (x * 1.005, h + 0.22, side * -0.12), 0.04, tint=(0.6, 0.55, 0.48), sides=5)
    # the ridge: a roll of thatch held down by pairs of sticks
    r = 0.24
    pts = [(math.sin(a) * r * 1.25, h + thick * 0.75 + math.cos(a) * r * 0.62) for a in np.linspace(-1.9, 1.9, 3 if k == 2 else 6)]
    xx = np.linspace(-w / 2 - 0.05, w / 2 + 0.05, cols + 1)
    v = [(x, y + sag(np.clip(x, -w / 2, w / 2), 1) * (k < 2) + 0.02 * math.sin(i * 2.1), z) for i, x in enumerate(xx) for z, y in pts]
    q = len(pts)
    m.add(mat, v, [(i * q + j, i * q + j + 1, (i + 1) * q + j + 1, (i + 1) * q + j) for i in range(cols) for j in range(q - 1)], tint=tint * 0.8, uv=[(p[2] / t * 1.4, p[0] / t) for p in v], smooth=True)
    if k == 0:
        for x in np.arange(-w / 2 + 0.5, w / 2 - 0.3, 1.25):
            y = h + thick + 0.2 + sag(x, 1)
            for s in (1, -1):
                cane(m, (x, y + 0.22, -0.26 * s), (x + 0.03 * s, y - 0.52, 0.78 * s), 0.022, plain=True)
        cane(m, (-w / 2, h - 0.12, 0), (w / 2, h - 0.12, 0), 0.05, plain=True)
        for x in np.linspace(-w / 2 + 0.25, w / 2 - 0.25, max(3, round(w / 1.3))):
            for s in (1, -1):
                cane(m, (x, 0.0, s * (d / 2 - 0.05)), (x, h - 0.06, 0), 0.028, plain=True)
    if end:
        a = w / 2 - (over if wall is None else wall)
        for s in (1, -1):
            hh = h - 0.03
            v = [(s * a, 0, -d / 2 * 0.97), (s * a, 0, d / 2 * 0.97), (s * a, hh, 0)]
            te = TILES[end]
            c = np.asarray(end_tint, float)
            m.add(end, v, [(0, 1, 2)[::-s]], tint=np.array([c * 0.75, c * 0.75, c * 0.5]), uv=[(p[2] / te, p[1] / te) for p in v])
    m.pop()


def tin_roof(m, w, d, h, at, yaw, seed, tint=(0.9, 0.9, 0.9), end=SAWALI, end_tint=(0.85, 0.8, 0.72), wall=0.5):
    """Corrugated sheets, nailed on by hand: each lies a little differently, a few are rusted through and weighted with tyres and stones."""
    k = coarse(m)
    m.push(*at, yaw)
    L = math.hypot(d / 2, h)
    cols, rows = max(1, round(w / 0.85)) if k < 2 else 1, max(1, round(L / 1.9)) if k < 2 else 1
    for side in (1, -1):
        V, U, C, F = [], [], [], []
        for i in range(cols):
            for j in range(rows):
                r = [rnd(i, j, seed + side, q) for q in range(5)]
                x0, x1 = -w / 2 + w * i / cols - 0.03, -w / 2 + w * (i + 1) / cols + 0.03
                e0, e1 = L * j / rows - 0.06 - 0.1 * r[0] * (j == 0), L * (j + 1) / rows + 0.04
                c = np.asarray(tint, float) * (0.65 + 0.5 * r[1])
                if r[2] > 0.72:
                    c = c * (0.95, 0.62, 0.42)
                b = len(V)
                for x, e in ((x0, e0), (x1, e0), (x1, e1), (x0, e1)):
                    lift = 0.05 + 0.02 * ((i + j) % 2) + 0.02 * r[3] - 0.02 * (e == e1)
                    z = d / 2 * (1 - min(e, L) / L)
                    V.append((x, h * min(e, L) / L + lift + 0.015 * math.sin(x * 3), side * z))
                    U.append((x / 2 + int(r[4] * 9) * 0.076, e / 2 + r[3]))
                    C.append(c)
                F.append((b, b + 1, b + 2, b + 3)[::side])
        m.add(YERO, V, F, tint=np.array(C), uv=U)
        lo = [(-w / 2, 0.02, side * (d / 2 + 0.05)), (w / 2, 0.02, side * (d / 2 + 0.05)), (w / 2, h + 0.02, 0), (-w / 2, h + 0.02, 0)]
        m.add(YERO, lo, [(0, 1, 2, 3)[::-side]], tint=(0.3, 0.27, 0.24), uv=[(p[0] / 2, p[1]) for p in lo])
        if k == 0:
            for q in range(3):
                e = L * (q + 0.5) / 3
                stick(m, (-w / 2, h * e / L - 0.02, side * d / 2 * (1 - e / L)), (w / 2, h * e / L - 0.02, side * d / 2 * (1 - e / L)), 0.04, sides=4, tint=(0.6, 0.55, 0.5), caps=(False, False))
            if rnd(seed, side) > 0.4:
                e, x = L * 0.45, w * (rnd(seed, side, 2) - 0.5) * 0.6
                tyre(m, (x, h * e / L + 0.13, side * d / 2 * (1 - e / L)), side * math.atan2(h, d / 2))
    if k < 2:
        for i in range(max(1, round(w / 1.8))):
            n = max(1, round(w / 1.8))
            x = -w / 2 + w * (i + 0.5) / n
            for s in (1, -1):
                v = [(x - w / n / 2 - 0.03, h + 0.1, 0), (x + w / n / 2 + 0.03, h + 0.1, 0), (x + w / n / 2 + 0.03, h - 0.06, s * 0.26), (x - w / n / 2 - 0.03, h - 0.06, s * 0.26)]
                m.add(METAL, v, [(3, 2, 1, 0)[::s]], tint=STEEL * (0.7 + 0.5 * rnd(i, seed)))
    if end:
        for s in (1, -1):
            a = w / 2 - wall
            v = [(s * a, 0, -d / 2 * 0.97), (s * a, 0, d / 2 * 0.97), (s * a, h - 0.02, 0)]
            c = np.asarray(end_tint, float)
            m.add(end, v, [(0, 1, 2)[::-s]], tint=np.array([c * 0.75, c * 0.75, c * 0.5]), uv=[(p[2] / TILES[end], p[1] / TILES[end]) for p in v])
    m.pop()


def tyre(m, at, tilt=0.0, r=0.3):
    R = np.array([[1, 0, 0], [0, math.cos(tilt), -math.sin(tilt)], [0, math.sin(tilt), math.cos(tilt)]])
    prof = [(r * 0.62, -0.07), (r * 0.9, -0.085), (r, -0.04), (r, 0.04), (r * 0.9, 0.085), (r * 0.62, 0.07), (r * 0.58, 0.0), (r * 0.62, -0.07)]
    m.lathe(RUBBER, prof, 14, at, R, (0.035, 0.034, 0.033), caps=(False, False))


def pyramid(m, r, h, at, yaw, seed, mat=COGON, tint=(1, 1, 1), eave=0.34):
    """The high four-sided thatch of the uplands: thick, slightly bulging, its corners rounded, the straw bundled over the top."""
    k = coarse(m)
    m.push(*at, yaw)
    tint = np.asarray(tint, float)
    t = TILES[mat]
    sides, rows = ((28, 7), (16, 4), (10, 2))[k]
    a = np.arange(sides + 1) / sides * 2 * math.pi
    ring = lambda s: 1 / (np.abs(np.cos(a)) ** s + np.abs(np.sin(a)) ** s) ** (1 / s)
    side = r * 0.735                                                            # half the width; the plan gives the corner
    prof = lambda s: (side * (1 - s) ** 0.92 * (1 + 0.10 * math.sin(math.pi * s)) + 0.03, h * s)
    V, U, C, F = [], [], [], []

    def row(s, up, dark):
        q, y = prof(min(s, 1))
        sq = 7 - 4.6 * min(1, s) ** 0.6
        R = ring(sq) * (q + up)
        rag = np.array([rnd(i % sides, round(s * 40), seed) - 0.5 for i in range(sides + 1)]) * (0.12 if k == 0 else 0)
        for i in range(sides + 1):
            V.append((math.sin(a[i]) * R[i], y + rag[i] * (s < 0.97) - (0.0 if s else 0.04), math.cos(a[i]) * R[i]))
            U.append((i / sides * round(8 * side / t) * max(0.25, 1 - s * 0.75), s * math.hypot(side, h) / t))
            C.append(tint * dark * (0.75 + 0.35 * noise(i * 0.4 + seed * 7, s * 5, seed)))
    for j in range(rows):
        b = len(V)
        row(j / rows, 0.06 if j and k == 0 else 0.03, 0.85 if j else 0.9)
        row((j + 1) / rows + 0.012, 0.0, 1.0)
        q = sides + 1
        F += [(b + i, b + i + 1, b + q + i + 1, b + q + i) for i in range(sides)]
        if j and k == 0:
            c = len(V)
            row(j / rows, 0.06, 0.32)
            row(j / rows, -0.03, 0.2)
            F += [(c + q + i, c + q + i + 1, c + i + 1, c + i) for i in range(sides)]
    m.add(mat, V, F, tint=np.array(C), uv=U, smooth=k == 0)
    q = sides + 1                                                               # cut ends and the dark inside
    R = ring(7) * side
    v = V[:q] + [(math.sin(a[i]) * (R[i] - 0.05), -eave, math.cos(a[i]) * (R[i] - 0.05)) for i in range(q)] + [(math.sin(a[i]) * (R[i] - 0.5), -eave * 0.5, math.cos(a[i]) * (R[i] - 0.5)) for i in range(q)]
    m.add(mat, v, [(q + i, q + i + 1, i + 1, i) for i in range(sides)] + [(2 * q + i, 2 * q + i + 1, q + i + 1, q + i) for i in range(sides)], tint=np.array([tint * 0.7] * q + [tint * 0.4] * q + [tint * 0.12] * q), uv=[(i % q / sides * 6, 0.12 * (1 - i // q)) for i in range(3 * q)])
    m.add(mat, v, [tuple(range(2 * q, 3 * q - 1))[::-1]], tint=tint * 0.1)
    m.lathe(mat, [(0.24, h - 0.42), (0.17, h - 0.1), (0.21, h + 0.02), (0.13, h + 0.18), (0.02, h + 0.3)], (9, 6, 5)[k], tint=tint * 0.75, caps=(False, False))
    if k == 0:
        m.lathe(PAINT, [(0.18, h - 0.13), (0.185, h - 0.09)], 9, tint=BAMBOO * 0.6, caps=(False, False))
    m.pop()


# ------------------------------------------------------------------ walls
def sheet(m, F, y0, y1, mat, tint, holes, seed, z=0.0, damp=0.45, boards_up=False):
    """A wall in the frame of face F with its openings left out. boards_up: planks stand upright."""
    k = coarse(m)
    if k == 2:
        holes = []

    def cuts(a, b, marks, step):
        marks = sorted({round(q, 4) for q in [a, b, *marks] if a - 1e-6 <= q <= b + 1e-6})
        out = [marks[0]]
        for p, q in zip(marks, marks[1:]):
            out += list(np.linspace(p, q, max(1, math.ceil((q - p) / step - 0.2)) + 1)[1:])
        return np.array(out)
    xs = cuts(-F.w / 2, F.w / 2, [q for h in holes for q in h[:2]], (1.3, 9, 99)[k])
    ys = cuts(y0, y1, [q for h in holes for q in h[2:4]], (1.0, 9, 99)[k])
    X, Y = np.meshgrid(xs, ys)
    low = np.clip(1 - (Y - y0) / 0.8, 0, 1) ** 1.5 * damp + np.clip(1 - (y1 - Y) / 0.5, 0, 1) * 0.4
    c = np.asarray(tint, float)[None, None] * ((0.86 + 0.18 * noise(X * 0.9 + seed * 5, Y * 0.9, seed * 3)) * (1 - low))[..., None]
    n, f = len(xs), []
    for j in range(len(ys) - 1):
        for i in range(n - 1):
            a, b = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if any(h[0] < a < h[1] and h[2] < b < h[3] for h in holes) or sd._inside(F.boxes, F.world(a, b, 0.05), F.b):
                continue
            f.append((j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i))
    if not f:
        return
    t = TILES.get(mat, 1.0)
    u, v = X / t + seed * 3, Y / t + seed * 7
    if mat == PLANK and boards_up:
        u, v = v, u
    m.add(mat, np.stack([X, Y, np.full_like(X, z)], -1).reshape(-1, 3), f, tint=c.reshape(-1, 3), uv=np.stack([u, v], -1).reshape(-1, 2))


def prop_window(m, h, seed, mat=SAWALI, z=0.0, swing=1.0):
    """An opening whose shutter is hinged at the top and held out by a stick."""
    a, b, p, q = h[:4]
    w, t = b - a, q - p
    k = coarse(m)
    if k == 2:
        sd.quad(m, PAINT, a, b, p, q, z + 0.03, BLACK)
        return
    sd.quad(m, PAINT, a, b, p, q, z - 0.55, BLACK * 0.8)
    m.add(PAINT, [(a, p, z), (b, p, z), (b, q, z), (a, q, z), (a, p, z - 0.55), (b, p, z - 0.55), (b, q, z - 0.55), (a, q, z - 0.55)], [(0, 1, 5, 4), (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5)], tint=np.array([(0.10, 0.075, 0.05)] * 4 + [BLACK] * 4))
    for x, y, ww, hh in ((a, (p + q) / 2, 0.07, t + 0.14), (b, (p + q) / 2, 0.07, t + 0.14), ((a + b) / 2, p, w + 0.2, 0.07), ((a + b) / 2, q, w + 0.14, 0.07)):
        board(m, ww, hh, 0.09, (x, y, z + 0.02), tint=(0.72, 0.66, 0.6), skip=('-z',))
    if k == 0 and rnd(seed, 3) > 0.45:                                        # bars
        for x in np.linspace(a, b, max(3, round(w / 0.16)) + 1)[1:-1]:
            cane(m, (x, p, z - 0.03), (x, q, z - 0.03), 0.013, sides=4, plain=True)
    ang = (0.75 + 0.5 * rnd(seed, 5)) * swing
    R = np.array([[1, 0, 0], [0, math.cos(ang), math.sin(ang)], [0, -math.sin(ang), math.cos(ang)]])
    at = np.array(((a + b) / 2, q + 0.02, z + 0.06))
    tt = TILES[mat]
    c = np.asarray((0.9, 0.86, 0.78)) * (0.75 + 0.35 * rnd(seed, 6))
    for s in (1, -1):
        v = [(-w / 2, -t, 0.015 * s), (w / 2, -t, 0.015 * s), (w / 2, 0, 0.015 * s), (-w / 2, 0, 0.015 * s)]
        m.add(mat, v, [(0, 1, 2, 3)[::s]], at, R, c * (1 if s > 0 else 0.6), uv=[(x / tt, y / tt + 0.1) for x, y, _ in v])
    if k == 0:
        for x, y, ww, hh in ((0, -0.02, w, 0.045), (0, -t + 0.02, w, 0.045), (-w / 2 + 0.02, -t / 2, 0.045, t), (w / 2 - 0.02, -t / 2, 0.045, t)):
            board(m, ww, hh, 0.05, at + R @ np.array((x, y, 0)), R, (0.75, 0.68, 0.6))
        tip = at + R @ np.array((w * 0.22, -t * 0.92, -0.02))
        cane(m, (a + w * 0.72, p + 0.03, z + 0.04), tip, 0.014, sides=4, plain=True)


def doorway(m, h, seed, z=0.0, mat=PLANK):
    """A door of planks, or a curtain in an open doorway."""
    a, b, p, q = h[:4]
    k = coarse(m)
    if k == 2:
        sd.quad(m, PAINT, a, b, p, q, z + 0.03, BLACK * 2)
        return
    sd.quad(m, PAINT, a, b, p, q, z - 0.4, BLACK)
    m.add(PAINT, [(a, p, z), (b, p, z), (b, q, z), (a, q, z), (a, p, z - 0.4), (b, p, z - 0.4), (b, q, z - 0.4), (a, q, z - 0.4)], [(0, 1, 5, 4), (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5)], tint=np.array([(0.10, 0.075, 0.05)] * 4 + [BLACK] * 4))
    for x, y, ww, hh in ((a, (p + q) / 2, 0.08, q - p + 0.06), (b, (p + q) / 2, 0.08, q - p + 0.06), ((a + b) / 2, q, b - a + 0.16, 0.08)):
        board(m, ww, hh, 0.1, (x, y, z + 0.02), tint=(0.68, 0.62, 0.55), skip=('-z',))
    r = rnd(seed, 1)
    if r < 0.5:
        hue = lin(pick(['#7d8f8a', '#5f8c92', '#8a5a44', '#9c8d5a', '#a39a8c', '#4f6f86'], seed, 2)) / 0.32
        n = max(4, round((b - a) / 0.2))
        for i in range(n):
            x = a + (b - a) * (i + 0.5) / n
            board(m, (b - a) / n - 0.012, q - p - 0.06, 0.03, (x, (p + q) / 2, z - 0.06), tint=hue * (0.8 + 0.3 * rnd(i, seed)), skip=('-z', '-y', '+y'))
        if k == 0:
            for y in (p + 0.35, q - 0.35):
                board(m, b - a - 0.06, 0.12, 0.03, ((a + b) / 2, y, z - 0.03), tint=hue * 0.8, skip=('-z',))
    elif r < 0.85:
        hue = lin(pick(['#a63a32', '#2f6a8a', '#c08a2c', '#4c7a4a', '#8a4a78', '#b8b09c'], seed, 4))
        nx = 10 if k == 0 else 3
        v = [(a + (b - a) * (0.04 + (0.62 + 0.3 * r) * i / nx), y, z - 0.1 + 0.05 * math.sin(i * 1.9 + seed)) for y in (p + 0.25, q - 0.06) for i in range(nx + 1)]
        f = [(i, i + 1, nx + 2 + i, nx + 1 + i) for i in range(nx)]
        m.add(CLOTH, v, f, tint=np.array([hue * (0.7 + 0.3 * math.cos(i * 1.9)) for _ in range(2) for i in range(nx + 1)]), smooth=True)


def hut(m, b, floor, wall_mat, roof_at, seed, limit, boxes, tint=(1, 1, 1), post=0.09, sides=None, posts=PLANK, skirt=None):
    """Walls of a small house: posts at the corners, rails, propped windows, a door on the side with most room in front."""
    k = coarse(m)
    y0, y1 = floor, roof_at
    faces = [Face({**b, 'y': (y0 + y1) / 2, 'h': y1 - y0}, q, (999, 999), boxes) for q in range(4)]
    front = max(range(4), key=lambda q: min(_room(faces[q], limit, boxes), 6) + 0.1 * rnd(seed, q))
    if sides is not None:
        front = sides
    for q, F in enumerate(faces):
        if not any(F.open(x, (y0 + y1) / 2) for x in np.linspace(-F.w / 2 + 0.2, F.w / 2 - 0.2, 5)):
            continue
        n = max(1, round((F.w - 0.6) / 1.9))
        holes, slot = [], (F.w - 0.4) / n
        door = min(n - 1, int(rnd(seed, 8) * n)) if q == front else -1
        for i in range(n):
            x = -F.w / 2 + 0.2 + slot * (i + 0.5)
            if not F.clear(x - 0.5, x + 0.5, y0 + 0.4, y1 - 0.4):
                continue
            if i == door:
                holes.append((round(x - 0.43, 3), round(x + 0.43, 3), y0 + 0.02, round(min(y0 + 2.02, y1 - 0.2), 3), 'door'))
            elif rnd(seed, q, i) < 0.72:
                w = 0.42 + 0.2 * rnd(seed, q, i, 2)
                holes.append((round(x - w, 3), round(x + w, 3), round(y0 + 0.95, 3), round(min(y0 + 1.85, y1 - 0.25), 3), 'window'))
        m.push(*F.at, F.yaw)
        sheet(m, F, y0, y1, wall_mat, tint, holes, round(rnd(seed, q, 5), 3), boards_up=wall_mat == PLANK and rnd(seed, 11) > 0.5)
        for i, h in enumerate(holes):
            (doorway if h[4] == 'door' else prop_window)(m, h, round(seed + q * 0.13 + i * 0.31, 3))
        if k < 2:
            rails = [y0 + 0.05, y1 - 0.08] + ([y0 + 0.88] if wall_mat in (SAWALI, NIPA) and k == 0 else [])
            for y in rails:
                spans = [(-F.w / 2, F.w / 2)]
                for h in holes:
                    if h[2] - 0.05 < y < h[3] + 0.05:
                        spans = [s for a, e in spans for s in ((a, min(e, h[0])), (max(a, h[1]), e)) if s[1] - s[0] > 0.1]
                for a, e in spans:
                    if wall_mat in (SAWALI, NIPA):
                        cane(m, (a, y, 0.03), (e, y, 0.03), 0.032, plain=True)
                    else:
                        board(m, e - a, 0.09, 0.05, ((a + e) / 2, y, 0.025), tint=(0.7, 0.64, 0.56), skip=('-z',))
        m.pop()
    for sx in (-1, 1):
        for sz in (-1, 1):
            p = (b['x'] + sx * b['w'] / 2, b['z'] + sz * b['d'] / 2)
            if not sd._inside(boxes, (p[0] + sx * 0.12, (y0 + y1) / 2, p[1] + sz * 0.12), b):
                stick(m, (p[0], y0 - 0.1, p[1]), (p[0], y1 + 0.02, p[1]), post, tint=(0.66, 0.6, 0.53), sides=6, seed=seed)
    return front, faces[front]


def _room(F, limit, boxes):
    """Metres of free space in front of a wall."""
    for d in np.arange(0.4, 8, 0.6):
        p = F.world(0, F.b['y'], d)
        if abs(p[0]) > limit[0] or abs(p[2]) > limit[1]:
            return d + 1
        if sd._inside(boxes, (p[0], F.b['y'], p[2]), F.b):
            return d
    return 8


# ------------------------------------------------------------------ decks on posts, fences, rails
def platform(m, i, homes, seed):
    """A deck. Under a house only its rim is laid, as nobody sees the rest."""
    x0, x1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
    top = i['y'] + i['h'] / 2
    k = coarse(m)
    tint = np.array((0.88, 0.86, 0.83)) * (0.88 + 0.2 * rnd(seed, 4))
    b = next((b for b in homes if abs(b['x'] - i['x']) < 0.05 and abs(b['z'] - i['z']) < 0.05 and b['w'] < i['w']), None)
    if b and k < 2:
        a0, a1, c0, c1 = b['x'] - b['w'] / 2 + 0.04, b['x'] + b['w'] / 2 - 0.04, b['z'] - b['d'] / 2 + 0.04, b['z'] + b['d'] / 2 - 0.04
        deck(m, x0, x1, z0, c0, top, seed, 'x', tint=tint)
        deck(m, x0, x1, c1, z1, top, seed + 0.1, 'x', tint=tint)
        deck(m, x0, a0, c0, c1, top, seed + 0.2, 'x', tint=tint)
        deck(m, a1, x1, c0, c1, top, seed + 0.3, 'x', tint=tint)
    else:
        deck(m, x0, x1, z0, z1, top, seed, tint=tint)
    if k < 2:                                                              # beams below the rim, joists across
        dark = np.array((0.5, 0.46, 0.42))
        for a, c, d, e in ((x0 + 0.1, z0 + 0.12, x1 - 0.1, z0 + 0.12), (x0 + 0.1, z1 - 0.12, x1 - 0.1, z1 - 0.12), (x0 + 0.12, z0 + 0.1, x0 + 0.12, z1 - 0.1), (x1 - 0.12, z0 + 0.1, x1 - 0.12, z1 - 0.1)):
            L = math.hypot(d - a, e - c)
            board(m, L if a != d else 0.11, 0.2, L if a == d else 0.11, ((a + d) / 2, top - 0.17, (c + e) / 2), tint=dark, skip=('+y',))
        if not b and k == 0:
            wide = i['w'] > i['d']
            L = i['w'] if wide else i['d']
            for q in range(1, max(2, round(L / 3.0))):
                t = q / max(2, round(L / 3.0)) * L
                at = (x0 + t, top - 0.17, i['z']) if wide else (i['x'], top - 0.17, z0 + t)
                board(m, 0.1 if wide else i['w'] - 0.3, 0.18, i['d'] - 0.3 if wide else 0.1, at, tint=dark * 0.8, skip=('+y',))


def screen(m, i):
    """A tall fence of woven bamboo between posts."""
    long = max(i['w'], i['d'])
    y0, y1 = i['y'] - i['h'] / 2, i['y'] + i['h'] / 2
    n = max(1, round(long / 1.5))
    m.push(i['x'], 0, i['z'], 0.0 if i['w'] >= i['d'] else math.pi / 2)
    thick = min(i['w'], i['d'])
    for s in (1, -1):
        for q in range(n):
            a, b = -long / 2 + long * q / n, -long / 2 + long * (q + 1) / n
            z = s * (thick / 2 - 0.06)
            top = y1 - 0.12 * rnd(q, s, i['x'])
            c = np.array((0.9, 0.85, 0.76)) * (0.75 + 0.3 * rnd(q, s, 4))
            v = [(a, y0, z), (b, y0, z), (b, top, z), (a, top, z)]
            mat = SAWALI if rnd(q, i['x']) < 0.75 or NIPA not in si.TILE else NIPA
            t = si.TILE[mat]
            m.add(mat, v, [(0, 1, 2, 3)[::s]], tint=np.array([c * 0.6, c * 0.6, c, c]), uv=[(p[0] / t + s, p[1] / t) for p in v])
        for y in (y0 + 0.3, (y0 + y1) / 2, y1 - 0.25):
            cane(m, (-long / 2, y, s * (thick / 2 - 0.02)), (long / 2, y, s * (thick / 2 - 0.02)), 0.032, plain=True)
        for q in range(n + 1):
            x = min(long / 2 - 0.07, max(-long / 2 + 0.07, -long / 2 + long * q / n))
            stick(m, (x, y0 - 0.1, s * (thick / 2 - 0.05)), (x, y1 + 0.12 * rnd(q, s), s * (thick / 2 - 0.05)), 0.065, tint=(0.66, 0.6, 0.53), sides=6)
    board(m, long, 0.05, thick - 0.05, (0, y1 - 0.1, 0), tint=(0.55, 0.5, 0.44))
    m.pop()


def rail(m, x0, z0, x1, z1, y, h=1.0, posts=2.0):
    """A handrail of bamboo."""
    L = math.hypot(x1 - x0, z1 - z0)
    n = max(1, round(L / posts))
    at = lambda t, up: (x0 + (x1 - x0) * t, y + up, z0 + (z1 - z0) * t)
    for q in range(n + 1):
        stick(m, at(q / n, -0.15), at(q / n, h + 0.06), 0.05, tint=(0.66, 0.6, 0.53), sides=5)
    for up in (h, h * 0.52):
        cane(m, at(0, up), at(1, up), 0.036, plain=True)
    if coarse(m) == 0:
        for q in range(n):
            cane(m, at(q / n + 0.02 / L, 0.08), at((q + 1) / n - 0.02 / L, h * 0.5), 0.02, sides=4, plain=True)


def mast(m, i, plan, low=-2.6):
    """A tall pole with a cross yard and stays: something to swing from."""
    x, z, top = i['x'], i['z'], i['y'] + i['h'] / 2
    stick(m, (x, max(i['y'] - i['h'] / 2, low), z), (x, top, z), i['w'], max(i['top'], 0.09), (0.7, 0.64, 0.57), 8, seed=x)
    a = rnd(x, z, len(plan)) * 3
    dx, dz = math.sin(a), math.cos(a)
    y = top - 0.75
    cane(m, (x - dx * 1.5, y - 0.05, z - dz * 1.5), (x + dx * 1.5, y + 0.05, z + dz * 1.5), 0.05, plain=True)
    if coarse(m) == 2:
        return
    for s in (1, -1):
        sd.rope(m, (x + s * dx * 1.45, y, z + s * dz * 1.45), (x, top - 0.08, z), 0.02, 3, 0.012, (0.16, 0.13, 0.09))
        sd.rope(m, (x, top - 0.3, z), (x + s * dz * 1.9, 0.05, z - s * dx * 1.9), 0.15, 5, 0.014, (0.16, 0.13, 0.09))
    for q in range(5):                                                     # rungs
        board(m, 0.42, 0.045, 0.05, (x, 1.0 + q * 0.75, z + 0.0), turn_y(a), (0.6, 0.55, 0.48))


def lamp(m, l):
    """A pressure lamp on a hook."""
    x, y, z = l['x'], l['y'], l['z']
    m.lathe(PAINT, [(0.075, -0.16), (0.085, -0.13), (0.08, -0.05), (0.05, -0.04)], 10, (x, y, z), tint=lin('#8c2f24'))
    m.lathe(GLOW, [(0.055, -0.04), (0.065, 0.03), (0.05, 0.1)], 10, (x, y, z), tint=sd.shine('#ffdf9e', 2.6))
    m.lathe(METAL, [(0.12, 0.10), (0.05, 0.15), (0.02, 0.2)], 10, (x, y, z), tint=STEEL)
    m.tube(METAL, [(x - 0.07, y - 0.1, z), (x - 0.085, y + 0.12, z), (x, y + 0.3, z), (x + 0.085, y + 0.12, z), (x + 0.07, y - 0.1, z)], 0.005, 3, STEEL)


def high_walk(m, i, seed, rope=False):
    """The deck of a walk high above the lane, on posts at x 7.2."""
    x0, x1, z0, z1 = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2
    top = i['y'] + i['h'] / 2
    deck(m, x0, x1, z0, z1, top, seed, 'z', tint=(0.92, 0.88, 0.82))
    for z in (z0 + 0.2, z1 - 0.2):
        stick(m, (x0, top - 0.2, z), (x1, top - 0.2, z), 0.1, sides=6, tint=(0.6, 0.54, 0.48))
    for x in (-7.2, 7.2):
        stick(m, (x, top - 0.36, z0 - 0.2), (x, top - 0.36, z1 + 0.2), 0.1, sides=6, tint=(0.6, 0.54, 0.48))
        for sg in (1, -1):
            for q in (1, -1):
                stick(m, (x, top - 1.9, sg * 1.4), (x + q * 1.4, top - 0.3, sg * 1.35), 0.06, sides=5, tint=(0.6, 0.54, 0.48))
        stick(m, (x, 0.6, -1.4), (x, top - 0.6, 1.4), 0.05, sides=5, tint=(0.6, 0.54, 0.48))


# ------------------------------------------------------------------ boats
def hull(m, long, wide, deep, at=(0, 0, 0), yaw=0.0, outer=HULL, tint=(1, 1, 1), inner=(0.62, 0.55, 0.47), sheer=0.3, sharp=2.2, stern=0.0, stripe=None, seats=4, R=I3, inside=True, rise=None, keel=0.12):
    """A wooden boat lofted from its ribs, bow at +z. stern: how wide the transom is (0: pointed at both ends)."""
    k = coarse(m)
    ns, nr = ((22, 6), (10, 4), (6, 2))[k]
    rise = sheer if rise is None else rise
    m.push(*at, yaw)
    S = np.linspace(-1, 1, ns + 1)
    half = np.array([(1 - abs(s) ** sharp) if s > 0 else (1 - (1 - stern) * abs(s) ** sharp) for s in S]) * wide / 2
    top = deep + np.where(S > 0, sheer * np.abs(S) ** 2.2 * 1.3, rise * np.abs(S) ** 2.4)
    low = np.where(np.abs(S) > 0.55, ((np.abs(S) - 0.55) / 0.45) ** 2.0, 0) * deep * np.where(S > 0, 0.75, 0.55 * (1 - stern))
    th = np.linspace(0, 1, nr + 1)
    sec = lambda q, h, lo, t, shrink=0.0: (max(q - shrink, 0.0) * math.sin(t * math.pi / 2) ** 0.62, lo + shrink * 0.8 + (h - lo - shrink * 0.8) * (1 - math.cos(t * math.pi / 2)) ** 1.05)
    tint = np.asarray(tint, float)

    def skin(shrink, mat, col, flip, y_top=0.0):
        V, U, C = [], [], []
        for i, s in enumerate(S):
            for side in (1, -1):
                for j, t in enumerate(th):
                    x, y = sec(half[i], top[i] - y_top, low[i], t, shrink)
                    V.append((x * side, y, s * long / 2))
                    U.append((s * long / 4 + 0.3, 0.02 + 0.55 * t) if mat != PLANK else (s * long / 4, 0.905 - 0.1 * j + 0.0))
                    c = np.asarray(col(t, y) if callable(col) else col, float)
                    C.append(c * (0.9 + 0.12 * math.sin(i * 1.7 + j)))
        q, Fs = 2 * (nr + 1), []
        for i in range(ns):
            for g, side in ((0, 1), (nr + 1, -1)):
                Fs += [(i * q + g + j, i * q + g + j + 1, (i + 1) * q + g + j + 1, (i + 1) * q + g + j)[::(-side if not flip else side)] for j in range(nr)]
        if stern:
            for g, side in ((0, 1),):
                Fs += [(j, j + 1, nr + 1 + j + 1, nr + 1 + j)[::(1 if not flip else -1)] for j in range(nr)]
        m.add(mat, V, Fs, turn=R, tint=np.array(C), uv=U, smooth=True)
        return V
    band = stripe if stripe is not None else None
    skin(0.0, outer, (lambda t, y: tint * (0.55 if t < 0.3 else 1.0) if band is None or not 0.72 < t < 0.97 else np.asarray(band, float)), False)
    if inside:
        skin(0.045, PLANK, lambda t, y: np.asarray(inner, float) * (0.35 + 0.65 * t), True, 0.01)
    if k < 2:
        for side in (1, -1):                                                    # gunwale
            P = [np.array((side * half[i], top[i] + 0.012, S[i] * long / 2)) for i in range(ns + 1)]
            V, Fs = [], []
            for p in P:
                V += [p + (side * 0.035, -0.045, 0), p + (side * 0.035, 0.022, 0), p + (-side * 0.05, 0.022, 0), p + (-side * 0.05, -0.045, 0)]
            for i in range(ns):
                Fs += [(4 * i + a, 4 * i + a + 1, 4 * i + a + 5, 4 * i + a + 4)[::-side] for a in range(3)]
            m.add(PLANK, V, Fs, turn=R, tint=(0.7, 0.62, 0.54), uv=[(p[2] / 2, 0.93 + 0.05 * (i % 4) / 4) for i, p in enumerate(V)])
    if inside and k == 0:
        for i in range(2, ns - 1, 2):                                           # ribs
            for side in (1, -1):
                pts = [sec(half[i], top[i] - 0.03, low[i], t, 0.05) for t in th]
                v = [(x * side, y, S[i] * long / 2 + dz) for x, y in pts for dz in (-0.025, 0.025)]
                v += [(max(x - 0.035, 0) * side, y + 0.03, S[i] * long / 2 + dz) for x, y in pts for dz in (-0.025, 0.025)]
                n2 = 2 * len(pts)
                Fs = [(n2 + 2 * j, n2 + 2 * j + 1, n2 + 2 * j + 3, n2 + 2 * j + 2)[::side] for j in range(len(pts) - 1)]
                Fs += [(2 * j, 2 * j + 2, n2 + 2 * j + 2, n2 + 2 * j)[::side] for j in range(len(pts) - 1)] + [(2 * j + 1, n2 + 2 * j + 1, n2 + 2 * j + 3, 2 * j + 3)[::side] for j in range(len(pts) - 1)]
                m.add(PLANK, v, Fs, turn=R, tint=(0.55, 0.48, 0.4), uv=[(p[1], 0.95) for p in v])
    if inside and k < 2:
        for i in range(seats):
            s = -0.62 + 1.25 * i / max(1, seats - 1)
            w = np.interp(s, S, half) * 2 - 0.08
            p = R @ np.array((0, np.interp(s, S, top) - 0.13, s * long / 2))
            board(m, w, 0.03, 0.2, p, R, (0.8, 0.72, 0.62))
    if keel and k < 2:
        for a, e in ((0.62, 1.03), (-1.03 if not stern else -0.98, -0.62)):     # stem and stern posts
            n = 4
            P = [np.array((0, np.interp(s, S, low) * 1.0, s * long / 2)) for s in np.linspace(a, e, n + 1)]
            P[n if a > 0 else 0][1] = top[-1 if a > 0 else 0] + 0.10
            m.tube(PAINT, [R @ p for p in P], 0.035, 5, tint=(0.09, 0.07, 0.05))
    m.pop()
    return lambda s: (np.interp(s, S, half), np.interp(s, S, top))


def outriggers(m, long, wide, y, at=(0, 0, 0), yaw=0.0, arms=3, r=0.055, drop=0.42, tint=BAMBOO * 1.1):
    """Two floats of bamboo on bent arms lashed across the hull."""
    m.push(*at, yaw)
    for s in np.linspace(-0.5, 0.5, arms):
        z = s * long * 0.56
        pts = [(x * wide / 2, y - drop * abs(x) ** 2.6 + 0.04, z) for x in np.linspace(-1, 1, 11 if not coarse(m) else 5)]
        m.tube(PAINT, pts, r * 0.62, 5, tint * 0.9)
        if coarse(m) == 0:
            for x in (-1, 1):
                m.tube(PAINT, [(x * wide / 2, y - drop - 0.06, z - 0.05), (x * wide / 2 + 0.05 * x, y - drop + 0.1, z), (x * wide / 2, y - drop - 0.06, z + 0.05)], 0.012, 4, (0.03, 0.10, 0.22))
    for x in (-1, 1):
        n = 9 if not coarse(m) else 4
        P = [(x * wide / 2, y - drop - 0.05 + 0.10 * abs(t) ** 4 * 2, t * long * 0.42) for t in np.linspace(-1, 1, n)]
        m.tube(PAINT, P, r, 6, tint)
    m.pop()


# ------------------------------------------------------------------ green
def palm(m, x, z, h, seed, y=0.0, lean=0.0, fronds=12, nuts=True):
    """A coconut palm: ringed grey stem with a swollen foot, long feathered fronds that arch and hang."""
    k = coarse(m)
    g = np.random.default_rng(int(seed * 9973) % 2 ** 31)
    w, bend = g.uniform(0, 6.28), lean or g.uniform(0.35, 0.95)
    dx, dz = math.sin(w), math.cos(w)
    n, sides = ((9, 8), (5, 5), (2, 4))[k]
    path = lambda t: np.array((x + dx * bend * t ** 1.8, y - 0.1 + (h + 0.1) * t, z + dz * bend * t ** 1.8))
    V, C, U = [], [], []
    for j in range(n + 1):
        t = j / n
        r = 0.135 * (1 - 0.35 * t) + 0.11 * math.exp(-t * h / 0.45)
        for i in range(sides + 1):
            a = i / sides * 2 * math.pi
            V.append(path(t) + r * np.array((math.sin(a), 0, math.cos(a))))
            C.append(np.array((0.62, 0.58, 0.52)) * (0.8 + 0.3 * rnd(j, seed)) * (0.7 if j == 0 else 1))
            U.append((h * t * 0.9, 0.03 + 0.094 * abs(1 - 2 * i / sides)))
    q = sides + 1
    m.add(PLANK, V, [(j * q + i, j * q + i + 1, (j + 1) * q + i + 1, (j + 1) * q + i) for j in range(n) for i in range(sides)], tint=np.array(C), uv=U, smooth=True)
    if k == 0:                                                                  # leaf scars
        for j in range(1, int(h / 0.24), 2):
            p, t = path(j * 0.24 / h), j * 0.24 / h
            r = 0.142 * (1 - 0.35 * t) + 0.11 * math.exp(-t * h / 0.45)
            m.lathe(PAINT, [(r, 0), (r + 0.012, 0.014), (r, 0.028)], 7, p, tint=(0.09, 0.08, 0.065), caps=(False, False))
    crown = path(1)
    if nuts and k < 2:
        for i in range(4):
            a = i * 1.6 + seed
            sd.ball(m, PAINT, 0.11, crown + (0.2 * math.sin(a), -0.16 - 0.08 * (i % 3), 0.2 * math.cos(a)), (0.17, 0.20, 0.045) if i % 3 else (0.24, 0.15, 0.05), sides=6, tall=1.2)
    V, F, C = [], [], []
    fronds = (fronds, fronds - 3, 8)[k]
    for i in range(fronds):
        a = i * 2.39996 + g.uniform(-0.2, 0.2)
        rise = 1.15 - 1.75 * (i / fronds) ** 1.1 + g.uniform(-0.12, 0.12)       # young ones stand, old ones hang
        L = g.uniform(2.9, 3.6) * (0.82 if i < 3 else 1)
        old = i > fronds - 3
        hue = np.array((0.30, 0.22, 0.085)) if old else np.array((0.105, 0.19, 0.035)) * g.uniform(0.75, 1.3)
        s, c = math.sin(a), math.cos(a)
        ns = (7, 5, 3)[k]
        P, D = [crown + (0, 0.05, 0)], rise
        for j in range(ns):
            P.append(P[-1] + np.array((s * math.cos(D), math.sin(D), c * math.cos(D))) * L / ns)
            D -= (0.19 + 0.05 * (j / ns)) * 9 / ns * (1.15 if old else 1)
        P = np.array(P)
        across = np.array((c, 0, -s))
        at = lambda t: np.array([np.interp(t * ns, range(ns + 1), P[:, q]) for q in range(3)])
        if k < 2:                                                               # the rib
            b = len(V)
            for j in range(ns + 1):
                w = 0.035 * (1 - j / ns) + 0.006
                V += [P[j] - across * w, P[j] + across * w]
                C += [hue * 1.5] * 2
            F += [(b + 2 * j, b + 2 * j + 1, b + 2 * j + 3, b + 2 * j + 2) for j in range(ns)]
        nl = (10, 6, 4)[k]
        for j in range(nl):
            t = 0.10 + 0.88 * (j + 0.5) / nl
            p, d = at(t), at(min(1, t + 0.06)) - at(max(0, t - 0.06))
            d /= max(np.linalg.norm(d), 1e-6)
            long = 0.78 * math.sin(math.pi * min(1, 0.2 + t * 0.78)) ** 0.7 + 0.08
            for sgn in (1, -1):
                if k == 0 and rnd(i, j, sgn, seed) < (0.25 if old else 0.04):
                    continue
                tip = p + across * sgn * long * 0.80 + d * long * 0.55 - np.array((0, long * (0.34 + 0.35 * rnd(j, i, seed)), 0))
                w = d * (0.075, 0.10, 0.22)[k]
                mid = (p + tip) / 2 + (0, 0.05, 0)
                b = len(V)
                V += [p - w * 0.6, p + w * 0.6, mid + w, mid - w, tip]
                shade = 0.7 + 0.6 * rnd(i, j, seed + sgn)
                C += [hue * 0.75 * shade] * 2 + [hue * 1.1 * shade] * 2 + [hue * 1.35 * shade]
                F += [(b, b + 1, b + 2, b + 3), (b + 3, b + 2, b + 4)] if k < 2 else [(b, b + 1, b + 4)]
    m.add(CLOTH, V, F, tint=np.array(C), smooth=True)


def cards(m, x0, z0, x1, z1, y, h, seed, tint=(1, 1, 1), wild=False, lean=0.0, wide=1.2):
    """A strip of rice (or of grass and fern) standing between two points."""
    L = math.hypot(x1 - x0, z1 - z0)
    dx, dz = (x1 - x0) / L, (z1 - z0) / L
    u = rnd(seed, x0, z0)
    a, b = (0.004, 0.497) if wild else (0.503, 0.997)
    v = [(x0, y - 0.03, z0), (x1, y - 0.03, z1), (x1 - dz * lean, y + h, z1 + dx * lean), (x0 - dz * lean, y + h, z0 + dx * lean)]
    c = np.asarray(tint, float)
    m.add(RICE, v, [(0, 1, 2, 3)], tint=np.array([c * 0.55, c * 0.55, c, c]), uv=[(u, a), (u + L / wide, a), (u + L / wide, b), (u, b)], normal=(0, 1, 0))


def rice(m, x0, x1, z0, z1, y, seed, h=0.55, tint=(1, 1, 1), thin=1.0):
    """A field planted in rows, seen from the side as rows of tufts and from above as a grid of them."""
    k = coarse(m)
    step = (0.36, 0.8, 2.0)[k] / thin
    grow = (1, 1.15, 1.3)[k]
    w, d = x1 - x0, z1 - z0
    for n, (A, B) in enumerate(((d, w), (w, d))):
        rows = max(1, round(A / (step * (1, 1.5)[n])))
        for i in range(rows):
            t = (i + 0.5) / rows * A
            f = np.asarray(tint, float) * (0.75 + 0.4 * rnd(i, n, seed))
            hh = h * grow * (0.85 + 0.3 * rnd(i, seed, n + 3))
            lean = 0.12 * (rnd(i, seed) - 0.5)
            p = (x0, z0 + t, x1, z0 + t) if n == 0 else (x0 + t, z0, x0 + t, z1)
            cards(m, *p, y, hh, seed + i * 0.37 + n, f, lean=lean)


def fern(m, x, y, z, r, seed, tint=(0.8, 0.95, 0.6)):
    """Three crossing cards of wild grass and fern."""
    if coarse(m) == 2:
        return
    for i in range(3 if not coarse(m) else 2):
        a = seed * 5 + i * 2.1
        cards(m, x - math.cos(a) * r, z + math.sin(a) * r, x + math.cos(a) * r, z - math.sin(a) * r, y, r * 1.1, seed + i, np.asarray(tint) * (0.7 + 0.4 * rnd(seed, i)), wild=True, lean=0.15 * (i - 1))


def net(m, w, h, at, turn=I3, sag=0.2, mesh=0.16, tint=(0.05, 0.16, 0.15), seed=0.0, floats=True):
    """A fishing net hung up to dry: knotted twine, corks along the top."""
    k = coarse(m)
    mesh = mesh * (1, 1.8, 4)[k]
    pos = lambda s, t: np.array(((s - 0.5) * w, -t * h - sag * 4 * s * (1 - s) * (1 - 0.6 * t) - 0.04 * math.sin(s * 19 + seed), 0.10 * math.sin(s * 9 + seed * 5) * (0.3 + t) + 0.03 * math.sin(s * 31 + t * 7)))
    n = max(2, round((w + h) / mesh))
    seg = (5, 2, 1)[k]
    V, F = [], []
    r = (0.0035, 0.007, 0.02)[k]
    for sgn in (1, -1):
        for i in range(-round(h / mesh), round(w / mesh) + 1):
            a0 = i * mesh
            pts = [(a0 + t * h, t) for t in np.linspace(0, 1, seg + 1)] if sgn > 0 else [(w - a0 - t * h, t) for t in np.linspace(0, 1, seg + 1)]
            for (xa, ta), (xb, tb) in zip(pts, pts[1:]):
                if (xa < 0 and xb < 0) or (xa > w and xb > w):
                    continue
                clip = lambda q, t, o, u: (q, t) if 0 <= q <= w else (np.clip(q, 0, w), t + (np.clip(q, 0, w) - q) / (o - q) * (u - t))
                (xa2, ta2), (xb2, tb2) = clip(xa, ta, xb, tb), clip(xb, tb, xa, ta)
                p, q = pos(xa2 / w, ta2), pos(xb2 / w, tb2)
                b = len(V)
                V += [p + (r, 0, 0), p - (r, 0, 0), q - (r, 0, 0), q + (r, 0, 0)]
                F.append((b, b + 1, b + 2, b + 3))
    m.add(CLOTH, V, F, at, turn, np.asarray(tint, float), normal=(0, 0, 1))
    top = [pos(s, 0) for s in np.linspace(0, 1, 9 if not k else 4)]
    m.tube(PAINT, [np.asarray(at) + turn @ p for p in top], 0.012, 4, (0.12, 0.10, 0.06))
    if floats and k == 0:
        for s in np.linspace(0.03, 0.97, max(3, round(w / 0.32))):
            sd.ball(m, PAINT, 0.04, np.asarray(at) + turn @ (pos(s, 0) + (0, 0.02, 0)), pick([(0.55, 0.22, 0.04), (0.5, 0.46, 0.36), (0.05, 0.15, 0.3)], s, seed), sides=6)


def washing(m, a, b, seed, sag=0.18):
    """Clothes on a line."""
    f = sd.rope(m, a, b, sag, 6, 0.008, (0.10, 0.09, 0.07))
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    if coarse(m) == 2:
        return
    yaw = math.atan2(-(b - a)[2], (b - a)[0])
    t = 0.35 / L
    i = 0
    while t < 1 - 0.3 / L:
        w, h = pick([(0.55, 0.62), (0.42, 0.8), (0.8, 0.95), (0.35, 0.4)], seed, i)
        hue = lin(pick(['#c9c2b2', '#35618a', '#a5443a', '#c79a3c', '#4c7f70', '#7a4f7c', '#d8d3c8', '#2c3444'], seed, i, 2))
        p = f(min(1, t + w / 2 / L))
        n = 4 if not coarse(m) else 1
        m.sheet(CLOTH, w, h, n, n, lambda s, q, i=i: np.array((0, 0, 0.09 * q * math.sin(s * 5 + i * 2 + seed * 7) + 0.05 * q)), p, turn_y(yaw), hue * 0.85)
        t += (w + 0.08 + 0.25 * rnd(seed, i, 4)) / L
        i += 1


def sea(m, x0, x1, z0, z1, y, tint, step=4.0):
    """Open water. tint(x, z) gives the colour of the depth."""
    n, k = max(1, round((x1 - x0) / step)), max(1, round((z1 - z0) / step))
    X, Z = np.meshgrid(np.linspace(x0, x1, n + 1), np.linspace(z0, z1, k + 1))
    v = np.stack([X, np.full_like(X, y), Z], -1).reshape(-1, 3)
    c = tint(X, Z).reshape(-1, 3) if callable(tint) else np.asarray(tint, float)
    q = n + 1
    m.add(WATER, v, [(b * q + a, (b + 1) * q + a, (b + 1) * q + a + 1, b * q + a + 1) for b in range(k) for a in range(n)], tint=c, normal=(0, 1, 0))


# ------------------------------------------------------------------ small things several places have
def jar(m, h=0.88, r=0.34, tint=(0.24, 0.105, 0.06), at=(0, 0, 0), open_=True):
    """A stoneware jar: narrow foot, high shoulder, four ears, the glaze run down unevenly."""
    prof = [(0.60, 0.0), (0.66, 0.03), (0.86, 0.30), (0.99, 0.56), (1.0, 0.68), (0.88, 0.81), (0.62, 0.90), (0.56, 0.93), (0.60, 0.97), (0.62, 1.0), (0.50, 1.0), (0.46, 0.92)]
    s = (18 if h > 0.5 else 9) if not coarse(m) else 9
    prof = prof if h > 0.5 else prof[::2] + prof[-1:]
    c = np.asarray(tint, float)
    V, C = [], []
    for j, (q, y) in enumerate(prof):
        for i in range(s):
            a = i / s * 2 * math.pi
            run = 0.52 + 0.16 * math.sin(a * 3 + 1) + 0.08 * math.sin(a * 7)
            V.append((math.sin(a) * q * r, y * h, math.cos(a) * q * r))
            C.append((c if y > run else np.array((0.33, 0.22, 0.14))) * (0.85 + 0.2 * math.sin(a * 2 + j)) * (0.15 if j == len(prof) - 1 else 1))
    m.add('clay', V, [(j * s + i, j * s + (i + 1) % s, (j + 1) * s + (i + 1) % s, (j + 1) * s + i) for j in range(len(prof) - 1) for i in range(s)] + [tuple((len(prof) - 1) * s + i for i in range(s))], at, tint=np.array(C), smooth=True)
    if not coarse(m) and h > 0.5:
        for i in range(4):
            a = i * math.pi / 2 + 0.4
            p = np.array((math.sin(a), 0, math.cos(a)))
            q = np.array((p[2], 0, -p[0]))
            m.tube('clay', [np.asarray(at) + p * r * 0.72 + q * 0.05 + (0, h * 0.87, 0), np.asarray(at) + p * r * 0.88 + (0, h * 0.89, 0), np.asarray(at) + p * r * 0.72 - q * 0.05 + (0, h * 0.87, 0)], 0.014, 5, c * 0.8)


def basket(m, r, h, at=(0, 0, 0), tint=(1, 0.95, 0.85), full=None, sides=18):
    """Woven bamboo with a bound rim. full: colour of what lies in it."""
    s = sides if not coarse(m) else 7
    prof = [(0.74, 0.0), (0.92, 0.35), (1.0, 0.8), (1.0, 1.0)]
    t = TILES[SAWALI]
    V, U, C = [], [], []
    n = max(1, round(2 * math.pi * r / (t / 2))) / 2
    for q, y in prof:
        for i in range(s + 1):
            a = i / s * 2 * math.pi
            V.append((math.sin(a) * q * r, y * h, math.cos(a) * q * r))
            U.append((i / s * n * 1.5, y * h / t * 1.5))
            C.append(np.asarray(tint, float) * (0.6 + 0.35 * y))
    f = [(j * (s + 1) + i, j * (s + 1) + i + 1, (j + 1) * (s + 1) + i + 1, (j + 1) * (s + 1) + i) for j in range(3) for i in range(s)]
    m.add(SAWALI, V, f, at, tint=np.array(C), uv=U, smooth=True)
    m.add(SAWALI, V, [q[::-1] for q in f[s:]], at, tint=np.array(C) * 0.4, uv=U)
    at = np.asarray(at, float)
    m.tube(PAINT, [at + (math.sin(a) * r * 1.01, h, math.cos(a) * r * 1.01) for a in np.linspace(0, 2 * math.pi, s + 1)], 0.02, 5 if r > 0.3 else 3, BAMBOO * 0.8)
    if full is not None:
        sa_seed = at[0] + at[2]
        V, F = [(0, h * 0.95, 0)], []
        for j, q in enumerate((0.5, 0.95)):
            for i in range(s):
                a = i / s * 2 * math.pi
                V.append((math.sin(a) * q * r, h * (0.90 - 0.12 * j) + 0.03 * math.sin(i * 2.6 + j * 3 + sa_seed), math.cos(a) * q * r))
        F = [(0, 1 + i, 1 + (i + 1) % s) for i in range(s)] + [(1 + i, 1 + s + i, 1 + s + (i + 1) % s, 1 + (i + 1) % s) for i in range(s)]
        m.add(PAINT, V, F, at, tint=np.array([np.asarray(full) * (0.7 + 0.5 * rnd(i, 3)) for i in range(len(V))]))


def fish(m, at, turn, long, tint=(0.36, 0.38, 0.40)):
    """A fish split and hung to dry."""
    c = np.asarray(tint, float)
    p = [(0, 0), (0.13, 0.16), (0.17, 0.4), (0.10, 0.72), (0.035, 0.84), (0.11, 1.0)]
    V = [(s * x * long, -y * long, 0.02 * long * (x > 0.05)) for x, y in p for s in (1, -1)]
    f = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(p) - 1)]
    m.add(CLOTH, V, f, at, turn, np.array([c * (1.2 if i % 2 else 0.8) * (0.7 if y > 0.8 else 1) for i, (_, y) in enumerate([q for q in p for _ in (0, 1)])]))


def crate(m, w, h, d, at=(0, 0, 0), turn=I3, tint=(0.95, 0.85, 0.72), slats=4, lid=True):
    """A box of slats with corner posts."""
    k = coarse(m)
    at = np.asarray(at, float)
    if k:
        board(m, w, h, d, at + turn @ np.array((0, h / 2, 0)), turn, np.asarray(tint) * 0.8, skip=('-y',))
        return
    m.box(PAINT, w - 0.05, h - 0.03, d - 0.05, at + turn @ np.array((0, h / 2 - 0.01, 0)), turn, BLACK * 2, skip=('-y',))
    for i in range(slats):
        y = h * (i + 0.5) / slats
        for s in (1, -1):
            board(m, w, h / slats - 0.025, 0.018, at + turn @ np.array((0, y, s * (d / 2 - 0.009))), turn, tint, row=i + (s > 0) * 4)
            board(m, 0.018, h / slats - 0.025, d - 0.036, at + turn @ np.array((s * (w / 2 - 0.009), y, 0)), turn, tint, row=i + 3 + (s > 0) * 3)
    for sx in (1, -1):
        for sz in (1, -1):
            board(m, 0.05, h, 0.05, at + turn @ np.array((sx * (w / 2 + 0.006), h / 2, sz * (d / 2 + 0.006))), turn, np.asarray(tint) * 0.8)
    if lid:
        n = max(3, round(d / 0.16))
        for i in range(n):
            board(m, w + 0.02, 0.02, d / n - 0.02, at + turn @ np.array((0, h + 0.006, d * ((i + 0.5) / n - 0.5))), turn, tint, row=i + 2)


def drum(m, r, h, at, hue, turn=I3, dent=0.0, lid=True):
    """A steel drum: two rolled hoops, a rim, rust that starts at the edges."""
    s = 20 if not coarse(m) else 10
    prof = [(0.96, 0.0), (1.0, 0.012), (0.985, 0.03), (0.97, 0.32), (1.01, 0.335), (0.97, 0.35), (0.97, 0.655), (1.01, 0.67), (0.97, 0.685), (0.985, 0.97), (1.0, 0.985), (0.97, 1.0), (0.94, 0.975)]
    if coarse(m):
        prof = [prof[i] for i in (0, 4, 7, 10, 12)]
    V, C = [], []
    for j, (q, y) in enumerate(prof):
        for i in range(s):
            a = i / s * 2 * math.pi
            k = 1 - dent * math.exp(-((y - 0.5) * 3) ** 2 - ((a - 2) * 1.3) ** 2)
            V.append((math.sin(a) * q * r * k, y * h, math.cos(a) * q * r * k))
            rust = 0.75 * (rnd(i // 2, j, r) > (0.45 if y < 0.1 or y > 0.93 or q > 1 else 0.86))
            C.append(np.asarray(hue) * (1 - rust) + np.array((0.17, 0.07, 0.03)) * rust)
    f = [(j * s + i, j * s + (i + 1) % s, (j + 1) * s + (i + 1) % s, (j + 1) * s + i) for j in range(len(prof) - 1) for i in range(s)]
    if lid:
        f.append(tuple((len(prof) - 1) * s + i for i in range(s)))
    m.add(PAINT, V, f, at, turn, np.array(C), smooth=False)
    if not coarse(m) and lid:
        m.lathe(METAL, [(0.035, 0), (0.035, 0.02), (0.0, 0.02)], 8, np.asarray(at) + turn @ np.array((r * 0.6, h * 0.975, 0)), turn, STEEL, caps=(False, False))


def p_fuel_drums(m):
    """Four drums on two planks: they go up."""
    for z in (-0.35, 0.35):
        board(m, 1.55, 0.06, 0.2, (0, 0.03, z), tint=(0.8, 0.74, 0.66))
    hues = [lin('#9c2f22'), lin('#2d5f7a'), lin('#9c2f22') * 0.8, lin('#a77b22')]
    for i, (x, z) in enumerate(((-0.37, -0.36), (0.38, -0.34), (-0.36, 0.38), (0.39, 0.37))):
        drum(m, 0.33, 0.88, (x, 0.06, z), hues[i], turn_y(i * 1.3), 0.12 if i == 2 else 0.0)
    m.tube(RUBBER, [(-0.37, 0.95, -0.3), (-0.2, 1.0, 0.1), (0.1, 0.97, 0.0), (0.4, 0.96, 0.35)], 0.016, 5, (0.03, 0.03, 0.03))


def p_clay_jar(m):
    jar(m)
    m.lathe(PLANK, [(0.27, 0.86), (0.28, 0.9)], 12, tint=(0.75, 0.68, 0.58), caps=(False, True))


def p_hanging_net(m):
    """3 m wide, hung from its own pole; its foot is at 0."""
    cane(m, (-1.5, 1.96, 0), (1.5, 1.96, 0), 0.03)
    net(m, 2.9, 1.75, (0, 1.94, 0), sag=0.12, seed=0.3)


def p_drying_rack(m, w=2.2, h=1.7, d=0.6):
    """Bamboo trestle with split fish on three rails."""
    for s in (-1, 1):
        x = s * (w / 2 - 0.12)
        cane(m, (x, 0, -d / 2 + 0.03), (x, h, 0.03), 0.028)
        cane(m, (x, 0, d / 2 - 0.03), (x, h, -0.03), 0.028)
        cane(m, (x, h * 0.35, -d / 2 + 0.1), (x, h * 0.35, d / 2 - 0.1), 0.02)
    for n, (y, z) in enumerate(((h - 0.06, 0.0), (h * 0.62, 0.11), (h * 0.62, -0.11))):
        cane(m, (-w / 2, y, z), (w / 2, y, z), 0.022)
        for i in range(11 if not coarse(m) else 5):
            x = -w / 2 + 0.24 + (w - 0.48) * i / (10 if not coarse(m) else 4)
            L = 0.27 + 0.10 * rnd(i, n)
            fish(m, (x, y - 0.01, z + 0.025), turn_y((rnd(n, i) - 0.5) * 1.6), L, np.array((0.42, 0.36, 0.27)) * (0.7 + 0.5 * rnd(i, n, 2)))


def stopper(m, spans, h, kind):
    """What closes an opening, on the north side of a cell at z -15.5."""
    for x0, x1 in spans:
        kind(m, x0, x1, h)


def stage_props(PROPS, Model, name, location, turn):
    m = Model()
    PROPS[name][1](m)
    o = m.objects(name)
    o['triangles'] = m.triangles()
    o.location, o.rotation_euler = location, (0, 0, turn)
    return o
