"""Block plans for the eight stages after Abo: treetops, four malls, BGC, the zoo and the ocean park. Same format and checks as make_plans.py.

    python make_more_plans.py                  # every location
    python make_more_plans.py treetops bgc     # some

Writes stages/<location>/blockout/modules.json, brief.json, looks.json and sky/, and handoff/prompts/<location>.md. What the places are like is in gemini/NEW_STAGES_PLAN.md.
"""
import json
import math
import os
import shutil
import sys

from make_plans import OUT, PI, Block, Place, bases, check, front, inside, lots, spread, slab, strips, tidy
from more_stages import STAGES



def beam(b, mat, p, q, w, h, solid='wood'):
    """A straight piece from p to q (the middle of its ends)."""
    dx, dy, dz = (q[k] - p[k] for k in range(3))
    flat = math.hypot(dx, dz)
    b.put('box', mat, (p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2, w, h, math.hypot(flat, dy), yaw=math.atan2(dx, dz), rx=-math.atan2(dy, flat), solid=solid)


def ring(b, mat, cx, cz, r0, r1, y0, y1, n=16, solid='concrete', gaps=()):
    """A flat ring of boxes. gaps: pairs of angles in degrees to leave open, 0 is south."""
    r, deep = (r0 + r1) / 2, r1 - r0
    for i in range(n):
        a = (i + 0.5) / n * 2 * PI
        if any(g <= math.degrees(a) <= h for g, h in gaps):
            continue
        b.put('box', mat, cx + math.sin(a) * r, (y0 + y1) / 2, cz + math.cos(a) * r, 2 * r1 * math.tan(PI / n), y1 - y0, deep, yaw=a, solid=solid)


# ------------------------------------------------------------------ malls
class Mall(Place):
    """Halls 12 m wide between shops on several floors, with galleries over the shop fronts and a glass roof."""
    wall_hooks, beams = False, 1.5
    storey, floors, roofed = 4.5, 3, True
    ground, kerb, mast = 'terrazzo', 'terrazzo', 'steel'
    wall = 'mall_wall'
    glass = 'shop_glass'
    posts = True                                            # posts under the outer edge of the galleries

    @property
    def top(s):
        return s.storey * s.floors

    def floor(s, b, sides):
        b.box(s.ground, -16, 16, -0.12, 0, -16, 16)
        s.lid(b, 16)

    def lid(s, b, w):
        if not s.roofed:
            return
        y = s.top + 2.2
        b.box('glass_roof', -w, w, y, y + 0.12, -16, 16, solid='glass')
        for z in (-12, -4, 4, 12):
            b.box('steel', -w, w, y - 0.5, y, z - 0.12, z + 0.12, solid='metal')

    def shop(s, b, p, floors=None):
        """One shop front per floor: glass, a sign band, and the gallery of the floor above it."""
        x0, x1, z0, z1, f = p
        n = floors or s.floors
        b.box(s.wall, x0, x1, 0, n * s.storey + (2.2 if s.roofed and n == s.floors else 0), z0, z1)      # up to the roof: nobody flies behind the shops
        for k in range(n):
            y = k * s.storey
            slab(b, p, s.glass, y + 0.35, y + 3.2, 0.06)
            slab(b, p, 'sign', y + 3.3, y + 4.0, 0.18)
            if k:
                slab(b, p, 'gallery', y - 0.3, y, 2.2, 'concrete')
                if b.d['role'] != 'dense':                      # in the narrow halls the two galleries meet: one floor, no rails
                    s.rail(b, p, y)

    def rail(s, b, p, y):
        """Glass rail at the outer edge of a gallery, open where an escalator lands."""
        x0, x1, z0, z1, f = p
        cut = getattr(b, 'cut', None)
        if cut and f == 'E' and cut[0] == y and z0 < cut[2] and z1 > cut[1]:
            for a, c in ((z0, cut[1]), (cut[2], z1)):
                if c - a > 0.2:
                    slab(b, (x0, x1, a, c, f), 'rail_glass', y, y + 1.05, 0.06, 'glass', off=2.1)
            return
        slab(b, p, 'rail_glass', y, y + 1.05, 0.06, 'glass', off=2.1)

    def stand(s, b, p, last=False):
        """A post from the hall floor to the top gallery where a shop front begins, and one where the last of a row ends."""
        x0, x1, z0, z1, f = p
        if not s.posts or b.d['role'] == 'dense':
            return
        for t in (0, 1) if last else (0,):
            x = {'E': x1 + 1.95, 'W': x0 - 1.95}.get(f, (x0 + 0.25, x1 - 0.25)[t])
            z = {'S': z1 + 1.95, 'N': z0 - 1.95}.get(f, (z0 + 0.25, z1 - 0.25)[t])
            cut = getattr(b, 'cut', None)
            if cut and f == 'E' and cut[1] - 0.5 < z < cut[2] + 0.5:
                z = cut[2] + 0.6
            b.post('steel', x, z, 0.13, 0, (s.floors - 1) * s.storey - 0.3, n=12, solid='metal')

    def fill(s, b, rect):
        x0, x1, z0, z1, f = rect
        for p in strips(rect, 8.0, b.rng):
            s.shop(b, p)
            s.stand(b, p, p[3] == z1 if f in 'EW' else p[1] == x1)
            fx, fz, dx, dz = front(p, 2.4)
            for k in range(1, s.floors):
                b.hook(fx, k * s.storey - 0.4, fz)
            if s.wall_hooks:                                    # two floors only: the rest go high on the wall above the gallery
                fx, fz, dx, dz = front(p, 0.3)
                b.hook(fx, s.top - 0.4, fz)
            fx, fz, dx, dz = front(p, 1.0)
            b.perch(fx, (s.floors - 1) * s.storey, fz)

    def escalator(s, b, x=-5.2, z0=-2.6, z1=-10.4):
        """From the hall to the first gallery, on the north-west side."""
        beam(b, 'steel', (x, -0.1, z0), (x, s.storey - 0.1, z1), 1.4, 0.3, 'metal')
        for q in (x - 0.72, x + 0.72):
            beam(b, 'rail_glass', (q, 0.55, z0), (q, s.storey + 0.55, z1), 0.06, 0.9, None)
        b.box('gallery', -6.0, x + 0.7, s.storey - 0.3, s.storey, z1 - 1.5, z1 + 0.02)

    def dress(s, b, sides):
        super().dress(b, sides)
        for x, z in ((0, -9), (0, 9)) if s.roofed else ():
            b.hook(x, s.top + s.beams, z)

    def start(s, b, name):
        if name in ('straight-a', 'straight-b', 'crossing-a', 'crossing-b', 'tee-a', 'tee-b'):
            b.cut = (s.storey, -11.9, -10.4)
            s.escalator(b)

    def high(s, b):
        """A glass bridge between the galleries."""
        y = s.storey
        b.box('gallery', -6.0, 6.0, y - 0.3, y, -4.4, -2.4)
        w = 6.0 if s.floors > 2 else 8.3                     # no gallery up there on two floors: it runs to the walls
        b.box('gallery', -w, w, 2 * y - 0.3, 2 * y, 3.2, 5.2)
        for z in (-4.35, -2.45):
            b.box('rail_glass', -5.9, 5.9, y, y + 1.05, z - 0.03, z + 0.03, solid='glass')
        for z in (3.25, 5.15):
            b.box('rail_glass', -5.9, 5.9, 2 * y, 2 * y + 1.05, z - 0.03, z + 0.03, solid='glass')
        for x in (-3, 0, 3):
            b.hook(x, y - 0.4, -2.2)
            b.hook(x, 2 * y - 0.4, 3.0)
        b.perch(0, 2 * y, 4.2)

    def middle(s, b):
        b.post('planter', 0, 0, 2.6, 0, 0.6, n=16)
        b.post('steel', 0, 0, 0.3, 0.6, 7.6, 0.2, solid='metal')
        ring(b, 'sign', 0, 0, 2.0, 2.4, 6.4, 7.4, 12, 'metal')
        for a in (0, 1, 2, 3):
            b.hook(math.sin(a * PI / 2) * 2.7, 6.3, math.cos(a * PI / 2) * 2.7)

    def edge(s, b, w):
        """The outside wall, seen from inside as one more row of shops."""
        b.box(s.ground, -w, w, -0.12, 0, -4.5, 4.5)
        s.shop(b, (-w, w, -4.4, 1.6, 'S'))

    def atrium(s, b, x0=-9.6, x1=13.4, z=10.4, back=True):
        """Galleries on every floor along both long sides of the open middle of the landmark, and shops at the far ends."""
        b.box(s.ground, -32, 32, -0.12, 0, -16, 16)
        s.lid(b, 32)
        for r in ((-32, -24.2, -16, 16, 'E'), (20.4, 32, -16, 16, 'W')):
            for p in strips(r, 8.0, b.rng):
                s.shop(b, p)
                s.stand(b, p, p[3] == 16)
            for k in range(1, s.floors):
                for q in (-8, 8):
                    b.hook(-21.8 if r[4] == 'E' else 18.0, k * s.storey - 0.4, q)
        for f in (-1, 1):
            a, c = sorted((f * 12.6, f * 16))
            s.shop(b, (x0, x1, a, c, 'S' if f < 0 else 'N'))
            s.stand(b, (x0, x1, a, c, 'S' if f < 0 else 'N'), True)
            for k in range(1, s.floors):
                for x in (x0 + 4, x1 - 4):
                    b.hook(x, k * s.storey - 0.4, f * (z - 0.4))
                b.perch((x0 + x1) / 2 + 5 * f, k * s.storey, f * 11.4)


class Megamall(Mall):
    name, title = 'megamall', 'Megamall'
    ground, kerb = 'porcelain', 'porcelain'
    colors = dict(porcelain='#d8d0c2', pavement='#8f8f8c', lift='#2c5f9a', counter='#9aa0a6', ring_sign='#4a4e54', asphalt='#4c4c4e', front_glass='#33424f', front_wall='#9a9fa4', front_deck='#d8d8d4', front_canopy='#b8bec2', front_step='#8f8f8c', front_post='#8b9298', annex='#23272e', portal='#b03030', bark='#6b5844', leaf='#4c7f3a', terrazzo='#c9c6bf', mall_wall='#dcdad4', shop_glass='#6f8a94', glass_roof='#bcd3dc', steel='#8b9298', gallery='#b9b6ae', rail_glass='#8fb0b8', sign='#3f6f9c', ice='#d6ebf2', planter='#6e7b5a', stripe='#aeb4b8')
    footprint = dict(kiosk=[2.4, 1.2, 1.4], marble_bench=[2.4, 1.05, 0.9], planter_box=[2.2, 1.1, 1.0], sale_bin=[1.6, 1.0, 1.2], mannequin_group=[1.4, 1.9, 0.8], perfume_case=[1.2, 1.4, 0.6], arcade_cabinet=[0.8, 1.8, 0.9], popcorn_cart=[1.2, 1.7, 0.8],
                     road_barrier=[2.0, 1.0, 0.5], sale_banner=[2.4, 3.0, 0.1], hanging_sign=[2.0, 0.8, 0.2])
    vehicle_size = dict(display_car=[1.9, 1.5, 4.4], food_cart=[1.6, 1.9, 1.1])
    cars, cover, small = ('display_car', 'food_cart'), ('kiosk', 'marble_bench', 'planter_box', 'sale_bin'), ('mannequin_group', 'perfume_case', 'arcade_cabinet', 'popcorn_cart')
    titles = {'landmark': 'Ice rink under a dark ceiling of light strips', 'straight-a': 'Fashion hall', 'straight-b': 'The avenue in front: glass front, tilted canopy, striped metal wall', 'corner-a': 'Corner atrium', 'corner-b': 'Corner with a book shop', 'tee-a': 'Tee with an escalator well', 'tee-b': 'Tee with the blue lift tower',
              'crossing-a': 'Main crossing', 'crossing-b': 'Crossing with a tall banner', 'dense-a': 'Cinema lobby and corridor', 'dense-b': 'Bowling lanes and arcade', 'dense-c': 'Service corridors', 'plaza': 'Court round the blue lift tower', 'high': 'Glass bridges', 'base': 'Loading dock',
              'edge': 'Outer shops', 'edge-corner': 'Corner shop'}

    def floor(s, b, sides):
        if b.d['name'] != 'straight-b':
            return super().floor(b, sides)
        b.box('asphalt', -4.2, 4.5, -0.3, -0.1, -16, 16)         # the road lies a hand below the halls, the walks stand above it
        b.box('pavement', -16, -3.9, -0.12, 0.06, -16, 16)
        b.box('pavement', 4.2, 16, -0.12, 0.06, -16, 16)

    def start(s, b, name):
        if name != 'straight-b':
            super().start(b, name)

    def fill(s, b, rect):
        if b.d['name'] != 'straight-b':
            super().fill(b, rect)

    def dress(s, b, sides):
        if b.d['name'] == 'straight-b':
            return s.avenue(b)
        super().dress(b, sides)
        if b.d['name'] == 'tee-b':
            s.lift(b, -4.72, 3.0)

    def lift(s, b, x, z):
        """The blue lift tower that goes up through the galleries."""
        b.box('lift', x - 1.2, x + 1.2, 0, 14.6, z - 1.2, z + 1.2, solid='metal')

    def middle(s, b):
        s.lift(b, 0, 0)
        for a in range(4):
            for y in (4.1, 8.6):
                b.hook(math.sin(a * PI / 2) * 1.5, y, math.cos(a * PI / 2) * 1.5)

    def avenue(s, b):
        """In front of the mall, open to the sky: dark glass with a tilted canopy, the wall of striped metal that bends away, the office block across the road, and a glazed end over the way into each hall."""
        b.box('front_glass', 8.2, 16, 0, 17, -16, 3, solid='metal')
        for x, z0, z1 in ((8.2, 3, 8.5), (8.6, 8.5, 12.5), (9.1, 12.5, 16)):
            b.box('front_wall', x, 16, 0, 17, z0, z1, solid='metal')
        b.box('front_deck', 6.0, 9.4, 4.2, 4.5, -16, 16)
        b.box('front_deck', -8.4, -6.0, 4.2, 4.5, -16, 16)
        for x in (-6.1, 6.1):
            b.box('rail_glass', x - 0.03, x + 0.03, 4.5, 5.55, -16, 16, solid='glass')
            for z in (-12, -4, 4, 12):
                b.post('front_post', x * 1.03, z, 0.15, 0, 4.2, solid='metal')
                b.hook(x * 0.95, 4.1, z)
            for z in (-9, 8):
                b.perch(x * 1.15, 4.5, z)
        b.box('front_canopy', 4.4, 8.2, 8.75, 9.1, -14.4, 3, solid='metal')
        for z in (-12, -6, 0):
            b.hook(4.2, 8.7, z)
        b.perch(5.6, 9.1, -6)
        for k in range(3):
            b.box('front_step', 6.5 + 0.55 * k, 9.2, 0, 0.3 * (k + 1), 4.6, 11.6)
        for z0, z1, y in ((-16, -2.2, 0), (2.2, 16, 0), (-2.2, 2.2, 4.2)):
            b.box('annex', -16, -8.2, y, 17, z0, z1)
        for z0, z1 in ((-16, -15.2), (15.2, 16)):
            b.box('portal', -8.2, 8.2, 12.6, 17, z0, z1, solid='metal')
            for x in (-8.2, 6.0):
                b.box('portal', x, x + 2.2, 8.7, 12.6, z0, z1, solid='glass')
            for x in (-4, 0, 4):
                b.hook(x, 12.5, z0 - 0.2 if z0 > 0 else z1 + 0.2)
        for z in (-9, 9):
            b.hook(-7.9, 13.0, z)
            b.hook(7.9, 15.0, z)
        for z in (-12.6, -6.4, 6.4, 12.6):
            b.tree(-4.7, z, 6.6)
        b.car('display_car', -2.6, -9.4, 0.04, -0.1)
        for x, z in ((3.5, -11.2), (3.5, -8.9), (3.4, 6.6), (3.5, 8.9), (-3.3, 9.6)):
            b.prop('road_barrier', x, z, PI / 2 + b.rng.uniform(-0.08, 0.08), True, -0.1)
        for z in (-3.0, 3.4):
            b.prop('planter_box', 5.0, z, PI / 2, True, 0.06)

    def landmark(s, b):
        s.atrium(b)
        # As long and wide as the hall has room for, round at the corners, and nothing on it but lines.
        x0, x1, z1, r, board = -19.5, 14.5, 10.2, 5.0, dict(solid='glass')
        b.box('ice', x0, x1, 0, 0.04, -z1, z1)
        for z in (-z1, z1):                                     # the boards, with a gate in each long side, at each end, and in the western curves where the way from hall to hall crosses
            for a, c in ((x0 + r, 1.5), (5.5, x1 - r)):
                b.box('rail_glass', a, c, 0, 1.1, z - 0.08, z + 0.08, **board)
        for x in (x0, x1):
            for a, c in ((-z1 + r, -2.0), (2.0, z1 - r)):
                b.box('rail_glass', x - 0.08, x + 0.08, 0, 1.1, a, c, **board)
        for z in (-1, 1):                                       # the boards are chest high: cover
            b.d['covers'] += [dict(x=x, y=0., z=z * c) for x, c in ((x0, 3.6), (x1, 3.6), (-10.0, z1), (-1.0, z1), (7.5, z1))]
        for cx, cz, turn in ((x1 - r, z1 - r, 0), (x1 - r, r - z1, 1), (x0 + r, r - z1, 2), (x0 + r, z1 - r, 3)):
            for k in range(5):
                a = (turn + (k + 0.5) / 5) * PI / 2
                if abs(cx + r * math.sin(a) + 16) < 1.7:
                    continue
                b.put('box', 'rail_glass', cx + r * math.sin(a), 0.55, cz + r * math.cos(a), 2 * r * math.tan(PI / 20) + 0.02, 1.1, 0.16, yaw=a, **board)
        for x in (-4, 2, 8):
            b.hook(x, s.top + 0.8, 0)
        b.post('counter', -22.5, -4.4, 1.1, 0, 1.08, n=16, solid='metal')       # where you hire your skates, and the round sign over it
        b.post('ring_sign', -22.5, -4.4, 1.5, 2.9, 3.9, n=16, solid='metal')
        b.d['covers'].append(dict(x=-22.5, y=0., z=-4.4))
        b.prop('marble_bench', -21.4, 5.5, PI / 2, True)
        b.car('display_car', -19.4, 13.3, 0.1)


class MallOfAsia(Mall):
    name, title, floors, roofed = 'mall_of_asia', 'Mall of Asia', 2, False
    ground, kerb = 'bay_paver', 'bay_paver'
    colors = dict(bay_paver='#b7ac9a', mall_wall='#e3ddd0', shop_glass='#5f8290', steel='#8b9298', gallery='#c9c0b0', rail_glass='#8fb0b8', sign='#d9803a', globe='#3f78b0', bay_water='#2f6f86', planter='#8d8577', bark='#6b5844', leaf='#4c7f3a', canopy='#e8e6df', facade='#d6d4cb', deck='#c9c7c0', bed='#a59c8c', globe_step='#c8c4ba', globe_post='#6a6e74', globe_ring='#9aa0a6', lattice='#2fa3cf', bridge='#c9c7c0', bridge_side='#5fb3d8', bridge_roof='#e6e6e2', bridge_post='#2fa3cf')
    footprint = dict(seawall_block=[2.4, 1.1, 0.8], planter_box=[2.2, 1.1, 1.0], food_stall=[2.2, 1.3, 1.4], stone_bench=[2.4, 1.0, 0.8], cafe_set=[1.4, 1.0, 1.4], parasol=[2.2, 2.4, 2.2], balloon_cart=[1.0, 1.8, 0.8], ice_box=[1.1, 1.0, 0.7],
                     light_garland=[6.0, 0.5, 0.2], palm_pot=[1.2, 2.6, 1.2])
    vehicle_size = dict(jeepney=[2.0, 2.6, 6.0], food_truck=[2.1, 2.8, 5.4])
    cars, cover, small = ('jeepney', 'food_truck'), ('seawall_block', 'planter_box', 'food_stall', 'stone_bench'), ('cafe_set', 'balloon_cart', 'ice_box', 'parasol')
    titles = {'landmark': 'The great globe on its roundabout', 'straight-a': 'Open-air shop street', 'straight-b': 'Palm walk', 'corner-a': 'Corner deck', 'corner-b': 'Corner by the car park ramp', 'tee-a': 'Tee with an escalator', 'tee-b': 'Tee at the music hall',
              'crossing-a': 'Crossing under canopies', 'crossing-b': 'Crossing with a clock mast', 'dense-a': 'Passage through the main hall', 'dense-b': 'Car park decks', 'dense-c': 'Back kitchens', 'plaza': 'Seaside fun park with a small wheel', 'high': 'Elevated walkway', 'base': 'Transport terminal',
              'edge': 'Sea wall and the bay', 'edge-corner': 'Sea wall corner'}

    def fill(s, b, rect):
        super().fill(b, rect)
        for p in strips(rect, 8.0, b.rng):                      # a flat roof with a canopy that shades the gallery
            slab(b, p, 'canopy', s.top + 0.1, s.top + 0.3, 1.6, 'metal')
            fx, fz, _, _ = front(p, 1.8)
            b.hook(fx, s.top, fz)
            b.perch((p[0] + p[1]) / 2, s.top, (p[2] + p[3]) / 2)

    def middle(s, b):                                           # a wheel 11 m across, standing still
        r, y, n = 5.5, 7.6, 12
        for x in (-0.7, 0.7):
            for i in range(n):
                a, c = i / n * 2 * PI, (i + 1) / n * 2 * PI
                b.put('box', 'steel', x, y + r * math.cos((a + c) / 2), r * math.sin((a + c) / 2), 0.18, 0.2, 2 * r * math.tan(PI / n), rx=(a + c) / 2, solid='metal')
            for z in (-3.4, 3.4):
                beam(b, 'steel', (x * 1.6, 0, z), (x * 1.3, y, 0), 0.3, 0.3, 'metal')
        for i in range(8):
            a = i / 8 * 2 * PI + 0.2
            q = (y + r * math.cos(a), r * math.sin(a))
            if q[0] > 4.2:
                b.box('sign', -0.55, 0.55, q[0] - 1.7, q[0] - 0.3, q[1] - 0.6, q[1] + 0.6, solid='metal')
                b.hook(1.1, q[0] - 0.1, q[1])
        for x, z in ((-8.5, -9), (8.6, 10)):
            b.tree(x, z, 6.0, palm=True)

    def edge(s, b, w):
        b.box(s.ground, -w, w, -0.12, 0, 1.2, 4.5)
        b.box('planter', -w, w, -2.6, 0.9, 0.4, 1.2)
        b.box('bay_water', -w, w, -2.6, -1.6, -4.5, 0.4, solid=None)
        for k in range(int(w // 1.6)):
            b.put('dome', 'planter', b.rng.uniform(-w + 1, w - 1), -1.9, b.rng.uniform(-2.6, -0.6), b.rng.uniform(0.6, 0.95), 0.9, 1, solid=None)

    def start(s, b, name):
        """Date palms and shade trees in beds down the middle of the walks."""
        super().start(b, name)
        if name in ('straight-a', 'straight-b', 'crossing-a', 'crossing-b'):
            for x, z in ((3.1, -3.6), (-3.1, 3.6)) if name[0] == 's' else ((3.9, -3.9), (-3.9, 3.9)):
                b.box('bed', x - 1.0, x + 1.0, 0, 0.55, z - 1.8, z + 1.8) if name[0] == 's' else b.box('bed', x - 1.1, x + 1.1, 0, 0.55, z - 1.1, z + 1.1)
                if name in ('straight-a', 'crossing-b'):
                    b.tree(x, z, 5.6, palm=True)
                else:
                    b.tree(x, z, 5.2, 1.6)

    @staticmethod
    def bow(x):
        """How far forward the great front stands."""
        return -12.2 - 3.1 * (x / 32) ** 2

    def landmark(s, b):
        """The forecourt: the long curved front with its deck, the globe on its steps, the blue tower, the footbridge."""
        b.box(s.ground, -32, 32, -0.12, 0, -16, 16)
        gates, ends = ((-24.2, -7.8), (13.8, 18.2)), (-24.2, 20.4)
        cuts = sorted({round(-32 + 1.6 * i, 2) for i in range(41)} | {g for p in gates for g in p} | set(ends))
        for x0, x1 in zip(cuts, cuts[1:]):
            q = (x0 + x1) / 2
            z = s.bow(q)
            b.box('facade', x0, x1, 9.0, 16.0, -16, z)
            if ends[0] < q < ends[1] and not any(g[0] < q < g[1] for g in gates):
                b.box('facade', x0, x1, 0, 9.0, -16, z)
        b.box('deck', -22, 18.2, 4.05, 4.5, -16, -9.4)              # its canopy is a terrace that joins the galleries
        b.box('rail_glass', -22, 18.2, 4.5, 5.55, -9.5, -9.44, solid='glass')
        for x in (-20, -12, -4, 4, 12, 17):
            b.hook(x, 8.8, s.bow(x) + 0.5)
            b.hook(x, 15.4, s.bow(x) + 0.5)
        for x in (-5.5, 11.5):
            b.perch(x, 4.5, -10.4)
            b.perch(x, 16.0, -14.5)
        cx, cz = 2.0, 2.0
        for r, h in ((8.4, 0.35), (7.2, 0.7), (6.0, 1.05)):     # steps up to it
            b.post('globe_step', cx, cz, r, 0, h, n=16)
        y, r = 9.6, 6.0
        b.post('globe_post', cx, cz, 1.5, 1.05, y - r + 0.5, 1.2, solid='metal')
        b.put('leaves', 'globe', cx, y, cz, r, r, r, solid=None)
        for k in range(-3, 4):                                  # what stops you: a stack of discs
            h = r * 0.27
            q = math.sqrt(max(0.1, r * r - (k * h) ** 2))
            b.d['solids'].append(dict(round=True, x=cx, y=y + k * h, z=cz, hx=q, hy=h / 2, hz=q, yaw=0., rx=0., rz=0., surface='metal'))
        ring(b, 'globe_ring', cx, cz, 6.4, 7.4, y - 0.15, y + 0.15, 16, 'metal')
        for i in range(6):
            a = i / 6 * 2 * PI
            b.hook(cx + math.sin(a) * 7.6, y - 0.2, cz + math.cos(a) * 7.6)
        b.perch(cx + 6.9, y + 0.15, cz)
        b.perch(cx - 6.9, y + 0.15, cz)
        b.cut = (s.storey, -16.0, -9.4)
        for q in ((-32, -24.2, -16, 16, 'E'), (20.4, 32, -16, 16, 'W')):
            s.fill(b, q)
        tx, tz = 26.4, 5.6                                       # the open blue tower over the east row
        for i in range(10):
            a = i / 10 * 2 * PI
            b.post('lattice', tx + math.sin(a) * 4.6, tz + math.cos(a) * 4.6, 0.24, 9.0, 21.0, solid='metal')
        for h in (12.0, 15.0, 18.0, 21.0):
            ring(b, 'lattice', tx, tz, 4.3, 4.9, h - 0.55, h, 10, 'metal')
        for q in ((21.4, 14.6, 5.6), (21.4, 17.6, 5.6)):
            b.hook(*q)
        b.box('bridge', -22, 18.2, 4.2, 4.5, 12.4, 14.8)          # the covered footbridge from gallery to gallery
        for x0, x1 in ((-10, -7.8), (13.8, 18.2)):
            b.box('bridge', x0, x1, 4.2, 4.5, 14.8, 16)
        b.box('bridge_side', -22, 18.2, 4.5, 5.6, 12.4, 12.48, solid='glass')
        for x0, x1 in ((-22, -10), (-7.8, 13.8)):
            b.box('bridge_side', x0, x1, 4.5, 5.6, 14.72, 14.8, solid='glass')
        b.box('bridge_roof', -22, 18.2, 7.3, 7.5, 12.2, 15.0, solid='metal')
        for x in (-6.0, 2.0, 10.0):
            for z in (12.65, 14.55):
                b.post('bridge_post', x, z, 0.22, 0, 7.3, solid='metal')
        for x in (-16, -2, 6, 14):
            b.hook(x, 7.2, 12.0)
            b.perch(x, 4.5, 13.6)
        for x, z, h in ((-5.2, -7.7, 6.0), (9.6, -7.7, 6.4), (-8.6, 8.6, 6.2), (-10.0, -2.4, 5.6), (12.4, 9.0, 5.8)):
            b.box('bed', x - 1.1, x + 1.1, 0, 0.55, z - 1.1, z + 1.1)
            b.tree(x, z, h, palm=True)
        for x, z in ((-12.8, 3.6), (-18.6, -5.4), (18.3, -6.0), (18.3, 6.6)):
            b.prop('stone_bench', x, z, PI / 2 if abs(x) > 16 else 0.3, True)
        b.car('jeepney', -20.3, 6.5, 0.05)


class Glorietta(Mall):
    name, title, floors = 'glorietta', 'Glorietta', 3
    storey = 4.2
    ground = kerb = 'marble_inlay'
    colors = dict(marble_inlay='#cfc3ae', mall_wall='#e2d8c6', shop_glass='#77888a', glass_roof='#c4d8d6', steel='#9a8f7c', gallery='#c7b89c', rail_glass='#9fb5ae', sign='#7a4c34', stage='#5a3a2a', planter='#6e7b5a', bark='#6b5844', leaf='#4c7f3a', dome='#b9cfd2')
    footprint = dict(kiosk=[2.4, 1.2, 1.4], wood_bench_planter=[2.4, 1.1, 1.0], planter_box=[2.2, 1.1, 1.0], stage_case=[1.4, 1.1, 0.8], mannequin_group=[1.4, 1.9, 0.8], cafe_set=[1.4, 1.0, 1.4], book_table=[1.6, 0.9, 0.9], grocery_shelf=[2.0, 1.7, 0.6],
                     holiday_lights=[6.0, 0.6, 0.3], hanging_plant=[0.8, 1.0, 0.8])
    vehicle_size = dict(display_car=[1.9, 1.5, 4.4], food_cart=[1.6, 1.9, 1.1])
    cars, cover, small = ('display_car', 'food_cart'), ('kiosk', 'wood_bench_planter', 'planter_box', 'stage_case'), ('mannequin_group', 'cafe_set', 'book_table', 'grocery_shelf')
    titles = {'landmark': 'Round activity centre with a stage', 'straight-a': 'Shop walk', 'straight-b': 'Walk with cafes', 'corner-a': 'Rounded corner', 'corner-b': 'Corner to the park', 'tee-a': 'Tee', 'tee-b': 'Tee with a lift tower', 'crossing-a': 'Crossing of the walks', 'crossing-b': 'Crossing with a tree',
              'dense-a': 'Office lobby passage', 'dense-b': 'Basement grocery', 'dense-c': 'Maze of small shops', 'plaza': 'Palm court', 'high': 'Garden bridges', 'base': 'Drop-off hall', 'edge': 'Outer shops', 'edge-corner': 'Corner shop'}

    def middle(s, b):
        super().middle(b)
        for x, z in ((-8.6, -9), (8.6, 10)):
            b.tree(x, z, 6.0, palm=True)

    def landmark(s, b):
        b.cut = (s.storey, -11.6, -10.0)                        # where the escalator lands
        s.atrium(b)
        b.box('gallery', -22.1, -20.1, s.storey - 0.3, s.storey, -11.6, -9.98)
        cx = 2.0
        b.post('stage', cx, 0, 4.2, 0, 0.8, n=16)
        for k in (1, 2):                                        # ring galleries, open to the walks on four sides
            y = k * s.storey
            ring(b, 'gallery', cx, 0, 7.4, 9.4, y - 0.3, y, 16)
            ring(b, 'rail_glass', cx, 0, 7.4, 7.46, y, y + 1.05, 16, 'glass')
            for i in range(4):
                a = (i + 0.5) / 4 * 2 * PI
                b.hook(cx + math.sin(a) * 7.0, y - 0.4, math.cos(a) * 7.0)
        for i in range(8):
            a = (i + 0.5) / 8 * 2 * PI
            b.post('steel', cx + math.sin(a) * 8.8, math.cos(a) * 8.8, 0.28, 0, 2 * s.storey - 0.3, solid='metal')
        for f in (-1, 1):                                       # joins the rings to the side galleries
            z0, z1 = sorted((f * 9.0, f * 10.5))
            for k in (1, 2):
                b.box('gallery', cx - 1.5, cx + 1.5, k * s.storey - 0.3, k * s.storey, z0, z1)
        b.put('dome', 'dome', cx, s.top + 2.3, 0, 8.0, 3.0, 8.0, solid=None)
        for x, z in ((-3, 5.2), (7, -5.2), (7.4, 4.4), (-3.4, -4.4), (-12.4, 5.6), (-18.6, 5.4), (13.2, -4.8), (18.3, 7.0)):
            b.prop('wood_bench_planter', x, z, PI / 2 if abs(x) > 16 else b.rng.uniform(0, PI), True)
        beam(b, 'steel', (-20.8, -0.1, -2.6), (-20.8, s.storey - 0.1, -10), 1.4, 0.3, 'metal')


class AliMall(Mall):
    name, title, floors, storey = 'ali_mall', 'Ali Mall', 3, 4.0
    ground, kerb = 'porcelain', 'porcelain'
    colors = dict(porcelain='#ddd4c1', asphalt='#4c4c4e', front='#d6cfca', front_cap='#dedbd4', front_wing='#e8e6e0', terrace='#7f8a98', terrace_wall='#8a4a34', wedge='#e6e3dc', front_post='#8b9298', stage='#b9a58c', light_ring='#e8e6e0', pole='#8d8a82', bark='#8a847a', leaf='#4c7f3a',  mall_wall='#c9b593', shop_glass='#6b7a78', glass_roof='#b9c4ba', steel='#7c7468', gallery='#a8977c', rail_glass='#8a6a4a', sign='#c0502e', ramp='#9a948a', planter='#6e7b5a', terrazzo_brown='#a3866a')
    footprint = dict(kiosk=[2.4, 1.2, 1.4], concrete_planter=[2.4, 1.1, 1.0], ticket_booth=[1.6, 1.5, 1.2], concrete_block=[2.4, 1.1, 0.7], phone_booth=[0.9, 2.1, 0.9], arcade_cabinet=[0.8, 1.8, 0.9], record_bin=[1.4, 1.0, 0.7], shoe_rack=[1.6, 1.6, 0.4],
                     neon_sign=[1.8, 0.8, 0.2], wire_tangle=[8.0, 0.8, 0.5])
    vehicle_size = dict(old_sedan=[1.8, 1.4, 4.4], food_cart=[1.6, 1.9, 1.1])
    cars, cover, small = ('old_sedan', 'food_cart'), ('kiosk', 'concrete_planter', 'ticket_booth', 'concrete_block'), ('phone_booth', 'arcade_cabinet', 'record_bin', 'shoe_rack')
    titles = {'landmark': 'The street corner: pale wall, neon, terrace and palms', 'straight-a': 'Arcade of shoe shops', 'straight-b': 'Arcade with a food row', 'corner-a': 'Tiled corner', 'corner-b': 'Corner with a barber', 'tee-a': 'Tee', 'tee-b': 'Tee with a ticket hall', 'crossing-a': 'Crossing', 'crossing-b': 'Crossing with a neon mast',
              'dense-a': 'Passage under the cinema', 'dense-b': 'Repair stalls', 'dense-c': 'Four back corridors', 'plaza': 'Events atrium with the glass picture', 'high': 'Closed footbridge', 'base': 'Car park bay', 'edge': 'Outer shops', 'edge-corner': 'Corner shop'}

    def middle(s, b):
        """The events atrium: a low round stage under the big skylight, and the glass picture on the wall."""
        b.post('stage', 0, 0, 3.2, 0, 0.35, n=18)
        b.post('stage', 0, 0, 2.6, 0.35, 0.6, n=18)
        for a in range(4):
            b.hook(math.sin(a * PI / 2) * 2.7, 9.6, math.cos(a * PI / 2) * 2.7)
        ring(b, 'light_ring', 0, 0, 2.2, 2.7, 9.7, 10.0, 12, 'metal')
        b.box('sign', -7.2, -6.9, 0.8, 6.2, -9.5, -4.5, solid='glass')          # the glass picture: two boxing gloves

    def landmark(s, b):
        """The street corner in front: the tall pale wall with its neon, the white wedge over a terrace, the crossing, palms and wires."""
        b.box('asphalt', -32, 32, -0.12, 0, -16, 16)
        gates = ((-24.2, -7.8), (13.8, 18.2))
        cuts = (-24.2, -7.8, 13.8, 18.2, 20.4)
        for x0, x1 in zip(cuts, cuts[1:]):
            if (x0, x1) not in gates:
                b.box('front', x0, x1, 0, 7.8, -16, -12.4)
        b.box('front', -24.2, 20.4, 7.8, 17.0, -16, -12.4)
        b.box('front_cap', -7.8, 13.8, 4.5, 5.1, -12.4, -9.9)        # the canopy over the glass doors
        b.box('front_wing', -24.2, 20.4, 17.0, 17.4, -16, -9.6)      # the roof that leans out
        for x in (-20, -12, -2, 8, 17):
            b.hook(x, 7.4 if x in (-20, -12, 17) else 5.3, -11.9 if x in (-20, -12, 17) else -9.7)
            b.hook(x, 16.6, -10.2)
        b.perch(-4.0, 5.1, -10.8)
        b.perch(10.0, 5.1, -10.8)
        b.box('terrace', -7.0, 13.0, 0, 1.2, 9.6, 16)               # the other corner: terrace, brick, and the white wedge above
        for k in range(3):
            b.box('terrace', -8.2 + 0.4 * k, -7.8 + 0.4 * k, 0, 0.3 * (k + 1), 10.0, 13.2)
        b.box('terrace_wall', -7.0, 13.0, 1.2, 5.2, 14.4, 16)
        b.box('wedge', -8.4, 13.4, 5.2, 7.8, 8.6, 16)
        b.box('rail_glass', -6.9, 12.9, 1.2, 2.25, 9.66, 9.72, solid='glass')
        for x in (-6.4, 0.0, 6.4, 12.4):
            b.post('front_post', x, 10.4, 0.2, 1.2, 5.2, solid='metal')
        for x in (-5, 3, 11):
            b.hook(x, 5.1, 8.3)
            b.hook(x, 7.7, 8.3)
            b.perch(x, 7.8, 11)
        for r in ((-32, -24.2, -16, 16, 'E'), (20.4, 32, -16, 16, 'W')):
            for p in strips(r, 8.0, b.rng):
                s.shop(b, p)
                s.stand(b, p, p[3] == 16)
            for k in range(1, s.floors):
                for q in (-8, 8):
                    b.hook(-21.8 if r[4] == 'E' else 18.0, k * s.storey - 0.4, q)
        for x, z in ((-8.8, -8.6), (-1.6, -8.6), (5.8, -8.6), (13.0, -8.6), (-9.4, 7.4), (14.4, 7.6)):
            b.tree(x, z, 7.4, palm=True)
        for x, z in ((-6.9, -7.0), (12.0, -7.0)):
            b.post('pole', x, z, 0.2, 0, 9.0, solid='wood')
            b.hook(x + 0.5, 8.7, z)
        b.car('old_sedan', 3.0, -3.0, PI / 2 + 0.04)
        b.car('old_sedan', -12.6, 2.6, 0.06)
        b.car('food_cart', 12.0, 6.6, 0.4)
        for x, z in ((-2.0, 6.6), (6.0, 6.4)):
            b.prop('concrete_planter', x, z, 0.02, True)
        b.prop('concrete_block', -18.4, -5.4, 1.5, True)
        b.prop('concrete_block', 9.0, -3.4, 0.1, True)
        b.prop('phone_booth', 19.2, -9.6, PI / 2, True)


class OceanPark(Mall):
    name, title, floors = 'ocean_park', 'Manila Ocean Park', 2
    wall_hooks, beams = True, 1.72
    storey = 4.8
    ground, kerb, wall, glass = 'aquarium_floor', 'aquarium_floor', 'aquarium_wall', 'tank_glass'
    colors = dict(aquarium_floor='#3f4a55', aquarium_wall='#24323f', tank_glass='#2f86a8', glass_roof='#27414f', steel='#5f6f78', gallery='#46525c', rail_glass='#5f9ab0', sign='#58b0c8', tank_water='#1c6f96', planter='#4d5a50', coral='#c07a64', jelly='#9a6fd0', rock='#5d6a6c')
    footprint = dict(rock_planter=[2.4, 1.1, 1.2], touch_pool=[2.4, 1.0, 1.4], concrete_block=[2.4, 1.1, 0.7], ticket_desk=[2.2, 1.15, 0.9], jelly_tube=[1.0, 2.6, 1.0], info_stand=[0.9, 1.5, 0.4], gift_shelf=[1.6, 1.7, 0.5], dive_rack=[1.8, 1.6, 0.6],
                     hanging_ray=[3.0, 0.8, 2.4], coral_cluster=[1.6, 1.0, 1.4])
    vehicle_size = dict(pump_unit=[1.8, 1.7, 2.6], service_cart=[1.5, 1.9, 2.8])
    cars, cover, small = ('pump_unit', 'service_cart'), ('rock_planter', 'touch_pool', 'concrete_block', 'ticket_desk'), ('jelly_tube', 'info_stand', 'gift_shelf', 'dive_rack')
    titles = {'landmark': 'The great tank with a glass tunnel through it', 'straight-a': 'River hall', 'straight-b': 'Reef hall', 'corner-a': 'Corner at the kelp forest', 'corner-b': 'Corner at the wing hall', 'tee-a': 'Tee', 'tee-b': 'Tee at the ice hall', 'crossing-a': 'Crossing under a whale skeleton', 'crossing-b': 'Crossing',
              'dense-a': 'Jellyfish passage', 'dense-b': 'Pump rooms', 'dense-c': 'Four dark galleries', 'plaza': 'Open-air show pool', 'high': 'Glass-floor bridges', 'base': 'Ticket hall', 'edge': 'Outer tanks', 'edge-corner': 'Corner tank'}

    def floor(s, b, sides):
        b.box(s.ground, -16, 16, -0.12, 0, -16, 16)
        if b.d['role'] != 'plaza':
            s.lid(b, 16)

    def middle(s, b):                                           # an empty show pool with steps round it
        ring(b, 'rock', 0, 0, 2.5, 2.95, 0, 1.0, 16)
        b.post('tank_water', 0, 0, 2.5, 0, 0.7, n=16, solid=None)
        for x, z in ((-6.5, 3.6), (6.4, -3.4)):
            b.post('steel', x, z, 0.2, 0, 8.2, 0.14, solid='metal')
            b.hook(x, 8.3, z)
        for x in (-8.6, 8.6):
            b.hook(x, s.top + 0.1, 0)

    def landmark(s, b):
        b.box(s.ground, -32, 32, -0.12, 0, -16, 16)
        s.lid(b, 32)
        h = 7.6
        for x0, x1 in ((-9.4, 13.2), (18.8, 23.0)):             # water on both sides of the path, glass over it
            b.box('tank_water', x0 + 0.3, x1 - 0.3, 0.3, h - 0.4, -12, 12, solid=None)
            for x in (x0, x1):
                b.box('tank_glass', x - 0.15, x + 0.15, 0, h, -12.2, 12.2, solid='glass')
            for z in (-12.2, 12.2):
                b.box('tank_glass', x0, x1, 0, h, z - 0.15, z + 0.15, solid='glass')
            b.box('steel', x0, x1, h, h + 0.3, -12.3, 12.3, solid='metal')
        for z in range(-12, 13, 3):                             # the arch over the tunnel
            for x0, y0, x1, y1 in ((13.3, 2.4, 14.6, 3.5), (14.6, 3.5, 17.4, 3.5), (17.4, 3.5, 18.7, 2.4)):
                b.put('box', 'tank_glass', (x0 + x1) / 2, (y0 + y1) / 2, z, math.hypot(x1 - x0, y1 - y0), 0.14, 3.0, rz=math.atan2(y1 - y0, x1 - x0), solid='glass')
        b.box('tank_water', 13.5, 18.5, 3.75, h - 0.4, -12, 12, solid=None)      # and water over it: a tunnel through one tank
        for z in (-12.2, 12.2):
            b.box('tank_glass', 13.35, 18.65, 3.6, h, z - 0.15, z + 0.15, solid='glass')
        b.box('steel', 13.2, 18.8, h, h + 0.3, -12.3, 12.3, solid='metal')
        for x, z, q in ((-3, 4, 2.4), (5, -5, 2.0), (9, 6, 1.6), (-5, -7, 1.7)):
            b.put('dome', 'coral', x, 0.3, z, q, q * 0.8, q, solid=None)
        for p in strips((-32, -24.2, -16, 16, 'E'), 8.0, b.rng):
            s.shop(b, p)
        s.shop(b, (25.4, 32, -16, 16, 'W'))
        for z in (-9, -3, 3, 9):
            b.hook(-9.9, h - 0.3, z)
        for x, z in ((-1, -12.7), (7, 12.7), (7, -12.7), (-1, 12.7)):
            b.hook(x, h - 0.2, z)
        b.perch(-8.6, h + 0.3, 8)
        b.perch(12, h + 0.3, -8)
        for x, z in ((-12.4, -9), (-19.6, 8), (-12.4, 11)):
            b.prop('rock_planter', x, z, 1.4, True)


# ------------------------------------------------------------------ open air
class BGC(Place):
    name, title, wall = 'bgc', 'Bonifacio Global City', 'pale_concrete'
    ground, kerb, mast = 'granite_paver', 'granite_paver', 'steel'
    colors = dict(granite_paver='#a7a49d', pale_concrete='#cfcac0', curtain_glass='#4f7d92', steel='#7f888d', mural='#e07a4a', shop_glass='#6b8a92', timber_slat='#9a6b42', lawn='#6f9a48', fountain='#6fb0c0', bark='#6b5844', leaf='#4c7f3a', sign='#2f6f78', crane='#d9a62e')
    footprint = dict(granite_bench=[2.4, 1.05, 0.8], planter_box=[2.2, 1.1, 1.0], art_block=[1.8, 1.4, 1.4], road_barrier=[2.4, 1.1, 0.6], cafe_set=[1.4, 1.0, 1.4], bike_rack=[1.8, 1.0, 0.6], bin_pair=[1.0, 1.1, 0.6], glass_poster_stand=[1.2, 1.9, 0.3],
                     street_banner=[0.8, 2.4, 0.1], shrub=[1.6, 1.2, 1.6])
    vehicle_size = dict(sedan=[1.9, 1.5, 4.5], city_bus=[2.5, 3.1, 10.5])
    cars, cover, small = ('sedan',), ('granite_bench', 'planter_box', 'art_block', 'road_barrier'), ('cafe_set', 'bike_rack', 'bin_pair', 'glass_poster_stand')
    titles = {'landmark': 'Amphitheatre and fountain between two towers', 'straight-a': 'High street promenade', 'straight-b': 'Street with a mural wall', 'corner-a': 'Glass corner', 'corner-b': 'Corner cafe', 'tee-a': 'Tee', 'tee-b': 'Tee with a sculpture', 'crossing-a': 'Avenue crossing', 'crossing-b': 'Crossing with a light mast',
              'dense-a': 'Tower lobby passage', 'dense-b': 'Building site with a crane', 'dense-c': 'Mural alleys', 'plaza': 'Bus stop plaza', 'high': 'Covered footbridge', 'base': 'Underground car park ramp', 'edge': 'Tower fronts', 'edge-corner': 'Corner tower'}

    PODIUM, FLOOR = 8.4, 3.9                                    # two shop floors of 4.2 m; office and flat floors above

    def fill(s, b, rect):
        """Real heights: shops on two floors, and towers of six to twelve floors over them. A tower fills the back of its lot, so with the next block it makes one deep building."""
        H, (W, D) = s.PODIUM, (b.d['size'][0] / 2, b.d['size'][1] / 2)
        for n, p in enumerate(strips(rect, 10.5, b.rng)):
            x0, x1, z0, z1, f = p
            b.box(s.wall, x0, x1, 0, H, z0, z1)
            slab(b, p, 'shop_glass', 0.3, 3.4, 0.08)
            slab(b, p, 'timber_slat', 4.24, 4.4, 1.5, 'wood')
            slab(b, p, b.rng.choice(('shop_glass', 'shop_glass', 'mural')), 4.7, 7.8, 0.1)
            if min(x1 - x0, z1 - z0) > 4 and b.rng.random() < 0.62:       # a tower on the shops, set back from the street and from lower neighbours
                h = H + s.FLOOR * b.rng.choice((6, 7, 8, 9, 10, 12))
                at = lambda v, lo, edge: v if abs(abs(v) - edge) < 0.2 else v + (1.6 if lo else -1.6)
                a0, a1, c0, c1 = at(x0, 1, W), at(x1, 0, W), at(z0, 1, D), at(z1, 0, D)
                if min(a1 - a0, c1 - c0) < 2.8:
                    a0, a1, c0, c1 = x0, x1, z0, z1
                    if f in 'EW':
                        a0, a1 = (x0, x1 - 1.6) if f == 'E' else (x0 + 1.6, x1)
                    else:
                        c0, c1 = (z0, z1 - 1.6) if f == 'S' else (z0 + 1.6, z1)
                b.box('curtain_glass', a0, a1, H, h, c0, c1, solid='glass')
                fx, fz, dx, dz = front(p, -1.2)
                b.hook(fx, 12.6, fz)
                b.perch(*(lambda q: (q[0], H, q[1]))(front(p, -0.8)[:2]))
            else:
                b.perch((x0 + x1) / 2, H, (z0 + z1) / 2)
            spread(b, p, H - 0.1)

    def edge(s, b, w):
        """The border: towers only, so nobody looks out of the city."""
        b.box(s.ground, -w, w, -0.12, 0, -4.5, 4.5)
        s.fill(b, (-w, w, -4.4, 2.2, 'S'))
        b.d['hooks'].clear()
        b.d['perches'].clear()

    def over(s, b):
        super().over(b, 4.7, 8.0)

    def middle(s, b):
        b.box('lawn', -6, 6, 0, 0.16, -4.5, 4.5)
        ring(b, 'mural', 0, 0, 1.6, 2.0, 0.16, 3.0, 10, gaps=((60, 130), (240, 300)))
        b.box('steel', -3.4, 3.4, 4.6, 4.8, -2.4, 2.4, solid='metal')
        for x, z in ((-3.1, -2.1), (3.1, -2.1), (-3.1, 2.1), (3.1, 2.1)):
            b.post('steel', x, z, 0.12, 0, 4.6, solid='metal')
        b.hook(-3.7, 4.7, 0)
        b.hook(3.7, 4.7, 0)
        b.car('city_bus', 10.4, -4.0, PI / 2)

    def high(s, b):
        super().high(b, 8.4)

    def dress(s, b, sides):
        """Street trees at the kerb, one to an arm."""
        super().dress(b, sides)
        for k, (dx, dz) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            if sides[k] == 'road' and not (b.d['role'] == 'high' and dx):
                e = (1 if k % 2 else -1) * 6.55
                b.tree(dx * 13.4 + abs(dz) * e, dz * 13.4 + abs(dx) * e, 5.4, 1.9)

    def landmark(s, b):
        b.box(s.ground, -32, 32, -0.12, 0, -16, 16)
        cx = 2.0
        b.post('fountain', cx, 0, 3.2, 0, 0.12, n=16)
        for i, r in enumerate((5.4, 6.7, 8.0)):                 # three rows of steps, open to the west and the east
            ring(b, 'granite_paver', cx, 0, r, r + 1.3, 0, 0.45 * (i + 1), 20, gaps=((62, 118), (242, 298)))
        for x0, x1, k, n in ((-9.6, 2.8, -1, 11), (1.2, 13.4, 1, 13)):      # two towers, 47 and 55 m, with a glass lobby at the foot
            z0, z1 = sorted((k * 9.9, k * 16))
            b.box('curtain_glass', x0, x1, 0, 4.4 + s.FLOOR * n, z0, z1, solid='glass')
            y = 4.4
            for q in range(3):                                  # ledges to swing from
                b.box('pale_concrete', x0, x1, y, y + 0.3, *sorted((k * 9.4, k * 9.9)))
                for x in (x0 + 2.4, x1 - 2.4):
                    b.hook(x, y - 0.1, k * 9.3)
                y += s.FLOOR
        b.box('steel', -7.4, 12.6, 8.6, 9.0, -1.2, 1.2, solid='metal')   # a beam sculpture across the bowl
        for x in (-7.2, 12.4):
            b.box('steel', x - 0.4, x + 0.4, 0, 8.6, -0.9, 0.9, solid='metal')
        for x in (-4, 2, 8):
            b.hook(x, 8.5, 1.4)
        b.perch(2, 9.0, 0)
        s.fill(b, (-32, -24.2, -16, 16, 'E'))
        s.fill(b, (20.4, 32, -16, 16, 'W'))
        for x, z in ((-7, 10.5), (11, -10.5), (-12.0, -11)):
            b.prop('granite_bench', x, z, 0.6, True)
        b.car('sedan', -20.4, 8, 0.05)


class Zoo(Place):
    name, title, wall = 'manila_zoo', 'Manila Zoo', 'rockwork'
    ground, kerb, setback = 'zoo_path', 'zoo_soil', 1.2
    colors = dict(zoo_path='#a5957c', zoo_soil='#6f5d43', rockwork='#8d8473', mesh_steel='#6f7a70', viewing_glass='#7fa6a4', bamboo='#b79a5c', statue='#77736c', canopy='#e6e4de', fork='#8a6a48', crown='#b79a5c', timber='#7a5b3c', thatch='#a08a5a', lagoon='#4f7f72', bark='#5e4b38', leaf='#3f7a35', leaf_dark='#2f5f2c', sign='#3f7a4c', plaster='#d3c6a5')
    footprint = dict(rock=[2.0, 1.3, 1.6], log_bench=[2.4, 1.05, 0.8], concrete_planter=[2.4, 1.1, 1.0], feed_crates=[1.4, 1.4, 1.2], ticket_box=[1.2, 2.0, 1.2], drink_cooler=[1.0, 1.2, 0.8], info_board=[1.6, 1.8, 0.2], glass_terrarium=[1.4, 1.5, 0.6],
                     fern_clump=[1.2, 0.9, 1.2], hanging_vine=[2.0, 3.0, 0.4])
    vehicle_size = dict(tram_cart=[1.6, 2.1, 4.6], food_truck=[2.1, 2.8, 5.4])
    cars, cover, small = ('tram_cart', 'food_truck'), ('rock', 'log_bench', 'concrete_planter', 'feed_crates'), ('ticket_box', 'drink_cooler', 'info_board', 'glass_terrarium')
    titles = {'landmark': 'Lagoon with an island and a bridge', 'straight-a': 'Path between open enclosures', 'straight-b': 'Path by the big cat rocks', 'corner-a': 'Corner under a fig tree', 'corner-b': 'Corner with a viewing deck', 'tee-a': 'Tee', 'tee-b': 'Tee at the plains', 'crossing-a': 'Crossing', 'crossing-b': 'Crossing with a signpost',
              'dense-a': 'Reptile house', 'dense-b': 'Butterfly garden under a net', 'dense-c': 'Botanical walks', 'plaza': 'Dancing fountain', 'high': 'Treetop deck walk', 'base': 'Keeper yard', 'edge': 'Outer wall and trees', 'edge-corner': 'Wall corner'}

    # Who lives where, in turn; the second number is how wide a pen it needs.
    KINDS = (('tiger', 5), ('zebra', 7), ('crocodile', 7), ('lion', 5), ('deer', 4), ('ostrich', 5), ('macaque', 4), ('white_tiger', 5), ('capybara', 4), ('peacock', 4))
    waiting = []

    def lodger(s, wide):
        if not s.waiting:
            s.waiting.extend(s.KINDS)
        k = next((q for q, (_, w) in enumerate(s.waiting) if w <= wide), None)
        return s.waiting.pop(k)[0] if k is not None else 'peacock'

    def pen(s, b, p, deck=True):
        """An enclosure: made rock on three sides, clear glass to the path, and over some fronts a slim viewing deck under bamboo."""
        x0, x1, z0, z1, f = p
        t = 0.35
        for r, side in (((x0, x1, z0, z0 + t), 'N'), ((x0, x1, z1 - t, z1), 'S'), ((x0, x0 + t, z0, z1), 'W'), ((x1 - t, x1, z0, z1), 'E')):
            b.box('rockwork', r[0], r[1], 0, 0.35 if side == f else 3.0, r[2], r[3])
        slab(b, p, 'viewing_glass', 0.35, 3.0, 0.08, 'glass', off=-0.22)
        gx, gz, dx, dz = front(p, -0.22)
        L = (z1 - z0) if dx else (x1 - x0)
        deep = (x1 - x0) if dx else (z1 - z0)
        q = min(1.9, deep * 0.2) if deep > 5.5 else 0
        b.d.setdefault('pens', []).append([round(v, 2) for v in (gx, 0.15, gz, -dx, -dz, L - 0.7, deep - 0.6 - (2.35 * q + 0.35 if q else 0.3))] + [s.lodger(L), max(1, round((L - 0.5) / 4.2)) if deck else 0])      # last: the bays between the columns of the deck
        if deck:
            fx, fz, _, _ = front(p, -1.4)
            w, d = (2.4, L) if dx else (L, 2.4)
            b.box('timber', fx - w / 2, fx + w / 2, 3.3, 3.5, fz - d / 2, fz + d / 2)            # the deck
            n = max(1, round((L - 0.5) / 4.2))                  # a post every four metres, or the deck would sag
            for k in range(n + 1):
                u = (L / 2 - 0.25) * (2 * k / n - 1)
                for e in (-1, 1):
                    b.post('timber', fx + (e * 0.95 if dx else u), fz + (u if dx else e * 0.95), 0.14, 0, 6.6)
            b.box('bamboo', fx - w / 2, fx + w / 2, 6.60, 6.74, fz - d / 2, fz + d / 2, solid='wood')
            for e in (-1, 1):                                   # rails at the back and at both ends; the front is open to land on
                if dx:
                    b.box('timber', fx - w / 2, fx + w / 2, 3.5, 4.5, fz + e * (d / 2 - 0.05) - 0.04, fz + e * (d / 2 - 0.05) + 0.04, solid='wood')
                else:
                    b.box('timber', fx + e * (w / 2 - 0.05) - 0.04, fx + e * (w / 2 - 0.05) + 0.04, 3.5, 4.5, fz - d / 2, fz + d / 2, solid='wood')
            bx, bz = fx - dx * (w / 2 - 0.05), fz - dz * (d / 2 - 0.05)
            b.box('timber', bx - (0.04 if dx else w / 2), bx + (0.04 if dx else w / 2), 3.5, 4.5, bz - (d / 2 if dx else 0.04), bz + (d / 2 if dx else 0.04), solid='wood')
            b.perch(fx, 3.5, fz)
        else:                                                   # two tall poles carry a banner, and the hook
            hx, hz, _, _ = front(p, 0.12)
            for e in (-1, 1):
                b.post('bamboo', hx + (0 if dx else e * 1.5), hz + (e * 1.5 if dx else 0), 0.09, 0, 6.9, solid='wood')
            a, c = (0.08, 1.7) if dx else (1.7, 0.08)
            b.box('bamboo', hx - a, hx + a, 6.52, 6.68, hz - c, hz + c, solid='wood')
        gx, gz, _, _ = front(p, 0.25)
        b.hook(gx, 6.5, gz)
        if q:
            back = deep / 2 - 0.35 - q
            cx, cz = (x0 + x1) / 2 - dx * back, (z0 + z1) / 2 - dz * back
            b.put('dome', 'rockwork', cx, 0, cz, q, b.rng.uniform(2.6, 4.2), q)
            ends = b.rng.choice((-1, 1)) * (L / 2 - 1.3)
            b.tree(cx + (0 if dx else ends), cz + (ends if dx else 0), b.rng.uniform(7.5, 10), 2.9, leaf=b.rng.choice(('leaf', 'leaf', 'leaf_dark')))

    def house(s, b, p):
        x0, x1, z0, z1, f = p
        b.box('plaster', x0, x1, 0, 4.6, z0, z1)
        slab(b, p, 'viewing_glass', 0.7, 3.0, 0.08)
        b.roof('thatch', x0, x1, 4.6, z0, z1, min(2.4, 0.35 * min(x1 - x0, z1 - z0)), 'z' if f in 'EW' else 'x', over=0.0, solid='wood')
        spread(b, p, 4.6)

    def fill(s, b, rect):
        for n, p in enumerate(strips(rect, 10.0, b.rng)):
            if b.d['role'] in ('dense', 'base', 'edge') or min(p[1] - p[0], p[3] - p[2]) < 4:
                s.house(b, p)
            else:
                s.pen(b, p, deck=(n + b.d.setdefault('turn', 0)) % 2 == 0)
        b.d['turn'] = b.d.get('turn', 0) + 1

    def shelter(s, b):
        b.box('timber', -9.5, 9.5, 3.4, 3.6, -10.5, -3.6, solid='wood')
        b.roof('thatch', -9.5, 9.5, 3.6, -10.5, -3.6, 2.2, over=0.0, solid='wood')
        for x in (-9.2, -4.6, 4.6, 9.2):
            b.post('timber', x, -4, 0.2, 0, 3.4, solid='wood')

    def dress(s, b, sides):
        """The houses are low: a timber gateway at each end of their walks carries the high hooks."""
        super().dress(b, sides)
        if b.d['role'] not in ('dense', 'base'):
            return
        for k, (sx, sz) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            if sides[k] == 'wall':
                continue
            w, t = {'road': 6.85, 'path': 1.95}[sides[k]], 13.7
            for e in (-1, 1):
                b.post('timber', sx * t + (e * w if sz else 0), sz * t + (e * w if sx else 0), 0.16, 0, 7.3, solid='wood')
                b.hook(sx * t + (e * w * 0.5 if sz else 0), 6.35, sz * t + (e * w * 0.5 if sx else 0))
            a, c = (w + 0.5, 0.11) if sz else (0.11, w + 0.5)
            b.box('timber', sx * t - a, sx * t + a, 6.7, 6.95, sz * t - c, sz * t + c, solid='wood')

    def over(s, b):
        b.box('plaster', -2.4, 2.4, 3.6, 5.4, -7, 7)
        b.box('viewing_glass', -2.4, 2.4, 5.4, 5.6, -7, 7, solid='glass')
        b.hook(0, 5.5, -7.3)
        b.hook(0, 5.5, 7.3)

    def high(s, b):
        super().high(b, 6.9, 'timber')

    def middle(s, b):
        b.post('rockwork', 0, 0, 3.4, 0, 0.5, n=18)
        b.post('lagoon', 0, 0, 3.0, 0.5, 0.56, n=18, solid=None)
        J = b.d.setdefault('jets', [])
        for r, n, lean, high, part in ((2.5, 16, -0.34, 2.6, 0), (1.45, 10, -0.10, 4.2, 1), (0.0, 1, 0.0, 7.0, 2)):
            for q in range(n):                                  # two rings that bow to the middle, and the tall one
                a = 2 * PI * q / n
                J.append([round(v, 3) for v in (math.sin(a) * r, 0.5, math.cos(a) * r, math.sin(a) * lean, math.cos(a) * lean, high)] + [part, round(q / n, 3)])
        for x, z in ((-8.6, -9), (8.6, 10)):
            b.tree(x, z, 8.0, 2.6)
            b.hook(x + (1.0 if x < 0 else -1.0), 7.0, z)

    def edge(s, b, w):
        b.box('zoo_soil', -w, w, -0.12, 0, -4.5, 4.5)
        b.box('plaster', -w, w, 0, 4.2, 1.6, 2.0)
        for k in range(max(1, int(w / 2.6))):
            x = -w + 1.7 + (2 * w - 3.4) * (k + 0.5) / max(1, int(w / 2.6))
            b.tree(x, b.rng.uniform(-2.2, -1), b.rng.uniform(7.5, 10.5), 1.65, leaf=b.rng.choice(('leaf', 'leaf_dark')))

    def landmark(s, b):
        for x0, x1 in ((-32, -8.6), (12.6, 32)):
            b.box(s.ground, x0, x1, -0.12, 0, -16, 16)
        for z0, z1 in ((-16, -11.5), (11.5, 16)):
            b.box(s.ground, -8.6, 12.6, -0.12, 0, z0, z1)
        b.box('zoo_soil', -8.6, 12.6, -1.6, -1.3, -11.5, 11.5)     # wading depth: nobody has to swim
        b.box('lagoon', -8.6, 12.6, -1.3, -0.55, -11.5, 11.5, solid=None)
        for z, t in ((-11.2, 1), (11.2, -1)):
            for i in range(4):                                  # steps out of the water
                b.box('rockwork', -8.6, 12.6, -1.6, -0.12 - 0.36 * i, *sorted((z - t * 0.3 + t * 0.5 * i, z - t * 0.3 + t * 0.5 * (i + 1))))
        cx = 2.0
        b.post('rockwork', cx, 0, 4.4, -1.5, 0.1, 4.0, n=14)
        b.tree(cx, 0, 10.5, 4.0)
        b.put('dome', 'rockwork', cx + 1.6, 0.0, 1.8, 1.5, 2.0, 1.5)
        b.box('rockwork', 10.9, 12.5, -1.6, 2.9, 2.4, 7.4)      # the falls
        b.d['falls'] = [[10.84, 2.72, 4.9, -1, 0, 3.4, 3.25]]
        J = b.d.setdefault('jets', [])
        for e in (-1, 1):                                       # the dancing water, on both sides of the bridge
            for q in range(9):
                J.append([round(-6.6 + q * 1.5, 2), -0.55, e * 8.2, 0, 0, 5.2, 3, round(q / 9, 3)])
            for q in range(7):
                J.append([round(-6.2 + q * 0.62 * 1.2, 2), -0.55, e * (4.9 + 0.34 * abs(q - 3)), 0, round(-0.22 * e, 2), 3.0, 4, round(q / 7, 3)])
        # the way in: a round white roof with a hole in it, on four columns that fork like trees, a crown of bamboo on top, and the elephant before it
        ex, ez = -16.0, -10.4
        for x0, x1, z0, z1 in ((-3.3, 3.3, -5.2, -2.0), (-3.3, 3.3, 2.0, 5.2), (-5.2, -2.0, -2.0, 2.0), (2.0, 5.2, -2.0, 2.0)):
            b.box('canopy', ex + x0, ex + x1, 5.5, 5.95, ez + z0, ez + z1)
        for x in (-1, 1):
            for z in (-1, 1):
                b.post('fork', ex + x * 3.7, ez + z * 2.5, 0.3, 0, 5.5, solid='wood')
        for k in range(10):
            t = 2 * PI * (k + 0.5) / 10
            b.post('crown', ex + math.sin(t) * 3.1, ez + math.cos(t) * 3.1, 0.3, 5.95, 8.4, solid='wood')
        for x in (-19.2, -12.8):
            b.hook(x, 5.4, ez + 5.5)
            b.hook(x, 5.4, ez - 5.3)
        b.box('statue', -13.6, -11.0, 0, 0.9, 3.6, 7.8)
        b.box('statue', -12.95, -11.65, 0.9, 3.2, 4.3, 6.7)
        for x0, x1 in ((-9.4, -2.0), (6.0, 13.4)):              # the bridge in two halves
            b.box('timber', x0, x1, -0.1, 0.1, -1.4, 1.4, solid='wood')
            for z in (-1.35, 1.35):
                b.box('timber', x0, x1, 0.95, 1.05, z - 0.05, z + 0.05, solid=None)
        for x in (-8.9, 12.9):                                  # rope towers at both ends
            for z in (-8.4, 8.4):
                b.post('timber', x, z, 0.2, 0, 8.2, solid='wood')
                b.hook(x + (0.4 if x < 0 else -0.4), 8.0, z)
        for a in (0.6, 2.7, 4.8):
            beam(b, 'bark', (cx, 7.4, 0), (cx + math.sin(a) * 3.6, 9.2, math.cos(a) * 3.6), 0.3, 0.3)
            b.hook(cx + math.sin(a) * 3.2, 8.6, math.cos(a) * 3.2)
        s.fill(b, (-32, -23.2, -16, 16, 'E'))
        s.fill(b, (19.6, 32, -16, 16, 'W'))
        for x, z in ((-20.6, -4.5), (-20.0, 9), (-11.8, 13.4)):
            b.prop('log_bench', x, z, 1.5, True)


class Treetops(Place):
    """Wooden decks high in the crowns. Height 0 is the main deck; the forest floor is 26 m below and out of reach."""
    name, title, wall = 'treetops', 'Treetops', 'woven_bamboo'
    road, path, setback = 6.0, 2.2, 0.0
    ground = kerb = 'deck_plank'
    mast = 'bark_giant'
    FLOOR, CROWN = -26.0, 21.0
    half = (16.0, 16.0)
    colors = dict(deck_plank='#8c7352', bark_giant='#6a5542', balete_root='#7d6a54', woven_bamboo='#a8925c', thatch='#7f6a40', rope='#a08f68', moss='#5d7a38', karst='#8a8c7e', leaf='#3f7a35', leaf_dark='#2c5a2a', leaf_light='#6a9a3f', mist='#b9c9c4', timber='#6d5238')
    footprint = dict(log_barrier=[2.4, 1.1, 0.8], crate_stack=[1.4, 1.5, 1.2], rope_coil_stack=[1.6, 1.1, 1.4], root_knot=[2.0, 1.3, 1.4], orchid_basket=[0.8, 1.0, 0.8], clay_jar=[0.7, 0.9, 0.7], bamboo_screen=[1.8, 1.8, 0.15], lantern_post=[0.4, 2.2, 0.4],
                     fern_clump=[1.2, 0.9, 1.2], hanging_vine=[2.0, 3.0, 0.4], hanging_moss=[1.6, 1.4, 0.3])
    vehicle_size = dict(fuel_drums=[1.6, 1.0, 1.6], winch_engine=[1.8, 1.6, 2.2])
    cars, cover, small = ('fuel_drums', 'winch_engine'), ('log_barrier', 'crate_stack', 'rope_coil_stack', 'root_knot'), ('orchid_basket', 'clay_jar', 'bamboo_screen', 'lantern_post')
    titles = {'landmark': 'The great balete: a tower of roots you can climb through', 'straight-a': 'Main deck between giants', 'straight-b': 'Deck along a fallen trunk', 'corner-a': 'Bend round a trunk', 'corner-b': 'Bend with a hanging hut', 'tee-a': 'Tee deck', 'tee-b': 'Tee with a crane arm', 'crossing-a': 'Crossing deck',
              'crossing-b': 'Crossing with a crow\'s nest', 'dense-a': 'Tunnel of fig roots', 'dense-b': 'Village of nests', 'dense-c': 'Four rope walks', 'plaza': 'Waterfall gap', 'high': 'Two rope bridges', 'base': 'Ranger camp', 'edge': 'Wall of trunks', 'edge-corner': 'Corner trunks'}

    def mist(s, b, w=16, d=16):
        b.box('mist', -w, w, s.FLOOR - 0.4, s.FLOOR, -d, d, solid=None)

    def deck(s, b, x0, x1, z0, z1, y=0.):
        b.box(s.ground, x0, x1, y - 0.18, y, z0, z1, solid='wood')
        along = x1 - x0 > z1 - z0                               # two bearers below, braced to the nearest trunk in the finished model
        for t in (0.22, 0.78):
            if along:
                z = z0 + (z1 - z0) * t
                b.box('timber', x0, x1, y - 0.62, y - 0.18, z - 0.14, z + 0.14, solid='wood')
            else:
                x = x0 + (x1 - x0) * t
                b.box('timber', x - 0.14, x + 0.14, y - 0.62, y - 0.18, z0, z1, solid='wood')

    def floor(s, b, sides):
        s.mist(b)
        w = [dict(road=s.road, path=s.path, wall=0)[k] for k in sides]
        c = max(w)
        s.deck(b, -c, c, -c, c)
        for k, (sx, sz) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            if w[k] and c < 16:
                if sz:
                    s.deck(b, -w[k], w[k], *sorted((sz * c, sz * 16)))
                else:
                    s.deck(b, *sorted((sx * c, sx * 16)), -w[k], w[k])

    def giant(s, b, x, z, r, crown=True):
        """A trunk as wide as a room, with limbs to swing from and leaves far above."""
        b.post('bark_giant', x, z, r * 1.15, s.FLOOR, -4, r, n=12, solid='wood')
        b.post('bark_giant', x, z, r, -4, s.CROWN, r * 0.72, n=12, solid='wood')
        if crown:
            m = min(s.half[0] - abs(x), s.half[1] - abs(z))
            b.put('leaves', b.rng.choice(('leaf', 'leaf_dark')), x, s.CROWN + 2, z, min(6.5, m + 3), 3.6, 1, solid=None)

    def fill(s, b, rect):
        x0, x1, z0, z1, f = rect
        for p in strips(rect, 10.0, b.rng):
            x0, x1, z0, z1, f = p
            w, d = x1 - x0, z1 - z0
            if min(w, d) < 3.2:
                continue
            fx, fz, dx, dz = front(p, 0.0)
            r = min(1.9, min(w, d) * 0.22)
            out = r + 2.3                                       # the trunk stands behind a strip of deck
            cx, cz = (fx - dx * out, fz - dz * out)
            if abs(dx * (cx - (x0 + x1) / 2)) + r > w / 2 and dx or dz and abs(cz - (z0 + z1) / 2) + r > d / 2:
                cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
            half = min((d if dx else w) / 2 - 0.2, 4.6)
            deep = min(w if dx else d, out + r + 1.2)
            q = sorted((fx, fx - dx * deep)) + sorted((cz - half, cz + half)) if dx else sorted((cx - half, cx + half)) + sorted((fz, fz - dz * deep))
            q = [max(q[0], x0), min(q[1], x1), max(q[2], z0), min(q[3], z1)]
            s.deck(b, *q)
            s.giant(b, cx, cz, r)
            y = b.rng.choice((4.4, 5.2, 6.0))                   # a nest round the trunk
            e = min(r + 1.7, half, deep / 2 if min(w, d) < 7 else 9, s.half[0] - 0.05 - abs(cx), s.half[1] - 0.05 - abs(cz))
            for sx, sz, hx, hz in ((0, -1, e, (e - r) / 2), (0, 1, e, (e - r) / 2), (-1, 0, (e - r) / 2, r), (1, 0, (e - r) / 2, r)):
                m = (e + r) / 2
                b.put('box', 'deck_plank', cx + sx * m, y, cz + sz * m, 2 * hx, 0.16, 2 * hz, solid='wood')
            b.perch(cx + dx * (e - 0.6), y + 0.08, cz + dz * (e - 0.6))
            if b.rng.random() < 0.5:
                b.put('prism', 'thatch', cx, y + 4.2, cz, 2 * e, 1.6, 2 * e, solid='wood')
            for k, h in enumerate((8.2, 12.6)):                 # limbs over the deck
                t = b.rng.uniform(-0.45, 0.45)
                reach = r + 3.6
                ex, ez = cx + (dx * math.cos(t) + dz * math.sin(t)) * reach, cz + (dz * math.cos(t) + dx * math.sin(t)) * reach
                beam(b, 'bark_giant', (cx, h - 0.9, cz), (ex, h + 0.5, ez), 0.5 - 0.1 * k, 0.5 - 0.1 * k)
                b.hook(cx + (ex - cx) * 0.9, h - 0.1, cz + (ez - cz) * 0.9)

    def shelter(s, b):
        s.deck(b, -10, 10, -11.6, -5.9)
        b.box('timber', -9.8, 9.8, 3.6, 3.8, -11.4, -3.4, solid='wood')
        b.roof('thatch', -9.8, 9.8, 3.8, -11.4, -3.4, 2.2, over=0.0, solid='wood')
        for x in (-9.5, -4.7, 4.7, 9.5):
            b.post('timber', x, -5.2 if abs(x) < 6 else -6.3, 0.18, 0, 3.6, solid='wood')

    def screen(s, b):
        super().screen(b)
        for x in (-1, 1):                                       # woven screens slung between two trunks, right across the block
            b.box(s.wall, *sorted((x * 5.9, x * 15.9)), -0.6, 3.4, 15.0, 15.8, solid='wood')
            b.post('bark_giant', x * 11, 14.4, 0.7, s.FLOOR, s.CROWN, 0.5, n=10, solid='wood')

    def over(s, b):
        """Roots that close over the walk like a tunnel."""
        for z in (-10, -5, 0, 5, 10):
            for sx in (-1, 1):
                b.box('balete_root', *sorted((sx * 2.3, sx * 2.8)), 0, 3.6, z - 0.4, z + 0.4, solid='wood')
            b.box('balete_root', -2.8, 2.8, 3.6, 4.4, z - 0.5, z + 0.5, solid='wood')
            if z in (-5, 5):
                b.hook(0, 4.6, z)

    def high(s, b):
        super().high(b, 7.0, 'timber')
        for x in (-9.5, 9.5):
            b.hook(x, 6.6, -1.8)

    def middle(s, b):                                           # the gap: the deck ends and water falls past it
        s.deck(b, 8, 16, 7.2, 14.5)
        for x, z in ((-8.6, 0), (5.6, -9.0)):
            s.giant(b, x, z, 1.3)
            b.hook(x + 1.7, 7.4, z + 1.2)
        b.box('mist', 11, 14, s.FLOOR, 18, -14.6, -14.2, solid=None)
        b.box('karst', 9.6, 15.6, s.FLOOR, 18, -16, -14.7, solid='concrete')      # the rock it falls down
        b.hook(12.5, 14.2, -14.2)

    def edge(s, b, w):
        s.mist(b, w, 4.5)
        n = max(2, int(2 * w / 3.6))
        for i in range(n):
            x = -w + 1.9 + (2 * w - 3.8) * i / (n - 1)
            r = b.rng.uniform(1.1, 1.75)
            b.post('bark_giant', x, b.rng.uniform(-1.8, 1.0), r, s.FLOOR, s.CROWN, r * 0.8, n=10, solid='wood')
        b.put('leaves', 'leaf_dark', 0, s.CROWN, 0, w, 4, 1, solid=None)

    def landmark(s, b):
        s.mist(b, 32)
        s.deck(b, -22, -10, -16, 16)
        s.deck(b, 13.8, 18.2, -16, 16)
        cx = 2.0
        for z0, z1 in ((-3.0, 3.0),):                            # the way through, inside the root tower
            s.deck(b, -10, 13.8, z0, z1)
        n = 14
        for i in range(n):                                      # hanging roots stand in a ring and leave doors on the deck
            a = (i + 0.5) / n * 2 * PI
            x, z = cx + math.sin(a) * 5.6, math.cos(a) * 5.6
            y0 = 3.4 if abs(z) < 2.6 else s.FLOOR
            b.post('balete_root', x, z, 0.75, y0, 20, 0.5, n=8, solid='wood')
        for k, y in enumerate((5.0, 10.0, 15.0)):               # floors inside, each half open so you can swing up
            z0, z1 = ((-4.4, 0), (0, 4.4), (-4.4, 0))[k]
            b.box('deck_plank', cx - 4.0, cx + 4.0, y - 0.18, y, z0, z1, solid='wood')
            b.perch(cx, y, (z0 + z1) / 2)
            b.hook(cx, y - 0.4, 0.4 if k % 2 == 0 else -0.4)
            for a in (0.8, 2.4, 3.9, 5.5):
                q = a + 0.35 * k
                beam(b, 'balete_root', (cx + math.sin(q) * 5.4, y + 1.5, math.cos(q) * 5.4), (cx + math.sin(q) * 9.6, y + 2.6, math.cos(q) * 9.6), 0.5, 0.5)
                b.hook(cx + math.sin(q) * 8.6, y + 1.9, math.cos(q) * 8.6)
        for a in range(5):
            b.put('leaves', ('leaf', 'leaf_dark', 'leaf_light')[a % 3], cx + math.sin(a * 1.26) * 6, 21.5, math.cos(a * 1.26) * 6, 6.5, 3.4, 1, solid=None)
        for x, z in ((-7.4, 0), (11.4, 0)):
            b.prop('root_knot', x, z - 1.9, 0, True)
        s.half = (32.0, 16.0)
        for z in (-12.4, 12.4):
            s.giant(b, 21.4, z, 1.5)
        s.half = (32.0, 16.0)
        s.fill(b, (-32, -22, -16, 16, 'E'))
        s.fill(b, (24.0, 32, -9, 9, 'W'))
        s.half = (16.0, 16.0)
        s.deck(b, 18.2, 24, -3, 3)
        for x, z in ((-20.4, 9), (-11.8, -9), (-20.2, -4)):
            b.prop('log_barrier', x, z, 1.5, True)


PLACES = {c.name: c for c in (Treetops, MallOfAsia, Megamall, Glorietta, AliMall, BGC, Zoo, OceanPark)}


def build(P):
    """Place.build with an escalator in the blocks that have one: it has to be known before the galleries are made."""
    s = P()
    if isinstance(s, Mall):
        inner = s.floor

        def floor(b, sides):
            inner(b, sides)
            s.start(b, b.d['name'])
        s.floor = floor
    return s.build()



def meet(plan):
    """No rail stands where the floor goes on behind it: two galleries that meet, or a deck between them."""
    for m in plan['modules']:
        F = [i for i in m['items'] if i['material'] == 'gallery' and not i['yaw']]
        on = lambda x, z, y: any(abs(i['y'] + i['h'] / 2 - y) < 0.05 and abs(x - i['x']) < i['w'] / 2 and abs(z - i['z']) < i['d'] / 2 for i in F)
        for kind in ('items', 'solids'):
            out = []
            for i in m[kind]:
                w, h, d = (i['w'], i['h'], i['d']) if kind == 'items' else (i['hx'] * 2, i['hy'] * 2, i['hz'] * 2)
                y = i['y'] - h / 2
                if (i.get('material') or i['surface']) not in ('rail_glass', 'glass') or i['yaw'] or i['rx'] or abs(h - 1.05) > 0.01 or min(w, d) > 0.07 or y < 1:
                    out.append(i)
                    continue
                along, n = ('x', w) if w > d else ('z', d)
                q = max(1, round(n / 0.2))
                keep = []
                for k in range(q):
                    a, e = i[along] - n / 2 + n * k / q, i[along] - n / 2 + n * (k + 1) / q
                    at = (a + e) / 2
                    if all(on(*((at, i['z'] + o) if along == 'x' else (i['x'] + o, at)), y) for o in (-0.45, 0.45)):
                        continue
                    if keep and abs(keep[-1][1] - a) < 1e-6:
                        keep[-1][1] = e
                    else:
                        keep.append([a, e])
                if keep == [[i[along] - n / 2, i[along] - n / 2 + n]] or len(keep) == 1 and abs(keep[0][1] - keep[0][0] - n) < 1e-6:
                    out.append(i)
                    continue
                for a, e in keep:
                    if e - a > 0.3:
                        new = {**i, along: (a + e) / 2}
                        new[{'x': 'w', 'z': 'd'}[along] if kind == 'items' else 'h' + along] = (e - a) if kind == 'items' else (e - a) / 2
                        out.append(new)
            m[kind] = out
    return plan


def decor(plan, P):
    """What hangs in a mall: under the galleries, and from the roof beams over the open halls. Nothing here stops anybody."""
    if not (isinstance(P, type) and issubclass(P, Mall) or isinstance(P, Mall)):
        return plan
    size = {**plan['footprint'], **plan['vehicle_size']}
    for m in plan['modules']:                                       # nothing stands under a bumper
        for q in m['props']:
            for v in m['vehicles']:
                w, _, d = size[v['kind']]
                r = max(size[q['id']][0], size[q['id']][2]) / 2 + 0.25
                c, n = math.cos(v['yaw']), math.sin(v['yaw'])
                a, e = c * (q['x'] - v['x']) - n * (q['z'] - v['z']), n * (q['x'] - v['x']) + c * (q['z'] - v['z'])
                if not q['cover'] and q['y'] < 1 and abs(a) < w / 2 + r and abs(e) < d / 2 + r:
                    q['z'] = round(v['z'] + math.copysign(d / 2 + r + 0.1, q['z'] - v['z']), 3)
    lid = P.storey * P.floors + 2.2
    low, high = {'megamall': ('hanging_sign', 'sale_banner'), 'ali_mall': ('neon_sign', 'wire_tangle'), 'glorietta': ('hanging_plant', 'holiday_lights'), 'mall_of_asia': ('light_garland', None), 'ocean_park': (None, 'hanging_ray')}[P.name]
    for m in plan['modules']:
        if m['role'] in ('edge', 'dense', 'base'):
            continue
        add = lambda id, x, y, z, yaw=0.0: m['props'].append(dict(id=id, x=round(x, 3), y=round(y, 3), z=round(z, 3), yaw=round(yaw, 3), cover=False))
        floors = [i for i in m['items'] if i['material'] == 'gallery' and abs(i['y'] - P.storey + 0.15) < 0.01 and abs(min(i['w'], i['d']) - 2.2) < 0.01 and max(i['w'], i['d']) > 5 and not i.get('yaw')]
        for n, i in enumerate(floors):
            along = i['w'] < i['d']                                 # the shops stand along z
            if low == 'light_garland':
                side = 1 if (i['x'] if along else i['z']) < 0 else -1
                q = i['w' if along else 'd'] / 2 + 0.08
                add(low, i['x'] + side * q * along, P.storey - 0.33, i['z'] + side * q * (not along), PI / 2 if along else 0)
                if n % 2 == 0:
                    e = max(i['w'], i['d']) / 2 - 0.8
                    add('palm_pot', i['x'] - side * 0.45 * along + e * (not along), 0, i['z'] - side * 0.45 * (not along) + e * along, n)
            elif low and n % 2 == 0:
                add(low, i['x'], P.storey - 0.3, i['z'], 0 if along else PI / 2)
        if not high:
            continue
        S = [i for i in m['items'] if i['material'] == P.wall]
        free = lambda x, z, a: not any(abs(x - i['x']) < i['w'] / 2 + a and abs(z - i['z']) < i['d'] / 2 + 0.3 for i in S)
        for z in (-12, 4) if high != 'holiday_lights' else (-12, -4, 4, 12):
            for x in (0,) if high != 'holiday_lights' else (-3, 3):
                if free(x, z, 1.3) and not (P.name == 'megamall' and m['name'] in ('straight-b', 'plaza')) and not (m['role'] == 'landmark' and P.name in ('ali_mall', 'glorietta', 'ocean_park')) and not (P.name == 'ocean_park' and m['name'] in ('plaza', 'crossing-a')):
                    add(high, x, lid - 1.0, z)
        if m['role'] == 'landmark' and high == 'sale_banner':
            for x in (-6, 10):
                add(high, x, lid - 1.0, 4)
    return plan


if __name__ == '__main__':
    wrong = 0
    for n in sys.argv[1:] or PLACES:
        P, S = PLACES[n], STAGES[n]
        plan = build(P)
        plan = tidy(decor(meet(plan) if issubclass(P, Mall) else plan, P))
        folder = os.path.join(OUT, n)
        for q in ('blockout', 'sky'):
            os.makedirs(os.path.join(folder, q), exist_ok=True)
        json.dump(plan, open(os.path.join(folder, 'blockout', 'modules.json'), 'w'), separators=(',', ':'))
        bad = check(plan)
        seen = bases(plan)
        if seen:
            bad.append(f'{n}: the bases can see each other in stages {seen}')
        S.write(P, plan, OUT, shutil)
        wrong += len(bad)
        print(n, len(plan['modules']), 'blocks', sum(len(m['items']) for m in plan['modules']), 'shapes', len(bad), 'problems')
        for q in bad[:14]:
            print('   ', q)
    sys.exit(bool(wrong))
