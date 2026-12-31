"""Pictures and contact sheets of a stage whose module is sabit_<place>.py: blocks, props, the look at both times of day.

    python stage_sheets.py abo blocks DIR [names]     # one picture per block, by name if given; several can run side by side
    python stage_sheets.py abo props DIR [names]
    python stage_sheets.py abo look DIR [time[:view]] # renders/<time>_<view>.jpg and three close-ups in DIR
    python stage_sheets.py abo sheets DIR             # module_sheet.jpg, prop_sheet.jpg, environment_sheet.jpg from those
    python stage_sheets.py abo blend                  # <place>.blend

SHEET in the module says what to call things and where the close-ups are.
"""
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SAMPLES = int(os.environ.get('SAMPLES', 20))


def setting(place):
    global P, PLACE, STAGE, BRIEF, PLAN, LOOKS
    PLACE, STAGE = place, os.path.join(HERE, '..', 'stages', place)
    BRIEF, PLAN, LOOKS = (json.load(open(os.path.join(STAGE, f))) for f in ('brief.json', 'blockout/modules.json', 'looks.json'))
    P = importlib.import_module(f'sabit_{place}')


def own():
    """What the place builds itself. Jeepneys and tricycles are the game's."""
    return [i for i in BRIEF['props'] + BRIEF['vehicles'] if i['name'] in P.PROPS]


def shot(path, at, to, lens, width, height):
    import bpy
    from mathutils import Vector
    import sabit_kit as sk
    sk.cycles(samples=SAMPLES, width=width, height=height)
    sc = bpy.context.scene
    if 'THREADS' in os.environ:
        sc.render.threads_mode, sc.render.threads = 'FIXED', int(os.environ['THREADS'])
    c = bpy.data.cameras.new('Sheet')
    c.lens, c.clip_end = lens, 30000
    o = bpy.data.objects.new('Sheet', c)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(o)
    sc.camera = o
    sc.render.image_settings.file_format, sc.render.image_settings.quality = 'JPEG', 93
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(o)


def studio():
    """Even grey daylight, the same for every card."""
    import bpy
    sc = bpy.context.scene
    w = bpy.data.worlds.new('Studio')
    sc.world = w
    w.use_nodes = True
    b = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    b.inputs[0].default_value, b.inputs[1].default_value = (0.80, 0.83, 0.88, 1), 0.85
    s = bpy.data.lights.new('Studio', 'SUN')
    s.energy, s.angle, s.color = 3.0, 0.06, (1, 0.95, 0.88)
    o = bpy.data.objects.new('Studio', s)
    o.rotation_euler = (0.75, 0.12, -0.75)
    sc.collection.objects.link(o)
    sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = 'AgX', 'AgX - Medium High Contrast', 0.1


def blocks(folder, names):
    import sabit_divisoria as sd
    import sabit_stage as ss
    for m in PLAN['modules']:
        n = m['name']
        if names and n not in names:
            continue
        sd._clear_scene()
        edge = m['role'] == 'edge'
        r = P.block(m, n, props=not edge, floor=not edge)
        wide = m['size'][0] > 40
        p = ss.person()
        p.location = (-16, 2, 0) if wide else (0, -5.8, 0) if edge else (-2.2, 0, 0)
        studio()
        at, to = {'edge': ((-14, -30, 13), (0, 0, 4)), 'edge-corner': ((-12, -16, 11), (0, 0, 4))}.get(n, ((-42, -48, 34), (0, 0, 6)) if wide else ((-30, -34, 26), (0, 0, 2.5)))
        shot(os.path.join(folder, f'{n}.jpg'), at, to, 35, 1200 if wide else 600, 560)
        json.dump(dict(triangles=int(r['triangles'])), open(os.path.join(folder, f'{n}.json'), 'w'))
        print('SHEET', n, r['triangles'], flush=True)


def props(folder, names):
    import bpy
    import numpy as np
    import sabit_divisoria as sd
    for i in own():
        n = i['name']
        if names and n not in names:
            continue
        sd._clear_scene()
        r = P.prop(n)
        bpy.context.view_layer.update()
        v = np.concatenate([[o.matrix_world @ q.co for q in o.data.vertices] for o in r.children_recursive if o.type == 'MESH'])
        lo, hi = v.min(0), v.max(0)
        bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, min(0, float(lo[2])) if i['use'] == 'hanging or plant' and lo[2] < -0.3 else 0))
        f = bpy.data.materials.new('Floor')
        f.use_nodes = True
        next(q for q in f.node_tree.nodes if q.type == 'BSDF_PRINCIPLED').inputs[0].default_value = (0.42, 0.42, 0.43, 1)
        bpy.context.object.data.materials.append(f)
        studio()
        mid, d = (lo + hi) / 2, max(*(hi - lo), 0.8)
        d = d * (1.2 if d > 5 else 1.75) + 0.45
        shot(os.path.join(folder, f'{n}.jpg'), tuple(mid + np.array((-0.72, -0.80, 0.42)) * d), tuple(mid), 42, 760, 560)
        size = [round(float(q), 2) for q in ((hi - lo)[0], (hi - lo)[2], (hi - lo)[1])]
        json.dump(dict(triangles=int(r['triangles']), size=size, want=i['size_m_w_h_d'], most=i['max_triangles']), open(os.path.join(folder, f'{n}.json'), 'w'))
        print('SHEET', n, size, i['size_m_w_h_d'], r['triangles'], i['max_triangles'], flush=True)


