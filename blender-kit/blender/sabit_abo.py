"""SABIT Abo: a Bicol town under the volcano, half buried in ash. Finished blocks and props, built on the game's own plan.

    import sabit_stage as ss, sabit_abo as sa
    mods = ss.load("stages/abo/blockout/modules.json")
    sa.block(ss.module(mods, "straight-a"))
    sa.prop("buried_car", (4, 0, 0), turn=0.4)

Every wall, roof and opening stays where the game has it, so cover, hook points and collision still fit.
Metres, Z up (built internally in game axes Y up, north -Z, then converted on output). All names on signs are invented.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import sabit_divisoria as sd  # noqa: E402
import sabit_intramuros as si  # noqa: E402
import sabit_kit as sk  # noqa: E402
import sabit_stage as ss  # noqa: E402
import sabit_vehicles as sv  # noqa: E402

LIMIT = 25000

ASH, ROCK, YERO, PLASTER = 'volcanic_ash', 'lava_rock', 'ash_dusted_yero', 'scorched_plaster'
STONE, CONCRETE, TIMBER, SACK = 'adobe_block', 'viaduct_concrete', 'dark_timber', 'jute_sack'
METAL, PAINT, CLOTH, DARK, RUBBER, GLOW, LAVA = 'metal', 'paint', 'cloth', 'dark', 'rubber', 'glow', 'lava'

TILE = {ASH: 3.0, ROCK: 3.0, YERO: 2.0, PLASTER: 2.0, STONE: 2.0, CONCRETE: 2.0, TIMBER: 2.0, SACK: 0.6}
si.TILE.update(TILE)
SMALL = (SACK, TIMBER)
MOST_SETS = 8

I3 = np.eye(3)
COBBLE = ASH                          # what build_kit.py treats as the street
WALL_SETS = (PLASTER, CONCRETE)       # the walls that close an opening
LEAN_FROM = 3
IRON, STEEL_COL = np.array((0.032, 0.033, 0.034)), np.array((0.24, 0.235, 0.23))
lin, _rnd, _turn_y, pick = si.lin, si._rnd, si._turn_y, sd.pick
quad, write, rope, Face = sd.quad, sd.write, sd.rope, sd.Face
ASH_COL = np.array((0.17, 0.16, 0.147))                     # the mean of the ash texture, to paint ash on things without it
SOOT = np.array((0.10, 0.095, 0.09))

# Houses were painted once. Tints on the plaster texture, whose own mean is about (0.18, 0.15, 0.13).
HOUSES = ['#cbbf9f', '#8fae9c', '#c49a86', '#8ea5b8', '#d3c08a', '#a9a59c', '#b7ae9e', '#9c8f86']
WOOD = np.array([0.62, 0.55, 0.48])
SHOPS = ['HILLTOP STORE', 'CRATER VIEW CAFE', 'SUNDAY BAKERY', 'PILI NUT HOUSE', 'TWIN PALMS EATERY', 'NORTH ROAD PHARMACY', 'ABACA & ROPE', 'MORNING RICE', 'SEVEN STARS HARDWARE', 'QUICK SHAVE', 'TOWN PRINTING', 'GOOD NEIGHBOR LOANS']
NOTICES = ['EVACUATED', 'DANGER ZONE', 'KEEP OUT', 'WE LEFT 6 AM', 'NO ENTRY', 'WATER HERE', 'ROOF UNSAFE']


def abo_material(name):
    """Creates or returns an Abo material named literally `name`."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name not in TILE and name != LAVA:
        return sd.divisoria_material(name) if not sv.SURFACES.get(name) else si.material(name)
    if name == LAVA:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
    else:
        m = sk.pbr(name, relief='bump', weather={ASH: 0.0, ROCK: 0.0, YERO: 0.06, PLASTER: 0.1, CONCRETE: 0.2}.get(name, 0.12))
        m.name = name
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    tint = t.nodes.new('ShaderNodeVertexColor')
    tint.layer_name = 'Tint'
    c = b.inputs['Base Color']
    if name == LAVA:                                            # the vertex colour is how hot it is
        t.links.new(tint.outputs[0], b.inputs['Emission Color'])
        c.default_value = (0.01, 0.008, 0.007, 1)
        b.inputs['Emission Strength'].default_value, b.inputs['Roughness'].default_value = 5.0, 0.7
        return m
    x = t.nodes.new('ShaderNodeMix')
    x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
    x.inputs[0].default_value = 1.0
    t.links.new(c.links[0].from_socket, x.inputs[6])
    t.links.new(tint.outputs[0], x.inputs[7])
    t.links.new(x.outputs[2], c)
    return m


class AboModel(sd.DivisoriaModel):
    """The same mesh builder with Abo's materials."""

    @staticmethod
    def material(name):
        return abo_material(name)


# ------------------------------------------------------------------ ash
def lumps(x, z, k=1.0):
    """Soft unevenness from about -1 to 1."""
    x, z = np.asarray(x, float) * k, np.asarray(z, float) * k
    return 0.5 * np.sin(x * 1.9 + 1.3 * np.sin(z * 1.1 + 0.7)) + 0.3 * np.sin(z * 2.7 + 1.7 * np.sin(x * 1.6)) + 0.2 * np.sin(x * 5.1 + z * 4.3)


def coarse(m):
    """0 close by; 1 and 2 in the models for further away, which build_kit.py makes."""
    return getattr(m, 'level', 0)


def field(m, mat, xs, zs, height, tint=(1, 1, 1), inside=None):
    """A surface over a grid. height(x, z) and tint(x, z) take whole arrays."""
    if coarse(m):                                                                        # the ash may not eat what the houses need
        xs, zs = [np.asarray(q)[np.unique(np.linspace(0, len(q) - 1, max(2, round((len(q) - 1) / (2, 5)[coarse(m) - 1]) + 1)).round().astype(int))] for q in (xs, zs)]
        inside = None
    X, Z = np.meshgrid(xs, zs)
    Y = height(X, Z)
    v = np.stack([X, Y, Z], -1).reshape(-1, 3)
    c = tint(X, Z).reshape(-1, 3) if callable(tint) else np.asarray(tint, float)
    n, f = len(xs), []
    for b in range(len(zs) - 1):
        for a in range(n - 1):
            if inside is None or inside((xs[a] + xs[a + 1]) / 2, (zs[b] + zs[b + 1]) / 2):
                f.append((b * n + a, (b + 1) * n + a, (b + 1) * n + a + 1, b * n + a + 1))
    if f:
        m.add(mat, v, f, tint=c, smooth=True)


def mound(m, x, z, r, h, seed, mat=ASH, tint=(1, 1, 1), y=0.0, sides=12, squash=1.0):
    """A drift: steep at the top, running out thin."""
    v, k = [(0, h * (0.95 + 0.1 * _rnd(seed)), 0)], (5, 3, 2)[coarse(m)]
    sides = max(6, sides // (1, 1.5, 2)[coarse(m)] // 1) if coarse(m) else sides
    sides = int(sides)
    for j in range(1, k + 1):
        s = j / k
        for i in range(sides):
            a = i / sides * 2 * math.pi
            q = r * s * (1 + 0.16 * math.sin(3 * a + seed * 9) + 0.08 * math.sin(7 * a + seed * 31))
            up = h * (0.5 + 0.5 * math.cos(math.pi * s ** 0.85)) * (1 + 0.14 * math.sin(5 * a + 4 * s + seed * 17) * (s < 1)) - 0.03 * (j == k)
            v.append((math.sin(a) * q, up, math.cos(a) * q * squash))
    f = [(0, 1 + i, 1 + (i + 1) % sides) for i in range(sides)]
    f += [(1 + (j - 1) * sides + i, 1 + j * sides + i, 1 + j * sides + (i + 1) % sides, 1 + (j - 1) * sides + (i + 1) % sides) for j in range(1, k) for i in range(sides)]
    m.add(mat, v, f, (x, y, z), tint=tint, uv=[((x + p[0]) / TILE.get(mat, 1), -(z + p[2]) / TILE.get(mat, 1)) for p in v], smooth=True)


def skirt(m, F, seed, top=0.5, out=0.8, base=0.14):
    """Ash blown against the foot of a wall, in the frame of that wall."""
    if coarse(m) == 2:
        return
    n = max(3, round(F.w / 0.8))
    xs = np.linspace(-F.w / 2, F.w / 2, n + 1)
    v, f = [], []
    for i, x in enumerate(xs):
        k = 0.45 + 0.55 * (0.5 + 0.5 * lumps(x + F.at[0], F.at[2] + seed * 9, 0.7))
        for q, u in ((0.0, 1.0), (0.3, 0.55), (0.65, 0.17), (1.0, -0.03)):
            v.append((x, base + u * top * k if u > 0 else base - 0.02, 0.005 + q * out * (0.6 + 0.5 * k)))
    for i in range(n):
        if F.open((xs[i] + xs[i + 1]) / 2, 0.5):
            f += [(i * 4 + j, i * 4 + j + 1, i * 4 + j + 5, i * 4 + j + 4) for j in range(3)]
    if f:
        m.add(ASH, v, f, tint=np.array((0.95, 0.95, 0.96)), uv=[((F.at[0] + p[0]) / 3, (p[1] + p[2]) / 3 + seed) for p in v], smooth=True)


def sill(m, x0, x1, y, z0, z1, h=0.05):
    """A strip of ash lying on a ledge."""
    n = max(2, round((x1 - x0) / 0.5))
    xs = np.linspace(x0, x1, n + 1)
    v = [p for i, x in enumerate(xs) for p in ((x, y + h * (0.5 + 0.8 * abs(math.sin(i * 2.3 + x))), z0), (x, y + 0.004, z1))]
    m.add(ASH, v, [(i * 2, i * 2 + 1, i * 2 + 3, i * 2 + 2) for i in range(n)], smooth=True)


# ------------------------------------------------------------------ walls with real openings
def wall(m, F, y0, y1, tint, holes, seed, mat=PLASTER, reveal=0.2, burnt=0.0):
    """A plastered wall as a mesh with its openings left out. Soot runs up from burnt openings, ash clings below."""
    def cuts(a, b, marks, step):
        marks = sorted({round(q, 4) for q in [a, b, *marks] if a - 1e-6 <= q <= b + 1e-6})
        out = [marks[0]]
        for p, q in zip(marks, marks[1:]):
            out += list(np.linspace(p, q, max(1, math.ceil((q - p) / step - 0.2)) + 1)[1:])
        return np.array(out)
    if coarse(m) == 2:                                                                   # from afar the openings lie on the wall
        holes = []
    xs = cuts(-F.w / 2, F.w / 2, [q for h in holes for q in h[:2]], (1.15, 3, 5)[coarse(m)])
    ys = cuts(y0, y1, [q for h in holes for q in h[2:4]], (1.0, 3, 5)[coarse(m)])
    X, Y = np.meshgrid(xs, ys)
    wx = F.at[0] + X * math.cos(F.yaw)
    wz = F.at[2] - X * math.sin(F.yaw)
    c = np.repeat((np.asarray(tint, float) * (1 + 0.1 * _rnd(seed, 2)))[None, None], X.shape[0], 0).repeat(X.shape[1], 1)
    c = c * (0.93 + 0.1 * lumps(wx + wz, Y, 0.8))[..., None]
    ash = np.clip(1 - (Y - 0.14) / 1.5, 0, 1) ** 1.5 * 0.7 + np.clip(1 - (y1 - Y) / 0.7, 0, 1) * 0.35 * (0.5 + 0.5 * lumps(wx, wz + Y, 1.6))
    grey = np.array((0.92, 0.95, 1.0))
    c = c * (1 - ash[..., None]) + grey * ash[..., None]
    soot = np.full(X.shape, burnt * 0.4)
    for h in holes:
        if h[4] == 'burnt':
            w = (h[1] - h[0]) / 2 + 0.3
            dx, dy = (X - (h[0] + h[1]) / 2) / w, Y - h[3]
            soot = np.maximum(soot, np.exp(-dx ** 2 * 1.1) * np.where(dy > -0.05, np.exp(-np.maximum(dy, 0) / 1.5), 0.25))
    c = c * (1 - soot[..., None] * 0.9) + SOOT * soot[..., None] * 0.9
    nx, f = len(xs), []
    for j in range(len(ys) - 1):
        for i in range(nx - 1):
            a, b = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if any(h[0] < a < h[1] and h[2] < b < h[3] for h in holes):
                continue
            p = F.world(a, b, 0.05)
            if sd._inside(F.boxes, p, F.b):
                continue
            f.append((j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i))
    if f:
        su, sv_ = _rnd(seed, 5) * 2, _rnd(seed, 6) * 2
        m.add(mat, np.stack([X, Y, np.zeros_like(X)], -1).reshape(-1, 3), f, tint=c.reshape(-1, 3), uv=np.stack([X / 2 + su, Y / 2 + sv_], -1).reshape(-1, 2))
    for h in holes:
        a, b, p, q = h[:4]
        t = SOOT * 1.2 if h[4] == 'burnt' else np.asarray(tint) * 0.6
        d = -reveal
        m.add(mat, [(a, p, 0), (a, q, 0), (a, q, d), (a, p, d), (b, p, 0), (b, q, 0), (b, q, d), (b, p, d)], [(0, 3, 2, 1), (4, 5, 6, 7), (1, 2, 6, 5), (0, 4, 7, 3)], tint=t)


def louvres(m, a, b, p, q, z, seed, gone=0.2):
    """Glass slats on a steel frame, as most houses here have, grey with ash. Some have fallen out."""
    c = lin(pick(['#7f8683', '#6d5a48', '#8d8a80'], seed, 3))
    quad(m, PAINT, a, b, p, q, z - 0.1, np.array((0.008, 0.008, 0.009)))
    n = max(3, round((q - p) / 0.17))
    cols = max(1, round((b - a) / 0.75))
    for i in range(cols + 1):
        x = a + (b - a) * i / cols
        m.box(PAINT, 0.045, q - p, 0.06, (x, (p + q) / 2, z), tint=c, skip=('-y', '+y', '-z'))
    for s in (p + 0.02, q - 0.02):
        m.box(PAINT, b - a, 0.045, 0.06, ((a + b) / 2, s, z), tint=c, skip=('-x', '+x', '-z'))
    v, f, t = [], [], []
    for i in range(cols):
        x0, x1 = a + (b - a) * i / cols + 0.02, a + (b - a) * (i + 1) / cols - 0.02
        tilt = 0.03 + 0.07 * _rnd(seed, i, 7)
        for j in range(n):
            r = _rnd(seed, i, j)
            if r < gone:
                continue
            y = p + (q - p) * (j + 0.5) / n
            h = (q - p) / n * 0.54
            sag = 0.05 if r > 0.95 else 0.0
            k = len(v)
            v += [(x0, y - h, z + tilt), (x1, y - h - sag, z + tilt), (x1, y + h - sag, z - tilt * 0.6), (x0, y + h, z - tilt * 0.6)]
            f.append((k, k + 1, k + 2, k + 3))
            t += [np.array((0.05, 0.055, 0.056)) * (0.7 + r)] * 2 + [ASH_COL * (0.55 + 0.4 * r)] * 2
    if f:
        m.add(PAINT, v, f, tint=np.array(t))


def boards(m, a, b, p, q, z, seed):
    """Planks nailed over an opening, in a hurry."""
    quad(m, PAINT, a, b, p, q, z - 0.12, np.array((0.007, 0.007, 0.008)))
    n = max(3, round((q - p) / 0.27))
    for j in range(n):
        if _rnd(seed, j, 4) < 0.14:
            continue
        y = p + (q - p) * (j + 0.5) / n
        t = 0.09 * (_rnd(seed, j) - 0.5)
        R = np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1]])
        m.box(TIMBER, b - a + 0.24, 0.19, 0.03, ((a + b) / 2, y, z + 0.17 + 0.02 * (j % 2)), R, tint=WOOD * (1.0 + 0.9 * _rnd(seed, j, 2)), skip=('-z',))


