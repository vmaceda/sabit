"""Layered PBR shaders for the SABIT fighters. Fully procedural, so they need no UVs.

    import sabit_fighters as sf
    mat = sf.armor('#c4491d')      # any paint colour: chipped edges, dust, erosion streaks
"""
import bpy
from sabit_kit import _material, erosion_group, lin

PALETTE = {
    'enforcer': dict(armor='#c4491d', accent='#f0a91e', cloth='#3a3f3a', visor='#ffa51e'),
    'marksman': dict(armor='#2f4a46', accent='#b9302a', cloth='#5c5340', visor='#ff2415'),
    'raider': dict(armor='#d3d7da', accent='#6d35c0', cloth='#2b2f45', visor='#22dcff'),
}


REST = False       # sabit_outfits turns this on: patterns then stick to the cloth when a rig bends it


def _pos(g):
    if REST:
        return g.node('ShaderNodeAttribute', {'attribute_name': 'rest'}).outputs['Vector']
    return g.node('ShaderNodeTexCoord').outputs['Object']


def _edge(g, radius=0.012):
    """Convex-edge mask from bevelled normals (Cycles)."""
    bev = g.node('ShaderNodeBevel', {'samples': 6}, Radius=radius).outputs[0]
    nor = g.node('ShaderNodeNewGeometry').outputs
    diff = g.m('SUBTRACT', 1.0, g.v('DOT_PRODUCT', bev, nor['Normal']))
    return g.m('MULTIPLY', g.smooth(diff, 0.002, 0.03), g.smooth(nor['Pointiness'], 0.485, 0.507))


def _dirt(g, p):
    """Dust that gathers towards the boots and in downward erosion streaks."""
    z = g.split(p)[2]
    low = g.smooth(z, 0.75, 0.0)
    er = g.group(erosion_group(), Vector=g.v('MULTIPLY', p, (1, 1, 0.35)), Scale=7.0, Erosion=1.0, Gully_Frequency=2.4)
    streak = g.smooth(er.outputs['Height'], 0.52, 0.30)
    patch = g.noise(p, 9.0, 6.0, 0.6)
    return g.m('ADD', g.m('MULTIPLY', low, g.smooth(patch, 0.3, 0.65)), g.m('MULTIPLY', streak, 0.45), clamp=True)


def armor(color, name='SABIT Armor', wear=1.0):
    mat, g, b, _ = _material(name)
    p = _pos(g)
    fine, broad = g.noise(p, 130.0, 6.0, 0.65), g.noise(p, 11.0, 8.0, 0.68)
    edge = _edge(g)
    chip = g.smooth(g.m('ADD', g.m('MULTIPLY', edge, 0.75 * wear), g.m('MULTIPLY_ADD', broad, 0.62, g.m('MULTIPLY', fine, 0.25))), 0.52, 0.545)
    scr = g.node('ShaderNodeTexNoise', Vector=g.v('MULTIPLY', p, (260, 30, 42)), Scale=1.0, Detail=2.0, Roughness=0.5).outputs[0]
    scratch = g.m('MULTIPLY', g.smooth(scr, 0.66, 0.70), 0.75)
    dirt = _dirt(g, p)
    c = g.mix(lin(color), g.mix(lin(color), (0.02, 0.02, 0.02, 1), 0.35), g.smooth(broad, 0.35, 0.75))
    c = g.mix(c, lin('#b7b2a6'), g.m('MULTIPLY', scratch, 0.35))
    c = g.mix(c, g.mix(lin('#1d1f21'), lin('#6e7175'), fine), chip)
    c = g.mix(c, lin('#7d6c57'), g.m('MULTIPLY', dirt, 0.6))
    g.feed(b, 'Base Color', c)
    g.feed(b, 'Metallic', g.m('MULTIPLY', chip, g.m('SUBTRACT', 0.85, dirt, clamp=True)))
    g.feed(b, 'Roughness', g.m('ADD', g.m('MULTIPLY_ADD', broad, 0.22, 0.27), g.m('MULTIPLY', dirt, 0.3), clamp=True))
    h = g.m('SUBTRACT', g.m('MULTIPLY', g.noise(p, 420.0, 2.0), 0.16), g.m('MULTIPLY_ADD', chip, 0.6, g.m('MULTIPLY', scratch, 0.3)))
    g.feed(b, 'Normal', g.node('ShaderNodeBump', Height=h, Distance=0.0007, Strength=0.8).outputs[0])
    return mat


