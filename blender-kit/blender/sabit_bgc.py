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
STAGE = os.path.join(KIT, "stages", "bgc")
TEX_DIR = os.path.join(KIT, "textures")
GLB_DIR = os.path.join(STAGE, "glb")
MODULES_PATH = os.path.join(STAGE, "blockout", "modules.json")

PROPS = {
    "granite_bench", "planter_box", "art_block", "road_barrier",
    "cafe_set", "bike_rack", "bin_pair", "glass_poster_stand",
    "street_banner", "shrub", "sedan", "city_bus",
}

PROP_LIST = [
    ("granite_bench", (2.4, 1.05, 0.8)),
    ("planter_box", (2.2, 1.1, 1.0)),
    ("art_block", (1.8, 1.4, 1.4)),
    ("road_barrier", (2.4, 1.1, 0.6)),
    ("cafe_set", (1.4, 1.0, 1.4)),
    ("bike_rack", (1.8, 1.0, 0.6)),
    ("bin_pair", (1.0, 1.1, 0.6)),
    ("glass_poster_stand", (1.2, 1.9, 0.3)),
    ("street_banner", (0.8, 2.4, 0.1)),
    ("shrub", (1.6, 1.2, 1.6)),
    ("sedan", (1.9, 1.5, 4.5)),
    ("city_bus", (2.5, 3.1, 9.0)),
]

SHEET = {
    "title": "BONIFACIO GLOBAL CITY",
    "under": "Glass towers, green promenade, street murals, and sunken amphitheatre.",
    "times": {
        "golden_hour": "Low sun throwing warm squares between glass towers",
        "rain_night": "Wet granite, uplighted trees and tower lobbies",
    },
    "close_time": "golden_hour",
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
        ("Flamed granite pavers", (2.0, -5.0, 1.6), (2.0, 0.0, 0.0), 35),
        ("Curtain wall glass", (-19.5, -4.0, 8.2), (-24.1, -4.0, 8.0), 35),
        ("Promenade lawn & mural", (-4.0, -4.0, 2.4), (2.0, 0.0, 0.0), 35),
    ],
}

MAT_MAP = {
    "granite_paver": "granite_paver",
    "curtain_glass": "curtain_glass",
    "mural": "mural_paint",
    "mural_paint": "mural_paint",
    "lawn": "promenade_lawn",
    "leaf": "promenade_lawn",
    "promenade_lawn": "promenade_lawn",
    "pale_concrete": "pale_concrete",
    "shop_glass": "shop_glass",
    "fountain": "shop_glass",
    "steel": "steel",
    "crane": "steel",
    "bark": "steel",
    "sign": "steel",
    "timber_slat": "timber_slat",
}

