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
Vigan
    enforcer  Kiln keeper. Brick plates with lime joints over banded work cotton dusted with clay.
    marksman  Balcony watcher. A sun-bleached loom blanket, and plates of whitewash peeling off red clay.
    raider    Jar runner. Plates of glazed jar clay over a dark madder suit with a loom-woven front.
Binondo
    enforcer  Bridge porter. Ribbed jade shutter steel, worn to primer, over slate canvas with a stencilled number.
    marksman  Lantern lookout. An oilskin rain cape with a lattice print, and plates of glazed oxblood tile.
    raider    Wire runner. Black lacquer plates lined with art deco fans, over a petrol-green suit.
Divisoria
    enforcer  Sack porter. Corrugated roofing plates bolted over khaki canvas and jute.
    marksman  Awning lookout. A striped awning cape, a towel scarf, and plates of old shop shutter.
    raider    Stall runner. Yellow crate plastic over a suit sewn from cloth remnants.
Abo
    enforcer  Levee builder. Formwork steel with bolt heads and heat-blued edges over fire-proof canvas, ash on every ledge.
    marksman  Ash watcher. A waxed cape gone grey under the fall, a paler hem, and plates woven from abaca rope.
    raider    Crack jumper. Plates like cooled lava, a dull ember red deep in the cracks, over a scorched hide suit.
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

    def ash(self, amount=0.8):
        """Volcanic ash: thick on whatever faces up, thin and blotchy on the rest."""
        g = self.g
        up = g.split(g.node('ShaderNodeTexCoord').outputs['Normal'])[2]
        n = g.noise(self.p, 14.0, 7.0, 0.65)
        f = g.m('ADD', g.smooth(g.m('MULTIPLY_ADD', n, 0.7, up), 0.72, 1.15), g.m('MULTIPLY', g.smooth(n, 0.5, 0.72), 0.35), clamp=True)
        self.lay(g.mix(lin('#8f8a84'), lin('#b3aea6'), g.noise(self.p, 160.0, 3.0)), g.m('MULTIPLY', f, amount), 0.97)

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


# ------------------------------------------------------------------ Vigan
def _loom(k, u, v0, v1, v, ink='#33415f', second='#a8472f', repeat=None):
    """A loom-woven band between two lines. Own pattern of stepped lozenges."""
    g = k.g
    row = k.between(v, v0, v1)
    a, b, h = k.pattern('loom_bands', repeat if repeat is not None else g.m('DIVIDE', u, v1 - v0), g.m('DIVIDE', g.m('SUBTRACT', v, v0), v1 - v0))
    k.lay('#e6ddc6', row, 0.88)
    k.lay(ink, g.m('MULTIPLY', row, a), 0.88)
    k.lay(second, g.m('MULTIPLY', row, b), 0.88)
    k.h = g.m('MULTIPLY_ADD', g.m('MULTIPLY', row, h), 0.7, k.h)


