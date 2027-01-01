"""Block plans for the seven stages after Intramuros: plain shapes in the same JSON the game writes for Intramuros.

    python make_plans.py                 # every location
    python make_plans.py palawan laot    # some

Writes stages/<location>/blockout/modules.json. Look at it in Blender with
    ss.blockout(ss.module(ss.load("stages/palawan/blockout/modules.json"), "landmark"))
Axes are the game's: metres, Y up, north is -Z. A block is 32 m square and centred on 0; x, y, z is the middle of a shape.
Every location has the same seventeen blocks with the same openings, so any of them fits the game's stage assembler.
Openings are listed north, east, south, west: 'road' (12 m), 'path' (4.4 m) or 'wall'.
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'stages')
SIDES = {
    'base': ('base', 'wall path road path'), 'straight-a': ('road', 'road path road wall'), 'straight-b': ('road', 'road wall road path'),
    'corner-a': ('road', 'wall road road path'), 'corner-b': ('road', 'wall road road path'), 'tee-a': ('road', 'road road road wall'),
    'tee-b': ('road', 'road road road wall'), 'crossing-a': ('road', 'road road road road'), 'crossing-b': ('road', 'road road road road'),
    'dense-a': ('dense', 'path wall path wall'), 'dense-b': ('dense', 'wall path path path'), 'dense-c': ('dense', 'path path path path'),
    'plaza': ('plaza', 'path road path wall'), 'high': ('high', 'road path road wall'),
}
PI = math.pi


class Block:
    def __init__(self, name, role, sides, size=(32, 32), cells=1, title=''):
        self.d = dict(name=name, title=title, role=role, cells=cells, size=list(size), sides=sides, items=[], hooks=[], perches=[], covers=[], props=[], vehicles=[],
                      spawns=[[], []], lights=[], wires=[], signs=[], solids=[])
        self.rng = random.Random(name + title)

    def put(self, shape, mat, x, y, z, w, h, d, yaw=0., rx=0., rz=0., color='#ffffff', sides=0, top=0., solid='concrete'):
        self.d['items'].append(dict(shape=shape, material=mat, x=x, y=y, z=z, w=w, h=h, d=d, yaw=yaw, rx=rx, rz=rz, color=color, sides=sides, top=top))
        if solid:
            r = shape in ('cylinder', 'dome')
            self.d['solids'].append(dict(round=r, x=x, y=y, z=z, hx=w if r else w / 2, hy=h / 2, hz=w if r else d / 2, yaw=yaw, rx=rx, rz=rz, surface=solid))

    def box(self, mat, x0, x1, y0, y1, z0, z1, **k):
        self.put('box', mat, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, x1 - x0, y1 - y0, z1 - z0, **k)

    def post(self, mat, x, z, r, y0, y1, top=None, n=10, **k):
        self.put('cylinder', mat, x, (y0 + y1) / 2, z, r, y1 - y0, r, sides=n, top=r if top is None else top, **k)

    def roof(self, mat, x0, x1, y, z0, z1, h, along='x', over=0.6, **k):
        w, d = x1 - x0 + 2 * over, z1 - z0 + 2 * over
        if along == 'x':
            self.put('prism', mat, (x0 + x1) / 2, y + h / 2, (z0 + z1) / 2, w, h, d, **k)
        else:
            self.put('prism', mat, (x0 + x1) / 2, y + h / 2, (z0 + z1) / 2, d, h, w, yaw=PI / 2, **k)

    def tree(self, x, z, h, r=1.8, trunk='bark', leaf='leaf', palm=False):
        self.post(trunk, x, z, 0.16 if palm else 0.24, 0, h, solid='wood')
        if palm:
            for a in range(7):
                q = a / 7 * 2 * PI
                self.put('box', leaf, x + math.sin(q) * 1.4, h + 0.1, z + math.cos(q) * 1.4, 0.5, 0.06, 2.9, yaw=q, rx=0.35, solid=None)
        else:
            self.put('leaves', leaf, x, h + r * 0.4, z, r, r * 0.8, r, solid=None)

    def hook(self, x, y, z):
        self.d['hooks'].append(dict(x=x, y=y, z=z))

    def perch(self, x, y, z):
        self.d['perches'].append(dict(x=x, y=y, z=z))

    def prop(self, id, x, z, yaw=0., cover=False, y=0.):
        self.d['props'].append(dict(id=id, x=x, y=y, z=z, yaw=yaw, cover=cover))
        if cover:
            self.d['covers'].append(dict(x=x, y=y, z=z))

    def car(self, kind, x, z, yaw=0., y=0.):
        self.d['vehicles'].append(dict(kind=kind, x=x, y=y, z=z, yaw=yaw, style=self.rng.randrange(4)))
        self.d['covers'].append(dict(x=x, y=y, z=z))


def lots(sides, road, path):
    """Building ground left by the openings: (x0, x1, z0, z1, side it faces, half length of a shared corner)."""
    half = [dict(road=road, path=path, wall=0.)[s] for s in sides]
    cx, cz = max(half[0], half[2]), max(half[1], half[3])
    out = []
    for sx in (-1, 1):
        for sz in (-1, 1):
            x0, x1 = sorted((sx * cx, sx * 16))
            z0, z1 = sorted((sz * cz, sz * 16))
            open_x = half[0 if sz < 0 else 2] > 0                 # the corridor beside this corner runs north or south
            face = ('E' if sx < 0 else 'W') if open_x else ('S' if sz < 0 else 'N')
            out.append([x0, x1, z0, z1, face])
    for k, (sx, sz) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
        if half[k] == 0:
            if sz and cx:
                z0, z1 = sorted((sz * cz, sz * 16))
                out.append([-cx, cx, z0, z1, 'S' if sz < 0 else 'N'])
            if sx and cz:
                x0, x1 = sorted((sx * cx, sx * 16))
                out.append([x0, x1, -cz, cz, 'W' if sx > 0 else 'E'])
    return [q for q in out if q[1] - q[0] > 1.5 and q[3] - q[2] > 1.5]


def strips(rect, width, rng):
    """Cuts a lot along its street into house plots."""
    x0, x1, z0, z1, f = rect
    a, b = (z0, z1) if f in 'EW' else (x0, x1)
    n = max(1, round((b - a) / width))
    cut = [a + (b - a) * i / n for i in range(n + 1)]
    for i in range(1, n):
        cut[i] += rng.uniform(-0.08, 0.08) * (b - a) / n
    for p, q in zip(cut, cut[1:]):
        yield (x0, x1, p, q, f) if f in 'EW' else (p, q, z0, z1, f)


def front(rect, out=0.):
    """Middle of the street side, moved out, and its direction."""
    x0, x1, z0, z1, f = rect
    return dict(E=(x1 + out, (z0 + z1) / 2, 1, 0), W=(x0 - out, (z0 + z1) / 2, -1, 0), S=((x0 + x1) / 2, z1 + out, 0, 1), N=((x0 + x1) / 2, z0 - out, 0, -1))[f]


def slab(b, rect, mat, y0, y1, deep, solid=None, off=0.):
    """A shelf along the street side of a lot: awning, balcony, sign board."""
    x0, x1, z0, z1, f = rect
    r = dict(E=(x1 + off, x1 + off + deep, z0, z1), W=(x0 - off - deep, x0 - off, z0, z1), S=(x0, x1, z1 + off, z1 + off + deep), N=(x0, x1, z0 - off - deep, z0 - off))[f]
    b.box(mat, r[0], r[1], y0, y1, r[2], r[3], solid=solid)


def spread(b, rect, h, every=8.0):
    """Hook points along the street edge at height h."""
    x0, x1, z0, z1, f = rect
    L = (z1 - z0) if f in 'EW' else (x1 - x0)
    n = max(1, int(L // every))
    fx, fz, _, _ = front(rect, 0.25)
    for i in range(n):
        t = (i + 0.5) / n
        b.hook(fx if f in 'EW' else x0 + L * t, h, z0 + L * t if f in 'EW' else fz)


# ------------------------------------------------------------------ one look per place
class Place:
    name, title = '', ''
    road, path, setback = 6.0, 2.2, 2.2
    ground, kerb, water = 'paver', 'paver', None
    footprint, cars, vehicle_size, colors, cover, small = {}, (), {}, {}, (), ()
    titles, mast = {}, 'timber'

    def floor(s, b, sides):
        b.box(s.ground, -16, 16, -0.12, 0, -16, 16)
        for x0, x1, z0, z1, f in lots(sides, s.road, s.path):
            b.box(s.kerb, x0, x1, 0, 0.14, z0, z1)

    def fill(s, b, rect):
        raise NotImplementedError

    def lots(s, sides):
        return lots(sides, s.road + s.setback, s.path)

    def middle(s, b):
        """What stands in the plaza."""

    def over(s, b, y0=4.6, y1=7.6, x=2.4):
        """Rooms across a path: a way through at ground level."""
        b.box(s.wall, -x, x, y0, y1, -5, 5)
        b.hook(0, y1 + 0.1, -5.3)
        b.hook(0, y1 + 0.1, 5.3)

    def high(s, b, y=7.0, mat='steel'):
        """A walkway across the road, with stairs down behind the houses on the path side."""
        b.box(mat, -16, 16, y - 0.3, y, -1.5, 1.5, solid='metal')
        for z in (-1.45, 1.45):
            b.box(mat, -16, 16, y, y + 1.0, z - 0.04, z + 0.04, solid='metal')
        for x in (-7.2, 7.2):
            for z in (-1.4, 1.4):
                b.post(mat, x, z, 0.2, 0, y - 0.3, solid='metal')
        for x in (-10, -4, 0, 4, 10):
            b.hook(x, y - 0.4, 1.7)
        b.perch(-4, y, 0)
        b.perch(4, y, 0)

    def shelter(s, b):
        """The roof over a team's start, so nobody can shoot down into it."""
        b.box(s.wall, -9.5, 9.5, 4.2, 4.5, -10.5, -3.6)
        for x in (-9.2, -4.6, 4.6, 9.2):
            b.box(s.wall, x - 0.3, x + 0.3, 0, 4.2, -4.2, -3.6)

    def screen(s, b):
        """A free-standing wall and two short ones at the road mouth: the bases face each other down one street, and must not see each other."""
        e = 15.9 if s.name == 'terraces' else s.road + s.setback          # low fields beside the road: the wall runs right across
        b.box(s.wall, -4.8, 4.8, 0, 3.4, 5.2, 6.0)
        for x in (-1, 1):
            x0, x1 = sorted((x * 4.6, x * e))
            b.box(s.wall, x0, x1, 0, 3.4, 15.0, 15.8)
        b.d['covers'].append(dict(x=0, y=0., z=4.6))

    def build(s):
        made = [s.landmark_block()]
        for name, (role, sides) in SIDES.items():
            sides = sides.split()
            b = Block(name, role, sides, title=s.titles.get(name, ''))
            s.floor(b, sides)
            for r in s.lots(sides):
                if role == 'base' and r[4] == 'S' and r[3] < 0:       # room for the start behind the shelter
                    r[3] = -11.0
                if role == 'plaza' and r[4] in 'EW' and r[0] < 0:
                    r[1] = -11.0 if r[1] < -3 else r[1]
                s.fill(b, tuple(r))
            r = b.rng
            if role == 'base':
                s.shelter(b)
                s.screen(b)
                b.d['spawns'][1] = [dict(x=x, y=0.2, z=-6.4) for x in (8, 5.7, 3.4, 1.1, -1.1, -3.4, -5.7, -8)]
                for x in (-6.4, 0, 6.4):
                    b.prop(s.cover[0], x, -2.4, cover=True)
            if role in ('road', 'high', 'base'):
                s.dress(b, sides)
            if role == 'high':
                s.high(b)
            if role == 'dense':
                if name == 'dense-a':
                    s.over(b)
                for x, z, t in ((-1.6, 9.5, PI / 2), (1.6, -9.5, PI / 2)) if sides[2] == 'path' and sides[0] == 'path' else ((-1.6, 9.5, PI / 2), (9.5, 1.6, 0)):
                    b.prop(s.small[r.randrange(len(s.small))], x, z, t)
            if role == 'plaza':
                s.middle(b)
                for x, z in ((-4.5, -7), (5, -6.5), (-5, 6.5), (4.5, 8), (-7.5, 0.5)):
                    b.prop(s.cover[r.randrange(len(s.cover))], x, z, r.uniform(0, PI), True)
            if role == 'road' and len(b.d['hooks']) < 7:           # open places get masts to swing from
                q = s.road + 1.0
                for x, z in ((-q, -q), (q, q)):
                    b.post(s.mast, x, z, 0.16, -0.1, 7.0, 0.1, solid='wood')
                    b.hook(x, 7.2, z)
            made.append(b)
        for name, size in (('edge', (32, 9)), ('edge-corner', (9, 9))):
            b = Block(name, 'edge', [], size, 0, s.titles.get(name, ''))
            w = size[0] / 2
            s.edge(b, w)
            made.append(b)
        for b in made:                                            # houses that share a wall bury some points
            for k in ('hooks', 'perches'):
                b.d[k] = [h for h in b.d[k] if not any(inside(q, h['x'], h['y'] + 0.06, h['z'], 0.03) for q in b.d['solids'])]
        return dict(location=s.name, name=s.title, cell=32, footprint=s.footprint, vehicle_size=s.vehicle_size, colors=s.colors, modules=[b.d for b in made])

    def edge(s, b, w):
        b.box(s.ground, -w, w, -0.12, 0, -4.5, 4.5)
        s.fill(b, (-w, w, -4.4, 2.2, 'S'))
        b.d['hooks'].clear()                                    # the border is not a route
        b.d['perches'].clear()

    def dress(s, b, sides):
        """Cover and vehicles along each road arm, clear of the middle line."""
        r, side = b.rng, 1
        for k, (dx, dz) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            if sides[k] != 'road':
                continue
            for i, t in enumerate((8.2, 12.8)):
                off = side * s.road * 0.70
                side = -side
                x, z = dx * t + abs(dz) * off, dz * t + abs(dx) * off
                yaw = (0 if dz else PI / 2) + r.uniform(-0.12, 0.12)
                if i == k % 2 and s.cars and b.d['role'] != 'base':
                    b.car(s.cars[r.randrange(len(s.cars))], x, z, yaw)
                else:
                    b.prop(s.cover[r.randrange(len(s.cover))], x, z, yaw, True)
            b.prop(s.small[r.randrange(len(s.small))], dx * 10.4 + abs(dz) * side * s.road * 0.86, dz * 10.4 + abs(dx) * side * s.road * 0.86, r.uniform(0, PI))

    def landmark_block(s):
        b = Block('landmark', 'landmark', 'road wall road wall'.split(), (64, 32), 2, s.titles.get('landmark', ''))
        b.d['postern'] = 'path wall path wall'.split()            # the road runs through x = -16, a path through x = 16
        s.landmark(b)
        return b


