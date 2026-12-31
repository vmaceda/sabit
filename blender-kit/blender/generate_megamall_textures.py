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


def make_terrazzo():
    y, x = gt.yy, gt.xx
    base_var = gt.spectral(7102, beta=2.0, lo=2, hi=128)
    vein = gt.spectral(7103, beta=2.2, lo=4, hi=256)

    c_main = gt.hexc("#c9c6bf")
    c_light = gt.hexc("#e2dfd8")
    c_grey = gt.hexc("#9a968c")
    c_gold = np.array([0.55, 0.36, 0.11], dtype=gt.F)
    c_brass = np.array([0.58, 0.38, 0.10], dtype=gt.F)

    col = gt.ramp(base_var, (0.0, "#b8b4ac"), (0.55, "#c9c6bf"), (1.0, "#e2dfd8"))
    col = col * (0.97 + 0.06 * vein[..., None])

    # Terrazzo chips (Worley cells) + subtle chip relief so normal map has crisp detail
    chip_h = np.zeros((SIZE, SIZE), dtype=gt.F)
    for count, thresh, chip_c, s in [
        (900, 0.36, c_grey, 7110),
        (1600, 0.34, c_light, 7111),
        (1200, 0.25, c_gold, 7112),
        (2400, 0.30, c_grey * 0.82, 7113),
    ]:
        d, _ = gt.worley(s, count, warp=0.015, k=1)
        mask = gt.smooth(thresh, thresh * 0.55, d[..., 0])
        col = gt.mix(col, chip_c, mask)
        chip_h = np.maximum(chip_h, mask * 0.35)

    # Brass divider strips every 1.5 m (tile_m = 3.0 m)
    strip_w = 0.0045
    gx = np.minimum(np.abs(x - 0.25), np.abs(x - 0.75))
    gy = np.minimum(np.abs(y - 0.25), np.abs(y - 0.75))
    g_min = np.minimum(gx, gy)
    brass_mask = gt.smooth(strip_w, strip_w * 0.4, g_min)

    scuff = gt.spectral(7120, beta=1.6, lo=8, hi=512)
    fine_grain = gt.spectral(7121, beta=1.4, lo=64, hi=900)
    wheel = gt.smooth(0.04, 0.01, np.abs(np.sin(x * math.pi * 6.0 + scuff * 1.4)))
    wear_center = np.exp(-((x - 0.5) ** 2 + (y - 0.5) ** 2) * 3.5)

    h_norm = 0.45 + 0.18 * (base_var - 0.5) + 0.22 * chip_h + 0.25 * (fine_grain - 0.5) - 0.35 * brass_mask - 0.12 * wheel
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.0022

    col = gt.mix(col, c_brass, brass_mask)
    col = col * (1.0 - 0.06 * scuff[..., None]) * (1.0 - 0.08 * wheel[..., None])

    r = 0.15 + 0.18 * scuff + 0.06 * (1.0 - wear_center) + 0.05 * wheel
    r = r * (1.0 - brass_mask) + 0.22 * brass_mask
    r = np.clip(r, 0.12, 0.40)

    m = brass_mask * 0.92
    _save_set("terrazzo", h_m, col, r, m, 3.0, "Polished pale terrazzo with brass divider strips")