def _vigan(kind, team):
    t = f'{kind.title()} Vigan'
    out = {}

    def make(slot, base, rough):
        return Cloth(f'{t} {slot}', base, rough, team)

    # shared pieces: natural cotton webbing, dark saddle leather, ribbed pouch cloth, blackened iron
    k = make('Webbing', '#8a7a5a', 0.88)
    k.lay('#5e5038', k.stripes(k.flat()[1], 0.006, 0.4, 0.3))
    k.weave(560.0)
    k.folds()
    k.weather(0.25, 0.5)
    out['Webbing'] = k.done(sheen=0.15)
    k = make('Leather', '#38231a', 0.46)
    k.lay('#5a3a28', k.g.smooth(k.g.noise(k.p, 22.0, 6.0), 0.45, 0.7))
    k.h = k.g.m('MULTIPLY', k.g.node('ShaderNodeTexVoronoi', {'feature': 'F1'}, Vector=k.p, Scale=260.0).outputs['Distance'], 0.5)
    k.weather(0.25, 0.7)
    out['Leather'] = k.done()
    k = make('Glove', '#2a211c', 0.62)
    k.h = k.g.m('MULTIPLY', k.g.node('ShaderNodeTexVoronoi', {'feature': 'F1'}, Vector=k.p, Scale=300.0).outputs['Distance'], 0.5)
    k.weather(0.3)
    out['Rubber'] = k.done()
    k = make('Loom Bag', '#cfc3a6', 0.88)
    u, v = k.flat()
    g = k.g
    a, b, h = k.pattern('loom_bands', g.m('DIVIDE', u, 0.075), g.m('DIVIDE', v, 0.075))
    k.lay('#3a4767', a, 0.88)
    k.lay('#a8472f', b, 0.88)
    k.h = g.m('MULTIPLY', h, 0.8)
    k.folds()
    k.grime(0.4)
    k.weather(0.3)
    out['Nylon'] = k.done(0.0009, sheen=0.2)
    out['Steel'] = sf.metal('#6e6a64', f'{t} Iron', 0.36)
    out['Gunmetal'] = sf.metal('#37322e', f'{t} Black Iron', 0.45)
    out['Visor'] = sf.visor(sf.PALETTE[kind]['visor'], f'{t} Visor')

    if kind == 'enforcer':                                                 # the kiln keeper
        k = make('Work Cotton', '#cbbf9f', 0.9)
        g = k.g
        big = g.m('GREATER_THAN', k.girth, 0.1)
        limb = g.m('SUBTRACT', 1.0, big)
        k.lay('#7c4a34', g.m('MULTIPLY', limb, k.stripes(k.s, 0.075, 0.16, 0.05)), 0.9)
        k.lay('#3a4767', g.m('MULTIPLY', limb, k.stripes(g.m('ADD', k.s, 0.014), 0.075, 0.07, 0.04)), 0.9)
        _armband(k)
        _piping(k)
        k.weave(1300.0)
        k.folds()
        k.grime()
        k.lay('#a35c40', g.m('MULTIPLY', g.smooth(g.noise(k.p, 6.0, 7.0, 0.65), 0.50, 0.72), 0.45))      # clay dust
        k.weather(0.25, 0.8)
        out['Undersuit'] = k.done(sheen=0.2)

        def brick(slot, courses):
            """Fired brick plates with a lime joint, worn round at the edges."""
            k = make(slot, '#9c4f36', 0.84)
            g = k.g
            u, v = k.flat()
            a, b, h = k.pattern('brick_course', g.m('DIVIDE', u, 0.24), g.m('DIVIDE', v, 0.24 / 2 * courses))
            k.c = g.mix(g.mix(lin('#7e3a29'), lin('#bb6a48'), a), lin('#54302a'), g.m('MULTIPLY', g.smooth(g.noise(k.p, 9.0, 6.0), 0.54, 0.72), 0.7))
            k.lay('#d3c6aa', b, 0.92)
            k.h = g.m('MULTIPLY', h, 1.6)
            k.grime(0.25)
            k.weather(0.55)
            return k.done(0.0012)

        def plate(slot, band=None):
            k = make(slot, 'team', 0.55)
            g = k.g
            k.shade(0.72, g.smooth(g.noise(k.p, 11.0, 8.0, 0.68), 0.35, 0.75))
            if band:
                v = k.s if band[0] < 0.5 else k.z
                k.lay('#2a2624', k.between(v, *band), 0.5)
                k.lay('#e0d5bb', k.between(v, band[0] + 0.004, band[1] - 0.004), 0.6)
            k.grime(0.3)
            k.chip(1.35)
            k.h = g.m('MULTIPLY_ADD', g.noise(k.p, 420.0, 2.0), 0.16, k.h)
            k.weather(0.55)
            return k.done(0.0008)
        out['Armor'] = brick('Brick Plate', 1.0)
        out['Chest Plate'] = plate('Chest Plate')
        out['Back Plate'] = plate('Back Plate')
        out['Helmet'] = plate('Helmet', (1.736, 1.760))
        out['Pauldron'] = plate('Pauldron', (0.030, 0.050))
        k = make('Copper', '#a8623c', 0.36)
        k.m = 1.0
        k.lay('#4f7a66', k.g.smooth(k.g.noise(k.p, 30.0, 6.0), 0.56, 0.70), 0.8, 0.2, 0.0)
        k.weather(0.25)
        out['Accent'] = k.done()

    if kind == 'marksman':                                                 # the balcony watcher
        def blanket(slot, wide):
            """A sun-bleached loom blanket: broad weft stripes, a patterned border and a team hem."""
            k = make(slot, '#cfc5ad', 0.9)
            g = k.g
            k.lay('#56627c', k.stripes(k.hem, 0.105, 0.30, 0.03), 0.9)
            k.lay('#a8472f', k.stripes(g.m('ADD', k.hem, 0.030), 0.105, 0.07, 0.02), 0.9)
            k.lay('#8b7f69', g.m('MULTIPLY', g.smooth(g.noise(k.p, 5.0, 6.0), 0.46, 0.70), 0.55))         # faded and dusty in patches
            if wide > 0.05:
                _loom(k, None, wide + 0.012, wide + 0.076, k.hem, repeat=k.around(24))
            k.lay('#e6ddc6', g.smooth(k.hem, wide + 0.010, wide + 0.008), 0.88)
            k.lay('team', g.smooth(k.hem, wide, wide - 0.002), 0.85)
            return k

        def finish(k):
            k.weave(820.0, 0.5)
            k.folds()
            k.grime(0.35)
            k.weather(0.3, 0.5)
            return k.done(0.001, sheen=0.3)
        out['Camouflage'] = finish(blanket('Loom Cape', 0.055))
        k = blanket('Loom Hood', 0.028)
        ax = k.g.m('ABSOLUTE', k.x)
        up = k.g.smooth(k.z, 1.60, 1.62)
        k.lay('#e6ddc6', k.g.m('MULTIPLY', up, k.g.smooth(ax, 0.031, 0.029)), 0.85)
        k.lay('team', k.g.m('MULTIPLY', up, k.g.smooth(ax, 0.024, 0.022)), 0.85)
        out['Cowl'] = finish(k)
        k = make('Striped Scarf', '#e6ddc6', 0.9)
        k.lay('team', k.stripes(k.z, 0.026, 0.55, 0.06))
        k.weave(700.0, 0.6)
        k.folds()
        out['Scarf'] = k.done(0.0009, sheen=0.3)
        k = make('Brown Cotton', '#6d5745', 0.9)
        k.lay('#4b3a2e', k.stripes(k.s, 0.022, 0.30, 0.2))
        k.grime()
        _armband(k)
        _piping(k)
        k.weave(1300.0)
        k.folds()
        k.weather(0.3, 0.7)
        out['Undersuit'] = k.done(sheen=0.2)

        def wash(slot, base='#ddd3bd', band=None):
            """Whitewash peeling off red clay, like the walls of the street."""
            k = make(slot, base, 0.86)
            g = k.g
            f = g.smooth(g.m('ADD', g.m('MULTIPLY', sf._edge(g), 0.35), g.m('MULTIPLY_ADD', g.noise(k.p, 13.0, 9.0, 0.66), 0.8, 0.0)), 0.545, 0.565)
            if band:
                k.lay('team', k.between(k.s, *band), 0.6)
            k.shade(0.8, g.smooth(g.noise(k.p, 9.0, 8.0, 0.68), 0.40, 0.75))
            k.lay(g.mix(lin('#8a4430'), lin('#b46a4a'), g.noise(k.p, 60.0, 5.0)), f, 0.9, -0.9)
            k.weather(0.4)
            return k.done(0.0009)
        out['Armor'] = wash('Whitewashed Plate')
        out['Mask'] = wash('Mask', '#e6dcc6')
        out['Shin Guard'] = wash('Shin Guard', band=(0.62, 0.70))
        out['Bracer'] = wash('Bracer', band=(0.36, 0.42))
        out['Accent'] = wash('Accent', 'team')

    if kind == 'raider':                                                   # the jar runner
        k = make('Madder Cotton', '#66302b', 0.9)
        g = k.g
        k.lay('#7f4237', g.smooth(g.noise(k.p, 14.0, 5.0), 0.45, 0.7))
        out_ = g.m('MULTIPLY', k.turn, k.girth)
        a, b, h = k.pattern('loom_bands', g.m('DIVIDE', k.s, 0.075), g.m('ADD', g.m('DIVIDE', out_, 0.075), 0.5))
        front = g.smooth(g.m('ABSOLUTE', out_), 0.0375, 0.0365)
        k.lay('#e6ddc6', front, 0.88, 0.4)
        k.lay('#33415f', g.m('MULTIPLY', a, front), 0.88)
        k.lay('#c08a3a', g.m('MULTIPLY', b, front), 0.88)
        _armband(k)
        _piping(k, 0.008)
        k.weave(1500.0)
        k.folds()
        k.grime(0.2)
        k.weather(0.25, 0.7)
        out['Undersuit'] = k.done(0.0009, sheen=0.25)

        def glaze(slot, base='#5b3524', stripe=False):
            """Glazed jar clay: dark glaze run down over the bare body, combed rings, thin at the edges."""
            k = make(slot, base, 0.17)
            g = k.g
            run = g.noise(g.v('MULTIPLY', k.p, (1, 1, 0.12)), 26.0, 7.0, 0.62)
            if base != 'team':
                k.c = g.mix(g.mix(lin('#2c1812'), lin('#7a4a2c'), g.smooth(run, 0.32, 0.70)), lin('#a9713c'), g.m('MULTIPLY', g.smooth(sf._edge(g), 0.45, 0.75), 0.6))
                bare = g.smooth(g.m('MULTIPLY_ADD', run, 0.9, g.m('MULTIPLY', g.noise(k.p, 8.0, 5.0), 0.25)), 0.69, 0.71)
                k.lay('#a8644a', bare, 0.85, -0.35)
            else:
                k.shade(0.62, g.smooth(run, 0.40, 0.72))
            k.h = g.m('MULTIPLY_ADD', k.stripes(k.z, 0.011, 0.5, 0.8), 0.35, k.h)
            if stripe:
                ax = g.m('ABSOLUTE', k.x)
                k.lay('#e0d5bb', g.smooth(ax, 0.031, 0.0295), 0.3)
                k.lay('team', g.smooth(ax, 0.026, 0.0245), 0.25)
            f = g.smooth(g.m('ADD', g.m('MULTIPLY', sf._edge(g), 0.6), g.m('MULTIPLY', g.noise(k.p, 60.0, 6.0, 0.65), 0.6)), 0.70, 0.73)
            k.lay('#b57a5c', f, 0.9, -0.5)                                 # chips show the clay
            k.weather(0.3)
            return k.done(0.0008, coat=0.35)
        out['Armor'] = glaze('Jar Plate')
        out['Chest Plate'] = out['Thigh Plate'] = out['Armor']
        out['Helmet'] = glaze('Helmet', stripe=True)
        paint = glaze('Glazed Paint', 'team')
        for n in ('Pauldron', 'Knee Guard', 'Hip Plate', 'Knuckle Guard', 'Accent'):
            out[n] = paint
        out['Jump Pack'] = out['Armor']
    return out