class Binondo(Place):
    name, title, wall = 'binondo', 'Binondo and Escolta', 'deco_plaster'
    ground, kerb = 'asphalt', 'paver'
    colors = dict(deco_plaster='#b9a58a', painted_shutter='#2f6d5f', asphalt='#4a4b4e', steel='#5a6a72', canal_water='#3b4a3c', canal_mud='#5b5140', glazed_tile='#a3352b', sign='#c99a35', lantern='#c8322a', pole='#8d8a82')
    footprint = dict(fruit_cart=[2.0, 1.5, 1.2], concrete_block=[2.4, 1.1, 0.7], crate_stack=[1.4, 1.5, 1.2], steel_drums=[1.4, 1.0, 1.0], jar_shelf=[1.6, 1.7, 0.5], mirror_stand=[1.0, 1.8, 0.3], fish_tub=[1.0, 0.6, 1.0], plastic_stools=[0.9, 1.0, 0.9],
                     lantern_string=[6.0, 0.5, 0.4], wire_tangle=[8.0, 0.8, 0.5])
    vehicle_size = dict(delivery_truck=[2.1, 2.9, 5.6], canal_barge=[3.4, 1.6, 10.0], delivery_trike=[1.3, 1.7, 2.6])
    cars, cover, small = ('delivery_truck', 'delivery_trike'), ('concrete_block', 'fruit_cart', 'crate_stack', 'steel_drums'), ('jar_shelf', 'fish_tub', 'plastic_stools', 'mirror_stand')
    titles = {'landmark': 'Steel arch bridge over the estero, painted archway', 'straight-a': 'Shophouse street', 'straight-b': 'Shophouse street with arcade signs', 'corner-a': 'Art deco corner', 'corner-b': 'Bank corner',
              'tee-a': 'Market tee', 'tee-b': 'Tee with a lantern line', 'crossing-a': 'Escolta crossing', 'crossing-b': 'Crossing with traffic island', 'dense-a': 'Alley under the houses', 'dense-b': 'Courtyard printers', 'dense-c': 'Four alleys',
              'plaza': 'Canal steps', 'high': 'Pipe bridge', 'base': 'Loading yard', 'edge': 'Back of the block', 'edge-corner': 'Corner tower'}

    def fill(s, b, rect):
        for p in strips(rect, 5.6, b.rng):
            n = b.rng.choice((2, 3, 3, 4))
            h = 0.6 + 3.4 * n
            b.box(s.wall, p[0], p[1], 0, h, p[2], p[3])
            slab(b, p, 'painted_shutter', 0.3, 3.0, 0.08)
            slab(b, p, b.rng.choice(('glazed_tile', 'painted_shutter')), 3.15, 3.3, 1.3)
            slab(b, p, s.wall, h, h + 0.9, -0.25, 'concrete')
            fx, fz, dx, dz = front(p, 0.7)
            b.put('box', 'sign', fx + dz * 1.2, 5.6, fz + dx * 1.2, 0.18 if dz else 1.1, 2.6, 1.1 if dz else 0.18, solid=None)
            if b.rng.random() < 0.7:
                b.perch((p[0] + p[1]) / 2, h, (p[2] + p[3]) / 2)
            spread(b, p, 7.2 if n > 1 else h)
            e = p[2] if p[4] in 'EW' else p[0]                    # a pole of the power company where two houses meet, on the wide streets only
            if b.d['role'] in ('road', 'high', 'base') and p[:4] != tuple(rect[:4]) and abs(e) < 14 and abs(e - (rect[2] if p[4] in 'EW' else rect[0])) > 1 and max(abs(fx), abs(fz)) > 7 and int(abs(e) * 10) % 3:
                b.post('pole', p[1 if p[4] == 'E' else 0] + dx * 0.62 if dx else e, p[3 if p[4] == 'S' else 2] + dz * 0.62 if dz else e, 0.32, 0, 9.0, solid='wood')

    def middle(s, b):                                             # the canal runs beside the open side, steps lead down
        b.box('paver', -6, 6, 0, 0.16, -4, 4)
        b.put('box', 'glazed_tile', 0, 4.4, 0, 5.4, 0.35, 5.4, solid='concrete')
        for x in (-2.3, 2.3):
            for z in (-2.3, 2.3):
                b.post('lantern', x, z, 0.16, 0.16, 4.2, solid='wood')
        for x, z in ((-2.9, 0), (2.9, 0)):
            b.hook(x, 4.4, z)

    def landmark(s, b):
        b.box(s.ground, -32, 32, -0.12, 0, -16, -6)
        b.box(s.ground, -32, 32, -0.12, 0, 6, 16)
        b.box('canal_mud', -32, 32, -2.8, -2.4, -6, 6)
        b.box('canal_water', -32, 32, -2.4, -1.5, -6, 6, solid=None)
        for z in (-6, 6):
            b.box('canal_mud', -32, 32, -2.8, -0.12, z - 0.3, z + 0.3)
        b.box('asphalt', -22.4, -9.6, -0.5, 0, -6.4, 6.4)
        b.box('paver', 13.6, 18.4, -0.4, 0, -6.4, 6.4)
        for x in (-22, -10):                                      # the two arches
            pts = [(z, 8.2 * (1 - (z / 9.6) ** 2)) for z in [-9.6 + 1.6 * i for i in range(13)]]
            for (z0, y0), (z1, y1) in zip(pts, pts[1:]):
                b.put('box', 'steel', x, (y0 + y1) / 2, (z0 + z1) / 2, 0.5, 0.6, math.hypot(z1 - z0, y1 - y0) + 0.1, rx=-math.atan2(y1 - y0, z1 - z0), solid='metal')
            for z, y in pts[2:-2]:
                b.box('steel', x - 0.07, x + 0.07, 0, y, z - 0.07, z + 0.07, solid='metal')
            b.box('steel', x - 0.1, x + 0.1, 0.9, 1.05, -9, 9, solid='metal')
            for z in (-5, 0, 5):
                b.hook(x + (0.5 if x < -16 else -0.5), 8.2 * (1 - (z / 9.6) ** 2) + 0.2, z)
        for z in (-3.2, 3.2):
            b.box('steel', -22, -10, 6.9, 7.3, z - 0.2, z + 0.2, solid='metal')
        b.perch(-16, 7.3, 3.2)
        for x in (-23.2, -8.8):                                   # painted archway at the north end
            b.box('lantern', x - 0.5, x + 0.5, 0, 7.4, -14.6, -13.6)
        for y, w in ((7.4, 17.4), (8.9, 12.0)):
            b.box('glazed_tile', -16 - w / 2, -16 + w / 2, y, y + 0.4, -15.4, -12.8)
            b.box('lantern', -16 - w / 2 + 1, -16 + w / 2 - 1, y + 0.4, y + 1.2, -14.5, -13.7)
        b.box('lantern', -23.4, -8.6, 6.1, 7.4, -14.35, -13.85)      # its beams
        for x in (13.73, 18.27):                                  # the footbridge has a balustrade
            b.box('paver', x - 0.12, x + 0.12, 0, 0.92, -6.4, 6.4)
        b.hook(-19, 7.2, -12.6)
        b.hook(-13, 7.2, -12.6)
        for x0, x1 in ((-32, -24.4), (-7.6, 13.4), (18.6, 32)):
            s.fill(b, (x0, x1, 8.4, 16, 'N'))
            s.fill(b, (x0, x1, -16, -8.4, 'S'))
        for i in range(8):                                        # steps down to the water
            b.box('paver', 4, 10, -0.2 * i - 0.3, -0.2 * i - 0.1, 6 - 0.3 * i - 0.3, 6 - 0.3 * i)
        for x, z, t in ((-20.4, -11, 0), (-11.6, 11, 0)):
            b.prop('concrete_block', x, z, t, True)
        b.car('canal_barge', -2, 0, PI / 2, -1.6)