def look(folder, only):
    import bpy
    import sabit_divisoria as sd
    import sabit_intramuros as si
    import sabit_look as sl
    import sabit_stage as ss
    sd._clear_scene()
    si.PLAIN_FAR = 'gain' in P.SHEET
    placed = []
    for n, x, y in P.SHEET['layout']:
        m = ss.module(PLAN, n)
        P.block(m, n).location = (x, y, 0)
        placed.append((m, x, y))
    if hasattr(P, 'horizon'):
        far = getattr(P, P.MODEL)()
        P.horizon(far, 0)
        full = {(x, y) for _, x, y in placed} | {(-16, 0), (16, 0)}                    # open ground where no block stands
        reach = 2 if 'gain' in P.SHEET else 6                                          # the horizon starts 80 m out: open sea, hills or streets
        for i in range(-reach - (reach < 6), reach + (reach < 6)):
            for j in range(-reach, reach + 1):
                x, z = i * 32 + 16, j * 32
                if (x, -z) not in full:
                    v = [(x + a, P.SHEET.get('ground_y', 0), z + b) for a, b in ((-16, -16), (-16, 16), (16, 16), (16, -16))]
                    far.add(P.GROUND, v, [(0, 1, 2, 3)], uv=[(p[0] / 3, p[2] / 3) for p in v], tint=P.SHEET.get('ground_tint', (1, 1, 1)))
        far.objects('Far')
    os.makedirs(os.path.join(STAGE, 'renders'), exist_ok=True)
    want, _, one = (only or '').partition(':')
    for time, t in LOOKS['times'].items():
        if want and time != want:
            continue
        sl.look(PLACE, time)
        bpy.context.scene.view_settings.exposure += P.SHEET.get('gain', {}).get(time, 0)
        h = bpy.data.objects.get('SABIT Look Horizon')
        if h and hasattr(P, 'horizon'):
            h.hide_render = True
        bright = t.get('lamps', 0)
        for m, x, y in placed if bright else ():
            for q in P.lights(m):
                l = bpy.data.lights.new('Lamp', 'POINT')
                l.color, l.energy, l.shadow_soft_size = q['color'], 7 * q['power'] * bright, 0.25
                o = bpy.data.objects.new('Lamp', l)
                o.location = (x + q['x'], y - q['z'], q['y'])
                bpy.context.scene.collection.objects.link(o)
        for view, (at, to, lens) in P.SHEET['views'].items():
            if not one or one == view:
                shot(os.path.join(STAGE, 'renders', f'{time}_{view}.jpg'), at, to, lens, 1600, 900)
                print('SHEET', time, view, flush=True)
        if time == P.SHEET['close_time'] and (not one or one == 'close'):
            for q, (_, at, to, lens) in enumerate(P.SHEET['close']):
                shot(os.path.join(folder, f'close_{q}.jpg'), at, to, lens, 900, 600)
        for o in [o for o in bpy.data.objects if o.name.startswith('Lamp')]:
            bpy.data.objects.remove(o)