# ------------------------------------------------------------------ Binondo
def _binondo(kind, team):
    t = f'{kind.title()} Binondo'
    out = {}

    def make(slot, base, rough):
        return Cloth(f'{t} {slot}', base, rough, team)

    def grain(k, scale=280.0):
        k.h = k.g.m('MULTIPLY', k.g.node('ShaderNodeTexVoronoi', {'feature': 'F1'}, Vector=k.p, Scale=scale).outputs['Distance'], 0.5)

    # shared pieces: black rubberised webbing, oiled leather, waxed bag cloth with a lattice print, wet steel
    k = make('Webbing', '#2b2e30', 0.7)
    k.lay('#17191a', k.stripes(k.flat()[1], 0.005, 0.4, 0.3))
    k.weave(600.0)
    k.folds()
    k.weather(0.12, 0.5)
    out['Webbing'] = k.done(sheen=0.1)
    k = make('Leather', '#2b1a14', 0.36)
    k.lay('#4a2d20', k.g.smooth(k.g.noise(k.p, 22.0, 6.0), 0.45, 0.7))
    grain(k, 260.0)
    k.weather(0.12, 0.6)
    out['Leather'] = k.done(coat=0.15)
    k = make('Glove', '#1b1c1e', 0.5)
    grain(k)
    k.weather(0.15)
    out['Rubber'] = k.done()
    k = make('Waxed Bag', '#23424a', 0.45)
    u, v = k.flat()
    a, b, h = k.pattern('fretwork', k.g.m('DIVIDE', u, 0.05), k.g.m('DIVIDE', v, 0.05))
    k.lay('#c8a45a', a, 0.5)
    k.h = k.g.m('MULTIPLY', h, 0.5)
    k.folds()
    k.weather(0.15)
    out['Nylon'] = k.done(0.0007)
    out['Steel'] = sf.metal('#7d858a', f'{t} Steel', 0.28)
    out['Gunmetal'] = sf.metal('#2f3438', f'{t} Dark Steel', 0.36)
    out['Visor'] = sf.visor(sf.PALETTE[kind]['visor'], f'{t} Visor')

    if kind == 'enforcer':                                                 # the bridge porter
        k = make('Slate Canvas', '#4d5a64', 0.88)
        g = k.g
        k.lay('#38434c', k.stripes(k.s, 0.060, 0.12, 0.05))                # double stitched seams
        _armband(k)
        _piping(k)
        k.weave(1000.0, 0.5)
        k.folds()
        k.grime(0.5)
        k.weather(0.12, 0.8)
        out['Undersuit'] = k.done(sheen=0.15)

        def shutter(slot, base, worn=1.0, hazard=None):
            """Rolled steel slats: paint, then grey primer on the crowns, then rust."""
            k = make(slot, base, 0.42)
            g = k.g
            a, b, h = k.pattern('slats', g.m('DIVIDE', k.flat()[0], 0.12), g.m('DIVIDE', k.z, 0.12))
            k.shade(0.68, g.m('MULTIPLY', a, 0.9))
            k.shade(0.30, g.smooth(h, 0.30, 0.10))                         # dirt in the joints
            if hazard:
                q = k.stripes(g.m('ADD', k.x, k.z), 0.044, 0.5, 0.04)
                band = k.between(k.z, *hazard)
                k.lay('#d9a73e', band, 0.45)
                k.lay('#1c1d1f', g.m('MULTIPLY', band, q), 0.45)
            k.lay('#9aa09c', g.m('MULTIPLY', b, g.smooth(g.noise(k.p, 7.0, 6.0), 0.46, 0.62)), 0.6)
            k.h = g.m('MULTIPLY', h, 2.4)
            k.chip(1.25 * worn)
            k.weather(0.15)
            return k.done(0.0012)
        out['Armor'] = shutter('Jade Shutter Plate', '#2f6d5f')
        out['Chest Plate'] = shutter('Chest Plate', 'team', 0.9, (1.205, 1.245))
        out['Back Plate'] = shutter('Back Plate', 'team', 0.9, (1.205, 1.245))
        for n in ('Helmet', 'Pauldron'):
            k = make(n, 'team', 0.42)
            g = k.g
            k.shade(0.72, g.smooth(g.noise(k.p, 11.0, 8.0, 0.68), 0.35, 0.75))
            v, band = (k.z, (1.738, 1.758)) if n == 'Helmet' else (k.s, (0.030, 0.052))
            k.lay('#d9a73e', k.between(v, *band), 0.45)
            k.lay('#1c1d1f', g.m('MULTIPLY', k.between(v, *band), k.stripes(k.around(26 if n == 'Helmet' else 18), 1.0, 0.5, 0.06)), 0.45)
            k.chip(1.3)
            k.weather(0.15)
            out[n] = k.done(0.0008)

        out['Accent'] = sf.metal('#b98a3c', f'{t} Brass', 0.3)

    if kind == 'marksman':                                                 # the lantern lookout
        def oilskin(slot, wide):
            """Wet black-green oilskin printed with a lattice, a red border and a team hem."""
            k = make(slot, '#1f3034', 0.34)
            g = k.g
            size = 0.085
            a, b, h = k.pattern('fretwork', k.around(18), g.m('DIVIDE', k.z, size))
            seen = g.smooth(g.noise(k.p, 6.0, 7.0, 0.65), 0.66, 0.46)      # the print has cracked away in places
            k.lay('#6f8a83', g.m('MULTIPLY', a, seen), 0.42)
            k.lay('#8f2f26', g.m('MULTIPLY', b, seen), 0.42)
            k.lay('#8f2f26', g.smooth(k.hem, wide + 0.034, wide + 0.032), 0.4)
            k.lay('#d8b060', g.smooth(k.hem, wide + 0.010, wide + 0.008), 0.4)
            k.lay('team', g.smooth(k.hem, wide, wide - 0.002), 0.45)
            return k

        def finish(k):
            k.folds()
            run = k.g.noise(k.g.v('MULTIPLY', k.p, (1, 1, 0.10)), 60.0, 4.0)
            k.r = k.g.m('SUBTRACT', k.r, k.g.m('MULTIPLY', k.g.smooth(run, 0.55, 0.68), 0.16))      # rain running down
            k.weather(0.1, 0.4)
            return k.done(0.0007, coat=0.25)
        out['Camouflage'] = finish(oilskin('Oilskin Cape', 0.055))
        k = oilskin('Oilskin Hood', 0.028)
        ax = k.g.m('ABSOLUTE', k.x)
        up = k.g.smooth(k.z, 1.60, 1.62)
        k.lay('#d8b060', k.g.m('MULTIPLY', up, k.g.smooth(ax, 0.031, 0.029)), 0.4)
        k.lay('team', k.g.m('MULTIPLY', up, k.g.smooth(ax, 0.024, 0.022)), 0.45)
        out['Cowl'] = finish(k)
        k = make('Knit Scarf', '#d8cfba', 0.92)
        k.lay('team', k.stripes(k.z, 0.034, 0.5, 0.05))
        k.weave(520.0, 0.8)
        k.folds()
        out['Scarf'] = k.done(0.001, sheen=0.35)
        k = make('Charcoal Cotton', '#3b3e42', 0.9)
        k.lay('#2b2d31', k.stripes(k.s, 0.018, 0.4, 0.2))
        _armband(k)
        _piping(k)
        k.weave(1300.0)
        k.folds()
        k.weather(0.12, 0.7)
        out['Undersuit'] = k.done(sheen=0.2)

        def tile(slot, base='#8c2c22', band=None):
            """Glazed oxblood tile: colour pools thick and dark, thins to amber at the rims, and chips to pale clay."""
            k = make(slot, base, 0.14)
            g = k.g
            if base != 'team':
                k.c = g.mix(g.mix(lin('#521712'), lin('#a63a2b'), g.smooth(g.noise(k.p, 12.0, 7.0, 0.62), 0.34, 0.66)), lin('#c47a3a'), g.m('MULTIPLY', g.smooth(sf._edge(g), 0.45, 0.75), 0.7))
            else:
                k.shade(0.65, g.smooth(g.noise(k.p, 12.0, 7.0, 0.62), 0.40, 0.70))
            if band:
                k.lay('team', k.between(k.s, *band), 0.25)
            crack = g.node('ShaderNodeTexVoronoi', {'feature': 'DISTANCE_TO_EDGE'}, Vector=k.p, Scale=130.0).outputs['Distance']
            k.shade(0.66, g.smooth(crack, 0.045, 0.015))
            f = g.smooth(g.m('ADD', g.m('MULTIPLY', sf._edge(g), 0.6), g.m('MULTIPLY', g.noise(k.p, 60.0, 6.0, 0.65), 0.6)), 0.69, 0.72)
            k.lay('#c9a583', f, 0.9, -0.6)
            k.weather(0.12)
            return k.done(0.0008, coat=0.3)
        out['Armor'] = tile('Glazed Plate')
        out['Mask'] = tile('Mask')
        out['Shin Guard'] = tile('Shin Guard', band=(0.62, 0.70))
        out['Bracer'] = tile('Bracer', band=(0.36, 0.42))
        out['Accent'] = tile('Accent', 'team')

    if kind == 'raider':                                                   # the wire runner
        k = make('Petrol Cotton', '#1f4a4c', 0.88)
        g = k.g
        k.lay('#2d6062', g.smooth(g.noise(k.p, 14.0, 5.0), 0.45, 0.7))
        out_ = g.m('MULTIPLY', k.turn, k.girth)
        a, b, h = k.pattern('fretwork', g.m('ADD', g.m('DIVIDE', out_, 0.05), 0.5), g.m('DIVIDE', k.s, 0.05))
        front = g.smooth(g.m('ABSOLUTE', out_), 0.0255, 0.0245)
        k.lay('#17191b', front, 0.7, 0.3)
        k.lay('#c8a45a', g.m('MULTIPLY', a, front), 0.5)
        k.lay('#a8372b', g.m('MULTIPLY', b, front), 0.6)
        _armband(k)
        _piping(k, 0.008)
        k.weave(1500.0)
        k.folds()
        k.weather(0.1, 0.7)
        out['Undersuit'] = k.done(0.0009, sheen=0.2)

        def lacquer(slot, base='#141516', fans=True, stripe=False):
            """Polished lacquer with brass fan lines, rubbed through to red underlayers at the edges."""
            k = make(slot, base, 0.12)
            g = k.g
            if fans:
                u, v = k.flat()
                a, b, h = k.pattern('deco_fan', g.m('DIVIDE', u, 0.16), g.m('DIVIDE', v, 0.16))
                k.shade(0.6 if base == 'team' else 2.2, g.m('MULTIPLY', b, 0.6))
                k.lay('#c49a4a', a, 0.3, 0.25, 0.9)
            else:
                k.shade(0.75, g.smooth(g.noise(k.p, 10.0, 7.0, 0.62), 0.40, 0.72))
            if stripe:
                ax = g.m('ABSOLUTE', k.x)
                k.lay('#c49a4a', g.smooth(ax, 0.031, 0.0295), 0.3, 0.0, 0.9)
                k.lay('team', g.smooth(ax, 0.026, 0.0245), 0.2)
            wear = g.m('ADD', g.m('MULTIPLY', sf._edge(g), 0.6), g.m('MULTIPLY', g.noise(k.p, 45.0, 6.0, 0.65), 0.6))
            k.lay('#7c241b', g.smooth(wear, 0.64, 0.68), 0.4, -0.3)
            k.lay('#6b4a33', g.smooth(wear, 0.72, 0.75), 0.85, -0.4)
            k.weather(0.12)
            return k.done(0.0007, coat=0.5)
        out['Armor'] = lacquer('Lacquer Plate')
        out['Chest Plate'] = out['Thigh Plate'] = out['Armor']
        out['Helmet'] = lacquer('Helmet', fans=False, stripe=True)
        paint = lacquer('Team Lacquer', 'team', fans=False)
        for n in ('Pauldron', 'Knee Guard', 'Hip Plate', 'Knuckle Guard', 'Accent'):
            out[n] = paint
        out['Jump Pack'] = lacquer('Pack Lacquer', fans=False)
    return out


