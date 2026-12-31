import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
TEX_DIR = os.path.join(KIT, "textures")
BOARD_DIR = os.path.join(TEX_DIR, "boards")

if "--swatches" not in sys.argv:
    sys.path.insert(0, HERE)
    import numpy as np
    from PIL import Image, ImageDraw
    import generate_textures as gt


SIZE = 2048


def _save_set(name, h_m, color, rough, metal, tile_m, note):
    gt.TILE = float(tile_m)
    gt.PX = gt.TILE / gt.N
    gt.save(TEX_DIR, name, h_m, color, rough, metal, note)


def make_marble_inlay():
    y, x = gt.yy, gt.xx
    base = gt.spectral(8101, beta=2.1, lo=2, hi=128)
    vein = gt.spectral(8102, beta=1.8, lo=4, hi=256)
    vein_line = gt.smooth(0.14, 0.02, np.abs(np.sin((x * 3.0 + y * 2.0 + vein * 1.8) * math.pi)))

    # Inlaid concentric darker marble circles centered at (0.5, 0.5)
    r_c = np.hypot(x - 0.5, y - 0.5)
    ring1 = gt.smooth(0.018, 0.004, np.abs(r_c - 0.24))
    ring2 = gt.smooth(0.012, 0.003, np.abs(r_c - 0.38))
    dot_c = gt.smooth(0.08, 0.06, r_c)
    inlay = np.maximum(np.maximum(ring1, ring2), dot_c)

    # Dullness along walking lines (vertical center band)
    walk_line = np.exp(-((x - 0.5) ** 2) * 14.0)
    scuff = gt.spectral(8103, beta=1.5, lo=16, hi=512)

    col = gt.ramp(base, (0.0, "#bfb199"), (0.55, "#cfc3ae"), (1.0, "#e2d7c4"))
    col = gt.mix(col, gt.hexc("#9c8a6e"), vein_line * 0.45)
    col = gt.mix(col, gt.hexc("#8f7c5f"), inlay * 0.78)
    col = col * (1.0 - 0.04 * scuff[..., None])

    fine = gt.spectral(8104, beta=1.4, lo=64, hi=900)
    h_norm = 0.52 + 0.16 * (base - 0.5) - 0.32 * ring1 - 0.24 * ring2 + 0.22 * (fine - 0.5)
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.0022

    r = np.clip(0.14 + 0.14 * walk_line + 0.10 * scuff + 0.04 * inlay, 0.12, 0.40)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("marble_inlay", h_m, col, r, m, 4.0, "Cream marble with brown veins and inlaid circles")


def make_timber_slat():
    y, x = gt.yy, gt.xx
    # 6 cm wide slats on a 2.0 m tile -> ~32 slats across x
    n_slats = 32
    sx = (x * n_slats + 0.5) % 1.0
    slat_id = (np.floor(x * n_slats + 0.5).astype(np.int32)) % n_slats
    gap = gt.smooth(0.14, 0.05, np.minimum(sx, 1.0 - sx))

    grain = gt.spectral(8201, beta=2.0, lo=4, hi=512, stretch=(6.0, 0.4))
    slat_var = ((slat_id * 37 % 17) / 17.0 - 0.5) * 0.14
    bleach = np.exp(-((y - 0.5) ** 2) * 3.0) * 0.15  # smooth periodic tonal variation

    col = gt.ramp(np.clip(grain + slat_var, 0.0, 1.0), (0.0, "#5a3a24"), (0.55, "#8a5f3c"), (1.0, "#b08a62"))
    col = gt.mix(col, gt.hexc("#b08a62"), bleach)
    col = gt.mix(col, gt.hexc("#221710"), gap * 0.85)

    h_norm = 0.82 * (1.0 - gap) + 0.12 * grain * (1.0 - gap)
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.03

    r = np.clip(0.48 + 0.22 * grain + 0.18 * gap, 0.45, 0.75)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("timber_slat", h_m, col, r, m, 2.0, "Vertical hardwood slats with dark shadow gaps")


def make_green_wall():
    y, x = gt.yy, gt.xx
    # Organic overlapping leaf clusters via multi-scale Worley + spectral noise
    d1, id1 = gt.worley(8301, 420, warp=0.08, k=1)
    d2, id2 = gt.worley(8302, 1100, warp=0.06, k=1)
    leaf_noise = gt.spectral(8303, beta=1.8, lo=8, hi=512)
    brown_patch = gt.spectral(8304, beta=2.2, lo=3, hi=32)

    felt_mask = gt.smooth(0.55, 0.82, np.minimum(d1[..., 0], d2[..., 0]))
    lush = np.clip(1.0 - d2[..., 0] * 0.7 + (leaf_noise - 0.5) * 0.35, 0.0, 1.0)

    col = gt.ramp(lush, (0.0, "#2f5226"), (0.55, "#4c7f3a"), (1.0, "#86a85a"))
    # Occasional dry brown leaves
    dry = gt.smooth(0.76, 0.88, brown_patch) * (1.0 - felt_mask)
    col = gt.mix(col, gt.hexc("#6b5838"), dry * 0.75)
    # Dark wet felt pockets between plants
    col = gt.mix(col, gt.hexc("#1c1e1a"), felt_mask * 0.85)

    h_norm = (1.0 - felt_mask) * (0.45 + 0.50 * (1.0 - d2[..., 0])) + 0.08 * leaf_noise
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.15

    r = np.clip(0.58 + 0.24 * felt_mask + 0.12 * leaf_noise, 0.55, 0.90)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("green_wall", h_m, col, r, m, 2.0, "Living wall of ferns and pothos in felt pockets")


