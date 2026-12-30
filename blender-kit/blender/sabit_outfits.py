"""Local outfits for the three fighters. Only materials change: bodies, helmets and joints stay as they are.

    import sabit_outfits as so
    so.dress(so.sculpt('enforcer'), 'intramuros')                       # its own colour
    so.dress(so.sculpt('raider'), 'intramuros', team='eagles')          # or 'crocs', or any '#rrggbb'

    import sabit_loot as sl
    so.dress(sl.fighter('marksman'), 'intramuros', team='crocs')        # a rigged one: the pattern follows the cloth

Intramuros
    enforcer  Gate guard. Blue and white striped cotton under painted iron, with a band of floor tiles.
    marksman  Roof lookout. A waxed rain cape patterned like weathered roof tiles, and a checked scarf.
    raider    Wall runner. Shell-window plates over an indigo suit with white drawn-thread embroidery.
"""
import os

import bpy
import numpy as np

import sabit_fighters as sf
from sabit_kit import _material, lin

HERE = os.path.dirname(os.path.abspath(__file__))
PATTERNS = os.path.join(HERE, '..', 'textures', 'outfit_patterns')
TEAMS = {'eagles': '#22a3a0', 'crocs': '#e8711a'}                       # the same as in src/game/Match.ts
OWN = {'enforcer': '#c4491d', 'marksman': '#b9302a', 'raider': '#6d35c0'}
SH, EL, WR = (.192, .01, 1.455), (.337, .03, 1.215), (.455, -.02, .985)
HP, KN, AN = (.095, 0, .95), (.112, -.012, .515), (.125, .022, .105)
ARM = 'Pauldron|Bracer|Elbow|Glove|Knuckle'
LEG = 'Trousers|Knee|Shin|Thigh|Boot|Sole|Leg Strap'


def sculpt(kind, location=(0, 0, 0)):
    """The unrigged fighter from sabit_fighters.blend. Returns its root."""
    with bpy.data.libraries.load(os.path.join(HERE, 'sabit_fighters.blend'), link=False) as (src, dst):
        dst.collections = [kind.title()]
    col = dst.collections[0]
    bpy.context.scene.collection.children.link(col)
    top = next(o for o in col.objects if o.type == 'EMPTY')
    top.location = location
    return top


# ------------------------------------------------------------------ where a point is on the body
def _along(p, chain):
    """Nearest place on a chain of points: metres along it, and the offset from it."""
    best, s0 = None, 0.0
    for a, b in zip(chain, chain[1:]):
        a, b = np.array(a, float), np.array(b, float)
        d = b - a
        L = np.linalg.norm(d)
        t = (p - a) @ d / L ** 2
        t = np.clip(t, -9 if a is chain[0] or s0 == 0 else 0, 9 if b[2] == chain[-1][2] else 1)
        off = p - a - t[:, None] * d
        k = np.linalg.norm(off, axis=1)
        if best is None:
            best = [k, s0 + t * L, off]
        else:
            q = k < best[0]
            best = [np.where(q, k, best[0]), np.where(q, s0 + t * L, best[1]), np.where(q[:, None], off, best[2])]
        s0 += L
    return best[1], best[2]


