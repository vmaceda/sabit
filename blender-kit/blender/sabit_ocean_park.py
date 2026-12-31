import json
import math
import os
import sys

try:
    import bpy
    import bmesh
    from mathutils import Euler, Matrix, Vector
except ImportError:
    bpy = None
    bmesh = None

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
STAGE = os.path.join(KIT, "stages", "ocean_park")
TEX_DIR = os.path.join(KIT, "textures")
GLB_DIR = os.path.join(STAGE, "glb")
MODULES_PATH = os.path.join(STAGE, "blockout", "modules.json")

PROPS = {
    "rock_planter", "touch_pool", "concrete_block", "ticket_desk",
    "jelly_tube", "info_stand", "gift_shelf", "dive_rack",
    "hanging_ray", "coral_cluster", "pump_unit", "service_cart",
}

PROP_LIST = [
    ("rock_planter", (2.4, 1.1, 1.2)),
    ("touch_pool", (2.4, 1.0, 1.4)),
    ("concrete_block", (2.4, 1.1, 0.7)),
    ("ticket_desk", (2.2, 1.15, 0.9)),
    ("jelly_tube", (1.0, 2.6, 1.0)),
    ("info_stand", (0.9, 1.5, 0.4)),
    ("gift_shelf", (1.6, 1.7, 0.5)),
    ("dive_rack", (1.8, 1.6, 0.6)),
    ("hanging_ray", (3.0, 0.8, 2.4)),
    ("coral_cluster", (1.6, 1.0, 1.4)),
    ("pump_unit", (1.8, 1.7, 2.6)),
    ("service_cart", (1.5, 1.9, 2.8)),
]

SHEET = {
    "title": "MANILA OCEAN PARK",
    "under": "Dark aquarium lit by its own water, glass tunnel through the great tank.",
    "times": {
        "deep_blue": "Blue caustic tank glow in dark galleries",
        "storm": "Stormy bay light over the open-air show pool",
    },
    "close_time": "deep_blue",
    "layout": [
        ("landmark", 0, 0),
        ("crossing-a", 0, 32),
        ("straight-a", 0, -32),
        ("dense-a", -32, 32),
        ("dense-b", 32, 32),
    ],
    "views": {
        "wide": ((-44, -52, 30), (0, 4, 3), 30),
        "street": ((-16, -15, 1.7), (-15, 8, 4.5), 24),
        "roof": ((-21, -13, 9.6), (6, 4, 4), 26),
    },
    "close": [
        ("Aquarium stone floor", (2.0, -5.0, 1.6), (2.0, 0.0, 0.0), 35),
        ("Sea-cave concrete wall", (-19.5, -4.0, 2.2), (-24.1, -4.0, 2.0), 35),
        ("Great tank acrylic", (-4.0, -4.0, 2.4), (2.0, 0.0, 0.0), 35),
    ],
}

MAT_MAP = {
    "aquarium_wall": "aquarium_wall",
    "gallery": "aquarium_wall",
    "aquarium_floor": "aquarium_floor",
    "tank_glass": "tank_glass",
    "rail_glass": "tank_glass",
    "glass_roof": "tank_glass",
    "coral": "coral_rock",
    "rock": "coral_rock",
    "coral_rock": "coral_rock",
    "steel": "steel",
    "planter": "steel",
    "sign": "sign",
    "jelly": "sign",
    "tank_water": "tank_water",
}

MAT_SPECS = {
    "aquarium_wall": {"tex": "aquarium_wall", "tile": 3.0, "color": (0.14, 0.20, 0.25, 1.0), "rough": 0.72, "metal": 0.0},
    "aquarium_floor": {"tex": "aquarium_floor", "tile": 3.0, "color": (0.25, 0.29, 0.33, 1.0), "rough": 0.48, "metal": 0.0},
    "tank_glass": {"tex": "tank_glass", "tile": 6.0, "color": (0.18, 0.53, 0.66, 1.0), "rough": 0.12, "metal": 0.10, "alpha": 0.42},
    "coral_rock": {"tex": "coral_rock", "tile": 2.0, "color": (0.75, 0.48, 0.39, 1.0), "rough": 0.78, "metal": 0.0},
    "steel": {"tex": None, "tile": 2.0, "color": (0.37, 0.44, 0.47, 1.0), "rough": 0.40, "metal": 0.80},
    "sign": {"tex": None, "tile": 2.0, "color": (0.35, 0.69, 0.78, 1.0), "rough": 0.25, "metal": 0.05, "emit": (0.32, 0.72, 0.85, 1.0), "emit_strength": 2.4},
    "tank_water": {"tex": None, "tile": 4.0, "color": (0.11, 0.44, 0.59, 1.0), "rough": 0.08, "metal": 0.05, "alpha": 0.55, "emit": (0.10, 0.42, 0.62, 1.0), "emit_strength": 1.4},
}


