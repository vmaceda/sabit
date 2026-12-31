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


def make_granite_paver():
    y, x = gt.yy, gt.xx
    # Long granite bands (half-tile offset)
    nx, ny = 6, 3
    px = x * nx + 0.5
    py = y * ny + 0.5
    fx, fy = px % 1.0, py % 1.0
    ix = np.floor(px).astype(np.int32) % nx
    iy = np.floor(py).astype(np.int32) % ny

    border = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    joint = gt.smooth(0.025, 0.008, border)

    band_tone = ((ix + iy * 2) % 2) * 0.25
    speck = gt.spectral(10101, beta=1.5, lo=32, hi=900)
    base = gt.spectral(10102, beta=2.0, lo=3, hi=128)
    moss = gt.smooth(0.55, 0.85, base) * joint

    col = gt.ramp(np.clip(base * 0.55 + band_tone + speck * 0.2, 0.0, 1.0),
                  (0.0, "#7a7872"), (0.55, "#a7a49d"), (1.0, "#c6c3bb"))
    col = gt.mix(col, gt.hexc("#4b5736"), moss * 0.80)
    col = gt.mix(col, gt.hexc("#54524c"), joint * (1.0 - moss) * 0.70)

    h_norm = (1.0 - joint) * (0.62 + 0.24 * (speck - 0.5) + 0.14 * (base - 0.5))
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.006

    r = np.clip(0.64 + 0.18 * speck + 0.08 * joint, 0.60, 0.88)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("granite_paver", h_m, col, r, m, 3.0, "Flamed granite promenade slabs in two greys")


def make_curtain_glass():
    y, x = gt.yy, gt.xx
    # 1.5 x 3.5 m panes on 6 m tile -> 4 x 2 grid, half-tile offset
    nx, ny = 4, 2
    px = x * nx + 0.5
    py = y * ny + 0.5
    fx, fy = px % 1.0, py % 1.0
    ix = np.floor(px).astype(np.int32) % nx
    iy = np.floor(py).astype(np.int32) % ny

    border = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    mullion = gt.smooth(0.025, 0.008, border)

    # Interior blinds & desk hints
    blind_lvl = ((ix * 7 + iy * 13) % 5) / 5.0
    has_blinds = (fy > (0.25 + 0.55 * blind_lvl)).astype(gt.F) * (1.0 - mullion)
    blind_slat = 0.5 + 0.5 * np.sin(fy * math.pi * 24.0)
    sky_grad = gt.spectral(10201, beta=2.1, lo=2, hi=64)

    col = gt.ramp(sky_grad, (0.0, "#26414e"), (0.55, "#4f7d92"), (1.0, "#9dbcc6"))
    col = gt.mix(col, gt.hexc("#b5c2c4"), has_blinds * (0.45 + 0.25 * blind_slat))
    col = gt.mix(col, gt.hexc("#788086"), mullion)

    h_norm = (1.0 - mullion) * (0.05 + 0.12 * sky_grad) + 0.95 * mullion
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.0105

    r = np.clip(0.07 + 0.06 * sky_grad + 0.20 * mullion, 0.05, 0.30)
    m = mullion * 0.85 + (1.0 - mullion) * 0.15
    _save_set("curtain_glass", h_m, col, r, m, 6.0, "Office tower curtain wall glass with mullions and blinds")


def make_mural_paint():
    y, x = gt.yy, gt.xx
    # Abstract tropical waves, leaves & geometric colour blocks (all periodic on [0,1])
    wave1 = np.sin(x * math.pi * 4.0 + np.cos(y * math.pi * 2.0) * 1.1)
    wave2 = np.cos(y * math.pi * 4.0 + np.sin(x * math.pi * 2.0) * 0.9)
    leaf_arc = np.sin((x + y) * math.pi * 6.0) * np.cos((x - y) * math.pi * 4.0)

    roller = gt.spectral(10301, beta=1.7, lo=12, hi=512)
    fine = gt.spectral(10302, beta=1.4, lo=48, hi=900)

    col = gt.hexc("#e07a4a") * np.ones((SIZE, SIZE, 3), dtype=gt.F)
    col = gt.mix(col, gt.hexc("#2f7f86"), gt.smooth(-0.1, 0.15, wave1))
    col = gt.mix(col, gt.hexc("#f0c85a"), gt.smooth(0.15, 0.35, wave2))
    col = gt.mix(col, gt.hexc("#385f42"), gt.smooth(0.25, 0.45, leaf_arc))
    col = col * (0.93 + 0.10 * roller[..., None])

    h_norm = 0.50 + 0.35 * (roller - 0.5) + 0.40 * (fine - 0.5)
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.0026

    r = np.clip(0.65 + 0.16 * roller, 0.60, 0.85)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("mural_paint", h_m, col, r, m, 8.0, "Geometric tropical street mural on plaster")


def make_promenade_lawn():
    y, x = gt.yy, gt.xx
    d1, _ = gt.worley(10401, 1400, warp=0.08, k=1)
    d2, _ = gt.worley(10402, 2600, warp=0.06, k=1)
    patch = gt.spectral(10403, beta=2.1, lo=2, hi=64)
    blade = gt.spectral(10404, beta=1.5, lo=32, hi=900)

    tuft = np.clip(1.0 - d1[..., 0] * 0.75 + (blade - 0.5) * 0.35, 0.0, 1.0)
    col = gt.ramp(tuft, (0.0, "#46682c"), (0.55, "#6f9a48"), (1.0, "#9aa860"))
    dry = gt.smooth(0.68, 0.88, patch)
    col = gt.mix(col, gt.hexc("#8c834c"), dry * 0.65)

    h_norm = 0.35 + 0.55 * (1.0 - d2[..., 0]) + 0.10 * blade
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.05

    r = np.clip(0.78 + 0.14 * blade + 0.04 * dry, 0.75, 0.95)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("promenade_lawn", h_m, col, r, m, 2.0, "Short tropical lawn with worn dry patches")


def make_boards(swatch_dir):
    os.makedirs(BOARD_DIR, exist_ok=True)
    for name in ["granite_paver", "curtain_glass", "mural_paint", "promenade_lawn"]:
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

        draw.text((40, 40), f"BGC TEXTURE BOARD: {name}", fill=(240, 240, 240))
        draw.text((40, 86), "3x3 Tiled Basecolor", fill=(200, 200, 200))
        draw.text((990, 86), "Cycles Lit Swatch", fill=(200, 200, 200))
        board.save(os.path.join(BOARD_DIR, f"{name}_board.jpg"), quality=92)


def render_swatches(swatch_dir):
    import bpy
    os.makedirs(swatch_dir, exist_ok=True)
    for name in ["granite_paver", "curtain_glass", "mural_paint", "promenade_lawn"]:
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
        make_granite_paver()
        make_curtain_glass()
        make_mural_paint()
        make_promenade_lawn()