def grille(m, a, b, p, q, z):
    for i in range(1, max(3, round((b - a) / 0.2))):
        x = a + (b - a) * i / max(3, round((b - a) / 0.2))
        m.box(METAL, 0.018, q - p, 0.018, (x, (p + q) / 2, z), tint=IRON * 1.5, skip=('-y', '+y', '-z'))
    for y in np.linspace(p + 0.08, q - 0.08, 4):
        m.box(METAL, b - a, 0.022, 0.022, ((a + b) / 2, y, z + 0.005), tint=IRON * 1.5, skip=('-x', '+x', '-z'))


SHUTTERS = ['#8a9a96', '#5f7f8c', '#9a8a6a', '#8c5a48', '#77808a']
DOORS = ['#6a4a34', '#4c5a50', '#7a3b2e', '#5a6470']


def shutter(m, a, b, p, q, z, hue, seed):
    """A roll-up door: ribbed steel, ash on every rib, sometimes bent or left half open."""
    up = 0.75 if _rnd(seed, 8) > 0.8 else 0.0
    if up:
        quad(m, PAINT, a, b, p, p + up, z - 0.15, np.array((0.006, 0.006, 0.007)))
    n = max(6, round((q - p - up) / 0.14))
    v, f, t = [], [], []
    for j in range(n):
        y, h = p + up + (q - p - up) * j / n, (q - p - up) / n
        dent = 0.07 * math.exp(-((j / n - 0.35) * 5) ** 2) * (_rnd(seed, 9) > 0.6)
        k = len(v)
        for yy, zz, s in ((y, 0.0, 0.6), (y + h * 0.35, 0.035, 0.95), (y + h * 0.75, 0.035, 1.0), (y + h, 0.0, 1.4)):
            low = np.clip(1 - (yy - p) / 1.0, 0, 1) * 0.55
            c = hue * s * (1 - low) + ASH_COL * low
            c = c * 0.7 + ASH_COL * 0.3 if s > 1.2 else c
            v += [(a, yy, z + zz), ((a + b) / 2, yy, z + zz - dent), (b, yy, z + zz)]
            t += [c] * 3
        f += [(k + r * 3 + s, k + r * 3 + s + 1, k + r * 3 + s + 4, k + r * 3 + s + 3) for r in range(3) for s in range(2)]
    m.add(PAINT, v, f, tint=np.array(t))
    m.box(METAL, b - a, 0.09, 0.08, ((a + b) / 2, p + up + 0.05, z + 0.03), tint=STEEL_COL, skip=('-z',))
    for s in (a + 0.03, b - 0.03):
        m.box(METAL, 0.07, q - p, 0.09, (s, (p + q) / 2, z + 0.03), tint=STEEL_COL * 0.8, skip=('-z', '-y', '+y'))


def door(m, a, b, p, q, z, seed):
    """Panelled wood or a steel gate; some hang open over a dark room."""
    r = _rnd(seed, 12)
    quad(m, PAINT, a, b, p, q, z - 0.16, np.array((0.006, 0.006, 0.007)))
    if r < 0.25:                                                                       # off its hinges, leaning inside
        R = np.array([[math.cos(0.16), -math.sin(0.16), 0], [math.sin(0.16), math.cos(0.16), 0], [0, 0, 1]])
        m.box(TIMBER, (b - a) * 0.82, (q - p) * 0.9, 0.04, ((a + b) / 2 + 0.05, (p + q) / 2 - 0.08, z - 0.08), R, WOOD * 1.3, skip=('-z',))
        return
    hue = lin(pick(DOORS, seed, 13))
    m.box(TIMBER if r < 0.65 else PAINT, b - a, q - p, 0.05, ((a + b) / 2, (p + q) / 2, z), tint=WOOD * 1.5 if r < 0.65 else hue, skip=('-z',))
    for i in range(2):
        for j, (u, w) in enumerate(((0.12, 0.42), (0.5, 0.9))):
            x0 = a + (b - a) * (0.1 + 0.44 * i)
            m.box(TIMBER if r < 0.65 else PAINT, (b - a) * 0.36, (q - p) * (w - u), 0.02, (x0 + (b - a) * 0.18, p + (q - p) * (u + w) / 2, z + 0.03), tint=WOOD * 1.1 if r < 0.65 else hue * 0.7, skip=('-z',), bevel=0.008)
    m.lathe(METAL, [(0.03, -0.03), (0.035, 0.0), (0.0, 0.03)], 8, (b - 0.1, p + (q - p) * 0.46, z + 0.06), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float), STEEL_COL * 1.5, caps=(False, False))


def flat_opening(m, h, seed):
    """The same from afar: a panel with its slats painted on, or with one colour."""
    a, b, p, q, kind = h
    r = _rnd(seed, 12)
    hue = {'shutter': lin(pick(SHUTTERS, seed, 4)), 'boards': WOOD * 1.2, 'burnt': np.array((0.005,) * 3)}.get(kind, ASH_COL * 0.28)
    if kind == 'door':
        hue = np.array((0.006,) * 3) if r < 0.25 else WOOD * 1.4 if r < 0.65 else lin(pick(DOORS, seed, 13))
    n = 1 if coarse(m) == 2 or kind in ('door', 'burnt') else round((q - p) / 0.16)
    ys = np.linspace(p, q, n + 1)
    v = [(x, y, 0.02 if coarse(m) == 2 else -0.12) for j in range(n) for y in ys[j:j + 2] for x in (a, b)]
    low = [np.clip(1 - (w[1] - p) / 1.0, 0, 1) * 0.5 * (kind == 'shutter') for w in v]
    c = [(hue * (0.92 if n == 1 else 0.6 if i % 4 < 2 else 1.25)) * (1 - k) + ASH_COL * k for i, k in enumerate(low)]
    m.add(PAINT, v, [(4 * j, 4 * j + 1, 4 * j + 3, 4 * j + 2) for j in range(n)], tint=np.array(c))


def opening(m, h, seed):
    a, b, p, q, kind = h
    z = -0.16
    if coarse(m) and kind != 'boards' or coarse(m) == 2:
        return flat_opening(m, h, seed)
    if kind == 'burnt':
        quad(m, PAINT, a, b, p, q, -0.2, np.array((0.005, 0.005, 0.005)))
        for i in range(3):                                                             # what is left of the frame
            x = a + (b - a) * (i + 0.5) / 3
            t = 0.35 * (_rnd(seed, i, 3) - 0.5)
            R = np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1]])
            if _rnd(seed, i) > 0.3:
                m.box(TIMBER, 0.05, (q - p) * (0.5 + 0.45 * _rnd(seed, i, 2)), 0.05, (x, p + (q - p) * 0.4, -0.12), R, np.array((0.12, 0.11, 0.1)), skip=('-z',))
    elif kind == 'louvre':
        louvres(m, a, b, p, q, z, seed, 0.12 + 0.3 * _rnd(seed, 6))
    elif kind == 'grille':
        louvres(m, a, b, p, q, z, seed, 0.1)
        grille(m, a - 0.03, b + 0.03, p - 0.03, q + 0.03, 0.07)
    elif kind == 'boards':
        boards(m, a, b, p, q, -0.12, seed)
    elif kind == 'shutter':
        shutter(m, a, b, p, q, -0.12, lin(pick(SHUTTERS, seed, 4)), seed)
    elif kind == 'door':
        door(m, a, b, p, q, z, seed)
    if kind in ('burnt', 'louvre', 'grille', 'boards'):                                # a sill with ash on it
        m.box(CONCRETE, b - a + 0.24, 0.09, 0.2, ((a + b) / 2, p - 0.045, 0.06), tint=np.array((0.75, 0.74, 0.72)), skip=('-z',))
        sill(m, a - 0.1, b + 0.1, p, -0.12, 0.155)


def canopy(m, x, w, y, d, seed, hue):
    """A small iron roof over a door or window, on brackets, bent under the ash."""
    v, c, n = [], [], max(3, round(w / 0.45))
    for i in range(n + 1):
        s = -w / 2 + w * i / n
        bend = 0.12 * math.sin(math.pi * i / n) * (_rnd(seed, 2) > 0.4)
        v += [(x + s, y + 0.3, 0.0), (x + s, y + 0.15 - bend * 0.6, d / 2), (x + s, y - bend, d)]
        c += [hue, hue * 0.9, hue * 0.8]
    f = [(i * 3 + j, i * 3 + j + 1, i * 3 + j + 4, i * 3 + j + 3) for i in range(n) for j in range(2)]
    m.add(YERO, v, f, tint=np.array(c), uv=[(p[0] / 2, p[2] / 2) for p in v])
    m.add(YERO, np.array(v) - (0, 0.02, 0), [q[::-1] for q in f], tint=np.array(c) * 0.35, uv=[(p[0] / 2, p[2] / 2) for p in v])
    top = [(p[0] * 1.0, p[1] + (0.09 if k % 3 == 1 else 0.05 if k % 3 == 0 else -0.01), p[2]) for k, p in enumerate(v)]
    m.add(ASH, top, f, smooth=True)
    for s in (-1, 1):
        m.tube(METAL, [(x + s * (w / 2 - 0.1), y - 0.35, 0.02), (x + s * (w / 2 - 0.1), y - 0.02, d - 0.05)], 0.014, 4, IRON * 1.4)


# ------------------------------------------------------------------ roofs
def yero_roof(m, i, seed):
    """Sheets on both slopes, each a little different, some rusted through; ash lies thick towards the eaves and has slid off the ridge."""
    w, h, d = i['w'], i['h'], i['d']
    m.push(i['x'], i['y'] - h / 2, i['z'], i['yaw'])
    over, side = 0.34, 0.26
    L = math.hypot(h, d / 2)
    n = max(3, round((w + 2 * side) / (0.92, 1.4, 2.4)[coarse(m)]))
    x0, step = -w / 2 - side, (w + 2 * side) / n
    end = 1 + over / L
    for s in (-1, 1):
        at = lambda x, t, up=0.0: (x, h * (1 - t) + 0.03 + up, s * d / 2 * t)
        v, f, c, uv = [], [], [], []
        for a in range(n):
            for b, (t0, t1) in enumerate(((0.0, 0.54), (0.5, end)) if coarse(m) < 2 else ((0.0, end),)):
                r = _rnd(seed, a, b, s)
                if r > 0.965 and not coarse(m):
                    continue
                hue = np.array((1.0, 0.98, 0.95)) * (0.75 + 0.4 * r) if r < 0.72 else np.array((1.0, 0.62, 0.42)) * (0.55 + 0.4 * _rnd(a, seed))
                lift = 0.012 * (1 - b) + 0.05 * (r > 0.93)
                k = len(v)
                p, q = x0 + a * step, x0 + (a + 1.03) * step
                v += [at(p, t0, lift), at(q, t0, lift), at(q, t1, lift + 0.03 * (r > 0.9)), at(p, t1, lift)]
                f.append((k, k + 1, k + 2, k + 3)[::-s])
                c += [hue, hue, hue * 0.82, hue * 0.82]
                uv += [(x / 2 + round(r * 5) * 0.25, t * L / 2 + r) for x, t in ((p, t0), (q, t0), (q, t1), (p, t1))]
        m.add(YERO, v, f, tint=np.array(c), uv=uv)
        under = [at(x0, 0, -0.03), at(-x0, 0, -0.03), at(-x0, end, -0.03), at(x0, end, -0.03)]
        m.add(PAINT, under, [(0, 1, 2, 3)[::s]], tint=np.array((0.018, 0.017, 0.016)))
        # ash: the same slope with a thickness that goes below nothing where the sheet is bare
        ts, xs = np.linspace(0.04, end + 0.01, (7, 4, 3)[coarse(m)]), np.linspace(x0 + 0.02, -x0 - 0.02, max((5, 4, 3)[coarse(m)], round(w / (0.75, 1.5, 3)[coarse(m)])))
        v = []
        for t in ts:
            for x in xs:
                k = 0.10 + 0.13 * lumps(x + i['x'] + seed * 40, t * 4 + i['z'], 1.1) - 0.2 * max(0, 0.4 - t) - 0.10 * _rnd(seed, 41)
                v.append(at(x, t, min(k, 0.24) - (0.05 if t > end or t < 0.05 else 0)))
        nx = len(xs)
        m.add(ASH, v, [(j * nx + a, (j + 1) * nx + a, (j + 1) * nx + a + 1, j * nx + a + 1)[::s] for j in range(len(ts) - 1) for a in range(nx - 1)], tint=(1.02, 1.01, 1.0), smooth=True)
        m.box(TIMBER, w + 2 * side, 0.17, 0.035, (0, h * (1 - end) - 0.03, s * d / 2 * end), tint=WOOD * 0.9)
    m.box(YERO, w + 2 * side, 0.05, 0.42, (0, h + 0.035, 0), tint=(0.8, 0.76, 0.72), skip=('-y',))
    for s in (-1, 1):                                                                  # gable ends
        x = s * w / 2
        t = 0.75 + 0.3 * _rnd(seed, 44)
        m.add(YERO, [(x, 0, d / 2), (x, 0, -d / 2), (x, h, 0)], [(0, 1, 2)[::s]], tint=np.array((0.72, 0.68, 0.62)) * t, uv=[(d / 4, 0), (-d / 4, 0), (0, h / 2)])
        for q in range(4):
            m.box(TIMBER, 0.05, 0.05, 0.9, (x + s * 0.03, h * 0.34 + q * 0.11, 0), tint=WOOD * 0.5, skip=('-y',))
        for z in (-1, 1):                                                              # barge boards
            m.add(TIMBER, [(x + s * side, h + 0.02, 0), (x + s * side, h * (1 - end) + 0.02, z * d / 2 * end), (x + s * side, h * (1 - end) - 0.16, z * d / 2 * end), (x + s * side, h - 0.16, 0)],
                  [(0, 1, 2, 3)[::s * z], (0, 1, 2, 3)[::-s * z]], tint=WOOD)
    m.pop()


