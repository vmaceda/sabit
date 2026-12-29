"""SABIT texture generator: seamless PBR map sets (needs numpy, scipy, pillow).

    python generate_textures.py OUT_DIR [set ...]

Every map tiles, because all noise is built on a torus. TILE is the size in metres that one repeat covers.
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree

N = 2048
TILE = 2.0
PX = TILE / N
F = np.float32
yy, xx = np.mgrid[0:N, 0:N].astype(F) / N


# ---------------------------------------------------------------- noise on a torus
def spectral(seed, beta=2.0, lo=1, hi=N // 2, stretch=(1, 1)):
    """Power-law noise between lo and hi cycles per tile, scaled to 0..1. stretch squashes frequencies on x, y."""
    r = np.random.default_rng(seed)
    f = np.fft.rfft2(r.standard_normal((N, N)).astype(F))
    ky = np.fft.fftfreq(N, 1 / N)[:, None] * stretch[1]
    kx = np.fft.rfftfreq(N, 1 / N)[None] * stretch[0]
    k = np.hypot(kx, ky)
    amp = np.where((k >= lo) & (k <= hi), np.maximum(k, 1e-6) ** (-beta / 2 - 0.5), 0)
    n = np.fft.irfft2(f * amp, s=(N, N)).astype(F)
    a, b = np.percentile(n, [0.5, 99.5])
    return np.clip((n - a) / (b - a), 0, 1)


def worley(seed, count, warp=0.0, k=2, stretch=1.0):
    """Toroidal cellular noise. Returns distances (cells ~ 1 apart) and the id of the nearest cell."""
    r = np.random.default_rng(seed)
    pts = r.random((count, 2))
    p = np.stack([xx, yy], -1).reshape(-1, 2).astype(np.float64)
    if warp:
        w = np.stack([spectral(seed + 71, 2.2, 3, 200), spectral(seed + 72, 2.2, 3, 200)], -1).reshape(-1, 2) - 0.5
        p = p + w * warp
    d, i = cKDTree(pts, boxsize=1.0).query(p % 1.0, k=k, workers=-1)
    return (d * np.sqrt(count)).reshape(N, N, k).astype(F), i[:, 0].reshape(N, N) if k > 1 else i.reshape(N, N)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def blur(a, s):
    return nd.gaussian_filter(a, s, mode='wrap')


def grad(h):
    return (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5


def warp(a, u, v, amount):
    c = [(yy * N + (v - 0.5) * amount * N) % N, (xx * N + (u - 0.5) * amount * N) % N]
    return nd.map_coordinates(a, c, order=1, mode='grid-wrap').astype(F)


def erosion(h, octaves=4, freq=9, strength=0.16, seed=1, sharp=1.0):
    """Erosion noise: gullies laid along the fall line of h, each octave branching off the one before.

    Around jittered cell centres a cosine is drawn whose crests run downhill; neighbouring cells blend by distance, and
    the gradient of what has been carved so far steers the next, finer octave.
    """
    rng = np.random.default_rng(seed)
    carve = np.zeros_like(h)
    for o in range(octaves):
        gx, gy = grad(blur(h + carve, max(0.6, N / freq / 14)))
        gx, gy = gx * N, gy * N
        m = np.hypot(gx, gy) + 1e-6
        fall = np.minimum(m / 1.2, 1) ** 0.6
        sx, sy = -gy / m, gx / m
        jit = rng.random((freq, freq, 2)).astype(F)
        px, py = xx * freq, yy * freq
        ix, iy = np.floor(px).astype(int), np.floor(py).astype(int)
        acc, wsum = np.zeros_like(h), np.zeros_like(h)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                j = jit[(iy + dy) % freq, (ix + dx) % freq]
                ox, oy = px - (ix + dx + j[..., 0]), py - (iy + dy + j[..., 1])
                w = np.exp(-(ox * ox + oy * oy) * 2.4)
                acc += np.cos((ox * sx + oy * sy) * 2 * np.pi) * w
                wsum += w
        g = acc / wsum
        g = np.sign(g) * np.abs(g) ** sharp
        carve += g * strength * fall * 0.5
        strength *= 0.5
        freq = int(freq * 2.03)
    return h + carve, carve


# ---------------------------------------------------------------- derived maps and output
def normal(h_m, gain=1.0):
    gx, gy = grad(h_m)
    n = np.dstack([-gx / PX * gain, gy / PX * gain, np.ones_like(h_m)])
    return n / np.linalg.norm(n, axis=2, keepdims=True)


def occlusion(h_m, radius=0.05, strength=1.0):
    """Horizon-based ambient occlusion from the height field."""
    out = np.zeros_like(h_m)
    for a in np.arange(8) * np.pi / 4:
        best = np.zeros_like(h_m)
        for t in (0.04, 0.1, 0.22, 0.42, 0.7, 1.0):
            d = max(1.0, radius * t / PX)
            s = np.roll(h_m, (int(round(np.sin(a) * d)), int(round(np.cos(a) * d))), (0, 1))
            best = np.maximum(best, (s - h_m) / (d * PX) * (1 - t * 0.6))
        out += best / np.sqrt(1 + best * best)
    return np.clip(1 - out / 8 * strength, 0, 1)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def hexc(s):
    v = np.array([int(s[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4).astype(F)


def mix(a, b, t):
    return a + (b - a) * t[..., None]


def ramp(t, *stops):
    pos = [s[0] for s in stops]
    cols = np.array([hexc(s[1]) for s in stops])
    return np.dstack([np.interp(t, pos, cols[:, i]) for i in range(3)]).astype(F)


def u8(a):
    return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)


def save(out, name, h_m, color, rough, metal, note, ao_strength=1.0, ao_radius=0.05, extra=None):
    d = os.path.join(out, name)
    os.makedirs(d, exist_ok=True)
    p = lambda m, e: os.path.join(d, f'{name}_{m}.{e}')
    lo, hi = float(h_m.min()), float(h_m.max())
    ao = occlusion(h_m, ao_radius, ao_strength)
    Image.fromarray(u8(srgb(color))).save(p('basecolor', 'jpg'), quality=95, subsampling=0)
    Image.fromarray(u8(normal(h_m) * 0.5 + 0.5)).save(p('normal_gl', 'png'), compress_level=6)
    Image.fromarray(u8(rough)).save(p('roughness', 'jpg'), quality=95)
    Image.fromarray(u8(metal)).save(p('metallic', 'jpg'), quality=95)
    Image.fromarray(u8(ao)).save(p('ao', 'jpg'), quality=95)
    Image.fromarray(((h_m - lo) / (hi - lo) * 65535 + 0.5).astype(np.uint16)).save(p('height', 'png'), compress_level=6)
    Image.fromarray(np.dstack([u8(ao), u8(rough), u8(metal)])).save(p('orm', 'jpg'), quality=95, subsampling=0)
    for k, v in (extra or {}).items():
        Image.fromarray(u8(v)).save(p(k, 'jpg'), quality=95)
    json.dump({'name': name, 'tile_m': TILE, 'height_m': round(hi - lo, 7), 'mid': round((float(h_m.mean()) - lo) / (hi - lo), 4), 'note': note},
              open(p('info', 'json'), 'w'), indent=1)
    print(name, 'height', round((hi - lo) * 1000, 3), 'mm', 'rough', round(float(rough.mean()), 2), flush=True)


# ---------------------------------------------------------------- the sets
def viaduct_concrete(out):
    base = spectral(11, 2.4, 1, 60)
    eroded, carve = erosion(base * 0.6 + spectral(12, 2.6, 1, 5) * 0.8, 4, 8, 0.22, 13)
    fine = spectral(14, 1.2, 60, 900)
    v = (yy * 4) % 1
    line = np.exp(-((np.minimum(v, 1 - v)) * N / 4 / 5) ** 2)               # shutter-board joints
    board = np.array([0.1, 0.6, 0.3, 0.8], F)[(yy * 4).astype(int) % 4]
    (d, ids) = worley(15, 2600)
    size = np.random.default_rng(3).random(2600).astype(F)[ids]
    pit = smooth(0.34, 0.0, d[..., 0] / (0.15 + size ** 5 * 1.2)) * (size > 0.45)  # air-bubble holes
    (c, _) = worley(17, 14, 0.16)
    crack_mask = smooth(0.52, 0.66, spectral(18, 2.4, 1, 6))
    crack = np.exp(-((c[..., 1] - c[..., 0]) / 0.011) ** 2) * crack_mask
    spall = smooth(0.70, 0.80, blur(warp(spectral(19, 1.9, 2, 40), spectral(20, 2, 2, 90), spectral(21, 2, 2, 90), 0.03), 1.5))
    agg = 1 - np.clip(worley(22, 9000)[0][..., 0], 0, 1)
    h = 0.0035 * eroded + 0.0007 * fine + 0.0008 * board - 0.002 * line - 0.004 * pit - 0.006 * crack
    h = h - spall * (0.011 - 0.007 * agg)
    streak = spectral(23, 1.6, 2, 300, (1, 14)) * smooth(0.35, 0.75, spectral(24, 2.2, 1, 7, (1, 3)))
    col = ramp(base * 0.55 + fine * 0.25 + board * 0.2, (0, '#6f6c66'), (0.5, '#96928a'), (1, '#b4afa4'))
    col = mix(col, ramp(agg, (0, '#5f574c'), (1, '#a29884')), spall * 0.9)
    col *= (1 - 0.55 * streak - 0.28 * smooth(0.0, -0.1, carve))[..., None]
    rust = smooth(0.5, 0.9, blur(crack, 7) * 3) * spectral(25, 1.8, 2, 200)
    col = mix(col, hexc('#6b3c1f'), np.clip(rust + spall * smooth(0.6, 0.9, spectral(26, 2, 3, 60)) * 0.7, 0, 0.75))
    moss = smooth(0.62, 0.8, spectral(27, 2, 2, 120)) * streak
    col = mix(col, hexc('#3d4428'), moss * 0.8)
    col *= (1 - 0.75 * crack - 0.55 * pit)[..., None]
    save(out, 'viaduct_concrete', h, col, np.clip(0.8 + fine * 0.14 - streak * 0.22 + spall * 0.08, 0, 1), np.zeros_like(h),
         'Board-marked LRT viaduct concrete with rain erosion, spalling, rust bleed and soot streaks.', 1.5)


def rain_asphalt(out):
    lowf = spectral(31, 2.6, 1, 5)
    er, _ = erosion(lowf, 3, 5, 0.12, 32)
    (d, ids) = worley(33, 52000)
    r = np.random.default_rng(5).random(52000).astype(F)
    stone = np.sqrt(np.clip(1 - (d[..., 0] / (0.42 + 0.22 * r[ids])) ** 2, 0, 1))
    (c, _) = worley(34, 22, 0.2)
    net = np.exp(-((c[..., 1] - c[..., 0]) / 0.02) ** 2) * smooth(0.45, 0.62, spectral(35, 2.4, 1, 5))
    (c2, _) = worley(36, 420, 0.06)
    alli = np.exp(-((c2[..., 1] - c2[..., 0]) / 0.07) ** 2) * smooth(0.6, 0.72, spectral(37, 2.2, 1, 6))
    crack = np.maximum(net, alli)
    fine = spectral(38, 0.9, 200, 1000)
    solid = er * 0.016 + stone * 0.0028 * (0.6 + 0.4 * r[ids]) + fine * 0.0005 - crack * 0.009
    level = np.percentile(solid, 27)
    water = smooth(level + 0.0012, level - 0.0006, solid)
    h = np.maximum(solid, level)
    damp = smooth(level + 0.006, level, solid)
    col = ramp(r[ids] * 0.75 + fine * 0.25, (0, '#29292b'), (0.6, '#434346'), (0.93, '#5c5a57'), (1, '#8a857c'))
    col = mix(ramp(fine, (0, '#17181a'), (1, '#242528')), col, smooth(0.1, 0.55, stone))
    col = mix(col, hexc('#5a5348'), smooth(0.5, 0.9, spectral(39, 2, 2, 100)) * 0.35)
    col *= (1 - 0.55 * damp - 0.12 * water)[..., None]
    oil = water * smooth(0.6, 0.8, spectral(40, 2, 2, 20))
    sheen = np.dstack([0.5 + 0.5 * np.cos(6.28 * (lowf * 9 + k)) for k in (0, 0.33, 0.67)]).astype(F)
    col = col + sheen * oil[..., None] * 0.012
    save(out, 'rain_asphalt', h, col, np.clip((0.86 + fine * 0.1) * (1 - damp * 0.45) * (1 - water) + 0.035 * water, 0, 1), np.zeros_like(h),
         'Alligator-cracked asphalt after rain. Water is already level in the height map; puddle roughness is about 0.04.', 1.2, 0.02, {'water_mask': water})


def eroded_mud(out):
    base = spectral(51, 3.1, 1, 24)
    er, carve = erosion(base * 1.25, 5, 6, 0.42, 52, 0.85)
    (c, i) = worley(53, 700, 0.05)
    basin = smooth(0.45, 0.28, blur(er, 10))
    crk = np.exp(-((c[..., 1] - c[..., 0]) / 0.09) ** 2) * basin
    curl = smooth(0.1, 0.8, 1 - np.clip(c[..., 0], 0, 1)) * basin
    fine = spectral(54, 1.1, 90, 1000)
    (p, pid) = worley(55, 3600)
    pr = np.random.default_rng(8).random(3600).astype(F)[pid]
    peb = np.sqrt(np.clip(1 - (p[..., 0] / (0.1 + 0.32 * pr)) ** 2, 0, 1)) * (pr > 0.72) * smooth(0.0, -0.12, carve)
    h = er * 0.075 + fine * 0.0016 - crk * 0.008 - curl * 0.002 + peb * 0.008
    col = ramp(np.clip(er * 0.7 + fine * 0.2 + 0.05, 0, 1), (0, '#4a3a2b'), (0.45, '#77604a'), (0.8, '#9a8163'), (1, '#b39b7a'))
    col = mix(col, hexc('#3b2d21'), smooth(0.02, -0.2, carve) * 0.65)
    col = mix(col, ramp(pr, (0.7, '#6d6a64'), (0.85, '#8d8272'), (1, '#4d4a47')), smooth(0, 0.3, peb))
    col *= (1 - 0.6 * crk)[..., None]
    save(out, 'eroded_mud', h, col, np.clip(0.9 - smooth(0.02, -0.2, carve) * 0.3 + fine * 0.06, 0, 1), np.zeros_like(h),
         'Riverbank silt cut by branching erosion gullies, with dried mud cracks in the basins. Use real displacement.', 1.1, 0.12)


def rusted_yero(out):
    waves = 26
    prof = 0.5 + 0.5 * np.cos(xx * waves * 2 * np.pi)
    dent = spectral(61, 2.8, 1, 9)
    _, carve = erosion(spectral(62, 2.4, 1, 30, (1, 0.5)), 4, 12, 0.3, 63)
    n1, n2 = spectral(64, 1.7, 2, 500), spectral(65, 1.5, 4, 700, (1, 7))
    field = 0.5 * n1 + 0.33 * n2 + 0.25 * dent - 0.35 * carve - 0.1 * prof
    lap = np.exp(-((yy - 0.5) * N / 5) ** 2)
    below = np.where(yy > 0.5, np.exp(-(yy - 0.5) * 9), 0)
    field = field + 0.12 * below
    rust = smooth(0.50, 0.62, field)
    deep = smooth(0.62, 0.78, field)
    flake = spectral(66, 1.0, 40, 900)
    (z, zi) = worley(67, 9000, 0.004)
    spangle = np.random.default_rng(6).random(9000).astype(F)[zi]
    nx = (np.floor(xx * waves / 2) * 2 + 1.0) / waves
    ny = (np.floor(yy * 4) + 0.5) / 4 - 0.06
    rr = np.hypot(xx - nx, yy - ny) * N
    washer, head = smooth(17, 15, rr), smooth(8, 6, rr)
    h = 0.018 * prof + dent * 0.006 + rust * flake * 0.0009 - deep * 0.0009 + 0.0015 * smooth(0.498, 0.5, yy) * smooth(1.0, 0.99, yy) + washer * 0.0015 + head * 0.003
    zinc = ramp(spangle * 0.6 + flake * 0.15 + n1 * 0.25, (0, '#7d8386'), (0.5, '#9ca2a4'), (1, '#bcc1c2'))
    rc = ramp(np.clip(flake * 0.5 + n1 * 0.5, 0, 1), (0, '#3a1d12'), (0.4, '#6e3417'), (0.7, '#96501f'), (1, '#b97435'))
    col = mix(zinc, hexc('#8b7a63'), smooth(0.40, 0.52, field) * 0.6)
    col = mix(col, rc, rust)
    col = mix(col, hexc('#2a1711'), deep * 0.55)
    col *= (1 - 0.5 * lap - 0.35 * (1 - prof) ** 3)[..., None]
    save(out, 'rusted_yero', h, col, np.clip(0.36 + spangle * 0.12 + rust * 0.48 + flake * 0.06, 0, 1), np.clip((1 - rust) * 0.95, 0, 1),
         'Corrugated galvanised roofing (yero): zinc spangle, roofing nails and rust that runs down from the lap joint.', 1.0, 0.05)


def jeepney_paint(out):
    lowf = spectral(71, 2.7, 1, 6)
    chipn = 0.6 * spectral(72, 1.9, 3, 400) + 0.4 * warp(spectral(73, 1.6, 8, 500), spectral(74, 2, 2, 60), spectral(75, 2, 2, 60), 0.04)
    chip = smooth(0.655, 0.672, chipn)
    prim = smooth(0.625, 0.64, chipn)
    fine = spectral(76, 1.0, 120, 1000)
    orange = spectral(77, 1.0, 130, 260)
    r = np.random.default_rng(9)
    scratch = np.zeros((N, N), F)
    for _ in range(170):
        x0, y0, a, l = r.random() * N, r.random() * N, r.normal(0, 0.5), int(r.integers(60, 700))
        t = np.arange(l)
        bend = r.normal(0, 0.0006)
        X = (x0 + np.cos(a + t * bend).cumsum()).astype(int) % N
        Y = (y0 + np.sin(a + t * bend).cumsum()).astype(int) % N
        scratch[Y, X] = np.maximum(scratch[Y, X], r.random() * np.sin(np.pi * t / l) ** 0.5)
    scratch = np.clip(blur(scratch, 0.8) * 2.4, 0, 1)
    halo = np.clip(blur(chip, 10) * 1.6, 0, 1) * (1 - chip)
    run = nd.convolve1d(chip, np.linspace(1, 0, 150, dtype=F) / 75, axis=0, mode='wrap', origin=-74)
    grime = spectral(78, 1.7, 2, 300, (1, 5))
    h = lowf * 0.0012 + orange * 0.00008 - prim * 0.0004 - chip * 0.0007 + chip * fine * 0.0011 - scratch * 0.0002
    col = ramp(lowf * 0.7 + fine * 0.3, (0, '#c98a12'), (1, '#e3a21c'))
    col = mix(col, hexc('#8a8478'), prim)
    col = mix(col, ramp(fine * 0.6 + chipn * 0.4, (0.1, '#321a10'), (0.5, '#74391a'), (0.9, '#a5602b')), chip)
    col = mix(col, hexc('#6d3a17'), np.clip(halo * 0.45 + run * grime * 0.9, 0, 0.7) * (1 - chip))
    col = mix(col, hexc('#a8a293'), scratch * (1 - chip) * 0.6)
    col *= (1 - 0.32 * smooth(0.45, 0.95, grime))[..., None]
    save(out, 'jeepney_paint', h, col, np.clip(0.2 + orange * 0.04 + grime * 0.22 + prim * 0.35 + chip * 0.3 + scratch * 0.2, 0, 1), np.zeros_like(h),
         'Hand-sprayed jeepney enamel, chipped through primer to rust. Use with a clear coat of about 0.6, masked by paint_mask.', 1.0, 0.01,
         {'paint_mask': 1 - prim})


def armor_composite(out):
    lowf = spectral(81, 2.6, 1, 7)
    cast = spectral(82, 1.1, 120, 700)
    fine = spectral(83, 1.6, 20, 900)
    r = np.random.default_rng(21)
    scr = np.zeros((N, N), F)
    for _ in range(520):
        x0, y0, a, l = r.random() * N, r.random() * N, r.normal(0.9, 0.7), int(r.integers(20, 330))
        t = np.arange(l)
        X, Y = (x0 + np.cos(a) * t).astype(int) % N, (y0 + np.sin(a) * t).astype(int) % N
        scr[Y, X] = np.maximum(scr[Y, X], r.random() ** 1.6 * np.sin(np.pi * t / l) ** 0.5)
    scr = np.clip(blur(scr, 0.9) * 2.6, 0, 1)
    (d, i) = worley(84, 26)
    s = np.random.default_rng(22).random(26).astype(F)[i]
    q = d[..., 0] / (0.03 + 0.05 * s) + (fine - 0.5) * 0.7
    crater = smooth(1.0, 0.2, q)
    lip = np.exp(-((q - 1.2) / 0.28) ** 2)
    wear = smooth(0.70, 0.76, 0.55 * spectral(85, 1.8, 3, 500) + 0.45 * fine) * 0.9
    bare = np.clip(np.maximum(np.maximum(wear, smooth(1.5, 1.1, q)), scr * 0.75), 0, 1)
    dust = spectral(86, 1.8, 2, 300, (1, 3))
    h = lowf * 0.002 + cast * 0.0002 - crater * 0.004 + lip * 0.0008 - scr * 0.0002 - wear * 0.0002
    col = ramp(lowf * 0.6 + fine * 0.4, (0, '#9c3714'), (1, '#c4491d'))
    col = mix(col, ramp(fine, (0, '#25272a'), (1, '#55585b')), bare)
    col = mix(col, hexc('#8c7b66'), smooth(0.45, 1.0, dust) * 0.42)
    col = mix(col, hexc('#101112'), crater * 0.7)
    save(out, 'armor_composite', h, col, np.clip(0.46 + cast * 0.1 + dust * 0.2 - bare * 0.1 + crater * 0.3, 0, 1), np.clip(bare * 0.75 - crater, 0, 1),
         'Enforcer plate: cast composite with worn orange paint, scratches and bullet pitting.', 1.2, 0.02, {'paint_mask': 1 - bare})


def ripstop_fabric(out):
    k = 512
    u, v = xx * k, yy * k
    a, b = np.abs(np.sin(np.pi * u)), np.abs(np.sin(np.pi * v))
    over = ((np.floor(u) + np.floor(v)) % 2).astype(F)
    weave = np.where(over > 0, a ** 0.5 * (0.55 + 0.45 * b), b ** 0.5 * (0.55 + 0.45 * a)).astype(F)
    gx, gy = np.minimum((xx * 64) % 1, 1 - (xx * 64) % 1), np.minimum((yy * 64) % 1, 1 - (yy * 64) % 1)
    rip = np.maximum(smooth(0.085, 0.05, gx), smooth(0.085, 0.05, gy))
    fold = 1 - np.abs(2 * warp(spectral(91, 2.6, 2, 22, (1, 1.8)), spectral(92, 2.4, 1, 12), spectral(93, 2.4, 1, 12), 0.12) - 1)
    lint = spectral(94, 0.8, 200, 1000)
    h = weave * 0.00028 + rip * 0.0004 + fold ** 2 * 0.012 + lint * 0.00005
    c1 = warp(spectral(95, 2.4, 3, 26, (1, 1.7)), spectral(96, 2, 4, 80), spectral(97, 2, 4, 80), 0.05)
    c2 = warp(spectral(98, 2.4, 3, 26, (1, 1.7)), spectral(96, 2, 4, 80), spectral(97, 2, 4, 80), 0.05)
    col = np.broadcast_to(hexc('#5c5340'), (N, N, 3)).copy()
    col = mix(col, hexc('#3b4032'), smooth(0.52, 0.535, c1))
    col = mix(col, hexc('#7c6d50'), smooth(0.60, 0.615, c2))
    col = mix(col, hexc('#25261f'), smooth(0.69, 0.70, c1))
    col *= (0.62 + 0.38 * weave + 0.08 * rip)[..., None]
    fade = smooth(0.6, 1, fold) * 0.3
    col = mix(col, hexc('#8d8672'), fade)
    wet = smooth(0.6, 0.85, spectral(99, 2.4, 1, 30))
    col *= (1 - 0.4 * wet)[..., None]
    save(out, 'ripstop_fabric', h, col, np.clip(0.9 - wet * 0.25 + lint * 0.05, 0, 1), np.zeros_like(h),
         'Marksman poncho: camouflage ripstop with folds and damp patches. Use a sheen weight of about 0.3.', 1.0, 0.02)


def flood_water(out):
    """FFT ocean (Phillips spectrum) sampled on a 2 m tile: a wind-chopped street flood with whitecap foam."""
    r = np.random.default_rng(101)
    k1 = np.fft.fftfreq(N, 1 / N) * 2 * np.pi / TILE
    kx, ky = np.meshgrid(k1, k1)
    k = np.hypot(kx, ky)
    k[0, 0] = 1
    V, g = 1.25, 9.81
    L = V * V / g
    al = (kx * 0.82 + ky * 0.57) / k
    ph = np.exp(-1 / (k * L) ** 2) / k ** 4 * (np.abs(al) ** 2 * 0.85 + 0.15) * np.exp(-(k * 0.004) ** 2)
    ph[al < 0] *= 0.25
    ph[0, 0] = 0
    H = (r.standard_normal((N, N)) + 1j * r.standard_normal((N, N))) * np.sqrt(ph)
    h = np.fft.ifft2(H).real
    s = 0.011 / h.std()
    h = (h * s).astype(F)
    dx, dy = np.fft.ifft2(-1j * kx / k * H).real * s, np.fft.ifft2(-1j * ky / k * H).real * s
    chop = 0.9
    gxx = 1 + chop * (np.roll(dx, -1, 1) - np.roll(dx, 1, 1)) / (2 * PX)
    gyy = 1 + chop * (np.roll(dy, -1, 0) - np.roll(dy, 1, 0)) / (2 * PX)
    gxy = chop * (np.roll(dx, -1, 0) - np.roll(dx, 1, 0)) / (2 * PX)
    jac = blur((gxx * gyy - gxy ** 2).astype(F), 1.5)
    h = nd.map_coordinates(h, [(yy * N - dy * chop / PX) % N, (xx * N - dx * chop / PX) % N], order=1, mode='grid-wrap').astype(F)
    lo = np.percentile(jac, 6)
    foam = smooth(lo + 0.12, lo - 0.1, jac)
    (c, _) = worley(102, 5200, 0.02)
    lace = smooth(0.32, 0.04, c[..., 1] - c[..., 0])
    foam = np.clip(foam * (0.35 + 0.65 * lace) + blur(foam, 14) * lace * 0.5, 0, 1)
    silt = spectral(103, 2.2, 1, 60)
    col = ramp(silt, (0, '#2c3126'), (1, '#4a4736'))
    col = mix(col, hexc('#cfcab8'), foam * 0.85)
    save(out, 'flood_water', h + foam * 0.0006, col, 0.03 + foam * 0.5, np.zeros_like(h),
         'Wind-chopped street flood from an FFT ocean spectrum. For moving water use the SABIT Wave Shader and take only the foam mask from here.', 0.5, 0.04, {'foam_mask': foam})


def small_tile(size):
    """Weapon finishes repeat every few centimetres, so they use a smaller tile than the street sets."""
    global TILE, PX
    TILE, PX = size, size / N


def _scuffs(seed, count, lo, hi, angle, spread):
    r = np.random.default_rng(seed)
    s = np.zeros((N, N), F)
    for _ in range(count):
        x0, y0, a, l = r.random() * N, r.random() * N, r.normal(angle, spread), int(r.integers(lo, hi))
        t = np.arange(l)
        X, Y = (x0 + np.cos(a) * t).astype(int) % N, (y0 + np.sin(a) * t).astype(int) % N
        s[Y, X] = np.maximum(s[Y, X], r.random() ** 1.5 * np.sin(np.pi * t / l) ** 0.5)
    return np.clip(blur(s, 0.8) * 2.5, 0, 1)


def weapon_anodized(out):
    small_tile(0.12)
    grain, smudge = spectral(201, 0.8, 120, 1000), spectral(202, 2.4, 1, 30)
    _, carve = erosion(spectral(203, 2.4, 1, 20), 4, 9, 0.3, 204)
    scr = _scuffs(205, 260, 30, 500, 0.1, 0.5)
    rub = smooth(0.66, 0.80, 0.6 * smudge + 0.25 * grain + 0.3 * np.clip(-carve * 3, 0, 1))
    bare = np.clip(rub * 0.85 + scr * 0.7, 0, 1)
    h = grain * 0.000012 - scr * 0.00002 - rub * 0.000006
    col = mix(ramp(smudge * 0.6 + grain * 0.4, (0, '#1f2225'), (1, '#30353a')), hexc('#9ba0a3'), bare)
    save(out, 'weapon_anodized', h, col, np.clip(0.42 + grain * 0.1 + smooth(0.4, 0.7, smudge) * 0.16 - bare * 0.12, 0, 1), np.clip(0.8 + bare * 0.2, 0, 1),
         'Bead-blasted, black anodised alloy rubbed bright where it is handled and holstered.', 1.0, 0.001, {'paint_mask': 1 - bare})


def weapon_steel(out):
    small_tile(0.12)
    brush = 0.6 * spectral(211, 0.7, 20, 1000, (18, 1)) + 0.4 * spectral(212, 1.0, 8, 600, (9, 1))
    broad, fine = spectral(213, 2.3, 1, 60), spectral(214, 1.2, 60, 900)
    _, carve = erosion(broad, 4, 11, 0.3, 215)
    pit = smooth(0.70, 0.80, 0.55 * broad + 0.35 * fine + 0.35 * np.clip(-carve * 3, 0, 1))
    scr = _scuffs(216, 160, 40, 700, 0.0, 0.25)
    h = brush * 0.000008 - pit * (0.00002 + fine * 0.00003) - scr * 0.000016
    col = ramp(brush * 0.5 + broad * 0.5, (0, '#565c62'), (1, '#8b9298'))
    col = mix(col, ramp(fine, (0, '#3a2115'), (1, '#7d4a26')), pit * 0.85)
    col = mix(col, hexc('#c3c8cb'), scr * 0.6)
    save(out, 'weapon_steel', h, col, np.clip(0.26 + brush * 0.18 + broad * 0.12 + pit * 0.45, 0, 1), 1 - pit * 0.85,
         'Brushed gun steel with fine scratches and early corrosion pitting along erosion lines.', 1.0, 0.001)


def weapon_polymer(out):
    small_tile(0.06)
    k = 40
    row = np.floor(yy * k)
    u, v = (xx * k + (row % 2) * 0.5) % 1 - 0.5, (yy * k) % 1 - 0.5
    fine, broad = spectral(221, 1.0, 80, 1000), spectral(222, 2.2, 1, 60)
    r = np.hypot(u, v) + (fine - 0.5) * 0.12
    dot = smooth(0.40, 0.20, r)
    worn = smooth(0.58, 0.78, broad)
    top = dot * (1 - worn * 0.55)
    dust = (1 - dot) * smooth(0.35, 0.7, spectral(223, 1.8, 2, 200))
    h = top * 0.00028 + fine * 0.00003
    col = ramp(fine * 0.5 + broad * 0.5, (0, '#1b1d1f'), (1, '#2b2e31'))
    col = mix(mix(col, hexc('#4a4d4f'), dot * worn * 0.6), hexc('#75695a'), dust * 0.45)
    save(out, 'weapon_polymer', h, col, np.clip(0.74 - dot * 0.14 - worn * dot * 0.2 + dust * 0.15, 0, 1), np.zeros_like(h),
         'Laser-stippled grip polymer: polished dot tops, dust held between them.', 1.2, 0.0015)


def weapon_cerakote(out):
    small_tile(0.12)
    fine, broad = spectral(231, 0.9, 90, 1000), spectral(232, 2.3, 1, 40)
    _, carve = erosion(spectral(233, 2.3, 1, 25), 4, 10, 0.3, 234)
    c = 0.5 * spectral(235, 1.8, 3, 500) + 0.2 * fine + 0.25 * broad + 0.35 * np.clip(-carve * 3, 0, 1)
    chip, edge = smooth(0.66, 0.675, c), smooth(0.635, 0.65, c)
    scr = _scuffs(236, 200, 30, 450, 0.2, 0.7)
    h = fine * 0.00001 - edge * 0.00003 - chip * 0.00003 - scr * 0.00002
    col = ramp(broad * 0.6 + fine * 0.4, (0, '#8f7753'), (1, '#b09470'))
    col = mix(col, hexc('#2a2b2c'), edge)
    col = mix(col, hexc('#8f9599'), np.clip(chip * smooth(0.3, 0.7, fine) + scr * 0.5, 0, 1))
    col = mix(col, hexc('#5d4c38'), smooth(0.05, -0.15, carve) * 0.5 * (1 - edge))
    save(out, 'weapon_cerakote', h, col, np.clip(0.58 + fine * 0.12 - chip * 0.2, 0, 1), np.clip(chip * 0.9 + scr * 0.3, 0, 1),
         'Desert tan ceramic coat, chipped through a dark base to bare alloy.', 1.0, 0.001, {'paint_mask': 1 - edge})


SETS = dict(viaduct_concrete=viaduct_concrete, rain_asphalt=rain_asphalt, eroded_mud=eroded_mud, rusted_yero=rusted_yero, jeepney_paint=jeepney_paint,
            armor_composite=armor_composite, ripstop_fabric=ripstop_fabric, flood_water=flood_water,
            weapon_anodized=weapon_anodized, weapon_steel=weapon_steel, weapon_polymer=weapon_polymer, weapon_cerakote=weapon_cerakote)

if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv) > 1 else 'textures'
    for s in sys.argv[2:] or SETS:
        small_tile(2.0)
        SETS[s](target)
