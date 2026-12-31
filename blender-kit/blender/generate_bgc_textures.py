"""Texture sets for the Bonifacio Global City stage: granite paving, tower glass, a painted wall, the promenade lawn.

    python blender/generate_bgc_textures.py textures [set ...]        # needs numpy, scipy, pillow

All of them tile both ways. The mural is an own drawing: waves, leaves and birds.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from generate_textures import F, N, blur, hexc, mix, ramp, save, smooth, spectral, warp, xx, yy  # noqa: E402
from generate_wild_textures import ZERO, cells, per, tile  # noqa: E402


def granite_paver(out):
    """Flamed granite in two greys, laid in courses 30 cm deep with slabs of three lengths."""
    tile(3.0)
    rows = 10
    j = (yy * rows).astype(int) % rows
    r = np.random.default_rng(1101)
    U, I = np.zeros((N, N), F), np.zeros((N, N), int)
    dist = np.zeros((N, N), F)
    n = 0
    for q in range(rows):
        cuts = [0.0]
        while cuts[-1] < 0.82:
            cuts.append(cuts[-1] + r.choice([0.2, 0.2, 0.3, 0.15]))
        cuts[-1] = 1.0
        off = r.random()
        u = (xx + off) % 1
        k = np.clip(np.searchsorted(cuts, u, 'right') - 1, 0, len(cuts) - 2)
        a, b = np.array(cuts)[k], np.array(cuts)[k + 1]
        on = j == q
        dist[on] = np.minimum(u - a, b - u)[on] * 3.0
        I[on] = (n + k)[on]
        n += len(cuts)
    v = (yy * rows) % 1
    e = np.minimum(dist, np.minimum(v, 1 - v) / rows * 3.0)                    # metres to the nearest joint
    joint = smooth(0.0042, 0.0024, e)
    slab = r.random((n, 4)).astype(F)[I]
    crystal, i2 = cells(1102, 52000, 1.0)
    p = per(i2, 1103, 52000)
    dark = (slab[..., 0] < 0.30).astype(F)
    base = mix(np.ones((N, N, 3), F) * hexc('#aaa79f'), np.ones((N, N, 3), F) * hexc('#807e78'), dark)
    c = base * (0.93 + 0.12 * slab[..., 1:2])
    c = c * (0.80 + 0.36 * p[..., :1]) * (1 - 0.40 * smooth(0.86, 0.93, p[..., 1])[..., None])
    c = mix(c, np.ones((N, N, 3), F) * hexc('#e4e1d8'), 0.30 * smooth(0.84, 0.95, p[..., 2]))
    dirt = spectral(1104, 2.2, 1, 40)
    c = c * (1 - 0.17 * smooth(0.45, 0.8, dirt)[..., None]) * (1 - 0.10 * smooth(0.03, 0.0, e)[..., None])
    c = mix(c, np.ones((N, N, 3), F) * hexc('#4a473e') * (0.8 + 0.4 * spectral(1105, 1.5, 20, 500)[..., None]), joint)
    moss = joint * smooth(0.55, 0.75, spectral(1106, 2.0, 2, 20))
    c = mix(c, np.ones((N, N, 3), F) * hexc('#5d6640'), 0.55 * moss)
    h = 0.006 * (1 - joint) + 0.0009 * p[..., 3] + 0.0008 * slab[..., 2] - 0.0006 * dirt
    save(out, 'granite_paver', h - h.min(), c, np.clip(0.80 - 0.10 * (1 - joint) * slab[..., 3] + 0.08 * joint, 0, 1), ZERO, 'Flamed granite slabs in two greys, courses 30 cm deep, tight joints with a little moss.')


def curtain_glass(out):
    """Four bays of 1.5 m, two storeys of 3.5 m squeezed into a 6 x 6 m square would lie: so the storey here is 3 m, and the wall repeats every two."""
    tile(6.0)
    u, v = (xx * 4) % 1, (yy * 2) % 1
    I, J = (xx * 4).astype(int) % 4, (yy * 2).astype(int) % 2
    r = np.random.default_rng(1111).random((2, 4, 6)).astype(F)[J, I]
    m = np.minimum(u, 1 - u) * 1.5                                             # metres to a mullion
    top = v * 3.0                                                              # metres down from the storey's head (y runs down in the picture)
    mull = smooth(0.036, 0.028, m)
    span = smooth(0.86, 0.84, top)                                             # the pane in front of the floor slab
    trans = np.maximum(smooth(0.030, 0.022, np.abs(top - 0.85)), smooth(0.034, 0.026, np.minimum(top, 3.0 - top)))
    frame = np.maximum(mull, trans)
    wave = spectral(1112, 2.6, 1, 6)
    sky = np.clip(0.52 + 0.55 * (wave - 0.5) + 0.16 * (r[..., 0] - 0.5) + 0.10 * (0.5 - v), 0, 1)
    glass = ramp(sky, (0.0, '#1d3540'), (0.45, '#38606f'), (0.75, '#6d97a4'), (1.0, '#a9c4ca'))
    blind = ((r[..., 1] > 0.55) * smooth(0.02, 0.0, top - 0.85 - 1.9 * r[..., 2])).astype(F) * (1 - span)
    slat = 0.88 + 0.12 * np.sin(yy * N / 3.2)
    glass = mix(glass, np.ones((N, N, 3), F) * hexc('#a7aca6') * slat[..., None], 0.42 * blind)
    room = ((r[..., 3] > 0.66).astype(F) * (1 - span) * (1 - blind) * smooth(0.0, 0.5, top - 0.85))
    glass = mix(glass, np.ones((N, N, 3), F) * hexc('#26313a') * (0.8 + 0.5 * spectral(1113, 1.6, 6, 120, (1, 3))[..., None]), 0.45 * room)
    glass = mix(glass, glass * 0.55 + hexc('#3f5a62') * 0.30, 0.75 * span)
    dirt = smooth(0.35, 0.0, 3.0 - top) * spectral(1114, 1.8, 6, 300, (6, 1))
    glass = glass * (1 - 0.16 * dirt[..., None])
    bar = np.ones((N, N, 3), F) * hexc('#9ea5a8') * (0.88 + 0.16 * spectral(1115, 1.6, 10, 400, (1, 8))[..., None])
    c = mix(glass, bar, frame)
    edge = np.clip(smooth(0.05, 0.036, m) - mull, 0, 1)
    c = c * (1 - 0.45 * edge[..., None])
    h = 0.05 * mull + 0.03 * trans * (1 - mull) + 0.0006 * wave
    rough = 0.07 + 0.30 * frame + 0.10 * dirt + 0.12 * blind
    save(out, 'curtain_glass', h - h.min(), c, rough, 0.35 * frame, 'Office glass in panes 1.5 m wide, storeys 3 m high, aluminium bars, some blinds down.')


def _shape(draw, pts, fill):
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            draw.polygon([((x + dx) * N, (y + dy) * N) for x, y in pts], fill=fill)


def mural_paint(out):
    """Eight metres of painted wall: rolling waves below, big leaves out of them, birds above."""
    from PIL import Image, ImageDraw
    tile(8.0)
    g = np.random.default_rng(1121)
    im = Image.new('RGB', (N, N), '#e8dcc0')
    d = ImageDraw.Draw(im)
    X = np.linspace(-0.02, 1.02, 260)
    wavy = lambda y, a, k, p, b=0.0: [(x, y + a * np.sin(2 * np.pi * k * x + p) + b * np.sin(2 * np.pi * 3 * k * x + p * 2)) for x in X]
    for y, c in ((0.16, '#f2c86a'), (0.27, '#ef9f55'), (0.38, '#e07a4a')):      # a sky in bands, closed at the top edge by the sea
        d.polygon([(a * N, b * N) for a, b in wavy(y - 0.10, 0.012, 1, y * 9)] + [(1.02 * N, 0.5 * N), (-0.02 * N, 0.5 * N)], fill=c)
    d.ellipse([0.58 * N, 0.20 * N, 0.80 * N, 0.42 * N], fill='#f7e3a8')
    d.ellipse([0.61 * N, 0.23 * N, 0.77 * N, 0.39 * N], fill='#fbf0cc')
    for y, a, k, p, c in ((0.46, 0.022, 2, 0.4, '#2f7f86'), (0.54, 0.026, 2, 2.2, '#236672'), (0.62, 0.024, 3, 1.1, '#3f9a96'), (0.71, 0.026, 2, 3.6, '#1f5663'), (0.80, 0.022, 3, 0.2, '#2f7f86'), (0.89, 0.018, 2, 5.0, '#173f4c')):
        t = wavy(y, a, k, p, 0.004)
        d.polygon([(q * N, w * N) for q, w in t] + [(1.02 * N, 1.02 * N), (-0.02 * N, 1.02 * N)], fill=c)
        for s in (0.014, 0.024):                                               # crests in lines
            d.line([(q * N, (w + s) * N) for q, w in t], fill='#e8dcc0' if s < 0.02 else '#8fc4bd', width=max(2, int(N * (0.0045 if s < 0.02 else 0.0022))))
    d.polygon([(-9, 0.985 * N), (N + 9, 0.985 * N), (N + 9, N + 9), (-9, N + 9)], fill='#e8dcc0')

    def leaf(x, y, a, L, w, c, vein):
        t = np.linspace(0, 1, 26)
        half = w * np.sin(np.pi * t ** 0.8) * (1 - 0.12 * np.cos(t * 26))
        bend = 0.22 * L * t ** 2
        P = lambda s, o: (x + np.sin(a) * L * s + np.cos(a) * (o + bend[int(s * 25)]), y - np.cos(a) * L * s + np.sin(a) * (o + bend[int(s * 25)]))
        _shape(d, [P(s, q) for s, q in zip(t, half)] + [P(s, -q) for s, q in zip(t[::-1], half[::-1])], c)
        for dx in (-1, 0, 1):
            d.line([((P(s, 0)[0] + dx) * N, P(s, 0)[1] * N) for s in t], fill=vein, width=int(N * 0.004))
            for s in np.linspace(0.12, 0.86, 8):
                for sg in (-1, 1):
                    h = half[int(s * 25)] * 0.8 * sg
                    e = min(1, s + 0.11)
                    d.line([((P(s, 0)[0] + dx) * N, P(s, 0)[1] * N), ((P(e, h)[0] + dx) * N, P(e, h)[1] * N)], fill=vein, width=int(N * 0.002))
    for x, y, a, L, w, c, v in ((0.10, 0.74, -0.35, 0.44, 0.060, '#3f7f4c', '#a9c86a'), (0.17, 0.78, 0.30, 0.50, 0.066, '#2c6442', '#8fb85a'), (0.06, 0.82, -0.95, 0.32, 0.050, '#5c9a4e', '#cfe08a'), (0.24, 0.84, 0.85, 0.34, 0.052, '#4c8a52', '#b8d47a'),
                                (0.90, 0.80, -0.55, 0.38, 0.054, '#2c6442', '#8fb85a'), (0.52, 0.86, -0.25, 0.30, 0.044, '#5c9a4e', '#cfe08a'), (0.58, 0.88, 0.45, 0.33, 0.046, '#3f7f4c', '#a9c86a')):
        leaf(x, y, a, L, w, c, v)
    for x, y, s in ((0.40, 0.13, 0.055), (0.50, 0.19, 0.038), (0.33, 0.21, 0.032), (0.88, 0.12, 0.05), (0.95, 0.19, 0.03)):
        for sg in (-1, 1):                                                     # two wings and a body
            _shape(d, [(x, y), (x + sg * s * 0.55, y - s * 0.72), (x + sg * s * 1.5, y - s * 0.5), (x + sg * s * 0.8, y - s * 0.28), (x + sg * s * 0.2, y + s * 0.18)], '#f6f1e2')
        _shape(d, [(x - s * 0.13, y - s * 0.3), (x + s * 0.13, y - s * 0.3), (x + s * 0.16, y + s * 0.3), (x, y + s * 0.75), (x - s * 0.16, y + s * 0.3)], '#173f4c')
    for q in range(46):                                                        # spray dots
        x, y, s = g.random(), g.uniform(0.05, 0.95), g.uniform(0.002, 0.006)
        d.ellipse([(x - s) * N, (y - s) * N, (x + s) * N, (y + s) * N], fill=str(g.choice(['#f7e3a8', '#e07a4a', '#8fc4bd'])))
    c = (np.asarray(im, F) / 255) ** 2.2
    grain = spectral(1122, 1.3, 40, 1000)
    roll = spectral(1123, 1.7, 10, 300, (1, 5))
    c = c * (0.90 + 0.10 * grain[..., None] + 0.08 * roll[..., None])
    worn = smooth(0.70, 0.86, spectral(1124, 2.0, 3, 300)) * smooth(0.35, 0.7, grain)
    c = mix(c, np.ones((N, N, 3), F) * hexc('#b5ada0'), 0.55 * worn)
    run = smooth(0.62, 0.85, spectral(1125, 1.9, 6, 160, (1, 12)))
    c = c * (1 - 0.13 * run[..., None])
    save(out, 'mural_paint', 0.0012 * grain + 0.0007 * (1 - worn), c, 0.70 + 0.12 * grain, ZERO, 'A painted wall: waves, leaves and birds in flat colours, roller marks, a little worn. Own drawing.')


def promenade_lawn(out):
    """Short tropical turf: clumps of broad blades, thin spots, a few dry ones."""
    tile(2.0)
    d1, i1 = cells(1131, 9000, 2.4, wobble=0.02)
    d2, i2 = cells(1132, 16000, 0.42, wobble=0.02)
    a, b = per(i1, 1133, 9000), per(i2, 1134, 16000)
    e1, e2 = d1[..., 1] - d1[..., 0], d2[..., 1] - d2[..., 0]
    on = (a[..., 0] > b[..., 0]).astype(F)
    h = on * (0.4 + 0.6 * a[..., 1]) * smooth(0, 0.5, e1) + (1 - on) * (0.3 + 0.6 * b[..., 1]) * smooth(0, 0.5, e2)
    tone = on * a[..., 2] + (1 - on) * b[..., 2]
    clump, dry, thin = spectral(1135, 2.0, 3, 40), spectral(1136, 2.2, 2, 30), spectral(1137, 2.0, 2, 60)
    c = ramp(np.clip(0.25 + 0.45 * h + 0.35 * (tone - 0.5), 0, 1), (0.0, '#1f2f14'), (0.4, '#46682c'), (0.75, '#6a8f42'), (1.0, '#93ab5c'))
    c = c * (0.84 + 0.3 * clump[..., None])
    c = mix(c, np.ones((N, N, 3), F) * hexc('#a59a5a') * (0.7 + 0.5 * h[..., None]), 0.16 * smooth(0.6, 0.85, dry))
    c = mix(c, np.ones((N, N, 3), F) * hexc('#5a4a34') * (0.8 + 0.4 * tone[..., None]), 0.30 * smooth(0.72, 0.88, thin) * smooth(0.6, 0.2, h))
    save(out, 'promenade_lawn', 0.022 * h + 0.008 * clump, c, 0.86 - 0.06 * h, ZERO, 'Short tropical lawn in clumps, a few dry and thin spots.')


def city_asphalt(out):
    """Dense dry asphalt on a road that is looked after: small stones in dark binder, a polished shine where wheels run, two sealed cracks."""
    tile(4.0)
    d, i = cells(1141, 90000, 1.0)
    p = per(i, 1142, 90000)
    e = d[..., 1] - d[..., 0]
    stone = smooth(0.05, 0.35, e) * (p[..., 1] > 0.35)
    c = np.ones((N, N, 3), F) * hexc('#3d3d3d') * (0.72 + 0.42 * p[..., :1])
    c = mix(c, np.ones((N, N, 3), F) * hexc('#7b7873') * (0.7 + 0.5 * p[..., 2:3]), 0.42 * stone * (p[..., 3] > 0.62))
    old, fine = spectral(1143, 2.4, 1, 24), spectral(1144, 1.6, 20, 300)
    c = c * (0.88 + 0.22 * old[..., None]) * (0.95 + 0.1 * fine[..., None])
    way = xx + 0.035 * (spectral(1145, 2.6, 1, 8) - 0.5) - 0.37
    line = smooth(0.0045, 0.0022, np.abs(way)) * smooth(0.35, 0.5, spectral(1146, 2.2, 1, 6))
    c = mix(c, np.ones((N, N, 3), F) * hexc('#1b1b1c'), 0.75 * line)
    save(out, 'city_asphalt', 0.0028 * stone + 0.0008 * fine - 0.0008 * line + 0.001, c, np.clip(0.90 - 0.10 * old - 0.25 * line, 0, 1), ZERO, 'Dry dense asphalt, small stones, soft wear, a sealed crack.')


SETS = dict(city_asphalt=city_asphalt, granite_paver=granite_paver, curtain_glass=curtain_glass, mural_paint=mural_paint, promenade_lawn=promenade_lawn)

if __name__ == '__main__':
    for name in sys.argv[2:] or SETS:
        SETS[name](sys.argv[1])
        print(name, flush=True)