MAT_SPECS = {
    "granite_paver": {"tex": "granite_paver", "tile": 3.0, "color": (0.65, 0.64, 0.62, 1.0), "rough": 0.72, "metal": 0.0},
    "curtain_glass": {"tex": "curtain_glass", "tile": 6.0, "color": (0.31, 0.49, 0.57, 1.0), "rough": 0.12, "metal": 0.25},
    "mural_paint": {"tex": "mural_paint", "tile": 8.0, "color": (0.88, 0.48, 0.29, 1.0), "rough": 0.72, "metal": 0.0},
    "promenade_lawn": {"tex": "promenade_lawn", "tile": 2.0, "color": (0.43, 0.60, 0.28, 1.0), "rough": 0.85, "metal": 0.0},
    "pale_concrete": {"tex": None, "tile": 3.0, "color": (0.81, 0.79, 0.75, 1.0), "rough": 0.78, "metal": 0.0},
    "shop_glass": {"tex": None, "tile": 2.0, "color": (0.42, 0.54, 0.57, 1.0), "rough": 0.08, "metal": 0.15, "alpha": 0.45},
    "steel": {"tex": None, "tile": 2.0, "color": (0.48, 0.51, 0.53, 1.0), "rough": 0.38, "metal": 0.80},
    "timber_slat": {"tex": None, "tile": 2.0, "color": (0.60, 0.42, 0.26, 1.0), "rough": 0.55, "metal": 0.0},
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
        mname = item.get("material", "pale_concrete")
        if not floor and mname == "granite_paver":
            continue
        _add_box(
            _bm(mname),
            item["x"], item["y"], item["z"],
            item["w"], item["h"], item["d"],
            yaw=item.get("yaw", 0.0), rx=item.get("rx", 0.0), rz=item.get("rz", 0.0),
        )
        if lod == 0 and mname == "curtain_glass" and item["h"] > 12.0:
            # Roof coping on tall towers
            _add_box(_bm("steel"), item["x"], item["y"] + item["h"] * 0.5 + 0.15, item["z"],
                     item["w"] + 0.2, 0.3, item["d"] + 0.2)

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
            kind = v.get("kind", "sedan")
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

    if name == "granite_bench":
        _add_box(_bm("granite_paver"), 0.0, 0.25, 0.0, 2.40, 0.45, 0.80)
        _add_box(_bm("timber_slat"), 0.0, 0.76, -0.28, 2.36, 0.56, 0.16)
    elif name == "planter_box":
        _add_box(_bm("pale_concrete"), 0.0, 0.38, 0.0, 2.20, 0.76, 1.00)
        for sx in (-0.65, 0.0, 0.65):
            _add_cyl(_bm("promenade_lawn"), sx, 0.94, 0.0, 0.26, 0.32, segs=8)
    elif name == "art_block":
        _add_box(_bm("pale_concrete"), 0.0, 0.55, 0.0, 1.80, 1.10, 1.40)
        _add_box(_bm("mural_paint"), 0.0, 1.24, 0.0, 1.40, 0.32, 1.00)
    elif name == "road_barrier":
        _add_box(_bm("pale_concrete"), 0.0, 0.55, 0.0, 2.40, 1.10, 0.60)
    elif name == "cafe_set":
        _add_cyl(_bm("timber_slat"), 0.0, 0.74, 0.0, 0.45, 0.06, segs=10)
        _add_cyl(_bm("steel"), 0.0, 0.37, 0.0, 0.05, 0.74, segs=8)
        for cx in (-0.52, 0.52):
            _add_box(_bm("timber_slat"), cx, 0.45, 0.0, 0.36, 0.06, 0.36)
            _add_box(_bm("timber_slat"), cx * 1.12, 0.72, 0.0, 0.06, 0.52, 0.36)
        for cz in (-0.52, 0.52):
            _add_box(_bm("timber_slat"), 0.0, 0.45, cz, 0.36, 0.06, 0.36)
            _add_box(_bm("timber_slat"), 0.0, 0.72, cz * 1.12, 0.36, 0.52, 0.06)
    elif name == "bike_rack":
        _add_box(_bm("steel"), 0.0, 0.04, 0.0, 1.80, 0.08, 0.60)
        for bx in (-0.65, 0.0, 0.65):
            _add_box(_bm("steel"), bx, 0.52, 0.0, 0.08, 0.96, 0.50)
    elif name == "bin_pair":
        _add_box(_bm("steel"), -0.26, 0.55, 0.0, 0.44, 1.10, 0.60)
        _add_box(_bm("steel"), 0.26, 0.55, 0.0, 0.44, 1.10, 0.60)
    elif name == "glass_poster_stand":
        _add_box(_bm("steel"), 0.0, 0.95, 0.0, 1.20, 1.90, 0.30)
        _add_box(_bm("shop_glass"), 0.0, 1.00, 0.0, 1.08, 1.60, 0.26)
    elif name == "street_banner":
        _add_box(_bm("mural_paint"), 0.0, 1.20, 0.0, 0.80, 2.40, 0.10)
    elif name == "shrub":
        _add_cyl(_bm("promenade_lawn"), 0.0, 0.60, 0.0, 0.78, 1.20, segs=10)
    elif name == "sedan":
        _add_box(_bm("steel"), 0.0, 0.52, 0.0, 1.88, 0.55, 4.48)
        _add_box(_bm("curtain_glass"), 0.0, 1.14, -0.15, 1.56, 0.58, 2.10)
        for wx in (-0.88, 0.88):
            for wz in (-1.35, 1.35):
                _add_cyl(_bm("steel"), wx, 0.34, wz, 0.34, 0.22, segs=12, rot_euler=(0.0, math.pi * 0.5, 0.0))
    elif name == "city_bus":
        _add_box(_bm("pale_concrete"), 0.0, 1.65, 0.0, 2.48, 2.60, 8.98)
        _add_box(_bm("curtain_glass"), 0.0, 2.00, 0.0, 2.50, 1.10, 8.40)
        for wx in (-1.16, 1.16):
            for wz in (-2.80, 2.80):
                _add_cyl(_bm("steel"), wx, 0.45, wz, 0.45, 0.28, segs=12, rot_euler=(0.0, math.pi * 0.5, 0.0))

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
            out.append({"x": gx, "y": 5.5, "z": gz, "color": (1.0, 0.90, 0.78), "power": 150.0})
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