def make_barcode_panel():
    y, x = gt.yy, gt.xx
    c_white = gt.hexc("#dcdad4")
    c_silver = gt.hexc("#aeb4b8")
    c_bright = gt.hexc("#f0efec")

    edges = np.array([0.0, 0.04, 0.11, 0.14, 0.23, 0.28, 0.35, 0.38, 0.49, 0.54,
                      0.61, 0.66, 0.72, 0.79, 0.83, 0.92, 0.96, 1.0], dtype=gt.F)
    # First and last stripe share the same material (0) so x=0 and x=1 wrap seamlessly
    is_silver = np.array([0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 0], dtype=gt.F)
    stripe_idx = np.clip(np.searchsorted(edges, x, side="right") - 1, 0, len(is_silver) - 1)
    silver_mask = is_silver[stripe_idx]

    # Put joints inside the tile (at edges[1:-1] and y=0.25, 0.75) so seams stay flat across 0/1
    dist_v = np.min(np.abs(x[..., None] - edges[None, None, 1:-1]), axis=-1)
    dist_h = np.minimum(np.abs(y - 0.25), np.abs(y - 0.75))
    joint = np.maximum(gt.smooth(0.004, 0.001, dist_v), gt.smooth(0.0045, 0.001, dist_h))

    noise = gt.spectral(7202, beta=2.0, lo=4, hi=256)
    streak = gt.spectral(7203, beta=1.8, lo=8, hi=512, stretch=(4.0, 0.5))
    below_h = np.where(y >= 0.75, y - 0.75, np.where(y >= 0.25, y - 0.25, y + 0.25))
    water_mark = np.exp(-below_h * 14.0) * np.clip(streak * 1.4 - 0.35, 0.0, 1.0)

    screw_mask = np.zeros((SIZE, SIZE), dtype=gt.F)
    for ex in edges[1:-1]:
        sx = ex + 0.012
        for sy in (0.21, 0.29, 0.71, 0.79):
            d2 = (x - sx) ** 2 + (y - sy) ** 2
            screw_mask = np.maximum(screw_mask, gt.smooth(0.0045 ** 2, 0.0015 ** 2, d2))

    col = gt.mix(c_white, c_silver, silver_mask)
    col = col * (0.96 + 0.08 * noise[..., None])
    col = np.where(silver_mask[..., None] < 0.5, col * 0.95 + c_bright * 0.05, col)
    col = col * (1.0 - 0.25 * water_mark[..., None]) * (1.0 - 0.55 * joint[..., None]) * (1.0 - 0.25 * screw_mask[..., None])

    h_norm = 0.62 - 0.50 * joint + 0.16 * silver_mask + 0.14 * screw_mask + 0.08 * (noise - 0.5)
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.03

    r = np.where(silver_mask > 0.5, 0.30, 0.44) + 0.12 * noise + 0.14 * water_mark
    r = np.clip(r, 0.25, 0.60)
    m = np.clip(silver_mask * 0.78 + screw_mask * 0.85, 0.0, 1.0)
    _save_set("barcode_panel", h_m, col, r, m, 4.0, "Uneven vertical barcode metal facade panels")


def make_ice_rink():
    y, x = gt.yy, gt.xx
    c_frost = gt.hexc("#dfecf2")
    c_red = np.array([0.60, 0.06, 0.06], dtype=gt.F)
    c_blue = np.array([0.06, 0.18, 0.60], dtype=gt.F)

    base = gt.spectral(7301, beta=2.0, lo=2, hi=256)
    s1 = gt.spectral(7302, beta=1.5, lo=16, hi=512)
    s2 = gt.spectral(7303, beta=1.4, lo=24, hi=512)
    arc1 = np.abs(np.sin((x * 5.0 + np.sin(y * math.pi * 2.0) * 0.6 + s1 * 0.25) * math.pi * 8.0))
    arc2 = np.abs(np.sin((y * 4.0 + np.cos(x * math.pi * 2.0) * 0.5 + s2 * 0.25) * math.pi * 10.0))
    scratches = gt.smooth(0.14, 0.02, np.minimum(arc1, arc2))

    edge_dist = np.minimum(np.minimum(x, 1.0 - x), np.minimum(y, 1.0 - y))
    snow_dust = gt.smooth(0.14, 0.02, edge_dist) * (0.4 + 0.6 * s1)

    red_line = gt.smooth(0.012, 0.003, np.abs(x - 0.5)) * 0.25
    blue_line = gt.smooth(0.010, 0.003, np.minimum(np.abs(x - 0.22), np.abs(x - 0.78))) * 0.22

    col = gt.ramp(base, (0.0, "#a9c8d6"), (0.55, "#cce2ec"), (1.0, "#dfecf2"))
    col = gt.mix(col, c_red, red_line)
    col = gt.mix(col, c_blue, blue_line)
    col = gt.mix(col, c_frost, scratches * 0.55)
    col = gt.mix(col, c_frost, snow_dust * 0.65)

    h_norm = 0.62 - 0.35 * scratches + 0.20 * snow_dust + 0.10 * (base - 0.5)
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.004

    r = np.clip(0.10 + 0.24 * scratches + 0.22 * snow_dust + 0.04 * base, 0.08, 0.45)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("ice_rink", h_m, col, r, m, 4.0, "Scratched indoor skating rink ice")


