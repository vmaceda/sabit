"""SABIT: Megamall. White halls with a coloured stripe pattern of its own, three floors of shops, an ice rink in the middle.

    python sabit_megamall.py --props all DIR
    python sabit_megamall.py --block NAME DIR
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
from sabit_malls import METAL, PAINT, GLASS, GLOW, WHITE, STEEL, WARM, COOL, block3, coarse, lin, rnd  # noqa: E402

SMALL, LARGE = ('ceiling_grid',), (ml.SHOPS, 'barcode_panel')
TILE = ml.tiles('terrazzo', 'barcode_panel', 'ceiling_grid', 'ice_rink', 'wood_veneer', 'narra_wood')
STYLE = dict(wall='mall_wall', storey=4.5, floors=3, roofed=True, lid=15.7, ground='terrazzo', ground_tint=np.array((0.95, 0.95, 0.95)), side='barcode_panel', side_tint=(1.0, 1.0, 1.0), band=PAINT, band_tint=(0.74, 0.735, 0.72),
             pier=PAINT, pier_tint=(0.80, 0.795, 0.78), skirt=METAL, skirt_tint=STEEL * 0.8, edge=np.array((0.82, 0.82, 0.80)), bar=STEEL * 0.9, wood='wood_veneer', wood_tint=(1.7, 1.55, 1.3), sign_mat=METAL, sign_tint=np.array((0.09, 0.09, 0.095)),
             ceil='ceiling_grid', ceil_tint=(1, 1, 1), lamp=COOL, lamp_r=0.10, room=np.array((1.0, 0.95, 0.86)), rail='glass', sky_tint=(0.72, 0.86, 0.95), frame=np.array((0.82, 0.83, 0.84)), light=(1.0, 0.95, 0.88), top=PAINT, top_tint=(0.4, 0.4, 0.4))


def megamall_material(name):
    return ml.material(name, 'megamall')


class MegamallModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return megamall_material(name)                     # looked up each time: the kit builder puts bare materials here


MODEL = 'MegamallModel'


def own(m, data, items, plan):
    """The rink."""
    ice = [i for i in items if i['material'] == 'ice']
    if not ice:
        return set()
    i, L = ice[0], coarse(m)
    boards = [b for b in items if b['material'] == 'rail_glass' and min(b['w'], b['d']) > 0.1]
    x0, x1, z0, z1, y = i['x'] - i['w'] / 2, i['x'] + i['w'] / 2, i['z'] - i['d'] / 2, i['z'] + i['d'] / 2, i['y'] + i['h'] / 2 + 0.004
    cx, cz, r = (x0 + x1) / 2, (z0 + z1) / 2, 5.0
    n = (8, 4, 2)[L]
    rim = [(qx + r * math.sin(a), y, qz + r * math.cos(a)) for qx, qz, turn in ((x1 - r, z1 - r, 0), (x1 - r, z0 + r, 1), (x0 + r, z0 + r, 2), (x0 + r, z1 - r, 3))
           for a in ((turn + k / n) * math.pi / 2 for k in range(n + 1))]
    m.add('ice_rink', [(cx, y, cz)] + rim, [(0, k + 1, (k + 1) % len(rim) + 1) for k in range(len(rim))], tint=(1, 1, 1))
    red, blue = lin('#b8322c') * 0.7 + 0.15, lin('#2c5a9a') * 0.7 + 0.15
    third = (x1 - x0) / 6
    for x, w, c in ((cx, 0.3, red), (cx - third, 0.3, blue), (cx + third, 0.3, blue)):
        ml.flat(m, PAINT, x - w / 2, x + w / 2, z0 + 0.1, z1 - 0.1, y + 0.004, c)
    for x in (x0 + 3.0, x1 - 3.0):                                          # goal lines stop at the curve of the boards
        e = (z1 - z0) / 2 - r + math.sqrt(r * r - 4) - 0.1
        ml.flat(m, PAINT, x - 0.03, x + 0.03, cz - e, cz + e, y + 0.004, red)
    ml.annulus(m, PAINT, cx, cz, 2.9, 2.98, y + 0.005, (48, 24, 12)[L], blue)
    for x in (x0 + 7.0, x1 - 7.0):
        for z in (cz - 5.0, cz + 5.0):
            ml.annulus(m, PAINT, x, z, 2.9, 2.98, y + 0.005, (48, 24, 12)[L], red)
            ml.annulus(m, PAINT, x, z, 0.0, 0.3, y + 0.005, (16, 10, 6)[L], red)
    colours = [lin(c) for c in ('#d8392f', '#e8a02c', '#2f8a5a', '#24539a', '#7a3f8f')]
    for b in boards:                                                         # white boards with a yellow kick strip, glass on top
        long_x = b['w'] > b['d']
        n = max(b['w'], b['d'])
        m.push(b['x'], 0, b['z'], b['yaw'] if long_x else math.pi / 2)
        block3(m, PAINT, -n / 2, n / 2, 0, 0.78, -0.08, 0.08, WHITE * 1.05, bevel=0.012 if L == 0 else 0)
        block3(m, PAINT, -n / 2 - 0.004, n / 2 + 0.004, 0.02, 0.16, -0.085, 0.085, lin('#e0b02c'))
        block3(m, PAINT, -n / 2, n / 2, 0.78, 0.83, -0.10, 0.10, lin('#24539a'), bevel=0.01 if L == 0 else 0)
        ml.quad(m, GLASS, -n / 2, n / 2, 0.83, 1.7, 0, (0.8, 0.92, 0.95))
        if L < 2:
            k = max(1, round(n / 1.8))
            for q in range(k + 1):
                u = -n / 2 + n * q / k
                block3(m, METAL, u - 0.02, u + 0.02, 0.83, 1.72, -0.03, 0.03, STEEL * 1.3)
            for q in range(k):                                               # coloured stripes, the mall's own pattern
                for s in range(5):
                    u = -n / 2 + n * (q + 0.5) / k - 0.35 + s * 0.14
                    for f in (0, 1):
                        m.push(0, 0, 0, f * math.pi)
                        ml.quad(m, PAINT, u - 0.05, u + 0.05, 0.24, 0.24 + 0.2 + 0.28 * rnd(q, s), 0.0815, colours[s])
                        m.pop()
        m.pop()
    return {id(q) for q in (*ice, *boards)}


PROPS = {
    'kiosk': ('solid', mp.kiosk(PAINT, (0.8, 0.79, 0.76), '#24539a', (0.85, 0.85, 0.83), 'PHONE CASES AND CHARMS')),
    'marble_bench': ('solid', lambda m: mp.bench(m, PAINT, (0.72, 0.71, 0.69), mp.WOOD, mp.OAK, back=False)),
    'planter_box': ('solid', mp.planter_box(PAINT, (0.78, 0.775, 0.76), STEEL * 1.2)),
    'sale_bin': ('solid', mp.p_sale_bin),
    'mannequin_group': ('breaks', mp.p_mannequin_group), 'perfume_case': ('breaks', mp.p_perfume_case), 'arcade_cabinet': ('breaks', mp.arcade()), 'popcorn_cart': ('breaks', mp.p_popcorn_cart),
    'sale_banner': ('hangs', mp.p_sale_banner), 'hanging_sign': ('hangs', mp.p_hanging_sign),
    'display_car': ('explodes', mp.car('#8f1512')), 'food_cart': ('explodes', mp.food_cart()),
}
EYES = dict(landmark=[((-15, 7.0, -9.5), (6, 0.5, 2), 20), ((9, 6.3, 9.6), (-6, 1, -4), 20)])
SHEET = dict(title='MEGAMALL', under='Two times of day: a busy open day, and closing time.', times=dict(open_day='Daylight through the glass roof', closing_time='Half the lamps out, shops shutting'),
             layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32)], views=dict(wide=((-46, -54, 34), (0, 6, 4), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), hall=((-14, -2, 1.8), (6, 1, 4.0), 22)), gain=dict(open_day=-0.35), close_time='open_day', close=[
                 ('The rink and its rail', (-14, -6, 1.7), (4, 2, 1.0), 28), ('Shop fronts', (-15.5, 21, 1.7), (-24, 30, 2.6), 26), ('Column panels', (-14, 36, 1.7), (-8, 20, 3.0), 30)])
ml.setup(globals(), 'megamall')
block, lights, stopper, prop, horizon = (globals()[k] for k in ('block', 'lights', 'stopper', 'prop', 'horizon'))

if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'megamall')
