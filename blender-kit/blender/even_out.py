"""Takes the large blotches out of a tiling texture, so it does not show its repeat. What is smaller than a hand stays.

    python even_out.py scorched_plaster 0.95 ash_dusted_yero 0.8 lava_rock 0.6 volcanic_ash 0.7

Only the base colour changes. The soot and rust taken out here come back as vertex colours, where the model has a reason for them.
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))


def wide(a, times):
    """A soft blur that runs round the edges; what remains varies at most `times` times per tile."""
    for axis in (0, 1):
        f = np.fft.fftfreq(a.shape[axis]) * a.shape[axis]
        k = np.exp(-(f / times) ** 2)
        a = np.fft.ifft(np.fft.fft(a, axis=axis) * (k[:, None] if axis == 0 else k), axis=axis).real
    return a


def even(name, most):
    path = os.path.join(HERE, '..', 'textures', name, f'{name}_basecolor.jpg')
    a = np.asarray(Image.open(path).convert('RGB'), np.float32) / 255
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    hue = lin / np.maximum(lin.sum(-1, keepdims=True), 1e-4)                    # patches of another colour, such as rust, thin out where they crowd
    mean = hue.mean((0, 1))
    odd = np.abs(hue - mean).sum(-1)
    crowd = wide(odd, 7.0)
    keep = np.clip(np.quantile(crowd, 0.35) / np.maximum(crowd, 1e-4), 0, 1)[..., None]
    light = lin.sum(-1, keepdims=True)
    lin = lin * keep + (mean * light) * (1 - keep)
    for times in (3.0, 7.0, 12.0):                                              # brightness, from the largest patches down
        y = lin.mean(-1)
        w = np.maximum(wide(y, times), 0.004)
        lin = lin * ((y.mean() / w) ** most)[..., None]
    lin = np.clip(lin, 0, 1)
    out = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    Image.fromarray((out * 255 + 0.5).astype(np.uint8)).save(path, quality=93, subsampling=0)
    print(name, 'mean', lin.mean((0, 1)).round(3), 'patches now', round(float(wide(lin.mean(-1), 7.0).std() / lin.mean()), 3))


if __name__ == '__main__':
    for n, k in zip(sys.argv[1::2], sys.argv[2::2]):
        even(n, float(k))
