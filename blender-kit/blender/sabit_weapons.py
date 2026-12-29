"""Weapon loader and finishes for the four SABIT guns. Procedural, scaled for parts a few millimetres wide.

    import sabit_weapons as sw
    root = sw.load("ar15")              # kestrel, ar15, volk, summit: muzzle towards +Y, Z up, metres
    sw.explode(root, 1.0)               # 0 = assembled, 1 = parts pulled apart
    sw.reload(root, empty=True)         # full reload with hands, smoke, sparks and a falling magazine

The slide, bolt, mag and trigger are separate empties under the root, ready to animate.
"""
import json
import math
import os
import random

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
from sabit_kit import ROOT, Graph, _material, erosion_group, lin

NAMES = {'kestrel': 'Kestrel 9', 'ar15': 'AR-15', 'volk': 'Volk', 'summit': 'Summit'}
# base colour, bare metal under it, metallic, roughness, wear, surface
FINISH = {
    'gunmetal': ('#454a50', '#a9afb4', 1.0, 0.30, 0.8, 'brushed'),
    'black': ('#1d2023', '#9aa0a4', 0.85, 0.44, 1.0, 'blasted'),
    'anodized': ('#30363c', '#a3a9ad', 0.85, 0.42, 1.0, 'blasted'),
    'bronze': ('#8a5a2f', '#c9b08c', 0.85, 0.40, 1.0, 'blasted'),
    'steel': ('#a9afb4', '#e0e3e5', 1.0, 0.24, 0.5, 'brushed'),
    'brass': ('#c8963c', '#f0d28a', 1.0, 0.22, 0.4, 'brushed'),
    'knurl': ('#33373b', '#b5babd', 0.95, 0.36, 1.2, 'knurled'),
    'polymer': ('#1c1e20', '#4b4e50', 0.0, 0.66, 0.8, 'stippled'),
    'tan': ('#9c8159', '#34353a', 0.0, 0.58, 1.1, 'blasted'),
    'accent': ('#ff7a12', '#ffb070', 0.1, 0.40, 0.5, 'blasted'),
}