class Divisoria(Place):
    name, title, wall = 'divisoria', 'Divisoria night market', 'corrugated_painted'
    ground, kerb = 'market_floor_wet', 'market_floor_wet'
    colors = dict(corrugated_painted='#4f7488', market_floor_wet='#45474a', tarp_blue='#2560a8', tarp_orange='#c8672a', concrete='#8d8a82', steel='#6a6f73', jute_sack='#a98a5c', bulb='#ffcf7a')
    footprint = dict(stall_table=[2.4, 1.0, 1.2], sack_pile=[1.8, 1.1, 1.2], crate_stack=[1.4, 1.5, 1.2], concrete_block=[2.4, 1.1, 0.7], egg_trays=[0.9, 1.1, 0.7], glass_case=[1.3, 1.1, 0.6], basin_stack=[0.8, 0.9, 0.8], gas_stove=[1.1, 1.0, 0.7],
                     clothes_rail=[2.0, 1.8, 0.6], parol=[0.9, 0.9, 0.3])
    vehicle_size = dict(jeepney=[2.0, 2.6, 6.0], delivery_truck=[2.1, 2.9, 5.6])
    cars, cover, small = ('jeepney', 'delivery_truck'), ('stall_table', 'sack_pile', 'crate_stack', 'concrete_block'), ('egg_trays', 'glass_case', 'basin_stack', 'gas_stove')
    titles = {'landmark': 'Three-storey market hall with an open atrium', 'straight-a': 'Stall street', 'straight-b': 'Loading street', 'corner-a': 'Tarp corner', 'corner-b': 'Bakery corner', 'tee-a': 'Cloth tee', 'tee-b': 'Fruit tee',
              'crossing-a': 'Market crossing', 'crossing-b': 'Crossing with a light mast', 'dense-a': 'Tarp alley', 'dense-b': 'Storerooms', 'dense-c': 'Stall maze', 'plaza': 'Bus bay', 'high': 'Footbridge', 'base': 'Loading bay',
              'edge': 'Warehouse backs', 'edge-corner': 'Warehouse corner'}

    def fill(s, b, rect):
        for p in strips(rect, 8.0, b.rng):
            n = b.rng.choice((2, 2, 3))
            h = 0.4 + 3.6 * n
            b.box('concrete', p[0], p[1], 0, 4.0, p[2], p[3])
            b.box(s.wall, p[0], p[1], 4.0, h, p[2], p[3])
            slab(b, p, 'steel', 0.2, 3.1, 0.08)
            x0, x1, z0, z1, f = p
            a = 0.16
            fx, fz, dx, dz = front(p, 0.9)
            L = (z1 - z0) if dx else (x1 - x0)
            b.put('box', b.rng.choice(('tarp_blue', 'tarp_blue', 'tarp_orange')), fx, 3.25, fz, 1.9 if dx else L, 0.05, L if dx else 1.9, rx=dz * a, rz=-dx * a, solid=None)
            if b.rng.random() < 0.7:
                b.perch((x0 + x1) / 2, h, (z0 + z1) / 2)
            spread(b, p, h - 0.1)

    def over(s, b):
        for z in range(-14, 15, 4):                               # tarps strung over the alley, nothing to stand on
            b.put('box', 'tarp_blue' if z % 8 else 'tarp_orange', 0, 3.7, z, 4.6, 0.05, 3.4, rz=0.06 if z % 8 else -0.06, solid=None)
        b.box('steel', -2.4, 2.4, 7.0, 7.3, -1, 1, solid='metal')
        b.hook(0, 6.9, -1.2)
        b.hook(0, 6.9, 1.2)

    def middle(s, b):
        b.box('concrete', -2.2, 2.2, 0, 0.18, -7, 7)
        for z in (-6, 0, 6):
            b.post('steel', 0, z, 0.14, 0.18, 4.3, solid='metal')
        b.box(s.wall, -2.8, 2.8, 4.3, 4.45, -7.6, 7.6, solid='metal')
        b.hook(-3, 4.4, -4)
        b.hook(3, 4.4, 4)

    def landmark(s, b):
        b.box(s.ground, -32, 32, -0.12, 0, -16, 16)
        X, Z = 27.0, 11.5
        for y in (4.2, 8.4):                                      # two galleries round the atrium
            b.box('concrete', -X, X, y, y + 0.35, -Z, -5.6)
            b.box('concrete', -X, X, y, y + 0.35, 5.6, Z)
            b.box('concrete', -X, -21, y, y + 0.35, -5.6, 5.6)
            b.box('concrete', 21, X, y, y + 0.35, -5.6, 5.6)
            for z in (-5.7, 5.7):
                b.box('steel', -21, 21, y + 0.35, y + 1.35, z - 0.05, z + 0.05, solid='metal')
        for x in (-26.6, -21.6, -10.4, -5, 0, 5, 10.4, 21.6, 26.6):
            for z in (-11, -5.9, 5.9, 11):
                b.box('concrete', x - 0.3, x + 0.3, 0, 12.6, z - 0.3, z + 0.3)
        for x0, x1 in ((-X, -21.6), (-10.4, 10.4), (21.6, X)):    # shop walls between the gates
            for z in (-Z, Z):
                b.box(s.wall, x0, x1, 0, 4.2, z - 0.15, z + 0.15, solid='metal')
        b.roof(s.wall, -X, X, 12.9, -Z, Z, 3.0, solid='metal')
        for y0, z in ((0, -9), (4.2, 9)):                         # stairs
            b.put('box', 'concrete', 0, y0 + 2.15, z, 9.4, 0.3, 2.4, rz=0.46 if z < 0 else -0.46)
        for i in range(-4, 5):
            for z in (-3, 3):
                if abs(i * 5 + 16) > 3.4 and abs(i * 5 - 16) > 2.6:
                    b.prop('stall_table', i * 5, z, 0, True)
        for x in (-14, -7, 0, 7, 14):
            b.hook(x, 8.2, 5.3)
            b.hook(x, 4.0, -5.3)
        for x in (-24, 24):
            b.perch(x, 8.75, 0)
            b.perch(x, 4.55, 0)


