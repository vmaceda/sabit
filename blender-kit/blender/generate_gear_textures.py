"""Seamless PBR sets for the hook, ropes, grenades, wrecks and blast marks, plus a crater decal.

    python generate_gear_textures.py OUT_DIR [set ...]

Uses the noise, erosion and export helpers in generate_textures.py (needs numpy, scipy, pillow).
"""
import json, os, sys
import numpy as np
from PIL import Image
import generate_textures as t
from generate_textures import F, N, xx, yy, spectral, worley, smooth, blur, warp, erosion, hexc, mix, ramp, save, u8, srgb


def _braid(n, softness=0.9):
    """Two-over-two diagonal braid. n strands per tile each way (even). Returns height 0..1, strand id, cross and run."""
    a, b = (xx + yy) * n, (xx - yy) * n
    ia, ib = np.floor(a).astype(int), np.floor(b).astype(int)
    fa, fb = a - ia, b - ib
    over = ((ia + ib) % 4) < 2                       # which family is on top here
    pa, pb = np.sin(np.pi * fa) ** softness, np.sin(np.pi * fb) ** softness

    def lift(base, frac, other):                     # each strand dives under its neighbour over two cells
        s = ((other + base) % 4 + frac) / 2
        return np.where(s < 1, 0.55 + 0.45 * np.sin(np.pi * np.clip(s, 0, 1)), 0.0)
    ha, hb = pa * lift(ia, fb, ib), pb * np.where(over, 0, 0.55 + 0.45 * np.sin(np.pi * np.clip((((ia + ib) % 4) - 2 + fa) / 2, 0, 1)))
    top = ha >= hb
    return np.maximum(ha, hb).astype(F), np.where(top, ia % n, n + ib % n), np.where(top, fa, fb).astype(F), np.where(top, b, a).astype(F)


def rope_kernmantle(out):
    t.small_tile(0.04)
    n = 12
    h0, sid, cross, run = _braid(n)
    fine, broad = spectral(301, 1.0, 120, 1000), spectral(302, 2.2, 1, 40)
    fibre = 0.5 + 0.5 * np.sin(2 * np.pi * (cross * 7 + run * 1.5) + (fine - 0.5) * 3)
    _, carve = erosion(spectral(303, 2.4, 1, 16), 4, 9, 0.3, 304)
    fuzz = smooth(0.62, 0.8, 0.55 * broad + 0.45 * fine)
    h = h0 * 0.00042 + fibre * 0.000035 * (h0 > 0.05) + fuzz * fine * 0.00006
    r = np.random.default_rng(9).random(2 * n).astype(F)[sid]
    tracer = np.isin(sid, (0, 1, n, n + 1))
    col = ramp(fibre * 0.4 + r * 0.35 + fine * 0.25, (0, '#a83a0c'), (0.6, '#d85a18'), (1, '#ee8240'))
    col = np.where(tracer[..., None], ramp(fibre * 0.6 + fine * 0.4, (0, '#121416'), (1, '#2f3336')), col)
    col = mix(col, hexc('#c9a88c'), fuzz * 0.35)
    dirt = np.clip(smooth(0.45, 0.05, h0) * 0.75 + smooth(0.02, -0.18, carve) * 0.55 + smooth(0.6, 0.85, broad) * 0.35, 0, 0.9)
    col = mix(col, hexc('#2c241c'), dirt)
    save(out, 'rope_kernmantle', h, col, np.clip(0.72 + fine * 0.12 + dirt * 0.12, 0, 1), np.zeros_like(h),
         'Climbing-rope sheath: two-over-two nylon braid with black tracers, chalk-worn fuzz and street dirt in the valleys.', 1.4, 0.0006)