def flat_roof(m, b, top, i, seed, tall):
    """A concrete roof somebody meant to build on: a low parapet, starter bars, a tank, all in ash."""
    x, z, w, d = b['x'], b['z'], b['w'], b['d']
    t = np.array((0.78, 0.77, 0.75))
    e = 0.16
    for dx, dz, ww, dd in ((0, -d / 2 + e / 2, w, e), (0, d / 2 - e / 2, w, e), (-w / 2 + e / 2, 0, e, d - 2 * e), (w / 2 - e / 2, 0, e, d - 2 * e)):
        m.box(CONCRETE, ww, 0.36, dd, (x + dx, top + 0.16, z + dz), tint=t, skip=('-y',))
    H = lambda X, Z: top + 0.24 + 0.09 * lumps(X, Z, 0.9) + 0.13 * np.clip(np.maximum(abs(X - x) / (w / 2), abs(Z - z) / (d / 2)) - 0.6, 0, 1)
    field(m, ASH, np.linspace(x - w / 2 + e - 0.02, x + w / 2 - e + 0.02, max(5, round(w / 0.9))), np.linspace(z - d / 2 + e - 0.02, z + d / 2 - e + 0.02, max(5, round(d / 0.9))), H,
          lambda X, Z: np.repeat((0.94 + 0.08 * lumps(X, Z, 0.5))[..., None], 3, -1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            if _rnd(seed, sx, sz) > 0.45:
                for q in range(4):
                    a, c = (q % 2 - 0.5) * 0.2, (q // 2 - 0.5) * 0.2
                    p = np.array((x + sx * (w / 2 - 0.3) + a, top + 0.3, z + sz * (d / 2 - 0.3) + c))
                    lean = 0.25 * (_rnd(seed, q, sx) - 0.5)
                    m.tube(METAL, [p, p + (lean * 0.3, 0.45, 0), p + (lean, 0.8 + 0.25 * _rnd(q, seed), lean)], 0.011, 3, np.array((0.13, 0.07, 0.04)))
    r = _rnd(seed, 51)
    ox, oz = (-1 if _rnd(seed, 52) < 0.5 else 1) * (w / 2 - 1.1), (-1 if _rnd(seed, 53) < 0.5 else 1) * (d / 2 - 1.1)
    if r < 0.45 and tall:                                                              # a steel tank on legs
        c = lin(pick(['#9aa0a2', '#4a6f8c', '#8a8d84'], seed, 5))
        for a in (-0.35, 0.35):
            for q in (-0.35, 0.35):
                m.box(METAL, 0.06, 0.8, 0.06, (x + ox + a, top + 0.4, z + oz + q), tint=IRON * 2)
        m.lathe(PAINT, [(0.46, 0.8), (0.49, 1.0), (0.46, 1.03), (0.49, 1.35), (0.46, 1.38), (0.48, 1.7), (0.2, 1.88)], 12, (x + ox, top, z + oz), I3, c * 0.7, caps=(True, True))
        m.lathe(ASH, [(0.5, 1.68), (0.34, 1.86), (0.12, 1.96), (0.0, 1.97)], 10, (x + ox, top, z + oz), I3, caps=(False, False))
    if _rnd(seed, 54) > 0.5:                                                           # an aerial, bent
        p = np.array((x - ox, top + 0.2, z - oz))
        m.tube(METAL, [p, p + (0, 1.3, 0), p + (0.35, 2.0, 0.1)], 0.018, 4, STEEL_COL)
        for q in range(4):
            m.box(METAL, 0.8 - q * 0.15, 0.015, 0.015, p + (0.06 + q * 0.08, 1.4 + q * 0.16, 0.02), tint=STEEL_COL)


# ------------------------------------------------------------------ houses
def house(m, b, roof, boxes, seed, name, shop=True):
    """Hollow-block walls with real openings, whatever roof the plan gives it, and what the eruption did to both."""
    top = b['y'] + b['h'] / 2
    whole = {**b, 'y': top / 2, 'h': top}
    away = [q for q in boxes if (q['x'], q['z']) != (b['x'], b['z'])] + [whole]
    tint = lin(pick(HOUSES, b['x'], b['z'], 3)) / np.array((0.20, 0.175, 0.15)) * 0.42 * (0.85 + 0.3 * seed)
    if _rnd(seed, 71) > 0.72:
        tint = np.array((0.95, 0.96, 1.0)) * (0.8 + 0.2 * seed)                        # never painted
    burnt = _rnd(seed, 72) > 0.62
    faces = [Face(whole, k, (999, 999), away) for k in range(4)]
    free = [np.mean([F.open(x, 1.4, 1.2) and F.open(x, 1.4, 2.4) and max(abs(F.world(x, 0, 0.6)[0]) - m.reach[0], abs(F.world(x, 0, 0.6)[2]) - m.reach[1]) < -0.2 for x in np.linspace(-F.w * 0.4, F.w * 0.4, 5)]) for F in faces]
    look = [f * 2 - math.hypot(*F.world(0, 0, 3)[::2]) * 0.02 for f, F in zip(free, faces)]
    front = int(np.argmax(look))
    floors = 2 if top > 5 else 1
    tall = top / floors
    for k, F in enumerate(faces):
        s = seed + k * 1.37
        m.push(*F.at, F.yaw)
        holes = []
        main = k == front and free[k] > 0.5 and shop
        edge = max(abs(F.world(0, 0, 0.3)[0]) - m.reach[0], abs(F.world(0, 0, 0.3)[2]) - m.reach[1]) > -0.05
        if not edge and free[k] > 0.15:
            for fl in range(floors):
                n = max(1, round(F.w / (2.5 if main else 3.2)))
                for q in range(n):
                    x = -F.w / 2 + F.w * (q + 0.5) / n
                    r = _rnd(s, fl, q)
                    y = fl * tall
                    if main and fl == 0:
                        kind, w, p, h = ('shutter', min(2.05, F.w / n - 0.5), 0.14, 2.45) if (r < 0.62 and n > 1) or n == 1 else ('door', 0.95, 0.14, 2.15) if r < 0.85 or q == 1 else ('grille', 1.25, 1.0, 1.25)
                    else:
                        kind = ('burnt' if burnt and r < 0.55 else 'louvre' if r < 0.62 else 'boards' if r < 0.8 else 'grille') if r < 0.93 else None
                        w, p, h = 1.3, 1.05, 1.3
                        if fl == 0 and not main and q == n // 2 and r > 0.55:
                            kind, w, p, h = 'door', 0.9, 0.14, 2.1
                    if kind and F.clear(x - w / 2 - 0.1, x + w / 2 + 0.1, y + p, min(y + p + h, top - 0.2)):
                        holes.append((round(x - w / 2, 3), round(x + w / 2, 3), round(y + p, 3), round(y + p + h, 3), kind))
        wall(m, F, 0.0, top, tint, holes, s, burnt=0.25 if burnt else 0.0)
        for q, h in enumerate(holes):
            opening(m, h, s + q)
        if not edge and free[k] > 0.15:
            if floors == 2 and F.clear(-F.w / 2 + 0.3, F.w / 2 - 0.3, tall, tall):      # the floor shows as a ledge
                m.box(CONCRETE, F.w, 0.16, 0.14, (0, tall - 0.04, 0.05), tint=np.array((0.8, 0.79, 0.77)), skip=('-z', '-x', '+x'))
                sill(m, -F.w / 2, F.w / 2, tall + 0.04, 0.0, 0.12, 0.06)
            for q, h in enumerate(holes):
                if h[4] == 'door' and _rnd(s, q, 5) > 0.3 or (h[4] in ('louvre', 'grille') and _rnd(s, q, 6) > 0.62):
                    canopy(m, (h[0] + h[1]) / 2, h[1] - h[0] + 0.5, h[3] + 0.12, 0.62, s + q, np.array((0.9, 0.85, 0.8)) if q % 2 else np.array((0.85, 0.5, 0.36)))
            if main and any(h[4] == 'shutter' for h in holes):                          # the name of the shop, over the ground floor
                words, back = pick(SHOPS, b['x'], b['z'], 11), lin(pick(['#8c3a2e', '#2f5570', '#c9a24a', '#3f6a50', '#b9b2a0'], b['x'], b['z'], 12))
                w = min(F.w - 0.6, 0.36 * len(words) + 0.7)
                y = 3.05 if top > 3.8 else 2.98
                tip = 0.05 * (_rnd(s, 14) > 0.55)                                        # one bracket has let go
                R = np.array([[math.cos(tip), -math.sin(tip), 0], [math.sin(tip), math.cos(tip), 0], [0, 0, 1]])
                m.box(METAL, w, 0.56, 0.08, (0, y, 0.11), R, IRON * 1.5, skip=('-z',))
                m.stack.append((m.stack[-1][0] + m.stack[-1][1] @ np.array((0, y, 0.152)), m.stack[-1][1] @ R))
                n = 6
                v = [(-w / 2 + 0.03 + (w - 0.06) * q / n, yy, 0.002) for yy in (-0.25, 0.25) for q in range(n + 1)]
                c = [back * (0.55 if yy < 0 else 0.4) + ASH_COL * (0.25 if yy < 0 else 0.5) * (0.6 + 0.8 * _rnd(q, s)) for yy in (0, 1) for q in range(n + 1)]
                m.add(PAINT, v, [(q, q + 1, q + n + 2, q + n + 1) for q in range(n)], tint=np.array(c))
                write(m, PAINT, words, (0, 0, 0.008), w - 0.35, 0.28, (lin('#e2dccb') if back.mean() < 0.25 else lin('#3a2c24')) * 0.6)
                m.stack.pop()
                sill(m, -w / 2, w / 2, y + 0.28, 0.02, 0.15, 0.05)
            elif free[k] > 0.4 and _rnd(s, 21) > 0.5:                                  # paint on the wall
                x = (_rnd(s, 22) - 0.5) * F.w * 0.4
                if not any(h[0] - 1.1 < x < h[1] + 1.1 and h[2] < 1.7 for h in holes):
                    write(m, PAINT, pick(NOTICES, s, 23), (x, 1.75, 0.006), 1.9, 0.3, lin('#8a2a20') * 0.7)
            if F.clear(F.w / 2 - 0.4, F.w / 2 - 0.2, 0.5, top - 0.2):                  # a rain pipe that has come loose
                bend = 0.35 * (_rnd(s, 31) > 0.6)
                m.tube(PAINT, [(F.w / 2 - 0.3, top - 0.05, 0.1), (F.w / 2 - 0.3, top * 0.5, 0.1), (F.w / 2 - 0.3 - bend, 0.35, 0.12 + bend * 0.4)], 0.05, 6, lin('#8f8a7e') * 0.6)
            if main and floors == 2:                                                    # wires along the front, one of them down
                rope(m, (-F.w / 2, 3.72, 0.16), (F.w / 2, 3.78, 0.16), 0.16, 6, 0.014)
                if _rnd(s, 32) > 0.5:
                    x = F.w * (0.5 - _rnd(s, 33)) * 0.8
                    m.tube(PAINT, [(x, 3.7, 0.16), (x + 0.1, 2.6, 0.24), (x + 0.04, 1.4, 0.3), (x + 0.25, 0.4, 0.42)], 0.012, 3, IRON * 0.6)
                x = -F.w / 2 + 0.55
                m.box(METAL, 0.3, 0.4, 0.15, (x, 3.95, 0.08), tint=STEEL_COL * 0.7, skip=('-z',))
            high = [h for h in holes if h[2] > 3 and h[4] != 'boards']
            if high and _rnd(s, 35) > 0.5:
                h = high[0]
                sd.aircon(m, (h[0] + h[1]) / 2, h[2] - 0.42)
                sill(m, (h[0] + h[1]) / 2 - 0.36, (h[0] + h[1]) / 2 + 0.36, h[2] - 0.19, 0.02, 0.39, 0.07)
            skirt(m, F, s, 0.35 + 0.35 * _rnd(s, 41))
        m.pop()
    if roof is None or roof['shape'] == 'box':
        flat_roof(m, b, top, roof, seed, floors == 2)
    else:
        yero_roof(m, roof, seed)


# ------------------------------------------------------------------ the street
def road(m, i, walk, data):
    x0, x1, z0, z1, y = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2, i['y'] + i['h'] / 2
    nx, nz = max(2, round((x1 - x0) / (1.0 if not walk else 1.6))), max(2, round((z1 - z0) / (1.0 if not walk else 1.6)))
    X, Z = data['size'][0] / 2, data['size'][1] / 2
    walls = [q for q in data['items'] if q['h'] > 1.2 and q['y'] - q['h'] / 2 < 0.5 and q['shape'] == 'box']
    sides = data['sides']

    def height(x, z):
        k = np.clip(np.minimum(X - abs(x), Z - abs(z)) / 2.0, 0, 1)                      # flat where it meets the next block
        return y + (0.035 if not walk else 0.02) * lumps(x, z, 0.45) * k + (0.01 if walk else 0.0) * k

    def tint(x, z):
        c = np.repeat((0.93 + 0.09 * lumps(x, z, 0.33))[..., None], 3, -1)
        if not walk:                                                                     # where the last trucks drove, down to the wet road
            t = np.zeros_like(x)
            for q, s in enumerate(sides):
                along, across = (z, x) if q % 2 == 0 else (x, z)
                if s != 'road':
                    continue
                here = (along < 1.5) if q in (0, 3) else (along > -1.5)
                w = 0.35 * np.sin(along * math.pi / 16) if X == Z else 0
                for lane in (-2.5, 2.5):
                    for r in (-0.75, 0.75):
                        t = np.maximum(t, np.exp(-((across - lane - r - w) / 0.42) ** 2) * here)
            c = c * (1 - 0.34 * t[..., None]) * np.where(t[..., None] > 0.3, (0.98, 0.985, 1.0), 1.0)
        return c
    xs, zs = np.linspace(x0, x1, nx + 1), np.linspace(z0, z1, nz + 1)
    hidden = lambda a, b: not any(abs(a - q['x']) < q['w'] / 2 - 0.9 and abs(b - q['z']) < q['d'] / 2 - 0.9 for q in walls)
    field(m, ASH, xs, zs, height, tint, hidden)
    if walk:                                                                             # a kerb that shows here and there through the ash
        for w, d, x, z, n in ((x1 - x0, 0, i['x'], z0, (0, -1)), (x1 - x0, 0, i['x'], z1, (0, 1)), (0, z1 - z0, x0, i['z'], (-1, 0)), (0, z1 - z0, x1, i['z'], (1, 0))):
            if max(abs(x) * (d > 0) - X, abs(z) * (w > 0) - Z) > -0.2:
                continue
            long = w or d
            k = max(1, round(long / 1.1))
            u = np.array((1, 0, 0)) if w else np.array((0, 0, 1))
            o = np.array((n[0], 0, n[1]))
            v, c = [], []
            for q in range(k + 1):
                a = np.array((x, 0, z)) + u * (long * q / k - long / 2)
                bare = 0.5 + 0.5 * lumps(a[0], a[2], 0.6) < 0.4 and 0 < q < k
                run = 0.04 if bare else 0.3 + 0.18 * _rnd(a[0], a[2])
                v += [a + (0, y, 0), a + o * run * 0.5 + (0, y * (0.95 if bare else 0.62), 0), a + o * run + (0, -0.012, 0)]
                c += [(0.95,) * 3, (0.7,) * 3 if bare else (0.95,) * 3, (0.6,) * 3 if bare else (0.93,) * 3]
            turn = 1 if np.dot(np.cross(v[1] - v[0], v[3] - v[0]), (0, 1, 0)) > 0 else -1
            m.add(ASH, v, [(q * 3 + j, q * 3 + j + 1, q * 3 + j + 4, q * 3 + j + 3)[::turn] for q in range(k) for j in range(2)], tint=np.array(c), smooth=True)


def litter(m, data):
    """Cinders, stones the volcano threw, bent sheets and roof tiles. Low enough to walk over."""
    g = np.random.default_rng(sum(map(ord, data['name'])) + 5)
    X, Z = data['size'][0] / 2 - 0.8, data['size'][1] / 2 - 0.8
    walls = [{**q, 'y': 0, 'h': 9, 'w': q['w'] + 0.5, 'd': q['d'] + 0.5} for q in data['items'] if q['h'] > 0.5 and q['y'] - q['h'] / 2 < 1 and q['shape'] == 'box']
    walks = [q for q in data['items'] if q['material'] == ASH and q['y'] > 0 and q['h'] < 0.2]
    for n in range(74 * data['cells']):
        x, z = g.uniform(-X, X), g.uniform(-Z, Z)
        if sd._inside(walls, (x, 0, z)):
            continue
        y = max([w['y'] + w['h'] / 2 for w in walks if abs(x - w['x']) < w['w'] / 2 and abs(z - w['z']) < w['d'] / 2] or [0])
        if n % 5 < 3:
            stone(m, (x, y, z), g.uniform(0.05, 0.17), g.uniform(0, 9), 6)
        elif n % 5 == 3:
            R = _turn_y(g.uniform(0, 6.28)) @ np.array([[1, 0, 0], [0, math.cos(0.12), -math.sin(0.12)], [0, math.sin(0.12), math.cos(0.12)]])
            c = np.array((0.8, 0.5, 0.36)) if g.random() < 0.5 else np.array((0.8, 0.78, 0.75))
            w, d = g.uniform(0.3, 0.6), g.uniform(0.4, 0.8)
            v = [(-w, 0, -d), (-w * 0.9, 0.03, d), (w, 0, d * 0.9), (w * 0.95, 0.07, -d)]
            m.add(YERO, v, [(0, 1, 2, 3)], (x, y + 0.03, z), R, c, uv=[(p[0] / 2, p[2] / 2) for p in v])
        else:
            m.box(PLASTER, *g.uniform(0.12, 0.32, 3) * (1, 0.6, 1), (x, y + 0.03, z), _turn_y(g.uniform(0, 6)), (0.9, 0.9, 0.9), skip=('-y',))


_ico = None


def stone(m, at, r, seed, cuts=0, squash=0.75, tint=(1.3, 1.3, 1.35), detail=0, rough=0.22):
    """A lump of basalt: an uneven ball with flat faces."""
    global _ico
    if _ico is None:
        t = (1 + 5 ** 0.5) / 2
        V = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)], float)
        F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
        _ico = [(V / np.linalg.norm(V[0]), F)]
        for _ in range(3):
            V, F = _ico[-1]
            V, mid, G = list(V), {}, []

            def half(a, b):
                k = (min(a, b), max(a, b))
                if k not in mid:
                    p = V[a] + V[b]
                    mid[k] = len(V)
                    V.append(p / np.linalg.norm(p))
                return mid[k]
            for a, b, c in F:
                d, e, f = half(a, b), half(b, c), half(c, a)
                G += [(a, d, f), (d, b, e), (f, e, c), (d, e, f)]
            _ico.append((np.array(V), G))
    if coarse(m):
        if r < 0.3 and coarse(m) == 2:
            return
        detail = max(0, detail - 1)
    V, F = _ico[detail]
    q = V * 1.0
    n = 1 + rough * np.sin(q[:, 0] * 3.1 + seed * 5) * np.sin(q[:, 1] * 2.7 + seed * 3) + rough * 0.7 * np.sin(q[:, 2] * 4.3 + seed * 7 + q[:, 0] * 2)
    for k in range(3 if detail else 0):                                                  # split faces
        d = np.array((math.sin(seed * 7 + k * 2.1), 0.5 * math.cos(seed * 3 + k), math.cos(seed * 7 + k * 2.1)))
        d /= np.linalg.norm(d)
        n = np.minimum(n, 0.82 / np.maximum(q @ d, 0.05))
    v = q * n[:, None] * r * (1, squash, 1)
    m.add(ROCK, v, F, at, _turn_y(seed), np.asarray(tint, float), uv=np.stack([v[:, 0] + v[:, 1] * 0.7, v[:, 2] + v[:, 1] * 0.7], 1) / 3 + seed)


