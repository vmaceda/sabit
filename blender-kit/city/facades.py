"""Manila City's walls, shops and shop boards:   SABIT_FRONTS=<renders> SABIT_FONTS=<fonts> python blender-kit/city/facades.py <folder> [0 1 2 3 shops]

Facades: four pictures of 4 x 4 bays (16 x 14 m), each with colour, light, relief and occlusion-roughness-metal. Painted render on
hollow blocks with years of rain on it; the windows are the ones rendered by blender/render_binondo_fronts.py. Shops: 12 fronts and
16 boards on one sheet. All names are invented.                                                         (numpy, scipy, Pillow)
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, zoom

W, H, BW, BH = 2048, 1792, 512, 448
FRONTS = os.environ.get('SABIT_FRONTS', '')
rng = np.random.default_rng(0)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(sx, sy=None, w=W, h=H):
    sy = sy or sx
    k = max(1, int(min(sx, sy) / 3))
    n = gaussian_filter(rng.standard_normal((h // k, w // k)), (sy / k, sx / k), mode='wrap')
    n = zoom(n, (h / n.shape[0], w / n.shape[1]), order=1, mode='grid-wrap', grid_mode=True)
    return n / n.std()


def lin(c):
    return (np.asarray(c, float) / 255) ** 2.2


def hexa(s):
    return lin([int(s[i:i + 2], 16) for i in (1, 3, 5)])


STYLES = [
    dict(wall='#8b9093', under='#6d6b66', frame='#30363a', strip=True, lit=0.5),
    dict(wall='#c4ad86', under='#8f8577', frame='#5b4634', wins=[0, 2, 5, 1, 4, 3, 2], strip=False, lit=0.42),
    dict(wall='#a4604f', under='#857b70', frame='#d8cfbd', wins=[2, 5, 0, 1, 4, 2], strip=False, lit=0.45),
    dict(wall='#789e97', under='#8a867c', frame='#ddd6c6', wins=[1, 6, 2, 5, 0, 4], strip=False, lit=0.4),
]


def window(n):
    a = lin(Image.open(f'{FRONTS}/window_{n:02d}.png').convert('RGB'))
    for _ in range(9):                                            # where two bars cross the render is black: grow the bar over it
        hole = a.max(-1) < 0.0035
        near = np.stack([np.roll(a, q, k) for q, k in ((1, 0), (-1, 0), (1, 1), (-1, 1))])
        best = np.take_along_axis(near, near.max(-1).argmax(0)[None, ..., None], 0)[0]
        a = np.where(hole[..., None], best, a)
    return a


def fit(a, w, h):
    return lin(np.asarray(Image.fromarray((np.clip(a, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)))


def office(w, h, lit):
    """A ribbon of glass: blinds let down to different heights, a ceiling with its lamps behind, desks and cabinets along the sill."""
    y, x = np.mgrid[0:h, 0:w]
    v = y / h
    col = np.full((h, w, 3), 0.0) + hexa('#1c2a31')
    em = np.zeros((h, w, 3))
    tone = hexa(['#dfeaf2', '#f6ead0', '#ffe2b0'][rng.integers(3)])
    if lit:
        room = 0.55 - 0.35 * v
        em += (tone * room[..., None]) * 0.8
        for k in range(3):
            cx = w * (0.2 + 0.3 * k)
            lamp = (np.abs(x - cx - (v - 0.1) * 30) < 22) & (np.abs(v - 0.09) < 0.022)
            em[lamp] = tone * 1.6
    for _ in range(rng.integers(2, 5)):                           # what stands at the window
        bx, bw2, top = rng.uniform(0, w), rng.uniform(14, 60), rng.uniform(0.55, 0.85)
        m = (np.abs(x - bx) < bw2 / 2) & (v > top)
        col[m] = hexa(['#23282b', '#3a3129', '#5f655f'][rng.integers(3)])
        em[m] *= 0.12
    if rng.random() < 0.75:
        down = rng.uniform(0.12, 0.8)
        m = v < down
        slat = 0.75 + 0.25 * np.sin(y * 2 * np.pi / 6)
        c = hexa(['#b9b6a8', '#8f9a9e', '#a59a86'][rng.integers(3)]) * 0.55
        col[m] = (c * slat[..., None])[m]
        em[m] = (em * 0.28 * slat[..., None])[m]
    return col, em


def facade(i):
    s = STYLES[i]
    y, x = np.mgrid[0:H, 0:W]
    # the wall: paint over render, thin where the weather gets at it
    n1, n2, n3 = noise(90), noise(18), noise(2.2)
    col = hexa(s['wall']) * (1 + 0.09 * n1 + 0.05 * n2 + 0.035 * n3)[..., None]
    height = 0.10 * n2 + 0.10 * n3 + 0.15 * noise(5)
    rough = np.full((H, W), 0.86) + 0.03 * n2
    worn = smooth(1.55, 1.75, 0.75 * noise(38) + 0.6 * noise(9) + 0.25 * noise(3))
    under = hexa(s['under']) * (1 + 0.12 * noise(3))[..., None]
    under *= (0.72 + 0.28 * smooth(0, 2.5, np.minimum(13 - np.abs((y % 26) - 13), 26 - np.abs(((x + (y // 26 % 2) * 26) % 52) - 26))))[..., None]
    col = col * (1 - worn[..., None]) + under * worn[..., None]
    height -= 1.6 * worn
    crack = np.abs(noise(30) + 0.35 * noise(7))
    crack = (1 - smooth(0.0, 0.022, crack)) * smooth(0.6, 1.2, noise(120))
    col *= (1 - 0.55 * crack)[..., None]
    height -= 1.2 * crack
    em = np.zeros((H, W, 3))
    metal = np.zeros((H, W))
    ao = np.ones((H, W))
    grime = np.zeros((H, W))
    rust = np.zeros((H, W))
    streak = np.clip(noise(3, 160) * 0.6 + noise(9, 260) * 0.6, 0, 3)
    for r in range(4):
        fy = r * BH
        # slab edge between the floors, the dirt under it
        band = (y >= fy) & (y < fy + 16)
        col[band] *= 0.86
        height[band] += 2.0
        d = y - (fy + 16)
        grime += np.where((d >= 0) & (d < 150), np.exp(-np.clip(d, 0, None) / 46.0) * (0.35 + 0.65 * np.clip(streak, 0, 1.6)), 0) * 0.75
        for c in range(4):
            x0, w = (c * BW + 12, BW - 24) if s['strip'] else (c * BW + 88, 336)
            y0, h = (fy + 92, 274) if s['strip'] else (fy + 84, 282)
            lit = rng.random() < s['lit']
            if s['strip']:
                a, e = office(w, h, lit)
            else:
                k = s['wins'][rng.integers(len(s['wins']))] + (8 if lit else 0)
                a = fit(window(k), w, h)
                if rng.random() < 0.5 and k % 8 not in (4, 6):
                    a = a[:, ::-1]
                lum = a.mean(-1)
                e = a * (smooth(0.10, 0.45, lum) * (0.42 if lit else 0.0))[..., None]
                a = a * 0.92
            box = np.s_[y0:y0 + h, x0:x0 + w]
            vy = np.arange(h)[:, None]
            vx = np.arange(w)[None, :]
            shade = 1 - 0.62 * np.exp(-vy / 26.0) - 0.35 * np.exp(-np.minimum(vx, w - 1 - vx) / 9.0)
            col[box], em[box] = a * np.clip(shade, 0.15, 1)[..., None], e * np.clip(shade, 0.35, 1)[..., None]
            height[box] = 0
            t = 9
            fr = hexa(s['frame'])
            for q in (np.s_[y0 - t:y0, x0 - t:x0 + w + t], np.s_[y0 + h:y0 + h + t, x0 - t:x0 + w + t], np.s_[y0 - t:y0 + h + t, x0 - t:x0], np.s_[y0 - t:y0 + h + t, x0 + w:x0 + w + t]):
                col[q] = fr * (1 + 0.05 * n3[q])[..., None]
                height[q] = 3
                em[q] = 0
            if s['strip']:
                rough[box], metal[box] = 0.09, 0.15
                for k in range(1, 4):
                    mx = x0 + w * k // 4
                    q = np.s_[y0:y0 + h, mx - 4:mx + 4]
                    col[q], em[q], height[q], rough[q], metal[q] = fr, 0, 3, 0.4, 0.7
            else:
                rough[box] = 0.34
                q = np.s_[y0 + h + t:y0 + h + t + 13, x0 - 22:x0 + w + 22]          # sill, and a thin hood over the window
                col[q] = hexa('#b3aa99') * (1 + 0.08 * n3[q])[..., None]
                height[q] = 4.5
                q = np.s_[y0 - t - 14:y0 - t, x0 - 26:x0 + w + 26]
                col[q] = hexa('#aaa294') * (1 + 0.08 * n3[q])[..., None]
                height[q] = 5
            # water off both ends of the sill, and all along under it
            sy = y0 + h + t + (0 if s['strip'] else 13)
            d = y - sy
            along = (x > x0 - 26) & (x < x0 + w + 26) & (d >= 0) & (d < fy + BH - sy)
            ends = np.exp(-((x - x0 + 14) / 11.0) ** 2) + np.exp(-((x - x0 - w - 14) / 11.0) ** 2)
            grime += np.where((d >= 0) & (d < 190), (0.95 * ends * np.exp(-np.clip(d, 0, None) / 90.0)), 0) * (0.6 + 0.4 * np.clip(streak, 0, 1.5))
            grime += np.where(along, np.exp(-np.clip(d, 0, None) / 30.0) * np.clip(streak, 0, 1.5) * 0.5, 0)
            ao -= np.where(along, 0.35 * np.exp(-np.clip(d, 0, None) / 10.0), 0)
            if not s['strip'] and k % 8 not in (4, 5) and rng.random() < 0.5:           # an air conditioner through the wall, dripping rust
                ax, ay, aw, ah = x0 + int(w * rng.uniform(0.05, 0.6)), y0 + h - 62, 104, 70
                q = np.s_[ay:ay + ah, ax:ax + aw]
                yy, xx = np.mgrid[0:ah, 0:aw]
                slats = (yy > 12) & (yy < 58) & (xx > 8) & (xx < aw - 8) & (yy % 6 < 3)
                base = hexa(['#c3bca8', '#a9a797', '#d2cec1'][rng.integers(3)]) * (0.94 + 0.06 * n2[q])[..., None]
                base[slats] *= 0.18
                col[q], em[q], height[q], rough[q], metal[q] = base, 0, 8, 0.55, 0.0
                shadow = np.s_[ay + ah:ay + ah + 26, ax + 4:ax + aw + 10]
                col[shadow] *= np.linspace(0.45, 0.95, col[shadow].shape[0])[:, None, None]
                d2 = y - (ay + ah)
                rust += np.where((d2 >= 0) & (d2 < 160), np.exp(-((x - ax - aw * 0.6) / 9.0) ** 2) * np.exp(-np.clip(d2, 0, None) / 70.0), 0)
            if not s['strip'] and rng.random() < 0.55:           # conduit and a drain pipe between the windows
                px = c * BW + rng.integers(18, 50)
                q = np.s_[fy:fy + BH, px:px + 13]
                col[q] = hexa(['#8d8a82', '#6f5f50', '#b0a894'][rng.integers(3)]) * (0.55 + 0.6 * np.sin(np.linspace(0.3, 2.6, 13)))[None, :, None]
                height[q] = 6 * np.sin(np.linspace(0, np.pi, 13))[None, :]
                rough[q] = 0.6
    glassy = rough < 0.5
    g = np.clip(grime, 0, 1.6) * np.where(glassy, 0.18, 1)
    col *= np.exp(-0.95 * g)[..., None] * (1 - np.clip(g, 0, 1)[..., None] * np.array([0, 0.02, 0.06]))
    ru = np.clip(rust, 0, 1)[..., None] * 0.62 * np.where(glassy, 0.2, 1)[..., None]
    col = col * (1 - ru) + hexa('#6d3b1d') * ru
    hs = gaussian_filter(height, 0.8, mode='wrap')
    gy, gx = np.gradient(hs)
    k = 0.55
    nx, ny = -gx * k, gy * k
    l = 1 / np.sqrt(nx ** 2 + ny ** 2 + 1)
    normal = np.stack([nx * l, ny * l, l], -1) * 0.5 + 0.5
    orm = np.stack([np.clip(ao, 0, 1), np.clip(rough, 0, 1), metal], -1)
    save(col, f'facade{i}_map', True, 80)
    save(em, f'facade{i}_light', True, 74, 2)
    save(orm, f'facade{i}_orm', False, 74, 2)
    save(normal, f'facade{i}_normal', False, 78)


def save(a, name, colour, quality, shrink=1):
    a = np.clip(a, 0, 1)
    im = Image.fromarray(((a ** (1 / 2.2) if colour else a) * 255 + 0.5).astype(np.uint8))
    if shrink > 1:
        im = im.resize((im.width // shrink, im.height // shrink), Image.LANCZOS)
    im.save(f'{sys.argv[1]}/{name}.webp', quality=quality, method=6)


BOARDS = [
    ('TOTOY HARDWARE', 'PAINT  -  TOOLS  -  ROPE', '#f2c21a', '#1a1a1a'), ('CORA STORE', 'COLD DRINKS  -  LOAD  -  RICE', '#c4201c', '#fff4d8'),
    ('THREE STARS BAKERY', 'HOT BREAD FROM 4 AM', '#7a3413', '#ffe3a1'), ('SULIT DRY GOODS', 'CLOTH BY THE YARD', '#1d4f9e', '#ffffff'),
    ('NEW DAY FRUITS', 'SWEET OR YOUR MONEY BACK', '#1f7a3c', '#fff7c4'), ('ORAS WATCH REPAIR', 'BATTERY  -  STRAP  -  KEYS', '#16242c', '#e8d9a8'),
    ('MABINI SCHOOL SUPPLY', 'PHOTOCOPY  -  PRINT  -  I.D.', '#e8e2d0', '#a51d1d'), ('SIKAT PAWNSHOP', 'FAIR PRICE  -  NO QUESTIONS', '#0c2f66', '#ffd84a'),
    ('R & J LAUNDRY', 'WASH  DRY  FOLD', '#d9ecf2', '#175a86'), ('DOY VULCANIZING', 'OPEN 24 HOURS', '#e6e1d4', '#c21f1a'),
    ('LUNA PHARMACY', 'GENERIC MEDICINE', '#eef4ec', '#12753a'), ('BUBOY BARBER', 'HAIRCUT  -  SHAVE', '#f5f0e2', '#20386e'),
    ('ILAW ELECTRICAL', 'BULBS  -  WIRE  -  FANS', '#ffd21f', '#b01414'), ('ANITA EATERY', 'BREAKFAST ALL DAY', '#e2711d', '#fff6df'),
    ('PASIG AQUARIUM', 'FISH  -  TANKS  -  FEED', '#0f6f80', '#e6fff8'), ('KARDO MOTOR PARTS', 'TIRES  -  OIL  -  CHAINS', '#1b1b1b', '#ff8a1c'),
]


def shops():
    """4 x 3 fronts of 512, below them 16 boards of 512 x 128."""
    sheet, glow = np.zeros((2048, 2048, 3)), np.zeros((2048, 2048, 3))
    for k, n in enumerate([2, 4, 6, 7, 9, 10, 11, 1, 12, 13, 14, 15]):
        im = np.asarray(Image.open(f'{FRONTS}/shop_{n:02d}.png').convert('RGB'))
        cell = np.s_[k // 4 * 512:k // 4 * 512 + 512, k % 4 * 512:k % 4 * 512 + 512]
        sheet[cell] = lin(im)
        if n not in (12, 13):                                     # a closed shutter gives no light
            glow[cell] = lin(im) * smooth(0.05, 0.4, lin(im).mean(-1))[..., None] * (0.4 if n in (14, 15) else 1)
    fonts = os.environ['SABIT_FONTS']
    for k, (name, sub, bg, fg) in enumerate(BOARDS):
        im = Image.new('RGB', (1024, 256), bg)
        d = ImageDraw.Draw(im)
        file = f"{fonts}/{'NotoSansTC_900Black.ttf' if k % 3 else 'NotoSerifTC_900Black.ttf'}"
        size = 130
        while d.textlength(name, ImageFont.truetype(file, size)) > 940:
            size -= 4
        d.text((512, 104), name, fg, ImageFont.truetype(file, size), 'mm')
        d.text((512, 208), sub, fg, ImageFont.truetype(f'{fonts}/NotoSansTC_900Black.ttf', 40), 'mm')
        d.rectangle((8, 8, 1015, 247), outline=fg, width=5)
        a = lin(im)
        dirt = 0.5 * noise(3, 60, 1024, 256) + 0.7 * noise(60, 40, 1024, 256)
        a = a * (0.86 - 0.10 * np.clip(dirt, -1, 2))[..., None]
        yy = np.arange(256)[:, None] / 256
        a *= (1 - 0.28 * smooth(0.55, 1, yy) * (0.5 + 0.5 * smooth(0, 1, dirt)))[..., None]
        chips = smooth(2.6, 2.8, noise(5, 5, 1024, 256))[..., None]
        a = a * (1 - chips) + hexa('#6a4a34') * chips
        small = lin(np.asarray(Image.fromarray((np.clip(a, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).resize((512, 128), Image.LANCZOS)))
        y, x = 1536 + k // 4 * 128, k % 4 * 512
        sheet[y:y + 128, x:x + 512] = small
        glow[y:y + 128, x:x + 512] = small * 0.35
    save(sheet, 'shops', True, 84)
    save(glow, 'shops_light', True, 74, 2)


for what in sys.argv[2:] or ['0', '1', '2', '3', 'shops']:
    rng = np.random.default_rng(sum(map(ord, what)))
    shops() if what == 'shops' else facade(int(what))
