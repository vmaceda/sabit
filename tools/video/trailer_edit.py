"""The AAA trailer: tight cut, curated non-repeating announcer, dynamic mix, and < -1.0 dBTP limiting."""
import numpy as np, subprocess, soundfile as sf, pyloudnorm as pyln, json, os, sys
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import maximum_filter1d, uniform_filter1d, minimum_filter1d
from scipy.signal import butter, sosfilt

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(os.environ.get('OUT', HERE + '/out'))
DRAFT = 'draft' in sys.argv
FPS = int(os.environ.get('FPS', 30))
SR = 48000
W, H = (640, 360) if DRAFT else (int(os.environ.get('W', 1920)), int(os.environ.get('H', 1080)))
MUS = HERE + '/../../public/audio/'
P = json.load(open(os.environ.get('CUT', HERE + '/trailer.json')))   # CUT=trailer_5min.json (full path): the five-minute cut

plan = []
for s in P['sections']:
    t = s['at']
    bar = s['bar']
    for c, a, b, *cap in s['cut']:
        i = round(t * FPS)
        t += b * bar
        plan.append([c, a, i, round(t * FPS) - i, cap])
plan[0][2] = 0
for a, b in zip(plan, plan[1:]):
    a[3] = b[2] - a[2]
total = plan[-1][2] + plan[-1][3]
print('seconds', total / FPS, 'shots', len(plan))

os.makedirs('cut', exist_ok=True)
jobs = []
for i, (c, s, a, n, cap) in enumerate(plan):
    d = n / FPS
    if c == 'BLACK':
        inp = ['-f', 'lavfi', '-i', f'color=black:s={W}x{H}:r={FPS}:d={d+1}']
        f = '[0:v]null'
    else:
        have = len(json.load(open(c + '.json')))
        if s * FPS + n > have + 2:
            print('SHORT', i, c, 'needs', round(s * FPS + n), 'has', have)
        inp = ['-i', c + '.mp4']
        f = f'[0:v]trim=start_frame={round(s*FPS)},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=3,scale={W}:{H}'
    fx = P.get('fade', {}).get(str(i))
    if fx:
        f += f',fade=t={fx[0]}:st={0 if fx[0]=="in" else d-fx[1]}:d={fx[1]}:c={fx[2] if len(fx)>2 else "black"}'
    f += '[v0]'
    last = 'v0'
    for k, (name, st, dur) in enumerate([cap[j:j + 3] for j in range(0, len(cap), 3)]):
        inp += ['-loop', '1', '-framerate', str(FPS), '-t', str(d + 1), '-i', f'cap/{name}.png']
        en = min(st + dur, d + 9 if st + dur >= d - .05 else 99)
        low = name not in P['centre']
        f += f";[{k+1}:v]scale={W}:{H},format=rgba,fade=t=in:st={st}:d=0.14:alpha=1,fade=t=out:st={en-.18}:d=0.18:alpha=1[c{k}];[{last}][c{k}]overlay=x='{f'-90*pow(max(0,1-(t-{st})/0.25),3)' if low else 0}':y=0:enable='between(t,{st},{en})'[v{k+1}]"
        last = f'v{k+1}'
    jobs.append(['ffmpeg', '-y', '-v', 'error', *inp, '-filter_complex', f, '-map', f'[{last}]', '-frames:v', str(n), '-r', str(FPS), '-c:v', 'libx264', '-crf', '16', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', f'cut/{i:03d}.mp4'])

with ThreadPoolExecutor(2) as ex:
    for j, r in zip(jobs, ex.map(lambda j: subprocess.run(j, capture_output=True, text=True), jobs)):
        if r.returncode:
            print(j[-1], r.stderr[-500:])
            raise SystemExit(1)

# ------------------------------------------------------------------ sound
N = int(total / FPS * SR)
game = np.zeros((N, 2))
mute_intro = set(P.get('mute_intro', []))


def clip(c, s, n):
    x, _ = sf.read(c + '.wav', always_2d=True)
    clock = np.array([0] + json.load(open(c + '.json')))
    f = (np.arange(int(n / FPS * SR)) / SR + s) * FPS
    at = np.interp(f, np.arange(len(clock)), clock) * SR
    i = np.clip(at, 0, len(x) - 2)
    j = i.astype(int)
    w = (i - j)[:, None]
    y = x[j] * (1 - w) + x[j + 1] * w
    y[at >= len(x) - 2] = 0
    return y


for i, (c, s, a, n, cap) in enumerate(plan):
    if c == 'BLACK':
        continue
    m = min(n + 10, len(json.load(open(c + '.json'))) - round(s * FPS))
    x = clip(c, s, max(1, m))
    L = int(n / FPS * SR)
    k = int(.012 * SR)
    x[:k] *= np.linspace(0, 1, k)[:, None]
    if len(x) > L:
        x[L:] *= (np.linspace(1, 0, len(x) - L) ** 2)[:, None]
    # Suppress random match-start/first-blood commentator chatter on flyover/parkour/animal clips
    if c in mute_intro:
        x = sosfilt(butter(2, [300, 3200], 'bandstop', fs=SR, output='sos'), x, axis=0)
    x *= P.get('gain', {}).get(c, 1)
    o = round(a / FPS * SR)
    x = x[:N - o]
    game[o:o + len(x)] += x

M = pyln.Meter(SR)
game *= 10 ** ((-17 - M.integrated_loudness(game)) / 20)

music = np.zeros((N, 2))
for m in P['music']:
    x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', MUS + m['file'], '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout, np.float32).reshape(-1, 2).astype(float)
    x = x * 10 ** ((-19 - M.integrated_loudness(x)) / 20)
    a, z = m['from'], m['to']
    o = int(a * SR)
    s_at = max(0, int((a + m['shift']) * SR))
    e_at = min(len(x), int((z + m['shift']) * SR))
    y = x[s_at:e_at].copy()
    u = int(m.get('in', .02) * SR)
    v = int(m.get('out', .6) * SR)
    if len(y) > u:
        y[:u] *= np.linspace(0, 1, u)[:, None]
    if len(y) > v:
        y[-v:] *= (np.linspace(1, 0, v) ** 1.5)[:, None]
    y = y[:N - o]
    music[o:o + len(y)] += y

T = np.arange(N) / SR
vol = np.interp(T, *zip(*P['volume']))
music *= vol[:, None]

rng = np.random.default_rng(4)
extra = np.zeros((N, 2))


def put(at, y, g):
    o = int(at * SR)
    y = y if y.ndim == 2 else np.stack([y, y], 1)
    if o < 0:
        y = y[-o:]
        o = 0
    y = y[:N - o]
    extra[o:o + len(y)] += y * g


def boom(d=2.6):
    t = np.arange(int(d * SR)) / SR
    f = 34 + 70 * np.exp(-t * 9)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.7)
    n = sosfilt(butter(2, 420, 'low', fs=SR, output='sos'), rng.standard_normal(len(t))) * np.exp(-t * 5)
    return np.tanh(1.8 * (y + n * .9)) * .8