def steel_cable(out):
    t.small_tile(0.03)
    strands, lay = 6, 2
    s = (yy * strands + xx * lay) % 1
    prof = np.sqrt(np.clip(1 - ((s - 0.5) / 0.5) ** 2, 0, 1))
    w = ((s * 5) - xx * 16 + 0.0) % 1                 # wires laid the other way inside each strand
    wire = np.sqrt(np.clip(1 - ((w - 0.5) / 0.52) ** 2, 0, 1))
    fine, broad = spectral(311, 1.0, 100, 1000), spectral(312, 2.2, 1, 40)
    _, carve = erosion(spectral(313, 2.4, 1, 18), 4, 9, 0.3, 314)
    rust = smooth(0.62, 0.8, 0.5 * broad + 0.3 * fine + 0.5 * np.clip(-carve * 3, 0, 1) + 0.12 * (1 - prof))
    h = (prof * 0.0009 + wire * 0.00022 * (0.3 + 0.7 * prof) + rust * fine * 0.00004).astype(F)
    grease = np.clip(smooth(0.75, 0.2, prof) * 0.8 + smooth(0.5, 0.05, wire) * 0.5, 0, 0.92)
    col = ramp(fine * 0.5 + broad * 0.5, (0, '#7d8387'), (1, '#b3b8ba'))
    col = mix(col, ramp(fine, (0, '#4a2613'), (1, '#94552a')), rust * 0.8)
    col = mix(col, hexc('#15130f'), grease)
    save(out, 'steel_cable', h, col, np.clip(0.28 + fine * 0.12 + rust * 0.42 + grease * 0.12, 0, 1), np.clip(1 - rust * 0.85 - grease * 0.75, 0, 1),
         'Six-strand galvanised wire rope: opposed wire lay, dark grease in the grooves, rust following erosion lines.', 1.3, 0.0008)


def hook_forged(out):
    t.small_tile(0.12)
    broad, fine = spectral(321, 2.4, 1, 40), spectral(322, 1.1, 60, 1000)
    d, ids = worley(323, 260, 0.05)
    dent = np.clip(1 - d[..., 0] / 0.75, 0, 1) ** 2 * np.random.default_rng(2).random(260).astype(F)[ids]
    _, carve = erosion(broad, 5, 10, 0.32, 324)
    scale_ = smooth(0.42, 0.46, 0.55 * spectral(325, 1.9, 3, 300) + 0.3 * broad + 0.15 * fine)
    scr = t._scuffs(326, 220, 40, 700, 0.05, 0.35)
    pit = smooth(0.66, 0.78, 0.5 * fine + 0.3 * broad + 0.5 * np.clip(-carve * 3, 0, 1))
    h = -dent * 0.00016 + scale_ * 0.00003 - pit * (0.00004 + fine * 0.00004) - scr * 0.00002
    col = ramp(fine * 0.4 + broad * 0.6, (0, '#6a7075'), (1, '#9aa0a3'))
    col = mix(col, ramp(broad, (0, '#24282c'), (0.6, '#33383d'), (1, '#3c3a40')), scale_ * 0.9)
    col = mix(col, ramp(fine, (0, '#3b1f12'), (1, '#8a4b22')), pit * 0.85)
    col = mix(col, hexc('#c4c9cb'), scr * 0.7)
    save(out, 'hook_forged', h, col, np.clip(0.34 + scale_ * 0.18 + fine * 0.1 + pit * 0.35 - scr * 0.1, 0, 1), np.clip(1 - pit * 0.85 - scale_ * 0.25, 0, 1),
         'Drop-forged claw steel: hammer dents, blue-black mill scale worn through to bright metal, rust in the erosion gullies.', 1.2, 0.0015)


def grenade_enamel(out):
    t.small_tile(0.12)
    broad, fine = spectral(331, 2.3, 1, 40), spectral(332, 1.0, 80, 1000)
    cast = spectral(333, 1.3, 25, 260)
    _, carve = erosion(spectral(334, 2.3, 1, 22), 4, 10, 0.32, 335)
    c = 0.45 * spectral(336, 1.8, 3, 500) + 0.2 * cast + 0.3 * broad + 0.4 * np.clip(-carve * 3, 0, 1)
    edge, chip = smooth(0.655, 0.67, c), smooth(0.69, 0.705, c)
    rust = chip * smooth(0.35, 0.7, fine)
    scr = t._scuffs(337, 180, 30, 420, 0.4, 0.9)
    h = cast * 0.00011 - edge * 0.00005 - chip * 0.00004 - scr * 0.00002 + rust * fine * 0.00003
    col = ramp(broad * 0.6 + fine * 0.4, (0, '#3a4128'), (1, '#565d3a'))
    col = mix(col, hexc('#7a3a22'), edge)            # red oxide primer shows at every chip
    col = mix(col, ramp(fine, (0, '#3a3c3e'), (1, '#777b7d')), chip)
    col = mix(col, hexc('#6f3d1c'), rust * 0.75)
    col = mix(col, hexc('#8b8a6a'), scr * 0.5)
    col = mix(col, hexc('#241f17'), smooth(0.02, -0.18, carve) * 0.55 * (1 - edge))
    save(out, 'grenade_enamel', h, col, np.clip(0.56 + fine * 0.12 + rust * 0.25 - scr * 0.08, 0, 1), np.clip(chip * 0.9 - rust * 0.6, 0, 1),
         'Olive enamel over cast iron: sand-cast grain, red oxide primer at the chips, grime held in erosion lines.', 1.2, 0.0012, {'paint_mask': 1 - edge})