def finish(name):
    """A worn gun finish: rubbed edges, holster scratches, dust in the recesses, erosion-noise grime."""
    old = bpy.data.materials.get(f'SABIT gun {name}')
    if old:
        return old
    if name in ('glass', 'reticle'):
        mat, g, b, _ = _material(f'SABIT gun {name}')
        for k, v in {'Base Color': (0.55, 0.75, 0.85, 1), 'Roughness': 0.02, 'IOR': 1.5, 'Transmission Weight': 0.96, 'Coat Weight': 1.0, 'Coat Tint': (0.6, 0.5, 1, 1)}.items():
            g.feed(b, k, v)
        return mat
    base, bare, metallic, rough, wear, surface = FINISH[name]
    mat, g, b, _ = _material(f'SABIT gun {name}')
    p = g.node('ShaderNodeTexCoord').outputs['Object']
    fine, broad = g.noise(p, 900.0, 4.0, 0.6), g.noise(p, 34.0, 7.0, 0.66)
    bev = g.node('ShaderNodeBevel', {'samples': 6}, Radius=0.0011).outputs[0]
    true = g.node('ShaderNodeNewGeometry').outputs['True Normal']
    edge = g.smooth(g.m('SUBTRACT', 1.0, g.v('DOT_PRODUCT', bev, true)), 0.012, 0.16)
    rub = g.m('ADD', g.m('MULTIPLY', edge, 0.70 * wear), g.m('MULTIPLY_ADD', broad, 0.55, g.m('MULTIPLY', fine, 0.2)))
    worn = g.smooth(rub, 0.56, 0.68)
    scr = g.node('ShaderNodeTexNoise', Vector=g.v('MULTIPLY', p, (1500, 70, 900)), Scale=1.0, Detail=2.0, Roughness=0.5).outputs[0]
    scratch = g.m('MULTIPLY', g.smooth(scr, 0.68, 0.73), g.smooth(broad, 0.42, 0.62))
    ao = g.node('ShaderNodeAmbientOcclusion', {'samples': 6}, Distance=0.006).outputs['AO']
    er = g.group(erosion_group(), Vector=p, Scale=42.0, Erosion=1.0, Gully_Frequency=2.4).outputs['Height']
    dust = g.m('MULTIPLY', g.smooth(ao, 0.75, 0.25), g.smooth(er, 0.62, 0.35))
    c = g.mix(lin(base), g.mix(lin(base), (0, 0, 0, 1), 0.4), g.smooth(broad, 0.4, 0.75))
    c = g.mix(c, lin(bare), g.m('MAXIMUM', g.m('MULTIPLY', worn, 0.9), g.m('MULTIPLY', scratch, 0.55)))
    c = g.mix(c, lin('#6f604c'), g.m('MULTIPLY', dust, 0.6))
    g.feed(b, 'Base Color', c)
    g.feed(b, 'Metallic', g.m('SUBTRACT', g.m('MAXIMUM', metallic, g.m('MULTIPLY', worn, 0.7)) if name == 'tan' else metallic, g.m('MULTIPLY', dust, 0.8), clamp=True))
    g.feed(b, 'Roughness', g.m('ADD', g.m('MULTIPLY_ADD', broad, 0.24, rough - 0.12), g.m('SUBTRACT', g.m('MULTIPLY', dust, 0.35), g.m('MULTIPLY', worn, 0.1)), clamp=True))
    if surface == 'stippled':
        v = g.node('ShaderNodeTexVoronoi', {'feature': 'F1'}, Vector=p, Scale=720.0, Randomness=0.35).outputs['Distance']
        height, depth = g.smooth(v, 0.55, 0.2), 0.00022
    elif surface == 'brushed':
        height, depth = g.node('ShaderNodeTexNoise', Vector=g.v('MULTIPLY', p, (2600, 90, 2600)), Scale=1.0, Detail=3.0).outputs[0], 0.00003
    else:
        height, depth = g.noise(p, 3200.0, 2.0), 0.00004 if surface == 'blasted' else 0.00008
    g.feed(b, 'Normal', g.node('ShaderNodeBump', Height=g.m('SUBTRACT', height, g.m('MULTIPLY', worn, 0.35)), Distance=depth, Strength=0.8).outputs[0])
    if name == 'accent':
        g.feed(b, 'Emission Color', lin('#ff6a00'))
        g.feed(b, 'Emission Strength', 0.25)
    return mat


def load(name):
    """Imports a gun, applies the finishes and returns its root empty."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'weapons', f'{name}.glb'))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        for s in getattr(o, 'material_slots', ()):
            if s.material:
                s.material = finish(s.material.name.split('.')[0])
    # glTF brings a stand-in material for each finish; drop the ones nothing uses now.
    for m in [m for m in bpy.data.materials if m.users == 0 and not m.name.startswith('SABIT')]:
        bpy.data.materials.remove(m)
    tops = [o for o in new if o.parent not in new]
    root = tops[0]
    if len(tops) > 1:
        root = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(root)
        for o in tops:
            o.parent = root
    root.name = f'SABIT {NAMES[name]}'
    root['sabit_gun'] = name
    return root


def parts(root):
    """Moving groups by name: body, slide, bolt, mag, trigger."""
    found = {}
    for o in root.children_recursive:
        key = o.name.split('.')[0]
        if key in ('body', 'slide', 'bolt', 'mag', 'trigger') and key not in found:
            found[key] = o
    return found


def explode(root, amount=1.0):
    """Pulls the moving parts away from the body. Offsets are in metres, in the gun's own space."""
    move = {'slide': (0, 0, 0.07), 'bolt': (0.0, -0.16, 0.09), 'mag': (0, 0, -0.10), 'trigger': (0, 0.0, -0.075)}
    p = parts(root)
    for k, o in p.items():
        if k in move:
            o.rotation_mode = o.rotation_mode
            v = Vector(move[k]) * amount
            o.location = o.parent.matrix_world.to_quaternion().inverted() @ (root.matrix_world.to_quaternion() @ v) if o.parent != root else v
    return p


# ------------------------------------------------------------------ reload animation
def _vec(v):
    """Game space (x right, y up, -z forward) to Blender."""
    return Vector((v[0], -v[2], v[1]))


def _quat(q):
    return Quaternion((q[3], q[0], -q[2], q[1]))


SWAP = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))      # game axes to Blender axes
_RIG = {}


