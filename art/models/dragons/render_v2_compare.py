"""
Headless Blender 5.3 renderer & side-by-side concept comparator for WingBound T-022 (WB_DragonV2_Medium_Red).
Renders:
  - Concept-angle hero render (Frame 10, matching art/concepts/dragon_03_red_epic.png camera & grey studio backdrop!)
  - Side-by-side comparison PNG (Reference concept on LEFT | Blender v2 render on RIGHT)
  - Standard turnaround views: front (Frame 1), side (Frame 1), flying (Frame 20), and 100px silhouette (Frame 1)

Usage:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background \
      art/models/dragons/WB_DragonV2_Medium_Red.blend \
      --python art/models/dragons/render_v2_compare.py -- --round 1
"""

import math
import os
import sys
import numpy as np
import bpy
from mathutils import Vector


def setup_eevee(res_x=1024, res_y=576, samples=32):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = samples
    for vt in ("AgX", "Filmic"):
        try:
            scene.view_settings.view_transform = vt
            break
        except Exception:
            pass
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.05


def setup_world(mode: str):
    scene = bpy.context.scene
    world = bpy.data.worlds.get("WB_V2StudioWorld") or bpy.data.worlds.new("WB_V2StudioWorld")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")

    if mode == "silhouette":
        bg.inputs["Color"].default_value = (0.94, 0.95, 0.96, 1.0)
        bg.inputs["Strength"].default_value = 1.0
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
        return

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    tex = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tex.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    elems = ramp.color_ramp.elements
    if mode == "concept":
        # Soft neutral light-grey studio sweep matching art/concepts/dragon_03_red_epic.png!
        elems[0].position = 0.0
        elems[0].color = (0.42, 0.42, 0.42, 1.0)
        elems[1].position = 0.52
        elems[1].color = (0.64, 0.64, 0.64, 1.0)
        e2 = elems.new(0.95)
        e2.color = (0.48, 0.48, 0.48, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    elif mode == "flying":
        elems[0].position = 0.0
        elems[0].color = (0.20, 0.34, 0.54, 1.0)
        elems[1].position = 0.50
        elems[1].color = (0.42, 0.58, 0.78, 1.0)
        e2 = elems.new(0.90)
        e2.color = (0.16, 0.28, 0.48, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    else:
        elems[0].position = 0.0
        elems[0].color = (0.36, 0.37, 0.39, 1.0)
        elems[1].position = 0.52
        elems[1].color = (0.56, 0.57, 0.59, 1.0)
        e2 = elems.new(0.92)
        e2.color = (0.42, 0.43, 0.45, 1.0)
        bg.inputs["Strength"].default_value = 0.85


def get_dragon_meshes():
    return [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("Studio_")]


def eval_world_pts(meshes):
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for obj in meshes:
        ev = obj.evaluated_get(deps)
        mesh = ev.to_mesh()
        mat = ev.matrix_world
        for v in mesh.vertices:
            pts.append(mat @ v.co)
        ev.to_mesh_clear()
    min_v = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    max_v = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return (min_v + max_v) * 0.5, min_v, max_v, pts


def setup_studio_lights_and_floor(center: Vector, radius: float, concept_style=True):
    for o in list(bpy.data.objects):
        if o.name.startswith("Studio_") and o.type != "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)

    def add_light(name, pos, target, energy, color, size):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.color = color
        ld.size = size
        lo = bpy.data.objects.new(name=name, object_data=ld)
        bpy.context.collection.objects.link(lo)
        lo.location = pos
        lo.rotation_euler = (target - pos).normalized().to_track_quat("-Z", "Y").to_euler()

    d = max(10.0, radius * 2.1)
    es = (d / 20.0) ** 2

    # Soft neutral light-grey studio lighting matching dragon_03_red_epic.png (warm-neutral key from front-right/top!)
    add_light("Studio_Key", center + Vector((d * 0.75, -d * 0.95, d * 1.15)), center, 17500.0 * es, (1.0, 0.97, 0.93), d * 0.90)
    add_light("Studio_Fill", center + Vector((-d * 1.05, -d * 0.65, d * 0.55)), center, 8200.0 * es, (0.90, 0.94, 1.0), d * 1.00)
    add_light("Studio_Rim", center + Vector((-d * 0.45, d * 1.15, d * 0.95)), center, 15500.0 * es, (1.0, 0.96, 0.90), d * 0.65)
    add_light("Studio_Bounce", center + Vector((0.0, -d * 0.35, -d * 0.80)), center, 2400.0 * es, (0.95, 0.92, 0.90), d * 1.0)

    # Large seamless studio grey floor matching background so no harsh horizon band cuts across the body!
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius * 5.0, depth=0.4, location=(center.x, center.y, -0.20))
    fl = bpy.context.active_object
    fl.name = "Studio_Floor"
    fmat = bpy.data.materials.new("Studio_FloorMat")
    bsdf = fmat.node_tree.nodes["Principled BSDF"]
    col = (0.43, 0.43, 0.43, 1.0) if concept_style else (0.42, 0.43, 0.45, 1.0)
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = 0.92
    fl.data.materials.append(fmat)
    return fl


def create_camera():
    cd = bpy.data.cameras.new("Studio_CamData")
    cd.lens = 45.0
    cd.clip_start = 0.1
    cd.clip_end = 500.0
    co = bpy.data.objects.new("Studio_Camera", cd)
    bpy.context.collection.objects.link(co)
    bpy.context.scene.camera = co
    return co


def frame_camera(cam_obj, pts, azim_deg: float, elev_deg: float, margin=1.15):
    scene = bpy.context.scene
    aspect = scene.render.resolution_x / float(scene.render.resolution_y)
    fov_x = cam_obj.data.angle_x
    fov_y = 2.0 * math.atan(math.tan(fov_x * 0.5) / aspect)

    # azim=0 -> -Y (front), azim=-40 -> front-left (-X, -Y) matching dragon_03_red_epic.png!
    az = math.radians(azim_deg)
    el = math.radians(elev_deg)
    cam_dir = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()

    world_up = Vector((0, 0, 1))
    right = world_up.cross(cam_dir)
    if right.length < 1e-4:
        right = Vector((1, 0, 0))
    right.normalize()
    up = cam_dir.cross(right).normalized()

    us = [p.dot(right) for p in pts]
    vs = [p.dot(up) for p in pts]
    ds = [p.dot(cam_dir) for p in pts]

    mid_u = (min(us) + max(us)) * 0.5
    mid_v = (min(vs) + max(vs)) * 0.5
    mid_d = (min(ds) + max(ds)) * 0.5
    target = right * mid_u + up * mid_v + cam_dir * mid_d

    tan_x = math.tan(fov_x * 0.5)
    tan_y = math.tan(fov_y * 0.5)
    req_dist = 2.0
    for u, v, d in zip(us, vs, ds):
        du = abs(u - mid_u) * margin
        dv = abs(v - mid_v) * margin
        dd = d - mid_d
        req_dist = max(req_dist, dd + du / tan_x, dd + dv / tan_y)

    cam_pos = target + cam_dir * req_dist
    cam_obj.location = cam_pos
    cam_obj.rotation_euler = (target - cam_pos).normalized().to_track_quat("-Z", "Y").to_euler()


def stitch_side_by_side(ref_path: str, render_path: str, out_path: str):
    """Stitches reference concept (LEFT) and our Blender render (RIGHT) at identical height via Blender Image + numpy."""
    img_ref = bpy.data.images.load(ref_path)
    img_ren = bpy.data.images.load(render_path)

    rw, rh = img_ren.size[0], img_ren.size[1]
    # Scale reference image to match render height & width cleanly
    img_ref.scale(rw, rh)

    p_ref = np.array(img_ref.pixels[:], dtype=np.float32).reshape((rh, rw, 4))
    p_ren = np.array(img_ren.pixels[:], dtype=np.float32).reshape((rh, rw, 4))

    # 8-pixel dark divider bar between reference (left) and our model (right)
    div = np.full((rh, 8, 4), [0.12, 0.12, 0.14, 1.0], dtype=np.float32)
    comb = np.concatenate([p_ref, div, p_ren], axis=1)

    out_w = comb.shape[1]
    out_img = bpy.data.images.new("CompareSideBySide", width=out_w, height=rh, alpha=True)
    out_img.pixels[:] = comb.flatten().tolist()
    out_img.filepath_raw = out_path
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(img_ref)
    bpy.data.images.remove(img_ren)
    bpy.data.images.remove(out_img)
    print(f"[COMPARE_OK] {out_path} ({out_w}x{rh})")


def render_silhouette(cam_obj, meshes, pts, out_png: str):
    scene = bpy.context.scene
    old_x, old_y = scene.render.resolution_x, scene.render.resolution_y
    scene.render.resolution_x = 128
    scene.render.resolution_y = 96

    bmat = bpy.data.materials.new("Studio_SilBlack")
    nt = bmat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (0, 0, 0, 1)
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    saved = {}
    for m in meshes:
        saved[m] = list(m.data.materials)
        m.data.materials.clear()
        m.data.materials.append(bmat)

    setup_world("silhouette")
    frame_camera(cam_obj, pts, -90.0, 4.0, margin=1.18)
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)

    for m, mats in saved.items():
        m.data.materials.clear()
        for mt in mats:
            m.data.materials.append(mt)
    scene.render.resolution_x, scene.render.resolution_y = old_x, old_y
    print(f"[SILHOUETTE_OK] {out_png}")


