"""Dirt that is laid over finished walls and streets:   python blender-kit/city/grime.py <folder>      (numpy, scipy, Pillow)

One 4 x 4 sheet of 512-pixel cells. Colour is a factor on what lies beneath (128 = leave as it is), alpha how much of it counts.
Row 1 damp and moss rising from the ground, row 2 rain running down from above, row 3 stains on the street, row 4 patches of moss and
soot, tyre marks, a dried puddle, oil. Every cell fades out before its edge.
"""
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

N = 512
rng = np.random.default_rng(12)
Y, X = np.mgrid[0:N, 0:N] / (N - 1)                              # y runs down


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(*scales, tall=1.0):
    out = np.zeros((N, N))
    for k, s in enumerate(scales):
        g = gaussian_filter(rng.standard_normal((N, N)), (s * tall, s), mode='wrap')
        out += g / g.std() * 0.62 ** k
    return out / out.std()


side = step(0, 0.22, X) * step(0, 0.22, 1 - X)
disc = 1 - step(0.55, 1.0, np.hypot(X - 0.5, Y - 0.5) * 2)
sheet = np.zeros((4 * N, 4 * N, 4))


def put(k, colour, alpha):
    r, c = divmod(k, 4)
    cell = np.s_[r * N:r * N + N, c * N:c * N + N]
    sheet[cell][..., :3] = np.clip(colour, 0, 1)
    sheet[cell][..., 3] = np.clip(alpha, 0, 1)


def tint(rgb):
    return np.zeros((N, N, 3)) + np.array(rgb)


for k in range(4):
    reach = 0.62 + 0.13 * noise(60, 18) + 0.05 * noise(6)
    up = 1 - Y
    damp = (1 - step(reach * 0.55, reach, up)) * (0.55 + 0.45 * step(-0.6, 0.9, noise(40, 12, 4)))
    tide = np.exp(-((up - reach * 0.82) / 0.018) ** 2) * 0.35
    a = np.clip(damp * (0.45 + 0.4 * (1 - up / 0.9)) + tide * 0.5, 0, 0.85) * side
    green = (step(0.35, 1.3, noise(26, 7, 2) + 1.1 - up * 4.2) * [1, 0.6, 0.35, 0.8][k])[..., None]
    grain = (1 + 0.10 * noise(1.4, 4))[..., None]
    col = (tint([0.27, 0.24, 0.20]) * (1 - green) + tint([0.17, 0.22, 0.09]) * green) * grain
    put(k, col, a)
for k in range(4):
    run = np.zeros((N, N))
    for _ in range(rng.integers(16, 26)):
        cx, w, l = rng.uniform(0.12, 0.88), rng.uniform(0.004, 0.022), rng.uniform(0.25, 0.95)
        wob = 0.006 * noise(30, 9)
        run = np.maximum(run, np.exp(-((X + wob - cx) / w) ** 2) * (1 - step(l * 0.35, l, Y)) * rng.uniform(0.35, 1))
    band = (1 - step(0.02, 0.35, Y)) * (0.6 + 0.4 * step(-0.5, 0.8, noise(24, 6, tall=3)))
    a = np.clip(0.75 * run * (0.75 + 0.25 * noise(4, tall=6)) + 0.42 * band, 0, 0.8) * side * step(0, 0.02, Y) * step(0, 0.15, 1 - Y)
    col = tint([[0.22, 0.20, 0.17], [0.20, 0.21, 0.15], [0.30, 0.20, 0.12], [0.20, 0.19, 0.18]][k])
    put(4 + k, col, a)
for k in range(4):
    n = noise(70, 26, 9, 3)
    a = disc * step(-0.5, 1.6, n) * 0.62
    col = tint([[0.26, 0.22, 0.17], [0.33, 0.27, 0.19], [0.22, 0.21, 0.19], [0.30, 0.25, 0.19]][k]) * (1 + 0.08 * noise(1.5))[..., None]
    put(8 + k, col, a)
put(12, tint([0.17, 0.23, 0.08]) * (1 + 0.25 * noise(2.2, 6))[..., None], disc * step(0.1, 0.9, noise(34, 9, 3)) * 0.8)
tyre = sum(np.exp(-((X + 0.01 * noise(80) - c) / 0.035) ** 4) for c in (0.3, 0.7))
put(13, tint([0.16, 0.15, 0.14]), np.clip(tyre * (0.55 + 0.35 * noise(3, 12, tall=4)), 0, 0.6) * step(0, 0.25, Y) * step(0, 0.25, 1 - Y) * step(0, 0.1, X) * step(0, 0.1, 1 - X))
edge = noise(50, 16, 5) * 0.12 + np.hypot(X - 0.5, Y - 0.5) * 2
put(14, tint([0.34, 0.29, 0.22]), np.clip((1 - step(0.55, 0.75, edge)) * 0.35 + np.exp(-((edge - 0.66) / 0.03) ** 2) * 0.5, 0, 0.7) * disc ** 0.3)
spots = step(1.0, 1.7, noise(20, 6)) * 0.8 + step(1.9, 2.1, noise(5)) * 0.7
put(15, tint([0.10, 0.09, 0.09]), np.clip(spots, 0, 0.85) * disc)

im = Image.fromarray((sheet * 255 + 0.5).astype(np.uint8), 'RGBA')
im.save(f'{sys.argv[1]}/grime.webp', quality=78, method=6, alpha_quality=80)
if len(sys.argv) > 2:                                             # on a pale wall, to look at
    t = sheet[..., :3] * 2 * 0.62 * sheet[..., 3:] + 0.62 * (1 - sheet[..., 3:])
    Image.fromarray((t * 255).astype(np.uint8)).resize((1024, 1024)).save(sys.argv[2])
