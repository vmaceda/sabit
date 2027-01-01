"""Turns finished Voicebox takes into the two arena announcers, and checks them. Run it in blender-kit/handoff/voices/arena:

    uv run --no-project --with numpy --with soundfile --with pyloudnorm python arena.py make titan
    uv run --no-project --with numpy --with soundfile --with pyloudnorm python arena.py check titan

make reads takes_<voice>.json, {"headshot_0": "<generation id or path to a .wav>", ...}. It adds the size of the voice (deeper copies under
the titan, a doubled machine edge on the siren, and the echo of a big hall), sets the loudness and writes public/audio/announcer/<voice>/,
with its manifest.json. The takes themselves have to be dry. It cannot hear whether a line sounds good: listen to them all.
"""
import io
import json
import os
import sys
import urllib.request

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from voices import BOX, LOUD, OUT, RATE, limit, loudness, spoken  # noqa: E402

TAIL = 0.75                       # seconds of echo after the last word


def resample(a, n):
    f = np.fft.rfft(a)
    f = np.concatenate([f, np.zeros(max(0, n // 2 + 1 - len(f)))])[:n // 2 + 1]
    return np.fft.irfft(f, n) * n / len(a)


def band(a, low, high):
    f = np.fft.rfftfreq(len(a), 1 / RATE)
    return np.fft.irfft(np.fft.rfft(a) / np.sqrt(1 + (low / np.maximum(f, 1e-3)) ** 4) / np.sqrt(1 + (f / high) ** 4), len(a))


def stretch(a, k, n=2048, hop=512):
    """k times as long at the same pitch."""
    w = np.hanning(n + 1)[:-1]
    x = np.concatenate([np.zeros(n), a, np.zeros(2 * n)])
    at = np.arange(0, len(x) - n - hop - 1, hop / k)
    bins = 2 * np.pi * hop * np.arange(n // 2 + 1) / n
    phase, out = None, np.zeros(len(at) * hop + n)
    for i, p in enumerate(at.astype(int)):
        one, two = np.fft.rfft(w * x[p:p + n]), np.fft.rfft(w * x[p + hop:p + hop + n])
        if phase is None:
            phase = np.angle(one)
        out[i * hop:i * hop + n] += w * np.fft.irfft(np.abs(one) * np.exp(1j * phase), n)
        turn = np.angle(two) - np.angle(one) - bins
        phase = phase + bins + turn - 2 * np.pi * np.round(turn / (2 * np.pi))
    out /= 1.5
    start = int(n * k)
    return out[start:start + int(len(a) * k)]


def shift(a, semitones):
    k = 2 ** (semitones / 12)
    b = resample(stretch(a, k), len(a))
    return b


def hall(a, wet, size, seed=7):
    r = np.random.default_rng(seed)
    n = int(RATE * size)
    t = np.arange(n) / RATE
    ir = r.normal(size=n) * np.exp(-6.9 * t / size) * np.minimum(1, t / 0.02)
    for ms, g in ((23, 9), (41, 7), (67, 5)):        # first walls
        ir[RATE * ms // 1000] += g
    ir = band(ir, 260, 4200)
    ir /= np.sqrt((ir ** 2).sum())
    m = len(a) + n
    echo = np.fft.irfft(np.fft.rfft(a, 2 * m) * np.fft.rfft(ir, 2 * m))[:m]
    return np.pad(a, (0, n)) + wet * echo


def titan(a):
    a = band(a, 45, 12000)
    big = a + 0.8 * shift(a, -4) + 0.65 * band(shift(a, -12), 35, 900)
    big /= np.abs(big).max()
    return hall(np.tanh(big * 1.7), 0.3, 1.1)


def siren(a):
    a = band(a, 90, 14000)
    d = int(RATE * 0.011)
    edge = np.concatenate([np.zeros(d), shift(a, -0.14)[:-d]])
    under = band(shift(a, -12), 60, 1200)
    cold = a + 0.55 * edge + 0.22 * under
    cold /= np.abs(cold).max()
    return hall(np.tanh(cold * 1.25), 0.24, 0.9)


VOICES = {'titan': titan, 'siren': siren}


def make(voice, lines):
    takes = json.load(open(os.path.join(HERE, f'takes_{voice}.json')))
    out = os.path.join(OUT, voice)
    os.makedirs(out, exist_ok=True)
    manifest = {}
    for q in lines:
        t = takes.get(q['id'])
        if not t:
            continue
        a, rate = sf.read(t if os.path.exists(t) else io.BytesIO(urllib.request.urlopen(BOX + t, timeout=60).read()), always_2d=True)
        a = a.mean(1)
        if rate != RATE:
            a = resample(a, round(len(a) * RATE / rate))
        p, r = spoken(a)
        a = a[max(0, p - RATE // 100):r + RATE * 8 // 100].copy()
        said = len(a) / RATE
        if said > q['most_seconds'] + 0.15:
            print('TOO LONG', q['id'], f'{said:.1f} s, at most {q["most_seconds"]} s')
        fade = RATE // 200
        a[:fade] *= np.linspace(0, 1, fade)
        a = VOICES[voice](a)[:len(a) + int(TAIL * RATE)]
        fade = RATE // 4
        a[-fade:] *= np.linspace(1, 0, fade) ** 2
        for _ in range(3):
            a = limit(a * 10 ** ((LOUD - loudness(a)) / 20))
        sf.write(os.path.join(out, q['file']), a, RATE, format='OGG', subtype='OPUS')
        manifest[q['id']] = q['file']
        print('wrote', voice, q['file'], f'{len(a) / RATE:.2f} s')
    json.dump(manifest, open(os.path.join(out, 'manifest.json'), 'w'), indent=1)


def check(voice, lines):
    out, bad = os.path.join(OUT, voice), 0
    path = os.path.join(out, 'manifest.json')
    manifest = json.load(open(path)) if os.path.exists(path) else {}
    for q in lines:
        path, wrong = os.path.join(out, q['file']), []
        if manifest.get(q['id']) != q['file'] or not os.path.exists(path):
            wrong = ['missing']
        else:
            a, rate = sf.read(path, always_2d=True)
            if rate != RATE or a.shape[1] != 1:
                wrong.append(f'{rate} Hz, {a.shape[1]} channels')
            a = a[:, 0]
            s, l, top = len(a) / RATE, loudness(a), 20 * np.log10(np.abs(a).max() + 1e-9)
            if s > q['most_seconds'] + TAIL + 0.2:
                wrong.append(f'{s:.1f} s with the echo, at most {q["most_seconds"] + TAIL:.1f} s')
            if s < TAIL + 0.2 + 0.02 * len(q['text']):
                wrong.append(f'only {s:.1f} s: words are missing?')
            if abs(l - LOUD) > 1.5:
                wrong.append(f'{l:.1f} LUFS, should be {LOUD}')
            if top > -0.8:
                wrong.append(f'peak {top:.1f} dB')
            if spoken(a)[0] > 0.12 * RATE:
                wrong.append('starts late')
        bad += bool(wrong)
        print('FAIL' if wrong else 'PASS', voice, q['file'], '; '.join(wrong))
    print(f'{voice}: {len(lines) - bad} passed, {bad} failed')
    return bad


if __name__ == '__main__':
    todo = json.load(open(os.path.join(HERE, 'lines.json')))
    if len(sys.argv) != 3 or sys.argv[1] not in ('make', 'check') or sys.argv[2] not in VOICES:
        sys.exit(__doc__)
    if sys.argv[1] == 'make':
        make(sys.argv[2], todo)
    else:
        sys.exit(bool(check(sys.argv[2], todo)))
