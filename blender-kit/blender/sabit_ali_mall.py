"""SABIT: Ali Mall. The seventies: orange tiles, brown terrazzo, wood veneer, coffered ceilings, a round car ramp in the middle.

    python sabit_ali_mall.py --props all DIR
    python sabit_ali_mall.py --block NAME DIR
"""
import math
import os
import sys

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import sabit_divisoria as sd  # noqa: E402
import sabit_malls as ml  # noqa: E402
import sabit_mall_props as mp  # noqa: E402
from sabit_malls import METAL, PAINT, GLASS, GLOW, BLACK, WHITE, STEEL, WARM, block3, coarse, lin, rnd  # noqa: E402

SMALL, LARGE = ('tile_orange', 'ceiling_grid'), (ml.SHOPS,)
TILE = ml.tiles('terrazzo_brown', 'tile_orange', 'wood_veneer', 'ramp_concrete', 'ceiling_grid', 'narra_wood')
STYLE = dict(wall='mall_wall', storey=4.0, floors=3, roofed=True, lid=14.2, coffers=True, round=True, ground='terrazzo_brown', ground_tint=np.array((1.0, 1.0, 1.0)), side='wood_veneer', side_tint=(1.0, 1.0, 1.0), band=PAINT, band_tint=(0.60, 0.50, 0.36),
             pier='tile_orange', pier_tint=(1, 1, 1), skirt='tile_orange', skirt_tint=(0.7, 0.7, 0.7), edge=np.array(lin('#b8622a')), bar=np.array((0.30, 0.20, 0.10)), wood='wood_veneer', wood_tint=(1, 1, 1), sign_mat=PAINT, sign_tint=np.array((0.05, 0.03, 0.02)),
             ceil='ceiling_grid', ceil_tint=(0.88, 0.82, 0.70), lamp=np.array((1.0, 0.80, 0.52)), lamp_r=0.15, room=np.array((1.0, 0.86, 0.62)), rail='bars', sky_tint=(0.75, 0.82, 0.80), frame=np.array((0.5, 0.42, 0.3)), light=(1.0, 0.82, 0.58),
             rib=PAINT, rib_tint=(0.55, 0.45, 0.32), top=PAINT, top_tint=(0.35, 0.33, 0.3))


def ali_mall_material(name):
    return ml.material(name, 'ali_mall')


class AliMallModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return ali_mall_material(name)                     # looked up each time: the kit builder puts bare materials here


MODEL = 'AliMallModel'