def parse_cli():
    argv = sys.argv
    extra = argv[argv.index("--") + 1 :] if "--" in argv else []
    opts = {"round": 1, "all_views": False}
    i = 0
    while i < len(extra):
        if extra[i] == "--round" and i + 1 < len(extra):
            opts["round"] = int(extra[i + 1])
            i += 2
        elif extra[i] == "--all-views":
            opts["all_views"] = True
            i += 1
        else:
            i += 1
    return opts


def main():
    opts = parse_cli()
    blend_path = bpy.data.filepath
    dragons_dir = os.path.dirname(blend_path)
    renders_dir = os.path.join(dragons_dir, "renders")
    os.makedirs(renders_dir, exist_ok=True)
    ref_path = os.path.abspath(os.path.join(dragons_dir, "..", "..", "concepts", "dragon_03_red_epic.png"))
    base_name = os.path.splitext(os.path.basename(blend_path))[0]

    meshes = get_dragon_meshes()
    cam_obj = create_camera()

    # 1. Concept-angle 16:9 render (matches dragon_03_red_epic.png 16:9 framing & front-left 3/4 camera!)
    setup_eevee(1024, 576, samples=32)
    bpy.context.scene.frame_set(10)
    bpy.context.view_layer.update()
    center, min_v, max_v, pts = eval_world_pts(meshes)
    fl = setup_studio_lights_and_floor(center, (max_v - min_v).length * 0.5, concept_style=True)
    fl.hide_render = False
    setup_world("concept")
    # Front-right 3/4 view (+44 deg -> dragon faces LEFT just like art/concepts/dragon_03_red_epic.png!)
    frame_camera(cam_obj, pts, azim_deg=44.0, elev_deg=5.0, margin=1.12)
    hero_png = os.path.join(renders_dir, f"WB_DragonV2_Red_round{opts['round']}_hero.png")
    bpy.context.scene.render.filepath = hero_png
    bpy.ops.render.render(write_still=True)
    print(f"[HERO_OK] {hero_png}")

    # Stitch Reference (LEFT) vs Round N Render (RIGHT)
    cmp_png = os.path.join(renders_dir, f"WB_DragonV2_Red_round{opts['round']}_compare.png")
    stitch_side_by_side(ref_path, hero_png, cmp_png)

    # 2. Optional full turnaround suite (front, side, flying, 100px silhouette)
    if opts["all_views"]:
        setup_eevee(1024, 768, samples=32)
        for vname, frame, az, el, is_fly in [
            ("front", 1, 0.0, 8.0, False),
            ("side", 1, 90.0, 5.0, False),
            ("flying", 20, 38.0, 14.0, True),
        ]:
            bpy.context.scene.frame_set(frame)
            bpy.context.view_layer.update()
            c, mn, mx, p_list = eval_world_pts(meshes)
            fl = setup_studio_lights_and_floor(c, (mx - mn).length * 0.5, concept_style=False)
            fl.hide_render = is_fly
            setup_world("flying" if is_fly else "turnaround")
            frame_camera(cam_obj, p_list, az, el, margin=1.15)
            out_p = os.path.join(renders_dir, f"{base_name}_{vname}.png")
            bpy.context.scene.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"[VIEW_OK] {out_p}")

        # 100px phone readability silhouette (Frame 1)
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        c, mn, mx, p_list = eval_world_pts(meshes)
        fl = setup_studio_lights_and_floor(c, (mx - mn).length * 0.5, concept_style=False)
        fl.hide_render = True
        render_silhouette(cam_obj, meshes, p_list, os.path.join(renders_dir, f"{base_name}_silhouette.png"))


if __name__ == "__main__":
    main()
