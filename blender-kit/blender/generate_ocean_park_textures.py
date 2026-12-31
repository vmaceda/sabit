import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
TEX_DIR = os.path.join(KIT, "textures")
BOARD_DIR = os.path.join(TEX_DIR, "boards")
FX_DIR = os.path.join(KIT, "stages", "ocean_park", "fx")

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


def make_aquarium_wall():
    y, x = gt.yy, gt.xx
    base = gt.spectral(12101, beta=2.1, lo=3, hi=128)
    ridge = gt.spectral(12102, beta=1.9, lo=6, hi=256, stretch=(0.6, 2.0))
    sand = gt.spectral(12103, beta=1.4, lo=64, hi=900)
    damp = gt.smooth(0.55, 0.85, gt.spectral(12104, beta=2.0, lo=2, hi=32))

    col = gt.ramp(np.clip(base * 0.55 + ridge * 0.45, 0.0, 1.0),
                  (0.0, "#121b24"), (0.55, "#24323f"), (1.0, "#4a6070"))
    col = col * (0.94 + 0.12 * sand[..., None]) * (1.0 - 0.16 * damp[..., None])

    h_norm = np.clip(ridge * 0.65 + base * 0.25 + sand * 0.10, 0.0, 1.0)
    h_m = h_norm * 0.03

    r = np.clip(0.62 + 0.20 * sand - 0.14 * damp, 0.55, 0.88)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("aquarium_wall", h_m, col, r, m, 3.0, "Dark blue sprayed sea-cave concrete")


def make_aquarium_floor():
    y, x = gt.yy, gt.xx
    base = gt.spectral(12201, beta=2.0, lo=4, hi=256)
    fine = gt.spectral(12202, beta=1.4, lo=48, hi=900)
    d1, _ = gt.worley(12203, 1800, warp=0.02, k=1)
    speck = gt.smooth(0.24, 0.10, d1[..., 0])
    wet = gt.smooth(0.62, 0.84, gt.spectral(12204, beta=2.1, lo=3, hi=32))

    col = gt.ramp(base, (0.0, "#262e36"), (0.55, "#3f4a55"), (1.0, "#5c6872"))
    col = gt.mix(col, gt.hexc("#78868f"), speck * 0.55)
    col = col * (1.0 - 0.15 * wet[..., None])

    h_norm = 0.50 + 0.25 * (base - 0.5) + 0.25 * (fine - 0.5) + 0.12 * speck
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.004

    r = np.clip(0.44 + 0.18 * fine - 0.18 * wet, 0.30, 0.65)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("aquarium_floor", h_m, col, r, m, 3.0, "Dark rubber and stone aquarium floor with pale plankton flecks")


def make_tank_glass():
    y, x = gt.yy, gt.xx
    # Large 3x3 acrylic panels, half-tile offset
    nx, ny = 3, 2
    px = x * nx + 0.5
    py = y * ny + 0.5
    fx, fy = px % 1.0, py % 1.0
    border = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    seam = gt.smooth(0.015, 0.005, border)

    caustic_wash = gt.spectral(12301, beta=2.0, lo=3, hi=64)
    scratch = gt.spectral(12302, beta=1.5, lo=32, hi=900)
    algae = gt.smooth(0.08, 0.01, border) * gt.smooth(0.45, 0.75, caustic_wash)

    col = gt.ramp(caustic_wash, (0.0, "#143f54"), (0.55, "#2f86a8"), (1.0, "#86c4d6"))
    col = gt.mix(col, gt.hexc("#355f4a"), algae * 0.65)
    col = gt.mix(col, gt.hexc("#1c4a58"), seam * 0.75)

    h_norm = 0.20 + 0.70 * seam + 0.42 * (scratch - 0.5)
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.0038

    r = np.clip(0.06 + 0.10 * algae + 0.14 * seam + 0.06 * scratch, 0.04, 0.30)
    m = seam * 0.25
    _save_set("tank_glass", h_m, col, r, m, 6.0, "Thick blue-green aquarium acrylic panels")


def make_coral_rock():
    y, x = gt.yy, gt.xx
    base = gt.spectral(12401, beta=2.1, lo=2, hi=128)
    h_eroded, _ = gt.erosion(base, octaves=4, freq=10, strength=0.16, seed=12402)
    d1, _ = gt.worley(12403, 550, warp=0.10, k=2)
    ridge = gt.smooth(0.18, 0.02, d1[..., 1] - d1[..., 0])

    col = gt.ramp(np.clip(h_eroded * 0.6 + ridge * 0.4, 0.0, 1.0),
                  (0.0, "#6d4a5e"), (0.55, "#c07a64"), (1.0, "#d9b06a"))
    col = col * (0.90 + 0.14 * (1.0 - ridge[..., None]))

    h_norm = np.clip(h_eroded * 0.72 + ridge * 0.28, 0.0, 1.0)
    h_m = h_norm * 0.12

    r = np.clip(0.70 + 0.18 * (1.0 - h_norm), 0.65, 0.92)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("coral_rock", h_m, col, r, m, 2.0, "Encrusted reef rock with coral patches")


def make_caustics():
    os.makedirs(FX_DIR, exist_ok=True)
    # Seamless 1024x1024 caustics strip from Worley ridges
    d, _ = gt.worley(12501, 140, warp=0.09, k=2)
    edge = gt.smooth(0.16, 0.005, d[..., 1] - d[..., 0])
    d2, _ = gt.worley(12502, 260, warp=0.07, k=2)
    edge2 = gt.smooth(0.14, 0.005, d2[..., 1] - d2[..., 0])
    c = np.clip(edge * 0.75 + edge2 * 0.55, 0.0, 1.0)
    rgb = np.dstack([c * 0.45, c * 0.85, c * 1.0])
    img = Image.fromarray(gt.u8(rgb)).resize((1024, 1024), Image.Resampling.LANCZOS)
    img.save(os.path.join(FX_DIR, "caustics.png"))


def make_boards(swatch_dir):
    os.makedirs(BOARD_DIR, exist_ok=True)
    for name in ["aquarium_wall", "aquarium_floor", "tank_glass", "coral_rock"]:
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

        draw.text((40, 40), f"OCEAN PARK TEXTURE BOARD: {name}", fill=(240, 240, 240))
        draw.text((40, 86), "3x3 Tiled Basecolor", fill=(200, 200, 200))
        draw.text((990, 86), "Cycles Lit Swatch", fill=(200, 200, 200))
        board.save(os.path.join(BOARD_DIR, f"{name}_board.jpg"), quality=92)


def render_swatches(swatch_dir):
    import bpy
    os.makedirs(swatch_dir, exist_ok=True)
    for name in ["aquarium_wall", "aquarium_floor", "tank_glass", "coral_rock"]:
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
        make_aquarium_wall()
        make_aquarium_floor()
        make_tank_glass()
        make_coral_rock()
        make_caustics()