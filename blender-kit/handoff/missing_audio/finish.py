"""Turns finished takes into the game's files, lists them for the game, and checks them. Run it in blender-kit/handoff/missing_audio:

    uv run --no-project --with numpy --with soundfile --with pyloudnorm python finish.py make
    uv run --no-project --with numpy --with soundfile --with pyloudnorm python finish.py check

Voices: takes.json, {"stadium/sharks_0": "<Voicebox generation id or path to a .wav>", ...}. The takes have to be dry.
Sounds: wav/<key>_1.wav, wav/<key>_2.wav and so on.
make does whatever is there and can be run again at any time. It cannot hear whether something sounds good: listen to it all.
"""
import io
import json
import os
import re
import sys
import urllib.request

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'voices'), os.path.join(HERE, '..', 'voices', 'arena')]
from arena import TAIL, VOICES as HALL, resample  # noqa: E402
from voices import BOX, LOUD, RATE, limit, loudness, spoken  # noqa: E402

AUDIO = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'public', 'audio'))
WAV = os.path.join(HERE, 'wav')


def load(path, other=None):
    return json.load(open(path, encoding='utf8')) if os.path.exists(path) or other is None else other


def listed(folder, key, value):
    path = os.path.join(AUDIO, *folder.split('/'), 'manifest.json')
    m = load(path)
    if m.get(key) != value:
        m[key] = value
        with open(path, 'w', encoding='utf8', newline='\n') as f:
            f.write(json.dumps(m, indent=2, ensure_ascii=False) + '\n')


def read(src):
    a, rate = sf.read(src, always_2d=True)
    return a if rate == RATE else np.stack([resample(c, round(len(c) * RATE / rate)) for c in a.T], 1)