def _divisoria(kind, team):
    t = f'{kind.title()} Divisoria'
    out = {}

    def make(slot, base, rough):
        return Cloth(f'{t} {slot}', base, rough, team)

    def grain(k, scale=280.0):
        k.h = k.g.m('MULTIPLY', k.g.node('ShaderNodeTexVoronoi', {'feature': 'F1'}, Vector=k.p, Scale=scale).outputs['Distance'], 0.5)

    def tarp(k, u, v, size=0.012):
        """The woven net inside a plastic sheet, and the milky lines where it was folded."""
        g = k.g
        net = g.m('MAXIMUM', k.stripes(u, size, 0.22, 0.2), k.stripes(v, size, 0.22, 0.2))
        k.shade(0.82, g.m('MULTIPLY', net, 0.8))
        k.h = g.m('MULTIPLY_ADD', net, 0.4, k.h)
        k.lay('#cfd6d8', g.m('MULTIPLY', g.smooth(g.noise(k.p, 24.0, 7.0, 0.7), 0.58, 0.66), 0.35), 0.6)

    # shared pieces: orange-edged cargo straps, worn leather, work gloves, jute sacks, scuffed steel
    k = make('Cargo Strap', '#33373b', 0.75)
    k.lay('#1f2225', k.stripes(k.flat()[1], 0.006, 0.4, 0.3))
    k.weave(600.0)
    k.folds()
    k.weather(0.2, 0.55)
    out['Webbing'] = k.done(sheen=0.1)
    k = make('Leather', '#3a2618', 0.5)
    k.lay('#5c3f28', k.g.smooth(k.g.noise(k.p, 22.0, 6.0), 0.45, 0.7))
    grain(k, 260.0)
    k.weather(0.2, 0.7)
    out['Leather'] = k.done(coat=0.08)
    k = make('Work Glove', '#2a2c2e', 0.7)
    grain(k)
    k.weather(0.25)
    out['Rubber'] = k.done()
    k = make('Jute Sack', '#a5804f', 0.95)
    g, (u, v) = k.g, k.flat()
    k.lay('#7d5d36', g.m('MULTIPLY', k.stripes(u, 0.007, 0.35, 0.4), 0.7))
    k.lay('#c4a06c', g.m('MULTIPLY', k.stripes(v, 0.007, 0.35, 0.4), 0.6))
    k.lay('#1f3f6a', k.between(v, 1.055, 1.075), 0.9)                     # a printed stripe, as on rice sacks
    k.weave(320.0, 1.0)
    k.folds()
    k.weather(0.2)
    out['Nylon'] = k.done(0.0011, sheen=0.2)
    out['Steel'] = sf.metal('#868b8c', f'{t} Steel', 0.34)
    out['Gunmetal'] = sf.metal('#34383a', f'{t} Dark Steel', 0.42)
    out['Visor'] = sf.visor(sf.PALETTE[kind]['visor'], f'{t} Visor')

    if kind == 'enforcer':                                                 # the sack porter
        k = make('Khaki Canvas', '#7a6d52', 0.9)
        g = k.g
        k.lay('#5f543e', k.stripes(k.s, 0.075, 0.08, 0.05))
        _armband(k)
        _piping(k)
        k.weave(1000.0, 0.5)
        k.folds()
        k.grime(0.6)
        k.weather(0.15, 0.85)
        out['Undersuit'] = k.done(sheen=0.15)

        def roofing(slot, base, worn=1.0):
            """Cut from roofing sheet: ribs up and down, bolts with rust running from them, paint gone on the crowns."""
            k = make(slot, base, 0.5)
            g = k.g
            u, v = k.flat()
            wave = g.m('MULTIPLY_ADD', g.m('COSINE', g.m('MULTIPLY', u, 2 * np.pi / 0.026)), 0.5, 0.5)
            k.shade(0.42, g.m('MULTIPLY', g.smooth(wave, 0.45, 0.0), 0.85))
            drip = g.noise(g.v('MULTIPLY', k.p, (1, 1, 0.12)), 55.0, 5.0, 0.6)
            k.lay('#7a4526', g.m('MULTIPLY', g.smooth(drip, 0.55, 0.68), 0.75), 0.85)
            k.lay('#a3a8a6', g.m('MULTIPLY', g.smooth(wave, 0.86, 0.96), g.smooth(g.noise(k.p, 9.0, 6.0), 0.48, 0.6)), 0.45, 0.0, 0.7)
            k.h = g.m('MULTIPLY', wave, 3.0)
            k.chip(1.1 * worn)
            k.weather(0.2)
            return k.done(0.0014)
        out['Armor'] = roofing('Roofing Plate', '#4f7f96')
        out['Chest Plate'] = roofing('Chest Plate', 'team', 0.85)
        out['Back Plate'] = roofing('Back Plate', 'team', 0.85)
        for n in ('Helmet', 'Pauldron'):
            k = make(n, 'team', 0.5)
            g = k.g
            k.shade(0.72, g.smooth(g.noise(k.p, 11.0, 8.0, 0.68), 0.35, 0.75))
            v, band = (k.z, (1.734, 1.760)) if n == 'Helmet' else (k.s, (0.030, 0.054))
            k.lay('#e6dcc4', k.between(v, *band), 0.6)
            k.chip(1.3)
            k.weather(0.2)
            out[n] = k.done(0.0008)
        out['Accent'] = sf.metal('#c08a35', f'{t} Brass', 0.38)

    if kind == 'marksman':                                                 # the awning lookout
        def awning(slot, count, wide):
            """Cut from a stall roof: broad navy and cream stripes with a hem in the team's colour."""
            k = make(slot, '#28344a', 0.42)
            g = k.g
            k.lay('#ddd6c4', k.stripes(k.around(count), 1.0, 0.5, 0.03), 0.45)
            tarp(k, g.m('MULTIPLY', k.turn, 0.24), k.z)
            k.lay('#d9b23c', g.smooth(k.hem, wide + 0.022, wide + 0.020), 0.45)
            k.lay('team', g.smooth(k.hem, wide, wide - 0.002), 0.45)
            return k

        def finish(k):
            k.folds()
            k.grime(0.35)
            k.weather(0.15, 0.45)
            return k.done(0.0007, coat=0.12)
        out['Camouflage'] = finish(awning('Awning Cape', 14, 0.06))
        k = awning('Awning Hood', 10, 0.028)
        ax = k.g.m('ABSOLUTE', k.x)
        up = k.g.smooth(k.z, 1.60, 1.62)
        k.lay('#ddd6c4', k.g.m('MULTIPLY', up, k.g.smooth(ax, 0.031, 0.029)), 0.45)
        k.lay('team', k.g.m('MULTIPLY', up, k.g.smooth(ax, 0.024, 0.022)), 0.45)
        out['Cowl'] = finish(k)
        k = make('Towel Scarf', '#e2dac6', 0.95)
        k.lay('team', k.stripes(k.z, 0.05, 0.3, 0.05))
        k.weave(420.0, 1.0)
        k.folds()
        out['Scarf'] = k.done(0.0012, sheen=0.4)
        k = make('Faded Denim', '#3d4f66', 0.9)
        g = k.g
        k.lay('#6f8299', g.smooth(g.noise(k.p, 9.0, 6.0), 0.48, 0.72))
        k.lay('#b98a4c', k.stripes(k.s, 0.11, 0.03, 0.02))                 # tan stitching
        _armband(k)
        _piping(k)
        k.weave(1100.0, 0.5)
        k.folds()
        k.weather(0.15, 0.7)
        out['Undersuit'] = k.done(sheen=0.2)

        def shutter(slot, base='#8f9a98', band=None):
            """Slats of a roll-up shop door, with scraps of old posters."""
            k = make(slot, base, 0.42)
            g = k.g
            a, b, h = k.pattern('slats', g.m('DIVIDE', k.flat()[0], 0.10), g.m('DIVIDE', k.z, 0.10))
            k.shade(0.66, g.m('MULTIPLY', a, 0.9))
            k.shade(0.30, g.smooth(h, 0.30, 0.10))
            if base != 'team':
                bill = g.smooth(g.noise(k.p, 17.0, 3.0, 0.5), 0.60, 0.61)
                k.lay('#d8c9a2', bill, 0.9)
                k.lay('#b03a2a', g.m('MULTIPLY', bill, k.stripes(k.z, 0.021, 0.45, 0.05)), 0.9)
            if band:
                k.lay('team', k.between(k.s, *band), 0.45)
            k.h = g.m('MULTIPLY', h, 2.0)
            k.chip(1.1)
            k.weather(0.18)
            return k.done(0.0011)
        out['Armor'] = shutter('Shutter Plate')
        out['Mask'] = shutter('Mask', '#d9b23c')
        out['Shin Guard'] = shutter('Shin Guard', band=(0.62, 0.70))
        out['Bracer'] = shutter('Bracer', band=(0.36, 0.42))
        out['Accent'] = shutter('Accent', 'team')

    if kind == 'raider':                                                   # the stall runner
        k = make('Remnant Cloth', '#6a3d5c', 0.9)
        g = k.g
        cell = g.node('ShaderNodeTexVoronoi', {'feature': 'F1', 'distance': 'CHEBYCHEV'}, Vector=k.p, Scale=9.0)
        pick = g.split(cell.outputs['Color'])
        for q, c in ((0, '#8a3f34'), (1, '#35607a')):                      # sewn from remnants of dark cloth
            k.lay(c, g.smooth(pick[q], 0.60, 0.61), 0.9)
        k.lay('#b5964e', g.m('MULTIPLY', g.smooth(pick[2], 0.70, 0.71), k.stripes(g.m('ADD', k.x, k.z), 0.016, 0.4, 0.1)), 0.9)
        seam = g.node('ShaderNodeTexVoronoi', {'feature': 'DISTANCE_TO_EDGE'}, Vector=k.p, Scale=9.0).outputs['Distance']
        k.shade(0.7, g.smooth(seam, 0.03, 0.01))
        _armband(k)
        _piping(k, 0.008)
        k.weave(1300.0)
        k.folds()
        k.grime(0.35)
        k.weather(0.12, 0.7)
        out['Undersuit'] = k.done(0.0009, sheen=0.2)

        def crate(slot, base='#d9a02c', holes=True, stripe=False):
            """Moulded crate plastic: rows of slots, thick rims, white scuffs."""
            k = make(slot, base, 0.4)
            g = k.g
            k.shade(0.82, g.smooth(g.noise(k.p, 10.0, 7.0, 0.62), 0.42, 0.72))
            if holes:
                u, v = k.flat()
                f = g.m('MULTIPLY', k.stripes(u, 0.030, 0.58, 0.06), k.stripes(v, 0.052, 0.70, 0.04))
                rim = g.m('MULTIPLY', k.stripes(u, 0.030, 0.76, 0.06), k.stripes(v, 0.052, 0.82, 0.04))
                k.h = g.m('MULTIPLY', rim, 0.9)
                k.lay('#17181a', f, 0.8, -3.0)
            if stripe:
                ax = g.m('ABSOLUTE', k.x)
                k.lay('#e8e0cc', g.smooth(ax, 0.033, 0.0315), 0.4)
                k.lay('team', g.smooth(ax, 0.026, 0.0245), 0.35)
            wear = g.m('ADD', g.m('MULTIPLY', sf._edge(g), 0.6), g.m('MULTIPLY', g.noise(k.p, 45.0, 6.0, 0.65), 0.6))
            k.lay('#e6dfcf', g.m('MULTIPLY', g.smooth(wear, 0.65, 0.70), 0.6), 0.75)
            k.weather(0.18)
            return k.done(0.0012, coat=0.1)
        out['Armor'] = crate('Crate Plate')
        out['Chest Plate'] = out['Thigh Plate'] = out['Armor']
        out['Helmet'] = crate('Helmet', '#2c3034', holes=False, stripe=True)
        paint = crate('Team Plastic', 'team', holes=False)
        for n in ('Pauldron', 'Knee Guard', 'Hip Plate', 'Knuckle Guard', 'Accent'):
            out[n] = paint
        out['Jump Pack'] = crate('Pack Plastic', '#34506a', holes=False)
    return out