def _pt(p):
    if isinstance(p, dict):
        return float(p["x"]), float(p["y"]), float(p["z"])
    return float(p[0]), float(p[1]), float(p[2])


def _b_pos(x, y, z):
    return (x, -z, y)


def _get_mat(name, use_textures=True):
    canon = MAT_MAP.get(name, name)
    if canon not in MAT_SPECS:
        canon = "steel"
    if canon in bpy.data.materials:
        return bpy.data.materials[canon]
    spec = MAT_SPECS[canon]
    mat = bpy.data.materials.new(canon)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = spec["color"]
    bsdf.inputs["Roughness"].default_value = spec["rough"]
    bsdf.inputs["Metallic"].default_value = spec["metal"]
    if "alpha" in spec:
        bsdf.inputs["Alpha"].default_value = spec["alpha"]
    if "emit" in spec and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = spec["emit"]
        bsdf.inputs["Emission Strength"].default_value = spec["emit_strength"]

    tex_name = spec.get("tex")
    if use_textures and tex_name:
        d = os.path.join(TEX_DIR, tex_name)
        bc_path = os.path.join(d, f"{tex_name}_basecolor.jpg")
        if os.path.isfile(bc_path):
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            scale = 1.0 / spec["tile"]
            mp.inputs["Scale"].default_value = (scale, scale, scale)
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

            def _load(suffix, cs="sRGB"):
                node = nt.nodes.new("ShaderNodeTexImage")
                ext = "png" if suffix in ("normal_gl", "height") else "jpg"
                img = bpy.data.images.load(os.path.join(d, f"{tex_name}_{suffix}.{ext}"), check_existing=True)
                img.colorspace_settings.name = cs
                node.image = img
                node.projection = "BOX"
                node.projection_blend = 0.2
                nt.links.new(mp.outputs["Vector"], node.inputs["Vector"])
                return node

            nt.links.new(_load("basecolor", "sRGB").outputs["Color"], bsdf.inputs["Base Color"])
            nt.links.new(_load("roughness", "Non-Color").outputs["Color"], bsdf.inputs["Roughness"])
            nt.links.new(_load("metallic", "Non-Color").outputs["Color"], bsdf.inputs["Metallic"])
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(_load("normal_gl", "Non-Color").outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _add_box(bm, cx, cy, cz, w, h, d, yaw=0.0, rx=0.0, rz=0.0):
    b_center = Vector(_b_pos(cx, cy, cz))
    rot = Euler((rx, -rz, -yaw), "XYZ").to_matrix().to_4x4()
    scale = Matrix.Diagonal((w, d, h, 1.0))
    mat = Matrix.Translation(b_center) @ rot @ scale
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def _add_cyl(bm, cx, cy, cz, r, h, segs=10, rot_euler=(0.0, 0.0, 0.0)):
    b_center = Vector(_b_pos(cx, cy, cz))
    rot = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    mat = Matrix.Translation(b_center) @ rot
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r, radius2=r, depth=h, matrix=mat
    )


def _add_uv_box_projection(bm):
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (co.x * 0.25, co.y * 0.25)
            elif ax >= ay and ax >= az:
                loop[uv_layer].uv = (co.y * 0.25, co.z * 0.25)
            else:
                loop[uv_layer].uv = (co.x * 0.25, co.z * 0.25)


def _create_empty(name, loc, parent):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = 0.4
    e.location = loc
    bpy.context.collection.objects.link(e)
    e.parent = parent
    return e


def _create_collision_box(name, solid, parent):
    bm = bmesh.new()
    _add_box(
        bm,
        solid["x"], solid["y"], solid["z"],
        solid["hx"] * 2.0, solid["hy"] * 2.0, solid["hz"] * 2.0,
        yaw=solid.get("yaw", 0.0), rx=solid.get("rx", 0.0), rz=solid.get("rz", 0.0),
    )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.display_type = "WIRE"
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    return obj


def _count_tris(root):
    total = 0
    for o in root.children_recursive:
        if o.type == "MESH" and not o.name.startswith("COL_"):
            for p in o.data.polygons:
                total += max(1, len(p.vertices) - 2)
    return int(total)