def _joint(v):
    return Matrix.Translation(v[:3]) @ Quaternion((v[6], v[3], v[4], v[5])).to_matrix().to_4x4()


class Hand:
    """A skinned, gloved hand with its sleeve. Every finger joint is a bone, so poses can be changed by hand afterwards."""

    def __init__(self, root, side):
        if not _RIG:
            _RIG.update(json.load(open(os.path.join(ROOT, 'weapons', 'hands.json'))))
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'weapons', f'hands_{side}.glb'))
        new = [o for o in bpy.data.objects if o not in before]
        self.rig = next(o for o in new if o.type == 'ARMATURE')
        self.rig.name = f'SABIT {side} hand'
        self.meshes = [o for o in new if o.type == 'MESH' and o.find_armature() is self.rig]
        for o in new:
            if o is not self.rig and o not in self.meshes:
                bpy.data.objects.remove(o)                    # the importer's bone display shape
        self.rig.parent = root
        self.rig.matrix_parent_inverse.identity()
        self.rig.matrix_basis.identity()
        self.names = list(_RIG[side])
        self.parent = {n: v[0] for n, v in _RIG[side].items()}
        self.rest = {n: _joint(v[1:]) for n, v in _RIG[side].items()}
        self.bind = {}
        for n in self.names:
            self.bind[n] = self.bind[self.parent[n]] @ self.rest[n] if self.parent[n] else self.rest[n]
            bone = self.rig.pose.bones[n]
            bone.rotation_mode = 'QUATERNION'
            bone.custom_shape = None
        self.last = {}

    def pose(self, values, joints, frame=None):
        """values: wrist position and rotation, forearm rotation, then one rotation per joint, all in game axes."""
        local = dict(self.rest)
        local['wrist'] = _joint(values[:7])
        for i, n in enumerate(['forearm', *joints]):
            q = values[7 + i * 4:11 + i * 4]
            local[n] = Matrix.Translation(self.rest[n].translation) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()
        world, posed = {}, {}
        for n in self.names:
            up = self.parent[n]
            world[n] = world[up] @ local[n] if up else local[n]
            bone = self.rig.data.bones[n]
            # The movement away from the bind pose, whatever way round the importer laid the bone.
            posed[n] = SWAP @ world[n] @ self.bind[n].inverted() @ SWAP.inverted() @ bone.matrix_local
            base = posed[up] @ self.rig.data.bones[up].matrix_local.inverted() @ bone.matrix_local if up else bone.matrix_local
            loc, rot, _ = (base.inverted() @ posed[n]).decompose()
            if n in self.last and self.last[n].dot(rot) < 0:
                rot = -rot
            self.last[n] = rot
            pb = self.rig.pose.bones[n]
            pb.location, pb.rotation_quaternion = loc, rot
            if frame is not None:
                pb.keyframe_insert('rotation_quaternion', frame=frame)
                if not up:
                    pb.keyframe_insert('location', frame=frame)


def add_hands(root):
    """Both gloved hands, holding the gun the way the game does. Returns {'left': Hand, 'right': Hand}."""
    data = json.load(open(os.path.join(ROOT, 'weapons', f"{root['sabit_gun']}_reload.json")))
    first = data['clips']['tactical']['frames'][0]
    hands = {side: Hand(root, side) for side in ('left', 'right')}
    for side, hand in hands.items():
        hand.pose(first[side], data['bones'])
    return hands


def _show(o, on, frame=None):
    """Hides an empty's meshes. Scale is left alone so motion blur stays correct."""
    for c in [o, *o.children_recursive]:
        c.hide_render = c.hide_viewport = not on
        if frame is not None:
            c.keyframe_insert('hide_render', frame=frame)
            c.keyframe_insert('hide_viewport', frame=frame)


def _key(o, loc, rot, frame):
    o.rotation_mode = 'QUATERNION'
    if rot.dot(o.rotation_quaternion) < 0:
        rot = -rot                                  # shortest way round between frames
    o.location, o.rotation_quaternion = loc, rot
    o.keyframe_insert('location', frame=frame)
    o.keyframe_insert('rotation_quaternion', frame=frame)