class Vigan(Place):
    name, title, wall = 'vigan', 'Vigan', 'whitewash_peeling'
    ground, kerb = 'cobble_dry', 'vigan_brick'
    colors = dict(whitewash_peeling='#d9cfbb', cobble_dry='#8f877a', vigan_brick='#9c4f36', narra_wood='#5a3521', roof_tile='#8f4a33', capiz='#d9d3c2', stone='#b8a888', bark='#4d3a2a', leaf='#4e6e34')
    footprint = dict(stone_planter=[2.4, 1.05, 1.0], brick_wall=[2.6, 1.1, 0.5], wood_cart=[2.0, 1.2, 1.3], timber_stack=[2.4, 1.1, 1.0], burnay_jar=[0.8, 1.0, 0.8], jar_row=[2.0, 0.8, 0.7], wood_bench=[1.6, 0.9, 0.5], capiz_screen=[1.6, 1.9, 0.15],
                     hanging_plant=[0.6, 0.8, 0.6], iron_lamp=[0.4, 3.2, 0.4], kalesa=[1.6, 2.2, 2.6])
    vehicle_size = dict(tour_van=[1.9, 2.1, 4.8], tricycle=[1.9, 1.9, 1.9])
    cars, cover, small = ('tour_van', 'tricycle'), ('stone_planter', 'brick_wall', 'wood_cart', 'timber_stack'), ('burnay_jar', 'jar_row', 'wood_bench', 'capiz_screen')
    titles = {'landmark': 'Town watch tower and plaza (a civic tower, not a church)', 'straight-a': 'Long houses', 'straight-b': 'Long houses with a carriage door', 'corner-a': 'Corner house', 'corner-b': 'Corner with a garden wall',
              'tee-a': 'Tee', 'tee-b': 'Tee with a fountain', 'crossing-a': 'Crossing', 'crossing-b': 'Crossing with lamps', 'dense-a': 'Through the carriage door', 'dense-b': 'Pottery yard and kiln', 'dense-c': 'Four courtyards',
              'plaza': 'Fountain plaza', 'high': 'Timber gallery bridge', 'base': 'Stable yard', 'edge': 'Garden wall and houses', 'edge-corner': 'Corner pavilion'}

    def fill(s, b, rect):
        for p in strips(rect, 14.0, b.rng):
            x0, x1, z0, z1, f = p
            b.box('vigan_brick', x0, x1, 0, 3.9, z0, z1)
            b.box(s.wall, x0, x1, 3.9, 7.6, z0, z1)
            slab(b, p, 'narra_wood', 3.8, 4.0, 0.7)
            slab(b, p, 'capiz', 4.9, 6.8, 0.1)
            along = 'z' if f in 'EW' else 'x'
            deep = (x1 - x0) if along == 'z' else (z1 - z0)
            b.roof('roof_tile', x0, x1, 7.6, z0, z1, min(3.0, deep * 0.32), along, over=0.0, solid='concrete')
            fx, fz, dx, dz = front(p, 0.06)
            b.put('box', 'narra_wood', fx, 1.6, fz, 0.12 if dx else 3.0, 3.2, 3.0 if dx else 0.12, solid=None)
            spread(b, p, 7.5)
            b.perch((x0 + x1) / 2 if f in 'NS' else (x1 - 0.8 if f == 'E' else x0 + 0.8), 7.8, (z0 + z1) / 2 if f in 'EW' else (z1 - 0.8 if f == 'S' else z0 + 0.8))

    def high(s, b):
        super().high(b, mat='narra_wood')

    def middle(s, b):
        b.post('stone', 0, 0, 3.0, 0, 0.55, n=16)
        b.post('stone', 0, 0, 0.5, 0.55, 3.0, 0.3, n=12)
        b.put('dome', 'stone', 0, 3.0, 0, 1.0, 0.5, 1.0, solid=None)
        for x, z in ((-8.5, -8), (8.5, -9), (-8.5, 8.5), (8.5, 10)):
            b.tree(x, z, 4.4)

    def landmark(s, b):
        b.box(s.ground, -32, 32, -0.12, 0, -16, 16)
        b.box('stone', -9.5, 13.0, 0, 0.3, -9, 9)
        y, w = 0.3, 9.4
        for i, h in enumerate((6.5, 5.5, 4.6, 3.6)):              # four tiers
            b.box('vigan_brick' if i % 2 == 0 else s.wall, 2 - w / 2, 2 + w / 2, y, y + h, -w / 2, w / 2)
            b.box('stone', 2 - w / 2 - 0.45, 2 + w / 2 + 0.45, y + h, y + h + 0.35, -w / 2 - 0.45, w / 2 + 0.45)
            for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                b.hook(2 + sx * (w / 2 + 0.6), y + h + 0.1, sz * (w / 2 + 0.6))
            b.perch(2 + w / 2 - 0.2, y + h + 0.35, w / 2 - 0.2)
            y += h + 0.35
            w -= 1.7
        b.put('dome', 'roof_tile', 2, y, 0, 2.1, 1.8, 2.1)
        s.fill(b, (-32, -24.2, -16, 16, 'E'))
        s.fill(b, (22, 32, -16, 16, 'W'))
        for x, z in ((-7, -12.5), (9.5, -12.5), (-7, 12.5), (9.5, 12.5)):
            b.tree(x, z, 5.0, 2.1)
        for x, z in ((-6.5, -7), (-6.5, 7), (10.5, -7), (10.5, 7)):
            b.prop('stone_planter', x, z, 0, True, 0.3)
        b.prop('kalesa', -11.6, 5, 0.2, True)


