"""bake.py - the 3D panel, rendered in Blender 5.x (Cycles). From Strataz's render_plates.py (same light, knobs, cell).
    STUDY=Morsez blender -b -P kit/bake.py -- --all [--draft]      or  --page "PLAY"
Pages with keys are baked twice: at rest and with every key lit; the skin cuts the lit keys from the second plate."""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import geom as G  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "--draft" in ARGS
RUN_ALL = "--all" in ARGS
WANT = [b for a, b in zip(ARGS, ARGS[1:]) if a == "--page"]
PAGES_TO_RENDER = [p for p in G.PAGES if RUN_ALL or p.id in WANT]
M = G.L.MATERIALS
OUT = G.CHASSIS
T = math.radians(G.TILT)
ST, CT = math.sin(T), math.cos(T)
Z = G.PANEL_Z


def wx(px):
    return (px - G.W / 2.0) / G.PPU


def wy(py, z):
    return ((G.H / 2.0 - py) / G.PPU - z * ST) / CT


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32 if DRAFT else 192
    scene.cycles.use_denoising = True
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            if any(dev.type == backend for dev in prefs.devices):
                for dev in prefs.devices:
                    dev.use = dev.type == backend
                scene.cycles.device = "GPU"
                break
        except (TypeError, RuntimeError):
            continue
    scene.render.resolution_x, scene.render.resolution_y = G.W, G.H
    scene.render.resolution_percentage = 100
    scene.render.image_settings.color_mode = "RGB"
    scene.world = bpy.data.worlds.new("Warm studio")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.18, 0.17, 0.19, 1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.42
    return scene