def _smoke(root, at, start, fps, amount=1.0):
    """A wisp of powder smoke from the open action: a noise-broken volume that rises, swells and thins out."""
    mat = bpy.data.materials.new('SABIT chamber smoke')
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    g = Graph(t)
    p = g.node('ShaderNodeTexCoord').outputs['Object']
    fade = g.node('ShaderNodeValue')
    fall = g.smooth(g.v('LENGTH', p), 1.0, 0.1)
    wisps = g.smooth(g.noise(p, 2.4, 6.0, 0.65), 0.48, 0.72)
    vol = g.node('ShaderNodeVolumePrincipled', Density=g.m('MULTIPLY', g.m('MULTIPLY', fall, wisps), fade.outputs[0]), Anisotropy=0.35)
    vol.inputs['Color'].default_value = (0.85, 0.86, 0.9, 1)
    t.links.new(vol.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Volume'])
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0)
    ob = bpy.context.object
    ob.name = 'SABIT chamber smoke'
    ob.data.materials.append(mat)
    origin = root.matrix_world @ at
    ob.visible_shadow = False
    for i, (s, rise, d) in enumerate(((0.012, 0.0, 0.0), (0.03, 0.03, 420.0), (0.055, 0.08, 170.0), (0.085, 0.14, 45.0), (0.11, 0.20, 0.0))):
        f = start + i * fps * 0.2
        ob.location = origin + Vector((0.01 * i, 0.004 * i, rise))
        ob.scale = (s * amount, s * amount, s * 1.5 * amount)
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('scale', frame=f)
        fade.outputs[0].default_value = d
        fade.outputs[0].keyframe_insert('default_value', frame=f)
    return ob


def _sparks(root, at, start, fps, count=9):
    """Hot specks thrown as the action slams shut."""
    mat = bpy.data.materials.get('SABIT spark')
    if not mat:
        mat, g, b, _ = _material('SABIT spark')
        g.feed(b, 'Emission Color', (1.0, 0.42, 0.12, 1))
        g.feed(b, 'Emission Strength', 60.0)
    rng = random.Random(7)
    out = []
    origin, turn = root.matrix_world @ at, root.matrix_world.to_quaternion()
    life = max(3, round(fps * 0.16))
    for _ in range(count):
        v = turn @ Vector((rng.uniform(0.5, 1.9), rng.uniform(-0.5, 0.5), rng.uniform(0.2, 1.4)))
        me = bpy.data.meshes.get('SABIT spark')
        if not me:
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.0011)
            ob = bpy.context.object
            me = ob.data
            me.name = 'SABIT spark'
            me.materials.append(mat)
        else:
            ob = bpy.data.objects.new('SABIT spark', me)
            bpy.context.scene.collection.objects.link(ob)
        for f in range(life + 1):
            t = f / fps
            ob.location = origin + v * t + Vector((0, 0, -4.9 * t * t))
            ob.keyframe_insert('location', frame=start + f)
        _show(ob, False, start - 1)
        _show(ob, True, start)
        _show(ob, False, start + life)
        out.append(ob)
    return out


def _drop(root, mag, start, fps, floor):
    """The empty magazine leaves the gun, tumbles and lands. Positions are worked out in world space."""
    bpy.context.scene.frame_set(start)
    m0 = mag.matrix_world.copy()
    copy = bpy.data.objects.new('SABIT dropped magazine', None)
    bpy.context.scene.collection.objects.link(copy)
    copy.rotation_mode = 'QUATERNION'
    box = [m0 @ Vector(c) for o in mag.children if o.type == 'MESH' for c in o.bound_box]
    centre = sum(box, Vector()) / len(box)
    inside = m0.inverted() @ centre
    radius = min((max(p[i] for p in box) - min(p[i] for p in box)) for i in range(3)) / 2
    for o in mag.children:
        if o.type == 'MESH' and 'brass' not in o.name:
            c = o.copy()
            bpy.context.scene.collection.objects.link(c)
            c.animation_data_clear()
            c.parent = copy
            c.matrix_parent_inverse.identity()
            c.location = o.location - inside
    turn = root.matrix_world.to_quaternion()
    side = turn @ Vector((-0.95, 0, 0))
    vel = Vector((side.x, side.y, 0.05))
    axis = (turn @ Vector((-0.45, -0.85, 0.1))).normalized()
    pos, rot, spin, rest = centre.copy(), m0.to_quaternion(), 6.0, False
    dt = 1.0 / fps
    for f in range(round(fps * 1.6)):
        _key(copy, pos, rot, start + f)
        if rest:
            break
        for _ in range(4):
            h = dt / 4
            vel.z -= 9.81 * h
            pos += vel * h
            rot = Quaternion(axis, spin * h) @ rot
            if pos.z < floor + radius and vel.z < 0:
                pos.z = floor + radius
                rest = vel.z > -0.5
                vel = Vector((vel.x * 0.5, vel.y * 0.5, -vel.z * 0.28))
                spin *= 0.4
                # Settle towards lying on its side.
                flat = (rot @ Vector((1, 0, 0))).rotation_difference(Vector((0, 0, 1)))
                rot = Quaternion().slerp(flat, 0.55) @ rot
    _show(copy, False, start - 1)
    _show(copy, True, start)
    return copy


