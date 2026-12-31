"""Texture sets for the Treetops stage: the bark of the giants and the smooth skin of the strangler fig.

    python blender/generate_treetops_textures.py textures [set ...]        # needs numpy, scipy, pillow

Both run upwards along y and tile both ways. The planks, thatch and weave of the decks come from generate_wild_textures.py.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from generate_textures import F, N, blur, hexc, mix, ramp, save, smooth, spectral, warp  # noqa: E402
from generate_wild_textures import ZERO, cells, per, tile  # noqa: E402


def bark_giant(out):
    """Old lauan: long plates that split and overlap, deep cracks between them, a breath of moss in the cracks."""
    tile(3.0)
    d, i = cells(901, 150, 7.0, wobble=0.035)
    e = d[..., 1] - d[..., 0]                                                  # 0 on the border of two plates
    fine = spectral(902, 1.4, 12, 1000, (1, 14))
    e = e + (fine - 0.5) * 0.22 + (spectral(903, 1.9, 4, 200, (1, 4)) - 0.5) * 0.25
    plate = smooth(0.02, 0.62, e)
    p = per(i, 904, 150)
    broad = spectral(905, 2.4, 1, 10)
    split = smooth(0.62, 0.9, spectral(906, 1.7, 8, 500, (1, 18)))             # small cracks along the plates
    flake = spectral(907, 1.8, 10, 400, (1, 3))
    h = 0.62 * plate + 0.16 * p[..., 0] * plate + 0.10 * fine + 0.06 * flake - 0.16 * split * plate + 0.05 * broad
    h = (h - h.min()) / (h.max() - h.min())
    c = ramp(h, (0.0, '#3a3027'), (0.22, '#574839'), (0.5, '#7a6651'), (0.75, '#968069'), (1.0, '#b09c86'))
    c = c * (0.84 + 0.32 * p[..., 1:2]) * (0.9 + 0.2 * fine[..., None])
    grey = smooth(0.45, 0.75, spectral(908, 2.0, 2, 60)) * plate
    c = mix(c, hexc('#8b857a') * (0.8 + 0.3 * flake[..., None]), 0.38 * grey)
    moss = smooth(0.50, 0.74, spectral(909, 2.0, 2, 90) * 0.7 + 0.3 * (1 - h)) * smooth(0.75, 0.35, h)
    c = mix(c, hexc('#4b5a2c') * (0.7 + 0.6 * spectral(910, 1.2, 60, 1000)[..., None]), 0.12 * moss)
    rough = 0.93 - 0.12 * h + 0.03 * moss
    save(out, 'bark_giant', h * 0.032, c, rough, ZERO, 'Bark of an old lauan: long split plates, deep cracks, moss in the hollows. Runs up along y.')


def balete_root(out):
    """Fig skin: smooth, grey, finely wrinkled across, in long sinews that run together."""
    tile(2.0)
    s = spectral(921, 2.0, 2, 40, (1, 9))
    s = warp(s, spectral(922, 2.6, 1, 6), ZERO + 0.5, 0.10)
    sinew = 1 - np.abs(2 * ((s * 5.0) % 1) - 1)                                # rounded cords, narrow furrows
    sinew = np.sqrt(np.clip(blur(sinew.astype(F), 3), 0, 1))
    wrinkle = spectral(923, 1.4, 30, 700, (9, 1))
    pore = smooth(0.80, 0.93, spectral(924, 0.8, 60, 700, (3, 1)))
    broad, stain = spectral(925, 2.4, 1, 12), spectral(926, 2.0, 2, 80, (1, 4))
    h = 0.70 * sinew + 0.10 * wrinkle + 0.12 * broad - 0.05 * pore
    h = (h - h.min()) / (h.max() - h.min())
    c = ramp(h, (0.0, '#2f281f'), (0.3, '#5b4e40'), (0.65, '#857662'), (1.0, '#a79b86'))
    c = c * (0.86 + 0.26 * stain[..., None]) * (0.94 + 0.12 * wrinkle[..., None]) * (1 - 0.25 * pore[..., None])
    pale = smooth(0.55, 0.78, spectral(927, 2.1, 2, 50))
    c = mix(c, hexc('#aaa694') * (0.85 + 0.2 * wrinkle[..., None]), 0.14 * pale)
    green = smooth(0.52, 0.76, spectral(928, 2.1, 2, 60))
    c = mix(c, hexc('#5d6440') * (0.7 + 0.5 * wrinkle[..., None]), 0.34 * green * (1 - h * 0.6))
    save(out, 'balete_root', h * 0.03, c, 0.86 - 0.14 * h, ZERO, 'Skin of a strangler fig: grey sinews that run together, fine wrinkles across. Runs up along y.')


SETS = dict(bark_giant=bark_giant, balete_root=balete_root)

if __name__ == '__main__':
    for name in sys.argv[2:] or SETS:
        SETS[name](sys.argv[1])
        print(name, flush=True)