def sheets(folder):
    from PIL import Image, ImageDraw, ImageFont, ImageOps

    def font(size, bold=False):
        n = '-Bold' if bold else '-Regular'
        for p in (f'/usr/share/fonts/truetype/liberation/LiberationSans{n}.ttf', r'C:\Windows\Fonts\arialbd.ttf' if bold else r'C:\Windows\Fonts\arial.ttf'):
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
        return ImageFont.load_default(size)
    dark, grey = (30, 32, 36), (82, 85, 90)

    def page(title, under):
        im = Image.new('RGB', (3840, 2160), (226, 226, 227))
        d = ImageDraw.Draw(im)
        d.text((88, 44), title, fill=dark, font=font(80, True))
        d.text((92, 142), under, fill=grey, font=font(32))
        return im, d

    def card(im, d, box, path, name, facts, bar=None):
        x, y, w, h = box
        d.rounded_rectangle((x, y, x + w, y + h), 14, fill=(240, 240, 241), outline=(204, 204, 206), width=2)
        if bar:
            d.rectangle((x + 14, y + 4, x + w - 14, y + 11), fill=bar)
        im.paste(ImageOps.fit(Image.open(path).convert('RGB'), (w - 24, h - 96), Image.LANCZOS), (x + 12, y + 54))
        size = 25
        while d.textlength(name, font=font(size, True)) > w - 36:
            size -= 1
        d.text((x + 18, y + 18), name, fill=dark, font=font(size, True))
        d.text((x + 18, y + h - 34), facts, fill=grey, font=font(21))
    S, have = P.SHEET, lambda n: os.path.exists(os.path.join(folder, n + '.jpg'))
    facts = lambda n: json.load(open(os.path.join(folder, n + '.json')))
    if all(have(m['name']) for m in PLAN['modules']):
        im, d = page(f"{S['title']}: FINISHED BLOCKS", 'Every block on the 32 m grid, all from the same angle. The figure is 1.8 m tall.')
        x, y, w, h = 88, 212, 589, 602
        for m in PLAN['modules']:
            k = 2 if m['size'][0] > 40 else 1
            if x + k * w + (k - 1) * 26 > 3760:
                x, y = 88, y + h + 26
            card(im, d, (x, y, k * w + (k - 1) * 26, h), os.path.join(folder, m['name'] + '.jpg'), f"{m['name']}: {m.get('title', '')}", f"{m['size'][0]} x {m['size'][1]} m, {len(m['hooks'])} hooks, {facts(m['name'])['triangles'] / 1000:.1f}k triangles")
            x += k * (w + 26)
        im.save(os.path.join(STAGE, 'module_sheet.jpg'), quality=93, subsampling=0)
    items = own()
    if all(have(i['name']) for i in items):
        im, d = page(f"{S['title']}: PROPS AND VEHICLES", 'Sizes in metres: width x height x depth.')
        color = {'cover, solid': (62, 108, 152), 'breaks': (194, 118, 42), 'can explode': (184, 52, 46), 'hanging or plant': (68, 128, 66)}
        x = 2000
        for k, c in color.items():
            d.rectangle((x, 150, x + 34, 170), fill=c)
            d.text((x + 46, 142), k.capitalize(), fill=grey, font=font(28))
            x += 420
        n = 4 if len(items) <= 12 else 5                                     # three rows fit the page
        for q, i in enumerate(items):
            f = facts(i['name'])
            card(im, d, (88 + q % n * (3692 // n), 212 + q // n * 632, 3692 // n - 28, 606), os.path.join(folder, i['name'] + '.jpg'), i['name'].replace('_', ' ').capitalize(), '{:.2f} x {:.2f} x {:.2f} m, {} triangles'.format(*f['size'], f['triangles']), color.get(i['use'], color['hanging or plant']))
        im.save(os.path.join(STAGE, 'prop_sheet.jpg'), quality=93, subsampling=0)
    if all(have(f'close_{q}') for q in range(len(S['close']))):
        im, d = page(f"{S['title']}: ENVIRONMENT", S['under'])
        y = 196
        for time, t in LOOKS['times'].items():
            d.text((88, y), f"{t['name']}   {S['times'][time]}", fill=dark, font=font(28, True))
            for q, view in enumerate(S['views']):
                p = Image.open(os.path.join(STAGE, 'renders', f'{time}_{view}.jpg')).convert('RGB')
                im.paste(ImageOps.fit(p, (1206, 640), Image.LANCZOS), (88 + q * 1229, y + 42))
            y += 706
        times = list(LOOKS['times'])
        row = [(os.path.join(folder, f'close_{q}.jpg'), c[0]) for q, c in enumerate(S['close'])] + [(os.path.join(STAGE, 'sky', f'{t}_sky.jpg'), f"{LOOKS['times'][t]['name']}: sky") for t in times]
        w = (3664 - 22 * (len(row) - 1)) // len(row)
        for q, (p, label) in enumerate(row):
            im.paste(ImageOps.fit(Image.open(p).convert('RGB'), (w, 330), Image.LANCZOS), (88 + q * (w + 22), y))
            d.text((92 + q * (w + 22), y + 336), label, fill=grey, font=font(22))
        pal = list(BRIEF['palette'].items())
        w = (3664 - 14 * (len(pal) - 1)) // len(pal)
        for q, (n, c) in enumerate(pal):
            x = 88 + q * (w + 14)
            d.rounded_rectangle((x, 2000, x + w, 2070), 6, fill=c, outline=(160, 160, 162))
            d.text((x + 2, 2078), f"{n.replace('_', ' ')}  {c}", fill=dark, font=font(20))
        im.save(os.path.join(STAGE, 'environment_sheet.jpg'), quality=93, subsampling=0)


def blend():
    """Every block in one file, the kit's textures linked, not packed."""
    import bpy
    import sabit_divisoria as sd
    sd._clear_scene()
    x = 0
    for m in PLAN['modules']:
        r = P.block(m, m['name'], props=m['role'] != 'edge', floor=m['role'] != 'edge')
        r.location = (x + m['size'][0] / 2, 0, 0)
        x += m['size'][0] + 8
    path = os.path.abspath(os.path.join(STAGE, f'{PLACE}.blend'))
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile(compress=True)
    print('SHEET', path, os.path.getsize(path), flush=True)


if __name__ == '__main__':
    place, what, *rest = sys.argv[1:]
    setting(place)
    folder = os.path.abspath(rest[0]) if rest else ''
    if folder:
        os.makedirs(folder, exist_ok=True)
    if what in ('blocks', 'props'):
        dict(blocks=blocks, props=props)[what](folder, rest[1].split(',') if len(rest) > 1 else None)
    elif what == 'look':
        look(folder, rest[1] if len(rest) > 1 else None)
    elif what == 'sheets':
        sheets(folder)
    elif what == 'blend':
        blend()