class Terraces(Place):
    name, title, wall = 'terraces', 'Cordillera rice terraces', 'terrace_stone'
    ground, kerb = 'eroded_mud', 'terrace_stone'
    setback = 0.6
    colors = dict(terrace_stone='#8b8372', eroded_mud='#7a6248', paddy_water_mud='#6f8a86', rice_seedling='#7fa63f', thatch_cogon='#a88a52', timber='#6a4c30', bamboo='#b7a45a', rope='#8d7a55', stream='#7fa0a0', bark='#4d3a2a', leaf='#3f6a35')
    footprint = dict(stone_wall=[2.4, 1.1, 0.7], rice_stack=[1.8, 1.7, 1.8], log_pile=[2.4, 1.1, 1.1], boulder=[2.0, 1.4, 1.6], bamboo_fence=[2.4, 1.2, 0.15], clay_pot=[0.7, 0.8, 0.7], basket_stack=[0.9, 1.1, 0.9], rice_mortar=[0.7, 0.8, 0.7],
                     carabao_sled=[1.2, 0.8, 2.4], drying_rack=[2.2, 1.9, 0.6], fern_clump=[1.2, 0.9, 1.2])
    vehicle_size = dict(farm_tractor=[1.8, 2.3, 3.4], fuel_drums=[1.6, 1.0, 1.6])
    cars, cover, small = ('farm_tractor', 'fuel_drums'), ('stone_wall', 'rice_stack', 'log_pile', 'boulder'), ('bamboo_fence', 'clay_pot', 'basket_stack', 'rice_mortar')
    titles = {'landmark': 'Suspension bridge across the valley', 'straight-a': 'Lane between paddies', 'straight-b': 'Lane under huts', 'corner-a': 'Bend with a hut', 'corner-b': 'Bend with a spring', 'tee-a': 'Tee', 'tee-b': 'Tee with a rice store',
              'crossing-a': 'Crossing', 'crossing-b': 'Crossing with a log bridge', 'dense-a': 'Hut cluster', 'dense-b': 'Stepped paddies', 'dense-c': 'Four paths', 'plaza': 'Flooded paddy', 'high': 'Log walkway', 'base': 'Drying yard',
              'edge': 'Steep slope', 'edge-corner': 'Slope corner'}

    def hut(s, b, x, z, y, w=4.2):
        for sx in (-1, 1):
            for sz in (-1, 1):
                px, pz = x + sx * w * 0.36, z + sz * w * 0.36     # every post goes down to the step under it
                foot = max([i['y'] + i['h'] / 2 for i in b.d['items'] if i['material'] == s.wall and i['y'] + i['h'] / 2 < y + 0.01
                            and all(abs(p - i[a]) < i[e] / 2 + 0.02 for p, a, e in ((px - 0.16, 'x', 'w'), (px + 0.16, 'x', 'w'), (pz - 0.16, 'z', 'd'), (pz + 0.16, 'z', 'd')))], default=0)
                b.post('timber', px, pz, 0.16, foot, y + 1.9, solid='wood')
        b.box('timber', x - w / 2, x + w / 2, y + 1.9, y + 3.5, z - w / 2, z + w / 2, solid='wood')
        b.put('cylinder', 'thatch_cogon', x, y + 5.1, z, w * 0.86, 3.4, w * 0.86, yaw=PI / 4, sides=6, top=0.15, solid='wood')
        b.hook(x + w * 0.62, y + 3.2, z)
        b.hook(x - w * 0.62, y + 3.2, z)

    def edge(s, b, w):
        """Behind the last houses a wall too high to climb: that is where the stage ends."""
        super().edge(b, w)
        b.box(s.wall, -w / 2, w / 2 + (1.2 if w < 20 else 0), 0, 7.0, -5.7, -4.5)
        if w < 20:
            b.box(s.wall, w / 2, w / 2 + 1.2, 0, 7.0, -4.5, w / 2)

    def fill(s, b, rect):
        x0, x1, z0, z1, f = rect
        deep = (x1 - x0) if f in 'EW' else (z1 - z0)
        n = max(1, min(4, int(deep // 2.4)))
        for i in range(n):                                        # each step stands behind the last, 1.6 m higher
            q = [x0, x1, z0, z1]
            cut = deep * i / n
            q[{'E': 1, 'W': 0, 'S': 3, 'N': 2}[f]] += -cut if f in 'ES' else cut
            top = 1.6 * (i + 1)
            b.box(s.wall, q[0], q[1], 0 if i == 0 else top - 1.6, top, q[2], q[3])
            m = 0.35
            if q[1] - q[0] > 1 and q[3] - q[2] > 1:
                b.box('rice_seedling' if b.rng.random() < 0.45 else 'paddy_water_mud', q[0] + m, q[1] - m, top, top + 0.05, q[2] + m, q[3] - m, solid=None)
            fx, fz, dx, dz = front((*q, f), 0.15)
            b.hook(fx, top + 0.05, fz)
        if deep > 6 and min(x1 - x0, z1 - z0) > 6:
            fx, fz, dx, dz = front((x0, x1, z0, z1, f))
            x, z = fx - dx * deep * 0.82 if dx else (x0 + x1) / 2, fz - dz * deep * 0.82 if dz else (z0 + z1) / 2
            s.hut(b, min(max(x, x0 + 3.0), x1 - 3.0), min(max(z, z0 + 3.0), z1 - 3.0), 1.6 * n, 3.6)
        b.perch((x0 + x1) / 2, 1.6 * (n // 2 + 1), (z0 + z1) / 2)

    def over(s, b):
        for z in (-9, 9):
            b.box('timber', -2.9, 2.9, 4.6, 4.8, z - 0.8, z + 0.8, solid='wood')
            b.hook(0, 4.5, z)

    def shelter(s, b):
        for x in (-7, 0, 7):
            b.box('timber', x - 3.3, x + 3.3, 3.4, 3.6, -10.5, -3.6, solid='wood')
            b.roof('thatch_cogon', x - 3.4, x + 3.4, 3.6, -10.5, -3.6, 2.6, over=0.05, solid='wood')
            for z in (-10, -4):
                b.post('timber', x - 3.1, z, 0.18, 0, 3.4, solid='wood')
        b.post('timber', 10.1, -4, 0.18, 0, 3.4, solid='wood')

    def high(s, b):
        super().high(b, 6.6, 'timber')

    def middle(s, b):
        b.box(s.wall, -9.5, -2.6, 0, 0.5, -10, 10)
        b.box('paddy_water_mud', -9.1, -3.0, 0.5, 0.55, -9.6, 9.6, solid=None)
        b.box(s.wall, 2.6, 10, 0, 0.5, 6.4, 13)
        b.box('rice_seedling', 3.0, 9.6, 0.5, 0.55, 6.8, 12.6, solid=None)

    def landmark(s, b):
        b.box(s.ground, -32, -3.5, -0.12, 0, -16, 16)
        b.box(s.ground, 3.5, 32, -0.12, 0, -16, 16)
        b.box('boulder_bed', -3.5, 3.5, -1.3, -1.0, -16, 16)
        b.box('stream', -3.5, 3.5, -1.0, -0.6, -16, 16, solid=None)
        s.fill(b, (-32, -22.4, -16, 16, 'E'))
        s.fill(b, (22.4, 32, -16, 16, 'W'))
        for z0, z1 in ((-16, -4), (4, 16)):
            b.box(s.wall, 5, 12.8, 0, 1.6, z0, z1)
            b.box('rice_seedling', 5.4, 12.4, 1.6, 1.65, z0 + 0.4, z1 - 0.4, solid=None)
        X, Y = 24.0, 8.4
        n = 16
        sag = lambda x: Y - 1.3 * (1 - (x / X) ** 2)
        for i in range(n):
            a, c = -X + 2 * X * i / n, -X + 2 * X * (i + 1) / n
            b.put('box', 'timber', (a + c) / 2, (sag(a) + sag(c)) / 2, 0, 2 * X / n + 0.05, 0.12, 1.7, rz=math.atan2(sag(c) - sag(a), c - a), solid='wood')
        for z in (-0.95, 0.95):
            rope = lambda x: Y + 4.0 - 4.3 * (1 - (x / X) ** 2)
            for i in range(n):
                a, c = -X + 2 * X * i / n, -X + 2 * X * (i + 1) / n
                b.put('box', 'rope', (a + c) / 2, (rope(a) + rope(c)) / 2, z, math.hypot(c - a, rope(c) - rope(a)), 0.09, 0.09, rz=math.atan2(rope(c) - rope(a), c - a), solid=None)
                b.box('rope', a - 0.03, a + 0.03, sag(a), rope(a), z - 0.03, z + 0.03, solid=None)
        for sx in (-1, 1):
            for z in (-1.2, 1.2):
                b.post('timber', sx * X, z, 0.3, 0, Y + 4.4, solid='wood')
            b.box('timber', sx * X - 0.3, sx * X + 0.3, Y + 4.0, Y + 4.4, -1.6, 1.6, solid='wood')
            b.hook(sx * X, Y + 4.6, 0)
        for x in (-18, -10, -3, 3, 10, 18):
            b.hook(x, sag(x) - 0.2, 1.1 if x > 0 else -1.1)
        b.perch(-8, sag(-8) + 0.06, 0)
        b.perch(8, sag(8) + 0.06, 0)
        for x, z in ((-8, -8), (-8, 8), (-5.5, 0), (5, 2.6)):
            b.prop('boulder', x, z, x, True)


Terraces.colors['boulder_bed'] = '#6e6a60'


class Palawan(Place):
    name, title, wall = 'palawan', 'Palawan cove', 'karst_limestone'
    ground, kerb = 'coral_sand', 'coral_sand'
    colors = dict(karst_limestone='#8f938c', coral_sand='#e2d3b0', reef_shallow='#3fb3ab', lagoon='#1f8c96', bangka_paint='#d9d3c2', bamboo='#b7a45a', nipa='#9a7b48', timber='#7a5b3c', rope='#a08f68', bark='#6b5844', leaf='#4c7f3a', shrub='#3f6a35')
    footprint = dict(rock=[2.0, 1.3, 1.6], driftwood_log=[2.8, 0.9, 0.8], beached_hull=[1.1, 1.0, 3.6], sandbags=[2.2, 1.1, 0.9], fish_crate=[1.0, 0.8, 0.8], glass_floats=[0.9, 0.6, 0.9], bamboo_rack=[2.0, 1.7, 0.6], clay_jar=[0.7, 0.9, 0.7],
                     net_pile=[1.6, 0.7, 1.4], hanging_net=[3.0, 2.0, 0.2], shrub=[1.6, 1.2, 1.6])
    vehicle_size = dict(bangka=[4.2, 1.6, 8.0], fuel_drums=[1.6, 1.0, 1.6])
    cars, cover, small = ('fuel_drums',), ('rock', 'driftwood_log', 'beached_hull', 'sandbags'), ('fish_crate', 'glass_floats', 'bamboo_rack', 'clay_jar')
    titles = {'landmark': 'Karst arch with a rope route over the lagoon', 'straight-a': 'Sand lane between cliffs', 'straight-b': 'Beach hut row', 'corner-a': 'Cliff bend', 'corner-b': 'Palm bend', 'tee-a': 'Beach tee', 'tee-b': 'Tee with a rock stack',
              'crossing-a': 'Crossing', 'crossing-b': 'Crossing with a lone rock', 'dense-a': 'Cave tunnel', 'dense-b': 'Hut cluster', 'dense-c': 'Four gullies', 'plaza': 'Lagoon and jetty', 'high': 'Cliff ledge rope bridge', 'base': 'Boat camp',
              'edge': 'Cliff', 'edge-corner': 'Cliff corner'}

    def cliff(s, b, x0, x1, z0, z1, h):
        """Karst: a stepped mass with a leaning top, all inside its lot."""
        b.box(s.wall, x0, x1, 0, h * 0.42, z0, z1)
        w, d = x1 - x0, z1 - z0
        a, c = b.rng.uniform(0.02, 0.12), b.rng.uniform(0.02, 0.12)
        b.box(s.wall, x0 + w * a, x1 - w * c, h * 0.42, h * 0.75, z0 + d * c, z1 - d * a)
        r = min(w, d) * 0.40
        n = max(1, int(max(w, d) / (2.2 * r)))
        for i in range(n):
            t = (i + 0.5) / n
            x, z = (x0 + w * t, (z0 + z1) / 2) if w > d else ((x0 + x1) / 2, z0 + d * t)
            k = b.rng.uniform(0.85, 1.12)
            b.put('cylinder', s.wall, x, h * (0.75 + 0.14 * k), z, r, h * 0.28 * k, r, sides=9, top=r * 0.35, yaw=b.rng.uniform(0, 1))
            b.put('leaves', 'shrub', x, h * (0.76 + 0.28 * k), z, r * 0.5, r * 0.3, r * 0.5, solid=None)

    def hut(s, b, x0, x1, z0, z1, f):
        for x in (x0 + 0.3, x1 - 0.3):
            for z in (z0 + 0.3, z1 - 0.3):
                b.post('timber', x, z, 0.12, 0, 0.8, solid='wood')
        b.box('timber', x0, x1, 0.7, 0.85, z0, z1, solid='wood')
        b.box('bamboo', x0 + 0.5, x1 - 0.5, 0.85, 3.3, z0 + 0.5, z1 - 0.5, solid='wood')
        b.roof('nipa', x0, x1, 3.3, z0, z1, 2.4, 'z' if f in 'EW' else 'x', over=0.0, solid='wood')

    def fill(s, b, rect):
        for p in strips(rect, 9.0, b.rng):
            x0, x1, z0, z1, f = p
            w, d = x1 - x0, z1 - z0
            hutty = b.d['name'] in ('straight-b', 'corner-b', 'dense-b', 'tee-a', 'base') and b.rng.random() < 0.6
            if hutty and min(w, d) > 4.5:
                m = 0.8
                s.hut(b, x0 + m, x1 - m, z0 + m, z1 - m, f)
                fx, fz, dx, dz = front(p, -0.5)
                b.hook(fx, 3.6, fz)
                b.tree(x0 + 0.5, z0 + 0.5, b.rng.uniform(6, 8), palm=True)
            else:
                h = b.rng.uniform(9, 15) if b.d['role'] != 'edge' else b.rng.uniform(14, 20)
                s.cliff(b, x0, x1, z0, z1, h)
                fx, fz, dx, dz = front(p, 0.2)
                b.hook(fx, h * 0.42, fz)
                b.perch(fx - dx * 0.9, h * 0.42, fz - dz * 0.9)

    def over(s, b):                                               # the tunnel: rock over the path for 14 m
        b.box(s.wall, -2.6, 2.6, 4.0, 7.5, -7, 7)
        b.hook(0, 3.9, -7.2)
        b.hook(0, 3.9, 7.2)

    def shelter(s, b):
        b.box('timber', -9.5, 9.5, 3.4, 3.6, -10.5, -3.6, solid='wood')
        b.roof('nipa', -9.5, 9.5, 3.6, -10.5, -3.6, 2.4, over=0.0, solid='wood')
        for x in (-9.2, -4.6, 4.6, 9.2):
            b.post('timber', x, -4, 0.2, 0, 3.4, solid='wood')

    def high(s, b):
        super().high(b, 7.0, 'timber')

    def floor(s, b, sides):
        if b.d['name'] == 'plaza':                                # sand round a lagoon that opens to the west
            for r in ((2.5, 16, -16, 16), (-2.5, 2.5, -16, 16), (-16, -2.5, -16, -11), (-16, -2.5, 11, 16)):
                b.box(s.ground, r[0], r[1], -0.12, 0, r[2], r[3])
            b.box('coral_sand', -16, -2.5, -1.7, -1.5, -11, 11)
            b.box('reef_shallow', -16, -2.5, -1.5, -0.35, -11, 11, solid=None)
        else:
            b.box(s.ground, -16, 16, -0.12, 0, -16, 16)

    def lots(s, sides):
        got = super().lots(sides)
        return got

    def middle(s, b):
        b.box('timber', -12.5, -2.0, 0.0, 0.15, -1.3, 1.3, solid='wood')
        for x in (-12, -9, -6, -3.4):
            for z in (-1.2, 1.2):
                b.post('timber', x, z, 0.14, -1.6, 0.9, solid='wood')
        b.car('bangka', -8.0, 5.2, PI / 2, -0.5)
        for x, z in ((6.4, -11.5), (7, 11.8)):
            b.tree(x, z, 7.5, palm=True)

    def landmark(s, b):
        b.box(s.ground, -32, -7.5, -0.12, 0, -16, 16)
        b.box(s.ground, 13, 19, -0.12, 0, -16, 16)
        b.box(s.ground, 27, 32, -0.12, 0, -16, 16)
        b.box('coral_sand', -7.5, 27, -2.6, -2.4, -16, 16)
        b.box('lagoon', -7.5, 13, -2.4, -0.4, -16, 16, solid=None)
        b.box('lagoon', 19, 27, -2.4, -0.4, -16, 16, solid=None)
        s.cliff(b, -32, -23, -16, 16, 13)
        for x0, x1, h in ((3.5, 11.5, 11), (20.5, 29.5, 12)):      # the legs of the arch
            b.box(s.wall, x0, x1, -2.4, h, -5.5, 5.5)
            b.box(s.wall, x0 - 0.9, x1 + 0.9, 2.5, h * 0.6, -6.6, 6.6)
        for i in range(8):                                        # the span
            a = PI * (i + 0.5) / 8
            b.put('box', s.wall, 16 - math.cos(a) * 9.5, 9.6 + math.sin(a) * 5.0, 0, 4.6, 4.4, 9 - math.sin(a) * 2, rz=PI / 2 - a)
        for x, y, z in ((13.6, 9.6, 4.2), (18.4, 9.6, -4.2), (16, 11.9, 3.7), (16, 11.9, -3.7), (3, 6.4, 6.9), (3, 6.4, -6.9), (-22.6, 5.5, -9), (-22.6, 5.5, 9), (-9, 8.6, 0)):
            b.hook(x, y, z)
        for sx, z in ((-9.0, 0),):                                # post for the rope route
            b.post('timber', sx, z, 0.25, 0, 8.6, solid='wood')
        b.put('box', 'rope', -3.0, 7.8, 0, 12.2, 0.08, 0.08, rz=-0.13, solid=None)
        b.perch(16, 16.9, 0)
        b.perch(3.2, 6.6, 6.2)
        b.car('bangka', -2.0, 9.5, 0.3, -0.5)
        for x, z in ((-20.6, -10), (-11.4, 10)):
            b.prop('rock', x, z, 0.4, True)
        b.tree(-10, -12, 7.5, palm=True)
        b.tree(-9.5, 13, 8.2, palm=True)


class Laot(Place):
    name, title, wall = 'laot', 'Laot stilt village', 'nipa_wall'
    road, path, setback = 6.0, 2.2, 0.0
    ground, kerb = 'driftwood_plank', 'driftwood_plank'
    colors = dict(driftwood_plank='#9b8a72', nipa_wall='#a5834e', nipa_roof='#7d6238', sea='#1f5f86', barnacle_post='#5e5648', sail_striped='#d0402f', sail_yellow='#e2b53a', timber='#6d5238', rope='#a08f68', yero='#8b6a55')
    footprint = dict(water_tank=[1.4, 1.6, 1.4], crate_stack=[1.4, 1.5, 1.2], boat_hull_upturned=[1.2, 0.9, 3.4], plank_stack=[2.6, 1.0, 1.0], fish_basket=[0.8, 0.7, 0.8], clay_jar=[0.7, 0.9, 0.7], drying_rack=[2.2, 1.7, 0.6], bamboo_screen=[1.8, 1.8, 0.15],
                     hanging_fish=[2.4, 0.8, 0.3], hanging_net=[3.0, 2.0, 0.2], seaweed_line=[4.0, 0.6, 0.3])
    vehicle_size = dict(motorboat=[2.0, 1.4, 6.0], vinta=[4.6, 6.0, 7.5])
    cars, cover, small = (), ('water_tank', 'crate_stack', 'boat_hull_upturned', 'plank_stack'), ('fish_basket', 'clay_jar', 'drying_rack', 'bamboo_screen')
    titles = {'landmark': 'Two-level wooden market on posts', 'straight-a': 'Main walkway', 'straight-b': 'Walkway with drying racks', 'corner-a': 'Corner deck', 'corner-b': 'Corner with a boat ramp', 'tee-a': 'Tee deck', 'tee-b': 'Tee with a tank tower',
              'crossing-a': 'Crossing deck', 'crossing-b': 'Crossing with a mast', 'dense-a': 'House over the walkway', 'dense-b': 'Fish pens', 'dense-c': 'Four walkways', 'plaza': 'Boat basin', 'high': 'Mast bridge', 'base': 'Boat shed',
              'edge': 'Open sea and a reef line', 'edge-corner': 'Reef corner'}
    SEA = -2.4

    def sea(s, b, x0=-16, x1=16, z0=-16, z1=16):
        b.box('sea', x0, x1, s.SEA - 0.4, s.SEA, z0, z1, solid=None)

    def deck(s, b, x0, x1, z0, z1, y=0.):
        b.box(s.ground, x0, x1, y - 0.14, y, z0, z1, solid='wood')
        nx, nz = max(1, round((x1 - x0) / 5)), max(1, round((z1 - z0) / 5))
        for i in range(nx + 1):
            for j in range(nz + 1):
                b.post('barnacle_post', x0 + 0.25 + (x1 - x0 - 0.5) * i / nx, z0 + 0.25 + (z1 - z0 - 0.5) * j / nz, 0.17, s.SEA - 1.4, y - 0.14, n=7, solid='wood')

    def floor(s, b, sides):
        s.sea(b)
        w = [dict(road=s.road, path=s.path, wall=0)[k] for k in sides]
        c = max(w)
        s.deck(b, -c, c, -c, c)
        for k, (sx, sz) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            if w[k] and c < 16:
                if sz:
                    s.deck(b, -w[k], w[k], *sorted((sz * c, sz * 16)))
                else:
                    s.deck(b, *sorted((sx * c, sx * 16)), -w[k], w[k])

    def house(s, b, x0, x1, z0, z1, f, y=0.):
        s.deck(b, x0, x1, z0, z1, y)
        m = 0.7
        b.box(s.wall, x0 + m, x1 - m, y, y + 2.9, z0 + m, z1 - m, solid='wood')
        b.roof('nipa_roof', x0, x1, y + 2.9, z0, z1, min(2.8, 0.4 * min(x1 - x0, z1 - z0)), 'z' if f in 'EW' else 'x', over=0.0, solid='wood')
        fx, fz, dx, dz = front((x0, x1, z0, z1, f), 0.1)
        b.hook(fx, y + 3.0, fz)

    def fill(s, b, rect):
        for p in strips(rect, 8.0, b.rng):
            x0, x1, z0, z1, f = p
            if min(x1 - x0, z1 - z0) < 3.4 or b.rng.random() < 0.22:
                continue                                          # open water between houses
            deep = 7.5
            if f == 'E': x0 = max(x0, x1 - deep)
            if f == 'W': x1 = min(x1, x0 + deep)
            if f == 'S': z0 = max(z0, z1 - deep)
            if f == 'N': z1 = min(z1, z0 + deep)
            g = 0.25
            s.house(b, x0 + (g if f != 'W' else 0), x1 - (g if f != 'E' else 0), z0 + (g if f != 'N' else 0), z1 - (g if f != 'S' else 0), f, b.rng.choice((0., 0., 0.45)))

    def over(s, b):
        b.box(s.wall, -3.2, 3.2, 3.6, 6.2, -4, 4, solid='wood')
        b.roof('nipa_roof', -3.2, 3.2, 6.2, -4, 4, 2.2, 'z', over=0.4, solid='wood')
        for x in (-2.9, 2.9):
            for z in (-3.7, 3.7):
                b.post('barnacle_post', x, z, 0.2, s.SEA - 1.4, 3.6, solid='wood')
        b.hook(0, 3.5, -4.3)
        b.hook(0, 3.5, 4.3)

    def shelter(s, b):
        s.deck(b, -10, 10, -11, -5.9)
        b.box('timber', -9.8, 9.8, 3.5, 3.7, -11, -3.4, solid='wood')
        b.roof('yero', -9.8, 9.8, 3.7, -11, -3.4, 2.0, over=0.0, solid='metal')
        for x in (-9.5, -4.7, 4.7, 9.5):
            b.post('timber', x, -5.2 if abs(x) < 6 else -6.3, 0.18, 0, 3.5, solid='wood')

    def high(s, b):
        super().high(b, 6.6, 'timber')

    def middle(s, b):
        s.deck(b, 8, 16, 7.5, 14.5)
        s.deck(b, 6, 8, 6.0, 9.5)
        b.car('vinta', -11.2, -9, 0.4, s.SEA)
        b.car('motorboat', -10.5, 9.5, 0.1, s.SEA)
        for x, z in ((-6.4, 0), (6.0, -6.2)):
            b.post('timber', x, z, 0.16, s.SEA - 1.4, 7.0, solid='wood')
            b.hook(x, 7.1, z)

    def edge(s, b, w):
        s.sea(b, -w, w, -4.5, 4.5)
        for i in range(max(2, int(w / 2.4))):
            x = b.rng.uniform(-w + 1.5, w - 1.5)
            b.put('dome', 'barnacle_post', x, s.SEA - 0.1, b.rng.uniform(-2.6, 2.6), b.rng.uniform(0.7, 1.7), b.rng.uniform(0.5, 1.6), 1, solid='concrete')
        for i in range(int(w // 2) + 1):                          # a net fence marks the end
            b.post('barnacle_post', -w + 0.3 + (2 * w - 0.6) * i / max(1, int(w // 2)), 3.8, 0.14, s.SEA - 1.4, 0.8, solid='wood')
        b.box('rope', -w, w, 0.4, 0.46, 3.77, 3.83, solid=None)

    def landmark(s, b):
        s.sea(b, -32, 32)
        s.deck(b, -22, -10, -16, 16)
        s.deck(b, 13.8, 18.2, -16, 16)
        s.deck(b, -10, 13.8, -9, 9)
        s.deck(b, 18.2, 28, -9, 9)
        for x in (-9.6, -4.8, 0, 4.8, 9.6, 13.4, 18.8, 23.4, 27.6):
            for z in (-8.6, -4, 4, 8.6):
                b.post('timber', x, z, 0.18, 0, 8.0, solid='wood')
        for z0, z1 in ((-9, -3.6), (3.6, 9)):                     # upper floor round an open middle
            b.box(s.ground, -10, 28, 4.0, 4.16, z0, z1, solid='wood')
            b.box('timber', -10, 28, 5.0, 5.1, (z1 if z1 < 0 else z0) - 0.05, (z1 if z1 < 0 else z0) + 0.05, solid='wood')
        b.box(s.ground, 21, 28, 4.0, 4.16, -3.6, 3.6, solid='wood')
        b.put('box', 'timber', -5.4, 2.05, -2.6, 8.4, 0.18, 1.6, rz=0.5, solid='wood')
        b.roof('nipa_roof', -10, 28, 8.0, -9, 9, 4.0, over=0.4, solid='wood')
        for x in (-6, 3, 12, 21):
            b.hook(x, 7.8, 9.6)
            b.hook(x, 7.8, -9.6)
        b.perch(24, 4.16, 0)
        b.perch(0, 4.16, 6)
        b.perch(0, 4.16, -6)
        s.fill(b, (-32, -22, -16, 16, 'E'))
        for x, z in ((-4, 1.2), (2.5, -1.5), (9, 1.4), (-20, 9), (-12, -9)):
            b.prop(s.cover[b.rng.randrange(4)], x, z, 0, True)
        b.car('vinta', 5, 13, 1.2, s.SEA)
        b.car('motorboat', 24.5, -13, 1.6, s.SEA)


class Abo(Place):
    name, title, wall = 'abo', 'Abo, under the volcano', 'scorched_plaster'
    ground, kerb = 'volcanic_ash', 'volcanic_ash'
    colors = dict(scorched_plaster='#8a8178', volcanic_ash='#6b6763', ash_dusted_yero='#7d7772', lava_rock='#3a3534', lava='#ff6a1c', tent='#6f7a5a', stone='#77706a', steel='#6d6f70', bark='#3a332c')
    footprint = dict(sandbags=[2.2, 1.1, 0.9], lava_boulder=[2.0, 1.5, 1.7], buried_car=[1.9, 1.1, 4.2], concrete_block=[2.4, 1.1, 0.7], school_desk=[0.7, 0.8, 0.6], water_drum=[0.6, 0.9, 0.6], window_frame=[1.4, 1.4, 0.12], relief_boxes=[1.2, 1.0, 1.0],
                     hanging_wire=[6.0, 0.8, 0.4], dead_tree=[1.6, 4.5, 1.6])
    vehicle_size = dict(bus=[2.5, 3.1, 10.5], gas_tank_trailer=[2.4, 3.0, 8.0], jeepney=[2.0, 2.6, 6.0])
    cars, cover, small = ('jeepney',), ('sandbags', 'lava_boulder', 'buried_car', 'concrete_block'), ('school_desk', 'water_drum', 'window_frame', 'relief_boxes')
    titles = {'landmark': 'Half-buried stone watch tower in dark ash (a civic tower, not a church)', 'straight-a': 'Ash street', 'straight-b': 'Street with a lava channel', 'corner-a': 'Buried corner', 'corner-b': 'Corner with a fallen roof', 'tee-a': 'Tee',
              'tee-b': 'Tee with a cracked road', 'crossing-a': 'Crossing', 'crossing-b': 'Crossing with a fallen mast', 'dense-a': 'School corridor', 'dense-b': 'Buried yards', 'dense-c': 'Four alleys', 'plaza': 'Bus yard', 'high': 'Pipe walkway', 'base': 'Relief camp',
              'edge': 'Ash slope', 'edge-corner': 'Ash slope corner'}

    def drift(s, b, x, z, r, h):
        b.put('dome', 'volcanic_ash', x, 0, z, r, h, r, solid=None)

    def fill(s, b, rect):
        for p in strips(rect, 8.5, b.rng):
            x0, x1, z0, z1, f = p
            n = b.rng.choice((1, 2, 2))
            h = 0.3 + 3.3 * n
            b.box(s.wall, x0, x1, 0, h, z0, z1)
            deep = (x1 - x0) if f in 'EW' else (z1 - z0)
            if b.rng.random() < 0.5:
                b.roof('ash_dusted_yero', x0, x1, h, z0, z1, min(2.0, deep * 0.25), 'z' if f in 'EW' else 'x', over=0.0, solid='metal')
            else:
                b.box('volcanic_ash', x0 + 0.3, x1 - 0.3, h, h + 0.35, z0 + 0.3, z1 - 0.3)
                b.perch((x0 + x1) / 2, h + 0.35, (z0 + z1) / 2)
            fx, fz, dx, dz = front(p, 0.0)
            t = b.rng.uniform(-0.25, 0.25)
            s.drift(b, fx + (0 if dx else t * (x1 - x0)), fz + (0 if dz else t * (z1 - z0)), 1.6, b.rng.uniform(0.6, 1.3))
            spread(b, p, h - 0.1)

    def middle(s, b):
        b.car('bus', 7.4, -4.4, PI / 2)
        b.car('gas_tank_trailer', -5.6, -11.2, 1.45)
        for z in (-7, 3):
            b.box('steel', -10.8, -8.2, 3.6, 3.75, z - 3, z + 3, solid='metal')
            for q in (z - 2.6, z + 2.6):
                b.post('steel', -8.5, q, 0.12, 0, 3.6, solid='metal')
        b.hook(-8.0, 3.7, 0)
        b.hook(-8.0, 3.7, 6)

    def shelter(s, b):
        for x in (-6.4, 0, 6.4):
            b.box('tent', x - 3.1, x + 3.1, 3.2, 3.32, -10.5, -3.6, solid='wood')
            b.roof('tent', x - 3.1, x + 3.1, 3.32, -10.5, -3.6, 1.6, over=0.0, solid='wood')
            for z in (-10.2, -3.9):
                b.post('steel', x - 3.0, z, 0.08, 0, 3.2, solid='metal')
                b.post('steel', x + 3.0, z, 0.08, 0, 3.2, solid='metal')

    def edge(s, b, w):
        b.box(s.ground, -w, w, -0.12, 0, -4.5, 4.5)
        for i in range(4):                                        # a slope too steep to climb, in steps
            b.box('volcanic_ash' if i % 2 else 'lava_rock', -w, w, 2.4 * i, 2.4 * (i + 1), -4.5, 2.6 - 1.6 * i)

    def landmark(s, b):
        b.box(s.ground, -32, 32, -0.12, 0, -16, 16)
        for i, (r, h) in enumerate(((12.5, 1.2), (9.5, 2.4), (6.8, 3.4))):
            b.post('volcanic_ash', 2, 0, r, 0, h, r * 0.82, n=18)
        lean = 0.07
        y, w = 1.5, 8.0
        x = 2.0
        for i, h in enumerate((7.0, 5.2, 3.8)):
            b.put('box', 'stone', x + math.sin(-lean) * -h / 2, y + h / 2, 0, w, h, w, rz=-lean)
            x += math.sin(lean) * h
            y += h * math.cos(lean)
            b.put('box', 'stone', x, y + 0.1, 0, w + 0.8, 0.45, w + 0.8, rz=-lean)
            for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                b.hook(x + sx * (w / 2 + 0.7), y + 0.15 - sx * lean * w / 2, sz * (w / 2 + 0.7))
            b.perch(x - w / 2 + 0.4, y + 0.6, w / 2 - 0.4)
            w -= 1.5
        b.put('dome', 'volcanic_ash', x, y + 0.2, 0, 2.2, 1.2, 2.2, solid=None)
        s.fill(b, (-32, -24.2, -16, 16, 'E'))
        b.box('lava_rock', 24, 32, 0, 1.3, -16, 16)
        b.box('lava', 26.6, 28.4, 1.3, 1.36, -16, 16, solid=None)
        for q, z in ((-10.8, -8), (-10.8, 9), (12.6, -12.4), (12.6, 12.4)):
            b.prop('lava_boulder', q, z, z, True)
        b.car('jeepney', -20.4, 6, 0.1)


PLACES = {c.name: c for c in (Binondo, Divisoria, Vigan, Terraces, Palawan, Laot, Abo)}


# ------------------------------------------------------------------ checks, so a plan can be trusted
def inside(s, x, y, z, grow=0.):
    """Whether a point is in a solid."""
    px, py, pz = x - s['x'], y - s['y'], z - s['z']
    c, n = math.cos(-s['yaw']), math.sin(-s['yaw'])
    px, pz = c * px + n * pz, -n * px + c * pz
    c, n = math.cos(-s['rx']), math.sin(-s['rx'])
    py, pz = c * py - n * pz, n * py + c * pz
    c, n = math.cos(-s['rz']), math.sin(-s['rz'])
    px, py = c * px - n * py, n * px + c * py
    if abs(py) > s['hy'] + grow:
        return False
    return math.hypot(px, pz) <= s['hx'] + grow if s['round'] else abs(px) <= s['hx'] + grow and abs(pz) <= s['hz'] + grow


def check(plan):
    """Every opening can be walked, has a floor, and nothing leaves its block."""
    bad = []
    for m in plan['modules']:
        say = lambda t: bad.append(f"{plan['location']}/{m['name']}: {t}")
        W, D = m['size'][0] / 2, m['size'][1] / 2
        for i in m['items']:
            if i['shape'] == 'box' and not i['rx'] and not i['rz'] and not i['yaw'] and (abs(i['x']) + i['w'] / 2 > W + 0.02 or abs(i['z']) + i['d'] / 2 > D + 0.02) and not (m['role'] == 'edge' and i['h'] > 6):
                say(f"{i['material']} box leaves the block at {round(i['x'], 1)}, {round(i['z'], 1)}")
        walks = []
        if m['role'] == 'landmark':
            walks = [([(-16, z) for z in frange(-15.8, 15.8)], 1.2), ([(16, z) for z in frange(-15.8, 15.8)], 0.6)]
        elif m['sides']:
            for k, (dx, dz) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
                if m['role'] == 'base' and k == 2:                # round either end of the screen
                    walks += [([(0, z) for z in frange(7, 15.8)], 1.2)] + [([(x, z) for z in frange(0, 7.2)], 0.5) for x in (-5.5, 5.5)] + [([(x, 6.8) for x in frange(-5.5, 5.5)], 0.5)]
                elif m['sides'][k] != 'wall':
                    walks.append(([(dx * t, dz * t) for t in frange(3.4 if m['role'] == 'plaza' else 0, 15.8)], 1.2 if m['sides'][k] == 'road' else 0.6))
        for line, half in walks:
            for x, z in line:
                along = line[0][0] == line[-1][0]
                for o in (-half, 0, half):
                    p, q = (x + o, z) if along else (x, z + o)
                    for y in (0.7, 1.2, 1.8):
                        hit = next((s for s in m['solids'] if inside(s, p, y, q)), None)
                        if hit:
                            say(f'way blocked at {round(p, 1)}, {round(q, 1)}')
                            break
                    if not any(inside(s, p, -0.05, q) or inside(s, p, -0.12, q) or inside(s, p, 0.1, q) or inside(s, p, 0.3, q) for s in m['solids']):      # a road may lie a hand below the walks
                        say(f'no floor at {round(p, 1)}, {round(q, 1)}')
                    for v in m['props'] + m['vehicles']:
                        w, _, d = {**plan['footprint'], **plan['vehicle_size']}[v.get('id') or v['kind']]
                        c, n = math.cos(v['yaw']), math.sin(v['yaw'])
                        a, e = c * (p - v['x']) - n * (q - v['z']), n * (p - v['x']) + c * (q - v['z'])
                        if abs(a) < w / 2 and abs(e) < d / 2 and -1 < v['y'] < 2.3:
                            say(f"{v.get('id') or v['kind']} in the way at {round(p, 1)}, {round(q, 1)}")
        for h in m['hooks']:
            if any(inside(s, h['x'], h['y'], h['z'], -0.02) for s in m['solids']):
                say(f"hook inside a solid at {[round(h[k], 1) for k in 'xyz']}")
            if abs(h['x']) > W + 0.8 or abs(h['z']) > D + 0.8:
                say('hook outside the block')
        need = dict(landmark=6, road=4, dense=4, high=6).get(m['role'], 0)
        if len(m['hooks']) < need:
            say(f"only {len(m['hooks'])} hook points, needs {need}")
        for p in m['spawns'][1]:
            if any(inside(s, p['x'], p['y'] + 1, p['z']) for s in m['solids']):
                say('start point inside a solid')
            if not any(s['y'] > 3 and inside({**s, 'y': 5, 'hy': 9}, p['x'], 5, p['z']) for s in m['solids']):
                say('start point can be seen from above')
    return sorted(set(bad))


def frange(a, b, step=0.4):
    n = int((b - a) / step)
    return [a + (b - a) * i / n for i in range(n + 1)]


def bases(plan, seeds=range(1, 101)):
    """Stages in which someone at one start can see someone at the other, eye to eye. Uses the street nets of Vigan's stage.json."""
    import sabit_nets as nets
    M = {m['name']: m for m in plan['modules']}
    seen = []
    for seed in seeds:
        S = nets.stage(str(seed))
        solids, starts = [], [[], []]

        def place(name, x, z, q, team=None):
            c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][q]
            for b in M[name]['solids']:
                if abs(b['y'] - 1.6) < b['hy'] + abs(math.sin(b['rx'])) * b['hz'] + abs(math.sin(b['rz'])) * b['hx']:
                    solids.append((x + b['x'] * c - b['z'] * s, z + b['x'] * s + b['z'] * c, b['yaw'] - q * PI / 2, b['hx'], b['hz']))
            if team is not None:
                starts[team] = [(x + p['x'] * c - p['z'] * s, z + p['x'] * s + p['z'] * c) for p in M[name]['spawns'][1]]
        place('landmark', (S['gate'] + S['postern'] - 4) * 16, 0, 0 if S['gate'] < S['postern'] else 2)
        for i, (name, need) in enumerate(S['cells']):
            if name not in ('gate', 'postern'):
                place(name, (i % 5 - 2) * 32, (i // 5 - 2) * 32, nets.turned([w[0] for w in M[name]['sides']], need), (i < 5) if name == 'base' else None)

        def clear(a, b):
            for x, z, yaw, hx, hz in solids:
                c, s = math.cos(yaw), math.sin(yaw)
                p, d = ((a[0] - x) * c - (a[1] - z) * s, (a[0] - x) * s + (a[1] - z) * c), ((b[0] - a[0]) * c - (b[1] - a[1]) * s, (b[0] - a[0]) * s + (b[1] - a[1]) * c)
                t0, t1 = 0., 1.
                for o, v, h in ((p[0], d[0], hx), (p[1], d[1], hz)):
                    if abs(v) < 1e-9:
                        if abs(o) > h:
                            t1 = -1.
                        continue
                    u, w = sorted(((-h - o) / v, (h - o) / v))
                    t0, t1 = max(t0, u), min(t1, w)
                if t0 < t1:
                    return False
            return True
        if any(clear(a, b) for a in starts[0] for b in starts[1]):
            seen.append(seed)
    return seen


def tidy(v):
    return round(v, 3) if isinstance(v, float) else {k: tidy(q) for k, q in v.items()} if isinstance(v, dict) else [tidy(q) for q in v] if isinstance(v, list) else v


if __name__ == '__main__':
    wrong = 0
    for n in sys.argv[1:] or PLACES:
        plan = tidy(PLACES[n]().build())
        d = os.path.join(OUT, n, 'blockout')
        os.makedirs(d, exist_ok=True)
        json.dump(plan, open(os.path.join(d, 'modules.json'), 'w'), separators=(',', ':'))
        bad = check(plan)
        seen = bases(plan)
        if seen:
            bad.append(f'{n}: the bases can see each other in stages {seen}')
        wrong += len(bad)
        print(n, len(plan['modules']), 'blocks', sum(len(m['items']) for m in plan['modules']), 'shapes', len(bad), 'problems')
        for b in bad[:20]:
            print('   ', b)
    sys.exit(bool(wrong))