def fissure(m, x, z, yaw, long, seed, y=0.0, wide=0.34):
    """The road has split, and the glow of the lava below shows in the crack."""
    n = max(10, round(long / 0.32))
    m.push(x, y, z, yaw)
    P, W = [], []
    for k in range(n + 1):
        t = k / n
        u = t * long
        P.append((0.34 * math.sin(u * 0.9 + seed * 7) + 0.13 * math.sin(u * 2.9 + seed) + 0.07 * (_rnd(seed, k, 9) - 0.5), (t - 0.5) * long))
        W.append(max(0.02, wide * math.sin(math.pi * t) ** 0.6 * (0.3 + 0.7 * _rnd(seed, k) ** 1.5)))
    v, c = [], []
    for (px, pz), w in zip(P, W):
        for q, u, h in ((-0.5, 0.45, 0.012), (0, 1.0, 0.016), (0.5, 0.45, 0.012)):
            v.append((px + q * w, h + 0.03, pz))
            c.append(np.array((1.0, 0.25, 0.03)) * u * (0.6 + 0.4 * math.sin(math.pi * (pz / long + 0.5))) + np.array((0, 0.12, 0.02)) * (q == 0))
    m.add(LAVA, v, [(k * 3 + j, (k + 1) * 3 + j, (k + 1) * 3 + j + 1, k * 3 + j + 1) for k in range(n) for j in range(2)], tint=np.array(c))
    for s in (-1, 1):                                                                    # lifted, broken edges
        v, c = [], []
        for k, ((px, pz), w) in enumerate(zip(P, W)):
            r = 0.34 + 0.3 * _rnd(seed, k, s)
            v += [(px + s * w * 0.5, 0.05, pz), (px + s * (w * 0.5 + 0.05), 0.075 + 0.05 * _rnd(k, s, seed), pz), (px + s * (w * 0.5 + r), -0.02, pz)]
            c += [(1.0, 0.75, 0.6), (0.9, 0.85, 0.8), (1.3, 1.3, 1.3)]
        m.add(ROCK, v, [(k * 3 + j, (k + 1) * 3 + j, (k + 1) * 3 + j + 1, k * 3 + j + 1)[::s] for k in range(n) for j in range(2)], tint=np.array(c))
    m.pop()


def flow(m, x, z0, z1, w, y, levee, seed, ends=True):
    """A stream of lava between banks of its own crust: plates of black rock drifting on it."""
    n = max(8, round((z1 - z0) / 0.8))
    zs = np.linspace(z0, z1, n + 1)
    xs = np.array((-0.5, -0.38, -0.15, 0.1, 0.36, 0.5))
    X, Z = np.meshgrid(xs, zs)
    hot = 0.55 + 0.45 * lumps(X * w * 1.6 + seed, Z, 1.2)
    hot = np.clip(hot * (1 - (abs(X) * 2) ** 3 * 0.75), 0.05, 1)[..., None]
    c = np.array((1.0, 0.22, 0.02)) * hot + np.array((0.0, 0.32, 0.06)) * hot ** 4
    f = [(j * 6 + i, (j + 1) * 6 + i, (j + 1) * 6 + i + 1, j * 6 + i + 1) for j in range(n) for i in range(5)]
    m.add(LAVA, np.stack([x + X * w, np.full_like(X, y), Z], -1).reshape(-1, 3), f, tint=c.reshape(-1, 3))
    g = np.random.default_rng(int(seed * 1000) + 3)
    for k in range(round((z1 - z0) * w * 0.55)):                                         # crust
        a, b, r = x + g.uniform(-0.42, 0.42) * w, g.uniform(z0 + 0.4, z1 - 0.4), g.uniform(0.18, 0.5) * min(1, w / 2)
        q = np.sort(g.uniform(0, 2 * math.pi, 6))
        v = [(math.sin(t) * r * g.uniform(0.7, 1.1), g.uniform(0.02, 0.05), math.cos(t) * r * 1.3) for t in q]
        m.add(ROCK, v, [tuple(range(6))], (a, y, b), tint=np.array((0.85, 0.8, 0.8)) * g.uniform(0.6, 1.2))


# ------------------------------------------------------------------ the town's own things
def tower(m, items):
    """The old civic watch tower: three storeys of cut stone, leaning, up to its door in ash. A siren and a lamp on top; it is no church."""
    tiers = [i for i in items if i['h'] > 1.2]
    rings = [i for i in items if i['h'] <= 1.2]
    base = np.array((1.5, 1.35, 1.2)) * 0.62
    for n, i in enumerate(tiers):
        R = ss._turn(i['yaw'], i['rx'], i['rz'])
        at0, t0 = m.stack[-1]
        m.stack.append((at0 + t0 @ np.array((i['x'], i['y'], i['z']), float), t0 @ R))
        w, h, d = i['w'], i['h'], i['d']
        b = dict(x=0, y=0, z=0, w=w, h=h, d=d)
        for k in range(4):
            F = Face(b, k, (99, 99), [b])
            m.push(*F.at, F.yaw)
            holes, W = [], w
            cols = (2, 1, 1)[n]
            for q in range(cols):
                a = 1.5 - 0.15 * n
                x = (q - (cols - 1) / 2) * W * 0.42
                holes.append((round(x - a / 2, 3), round(x + a / 2, 3), round(-h * 0.22, 3), round(h * 0.2, 3), 'arch'))
            wall(m, F, -h / 2, h / 2, base * (0.92 + 0.12 * _rnd(n, k)), holes, 0.3 + n + k * 0.2, mat=STONE, reveal=0.45)
            for a, c, p, q, _ in holes:
                r, x = (c - a) / 2, (a + c) / 2
                quad(m, PAINT, a, c, p, q, -0.44, np.array((0.006, 0.006, 0.007)))
                ar = np.linspace(0, math.pi, 9)                                           # the round head: stone between the arc and the square hole
                v = [(x - r * math.cos(t), q - r * 0.999 + r * math.sin(t), 0.0) for t in ar] + [(x - r * math.cos(t), q, 0.0) for t in ar]
                m.add(STONE, v, [(j, j + 1, j + 10, j + 9) for j in range(8)], tint=base * 0.95)
                for j in range(9):                                                       # voussoirs
                    t = math.pi * (j + 0.5) / 9
                    T = np.array([[math.sin(t), -math.cos(t), 0], [math.cos(t), math.sin(t), 0], [0, 0, 1]])
                    m.box(STONE, r * 0.34, 0.34, 0.16, (x - (r + 0.13) * math.cos(t), q - r + (r + 0.13) * math.sin(t), 0.03), T, base * (0.95 + 0.25 * _rnd(j, n, k)), skip=('-z',), bevel=0.02)
                for s in (a - 0.12, c + 0.12):
                    for j in range(3):
                        m.box(STONE, 0.3 - 0.06 * (j % 2), (q - r - p) / 3 - 0.02, 0.14, (s, p + (q - r - p) * (j + 0.5) / 3, 0.03), tint=base * (0.95 + 0.25 * _rnd(j, s)), skip=('-z',), bevel=0.02)
                m.box(STONE, c - a + 0.5, 0.18, 0.3, (x, p - 0.09, 0.08), tint=base * 1.1, skip=('-z',), bevel=0.02)
                sill(m, a - 0.2, c + 0.2, p, -0.4, 0.22, 0.12)
                if n == 0:                                                               # iron bars
                    grille(m, a, c, p, q, -0.3)
            for s in (-1, 1):                                                            # corner stones, long and short
                rows = round(h / 0.52)
                for j in range(rows):
                    l = 0.62 if j % 2 else 0.4
                    m.box(STONE, l, h / rows - 0.025, 0.1, (s * (W / 2 - l / 2 + 0.05), -h / 2 + h * (j + 0.5) / rows, 0.02), tint=base * (0.95 + 0.35 * _rnd(j, s, k + n)), skip=('-z',))
            for q in range(7):                                                           # weeds of soot and rain below the ledge, and holes where stones fell out
                x = (_rnd(q, k, n) - 0.5) * W * 0.8
                if _rnd(q, k + 9, n) > 0.7:
                    m.box(PAINT, 0.36, 0.2, 0.01, (x, (_rnd(q, n) - 0.5) * h * 0.8, 0.004), tint=np.array((0.012, 0.011, 0.01)), skip=('-z',))
            m.pop()
        m.stack.pop()
    for i in rings:
        R = ss._turn(i['yaw'], i['rx'], i['rz'])
        at = np.array((i['x'], i['y'], i['z']))
        m.box(STONE, i['w'], i['h'] * 0.5, i['d'], at + R @ (0, i['h'] * 0.25, 0), R, base * 1.15, bevel=0.05)
        m.box(STONE, i['w'] - 0.35, i['h'] * 0.5, i['d'] - 0.35, at + R @ (0, -i['h'] * 0.25, 0), R, base * 0.95, bevel=0.04, skip=('+y',))
        for s in (-1, 1):                                                                # dentils
            for k in range(9):
                o = (k - 4) * i['w'] / 9.4
                for q in ((o, -i['h'] * 0.62, s * (i['d'] / 2 - 0.2)), (s * (i['w'] / 2 - 0.2), -i['h'] * 0.62, o)):
                    m.box(STONE, 0.24, 0.2, 0.24, at + R @ np.array(q), R, base, skip=('+y',))
        at0, t0 = m.stack[-1]
        m.stack.append((at0 + t0 @ (at + R @ (0, i['h'] / 2, 0)), t0 @ R))
        w = i['w'] / 2
        field(m, ASH, np.linspace(-w + 0.04, w - 0.04, 10), np.linspace(-w + 0.04, w - 0.04, 10), lambda X, Z: 0.09 + 0.07 * lumps(X, Z, 1.3) - 0.14 * np.clip(np.maximum(abs(X), abs(Z)) / w - 0.8, 0, 1) * 5 * 0.2, (1, 1, 1))
        m.stack.pop()
    # the top: posts, a tin roof under ash, the siren that nobody answers
    i = rings[-1]
    R = ss._turn(i['yaw'], i['rx'], i['rz'])
    at0, t0 = m.stack[-1]
    m.stack.append((at0 + t0 @ (np.array((i['x'], i['y'], i['z'])) + R @ (0, i['h'] / 2, 0)), t0 @ R))
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box(TIMBER, 0.14, 1.1, 0.14, (sx * 1.25, 0.55, sz * 1.25), tint=WOOD)
            m.push(sx * 1.05, 0.72, sz * 1.05, math.atan2(sx, sz))                          # horns
            m.lathe(PAINT, [(0.05, -0.12), (0.07, 0.05), (0.14, 0.2), (0.25, 0.3)], 10, (0, 0, 0), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float), lin('#a8a498') * 0.8, caps=(True, False))
            m.lathe(PAINT, [(0.25, 0.3), (0.13, 0.2), (0.0, 0.1)], 10, (0, 0, 0), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float), (0.02, 0.02, 0.02), caps=(False, False))
            m.pop()
    v = [(-1.75, 1.1, -1.75), (1.75, 1.1, -1.75), (1.75, 1.1, 1.75), (-1.75, 1.1, 1.75), (0, 1.75, 0)]
    m.add(YERO, v, [(1, 0, 4), (2, 1, 4), (3, 2, 4), (0, 3, 4)], tint=(0.85, 0.62, 0.5))
    m.add(PAINT, v[:4], [(0, 1, 2, 3)], tint=(0.03, 0.03, 0.03))
    m.lathe(ASH, [(1.5, 1.16), (0.9, 1.52), (0.35, 1.78), (0.0, 1.84)], 8, (0, 0, 0), I3, caps=(False, False), phase=0.4)
    m.lathe(METAL, [(0.04, 1.6), (0.03, 3.0)], 6, (0, 0, 0), I3, STEEL_COL)
    m.lathe(GLOW, [(0.0, 2.98), (0.11, 3.04), (0.11, 3.2), (0.0, 3.28)], 8, (0, 0, 0), I3, sd.shine('#ff5a30', 2.6), caps=(False, False))
    m.stack.pop()


