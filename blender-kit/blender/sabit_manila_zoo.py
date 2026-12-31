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
STAGE = os.path.join(KIT, "stages", "manila_zoo")
TEX_DIR = os.path.join(KIT, "textures")
GLB_DIR = os.path.join(STAGE, "glb")
MODULES_PATH = os.path.join(STAGE, "blockout", "modules.json")

PROPS = {
    "rock", "log_bench", "concrete_planter", "feed_crates",
    "ticket_box", "drink_cooler", "info_board", "glass_terrarium",
    "fern_clump", "hanging_vine", "tram_cart", "food_truck",
}

PROP_LIST = [
    ("rock", (2.0, 1.3, 1.6)),
    ("log_bench", (2.4, 1.05, 0.8)),
    ("concrete_planter", (2.4, 1.1, 1.0)),
    ("feed_crates", (1.4, 1.4, 1.2)),
    ("ticket_box", (1.2, 2.0, 1.2)),
    ("drink_cooler", (1.0, 1.2, 0.8)),
    ("info_board", (1.6, 1.8, 0.2)),
    ("glass_terrarium", (1.4, 1.5, 0.6)),
    ("fern_clump", (1.2, 0.9, 1.2)),
    ("hanging_vine", (2.0, 3.0, 0.4)),
    ("tram_cart", (1.6, 2.1, 4.6)),
    ("food_truck", (2.1, 2.8, 5.4)),
]

SHEET = {
    "title": "MANILA ZOO",
    "under": "Empty rock enclosures, viewing decks, lagoon island, and botanical walks.",
    "times": {
        "humid_morning": "Warm misty morning over the green lagoon",
        "hard_noon": "Bright tropical noon with dappled leaf shadow",
    },
    "close_time": "hard_noon",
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
        ("Stamped zoo path", (2.0, -5.0, 1.6), (2.0, 0.0, 0.0), 35),
        ("Carved rockwork", (-19.5, -4.0, 2.2), (-24.1, -4.0, 2.0), 35),
        ("Lagoon & jungle litter", (-4.0, -4.0, 2.4), (2.0, 0.0, 0.0), 35),
    ],
}

MAT_MAP = {
    "zoo_path": "zoo_path",
    "plaster": "zoo_path",
    "rockwork": "rockwork",
    "mesh_steel": "mesh_steel",
    "zoo_soil": "jungle_litter",
    "jungle_litter": "jungle_litter",
    "bark": "jungle_litter",
    "timber": "jungle_litter",
    "thatch": "jungle_litter",
    "viewing_glass": "viewing_glass",
    "lagoon": "lagoon",
    "leaf": "leaf",
    "leaf_dark": "leaf",
    "sign": "leaf",
}