def _abo(kind, team):
    t = f'{kind.title()} Abo'
    out = {}

    def make(slot, base, rough):
        return Cloth(f'{t} {slot}', base, rough, team)

    # shared pieces: soot-black straps, scorched leather, heat gloves, abaca rope
    k = make('Strap', '#2b2a2a', 0.8)
    k.lay('#171717', k.stripes(k.flat()[1], 0.006, 0.4, 0.3))
    k.weave(600.0)
    k.folds()
    k.ash(0.5)
    out['Webbing'] = k.done(sheen=0.1)
    k = make('Leather', '#33241b', 0.6)
    k.lay('#54402f', k.g.smooth(k.g.noise(k.p, 22.0, 6.0), 0.45, 0.7))
    k.h = k.g.m('MULTIPLY', k.g.node('ShaderNodeTexVoronoi', {'feature': 'F1'}, Vector=k.p, Scale=260.0).outputs['Distance'], 0.5)
    k.ash(0.55)
    out['Leather'] = k.done(coat=0.05)
    k = make('Heat Glove', '#4a4038', 0.85)
    k.weave(420.0, 0.8)
    k.ash(0.45)
    out['Rubber'] = k.done()
    k = make('Abaca', '#a08659', 0.95)
    g, (u, v) = k.g, k.flat()
    k.lay('#6f5936', g.m('MULTIPLY', k.stripes(u, 0.009, 0.35, 0.4), 0.7))
    k.lay('#c2a877', g.m('MULTIPLY', k.stripes(v, 0.009, 0.35, 0.4), 0.6))
    k.weave(260.0, 1.0)
    k.folds()
    k.ash(0.5)
    out['Nylon'] = k.done(0.0012, sheen=0.2)
    out['Steel'] = sf.metal('#77787a', f'{t} Steel', 0.42)
    out['Gunmetal'] = sf.metal('#2e2f31', f'{t} Dark Steel', 0.48)
    out['Visor'] = sf.visor(sf.PALETTE[kind]['visor'], f'{t} Visor')

    if kind == 'enforcer':                                                 # the levee builder
        k = make('Fire Canvas', '#6d6658', 0.95)
        g = k.g
        k.lay('#d8c9a0', k.between(k.s, 0.300, 0.318), 0.7)                # a pale band sewn round each limb
        _armband(k)
        _piping(k)
        k.weave(900.0, 0.5)
        k.folds()
        k.lay('#262322', g.m('MULTIPLY', g.smooth(g.noise(k.p, 7.0, 7.0, 0.65), 0.52, 0.68), 0.7), 0.95)
        k.ash(0.6)
        out['Undersuit'] = k.done(sheen=0.15)

        def formwork(slot, base, worn=1.0):
            """Steel shuttering that held wet concrete: bolt rows, cement splashes, edges blued by heat."""
            k = make(slot, base, 0.5)
            g = k.g
            u, v = k.flat()
            du = g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', u, 0.052)), 0.5)
            dv = g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', v, 0.062)), 0.5)
            r = g.m('SQRT', g.m('ADD', g.m('MULTIPLY', du, du), g.m('MULTIPLY', dv, dv)))
            k.shade(0.45, g.smooth(r, 0.21, 0.15))
            bolt = g.smooth(r, 0.135, 0.115)
            k.lay('#8b8c8b', bolt, 0.42, 2.0, 0.6)
            heat = g.m('MULTIPLY', sf._edge(g), 1.0)
            k.lay('#4a5468', g.m('MULTIPLY', g.smooth(heat, 0.30, 0.55), 0.6), 0.4, 0.0, 0.5)
            k.lay('#9a5b32', g.m('MULTIPLY', g.smooth(heat, 0.52, 0.70), 0.7), 0.45, 0.0, 0.5)
            splash = g.smooth(g.noise(k.p, 20.0, 7.0, 0.68), 0.60, 0.63)
            k.lay('#a9a49a', g.m('MULTIPLY', splash, 0.85), 0.95, 0.8)
            k.chip(0.9 * worn)
            k.ash(0.6)
            return k.done(0.0012)
        out['Armor'] = formwork('Formwork Plate', '#5c5f61')
        out['Chest Plate'] = formwork('Chest Plate', 'team', 0.9)
        out['Back Plate'] = formwork('Back Plate', 'team', 0.9)
        for n in ('Helmet', 'Pauldron'):
            k = make(n, 'team', 0.55)
            g = k.g
            k.shade(0.72, g.smooth(g.noise(k.p, 11.0, 8.0, 0.68), 0.35, 0.75))
            v, band = (k.z, (1.734, 1.760)) if n == 'Helmet' else (k.s, (0.030, 0.054))
            k.lay('#d9d2c4', k.between(v, *band), 0.6)
            k.chip(1.2)
            k.ash(0.55)
            out[n] = k.done(0.0008)
        out['Accent'] = sf.metal('#8a5a3a', f'{t} Copper', 0.42)

    if kind == 'marksman':                                                 # the ash watcher
        def cape(slot, wide):
            """Waxed cloth the fall has turned grey, darker where water ran through it."""
            k = make(slot, '#5d5a57', 0.8)
            g = k.g
            run = g.noise(g.v('MULTIPLY', k.p, (1, 1, 0.10)), 38.0, 6.0, 0.62)
            k.lay('#34322f', g.m('MULTIPLY', g.smooth(run, 0.50, 0.66), 0.8), 0.6)
            k.lay('#8d8781', g.m('MULTIPLY', g.smooth(g.noise(k.p, 9.0, 7.0, 0.65), 0.48, 0.66), 0.7), 0.95)
            k.lay('#c9c1b2', g.smooth(k.hem, wide + 0.024, wide + 0.021), 0.8)
            k.lay('team', g.smooth(k.hem, wide, wide - 0.002), 0.7)
            return k

        def finish(k):
            k.weave(700.0, 0.4)
            k.folds()
            k.ash(0.7)
            return k.done(0.0008)
        out['Camouflage'] = finish(cape('Ash Cape', 0.055))
        k = cape('Ash Hood', 0.028)
        ax = k.g.m('ABSOLUTE', k.x)
        up = k.g.smooth(k.z, 1.60, 1.62)
        k.lay('team', k.g.m('MULTIPLY', up, k.g.smooth(ax, 0.024, 0.022)), 0.7)
        out['Cowl'] = finish(k)
        k = make('Dust Scarf', '#8c4a34', 0.95)
        k.lay('team', k.stripes(k.z, 0.05, 0.3, 0.05))
        k.weave(420.0, 1.0)
        k.folds()
        k.ash(0.4)
        out['Scarf'] = k.done(0.0012, sheen=0.3)
        k = make('Work Drill', '#4b4a45', 0.92)
        g = k.g
        k.lay('#6e6b62', g.smooth(g.noise(k.p, 9.0, 6.0), 0.48, 0.72))
        k.lay('#9c8c68', k.stripes(k.s, 0.11, 0.03, 0.02))
        _armband(k)
        _piping(k)
        k.weave(1100.0, 0.5)
        k.folds()
        k.ash(0.55)
        out['Undersuit'] = k.done(sheen=0.2)

        def rope(slot, base='#a88d5c', band=None):
            """Plates plaited from abaca rope and lacquered."""
            k = make(slot, base, 0.6)
            g = k.g
            a, b, h = k.pattern('cane_weave', g.m('DIVIDE', k.flat()[0], 0.075), g.m('DIVIDE', k.z, 0.075))
            k.shade(0.42, g.smooth(h, 0.45, 0.15))
            k.lay('#6a5230', g.m('MULTIPLY', g.smooth(g.noise(k.p, 15.0, 6.0), 0.48, 0.66), 0.6), 0.7)
            if band:
                k.lay('team', k.between(k.s, *band), 0.5)
            k.h = g.m('MULTIPLY', h, 2.2)
            k.ash(0.45)
            return k.done(0.0012, coat=0.1)
        out['Armor'] = rope('Rope Plate')
        out['Mask'] = rope('Mask', '#77705f')
        out['Shin Guard'] = rope('Shin Guard', band=(0.62, 0.70))
        out['Bracer'] = rope('Bracer', band=(0.36, 0.42))
        out['Accent'] = rope('Accent', 'team')

    if kind == 'raider':                                                   # the crack jumper
        k = make('Scorched Hide', '#4a3a31', 0.8)
        g = k.g
        k.lay('#1d1a19', g.smooth(g.noise(k.p, 6.0, 7.0, 0.65), 0.50, 0.64), 0.95)
        k.lay('#7a4a2c', g.m('MULTIPLY', k.between(g.noise(k.p, 6.0, 7.0, 0.65), 0.485, 0.505, 0.008), 0.8), 0.8)      # brown where the burn stopped
        k.lay('#b59a6c', k.stripes(k.s, 0.13, 0.025, 0.015))
        _armband(k)
        _piping(k, 0.008)
        k.h = g.m('MULTIPLY', g.node('ShaderNodeTexVoronoi', {'feature': 'F1'}, Vector=k.p, Scale=190.0).outputs['Distance'], 0.5)
        k.folds()
        k.ash(0.4)
        out['Undersuit'] = k.done(0.0009)

        def lava(slot, base='#2d2a2a', seams=True, stripe=False):
            """Cooled lava: rough plates that split as they shrank, with a dull ember red deep in the cracks."""
            k = make(slot, base, 0.72)
            g = k.g
            bent = g.v('ADD', k.p, g.node('ShaderNodeVectorMath', {'operation': 'SCALE'}, Vector=g.node('ShaderNodeTexNoise', Vector=k.p, Scale=18.0).outputs['Color'], Scale=0.035).outputs[0])
            edge = g.node('ShaderNodeTexVoronoi', {'feature': 'DISTANCE_TO_EDGE'}, Vector=bent, Scale=15.0).outputs['Distance']
            pits = g.noise(k.p, 95.0, 6.0, 0.65)
            k.shade(0.6, g.smooth(pits, 0.42, 0.62))
            k.h = g.m('MULTIPLY', pits, 0.8)
            if seams:
                k.lay('#0d0b0b', g.smooth(edge, 0.085, 0.045), 0.9, -1.4)
                k.lay('#5e2414', g.smooth(edge, 0.034, 0.016), 0.7)
                k.lay('#8f3d1c', g.smooth(edge, 0.010, 0.003), 0.6)
            if stripe:
                ax = g.m('ABSOLUTE', k.x)
                k.lay('#cfc8ba', g.smooth(ax, 0.033, 0.0315), 0.5)
                k.lay('team', g.smooth(ax, 0.026, 0.0245), 0.45)
            wear = g.m('ADD', g.m('MULTIPLY', sf._edge(g), 0.6), g.m('MULTIPLY', g.noise(k.p, 45.0, 6.0, 0.65), 0.6))
            k.lay('#8c8782', g.m('MULTIPLY', g.smooth(wear, 0.63, 0.72), 0.5), 0.9)
            k.ash(0.35)
            return k.done(0.0014)
        out['Armor'] = lava('Lava Plate')
        out['Chest Plate'] = out['Thigh Plate'] = out['Armor']
        out['Helmet'] = lava('Helmet', '#3a3737', seams=False, stripe=True)
        paint = lava('Team Plate', 'team', seams=False)
        for n in ('Pauldron', 'Knee Guard', 'Hip Plate', 'Knuckle Guard', 'Accent'):
            out[n] = paint
        out['Jump Pack'] = lava('Pack Shell', '#4d4a49', seams=False)
    return out