def material(name, color, metal=0.0, rough=0.4, coat=0.0, spec=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.10
    if spec is not None:
        p.inputs["Specular IOR Level"].default_value = spec
    return m


def grain(m, scale, strength):
    nt = m.node_tree
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.01
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    return m


def projected(m, picture, x0, y0, w, h, z, top_only=None, emit=0.0):
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (G.PPU / w, G.PPU * CT / h, 1)
    mp.inputs["Location"].default_value = ((G.W / 2.0 - x0) / w, 1.0 - (G.H / 2.0 - y0) / h + z * ST * G.PPU / h, 0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(OUT / picture))
    tex.extension = "EXTEND"
    tex.interpolation = "Cubic"
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    out = tex.outputs["Color"]
    if top_only is not None:
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        top = nt.nodes.new("ShaderNodeMapRange")
        top.inputs["From Min"].default_value, top.inputs["From Max"].default_value = 0.55, 0.90
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs["A"].default_value = (*top_only, 1)
        nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
        nt.links.new(sep.outputs["Z"], top.inputs["Value"])
        nt.links.new(top.outputs["Result"], mix.inputs["Factor"])
        nt.links.new(out, mix.inputs["B"])
        out = mix.outputs["Result"]
    nt.links.new(out, bsdf.inputs["Base Color"])
    if emit:
        nt.links.new(out, bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


# Reuse Mothz's walnut grain and finish on both sides of the panel.
def walnut():
    """Matte oiled dark walnut cheeks (no clear coat, so no harsh glare)."""
    m = material("Walnut", (0.10, 0.06, 0.035), 0.0, 0.70, 0.0, 0.08)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (5.2, 0.30, 5.0)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 1.7
    wave.inputs["Distortion"].default_value = 5.5
    wave.inputs["Detail"].default_value = 4.5
    wave.inputs["Detail Scale"].default_value = 1.4
    fine = nt.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 28.0
    fine.inputs["Detail"].default_value = 6.0
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.35
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.16, (*srgb(M["wood"][0]), 1)
    e[1].position, e[1].color = 0.94, (*srgb(M["wood"][2]), 1)
    mid = ramp.color_ramp.elements.new(0.54)
    mid.color = (*srgb(M["wood"][1]), 1)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.01
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], fine.inputs["Vector"])
    nt.links.new(fine.outputs["Fac"], add.inputs[0])
    nt.links.new(wave.outputs["Fac"], add.inputs[2])
    nt.links.new(add.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(fine.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def finish(o, name, mat, bevel=0.0, segments=4):
    o.name = name
    o.data.materials.append(mat)
    if bevel:
        mod = o.modifiers.new("Rolled edge", "BEVEL")
        mod.width, mod.segments = bevel, segments
        normal = o.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    return o


def box(name, loc, dims, mat, bevel=0.03, segments=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, mat, bevel, segments)


def slab(name, x0, y0, x1, y1, z1, h, mat, bevel=0.03, segments=4):
    ya, yb = wy(y0, z1), wy(y1, z1)
    return box(name, (wx((x0 + x1) / 2.0), (ya + yb) / 2.0, z1 - h / 2.0),
               ((x1 - x0) / G.PPU, ya - yb, h), mat, bevel, segments)


def lathe(scene, name, x, y, z0, profile, mat, flutes=0, depth=0.0, seg=200):
    bm = bmesh.new()
    loops = []
    for zf, rf, kw in profile:
        loop = []
        for i in range(seg):
            a = i * math.tau / seg
            g = (0.5 - 0.5 * math.cos(flutes * a)) ** 1.6 if flutes else 0.0
            r = rf * (1.0 - depth * kw * g)
            loop.append(bm.verts.new((r * math.cos(a), r * math.sin(a), zf)))
        loops.append(loop)
    for la, lb in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((la[i], la[j], lb[j], lb[i]))
    bm.faces.new(loops[-1])
    bm.faces.new(list(reversed(loops[0])))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = len(f.vertices) == 4
    o = bpy.data.objects.new(name, me)
    o.location = (x, y, z0)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def render_page(page, lit=False):
    page_name = page.id.replace(" ", "")
    scene = setup_scene()
    PANEL = srgb(M["panel"])
    black = material("Knob body", srgb(M["knob"]), 0.0, 0.34, 0.25)
    captop = material("Knob cap", srgb(M["cap"]), 0.0, 0.50, 0.0, 0.30)
    collar = material("Collar", srgb(M["collar"]), 1.0, 0.36)
    bezel = material("Bezel", srgb(M["rim"]), 0.0, 0.42, 0.15)
    rim = material("Window rim", srgb(M["rim"]), 0.0, 0.34, 0.25)
    slot = material("Slot", (0.002, 0.002, 0.003), 0.0, 0.8)
    glass = material("Readout glass", M.get("glass", (0.007, 0.006, 0.005)), 0.0, 0.45, 0.0, 0.10)
    lens = material("Big glass", M.get("glass", (0.004, 0.004, 0.004)), 0.0, 0.45, 0.0, 0.05)
    steel = material("Screw", (0.60, 0.58, 0.54), 1.0, 0.34)
    base = material("Chassis", (0.010, 0.009, 0.012), 0.0, 0.6)

    def knob(px, py, R, KH):
        x, y = wx(px), wy(py, Z)
        h = KH
        lathe(scene, "Knob skirt", x, y, Z, [
            (0, 0.965 * R, 0), (0.03 * h, R, 0), (0.09 * h, R, 0),
            (0.13 * h, 0.95 * R, 0), (0.22 * h, 0.76 * R, 0), (0.24 * h, 0.70 * R, 0),
        ], black)
        lathe(scene, "Knob grip", x, y, Z, [
            (0.20 * h, 0.75 * R, 0), (0.25 * h, 0.755 * R, 1),
            (0.86 * h, 0.715 * R, 1), (0.90 * h, 0.695 * R, 0),
        ], black, flutes=18, depth=0.11, seg=360)
        lathe(scene, "Knob collar", x, y, Z, [
            (0.89 * h, 0.70 * R, 0), (0.95 * h, 0.70 * R, 0),
            (0.995 * h, 0.655 * R, 0), (1.0 * h, 0.60 * R, 0),
        ], collar)
        lathe(scene, "Knob cap", x, y, Z, [
            (0.99 * h, 0.61 * R, 0), (1.012 * h, 0.585 * R, 0),
            (1.008 * h, 0.40 * R, 0), (1.004 * h, 0.02 * R, 0),
        ], captop)

    def window(q):
        x0, y0, x1, y1 = q
        slab("Well", x0 - 2, y0 - 2, x1 + 2, y1 + 2, Z + 0.004, 0.02, slot, 0)
        slab("Glass", x0, y0, x1, y1, Z + 0.012, 0.02, glass, 0)
        w = 4
        for a in ((x0 - w, y0 - w, x1 + w, y0), (x0 - w, y1, x1 + w, y1 + w),
                  (x0 - w, y0 - w, x0, y1 + w), (x1, y0 - w, x1 + w, y1 + w)):
            slab("Rim", *a, Z + 0.045, 0.06, rim, 0.014, 3)

    def key(k):
        x0, y0, x1, y1 = k["cap"]
        on = lit
        top = Z + (0.09 if on else 0.14)
        slab("Key well", x0 - 2, y0 - 2, x1 + 2, y1 + 2, Z + 0.006, 0.02, slot, 0)
        m = material("Key", srgb(k["rgb"]), 0.0, 0.34, 0.25, 0.4)
        slab("Key cap", x0 + 1, y0 + 1, x1 - 1, y1 - 1, top, 0.17, m, 0.035, 4)
        # the red window let into the key's top
        lx, ly = k["lamp"]
        lm = material("Lamp", srgb((255, 40, 24) if on else (92, 16, 14)), 0.0, 0.2, 0.5)
        if on:
            p = lm.node_tree.nodes["Principled BSDF"]
            p.inputs["Emission Color"].default_value = (*srgb((255, 52, 30)), 1)
            p.inputs["Emission Strength"].default_value = 3.0
        slab("Lamp window", lx - 8, ly - 3.5, lx + 8, ly + 3.5, top + 0.012, 0.03, lm, 0.008, 2)

    def area(name, loc, power, color, size, height, aim=(0, 0, 0.3)):
        bpy.ops.object.light_add(type="AREA", location=loc)
        o = bpy.context.object
        o.name = name
        o.rotation_euler = (Vector(aim) - o.location).to_track_quat("-Z", "Y").to_euler()
        o.data.energy, o.data.color = power, color
        o.data.shape = "RECTANGLE"
        o.data.size, o.data.size_y = size, height

    slab("Chassis", -120, -120, G.W + 120, G.H + 160, 0.10, 0.4, base, 0)
    panel_m = grain(
        projected(material("Satin black", PANEL, 0.0, 0.55, 0.0, 0.14),
                  "print_%s.png" % page_name.lower(), 0, 0, G.W, G.H, Z, top_only=PANEL),
        300.0, 0.05,
    )
    slab("Panel", G.CHEEK - 2, -60, G.W - G.CHEEK + 2, G.H + 90, Z, 0.30, panel_m, 0.02, 3)
    wood = walnut()
    slab("Cheek L", -80, -90, G.CHEEK, G.H + 140, Z + 0.34, 0.9, wood, 0.06, 8)
    slab("Cheek R", G.W - G.CHEEK, -90, G.W + 80, G.H + 140, Z + 0.34, 0.9, wood, 0.06, 8)

    for c in page.cells:
        if not c.switch:
            knob(*c.knob, c.radius, c.tall)
        window(c.window)
    for m in page.minis:
        knob(*m["at"], *G.MINI)
    if page.compact:
        for i in range(8):
            x, y = wx(G.L.LAMPS[0]), wy(G.L.LAMPS[1] + 26 * i, Z)
            lathe(scene, "Voice lamp seat", x, y, Z, [(0, 0.062, 0), (0.03, 0.058, 0), (0.032, 0.01, 0)], rim, seg=32)
    for k in page.keys.values():
        key(k)

    # Studio 4-point lighting (warm key + soft front + cool cyan-tinted rim right + subtle back strip)
    area("Key softbox", (-8, 6, 15), 760, (1.0, 0.97, 0.92), 9, 6)
    area("Front fill", (2, -12, 9), 300, (1.0, 0.98, 0.96), 14, 4)
    area("Right edge", (12, 2, 7), 230, (0.90, 0.95, 1.0), 4, 8)
    area("Back strip", (0, 10, 7), 220, (1.0, 0.95, 0.88), 13, 1.2)

    bpy.ops.object.camera_add(location=(0, -ST * 40, CT * 40), rotation=(T, 0, 0))
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = G.W / G.PPU
    cam.data.clip_end = 500
    scene.camera = cam

    scene.render.filepath = str(OUT / ("plate_%s%s.png" % (page_name.lower(), "_lit" if lit else "")))
    bpy.ops.render.render(write_still=True)


def render_cap():
    """the sliders' chunky black cap with one cream line, on a clear ground with its shadow (40 x 34 on screen)"""
    scene = setup_scene()
    scene.cycles.samples = 96 if DRAFT else 384
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    cw, ch = 46, 40
    scene.render.resolution_x, scene.render.resolution_y = cw * 4, ch * 4
    body = material("Cap", srgb((46, 45, 45)), 0.0, 0.26, 0.4, 0.5)
    cream = material("Index", srgb((250, 240, 204)), 0.0, 0.45)
    ci = cream.node_tree.nodes["Principled BSDF"]
    ci.inputs["Emission Color"].default_value = (*srgb((250, 240, 204)), 1)
    ci.inputs["Emission Strength"].default_value = 0.25
    high = 0.20
    py = G.H / 2.0 + high * 0.8 * ST * G.PPU                  # the cream line, not the foot, at the picture's centre
    y = wy(py, Z)
    w, d = 0.35 / 2.0, 0.34 / 2.0 / CT
    prof = [(-d, 0.0), (-0.96 * d, 0.62 * high), (-0.80 * d, 0.97 * high), (-0.55 * d, high), (-0.25 * d, 0.80 * high),
            (0.25 * d, 0.80 * high), (0.55 * d, high), (0.80 * d, 0.97 * high), (0.96 * d, 0.62 * high), (d, 0.0)]
    bm = bmesh.new()
    rings = [[bm.verts.new((sx * w * (1.0 - 0.10 * z / high), yy, z)) for yy, z in prof] for sx in (-1, 1)]
    for i in range(len(prof) - 1):
        bm.faces.new((rings[0][i], rings[0][i + 1], rings[1][i + 1], rings[1][i]))
    bm.faces.new(rings[1])
    bm.faces.new(list(reversed(rings[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Cap")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("Cap", me)
    o.location = (0, y, Z)
    scene.collection.objects.link(o)
    finish(o, "Cap", body, 0.014, 3)
    box("Line", (0, y, Z + 0.81 * high), (1.90 * w, 0.050, 0.014), cream, 0)
    floor = slab("Catcher", 0, 0, G.W, G.H, Z, 0.05, material("Floor", srgb((40, 40, 40)), 0.0, 0.7), 0)
    floor.is_shadow_catcher = True
    for name, loc, power, color, sx, sy in (("Key softbox", (-4, 4, 7), 190, (1.0, 0.96, 0.9), 5, 3),
                                            ("Front fill", (1, -6, 5), 70, (1.0, 0.98, 0.96), 7, 2),
                                            ("Right edge", (6, 1, 4), 80, (0.9, 0.95, 1.0), 2, 4)):
        bpy.ops.object.light_add(type="AREA", location=loc)
        lamp = bpy.context.object
        lamp.rotation_euler = (Vector((0, 0, Z)) - lamp.location).to_track_quat("-Z", "Y").to_euler()
        lamp.data.energy, lamp.data.color, lamp.data.shape = power, color, "RECTANGLE"
        lamp.data.size, lamp.data.size_y = sx, sy
    bpy.ops.object.camera_add(location=(0, -ST * 40, CT * 40), rotation=(T, 0, 0))
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = cw / G.PPU
    cam.data.clip_end = 500
    scene.camera = cam
    scene.render.filepath = str(OUT / "slider_cap.png")
    bpy.ops.render.render(write_still=True)


for page in PAGES_TO_RENDER:
    print("Rendering 3D plate:", page.id, flush=True)
    render_page(page)
    if page.keys:
        render_page(page, True)
