"""Puts the shop interiors, the lit signs and the small posters of a mall into one picture (called from make_mall_shops.py)."""
import json
import math
import os

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from make_mall_shops import HERE, NAMES, ROOMS, STYLE

W, H = 2048, 4096
RW, RH, SW, SH, PW, PH = 1024, 432, 1024, 112, 256, 176
FONTS = {
    'serif': 'Caladea-Bold.ttf', 'italic': 'Caladea-BoldItalic.ttf', 'sans': 'Inter-Bold.otf', 'light': 'Inter-Light.otf', 'black': 'Inter-Black.otf', 'cond': 'DejaVuSansCondensed-Bold.ttf', 'dj': 'DejaVuSerif-BoldItalic.ttf', 'thin': 'Inter-Medium.otf',
}
_at = {}


def font(name, size):
    if name not in _at:
        for root, _, files in os.walk('/usr/share/fonts'):
            if FONTS[name] in files:
                _at[name] = os.path.join(root, FONTS[name])
    return ImageFont.truetype(_at[name], size)


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


#          panel, letters, halo, font, tracking, kind of sign
LOOKS = {
    'new': [('#e9e7e2', '#1d2329', '#ffffff', 'light', 12, 'cut'), ('#20242a', '#fff6e6', '#ffd9a0', 'sans', 6, 'halo'), ('#a5683a', '#fff2dc', '#ffcf90', 'serif', 3, 'halo'), ('#1f4f86', '#ffffff', '#a8d4ff', 'black', 4, 'face'), ('#f3efe6', '#b8322a', '#ffffff', 'black', 2, 'face'),
            ('#2f4a3a', '#f6ecd0', '#ffe0a0', 'italic', 2, 'halo'), ('#d8d3c8', '#6a4a30', '#fff4e0', 'serif', 8, 'cut'), ('#161618', '#ff6f91', '#ff6f91', 'thin', 10, 'halo'), ('#f0b83a', '#23201c', '#ffe9b0', 'black', 3, 'face'), ('#7a2a34', '#ffe9d8', '#ffb8a0', 'italic', 3, 'halo')],
    'ocean_park': [('#0e3a56', '#e6f6fb', '#7fd0f0', 'black', 4, 'halo'), ('#0b2c40', '#f0d08a', '#ffd9a0', 'black', 4, 'halo'), ('#125a72', '#f2fbfc', '#a8ecff', 'black', 4, 'halo')],
    'old': [('#b8472a', '#fff0cf', '#ffb070', 'cond', 2, 'box'), ('#f0dfb4', '#7a2c1c', '#ffe9b8', 'dj', 1, 'box'), ('#2b1d14', '#ff7a4a', '#ff5a2a', 'cond', 5, 'neon'), ('#e0a93a', '#3a2114', '#ffe09a', 'black', 1, 'box'), ('#35503f', '#f4e6bb', '#d8ffb0', 'serif', 2, 'box'),
            ('#1c1a22', '#6fe0d0', '#4fd8c8', 'dj', 2, 'neon'), ('#7a4a2a', '#ffe6b8', '#ffc880', 'italic', 2, 'box'), ('#efe6d2', '#22507a', '#ffffff', 'cond', 3, 'box')],
}


def letters(words, f, track, size):
    """A mask of the words, centred, spaced, as large as fits."""
    w, h = size
    s = int(h * 0.62)
    while True:
        ff = font(f, s)
        wide = sum(ff.getlength(c) + track * s / 50 for c in words) - track * s / 50
        if wide < w * 0.86 or s < 14:
            break
        s -= 2
    im = Image.new('L', size, 0)
    d = ImageDraw.Draw(im)
    x = (w - wide) / 2
    a, b = ff.getbbox('H')[1], ff.getbbox('H')[3]
    y = (h - (b - a)) / 2 - a
    for c in words:
        d.text((x, y), c, fill=255, font=ff)
        x += ff.getlength(c) + track * s / 50
    return im, (w - wide) / 2, wide