def make_ceiling_grid():
    y, x = gt.yy, gt.xx
    c_tile = gt.hexc("#dedcd6")
    c_grid = gt.hexc("#b5b2aa")
    c_lamp = gt.hexc("#efeeea")
    c_stain = np.array([0.30, 0.27, 0.22], dtype=gt.F)

    # Offset by half a tile so tile centers sit on the 0/1 wrap boundary
    nx, ny = 4, 4
    px = (x * nx + 0.5)
    py = (y * ny + 0.5)
    fx = px % 1.0
    fy = py % 1.0
    ix = (np.floor(px).astype(np.int32)) % nx
    iy = (np.floor(py).astype(np.int32)) % ny

    border = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    grid_mask = gt.smooth(0.032, 0.012, border)

    lamp_mask = (((ix == 1) & (iy == 1)) | ((ix == 3) & (iy == 3))).astype(gt.F)
    vent_mask = ((ix == 2) & (iy == 0)).astype(gt.F)
    stain_tile = ((ix == 0) & (iy == 2)).astype(gt.F)

    speck = gt.spectral(7401, beta=1.9, lo=16, hi=512)
    stain_noise = gt.spectral(7402, beta=2.0, lo=4, hi=128)
    vent_slats = (np.sin(fx * math.pi * 16.0) > 0.25).astype(gt.F) * vent_mask

    col = c_tile * (0.95 + 0.08 * speck[..., None])
    col = gt.mix(col, c_lamp, lamp_mask)
    col = col * (1.0 - 0.35 * vent_slats[..., None])
    stain_amt = stain_tile * np.clip(stain_noise * 1.3 - 0.25, 0.0, 0.85)
    col = gt.mix(col, c_stain, stain_amt)
    col = gt.mix(col, c_grid, grid_mask)

    h_norm = 0.58 + 0.30 * grid_mask - 0.24 * vent_slats + 0.08 * (speck - 0.5)
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.02

    r = np.clip(0.82 + 0.08 * speck - 0.06 * grid_mask, 0.75, 0.92)
    m = grid_mask * 0.45
    _save_set("ceiling_grid", h_m, col, r, m, 2.4, "Acoustic ceiling tiles in metal T-bar grid")


def make_boards(swatch_dir):
    os.makedirs(BOARD_DIR, exist_ok=True)
    for name in ["terrazzo", "barcode_panel", "ice_rink", "ceiling_grid"]:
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

        draw.text((40, 40), f"MEGAMALL TEXTURE BOARD: {name}", fill=(240, 240, 240))
        draw.text((40, 86), "3x3 Tiled Basecolor", fill=(200, 200, 200))
        draw.text((990, 86), "Cycles Lit Swatch", fill=(200, 200, 200))
        board.save(os.path.join(BOARD_DIR, f"{name}_board.jpg"), quality=92)


def render_swatches(swatch_dir):
    import bpy
    os.makedirs(swatch_dir, exist_ok=True)
    for name in ["terrazzo", "barcode_panel", "ice_rink", "ceiling_grid"]:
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
        make_terrazzo()
        make_barcode_panel()
        make_ice_rink()
        make_ceiling_grid()
