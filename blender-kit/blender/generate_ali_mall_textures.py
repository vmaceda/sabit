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


def make_terrazzo_brown():
    y, x = gt.yy, gt.xx
    # Checkerboard of brown & cream terrazzo squares with wide zinc strips (half-tile offset for seamlessness)
    nx, ny = 4, 4
    px = x * nx + 0.5
    py = y * ny + 0.5
    fx, fy = px % 1.0, py % 1.0
    ix = np.floor(px).astype(np.int32) % nx
    iy = np.floor(py).astype(np.int32) % ny
    is_cream = ((ix + iy) % 2 == 0).astype(gt.F)

    border = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    zinc = gt.smooth(0.025, 0.008, border)

    base = gt.spectral(9101, beta=2.0, lo=2, hi=128)
    fine = gt.spectral(9102, beta=1.4, lo=64, hi=900)
    d1, _ = gt.worley(9103, 950, warp=0.02, k=1)
    d2, _ = gt.worley(9104, 1800, warp=0.02, k=1)
    chips = gt.smooth(0.32, 0.16, d1[..., 0])
    chips2 = gt.smooth(0.28, 0.14, d2[..., 0])

    col_brown = gt.ramp(base, (0.0, "#6e5540"), (0.55, "#a3866a"), (1.0, "#b89b7e"))
    col_cream = gt.ramp(base, (0.0, "#a3866a"), (0.55, "#cbb596"), (1.0, "#d8c5a8"))
    col = gt.mix(col_brown, col_cream, is_cream)
    col = gt.mix(col, gt.hexc("#6e5540"), chips * 0.45)
    col = gt.mix(col, gt.hexc("#cbb596"), chips2 * 0.35)
    col = gt.mix(col, gt.hexc("#8c8d8a"), zinc)

    h_norm = 0.50 + 0.18 * (base - 0.5) + 0.22 * (fine - 0.5) - 0.30 * zinc + 0.15 * chips
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.0022

    r = np.clip(0.26 + 0.18 * (1.0 - base) + 0.10 * zinc + 0.06 * fine, 0.20, 0.55)
    m = zinc * 0.85
    _save_set("terrazzo_brown", h_m, col, r, m, 3.0, "1970s brown and cream terrazzo with zinc strips")


def make_tile_orange():
    y, x = gt.yy, gt.xx
    # 10 cm tiles on 1.2 m -> 12x12 grid, offset by half a tile
    nx, ny = 12, 12
    px = x * nx + 0.5
    py = y * ny + 0.5
    fx, fy = px % 1.0, py % 1.0
    ix = np.floor(px).astype(np.int32) % nx
    iy = np.floor(py).astype(np.int32) % ny

    border = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    grout = gt.smooth(0.065, 0.02, border)

    shade_var = (((ix * 13 + iy * 29) % 11) / 11.0)
    glaze = gt.spectral(9201, beta=1.8, lo=8, hi=512)
    chip_noise = gt.spectral(9202, beta=1.6, lo=24, hi=512)
    chipped = gt.smooth(0.80, 0.90, chip_noise) * (1.0 - grout)

    col = gt.ramp(np.clip(shade_var * 0.55 + glaze * 0.45, 0.0, 1.0),
                  (0.0, "#8f4c22"), (0.55, "#c8743a"), (1.0, "#e0a06a"))
    col = gt.mix(col, gt.hexc("#783a1a"), chipped * 0.70)
    col = gt.mix(col, gt.hexc("#68645e"), grout)

    h_norm = (1.0 - grout) * (0.72 + 0.14 * glaze - 0.35 * chipped)
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.008

    r = np.clip(0.14 + 0.10 * glaze + 0.14 * grout + 0.12 * chipped, 0.12, 0.35)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("tile_orange", h_m, col, r, m, 1.2, "Glazed 10 cm burnt-orange wall tiles")


def make_ramp_concrete():
    y, x = gt.yy, gt.xx
    # Ribbed concrete across slope + tyre bands
    rib = 0.5 + 0.5 * np.sin(y * math.pi * 64.0)
    rough_n = gt.spectral(9301, beta=2.0, lo=4, hi=512)
    tyre1 = np.exp(-((x - 0.30) ** 2) * 45.0)
    tyre2 = np.exp(-((x - 0.70) ** 2) * 45.0)
    tyre = np.clip(tyre1 + tyre2, 0.0, 1.0) * (0.55 + 0.45 * rough_n)
    yellow_line = gt.smooth(0.025, 0.006, np.abs(x - 0.08)) * (1.0 - 0.5 * rough_n)

    col = gt.ramp(rough_n, (0.0, "#5f5b54"), (0.55, "#9a948a"), (1.0, "#bdb7ab"))
    col = gt.mix(col, gt.hexc("#383633"), tyre * 0.65)
    col = gt.mix(col, gt.hexc("#b59836"), yellow_line * 0.75)
    col = col * (0.93 + 0.09 * rib[..., None])

    h_norm = 0.45 + 0.28 * rib + 0.24 * (rough_n - 0.5)
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.012

    r = np.clip(0.65 + 0.18 * rough_n - 0.10 * tyre, 0.60, 0.90)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("ramp_concrete", h_m, col, r, m, 4.0, "Ribbed car park ramp concrete with tyre tracks")


def make_wood_veneer():
    y, x = gt.yy, gt.xx
    # 60 cm wide walnut panels on 2.4 m tile -> 4 panels, half-tile offset
    nx = 4
    px = x * nx + 0.5
    fx = px % 1.0
    ix = np.floor(px).astype(np.int32) % nx
    joint = gt.smooth(0.018, 0.006, np.minimum(fx, 1.0 - fx))

    grain = gt.spectral(9401, beta=2.1, lo=3, hi=512, stretch=(5.0, 0.4))
    fine = gt.spectral(9402, beta=1.5, lo=32, hi=900)
    panel_var = ((ix * 19 % 7) / 7.0 - 0.5) * 0.14

    col = gt.ramp(np.clip(grain + panel_var, 0.0, 1.0),
                  (0.0, "#4c3220"), (0.55, "#7a5436"), (1.0, "#a37a54"))
    col = gt.mix(col, gt.hexc("#261c14"), joint * 0.90)

    h_norm = 0.65 * (1.0 - joint) + 0.15 * grain + 0.18 * (fine - 0.5)
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.0022

    r = np.clip(0.38 + 0.18 * grain + 0.14 * joint, 0.35, 0.65)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("wood_veneer", h_m, col, r, m, 2.4, "1970s walnut veneer wall panels")


def make_boards(swatch_dir):
    os.makedirs(BOARD_DIR, exist_ok=True)
    for name in ["terrazzo_brown", "tile_orange", "ramp_concrete", "wood_veneer"]:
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

        draw.text((40, 40), f"ALI MALL TEXTURE BOARD: {name}", fill=(240, 240, 240))
        draw.text((40, 86), "3x3 Tiled Basecolor", fill=(200, 200, 200))
        draw.text((990, 86), "Cycles Lit Swatch", fill=(200, 200, 200))
        board.save(os.path.join(BOARD_DIR, f"{name}_board.jpg"), quality=92)


def render_swatches(swatch_dir):
    import bpy
    os.makedirs(swatch_dir, exist_ok=True)
    for name in ["terrazzo_brown", "tile_orange", "ramp_concrete", "wood_veneer"]:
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
        make_terrazzo_brown()
        make_tile_orange()
        make_ramp_concrete()
        make_wood_veneer()