def write(path, a, kind):
    channels = 1 if a.ndim == 1 else a.shape[1]
    with sf.SoundFile(path, 'w', RATE, channels, format='OGG', subtype=kind) as f:
        for i in range(0, len(a), RATE // 4):           # the encoder can crash on one long piece
            f.write(a[i:i + RATE // 4])


def voice(q, take):
    a = read(take if os.path.exists(take) else os.path.join(HERE, take) if take.endswith('.wav') else io.BytesIO(urllib.request.urlopen(BOX + take, timeout=60).read())).mean(1)
    p, r = spoken(a)
    a = a[max(0, p - RATE // 50):r + RATE // 10].copy()
    if len(a) / RATE > q['most_seconds'] + 0.15:
        print('TOO LONG', q['id'], f'{len(a) / RATE:.1f} s, at most {q["most_seconds"]} s')
    k = RATE // 200
    a[:k] *= np.linspace(0, 1, k)
    who = q['id'].split('/')[0]
    if who in HALL:
        a = HALL[who](a)[:len(a) + int(TAIL * RATE)]
        k = RATE // 4
    a[-k:] *= np.linspace(1, 0, k)
    for _ in range(3):
        a = limit(a * 10 ** ((LOUD - loudness(a)) / 20))
    write(os.path.join(AUDIO, *q['folder'].split('/'), q['file']), a, 'OPUS')
    listed(q['folder'], q['id'].split('/')[1], q['file'])


def sound(q, path):
    a = read(path)
    if q['loop']:
        a = a[:, :2] if a.shape[1] > 1 else np.repeat(a, 2, 1)
        k = RATE if len(a) > 4 * RATE else len(a) // 4
        # The end is laid over the start, so that it joins without a seam.
        t = np.linspace(0, np.pi / 2, k)[:, None]
        a = np.concatenate([a[:k] * np.sin(t) + a[-k:] * np.cos(t), a[k:-k]])
        a = a * 10 ** ((-20 - 20 * np.log10(np.sqrt((a ** 2).mean()) + 1e-9)) / 20)
        return a * min(1, 0.7 / np.abs(a).max())
    a = a.mean(1)
    on = np.flatnonzero(np.abs(a) > np.abs(a).max() * 0.02)
    a = a[max(0, on[0] - RATE // 1000):].copy()
    k = min(len(a) // 4, RATE // 100)
    a[-k:] *= np.linspace(1, 0, k)
    return a * 0.707 / np.abs(a).max()


def files(q):
    """The takes of one sound that are in the wav folder, in order."""
    found = [(int(m[1]), f) for f in (os.listdir(WAV) if os.path.isdir(WAV) else []) if (m := re.fullmatch(re.escape(q['key']) + r'_(\d+)\.wav', f))]
    return [f for _, f in sorted(found)]


def make(lines, sounds):
    takes = load(os.path.join(HERE, 'takes.json'), {})
    for q in lines:
        if takes.get(q['id']):
            voice(q, takes[q['id']])
            print('wrote', q['folder'] + '/' + q['file'])
    for q in sounds:
        names = []
        for f in files(q):
            names.append(f[:-4] + '.ogg')
            write(os.path.join(AUDIO, 'sfx', names[-1]), sound(q, os.path.join(WAV, f)), 'VORBIS')
            print('wrote sfx/' + names[-1])
        if names:
            listed('sfx', q['key'], names)


def check(lines, sounds):
    bad = 0
    takes = load(os.path.join(HERE, 'takes.json'), {})

    def say(name, wrong):
        nonlocal bad
        bad += bool(wrong)
        print('FAIL' if wrong else 'PASS', name, '; '.join(wrong))

    for q in lines:
        path, wrong = os.path.join(AUDIO, *q['folder'].split('/'), q['file']), []
        key = q['id'].split('/')[1]
        if not takes.get(q['id']):
            wrong = ['no take yet']
        elif not os.path.exists(path) or load(os.path.join(AUDIO, *q['folder'].split('/'), 'manifest.json')).get(key) != q['file']:
            wrong = ['missing: run make']
        else:
            a, rate = sf.read(path, always_2d=True)
            a, echo = a[:, 0], TAIL if q['id'].split('/')[0] in HALL else 0
            s, loud, top = len(a) / rate, loudness(a), 20 * np.log10(np.abs(a).max() + 1e-9)
            if s > q['most_seconds'] + echo + 0.2:
                wrong.append(f'{s:.1f} s, at most {q["most_seconds"] + echo:.1f} s')
            if s < echo + 0.2 + 0.03 * len(q['text']):
                wrong.append(f'only {s:.1f} s: words are missing?')
            if abs(loud - LOUD) > 1.5:
                wrong.append(f'{loud:.1f} LUFS, should be {LOUD}')
            if top > -0.8:
                wrong.append(f'peak {top:.1f} dB')
        say(q['id'], wrong)
    have = load(os.path.join(AUDIO, 'sfx', 'manifest.json'))
    for q in sounds:
        names, wrong = have.get(q['key'], []), []
        if len(names) < q['takes']:
            wrong.append(f'{len(names)} of {q["takes"]} takes')
        for f in names:
            path = os.path.join(AUDIO, 'sfx', f)
            if not os.path.exists(path):
                wrong.append(f'{f} is not there')
                continue
            a, rate = sf.read(path, always_2d=True)
            s, top = len(a) / rate, np.abs(a).max()
            low, high = (0.75, 1.3) if q['loop'] else (0.6, 1.4)
            if not low * q['seconds'] <= s <= high * q['seconds']:
                wrong.append(f'{f}: {s:.2f} s, should be about {q["seconds"]} s')
            if top < 0.1 or top > 0.99:
                wrong.append(f'{f}: peak {20 * np.log10(top + 1e-9):.1f} dB')
            level = np.sqrt(np.convolve((a ** 2).mean(1), np.ones(rate // 50) / (rate // 50), 'valid'))
            if q['loop']:
                if level.min() < np.median(level) * 0.03:
                    wrong.append(f'{f}: a hole in the loop')
                if abs(a[0] - a[-1]).max() > 0.03 + 6 * np.sqrt((np.diff(a, axis=0) ** 2).mean()):
                    wrong.append(f'{f}: clicks where it starts again')
            elif np.argmax(level > level.max() * 0.03) > 0.06 * rate:
                wrong.append(f'{f}: starts late')
        say(q['key'], wrong)
    n = len(lines) + len(sounds)
    print(f'{n - bad} passed, {bad} failed')
    return bad


if __name__ == '__main__':
    todo = load(os.path.join(HERE, 'voices.json')), load(os.path.join(HERE, 'sounds.json'))['sounds']
    if sys.argv[1:] == ['make']:
        make(*todo)
    elif sys.argv[1:] == ['check']:
        sys.exit(bool(check(*todo)))
    else:
        sys.exit(__doc__)
