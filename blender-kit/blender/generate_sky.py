"""SABIT skies: one cloud field per time of day, used for everything that shows it.

    python generate_sky.py intramuros late_gold            # full size
    python generate_sky.py intramuros late_gold --size 1024   # quick look

Needs numpy, scipy, numba, pillow, opencv and Blender as a module (bpy) for the clear sky.
Writes into stages/<location>/sky/:
    <time>_sky.hdr / .jpg     4096 x 2048 panorama, linear light, north in the middle, east to the right
    <time>_cloud_shadow.png   how much sun reaches the ground, 8,192 m a side, seamless, 16 bit
    <time>_cloud_map.png      512 x 512 for the browser, seamless: red thickness, green top height, blue fine detail
    <time>_sky.json           sun colour and strength that belong to the panorama
and the density grid itself (float16, z y x) with --grid <file.npz>, for a VDB.
"""
import argparse
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIDE, DX = 8192.0, 16.0                # one seamless field is 8 km wide, a cell is 16 m
N, NZ = 512, 80


# ------------------------------------------------------------------ seamless noise
def perlin(shape, cells, rng):
    """Gradient noise that repeats at the edges. shape and cells are tuples of the same length, 2 or 3."""
    dim = len(shape)
    g = rng.normal(size=(*cells, dim))
    g /= np.linalg.norm(g, axis=-1, keepdims=True)
    co = [np.arange(s) * c / s for s, c in zip(shape, cells)]
    i0 = [np.floor(c).astype(int) for c in co]
    f = [(c - i).astype(np.float32) for c, i in zip(co, i0)]
    fade = [x * x * x * (x * (x * 6 - 15) + 10) for x in f]
    out = np.zeros(shape, np.float32)
    for corner in np.ndindex(*(2,) * dim):
        idx = np.ix_(*[(i + c) % n for i, c, n in zip(i0, corner, cells)])
        w, dot = 1.0, 0.0
        for a in range(dim):
            s = [1] * dim
            s[a] = shape[a]
            w = w * (fade[a] if corner[a] else 1 - fade[a]).reshape(s)
            dot = dot + g[idx][..., a].astype(np.float32) * (f[a] - corner[a]).reshape(s)
        out += w * dot
    return out


def fbm(shape, cells, octaves, rng, gain=0.5):
    out, a, t = 0.0, 1.0, 0.0
    for o in range(octaves):
        out = out + a * perlin(shape, tuple(c * 2 ** o for c in cells), rng)
        t += a
        a *= gain
    return out / t


def worley(shape, cells, rng):
    """Seamless cell noise: 1 in the middle of a cell, falling to 0 at its edge."""
    from scipy.spatial import cKDTree
    p = np.stack(np.meshgrid(*[np.arange(c) for c in cells], indexing='ij'), -1).reshape(-1, len(cells)) + rng.random((int(np.prod(cells)), len(cells)))
    q = np.stack(np.meshgrid(*[(np.arange(s) + 0.5) * c / s for s, c in zip(shape, cells)], indexing='ij'), -1).reshape(-1, len(cells))
    d, _ = cKDTree(p, boxsize=np.array(cells, float)).query(q, workers=-1)
    return np.clip(1 - d.reshape(shape), 0, 1).astype(np.float32)


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def field(p):
    """Cumulus: flat bases, heaped tops, more or less joined up depending on the cover. Returns density 0 to 1 in z, y, x order."""
    rng = np.random.default_rng(p['seed'])
    big = fbm((N, N), (5, 5), 4, rng)
    heap = 0.62 * worley((N, N), (11, 11), rng) + 0.38 * worley((N, N), (23, 23), rng)
    m = 0.55 * (big / big.std()) * 0.5 + 0.9 * (heap - heap.mean()) / heap.std() * 0.5
    edge = np.quantile(m, 1 - p['cover'])
    core = np.clip((m - edge) / (m.max() - edge), 0, 1)                       # 0 at the rim of a cloud, 1 at its heart
    top = (0.12 + 0.88 * smooth(core, 0, 0.55) ** 0.5) * p['thickness'] * (0.45 + 0.55 * smooth(big / big.std() + 0.5 * core, -0.3, 1.6))
    z = (np.arange(NZ) + 0.5) * DX
    lumps = 0.55 * worley((NZ, N, N), (4, 28, 28), rng) + 0.30 * worley((NZ, N, N), (9, 60, 60), rng) + 0.15 * worley((NZ, N, N), (19, 122, 122), rng)
    lumps = np.clip((lumps - lumps.mean()) / lumps.std() * 0.20 + 0.52, 0, 1)
    d = np.zeros((NZ, N, N), np.float32)
    for k in range(NZ):
        h = z[k] / np.maximum(top, 1)
        dome = np.sqrt(np.clip(1 - h ** 3, 0, 1))                             # rounded tops
        body = np.where(core > 0, core ** 0.35 * dome, 0) * min(1, (z[k] + 8) / 45)
        d[k] = np.clip((body - (1 - lumps[k]) * (0.34 + 0.62 * np.clip(h, 0, 1))) / 0.55, 0, 1)
    d[-1] = 0
    return d, core


