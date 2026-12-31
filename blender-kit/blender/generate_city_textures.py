"""Texture sets for the walls, pavements and metalwork of Metro Manila.

    python blender/generate_city_textures.py textures [set ...]        # needs numpy, scipy, pillow
    python blender/generate_city_textures.py pack                      # src/assets/city/<name>_{base,normal,orm}.webp
    python blender/generate_city_textures.py walled                    # src/assets/stages/intramuros: stone, cobbles, tiles and turf

cast_concrete, city_paver, painted_steel, galvanized_steel, broken_concrete. The game tints them, so they are nearly free of colour.
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate_textures as t  # noqa: E402
from generate_textures import F, N, blur, hexc, mix, ramp, save, smooth, spectral, warp, worley, xx, yy  # noqa: E402

ZERO = np.zeros((N, N), F)


def tile(m):
    t.TILE = float(m)
    t.PX = t.TILE / N


def round_spots(seed, count, lo, hi, power=3.0):
    """Discs of many sizes, most of them small. Returns 1 in the middle, 0 at the rim, and an id. Radii in metres."""
    d, i = worley(seed, count)
    r = np.random.default_rng(seed + 5).random(count).astype(F)
    rad = (lo + (hi - lo) * r ** power)[i]
    metres = d[..., 0] / np.sqrt(count) * t.TILE
    return np.clip(1 - metres / rad, 0, 1), i


def run_down(mask, metres, seed):
    """What the rain washes down from a mask, in ragged trails."""
    n = int(metres / t.PX)
    k = np.exp(-np.arange(n) / (n / 3.2)).astype(F)
    spec = np.fft.rfft(mask, axis=0) * np.fft.rfft(np.pad(k / k.sum(), (0, N - n)))[:, None]
    down = np.fft.irfft(spec, n=N, axis=0).astype(F)
    down = warp(down, spectral(seed, 2.4, 2, 40), ZERO + 0.5, 0.012)
    return down * (0.45 + 0.9 * spectral(seed + 1, 1.4, 20, 700, (1, 24)))


def cast_concrete(out):
    """Concrete cast in ply panels of 2 x 1 m: seams, tie holes, air bubbles, honeycombing, hairline cracks and years of rain."""
    tile(4.0)
    broad = spectral(901, 2.6, 1, 14)
    cloud = spectral(902, 2.0, 3, 120)
    sand = spectral(903, 0.6, 250, 1024)
    fine = spectral(904, 1.2, 60, 900)
    px, py = xx * 2, yy * 4
    ix, iy = px.astype(int) % 2, py.astype(int) % 4
    r = np.random.default_rng(905).random((4, 2, 4)).astype(F)[iy, ix]
    wob = (spectral(906, 2, 2, 80) - 0.5) * 0.004
    ex = (np.minimum(px % 1, 1 - px % 1) / 2 + wob) * t.TILE
    ey = (np.minimum(py % 1, 1 - py % 1) / 4 + wob) * t.TILE
    seam = np.maximum(np.exp(-(ex / 0.0028) ** 2), np.exp(-(ey / 0.0028) ** 2))
    fin = np.maximum(np.exp(-((ex - 0.005) / 0.003) ** 2), np.exp(-((ey - 0.005) / 0.003) ** 2)) * smooth(0.45, 0.7, spectral(907, 1.8, 4, 200))
    # four ties to a panel, each filled with a disc of mortar
    tx, ty = np.abs(px % 1 - 0.5) - 0.3, np.abs(py % 1 - 0.5) - 0.25
    d = np.hypot(tx * 2, ty * 1.0)
    tie = smooth(0.0175, 0.0145, d)
    lip = np.exp(-((d - 0.0165) / 0.0022) ** 2)
    pit, _ = round_spots(908, 9000, 0.0006, 0.0062, 5)
    pit = np.sqrt(pit) * smooth(0.25, 0.6, spectral(909, 2.2, 1, 12) + 0.2)
    comb = smooth(0.74, 0.86, warp(spectral(910, 1.9, 2, 40), spectral(911, 2, 2, 90), spectral(912, 2, 2, 90), 0.04)) * smooth(0.16, 0.02, ey)
    stones, _ = worley(913, 26000)
    stones = np.clip(1 - stones[..., 0] * 1.1, 0, 1)
    c, _ = worley(914, 9, 0.22)
    crack = np.exp(-((c[..., 1] - c[..., 0]) / (0.0035 + 0.003 * spectral(915, 2, 3, 60))) ** 2) * smooth(0.5, 0.62, spectral(916, 2.4, 1, 5))
    ply = spectral(917, 1.5, 8, 700, (1, 22))
    h = 0.0016 * broad + 0.0009 * cloud + 0.00016 * sand + 0.0003 * fine + 0.0012 * r[..., 0] + 0.00012 * ply
    h += 0.0016 * fin - 0.0035 * seam - 0.006 * tie + 0.0007 * lip - 0.0035 * pit - 0.004 * crack - comb * (0.009 - 0.007 * stones)
    leak = run_down(np.clip(tie * 0.7 + crack + seam * 0.35 * smooth(0.5, 0.7, spectral(918, 2, 2, 50)), 0, 1), 1.3, 919)
    leak = np.clip(leak * 9, 0, 1)
    soot = spectral(921, 1.6, 2, 500, (1, 18)) * smooth(0.4, 0.78, spectral(922, 2.2, 1, 6, (1, 2)))
    tone = 0.34 * cloud + 0.2 * broad + 0.22 * r[..., 1] + 0.12 * fine + 0.12 * sand
    col = ramp(tone, (0.1, '#8f8b84'), (0.45, '#b3aea5'), (0.7, '#c9c4ba'), (1, '#dad6cc'))
    col = mix(col, hexc('#a4a099'), tie * 0.7)
    col = mix(col, ramp(stones, (0, '#6b655b'), (1, '#b0a898')), comb * 0.85)
    col *= (1 - 0.30 * smooth(0.45, 0.95, soot) - 0.42 * leak)[..., None]
    col = mix(col, hexc('#86603f'), np.clip(leak * smooth(0.55, 0.85, spectral(923, 2, 2, 40)) * 0.6, 0, 0.6))
    lime = run_down(crack, 0.5, 925) * 14 * smooth(0.55, 0.75, spectral(927, 2, 2, 20))
    col = mix(col, hexc('#e6e2d8'), np.clip(lime, 0, 0.5))
    col *= (1 - 0.62 * crack - 0.5 * pit - 0.45 * seam - 0.35 * lip * (1 - tie))[..., None]
    rough = np.clip(0.80 + 0.12 * sand - 0.14 * r[..., 2] * (1 - cloud) - 0.12 * leak + 0.08 * comb, 0, 1)
    save(out, 'cast_concrete', h, col, rough, ZERO, 'Cast concrete with ply panel seams, filled tie holes, air bubbles, honeycombing, cracks and rain stains.', 1.6, 0.03)


def city_paver(out):
    """Concrete pavers 60 x 30 cm in running bond, rocked, chipped and trodden, with dirt and gum in the joints and on top."""
    tile(2.4)
    row = (yy * 8).astype(int) % 8
    u = xx * 4 + (row % 2) * 0.5
    col_i = np.floor(u).astype(int) % 4
    r = np.random.default_rng(931).random((8, 4, 8)).astype(F)[row, col_i]
    fu, fv = u % 1, (yy * 8) % 1
    ragged = (spectral(932, 1.7, 8, 500) - 0.5) * 0.006
    dx, dy = np.minimum(fu, 1 - fu) * 0.6 + ragged, np.minimum(fv, 1 - fv) * 0.3 + ragged
    c = 0.012
    edge = np.where((dx < c) & (dy < c), c - np.hypot(c - dx, c - dy), np.minimum(dx, dy))
    joint = smooth(0.0045, 0.0018, edge)
    bevel = smooth(0.012, 0.003, edge)
    chip = smooth(0.71, 0.77, spectral(933, 1.8, 6, 260)) * smooth(0.022, 0.006, edge)
    speck, sid = worley(934, 70000)
    speck = np.clip(1 - speck[..., 0] * 1.25, 0, 1)
    st = np.random.default_rng(935).random(70000).astype(F)[sid]
    sand, fine = spectral(936, 0.5, 250, 1024), spectral(937, 1.4, 20, 600)
    wear = spectral(938, 2.3, 1, 18)
    c2, _ = worley(939, 26, 0.14)
    crack = np.exp(-((c2[..., 1] - c2[..., 0]) / 0.008) ** 2) * (r[..., 6] > 0.72) * (1 - joint)
    tilt = (fu - 0.5) * (r[..., 0] - 0.5) * 0.004 + (fv - 0.5) * (r[..., 1] - 0.5) * 0.003
    h = tilt + r[..., 2] * 0.0016 + 0.00028 * sand + 0.0005 * fine + 0.0004 * speck * smooth(0.4, 0.8, wear)
    h = h * (1 - joint) - 0.0065 * joint - 0.0022 * bevel - chip * 0.004 - crack * 0.0028
    tone = 0.36 * r[..., 3] + 0.24 * fine + 0.16 * sand + 0.24 * wear
    col = ramp(tone, (0.1, '#7d776e'), (0.5, '#a09a90'), (0.9, '#bab4a8'))
    col = mix(col, ramp(st, (0, '#5d5850'), (0.5, '#938a7c'), (1, '#d2ccc0')), smooth(0.35, 0.7, speck) * 0.5)
    col = mix(col, hexc('#ada698'), chip * 0.6)
    dirt = np.clip(blur(joint, 9) * 1.1 + smooth(0.55, 0.85, spectral(940, 2.0, 2, 90)) * 0.55, 0, 1)
    col = mix(col, hexc('#4a4238'), dirt * 0.52)
    grit = spectral(941, 0.8, 100, 1000)
    col = mix(col, ramp(grit, (0, '#2f2a23'), (1, '#6a5f4e')), joint * 0.9)
    moss = smooth(0.62, 0.78, spectral(942, 2, 2, 70)) * np.clip(blur(joint, 4) * 1.8, 0, 1)
    col = mix(col, ramp(grit, (0, '#2c3518'), (1, '#5c6a30')), moss * 0.75)
    gum, gid = round_spots(943, 60, 0.007, 0.016, 1)
    gum = smooth(0, 0.3, gum) * (np.random.default_rng(944).random(60)[gid] > 0.6) * (1 - joint)
    col = mix(col, hexc('#3b3834'), gum.astype(F) * 0.6)
    stain = smooth(0.70, 0.82, warp(spectral(945, 2.4, 1, 12), spectral(946, 2, 2, 60), spectral(947, 2, 2, 60), 0.03))
    col *= (1 - 0.26 * stain - 0.55 * crack)[..., None]
    rough = np.clip(0.80 + 0.12 * sand - 0.16 * wear * (1 - dirt) - 0.18 * stain + 0.12 * joint, 0, 1)
    save(out, 'city_paver', h, col, rough, ZERO, 'Worn concrete pavers in running bond, with chipped corners, gum, moss and dirt in the joints.', 1.5, 0.03)


def painted_steel(out):
    """Brushed-on enamel over steel: roller stipple, runs, chalking, chips to primer and bare metal, rust that bleeds."""
    tile(2.4)
    stip, brush = spectral(951, 1.0, 120, 500), spectral(952, 1.4, 10, 900, (1, 16))
    broad, cloud = spectral(953, 2.6, 1, 10), spectral(954, 2.0, 3, 160)
    field = warp(spectral(955, 1.5, 5, 420), spectral(956, 2, 3, 120), spectral(957, 2, 3, 120), 0.02) * 0.72 + 0.28 * spectral(958, 1.2, 4, 9)
    top = smooth(0.765, 0.772, field)
    prime = smooth(0.782, 0.789, field)
    bare = smooth(0.798, 0.808, field)
    heave = np.exp(-((field - 0.758) / 0.014) ** 2)
    scratch = ZERO.copy()
    g = np.random.default_rng(959)
    for _ in range(46):
        a, cx, cy, L = g.uniform(-0.6, 0.6) + (np.pi / 2 if g.random() < 0.3 else 0), g.random(), g.random(), g.uniform(0.02, 0.10)
        dx, dy = (xx - cx + 0.5) % 1 - 0.5, (yy - cy + 0.5) % 1 - 0.5
        along, off = dx * np.cos(a) + dy * np.sin(a), -dx * np.sin(a) + dy * np.cos(a)
        off = off + (along / L) ** 2 * g.uniform(-0.004, 0.004)
        scratch = np.maximum(scratch, np.exp(-(off / 0.00035) ** 2) * smooth(L, L * 0.5, np.abs(along)) * g.uniform(0.3, 1))
    rustn = spectral(960, 1.3, 20, 1000)
    h = 0.00012 * stip + 0.0001 * brush + 0.0008 * cloud + 0.00035 * heave - 0.00045 * top - 0.0002 * prime + bare * 0.0007 * rustn - 0.0002 * scratch
    bleed = np.clip(run_down(bare, 0.34, 961) * 7, 0, 1)
    chalk = smooth(0.5, 0.9, spectral(963, 1.8, 2, 200)) * smooth(0.3, 0.8, broad)
    col = ramp(0.45 * broad + 0.35 * cloud + 0.2 * brush, (0.1, '#d3d1cc'), (0.55, '#e9e8e4'), (1, '#f7f6f3'))
    col = mix(col, hexc('#f4f1ea'), chalk * 0.4)
    grime = smooth(0.4, 0.95, spectral(964, 1.6, 2, 500, (1, 16)) * 0.6 + 0.4 * cloud)
    col *= (1 - 0.30 * grime)[..., None]
    col = mix(col, ramp(rustn, (0, '#7d4a28'), (1, '#b07a4c')), bleed * 0.62)
    col = mix(col, hexc('#8a6a58'), top * 0.9)
    rust = ramp(rustn * 0.7 + cloud * 0.3, (0, '#33190f'), (0.4, '#6d351a'), (0.75, '#96522a'), (1, '#b9763f'))
    col = mix(col, rust, np.maximum(prime * 0.55, bare))
    col = mix(col, hexc('#a7a39c'), scratch * 0.6)
    rough = 0.34 + 0.12 * stip + 0.18 * chalk + 0.2 * grime * cloud + 0.12 * bleed
    rough = rough + (0.88 - rough) * np.maximum(top * 0.7, bare)
    save(out, 'painted_steel', h, col, np.clip(rough, 0, 1), np.clip(0.12 * scratch + bare * 0.25 * (1 - rustn), 0, 1),
         'White enamel over steel, for tinting: chalked, scratched, chipped to primer and rusting.', 1.4, 0.012)


def galvanized_steel(out):
    """Hot-dip zinc: crystal spangle in several greys, white rust, handling scratches and red rust where the zinc has gone."""
    tile(2.0)
    d, i = worley(971, 5200, 0.03)
    r = np.random.default_rng(972).random((5200, 4)).astype(F)[i]
    feather = np.sin((xx * np.cos(r[..., 1] * 6.28) + yy * np.sin(r[..., 1] * 6.28)) * 2 * np.pi * 260) * 0.5 + 0.5
    rim = smooth(0.10, 0.02, d[..., 1] - d[..., 0])
    cloud, broad, sand = spectral(973, 2.0, 3, 200), spectral(974, 2.6, 1, 8), spectral(975, 0.8, 200, 1024)
    white = smooth(0.62, 0.82, warp(spectral(976, 1.7, 4, 300), spectral(977, 2, 3, 90), spectral(978, 2, 3, 90), 0.025))
    field = warp(spectral(979, 1.6, 3, 400), spectral(980, 2, 3, 120), spectral(981, 2, 3, 120), 0.03) * 0.7 + 0.3 * spectral(982, 2.2, 1, 7)
    red = smooth(0.74, 0.80, field)
    halo = smooth(0.66, 0.78, field)
    bleed = np.clip(run_down(red, 0.4, 983) * 6, 0, 1)
    fine = spectral(985, 1.2, 60, 1000)
    h = 0.00008 * r[..., 0] + 0.00003 * feather - 0.00004 * rim + 0.0007 * cloud + white * 0.00022 * sand + red * (0.0004 * fine + 0.00025)
    col = ramp(r[..., 0] * 0.6 + feather * 0.12 + cloud * 0.28, (0, '#9b9fa1'), (0.5, '#b7babb'), (1, '#d3d5d4'))
    col = mix(col, hexc('#d3d5d3'), white * 0.28)
    col = mix(col, hexc('#8d6a4c'), np.clip(halo * 0.35 + bleed * 0.55, 0, 0.7))
    col = mix(col, ramp(fine * 0.75 + cloud * 0.25, (0, '#3d2014'), (0.5, '#7c4222'), (1, '#b06d3b')), red * 0.94)
    col *= (1 - 0.16 * smooth(0.5, 0.9, spectral(986, 1.6, 2, 500, (1, 14))) - 0.07 * rim)[..., None]
    rough = 0.36 + 0.14 * r[..., 2] + 0.10 * cloud + white * 0.14 + bleed * 0.15
    rough = rough + (0.9 - rough) * red
    metal = 0.92 * (1 - white * 0.14) * (1 - halo * 0.3) * (1 - red * 0.85) * (1 - bleed * 0.4)
    save(out, 'galvanized_steel', h, col, np.clip(rough, 0, 1), np.clip(metal, 0, 1), 'Galvanised steel with zinc spangle, white rust, red rust and its stains.', 1.3, 0.012)


def broken_concrete(out):
    """The inside of a broken wall: gravel of every size half pulled out of grey mortar, with dust in the hollows."""
    tile(0.9)
    h, col = ZERO.copy(), ramp(spectral(991, 1.8, 3, 400), (0, '#8b867d'), (1, '#b5b0a6'))
    base = spectral(992, 2.1, 2, 300)
    h += 0.012 * base + 0.0012 * spectral(993, 0.9, 80, 1000)
    socket = ZERO.copy()
    for k, (count, size, tall, share) in enumerate(((900, 0.62, 0.0055, 0.62), (220, 0.66, 0.011, 0.6), (70, 0.62, 0.018, 0.5))):
        d, i = worley(994 + k * 9, count, 0.03)
        r = np.random.default_rng(995 + k * 9).random((count, 5)).astype(F)[i]
        q = np.clip(1 - d[..., 0] / (size * (0.55 + 0.6 * r[..., 0])), 0, 1)
        there = r[..., 1] < share
        gone = there & (r[..., 2] < 0.25)
        dome = np.sqrt(np.clip(q * 1.9, 0, 1)) * there
        facet = spectral(996 + k * 9, 2.0, 6, 200)
        h = np.where(gone, h - dome * tall * 0.8, np.maximum(h, h * (1 - dome) + dome * (tall + 0.006 * facet)))
        stone = ramp(r[..., 3], (0, '#5a5650'), (0.3, '#857c70'), (0.55, '#9a8f80'), (0.8, '#a89a86'), (1, '#c4bcae'))
        stone *= (0.82 + 0.36 * facet)[..., None]
        show = smooth(0.05, 0.22, q) * (there & ~gone)
        col = mix(col, stone, show.astype(F) * 0.92)
        socket = np.maximum(socket, smooth(0.0, 0.25, q) * gone)
    hollow = smooth(0.0, -0.004, h - blur(h, 26))
    col *= (1 - 0.35 * hollow - 0.22 * socket)[..., None]
    col = mix(col, hexc('#c9c4b9'), smooth(0.6, 0.85, spectral(997, 1.6, 3, 300)) * 0.35)
    save(out, 'broken_concrete', h.astype(F), col, np.clip(0.88 + 0.1 * spectral(998, 1, 100, 1000), 0, 1), ZERO, 'Fresh break through concrete: gravel, sockets and mortar.', 1.2, 0.03)


SETS = dict(cast_concrete=cast_concrete, city_paver=city_paver, painted_steel=painted_steel, galvanized_steel=galvanized_steel, broken_concrete=broken_concrete)

#: name in the game: kit set, size, how much of its colour goes, brightness (mean, 0..1 as stored)
PACK = {
    'concrete': ('cast_concrete', 1024, 0, None), 'paver': ('city_paver', 1024, 0, None), 'asphalt': ('rain_asphalt', 1024, 0.5, 0.37),
    'paint': ('painted_steel', 1024, 0, None), 'steel': ('galvanized_steel', 1024, 0, None), 'wood': ('driftwood_plank', 1024, 0.3, 0.62),
    'rubble': ('broken_concrete', 512, 0, None),
}


#: the walled city: the average colour each surface had when its tints were chosen
WALLED = {'adobe_block': (0.55, 0.51, 0.42), 'cobble_wet': (0.43, 0.41, 0.38), 'clay_roof_tile': (0.52, 0.49, 0.46), 'rampart_grass': (0.28, 0.32, 0.18)}


def walled():
    kit = os.path.dirname(HERE)
    out = os.path.join(os.path.dirname(kit), 'src', 'assets', 'stages', 'intramuros')
    for name, mean in WALLED.items():
        for m in ('normal', 'orm'):
            with open(os.path.join(kit, 'stages', 'intramuros', 'textures', f'{name}_{m}.webp'), 'rb') as f, open(os.path.join(out, f'{name}_{m}.webp'), 'wb') as g:
                g.write(f.read())
        a = np.asarray(Image.open(os.path.join(kit, 'textures', name, f'{name}_basecolor.jpg')).convert('RGB').resize((1024, 1024), Image.BOX)).astype(F) / 255
        a *= np.array(mean, F) / a.mean(axis=(0, 1))
        Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, f'{name}_base.webp'), quality=78, method=6)
        print(name, os.path.getsize(os.path.join(out, f'{name}_base.webp')) // 1024, 'KB')


def pack(names):
    kit = os.path.dirname(HERE)
    out = os.path.join(os.path.dirname(kit), 'src', 'assets', 'city')
    for name in names or PACK:
        src, size, wash, level = PACK[name]
        at = lambda m, e: Image.open(os.path.join(kit, 'textures', src, f'{src}_{m}.{e}')).convert('RGB').resize((size, size), Image.BOX)
        a = np.asarray(at('basecolor', 'jpg')).astype(F) / 255
        a += (a @ np.array([0.3, 0.59, 0.11], F) - a.transpose(2, 0, 1)).transpose(1, 2, 0) * wash
        # Broad light and dark would show where the picture repeats. The game lays its own over it, which does not.
        wide = nd.gaussian_filter(a.mean(-1), size / 14, mode='wrap')
        a = a * ((wide.mean() / wide) ** 0.85)[..., None]
        if level:
            a = np.clip(a, 1e-4, 1) ** (np.log(level) / np.log(a.mean()))
        Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, f'{name}_base.webp'), quality=80, method=6)
        n = np.asarray(at('normal_gl', 'png')).astype(F) / 127.5 - 1
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-4)
        Image.fromarray(np.clip((n + 1) * 127.5 + 0.5, 0, 255).astype(np.uint8)).save(os.path.join(out, f'{name}_normal.webp'), quality=76, method=6)
        at('orm', 'jpg').save(os.path.join(out, f'{name}_orm.webp'), quality=66, method=6)
        print(name, [os.path.getsize(os.path.join(out, f'{name}_{m}.webp')) // 1024 for m in ('base', 'normal', 'orm')], 'KB', a.mean(axis=(0, 1)).round(2))


if __name__ == '__main__':
    if sys.argv[1:2] == ['pack']:
        pack(sys.argv[2:])
    elif sys.argv[1:2] == ['walled']:
        walled()
    else:
        target = sys.argv[1] if len(sys.argv) > 1 else 'textures'
        for s in sys.argv[2:] or SETS:
            SETS[s](target)