# Fishers, divers and terrace farmers: the same cut as the others, in what each place has at hand. Bands and stripes are plain ones, no pattern of any people.
WILD = {
    'laot': dict(strap='#3a4348', leather='#4a3524', glove='#2f3a3e', rope='#a89468', cloth=dict(enforcer='#5d6f74', marksman='#6d6a58', raider='#39505a'), patch='#8c9a98', band='#d8cfb4',
                 plate='plank', plates='#8b7a62', edge='#d9d2c0', shell='#6a8590', cape='#7a6f58', streak='#4c4a40', scarf='#b5532f', lash='#a88d5c', pack='#4d6670', dirt='#cfcdc0', much=0.35),
    'palawan': dict(strap='#4a4a40', leather='#5a4330', glove='#3a4644', rope='#b8a57a', cloth=dict(enforcer='#8a8268', marksman='#7d8468', raider='#3f6664'), patch='#b5ab8a', band='#e6dcc0',
                    plate='rock', plates='#8f938c', edge='#4a4e4a', shell='#d9d3c2', cape='#77805e', streak='#4e5a40', scarf='#c98a3a', lash='#b29a66', pack='#5a8a86', dirt='#e2d3b0', much=0.45),
    'treetops': dict(strap='#3c3426', leather='#4b3826', glove='#3a4030', rope='#9c8654', cloth=dict(enforcer='#4a5138', marksman='#3c4a32', raider='#5a4c36'), patch='#6f7450', band='#a9a27a',
                     plate='plank', plates='#7d6a4c', edge='#3e3022', shell='#55603f', cape='#4c5a34', streak='#33401f', scarf='#a8662c', lash='#94804e', pack='#5a5236', dirt='#54503a', much=0.45),
    'bgc': dict(strap='#23272c', leather='#33302e', glove='#25282c', rope='#5a636b', cloth=dict(enforcer='#3a4650', marksman='#5e666c', raider='#28343c'), patch='#87939a', band='#e8eceb',
                plate='panel', plates='#cfd6d8', edge='#1f6d78', shell='#dfe4e4', cape='#4a565e', streak='#2e3a42', scarf='#e07a4a', lash='#38444c', pack='#aab4b8', dirt='#a8a8a2', much=0.15, web=True),
    'manila_zoo': dict(strap='#443824', leather='#5a4228', glove='#4a4530', rope='#a08c58', cloth=dict(enforcer='#8a7c50', marksman='#6a7048', raider='#5c5234'), patch='#a89a68', band='#d8cc98',
                       plate='panel', plates='#8a8f62', edge='#4a4428', shell='#c2b888', cape='#66704a', streak='#434c2c', scarf='#c8742c', lash='#7a6840', pack='#7c6e44', dirt='#7a684a', much=0.45, web=True),
    'ocean_park': dict(strap='#16262e', leather='#24323a', glove='#1c2c34', rope='#4a6a78', cloth=dict(enforcer='#1f4354', marksman='#35525c', raider='#18323f'), patch='#5a8a98', band='#d8e8ea',
                       plate='panel', plates='#c8d4d6', edge='#e0a030', shell='#d4dede', cape='#2c5262', streak='#1c3a48', scarf='#e0a030', lash='#28444f', pack='#e0b040', dirt='#8aa0a0', much=0.2, web=True),
    'terraces': dict(strap='#3b3128', leather='#4a3322', glove='#4d4636', rope='#96804f', cloth=dict(enforcer='#5d5540', marksman='#4d5638', raider='#4f4334'), patch='#7c7354', band='#b7a272',
                     plate='bamboo', plates='#a08a4e', edge='#5a4526', shell='#5d6448', cape='#6b6a3e', streak='#3b4226', scarf='#7c3b2c', lash='#9a8248', pack='#5b5a42', dirt='#6b5238', much=0.55),
    # Mall guards gone wrong: tailored cloth, moulded polymer and webbing in the colours of each house. No badge, no name.
    'megamall': dict(strap='#1d2430', leather='#2a2a2e', glove='#22262c', rope='#3a4658', cloth=dict(enforcer='#2c3b57', marksman='#4a5262', raider='#23304a'), patch='#5d6c88', band='#e6e4dc',
                     plate='panel', plates='#d6d5cf', edge='#1c2a44', shell='#dcdbd5', cape='#38465f', streak='#25324a', scarf='#b8322c', lash='#2a3850', pack='#c9cacb', dirt='#b9b6ac', much=0.12, web=True),
    'ali_mall': dict(strap='#3a2a1c', leather='#5a3520', glove='#40301f', rope='#8a5a2c', cloth=dict(enforcer='#7a4a26', marksman='#6b6238', raider='#5a3322'), patch='#a8763c', band='#f0d9a4',
                     plate='panel', plates='#c89a4a', edge='#4a2a16', shell='#d8b070', cape='#7a5a30', streak='#553a20', scarf='#c8601f', lash='#6b4424', pack='#a86a34', dirt='#8c7a5c', much=0.35, web=True),
    'glorietta': dict(strap='#2c2f2a', leather='#4c3424', glove='#35362f', rope='#6e6a56', cloth=dict(enforcer='#4a5347', marksman='#8a8268', raider='#38473c'), patch='#8d9078', band='#efe6d0',
                      plate='panel', plates='#cfc3a8', edge='#5c4326', shell='#e0d8c4', cape='#5f6a55', streak='#445040', scarf='#8a2f3a', lash='#55503c', pack='#b59a6a', dirt='#c4b89c', much=0.12, web=True),
    'mall_of_asia': dict(strap='#20303a', leather='#5a4030', glove='#2a3a42', rope='#6a8088', cloth=dict(enforcer='#2f5a6e', marksman='#7f8a86', raider='#24485c'), patch='#7fa0a8', band='#f3ead6',
                         plate='panel', plates='#e0e2dc', edge='#d9803a', shell='#eceae2', cape='#4f7480', streak='#345864', scarf='#e08a34', lash='#35525e', pack='#d9803a', dirt='#d8ccb0', much=0.25, web=True),
}