# ------------------------------------------------------------------ light in the clouds
def march(d, detail, p, sun, W, light, sky_up, sky_low, haze, clear):
    import numba as nb
    ext, base = p['extinction'], p['base']

    @nb.njit(fastmath=True, inline='always')
    def tri(a, x, y, z):
        nz, ny, nx = a.shape
        if z < 0 or z >= nz - 1:
            return 0.0
        xi, yi, zi = math.floor(x), math.floor(y), int(z)
        fx, fy, fz = x - xi, y - yi, z - zi
        x0, y0 = int(xi) % nx, int(yi) % ny
        x1, y1 = (x0 + 1) % nx, (y0 + 1) % ny
        a0 = (a[zi, y0, x0] * (1 - fx) + a[zi, y0, x1] * fx) * (1 - fy) + (a[zi, y1, x0] * (1 - fx) + a[zi, y1, x1] * fx) * fy
        a1 = (a[zi + 1, y0, x0] * (1 - fx) + a[zi + 1, y0, x1] * fx) * (1 - fy) + (a[zi + 1, y1, x0] * (1 - fx) + a[zi + 1, y1, x1] * fx) * fy
        return a0 * (1 - fz) + a1 * fz

    @nb.njit(fastmath=True, inline='always')
    def wrap(a, x, y, z):
        n = a.shape[0]
        return tri3(a, x % n, y % n, z % n)

    @nb.njit(fastmath=True, inline='always')
    def tri3(a, x, y, z):
        n = a.shape[0]
        xi, yi, zi = int(x), int(y), int(z)
        fx, fy, fz = x - xi, y - yi, z - zi
        x0, y0, z0 = xi % n, yi % n, zi % n
        x1, y1, z1 = (x0 + 1) % n, (y0 + 1) % n, (z0 + 1) % n
        a0 = (a[z0, y0, x0] * (1 - fx) + a[z0, y0, x1] * fx) * (1 - fy) + (a[z0, y1, x0] * (1 - fx) + a[z0, y1, x1] * fx) * fy
        a1 = (a[z1, y0, x0] * (1 - fx) + a[z1, y0, x1] * fx) * (1 - fy) + (a[z1, y1, x0] * (1 - fx) + a[z1, y1, x1] * fx) * fy
        return a0 * (1 - fz) + a1 * fz

    @nb.njit(parallel=True, fastmath=True)
    def depth_to(d, sx, sy, sz):
        """Optical depth from every cell towards a direction."""
        nz, ny, nx = d.shape
        out = np.zeros((nz, ny, nx), np.float32)
        for k in nb.prange(nz):
            for j in range(ny):
                for i in range(nx):
                    t, s = 0.0, 0.0
                    step = 1.0
                    for _ in range(22):
                        t += step * 0.5
                        z = k + sz * t
                        if z >= nz - 1:
                            break
                        s += tri(d, i + sx * t, j + sy * t, z) * step
                        t += step * 0.5
                        step *= 1.17
                    out[k, j, i] = s * DX * ext
        return out

    @nb.njit(fastmath=True, inline='always')
    def hg(c, g):
        return (1 - g * g) / (4 * math.pi * (1 + g * g - 2 * g * c) ** 1.5)

    @nb.njit(parallel=True, fastmath=True)
    def pano(d, det, ts, tu, W, sun, light, up, low, haze, clear):
        H = W // 2
        out = np.empty((H, W, 3), np.float32)
        alpha = np.zeros((H, W), np.float32)
        out[:] = clear
        nz = d.shape[0]
        for r in nb.prange(H // 2 + 1):
            el = (0.5 - (r + 0.5) / H) * math.pi
            if el < 0.012:
                continue
            for q in range(W):
                az = ((q + 0.5) / W - 0.5) * 2 * math.pi
                dx, dy, dz = math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)
                t0, t1 = (base - 2) / dz, (base + nz * DX) / dz
                if t0 > 60000:
                    continue
                t1 = min(t1, t0 + 14000)
                c = dx * sun[0] + dy * sun[1] + dz * sun[2]
                step = max(9.0, t0 * 0.004)
                t = t0 + step * (((q * 0.7548776662 + r * 0.5698402910) % 1.0))
                T, L0, L1, L2, far, wsum = 1.0, 0.0, 0.0, 0.0, 0.0, 0.0
                empty = 0
                while t < t1 and T > 0.004:
                    x, y, z = dx * t / DX, dy * t / DX, (dz * t - base) / DX
                    v = min(1.0, tri(d, x, y, z) * 1.25)
                    if v <= 0.001:
                        empty += 1
                        t += step * (3.0 if empty > 3 else 1.0)
                        continue
                    if empty > 3:
                        t -= step * 2.0
                        empty = 0
                        continue
                    empty, fold = 0, 0.80
                    if t < 14000:                                             # fine edges, only where they can be seen
                        px, py, pz = dx * t, dy * t, dz * t
                        e = 0.42 * wrap(det, px / 7.3 + 40, py / 7.3 + 11, pz / 7.3) + 0.30 * wrap(det, px / 2.9, py / 2.9, pz / 2.9) + 0.18 * wrap(det, px / 1.1 + 17, py / 1.1 + 5, pz / 1.1) + 0.10 * wrap(det, px * 0.45 + 3, py * 0.45, pz * 0.45 + 9)
                        v = max(0.0, (v - (1 - e) * 1.05 * (1 - v * 0.72)) / 0.26)
                        v = min(v, 1.0)
                        fold = 0.82 + 0.30 * (1 - min(1.0, t / 14000)) * min(1.0, max(-1.0, (e - 0.48) * 3.4))   # folds between billows are darker
                    if v > 0.001:
                        a, b = tri(ts, x, y, z) + v * 0.9, tri(tu, x, y, z)
                        s, oe, ox, og = 0.0, 1.0, 1.0, 1.0
                        for _ in range(5):                                    # light that has bounced more reaches deeper and spreads wider
                            s += oe * math.exp(-a * ox) * (0.72 * hg(c, 0.80 * og) + 0.28 * hg(c, -0.18 * og))
                            oe *= 0.52
                            ox *= 0.36
                            og *= 0.55
                        s *= fold * fold * (1 - 0.55 * math.exp(-v * 6.0) * (0.5 - 0.5 * c))
                        k = min(1.0, max(0.0, z / nz * 2.2))
                        amb = (0.22 + 0.78 * math.exp(-b * 0.12)) * fold * 1.2
                        dT = math.exp(-v * ext * step)
                        w = T * (1 - dT)
                        L0 += w * (light[0] * s + (low[0] * (1 - k) + up[0] * k) * amb)
                        L1 += w * (light[1] * s + (low[1] * (1 - k) + up[1] * k) * amb)
                        L2 += w * (light[2] * s + (low[2] * (1 - k) + up[2] * k) * amb)
                        far += w * t
                        wsum += w
                        T *= dT
                    t += step
                if wsum > 0.002:
                    air = math.exp(-far / wsum / haze[3])                     # clouds far away sink into the haze
                    A = wsum
                    for ch, L in ((0, L0), (1, L1), (2, L2)):
                        behind = clear[r, q, ch]
                        out[r, q, ch] = behind * (1 - A) + (L * air + behind * A * (1 - air))
                    alpha[r, q] = A
        return out, alpha

    s = np.array(sun, np.float32)
    ts = depth_to(d, s[0], s[1], s[2])
    tu = depth_to(d, 0.0, 0.0, 1.0)
    out, alpha = pano(d, detail, ts, tu, W, s, np.asarray(light, np.float32), np.asarray(sky_up, np.float32), np.asarray(sky_low, np.float32), np.asarray(haze, np.float32), clear.astype(np.float32))
    return out, alpha, ts


