"""Seamless PBR sets for armour, the plate carrier and ammunition.

    python generate_loot_textures.py OUT_DIR [set ...]

Uses the noise, erosion and export helpers in generate_textures.py (needs numpy, scipy, pillow).
"""
import sys
import numpy as np
import generate_textures as t
from generate_textures import F, N, xx, yy, spectral, worley, smooth, erosion, hexc, mix, ramp, save


def _weave(nx, ny, ply=3):
    """Plain weave. nx, ny threads per tile (even). Returns height 0..1, thread id and position across the thread."""
    u, v = xx * nx, yy * ny
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - iu, v - iv
    warp_up = (iu + iv) % 2 == 0
    a = np.sin(np.pi * fu) ** 0.6 * (0.45 + 0.55 * np.where(warp_up, np.sin(np.pi * fv), 0))      # thread running along y
    b = np.sin(np.pi * fv) ** 0.6 * (0.45 + 0.55 * np.where(warp_up, 0, np.sin(np.pi * fu)))      # thread running along x
    top = a >= b
    across, along = np.where(top, fu, fv), np.where(top, fv, fu)
    twist = 0.5 + 0.5 * np.sin(2 * np.pi * (across * ply + along * 0.8))
    return (np.maximum(a, b) * (0.88 + 0.12 * twist)).astype(F), np.where(top, iu, nx + iv), twist.astype(F)


def plate_ceramic(out):
    t.small_tile(0.12)
    broad, fine = spectral(401, 2.3, 1, 40), spectral(402, 1.0, 90, 1000)
    d, ids = worley(403, 26000)                        # sprayed elastomer coat: tight pebbles
    r = np.random.default_rng(1).random(26000).astype(F)[ids]
    peb = np.sqrt(np.clip(1 - (d[..., 0] / (0.55 + 0.25 * r)) ** 2, 0, 1))
    _, carve = erosion(spectral(404, 2.3, 1, 20), 4, 9, 0.32, 405)
    c = 0.5 * spectral(406, 1.9, 3, 400) + 0.3 * broad + 0.12 * fine + 0.3 * np.clip(-carve * 3, 0, 1)
    chip, deep = smooth(0.695, 0.708, c), smooth(0.735, 0.747, c)
    wv, _, tw = _weave(96, 96)
    scr = t._scuffs(407, 150, 40, 520, 0.2, 0.7)
    crack = np.exp(-((lambda w: (w[..., 1] - w[..., 0]))(worley(408, 700, 0.05)[0]) / 0.05) ** 2) * deep
    h = peb * 0.00016 * (1 - chip) - chip * 0.00035 + wv * 0.00012 * chip * (1 - deep) - deep * 0.0005 - crack * 0.0003 - scr * 0.00005
    col = ramp(r * 0.4 + fine * 0.3 + broad * 0.3, (0, '#24272b'), (1, '#3b4046'))
    col = mix(col, ramp(wv * 0.7 + tw * 0.3, (0, '#5a4a22'), (1, '#c3a14a')), chip)               # aramid backing under the coat
    col = mix(col, ramp(fine, (0, '#a9a89f'), (1, '#dad7cb')), deep)                              # then pale ceramic
    col = mix(col, hexc('#77706a'), scr * 0.55 * (1 - chip))
    grime = smooth(0.02, -0.18, carve)
    col = mix(col, hexc('#4a3f31'), np.clip(grime * 0.55 + (1 - peb) * 0.12, 0, 0.8) * (1 - deep * 0.6))
    save(out, 'plate_ceramic', h, col, np.clip(0.62 + fine * 0.12 + grime * 0.16 - scr * 0.12 + chip * 0.1, 0, 1), np.zeros_like(h),
         'Armour plate strike face: pebbled elastomer coat, chipped through to aramid weave and then pale ceramic, dust in erosion lines.', 1.3, 0.0015, {'paint_mask': 1 - chip})