def hill(m, steps):
    """The ash the tower stands in: three terraces, worn round, with gullies and stones."""
    x, z = steps[0]['x'], steps[0]['z']
    prof = [(0.0, 3.42), (3.4, 3.42), (6.3, 3.36), (6.85, 3.0), (7.25, 2.5), (8.9, 2.42), (9.5, 2.05), (10.0, 1.32), (11.8, 1.2), (12.45, 0.85), (13.0, 0.3), (14.2, -0.03)]
    n = 56
    v, c = [], []
    for j, (r, y) in enumerate(prof):
        for i in range(n):
            a = i / n * 2 * math.pi
            k = 0.0 if j < 2 or j == len(prof) - 1 else 0.22 * math.sin(9 * a + 1.1 * j) + 0.14 * math.sin(17 * a + 2.0 * j)
            v.append((x + math.sin(a) * (r + k), y + (0.05 * math.sin(6 * a + j) if 1 < j < len(prof) - 1 else 0), z + math.cos(a) * (r + k)))
            c.append(np.array((1, 1, 1.0)) * (0.93 + 0.09 * math.sin(9 * a + 1.1 * j)))
    f = [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(len(prof) - 1) for i in range(n)]
    lim = m.reach[1]
    keep = [q for q in f if all(abs(v[p][2]) <= lim + 0.9 for p in q)]
    v = [(p[0], p[1] if abs(p[2]) < lim else -0.03, np.clip(p[2], -lim, lim)) for p in v]
    m.add(ASH, v, keep, tint=np.array(c), smooth=True)
    for k in range(26):
        a, r = _rnd(k, 1) * 2 * math.pi, 6.9 + 6.2 * _rnd(k, 2)
        y = np.interp(r, [p[0] for p in prof], [p[1] for p in prof])
        if abs(math.cos(a) * r) < lim - 0.6:
            stone(m, (x + math.sin(a) * r, y, z + math.cos(a) * r), 0.14 + 0.3 * _rnd(k, 3), k * 0.7, detail=1 if k % 4 == 0 else 0)


def levee(m, bank, lava):
    """The banks the lava built for itself, and the stream on top."""
    x, w, d, h = bank['x'], bank['w'], bank['d'], bank['h']
    zs = np.linspace(-d / 2, d / 2, 33)
    ch, cw = lava['x'] - x, lava['w'] / 2
    P = [(-w / 2 - 0.35, -0.03), (-w / 2 + 0.05, 0.55), (-w / 2 + 0.5, h - 0.12), (ch - cw - 1.0, h + 0.05), (ch - cw - 0.3, h + 0.16), (ch - cw + 0.08, h + 0.02), (ch + cw - 0.08, h + 0.02), (ch + cw + 0.3, h + 0.18), (ch + cw + 1.1, h + 0.02), (w / 2, h + 0.1)]
    v, c = [], []
    for k, zz in enumerate(zs):
        e = 0 if k in (0, 32) else 1
        for j, (px, py) in enumerate(P):
            r = _rnd(k, j, 3) - 0.5
            v.append((x + px + e * r * (0.34 if j not in (5, 6, 9) else 0.1), max(py + e * (_rnd(k, j, 4) - 0.5) * (0.3 if 0 < j < 5 or 6 < j < 9 else 0.03) * (j > 0), -0.03), zz))
            c.append(np.array((1.15, 0.5, 0.3)) if j in (5, 6) else np.array((1.15, 1.12, 1.12)) * (0.8 + 0.5 * _rnd(k, j)))
    n = len(P)
    m.add(ROCK, v, [(k * n + j, (k + 1) * n + j, (k + 1) * n + j + 1, k * n + j + 1) for k in range(32) for j in range(n - 1) if j != 5], tint=np.array(c), uv=[((p[0] + p[1]) / 3, p[2] / 3) for p in v])
    flow(m, lava['x'], -d / 2, d / 2, lava['w'], lava['y'] + 0.02, True, 0.4)
    for k in range(22):
        s = -1 if k % 3 else 1
        stone(m, (x + ch + s * (cw + 0.5 + 0.9 * _rnd(k, 1)), h + 0.08, (_rnd(k, 2) - 0.5) * (d - 1.5)), 0.16 + 0.26 * _rnd(k, 3), k * 1.3, tint=(1.0, 0.95, 0.95))


def crack(m, line, wide, seed):
    """A glowing line over rock. line(t) gives a point and the direction across, for t from 0 to 1."""
    v, c, n = [], [], 16
    for q in range(n + 1):
        t = q / n
        p, side = line(t)
        s = wide * math.sin(math.pi * t) ** 0.7 * (0.45 + 0.8 * _rnd(seed, q)) + 0.004
        v += [p - side * s, p + side * s]
        c += [np.array((1.0, 0.2, 0.02)) * (0.2 + 0.8 * math.sin(math.pi * t)) * (0.5 + 0.7 * _rnd(q, seed, 2))] * 2
    m.add(LAVA, v, [(q * 2, q * 2 + 1, q * 2 + 3, q * 2 + 2) for q in range(n)], tint=np.clip(np.array(c), 0, 1))


def slope(m, data):
    """Where the town ends: a cliff of basalt columns, old lava that cracked as it cooled, with ash lying on every step."""
    w = data['size'][0]
    big = w > 20
    fronts, heights = [2.65, 0.95, -0.55, -2.25], [0.0, 2.4, 4.8, 7.2, 9.6]
    for j, z in enumerate(fronts):
        m.add(ROCK, [(-w / 2, heights[j] - 0.5, z - 0.28), (w / 2, heights[j] - 0.5, z - 0.28), (w / 2, heights[j + 1] + 0.03, z - 0.28), (-w / 2, heights[j + 1] + 0.03, z - 0.28)], [(0, 1, 2, 3)], tint=(0.3, 0.29, 0.29))
        x, k = -w / 2, 0
        while x < w / 2 - 0.01:
            wide = min(0.62 + 0.5 * _rnd(j, k, 1), w / 2 - x)
            if w / 2 - x - wide < 0.35:
                wide = w / 2 - x
            r, c = _rnd(j, k, 2), x + wide / 2
            e = min(1, (w / 2 - abs(c)) / 1.2)
            out = (r - 0.55) * 0.5 * e
            top = heights[j + 1] + (0.32 - 0.42 * _rnd(j, k, 3) ** 1.5) * e
            foot, y0 = 0.16 * _rnd(j, k, 6), heights[j] - (0.05 if j == 0 else 0.4)
            hue = np.array((1.15, 1.13, 1.14)) * (0.62 + 0.65 * _rnd(j, k, 4))
            P = [(x, -0.5), (x + wide * 0.02, out - 0.16), (x + wide * 0.27, out + 0.06), (x + wide * 0.73, out + 0.09), (x + wide * 0.98, out - 0.13), (x + wide, -0.5)]
            lean = 0.12 * (_rnd(j, k, 8) - 0.5) * e
            v = [(a, y0, z + d + foot) for a, d in P] + [(a + lean, top - 0.10 * abs(i - 2.5) * r, z + d - 0.10) for i, (a, d) in enumerate(P)]
            v = [(np.clip(a, -w / 2, w / 2), b, d) for a, b, d in v]
            u = _rnd(j, k, 5) * 3
            m.add(ROCK, v, [(i, i + 1, i + 7, i + 6) for i in range(5)] + [(6, 7, 8, 9, 10, 11)], tint=np.array([hue * 0.62] * 6 + [hue] * 6), uv=[((a + d) / 3 + u, b / 3 + u) for a, b, d in v])
            x += wide
            k += 1
    n = 34 if big else 11
    xs = np.linspace(-w / 2, w / 2, n)
    for j, z in enumerate([4.6] + fronts):                                               # ash: banked against the next step, spilling over the edge here and there
        back = fronts[j] if j < 4 else -4.5
        y = heights[j]
        zs = np.linspace(back - 0.3, z - 0.12, 6)

        def H(X, Z, y=y, back=back, z=z, j=j):
            e = np.clip((w / 2 - abs(X)) / 1.6, 0, 1)
            t = np.clip((Z - back) / (z - back), 0, 1)
            return y + (0.75 if j else 0.6) * (1 - t) ** 1.6 * (1 + 0.45 * e * lumps(X, Z * 0 + j, 0.55)) + 0.10 * e * lumps(X + 5 * j, Z, 0.9) - (0.12 * t if j else 0.65 * t ** 0.7)
        field(m, ASH, xs, zs, H, lambda X, Z: np.repeat((0.96 + 0.07 * lumps(X, Z, 0.4))[..., None], 3, -1))
    for k in range(34 if big else 8):
        j = k % 4
        x = (_rnd(k, 1) - 0.5) * (w - 1.5)
        stone(m, (x, heights[j] + 0.25, fronts[j] + 0.5 + 0.5 * _rnd(k, 5)), 0.15 + 0.42 * _rnd(k, 3) ** 2, k * 0.9, detail=1 if k % 3 == 0 else 0)
    for k in range(4 if big else 1):                                                     # burnt trees
        x = (_rnd(k, 21) - 0.5) * (w - 4)
        j = 1 + k % 4
        m.push(x, heights[j] - 0.1, (fronts[j - 1] + (fronts[j] if j < 4 else -4.0)) / 2, k)
        tree(m, 3.4 + 1.6 * _rnd(k, 4), k + 3.0)
        m.pop()
    if big:                                                                              # and cracks that still glow
        for k, (x, j) in enumerate(((-7.5, 0), (6.0, 1))):
            crack(m, lambda t: (np.array((x + 0.16 * math.sin(t * 7 + k) + 0.05 * math.sin(t * 23), heights[j] + 0.4 + 1.7 * t, fronts[j] + 0.33 - 0.06 * t)), np.array((1.0, 0, 0))), 0.05, k + 0.5)


def tree(m, h, seed):
    """Burnt to the trunk and the thick branches, with ash in the forks."""
    def limb(p, d, long, r, depth, s):
        n = 4
        P = [np.array(p, float)]
        d = np.array(d, float)
        for k in range(n):
            d = d + 0.22 * np.array((math.sin(s * 9 + k * 2.3), 0.1, math.cos(s * 7 + k * 1.9)))
            d /= np.linalg.norm(d)
            P.append(P[-1] + d * long / n)
        for k in range(n):
            a, b = r * (1 - 0.55 * k / n), r * (1 - 0.55 * (k + 1) / n)
            v = P[k + 1] - P[k]
            L = np.linalg.norm(v)
            y = v / L
            x = np.cross(y, (0, 0, 1.0))
            x /= max(np.linalg.norm(x), 1e-6)
            m.lathe(TIMBER, [(a, 0), (b, L * 1.04)], 7 if depth == 0 else 5 if depth == 1 else 3, P[k], np.stack([x, y, np.cross(x, y)], 1), np.array((0.42, 0.38, 0.35)) * (0.8 + 0.4 * _rnd(s, k)), caps=(False, k == n - 1))
        if depth < 2:
            for q in range(4 if depth == 0 else 3):
                k = min(n, 2 + q % 3)
                a = q * 2.4 + s * 5
                limb(P[k], d * 0.55 + np.array((math.sin(a), 0.35, math.cos(a))) * 0.8, long * (0.5 - 0.05 * q), r * 0.42, depth + 1, s + q * 1.7 + 0.3)
    limb((0, -0.1, 0), (0.08, 1, 0.04), h * 0.72, 0.17, 0, seed)


def tent(m, roof, ceiling, posts, n):
    """An army relief tent with its sides rolled up, sagging under ash, a stencil on the end."""
    x, z, w, d, h, y = roof['x'], roof['z'], roof['w'], roof['d'], roof['h'], roof['y'] - roof['h'] / 2
    olive = lin(['#7a8062', '#b9b4a2', '#6f7a5a'][n % 3]) * 0.8
    m.push(x, y, z)
    nx, nz = 9, 11
    for s in (-1, 1):
        v, c = [], []
        for a in range(nx):
            for b in range(nz):
                t, u = b / (nz - 1), a / (nx - 1)
                sag = 0.16 * math.sin(math.pi * u) * math.sin(math.pi * t) + 0.05 * abs(math.sin(math.pi * u * 4)) * t
                v.append(((u - 0.5) * (w + 0.3), h * (1 - t) - sag, s * (d / 2 + 0.15) * t))
                c.append(olive * (1 - 0.25 * t) * (1 - 0.5 * min(1, sag * 4)) + ASH_COL * 0.5 * min(1, sag * 4))
        f = [(a * nz + b, a * nz + b + 1, (a + 1) * nz + b + 1, (a + 1) * nz + b)[::s] for a in range(nx - 1) for b in range(nz - 1)]
        m.add(CLOTH, v, f, tint=np.array(c), smooth=True)
        m.add(CLOTH, np.array(v) - (0, 0.015, 0), [q[::-1] for q in f], tint=np.array(c) * 0.5, smooth=True)
        q = 14                                                                           # the side, rolled up and tied
        m.tube(CLOTH, [((k / q - 0.5) * (w + 0.2), -0.12 - 0.05 * abs(math.sin(math.pi * k / q * 4)), s * (d / 2 + 0.1)) for k in range(q + 1)], 0.1, 6, olive * 0.85)
        for g in (-0.5, 0, 0.5):                                                         # guy ropes to pegs
            m.tube(CLOTH, [(g * w, 0.0, s * (d / 2 + 0.12)), (g * w, -1.35, s * (d / 2 + 0.55))], 0.012, 3, lin('#b5ab90'))
    for s in (-1, 1):
        v = [(s * w / 2, 0, -d / 2), (s * w / 2, 0, d / 2), (s * w / 2, h, 0)]
        for t in (1, -1):
            m.add(CLOTH, v, [(0, 2, 1)[::s * t]], tint=olive * 0.8)
    m.push(0, 0, 0)
    for s in (-1, 1):
        m.push(s * (w / 2 + 0.012), h * 0.33, 0, s * math.pi / 2)
        write(m, PAINT, ['FIRST AID', 'RELIEF CAMP', 'WATER & RICE'][n % 3], (0, 0, 0), 2.6, 0.42, lin('#e8e2d0') if n % 3 != 1 else lin('#8a2a20'))
        m.pop()
    m.pop()
    m.tube(METAL, [(-w / 2, h - 0.03, 0), (w / 2, h - 0.03, 0)], 0.035, 5, STEEL_COL)
    sd.ball(m, GLOW, 0.07, (0, h - 0.5, 0), sd.shine('#ffe2b0', 3.0), tall=1.3)
    m.tube(PAINT, [(0, h, 0), (0, h - 0.42, 0)], 0.008, 3, IRON)
    m.pop()
    for p in posts:
        m.lathe(METAL, [(0.045, 0), (0.045, p['y'] * 2)], 8, (p['x'], 0, p['z']), I3, STEEL_COL)