def burnt_panel(out):
    base = spectral(341, 2.5, 1, 40)
    er, carve = erosion(base, 5, 7, 0.34, 342)
    fine, mid = spectral(343, 1.1, 80, 1000), spectral(344, 1.9, 3, 300)
    d, ids = worley(345, 5200, 0.03)
    blister = np.sqrt(np.clip(1 - (d[..., 0] / (0.18 + 0.4 * np.random.default_rng(4).random(5200).astype(F)[ids])) ** 2, 0, 1))
    left = smooth(0.56, 0.62, 0.55 * mid + 0.35 * base + 0.1 * fine)       # charred paint that survived
    ash = smooth(0.58, 0.8, 0.6 * spectral(346, 2.1, 2, 200) + 0.4 * er) * (1 - left)
    c2, _ = worley(347, 900, 0.05)
    crack = np.exp(-((c2[..., 1] - c2[..., 0]) / 0.06) ** 2) * left
    buckle = spectral(348, 3.4, 1, 6)
    soot = smooth(0.45, 0.8, spectral(349, 2.2, 1, 60, (4, 1)) * 0.7 + np.clip(-carve * 2.5, 0, 0.4))
    h = buckle * 0.03 + er * 0.0012 + left * (0.0005 + blister * 0.0011) - crack * 0.0007 + fine * 0.00025
    col = ramp(np.clip(er * 0.55 + fine * 0.45, 0, 1), (0, '#3d1f12'), (0.4, '#7a3d1d'), (0.75, '#a4602f'), (1, '#c08552'))
    col = mix(col, ramp(mid, (0, '#5b4f63'), (0.5, '#6f7486'), (1, '#8c7a5c')), smooth(0.62, 0.8, spectral(350, 2.3, 1, 30)) * 0.55)   # heat tint
    col = mix(col, ramp(fine, (0, '#9a958d'), (1, '#cfcac0')), ash * 0.7)
    col = mix(col, ramp(blister * 0.6 + fine * 0.4, (0, '#0f0e0d'), (1, '#2e2a27')), left)
    col = mix(col, hexc('#0b0a09'), np.clip(soot * 0.85, 0, 0.9))
    save(out, 'burnt_panel', h, col, np.clip(0.72 + fine * 0.14 + ash * 0.12 + soot * 0.06 - left * 0.12, 0, 1), np.clip((1 - left) * (1 - ash) * 0.45 * (1 - soot), 0, 1),
         'Sheet steel after a fuel fire: blistered black paint, fresh orange oxide, blue heat tint, pale ash and soot running down erosion gullies.', 1.2, 0.02,
         {'paint_mask': left})