def spiral(m, ramp):
    """The ramp as one smooth ribbon of concrete with an orange parapet and arrows on it."""
    L, cx, cz = coarse(m), 2.0, 0.0
    A = np.unwrap([math.atan2(i['x'] - cx, i['z'] - cz) for i in ramp])
    Y = np.array([i['y'] + i['h'] / 2 for i in ramp])
    if A[-1] < A[0]:
        A, Y = A[::-1], Y[::-1]
    r = float(np.mean([math.hypot(i['x'] - cx, i['z'] - cz) for i in ramp]))
    d = (A[1] - A[0]) / 2
    rise = (Y[1] - Y[0]) / 2
    n = len(A) * (4, 2, 1)[L]
    a = np.linspace(A[0] - d, A[-1] + d, n + 1)
    y = np.interp(a, [A[0] - d, *A, A[-1] + d], [Y[0] - rise, *Y, Y[-1] + rise])
    r0, r1, t = r - 1.9, r + 1.72, 0.3
    ring = lambda q, h: [(cx + math.sin(k) * q, v + h, cz + math.cos(k) * q) for k, v in zip(a, y)]

    def ribbon(mat, p, q, tint, flip=False, smooth=True):
        f = [(k, k + n + 1, k + n + 2, k + 1) for k in range(n)]
        m.add(mat, p + q, [g[::-1] for g in f] if flip else f, tint=tint, smooth=smooth)
    ribbon('ramp_concrete', ring(r0, 0), ring(r1, 0), (1, 1, 1))
    ribbon('ramp_concrete', ring(r0, -t), ring(r1 + 0.18, -t), (0.8, 0.8, 0.8), True)
    ribbon(PAINT, ring(r0, 0.12), ring(r0, -t), (0.55, 0.48, 0.36), False)      # inner edge with a kerb
    ribbon(PAINT, ring(r0 + 0.15, 0.12), ring(r0 + 0.15, 0), (0.55, 0.48, 0.36), True)
    ribbon(PAINT, ring(r0, 0.12), ring(r0 + 0.15, 0.12), lin('#d8a02c'))
    ribbon('tile_orange', ring(r1, 0), ring(r1, 0.8), (1, 1, 1), False)
    ribbon('tile_orange', ring(r1 + 0.18, 0.8), ring(r1 + 0.18, -t), (1, 1, 1), False)
    ribbon(PAINT, ring(r1 - 0.02, 0.8), ring(r1 + 0.2, 0.8), (0.62, 0.52, 0.38))
    for k in (0, -1):                                                        # the ends
        p = [(cx + math.sin(a[k]) * q, y[k] + h, cz + math.cos(a[k]) * q) for q, h in ((r0, -t), (r1 + 0.18, -t), (r1 + 0.18, 0.8), (r1, 0.8), (r1, 0), (r0, 0))]
        m.add(PAINT, p, [(0, 1, 2, 3, 4, 5) if k else (5, 4, 3, 2, 1, 0)], tint=(0.5, 0.42, 0.3))
    if L < 2:
        s = [k for k in range(n) if k % (8 if L == 0 else 4) < (4 if L == 0 else 2)]        # the dashed line and the arrows
        for k in s:
            p = [(cx + math.sin(a[j]) * q, y[j] + 0.006, cz + math.cos(a[j]) * q) for j in (k, k + 1) for q in (r - 0.05, r + 0.05)]
            m.add(PAINT, p, [(0, 1, 3, 2)], tint=lin('#c8b89a') * 0.8)
        for k in range(6, n - 4, (24, 12)[L]):                               # lamps under the turn above
            j = k + 2
            if y[j] > 3:
                ml.lampshade(m, cx + math.sin(a[j]) * r, y[j] - t - 0.005, cz + math.cos(a[j]) * r, 0.14, 0.9, STYLE['lamp'])
    return [(k, v) for k, v in zip(a, y)]


def glove_picture(m, i):
    """A tall picture in coloured glass: a pair of boxing gloves hung on a nail, rays behind. No person, no name."""
    L = coarse(m)
    side = 1 if i['x'] < 0 else -1
    m.push(i['x'] + side * i['w'] / 2, i['y'], i['z'], side * math.pi / 2)
    W, H = i['d'] / 2, i['h'] / 2
    block3(m, 'narra_wood', -W - 0.12, W + 0.12, -H - 0.12, H + 0.12, -i['w'], 0.02, (0.8, 0.65, 0.5))
    n = 24
    at, C = (0, 1.5), [lin(c) for c in ('#e0a83a', '#c86a24', '#8a2f1c', '#d8c070')]

    def rim(a):
        dx, dy = math.sin(a), math.cos(a)
        t = min((W * (1 if dx > 0 else -1) - at[0]) / dx if abs(dx) > 1e-6 else 99, (H * (1 if dy > 0 else -1) - at[1]) / dy if abs(dy) > 1e-6 else 99)
        return at[0] + dx * t, at[1] + dy * t
    A = sorted([k * 2 * math.pi / n for k in range(n)] + [math.atan2(sx * W - at[0], sy * H - at[1]) % (2 * math.pi) for sx in (-1, 1) for sy in (-1, 1)])
    for k in range(len(A)):
        a, b = rim(A[k]), rim(A[(k + 1) % len(A)])
        c = C[(int(A[k] / (2 * math.pi) * n + 0.01)) % 4]
        m.add(GLOW, [(*at, 0.03), (*b, 0.03), (*a, 0.03)], [(0, 1, 2)], tint=c * 0.55)
        if L < 2:
            m.tube(METAL, [(*at, 0.035), (*a, 0.035)], 0.018, 4, BLACK * 2)

    def shape(pts, c, z):
        cx, cy = np.mean(pts, 0)
        m.add(GLOW, [(cx, cy, z)] + [(x, y, z) for x, y in pts], [(0, 1 + k, 1 + (k + 1) % len(pts)) for k in range(len(pts))], tint=c)
        if L < 2:
            m.tube(METAL, [(x, y, z) for x, y in (*pts, pts[0])], 0.022, 4, BLACK * 2)
    for s in (-1, 1):                                                        # one glove each side, thumbs inwards
        X = lambda q: [(s * (0.95 + x), y - 0.75) for x, y in q][::s]
        m.tube(METAL, [(0, 2.05, 0.05), (s * 0.5, 1.2, 0.05), (s * 0.85, 0.45, 0.05)], 0.03, 5, lin('#e8dcc0'))
        shape(X([(-0.42, 0.55), (0.42, 0.55), (0.45, 1.15), (-0.45, 1.15)]), lin('#e8d8b0') * 0.7, 0.045)
        red = lin('#c8201c') * 0.75
        shape(X([(-0.42, 0.55), (-0.62, 0.1), (-0.72, -0.5), (-0.6, -1.05), (-0.2, -1.35), (0.3, -1.3), (0.66, -0.95), (0.74, -0.4), (0.6, 0.15), (0.42, 0.55)]), red, 0.045)
        shape(X([(-0.5, 0.2), (-0.82, 0.02), (-0.98, -0.35), (-0.86, -0.68), (-0.6, -0.66), (-0.5, -0.3)]), red * 1.35, 0.06)
        shape(X([(-0.1, -1.05), (0.35, -0.95), (0.5, -0.55), (0.2, -0.75)]), lin('#f08a6a') * 0.8, 0.062)
    m.pop()


