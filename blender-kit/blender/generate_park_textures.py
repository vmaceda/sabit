"""Texture sets for the ocean park and the zoo: wave panels and a dark polished floor; cast rockwork, a path of washed pebbles, the ground under trees.

    python blender/generate_park_textures.py textures [set ...]        # needs numpy, scipy, pillow

All of them tile both ways.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from generate_textures import F, N, blur, hexc, mix, ramp, save, smooth, spectral, warp, worley, xx, yy  # noqa: E402
from generate_wild_textures import ZERO, cells, per, tile  # noqa: E402

ONE = np.ones((N, N, 3), F)
TAU = 2 * np.pi


def aquarium_wall(out):
    """Moulded panels of 1.5 x 3 m, ribbed like sand under shallow water, painted a deep blue."""
    tile(3.0)
    way = 0.045 * np.sin(TAU * (xx * 2 + 0.35 * np.sin(TAU * yy))) + 0.022 * np.sin(TAU * (xx * 5 + 0.3 * np.sin(TAU * 2 * yy) + 0.2)) + 0.018 * (spectral(1301, 2.4, 1, 6) - 0.5)
    t = (yy + way) * 22
    s = t % 1
    s = np.clip(s, 0, 1)
    rib = np.where(s < 0.68, np.sin(np.clip(s / 0.68, 0, 1) * np.pi / 2) ** 1.3, np.clip(np.cos(np.clip((s - 0.68) / 0.32, 0, 1) * np.pi / 2), 0, 1) ** 1.1).astype(F)      # one side steep, as the current leaves them
    rib = blur(rib, 2.0)
    u = np.minimum((xx * 2) % 1, 1 - (xx * 2) % 1) * 1.5
    joint = smooth(0.007, 0.004, np.minimum(u, np.minimum(yy, 1 - yy) * 3.0))
    pan = np.random.default_rng(1302).random((2, 3)).astype(F)[(xx * 2).astype(int) % 2]
    fine, dust = spectral(1303, 0.9, 200, 1000), spectral(1304, 2.0, 2, 40)
    c = ramp(np.clip(0.12 + 0.72 * rib + 0.10 * (fine - 0.5), 0, 1), (0, '#101d28'), (0.5, '#22394a'), (1, '#3b596b'))
    c = c * (0.94 + 0.10 * pan[..., :1])
    c = mix(c, ONE * hexc('#6f8088'), 0.12 * smooth(0.5, 0.85, dust) * rib)
    wear = smooth(0.80, 0.95, rib) * smooth(0.62, 0.72, spectral(1305, 1.4, 12, 260))
    c = mix(c, ONE * hexc('#8aa0aa'), 0.35 * wear)
    c = mix(c, ONE * hexc('#070c11'), joint)
    save(out, 'aquarium_wall', 0.022 * rib * (1 - joint) + 0.0006 * fine + 0.004 * (1 - joint), c, np.clip(0.60 - 0.10 * rib + 0.12 * fine + 0.2 * joint, 0, 1), ZERO, 'Moulded wall panels ribbed like sand under water, deep blue paint, joints every 1.5 m.')


def aquarium_floor(out):
    """Dark ground concrete, polished: small pale and blue stones, bits of glass, joints every 2 m."""
    tile(4.0)
    big = spectral(1311, 2.6, 1, 9)
    fine = spectral(1312, 0.8, 200, 1000)
    d, ids = cells(1313, 90000, 1.0)
    q = per(ids, 1314, 90000)
    chip = smooth(0.42, 0.30, d[..., 0] / (0.45 + 0.75 * q[..., 0])) * (q[..., 1] > 0.42)
    c = ramp(np.clip(0.35 + 0.12 * (big - 0.5) + 0.25 * (fine - 0.5), 0, 1), (0, '#1c242b'), (0.5, '#2b353d'), (1, '#3c4850'))
    stone = ramp(q[..., 2], (0, '#4a5862'), (0.45, '#7f8c92'), (0.75, '#aeb4b0'), (0.86, '#3f7f9a'), (1, '#5fb0c4'))
    c = mix(c, stone * (0.75 + 0.25 * fine[..., None]), 0.78 * chip)
    e = np.minimum(np.minimum((xx * 2) % 1, 1 - (xx * 2) % 1), np.minimum((yy * 2) % 1, 1 - (yy * 2) % 1)) * 2.0
    joint = smooth(0.0075, 0.0055, e)
    c = mix(c, ONE * hexc('#5d6a70'), joint)
    scuff = smooth(0.66, 0.86, spectral(1315, 1.7, 6, 300, (1, 3)))
    c = c * (1 - 0.10 * scuff[..., None])
    save(out, 'aquarium_floor', 0.0012 * (1 - joint) + 0.0002 * fine, c, np.clip(0.20 + 0.16 * scuff + 0.03 * big - 0.05 * chip + 0.08 * joint, 0.05, 1), np.clip(0.75 * joint, 0, 1), 'Dark polished concrete with pale and blue chips, thin metal joints every 2 m.')


def rockwork(out):
    """Rock made by hand out of sprayed concrete: ledges, cracks, coats of thin paint, runs of lime and algae."""
    tile(4.0)
    w1, w2 = spectral(1321, 2.6, 1, 9), spectral(1322, 2.6, 1, 9)
    ridge = lambda a: 1 - np.abs(a * 2 - 1)
    bed = ridge(warp(spectral(1323, 1.9, 2, 16, (4, 1)), w1, w2, 0.08))
    d, ids = worley(1324, 60, 0.05)
    q = per(ids, 1325, 60)
    edge = smooth(0.0, 0.10, d[..., 1] - d[..., 0])
    facet = q[..., 0] * edge
    d2, i2 = worley(1326, 700, 0.04)
    chip = smooth(0.0, 0.16, d2[..., 1] - d2[..., 0])
    mid, fine = spectral(1327, 1.6, 8, 120), spectral(1328, 0.9, 150, 1000)
    crack = smooth(0.022, 0.0, np.abs(warp(spectral(1329, 1.8, 4, 24), w2, w1, 0.06) - 0.5)) * smooth(0.4, 0.6, w1)
    h = 0.10 * bed + 0.07 * facet + 0.020 * chip * mid + 0.022 * mid + 0.004 * fine - 0.030 * crack
    rel = np.clip(0.5 + (h - blur(h, 24)) * 9, 0, 1)                           # hollows keep the dark coat
    c = ramp(np.clip(0.15 + 0.55 * rel + 0.24 * (mid - 0.3) + 0.12 * q[..., 1] * edge, 0, 1), (0, '#3a2f26'), (0.35, '#6b5744'), (0.65, '#94795b'), (1, '#bda684'))
    c = mix(c, ONE * hexc('#8a5a3c'), 0.35 * smooth(0.55, 0.8, spectral(1330, 2.2, 2, 20)))
    run = smooth(0.60, 0.85, warp(spectral(1331, 1.6, 6, 160, (1, 6)), w1, ZERO + 0.5, 0.03))
    c = mix(c, ONE * hexc('#c9c0ae'), 0.28 * run * smooth(0.5, 0.75, w2))
    c = mix(c, ONE * hexc('#4e5a34'), 0.55 * smooth(0.52, 0.76, spectral(1332, 2.0, 2, 30)) * smooth(0.62, 0.35, rel))
    c = c * (0.90 + 0.18 * fine[..., None]) * (1 - 0.55 * crack)[..., None]
    save(out, 'rockwork', h - h.min(), c, np.clip(0.86 - 0.12 * run + 0.08 * fine, 0, 1), ZERO, 'Hand-made rock of sprayed concrete: ledges, cracks, thin coats of paint, runs of lime and algae.')


def zoo_path(out):
    """A path of washed pebbles in cement, with bands of brick every 3 m."""
    tile(3.0)
    d, ids = cells(1341, 34000, 1.0, 0.05)
    q = per(ids, 1342, 34000)
    s = d[..., 0] / (0.42 + 0.30 * q[..., 0])
    dome = np.sqrt(np.clip(1 - s ** 2, 0, 1))
    seen = smooth(0.05, 0.35, dome)
    fine, big, dirt = spectral(1343, 0.9, 150, 1000), spectral(1344, 2.4, 1, 10), spectral(1345, 2.0, 2, 40)
    c = ONE * hexc('#80796c') * (0.78 + 0.34 * fine[..., None])
    stone = ramp(q[..., 1], (0, '#5a4f45'), (0.3, '#8c7a66'), (0.6, '#b09b80'), (0.85, '#c9bda6'), (1, '#7f6a5a'))
    c = mix(c, stone * (0.80 + 0.28 * dome[..., None]), seen)
    h = 0.0045 * dome + 0.0012 * fine
    band = (np.minimum(yy, 1 - yy) * 3.0 < 0.11).astype(F)                     # two courses of brick on edge
    bu = (xx * 27) % 1
    bi = (xx * 27).astype(int) % 27
    e = np.minimum(np.minimum(bu, 1 - bu) / 27 * 3.0, 0.11 - np.minimum(yy, 1 - yy) * 3.0)
    mort = smooth(0.0065, 0.0035, e)
    b = np.random.default_rng(1346).random((27, 2)).astype(F)[bi]
    brick = ramp(b[..., 0], (0, '#7c4632'), (0.5, '#95563c'), (1, '#a8694a')) * (0.80 + 0.30 * spectral(1347, 1.4, 30, 400)[..., None])
    brick = mix(brick, ONE * hexc('#8d8678'), mort)
    c = mix(c, brick, band)
    h = np.where(band > 0.5, 0.004 * (1 - mort) + 0.001 * fine, h)
    c = c * (1 - 0.24 * smooth(0.45, 0.8, dirt)[..., None]) * (0.95 + 0.10 * big[..., None])
    moss = smooth(0.60, 0.78, spectral(1348, 2.0, 3, 40)) * (1 - seen * 0.6)
    c = mix(c, ONE * hexc('#5c6638'), 0.40 * moss)
    save(out, 'zoo_path', h, c, np.clip(0.82 - 0.22 * seen * (1 - band) + 0.1 * dirt, 0, 1), ZERO, 'Washed pebbles in cement with bands of brick, a little moss.')


def jungle_litter(out):
    """What lies under tall trees: dark soil, dry leaves of three kinds, twigs, small green shoots."""
    from PIL import Image, ImageDraw
    tile(3.0)
    r = np.random.default_rng(1351)
    n = N // 2
    ink = [Image.new('RGB', (n, n)), Image.new('L', (n, n), 0)]
    hues = ['#6b4a2c', '#8a6238', '#a5793f', '#573a24', '#7d5a3a', '#9a8a58', '#5a4a30', '#4c5a2c', '#657a34']
    soil, fine, big = spectral(1352, 1.5, 6, 300), spectral(1353, 0.9, 200, 1000), spectral(1354, 2.2, 1, 12)
    depth = np.zeros((n, n), F)
    col = np.zeros((n, n, 3), F)
    yv, xv = np.mgrid[0:n, 0:n]
    for k in range(1500):
        L, a, bend = r.uniform(0.05, 0.13) / 3 * n, r.random() * TAU, r.uniform(-0.6, 0.6)
        w = L * r.choice([0.22, 0.34, 0.46])
        x, y, m = r.random() * n, r.random() * n, int(L * 1.1) + 2
        X, Y = np.meshgrid(np.arange(-m, m + 1), np.arange(-m, m + 1))
        u, v = (X * np.cos(a) + Y * np.sin(a)) / L, (-X * np.sin(a) + Y * np.cos(a)) / w
        v = v - bend * u * u
        half = np.clip(1 - np.abs(u) ** 1.8, 0, 1) * (1 - 0.25 * u)
        on = np.abs(v) < half
        if not on.any():
            continue
        curl = r.uniform(-0.6, 0.9)
        z = k / 1500 * 0.7 + 0.22 + curl * 0.2 * (v ** 2) + 0.06 * u
        rib = np.exp(-(v * w / 1.3) ** 2) + 0.45 * np.exp(-(((np.abs(v) * 1.6 - u * 4.5) % 0.5 - 0.25) / 0.05) ** 2) * (np.abs(v) > 0.06)
        base = hexc(hues[r.integers(len(hues))] if r.random() < 0.95 else '#6f8a3a') * r.uniform(0.6, 1.12)
        shade = (0.82 + 0.25 * v * np.sign(curl) + 0.10 * r.random()) * (1 + 0.22 * rib)
        iy, ix = (Y + int(y)) % n, (X + int(x)) % n
        ok = on & (z > depth[iy, ix])
        depth[iy[ok], ix[ok]] = z[ok] + 0.03 * rib[ok]
        col[iy[ok], ix[ok]] = (base[None] * shade[ok][:, None])
    tw = Image.new('L', (n, n), 0)
    dr = ImageDraw.Draw(tw)
    for _ in range(170):
        x, y, a, l = r.random() * n, r.random() * n, r.random() * TAU, r.uniform(20, 90) * n / 1024
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                dr.line([(x + ox, y + oy), (x + ox + l * np.cos(a), y + oy + l * np.sin(a))], fill=int(r.uniform(120, 255)), width=int(r.integers(2, 5)))
    big_ = lambda a: np.asarray(Image.fromarray(a.astype(np.float32)).resize((N, N), Image.BICUBIC), F)
    D = big_(depth)
    C = np.stack([big_(col[..., i]) for i in range(3)], -1)
    T = np.asarray(tw.resize((N, N), Image.BICUBIC), F) / 255
    earth = ramp(np.clip(soil * 0.7 + fine * 0.3, 0, 1), (0, '#1e1610'), (0.5, '#3a2b1e'), (1, '#5a4631'))
    on = smooth(0.10, 0.20, D) * smooth(0.24, 0.40, D + 0.35 * big)
    c = mix(earth, C * (0.86 + 0.24 * fine[..., None]), on)
    c = mix(c, ONE * hexc('#6d5238') * (0.6 + 0.6 * T[..., None]), smooth(0.2, 0.5, T))
    h = 0.010 * soil + 0.022 * D * on + 0.008 * T + 0.002 * fine
    save(out, 'jungle_litter', h, np.clip(c, 0, 1), np.clip(0.92 - 0.14 * on + 0.05 * fine, 0, 1), ZERO, 'The ground under tall trees: dark soil, dry leaves, twigs, a few green ones.')


SETS = dict(aquarium_wall=aquarium_wall, aquarium_floor=aquarium_floor, rockwork=rockwork, zoo_path=zoo_path, jungle_litter=jungle_litter)

if __name__ == '__main__':
    for n in sys.argv[2:] or SETS:
        SETS[n](sys.argv[1])
        print(n, flush=True)