def _wild(place):
    def outfit(kind, team):
        w = WILD[place]
        t = f'{kind.title()} {place.title()}'
        out = {}

        def make(slot, base, rough):
            return Cloth(f'{t} {slot}', base, rough, team)

        def dirt(k, amount=1.0):
            """Dried salt, sand or mud: most of it low down and in the folds."""
            g = k.g
            low = g.m('ADD', g.m('MULTIPLY', g.smooth(k.z, 0.75, 0.05), 0.22), 0.0)
            n = g.m('ADD', g.noise(k.p, 8.0, 7.0, 0.66), low)
            k.lay(w['dirt'], g.m('MULTIPLY', g.smooth(n, 0.56, 0.74), w['much'] * amount), 0.95)

        def cloth(slot, base, weave=700.0, bump=0.6):
            k = make(slot, base, 0.93)
            g = k.g
            k.lay(w['patch'], g.m('MULTIPLY', g.smooth(g.noise(k.p, 8.0, 6.0), 0.46, 0.72), 0.55))
            k.weave(weave, bump)
            return k

        k = make('Strap', w['strap'], 0.85)
        k.shade(0.7, k.stripes(k.flat()[1], 0.006, 0.4, 0.3))
        k.weave(600.0)
        k.folds()
        dirt(k, 0.6)
        out['Webbing'] = k.done(sheen=0.1)
        k = make('Leather', w['leather'], 0.62)
        k.shade(1.45, k.g.smooth(k.g.noise(k.p, 22.0, 6.0), 0.45, 0.7))
        dirt(k, 0.6)
        out['Leather'] = k.done(coat=0.05)
        k = make('Glove', w['glove'], 0.85)
        k.weave(420.0, 0.8)
        dirt(k, 0.5)
        out['Rubber'] = k.done()
        k = make('Abaca', w['rope'], 0.95)
        u, v = k.flat()
        k.shade(0.66, k.g.m('MULTIPLY', k.stripes(u, 0.009, 0.35, 0.4), 0.8))
        k.weave(260.0, 1.0)
        k.folds()
        dirt(k, 0.5)
        out['Nylon'] = k.done(0.0012, sheen=0.2)
        out['Steel'] = sf.metal('#7d7f7e', f'{t} Steel', 0.42)
        out['Gunmetal'] = sf.metal('#33363a', f'{t} Dark Steel', 0.46)
        out['Visor'] = sf.visor(sf.PALETTE[kind]['visor'], f'{t} Visor')

        k = cloth('Undersuit', w['cloth'][kind], 900.0, 0.5)
        k.lay(w['band'], k.between(k.s, 0.300, 0.312), 0.7)
        _armband(k)
        _piping(k)
        k.folds()
        dirt(k)
        out['Undersuit'] = k.done(sheen=0.15)

        def plate(slot, base, seams=True, stripe=False, band=None, worn=1.0):
            """What the plates are made of: planks of an old hull, weathered limestone composite, or split bamboo."""
            k = make(slot, base, 0.6)
            g = k.g
            u, v = k.flat()
            if seams and w['plate'] == 'plank':
                row = g.m('DIVIDE', v, 0.055)
                f = g.m('ABSOLUTE', g.m('SUBTRACT', g.m('FRACT', row), 0.5))
                grain = g.noise(g.v('MULTIPLY', k.p, (0.12, 0.12, 1)), 210.0, 5.0, 0.6)
                k.shade(0.62, g.smooth(grain, 0.42, 0.62))
                k.shade(0.78, g.smooth(g.m('FRACT', g.m('MULTIPLY', g.m('FLOOR', row), 0.618)), 0.45, 0.55))
                k.lay('#2a231c', g.smooth(f, 0.462, 0.478), 0.95, -1.4)
                nail = g.m('ABSOLUTE', g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', u, 0.07)), 0.5))
                k.lay('#6e4a34', g.m('MULTIPLY', g.smooth(nail, 0.05, 0.035), g.smooth(g.m('ABSOLUTE', g.m('SUBTRACT', f, 0.36)), 0.045, 0.03)), 0.6, 0.5)
                k.lay('team', g.m('MULTIPLY', g.smooth(g.noise(k.p, 13.0, 7.0, 0.68), 0.55, 0.57), 0.75), 0.6, 0.4)      # what is left of the boat's paint
            elif seams and w['plate'] == 'rock':
                pits = g.noise(k.p, 60.0, 6.0, 0.62)
                k.shade(0.62, g.smooth(pits, 0.46, 0.60))
                run = g.noise(g.v('MULTIPLY', k.p, (1, 1, 0.14)), 30.0, 6.0, 0.62)
                k.lay(w['edge'], g.m('MULTIPLY', g.smooth(run, 0.52, 0.64), 0.7), 0.9, -0.6)
                k.lay('#b59a68', g.m('MULTIPLY', g.smooth(g.noise(k.p, 10.0, 5.0), 0.56, 0.70), 0.55), 0.9)
                k.h = g.m('MULTIPLY', pits, 1.1)
            elif seams and w['plate'] == 'panel':                               # moulded shells: a groove every hand's width, a screw at each joint
                fu, fv = (g.m('ABSOLUTE', g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', q, d)), 0.5)) for q, d in ((u, 0.105), (v, 0.14)))
                k.shade(0.86, g.smooth(g.noise(k.p, 16.0, 6.0), 0.42, 0.68))
                groove = g.m('MAXIMUM', g.smooth(fu, 0.480, 0.490), g.smooth(fv, 0.484, 0.492))
                k.lay(w['edge'], groove, 0.8, -1.2)
                screw = g.m('MULTIPLY', g.smooth(g.m('ABSOLUTE', g.m('SUBTRACT', fu, 0.42)), 0.030, 0.022), g.smooth(g.m('ABSOLUTE', g.m('SUBTRACT', fv, 0.44)), 0.022, 0.016))
                k.lay('#5c5f63', screw, 0.35, -0.5)
            elif seams:
                f = g.m('ABSOLUTE', g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', u, 0.030)), 0.5))
                k.shade(0.45, g.smooth(f, 0.36, 0.49))
                k.lay('#2b2012', g.smooth(f, 0.470, 0.488), 0.95, -1.5)
                joint = g.m('ABSOLUTE', g.m('SUBTRACT', g.m('FRACT', g.m('ADD', g.m('DIVIDE', v, 0.13), g.m('MULTIPLY', g.m('FLOOR', g.m('DIVIDE', u, 0.030)), 0.37))), 0.5))
                k.lay(w['edge'], g.m('MULTIPLY', g.smooth(joint, 0.028, 0.014), 0.85), 0.7, 0.9)
                k.lay('#6f7a3a', g.m('MULTIPLY', g.smooth(g.noise(k.p, 12.0, 5.0), 0.54, 0.70), 0.5), 0.6)
                lash = k.between(g.m('FRACT', g.m('DIVIDE', v, 0.16)), 0.06, 0.16, 0.01)
                k.lay(w['rope'], g.m('MULTIPLY', lash, 0.95), 0.95, 0.8)
            else:
                k.shade(0.72, g.smooth(g.noise(k.p, 11.0, 8.0, 0.68), 0.35, 0.75))
            if stripe:
                ax = g.m('ABSOLUTE', k.x)
                k.lay(w['band'], g.smooth(ax, 0.033, 0.0315), 0.5)
                k.lay('team', g.smooth(ax, 0.026, 0.0245), 0.45)
            if band:
                k.lay('team', k.between(k.s, *band), 0.5)
            wear = g.m('ADD', g.m('MULTIPLY', sf._edge(g), 0.6), g.m('MULTIPLY', g.noise(k.p, 45.0, 6.0, 0.65), 0.6))
            k.lay(w['band'], g.m('MULTIPLY', g.smooth(wear, 0.62, 0.71), 0.55 * worn), 0.85)
            dirt(k, 0.8)
            return k.done(0.0012, coat=0.05)

        def rope(slot, base, band=None):
            k = make(slot, base, 0.7)
            g = k.g
            if w.get('web'):                                                     # stitched webbing instead of cane
                row = g.m('ABSOLUTE', g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', k.z, 0.034)), 0.5))
                k.shade(0.6, g.smooth(row, 0.42, 0.47))
                k.shade(1.5, g.m('MULTIPLY', k.between(row, 0.33, 0.36, 0.008), k.stripes(k.flat()[0], 0.007, 0.5, 0.2)))
                if band:
                    k.lay('team', k.between(k.s, *band), 0.5)
                k.weave(420.0, 1.0)
                dirt(k, 0.7)
                return k.done(0.0012)
            a, b, h = k.pattern('cane_weave', g.m('DIVIDE', k.flat()[0], 0.075), g.m('DIVIDE', k.z, 0.075))
            k.shade(0.45, g.smooth(h, 0.45, 0.15))
            if band:
                k.lay('team', k.between(k.s, *band), 0.5)
            k.h = g.m('MULTIPLY', h, 2.2)
            dirt(k, 0.7)
            return k.done(0.0012)

        if kind == 'enforcer':
            out['Armor'] = plate('Plate', w['plates'])
            out['Chest Plate'] = out['Back Plate'] = plate('Team Plate', 'team', seams=False)
            out['Helmet'] = plate('Helmet', 'team', seams=False)
            out['Pauldron'] = plate('Pauldron', 'team', seams=False)
            out['Accent'] = rope('Lashing', w['rope'])
        if kind == 'marksman':
            def cape(slot, wide):
                k = make(slot, w['cape'], 0.88)
                g = k.g
                run = g.noise(g.v('MULTIPLY', k.p, (1, 1, 0.10)), 38.0, 6.0, 0.62)
                k.lay(w['streak'], g.m('MULTIPLY', g.smooth(run, 0.48, 0.66), 0.8), 0.9)
                k.lay(w['patch'], g.m('MULTIPLY', g.smooth(g.noise(k.p, 9.0, 7.0, 0.65), 0.52, 0.68), 0.6), 0.95)
                k.lay(w['band'], g.smooth(k.hem, wide + 0.024, wide + 0.021), 0.8)
                k.lay('team', g.smooth(k.hem, wide, wide - 0.002), 0.7)
                return k

            def finish(k):
                k.weave(520.0, 0.7)
                k.folds()
                dirt(k)
                return k.done(0.0009)
            out['Camouflage'] = finish(cape('Cape', 0.055))
            k = cape('Hood', 0.028)
            k.lay('team', k.g.m('MULTIPLY', k.g.smooth(k.z, 1.60, 1.62), k.g.smooth(k.g.m('ABSOLUTE', k.x), 0.024, 0.022)), 0.7)
            out['Cowl'] = finish(k)
            k = make('Scarf', w['scarf'], 0.95)
            k.lay('team', k.stripes(k.z, 0.05, 0.3, 0.05))
            k.weave(420.0, 1.0)
            k.folds()
            dirt(k, 0.5)
            out['Scarf'] = k.done(0.0012, sheen=0.3)
            out['Armor'] = rope('Rope Plate', w['lash'])
            out['Mask'] = rope('Mask', w['patch'])
            out['Shin Guard'] = rope('Shin Guard', w['lash'], (0.62, 0.70))
            out['Bracer'] = rope('Bracer', w['lash'], (0.36, 0.42))
            out['Accent'] = rope('Accent', 'team')
        if kind == 'raider':
            out['Armor'] = out['Chest Plate'] = out['Thigh Plate'] = plate('Plate', w['plates'])
            out['Helmet'] = plate('Helmet', w['shell'], seams=False, stripe=True)
            paint = plate('Team Plate', 'team', seams=False)
            for n in ('Pauldron', 'Knee Guard', 'Hip Plate', 'Knuckle Guard', 'Accent'):
                out[n] = paint
            out['Jump Pack'] = plate('Pack Shell', w['pack'], seams=False)
        return out
    return outfit


OUTFITS = {'intramuros': _intramuros, 'vigan': _vigan, 'binondo': _binondo, 'divisoria': _divisoria, 'abo': _abo, **{p: _wild(p) for p in WILD}}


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