def camp(m, data):
    """What people left in the relief camp, against the walls where it stops nobody."""
    for k, (x, z) in enumerate(((-3.2, -10.7), (3.2, -10.7), (9.2, -10.7), (-9.3, -10.7))):
        m.push(x, 0.14, z, 0.05 * k)
        for q in range(3):
            m.box(TIMBER, 0.9, 0.05, 0.1, (0, 0.03, (q - 1) * 0.25), tint=WOOD)
        for q in range(4):
            c = lin(['#b9a27c', '#c8c2b2', '#8fa3ad', '#b48a5a'][(q + k) % 4]) * 0.7
            m.box(PAINT, 0.38, 0.28, 0.3, ((q % 2 - 0.5) * 0.42, 0.2 + (q // 2) * 0.29, 0.03 * q), _turn_y(0.12 * q), c, skip=('-y',), bevel=0.01)
        m.pop()


def walkway(m, deck, rails, posts):
    """Two old steam pipes across the street on steel frames, with a plank walk on them."""
    y, w, long = deck['y'] + deck['h'] / 2, deck['d'], deck['w']
    n = round(long / 1.0)
    for k in range(n):
        r = _rnd(k, 3)
        m.box(METAL, long / n - 0.03, 0.05, w - 0.1, (-long / 2 + (k + 0.5) * long / n, y - 0.025, 0), tint=np.array((0.2, 0.15, 0.12)) * (0.7 + 0.6 * r), skip=('-y',))
    for s in (-1, 1):
        m.box(METAL, long, 0.24, 0.12, (0, y - 0.17, s * (w / 2 - 0.08)), tint=np.array((0.16, 0.10, 0.07)))
        N = 14
        pts = [(-long / 2 + long * k / N, y - 0.62, s * 0.72) for k in range(N + 1)]
        m.tube(PAINT, pts, 0.33, 12, np.array((0.21, 0.19, 0.17)))
        for k in range(9):
            x = -long / 2 + 2 + k * 3.5
            m.lathe(METAL, [(0.42, -0.06), (0.42, 0.06)], 12, (x, y - 0.62, s * 0.72), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]], float).T, np.array((0.16, 0.1, 0.07)))
        m.add(ASH, [(-long / 2 + long * k / 24, y - 0.33 + h, s * 0.72 + q * 0.2) for k in range(25) for q, h in ((-1, -0.03), (0, 0.05 + 0.03 * math.sin(k * 1.7)), (1, -0.03))],
              [(k * 3 + j, k * 3 + j + 1, k * 3 + j + 4, k * 3 + j + 3) for k in range(24) for j in range(2)], smooth=True)
        z = s * (w / 2 - 0.08)
        for k in range(17):
            m.box(METAL, 0.05, 1.0, 0.05, (-long / 2 + 0.03 + (long - 0.06) * k / 16, y + 0.5, z), tint=np.array((0.32, 0.25, 0.08)), skip=('-y',))
        for h in (0.52, 1.0):
            m.tube(METAL, [(-long / 2 + long * k / 8, y + h, z) for k in range(9)], 0.026, 5, np.array((0.36, 0.28, 0.08)))
    field(m, ASH, np.linspace(-long / 2, long / 2, 33), np.linspace(-w / 2 + 0.14, w / 2 - 0.14, 6), lambda X, Z: y + 0.02 + 0.035 * lumps(X, Z, 1.4) + 0.05 * abs(Z) / w - 0.02, (0.97, 0.97, 0.98))
    for p in posts:
        m.box(METAL, 0.22, p['h'], 0.22, (p['x'], p['y'], p['z']), tint=np.array((0.15, 0.10, 0.075)))
        m.box(CONCRETE, 0.55, 0.5, 0.55, (p['x'], 0.2, p['z']), tint=(0.8, 0.79, 0.77), bevel=0.04)
    for x in sorted({p['x'] for p in posts}):
        m.box(METAL, 0.2, 0.24, w, (x, y - 1.08, 0), tint=np.array((0.15, 0.10, 0.075)))
        for a, b in (((x, 1.6, -1.35), (x, y - 1.3, 1.35)), ((x, 1.6, 1.35), (x, y - 1.3, -1.35))):
            m.tube(METAL, [a, b], 0.03, 4, np.array((0.15, 0.10, 0.075)))


def shelter(m, i):
    """The roof of a bus stop, ash on top."""
    y = i['y']
    v = [(x, y + 0.05 + (0.06 if k % 2 else 0), z) for k, x in enumerate(np.linspace(i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, 9)) for z in (i['z'] - i['d'] / 2, i['z'] + i['d'] / 2)]
    m.add(YERO, v, [(k * 2, k * 2 + 1, k * 2 + 3, k * 2 + 2) for k in range(8)], tint=(0.8, 0.7, 0.62), uv=[(p[2] / 2, p[0] / 2) for p in v])
    m.box(METAL, i['w'], 0.08, i['d'], (i['x'], y, i['z']), tint=IRON * 2)
    field(m, ASH, np.linspace(i['x'] - i['w'] / 2 + 0.02, i['x'] + i['w'] / 2 - 0.02, 6), np.linspace(i['z'] - i['d'] / 2 + 0.02, i['z'] + i['d'] / 2 - 0.02, 9),
          lambda X, Z: y + 0.13 + 0.07 * lumps(X, Z, 1.5), (1, 1, 1))
    m.box(PAINT, 0.05, 0.4, 1.9, (i['x'] + i['w'] / 2 + 0.03, y + 0.02, i['z']), tint=lin('#2f5570') * 0.7)
    m.push(i['x'] + i['w'] / 2 + 0.06, y + 0.02, i['z'], math.pi / 2)
    write(m, PAINT, 'BUS STOP', (0, 0, 0), 1.6, 0.24, lin('#e2dccb') * 0.7)
    m.pop()


def pole(m, i, name, near):
    x, z, h = i['x'], i['z'], i['y'] + i['h'] / 2
    m.lathe(TIMBER, [(0.17, -0.02), (0.15, 2.0), (0.11, h)], 9, (x, 0, z), I3, WOOD * 1.5, caps=(False, True))
    mound(m, x, z, 0.75, 0.34, x * 0.1 + z)
    tilt = 0.12 if name != 'crossing-b' else 0.42                                       # an arm that hangs
    m.push(x, h - 0.4, z, _rnd(x, z) * 1.5)
    R = np.array([[math.cos(tilt), -math.sin(tilt), 0], [math.sin(tilt), math.cos(tilt), 0], [0, 0, 1]])
    m.box(TIMBER, 1.9, 0.11, 0.11, (0, 0, 0.12), R, WOOD * 1.3)
    for q in (-0.85, -0.45, 0.45, 0.85):
        m.lathe(PAINT, [(0.05, 0.05), (0.07, 0.1), (0.04, 0.15), (0.06, 0.2), (0.03, 0.25)], 6, R @ np.array((q, 0, 0.12)), R, lin('#6a3a2a'))
    m.lathe(METAL, [(0.24, 0), (0.26, 0.05), (0.26, 0.72), (0.2, 0.8)], 10, (0.42, -1.6, 0), I3, STEEL_COL)
    m.lathe(ASH, [(0.24, 0.79), (0.12, 0.88), (0, 0.9)], 8, (0.42, -1.6, 0), I3, caps=(False, False))
    m.box(METAL, 1.3, 0.05, 0.05, (0.55, -0.9, 0), tint=IRON)                           # the lamp arm
    m.box(PAINT, 0.5, 0.1, 0.2, (1.3, -0.95, 0), tint=lin('#8f9290') * 0.6, bevel=0.03)
    m.pop()
    for n, (px, pz, top) in enumerate(near[:3]):
        if n == 2 or _rnd(x, z, n) > 0.75:                                               # torn off: hangs from the pole to the ground
            d = np.array((px - x, 0, pz - z)) / max(math.hypot(px - x, pz - z), 1)
            m.tube(PAINT, [np.array((x, h - 0.4, z)) + d * 0.2, np.array((x, h * 0.55, z)) + d * 0.7, np.array((x, 0.6, z)) + d * 1.2, np.array((x, 0.05, z)) + d * 2.6], 0.014, 3, IRON * 0.5)
        else:
            for s in (0, 0.25):
                rope(m, (x, h - 0.45 - s, z), (px, min(top - 0.6, 5.9) - s, pz), 0.7 + s, 7, 0.014)


# ------------------------------------------------------------------ props
def p_sandbags(m):
    """Three rows of sandbags, slumped, with ash in the hollows."""
    for row, (n, y) in enumerate(((4, 0.15), (4, 0.41), (3, 0.67), (3, 0.92))):
        for d in ((-0.21, 0.21) if row < 2 else (0.0,)):
            for k in range(n):
                x = (k - (n - 1) / 2) * 0.55 + (0.12 if row == 1 else 0)
                x = np.clip(x, -0.83, 0.83)
                sd.pillow(m, 0.6, 0.29, 0.44, (x, y, d + 0.03 * math.sin(k * 3 + row)), 0.09 * math.sin(k * 5 + row * 2), np.array((0.72, 0.72, 0.68)) * (0.6 + 0.3 * _rnd(k, row, d)))
    for k in range(3):
        mound(m, (k - 1) * 0.6, 0.0, 0.3, 0.05, k, y=1.04 if k == 1 else 1.02, sides=8, squash=0.6)
    for s in (-1, 1):
        mound(m, s * 0.7, s * 0.34, 0.5, 0.2, s + 2, sides=9, squash=0.5)


def p_lava_boulder(m):
    """A block of basalt the volcano threw, still warm in its cracks."""
    stone(m, (0, 0.62, 0), 0.92, 1.7, squash=0.9, tint=(1.15, 1.12, 1.12), detail=3, rough=0.13)
    for k in range(7):
        a = k * 0.95
        stone(m, (math.sin(a) * 0.82, 0.08, math.cos(a) * 0.7), 0.12 + 0.1 * _rnd(k), k * 1.1, detail=1)
    mound(m, 0, 0, 1.05, 0.22, 0.3, sides=14, squash=0.85)
    mound(m, -0.05, 0, 0.5, 0.1, 0.8, y=1.36, sides=9)
    for q, a in enumerate((0.4, 2.6, 4.5)):                                              # glowing cracks, following the rock
        def line(t):
            b = a + 0.22 * math.sin(t * 6 + q) + 0.05 * math.sin(t * 25)
            n = np.array((math.sin(b), -0.35 + 1.0 * t, math.cos(b)))
            return surface_point(n / np.linalg.norm(n), 1.7, 0.92, 0.9, 0.13) * 1.015 + (0, 0.62, 0), np.array((math.cos(b), 0, -math.sin(b)))
        crack(m, line, 0.02, q + 0.2)


def surface_point(n, seed, r, squash, rough):
    """Where a ray from the middle of stone(detail > 0) meets its surface."""
    T = _turn_y(seed)
    q = T.T @ n
    k = 1 + rough * math.sin(q[0] * 3.1 + seed * 5) * math.sin(q[1] * 2.7 + seed * 3) + rough * 0.7 * math.sin(q[2] * 4.3 + seed * 7 + q[0] * 2)
    for j in range(3):
        d = np.array((math.sin(seed * 7 + j * 2.1), 0.5 * math.cos(seed * 3 + j), math.cos(seed * 7 + j * 2.1)))
        d /= np.linalg.norm(d)
        k = min(k, 0.82 / max(q @ d, 0.05))
    return T @ (q * k * r * (1, squash, 1))


def sunk(m, build, scale, down, tilt=0.0):
    """Builds something and leaves out what is below the ground."""
    q = type(m)()
    q.level = getattr(m, 'level', 0)
    S = np.diag(np.asarray(scale, float))
    R = np.array([[1, 0, 0], [0, math.cos(tilt), -math.sin(tilt)], [0, math.sin(tilt), math.cos(tilt)]])
    q.stack[0] = (np.array((0, -down, 0.0)), R @ S)
    build(q)
    for mat, p in q.parts.items():
        V = np.vstack(p.v)
        for nf, nu, nn, nc in (('f3', 'u3', 'n3', 'c3'), ('f4', 'u4', 'n4', 'c4')):
            for f, u, n, c in zip(getattr(p, nf), getattr(p, nu), getattr(p, nn), getattr(p, nc)):
                w = V[f]
                keep = (w[..., 1].max(1) > -0.02) & (np.ptp(w, axis=1).max(1) > 0.004)
                if keep.any():
                    f, w, u, n, c = f[keep], w[keep], u[keep], n[keep], c[keep]
                    k = f.shape[1]
                    n = n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
                    for lst in [(slice(None))]:
                        m.add(mat, w.reshape(-1, 3), [tuple(range(i * k, i * k + k)) for i in range(len(f))], tint=c.reshape(-1, 3), uv=u.reshape(-1, 2), normal=n.reshape(-1, 3))


def dust(build, k=0.55):
    """Everything a builder paints, greyed with ash, most on what faces up."""
    def f(q):
        add = q.add

        def grey(mat, v, faces, at=(0, 0, 0), turn=I3, tint=(1, 1, 1), uv='wall', smooth=False, normal=None):
            if mat in (sv.LACQUER, sv.GLASS, sv.CHROME, PAINT, METAL, RUBBER, DARK):
                t = np.asarray(tint, float)
                t = t * (1 - k) + ASH_COL * (0.75 if mat not in (sv.GLASS, DARK) else 0.35) * k
                mat = PAINT if mat in (sv.LACQUER, sv.CHROME) else mat
                tint = t
            add(mat, v, faces, at, turn, tint, uv, smooth, normal)
        q.add = grey
        build(q)
        del q.add
    return f


def p_buried_car(m):
    """A van up to its windows in ash."""
    sunk(m, dust(lambda q: sv.van(q, '#8f4a36', '#6d3426', 'HILLSIDE SCHOOL'), 0.5), (0.97, 1.0, 0.86), 1.02, 0.03)
    field(m, ASH, np.linspace(-0.72, 0.72, 7), np.linspace(-1.75, 0.55, 10), lambda X, Z: 1.02 + 0.10 * lumps(X, Z, 1.6) + 0.1 * (1 - (X / 0.72) ** 2) - 0.18 * np.clip(abs(Z + 0.6) - 0.85, 0, 1), (1, 1, 1))
    n = 28
    v = []
    for r, y in ((0.80, 0.30), (0.98, 0.17), (1.22, 0.05), (1.5, -0.03)):
        for i in range(n):
            a = i / n * 2 * math.pi
            c, s = math.cos(a), math.sin(a)
            q = 1 + 0.06 * math.sin(5 * a + 1)
            v.append((math.copysign(abs(s) ** 0.55, s) * 1.0 * (r * q if r > 0.9 else r + 0.12), y * (1 + 0.6 * math.sin(3 * a + 0.5)) if y > 0 else y, math.copysign(abs(c) ** 0.55, c) * (2.0 + (r - 0.8) * 0.9)))
    m.add(ASH, v, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(3) for i in range(n)], uv=[(p[0] / 3, p[2] / 3) for p in v], smooth=True)