def cordura_weave(out):
    t.small_tile(0.05)
    wv, tid, tw = _weave(52, 52, 4)
    broad, fine = spectral(411, 2.2, 1, 40), spectral(412, 1.0, 120, 1000)
    r = np.random.default_rng(2).random(104).astype(F)[tid]
    _, carve = erosion(spectral(413, 2.3, 1, 18), 4, 9, 0.3, 414)
    worn = smooth(0.6, 0.82, 0.6 * broad + 0.4 * fine)
    dust = np.clip(smooth(0.5, 0.1, wv) * 0.55 + smooth(0.02, -0.18, carve) * 0.5, 0, 0.8)
    h = wv * 0.00034 + tw * 0.00003 + worn * fine * 0.00007
    col = ramp(np.clip(r * 0.45 + fine * 0.25 + tw * 0.3, 0, 1), (0, '#2b2f28'), (1, '#4d5344'))
    col = mix(col, hexc('#7d8069'), worn * wv * 0.45)
    col = mix(col, hexc('#5b4d3a'), dust * 0.62)
    save(out, 'cordura_weave', h, col, np.clip(0.80 + fine * 0.1 - worn * 0.06 + dust * 0.08, 0, 1), np.zeros_like(h),
         'Heavy nylon pack cloth: plain weave of four-ply yarn, fuzz on worn high spots, street dust in the gaps.', 1.4, 0.0008)


def molle_webbing(out):
    """Three rows of 25 mm webbing at 50.8 mm, stitched every 38.1 mm, on pack cloth."""
    t.small_tile(0.1524)
    rows, cells = 3, 4
    v = (yy * rows) % 1
    u = (xx * cells) % 1
    dv = np.abs(v - 0.5) * 0.0508                      # metres from the middle of the strap
    strap = smooth(0.0127, 0.0122, dv)
    arch = np.sin(np.pi * u) ** 0.7                    # stands off the cloth between stitches
    ground, gid, gtw = _weave(158, 158, 3)
    rib = 0.5 + 0.5 * np.cos(2 * np.pi * yy * 0.1524 / 0.0021)
    pick = 0.5 + 0.5 * np.cos(2 * np.pi * (xx * 172 + (np.floor(yy * 0.1524 / 0.0021) % 2) * 0.5))
    fine, broad = spectral(421, 1.0, 120, 1000), spectral(422, 2.2, 1, 30)
    du = np.minimum(u, 1 - u) * 0.0381
    zig = np.abs(((yy * 0.1524 / 0.0016) % 1) - 0.5) * 2
    tack = smooth(0.00035, 0.0001, np.abs(du - 0.0006 - zig * 0.0011)) * strap * smooth(0.0118, 0.0114, dv)
    _, carve = erosion(spectral(423, 2.3, 1, 18), 4, 9, 0.3, 424)
    worn = smooth(0.58, 0.8, 0.5 * broad + 0.3 * fine + 0.2 * arch) * strap
    h = ground * 0.00025 * (1 - strap) + strap * (0.0011 + arch * 0.0013 + (rib * 0.6 + pick * 0.4) * 0.00022) + tack * 0.0004
    near = smooth(0.0165, 0.0127, dv) * (1 - strap)
    r = np.random.default_rng(3).random(316).astype(F)[gid]
    col = ramp(r * 0.5 + fine * 0.5, (0, '#262a23'), (1, '#444a3c'))
    col = mix(col, ramp(rib * 0.4 + pick * 0.25 + fine * 0.35, (0, '#33382c'), (1, '#5d6450')), strap)
    col = mix(col, hexc('#8c8e76'), worn * 0.4)
    col = mix(col, hexc('#15170f'), tack * 0.8)
    dust = np.clip(near * 0.6 + smooth(0.02, -0.18, carve) * 0.5, 0, 0.8)
    col = mix(col, hexc('#5b4d3a'), dust * 0.55)
    save(out, 'molle_webbing', h, col, np.clip(0.74 + fine * 0.12 + dust * 0.1 - worn * 0.05, 0, 1), np.zeros_like(h),
         'Pack cloth with rows of ribbed 25 mm webbing, bar-tacked every 38 mm and standing proud between the stitches.', 1.5, 0.004, {'strap_mask': strap})


