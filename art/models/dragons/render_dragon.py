"""
Headless Blender 5.3 studio renderer for WingBound dragons (T-012).
Supports:
  - front, side, flying, hero (3/4 standing) renders with sunny bright studio lighting
    aligned to docs/style-guide.md (no harsh specular blowouts, readable sky contrast for white dragons!)
  - silhouette (100px-wide solid-black silhouette check per docs/style-guide.md phone readability rule!)

Usage:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background <model.blend> \
      --python art/models/dragons/render_dragon.py -- --out-dir art/models/dragons/renders --views front,side,flying
"""

import math
import os
import sys
import bpy
from mathutils import Vector


def setup_render_settings(res_x=1024, res_y=768, samples=24):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False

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
    scene.view_settings.exposure = 0.0


def setup_world_gradient(mode: str):
    scene = bpy.context.scene
    world = bpy.data.worlds.get("WB_StudioWorld") or bpy.data.worlds.new("WB_StudioWorld")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")

    if mode == "silhouette":
        bg.inputs["Color"].default_value = (0.94, 0.96, 0.98, 1.0)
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
        # Sunny daytime sky backdrop (tests white-dragon sky visibility directly!)
        elems[0].position = 0.0
        elems[0].color = (0.18, 0.34, 0.58, 1.0)
        elems[1].position = 0.48
        elems[1].color = (0.36, 0.56, 0.80, 1.0)
        e2 = elems.new(0.88)
        e2.color = (0.14, 0.28, 0.54, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    else:
        # Clean studio slate-blue gradient (readable contrast for all 6 colors from White to Black)
        elems[0].position = 0.0
        elems[0].color = (0.10, 0.14, 0.20, 1.0)
        elems[1].position = 0.50
        elems[1].color = (0.24, 0.30, 0.40, 1.0)
        e2 = elems.new(0.90)
        e2.color = (0.12, 0.17, 0.26, 1.0)
        bg.inputs["Strength"].default_value = 0.82


def get_dragon_meshes():
    return [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("Studio_")]


def eval_world_bounds(meshes):
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for obj in meshes:
        ev = obj.evaluated_get(deps)
        mesh = ev.to_mesh()
        mat = ev.matrix_world
        for v in mesh.vertices:
            pts.append(mat @ v.co)
        ev.to_mesh_clear()
    if not pts:
        return Vector((0, 0, 0)), Vector((-1, -1, -1)), Vector((1, 1, 1)), []
    min_v = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    max_v = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = (min_v + max_v) * 0.5
    return center, min_v, max_v, pts


def setup_lights_and_ground(center: Vector, radius: float):
    for o in list(bpy.data.objects):
        if o.name.startswith("Studio_") and o.type != "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)

    def add_area_light(name, pos, target, energy, color, size):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.color = color
        ld.size = size
        lo = bpy.data.objects.new(name=name, object_data=ld)
        bpy.context.collection.objects.link(lo)
        lo.location = pos
        direction = (target - pos).normalized()
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lo

    d = max(8.0, radius * 2.2)
    e_scale = (d / 20.0) ** 2

    # Warm sunny key + bright cool sky fill + crisp rim (docs/style-guide.md: sunny, bright ambient!)
    add_area_light("Studio_Key", center + Vector((d * 0.85, -d * 1.05, d * 0.95)), center, 15000.0 * e_scale, (1.0, 0.96, 0.90), d * 0.65)
    add_area_light("Studio_Fill", center + Vector((-d * 1.05, -d * 0.75, d * 0.55)), center, 8000.0 * e_scale, (0.80, 0.90, 1.0), d * 0.85)
    add_area_light("Studio_Rim", center + Vector((-d * 0.40, d * 1.15, d * 0.85)), center, 18000.0 * e_scale, (0.90, 0.96, 1.0), d * 0.50)
    add_area_light("Studio_Bounce", center + Vector((0.0, -d * 0.35, -d * 0.85)), center, 3400.0 * e_scale, (0.86, 0.90, 0.96), d * 0.95)

    # Subtle neutral stone turntable disc at Z = 0
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius * 1.25, depth=0.35, location=(center.x, center.y, -0.18))
    ground = bpy.context.active_object
    ground.name = "Studio_Ground"
    gmat = bpy.data.materials.new("Studio_GroundMat")
    bsdf = gmat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.16, 0.19, 0.24, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.82
    ground.data.materials.append(gmat)
    return ground


