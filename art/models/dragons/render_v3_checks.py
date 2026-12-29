"""
Headless Blender 5.3 Renderer, Pixel-RGB Auditor & Deform Test Suite for WingBound Dragon V3 (T-083)
====================================================================================================
Uses the EXACT same studio lighting (Standard view transform, 4:1 upper-left Key, seamless curved cyclorama)
and hero camera angle (az=54 deg, el=5 deg, lens=48) as V2 so Art Director comparisons are apples-to-apples!

Outputs into art/models/dragons/renders/:
  1. WB_DragonV3_Medium_Red_<tag>_hero.png           (1024x576 hero camera)
  2. WB_DragonV3_Medium_Red_<tag>_compare.png        (side-by-side vs concept art at matched scale)
  3. WB_DragonV3_Medium_Red_<tag>_side.png           (1024x768 Frame 1 standing side profile)
  4. WB_DragonV3_Medium_Red_<tag>_front.png          (1024x768 Frame 1 front profile: horns, chest, wings)
  5. WB_DragonV3_Medium_Red_<tag>_closeups.png       (1536x1536 2x2 sheet: Head 3/4, Chest+Arm, Wing skin, Quarter-size preview)
  6. WB_DragonV3_Medium_Red_<tag>_deform_sheet.png   (1920x1080 3x2 sheet: Wing Up, Wing Down, Wing Folded,
                                                      Folded Haunch/Arm Close-Up, Neck/Trunk/Tail S-Bend, Deep Crouch)

Also prints exact automated Look-Sheet measurements:
  - Rendered hero RGB averages at Chest (~105,45,39), Flank (~55,15,13), Mid-Wing (~85,33,28), Inner-Wing, Trailing-Edge
  - Geometry ratios: Upper wing arm / front leg (>=1.0x), Mid-forearm / front leg (>=0.7x),
    Chest depth (>=5.0 / 1.4x V2), Tail root / hind thigh (>=0.5x), Tail blade / pre-blade (>=2.0x)
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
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
    scene.view_settings.view_transform = "Standard"
    try:
        scene.view_settings.look = "None"
    except Exception:
        pass
    scene.view_settings.exposure = 0.14


def setup_world():
    scene = bpy.context.scene
    world = bpy.data.worlds.get("WB_V3StudioWorld") or bpy.data.worlds.new("WB_V3StudioWorld")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.56, 0.56, 0.55, 1.0)
    bg.inputs["Strength"].default_value = 0.24
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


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


def build_seamless_cyclorama(center: Vector, radius: float, azim_deg: float):
    for o in list(bpy.data.objects):
        if o.name == "Studio_Cyc":
            bpy.data.objects.remove(o, do_unlink=True)

    az = math.radians(azim_deg)
    cam_fwd = Vector((math.sin(az), -math.cos(az), 0.0)).normalized()
    back_dir = -cam_fwd
    right_dir = Vector((0, 0, 1)).cross(cam_fwd).normalized()

    w_half = radius * 7.0
    front_len = radius * 4.5
    curve_start = radius * 1.4
    curve_r = radius * 3.8
    wall_h = radius * 5.0

    prof = [(-front_len, 0.0), (curve_start, 0.0)]
    n_arc = 18
    for i in range(1, n_arc + 1):
        th = (math.pi * 0.5) * (i / float(n_arc))
        prof.append((curve_start + curve_r * math.sin(th), curve_r * (1.0 - math.cos(th))))
    prof.append((curve_start + curve_r, curve_r + wall_h))

    bm = bmesh.new()
    rows = []
    n_w = 16
    for db, zv in prof:
        row = []
        for wi in range(n_w + 1):
            u = -1.0 + 2.0 * (wi / float(n_w))
            p = Vector((center.x, center.y, 0.0)) + back_dir * db + right_dir * (u * w_half) + Vector((0, 0, zv))
            row.append(bm.verts.new(p))
        rows.append(row)
    for i in range(len(rows) - 1):
        for j in range(n_w):
            f = bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
            f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mdata = bpy.data.meshes.new("Studio_Cyc_Mesh")
    bm.to_mesh(mdata)
    bm.free()
    cyc = bpy.data.objects.new("Studio_Cyc", mdata)
    bpy.context.collection.objects.link(cyc)

    cmat = bpy.data.materials.new("Studio_CycMat")
    bsdf = cmat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.43, 0.43, 0.42, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.98
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.02
    cyc.data.materials.append(cmat)
    return cyc


def setup_studio_lights_and_cyc(center: Vector, radius: float, azim_deg: float, show_cyc: bool = True):
    for o in list(bpy.data.objects):
        if o.name.startswith("Studio_") and o.type != "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)

    az = math.radians(azim_deg)
    cam_dir = Vector((math.sin(az), -math.cos(az), 0.0)).normalized()
    right = Vector((0, 0, 1)).cross(cam_dir).normalized()
    left = -right
    up = Vector((0, 0, 1))

    def add_light(name, pos, target, energy, color, size):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.color = color
        ld.size = size
        lo = bpy.data.objects.new(name=name, object_data=ld)
        bpy.context.collection.objects.link(lo)
        lo.location = pos
        lo.rotation_euler = (target - pos).normalized().to_track_quat("-Z", "Y").to_euler()

    d = max(12.0, radius * 2.2)
    es = (d / 20.0) ** 2
    key_e = 18500.0 * es
    fill_e = key_e * 0.25
    rim_e = key_e * 0.30

    add_light("Studio_Key", center + cam_dir * (d * 0.85) + left * (d * 0.85) + up * (d * 1.10), center, key_e, (1.0, 0.97, 0.94), d * 0.65)
    add_light("Studio_Fill", center + cam_dir * (d * 0.70) + right * (d * 1.05) + up * (d * 0.45), center, fill_e, (0.94, 0.96, 1.0), d * 1.15)
    add_light("Studio_Rim", center - cam_dir * (d * 1.05) + right * (d * 0.35) + up * (d * 0.95), center, rim_e, (1.0, 0.96, 0.92), d * 0.75)

    cyc = build_seamless_cyclorama(center, radius, azim_deg)
    cyc.hide_render = not show_cyc
    return cyc


def create_camera():
    cd = bpy.data.cameras.new("Studio_CamData")
    cd.lens = 48.0
    cd.clip_start = 0.1
    cd.clip_end = 500.0
    co = bpy.data.objects.new("Studio_Camera", cd)
    bpy.context.collection.objects.link(co)
    bpy.context.scene.camera = co
    return co


def frame_camera(cam_obj, pts, azim_deg: float, elev_deg: float, margin=1.04):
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


def aim_camera(cam_obj, pos: Vector, target: Vector, lens=54.0):
    cam_obj.data.lens = lens
    cam_obj.location = pos
    cam_obj.rotation_euler = (target - pos).normalized().to_track_quat("-Z", "Y").to_euler()


def load_png_np(path: str):
    im = bpy.data.images.load(path)
    w, h = im.size[0], im.size[1]
    arr = np.array(im.pixels[:], dtype=np.float32).reshape((h, w, 4))
    bpy.data.images.remove(im)
    return arr


def save_np_png(arr: np.ndarray, out_path: str):
    h, w = arr.shape[0], arr.shape[1]
    im = bpy.data.images.new(os.path.basename(out_path), width=w, height=h, alpha=True)
    im.pixels[:] = np.clip(arr, 0.0, 1.0).flatten().tolist()
    im.filepath_raw = out_path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def stitch_grid(panels_top_to_bottom_rows, out_path: str, border=8):
    """Stitches a list of rows (top row first!) of equal-sized (H,W,4) float32 panels into one clean PNG."""
    ph, pw = panels_top_to_bottom_rows[0][0].shape[:2]
    div_v = np.full((ph, border, 4), [0.14, 0.14, 0.16, 1.0], dtype=np.float32)
    row_imgs = []
    for row in panels_top_to_bottom_rows:
        chunks = []
        for i, p in enumerate(row):
            if i > 0:
                chunks.append(div_v)
            chunks.append(p)
        row_imgs.append(np.concatenate(chunks, axis=1))
    div_h = np.full((border, row_imgs[0].shape[1], 4), [0.14, 0.14, 0.16, 1.0], dtype=np.float32)
    # Blender pixel buffer is bottom-to-top, so reverse row order before axis=0 concat!
    v_chunks = []
    for i, r in enumerate(reversed(row_imgs)):
        if i > 0:
            v_chunks.append(div_h)
        v_chunks.append(r)
    comb = np.concatenate(v_chunks, axis=0)
    save_np_png(comb, out_path)
    print(f"[SHEET_OK] {out_path} ({comb.shape[1]}x{comb.shape[0]})")


def stitch_side_by_side(ref_path: str, render_path: str, out_path: str):
    img_ref = bpy.data.images.load(ref_path)
    img_ren = bpy.data.images.load(render_path)
    rw, rh = img_ren.size[0], img_ren.size[1]
    img_ref.scale(rw, rh)
    p_ref = np.array(img_ref.pixels[:], dtype=np.float32).reshape((rh, rw, 4))
    p_ren = np.array(img_ren.pixels[:], dtype=np.float32).reshape((rh, rw, 4))
    div = np.full((rh, 8, 4), [0.12, 0.12, 0.14, 1.0], dtype=np.float32)
    comb = np.concatenate([p_ref, div, p_ren], axis=1)
    save_np_png(comb, out_path)
    bpy.data.images.remove(img_ref)
    bpy.data.images.remove(img_ren)
    print(f"[COMPARE_OK] {out_path} ({comb.shape[1]}x{comb.shape[0]})")


def make_quarter_size_panel(hero_png: str, target_w: int, target_h: int):
    """Downscales hero render to 25% (256x144) and upscales nearest-neighbor onto a target_w x target_h slate so quarter-size readability is obvious!"""
    im = bpy.data.images.load(hero_png)
    im.scale(256, 144)
    small = np.array(im.pixels[:], dtype=np.float32).reshape((144, 256, 4))
    bpy.data.images.remove(im)
    # Nearest-neighbor upscale 3x -> 768x432 centered on neutral backdrop
    up = np.repeat(np.repeat(small, 3, axis=0), 3, axis=1)  # 432 x 768
    canvas = np.full((target_h, target_w, 4), [0.22, 0.22, 0.24, 1.0], dtype=np.float32)
    uh, uw = min(up.shape[0], target_h), min(up.shape[1], target_w)
    y0 = (target_h - uh) // 2
    x0 = (target_w - uw) // 2
    canvas[y0 : y0 + uh, x0 : x0 + uw] = up[:uh, :uw]
    return canvas


def audit_hero_rgb(hero_png: str, cam_obj, meshes):
    """Samples rendered hero PNG around projected 3D points on Chest, Flank, Mid-Wing, Inner-Wing & Trailing-Edge!"""
    scene = bpy.context.scene
    arr = load_png_np(hero_png)
    h, w = arr.shape[:2]

    # Sample in posed Frame 10 world coords by ray-casting or projecting mesh-surface anchor points
    # Find nearest evaluated vertex to each anatomical probe so pose rotation is accounted for!
    deps = bpy.context.evaluated_depsgraph_get()
    obj = meshes[0]
    ev = obj.evaluated_get(deps)
    em = ev.to_mesh()
    mat = ev.matrix_world
    pts_w = np.array([list(mat @ v.co) for v in em.vertices], dtype=np.float32)
    ev.to_mesh_clear()

    probes = [
        ("Chest_Plates",  Vector((0.2, -5.0, 4.7)),  "target ~(105, 45, 39) +/-15"),
        ("Flank_Side",    Vector((1.8, -0.4, 4.7)),  "target ~( 55, 15, 13) +/-15"),
        ("Mid_Wing",      Vector((10.8, 4.0, 12.0)), "target ~( 85, 33, 28) +/-15"),
        ("Inner_Wing",    Vector((6.8,  2.6, 10.4)), "should be clearly lighter than Mid_Wing"),
        ("Trailing_Edge", Vector((13.0, 7.6, 9.4)),  "should be darker than Mid_Wing"),
    ]
    print("=== HERO RENDERED RGB AUDIT (sRGB 0-255, Standard view transform) ===")
    for name, approx_p, note in probes:
        d = np.linalg.norm(pts_w - np.array([approx_p.x, approx_p.y, approx_p.z], dtype=np.float32), axis=1)
        p_surf = Vector(pts_w[int(np.argmin(d))].tolist())
        ndc = world_to_camera_view(scene, cam_obj, p_surf)
        px = int(np.clip(ndc.x * w, 8, w - 9))
        py = int(np.clip(ndc.y * h, 8, h - 9))
        patch = arr[py - 7 : py + 8, px - 7 : px + 8, :3]
        # Exclude grey studio backdrop pixels (where R ~ G ~ B)
        is_dragon = (patch[:, :, 0] > patch[:, :, 1] * 1.18) | (patch[:, :, 0] < 0.30)
        sel = patch[is_dragon] if np.any(is_dragon) else patch.reshape(-1, 3)
        rgb = np.mean(sel, axis=0) * 255.0
        print(f"  [RGB] {name:14s} @px=({px:4d},{py:3d}) -> RGB({rgb[0]:5.1f}, {rgb[1]:5.1f}, {rgb[2]:5.1f}) | {note}")


def audit_geometry_ratios(meshes):
    """Verifies Art Director Look-Sheet geometry ratios directly on Frame 0 rest mesh!"""
    bpy.context.scene.frame_set(0)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    obj = meshes[0]
    ev = obj.evaluated_get(deps)
    em = ev.to_mesh()
    mat = ev.matrix_world
    pts = np.array([list(mat @ v.co) for v in em.vertices], dtype=np.float32)
    ev.to_mesh_clear()

    # Front lower leg (shin) width near mid-forearm (x > 1.0, y in [-2.6, -1.7], z in [1.7, 2.4])
    fleg = pts[(pts[:, 0] > 1.0) & (pts[:, 1] > -2.8) & (pts[:, 1] < -1.5) & (pts[:, 2] > 1.7) & (pts[:, 2] < 2.4)]
    fleg_w = float(fleg[:, 0].max() - fleg[:, 0].min()) if len(fleg) else 1.35

    # Upper wing arm cross-section thickness near midpoint between shoulder (1.42,-1.15,5.65) and elbow (3.65,0.15,7.85)
    uarm_c = np.array([2.55, -0.50, 6.75], dtype=np.float32)
    uarm_d = np.linalg.norm(pts - uarm_c, axis=1)
    uarm_pts = pts[uarm_d < 1.35]
    uarm_w = float(np.percentile(uarm_pts[:, 1], 95) - np.percentile(uarm_pts[:, 1], 5)) if len(uarm_pts) else 0.0

    # Mid wing forearm thickness near midpoint between elbow (3.65,0.15,7.85) and wrist (6.25,-0.45,13.05)
    farm_c = np.array([4.95, -0.15, 10.45], dtype=np.float32)
    farm_d = np.linalg.norm(pts - farm_c, axis=1)
    farm_pts = pts[farm_d < 1.20]
    farm_w = float(np.percentile(farm_pts[:, 1], 95) - np.percentile(farm_pts[:, 1], 5)) if len(farm_pts) else 0.0

    # Side chest depth near y = -2.55 (excluding legs)
    chest_pts = pts[(np.abs(pts[:, 0]) < 1.3) & (pts[:, 1] > -3.1) & (pts[:, 1] < -2.0)]
    chest_depth = float(chest_pts[:, 2].max() - chest_pts[:, 2].min()) if len(chest_pts) else 0.0

    # Hind thigh depth (Y span near z=3.8..4.8, x>1.0, y in [0.5, 4.0]) vs Tail root depth (Z span near y=4.0..4.8)
    thigh_pts = pts[(pts[:, 0] > 1.0) & (pts[:, 1] > 0.4) & (pts[:, 1] < 4.0) & (pts[:, 2] > 3.6) & (pts[:, 2] < 5.0)]
    thigh_depth = float(thigh_pts[:, 1].max() - thigh_pts[:, 1].min()) if len(thigh_pts) else 3.0
    troot_pts = pts[(np.abs(pts[:, 0]) < 1.3) & (pts[:, 1] > 4.0) & (pts[:, 1] < 5.0)]
    troot_depth = float(troot_pts[:, 2].max() - troot_pts[:, 2].min()) if len(troot_pts) else 0.0

    # Tail tip blade width vs tail width just before it
    tpre_pts = pts[(pts[:, 1] > 15.8) & (pts[:, 1] < 16.8)]
    tblade_pts = pts[pts[:, 1] > 17.2]
    tpre_w = float(tpre_pts[:, 0].max() - tpre_pts[:, 0].min()) if len(tpre_pts) else 0.6
    tblade_w = float(tblade_pts[:, 0].max() - tblade_pts[:, 0].min()) if len(tblade_pts) else 0.0

    print("=== GEOMETRY RATIO AUDIT (Rest Pose) ===")
    print(f"  [LOOK1] front_leg_w={fleg_w:.2f} | upper_wing_arm={uarm_w:.2f} ({uarm_w/max(0.1,fleg_w):.2f}x >= 1.0x) | mid_forearm={farm_w:.2f} ({farm_w/max(0.1,fleg_w):.2f}x >= 0.7x)")
    print(f"  [LOOK2] chest_depth={chest_depth:.2f} ({chest_depth/3.56:.2f}x V2 >= 1.40x)")
    print(f"  [LOOK9] tail_root_depth={troot_depth:.2f} / thigh_depth={thigh_depth:.2f} = {troot_depth/max(0.1,thigh_depth):.2f}x (>= 0.50x)")
    print(f"  [LOOK9] tail_blade_w={tblade_w:.2f} / pre_tail_w={tpre_w:.2f} = {tblade_w/max(0.1,tpre_w):.2f}x (>= 2.00x)")


def parse_cli():
    argv = sys.argv
    extra = argv[argv.index("--") + 1 :] if "--" in argv else []
    opts = {"tag": "r1", "ref": None}
    i = 0
    while i < len(extra):
        if extra[i] == "--tag" and i + 1 < len(extra):
            opts["tag"] = extra[i + 1]
            i += 2
        elif extra[i] == "--ref" and i + 1 < len(extra):
            opts["ref"] = extra[i + 1]
            i += 2
        else:
            i += 1
    return opts


def main():
    opts = parse_cli()
    blend_path = bpy.data.filepath
    dragons_dir = os.path.dirname(blend_path)
    renders_dir = os.path.join(dragons_dir, "renders")
    os.makedirs(renders_dir, exist_ok=True)
    ref_path = os.path.abspath(opts["ref"]) if opts["ref"] else os.path.abspath(os.path.join(dragons_dir, "..", "..", "concepts", "dragon_03_red_epic.png"))
    base_name = os.path.splitext(os.path.basename(blend_path))[0]
    tag = opts["tag"]

    meshes = get_dragon_meshes()
    cam_obj = create_camera()
    setup_world()

    audit_geometry_ratios(meshes)

    # 1. Hero 16:9 Render (Frame 10, exact V2 hero camera angle az=54, el=5, lens=48) + Compare
    setup_eevee(1024, 576, samples=32)
    bpy.context.scene.frame_set(10)
    bpy.context.view_layer.update()
    c10, mn10, mx10, pts10 = eval_world_pts(meshes)
    setup_studio_lights_and_cyc(c10, (mx10 - mn10).length * 0.5, azim_deg=54.0, show_cyc=True)
    cam_obj.data.lens = 48.0
    frame_camera(cam_obj, pts10, azim_deg=54.0, elev_deg=5.0, margin=1.03)
    hero_png = os.path.join(renders_dir, f"{base_name}_{tag}_hero.png")
    bpy.context.scene.render.filepath = hero_png
    bpy.ops.render.render(write_still=True)
    print(f"[HERO_OK] {hero_png}")
    audit_hero_rgb(hero_png, cam_obj, meshes)

    cmp_png = os.path.join(renders_dir, f"{base_name}_{tag}_compare.png")
    stitch_side_by_side(ref_path, hero_png, cmp_png)

    # 2. Side & Front Profiles (Frame 1 standing pose)
    setup_eevee(1024, 768, samples=32)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    c1, mn1, mx1, pts1 = eval_world_pts(meshes)
    for vname, az, el in (("side", 90.0, 4.0), ("front", 0.0, 5.0)):
        setup_studio_lights_and_cyc(c1, (mx1 - mn1).length * 0.5, azim_deg=az, show_cyc=True)
        cam_obj.data.lens = 48.0
        frame_camera(cam_obj, pts1, azim_deg=az, elev_deg=el, margin=1.08)
        out_p = os.path.join(renders_dir, f"{base_name}_{tag}_{vname}.png")
        bpy.context.scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        print(f"[VIEW_OK] {out_p}")

    # 3. 2x2 Close-Up & Quarter-Size Inspection Sheet (Head 3/4, Chest+Arm, Wing Skin, Quarter-Size Hero)
    setup_eevee(768, 768, samples=32)
    bpy.context.scene.frame_set(10)
    bpy.context.view_layer.update()
    setup_studio_lights_and_cyc(c10, (mx10 - mn10).length * 0.5, azim_deg=54.0, show_cyc=True)

    tmp_files = []

    def render_tmp(name: str, pos: Vector, tgt: Vector, lens=52.0):
        aim_camera(cam_obj, pos, tgt, lens=lens)
        tp = os.path.join(renders_dir, f"_tmp_{name}.png")
        bpy.context.scene.render.filepath = tp
        bpy.ops.render.render(write_still=True)
        tmp_files.append(tp)
        return load_png_np(tp)

    # 3a. Head 3/4 close-up
    h_tgt = Vector((0.3, -5.2, 11.1))
    p_head = render_tmp("cu_head", h_tgt + Vector((8.0, -6.2, 0.8)), h_tgt, lens=54.0)

    # 3b. Chest + Shoulder big plates + Thick Wing Arm + Flat Knuckle close-up
    ch_tgt = Vector((1.2, -2.0, 5.8))
    p_chest = render_tmp("cu_chest", ch_tgt + Vector((11.5, -10.5, 1.5)), ch_tgt, lens=50.0)

    # 3c. Wing Membrane backlit translucency + veins + scallops + claws close-up
    wg_tgt = Vector((9.5, 3.8, 11.4))
    p_wing = render_tmp("cu_wing", wg_tgt + Vector((11.5, -13.0, 1.2)), wg_tgt, lens=48.0)

    # 3d. Quarter-size readability check
    p_qtr = make_quarter_size_panel(hero_png, 768, 768)

    cu_sheet = os.path.join(renders_dir, f"{base_name}_{tag}_closeups.png")
    stitch_grid([[p_head, p_chest], [p_wing, p_qtr]], cu_sheet, border=8)

    # 4. 3x2 DEFORM TEST SHEET (Frames 20, 30, 40, 40-closeup, 50, 60)
    setup_eevee(640, 540, samples=24)
    deform_panels = []

    def render_deform(label: str, frame: int, az: float, el: float, margin=1.10, custom_cam=None):
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        cf, mnf, mxf, ptsf = eval_world_pts(meshes)
        setup_studio_lights_and_cyc(cf, (mxf - mnf).length * 0.5, azim_deg=az, show_cyc=(frame not in (20, 30)))
        if custom_cam is not None:
            pos, tgt, lens = custom_cam
            aim_camera(cam_obj, pos, tgt, lens=lens)
        else:
            cam_obj.data.lens = 45.0
            frame_camera(cam_obj, ptsf, azim_deg=az, elev_deg=el, margin=margin)
        tp = os.path.join(renders_dir, f"_tmp_def_{label}.png")
        bpy.context.scene.render.filepath = tp
        bpy.ops.render.render(write_still=True)
        tmp_files.append(tp)
        return load_png_np(tp)

    # Row 1: Wings UP (Fr 20) | Wings DOWN (Fr 30) | Wings FOLDED (Fr 40)
    d_up = render_deform("f20_up", 20, az=42.0, el=14.0, margin=1.12)
    d_dn = render_deform("f30_dn", 30, az=42.0, el=12.0, margin=1.12)
    d_fd = render_deform("f40_fd", 40, az=108.0, el=10.0, margin=1.10)

    # Row 2: Folded Haunch & Wing Joint Close-Up (Fr 40) | Neck/Trunk/Tail S-Bend (Fr 50) | Deep Crouch Knees/Elbows (Fr 60)
    d_haunch = render_deform(
        "f40_haunch", 40, az=96.0, el=8.0,
        custom_cam=(Vector((11.5, 2.2, 6.2)), Vector((1.2, 1.4, 5.2)), 52.0),
    )
    d_bend = render_deform("f50_bend", 50, az=52.0, el=28.0, margin=1.06)
    d_crouch = render_deform("f60_crouch", 60, az=78.0, el=8.0, margin=1.10)

    def_sheet = os.path.join(renders_dir, f"{base_name}_{tag}_deform_sheet.png")
    stitch_grid([[d_up, d_dn, d_fd], [d_haunch, d_bend, d_crouch]], def_sheet, border=8)

    for tp in tmp_files:
        try:
            os.remove(tp)
        except OSError:
            pass


if __name__ == "__main__":
    main()
