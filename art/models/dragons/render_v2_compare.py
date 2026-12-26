"""
Headless Blender 5.3 renderer & side-by-side concept comparator for WingBound T-022 Review 1 fixes.
Renders EVERY round:
  1. Matched-framing 16:9 hero render (dragon fills frame just like art/concepts/dragon_03_red_epic.png, head turned left!)
  2. Side-by-side comparison PNG (Reference LEFT | Our Render RIGHT)
  3. Three mandatory close-up inspection renders:
       - closeup_head  (wedge profile, brow shelf, separate jaw + mouth groove, 3 cheek spikes, snout plates, ringed horns + tips)
       - closeup_chest (11 curved flat-shaded V-plates, shoulder plates, S-neck, smooth raised saddle cradle)
       - closeup_wing  (wing arm, elbow bulge, wrist knuckle, curved fingers, ONE smooth concave-arc sheet — zero tabs/holes!)
  4. Optional full turnaround views (--all-views): front, side, flying, 100px silhouette.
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
        scene.view_settings.look = "AgX - Medium Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.25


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
    if mode == "flying":
        elems[0].position = 0.0
        elems[0].color = (0.20, 0.34, 0.54, 1.0)
        elems[1].position = 0.50
        elems[1].color = (0.44, 0.60, 0.80, 1.0)
        e2 = elems.new(0.90)
        e2.color = (0.18, 0.30, 0.50, 1.0)
        bg.inputs["Strength"].default_value = 0.95
    else:
        # Seamless bright neutral studio sweep closely matching art/concepts/dragon_03_red_epic.png!
        elems[0].position = 0.0
        elems[0].color = (0.58, 0.58, 0.57, 1.0)
        elems[1].position = 0.55
        elems[1].color = (0.64, 0.64, 0.63, 1.0)
        e2 = elems.new(0.95)
        e2.color = (0.52, 0.52, 0.52, 1.0)
        bg.inputs["Strength"].default_value = 0.95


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


def setup_studio_lights_and_floor(center: Vector, radius: float):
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

    # Balanced softbox studio lighting matching concept brightness & warm red readability (no grey-white glare!)
    add_light("Studio_Key", center + Vector((d * 0.68, -d * 0.95, d * 1.10)), center, 21000.0 * es, (1.0, 0.96, 0.92), d * 1.05)
    add_light("Studio_Fill", center + Vector((-d * 1.05, -d * 0.65, d * 0.50)), center, 11500.0 * es, (0.94, 0.96, 1.0), d * 1.20)
    add_light("Studio_Rim", center + Vector((-d * 0.25, d * 1.10, d * 0.85)), center, 13000.0 * es, (1.0, 0.95, 0.88), d * 0.85)
    add_light("Studio_UnderBounce", center + Vector((d * 0.25, -d * 0.70, -d * 0.25)), center, 4200.0 * es, (1.0, 0.94, 0.90), d * 1.10)

    # Wide seamless shadow-catcher / matched neutral matte floor (no harsh horizon strip!)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius * 12.0, depth=0.4, location=(center.x, center.y, -0.20))
    fl = bpy.context.active_object
    fl.name = "Studio_Floor"
    fmat = bpy.data.materials.new("Studio_FloorMat")
    bsdf = fmat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.58, 0.58, 0.57, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.98
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.05
    fl.data.materials.append(fmat)
    return fl


def create_camera():
    cd = bpy.data.cameras.new("Studio_CamData")
    cd.lens = 48.0
    cd.clip_start = 0.1
    cd.clip_end = 500.0
    co = bpy.data.objects.new("Studio_Camera", cd)
    bpy.context.collection.objects.link(co)
    bpy.context.scene.camera = co
    return co


def frame_camera(cam_obj, pts, azim_deg: float, elev_deg: float, margin=1.05):
    scene = bpy.context.scene
    aspect = scene.render.resolution_x / float(scene.render.resolution_y)
    fov_x = cam_obj.data.angle_x
    fov_y = 2.0 * math.atan(math.tan(fov_x * 0.5) / aspect)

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


def aim_camera(cam_obj, pos: Vector, target: Vector, lens=55.0):
    cam_obj.data.lens = lens
    cam_obj.location = pos
    cam_obj.rotation_euler = (target - pos).normalized().to_track_quat("-Z", "Y").to_euler()


def stitch_side_by_side(ref_path: str, render_path: str, out_path: str):
    img_ref = bpy.data.images.load(ref_path)
    img_ren = bpy.data.images.load(render_path)
    rw, rh = img_ren.size[0], img_ren.size[1]
    img_ref.scale(rw, rh)

    p_ref = np.array(img_ref.pixels[:], dtype=np.float32).reshape((rh, rw, 4))
    p_ren = np.array(img_ren.pixels[:], dtype=np.float32).reshape((rh, rw, 4))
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
    cam_obj.data.lens = 48.0
    frame_camera(cam_obj, pts, 90.0, 4.0, margin=1.12)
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
    opts = {"tag": "rev1_r2", "all_views": False}
    i = 0
    while i < len(extra):
        if extra[i] == "--tag" and i + 1 < len(extra):
            opts["tag"] = extra[i + 1]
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
    tag = opts["tag"]

    meshes = get_dragon_meshes()
    cam_obj = create_camera()

    # 1. Concept-angle 16:9 hero render (tight margin=1.03 so dragon fills frame just like dragon_03_red_epic.png!)
    setup_eevee(1024, 576, samples=32)
    bpy.context.scene.frame_set(10)
    bpy.context.view_layer.update()
    center, min_v, max_v, pts = eval_world_pts(meshes)
    fl = setup_studio_lights_and_floor(center, (max_v - min_v).length * 0.5)
    fl.hide_render = False
    setup_world("concept")
    cam_obj.data.lens = 48.0
    frame_camera(cam_obj, pts, azim_deg=54.0, elev_deg=5.0, margin=1.03)

    hero_png = os.path.join(renders_dir, f"WB_DragonV2_Red_{tag}_hero.png")
    bpy.context.scene.render.filepath = hero_png
    bpy.ops.render.render(write_still=True)
    print(f"[HERO_OK] {hero_png}")

    cmp_png = os.path.join(renders_dir, f"WB_DragonV2_Red_{tag}_compare.png")
    stitch_side_by_side(ref_path, hero_png, cmp_png)

    # 2. THREE MANDATORY CLOSE-UPS (Head+Horns, Chest+V-Plates+Saddle, Full Near Wing) on Frame 10 Hero Pose!
    setup_eevee(768, 768, samples=32)
    # 2a. Head & ALL 3 pairs of ringed flame horns (including dull #B5502A tips!)
    head_target = Vector((0.3, -4.4, 11.4))
    aim_camera(cam_obj, head_target + Vector((7.6, -6.2, 0.8)), head_target, lens=56.0)
    cu_head = os.path.join(renders_dir, f"WB_DragonV2_Red_{tag}_closeup_head.png")
    bpy.context.scene.render.filepath = cu_head
    bpy.ops.render.render(write_still=True)
    print(f"[CLOSEUP_OK] {cu_head}")

    # 2b. Chest V-plates (11 curved overlapping plates), shoulder armor & smooth raised saddle!
    chest_target = Vector((0.5, -2.8, 5.4))
    aim_camera(cam_obj, chest_target + Vector((8.8, -9.5, 1.5)), chest_target, lens=52.0)
    cu_chest = os.path.join(renders_dir, f"WB_DragonV2_Red_{tag}_closeup_chest.png")
    bpy.context.scene.render.filepath = cu_chest
    bpy.ops.render.render(write_still=True)
    print(f"[CLOSEUP_OK] {cu_chest}")

    # 2c. Full Near Wing (arm, elbow bulge, wrist knuckle, 4 curved fingers & smooth concave-arc sheet!)
    wing_target = Vector((10.5, 3.0, 11.4))
    aim_camera(cam_obj, wing_target + Vector((15.5, -16.5, 1.8)), wing_target, lens=44.0)
    cu_wing = os.path.join(renders_dir, f"WB_DragonV2_Red_{tag}_closeup_wing.png")
    bpy.context.scene.render.filepath = cu_wing
    bpy.ops.render.render(write_still=True)
    print(f"[CLOSEUP_OK] {cu_wing}")

    # 3. Optional full turnaround suite (front, side, flying, 100px silhouette)
    if opts["all_views"]:
        setup_eevee(1024, 768, samples=32)
        cam_obj.data.lens = 48.0
        for vname, frame, az, el, is_fly in [
            ("front", 1, 0.0, 8.0, False),
            ("side", 1, 90.0, 5.0, False),
            ("flying", 20, 38.0, 14.0, True),
        ]:
            bpy.context.scene.frame_set(frame)
            bpy.context.view_layer.update()
            c, mn, mx, p_list = eval_world_pts(meshes)
            fl = setup_studio_lights_and_floor(c, (mx - mn).length * 0.5)
            fl.hide_render = is_fly
            setup_world("flying" if is_fly else "concept")
            frame_camera(cam_obj, p_list, az, el, margin=1.10)
            out_p = os.path.join(renders_dir, f"{base_name}_{vname}.png")
            bpy.context.scene.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"[VIEW_OK] {out_p}")

        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        c, mn, mx, p_list = eval_world_pts(meshes)
        fl = setup_studio_lights_and_floor(c, (mx - mn).length * 0.5)
        fl.hide_render = True
        render_silhouette(cam_obj, meshes, p_list, os.path.join(renders_dir, f"{base_name}_silhouette.png"))


if __name__ == "__main__":
    main()