def train_shell(out):
    broad, fine = spectral(361, 2.4, 1, 30), spectral(362, 1.0, 100, 1000)
    brush = 0.6 * spectral(363, 0.7, 20, 1000, (1, 20)) + 0.4 * spectral(364, 1.1, 8, 600, (1, 9))
    k = 28
    f = (yy * k) % 1
    rib = smooth(0.08, 0.28, f) * smooth(0.92, 0.72, f)
    seam = np.exp(-((np.minimum(xx, 1 - xx)) * N / 3) ** 2)
    ry, rx = (yy * k) % 1 - 0.5, ((np.minimum(xx, 1 - xx)) * 2.0 - 0.025) / 0.006
    rivet = np.sqrt(np.clip(1 - rx ** 2 - (ry * (2.0 / k) / 0.006) ** 2, 0, 1))
    _, carve = erosion(spectral(365, 2.2, 1, 30, (3, 1)), 4, 8, 0.3, 366)
    run = spectral(367, 1.7, 2, 400, (1, 16))
    grime = np.clip(smooth(0.5, 0.85, run) * 0.5 + (1 - rib) * 0.45 + smooth(0.02, -0.16, carve) * 0.5, 0, 0.85)
    dent = smooth(0.72, 0.95, spectral(368, 3.0, 1, 8))
    h = rib * 0.006 - seam * 0.002 + rivet * 0.0025 - dent * 0.004 + brush * 0.00004
    col = ramp(brush * 0.5 + broad * 0.5, (0, '#8e959a'), (1, '#c2c8cb'))
    col = mix(col, hexc('#3b342b'), grime)
    save(out, 'train_shell', h, col, np.clip(0.24 + brush * 0.16 + broad * 0.08 + grime * 0.42, 0, 1), np.clip(1 - grime * 0.8, 0, 1),
         'Fluted stainless train side: brushed grain, sheet seam with rivets every 2 m, brake dust washed into the flutes.', 1.2, 0.02)


def blast_scorch(out):
    base = spectral(371, 2.6, 1, 20)
    er, carve = erosion(base, 4, 7, 0.26, 372)
    d, ids = worley(373, 42000)
    r = np.random.default_rng(6).random(42000).astype(F)
    stone = np.sqrt(np.clip(1 - (d[..., 0] / (0.4 + 0.25 * r[ids])) ** 2, 0, 1))
    c, _ = worley(374, 60, 0.12)
    crack = np.exp(-((c[..., 1] - c[..., 0]) / 0.018) ** 2)
    p, pid = worley(375, 5200)
    pr = np.random.default_rng(7).random(5200).astype(F)[pid]
    rub = np.clip(1 - (p[..., 0] / (0.10 + 0.42 * pr ** 3)) ** 4, 0, 1) * (pr > 0.62)
    fine, mid = spectral(376, 1.0, 100, 1000), spectral(377, 2.0, 2, 200)
    ash = smooth(0.55, 0.8, 0.6 * mid + 0.4 * er)
    soot = smooth(0.25, 0.6, 0.55 * spectral(378, 2.3, 1, 60) + 0.35 * er + 0.1 * fine)
    ember = smooth(0.80, 0.9, 0.7 * spectral(379, 1.6, 6, 400) + 0.3 * crack) * soot
    h = er * 0.02 + stone * 0.0026 - crack * 0.012 + rub * (0.004 + 0.012 * pr) + fine * 0.0006
    col = ramp(r[ids] * 0.7 + fine * 0.3, (0, '#29292a'), (0.7, '#4a4846'), (1, '#77726a'))
    col = mix(col, ramp(pr, (0.62, '#57514a'), (0.85, '#8d867b'), (1, '#5d3b26')), smooth(0, 0.4, rub))
    col = mix(col, hexc('#0a0908'), soot * 0.88)
    col = mix(col, ramp(fine, (0, '#77716a'), (1, '#b7b1a7')), ash * 0.45 * (1 - crack))
    col *= (1 - 0.6 * crack)[..., None]
    save(out, 'blast_scorch', h, col, np.clip(0.86 + fine * 0.1, 0, 1), np.zeros_like(h),
         'Road after a blast: cracked asphalt, soot, drifted ash and rubble. The ember mask can drive emission while it is still hot.', 1.2, 0.03, {'ember_mask': ember})