def create_camera():
    cam_data = bpy.data.cameras.new("Studio_CameraData")
    cam_data.lens = 50.0
    cam_data.clip_start = 0.1
    cam_data.clip_end = 500.0
    cam_obj = bpy.data.objects.new("Studio_Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    return cam_obj


def frame_camera(cam_obj, pts, azim_deg: float, elev_deg: float, margin=1.16):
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
    look_dir = (target - cam_pos).normalized()
    cam_obj.rotation_euler = look_dir.to_track_quat("-Z", "Y").to_euler()


def render_silhouette_view(cam_obj, meshes, pts, out_png: str):
    """100px-wide solid-black silhouette check per docs/style-guide.md phone readability rule."""
    scene = bpy.context.scene
    old_x, old_y = scene.render.resolution_x, scene.render.resolution_y
    scene.render.resolution_x = 128
    scene.render.resolution_y = 96

    black_mat = bpy.data.materials.new("Studio_SilhouetteBlack")
    nt = black_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    saved_mats = {}
    for m in meshes:
        saved_mats[m] = list(m.data.materials)
        m.data.materials.clear()
        m.data.materials.append(black_mat)

    setup_world_gradient("silhouette")
    frame_camera(cam_obj, pts, 90.0, 4.0, margin=1.18)
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)

    for m, mats in saved_mats.items():
        m.data.materials.clear()
        for mt in mats:
            m.data.materials.append(mt)
    scene.render.resolution_x, scene.render.resolution_y = old_x, old_y
    print(f"[SILHOUETTE_OK] {out_png}")


def parse_cli():
    argv = sys.argv
    extra = argv[argv.index("--") + 1 :] if "--" in argv else []
    opts = {"out_dir": None, "views": ["front", "side", "flying"], "res": (1024, 768)}
    i = 0
    while i < len(extra):
        if extra[i] == "--out-dir" and i + 1 < len(extra):
            opts["out_dir"] = extra[i + 1]
            i += 2
        elif extra[i] == "--views" and i + 1 < len(extra):
            opts["views"] = [v.strip().lower() for v in extra[i + 1].split(",") if v.strip()]
            i += 2
        elif extra[i] == "--res" and i + 1 < len(extra):
            w, h = extra[i + 1].lower().split("x")
            opts["res"] = (int(w), int(h))
            i += 2
        else:
            i += 1
    return opts


def main():
    opts = parse_cli()
    blend_path = bpy.data.filepath
    base_name = os.path.splitext(os.path.basename(blend_path))[0]
    out_dir = opts["out_dir"] or os.path.join(os.path.dirname(blend_path), "renders")
    os.makedirs(out_dir, exist_ok=True)

    setup_render_settings(opts["res"][0], opts["res"][1])
    meshes = get_dragon_meshes()
    cam_obj = create_camera()

    VIEW_PRESETS = {
        "front": (1, 0.0, 9.0, False, 1.18),
        "side": (1, 90.0, 6.0, False, 1.16),
        "hero": (1, 34.0, 14.0, False, 1.16),
        "flying": (20, 36.0, 14.0, True, 1.14),
    }

    for view_name in opts["views"]:
        if view_name == "silhouette":
            bpy.context.scene.frame_set(1)
            bpy.context.view_layer.update()
            center, min_v, max_v, pts = eval_world_bounds(meshes)
            ground = setup_lights_and_ground(center, (max_v - min_v).length * 0.5)
            ground.hide_render = True
            render_silhouette_view(cam_obj, meshes, pts, os.path.join(out_dir, f"{base_name}_silhouette.png"))
            continue

        if view_name not in VIEW_PRESETS:
            print(f"[WARN] Unknown view '{view_name}', skipping")
            continue
        frame, az, el, is_fly, margin = VIEW_PRESETS[view_name]
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()

        center, min_v, max_v, pts = eval_world_bounds(meshes)
        radius = (max_v - min_v).length * 0.5
        ground = setup_lights_and_ground(center, radius)
        ground.hide_render = is_fly
        setup_world_gradient("flying" if is_fly else "studio")
        frame_camera(cam_obj, pts, az, el, margin=margin)

        out_png = os.path.join(out_dir, f"{base_name}_{view_name}.png")
        bpy.context.scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        print(f"[RENDER_OK] {out_png}")


if __name__ == "__main__":
    main()
