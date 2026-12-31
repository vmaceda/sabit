"""Shrinks the finished outfits and blast sheets to what the game loads. Needs Pillow and NumPy.

    python blender-kit/blender/pack_pictures.py outfits vigan      # src/assets/outfits/vigan/<kind>_{base,normal,orm,team}.webp
    python blender-kit/blender/pack_pictures.py blast truck        # src/assets/blast_truck.webp and blast_truck_light.webp
"""
import os
import sys

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KIT, GAME = os.path.join(ROOT, 'blender-kit'), os.path.join(ROOT, 'src', 'assets')
FRAMES, ROWS, CELL = 48, 6, 256


def outfits(place):
    own = place == 'manila'                                         # the first stage: no team map, and names of its own
    maps = os.path.join(KIT, 'characters', 'maps') if own else os.path.join(KIT, 'stages', place, 'characters', 'maps')
    out = GAME if own else os.path.join(GAME, 'outfits', place)
    os.makedirs(out, exist_ok=True)
    for kind in ('enforcer', 'marksman', 'raider'):
        for name, size, q in (('base', 1024, 80), ('normal', 1024, 78), ('orm', 1024, 72), ('team', 512, 72))[:3 if own else 4]:
            im = Image.open(os.path.join(maps, f'{kind}_{name}.webp'))
            im = im.convert('L' if name == 'team' else 'RGB').resize((size, size), Image.BOX)
            if name == 'normal':                                    # averaging shortens them
                a = np.asarray(im).astype(np.float32) / 127.5 - 1
                a /= np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-4)
                im = Image.fromarray(np.clip((a + 1) * 127.5 + 0.5, 0, 255).astype(np.uint8))
            im.save(os.path.join(out, f'{"fighter_" if own else ""}{kind}_{name}.webp'), quality=q, method=6)


def cells(file, size, mode):
    """Picks FRAMES of the sheet's cells and makes each one smaller."""
    im = Image.open(os.path.join(KIT, 'effects', 'flipbooks', file)).convert(mode)
    src = im.width // 8
    last = 8 * (im.height // src) - 1
    out = Image.new(mode, (8 * size, ROWS * size))
    for i in range(FRAMES):
        k = round(i * last / (FRAMES - 1))
        c = im.crop((k % 8 * src, k // 8 * src, k % 8 * src + src, k // 8 * src + src))
        if mode == 'RGBA':                                          # colour weighted by alpha, or edges would darken
            a = np.asarray(c).astype(np.float32)
            a[..., :3] *= a[..., 3:] / 255
            a = np.stack([np.asarray(Image.fromarray(a[..., j]).resize((size, size), Image.BOX)) for j in range(4)], -1)
            a[..., :3] /= np.maximum(a[..., 3:], 1e-3) / 255
            c = Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8), 'RGBA')
        else:
            c = c.resize((size, size), Image.BOX)
        out.paste(c, (i % 8 * size, i // 8 * size))
    return out


def blast(name):
    cells(f'{name}_color_alpha.png', CELL, 'RGBA').save(os.path.join(GAME, f'blast_{name}.webp'), quality=78, method=6)
    n = np.asarray(cells(f'{name}_normal.jpg', CELL // 2, 'RGB'))
    heat = np.asarray(cells(f'{name}_heat.jpg', CELL // 2, 'L'))
    Image.fromarray(np.stack([n[..., 0], n[..., 1], heat], -1)).save(os.path.join(GAME, f'blast_{name}_light.webp'), quality=70, method=6)


if __name__ == '__main__':
    {'outfits': outfits, 'blast': blast}[sys.argv[1]](sys.argv[2])