def crater_decal(out):
    """Not tiling. A 6 m blast mark with alpha, normal, height and roughness, for a decal plane."""
    d = os.path.join(out, 'crater_decal')
    os.makedirs(d, exist_ok=True)
    t.small_tile(6.0)
    x, y = xx * 2 - 1, yy * 2 - 1
    rad, ang = np.hypot(x, y), np.arctan2(y, x)
    rng = np.random.default_rng(12)
    ray = np.zeros_like(rad)
    for _ in range(90):                              # soot thrown outward in tapering rays
        a0, w, l, k = rng.uniform(-np.pi, np.pi), rng.uniform(0.012, 0.07), rng.uniform(0.45, 0.98), rng.uniform(0.35, 1)
        da = np.abs((ang - a0 + np.pi) % (2 * np.pi) - np.pi)
        ray = np.maximum(ray, k * np.exp(-(da / (w * (0.4 + rad))) ** 2) * smooth(l, l * 0.45, rad))
    n1, fine = spectral(381, 2.2, 2, 200), spectral(382, 1.1, 60, 1000)
    wob = rad + (n1 - 0.5) * 0.22
    er, carve = erosion(spectral(383, 2.6, 1, 14), 5, 8, 0.4, 384)
    core = smooth(0.62, 0.18, wob)
    soot = np.clip(core + ray * (0.55 + 0.45 * n1), 0, 1) * smooth(1.0, 0.8, rad)
    bowl = -np.exp(-(wob / 0.16) ** 2) + 0.42 * np.exp(-((wob - 0.27) / 0.07) ** 2)
    c, _ = worley(385, 130, 0.08)
    crack = np.exp(-((c[..., 1] - c[..., 0]) / 0.035) ** 2) * smooth(0.55, 0.25, wob)
    p, pid = worley(386, 9000)
    pr = rng.random(9000).astype(F)[pid]
    rub = np.clip(1 - (p[..., 0] / (0.1 + 0.4 * pr ** 2)) ** 3, 0, 1) * (pr > 0.45 + rad * 0.75)
    h = bowl * 0.22 + er * 0.07 * smooth(0.5, 0.1, wob) - crack * 0.03 + rub * 0.035 * pr + fine * 0.004
    h = (h * smooth(0.98, 0.7, rad)).astype(F)
    col = mix(ramp(er * 0.6 + fine * 0.4, (0, '#2c2520'), (1, '#6d6256')), hexc('#080706'), np.clip(soot * 0.9 - smooth(0.2, 0.05, wob) * 0.45, 0, 1))
    col = mix(col, ramp(pr, (0.45, '#4d4843'), (1, '#8d867c')), smooth(0, 0.4, rub) * 0.8)
    ember = smooth(0.62, 0.85, spectral(387, 1.7, 5, 300)) * smooth(0.34, 0.1, wob)
    alpha = np.clip(np.maximum(soot * 1.05, np.maximum(rub > 0.1, crack)) * smooth(1.0, 0.85, rad), 0, 1)
    p_ = lambda m, e: os.path.join(d, f'crater_decal_{m}.{e}')
    Image.fromarray(np.dstack([u8(srgb(col)), u8(alpha)])).save(p_('basecolor_alpha', 'png'))
    Image.fromarray(u8(t.normal(h) * 0.5 + 0.5)).save(p_('normal_gl', 'png'))
    lo, hi = float(h.min()), float(h.max())
    Image.fromarray(((h - lo) / (hi - lo) * 65535).astype(np.uint16)).save(p_('height', 'png'))
    Image.fromarray(u8(np.clip(0.86 + fine * 0.1, 0, 1))).save(p_('roughness', 'jpg'), quality=95)
    Image.fromarray(u8(ember)).save(p_('ember_mask', 'jpg'), quality=95)
    json.dump({'name': 'crater_decal', 'size_m': 6.0, 'height_m': round(hi - lo, 4), 'mid': round(-lo / (hi - lo), 4),
               'note': 'Blast mark for a 6 m plane. Does not tile. Fades to nothing at the edge.'}, open(p_('info', 'json'), 'w'), indent=1)
    print('crater_decal', round(hi - lo, 3), 'm', flush=True)


SETS = dict(rope_kernmantle=rope_kernmantle, steel_cable=steel_cable, hook_forged=hook_forged, grenade_enamel=grenade_enamel,
            burnt_panel=burnt_panel, train_shell=train_shell, blast_scorch=blast_scorch, crater_decal=crater_decal)

if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv) > 1 else 'textures'
    for s in sys.argv[2:] or SETS:
        t.small_tile(2.0)
        SETS[s](target)