def block(data, name=None, props=True, floor=True, lod=0, use_textures=True, for_glb=False):
    name = name or data["name"]
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)

    bms = {}
    def _bm(mat_name):
        canon = MAT_MAP.get(mat_name, mat_name)
        if canon not in MAT_SPECS:
            canon = "steel"
        if canon not in bms:
            bms[canon] = bmesh.new()
        return bms[canon]

    for item in data.get("items", []):
        mname = item.get("material", "aquarium_wall")
        if not floor and mname == "aquarium_floor":
            continue
        _add_box(
            _bm(mname),
            item["x"], item["y"], item["z"],
            item["w"], item["h"], item["d"],
            yaw=item.get("yaw", 0.0), rx=item.get("rx", 0.0), rz=item.get("rz", 0.0),
        )
        if lod == 0 and mname == "tank_glass":
            _add_box(_bm("steel"), item["x"], item["y"] + item["h"] * 0.5 + 0.04, item["z"],
                     max(item["w"], 0.12), 0.08, max(item["d"], 0.12), yaw=item.get("yaw", 0.0))

    for mat_name, bm in bms.items():
        if not bm.verts:
            bm.free()
            continue
        _add_uv_box_projection(bm)
        mesh = bpy.data.meshes.new(f"{name}_{mat_name}")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(f"{name}_{mat_name}", mesh)
        obj.data.materials.append(_get_mat(mat_name, use_textures=use_textures))
        bpy.context.collection.objects.link(obj)
        obj.parent = root

    if lod == 0 and for_glb:
        for i, solid in enumerate(data.get("solids", [])):
            surf = solid.get("surface", "concrete")
            _create_collision_box(f"COL_{surf}_{i}", solid, root)
        for i, p in enumerate(data.get("hooks", [])):
            _create_empty(f"HOOK_{i}", _b_pos(*_pt(p)), root)
        for i, p in enumerate(data.get("perches", [])):
            _create_empty(f"PERCH_{i}", _b_pos(*_pt(p)), root)
        for i, p in enumerate(data.get("covers", [])):
            _create_empty(f"COVER_{i}", _b_pos(*_pt(p)), root)
        spawns = data.get("spawns", [])
        s_idx = 0
        for group in spawns:
            if isinstance(group, list):
                for p in group:
                    _create_empty(f"SPAWN_{s_idx}", _b_pos(*_pt(p)), root)
                    s_idx += 1
            else:
                _create_empty(f"SPAWN_{s_idx}", _b_pos(*_pt(group)), root)
                s_idx += 1
        for i, p in enumerate(data.get("lights", [])):
            _create_empty(f"LIGHT_{i}", _b_pos(*_pt(p)), root)
        for i, v in enumerate(data.get("vehicles", [])):
            kind = v.get("kind", "pump_unit")
            _create_empty(f"VEHICLE_{kind}_{i}", _b_pos(v["x"], v["y"], v["z"]), root)

    if props and not for_glb:
        for p in data.get("props", []):
            pid = p.get("id")
            if pid in PROPS:
                po = prop(pid, location=_b_pos(p["x"], p["y"], p["z"]), turn=-float(p.get("yaw", 0.0)), use_textures=use_textures)
                po.parent = root
        for v in data.get("vehicles", []):
            vk = v.get("kind")
            if vk in PROPS:
                vo = prop(vk, location=_b_pos(v["x"], v["y"], v["z"]), turn=-float(v.get("yaw", 0.0)), use_textures=use_textures)
                vo.parent = root

    root["triangles"] = _count_tris(root)
    return root