def own(m, data, items, plan):
    done = set()
    ramp = [i for i in items if i['material'] == 'ramp']
    if ramp:
        spiral(m, ramp)
        done |= {id(i) for i in ramp} | {id(i) for i in items if i['material'] == 'tile_orange'}
        for i in items:
            if i['material'] == 'mall_wall' and i['shape'] == 'cylinder':
                ml.column(m, i['x'], i['z'], i['w'], 0, i['h'], dict(STYLE, pier='ramp_concrete', pier_tint=(0.95, 0.95, 0.95)))
                done.add(id(i))
    for i in items:
        if i['material'] == 'sign' and i['h'] > 4:
            glove_picture(m, i)
            done.add(id(i))
    return done


PROPS = {
    'kiosk': ('solid', mp.kiosk('wood_veneer', (1, 1, 1), '#c8622a', (0.6, 0.5, 0.36), 'LOCKETS   WATCH STRAPS')),
    'concrete_planter': ('solid', mp.planter_box('ramp_concrete', (0.95, 0.9, 0.82), lin('#b8622a'))),
    'ticket_booth': ('solid', mp.p_ticket_booth),
    'concrete_block': ('solid', sd.p_concrete_block),
    'phone_booth': ('breaks', mp.p_phone_booth), 'arcade_cabinet': ('breaks', mp.arcade('SPACE RAIDER')), 'record_bin': ('breaks', mp.p_record_bin), 'shoe_rack': ('breaks', mp.p_shoe_rack),
    'neon_sign': ('hangs', mp.p_neon_sign), 'wire_tangle': ('hangs', mp.p_wire_tangle),
    'old_sedan': ('explodes', mp.car('#a8641c', 'PKB 176', old=True)), 'food_cart': ('explodes', mp.food_cart('BANANA CUE', '#8a3a1c', '#e8c878')),
}
EYES = dict(landmark=[((-13.5, 1.7, -9.3), (3, 6.0, 1), 18), ((-1.5, 1.7, 0.5), (6, 7, -5), 16)])
SHEET = dict(title='ALI MALL', under='Two times of day: a rainy noon, and a power cut.', times=dict(rainy_noon='Rain on the skylights, warm round lamps', power_cut='The lamps are out'),
             layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32)], views=dict(wide=((-46, -54, 34), (0, 6, 4), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), hall=((-14, -2, 1.8), (6, 1, 4.0), 22)), gain=dict(), close_time='rainy_noon', close=[
                 ('The spiral ramp', (-14, -6, 1.7), (4, 2, 3.0), 26), ('Shop fronts', (-12, 24, 1.7), (-24, 30, 2.4), 28), ('Terrazzo and tile', (-14, 36, 1.7), (-8, 20, 1.0), 30)])
ml.setup(globals(), 'ali_mall')
block, lights, stopper, prop, horizon = (globals()[k] for k in ('block', 'lights', 'stopper', 'prop', 'horizon'))

if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'ali_mall')