def mark(k, s):
    """A small shape beside the name. Our own, and plain on purpose."""
    im = Image.new('L', (s * 4, s * 4), 0)
    d = ImageDraw.Draw(im)
    q = s * 4
    if k == 0:
        d.ellipse((q * .1, q * .1, q * .9, q * .9), outline=255, width=q // 9)
    elif k == 1:
        d.polygon([(q * .5, q * .08), (q * .92, q * .9), (q * .08, q * .9)], outline=255, width=q // 10)
    elif k == 2:
        for i in range(3):
            d.rectangle((q * (.12 + .28 * i), q * (.55 - .2 * i), q * (.32 + .28 * i), q * .9), fill=255)
    elif k == 3:
        for i in range(6):
            a = i * math.pi / 3
            x, y = q / 2 + math.cos(a) * q * .27, q / 2 + math.sin(a) * q * .27
            d.ellipse((x - q * .16, y - q * .16, x + q * .16, y + q * .16), fill=255)
    elif k == 4:
        d.arc((q * .1, q * .1, q * .9, q * .9), 200, 20, fill=255, width=q // 8)
        d.ellipse((q * .38, q * .38, q * .62, q * .62), fill=255)
    else:
        d.rounded_rectangle((q * .12, q * .12, q * .88, q * .88), q // 5, outline=255, width=q // 10)
        d.line((q * .3, q * .5, q * .7, q * .5), fill=255, width=q // 10)
    return im.resize((s, s), Image.LANCZOS)


def sign(words, look, k, old):
    panel, ink, halo, f, track, how = look
    size = (SW * 2, SH * 2)
    yy = np.linspace(0, 1, size[1])[:, None, None]
    xx = np.linspace(0, 1, size[0])[None, :, None]
    r = np.random.default_rng(k + 5)
    base = np.array(rgb(panel), float) / 255
    a = np.ones((size[1], size[0], 3)) * base
    if how == 'box':                                                         # lit from inside: brighter towards the tubes
        a = a * (0.72 + 0.34 * np.exp(-((yy - 0.5) / 0.33) ** 2)) * (0.93 + 0.07 * np.cos(xx * 2 * np.pi * 4))
    elif how == 'neon':
        a = a * 0.8
    else:
        a = a * (0.80 + 0.25 * (1 - yy))
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    m, x0, wide = letters(words, f, track, size)
    if x0 > size[1] * 1.3 and k % 3 != 1:
        s = int(size[1] * 0.46)
        m.paste(mark(k % 6, s), (int(x0 - s * 1.45), (size[1] - s) // 2))
    if how == 'neon':
        edge = ImageChops.subtract(m.filter(ImageFilter.MaxFilter(5)), m.filter(ImageFilter.MinFilter(3)))
        m = edge
    glow = {'halo': 0.75, 'neon': 1.0, 'face': 0.35, 'cut': 0.45, 'box': 0.0}[how]
    if glow:
        c = np.asarray(im, float) / 255
        for rad, k2 in ((10, 0.8), (30, 0.7)):
            g = np.asarray(m.filter(ImageFilter.GaussianBlur(rad)), float)[..., None] / 255
            c = 1 - (1 - c) * (1 - np.clip(g * glow * k2, 0, 1) * np.array(rgb(halo)) / 255)
        im = Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8))
    if how in ('halo', 'cut', 'face'):                                       # the letters stand off the panel
        sh = ImageChops.offset(m, 3, 6).filter(ImageFilter.GaussianBlur(4))
        im = Image.composite(Image.new('RGB', size, tuple(int(v * 0.35) for v in rgb(panel))), im, sh.point(lambda v: int(v * 0.45)))
    im.paste(rgb(ink), (0, 0), m)
    d = ImageDraw.Draw(im)
    if how == 'box':
        d.rectangle((0, 0, size[0] - 1, size[1] - 1), outline=(70, 58, 48), width=12)
    else:
        d.line((0, size[1] - 4, size[0], size[1] - 4), fill=tuple(int(v * 0.5) for v in rgb(panel)), width=8)
    if old:                                                                  # dirt in the corners, a dead tube here and there
        g = np.asarray(im, float) / 255
        n = np.asarray(Image.fromarray((r.random((14, 128)) * 255).astype(np.uint8)).resize(size, Image.BICUBIC), float)[..., None] / 255
        g = g * (1 - 0.35 * np.clip(n * 1.8 - 0.9, 0, 1)) * (1 - 0.35 * np.abs(yy * 2 - 1) ** 6)
        if k % 5 == 2 and how == 'box':
            g = g * (1 - 0.6 * np.exp(-((xx - 0.72) / 0.13) ** 4))
        im = Image.fromarray((np.clip(g, 0, 1) * 255).astype(np.uint8))
    return im.resize((SW, SH), Image.LANCZOS)


def ocean(d, k, w, h, mid):
    """Labels of the ocean park: rules, feeding times, and drawings of what swims behind the glass."""
    for y in range(h):
        t = y / h
        d.line((0, y, w, y), fill=(int(12 + 10 * (1 - t)), int(58 + 60 * (1 - t)), int(92 + 70 * (1 - t))))
    pale, sand = (226, 242, 246), (240, 206, 130)

    def swims(x, y, s, c, tall=0.5, way=1):
        d.ellipse((x - s, y - s * tall, x + s, y + s * tall), fill=c)
        d.polygon([(x - way * s * 0.85, y), (x - way * s * 1.5, y - s * tall), (x - way * s * 1.32, y), (x - way * s * 1.5, y + s * tall)], fill=c)
        d.polygon([(x + way * s * 0.2, y - s * tall * 0.9), (x - way * s * 0.35, y - s * tall * 1.5), (x - way * s * 0.45, y - s * tall * 0.8)], fill=c)
        d.ellipse((x + way * s * 0.62 - 5, y - s * tall * 0.3 - 5, x + way * s * 0.62 + 5, y - s * tall * 0.3 + 5), fill=(10, 24, 34))
    if k == 2:
        mid('FEEDING TIMES', 34, 'black', 54, sand)
        mid('10:00   13:30   16:00', 130, 'black', 40, pale)
        swims(w * 0.32, 256, 46, sand), swims(w * 0.58, 276, 30, pale), swims(w * 0.74, 240, 24, pale)
    elif k == 4:
        swims(w * 0.5, 120, 100, sand)
        for q in (-50, 10):
            d.rectangle((w * 0.5 + q, 76, w * 0.5 + q + 20, 164), fill=(40, 52, 60))
        mid('BANDED REEF FISH', h - 104, 'black', 38, pale)
        mid('sleeps in the coral', h - 52, 'sans', 26, pale)
    elif k == 5:
        for q in range(3):
            x, y, s = w * (0.28 + 0.22 * q), 100 + 34 * (q % 2), 46
            d.pieslice((x - s, y - s, x + s, y + s), 180, 360, fill=((236, 170, 214), (170, 206, 250), (250, 196, 150))[q])
            for u in range(-3, 4):
                d.line([(x + u * 12, y), (x + u * 12 + 8, y + 40), (x + u * 12 - 6, y + 84)], fill=pale, width=3)
        mid('MOON JELLY', h - 104, 'black', 40, pale)
        mid('no heart, no bones, no hurry', h - 52, 'sans', 26, pale)
    elif k == 6:
        c = w * 0.5
        d.polygon([(c, 40), (c + 60, 70), (c + 190, 130), (c + 50, 145), (c, 190), (c - 50, 145), (c - 190, 130), (c - 60, 70)], fill=pale)
        d.line((c, 180, c + 20, 236), fill=pale, width=6)
        mid('GIANT RAY', h - 104, 'black', 40, sand)
        mid('wings up to five metres wide', h - 52, 'sans', 26, pale)
    else:
        mid('PLEASE DO NOT', 70, 'black', 52, pale)
        mid('TAP THE GLASS', 140, 'black', 52, sand)
        mid('they feel every knock', 250, 'sans', 30, pale)


def poster(k, place):
    """Eight small ones: exit, stairs, sale, map, and four made of shapes."""
    im = Image.new('RGB', (PW * 2, PH * 2))
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(k * 7 + sum(map(ord, place)))
    w, h = im.size
    pal = [rgb(c) for c in ('#d8432f', '#f0b83a', '#2f6fa8', '#f4ede0', '#2f8a6a', '#22262c')]

    def mid(words, y, f, s, c):
        ff = font(f, s)
        d.text(((w - ff.getlength(words)) / 2, y), words, fill=c, font=ff)
    if k == 0:
        im.paste((8, 92, 52), (0, 0, w, h))
        mid('EXIT', 78, 'black', 150, (235, 255, 240))
        d.polygon([(410, 290), (460, 290), (460, 270), (495, 305), (460, 340), (460, 320), (410, 320)], fill=(235, 255, 240))
    elif k == 1:
        im.paste((150, 14, 14), (0, 0, w, h))
        mid('EXIT', 78, 'black', 150, (255, 226, 214))
    elif place == 'ocean_park' and k != 3:
        ocean(d, k, w, h, mid)
    elif k == 2:
        im.paste(pal[0], (0, 0, w, h))
        mid('SALE', 52, 'black', 165, (255, 250, 238))
        mid('THREE DAYS ONLY', 270, 'sans', 40, (255, 236, 190))
    elif k == 3:
        im.paste((236, 236, 230), (0, 0, w, h))
        mid('YOU ARE HERE', 14, 'sans', 40, (40, 44, 50))
        for i in range(4):
            for j in range(3):
                x, y = 40 + i * 112, 80 + j * 90
                d.rectangle((x, y, x + int(98 - 30 * r.random()), y + 70), fill=pal[int(r.integers(0, 5))] if r.random() < 0.7 else (200, 200, 196))
        d.ellipse((238, 150, 274, 186), fill=(210, 30, 30))
    else:
        c = r.permutation(5)
        im.paste(pal[c[0]], (0, 0, w, h))
        for i in range(5):
            q = pal[c[1 + i % 4]]
            x, y, s = r.integers(0, w), r.integers(40, h), int(r.integers(60, 190))
            if (k + i) % 3 == 0:
                d.ellipse((x - s, y - s, x + s, y + s), fill=q)
            elif (k + i) % 3 == 1:
                d.polygon([(x, y - s), (x + s, y + s), (x - s, y + s)], fill=q)
            else:
                d.rectangle((x - s, y - s // 3, x + s, y + s // 3), fill=q)
        d.rectangle((0, h - 92, w, h), fill=pal[5])                              # a band of its own, or the shapes swallow the words
        mid(['NEW SEASON', 'FRESH DAILY', 'WEEKEND FAIR', 'OPEN TILL NINE'][k - 4], h - 76, 'black', 46, (255, 252, 244))
    return im.resize((PW, PH), Image.LANCZOS)


def sheet(place, rooms):
    name = f'mall_shops_{place}'
    out = os.path.join(HERE, '..', 'textures', name)
    os.makedirs(out, exist_ok=True)
    im = Image.new('RGB', (W, H))
    where = {'rooms': {}, 'signs': {}, 'posters': 8, 'size': [W, H]}
    old = STYLE[place]['old']
    looks = LOOKS.get(place) or LOOKS['old' if old else 'new']
    for i, k in enumerate(ROOMS[place]):
        x, y = i % 2 * RW, i // 2 * RH
        im.paste(Image.open(os.path.join(rooms, f'{place}_{k}.png')).convert('RGB').resize((RW, RH)), (x, y))
        where['rooms'][k] = [x, y, RW, RH]
    extra = {'megamall': ['THE GRAND ATRIUM', 'LEVEL 2'], 'glorietta': ['GARDEN COURT', 'THE ROUND'], 'mall_of_asia': ['BAYWALK', 'GLOBE PLAZA'], 'ali_mall': ['EVENTS ATRIUM', 'PARKING RAMP'], 'bgc': ['CITY BOWL', 'TOWER LOBBY'], 'ocean_park': ['THE GREAT TANK', 'TOUCH POOL']}[place]
    for i, (k, words) in enumerate([*[(k, NAMES[place][k]) for k in ROOMS[place]], ('hall_1', extra[0]), ('hall_2', extra[1])]):
        x, y = i % 2 * SW, 7 * RH + i // 2 * SH
        im.paste(sign(words, looks[(i * (3 if len(looks) > 3 else 1) + len(place)) % len(looks)], i, old), (x, y))
        where['signs'][k] = [x, y, SW, SH]
    for k in range(8):
        im.paste(poster(k, place), (k * PW, 7 * RH + 8 * SH))
    im.save(os.path.join(out, f'{name}_basecolor.jpg'), quality=93, subsampling=0)
    json.dump(where, open(os.path.join(out, f'{name}_map.json'), 'w'), indent=1)
    print(name, 'done')