def make_plaster_sand():
    y, x = gt.yy, gt.xx
    trowel = gt.spectral(8401, beta=2.1, lo=3, hi=256)
    fine = gt.spectral(8402, beta=1.5, lo=24, hi=900)
    scuff = gt.spectral(8403, beta=1.7, lo=8, hi=256) * np.exp(-((y - 0.5) ** 2) * 10.0)

    col = gt.ramp(trowel, (0.0, "#c2b498"), (0.55, "#dccfb9"), (1.0, "#e8decc"))
    col = col * (0.96 + 0.06 * fine[..., None]) * (1.0 - 0.10 * scuff[..., None])

    h_norm = 0.50 + 0.30 * (trowel - 0.5) + 0.20 * (fine - 0.5)
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.004

    r = np.clip(0.74 + 0.12 * fine + 0.06 * scuff, 0.70, 0.90)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("plaster_sand", h_m, col, r, m, 3.0, "Fine sand-coloured interior plaster")


def make_boards(swatch_dir):
    os.makedirs(BOARD_DIR, exist_ok=True)
    for name in ["marble_inlay", "timber_slat", "green_wall", "plaster_sand"]:
        d = os.path.join(TEX_DIR, name)
        col = Image.open(os.path.join(d, f"{name}_basecolor.jpg")).convert("RGB")
        h = Image.open(os.path.join(d, f"{name}_height.png")).convert("RGB")
        n = Image.open(os.path.join(d, f"{name}_normal_gl.png")).convert("RGB")
        r = Image.open(os.path.join(d, f"{name}_roughness.jpg")).convert("RGB")
        ao = Image.open(os.path.join(d, f"{name}_ao.jpg")).convert("RGB")
        sw = Image.open(os.path.join(swatch_dir, f"{name}.jpg")).convert("RGB")

        board = Image.new("RGB", (2400, 1600), (22, 23, 25))
        draw = ImageDraw.Draw(board)

        tile_sz = 300
        for row in range(3):
            for col_i in range(3):
                board.paste(col.resize((tile_sz, tile_sz), Image.Resampling.LANCZOS),
                            (40 + col_i * tile_sz, 120 + row * tile_sz))

        board.paste(sw.resize((640, 640), Image.Resampling.LANCZOS), (990, 120))

        maps = [
            ("Basecolor", col),
            ("Normal", n),
            ("Height", h),
            ("Roughness", r),
            ("AO", ao),
        ]
        for idx, (label, img) in enumerate(maps):
            px = 40 + idx * 465
            py = 1080
            board.paste(img.resize((420, 420), Image.Resampling.LANCZOS), (px, py))
            draw.text((px, py - 28), label, fill=(220, 220, 220))

        draw.text((40, 40), f"GLORIETTA TEXTURE BOARD: {name}", fill=(240, 240, 240))
        draw.text((40, 86), "3x3 Tiled Basecolor", fill=(200, 200, 200))
        draw.text((990, 86), "Cycles Lit Swatch", fill=(200, 200, 200))
        board.save(os.path.join(BOARD_DIR, f"{name}_board.jpg"), quality=92)


def render_swatches(swatch_dir):
    import bpy
    os.makedirs(swatch_dir, exist_ok=True)
    for name in ["marble_inlay", "timber_slat", "green_wall", "plaster_sand"]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 24
        scene.render.resolution_x = 640
        scene.render.resolution_y = 640

        bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0, 0, 0))
        slab = bpy.context.active_object
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        d = os.path.join(TEX_DIR, name)
        def _img(suffix, cs="sRGB"):
            node = nt.nodes.new("ShaderNodeTexImage")
            node.image = bpy.data.images.load(os.path.join(d, f"{name}_{suffix}.jpg" if suffix != "normal_gl" else f"{name}_normal_gl.png"))
            node.image.colorspace_settings.name = cs
            return node

        nt.links.new(_img("basecolor", "sRGB").outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(_img("roughness", "Non-Color").outputs["Color"], bsdf.inputs["Roughness"])
        nt.links.new(_img("metallic", "Non-Color").outputs["Color"], bsdf.inputs["Metallic"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(_img("normal_gl", "Non-Color").outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        slab.data.materials.append(mat)

        bpy.ops.object.light_add(type="SUN", location=(2, -2, 4))
        sun = bpy.context.active_object
        sun.data.energy = 3.2
        sun.rotation_euler = (0.7, 0.2, 0.5)

        bpy.ops.object.camera_add(location=(0.0, -2.0, 2.2))
        cam = bpy.context.active_object
        cam.rotation_euler = (0.75, 0.0, 0.0)
        scene.camera = cam
        scene.render.filepath = os.path.join(swatch_dir, f"{name}.jpg")
        scene.render.image_settings.file_format = "JPEG"
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "--swatches" in sys.argv:
        idx = sys.argv.index("--swatches")
        render_swatches(sys.argv[idx + 1])
    elif "--boards" in sys.argv:
        idx = sys.argv.index("--boards")
        make_boards(sys.argv[idx + 1])
    else:
        make_marble_inlay()
        make_timber_slat()
        make_green_wall()
        make_plaster_sand()