def ammo_can_paint(out):
    t.small_tile(0.24)
    broad, fine = spectral(431, 2.4, 1, 30), spectral(432, 1.0, 90, 1000)
    orange = spectral(433, 1.6, 90, 400)
    _, carve = erosion(spectral(434, 2.4, 1, 22), 5, 9, 0.34, 435)
    c = 0.5 * spectral(436, 1.9, 2, 500) + 0.28 * broad + 0.1 * fine + 0.4 * np.clip(-carve * 3, 0, 1)
    edge, chip = smooth(0.655, 0.668, c), smooth(0.682, 0.695, c)
    rust = chip * smooth(0.3, 0.65, 0.6 * fine + 0.4 * broad)
    scr = t._scuffs(437, 260, 40, 900, 0.0, 0.25)      # slid along shelves: scratches run one way
    run = smooth(0.62, 0.9, spectral(438, 1.8, 2, 300, (1, 12))) * smooth(0.45, 0.65, c)
    h = orange * 0.00003 - edge * 0.00006 - chip * 0.00004 + rust * fine * 0.00006 - scr * 0.00003
    col = ramp(broad * 0.6 + fine * 0.4, (0, '#2f4350'), (1, '#4a6373'))
    col = mix(col, hexc('#8a8f88'), scr * 0.6)
    col = mix(col, hexc('#59606a'), edge)
    col = mix(col, ramp(fine, (0, '#4b4e50'), (1, '#8a8f91')), chip)
    col = mix(col, ramp(fine, (0, '#4a2413'), (1, '#9a5428')), rust * 0.85)
    col = mix(col, hexc('#6b3c1f'), run * 0.4)
    grime = smooth(0.02, -0.18, carve)
    col = mix(col, hexc('#2a251d'), grime * 0.5 * (1 - edge))
    save(out, 'ammo_can_paint', h, col, np.clip(0.46 + orange * 0.08 + fine * 0.08 + rust * 0.35 + grime * 0.18 - scr * 0.06, 0, 1), np.clip(chip * 0.95 - rust * 0.7, 0, 1),
         'Slate-blue paint on a pressed steel can: shelf scratches, chips to bare metal, rust running down erosion gullies.', 1.2, 0.0024, {'paint_mask': 1 - edge})


def cartridge_brass(out):
    t.small_tile(0.03)
    draw = 0.6 * spectral(441, 0.8, 20, 1000, (18, 1)) + 0.4 * spectral(442, 1.1, 10, 600, (8, 1))
    broad, fine = spectral(443, 2.4, 1, 30), spectral(444, 1.0, 100, 1000)
    _, carve = erosion(spectral(445, 2.3, 1, 18), 4, 9, 0.3, 446)
    tarn = np.clip(smooth(0.5, 0.75, 0.6 * broad + 0.4 * spectral(447, 1.8, 3, 300)) * 0.8 + smooth(0.02, -0.18, carve) * 0.6, 0, 1)
    scr = t._scuffs(448, 120, 30, 420, 1.45, 0.3)
    spot = smooth(0.8, 0.86, 0.5 * spectral(449, 1.6, 8, 400) + 0.5 * tarn)
    h = draw * 0.0000045 - scr * 0.00001 - spot * 0.000006
    col = ramp(draw * 0.5 + broad * 0.5, (0, '#b8893a'), (1, '#e6c270'))
    col = mix(col, ramp(broad, (0, '#7a4a24'), (0.5, '#9a6a34'), (1, '#6d5a4c')), tarn * 0.6)
    col = mix(col, hexc('#3d4a38'), spot * 0.6)
    col = mix(col, hexc('#f0dba0'), scr * 0.5)
    save(out, 'cartridge_brass', h, col, np.clip(0.18 + draw * 0.1 + tarn * 0.26 + spot * 0.2, 0, 1), np.clip(1 - spot * 0.6, 0, 1),
         'Drawn cartridge brass: fine lengthwise lines, brown tarnish spreading along erosion paths, a few green spots.', 1.0, 0.0006)


SETS = dict(plate_ceramic=plate_ceramic, cordura_weave=cordura_weave, molle_webbing=molle_webbing, ammo_can_paint=ammo_can_paint, cartridge_brass=cartridge_brass)

if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv) > 1 else 'textures'
    for s in sys.argv[2:] or SETS:
        t.small_tile(2.0)
        SETS[s](target)
