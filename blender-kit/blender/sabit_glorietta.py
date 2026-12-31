"""SABIT: Glorietta. Cream stone, timber slats, green walls, a round court with a stage under a glass dome.

    python sabit_glorietta.py --props all DIR
    python sabit_glorietta.py --block NAME DIR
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

SMALL, LARGE = ('timber_slat', 'green_wall', 'ceiling_grid'), (ml.SHOPS,)
TILE = ml.tiles('marble_inlay', 'plaster_sand', 'timber_slat', 'green_wall', 'ceiling_grid', 'narra_wood', ml.LEAF)
BRONZE = np.array((0.30, 0.20, 0.12))
STYLE = dict(wall='mall_wall', storey=4.2, floors=3, roofed=True, lid=14.8, green=True, ground='marble_inlay', ground_tint=np.array((0.95, 0.95, 0.95)), side='plaster_sand', side_tint=(1.0, 1.0, 1.0), band='plaster_sand', band_tint=(1.05, 1.03, 1.0),
             pier='timber_slat', pier_tint=(1, 1, 1), skirt=PAINT, skirt_tint=(0.25, 0.18, 0.12), edge=np.array((0.76, 0.70, 0.60)), bar=BRONZE, wood='narra_wood', wood_tint=(1.9, 1.6, 1.3), sign_mat=METAL, sign_tint=np.array((0.10, 0.075, 0.05)),
             ceil='ceiling_grid', ceil_tint=(1.0, 0.95, 0.87), lamp=WARM, lamp_r=0.10, room=np.array((1.0, 0.92, 0.78)), rail='glass', sky_tint=(0.78, 0.88, 0.92), frame=np.array((0.70, 0.66, 0.58)), light=(1.0, 0.9, 0.74), top=PAINT, top_tint=(0.4, 0.38, 0.35))


def glorietta_material(name):
    return ml.material(name, 'glorietta')


class GloriettaModel(sd.DivisoriaModel):
    @staticmethod
    def material(name):
        return glorietta_material(name)                     # looked up each time: the kit builder puts bare materials here


MODEL = 'GloriettaModel'


def dome(m, cx, cz, r, y, h):
    """Glass on curved ribs, with a lantern of lamps hung in the middle."""
    L = coarse(m)
    n, k = (32, 16, 12)[L], (7, 5, 3)[L]
    T = np.linspace(0, math.pi / 2, k + 1)
    P = [(math.cos(t) * r, y + math.sin(t) * h) for t in T]
    v = [(cx + math.sin(q) * a, b, cz + math.cos(q) * a) for a, b in P for q in np.linspace(0, 2 * math.pi, n + 1)]
    f = [(j * (n + 1) + i + 1, j * (n + 1) + i, (j + 1) * (n + 1) + i, (j + 1) * (n + 1) + i + 1) for j in range(k) for i in range(n)]
    m.add(GLASS, v, f, tint=STYLE['sky_tint'], smooth=True)
    for q in range(16 if L == 0 else 8):
        a = q * 2 * math.pi / (16 if L == 0 else 8)
        m.tube(PAINT, [(cx + math.sin(a) * p, b - 0.04, cz + math.cos(a) * p) for p, b in P], 0.07, (6, 4, 3)[L], STYLE['frame'])
    for p, b in P[1:-1]:
        ml.pipe_ring(m, PAINT, cx, cz, p, b - 0.04, 0.04, n, STYLE['frame'])
    ml.pipe_ring(m, PAINT, cx, cz, r, y, 0.16, n, STYLE['edge'], 8)
    top = y + h
    ml.rod(m, (cx, top, cz), (cx, y - 1.6, cz), 0.03, BRONZE)
    for q, (s, b) in enumerate(((2.2, 1.6), (1.5, 2.2), (0.8, 2.8))):        # three rings of lamps
        ml.pipe_ring(m, METAL, cx, cz, s, y - b, 0.045, (40, 20, 12)[L], BRONZE)
        ml.pipe_ring(m, GLOW, cx, cz, s, y - b - 0.05, 0.03, (40, 20, 12)[L], WARM * 0.9)
        for a in range(4):
            a = a * math.pi / 2 + q * 0.5
            ml.rod(m, (cx, y - b + 1.1, cz), (cx + math.sin(a) * s, y - b, cz + math.cos(a) * s), 0.008, BRONZE, 4)


def own(m, data, items, plan):
    stage = [i for i in items if i['material'] == 'stage']
    if not stage:
        return set()
    L, S = coarse(m), STYLE
    cx, cz = stage[0]['x'], stage[0]['z']
    round_ = [i for i in items if abs(i['yaw']) > 0.01 and i['material'] in ('gallery', 'rail_glass')]
    for y in sorted({round(i['y'] + i['h'] / 2, 2) for i in round_ if i['material'] == 'gallery'}):
        ml.ring_gallery(m, cx, cz, 7.42, 9.42, y, S)
    r, h, n = stage[0]['w'], stage[0]['h'], (48, 24, 14)[L]                    # the stage: timber round, a lit step
    ml.annulus(m, 'narra_wood', cx, cz, 0.0, r, h, n, (1.6, 1.35, 1.1))
    ml.hoop(m, 'timber_slat', cx, cz, r - 0.04, 0, h - 0.06, n, (1, 1, 1))
    ml.hoop(m, METAL, cx, cz, r, h - 0.08, h, n, BRONZE)
    ml.annulus(m, METAL, cx, cz, r - 0.05, r, h - 0.08, n, BRONZE, up=False)
    ml.hoop(m, GLOW, cx, cz, r - 0.03, h - 0.12, h - 0.085, n, WARM * 0.8)
    if L < 2:
        for q in range(8):                                                   # floor lamps along its edge
            a = (q + 0.5) * math.pi / 4
            m.box(PAINT, 0.22, 0.12, 0.16, (cx + math.sin(a) * (r - 0.3), h + 0.06, cz + math.cos(a) * (r - 0.3)), ml.turn(a), BLACK * 2, bevel=0.02)
            ml.annulus(m, METAL, cx, cz, r + 0.8, r + 0.86, 0.006, n, BRONZE * 1.4) if q == 0 else None
    done = {id(i) for i in (*stage, *round_)}
    for i in items:
        if i['material'] == 'dome':
            dome(m, i['x'], i['z'], i['w'], i['y'] - 0.1, i['h'])
            done.add(id(i))
    return done


PROPS = {
    'kiosk': ('solid', mp.kiosk('narra_wood', (1.7, 1.45, 1.15), '#5a3a24', (0.72, 0.66, 0.55), 'TEA   HONEY   SOAP')),
    'wood_bench_planter': ('solid', lambda m: mp.bench(m, 'narra_wood', (1.3, 1.1, 0.9), 'narra_wood', (2.0, 1.7, 1.35))),
    'planter_box': ('solid', mp.planter_box('plaster_sand', (1, 1, 1), BRONZE * 1.3)),
    'stage_case': ('solid', mp.p_stage_case),
    'mannequin_group': ('breaks', mp.p_mannequin_group), 'cafe_set': ('breaks', mp.cafe_set('#2a2420')), 'book_table': ('breaks', mp.p_book_table), 'grocery_shelf': ('breaks', mp.p_grocery_shelf),
    'holiday_lights': ('hangs', mp.p_holiday_lights), 'hanging_plant': ('hangs', mp.p_hanging_plant),
    'display_car': ('explodes', mp.car('#c8c4ba')), 'food_cart': ('explodes', mp.food_cart('FRESH JUICE', '#3f7a4a', '#f0e8d4')),
}
EYES = dict(landmark=[((-13.5, 6.0, -9.3), (4, 5.0, 1.5), 18), ((9.5, 1.7, -9.7), (-1, 8, 2), 16)])
SHEET = dict(title='GLORIETTA', under='Two times of day: a bright noon, and a holiday night.', times=dict(bright_noon='Sun through the dome', holiday_night='Garlands lit, the shops still open'),
             layout=[('landmark', 0, 0), ('straight-a', -16, 32), ('crossing-a', -16, -32), ('dense-b', 16, 32), ('plaza', 16, -32)], views=dict(wide=((-46, -54, 34), (0, 6, 4), 28), street=((-17.5, -22, 1.8), (-7, 14, 4.0), 22), hall=((-14, -2, 1.8), (6, 1, 4.0), 22)), gain=dict(), close_time='bright_noon', close=[
                 ('The middle of the hall', (-14, -6, 1.7), (4, 2, 2.0), 26), ('Shop fronts', (-12, 24, 1.7), (-24, 30, 2.4), 28), ('Inlaid marble', (-14, 36, 1.7), (-8, 20, 0.6), 30)])
ml.setup(globals(), 'glorietta')
block, lights, stopper, prop, horizon = (globals()[k] for k in ('block', 'lights', 'stopper', 'prop', 'horizon'))

if __name__ == '__main__':
    import sabit_wild_views
    sabit_wild_views.main(sys.modules[__name__], 'glorietta')
