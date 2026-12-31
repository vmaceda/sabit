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


def _save_set(name, h_m, color, rough, metal, tile_m, note, extra=None):
    gt.TILE = float(tile_m)
    gt.PX = gt.TILE / gt.N
    gt.save(TEX_DIR, name, h_m, color, rough, metal, note, extra=extra)


def make_zoo_path():
    y, x = gt.yy, gt.xx
    base = gt.spectral(11101, beta=2.0, lo=3, hi=128)
    stamp = gt.spectral(11102, beta=1.6, lo=16, hi=512)
    wet = gt.smooth(0.65, 0.85, gt.spectral(11103, beta=2.1, lo=2, hi=32))

    # Stamped concrete flagstone joints
    d1, _ = gt.worley(11104, 36, warp=0.14, k=2)
    crack = gt.smooth(0.055, 0.015, d1[..., 1] - d1[..., 0])

    col = gt.ramp(np.clip(base * 0.7 + stamp * 0.3, 0.0, 1.0),
                  (0.0, "#74664f"), (0.55, "#a5957c"), (1.0, "#c6b89c"))
    col = gt.mix(col, gt.hexc("#584c3a"), crack * 0.65)
    col = col * (1.0 - 0.18 * wet[..., None])

    h_norm = (1.0 - crack * 0.75) * (0.55 + 0.25 * (base - 0.5) + 0.20 * (stamp - 0.5))
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.01

    r = np.clip(0.70 + 0.16 * stamp - 0.20 * wet + 0.08 * crack, 0.60, 0.90)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("zoo_path", h_m, col, r, m, 3.0, "Stamped sandy concrete zoo path with wet patches")


def make_rockwork():
    y, x = gt.yy, gt.xx
    base = gt.spectral(11201, beta=2.1, lo=2, hi=128)
    h_eroded, carve = gt.erosion(base, octaves=4, freq=8, strength=0.18, seed=11202)
    strata = 0.5 + 0.5 * np.sin(y * math.pi * 10.0 + base * 2.5)
    algae = gt.smooth(0.62, 0.86, gt.spectral(11203, beta=1.9, lo=4, hi=64, stretch=(3.0, 0.5)))

    col = gt.ramp(np.clip(h_eroded * 0.65 + strata * 0.35, 0.0, 1.0),
                  (0.0, "#5a5346"), (0.55, "#8d8473"), (1.0, "#b0a68e"))
    col = gt.mix(col, gt.hexc("#3e5534"), algae * 0.55)

    h_norm = np.clip(h_eroded * 0.75 + strata * 0.25, 0.0, 1.0)
    h_m = h_norm * 0.20

    r = np.clip(0.74 + 0.16 * (1.0 - h_norm) + 0.05 * algae, 0.70, 0.93)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("rockwork", h_m, col, r, m, 4.0, "Carved artificial enclosure rockwork with algae streaks")


def make_mesh_steel():
    y, x = gt.yy, gt.xx
    # 5 cm diamond wire mesh on 1.0 m tile -> 20 diamonds across
    n = 20
    u = (x + y) * n
    v = (x - y) * n
    du = np.abs((u % 1.0) - 0.5)
    dv = np.abs((v % 1.0) - 0.5)
    wire = gt.smooth(0.11, 0.04, np.minimum(du, dv))

    flake = gt.spectral(11301, beta=1.8, lo=8, hi=256)
    col = gt.mix(gt.hexc("#3f463f"), gt.hexc("#6f7a70"), wire)
    col = gt.mix(col, gt.hexc("#99a398"), gt.smooth(0.60, 0.80, flake) * wire)

    h_norm = wire * (0.75 + 0.25 * flake)
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.006

    r = np.clip(0.42 + 0.24 * (1.0 - wire) + 0.12 * flake, 0.40, 0.70)
    m = wire * 0.78
    _save_set("mesh_steel", h_m, col, r, m, 1.0, "Diamond steel enclosure mesh", extra={"alpha": wire})
    rgba = np.dstack([gt.u8(gt.srgb(col)), gt.u8(wire)])
    Image.fromarray(rgba, mode="RGBA").save(os.path.join(TEX_DIR, "mesh_steel", "mesh_steel_basecolor_alpha.png"))


def make_jungle_litter():
    y, x = gt.yy, gt.xx
    d1, _ = gt.worley(11401, 900, warp=0.07, k=1)
    d2, _ = gt.worley(11402, 2200, warp=0.05, k=1)
    soil = gt.spectral(11403, beta=2.0, lo=4, hi=256)
    fine = gt.spectral(11404, beta=1.5, lo=32, hi=900)

    leaf_mask = gt.smooth(0.55, 0.22, d1[..., 0])
    twig_mask = gt.smooth(0.38, 0.16, d2[..., 0])
    mix_t = np.clip(leaf_mask * 0.65 + soil * 0.35, 0.0, 1.0)

    col = gt.ramp(mix_t, (0.0, "#3f3323"), (0.55, "#6f5d43"), (1.0, "#96835c"))
    col = gt.mix(col, gt.hexc("#4b6334"), gt.smooth(0.70, 0.88, soil) * 0.50)

    h_norm = 0.25 + 0.45 * leaf_mask + 0.20 * twig_mask + 0.10 * fine
    h_m = np.clip(h_norm, 0.0, 1.0) * 0.06

    r = np.clip(0.74 + 0.18 * fine, 0.70, 0.95)
    m = np.zeros((SIZE, SIZE), dtype=gt.F)
    _save_set("jungle_litter", h_m, col, r, m, 2.0, "Tropical fallen leaves, twigs, and wet soil")


def make_boards(swatch_dir):
    os.makedirs(BOARD_DIR, exist_ok=True)
    for name in ["zoo_path", "rockwork", "mesh_steel", "jungle_litter"]:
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

        draw.text((40, 40), f"MANILA ZOO TEXTURE BOARD: {name}", fill=(240, 240, 240))
        draw.text((40, 86), "3x3 Tiled Basecolor", fill=(200, 200, 200))
        draw.text((990, 86), "Cycles Lit Swatch", fill=(200, 200, 200))
        board.save(os.path.join(BOARD_DIR, f"{name}_board.jpg"), quality=92)


def render_swatches(swatch_dir):
    import bpy
    os.makedirs(swatch_dir, exist_ok=True)
    for name in ["zoo_path", "rockwork", "mesh_steel", "jungle_litter"]:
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
        make_zoo_path()
        make_rockwork()
        make_mesh_steel()
        make_jungle_litter()