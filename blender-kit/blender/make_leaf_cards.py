"""Draws textures/leaf_cards_fine: a spray of twigs with many small leaves, as a rain tree or a fig has them, cut out on clear ground.

    python make_leaf_cards.py
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'textures', 'leaf_cards_fine')
N = 2048


def main():
    g = np.random.default_rng(11)
    im = Image.new('RGBA', (N, N), (58, 74, 30, 0))
    d = ImageDraw.Draw(im)
    todo = []

    def leaf(x, y, a, size, tone):
        todo.append((g.random() + tone, x, y, a, size))

    def twig(x, y, a, long, deep):
        steps = max(5, int(long / 30))
        for k in range(steps):
            nx, ny = x + math.cos(a) * long / steps, y - math.sin(a) * long / steps
            d.line((x, y, nx, ny), fill=(78, 62, 40, 255), width=max(4, 16 - 5 * deep - k // 4))
            x, y = nx, ny
            a += g.uniform(-0.16, 0.16)
            if (deep == 0 and k % 3 == 1) or (deep == 1 and k % 5 == 2):
                twig(x, y, a + (1 if (k // 3) % 2 else -1) * g.uniform(0.5, 1.0), long * g.uniform(0.34, 0.50) * (1.1 - 0.5 * k / steps), deep + 1)
            if deep or k > steps / 2:
                for s in (-1, 1):
                    leaf(x, y, a + s * g.uniform(0.5, 1.15), g.uniform(44, 74), k / steps * 0.6)
        leaf(x, y, a, 70, 1)
    for a in (1.57, 1.0, 2.14, 0.45, 2.7):
        twig(N / 2, N * 0.90, a + g.uniform(-0.08, 0.08), N * (0.70 if a == 1.57 else 0.60), 0)
    for tone, x, y, a, size in sorted(todo):
        size *= 1.0
        c, s = math.cos(a), -math.sin(a)
        wide = size * g.uniform(0.17, 0.23)
        out = [(t, wide * math.sin(math.pi * t ** 0.8) * e) for e, T in ((1, np.linspace(0, 1, 9)), (-1, np.linspace(1, 0, 9))) for t in T]
        P = [(x + c * t * size - s * w, y + s * t * size + c * w) for t, w in out]
        v = 0.34 + 0.58 * min(1.4, tone) + g.uniform(-0.08, 0.08)
        hue = np.array((168, 186, 108)) * v + np.array((26, 10, 0)) * (g.random() > 0.93)
        col = tuple(int(min(255, q)) for q in hue) + (255,)
        d.polygon(P, fill=col)
        half = P[:9] + [(x + c * size, y + s * size)]
        d.polygon(half, fill=tuple(int(q * 0.86) for q in col[:3]) + (255,))
        d.line((x, y, x + c * size * 0.92, y + s * size * 0.92), fill=tuple(int(min(255, q * 1.25)) for q in col[:3]) + (255,), width=3)
    a = im.getchannel('A')
    rgb = im.convert('RGB')
    for r in (3, 7, 15, 31):                                                 # the colour runs on past the edges, so no light seam shows
        m = a.filter(ImageFilter.GaussianBlur(r))
        pre = Image.composite(rgb, Image.new('RGB', im.size), a).filter(ImageFilter.GaussianBlur(r))
        k = np.asarray(m, np.float32)[..., None] / 255
        fill = np.where(k > 0.02, np.asarray(pre, np.float32) / np.maximum(k, 0.02), np.asarray(rgb, np.float32))
        keep = np.asarray(a, np.float32)[..., None] / 255
        rgb = Image.fromarray(np.clip(np.asarray(rgb, np.float32) * keep + fill * (1 - keep), 0, 255).astype('uint8'))
    im = Image.merge('RGBA', (*rgb.split(), a)).resize((1024, 1024), Image.LANCZOS)
    os.makedirs(OUT, exist_ok=True)
    im.save(os.path.join(OUT, 'leaf_cards_fine_basecolor.png'))
    print('leaf_cards_fine', round(float((np.asarray(a) > 120).mean()), 2), np.asarray(im)[np.asarray(im)[..., 3] > 120].mean(0).round())


if __name__ == '__main__':
    main()