def reload(root, empty=True, start=1, hands=True, effects=True, floor=None):
    """Keyframes a full reload and returns the last frame.

    empty: True throws the magazine away and closes the action; False keeps the magazine.
    floor: height the empty magazine lands at. By default 1.5 m below the gun.
    """
    name = root['sabit_gun']
    data = json.load(open(os.path.join(ROOT, 'weapons', f'{name}_reload.json')))
    clip = data['clips']['empty' if empty else 'tactical']
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    step = fps / data['fps']
    p = parts(root)
    root.rotation_mode = 'QUATERNION'
    base_loc, base_rot = root.location.copy(), root.rotation_quaternion.copy()
    arms = add_hands(root) if hands else {}
    action = p.get('slide') or p.get('bolt')
    n = len(clip['frames'])
    shown, fresh = None, False
    for i, f in enumerate(clip['frames']):
        # On slower timelines, skip baked frames that fall between two of ours.
        frame = start + i * step
        if step < 1 and i not in (0, n - 1) and int(frame) == int(start + (i - 1) * step):
            continue
        frame = round(frame)
        _key(root, base_loc + base_rot @ _vec(f['gun'][:3]), base_rot @ _quat(f['gun'][3:]), frame)
        _key(p['mag'], _vec(f['mag'][:3]), _quat(f['mag'][3:]), frame)
        a = f['action']
        lift = Quaternion((0, 1, 0), -0.5 * min(1.0, a * 3)) if name == 'summit' else Quaternion()
        _key(action, Vector((0, -a * data['cycle'], 0)), lift, frame)
        for side, hand in arms.items():
            hand.pose(f[side], data['bones'], frame)
        if f['show'] != shown:
            shown = f['show']
            _show(p['mag'], bool(shown[0]), frame)
            if empty and not fresh:                          # no cartridges until the new magazine comes up
                for o in p['mag'].children_recursive:
                    if 'brass' in o.name:
                        _show(o, False, frame)
            fresh = not shown[0]
    end = round(start + (n - 1) * step)
    if effects:
        big = {'summit': 1.4, 'kestrel': 0.7}.get(name, 1.0)
        for at, cue in clip['cues']:
            f = round(start + at * step)
            if cue == 'magDrop':
                _drop(root, p['mag'], f, fps, root.matrix_world.translation.z - 1.5 if floor is None else floor)
                _show(p['mag'], False, f)
                _smoke(root, _vec(data['eject']), f, fps, big)
            elif cue == 'boltHome':
                sc.frame_set(f)
                _sparks(root, _vec(data['eject']), f, fps)
    sc.frame_end = max(sc.frame_end, end)
    sc.frame_set(start)
    return end


def first_person_camera(root, fov=54.0):
    """The game's view of the gun. Call it before reload(): the camera stays where the gun rests, and does not follow it."""
    data = json.load(open(os.path.join(ROOT, 'weapons', f"{root['sabit_gun']}_reload.json")))
    cam = bpy.data.cameras.new('SABIT First Person')
    ob = bpy.data.objects.new('SABIT First Person', cam)
    bpy.context.view_layer.update()
    turn = root.matrix_world.to_quaternion()
    ob.location = root.matrix_world.translation - turn @ _vec(data['hip'])
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = turn @ Euler((math.radians(90), 0, 0)).to_quaternion()
    cam.sensor_fit = 'VERTICAL'
    cam.angle_y = math.radians(fov)
    cam.clip_start = 0.01
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.scene.camera = ob
    return ob
