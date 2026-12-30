"""SABIT colour grades as 32-point .cube tables. They go on the finished picture: AgX output in, screen colours out.

    python grade.py write intramuros                      # sky/<time>.cube for every time of day in looks.json
    python grade.py apply intramuros late_gold in.png out.png

Needs numpy; apply also needs pillow. For the browser, load the table as a 3D texture and sample it after tone mapping.
"""
import json
import os
import sys

import numpy as np

STAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'stages')
LUMA = np.array([0.2126, 0.7152, 0.0722])


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def grade(c, g):
    """c: colours 0 to 1 in the last axis."""
    p = 0.42
    c = c + (g['contrast'] - 1) * (c - p) * 4 * c * (1 - c) / (4 * p * (1 - p))        # steeper in the middle, ends stay put
    y = c @ LUMA
    hi, lo = smooth(y, 0.38, 0.95)[..., None], 1 - smooth(y, 0.0, 0.50)[..., None]
    tone = 1 + (np.array(g['highlights']) - 1) * hi + (np.array(g['shadows']) - 1) * lo
    vivid = smooth(c.max(-1) - c.min(-1), 0.35, 0.75)[..., None] * 0.6                 # leave strong colours alone: teams, pick-ups
    c = c * (tone + (1 - tone) * vivid)
    y = (c @ LUMA)[..., None]
    return np.clip(y + (c - y) * g['saturation'], 0, 1)


def table(g, n=32):
    a = np.linspace(0, 1, n)
    b, gr, r = np.meshgrid(a, a, a, indexing='ij')
    return grade(np.stack([r, gr, b], -1), g)                                          # [blue][green][red]


def write(place):
    looks = json.load(open(os.path.join(STAGES, place, 'looks.json')))
    for time, p in looks['times'].items():
        t = table(p['grade'])
        f = os.path.join(STAGES, place, 'sky', f'{time}.cube')
        with open(f, 'w') as o:
            o.write(f'TITLE "SABIT {place} {time}"\nLUT_3D_SIZE 32\nDOMAIN_MIN 0.0 0.0 0.0\nDOMAIN_MAX 1.0 1.0 1.0\n')
            o.write('\n'.join(' '.join(f'{v:.6f}' for v in c) for c in t.reshape(-1, 3)) + '\n')
        print(f)


def read(path):
    v = [l.split() for l in open(path) if l[:1].isdigit()]
    n = round(len(v) ** (1 / 3))
    return np.array(v, np.float32).reshape(n, n, n, 3)


def through(img, t):
    """img: float 0 to 1. Straight-line lookup between the eight nearest points, as a graphics card does it."""
    n = len(t)
    x = np.clip(img, 0, 1) * (n - 1)
    i = np.minimum(x.astype(int), n - 2)
    f = x - i
    out = 0
    for k in range(8):
        d = np.array([k & 1, k >> 1 & 1, k >> 2 & 1])
        w = np.prod(np.where(d, f, 1 - f), -1, keepdims=True)
        j = i + d
        out = out + w * t[j[..., 2], j[..., 1], j[..., 0]]
    return out


def apply(place, time, src, dst):
    from PIL import Image
    a = np.asarray(Image.open(src).convert('RGB'), np.float32) / 255
    a = through(a, read(os.path.join(STAGES, place, 'sky', f'{time}.cube')))
    Image.fromarray((a * 255 + 0.5).astype(np.uint8)).save(dst, quality=95)


if __name__ == '__main__':
    {'write': write, 'apply': apply}[sys.argv[1]](*sys.argv[2:])
