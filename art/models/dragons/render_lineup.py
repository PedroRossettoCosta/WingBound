"""
Renders a side-by-side scale & silhouette lineup of all 6 WingBound slice dragons at their exact
relative scales (Small 0.85 / 0.90, Medium 1.00 / 1.05, Large 1.30 / 1.35) so Pedro can judge
size differentiation, horns, tails, and palette readability at a glance.

Usage:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background \
      --python art/models/dragons/render_lineup.py
"""

import math
import os
import bpy
from mathutils import Vector, Euler

DRAGON_ORDER = [
    ("WB_Dragon_Small_Green", -50.0),
    ("WB_Dragon_Small_DarkNavyBlue", -32.0),
    ("WB_Dragon_Medium_Brown", -13.0),
    ("WB_Dragon_Medium_Red", 8.0),
    ("WB_Dragon_Large_WhiteBlueEyes", 31.0),
    ("WB_Dragon_Large_Black", 58.0),
]


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    renders_dir = os.path.join(script_dir, "renders")
    os.makedirs(renders_dir, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 24
    for vt in ("AgX", "Filmic"):
        try:
            scene.view_settings.view_transform = vt
            break
        except Exception:
            pass

    # Sunny horizon backdrop (tests White dragon against sky AND DarkNavy/Black against ground!)
    world = bpy.data.worlds.new("LineupWorld")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    tex = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tex.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    elems = ramp.color_ramp.elements
    elems[0].position = 0.0
    elems[0].color = (0.14, 0.22, 0.34, 1.0)
    elems[1].position = 0.50
    elems[1].color = (0.34, 0.52, 0.74, 1.0)
    e2 = elems.new(0.88)
    e2.color = (0.15, 0.28, 0.52, 1.0)
    bg.inputs["Strength"].default_value = 0.88

    # Append each dragon's objects into the lineup scene on Frame 1 (Standing, angled 22 deg for 3/4 readability!)
    for base_name, x_offset in DRAGON_ORDER:
        bpath = os.path.join(script_dir, f"{base_name}.blend")
        with bpy.data.libraries.load(bpath, link=False) as (data_from, data_to):
            data_to.objects = list(data_from.objects)
        root_obj = None
        for obj in data_to.objects:
            if obj is not None:
                bpy.context.collection.objects.link(obj)
                if obj.name.endswith("_Root"):
                    root_obj = obj
        if root_obj is not None:
            # Clear root animation so we can position cleanly along the lineup stage while keeping pose on children
            if root_obj.animation_data:
                root_obj.animation_data_clear()
            root_obj.location = Vector((x_offset, 0.0, root_obj.location.z))
            root_obj.rotation_euler = Euler((0.0, 0.0, math.radians(24.0)), "XYZ")

    scene.frame_set(1)
    bpy.context.view_layer.update()

    # Ground runway platform
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.0, 2.0, -0.5))
    floor = bpy.context.active_object
    floor.scale = (210.0, 58.0, 1.0)
    fmat = bpy.data.materials.new("LineupFloorMat")
    bsdf = fmat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.20, 0.23, 0.27, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    floor.data.materials.append(fmat)

    # Studio lights spanning the entire lineup
    def add_light(name, pos, target, energy, color, size_x, size_y):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = size_x
        ld.size_y = size_y
        ld.energy = energy
        ld.color = color
        lo = bpy.data.objects.new(name=name, object_data=ld)
        bpy.context.collection.objects.link(lo)
        lo.location = pos
        lo.rotation_euler = (target - pos).normalized().to_track_quat("-Z", "Y").to_euler()

    center = Vector((4.0, 0.0, 9.0))
    add_light("Lineup_Key", Vector((28.0, -90.0, 70.0)), center, 340000.0, (1.0, 0.96, 0.90), 120.0, 38.0)
    add_light("Lineup_Fill", Vector((-35.0, -75.0, 42.0)), center, 170000.0, (0.80, 0.90, 1.0), 120.0, 32.0)
    add_light("Lineup_Rim", Vector((4.0, 80.0, 56.0)), center, 300000.0, (0.90, 0.96, 1.0), 140.0, 30.0)

    # Wide hero lineup camera framing ALL 6 dragons cleanly from Small Green (left) to Large Black (right)
    cam_data = bpy.data.cameras.new("LineupCamData")
    cam_data.lens = 42.0
    cam_data.clip_end = 800.0
    cam_obj = bpy.data.objects.new("LineupCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    cam_obj.location = Vector((4.0, -172.0, 22.0))
    cam_obj.rotation_euler = (Vector((4.0, 2.0, 9.0)) - cam_obj.location).normalized().to_track_quat("-Z", "Y").to_euler()

    out_png = os.path.join(renders_dir, "WB_Dragons_SizeLineup.png")
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    print(f"[LINEUP_OK] {out_png}")


if __name__ == "__main__":
    main()