def prop(name, location=(0, 0, 0), turn=0.0, use_textures=True):
    bms = {}
    def _bm(m):
        canon = MAT_MAP.get(m, m)
        if canon not in MAT_SPECS:
            canon = "steel"
        if canon not in bms:
            bms[canon] = bmesh.new()
        return bms[canon]

    if name == "rock_planter":
        _add_box(_bm("coral_rock"), 0.0, 0.55, 0.0, 2.40, 1.10, 1.20)
    elif name == "touch_pool":
        _add_box(_bm("aquarium_wall"), 0.0, 0.50, 0.0, 2.40, 1.00, 1.40)
        _add_box(_bm("tank_water"), 0.0, 0.92, 0.0, 2.10, 0.16, 1.10)
    elif name == "concrete_block":
        _add_box(_bm("aquarium_wall"), 0.0, 0.55, 0.0, 2.40, 1.10, 0.70)
    elif name == "ticket_desk":
        _add_box(_bm("aquarium_wall"), 0.0, 0.55, 0.0, 2.20, 1.10, 0.90)
        _add_box(_bm("sign"), 0.0, 1.12, 0.0, 2.16, 0.06, 0.86)
    elif name == "jelly_tube":
        _add_cyl(_bm("tank_glass"), 0.0, 1.30, 0.0, 0.48, 2.40, segs=12)
        _add_cyl(_bm("steel"), 0.0, 0.10, 0.0, 0.50, 0.20, segs=12)
        _add_cyl(_bm("steel"), 0.0, 2.50, 0.0, 0.50, 0.20, segs=12)
        _add_cyl(_bm("sign"), 0.0, 1.30, 0.0, 0.22, 0.50, segs=8)
    elif name == "info_stand":
        _add_box(_bm("steel"), 0.0, 0.75, 0.0, 0.90, 1.50, 0.40)
        _add_box(_bm("sign"), 0.0, 1.10, 0.18, 0.80, 0.60, 0.06)
    elif name == "gift_shelf":
        _add_box(_bm("steel"), 0.0, 0.85, 0.0, 1.60, 1.70, 0.50)
    elif name == "dive_rack":
        _add_box(_bm("steel"), 0.0, 0.80, 0.0, 1.80, 1.60, 0.60)
        for tx in (-0.5, 0.0, 0.5):
            _add_cyl(_bm("sign"), tx, 0.70, 0.0, 0.12, 0.90, segs=8)
    elif name == "hanging_ray":
        _add_box(_bm("aquarium_wall"), 0.0, 0.40, 0.0, 3.00, 0.18, 1.20)
        _add_box(_bm("aquarium_wall"), 0.0, 0.40, 0.0, 0.60, 0.14, 2.40)
        _add_cyl(_bm("steel"), 0.0, 0.60, 0.0, 0.03, 0.40, segs=6)
    elif name == "coral_cluster":
        _add_box(_bm("coral_rock"), 0.0, 0.40, 0.0, 1.60, 0.80, 1.40)
        _add_cyl(_bm("coral_rock"), -0.35, 0.75, 0.0, 0.25, 0.50, segs=8)
        _add_cyl(_bm("coral_rock"), 0.35, 0.70, 0.2, 0.22, 0.60, segs=8)
    elif name == "pump_unit":
        _add_box(_bm("steel"), 0.0, 0.85, 0.0, 1.80, 1.70, 2.60)
        _add_cyl(_bm("sign"), 0.0, 1.30, 0.5, 0.40, 1.20, segs=10, rot_euler=(math.pi * 0.5, 0.0, 0.0))
    elif name == "service_cart":
        _add_box(_bm("steel"), 0.0, 0.65, 0.0, 1.48, 0.80, 2.78)
        _add_box(_bm("sign"), 0.0, 1.80, 0.0, 1.44, 0.14, 2.70)
        for px in (-0.68, 0.68):
            for pz in (-1.25, 1.25):
                _add_box(_bm("steel"), px, 1.35, pz, 0.06, 0.80, 0.06)
        for wx in (-0.70, 0.70):
            for wz in (-0.90, 0.90):
                _add_cyl(_bm("steel"), wx, 0.24, wz, 0.24, 0.14, segs=10, rot_euler=(0.0, math.pi * 0.5, 0.0))

    root = bpy.data.objects.new(name, None)
    root.location = location
    root.rotation_euler = (0.0, 0.0, turn)
    bpy.context.collection.objects.link(root)

    for mat_name, bm in bms.items():
        if not bm.verts:
            bm.free()
            continue
        _add_uv_box_projection(bm)
        mesh = bpy.data.meshes.new(f"{name}_{mat_name}")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(f"{name}_{mat_name}", mesh)
        obj.data.materials.append(_get_mat(mat_name, use_textures=use_textures))
        bpy.context.collection.objects.link(obj)
        obj.parent = root
    root["triangles"] = _count_tris(root)
    return root


def lights(m):
    w, d = m.get("size", [32, 32])
    out = []
    xs = [-w * 0.25, 0.0, w * 0.25] if w > 40 else [-8.0, 8.0]
    zs = [-8.0, 8.0]
    for gx in xs:
        for gz in zs:
            out.append({"x": gx, "y": 9.0, "z": gz, "color": (0.28, 0.72, 0.94), "power": 220.0})
    return out


def _export_glb(root_obj, filepath):
    bpy.ops.object.select_all(action="DESELECT")
    objs = [root_obj] + list(root_obj.children_recursive)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = root_obj
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        use_selection=True,
        export_format="GLB",
        export_apply=True,
        export_image_format="NONE",
        export_materials="EXPORT",
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
    )


def export_all():
    os.makedirs(GLB_DIR, exist_ok=True)
    with open(MODULES_PATH, "r", encoding="utf-8") as f:
        mods = json.load(f)["modules"]

    for m in mods:
        for lod in (0, 1, 2):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            root = block(m, lod=lod, use_textures=False, for_glb=(lod == 0))
            if lod > 0:
                ratio = 0.50 if lod == 1 else 0.15
                for child in root.children:
                    if child.type == "MESH" and not child.name.startswith("COL_"):
                        dec = child.modifiers.new("Decimate", "DECIMATE")
                        dec.ratio = ratio
            out_path = os.path.join(GLB_DIR, f"{m['name']}_lod{lod}.glb")
            _export_glb(root, out_path)

    for pname, _ in PROP_LIST:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        root = prop(pname, use_textures=False)
        out_path = os.path.join(GLB_DIR, f"prop_{pname}.glb")
        _export_glb(root, out_path)


if __name__ == "__main__":
    if "--export" in sys.argv:
        export_all()