def _measure(o, part):
    """Stores the rest position, and for each point its place around and along the limb it belongs to."""
    import re
    me = o.data
    if 'rest' in me.attributes:
        return
    n = len(me.vertices)
    p = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', p)
    p = p.reshape(-1, 3).astype(float)
    side = np.where(p[:, 0] >= 0, 1.0, -1.0)
    m = p * np.stack([side, np.ones(n), np.ones(n)], 1)                  # both limbs measured on the left one
    limb = np.zeros((n, 3))
    limb[:, 0], limb[:, 1], limb[:, 2] = p[:, 0], p[:, 1] - 0.012, p[:, 2]
    size = np.full(n, 0.16)
    if re.search('Helmet|Mask|Balaclava|Cowl|Scarf|Ear|Visor|Scope|Neck', part):
        size[:] = 0.115
    for pat, chain, r in ((ARM + '|Jacket', (SH, EL, WR), 0.052), (LEG, (HP, KN, AN), 0.075)):
        if re.search(pat, part):
            s, off = _along(m, chain)
            use = np.ones(n, bool)
            if part == 'Jacket':
                use = m[:, 0] > 0.175 + 0.30 * np.clip(1.47 - m[:, 2], 0, 0.09)
            if part == 'Trousers':
                use = m[:, 2] < 0.90
            limb[use] = np.stack([off[:, 0], off[:, 1], s], 1)[use]
            size[use] = r
    hem = np.zeros(n)
    if part in ('Poncho', 'Cowl'):                                        # how far above its own lower edge
        a = np.arctan2(p[:, 0], -p[:, 1] + 0.01)
        k = ((a / (2 * np.pi) + 0.5) * 120).astype(int) % 120
        low = np.array([p[k == j, 2].min() if (k == j).any() else np.nan for j in range(120)])
        ok = ~np.isnan(low)
        low = np.interp(np.arange(120), np.nonzero(ok)[0], low[ok])
        pad = np.concatenate([low[-6:], low, low[:6]])
        low = np.convolve(pad, np.ones(5) / 5, 'same')[6:-6]
        f = (a / (2 * np.pi) + 0.5) * 120 - 0.5
        hem = (p[:, 2] - np.interp(f, np.arange(-1, 121), np.concatenate([low[-1:], low, low[:1]]))) * 1.12
    for name, data in (('rest', p), ('limb', limb)):
        me.attributes.new(name, 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', data.astype(np.float32).ravel())
    for name, data in (('girth', size), ('hem', hem)):
        me.attributes.new(name, 'FLOAT', 'POINT').data.foreach_set('value', data.astype(np.float32))


# ------------------------------------------------------------------ building blocks
class Cloth:
    """One material being built: a colour, a roughness, a metalness and a height that patterns are laid onto."""

    def __init__(self, name, base, rough, team):
        self.mat, self.g, self.b, _ = _material(name)
        g = self.g
        self.p = sf._pos(g)
        self.x, self.y, self.z = g.split(self.p)
        a = lambda n, out: g.node('ShaderNodeAttribute', {'attribute_name': n}).outputs[out]
        px, py, self.s = g.split(a('limb', 'Vector'))
        self.turn = g.m('ARCTAN2', px, g.m('MULTIPLY', py, -1.0))         # 0 at the front, radians
        self.girth, self.hem = a('girth', 'Fac'), a('hem', 'Fac')
        t = g.node('ShaderNodeRGB')
        t.name = t.label = 'Team colour'
        t.outputs[0].default_value = lin(team)
        self.team = t.outputs[0]
        self.c = self.col(base)
        self.r, self.m, self.h = rough, 0.0, 0.0

    def col(self, c):
        return self.team if c == 'team' else lin(c)

    def lay(self, c, f, rough=None, lift=0.0, metal=None):
        """Covers what is there with a colour, where f is 1."""
        g = self.g
        self.c = g.mix(self.c, self.col(c) if isinstance(c, str) else c, f)
        if rough is not None:
            self.r = g.m('ADD', g.m('MULTIPLY', self.r, g.m('SUBTRACT', 1.0, f)), g.m('MULTIPLY', f, rough))
        if metal is not None or not isinstance(self.m, float):
            self.m = g.m('ADD', g.m('MULTIPLY', self.m, g.m('SUBTRACT', 1.0, f)), g.m('MULTIPLY', f, metal or 0.0))
        if lift:
            self.h = g.m('MULTIPLY_ADD', f, lift, self.h)

    def shade(self, k, f):
        self.c = self.g.mix(self.c, (k, k, k, 1), f, 'MULTIPLY')

    def between(self, v, a, b, soft=0.0012):
        g = self.g
        return g.m('MULTIPLY', g.smooth(v, a - soft, a + soft), g.smooth(v, b + soft, b - soft))

    def stripes(self, v, period, width, soft=0.12):
        """1 on a stripe, 0 between. v and period in the same unit; width is a share of the period."""
        g = self.g
        q = g.m('ABSOLUTE', g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', v, period)), 0.5))
        return g.smooth(q, width / 2 + soft / 2, max(width / 2 - soft / 2, 0))

    def around(self, count):
        """Runs from 0 to a whole number once round the limb, so a pattern meets itself."""
        return self.g.m('MULTIPLY', self.turn, count / (2 * np.pi))

    def flat(self):
        """Two directions in metres on the nearest side of a box shape."""
        g = self.g
        nx, ny, nz = g.split(g.node('ShaderNodeTexCoord').outputs['Normal'])
        side = g.m('GREATER_THAN', g.m('ABSOLUTE', nx), 0.68)
        top = g.m('GREATER_THAN', g.m('ABSOLUTE', nz), 0.72)
        pick = lambda f, a, b: g.m('ADD', g.m('MULTIPLY', f, a), g.m('MULTIPLY', g.m('SUBTRACT', 1.0, f), b))
        return pick(side, self.y, self.x), pick(top, self.y, self.z)

    def pattern(self, name, u, v):
        """A pattern image, by repeats. Red and green are masks, blue is height."""
        path = os.path.normpath(os.path.join(PATTERNS, f'{name}.png'))
        img = next((i for i in bpy.data.images if i.filepath and os.path.normpath(bpy.path.abspath(i.filepath)) == path), None) or bpy.data.images.load(path)
        img.colorspace_settings.name = 'Non-Color'
        return self.g.split(self.g.node('ShaderNodeTexImage', {'image': img, 'interpolation': 'Cubic'}, Vector=self.g.xyz(u, v)).outputs[0])

    def weave(self, thread=1500.0, amount=0.35):
        g = self.g
        a = g.m('SINE', g.m('MULTIPLY', g.m('ADD', self.x, self.y), thread * 2.2))
        b = g.m('SINE', g.m('MULTIPLY', self.z, thread * 2.2))
        w = g.m('MULTIPLY_ADD', g.m('MULTIPLY', a, b), 0.5, 0.5)
        self.c = g.mix(self.c, g.mix((0.76, 0.76, 0.76, 1), (1, 1, 1, 1), w), 1.0, 'MULTIPLY')
        self.h = g.m('MULTIPLY_ADD', w, amount, self.h)

    def folds(self):
        """Sun on the raised creases, dirt in the deep ones."""
        g = self.g
        pt = g.node('ShaderNodeNewGeometry').outputs['Pointiness']
        self.c = g.mix(self.c, (1, 0.97, 0.9, 1), g.m('MULTIPLY', g.smooth(pt, 0.53, 0.66), 0.22))
        self.shade(0.45, g.smooth(pt, 0.49, 0.44))

    def chip(self, amount=1.0, under='#3a3b3c'):
        """Paint gone from the edges, down to dark iron."""
        g = self.g
        fine, broad = g.noise(self.p, 130.0, 6.0, 0.65), g.noise(self.p, 11.0, 8.0, 0.68)
        f = g.smooth(g.m('ADD', g.m('MULTIPLY', sf._edge(g), 0.72 * amount), g.m('MULTIPLY_ADD', broad, 0.62, g.m('MULTIPLY', fine, 0.25))), 0.525, 0.55)
        rust = g.smooth(g.noise(self.p, 26.0, 5.0), 0.50, 0.62)
        self.lay(g.mix(g.mix(lin(under), lin('#74736f'), fine), lin('#6b3f26'), g.m('MULTIPLY', rust, 0.75)), f, 0.52, -0.6, 0.0)
        self.m = g.m('ADD', self.m, g.m('MULTIPLY', g.m('MULTIPLY', f, 0.9), g.m('SUBTRACT', 1.0, rust)))

    def weather(self, lime=0.55, mud=0.6):
        """Lime dust off the walls in rain streaks, and street dirt towards the boots."""
        g = self.g
        d = sf._dirt(g, self.p)
        low = g.smooth(self.z, 0.62, 0.05)
        self.lay(g.mix(lin('#b9ad95'), lin('#6d5c47'), low), g.m('MULTIPLY', d, g.mix((lime,) * 3 + (1,), (mud,) * 3 + (1,), low)), 0.9)

    def grime(self, amount=0.45):
        """Sweat and soot in broad uneven patches."""
        g = self.g
        self.c = g.mix(self.c, lin('#4d4335'), g.m('MULTIPLY', g.smooth(g.noise(self.p, 5.5, 7.0, 0.65), 0.46, 0.68), amount))

    def done(self, bump=0.0007, strength=0.8, sheen=0.0, coat=0.0):
        g, b = self.g, self.b
        for k, v in (('Base Color', self.c), ('Roughness', self.r), ('Metallic', self.m), ('Sheen Weight', sheen), ('Sheen Roughness', 0.45), ('Coat Weight', coat), ('Coat Roughness', 0.25)):
            g.feed(b, k, v)
        if isinstance(self.h, bpy.types.NodeSocket):
            g.feed(b, 'Normal', g.node('ShaderNodeBump', Height=self.h, Distance=bump, Strength=strength).outputs[0])
        return self.mat


def _tiles(k, u, v0, v1, v, ground='#d8cdb4', ink='#33566b', repeat=None, team=False):
    """A band of patterned floor tiles between two lines, with a border."""
    g = k.g
    size = v1 - v0
    row = k.between(v, v0, v1)
    a, b, h = k.pattern('floor_tile', repeat if repeat is not None else g.m('DIVIDE', u, size), g.m('DIVIDE', g.m('SUBTRACT', v, v0), size))
    k.lay(ground, row, 0.42, 0.5)
    k.lay('team' if team else ink, g.m('MULTIPLY', row, a), 0.42)
    k.lay('#9a4f34', g.m('MULTIPLY', row, b), 0.42)
    k.shade(0.35, g.m('MULTIPLY', row, g.smooth(h, 0.25, 0.05)))
    k.h = g.m('MULTIPLY_ADD', g.m('MULTIPLY', row, h), 0.8, k.h)
    for e in (v0, v1):
        k.lay('#2b2a28', k.between(v, e - 0.0022, e + 0.0022, 0.0006), 0.5, -0.4)


def _armband(k):
    """The same on all three: a sash in the team's colour round the upper arm, edged in cream."""
    g = k.g
    arm = g.m('LESS_THAN', k.girth, 0.06)
    k.lay('#e3d9c0', g.m('MULTIPLY', arm, k.between(k.s, 0.108, 0.182)), 0.85, 0.7)
    k.lay('team', g.m('MULTIPLY', arm, k.between(k.s, 0.117, 0.173)), 0.85)


def _piping(k, wide=0.011):
    """A stripe in the team's colour down the outside of each leg."""
    g = k.g
    leg = g.m('GREATER_THAN', g.m('LESS_THAN', g.m('ABSOLUTE', g.m('SUBTRACT', k.girth, 0.075)), 0.01), 0.5)
    out = g.m('ABSOLUTE', g.m('SUBTRACT', g.m('ABSOLUTE', k.turn), np.pi / 2 + 0.25))
    out = g.m('MULTIPLY', out, 0.075)
    away = g.m('GREATER_THAN', g.m('MULTIPLY', k.turn, k.x), 0.0)
    f = g.m('MULTIPLY', leg, away)
    k.lay('#e3d9c0', g.m('MULTIPLY', f, g.smooth(out, wide + 0.005, wide + 0.0035)), 0.85)
    k.lay('team', g.m('MULTIPLY', f, g.smooth(out, wide + 0.001, wide - 0.001)), 0.85, 0.3)


# ------------------------------------------------------------------ Intramuros
def _intramuros(kind, team):
    t = f'{kind.title()} Intramuros'
    out = {}

    def make(slot, base, rough):
        return Cloth(f'{t} {slot}', base, rough, team)

    # shared pieces: hemp webbing, brown leather, woven bag, dark iron
    k = make('Webbing', '#6f6047', 0.85)
    k.lay('#4b3f2f', k.stripes(k.flat()[1], 0.0045, 0.45, 0.3))
    k.weave(620.0)
    k.folds()
    k.weather(0.35)
    out['Webbing'] = k.done(sheen=0.15)
    k = make('Leather', '#4a3020', 0.52)
    k.lay('#6b4a31', k.g.smooth(k.g.noise(k.p, 24.0, 6.0), 0.45, 0.7))
    k.h = k.g.m('MULTIPLY', k.g.node('ShaderNodeTexVoronoi', {'feature': 'F1'}, Vector=k.p, Scale=260.0).outputs['Distance'], 0.5)
    k.weather(0.4, 0.75)
    out['Leather'] = k.done()
    k = make('Glove', '#1f1e1d', 0.62)
    k.h = k.g.m('MULTIPLY', k.g.node('ShaderNodeTexVoronoi', {'feature': 'F1'}, Vector=k.p, Scale=300.0).outputs['Distance'], 0.5)
    k.weather(0.35)
    out['Rubber'] = k.done()
    k = make('Woven Bag', '#33291c', 0.72)
    u, v = k.flat()
    a, b, h = k.pattern('cane_weave', k.g.m('DIVIDE', u, 0.045), k.g.m('DIVIDE', v, 0.045))
    k.lay('#8f7446', a, 0.55)
    k.shade(0.55, k.g.m('MULTIPLY', b, a))
    k.h = k.g.m('MULTIPLY', h, 1.6)
    k.folds()
    k.grime()
    k.weather(0.4)
    out['Nylon'] = k.done(0.0011)
    out['Steel'] = sf.metal('#8f8468', f'{t} Brass', 0.3)
    out['Gunmetal'] = sf.metal('#4a4640', f'{t} Iron', 0.4)
    out['Visor'] = sf.visor(sf.PALETTE[kind]['visor'], f'{t} Visor')

    if kind == 'enforcer':
        k = make('Striped Cotton', '#b5ac97', 0.9)
        n = k.g.m('GREATER_THAN', k.girth, 0.1)
        count = k.g.m('MULTIPLY_ADD', n, 64.0, 44.0)                     # stripes round a limb, more round the chest
        turns = k.g.m('MULTIPLY', k.g.m('DIVIDE', k.turn, 2 * np.pi), count)
        st = k.stripes(turns, 1.0, 0.56, 0.14)
        k.lay('#34496a', st)
        k.h = k.g.m('MULTIPLY', st, 0.6)
        _armband(k)
        _piping(k)
        k.weave(1500.0)
        k.folds()
        k.grime()
        k.weather(0.45, 0.9)
        out['Undersuit'] = k.done(sheen=0.2)

        def plate(slot, band=None, u=None, repeat=None):
            k = make(slot, 'team', 0.52)
            g = k.g
            k.shade(0.72, g.smooth(g.noise(k.p, 11.0, 8.0, 0.68), 0.35, 0.75))
            if band:
                v = k.s if band[0] < 0.5 else k.z
                _tiles(k, k.x if u is None else u(k), band[0], band[1], v, repeat=repeat(k) if repeat else None)
            k.grime(0.3)
            k.chip(1.45)
            k.h = g.m('MULTIPLY_ADD', g.noise(k.p, 420.0, 2.0), 0.16, k.h)
            k.weather(0.8)
            return k.done(0.0008)
        out['Armor'] = plate('Painted Iron')
        out['Chest Plate'] = plate('Chest Plate', (1.205, 1.250))
        out['Back Plate'] = plate('Back Plate', (1.205, 1.250))
        out['Helmet'] = plate('Helmet', (1.738, 1.760), repeat=lambda k: k.around(30))
        out['Pauldron'] = plate('Pauldron', (0.030, 0.058), repeat=lambda k: k.around(22))
        k = make('Studded Strap', '#b08d45', 0.35)
        k.m = 1.0
        a, b, h = k.pattern('studs', k.g.m('DIVIDE', k.g.m('ADD', k.x, k.y), 0.02), k.g.m('DIVIDE', k.z, 0.02))
        k.h = k.g.m('MULTIPLY', h, 1.2)
        k.shade(0.4, k.g.smooth(h, 0.3, 0.05))
        k.weather(0.4)
        out['Accent'] = k.done(0.0014)

    if kind == 'marksman':
        def cape(slot, wide):
            k = make(slot, '#a2957f', 0.62)
            g = k.g
            row = 0.052
            a, b, h = k.pattern('roof_tiles', k.around(9), g.m('DIVIDE', k.hem, row * 4))
            tint = g.mix(g.mix(lin('#6b6053'), lin('#b9ac93'), a), lin('#63694c'), g.smooth(g.noise(k.p, 9.0, 5.0), 0.56, 0.70))
            k.c = tint
            k.shade(0.22, g.smooth(b, 0.25, 0.85))
            k.h = g.m('MULTIPLY', h, 1.5)
            k.lay('#e3d9c0', g.smooth(k.hem, wide + 0.012, wide + 0.010), 0.7)
            k.lay('team', g.smooth(k.hem, wide + 0.002, wide), 0.6)
            q, _, hh = k.pattern('floor_tile', k.around(44 if wide > 0.05 else 40), g.m('DIVIDE', g.m('SUBTRACT', k.hem, 0.016), wide - 0.032))
            inside = k.between(k.hem, 0.016, wide - 0.016)
            k.lay('#e3d9c0', g.m('MULTIPLY', inside, q), 0.7)
            return k

        def finish(k):
            g = k.g
            k.weave(1100.0, 0.2)
            k.folds()
            k.grime(0.35)
            wet = g.smooth(g.noise(k.p, 3.4, 4.0), 0.50, 0.64)            # rain sits on the wax
            k.shade(0.72, wet)
            k.r = g.m('SUBTRACT', k.r, g.m('MULTIPLY', wet, 0.30))
            k.weather(0.25)
            return k.done(0.001, sheen=0.1, coat=0.12)
        out['Camouflage'] = finish(cape('Rain Cape', 0.075))
        k = cape('Rain Hood', 0.03)
        ax = k.g.m('ABSOLUTE', k.x)
        up = k.g.smooth(k.z, 1.60, 1.62)
        k.lay('#e3d9c0', k.g.m('MULTIPLY', up, k.g.smooth(ax, 0.031, 0.029)), 0.7)
        k.lay('team', k.g.m('MULTIPLY', up, k.g.smooth(ax, 0.024, 0.022)), 0.6)
        out['Cowl'] = finish(k)
        k = make('Checked Scarf', '#e3d9c0', 0.9)
        g = k.g
        f = g.m('MULTIPLY', g.m('ADD', k.stripes(k.around(20), 1.0, 0.5, 0.06), k.stripes(k.z, 0.030, 0.5, 0.06)), 0.5)
        k.lay('team', f)
        k.weave(700.0, 0.6)
        k.folds()
        out['Scarf'] = k.done(0.0009, sheen=0.3)
        k = make('Linen', '#8d7f69', 0.9)
        k.lay('#5f513f', k.stripes(k.s, 0.016, 0.38, 0.2))
        k.grime()
        _armband(k)
        _piping(k)
        k.weave(1300.0)
        k.folds()
        k.weather(0.35, 0.8)
        out['Undersuit'] = k.done(sheen=0.2)

        def plate(slot, base, band=None):
            k = make(slot, base, 0.5)
            g = k.g
            k.shade(0.75, g.smooth(g.noise(k.p, 11.0, 8.0, 0.68), 0.35, 0.75))
            if band:
                k.lay('team', k.between(k.s, *band), 0.45)
            k.chip(1.4, '#4a4038')
            k.h = g.m('MULTIPLY_ADD', g.noise(k.p, 420.0, 2.0), 0.16, k.h)
            k.weather(0.5)
            return k.done()
        out['Armor'] = plate('Limewashed Iron', '#b8ab92')
        out['Mask'] = plate('Mask', '#cbbfa6')
        out['Shin Guard'] = plate('Shin Guard', '#b8ab92', (0.62, 0.70))
        out['Bracer'] = plate('Bracer', '#b8ab92', (0.36, 0.42))
        out['Accent'] = plate('Accent', 'team')

    if kind == 'raider':
        k = make('Embroidered Indigo', '#2b4a82', 0.88)
        g = k.g
        k.lay('#3d62a0', g.smooth(g.noise(k.p, 14.0, 5.0), 0.45, 0.7))
        big = g.m('GREATER_THAN', k.girth, 0.1)
        limb = g.m('SUBTRACT', 1.0, big)
        a, b, h = k.pattern('drawn_thread', g.m('DIVIDE', g.m('MULTIPLY', k.turn, k.girth), 0.055), g.m('DIVIDE', k.s, 0.110))
        front = g.smooth(g.m('ABSOLUTE', g.m('MULTIPLY', k.turn, k.girth)), 0.0275, 0.0265)
        f = g.m('MULTIPLY', a, front)
        k.lay('#e6dfcd', f, 0.8, 1.0)
        k.shade(0.55, g.m('MULTIPLY', b, front))
        _armband(k)
        _piping(k, 0.008)
        k.weave(1500.0)
        k.folds()
        k.grime(0.15)
        k.weather(0.28, 0.75)
        out['Undersuit'] = k.done(0.0009, sheen=0.25)

        def shell(slot, panes=True, stripe=False, base='#cfc7b3'):
            """Plates like a window of windowpane oyster: pearly squares between thin wooden bars."""
            k = make(slot, base, 0.42)
            g = k.g
            if panes:
                u, v = k.flat()
                a, b, h = k.pattern('shell_window', g.m('DIVIDE', u, 0.132), g.m('DIVIDE', v, 0.132))
                k.c = g.mix(g.mix(lin('#8d8470'), lin('#ebe5d6'), g.smooth(a, 0.32, 0.80)), lin('#c9d3d2'), g.m('MULTIPLY', g.smooth(g.noise(k.p, 18.0, 5.0), 0.4, 0.7), 0.5))
                k.shade(0.42, g.smooth(h, 0.38, 0.12))
                k.lay('#4f3c2b', b, 0.6, 0.0)
                k.h = g.m('MULTIPLY', h, 1.3)
            if stripe:
                ax = g.m('ABSOLUTE', k.x)
                k.lay('#2b2a28', g.smooth(ax, 0.030, 0.0285), 0.5)
                k.lay('team', g.smooth(ax, 0.026, 0.0245), 0.38)
            k.grime(0.3)
            k.chip(1.35)
            k.weather(0.75)
            return k.done(0.0009, coat=0.15)
        out['Armor'] = shell('Plate', False)
        out['Chest Plate'] = out['Thigh Plate'] = shell('Shell Plate')
        out['Helmet'] = shell('Helmet', False, True)
        for n in ('Pauldron', 'Knee Guard', 'Hip Plate', 'Knuckle Guard'):
            out[n] = out.get('_paint') or shell('Painted Plate', False, base='team')
            out['_paint'] = out[n]
        out['Accent'] = out.pop('_paint')
        out['Jump Pack'] = shell('Jump Pack', False)
    return out


OUTFITS = {'intramuros': _intramuros}


def _parts(root):
    """The meshes of a sculpt, or of a rig: those its armature bends."""
    found = [o for o in root.children_recursive if o.type == 'MESH']
    return found or [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == root for m in o.modifiers)]


def dress(root, place='intramuros', team=None):
    """Puts a location's outfit on a sculpt or a rigged fighter. Returns the materials by slot."""
    import re
    obs = _parts(root)
    kind = next(k for k in OWN if any(o.name.startswith(k.title()) for o in obs))
    team = TEAMS.get(str(team).lower(), team) or OWN[kind]
    sf.REST = True
    try:
        mats = OUTFITS[place](kind, team)
    finally:
        sf.REST = False
    for o in obs:
        if not o.name.startswith(kind.title()):
            continue
        part = re.sub(r'\.(L|R|\d+)', '', o.name[len(kind) + 1:])
        _measure(o, part)
        slot = o.get('sabit_slot') or re.sub(r'\.\d+$', '', o.data.materials[0].name)[len(kind) + 1:]
        o['sabit_slot'] = slot
        o.data.materials.clear()
        o.data.materials.append(mats.get(part) or mats[slot])
    return mats


def recolor(root, team):
    """Changes the team colour of a dressed fighter in place."""
    c = lin(TEAMS.get(team.lower(), team))
    for o in _parts(root):
        for m in o.data.materials:
            n = m.node_tree.nodes.get('Team colour')
            if n:
                n.outputs[0].default_value = c