def clear_sky(p, W):
    """Blender's physical sky as a panorama, without the sun's disc."""
    import bpy
    import tempfile
    import sabit_kit as sk
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    w = bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    g = sk.Graph(w.node_tree)
    sky = g.node('ShaderNodeTexSky')
    kinds = [e.identifier for e in sky.bl_rna.properties['sky_type'].enum_items]
    sky.sky_type = next(k for k in ('MULTIPLE_SCATTERING', 'NISHITA') if k in kinds)
    sky.sun_disc = False
    sky.sun_elevation, sky.sun_rotation = math.radians(p['sun_height']), math.radians(p['sun_from'])
    sky.altitude, sky.air_density = 5, p['air']
    for a in ('dust_density', 'aerosol_density'):
        if hasattr(sky, a):
            setattr(sky, a, p['dust'])
    if hasattr(sky, 'ozone_density'):
        sky.ozone_density = 1.2
    w.node_tree.links.new(g.node('ShaderNodeBackground', Color=sky.outputs[0], Strength=0.1).outputs[0], g.node('ShaderNodeOutputWorld').inputs['Surface'])
    c = bpy.data.cameras.new('c')
    o = bpy.data.objects.new('c', c)
    sc.collection.objects.link(o)
    sc.camera = o
    c.type = 'PANO'
    if hasattr(c, 'panorama_type'):
        c.panorama_type = 'EQUIRECTANGULAR'
    else:
        c.cycles.panorama_type = 'EQUIRECTANGULAR'
    o.rotation_euler = (math.pi / 2, 0, 0)
    sk.cycles(4, W, W // 2)
    sc.cycles.use_denoising = False
    sc.view_settings.view_transform = 'Raw'
    sc.view_settings.look = 'None'
    f = os.path.join(tempfile.mkdtemp(), 'sky.exr')
    im = sc.render.image_settings
    im.file_format, im.color_depth = 'OPEN_EXR', '32'
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(f)
    a = np.empty(W * (W // 2) * i.channels, np.float32)
    i.pixels.foreach_get(a)
    return a.reshape(W // 2, W, i.channels)[::-1, :, :3].copy()


def sun_vector(p):
    e, a = math.radians(p['sun_height']), math.radians(p['sun_from'])
    return np.array([math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)])


def irradiance(a):
    """Light from the whole sky on level ground."""
    H, W = a.shape[:2]
    el = (0.5 - (np.arange(H) + 0.5) / H) * np.pi
    w = np.where(el > 0, np.sin(el) * np.cos(el), 0) * (np.pi / H) * (2 * np.pi / W)
    return (a * w[:, None, None]).sum((0, 1))


def make(place, time, W=4096, out=None, grid=None):
    import cv2
    p = json.load(open(os.path.join(HERE, '..', 'stages', place, 'looks.json')))['times'][time]
    sky, cl = p['sky'], p['clouds']
    out = out or os.path.join(HERE, '..', 'stages', place, 'sky')
    os.makedirs(out, exist_ok=True)
    sun = sun_vector(sky)
    clear = clear_sky(sky, W)
    H = W // 2
    el = (0.5 - (np.arange(H) + 0.5) / H) * 90 * 2
    lum = lambda c: float(np.dot(c, (0.2126, 0.7152, 0.0722)))
    clear[el < 0.35] = clear[np.argmin(np.abs(el - 0.4))][None]               # below the horizon: carry the haze down, darker
    fade = np.clip(1 + el / 40, 0.35, 1)
    clear *= np.where(el < 0, fade, 1)[:, None, None]
    down = np.clip(-el / 12, 0, 1)[:, None, None]
    clear = clear * (1 - down) + clear.mean(1, keepdims=True) * down
    sc = sky['sky_light'] / lum(irradiance(clear))
    clear *= sc
    hazed = np.array(sky['haze'], np.float32) * lum(clear[(el > 1) & (el < 6)].mean((0, 1)))
    k = np.exp(-np.maximum(el, 0) / sky['haze_height'])[:, None, None] * sky['haze_mix']
    az = (np.arange(W) + 0.5) / W * 2 * np.pi - np.pi
    e = np.radians(el)
    c = np.cos(e)[:, None] * (np.sin(az) * sun[0] + np.cos(az) * sun[1])[None] + np.sin(e)[:, None] * sun[2]
    toward = 0.55 + 0.9 * np.clip(c, 0, 1) ** 3 * np.exp(np.minimum(el, 0) / 6)[:, None]                               # haze is brightest towards the sun
    clear = clear * (1 - k) + hazed * k * toward[..., None]
    light = np.array(sky['sun_color']) * sky['sun_light']
    d, core = field(cl)
    rng = np.random.default_rng(cl['seed'] + 1)
    det = 0.65 * worley((96, 96, 96), (6, 6, 6), rng) + 0.35 * worley((96, 96, 96), (13, 13, 13), rng)
    det = np.clip((det - det.min()) / (np.quantile(det, 0.98) - det.min()), 0, 1).astype(np.float32)
    up = clear[el > 35].mean((0, 1)) * cl['ambient']
    low = (0.55 * clear[(el > 2) & (el < 25)].mean((0, 1)) + np.array(cl['bounce'])) * cl['ambient'] * 0.8
    pano, alpha, ts = march(d, det, cl, sun, W, light * cl['gain'], up, low, (0, 0, 0, sky['haze_length']), clear)
    pano = pano.astype(np.float32)
    # the sun itself sits behind the haze: a soft glow, not a disc, so nothing is lit twice
    glow = np.exp(-np.degrees(np.arccos(np.clip(c, -1, 1))) / 2.2)[..., None] * light * sky['glow'] * (1 - alpha[..., None] * 0.92) * np.exp(np.minimum(el, 0) / 2.5)[:, None, None]
    pano += glow.astype(np.float32)
    veil = sky.get('veil')                                                 # ash high in the air: the blue goes, the clouds stay as faint shapes
    if veil:
        grey = np.array(veil['color'], np.float32) * lum(pano[(el > 5) & (el < 70)].mean((0, 1)))
        thick = veil['amount'] + (1 - veil['amount']) * 0.8 * np.exp(-np.maximum(el, 0) / 9)[:, None, None]
        pano = (pano * (1 - thick) + grey * thick * (0.86 + 0.5 * toward[..., None] * np.exp(-np.abs(el) / 60)[:, None, None])).astype(np.float32)
    fire = sky.get('fire')                                                 # light from the volcano, on the haze low down and on the clouds above it
    if fire:
        turn = (np.degrees(az) - fire['from'] + 180) % 360 - 180
        low_ = np.exp(-(turn / fire['wide']) ** 2)[None] * np.exp(-np.maximum(el, 0) / fire['high'])[:, None] * np.exp(np.minimum(el, 0) / 6)[:, None]
        pano += (np.array(fire['color'], np.float32) * (low_ * (0.45 + 0.9 * alpha))[..., None]).astype(np.float32)
    name = os.path.join(out, time)
    cv2.imwrite(f'{name}_sky.hdr', pano[..., ::-1])
    view = np.clip(pano / (1 + pano * 0.42) * 1.02, 0, 1) ** (1 / 2.2)
    cv2.imwrite(f'{name}_sky.jpg', (view[..., ::-1] * 255 + 0.5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
    # what reaches the ground, following the slanting light down to it
    from scipy.ndimage import gaussian_filter, shift
    t = np.zeros((N, N), np.float32)
    for q in range(NZ):
        off = (cl['base'] + (q + 0.5) * DX) / sun[2] / DX
        t += shift(d[q], (-sun[1] * off % N, -sun[0] * off % N), order=1, mode='grid-wrap')
    lit = 0.22 + 0.78 * np.exp(-t * DX * cl['extinction'] * 0.22)                    # clouds pass some light on
    lit = gaussian_filter(lit, 1.6, mode='wrap')
    if veil:
        lit = lit * (1 - veil['amount']) + lit.mean() * veil['amount']
    big = cv2.resize(np.pad(lit, 4, mode='wrap'), None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)[8:-8, 8:-8]
    cv2.imwrite(f'{name}_cloud_shadow.png', (np.clip(big[::-1], 0, 1) * 65535 + 0.5).astype(np.uint16))
    col = d.sum(0) * DX
    topm = np.where(d.max(0) > 0.05, (NZ - np.argmax(d[::-1] > 0.05, 0)) / NZ, 0)
    fine = fbm((N, N), (16, 16), 5, rng)
    rgb = np.stack([np.clip(col / cl['thickness'], 0, 1), gaussian_filter(topm, 1, mode='wrap'), np.clip(0.5 + fine / fine.std() * 0.18, 0, 1)], -1)
    cv2.imwrite(f'{name}_cloud_map.png', (rgb[::-1, :, ::-1] * 255 + 0.5).astype(np.uint8))
    e_sky = irradiance(pano)
    info = dict(sun_height=sky['sun_height'], sun_from=sky['sun_from'], sun_color=[round(float(x), 4) for x in np.array(sky['sun_color'])], sun_light=sky['sun_light'],
                sky_light=round(lum(e_sky), 3), sky_color=[round(float(x), 4) for x in e_sky / e_sky.max()], covered=round(float((alpha[(el > 25)] > 0.5).mean()), 3),
                shadow_side_m=SIDE, sunlit=round(float((lit > 0.5).mean()), 3))
    json.dump(info, open(f'{name}_sky.json', 'w'), indent=1)
    if grid:
        np.savez_compressed(grid, d=d.astype(np.float16), dx=DX, base=cl['base'])
    print(time, info, flush=True)


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('place')
    a.add_argument('time')
    a.add_argument('--size', type=int, default=4096)
    a.add_argument('--out')
    a.add_argument('--grid')
    a = a.parse_args()
    make(a.place, a.time, a.size, a.out, a.grid)