def p_concrete_block(m):
    """A road barrier with warning stripes, ash along the top."""
    prof = [(0.33, 0.0), (0.33, 0.18), (0.18, 0.42), (0.11, 1.0), (0.09, 1.04)]
    v = [(x, y, s * z) for x in (-1.2, 1.2) for s in (1, -1) for z, y in prof]
    n = len(prof)
    t = np.array((0.95, 0.94, 0.92))
    for s in (0, 1):
        m.add(CONCRETE, v, [(s * n + j, 2 * n + s * n + j, 2 * n + s * n + j + 1, s * n + j + 1)[::1 if s == 0 else -1] for j in range(n - 1)], tint=t)
    for e in (0, 1):
        a = e * 2 * n
        m.add(CONCRETE, v, [(a + j, a + j + 1, a + n + j + 1, a + n + j)[::1 if e else -1] for j in range(n - 1)], tint=t * 0.9)
    m.box(CONCRETE, 2.4, 0.01, 0.18, (0, 1.035, 0), tint=t)
    for s in (-1, 1):
        for k in range(8):
            x = -1.15 + k * 0.29
            f = lambda q, y: (q, y, s * (0.18 - 0.07 * (y - 0.42) / 0.58 + 0.004))
            m.add(PAINT, [f(x, 0.5), f(x + 0.15, 0.5), f(x + 0.27, 0.88), f(x + 0.12, 0.88)], [(0, 1, 2, 3)[::s]], tint=lin('#c99a2e' if k % 2 else '#26241f') * 0.8)
    field(m, ASH, np.linspace(-1.18, 1.18, 9), np.linspace(-0.09, 0.09, 4), lambda X, Z: 1.036 + 0.06 * (1 - (Z / 0.09) ** 2) * (1 - (X / 1.18) ** 6) * (0.7 + 0.4 * lumps(X, Z, 3)), (1, 1, 1))
    for s in (-1, 1):
        mound(m, s * 0.5, s * 0.33, 0.62, 0.2, s + 5, sides=10, squash=0.4)


def p_school_desk(m):
    """The armchair desk of every schoolroom: a seat, a back and a wide writing arm."""
    c = WOOD * 1.7
    legs = [(-0.22, -0.2), (0.2, -0.2), (-0.22, 0.2), (0.2, 0.2)]
    for x, z in legs:
        back = z < 0
        m.tube(METAL, [(x * 1.1, 0, z * 1.15), (x, 0.42, z), (x, 0.8 if back else 0.42, z - 0.04 * back)] if back else [(x * 1.1, 0, z * 1.15), (x, 0.42, z)], 0.013, 6, STEEL_COL * 0.7)
    m.tube(METAL, [(0.2, 0.42, 0.2), (0.22, 0.66, 0.22)], 0.013, 6, STEEL_COL * 0.7)
    for k in range(4):
        m.box(TIMBER, 0.46, 0.022, 0.1, (0, 0.44, -0.17 + k * 0.112), tint=c * (0.8 + 0.3 * _rnd(k)), bevel=0.005)
    for k in range(3):
        m.box(TIMBER, 0.46, 0.075, 0.02, (0, 0.56 + k * 0.1, -0.22), tint=c * (0.8 + 0.3 * _rnd(k, 4)), bevel=0.005)
    P = [(0.12, 0.29), (0.35, 0.29), (0.35, -0.2), (0.24, -0.2), (0.2, 0.02), (0.12, 0.06)]
    for y, s in ((0.70, 1), (0.678, -1)):
        m.add(TIMBER, [(x, y, z) for x, z in P], [tuple(range(6))[::s]], tint=c * 1.1)
    m.add(TIMBER, [(x, y, z) for y in (0.678, 0.70) for x, z in P], [(k, (k + 1) % 6, 6 + (k + 1) % 6, 6 + k) for k in range(6)], tint=c * 0.7)
    for a, b in (((-0.24, 0.15, -0.2), (-0.24, 0.15, 0.2)), ((0.22, 0.15, -0.2), (0.22, 0.15, 0.2))):
        m.tube(METAL, [a, b], 0.01, 5, STEEL_COL * 0.7)
    field(m, ASH, np.linspace(-0.2, 0.2, 5), np.linspace(-0.18, 0.18, 5), lambda X, Z: 0.445 + 0.03 * (1 - (X / 0.2) ** 2) * (1 - (Z / 0.18) ** 2) + 0.008, (1, 1, 1))
    m.box(PAINT, 0.15, 0.02, 0.2, (0.26, 0.712, 0.13), _turn_y(0.3), lin('#8a3a34') * 0.7, skip=('-y',))


def p_water_drum(m):
    """A blue plastic water drum with a tap, a dented lid and a pail on it."""
    c = lin('#2f5f8c') * 0.85
    m.lathe(PAINT, [(0.25, 0.0), (0.28, 0.03), (0.285, 0.2), (0.30, 0.23), (0.30, 0.28), (0.285, 0.31), (0.285, 0.55), (0.30, 0.58), (0.30, 0.63), (0.285, 0.66), (0.28, 0.82), (0.29, 0.84), (0.29, 0.88), (0.26, 0.89)], 20, (0, 0, 0), I3, c, caps=(True, True))
    m.lathe(ASH, [(0.26, 0.885), (0.18, 0.92), (0.07, 0.935), (0.0, 0.937)], 12, (0, 0, 0), I3, caps=(False, False))
    m.tube(METAL, [(0, 0.12, 0.28), (0, 0.12, 0.35), (0, 0.08, 0.36)], 0.014, 6, STEEL_COL * 1.3)
    m.push(0, 0.44, 0.288)
    write(m, PAINT, 'WATER', (0, 0, 0.006), 0.26, 0.09, lin('#e0dccf') * 0.7)
    m.pop()


def p_window_frame(m):
    """A window that fell out of its wall, propped up, most of its panes gone."""
    c = WOOD * 1.8
    for s in (-1, 1):
        m.box(TIMBER, 0.09, 1.4, 0.09, (s * 0.655, 0.7, 0), tint=c, bevel=0.01)
        m.box(TIMBER, 1.4, 0.09, 0.09, (0, 0.7 + s * 0.655, 0), tint=c * 0.9, bevel=0.01)
    for a in (-0.22, 0.22):
        m.box(TIMBER, 0.04, 1.24, 0.05, (a, 0.7, 0), tint=c * 0.8)
        m.box(TIMBER, 1.24, 0.04, 0.05, (0, 0.7 + a, 0), tint=c * 0.8)
    for i in range(3):
        for j in range(3):
            r = _rnd(i, j, 5)
            if r < 0.4:
                continue
            x, y, s = (i - 1) * 0.43, 0.7 + (j - 1) * 0.43, 0.19
            P = [(-s, -s), (s, -s), (s, s), (-s, s)] if r > 0.75 else [(-s, -s), (s, -s), (s * 0.3, s * 0.1), (-s * 0.2, s * 0.8), (-s, s * 0.5)]
            for t in (1, -1):
                m.add(DARK, [(x + a, y + b, 0.004 * t) for a, b in P], [tuple(range(len(P)))[::t]], tint=(0.14, 0.145, 0.145))
    sill(m, -0.68, 0.68, 1.40, -0.045, 0.045, 0.03)
    m.box(TIMBER, 0.05, 0.05, 0.5, (0.4, 0.03, -0.02), tint=c * 0.6)


def p_relief_boxes(m):
    """Cartons and sacks of rice, one split open."""
    for k, (x, y, z, w, h, d, a) in enumerate(((-0.3, 0.22, -0.2, 0.55, 0.42, 0.45, 0.05), (0.3, 0.22, -0.22, 0.55, 0.42, 0.45, -0.08), (-0.28, 0.21, 0.26, 0.5, 0.4, 0.42, 0.12), (0.0, 0.62, -0.2, 0.55, 0.38, 0.45, 0.2), (0.05, 0.87, -0.2, 0.36, 0.16, 0.3, -0.15))):
        m.push(x, y, z, a)
        c = lin(['#a98a5e', '#b3956a', '#9c7e54'][k % 3]) * 0.75
        m.box(PAINT, w, h, d, (0, 0, 0), tint=c, bevel=0.012)
        m.box(PAINT, w + 0.004, 0.004, 0.06, (0, h / 2 + 0.002, 0), tint=lin('#c9b98f') * 0.8)
        if h > 0.3:
            for s in (-1, 1):
                m.push(0, 0, s * (d / 2 + 0.004), 0 if s > 0 else math.pi)
                write(m, PAINT, ['RELIEF GOODS', 'NOODLES', 'CANNED FISH', 'BLANKETS'][k % 4], (0, 0.05, 0), w * 0.8, 0.09, lin('#4a2f22'))
                quad(m, PAINT, -w * 0.36, w * 0.36, -0.12, -0.06, 0, lin('#8a2a20') * 0.8)
                m.pop()
        m.pop()
    sd.pillow(m, 0.56, 0.2, 0.4, (0.32, 0.11, 0.28), 0.3, np.array((1, 0.96, 0.9)) * 0.8)
    mound(m, 0.0, -0.2, 0.26, 0.045, 3, y=0.81, sides=8)


def p_hanging_wire(m):
    """Power lines that have come down on one side."""
    for k in range(3):
        rope(m, (-3, 0.8 - 0.1 * k, (k - 1) * 0.16), (3, 0.78 - 0.08 * k, (k - 1) * 0.16), 0.38 + 0.12 * k, 10, 0.014, tuple(IRON * 0.6))
    m.lathe(PAINT, [(0.05, 0), (0.07, 0.05), (0.04, 0.1), (0.06, 0.15), (0.03, 0.2)], 6, (0.3, 0.28, 0.0), I3, lin('#6a3a2a'))


def p_dead_tree(m):
    tree(m, 4.5, 2.3)
    mound(m, 0, 0, 0.75, 0.24, 0.6, sides=10)


def p_bus(m):
    dust(sv.bus, 0.42)(m)
    field(m, ASH, np.linspace(-0.95, 0.95, 7), np.linspace(-4.7, 4.3, 16), lambda X, Z: 2.985 - 0.05 * X ** 2 + 0.045 * lumps(X, Z, 1.3) - 0.32 * np.clip((abs(X) - 0.68) / 0.27, 0, 1) - 0.25 * np.clip((abs(Z + 0.2) - 3.9) / 0.6, 0, 1), (1, 1, 1))


def p_gas_tank_trailer(m):
    dust(sv.gas_trailer, 0.4)(m)
    n, a = 22, np.linspace(-0.62, 0.62, 8)                                               # a crust along the top that thins out down the sides
    v = []
    for k in range(n + 1):
        z = -3.5 + 7.0 * k / n
        for q in a:
            r = 0.985 + 0.055 + 0.035 * float(lumps(q * 3, z, 1.3)) - 0.12 * (abs(q) / 0.62) ** 3 - 0.10 * max(0, abs(z) - 3.0) * 2
            v.append((r * math.sin(q), 1.92 + r * math.cos(q), z))
    m.add(ASH, v, [(k * 8 + j, (k + 1) * 8 + j, (k + 1) * 8 + j + 1, k * 8 + j + 1) for k in range(n) for j in range(7)], smooth=True)


PROPS = {
    'sandbags': ('solid', p_sandbags),
    'lava_boulder': ('solid', p_lava_boulder),
    'buried_car': ('solid', p_buried_car),
    'concrete_block': ('solid', p_concrete_block),
    'school_desk': ('breaks', p_school_desk),
    'water_drum': ('breaks', p_water_drum),
    'window_frame': ('breaks', p_window_frame),
    'relief_boxes': ('breaks', p_relief_boxes),
    'hanging_wire': ('hangs', p_hanging_wire),
    'dead_tree': ('plant', p_dead_tree),
    'bus': ('explodes', p_bus),
    'gas_tank_trailer': ('explodes', p_gas_tank_trailer),
}
# The jeepney is the one the game already has: vehicles/jeepney.glb.


def prop(name, location=(0, 0, 0), turn=0.0):
    if name == 'jeepney':
        o = sd._jeepney()
    else:
        m = AboModel()
        PROPS[name][1](m)
        o = m.objects(name)
        o['triangles'] = m.triangles()
    o.location, o.rotation_euler = location, (0, 0, turn)
    return o


# ------------------------------------------------------------------ a whole block
CRACKS = {'straight-a': [(0.4, -2.0, 0.2, 7.0)], 'straight-b': [(-1.0, 1.0, 0.1, 13.0), (1.8, -7.5, 0.5, 5.0)], 'corner-a': [(1.0, 0.5, 0.8, 5.0)], 'corner-b': [(-1.5, 2.0, -0.7, 5.5)], 'tee-a': [(-0.6, 5.0, 0.2, 6.0)],
          'tee-b': [(0.5, 0.0, 0.7, 8.5), (-1.0, 9.0, 0.1, 4.0)], 'crossing-a': [(0.0, 0.5, 0.9, 6.0)], 'crossing-b': [(1.5, -1.0, -0.6, 6.5)], 'plaza': [(3.2, 1.6, 1.3, 6.0)], 'high': [(-0.5, 7.0, 0.1, 6.0)],
          'landmark': [(-16.0, -5.0, 0.15, 7.0), (-17.5, 9.0, 0.5, 5.0), (19.0, 8.0, 0.4, 5.0)], 'dense-c': [(0.0, 0.0, 0.8, 3.0)]}


def lights(data):
    """The glow over cracks and lava, and a few bulbs that still burn. Power is in candela. build_kit.py asks for them."""
    red, warm = [1.0, 0.36, 0.10], [1.0, 0.68, 0.36]
    if data['role'] == 'edge':
        return []
    out = [dict(x=x, y=0.9, z=z, color=red, power=30 + 3 * long, reach=13) for x, z, _, long in CRACKS.get(data['name'], [])]
    if data['name'] == 'landmark':
        out += [dict(x=26.6, y=3.0, z=z, color=red, power=80, reach=18) for z in (-9, 9)]
        out.append(dict(x=3.0, y=20.0, z=0, color=red, power=40, reach=16))
    if data['name'] == 'base':
        out += [dict(x=x, y=3.4, z=-7, color=warm, power=42, reach=13) for x in (-6.4, 6.4)] + [dict(x=0, y=3.2, z=8.5, color=warm, power=30, reach=12)]
    if data['role'] == 'dense':
        out += [dict(x=x, y=3.0, z=z, color=warm, power=30, reach=12) for x, z in ((-1.5, -9.0), (1.5, 9.0))]
    return out


def bulb(m, l):
    """A bare bulb under a tin shade, where a warm light needs a source."""
    m.lathe(METAL, [(0.17, 0.08), (0.04, 0.16), (0.03, 0.22)], 8, (l['x'], l['y'], l['z']), I3, STEEL_COL, caps=(False, True))
    sd.ball(m, GLOW, 0.055, (l['x'], l['y'] + 0.06, l['z']), sd.shine('#ffe2b0', 3.0), tall=1.3)