MAT_SPECS = {
    "zoo_path": {"tex": "zoo_path", "tile": 3.0, "color": (0.65, 0.58, 0.49, 1.0), "rough": 0.76, "metal": 0.0},
    "rockwork": {"tex": "rockwork", "tile": 4.0, "color": (0.55, 0.52, 0.45, 1.0), "rough": 0.82, "metal": 0.0},
    "mesh_steel": {"tex": "mesh_steel", "tile": 1.0, "color": (0.43, 0.48, 0.44, 1.0), "rough": 0.55, "metal": 0.65},
    "jungle_litter": {"tex": "jungle_litter", "tile": 2.0, "color": (0.44, 0.36, 0.26, 1.0), "rough": 0.84, "metal": 0.0},
    "viewing_glass": {"tex": None, "tile": 2.0, "color": (0.50, 0.65, 0.64, 1.0), "rough": 0.08, "metal": 0.12, "alpha": 0.45},
    "lagoon": {"tex": None, "tile": 4.0, "color": (0.24, 0.42, 0.36, 1.0), "rough": 0.10, "metal": 0.05, "alpha": 0.82},
    "leaf": {"tex": None, "tile": 2.0, "color": (0.24, 0.48, 0.21, 1.0), "rough": 0.65, "metal": 0.0},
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
        canon = "rockwork"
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


def _add_sphere(bm, cx, cy, cz, w, h, d, segs=10):
    b_center = Vector(_b_pos(cx, cy, cz))
    scale = Matrix.Diagonal((w * 0.5, d * 0.5, h * 0.5, 1.0))
    mat = Matrix.Translation(b_center) @ scale
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=mat)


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
            canon = "rockwork"
        if canon not in bms:
            bms[canon] = bmesh.new()
        return bms[canon]

    for item in data.get("items", []):
        mname = item.get("material", "zoo_path")
        if not floor and mname == "zoo_path":
            continue
        shp = item.get("shape", "box")
        if shp in ("sphere", "dome"):
            _add_sphere(_bm(mname), item["x"], item["y"], item["z"], item["w"], item["h"], item["d"])
        elif shp == "cylinder":
            _add_cyl(_bm(mname), item["x"], item["y"], item["z"], max(item["w"], item["d"]) * 0.5, item["h"], segs=10)
        else:
            _add_box(
                _bm(mname),
                item["x"], item["y"], item["z"],
                item["w"], item["h"], item["d"],
                yaw=item.get("yaw", 0.0), rx=item.get("rx", 0.0), rz=item.get("rz", 0.0),
            )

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
            kind = v.get("kind", "tram_cart")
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
            canon = "rockwork"
        if canon not in bms:
            bms[canon] = bmesh.new()
        return bms[canon]

    if name == "rock":
        _add_sphere(_bm("rockwork"), 0.0, 0.65, 0.0, 2.0, 1.3, 1.6)
    elif name == "log_bench":
        _add_cyl(_bm("jungle_litter"), 0.0, 0.45, 0.0, 0.40, 2.40, segs=10, rot_euler=(0.0, math.pi * 0.5, 0.0))
        _add_box(_bm("rockwork"), -0.9, 0.18, 0.0, 0.30, 0.36, 0.70)
        _add_box(_bm("rockwork"), 0.9, 0.18, 0.0, 0.30, 0.36, 0.70)
        _add_box(_bm("jungle_litter"), 0.0, 0.85, -0.32, 2.36, 0.40, 0.16)
    elif name == "concrete_planter":
        _add_box(_bm("zoo_path"), 0.0, 0.38, 0.0, 2.40, 0.76, 1.00)
        for sx in (-0.75, 0.0, 0.75):
            _add_cyl(_bm("leaf"), sx, 0.94, 0.0, 0.26, 0.32, segs=8)
    elif name == "feed_crates":
        _add_box(_bm("jungle_litter"), -0.32, 0.45, 0.0, 0.72, 0.90, 1.15)
        _add_box(_bm("jungle_litter"), 0.36, 0.70, 0.0, 0.68, 1.40, 1.10)
    elif name == "ticket_box":
        _add_box(_bm("jungle_litter"), 0.0, 1.00, 0.0, 1.20, 2.00, 1.20)
        _add_box(_bm("viewing_glass"), 0.0, 1.25, 0.58, 0.90, 0.70, 0.06)
    elif name == "drink_cooler":
        _add_box(_bm("leaf"), 0.0, 0.60, 0.0, 1.00, 1.20, 0.80)
    elif name == "info_board":
        _add_box(_bm("jungle_litter"), 0.0, 0.90, 0.0, 1.60, 1.80, 0.20)
    elif name == "glass_terrarium":
        _add_box(_bm("rockwork"), 0.0, 0.35, 0.0, 1.40, 0.70, 0.60)
        _add_box(_bm("viewing_glass"), 0.0, 1.10, 0.0, 1.36, 0.80, 0.56)
    elif name == "fern_clump":
        _add_sphere(_bm("leaf"), 0.0, 0.45, 0.0, 1.20, 0.90, 1.20)
    elif name == "hanging_vine":
        for vx in (-0.7, 0.0, 0.7):
            _add_box(_bm("leaf"), vx, 1.50, 0.0, 0.28, 3.00, 0.36)
    elif name == "tram_cart":
        _add_box(_bm("leaf"), 0.0, 0.52, 0.0, 1.58, 0.62, 4.58)
        _add_box(_bm("jungle_litter"), 0.0, 2.02, 0.0, 1.56, 0.16, 4.50)
        for px in (-0.72, 0.72):
            for pz in (-2.0, 0.0, 2.0):
                _add_box(_bm("mesh_steel"), px, 1.35, pz, 0.06, 1.30, 0.06)
        for wx in (-0.76, 0.76):
            for wz in (-1.40, 1.40):
                _add_cyl(_bm("mesh_steel"), wx, 0.28, wz, 0.28, 0.16, segs=10, rot_euler=(0.0, math.pi * 0.5, 0.0))
    elif name == "food_truck":
        _add_box(_bm("zoo_path"), 0.0, 1.48, 0.0, 2.08, 2.20, 5.38)
        _add_box(_bm("leaf"), 0.0, 2.68, 0.0, 2.04, 0.22, 5.30)
        for wx in (-0.98, 0.98):
            for wz in (-1.65, 1.65):
                _add_cyl(_bm("mesh_steel"), wx, 0.38, wz, 0.38, 0.24, segs=12, rot_euler=(0.0, math.pi * 0.5, 0.0))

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
    return []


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