def riser(d=3):
    t = np.arange(int(d * SR)) / SR
    k = t / d
    n = rng.standard_normal((len(t), 2))
    lo = sosfilt(butter(2, [300, 1200], 'band', fs=SR, output='sos'), n, 0)
    hi = sosfilt(butter(2, [1800, 7000], 'band', fs=SR, output='sos'), n, 0)
    f = 90 * 2 ** (k * 2.5)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR)[:, None] * .25
    return (lo * (1 - k)[:, None] + hi * k[:, None] * .8 + s) * (k ** 2.2)[:, None] * .5


def whoosh(d=0.45):
    t = np.arange(int(d * SR)) / SR
    env = np.sin(np.pi * t / d) ** 1.6
    n = rng.standard_normal((len(t), 2))
    sw = sosfilt(butter(2, [450, 3200], 'band', fs=SR, output='sos'), n, 0)
    return sw * env[:, None] * 0.45


def beat():
    t = np.arange(int(.5 * SR)) / SR
    th = lambda t0, g: np.where(t > t0, np.sin(2 * np.pi * (52 * (t - t0) + 6 * (1 - np.exp(-(t - t0) * 30)))) * np.exp(-np.maximum(0, t - t0) * 16), 0) * g
    return th(0, 1) + th(.2, .7)


for a in P['boom']:
    put(a, boom(), .6)
for a, d in P['riser']:
    put(a - d, riser(d), .36)
for a in P.get('whoosh', []):
    put(a - 0.18, whoosh(), .55)
for a, z, e in P['heart']:
    for h in np.arange(a, z, e):
        put(h, beat(), .65)

# Curated non-repeating announcer voiceovers (with music ducking)
voice = np.zeros((N, 2))
for v in P.get('voice', []):
    vp = MUS + v['file']
    if os.path.exists(vp):
        vx, vsr = sf.read(vp, always_2d=True)
        if vx.shape[1] == 1:
            vx = np.repeat(vx, 2, axis=1)
        vx = vx * 10 ** ((-14 - M.integrated_loudness(vx)) / 20) * v.get('gain', 1.0)
        o = int(v['at'] * SR)
        vx = vx[:N - o]
        voice[o:o + len(vx)] += vx

# Duck music under both heavy SFX and curated voiceovers
h = 480
e_g = np.sqrt((game[:N // h * h].reshape(-1, h, 2) ** 2).mean((1, 2)))
e_v = np.sqrt((voice[:N // h * h].reshape(-1, h, 2) ** 2).mean((1, 2)))
e_g = uniform_filter1d(maximum_filter1d(e_g, 25), 25)
e_v = uniform_filter1d(maximum_filter1d(e_v, 35), 35)
duck = 1 / (1 + np.clip(e_g / .12, 0, 3) * .35 + np.clip(e_v / .04, 0, 4) * .55)
music *= np.interp(np.arange(N), np.arange(len(duck)) * h, duck)[:, None]

mix = game + music + extra + voice
f = int(.5 * SR)
mix[-f:] *= np.linspace(1, 0, f)[:, None]
# Limiter below -1.2 dBFS (-1.0 dBTP safe after AAC)
for _ in range(3):
    mix *= 10 ** ((-14 - M.integrated_loudness(mix)) / 20)
    pk = np.abs(mix).max(1)
    gr = np.minimum(1, .78 / np.maximum(pk, 1e-9))
    mix *= uniform_filter1d(minimum_filter1d(gr, 481), 241)[:, None]
mix = np.clip(mix, -.80, .80)
print('LUFS %.1f peak %.2f' % (M.integrated_loudness(mix), np.abs(mix).max()))
sf.write('mix.wav', mix, SR, subtype='PCM_24')
for k, x in dict(game=game, music=music, effects=extra + voice).items():
    sf.write(f'stem_{k}.flac', np.clip(x, -1, 1), SR)
open('list.txt', 'w').write(''.join(f"file 'cut/{i:03d}.mp4'\n" for i in range(len(plan))))
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-i', 'list.txt', '-i', 'mix.wav', '-c:v', 'libx264', '-crf', '28' if DRAFT else os.environ.get('CRF', '21'), '-preset', 'veryfast' if DRAFT else 'medium', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '320k', '-movflags', '+faststart', '-shortest', 'draft.mp4' if DRAFT else 'sabit_trailer.mp4'], check=True)
