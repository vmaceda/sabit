"""Turns finished Voicebox takes into the game's files, and checks them. Run it in blender-kit/handoff/voices:

    uv run --no-project --with numpy --with soundfile --with pyloudnorm python voices.py fetch
    uv run --no-project --with numpy --with soundfile --with pyloudnorm python voices.py check

fetch reads takes.json, {"headshot_0": "<generation id>", ...}, gets each take from Voicebox on this computer, cuts the silence, sets the
loudness and writes public/audio/announcer/<file>. A path to a .wav file works in place of an id. check measures every file on the list.
It cannot hear whether a line sounds good: listen to them all.
"""
import io
import json
import os
import sys
import urllib.request

import numpy as np
import pyloudnorm
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', '..', '..', 'public', 'audio', 'announcer')
BOX = 'http://127.0.0.1:17493/audio/'
RATE, LOUD, PEAK = 48000, -19.7, -3.0            # as the recordings the game has: it raises the voice over the music itself


def loudness(a):
    a = np.tile(a, max(1, int(np.ceil(1.2 * RATE / len(a)))))       # the meter needs a little more than a short call
    return pyloudnorm.Meter(RATE).integrated_loudness(a)


def spoken(a):
    """First and last sample of the voice."""
    n = RATE // 100
    e = np.sqrt(np.convolve(a * a, np.ones(n) / n, 'same'))
    on = np.flatnonzero(e > max(e.max() * 0.02, 1e-4))
    return (on[0], on[-1]) if len(on) else (0, len(a) - 1)


def limit(a):
    """Holds single peaks down without a click."""
    top = 10 ** (PEAK / 20)
    need = np.minimum(1, top / np.maximum(np.abs(a), 1e-9))
    k = RATE // 200
    low = np.lib.stride_tricks.sliding_window_view(np.pad(need, k, constant_values=1), 2 * k + 1).min(1)
    w = np.hanning(2 * k + 1)
    return a * np.minimum(low, np.convolve(np.pad(low, k, mode='edge'), w / w.sum(), 'valid'))


def fetch(lines):
    takes = json.load(open(os.path.join(HERE, 'takes.json')))
    for q in lines:
        t = takes.get(q['id'])
        if not t:
            continue
        a, rate = sf.read(t if os.path.exists(t) else io.BytesIO(urllib.request.urlopen(BOX + t, timeout=60).read()), always_2d=True)
        a = a.mean(1)
        if rate != RATE:
            n = round(len(a) * RATE / rate)
            f = np.fft.rfft(a)
            f = np.concatenate([f, np.zeros(max(0, n // 2 + 1 - len(f)))])[:n // 2 + 1]
            a = np.fft.irfft(f, n) * n / len(a)
        p, r = spoken(a)
        a = a[max(0, p - RATE * 3 // 100):r + RATE * 12 // 100].copy()
        k = RATE // 100
        a[:k] *= np.linspace(0, 1, k)
        a[-4 * k:] *= np.linspace(1, 0, 4 * k)
        for _ in range(3):
            a = limit(a * 10 ** ((LOUD - loudness(a)) / 20))
        sf.write(os.path.join(OUT, q['file']), a, RATE, format='OGG', subtype='OPUS')
        print('wrote', q['file'], f'{len(a) / RATE:.2f} s')


def check(lines):
    bad = 0
    for q in lines:
        path, wrong = os.path.join(OUT, q['file']), []
        if not os.path.exists(path):
            wrong = ['missing']
        else:
            a, rate = sf.read(path, always_2d=True)
            if rate != RATE or a.shape[1] != 1:
                wrong.append(f'{rate} Hz, {a.shape[1]} channels')
            a = a[:, 0]
            p, r = spoken(a)
            s, l, top = len(a) / RATE, loudness(a), 20 * np.log10(np.abs(a).max() + 1e-9)
            if s > q['most_seconds'] + 0.15:
                wrong.append(f'{s:.1f} s, at most {q["most_seconds"]} s')
            if s < 0.35 + 0.035 * len(q['text']) * 0.6:
                wrong.append(f'only {s:.1f} s: words are missing?')
            if abs(l - LOUD) > 1.5:
                wrong.append(f'{l:.1f} LUFS, should be {LOUD}')
            if top > -0.8:
                wrong.append(f'peak {top:.1f} dB')
            if p > 0.12 * RATE:
                wrong.append(f'starts {p / RATE:.2f} s late')
            if len(a) - r > 0.4 * RATE:
                wrong.append('long silence at the end')
        bad += bool(wrong)
        print('FAIL' if wrong else 'PASS', q['file'], '; '.join(wrong))
    print(f'{len(lines) - bad} passed, {bad} failed')
    return bad


if __name__ == '__main__':
    todo = json.load(open(os.path.join(HERE, 'lines.json')))
    if sys.argv[1:] == ['fetch']:
        fetch(todo)
    elif sys.argv[1:] == ['check']:
        sys.exit(bool(check(todo)))
    else:
        sys.exit(__doc__)
