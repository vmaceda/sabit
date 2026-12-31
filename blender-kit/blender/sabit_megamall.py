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
STAGE = os.path.join(KIT, "stages", "megamall")
TEX_DIR = os.path.join(KIT, "textures")
GLB_DIR = os.path.join(STAGE, "glb")
MODULES_PATH = os.path.join(STAGE, "blockout", "modules.json")

PROPS = {
    "kiosk", "marble_bench", "planter_box", "sale_bin", "mannequin_group",
    "perfume_case", "arcade_cabinet", "popcorn_cart", "sale_banner",
    "hanging_sign", "display_car", "food_cart",
}

PROP_LIST = [
    ("kiosk", (2.4, 1.2, 1.4)),
    ("marble_bench", (2.4, 1.05, 0.9)),
    ("planter_box", (2.2, 1.1, 1.0)),
    ("sale_bin", (1.6, 1.0, 1.2)),
    ("mannequin_group", (1.4, 1.9, 0.8)),
    ("perfume_case", (1.2, 1.4, 0.6)),
    ("arcade_cabinet", (0.8, 1.8, 0.9)),
    ("popcorn_cart", (1.2, 1.7, 0.8)),
    ("sale_banner", (2.4, 3.0, 0.1)),
    ("hanging_sign", (2.0, 0.8, 0.2)),
    ("display_car", (1.9, 1.5, 4.4)),
    ("food_cart", (1.6, 1.9, 1.1)),
]

SHEET = {
    "title": "MEGAMALL",
    "under": "Ice rink under three floors of galleries.",
    "times": {
        "open_day": "Daylight skylight and gallery lamps",
        "closing_time": "Evening sky, every third lamp on",
    },
    "close_time": "open_day",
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
        ("Terrazzo & brass strips", (2.0, -5.0, 1.6), (2.0, 0.0, 0.0), 35),
        ("Barcode facade panels", (-19.5, -4.0, 2.2), (-24.1, -4.0, 2.0), 35),
        ("Skating rink ice", (-4.0, -4.0, 2.4), (2.0, 0.0, 0.0), 35),
    ],
}

# Map blockout material names to <= 8 canonical material names (matching texture sets where available)
MAT_MAP = {
    "terrazzo": "terrazzo",
    "gallery": "terrazzo",
    "mall_wall": "barcode_panel",
    "stripe": "barcode_panel",
    "ice": "ice_rink",
    "ceiling": "ceiling_grid",
    "shop_glass": "shop_glass",
    "rail_glass": "shop_glass",
    "glass_roof": "glass_roof",
    "steel": "steel",
    "sign": "sign",
    "planter": "steel",
}

MAT_SPECS = {
    "terrazzo": {"tex": "terrazzo", "tile": 3.0, "color": (0.78, 0.77, 0.74, 1.0), "rough": 0.25, "metal": 0.05},
    "barcode_panel": {"tex": "barcode_panel", "tile": 4.0, "color": (0.85, 0.84, 0.82, 1.0), "rough": 0.42, "metal": 0.35},
    "ice_rink": {"tex": "ice_rink", "tile": 4.0, "color": (0.84, 0.92, 0.95, 1.0), "rough": 0.15, "metal": 0.0},
    "ceiling_grid": {"tex": "ceiling_grid", "tile": 2.4, "color": (0.87, 0.86, 0.84, 1.0), "rough": 0.85, "metal": 0.1},
    "shop_glass": {"tex": None, "tile": 2.0, "color": (0.28, 0.42, 0.48, 1.0), "rough": 0.08, "metal": 0.15, "alpha": 0.45},
    "glass_roof": {"tex": None, "tile": 4.0, "color": (0.74, 0.83, 0.86, 1.0), "rough": 0.10, "metal": 0.05, "alpha": 0.32},
    "steel": {"tex": None, "tile": 2.0, "color": (0.36, 0.39, 0.42, 1.0), "rough": 0.38, "metal": 0.80},
    "sign": {"tex": None, "tile": 2.0, "color": (0.16, 0.36, 0.56, 1.0), "rough": 0.30, "metal": 0.10, "emit": (0.22, 0.46, 0.72, 1.0), "emit_strength": 1.6},
}


def _pt(p):
    if isinstance(p, dict):
        return float(p["x"]), float(p["y"]), float(p["z"])
    return float(p[0]), float(p[1]), float(p[2])


def _b_pos(x, y, z):
    # Game (X, Y_up, Z) -> Blender (X, -Z, Y_up)
    return (x, -z, y)


def _get_mat(name, use_textures=True):
    canon = MAT_MAP.get(name, name)
    if canon not in MAT_SPECS:
        canon = "steel"
    mat_name = canon if use_textures else f"{canon}_glb"
    if mat_name in bpy.data.materials:
        return bpy.data.materials[mat_name]
    spec = MAT_SPECS[canon]
    mat = bpy.data.materials.new(canon)
    mat.name = canon if use_textures else canon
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