def fabric(color, name='SABIT Fabric', camo=None, thread=1500.0, rough=0.88):
    """Woven cloth with ripstop grid, sheen, damp patches and optional camouflage (three hex colours)."""
    mat, g, b, _ = _material(name)
    p = _pos(g)
    x, y, z = g.split(p)
    across = g.m('ADD', x, y)
    warp_, weft = g.m('SINE', g.m('MULTIPLY', across, thread * 2.2)), g.m('SINE', g.m('MULTIPLY', z, thread * 2.2))
    weave = g.m('MULTIPLY_ADD', g.m('MULTIPLY', warp_, weft), 0.5, 0.5)
    rip = g.m('MAXIMUM', g.smooth(g.m('SINE', g.m('MULTIPLY', across, 900.0)), 0.93, 0.99), g.smooth(g.m('SINE', g.m('MULTIPLY', z, 900.0)), 0.93, 0.99))
    c = lin(color)
    if camo:
        q = g.v('ADD', p, g.v('SCALE', g.node('ShaderNodeTexNoise', Vector=p, Scale=22.0, Detail=4.0).outputs[1], scale=0.05))
        for k, h in enumerate(camo):
            n = g.noise(g.v('ADD', g.v('MULTIPLY', q, (1, 1, 1.7)), (k * 7.3, k * 3.1, k * 5.7)), 7.5, 2.0, 0.5)
            t = 0.52 + k * 0.045
            c = g.mix(c, lin(h), g.smooth(n, t, t + 0.012))
    dirt = _dirt(g, p)
    pt = g.node('ShaderNodeNewGeometry').outputs['Pointiness']
    c = g.mix(c, g.mix(c, lin('#a79f8c'), 0.3), g.smooth(pt, 0.53, 0.64))
    c = g.mix(c, (0.42, 0.42, 0.42, 1), g.smooth(pt, 0.49, 0.44), 'MULTIPLY')
    c = g.mix(c, lin('#6b5d4a'), g.m('MULTIPLY', dirt, 0.6))
    c = g.mix(c, g.mix((0.72, 0.72, 0.72, 1), (1, 1, 1, 1), weave), 1.0, 'MULTIPLY')
    wet = g.smooth(g.noise(p, 3.2, 4.0), 0.56, 0.66)
    c = g.mix(c, (0.55, 0.55, 0.55, 1), g.m('MULTIPLY', wet, 0.8), 'MULTIPLY')
    g.feed(b, 'Base Color', c)
    g.feed(b, 'Roughness', g.m('MULTIPLY_ADD', wet, -0.25, rough))
    g.feed(b, 'Sheen Weight', 0.25)
    g.feed(b, 'Sheen Roughness', 0.45)
    h = g.m('ADD', g.m('MULTIPLY', weave, 0.4), g.m('MULTIPLY', rip, 0.5))
    g.feed(b, 'Normal', g.node('ShaderNodeBump', Height=h, Distance=0.0006, Strength=0.55).outputs[0])
    return mat


def rubber(color='#17191a', name='SABIT Rubber', grain=300.0, rough=0.62, sheen=0.0):
    mat, g, b, _ = _material(name)
    p = _pos(g)
    dirt = _dirt(g, p)
    vor = g.node('ShaderNodeTexVoronoi', {'feature': 'F1'}, Vector=p, Scale=grain).outputs['Distance']
    c = g.mix(g.mix(lin(color), lin('#45443f'), g.m('MULTIPLY', _edge(g, 0.004), 0.55)), lin('#6a5c47'), g.m('MULTIPLY', dirt, 0.42))
    g.feed(b, 'Base Color', c)
    g.feed(b, 'Roughness', g.m('MULTIPLY_ADD', dirt, 0.25, rough))
    g.feed(b, 'Sheen Weight', sheen)
    g.feed(b, 'Normal', g.node('ShaderNodeBump', Height=vor, Distance=0.0008, Strength=0.5).outputs[0])
    return mat


def metal(color='#8d9296', name='SABIT Metal', rough=0.3):
    mat, g, b, _ = _material(name)
    p = _pos(g)
    n = g.noise(p, 40.0, 8.0, 0.7)
    dirt = g.m('MULTIPLY', _dirt(g, p), 0.7)
    g.feed(b, 'Base Color', g.mix(g.mix(lin(color), lin('#33302c'), g.smooth(n, 0.5, 0.75)), lin('#5a4634'), dirt))
    g.feed(b, 'Metallic', g.m('SUBTRACT', 1.0, dirt))
    g.feed(b, 'Roughness', g.m('MULTIPLY_ADD', n, 0.35, rough - 0.08))
    g.feed(b, 'Normal', g.node('ShaderNodeBump', Height=g.noise(p, 300.0, 3.0), Distance=0.0003, Strength=0.4).outputs[0])
    return mat


def visor(color, name='SABIT Visor', power=1.5):
    mat, g, b, _ = _material(name)
    p = _pos(g)
    z = g.split(p)[2]
    scan = g.m('MULTIPLY_ADD', g.m('SINE', g.m('MULTIPLY', z, 2600.0)), 0.22, 0.78)
    face = g.node('ShaderNodeLayerWeight', Blend=0.35).outputs['Facing']
    g.feed(b, 'Base Color', (0.01, 0.01, 0.012, 1))
    g.feed(b, 'Roughness', 0.06)
    g.feed(b, 'Coat Weight', 1.0)
    g.feed(b, 'Emission Color', lin(color))
    g.feed(b, 'Emission Strength', g.m('MULTIPLY', g.m('MULTIPLY', scan, g.smooth(face, 0.95, 0.1)), power))
    return mat


def material_set(kind):
    """Every material one fighter uses, keyed by the slot names in sabit_fighters.blend."""
    c = PALETTE[kind]
    t = kind.title()
    return dict(
        armor=armor(c['armor'], f'{t} Armor'), accent=armor(c['accent'], f'{t} Accent', 0.8), cloth=fabric(c['cloth'], f'{t} Undersuit'),
        camo=fabric('#5c5340', f'{t} Camouflage', camo=('#3b4032', '#7c6d50', '#25261f')), scarf=fabric('#8f2a22', f'{t} Scarf', thread=700.0),
        strap=fabric('#202326', f'{t} Webbing', thread=620.0, rough=0.75), nylon=fabric('#2a2d2b', f'{t} Nylon', thread=900.0, rough=0.7),
        leather=rubber('#201b17', f'{t} Leather', 260.0, 0.5), rubber=rubber('#141617', f'{t} Rubber'), metal=metal(name=f'{t} Steel'),
        gunmetal=metal('#3a3f45', f'{t} Gunmetal', 0.36), visor=visor(c['visor'], f'{t} Visor'))