def block(data, name=None, props=True, floor=True, far=False, detail=True, lean=False):
    name = name or data.get('name', 'Block')
    plan = data.get('name', name)
    m = AboModel()
    m.reach = (data['size'][0] / 2, data['size'][1] / 2)
    items = [i for i in data['items'] if i['w'] < 80]
    if data.get('role') == 'edge':
        slope(m, data)
    else:
        homes, rest, k = [], [], 0
        while k < len(items):
            i, n = items[k], items[k + 1] if k + 1 < len(items) else None
            if i['material'] == PLASTER and min(i['w'], i['d']) > 3 and i['y'] - i['h'] / 2 < 0.5:
                top = n and abs(n['x'] - i['x']) < 0.02 and abs(n['z'] - i['z']) < 0.02 and n['y'] > i['y']
                homes.append((i, n if top else None))
                k += 1 + bool(top)
            else:
                rest.append(i)
                k += 1
        boxes = [{**b, 'y': b['y'], 'h': b['h']} for b, _ in homes]
        for b, r in homes:
            house(m, b, r, boxes, round(_rnd(b['x'], b['z'], 1.7), 4), plan)
        stones, domes, tents, steel, plates = [], [], [], [], []
        for i in rest:
            mat = i['material']
            if mat == ASH and i['shape'] == 'box':
                road(m, i, i['y'] > 0, data)
            elif mat == ASH and i['shape'] == 'cylinder':
                stones.append(i)
            elif mat == ASH and i['shape'] == 'dome' and i['y'] < 1:
                domes.append(i)
            elif mat == 'tent':
                tents.append(i)
            elif mat == 'steel':
                (steel if i['shape'] == 'cylinder' else plates).append(i)
            elif mat == 'timber':
                near = sorted([(b['x'] - math.copysign(b['w'] / 2, b['x'] - i['x']) if abs(b['x'] - i['x']) > b['w'] / 2 else i['x'], b['z'] - math.copysign(b['d'] / 2, b['z'] - i['z']) if abs(b['z'] - i['z']) > b['d'] / 2 else i['z'], b['y'] + b['h'] / 2) for b, _ in homes],
                              key=lambda q: math.hypot(q[0] - i['x'], q[1] - i['z']))
                pole(m, i, plan, near)
            elif mat == PLASTER:                                                          # a garden wall, or rooms over an alley
                thin = min(i['w'], i['d']) < 1.5
                for q in range(4):
                    F = Face({**i, 'y': i['y'], 'h': i['h']}, q, (999, 999), boxes)
                    m.push(*F.at, F.yaw)
                    y0, y1 = i['y'] - i['h'] / 2, i['y'] + i['h'] / 2
                    holes = [] if thin or F.w < 4 or not F.clear(-0.6, 0.6, y0 + 1, y0 + 2) else [(round(x - 0.6, 3), round(x + 0.6, 3), round(y0 + 1.0, 3), round(y0 + 2.2, 3), 'louvre') for x in np.linspace(-F.w / 2 + 1.4, F.w / 2 - 1.4, max(2, round(F.w / 2.6)))]
                    wall(m, F, y0, y1, np.array((0.95, 0.94, 0.9)), holes, 0.2 + q, burnt=0.1)
                    for n, h in enumerate(holes):
                        opening(m, h, 0.7 + q + n)
                    if thin and F.w > 3:
                        skirt(m, F, q, 0.55)
                        write(m, PAINT, 'RELIEF CAMP' if F.w > 5 else 'WATER', (0, 2.2, 0.008), F.w * 0.7, 0.55, lin('#8a2a20') * 0.75)
                    m.pop()
                if thin:
                    m.box(CONCRETE, i['w'] + 0.12, 0.12, i['d'] + 0.12, (i['x'], i['y'] + i['h'] / 2, i['z']), tint=(0.8, 0.79, 0.77))
                    field(m, ASH, np.linspace(i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, max(4, round(i['w']))), np.linspace(i['z'] - i['d'] / 2, i['z'] + i['d'] / 2, 4), lambda X, Z: i['y'] + i['h'] / 2 + 0.09 + 0.05 * lumps(X, Z, 1.8), (1, 1, 1))
                else:
                    y = i['y'] - i['h'] / 2
                    m.box(CONCRETE, i['w'] + 0.1, 0.24, i['d'] + 0.1, (i['x'], y + 0.05, i['z']), tint=(0.62, 0.61, 0.6))
                    flat_roof(m, i, i['y'] + i['h'] / 2 - 0.02, None, 0.4, False)
        if stones:
            hill(m, stones)
            tower(m, [i for i in rest if i['material'] == 'stone'])
        for i in rest:
            if i['material'] == LAVA:
                levee(m, next(q for q in rest if q['material'] == ROCK), i)
        for i in domes:
            s = _rnd(i['x'], i['z'])
            mound(m, i['x'], i['z'], 1.5, 0.3 + 0.55 * i['h'] * (0.6 + 0.4 * s), s, sides=14, y=0.02)
            for q in range(3):
                a = s * 9 + q * 2
                stone(m, (i['x'] + math.sin(a) * 1.0, 0.16, i['z'] + math.cos(a) * 1.0), 0.12 + 0.14 * _rnd(q, s), a)
        if tents:
            roofs = [t for t in tents if t['shape'] != 'box']
            for n, t in enumerate(roofs):
                tent(m, t, None, [p for p in steel if abs(p['x'] - t['x']) < t['w'] / 2 + 0.1 and abs(p['z'] - t['z']) < t['d'] / 2 + 0.1], n)
            camp(m, data)
        elif plan == 'high':
            deck = next(p for p in plates if p['w'] > 20 and p['d'] > 1)
            walkway(m, deck, None, steel)
        else:
            for p in plates:
                shelter(m, p)
            for p in steel:
                m.box(METAL, 0.1, p['h'], 0.1, (p['x'], p['y'], p['z']), tint=STEEL_COL * 0.6)
        for n, (x, z, yaw, long) in enumerate(CRACKS.get(plan, [])):
            fissure(m, x, z, yaw, long, 0.3 + n + x * 0.1)
        for l in lights(data):
            if l['color'][1] > 0.5 and data['role'] == 'dense':
                bulb(m, l)
                rope(m, (-2.2, l['y'] + 0.5, l['z']), (2.2, l['y'] + 0.55, l['z']), 0.3, 6, 0.012)
        litter(m, data)
    root = m.objects(name)
    root['triangles'] = m.triangles()
    if props:
        q = AboModel()
        for p in data.get('props', []) + [dict(v, id=v['kind']) for v in data.get('vehicles', [])]:
            if p['id'] in PROPS:
                q.push(p['x'], p['y'], p['z'], p['yaw'])
                PROPS[p['id']][1](q)
                q.pop()
            elif p['id'] == 'jeepney':
                o = sd._jeepney()
                o.parent, o.location, o.rotation_euler = root, (p['x'], -p['z'], p['y']), (0, 0, p['yaw'])
        if q.parts:
            q.objects(f'{name} props', root)
    return root


def horizon(m, k):
    """The plain, its hills and the volcano to the north-north-east: a steep cone with lava on its flanks and a cloud over the crater."""
    n = (120, 60, 30)[k]
    a = np.arange(n) / n * 2 * math.pi
    rings = [(88, -0.15), (170, -0.6), (320, 0.0), (470, 0.3), (640, 0.6), (900, 0.75), (1050, 0.0)]
    top = 30 + 12 * np.sin(3 * a + 0.6) + 8 * np.sin(7 * a + 2.1) + 5 * np.sin(17 * a + 1.0)
    v, c = [], []
    for j, (r, up) in enumerate(rings):
        for i in range(n):
            rr = r / max(abs(math.cos(a[i])), abs(math.sin(a[i]))) if j == 0 else r * (1 + 0.06 * math.sin(5 * a[i] + j) * (j > 1))
            v.append((math.sin(a[i]) * rr, up * top[i] if up > 0 else up, math.cos(a[i]) * rr))
            c.append(np.array((0.15, 0.14, 0.13)) * (0.75 + 0.35 * _rnd(i, j, 3)) * (0.75 if up > 0 else 1))
    m.add(si.TOWER, v, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)[::-1] for j in range(len(rings) - 1) for i in range(n)], tint=np.array(c), smooth=True)
    g = np.random.default_rng(4)                                                         # ruined houses and burnt palms on the plain
    if k < 2:
        for q in range(70 if k == 0 else 35):
            t, r = g.uniform(0, 2 * math.pi), g.uniform(104, 230)
            r /= max(abs(math.cos(t)), abs(math.sin(t)))
            x, z = math.sin(t) * r, math.cos(t) * r
            if q % 3:
                w, h, d = g.uniform(6, 10), g.uniform(2.5, 5.5), g.uniform(6, 9)
                m.push(x, -0.6, z, g.uniform(0, 3))
                m.box(si.TOWER, w, h, d, (0, h / 2, 0), tint=np.array((0.16, 0.145, 0.13)) * g.uniform(0.6, 1.1), skip=('-y',))
                m.add(si.TOWER, [(-w / 2 - 0.4, h, -d / 2 - 0.4), (w / 2 + 0.4, h, -d / 2 - 0.4), (w / 2 + 0.4, h, d / 2 + 0.4), (-w / 2 - 0.4, h, d / 2 + 0.4), (-w / 2, h + 1.8, 0), (w / 2, h + 1.8, 0)], [(1, 0, 4, 5), (3, 2, 5, 4), (0, 3, 4), (2, 1, 5)], tint=np.array((0.2, 0.185, 0.17)))
                m.pop()
            else:
                h = g.uniform(7, 12)
                m.tube(si.TOWER, [(x, -1, z), (x + 0.5, h * 0.6, z), (x + 1.5, h, z + 0.5)], 0.22, 4, (0.05, 0.045, 0.04))
    # the volcano
    b = math.radians(20)
    cx, cz, s, R, H = math.sin(b) * 760, -math.cos(b) * 760, (56, 32, 18)[k], 470, 330
    prof = [(1.0, -0.02), (0.8, 0.055), (0.62, 0.14), (0.46, 0.26), (0.33, 0.40), (0.22, 0.58), (0.13, 0.78), (0.075, 0.93), (0.055, 1.0), (0.03, 0.965), (0.0, 0.95)]
    v, c = [], []
    for j, (r, y) in enumerate(prof):
        for i in range(s):
            t = i / s * 2 * math.pi
            gully = (0.5 + 0.5 * math.sin(11 * t + 1.5 * math.sin(3 * t + j * 0.3))) * (1 if i % 2 else 0.75)
            q = r * (1 - 0.10 * gully * (0.15 < y < 0.97))
            v.append((cx + math.sin(t) * q * R, y * H * (1 + 0.03 * math.sin(2 * t + 1) * (y > 0.9)), cz + math.cos(t) * q * R))
            c.append(np.array((0.115, 0.105, 0.10)) * (1.15 - 0.6 * gully) * (1.0 + 0.5 * (y > 0.6)))
    m.add(si.TOWER, v, [(j * s + i, j * s + (i + 1) % s, (j + 1) * s + (i + 1) % s, (j + 1) * s + i) for j in range(len(prof) - 1) for i in range(s)], tint=np.array(c), smooth=True)
    m.lathe(LAVA, [(0.056 * R, 0.985 * H), (0.03 * R, 0.972 * H), (0, 0.97 * H)][::-1], 16, (cx, 0.03 * H, cz), I3, (1.0, 0.34, 0.05), caps=(False, False))
    toward = math.atan2(-cx, -cz)
    for q, (t0, low, w) in enumerate(((toward + 0.05, 0.16, 6), (toward - 0.55, 0.40, 3.5), (toward + 0.62, 0.52, 3), (toward + 0.26, 0.58, 2.5))):
        P, C, N = [], [], 26
        for e in range(N + 1):
            u = e / N
            y = 1.0 - (1.0 - low) * u
            r = np.interp(y, [p[1] for p in prof[:9]], [p[0] for p in prof[:9]]) * R
            t = t0 + 0.05 * math.sin(u * 9 + q * 2) * (0.4 + u)
            p = np.array((cx + math.sin(t) * r, y * H + 1.5, cz + math.cos(t) * r)) + np.array((math.sin(t), 0.5, math.cos(t))) * 2.5
            side = np.array((math.cos(t), 0, -math.sin(t))) * w * (0.3 + 0.7 * math.sin(math.pi * min(1, 0.25 + u * 0.75))) * (0.45 + 0.9 * _rnd(q, e))
            P += [p - side / 2, p + side / 2]
            C += [np.array((1.0, 0.27 - 0.14 * u, 0.03)) * (1 - 0.85 * u) * (0.35 + 0.65 * _rnd(e, q, 4))] * 2
        m.add(LAVA, P, [(e * 2, e * 2 + 2, e * 2 + 3, e * 2 + 1)[::-1] for e in range(N)], tint=np.array(C))
        m.add(LAVA, P, [(e * 2, e * 2 + 2, e * 2 + 3, e * 2 + 1) for e in range(N)], tint=np.array(C))
    # its cloud, leaning with the wind
    V, F = ball(2 if k == 0 else 1)
    for q in range(24 if k == 0 else 14):
        u = q / (24 if k == 0 else 14)
        r = 20 + 95 * u ** 0.8
        at = np.array((cx + 210 * u ** 1.5 + 34 * math.sin(q * 2.4) * u, H * 1.02 + 330 * u ** 0.75, cz + 30 * math.cos(q * 1.9) * u))
        w = V * (r * (1 + 0.16 * np.sin(V[:, 0] * 4 + q) * np.sin(V[:, 1] * 5 + q * 2) + 0.09 * np.sin(V[:, 2] * 9 + q)))[:, None] * (1, 0.85, 1)
        shade = 0.045 + 0.09 * np.clip(0.5 + 0.5 * V[:, 1], 0, 1)
        fire = np.clip(-V[:, 1], 0, 1) * max(0, 1 - u * 3.2)
        m.add(si.TOWER, w, F, at, tint=np.stack([shade + fire * 0.5, shade * 0.93 + fire * 0.13, shade * 0.88 + fire * 0.03], 1), smooth=True)


def ball(detail):
    if _ico is None:
        stone(sd.DivisoriaModel(), (0, 0, 0), 1, 0)
    return _ico[detail]


# ------------------------------------------------------------------ rendering & export CLI: the same sheets as Divisoria's, for this place
def _shared():
    """Runs Divisoria's sheet makers on this module."""
    for k in ('block', 'prop', 'lights'):
        setattr(sd, k, globals()[k])
    return sd


# ------------------------------------------------------------------ for stage_sheets.py
MODEL = 'AboModel'
GROUND = ASH
SHARE = (1.0, 0.33, 0.14)               # of the triangles of a block, near to far: ash packs badly, so the middle level is leaner than elsewhere
SHEET = dict(
    title='ABO', under='Two times of day under the volcano: grey noon with ash falling, and a night lit by the lava.',
    times=dict(ash_noon='A high, dull sun, ash in the air, no colour left', glowing_night='The mountain lights the clouds; lamps at 0.7'),
    layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32), ('crossing-b', -16, 64)],
    views=dict(wide=((-46, -54, 30), (0, 6, 5), 28), street=((-17.5, -22, 1.8), (-7, 14, 6.0), 22), volcano=((-13, 2, 1.8), (-1, 40, 9.5), 24)),
    close_time='ash_noon', close=[
        ('A crack in the road that still glows', (-12.5, 27, 1.5), (-15.8, 33, 0.0), 32), ('Shopfronts, soot and ash on the sills', (-13.5, 30, 1.9), (-24, 36, 3.4), 28), ('The buried watch tower', (-13, -9, 1.7), (2, 3, 6.0), 30)],
)