def _add_box(bm, cx, cy, cz, w, h, d, yaw=0.0, rx=0.0, rz=0.0, mat_idx=0):
    # Builds a box in Blender coordinates from game (x, y_up, z) + sizes (w, h_up, d)
    b_center = Vector(_b_pos(cx, cy, cz))
    rot = Euler((rx, -rz, -yaw), "XYZ").to_matrix().to_4x4()
    scale = Matrix.Diagonal((w, d, h, 1.0))
    mat = Matrix.Translation(b_center) @ rot @ scale
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = set(res["verts"])
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx


def _add_cyl(bm, cx, cy, cz, r, h, segs=12, mat_idx=0, rot_euler=(0.0, 0.0, 0.0)):
    b_center = Vector(_b_pos(cx, cy, cz))
    rot = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    mat = Matrix.Translation(b_center) @ rot
    res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r, radius2=r, depth=h, matrix=mat
    )
    verts = set(res["verts"])
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx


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

    # Group geometry by canonical material name (at most 8 materials)
    bms = {}
    def _bm(mat_name):
        canon = MAT_MAP.get(mat_name, mat_name)
        if canon not in MAT_SPECS:
            canon = "steel"
        if canon not in bms:
            bms[canon] = bmesh.new()
        return bms[canon]

    for item in data.get("items", []):
        mname = item.get("material", "mall_wall")
        if not floor and mname == "terrazzo":
            continue
        bm = _bm(mname)
        _add_box(
            bm,
            item["x"], item["y"], item["z"],
            item["w"], item["h"], item["d"],
            yaw=item.get("yaw", 0.0), rx=item.get("rx", 0.0), rz=item.get("rz", 0.0),
        )
        # Architectural details at LOD 0 and LOD 1
        if lod <= 1:
            if mname == "mall_wall" and item["h"] > 8.0 and item["w"] > 2.5 and item["d"] > 2.5:
                # Add ceiling_grid soffit band & parapet coping
                _add_box(_bm("ceiling_grid"), item["x"], item["y"] + item["h"] * 0.5 - 0.12, item["z"],
                         item["w"] * 0.98, 0.18, item["d"] * 0.98)
            elif mname == "sign" and lod == 0:
                # Steel frame around sign band
                _add_box(_bm("steel"), item["x"], item["y"] + item["h"] * 0.5 + 0.04, item["z"],
                         item["w"], 0.06, item["d"] + 0.04)
            elif mname == "gallery" and lod == 0:
                # Under-gallery ceiling_grid soffit + steel fascia trim
                _add_box(_bm("ceiling_grid"), item["x"], item["y"] - 0.16, item["z"],
                         item["w"] * 0.98, 0.08, item["d"] * 0.98)
            elif mname == "rail_glass" and lod == 0:
                # Steel top handrail on glass balustrades
                _add_box(_bm("steel"), item["x"], item["y"] + item["h"] * 0.5 + 0.03, item["z"],
                         max(item["w"], 0.08), 0.06, max(item["d"], 0.08))
            elif mname == "ice" and lod == 0:
                # Rink dasher board trim
                _add_box(_bm("steel"), item["x"], item["y"] + 0.06, item["z"] - item["d"] * 0.5,
                         item["w"], 0.12, 0.12)
                _add_box(_bm("steel"), item["x"], item["y"] + 0.06, item["z"] + item["d"] * 0.5,
                         item["w"], 0.12, 0.12)

    # Add skylight mullions on glass_roof at LOD 0
    if lod == 0:
        for item in data.get("items", []):
            if item.get("material") == "glass_roof":
                w, d = item["w"], item["d"]
                step = 8.0
                x_cur = item["x"] - w * 0.5 + step * 0.5
                while x_cur < item["x"] + w * 0.5 - 1.0:
                    _add_box(_bm("steel"), x_cur, item["y"] - 0.08, item["z"], 0.18, 0.18, d)
                    x_cur += step

    # Build one mesh object per material (joined by material)
    created_objs = []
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
        created_objs.append(obj)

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
            kind = v.get("kind", "display_car")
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

    if name == "kiosk":
        _add_box(_bm("barcode_panel"), 0.0, 0.55, 0.0, 2.35, 1.10, 1.35)
        _add_box(_bm("sign"), 0.0, 1.14, 0.0, 2.40, 0.12, 1.40)
        _add_box(_bm("steel"), 0.0, 0.05, 0.0, 2.25, 0.10, 1.25)
    elif name == "marble_bench":
        _add_box(_bm("terrazzo"), 0.0, 0.25, 0.0, 2.35, 0.45, 0.85)
        _add_box(_bm("terrazzo"), 0.0, 0.76, -0.32, 2.30, 0.56, 0.22)
        _add_box(_bm("steel"), 0.0, 0.48, 0.0, 2.40, 0.06, 0.90)
    elif name == "planter_box":
        _add_box(_bm("terrazzo"), 0.0, 0.38, 0.0, 2.20, 0.76, 1.00)
        _add_box(_bm("steel"), 0.0, 0.78, 0.0, 2.24, 0.06, 1.04)
        for sx in (-0.65, 0.0, 0.65):
            _add_cyl(_bm("sign"), sx, 0.95, 0.0, 0.26, 0.32, segs=8)
    elif name == "sale_bin":
        _add_box(_bm("barcode_panel"), 0.0, 0.42, 0.0, 1.56, 0.84, 1.16)
        _add_box(_bm("sign"), 0.0, 0.92, 0.0, 1.60, 0.16, 1.20)
    elif name == "mannequin_group":
        _add_box(_bm("terrazzo"), 0.0, 0.06, 0.0, 1.40, 0.12, 0.80)
        for sx in (-0.36, 0.36):
            _add_cyl(_bm("barcode_panel"), sx, 0.75, 0.0, 0.14, 1.20, segs=8)
            _add_cyl(_bm("barcode_panel"), sx, 1.62, 0.0, 0.10, 0.36, segs=8)
    elif name == "perfume_case":
        _add_box(_bm("terrazzo"), 0.0, 0.35, 0.0, 1.20, 0.70, 0.60)
        _add_box(_bm("shop_glass"), 0.0, 1.05, 0.0, 1.16, 0.70, 0.56)
        _add_box(_bm("steel"), 0.0, 1.38, 0.0, 1.20, 0.05, 0.60)
    elif name == "arcade_cabinet":
        _add_box(_bm("steel"), 0.0, 0.90, 0.0, 0.80, 1.80, 0.90)
        _add_box(_bm("sign"), 0.0, 1.30, 0.38, 0.68, 0.52, 0.16)
        _add_box(_bm("barcode_panel"), 0.0, 0.88, 0.42, 0.72, 0.16, 0.24)
    elif name == "popcorn_cart":
        _add_box(_bm("sign"), 0.0, 0.45, 0.0, 1.16, 0.80, 0.76)
        _add_box(_bm("shop_glass"), 0.0, 1.22, 0.0, 1.10, 0.72, 0.70)
        _add_box(_bm("steel"), 0.0, 1.64, 0.0, 1.20, 0.12, 0.80)
    elif name == "sale_banner":
        _add_box(_bm("sign"), 0.0, 1.50, 0.0, 2.36, 2.90, 0.08)
        _add_box(_bm("steel"), 0.0, 2.96, 0.0, 2.40, 0.08, 0.10)
    elif name == "hanging_sign":
        _add_box(_bm("sign"), 0.0, 0.40, 0.0, 2.00, 0.76, 0.18)
        _add_box(_bm("steel"), -0.75, 0.76, 0.0, 0.06, 0.10, 0.06)
        _add_box(_bm("steel"), 0.75, 0.76, 0.0, 0.06, 0.10, 0.06)
    elif name == "display_car":
        # Low-poly showroom car (~200 tris)
        _add_box(_bm("steel"), 0.0, 0.52, 0.0, 1.88, 0.55, 4.38)
        _add_box(_bm("sign"), 0.0, 0.62, 0.0, 1.84, 0.46, 4.28)
        _add_box(_bm("shop_glass"), 0.0, 1.14, -0.15, 1.56, 0.58, 2.10)
        for wx in (-0.88, 0.88):
            for wz in (-1.35, 1.35):
                _add_cyl(_bm("steel"), wx, 0.34, wz, 0.34, 0.22, segs=12, rot_euler=(0.0, math.pi * 0.5, 0.0))
    elif name == "food_cart":
        _add_box(_bm("barcode_panel"), 0.0, 0.50, 0.0, 1.58, 0.90, 1.08)
        _add_box(_bm("sign"), 0.0, 1.82, 0.0, 1.60, 0.16, 1.10)
        for px in (-0.72, 0.72):
            for pz in (-0.46, 0.46):
                _add_box(_bm("steel"), px, 1.35, pz, 0.06, 0.85, 0.06)
        for wx in (-0.76, 0.76):
            _add_cyl(_bm("steel"), wx, 0.18, 0.0, 0.18, 0.08, segs=10, rot_euler=(0.0, math.pi * 0.5, 0.0))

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
            out.append({"x": gx, "y": 14.0, "z": gz, "color": (1.0, 0.96, 0.90), "power": 180.0})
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
